"""WRC45: ropes against bodies. The strands are pushed by the skin of the men as they are drawn this frame, not by a
guess from where they stand: a back that leans on them bends each strand it touches, a man between them parts them.

About 600 points of each model's skin (no forearms or hands: they hold and hang over ropes) are tested, and only for
a man within reach of a side."""
from __future__ import annotations

import math

import numpy as np

from render3d import ring_spec as RS

R = 1.05                         # rope and tape
BAND = 2.7                       # a skin point this near a strand's height touches it
REACH = 52.0                     # hips further in than this: nothing of him gets to the ropes
SKIP = ("LeftForeArm", "RightForeArm", "LeftHand", "RightHand")
LEGS = {"L": ("LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase"), "R": ("RightUpLeg", "RightLeg", "RightFoot", "RightToeBase")}


def points(rig):
    """(rest points (n, 4), bones, weights, part 0 body / 1 left leg / 2 right leg) of the model's tested skin."""
    got = rig.__dict__.get("_rope_pts")
    if got is None:
        main = rig.bi[np.arange(len(rig.bi)), rig.bw.argmax(1)]
        ok = ~np.isin(main, [rig.idx[n] for n in SKIP if n in rig.idx])
        idx = np.flatnonzero(ok)
        _, first = np.unique(np.floor(rig.pos[idx] / 3.0).astype(int), axis=0, return_index=True)
        idx = idx[first]
        part = np.zeros(len(idx), int)
        for k, s in ((1, "L"), (2, "R")):
            part[np.isin(main[idx], [rig.idx[n] for n in LEGS[s]])] = k
        got = rig._rope_pts = (np.concatenate((rig.pos[idx], np.ones((len(idx), 1))), 1), rig.bi[idx].astype(int), rig.bw[idx], part)
    return got


def _place(item):
    a = float(item["facing"]) - math.pi * 0.5
    c, s = math.cos(a), math.sin(a)
    return np.array(((c, -s, 0.0), (s, c, 0.0), (0.0, 0.0, 1.0))), np.asarray(item["foot"], float)


def skin(rig, item):
    """The tested points in the world, as drawn."""
    foot = tuple(float(v) for v in item["foot"])
    had = item.get("_rope_skin")
    if had is not None:
        d = np.subtract(foot, had[0])
        return had[1] + d if d.any() else had[1]
    p, bi, bw, _part = points(rig)
    q = np.einsum("nk,nkij,nj->ni", bw, item["skin"][bi][:, :, :3], p)
    M, f = _place(item)
    V = q @ M.T + f
    item["_rope_skin"] = (foot, V)
    return V


_HELD: dict = {}                 # who -> (time, shift x, shift y): how far he is drawn in from where the match has him
FREE = 0.4                       # the part of their give the ropes stretch through freely
EASE = 0.028                     # seconds: a short pull is spread over a few frames, not one
IN_RATE, OUT_RATE = 260.0, 40.0  # inches a second it comes on, and goes


def _kept(d: float, give: float) -> float:
    """How far in the ropes draw a man whose skin is d inches out past them: they stretch freely at first, then tighten,
    and never give more than `give` (stopped dead at the end of it, a runner's head jolted)."""
    free = FREE * give
    if d <= free:
        return 0.0
    room = give - free
    return d - free - room * (1.0 - math.exp(-(d - free) / room))


