"""Strikes for live characters (render3d.live_rig): punches and kicks built at runtime, aimed at the
opponent's real body, with weight transfer. Not frame-locked to the classic Fire Pro timings: the
sim still decides when a strike starts and whether it lands; this decides how it looks.

Punches (the sim's combo step picks the punch):
  0 jab        lead (left) hand, quick snap, small turn, lead foot slides in
  1 cross      rear (right) hand, hips and shoulders turn through, rear heel pivots, weight forward
  2 hook       rear hand wound up wide, swung round on an arc, big turn, follows through past
Kicks:
  front kick   rear leg: knee chambers, the sole drives into the midsection, re-chamber, step down
  roundhouse   when a kick follows a punch: the support foot pivots out, the shin swings round
               into the ribs, the body leans away to counter, the leg swings back down

The striking fist / foot is aimed at the opponent's head / midsection (his live joints) through the
model's own arm / leg IK, so a landed blow visibly connects and a whiff sails past. Everything is in
figure space (inches, facing +y, x to the right, z up).
"""
from __future__ import annotations

import math

import numpy as np

from render3d.alive import UPPER, _pitch_about

ARM_NAMES = ("shL", "shR", "elL", "elR", "haL", "haR")
PUNCH_DUR = (0.25, 0.28, 0.34)          # combat_rules.PUNCH_DUR_BY_STEP (landed)
KICK_DUR = 0.38                         # combat_rules.KICK_STAND_DUR
FIST_IN = 3.5                           # wrist to knuckles
ROUNDHOUSE_AFTER_PUNCH = 0.8            # seconds: a kick this soon after a punch is a roundhouse


def _ease(k: float, kind: str = "smooth") -> float:
    k = max(0.0, min(1.0, k))
    if kind == "out":
        return 1.0 - (1.0 - k) ** 3
    if kind == "in":
        return k * k * k
    if kind == "snap":
        return 1.0 - (1.0 - k) ** 5
    return k * k * (3.0 - 2.0 * k)


def _keyed(keys, u):
    """keys: [(u, {param: value}, ease)] -> params at u (linear in time, eased per segment)."""
    if u <= keys[0][0]:
        return dict(keys[0][1])
    for (ua, a, _), (ub, b, kind) in zip(keys, keys[1:]):
        if u <= ub:
            k = _ease((u - ua) / max(1e-6, ub - ua), kind)
            out = {}
            for n in set(a) | set(b):
                va, vb = a.get(n, 0.0), b.get(n, 0.0)
                out[n] = va + (vb - va) * k
            return out
    return dict(keys[-1][1])


def _twist(j: dict, names, pivot, ang: float) -> None:
    """Turn joints about the vertical axis through the pivot (+ = to the left)."""
    c, s = math.cos(ang), math.sin(ang)
    for n in names:
        x, y, z = j[n]
        dx, dy = x - pivot[0], y - pivot[1]
        j[n] = [pivot[0] + dx * c - dy * s, pivot[1] + dx * s + dy * c, z]


def _roll(j: dict, names, pivot, ang: float) -> None:
    """Tip joints sideways about the forward axis through the pivot (+ = head to the right)."""
    c, s = math.cos(ang), math.sin(ang)
    for n in names:
        x, y, z = j[n]
        dx, dz = x - pivot[0], z - pivot[2]
        j[n] = [pivot[0] + dx * c + dz * s, y, pivot[2] - dx * s + dz * c]


def _add(j, names, d):
    for n in names:
        p = j[n]
        j[n] = [p[0] + d[0], p[1] + d[1], p[2] + d[2]]


def _v(p):
    return np.asarray(p, float)


def _lerp(a, b, k):
    return _v(a) + (_v(b) - _v(a)) * k


def _bezier(a, b, c, k):
    a, b, c = _v(a), _v(b), _v(c)
    return (1 - k) ** 2 * a + 2 * (1 - k) * k * b + k * k * c


def _aim_point(target_fig, shoulder, fallback_fwd: float, height: float):
    if target_fig is None:
        sh = _v(shoulder)
        return sh + np.array((0.0, fallback_fwd, height - sh[2]))
    return _v(target_fig)


