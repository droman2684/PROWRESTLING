"""Dynamic ring ropes: 4 sides x 3 strands, each a damped wave string tied at the turnbuckles.

The sim (later phases) calls `press()` when a body hits the ropes (Irish whip rebound, a
wrestler slumped on the ropes, a rope-break reach) and `update()` every fixed tick. The renderer
calls `triangles()` each frame for one small dynamic vertex buffer.
"""
from __future__ import annotations

import math

import numpy as np

from render3d import ring_spec as RS

N_NODES = 33                    # nodes per strand, including the two tied ends
# WRC45: a taut rope runs straight from what pushes it towards its ends (it used to dent like foam)
STIFFNESS = 350.0               # restoring spring toward rest (1/s^2)
TENSION = 12600.0               # pull between neighbours (1/s^2)
DAMPING = 6.5                   # velocity damping (1/s)
MAX_DEFLECT = 24.0              # inches a strand can be pushed in or out (a big man at a run: about two feet)
MAX_DEFLECT_Z = 18.0            # inches a strand can be lifted up or pushed down when parted
DRAW_R = 1.02                   # WRC43: drawn radius (rope and its tape), and of the bound sleeve at each end
SLEEVE_R = 1.28
SLEEVE_IN = 13.5                # how far the sleeve reaches from the corner (the pad covers the first 8 in)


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

    def point(self, side: int, k: int, along: float) -> np.ndarray:
        """World position of strand `k` at `along` (0..1), as it hangs now."""
        pts = self.strand_points(side, k)
        return np.array([np.interp(along, self._t, pts[:, c]) for c in range(3)])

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
        for _ in range(n_sub):
            for d, v, lo, hi in (
                (self.disp, self.vel, -MAX_DEFLECT, MAX_DEFLECT),
                (self.disp_z, self.vel_z, -MAX_DEFLECT_Z, MAX_DEFLECT_Z),
            ):
                lap = np.zeros_like(d)
                lap[..., 1:-1] = d[..., :-2] - 2.0 * d[..., 1:-1] + d[..., 2:]
                acc = -STIFFNESS * d + TENSION * lap - DAMPING * v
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

    def triangles(self, segs: int = 12, color=(0.90, 0.90, 0.92), colors=None):
        """(pos, norm, col, uv, material) float32 arrays: every strand as a tape-wrapped rope whose ends run into
        thicker bound sleeves at the corner pads. The tape itself is drawn by the shader, from the uv."""
        v = self.vertex_data(colors, segs, color)
        return v[:, 0:3].copy(), v[:, 3:6].copy(), v[:, 6:9].copy(), v[:, 9:11].copy(), v[:, 11].copy()

    def vertex_data(self, colors=None, segs: int = 12, color=(0.90, 0.90, 0.92)) -> np.ndarray:
        """triangles() side by side, as the static shader reads them. One array, kept: only the positions and normals
        are written again each frame."""
        nk = len(RS.ROPE_HEIGHTS)
        L = 2.0 * RS.RING_HALF
        if getattr(self, "_tri_key", None) != segs:
            self._tri_key = segs
            # draw nodes: the simulated ones, and both ends' sleeve edges
            ends = np.array((SLEEVE_IN - 0.5, SLEEVE_IN)) / L
            td = np.unique(np.concatenate((self._t, ends, 1.0 - ends)))
            hi = np.clip(np.searchsorted(self._t, td, side="right"), 1, N_NODES - 1)
            f = (td - self._t[hi - 1]) / (self._t[hi] - self._t[hi - 1])
            self._draw_at = (hi, f[None, :, None])
            nd = len(td)
            i, j = np.meshgrid(np.arange(nd - 1), np.arange(segs), indexing="ij")
            ii = np.stack([i, i + 1, i + 1, i, i + 1, i], axis=-1).reshape(-1)
            jj = np.stack([j, j, j + 1, j, j + 1, j + 1], axis=-1).reshape(-1)
            ang = np.linspace(0.0, 2.0 * math.pi, segs + 1)
            self._tri_idx = (ii * (segs + 1) + jj)
            self._ring = ang
            self._rad = np.where(np.minimum(td, 1.0 - td) < (SLEEVE_IN - 0.2) / L, SLEEVE_R, DRAW_R)[None, :, None, None]
            self._v = np.empty((4 * nk, len(ii), 12), np.float32)
            self._v[..., 9] = td[ii] * L
            self._v[..., 10] = ang[jj]
            self._v[..., 11] = 5.0
            self._col_key = None
        strand_cols = colors if (colors is not None and len(colors) >= nk) else (color,) * nk
        # WRC14.1: all 12 strands in one batch (the per-strand loop cost ~2 ms a frame when ropes moved)
        sim = np.stack([self.strand_points(side, k) for side in range(4) for k in range(nk)])   # (S, N, 3)
        hi, f = self._draw_at
        pts = sim[:, hi - 1] * (1.0 - f) + sim[:, hi] * f
        d = np.empty_like(pts)
        d[:, 1:-1] = pts[:, 2:] - pts[:, :-2]
        d[:, 0], d[:, -1] = pts[:, 1] - pts[:, 0], pts[:, -1] - pts[:, -2]
        d /= np.sqrt((d * d).sum(axis=2, keepdims=True))
        dx, dy, dz = d[..., 0], d[..., 1], d[..., 2]
        k = 1.0 / np.sqrt(dx * dx + dy * dy)
        ux, uy = dy * k, -dx * k                     # across: cross(d, up), level
        cr, sr = np.cos(self._ring), np.sin(self._ring)
        S = len(pts)
        ring = np.empty((S, pts.shape[1], len(cr), 6), np.float32)
        ring[..., 3] = ux[..., None] * cr + (uy * dz)[..., None] * sr          # + cross(across, d) round the back
        ring[..., 4] = uy[..., None] * cr - (ux * dz)[..., None] * sr
        ring[..., 5] = (ux * dy - uy * dx)[..., None] * sr
        ring[..., :3] = pts[:, :, None, :] + ring[..., 3:6] * self._rad
        self._v[..., :6] = ring.reshape(S, -1, 6).take(self._tri_idx, axis=1)
        ckey = tuple(tuple(float(c) for c in strand_cols[k]) for k in range(nk))
        if self._col_key != ckey:
            self._col_key = ckey
            self._v[..., 6:9] = np.tile(np.asarray(ckey, np.float32), (4, 1))[:, None, :]
        return self._v.reshape(-1, 12)
