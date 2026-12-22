"""Import CMU motion capture (ASF/AMC) and retarget it onto the game's 17-joint pose figure.

Source: CMU Graphics Lab Motion Capture Database (mocap.cs.cmu.edu). The data is free to use,
including commercially; the database asks for the credit line kept in assets/anim3d/CREDITS.txt.
Raw files live in tools/mocap_cmu/ (subject .asf skeletons + trial .amc motions). WRC27's trials are
the same database's BVH conversion by B. Hahne (cgspeed.com, github.com/una-dinosauria/cmu-mocap), gzipped.

Pipeline:
  1. ASF/AMC forward kinematics (positions of every bone end, CMU units -> inches, Y-up -> Z-up).
  2. Body frame: heading from the hips at the clip's first frame, so +y is the actor's forward.
  3. Retarget: each game joint is placed from its parent along the mocap bone direction, at the
     game figure's own bone length (render3d.poses.pose()), so the clip fits every body build.
  4. Cut: gait loops are found from foot plants and cross-faded to loop seamlessly; one-shot
     clips (punch, kick, get-ups) are trimmed around their action. 30 fps output.
  5. Ground: every frame is lifted so the lowest body part touches the mat.

Output: assets/anim3d/mocap_clips.npz  (one array per clip: frames x 17 joints x 3, + metadata)

    python tools/mocap_import.py            (clips missing from the file)
    python tools/mocap_import.py --trunks   (WRC27: the strikes' captured body curves, strike_trunks.npz)
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "tools" / "mocap_cmu"
OUT = ROOT / "assets" / "anim3d" / "mocap_clips.npz"
TRUNKS = ROOT / "assets" / "anim3d" / "strike_trunks.npz"
sys.path.insert(0, str(ROOT / "src"))

JOINTS = ("pelvis", "belly", "chest", "neck", "head", "shL", "elL", "haL", "shR", "elR", "haR",
          "hipL", "knL", "anL", "toL", "hipR", "knR", "anR", "toR")
PARENT = {"belly": "pelvis", "chest": "belly", "neck": "chest", "head": "neck",
          "shL": "chest", "elL": "shL", "haL": "elL", "shR": "chest", "elR": "shR", "haR": "elR",
          "hipL": "pelvis", "knL": "hipL", "anL": "knL", "toL": "anL",
          "hipR": "pelvis", "knR": "hipR", "anR": "knR", "toR": "anR"}
ORDER = ("belly", "chest", "neck", "head", "shL", "elL", "haL", "shR", "elR", "haR",
         "hipL", "knL", "anL", "toL", "hipR", "knR", "anR", "toR")
# Body-part radii for grounding (inches)
RADIUS = {"pelvis": 4.0, "belly": 4.2, "chest": 4.8, "neck": 2.5, "head": 4.3, "shL": 3.2, "shR": 3.2,
          "elL": 1.8, "elR": 1.8, "haL": 1.4, "haR": 1.4, "hipL": 3.6, "hipR": 3.6, "knL": 2.2,
          "knR": 2.2, "anL": 3.0, "anR": 3.0, "toL": 0.9, "toR": 0.9}


# ---------------------------------------------------------------------------------------------
# ASF / AMC
# ---------------------------------------------------------------------------------------------
def _rot(ax: str, a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    if ax == "x":
        return np.array(((1, 0, 0), (0, c, -s), (0, s, c)))
    if ax == "y":
        return np.array(((c, 0, s), (0, 1, 0), (-s, 0, c)))
    return np.array(((c, -s, 0), (s, c, 0), (0, 0, 1)))


def _euler(x, y, z) -> np.ndarray:
    return _rot("z", z) @ _rot("y", y) @ _rot("x", x)


def parse_asf(path: Path):
    lines = [ln.strip() for ln in path.read_text(encoding="latin-1").splitlines()]
    unit = 1.0
    bones = {"root": {"dir": np.zeros(3), "len": 0.0, "C": np.eye(3), "dof": ["rx", "ry", "rz"]}}
    children: dict[str, list[str]] = {}
    i = 0
    section = ""
    cur = None
    while i < len(lines):
        ln = lines[i]
        if ln.startswith(":"):
            section = ln.split()[0]
            if section == ":units":
                pass
        elif section == ":units" and ln.startswith("length"):
            unit = float(ln.split()[1])
        elif section == ":root" and ln.startswith("orientation"):
            o = [math.radians(float(v)) for v in ln.split()[1:4]]
            bones["root"]["C"] = _euler(*o)
        elif section == ":bonedata":
            if ln == "begin":
                cur = {"dof": []}
            elif ln == "end":
                bones[cur["name"]] = cur
                cur = None
            elif cur is not None:
                parts = ln.split()
                if parts[0] == "name":
                    cur["name"] = parts[1]
                elif parts[0] == "direction":
                    cur["dir"] = np.array([float(v) for v in parts[1:4]])
                elif parts[0] == "length":
                    cur["len"] = float(parts[1]) / unit          # -> inches
                elif parts[0] == "axis":
                    cur["C"] = _euler(*[math.radians(float(v)) for v in parts[1:4]])
                elif parts[0] == "dof":
                    cur["dof"] = parts[1:]
        elif section == ":hierarchy" and ln not in ("begin", "end") and ln:
            parts = ln.split()
            children.setdefault(parts[0], []).extend(parts[1:])
        i += 1
    return bones, children, unit


def parse_amc(path: Path):
    frames, cur = [], None
    for ln in path.read_text(encoding="latin-1").splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#") or ln.startswith(":"):
            continue
        if ln.isdigit():
            cur = {}
            frames.append(cur)
        elif cur is not None:
            parts = ln.split()
            cur[parts[0]] = [float(v) for v in parts[1:]]
    return frames


def fk(bones, children, unit, frame) -> dict[str, np.ndarray]:
    """End position of every bone (CMU frame, inches)."""
    pos: dict[str, np.ndarray] = {}
    mats: dict[str, np.ndarray] = {}
    r = frame["root"]
    pos["root"] = np.array(r[:3]) / unit
    C = bones["root"]["C"]
    mats["root"] = C @ _euler(*[math.radians(v) for v in r[3:6]]) @ C.T
    stack = ["root"]
    while stack:
        b = stack.pop()
        for ch in children.get(b, []):
            bd = bones[ch]
            vals = frame.get(ch, [])
            ang = {"rx": 0.0, "ry": 0.0, "rz": 0.0}
            for k, d in enumerate(bd["dof"]):
                if k < len(vals) and d in ang:
                    ang[d] = math.radians(vals[k])
            Cb = bd["C"]
            M = mats[b] @ Cb @ _euler(ang["rx"], ang["ry"], ang["rz"]) @ Cb.T
            mats[ch] = M
            pos[ch] = pos[b] + bd["len"] * (M @ bd["dir"])
            stack.append(ch)
    return pos


def game_joints(p: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """CMU bone ends -> game joints (CMU Y-up frame, inches)."""
    return {
        "pelvis": p["root"], "belly": p["lowerback"], "chest": p["upperback"], "neck": p["lowerneck"],
        "head": p["upperneck"] + 0.55 * (p["head"] - p["upperneck"]),
        "shL": p["lclavicle"], "elL": p["lhumerus"], "haL": p["lradius"],
        "shR": p["rclavicle"], "elR": p["rhumerus"], "haR": p["rradius"],
        "hipL": p["lhipjoint"], "knL": p["lfemur"], "anL": p["ltibia"], "toL": p["lfoot"],
        "hipR": p["rhipjoint"], "knR": p["rfemur"], "anR": p["rtibia"], "toR": p["rfoot"],
    }


# ---------------------------------------------------------------------------------------------
# Retarget
# ---------------------------------------------------------------------------------------------
def figure_lengths() -> dict[str, float]:
    from render3d.poses import pose
    j = pose(lean=0.0, legs=((0, 0), (0, 0)), arms=((0, 10, 0), (0, 10, 0)), ground=False)
    return {c: float(np.linalg.norm(np.subtract(j[c], j[PARENT[c]]))) for c in ORDER}


def load_trial(code: str) -> np.ndarray:
    """(frames, 19, 3) in a Z-up, body-forward frame (+y forward, +x right) at 120 fps."""
    subj = code.split("_")[0]
    if not (SRC / f"{code}.amc").exists():
        return load_bvh(code)
    bones, children, unit = parse_asf(SRC / f"{subj}.asf")
    frames = parse_amc(SRC / f"{code}.amc")
    raw = []
    for fr in frames:
        g = game_joints(fk(bones, children, unit, fr))
        raw.append([g[k] for k in JOINTS])
    A = np.asarray(raw, dtype=np.float64)                 # CMU: x, y(up), z
    A = A[:, :, [0, 2, 1]] * np.array((1.0, 1.0, 1.0))    # -> x, z, y(up)  (handedness fixed below)
    A[:, :, 1] *= -1.0
    return A


BVH_UNIT = 0.45                  # CMU's length unit: BVH offsets / 0.45 = inches
BVH_JOINTS = {"pelvis": "Hips", "belly": "Spine", "chest": "Spine1", "neck": "Neck1", "head": "Head",
              "shL": "LeftArm", "elL": "LeftForeArm", "haL": "LeftHand",
              "shR": "RightArm", "elR": "RightForeArm", "haR": "RightHand",
              "hipL": "LeftUpLeg", "knL": "LeftLeg", "anL": "LeftFoot", "toL": "LeftToeBase",
              "hipR": "RightUpLeg", "knR": "RightLeg", "anR": "RightFoot", "toR": "RightToeBase"}


def _rots(ax: str, a: np.ndarray) -> np.ndarray:
    c, s, o, z = np.cos(a), np.sin(a), np.ones_like(a), np.zeros_like(a)
    rows = {"X": ((o, z, z), (z, c, -s), (z, s, c)), "Y": ((c, z, s), (z, o, z), (-s, z, c)),
            "Z": ((c, -s, z), (s, c, z), (z, z, o))}[ax]
    return np.stack([np.stack(r, -1) for r in rows], -2)


def load_bvh(code: str) -> np.ndarray:
    """WRC27: load_trial for a trial held as a (gzipped) BVH. The conversion drops the thorax bone, so
    neck, head and arms sit one spine segment low: it is put back (exactly when the subject's .asf is
    here, else as long as the segment below it; checked on 90_16 and 140_08: 0.0 in, 0.1-0.5 in)."""
    import gzip
    text = gzip.decompress((SRC / f"{code}.bvh.gz").read_bytes()).decode("latin-1")
    head, motion = text.split("MOTION")
    stack, joints, cur, n = [], [], None, 0
    for ln in head.splitlines():
        p = ln.split()
        if not p:
            continue
        if p[0] in ("ROOT", "JOINT", "End"):
            cur = {"name": p[1] if p[0] != "End" else stack[-1]["name"] + "_end", "par": stack[-1] if stack else None,
                   "ch": [], "at": n}
            joints.append(cur)
        elif p[0] == "{":
            stack.append(cur)
        elif p[0] == "}":
            stack.pop()
        elif p[0] == "OFFSET":
            cur["off"] = np.array([float(v) for v in p[1:4]])
        elif p[0] == "CHANNELS":
            cur["ch"], cur["at"] = p[2:], n
            n += int(p[1])
    rows = [r for r in motion.strip().splitlines()[2:] if r.strip()]
    D = np.array([[float(v) for v in r.split()] for r in rows])[1:]          # the first frame is a T-pose
    pos, rot, offs = {}, {}, {}
    for j in joints:
        off, R = np.repeat(j["off"][None], len(D), 0), np.repeat(np.eye(3)[None], len(D), 0)
        for k, c in enumerate(j["ch"]):
            v = D[:, j["at"] + k]
            if c.endswith("position"):
                off[:, "XYZ".index(c[0])] = v
            else:
                R = R @ _rots(c[0], np.radians(v))
        par = j["par"]
        if par is not None:
            off = pos[par["name"]] + np.einsum("nij,nj->ni", rot[par["name"]], off)
            R = rot[par["name"]] @ R
        pos[j["name"]], rot[j["name"]], offs[j["name"]] = off, R, j["off"]
    thorax = np.array((0.0, offs["Spine1"][1], 0.0))
    asf = SRC / f"{code.split('_')[0]}.asf"
    if asf.exists():
        b = parse_asf(asf)[0]["thorax"]
        thorax = b["dir"] * b["len"] * BVH_UNIT
    up = np.einsum("nij,j->ni", rot["Spine1"], thorax)
    g = {k: pos[v] for k, v in BVH_JOINTS.items()}
    g["head"] = pos["Head"] + 0.55 * (pos["Head_end"] - pos["Head"])
    for k in ("neck", "head", "shL", "elL", "haL", "shR", "elR", "haR"):
        g[k] = g[k] + up
    return np.stack([g[k] for k in JOINTS], 1)[:, :, [0, 2, 1]] / BVH_UNIT * np.array((1.0, -1.0, 1.0))


def unturn(A: np.ndarray, a: int, b: int) -> np.ndarray:
    """A[a:b] starting and ending square to +y: the actor's own turn between the two is taken out evenly
    (the game's man gets up facing the way the sim has him)."""
    r = A[a:b, JOINTS.index("hipR"), :2] - A[a:b, JOINTS.index("hipL"), :2]
    yaw = np.arctan2(r[:, 1], r[:, 0])
    y0 = math.atan2(float(np.sin(yaw[:12]).mean()), float(np.cos(yaw[:12]).mean()))
    y1 = math.atan2(float(np.sin(yaw[-12:]).mean()), float(np.cos(yaw[-12:]).mean()))
    turn = (y1 - y0 + math.pi) % (2.0 * math.pi) - math.pi
    k = np.linspace(0.0, 1.0, b - a)
    ang = -(y0 + turn * k * k * (3.0 - 2.0 * k))
    c, s = np.cos(ang)[:, None], np.sin(ang)[:, None]
    seg = A[a:b] - A[a:b, :1] * np.array((1.0, 1.0, 0.0))
    out = seg.copy()
    out[:, :, 0], out[:, :, 1] = seg[:, :, 0] * c - seg[:, :, 1] * s, seg[:, :, 0] * s + seg[:, :, 1] * c
    print(f"    actor's own turn {math.degrees(turn):.0f} deg")
    return out


def body_frame(A: np.ndarray, frame: int = 0) -> np.ndarray:
    """Rotate about Z so the hips' right vector at `frame` is +x (forward = +y)."""
    iL, iR = JOINTS.index("hipL"), JOINTS.index("hipR")
    r = A[frame, iR] - A[frame, iL]
    yaw = math.atan2(r[1], r[0])
    c, s = math.cos(-yaw), math.sin(-yaw)
    R = np.array(((c, -s, 0), (s, c, 0), (0, 0, 1)))
    out = A @ R.T
    # make sure the figure faces +y (toes ahead of ankles)
    fwd = (out[frame, JOINTS.index("toL"), 1] - out[frame, JOINTS.index("anL"), 1])
    if fwd < 0:
        out[:, :, 0] *= -1.0
        out[:, :, 1] *= -1.0
        # mirroring both x and y is a 180 deg turn: left stays left
    return out


def retarget(A: np.ndarray, lengths: dict[str, float]) -> np.ndarray:
    out = np.zeros_like(A)
    ip = JOINTS.index("pelvis")
    out[:, ip] = A[:, ip]
    for c in ORDER:
        ic, iparent = JOINTS.index(c), JOINTS.index(PARENT[c])
        d = A[:, ic] - A[:, iparent]
        n = np.linalg.norm(d, axis=1, keepdims=True)
        out[:, ic] = out[:, iparent] + d / np.maximum(n, 1e-6) * lengths[c]
    return out


def ground(A: np.ndarray) -> np.ndarray:
    rad = np.array([RADIUS[k] for k in JOINTS])
    low = (A[:, :, 2] - rad[None, :]).min(axis=1)
    out = A.copy()
    out[:, :, 2] -= low[:, None]
    return out


def strip_root(A: np.ndarray, keep_vertical: bool = True) -> np.ndarray:
    ip = JOINTS.index("pelvis")
    out = A.copy()
    out[:, :, 0] -= A[:, ip:ip + 1, 0]
    out[:, :, 1] -= A[:, ip:ip + 1, 1]
    return out


def smooth(A: np.ndarray, k: int = 2) -> np.ndarray:
    if k <= 0:
        return A
    pad = np.concatenate([A[:1].repeat(k, 0), A, A[-1:].repeat(k, 0)])
    w = np.ones(2 * k + 1) / (2 * k + 1)
    return np.apply_along_axis(lambda v: np.convolve(v, w, mode="valid"), 0, pad)


# ---------------------------------------------------------------------------------------------
# Cutting
# ---------------------------------------------------------------------------------------------
def gait_cycle(A: np.ndarray, search=(0.25, 0.75)) -> tuple[int, int]:
    """Frames [a, b) of one full gait cycle (left plant to next left plant) mid-clip."""
    z = A[:, JOINTS.index("anL"), 2]
    n = len(z)
    lo, hi = int(n * search[0]), int(n * search[1])
    zs = smooth(z[:, None], 6)[:, 0]
    mins = [i for i in range(lo + 1, hi - 1) if zs[i] <= zs[i - 1] and zs[i] < zs[i + 1]
            and zs[i] < np.percentile(zs[lo:hi], 30)]
    merged = []
    for m in mins:
        if not merged or m - merged[-1] > 30:
            merged.append(m)
    if len(merged) < 2:
        return lo, min(hi, lo + 120)
    return merged[0], merged[1]


def best_cycle(A: np.ndarray, fps: int = 120, dur=(0.8, 2.0), min_speed: float = 12.0,
               search=(0.0, 1.0)) -> tuple[int, int]:
    """Frames [a, b) of the cleanest single gait cycle anywhere in the trial: the start and end
    poses match (relative to the pelvis, heading-aligned), the actor walks straight ahead at
    min_speed in/s or more, and the left foot is planted at the start. For long trials where the
    actor wanders, turns and stops (plant detection alone picks noise there)."""
    ip, iL, iR = JOINTS.index("pelvis"), JOINTS.index("hipL"), JOINTS.index("hipR")
    n = len(A)
    step = 4
    rel = A - A[:, ip:ip + 1]
    r = A[:, iR, :2] - A[:, iL, :2]
    yaw = np.unwrap(np.arctan2(r[:, 1], r[:, 0]))
    c, s_ = np.cos(-yaw), np.sin(-yaw)
    relx = rel[:, :, 0] * c[:, None] - rel[:, :, 1] * s_[:, None]
    rely = rel[:, :, 0] * s_[:, None] + rel[:, :, 1] * c[:, None]
    R = np.stack([relx, rely, rel[:, :, 2]], axis=2)
    zL = smooth(A[:, JOINTS.index("anL"), 2:3], 4)[:, 0]
    lo_i, hi_i = int(n * search[0]), int(n * search[1])
    best, best_ab = 1e18, None
    for a in range(lo_i, hi_i, step):
        if zL[a] > np.percentile(zL[max(0, a - 120):a + 120], 25) + 0.4:
            continue                                   # left foot not down
        for L in range(int(dur[0] * fps), int(dur[1] * fps), step):
            b = a + L
            if b >= hi_i:
                break
            travel = float(np.linalg.norm(A[b, ip, :2] - A[a, ip, :2]))
            if travel / (L / fps) < min_speed:
                continue
            turn = abs(float(yaw[b] - yaw[a]))
            if turn > 0.35:
                continue
            path = float(np.sum(np.linalg.norm(np.diff(A[a:b + 1, ip, :2], axis=0), axis=1)))
            straight = travel / max(path, 1e-6)
            if straight < 0.9:
                continue
            err = float(np.mean(np.linalg.norm(R[a] - R[b], axis=1)))
            score = err + 6.0 * turn + 4.0 * (1.0 - straight)
            if score < best:
                best, best_ab = score, (a, b)
    if best_ab is None:
        return gait_cycle(A, search)
    return best_ab


def make_loop(A: np.ndarray, blend: int = 10) -> np.ndarray:
    """Cross-fade the cycle's tail into its head so frame N wraps to frame 0 seamlessly."""
    out = A.copy()
    n = len(A)
    blend = min(blend, n // 3)
    for i in range(blend):
        w = (i + 1) / (blend + 1)
        out[n - blend + i] = A[n - blend + i] * (1 - w) + A[i] * w
    return out


def peak_window(A: np.ndarray, joint: str, before: float = 0.55, after: float = 0.65, fps: int = 120,
                pick: int = 0) -> tuple[int, int]:
    p = A[:, JOINTS.index(joint)] - A[:, JOINTS.index("pelvis")]
    v = np.linalg.norm(np.diff(p, axis=0), axis=1) * fps
    v = smooth(v[:, None], 4)[:, 0]
    order = np.argsort(-v)
    peaks = []
    for i in order:
        if all(abs(i - q) > fps * 0.8 for q in peaks):
            peaks.append(int(i))
        if len(peaks) >= 6:
            break
    peaks.sort()
    c = peaks[min(pick, len(peaks) - 1)] if peaks else len(v) // 2
    return max(0, c - int(before * fps)), min(len(A), c + int(after * fps))


def rise_window(A: np.ndarray, fps: int = 120) -> tuple[int, int]:
    """Get-up: from just before the pelvis starts to rise until the actor is standing."""
    z = smooth(A[:, JOINTS.index("pelvis"), 2:3], 6)[:, 0]
    lo, hi = float(np.percentile(z, 5)), float(np.percentile(z, 97))
    start = int(np.argmax(z > lo + 0.12 * (hi - lo)))
    end = start + int(np.argmax(z[start:] > lo + 0.95 * (hi - lo)))
    return max(0, start - int(1.0 * fps)), min(len(A), end + int(0.35 * fps))


# (name, trial, kind, options)
# walk / run are Meshy GLB captures now (tools/import_glb_walk.py); the CMU versions are kept as backups.
CLIPS = (
    ("walk_cmu_backup", "35_01", "gait", {}),
    ("run_cmu_backup", "35_17", "gait", {"search": (0.2, 0.8)}),
    ("hurt_walk", "91_26", "gait", {}),
    ("limp_walk", "91_24", "gait", {}),
    ("drunk_walk", "91_09", "gait", {"search": (0.3, 0.7)}),
    ("getup_back", "140_08", "rise", {}),
    ("getup_front", "140_01", "rise", {}),
    ("punch", "143_23", "peak", {"joint": "haR", "pick": 1}),
    ("kick", "143_24", "peak", {"joint": "anR", "pick": 1, "before": 0.6, "after": 0.8}),
    ("guard", "76_04", "slice", {"range": (0.30, 0.70)}),
    ("climb", "143_37", "slice", {"range": (0.25, 0.55)}),
    # WRC6.3: walk styles (upper-body swagger per archetype), a tired jog, taunts and selling walks
    ("heavy_walk", "17_09", "gait", {"auto": True}),
    ("macho_walk", "91_33", "gait", {"auto": True}),
    ("angry_walk", "17_01", "gait", {"auto": True}),
    ("cool_walk", "91_23", "gait", {"auto": True}),
    ("jog", "16_35", "gait", {"auto": True, "min_speed": 60.0, "dur": (0.5, 1.0)}),
    ("taunt_flex", "79_94", "act", {"range": (0.17, 0.90)}),
    ("taunt_cheer", "79_69", "act", {"range": (0.06, 0.86)}),
    ("taunt_jaw", "18_10", "act", {"range": (0.79, 0.93)}),
    ("taunt_upset", "79_74", "act", {"range": (0.17, 0.90)}),
    ("taunt_wave", "141_16", "act", {"range": (0.0, 0.85)}),
    ("drag_leg_walk", "91_25", "gait", {"auto": True, "min_speed": 8.0}),
    ("achey_walk", "91_21", "gait", {"auto": True, "min_speed": 8.0}),
    ("stumble_walk", "104_13", "gait", {"auto": True}),
    ("limp_r_walk", "77_19", "gait", {"auto": True, "min_speed": 8.0}),
    # WRC27: bumps (standing to flat on the back) and more ways up (seconds in the trial)
    ("bump_pulled", "90_18", "cut", {"t": (0.62, 1.42)}),
    ("bump_slip", "90_17", "cut", {"t": (2.86, 3.72)}),
    ("rise_back", "140_09", "cut", {"t": (2.20, 4.75)}),
    ("rise_side_l", "140_03", "cut", {"t": (3.40, 5.95)}),
    ("rise_side_r", "140_04", "cut", {"t": (4.20, 6.90)}),
    ("rise_knees", "139_18", "cut", {"t": (1.45, 4.85)}),
    ("rise_front_quick", "139_16", "cut", {"t": (1.35, 3.80)}),
    ("rise_front_slow", "139_17", "cut", {"t": (1.40, 5.10)}),
    ("rise_front", "140_02", "cut", {"t": (1.40, 5.25)}),
)


def build(only=None) -> dict:
    lengths = figure_lengths()
    out: dict[str, np.ndarray] = {}
    meta = {}
    for name, trial, kind, opt in CLIPS:
        if only and name not in only:
            continue
        A = body_frame(load_trial(trial))
        if kind == "gait":
            if opt.get("auto"):
                a, b = best_cycle(A, min_speed=opt.get("min_speed", 12.0), dur=opt.get("dur", (0.8, 2.0)),
                                  search=opt.get("search", (0.0, 1.0)))
            else:
                a, b = gait_cycle(A, opt.get("search", (0.25, 0.75)))
            ip = JOINTS.index("pelvis")
            stride = float(np.linalg.norm(A[b, ip, :2] - A[a, ip, :2]))
            seg = body_frame(A[a:b + 1].copy(), 0)
            seg = strip_root(seg)
            seg = make_loop(seg[:-1], 12)
            loop = True
        elif kind == "rise":
            a, b = rise_window(A)
            seg = strip_root(A[a:b].copy())
            stride, loop = 0.0, False
        elif kind == "cut":
            a, b = (int(v * 120) for v in opt["t"])
            seg = unturn(A, a, b)
            stride, loop = 0.0, False
        elif kind == "peak":
            a, b = peak_window(A, opt["joint"], opt.get("before", 0.55), opt.get("after", 0.65), pick=opt.get("pick", 0))
            seg = strip_root(body_frame(A, a)[a:b].copy())
            stride, loop = 0.0, False
        elif kind == "act":
            # a one-shot performance (taunt): body frame at its start, root travel removed, the tail
            # cross-faded into the head so it can also loop (a celebration)
            r0, r1 = opt["range"]
            a, b = int(len(A) * r0), int(len(A) * r1)
            seg = make_loop(strip_root(body_frame(A, a)[a:b].copy()), 36)
            stride, loop = 0.0, False
        else:
            r0, r1 = opt["range"]
            a, b = int(len(A) * r0), int(len(A) * r1)
            seg = make_loop(strip_root(body_frame(A, a)[a:b].copy()), 30)
            stride, loop = 0.0, True
        seg = smooth(seg, 1)
        seg = ground(retarget(seg, lengths))
        seg = seg[::4].astype(np.float32)                 # 120 -> 30 fps
        out[name] = seg
        meta[name] = {"trial": trial, "frames": int(len(seg)), "fps": 30, "loop": loop,
                      "stride_in": round(stride, 2), "src_range": [int(a), int(b)]}
        print(f"  {name:12s} {trial:7s} {len(seg):4d} frames  loop={loop}  stride={stride:.1f} in")
    out["_meta"] = np.array(json.dumps(meta))
    out["_joints"] = np.array(JOINTS)
    return out


# WRC27: how a boxer's and a kicker's body goes with the blow, as curves on the strikes' own channels
TRUNK_FPS, TRUNK_BEFORE, TRUNK_AFTER = 60, 0.45, 0.65          # s around full extension
TRUNK_CHANNELS = ("pelvis_yaw", "chest_yaw", "torso_lean", "torso_roll", "com_dx", "com_dy", "com_dz")
_BOX = ("14_01", "14_02", "14_03")
TRUNK_SETS = {   # name: (trials, end joint, root joint, reach share from, to, least speed in/s)
    "straight": (_BOX, "haR", "shR", 0.94, 1.01, 150.0), "jab": (_BOX, "haL", "shL", 0.95, 1.01, 150.0),
    "hook": (_BOX, "haR", "shR", 0.80, 0.90, 150.0),
    "front_kick": (("144_05", "144_06", "141_14"), "anR", "hipR", 0.90, 1.01, 170.0),
}


def build_trunks() -> dict:
    """The median body motion of every take of a blow, from the guard 0.4 s before it lands."""
    I = JOINTS.index

    def yaw(A, l, r):
        d = A[:, I(r), :2] - A[:, I(l), :2]
        return np.degrees(np.unwrap(np.arctan2(d[:, 1], d[:, 0])))
    trials: dict = {}
    out = {}
    for name, (codes, end, root, lo, hi, vmin) in TRUNK_SETS.items():
        takes = []
        for code in codes:
            if code not in trials:
                trials[code] = smooth(load_trial(code), 2)
            A = trials[code]
            reach = np.linalg.norm(A[:, I(end)] - A[:, I(root)], axis=1)
            v = np.linalg.norm(np.gradient(A[:, I(end)] - A[:, 0], axis=0), axis=1) * 120
            used: list[int] = []
            for i in np.argsort(-v):
                if v[i] < vmin:
                    break
                if any(abs(i - p) < 90 for p in used):
                    continue
                used.append(int(i))
                c = int(i + np.argmax(reach[i:i + 20]))
                if not lo <= reach[c] / reach.max() <= hi or c < 70 or c + 80 >= len(A):
                    continue
                if end.startswith("an") and A[c, I(end), 2] - A[:, :, 2].min() < 22.0:
                    continue                                    # a step, not a kick
                f = A[c, I(end), :2] - A[c, 0, :2]
                f = f / np.linalg.norm(f)
                rt = np.array((f[1], -f[0]))
                up, p = A[:, I("neck")] - A[:, 0], A[:, 0]
                ch = np.stack((yaw(A, "hipL", "hipR"), yaw(A, "shL", "shR"),
                               np.degrees(np.arctan2(up[:, :2] @ f, up[:, 2])),
                               np.degrees(np.arctan2(up[:, :2] @ rt, up[:, 2])),
                               p[:, :2] @ rt, p[:, :2] @ f, p[:, 2]), 1)
                takes.append((ch - ch[c - 48])[c - int(TRUNK_BEFORE * 120):c + int(TRUNK_AFTER * 120):2])
        out[name] = smooth(np.median(np.array(takes), axis=0), 1).astype(np.float32)
        print(f"  {name:12s} {len(takes):3d} takes")
    return out


def main(argv=None) -> int:
    """Merge into the existing clip file: clips not rebuilt (the Meshy walk / run) are kept.
    By default only clips missing from the file are built; --all rebuilds every CMU clip,
    or name clips to rebuild just those."""
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--trunks", action="store_true", help="rebuild the strikes' body curves instead")
    args = ap.parse_args(argv)
    if args.trunks:
        np.savez_compressed(TRUNKS, _channels=np.array(TRUNK_CHANNELS), _t0=-TRUNK_BEFORE, _fps=TRUNK_FPS, **build_trunks())
        print("wrote", TRUNKS)
        return 0
    old: dict = {}
    old_meta: dict = {}
    if OUT.exists():
        d = np.load(OUT, allow_pickle=False)
        old_meta = json.loads(str(d["_meta"]))
        old = {k: d[k] for k in old_meta}
    if args.all:
        only = None
    elif args.names:
        only = set(args.names)
    else:
        only = {c[0] for c in CLIPS if c[0] not in old}
        if not only:
            print("nothing to build (pass names or --all)")
            return 0
    data = build(only)
    meta = dict(old_meta)
    meta.update(json.loads(str(data.pop("_meta"))))
    joints = data.pop("_joints")
    merged = {k: old[k] for k in old_meta}
    merged.update(data)
    merged["_meta"] = np.array(json.dumps(meta))
    merged["_joints"] = joints
    OUT.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT, **merged)
    trials = sorted({m["trial"] for m in meta.values() if "trial" in m} | {t for s in TRUNK_SETS.values() for t in s[0]})
    (OUT.parent / "CREDITS.txt").write_text(
        "Motion capture: the data used in this project was obtained from mocap.cs.cmu.edu.\n"
        "The database was created with funding from NSF EIA-0196217.\n"
        "Trials: " + ", ".join(trials) + "\n"
        "BVH conversion of the WRC27 trials: B. Hahne, cgspeed.com.\n", encoding="utf-8")
    print("wrote", OUT, f"({len(meta)} clips)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
