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
import math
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
    # Phase 7 silhouettes
    "cruiser_tall": {"height_in": 73.0, "recipe": {
        "age": "young", "race": {"caucasian": 0.45, "african": 0.30, "asian": 0.25},
        "muscle": 0.80, "weight": 0.36, "detail": dict(_BASE_DETAIL, **{
            "measure-shoulder-dist-incr": 0.25, "measure-thigh-circ-incr": 0.30})}},
    "heavy_round": {"height_in": 74.5, "recipe": {
        "age": "young", "race": {"caucasian": 0.45, "african": 0.30, "asian": 0.25},
        "muscle": 0.62, "weight": 0.88, "detail": dict(_BASE_DETAIL, **{
            "measure-neck-circ-incr": 0.70, "measure-thigh-circ-incr": 0.70})}},
    "heavy_muscle": {"height_in": 76.0, "recipe": {
        "age": "young", "race": {"caucasian": 0.45, "african": 0.30, "asian": 0.25},
        "muscle": 1.00, "weight": 0.74, "detail": dict(_BASE_DETAIL, **{
            "measure-shoulder-dist-incr": 0.90, "measure-upperarm-circ-incr": 1.00,
            "upperarm-shoulder-muscle-incr": 1.00, "lowerarm-scale-horiz-incr": 0.60,
            "measure-neck-circ-incr": 0.85, "measure-thigh-circ-incr": 0.75})}},
    "giant": {"height_in": 84.0, "recipe": {
        "age": "young", "race": {"caucasian": 0.45, "african": 0.30, "asian": 0.25},
        "muscle": 0.58, "weight": 0.95, "detail": dict(_BASE_DETAIL, **{
            "measure-shoulder-dist-incr": 0.80, "measure-neck-circ-incr": 0.90,
            "measure-thigh-circ-incr": 0.85, "measure-calf-circ-incr": 0.70})}},
    "referee": {"height_in": 69.0, "recipe": {
        "age": "young", "race": {"caucasian": 0.45, "african": 0.30, "asian": 0.25},
        "muscle": 0.45, "weight": 0.52, "detail": {}}},
}


# Per-legend bodies (look-and-animation step 2): each active legend gets their own silhouette and
# head shape at their real height. Identity at broadcast distance comes from build, head, hair
# and gear, so these lean on proportions rather than facial likeness. Exported as
# wrestler_legend_<id>.npz; render3d.appearance.LEGEND_LOOKS points each legend at theirs.
def _legend(height_in, muscle, weight, race, **detail):
    return {"height_in": height_in, "recipe": {"age": "young", "race": race, "muscle": muscle,
                                                "weight": weight, "detail": dict(_BASE_DETAIL, **detail)}}