def hold_in(items, now: float) -> None:
    """The match keeps a man's middle in the ring; thrown, pinned or lying across the ropes the rest of him could be a
    yard beyond them. He (and whoever has hold of him) is drawn as far in as the ropes would keep him."""
    from render3d.live_rig import get_live_rig
    need: dict = {}
    for it in items:
        if it.get("zone") != "in":
            continue
        key = it.get("pair") or it["who"]
        x, y = need.get(key, (0.0, 0.0))
        rig = get_live_rig(it["legend"])
        if near_sides(rig, it):
            V = skin(rig, it)
            z = V[:, 2] - RS.MAT_H
            at = (z > RS.ROPE_HEIGHTS[0] - RS.ROPE_SAG - BAND - 0.5) & (z < RS.ROPE_HEIGHTS[-1] + BAND)
            if at.any():
                m, P, g = RS.RING_HALF - R, V[at], it["give"]
                east, west, north, south = (_kept(float(d) - m, g) for d in (P[:, 0].max(), -P[:, 0].min(), P[:, 1].max(), -P[:, 1].min()))
                x = min(x, -east) if east > 0.0 and east >= west else max(x, west) if west > 0.0 else x
                y = min(y, -north) if north > 0.0 and north >= south else max(y, south) if south > 0.0 else y
        need[key] = (x, y)
    for it in items:
        k = it.get("who")
        if k is None:
            continue
        f = it["foot"]
        t0, sx, sy = _HELD.get(k, (now, 0.0, 0.0))
        dt = now - t0
        wx, wy = need.get(it.get("pair") or k, (0.0, 0.0)) if it.get("zone") == "in" else (0.0, 0.0)
        if not 0.0 <= dt <= 0.25:
            sx, sy, dt = wx, wy, 0.0
        gx, gy = wx - sx, wy - sy
        far = math.hypot(gx, gy)
        if far > 0.0:
            rate = IN_RATE if math.hypot(wx, wy) > math.hypot(sx, sy) else OUT_RATE
            u = min(1.0 if far < 0.2 else 1.0 - math.exp(-dt / EASE), rate * dt / far)
            sx, sy = sx + gx * u, sy + gy * u
        if sx or sy:
            _HELD[k] = (now, sx, sy)
            it["foot"] = (f[0] + sx, f[1] + sy, f[2])
        else:
            _HELD.pop(k, None)
            if wx or wy:
                _HELD[k] = (now, sx, sy)


def near_sides(rig, item) -> list:
    """[(side, his hips' distance beyond it)] for the sides he can touch."""
    h = rig.idx["Hips"]
    M, f = _place(item)
    p = M @ (item["skin"][h] @ (rig.A @ rig.rest[h])[:, 3])[:3] + f
    if p[2] < 4.0 and not item.get("gap"):
        return []
    d = (-p[1] - RS.RING_HALF, p[0] - RS.RING_HALF, p[1] - RS.RING_HALF, -p[0] - RS.RING_HALF)
    return [(i, d[i]) for i in range(4) if -REACH < d[i] < 40.0 and max(d[j] for j in range(4) if j != i) < 20.0]


def _along(side, V):
    H, x, y = RS.RING_HALF, V[:, 0], V[:, 1]
    return ((x + H, y + H, H - x, H - y)[side]) / (2 * H), (-y - H, x - H, y - H, -x - H)[side]