def _wrist_for(fist, shoulder):
    """Wrist target so the knuckles (not the wrist) reach the point."""
    f, sh = _v(fist), _v(shoulder)
    d = f - sh
    n = float(np.linalg.norm(d))
    return f - d / max(1e-6, n) * FIST_IN


# ---- punches ----------------------------------------------------------------------------------------
JAB = [(0.00, {"tw": 0, "fwd": 0, "lean": 0, "ext": 0, "load": 0, "step": 0}, "smooth"),
       (0.13, {"tw": 6, "fwd": -0.5, "lean": 2, "ext": 0, "load": 1, "step": 0}, "smooth"),
       (0.30, {"tw": -16, "fwd": 3.0, "lean": 8, "ext": 1, "load": 0, "step": 1}, "snap"),
       (0.40, {"tw": -14, "fwd": 3.0, "lean": 8, "ext": 1, "load": 0, "step": 1}, "smooth"),
       (0.72, {"tw": 0, "fwd": 1.0, "lean": 2, "ext": 0, "load": 0, "step": 1}, "smooth"),
       (1.00, {"tw": 0, "fwd": 0, "lean": 0, "ext": 0, "load": 0, "step": 1}, "smooth")]
CROSS = [(0.00, {"tw": 0, "fwd": 0, "lean": 0, "ext": 0, "load": 0, "dip": 0, "pivot": 0}, "smooth"),
         (0.16, {"tw": 12, "fwd": -1.0, "lean": 0, "ext": 0, "load": 1, "dip": 1.6, "pivot": 0}, "smooth"),
         (0.31, {"tw": -34, "fwd": 4.5, "lean": 12, "ext": 1, "load": 0, "dip": 0.6, "pivot": 1}, "snap"),
         (0.44, {"tw": -30, "fwd": 4.0, "lean": 11, "ext": 1, "load": 0, "dip": 0.6, "pivot": 1}, "smooth"),
         (0.80, {"tw": -4, "fwd": 1.0, "lean": 3, "ext": 0, "load": 0, "dip": 0, "pivot": 0.3}, "smooth"),
         (1.00, {"tw": 0, "fwd": 0, "lean": 0, "ext": 0, "load": 0, "dip": 0, "pivot": 0}, "smooth")]
HOOK = [(0.00, {"tw": 0, "fwd": 0, "lean": 0, "arc": 0, "wind": 0, "dip": 0, "through": 0, "rec": 0}, "smooth"),
        (0.26, {"tw": 30, "fwd": -2.0, "lean": -5, "arc": 0, "wind": 1, "dip": 2.0, "through": 0, "rec": 0}, "out"),
        (0.38, {"tw": -40, "fwd": 5.0, "lean": 15, "arc": 1, "wind": 1, "dip": 1.0, "through": 0, "rec": 0}, "in"),
        (0.52, {"tw": -58, "fwd": 5.5, "lean": 17, "arc": 1, "wind": 1, "dip": 1.0, "through": 1, "rec": 0}, "out"),
        (0.82, {"tw": -10, "fwd": 1.5, "lean": 4, "arc": 1, "wind": 1, "dip": 0, "through": 1, "rec": 1}, "smooth"),
        (1.00, {"tw": 0, "fwd": 0, "lean": 0, "arc": 1, "wind": 1, "dip": 0, "through": 1, "rec": 1}, "smooth")]
PUNCH_KEYS = (JAB, CROSS, HOOK)


