"""Build the 3D arena (ring + ringside + seating) in Blender and export it for the runtime renderer.

    blender --background --factory-startup --python tools/blender3d/export_arena.py

Writes assets/models3d/arena_classic.npz with one merged static triangle list:
  pos (N,3) norm (N,3) uv (N,2) col (N,3) tex (N,) — tex is a ring_spec.TEX_* id.

Ropes are not exported: the runtime builds them each frame so they can sag and bounce.
Measurements come from src/render3d/ring_spec.py. All geometry and colours are our own.
"""
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "render3d"))
import ring_spec as RS  # noqa: E402

OUT = ROOT / "assets" / "models3d" / "arena_classic.npz"

POST_COVER = (0.20, 0.22, 0.52)
TURNBUCKLE = (0.88, 0.89, 0.92)
STEEL = (0.62, 0.64, 0.68)
STEEL_DARK = (0.36, 0.38, 0.42)
FLOOR_MAT = (0.10, 0.11, 0.13)
ARENA_FLOOR = (0.05, 0.14, 0.11)
RISER = (0.08, 0.09, 0.11)
SEAT = (0.16, 0.10, 0.12)
APRON_LIP = (0.80, 0.82, 0.86)


class Collector:
    def __init__(self):
        self.parts = []

    def add_bm(self, bm, col, tex=RS.TEX_NONE, uv_fn=None, smooth=False):
        """Triangulate a bmesh and append its triangles (world space)."""
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        me = bpy.data.meshes.new("_tmp")
        bm.to_mesh(me)
        bm.free()
        me.polygons.foreach_set("use_smooth", [smooth] * len(me.polygons))
        me.update()
        me.calc_loop_triangles()
        n_t = len(me.loop_triangles)
        tri_v = np.zeros(n_t * 3, dtype=np.int32)
        tri_l = np.zeros(n_t * 3, dtype=np.int32)
        me.loop_triangles.foreach_get("vertices", tri_v)
        me.loop_triangles.foreach_get("loops", tri_l)
        co = np.zeros(len(me.vertices) * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        cn = np.array([c.vector[:] for c in me.corner_normals], dtype=np.float32)
        pos = co[tri_v]
        nrm = cn[tri_l]
        uv = uv_fn(pos, nrm) if uv_fn else np.zeros((len(pos), 2), dtype=np.float32)
        colv = np.tile(np.asarray(col, dtype=np.float32), (len(pos), 1)) if np.ndim(col) == 1 else col
        self.parts.append((pos, nrm, uv.astype(np.float32), colv.astype(np.float32),
                           np.full(len(pos), tex, dtype=np.float32)))
        bpy.data.meshes.remove(me)

    def save(self, path):
        pos = np.concatenate([p[0] for p in self.parts])
        nrm = np.concatenate([p[1] for p in self.parts])
        uv = np.concatenate([p[2] for p in self.parts])
        col = np.concatenate([p[3] for p in self.parts])
        tex = np.concatenate([p[4] for p in self.parts])
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, pos=pos, norm=nrm, uv=uv, col=col, tex=tex)
        print(f"[export-arena] {path.name}: {len(pos) // 3:,} tris, {path.stat().st_size / 1048576:.2f} MB")


def rbox(center, size, bevel=0.0, segs=2, rot_z=0.0):
    bm = bmesh.new()
    m = Matrix.Translation(Vector(center)) @ Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Diagonal((*size, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=bm.edges[:] + bm.verts[:], offset=bevel, segments=segs,
                        profile=0.5, affect="EDGES", clamp_overlap=True)
    return bm


def cyl(a, b, r, segs=16, cap=True):
    a, b = Vector(a), Vector(b)
    d = b - a
    bm = bmesh.new()
    q = d.normalized().to_track_quat("Z", "Y")
    m = Matrix.Translation((a + b) * 0.5) @ q.to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=segs, radius1=r, radius2=r,
                          depth=d.length, matrix=m)
    return bm


def grid(x0, y0, x1, y1, z, nx, ny):
    bm = bmesh.new()
    verts = [[bm.verts.new((x0 + (x1 - x0) * i / nx, y0 + (y1 - y0) * j / ny, z)) for j in range(ny + 1)]
             for i in range(nx + 1)]
    for i in range(nx):
        for j in range(ny):
            bm.faces.new((verts[i][j], verts[i + 1][j], verts[i + 1][j + 1], verts[i][j + 1]))
    return bm


