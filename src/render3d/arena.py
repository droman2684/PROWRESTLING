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
        self.uv: list = []
        self.tex: list = []
        self._has_tex: bool = False

    def tri(self, a, b, c, col, n=None, uvs=((0.0, 0.0), (0.0, 0.0), (0.0, 0.0)), tex_id: float = 0.0):
        a, b, c = np.asarray(a, float), np.asarray(b, float), np.asarray(c, float)
        if n is None:
            n = np.cross(b - a, c - a)
            ln = np.linalg.norm(n) or 1.0
            n = n / ln
        if tex_id != 0.0:
            self._has_tex = True
        for p, uv in zip((a, b, c), uvs):
            self.pos.append(p)
            self.norm.append(n)
            self.col.append(col)
            self.uv.append(uv)
            self.tex.append(tex_id)

    def quad(self, a, b, c, d, col, n=None):
        if n is None:
            a_, b_, c_ = np.asarray(a, float), np.asarray(b, float), np.asarray(c, float)
            n = np.cross(b_ - a_, c_ - a_)
            n = n / (np.linalg.norm(n) or 1.0)
            if n[2] < -0.5:
                n = -n   # flat ground/mat quads always face up
        self.tri(a, b, c, col, n)
        self.tri(a, c, d, col, n)

    def quad_tex(self, a, b, c, d, col, uvs, tex_id: float, n=None):
        """Textured quad with explicit UVs and static-shader texture channel id (e.g. 3.0 = banner)."""
        if n is None:
            a_, b_, c_ = np.asarray(a, float), np.asarray(b, float), np.asarray(c, float)
            n = np.cross(b_ - a_, c_ - a_)
            n = n / (np.linalg.norm(n) or 1.0)
        self.tri(a, b, c, col, n, uvs=(uvs[0], uvs[1], uvs[2]), tex_id=tex_id)
        self.tri(a, c, d, col, n, uvs=(uvs[0], uvs[2], uvs[3]), tex_id=tex_id)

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
                self.uv.append((0.0, 0.0))
                self.tex.append(0.0)
            if caps:
                self.tri(b, b0, b1, col, d)
                self.tri(a, a1, a0, col, -d)

    def arrays(self):
        return (np.asarray(self.pos, np.float32), np.asarray(self.norm, np.float32),
                np.asarray(self.col, np.float32))

    def arrays_tex(self):
        return (np.asarray(self.pos, np.float32), np.asarray(self.norm, np.float32),
                np.asarray(self.col, np.float32), np.asarray(self.uv, np.float32),
                np.asarray(self.tex, np.float32))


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

    # Basketball Pro-inspired Stadium Polish:
    # 1. Padded sponsor barricade panels along all 4 ringside guardrails
    bar_panel_col = (0.09, 0.12, 0.22)
    bar_trim_col = (0.86, 0.68, 0.18)
    for side in range(4):
        if side == 0:
            mb.box((0.0, -B - 2.0, BARRICADE_H * 0.5), (2.0 * B - 8.0, 3.0, BARRICADE_H - 4.0), bar_panel_col)
            mb.box((0.0, -B - 2.0, BARRICADE_H - 1.5), (2.0 * B - 8.0, 3.4, 2.2), bar_trim_col)
        elif side == 1:
            mb.box((B + 2.0, 0.0, BARRICADE_H * 0.5), (3.0, 2.0 * B - 8.0, BARRICADE_H - 4.0), bar_panel_col)
            mb.box((B + 2.0, 0.0, BARRICADE_H - 1.5), (3.4, 2.0 * B - 8.0, 2.2), bar_trim_col)
        elif side == 2:
            mb.box((0.0, B + 2.0, BARRICADE_H * 0.5), (2.0 * B - 8.0, 3.0, BARRICADE_H - 4.0), bar_panel_col)
            mb.box((0.0, B + 2.0, BARRICADE_H - 1.5), (2.0 * B - 8.0, 3.4, 2.2), bar_trim_col)
        else:
            mb.box((-B - 2.0, 0.0, BARRICADE_H * 0.5), (3.0, 2.0 * B - 8.0, BARRICADE_H - 4.0), bar_panel_col)
            mb.box((-B - 2.0, 0.0, BARRICADE_H - 1.5), (3.4, 2.0 * B - 8.0, 2.2), bar_trim_col)

    # 2. Ringside Broadcast Announce Desk + Twin Monitors (far-right ringside)
    desk_x, desk_y = B - 32.0, -B + 82.0
    mb.box((desk_x, desk_y, 16.0), (26.0, 96.0, 32.0), (0.10, 0.11, 0.16), top_col=(0.16, 0.18, 0.24))
    mb.box((desk_x - 13.5, desk_y, 16.0), (1.5, 92.0, 26.0), (0.78, 0.62, 0.16))
    for my in (desk_y - 24.0, desk_y + 24.0):
        mb.box((desk_x - 4.0, my, 36.0), (8.0, 18.0, 12.0), (0.06, 0.07, 0.10), top_col=(0.18, 0.32, 0.52))

    # 3. Glowing LED Arena Ribbon Board wrapping the upper stadium bowl fascia
    led_d = B + 40.0 + 9 * row_depth + 10.0
    led_z = 9 * row_rise + 14.0
    led_bg = (0.06, 0.09, 0.18)
    led_gold = (0.94, 0.76, 0.22)
    led_red = (0.86, 0.18, 0.20)
    for side in range(4):
        span_l = led_d + 24.0
        if side == 0:
            mb.box((0.0, -led_d, led_z), (2.0 * span_l, 6.0, 18.0), led_bg)
            mb.box((0.0, -led_d + 3.5, led_z + 7.0), (2.0 * span_l, 1.5, 3.0), led_gold)
            mb.box((0.0, -led_d + 3.5, led_z - 7.0), (2.0 * span_l, 1.5, 3.0), led_red)
        elif side == 1:
            mb.box((led_d, 0.0, led_z), (6.0, 2.0 * span_l, 18.0), led_bg)
            mb.box((led_d - 3.5, 0.0, led_z + 7.0), (1.5, 2.0 * span_l, 3.0), led_gold)
            mb.box((led_d - 3.5, 0.0, led_z - 7.0), (1.5, 2.0 * span_l, 3.0), led_red)
        elif side == 2:
            mb.box((0.0, led_d, led_z), (2.0 * span_l, 6.0, 18.0), led_bg)
            mb.box((0.0, led_d - 3.5, led_z + 7.0), (2.0 * span_l, 1.5, 3.0), led_gold)
            mb.box((0.0, led_d - 3.5, led_z - 7.0), (2.0 * span_l, 1.5, 3.0), led_red)
        else:
            mb.box((-led_d, 0.0, led_z), (6.0, 2.0 * span_l, 18.0), led_bg)
            mb.box((-led_d + 3.5, 0.0, led_z + 7.0), (1.5, 2.0 * span_l, 3.0), led_gold)
            mb.box((-led_d + 3.5, 0.0, led_z - 7.0), (1.5, 2.0 * span_l, 3.0), led_red)

    # 4. Hanging Championship & Legend Rafter Banners above the upper bowl
    banner_cols = ((0.84, 0.66, 0.16), (0.14, 0.24, 0.56), (0.74, 0.14, 0.18), (0.84, 0.66, 0.16), (0.14, 0.24, 0.56))
    ban_z = led_z + 46.0
    for idx, bcol in enumerate(banner_cols):
        off = -240.0 + idx * 120.0
        # Back-right & back-left rafter walls (visible in broadcast camera!)
        mb.box((off, led_d - 8.0, ban_z), (38.0, 2.0, 56.0), bcol)
        mb.box((off, led_d - 9.2, ban_z + 24.0), (42.0, 2.5, 4.0), led_gold)
        mb.box((-led_d + 8.0, off, ban_z), (2.0, 38.0, 56.0), bcol)
        mb.box((-led_d + 9.2, off, ban_z + 24.0), (2.5, 42.0, 4.0), led_gold)

    return mb


