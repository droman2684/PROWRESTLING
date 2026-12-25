"""WRC49: getting up the way a heavy, tired man does, built from what holds him up.

A captured clip only gave joint positions: hands hovered over the mat, an elbow swung up behind his back, he sprang
out of a deep squat. Here every hand, knee and boot that carries him has a place on the mat and stays there, and the
trunk moves over them:

  front   hands under the shoulders, chest pressed up, one knee drawn in and then the other, a boot forward,
          a hand on that knee, up
  bear    the same, but he drives up off both hands without kneeling upright (the quick one)
  back    from sitting: a hand on the mat beside him, the hips come up over it, the far leg goes back under him onto
          its knee, a hand on the other knee, up

A clip is named  <way>_<l|r>[_slow][_x] : the boot he steps up on; slow for a worn man, who rests on hands and knees
and again on one knee; x for a man who lies on his front with his left hand by his head, not his right. Poses are figure space (render3d.poses): x right, y ahead, z up, inches, the pelvis over the
origin; `travel` is where the pelvis is over the mat. Pure functions.
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

from render3d import mat_motion as MM

ARM, LEG = MM.ARM, MM.LEG
PALM_Z = 2.2                         # the wrist over a flat palm
KNEE_Z = 2.4
ON_KNEES = 0.56                      # of "front": on hands and knees
WAYS = ("front", "bear", "back")
CLIPS = tuple(f"{w}_{s}{e}" for w in WAYS for s in "lr" for e in ("", "_slow"))


def is_clip(name: str) -> bool:
    return name.removesuffix("_x") in CLIPS


def _sm5(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * u * (u * (6.0 * u - 15.0) + 10.0)


class _Curve:
    """Smooth through the keys with no overshoot (monotone cubic): the body keeps its momentum from key to key."""

    def __init__(self, keys):
        self.t = np.array([k[0] for k in keys], float)
        self.v = v = np.array([k[1:] for k in keys], float)
        h = np.diff(self.t)
        d = np.diff(v, axis=0) / h[:, None]
        m = np.zeros_like(v)
        for i in range(1, len(v) - 1):
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            same = d[i - 1] * d[i] > 0
            with np.errstate(divide="ignore", invalid="ignore"):
                m[i] = np.where(same, (w1 + w2) / (w1 / d[i - 1] + w2 / d[i]), 0.0)
        self.h, self.m = h, m

    def __call__(self, u: float) -> np.ndarray:
        u = max(self.t[0], min(self.t[-1], u))
        i = min(len(self.h) - 1, max(0, int(np.searchsorted(self.t, u, "right")) - 1))
        h = self.h[i]
        s = (u - self.t[i]) / h
        a, b = self.v[i], self.v[i + 1]
        return ((1 + 2 * s) * (1 - s) ** 2 * a + s * (1 - s) ** 2 * h * self.m[i]
                + s * s * (3 - 2 * s) * b + s * s * (s - 1) * h * self.m[i + 1])


def _rot(yaw: float, pitch: float, roll: float) -> np.ndarray:
    """Columns: his right, his front, his up. pitch: + forward, 90 on his front, -90 on his back; roll: + to his right;
    yaw: + to his left. Degrees."""
    cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    cp, sp = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
    cr, sr = math.cos(math.radians(roll)), math.sin(math.radians(roll))
    Z = np.array(((cy, -sy, 0.0), (sy, cy, 0.0), (0.0, 0.0, 1.0)))
    X = np.array(((1.0, 0.0, 0.0), (0.0, cp, sp), (0.0, -sp, cp)))
    Y = np.array(((cr, 0.0, sr), (0.0, 1.0, 0.0), (-sr, 0.0, cr)))
    return Z @ Y @ X


# trunk keys: u, pelvis x y z, pitch of the hips and of the chest, yaw and roll of both, how far the head looks up
FRONT = ((0.00, 0.0, 0.0, 4.2, 90, 90, 0, 0, 0, 0, 0),
         (0.10, 0.0, 0.0, 4.2, 90, 88, 0, 0, 0, 0, 6),
         (0.25, 0.0, 0.0, 4.8, 90, 62, 0, 0, 0, 0, 14),
         (0.40, 0.8, -0.6, 10.5, 88, 82, 0, 0, 3, 0, 10),
         (0.54, 0.0, -0.5, 18.2, 84, 88, 0, 0, 0, 0, 14),
         (0.60, 0.6, -0.2, 18.4, 74, 88, 0, 0, 3, 2, 12),
         (0.67, 0.5, -0.8, 19.8, 40, 92, 0, 0, 1, 0, 14),
         (0.76, 0.3, 0.4, 19.4, 14, 60, 0, 0, 0, 0, 14),
         (0.84, 0.0, 4.4, 22.2, 22, 54, 0, 0, 0, 0, 18),
         (0.92, -0.2, 10.2, 31.0, 32, 42, 0, 2, 0, 0, 10),
         (1.00, -0.2, 11.8, 36.2, 24, 38, 0, 6, 0, 0, 6))
BEAR = FRONT[:6] + ((0.72, 0.2, 0.8, 20.2, 32, 88, 0, 0, 0, 0, 14),
                    (0.82, 0.0, 5.8, 24.7, 34, 72, 0, 0, 0, 0, 16),
                    (0.92, -0.2, 10.6, 32.0, 38, 46, 0, 2, 0, 0, 10),
                    (1.00, -0.2, 11.8, 36.2, 24, 38, 0, 6, 0, 0, 6))
BACK = ((0.00, 0.0, 0.0, 4.2, -12, 6, 0, 0, 0, 0, 0),
        (0.12, 0.4, 0.2, 4.2, -16, 36, 0, -8, 6, 20, 0),
        (0.24, 1.8, 1.6, 5.8, -18, 56, -4, -12, 14, 32, 8),
        (0.33, 1.8, 5.2, 15.4, -14, 76, -4, -10, 14, 28, 14),
        (0.41, 1.6, 5.2, 18.4, -8, 67, -2, -6, 9, 16, 14),
        (0.50, 1.0, 5.2, 18.8, 1, 50, 0, 0, 4, 4, 14),
        (0.60, 0.2, 0.8, 18.8, 6, 36, 0, 0, 0, 0, 10),
        (0.72, -0.4, 5.0, 20.7, 18, 50, 0, 0, 0, 0, 18),
        (0.86, -1.4, 11.6, 30.0, 34, 44, 0, 2, 0, 0, 12),
        (1.00, -1.7, 13.8, 36.2, 24, 38, 0, 6, 0, 0, 6))
CURVES = {"front": _Curve(FRONT), "bear": _Curve(BEAR), "back": _Curve(BACK)}

# limb tracks: (reached at, left at, where, lift on the way there, how far out on the way there). where:
#   ("start",)                         as he lay or sat
#   ("mat", x, y, z, fingers / toes, elbow / knee way)
#   ("knee", side) ("thigh", side)     a hand resting on his own leg
#   ("hang",)                          by his side, as he stands
#   ("stand",)                         where that boot is when he stands


def _front(bear: bool) -> dict:
    """Stepping up on the left boot."""
    t = {"haR": [(0.0, 0.02, ("start",), 0, 0), (0.17, 0.60, ("mat", 12.5, 21.5, PALM_Z, (0.12, 1.0), (0.85, -0.55, 0.15)), 3.5, 2.0),
                 (0.95, 1.0, ("hang",), 0, 1.0)],
         "haL": [(0.0, 0.0, ("start",), 0, 0), (0.24, 0.58, ("mat", -12.5, 21.5, PALM_Z, (-0.12, 1.0), (-0.85, -0.55, 0.15)), 0.6, 2.0),
                 (0.80, 0.85, ("knee", "L"), 0, -1.0), (0.98, 1.0, ("hang",), 0, -1.0)],
         "anR": [(0.0, 0.24, ("start",), 0, 0), (0.42, 0.58, ("mat", 5.8, -16.0, 2.8, (0.05, -1.0, -0.25), (0.2, 1.0, -0.1)), 2.5, 4.0),
                 (0.66, 0.82, ("mat", 5.8, -14.0, 5.2, (0.05, 0.55, -1.0), (0.2, 1.0, -0.1)), 0.0, 0.0),
                 (0.975, 1.0, ("stand",), 3.0, 1.5)],
         "anL": [(0.0, 0.36, ("start",), 0, 0), (0.53, 0.57, ("mat", -5.8, -16.0, 2.8, (-0.05, -1.0, -0.25), (-0.2, 1.0, -0.1)), 3.0, -4.0),
                 (0.785, 1.0, ("mat", -6.0, 15.0, 3.0, (-0.1, 1.0, -0.27), (-0.25, 1.0, 0.7)), 5.5, -2.0)]}
    if bear:
        t["haL"] = [*t["haL"][:1], (0.24, 0.60, t["haL"][1][2], 0.6, 2.0), (0.96, 1.0, ("hang",), 0, -1.0)]
        t["haR"] = [*t["haR"][:1], (0.17, 0.62, t["haR"][1][2], 3.5, 2.0), (0.94, 1.0, ("hang",), 0, 1.0)]
        t["anR"][2] = (0.66, 0.80, t["anR"][2][2], 0.0, 0.0)
    return t


def _back() -> dict:
    """The left boot is on the mat already; the right hand carries him while the right leg goes back under him."""
    return {"haR": [(0.0, 0.02, ("mat", 19.0, -4.0, PALM_Z, (0.75, 0.65), (1.0, -0.5, 0.1)), 0, 0), (0.12, 0.275, ("mat", 19.0, -4.0, PALM_Z, (0.75, 0.65), (0.8, -0.6, 0.1)), 3.5, 2.0),
                    (0.54, 0.72, ("thigh", "R"), 0, 1.0), (0.90, 1.0, ("hang",), 0, 1.0)],
            "haL": [(0.0, 0.80, ("knee", "L"), 0, 0), (0.96, 1.0, ("hang",), 0, -1.0)],
            "anR": [(0.0, 0.05, ("start",), 0, 0), (0.24, 0.30, ("mat", 6.0, 19.0, 3.0, (0.15, 1.0, -0.2), (0.35, 1.0, 0.7)), 2.0, 1.0),
                    (0.57, 0.61, ("mat", 6.4, -13.6, 2.8, (0.05, -1.0, -0.25), (0.2, 1.0, -0.1)), 6.0, 1.0),
                    (0.67, 0.76, ("mat", 6.4, -11.8, 5.2, (0.05, 0.55, -1.0), (0.2, 1.0, -0.1)), 0.0, 0.0),
                    (0.94, 1.0, ("stand",), 3.0, 1.5)],
            "anL": [(0.0, 0.54, ("mat", -7.5, 22.0, 3.0, (-0.1, 1.0, -0.33), (-0.25, 1.0, 0.7)), 0, 0),      # (his shin leans back: toes down)
                    (0.80, 1.0, ("mat", -7.5, 22.0, 3.0, (-0.1, 1.0, -0.27), (-0.25, 1.0, 0.7)), 0, 0)]}


TRACKS = {"front": _front(False), "bear": _front(True), "back": _back()}
# a worn man's clock: he rests on hands and knees, and again on one knee
SLOW = {"front": _Curve(((0.0, 0.0), (0.26, 0.25), (0.46, 0.52), (0.55, 0.585), (0.68, 0.73), (0.77, 0.77), (1.0, 1.0))),
        "bear": _Curve(((0.0, 0.0), (0.26, 0.25), (0.46, 0.52), (0.58, 0.585), (0.72, 0.73), (1.0, 1.0))),
        "back": _Curve(((0.0, 0.0), (0.18, 0.12), (0.46, 0.46), (0.54, 0.53), (0.68, 0.64), (1.0, 1.0)))}
ELBOW = {"R": np.array((1.0, -0.22, -0.3)), "L": np.array((-1.0, -0.22, -0.3))}    # in the chest's frame
START_POSE = 0.16                    # the share in which how he lay fades out of the trunk
LEAN_FROM = 0.62                     # from here on his hips head for where he will stand
RIBS = (-2.0, 0.5)                   # in: a hand coming up along his ribs: how far out from the straight way, and up
LIFT_ELBOW = 0.0                     # in: ... how far that elbow comes up on the way
FAR = 0.30                           # ... and when that hand is down
END_POSE = 0.16                      # ... and how he stands comes in


def _mirror(j: dict) -> dict:
    sw = {"L": "R", "R": "L"}
    return {(n[:-1] + sw[n[-1]] if n[-1] in sw else n): np.array((-p[0], p[1], p[2])) for n, p in j.items()}


def _parts(name: str) -> tuple[str, bool, bool]:
    b = name.split("_")
    return b[0], b[1] == "r", "slow" in b


def _trunk(v) -> tuple[dict, np.ndarray]:
    o = np.array(v[:3])
    Rp, Rc = _rot(v[5], v[3], v[7]), _rot(v[6], v[4], v[8])
    Rm = _rot(0.5 * (v[5] + v[6]), 0.5 * (v[3] + v[4]), 0.5 * (v[7] + v[8]))
    j = {"pelvis": o}
    j["belly"] = o + Rp[:, 2] * 7.5
    j["chest"] = j["belly"] + Rm[:, 2] * 7.7
    j["neck"] = j["chest"] + Rc[:, 2] * 7.2
    up = math.radians(v[9])
    j["head"] = j["neck"] + (Rc[:, 2] * math.cos(up) - Rc[:, 1] * math.sin(up)) * 6.9
    for s, x in (("L", -1.0), ("R", 1.0)):
        j["sh" + s] = j["neck"] - Rc[:, 2] * 1.8 + Rc[:, 0] * 10.0 * x
        j["hip" + s] = o + Rp[:, 0] * 4.6 * x - Rp[:, 2] * 0.6
    return j, Rc


def _at(track, u: float):
    """(from, to, how far 0..1, lift, out) on a limb's track."""
    for a, b in zip(track, track[1:]):
        if u < b[0]:
            return (a[2], a[2], 0.0, 0.0, 0.0) if u <= a[1] else (a[2], b[2], (u - a[1]) / (b[0] - a[1]), b[3], b[4])
    return track[-1][2], track[-1][2], 0.0, 0.0, 0.0


