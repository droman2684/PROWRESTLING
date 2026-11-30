"""Export skinned 3D wrestler body builds for the real-time ModernGL renderer (src/render3d).

Run inside Blender 5.2 (needs the MPFB extension installed, for its CC0 MakeHuman data):
    blender --background --factory-startup --python tools/blender3d/export_wrestlers.py

Produces assets/models3d/wrestler_<build>.npz. Each holds:
  - part "body": the skinned body with wrestling gear (trunks, kneepads, boots, wrist tape),
    marked by material id and gently inflated so the gear has real 3D volume.
  - part "head_details": eyes, brows and hair.
  - the rest joints (`joint_names` / `joint_pos`) that src/render3d/rig_solver.py retargets.

Colours are not baked in. Each face carries a material id (garments.MATERIALS), so attire and
skin are coloured per wrestler at run time by the shader.

Mesh, rig and weights come from the Baseball Pro pipeline (mh_athlete.py / garments.py, copied
from E:\\FrontPageSportsBaseballPro\\tools\\blender). Every asset is CC0 or our own geometry.
"""
import sys
import time
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import mh_athlete  # noqa: E402
import garments  # noqa: E402

OUT_DIR = ROOT / "assets" / "models3d"
BONE_INDEX = {b: i for i, b in enumerate(mh_athlete.ALL_BONES)}
M = garments.MAT_IDX

# Wrestling attire is stored on these existing material slots (names kept from the shared pipeline):
#   pants  -> trunks / tights        shoe   -> boots          sock -> kneepads
#   stripe -> wrist & hand tape      jersey -> referee shirt   belt -> boot laces / sole trim
GEAR = {"trunks": M["pants"], "boots": M["shoe"], "kneepads": M["sock"], "tape": M["stripe"],
        "shirt": M["jersey"], "sole": M["belt"]}

_BASE_DETAIL = dict(mh_athlete.DEFAULT_RECIPE["detail"])

# Body builds (MakeHuman macro sliders). Weight class drives silhouette, not identity.
BUILDS = {
    "cruiser": {"height_in": 70.0, "recipe": {
        "age": "young", "race": {"caucasian": 0.45, "african": 0.30, "asian": 0.25},
        "muscle": 0.88, "weight": 0.40, "detail": _BASE_DETAIL}},
    "heavy": {"height_in": 75.5, "recipe": {
        "age": "young", "race": {"caucasian": 0.45, "african": 0.30, "asian": 0.25},
        "muscle": 1.00, "weight": 0.62, "detail": dict(_BASE_DETAIL, **{
            "measure-shoulder-dist-incr": 0.60, "measure-upperarm-circ-incr": 0.85,
            "upperarm-shoulder-muscle-incr": 0.75, "measure-neck-circ-incr": 0.60,
            "measure-thigh-circ-incr": 0.60})}},
    "super": {"height_in": 80.0, "recipe": {
        "age": "young", "race": {"caucasian": 0.45, "african": 0.30, "asian": 0.25},
        "muscle": 0.62, "weight": 1.00, "detail": dict(_BASE_DETAIL, **{
            "measure-shoulder-dist-incr": 0.70, "measure-neck-circ-incr": 0.80,
            "measure-thigh-circ-incr": 0.80, "measure-calf-circ-incr": 0.60})}},
    "referee": {"height_in": 69.0, "recipe": {
        "age": "young", "race": {"caucasian": 0.45, "african": 0.30, "asian": 0.25},
        "muscle": 0.45, "weight": 0.52, "detail": {}}},
}


# ---------------------------------------------------------------------------------------------
# Blender scaffolding (materials + flat armature), mirroring the baseball render_human helpers.
# ---------------------------------------------------------------------------------------------
def make_materials():
    for name in garments.MATERIALS:
        if bpy.data.materials.get(name) is None:
            bpy.data.materials.new(name)