# ---------------------------------------------------------------------------------------------
# Match-type props (Phase 10): steel cage, ladder, title belt
# ---------------------------------------------------------------------------------------------
CAGE_HEIGHT = 150.0
CAGE_COL = (0.46, 0.48, 0.51)          # galvanised steel grey, bars and frame alike
CAGE_FRAME = (0.38, 0.40, 0.43)
CAGE_BAR_GAP = 14.0                    # inches between bars, both ways (a square steel grid)
CAGE_BAR_R = 0.45


def build_cage() -> MeshBuilder:
    """Grey steel cage standing on the apron edge around all four sides: a square grid of vertical
    and horizontal bars on a heavier frame (corner posts, a rail at the foot, the middle and the top)."""
    from render3d import ring_spec as RS
    mb = MeshBuilder()
    A = RS.RING_HALF + 8.0            # just outside the ropes and posts (the sim's cage walls)
    z0, z1 = RS.MAT_H, RS.MAT_H + CAGE_HEIGHT
    corners = [(-A, -A), (A, -A), (A, A), (-A, A)]
    nz = max(1, int(round(CAGE_HEIGHT / CAGE_BAR_GAP)))
    for i in range(4):
        (x0, y0), (x1, y1) = corners[i], corners[(i + 1) % 4]
        L = math.hypot(x1 - x0, y1 - y0)
        front_wall = i in (0, 1)
        gap_w = CAGE_BAR_GAP * (1.65 if front_wall else 1.0)
        bar_r = CAGE_BAR_R * (0.65 if front_wall else 1.0)
        n = max(1, int(round(L / gap_w)))
        nz_w = max(1, int(round(CAGE_HEIGHT / gap_w)))
        for k in range(1, n):
            t = k / n
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            mb.cylinder((x, y, z0), (x, y, z1), bar_r, CAGE_COL, segs=5)
        for k in range(1, nz_w):
            zz = z0 + CAGE_HEIGHT * k / nz_w
            mb.cylinder((x0, y0, zz), (x1, y1, zz), bar_r, CAGE_COL, segs=5)
        for zz in (z0 + 2.0, z0 + CAGE_HEIGHT * 0.5, z1):
            mb.cylinder((x0, y0, zz), (x1, y1, zz), 1.3, CAGE_FRAME, segs=6)
        mb.cylinder((x0, y0, z0), (x0, y0, z1), 2.2, CAGE_FRAME, segs=8)
    return mb


HIAC_HEIGHT = 176.0
HIAC_COL = (0.34, 0.36, 0.40)          # menacing dark gunmetal chain-link steel
HIAC_FRAME = (0.24, 0.25, 0.29)        # heavy dark steel support beams
HIAC_ACCENT = (0.58, 0.14, 0.16)       # subtle crimson top-rail trim
HIAC_BAR_GAP = 18.0
HIAC_BAR_R = 0.42


def build_hell_in_a_cell() -> MeshBuilder:
    """Hell in a Cell: towering dark-steel enclosure standing on the arena floor around the entire
    ring AND ringside walkway, topped with a locked steel-grid roof."""
    from render3d import ring_spec as RS
    mb = MeshBuilder()
    A = RS.RING_HALF + 86.0            # encloses ring + full ringside brawling walkway
    z0, z1 = 0.0, RS.MAT_H + HIAC_HEIGHT
    corners = [(-A, -A), (A, -A), (A, A), (-A, A)]
    nz = max(1, int(round((z1 - z0) / HIAC_BAR_GAP)))
    for i in range(4):
        (x0, y0), (x1, y1) = corners[i], corners[(i + 1) % 4]
        L = math.hypot(x1 - x0, y1 - y0)
        front_wall = i in (0, 1)
        gap_w = HIAC_BAR_GAP * (1.70 if front_wall else 1.0)
        bar_r = HIAC_BAR_R * (0.65 if front_wall else 1.0)
        n = max(1, int(round(L / gap_w)))
        nz_w = max(1, int(round((z1 - z0) / gap_w)))
        for k in range(1, n):
            t = k / n
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            mb.cylinder((x, y, z0), (x, y, z1), bar_r, HIAC_COL, segs=4)
        for k in range(1, nz_w):
            zz = z0 + (z1 - z0) * k / nz_w
            mb.cylinder((x0, y0, zz), (x1, y1, zz), bar_r, HIAC_COL, segs=4)
        for zz, r_, col in ((z0 + 3.0, 1.8, HIAC_FRAME), (z0 + (z1 - z0) * 0.5, 1.6, HIAC_FRAME), (z1, 2.2, HIAC_ACCENT)):
            mb.cylinder((x0, y0, zz), (x1, y1, zz), r_, col, segs=6)
        mb.cylinder((x0, y0, z0), (x0, y0, z1), 3.0, HIAC_FRAME, segs=8)
    # Locked steel-grid roof spanning the entire Cell (wide camera-friendly spacing)
    n_roof = max(2, int(round((2.0 * A) / (HIAC_BAR_GAP * 2.1))))
    for k in range(1, n_roof):
        t = -A + (2.0 * A) * k / n_roof
        mb.cylinder((t, -A, z1), (t, A, z1), 0.42, HIAC_COL, segs=4)
        mb.cylinder((-A, t, z1), (A, t, z1), 0.42, HIAC_COL, segs=4)
    # Cross roof structural beams
    for t in (-A * 0.5, 0.0, A * 0.5):
        mb.cylinder((t, -A, z1), (t, A, z1), 1.4, HIAC_FRAME, segs=6)
        mb.cylinder((-A, t, z1), (A, t, z1), 1.4, HIAC_FRAME, segs=6)
    return mb


# WRC19.1: Authentic Elimination Chamber (16-sided chain-link dome + 4 corner plexiglass pods)
CHAMBER_RADIUS = 242.0
CHAMBER_FLOOR_Z = MAT_H - 1.5
CHAMBER_POD_POSITIONS: tuple[tuple[float, float], ...] = (
    (-150.0, 150.0),   # Pod 0: far-left corner (north-west)
    (150.0, 150.0),    # Pod 1: far-right corner (north-east)
    (-150.0, -150.0),  # Pod 2: near-left corner (south-west)
    (150.0, -150.0),   # Pod 3: near-right corner (south-east)
)
CHAMBER_POD_HALF = 19.0
CHAMBER_POD_H = 94.0


def _pod_frame(px: float, py: float):
    """Local orthonormal frame for a corner pod facing ring center (0, 0)."""
    ang = math.atan2(-py, -px)
    fy = np.array((math.cos(ang), math.sin(ang), 0.0), float)     # faces ring center
    uz = np.array((0.0, 0.0, 1.0), float)
    rx = np.array((-fy[1], fy[0], 0.0), float)                    # pod right
    return np.array((px, py, CHAMBER_FLOOR_Z), float), rx, fy, uz


