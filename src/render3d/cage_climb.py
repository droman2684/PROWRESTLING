"""WRC33: a man on the steel cage. Hand over hand up the bars, over the top rail, down the outside.

Everything is worked out on the wall and handed to the live rig as hand and foot targets: a hand or boot
holds one bar, still in the world, while the body rises past it, then reaches for a higher one.

Wall frame: n = distance outward from the bars (inside < 0), s = along the wall, z = height above the mat.
"""
from __future__ import annotations

import math

import numpy as np

from render3d import ring_spec as RS

WALL = RS.RING_HALF + 8.0            # arena.build_cage: the plane of the bars
TOP_Z = 150.0                        # arena.CAGE_HEIGHT: the top rail
GAP = 150.0 / 11.0                   # the rungs
HANG = 13.5                          # the body hangs this far off the bars
TOP_H = 84.0                         # where he stops climbing: both hands on the top rail
OVER_H = 122.0                       # hips just above the rail
GRIP = 0.85                          # fingers closed on a bar
CARRY_S = 0.32                       # leaving the cage (dive, pulled off): the drawn spot eases to the sim's
SIM_TOP = 138.0                      # px: the sim's height at the top of the wall
STATES = ("cage_climb", "cage_top")
NORMALS = {"left": (-1.0, 0.0), "right": (1.0, 0.0), "back": (0.0, 1.0), "front": (0.0, -1.0)}