def punch(base: dict, step: int, u: float, target_fig=None, whiff: float = 0.0, style: str = "head"):
    """(joints, hands) for a punch. u: 0..1 over the landed duration (> 1: a whiff's overrun);
    target_fig: what he is punching (chin, gut, or a blocker's forearms) in this wrestler's figure
    space (None: punch the air). style: "head", "body" (dips down to dig it in) or "uppercut"
    (the rear hand drops and drives up under the chin of a man doubled over)."""
    step = max(0, min(2, int(step)))
    if style == "uppercut":
        return uppercut(base, u, target_fig, whiff)
    j = {n: list(v) for n, v in base.items()}
    over = max(0.0, u - 1.0)
    p = _keyed(PUNCH_KEYS[step], min(1.0, u))
    if style == "body":
        k = max(p.get("ext", 0.0), p.get("arc", 0.0) * (1.0 - p.get("rec", 0.0)))
        p["dip"] = p.get("dip", 0.0) + 4.0 * k            # level change: knees bend to dig it in
        p["lean"] = p.get("lean", 0.0) + 10.0 * k
    if whiff > 0.0 and u > 0.3:
        # missed: carried through by the swing, a stumble forward before he resets
        w = whiff * math.sin(math.pi * min(1.0, (u - 0.3) / 0.9))
        p["fwd"] = p.get("fwd", 0.0) + 3.0 * w
        p["lean"] = p.get("lean", 0.0) + 10.0 * w
    pelvis = list(j["pelvis"])
    lean = math.radians(p.get("lean", 0.0))
    if lean:
        _pitch_about(j, UPPER, pelvis, lean)
    tw = math.radians(p.get("tw", 0.0))
    _twist(j, UPPER, pelvis, tw)
    hips = ("pelvis", "belly", "hipL", "hipR")
    _twist(j, ("hipL", "hipR"), pelvis, tw * 0.35)
    fwd, dip = p.get("fwd", 0.0), p.get("dip", 0.0)
    _add(j, UPPER + hips, (0.0, fwd, -dip))
    _add(j, ("knL", "knR"), (0.0, fwd * 0.5, -dip * 0.5))
    # feet: jab slides the lead foot in; cross / hook pivot the rear heel
    if p.get("step", 0.0):
        _add(j, ("anL", "toL"), (0.0, 4.5 * p["step"], 0.0))
        _add(j, ("knL",), (0.0, 2.5 * p["step"], 0.0))
    if p.get("pivot", 0.0):
        to = j["toR"]
        j["toR"] = [to[0] - 2.5 * p["pivot"], to[1] + 0.5 * p["pivot"], to[2]]
    head = _v(j["head"])
    guard_L = head + np.array((-3.0, 5.0, -6.0))
    guard_R = head + np.array((3.0, 5.0, -6.0))
    hands = {"L": guard_L, "R": guard_R}
    if step == 0:
        sh = j["shL"]
        T = _aim_point(target_fig, sh, 28.0, head[2] - 2.0)
        chamber = _v(sh) + np.array((1.0, 6.0, -5.0))
        fist = _lerp(_lerp(guard_L, chamber, p["load"]), T, p["ext"])
        hands["L"] = _wrist_for(fist, sh)
        j["elL"] = list(_v(sh) + np.array((-3.0, 4.0, -7.0)))         # elbow down behind the jab
    elif step == 1:
        sh = j["shR"]
        T = _aim_point(target_fig, sh, 28.0, head[2] - 2.0)
        chamber = head + np.array((5.0, 2.0, -4.0))
        fist = _lerp(_lerp(guard_R, chamber, p["load"]), T, p["ext"])
        hands["R"] = _wrist_for(fist, sh)
        j["elR"] = list(_v(sh) + np.array((3.0, 3.0, -7.0)))
    else:
        sh = j["shR"]
        T = _aim_point(target_fig, sh, 26.0, head[2] - 2.0)
        wound = _v(sh) + np.array((9.0, -4.0, -2.0))
        side = _v(sh) + np.array((14.0, 12.0, -1.0))
        past = T + np.array((-9.0, -5.0, -9.0))                   # follow-through: across and down
        if p["through"] > 0.0:
            fist = _lerp(T, past, p["through"])
        elif p["arc"] > 0.0:
            fist = _bezier(wound, side, T, p["arc"])
        else:
            fist = _lerp(guard_R, wound, p["wind"])
        fist = _lerp(fist, guard_R, p["rec"])
        hands["R"] = _wrist_for(fist, sh)
        # elbow up and out through the swing (a hook), dropping back down as he follows through
        down = max(p["through"] * 0.6, p["rec"])
        j["elR"] = list(_v(sh) + _lerp(np.array((10.0, 2.0, 1.0)), np.array((4.0, 4.0, -9.0)), down))
    if over > 0.0:
        # recovery after a whiff: ease the arms back to guard
        k = _ease(min(1.0, over / 0.4))
        hands = {s: _lerp(hands[s], g, k) for s, g in (("L", guard_L), ("R", guard_R))}
    return j, hands


