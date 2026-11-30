"""CC0 MakeHuman / MPFB athletic baseball player base mesh, facial targets, joints, and weights.

Reads only the CC0 geometry, morph targets, and rig weight tables shipped in the installed
MPFB data directory (no GPL runtime code imported). Converts MakeHuman coordinates
(x=left, y=up, z=forward) cleanly into Front Page Sports Baseball Pro figure space:
    +x = player's right, +y = forward (facing), +z = up, soles at z = 0, units = inches.
"""
import gzip
import json
import os
from functools import lru_cache
from pathlib import Path

import numpy as np

# Target standing height in figure-space inches (matches bake_sprites.py's 76-inch scale).
TARGET_HEIGHT_IN = 75.5

# Standard MakeHuman game_engine bones we preserve directly on the Blender Armature.
CORE_BONES = (
    "pelvis", "spine_01", "spine_02", "spine_03",
    "neck_01", "head",
    "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
    "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
    "thigh_l", "calf_l", "foot_l", "ball_l",
    "thigh_r", "calf_r", "foot_r", "ball_r",
)
FINGER_NAMES = ("thumb", "index", "middle", "ring", "pinky")
FINGER_BONES = tuple(
    f"{finger}_0{seg}_{side}"
    for side in ("l", "r")
    for finger in FINGER_NAMES
    for seg in (1, 2, 3)
)
ALL_BONES = CORE_BONES + FINGER_BONES

# Balanced athletic adult MLB ballplayer recipe (neutral, strong masculine face so every skin
# tone and club kit reads realistically without resembling any real person).
DEFAULT_RECIPE = {
    "age": "young",
    "race": {"caucasian": 0.45, "african": 0.30, "asian": 0.25},
    "muscle": 0.78,
    "weight": 0.48,
    "detail": {
        # Athletic upper-body & forearm strength, realistic waist/glutes/calves
        "measure-shoulder-dist-incr": 0.35,
        "measure-upperarm-circ-incr": 0.55,
        "upperarm-shoulder-muscle-incr": 0.45,
        "lowerarm-scale-horiz-incr": 0.35,
        "lowerarm-scale-depth-incr": 0.35,
        "measure-thigh-circ-incr": 0.45,
        "measure-calf-circ-incr": 0.45,
        "measure-neck-circ-incr": 0.30,
        # Defined athletic adult face (masculine jaw, cheekbones, brow ridge, nose)
        "head-rectangular": 0.32,
        "head-fat-decr": 0.30,
        "chin-prominent-incr": 0.22,
        "chin-width-incr": 0.18,
        "chin-bones-incr": 0.20,
        "cheek-bones-incr": 0.28,
        "eyebrows-trans-down": 0.20,
        "nose-scale-depth-incr": 0.18,
        "mouth-upperlip-volume-decr": 0.12,
    },
}


def find_mpfb_data():
    """Locate the installed CC0 MPFB data directory."""
    env = os.environ.get("FPSBB_MPFB_DATA")
    if env and Path(env).exists():
        return Path(env)
    appdata = Path(os.environ.get("APPDATA", ""))
    candidates = [
        appdata / "Blender Foundation" / "Blender" / "5.2" / "extensions" / "blender_org" / "mpfb" / "data",
        appdata / "Blender Foundation" / "Blender" / "5.1" / "extensions" / "blender_org" / "mpfb" / "data",
        appdata / "Blender Foundation" / "Blender" / "4.5" / "extensions" / "blender_org" / "mpfb" / "data",
        appdata / "Blender Foundation" / "Blender" / "4.2" / "extensions" / "blender_org" / "mpfb" / "data",
    ]
    for cand in candidates:
        if (cand / "3dobjs" / "base.obj").exists():
            return cand
    raise FileNotFoundError(
        "MPFB CC0 base mesh data not found. Install MPFB extension in Blender 5.2 or set FPSBB_MPFB_DATA."
    )