def _solve(name: str, u: float, start: dict, stand: dict) -> tuple[dict, dict, np.ndarray]:
    """(joints over the mat, what carries him, pelvis over the mat), stepping up on the left boot."""
    way, _, slow = _parts(name)
    s = float(SLOW[way](u)[0]) if slow else u
    tr, palms = TRACKS[way], {}
    v = CURVES[way](s)
    up_on = tr["anL"][-1][2]                                  # the boot he steps up on is where it will stand
    end = np.array((up_on[1] - stand["anL"][0], up_on[2] - stand["anL"][1]))
    v[:2] += (end - CURVES[way].v[-1][:2]) * _sm5((s - LEAN_FROM) / (1.0 - LEAN_FROM))
    j, Rc = _trunk(v)
    k0 = 1.0 - _sm5(s / START_POSE)
    if k0 > 0.0:                                              # how he lay: his trunk starts exactly there
        first, _ = _trunk(CURVES[way](0.0))
        for n in j:
            j[n] = j[n] + (start[n] - first[n]) * k0

    def leg(spec, sd):
        if spec[0] == "start":
            a, h, kn = start["an" + sd], start["hip" + sd], start["kn" + sd]
            return a, kn - 0.5 * (a + h), start["to" + sd] - a
        if spec[0] == "stand":
            p = np.array((end[0], end[1], 0.0))
            a, h, kn = stand["an" + sd], stand["hip" + sd], stand["kn" + sd]
            return p + a, kn - 0.5 * (a + h), stand["to" + sd] - a
        return np.array(spec[1:4], float), np.array(spec[5], float), np.array(spec[4], float)

    legs, rests = {}, {}

    def way_to(r):                                            # the ways knees and elbows point count alike
        return (r[0], r[1] / max(1e-6, float(np.linalg.norm(r[1]))), *r[2:])

    def turns(a, b):                                          # a hand put down again where it is only turns there
        return a is not b and len(a) == len(b) == 6 and len(a[4]) == 2 and math.hypot(a[1] - b[1], a[2] - b[2]) < 3.0

    def ease(track, solve, arm_of=""):
        a, b, k, lift, out = _at(track, s)
        if arm_of and a[0] == "start" and b[0] == "mat":        # in from beside his head; or from down his side
            x = -1.0 if arm_of == "L" else 1.0                  # forward along his ribs, the elbow coming up beside him
            down = start["ha" + arm_of][1] < start["sh" + arm_of][1] - 5.0
            lift, out = (RIBS[1], RIBS[0] * x) if down else (3.5, 2.0 * x)
        e = _sm5(k)
        if turns(a, b):
            lift = out = 0.0
        A, B = way_to(solve(a)), way_to(solve(b)) if k > 0.0 else None
        if B is None:
            return A, (a, b, 0.0)
        r = [x * (1.0 - e) + y * e for x, y in zip(A, B)]
        arc = 4.0 * e * (1.0 - e)
        r[0] = r[0] + np.array((out * arc, 0.0, lift * arc))
        if len(r) > 2 and a[1:4] != b[1:4]:              # a boot turns over its toes, it doesn't flip round
            r[2] = r[2] - np.array((0.0, 0.0, 0.9 * arc))
        return r, (a, b, e)
    for sd in "LR":
        (tip, pole, toe), (a, b, e) = ease(tr["an" + sd], lambda sp: leg(sp, sd))
        moving = 4.0 * e * (1.0 - e)
        own = (1.0 - e) * (a[0] in ("start", "stand")) + e * (b[0] in ("start", "stand"))
        # (is it on the mat, is its place the one given here or the one his own legs give)
        legs[sd] = (1.0 - (moving if a[1:4] != b[1:4] else 0.0), 1.0 - own)
        j["kn" + sd], j["an" + sd] = MM._bend(j["hip" + sd], tip, *LEG, pole)
        j["to" + sd] = j["an" + sd] + toe * (4.6 / max(1e-6, float(np.linalg.norm(toe))))
        if j["kn" + sd][2] < KNEE_Z:                           # a knee rests on the mat, not in it
            j["kn" + sd] = np.array((*j["kn" + sd][:2], KNEE_Z))
    for sd, x in (("L", -1.0), ("R", 1.0)):
        sh = j["sh" + sd]

        def arm(spec):
            own = Rc @ ELBOW[sd]
            if spec[0] == "start":
                return start["ha" + sd], start["el" + sd] - 0.5 * (start["ha" + sd] + start["sh" + sd])
            if spec[0] == "mat":
                return np.array(spec[1:4], float), np.array(spec[5], float)
            if spec[0] == "knee":
                th = j["kn" + spec[1]] - j["hip" + spec[1]]
                return j["kn" + spec[1]] - 0.12 * th + np.array((0.0, 0.0, 4.4)), own
            if spec[0] == "thigh":
                return j["hip" + spec[1]] * 0.35 + j["kn" + spec[1]] * 0.65 + np.array((1.5 * x, 3.2, 2.6)), own
            return sh + np.array((2.6 * x, 3.0, -19.5)), own
        track = tr["ha" + sd]
        if track[0][2][0] == "start":                          # the hand by his head is down first, then the other
            far = start["ha" + sd][1] < start["sh" + sd][1] - 5.0
            track = [track[0], (FAR if far else 0.17, *track[1][1:]), *track[2:]]
        (tip, pole), (a, b, e) = ease(track, arm, sd)
        if a[0] == "start" and b[0] == "mat":                  # his elbow goes straight from where it lay to where it props
            pole = start["el" + sd] * (1.0 - e) + MM._bend(sh, arm(b)[0], *ARM, arm(b)[1])[0] * e - 0.5 * (sh + tip)
            pole[2] += 4.0 * e * (1.0 - e) * (LIFT_ELBOW if far else 0.0)
        j["el" + sd], j["ha" + sd] = MM._bend(sh, tip, *ARM, pole)
        for sp, share in ((a, 1.0 - e if b is not a else 1.0), (b, e)):
            if sp[0] in ("knee", "thigh") and share > 0.0:
                rests[sd] = (max(rests.get(sd, (0.0,))[0], _sm5((share - 0.4) / 0.6)), sp[1], sp[0])
        w = (1.0 - _sm5(e / 0.35) if a[0] == "mat" and b is not a else 1.0 if a[0] == "mat" else 0.0)
        if b is not a and b[0] == "mat":
            w = _sm5((e - 0.5) / 0.5)
        if w > 0.0:
            m = b if b[0] == "mat" else a
            palms[sd] = (w, np.array(m[1:4], float), np.array((*m[4], 0.0)))
        if turns(a, b):
            p, q = (np.array((*x[1:4], *x[4], 0.0), float) for x in (a, b))
            m = p * (1.0 - e) + q * e
            palms[sd] = (1.0, m[:3], m[3:])
    k1 = _sm5((s - 1.0 + END_POSE) / END_POSE)
    if k1 > 0.0:
        o = j["pelvis"]
        flat = np.array((o[0], o[1], 0.0))
        j = {n: p * (1.0 - k1) + (np.asarray(stand[n]) + flat) * k1 for n, p in j.items()}
        for sd in "LR":                                        # his boots are down: they don't slide into place
            for n, m, (l1, l2) in (("hip", "an", LEG), ("sh", "ha", ARM)):
                q = {"hip": "kn", "sh": "el"}[n]
                mid = 0.5 * (j[n + sd] + j[m + sd])
                j[q + sd], j[m + sd] = MM._bend(j[n + sd], j[m + sd], l1, l2, j[q + sd] - mid)
    return j, {"palms": palms, "legs": legs, "rests": rests}, j["pelvis"]


