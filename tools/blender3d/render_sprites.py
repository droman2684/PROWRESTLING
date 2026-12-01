"""Blender: pre-render a legend as 3D-shaded sprites (8 directions x game poses).

    blender -b --python tools/blender3d/render_sprites.py -- build/sprites/hogan_poses.json [--clips stance,punch]
                                                            [--size 384] [--save]

The character is the legend's own MakeHuman body (assets/models3d/wrestler_<build>.npz), rigged with
the game's 52-bone skeleton, welded into one smooth mesh and dressed with materials painted from
rest-pose regions (the same regions the real-time shader paints): trunks, kneepads, boots,
wristbands, bandana, hair, horseshoe mustache, face paint, armbands. The baked muscle-definition
shading (vertex tint) multiplies every material. Each pose comes from tools/export_pose_set.py,
so the sprites move exactly like the game's 3D poses. Output: build/sprites/<legend>/<clip>_<f>_d<k>.png
(k = 0..7, 45 degree steps; d0 = facing the camera's right) with a transparent background, rendered
from the game's broadcast elevation.
"""
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mh_athlete  # noqa: E402

MODELS = ROOT / "assets" / "models3d"
ELEVATION = 40.0
DIRECTIONS = 8


def lin(c):
    return tuple(float(v) ** 2.2 for v in c[:3]) + (1.0,)


def make_material(name, rgb, rough=0.5, sss=0.0, sheen=0.0, spec=0.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = rough
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    if sss > 0.0 and "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = sss
        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.45, 0.25)
        if "Subsurface Scale" in bsdf.inputs:
            bsdf.inputs["Subsurface Scale"].default_value = 0.35
    if sheen > 0.0 and "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = sheen
    # base colour x baked muscle-definition shading (vertex attribute "occ")
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "occ"
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    mul.inputs[6].default_value = lin(rgb)
    nt.links.new(attr.outputs["Color"], mul.inputs[7])
    nt.links.new(mul.outputs[2], bsdf.inputs["Base Color"])
    return m


def weld(pos, *attrs):
    key = np.round(pos.astype(np.float64) * 2000.0).astype(np.int64)
    uniq, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    return pos[first], inv.reshape(-1, 3), [a[first] for a in attrs]


def regions(d, look, part, tri_c, tri_mat):
    """Material key per triangle from rest-pose position (mirrors renderer.ACTOR_FRAG)."""
    names = [str(x) for x in d["joint_names"]]
    jp = {n: d["joint_pos"][i] for i, n in enumerate(names)}
    out = np.array(["skin"] * len(tri_c), dtype=object)
    x, y, z = tri_c[:, 0], tri_c[:, 1], tri_c[:, 2]
    ax = np.abs(x)
    if part == "boots":
        out[:] = "boots"
        return out
    if part.startswith("hair"):
        out[:] = "hair"
        return out
    if part == "head_details":
        out[:] = np.where(tri_mat == 6, "sclera", np.where(tri_mat == 10, "iris", "hair"))
        return out
    tb, tt, tx = (float(v) for v in d["paint_trunk"])
    jaw, eye, hcy, eyex = (float(v) for v in d["paint_face"])
    hair_front, hair_back, _ = (float(v) for v in d["paint_hair"])
    out[tri_mat == 6] = "band"
    attire = look.get("attire", "trunks")
    bot = float(d["paint_boot_top"]) - 0.2 if attire in ("tights",) else tb
    top = float(d["paint_chest_z"]) + 3.2 if attire in ("singlet", "singlet_tights") else tt
    out[(z > bot) & (z < top) & (ax < tx)] = "trunks"
    out[(z > tt - 0.9) & (z < tt) & (ax < tx)] = "trim"
    for s in ("l", "r"):
        kc = d[f"paint_knee_{s}"]
        dist = np.linalg.norm((tri_c - kc) / np.array((1.0, 1.3, 0.85)), axis=1)
        out[dist < 3.5] = "kneepads"
    if look.get("armbands"):
        for s in ("l", "r"):
            sh, el = jp[f"{s}-shoulder"], jp[f"{s}-elbow"]
            seg = el - sh
            t = ((tri_c - sh) @ seg) / float(seg @ seg)
            rad = np.linalg.norm(tri_c - (sh + np.outer(t, seg)), axis=1)
            out[(t > 0.5) & (t < 0.64) & (rad < 5.5)] = "armbands"
    front = y > hcy + 0.9
    if look.get("face_paint") == "warrior":
        face = front & (z > jaw - 0.2) & (z < hair_front + 0.6) & (ax < 3.4)
        out[face] = "paint_a"
        band = face & (np.abs(z - eye) < 0.75)
        streak = face & (z > eye + 0.8) & (np.mod(ax * 0.9 - z * 0.35, 1.0) < 0.28)
        out[band | streak] = "paint_b"
    if look.get("headwear") == "bandana":
        out[(z > eye + 1.15) & (ax < 5.0)] = "bandana"
    if look.get("facial_hair") == "horseshoe":
        lip = (z > jaw + 1.62) & (z < jaw + 3.1) & (ax < 1.7) & (y > hcy + 2.2)
        drop = (ax > 0.95) & (ax < 1.45) & (z > jaw + 0.25) & (z < jaw + 2.2) & (y > hcy + 3.0)
        out[lip | drop] = "hair"
    elif look.get("facial_hair") in ("beard", "goatee", "stubble", "mustache"):
        beard = (z < jaw + 2.6) & (z > jaw - 1.6) & (y > hcy + 1.0) & (ax < (1.6 if look["facial_hair"] == "goatee" else 3.6))
        out[beard] = "hair" if look["facial_hair"] != "stubble" else "skin"
    if look.get("hair_style") not in ("bald", "horseshoe", "buzz") and look.get("headwear") != "bandana":
        # painted scalp under the hair shell
        out[(z > hair_back - 1.0) & ~(front & (z < hair_front))] = "hair"
    return out


