"""Blender: rebuild an exported paired move (tools/export_move_anim.py) as two keyframed wrestlers.

    blender --python tools/blender3d/import_move_anim.py -- build/moves/vertical_suplex.json [--save out.blend]

Creates, for each wrestler: an armature built from the body build's rest joints (the same 52-bone rig
the game uses), the skinned body / boots / head mesh with vertex groups from the exported weights,
simple attire-coloured materials, and one keyframe per game tick (60 fps). Scrub the timeline to
inspect contact and timing; `--save` writes a .blend (background runs save automatically).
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
MAT_COLOURS = {4: "skin", 1: "trunks", 3: "boots", 2: "kneepads", 11: "hair", 6: "tape", 10: "sole"}


def material(name, rgb):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (*[c ** 2.2 for c in rgb], 1.0)
        bsdf.inputs["Roughness"].default_value = 0.5
    return m


def build_wrestler(tag: str, build: str, look: dict):
    d = np.load(MODELS / f"wrestler_{build}.npz")
    names = [str(x) for x in d["joint_names"]]
    joints = {n: d["joint_pos"][i].astype(float) for i, n in enumerate(names)}
    bones = [str(b) for b in d["bones"]]
    seg = mh_athlete.bone_rest_segments(joints)
    arm_data = bpy.data.armatures.new(f"{tag}_rig")
    arm = bpy.data.objects.new(f"{tag}_rig", arm_data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for b in bones:
        h, t = seg[b]
        eb = arm_data.edit_bones.new(b)
        eb.head, eb.tail = tuple(h), tuple(t)
    bpy.ops.object.mode_set(mode="OBJECT")
    rest = {b.name: b.matrix_local.copy() for b in arm.data.bones}

    pos, mat_ids, jidx, jw = [], [], [], []
    for part in ("body", "boots", "head_details", "hair_short"):
        if f"{part}__pos" not in d.files:
            continue
        pos.append(d[f"{part}__pos"])
        mat_ids.append(d[f"{part}__mat"])
        jidx.append(d[f"{part}__j_idx"])
        jw.append(d[f"{part}__j_w"])
    pos = np.concatenate(pos)
    mat_ids = np.concatenate(mat_ids)
    jidx = np.concatenate(jidx)
    jw = np.concatenate(jw)
    n_tri = len(pos) // 3
    me = bpy.data.meshes.new(f"{tag}_mesh")
    me.from_pydata([tuple(p) for p in pos], [], [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(n_tri)])
    slots = sorted(set(int(m) for m in mat_ids))
    for sid in slots:
        key = MAT_COLOURS.get(sid, "skin")
        rgb = look.get(key, look["skin"]) if key in look else (0.9, 0.9, 0.9)
        me.materials.append(material(f"{tag}_{key}_{sid}", rgb))
    me.polygons.foreach_set("material_index", [slots.index(int(mat_ids[3 * i])) for i in range(n_tri)])
    me.polygons.foreach_set("use_smooth", [True] * n_tri)
    me.update()
    ob = bpy.data.objects.new(f"{tag}_body", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = arm
    groups = {b: ob.vertex_groups.new(name=b) for b in bones}
    for vi in range(len(pos)):
        for k in range(4):
            w = float(jw[vi, k])
            if w > 1e-3:
                groups[bones[int(jidx[vi, k])]].add([vi], w, "ADD")
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return arm, rest


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not argv:
        print(__doc__)
        return
    data = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = int(data.get("fps", 60))
    rigs = []
    for i, look in enumerate(data["looks"]):
        tag = ("ATK_" if i == 0 else "VIC_") + look["name"].replace(" ", "_")
        rigs.append(build_wrestler(tag, data["frames"][0][i]["build"], look))
    for fi, row in enumerate(data["frames"], start=1):
        for (arm, rest), st in zip(rigs, row):
            arm.location = (st["x"], st["y"], st["z"] + 44.0)
            arm.rotation_euler = (0.0, 0.0, st["facing"] - math.pi / 2.0)
            arm.scale = (st["scale"],) * 3
            arm.keyframe_insert("location", frame=fi)
            arm.keyframe_insert("rotation_euler", frame=fi)
            mats = st["mats"]
            for bi, pb in enumerate(arm.pose.bones):
                M = Matrix([mats[bi][0:4], mats[bi][4:8], mats[bi][8:12], mats[bi][12:16]])
                pb.matrix = M @ rest[pb.name]
                pb.keyframe_insert("location", frame=fi)
                pb.keyframe_insert("rotation_quaternion", frame=fi)
                pb.keyframe_insert("scale", frame=fi)
            bpy.context.view_layer.update()
    scene.frame_start, scene.frame_end = 1, len(data["frames"])
    save = argv[argv.index("--save") + 1] if "--save" in argv else None
    if save is None and bpy.app.background:
        save = str(Path(argv[0]).with_suffix(".blend"))
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(save).resolve()))
        print(f"[import-move] saved {save} ({len(data['frames'])} frames)")


if __name__ == "__main__":
    main()