def build(c: Collector):
    H, A, Z = RS.RING_HALF, RS.APRON_HALF, RS.MAT_H

    # 1. Mat + apron top (one textured canvas). A shallow dip toward the centre reads as padding.
    def mat_uv(pos, _n):
        return np.stack(((pos[:, 0] + A) / (2 * A), (pos[:, 1] + A) / (2 * A)), axis=1)
    bm = grid(-A, -A, A, A, Z, 40, 40)
    for v in bm.verts:
        r = max(abs(v.co.x), abs(v.co.y)) / H
        if r < 1.0:
            v.co.z -= 0.35 * (1.0 - r * r)
    c.add_bm(bm, (1.0, 1.0, 1.0), RS.TEX_MAT, mat_uv, smooth=True)

    # Rolled apron lip around the canvas edge.
    for i, (p0, p1) in enumerate((((-A, -A), (A, -A)), ((A, -A), (A, A)), ((A, A), (-A, A)), ((-A, A), (-A, -A)))):
        c.add_bm(cyl((p0[0], p0[1], Z - 0.9), (p1[0], p1[1], Z - 0.9), 1.0, segs=10), APRON_LIP, smooth=True)

    # 2. Apron skirt: four textured sides from the floor to under the lip; gentle cloth ripples.
    for side in range(4):
        ang = side * math.pi / 2.0
        ca, sa = math.cos(ang), math.sin(ang)
        bm = bmesh.new()
        nx, nz = 48, 4
        rows = []
        for i in range(nx + 1):
            t = i / nx
            u = -A + 2 * A * t
            col_v = []
            for k in range(nz + 1):
                zz = (Z - 1.8) * k / nz
                ripple = 0.35 * math.sin(t * 61.0) * (1.0 - k / nz)
                x, y = u, -A - 0.6 - ripple
                col_v.append(bm.verts.new((x * ca - y * sa, x * sa + y * ca, zz)))
            rows.append(col_v)
        for i in range(nx):
            for k in range(nz):
                bm.faces.new((rows[i][k], rows[i + 1][k], rows[i + 1][k + 1], rows[i][k + 1]))

        def apron_uv(pos, _n, ca=ca, sa=sa):
            x_local = pos[:, 0] * ca + pos[:, 1] * sa
            return np.stack(((x_local + A) / (2 * A), pos[:, 2] / (Z - 1.8)), axis=1)
        c.add_bm(bm, (1.0, 1.0, 1.0), RS.TEX_APRON, apron_uv, smooth=True)

    # 3. Posts with padded covers, and turnbuckle connectors where the ropes tie in.
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        px, py = sx * (H + RS.POST_INSET), sy * (H + RS.POST_INSET)
        c.add_bm(cyl((px, py, 0.0), (px, py, Z + RS.POST_H), RS.POST_R, segs=20), STEEL_DARK, smooth=True)
        c.add_bm(rbox((px, py, Z + RS.POST_H * 0.5 + 1.0), (8.4, 8.4, RS.POST_H + 2.0), bevel=2.2, segs=3,
                      rot_z=math.pi / 4), POST_COVER, smooth=True)
        for rh in RS.ROPE_HEIGHTS:
            tx, ty = sx * (H - 1.5), sy * (H - 1.5)
            c.add_bm(rbox((tx, ty, Z + rh), RS.PAD_SIZE, bevel=1.6, segs=3, rot_z=math.pi / 4),
                     TURNBUCKLE, smooth=True)

    # 4. Steel ring steps at the near-right corner.
    sx0, sy0 = A + 18.0, -A + 34.0
    for k, (h, d) in enumerate(((Z * 0.33, 40.0), (Z * 0.66, 27.0), (Z * 0.98, 14.0))):
        c.add_bm(rbox((sx0 - 13.0 + d / 2 - 7.0 + 7.0 * k, sy0, h / 2), (d, 34.0, h), bevel=1.2, segs=2),
                 STEEL if k % 2 == 0 else (0.56, 0.58, 0.62))

    # 5. Ringside floor mats (tiles with alternating tone) and the arena floor.
    F = RS.FLOOR_HALF
    tile = 48.0
    n = int(math.ceil(2 * F / tile))
    for i in range(n):
        for j in range(n):
            x0, y0 = -F + i * tile, -F + j * tile
            cx, cy = x0 + tile / 2, y0 + tile / 2
            if max(abs(cx), abs(cy)) < A - 2.0:
                continue
            tone = 1.0 + (0.12 if (i + j) % 2 else -0.05)
            colr = tuple(v * tone for v in FLOOR_MAT)
            c.add_bm(rbox((cx, cy, 0.9), (tile - 0.6, tile - 0.6, 1.8), bevel=0.5, segs=1), colr)
    big = 3200.0
    c.add_bm(grid(-big, -big, big, big, -0.2, 1, 1), ARENA_FLOOR)

    # 6. Steel-rail barricade: posts, three rails, and a floor foot per section.
    B = RS.BARRICADE_DIST
    corners = [(-B, -B), (B, -B), (B, B), (-B, B)]
    for i in range(4):
        (x0, y0), (x1, y1) = corners[i], corners[(i + 1) % 4]
        L = math.hypot(x1 - x0, y1 - y0)
        nsec = int(L // 64.0)
        for k in range(nsec + 1):
            t = k / nsec
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            c.add_bm(cyl((x, y, 0.0), (x, y, RS.BARRICADE_H), 1.3, segs=10), STEEL, smooth=True)
            c.add_bm(rbox((x, y, 0.8), (10.0, 10.0, 1.6), bevel=0.4, segs=1), STEEL_DARK)
        for rz in (14.0, 29.0, RS.BARRICADE_H):
            c.add_bm(cyl((x0, y0, rz), (x1, y1, rz), 1.0 if rz < RS.BARRICADE_H else 1.5, segs=10), STEEL,
                     smooth=True)

    # 7. Tiered seating risers (the crowd billboards stand on these at runtime).
    for side in range(4):
        ang = side * math.pi / 2.0
        ca, sa = math.cos(ang), math.sin(ang)
        for row in range(RS.CROWD_ROWS):
            d = RS.CROWD_FIRST + row * RS.CROWD_ROW_DEPTH
            z_top = row * RS.CROWD_ROW_RISE
            span = d + RS.CROWD_ROW_DEPTH
            cx_l, cy_l = 0.0, -(d + RS.CROWD_ROW_DEPTH * 0.5)
            cx, cy = cx_l * ca - cy_l * sa, cx_l * sa + cy_l * ca
            size = (2 * span, RS.CROWD_ROW_DEPTH, max(1.0, z_top + 0.01))
            c.add_bm(rbox((cx, cy, size[2] / 2), size, rot_z=ang), RISER)
            # seat-back strip
            by_l = -(d + RS.CROWD_ROW_DEPTH * 0.85)
            bx, by = -by_l * sa, by_l * ca
            c.add_bm(rbox((bx, by, z_top + 8.0), (2 * span, 3.0, 16.0), rot_z=ang), SEAT)

    # 8. Hanging vertical banner above the far crowd.
    bw, bh = 46.0, 184.0
    bx, by, bz = -RS.BARRICADE_DIST * 0.35, RS.BARRICADE_DIST + 120.0, 210.0
    bm = grid(-bw / 2, 0.0, bw / 2, 0.0, 0.0, 1, 1)
    bm.free()
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in ((bx - bw / 2, by, bz), (bx + bw / 2, by, bz),
                                    (bx + bw / 2, by, bz + bh), (bx - bw / 2, by, bz + bh))]
    bm.faces.new(vs)

    def banner_uv(pos, _n):
        return np.stack(((pos[:, 0] - (bx - bw / 2)) / bw, (pos[:, 2] - bz) / bh), axis=1)
    c.add_bm(bm, (1.0, 1.0, 1.0), RS.TEX_BANNER, banner_uv)
    c.add_bm(cyl((bx - bw / 2 - 2, by, bz + bh + 1), (bx + bw / 2 + 2, by, bz + bh + 1), 1.2, segs=8), STEEL_DARK)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    c = Collector()
    build(c)
    c.save(OUT)


if __name__ == "__main__":
    main()