@lru_cache(maxsize=1)
def load_base():
    """Return (verts [N,3], uvs [M,2], groups {name: [(vi,...)]}, face_uvs {name: [(ti,...)]})."""
    data = find_mpfb_data()
    verts, uvs = [], []
    groups, face_uvs = {}, {}
    cur = "default"
    for line in (data / "3dobjs" / "base.obj").read_text(errors="replace").splitlines():
        if line.startswith("v "):
            verts.append(tuple(float(x) for x in line.split()[1:4]))
        elif line.startswith("vt "):
            parts = line.split()
            uvs.append((float(parts[1]), float(parts[2])))
        elif line.startswith("g "):
            cur = line[2:].strip()
            groups.setdefault(cur, [])
            face_uvs.setdefault(cur, [])
        elif line.startswith("f "):
            vis, tis = [], []
            for tok in line.split()[1:]:
                ps = tok.split("/")
                vis.append(int(ps[0]) - 1)
                tis.append(int(ps[1]) - 1 if len(ps) > 1 and ps[1] else 0)
            groups[cur].append(tuple(vis))
            face_uvs[cur].append(tuple(tis))
    return np.array(verts, np.float64), np.array(uvs, np.float64), groups, face_uvs


@lru_cache(maxsize=1)
def _target_index():
    data = find_mpfb_data()
    return {
        p.name[:-len(".target.gz")]: p
        for p in (data / "targets").rglob("*.target.gz")
        if "expression" not in p.parts
    }


@lru_cache(maxsize=256)
def _read_target(path):
    idx, delta = [], []
    with gzip.open(path, "rt") as fh:
        for line in fh:
            parts = line.split()
            if len(parts) == 4 and not line.startswith("#"):
                idx.append(int(parts[0]))
                delta.append((float(parts[1]), float(parts[2]), float(parts[3])))
    return np.array(idx, np.int64), np.array(delta, np.float64)


def _apply_target(V, path, amount):
    if amount:
        ii, dd = _read_target(path)
        if len(ii):
            V[ii] += dd * float(amount)


def _pair(x, names):
    x = max(0.0, min(1.0, float(x)))
    if x < 0.5:
        return [(names[0], 1.0 - x * 2.0), (names[1], x * 2.0)]
    return [(names[1], 2.0 - x * 2.0), (names[2], x * 2.0 - 1.0)]


