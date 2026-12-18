"""Keyframed grapple choreography (look-and-animation step 6).

The generic throw renderer (move_poses) assembles a throw from a classified pose per body, an arc
and grip IK. For the most-used moves that is replaced by authored choreography: keyframes of both
bodies over the move's progress (0 = start of the throw, 1 = the primary impact), each giving

    atk / vic   upright base pose (figure space, from poses.pose())
    apos        attacker pelvis (x, y, z) relative to the attacker's sim position, in his frame
    arot        attacker (pitch, roll) about his pelvis, degrees
    vpos        victim pelvis (x, y, z) in the attacker's frame (z: inches above the mat)
    vrot        victim (pitch, roll, yaw) degrees; yaw 180 = facing the attacker
    grip        attacker hand targets on the victim (move_poses.GRIP_POINTS)
    ease        easing into this key ("inout", "in", "out", "lin", "snap")

Base poses interpolate as joints; rotations and placements interpolate as angles/positions, so a
victim flipped 270 degrees stays rigid through the arc. After the impact the victim slides onto the
sim's landing spot, so gameplay positions stay authoritative. Visual only.

Pitch: + tips the body forward (head toward its front). Roll: + tips the head to its right.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from render3d import poses as P


# ---------------------------------------------------------------------------------------------
# Base poses
# ---------------------------------------------------------------------------------------------
def _p(**kw):
    kw.setdefault("ground", True)
    return P.pose(**kw)


BASE = {
    # attacker
    "ready": lambda: _p(lean=16, legs=((18, 30), (2, 22)), arms=((60, 26, 70, 0.4), (56, 26, 74, 0.4)), stance_w=8),
    "dip": lambda: _p(lean=30, legs=((40, 70), (24, 56)), arms=((70, 24, 50, 0.3), (70, 24, 50, 0.3)), stance_w=10),
    "drive": lambda: _p(lean=-6, legs=((8, 12), (-6, 8)), arms=((150, 20, 30), (150, 20, 30)), stance_w=8),
    "overhead": lambda: _p(lean=-4, legs=((6, 10), (-6, 8)), arms=((172, 16, 6), (172, 16, 6)), stance_w=9),
    "carry": lambda: _p(lean=-8, legs=((8, 14), (-6, 10)), arms=((90, 22, 70, 0.3), (90, 22, 70, 0.3)), stance_w=9),
    "shoulders": lambda: _p(lean=6, legs=((10, 18), (-4, 14)), arms=((150, 30, 70), (150, 30, 70)), stance_w=9),
    "slam": lambda: _p(lean=48, legs=((36, 58), (6, 34)), arms=((80, 20, 20), (80, 20, 20)), stance_w=11),
    "kneel": lambda: _p(lean=10, legs=((90, 90), (0, 90)), arms=((60, 24, 40), (60, 24, 40)), stance_w=6),
    "sit": lambda: _p(lean=8, legs=((88, 6), (88, 6)), arms=((40, 30, 30), (40, 30, 30)), stance_w=6),
    "lying": lambda: _p(lean=0, legs=((4, 6), (-2, 4)), arms=((40, 34, 30), (40, 34, 30)), stance_w=6),
    "bridge": lambda: _p(lean=-20, legs=((30, 80), (30, 80)), arms=((150, 20, 20), (150, 20, 20)), stance_w=8),
    "turn": lambda: _p(lean=20, legs=((24, 40), (6, 30)), arms=((80, 30, 60), (40, 30, 60)), stance_w=9, twist=40),
    # victim
    "limp": lambda: _p(lean=8, legs=((6, 10), (-4, 8)), arms=((14, 16, 24), (14, 16, 24)), stance_w=3),
    "bent": lambda: _p(lean=62, legs=((12, 18), (0, 14)), arms=((36, 22, 30), (36, 22, 30)), stance_w=5, head_pitch=18),
    "tuck": lambda: _p(lean=26, legs=((76, 96), (66, 90)), arms=((70, 34, 60), (70, 34, 60)), stance_w=4),
    "flail": lambda: _p(lean=-6, legs=((22, 30), (-14, 20)), arms=((120, 50, 30), (100, 44, 40)), stance_w=6),
    "flat": lambda: _p(lean=0, legs=((2, 4), (-2, 4)), arms=((30, 40, 20), (30, 40, 20)), stance_w=7),
    "piked": lambda: _p(lean=-4, legs=((2, 2), (2, 2)), arms=((10, 20, 30), (10, 20, 30)), stance_w=2),
    "seated": lambda: _p(lean=10, legs=((86, 30), (86, 30)), arms=((60, 30, 40), (60, 30, 40)), stance_w=7),
    # RC6 finisher bodies
    "taunt_up": lambda: _p(lean=-6, legs=((8, 12), (-6, 10)), arms=((168, 30, 18), (166, 34, 22)), stance_w=9,
                           head_pitch=-18),
    "legdrop_air": lambda: _p(lean=-24, legs=((96, 4), (40, 70)), arms=((70, 50, 20), (70, 50, 20)), stance_w=6,
                              ground=False),
    "legdrop_sit": lambda: _p(lean=-6, legs=((92, 0), (70, 70)), arms=((40, 50, 20), (40, 50, 20)), stance_w=7,
                              ground=False),
    "elbow_air": lambda: _p(lean=0, legs=((6, 20), (-6, 30)), arms=((150, 40, 30), (88, 10, 150, 0.6)), stance_w=6,
                            ground=False),
    "superkick": lambda: P.superkick(0.30),
    "chamber": lambda: P.superkick(0.15),
    "stagger": lambda: _p(lean=22, legs=((10, 24), (-4, 20)), arms=((14, 30, 30), (20, 26, 40)), stance_w=6,
                          head_pitch=18),
}
_BASE_CACHE: dict = {}


def base(name: str) -> dict:
    j = _BASE_CACHE.get(name)
    if j is None:
        j = _BASE_CACHE[name] = BASE[name]()
    return j


# ---------------------------------------------------------------------------------------------
# Keyframes
# ---------------------------------------------------------------------------------------------
@dataclass
class K:
    p: float
    atk: str = "ready"
    vic: str = "limp"
    vpos: tuple = (0.0, 26.0, None)          # z None: natural standing pelvis height
    vrot: tuple = (0.0, 0.0, 180.0)
    apos: tuple = (0.0, 0.0, None)
    arot: tuple = (0.0, 0.0)
    grip: str | None = "collar"
    ease: str = "inout"
    vground: bool = False
    aground: bool = False
    turn: float = 0.0          # degrees the attacker turns (+ = to his left), carrying the victim round


def _ease(k: float, kind: str) -> float:
    k = max(0.0, min(1.0, k))
    if kind == "lin":
        return k
    if kind == "in":
        return k * k * k
    if kind == "out":
        return 1.0 - (1.0 - k) ** 3
    if kind == "snap":
        return 1.0 - (1.0 - k) ** 5
    return k * k * (3.0 - 2.0 * k)


def _rotate(j: dict, pitch: float, roll: float) -> dict:
    """Rotate a figure about its pelvis: pitch about x (+ = head forward), then roll about y."""
    px, py, pz = j["pelvis"]
    a, b = math.radians(pitch), math.radians(roll)
    ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
    out = {}
    for n, (x, y, z) in j.items():
        x, y, z = x - px, y - py, z - pz
        y, z = y * ca + z * sa, -y * sa + z * ca
        x, z = x * cb + z * sb, -x * sb + z * cb
        out[n] = (x, y, z)
    return out


_RAD = {"pelvis": 4.0, "belly": 4.2, "chest": 4.8, "neck": 2.5, "head": 4.3, "shL": 3.2, "shR": 3.2,
        "elL": 1.8, "elR": 1.8, "haL": 1.4, "haR": 1.4, "hipL": 3.6, "hipR": 3.6, "knL": 2.2,
        "knR": 2.2, "anL": 3.0, "anR": 3.0, "toL": 0.9, "toR": 0.9}


def _floor_lift(j: dict) -> float:
    """Height to raise a pelvis-centred figure so its lowest part rests on the mat."""
    return -min(p[2] - _RAD.get(n, 2.0) for n, p in j.items())


def _seg(keys, p):
    if p <= keys[0].p:
        return keys[0], keys[0], 0.0
    for a, b in zip(keys, keys[1:]):
        if p <= b.p:
            return a, b, _ease((p - a.p) / max(1e-6, b.p - a.p), b.ease)
    return keys[-1], keys[-1], 0.0


def _lerp(a, b, k):
    return a + (b - a) * k


def _body(base_a, base_b, k, rot_a, rot_b, pos_a, pos_b, ground_a, ground_b):
    j = P.lerp_pose(base(base_a), base(base_b), k)
    rot = tuple(_lerp(x, y, k) for x, y in zip(rot_a, rot_b))
    jr = _rotate(j, rot[0], rot[1])
    nat = base(base_b if k > 0.5 else base_a)["pelvis"][2]
    za = _floor_lift(_rotate(base(base_a), rot_a[0], rot_a[1])) if ground_a else (pos_a[2] if pos_a[2] is not None else nat)
    zb = _floor_lift(_rotate(base(base_b), rot_b[0], rot_b[1])) if ground_b else (pos_b[2] if pos_b[2] is not None else nat)
    if ground_a or ground_b:
        lift_now = _floor_lift(jr)
        za = lift_now if ground_a else za
        zb = lift_now if ground_b else zb
    pos = (_lerp(pos_a[0], pos_b[0], k), _lerp(pos_a[1], pos_b[1], k), _lerp(za, zb, k))
    return jr, pos, rot


def turn_at(keys: list, p: float) -> float:
    """The attacker's turn (radians) at progress p."""
    a, b, k = _seg(keys, p)
    return math.radians(_lerp(a.turn, b.turn, k))