def _sm(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


def _track(w) -> dict:
    """{n, s, h, face (0 = to the outside, 1 = turned back to face the ring), over} for where he is."""
    import cage_escape as CE
    from sim_style import to_inches
    nx, ny = NORMALS.get(str(getattr(w, "cage_wall", "") or "right"), (1.0, 0.0))
    x, y, _ = to_inches(w.x, w.y, 0.0)
    along = x * -ny + y * nx
    d = {"nrm": (nx, ny), "s": along, "n": -HANG, "h": 0.0, "face": 0.0, "over": 0.0, "hop": 0.0}
    out_t = float(getattr(w, "cage_out_t", 0.0))
    if out_t > 0.0:
        u = out_t / CE.OUT_S
        k = min(1.0, u / CE.APRON_AT)
        d.update(n=HANG, face=1.0, over=1.0, h=OVER_H * (1.0 - k * (0.35 + 0.65 * k)))
        if u > CE.APRON_AT:                       # from the apron, a hop back down to the floor
            q = min(1.0, (u - CE.APRON_AT) / (1.0 - CE.APRON_AT))
            d.update(hop=q, h=-RS.MAT_H * q * q + 7.0 * math.sin(math.pi * q) * (1.0 - q),
                     n=HANG + (CE.LAND_IN - WALL - HANG) * _sm(q))
        return d
    if str(w.state) == "cage_climb":
        top = 116.0 if str(getattr(w, "cage_wall", "")) == "back" else SIM_TOP
        d["h"] = TOP_H * max(0.0, min(1.0, float(w.z) / top))
        return d
    e = max(0.0, min(1.0, float(getattr(w, "cage_escape_prog", 0.0))))
    d["h"] = TOP_H + (OVER_H - TOP_H) * _sm(e / 0.45)
    k = _sm((e - 0.45) / 0.55)
    d.update(over=k, face=k, n=-HANG + 2.0 * HANG * k)
    return d


def _eased(w, t: float) -> dict:
    """The escape bar jumps with every press: the body follows it smoothly."""
    d = _track(w)
    m = w.__dict__.get("_cage_ease")
    if m is None or not (0.0 <= t - m["t"] <= 0.2):
        m = {"t": t, **{k: d[k] for k in ("n", "h", "face", "over", "s")}}
    a = 1.0 - math.exp(-(t - m["t"]) / 0.075)
    for k in ("n", "h", "face", "over", "s"):
        m[k] += (d[k] - m[k]) * a
        if d["hop"] <= 0.0:
            d[k] = m[k]
    m["t"] = t
    w._cage_ease = m
    return d


def spot(w, foot, facing: float, t: float):
    """(foot, facing) he is drawn at. On the cage: on the bars. Just off it: eased back to the sim's spot."""
    if str(w.state) in STATES:
        d = w._cage_draw = _eased(w, t)
        nx, ny = d["nrm"]
        n = WALL + d["n"]
        f = (nx * n - ny * d["s"], ny * n + nx * d["s"], RS.MAT_H + d["h"])
        w._cage_last = (t, tuple(a - b for a, b in zip(f, foot)))
        return f, math.atan2(ny, nx) + math.pi * d["face"]
    last = w.__dict__.get("_cage_last")
    if last is not None:
        k = 1.0 - (t - last[0]) / CARRY_S
        if 0.0 < k <= 1.0 and str(w.state) != "celebrate":
            k = _sm(k)
            return tuple(b + o * k for b, o in zip(foot, last[1])), facing
        w.__dict__.pop("_cage_last", None)
        w.__dict__.pop("_cage_ease", None)
    return foot, facing


def focus(w) -> tuple:
    """Where the camera should look for a man on the cage."""
    d = _track(w)
    nx, ny = d["nrm"]
    n = WALL + d["n"]
    return nx * n - ny * d["s"], ny * n + nx * d["s"], RS.MAT_H + d["h"]


def _rung(h: float, phase: float, reach: float) -> tuple[float, float]:
    """(height, how far it is off the bars 0-1) of a hand or boot that holds a rung, then takes the one
    two higher. `reach` is where it takes hold, above his heels."""
    u = h / (2.0 * GAP) + phase
    n = math.floor(u)
    f = u - n
    k = _sm((f - 0.55) / 0.45)
    return 2.0 * GAP * (n - phase + k) + reach, math.sin(math.pi * k)


def pose(w, foot, facing: float):
    """(joints, feet, hands) on the bars, in the figure's frame."""
    from render3d import footwork as FW, poses as P
    d = w._cage_draw
    nx, ny = d["nrm"]
    h, over, hop = d["h"], d["over"], d["hop"]
    top = max(0.0, min(1.0, (h - TOP_H) / (OVER_H - TOP_H))) * (1.0 if over < 0.5 or h > TOP_H else 0.0)
    astride = math.sin(math.pi * over)
    j = P.pose(lean=5 + 26 * top - 8 * astride, legs=((58, 84), (46, 70)), arms=((150, 14, 40), (150, 14, 40)),
               stance_w=7.0, head_pitch=-4.0 + 10.0 * top, ground=False)
    if hop > 0.0:
        j = P.lerp_pose(j, P.pose(lean=14, legs=((26, 44), (20, 38)), arms=((50, 34, 40), (50, 34, 40)),
                                  stance_w=8.0, ground=False), _sm(hop * 2.0))
    j = {k: [v[0], v[1], v[2] + 38.0 - 4.0 * hop] for k, v in j.items()}
    if hop > 0.25:
        return j, None, None
    R = FW._rot(facing)
    f0 = np.asarray(foot, float)

    def fig(n, s, z):
        nn = WALL + n
        return R.T @ (np.array((nx * nn - ny * s, ny * nn + nx * s, RS.MAT_H + z)) - f0)

    # his right hand is at -s while he faces out, at +s once he has turned round
    out = over >= 0.999
    side_n = 1.0 if out else -1.0
    hands, feet = {}, {}
    for s_, sg, ph in (("L", 1.0, 0.0), ("R", -1.0, 0.5)):
        lat = sg * math.cos(math.pi * d["face"])            # crosses over as he turns
        z, off = _rung(h, ph, 6.0 * GAP)
        if z >= TOP_Z - 1.0 or top > 0.0:
            z, off = TOP_Z + 1.0, 0.0
        hands[s_] = (fig(side_n * (1.6 + 3.5 * off) * (1.0 - astride), d["s"] + 9.0 * lat + 4.0 * sg * astride, z),
                     np.array((0.72 * (-1.0 if s_ == "L" else 1.0), -0.25, -0.65)))
        # boots: the opposite one moves with each hand
        fz, foff = _rung(h, 0.5 - ph, 2.0 * GAP)
        fz = max(1.5, min(fz, h + 30.0))
        fn = side_n * (6.0 + 5.0 * foff)
        toe = side_n * 1.5
        if 0.001 < over < 0.999:
            # one leg over the rail, then the other
            q = _sm((over - (0.0 if s_ == "R" else 0.45)) / 0.55)
            up = math.sin(math.pi * q)
            fn = -6.0 + 12.0 * q
            toe = fn + (4.5 if q < 0.5 else -4.5) * abs(1.0 - 2.0 * q)
            fz = fz + (TOP_Z + 7.0 - fz) * up
        a = fig(fn, d["s"] + 5.5 * lat, fz)
        b = fig(toe, d["s"] + 6.5 * lat, fz - 1.0)
        if hop > 0.0:
            return j, None, hands
        feet[s_] = (a, b, None)
    return j, feet, hands