_CAU = {"caucasian": 0.85, "african": 0.05, "asian": 0.10}
_POLY = {"caucasian": 0.35, "african": 0.40, "asian": 0.25}
LEGENDS = {
    # Towering, thick-armed, broad and a little thick through the middle; big jaw and nose.
    "hogan": _legend(78.0, 1.0, 0.80, _CAU, **{
        "measure-shoulder-dist-incr": 1.0, "measure-upperarm-circ-incr": 0.60, "upperarm-muscle-incr": 1.0,
        "upperarm-shoulder-muscle-incr": 1.0, "torso-muscle-pectoral-incr": 0.8, "stomach-pregnant-incr": 0.25,
        "measure-waist-circ-incr": 0.45, "measure-neck-circ-incr": 0.9, "chin-prominent-incr": 0.6,
        "chin-width-incr": 0.5, "nose-scale-vert-incr": 0.5, "nose-hump-incr": 0.5, "head-square": 0.5,
        "lowerarm-muscle-incr": 0.8, "measure-thigh-circ-incr": 0.20}),
    # Compact and thick: bull neck, round shaved head, barrel chest.
    "austin": _legend(73.5, 0.95, 0.70, _CAU, **{
        "measure-shoulder-dist-incr": 0.6, "measure-upperarm-circ-incr": 0.45, "measure-neck-circ-incr": 1.0,
        "neck-scale-horiz-incr": 0.6, "torso-scale-depth-incr": 0.5, "torso-muscle-pectoral-incr": 0.6,
        "head-round": 0.6, "head-fat-incr": 0.3, "chin-width-incr": 0.4, "stomach-pregnant-incr": 0.1,
        "measure-thigh-circ-incr": 0.24}),
    # Big V-taper: wide lats and shoulders, big pecs and arms, tight waist.
    "rock": _legend(76.0, 1.0, 0.66, _POLY, **{
        "measure-shoulder-dist-incr": 1.0, "torso-vshape-incr": 1.0, "torso-muscle-dorsi-incr": 0.9,
        "torso-muscle-pectoral-incr": 1.0, "measure-upperarm-circ-incr": 0.57, "upperarm-muscle-incr": 0.9,
        "upperarm-shoulder-muscle-incr": 1.0, "measure-waist-circ-decr": 0.3, "stomach-tone-incr": 0.8,
        "measure-neck-circ-incr": 0.8, "head-oval": 0.5, "chin-prominent-incr": 0.4, "eyebrows-angle-up": 0.4}),
    # Average athletic build, softer chest, long face.
    "flair": _legend(72.5, 0.62, 0.52, _CAU, **{
        "measure-shoulder-dist-incr": 0.3, "torso-muscle-pectoral-incr": 0.2, "stomach-tone-decr": 0.2,
        "head-oval": 0.7, "head-scale-vert-incr": 0.3, "nose-scale-vert-incr": 0.4, "chin-height-incr": 0.3,
        "mouth-scale-horiz-incr": 0.2}),
    # Lean, toned showman.
    "hbk": _legend(72.0, 0.86, 0.38, _CAU, **{
        "measure-shoulder-dist-incr": 0.45, "torso-vshape-incr": 0.6, "stomach-tone-incr": 1.0,
        "measure-waist-circ-decr": 0.4, "upperarm-muscle-incr": 0.5, "head-oval": 0.5,
        "chin-prominent-incr": 0.3, "cheek-bones-incr": 0.4}),
    # Solid technician: square jaw, thick thighs, long torso.
    "bret": _legend(72.5, 0.84, 0.48, _CAU, **{
        "measure-shoulder-dist-incr": 0.45, "measure-thigh-circ-incr": 0.24, "torso-scale-vert-incr": 0.3,
        "head-square": 0.7, "chin-width-incr": 0.6, "chin-bones-incr": 0.5, "nose-scale-vert-incr": 0.3}),
    # Stocky power: thick neck and chest, strong jaw under a beard.
    "macho": _legend(73.0, 0.95, 0.62, _CAU, **{
        "measure-shoulder-dist-incr": 0.7, "torso-muscle-pectoral-incr": 0.9, "torso-scale-depth-incr": 0.4,
        "measure-upperarm-circ-incr": 0.48, "measure-neck-circ-incr": 1.0, "neck-scale-horiz-incr": 0.5,
        "chin-prominent-incr": 0.5, "nose-hump-incr": 0.6, "nose-scale-vert-incr": 0.3, "head-rectangular": 0.5}),
    # Bodybuilder: maxed shoulders, traps, arms and lats.
    "warrior": _legend(75.0, 1.0, 0.72, _CAU, **{
        "measure-shoulder-dist-incr": 1.0, "torso-vshape-incr": 1.0, "torso-muscle-dorsi-incr": 1.0,
        "torso-muscle-pectoral-incr": 1.0, "measure-upperarm-circ-incr": 0.60, "upperarm-muscle-incr": 1.0,
        "upperarm-shoulder-muscle-incr": 1.0, "lowerarm-muscle-incr": 1.0, "measure-neck-circ-incr": 1.0,
        "stomach-tone-incr": 1.0, "measure-waist-circ-decr": 0.2, "measure-thigh-circ-incr": 0.32,
        "upperleg-muscle-incr": 0.8, "head-square": 0.4}),
    # Thick, blocky muscle: chest and arms, square head, short neck.
    "cena": _legend(73.0, 1.0, 0.66, _CAU, **{
        "measure-shoulder-dist-incr": 0.8, "torso-muscle-pectoral-incr": 1.0, "torso-scale-depth-incr": 0.4,
        "measure-upperarm-circ-incr": 0.54, "upperarm-muscle-incr": 0.9, "measure-neck-circ-incr": 0.9,
        "measure-neck-height-decr": 0.4, "head-square": 0.8, "chin-width-incr": 0.6, "measure-thigh-circ-incr": 0.24}),
    # The giant: huge frame, big belly, very large head and hands, long jaw.
    "andre": _legend(86.0, 0.55, 1.0, _CAU, **{
        "measure-shoulder-dist-incr": 1.0, "torso-scale-depth-incr": 1.0, "torso-scale-horiz-incr": 0.6,
        "stomach-pregnant-incr": 0.9, "measure-waist-circ-incr": 1.0, "measure-neck-circ-incr": 1.0,
        "neck-double-incr": 0.4, "head-scale-horiz-incr": 0.6, "head-scale-vert-incr": 0.6,
        "head-fat-incr": 0.6, "chin-height-incr": 0.6, "chin-prognathism-incr": 0.4, "nose-scale-horiz-incr": 0.8,
        "nose-scale-vert-incr": 0.6, "nose-flaring-incr": 0.6, "forehead-nubian-incr": 0.4,
        "measure-thigh-circ-incr": 0.40, "measure-calf-circ-incr": 0.8, "lowerarm-scale-horiz-incr": 0.8}),
}
# Muscle pass: the macro "muscle" slider tops out at 1.0, so wrestler-grade size and definition
# come from pushing the individual muscle targets past 1 (they are linear morphs). Scale per legend:
# bodybuilders highest, Flair and Andre lowest.
MUSCLE_BOOST = {"warrior": 1.0, "rock": 0.95, "hogan": 0.9, "cena": 0.9, "macho": 0.8, "austin": 0.75,
                "bret": 0.6, "hbk": 0.6, "flair": 0.3, "andre": 0.25}