def evaluate(keys: list, p: float):
    """-> (atk joints pelvis-centred, atk pelvis pos, victim joints pelvis-centred, victim pelvis
    pos in the attacker frame, victim yaw deg, grip)."""
    a, b, k = _seg(keys, p)
    aj, apos, _ = _body(a.atk, b.atk, k, a.arot, b.arot, a.apos, b.apos, a.aground, b.aground)
    vj, vpos, vrot3 = _body(a.vic, b.vic, k, a.vrot[:2], b.vrot[:2], a.vpos, b.vpos, a.vground, b.vground)
    yaw = _lerp(a.vrot[2], b.vrot[2], k)
    grip = b.grip if k > 0.5 else a.grip
    return aj, apos, vj, vpos, yaw, grip


# ---------------------------------------------------------------------------------------------
# Templates (one per move family). Front tie-up start: victim facing the attacker 24-26 in away.
# ---------------------------------------------------------------------------------------------
STAND = 37.5


# (y, z) of the carried victim's pelvis at the two carry keys. The 3D mode uses the default; the
# pre-rendered sprite prototype (tools/export_pose_set.py --moves "BODY SLAM") carries him lower,
# across the shoulders, so the hold reads from every camera side.
BODY_SLAM_CARRY = ((6, 62), (8, 64))