def build_armature(mh_data, root):
    seg = mh_athlete.bone_rest_segments(mh_data["joints"])
    arm_data = bpy.data.armatures.new("HumanRig")
    arm = bpy.data.objects.new("HumanRig", arm_data)
    bpy.context.scene.collection.objects.link(arm)
    arm.parent = root
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for bname in mh_athlete.ALL_BONES:
        a, b = seg[bname]
        eb = arm_data.edit_bones.new(bname)
        eb.head = tuple(a)
        eb.tail = tuple(b)
    bpy.ops.object.mode_set(mode="OBJECT")
    arm.select_set(False)
    return arm


# ---------------------------------------------------------------------------------------------
# Gear: material-id painting + smooth normal inflation over the body mesh.
# ---------------------------------------------------------------------------------------------
def _smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _along_segment(P, a, b):
    """Return (t along a->b in [unbounded], radial distance) for points P."""
    d = b - a
    L = float(np.linalg.norm(d)) or 1.0
    d = d / L
    rel = P - a
    t = rel @ d
    rad = np.linalg.norm(rel - np.outer(t, d), axis=1)
    return t / L, rad


def build_geared_body(mh_data, arm, root, build):
    V = mh_data["body_verts"].copy()
    F = mh_data["body_faces"]
    W = mh_data["weights"]
    j = mh_data["joints"]
    N = garments._compute_vertex_normals(V, F)
    fc = np.array([V[list(f)].mean(axis=0) for f in F])
    mat_idx = np.full(len(F), M["skin"], dtype=np.int32)
    tint = np.ones(len(V), dtype=np.float32)
    inflate = np.zeros(len(V), dtype=np.float64)

    pelvis_z = float(j["pelvis"][2])
    hip_z = float(0.5 * (j["l-upper-leg"][2] + j["r-upper-leg"][2]))
    knee_z = float(0.5 * (j["l-knee"][2] + j["r-knee"][2]))
    ankle_z = float(0.5 * (j["l-ankle"][2] + j["r-ankle"][2]))
    hip_half_w = float(abs(j["l-upper-leg"][0] - j["r-upper-leg"][0])) * 0.5

    def on_legs(P):
        return np.abs(P[:, 0]) < hip_half_w + 6.5

    def on_torso_or_legs(P):
        # Excludes the hands/forearms that hang beside the hips in the MakeHuman A-pose.
        return np.abs(P[:, 0]) < hip_half_w + 7.0

    # Attire colour regions are painted by the shader from rest-pose position (smooth,
    # anti-aliased edges; see renderer ACTOR_FRAG). The mesh only gets gentle, smooth inflation
    # for volume, and the skin under the boots is pulled inward so the boot shell hides it.
    eye_z = float(j["l-eye"][2])
    neck_z = float(j["neck"][2])
    sh_x = float(abs(j["l-shoulder"][0]))
    el_x = float(abs(j["l-elbow"][0]))
    paint = {
        "paint_hair": np.array((eye_z + 1.45, neck_z + 1.40, float(j["head"][1])), dtype=np.float32),
    }
    if build == "referee":
        shirt_lo = pelvis_z + 1.0
        shoe_top = ankle_z + 1.0
        paint["paint_ref"] = np.array((shirt_lo, neck_z - 0.8, sh_x + 0.55 * (el_x - sh_x),
                                       hip_half_w + 7.0), dtype=np.float32)
        torso = on_torso_or_legs(V)
        inflate += 0.18 * _smoothstep(shirt_lo - 1.5, shirt_lo + 0.5, V[:, 2]) * _smoothstep(neck_z - 0.2, neck_z - 1.2, V[:, 2])
        inflate += 0.22 * _smoothstep(shirt_lo + 0.5, shirt_lo - 0.5, V[:, 2]) * torso
        under = (V[:, 2] < shoe_top - 0.3) & on_legs(V)
        inflate[under] = -0.35
        mat_idx[(fc[:, 2] < shoe_top - 0.3) & on_legs(fc)] = GEAR["boots"]
    else:
        trunk_top = pelvis_z + 2.6
        trunk_bot = hip_z - 4.2
        paint["paint_trunk"] = np.array((trunk_bot, trunk_top, hip_half_w + 7.0), dtype=np.float32)
        torso = on_torso_or_legs(V)
        inflate += 0.14 * _smoothstep(trunk_bot - 0.8, trunk_bot + 0.4, V[:, 2]) *             _smoothstep(trunk_top + 0.6, trunk_top - 0.4, V[:, 2]) * torso
        boot_top = knee_z - 0.42 * (knee_z - ankle_z)
        under = (V[:, 2] < boot_top - 0.3) & on_legs(V)
        inflate[under] = -0.35
        mat_idx[(fc[:, 2] < boot_top - 0.3) & on_legs(fc)] = GEAR["boots"]
        for s in ("l", "r"):
            kc = j[f"{s}-knee"] + np.array((0.0, 1.0, 0.0))
            paint[f"paint_knee_{s}"] = kc.astype(np.float32)
            d_v = np.linalg.norm((V - kc) / np.array((1.0, 1.3, 0.85)), axis=1)
            inflate += 0.55 * _smoothstep(3.9, 2.4, d_v)
        # Wrist tape stays face-painted (thin band; edges are hidden by its inflation).
        for s in ("l", "r"):
            t, rad = _along_segment(fc, j[f"{s}-elbow"], j[f"{s}-hand"])
            mat_idx[(t > 0.80) & (t < 0.98) & (rad < 2.4)] = GEAR["tape"]
            tv, radv = _along_segment(V, j[f"{s}-elbow"], j[f"{s}-hand"])
            inflate += 0.10 * ((tv > 0.78) & (tv < 1.0) & (radv < 2.6))

    V = V + N * inflate[:, None]
    ob = garments._new_mesh_obj("WrestlerBody", V, F, mat_idx, parent=root, tint=tint, smooth=True)
    garments._assign_weights(ob, mh_athlete.ALL_BONES, W, arm)
    return ob, paint


