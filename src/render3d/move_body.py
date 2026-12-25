"""WRC38.3: what the bodies do between a paired move's key poses (render3d.grapple_library).

Every move is a handful of keys with smooth curves between them; this layer is laid over all of them at once:

  steps     a man on his feet who is moved or turned lifts a boot and sets it down (the boots used to glide
            under him), and shuffles for balance under a load
  overlap   the hips start, the chest follows, the head and arms last
  drag      a man in the air trails his arms and legs behind the arc
  strain    a hold is never a still picture: breath, a tremble under the weight, the held man writhing
  settle    the mat stops his back; his head, arms and legs arrive a moment later, and the thrower's knees give

It fades to nothing at each landing key, so contacts, landing spots and timing stay as authored. Visual only.
"""
from __future__ import annotations

import math

import numpy as np

LAG_S = {"chest": 0.022, "neck": 0.03, "head": 0.05, "shL": 0.028, "shR": 0.028,
         "elL": 0.045, "elR": 0.045, "haL": 0.065, "haR": 0.065}
DRAG_S = {"head": 0.018, "elL": 0.03, "elR": 0.03, "haL": 0.055, "haR": 0.055,
          "knL": 0.02, "knR": 0.02, "anL": 0.045, "anR": 0.045, "toL": 0.052, "toR": 0.052}
DRAG_MAX_IN = 6.5
NEAR_S = 0.13                  # the layer fades out this long before a landing
QUIET_IN_S = 16.0              # joints slower than this on average: a hold
STEP_AT_IN = 3.6               # a boot this far from under him steps
STEP_AT_DEG = 13.0
STEP_S = (0.15, 0.27)          # a hurried step, an easy one
STEP_LIFT_IN = 2.6
STRETCH_IN = 13.0              # a planted boot trails him by no more than this
BEHIND_IN = 2.0                # ... and behind his own rear boot's place by less: that hip is nearly open already
SHUFFLE_S = 0.62               # under a load he finds his balance this often
UPPER = ("chest", "neck", "head", "shL", "shR", "elL", "elR", "haL", "haR")
TRUNK = ("pelvis", "belly", "hipL", "hipR") + UPPER

ENABLED = True                 # switch (diagnostics)
_LANDS: dict = {}
_PLANS: dict = {}


def _sm(u: float) -> float:
    u = 0.0 if u < 0.0 else 1.0 if u > 1.0 else u
    return u * u * (3.0 - 2.0 * u)


def _lands(gdef) -> tuple:
    c = _LANDS.get(id(gdef))
    if c is None or c[0] is not gdef:
        from render3d import grapple_library as GL
        ph = gdef.phases
        c = _LANDS[id(gdef)] = (gdef, tuple(b.p for a, b in zip(ph, ph[1:]) if GL._is_landing(a, b)))
    return c[1]


class Beat:
    """Where p is in the move: seconds a unit of p, the last landing, how free of a landing he is."""
    __slots__ = ("p", "sec", "since", "floor_p", "free", "last")

    def __init__(self, gdef, p: float):
        self.p, self.sec = p, max(0.2, float(gdef.duration_s))
        lands = _lands(gdef)
        past = [q for q in lands if q <= p]
        ahead = [q for q in lands if q > p]
        self.last = max(past) if past else None
        self.floor_p = self.last if past else 0.0
        self.since = (p - self.last) * self.sec if past else None
        self.free = _sm((min(ahead) - p) * self.sec / NEAR_S) if ahead else 1.0


def overlap(gdef, c: dict, beat: Beat) -> float:
    """The chest, head and arms run a moment behind the hips (both men). -> the pose's speed, in/s."""
    from render3d import grapple_library as GL
    if beat.p <= 0.0:
        return 0.0
    back = max(beat.floor_p, beat.p - 0.05 / beat.sec)
    dt = (beat.p - back) * beat.sec
    if dt < 1e-4:
        return 0.0
    o = GL._sample_g(gdef, back)
    moved = 0.0
    for who in ("atk", "vic"):
        now, was = c[who], o[who]
        pn, pw = now["pelvis"], was["pelvis"]
        new = dict(now)
        for n, lag in LAG_S.items():
            k = min(1.0, lag / dt) * beat.free if lag < dt else beat.free * min(1.4, lag / dt)
            q, r = now[n], was[n]
            d = [(r[i] - pw[i]) - (q[i] - pn[i]) for i in range(3)]
            moved = max(moved, math.sqrt(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]))
            new[n] = (q[0] + d[0] * k, q[1] + d[1] * k, q[2] + d[2] * k)
        c[who] = new
    trip = max(math.dist(c["apos"], o["apos"]), math.dist(c["vpos"], o["vpos"]))
    spin = max(abs(c["vrot"][0] - o["vrot"][0]), abs(c["arot"][0] - o["arot"][0]), abs(c["turn"] - o["turn"])) * 0.35
    return max(moved, trip, spin) / dt