BODY_SLAM_STYLE = ""      # "fp": the live prototype's Fire Pro style slam (body_slam_fp)


def body_slam_fp():
    """Fire Pro style body slam (the user's reference clip): from the collar tie the attacker dips,
    hooks an arm between the legs, scoops the man up and across his chest (head low on the far
    side, legs swinging), steps and turns a quarter with him, drives him down flat, stays bent
    over him a beat, then straightens and backs off half a step."""
    return [K(0.0, "ready", "limp", (0, 24, None), (0, 0, 180), grip="collar"),
            K(0.16, "dip", "bent", (0, 17, 31), (28, 0, 180), apos=(0, 1, None), grip="waist"),
            K(0.36, "carry", "flail", (0, 9, 50), (-62, -10, 90), apos=(0, 1, None), grip="cradle", ease="out"),
            K(0.48, "carry", "flat", (0, 8, 57), (-94, -24, 90), apos=(0, 1, None), grip="cradle"),
            K(0.62, "carry", "flail", (0, 12, 58), (-96, -18, 90), apos=(0, 6, None), grip="cradle", turn=40),
            K(0.76, "carry", "flat", (0, 15, 57), (-92, -12, 90), apos=(0, 8, None), grip="cradle", turn=78),
            K(1.0, "slam", "flat", (0, 26, 0), (-90, 0, 90), apos=(0, 8, None), grip="cradle", ease="in",
              vground=True, turn=90),
            K(1.14, "slam", "flat", (0, 26, 0), (-90, 0, 90), apos=(0, 8, None), grip=None, vground=True, turn=90),
            K(1.3, "ready", "flat", (0, 26, 0), (-90, 0, 90), apos=(0, 3, None), grip=None, vground=True, turn=90)]


def body_slam():
    if BODY_SLAM_STYLE == "fp":
        return body_slam_fp()
    (y1, z1), (y2, z2) = BODY_SLAM_CARRY
    return [K(0.0, "ready", "limp", (0, 24, None), (0, 0, 180), grip="collar"),
            K(0.22, "dip", "bent", (0, 18, 34), (20, 0, 180), grip="waist"),
            K(0.52, "carry", "flat", (0, y1, z1), (-90, 0, 90), grip="cradle", ease="out"),
            K(0.68, "carry", "flat", (0, y2, z2), (-92, 0, 90), grip="cradle"),
            K(1.0, "slam", "flat", (0, 24, 0), (-90, 0, 90), grip="cradle", ease="in", vground=True),
            K(1.3, "ready", "flat", (0, 26, 0), (-90, 0, 90), grip=None, vground=True)]


SUPLEX_DELAYED = False     # sprite prototype: lift, hold the man upside down, then fall back together


def delayed_vertical_suplex():
    """Fire Pro style delayed vertical suplex: front facelock, lift to a straight vertical hang,
    hold, then the attacker topples back and both land flat."""
    return [K(0.0, "ready", "bent", (0, 20, 34), (50, 0, 180), grip="facelock"),
            K(0.16, "dip", "bent", (0, 16, 30), (72, 0, 180), grip="facelock"),
            K(0.42, "overhead", "piked", (0, 4, 72), (175, 0, 180), grip="facelock", ease="out"),
            K(0.5, "overhead", "piked", (0, 2, 78), (182, 0, 180), grip="facelock"),
            K(0.74, "overhead", "piked", (0, 1, 79), (180, 0, 180), arot=(-6, 0), grip="facelock"),
            K(0.86, "overhead", "piked", (0, -14, 62), (212, 0, 180), apos=(0, -3, None), arot=(-32, 0),
              grip="facelock", ease="in"),
            K(0.94, "bridge", "piked", (0, -26, 34), (245, 0, 180), apos=(0, -5, 16), arot=(-68, 0),
              grip="facelock", ease="in"),
            K(1.0, "lying", "flat", (0, -34, 0), (270, 0, 180), apos=(0, -6, 0), arot=(-90, 0),
              grip=None, ease="in", vground=True, aground=True),
            K(1.3, "lying", "flat", (0, -38, 0), (270, 0, 180), apos=(0, -6, 0), arot=(-90, 0),
              grip=None, vground=True, aground=True)]


def vertical_suplex(speed=1.0):
    if SUPLEX_DELAYED and speed == 1.0:
        return delayed_vertical_suplex()
    s = speed
    return [K(0.0, "ready", "bent", (0, 20, 34), (50, 0, 180), grip="facelock"),
            K(0.2 / s, "dip", "bent", (0, 16, 32), (70, 0, 180), grip="facelock"),
            K(0.55 / s, "overhead", "piked", (0, 4, 74), (178, 0, 180), grip="facelock", ease="out"),
            K(min(0.95, 0.72 / s), "overhead", "piked", (0, 2, 76), (182, 0, 180), grip="facelock"),
            K(1.0, "lying", "flat", (0, -34, 0), (270, 0, 180), apos=(0, -6, 0), arot=(-90, 0),
              grip=None, ease="in", vground=True, aground=True),
            K(1.3, "lying", "flat", (0, -38, 0), (270, 0, 180), apos=(0, -6, 0), arot=(-90, 0),
              grip=None, vground=True, aground=True)]