# ---------------------------------------------------------------------------------------------
# Mesh buffer extraction (triangulated, GPU-ready), same layout as the baseball athlete export.
# ---------------------------------------------------------------------------------------------
def extract_mesh_buffers(ob, body_uvs=None, body_fuvs=None):
    me = ob.data
    me.calc_loop_triangles()
    n_verts = len(me.vertices)
    v_jidx = np.zeros((n_verts, 4), dtype=np.uint8)
    v_jw = np.zeros((n_verts, 4), dtype=np.float32)
    vg_to_bone = {vg.index: BONE_INDEX.get(vg.name, 0) for vg in ob.vertex_groups}
    has_groups = len(ob.vertex_groups) > 0
    for vi, vert in enumerate(me.vertices):
        if has_groups and len(vert.groups):
            pairs = sorted(((vg_to_bone.get(g.group, 0), float(g.weight)) for g in vert.groups if g.weight > 1e-4),
                           key=lambda x: -x[1])[:4]
            tot = sum(w for _, w in pairs) or 1.0
            for k, (bi, w) in enumerate(pairs):
                v_jidx[vi, k] = bi
                v_jw[vi, k] = w / tot
        else:
            v_jw[vi, 0] = 1.0

    v_tint = np.ones(n_verts, dtype=np.float32)
    ca_tint = me.color_attributes.get("tint")
    if ca_tint is not None and ca_tint.domain == "POINT":
        buf = np.zeros(n_verts * 4, dtype=np.float32)
        ca_tint.data.foreach_get("color", buf)
        v_tint = buf[0::4].copy()

    n_loops = len(me.loops)
    l_uv = np.zeros((n_loops, 2), dtype=np.float32)
    if body_uvs is not None and body_fuvs is not None and len(body_fuvs) == len(me.polygons):
        uv_arr = np.asarray(body_uvs, dtype=np.float32)
        for pi, poly in enumerate(me.polygons):
            fuv = body_fuvs[pi]
            if len(fuv) == len(poly.loop_indices):
                for li, ti in zip(poly.loop_indices, fuv):
                    if 0 <= ti < len(uv_arr):
                        l_uv[li] = uv_arr[ti]

    v_co = np.zeros(n_verts * 3, dtype=np.float32)
    me.vertices.foreach_get("co", v_co)
    v_co = v_co.reshape(n_verts, 3)
    tris = me.loop_triangles
    n_tris = len(tris)
    tri_loops = np.zeros(n_tris * 3, dtype=np.int32)
    tris.foreach_get("loops", tri_loops)
    tri_loops = tri_loops.reshape(n_tris, 3)
    tri_verts = np.zeros(n_tris * 3, dtype=np.int32)
    tris.foreach_get("vertices", tri_verts)
    tri_verts = tri_verts.reshape(n_tris, 3)
    tri_mats = np.zeros(n_tris, dtype=np.int32)
    tris.foreach_get("material_index", tri_mats)

    v_nrm = np.zeros((n_verts, 3), dtype=np.float32)
    p0, p1, p2 = v_co[tri_verts[:, 0]], v_co[tri_verts[:, 1]], v_co[tri_verts[:, 2]]
    fn = np.cross(p1 - p0, p2 - p0)
    for k in range(3):
        np.add.at(v_nrm, tri_verts[:, k], fn)
    v_nrm /= np.maximum(np.linalg.norm(v_nrm, axis=1, keepdims=True), 1e-8)

    flat_v = tri_verts.reshape(-1)
    flat_l = tri_loops.reshape(-1)
    return {
        "pos": v_co[flat_v].astype(np.float32),
        "norm": v_nrm[flat_v].astype(np.float32),
        "uv": l_uv[flat_l].astype(np.float32),
        "mat": np.repeat(tri_mats.astype(np.uint8), 3),
        "tint": v_tint[flat_v].astype(np.float32),
        "j_idx": v_jidx[flat_v],
        "j_w": v_jw[flat_v],
    }


