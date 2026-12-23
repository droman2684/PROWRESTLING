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
MAX_DEFLECT_Z = 18.0            # inches a strand can be lifted up or pushed down when parted


class Ropes:
    def __init__(self) -> None:
        H = RS.RING_HALF
        self.corners = [(-H, -H), (H, -H), (H, H), (-H, H)]
        # side i runs corner i -> corner i+1; outward normal for each side
        self.normals = [(0.0, -1.0), (1.0, 0.0), (0.0, 1.0), (-1.0, 0.0)]
        self.disp = np.zeros((4, len(RS.ROPE_HEIGHTS), N_NODES))    # outward deflection (in)
        self.vel = np.zeros_like(self.disp)
        self.disp_z = np.zeros((4, len(RS.ROPE_HEIGHTS), N_NODES))  # vertical lift(+)/push(-) (in)
        self.vel_z = np.zeros_like(self.disp_z)
        t = np.linspace(0.0, 1.0, N_NODES)
        self._t = t
        self._sag = RS.ROPE_SAG * 4.0 * t * (1.0 - t)

    # -------------------------------------------------------------------------------------
    def side_of(self, x: float, y: float) -> tuple[int, float, float]:
        """Nearest side to a point: (side index, position along it 0..1, distance to rope line)."""
        H = RS.RING_HALF
        cands = [(abs(H + y), 0, (x + H) / (2 * H)), (abs(H - x), 1, (y + H) / (2 * H)),
                 (abs(H - y), 2, (H - x) / (2 * H)), (abs(H + x), 3, (H - y) / (2 * H))]
        d, side, along = min(cands)
        return side, min(1.0, max(0.0, along)), d

    def signed_dist(self, side: int, x: float, y: float) -> float:
        """Signed distance from rope plane of `side`: positive = outside ring, negative = inside ring."""
        H = RS.RING_HALF
        if side == 0:
            return -(y + H)
        if side == 1:
            return x - H
        if side == 2:
            return y - H
        return -(x + H)

    def press(self, x: float, y: float, depth: float, z: float | None = None, width: float = 0.10) -> None:
        """Push the strands of the nearest side outward by `depth` inches around (x, y).
        z (height above the mat) weights which strands take the load; None = all three."""
        side, along, _d = self.side_of(x, y)
        for k, rh in enumerate(RS.ROPE_HEIGHTS):
            wz = 1.0 if z is None else math.exp(-((z - rh) / 14.0) ** 2)
            prof = np.exp(-((self._t - along) / width) ** 2) * (self._t * (1.0 - self._t) * 4.0)
            target = max(-MAX_DEFLECT * 0.65, min(MAX_DEFLECT, depth)) * wz * prof
            if depth >= 0.0:
                self.disp[side, k] = np.maximum(self.disp[side, k], target)
            else:
                self.disp[side, k] = np.minimum(self.disp[side, k], target)

    def part(
        self,
        x: float,
        y: float,
        *,
        style: str = "between_top_mid",
        amount: float = 1.0,
        push_dir: float = -1.0,
        width: float = 0.14,
    ) -> dict[int, float]:
        """Physically separate rope strands around (x, y) to open a body-sized crossing gap.
        style:
          - 'between_top_mid': lift 3rd (top) rope UP (+16.5 in) & press 2nd (middle) rope DOWN (-8.5 in)
          - 'between_mid_bot': lift 2nd (middle) rope UP (+15.5 in) & press 1st (bottom) rope DOWN (-9.5 in)
          - 'under_bot':       lift 1st (bottom) rope UP (+14.5 in) for a slide underneath
          - 'over_top':        press 3rd (top) rope DOWN (-11 in) for a vault/step over
        push_dir: -1.0 pushes strands slightly inward (entering ring), +1.0 pushes outward (exiting).
        Returns dict mapping strand index k -> effective mat-relative z height at `along`."""
        side, along, _d = self.side_of(x, y)
        amt = max(0.0, min(1.0, float(amount)))
        prof = np.exp(-((self._t - along) / width) ** 2) * (self._t * (1.0 - self._t) * 4.0)
        # Normalise peak of profile at `along` so `amt=1` reaches exact requested clearance
        peak = float(np.interp(along, self._t, prof))
        if peak > 1e-4:
            prof = np.minimum(1.0, prof / peak)

        if style == "between_top_mid":
            # Classic pro-wrestling ring entry between 2nd & 3rd ropes: ~25.5 in .. ~64.5 in window!
            z_targets = {0: -2.0 * amt, 1: -8.5 * amt, 2: 16.5 * amt}
            xy_targets = {1: push_dir * 3.5 * amt, 2: push_dir * 5.0 * amt}
        elif style == "straddle":
            # WRC34: astride the middle rope: his thigh presses it (and the bottom one) well down
            z_targets = {0: -8.0 * amt, 1: -14.5 * amt, 2: 16.5 * amt}
            xy_targets = {1: push_dir * 3.5 * amt, 2: push_dir * 5.0 * amt}
        elif style == "under_bot":
            z_targets = {0: 14.5 * amt, 1: 4.5 * amt}
            xy_targets = {0: push_dir * 5.0 * amt}
        elif style == "over_top":
            z_targets = {2: -11.0 * amt, 1: -3.5 * amt}
            xy_targets = {2: push_dir * 4.5 * amt}
        else:
            # Between 1st & 2nd ropes: open gap from ~11 in up to ~50 in
            z_targets = {0: -9.5 * amt, 1: 15.5 * amt, 2: 4.5 * amt}
            xy_targets = {0: push_dir * 3.5 * amt, 1: push_dir * 5.5 * amt}

        for k, dz in z_targets.items():
            tgt = dz * prof
            if dz >= 0.0:
                self.disp_z[side, k] = np.maximum(self.disp_z[side, k], tgt)
            else:
                self.disp_z[side, k] = np.minimum(self.disp_z[side, k], tgt)
        for k, dxy in xy_targets.items():
            tgt = dxy * prof
            if dxy >= 0.0:
                self.disp[side, k] = np.maximum(self.disp[side, k], tgt)
            else:
                self.disp[side, k] = np.minimum(self.disp[side, k], tgt)

        heights: dict[int, float] = {}
        for k, rh in enumerate(RS.ROPE_HEIGHTS):
            sag = float(np.interp(along, self._t, self._sag))
            dz_k = float(np.interp(along, self._t, self.disp_z[side, k]))
            dd_k = float(np.interp(along, self._t, self.disp[side, k]))
            heights[k] = rh - sag + dz_k - 0.18 * abs(dd_k)
        return heights

    def strand_height_at(self, side: int, k: int, along: float) -> float:
        """Current world-space Z of strand `k` on `side` at normalised position `along` (0..1)."""
        pts = self.strand_points(side, k)
        return float(np.interp(max(0.0, min(1.0, along)), self._t, pts[:, 2]))

    def kick(self, x: float, y: float, speed: float, width: float = 0.12) -> None:
        """Impulse (inches/s outward) — e.g. a wrestler bouncing off the ropes."""
        side, along, _d = self.side_of(x, y)
        prof = np.exp(-((self._t - along) / width) ** 2)
        self.vel[side] += speed * prof[None, :]

    def update(self, dt: float) -> None:
        # AAA-3: Substep wave integration (h <= 1/240s) so high-tension ropes never overshoot/explode
        dt = max(0.0, min(0.05, float(dt)))
        if dt <= 0.0:
            return
        n_sub = max(1, int(math.ceil(dt * 240.0)))
        h = dt / float(n_sub)
        inv_dx2 = 64.0 / float((N_NODES - 1) ** 2)
        for _ in range(n_sub):
            for d, v, lo, hi in (
                (self.disp, self.vel, -10.0, MAX_DEFLECT),
                (self.disp_z, self.vel_z, -MAX_DEFLECT_Z, MAX_DEFLECT_Z),
            ):
                lap = np.zeros_like(d)
                lap[..., 1:-1] = d[..., :-2] - 2.0 * d[..., 1:-1] + d[..., 2:]
                acc = -STIFFNESS * d + TENSION * lap * inv_dx2 - DAMPING * v
                v += acc * h
                d += v * h
                d[..., 0] = d[..., -1] = 0.0
                v[..., 0] = v[..., -1] = 0.0
                np.clip(d, lo, hi, out=d)

    def energy(self) -> float:
        return float(
            np.abs(self.disp).sum() + np.abs(self.vel).sum() * 0.05
            + np.abs(self.disp_z).sum() + np.abs(self.vel_z).sum() * 0.05
        )

    # -------------------------------------------------------------------------------------
    def strand_points(self, side: int, k: int) -> np.ndarray:
        (x0, y0), (x1, y1) = self.corners[side], self.corners[(side + 1) % 4]
        nx, ny = self.normals[side]
        t = self._t
        z = RS.MAT_H + RS.ROPE_HEIGHTS[k] - self._sag + self.disp_z[side, k]
        dd = self.disp[side, k]
        px = x0 + (x1 - x0) * t + nx * dd
        py = y0 + (y1 - y0) * t + ny * dd
        # deflected rope also dips slightly
        pz = z - 0.18 * np.abs(dd)
        return np.stack((px, py, pz), axis=1)

    def triangles(self, segs: int = 10, color=(0.90, 0.90, 0.92), colors=None):
        """(pos, norm, col) float32 arrays for every strand as a taped wrestling-cable tube."""
        if getattr(self, "_tri_idx", None) is None or self._tri_idx[1] != segs:
            i = np.arange(N_NODES - 1)[:, None]
            j = np.arange(segs)[None, :]
            j1 = (j + 1) % segs
            ii = np.stack([i, i + 1, i + 1, i, i + 1, i], axis=-1) + 0 * j[..., None]
            jj = np.stack([j, j, j1, j, j1, j1], axis=-1) + 0 * i[..., None]
            self._tri_idx = ((ii.reshape(-1), jj.reshape(-1)), segs)
            self._ring = np.linspace(0.0, 2.0 * math.pi, segs + 1)[:-1]
            # Subtle athletic-tape wrap modulation along node & circumference (gives real taped-rope depth)
            t_node = np.linspace(0.0, 1.0, N_NODES)[:, None]
            ang = self._ring[None, :]
            wrap = 0.955 + 0.045 * np.sin(t_node * 54.0 + ang * 2.0)
            # Slight dark tape-binding collar near turnbuckle ends (t < 0.08 or t > 0.92)
            end_k = np.clip(np.minimum(t_node, 1.0 - t_node) / 0.07, 0.0, 1.0)
            shade = wrap * (0.74 + 0.26 * end_k)
            self._rope_shade = shade[ii.reshape(-1), jj.reshape(-1), None].astype(np.float32)
        (ii, jj), _ = self._tri_idx
        ring = self._ring
        shade = self._rope_shade
        strand_cols = colors if (colors is not None and len(colors) >= len(RS.ROPE_HEIGHTS)) else (color,) * len(RS.ROPE_HEIGHTS)
        nk = len(RS.ROPE_HEIGHTS)
        # WRC14.1: all 12 strands in one batch (the per-strand loop cost ~2 ms a frame when ropes moved)
        pts = np.stack([self.strand_points(side, k) for side in range(4) for k in range(nk)])   # (S, N, 3)
        d = np.gradient(pts, axis=1)
        d /= np.linalg.norm(d, axis=2, keepdims=True)
        u = np.empty_like(d)
        u[..., 0] = d[..., 1]                        # cross(d, up) with up = +z
        u[..., 1] = -d[..., 0]
        u[..., 2] = 0.0
        u /= np.linalg.norm(u, axis=2, keepdims=True)
        w = np.cross(u, d)
        cr, sr = np.cos(ring), np.sin(ring)
        circ = cr[None, None, :, None] * u[:, :, None, :] + sr[None, None, :, None] * w[:, :, None, :]
        verts = pts[:, :, None, :] + circ * RS.ROPE_R
        pos = verts[:, ii, jj].reshape(-1, 3).astype(np.float32)
        nrm = circ[:, ii, jj].reshape(-1, 3).astype(np.float32)
        ckey = (tuple(tuple(float(c) for c in strand_cols[k]) for k in range(nk)), segs)
        if getattr(self, "_col_cache", (None,))[0] != ckey:
            C = [np.clip(np.asarray(strand_cols[k], np.float32).reshape(1, 3) * shade, 0.0, 1.0)
                 for side in range(4) for k in range(nk)]
            self._col_cache = (ckey, np.concatenate(C).astype(np.float32))
        col = self._col_cache[1]
        return pos, nrm, col
