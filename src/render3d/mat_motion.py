"""WRC47: a man on the mat - lying, rolling over, sitting up - and how far his hands and boots carry him.

  lie        flat on his back or his front, every limb resting on the mat; now and then a knee comes up, a hand
             goes to the head, he rocks to one side
  roll       a real roll, back to front or front to back: arms and knees come in, the shoulders lead, the hips
             follow. He ends with his head where it was, so his facing turns half round (the sim does that)
  sit_up     flat -> up on an elbow -> seated, a hand on the mat behind him
  travel     a captured get-up keeps the hips over one spot, and the hands and boots skated 26-86 in on the mat;
             this is the way the hips go while the hands, knees and boots on the mat stay put. The sim moves him by it

Poses are figure space (render3d.poses): x right, y ahead, z up, inches. On his back his head lies toward -y, on
his front toward +y. Pure functions: no memory, no randomness, so the sim may ask for travel too.
"""
from __future__ import annotations

import math

import numpy as np

ROLL_S = 0.62                       # a roll to get out of the way
ROLL_OVER_S = 0.85                  # turning over to push himself up
ROLL_IN = 25.0                      # a half turn of a body about 16 in thick
SETTLE_S = 0.7                      # after a roll, until he lies as he otherwise would
SIT_SHARE = 0.28                    # the share of a get-up from flat that he spends sitting up

TRUNK = ("pelvis", "belly", "chest", "neck", "head")
SHOULDERS = ("chest", "neck", "head", "shL", "shR", "elL", "elR", "haL", "haR")
HIPS = ("pelvis", "hipL", "hipR", "knL", "knR", "anL", "anR", "toL", "toR")
RADIUS = {"pelvis": 4.0, "belly": 4.0, "chest": 4.6, "neck": 3.0, "head": 4.3, "shL": 3.2, "shR": 3.2, "hipL": 3.6,
          "hipR": 3.6, "elL": 1.9, "elR": 1.9, "haL": 1.5, "haR": 1.5, "knL": 2.4, "knR": 2.4, "anL": 2.6, "anR": 2.6,
          "toL": 1.2, "toR": 1.2}
ARM, LEG = (12.8, 11.2), (16.2, 15.8)