def merge_buffers(buf_list):
    return {k: np.concatenate([b[k] for b in buf_list], axis=0) for k in buf_list[0]}


def build_boots(mh_data, arm, root, top_z):
    """Boot shells: lower-leg/foot skin extracted, subdivided, inflated and smoothed so the toes
    merge into one rounded toe box. Covers everything below `top_z`."""
    V = mh_data["body_verts"]
    F = mh_data["body_faces"]
    W = mh_data["weights"]
    j = mh_data["joints"]
    hip_half_w = float(abs(j["l-upper-leg"][0] - j["r-upper-leg"][0])) * 0.5
    fc = np.array([V[list(f)].mean(axis=0) for f in F])
    mask = (fc[:, 2] <= top_z) & (np.abs(fc[:, 0]) < hip_half_w + 6.5)
    bv, bf, bw, _ = garments._extract_submesh(V, F, W, mask)
    bv, bf, bw = garments._subdivide_and_smooth(bv, bf, bw, levels=1)
    ankle_z = float(j["l-ankle"][2])
    bn = garments._compute_vertex_normals(bv, bf)
    z = bv[:, 2]
    thick = np.where(z < 0.6, 0.26, np.where(z < ankle_z + 0.5, 0.48, 0.36))
    bv = bv + bn * thick[:, None]
    # Toe box: pull every forefoot vertex onto a rounded half-ellipsoid so the separate MakeHuman
    # toes become one smooth boot toe. Blended in from the ball of the foot.
    for s in ("l", "r"):
        an = j[f"{s}-ankle"]
        ball = j[f"{s}-foot-1"]
        on_side = (bv[:, 0] * np.sign(an[0] if abs(an[0]) > 1e-3 else 1.0)) > 0.0
        fwd = bv[:, 1] - an[1]
        foot_len = float(ball[1] - an[1]) + 3.0
        sel = on_side & (bv[:, 2] < ankle_z + 0.5) & (fwd > 0.6)
        if not sel.any():
            continue
        c = np.array((ball[0], ball[1] - 0.6, 1.5))
        rad = np.array((2.25, foot_len * 0.55, 1.85))
        rel = bv[sel] - c
        k = np.sqrt(((rel / rad) ** 2).sum(axis=1))
        on_ell = c + rel / np.maximum(k, 1e-6)[:, None]
        w = _smoothstep(0.6, 2.6, fwd[sel])[:, None]
        bv[sel] = bv[sel] * (1.0 - w) + on_ell * w
    bv = garments._taubin_smooth(bv, bf, iters=8)
    bv[:, 2] = np.maximum(bv[:, 2], 0.04)
    bfc = np.array([bv[list(f)].mean(axis=0) for f in bf])
    bmat = np.full(len(bf), GEAR["boots"], dtype=np.int32)
    bmat[bfc[:, 2] < 0.55] = GEAR["sole"]
    tint = np.ones(len(bv), dtype=np.float32)
    tint[bv[:, 2] > top_z - 0.7] = 0.75          # cuff
    ob = garments._new_mesh_obj("Boots", bv, bf, bmat, parent=root, tint=tint, smooth=True)
    garments._assign_weights(ob, mh_athlete.ALL_BONES, bw, arm)
    return ob


