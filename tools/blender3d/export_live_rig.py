"""Blender: export a rigged character (Mixamo-rigged image-to-3D GLB) for LIVE drawing in the game
renderer (render3d.live_rig), with the same scale / placement / skeleton the sprite renderer uses
(tools/blender3d/render_sprites_rig.py), so a live frame and a sprite frame of one pose match.

    blender -b --python tools/blender3d/export_live_rig.py -- refs/models/hogan.glb hogan

Writes build/live/<legend>.npz (triangle-corner arrays: position, normal, uv, 4 bone indices and
weights, mesh id; bones: names, parents, rest matrices in armature space; the armature's world
matrix) and build/live/<legend>_tex<i>.png (base colour per mesh).
"""
import sys
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_sprites_rig import LEGEND_HEIGHT_IN, load_character, short  # noqa: E402

OUT = ROOT / "build" / "live"


CANON_TORSO = ("Spine", "Spine1", "Spine2", "Neck")


def canonical_names(bones) -> list[str]:
    """Bone names in the Mixamo convention the game expects, matched by POSITION in the skeleton,
    not by name: rigs differ (one Meshy export names its spine Spine02 / Spine01 / Spine bottom to
    top and the neck "neck"). The chain Hips -> ... -> Head gives Spine, Spine1, Spine2, Neck; the
    head's child is HeadTop_End. Limb names (LeftArm, RightUpLeg ...) are already standard."""
    lower = {short(b.name).lower(): b for b in bones}
    head = lower.get("head")
    if head is None:
        return [short(b.name) for b in bones]
    chain = []
    b = head.parent
    while b is not None and short(b.name).lower() != "hips":
        chain.append(b)
        b = b.parent
    chain.reverse()                                   # hips-side first
    out = {}
    if len(chain) == 4:
        for bb, nm in zip(chain, CANON_TORSO):
            out[bb.name] = nm
    out[head.name] = "Head"
    tips = [c for c in head.children if "front" not in short(c.name).lower()]
    if tips:
        out[tips[0].name] = "HeadTop_End"
    return [out.get(b.name, short(b.name)) for b in bones]


def base_color_image(obj):
    for slot in obj.material_slots:
        m = slot.material
        if m is None or not m.use_nodes:
            continue
        for node in m.node_tree.nodes:
            if node.type == "BSDF_PRINCIPLED":
                link = node.inputs["Base Color"].links
                if link and link[0].from_node.type == "TEX_IMAGE":
                    return link[0].from_node.image
        for node in m.node_tree.nodes:
            if node.type == "TEX_IMAGE" and node.image is not None:
                return node.image
    return None


def bake_ao(meshes) -> dict:
    """Per-vertex ambient occlusion at the rest pose (Cycles bake to a colour attribute)."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 96
    scene.cycles.device = "CPU"
    if scene.world is None:
        scene.world = bpy.data.worlds.new("ao_world")
    scene.world.light_settings.distance = 10.0       # inches of occluder reach (scene is in inches)
    out = {}
    for o in meshes:
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        attr = o.data.color_attributes.new("ao", "FLOAT_COLOR", "POINT")
        o.data.color_attributes.active_color = attr
        try:
            bpy.ops.object.bake(type="AO", target="VERTEX_COLORS")
            col = np.zeros(len(o.data.vertices) * 4, np.float32)
            attr.data.foreach_get("color", col)
            out[o.name] = col.reshape(-1, 4)[:, 0].copy()
        except Exception as e:                        # no bake: fully lit
            print(f"[export-live] AO bake failed on {o.name}: {e}")
            out[o.name] = np.ones(len(o.data.vertices), np.float32)
    return out


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    model, legend = Path(argv[0]), argv[1]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    turn, arm, meshes = load_character(model, LEGEND_HEIGHT_IN.get(legend, 75.0))
    bpy.context.view_layer.update()
    OUT.mkdir(parents=True, exist_ok=True)

    bones = list(arm.data.bones)
    names = canonical_names(bones)
    index = {b.name: i for i, b in enumerate(bones)}
    parents = np.array([index[b.parent.name] if b.parent else -1 for b in bones], np.int32)
    rest = np.array([np.array(b.matrix_local) for b in bones], np.float64)
    A = np.array(arm.matrix_world, np.float64)

    ao = bake_ao(meshes)
    P, N, UV, BI, BW, MID, AO = [], [], [], [], [], [], []
    for mi, o in enumerate(meshes):
        me = o.data
        me.calc_loop_triangles()
        nt = len(me.loop_triangles)
        loops = np.zeros(nt * 3, np.int32)
        me.loop_triangles.foreach_get("loops", loops)
        lv = np.zeros(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", lv)
        co = np.zeros(len(me.vertices) * 3, np.float64)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        mw = np.array(o.matrix_world, np.float64)
        co_w = co @ mw[:3, :3].T + mw[:3, 3]
        cn = np.zeros(len(me.loops) * 3, np.float64)
        me.corner_normals.foreach_get("vector", cn)
        cn = cn.reshape(-1, 3) @ np.linalg.inv(mw[:3, :3])     # normal matrix (inverse transpose)
        cn /= np.maximum(1e-9, np.linalg.norm(cn, axis=1, keepdims=True))
        uv = np.zeros(len(me.loops) * 2, np.float64)
        if me.uv_layers.active is not None:
            me.uv_layers.active.data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2)
        # per vertex: the 4 strongest bone weights
        gname = {g.index: g.name for g in o.vertex_groups}
        vi = np.zeros((len(me.vertices), 4), np.int32)
        vw = np.zeros((len(me.vertices), 4), np.float32)
        for v in me.vertices:
            gs = sorted(((g.weight, index[gname[g.group]]) for g in v.groups
                         if gname.get(g.group) in index and g.weight > 1e-4), reverse=True)[:4]
            s = sum(w for w, _ in gs) or 1.0
            for k, (w, b) in enumerate(gs):
                vi[v.index, k], vw[v.index, k] = b, w / s
        vtx = lv[loops]
        P.append(co_w[vtx]); N.append(cn[loops]); UV.append(uv[loops])
        BI.append(vi[vtx]); BW.append(vw[vtx]); MID.append(np.full(len(loops), mi, np.int32))
        AO.append(ao[o.name][vtx])
        img = base_color_image(o)
        if img is not None:
            path = OUT / f"{legend}_tex{mi}.png"
            img.filepath_raw = str(path)
            img.file_format = "PNG"
            img.save()
        print(f"[export-live] mesh {mi}: {nt} triangles, texture {img.name if img else None}")

    np.savez_compressed(OUT / f"{legend}.npz", pos=np.concatenate(P).astype(np.float32),
                        nrm=np.concatenate(N).astype(np.float32), uv=np.concatenate(UV).astype(np.float32),
                        bi=np.concatenate(BI), bw=np.concatenate(BW), mid=np.concatenate(MID),
                        ao=np.concatenate(AO).astype(np.float32),
                        names=np.array(names), parents=parents, rest=rest, arm_world=A)
    print(f"[export-live] {legend}: {len(bones)} bones -> {OUT / (legend + '.npz')}")


if __name__ == "__main__":
    main()
