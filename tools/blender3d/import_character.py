"""Blender: turn an image-to-3D model (GLB / OBJ / FBX) into a game-ready rigged character.

    blender -b --python tools/blender3d/import_character.py -- path/to/hogan.glb hogan [--height 79]

1. Import and join the meshes (textures kept), stand the model up: feet on z = 0, facing +y,
   centred, scaled to the legend's real height (inches).
2. Fit the game skeleton: the legend's MakeHuman joints (125) are mapped onto the model's
   proportions: torso / legs / head by height, widths and depth measured from cross-sections;
   each arm chain rotated and scaled to the model's shoulder -> fingertip line (any A / T pose).
3. Skin weights are copied from our own MakeHuman body after fitting it with the same mapping
   (robust on messy scanned / generated meshes, unlike heat weighting).
4. Save build/characters/<legend>.blend (armature "rig", mesh "character") and
   build/characters/<legend>_joints.json (fitted joints for the game's pose solver).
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
OUT = ROOT / "build" / "characters"
LEGEND_HEIGHT_IN = {"hogan": 79.0, "warrior": 74.0, "austin": 74.0, "rock": 77.0, "flair": 73.0, "hbk": 73.0,
                    "bret": 72.0, "macho": 74.0, "cena": 73.0, "andre": 88.0, "perfect": 75.0, "owen": 70.0, "dibiase": 75.0}
ARM_KEYS = ("shoulder", "elbow", "hand", "finger")


def is_arm(name: str) -> bool:
    return name[:2] in ("l-", "r-") and any(k in name for k in ARM_KEYS)


def import_model(path: Path):
    ext = path.suffix.lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=str(path))
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(path))
    else:
        raise SystemExit(f"unsupported model type {ext}")
    for o in bpy.context.scene.objects:
        if o.type == "ARMATURE":
            # rigged / animated imports (e.g. Mixamo): use the neutral bind pose, not an animation frame
            o.animation_data_clear()
            o.data.pose_position = "REST"
    bpy.context.view_layer.update()
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    big = max(len(o.data.vertices) for o in meshes)
    meshes = [o for o in meshes if len(o.data.vertices) >= 0.05 * big]      # drop helpers (spheres, markers)
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        # generated models may arrive rigged: keep the shape as posed, drop their rig and weights
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
        for m in list(o.modifiers):
            if m.type == "ARMATURE":
                bpy.ops.object.modifier_apply(modifier=m.name)
        o.vertex_groups.clear()
    for o in bpy.context.scene.objects:
        o.select_set(o in meshes)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    n = len(ob.data.vertices)
    if n > 80000:
        # generated meshes can be very dense: reduce to ~60k verts (UVs / textures are kept)
        dec = ob.modifiers.new("decimate", "DECIMATE")
        dec.ratio = 60000.0 / n
        bpy.ops.object.modifier_apply(modifier="decimate")
        print(f"[import] decimated {n} -> {len(ob.data.vertices)} verts")
    for o in list(bpy.context.scene.objects):          # drop empties / armatures from the import
        if o is not ob:
            bpy.data.objects.remove(o, do_unlink=True)
    ob.name = "character"
    return ob


def verts_of(ob) -> np.ndarray:
    n = len(ob.data.vertices)
    co = np.zeros(n * 3)
    ob.data.vertices.foreach_get("co", co)
    return co.reshape(n, 3)


def set_verts(ob, V):
    ob.data.vertices.foreach_set("co", V.astype(np.float64).ravel())
    ob.data.update()


def stand_up(ob, height_in: float):
    V = verts_of(ob)
    z0, z1 = V[:, 2].min(), V[:, 2].max()
    V = (V - np.array((0.0, 0.0, z0))) * (height_in / (z1 - z0))
    H = height_in
    # facing: toes stick out in front of the shins
    feet = V[V[:, 2] < 0.04 * H]
    shins = V[(V[:, 2] > 0.10 * H) & (V[:, 2] < 0.16 * H)]
    d = feet[:, :2].mean(axis=0) - shins[:, :2].mean(axis=0)
    yaw = math.atan2(d[1], d[0])                       # direction the feet point
    rot = math.pi / 2 - yaw                            # turn so they point +y
    print(f"[fit] feet dir {d}, yaw {math.degrees(yaw):.1f}, rotate {math.degrees(rot):.1f}")
    c, s = math.cos(rot), math.sin(rot)
    V = V @ np.array(((c, s, 0.0), (-s, c, 0.0), (0.0, 0.0, 1.0)))
    hips = V[(V[:, 2] > 0.48 * H) & (V[:, 2] < 0.54 * H)]
    V[:, 0] -= np.median(hips[:, 0])
    V[:, 1] -= np.median(hips[:, 1])
    set_verts(ob, V)
    return V


def central_extent(P, axis=0, gap=1.2):
    """Extent of the 1D cluster containing 0 (the torso, excluding separated arms)."""
    v = np.sort(P[:, axis])
    if len(v) == 0:
        return 0.0, 0.0
    i0 = int(np.searchsorted(v, 0.0))
    i0 = min(max(i0, 0), len(v) - 1)
    lo = hi = i0
    while lo > 0 and v[lo] - v[lo - 1] < gap:
        lo -= 1
    while hi < len(v) - 1 and v[hi + 1] - v[hi] < gap:
        hi += 1
    return float(v[lo]), float(v[hi])


def slice_dims(V, H, frac, band=0.02):
    S = V[(V[:, 2] > (frac - band) * H) & (V[:, 2] < (frac + band) * H)]
    x0, x1 = central_extent(S, 0)
    T = S[(S[:, 0] >= x0) & (S[:, 0] <= x1)]
    if len(T) == 0:
        return 1.0, 1.0
    return (x1 - x0), float(np.ptp(T[:, 1]))


def fit(V, H, mh):
    """Mapping from the MakeHuman rest figure to the model: returns (map_fn, fitted joints)."""
    J = {n: np.asarray(p, float) for n, p in mh["joints"].items()}
    Vm = mh["body"]
    Hm = float(Vm[:, 2].max())
    sz = H / Hm
    fr = (0.50, 0.60, 0.68)                            # hips, belly, chest (fractions of height)
    ratios = []
    for f in fr:
        wm, dm = slice_dims(Vm, Hm, f)
        w, d = slice_dims(V, H, f)
        ratios.append((w / max(wm, 1e-3), d / max(dm, 1e-3)))
        print(f"[fit] slice {f}: mh {wm:.1f}x{dm:.1f} model {w:.1f}x{d:.1f}")
    # a slice can catch arms hanging against the torso: keep widths near the hips / belly ratio
    base_w = float(np.median([r[0] for r in ratios[:2]]))
    ratios = [(min(max(w, base_w * 0.85), base_w * 1.2), dd) for w, dd in ratios]
    print(f"[fit] width ratios (clamped) {[round(r[0], 2) for r in ratios]}")
    zs = np.array(fr) * Hm

    def torso_map(p):
        p = np.asarray(p, float)
        z = p[..., 2]
        sx = np.interp(z, zs, [r[0] for r in ratios])
        sy = np.interp(z, zs, [r[1] for r in ratios])
        return np.stack([p[..., 0] * sx, p[..., 1] * sy, z * sz], axis=-1)

    arm_tf = {}
    for side, sgn in (("l", -1.0), ("r", 1.0)):
        sh_m = J[f"{side}-shoulder"]
        tip_m = J[f"{side}-finger-3-4"]
        sh_new = torso_map(sh_m)
        # model fingertip: lateral point farthest from the shoulder, below shoulder height
        cand = V[(V[:, 0] * sgn > abs(sh_new[0]) * 0.9) & (V[:, 2] < sh_new[2]) & (V[:, 2] > 0.33 * H)]
        if len(cand) == 0:
            arm_tf[side] = (sh_m, sh_new, np.eye(3), sz)
            continue
        tip = cand[np.argmax(np.linalg.norm(cand - sh_new, axis=1))]
        print(f"[fit] {side}: shoulder {np.round(sh_new,1)} tip {np.round(tip,1)} mh tip {np.round(torso_map(J[f'{side}-finger-3-4']),1)}")
        a = (tip_m - sh_m)
        b = (tip - sh_new)
        k = np.linalg.norm(b) / max(np.linalg.norm(a), 1e-6)
        a_n, b_n = a / np.linalg.norm(a), b / np.linalg.norm(b)
        v = np.cross(a_n, b_n)
        c = float(a_n @ b_n)
        vx = np.array(((0, -v[2], v[1]), (v[2], 0, -v[0]), (-v[1], v[0], 0)))
        R = np.eye(3) + vx + vx @ vx * (1.0 / (1.0 + c)) if c > -0.999 else -np.eye(3)
        arm_tf[side] = (sh_m, sh_new, R, k)

    def arm_map(p, side):
        sh_m, sh_new, R, k = arm_tf[side]
        return sh_new + (np.asarray(p, float) - sh_m) @ R.T * k

    fitted = {}
    for n, p in J.items():
        fitted[n] = arm_map(p, n[0]) if is_arm(n) else torso_map(p)
    return torso_map, arm_map, fitted


def arm_only(ob, V, H, fitted):
    """Anything outside the torso's width above the hips belongs to the arm alone (armbands,
    tassels and hands hanging close to the body otherwise pick up torso weights and stretch)."""
    zs = np.linspace(0.47 * H, 0.82 * H, 15)
    half = []
    for z in zs:
        S = V[(V[:, 2] > z - 0.012 * H) & (V[:, 2] < z + 0.012 * H)]
        x0, x1 = central_extent(S, 0)
        half.append(max(abs(x0), abs(x1)))
    # torso half-width per height; the cross-section can include arms touching the body, so cap it
    hip_half = half[0]
    half = np.minimum(np.array(half), hip_half * 1.25)
    segs = {}
    for side in ("l", "r"):
        sh, el, ha = (np.asarray(fitted[f"{side}-{k}"], float) for k in ("shoulder", "elbow", "hand"))
        tip = np.asarray(fitted[f"{side}-finger-3-4"], float)
        segs[side] = (("upperarm_" + side, sh, el), ("lowerarm_" + side, el, ha), ("hand_" + side, ha, tip))
    names = {g.name: g for g in ob.vertex_groups}
    moved = 0
    for vi, v in enumerate(V):
        z = v[2]
        if z < 0.40 * H or z > 0.85 * H:
            continue
        if abs(v[0]) <= np.interp(z, zs, half) + 0.6:
            continue
        side = "l" if v[0] < 0 else "r"
        best, bd = None, 1e9
        for bname, a, b in segs[side]:
            ab = b - a
            t = np.clip((v - a) @ ab / max(ab @ ab, 1e-9), 0.0, 1.0)
            d = np.linalg.norm(v - (a + ab * t))
            if d < bd:
                best, bd = bname, d
        if best is None or bd > 9.0:
            continue
        for g in ob.vertex_groups:
            g.remove([vi])
        names[best].add([vi], 1.0, "REPLACE")
        moved += 1
    print(f"[import] {moved} vertices beside the torso assigned to the arms")
    # Generated meshes often fuse hanging parts (tassels, hair, hands) to the torso side; faces that
    # join an arm-only vertex to a torso-dominant vertex would stretch into webs: cut them.
    torso = {"pelvis", "spine_01", "spine_02", "spine_03"}
    gi = {g.index: g.name for g in ob.vertex_groups}
    dom = []
    for v in ob.data.vertices:
        best = max(v.groups, key=lambda g: g.weight, default=None)
        dom.append(gi.get(best.group, "") if best is not None else "")
    armset = {i for i, n in enumerate(dom) if n.split("_")[0] in ("upperarm", "lowerarm", "hand")}
    bad = [p.index for p in ob.data.polygons
           if any(i in armset for i in p.vertices) and any(dom[i] in torso for i in p.vertices)]
    if bad:
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in bad], context="FACES")
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.update()
    print(f"[import] cut {len(bad)} faces joining arms to the torso")


def mh_reference(build: str):
    d = np.load(MODELS / f"wrestler_{build}.npz")
    names = [str(x) for x in d["joint_names"]]
    joints = {n: d["joint_pos"][i] for i, n in enumerate(names)}
    pos = d["body__pos"].astype(np.float64)
    key = np.round(pos * 2000.0).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return {"joints": joints, "body": pos[first], "faces": inv.reshape(-1, 3),
            "j_idx": d["body__j_idx"][first], "j_w": d["body__j_w"][first], "bones": [str(b) for b in d["bones"]]}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if len(argv) < 2:
        print(__doc__)
        return
    src, legend = Path(argv[0]), argv[1]
    H = float(argv[argv.index("--height") + 1]) if "--height" in argv else LEGEND_HEIGHT_IN.get(legend, 75.0)
    build = argv[argv.index("--build") + 1] if "--build" in argv else f"legend_{legend}"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = import_model(src)
    V = stand_up(ob, H)
    mh = mh_reference(build)
    torso_map, arm_map, fitted = fit(V, H, mh)

    # skeleton
    seg = mh_athlete.bone_rest_segments(fitted)
    bones = mh["bones"]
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

    # fitted MakeHuman helper body carrying the game skin weights
    W = np.zeros((len(mh["body"]), len(bones)))
    for k in range(4):
        np.add.at(W, (np.arange(len(W)), mh["j_idx"][:, k].astype(int)), mh["j_w"][:, k])
    arm_bone_ids = [i for i, b in enumerate(bones) if b.split("_")[0] in ("upperarm", "lowerarm", "hand", "thumb",
                                                                           "index", "middle", "ring", "pinky")]
    left = np.array([bones[i].endswith("_l") for i in arm_bone_ids])
    wl = W[:, [i for i, l in zip(arm_bone_ids, left) if l]].sum(axis=1)
    wr = W[:, [i for i, l in zip(arm_bone_ids, left) if not l]].sum(axis=1)
    Pt = torso_map(mh["body"])
    Pl = arm_map(mh["body"], "l")
    Pr = arm_map(mh["body"], "r")
    wt = np.clip(1.0 - wl - wr, 0.0, 1.0)
    P = (Pt * wt[:, None] + Pl * wl[:, None] + Pr * wr[:, None]) / np.maximum(wt + wl + wr, 1e-6)[:, None]
    hme = bpy.data.meshes.new("mh_fit")
    hme.from_pydata([tuple(p) for p in P], [], [tuple(int(i) for i in f) for f in mh["faces"]])
    hme.update()
    helper = bpy.data.objects.new("mh_fit", hme)
    bpy.context.scene.collection.objects.link(helper)
    groups = {b: helper.vertex_groups.new(name=b) for b in bones}
    for vi in range(len(P)):
        for k in range(4):
            w = float(mh["j_w"][vi, k])
            if w > 1e-3:
                groups[bones[int(mh["j_idx"][vi, k])]].add([vi], w, "ADD")
    for b in bones:
        ob.vertex_groups.new(name=b)
    dt = ob.modifiers.new("weights", "DATA_TRANSFER")
    dt.object = helper
    dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "POLYINTERP_NEAREST"
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.datalayout_transfer(modifier="weights")
    bpy.ops.object.modifier_apply(modifier="weights")
    bpy.data.objects.remove(helper, do_unlink=True)
    if "--split-arms" in sys.argv:          # experimental: unpicks fused tassels, can open holes
        arm_only(ob, V, H, fitted)
    ob.parent = arm
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{legend}_joints.json").write_text(json.dumps({k: [float(c) for c in v] for k, v in fitted.items()}),
                                               encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / f"{legend}.blend"))
    ratios = " ".join(f"{k}" for k in ("ok",))
    print(f"[import-character] {legend}: {len(V)} verts, height {H:.1f} in -> {OUT / (legend + '.blend')} {ratios}")


if __name__ == "__main__":
    main()
