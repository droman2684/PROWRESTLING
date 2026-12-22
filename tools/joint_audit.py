"""Joint audit: what the arms, spine and neck do against what a human body can do (WRC24).

The upper-body partner of tools/leg_audit.py: seeded CPU-vs-CPU matches (or every paired move with
--moves) on the live rigs, measured each frame from the skin matrices as each bone's turn against its
parent, away from the rest pose (the A-pose: standing straight, arms down and out ~23 deg):

  elbow      flexion 0-150; it is a hinge, so never sideways (elbow_side) nor backwards (elbow_hyper)
  forearm    pronation / supination against the upper arm
  shoulder   where the upper arm points in the chest's frame: how far behind the back, how far across the
             chest; and its twist about its own axis
  wrist      the hand's bend to the forearm
  spine      chest against pelvis: flexion, extension, side bend, twist
  neck       head against chest: flexion, extension, side bend, twist

    python tools/joint_audit.py --seeds 2 --frames 2400 [--modes singles,tag] [--moves] [--json out.json]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT / "tools"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

from leg_audit import PAIRS, _ang, _ortho, _perp, _u, swing_twist  # noqa: E402

# Human ranges (degrees) with a small margin over AAOS / typical adult values.
LIMITS = {
    "elbow_flex": 152.0,
    "elbow_side": 20.0,       # the bend's direction off the hinge, as degrees of sideways bend
    "elbow_hyper": 10.0,
    "forearm_twist": 90.0,
    "arm_back": 65.0,         # upper arm behind the body (extension ~60)
    "arm_across": 50.0,       # upper arm across the chest, past straight ahead (horizontal adduction ~45)
    "arm_twist": 95.0,        # internal / external rotation
    "wrist": 85.0,
    "spine_flex": 90.0, "spine_ext": 40.0, "spine_side": 42.0, "spine_twist": 50.0,
    "neck_flex": 60.0, "neck_ext": 65.0, "neck_side": 48.0, "neck_twist": 82.0,
}
CHECKS = tuple(LIMITS)
BONES = ("Hips", "Spine", "Spine2", "Neck", "Head", "LeftUpLeg", "RightUpLeg", "LeftArm", "RightArm",
         "LeftForeArm", "RightForeArm", "LeftHand", "RightHand")


class Ref:
    """One rig's rest pose: joint frames, bone axes and the elbow hinges."""

    def __init__(self, rig):
        self.rig = rig
        P = {b: (rig.A @ rig.rest[rig.idx[b]])[:3, 3] for b in BONES}
        self.R = {b: _ortho((rig.A @ rig.rest[rig.idx[b]])[:3, :3]) for b in BONES}
        self.right = _u(P["RightArm"] - P["LeftArm"])
        self.up = np.array((0.0, 0.0, 1.0))
        self.right = _u(self.right - self.up * float(self.right @ self.up))
        self.fwd = np.cross(self.up, self.right)
        toe = (rig.A @ rig.rest[rig.idx["LeftToeBase"]])[:3, 3] - (rig.A @ rig.rest[rig.idx["LeftFoot"]])[:3, 3]
        if float(self.fwd @ toe) < 0:
            self.fwd = -self.fwd
        self.arm, self.hinge, self.fore = {}, {}, {}
        for s in ("Left", "Right"):
            a = _u(P[s + "ForeArm"] - P[s + "Arm"])
            self.arm[s], self.fore[s] = a, _u(P[s + "Hand"] - P[s + "ForeArm"])
            # turning about + hinge folds the forearm forward
            self.hinge[s] = _u(np.cross(a, _perp(self.fwd, a)))


def measure(skin, ref: Ref) -> dict:
    """{(check, side): degrees}; S[b] is each bone's turn from the rest pose in figure space."""
    idx = ref.rig.idx
    S = {b: _ortho(skin[idx[b]][:3, :3]) for b in BONES}
    m = {}
    for s, lat in (("Left", -1.0), ("Right", 1.0)):
        chest, arm, fore, hand = S["Spine2"], S[s + "Arm"], S[s + "ForeArm"], S[s + "Hand"]
        a0, h = ref.arm[s], ref.hinge[s]
        # the forearm's direction as the upper arm sees it
        f = _u(arm.T @ fore @ ref.fore[s])
        flex = _ang(a0, f)
        m["elbow_flex", s] = flex
        front = np.cross(h, a0)                                  # where the forearm folds
        x, y = float(f @ front), float(f @ h)
        m["elbow_side", s] = max(0.0, abs(math.degrees(math.asin(max(-1.0, min(1.0, y))))) - 8.0)   # 8: carrying angle
        m["elbow_hyper", s] = flex if x < 0.0 and abs(x) > abs(y) else 0.0
        m["forearm_twist", s] = abs(swing_twist(arm.T @ fore, ref.fore[s], _u(_perp(h, ref.fore[s])))[0])
        d = _u(chest.T @ arm @ a0)                               # upper arm in the chest's frame
        out, fw, up = float(d @ ref.right) * lat, float(d @ ref.fwd), float(d @ ref.up)
        m["arm_back", s] = math.degrees(math.asin(max(0.0, min(1.0, -fw)))) if up < 0.5 else 0.0
        m["arm_across", s] = math.degrees(math.asin(max(0.0, min(1.0, -out))))
        m["arm_twist", s] = abs(swing_twist(chest.T @ arm, a0, h)[0])
        m["wrist", s] = _ang(ref.fore[s], fore.T @ hand @ ref.fore[s])
    for key, par, ch in (("spine", "Hips", "Spine2"), ("neck", "Spine2", "Head")):
        tw, bend, side = swing_twist(S[par].T @ S[ch], ref.up, ref.right)
        fl = -bend if float(np.cross(ref.right, ref.up) @ ref.fwd) < 0 else bend
        m[key + "_flex", "-"], m[key + "_ext", "-"] = max(0.0, fl), max(0.0, -fl)
        m[key + "_side", "-"], m[key + "_twist", "-"] = abs(side), abs(tw)
    return m


