"""Procedural ring + arena geometry for the real-time 3D view (Phase 1 placeholder).

Layout follows the reference broadcast look: a light-blue mat, white/grey ropes, padded posts,
a black apron skirt, dark ringside mats, a steel-rail barricade and a tiered crowd. All of it is
our own geometry and colours. Phase 2 replaces it with a Blender-built ring and mat art.

Units are inches, z up, ring centred on the origin. Every builder returns flat float32 arrays
(pos, norm, col) of triangle vertices, ready for one static VBO.
"""
from __future__ import annotations

import math
import random

import numpy as np

# Ring dimensions come from ring_spec (shared with the Blender arena export).
from render3d.ring_spec import (APRON_OUT, BARRICADE_DIST, BARRICADE_H, FLOOR_MAT_W, MAT_H,  # noqa: E402
                                POST_H, RING_HALF, ROPE_HEIGHTS, ROPE_R)

MAT_BLUE = (0.36, 0.62, 0.86)
MAT_EDGE = (0.30, 0.54, 0.78)
CENTER_PANEL = (0.92, 0.93, 0.95)
APRON_BLACK = (0.06, 0.06, 0.07)
APRON_TOP = (0.75, 0.77, 0.80)
FLOOR_MAT = (0.11, 0.12, 0.14)
ARENA_FLOOR = (0.05, 0.16, 0.12)
POST_COL = (0.18, 0.20, 0.42)
PAD_COL = (0.86, 0.87, 0.90)
ROPE_COL = (0.90, 0.90, 0.92)
RAIL_COL = (0.72, 0.74, 0.78)


