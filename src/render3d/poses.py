"""Game-joint pose library for the real-time 3D wrestlers.

A pose is a dict of joint positions in figure space (inches): x right, y forward (the way the
wrestler faces), z up. `rig_solver.RuntimeRigSolver.solve()` retargets it onto the 52-bone
MakeHuman rig of any body build, so one pose serves cruiserweights and super-heavyweights alike.

`pose()` is adapted from Baseball Pro's render/figure3d.py and adds a stance width and a torso
twist, which a wrestling stance needs.
"""
from __future__ import annotations

import math

R2D = math.pi / 180.0

Joints = dict[str, tuple[float, float, float]]


def _norm(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / n for c in v)


def _add(a, b, k=1.0):
    return (a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k)


def pose(lean: float = 8.0,
         legs=((10, 20), (-6, 14)),
         arms=((20, 10, 60), (20, 10, 60)),
         stance_w: float = 0.0,
         twist: float = 0.0,
         head_pitch: float = 0.0,
         ground: bool = True) -> Joints:
    """Joints for a figure facing +y.

    lean: torso pitch forward (deg). legs: (hip pitch forward, knee flex) for L/R (deg).
    arms: (shoulder pitch forward from hanging, abduction out, elbow flex[, forearm inward 0..1]).
    stance_w: extra feet spread (inches, each foot). twist: chest yaw vs. hips (deg, + = left).
    head_pitch: nod down (deg, + = chin down).
    """
    a = lean * R2D

    def up(L, x=0.0, fwd=0.0):
        return (x, fwd * math.cos(a) + L * math.sin(a), L * math.cos(a) - fwd * math.sin(a))

    tw = twist * R2D

    def twisted(p):
        # Rotate an upper-body point about the vertical axis through the pelvis.
        x, y, z = p
        return (x * math.cos(tw) - y * math.sin(tw), x * math.sin(tw) + y * math.cos(tw), z)

    j: dict = {"pelvis": (0.0, 0.0, 0.0), "belly": up(7.5)}
    j["chest"] = twisted(up(15.2, fwd=0.6))
    j["neck"] = twisted(up(22.5))
    hp = head_pitch * R2D
    ah = a + hp
    j["head"] = twisted(_add(up(22.5), (0.0, 1.2 * math.cos(ah) + 7.0 * math.sin(ah),
                                         7.0 * math.cos(ah) - 1.2 * math.sin(ah))))
    for side, s in (("L", -1), ("R", 1)):
        sh = twisted(up(20.8, x=10.2 * s))
        j["sh" + side] = sh
        spec = arms[0 if s < 0 else 1]
        sp, ab, el = [v * R2D for v in spec[:3]]
        inward = spec[3] if len(spec) > 3 else 0.0
        d1 = twisted(_norm((s * math.sin(ab), math.sin(sp) * math.cos(ab), -math.cos(sp) * math.cos(ab))))
        elbow = _add(sh, d1, 12.8)
        d2 = twisted(_norm((s * (math.sin(ab) * 0.6 - inward), math.sin(sp + el) * math.cos(ab),
                            -math.cos(sp + el) * math.cos(ab))))
        j["el" + side] = elbow
        j["ha" + side] = _add(elbow, d2, 11.2)
        lp, kn = [v * R2D for v in legs[0 if s < 0 else 1]]
        hip = (4.6 * s, 0.0, -1.5)
        knee = _add(hip, (s * stance_w * 0.5 / 16.2, math.sin(lp), -math.cos(lp)), 16.2)
        ank = _add(knee, (s * stance_w * 0.5 / 15.8, math.sin(lp - kn), -math.cos(lp - kn)), 15.8)
        j["hip" + side], j["kn" + side], j["an" + side] = hip, knee, ank
        j["to" + side] = _add(ank, (s * 0.6, 4.4, -1.1))
    if ground:
        low = min(j["anL"][2], j["anR"][2], j["toL"][2] + 0.5, j["toR"][2] + 0.5)
        j = {k: (v[0], v[1], v[2] + 3.0 - low) for k, v in j.items()}
    return j


def lerp_pose(p0: Joints, p1: Joints, t: float) -> Joints:
    t = max(0.0, min(1.0, t))
    return {k: (p0[k][0] + (p1[k][0] - p0[k][0]) * t,
                p0[k][1] + (p1[k][1] - p0[k][1]) * t,
                p0[k][2] + (p1[k][2] - p0[k][2]) * t) for k in p0}


def shift(p: Joints, dx=0.0, dy=0.0, dz=0.0) -> Joints:
    return {k: (v[0] + dx, v[1] + dy, v[2] + dz) for k, v in p.items()}


# ---------------------------------------------------------------------------------------------
# Wrestling poses
# ---------------------------------------------------------------------------------------------
def stance(breath: float = 0.0) -> Joints:
    """Squared-up ready stance: knees bent, hands up and forward. breath in [0,1) is a slow cycle."""
    b = math.sin(breath * 2.0 * math.pi)
    return pose(lean=14 + 1.5 * b,
                legs=((22, 34), (8, 26)),
                arms=((42 + 3 * b, 26, 88, 0.35), (38 + 3 * b, 26, 92, 0.35)),
                stance_w=7.0, twist=-6.0, head_pitch=4.0)


# ---------------------------------------------------------------------------------------------
# Living wrestling stance (Phase 3 of the animation pass): crouched, guard up, weight shifting.
# ---------------------------------------------------------------------------------------------
_PLANTED = ("anL", "anR", "toL", "toR")
_KNEES = ("knL", "knR")


def _upper_shift(j: Joints, dx=0.0, dy=0.0, dz=0.0) -> Joints:
    """Move the body over planted feet: feet stay, knees follow half way (the rig IK bends them)."""
    out = {}
    for k, v in j.items():
        f = 0.0 if k in _PLANTED else (0.5 if k in _KNEES else 1.0)
        out[k] = (v[0] + dx * f, v[1] + dy * f, v[2] + dz * f)
    return out


def _move_joints(j: Joints, keys, dx=0.0, dy=0.0, dz=0.0) -> Joints:
    out = dict(j)
    for k in keys:
        x, y, z = out[k]
        out[k] = (x + dx, y + dy, z + dz)
    return out


def _hunch(j: Joints, amt: float) -> Joints:
    """Shoulders up and forward, head pushed forward: the grappler's coiled posture."""
    out = _move_joints(j, ("shL", "shR"), dy=0.9 * amt, dz=1.1 * amt)
    out = _move_joints(out, ("neck",), dy=0.8 * amt, dz=0.2 * amt)
    return _move_joints(out, ("head",), dy=1.6 * amt, dz=-0.4 * amt)


def stance_style(seed: int) -> tuple[float, float, float]:
    """Per-wrestler (crouch depth 0..1, guard height 0..1, phase offset) so no two idle alike."""
    h = (seed * 2654435761) & 0xFFFFFFFF
    return (0.35 + 0.5 * ((h >> 4) & 255) / 255.0, 0.3 + 0.6 * ((h >> 12) & 255) / 255.0,
            ((h >> 20) & 1023) / 1023.0 * 6.283)


def wrestling_stance(t: float, seed: int = 0, crouch: float | None = None, guard: float | None = None) -> Joints:
    """Ready stance at time t (seconds): staggered wide base, knees bent, hunched, hands up at
    chest height with elbows out. Layered motion: breathing, a slow side-to-side weight shift, a
    small knee bounce and independent hand fidgets, so the body is never frozen."""
    c0, g0, ph = stance_style(seed)
    c = c0 if crouch is None else crouch
    g = g0 if guard is None else guard
    tt = t + ph
    j = pose(lean=18 + 10 * c,
             legs=((26 + 10 * c, 38 + 18 * c), (-2 - 4 * c, 26 + 12 * c)),
             arms=((34 + 12 * g, 30, 62 + 8 * g, 0.40), (30 + 12 * g, 28, 66 + 8 * g, 0.40)),
             stance_w=9.0 + 3.0 * c, twist=-8.0, head_pitch=-10.0 - 6 * c)
    j = _hunch(j, 0.7 + 0.5 * c)
    shift_x = 1.5 * math.sin(tt * 0.95) + 0.4 * math.sin(tt * 2.3)
    bounce = -0.55 * (0.5 + 0.5 * math.sin(tt * 2.1))
    j = _upper_shift(j, dx=shift_x, dy=0.5 * math.sin(tt * 0.6), dz=bounce)
    j = _move_joints(j, ("haL",), dx=0.6 * math.sin(tt * 1.7), dz=0.9 * math.sin(tt * 1.3 + 1.0))
    j = _move_joints(j, ("haR",), dx=0.6 * math.sin(tt * 1.5 + 2.0), dz=0.9 * math.sin(tt * 1.1 + 2.5))
    j = _move_joints(j, ("head",), dx=-0.5 * shift_x)          # head stays on the opponent
    return breathe(j, tt * 0.32, 0.45)


SHUFFLE_STRIDE_IN = 8.0