def build_elimination_chamber() -> MeshBuilder:
    """WRC19.1: Iconic circular/16-sided Elimination Chamber steel chain-link dome, grated steel
    ringside deck, heavy arched structural ribs, and 4 corner steel-framed pod booths."""
    from render3d import ring_spec as RS
    mb = MeshBuilder()
    steel_dark = (0.20, 0.22, 0.26)
    steel_rib = (0.30, 0.33, 0.38)
    chain_col = (0.42, 0.45, 0.50)
    grate_col = (0.17, 0.19, 0.22)
    pod_frame = (0.22, 0.24, 0.29)
    pod_trim = (0.78, 0.16, 0.16)
    beacon_col = (0.95, 0.62, 0.16)

    R = CHAMBER_RADIUS
    N = 16
    z_floor = CHAMBER_FLOOR_Z
    # Dome tiers: (radius, z) from arena floor up to overhead steel crown ring
    tiers = (
        (R, 0.0),
        (R, z_floor),
        (R, z_floor + 64.0),
        (R, z_floor + 128.0),
        (R * 0.88, z_floor + 160.0),
        (R * 0.66, z_floor + 184.0),
        (R * 0.36, z_floor + 196.0),
    )
    angles = [2.0 * math.pi * i / N + math.pi / N for i in range(N)]

    # 1. Steel grating deck spanning outside the ring apron out to the circular chamber perimeter
    A = RS.RING_HALF + RS.APRON_OUT + 1.0
    for i in range(N):
        a0, a1 = angles[i], angles[(i + 1) % N]
        ox0, oy0 = R * math.cos(a0), R * math.sin(a0)
        ox1, oy1 = R * math.cos(a1), R * math.sin(a1)
        # Project inner edge onto the square apron boundary so deck fits flush with zero overlap
        def _apron_pt(ca: float, sa: float):
            m = max(abs(ca), abs(sa), 1e-4)
            return (A * ca / m, A * sa / m)
        ix0, iy0 = _apron_pt(math.cos(a0), math.sin(a0))
        ix1, iy1 = _apron_pt(math.cos(a1), math.sin(a1))
        mb.quad((ix0, iy0, z_floor), (ox0, oy0, z_floor), (ox1, oy1, z_floor), (ix1, iy1, z_floor),
                grate_col, n=np.array((0.0, 0.0, 1.0)))
        # Solid steel outer foundation skirt from arena floor up to grating height
        nx, ny = math.cos((a0 + a1) * 0.5), math.sin((a0 + a1) * 0.5)
        mb.quad((ox0, oy0, 0.0), (ox1, oy1, 0.0), (ox1, oy1, z_floor), (ox0, oy0, z_floor),
                steel_dark, n=np.array((nx, ny, 0.0)))

    # 2. Structural dome ribs, horizontal compression rings & diamond chain-link mesh
    for i in range(N):
        a0, a1 = angles[i], angles[(i + 1) % N]
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        mid_a = (a0 + a1) * 0.5
        # Camera sits around azimuth -62 deg (+x, -y); thin front-facing chain links for clean sightlines
        front_arc = (math.cos(mid_a) > 0.15 and math.sin(mid_a) < 0.25)
        link_r = 0.34 if front_arc else 0.52

        # Heavy arched vertical rib along angle a0
        for ti in range(len(tiers) - 1):
            r_a, z_a = tiers[ti]
            r_b, z_b = tiers[ti + 1]
            rib_r = 2.6 if ti < 3 else 2.1
            mb.cylinder((r_a * c0, r_a * s0, z_a), (r_b * c0, r_b * s0, z_b), rib_r, steel_rib, segs=5)

        # Horizontal compression rings at each tier
        for ti, (r_t, z_t) in enumerate(tiers[1:], start=1):
            ring_r = 2.4 if ti in (1, 3, 6) else 1.5
            col_r = pod_trim if ti == 6 else steel_dark
            mb.cylinder((r_t * c0, r_t * s0, z_t), (r_t * c1, r_t * s1, z_t), ring_r, col_r, segs=5)

        # Criss-cross diamond chain-link bars on the vertical wall bays (tiers 1..3) and lower dome (3..5)
        for ti in (1, 2, 3, 4):
            r_a, z_a = tiers[ti]
            r_b, z_b = tiers[ti + 1]
            p00 = np.array((r_a * c0, r_a * s0, z_a))
            p10 = np.array((r_a * c1, r_a * s1, z_a))
            p01 = np.array((r_b * c0, r_b * s0, z_b))
            p11 = np.array((r_b * c1, r_b * s1, z_b))
            # Subdivide bay into 2x2 diamond link bays (or 1x1 on camera-front arc for clarity)
            sub = 1 if (front_arc or ti >= 3) else 2
            for u in range(sub):
                u0, u1 = u / sub, (u + 1) / sub
                b0 = p00 + (p10 - p00) * u0
                b1 = p00 + (p10 - p00) * u1
                t0 = p01 + (p11 - p01) * u0
                t1 = p01 + (p11 - p01) * u1
                mb.cylinder(b0, t1, link_r, chain_col, segs=3)
                mb.cylinder(b1, t0, link_r, chain_col, segs=3)

    # 3. Four Corner Plexiglass Pod Steel Booth Frames (glass panes drawn separately in translucent pass)
    hw = CHAMBER_POD_HALF
    ph = CHAMBER_POD_H
    for px, py in CHAMBER_POD_POSITIONS:
        origin, rx, fy, uz = _pod_frame(px, py)
        # Heavy steel base plinth flush UNDER CHAMBER_FLOOR_Z so waiting wrestlers stand cleanly on top
        _oriented_box(mb, origin, rx, fy, uz, (0.0, 0.0, -1.5), (hw * 2.0 + 3.0, hw * 2.0 + 3.0, 3.0), steel_dark)
        _oriented_box(mb, origin, rx, fy, uz, (0.0, 0.0, ph + 2.0), (hw * 2.0 + 4.0, hw * 2.0 + 4.0, 4.5), pod_frame)
        # Glowing red/gold roof trim band & top status beacon pod
        _oriented_box(mb, origin, rx, fy, uz, (0.0, hw + 1.8, ph + 2.2), (hw * 1.8, 1.6, 2.2), pod_trim)
        _oriented_box(mb, origin, rx, fy, uz, (0.0, 0.0, ph + 5.8), (12.0, 12.0, 3.2), beacon_col)
        # 4 vertical corner steel mullions
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                p_bot = origin + rx * (sx * hw) + fy * (sy * hw) + uz * 0.0
                p_top = origin + rx * (sx * hw) + fy * (sy * hw) + uz * ph
                mb.cylinder(p_bot, p_top, 1.6, pod_frame, segs=6, caps=True)
        # Solid steel back-wall cross braces behind the waiting wrestler
        for bz in (24.0, 56.0, 84.0):
            mb.cylinder(origin + rx * (-hw) + fy * (-hw) + uz * bz,
                        origin + rx * hw + fy * (-hw) + uz * bz, 1.25, steel_rib, segs=5)
        # Mid-height side steel rails framing the plexiglass
        for sx in (-1.0, 1.0):
            mb.cylinder(origin + rx * (sx * hw) + fy * (-hw) + uz * (ph * 0.5),
                        origin + rx * (sx * hw) + fy * hw + uz * (ph * 0.5), 0.9, steel_rib, segs=5)
    return mb


