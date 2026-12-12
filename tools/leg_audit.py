"""Leg audit: what the legs and feet do against what a human body can do.

Plays seeded CPU-vs-CPU matches on the live rigs (headless, no drawing) and, every frame, measures
both legs of each wrestler on the skinned model, in the pelvis's own frame (so lying, upside down or
being carried is judged the same as standing):

  knee      flexion (hip-knee-ankle): a knee bends 0-150 deg, and never backwards
  hip       flexion / extension (thigh forward / back), abduction / adduction (out / across)
  twist     hip rotation: which way the knee points about the thigh, against the pelvis's front
  tibia     which way the foot points about the shin, against the knee (the shin turns ~30 deg)
  ankle     the foot's pitch to the shin: dorsiflexion ~20, plantarflexion ~50 deg
  hamstring a straight knee caps how high the thigh goes (a straight-leg kick tops out ~100 deg)
  floor     a foot through the mat
  cross     legs through each other (thighs / shins closer than the limbs are thick)
  slide     a planted foot skating (on the mat, the other foot carrying less weight)

    python tools/leg_audit.py --seeds 3 --frames 3600 [--modes singles,tag] [--json out.json]

Output: violation rates per check (per 1000 leg-frames), split by the wrestler's state and the
footwork mode, and the worst cases.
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

PAIRS = (("hogan", "undertaker"), ("bret", "hbk"), ("vader", "macho"), ("flair", "razor"), ("warrior", "dibiase"))

# Human ranges of motion (degrees), with a small margin over the textbook values (AAOS / typical
# adult active range). A wrestler is flexible, but not past these.
LIMITS = {
    "knee_flex_max": 155.0,        # full squat / kneeling sits ~150-160 with soft tissue
    "knee_hyper": -8.0,            # a knee may lock a few degrees past straight, not more
    "hip_flex_max": 135.0,         # thigh to chest with the knee bent
    "hip_ext_max": 30.0,           # thigh behind the body
    "hip_abd_max": 55.0,           # leg out to the side (straddle sits / splits excepted: none here)
    "hip_add_max": 30.0,           # leg across the body
    "hip_rot_max": 50.0,           # knee turned in / out about the thigh (internal ~40, external ~45)
    "tibia_rot_max": 55.0,         # foot heading against the knee (tibial rotation ~30-40 + the ankle's turn)
    "ankle_dorsi_max": 40.0,       # toes toward the shin (weight-bearing, knee bent: a lunge reaches 35-45)
    "ankle_plantar_max": 60.0,     # pointed foot
    "hamstring_flex_max": 105.0,   # hip flexion with the knee within 20 deg of straight
    "floor_in": 1.0,               # a foot point more than this under the mat
    "cross_in": 2.5,               # thigh / shin axes closer than this: the limbs pass through each other
    "touch_in": {"thigh": 0.7, "shin": 4.4, "mixed": 5.0},   # in contact: shins / a thigh and the other shin closer
                                                            # than their radii (in); thighs closer than 0.7 x hip width
    "slide_in_s": 14.0,            # a planted foot moving faster than this along the mat
    # joint rotations on the skinned model (each bone against its parent, from the rest pose)
    "hip_twist_max": 45.0,         # thigh twist about its own axis (hip internal / external rotation)
    "knee_side_max": 10.0,         # knee bending sideways (varus / valgus): a hinge allows a few degrees
    "knee_twist_max": 35.0,        # shin twist against the thigh (tibial rotation, knee bent)
    "foot_roll_max": 25.0,         # foot rolled onto its edge (inversion / eversion)
    "foot_turn_max": 25.0,         # foot turned in / out at the ankle (ab- / adduction)
}
CHECKS = ("touch", "knee_flex", "knee_hyper", "knee_side", "knee_twist", "hip_flex", "hip_ext", "hip_abd", "hip_add",
          "hip_twist", "tibia_rot", "ankle_dorsi", "ankle_plantar", "foot_roll", "foot_turn",
          "hamstring", "floor", "cross", "slide")


def _u(v):
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-9 else v * 0.0


def _perp(v, axis):
    return v - axis * float(np.dot(v, axis))


def _ang(a, b):
    return math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(_u(a), _u(b)))))))


def _signed(a, b, axis):
    """Signed angle from a to b about axis (both already perpendicular to it), degrees."""
    a, b = _u(a), _u(b)
    return math.degrees(math.atan2(float(np.dot(np.cross(a, b), axis)), float(np.dot(a, b))))


def _seg_dist(p0, p1, q0, q1) -> float:
    """Closest distance between segments p0-p1 and q0-q1."""
    d1, d2, r = p1 - p0, q1 - q0, p0 - q0
    a, e, f = float(d1 @ d1), float(d2 @ d2), float(d2 @ r)
    if a < 1e-9 and e < 1e-9:
        return float(np.linalg.norm(r))
    if a < 1e-9:
        s, t = 0.0, min(1.0, max(0.0, f / e))
    else:
        c = float(d1 @ r)
        if e < 1e-9:
            t, s = 0.0, min(1.0, max(0.0, -c / a))
        else:
            b = float(d1 @ d2)
            den = a * e - b * b
            s = min(1.0, max(0.0, (b * f - c * e) / den)) if den > 1e-9 else 0.0
            t = (b * s + f) / e
            if t < 0.0:
                t, s = 0.0, min(1.0, max(0.0, -c / a))
            elif t > 1.0:
                t, s = 1.0, min(1.0, max(0.0, (b - c) / a))
    return float(np.linalg.norm((p0 + d1 * s) - (q0 + d2 * t)))


BONES = ("Hips", "Spine", "LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase",
         "RightUpLeg", "RightLeg", "RightFoot", "RightToeBase")


def _ortho(R):
    U, _, Vt = np.linalg.svd(R)
    Q = U @ Vt
    if np.linalg.det(Q) < 0:
        U[:, -1] *= -1
        Q = U @ Vt
    return Q


def _quat(R):
    w = math.sqrt(max(0.0, 1.0 + R[0, 0] + R[1, 1] + R[2, 2])) / 2.0
    x = math.copysign(math.sqrt(max(0.0, 1.0 + R[0, 0] - R[1, 1] - R[2, 2])) / 2.0, R[2, 1] - R[1, 2])
    y = math.copysign(math.sqrt(max(0.0, 1.0 - R[0, 0] + R[1, 1] - R[2, 2])) / 2.0, R[0, 2] - R[2, 0])
    z = math.copysign(math.sqrt(max(0.0, 1.0 - R[0, 0] - R[1, 1] + R[2, 2])) / 2.0, R[1, 0] - R[0, 1])
    return np.array((w, x, y, z))


def swing_twist(D, axis, hinge):
    """Split a joint rotation D (child against parent, in the child's rest frame) into the twist about
    the bone `axis` and the swing; the swing's rotation vector is returned on `hinge` and on the third
    axis (axis x hinge). Degrees: (twist, swing_hinge, swing_side)."""
    q = _quat(D)
    if q[0] < 0:
        q = -q
    v = q[1:]
    p = axis * float(v @ axis)
    tw = math.degrees(2.0 * math.atan2(float(v @ axis), q[0]))
    tq = np.array((q[0], *p))
    tq /= max(1e-12, float(np.linalg.norm(tq)))
    # swing = q * conj(twist)
    w1, x1, y1, z1 = q
    w2, x2, y2, z2 = tq[0], -tq[1], -tq[2], -tq[3]
    sw = np.array((w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                   w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2))
    if sw[0] < 0:
        sw = -sw
    sv = sw[1:]
    sn = float(np.linalg.norm(sv))
    ang = 2.0 * math.atan2(sn, sw[0])
    rv = sv / sn * ang if sn > 1e-12 else np.zeros(3)
    side = np.cross(axis, hinge)
    return tw, math.degrees(float(rv @ hinge)), math.degrees(float(rv @ side))


JOINTS = (("Hips", "{s}UpLeg", "{s}Leg"), ("{s}UpLeg", "{s}Leg", "{s}Foot"), ("{s}Leg", "{s}Foot", "{s}ToeBase"))


class RigRef:
    """Per-rig rest measurements: the pelvis's forward sign and each ankle's rest pitch to the shin."""

    def __init__(self, rig):
        self.rig = rig
        I = np.eye(4)
        rest = {b: (rig.A @ rig.rest[rig.idx[b]])[:3, 3] for b in BONES}
        F = pelvis_frame(rest, fwd_sign=1.0)
        toe = rest["LeftToeBase"] - rest["LeftFoot"]
        self.fwd_sign = 1.0 if float(np.dot(F[1], toe)) > 0 else -1.0
        self.ankle0 = {}
        for s in ("Left", "Right"):
            shin = rest[s + "Leg"] - rest[s + "Foot"]          # ankle -> knee
            self.ankle0[s] = _ang(shin, rest[s + "ToeBase"] - rest[s + "Foot"])
        del I
        # each leg joint's rest frame, bone axis and hinge (the body's left-right axis), in the child's frame
        self.Rg = {b: _ortho((rig.A @ rig.rest[rig.idx[b]])[:3, :3]) for b in BONES}
        self.axes = {}
        for s in ("Left", "Right"):
            for par, ch, nxt in JOINTS:
                c, n_ = ch.format(s=s), nxt.format(s=s)
                ax = _u(self.Rg[c].T @ (rest[n_] - rest[c]))
                h = self.Rg[c].T @ F[0]
                h = _u(h - ax * float(h @ ax))
                self.axes[c] = (par.format(s=s), ax, h)
        # signs: + flexion for the knee is the way a knee bends (from a bent test pose: shin swung back)
        self.knee_sign = {}
        for s in ("Left", "Right"):
            _p, ax, h = self.axes[s + "Leg"]
            # a rotation about the hinge that moves the ankle backward (against the pelvis's front)
            back = self.Rg[s + "Leg"].T @ (-F[1])
            self.knee_sign[s] = 1.0 if float(np.cross(h, ax) @ back) > 0 else -1.0


def pelvis_frame(P, fwd_sign=1.0):
    """(right, forward, up) of the pelvis from joint positions."""
    right = _u(P["RightUpLeg"] - P["LeftUpLeg"])
    up = _u(_perp(P["Spine"] - P["Hips"], right))
    fwd = _u(np.cross(up, right)) * fwd_sign
    return right, fwd, up


def measure_legs(P, ref: RigRef, floor_z: float = 0.0) -> dict:
    """{side: {metric: degrees / inches}} for one pose (joint positions P, world inches, z up)."""
    right, fwd, up = pelvis_frame(P, ref.fwd_sign)
    out = {}
    for s, lat in (("Left", -1.0), ("Right", 1.0)):
        hip, knee, ank, toe = P[s + "UpLeg"], P[s + "Leg"], P[s + "Foot"], P[s + "ToeBase"]
        thigh, shin, foot = knee - hip, ank - knee, toe - ank
        m = {}
        flex = 180.0 - _ang(-thigh, shin)                  # 0 = straight
        m["knee_flex"] = flex
        # thigh in the pelvis frame: x outward (this side), y forward, z up
        tx, ty, tz = float(thigh @ right) * lat, float(thigh @ fwd), float(thigh @ up)
        m["hip_flex"] = math.degrees(math.atan2(ty, -tz))          # + forward, - behind
        m["hip_abd"] = math.degrees(math.atan2(tx, math.hypot(ty, tz)))   # + out, - across
        t = _u(thigh)
        if flex > 20.0:
            # the knee's front: the shin projected off the thigh, reversed
            k_front = _u(_perp(-_u(shin), t))
            # where it should face with no hip rotation: the pelvis front swung by the hip flexion
            th = math.radians(m["hip_flex"])
            ref_dir = _u(_perp(fwd * math.cos(th) + up * math.sin(th), t))
            m["hip_rot"] = _signed(ref_dir, k_front, t) * lat        # + external (knee turned out)
            # hyperextension: the knee's front facing the pelvis's back half (a knee bent backwards)
            m["knee_back"] = float(np.dot(k_front, ref_dir)) < -0.5
            # the foot about the shin, against the shin's front (the thigh's line projected off the shin:
            # with the knee bent, the tibia faces where the thigh points)
            sh = _u(shin)
            f_p, k_p = _perp(foot, sh), _perp(t, sh)
            if np.linalg.norm(f_p) > 0.3 * np.linalg.norm(foot) and np.linalg.norm(k_p) > 0.2:
                m["tibia_rot"] = _signed(k_p, f_p, -sh) * lat
        a = _ang(-shin, foot)                                   # shin(ankle->knee) to foot
        m["ankle_dev"] = ref.ankle0[s] - a                      # + dorsiflexed (toes up), - pointed
        m["floor"] = floor_z - min(float(ank[2]), float(toe[2]))   # joint centres under the mat (+ = under)
        out[s] = m
    # legs through each other
    dt = _seg_dist(P["LeftUpLeg"], P["LeftLeg"], P["RightUpLeg"], P["RightLeg"])
    ds = _seg_dist(P["LeftLeg"], P["LeftFoot"], P["RightLeg"], P["RightFoot"])
    dx = min(_seg_dist(P["LeftUpLeg"], P["LeftLeg"], P["RightLeg"], P["RightFoot"]),
             _seg_dist(P["LeftLeg"], P["LeftFoot"], P["RightUpLeg"], P["RightLeg"]))
    out["cross"] = {"thigh": dt, "shin": ds, "mixed": dx}
    return out


def measure_rot(skin, ref: RigRef) -> dict:
    """{side: {hip_twist, knee_bend, knee_side, knee_twist, foot_roll, foot_turn}} from the skin matrices."""
    rig = ref.rig
    S = {b: _ortho(skin[rig.idx[b]][:3, :3]) for b in BONES}
    out = {}
    for s, lat in (("Left", -1.0), ("Right", 1.0)):
        m = {}
        for ch, key in ((s + "UpLeg", "hip"), (s + "Leg", "knee"), (s + "Foot", "foot")):
            par, ax, h = ref.axes[ch]
            D = ref.Rg[ch].T @ S[par].T @ S[ch] @ ref.Rg[ch]
            tw, sh, ss = swing_twist(D, ax, h)
            if key == "hip":
                m["hip_twist"] = tw * lat
            elif key == "knee":
                m["knee_bend"] = sh * ref.knee_sign[s]
                m["knee_side"] = ss * lat
                m["knee_twist"] = tw * lat
            else:
                m["foot_roll"] = tw * lat
                m["foot_turn"] = ss * lat
        out[s] = m
    return out


def violations(m: dict, L=LIMITS) -> dict:
    """{check: excess} for one leg's measurements."""
    v = {}
    if m["knee_flex"] > L["knee_flex_max"]:
        v["knee_flex"] = m["knee_flex"] - L["knee_flex_max"]
    if m.get("knee_back"):
        v["knee_hyper"] = m["knee_flex"]
    if m["hip_flex"] > L["hip_flex_max"]:
        v["hip_flex"] = m["hip_flex"] - L["hip_flex_max"]
    if -m["hip_flex"] > L["hip_ext_max"] and m["hip_flex"] > -170.0:
        v["hip_ext"] = -m["hip_flex"] - L["hip_ext_max"]
    if m["hip_abd"] > L["hip_abd_max"]:
        v["hip_abd"] = m["hip_abd"] - L["hip_abd_max"]
    if -m["hip_abd"] > L["hip_add_max"]:
        v["hip_add"] = -m["hip_abd"] - L["hip_add_max"]
    if "tibia_rot" in m and abs(m["tibia_rot"]) > L["tibia_rot_max"]:
        v["tibia_rot"] = abs(m["tibia_rot"]) - L["tibia_rot_max"]
    if m["ankle_dev"] > L["ankle_dorsi_max"]:
        v["ankle_dorsi"] = m["ankle_dev"] - L["ankle_dorsi_max"]
    if -m["ankle_dev"] > L["ankle_plantar_max"]:
        v["ankle_plantar"] = -m["ankle_dev"] - L["ankle_plantar_max"]
    if m["knee_flex"] < 20.0 and m["hip_flex"] > L["hamstring_flex_max"]:
        v["hamstring"] = m["hip_flex"] - L["hamstring_flex_max"]
    if m["floor"] > L["floor_in"]:
        v["floor"] = m["floor"] - L["floor_in"]
    for k, lim in (("hip_twist", "hip_twist_max"), ("knee_side", "knee_side_max"), ("knee_twist", "knee_twist_max"),
                   ("foot_roll", "foot_roll_max"), ("foot_turn", "foot_turn_max")):
        if k in m and abs(m[k]) > L[lim]:
            v[k] = abs(m[k]) - L[lim]
    return v


def _M(foot, facing):
    from render3d import footwork as FW
    M = np.eye(4)
    M[:3, :3] = FW._rot(facing)
    M[:3, 3] = foot
    return M


class Shooter:
    """Close-ups of one wrestler's live model (front and side), for checking flagged frames by eye."""

    def __init__(self, out_dir: Path, tile=(420, 420)):
        import pygame
        import moderngl
        from render3d.renderer import WrestlingRenderer
        pygame.init()
        self.pg, self.tile = pygame, tile
        self.out = Path(out_dir)
        self.out.mkdir(parents=True, exist_ok=True)
        self.ctx = moderngl.create_standalone_context(require=330)
        self.r = WrestlingRenderer(self.ctx, size=tile)
        self.r.set_ring_theme("wwf")
        self.font = pygame.font.SysFont("arial", 14, bold=True)

    def shoot(self, it: dict, hips, facing_deg: float, label: str, name: str) -> Path:
        from render3d.camera import Camera
        pg = self.pg
        sheet = pg.Surface((self.tile[0] * 2, self.tile[1]))
        for col, az in enumerate((0.0, 90.0)):
            cam = Camera(half_height=46.0)
            cam.target = (float(hips[0]), float(hips[1]), float(hips[2]) - 6.0)
            cam.azimuth_deg = -float(facing_deg) + az + 180.0
            cam.elevation_deg = 8.0
            self.r.render(cam, [], live=[it], draw_world=False)
            img = pg.transform.flip(pg.image.frombytes(self.r.read_pixels(), self.tile, "RGB"), False, True)
            sheet.blit(img, (col * self.tile[0], 0))
        for k, ln in enumerate(label.split("\n")):
            sheet.blit(self.font.render(ln, True, (255, 255, 120)), (6, 4 + 16 * k))
        path = self.out / f"{name}.png"
        pg.image.save(sheet, str(path))
        return path


def audit(seeds: int = 3, frames: int = 3600, modes=("singles",), pairs=PAIRS, verbose: bool = True,
          keep_frames: bool = False, shots=None, shot_dir=None) -> dict:
    import match_harness
    match_harness.setup()
    from play3d import make_match
    from render3d import sim_bridge as SB, headlook as HL
    from render3d.camera import CameraDirector
    from render3d.live_rig import get_live_rig
    counts: Counter = Counter()
    by_state: dict = defaultdict(Counter)
    by_mode: dict = defaultdict(Counter)
    state_frames: Counter = Counter()
    worst: dict = defaultdict(list)
    leg_frames = 0
    refs: dict = {}
    kept = []
    run = 0
    shooter = Shooter(shot_dir) if shots else None
    for mode in modes:
        for si in range(seeds):
            p1, p2 = pairs[(si + run) % len(pairs)]
            run += 1
            if shots and not any(sh[0] == mode and sh[1] == si for sh in shots):
                continue                      # a shots-only run: skip matches with nothing to shoot
            last_f = max((sh[2] for sh in shots if sh[0] == mode and sh[1] == si), default=None) if shots else None
            SB._LIVE_FW.clear()
            HL._HEADS.clear()
            sim, sfx = make_match(p1, p2, 300 + si, headless=True, mode=mode)
            for w in sim.wrestlers:
                w.control = "CPU"
            director = CameraDirector(aspect=16 / 9)
            director.snap(SB.focus_points(sim))
            prev: dict = {}
            for f in range(frames):
                sim.step_fixed_tick(sim.clock.tick + 1, (0, 0, False), (0, 0, False), sfx)
                sim.clock.tick += 1
                cam = director.update(1 / 60, SB.focus_points(sim))
                SB.scene(sim, cam)
                items = SB.take_live()
                by_id = {it.get("wid", it["legend"]): it for it in items}
                for w in sim.wrestlers:
                    leg = str(w.roster_id)
                    it = by_id.get(id(w)) or next((x for x in items if x["legend"] == leg), None)
                    if it is None:
                        prev.pop(id(w), None)
                        continue
                    ref = refs.get(leg) or refs.setdefault(leg, RigRef(get_live_rig(leg)))
                    M = _M(np.asarray(it["foot"], float), float(it["facing"]))
                    P = {b: ref.rig.bone_world(b, it["skin"], M) for b in BONES}
                    _f, floor_z = SB._foot_world(w.x, w.y, 0.0, w.outside_ring)
                    meas = measure_legs(P, ref, float(floor_z))
                    for s_, mr in measure_rot(it["skin"], ref).items():
                        meas[s_].update(mr)
                    fw = SB._LIVE_FW.get(id(w))
                    st, md = str(w.state), str(getattr(fw, "mode", ""))
                    tag = dict(legend=leg, mode_match=mode, seed=si, frame=f, state=st, fw=md,
                               t=round(float(getattr(w, "state_time", 0.0)), 2))
                    found = {}
                    for s in ("Left", "Right"):
                        leg_frames += 1
                        state_frames[st] += 1
                        for k, ex in violations(meas[s]).items():
                            found[(k, s)] = ex
                    c = meas["cross"]
                    if min(c.values()) < LIMITS["cross_in"]:
                        found[("cross", "both")] = LIMITS["cross_in"] - min(c.values())
                    elif st not in ("down", "floor_flat", "floor_seated", "pin_vic", "throw_vic"):
                        hw = float(np.linalg.norm(P["LeftUpLeg"] - P["RightUpLeg"]))
                        lim_t = dict(LIMITS["touch_in"], thigh=LIMITS["touch_in"]["thigh"] * hw)
                        tk = max(lim_t[k] - c[k] for k in c)
                        if tk > 0:
                            found[("touch", "both")] = tk
                    # planted foot sliding: on the mat, the lower foot, moving along the mat
                    pv = prev.get(id(w))
                    if pv is not None:
                        for s in ("Left", "Right"):
                            o = "Right" if s == "Left" else "Left"
                            a0, a1 = pv[s + "Foot"], P[s + "Foot"]
                            t0, t1 = pv[s + "ToeBase"], P[s + "ToeBase"]
                            fz = float(floor_z)
                            low = max(float(a1[2]), float(t1[2])) - fz < 4.5 and min(float(a1[2]), float(t1[2])) - fz < 2.0
                            lower = min(float(a1[2]), float(t1[2])) <= min(float(P[o + "Foot"][2]), float(P[o + "ToeBase"][2])) + 0.3
                            if low and lower and st not in ("down", "floor_flat", "floor_seated"):
                                sp = 60.0 * min(float(np.linalg.norm((a1 - a0)[:2])), float(np.linalg.norm((t1 - t0)[:2])))
                                if LIMITS["slide_in_s"] < sp < 1200.0:
                                    found[("slide", s)] = sp - LIMITS["slide_in_s"]
                    prev[id(w)] = P
                    for (k, s), ex in found.items():
                        counts[k] += 1
                        by_state[k][st] += 1
                        by_mode[k][md] += 1
                        wl = worst[k]
                        if len(wl) < 4000:
                            wl.append(dict(tag, side=s, excess=round(float(ex), 1)))
                    if shooter is not None and (mode, si, f, leg) in shots:
                        lbl = f"{leg} {st} / {md} t={tag['t']}  ({mode} s{si} f{f})\n" + "  ".join(
                            f"{k}:{s_[0]} +{e:.0f}" for (k, s_), e in found.items())
                        for s_ in ("Left", "Right"):
                            mm = meas[s_]
                            lbl += (f"\n{s_[0]}: knee {mm['knee_flex']:.0f} hipF {mm['hip_flex']:.0f} abd {mm['hip_abd']:.0f} "
                                    f"hipTw {mm['hip_twist']:.0f} kneeSide {mm['knee_side']:.0f} kneeTw {mm['knee_twist']:.0f} "
                                    f"ank {mm['ankle_dev']:.0f} roll {mm['foot_roll']:.0f} turn {mm['foot_turn']:.0f}")
                        shooter.shoot(it, P["Hips"], float(it["facing"]), lbl, f"{mode}_s{si}_f{f}_{leg}")
                    if keep_frames and found:
                        kept.append(dict(tag, found={f"{k}:{s}": round(float(e), 1) for (k, s), e in found.items()}))
                if getattr(sim.match, "is_victory", False) and f > 600:
                    break
                if last_f is not None and f >= last_f:
                    break
    rate = {k: round(1000.0 * counts[k] / max(1, leg_frames), 2) for k in CHECKS}
    res = {"leg_frames": leg_frames, "counts": dict(counts), "per_1000": rate,
           "by_state": {k: v.most_common(8) for k, v in by_state.items()},
           "by_mode": {k: v.most_common(8) for k, v in by_mode.items()},
           "worst": {k: sorted(v, key=lambda d: -d["excess"])[:8] for k, v in worst.items()},
           "examples": {k: {st_: sorted([d for d in v if d["state"] == st_], key=lambda d: -d["excess"])[:3]
                            for st_ in {d["state"] for d in v}} for k, v in worst.items()},
           "state_frames": state_frames.most_common()}
    if keep_frames:
        res["frames"] = kept
    if verbose:
        print(f"{leg_frames} leg-frames ({', '.join(modes)}; {seeds} seeds each)")
        for k in CHECKS:
            if counts[k]:
                top = ", ".join(f"{s} {n}" for s, n in by_state[k].most_common(4))
                fwm = ", ".join(f"{s or '-'} {n}" for s, n in by_mode[k].most_common(3))
                print(f"  {k:13s} {rate[k]:7.2f}/1000  ({counts[k]})   states: {top}   fw: {fwm}")
        for k in CHECKS:
            for d in res["worst"].get(k, [])[:3]:
                print(f"  worst {k:12s} +{d['excess']:5.1f}  {d['legend']:10s} {d['side']:5s} {d['state']:14s} {d['fw']:12s} t={d['t']}  ({d['mode_match']} s{d['seed']} f{d['frame']})")
    return res


def audit_moves(pairs=(("hogan", "vader"), ("hbk", "hogan")), verbose: bool = True) -> dict:
    """Every paired move (render3d.grapple_library), stepped at 60 fps on each body pair: the same
    checks on the attacker's and the victim's legs (slides excepted: anim_review_sheet has them)."""
    from render3d import grapple_library as GL
    from render3d.live_rig import get_live_rig
    import anim_review_sheet as ARS
    counts: Counter = Counter()
    by_move: dict = defaultdict(Counter)
    worst: dict = defaultdict(list)
    leg_frames = 0
    refs = {}
    for gid in GL.GRAPPLE_LIBRARY:
        gdef = GL.get_grapple(gid)
        for a, v in pairs:
            ar, vr = get_live_rig(a), get_live_rig(v)
            gs: dict = {}
            for p_ in ARS._frames(gdef):
                r = GL.evaluate_grapple_pair(gdef, p_, ar, vr, ARS.ORIGIN, ARS.FLOOR, t_clock=p_ * gdef.duration_s,
                                             grip_state=gs)
                for who, rig, skin, foot, face in (("atk", ar, r["atk_skin"], r["atk_foot"], r["atk_facing"]),
                                                   ("vic", vr, r["vic_skin"], r["vic_foot"], r["vic_facing"])):
                    ref = refs.get(rig.legend) or refs.setdefault(rig.legend, RigRef(rig))
                    M = _M(np.asarray(foot, float), float(face))
                    P = {b: rig.bone_world(b, skin, M) for b in BONES}
                    meas = measure_legs(P, ref, ARS.FLOOR)
                    for s_, mr in measure_rot(skin, ref).items():
                        meas[s_].update(mr)
                    for s_ in ("Left", "Right"):
                        leg_frames += 1
                        for k, ex in violations(meas[s_]).items():
                            counts[k] += 1
                            by_move[k][f"{gid}:{who}"] += 1
                            worst[k].append(dict(gid=gid, pair=f"{a}:{v}", who=who, side=s_, p=round(p_, 3),
                                                 excess=round(float(ex), 1)))
                    if min(meas["cross"].values()) < LIMITS["cross_in"]:
                        counts["cross"] += 1
                        by_move["cross"][f"{gid}:{who}"] += 1
    rate = {k: round(1000.0 * counts[k] / max(1, leg_frames), 2) for k in CHECKS}
    res = {"leg_frames": leg_frames, "counts": dict(counts), "per_1000": rate,
           "by_move": {k: v.most_common(10) for k, v in by_move.items()},
           "worst": {k: sorted(v, key=lambda d: -d["excess"])[:6] for k, v in worst.items()}}
    if verbose:
        print(f"{leg_frames} leg-frames over {len(GL.GRAPPLE_LIBRARY)} paired moves x {len(pairs)} pairs")
        for k in CHECKS:
            if counts[k]:
                top = ", ".join(f"{m} {n}" for m, n in by_move[k].most_common(4))
                print(f"  {k:13s} {rate[k]:7.2f}/1000  ({counts[k]})   {top}")
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--frames", type=int, default=3600)
    ap.add_argument("--modes", default="singles")
    ap.add_argument("--json", default=None)
    ap.add_argument("--shots", default="", help="mode:seed:frame:legend,... close-ups to render")
    ap.add_argument("--shot-dir", default=str(ROOT / "screenshots" / "leg_audit"))
    ap.add_argument("--moves", action="store_true", help="audit the paired moves instead of matches")
    a = ap.parse_args()
    if a.moves:
        res = audit_moves()
        if a.json:
            Path(a.json).write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
        return 0
    shots = set()
    for tok in filter(None, a.shots.split(",")):
        m_, s_, f_, l_ = tok.split(":")
        shots.add((m_, int(s_), int(f_), l_))
    res = audit(a.seeds, a.frames, tuple(m for m in a.modes.split(",") if m), shots=shots or None,
                shot_dir=a.shot_dir)
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