_MUSCLE_TARGETS = {
    "torso-muscle-pectoral-incr": 1.6, "torso-muscle-dorsi-incr": 1.5, "upperarm-shoulder-muscle-incr": 1.6,
    "upperarm-muscle-incr": 1.4, "lowerarm-muscle-incr": 1.2, "upperleg-muscle-incr": 0.7,
    "lowerleg-muscle-incr": 0.9, "stomach-tone-incr": 1.6, "torso-vshape-incr": 1.2,
    "measure-neck-circ-incr": 1.1,
}
# RC8 per-legend face sculpts (MakeHuman face morphs)
LEGEND_FACES = {'hogan': {'nose-scale-vert-incr': 1.0, 'nose-hump-incr': 1.0, 'nose-width2-incr': 0.72, 'eyebrows-trans-down': 0.72, 'chin-height-incr': 0.54, 'forehead-nubian-incr': 0.54, 'mouth-scale-horiz-incr': 0.36}, 'austin': {'eyebrows-trans-down': 0.9, 'nose-volume-incr': 0.54, 'mouth-lowerlip-volume-incr': 0.54, 'chin-prominent-incr': 0.72, 'head-round': 0.54, 'head-scale-horiz-incr': 0.72, 'nose-scale-vert-decr': 0.54, 'mouth-scale-horiz-decr': 0.54, 'chin-height-decr': 0.54}, 'rock': {'eyebrows-angle-up': 1.0, 'cheek-bones-incr': 1.0, 'nose-flaring-incr': 0.9, 'nose-scale-horiz-incr': 0.72, 'mouth-lowerlip-volume-incr': 0.9, 'mouth-upperlip-volume-incr': 0.54, 'chin-width-incr': 0.9}, 'flair': {'nose-scale-vert-incr': 0.9, 'nose-point-down': 0.72, 'chin-prominent-incr': 0.54, 'cheek-volume-decr': 0.54, 'head-scale-horiz-decr': 0.36, 'mouth-scale-horiz-incr': 0.54}, 'hbk': {'cheek-bones-incr': 0.9, 'chin-cleft-incr': 0.9, 'nose-scale-horiz-decr': 0.36, 'eyebrows-trans-down': 0.36, 'cheek-volume-decr': 0.36}, 'bret': {'chin-width-incr': 1.0, 'nose-hump-incr': 0.54, 'eyebrows-trans-down': 0.54, 'cheek-bones-incr': 0.54}, 'macho': {'nose-hump-incr': 1.0, 'nose-scale-vert-incr': 0.72, 'chin-prominent-incr': 0.72, 'eyebrows-trans-down': 0.72, 'cheek-volume-decr': 0.36}, 'warrior': {'chin-prominent-incr': 0.9, 'nose-scale-horiz-incr': 0.54, 'eyebrows-trans-down': 0.54, 'cheek-bones-incr': 0.72}, 'cena': {'chin-width-incr': 1.0, 'chin-cleft-incr': 1.0, 'mouth-scale-horiz-incr': 0.54, 'ear-scale-incr': 0.54, 'ear-flap-incr': 0.54}, 'andre': {'nose-volume-incr': 1.0, 'nose-scale-horiz-incr': 1.0, 'chin-prognathism-incr': 0.9, 'mouth-lowerlip-volume-incr': 0.9, 'forehead-nubian-incr': 0.72, 'ear-scale-incr': 0.72}}
for _lid, _spec in LEGENDS.items():
    _spec["recipe"]["detail"].update(LEGEND_FACES.get(_lid, {}))
    _b = MUSCLE_BOOST.get(_lid, 0.6)
    _det = _spec["recipe"]["detail"]
    for _t, _peak in _MUSCLE_TARGETS.items():
        _det[_t] = max(float(_det.get(_t, 0.0)), _b * _peak)
    if _lid in ("hogan", "andre", "austin"):
        _det["stomach-tone-incr"] = _b * 0.6          # thicker through the middle
    # Squarer, video-game silhouettes: blocky heads and jaws, broad square shoulders and torso.
    for _t, _v in (("head-square", 0.85), ("chin-width-incr", 0.6), ("chin-bones-incr", 0.5),
                   ("measure-shoulder-dist-incr", 0.55 if _lid in ("hbk", "flair") else 1.0),
                   ("torso-scale-horiz-incr", 0.15 if _lid in ("hbk", "flair") else (0.6 if _lid == "andre" else 0.35)),
                   ("neck-scale-horiz-incr", 0.5)):
        _det[_t] = max(float(_det.get(_t, 0.0)), _v)
    BUILDS[f"legend_{_lid}"] = _spec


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