def build_elimination_chamber_glass() -> MeshBuilder:
    """WRC19.1: Translucent bulletproof plexiglass walls for the 4 Elimination Chamber corner pods."""
    mb = MeshBuilder()
    glass_front = (0.64, 0.84, 0.96)
    glass_side = (0.52, 0.72, 0.88)
    hw = CHAMBER_POD_HALF - 0.8
    ph = CHAMBER_POD_H - 1.5
    z0 = 3.0
    for px, py in CHAMBER_POD_POSITIONS:
        origin, rx, fy, uz = _pod_frame(px, py)
        # Front door glass pane (facing ring center)
        mb.quad(
            origin + rx * (-hw) + fy * hw + uz * z0,
            origin + rx * hw + fy * hw + uz * z0,
            origin + rx * hw + fy * hw + uz * ph,
            origin + rx * (-hw) + fy * hw + uz * ph,
            glass_front, n=fy,
        )
        # Left & right plexiglass panes
        for sx in (-1.0, 1.0):
            mb.quad(
                origin + rx * (sx * hw) + fy * (-hw) + uz * z0,
                origin + rx * (sx * hw) + fy * hw + uz * z0,
                origin + rx * (sx * hw) + fy * hw + uz * ph,
                origin + rx * (sx * hw) + fy * (-hw) + uz * ph,
                glass_side, n=rx * sx,
            )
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


def build_table(x: float, y: float, z: float, yaw: float = 0.0, broken: bool = False) -> MeshBuilder:
    """3D pro-wrestling folding wooden table (64 x 30 x 28 in standing; V-snapped planks when broken)."""
    mb = MeshBuilder()
    wood_top = (0.58, 0.39, 0.22)
    wood_edge = (0.44, 0.29, 0.16)
    steel = (0.26, 0.28, 0.32)
    c, s = math.cos(yaw), math.sin(yaw)

    def _pt(lx: float, ly: float, lz: float):
        return (x + lx * c - ly * s, y + lx * s + ly * c, z + lz)

    if not broken:
        # Tabletop planks (segmented boxes rotated cleanly via yaw)
        h_top = 28.0
        n_seg = 6
        seg_l = 64.0 / n_seg
        for i in range(n_seg):
            lx = -32.0 + (i + 0.5) * seg_l
            mb.box(_pt(lx, 0.0, h_top), (seg_l + 0.6, 30.0, 2.4), wood_top)
        # Perimeter steel frame rails under tabletop
        for ly in (-13.0, 13.0):
            mb.cylinder(_pt(-30.0, ly, h_top - 2.0), _pt(30.0, ly, h_top - 2.0), 0.85, steel, segs=6)
        # 4 folding tubular legs + cross-braces
        for lx in (-25.0, 25.0):
            for ly in (-12.0, 12.0):
                mb.cylinder(_pt(lx, ly, 0.0), _pt(lx, ly, h_top - 1.5), 0.95, steel, segs=6)
            mb.cylinder(_pt(lx, -12.0, 7.0), _pt(lx, 12.0, 7.0), 0.7, steel, segs=5)
        return mb

    # Broken table: snapped in half in a collapsed V-shape with bent legs on the canvas!
    for side in (-1.0, 1.0):
        for k in range(3):
            lx = side * (6.0 + k * 9.5)
            lz = 1.6 + k * 2.4
            mb.box(_pt(lx, side * 1.5, lz), (10.5, 29.0, 2.2), wood_top if k < 2 else wood_edge)
        mb.cylinder(_pt(side * 24.0, -11.0, 1.0), _pt(side * 12.0, -11.0, 5.5), 0.85, steel, segs=5)
        mb.cylinder(_pt(side * 24.0, 11.0, 1.0), _pt(side * 12.0, 11.0, 5.5), 0.85, steel, segs=5)
    return mb


RAMP_STAGE_X = -432.0
RAMP_FLAT_X = -210.0
RAMP_STAGE_Z = 56.0
RAMP_FLOOR_Z = 2.0


def entrance_ramp_z(x: float) -> float:
    """Exact top surface z (inches) of the sloped entrance ramp at world x."""
    if x <= RAMP_STAGE_X:
        return RAMP_STAGE_Z
    if x >= RAMP_FLAT_X:
        return RAMP_FLOOR_Z
    u = (x - RAMP_STAGE_X) / (RAMP_FLAT_X - RAMP_STAGE_X)
    return RAMP_STAGE_Z + (RAMP_FLOOR_Z - RAMP_STAGE_Z) * u


def carve_entrance_aisle(
    pos: np.ndarray,
    norm: np.ndarray,
    col: np.ndarray,
    uv: np.ndarray,
    tex: np.ndarray,
    *,
    x_cut: float = -182.0,
    y_half: float = 52.0,
    z_floor: float = 1.5,
):
    """Split and carve a clean entrance aisle corridor (`x < x_cut`, `|y| < y_half`, `z > z_floor`)
    out of baked arena triangles (west barricade + tiered crowd risers) while preserving every
    other triangle untouched and keeping the flat arena floor intact."""
    n_tris = len(pos) // 3
    if n_tris == 0:
        return pos, norm, col, uv, tex

    p3 = pos.reshape(n_tris, 3, 3)
    # Fast vectorized test: only triangles overlapping x < x_cut, z > z_floor, and |y| < y_half need clipping
    need = (
        (p3[:, :, 0].max(axis=1) < x_cut)
        & (p3[:, :, 2].max(axis=1) > z_floor)
        & (p3[:, :, 1].min(axis=1) < y_half)
        & (p3[:, :, 1].max(axis=1) > -y_half)
    )
    if not np.any(need):
        return pos, norm, col, uv, tex

    keep_mask = np.repeat(~need, 3)
    out_pos = [pos[keep_mask]]
    out_nrm = [norm[keep_mask]]
    out_col = [col[keep_mask]]
    out_uv = [uv[keep_mask]]
    out_tex = [tex[keep_mask]]

    def _clip_poly_y(verts: list[np.ndarray], plane_y: float, keep_ge: bool) -> list[np.ndarray]:
        """Clip polygon (list of 12-float vertex rows: pos3, nrm3, col3, uv2, tex1) to y >= plane_y or y <= plane_y."""
        if not verts:
            return []
        res: list[np.ndarray] = []
        n = len(verts)
        for i in range(n):
            a = verts[i]
            b = verts[(i + 1) % n]
            da = (a[1] - plane_y) if keep_ge else (plane_y - a[1])
            db = (b[1] - plane_y) if keep_ge else (plane_y - b[1])
            if da >= 0.0:
                res.append(a)
                if db < 0.0:
                    t = da / (da - db)
                    v = a + (b - a) * t
                    v[11] = a[11]
                    res.append(v)
            elif db >= 0.0:
                t = da / (da - db)
                v = a + (b - a) * t
                v[11] = a[11]
                res.append(v)
        return res

    packed = np.hstack([pos, norm, col, uv, tex.reshape(-1, 1)]).astype(np.float32)
    extra_rows: list[np.ndarray] = []
    for ti in np.flatnonzero(need):
        tri = [packed[ti * 3], packed[ti * 3 + 1], packed[ti * 3 + 2]]
        for plane_y, keep_ge in ((-y_half, False), (y_half, True)):
            poly = _clip_poly_y(tri, plane_y, keep_ge)
            for k in range(1, len(poly) - 1):
                extra_rows.append(poly[0])
                extra_rows.append(poly[k])
                extra_rows.append(poly[k + 1])

    if extra_rows:
        ex = np.vstack(extra_rows)
        out_pos.append(ex[:, 0:3])
        out_nrm.append(ex[:, 3:6])
        out_col.append(ex[:, 6:9])
        out_uv.append(ex[:, 9:11])
        out_tex.append(ex[:, 11].reshape(tex.shape[1:] if tex.ndim > 1 else (-1,)))

    return (
        np.concatenate(out_pos, axis=0),
        np.concatenate(out_nrm, axis=0),
        np.concatenate(out_col, axis=0),
        np.concatenate(out_uv, axis=0),
        np.concatenate(out_tex, axis=0),
    )