UPPER_KEYS = [(0.00, {"tw": 0, "dip": 0, "lean": 0, "drop": 0, "ext": 0}, "smooth"),
              (0.18, {"tw": 14, "dip": 3.0, "lean": 8, "drop": 1, "ext": 0}, "out"),
              (0.32, {"tw": -26, "dip": -1.0, "lean": -6, "drop": 1, "ext": 1}, "snap"),
              (0.46, {"tw": -24, "dip": -0.5, "lean": -5, "drop": 1, "ext": 1}, "smooth"),
              (0.82, {"tw": -4, "dip": 0, "lean": 0, "drop": 0, "ext": 0}, "smooth"),
              (1.00, {"tw": 0, "dip": 0, "lean": 0, "drop": 0, "ext": 0}, "smooth")]


def uppercut(base: dict, u: float, target_fig=None, whiff: float = 0.0):
    """Rear-hand uppercut: sink, the fist drops to the hip, then the legs drive it up under the chin."""
    j = {n: list(v) for n, v in base.items()}
    p = _keyed(UPPER_KEYS, min(1.0, u))
    pelvis = list(j["pelvis"])
    if p["lean"]:
        _pitch_about(j, UPPER, pelvis, math.radians(p["lean"]))
    _twist(j, UPPER, pelvis, math.radians(p["tw"]))
    _add(j, UPPER + ("pelvis", "belly", "hipL", "hipR"), (0.0, 1.5 * p["ext"], -p["dip"]))
    _add(j, ("knL", "knR"), (0.0, 0.5 * p["dip"], -0.5 * p["dip"]))
    head = _v(j["head"])
    sh = j["shR"]
    guard_L = head + np.array((-3.0, 5.0, -6.0))
    guard_R = head + np.array((3.0, 5.0, -6.0))
    T = _aim_point(target_fig, sh, 22.0, head[2] - 8.0)
    low = _v(sh) + np.array((3.0, 7.0, -22.0))
    fist = _lerp(_lerp(guard_R, low, p["drop"]), T, p["ext"])
    if p["drop"] < 1e-3 and p["ext"] < 1e-3:
        fist = guard_R
    hands = {"L": guard_L, "R": _wrist_for(fist, sh)}
    j["elR"] = list(_v(sh) + np.array((2.0, 4.0, -10.0)))
    return j, hands


BLOCK_HANDS = {"L": (-3.2, 4.5, 0.5), "R": (3.2, 4.0, 0.0)}     # fists at the temples (from the head)


def block(base: dict, jolt: float = 0.0):
    """Covering up: forearms up around the face, elbows tight, chin tucked, a slight crouch.
    jolt 0..1: a blow just landed on the guard - the arms and head are driven back."""
    j = {n: list(v) for n, v in base.items()}
    pelvis = list(j["pelvis"])
    _pitch_about(j, UPPER, pelvis, math.radians(7.0 - 9.0 * jolt))
    _add(j, UPPER + ("pelvis", "belly", "hipL", "hipR"), (0.0, -2.0 * jolt, -1.5))
    _add(j, ("knL", "knR"), (0.0, 0.8, -0.7))
    head = _v(j["head"])
    hands = {}
    for side in ("L", "R"):
        off = np.array(BLOCK_HANDS[side]) + np.array((0.0, -2.5 * jolt, 0.0))
        hands[side] = head + off
        sh = _v(j["sh" + side])
        j["el" + side] = list(sh + np.array((0.5 if side == "R" else -0.5, 7.0, -9.0)))
    return j, hands


