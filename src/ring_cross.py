"""WRC45: how a man leaves and enters the ring. One timed path per way through, used by the play and the drawing.

  step   sideways between the top and middle ropes: one leg over, the body bent under, the other leg after it
  hop    down from the apron to the floor, in true free fall
  slide  feet first under the bottom rope, onto his feet outside
  climb  hands on the apron, belly first under the bottom rope, and up

Local frame at his spot on the ropes: n = inches outward from the ropes (inside < 0), s = along them, z = above the
mat (the floor is -44). yaw 0 faces out, 90 along +s (his right side is then outside), 180 into the ring.
Every number is for the moment t in seconds; a value written twice holds still.
"""
from __future__ import annotations

import math

MAT_H = 44.0
RING_HALF = 120.0
GRAVITY = 386.0
STATE = "ring_cross"
FLOOR_N = 36.0                  # where he stands on the floor outside, inches beyond the ropes
APRON_N = 12.5                  # and on the apron (it is 22 in wide)
INSIDE_N = -16.0
NORMALS = {"left": (-1.0, 0.0), "right": (1.0, 0.0), "top": (0.0, 1.0), "bottom": (0.0, -1.0)}      # 3D axes: y up the screen

# --- the step through the ropes, inside to apron ------------------------------------------------------------------
STEP_S = 1.90
_STEP = {
    "n": ((0, INSIDE_N), (0.28, -14.5), (0.62, -12), (0.96, 0), (1.18, 9), (1.45, 12), (1.90, APRON_N)),
    "h": ((0, 1.0), (0.28, 0.95), (0.62, 0.90), (1.24, 0.90), (1.60, 0.95), (1.90, 1.0)),          # of his hip height
    "lean": ((0, 6), (0.28, 24), (0.66, 70), (1.12, 74), (1.45, 40), (1.72, 10), (1.90, 6)),
    "head": ((0, -4), (0.6, 4), (1.2, 4), (1.6, -6), (1.9, -4)),
    "Rtoe": ((0, 0), (0.24, 0), (0.42, -34), (0.72, -12), (0.88, 0), (1.9, 0)),
    "Ltoe": ((0, 0), (0.94, 0), (1.00, -12), (1.18, -44), (1.42, -16), (1.60, 0), (1.9, 0)),
}


def _step_tracks(in_yaw: float, out_yaw: float) -> dict:
    """The step's keys for a man who starts (inside) facing in_yaw and ends (on the apron) facing out_yaw: 0 out, 180 in."""
    got = _STEPS.get((in_yaw, out_yaw))
    if got is None:
        a, b = (1.0 if in_yaw < 90.0 else -1.0), (1.0 if out_yaw < 90.0 else -1.0)      # facing out his right boot is at -s
        i, o = INSIDE_N, APRON_N
        got = _STEPS[(in_yaw, out_yaw)] = dict(
            _STEP,
            # he turns towards the leg that swings: a thigh goes forward far more easily than out
            yaw=((0, in_yaw), (0.36, 72 - 8 * a), (0.70, 72 - 8 * a), (1.00, 96 - 4 * b), (1.40, 110 - 8 * b), (1.90, out_yaw)),
            R=((0, i + 1, -5 * a, 0), (0.24, i + 1, -5 * a, 0), (0.42, -9, -2, 20), (0.56, 0, 1, 25), (0.70, 9, -2 * b, 18), (0.88, o, -5 * b, 0),
               (1.9, o, -5 * b, 0)),
            L=((0, i, 5 * a, 0), (1.00, i, 5 * a, 0), (1.18, -9, 5, 20), (1.31, 0, 6, 25), (1.44, 9, 4, 18), (1.62, o, 5 * b, 0), (1.9, o, 5 * b, 0)),
            Ryaw=((0, in_yaw), (0.24, in_yaw), (0.72, 88), (0.88, 90 - 25 * b), (1.60, 90 - 25 * b), (1.70, 90 - 70 * b), (1.78, out_yaw), (1.9, out_yaw)),
            Lyaw=((0, in_yaw), (0.20, in_yaw), (0.34, 90 - 25 * a), (1.00, 90 - 25 * a), (1.60, 90 - 75 * b), (1.9, 90 - 80 * b)),
        )
    return got


_STEPS: dict = {}
# (from, to, strand (0 bottom, 1 middle, 2 top) or -1 the mat, s[, how much further along it slides as he bends])
_STEP_HANDS = {"L": ((0.22, 1.80, 2, 15.0, 19.0),), "R": ((0.30, 1.20, 1, 13.0, 15.0), (1.46, 1.84, 2, -11.0, 0.0))}