def build_entrance_set() -> MeshBuilder:
    """Classic 1990s arena entrance ramp along -x: elevated stage archway, sloped royal-blue & gold
    carpeted ramp descending to the ringside floor, steel guardrails, and 3-tier steel ring steps."""
    from render3d import ring_spec as RS
    mb = MeshBuilder()
    apron_x = -(RS.RING_HALF + RS.APRON_OUT)    # -142.0 in
    stage_x = RAMP_STAGE_X
    flat_x = RAMP_FLAT_X
    aisle_hw = 38.0                             # 76 in wide carpeted ramp/aisle
    carpet_col = (0.15, 0.24, 0.48)
    side_col = (0.08, 0.10, 0.16)
    trim_col = (0.94, 0.76, 0.22)
    steel_col = (0.68, 0.71, 0.76)
    dark_steel = (0.28, 0.32, 0.40)
    arch_col = (0.14, 0.20, 0.36)

    # Sloped entrance ramp from stage_x (z=RAMP_STAGE_Z) down to flat_x (z=RAMP_FLOOR_Z)
    x0, x1 = stage_x - 16.0, flat_x
    z0, z1 = RAMP_STAGE_Z, RAMP_FLOOR_Z
    # Ramp top carpet surface + gold trim strips
    mb.quad((x0, -aisle_hw, z0), (x1, -aisle_hw, z1), (x1, aisle_hw, z1), (x0, aisle_hw, z0), carpet_col)
    for sy in (-1.0, 1.0):
        ty0 = sy * (aisle_hw - 3.6)
        ty1 = sy * (aisle_hw - 0.6)
        ya, yb = min(ty0, ty1), max(ty0, ty1)
        mb.quad((x0, ya, z0 + 0.25), (x1, ya, z1 + 0.25), (x1, yb, z1 + 0.25), (x0, yb, z0 + 0.25), trim_col)
        # Solid ramp side skirt down to z=0
        ey = sy * aisle_hw
        if sy < 0:
            mb.quad((x0, ey, 0.0), (x1, ey, 0.0), (x1, ey, z1), (x0, ey, z0), side_col)
        else:
            mb.quad((x1, ey, 0.0), (x0, ey, 0.0), (x0, ey, z0), (x1, ey, z1), side_col)

    # Flat carpeted ringside apron connector from flat_x to ring steps
    run_x1 = apron_x - 32.0
    mb.box(((flat_x + run_x1) * 0.5, 0.0, 1.0), (run_x1 - flat_x, aisle_hw * 2.0, 2.0), carpet_col)
    for sy in (-1.0, 1.0):
        mb.box(((flat_x + run_x1) * 0.5, sy * (aisle_hw - 2.1), 2.2), (run_x1 - flat_x, 3.0, 0.4), trim_col)
        # Sloped flanking steel guardrails following the ramp down to the barricade opening
        ry = sy * (aisle_hw + 5.0)
        rx0, rx1 = stage_x + 8.0, flat_x
        rz0, rz1 = entrance_ramp_z(rx0), entrance_ramp_z(rx1)
        mb.cylinder((rx0, ry, rz0 + 34.0), (rx1, ry, rz1 + 34.0), 1.1, steel_col, segs=6)
        mb.cylinder((rx0, ry, rz0 + 18.0), (rx1, ry, rz1 + 18.0), 0.85, steel_col, segs=5)
        for px in range(int(rx0), int(rx1) + 1, 38):
            pz = entrance_ramp_z(float(px))
            mb.cylinder((float(px), ry, pz - 2.0), (float(px), ry, pz + 35.0), 1.05, dark_steel, segs=6)

    # Elevated backstage curtain & gold-trimmed steel truss entrance arch standing on the stage deck
    az = RAMP_STAGE_Z
    for sy in (-1.0, 1.0):
        mb.box((stage_x - 6.0, sy * (aisle_hw + 10.0), az + 58.0), (16.0, 16.0, 116.0), arch_col)
        mb.box((stage_x + 2.5, sy * (aisle_hw + 10.0), az + 58.0), (2.5, 4.5, 108.0), trim_col)
    mb.box((stage_x - 6.0, 0.0, az + 116.0), (20.0, (aisle_hw + 18.0) * 2.0, 18.0), arch_col)
    mb.box((stage_x + 3.5, 0.0, az + 116.0), (3.0, (aisle_hw + 14.0) * 2.0, 6.0), trim_col)
    # Dark entrance curtain backing behind the arch
    mb.box((stage_x - 14.0, 0.0, az + 54.0), (4.0, aisle_hw * 2.0 + 4.0, 108.0), (0.04, 0.05, 0.09))

    # WRC19.2: Backlit Titantron / Stage Video Header mounted prominently above the entrance archway
    tron_x = stage_x - 4.0
    tron_hw = 92.0
    tron_z0 = az + 128.0
    tron_z1 = az + 220.0
    tron_cz = (tron_z0 + tron_z1) * 0.5
    # Heavy steel housing cabinet & gold broadcast bezel
    mb.box((tron_x - 6.0, 0.0, tron_cz), (12.0, tron_hw * 2.0 + 16.0, (tron_z1 - tron_z0) + 14.0), (0.09, 0.11, 0.16))
    mb.box((tron_x + 0.6, 0.0, tron_z1 + 5.0), (3.2, tron_hw * 2.0 + 18.0, 5.0), trim_col)
    mb.box((tron_x + 0.6, 0.0, tron_z0 - 5.0), (3.2, tron_hw * 2.0 + 18.0, 5.0), trim_col)
    for sy in (-1.0, 1.0):
        # Flanking side truss towers supporting the Titantron + vertical LED accent strips
        ty = sy * (tron_hw + 12.0)
        mb.box((tron_x - 4.0, ty, az + 114.0), (14.0, 12.0, 228.0), dark_steel)
        mb.box((tron_x + 3.5, ty, az + 118.0), (2.2, 4.0, 206.0), (0.38, 0.68, 0.98))
        # Stage light bank pods perched on top of the truss towers
        mb.box((tron_x + 2.0, ty, tron_z1 + 14.0), (10.0, 18.0, 9.0), (0.16, 0.18, 0.22))
        mb.box((tron_x + 7.2, ty, tron_z1 + 14.0), (1.4, 14.0, 5.0), (1.0, 0.94, 0.78))
    # Backlit wide-screen Titantron quad using static-shader channel 2 (wide horizontal promotion logo banner + backlit glow!)
    mb.quad_tex(
        (tron_x + 1.4, -tron_hw, tron_z0),
        (tron_x + 1.4, tron_hw, tron_z0),
        (tron_x + 1.4, tron_hw, tron_z1),
        (tron_x + 1.4, -tron_hw, tron_z1),
        (1.0, 1.0, 1.0),
        uvs=((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)),
        tex_id=2.0,
        n=np.array((1.0, 0.0, 0.0)),
    )

    # 3-tier heavy steel ring steps leading cleanly from floor (z=0) up to ring apron (MAT_H=44)
    step_w = 42.0
    step_d = 12.0
    for k in range(3):
        sh = (k + 1) * (RS.MAT_H / 3.2)
        sx = apron_x - (2 - k) * step_d - step_d * 0.5
        mb.box((sx, 0.0, sh * 0.5), (step_d, step_w, sh), steel_col, top_col=(0.76, 0.79, 0.84))
        # Dark steel anti-slip tread ribs across top of each step
        for tr in (-3.2, 0.0, 3.2):
            mb.box((sx + tr, 0.0, sh + 0.18), (1.1, step_w - 4.0, 0.35), (0.34, 0.37, 0.42))
    return mb