def side_shuffle(phase: float, direction: int, t: float = 0.0, seed: int = 0) -> Joints:
    """Crouched circling step (feet never cross). The body glides sideways at a steady rate (root
    motion); in its frame the lead foot reaches out and plants during the first half of the cycle,
    the trail foot closes during the second. direction +1 = toward the wrestler's right.
    phase in [0,1) advances by one per SHUFFLE_STRIDE_IN of travel."""
    p = phase % 1.0
    s = 1.0 if direction > 0 else -1.0
    lead, trail = ("R", "L") if direction > 0 else ("L", "R")

    def ease(x):
        x = max(0.0, min(1.0, x))
        return x * x * (3.0 - 2.0 * x)
    L = SHUFFLE_STRIDE_IN
    lead_rel = s * (L * ease(2.0 * p) - L * p)
    trail_rel = s * (L * ease(2.0 * p - 1.0) - L * p)
    lift_l = 1.5 * math.sin(math.pi * min(1.0, 2.0 * p))
    lift_t = 1.3 * math.sin(math.pi * max(0.0, 2.0 * p - 1.0))
    j = wrestling_stance(t, seed)
    j = _move_joints(j, ("an" + lead, "to" + lead), dx=lead_rel, dz=lift_l)
    j = _move_joints(j, ("kn" + lead,), dx=lead_rel * 0.55, dz=lift_l * 0.5)
    j = _move_joints(j, ("an" + trail, "to" + trail), dx=trail_rel, dz=lift_t)
    j = _move_joints(j, ("kn" + trail,), dx=trail_rel * 0.55, dz=lift_t * 0.5)
    return _upper_shift(j, dz=-0.5 * abs(math.sin(2.0 * math.pi * p)))


def stalk(phase: float, t: float = 0.0, seed: int = 0, backward: bool = False, guard: float = 1.0) -> Joints:
    """In-ring walk. guard 1 = closing on the opponent (crouched, hands up, still swinging a
    little); guard 0 = walking the ring (natural stride and arm swing)."""
    w = walk(1.0 - phase if backward else phase, speed=0.72)
    st = wrestling_stance(t, seed)
    j = {k: w[k] for k in w}
    for k in ("shL", "shR", "elL", "elR", "haL", "haR", "chest", "neck", "head"):
        j[k] = st[k]
    j = lerp_pose(w, j, 0.62 * max(0.0, min(1.0, guard)))
    j = _hunch(j, 0.15 + 0.3 * guard)
    # counter-rotating shoulders and a heavier step bounce
    p2 = 2.0 * math.pi * phase
    sw = math.sin(p2) * (1.6 - 0.6 * guard)
    j = _move_joints(j, ("shL", "elL"), dy=sw)
    j = _move_joints(j, ("shR", "elR"), dy=-sw)
    return _upper_shift(j, dz=-0.9 * abs(math.cos(p2)))


def walk(phase: float, speed: float = 1.0) -> Joints:
    """Natural, upright athletic walk cycle matching real human biomechanics:
    upright torso, relaxed hanging pendulum arm swing, crisp heel-first strike with
    dorsiflexed toes, flat mid-stance roll, ball-of-foot push-off, and clean swing knee bend.
    phase in [0,1). speed scales stride.
    """
    p = phase * 2.0 * math.pi
    sw = 28.0 * speed
    hl = sw * math.sin(p)
    hr = -sw * math.sin(p)
    # Knee: nearly straight (~5 deg) at heel-strike & push-off, ~10 deg loading cushion, ~43 deg mid-swing clearance
    kl = 5.0 + 39.0 * (max(0.0, math.cos(p + 0.15)) ** 1.3) * speed + 5.0 * max(0.0, math.sin(p - 0.6)) * speed
    kr = 5.0 + 39.0 * (max(0.0, math.cos(p + math.pi + 0.15)) ** 1.3) * speed + 5.0 * max(0.0, math.sin(p + math.pi - 0.6)) * speed
    # Relaxed hanging pendulum arms: centered near 0 deg (hanging down), swinging cleanly behind & ahead of hips
    al = -25.0 * math.sin(p) * speed
    ar = 25.0 * math.sin(p) * speed
    el_l = 14.0 + 8.0 * max(0.0, -math.sin(p)) * speed
    el_r = 14.0 + 8.0 * max(0.0, math.sin(p)) * speed
    j = pose(lean=4.5, legs=((hl, kl), (hr, kr)),
             arms=((2.0 + al, 10.5, el_l, 0.04), (2.0 + ar, 10.5, el_r, 0.04)),
             stance_w=2.0, twist=5.0 * math.sin(p) * speed, head_pitch=-1.0)
    # Heel-strike dorsiflexion (toes up) & push-off plantarflexion (heel raised on ball of foot)
    j = dict(j)
    for side, ph_s in (("L", p), ("R", p + math.pi)):
        hs = (max(0.0, math.sin(ph_s)) ** 1.5) * speed
        po = (max(0.0, -math.sin(ph_s)) ** 1.5) * speed
        tx, ty, tz = j["to" + side]
        j["to" + side] = (tx, ty - 0.35 * hs - 0.45 * po, tz + 1.65 * hs - 1.35 * po)
    # Natural vertical gait rhythm: highest at mid-stance, gentle dip at heel-strike/loading
    return shift(j, dz=-0.85 * abs(math.sin(p)) * speed)


def circle_step(phase: float, direction: int = 1) -> Joints:
    """Crouched side-step used when two wrestlers circle each other. direction +1 = to his right."""
    p = phase * 2.0 * math.pi
    st = stance(phase * 0.5)
    open_amt = 0.5 + 0.5 * math.sin(p)
    w = 4.0 + 6.0 * open_amt
    j = pose(lean=14, legs=((20, 32 + 6 * open_amt), (8, 24 + 6 * (1 - open_amt))),
             arms=((42, 26, 88, 0.35), (38, 26, 92, 0.35)), stance_w=w, twist=-6.0, head_pitch=4.0)
    j = shift(j, dz=-0.5 * open_amt)
    return lerp_pose(st, j, 0.85)


def tie_up(t: float = 1.0, dist: float = 29.0) -> Joints:
    """Collar-and-elbow tie-up against an opponent `dist` inches away (pelvis to pelvis) doing
    the same: left hand cups the back of his neck, right hand grips his left elbow, foreheads
    close, hips back. Hand targets are placed in this figure's frame and solved by the rig IK.
    t blends from stance (0) into the full tie-up (1)."""
    lean = 30.0
    tie = pose(lean=lean, legs=((30, 30), (-2, 14)),
               arms=((70, 10, 60, 0.3), (60, 20, 70, 0.4)),
               stance_w=9.0, twist=-8.0, head_pitch=16.0)
    pz = tie["pelvis"][2]
    a = lean * R2D
    # Opponent (mirrored, facing us from +y) neck and left elbow, in our frame.
    opp_neck = (0.0, dist - 22.5 * math.sin(a), pz + 22.5 * math.cos(a))
    opp_elbow = (7.5, dist - 13.0, pz + 9.0)
    targets = {"L": (opp_neck[0] - 0.5, opp_neck[1] + 1.8, opp_neck[2] + 1.0),
               "R": (opp_elbow[0] + 1.0, opp_elbow[1] - 1.5, opp_elbow[2])}
    for side, s_ in (("L", -1.0), ("R", 1.0)):
        sh = tie["sh" + side]
        ha = targets[side]
        mid = ((sh[0] + ha[0]) / 2 + s_ * 4.5, (sh[1] + ha[1]) / 2 - 1.0, (sh[2] + ha[2]) / 2 - 5.0)
        tie["ha" + side] = ha
        tie["el" + side] = mid
    return lerp_pose(stance(), tie, t)


def ref_idle(breath: float = 0.0) -> Joints:
    b = math.sin(breath * 2.0 * math.pi)
    return pose(lean=6 + b, legs=((6, 10), (-2, 8)),
                arms=((12, 12, 30, 0.2), (12, 12, 30, 0.2)), stance_w=6.0, head_pitch=6.0)


# ---------------------------------------------------------------------------------------------
# Match-state poses (Phase 3 bridge: one representative pose per sim state; the full move
# library arrives in Phase 8)
# ---------------------------------------------------------------------------------------------
def tilt(j: Joints, deg: float, lift: float = 0.0) -> Joints:
    """Tip a whole pose forward about the pelvis by `deg` (90 = face down, -90 = face up, head
    toward +y / -y), then rest it on the mat (plus `lift`)."""
    a = -deg * R2D
    ca, sa = math.cos(a), math.sin(a)
    px, py, pz = j["pelvis"]
    out = {}
    for k, (x, y, z) in j.items():
        y, z = y - py, z - pz
        out[k] = (x, y * ca - z * sa, y * sa + z * ca)
    low = min(v[2] for v in out.values())
    return {k: (v[0], v[1], v[2] - low + 3.5 + lift) for k, v in out.items()}


def run(phase: float) -> Joints:
    """Running stride (rope runs, charges)."""
    p = phase * 2.0 * math.pi
    hl, hr = 38.0 * math.sin(p), -38.0 * math.sin(p)
    kl = 20 + 60 * max(0.0, math.sin(p + 1.9))
    kr = 20 + 60 * max(0.0, math.sin(p + 1.9 + math.pi))
    j = pose(lean=18, legs=((hl, kl), (hr, kr)),
             arms=((-30 * math.sin(p) + 20, 14, 90, 0.2), (30 * math.sin(p) + 20, 14, 90, 0.2)),
             stance_w=1.0, twist=8.0 * math.sin(p))
    return shift(j, dz=1.5 * abs(math.sin(p)))


def down_face_up(breath: float = 0.0) -> Joints:
    b = math.sin(breath * 2.0 * math.pi)
    j = pose(lean=0, legs=((4, 10), (-2, 22)), arms=((10, 30 + 3 * b, 20), (6, 26, 30)), stance_w=4.0,
             head_pitch=-6.0, ground=False)
    return tilt(j, -90.0)


def down_face_down() -> Joints:
    j = pose(lean=0, legs=((-4, 12), (2, 6)), arms=((150, 40, 30), (40, 20, 20)), stance_w=5.0,
             head_pitch=20.0, ground=False)
    return tilt(j, 90.0)


