"""WRC43: the corners of the ring as real ones are built: a steel post standing off the ring corner, an open-frame
turnbuckle at each rope, the ropes' eyes hooked to it, and a stitched vinyl cushion over the joint.

Only what is seen: the ropes and corners the match is played against stay where ring_spec.py puts them.
Every mesh carries a material id for the renderer's static shader (in the texture channel):
    5 tape-wrapped rope    uv = (inches along the rope, angle around it in radians)
    6 vinyl                uv = (inches across, inches up) from the middle of a pad; v = 99 where there is no seam or logo
    7 bare steel           uv = (inches along the axis, 1 where it is threaded)
    8 enamelled steel      uv unused
"""
from __future__ import annotations

import math

import numpy as np

from render3d import ring_spec as RS

MAT_ROPE, MAT_VINYL, MAT_STEEL, MAT_ENAMEL = 5.0, 6.0, 7.0, 8.0
POST_AT = 126.2                          # the post's centre from the ring's, on each axis
POST_R = 3.05
POST_TOP = 58.6                          # above the mat
PAD_HALF = np.array((5.3, 2.7, 5.5))     # across, deep, high
PAD_IN = 5.6                             # middle of the pad, from the rope corner toward the ring centre
PAD_ROUND = 2.1
PAD_BULGE = 0.75

CHROME = (0.80, 0.82, 0.86)
STEEL = (0.56, 0.58, 0.62)
DARK = (0.17, 0.18, 0.21)