def german_suplex():
    return [K(0.0, "ready", "limp", (0, 14, None), (0, 0, 0), grip="waist"),
            K(0.25, "dip", "limp", (0, 12, 34), (-6, 0, 0), grip="waist"),
            K(0.6, "bridge", "tuck", (0, -6, 58), (-150, 0, 0), apos=(0, -4, None), arot=(-40, 0), grip="waist", ease="out"),
            K(1.0, "bridge", "tuck", (0, -26, 22), (-205, 0, 0), apos=(0, -10, 18), arot=(-100, 0), grip="waist", ease="in"),
            K(1.3, "lying", "flat", (0, -32, 0), (-270, 0, 0), apos=(0, -10, 0), arot=(-90, 0), grip=None,
              vground=True, aground=True)]


def powerbomb():
    return [K(0.0, "ready", "bent", (0, 18, 32), (80, 0, 180), grip="waist"),
            K(0.25, "dip", "bent", (0, 12, 30), (95, 0, 180), grip="waist"),
            K(0.55, "shoulders", "seated", (0, 2, 70), (-10, 0, 180), grip="waist", ease="out"),
            K(0.75, "overhead", "seated", (0, 4, 76), (-20, 0, 180), grip="waist"),
            K(1.0, "slam", "flat", (0, 22, 0), (-90, 0, 180), grip="waist", ease="in", vground=True),
            K(1.3, "slam", "flat", (0, 24, 0), (-90, 0, 180), grip=None, vground=True)]


def piledriver():
    return [K(0.0, "ready", "bent", (0, 18, 32), (80, 0, 180), grip="waist"),
            K(0.3, "dip", "bent", (0, 10, 34), (110, 0, 180), grip="waist"),
            K(0.62, "carry", "piked", (0, 6, 58), (180, 0, 180), grip="waist", ease="out"),
            K(0.85, "carry", "piked", (0, 6, 60), (180, 0, 180), grip="waist"),
            K(1.0, "sit", "piked", (0, 8, 37), (180, 0, 180), apos=(0, -4, 0), grip="waist", ease="snap", aground=True),
            K(1.35, "sit", "flat", (0, 22, 0), (-90, 0, 180), apos=(0, -4, 0), grip=None, vground=True, aground=True)]


def ddt():
    return [K(0.0, "ready", "bent", (0, 20, 34), (55, 0, 180), grip="facelock"),
            K(0.4, "ready", "bent", (0, 18, 34), (60, 0, 180), grip="facelock"),
            K(0.75, "sit", "bent", (0, 16, 24), (105, 0, 180), apos=(0, -8, 14), arot=(-40, 0), grip="facelock", ease="in"),
            K(1.0, "lying", "flat", (0, 18, 0), (88, 0, 180), apos=(0, -12, 0), arot=(-90, 0), grip="facelock",
              ease="snap", vground=True, aground=True),
            K(1.3, "lying", "flat", (0, 20, 0), (90, 0, 180), apos=(0, -12, 0), arot=(-90, 0), grip=None,
              vground=True, aground=True)]


def hip_toss(speed=1.0):
    return [K(0.0, "ready", "limp", (8, 18, None), (0, 0, 180), grip="waist"),
            K(0.3 / speed, "turn", "limp", (6, 12, 40), (30, 0, 180), grip="waist"),
            K(0.65 / speed, "turn", "flail", (0, 16, 62), (150, 0, 180), grip="waist", ease="out"),
            K(1.0, "slam", "flat", (0, 28, 0), (270, 0, 180), grip="wrist", ease="in", vground=True),
            K(1.3, "ready", "flat", (0, 30, 0), (270, 0, 180), grip=None, vground=True)]


def backbreaker():
    return [K(0.0, "ready", "limp", (0, 24, None), (0, 0, 180), grip="collar"),
            K(0.25, "dip", "bent", (0, 16, 36), (20, 0, 180), grip="waist"),
            K(0.6, "carry", "flat", (0, 6, 60), (-90, 0, 90), grip="cradle", ease="out"),
            K(1.0, "kneel", "flat", (-2, 12, 27), (-96, 0, 90), grip="cradle", ease="snap"),
            K(1.3, "kneel", "flat", (0, 22, 0), (-90, 0, 90), grip=None, vground=True)]


def neckbreaker():
    return [K(0.0, "ready", "limp", (8, 6, None), (0, 0, 0), grip="facelock"),
            K(0.45, "turn", "limp", (8, 4, None), (-10, 0, 0), grip="facelock"),
            K(1.0, "lying", "flat", (10, -16, 0), (-90, 0, 0), apos=(0, -10, 0), arot=(-90, 0), grip="facelock",
              ease="in", vground=True, aground=True),
            K(1.3, "lying", "flat", (12, -20, 0), (-90, 0, 0), apos=(0, -10, 0), arot=(-90, 0), grip=None,
              vground=True, aground=True)]