def build_long_hair(mh_data, arm, root):
    """Shoulder-length hair: the cropped scalp cap plus a curtain falling from the back of the head to
    the shoulder blades. Strand texture comes from a per-vertex tint ripple; weights blend head ->
    neck -> upper spine down the curtain so it follows the head and settles on the back."""
    j = mh_data["joints"]
    V = mh_data["body_verts"]
    head = j["head"]
    eye_z = float(j["l-eye"][2])
    neck_z = float(j["neck"][2])
    # Skull radius from the body mesh around the head joint
    near = V[(V[:, 2] > eye_z) & (V[:, 2] < eye_z + 3.0)]
    rad = float(np.percentile(np.hypot(near[:, 0] - head[0], near[:, 1] - head[1]), 92)) + 0.55
    n_a, n_z = 26, 14
    z_top = eye_z + 3.6
    z_bot = neck_z - 6.0
    verts, tints, wts = [], [], []
    bi = {b: i for i, b in enumerate(mh_athlete.ALL_BONES)}
    for iz in range(n_z + 1):
        tz = iz / n_z
        z = z_top + (z_bot - z_top) * tz
        r = rad * (1.0 + 0.04 * tz)
        cy = head[1] - 0.4 - 1.9 * tz                                  # drapes down the back
        for ia in range(n_a + 1):
            u = ia / n_a
            a = math.radians(-96.0 + 192.0 * u)                        # wraps the back of the head
            narrow = 1.0 - 0.30 * tz * abs(2.0 * u - 1.0)              # tapers toward the ends
            x = head[0] + math.sin(a) * r * narrow
            y = cy - math.cos(a) * r * (0.95 - 0.30 * tz)
            # uneven strand ends on the last rows
            zz = z - (0.0 if tz < 0.8 else (0.6 + 0.6 * math.sin(ia * 2.7)) * (tz - 0.8) * 9.0)
            verts.append((x, y, zz))
            tints.append(0.70 + 0.30 * (0.5 + 0.5 * math.sin(a * 41.0 + tz * 3.0)))
            w = np.zeros(len(mh_athlete.ALL_BONES), dtype=np.float32)
            w_head = max(0.0, 1.0 - tz * 1.7)
            w_spine = max(0.0, tz * 1.6 - 0.6)
            w_neck = max(0.0, 1.0 - w_head - w_spine)
            w[bi["head"]], w[bi["neck_01"]], w[bi["spine_03"]] = w_head, w_neck, w_spine
            wts.append(w / max(1e-6, w.sum()))
    faces = []
    for iz in range(n_z):
        for ia in range(n_a):
            v0 = iz * (n_a + 1) + ia
            faces.append((v0, v0 + 1, v0 + n_a + 2, v0 + n_a + 1))
    ob = garments._new_mesh_obj("HairLong", np.asarray(verts), faces, M["hair"], parent=root,
                                tint=np.asarray(tints, dtype=np.float32), smooth=True)
    garments._assign_weights(ob, mh_athlete.ALL_BONES, np.asarray(wts), arm)
    return ob