def lift_hair(objs, amount=0.10):
    """Push the hair shell off the scalp so it never z-fights with the skin at the hairline."""
    for ob in objs:
        if ob.name.startswith("Hair"):
            me = ob.data
            n = len(me.vertices)
            co = np.zeros(n * 3, dtype=np.float64)
            me.vertices.foreach_get("co", co)
            co = co.reshape(n, 3)
            faces = [tuple(p.vertices) for p in me.polygons]
            nrm = garments._compute_vertex_normals(co, faces)
            co = co + nrm * amount
            me.vertices.foreach_set("co", co.reshape(-1))
            me.update()


def export_build(build, spec):
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    make_materials()
    mh_data = mh_athlete.compose_mesh(spec["recipe"], height_in=spec["height_in"])
    garments.smooth_anatomical_weights(mh_data)
    root = bpy.data.objects.new("ExportRoot", None)
    bpy.context.scene.collection.objects.link(root)
    arm = build_armature(mh_data, root)

    parts = {}
    body, paint = build_geared_body(mh_data, arm, root, build)
    parts["body"] = extract_mesh_buffers(body, body_uvs=mh_data["body_uvs"], body_fuvs=mh_data["body_fuvs"])
    j = mh_data["joints"]
    knee_z = float(0.5 * (j["l-knee"][2] + j["r-knee"][2]))
    ankle_z = float(0.5 * (j["l-ankle"][2] + j["r-ankle"][2]))
    boot_top = ankle_z + 1.0 if build == "referee" else knee_z - 0.42 * (knee_z - ankle_z)
    parts["boots"] = extract_mesh_buffers(build_boots(mh_data, arm, root, boot_top))
    head_obs = garments.build_head_details(mh_data, mh_athlete.ALL_BONES, arm, root, headgear="none")
    lift_hair(head_obs)
    parts["head_details"] = merge_buffers([extract_mesh_buffers(o) for o in head_obs])

    joints = mh_data["joints"]
    save = {
        "build": np.array(build),
        "height_in": np.array(spec["height_in"], dtype=np.float32),
        "bones": np.array(mh_athlete.ALL_BONES),
        "materials": np.array(garments.MATERIALS),
        "part_names": np.array(list(parts.keys())),
        "joint_names": np.array(list(joints.keys())),
        "joint_pos": np.array([joints[k] for k in joints], dtype=np.float32),
    }
    save.update(paint)
    tris = 0
    for pname, bufs in parts.items():
        tris += len(bufs["pos"]) // 3
        for k, arr in bufs.items():
            save[f"{pname}__{k}"] = arr
    out = OUT_DIR / f"wrestler_{build}.npz"
    np.savez_compressed(out, **save)
    print(f"[export-wrestlers] {out.name}: {out.stat().st_size / 1048576:.2f} MB, {tris:,} tris, "
          f"{time.time() - t0:.1f}s")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    builds = argv or list(BUILDS)
    for b in builds:
        export_build(b, BUILDS[b])


if __name__ == "__main__":
    main()