def drag(gdef, vj_raw: dict, vj_rot: dict, beat: Beat, rot, w: float) -> dict:
    """A man in the air: his limbs trail the turn of his body. vj_rot: his pose, turned; rot(j, pitch, roll)."""
    from render3d import grapple_library as GL
    w *= beat.free
    back = max(beat.floor_p, beat.p - 0.033 / beat.sec)
    dt = (beat.p - back) * beat.sec
    if w < 0.02 or dt < 0.01:
        return vj_rot
    was = rot(vj_raw, *GL._sample_g(gdef, back)["vrot"][:2])
    out = dict(vj_rot)
    ramp = w * min(1.0, dt / 0.033)
    for n, tau in DRAG_S.items():
        q, r = vj_rot[n], was[n]
        d = [(r[i] - q[i]) / dt * tau for i in range(3)]
        m = math.sqrt(d[0] * d[0] + d[1] * d[1] + d[2] * d[2])
        if m > 1e-6:
            s = ramp * DRAG_MAX_IN * math.tanh(m / DRAG_MAX_IN) / m
            out[n] = (q[0] + d[0] * s, q[1] + d[1] * s, q[2] + d[2] * s)
    return out


def _shift(j: dict, names, dx=0.0, dy=0.0, dz=0.0) -> None:
    for n in names:
        q = j[n]
        j[n] = (q[0] + dx, q[1] + dy, q[2] + dz)


def strain(j: dict, t: float, quiet: float, load: float, seed: float, held: float, blown: float = 0.0) -> dict:
    """A hold or a pause: breath, his weight going from boot to boot, a tremble under a load; `held`: he writhes;
    `blown`: he has just thrown a man, and breathes for it."""
    if quiet < 0.02:
        return j
    j = dict(j)
    b = (0.5 - 0.5 * math.cos(2.0 * math.pi * (0.72 * t + seed))) * (1.0 - blown) + 1.7 * blown * (0.5 - 0.5 * math.cos(2.0 * math.pi * (1.15 * t + seed)))
    lag = (0.5 - 0.5 * math.cos(2.0 * math.pi * (0.72 * t + seed) - 0.9)) * (1.0 - blown) + 1.7 * blown * (0.5 - 0.5 * math.cos(2.0 * math.pi * (1.15 * t + seed) - 0.9))
    _shift(j, ("chest", "shL", "shR", "elL", "elR", "haL", "haR"), dy=0.5 * b * quiet, dz=0.95 * b * quiet)
    _shift(j, ("neck", "head"), dy=0.5 * lag * quiet, dz=0.8 * lag * quiet)
    sway = math.sin(t * 2.6 + seed * 6.0)
    _shift(j, UPPER, dx=0.7 * sway * quiet, dy=0.35 * math.sin(t * 1.9 + seed * 3.0) * quiet)
    if load > 0.0:
        tr = 0.2 * load * quiet
        _shift(j, UPPER, dx=tr * math.sin(t * 41.0), dz=tr * math.sin(t * 47.0 + 1.0))
    if held > 0.0:
        h = held * quiet
        a, c = math.sin(t * 4.3 + seed * 5.0), math.sin(t * 3.4 + 1.7 + seed * 5.0)
        _shift(j, ("haL", "elL"), dx=-0.9 * h * a, dz=1.5 * h * c)
        _shift(j, ("haR", "elR"), dx=0.9 * h * c, dz=1.5 * h * a)
        _shift(j, ("head",), dx=1.1 * h * a, dy=0.5 * h * c)
        _shift(j, ("knL",), dz=1.1 * h * a, dy=0.5 * h * c)
        _shift(j, ("knR",), dz=1.1 * h * c, dy=0.5 * h * a)
    return j