def _head_frame(mh_data):
    j = mh_data["joints"]
    V = mh_data["body_verts"]
    head = j["head"]
    eye_z = float(j["l-eye"][2])
    neck_z = float(j["neck"][2])
    near = V[(V[:, 2] > eye_z) & (V[:, 2] < eye_z + 3.0)]
    rad = float(np.percentile(np.hypot(near[:, 0] - head[0], near[:, 1] - head[1]), 92)) + 0.55
    top = float(V[np.hypot(V[:, 0] - head[0], V[:, 1] - head[1]) < rad + 1.0][:, 2].max())
    return head, eye_z, neck_z, rad, top


def _hair_surface(name, mh_data, arm, root, n_u, n_v, point, keep=None):
    """Generic hair shell: point(u, v) -> (x, y, z, tint, drape) over a (n_u x n_v) grid; drape in
    0..1 moves the skin weights from the head down to the neck / upper spine. keep(u, v) drops
    quads (face openings)."""
    bi = {b: i for i, b in enumerate(mh_athlete.ALL_BONES)}
    verts, tints, wts = [], [], []
    for iv in range(n_v + 1):
        for iu in range(n_u + 1):
            x, y, z, t, drape = point(iu / n_u, iv / n_v)
            verts.append((x, y, z))
            tints.append(t)
            w = np.zeros(len(mh_athlete.ALL_BONES), dtype=np.float32)
            w_head = max(0.0, 1.0 - drape * 1.7)
            w_spine = max(0.0, drape * 1.6 - 0.6)
            w[bi["head"]], w[bi["neck_01"]], w[bi["spine_03"]] = w_head, max(0.0, 1.0 - w_head - w_spine), w_spine
            wts.append(w / max(1e-6, w.sum()))
    faces = []
    for iv in range(n_v):
        for iu in range(n_u):
            if keep is not None and not keep((iu + 0.5) / n_u, (iv + 0.5) / n_v):
                continue
            v0 = iv * (n_u + 1) + iu
            faces.append((v0, v0 + 1, v0 + n_u + 2, v0 + n_u + 1))
    used = sorted({i for f in faces for i in f})
    remap = {o: n for n, o in enumerate(used)}
    verts = np.asarray(verts)[used]
    faces = [tuple(remap[i] for i in f) for f in faces]
    ob = garments._new_mesh_obj(name, verts, faces, M["hair"], parent=root,
                                tint=np.asarray(tints, dtype=np.float32)[used], smooth=True)
    garments._assign_weights(ob, mh_athlete.ALL_BONES, np.asarray(wts)[used], arm)
    return ob


def _strands(a, z, k=1.0):
    return 0.72 + 0.28 * (0.5 + 0.5 * math.sin(a * 37.0 * k + z * 1.7)) * (0.8 + 0.2 * math.sin(a * 11.0))