class Tally:
    def __init__(self):
        self.n, self.count, self.where = 0, Counter(), defaultdict(Counter)
        self.worst, self.vals = defaultdict(list), defaultdict(list)

    def add(self, m: dict, where: str, tag: str) -> None:
        self.n += 1
        for (k, s), v in m.items():
            self.vals[k].append(v)
            if v > LIMITS[k]:
                self.count[k] += 1
                self.where[k][where] += 1
                self.worst[k].append((round(v), where, s, tag))

    def result(self, verbose: bool = True) -> dict:
        sides = {k: 2 if k.split("_")[0] in ("elbow", "forearm", "arm", "wrist") else 1 for k in CHECKS}
        rate = {k: round(1000.0 * self.count[k] / max(1, self.n * sides[k]), 2) for k in CHECKS}
        p99 = {k: round(float(np.percentile(self.vals[k], 99))) for k in CHECKS if self.vals[k]}
        worst = {k: sorted(v, reverse=True)[:6] for k, v in self.worst.items()}
        if verbose:
            print(f"{self.n} bodies measured")
            for k in CHECKS:
                top = ", ".join(f"{w} {n}" for w, n in self.where[k].most_common(5))
                w = f"  worst {worst[k][0]}" if worst.get(k) else ""
                print(f"  {k:14s} limit {LIMITS[k]:4.0f}  p99 {p99.get(k, 0):4d}  over {rate[k]:7.2f}/1000   {top}{w}")
        return {"n": self.n, "per_1000": rate, "p99": p99, "worst": worst,
                "where": {k: v.most_common(12) for k, v in self.where.items()}}


def audit(seeds: int = 2, frames: int = 2400, modes=("singles",), verbose: bool = True, first: int = 0) -> dict:
    import match_harness
    match_harness.setup()
    from play3d import make_match
    from render3d import sim_bridge as SB, headlook as HL
    from render3d.camera import CameraDirector
    from render3d.live_rig import get_live_rig
    T, refs = Tally(), {}
    for mode in modes:
        for si in range(first, first + seeds):
            p1, p2 = PAIRS[si % len(PAIRS)]
            SB._LIVE_FW.clear()
            HL._HEADS.clear()
            sim, sfx = make_match(p1, p2, 300 + si, headless=True, mode=mode)
            for w in sim.wrestlers:
                w.control = "CPU"
            director = CameraDirector(aspect=16 / 9)
            director.snap(SB.focus_points(sim))
            for f in range(frames):
                sim.step_fixed_tick(sim.clock.tick + 1, (0, 0, False), (0, 0, False), sfx)
                sim.clock.tick += 1
                SB.scene(sim, director.update(1 / 60, SB.focus_points(sim)))
                by_id = {it.get("wid", it["legend"]): it for it in SB.take_live()}
                for w in sim.wrestlers:
                    it = by_id.get(id(w)) or by_id.get(str(w.roster_id))
                    if it is None:
                        continue
                    leg = it["legend"]
                    ref = refs.get(leg) or refs.setdefault(leg, Ref(get_live_rig(leg)))
                    md = str(getattr(SB._LIVE_FW.get(id(w)), "mode", "")) or "-"
                    T.add(measure(it["skin"], ref), md, f"{leg} {w.state} {mode} s{si} f{f}")
                if getattr(sim.match, "is_victory", False) and f > 600:
                    break
    return T.result(verbose)


def audit_moves(pairs=(("hogan", "vader"), ("hbk", "hogan")), verbose: bool = True) -> dict:
    import anim_review_sheet as ARS
    from render3d import grapple_library as GL
    from render3d.live_rig import get_live_rig
    T, refs = Tally(), {}
    for gid in GL.GRAPPLE_LIBRARY:
        g = GL.get_grapple(gid)
        for a, v in pairs:
            ar, vr = get_live_rig(a), get_live_rig(v)
            gs: dict = {}
            for p in ARS._frames(g):
                r = GL.evaluate_grapple_pair(g, p, ar, vr, ARS.ORIGIN, ARS.FLOOR, t_clock=p * g.duration_s, grip_state=gs)
                for who, rig in (("atk", ar), ("vic", vr)):
                    ref = refs.get(rig.legend) or refs.setdefault(rig.legend, Ref(rig))
                    T.add(measure(r[who + "_skin"], ref), f"{gid}:{who}", f"{a}:{v} p={p:.2f}")
    return T.result(verbose)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", type=int, default=2)
    ap.add_argument("--first", type=int, default=0)
    ap.add_argument("--frames", type=int, default=2400)
    ap.add_argument("--modes", default="singles")
    ap.add_argument("--moves", action="store_true")
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    res = audit_moves() if a.moves else audit(a.seeds, a.frames, tuple(a.modes.split(",")), first=a.first)
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