def atomic_drop():
    return [K(0.0, "ready", "limp", (0, 14, None), (0, 0, 0), grip="waist"),
            K(0.3, "dip", "limp", (0, 12, 34), (0, 0, 0), grip="waist"),
            K(0.65, "carry", "tuck", (0, 10, 62), (0, 0, 0), grip="waist", ease="out"),
            K(1.0, "kneel", "tuck", (0, 12, 38), (-6, 0, 0), grip="waist", ease="snap"),
            K(1.3, "ready", "limp", (0, 22, None), (10, 0, 0), grip=None)]


def spinebuster():
    return [K(0.0, "ready", "limp", (0, 22, None), (0, 0, 180), grip="waist"),
            K(0.35, "carry", "tuck", (0, 12, 50), (-20, 0, 150), grip="waist", ease="out"),
            K(0.7, "carry", "tuck", (0, 12, 52), (-40, 0, 110), grip="waist"),
            K(1.0, "slam", "flat", (0, 22, 0), (-90, 0, 90), apos=(0, 6, None), grip="waist", ease="in", vground=True),
            K(1.3, "kneel", "flat", (0, 24, 0), (-90, 0, 90), apos=(0, 8, None), grip=None, vground=True)]


def stunner():
    # WRC18.3: Attacker drops into a sit-out while victim stands behind the shoulder facing the
    # same direction, jaw snapped down onto the shoulder with zero leg/torso interpenetration.
    return [K(0.0, "ready", "bent", (0, 20, 34), (40, 0, 180), grip="facelock"),
            K(0.4, "turn", "bent", (0, -12, 34), (34, 0, 0), grip="facelock"),
            K(1.0, "sit", "bent", (0, -16, 29), (50, 0, 0), apos=(0, 0, 0), grip="facelock", ease="snap", aground=True),
            K(1.35, "sit", "flat", (0, -30, 0), (-90, 0, 0), grip=None, ease="in", vground=True, aground=True)]


def bulldog():
    return [K(0.0, "ready", "limp", (6, 8, None), (0, 0, 0), grip="facelock"),
            K(0.55, "dip", "bent", (6, 18, 30), (40, 0, 0), apos=(0, 10, None), grip="facelock"),
            K(1.0, "lying", "flat", (6, 26, 0), (90, 0, 0), apos=(0, 14, 0), arot=(80, 0), grip="facelock",
              ease="snap", vground=True, aground=True),
            K(1.3, "lying", "flat", (6, 28, 0), (90, 0, 0), apos=(0, 14, 0), arot=(80, 0), grip=None,
              vground=True, aground=True)]


def fireman_slam():
    """AA / F5 / FU: victim draped over the shoulders, flipped off the front onto the back."""
    return [K(0.0, "ready", "bent", (0, 18, 32), (60, 0, 180), grip="waist"),
            K(0.3, "dip", "bent", (0, 8, 40), (90, 0, 90), grip="cradle"),
            K(0.62, "shoulders", "flat", (0, 0, 66), (90, 0, 90), grip="cradle", ease="out"),
            K(0.82, "shoulders", "flat", (0, 4, 68), (120, 0, 90), grip="cradle"),
            K(1.0, "slam", "flat", (0, 24, 0), (270, 0, 90), grip="cradle", ease="in", vground=True),
            K(1.3, "ready", "flat", (0, 26, 0), (270, 0, 90), grip=None, vground=True)]


def side_slam():
    """Rock Bottom / side slam / uranage."""
    return [K(0.0, "ready", "limp", (10, 10, None), (0, 0, 90), grip="collar"),
            K(0.4, "dip", "limp", (10, 8, 40), (-10, 0, 90), grip="shoulder"),
            K(0.7, "carry", "flat", (10, 10, 58), (-60, 0, 90), grip="shoulder", ease="out"),
            K(1.0, "slam", "flat", (8, 24, 0), (-90, 0, 90), grip="shoulder", ease="in", vground=True),
            K(1.3, "kneel", "flat", (8, 26, 0), (-90, 0, 90), grip=None, vground=True)]


def press_slam():
    """Gorilla press: overhead at arm's length, then dropped flat."""
    return [K(0.0, "ready", "limp", (0, 22, None), (0, 0, 180), grip="collar"),
            K(0.25, "dip", "limp", (0, 14, 40), (20, 0, 90), grip="overhead"),
            K(0.55, "overhead", "flat", (0, 2, 88), (90, 0, 90), grip="overhead", ease="out"),
            K(0.8, "overhead", "flat", (0, 2, 90), (90, 0, 90), grip="overhead"),
            K(1.0, "drive", "flat", (0, 24, 0), (90, 0, 90), grip=None, ease="in", vground=True),
            K(1.3, "ready", "flat", (0, 26, 0), (90, 0, 90), grip=None, vground=True)]


def chokeslam():
    return [K(0.0, "ready", "limp", (0, 22, None), (0, 0, 180), grip="collar"),
            K(0.4, "carry", "limp", (0, 20, 54), (-8, 0, 180), grip="collar", ease="out"),
            K(0.7, "overhead", "flail", (0, 18, 64), (-14, 0, 180), grip="collar"),
            K(1.0, "slam", "flat", (0, 24, 0), (-90, 0, 180), grip="collar", ease="in", vground=True),
            K(1.3, "ready", "flat", (0, 26, 0), (-90, 0, 180), grip=None, vground=True)]