def getup(t: float) -> Joints:
    """Rising from the mat: face-up -> seated -> kneeling -> standing, t in [0, 1]."""
    sit = pose(lean=20, legs=((88, 30), (80, 120)), arms=((20, 30, 10), (-20, 20, 10)), ground=True)
    kneel = pose(lean=25, legs=((70, 130), (60, 60)), arms=((40, 10, 40), (60, 10, 20)), stance_w=4.0)
    if t < 0.33:
        return lerp_pose(down_face_up(), sit, t / 0.33)
    if t < 0.66:
        return lerp_pose(sit, kneel, (t - 0.33) / 0.33)
    return lerp_pose(kneel, stance(), (t - 0.66) / 0.34)


def punch(t: float) -> Joints:
    """Forearm/punch: wind-up, extend at t~0.45, recover."""
    ext = math.sin(min(1.0, t / 0.9) * math.pi)
    return pose(lean=14 + 8 * ext, legs=((22, 30), (0, 18)),
                arms=((42, 26, 88, 0.35), (40 + 50 * ext, 10, 92 - 80 * ext, 0.15)),
                stance_w=7.0, twist=-6.0 - 22.0 * ext, head_pitch=4.0)


def kick(t: float) -> Joints:
    """Front kick: chamber, extend at t~0.5, recover."""
    ext = math.sin(min(1.0, t / 0.9) * math.pi)
    return pose(lean=6 - 10 * ext, legs=((10, 20), (20 + 70 * ext, 90 - 80 * ext)),
                arms=((30, 30, 80, 0.3), (30, 30, 80, 0.3)), stance_w=4.0)


def hit_recoil(t: float) -> Joints:
    k = math.sin(min(1.0, t) * math.pi)
    return pose(lean=14 - 22 * k, legs=((10, 26), (-14, 20)), arms=((20, 30, 60), (25, 35, 50)),
                stance_w=6.0, twist=10 * k, head_pitch=-20 * k)


def dizzy(phase: float) -> Joints:
    s = math.sin(phase * 2.0 * math.pi)
    return pose(lean=22, legs=((20, 40), (10, 34)), arms=((10, 20 + 6 * s, 30), (14, 22, 30)),
                stance_w=8.0, twist=12 * s, head_pitch=24.0)


# ---------------------------------------------------------------------------------------------
# Selling (Phase 6): damage shown by the body instead of a health bar
# ---------------------------------------------------------------------------------------------
def breathe(j: Joints, phase: float, amp: float) -> Joints:
    """Heaving chest: shoulders, chest, neck and head rise and fall (amp in inches)."""
    lift = amp * (0.5 + 0.5 * math.sin(phase * 2.0 * math.pi))
    out = dict(j)
    for k, share in (("chest", 0.7), ("neck", 0.9), ("head", 1.0), ("shL", 0.9), ("shR", 0.9),
                     ("elL", 0.6), ("elR", 0.6), ("haL", 0.4), ("haR", 0.4)):
        x, y, z = out[k]
        out[k] = (x, y, z + lift * share)
    return out


def hurt_stance(k: float, t: float, seed: int = 0) -> Joints:
    """Ready stance that degrades with wear k (0 fresh .. 1 spent): hunched, guard dropping, one hand
    holding the midsection, a slow stagger when badly hurt."""
    k = max(0.0, min(1.0, k))
    breath_rate = 0.30 + 0.55 * k
    fresh = wrestling_stance(t, seed)
    sway = math.sin(t * 1.35) * max(0.0, k - 0.55) * 2.2
    hurt = pose(lean=30, legs=((26, 44), (6, 30)),
                arms=((22, 18, 54, 0.3), (36, 6, 110, 0.85)),       # left arm hangs, right hand to the gut
                stance_w=9.0, twist=-10.0 + 10.0 * sway, head_pitch=22.0)
    j = lerp_pose(fresh, hurt, min(1.0, k * 1.15))
    j = breathe(j, t * breath_rate, 0.4 + 1.8 * k)
    return shift(j, dx=sway * 1.6)


def hurt_walk(phase: float, k: float, t: float) -> Joints:
    """Walk that gets heavier and limping with wear."""
    k = max(0.0, min(1.0, k))
    j = walk(phase, speed=0.55 * (1.0 - 0.35 * k))
    if k > 0.05:
        hunch = pose(lean=26, legs=((14, 30), (-8, 22)), arms=((18, 18, 50, 0.3), (34, 8, 100, 0.8)),
                     stance_w=3.0, head_pitch=18.0)
        j = lerp_pose(j, hunch, 0.45 * k)
        j = shift(j, dz=-1.4 * k * abs(math.sin(phase * 2.0 * math.pi)))      # limp dip
    return breathe(j, t * (0.3 + 0.5 * k), 0.3 + 1.2 * k)


# ---------------------------------------------------------------------------------------------
# Motion capture (look-and-animation step 4): CMU clips retargeted by tools/mocap_import.py.
# The procedural versions above stay as the fallback (and for anything mocap does not cover).
# ---------------------------------------------------------------------------------------------
from render3d import mocap as _mc  # noqa: E402

_proc_walk, _proc_run, _proc_getup = walk, run, getup
_proc_punch, _proc_kick, _proc_dizzy, _proc_hurt_walk = punch, kick, dizzy, hurt_walk

WALK_CYCLE_IN = _mc.stride_in("walk", 44.0) if _mc.available("walk") else 44.0
RUN_CYCLE_IN = _mc.stride_in("run", 70.0) if _mc.available("run") else 70.0


def _athletic_arm_swing(j: Joints, is_run: bool) -> Joints:
    """Layer natural counter-phase human arm pump onto mocap walk/run poses.

    Derives stride sign directly from symmetric ankle fore-aft separation (anL_y - anR_y) so
    opposite arm & leg always swing cleanly in counter-phase without mocap knee-tilt bias.
    """
    out = {n: list(v) for n, v in j.items()}
    an_diff = out["anL"][1] - out["anR"][1]
    span = 26.0 if is_run else 29.0
    s = max(-1.0, min(1.0, an_diff / span))
    # When walking (non-run), subtly turn torso shoulders against pelvis stride for human locomotion!
    chest_twist = -2.2 * s if not is_run else -3.0 * s
    if is_run:
        # Vigorous athletic sprint pump: bent elbows (~90 deg), hands driving from hip (-6 in) to chest (+16 in)!
        for side, sgn, drv in (("L", -1.0, -s), ("R", 1.0, s)):
            sh = out["sh" + side]
            sh_y = sh[1] + 2.0 * drv
            out["sh" + side] = [sh[0], sh_y, sh[2]]
            el_x = sh[0] + sgn * (2.4 - 0.6 * drv)
            el_y = sh_y + (-2.5 + 8.0 * drv)
            el_z = sh[2] - 10.8 + 2.2 * abs(drv)
            ha_x = sh[0] + sgn * (1.8 - 2.2 * max(0.0, drv))
            ha_y = el_y + (8.5 + 2.8 * drv)
            ha_z = el_z + (5.2 + 4.8 * drv)
            out["el" + side] = [el_x, el_y, el_z]
            out["ha" + side] = [ha_x, ha_y, ha_z]
    else:
        # Natural relaxed human walk arm swing (matching reference biomechanics):
        # arms hang straight down at mid-stance (drv=0) with soft ~14-18 deg elbow bend,
        # swinging smoothly from behind the hip to ahead of the thigh without pumping up to chest height.
        for side, sgn, drv in (("L", -1.0, -s), ("R", 1.0, s)):
            sh = out["sh" + side]
            sh_y = sh[1] + 1.6 * drv + (sgn * chest_twist * 0.22)
            out["sh" + side] = [sh[0], sh_y, sh[2]]
            el_x = sh[0] + sgn * 1.4
            el_y = sh_y + (-0.4 + 5.6 * drv)
            el_z = sh[2] - 12.4 + 1.1 * abs(drv)
            ha_x = sh[0] + sgn * (1.2 - 0.5 * max(0.0, drv))
            ha_y = el_y + (1.6 + 5.2 * drv)
            ha_z = el_z - 10.6 + 1.8 * max(0.0, drv) + 0.7 * abs(drv)
            out["el" + side] = [el_x, el_y, el_z]
            out["ha" + side] = [ha_x, ha_y, ha_z]
    # keep the figure's own arm bone lengths (the offsets above made the upper arm ~20 % short)
    global _ARM_LEN
    if _ARM_LEN is None:
        ref = pose()
        _ARM_LEN = (math.dist(ref["shL"], ref["elL"]), math.dist(ref["elL"], ref["haL"]))
    for side in ("L", "R"):
        sh, el, ha = out["sh" + side], out["el" + side], out["ha" + side]
        fore = [ha[i] - el[i] for i in range(3)]
        d = math.dist(sh, el) or 1.0
        el = [sh[i] + (el[i] - sh[i]) * _ARM_LEN[0] / d for i in range(3)]
        d = math.hypot(*fore) or 1.0
        out["el" + side] = el
        out["ha" + side] = [el[i] + fore[i] * _ARM_LEN[1] / d for i in range(3)]
    return out


_ARM_LEN = None


def _amplify_walk_stride(j: Joints, stride_k: float = 1.28) -> Joints:
    """Extend fore-aft mocap leg reach smoothly so walk cycle covers natural ~50 in,
    with crisp heel-strike toe-up dorsiflexion and ball-of-foot push-off roll."""
    out = {n: list(v) for n, v in j.items()}
    py = out["pelvis"][1]
    spread = abs(out["anL"][1] - out["anR"][1]) / 24.0
    pel_dip = 0.55 * min(1.2, spread)
    for k in ("pelvis", "belly", "chest", "neck", "head", "shL", "shR", "elL", "elR", "haL", "haR", "hipL", "hipR"):
        out[k][2] -= pel_dip
    for side in ("L", "R"):
        kn, an, to = out["kn" + side], out["an" + side], out["to" + side]
        kn[1] = py + (kn[1] - py) * (0.5 + 0.5 * stride_k)
        kn[2] -= pel_dip * 0.5
        dy_toe = to[1] - an[1]
        an[1] = py + (an[1] - py) * stride_k
        to[1] = an[1] + dy_toe
        # Heel-strike dorsiflexion (front foot toe pitched up) & push-off plantarflexion (rear heel raised)
        rel_y = (an[1] - py) / 14.0
        if rel_y > 0.25:
            hs = min(1.0, (rel_y - 0.25) / 0.75)
            to[2] += 1.55 * hs
            to[1] -= 0.30 * hs
        elif rel_y < -0.25:
            po = min(1.0, (-rel_y - 0.25) / 0.75)
            to[2] -= 1.25 * po
            to[1] -= 0.35 * po
    return out