def compose_mesh(recipe=None, height_in=TARGET_HEIGHT_IN):
    """Build the shaped athletic human in BaseballPro figure-space inches.

    Returns dict with:
      verts_all : (19158, 3) float64 all base.obj vertices in figure-space inches
      body_verts: (Nb, 3) float64 compacted body-only vertices
      body_faces: list[tuple[int,...]] compacted faces referencing body_verts
      body_map  : (Nb,) int64 mapping body_vert_idx -> base.obj global vert idx
      body_uvs  : (M, 2) float64 UV coordinates
      body_fuvs : list[tuple[int,...]] UV indices per body face
      joints    : dict[str, np.ndarray(3,)] exact anatomical joint centers in inches
      weights   : (Nb, len(ALL_BONES)) float32 normalized bone weights on body_verts
      scale     : float MakeHuman-units -> inches factor
    """
    rec = recipe or DEFAULT_RECIPE
    V0, uvs, groups, face_uvs = load_base()
    V = V0.copy()
    index = _target_index()
    age = rec.get("age", "young")
    for race, amt in rec.get("race", {"caucasian": 1.0}).items():
        key = f"{race}-male-{age}"
        if key in index:
            _apply_target(V, index[key], amt)
    for m, mk in _pair(rec.get("muscle", 0.75), ("minmuscle", "averagemuscle", "maxmuscle")):
        for w, wk in _pair(rec.get("weight", 0.48), ("minweight", "averageweight", "maxweight")):
            key = f"universal-male-{age}-{m}-{w}"
            if key in index:
                _apply_target(V, index[key], mk * wk)
    for name, amt in rec.get("detail", {}).items():
        if name in index:
            _apply_target(V, index[name], amt)
        else:
            for side in (f"l-{name}", f"r-{name}"):
                if side in index:
                    _apply_target(V, index[side], amt)

    # MakeHuman (x=left, y=up, z=forward) -> BaseballPro figure space (+x=right, +y=forward, +z=up)
    P = np.stack([-V[:, 0], V[:, 2], V[:, 1]], axis=-1)

    body_faces_raw = groups["body"]
    body_gidx = np.array(sorted({vi for f in body_faces_raw for vi in f}), dtype=np.int64)
    zmin = float(P[body_gidx, 2].min())
    zmax = float(P[body_gidx, 2].max())
    scale = float(height_in) / max(1e-6, zmax - zmin)
    P[:, 2] -= zmin
    P *= scale

    # Center pelvis X cleanly at 0 and Y at 0 so the standing figure sits over the foot anchor.
    pelvis_vs = sorted({vi for f in groups["joint-pelvis"] for vi in f})
    pelvis_xy = P[pelvis_vs, :2].mean(axis=0)
    P[:, 0] -= pelvis_xy[0]
    P[:, 1] -= pelvis_xy[1]

    # Compact body mesh vertices and remap faces.
    remap = np.full(len(P), -1, dtype=np.int64)
    remap[body_gidx] = np.arange(len(body_gidx), dtype=np.int64)
    body_verts = P[body_gidx].copy()
    body_faces = [tuple(int(remap[vi]) for vi in f) for f in body_faces_raw]
    body_fuvs = list(face_uvs["body"])

    # Extract all anatomical joint centers from the MakeHuman joint cubes.
    joints = {}
    for gname, gfaces in groups.items():
        if gname.startswith("joint-"):
            vs = sorted({vi for f in gfaces for vi in f})
            joints[gname[len("joint-"):]] = P[vs].mean(axis=0)

    # Load game_engine skeletal weights for body_verts.
    data = find_mpfb_data()
    raw_w = json.loads((data / "rigs" / "standard" / "weights.game_engine.json").read_text())["weights"]
    W = np.zeros((len(body_gidx), len(ALL_BONES)), dtype=np.float32)
    for bi, bname in enumerate(ALL_BONES):
        for gvi, wt in raw_w.get(bname, ()):
            lvi = remap[int(gvi)]
            if lvi >= 0:
                W[lvi, bi] += float(wt)
    # Any unweighted body vertices (rare boundary vertices) fall back to nearest core joint.
    sums = W.sum(axis=1)
    zero = sums < 1e-6
    if zero.any():
        # Map core bones to approximate joint positions
        fallback = {
            "pelvis": joints["pelvis"],
            "spine_01": joints["spine-1"],
            "spine_02": joints["spine-2"],
            "spine_03": joints["spine-3"],
            "neck_01": joints["neck"],
            "head": joints["head"],
            "thigh_l": joints["l-upper-leg"],
            "calf_l": joints["l-knee"],
            "foot_l": joints["l-ankle"],
            "thigh_r": joints["r-upper-leg"],
            "calf_r": joints["r-knee"],
            "foot_r": joints["r-ankle"],
        }
        fb_names = list(fallback.keys())
        fb_pts = np.array([fallback[k] for k in fb_names])
        for li in np.nonzero(zero)[0]:
            d = np.linalg.norm(fb_pts - body_verts[li], axis=1)
            W[li, ALL_BONES.index(fb_names[int(np.argmin(d))])] = 1.0
        sums = W.sum(axis=1)
    W /= np.maximum(sums[:, None], 1e-6)

    # Also store scalp/eye helper positions for hair & eyeball construction.
    helpers = {}
    for hname in ("helper-hair", "helper-l-eye", "helper-r-eye"):
        if hname in groups:
            vs = sorted({vi for f in groups[hname] for vi in f})
            helpers[hname] = P[vs].copy()

    return {
        "verts_all": P,
        "body_verts": body_verts,
        "body_faces": body_faces,
        "body_map": body_gidx,
        "body_uvs": uvs,
        "body_fuvs": body_fuvs,
        "joints": joints,
        "weights": W,
        "helpers": helpers,
        "scale": scale,
    }