def _sm(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


def _window(c: float, a: float, b: float, ease: float = 0.35) -> float:
    return _sm((c - a) / ease) * _sm((b - c) / ease)


def _bend(root, tip, l1: float, l2: float, pole):
    """The elbow or knee between root and tip, toward pole; and the tip, no further than the limb reaches."""
    root, tip = np.asarray(root, float), np.asarray(tip, float)
    d = tip - root
    n = max(1e-6, float(np.linalg.norm(d)))
    r = min(n, 0.995 * (l1 + l2))
    e = d / n
    a = (l1 * l1 - l2 * l2 + r * r) / (2.0 * r)
    h = math.sqrt(max(0.0, l1 * l1 - a * a))
    q = np.asarray(pole, float) - e * float(np.dot(pole, e))
    q = q / max(1e-6, float(np.linalg.norm(q)))
    return root + e * a + q * h, root + e * r


# A shape is the trunk's joints and, for every limb, where its end is and which way its elbow or knee points (and, for
# a leg, the toes). Shapes are blended and the limbs solved after, so no arm or leg shrinks or folds through itself.
def _shape(j: dict, arms: dict, legs: dict) -> dict:
    out = {n: np.asarray(p, float) for n, p in j.items()}
    for s, (tip, pole) in arms.items():
        out["ha" + s], out["polA" + s] = np.asarray(tip, float), np.asarray(pole, float)
    for s, (tip, pole, toe) in legs.items():
        out["an" + s], out["polL" + s], out["toe" + s] = (np.asarray(v, float) for v in (tip, pole, toe))
    return out


def _mix(a, b, k: float) -> np.ndarray:
    return np.asarray(a, float) * (1.0 - k) + np.asarray(b, float) * k


def blend(a: dict, b: dict, k: float) -> dict:
    return {n: a[n] * (1.0 - k) + b[n] * k for n in a} if 0.0 < k < 1.0 else dict(b if k >= 1.0 else a)


def solve(h: dict) -> dict:
    j = {n: h[n] for n in (*TRUNK, "shL", "shR", "hipL", "hipR")}
    for s in "LR":
        j["el" + s], j["ha" + s] = _bend(h["sh" + s], h["ha" + s], *ARM, h["polA" + s])
        j["kn" + s], j["an" + s] = _bend(h["hip" + s], h["an" + s], *LEG, h["polL" + s])
        t = h["toe" + s]
        j["to" + s] = j["an" + s] + t * (4.6 / max(1e-6, float(np.linalg.norm(t))))
    return j


def _trunk(up: float) -> dict:
    """Pelvis, spine, shoulders and hip joints of a man on his back (up = 1) or his front (-1)."""
    y = -1.0 if up > 0 else 1.0                                   # the way to his head
    j = {"pelvis": (0.0, 0.0, 4.2), "belly": (0.0, 7.5 * y, 4.4), "chest": (0.0, 15.2 * y, 5.0),
         "neck": (0.0, 22.4 * y, 4.6), "head": (0.0, 29.3 * y, 4.6 if up > 0 else 5.2)}
    for s, x in (("L", -1.0), ("R", 1.0)):
        j["sh" + s] = (10.0 * x, 20.6 * y, 4.0)
        j["hip" + s] = (4.6 * x, -1.5 * y, 4.0)
    return {n: np.array(p, float) for n, p in j.items()}


def _leg_back(x: float, knee: float = 0.0) -> tuple:
    """A leg of a man on his back: flat, or the boot drawn in and the knee up."""
    return (_mix((8.3 * x, 30.3, 3.0), (7.5 * x, 17.0, 3.0), knee), _mix((0.4 * x, 0.0, 1.0), (0.12 * x, -0.2, 1.0), knee),
            _mix((0.5 * x, 0.35, 0.85), (0.15 * x, 1.0, -0.2), knee))


def _leg_front(x: float, knee: float = 0.0) -> tuple:
    return (_mix((7.5 * x, -30.3, 3.0), (15.0 * x, -23.0, 3.0), knee), _mix((0.25 * x, 0.0, -1.0), (x, 0.3, 0.05), _sm(3.0 * knee)),
            (0.35 * x, -1.0, -0.25))


def _lying(t: float, wear: float, seed: int, prone: bool) -> tuple[dict, float]:
    """(his shape, how far he rocks to a side -1..1)"""
    c = (t * (0.30 + 0.25 * (1.0 - wear)) + (seed % 17) * 0.53) % 3.0
    knee, hand, rock = _window(c, 0.1, 1.3), _window(c, 1.0, 2.2), _window(c, 2.0, 2.95)
    a, b = ("L", "R") if seed % 2 else ("R", "L")                 # a: the busier side
    xa, xb = (-1.0, 1.0) if a == "L" else (1.0, -1.0)
    j = _trunk(-1.0 if prone else 1.0)
    if prone:                                                     # one hand by his head, the other arm down his side
        j["head"][0] += 1.4 * xa
        arms = {a: (_mix((15.0 * xa, 31.0, 1.5), (5.5 * xa, 33.0, 7.5), hand), (xa, -0.3, 0.25)),
                b: ((15.5 * xb, 1.0 + 7.0 * rock, 1.5), (xb, 0.2, 0.15))}
        legs = {a: _leg_front(xa, knee), b: _leg_front(xb)}
    else:                                                         # a hand to his face, the other on his ribs
        arms = {a: (_mix((17.5 * xa, -3.0, 1.5), (3.0 * xa, -30.5, 10.6), hand) + np.array((3.0 * xa, 0.0, 6.0)) * 4.0 * hand * (1.0 - hand),
                    (xa, 0.1, -0.12)),
                b: (_mix((17.0 * xb, -8.0, 1.5), (3.0 * xb, -7.0, 9.8), 0.45 + 0.55 * rock), (xb, 0.0, -0.1))}
        legs = {a: _leg_back(xa, knee), b: _leg_back(xb)}
    return _shape(j, arms, legs), rock * xa * (-1.0 if prone else 1.0)


def _breathing(j: dict, t: float, wear: float) -> dict:
    b = 0.5 + 0.5 * math.sin(t * (1.6 + 1.6 * wear) * math.pi)
    for n, share in (("chest", 1.0), ("belly", 0.7), ("neck", 0.5), ("shL", 0.5), ("shR", 0.5)):
        j[n] = j[n] + np.array((0.0, 0.0, (0.4 + 0.9 * wear) * b * share))
    return j


def lie(t: float, wear: float, seed: int = 0, prone: bool = False, rolled: tuple | None = None) -> dict:
    """rolled: (seconds since he rolled over, side, the arm he rolled over was past his head): the arms ease out of
    where the roll left them."""
    h, rock = _lying(t, wear, seed, prone)
    if rolled is not None and rolled[0] < SETTLE_S:
        h, rock = _settle(prone, rolled, h), rock * _sm(rolled[0] / SETTLE_S)
    j = rest(_turned(solve(h), math.radians(15.0) * rock, math.radians(8.0) * rock), _ways(h))
    return _breathing(j, t, wear)


def _turned(j: dict, shoulders: float, hips: float) -> dict:
    """The body turned about its long axis, the shoulders by one angle and the hips by another (+: toward +x)."""
    o = j["pelvis"]
    out = {}
    for n, p in j.items():
        a = shoulders if n in SHOULDERS else hips if n in HIPS else 0.5 * (shoulders + hips)
        c, s = math.cos(a), math.sin(a)
        x, z = p[0] - o[0], p[2] - o[2]
        out[n] = np.array((o[0] + x * c + z * s, p[1], o[2] - x * s + z * c))
    return out


def rest(j: dict, arm_way: dict | None = None) -> dict:
    """The trunk lies on the mat, and no elbow, hand, knee or boot is under it: a limb that would be bends along it.
    arm_way: {side: +1 past his head, -1 down his side}, the way an arm under him gives."""
    low = min(float(j[n][2]) - RADIUS[n] for n in (*TRUNK, "shL", "shR", "hipL", "hipR"))
    out = {n: np.array((p[0], p[1], p[2] - low)) for n, p in j.items()}
    up = 1.0 if j["head"][1] > j["pelvis"][1] else -1.0           # the way to his head
    for s in "LR":
        w = up * (arm_way or {}).get(s, 1.0)
        for root, mid, tip, (l1, l2), way in (("sh", "el", "ha", ARM, w), ("hip", "kn", "an", LEG, -up)):
            for a, b, ln in ((root + s, mid + s, l1), (mid + s, tip + s, l2)):
                _lay(out, j, a, b, ln, way)
        _lay(out, j, "an" + s, "to" + s, 4.6, -up)
    return out


def _lay(out: dict, was: dict, a: str, b: str, ln: float, way: float) -> None:
    """The bone a-b as it was, or, where it would go into the mat, along it. A bone that points straight down gives
    way along his body, so it never flips from one side of him to the other."""
    d = np.asarray(was[b], float) - np.asarray(was[a], float)
    d = d * (ln / max(1e-6, float(np.linalg.norm(d))))
    floor = RADIUS[b] - float(out[a][2])
    if d[2] < floor:
        z = min(floor, 0.98 * ln)
        flat = np.array((d[0], d[1] + way * 1.2 * (z - d[2])))
        n = max(1e-6, float(np.linalg.norm(flat)))
        flat = flat * (math.sqrt(max(0.0, ln * ln - z * z)) / n)
        d = np.array((flat[0], flat[1], z))
    out[b] = out[a] + d


def _ways(h: dict) -> dict:
    """{side: how much his hand is past his shoulder toward his head (+1) or down his side (-1)}"""
    up = 1.0 if h["head"][1] > h["pelvis"][1] else -1.0
    return {s: max(-1.0, min(1.0, up * float(h["ha" + s][1] - h["sh" + s][1]) / 8.0)) for s in "LR"}


def _settle(prone: bool, rolled: tuple, h: dict) -> dict:
    """From where a roll left him to how he lies: an arm that goes from past his head to his side (or back) swings
    out along the mat, straight."""
    a, k = _landed(prone, rolled[1], rolled[2]), _sm(rolled[0] / SETTLE_S)
    out = blend(a, h, k)
    for s, x in (("L", -1.0), ("R", 1.0)):
        y = h["sh" + s][1]
        p, q = a["ha" + s][1] - y, h["ha" + s][1] - y
        if p * q < 0.0:
            out["ha" + s] = out["ha" + s] + np.array((19.0 * x * 4.0 * k * (1.0 - k) * min(1.0, abs(p) / 6.0, abs(q) / 6.0), 0.0, 0.0))
    return out


def _to_back(h: dict) -> dict:
    """The same shape written as if he lay on his back (its own inverse)."""
    z = 2.0 * float(h["pelvis"][2])
    return {n: np.array((p[0], -p[1], (0.0 if n[:3] in ("pol", "toe") else z) - p[2])) for n, p in h.items()}


def _tucked(side: float, over: bool) -> dict:
    """Half way over, written on his back: the arm he rolls over lies past his head or down his side, the other hand
    comes across, the knees are drawn up. side: the way he goes (+1: +x)."""
    j = _trunk(1.0)
    lo, up = ("R", "L") if side > 0 else ("L", "R")
    xl, xu = side, -side
    j["head"] = j["head"] + np.array((0.0, 1.2, 3.2))             # the chin comes in
    return _shape(j, {lo: ((8.0 * xl, -42.0, 9.0), (0.3 * xl, 0.0, 1.0)) if over else ((7.0 * xl, 1.5, 9.0), (0.5 * xl, 0.0, 1.0)),
                      up: ((2.0 * xl, -13.0, 16.0), (xu, 0.2, 0.7))},
                  {lo: ((5.0 * xl, 25.0, 5.0), (0.2 * xl, -0.1, 1.0), (0.1 * xl, 0.7, 0.7)),
                   up: ((1.0 * xu, 17.0, 9.5), (0.1 * xu, -0.3, 1.0), (0.0, 0.8, 0.6))})


def _landed(prone: bool, side: float, over: bool) -> dict:
    """Just over, on his front or his back. side: the way he went, in the frame he started in (+1: +x)."""
    # (his front seen from above turns his right to the other side, and his frame turns with him: the arm he went
    #  over keeps its name)
    lo = "R" if (side > 0) == prone else "L"
    up = "L" if lo == "R" else "R"
    xl, xu = (1.0, -1.0) if lo == "R" else (-1.0, 1.0)
    j = _trunk(-1.0 if prone else 1.0)
    if prone:
        arms = {lo: ((13.0 * xl, 39.0, 1.5), (xl, -0.2, 0.2)) if over else ((14.0 * xl, 0.0, 1.5), (xl, 0.2, 0.2)),
                up: ((14.0 * xu, 24.0, 1.5), (xu, -0.4, 0.8))}
        return _shape(j, arms, {lo: _leg_front(xl), up: _leg_front(xu, 0.55)})
    arms = {lo: ((13.0 * xl, -39.0, 1.5), (xl, 0.2, 0.0)) if over else ((14.5 * xl, 0.0, 1.5), (xl, 0.0, 0.1)),
            up: ((14.0 * xu, -9.0, 4.5), (xu, 0.0, 0.1))}
    return _shape(j, arms, {lo: _leg_back(xl), up: _leg_back(xu, 0.6)})


def lower_arm(side: float, from_prone: bool) -> str:
    """The arm he rolls over."""
    return "R" if side > 0 else "L"


def goes_over(t: float, wear: float, seed: int, prone: bool, side: float) -> bool:
    """Does the arm he is about to roll over go past his head (it is up there already), or stay down his side?"""
    h, _ = _lying(t, wear, seed, prone)
    s = lower_arm(side, prone)
    up = 1.0 if prone else -1.0
    return (float(h["ha" + s][1]) - float(h["sh" + s][1])) * up > 0.0


def roll(t0: float, wear: float, seed: int, u: float, side: float, from_prone: bool, rolled: tuple | None = None) -> dict:
    """u 0..1 through a half roll toward his own right (side +1, figure +x) or left, from how he lay at clock t0.
    The result stays in the frame he started in: at u = 1 he lies as _landed, turned half round about the vertical."""
    u = max(0.0, min(1.0, u))
    over = goes_over(t0, wear, seed, from_prone, side)
    start, rock = _lying(t0, wear, seed, from_prone)
    if rolled is not None and rolled[0] < SETTLE_S:
        start, rock = _settle(from_prone, rolled, start), rock * _sm(rolled[0] / SETTLE_S)
    end = _landed(not from_prone, side, over)
    a = _to_back(start) if from_prone else start
    b = end if from_prone else _to_back(end)
    # written on his back, toward figure +x is still toward +x for a man who starts on his back; one who starts on his
    # front is turned half round about the vertical at the end, so there it is the other way
    go = -side if from_prone else side
    tuck = _tucked(1.0 if lower_arm(side, from_prone) == "R" else -1.0, over)
    j = solve(blend(blend(a, tuck, _sm(u / 0.40)), b, _sm((u - 0.50) / 0.50)))
    sh, hp = math.pi * _sm(u / 0.88), math.pi * _sm((u - 0.10) / 0.90)
    base, r0 = (math.pi if from_prone else 0.0), rock * (1.0 - _sm(u / 0.3)) * (-1.0 if from_prone else 1.0)
    j = _turned(j, base + go * sh + math.radians(15.0) * r0, base + go * hp + math.radians(8.0) * r0)
    ways, w1, k0, k1 = _ways(start), _ways(end), _sm(u / 0.3), _sm((u - 0.7) / 0.3)
    way = {s: 1.0 if s != lower_arm(side, from_prone) or over else -1.0 for s in "LR"}
    j = rest(j, {s: (ways[s] * (1.0 - k0) + way[s] * k0) * (1.0 - k1) + w1[s] * k1 for s in "LR"})
    if from_prone:
        j = {n: np.array((-p[0], -p[1], p[2])) for n, p in j.items()}
    return j


def roll_way(u: float) -> float:
    """How far along his way he is, 0..1: he only moves while the trunk turns."""
    return 0.5 * (_sm(u / 0.88) + _sm((u - 0.10) / 0.90))


def seated() -> dict:
    return rest(solve(_seated()), {"L": -1.0, "R": -1.0})


def _seated() -> dict:
    j = {"pelvis": (0.0, 0.0, 4.2), "belly": (0.0, -1.6, 11.5), "chest": (0.0, -1.8, 19.2), "neck": (0.0, -0.4, 26.4),
         "head": (0.0, 1.6, 33.2)}
    for s, x in (("L", -1.0), ("R", 1.0)):
        j["sh" + s], j["hip" + s] = (10.0 * x, -1.2, 24.4), (4.6 * x, 1.4, 4.0)
    return _shape(j, {"L": ((-13.0, 12.5, 14.5), (-1.0, -0.3, -0.2)), "R": ((15.5, -11.5, 1.6), (0.6, -1.0, 0.1))},
                  {"L": _leg_back(-1.0, 1.0), "R": _leg_back(1.0)})


def _elbow() -> dict:
    """Coming up: the chest curled toward the left knee, his weight on the right elbow."""
    j = {"pelvis": (0.0, 0.0, 4.2), "belly": (0.4, -6.6, 7.4), "chest": (0.6, -13.0, 12.0), "neck": (0.0, -17.6, 17.6),
         "head": (-0.8, -20.4, 24.0), "shL": (-9.6, -14.6, 18.6), "shR": (9.8, -17.8, 13.6), "hipL": (-4.6, 1.4, 4.2),
         "hipR": (4.6, 1.4, 4.0)}
    return _shape(j, {"L": ((-7.5, 5.5, 11.5), (-1.0, 0.0, -0.3)), "R": ((17.0, -10.0, 1.6), (0.3, -1.0, -0.6))},
                  {"L": _leg_back(-1.0, 0.9), "R": _leg_back(1.0)})


def sit_up(t0: float, wear: float, seed: int, k: float, rolled: tuple | None = None) -> dict:
    """k 0..1: flat on his back (as he lay at clock t0) -> on an elbow -> seated."""
    k = max(0.0, min(1.0, k))
    flat, rock = _lying(t0, wear, seed, False)
    if rolled is not None and rolled[0] < SETTLE_S:
        flat, rock = _settle(False, rolled, flat), rock * _sm(rolled[0] / SETTLE_S)
    h = blend(blend(flat, _elbow(), _sm(k / 0.62)), _seated(), _sm((k - 0.38) / 0.62))
    r = rock * (1.0 - _sm(k / 0.4))
    return rest(_turned(solve(h), math.radians(15.0) * r, math.radians(8.0) * r), {s: w * (1.0 - _sm(k / 0.3)) - _sm(k / 0.3) for s, w in _ways(flat).items()})


# --- how far a get-up carries him -------------------------------------------------------------------------------
CONTACTS = ("pelvis", "elL", "elR", "haL", "haR", "knL", "knR", "anL", "anR", "toL", "toR")
_WAY: dict = {}


def _path(poses: list) -> np.ndarray:
    X = np.array([[np.asarray(j[n], float) for n in CONTACTS] for j in poses])
    r = np.array([RADIUS[n] for n in CONTACTS])
    low = X[:, :, 2] - r
    w = np.exp(-np.maximum(0.0, low - low.min(1, keepdims=True)) / 0.6)
    path = [np.zeros(2)]
    for v, k in zip(np.diff(X[:, :, :2], axis=0), np.minimum(w[1:], w[:-1]) ** 2):
        k = np.where(k < 0.05, 0.0, k)
        m = np.zeros(2)
        for _ in range(8):                                        # the middle one of the parts on the mat, not their mean
            q = k / (np.linalg.norm(v + m, axis=1) + 0.05)
            m = -(q[:, None] * v).sum(0) / max(1e-9, q.sum())
        path.append(path[-1] + m)
    return np.array(path)


def travel(key, pose_at, u: float) -> tuple[float, float]:
    """(right, ahead) in inches from the start of the get-up `key` at u; pose_at(u) gives its poses."""
    p = _WAY.get(key)
    if p is None:
        n = 100
        P = _path([pose_at(i / n) for i in range(n + 1)])
        G = np.exp(-0.5 * ((np.arange(n + 1)[:, None] - np.arange(n + 1)[None]) / 1.5) ** 2)
        P = (G @ P) / G.sum(1)[:, None]
        p = _WAY[key] = P - P[0]
    x = max(0.0, min(1.0, u)) * (len(p) - 1)
    i = min(len(p) - 2, int(x))
    q = p[i] + (p[i + 1] - p[i]) * (x - i)
    return float(q[0]), float(q[1])