@lru_cache(maxsize=8)
def _ends(right: bool, prone: bool, other: bool = False) -> tuple[dict, dict]:
    """How he starts and how he stands, as if he stepped up on his left boot."""
    from render3d import poses as P
    start = MM.lie(0.0, 0.5, 0, True) if prone else MM.seated()
    start = {n: np.asarray(p, float) for n, p in start.items()}
    stand = {n: np.asarray(p, float) for n, p in P.getup(1.0).items()}
    # (he sits the other way round when it is his right knee that is up; how he lies on his front stays)
    return _mirror(start) if prone and right != other else start, _mirror(stand) if right else stand


LAY = ("elL", "haL", "elR", "haR")


@lru_cache(maxsize=16)
def pose(name: str, u: float, lay: tuple | None = None) -> tuple[dict, dict, tuple[float, float]]:
    """(figure-space joints, what carries him, (right, ahead) so far). lay: where his arms are as he lies (LAY), if not
    as they usually are. What carries him:
      palms  {side: (weight 0..1, wrist, fingers)}      flat on the mat
      rests  {side: (weight, whose leg, knee / thigh)}  on his own leg
      legs   {side: (on the mat 0..1, 1: its place is given, 0: where his own legs put it)}"""
    way, right, _ = _parts(name)
    start, stand = _ends(right, way != "back", name.endswith("_x"))
    if lay is not None:                                       # a man who has just rolled over has both hands by his head
        arms = {n: np.array(p, float) for n, p in zip(LAY, lay)}
        start = {**start, **(_mirror(arms) if right else arms)}
    j, on, o = _solve(name, max(0.0, min(1.0, u)), start, stand)
    at = np.array((o[0], o[1], 0.0))
    j = {n: p - at for n, p in j.items()}
    on["palms"] = {s: (w, p - at, f) for s, (w, p, f) in on["palms"].items()}
    way = (float(o[0]), float(o[1]))
    if right:
        flip = np.array((-1.0, 1.0, 1.0))
        j = _mirror(j)
        sw = {"L": "R", "R": "L"}
        on = {"palms": {sw[s]: (w, p * flip, f * flip) for s, (w, p, f) in on["palms"].items()},
              "rests": {sw[s]: (w, sw[k], at_) for s, (w, k, at_) in on["rests"].items()},
              "legs": {sw[s]: v for s, v in on["legs"].items()}}
        way = (-way[0], way[1])
    return {n: (float(p[0]), float(p[1]), float(p[2])) for n, p in j.items()}, on, way