def flop(j: dict, since: float, amp: float) -> dict:
    """His back has hit the mat: head, elbows, hands and boots come up off it and drop, one after another.
    j: the turned pose (z is up)."""
    if since <= 0.0 or since > 0.62 or amp < 0.02:
        return j
    j = dict(j)
    for names, delay, dur, h in ((("head",), 0.0, 0.26, 1.8), (("elL", "elR"), 0.02, 0.28, 1.6),
                                 (("haL",), 0.03, 0.36, 4.4), (("haR",), 0.055, 0.36, 3.8),
                                 (("knL",), 0.02, 0.34, 3.0), (("knR",), 0.05, 0.34, 2.6),
                                 (("anL", "toL"), 0.05, 0.42, 4.6), (("anR", "toR"), 0.085, 0.42, 4.0)):
        u = (since - delay) / dur
        if 0.0 < u < 1.0:
            _shift(j, names, dz=h * amp * math.sin(math.pi * u) * (1.0 - u) * 1.6)
    return j


def give(since) -> float:
    """How far the thrower's knees give as the weight lands (inches)."""
    if since is None or since <= 0.0 or since > 0.5:
        return 0.0
    return 2.6 * math.sin(math.pi * min(1.0, since / 0.5) ** 0.6) * (1.0 - since / 0.5)