def _set_fig_foot_pitch(out: Joints, side: str, pitch_deg: float, toe_out_deg: float = 7.0) -> None:
    """Place `toL`/`toR` at exact figure-space foot length & pitch (`-14.0 deg` = flat sole on mat,
    since `live_rig` adds `foot_drop` (~34 deg) to align the model's steeper ankle->ball bone)."""
    an = out["an" + side]
    sgn = 1.0 if side == "R" else -1.0
    yaw = math.radians(sgn * toe_out_deg)
    pit = math.radians(pitch_deg)
    foot_len = 4.54  # exact figure-space ankle->toe length (hypot(4.4, 1.1))
    horiz = foot_len * math.cos(pit)
    out["to" + side] = [
        an[0] + math.sin(yaw) * horiz,
        an[1] + math.cos(yaw) * horiz,
        an[2] + math.sin(pit) * foot_len,
    ]


def _shape_gait_legs(out: Joints, is_run: bool = False) -> None:
    """Biomechanical lower-leg & boot-pitch shaping for `meshy_glb` walk/run clips:
    1. Eliminates double-dropped `-80 deg` ballet tip-toeing by authoring true figure-space
       heel-strike -> flat mid-stance (-14 deg) -> controlled toe-off pitch.
    2. Tames excessive rear-heel butt-kick lift so heavyweights look grounded and athletic."""
    py = out["pelvis"][1]
    floor_z = min(out["anL"][2], out["anR"][2])
    if is_run:
        # Heavy pro-wrestler rope charge: cap cartoon butt-kick ankle height (~14.5 in max,
        # never 27 in above the knee) and keep rear leg sweep compact & powerful.
        for side in ("L", "R"):
            an = out["an" + side]
            kn = out["kn" + side]
            if an[2] > 10.0:
                excess = an[2] - 10.0
                dz = excess * 0.72
                an[2] -= dz
                kn[2] += min(2.2, dz * 0.18)
            if an[1] < py - 16.5:
                dy_fix = (py - 16.5) - an[1]
                an[1] += dy_fix * 0.65
                kn[1] += dy_fix * 0.25
        floor_z = min(out["anL"][2], out["anR"][2])
        for side in ("L", "R"):
            an = out["an" + side]
            rel_y = an[1] - py
            lift = max(0.0, an[2] - floor_z)
            # Flat sole in figure space = -14.0 deg
            if lift < 2.2 and rel_y > 3.0:
                # Athletic forefoot/midfoot strike rolling flat
                hs = min(1.0, (rel_y - 3.0) / 8.0)
                pitch = -14.0 + 7.5 * hs
            elif rel_y < -5.5:
                # Controlled push-off plantarflexion (never vertical tip-toe)
                po = min(1.0, (-rel_y - 5.5) / 10.5)
                pitch = -14.0 - 16.0 * po
            elif lift >= 2.2:
                # Swing phase: slight dorsiflexion when driving forward, mild trail behind
                pitch = -11.5 if rel_y >= -2.0 else -20.0
            else:
                # Full weight-bearing mid-stance: flat sole on canvas
                pitch = -14.0
            _set_fig_foot_pitch(out, side, pitch, toe_out_deg=5.0)
    else:
        # Grounded pro-wrestler walk: tame prancing high rear-heel kick (> 6.3 in)
        for side in ("L", "R"):
            an = out["an" + side]
            kn = out["kn" + side]
            if an[2] > 6.3:
                excess = an[2] - 6.3
                an[2] -= excess * 0.62
                kn[2] -= excess * 0.16
        floor_z = min(out["anL"][2], out["anR"][2])
        for side in ("L", "R"):
            an = out["an" + side]
            rel_y = an[1] - py
            lift = max(0.0, an[2] - floor_z)
            if rel_y > 4.0:
                # Heel-strike dorsiflexion: front heel lands first, then rolls flat into mid-stance
                hs = min(1.0, (rel_y - 4.0) / 8.5)
                pitch = -14.0 + 13.0 * hs * max(0.25, 1.0 - lift / 5.0)
            elif rel_y < -4.5:
                # Rear push-off: smooth heel peel (~14 deg), never ballet pointe
                po = min(1.0, (-rel_y - 4.5) / 8.5)
                pitch = -14.0 - 14.5 * po
            elif lift >= 1.6:
                # Mid-swing clearance: level-to-slightly-dorsiflexed boot
                pitch = -12.0
            else:
                # Full weight-bearing stance: 100% flat sole on the mat
                pitch = -14.0
            _set_fig_foot_pitch(out, side, pitch, toe_out_deg=7.5)


def walk(phase: float, speed: float = 1.0) -> Joints:  # noqa: F811
    if not _mc.available("walk"):
        return _proc_walk(phase, speed)
    meta = _mc._load().get("walk", {}).get("meta", {})
    if meta.get("source") == "meshy_glb":
        # Human pro-wrestling athletic walk built on the Meshy Mixamo gait:
        # adds genuine lateral pelvic weight transfer over the planted foot, subtle athletic
        # forward carriage & knee softness, true heel-to-toe foot mechanics, counter-rotating
        # shoulders, and naturally bent elbows (exact bone lengths).
        from render3d.alive import HIPS, UPPER, _pitch_about
        j = _mc.sample("walk", phase)
        out = {n: list(v) for n, v in j.items()}
        py = out["pelvis"][1]
        if speed < 0.85:
            sk = max(0.45, speed / 0.85)
            for side in ("L", "R"):
                for k in ("kn" + side, "an" + side, "to" + side):
                    out[k][1] = py + (out[k][1] - py) * sk
        # 1. Lateral weight transfer toward the supporting foot (ph=0.0 R midstance -> +x, ph=0.5 L -> -x)
        ph2 = 2.0 * math.pi * (phase % 1.0)
        sway_x = 1.15 * math.cos(ph2) * max(0.35, min(1.0, speed))
        crouch_dz = -0.65
        for n in HIPS:
            out[n][0] += sway_x
            out[n][2] += crouch_dz
        for n in UPPER:
            out[n][0] += sway_x * 0.65
            out[n][2] += crouch_dz
        for n in ("knL", "knR"):
            out[n][0] += sway_x * 0.35
            out[n][1] += 0.65
            out[n][2] += crouch_dz * 0.45
        # True heel-strike -> flat -> toe-off foot pitch & grounded swing height
        _shape_gait_legs(out, is_run=False)
        # 2. Purposeful athletic forward torso lean (6.5 deg) & subtle hip-shoulder counter-rotation
        _pitch_about(out, UPPER, out["pelvis"], math.radians(6.5))
        an_diff = out["anL"][1] - out["anR"][1]
        s_drv = max(-1.0, min(1.0, an_diff / 26.0))
        # 3. Athletic bent-elbow natural arm swing (length-preserving; no stiff straight hanging arms!)
        global _ARM_LEN
        if _ARM_LEN is None:
            ref = pose()
            _ARM_LEN = (math.dist(ref["shL"], ref["elL"]), math.dist(ref["elL"], ref["haL"]))
        for side, sgn, drv in (("L", -1.0, -s_drv), ("R", 1.0, s_drv)):
            sh = out["sh" + side]
            sh[1] += 0.85 * drv
            el = out["el" + side]
            ha = out["ha" + side]
            # Keep elbows naturally bent & clear of the ribcage, hands swinging smoothly in front of hips/ribs
            el = [el[0] + sgn * 1.15, sh[1] + (el[1] - sh[1]) * 0.92 - 0.6 + 1.2 * drv, el[2] + 0.5]
            ha = [ha[0] + sgn * 1.10, ha[1] + 2.8 + 1.8 * drv, ha[2] + 3.2 + 1.1 * max(0.0, drv)]
            d1 = math.dist(sh, el) or 1.0
            el = [sh[i] + (el[i] - sh[i]) * _ARM_LEN[0] / d1 for i in range(3)]
            fore = [ha[i] - el[i] for i in range(3)]
            d2 = math.hypot(*fore) or 1.0
            out["el" + side] = el
            out["ha" + side] = [el[i] + fore[i] * _ARM_LEN[1] / d2 for i in range(3)]
        return out
    sk = 0.85 + 0.43 * max(0.25, min(1.15, speed))
    return _athletic_arm_swing(_amplify_walk_stride(_mc.sample("walk", phase), sk), is_run=False)


_LEG_LEN: tuple[float, float] | None = None