# --- the hop down from the apron ----------------------------------------------------------------------------------
HOP_OFF, HOP_LAND, HOP_S = 0.26, 0.74, 1.12
# --- the slide out under the bottom rope --------------------------------------------------------------------------
SLIDE_S = 1.70
_SLIDE = {
    "n": ((0, INSIDE_N), (0.22, -22), (0.46, -25), (0.72, -8), (0.98, 14), (1.14, 25), (1.32, 34), (1.70, FLOOR_N)),
    "lean": ((0, 6), (0.18, 4), (0.42, -30), (0.62, -74), (0.92, -74), (1.08, -30), (1.26, 22), (1.42, 20), (1.70, 6)),
    "head": ((0, -4), (0.42, 14), (0.62, 22), (0.92, 24), (1.12, 10), (1.70, -4)),
    "R": ((0, INSIDE_N, -5, 0), (0.12, INSIDE_N, -5, 0), (0.42, 4, -5, 4), (0.72, 25, -5, 2), (0.96, 42, -5, -8), (1.12, 41, -5, -30), (1.22, 40, -5, -44),
          (1.70, 40, -5, -44)),
    "L": ((0, INSIDE_N, 5, 0), (0.18, INSIDE_N, 5, 0), (0.46, 2, 5, 3), (0.72, 22, 5, 1), (0.96, 39, 5, -9), (1.12, 37, 5, -30), (1.24, 35, 5, -44),
          (1.70, 35, 5, -44)),
    "Rtoe": ((0, 0), (0.12, 0), (0.42, 60), (0.96, 62), (1.12, 15), (1.22, 0), (1.70, 0)),
    "Ltoe": ((0, 0), (0.18, 0), (0.46, 58), (0.96, 60), (1.12, 15), (1.24, 0), (1.70, 0)),
}
_SLIDE_HANDS = {"L": ((0.34, 0.62, -1, 13.0), (0.98, 1.16, -1, 13.0)), "R": ((0.34, 0.62, -1, -13.0), (0.98, 1.16, -1, -13.0))}

# --- up from the floor under the bottom rope ----------------------------------------------------------------------
CLIMB_LIE, CLIMB_S = 1.16, 2.14
CLIMB_END = -30.0
_CLIMB = {
    "n": ((0, FLOOR_N), (0.24, 33), (0.40, 30), (0.62, 24), (0.88, 8), (CLIMB_LIE, -13), (1.40, -19), (1.66, -26), (CLIMB_S, CLIMB_END)),
    "lean": ((0, 6), (0.24, 44), (0.40, 62), (0.62, 86), (0.86, 91), (CLIMB_LIE, 88), (1.40, 74), (1.66, 58), (1.90, 24), (CLIMB_S, 6)),
    "head": ((0, -4), (0.4, -16), (0.7, -8), (1.0, -6), (CLIMB_LIE, -12), (1.6, -24), (CLIMB_S, -4)),
    "R": ((0, FLOOR_N, 5, -44), (0.32, FLOOR_N, 5, -44), (0.50, 50, 6, -28), (0.74, 52, 6, -4), (0.92, 38, 7, 4), (CLIMB_LIE, 17, 7, 4), (1.34, -2, 8, 5),
          (1.50, -22, 7, 4), (1.62, -32, 6, 0), (CLIMB_S, -32, 6, 0)),
    "L": ((0, FLOOR_N, -5, -44), (0.36, FLOOR_N, -5, -44), (0.54, 50, -6, -30), (0.78, 51, -6, -5), (0.95, 40, -6, 4), (CLIMB_LIE, 22, -6, 4), (1.40, 13, -6, 2),
          (1.58, 6, -6, 1), (1.76, -10, -6, 5), (1.92, -25, -6, 0), (CLIMB_S, -25, -6, 0)),
    "Rtoe": ((0, 0), (0.32, 0), (0.50, -50), (0.74, -78), (CLIMB_LIE, -74), (1.40, -50), (1.62, 0), (CLIMB_S, 0)),
    "Ltoe": ((0, 0), (0.36, 0), (0.54, -50), (0.78, -78), (CLIMB_LIE, -74), (1.58, -60), (1.76, -35), (1.92, 0), (CLIMB_S, 0)),
}
# (n in place of a strand: the hand is flat on the apron or the canvas there)
_CLIMB_HANDS = {"L": ((0.18, 0.66, -2, -12.0, 15.0), (0.76, 1.62, -2, -13.0, -34.0)),
                "R": ((0.18, 0.62, -2, 12.0, 15.0), (0.70, 1.52, -2, 13.0, -36.0))}