# ---- kicks -------------------------------------------------------------------------------------------
FRONT = [(0.00, {"ch": 0, "ext": 0, "down": 0, "lean": 0, "push": 0, "arms": 0}, "smooth"),
         (0.13, {"ch": 1, "ext": 0, "down": 0, "lean": -5, "push": 0, "arms": 0.6}, "out"),
         (0.26, {"ch": 1, "ext": 1, "down": 0, "lean": -17, "push": 1, "arms": 1}, "snap"),
         (0.40, {"ch": 1, "ext": 0.85, "down": 0, "lean": -14, "push": 0.8, "arms": 1}, "smooth"),
         (0.56, {"ch": 1, "ext": 0, "down": 0, "lean": -5, "push": 0.2, "arms": 0.6}, "smooth"),
         (0.78, {"ch": 0, "ext": 0, "down": 1, "lean": 0, "push": 0, "arms": 0.2}, "smooth"),
         (1.00, {"ch": 0, "ext": 0, "down": 1, "lean": 0, "push": 0, "arms": 0}, "smooth")]
ROUND = [(0.00, {"ch": 0, "arc": 0, "down": 0, "roll": 0, "piv": 0, "arms": 0, "tw": 0}, "smooth"),
         (0.14, {"ch": 1, "arc": 0, "down": 0, "roll": -12, "piv": 1, "arms": 0.7, "tw": 18}, "out"),
         (0.30, {"ch": 1, "arc": 1, "down": 0, "roll": -26, "piv": 1, "arms": 1, "tw": -28}, "in"),
         (0.42, {"ch": 1, "arc": 1.12, "down": 0, "roll": -24, "piv": 1, "arms": 1, "tw": -40}, "out"),
         (0.62, {"ch": 1, "arc": 0.15, "down": 0, "roll": -8, "piv": 0.6, "arms": 0.5, "tw": -8}, "smooth"),
         (0.82, {"ch": 0, "arc": 0, "down": 1, "roll": 0, "piv": 0.2, "arms": 0.1, "tw": 0}, "smooth"),
         (1.00, {"ch": 0, "arc": 0, "down": 1, "roll": 0, "piv": 0, "arms": 0, "tw": 0}, "smooth")]


def _rotz(v, deg):
    a = math.radians(deg)
    c, s_ = math.cos(a), math.sin(a)
    return np.array((v[0] * c - v[1] * s_, v[0] * s_ + v[1] * c, v[2]))


def _slerp_dir(a, b, k):
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    dot = float(np.clip(np.dot(a, b), -1.0, 1.0))
    om = math.acos(dot)
    if om < 1e-4:
        return a
    return (math.sin((1 - k) * om) * a + math.sin(k * om) * b) / math.sin(om)