def _retarget_legs(out: dict) -> dict:
    """WRC18.3: Retarget mocap thigh/shin segment lengths to the figure skeleton so the referee's
    run/walk legs never read ~10% short."""
    global _LEG_LEN
    if _LEG_LEN is None:
        ref = pose()
        _LEG_LEN = (math.dist(ref["hipL"], ref["knL"]), math.dist(ref["knL"], ref["anL"]))
    thigh_l, shin_l = _LEG_LEN
    for side in ("L", "R"):
        hip = out["hip" + side]
        kn = out["kn" + side]
        an = out["an" + side]
        d1 = math.dist(hip, kn) or 1.0
        kn_new = [hip[i] + (kn[i] - hip[i]) * thigh_l / d1 for i in range(3)]
        d2 = math.dist(kn, an) or 1.0
        an_new = [kn_new[i] + (an[i] - kn[i]) * shin_l / d2 for i in range(3)]
        out["kn" + side] = kn_new
        out["an" + side] = an_new
        if ("to" + side) in out:
            to = out["to" + side]
            out["to" + side] = [to[i] + (an_new[i] - an[i]) for i in range(3)]
    min_z = min(out["anL"][2], out["anR"][2])
    if abs(min_z) > 1e-4:
        for k in list(out.keys()):
            v = out[k]
            out[k] = [v[0], v[1], v[2] - min_z]
    return out


def run(phase: float) -> Joints:  # noqa: F811
    if _mc.available("run"):
        meta = _mc._load().get("run", {}).get("meta", {})
        if meta.get("source") == "meshy_glb":
            # Heavy pro-wrestling rope run built on Meshy run legs:
            # tames excessive track-sprinter rear butt-kick heel lift, fixes double-dropped toe
            # pitch, adds athletic forward drive & lateral weight shift, and coordinates pumping arms.
            from render3d.alive import HIPS, UPPER, _pitch_about
            raw = _mc.sample("run", phase)
            out = {n: list(v) for n, v in raw.items()}
            _shape_gait_legs(out, is_run=True)
            # Subtle lateral weight transfer & purposeful charging forward lean
            ph2 = 2.0 * math.pi * (phase % 1.0)
            sway_x = 0.90 * math.cos(ph2)
            for n in HIPS:
                out[n][0] += sway_x
            for n in UPPER:
                out[n][0] += sway_x * 0.55
            _pitch_about(out, UPPER, out["pelvis"], math.radians(5.5))
            an_diff = out["anL"][1] - out["anR"][1]
            s = max(-1.0, min(1.0, an_diff / 22.0))
            global _ARM_LEN
            if _ARM_LEN is None:
                ref = pose()
                _ARM_LEN = (math.dist(ref["shL"], ref["elL"]), math.dist(ref["elL"], ref["haL"]))
            for side, sgn, drv in (("L", -1.0, -s), ("R", 1.0, s)):
                sh = out["sh" + side]
                el = out["el" + side]
                ha = out["ha" + side]
                # Subtle counter-phase drive & lateral clearance so hands never cross torso excessively
                el = [el[0] + sgn * 0.6, el[1] + 2.6 * drv, el[2]]
                ha = [max(sh[0] + sgn * 0.6, ha[0]) if sgn > 0 else min(sh[0] + sgn * 0.6, ha[0]),
                      ha[1] + 4.4 * drv,
                      ha[2] + 1.2 * max(0.0, drv)]
                d1 = math.dist(sh, el) or 1.0
                el = [sh[i] + (el[i] - sh[i]) * _ARM_LEN[0] / d1 for i in range(3)]
                fore = [ha[i] - el[i] for i in range(3)]
                d2 = math.hypot(*fore) or 1.0
                out["el" + side] = el
                out["ha" + side] = [el[i] + fore[i] * _ARM_LEN[1] / d2 for i in range(3)]
            return out
    base = _mc.sample("run", phase) if _mc.available("run") else _proc_run(phase)
    return _athletic_arm_swing(base, is_run=True)


def ref_run(phase: float) -> Joints:
    """WRC18.3: Referee run cycle with thigh/shin retargeted to full figure leg length."""
    return _retarget_legs({k: list(v) for k, v in run(phase).items()})


# WRC6.3: selling walks by the body part the last big move hit (sim_grapple.SELL_ZONE); a man
# with no zone picks one of the general hurt walks by his seed.
SELL_WALKS = {"legs": ("limp_walk", "drag_leg_walk", "limp_r_walk"), "back": ("achey_walk", "hurt_walk"),
              "groin": ("hurt_walk",), "head": ("stumble_walk", "achey_walk")}
SELL_WALKS_ANY = ("hurt_walk", "achey_walk", "limp_walk")


def _sell_clip(zone: str | None, seed: int) -> str:
    opts = [c for c in SELL_WALKS.get(zone or "", SELL_WALKS_ANY) if _mc.available(c)]
    return opts[seed % len(opts)] if opts else "hurt_walk"


def _match_stride(j: Joints, clip: str) -> Joints:
    """Scale a captured gait's fore-aft leg reach to the base walk's stride, so a short limp step
    advances on the same cycle (the live walk phase runs at distance / the walk's cycle length)."""
    s = _mc.stride_in(clip, WALK_CYCLE_IN)
    k = max(0.7, min(1.7, WALK_CYCLE_IN / max(1.0, s)))
    if abs(k - 1.0) < 0.03:
        return j
    out = {n: list(v) for n, v in j.items()}
    py = out["pelvis"][1]
    for side in ("L", "R"):
        for n, f in (("kn" + side, 0.5 + 0.5 * k), ("an" + side, k), ("to" + side, k)):
            out[n][1] = py + (out[n][1] - py) * f
    return out


def hurt_walk(phase: float, k: float, t: float, zone: str | None = None, seed: int = 0) -> Joints:  # noqa: F811
    if not _mc.available("hurt_walk"):
        return _proc_hurt_walk(phase, k, t)
    k = max(0.0, min(1.0, k))
    clip = _sell_clip(zone, seed)
    j = lerp_pose(_mc.sample("walk", phase), _match_stride(_mc.sample(clip, phase), clip), min(1.0, k * 1.3))
    return breathe(j, t * (0.3 + 0.5 * k), 0.3 + 1.2 * k)


# WRC6.3: each archetype carries itself its own way on the walk: captured posture and arm carriage
# layered over the base gait's legs (the legs and their foot locking stay the base walk's).
WALK_STYLE = {"powerhouse": "heavy_walk", "showstopper": "cool_walk", "dirty_heel": "macho_walk",
              "brawler": "angry_walk"}
WALK_STYLE_WEIGHT = 0.55
_POSTURE = ("belly", "chest", "neck", "head")      # shoulders keep the base counter-swing
_ARMS = ("elL", "haL", "elR", "haR")


def walk_style_for(legend: str) -> str:
    try:
        from movesets import wrestler_archetype
        return WALK_STYLE.get(wrestler_archetype(str(legend or "")), "")
    except Exception:
        return ""


def _on_lengths(src: Joints, base: Joints) -> Joints:
    """src's bone directions on base's bone lengths, rooted at base's pelvis (the Meshy walk / run
    and the CMU retarget have different proportions: blending across them stretched the neck)."""
    from render3d.footwork import _JOINT_EDGES
    out = {"pelvis": list(base["pelvis"])}
    for par, ch in _JOINT_EDGES:
        if ch not in src or par not in out:
            continue
        v = [src[ch][i] - src[par][i] for i in range(3)]
        n = math.hypot(*v) or 1.0
        L = math.dist(base[ch], base[par])
        out[ch] = [out[par][i] + v[i] / n * L for i in range(3)]
    for k in base:
        out.setdefault(k, list(base[k]))
    return out


_ARM_CARRY: dict = {}


def _arm_carry(clip: str | None) -> dict:
    """Cycle-mean elbow / hand offsets from the shoulder for a gait (None = the base walk): a style's
    carriage (arms held wide, hanging or bent) without its own, smaller swing."""
    key = clip or ""
    if key not in _ARM_CARRY:
        acc = {n: [0.0, 0.0, 0.0] for n in _ARMS}
        N = 24
        for i in range(N):
            f = walk(i / N) if clip is None else _on_lengths(_mc.sample(clip, i / N), walk(i / N))
            for n in _ARMS:
                sh = f["sh" + n[-1]]
                for c in range(3):
                    acc[n][c] += (f[n][c] - sh[c]) / N
        _ARM_CARRY[key] = acc
    return _ARM_CARRY[key]


def styled_walk(j: Joints, phase: float, style: str, weight: float = WALK_STYLE_WEIGHT) -> Joints:
    """Posture from a captured style walk (same phase: every gait loop starts on the left plant),
    re-rooted on the base walk's pelvis and blended bone by bone; the arms keep the base walk's swing
    and take on the style's average carriage. No limb changes length."""
    if not style or weight <= 0.0 or not _mc.available(style):
        return j
    from render3d.footwork import blend_pose_hierarchy
    s = _on_lengths(_mc.sample(style, phase), j)
    tgt = {n: list(v) for n, v in j.items()}
    for n in _POSTURE:
        tgt[n] = s[n]
    out = blend_pose_hierarchy(j, tgt, weight * 0.8, subset=set(_POSTURE))
    cs, cb = _arm_carry(style), _arm_carry(None)
    tgt2 = {n: list(v) for n, v in out.items()}
    for n in _ARMS:
        tgt2[n] = [out[n][c] + cs[n][c] - cb[n][c] for c in range(3)]
    return blend_pose_hierarchy(out, tgt2, weight, subset=set(_ARMS))


def tired_run(j: Joints, phase: float, k: float) -> Joints:
    """WRC6.3: a worn man's rope run sags toward the captured jog (shorter, upright, heavier arms)."""
    if k <= 0.0 or not _mc.available("jog"):
        return j
    from render3d.footwork import blend_pose_hierarchy
    tgt = _on_lengths(_mc.sample("jog", phase), j)
    return blend_pose_hierarchy(j, tgt, 0.6 * min(1.0, k))


# WRC6.3: captured taunts by archetype (the CPU's taunt over a downed man, the winner's celebration)
TAUNTS = {"powerhouse": ("taunt_flex",), "showstopper": ("taunt_cheer", "taunt_wave"),
          "dirty_heel": ("taunt_upset", "taunt_jaw"), "brawler": ("taunt_jaw", "taunt_flex"),
          "technician": ("taunt_wave", "taunt_cheer")}