def build_lighting_truss() -> MeshBuilder:
    """WRC19.2: Overhead suspended steel lighting truss rig above the ring + stage spotlight bank."""
    mb = MeshBuilder()
    truss_col = (0.28, 0.31, 0.36)
    housing = (0.12, 0.14, 0.18)
    lamp_warm = (1.0, 0.94, 0.78)
    lamp_cool = (0.72, 0.86, 1.0)
    R = 162.0
    z_rig = 328.0
    z_top = z_rig + 16.0
    corners = [(-R, -R), (R, -R), (R, R), (-R, R)]
    for i in range(4):
        (x0, y0), (x1, y1) = corners[i], corners[(i + 1) % 4]
        # Top & bottom box-truss rails
        mb.cylinder((x0, y0, z_rig), (x1, y1, z_rig), 2.2, truss_col, segs=6)
        mb.cylinder((x0, y0, z_top), (x1, y1, z_top), 2.2, truss_col, segs=6)
        # Diagonal web struts + 4 downward spotlight fixtures per side
        for k in range(6):
            t0, t1 = k / 6.0, (k + 1) / 6.0
            ax, ay = x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0
            bx, by = x0 + (x1 - x0) * t1, y0 + (y1 - y0) * t1
            mb.cylinder((ax, ay, z_rig), (bx, by, z_top), 0.9, truss_col, segs=4)
        for k in range(4):
            u = (k + 0.5) / 4.0
            lx, ly = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
            mb.box((lx, ly, z_rig - 5.5), (10.0, 10.0, 8.0), housing)
            mb.box((lx, ly, z_rig - 9.8), (7.5, 7.5, 1.2), lamp_warm if k % 2 == 0 else lamp_cool)
        # Suspension cables up into the rafters
        mb.cylinder((x0, y0, z_top), (x0, y0, z_top + 180.0), 1.1, (0.18, 0.20, 0.24), segs=4)
    # Cross-beams tying the truss together
    mb.cylinder((-R, 0.0, z_top), (R, 0.0, z_top), 1.8, truss_col, segs=5)
    mb.cylinder((0.0, -R, z_top), (0.0, R, z_top), 1.8, truss_col, segs=5)
    return mb


def build_volumetric_beams() -> MeshBuilder:
    """WRC19.2: Soft volumetric arena spotlight cones descending from the overhead rig & Titantron."""
    mb = MeshBuilder()

    def _cone(top_p, bot_p, r_top: float, r_bot: float, col, segs: int = 10):
        a = np.asarray(top_p, float)
        b = np.asarray(bot_p, float)
        d = b - a
        L = float(np.linalg.norm(d)) or 1.0
        d = d / L
        ref = np.array((1.0, 0.0, 0.0)) if abs(d[2]) > 0.9 else np.array((0.0, 0.0, 1.0))
        u = np.cross(d, ref)
        u /= float(np.linalg.norm(u)) or 1.0
        v = np.cross(d, u)
        for i in range(segs):
            t0 = 2.0 * math.pi * i / segs
            t1 = 2.0 * math.pi * (i + 1) / segs
            n0 = u * math.cos(t0) + v * math.sin(t0)
            n1 = u * math.cos(t1) + v * math.sin(t1)
            a0, a1 = a + n0 * r_top, a + n1 * r_top
            b0, b1 = b + n0 * r_bot, b + n1 * r_bot
            # Encode vertical fade in uv.y (1 at lamp top -> 0 at floor) for soft volumetric shader
            mb.quad_tex(a0, b0, b1, a1, col,
                        uvs=((0.0, 1.0), (0.0, 0.0), (1.0, 0.0), (1.0, 1.0)),
                        tex_id=1.0, n=(n0 + n1) * 0.5)

    # Four subtle warm/cool arena corner beams from the overhead rig toward ring apron corners
    beam_specs = (
        ((-156.0, 156.0, 318.0), (-75.0, 75.0, MAT_H + 10.0), 8.0, 62.0, (0.76, 0.86, 1.0)),
        ((156.0, 156.0, 318.0), (75.0, 75.0, MAT_H + 10.0), 8.0, 62.0, (1.0, 0.90, 0.72)),
        ((-156.0, -156.0, 318.0), (-75.0, -75.0, MAT_H + 10.0), 8.0, 58.0, (1.0, 0.90, 0.72)),
        ((156.0, -156.0, 318.0), (75.0, -75.0, MAT_H + 10.0), 8.0, 58.0, (0.76, 0.86, 1.0)),
        # Twin stage spotlights sweeping down from the Titantron towers onto the entrance ramp
        ((RAMP_STAGE_X + 4.0, -104.0, RAMP_STAGE_Z + 226.0), (-260.0, -18.0, 18.0), 7.0, 52.0, (0.64, 0.82, 1.0)),
        ((RAMP_STAGE_X + 4.0, 104.0, RAMP_STAGE_Z + 226.0), (-260.0, 18.0, 18.0), 7.0, 52.0, (1.0, 0.86, 0.56)),
    )
    for top_p, bot_p, rt, rb, col in beam_specs:
        _cone(top_p, bot_p, rt, rb, col, segs=10)
    return mb