def build(data, legend_dir):
    look = data["look"]
    d = np.load(MODELS / f"wrestler_{data['build']}.npz")
    names = [str(x) for x in d["joint_names"]]
    joints = {n: d["joint_pos"][i].astype(float) for i, n in enumerate(names)}
    bones = [str(b) for b in d["bones"]]
    seg = mh_athlete.bone_rest_segments(joints)
    arm_data = bpy.data.armatures.new("rig")
    arm = bpy.data.objects.new("rig", arm_data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for b in bones:
        h, t = seg[b]
        eb = arm_data.edit_bones.new(b)
        eb.head, eb.tail = tuple(h), tuple(t)
    bpy.ops.object.mode_set(mode="OBJECT")
    rest = {b.name: b.matrix_local.copy() for b in arm.data.bones}

    skin = look["skin"]
    pal = {
        "skin": make_material("skin", skin, rough=0.42, sss=0.18, spec=0.45),
        "trunks": make_material("trunks", look["trunks"], rough=0.3, sheen=0.6, spec=0.6),
        "trim": make_material("trim", look["trim"], rough=0.35),
        "kneepads": make_material("kneepads", look["kneepads"], rough=0.55),
        "boots": make_material("boots", look["boots"], rough=0.32, spec=0.6),
        "band": make_material("band", look.get("band") or (0.92, 0.92, 0.9), rough=0.7),
        "hair": make_material("hair", look["hair"], rough=0.55, sheen=0.3),
        "bandana": make_material("bandana", look.get("head_a", (0.8, 0.08, 0.07)), rough=0.75, sheen=0.3),
        "armbands": make_material("armbands", look.get("armbands") or (0.98, 0.5, 0.12), rough=0.6),
        "paint_a": make_material("paint_a", look.get("paint_a", (0.95, 0.8, 0.1)), rough=0.5),
        "paint_b": make_material("paint_b", look.get("paint_b", (0.55, 0.12, 0.62)), rough=0.5),
        "sclera": make_material("sclera", (0.86, 0.84, 0.8), rough=0.3),
        "iris": make_material("iris", (0.1, 0.07, 0.05), rough=0.2),
    }
    keys = list(pal)
    hair_parts = {"short": ["hair_short"], "long": ["hair_short", "hair_long"], "horseshoe": ["hair_horseshoe"],
                  "mane": ["hair_mane"], "afro": ["hair_afro"], "feathered": ["hair_feathered"]}
    parts = ["body", "boots", "head_details"] + hair_parts.get(look.get("hair_style", "short"), [])
    for part in parts:
        if f"{part}__pos" not in d.files:
            continue
        pos = d[f"{part}__pos"].astype(np.float64)
        tint = d[f"{part}__tint"].astype(np.float64)
        jidx, jw = d[f"{part}__j_idx"], d[f"{part}__j_w"]
        mat = d[f"{part}__mat"]
        tri_c = pos.reshape(-1, 3, 3).mean(axis=1)
        tri_mat = mat[0::3]
        reg = regions(d, look, part, tri_c, tri_mat)
        v, faces, (vt, vj, vw) = weld(pos, tint, jidx, jw)
        me = bpy.data.meshes.new(part)
        me.from_pydata([tuple(p) for p in v], [], [tuple(int(i) for i in f) for f in faces])
        for k in keys:
            me.materials.append(pal[k])
        me.polygons.foreach_set("material_index", [keys.index(r) for r in reg])
        me.polygons.foreach_set("use_smooth", [True] * len(faces))
        ca = me.color_attributes.new("occ", "FLOAT_COLOR", "POINT")
        col = np.repeat(np.clip(vt, 0.0, 1.5)[:, None], 4, axis=1)
        col[:, 3] = 1.0
        ca.data.foreach_set("color", col.astype(np.float32).ravel())
        me.update()
        ob = bpy.data.objects.new(part, me)
        bpy.context.scene.collection.objects.link(ob)
        ob.parent = arm
        groups = {b: ob.vertex_groups.new(name=b) for b in bones}
        for vi in range(len(v)):
            for k in range(4):
                w = float(vw[vi, k])
                if w > 1e-3:
                    groups[bones[int(vj[vi, k])]].add([vi], w, "ADD")
        mod = ob.modifiers.new("Armature", "ARMATURE")
        mod.object = arm
        if part == "body":
            sub = ob.modifiers.new("Subsurf", "SUBSURF")
            sub.levels = sub.render_levels = 1
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return arm, rest


def setup_scene(size, ortho=96.0, target_z=40.0):
    scene = bpy.context.scene
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = eng
            break
        except TypeError:
            continue
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    try:
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.look = "Medium High Contrast"
    except Exception:
        pass
    world = bpy.data.worlds.new("w")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.32, 0.34, 0.40, 1.0)
    bg.inputs["Strength"].default_value = 0.55
    # broadcast-style lighting fixed to the camera: key from front-left above, rim from behind
    cam_data = bpy.data.cameras.new("cam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = ortho
    cam = bpy.data.objects.new("cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    el = math.radians(ELEVATION)
    dist = 400.0
    cam.location = (0.0, -dist * math.cos(el), target_z + dist * math.sin(el))
    cam.rotation_euler = (math.pi / 2 - el, 0.0, 0.0)
    for name, energy, rot, kind, color in (
            ("key", 4.2, (math.radians(50), 0.0, math.radians(-35)), "SUN", (1.0, 0.97, 0.92)),
            ("fill", 1.0, (math.radians(70), 0.0, math.radians(60)), "SUN", (0.85, 0.9, 1.0)),
            ("rim", 3.0, (math.radians(-60), 0.0, math.radians(15)), "SUN", (0.9, 0.95, 1.0))):
        ld = bpy.data.lights.new(name, kind)
        ld.energy = energy
        ld.color = color
        if hasattr(ld, "angle"):
            ld.angle = math.radians(8.0)
        lo = bpy.data.objects.new(name, ld)
        lo.rotation_euler = rot
        scene.collection.objects.link(lo)
    return scene


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not argv:
        print(__doc__)
        return
    data = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    only = argv[argv.index("--clips") + 1].split(",") if "--clips" in argv else None
    size = int(argv[argv.index("--size") + 1]) if "--size" in argv else 384
    character = argv[argv.index("--character") + 1] if "--character" in argv else None
    if character:
        # an imported image-to-3D character (tools/blender3d/import_character.py)
        bpy.ops.wm.open_mainfile(filepath=str(Path(character).resolve()))
        for o in list(bpy.context.scene.objects):
            if o.type in ("CAMERA", "LIGHT"):
                bpy.data.objects.remove(o, do_unlink=True)
        scene = setup_scene(size)
        arm = bpy.data.objects["rig"]
        rest = {b.name: b.matrix_local.copy() for b in arm.data.bones}
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = setup_scene(size)
    out_dir = ROOT / "build" / "sprites" / (data["legend"] + ("_char" if character else ""))
    out_dir.mkdir(parents=True, exist_ok=True)
    if not character:
        arm, rest = build(data, out_dir)
    n = 0
    for clip, frames in data["clips"].items():
        if only and clip not in only:
            continue
        for fi, mats in enumerate(frames):
            for bi, pb in enumerate(arm.pose.bones):
                m = mats[bi]
                M = Matrix([m[0:4], m[4:8], m[8:12], m[12:16]])
                pb.matrix = M @ rest[pb.name]
                bpy.context.view_layer.update()
            for k in range(DIRECTIONS):
                # d0: the figure faces the camera's right (+x); figure space faces +y
                arm.rotation_euler = (0.0, 0.0, -math.pi / 2 + k * 2.0 * math.pi / DIRECTIONS)
                bpy.context.view_layer.update()
                scene.render.filepath = str(out_dir / f"{clip}_{fi}_d{k}.png")
                bpy.ops.render.render(write_still=True)
                n += 1
    if "--save" in argv:
        bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / f"{data['legend']}.blend"))
    print(f"[render-sprites] {data['legend']}: {n} frames -> {out_dir}")


if __name__ == "__main__":
    main()
