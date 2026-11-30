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


def walk(phase: float, speed: float = 1.0) -> Joints:
    """Slow, deliberate walk cycle. phase in [0,1). speed scales stride (0.4 = stalking)."""
    p = phase * 2.0 * math.pi
    sw = 22.0 * speed
    hl = sw * math.sin(p)
    hr = -sw * math.sin(p)
    kl = 8 + 32 * max(0.0, math.sin(p + 1.7)) * speed
    kr = 8 + 32 * max(0.0, math.sin(p + 1.7 + math.pi)) * speed
    al = -18 * math.sin(p) * speed
    ar = 18 * math.sin(p) * speed
    j = pose(lean=10, legs=((hl, kl), (hr, kr)),
             arms=((28 + al, 16, 42, 0.15), (28 + ar, 16, 42, 0.15)),
             stance_w=1.5, twist=4.0 * math.sin(p) * speed, head_pitch=2.0)
    # Gentle vertical bob, lowest at foot contact.
    return shift(j, dz=-0.6 * abs(math.cos(p)))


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
