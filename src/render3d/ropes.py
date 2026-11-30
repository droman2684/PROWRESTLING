"""Dynamic ring ropes: 4 sides x 3 strands, each a damped wave string tied at the turnbuckles.

The sim (later phases) calls `press()` when a body hits the ropes (Irish whip rebound, a
wrestler slumped on the ropes, a rope-break reach) and `update()` every fixed tick. The renderer
calls `triangles()` each frame for one small dynamic vertex buffer.
"""
from __future__ import annotations

import math

import numpy as np

from render3d import ring_spec as RS

N_NODES = 17                    # nodes per strand, including the two tied ends
STIFFNESS = 900.0               # restoring spring toward rest (1/s^2)
TENSION = 5200.0                # neighbour coupling (wave speed^2 / spacing^2 scale)
DAMPING = 5.5                   # velocity damping (1/s)
MAX_DEFLECT = 16.0              # inches a strand can be pushed outward


class Ropes:
    def __init__(self) -> None:
        H = RS.RING_HALF
        self.corners = [(-H, -H), (H, -H), (H, H), (-H, H)]
        # side i runs corner i -> corner i+1; outward normal for each side
        self.normals = [(0.0, -1.0), (1.0, 0.0), (0.0, 1.0), (-1.0, 0.0)]
        self.disp = np.zeros((4, len(RS.ROPE_HEIGHTS), N_NODES))   # outward deflection (in)
        self.vel = np.zeros_like(self.disp)
        t = np.linspace(0.0, 1.0, N_NODES)
        self._t = t
        self._sag = RS.ROPE_SAG * 4.0 * t * (1.0 - t)

    # -------------------------------------------------------------------------------------
    def side_of(self, x: float, y: float) -> tuple[int, float, float]:
        """Nearest side to a point: (side index, position along it 0..1, distance to rope line)."""
        H = RS.RING_HALF
        cands = [(H + y, 0, (x + H) / (2 * H)), (H - x, 1, (y + H) / (2 * H)),
                 (H - y, 2, (H - x) / (2 * H)), (H + x, 3, (H - y) / (2 * H))]
        d, side, along = min(cands)
        return side, min(1.0, max(0.0, along)), d

    def press(self, x: float, y: float, depth: float, z: float | None = None, width: float = 0.10) -> None:
        """Push the strands of the nearest side outward by `depth` inches around (x, y).
        z (height above the mat) weights which strands take the load; None = all three."""
        side, along, _d = self.side_of(x, y)
        for k, rh in enumerate(RS.ROPE_HEIGHTS):
            wz = 1.0 if z is None else math.exp(-((z - rh) / 14.0) ** 2)
            prof = np.exp(-((self._t - along) / width) ** 2) * (self._t * (1.0 - self._t) * 4.0)
            target = min(MAX_DEFLECT, depth) * wz * prof
            self.disp[side, k] = np.maximum(self.disp[side, k], target)

    def kick(self, x: float, y: float, speed: float, width: float = 0.12) -> None:
        """Impulse (inches/s outward) — e.g. a wrestler bouncing off the ropes."""
        side, along, _d = self.side_of(x, y)
        prof = np.exp(-((self._t - along) / width) ** 2)
        self.vel[side] += speed * prof[None, :]

    def update(self, dt: float) -> None:
        d, v = self.disp, self.vel
        lap = np.zeros_like(d)
        lap[..., 1:-1] = d[..., :-2] - 2.0 * d[..., 1:-1] + d[..., 2:]
        acc = -STIFFNESS * d + TENSION * lap / (N_NODES - 1) ** 2 * 64.0 - DAMPING * v
        v += acc * dt
        d += v * dt
        d[..., 0] = d[..., -1] = 0.0
        v[..., 0] = v[..., -1] = 0.0
        np.clip(d, -4.0, MAX_DEFLECT, out=d)

    def energy(self) -> float:
        return float(np.abs(self.disp).sum() + np.abs(self.vel).sum() * 0.05)

    # -------------------------------------------------------------------------------------
    def strand_points(self, side: int, k: int) -> np.ndarray:
        (x0, y0), (x1, y1) = self.corners[side], self.corners[(side + 1) % 4]
        nx, ny = self.normals[side]
        t = self._t
        z = RS.MAT_H + RS.ROPE_HEIGHTS[k] - self._sag
        dd = self.disp[side, k]
        px = x0 + (x1 - x0) * t + nx * dd
        py = y0 + (y1 - y0) * t + ny * dd
        # deflected rope also dips a little
        pz = z - 0.25 * np.abs(dd)
        return np.stack((px, py, pz), axis=1)

    def triangles(self, segs: int = 8, color=(0.90, 0.90, 0.92)):
        """(pos, norm, col) float32 arrays for every strand as a tube (vectorised)."""
        if getattr(self, "_tri_idx", None) is None or self._tri_idx[1] != segs:
            i = np.arange(N_NODES - 1)[:, None]
            j = np.arange(segs)[None, :]
            j1 = (j + 1) % segs
            ii = np.stack([i, i + 1, i + 1, i, i + 1, i], axis=-1) + 0 * j[..., None]
            jj = np.stack([j, j, j1, j, j1, j1], axis=-1) + 0 * i[..., None]
            self._tri_idx = ((ii.reshape(-1), jj.reshape(-1)), segs)
            self._ring = np.linspace(0.0, 2.0 * math.pi, segs + 1)[:-1]
        (ii, jj), _ = self._tri_idx
        ring = self._ring
        P, N = [], []
        up = np.array((0.0, 0.0, 1.0))
        for side in range(4):
            for k in range(len(RS.ROPE_HEIGHTS)):
                pts = self.strand_points(side, k)
                d = np.gradient(pts, axis=0)
                d /= np.linalg.norm(d, axis=1, keepdims=True)
                u = np.cross(d, up)
                u /= np.linalg.norm(u, axis=1, keepdims=True)
                w = np.cross(u, d)
                circ = (np.cos(ring)[None, :, None] * u[:, None, :] + np.sin(ring)[None, :, None] * w[:, None, :])
                verts = pts[:, None, :] + circ * RS.ROPE_R
                P.append(verts[ii, jj])
                N.append(circ[ii, jj])
        pos = np.concatenate(P).astype(np.float32)
        nrm = np.concatenate(N).astype(np.float32)
        col = np.broadcast_to(np.asarray(color, np.float32), pos.shape)
        return pos, nrm, col