def fallaway():
    return [K(0.0, "ready", "limp", (0, 22, None), (0, 0, 180), grip="collar"),
            K(0.35, "carry", "flat", (0, 6, 58), (-90, 0, 90), grip="cradle", ease="out"),
            K(0.7, "bridge", "flat", (0, -10, 62), (-100, 0, 90), apos=(0, -6, None), arot=(-30, 0), grip="cradle"),
            K(1.0, "lying", "flat", (0, -40, 0), (-90, 0, 90), apos=(0, -10, 0), arot=(-90, 0), grip=None,
              ease="in", vground=True, aground=True),
            K(1.3, "lying", "flat", (0, -42, 0), (-90, 0, 90), apos=(0, -10, 0), arot=(-90, 0), grip=None,
              vground=True, aground=True)]


def snapmare():
    return [K(0.0, "ready", "bent", (0, 18, 34), (40, 0, 180), grip="facelock"),
            K(0.5, "kneel", "tuck", (0, 12, 34), (120, 0, 180), grip="facelock", ease="in"),
            K(1.0, "kneel", "seated", (0, 16, 0), (0, 0, 0), grip=None, ease="out", vground=True),
            K(1.3, "ready", "seated", (0, 16, 0), (0, 0, 0), grip=None, vground=True)]


def headlock_takedown():
    return [K(0.0, "ready", "bent", (6, 10, 34), (40, 0, 0), grip="facelock"),
            K(0.6, "dip", "bent", (6, 12, 26), (60, 30, 0), grip="facelock"),
            K(1.0, "kneel", "flat", (8, 16, 0), (-90, 0, 0), grip="facelock", ease="in", vground=True),
            K(1.3, "kneel", "flat", (8, 16, 0), (-90, 0, 0), grip="facelock", vground=True)]


def mat_slam():
    """Hair-pull mat slam: head yanked down, victim driven face first, attacker stays up."""
    return [K(0.0, "ready", "limp", (0, 22, None), (0, 0, 180), grip="facelock"),
            K(0.45, "ready", "bent", (0, 20, 34), (50, 0, 180), grip="facelock"),
            K(1.0, "slam", "flat", (0, 22, 0), (90, 0, 180), grip="facelock", ease="snap", vground=True),
            K(1.3, "ready", "flat", (0, 24, 0), (90, 0, 180), grip=None, vground=True)]


def leg_sweep():
    """Russian leg sweep: side by side, leg swept, both fall back."""
    return [K(0.0, "ready", "limp", (9, 4, None), (0, 0, 0), grip="collar"),
            K(0.5, "turn", "limp", (9, 2, None), (-12, 0, 0), grip="collar"),
            K(1.0, "lying", "flat", (11, -14, 0), (-90, 0, 0), apos=(0, -8, 0), arot=(-90, 0), grip="collar",
              ease="in", vground=True, aground=True),
            K(1.3, "lying", "flat", (12, -16, 0), (-90, 0, 0), apos=(0, -8, 0), arot=(-90, 0), grip=None,
              vground=True, aground=True)]


def headbutt():
    return [K(0.0, "ready", "limp", (0, 20, None), (0, 0, 180), grip="collar"),
            K(0.6, "ready", "limp", (0, 20, None), (0, 0, 180), arot=(-18, 0), grip="collar", ease="out"),
            K(1.0, "ready", "limp", (0, 22, None), (-24, 0, 180), arot=(22, 0), grip="collar", ease="snap"),
            K(1.35, "ready", "bent", (0, 30, 34), (30, 0, 180), grip=None)]


# ---- RC6 signature finishers ------------------------------------------------------------------
def leg_drop_finisher():
    """Atomic leg drop: the opponent is shoved down across the attacker's path, the attacker
    plays to the crowd, leaps and drops the back of his leg across the chest."""
    return [K(0.0, "ready", "limp", (0, 24, None), (0, 0, 180), grip="collar"),
            K(0.18, "drive", "flail", (0, 30, 26), (-50, 0, 180), grip=None, ease="out"),
            K(0.34, "taunt_up", "flat", (2, 34, 0), (-90, 0, 90), grip=None, ease="in", vground=True),
            K(0.62, "taunt_up", "flat", (2, 34, 0), (-90, 0, 90), apos=(0, 4, None), grip=None, vground=True),
            K(0.82, "legdrop_air", "flat", (2, 34, 0), (-90, 0, 90), apos=(-14, 18, 34), arot=(-25, 0), grip=None,
              ease="out", vground=True),
            K(1.0, "legdrop_sit", "flat", (2, 34, 0), (-90, 0, 90), apos=(-14, 18, 4), arot=(-12, 0), grip=None,
              ease="in", vground=True),
            K(1.3, "legdrop_sit", "flat", (2, 34, 0), (-90, 0, 90), apos=(-14, 18, 4), arot=(-12, 0), grip=None,
              vground=True)]


