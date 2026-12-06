"""Blender: render a rigged character (e.g. a Mixamo-rigged image-to-3D GLB) as game sprites,
driving the model's OWN skeleton and skin weights with the game's poses.

    blender -b --python tools/blender3d/render_sprites_rig.py -- refs/models/hogan.glb build/sprites/hogan_poses.json
            [--clips stance,punch] [--size 320]

Retarget: game figure joints (render3d.poses, from tools/export_pose_set.py) are matched bone by bone:
torso bones (hips, spine, chest, neck, head) match a full frame (up + left/right axis), limb bones
take the minimal rotation from their rest direction onto the game segment, so the model's own
proportions, weights and textures are kept. 8 directions (45 degree turntable), broadcast camera,
transparent PNGs in build/sprites/<legend>_rig/<clip>_<f>_d<k>.png.
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_sprites import ELEVATION, setup_scene  # noqa: E402

LEGEND_HEIGHT_IN = {"hogan": 79.0, "warrior": 74.0, "austin": 74.0, "rock": 77.0, "flair": 73.0, "hbk": 73.0,
                    "bret": 72.0, "macho": 74.0, "cena": 73.0, "andre": 88.0, "perfect": 75.0, "owen": 70.0,
                    "dibiase": 75.0, "undertaker": 82.0, "bossman": 78.0, "jannetty": 71.0, "vader": 77.0,
                    "bundy": 77.0, "honky": 73.0, "bambam": 76.0, "duggan": 75.0, "tito": 74.0,
                    "brutus": 75.0, "hawk": 75.0, "animal": 74.0, "ax": 75.0, "smash": 74.0,
                    "rude": 75.0, "mountie": 74.0, "razor": 78.0, "danroman": 74.0, "anvil": 74.0, "irs": 74.0}

# Mixamo bone -> how to aim it
TORSO = {  # bone: (up from, up to, right from, right to)  (game joints)
    "Hips": ("pelvis", "belly", "hipL", "hipR"),
    "Spine": ("pelvis", "chest", "hipL", "hipR"),
    "Spine1": ("belly", "chest", "shL", "shR"),
    "Spine2": ("chest", "neck", "shL", "shR"),
    "Neck": ("neck", "head", "shL", "shR"),
    "Head": ("neck", "head", "shL", "shR"),
}
LIMB = {  # bone: (from joint, to joint)
    "LeftArm": ("shL", "elL"), "LeftForeArm": ("elL", "haL"), "LeftHand": ("elL", "haL"),
    "RightArm": ("shR", "elR"), "RightForeArm": ("elR", "haR"), "RightHand": ("elR", "haR"),
    "LeftUpLeg": ("hipL", "knL"), "LeftLeg": ("knL", "anL"), "LeftFoot": ("anL", "toL"), "LeftToeBase": ("anL", "toL"),
    "RightUpLeg": ("hipR", "knR"), "RightLeg": ("knR", "anR"), "RightFoot": ("anR", "toR"), "RightToeBase": ("anR", "toR"),
}
SHOULDERS = {"LeftShoulder": "shL", "RightShoulder": "shR"}       # aimed from the chest midpoint


def short(name: str) -> str:
    return name.split(":")[-1]


def frame(up: Vector, right: Vector) -> Matrix:
    y = up.normalized()
    x = (right - y * right.dot(y))
    x = x.normalized() if x.length > 1e-6 else Vector((1, 0, 0))
    z = x.cross(y)
    return Matrix((x, y, z)).transposed()


def load_character(path: Path, height_in: float):
    bpy.ops.import_scene.gltf(filepath=str(path))
    arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    arm.animation_data_clear()
    arm.data.pose_position = "REST"
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    big = max(len(o.data.vertices) for o in meshes)
    for o in meshes:
        if len(o.data.vertices) < 0.05 * big:
            bpy.data.objects.remove(o, do_unlink=True)
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in list(bpy.context.scene.objects):
        if o.type not in ("ARMATURE", "MESH"):
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.view_layer.update()
    # scale so the character is `height_in` inches tall, feet on z = 0, centred
    pts = [o.matrix_world @ v.co for o in meshes for v in o.data.vertices]
    zmin, zmax = min(p.z for p in pts), max(p.z for p in pts)
    k = height_in / (zmax - zmin)
    turn = bpy.data.objects.new("turntable", None)
    bpy.context.scene.collection.objects.link(turn)
    arm.parent = turn
    turn.scale = (k, k, k)
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ v.co for o in meshes for v in o.data.vertices]
    cx = sum(p.x for p in pts) / len(pts)
    cy = sum(p.y for p in pts) / len(pts)
    turn.location = (-cx, -cy, -min(p.z for p in pts))
    bpy.context.view_layer.update()
    arm.data.pose_position = "POSE"
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return turn, arm, meshes


def pose_to(arm, joints: dict, fig_pelvis_z: float):
    """Pose the armature (in its own space) to the game figure joints (figure faces +y, inches)."""
    bones = {short(b.name): b for b in arm.data.bones}
    pbs = {short(b.name): b for b in arm.pose.bones}
    inv = arm.matrix_world.inverted()
    inv3 = inv.to_3x3()
    J = {k: Vector(v) for k, v in joints.items()}

    def d(a, b):
        return (inv3 @ (J[b] - J[a])).normalized()
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    # hips location: the game's pelvis scaled to this model's hip height
    hips = bones["Hips"]
    rest_hip_world = arm.matrix_world @ hips.head_local
    s = rest_hip_world.z / max(1e-6, fig_pelvis_z)
    want = Vector((J["pelvis"].x * s, J["pelvis"].y * s, J["pelvis"].z * s))
    head_local = inv @ want
    order = []

    def walk(b):
        order.append(b)
        for c in b.children:
            walk(c)
    walk(hips)
    base_rot = {}
    for b in order:
        n = short(b.name)
        pb = pbs[n]
        R0 = b.matrix_local.to_3x3()
        if n in TORSO:
            uf, ut, rf, rt = TORSO[n]
            # rest frame from the model's own bones
            if n == "Hips":
                up0 = bones["Spine"].head_local - hips.head_local
                right0 = bones["RightUpLeg"].head_local - bones["LeftUpLeg"].head_local
            else:
                up0 = R0.col[1]
                right0 = bones["RightArm"].head_local - bones["LeftArm"].head_local
            Rot = frame(d(uf, ut), inv3 @ (J[rt] - J[rf])) @ frame(up0, right0).transposed()
            Rd = Rot @ R0
            base_rot[n] = Rot
        elif n in LIMB or n in SHOULDERS:
            # carry the body's turn into the limb first (keeps knees / elbows facing the right way),
            # then the shortest rotation onto the game segment
            Rb = base_rot.get("Hips" if "Leg" in n or "Foot" in n or "Toe" in n else "Spine2", Matrix.Identity(3))
            if n in LIMB:
                a, t = LIMB[n]
                dirv = d(a, t)
            else:
                mid = (J["shL"] + J["shR"]) * 0.5
                dirv = (inv3 @ (J[SHOULDERS[n]] - mid)).normalized()
            R1 = Rb @ R0
            Rd = R1.col[1].rotation_difference(dirv).to_matrix() @ R1
        else:
            continue
        head = head_local if n == "Hips" else pb.matrix.translation.copy()
        pb.matrix = Matrix.Translation(head) @ Rd.to_4x4()
        bpy.context.view_layer.update()


def ground(turn, meshes):
    dg = bpy.context.evaluated_depsgraph_get()
    zmin = 1e9
    for o in meshes:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        mw = ev.matrix_world
        for i, v in enumerate(me.vertices):
            if i % 7 == 0:
                zmin = min(zmin, (mw @ v.co).z)
        ev.to_mesh_clear()
    turn.location.z -= zmin
    bpy.context.view_layer.update()


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if len(argv) < 2:
        print(__doc__)
        return
    model, poses = Path(argv[0]), json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    only = argv[argv.index("--clips") + 1].split(",") if "--clips" in argv else None
    size = int(argv[argv.index("--size") + 1]) if "--size" in argv else 400
    ortho, target_z = 128.0, 52.0             # roomy enough for lifted opponents
    legend = poses["legend"]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    turn, arm, meshes = load_character(model, LEGEND_HEIGHT_IN.get(legend, 75.0))
    scene = setup_scene(size, ortho, target_z)
    out_dir = ROOT / "build" / "sprites" / f"{legend}_rig"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "meta.json").write_text(json.dumps({"size": size, "ortho_in": ortho, "target_z": target_z,
                                                   "elevation": ELEVATION, "cam_az": -90.0}), encoding="utf-8")
    noground = set(poses.get("noground", []))
    n = 0
    base_z = turn.location.z
    for clip, frames in poses["joints"].items():
        if only and clip not in only:
            continue
        for fi, joints in enumerate(frames):
            turn.rotation_euler = (0.0, 0.0, 0.0)
            turn.location.z = base_z
            bpy.context.view_layer.update()
            pose_to(arm, joints, poses["fig_pelvis_z"])
            if clip not in noground:
                ground(turn, meshes)
            for k in range(8):
                turn.rotation_euler = (0.0, 0.0, -math.pi / 2 + k * math.pi / 4)
                bpy.context.view_layer.update()
                scene.render.filepath = str(out_dir / f"{clip}_{fi}_d{k}.png")
                bpy.ops.render.render(write_still=True)
                n += 1
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / f"{legend}_rig.blend"))
    print(f"[render-sprites-rig] {legend}: {n} frames -> {out_dir}")


if __name__ == "__main__":
    main()
