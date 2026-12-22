"""WRC6.4: blend audit. Plays seeded CPU-vs-CPU matches on the live rigs (headless, no drawing),
tracks six bones of each wrestler on the skinned model every frame and finds pops: a frame where a
bone jumps much further than on the frames either side of it (a fast strike moves far on several
frames in a row; a pop moves far on one). Pops are filed by the state change they sit on.

    python tools/blend_audit.py --seeds 3 --frames 3600 [--json out.json]

Output: pops per state pair (and per clip mode), the worst jumps, and the frame counts measured.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT / "tools"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

BONES = ("Hips", "Head", "LeftHand", "RightHand", "LeftFoot", "RightFoot")
POP_IN = 3.0          # a single-frame jump of at least this (in, at 60 fps = 180 in/s) ...
POP_RATIO = 2.5       # ... and this many times the larger of its neighbours' moves
TELEPORT_IN = 30.0    # sim teleports (ring exits, resets, cage escapes) are not animation


PAIRS = (("hogan", "undertaker"), ("bret", "hbk"), ("vader", "macho"), ("flair", "razor"), ("warrior", "dibiase"))


def _M(foot, facing):
    from render3d import footwork as FW
    M = np.eye(4)
    M[:3, :3] = FW._rot(facing)
    M[:3, 3] = foot
    return M


def audit(seeds: int = 3, frames: int = 3600, pairs=PAIRS, verbose: bool = True) -> dict:
    import match_harness
    match_harness.setup()
    from play3d import make_match
    from render3d import sim_bridge as SB, headlook as HL
    from render3d.camera import CameraDirector
    from render3d.live_rig import get_live_rig
    pops = []
    measured = doubles = 0
    pair_frames: Counter = Counter()
    for si in range(seeds):
        p1, p2 = pairs[si % len(pairs)]
        SB._LIVE_FW.clear()
        HL._HEADS.clear()
        sim, sfx = make_match(p1, p2, 100 + si, headless=True)
        for w in sim.wrestlers:
            w.control = "CPU"
        director = CameraDirector(aspect=16 / 9)
        director.snap(SB.focus_points(sim))
        hist: dict = defaultdict(list)      # legend -> [(pos dict, state, mode, foot)]
        rigs = {}
        for f in range(frames):
            sim.step_fixed_tick(sim.clock.tick + 1, (0, 0, False), (0, 0, False), sfx)
            sim.clock.tick += 1
            cam = director.update(1 / 60, SB.focus_points(sim))
            SB.scene(sim, cam)
            items = SB.take_live()
            by_leg = {it["legend"]: it for it in items}
            doubles += len(items) - len(by_leg)            # WRC25: one man drawn twice in one frame
            for w in sim.wrestlers[:2]:
                leg = str(w.roster_id)
                it = by_leg.get(leg)
                if it is None:
                    hist[leg].append(None)
                    continue
                rig = rigs.get(leg) or rigs.setdefault(leg, get_live_rig(leg))
                M = _M(np.asarray(it["foot"], float), float(it["facing"]))
                pos = {b: rig.bone_world(b, it["skin"], M) for b in BONES}
                fw = SB._LIVE_FW.get(id(w))
                hist[leg].append((pos, str(w.state), getattr(fw, "mode", ""), np.asarray(it["foot"], float),
                                  round(float(getattr(w, "state_time", 0.0)), 3)))
            if getattr(sim.match, "is_victory", False) and f > 600:
                break
        for leg, H in hist.items():
            for i in range(2, len(H) - 1):
                a, b, c, d = H[i - 2], H[i - 1], H[i], H[i + 1]
                if None in (a, b, c, d):
                    continue
                measured += 1
                if np.linalg.norm(c[3] - b[3]) > TELEPORT_IN:
                    continue
                for bone in BONES:
                    m0 = float(np.linalg.norm(b[0][bone] - a[0][bone]))
                    m1 = float(np.linalg.norm(c[0][bone] - b[0][bone]))
                    m2 = float(np.linalg.norm(d[0][bone] - c[0][bone]))
                    if m1 >= TELEPORT_IN:
                        continue
                    if m1 >= POP_IN and m1 >= POP_RATIO * max(m0, m2, 0.4):
                        # file it under the state / mode change nearest this frame
                        ch = None
                        for k in range(i, max(1, i - 12), -1):
                            if H[k] and H[k - 1] and (H[k][1] != H[k - 1][1] or H[k][2] != H[k - 1][2]):
                                ch = (H[k - 1][1], H[k][1], H[k - 1][2], H[k][2])
                                break
                        pops.append({"legend": leg, "seed": si, "frame": i, "bone": bone, "jump_in": round(m1, 2),
                                     "neighbours": (round(m0, 2), round(m2, 2)), "state": c[1], "mode": c[2], "state_time": c[4],
                                     "change": ch})
            pair_frames[f"{leg}"] += len(H)
    by_pair = Counter()
    by_mode = Counter()
    for p in pops:
        ch = p["change"]
        by_pair[f"{ch[0]}->{ch[1]}" if ch else f"(in {p['state']})"] += 1
        by_mode[f"{ch[2]}->{ch[3]}" if ch else f"(in {p['mode']})"] += 1
    res = {"frames": measured, "doubles": doubles, "pops": len(pops), "pops_per_1000": round(1000.0 * len(pops) / max(1, measured), 2),
           "by_state_pair": by_pair.most_common(), "by_mode_pair": by_mode.most_common(),
           "worst": sorted(pops, key=lambda p: -p["jump_in"])[:15], "all": pops}
    if verbose:
        print(f"{measured} wrestler-frames, {len(pops)} pops ({res['pops_per_1000']} per 1000)")
        for k, v in by_mode.most_common(20):
            print(f"  {v:4d}  {k}")
        print("worst:")
        for p in res["worst"]:
            print(f"  {p['jump_in']:5.1f} in {p['bone']:9s} {p['legend']:10s} {p['state']:12s} {p['mode']:14s} nb={p['neighbours']} {p['change']}")
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--frames", type=int, default=3600)
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    res = audit(a.seeds, a.frames)
    if a.json:
        Path(a.json).write_text(json.dumps({k: v for k, v in res.items() if k != "all"}, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