def build_ring_hardware() -> MeshBuilder:
    """Realistic 3D pro-wrestling ring structural hardware:
      - Corner steel post base anchor flanges & brushed steel top caps
      - Heavy metallic turnbuckle tensioners, threaded eyebolts & twin connector rings
      - Dark heavy vinyl retention straps wrapping each padded turnbuckle cushion
      - Under-apron metallic corner guards & lower steel ring frame trim
      - Anti-slip tread ribs & side frame flanges on the ringside corner steel steps
    """
    from render3d import ring_spec as RS
    mb = MeshBuilder()
    H = RS.RING_HALF                  # 120.0 in
    A = RS.RING_HALF + RS.APRON_OUT   # 142.0 in
    Z = RS.MAT_H                      # 44.0 in

    chrome = (0.78, 0.80, 0.84)
    steel_mid = (0.52, 0.55, 0.60)
    gunmetal = (0.16, 0.18, 0.22)
    strap_col = (0.09, 0.095, 0.11)
    pad_cap = (0.20, 0.22, 0.26)
    brass = (0.82, 0.68, 0.26)

    corners = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]
    for sx, sy in corners:
        # Match arena_classic.npz corner post center (±122.5, ±122.5) and turnbuckle pad (±118.5, ±118.5)
        px, py = sx * 122.5, sy * 122.5
        # Corner post heavy bolted base collar flange at canvas height
        mb.cylinder((px, py, Z - 0.5), (px, py, Z + 2.6), 6.2, gunmetal, segs=14, caps=True)
        mb.cylinder((px, py, Z + 2.6), (px, py, Z + 4.2), 5.5, steel_mid, segs=14, caps=True)
        # Brushed steel top cap & rim on top of the post (z ~ 104)
        mb.cylinder((px, py, Z + 59.0), (px, py, Z + 61.2), 5.4, chrome, segs=14, caps=True)
        mb.cylinder((px, py, Z + 61.2), (px, py, Z + 62.2), 4.2, steel_mid, segs=14, caps=True)

        # Inward diagonal unit vector from corner post toward ring center
        ix, iy = -sx * 0.70710678, -sy * 0.70710678
        for rh in RS.ROPE_HEIGHTS:
            rz = Z + rh
            # Steel mounting collar band around the corner post at each rope height
            mb.cylinder((px, py, rz - 1.4), (px, py, rz + 1.4), 5.35, gunmetal, segs=12, caps=True)
            # Heavy steel turnbuckle hook / threaded eyebolt bar from post into the turnbuckle pad
            mb.cylinder((px + ix * 4.5, py + iy * 4.5, rz), (px + ix * 10.5, py + iy * 10.5, rz), 0.75, chrome, segs=8)
            # Central turnbuckle barrel sleeve
            mb.cylinder((px + ix * 5.8, py + iy * 5.8, rz), (px + ix * 8.4, py + iy * 8.4, rz), 1.25, steel_mid, segs=8, caps=True)
            # Dark retention straps wrapping top & bottom of each turnbuckle pad (cleanly on cushion, never clipping post)
            pad_x, pad_y = sx * 117.2, sy * 117.2
            for dz_s in (-3.2, 3.2):
                mb.box((pad_x, pad_y, rz + dz_s), (6.6, 6.6, 1.05), strap_col)
            # Steel twin rope-anchor rings emerging from the pad toward the two adjacent rope lines
            for tx, ty in ((sx * (H - 5.5), sy * H), (sx * H, sy * (H - 5.5))):
                mb.cylinder((pad_x, pad_y, rz), (tx, ty, rz), 0.72, chrome, segs=8)
                mb.cylinder((tx, ty, rz - 0.6), (tx, ty, rz + 0.6), 1.15, gunmetal, segs=8, caps=True)

        # Dark gunmetal steel corner guards running down the 4 vertical apron corners
        ax, ay = sx * (A + 0.7), sy * (A + 0.7)
        mb.box((ax, ay, Z * 0.5 - 0.6), (2.2, 2.2, Z - 1.2), gunmetal)
        # Corner apron-top steel bracket
        mb.box((ax, ay, Z - 0.8), (3.4, 3.4, 2.0), steel_mid)

    # Lower steel frame channel strip at base of apron skirt (grounds the ring firmly onto ringside mats)
    for (x0, y0, x1, y1) in ((-A - 0.9, -A - 0.9, A + 0.9, -A - 0.9),
                             (A + 0.9, -A - 0.9, A + 0.9, A + 0.9),
                             (A + 0.9, A + 0.9, -A - 0.9, A + 0.9),
                             (-A - 0.9, A + 0.9, -A - 0.9, -A - 0.9)):
        mb.cylinder((x0, y0, 1.1), (x1, y1, 1.1), 1.1, gunmetal, segs=6)

    # Corner steel ring steps industrial detail (anti-slip tread ribs & recessed hand-cutout plates)
    step_cy = -108.0
    step_span_y = 30.0
    for sx_t, sz_t in ((177.2, 14.6), (170.5, 29.1), (150.8, 29.1), (161.0, 43.2)):
        mb.box((sx_t, step_cy, sz_t + 0.15), (3.2, step_span_y, 0.32), (0.34, 0.37, 0.42))
        mb.box((sx_t - 1.2, step_cy, sz_t + 0.28), (0.65, step_span_y - 2.0, 0.25), gunmetal)
        mb.box((sx_t + 1.2, step_cy, sz_t + 0.28), (0.65, step_span_y - 2.0, 0.25), gunmetal)
    # Recessed dark steel handle cutouts & structural corner rivets on step side faces
    for sy_face in (-125.25, -90.75):
        mb.box((161.0, sy_face, 35.5), (7.5, 0.5, 2.2), gunmetal)
        mb.box((161.0, sy_face, 21.0), (10.0, 0.5, 2.4), gunmetal)
        mb.box((161.0, sy_face, 8.0), (12.0, 0.5, 2.4), gunmetal)
    return mb


def _oriented_box(mb: MeshBuilder, origin, rx, fy, uz, center, size, col, top_col=None):
    """Add a box defined in local (rx, fy, uz) frame coordinates to `mb`."""
    cx, cy, cz = center
    hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    p = [
        origin + rx * (cx + sx * hx) + fy * (cy + sy * hy) + uz * (cz + sz * hz)
        for sx in (-1.0, 1.0) for sy in (-1.0, 1.0) for sz in (-1.0, 1.0)
    ]
    faces = (
        ((0, 2, 3, 1), col, -rx),
        ((4, 5, 7, 6), col, rx),
        ((0, 1, 5, 4), col, -fy),
        ((2, 6, 7, 3), col, fy),
        ((0, 4, 6, 2), col, -uz),
        ((1, 3, 7, 5), top_col or col, uz),
    )
    for (i0, i1, i2, i3), c, n in faces:
        mb.quad(p[i0], p[i1], p[i2], p[i3], c, n)


def build_announce_desk(x: float, y: float, z: float = 0.0, yaw: float = 0.0, broken: bool = False) -> MeshBuilder:
    """WRC16.1: Ringside broadcast announce desk with gold/crimson fascia, twin monitors & mics."""
    mb = MeshBuilder()
    c, s = math.cos(yaw), math.sin(yaw)
    origin = np.array((float(x), float(y), float(z)), float)
    rx = np.array((c, s, 0.0), float)       # width axis along desk
    fy = np.array((-s, c, 0.0), float)      # depth axis facing the ring
    uz = np.array((0.0, 0.0, 1.0), float)

    skirt = (0.07, 0.08, 0.12)
    top_slate = (0.14, 0.16, 0.21)
    gold = (0.86, 0.68, 0.18)
    crimson = (0.76, 0.15, 0.18)
    mon_body = (0.08, 0.09, 0.12)
    mon_screen = (0.20, 0.44, 0.72)
    chrome = (0.76, 0.79, 0.84)

    if not broken:
        # Draped desk base & beveled broadcast tabletop (88 in wide x 30 in deep x 33 in tall)
        _oriented_box(mb, origin, rx, fy, uz, (0.0, 0.0, 15.5), (84.0, 26.0, 31.0), skirt)
        _oriented_box(mb, origin, rx, fy, uz, (0.0, 0.0, 32.2), (88.0, 30.0, 2.8), top_slate, top_col=(0.18, 0.20, 0.26))
        # Front & back gold/crimson broadcast fascia bands (visible from hard-cam & reverse angles)
        for s_face in (-1.0, 1.0):
            _oriented_box(mb, origin, rx, fy, uz, (0.0, s_face * 13.4, 24.5), (82.0, 1.0, 4.2), gold)
            _oriented_box(mb, origin, rx, fy, uz, (0.0, s_face * 13.3, 18.0), (80.0, 0.8, 3.0), crimson)
            _oriented_box(mb, origin, rx, fy, uz, (0.0, s_face * 13.4, 7.0), (82.0, 1.0, 2.2), gold)
        # Twin recessed broadcast monitors + glowing CRT screens
        for mx in (-22.0, 22.0):
            _oriented_box(mb, origin, rx, fy, uz, (mx, -2.5, 38.0), (16.0, 10.0, 9.0), mon_body)
            _oriented_box(mb, origin, rx, fy, uz, (mx, -7.7, 38.2), (13.0, 0.8, 6.8), mon_screen)
        # Two gooseneck announcer microphones on the desk
        for mx in (-10.0, 10.0):
            p0 = origin + rx * mx + fy * 4.0 + uz * 33.6
            p1 = origin + rx * mx + fy * 1.5 + uz * 40.5
            mb.cylinder(p0, p1, 0.45, chrome, segs=6, caps=True)
            _oriented_box(mb, origin, rx, fy, uz, (mx, 1.2, 41.2), (1.8, 2.4, 1.8), (0.12, 0.13, 0.15))
    else:
        # Smashed broadcast desk: collapsed half-panels, splintered trim & knocked-over monitor
        for side in (-1.0, 1.0):
            tilt_r = rx * 0.94 + uz * (side * 0.34)
            tilt_u = np.cross(tilt_r, fy)
            tilt_u /= np.linalg.norm(tilt_u) or 1.0
            _oriented_box(mb, origin + rx * (side * 22.0) + uz * 7.5, tilt_r, fy, tilt_u,
                          (0.0, 0.0, 0.0), (42.0, 29.0, 3.0), top_slate)
            _oriented_box(mb, origin + rx * (side * 20.0) + uz * 3.0, rx, fy, uz,
                          (0.0, 0.0, 0.0), (36.0, 24.0, 6.0), skirt)
        _oriented_box(mb, origin, rx, fy, uz, (8.0, 14.0, 1.5), (34.0, 3.0, 2.0), gold)
        _oriented_box(mb, origin, rx, fy, uz, (-18.0, 10.0, 4.5), (14.0, 10.0, 8.0), mon_body)
    return mb


