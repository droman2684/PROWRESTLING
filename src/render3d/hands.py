"""WRC44.1: hands that close like hands.

The wrestlers' models have no finger bones: each hand is one stiff piece of 330-730 triangles. This finds the
four fingers and the thumb on the model itself, rounds the hand's mesh, and works out two poses of it, half
closed and a fist, by bending every finger at its own three joints. The GPU goes from open through half closed
to the fist (live_rig.VS); a straight line from open to fist would drag the fingertips through the palm.

Only what is drawn is refined. `LiveRig.pos` and everything measured on it stays as it is.
"""
from __future__ import annotations

import itertools
import math
import os
import threading
import zlib

import numpy as np

REFINE_IN = (0.80, 0.46, 0.34)      # an edge longer than this is halved, one pass each (inches, on a 72 in man)
CURL = (82.0, 100.0, 62.0)          # a fist's knuckle, middle and end joints, degrees
JOINT_AT = (0.0, 0.47, 0.76)        # where they are along the finger, knuckle to tip
THUMB_OUT = 0.30                    # how far out of the palm the fist's front is, of a finger's length
JOINT_W = 0.17                      # how much of the finger's length each bend takes
TORN_MAX = 80                       # triangles stretched beyond reason before the thumb is held back
TARGETS = (0.5, 1.0)                # the two poses the GPU blends through


def _smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def _unit(v):
    return v / max(1e-9, float(np.linalg.norm(v)))


def weld(pos: np.ndarray) -> np.ndarray:
    """An id per vertex: the same for all copies of one point (the meshes are stored a triangle at a time)."""
    _, ids = np.unique(np.round(pos * 500.0).astype(np.int64), axis=0, return_inverse=True)
    return ids.reshape(-1)


def _sum_by(ids, v):
    n = int(ids.max()) + 1
    return np.stack([np.bincount(ids, v[:, k], n) for k in range(v.shape[1])], 1)


def welded_normals(pos, ids) -> np.ndarray:
    """Smooth normals from the shape itself, weighted by area."""
    t = pos.reshape(-1, 3, 3)
    fn = np.repeat(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), 3, 0)
    s = _sum_by(ids, fn)[ids]
    return s / np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-12)


# ---- a rounder mesh ------------------------------------------------------------------------------------
# corners 0 1 2 and edge middles 3 (01) 4 (12) 5 (20); by which edges are halved
_SPLIT = {0: ((0, 1, 2),), 1: ((0, 3, 2), (3, 1, 2)), 2: ((0, 1, 4), (0, 4, 2)), 4: ((0, 1, 5), (5, 1, 2)),
          3: ((3, 1, 4), (0, 3, 4), (0, 4, 2)), 6: ((4, 2, 5), (0, 1, 4), (0, 4, 5)),
          5: ((0, 3, 5), (3, 1, 2), (3, 2, 5)), 7: ((0, 3, 5), (3, 1, 4), (5, 4, 2), (3, 4, 5))}