# ---- the boots ----------------------------------------------------------------------------------------
def _steps(path, base: dict, sec: float, end: float, n: int):
    """path(p) -> (x, y, heading, on his feet, load) in the move's frame. Yields where both boots are, tick by tick
    (0..n, 60 a second). It looks no more than a step and a half ahead, so the path is read as the steps need it."""
    # the curves are smooth: every fourth tick is sampled, the rest lie between
    Q, P = [], []
    last = len(range(0, n + 4, 4)) - 1

    def at_tick(i):
        while len(P) <= i:
            m = len(P)
            while len(Q) <= min(last, m // 4 + 1):
                Q.append(path(min(end, 4 * len(Q) / (sec * 60.0))))
            a, b, k = Q[m // 4], Q[min(last, m // 4 + 1)], (m % 4) / 4.0
            P.append((a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k, a[3] and b[3], a[4] + (b[4] - a[4]) * k))
        return P[i]

    mid = {s: 0.5 * (np.asarray(base[s][0][:2]) + np.asarray(base[s][1][:2])) for s in "LR"}

    def under(i, s):
        x, y, h, _, _ = at_tick(max(0, min(n, i)))
        m = mid[s]
        return np.array((x + m[0] * math.cos(h) - m[1] * math.sin(h), y + m[0] * math.sin(h) + m[1] * math.cos(h))), h

    rear = _rear(base)
    ahead = {s: 0.5 * float(base[s][0][1] + base[s][1][1]) - rear for s in "LR"}      # of his rear boot's place
    spot = {s: under(0, s) for s in "LR"}
    move = {"L": None, "R": None}
    on, since, count = False, 0.0, 0
    for i in range(n + 1):
        feet = at_tick(i)[3]
        if not feet or not on:
            spot = {s: under(i, s) for s in "LR"}
            move = {"L": None, "R": None}
            since = 0.0
        on = feet
        lift = {"L": 0.0, "R": 0.0}
        now = {}
        for s in "LR":
            mv = move[s]
            if mv is not None:
                u = (i - mv[0]) / mv[1]
                k = _sm(u)
                (a, ah), (b, bh) = mv[2], mv[3]
                now[s] = (a + (b - a) * k, ah + (bh - ah) * k)
                lift[s] = mv[4] * math.sin(math.pi * min(1.0, u)) ** 1.3
                if u >= 1.0:
                    spot[s], move[s], since = mv[3], None, 0.0
            else:
                now[s] = spot[s]
        if feet and move["L"] is None and move["R"] is None:
            since += 1.0 / 60.0
            need = {}
            for s in "LR":
                at, h = under(i, s)
                need[s] = max(math.dist(at, spot[s][0]) / STEP_AT_IN, abs(math.degrees(h - spot[s][1])) / STEP_AT_DEG)
                back = (at[0] - spot[s][0][0]) * -math.sin(h) + (at[1] - spot[s][0][1]) * math.cos(h) - ahead[s]
                need[s] = max(need[s], back / BEHIND_IN)
            s = max("LR", key=lambda q: need[q])
            shuffle = at_tick(i)[4] > 0.35 and since > SHUFFLE_S
            if need[s] >= 1.0 or shuffle:
                hurry = min(1.0, max(0.0, need[s] - 1.0))
                if shuffle and need[s] < 1.0:
                    s = "LR"[count % 2]
                d = max(2, int(round(60.0 * (STEP_S[1] + (STEP_S[0] - STEP_S[1]) * hurry))))
                to, h = under(i + d + int(0.5 * d), s)
                if not at_tick(min(n, i + d))[3]:
                    to, h = under(i + d, s)
                if shuffle and need[s] < 1.0:
                    a = 2.4 * count
                    to = to + np.array((1.7 * math.cos(a), 1.7 * math.sin(a)))
                    f = np.array((-math.sin(h), math.cos(h)))
                    b_ = float((under(i + d, s)[0] - to) @ f) - ahead[s]
                    if b_ > 0.0:
                        to = to + f * b_
                far = math.dist(to, spot[s][0])
                move[s] = (i, d, spot[s], (to, h), STEP_LIFT_IN * min(1.6, 0.45 + far / 11.0))
                count += 1
        for s in "LR":                                   # never stretched off his own hips
            at, h = under(i, s)
            v = now[s][0] - at
            m = math.hypot(v[0], v[1])
            if m > STRETCH_IN:
                now[s] = (at + v * (STRETCH_IN / m), now[s][1])
                if move[s] is None:
                    spot[s] = now[s]
        yield np.array([*now["L"][0], now["L"][1], lift["L"], *now["R"][0], now["R"][1], lift["R"]])


def _plan(path, base: dict, sec: float, end: float) -> dict:
    """WRC50: the steps are worked out as the move gets to them (all at once they cost its first frame 6-10 ms)."""
    n = max(2, int(math.ceil(end * sec * 60.0)))
    return {"n": n, "rate": sec * 60.0, "rows": [], "steps": _steps(path, base, sec, end, n)}


def _rows(plan: dict, i: int) -> list:
    rows = plan["rows"]
    while len(rows) <= i:
        rows.append(next(plan["steps"]))
    return rows


def boots(key, path, base: dict, sec: float, end: float, p: float, root) -> dict:
    """{"L"/"R": (ankle, toe, lift)} in the figure space of a man standing at root = (x, y, heading)."""
    plan = _PLANS.get(key)
    if plan is None:
        if len(_PLANS) > 400:
            _PLANS.clear()
        plan = _PLANS[key] = _plan(path, base, sec, end)
    x = max(0.0, min(float(plan["n"]), p * plan["rate"]))
    i = min(plan["n"] - 1, int(x))
    rows = _rows(plan, i + 1)
    r = rows[i] + (rows[i + 1] - rows[i]) * (x - i)
    c, sn = math.cos(-root[2]), math.sin(-root[2])
    out = {}
    for s, o in (("L", 0), ("R", 4)):
        dx, dy = r[o] - root[0], r[o + 1] - root[1]
        at = (dx * c - dy * sn, dx * sn + dy * c)
        h = r[o + 2] - root[2]
        ch, sh = math.cos(h), math.sin(h)
        ank, toe = np.asarray(base[s][0], dtype=float), np.asarray(base[s][1], dtype=float)
        m = 0.5 * (ank[:2] + toe[:2])
        res = []
        for q, up in ((ank, r[o + 3] * 1.15), (toe, r[o + 3] * 0.85)):
            v = q[:2] - m
            res.append(np.array((at[0] + v[0] * ch - v[1] * sh, at[1] + v[0] * sh + v[1] * ch, q[2] + up)))
        out[s] = (res[0], res[1], float(r[o + 3]))
    return out


def moved(feet: dict, d) -> dict:
    d = np.asarray(d, dtype=float)
    m = float(np.linalg.norm(d))
    d = d * (min(m, STRETCH_IN) / m) if m > 1e-6 else d
    return {s: (a + d, b + d, up) for s, (a, b, up) in feet.items()}


def _rear(base: dict) -> float:
    return min(0.5 * float(a[1] + b[1]) for a, b in ((base[s][0], base[s][1]) for s in "LR"))


def in_reach(feet: dict, base: dict) -> dict:
    """No boot further behind him than a hip allows (eased, so it never catches)."""
    out, rear = {}, _rear(base)
    for s, (a, b, up) in feet.items():
        back = rear - 0.5 * float(a[1] + b[1])
        if back > 0.0:
            d = np.array((0.0, back - BEHIND_IN * math.tanh(back / BEHIND_IN), 0.0))
            a, b = a + d, b + d
        out[s] = (a, b, up)
    return out


def lean_on(j: dict, feet: dict) -> dict:
    """One boot up: his weight is over the other."""
    dl, dr = feet["L"][2], feet["R"][2]
    if dl < 0.05 and dr < 0.05:
        return j
    j = dict(j)
    _shift(j, TRUNK, dx=0.42 * (dl - dr), dz=-0.16 * (dl + dr))
    return j