def kick(base: dict, base_feet: dict, u: float, target_fig=None, roundhouse: bool = False,
         support_fig=None, whiff: float = 0.0, legs=None, chamber: float = 1.0):
    """(joints, hands, feet) for a kick with the rear (right) leg, built from the MODEL's own right
    hip and leg lengths (legs = (hip, thigh, shin) in figure space; see LiveRig.leg_info) so it
    reads from every camera side:

      front kick   the knee comes up to hip height (chamber x), the hips drive in and the shoulders
                   lean back as the sole drives out into the target, re-chamber, step down a little ahead
      roundhouse   the knee comes up and round from the side at waist height, the shin whips across
                   the front of the target (instep), the support foot pivots 90 deg, the body leans away

    base_feet: the model's stance feet {"L"/"R": (ankle, toe)}; support_fig: the planted left foot."""
    j = {n: list(v) for n, v in base.items()}
    pelvis = list(j["pelvis"])
    p = _keyed(ROUND if roundhouse else FRONT, min(1.0, u))
    if legs is not None:
        H, th, sh = _v(legs[0]), float(legs[1]), float(legs[2])
    else:
        H, th, sh = _v(j["hipR"]), 17.0, 17.0
    a0, t0 = _v(base_feet["R"][0]), _v(base_feet["R"][1])
    if roundhouse:
        T = _v(target_fig) if target_fig is not None else H + np.array((-4.0, 30.0, 12.0))
        to_t = T - H
        hdir = np.array((to_t[0], to_t[1], 0.0))
        hdir = hdir / max(1e-6, float(np.linalg.norm(hdir)))
        kdir = _rotz(hdir, -55.0)                                 # the knee comes round from his right
        K = H + th * (kdir * 0.93 + np.array((0.0, 0.0, -0.36)))
        fold = _rotz(hdir, -165.0) + np.array((0.0, 0.0, -0.2))   # shin cocked back, nearly level
        ext = T - K
        arc = min(1.0, p["arc"])
        sd = _slerp_dir(fold, ext, arc)
        if p["arc"] > 1.0:                                        # follow-through past the target
            sd = _rotz(sd, 120.0 * (p["arc"] - 1.0))
        sd = sd / np.linalg.norm(sd)
        swing = K + sh * sd
        tucked = K + sh * (fold / np.linalg.norm(fold))
        ankle = _lerp(_lerp(a0, tucked, p["ch"]), swing, arc)
        lift = max(p["ch"], arc)
        toe = _lerp(t0 + (ankle - a0), ankle + sd * 5.0, lift)   # toes pointed once off the mat: the instep leads
        pole = K - H if lift > 0.1 else None
        if p["down"]:
            ankle = _lerp(ankle, a0, p["down"])
            toe = _lerp(toe, t0, p["down"])
        tw = math.radians(p["tw"])
        _twist(j, UPPER, pelvis, tw)
        _roll(j, UPPER, pelvis, math.radians(p["roll"]))
        _twist(j, ("hipL", "hipR"), pelvis, tw * 0.5)
    else:
        T = _v(target_fig) if target_fig is not None else H + np.array((0.0, 30.0, 4.0))
        theta = math.radians(min(95.0, 76.0 * chamber))          # thigh lifted forward (90 = level)
        K = H + th * np.array((0.0, math.sin(theta), -math.cos(theta)))
        cham = K + sh * np.array((0.0, 0.22, -0.975))             # shin hanging, foot cocked
        to_t = T - H
        d = to_t / max(1e-6, float(np.linalg.norm(to_t)))
        ext_pt = T - d * 3.5
        ankle = _lerp(_lerp(a0, cham, p["ch"]), ext_pt, p["ext"])
        lift = max(p["ch"], p["ext"])
        toe = ankle + _lerp(np.array((0.0, 4.5, -2.0)), d * 1.5 + np.array((0.0, 0.0, 4.6)), p["ext"])  # sole leads
        toe = _lerp(t0 + (ankle - a0), toe, lift)
        pole = _lerp(np.array((0.0, 1.0, 0.35)), np.array((0.0, 0.3, 1.0)), p["ext"]) if lift > 0.1 else None
        if p["down"]:
            plant_a, plant_t = a0 + np.array((0.0, 4.0, 0.0)), t0 + np.array((0.0, 4.0, 0.0))
            ankle = _lerp(ankle, plant_a, p["down"])
            toe = _lerp(toe, plant_t, p["down"])
        # the hips drive in behind the kick
        _add(j, UPPER + ("pelvis", "belly", "hipL", "hipR"), (0.0, 3.0 * p["push"], 0.0))
    lean = math.radians(p.get("lean", 0.0))
    if lean:
        _pitch_about(j, UPPER, pelvis, lean)
    # arms counter-balance: out and up, the lead hand guarding
    arms = p["arms"]
    head = _v(j["head"])
    hands = {"L": _lerp(head + np.array((-3.0, 5.0, -6.0)), _v(j["shL"]) + np.array((-12.0, 6.0, -4.0)), arms * 0.5),
             "R": _lerp(head + np.array((3.0, 5.0, -6.0)), _v(j["shR"]) + np.array((14.0, -6.0, -8.0)), arms)}
    if whiff > 0.0 and u > 0.3:
        k = whiff * math.sin(math.pi * min(1.0, (u - 0.3) / 0.9))
        _add(j, UPPER, (0.0, 2.5 * k, 0.0))
    sup = support_fig or base_feet["L"]
    feet = {"L": (sup[0], sup[1]), "R": (ankle, toe, pole if p["down"] < 0.6 else None)}
    if roundhouse and p["piv"]:
        # the support foot pivots out on the ball of the foot: its toe swings round about the ankle
        sa, st = _v(sup[0]), _v(sup[1])
        dvec = st - sa
        c, s_ = math.cos(math.radians(-90.0 * p["piv"])), math.sin(math.radians(-90.0 * p["piv"]))
        feet["L"] = (sa, sa + np.array((dvec[0] * c - dvec[1] * s_, dvec[0] * s_ + dvec[1] * c, dvec[2])))
    return j, hands, feet