def refine(mesh: dict, pick: np.ndarray, longest: float) -> dict:
    """Halve the edges of the picked triangles that are longer than `longest`. Both sides of an edge get the
    same middle point, so there are no cracks; it is lifted onto the curve the normals describe."""
    pos = mesh["pos"]
    ids = weld(pos)
    wn = _sum_by(ids, mesh["nrm"])[ids]
    wn = wn / np.maximum(np.linalg.norm(wn, axis=1, keepdims=True), 1e-9)
    tri = np.arange(len(pos)).reshape(-1, 3)
    a, b = tri[:, (0, 1, 2)].reshape(-1), tri[:, (1, 2, 0)].reshape(-1)
    lo, hi = np.minimum(ids[a], ids[b]), np.maximum(ids[a], ids[b])
    key = lo.astype(np.int64) * (int(ids.max()) + 1) + hi
    long_ = np.linalg.norm(pos[a] - pos[b], axis=1) > longest
    cut = np.isin(key, np.unique(key[long_ & np.repeat(pick, 3)])).reshape(-1, 3)
    code = cut @ np.array((1, 2, 4))
    if not code.any():
        return mesh
    va, vb = a.reshape(-1, 3), b.reshape(-1, 3)
    # the same way round from both sides, or the last bit of the sum may differ
    swap = ids[va] > ids[vb]
    va, vb = np.where(swap, vb, va), np.where(swap, va, vb)
    out = {k: [] for k in mesh}
    for c, tris in _SPLIT.items():
        rows = np.nonzero(code == c)[0]
        if not len(rows):
            continue
        for k, v in mesh.items():
            six = [v[tri[rows, i]] for i in range(3)]
            for e in range(3):
                x, y = v[va[rows, e]], v[vb[rows, e]]
                mid = (x + y) * 0.5
                if k == "pos":
                    nx, ny, d = wn[va[rows, e]], wn[vb[rows, e]], y - x
                    lift = (np.einsum("ij,ij->i", d, ny)[:, None] * ny
                            - np.einsum("ij,ij->i", d, nx)[:, None] * nx) * 0.125
                    ln = np.linalg.norm(lift, axis=1, keepdims=True)
                    mid = mid + lift * np.minimum(1.0, 0.12 * np.linalg.norm(d, axis=1, keepdims=True)
                                                  / np.maximum(ln, 1e-9))
                elif k == "nrm":
                    mid = mid / np.maximum(np.linalg.norm(mid, axis=1, keepdims=True), 1e-9)
                six.append(mid)
            six = np.stack(six, 1)
            out[k].append(six[:, np.asarray(tris).reshape(-1)].reshape((-1,) + v.shape[1:]))
    return {k: np.concatenate(v) for k, v in out.items()}


# ---- finding the fingers -------------------------------------------------------------------------------
def _facing(n):
    """The way each triangle faces, from its corners' normals."""
    v = n.reshape(-1, 3, 3).mean(1)
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)


def _centreline(q, t0, n=9):
    """The line down the middle of a finger: points from its root to its tip, evenly spaced."""
    ax = _unit(q[q[:, 0] > np.percentile(q[:, 0], 88)].mean(0) - q[q[:, 0] < t0 + 0.25 * np.ptp(q[:, 0])].mean(0))
    s = q @ ax
    lo, hi = float(s.min()), float(s.max())
    mids = []
    for x in np.linspace(lo, hi, n):
        w = np.exp(-((s - x) / (0.13 * (hi - lo))) ** 2)
        m = (q * w[:, None]).sum(0) / w.sum()
        mids.append(m + ax * (x - m @ ax))
    return np.array(mids)