def elbow_drop_finisher(height=46.0):
    """Flying elbow: opponent down, attacker springs up and comes down chest-first, elbow driven
    into the heart."""
    return [K(0.0, "ready", "limp", (0, 24, None), (0, 0, 180), grip="collar"),
            K(0.2, "drive", "flail", (0, 30, 26), (-50, 0, 180), grip=None, ease="out"),
            K(0.36, "taunt_up", "flat", (0, 34, 0), (-90, 0, 90), grip=None, ease="in", vground=True),
            K(0.55, "taunt_up", "flat", (0, 34, 0), (-90, 0, 90), grip=None, vground=True),
            K(0.8, "elbow_air", "flat", (0, 34, 0), (-90, 0, 90), apos=(0, 20, height), arot=(70, 0), grip=None,
              ease="out", vground=True),
            K(1.0, "elbow_air", "flat", (0, 34, 0), (-90, 0, 90), apos=(0, 28, 10), arot=(88, 0), grip=None,
              ease="in", vground=True),
            K(1.3, "kneel", "flat", (0, 34, 0), (-90, 0, 90), apos=(0, 18, None), grip=None, vground=True)]


def superkick_finisher():
    """Sweet Chin Music: the dazed opponent staggers in, the attacker chambers, the kick snaps
    the head back and the body drops flat."""
    return [K(0.0, "ready", "stagger", (0, 40, None), (0, 0, 180), grip=None),
            K(0.55, "chamber", "stagger", (0, 36, None), (0, 0, 180), grip=None),
            K(1.0, "superkick", "limp", (0, 38, None), (-26, 0, 180), grip=None, ease="snap"),
            K(1.3, "ready", "flat", (0, 52, 0), (-90, 0, 180), grip=None, ease="in", vground=True)]


# move-name pattern -> template (first match wins)
TEMPLATES = (
    (r"LEG DROP|LEGDROP", leg_drop_finisher),
    (r"GIANT ELBOW", lambda: elbow_drop_finisher(30.0)),
    (r"ELBOW DROP|FLYING ELBOW|PEOPLE'S ELBOW", elbow_drop_finisher),
    (r"SWEET CHIN|SUPERKICK", superkick_finisher),
    (r"HEADBUTT|HEAD BUTT", headbutt),
    (r"HAIR-PULL|MAT SLAM", mat_slam),
    (r"RUSSIAN LEG SWEEP|LEG SWEEP", leg_sweep),
    (r"SIDEWALK", side_slam),
    (r"RAZOR'S EDGE|CRUCIFIX", powerbomb),
    (r"FULL NELSON", german_suplex),
    (r"GERMAN|BELLY TO BACK|BELLY-TO-BACK|BACK DROP", german_suplex),
    (r"SNAP SUPLEX|EXPLODER|BELLY TO BELLY|BELLY-TO-BELLY", lambda: vertical_suplex(1.35)),
    (r"PERFECT-PLEX|FISHERMAN", lambda: vertical_suplex(1.15)),   # a quick suplex (the bridge pin is the cover)
    (r"SUPLEX|BRAINBUSTER|SUPERPLEX", vertical_suplex),
    (r"POWERBOMB|JACKKNIFE|LAST RIDE|SIT-OUT", powerbomb),
    (r"PILEDRIVER|TOMBSTONE", piledriver),
    (r"DDT|IMPLANT", ddt),
    (r"STUNNER|DIAMOND CUTTER|CUTTER|JAWBREAKER", stunner),
    (r"BULLDOG|FACEBUSTER|FACE CRUSHER", bulldog),
    (r"ATTITUDE ADJUSTMENT|\bAA\b|\bFU\b|F5|FIREMAN", fireman_slam),
    (r"ROCK BOTTOM|SIDE SLAM|URANAGE|SAMOAN", side_slam),
    (r"PRESS SLAM|GORILLA|MILITARY PRESS", press_slam),
    (r"CHOKESLAM|CHOKE SLAM", chokeslam),
    (r"FALLAWAY|FALL-AWAY", fallaway),
    (r"SPINEBUSTER|SPINE BUSTER", spinebuster),
    (r"NECKBREAKER|NECK BREAKER", neckbreaker),
    (r"BACKBREAKER|BACK BREAKER", backbreaker),
    (r"ATOMIC DROP|MANHATTAN", atomic_drop),
    (r"SNAPMARE", snapmare),
    (r"HEADLOCK TAKEDOWN|SIDE HEADLOCK", headlock_takedown),
    (r"ARM DRAG|ARMDRAG", lambda: hip_toss(1.4)),
    (r"HIP TOSS|MONKEY FLIP|HIPTOSS", hip_toss),
    (r"BODY ?SLAM|SCOOP|POWERSLAM|SLAM", body_slam),
)
_COMPILED = [(re.compile(pat), fn) for pat, fn in TEMPLATES]
_CACHE: dict = {}


def keys_for(move_name: str):
    name = (move_name or "").upper()
    if name in _CACHE:
        return _CACHE[name]
    keys = None
    for rx, fn in _COMPILED:
        if rx.search(name):
            keys = fn()
            break
    _CACHE[name] = keys
    return keys


def _place(j: dict, pelvis_pos: tuple, origin_xf: tuple, yaw_deg: float = 0.0):
    """Figure joints (pelvis-centred) placed with their pelvis at `pelvis_pos` in the frame
    `origin_xf` = (x, y, z, facing) -> (actor x, y, z, facing, joints in actor space)."""
    ox, oy, oz, of = origin_xf
    a = of - math.pi / 2.0
    c, s = math.cos(a), math.sin(a)
    px, py, pz = pelvis_pos
    wx, wy = ox + px * c - py * s, oy + px * s + py * c
    facing = of + math.radians(yaw_deg)
    # actor origin on the mat under the pelvis; joints relative to that origin
    jj = {n: (p[0], p[1], p[2] + pz) for n, p in j.items()}
    return wx, wy, oz, facing, jj