def _skull(mh_data):
    """Ellipsoid fitted to the cranium: centre (x, y, z) and radii (rx, ry, rz)."""
    head, eye_z, neck_z, rad, top = _head_frame(mh_data)
    V = mh_data["body_verts"]
    band = V[(V[:, 2] > eye_z + 0.4) & (V[:, 2] < eye_z + 2.6) & (np.hypot(V[:, 0] - head[0], V[:, 1] - head[1]) < rad + 2.0)]
    y0, y1 = float(np.percentile(band[:, 1], 1)), float(np.percentile(band[:, 1], 99))
    x0, x1 = float(np.percentile(band[:, 0], 2)), float(np.percentile(band[:, 0], 98))
    cz = eye_z + 0.6
    return (0.5 * (x0 + x1), 0.5 * (y0 + y1), cz), (0.5 * (x1 - x0), 0.5 * (y1 - y0), top - cz), eye_z, neck_z


def _on_skull(sk, a, ph, off):
    """Point on the skull ellipsoid at azimuth a (0 = back of the head, +x side positive) and polar
    angle ph from the crown, pushed out by `off` inches."""
    (cx, cy, cz), (rx, ry, rz) = sk[0], sk[1]
    dx, dy, dz = math.sin(ph) * math.sin(a), -math.sin(ph) * math.cos(a), math.cos(ph)
    x, y, z = cx + rx * dx, cy + ry * dy, cz + rz * dz
    n = np.array((dx / rx, dy / ry, dz / rz))
    n /= np.linalg.norm(n)
    return x + n[0] * off, y + n[1] * off, z + n[2] * off


def _hanging(sk, a, base, t, length, flare, back):
    """Continue a strand below the skull's equator: straight down with a little flare and drape."""
    (cx, cy, cz) = sk[0]
    x, y, z = base
    ox, oy = x - cx, y - cy
    m = math.hypot(ox, oy) or 1.0
    return (x + ox / m * flare * t, y + oy / m * flare * t - back * t * t, z - length * t)


def _shell_style(name, mh_data, arm, root, a_span, ph_top, ph_end, off, hang, flare=0.6, back=1.6,
                 n_u=34, n_v=18, ragged=1.0, tint_k=1.0, hang_span=100.0):
    """Skull-hugging hair: rows from the hairline (ph_top(a)) to ph_end on the skull, then `hang`
    inches of hanging hair. off(t) is the volume over the scalp along the shell (t 0..1)."""
    sk = _skull(mh_data)
    v_skull = 0.62 if hang > 0 else 1.0

    def pt(u, v):
        # Wide at the hairline (wraps toward the temples), narrowing to behind the ears where the
        # hair hangs, so nothing falls across the face.
        k = min(1.0, v / v_skull) if v_skull > 0 else 1.0
        k = k * k * (3.0 - 2.0 * k)
        span = a_span + (min(a_span, hang_span) - a_span) * k
        a = math.radians(-span + 2.0 * span * u)
        p0 = math.radians(ph_top(-a_span + 2.0 * a_span * u))
        if v <= v_skull:
            t = v / v_skull
            ph = p0 + (math.radians(ph_end) - p0) * t
            x, y, z = _on_skull(sk, a, ph, off(t))
            drape = 0.0
        else:
            t = (v - v_skull) / (1.0 - v_skull)
            base = _on_skull(sk, a, math.radians(ph_end), off(1.0))
            x, y, z = _hanging(sk, a, base, t, hang, flare, back)
            z -= ragged * (0.5 + 0.7 * abs(math.sin(u * 53.0))) * max(0.0, t - 0.65) * 4.0
            drape = t
        return x, y, z, _strands(a, z, tint_k), drape
    return _hair_surface(name, mh_data, arm, root, n_u, n_v, pt)


def build_horseshoe_hair(mh_data, arm, root):
    """Bald crown; hair from the temples around the back of the head, falling to the shoulders."""
    return _shell_style("HairHorseshoe", mh_data, arm, root, a_span=122.0,
                        ph_top=lambda a: 62.0 + 26.0 * (abs(a) / 122.0) ** 1.5, ph_end=98.0,
                        off=lambda t: 0.18 + 0.55 * t, hang=9.0, flare=0.9, back=1.4, hang_span=96.0)


