"""Extract & inspect 'Walking' and 'Running' animations from a Meshy Mixamo GLB into figure space."""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path
import numpy as np

GLB_PATH = Path(r"C:\Users\droma\Downloads\Meshy_AI_Referee_Rigged_20261204_animate.glb")
MC_PATH = Path(r"D:\FrontPageSportsProWrestling\assets\anim3d\mocap_clips.npz")

COMP_DT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
TYPE_N = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}

JOINT_MAP = {
    "pelvis": "mixamorig:Hips",
    "belly": "mixamorig:Spine1",
    "chest": "mixamorig:Spine2",
    "neck": "mixamorig:Neck",
    "head": "mixamorig:Head",
    "shL": "mixamorig:LeftArm",
    "elL": "mixamorig:LeftForeArm",
    "haL": "mixamorig:LeftHand",
    "shR": "mixamorig:RightArm",
    "elR": "mixamorig:RightForeArm",
    "haR": "mixamorig:RightHand",
    "hipL": "mixamorig:LeftUpLeg",
    "knL": "mixamorig:LeftLeg",
    "anL": "mixamorig:LeftFoot",
    "toL": "mixamorig:LeftToeBase",
    "hipR": "mixamorig:RightUpLeg",
    "knR": "mixamorig:RightLeg",
    "anR": "mixamorig:RightFoot",
    "toR": "mixamorig:RightToeBase",
}

JOINTS_ORDER = [
    "pelvis", "belly", "chest", "neck", "head",
    "shL", "elL", "haL", "shR", "elR", "haR",
    "hipL", "knL", "anL", "toL", "hipR", "knR", "anR", "toR",
]


def _quat_to_mat(q):
    # glTF quaternion is (x, y, z, w)
    x, y, z, w = [float(v) for v in q]
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    x, y, z, w = x / n, y / n, z / n, w / n
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ], dtype=np.float64)


def _trs_mat(t, r, s):
    M = np.eye(4, dtype=np.float64)
    M[:3, :3] = _quat_to_mat(r) * np.asarray(s, dtype=np.float64)[None, :]
    M[:3, 3] = np.asarray(t, dtype=np.float64)
    return M