_TAUNT_PEAK: dict = {}


def taunt_clip(legend: str, seed: int = 0) -> str:
    try:
        from movesets import wrestler_archetype
        arch = wrestler_archetype(str(legend or ""))
    except Exception:
        arch = "brawler"
    opts = [c for c in TAUNTS.get(arch, TAUNTS["brawler"]) if _mc.available(c)]
    return opts[seed % len(opts)] if opts else ""


def _taunt_peak(clip: str) -> float:
    """Seconds into a taunt clip where the hands are highest: a short taunt opens just before it."""
    if clip not in _TAUNT_PEAK:
        n = _mc.frames(clip)
        best, bi = -1e9, 0
        for i in range(n):
            f = _mc.sample(clip, i / max(1, n - 1), loop=False)
            h = max(f["haL"][2], f["haR"][2]) - f["head"][2]
            if h > best:
                best, bi = h, i
        _TAUNT_PEAK[clip] = bi / 30.0
    return _TAUNT_PEAK[clip]


def celebrate(clip: str, t: float, base: Joints) -> Joints:
    """The winner's celebration: the arms-up victory pose (base), alive with the archetype's captured
    taunt in the spine and head (a flexer crunches, a cheerer bounces, a heel jaws at the crowd)."""
    j = taunt(clip, t, loop=True)
    if j is None:
        return base
    from render3d.footwork import blend_pose_hierarchy
    s = _on_lengths(j, base)
    tgt = {n: list(v) for n, v in base.items()}
    for n in _POSTURE:
        tgt[n] = s[n]
    return blend_pose_hierarchy(base, tgt, 0.6, subset=set(_POSTURE))


def taunt(clip: str, t: float, loop: bool = False) -> Joints | None:
    """A captured taunt at real speed. One-shots (a 0.6 s CPU taunt) open 0.35 s before the peak so
    the show lands inside the state; loops (a celebration) run the whole clip from the same point."""
    if not clip or not _mc.available(clip):
        return None
    dur = _mc.duration(clip)
    start = max(0.0, _taunt_peak(clip) - 0.35)
    if loop:
        return _mc.sample(clip, ((start + t) % dur) / dur, loop=True)
    return _mc.sample(clip, min(1.0, (start + t) / dur), loop=False)


GETUP_SEATED = 0.33


def getup(t: float) -> Joints:  # noqa: F811
    """0 lying face up, 0.33 sitting up, ~0.55 crouched, 1 standing (mocap after sitting up)."""
    if not _mc.available("getup_back"):
        return _proc_getup(t)
    if t <= GETUP_SEATED:
        k = t / GETUP_SEATED
        return lerp_pose(down_face_up(), _mc.sample("getup_back", 0.0), k * k * (3.0 - 2.0 * k))
    return _mc.sample("getup_back", (t - GETUP_SEATED) / (1.0 - GETUP_SEATED))


def getup_prone(t: float) -> Joints:
    """Push up from face down to standing."""
    if not _mc.available("getup_front"):
        return getup(t)
    return _mc.sample("getup_front", t)


def punch(t: float) -> Joints:  # noqa: F811
    return _mc.sample("punch", t) if _mc.available("punch") else _proc_punch(t)


def kick(t: float) -> Joints:  # noqa: F811
    return _mc.sample("kick", t) if _mc.available("kick") else _proc_kick(t)


def dizzy(phase: float) -> Joints:  # noqa: F811
    return _mc.sample("drunk_walk", phase) if _mc.available("drunk_walk") else _proc_dizzy(phase)


# ---------------------------------------------------------------------------------------------
# Living grapple & selling layers (polish pass on the active ten)
# ---------------------------------------------------------------------------------------------
def tie_struggle(t: float, dist: float, seed: int = 0, role: float = 1.0) -> Joints:
    """Collar-and-elbow tie-up that never freezes: the two bodies push and give in turn (role +1 /
    -1 keeps them in sync), sway, re-grip and shuffle their feet for position."""
    j = tie_up(1.0, dist)
    ph = (seed % 13) * 0.37
    push = math.sin(t * 2.3) * 0.7 + math.sin(t * 4.1 + 1.3) * 0.3
    sway = math.sin(t * 1.4 + ph)
    j = _upper_shift(j, dx=1.6 * sway, dy=2.2 * push * role, dz=-0.6 * abs(push))
    # straining: shoulders forward, head driving in
    j = _move_joints(j, ("head", "neck"), dy=0.8 + 0.6 * max(0.0, push * role))
    # re-gripping hands
    j = _move_joints(j, ("haL",), dx=0.6 * math.sin(t * 3.1 + ph), dz=0.7 * math.sin(t * 2.7))
    j = _move_joints(j, ("haR",), dx=0.6 * math.sin(t * 2.9 + 2.0), dz=0.7 * math.sin(t * 3.3 + 1.0))
    # foot shuffles: one foot at a time, every ~0.8 s
    step_t = (t * 1.25 + ph) % 2.0
    for side, start in (("L", 0.0), ("R", 1.0)):
        u = step_t - start
        if 0.0 <= u < 0.45:
            k = math.sin(math.pi * u / 0.45)
            j = _move_joints(j, ("an" + side, "to" + side), dx=0.8 * sway, dy=1.6 * k * role, dz=1.2 * k)
            j = _move_joints(j, ("kn" + side,), dy=0.8 * k * role, dz=0.6 * k)
    return breathe(j, t * 0.55, 0.6)


def _window(x: float, a: float, b: float) -> float:
    """0 outside [a, b], smooth bump inside."""
    if x <= a or x >= b:
        return 0.0
    return math.sin(math.pi * (x - a) / (b - a)) ** 2


def sell_down(t: float, k: float = 0.5, seed: int = 0, prone: bool = False) -> Joints:
    """Down on the mat but alive: heavy breathing, a knee drawn up, a hand to the head or the
    back, a half roll to the side. Busier when fresh, slower and heavier when spent."""
    ph = (seed % 17) * 0.53
    rate = 0.30 + 0.25 * (1.0 - k)
    c = (t * rate + ph) % 3.0
    knee = _window(c, 0.1, 1.2)
    hand = _window(c, 0.9, 2.1)
    roll = _window(c, 1.8, 2.95)
    if prone:
        j = pose(lean=0, legs=((-4, 12 + 40 * knee), (2, 6)), arms=((150 - 60 * hand, 40, 30 + 50 * hand), (40, 20, 20)),
                 stance_w=5.0, ground=False)
        j = tilt(j, 90.0)
    else:
        j = pose(lean=0, legs=((4 + 55 * knee, 10 + 75 * knee), (-2, 22)),
                 arms=((10 + 120 * hand, 30, 20 + 90 * hand), (6 + 20 * roll, 26 + 20 * roll, 30)),
                 stance_w=4.0, head_pitch=-6.0 + 14.0 * hand, ground=False)
        j = tilt(j, -90.0)
    if roll > 0.0:
        px, py, pz = j["pelvis"]
        a = math.radians(24.0 * roll * (1 if seed % 2 else -1))
        ca, sa = math.cos(a), math.sin(a)
        j = {n: (px + (x - px) * ca - (z - pz) * sa, y, pz + (x - px) * sa + (z - pz) * ca) for n, (x, y, z) in j.items()}
    low = min(p[2] for p in j.values())
    j = {n: (p[0], p[1], p[2] - low + 3.0) for n, p in j.items()}
    lift = 0.5 + 1.1 * k
    b = 0.5 + 0.5 * math.sin(t * (1.6 + 1.6 * k) * math.pi)
    out = dict(j)
    for name, share in (("chest", 1.0), ("belly", 0.6), ("neck", 0.8), ("shL", 0.7), ("shR", 0.7)):
        x, y, z = out[name]
        out[name] = (x, y, z + lift * b * share)
    return out


# ---------------------------------------------------------------------------------------------
# Strikes with weight: wind-up, whip, contact, follow-through (punch impact at p ~ 0.28, the
# moment the sim registers the hit) and a matching hit reaction.
# ---------------------------------------------------------------------------------------------
def _lerp_params(a: dict, b: dict, k: float) -> dict:
    out = {}
    for key, va in a.items():
        vb = b[key]
        if isinstance(va, tuple):
            out[key] = tuple(_lerp_params({"v": x}, {"v": y}, k)["v"] if isinstance(x, tuple) else x + (y - x) * k
                             for x, y in zip(va, vb))
        else:
            out[key] = va + (vb - va) * k
    return out


def _keyed(keys, p):
    """keys: [(p, params, ease)] -> pose() params at p (smooth / snappy segments)."""
    if p <= keys[0][0]:
        return keys[0][1]
    for (p0, a, _), (p1, b, ease) in zip(keys, keys[1:]):
        if p <= p1:
            k = (p - p0) / max(1e-6, p1 - p0)
            if ease == "snap":
                k = 1.0 - (1.0 - k) ** 3
            elif ease == "in":
                k = k * k
            else:
                k = k * k * (3.0 - 2.0 * k)
            return _lerp_params(a, b, k)
    return keys[-1][1]


def _strike_params(lean, legs, strike_arm, guard_arm, twist, head, hand="R", stance_w=9.0):
    arms = (guard_arm, strike_arm) if hand == "R" else (strike_arm, guard_arm)
    twist = -twist if hand == "R" else twist        # + = the striking shoulder drives forward
    return {"lean": lean, "legs": legs, "arms": arms, "twist": twist, "head_pitch": head, "stance_w": stance_w}