SPIN_DUR_SCALE = 2.4            # a spinning heel kick: ~0.9 s, the turn itself ~0.25 s (it was a blur at 1.6)
SPIN_KEYS = [(0.00, {"psi": 0, "ch": 0, "ext": 0, "down": 0, "lean": 0, "arms": 0}, "smooth"),
             (0.16, {"psi": 20, "ch": 0.2, "ext": 0, "down": 0, "lean": 0, "arms": 0.3}, "out"),       # wind up
             (0.28, {"psi": -100, "ch": 1, "ext": 0.25, "down": 0, "lean": -6, "arms": 1}, "in"),      # spin
             (0.42, {"psi": -225, "ch": 1, "ext": 1, "down": 0, "lean": -16, "arms": 1}, "lin"),       # the heel lands
             (0.56, {"psi": -320, "ch": 1, "ext": 0.7, "down": 0, "lean": -11, "arms": 0.8}, "out"),   # follow through
             (0.68, {"psi": -360, "ch": 0.4, "ext": 0, "down": 0.5, "lean": -3, "arms": 0.4}, "smooth"),
             (0.82, {"psi": -360, "ch": 0, "ext": 0, "down": 1, "lean": 0, "arms": 0.15}, "smooth"),
             (1.00, {"psi": -360, "ch": 0, "ext": 0, "down": 1, "lean": 0, "arms": 0}, "smooth")]
SPIN_LEG_ANGLE = -135.0          # the kicking leg leaves the body to its right rear (deg, + = to the left)


def _rot_pt(p, c, ang):
    c_ = math.cos(ang)
    s_ = math.sin(ang)
    dx, dy = p[0] - c[0], p[1] - c[1]
    return np.array((c[0] + dx * c_ - dy * s_, c[1] + dx * s_ + dy * c_, p[2]))