class Hand:
    """One hand in its own frame: along (wrist to fingertips), across (toward the thumb), palm (out of it)."""

    def __init__(self, rig, pre: str, pos: np.ndarray, share: np.ndarray, out: np.ndarray):
        head = lambda nm: (rig.A @ rig.rest[rig.idx[nm]])[:3, 3]
        self.ok = False
        self.thumb_far = 1.0            # how much of the way his thumb can go before its skin tears
        self.wrist = head(pre + "Hand")
        d = _unit(self.wrist - head(pre + "ForeArm"))
        m = np.repeat(share.reshape(-1, 3).min(1) >= 0.5, 3)
        if m.sum() < 60:
            return
        q = pos[m] - self.wrist
        side = q - np.outer(q @ d, d)
        _, ev = np.linalg.eigh(np.cov(side.T))
        wide, thin = ev[:, 2], ev[:, 1]
        fwd = head("LeftToeBase") - head("LeftFoot")
        fwd[2] = 0.0
        mid = head("Hips") - self.wrist
        thin = thin if float(thin @ (mid - d * (mid @ d))) > 0.0 else -thin       # palms face the body
        wide = wide if float(wide @ fwd) > 0.0 else -wide                         # thumbs forward
        self.B = np.column_stack((d, wide, thin))
        q = q @ self.B
        self.L = float(np.percentile(q[:, 0], 99.8))
        self._find(q, _facing(out[m] @ self.B))

    def _find(self, q, nt):
        """The four fingers as four lines side by side, and the thumb as what sticks out beside them. (In many
        of the models neighbouring fingers touch, so they can't be told apart by what is joined to what.) A
        finger's skin moved inward by its radius falls onto the finger's middle line: that tells them apart.
        nt: which way each triangle faces."""
        L = self.L
        t = q.reshape(-1, 3, 3)
        area = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) + 1e-9
        c = t.mean(1)
        tips = c[c[:, 0] > 0.82 * L]
        hi = float(np.percentile(tips[:, 1], 98))
        fin = (c[:, 0] > 0.60 * L) & ~((c[:, 1] > hi + 0.02 * L) & (c[:, 0] < 0.80 * L))
        if fin.sum() < 40:
            return
        self.web = 0.60 * L
        c, area, nt = c[fin], area[fin], nt[fin]
        self.ax = _unit(c[c[:, 0] > 0.85 * L].mean(0) - c[c[:, 0] < 0.68 * L].mean(0))
        self.ax = _unit(self.ax * np.array((1.0, 0.0, 1.0)))
        u, w = c @ self.ax, c[:, 1]
        u0 = float(np.median(u))
        tried = [(self._four_lines(u - u0, w - r * nt[:, 1], area), r) for r in np.linspace(0.045, 0.08, 6) * L]
        (cost, ab), self.r = min(tried, key=lambda x: x[0][0])
        c = c - self.r * nt
        w = c[:, 1]
        k = np.argmin(np.abs(w[:, None] - (ab[:, 0] + np.outer(u - u0, ab[:, 1]))), 1)
        self.fingers = []
        for j in range(4):
            g = c[k == j]
            if len(g) < 6:
                return
            ln = _centreline(g, self.web)
            r = self.r
            dirn = _unit(ln[2] - ln[0])
            back = 0.36 * float(np.linalg.norm(ln[-1] - ln[0]))              # the knuckle lies behind the web
            root = ln[0] - np.array((1.0, dirn[1] * 0.4, 0.0)) * back
            self.fingers.append((np.vstack((root, ln)), r))
        idx_line, idx_r = self.fingers[0]
        edge = float(idx_line[1, 1] + idx_r)
        self.thumb = None
        # what lies clear of the index finger, on its outer side
        a_, d_ = idx_line[:-1], np.diff(idx_line, axis=0)
        f_ = np.clip(((q[:, None] - a_[None]) * d_[None]).sum(2) / (d_ * d_).sum(1)[None], 0.0, 1.0)
        near = a_[None] + f_[:, :, None] * d_[None] - q[:, None]
        dist = np.linalg.norm(near, axis=2)
        j = np.argmin(dist, 1)
        out = -near[np.arange(len(q)), j, 1]
        far = (dist.min(1) > 1.6 * idx_r) & (out > 0.8 * idx_r) & (q[:, 0] < 0.86 * L) & (q[:, 0] > 0.25 * L)
        if far.sum() > 30:
            th = q[far]
            rise = th @ np.array((0.60, 0.80, 0.0))                          # the tip is up and out
            top = float(rise.max())
            end, low = th[rise > top - 0.07 * L], th[np.abs(rise - (top - 0.16 * L)) < 0.03 * L]
            tip = end.mean(0)
            r = float(np.clip(np.percentile(np.linalg.norm(end - tip, axis=1), 60), 0.9 * idx_r, 1.4 * idx_r))
            way = _unit(tip - low.mean(0)) if len(low) > 5 else np.array((0.8, 0.5, 0.3))
            way = _unit(np.maximum(way, (0.55, 0.0, -0.2)))
            root = tip - way * (tip[0] - 0.20 * L) / way[0]
            root = 0.5 * (root + np.array((0.20 * L, 0.45 * edge, tip[2] * 0.45)))
            self.thumb = (root, tip, r)
        self.edge = edge
        self.ok = True

    def _four_lines(self, u, w, area):
        """Four slanted lines (place, slant), thumb side first, that the fingers' surface lies closest to. Tried
        from every way of spreading them, for one start often takes two fingers for one."""
        clear = u > np.percentile(u, 22)                                    # above the webs
        pick = np.nonzero(clear)[0]
        pick = pick[np.linspace(0, len(pick) - 1, min(500, len(pick))).astype(int)]
        x, y, g = u[pick], w[pick], area[pick] / area[pick].sum()
        spots = np.linspace(np.percentile(y, 98), np.percentile(y, 2), 9)
        ab = np.array([[(spots[i], 0.0) for i in c] for c in itertools.combinations(range(9), 4)])
        ridge = 0.03 * self.L ** 2
        for _ in range(14):
            d = np.abs(y - (ab[:, :, :1] + ab[:, :, 1:] * x))               # start, line, point
            own = (d == d.min(1, keepdims=True)) * g
            n = own.sum(2) + 1e-9
            sx, sy = (own * x).sum(2), (own * y).sum(2)
            sxx, sxy = (own * x * x).sum(2) + ridge * n, (own * x * y).sum(2)
            slant = (sxy - sx * sy / n) / np.maximum(sxx - sx * sx / n, 1e-9)
            ab = np.stack(((sy - slant * sx) / n, slant), 2)
        cost = (d.min(1) ** 2 * g).sum(1)
        i = int(np.argmin(cost))
        return float(cost[i]), ab[i][np.argsort(-ab[i][:, 0])]

    def _line_dist(self, q):
        """How far each point is from each finger's line."""
        out = []
        for ln, _r in self.fingers:
            a, d = ln[1:-1], np.diff(ln[1:], axis=0)
            f = np.clip(((q[:, None] - a[None]) * d[None]).sum(2) / np.maximum((d * d).sum(1), 1e-9)[None], 0.0, None)
            f[:, :-1] = np.minimum(f[:, :-1], 1.0)
            out.append(np.linalg.norm(q[:, None] - a[None] - f[:, :, None] * d[None], axis=2).min(1))
        return np.stack(out, 1)

    def which_finger(self, q, ids, out):
        """The finger each triangle is on beyond the web (one label for its three corners), -1 for the palm and
        the thumb. By triangle, so that fingers that touch come apart when they bend and pull no skin across."""
        c = q.reshape(-1, 3, 3).mean(1)
        d = self._line_dist(c - self.r * _facing(out))
        thumb = (c[:, 1] > self.edge + 0.02 * self.L) & (c[:, 0] < 0.80 * self.L) & (d.min(1) > 0.8 * self.r)
        if self.thumb is not None:
            base, tip, r = self.thumb
            ax = _unit(tip - base)
            rel = c - base
            off = np.linalg.norm(rel - np.outer(rel @ ax, ax), axis=1)
            thumb |= (off < 1.25 * r) & (d.min(1) > 0.8 * self.r) & (c[:, 0] < tip[0] + r)
        far = (c[:, 0] > self.web) & ~thumb
        vote = np.exp(-(d / (0.6 * self.fingers[1][1])) ** 2) + 1e-6
        vote = vote / vote.sum(1, keepdims=True) * far[:, None]
        own, t = vote.copy(), ids.reshape(-1, 3)
        n = int(ids.max()) + 1
        for _ in range(6):                                          # what its neighbours are counts too
            at = np.stack([np.bincount(t.reshape(-1), np.repeat(vote[:, k], 3), n) for k in range(4)], 1)
            nb = at[t].sum(1)
            vote = (own + nb / np.maximum(nb.sum(1, keepdims=True), 1e-9)) * far[:, None] * 0.5
        return np.repeat(np.where(far, np.argmax(vote, 1), -1), 3)

    # ---- closing it ------------------------------------------------------------------------------------
    def _finger(self, k, q, f):
        """All the points q as if they belonged to finger k, closed by f."""
        line, r = self.fingers[k]
        seg = np.diff(line, axis=0)
        ln = np.linalg.norm(seg, axis=1)
        s_at = np.concatenate(((0.0,), np.cumsum(ln)))
        n = 48
        ss = np.linspace(0.0, s_at[-1], n)
        c = np.stack([np.interp(ss, s_at, line[:, j]) for j in range(3)], 1)
        ker = np.exp(-(np.arange(-6, 7) / 3.0) ** 2)
        pad = np.vstack((c[:1] + (c[:1] - c[1:7][::-1]), c, c[-1:] + (c[-1:] - c[-7:-1][::-1])))
        c = np.stack([np.convolve(pad[:, j], ker / ker.sum(), "valid") for j in range(3)], 1)
        tan = np.gradient(c, axis=0)
        rest = np.unwrap(np.arctan2(tan[:, 2], tan[:, 0]))                 # how far it is bent already
        rest = rest - rest[0] * 0.0
        # each point: its place along the line, and how far off it
        d2 = ((q[:, None, (0, 2)] - c[None, :, (0, 2)]) ** 2).sum(2) + 0.15 * (q[:, None, 1] - c[None, :, 1]) ** 2
        i = np.argmin(d2, 1)
        tv = np.stack((np.cos(rest), np.sin(rest)), 1)
        off = q[:, (0, 2)] - c[i][:, (0, 2)]
        ds = np.einsum("ij,ij->i", off, tv[i])
        s = ss[i] + ds
        h = off[:, 1] * tv[i, 0] - off[:, 0] * tv[i, 1]                    # toward the inside of the bend
        S = s_at[-1]
        want = np.zeros(n)
        for at, w0, deg in zip(JOINT_AT, (1.35, 1.0, 1.0), CURL):
            w = JOINT_W * w0 * S
            mid = at * S + (0.5 * w if at == 0.0 else 0.0)
            want += math.radians(deg) * _smooth((ss - mid) / w + 0.5)
        ang = rest + (np.maximum(want, rest) - rest) * f
        ang[0] = rest[0]
        step = ss[1] - ss[0]
        am = 0.5 * (ang[1:] + ang[:-1])
        nc = np.vstack(((0.0, 0.0), np.cumsum(np.stack((np.cos(am), np.sin(am)), 1) * step, 0))) + c[0, (0, 2)]
        sc = np.clip(s, 0.0, S)
        a = np.interp(sc, ss, ang)
        x, z = np.interp(sc, ss, nc[:, 0]), np.interp(sc, ss, nc[:, 1])
        over = s - sc
        # the inside of a bend is squeezed, never turned inside out
        h = np.where(h > 0.0, h * (1.0 - 0.22 * f * _smooth(s / (0.2 * S))), h)
        out = q.copy()
        out[:, 0] = x + np.cos(a) * over - np.sin(a) * h
        out[:, 2] = z + np.sin(a) * over + np.cos(a) * h
        # the spread closes: the finger lies straight in front of its knuckle, against its neighbours
        cy = np.interp(sc, ss, c[:, 1])
        out[:, 1] = q[:, 1] + (self.slot[k] - cy) * _smooth(s / (0.5 * S)) * f
        out[s <= 0.0] = q[s <= 0.0]
        return out

    def closed(self, q: np.ndarray, f: float, comp: np.ndarray) -> np.ndarray:
        """Points q (hand frame) with the hand closed by f. comp: the finger a point is surely on, or -1."""
        w0 = np.array([ln[0, 1] for ln, _r in self.fingers])
        r = float(np.mean([r for _l, r in self.fingers]))
        gap = np.abs(np.diff(w0)).mean()
        gap = min(gap, 2.12 * r)
        self.slot = w0.mean() + (np.arange(4) - 1.5) * -gap
        # between knuckle and web a point is shared by the nearest fingers
        lat = np.exp(-((q[:, 1:2] - w0[None]) / (0.55 * gap)) ** 2) + 1e-9
        lat /= lat.sum(1, keepdims=True)
        own = np.zeros_like(lat)
        own[np.arange(len(q)), np.maximum(comp, 0)] = 1.0
        # ... and little by little each finger's alone, so that the skin between them doesn't crack open
        k = (_smooth((q[:, 0] - self.web) / (0.12 * self.L)) * (comp >= 0))[:, None]
        W = own * k + lat * (1.0 - k)
        curl = sum(self._finger(k, q, f) * W[:, k:k + 1] for k in range(4))
        if self.thumb is None:
            return curl
        base, tip, rt = self.thumb
        ax = tip - base
        lt = float(np.linalg.norm(ax))
        ax = ax / lt
        rel = q - base
        s = np.clip(rel @ ax, 0.0, None)
        dist = np.linalg.norm(rel - np.outer(s, ax), axis=1)
        on = (1.0 - _smooth((dist / rt - 1.3) / 1.0)) * (comp < 0)
        on = np.maximum(on, _smooth((q[:, 1] - self.edge) / (0.6 * rt)) * (dist < 2.2 * rt) * (comp < 0))
        on = on * _smooth((s / lt - 0.05) / 0.45)
        # where its tip goes: across the first two fingers' middle bones
        line, r0 = self.fingers[0]
        S = float(np.linalg.norm(np.diff(line, axis=0), axis=1).sum())
        goal = np.array((line[0, 0] - 0.02 * S, self.slot[0], line[0, 2] + THUMB_OUT * S + rt))
        # as far across them as its length takes it, a little bent
        room = (0.95 * lt) ** 2 - (goal[0] - base[0]) ** 2 - (goal[2] - base[2]) ** 2
        goal[1] = np.clip(base[1] - math.sqrt(max(0.0, room)), self.slot[2], self.slot[0] + 0.5 * r0)
        g = (goal - base) * min(1.0, 0.985 * lt / float(np.linalg.norm(goal - base)))
        levels = np.linspace(0.0, f * self.thumb_far, 7)
        poses = np.stack([q] + [self._thumb(rel, s, ax, lt, g, v) + base for v in levels[1:]])
        x = on * (len(levels) - 1)
        i = np.minimum(x.astype(int), len(levels) - 2)
        r_ = np.arange(len(q))
        th = poses[i, r_] + (poses[i + 1, r_] - poses[i, r_]) * (x - i)[:, None]
        k = _smooth(on * 2.0)[:, None]
        return curl * (1.0 - k) + th * k

    @staticmethod
    def _thumb(rel, s, ax, lt, g, f):
        """The thumb laid along an arc that ends f of the way to its place on the fingers (g, from its root)."""
        reach = float(np.linalg.norm(g))
        far = _unit(ax * (1.0 - f) + g / reach * f) * (lt + (reach - lt) * f)
        ch = float(np.linalg.norm(far))
        cd = far / ch
        # the arc's half angle, from sin(x)/x = chord / length
        x = math.sqrt(max(0.0, 6.0 * (1.0 - min(1.0, ch / lt))))
        for _ in range(4):
            if x > 1e-4:
                x -= (math.sin(x) / x - ch / lt) / ((x * math.cos(x) - math.sin(x)) / (x * x))
        bulge = np.array((0.0, 1.0, 0.5))
        bulge = _unit(bulge - cd * float(bulge @ cd))
        a = x * (1.0 - 2.0 * np.clip(s / lt, 0.0, 1.0))                      # the way it points, from the chord
        tan = np.outer(np.cos(a), cd) + np.outer(np.sin(a), bulge)
        if x > 1e-3:
            R = lt / (2.0 * x)
            C = np.outer(R * (math.sin(x) - np.sin(a)), cd) + np.outer(R * (np.cos(a) - math.cos(x)), bulge)
        else:
            C = np.outer(np.clip(s, 0.0, lt), cd)
        C = C + tan * np.maximum(s - lt, 0.0)[:, None]
        off = rel - np.outer(s, ax)
        ax_ = np.broadcast_to(ax, tan.shape)
        v = np.cross(ax_, tan)
        c = np.einsum("ij,ij->i", ax_, tan)[:, None]
        return C + off * c + np.cross(v, off) + v * (np.einsum("ij,ij->i", v, off)[:, None] / (1.0 + c))