LENGTH = {"step": STEP_S, "hop": HOP_S, "slide": SLIDE_S, "climb": CLIMB_S}


def _sm(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


_SLOPES: dict = {}


def curve(keys, t: float):
    """A smooth line through (t, value...) keys that never overshoots one: a value written twice stays put."""
    m = _SLOPES.get(id(keys))
    if m is None:
        dims = len(keys[0]) - 1
        m = []
        for c in range(1, dims + 1):
            d = [(b[c] - a[c]) / (b[0] - a[0]) for a, b in zip(keys, keys[1:])]
            sl = [0.0] * len(keys)
            for i in range(1, len(keys) - 1):
                if d[i - 1] * d[i] > 0.0:
                    h0, h1 = keys[i][0] - keys[i - 1][0], keys[i + 1][0] - keys[i][0]
                    w0, w1 = 2.0 * h1 + h0, h1 + 2.0 * h0
                    sl[i] = (w0 + w1) / (w0 / d[i - 1] + w1 / d[i])
            m.append(sl)
        _SLOPES[id(keys)] = m
    if t <= keys[0][0]:
        return keys[0][1:]
    if t >= keys[-1][0]:
        return keys[-1][1:]
    i = next(k for k in range(1, len(keys)) if t < keys[k][0]) - 1
    a, b = keys[i], keys[i + 1]
    h = b[0] - a[0]
    u = (t - a[0]) / h
    u2, u3 = u * u, u * u * u
    return tuple((2 * u3 - 3 * u2 + 1) * a[c] + (u3 - 2 * u2 + u) * h * m[c - 1][i]
                 + (3 * u2 - 2 * u3) * b[c] + (u3 - u2) * h * m[c - 1][i + 1] for c in range(1, len(a)))


def _hop(t: float, hip: float) -> dict:
    n0, n1 = APRON_N, FLOOR_N
    low0, low1 = 0.80 * hip, -MAT_H + 0.70 * hip
    fly = HOP_LAND - HOP_OFF
    if t < HOP_OFF:                                    # he sinks, then drives off
        k = t / HOP_OFF
        n, z = n0 + 5.0 * k * k, hip + (low0 - hip) * _sm(k)
        lean, boot = 6.0 + 16.0 * _sm(k), (13.5, 0.0)
    elif t < HOP_LAND:                                 # nothing holds him: he falls as anything does
        u = t - HOP_OFF
        v0 = (low1 + 0.12 * hip - low0 + 0.5 * GRAVITY * fly * fly) / fly
        k = u / fly
        n, z = n0 + 5.0 + (n1 - n0 - 6.0) * k, low0 + v0 * u - 0.5 * GRAVITY * u * u
        lean = 22.0 - 8.0 * _sm(k)
        tuck = 0.86 * hip - 0.10 * hip * math.sin(math.pi * k)
        boot = (13.5 + (n1 - 13.5) * _sm(k * 1.15), max(-MAT_H, min(0.0 if k < 0.35 else 99.0, z - tuck + 0.06 * hip * (1 - k))))
    else:
        u = (t - HOP_LAND) / (HOP_S - HOP_LAND)        # the knees take it, then he stands
        a = low1 + 0.12 * hip
        z = a + (low1 - a) * _sm(u / 0.3) if u < 0.3 else low1 + (hip - MAT_H - low1) * _sm((u - 0.3) / 0.7)
        n, lean, boot = n1 - 1.0 + _sm(u), 14.0 + 16.0 * math.sin(math.pi * min(1.0, u * 1.2)) - 8.0 * _sm(u), (n1, -MAT_H)
    air = HOP_OFF < t < HOP_LAND
    toe = -22.0 if air else 0.0
    return {"n": n, "s": 0.0, "z": z, "lean": lean, "head": -4.0, "yaw": 0.0, "pole": 0.0,
            "R": (boot[0], -5.0, boot[1]), "L": (boot[0], 5.0, boot[1]), "Ryaw": 0.0, "Lyaw": 0.0, "Rtoe": toe, "Ltoe": toe,
            "hands": {}, "gap": ""}


def at(kind: str, t: float, hip: float = 40.0, inward: bool = False, stay: bool = False, mirror: bool = False) -> dict:
    """Where every part of him is t seconds into it. inward: the step taken the other way, from the apron in.
    stay: he goes out to stand on the apron, facing the ring. mirror: left for right (a post is in the way)."""
    d = _at(kind, t, hip, inward, stay)
    if mirror:
        flip = lambda b: (b[0], -b[1], b[2])
        d["R"], d["L"] = flip(d["L"]), flip(d["R"])
        d["yaw"], d["Ryaw"], d["Lyaw"] = -d["yaw"], -d["Lyaw"], -d["Ryaw"]
        d["Rtoe"], d["Ltoe"] = d["Ltoe"], d["Rtoe"]
        d["hands"] = {("L" if k == "R" else "R"): (h[0], h[1], -h[2], h[3]) for k, h in d["hands"].items()}
    return d


def _at(kind: str, t: float, hip: float, inward: bool, stay: bool) -> dict:
    T = LENGTH[kind]
    t = max(0.0, min(T, t))
    if kind == "hop":
        return _hop(t, hip)
    tr, hands = {"step": (_STEP, _STEP_HANDS), "slide": (_SLIDE, _SLIDE_HANDS), "climb": (_CLIMB, _CLIMB_HANDS)}[kind]
    q = t
    if kind == "step":
        q = T - t if inward else t
        tr = _step_tracks(180.0 if inward else 0.0, 180.0 if inward or stay else 0.0)
    g = lambda k, d=0.0: curve(tr[k], q)[0] if k in tr else d
    out = {"n": g("n"), "s": 0.0, "lean": g("lean"), "head": g("head"), "R": curve(tr["R"], q), "L": curve(tr["L"], q),
           "Ryaw": g("Ryaw"), "Lyaw": g("Lyaw"), "Rtoe": g("Rtoe"), "Ltoe": g("Ltoe"), "yaw": g("yaw"), "pole": out_pole(kind, g("lean"))}
    if kind == "step":
        out["z"], out["gap"] = hip * g("h"), "between" if 0.28 < q < 1.66 else ""
    elif kind == "slide":
        z = ((0, hip), (0.18, 0.72 * hip), (0.46, 7.5), (0.98, 7.0), (1.12, -4.0), (1.26, -MAT_H + 0.78 * hip), (1.40, -MAT_H + 0.80 * hip), (1.70, -MAT_H + hip))
        out["z"], out["gap"] = _curve_once(z, q), "under" if 0.2 < q < 1.2 else ""
    else:
        z = ((0, -MAT_H + hip), (0.26, -MAT_H + 0.88 * hip), (0.42, -MAT_H + 0.96 * hip), (0.62, 5.0), (0.88, 7.5), (CLIMB_LIE, 7.5), (1.40, 0.42 * hip), (1.66, 0.62 * hip), (1.90, 0.90 * hip), (CLIMB_S, hip))
        out["z"], out["gap"], out["yaw"], out["Ryaw"], out["Lyaw"] = _curve_once(z, q), "under" if 0.4 < q < 1.36 else "", 180.0, 180.0, 180.0
    out["hands"] = {}
    for side, spans in hands.items():
        for a, b, strand, s, *n in spans:
            w = _sm((q - a) / 0.12) * _sm((b - q) / 0.12)
            if a < q < b and w > 0.0:
                if kind == "step":
                    out["hands"][side] = (w, strand, s + n[0] * max(0.0, min(1.0, out["lean"] / 74.0)), 0.0)
                else:
                    out["hands"][side] = (w, strand, s, n[0] if n else out["n"] - 14.0)
    return out


def out_pole(kind: str, lean: float) -> float:
    """How far his hips are tipped with his back (degrees): the knees bend that way."""
    return 0.35 * lean if kind == "step" else lean


def _curve_once(keys, t: float) -> float:
    try:
        return curve(keys, t)[0]
    finally:
        _SLOPES.pop(id(keys), None)


# --- in play ------------------------------------------------------------------------------------------------------
def plan(way: str, inward: bool) -> tuple:
    """(kind, seconds, ...) pieces of one crossing."""
    if inward:
        return (("step", STEP_S),) if way == "step" else (("climb", CLIMB_S),)
    return (("step", STEP_S), ("hop", HOP_S)) if way == "step" else (("slide", SLIDE_S),)


LEAD_V = 78.0                   # inches a second as he walks to the ropes


def begin(w, side: str, along: float, inward: bool, way: str, *, hold: bool = True, rate: float = 1.0, stay: bool = False) -> float:
    """Start him through the ropes. side: ring side; along: inches from its middle (3D x or y). hold: he can do nothing
    else till he is through (False: only drawn, for a man whose place the match already set). stay: out as far as the
    apron. Returns the seconds it takes, the steps to the ropes included."""
    from sim_style import to_inches
    parts = plan(way, inward)[:1 if stay else None]
    nx, ny = NORMALS[side]
    c = {"side": side, "along": along, "inward": inward, "way": way, "parts": parts, "rate": rate, "stay": stay, "hold": hold,
         "mirror": along * (nx - ny) > 40.0, "dur": sum(p[1] for p in parts) / rate, "from": to_inches(w.x, w.y)[:2]}
    d0 = moment(c, 0.0)
    gap = math.dist(c["from"], spot(c, d0["n"]))
    c["lead"] = 0.0 if gap < 3.0 else min(1.0, gap / LEAD_V + 0.10)
    c["t"] = -c["lead"]
    w.rope_cross = c
    if hold:
        w.start_state(STATE)
        w.vx = w.vy = w.vz = w.z = 0.0
    return c["dur"] + c["lead"]


def step_in(w, rate: float) -> float:
    """From his place on the apron into the ring between the ropes; the seconds it takes."""
    from sim_style import to_inches
    w.__dict__.pop("apron_from", None)
    x, y, _ = to_inches(w.x, w.y)
    took = begin(w, *nearest(x, y), True, "step", rate=rate)
    w.snapshot_prev()
    return took


def moment(c: dict, t: float | None = None, hip: float = 40.0) -> dict:
    """at() for a crossing under way."""
    kind, u = piece(c, t)
    return at(kind, u, hip, c["inward"], c["stay"], c["mirror"])


def nearest(x: float, y: float) -> tuple:
    """(side, along) of the ropes nearest a 3D point; away from the posts."""
    side = ("left" if x < 0 else "right") if abs(x) >= abs(y) else ("bottom" if y < 0 else "top")
    return side, max(-86.0, min(86.0, y if side in ("left", "right") else x))


STAIRS = {"left": (0.0, 42.0), "right": (112.0, 42.0)}       # the ring steps: where along a side, and how much of it they take


def beside_stairs(side: str, along: float) -> float:
    """The nearest spot along a side where he does not come down on the ring steps."""
    at, room = STAIRS.get(side, (0.0, 0.0))
    return along if abs(along - at) >= room else at + (room if along > at else -room)


def piece(c: dict, t: float | None = None) -> tuple:
    """(kind, seconds into it) for a crossing under way."""
    t = max(0.0, (c["t"] if t is None else t) * c["rate"])
    for kind, d in c["parts"]:
        if t < d or kind == c["parts"][-1][0]:
            return kind, min(t, d)
        t -= d
    return kind, d


def spot(c: dict, n: float, s: float = 0.0) -> tuple:
    """3D (x, y) of a point n outward and s along (+s is to the left of a man facing out)."""
    nx, ny = NORMALS[c["side"]]
    r, a = RING_HALF + n, c["along"]
    base = (nx * r, a) if nx else (a, ny * r)
    return base[0] - ny * s, base[1] + nx * s


def where(c: dict) -> tuple:
    """3D (x, y) of his hips now: first the walk to the ropes, then the way through."""
    x, y = spot(c, moment(c)["n"])
    if c["t"] < 0.0:
        k = 1.0 + c["t"] / c["lead"]
        k = 0.5 * k + 0.5 * _sm(k)
        return c["from"][0] + (x - c["from"][0]) * k, c["from"][1] + (y - c["from"][1]) * k
    return x, y


def step(w, dt: float) -> None:
    """Advance him; his place in the match goes with him."""
    c = w.__dict__.get("rope_cross")
    if c is None:
        return
    if c["hold"] and str(w.state) != STATE:            # something else has taken him over
        w.rope_cross = None
        return
    c["t"] += dt
    if c["hold"]:
        from sim_style import CENTER_X, CENTER_Y, PX_PER_IN
        x, y = where(c)
        w.x, w.y = CENTER_X + x * PX_PER_IN, CENTER_Y - y * PX_PER_IN
        w.vx = w.vy = w.vz = w.z = 0.0
        nx, ny = NORMALS[c["side"]]
        w.set_facing_angle(math.atan2(-ny, nx) + (math.pi if c["inward"] else 0.0))
    if c["t"] >= c["dur"]:
        w.rope_cross = None
        if c["hold"]:
            w.start_state("idle")
        elif c["stay"]:                                # along the apron to his place by the post
            from sim_style import to_inches
            x, y = where(c)
            hx, hy, _ = to_inches(w.x, w.y)
            w.apron_from = [x - hx, y - hy]


def active(w) -> dict | None:
    return w.__dict__.get("rope_cross") if w is not None else None