def wrestling_punch(p: float, hand: str = "R", power: float = 1.0) -> Joints:
    """Snap punch: a short chamber, a fast straight shot that lands at the sim's contact frame
    (p ~0.27), then the fist snaps straight back to the guard. Little body wind-up."""
    s = 0.7 + 0.3 * power
    guard = (52, 26, 80, 0.4)
    keys = [
        (0.00, _strike_params(18, ((22, 34), (2, 24)), (56, 26, 80, 0.4), guard, -6, -10, hand), "smooth"),
        (0.12, _strike_params(16, ((24, 36), (0, 26)), (50, 30, 104, 0.35), guard, 8 * s, -10, hand), "smooth"),
        (0.27, _strike_params(24, ((30, 40), (-6, 20)), (92, 6, 6, 0.12), (54, 28, 88, 0.45),
                              -16 * s, -12, hand), "snap"),
        (0.42, _strike_params(20, ((26, 36), (-2, 22)), (60, 24, 86, 0.4), guard, -6, -10, hand), "snap"),
        (1.00, _strike_params(18, ((22, 34), (2, 24)), (56, 26, 80, 0.4), guard, -6, -10, hand), "smooth"),
    ]
    return pose(**_keyed(keys, p))


def lariat(p: float, hand: str = "R") -> Joints:
    """Running clothesline: arm out straight at neck height, body turning through."""
    keys = [
        (0.00, _strike_params(14, ((30, 40), (-10, 30)), (60, 40, 60, 0.0), (40, 26, 70, 0.4), 10, -8, hand), "smooth"),
        (0.30, _strike_params(10, ((26, 30), (-14, 22)), (90, 82, 6, 0.0), (36, 26, 70, 0.4), -30, -12, hand), "snap"),
        (0.60, _strike_params(14, ((26, 30), (-14, 22)), (92, 70, 10, 0.0), (36, 26, 70, 0.4), -55, -10, hand), "smooth"),
        (1.00, _strike_params(18, ((22, 34), (2, 24)), (56, 26, 78, 0.4), (52, 26, 80, 0.4), -6, -10, hand), "smooth"),
    ]
    return pose(**_keyed(keys, p))


def hit_react(p: float, side: float = 1.0, power: float = 1.0) -> Joints:
    """Rocked by a blow: head snaps back and away, chest twists, a stagger step back, recover."""
    s = 0.6 + 0.4 * power
    keys = [
        (0.00, {"lean": 14, "legs": ((22, 34), (2, 24)), "arms": ((52, 26, 80, 0.4), (52, 26, 80, 0.4)),
                "twist": 0, "head_pitch": -8, "stance_w": 9.0}, "smooth"),
        (0.12, {"lean": -14 * s, "legs": ((10, 20), (6, 22)), "arms": ((30, 50 * s, 40), (36, 46 * s, 50)),
                "twist": 26 * side * s, "head_pitch": -34 * s, "stance_w": 9.0}, "snap"),
        (0.45, {"lean": -6, "legs": ((4, 16), (-26 * s, 30)), "arms": ((24, 40, 50), (30, 38, 60)),
                "twist": 16 * side * s, "head_pitch": -16, "stance_w": 10.0}, "smooth"),
        (1.00, {"lean": 16, "legs": ((22, 34), (2, 24)), "arms": ((52, 26, 80, 0.4), (52, 26, 80, 0.4)),
                "twist": 0, "head_pitch": -8, "stance_w": 9.0}, "smooth"),
    ]
    return pose(**_keyed(keys, p))



def run_hard(phase: float) -> Joints:
    """Running the ropes: the mocap run with a stronger forward lean, bigger arm pump and bounce."""
    j = run(phase)
    out = dict(j)
    for side in ("L", "R"):
        sh = out["sh" + side]
        for k, amp in (("el" + side, 1.18), ("ha" + side, 1.38)):
            x, y, z = out[k]
            out[k] = (x, sh[1] + (y - sh[1]) * amp, z + (0.8 if k.startswith("ha") else 0.3))
    out = _move_joints(out, ("chest", "neck", "head", "shL", "shR", "elL", "elR", "haL", "haR"), dy=3.2)
    out = _move_joints(out, ("head",), dy=1.0, dz=-0.6)
    return out


# ---------------------------------------------------------------------------------------------
# RC4: post-move flow
# ---------------------------------------------------------------------------------------------
def post_move_pose(kind: str, t: float, total: float, seed: int = 0) -> Joints:
    """Attacker beat after landing a move: a breath with hands on hips (weak/medium), a pump of the
    fists / flex (strong), a big arms-up pose (finisher). Eases in and back out to the stance."""
    base = wrestling_stance(t, seed)
    if kind == "finisher":
        tgt = pose(lean=-6, legs=((8, 12), (-6, 10)), arms=((168, 30, 18), (166, 34, 22)), stance_w=9, head_pitch=-18)
    elif kind == "strong":
        tgt = pose(lean=6, legs=((16, 24), (-4, 18)), arms=((100, 64, 120, 0.0), (100, 64, 120, 0.0)),
                   stance_w=10, head_pitch=-6)
    else:
        tgt = pose(lean=10, legs=((14, 22), (-2, 16)), arms=((14, 40, 110, -0.2), (14, 40, 110, -0.2)),
                   stance_w=8, head_pitch=6)
        tgt = breathe(tgt, t * 0.9, 1.4)
    elapsed = total - max(0.0, t)
    k = min(1.0, elapsed / 0.25, max(0.0, t) / 0.30)
    k = k * k * (3.0 - 2.0 * k)
    return lerp_pose(base, tgt, k)


def sell_zone_pose(zone: str, t: float, k: float, seed: int = 0, prone: bool = False) -> Joints:
    """Down and selling the body part the move hit: back -> arching, rolling to a side with a hand
    under the lower back; head/neck -> both hands to the head; groin -> curled up on a side."""
    j = sell_down(t, k, seed, prone)
    if prone:
        return j
    if zone == "head":
        for side in ("L", "R"):
            hx, hy, hz = j["head"]
            sgn = -1.0 if side == "L" else 1.0
            j = _move_joints(j, ("ha" + side,), dx=(hx + sgn * 3.6 - j["ha" + side][0]) * 0.85,
                             dy=(hy - j["ha" + side][1]) * 0.85, dz=(hz + 2.0 - j["ha" + side][2]) * 0.85)
            ex, ey, ez = j["el" + side]
            j["el" + side] = (ex + sgn * 2.0, ey, max(ez, hz))
    elif zone == "back":
        arch = 1.6 + 0.8 * math.sin(t * 1.3 + seed)
        j = _move_joints(j, ("belly", "pelvis"), dz=arch)
        hx, hy, hz = j["pelvis"]
        j = _move_joints(j, ("haR",), dx=(hx + 4.0 - j["haR"][0]) * 0.8, dy=(hy - j["haR"][1]) * 0.8,
                         dz=(hz - 1.0 - j["haR"][2]) * 0.8)
    elif zone == "groin":
        hx, hy, hz = j["pelvis"]
        for side in ("L", "R"):
            j = _move_joints(j, ("ha" + side,), dx=(hx - j["ha" + side][0]) * 0.8, dy=(hy + 3.0 - j["ha" + side][1]) * 0.8,
                             dz=(hz + 2.0 - j["ha" + side][2]) * 0.8)
        j = _move_joints(j, ("knL", "knR"), dz=6.0)
    return j


# ---------------------------------------------------------------------------------------------
# RC5 strike suite. All keyed with contact at p ~0.28-0.32 (the sim's hit frame) and a recovery.
# ---------------------------------------------------------------------------------------------
_GUARD = (52, 26, 80, 0.4)
_READY = dict(lean=18, legs=((22, 34), (2, 24)), arms=(_GUARD, _GUARD), twist=-6, head_pitch=-10, stance_w=9.0)


def _k(**kw):
    d = dict(_READY)
    d.update(kw)
    return d


def chop(p: float) -> Joints:
    """Knife-edge chop: open right hand wound back high across the body, whipped flat across the
    opponent's chest."""
    keys = [(0.00, _k(), "smooth"),
            (0.16, _k(lean=10, arms=(_GUARD, (110, 70, 60, -0.6)), twist=34, head_pitch=-14), "in"),
            (0.30, _k(lean=26, legs=((32, 42), (-8, 18)), arms=((40, 30, 90, 0.5), (86, -10, 10, 0.0)), twist=-34,
                      head_pitch=-12), "snap"),
            (0.50, _k(lean=24, arms=((40, 30, 90, 0.5), (70, -24, 30, 0.3)), twist=-44), "smooth"),
            (1.00, _k(), "smooth")]
    return pose(**_keyed(keys, p))


def forearm(p: float) -> Joints:
    """Forearm smash / European uppercut: elbow up, forearm driven up through the jaw."""
    keys = [(0.00, _k(), "smooth"),
            (0.15, _k(lean=10, legs=((16, 40), (-6, 30)), arms=(_GUARD, (20, 30, 140, 0.2)), twist=18), "in"),
            (0.30, _k(lean=-4, legs=((26, 30), (-12, 16)), arms=(_GUARD, (130, 10, 110, 0.5)), twist=-24,
                      head_pitch=-20), "snap"),
            (0.52, _k(lean=4, arms=(_GUARD, (120, 14, 100, 0.4)), twist=-18), "smooth"),
            (1.00, _k(), "smooth")]
    return pose(**_keyed(keys, p))


def haymaker(p: float) -> Joints:
    """Wide looping right hand from the hip (brawler's haymaker)."""
    keys = [(0.00, _k(), "smooth"),
            (0.16, _k(lean=8, arms=(_GUARD, (40, 80, 60, -0.3)), twist=40, head_pitch=-8), "in"),
            (0.30, _k(lean=30, legs=((38, 44), (-14, 16)), arms=((40, 30, 90, 0.5), (92, 26, 20, 0.4)), twist=-46,
                      head_pitch=-14), "snap"),
            (0.50, _k(lean=32, arms=((40, 30, 90, 0.5), (70, -10, 50, 0.7)), twist=-56), "smooth"),
            (1.00, _k(), "smooth")]
    return pose(**_keyed(keys, p))