def build_weapon(kind: str, pos, forward, up=(0.0, 0.0, 1.0)) -> MeshBuilder:
    """WRC16.1: Low-poly 3D ringside weapon mesh oriented in the wrestler's hand frame."""
    mb = MeshBuilder()
    k = str(kind or "").lower()
    origin = np.asarray(pos, float)
    fy = np.asarray(forward, float)
    fn = float(np.linalg.norm(fy))
    fy = fy / fn if fn > 1e-5 else np.array((1.0, 0.0, 0.0), float)
    uz = np.asarray(up, float)
    un = float(np.linalg.norm(uz))
    uz = uz / un if un > 1e-5 else np.array((0.0, 0.0, 1.0), float)
    if abs(float(np.dot(fy, uz))) > 0.96:
        uz = np.array((0.0, 0.0, 1.0), float) if abs(fy[2]) < 0.9 else np.array((1.0, 0.0, 0.0), float)
    rx = np.cross(fy, uz)
    rx /= float(np.linalg.norm(rx)) or 1.0
    uz = np.cross(rx, fy)
    uz /= float(np.linalg.norm(uz)) or 1.0

    def _pt(lx: float, ly: float, lz: float):
        return origin + rx * lx + fy * ly + uz * lz

    if "kendo" in k:
        # 42-inch bamboo kendo stick with dark wrapped handle and black tie bands
        grip = (0.14, 0.12, 0.11)
        bamboo = (0.82, 0.68, 0.38)
        band = (0.18, 0.14, 0.10)
        mb.cylinder(_pt(0.0, -5.0, 0.0), _pt(0.0, 6.0, 0.0), 1.15, grip, segs=8, caps=True)
        mb.cylinder(_pt(0.0, 6.0, 0.0), _pt(0.0, 38.0, 0.0), 0.95, bamboo, segs=8, caps=True)
        for by in (14.0, 26.0, 36.5):
            mb.cylinder(_pt(0.0, by - 0.8, 0.0), _pt(0.0, by + 0.8, 0.0), 1.06, band, segs=8)
    elif "trash" in k or "can" in k:
        # Corrugated galvanized steel trash can held by its side handle
        galv = (0.68, 0.72, 0.77)
        rim = (0.82, 0.85, 0.90)
        dark = (0.20, 0.22, 0.26)
        mb.cylinder(_pt(0.0, 10.0, -11.0), _pt(0.0, 10.0, 11.0), 7.4, galv, segs=12, caps=True)
        for rz in (-7.0, 0.0, 7.0, 10.6):
            mb.cylinder(_pt(0.0, 10.0, rz - 0.55), _pt(0.0, 10.0, rz + 0.55), 7.85, rim, segs=12)
        mb.cylinder(_pt(0.0, 10.0, 10.8), _pt(0.0, 10.0, 11.2), 6.6, dark, segs=12, caps=True)
        # Side grip handle right at the hand origin
        mb.cylinder(_pt(0.0, 0.8, -3.5), _pt(0.0, 0.8, 3.5), 0.7, rim, segs=6, caps=True)
        mb.cylinder(_pt(0.0, 0.8, -3.5), _pt(0.0, 3.2, -3.5), 0.6, rim, segs=6)
        mb.cylinder(_pt(0.0, 0.8, 3.5), _pt(0.0, 3.2, 3.5), 0.6, rim, segs=6)
    elif "megaphone" in k:
        # WRC19.3: Jimmy Hart's signature red & white megaphone
        red = (0.86, 0.14, 0.16)
        white = (0.94, 0.94, 0.96)
        dark = (0.16, 0.16, 0.20)
        mb.cylinder(_pt(0.0, 0.0, -5.0), _pt(0.0, 0.0, 1.0), 0.9, dark, segs=8, caps=True)
        mb.cylinder(_pt(0.0, -2.0, 1.5), _pt(0.0, 4.0, 1.5), 2.1, red, segs=10, caps=True)
        mb.cylinder(_pt(0.0, 4.0, 1.5), _pt(0.0, 10.5, 1.5), 3.6, white, segs=12, caps=True)
        mb.cylinder(_pt(0.0, 10.0, 1.5), _pt(0.0, 11.2, 1.5), 4.1, red, segs=12)
    elif "urn" in k:
        # WRC19.3: Paul Bearer's gleaming golden Urn
        gold = (0.94, 0.76, 0.22)
        gold_d = (0.72, 0.56, 0.14)
        mb.cylinder(_pt(0.0, 1.0, -4.0), _pt(0.0, 1.0, -1.5), 3.2, gold_d, segs=10, caps=True)
        mb.cylinder(_pt(0.0, 1.0, -1.5), _pt(0.0, 1.0, 7.5), 4.4, gold, segs=12, caps=True)
        mb.cylinder(_pt(0.0, 1.0, 7.5), _pt(0.0, 1.0, 10.5), 2.8, gold_d, segs=10, caps=True)
        mb.cylinder(_pt(0.0, 1.0, 10.5), _pt(0.0, 1.0, 12.2), 1.4, gold, segs=8, caps=True)
    elif "bell" in k or "hammer" in k:
        # Wooden mallet handle + heavy brass/steel ring-bell hammer head
        wood = (0.48, 0.28, 0.14)
        brass = (0.86, 0.70, 0.24)
        mb.cylinder(_pt(0.0, -4.0, 0.0), _pt(0.0, 16.0, 0.0), 0.85, wood, segs=8, caps=True)
        mb.cylinder(_pt(-4.8, 16.0, 0.0), _pt(4.8, 16.0, 0.0), 2.3, brass, segs=10, caps=True)
    else:
        # Classic folded steel chair (default): twin rails, backrest plate, folded seat pan & braces
        steel = (0.24, 0.27, 0.32)
        rail = (0.64, 0.68, 0.74)
        seat = (0.16, 0.18, 0.23)
        # Left & right tubular frame rails extending forward from grip
        for sx in (-8.5, 8.5):
            mb.cylinder(_pt(sx, -2.0, 0.0), _pt(sx, 31.0, 0.0), 0.85, rail, segs=6, caps=True)
        # Top curved grip bar, middle hinge bar & bottom foot bar
        mb.cylinder(_pt(-8.5, -2.0, 0.0), _pt(8.5, -2.0, 0.0), 0.85, rail, segs=6)
        mb.cylinder(_pt(-8.5, 13.0, 0.0), _pt(8.5, 13.0, 0.0), 0.75, rail, segs=6)
        mb.cylinder(_pt(-8.5, 29.0, 0.0), _pt(8.5, 29.0, 0.0), 0.70, rail, segs=6)
        # Backrest panel & folded steel seat pan
        _oriented_box(mb, origin, rx, fy, uz, (0.0, 4.5, 0.0), (16.2, 8.0, 1.5), steel, top_col=(0.30, 0.34, 0.40))
        _oriented_box(mb, origin, rx, fy, uz, (0.0, 19.5, 0.3), (15.8, 13.5, 1.6), seat, top_col=steel)
    return mb