def bone_rest_segments(joints):
    """Rest-pose (head, tail) 3D endpoints for every bone in ALL_BONES (figure-space inches).

    Note: in MakeHuman base.obj, spine-4 is lowest (lumbar, z~44) and spine-1 is highest
    (thoracic/chest, z~56), whereas weights.game_engine.json orders spine_01 -> spine_03
    from bottom to top.
    """
    j = joints
    seg = {
        "pelvis": (j["pelvis"], j["spine-4"]),
        "spine_01": (j["spine-4"], j["spine-3"]),
        "spine_02": (j["spine-3"], j["spine-2"]),
        "spine_03": (j["spine-2"], j["spine-1"]),
        "neck_01": (j["neck"], j["head"]),
        "head": (j["head"], j["head-2"]),
    }
    for s in ("l", "r"):
        seg[f"clavicle_{s}"] = (j[f"{s}-clavicle"], j[f"{s}-shoulder"])
        seg[f"upperarm_{s}"] = (j[f"{s}-shoulder"], j[f"{s}-elbow"])
        seg[f"lowerarm_{s}"] = (j[f"{s}-elbow"], j[f"{s}-hand"])
        seg[f"hand_{s}"] = (j[f"{s}-hand"], j[f"{s}-hand-3"])
        seg[f"thigh_{s}"] = (j[f"{s}-upper-leg"], j[f"{s}-knee"])
        seg[f"calf_{s}"] = (j[f"{s}-knee"], j[f"{s}-ankle"])
        seg[f"foot_{s}"] = (j[f"{s}-ankle"], j[f"{s}-foot-1"])
        seg[f"ball_{s}"] = (j[f"{s}-foot-1"], j[f"{s}-foot-2"])
        # 5 fingers x 3 phalanges (MPFB numbering: 1=thumb, 2=index, 3=middle, 4=ring, 5=pinky)
        for fi, fname in enumerate(FINGER_NAMES, start=1):
            p1 = j[f"{s}-finger-{fi}-1"]
            p2 = j[f"{s}-finger-{fi}-2"]
            p3 = j[f"{s}-finger-{fi}-3"]
            p4 = j[f"{s}-finger-{fi}-4"]
            seg[f"{fname}_01_{s}"] = (p1, p2)
            seg[f"{fname}_02_{s}"] = (p2, p3)
            seg[f"{fname}_03_{s}"] = (p3, p4)
    return seg


if __name__ == "__main__":
    m = compose_mesh()
    bv = m["body_verts"]
    print(f"Body verts={len(bv)} faces={len(m['body_faces'])} "
          f"X=[{bv[:,0].min():.2f},{bv[:,0].max():.2f}] "
          f"Y=[{bv[:,1].min():.2f},{bv[:,1].max():.2f}] "
          f"Z=[{bv[:,2].min():.2f},{bv[:,2].max():.2f}]")
    for k in ("pelvis", "spine-1", "spine-2", "spine-3", "spine-4", "neck", "head", "head-2",
              "l-clavicle", "l-shoulder", "l-elbow", "l-hand", "l-hand-3",
              "l-upper-leg", "l-knee", "l-ankle", "l-foot-1", "l-foot-2",
              "l-eye", "r-eye", "jaw", "mouth"):
        if k in m["joints"]:
            c = m["joints"][k]
            print(f"  {k:14s}: ({c[0]:+6.2f}, {c[1]:+6.2f}, {c[2]:+6.2f})")