def collide(ropes, items) -> float:
    """Bend the strands round everybody. Returns how much further (in) a strand would have had to give than it can."""
    from render3d.live_rig import get_live_rig
    worst, parted = 0.0, set()
    n = len(ropes._t)
    for it in items or ():
        if it.get("no_ropes"):
            continue
        rig = get_live_rig(it["legend"])
        sides = near_sides(rig, it)
        if not sides:
            continue
        V, part, gap = skin(rig, it), points(rig)[3], it.get("gap", "")
        for side, hip_d in sides:
            a, d = _along(side, V)
            z = V[:, 2]
            use = (a > 0.01) & (a < 0.99) & (np.abs(d) < 44.0) & (z > RS.MAT_H + 4.0) & (z < RS.MAT_H + 74.0)
            if not use.any():
                continue
            a_, d_, z_, p_ = a[use], d[use], z[use], part[use]
            lo = np.minimum((a_ * (n - 1)).astype(int), n - 2)
            home = -1.0 if hip_d < 0.0 or it.get("zone") == "in" else 1.0      # the side of the ropes he belongs to
            sgn, over = np.full(len(a_), -home), np.zeros(len(a_), bool)
            if gap:
                over[:] = True
                for k, s in ((1, "L"), (2, "R")):
                    m = p_ == k
                    leg = part == k
                    if gap == "between" and m.any() and z[leg].min() < RS.MAT_H + 12.0:       # he stands on it: the rope is beside it
                        over[m] = False
                        foot = leg & (z < z[leg].min() + 5.0)
                        sgn[m] = -1.0 if d[foot].mean() > 0.0 else 1.0
            for k in range(len(RS.ROPE_HEIGHTS)):
                pts = ropes.strand_points(side, k)
                rz = np.interp(a_, ropes._t, pts[:, 2])
                rd = np.interp(a_, ropes._t, ropes.disp[side, k])
                hit = ~over & (np.abs(z_ - rz) < BAND)
                for sg in (1.0, -1.0):
                    m = hit & (sgn == sg)
                    if gap and sg == -1.0:
                        m &= d_ < 12.0
                    if m.any():
                        worst = max(worst, _push(ropes.disp[side, k], ropes.vel[side, k], lo[m], sg * d_[m] + R, sg))
                if gap:
                    parted.add(side)
                    m = over & (np.abs(d_ - rd) < 3.2)
                    up = 1.0 if (gap == "under" or k == 2) else -1.0
                    m &= (z_ > rz - 24.0) if up > 0 else (z_ < rz + 6.0)
                    if m.any():
                        rest = RS.MAT_H + RS.ROPE_HEIGHTS[k] - np.interp(a_[m], ropes._t, ropes._sag)
                        worst = max(worst, _push(ropes.disp_z[side, k], ropes.vel_z[side, k], lo[m], up * (z_[m] - rest) + R + 0.4, up))
    if parted:
        _keep_order(ropes, parted)
    if items:
        ropes.disp[..., 0] = ropes.disp[..., -1] = ropes.disp_z[..., 0] = ropes.disp_z[..., -1] = 0.0
    return worst


def _keep_order(ropes, sides) -> None:
    """A strand pushed onto its neighbour takes it along: they never pass through each other."""
    H = RS.ROPE_HEIGHTS
    for side in sides:
        dz, dv = ropes.disp_z[side], ropes.vel_z[side]
        for k in range(len(H) - 1):
            lap = 2.0 * R - (H[k + 1] - H[k] + dz[k + 1] - dz[k])
            m = lap > 0.0
            if m.any():
                down = m & (-dz[k + 1] > dz[k])                             # the upper one was pushed down onto it
                up = m & ~down
                dz[k][down] -= lap[down]
                dz[k + 1][up] += lap[up]
                dv[k][down] = np.minimum(dv[k][down], 0.0)
                dv[k + 1][up] = np.maximum(dv[k + 1][up], 0.0)


def _push(disp, vel, lo, need, sign) -> float:
    """What touches a taut rope holds it; between the points it touches, and on to the posts, it runs straight."""
    from render3d.ropes import MAX_DEFLECT_Z as cap
    n = len(disp)
    want = np.full(n, -1e9)
    np.maximum.at(want, lo, need)
    np.maximum.at(want, lo + 1, need)
    past = float(want.max()) - cap
    held = [(0, 0.0)] + [(int(i), min(cap, float(want[i]))) for i in np.flatnonzero(want > 0.0) if 0 < i < n - 1] + [(n - 1, 0.0)]
    if len(held) > 2:
        hull = []
        for q in held:
            while len(hull) > 1 and (hull[-1][1] - hull[-2][1]) * (q[0] - hull[-2][0]) <= (q[1] - hull[-2][1]) * (hull[-1][0] - hull[-2][0]):
                hull.pop()
            hull.append(q)
        want = np.maximum(want, np.interp(np.arange(n), [h[0] for h in hull], [h[1] for h in hull]))
    want = np.minimum(want, cap)
    now = disp * sign
    m = want > now
    disp[m] = want[m] * sign
    vel[m] = sign * np.maximum(0.0, vel[m] * sign)
    return max(0.0, past)