class Parts:
    """Triangle lists as (pos, norm, col, uv, tex) arrays."""

    def __init__(self) -> None:
        self.out: list[tuple] = []

    def add(self, pos, nrm, col, uv, mat: float) -> None:
        n = len(pos)
        c = np.broadcast_to(np.asarray(col, np.float32), (n, 3))
        self.out.append((np.asarray(pos, np.float32), np.asarray(nrm, np.float32), c.astype(np.float32),
                         np.asarray(uv, np.float32), np.full(n, mat, np.float32)))

    def turned(self, a, b, prof, col, mat=MAT_STEEL, segs=14, thread=0.0) -> None:
        """A lathe-turned part along a->b; prof = [(0..1 along, radius), ...] with smooth sides."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = float(np.linalg.norm(b - a))
        if L < 1e-6:
            return
        d = (b - a) / L
        ref = np.array((0.0, 0.0, 1.0)) if abs(d[2]) < 0.9 else np.array((1.0, 0.0, 0.0))
        u = np.cross(d, ref)
        u /= np.linalg.norm(u)
        v = np.cross(d, u)
        th = np.linspace(0.0, math.tau, segs + 1)
        rim = np.cos(th)[:, None] * u + np.sin(th)[:, None] * v
        P, N, U = [], [], []
        for (t0, r0), (t1, r1) in zip(prof[:-1], prof[1:]):
            c0, c1 = a + d * (L * t0), a + d * (L * t1)
            nn = rim * max(1e-6, L * (t1 - t0)) - d * (r1 - r0)          # flares and caps shade as slopes
            nn /= np.linalg.norm(nn, axis=1, keepdims=True)
            p0, p1 = c0 + rim * r0, c1 + rim * r1
            i, j = np.arange(segs), np.arange(1, segs + 1)
            P.append(np.stack((p0[i], p1[i], p1[j], p0[i], p1[j], p0[j]), 1).reshape(-1, 3))
            N.append(np.stack((nn[i], nn[i], nn[j], nn[i], nn[j], nn[j]), 1).reshape(-1, 3))
            uu = np.array((L * t0, L * t1, L * t1, L * t0, L * t1, L * t0))
            U.append(np.tile(np.stack((uu, np.full(6, thread)), 1), (segs, 1)))
        self.add(np.concatenate(P), np.concatenate(N), col, np.concatenate(U), mat)

    def rod(self, a, b, r, col, mat=MAT_STEEL, segs=10, thread=0.0) -> None:
        self.turned(a, b, ((0.0, 0.0), (0.0, r), (1.0, r), (1.0, 0.0)), col, mat, segs, thread)

    def ring(self, centre, axis, R, r, col, segs=16, tube=8) -> None:
        """An eye (torus)."""
        c, ax = np.asarray(centre, float), np.asarray(axis, float)
        ax = ax / np.linalg.norm(ax)
        ref = np.array((0.0, 0.0, 1.0)) if abs(ax[2]) < 0.9 else np.array((1.0, 0.0, 0.0))
        u = np.cross(ax, ref)
        u /= np.linalg.norm(u)
        v = np.cross(ax, u)
        A, B = np.meshgrid(np.linspace(0, math.tau, segs + 1), np.linspace(0, math.tau, tube + 1), indexing="ij")
        out = np.cos(A)[..., None] * u + np.sin(A)[..., None] * v
        N = np.cos(B)[..., None] * out + np.sin(B)[..., None] * ax
        self._grid(c + out * R + N * r, N, np.zeros(A.shape + (2,)), col, MAT_STEEL)

    def _grid(self, P, N, U, col, mat) -> None:
        def tris(X):
            return np.stack((X[:-1, :-1], X[1:, :-1], X[1:, 1:], X[:-1, :-1], X[1:, 1:], X[:-1, 1:]),
                            2).reshape(-1, X.shape[-1])
        self.add(tris(P), tris(N), col, tris(U), mat)

    def cushion(self, origin, across, out, half, rnd, bulge, col, n=7) -> None:
        """A stuffed cushion: a box with round edges whose front face swells."""
        up = np.array((0.0, 0.0, 1.0))
        half = np.asarray(half, float)
        core = half - rnd
        s = np.sin(np.linspace(-1.0, 1.0, n) * math.pi / 2.0)            # denser toward the edges
        S, T = np.meshgrid(s, s, indexing="ij")
        frame = np.stack((np.asarray(across, float), np.asarray(out, float), up))
        for ax in range(3):
            for sg in (-1.0, 1.0):
                q = np.empty(S.shape + (3,))
                q[..., ax], q[..., (ax + 1) % 3], q[..., (ax + 2) % 3] = sg, S, T
                q *= half
                k = np.clip(q, -core, core)
                m = q - k
                m /= np.maximum(1e-9, np.linalg.norm(m, axis=-1, keepdims=True))
                p = k + m * rnd
                a, b = p[..., 0] / half[0], p[..., 2] / half[2]
                w = np.clip(p[..., 1] / half[1], 0.0, 1.0)
                p[..., 1] += bulge * w * (1 - a * a) * (1 - b * b)
                m[..., 0] += w * bulge * 2 * a * (1 - b * b) / half[0] * np.maximum(0, m[..., 1])
                m[..., 2] += w * bulge * 2 * b * (1 - a * a) / half[2] * np.maximum(0, m[..., 1])
                m /= np.linalg.norm(m, axis=-1, keepdims=True)
                uv = np.where((m[..., 1] > 0.35)[..., None], p[..., (0, 2)], 99.0)
                if ax != 1 or sg < 0:                                      # only the front carries stitches and logo
                    uv = np.full_like(uv, 99.0)
                self._grid(np.asarray(origin, float) + p @ frame, m @ frame, uv, col, MAT_VINYL)

    def arrays(self) -> tuple:
        return tuple(np.concatenate([o[i] for o in self.out]) for i in range(5))


def _turnbuckle(b: Parts, a, e) -> None:
    """Eyebolt - jam nut - open frame with the screw showing - jam nut - eye."""
    a, e = np.asarray(a, float), np.asarray(e, float)
    d = (e - a) / np.linalg.norm(e - a)
    side = np.array((0.0, 0.0, 1.0))                                      # the frame's rails sit above each other
    p, q = a + (e - a) * 0.16, a + (e - a) * 0.80
    b.rod(a, e, 0.42, STEEL, segs=8, thread=1.0)
    for c in (p, q):
        b.turned(c - d * 0.5, c + d * 0.5, ((0, 0.0), (0, 0.95), (0.2, 1.1), (0.8, 1.1), (1, 0.95), (1, 0.0)),
                 CHROME, segs=10)
    for s in (-1.0, 1.0):
        b.rod(p + side * 0.86 * s, q + side * 0.86 * s, 0.36, CHROME, segs=8)


def corners(theme: dict | None = None) -> tuple:
    """The four corners in a promotion's colours, as (pos, norm, col, uv, tex)."""
    th = theme or {}
    ropes = th.get("rope_colors") or ((0.9, 0.9, 0.92),) * 3
    pads = th.get("pad_colors") or ropes
    post = th.get("post_color", (0.17, 0.18, 0.21))
    b = Parts()
    H, Z = RS.RING_HALF, RS.MAT_H
    for sx, sy in ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)):
        c = np.array((sx * POST_AT, sy * POST_AT, Z))
        inn = np.array((-sx, -sy, 0.0)) / math.sqrt(2.0)
        lat = np.array((-inn[1], inn[0], 0.0))
        up = np.array((0.0, 0.0, 1.0))
        # the post: enamelled tube, welded foot with four bolts, turned cap
        b.turned(c - up * 1.0, c + up * POST_TOP, ((0, POST_R), (1, POST_R)), post, MAT_ENAMEL, segs=22)
        b.turned(c, c + up * 0.9, ((0, 5.4), (0.75, 5.4), (1, 5.15), (1, 0)), DARK, MAT_ENAMEL, segs=22)
        b.turned(c + up * 0.9, c + up * 2.4, ((0, 3.95), (0.5, 3.3), (1, 3.06)), DARK, MAT_ENAMEL, segs=22)
        for k in range(4):
            t = math.pi / 4 + k * math.pi / 2
            p = c + np.array((math.cos(t) * 4.5, math.sin(t) * 4.5, 0.9))
            b.rod(p, p + up * 0.75, 0.52, CHROME, segs=6)
        top = c + up * POST_TOP
        b.turned(top - up * 0.6, top + up * 1.9, ((0, POST_R), (0.0, 3.5), (0.42, 3.5), (0.55, 3.3), (0.74, 2.7),
                                                  (0.9, 1.6), (1, 0.0)), CHROME, segs=22)
        corner = np.array((sx * H, sy * H, 0.0))
        for k, rh in enumerate(RS.ROPE_HEIGHTS):
            z = np.array((0.0, 0.0, Z + rh))
            ctr = np.array((c[0], c[1], 0.0)) + z
            # clamp band round the post, its lug, and the turnbuckle to the ropes' eyes
            b.turned(ctr - up * 1.1, ctr + up * 1.1, ((0, POST_R), (0, POST_R + 0.42), (1, POST_R + 0.42), (1, POST_R)),
                     STEEL, segs=22)
            b.rod(ctr + inn * (POST_R - 0.2), ctr + inn * (POST_R + 1.0), 0.95, STEEL, segs=8)
            _turnbuckle(b, ctr + inn * (POST_R + 0.6), corner + inn * 0.4 + z)
            b.ring(corner + inn * 0.6 + z, up, 1.25, 0.36, CHROME)
            # the cushion, tied over the joint
            mid = corner + inn * PAD_IN + z
            b.cushion(mid, lat, inn, PAD_HALF, PAD_ROUND, PAD_BULGE, np.asarray(pads[k], float))
    # the canvas is pulled over a padded edge: a round lip, not a knife edge
    A = RS.APRON_HALF - 0.5
    lip = np.asarray(th.get("apron_top", (224, 222, 216)), float) / 255.0
    for (x0, y0), (x1, y1) in (((-A, -A), (A, -A)), ((A, -A), (A, A)), ((A, A), (-A, A)), ((-A, A), (-A, -A))):
        n0 = len(b.out)
        b.turned((x0, y0, Z - 1.35), (x1, y1, Z - 1.35), ((0, 1.35), (1, 1.35)), lip, MAT_VINYL, segs=12)
        b.out[n0][3][:] = 99.0
    return b.arrays()


def strip_old_corners(pos, norm, col, uv, tex) -> tuple:
    """The arena mesh without its own posts and pads (plain tubes and bevelled blocks)."""
    p = pos.reshape(-1, 3, 3)
    a = np.abs(p[:, :, :2])
    old = ((a > 110.0) & (a < 130.0)).all(axis=(1, 2)) & (p[:, :, 2].max(axis=1) > RS.MAT_H + 0.2)
    old &= tex.reshape(-1, 3)[:, 0] == 0.0
    keep = np.repeat(~old, 3)
    return tuple(x[keep] for x in (pos, norm, col, uv, tex))