def build(rig, lin: np.ndarray) -> dict:
    """What the GPU draws for this man: his mesh with the hands refined, plus for each vertex the way to the
    half-closed hand and to the fist (offsets and normals) and which hand it is (0 none, 1 left, 2 right)."""
    n, nb = len(rig.pos), len(rig.names)
    W = np.zeros((n, nb), np.float32)
    for k in range(4):
        np.add.at(W, (np.arange(n), rig.bi[:, k]), rig.bw[:, k])
    mesh = {"pos": rig.pos.astype(np.float64), "nrm": rig.nrm.astype(np.float64), "uv": rig.uv.astype(np.float64),
            "W": W, "ao": rig.ao[:, None], "dangle": rig.dangle[:, None], "dch": rig.dangle_ch[:, None],
            "lin": np.asarray(lin)[:, None]}
    sides = [(c, p) for c, p in ((1.0, "Left"), (2.0, "Right")) if p + "Hand" in rig.idx and p + "ForeArm" in rig.idx]
    if not all(k in rig.idx for k in ("LeftToeBase", "LeftFoot", "Hips")):
        sides = []
    hb = [rig.idx[p + "Hand"] for _c, p in sides]
    # only the triangles about the hands are worked on
    near = W[:, hb].sum(1).reshape(-1, 3).max(1) > 0.02 if hb else np.zeros(n // 3, bool)
    grow = np.isin(weld(rig.pos), np.unique(weld(rig.pos)[np.repeat(near, 3)])).reshape(-1, 3).any(1)
    pick = np.repeat(grow, 3)
    rest = {k: v[~pick] for k, v in mesh.items()}
    part = {k: v[pick] for k, v in mesh.items()}
    size = rig.height / 72.0
    if hb and pick.any():
        for ln in REFINE_IN:
            sel = part["W"][:, hb].sum(1).reshape(-1, 3).min(1) > 0.30
            part = refine(part, sel, ln * size)
    m = len(part["pos"])
    D = np.zeros((m, 2, 3))
    N = np.repeat(part["nrm"][:, None], 2, 1)
    ch = np.zeros(m)
    apart = np.zeros(m, np.int64)                                   # which finger, for the fist's shading
    if hb and m:
        ids = weld(part["pos"])
        out_n = welded_normals(part["pos"], ids)
        out_n = out_n * np.where(np.einsum("ij,ij->i", out_n, part["nrm"]) < 0.0, -1.0, 1.0)[:, None]
        for (c, pre), b in zip(sides, hb):
            share = part["W"][:, b]
            ch[share > 0.0] = c
            hand = Hand(rig, pre, part["pos"], share, out_n)
            if not hand.ok:
                continue
            q = (part["pos"] - hand.wrist) @ hand.B
            on = np.nonzero(((share > 0.0) & (q[:, 0] < 1.2 * hand.L)).reshape(-1, 3).any(1).repeat(3))[0]
            whole = np.nonzero((share.reshape(-1, 3).max(1) > 0.0).repeat(3))[0]
            comp = np.full(m, -1)
            comp[whole] = hand.which_finger(q[whole], ids[whole], (out_n @ hand.B)[whole])
            apart[whole] = comp[whole] + 1
            keep = _smooth(q[on, 0] / (0.18 * hand.L))[:, None]
            if hand.thumb is not None and len(on) % 3 == 0:
                def torn():
                    a = hand.closed(q[on], 1.0, comp[on]).reshape(-1, 3, 3)
                    b = q[on].reshape(-1, 3, 3)
                    far_, was = (np.linalg.norm(x - np.roll(x, 1, 1), axis=2) for x in (a, b))
                    return int(((far_ > 0.45 * size) & (far_ > 2.4 * was)).any(1).sum())
                hand.thumb_far = 0.0
                without = torn()                      # the knuckles stretch some whatever the thumb does
                for hand.thumb_far in (1.0, 0.85, 0.7, 0.55, 0.4, 0.25):
                    if torn() - without <= TORN_MAX:
                        break
            for j, f in enumerate(TARGETS):
                D[on, j] = ((hand.closed(q[on], f, comp[on]) - q[on]) * keep) @ hand.B.T
        # loose bits of glove caught between thumb and palm: they shrink away as the hand closes
        tri = part["pos"].reshape(-1, 3, 3)
        was = np.linalg.norm(tri - np.roll(tri, 1, 1), axis=2)
        end = tri + D[:, 1].reshape(-1, 3, 3)
        far_ = np.linalg.norm(end - np.roll(end, 1, 1), axis=2)
        for t in np.nonzero(((far_ > 1.7 * size) & (far_ > 4.5 * was)).any(1))[0]:
            for j in range(2):
                p = tri[t] + D[3 * t:3 * t + 3, j]
                D[3 * t:3 * t + 3, j] = p[int(np.argmin(np.linalg.norm(D[3 * t:3 * t + 3, 1], axis=1)))] - tri[t]
        loose = np.unique(ids * 5 + apart, return_inverse=True)[1].reshape(-1)
        base_n = welded_normals(part["pos"], loose)
        for j in range(2):
            moved = np.linalg.norm(D[:, j], axis=1)
            nn = welded_normals(part["pos"] + D[:, j], loose)
            # his own normals, turned as the shape turned: his detail map was made to go with them
            x = np.cross(base_n, nn)
            c = np.einsum("ij,ij->i", base_n, nn)[:, None]
            v = part["nrm"] * c + np.cross(x, part["nrm"]) + x * (np.einsum("ij,ij->i", x, part["nrm"])[:, None]
                                                                  / np.maximum(1.0 + c, 0.05))
            v = np.where(moved[:, None] > 1e-6, v, part["nrm"])
            N[:, j] = v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)
    out = {k: np.concatenate((rest[k], part[k])) for k in mesh}
    r = len(rest["pos"])
    zero = np.zeros((r, 3))
    top = np.argsort(-out["W"], axis=1, kind="stable")[:, :4]
    bw = np.take_along_axis(out["W"], top, 1)
    # the untouched part keeps its own order of bones
    ob, ow = rig.bi[~pick], rig.bw[~pick]
    top[:r], bw[:r] = ob, ow
    bw[r:] /= np.maximum(bw[r:].sum(1, keepdims=True), 1e-6)
    return {"pos": out["pos"], "nrm": out["nrm"], "uv": out["uv"], "bi": top, "bw": bw, "ao": out["ao"],
            "dangle": out["dangle"], "dch": out["dch"], "lin": out["lin"],
            "half": np.vstack((zero, D[:, 0])), "fist": np.vstack((zero, D[:, 1])),
            "n_half": np.vstack((rest["nrm"], N[:, 0])), "n_fist": np.vstack((rest["nrm"], N[:, 1])),
            "fch": np.concatenate((np.zeros(r), ch))}