def spin_kick(base: dict, base_feet: dict, u: float, target_fig=None, legs=None, support_fig=None,
              whiff: float = 0.0):
    """Spinning heel kick (rear / right leg): a short wind-up, then a full turn to his right on the
    planted left foot; the right leg extends behind him and sweeps round at chest height, the heel
    crossing the target as he comes about; he finishes facing forward again and plants the leg.
    u: 0..1 over the spin's duration (SPIN_DUR_SCALE x a standing kick). (joints, hands, feet)."""
    p = _keyed(SPIN_KEYS, min(1.0, u))
    psi = math.radians(p["psi"])
    if legs is not None:
        H, th, sh = _v(legs[0]), float(legs[1]), float(legs[2])
    else:
        H, th, sh = _v(base["hipR"]), 17.0, 17.0
    sup = support_fig or base_feet["L"]
    P = _v(sup[0])                                            # he pivots on the planted foot
    j = {n: list(v) for n, v in base.items()}
    pelvis = list(j["pelvis"])
    if p["lean"]:
        _roll(j, UPPER, pelvis, math.radians(p["lean"]))      # leaning away from the kicking leg
    head = _v(j["head"])
    guard = {"L": head + np.array((-3.0, 5.0, -6.0)), "R": head + np.array((3.0, 5.0, -6.0))}
    wide = {"L": _v(j["shL"]) + np.array((-13.0, 4.0, -3.0)), "R": _v(j["shR"]) + np.array((12.0, 6.0, -5.0))}
    hands_b = {s: _lerp(guard[s], wide[s], p["arms"]) for s in ("L", "R")}
    for n in list(j):
        j[n] = list(_rot_pt(j[n], P, psi))
    hands = {s: _rot_pt(v, P, psi) for s, v in hands_b.items()}
    Hr = _rot_pt(H, P, psi)
    a0, t0 = _v(base_feet["R"][0]), _v(base_feet["R"][1])
    a0r, t0r = _rot_pt(a0, P, psi), _rot_pt(t0, P, psi)
    # the leg's direction in the world: the body's turn plus where it leaves the body
    th_dir = psi + math.radians(SPIN_LEG_ANGLE)
    ldir = np.array((-math.sin(th_dir), math.cos(th_dir), 0.0))
    reach = (th + sh) * 0.97
    zt = float(target_fig[2]) if target_fig is not None else H[2] + 10.0
    el = math.asin(max(-0.6, min(0.6, (zt - Hr[2]) / reach)))
    ext = Hr + reach * (ldir * math.cos(el) + np.array((0.0, 0.0, math.sin(el))))
    cham = _rot_pt(H + np.array((2.0, 5.0, -14.0)), P, psi)  # knee up, foot tucked under it
    ankle = _lerp(_lerp(a0r, cham, p["ch"]), ext, p["ext"])
    lift = max(p["ch"], p["ext"])
    toe = _lerp(t0r + (ankle - a0r), ankle + ldir * 4.5, lift)
    pole = _lerp(_rot_pt(np.array((0.0, 1.0, 0.0)), (0, 0, 0), psi), np.array((0.0, 0.0, 1.0)), p["ext"]) if lift > 0.1 else None
    if p["down"]:
        ankle = _lerp(ankle, a0, p["down"])
        toe = _lerp(toe, t0, p["down"])
    sa, st = _v(sup[0]), _v(sup[1])
    feet = {"L": (sa, _rot_pt(st, sa, psi)),                  # the support foot turns on the spot
            "R": (ankle, toe, pole if p["down"] < 0.6 else None)}
    if whiff > 0.0 and u > 0.35:
        k = whiff * math.sin(math.pi * min(1.0, (u - 0.35) / 0.6))
        _add(j, UPPER, (0.0, 0.0, -1.5 * k))                  # off balance after missing
    return j, hands, feet


def dropkick(u: float) -> dict:
    """Running dropkick: he leaves his feet, the body lays back and both legs drive out together at
    chest height, then he comes down flat on his back. Figure joints, lowest point on the mat (the
    sim lifts him through the air)."""
    from render3d import poses as P
    k = _keyed([(0.0, {"tilt": 0, "leg": 20, "kn": 40}, "smooth"),
                (0.18, {"tilt": -35, "leg": 70, "kn": 70}, "out"),          # take-off: knees tucked
                (0.34, {"tilt": -28, "leg": 84, "kn": 4}, "snap"),          # both feet out, chest high
                (0.55, {"tilt": -55, "leg": 84, "kn": 10}, "smooth"),
                (0.85, {"tilt": -88, "leg": 30, "kn": 30}, "in"),           # down flat
                (1.00, {"tilt": -90, "leg": 10, "kn": 20}, "smooth")], min(1.0, u))
    j = P.pose(lean=0, legs=((k["leg"], k["kn"]), (k["leg"], k["kn"])), arms=((70, 60, 30), (70, 60, 30)),
               stance_w=2.0, ground=False)
    return P.tilt(j, k["tilt"], lift=-3.5)


def clothesline_hands(j: dict, u: float):
    """Running clothesline: the right arm swings out straight, at the opponent's neck, the left in guard."""
    head = _v(j["head"])
    sh = _v(j["shR"])
    k = min(1.0, max(0.0, u / 0.3)) * (1.0 - max(0.0, (u - 0.75) / 0.25))
    out_ = sh + np.array((20.0, 10.0, 1.0))
    guard = head + np.array((3.0, 5.0, -6.0))
    return {"L": head + np.array((-3.0, 5.0, -6.0)), "R": _lerp(guard, out_, k)}


# ---- reactions -------------------------------------------------------------------------------------------
REACTION_POWER = {0: 0.55, 1: 0.95, 2: 1.45}    # jab / cross / hook


def reaction(u: float, struck_step: int, side: float, power: float | None = None):
    from render3d import poses as P
    return P.hit_react(u, side, REACTION_POWER.get(int(struck_step), 1.0) if power is None else power)