def build_mane_hair(mh_data, arm, root):
    """Full mane parted in the middle, volume over the sides, layered ends past the shoulders."""
    return _shell_style("HairMane", mh_data, arm, root, a_span=158.0,
                        ph_top=lambda a: 0.0 if abs(a) < 120.0 else 6.0 + 30.0 * (abs(a) - 120.0) / 38.0,
                        ph_end=100.0, off=lambda t: 0.30 + 0.75 * math.sin(math.pi * 0.5 * t), hang=10.0,
                        flare=1.0, back=2.0, n_u=40, tint_k=1.3, hang_span=102.0)


def build_feathered_hair(mh_data, arm, root):
    """Feathered and swept back: lift over the forehead, full on top, ending at the nape."""
    def ph_top(a):
        return 0.0 if abs(a) < 110.0 else 4.0 + 46.0 * (abs(a) - 110.0) / 62.0

    return _shell_style("HairFeathered", mh_data, arm, root, a_span=172.0, ph_top=ph_top, ph_end=104.0,
                        off=lambda t: 1.05 - 0.55 * t, hang=2.8, flare=0.5, back=0.6, n_u=42, tint_k=0.8,
                        hang_span=112.0)


def build_afro_hair(mh_data, arm, root):
    """Big curly puff around the head with the face left open."""
    head, eye_z, neck_z, rad, top = _head_frame(mh_data)
    c = (head[0], head[1] - 0.5, eye_z + 1.6)

    def pt(u, v):
        th = math.radians(360.0 * u)
        ph = math.radians(8.0 + 132.0 * v)        # from the crown down past the ears
        curl = 1.0 + 0.07 * math.sin(th * 9.0) * math.sin(ph * 7.0) + 0.05 * math.sin(th * 23.0 + ph * 13.0)
        rx, ry, rz = rad * 1.42 * curl, rad * 1.36 * curl, rad * 1.30 * curl
        x = c[0] + rx * math.sin(ph) * math.sin(th)
        y = c[1] - ry * math.sin(ph) * math.cos(th)
        z = c[2] + rz * math.cos(ph)
        t = 0.62 + 0.38 * (0.5 + 0.5 * math.sin(th * 31.0) * math.sin(ph * 29.0))
        return x, y, z, t, max(0.0, (ph - 1.6) * 0.4)

    def keep(u, v):
        th = 360.0 * u
        face = abs(((th + 180.0) % 360.0) - 180.0) > 128.0      # front of the head is +y
        return not (face and v > 0.36)
    return _hair_surface("HairAfro", mh_data, arm, root, 40, 18, pt, keep)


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
    face_obs = [o for o in head_obs if not o.name.startswith("Hair")]
    hair_obs = [o for o in head_obs if o.name.startswith("Hair")]
    parts["head_details"] = merge_buffers([extract_mesh_buffers(o) for o in face_obs])   # eyes, brows
    if hair_obs:
        parts["hair_short"] = merge_buffers([extract_mesh_buffers(o) for o in hair_obs])
    parts["hair_long"] = extract_mesh_buffers(build_long_hair(mh_data, arm, root))
    parts["hair_horseshoe"] = extract_mesh_buffers(build_horseshoe_hair(mh_data, arm, root))
    parts["hair_mane"] = extract_mesh_buffers(build_mane_hair(mh_data, arm, root))
    parts["hair_afro"] = extract_mesh_buffers(build_afro_hair(mh_data, arm, root))
    parts["hair_feathered"] = extract_mesh_buffers(build_feathered_hair(mh_data, arm, root))

    joints = mh_data["joints"]
    # Phase 7 attire / face paint parameters (rest-pose inches)
    paint["paint_boot_top"] = np.array(boot_top, dtype=np.float32)
    paint["paint_chest_z"] = np.array(float(j["spine-2"][2]), dtype=np.float32)
    paint["paint_face"] = np.array((float(j["jaw"][2]), float(j["l-eye"][2]), float(j["head"][1]),
                                    float(abs(j["l-eye"][0]))), dtype=np.float32)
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
    # Muscle-definition / cavity shading baked into the vertex tint (tools/bake_body_shading.py).
    import importlib.util as _ilu
    _spec = _ilu.spec_from_file_location("bake_body_shading", str(Path(__file__).resolve().parents[1] / "bake_body_shading.py"))
    _bake = _ilu.module_from_spec(_spec)
    _spec.loader.exec_module(_bake)
    _bake.bake_file(Path(out), force=True)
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