def actors(move_name: str, progress: float, atk_xf: tuple, vic_sim_xf: tuple, alook, vlook, sweat=(0.2, 0.2),
           live_atk: dict | None = None, live_vic: dict | None = None, t: float = 0.0):
    """Both Actors for a choreographed move, or None when the move has no choreography.
    atk_xf / vic_sim_xf: (x, y, z, facing) of the attacker / victim from the sim (z: above the mat)."""
    from render3d import move_poses as MP
    from render3d.renderer import Actor
    from render3d import ring_spec as RS
    keys = keys_for(move_name)
    if not keys:
        return None
    p = max(0.0, progress)
    aj, apos, vj, vpos, yaw, grip = evaluate(keys, p)
    # RC3 weight transfer: a lifted opponent close to the body pulls the attacker into his legs
    # and back over his heels to counterbalance.
    a_seg, b_seg, _ = _seg(keys, p)
    standing = abs(b_seg.arot[0]) < 30.0 and abs(a_seg.arot[0]) < 30.0
    load = 0.0
    if standing:
        load = max(0.0, min(1.0, (vpos[2] - 40.0) / 26.0)) * max(0.0, min(1.0, (30.0 - math.hypot(vpos[0], vpos[1])) / 14.0))
        if load > 0.0:
            aj = P._upper_shift(aj, dy=-3.4 * load, dz=-2.2 * load)
            aj = P._move_joints(aj, ("head", "neck", "chest"), dy=-1.6 * load)
    ax, ay, az, af = atk_xf
    af = af + turn_at(keys, p)                 # a carry that turns: both bodies rotate together
    a_x, a_y, a_z, a_f, a_j = _place(aj, apos, (ax, ay, az, af), 0.0)
    v_x, v_y, v_z, v_f, v_j = _place(vj, vpos, (ax, ay, az, af), yaw)
    # The sim adopts this landing spot when the throw ends (sim_grapple.land_on_choreography), so
    # the victim stays put. Only if the sim's victim is somewhere else entirely (a reversal, a
    # release) ease onto it.
    # (a carry that turned lands where the sim never had him: the sim adopts the turned spot)
    if p > 1.0 and not keys[-1].turn and math.hypot(vic_sim_xf[0] - v_x, vic_sim_xf[1] - v_y) > 30.0:
        k = min(1.0, (p - 1.0) / 0.3)
        k = k * k * (3.0 - 2.0 * k)
        v_x = v_x + (vic_sim_xf[0] - v_x) * k
        v_y = v_y + (vic_sim_xf[1] - v_y) * k
    # Follow-through: after the impact a standing attacker eases back into his living stance and a
    # victim lying on the mat starts to sell, instead of both holding the last key frame.
    if p > 1.02:
        k = min(1.0, (p - 1.02) / 0.35)
        k = k * k * (3.0 - 2.0 * k)
        last = keys[-1]
        if live_atk is not None and not last.aground and abs(last.arot[0]) < 30.0:
            ox, oy = apos[0], apos[1]
            tgt = {n: (q[0] + ox, q[1] + oy, q[2]) for n, q in live_atk.items()}
            a_j = P.lerp_pose(a_j, tgt, k * 0.9)
        if live_vic is not None and last.vground and abs(abs(last.vrot[0]) % 360 - 270) < 1 or (
                live_vic is not None and last.vground and abs(last.vrot[0] + 90) < 1):
            # breathing / first stirrings, applied as an offset so the landed orientation stays
            b = 0.5 + 0.5 * math.sin(t * 3.2)
            v_j = {n: (q[0], q[1], q[2] + (1.2 * b * k if n in ("chest", "belly", "neck") else 0.0)) for n, q in v_j.items()}
    # RC4 bump: a flat landing bounces the hips and flops the limbs once before the body settles
    last = keys[-1]
    if last.vground and 1.0 < p < 1.30:
        u = (p - 1.0) / 0.30
        b = math.sin(math.pi * min(1.0, u / 0.55)) * (1.0 - u) if u < 0.55 else 0.0
        if b > 0.0:
            lift = {"pelvis": 3.4, "belly": 3.0, "hipL": 3.0, "hipR": 3.0, "chest": 2.0, "knL": 2.6, "knR": 2.6,
                    "anL": 2.2, "anR": 2.2, "toL": 2.0, "toR": 2.0, "haL": 2.4, "haR": 2.4, "elL": 1.6, "elR": 1.6}
            v_j = {n: (q[0], q[1], q[2] + lift.get(n, 0.8) * b) for n, q in v_j.items()}
    vact = Actor(vlook, v_j, v_x, v_y, v_z, v_f, extra={"sweat": sweat[1], "role": "vic"})
    if grip:
        vw = MP.world_joints(v_j, v_x, v_y, v_z + RS.MAT_H, v_f, vlook.scale)
        a_j = MP.apply_grip(a_j, (a_x, a_y, a_z + RS.MAT_H, a_f, alook.scale), vw, grip)
    aact = Actor(alook, a_j, a_x, a_y, a_z, a_f, extra={"sweat": sweat[0], "role": "atk"})
    return aact, vact