def big_boot(p: float) -> Joints:
    """Big boot: knee chambered high, sole driven straight into the face, leaning back."""
    keys = [(0.00, _k(), "smooth"),
            (0.15, _k(lean=4, legs=((-2, 10), (70, 110)), arms=((60, 40, 40), (60, 40, 40))), "in"),
            (0.30, _k(lean=-22, legs=((-6, 14), (120, 4)), arms=((70, 60, 30), (50, 50, 40)), head_pitch=-6), "snap"),
            (0.55, _k(lean=-18, legs=((-6, 14), (100, 20)), arms=((70, 60, 30), (50, 50, 40))), "smooth"),
            (1.00, _k(), "smooth")]
    return pose(**_keyed(keys, p))


def front_kick(p: float) -> Joints:
    """Snap front kick to the midsection: quick chamber, the sole driven out at the sim's contact
    (p ~0.25, KICK_STAND_DUR active from 0.22), a short hold, re-chamber and plant back into stance."""
    keys = [(0.00, _k(), "smooth"),
            (0.12, _k(lean=12, legs=((24, 36), (84, 104)), twist=-4), "in"),
            (0.25, _k(lean=-12, legs=((26, 32), (92, 6)), arms=((60, 42, 60, 0.3), (48, 30, 76, 0.4)),
                      twist=-10, head_pitch=-6), "snap"),
            (0.42, _k(lean=-8, legs=((26, 32), (84, 22)), arms=((58, 40, 62, 0.3), (48, 30, 76, 0.4))), "smooth"),
            (0.66, _k(lean=10, legs=((24, 36), (40, 70))), "smooth"),
            (1.00, _k(), "smooth")]
    return pose(**_keyed(keys, p))


def fall_back(p: float) -> Joints:
    """Knocked off the feet: rocked back, knees give, the body pivots over the heels and lands flat on
    the back, ending on down_face_up() so the 'down' pose follows without a pop."""
    e = p * p * (3.0 - 2.0 * p)
    rocked = pose(lean=-16, legs=((10, 22), (4, 26)), arms=((34, 54, 40), (40, 50, 50)), stance_w=7.0,
                  twist=10, head_pitch=-30, ground=False)
    buckle = pose(lean=-6, legs=((36, 70), (30, 64)), arms=((60, 70, 30), (64, 66, 30)), stance_w=6.0,
                  head_pitch=-20, ground=False)
    flat = pose(lean=0, legs=((4, 10), (-2, 22)), arms=((10, 30, 20), (6, 26, 30)), stance_w=4.0,
                head_pitch=-6.0, ground=False)
    body = lerp_pose(rocked, buckle, min(1.0, e * 2.0)) if e < 0.5 else lerp_pose(buckle, flat, (e - 0.5) * 2.0)
    return tilt(body, -90.0 * e)


def superkick(p: float) -> Joints:
    """Superkick: side-on, hips turned over, the sole snapped up to the chin."""
    keys = [(0.00, _k(), "smooth"),
            (0.15, _k(lean=6, legs=((-4, 10), (40, 120)), twist=40, arms=((70, 40, 40), (40, 50, 40))), "in"),
            (0.30, _k(lean=-30, legs=((-10, 16), (152, 2)), twist=70, arms=((90, 70, 20), (30, 60, 30)),
                      head_pitch=-4), "snap"),
            (0.55, _k(lean=-20, legs=((-8, 16), (90, 40)), twist=50), "smooth"),
            (1.00, _k(), "smooth")]
    return pose(**_keyed(keys, p))


def axe_handle(p: float) -> Joints:
    """Double axe handle: both fists clasped overhead, clubbed down."""
    keys = [(0.00, _k(), "smooth"),
            (0.18, _k(lean=-8, arms=((172, 8, 20, 0.6), (172, 8, 20, 0.6))), "in"),
            (0.32, _k(lean=36, legs=((36, 44), (-10, 18)), arms=((96, 6, 10, 0.7), (96, 6, 10, 0.7)), head_pitch=-6), "snap"),
            (1.00, _k(), "smooth")]
    return pose(**_keyed(keys, p))


def shoulder_tackle(p: float) -> Joints:
    """Running shoulder tackle: dropped low, shoulder leading."""
    keys = [(0.00, _k(lean=30, legs=((30, 40), (-14, 30))), "smooth"),
            (0.30, _k(lean=44, legs=((40, 50), (-24, 20)), arms=((30, 50, 90), (60, 30, 100)), twist=-30), "snap"),
            (1.00, _k(), "smooth")]
    return pose(**_keyed(keys, p))


def body_hit(p: float, side: float = 1.0, power: float = 1.0) -> Joints:
    """Blow to the body: doubles over, hands to the gut, a step back, straightens up."""
    s = 0.6 + 0.4 * power
    keys = [(0.00, _k(), "smooth"),
            (0.14, _k(lean=46 * s, legs=((34, 52), (-6, 28)), arms=((30, 10, 110, 0.9), (34, 10, 110, 0.9)),
                      twist=10 * side, head_pitch=24), "snap"),
            (0.50, _k(lean=38, legs=((28, 44), (-20 * s, 30)), arms=((26, 14, 100, 0.8), (30, 14, 100, 0.8)),
                      twist=6 * side, head_pitch=18), "smooth"),
            (1.00, _k(lean=16), "smooth")]
    return pose(**_keyed(keys, p))


def chop_sell(p: float, side: float = 1.0) -> Joints:
    """Chopped: chest arches back, a hand clutches the chest, the face winces."""
    keys = [(0.00, _k(), "smooth"),
            (0.14, _k(lean=-18, legs=((8, 18), (8, 20)), arms=((60, 30, 120, 0.9), (20, 40, 40)),
                      twist=14 * side, head_pitch=-26), "snap"),
            (0.55, _k(lean=6, legs=((10, 18), (-18, 28)), arms=((50, 20, 120, 0.9), (24, 34, 50)),
                      twist=8 * side, head_pitch=4), "smooth"),
            (1.00, _k(), "smooth")]
    return pose(**_keyed(keys, p))


def corner_slump(t: float, k: float = 0.5) -> Joints:
    """Stunned in the corner: back against the turnbuckle, arms draped along the top ropes."""
    b = math.sin(t * 2.2) * 0.8
    j = pose(lean=-6 - 6 * k, legs=((14, 30 + 10 * k), (10, 26 + 10 * k)),
             arms=((40, 80, 40), (40, 80, 40)), stance_w=11.0, head_pitch=14 + 10 * k + 4 * b)
    return breathe(j, t * 0.6, 0.8 + 1.0 * k)


# ---------------------------------------------------------------------------------------------
# RC10 ring interaction: referee and apron
# ---------------------------------------------------------------------------------------------
REF_SWING_S = 0.16      # WRC8.2: the hand's trip down to the mat, ending on the count


def ref_slap(t_since_slap: float, t_to_next: float | None = None) -> float:
    """1 while the counting hand is on the mat, 0 with the arm up."""
    k = max(0.0, t_since_slap - 0.06) / 0.55     # the palm stays on the mat a moment
    d = math.exp(-k * 4.0)                       # 1 on the count, falling away as the arm rises
    if t_to_next is not None and t_to_next < REF_SWING_S:
        u = 1.0 - max(0.0, t_to_next) / REF_SWING_S
        d = max(d, u * u)                        # accelerating down into the slap
    return d


def ref_count(t_since_slap: float, slapping: bool = True, t_to_next: float | None = None) -> Joints:
    """Referee down on both knees beside the cover, counting. The hand comes down over REF_SWING_S
    so it meets the mat on the count (t_to_next = seconds to the next count), then rises again
    (t_since_slap = seconds since the last one); he goes down with each slap (WRC38: on one knee his front
    hip was out of range, and the hand stopped 15 in over the mat)."""
    legs = ((22, 140), (12, 130))
    if not slapping:
        return pose(lean=28, legs=legs, arms=((34, 24, 40), (150, 20, 10)), stance_w=8.0, head_pitch=26.0)
    d = ref_slap(t_since_slap, t_to_next)
    return pose(lean=28 + 35 * d, legs=legs,
                arms=((34 + 18 * d, 24, 40), (20 + 138 * (1 - d), 10 + 10 * (1 - d), 10)),
                stance_w=8.0, head_pitch=26.0 - 34 * d)


def ref_check(t: float) -> Joints:
    """Referee down on his knees by a submission, bent to the held man, asking if he gives up."""
    b = math.sin(t * 3.0)
    return pose(lean=44 + 3 * b, legs=((22, 140), (12, 130)), arms=((40, 22, 34), (62 + 9 * b, 14, 38 - 8 * b)),
                stance_w=9.0, head_pitch=12.0)


def ref_walk(phase: float) -> Joints:
    j = walk(phase, speed=0.8)
    return _retarget_legs({k: list(v) for k, v in j.items()})


def apron_hold(t: float, reach: float = 0.0) -> Joints:
    """Waiting on the apron: both hands on the top rope; reach (0..1) stretches a hand for the tag."""
    b = math.sin(t * 1.6)
    j = pose(lean=10 + 2 * b, legs=((8, 14), (-4, 10)), arms=((96, 18, 40, 0.2), (96 + 60 * reach, 18, 40 - 30 * reach, 0.2)),
             stance_w=7.0, head_pitch=-4.0)
    return breathe(j, t * 0.3, 0.4)