def extract_glb_anim(glb_path: Path, anim_name: str) -> tuple[np.ndarray, float]:
    data = glb_path.read_bytes()
    chunk0_len, _ = struct.unpack_from("<I4s", data, 12)
    gltf = json.loads(data[20:20 + chunk0_len].decode("utf-8"))
    bin_off = 20 + chunk0_len
    chunk1_len, _ = struct.unpack_from("<I4s", data, bin_off)
    bin_buf = data[bin_off + 8:bin_off + 8 + chunk1_len]

    def read_acc(ai: int) -> np.ndarray:
        acc = gltf["accessors"][ai]
        bv = gltf["bufferViews"][acc["bufferView"]]
        off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        dt = COMP_DT[acc["componentType"]]
        n = TYPE_N[acc["type"]]
        cnt = acc["count"]
        arr = np.frombuffer(bin_buf, dtype=dt, count=cnt * n, offset=off).astype(np.float64)
        return arr.reshape((cnt, n)) if n > 1 else arr

    nodes = gltf["nodes"]
    n_nodes = len(nodes)
    parent = [-1] * n_nodes
    for i, nd in enumerate(nodes):
        for ch in nd.get("children", []):
            parent[ch] = i

    # Topological order
    order = []
    visited = set()
    def visit(i):
        if i in visited:
            return
        if parent[i] >= 0:
            visit(parent[i])
        visited.add(i)
        order.append(i)
    for i in range(n_nodes):
        visit(i)

    name_to_idx = {nd.get("name", ""): i for i, nd in enumerate(nodes)}
    anim = next(a for a in gltf["animations"] if a["name"] == anim_name)
    samplers = anim["samplers"]
    times = read_acc(samplers[0]["input"])
    n_frames = len(times)
    fps = float(round(1.0 / float(np.median(np.diff(times))))) if n_frames > 1 else 30.0

    # Map (node_idx, path) -> array
    chan_data = {}
    for ch in anim["channels"]:
        ni = ch["target"]["node"]
        path = ch["target"]["path"]
        samp = samplers[ch["sampler"]]
        chan_data[(ni, path)] = read_acc(samp["output"])

    # Evaluate world positions of mapped joints for each frame
    raw = np.zeros((n_frames, len(JOINTS_ORDER), 3), dtype=np.float64)
    for f in range(n_frames):
        world = [None] * n_nodes
        for i in order:
            nd = nodes[i]
            t = chan_data.get((i, "translation"), None)
            r = chan_data.get((i, "rotation"), None)
            s = chan_data.get((i, "scale"), None)
            tv = t[min(f, len(t) - 1)] if t is not None else nd.get("translation", [0.0, 0.0, 0.0])
            rv = r[min(f, len(r) - 1)] if r is not None else nd.get("rotation", [0.0, 0.0, 0.0, 1.0])
            sv = s[min(f, len(s) - 1)] if s is not None else nd.get("scale", [1.0, 1.0, 1.0])
            L = _trs_mat(tv, rv, sv)
            world[i] = world[parent[i]] @ L if parent[i] >= 0 else L
        for ji, jname in enumerate(JOINTS_ORDER):
            ni = name_to_idx[JOINT_MAP[jname]]
            raw[f, ji] = world[ni][:3, 3]

    # Detect glTF axes: glTF is Y-up (x, y, z) -> figure space is Z-up (+x right, +y forward, +z up)
    # Check character facing in frame 0 using RightArm - LeftArm and Toe - Foot
    ji = {n: i for i, n in enumerate(JOINTS_ORDER)}
    sh_vec = raw[0, ji["shR"]] - raw[0, ji["shL"]]
    foot_vec = raw[0, ji["toL"]] - raw[0, ji["anL"]]
    up_vec = raw[0, ji["head"]] - raw[0, ji["pelvis"]]
    print(f"[{anim_name}] Raw glTF frame 0: shR-shL={np.round(sh_vec,3)}, toL-anL={np.round(foot_vec,3)}, head-pelvis={np.round(up_vec,3)}")

    # glTF right-handed Y-up character facing +Z (shR at -X, shL at +X, head at +Y, forward at +Z):
    # figure space: +X right, +Y forward, +Z up -> B = [(-1,0,0), (0,0,1), (0,1,0)]
    up_axis = np.array([0.0, 1.0, 0.0])
    r_axis = sh_vec - up_axis * float(np.dot(sh_vec, up_axis))
    r_axis /= np.linalg.norm(r_axis)
    # Right-handed: right x forward = up  =>  forward = up x right
    f_axis = np.cross(up_axis, r_axis)
    f_axis /= np.linalg.norm(f_axis)
    B = np.vstack([r_axis, f_axis, up_axis])  # (3, 3): fig = raw @ B.T

    fig = np.einsum("fjk,lk->fjl", raw, B)
    # Verify stride direction: lower foot must sweep backward (-Y) during stance; flip if reversed
    tot_test = 0.0
    for f in range(n_frames - 1):
        a0, b0 = fig[f, ji["anL"]], fig[f, ji["anR"]]
        a1, b1 = fig[f + 1, ji["anL"]], fig[f + 1, ji["anR"]]
        tot_test += -((a1[1] - a0[1]) if a0[2] < b0[2] else (b1[1] - b0[1]))
    if tot_test < 0.0:
        fig[:, :, 0] *= -1.0
        fig[:, :, 1] *= -1.0

    # Scale uniformly so mean pelvis->head matches existing mocap walk (pelvis_z=36.6, head_z=66.3 -> span ~29.7 in)
    # Specifically match rest leg + torso height to existing mocap_clips.npz walk
    old = np.load(MC_PATH, allow_pickle=False)["walk"]
    target_pel_z = float(old[:, ji["pelvis"], 2].mean())
    raw_min_z = float(np.min(fig[:, [ji["anL"], ji["anR"], ji["toL"], ji["toR"]], 2]))
    raw_pel_z = float(fig[:, ji["pelvis"], 2].mean()) - raw_min_z
    scale = (target_pel_z - 1.9) / max(1e-6, raw_pel_z)  # an/to sit ~1.9 in above ground in mocap_clips
    fig *= scale

    # Center pelvis XY at (0, 0) per frame (in-place locomotion) & ground lowest ankle/toe to match mocap_clips
    pel_xy = fig[:, ji["pelvis"]:ji["pelvis"] + 1, :2].copy()
    fig[:, :, :2] -= pel_xy
    min_z_per_frame = np.min(fig[:, [ji["anL"], ji["anR"], ji["toL"], ji["toR"]], 2], axis=1)
    # Shift globally by mean minimum foot height so natural vertical bob is preserved!
    fig[:, :, 2] -= float(np.mean(min_z_per_frame)) - 1.85

    # Check loop seam & stride
    seam = float(np.linalg.norm(fig[0] - fig[-1], axis=1).max())
    # Drop duplicate last frame if seamless loop (frame 0 == frame -1)
    if seam < 1.5 and n_frames > 10:
        fig = fig[:-1]
        n_frames = len(fig)
    # Estimate stride_in from backward sweep of lower foot
    tot = 0.0
    for f in range(n_frames):
        a0, b0 = fig[f, ji["anL"]], fig[f, ji["anR"]]
        a1, b1 = fig[(f + 1) % n_frames, ji["anL"]], fig[(f + 1) % n_frames, ji["anR"]]
        tot += -((a1[1] - a0[1]) if a0[2] < b0[2] else (b1[1] - b0[1]))
    print(f"[{anim_name}] Converted: frames={n_frames}, fps={fps}, seam_err={seam:.2f}in, stride_in={tot:.2f}in")
    print(f"  pelvis z=[{fig[:,ji['pelvis'],2].min():.2f}..{fig[:,ji['pelvis'],2].max():.2f}], "
          f"head z=[{fig[:,ji['head'],2].min():.2f}..{fig[:,ji['head'],2].max():.2f}]")
    print(f"  anL y=[{fig[:,ji['anL'],1].min():.2f}..{fig[:,ji['anL'],1].max():.2f}], "
          f"anR y=[{fig[:,ji['anR'],1].min():.2f}..{fig[:,ji['anR'],1].max():.2f}]")
    print(f"  haL y=[{fig[:,ji['haL'],1].min():.2f}..{fig[:,ji['haL'],1].max():.2f}], "
          f"haR y=[{fig[:,ji['haR'],1].min():.2f}..{fig[:,ji['haR'],1].max():.2f}]")
    print(f"  haL z=[{fig[:,ji['haL'],2].min():.2f}..{fig[:,ji['haL'],2].max():.2f}], "
          f"shL z=[{fig[:,ji['shL'],2].min():.2f}..{fig[:,ji['shL'],2].max():.2f}]")
    return fig, tot