class MeshBuilder:
    def __init__(self) -> None:
        self.pos: list = []
        self.norm: list = []
        self.col: list = []

    def tri(self, a, b, c, col, n=None):
        a, b, c = np.asarray(a, float), np.asarray(b, float), np.asarray(c, float)
        if n is None:
            n = np.cross(b - a, c - a)
            ln = np.linalg.norm(n) or 1.0
            n = n / ln
        for p in (a, b, c):
            self.pos.append(p)
            self.norm.append(n)
            self.col.append(col)

    def quad(self, a, b, c, d, col, n=None):
        if n is None:
            a_, b_, c_ = np.asarray(a, float), np.asarray(b, float), np.asarray(c, float)
            n = np.cross(b_ - a_, c_ - a_)
            n = n / (np.linalg.norm(n) or 1.0)
            if n[2] < -0.5:
                n = -n   # flat ground/mat quads always face up
        self.tri(a, b, c, col, n)
        self.tri(a, c, d, col, n)

    def box(self, center, size, col, top_col=None):
        cx, cy, cz = center
        hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
        p = [(cx + sx * hx, cy + sy * hy, cz + sz * hz)
             for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
        # index = (sx>0)*4 + (sy>0)*2 + (sz>0)
        faces = [
            ((0, 2, 3, 1), col, (-1, 0, 0)),
            ((4, 5, 7, 6), col, (1, 0, 0)),
            ((0, 1, 5, 4), col, (0, -1, 0)),
            ((2, 6, 7, 3), col, (0, 1, 0)),
            ((0, 4, 6, 2), col, (0, 0, -1)),
            ((1, 3, 7, 5), top_col or col, (0, 0, 1)),
        ]
        for (i0, i1, i2, i3), c, n in faces:
            self.quad(p[i0], p[i1], p[i2], p[i3], c, np.array(n, float))

    def cylinder(self, a, b, r, col, segs=10, caps=False):
        a, b = np.asarray(a, float), np.asarray(b, float)
        d = b - a
        L = np.linalg.norm(d)
        if L < 1e-6:
            return
        d = d / L
        ref = np.array((0.0, 0.0, 1.0)) if abs(d[2]) < 0.9 else np.array((1.0, 0.0, 0.0))
        u = np.cross(d, ref)
        u /= np.linalg.norm(u)
        v = np.cross(d, u)
        for i in range(segs):
            t0 = 2 * math.pi * i / segs
            t1 = 2 * math.pi * (i + 1) / segs
            n0 = u * math.cos(t0) + v * math.sin(t0)
            n1 = u * math.cos(t1) + v * math.sin(t1)
            a0, a1, b0, b1 = a + n0 * r, a + n1 * r, b + n0 * r, b + n1 * r
            for (p, n) in ((a0, n0), (b0, n0), (b1, n1), (a0, n0), (b1, n1), (a1, n1)):
                self.pos.append(p)
                self.norm.append(n)
                self.col.append(col)
            if caps:
                self.tri(b, b0, b1, col, d)
                self.tri(a, a1, a0, col, -d)

    def arrays(self):
        return (np.asarray(self.pos, np.float32), np.asarray(self.norm, np.float32),
                np.asarray(self.col, np.float32))


def _rope_points(p0, p1, sag, n=10):
    pts = []
    for i in range(n + 1):
        t = i / n
        p = np.asarray(p0, float) * (1 - t) + np.asarray(p1, float) * t
        p[2] -= sag * 4.0 * t * (1 - t)
        pts.append(p)
    return pts


def build_ring() -> MeshBuilder:
    mb = MeshBuilder()
    H, A, Z = RING_HALF, RING_HALF + APRON_OUT, MAT_H
    # Mat: edge band + main canvas + centre logo panel (logo art arrives in Phase 2).
    mb.quad((-A, -A, Z), (A, -A, Z), (A, A, Z), (-A, A, Z), MAT_EDGE)
    mb.quad((-H, -H, Z + 0.05), (H, -H, Z + 0.05), (H, H, Z + 0.05), (-H, H, Z + 0.05), MAT_BLUE)
    c = 34.0
    mb.quad((-c, -c, Z + 0.1), (c, -c, Z + 0.1), (c, c, Z + 0.1), (-c, c, Z + 0.1), CENTER_PANEL)
    # Apron skirt (black) with a light top lip.
    for (x0, y0, x1, y1) in ((-A, -A, A, -A), (A, -A, A, A), (A, A, -A, A), (-A, A, -A, -A)):
        mb.quad((x0, y0, 0.0), (x1, y1, 0.0), (x1, y1, Z - 1.2), (x0, y0, Z - 1.2), APRON_BLACK)
        mb.quad((x0, y0, Z - 1.2), (x1, y1, Z - 1.2), (x1, y1, Z), (x0, y0, Z), APRON_TOP)
    # Posts, turnbuckle pads and ropes.
    corners = [(-H, -H), (H, -H), (H, H), (-H, H)]
    for (x, y) in corners:
        px, py = x * 1.02, y * 1.02
        mb.cylinder((px, py, Z - 2.0), (px, py, Z + POST_H), 3.0, POST_COL, segs=12, caps=True)
        for rh in ROPE_HEIGHTS:
            mb.box((x * 0.995, y * 0.995, Z + rh), (6.5, 6.5, 8.5), PAD_COL)
    for i in range(4):
        (x0, y0), (x1, y1) = corners[i], corners[(i + 1) % 4]
        for rh in ROPE_HEIGHTS:
            pts = _rope_points((x0, y0, Z + rh), (x1, y1, Z + rh), sag=1.6)
            for p, q in zip(pts[:-1], pts[1:]):
                mb.cylinder(p, q, ROPE_R, ROPE_COL, segs=8)
    # Ring steps in one corner.
    mb.box((A + 16.0, A - 30.0, 11.0), (30.0, 40.0, 22.0), RAIL_COL)
    mb.box((A + 8.0, A - 30.0, 30.0), (16.0, 40.0, 16.0), RAIL_COL)
    return mb


def build_arena(seed: int = 7) -> MeshBuilder:
    rng = random.Random(seed)
    mb = MeshBuilder()
    big = 2400.0
    mb.quad((-big, -big, -0.2), (big, -big, -0.2), (big, big, -0.2), (-big, big, -0.2), ARENA_FLOOR)
    # Ringside mats.
    F = RING_HALF + APRON_OUT + FLOOR_MAT_W
    mb.quad((-F, -F, 0.0), (F, -F, 0.0), (F, F, 0.0), (-F, F, 0.0), FLOOR_MAT)
    # Steel-rail barricade: posts + three rails per side.
    B = BARRICADE_DIST
    corners = [(-B, -B), (B, -B), (B, B), (-B, B)]
    for i in range(4):
        (x0, y0), (x1, y1) = corners[i], corners[(i + 1) % 4]
        n = int(max(abs(x1 - x0), abs(y1 - y0)) // 60.0)
        for k in range(n + 1):
            t = k / n
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            mb.cylinder((x, y, 0.0), (x, y, BARRICADE_H), 1.2, RAIL_COL, segs=6)
        for rz in (12.0, 28.0, BARRICADE_H):
            mb.cylinder((x0, y0, rz), (x1, y1, rz), 0.9, RAIL_COL, segs=6)
    # Tiered crowd: rows of seated fans rising away from the barricade on all four sides.
    shirt_palette = [(0.75, 0.15, 0.15), (0.15, 0.25, 0.60), (0.85, 0.85, 0.85), (0.12, 0.12, 0.12),
                     (0.20, 0.50, 0.25), (0.85, 0.70, 0.20), (0.55, 0.25, 0.55), (0.35, 0.55, 0.75),
                     (0.90, 0.45, 0.20), (0.45, 0.45, 0.48)]
    skin_palette = [(0.93, 0.76, 0.62), (0.80, 0.60, 0.45), (0.58, 0.40, 0.28), (0.38, 0.25, 0.17)]
    tier_col = (0.10, 0.11, 0.13)
    row_depth, row_rise = 34.0, 16.0
    for side in range(4):
        for row in range(9):
            d = B + 40.0 + row * row_depth
            base_z = row * row_rise
            span = d + 30.0
            # riser block
            if side == 0:
                mb.box((0.0, -d - row_depth / 2, base_z / 2), (2 * span, row_depth, max(1.0, base_z)), tier_col)
            elif side == 1:
                mb.box((d + row_depth / 2, 0.0, base_z / 2), (row_depth, 2 * span, max(1.0, base_z)), tier_col)
            elif side == 2:
                mb.box((0.0, d + row_depth / 2, base_z / 2), (2 * span, row_depth, max(1.0, base_z)), tier_col)
            else:
                mb.box((-d - row_depth / 2, 0.0, base_z / 2), (row_depth, 2 * span, max(1.0, base_z)), tier_col)
            n = int(2 * span // 24.0)
            for k in range(n):
                if rng.random() < 0.07:
                    continue
                s = -span + (k + 0.5) * (2 * span / n) + rng.uniform(-3, 3)
                if side == 0:
                    x, y = s, -d - row_depth * 0.5
                elif side == 1:
                    x, y = d + row_depth * 0.5, s
                elif side == 2:
                    x, y = s, d + row_depth * 0.5
                else:
                    x, y = -d - row_depth * 0.5, s
                standing = rng.random() < 0.12
                h = 30.0 if standing else 22.0
                shirt = rng.choice(shirt_palette)
                skin = rng.choice(skin_palette)
                mb.box((x, y, base_z + h / 2), (15.0, 10.0, h), shirt)
                mb.box((x, y, base_z + h + 4.5), (7.5, 8.0, 9.0), skin, top_col=rng.choice(
                    [(0.08, 0.06, 0.05), (0.30, 0.20, 0.10), (0.55, 0.45, 0.25), skin]))
    return mb


# ---------------------------------------------------------------------------------------------
# Match-type props (Phase 10): steel cage, ladder, title belt
# ---------------------------------------------------------------------------------------------
CAGE_HEIGHT = 150.0
CAGE_COL = (0.16, 0.30, 0.68)
CAGE_FRAME = (0.30, 0.32, 0.36)


def build_cage() -> MeshBuilder:
    """Blue steel cage standing on the apron edge around all four sides."""
    from render3d import ring_spec as RS
    mb = MeshBuilder()
    A = RS.RING_HALF + 8.0            # just outside the ropes and posts (the sim's cage walls)
    z0, z1 = RS.MAT_H, RS.MAT_H + CAGE_HEIGHT
    corners = [(-A, -A), (A, -A), (A, A), (-A, A)]
    for i in range(4):
        (x0, y0), (x1, y1) = corners[i], corners[(i + 1) % 4]
        L = math.hypot(x1 - x0, y1 - y0)
        n = int(L // 9.0)
        for k in range(n + 1):
            t = k / n
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            mb.cylinder((x, y, z0), (x, y, z1), 0.55, CAGE_COL, segs=5)
        for zz in (z0 + 2.0, z0 + CAGE_HEIGHT * 0.5, z1):
            mb.cylinder((x0, y0, zz), (x1, y1, zz), 1.3, CAGE_FRAME, segs=6)
        mb.cylinder((x0, y0, z0), (x0, y0, z1), 2.2, CAGE_FRAME, segs=8)
    return mb


def build_ladder(x: float, y: float, z: float, yaw: float, tilt: float = 0.0, height: float = 120.0) -> MeshBuilder:
    """A steel ladder standing at (x, y, z). tilt 0 = upright, 90 = lying flat along yaw."""
    mb = MeshBuilder()
    c, s = math.cos(yaw), math.sin(yaw)
    ct, st = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))

    def P(u, v):  # u across the ladder, v up its length
        lx, lz = u, v * ct
        ly = v * st
        return (x + lx * -s + ly * c, y + lx * c + ly * s, z + lz)
    half = 10.0
    mb.cylinder(P(-half, 0), P(-half, height), 1.1, (0.62, 0.64, 0.68), segs=6)
    mb.cylinder(P(half, 0), P(half, height), 1.1, (0.62, 0.64, 0.68), segs=6)
    for k in range(1, int(height // 12.0)):
        mb.cylinder(P(-half, k * 12.0), P(half, k * 12.0), 0.7, (0.55, 0.57, 0.60), segs=5)
    return mb


def build_belt(x: float, y: float, z: float) -> MeshBuilder:
    """Championship belt hanging on a cable above the ring."""
    mb = MeshBuilder()
    mb.cylinder((x, y, z + 2.0), (x, y, z + 200.0), 0.3, (0.2, 0.2, 0.2), segs=4)
    mb.box((x, y, z), (16.0, 2.0, 7.0), (0.08, 0.06, 0.05))
    mb.box((x, y - 1.2, z), (8.0, 0.8, 6.0), (0.95, 0.76, 0.22))
    return mb