def interleaved(b: dict) -> np.ndarray:
    """One float32 row per vertex: pos nrm uv bi bw ao dangle dch half fch lin fist n_half n_fist."""
    col = lambda v: np.asarray(v, np.float32).reshape(len(b["pos"]), -1)
    return np.ascontiguousarray(np.hstack([col(b[k]) for k in ("pos", "nrm", "uv", "bi", "bw", "ao", "dangle", "dch", "half",
                                                              "fch", "lin", "fist", "n_half", "n_fist")]))


ROW = 33                            # floats per vertex in interleaved()
VERSION = 1                         # of the shapes above: raise it when they change


def drawn(rig, cache_dir, name: str) -> tuple[np.ndarray, np.ndarray]:
    """(vertices, triangle corners) for the GPU, each vertex once. Worked out once per man (2 s) and kept in the
    cache; the key is what goes in, not the file's date, so an installed copy is as good as the original."""
    lin = rig.linear_skin()
    key = np.array([VERSION, len(rig.pos), rig.height * 1000.0] + [zlib.crc32(np.ascontiguousarray(a).tobytes()) for a in (
        rig.pos, rig.nrm, rig.uv, rig.bi, rig.bw, rig.ao, rig.dangle, rig.dangle_ch, lin)], dtype=np.int64)
    path = cache_dir / f"{name}_derived_hands.npz"
    try:
        with np.load(path) as d:
            if np.array_equal(d["key"], key):
                return d["v"], d["i"]
    except Exception:
        pass
    full = interleaved(build(rig, lin))
    row = full.view(np.dtype((np.void, full.shape[1] * 4))).reshape(-1)
    _, first, at = np.unique(row, return_index=True, return_inverse=True)
    order = np.argsort(first, kind="stable")                    # keep the model's own order
    rank = np.empty_like(order)
    rank[order] = np.arange(len(order))
    v, i = full[first[order]], rank[at.reshape(-1)].astype(np.uint32)
    try:
        cache_dir.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{path.stem}_{os.getpid()}_{threading.get_ident()}.tmp.npz")
        np.savez_compressed(tmp, key=key, v=v, i=i)
        os.replace(tmp, path)
    except Exception:
        pass
    return v, i
