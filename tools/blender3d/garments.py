"""Real 3D baseball uniform, cloth folds, headgear, footwear, and equipment builder (Blender bmesh).

Builds separate, tailored, anatomically conformed 3D meshes over our CC0 MPFB athletic human
base mesh — eliminating both capsule puppets and jagged triangle-mask clothing boundaries:
  - Tailored draped baseball jersey with smooth analytical V-neck + 3D piping trim, raised
    button placket + 5 sculpted buttons, loose cuffed sleeves with crisp piping rings, waist
    blouse over belt, sculpted WSB '98-style directional cloth folds, and real chest & back
    decal UV panels for runtime numbers, arched surnames, and team wordmarks.
  - 3/4 compression undershirt sleeves + smooth crew collar peeking cleanly inside the V-neck.
  - Relaxed tailored baseball pants with sculpted twill creases, smooth 3D outer-leg piping,
    elastic knee cuff, smooth 36-segment 3D leather belt + metallic buckle + 6 raised belt loops.
  - Knit baseball socks / stirrups with crisp double horizontal team stripes.
  - Molded athletic baseball cleats (Taubin-smoothed vamp, midsole trim, dark cleated outsole).
  - Anatomically fitted pro single-flap batting helmet (sleek polycarbonate shell, curved bill,
    contoured ear flap with ear vent) & structured MLB 59FIFTY 6-panel cap with curved visor.
  - Realistic eyeballs (natural sclera + crisp iris/pupil), brow-surface sculpted eyebrows, and
    cleanly cropped athletic hair (zero ear overlap, zero helmet/cap poke-through).
  - Properly scaled & oriented 5-stall laced leather fielder's glove, round catcher's mitt,
    turned ash wood bat, parametric MLB catcher chest protector + articulated shin guards,
    and curved padded wire facemasks for catcher and plate umpire.
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, kdtree

# Material indices matching Front Page Sports Baseball Pro's render/figure3d.py MATERIALS order,
# plus Phase 4 extended uniform trim slots (indices 13..17, backward-compatible with runtime LUT):
MATERIALS = [
    "jersey", "pants", "sock", "shoe", "skin", "helmet", "stripe",
    "mask", "glove", "ball", "belt", "hair", "hat",
    "trim_placket", "trim_cuff", "trim_pant", "cap_bill", "undershirt",
]
MAT_IDX = {name: i for i, name in enumerate(MATERIALS)}


def _add_all_materials(me):
    for name in MATERIALS:
        me.materials.append(bpy.data.materials[name])


def _bm_to_np(bm):
    """Safely extract (verts, faces) from a bmesh, ALWAYS updating vertex indices first!"""
    bm.verts.index_update()
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    verts = np.array([v.co[:] for v in bm.verts], dtype=np.float64)
    faces = [tuple(v.index for v in f.verts) for f in bm.faces if len(f.verts) >= 3]
    return verts, faces


def _set_tint(me, values=None):
    """Per-vertex shading multiplier (`tint` float color attribute, default 1.0)."""
    n = len(me.vertices)
    t = np.ones(n, dtype=np.float32) if values is None else np.asarray(values, dtype=np.float32)
    rgba = np.ones(n * 4, dtype=np.float32)
    rgba[0::4], rgba[1::4], rgba[2::4] = t, t, t
    ca = me.color_attributes.get("tint")
    if ca is None:
        ca = me.color_attributes.new("tint", "FLOAT_COLOR", "POINT")
    ca.data.foreach_set("color", rgba)


def _set_decal(me, du=None, dv=None, dkind=None):
    """Face-corner (`CORNER`) decal UV attribute (`decal` float RGBA: R=(u+1)/2, G=(v+1)/2,
    B=kind/255, A=mask). Assigning per face-corner ensures triangles outside the panel stay
    strictly (0,0,0,0) with zero cross-boundary UV interpolation bleed!"""
    n_loops = len(me.loops)
    rgba = np.zeros(n_loops * 4, dtype=np.float32)
    if du is not None and dv is not None and dkind is not None:
        du_a = np.asarray(du, dtype=np.float32)
        dv_a = np.asarray(dv, dtype=np.float32)
        dk_a = np.asarray(dkind, dtype=np.float32)
        for poly in me.polygons:
            v_ids = list(poly.vertices)
            ks = dk_a[v_ids]
            # Only stamp faces where every corner belongs to the same active decal panel!
            if np.all(ks > 0.5) and float(ks.max() - ks.min()) < 1.0:
                k_val = float(ks[0]) / 255.0
                for li in poly.loop_indices:
                    vi = me.loops[li].vertex_index
                    base = li * 4
                    rgba[base] = float(np.clip((du_a[vi] + 1.0) * 0.5, 0.0, 1.0))
                    rgba[base + 1] = float(np.clip((dv_a[vi] + 1.0) * 0.5, 0.0, 1.0))
                    rgba[base + 2] = k_val
                    rgba[base + 3] = 1.0
    ca = me.color_attributes.get("decal")
    if ca is None:
        ca = me.color_attributes.new("decal", "FLOAT_COLOR", "CORNER")
    ca.data.foreach_set("color", rgba)


def _set_pattern(me, pat_coord=None, pat_mask=None, pat_regions=None):
    """Face-corner (`CORNER`) garment pinstripe coordinate attribute (`pattern` RGBA:
    R=coord_norm, G=mask). Supports either flat `(pat_coord, pat_mask)` or periodic multi-region
    cylindrical specs `pat_regions=(coords_by_region, poly_region, mask, period_in)` so torso,
    sleeves, and pant legs each unwrap cleanly around 360° with zero branch-cut or seam bleed."""
    n_loops = len(me.loops)
    rgba = np.zeros(n_loops * 4, dtype=np.float32)
    rgba[3::4] = 1.0
    if pat_regions is not None:
        coords_by_r, poly_r, mask_a, periods = pat_regions
        mask_arr = np.asarray(mask_a, dtype=np.float32)
        for poly in me.polygons:
            v_ids = list(poly.vertices)
            if not np.all(mask_arr[v_ids] > 0.5):
                continue
            r = int(poly_r[poly.index])
            c_arr = coords_by_r[r]
            period = float(periods[r])
            c0 = float(c_arr[v_ids[0]])
            for li in poly.loop_indices:
                vi = me.loops[li].vertex_index
                c = float(c_arr[vi])
                if period > 0.0:
                    c = c0 + ((c - c0 + 0.5 * period) % period - 0.5 * period)
                base = li * 4
                rgba[base] = float(np.clip(c / 48.0 + 0.5, 0.0, 1.0))
                rgba[base + 1] = 1.0
    elif pat_coord is not None and pat_mask is not None:
        c_arr = np.asarray(pat_coord, dtype=np.float32)
        m_arr = np.asarray(pat_mask, dtype=np.float32)
        for poly in me.polygons:
            v_ids = list(poly.vertices)
            if not np.all(m_arr[v_ids] > 0.5):
                continue
            for li in poly.loop_indices:
                vi = me.loops[li].vertex_index
                base = li * 4
                rgba[base] = float(np.clip(c_arr[vi] / 48.0 + 0.5, 0.0, 1.0))
                rgba[base + 1] = float(np.clip(m_arr[vi], 0.0, 1.0))
    ca = me.color_attributes.get("pattern")
    if ca is None:
        ca = me.color_attributes.new("pattern", "FLOAT_COLOR", "CORNER")
    ca.data.foreach_set("color", rgba)


def _new_mesh_obj(name, verts, faces, mat_indices, parent=None, tint=None, decal=None, pattern=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    _add_all_materials(me)
    if isinstance(mat_indices, int):
        mat_arr = np.full(len(me.polygons), mat_indices, dtype=np.int32)
    else:
        mat_arr = np.asarray(mat_indices, dtype=np.int32)
    me.polygons.foreach_set("material_index", mat_arr)
    if smooth:
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    _set_tint(me, tint)
    if decal is not None:
        _set_decal(me, *decal)
    else:
        _set_decal(me)
    if pattern is not None:
        if len(pattern) == 4:
            _set_pattern(me, pat_regions=pattern)
        else:
            _set_pattern(me, *pattern)
    else:
        _set_pattern(me)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    return ob


def _assign_weights(ob, bone_names, W, arm):
    """Attach vertex weights (N_verts, N_bones) + rock-solid dual-quaternion Armature deform."""
    for bi, bname in enumerate(bone_names):
        nz = np.nonzero(W[:, bi] > 0.004)[0]
        if len(nz):
            vg = ob.vertex_groups.new(name=bname)
            for vi in nz:
                vg.add([int(vi)], float(W[vi, bi]), "REPLACE")
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    mod.use_deform_preserve_volume = True


def _build_kdtree(verts):
    tree = kdtree.KDTree(len(verts))
    for i, p in enumerate(verts):
        tree.insert(Vector(p), i)
    tree.balance()
    return tree


def smooth_anatomical_weights(mh_data, iters=6, alpha=0.52):
    """RC45: Smooth hard weight borders across shoulder, belt/waist, hip, and knee zones
    so body, jersey, and pants deform together with zero pinch, bulge, or cloth poke-through."""
    V = mh_data["body_verts"]
    F = mh_data["body_faces"]
    W = mh_data["weights"].astype(np.float64).copy()
    j = mh_data["joints"]
    n = len(V)

    belt_z = float(j["pelvis"][2]) + 1.9
    hip_z = 0.5 * (float(j["l-upper-leg"][2]) + float(j["r-upper-leg"][2]))
    knee_z = 0.5 * (float(j["l-knee"][2]) + float(j["r-knee"][2]))
    sh_l, sh_r = j["l-shoulder"], j["r-shoulder"]

    # Smooth zone strength mask in [0, 1] centered on the 4 major joint deformation transitions
    m_sh_l = np.exp(-((np.linalg.norm(V - sh_l, axis=1) / 6.2) ** 2))
    m_sh_r = np.exp(-((np.linalg.norm(V - sh_r, axis=1) / 6.2) ** 2))
    m_belt = np.exp(-(((V[:, 2] - belt_z) / 5.2) ** 2)) * (np.abs(V[:, 0]) < 12.0)
    m_hip = np.exp(-(((V[:, 2] - hip_z) / 5.4) ** 2)) * (np.abs(V[:, 0]) < 12.0)
    m_knee = np.exp(-(((V[:, 2] - knee_z) / 4.2) ** 2)) * (np.abs(V[:, 0]) < 12.0)
    zone_m = np.clip(np.maximum.reduce([m_sh_l, m_sh_r, m_belt, m_hip, m_knee]), 0.0, 1.0)

    adj = [set() for _ in range(n)]
    for f in F:
        k = len(f)
        for i in range(k):
            a, b = f[i], f[(i + 1) % k]
            adj[a].add(b)
            adj[b].add(a)
    nbrs = [np.fromiter(s, dtype=np.int64) for s in adj]

    active = np.nonzero(zone_m > 0.02)[0]
    for _ in range(iters):
        W_next = W.copy()
        for vi in active:
            nb = nbrs[vi]
            if len(nb):
                k_blend = float(alpha * zone_m[vi])
                W_next[vi] = (1.0 - k_blend) * W[vi] + k_blend * W[nb].mean(axis=0)
        W = W_next

    # Keep top-4 smooth weights and renormalize so GPU 4-weight skinning matches Blender 1:1
    W[W < 1e-4] = 0.0
    W /= np.maximum(W.sum(axis=1, keepdims=True), 1e-8)
    mh_data["weights"] = W.astype(np.float32)

    # RC45: Subtle athletic hip/seat taper applied directly to body_verts so body & pants stay 100% flush (zero poke-through!)
    V_shaped = V.copy()
    hip_band = np.exp(-(((V_shaped[:, 2] - (hip_z + 1.0)) / 5.2) ** 2))
    outer_x = np.clip((np.abs(V_shaped[:, 0]) - 3.4) / 3.8, 0.0, 1.0)
    V_shaped[:, 0] -= np.sign(V_shaped[:, 0]) * (0.32 * hip_band * outer_x)
    rear_y = np.clip((-V_shaped[:, 1] - 1.5) / 3.5, 0.0, 1.0)
    V_shaped[:, 1] += 0.22 * hip_band * rear_y
    mh_data["body_verts"] = V_shaped
    return mh_data["weights"]


def _transfer_weights(verts, src_verts, src_weights, tree=None):
    """Smooth 8-NN IDW weight transfer from the smoothed MPFB body mesh onto a conformed garment."""
    if tree is None:
        tree = _build_kdtree(src_verts)
    W = np.zeros((len(verts), src_weights.shape[1]), dtype=np.float32)
    for i, p in enumerate(verts):
        near = tree.find_n(Vector(p), 8)
        ws = [1.0 / (d + 0.14) ** 2 for _co, _idx, d in near]
        tot = sum(ws)
        for (_co, idx, _d), w in zip(near, ws):
            W[i] += src_weights[idx] * (w / tot)
    W /= np.maximum(W.sum(axis=1, keepdims=True), 1e-6)
    return W


def _project_to_surface(pts, src_verts, src_normals, tree, offset=0.0):
    """Snap 3D query points onto the nearest surface vertex + outward offset along local normal."""
    out = np.zeros((len(pts), 3), dtype=np.float64)
    for i, p in enumerate(pts):
        near = tree.find_n(Vector(p), 6)
        ws = np.array([1.0 / (d + 0.12) ** 2 for _co, _idx, d in near], dtype=np.float64)
        ws /= ws.sum()
        pos = sum(w * src_verts[idx] for (_co, idx, _d), w in zip(near, ws))
        nrm = sum(w * src_normals[idx] for (_co, idx, _d), w in zip(near, ws))
        nl = np.linalg.norm(nrm)
        if nl > 1e-6:
            nrm /= nl
        out[i] = pos + nrm * offset
    return out


def _compute_vertex_normals(verts, faces):
    N = np.zeros_like(verts, dtype=np.float64)
    for f in faces:
        v0, v1, v2 = verts[f[0]], verts[f[1]], verts[f[2]]
        fn = np.cross(v1 - v0, v2 - v0)
        for vi in f:
            N[vi] += fn
    lens = np.linalg.norm(N, axis=1, keepdims=True)
    return N / np.maximum(lens, 1e-9)


def _taubin_smooth(verts, faces, iters=5, lam=0.45, mu=-0.47, mask=None):
    """Volume-preserving Taubin smoothing in pure numpy."""
    V = np.asarray(verts, dtype=np.float64).copy()
    n = len(V)
    adj = [set() for _ in range(n)]
    for f in faces:
        k = len(f)
        for i in range(k):
            a, b = f[i], f[(i + 1) % k]
            adj[a].add(b)
            adj[b].add(a)
    nbrs = [np.fromiter(s, dtype=np.int64) for s in adj]
    for _ in range(iters):
        for w in (lam, mu):
            dV = np.zeros_like(V)
            for i, nb in enumerate(nbrs):
                if len(nb) and (mask is None or mask[i]):
                    dV[i] = V[nb].mean(axis=0) - V[i]
            V += w * dV
    return V


def _thicken_shell(verts, faces, mat_indices, weights=None, thickness=0.14, offset=-1.0, decal=None, rim_mat=None):
    """Bake watertight shell thickness + rim quads directly in rest pose (no runtime Solidify modifier)."""
    V = np.asarray(verts, dtype=np.float64)
    n = len(V)
    N = _compute_vertex_normals(V, faces)
    shift_out = 0.5 * (1.0 + offset) * thickness
    shift_in = shift_out - thickness
    V_out = V + N * shift_out
    V_in = V + N * shift_in
    V_all = np.vstack([V_out, V_in])

    if isinstance(mat_indices, int):
        f_mats = [mat_indices] * len(faces)
    else:
        f_mats = list(mat_indices)

    all_faces = list(faces)
    all_mats = list(f_mats)

    for f, m in zip(faces, f_mats):
        all_faces.append(tuple(int(vi) + n for vi in reversed(f)))
        all_mats.append(m if rim_mat is None else rim_mat)

    edge_count = {}
    edge_mat = {}
    for f, m in zip(faces, f_mats):
        k = len(f)
        for i in range(k):
            a, b = f[i], f[(i + 1) % k]
            key = (a, b) if a < b else (b, a)
            edge_count[key] = edge_count.get(key, 0) + 1
            edge_mat[(a, b)] = m
    for (a, b), m in edge_mat.items():
        key = (a, b) if a < b else (b, a)
        if edge_count[key] == 1:
            all_faces.append((a, a + n, b + n, b))
            all_mats.append(m if rim_mat is None else rim_mat)

    W_all = np.vstack([weights, weights]) if weights is not None else None
    if decal is not None:
        du, dv, dk = decal
        zeros = np.zeros_like(du)
        dec_all = (np.concatenate([du, zeros]), np.concatenate([dv, zeros]), np.concatenate([dk, zeros]))
    else:
        dec_all = None
    return V_all, all_faces, np.asarray(all_mats, dtype=np.int32), W_all, dec_all


def _extract_submesh(body_verts, body_faces, body_weights, face_mask):
    sel_faces = [f for f, keep in zip(body_faces, face_mask) if keep]
    used = np.array(sorted({vi for f in sel_faces for vi in f}), dtype=np.int64)
    remap = np.full(len(body_verts), -1, dtype=np.int64)
    remap[used] = np.arange(len(used), dtype=np.int64)
    sub_v = body_verts[used].copy()
    sub_f = [tuple(int(remap[vi]) for vi in f) for f in sel_faces]
    sub_w = body_weights[used].copy()
    return sub_v, sub_f, sub_w, used


def _subdivide_and_smooth(verts, faces, weights, levels=1):
    me = bpy.data.meshes.new("_tmp_sub")
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    ob = bpy.data.objects.new("_tmp_sub", me)
    bpy.context.scene.collection.objects.link(ob)
    mod = ob.modifiers.new("Sub", "SUBSURF")
    mod.levels = levels
    mod.render_levels = levels
    dg = bpy.context.evaluated_depsgraph_get()
    ev = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    nv = np.zeros(len(ev.vertices) * 3, dtype=np.float64)
    ev.vertices.foreach_get("co", nv)
    nv = nv.reshape(-1, 3)
    nf = [tuple(p.vertices) for p in ev.polygons]
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    bpy.data.meshes.remove(ev)
    nw = _transfer_weights(nv, verts, weights)
    return nv, nf, nw


def _build_tube_along_curve(pts, radius, segs=8, closed=False):
    """Build a crisp smooth 3D piping/cord tube along an ordered sequence of 3D points."""
    pts = np.asarray(pts, dtype=np.float64)
    n = len(pts)
    verts, faces = [], []
    for i in range(n):
        if closed:
            t = pts[(i + 1) % n] - pts[(i - 1) % n]
        elif i == 0:
            t = pts[1] - pts[0]
        elif i == n - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        tl = np.linalg.norm(t)
        t = t / tl if tl > 1e-9 else np.array((0.0, 0.0, 1.0))
        ref = np.array((0.0, 1.0, 0.0)) if abs(t[1]) < 0.85 else np.array((1.0, 0.0, 0.0))
        u = np.cross(t, ref)
        u /= max(1e-9, np.linalg.norm(u))
        v = np.cross(t, u)
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            verts.append(pts[i] + radius * (math.cos(a) * u + math.sin(a) * v))
    ring_count = n if closed else n - 1
    for i in range(ring_count):
        r0 = i * segs
        r1 = ((i + 1) % n) * segs
        for s in range(segs):
            sn = (s + 1) % segs
            faces.append((r0 + s, r0 + sn, r1 + sn, r1 + s))
    return np.array(verts, dtype=np.float64), faces


def _build_dome_grid(cx, cy, cz, rx, ry, rz, rim_fn, radius_fn=None, n_phi=44, n_t=16):
    """Build a 100% clean, manifold, outward-normal parametric dome mesh from rim (t=0) to crown pole."""
    verts = []
    faces = []
    for it in range(n_t):
        t = it / float(n_t)
        for ip in range(n_phi):
            phi = 2.0 * math.pi * ip / n_phi
            sx, sy = math.sin(phi), math.cos(phi)  # phi=0 -> +Y front, +pi/2 -> +X right
            rz_rim = rim_fn(phi)
            u_rim = max(-0.92, min(0.85, (rz_rim - cz) / rz))
            ang_rim = math.asin(u_rim)
            ang = ang_rim + t * (math.pi * 0.49 - ang_rim)
            r_xy = math.cos(ang)
            uz = math.sin(ang)
            scale_r = radius_fn(phi, t, r_xy, uz) if radius_fn is not None else 1.0
            x = cx + sx * rx * r_xy * scale_r
            y = cy + sy * ry * r_xy * scale_r
            z = cz + uz * rz
            verts.append((x, y, z))

    pole_idx = len(verts)
    verts.append((cx, cy, cz + rz))

    for it in range(n_t - 1):
        row0 = it * n_phi
        row1 = (it + 1) * n_phi
        for ip in range(n_phi):
            ipn = (ip + 1) % n_phi
            faces.append((row0 + ip, row1 + ip, row1 + ipn, row0 + ipn))

    top_row = (n_t - 1) * n_phi
    for ip in range(n_phi):
        ipn = (ip + 1) % n_phi
        faces.append((top_row + ip, pole_idx, top_row + ipn))

    return np.array(verts, dtype=np.float64), faces


def _build_visor_bill(cx, cy, brow_z, rx_brow, ry_brow, length=3.15, drop=0.45, curve=0.62, wrap_rad=0.86):
    """Build a clean curved baseball visor bill seamlessly emerging from the front crown brow."""
    nx_s, ny_s = 18, 7
    verts = []
    faces = []
    for iy in range(ny_s):
        ty = iy / float(ny_s - 1)  # 0 tucked inside brow -> 1 front tip
        for ix in range(nx_s):
            tx = (ix / float(nx_s - 1)) * 2.0 - 1.0  # -1..1 left to right
            ang = tx * wrap_rad
            # Start 0.45 in tucked INSIDE the front crown so there is zero gap at the seam!
            ext = -0.45 + ty * (length + 0.45) * (1.0 - 0.34 * tx * tx)
            bx = cx + math.sin(ang) * (rx_brow * 0.98 + max(0.0, ext) * 0.16)
            by = cy + math.cos(ang) * ry_brow + ext * (0.96 - 0.12 * tx * tx)
            bz = brow_z - drop * (ty ** 1.2) - curve * (tx * tx) * (0.28 + 0.72 * ty)
            verts.append((bx, by, bz))
    for iy in range(ny_s - 1):
        r0 = iy * nx_s
        r1 = (iy + 1) * nx_s
        for ix in range(nx_s - 1):
            # Outward (+Z) winding: (r0+ix) -> (r0+ix+1) [+X] x (r1+ix) [+Y] = +Z
            faces.append((r0 + ix, r0 + ix + 1, r1 + ix + 1, r1 + ix))
    return np.array(verts, dtype=np.float64), faces


# ---------------------------------------------------------------------------
# 1. Human Body Skin + Subtle Facial Dimensionality + Head Details (Eyes/Brows/Hair)
# ---------------------------------------------------------------------------
def build_human_body(mh_data, bone_names, arm, root, outfit="baseball"):
    """Build the MPFB human body mesh with natural skin/lip/stubble tinting and optional batting gloves."""
    V = mh_data["body_verts"].copy()
    F = mh_data["body_faces"]
    W = mh_data["weights"]
    j = mh_data["joints"]

    fc = np.array([V[list(f)].mean(axis=0) for f in F])
    mat_idx = np.full(len(F), MAT_IDX["skin"], dtype=np.int32)

    is_batter = outfit.startswith("baseball_batter")
    if is_batter:
        for ms in ("l", "r"):
            ha = j[f"{ms}-hand"]
            el = j[f"{ms}-elbow"]
            d = (ha - el) / max(1e-6, np.linalg.norm(ha - el))
            along = (fc - ha) @ d
            rad = np.linalg.norm((fc - ha) - np.outer(along, d), axis=1)
            on_hand = (along > -1.1) & (along < 9.5) & (rad < 5.2)
            on_strap = (along >= -1.7) & (along <= -0.55) & (rad < 3.2)
            mat_idx[on_hand] = MAT_IDX["stripe"]
            mat_idx[on_strap] = MAT_IDX["hat"]

    # Natural human facial & neck tonal sculpture (subtle, lifelike anatomy while staying 100% skin-recolour safe!):
    # Eye socket + crisp upper lashline/eyelid fold, nose bridge/nostrils/philtrum, cheekbone & nasolabial
    # contour, natural lip fullness + mouth-part crease, light organic jaw/upper-lip stubble, ear & neck tendons.
    tint = np.ones(len(V), dtype=np.float32)
    head_c = j["head"]
    eye_l, eye_r = j["l-eye"], j["r-eye"]
    jaw = j["jaw"]
    neck_j = j["neck"]
    mouth_z = 0.5 * (jaw[2] + eye_l[2] - 0.8)
    for eye in (eye_l, eye_r):
        # Soft orbital socket & tear-trough depth
        de = np.linalg.norm(V - (eye + np.array((0.0, 0.35, 0.20))), axis=1)
        tint *= (1.0 - 0.22 * np.exp(-((de / 1.05) ** 2)))
        # Crisp upper eyelid fold & lash shadow
        dlash = np.linalg.norm((V - (eye + np.array((0.0, 0.60, 0.32)))) / np.array((0.68, 0.45, 0.20)), axis=1)
        tint *= (1.0 - 0.34 * np.exp(-(dlash ** 2)))
        # Subtle lower-lid shadow
        dlow = np.linalg.norm((V - (eye + np.array((0.0, 0.54, -0.32)))) / np.array((0.60, 0.45, 0.16)), axis=1)
        tint *= (1.0 - 0.14 * np.exp(-(dlow ** 2)))
    # Nose bridge subtle highlight + underside + crisp nostril pockets + philtrum groove
    nose_tip = np.array((0.0, eye_l[1] + 1.38, eye_l[2] - 1.28))
    dnt = np.linalg.norm((V - nose_tip) / np.array((0.45, 0.45, 0.85)), axis=1)
    tint *= (1.0 + 0.05 * np.exp(-(dnt ** 2)))
    nose_base = np.array((0.0, eye_l[1] + 1.05, eye_l[2] - 1.62))
    dn = np.linalg.norm((V - nose_base) / np.array((0.82, 0.72, 0.50)), axis=1)
    tint *= (1.0 - 0.18 * np.exp(-(dn ** 2)))
    for sx_n in (-1.0, 1.0):
        nostril = np.array((sx_n * 0.34, eye_l[1] + 1.08, eye_l[2] - 1.72))
        dnos = np.linalg.norm((V - nostril) / np.array((0.25, 0.32, 0.20)), axis=1)
        tint *= (1.0 - 0.30 * np.exp(-(dnos ** 2)))
    # Philtrum dimple under nose
    phil = np.array((0.0, jaw[1] + 0.22, jaw[2] + 2.02))
    dph = np.linalg.norm((V - phil) / np.array((0.28, 0.40, 0.32)), axis=1)
    tint *= (1.0 - 0.10 * np.exp(-(dph ** 2)))
    # Cheekbone hollow, nasolabial fold, ear crevice AO, and sternocleidomastoid neck contour
    for sx_c in (-1.0, 1.0):
        cheek_c = np.array((sx_c * 2.05, eye_l[1] + 0.12, eye_l[2] - 1.98))
        dc = np.linalg.norm((V - cheek_c) / np.array((1.10, 0.95, 0.82)), axis=1)
        tint *= (1.0 - 0.12 * np.exp(-(dc ** 2)))
        naso_c = np.array((sx_c * 1.12, eye_l[1] + 0.82, eye_l[2] - 2.32))
        dnaso = np.linalg.norm((V - naso_c) / np.array((0.42, 0.55, 0.88)), axis=1)
        tint *= (1.0 - 0.10 * np.exp(-(dnaso ** 2)))
        ear_c = np.array((sx_c * 3.15, head_c[1] + 0.45, eye_l[2] - 0.55))
        dear = np.linalg.norm((V - ear_c) / np.array((0.55, 0.65, 0.95)), axis=1)
        tint *= (1.0 - 0.18 * np.exp(-(dear ** 2)))
        # Subtle under-jawline & neck muscle shadow (breaks up mannequin neck cylinder!)
        jaw_edge = np.array((sx_c * 1.65, head_c[1] + 0.95, jaw[2] - 0.25))
        dje = np.linalg.norm((V - jaw_edge) / np.array((1.15, 1.25, 0.72)), axis=1)
        tint *= (1.0 - 0.13 * np.exp(-(dje ** 2)))
    # Subtle natural athletic 5-o'clock jaw/chin/upper-lip shadow + fine organic skin grain
    in_jaw = (
        (V[:, 2] > jaw[2] - 0.90)
        & (V[:, 2] < mouth_z + 0.68)
        & (V[:, 1] > head_c[1] + 0.40)
        & (np.abs(V[:, 0]) < 3.15)
    )
    jaw_soft = np.exp(-(((V[:, 2] - (jaw[2] + 0.62)) / 1.48) ** 2)) * np.exp(-((V[:, 0] / 2.55) ** 2))
    stubble_grain = 0.78 + 0.44 * (0.5 + 0.5 * np.sin(V[:, 0] * 31.7 + V[:, 2] * 47.3 + V[:, 1] * 19.1))
    tint[in_jaw] *= (1.0 - 0.18 * jaw_soft[in_jaw] * stubble_grain[in_jaw])
    # Natural lip tone + crisp mouth-part line + under-lip chin hollow
    lip_c = np.array((0.0, jaw[1] + 0.18, jaw[2] + 1.54))
    dl = np.linalg.norm((V - lip_c) / np.array((1.15, 0.65, 0.34)), axis=1)
    tint *= (1.0 - 0.20 * np.exp(-(dl ** 2)))
    dl_part = np.linalg.norm((V - lip_c) / np.array((1.05, 0.55, 0.09)), axis=1)
    tint *= (1.0 - 0.32 * np.exp(-(dl_part ** 2)))
    chin_hollow = np.array((0.0, jaw[1] + 0.25, jaw[2] + 1.02))
    dch = np.linalg.norm((V - chin_hollow) / np.array((0.85, 0.55, 0.22)), axis=1)
    tint *= (1.0 - 0.16 * np.exp(-(dch ** 2)))
    for sx_m in (-1.0, 1.0):
        mc = np.array((sx_m * 0.98, jaw[1] + 0.05, jaw[2] + 1.52))
        dmc = np.linalg.norm((V - mc) / np.array((0.26, 0.35, 0.22)), axis=1)
        tint *= (1.0 - 0.16 * np.exp(-(dmc ** 2)))
    # Subtle multi-frequency skin micro-tonality across face & neck (eliminates flat CG clay look)
    on_head = V[:, 2] > neck_j[2] - 2.0
    skin_tex = (
        np.sin(V[on_head, 0] * 11.3 + V[on_head, 2] * 13.7)
        * np.cos(V[on_head, 1] * 15.1 - V[on_head, 0] * 9.7)
    )
    tint[on_head] *= (1.0 + 0.025 * skin_tex)

    ob = _new_mesh_obj("HumanBody", V, F, mat_idx, parent=root, tint=tint, smooth=True)
    _assign_weights(ob, bone_names, W, arm)
    return ob


def build_head_details(mh_data, bone_names, arm, root, headgear="cap"):
    """Build realistic eyeballs (natural sclera + crisp iris), subtle upper lashlines,
    natural tapered eyebrows, and clean cropped athletic hair."""
    V = mh_data["body_verts"]
    F = mh_data["body_faces"]
    W = mh_data["weights"]
    N = _compute_vertex_normals(V, F)
    tree = _build_kdtree(V)
    j = mh_data["joints"]
    objs = []

    def _pin_head(ob):
        vg = ob.vertex_groups.new(name="head")
        vg.add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")
        mod = ob.modifiers.new("Armature", "ARMATURE")
        mod.object = arm
        mod.use_deform_preserve_volume = True

    # 1. Eyeballs (natural off-white sclera + realistic medium-large dark iris facing +Y)
    bm = bmesh.new()
    for eye_key in ("l-eye", "r-eye"):
        ec = Vector(j[eye_key])
        bmesh.ops.create_uvsphere(bm, u_segments=22, v_segments=16, radius=0.47, matrix=Matrix.Translation(ec))
    ev, ef = _bm_to_np(bm)
    bm.free()

    efc = np.array([ev[list(f)].mean(axis=0) for f in ef])
    emats = np.full(len(ef), MAT_IDX["stripe"], dtype=np.int32)
    etint = np.full(len(ev), 0.78, dtype=np.float32)
    for eye_key in ("l-eye", "r-eye"):
        ec = j[eye_key]
        rel = efc - ec
        front = rel[:, 1] > 0.28
        rad_xz = np.hypot(rel[:, 0], rel[:, 2])
        emats[front & (rad_xz < 0.30)] = MAT_IDX["belt"]
        rel_v = ev - ec
        v_front = (rel_v[:, 1] > 0.26) & (np.hypot(rel_v[:, 0], rel_v[:, 2]) < 0.31)
        etint[v_front] = 0.36
    eyes_ob = _new_mesh_obj("Eyes", ev, ef, emats, parent=root, tint=etint, smooth=True)
    _pin_head(eyes_ob)
    objs.append(eyes_ob)

    # 2. Sculpted tapered eyebrows (positioned cleanly visible just beneath the cap/helmet brow)
    #    plus delicate upper-lashline arcs so eyes look focused and human instead of blank dots!
    bm = bmesh.new()
    for side, s in (("l", -1.0), ("r", 1.0)):
        ec = j[f"{side}-eye"]
        # Natural tapered athletic eyebrow
        raw_pts = np.array([
            [ec[0] - s * 0.68, ec[1] + 1.24, ec[2] + 0.34],
            [ec[0] - s * 0.18, ec[1] + 1.30, ec[2] + 0.44],
            [ec[0] + s * 0.34, ec[1] + 1.18, ec[2] + 0.45],
            [ec[0] + s * 0.82, ec[1] + 0.80, ec[2] + 0.33],
        ], dtype=np.float64)
        surf_pts = _project_to_surface(raw_pts, V, N, tree, offset=0.11)
        for i in range(len(surf_pts) - 1):
            a, b = Vector(surf_pts[i]), Vector(surf_pts[i + 1])
            mid = (a + b) * 0.5
            seg_len = (b - a).length
            rot = (b - a).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
            w_rad = (0.15, 0.16, 0.11)[i]
            m = Matrix.Translation(mid) @ rot @ Matrix.Diagonal((w_rad, 0.10, seg_len * 0.58, 1.0))
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0, matrix=m)
        # Subtle upper lashline framing the top of the eye
        lash_pts = np.array([
            [ec[0] - s * 0.46, ec[1] + 0.56, ec[2] + 0.14],
            [ec[0] - s * 0.02, ec[1] + 0.62, ec[2] + 0.22],
            [ec[0] + s * 0.44, ec[1] + 0.52, ec[2] + 0.14],
        ], dtype=np.float64)
        lash_surf = _project_to_surface(lash_pts, V, N, tree, offset=0.05)
        for i in range(len(lash_surf) - 1):
            a, b = Vector(lash_surf[i]), Vector(lash_surf[i + 1])
            mid = (a + b) * 0.5
            seg_len = (b - a).length
            rot = (b - a).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
            m = Matrix.Translation(mid) @ rot @ Matrix.Diagonal((0.06, 0.05, seg_len * 0.56, 1.0))
            bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0, matrix=m)
    bv, bf = _bm_to_np(bm)
    bm.free()
    brows_ob = _new_mesh_obj("Eyebrows", bv, bf, MAT_IDX["hair"], parent=root, smooth=True)
    _pin_head(brows_ob)
    objs.append(brows_ob)

    # 3. Cleanly cropped athletic hair (tapered back nape + sideburns in front of ears; ZERO ear fuzz, ZERO crown poke-through!)
    fc = np.array([V[list(f)].mean(axis=0) for f in F])
    eye_z = float(j["l-eye"][2])
    neck_z = float(j["neck"][2])
    on_ear = (np.abs(fc[:, 0]) > 2.95) & (fc[:, 1] > 0.35) & (fc[:, 1] < 2.85) & (fc[:, 2] < eye_z + 1.30)
    back_hair = (fc[:, 1] < 1.25) & (fc[:, 2] > neck_z + 1.55) & (fc[:, 2] < eye_z + 1.25)
    sideburn = (
        (np.abs(fc[:, 0]) > 2.55)
        & (fc[:, 1] >= 2.25)
        & (fc[:, 1] <= 3.55)
        & (fc[:, 2] > eye_z - 1.25)
        & (fc[:, 2] < eye_z + 1.15)
    )
    scalp = (back_hair | sideburn) & ~on_ear
    if headgear not in ("cap", "batting", "batting_L", "catcher", "umpire"):
        scalp |= (fc[:, 2] > eye_z + 1.6) & ~on_ear
    if scalp.any():
        hv, hf, hw, h_used = _extract_submesh(V, F, W, scalp)
        hv = _taubin_smooth(hv, hf, iters=3, lam=0.35, mu=-0.36)
        hn = _compute_vertex_normals(hv, hf)
        lift = 0.14 * np.clip((hv[:, 2] - (neck_z + 1.4)) / 1.8, 0.25, 1.0)
        hv = hv + hn * lift[:, None]
        hair_ob = _new_mesh_obj("Hair", hv, hf, MAT_IDX["hair"], parent=root, smooth=True)
        _assign_weights(hair_ob, bone_names, hw, arm)
        objs.append(hair_ob)
    return objs


# ---------------------------------------------------------------------------
# 2. Tailored Draped Baseball Jersey + Smooth 3D Collar/Placket/Buttons + Undershirt
# ---------------------------------------------------------------------------
def build_jersey_and_undershirt(mh_data, bone_names, arm, root, outfit="baseball"):
    """Build real draped baseball jersey with smooth 3D V-neck piping, button placket + buttons,
    cuff piping, sculpted cloth folds, and decal UVs, plus 3/4 athletic undershirt sleeves."""
    V = mh_data["body_verts"]
    F = mh_data["body_faces"]
    W = mh_data["weights"]
    N = _compute_vertex_normals(V, F)
    body_tree = _build_kdtree(V)
    j = mh_data["joints"]

    fc = np.array([V[list(f)].mean(axis=0) for f in F])
    belt_z = float(j["pelvis"][2]) + 1.9   # ~42.3 in
    neck_z = float(j["neck"][2])           # ~64.9 in
    sh_l, sh_r = j["l-shoulder"], j["r-shoulder"]
    el_l, el_r = j["l-elbow"], j["r-elbow"]
    arm_l_dir = (el_l - sh_l) / np.linalg.norm(el_l - sh_l)
    arm_r_dir = (el_r - sh_r) / np.linalg.norm(el_r - sh_r)

    along_l = (fc - sh_l) @ arm_l_dir
    along_r = (fc - sh_r) @ arm_r_dir
    on_left_arm = (fc[:, 0] < sh_l[0] + 1.2) & (along_l > -1.0)
    on_right_arm = (fc[:, 0] > sh_r[0] - 1.2) & (along_r > -1.0)

    in_torso = (
        (fc[:, 2] >= belt_z - 1.1)
        & (fc[:, 2] <= neck_z - 0.65)
        & ~on_left_arm
        & ~on_right_arm
    )
    # Clean front V-neck cutout (RC28: widened slightly so collar piping caps rim with zero white triangle poke-through)
    vneck = (fc[:, 1] > 0.85) & (np.abs(fc[:, 0]) < 3.05) & (fc[:, 2] > neck_z - 3.85 + np.abs(fc[:, 0]) * 1.08)
    in_torso &= ~vneck

    sleeve_len = 6.3
    in_sleeves = (
        (on_left_arm & (along_l <= sleeve_len))
        | (on_right_arm & (along_r <= sleeve_len))
    ) & (fc[:, 2] > belt_z + 6.0)
    jersey_mask = in_torso | in_sleeves

    jv, jf, jw, _ = _extract_submesh(V, F, W, jersey_mask)
    jv, jf, jw = _subdivide_and_smooth(jv, jf, jw, levels=1)
    # Smooth out the raw V-neck / hem silhouette gently with Taubin before sculpting folds
    jv = _taubin_smooth(jv, jf, iters=3, lam=0.35, mu=-0.36)
    jn = _compute_vertex_normals(jv, jf)

    # --- Sculpt REAL tailored baseball jersey drape & MLB The Show-style organic cloth folds ---
    x, y, z = jv[:, 0], jv[:, 1], jv[:, 2]
    waist_t = np.exp(-(((z - (belt_z + 2.5)) / 3.8) ** 2))
    blouse_lip = np.exp(-(((z - (belt_z + 1.85)) / 1.55) ** 2))
    chest_t = np.exp(-(((z - (belt_z + 13.0)) / 5.6) ** 2))
    al_v = (jv - sh_l) @ arm_l_dir
    ar_v = (jv - sh_r) @ arm_r_dir
    on_sl_l = (x < sh_l[0] + 0.8) & (al_v > 0.5)
    on_sl_r = (x > sh_r[0] - 0.8) & (ar_v > 0.5)
    torso_mask = (~on_sl_l & ~on_sl_r).astype(np.float64)

    # RC45: Sleek athletic jersey drape from the chest (less belly balloon, no belt pinch, trim shoulders!)
    spine_hollow = np.exp(-((x / 3.5) ** 2)) * np.clip((-y) / 3.2, 0.0, 1.0) * torso_mask * (0.40 + 0.45 * waist_t)
    cuff_flare = np.where(
        on_sl_l, np.clip((al_v - 0.8) / (sleeve_len - 0.8), 0.0, 1.0),
        np.where(on_sl_r, np.clip((ar_v - 0.8) / (sleeve_len - 0.8), 0.0, 1.0), 0.0)
    )
    # Trim puffy boxy shoulder-pad bulk over the deltoid cap
    d_sh_l = np.linalg.norm(jv - sh_l, axis=1)
    d_sh_r = np.linalg.norm(jv - sh_r, axis=1)
    sh_cap = np.maximum(np.exp(-((d_sh_l / 3.6) ** 2)), np.exp(-((d_sh_r / 3.6) ** 2))) * np.clip((z - (sh_l[2] - 1.5)) / 3.2, 0.0, 1.0)
    # Smooth chest-to-waist falloff instead of belly ballooning
    front_belly = np.clip((y - 1.2) / 3.5, 0.0, 1.0) * waist_t * torso_mask
    standoff = (
        0.24
        + 0.09 * waist_t * (1.0 - 0.55 * front_belly)
        + 0.03 * blouse_lip * torso_mask
        + 0.14 * chest_t
        + 0.09 * (cuff_flare ** 1.4)
        + 0.36 * spine_hollow
        - 0.10 * sh_cap
    )
    standoff = np.maximum(0.24, standoff)
    tuck_in = np.clip((belt_z + 0.65 - z) / 1.85, 0.0, 1.0)
    standoff = np.maximum(0.20, standoff * (1.0 - 0.18 * tuck_in))

    # First establish a sleek, athletic, form-fitting MLB jersey silhouette, THEN add crisp subtle cloth tension creases!
    jv = jv + jn * standoff[:, None]
    jv = _taubin_smooth(jv, jf, iters=4, lam=0.40, mu=-0.41)
    jn = _compute_vertex_normals(jv, jf)
    x, y, z = jv[:, 0], jv[:, 1], jv[:, 2]

    back_mask = np.clip((-y + 0.8) / 3.0, 0.0, 1.0)
    front_mask = np.clip((y + 0.8) / 3.0, 0.0, 1.0)
    # Crisp athletic shoulder-blade, lat, & waist-tuck tension creases (form-fitting modern MLB double-knit)
    back_diag = (
        0.15 * np.sin(0.55 * z + 0.40 * x + 0.25 * y)
        + 0.11 * np.sin(0.95 * z - 0.55 * x + 1.35)
        + 0.07 * np.cos(1.48 * z + 0.65 * np.abs(x) - 0.4)
    ) * back_mask * torso_mask * (0.55 + 0.45 * (waist_t + chest_t * 0.80)) * (1.0 - 0.7 * tuck_in)
    waist_gathers = (
        0.13 * np.cos(0.98 * x + 0.35 * y + 0.4 * np.sin(0.6 * z))
        + 0.08 * np.sin(1.75 * x - 0.55 * z)
    ) * (waist_t * 0.75 + blouse_lip * 0.85) * torso_mask * (1.0 - 0.65 * tuck_in)
    front_folds = (
        0.10 * np.sin(0.72 * z - 0.44 * np.abs(x) + 0.65)
        + 0.06 * np.cos(1.30 * z + 0.50 * x - 0.8)
    ) * front_mask * torso_mask * (0.45 + 0.55 * waist_t) * (1.0 - 0.7 * tuck_in)
    sl_along = np.where(on_sl_l, al_v, ar_v)
    sleeve_folds = (
        0.05 * np.sin(1.15 * sl_along + 0.85 * y + 0.5 * z)
        + 0.03 * np.cos(1.90 * sl_along - 0.65 * y)
    ) * (on_sl_l | on_sl_r) * (0.35 + 0.65 * cuff_flare)

    fold_delta = back_diag + waist_gathers + front_folds + sleeve_folds
    jv = jv + jn * fold_delta[:, None]
    # Single light pass keeps folds organic & smooth without ironing out the fabric depth!
    jv = _taubin_smooth(jv, jf, iters=1, lam=0.25, mu=-0.26)
    # Per-vertex ambient occlusion in cloth valleys + tucked waist overhang shadow (kills mannequin flatness!)
    tuck_ao = 1.0 - 0.14 * np.exp(-(((z - (belt_z + 0.45)) / 1.25) ** 2)) * torso_mask
    j_tint = np.clip((1.0 + 0.42 * fold_delta) * tuck_ao, 0.78, 1.06).astype(np.float32)

    # --- Compute real 3D Decal UV coordinates on chest (kind=160) and back (kind=80) ---
    # Phase 4: widened ribcage wrap (|vy_norm| >= 0.30, panel_hw=6.8) + CORNER-domain zero-bleed UVs!
    panel_z0 = belt_z + 3.2
    panel_z1 = neck_z - 3.0
    panel_zc = 0.5 * (panel_z0 + panel_z1)
    panel_hh = 0.5 * (panel_z1 - panel_z0)
    panel_hw = 6.8
    jn2 = _compute_vertex_normals(jv, jf)
    vy_norm = jn2[:, 1]
    u_raw = jv[:, 0] / panel_hw
    v_raw = (jv[:, 2] - panel_zc) / panel_hh
    on_panel = (
        (np.abs(u_raw) <= 0.96)
        & (np.abs(v_raw) <= 0.96)
        & (np.abs(vy_norm) >= 0.30)
        & (~on_sl_l & ~on_sl_r)
    )
    is_front = vy_norm > 0.0
    du = np.where(is_front, -u_raw, u_raw)
    dv = v_raw
    dkind = np.where(on_panel, np.where(is_front, 160.0, 80.0), 0.0)

    # Full-garment tailored cylindrical pinstripes (1.35-in MLB pitch):
    #   - Torso (region 0): 30 vertical stripes evenly wrapped 360° around torso, straddling center placket
    #   - Left/Right sleeves (regions 1/2): 14 lengthwise stripes running down each sleeve along arm axis,
    #     meeting the torso cleanly at the set-in shoulder seam via CORNER-domain attribute!
    pitch_in = 1.35
    p_torso = 30.0 * pitch_in
    p_sleeve = 14.0 * pitch_in
    th_torso = np.arctan2(jv[:, 0], jv[:, 1])
    c_torso = (th_torso / (2.0 * math.pi)) * p_torso + 0.5 * pitch_in

    def _sleeve_cyl_coord(sh, adir):
        u_fb = np.array((0.0, 1.0, 0.0), dtype=np.float64)
        u_fb = u_fb - float(u_fb @ adir) * adir
        u_fb /= max(float(np.linalg.norm(u_fb)), 1e-6)
        u_ud = np.cross(adir, u_fb)
        if u_ud[2] < 0.0:
            u_ud = -u_ud
        u_ud /= max(float(np.linalg.norm(u_ud)), 1e-6)
        rel = jv - sh
        perp = rel - ((rel @ adir)[:, None]) * adir
        th_s = np.arctan2(perp @ u_fb, perp @ u_ud)
        return (th_s / (2.0 * math.pi)) * p_sleeve + 0.5 * pitch_in

    c_sl_l = _sleeve_cyl_coord(sh_l, arm_l_dir)
    c_sl_r = _sleeve_cyl_coord(sh_r, arm_r_dir)
    j_pat_m = np.ones(len(jv), dtype=np.float32)

    # RC45: Re-transfer subdivided jersey weights from the smoothed body so cloth & skin move as one!
    jw = _transfer_weights(jv, V, W, tree=body_tree)
    # Jersey body is pure clean "jersey" material (all piping/placket/buttons are smooth 3D geometry below!)
    j_tree = _build_kdtree(jv)
    jv_t, jf_t, jmat_t, jw_t, jdec_t = _thicken_shell(
        jv, jf, MAT_IDX["jersey"], weights=jw, thickness=0.14, offset=-1.0, decal=(du, dv, dkind)
    )
    n_j_out = len(jv)
    j_poly_r = np.zeros(len(jf_t), dtype=np.int32)
    for fi_p, f in enumerate(jf_t):
        if all(vi < n_j_out for vi in f):
            if sum(1 for vi in f if on_sl_l[vi]) * 2 >= len(f):
                j_poly_r[fi_p] = 1
            elif sum(1 for vi in f if on_sl_r[vi]) * 2 >= len(f):
                j_poly_r[fi_p] = 2
    j_coords = {
        0: np.concatenate([c_torso, c_torso]).astype(np.float32),
        1: np.concatenate([c_sl_l, c_sl_l]).astype(np.float32),
        2: np.concatenate([c_sl_r, c_sl_r]).astype(np.float32),
    }
    j_pat_all = (j_coords, j_poly_r, np.concatenate([j_pat_m, np.zeros_like(j_pat_m)]), {0: p_torso, 1: p_sleeve, 2: p_sleeve})
    j_tint_all = np.concatenate([j_tint, j_tint])
    jersey_ob = _new_mesh_obj(
        "Jersey", jv_t, jf_t, jmat_t, parent=root, tint=j_tint_all, decal=jdec_t, pattern=j_pat_all, smooth=True
    )
    _assign_weights(jersey_ob, bone_names, jw_t, arm)
    objs = [jersey_ob]

    is_ump = outfit.startswith("baseball_ump")
    if not is_ump:
        # --- Smooth 3D V-Neck Collar Trim + Front Placket Piping + 5 Sculpted Buttons + Sleeve Cuff Rings ---
        trim_v_list, trim_f_list, trim_m_list = [], [], []
        v_off = 0

        def _append_trim(tv, tf, mid):
            nonlocal v_off
            trim_v_list.append(tv)
            trim_f_list.extend(tuple(vi + v_off for vi in f) for f in tf)
            trim_m_list.extend([mid] * len(tf))
            v_off += len(tv)

        # 1. Crisp smooth piping cord running up left front placket -> around V-neck -> down right placket!
        # Phase 4: placket cords use `trim_placket` (so non-piped clubs match jersey cloth cleanly!)
        # while collar & cuff rings use `trim_cuff` (independent of helmet color).
        placket_zs = np.linspace(belt_z + 0.6, neck_z - 3.65, 14)
        left_plack = np.column_stack([np.full_like(placket_zs, -0.68), np.full_like(placket_zs, 6.2), placket_zs])
        right_plack = np.column_stack([np.full_like(placket_zs, 0.68), np.full_like(placket_zs, 6.2), placket_zs[::-1]])
        # Smooth closed V-neck collar curve projected onto the continuous body mesh (offset=0.58 matches jersey drape)
        # so the piping meets cleanly at the front V point with zero gaps or triangulated cutout notches!
        ang_neck = np.linspace(-math.pi, math.pi, 36, endpoint=False)
        collar_raw = []
        for a in ang_neck:
            cx_n = math.sin(a) * 3.10
            cy_n = 0.70 - math.cos(a) * 3.75
            front_w = max(0.0, cy_n - 0.45) / 3.85
            cz_n = neck_z - 0.82 - 2.95 * (front_w ** 1.25)
            collar_raw.append([cx_n, cy_n, cz_n])
        collar_pts = _project_to_surface(np.array(collar_raw), V, N, body_tree, offset=0.34)
        for _ in range(2):
            collar_pts = 0.25 * np.roll(collar_pts, -1, axis=0) + 0.50 * collar_pts + 0.25 * np.roll(collar_pts, 1, axis=0)
        lp_pts = _project_to_surface(left_plack, jv, jn2, j_tree, offset=0.16)
        rp_pts = _project_to_surface(right_plack, jv, jn2, j_tree, offset=0.16)
        for curve, rad, mid, is_closed in (
            (lp_pts, 0.14, MAT_IDX["trim_placket"], False),
            (rp_pts, 0.14, MAT_IDX["trim_placket"], False),
            (collar_pts, 0.30, MAT_IDX["trim_cuff"], True),
        ):
            tv, tf = _build_tube_along_curve(curve, radius=rad, segs=10, closed=is_closed)
            _append_trim(tv, tf, mid)

        # 2. Five sculpted jersey buttons down center placket
        bm_btn = bmesh.new()
        btn_zs = np.linspace(belt_z + 3.8, neck_z - 4.4, 5)
        btn_raw = np.column_stack([np.zeros_like(btn_zs), np.full_like(btn_zs, 6.5), btn_zs])
        btn_pts = _project_to_surface(btn_raw, jv, jn2, j_tree, offset=0.17)
        for bp in btn_pts:
            m = Matrix.Translation(Vector(bp)) @ Matrix.Diagonal((0.18, 0.08, 0.18, 1.0))
            bmesh.ops.create_icosphere(bm_btn, subdivisions=2, radius=1.0, matrix=m)
        bv_b, bf_b = _bm_to_np(bm_btn)
        bm_btn.free()
        _append_trim(bv_b, bf_b, MAT_IDX["stripe"])

        # 3. Clean 3D piping rings around both short-sleeve cuffs
        for sh, adir in ((sh_l, arm_l_dir), (sh_r, arm_r_dir)):
            ref = np.array((0.0, 0.0, 1.0))
            u_a = np.cross(adir, ref)
            u_a /= np.linalg.norm(u_a)
            v_a = np.cross(adir, u_a)
            c_cuff = sh + adir * (sleeve_len - 0.35)
            ring_raw = np.array([
                c_cuff + 4.2 * (math.cos(2 * math.pi * k / 20) * u_a + math.sin(2 * math.pi * k / 20) * v_a)
                for k in range(20)
            ])
            ring_pts = _project_to_surface(ring_raw, jv, jn2, j_tree, offset=0.13)
            tv, tf = _build_tube_along_curve(ring_pts, radius=0.15, segs=8, closed=True)
            _append_trim(tv, tf, MAT_IDX["trim_cuff"])

        all_tv = np.vstack(trim_v_list)
        all_tw = _transfer_weights(all_tv, V, W, tree=body_tree)
        trim_ob = _new_mesh_obj("JerseyTrim", all_tv, trim_f_list, trim_m_list, parent=root, smooth=True)
        _assign_weights(trim_ob, bone_names, all_tw, arm)
        objs.append(trim_ob)

        # --- 3/4 Compression Undershirt Sleeves (extending past elbow like modern MLB hitters) ---
        el_l_dir = (j["l-hand"] - el_l) / np.linalg.norm(j["l-hand"] - el_l)
        el_r_dir = (j["r-hand"] - el_r) / np.linalg.norm(j["r-hand"] - el_r)
        fal_l = (fc - el_l) @ el_l_dir
        fal_r = (fc - el_r) @ el_r_dir
        forearm_ext = 6.2 if outfit.startswith("baseball_batter") else 3.8
        under_l = (fc[:, 0] < sh_l[0] + 1.0) & (
            ((along_l >= 1.2) & (along_l <= 11.5) & (fal_l <= 0.8))
            | ((fal_l >= -0.5) & (fal_l <= forearm_ext) & (np.linalg.norm(fc - el_l, axis=1) < 6.8))
        )
        under_r = (fc[:, 0] > sh_r[0] - 1.0) & (
            ((along_r >= 1.2) & (along_r <= 11.5) & (fal_r <= 0.8))
            | ((fal_r >= -0.5) & (fal_r <= forearm_ext) & (np.linalg.norm(fc - el_r, axis=1) < 6.8))
        )
        # Smooth 3/4 sleeves from body mesh + razor-smooth parametric crew-neck collar ring (zero sawtooth!)
        under_mask = under_l | under_r
        uv, uf, uw, u_used = _extract_submesh(V, F, W, under_mask)
        un = N[u_used]
        uv = uv + un * 0.16
        under_ob = _new_mesh_obj("Undershirt", uv, uf, MAT_IDX["undershirt"], parent=root, smooth=True)
        _assign_weights(under_ob, bone_names, uw, arm)
        objs.append(under_ob)

        # Clean smooth parametric crew-neck undershirt panel peeking inside the V-neck (no jagged faces!)
        n_cphi, n_cz = 36, 7
        c_pts = []
        for iz in range(n_cz):
            tz = iz / float(n_cz - 1)  # 0 chest bottom -> 1 crisp crew neckline
            for ip in range(n_cphi):
                ang = 2.0 * math.pi * ip / n_cphi
                # Smooth oval crew-neck opening around base of neck (slightly lower in front)
                z_top = neck_z - 0.85 - 0.72 * max(0.0, math.cos(ang))
                z_bot = neck_z - 4.55
                zz = z_bot + tz * (z_top - z_bot)
                rr = 4.6 - 1.55 * tz
                c_pts.append([math.sin(ang) * rr, 0.75 + math.cos(ang) * (rr * 1.12), zz])
        c_proj = _project_to_surface(np.array(c_pts), V, N, body_tree, offset=0.20)
        cf_crew = []
        for iz in range(n_cz - 1):
            r0, r1 = iz * n_cphi, (iz + 1) * n_cphi
            for ip in range(n_cphi):
                ipn = (ip + 1) % n_cphi
                cf_crew.append((r0 + ip, r1 + ip, r1 + ipn, r0 + ipn))
        c_proj, cf_crew, cmat_crew, _, _ = _thicken_shell(c_proj, cf_crew, MAT_IDX["undershirt"], thickness=0.12, offset=-1.0)
        cw_crew = _transfer_weights(c_proj, V, W, tree=body_tree)
        crew_ob = _new_mesh_obj("UndershirtCollar", c_proj, cf_crew, cmat_crew, parent=root, smooth=True)
        _assign_weights(crew_ob, bone_names, cw_crew, arm)
        objs.append(crew_ob)

    return objs


# ---------------------------------------------------------------------------
# 3. Relaxed Tailored Baseball Pants + Smooth 3D Belt/Buckle/Loops + Piping + Socks
# ---------------------------------------------------------------------------
def build_pants_belt_socks(mh_data, bone_names, arm, root, outfit="baseball"):
    """Build relaxed tailored baseball pants, smooth 3D belt/buckle/loops, outer-leg piping, and striped socks."""
    V = mh_data["body_verts"]
    F = mh_data["body_faces"]
    W = mh_data["weights"]
    N = _compute_vertex_normals(V, F)
    body_tree = _build_kdtree(V)
    j = mh_data["joints"]

    fc = np.array([V[list(f)].mean(axis=0) for f in F])
    belt_z = float(j["pelvis"][2]) + 1.9    # ~42.3 in
    knee_z = float(j["l-knee"][2])          # ~22.1 in
    ankle_z = float(j["l-ankle"][2])        # ~3.1 in
    is_ump = outfit.startswith("baseball_ump")
    pant_bottom_z = ankle_z + 1.1 if is_ump else (knee_z - (knee_z - ankle_z) * 0.34)

    # --- Pants ---
    pant_mask = (fc[:, 2] <= belt_z + 0.85) & (fc[:, 2] >= pant_bottom_z) & (np.abs(fc[:, 0]) < 13.0)
    pv, pf, pw, _ = _extract_submesh(V, F, W, pant_mask)
    pv, pf, pw = _subdivide_and_smooth(pv, pf, pw, levels=1)
    # Extra Taubin smoothing across seat/crotch/thighs softens bare-body glute cleft into tailored twill pants!
    seat_mask = (pv[:, 2] > knee_z + 4.0) & (pv[:, 2] < belt_z - 0.5)
    pv = _taubin_smooth(pv, pf, iters=6, lam=0.45, mu=-0.42, mask=seat_mask)
    pn = _compute_vertex_normals(pv, pf)

    px, py, pz = pv[:, 0], pv[:, 1], pv[:, 2]
    cuff_t = np.clip((pz - pant_bottom_z) / 3.6, 0.0, 1.0)
    waist_t = np.clip((belt_z + 0.85 - pz) / 2.8, 0.0, 1.0)
    blouse = np.exp(-(((pz - (pant_bottom_z + 3.2)) / 2.8) ** 2))
    # RC45: Trim pear-shaped hip/seat/thigh flare cleanly on the body+pants without skin poke-through!
    hip_z = 0.5 * (float(j["l-upper-leg"][2]) + float(j["r-upper-leg"][2]))
    glute_fill = np.exp(-((px / 2.2) ** 2)) * np.exp(-(((pz - (belt_z - 5.2)) / 3.4) ** 2)) * np.clip(-py / 3.0, 0.0, 1.0)
    outer_hip = np.clip((np.abs(px) - 4.8) / 3.2, 0.0, 1.0) * np.exp(-(((pz - (hip_z + 1.2)) / 5.2) ** 2))
    standoff = 0.23 + 0.13 * np.minimum(cuff_t, waist_t) + 0.08 * blouse + 0.24 * glute_fill - 0.06 * outer_hip
    standoff = np.maximum(0.18, standoff)

    # Smooth the tailored athletic twill pant volume first, then sculpt crisp subtle knee & thigh creases!
    pv = pv + pn * standoff[:, None]
    pv = _taubin_smooth(pv, pf, iters=4, lam=0.40, mu=-0.40)
    pn = _compute_vertex_normals(pv, pf)
    px, py, pz = pv[:, 0], pv[:, 1], pv[:, 2]

    # Subtle athletic MLB pant creases: tailored thigh drape + back-of-knee folds + clean cuff
    leg_mask = np.minimum(cuff_t, waist_t)
    thigh_folds = (
        0.12 * np.sin(0.58 * pz + 0.48 * py + 0.35 * np.abs(px))
        + 0.08 * np.sin(1.02 * pz - 0.62 * py + 0.8)
    ) * leg_mask
    back_knee = np.exp(-(((pz - (knee_z - 0.4)) / 3.8) ** 2)) * np.clip((-py + 0.6) / 2.8, 0.0, 1.0)
    knee_folds = (
        0.18 * np.sin(1.35 * (pz - knee_z) + 0.35 * np.abs(px))
        + 0.10 * np.cos(2.25 * (pz - knee_z) - 0.4 * py)
    ) * back_knee
    cuff_folds = 0.09 * np.sin(1.65 * (pz - pant_bottom_z) + 0.5 * py) * blouse
    # Subtle rear pocket welt outlines on left & right seat cheeks
    pocket_l = np.exp(-(((px + 3.0) / 1.55) ** 2)) * np.exp(-(((pz - (belt_z - 4.4)) / 0.45) ** 2)) * np.clip(-py / 2.5, 0.0, 1.0)
    pocket_r = np.exp(-(((px - 3.0) / 1.55) ** 2)) * np.exp(-(((pz - (belt_z - 4.4)) / 0.45) ** 2)) * np.clip(-py / 2.5, 0.0, 1.0)
    pocket_welt = 0.07 * (pocket_l + pocket_r)

    p_fold = thigh_folds + knee_folds + cuff_folds + pocket_welt
    pv = pv + pn * p_fold[:, None]
    pv = _taubin_smooth(pv, pf, iters=1, lam=0.25, mu=-0.26)
    p_tint = np.clip(1.0 + 0.40 * p_fold - 0.12 * (pocket_l + pocket_r), 0.78, 1.06).astype(np.float32)
    pn2 = _compute_vertex_normals(pv, pf)
    p_tree = _build_kdtree(pv)

    # RC45: Re-transfer subdivided pants weights from smoothed body so hip/waist/knee match body 1:1!
    pw = _transfer_weights(pv, V, W, tree=body_tree)
    pv_t, pf_t, pmat_t, pw_t, _ = _thicken_shell(pv, pf, MAT_IDX["pants"], weights=pw, thickness=0.14, offset=-1.0)
    # Cylindrical per-leg pinstripes (16 stripes around each leg, 1.35-in MLB pitch) split cleanly
    # at the center fly/seat seam so stripes wrap evenly around front, outer thigh, back, and inseam!
    pitch_in = 1.35
    p_leg = 16.0 * pitch_in

    def _leg_cyl_coord(hip_pt, knee_pt):
        tz = np.clip((hip_pt[2] - pv[:, 2]) / max(float(hip_pt[2] - knee_pt[2]), 1.0), 0.0, 1.35)
        cx = hip_pt[0] * (1.0 - tz) + knee_pt[0] * tz
        cy = hip_pt[1] * (1.0 - tz) + knee_pt[1] * tz
        th = np.arctan2(pv[:, 0] - cx, pv[:, 1] - cy)
        return (th / (2.0 * math.pi)) * p_leg + 0.5 * pitch_in

    c_leg_l = _leg_cyl_coord(j["l-upper-leg"], j["l-knee"])
    c_leg_r = _leg_cyl_coord(j["r-upper-leg"], j["r-knee"])
    p_pat_m = np.zeros(len(pv), dtype=np.float32) if is_ump else np.ones(len(pv), dtype=np.float32)
    n_p_out = len(pv)
    p_poly_r = np.zeros(len(pf_t), dtype=np.int32)
    for fi_p, f in enumerate(pf_t):
        if all(vi < n_p_out for vi in f):
            if float(np.mean([pv[vi, 0] for vi in f])) >= 0.0:
                p_poly_r[fi_p] = 1
    p_coords = {
        0: np.concatenate([c_leg_l, c_leg_l]).astype(np.float32),
        1: np.concatenate([c_leg_r, c_leg_r]).astype(np.float32),
    }
    p_pat_all = (p_coords, p_poly_r, np.concatenate([p_pat_m, np.zeros_like(p_pat_m)]), {0: p_leg, 1: p_leg})
    p_tint_all = np.concatenate([p_tint, p_tint])
    pants_ob = _new_mesh_obj("Pants", pv_t, pf_t, pmat_t, parent=root, tint=p_tint_all, pattern=p_pat_all, smooth=True)
    _assign_weights(pants_ob, bone_names, pw_t, arm)
    objs = [pants_ob]

    # --- Smooth 3D Outer-Leg Piping Stripes (Zero sawtooth!) ---
    if not is_ump:
        pipe_v_list, pipe_f_list = [], []
        v_off = 0
        for s_dir in (-1.0, 1.0):
            zs = np.linspace(pant_bottom_z + 0.6, belt_z - 0.8, 22)
            raw = np.column_stack([np.full_like(zs, s_dir * 11.5), np.zeros_like(zs), zs])
            pts = _project_to_surface(raw, pv, pn2, p_tree, offset=0.14)
            tv, tf = _build_tube_along_curve(pts, radius=0.17, segs=8, closed=False)
            pipe_v_list.append(tv)
            pipe_f_list.extend(tuple(vi + v_off for vi in f) for f in tf)
            v_off += len(tv)
        pp_v = np.vstack(pipe_v_list)
        pp_w = _transfer_weights(pp_v, V, W, tree=body_tree)
        pipe_ob = _new_mesh_obj("PantPiping", pp_v, pipe_f_list, MAT_IDX["trim_pant"], parent=root, smooth=True)
        _assign_weights(pipe_ob, bone_names, pp_w, arm)
        objs.append(pipe_ob)

    # --- Smooth Parametric 36-Segment 3D Leather Belt + Crisp Metallic Buckle + 6 Raised Belt Loops ---
    n_seg = 40
    # Sample smooth waist ring contour on pants surface at belt_z
    waist_angles = np.linspace(0.0, 2.0 * math.pi, n_seg, endpoint=False)
    waist_ring_raw = np.array([
        [math.sin(a) * 10.5, math.cos(a) * 8.0, belt_z] for a in waist_angles
    ])
    waist_pts = _project_to_surface(waist_ring_raw, pv, pn2, p_tree, offset=0.14)
    # Smooth XY ring gently so belt is an ultra-crisp tailored oval strap
    for _ in range(3):
        waist_pts = 0.25 * np.roll(waist_pts, -1, axis=0) + 0.50 * waist_pts + 0.25 * np.roll(waist_pts, 1, axis=0)
    waist_pts[:, 2] = belt_z

    belt_h = 0.78  # half-height (1.56 in classic baseball belt)
    bv_list = []
    for dz in (-belt_h, belt_h):
        for p in waist_pts:
            bv_list.append((p[0], p[1], p[2] + dz))
    bf_list = []
    for i in range(n_seg):
        inext = (i + 1) % n_seg
        bf_list.append((i, i + n_seg, inext + n_seg, inext))
    bv_raw = np.array(bv_list, dtype=np.float64)
    # Outward normal check
    bc_mid = waist_pts.mean(axis=0)
    if np.cross(bv_raw[n_seg] - bv_raw[0], bv_raw[1] - bv_raw[0]) @ (bv_raw[0] - bc_mid) < 0:
        bf_list = [tuple(reversed(f)) for f in bf_list]
    bv_t, bf_t, bmat_t, _, _ = _thicken_shell(bv_raw, bf_list, MAT_IDX["belt"], thickness=0.22, offset=1.0)
    bw_t = _transfer_weights(bv_t, V, W, tree=body_tree)
    belt_ob = _new_mesh_obj("Belt", bv_t, bf_t, bmat_t, parent=root, smooth=True)
    _assign_weights(belt_ob, bone_names, bw_t, arm)
    objs.append(belt_ob)

    # Front metallic buckle + 6 crisp raised 3D pant belt loops straddling the belt
    bm_acc = bmesh.new()
    front_p = waist_pts[0]  # phi = 0 (+Y front center)
    b_mats = []

    def _add_box_acc(center, size_xyz, rot_z, mid):
        n_before = len(bm_acc.faces)
        m = Matrix.Translation(Vector(center)) @ Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Diagonal((size_xyz[0], size_xyz[1], size_xyz[2], 1.0))
        bmesh.ops.create_cube(bm_acc, size=1.0, matrix=m)
        b_mats.extend([mid] * (len(bm_acc.faces) - n_before))

    # Buckle frame (clean metallic rectangle slightly proud of front belt)
    _add_box_acc(front_p + np.array((0.0, 0.26, 0.0)), (2.05, 0.34, 1.85), 0.0, MAT_IDX["mask"])
    # 6 belt loops evenly around front/sides/back
    for idx_ang in (3, 7, 13, 20, 27, 33, 37):
        p = waist_pts[idx_ang % n_seg]
        tang = waist_pts[(idx_ang + 1) % n_seg] - waist_pts[(idx_ang - 1) % n_seg]
        out = np.array((tang[1], -tang[0], 0.0))
        if out @ (p - bc_mid) < 0:
            out = -out
        out /= max(1e-6, np.linalg.norm(out))
        ang_z = math.atan2(out[0], out[1])
        _add_box_acc(p + out * 0.24, (0.52, 0.30, 1.98), -ang_z, MAT_IDX["pants"])

    acc_v, acc_f = _bm_to_np(bm_acc)
    bm_acc.free()
    acc_w = _transfer_weights(acc_v, V, W, tree=body_tree)
    acc_ob = _new_mesh_obj("BeltBuckleLoops", acc_v, acc_f, b_mats, parent=root, smooth=False)
    _assign_weights(acc_ob, bone_names, acc_w, arm)
    objs.append(acc_ob)

    # --- Baseball Socks / Stirrups with crisp double horizontal team trim bands ---
    if not is_ump:
        sock_mask = (fc[:, 2] <= pant_bottom_z + 1.6) & (fc[:, 2] >= ankle_z - 0.6) & (np.abs(fc[:, 0]) < 13.0)
        sv, sf, sw, s_used = _extract_submesh(V, F, W, sock_mask)
        sn = N[s_used]
        sv = sv + sn * 0.14
        sfc = np.array([sv[list(f)].mean(axis=0) for f in sf])
        smat = np.full(len(sf), MAT_IDX["sock"], dtype=np.int32)
        s1 = (sfc[:, 2] >= pant_bottom_z - 1.5) & (sfc[:, 2] <= pant_bottom_z - 0.85)
        s2 = (sfc[:, 2] >= pant_bottom_z - 2.75) & (sfc[:, 2] <= pant_bottom_z - 2.10)
        smat[s1 | s2] = MAT_IDX["helmet"]
        socks_ob = _new_mesh_obj("Socks", sv, sf, smat, parent=root, smooth=True)
        _assign_weights(socks_ob, bone_names, sw, arm)
        objs.append(socks_ob)

    return objs


# ---------------------------------------------------------------------------
# 4. Molded Athletic Baseball Cleats
# ---------------------------------------------------------------------------
def build_cleats(mh_data, bone_names, arm, root):
    """Build sleek athletic mid-cut baseball cleats conformed to the MPFB feet."""
    V = mh_data["body_verts"]
    F = mh_data["body_faces"]
    W = mh_data["weights"]
    j = mh_data["joints"]

    fc = np.array([V[list(f)].mean(axis=0) for f in F])
    ankle_z = float(j["l-ankle"][2])
    foot_mask = (fc[:, 2] <= ankle_z + 1.15) & (np.abs(fc[:, 0]) < 14.0)
    cv, cf, cw, _ = _extract_submesh(V, F, W, foot_mask)
    cv, cf, cw = _subdivide_and_smooth(cv, cf, cw, levels=1)
    cn = _compute_vertex_normals(cv, cf)

    cz = cv[:, 2]
    sole_band = cz < 0.72
    collar_band = cz > ankle_z + 0.1
    thick = np.where(sole_band, 0.22, np.where(collar_band, 0.28, 0.38))
    cv = cv + cn * thick[:, None]
    cv = _taubin_smooth(cv, cf, iters=7)
    cv[:, 2] = np.maximum(cv[:, 2], 0.05)

    cfc = np.array([cv[list(f)].mean(axis=0) for f in cf])
    cmat = np.full(len(cf), MAT_IDX["shoe"], dtype=np.int32)
    cmat[cfc[:, 2] < 0.34] = MAT_IDX["belt"]
    cmat[(cfc[:, 2] >= 0.34) & (cfc[:, 2] <= 0.64)] = MAT_IDX["stripe"]
    for ms in ("l", "r"):
        an = j[f"{ms}-ankle"]
        ft = j[f"{ms}-foot-1"]
        near_shoe = np.abs(cfc[:, 0] - an[0]) < 2.8
        on_tongue = (
            near_shoe
            & (np.abs(cfc[:, 0] - an[0]) < 0.62)
            & (cfc[:, 1] > an[1] + 1.2)
            & (cfc[:, 1] < ft[1] + 0.6)
            & (cfc[:, 2] > 1.3)
        )
        cmat[on_tongue] = MAT_IDX["belt"]

    cleats_ob = _new_mesh_obj("Cleats", cv, cf, cmat, parent=root, smooth=True)
    _assign_weights(cleats_ob, bone_names, cw, arm)
    return [cleats_ob]


# ---------------------------------------------------------------------------
# 5. Anatomically Fitted Modern Baseball Headgear (Batting Helmet, 59FIFTY Cap, Catcher/Umpire)
# ---------------------------------------------------------------------------
def build_headgear(mh_data, bone_names, arm, root, kind="cap"):
    """Build modern sculpted baseball headgear fitted cleanly to exact measured MPFB cranium bounds.
    Measured MPFB cranium: x in [-3.18, 3.18], y in [-2.33, 6.49] (center y=2.08),
    eye_z = 70.85, crown_top = 75.50.
    """
    j = mh_data["joints"]
    eye_z = float(j["l-eye"][2])     # 70.85
    cx = 0.0
    cy = 2.08                        # True cranium midpoint between back (-2.33) and forehead (+6.49)!
    objs = []

    def _pin_head(ob):
        vg = ob.vertex_groups.new(name="head")
        vg.add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")
        mod = ob.modifiers.new("Armature", "ARMATURE")
        mod.object = arm
        mod.use_deform_preserve_volume = True

    if kind in ("batting", "batting_L"):
        ear_side = -1.0 if kind == "batting" else 1.0  # RHB ear flap on left (-x) facing pitcher
        cz = eye_z + 0.25
        rx, ry, rz = 3.92, 5.08, 5.05  # Generous sleek clearance over entire skull (top=76.15, back=-3.00, front=+7.16)

        def _bat_rim(phi):
            sx, sy = math.sin(phi), math.cos(phi)
            front_t = max(0.0, sy)
            back_t = max(0.0, -sy)
            side_match = max(0.0, sx * ear_side)
            # Clean brow ~1.12 above eyes (shows determined brows clearly!), wraps low around back skull
            rim_z = eye_z + 1.12 * front_t - 1.45 * back_t + 0.18 * (1.0 - front_t - back_t)
            # Seamless contoured pro ear flap + sleek modern MLB C-flap cheek/jaw guard on pitcher-facing side!
            if side_match > 0.30 and -0.58 < sy < 0.78:
                fw = math.sin(min(1.0, (side_match - 0.30) / 0.70) * math.pi * 0.5)
                fb = math.cos(min(1.0, abs(sy - 0.12) / 0.72) * math.pi * 0.5)
                rim_z -= 3.25 * fw * max(0.0, fb)
            return rim_z

        def _bat_rad(phi, t, r_xy, uz):
            sx, sy = math.sin(phi), math.cos(phi)
            side_match = max(0.0, sx * ear_side)
            flare = 0.085 * (1.0 - t) * max(0.0, side_match - 0.44) / 0.56
            return 1.0 + flare

        hv, hf = _build_dome_grid(cx, cy, cz, rx, ry, rz, _bat_rim, radius_fn=_bat_rad, n_phi=48, n_t=18)
        # Phase 4: front-crown helmet logo decal UV panel (dkind=25 -> Format 2 kind 0!)
        hn = _compute_vertex_normals(hv, hf)
        h_u = -(hv[:, 0] - cx) / 1.75
        h_v = (hv[:, 2] - (eye_z + 2.85)) / 1.38
        h_on = (np.abs(h_u) <= 1.0) & (np.abs(h_v) <= 1.0) & (hn[:, 1] >= 0.58) & (hv[:, 1] > cy + 2.0)
        h_dk = np.where(h_on, 25.0, 0.0)
        hv, hf, hmats, _, hdec = _thicken_shell(
            hv, hf, MAT_IDX["helmet"], thickness=0.22, offset=-1.0, decal=(h_u, h_v, h_dk), rim_mat=MAT_IDX["belt"]
        )
        shell_ob = _new_mesh_obj("BattingHelmet", hv, hf, hmats, parent=root, decal=hdec, smooth=True)
        _pin_head(shell_ob)

        # Crisp circular recessed dark ear-flap vent disc (smooth circle, never blocky quad!)
        bm_v = bmesh.new()
        m_vent = (
            Matrix.Translation((cx + ear_side * (rx + 0.14), cy + 0.15, eye_z - 1.10))
            @ Matrix.Rotation(math.pi * 0.5, 4, "Y")
            @ Matrix.Diagonal((0.55, 0.55, 0.16, 1.0))
        )
        bmesh.ops.create_cone(bm_v, cap_ends=True, cap_tris=False, segments=20, radius1=1.0, radius2=1.0, depth=1.0, matrix=m_vent)
        vv, vf = _bm_to_np(bm_v)
        bm_v.free()
        vent_ob = _new_mesh_obj("BattingHelmetVent", vv, vf, MAT_IDX["belt"], parent=root, smooth=True)
        _pin_head(vent_ob)

        # Shorter stiff pro batting-helmet bill emerging cleanly from the brow!
        bv, bf = _build_visor_bill(
            cx, cy, brow_z=eye_z + 1.14, rx_brow=rx * 0.94, ry_brow=ry * 0.94,
            length=2.35, drop=0.38, curve=0.48, wrap_rad=0.80,
        )
        bv, bf, bmats, _, _ = _thicken_shell(bv, bf, MAT_IDX["helmet"], thickness=0.16, offset=-1.0, rim_mat=MAT_IDX["belt"])
        bill_ob = _new_mesh_obj("BattingHelmetBill", bv, bf, bmats, parent=root, smooth=True)
        _pin_head(bill_ob)
        objs.extend([shell_ob, vent_ob, bill_ob])

    elif kind in ("cap", "umpire"):
        # Structured MLB 59FIFTY pro fitted cap (matte wool twill = "hat") — generous back-crown clearance!
        cz = eye_z + 0.42
        rx, ry, rz = 3.88, 5.08, 5.18

        def _cap_rim(phi):
            sy = math.cos(phi)
            # Clean sweatband sitting ~1.22 in above eyes so eyebrows & eyes read clearly!
            return eye_z + 1.22 * max(0.0, sy) + 0.52 * (1.0 - abs(sy)) - 0.18 * max(0.0, -sy)

        def _cap_rad(phi, t, r_xy, uz):
            sy = math.cos(phi)
            # Structured MLB 59FIFTY crown fullness front AND upper-back (zero parietal skull poke-through!)
            front_box = 0.08 * max(0.0, sy) * math.sin(min(1.0, t) * math.pi)
            back_full = 0.07 * max(0.0, -sy) * math.sin(min(1.0, t) * math.pi)
            return 1.0 + front_box + back_full

        cv, cf = _build_dome_grid(cx, cy, cz, rx, ry, rz, _cap_rim, radius_fn=_cap_rad, n_phi=44, n_t=14)
        # Phase 4: front two-panel 59FIFTY cap emblem decal UV panel (dkind=25 -> Format 2 kind 0!)
        cdec = None
        if kind == "cap":
            cn = _compute_vertex_normals(cv, cf)
            c_u = -(cv[:, 0] - cx) / 1.72
            c_v = (cv[:, 2] - (eye_z + 2.95)) / 1.38
            c_on = (np.abs(c_u) <= 1.0) & (np.abs(c_v) <= 1.0) & (cn[:, 1] >= 0.58) & (cv[:, 1] > cy + 2.0)
            c_dk = np.where(c_on, 25.0, 0.0)
            cdec = (c_u, c_v, c_dk)
        cv, cf, cmats, _, cdec_t = _thicken_shell(
            cv, cf, MAT_IDX["hat"], thickness=0.15, offset=-1.0, decal=cdec, rim_mat=MAT_IDX["belt"]
        )
        cap_ob = _new_mesh_obj("CapCrown", cv, cf, cmats, parent=root, decal=cdec_t, smooth=True)
        _pin_head(cap_ob)

        # Classic pre-curved 3.1-inch MLB visor bill (independent `cap_bill` for two-tone caps, dark underbill!)
        bv, bf = _build_visor_bill(
            cx, cy, brow_z=eye_z + 1.22, rx_brow=rx * 0.94, ry_brow=ry * 0.94,
            length=3.10 if kind == "cap" else 2.40,
            drop=0.30, curve=0.62, wrap_rad=0.86,
        )
        bill_mid = MAT_IDX["cap_bill"] if kind == "cap" else MAT_IDX["hat"]
        bv, bf, bmats, _, _ = _thicken_shell(bv, bf, bill_mid, thickness=0.14, offset=-1.0, rim_mat=MAT_IDX["belt"])
        bill_ob = _new_mesh_obj("CapBill", bv, bf, bmats, parent=root, smooth=True)
        _pin_head(bill_ob)

        # Cap top button
        bm_btn = bmesh.new()
        bmesh.ops.create_icosphere(
            bm_btn, subdivisions=2, radius=0.36,
            matrix=Matrix.Translation((cx, cy, cz + rz + 0.04)) @ Matrix.Diagonal((1.0, 1.0, 0.45, 1.0)),
        )
        btn_v, btn_f = _bm_to_np(bm_btn)
        bm_btn.free()
        btn_ob = _new_mesh_obj("CapButton", btn_v, btn_f, MAT_IDX["cap_bill"] if kind == "cap" else MAT_IDX["hat"], parent=root, smooth=True)
        _pin_head(btn_ob)
        objs.extend([cap_ob, bill_ob, btn_ob])

        if kind == "umpire":
            objs.extend(_build_facemask(cx, cy, eye_z, arm, root, _pin_head, is_catcher=False))

    elif kind == "catcher":
        # Hockey-style catcher's helmet shell + contoured wire cage + throat guard
        cz = eye_z + 0.25
        rx, ry, rz = 4.18, 5.25, 5.20

        def _catch_rim(phi):
            sy = math.cos(phi)
            if sy > 0.38:
                return eye_z + 1.15
            return eye_z - 2.35

        cv, cf = _build_dome_grid(cx, cy, cz, rx, ry, rz, _catch_rim, n_phi=44, n_t=16)
        cv, cf, cmats, _, _ = _thicken_shell(cv, cf, MAT_IDX["helmet"], thickness=0.22, offset=-1.0, rim_mat=MAT_IDX["belt"])
        ch_ob = _new_mesh_obj("CatcherHelmet", cv, cf, cmats, parent=root, smooth=True)
        _pin_head(ch_ob)
        objs.append(ch_ob)
        objs.extend(_build_facemask(cx, cy, eye_z, arm, root, _pin_head, is_catcher=True))

    return objs


def _build_facemask(cx, cy, eye_z, arm, root, pin_fn, is_catcher=True):
    """Curved steel wire facemask cage + brow/chin padding for catcher and plate umpire."""
    bm_wire = bmesh.new()
    # Face front sits around y = cy + 5.15 (~7.23); cage wraps smoothly in front at y = cy + 5.65
    y_front = cy + 5.65
    # Curved horizontal bars spanning face width
    h_zs = (-3.4, -2.2, -1.0, 0.2, 1.2) if is_catcher else (-3.0, -1.8, -0.6, 0.5, 1.3)
    for dz in h_zs:
        w_half = 3.25 if dz > -2.4 else 2.55
        n_pts = 11
        pts = [
            np.array((cx + t * w_half, y_front - 1.55 * (t * t), eye_z + dz))
            for t in np.linspace(-1.0, 1.0, n_pts)
        ]
        tv, tf = _build_tube_along_curve(pts, radius=0.13, segs=6, closed=False)
        b_verts = [bm_wire.verts.new(tuple(p)) for p in tv]
        for f in tf:
            bm_wire.faces.new(tuple(b_verts[i] for i in f))
    # Vertical temple & center bars
    for frac in (-0.92, -0.46, 0.0, 0.46, 0.92):
        pts = [
            np.array((cx + frac * (3.25 if dz > -2.4 else 2.55), y_front - 1.55 * (frac * frac), eye_z + dz))
            for dz in np.linspace(h_zs[0], h_zs[-1], 9)
        ]
        tv, tf = _build_tube_along_curve(pts, radius=0.13, segs=6, closed=False)
        b_verts = [bm_wire.verts.new(tuple(p)) for p in tv]
        for f in tf:
            bm_wire.faces.new(tuple(b_verts[i] for i in f))

    wv, wf = _bm_to_np(bm_wire)
    bm_wire.free()
    wire_ob = _new_mesh_obj("FaceMaskWire", wv, wf, MAT_IDX["mask"], parent=root, smooth=True)
    pin_fn(wire_ob)

    # Dark protective brow & chin pads framing the mask
    bm_pad = bmesh.new()
    # Forehead pad
    bmesh.ops.create_icosphere(
        bm_pad, subdivisions=2, radius=1.0,
        matrix=Matrix.Translation((cx, y_front - 0.55, eye_z + 1.30)) @ Matrix.Diagonal((2.55, 0.52, 0.48, 1.0)),
    )
    # Chin pad
    bmesh.ops.create_icosphere(
        bm_pad, subdivisions=2, radius=1.0,
        matrix=Matrix.Translation((cx, y_front - 0.45, eye_z - 3.35)) @ Matrix.Diagonal((2.05, 0.55, 0.58, 1.0)),
    )
    if is_catcher:
        # Dangling throat guard under chin
        bmesh.ops.create_cube(
            bm_pad, size=1.0,
            matrix=Matrix.Translation((cx, y_front - 0.35, eye_z - 4.75))
            @ Matrix.Rotation(math.radians(14), 4, "X")
            @ Matrix.Diagonal((2.5, 0.35, 2.2, 1.0)),
        )
    pv, pf = _bm_to_np(bm_pad)
    bm_pad.free()
    pad_ob = _new_mesh_obj("FaceMaskPads", pv, pf, MAT_IDX["belt"], parent=root, smooth=True)
    pin_fn(pad_ob)
    return [wire_ob, pad_ob]


# ---------------------------------------------------------------------------
# 6. Crisp Parametric MLB Catcher's Chest Protector & Articulated Shin Guards
# ---------------------------------------------------------------------------
def build_catcher_armor(mh_data, bone_names, arm, root):
    """Build clean parametric 3D MLB catcher chest protector + articulated shin/knee guards (zero sawtooth!)."""
    V = mh_data["body_verts"]
    W = mh_data["weights"]
    N = _compute_vertex_normals(V, mh_data["body_faces"])
    body_tree = _build_kdtree(V)
    j = mh_data["joints"]

    belt_z = float(j["pelvis"][2]) + 1.0
    neck_z = float(j["neck"][2]) - 1.6
    knee_z = float(j["l-knee"][2])
    ankle_z = float(j["l-ankle"][2])
    objs = []

    # --- 1. Clean Parametric Segmented Chest Protector Front Slab ---
    nx, nz = 16, 18
    cv_grid = np.zeros((nz, nx, 3), dtype=np.float64)
    for iz in range(nz):
        tz = iz / float(nz - 1)  # 0 waist -> 1 collar
        z = belt_z + tz * (neck_z - belt_z)
        # Taper cleanly: wider across upper chest, narrower at waist, slight notch at collar
        half_w = 5.8 + 1.6 * math.sin(tz * math.pi * 0.85)
        for ix in range(nx):
            tx = (ix / float(nx - 1)) * 2.0 - 1.0
            x = tx * half_w
            # Curve smoothly around front torso
            y = 6.8 - 2.4 * (tx * tx)
            cv_grid[iz, ix] = (x, y, z)
    flat_raw = cv_grid.reshape(-1, 3)
    flat_proj = _project_to_surface(flat_raw, V, N, body_tree, offset=1.20)
    # Add crisp horizontal padding pillow ribs along chest protector
    tz_arr = np.repeat(np.linspace(0.0, 1.0, nz), nx)
    rib_bump = 0.28 * np.abs(np.sin(tz_arr * math.pi * 6.0))
    flat_proj[:, 1] += rib_bump
    cf = []
    cmat = []
    for iz in range(nz - 1):
        for ix in range(nx - 1):
            a = iz * nx + ix
            b = a + 1
            c = a + nx + 1
            d = a + nx
            # Outward (+Y) winding: (a->d [+Z]) x (a->b [+X]) = +Y outward!
            cf.append((a, d, c, b))
            is_border = (iz == 0 or iz == nz - 2 or ix == 0 or ix == nx - 2)
            cmat.append(MAT_IDX["helmet"] if is_border else MAT_IDX["hat"])

    cv_t, cf_t, cmat_t, _, _ = _thicken_shell(flat_proj, cf, cmat, thickness=0.55, offset=-1.0, rim_mat=MAT_IDX["belt"])
    cw_t = _transfer_weights(cv_t, V, W, tree=body_tree)
    cp_ob = _new_mesh_obj("CatcherChestProtector", cv_t, cf_t, cmat_t, parent=root, smooth=True)
    _assign_weights(cp_ob, bone_names, cw_t, arm)
    objs.append(cp_ob)

    # Back X-harness straps holding chest protector cleanly over shoulders
    bm_h = bmesh.new()
    for s_dir in (-1.0, 1.0):
        pts = np.array([
            [s_dir * 4.2, 1.5, neck_z - 0.5],
            [s_dir * 3.8, -5.2, neck_z - 2.0],
            [0.0, -5.8, 0.5 * (neck_z + belt_z)],
            [-s_dir * 4.8, -4.8, belt_z + 2.0],
        ], dtype=np.float64)
        p_surf = _project_to_surface(pts, V, N, body_tree, offset=0.85)
        tv, tf = _build_tube_along_curve(p_surf, radius=0.42, segs=6, closed=False)
        bv_h = [bm_h.verts.new(tuple(p)) for p in tv]
        for f in tf:
            bm_h.faces.new(tuple(bv_h[i] for i in f))
    hv, hf = _bm_to_np(bm_h)
    bm_h.free()
    hw = _transfer_weights(hv, V, W, tree=body_tree)
    harness_ob = _new_mesh_obj("CatcherHarness", hv, hf, MAT_IDX["belt"], parent=root, smooth=True)
    _assign_weights(harness_ob, bone_names, hw, arm)
    objs.append(harness_ob)

    # --- 2. Clean Parametric Articulated Shin & Knee Guards (Left & Right) ---
    sg_v_list, sg_f_list, sg_m_list = [], [], []
    v_off = 0
    for ms in ("l", "r"):
        kn = j[f"{ms}-knee"]
        an = j[f"{ms}-ankle"]
        na, nz_s = 12, 16
        grid = np.zeros((nz_s, na, 3), dtype=np.float64)
        for iz in range(nz_s):
            tz = iz / float(nz_s - 1)  # 0 ankle -> 1 above knee
            z = ankle_z + 1.2 + tz * (knee_z + 2.8 - (ankle_z + 1.2))
            cx_leg = an[0] + tz * (kn[0] - an[0])
            cy_leg = an[1] + tz * (kn[1] - an[1])
            rad_leg = 2.6 + 1.15 * tz
            for ia in range(na):
                ang = (ia / float(na - 1) - 0.5) * math.pi * 0.92  # wraps cleanly around front of shin
                grid[iz, ia] = (cx_leg + math.sin(ang) * rad_leg, cy_leg + math.cos(ang) * rad_leg + 0.8, z)
        pts_s = _project_to_surface(grid.reshape(-1, 3), V, N, body_tree, offset=1.18)
        # Raised molded knee cap shell (clears crouched pant knee blouse cleanly!)
        kc_bump = 0.62 * np.exp(-(((pts_s[:, 2] - knee_z) / 2.4) ** 2))
        pts_s[:, 1] += kc_bump
        f_s, m_s = [], []
        for iz in range(nz_s - 1):
            for ia in range(na - 1):
                a = iz * na + ia
                # Outward (+Y) winding: (a->a+na [+Z]) x (a->a+1 [+X]) = +Y outward!
                f_s.append((a, a + na, a + na + 1, a + 1))
                z_mid = 0.5 * (pts_s[a, 2] + pts_s[a + na, 2])
                m_s.append(MAT_IDX["helmet"] if abs(z_mid - knee_z) < 1.9 else MAT_IDX["hat"])
        sv_t, sf_t, sm_t, _, _ = _thicken_shell(pts_s, f_s, m_s, thickness=0.38, offset=-1.0, rim_mat=MAT_IDX["belt"])
        sg_v_list.append(sv_t)
        sg_f_list.extend(tuple(vi + v_off for vi in f) for f in sf_t)
        sg_m_list.extend(sm_t)
        v_off += len(sv_t)

    sg_v = np.vstack(sg_v_list)
    sg_w = _transfer_weights(sg_v, V, W, tree=body_tree)
    sg_ob = _new_mesh_obj("CatcherShinGuards", sg_v, sg_f_list, sg_m_list, parent=root, smooth=True)
    _assign_weights(sg_ob, bone_names, sg_w, arm)
    objs.append(sg_ob)
    return objs


# ---------------------------------------------------------------------------
# 7. Turned Ash Wood Bat, Regulation 5-Stall Fielder's Glove, Round Catcher's Mitt & Baseball
# ---------------------------------------------------------------------------
def build_bat_prop(root):
    """Build a 34-inch turned ash wood bat along local +Z (bottom-hand palm center at z=0, knob right below pinky)."""
    profile = [
        (-2.6, 0.35, "belt"),
        (-2.4, 1.18, "belt"),   # flared knob tucked right against heel of bottom hand!
        (-1.8, 1.15, "belt"),
        (-1.5, 0.68, "belt"),
        (0.0,  0.66, "belt"),   # bottom hand palm center
        (4.8,  0.68, "belt"),   # top hand palm center (~3.15) + grip tape
        (7.6,  0.72, "belt"),
        (7.9,  0.74, "ball"),
        (13.8, 0.96, "ball"),
        (19.8, 1.34, "ball"),
        (25.8, 1.48, "ball"),
        (30.2, 1.50, "ball"),
        (31.0, 1.38, "ball"),
        (31.2, 0.95, "ball"),
        (30.8, 0.25, "ball"),
    ]
    segs = 28
    verts, faces, mats = [], [], []
    for _ri, (z, r, _mname) in enumerate(profile):
        for si in range(segs):
            a = 2.0 * math.pi * si / segs
            verts.append((r * math.cos(a), r * math.sin(a), z))
    for ri in range(len(profile) - 1):
        m_id = MAT_IDX[profile[ri + 1][2]]
        base0, base1 = ri * segs, (ri + 1) * segs
        for si in range(segs):
            sn = (si + 1) % segs
            faces.append((base0 + si, base0 + sn, base1 + sn, base1 + si))
            mats.append(m_id)
    knob_c = len(verts)
    verts.append((0.0, 0.0, -2.65))
    for si in range(segs):
        sn = (si + 1) % segs
        faces.append((sn, si, knob_c))
        mats.append(MAT_IDX["belt"])
    tip_c = len(verts)
    verts.append((0.0, 0.0, 30.75))
    top_base = (len(profile) - 1) * segs
    for si in range(segs):
        sn = (si + 1) % segs
        faces.append((top_base + si, top_base + sn, tip_c))
        mats.append(MAT_IDX["ball"])

    ob = _new_mesh_obj("BaseballBat", np.array(verts), faces, mats, parent=root, smooth=True)
    ob.hide_render = True
    return ob


def build_glove_prop(root, side="L", is_catcher=False):
    """Sculpted regulation MLB leather fielder's glove (or round padded catcher's mitt).
    Watertight wrist cuff + heel bolster + deep leather pocket so ZERO skin/fingers ever poke out!
    """
    s = -1.0 if side == "L" else 1.0
    bm = bmesh.new()
    if is_catcher:
        # Oversized thick round padded Catcher's Mitt (~12.5 in diameter)
        bmesh.ops.create_uvsphere(
            bm, u_segments=24, v_segments=16, radius=1.0,
            matrix=Matrix.Translation((0.0, 4.4, 0.45)) @ Matrix.Diagonal((5.5, 5.9, 2.50, 1.0)),
        )
        # Deep wrist cuff completely enclosing hand/wrist base
        bmesh.ops.create_uvsphere(
            bm, u_segments=16, v_segments=12, radius=1.0,
            matrix=Matrix.Translation((0.0, 0.2, 0.0)) @ Matrix.Diagonal((3.1, 2.6, 2.4, 1.0)),
        )
        # Curved outer leather perimeter bolster around deep pocket
        for a_deg in range(-115, 120, 22):
            ar = math.radians(a_deg)
            px = math.sin(ar) * 4.4 * s
            py = 4.6 + math.cos(ar) * 4.6
            bmesh.ops.create_icosphere(
                bm, subdivisions=2, radius=1.50,
                matrix=Matrix.Translation((px, py, 1.55)) @ Matrix.Diagonal((1.0, 1.0, 0.88, 1.0)),
            )
    else:
        # Sleek sculpted 11.75-inch pro MLB pitcher/infielder's leather glove!
        # Built as a continuous curved parabolic leather shell (zero floating-sphere bear claws):
        #   - Local +Y = wrist (0.0) -> curved fingertips (9.2)
        #   - Local +Z = concave catching pocket; Local -Z = smooth convex leather back
        #   - Local +X * s = medial / thumb side; -X * s = pinky edge
        nu, nv = 24, 18
        shell_v = []
        shell_f = []
        # Outer & inner surfaces joined cleanly at the curved rim -> sleek watertight leather mitt
        for layer, thick_sign in ((0, -1.0), (1, 1.0)):
            for iv in range(nv):
                v_t = iv / float(nv - 1)          # 0 = wrist heel -> 1 = fingertip crown
                y_base = -0.35 + v_t * 9.55
                # Natural baseball glove silhouette width: sleek wrist -> wide palm/web -> rounded finger crown
                half_w = 2.05 + 1.85 * math.sin(min(1.0, v_t * 1.12) * math.pi * 0.72) * (1.0 - 0.18 * (v_t ** 3))
                if v_t > 0.76:
                    tip_u = (v_t - 0.76) / 0.24
                    half_w *= max(0.28, math.sqrt(max(0.0, 1.0 - 0.82 * tip_u * tip_u)))
                for iu in range(nu):
                    u_t = (iu / float(nu - 1)) * 2.0 - 1.0   # -1 (pinky) .. +1 (thumb)
                    x_loc = u_t * half_w * s
                    # Curved longitudinal cup: glove curls gently inward (+Z) toward fingertips & edges
                    cup_y = 2.10 * (v_t ** 1.75)
                    cup_x = 1.65 * (u_t * u_t) * (0.35 + 0.65 * v_t)
                    # Subtle longitudinal leather finger-stall flutes on the upper back (v_t > 0.38, u_t < 0.42)
                    flute = 0.0
                    if v_t > 0.35 and u_t < 0.48:
                        f_env = min(1.0, (v_t - 0.35) / 0.20) * min(1.0, (0.48 - u_t) / 0.15)
                        # 4 smooth stitched finger ribs across u_t in [-0.95, 0.42]
                        stall_phase = (u_t + 0.95) / 1.37 * 4.0 * math.pi
                        flute = 0.22 * f_env * abs(math.sin(stall_phase))
                    # Slight recessed basket-web panel between index & thumb (u_t in [0.42..0.78], v_t > 0.32)
                    web_dip = 0.0
                    if 0.38 < u_t < 0.80 and v_t > 0.30:
                        w_u = math.sin((u_t - 0.38) / 0.42 * math.pi)
                        w_v = min(1.0, (v_t - 0.30) / 0.22)
                        web_dip = -0.28 * w_u * w_v
                    # Natural leather thickness: padded heel/palm tapering sleekly toward web & fingertips
                    half_th = (0.78 - 0.36 * v_t) * (1.0 - 0.32 * (u_t * u_t)) + 0.14
                    if 0.42 < u_t < 0.76 and v_t > 0.38:
                        half_th *= 0.62
                    # Slight rounded tip drop on pinky/thumb sides for organic mitt contour
                    y_loc = y_base - 0.55 * (u_t * u_t) * v_t
                    z_mid = cup_y + cup_x + web_dip
                    if layer == 0:
                        z_loc = z_mid - half_th - flute
                    else:
                        z_loc = z_mid + half_th * 0.65
                    shell_v.append((x_loc, y_loc, z_loc))

        n_one = nu * nv
        for iv in range(nv - 1):
            for iu in range(nu - 1):
                a = iv * nu + iu
                b = a + 1
                c = a + nu + 1
                d = a + nu
                # Back surface (-Z outward normal)
                shell_f.append((a, d, c, b))
                # Inner pocket surface (+Z outward normal)
                shell_f.append((a + n_one, b + n_one, c + n_one, d + n_one))
        # Stitch outer perimeter seamlessly between back and pocket layers
        for iu in range(nu - 1):
            # Wrist rim (iv=0)
            a, b = iu, iu + 1
            shell_f.append((a, b, b + n_one, a + n_one))
            # Fingertip rim (iv=nv-1)
            a = (nv - 1) * nu + iu
            b = a + 1
            shell_f.append((a, a + n_one, b + n_one, b))
        for iv in range(nv - 1):
            # Pinky edge (iu=0)
            a, b = iv * nu, (iv + 1) * nu
            shell_f.append((a, a + n_one, b + n_one, b))
            # Thumb edge (iu=nu-1)
            a, b = iv * nu + (nu - 1), (iv + 1) * nu + (nu - 1)
            shell_f.append((a, b, b + n_one, a + n_one))

        # Sleek curved leather wrist cuff & back strap wrapping cleanly around the wrist opening
        bm_c = bmesh.new()
        bmesh.ops.create_uvsphere(
            bm_c, u_segments=18, v_segments=12, radius=1.0,
            matrix=Matrix.Translation((0.0, 0.35, -0.05)) @ Matrix.Diagonal((2.25, 1.95, 1.48, 1.0)),
        )
        cv_arr, cf_arr = _bm_to_np(bm_c)
        bm_c.free()

        gv = np.vstack([np.array(shell_v, dtype=np.float64), cv_arr])
        n_sh = len(shell_v)
        gf = shell_f + [tuple(vi + n_sh for vi in f) for f in cf_arr]
        gv = _taubin_smooth(gv, gf, iters=2, lam=0.35, mu=-0.36)

    if is_catcher:
        gv, gf = _bm_to_np(bm)
    bm.free()

    gfc = np.array([gv[list(f)].mean(axis=0) for f in gf])
    gmats = np.full(len(gf), MAT_IDX["glove"], dtype=np.int32)
    if is_catcher:
        lacing = (gfc[:, 2] > 1.85) & (np.hypot(gfc[:, 0], gfc[:, 1] - 4.6) > 3.6)
    else:
        # Subtle dark stitched leather lacing strictly along fingertip rim & closed basket web seams
        lacing = (
            ((gfc[:, 1] > 8.65) & (gfc[:, 2] > 1.65))
            | ((np.abs(gfc[:, 0] - 1.95 * s) < 0.22) & (gfc[:, 1] > 3.6) & (gfc[:, 1] < 8.4))
            | ((gfc[:, 0] * s > 1.25) & (gfc[:, 0] * s < 2.65) & (np.abs(gfc[:, 1] - 5.9) < 0.22))
        )
    gmats[lacing] = MAT_IDX["belt"]

    ob = _new_mesh_obj(f"FielderGlove_{side}{'_C' if is_catcher else ''}", gv, gf, gmats, parent=root, smooth=True)
    ob.hide_render = True
    return ob


def build_baseball_prop(root):
    """Regulation baseball (1.45 in radius) with real 3D parametric figure-8 seam stitching!"""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=22, v_segments=16, radius=1.45)
    bv_s, bf_s = _bm_to_np(bm)
    bm.free()
    # Add raised 3D figure-8 stitched seam cord right on the sphere surface!
    ts = np.linspace(0.0, math.tau, 64, endpoint=False)
    k = 0.275
    a = 1.0 - k
    c = 2.0 * math.sqrt(k * a)
    r_seam = 1.46
    seam_pts = np.stack([
        r_seam * (a * np.cos(ts) + k * np.cos(3.0 * ts)),
        r_seam * (a * np.sin(ts) - k * np.sin(3.0 * ts)),
        r_seam * (c * np.sin(2.0 * ts)),
    ], axis=1)
    sv, sf = _build_tube_along_curve(seam_pts, radius=0.075, segs=6, closed=True)
    all_v = np.vstack([bv_s, sv])
    n0 = len(bv_s)
    all_f = list(bf_s) + [tuple(vi + n0 for vi in f) for f in sf]
    all_m = [MAT_IDX["stripe"]] * len(bf_s) + [MAT_IDX["belt"]] * len(sf)
    ob = _new_mesh_obj("BaseballProp", all_v, all_f, all_m, parent=root, smooth=True)
    ob.hide_render = True
    return ob