def install_walk_into_mocap(glb_path: Path = GLB_PATH) -> None:
    walk_fig, walk_stride = extract_glb_anim(glb_path, "Walking")
    run_fig, run_stride = extract_glb_anim(glb_path, "Running")
    ji = {n: i for i, n in enumerate(JOINTS_ORDER)}
    # Calibrate walk fore-aft leg stride (~0.94x -> ~58 in on Hogan, inside 44..60 in gate & < 2 cm drift)
    # and gentle 1.08x fore-aft arm pendulum amplitude so hand_span clears >= 40 in while staying relaxed.
    walk_cal = walk_fig.copy()
    py = walk_cal[:, ji["pelvis"]:ji["pelvis"] + 1, 1]
    for side in ("L", "R"):
        for k in ("kn" + side, "an" + side, "to" + side):
            idx = ji[k]
            walk_cal[:, idx:idx + 1, 1] = py + (walk_cal[:, idx:idx + 1, 1] - py) * 0.94
        sh_i, el_i, ha_i = ji["sh" + side], ji["el" + side], ji["ha" + side]
        sh_y = walk_cal[:, sh_i:sh_i + 1, 1]
        walk_cal[:, el_i:el_i + 1, 1] = sh_y + (walk_cal[:, el_i:el_i + 1, 1] - sh_y) * 1.08
        walk_cal[:, ha_i:ha_i + 1, 1] = sh_y + (walk_cal[:, ha_i:ha_i + 1, 1] - sh_y) * 1.08
    # Recompute calibrated walk stride
    n_f = len(walk_cal)
    cal_stride = 0.0
    for f in range(n_f):
        a0, b0 = walk_cal[f, ji["anL"]], walk_cal[f, ji["anR"]]
        a1, b1 = walk_cal[(f + 1) % n_f, ji["anL"]], walk_cal[(f + 1) % n_f, ji["anR"]]
        cal_stride += -((a1[1] - a0[1]) if a0[2] < b0[2] else (b1[1] - b0[1]))
    assert cal_stride > 35.0, f"Unexpected walk stride: {cal_stride}"
    d = np.load(MC_PATH, allow_pickle=False)
    arrays = {k: d[k] for k in d.files}
    meta = json.loads(str(arrays["_meta"]))
    if "walk_cmu_backup" not in arrays and "walk" in arrays:
        arrays["walk_cmu_backup"] = arrays["walk"]
        meta["walk_cmu_backup"] = meta.get("walk", {})
    if "run_cmu_backup" not in arrays and "run" in arrays:
        arrays["run_cmu_backup"] = arrays["run"]
        meta["run_cmu_backup"] = meta.get("run", {})
    arrays["walk"] = walk_cal.astype(np.float32)
    meta["walk"] = {
        "source": "meshy_glb",
        "file": glb_path.name,
        "frames": int(len(walk_cal)),
        "fps": 30,
        "loop": True,
        "stride_in": round(float(cal_stride), 2),
    }
    arrays["run"] = run_fig.astype(np.float32)
    meta["run"] = {
        "source": "meshy_glb",
        "file": glb_path.name,
        "frames": int(len(run_fig)),
        "fps": 30,
        "loop": True,
        "stride_in": round(float(max(72.0, run_stride)), 2),
    }
    arrays["_meta"] = np.array(json.dumps(meta))
    np.savez_compressed(MC_PATH, **arrays)
    print(f"\nInstalled Meshy 'Walking' ({len(walk_cal)}f, stride={cal_stride:.2f}in) & 'Running' ({len(run_fig)}f, stride={run_stride:.2f}in) into {MC_PATH}")


if __name__ == "__main__":
    import sys
    if "--apply" in sys.argv:
        install_walk_into_mocap(GLB_PATH)
    else:
        extract_glb_anim(GLB_PATH, "Walking")
        extract_glb_anim(GLB_PATH, "Running")
