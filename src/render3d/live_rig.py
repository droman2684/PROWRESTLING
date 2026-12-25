"""Live (real-time) drawing of a rigged image-to-3D character in the game renderer.

Phase-0 test against the pre-rendered sprites (tools/blender3d/render_sprites_rig.py): the same
model, skin weights, scale and retarget (game figure joints -> the model's Mixamo bones), drawn
with GPU linear-blend skinning, base-colour texture and the sprite renderer's three camera-fixed
lights. Because it is live, poses can be interpolated between key frames and layered (breathing,
head turns) without rendering more frames.

Data: build/live/<legend>.npz + <legend>_tex0.png from tools/blender3d/export_live_rig.py.
"""
from __future__ import annotations

import json
import math
import threading
import os
from pathlib import Path

if os.environ.get("FPSPW_PURE_2D") == "1":
    moderngl = None
else:
    try:
        import moderngl
    except ImportError:
        moderngl = None
import numpy as np

from render3d.fastmath import cols, vlen

try:
    from app_paths import get_resource_root
    ROOT = Path(get_resource_root())
except Exception:
    ROOT = Path(__file__).resolve().parents[2]
LIVE_DIR = ROOT / "build" / "live"
LIVE_CACHE_DIR = LIVE_DIR / "cache"
SPRITE_DIR = ROOT / "build" / "sprites"
_RIG_CACHE: dict[str, "LiveRig"] = {}
_MESH_LOCK = threading.Lock()
_DERIVED_CACHE_VER = 1


_ROW_W = np.array((0.0, 0.0, 0.0, 1.0))
ALIASES: dict[str, str] = {}   # WRC13.3: created wrestler id -> the legend rig they wear


def tex_path(legend: str) -> Path:
    """The rig's texture: <legend>_tex0.png (dev tree) or the release build's JPEG (WRC14.4)."""
    png = LIVE_DIR / f"{legend}_tex0.png"
    if png.exists():
        return png
    jpg = LIVE_DIR / f"{legend}_tex0.jpg"
    return jpg if jpg.exists() else png


def surf_path(legend: str) -> Path | None:
    """WRC43: the rig's surface detail (tools/extract_skin_maps.py), or None (three men have no source model)."""
    p = LIVE_DIR / f"{ALIASES.get(legend, legend)}_surf.png"
    return p if p.exists() else None


def get_live_rig(legend: str) -> "LiveRig":
    """Return a shared CPU-side LiveRig instance (avoids reloading .npz + masks multiple times).
    A created wrestler's id gives the rig of the legend they are built on."""
    legend = ALIASES.get(legend, legend)
    rig = _RIG_CACHE.get(legend)
    if rig is None:
        rig = _RIG_CACHE[legend] = LiveRig(legend)
    return rig


def _attire_texture(legend: str):
    """The texture a wrestler wears: the rig's own, or (created wrestlers, attire edits) the rig's
    recoloured to their primary + optional two-tone trim colours, cached in build/live/cache."""
    import pygame
    from render3d import attire
    base = ALIASES.get(legend, legend)
    src = tex_path(base)
    rgb, trim = attire.attire_pair_of(legend)
    if rgb is None and trim is None:
        return pygame.image.load(str(src))
    p_tag = f"{rgb[0]}_{rgb[1]}_{rgb[2]}" if rgb is not None else "orig"
    t_tag = f"_t{trim[0]}_{trim[1]}_{trim[2]}" if trim is not None else ""
    cpath = LIVE_CACHE_DIR / f"attire_{base}_{p_tag}{t_tag}_v2.png"
    try:
        if cpath.exists() and cpath.stat().st_mtime_ns >= src.stat().st_mtime_ns:
            return pygame.image.load(str(cpath))
    except Exception:
        pass
    surf = attire.recolor_surface(pygame.image.load(str(src)), rgb, trim_rgb=trim)
    try:
        LIVE_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        pygame.image.save(surf, str(cpath))
    except Exception:
        pass
    return surf

HEAD_AO_KEEP = 0.45
TASSEL_MIN_VERTS = 120          # per arm, before arm-skinned vivid points count as tassels
MAX_JOINT_DEG_PER_S = 3600.0    # 60 deg a frame: real fast motion (a hook ~45) passes, a joint flipping (100-180) is caught
MAX_NECK_DEG_PER_S = 540.0      # 9 deg a frame: crisp hit snaps pass, instant 1-frame neck teleports are damped


def _quat(R):
    t = R[0, 0] + R[1, 1] + R[2, 2]
    if t > 0:
        k = math.sqrt(t + 1.0) * 2
        q = np.array((0.25 * k, (R[2, 1] - R[1, 2]) / k, (R[0, 2] - R[2, 0]) / k, (R[1, 0] - R[0, 1]) / k))
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        k = math.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2
        q = np.array(((R[2, 1] - R[1, 2]) / k, 0.25 * k, (R[0, 1] + R[1, 0]) / k, (R[0, 2] + R[2, 0]) / k))
    elif R[1, 1] > R[2, 2]:
        k = math.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2
        q = np.array(((R[0, 2] - R[2, 0]) / k, (R[0, 1] + R[1, 0]) / k, 0.25 * k, (R[1, 2] + R[2, 1]) / k))
    else:
        k = math.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2
        q = np.array(((R[1, 0] - R[0, 1]) / k, (R[0, 2] + R[2, 0]) / k, (R[1, 2] + R[2, 1]) / k, 0.25 * k))
    return q / np.linalg.norm(q)


def _mat(q):
    w, x, y, z = q
    return np.array(((1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
                     (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
                     (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y))))


def _limit_rot(prev, cur, max_rad):
    """cur, turned at most max_rad away from prev (slerp)."""
    qa, qb = _quat(prev), _quat(cur)
    d = float(np.dot(qa, qb))
    if d < 0.0:
        qb, d = -qb, -d
    ang = 2.0 * math.acos(min(1.0, d))
    if ang <= max_rad or ang < 1e-6:
        return cur
    k = max_rad / ang
    om = math.acos(min(1.0, d))
    q = (math.sin((1 - k) * om) * qa + math.sin(k * om) * qb) / math.sin(om)
    return _mat(q / np.linalg.norm(q))


CHILD_LIMBS = {"LeftForeArm", "RightForeArm", "LeftHand", "RightHand", "LeftLeg", "RightLeg",
               "LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase"}
# Anatomy: feet, hands and heads are scaled (about the ankle / wrist / neck joint) toward typical adult
# male proportions of the wrestler's height. Image-to-3D models come out with oversized boots, hands
# and heads in varying amounts; this evens them out. (fraction of height, typical; clamp on the scale)
ANATOMY_TARGET = {"foot": 0.152, "foot_w": 0.055 * 1.08, "hand": 0.108, "head": 0.130 * 1.08}
# (feet: boots allowed a little extra width; head: slightly heroic)
ANATOMY_CLAMP = (0.80, 1.20)
ANKLE_POINT = 55.0               # degrees the foot may point past its rest angle to the shin
ANKLE_FLEX = 32.0                # ... and flex up toward the shin (a boot stops it there)
# Leg joints as a human's (leg-realism pass): the knee is a hinge, so the thigh turns about its own axis
# to square its hinge to the bend (that turn is the hip's rotation, capped here); the shin turns a little
# toward the foot (tibial rotation, more with the knee bent); the rest of the foot's heading is the ankle's.
HIP_ROT_MAX = 40.0               # degrees the knee may face away from the hips' front (internal / external)
TIBIA_ROT_MAX = 30.0             # shin twist against the thigh with the knee bent (about 10 when straight)
HIP_FLEX_MAX = 121.0             # thigh forward of the hips with the knee bent (a high knee / kick chamber)
HIP_FLEX_MAT = 131.0             # WRC49: ... pressed there by his own weight: sitting, kneeling over a boot, a deep squat
HIP_FLEX_STRAIGHT = 100.0        # ... with the knee straight: the hamstrings stop a straight-leg kick here
HIP_EXT_PLANTED = 30.0           # more extension allowed for a foot on the mat (a run's push-off)
HIP_EXT_MAX = 40.0               # thigh behind the hips (a run's push-off: ~30, plus the rig's pelvis tilt)
HIP_ABD_MAX = 50.0               # leg out to the side
HIP_ADD_MAX = 25.0               # leg across the body
FEET_GAP_K = 0.45                # ankles kept this many hip widths apart side to side (feet never cross)
CLEAR_MOST_IN = 9.0              # WRC35: the most a walking man's boot is moved aside for that
# what a man does on his feet, one pose easing into the next (WRC42.1: the referee's standing too; without it a boot
# he had crossed over jumped to its own side in one frame as he stopped)
STEP_EASED = ("walk", "backpedal", "stance", "run", "ring:rope_brace", "ring:cross", "ref:stand", "ref:break", "ref:warn", "ref:out")
CLEAR_W = 16.0                   # ... and how fast it comes on (1 / s)
KNEE_TURN_RATE = 9.0             # WRC35: radians a second: how fast a knee swings to a new direction, on his feet
FOOT_TURN_MAX = 18.0             # foot turned in / out at the ankle, past the shin's own front
ARM_ROT_MAX = 80.0                # WRC24: upper arm turned about its axis (shoulder internal / external rotation)
ARM_ROT_MAT = 160.0               # WRC49: ... on the mat, which holds an arm by his head: the elbow stays down on it
ARM_SKIN_MAT = 92.0               # ... and the skin turns this far with it (a shoulder: 95)
ARM_ROT_HIGH = 30.0               # ... with the arm straight overhead: more wrings the skin of the armpit
ARM_ROT_BENT = (6.0, 30.0)       # degrees of elbow bend over which the hinge comes to matter (none when straight)
MAT_JOINT_DEG_PER_S = 900.0       # WRC49: a man getting up moves no joint faster than this
MAT_SETTLE_RATE = 60.0            # WRC49: in/s, how fast a man's height over the mat may change
MAT_HAND_RATE = 1.5               # ... and, times that, how fast a hand is moved off where his arm puts it
KNEE_REST_IN = 4.2                # ... a wrist over the knee its hand rests on
MAT_BEND = math.radians(70.0)     # WRC49: the mat bends an arm or a wrist that comes down on it this far
ANKLE_GIVE = math.radians(12.0)   # WRC49: ... an ankle only this far; then the leg lifts the boot
PALM_TURN = math.radians(80.0)    # WRC49: a forearm turns this far to lay its palm down
WRIST_BEND = math.radians(78.0)
_AIMED = [0]
_PAIRED = [0]                    # > 0 while a paired move or an aimed kick is posed: its legs are authored
                                 # to a contact point on the other body, so the hip range cap leaves them be


class paired_pose:
    """Context: legs posed inside it skip the hip range cap (paired moves and aimed kicks keep their
    authored contact)."""

    def __enter__(self):
        _PAIRED[0] += 1

    def __exit__(self, *exc):
        _PAIRED[0] -= 1
        return False


class aimed_kick(paired_pose):
    """Context for an aimed strike with the leg: as paired_pose, and the boot is never moved off its
    path to spare the hip's twist."""

    def __enter__(self):
        super().__enter__()
        _AIMED[0] += 1

    def __exit__(self, *exc):
        _AIMED[0] -= 1
        return super().__exit__(*exc)


_HIP_CAP = [1.0]                 # WRC25.3: how much of the hip range cap applies (coming out of a kick)


class hip_cap:
    """Context: the hip range cap at weight `k` (0 = off, 1 = whole)."""

    def __init__(self, k: float):
        self.k = float(k)

    def __enter__(self):
        self.was, _HIP_CAP[0] = _HIP_CAP[0], self.k * self.k * (3.0 - 2.0 * self.k)

    def __exit__(self, *exc):
        _HIP_CAP[0] = self.was
        return False


AUTO_LEG_IK = True               # every pose places the model's feet through leg IK (not bone angles)
STANCE_UPRIGHT_DEG = 11.0       # live stance: less forward lean than the baked crouch

STANCE_GUARD = 0.85              # live stance: hands in a relaxed fighter's guard (0 = the clip's arms)


def guard_pose(j: dict, k: float = 1.0) -> None:
    """Arms into a grounded pro-wrestling ready stance (WWF Attitude style): hands up in front of
    the upper chest/sternum (lead left hand slightly forward, right hand cocked at chest/rib height),
    elbows comfortably bent and out — ready to strike or lock up without looking like a tight boxer."""
    hd = j["head"]
    tg = {"haL": (hd[0] - 4.4, hd[1] + 9.2, hd[2] - 10.2), "haR": (hd[0] + 4.8, hd[1] + 5.8, hd[2] - 11.4)}
    for side, sx in (("L", -1.0), ("R", 1.0)):
        sh = j["sh" + side]
        tg["el" + side] = (sh[0] + sx * 2.2, sh[1] + 3.6, sh[2] - 10.6)
    for n, t in tg.items():
        p = j[n]
        j[n] = [p[i] + (t[i] - p[i]) * k for i in range(3)]


TORSO = {
    "Hips": ("pelvis", "belly", "hipL", "hipR"),
    "Spine": ("pelvis", "chest", "hipL", "hipR"),
    "Spine1": ("belly", "chest", "shL", "shR"),
    "Spine2": ("chest", "neck", "shL", "shR"),
    "Neck": ("neck", "head", "shL", "shR"),
    "Head": ("neck", "head", "shL", "shR"),
}
LIMB = {
    "LeftArm": ("shL", "elL"), "LeftForeArm": ("elL", "haL"), "LeftHand": ("elL", "haL"),
    "RightArm": ("shR", "elR"), "RightForeArm": ("elR", "haR"), "RightHand": ("elR", "haR"),
    "LeftUpLeg": ("hipL", "knL"), "LeftLeg": ("knL", "anL"), "LeftFoot": ("anL", "toL"), "LeftToeBase": ("anL", "toL"),
    "RightUpLeg": ("hipR", "knR"), "RightLeg": ("knR", "anR"), "RightFoot": ("anR", "toR"), "RightToeBase": ("anR", "toR"),
}
SHOULDERS = {"LeftShoulder": "shL", "RightShoulder": "shR"}


def _xyz(v):
    """The three numbers of a vector (WRC40: three times faster than float(v[0]), float(v[1]), float(v[2]))."""
    return v.tolist() if type(v) is _ND and v.shape == _V3 else (float(v[0]), float(v[1]), float(v[2]))


_ND, _V3 = np.ndarray, (3,)


def _unit(v):
    x, y, z = _xyz(v)
    n = math.sqrt(x * x + y * y + z * z)
    return np.array((x / n, y / n, z / n)) if n > 1e-9 else np.array((x, y, z))


# (plain arithmetic for 3-vectors: numpy's per-call overhead on tiny arrays was most of the posing time)
def _frame(up, right):
    ux, uy, uz = _xyz(up)
    n = math.sqrt(ux * ux + uy * uy + uz * uz) or 1.0
    ux, uy, uz = ux / n, uy / n, uz / n
    rx, ry, rz = _xyz(right)
    d = rx * ux + ry * uy + rz * uz
    xx, xy, xz = rx - ux * d, ry - uy * d, rz - uz * d
    m = math.sqrt(xx * xx + xy * xy + xz * xz)
    if m > 1e-6:
        xx, xy, xz = xx / m, xy / m, xz / m
    else:
        xx, xy, xz = 1.0, 0.0, 0.0
    zx, zy, zz = xy * uz - xz * uy, xz * ux - xx * uz, xx * uy - xy * ux
    return np.array(((xx, ux, zx), (xy, uy, zy), (xz, uz, zz)))


def _norm(v) -> float:
    """Length of a 3-vector (np.linalg.norm costs several times more on single vectors)."""
    x, y, z = _xyz(v)
    return math.sqrt(x * x + y * y + z * z)


def _cross(a, b) -> np.ndarray:
    """Cross product of two 3-vectors (np.cross costs ~10x more on single vectors)."""
    a0, a1, a2 = _xyz(a)
    b0, b1, b2 = _xyz(b)
    return np.array((a1 * b2 - a2 * b1, a2 * b0 - a0 * b2, a0 * b1 - a1 * b0))


def _spin(axis, a: float) -> np.ndarray:
    """A turn by `a` radians about the unit vector `axis`."""
    x, y, z = _xyz(axis)
    c, s = math.cos(a), math.sin(a)
    o = 1.0 - c
    return np.array(((c + x * x * o, x * y * o - z * s, x * z * o + y * s),
                     (y * x * o + z * s, c + y * y * o, y * z * o - x * s),
                     (z * x * o - y * s, z * y * o + x * s, c + z * z * o)))


def _rot_between(a, b):
    """Shortest rotation taking direction a onto b (mathutils rotation_difference)."""
    ax, ay, az = _xyz(a)
    bx, by, bz = _xyz(b)
    na = math.sqrt(ax * ax + ay * ay + az * az) or 1.0
    nb = math.sqrt(bx * bx + by * by + bz * bz) or 1.0
    ax, ay, az, bx, by, bz = ax / na, ay / na, az / na, bx / nb, by / nb, bz / nb
    vx, vy, vz = ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx
    c = ax * bx + ay * by + az * bz
    if c < -0.999999:
        axis = _unit(np.cross((ax, ay, az), (1.0, 0.0, 0.0)) if abs(ax) < 0.9 else np.cross((ax, ay, az), (0.0, 1.0, 0.0)))
        return 2.0 * np.outer(axis, axis) - np.eye(3)
    k = 1.0 / (1.0 + c)
    # I + [v]x + [v]x^2 * k
    return np.array(((1.0 - (vy * vy + vz * vz) * k, -vz + vx * vy * k, vy + vx * vz * k),
                     (vz + vx * vy * k, 1.0 - (vx * vx + vz * vz) * k, -vx + vy * vz * k),
                     (-vy + vx * vz * k, vx + vy * vz * k, 1.0 - (vx * vx + vy * vy) * k)))


GROUND_DROP_RATE = 40.0     # WRC6.4: in/s the grounding may lower the body
GROUND_SNAP_IN = 10.0       # a bigger change (lying down, a lift) still lands at once

FLANK_FREE = 0.8            # how far the ribs below the armpit let go of the upper arm (0: as bound)


class LiveRig:
    """One character: skeleton retarget + skinning data (CPU side)."""

    def __init__(self, legend: str):
        d = np.load(LIVE_DIR / f"{legend}.npz")
        self.legend = legend
        self.pos, self.nrm, self.uv = d["pos"], d["nrm"], d["uv"]
        self.bi, self.bw = d["bi"], d["bw"]          # the ribs are freed below, once the masks are made
        self.ao = d["ao"] if "ao" in d.files else np.ones(len(self.pos), np.float32)
        self.names = [str(n) for n in d["names"]]
        self.parents = d["parents"]
        self.rest = d["rest"]
        self.A = d["arm_world"]
        self.Ainv = np.linalg.inv(self.A)
        self.idx = {n: i for i, n in enumerate(self.names)}
        self.rest_inv = np.linalg.inv(self.rest)
        kids = {i: [] for i in range(len(self.names))}
        for i, p in enumerate(self.parents):
            if p >= 0:
                kids[int(p)].append(i)
        order, stack = [], [self.idx["Hips"]]
        while stack:
            b = stack.pop(0)
            order.append(b)
            stack[0:0] = kids[b]
        self.order = order
        poses = json.loads((SPRITE_DIR / f"{legend}_poses.json").read_text(encoding="utf-8"))
        self.clips = poses["joints"]
        self.noground = set(poses.get("noground", []))
        self.fig_pelvis_z = float(poses["fig_pelvis_z"])
        self.height = float(np.ptp(self.pos[:, 2]))                      # inches, feet to crown
        self.anatomy = self._anatomy_scales()
        self._sub = np.arange(0, len(self.pos), 47)

        # Load or compute & cache expensive per-vertex masks (ao, hair/tassel dangle, boot subsamples)
        npz_path = LIVE_DIR / f"{legend}.npz"
        npz_stat = npz_path.stat()
        src_sig = np.array([_DERIVED_CACHE_VER, int(npz_stat.st_mtime_ns), int(npz_stat.st_size)], dtype=np.int64)
        cache_path = LIVE_CACHE_DIR / f"{legend}_derived_v{_DERIVED_CACHE_VER}.npz"
        loaded_cache = False
        if cache_path.exists():
            try:
                cd = np.load(cache_path)
                if "sig" in cd.files and np.array_equal(cd["sig"], src_sig):
                    self.ao = cd["ao"]
                    self.dangle = cd["dangle"]
                    self.dangle_ch = cd["dangle_ch"]
                    self._foot_sub = {}
                    for side in ("L", "R"):
                        k_fs = f"foot_sub_{side}"
                        if k_fs in cd.files and len(cd[k_fs]) > 0:
                            self._foot_sub[side] = cd[k_fs]
                    loaded_cache = True
            except Exception:
                loaded_cache = False

        if not loaded_cache:
            # Baked occlusion inside thick hair meshes comes out near black (Warrior's hair read much
            # darker than his sprite): on the head and neck keep only 45 % of it.
            hn = [self.idx[n] for n in ("Head", "Neck", "HeadTop_End") if n in self.idx]
            wh = np.zeros(len(self.pos))
            for k in range(4):
                wh += np.where(np.isin(self.bi[:, k], hn), self.bw[:, k], 0.0)
            self.ao = np.where(wh > 0.5, 1.0 - (1.0 - self.ao) * HEAD_AO_KEEP, self.ao).astype(np.float32)
            hair = self._hair_mask()
            tas, tch = self._tassel_mask()
            self.dangle = np.maximum(hair, tas).astype(np.float32)
            self.dangle_ch = np.where(tas > hair, tch, 0).astype(np.float32)   # 0 hair, 1 left arm, 2 right arm
            self._foot_sub = {}
            for side, pre in (("L", "Left"), ("R", "Right")):
                fids = [self.idx[nm] for nm in (pre + "Foot", pre + "ToeBase") if nm in self.idx]
                if fids:
                    fw = np.zeros(len(self.pos))
                    for k in range(4):
                        fw += np.where(np.isin(self.bi[:, k], fids), self.bw[:, k], 0.0)
                    fidx = np.nonzero(fw >= 0.45)[0]
                    if len(fidx) > 0:
                        step = max(1, len(fidx) // 96)
                        self._foot_sub[side] = fidx[::step]
            try:
                LIVE_CACHE_DIR.mkdir(parents=True, exist_ok=True)
                np.savez(
                    cache_path,
                    sig=src_sig,
                    ao=self.ao,
                    dangle=self.dangle,
                    dangle_ch=self.dangle_ch,
                    foot_sub_L=self._foot_sub.get("L", np.empty(0, dtype=np.int64)),
                    foot_sub_R=self._foot_sub.get("R", np.empty(0, dtype=np.int64)),
                )
            except Exception:
                pass
        self.bi, self.bw = self._free_flanks()
        self._drawn = None

    def _free_flanks(self) -> tuple[np.ndarray, np.ndarray]:
        """(bones, weights) with the ribs let go of the upper arm. The models were bound with the arms down,
        so the flank below the armpit followed the arm by a third to a half and was hauled out with it (all
        of it in places: Earthquake had a slab of ribs on each arm). That share goes to the vertex's other
        bones, or the chest when it has none. Skin that is the arm's by weight and by place keeps it."""
        w, bi = self.bw.astype(np.float64), self.bi.copy()
        k_h = self.height / 72.0
        rows = np.arange(len(w))

        def ramp(a, b, x):
            t = np.clip((x - a) / (b - a), 0.0, 1.0)
            return t * t * (3.0 - 2.0 * t)
        for side in ("Left", "Right"):
            if side + "Arm" not in self.idx or side + "ForeArm" not in self.idx or "Spine2" not in self.idx:
                continue
            sh, el = ((self.A @ self.rest[self.idx[side + n]])[:3, 3] for n in ("Arm", "ForeArm"))
            m = bi == self.idx[side + "Arm"]
            arm = np.where(m, w, 0.0).sum(1)
            # how far each point lies from the arm's line toward the trunk, against the arm's outer half
            d = (el - sh) / max(1e-6, float(np.linalg.norm(el - sh)))
            rel = self.pos - sh
            t = rel @ d
            inward = -(rel - np.outer(t, d))[:, 0] * np.sign(sh[0])
            mine = (arm > 0.6) & (t > 2.0) & (t < float(np.linalg.norm(el - sh)))
            half = float(np.percentile(-inward[mine], 95)) if mine.sum() > 10 else 2.5
            ribs = ramp(half + 0.8 * k_h, half + 2.0 * k_h, inward)
            flank = FLANK_FREE * ramp(-0.5 * k_h, 3.0 * k_h, sh[2] - self.pos[:, 2]) * (1.0 - ramp(0.45, 0.95, arm))
            lost = arm * np.maximum(flank, ribs)
            rest = np.where(m, 0.0, w)
            t_rest = rest.sum(1)
            w = np.where(m, w * (1.0 - np.maximum(flank, ribs))[:, None], w)
            has = t_rest > 0.02
            w += np.where(has[:, None], rest / np.maximum(t_rest, 1e-6)[:, None] * lost[:, None], 0.0)
            lone = ~has & (lost > 0.0)                    # nothing but the arm: the chest takes it
            slot = np.argmin(np.where(m, 9.0, w), 1)
            free = lone & ~m[rows, slot]
            bi[rows[free], slot[free]] = self.idx["Spine2"]
            w[rows[free], slot[free]] += lost[free]
        return bi, (w / np.maximum(w.sum(1, keepdims=True), 1e-6)).astype(np.float32)

    def linear_skin(self) -> np.ndarray:
        """0..1 per vertex: skin shared by the upper arm and the trunk (armpit, side of the back, chest edge).
        Dual quaternions carry it round the shoulder on an arc, so with the arms overhead the flanks
        ballooned out like a parachute. Linear blending takes the straight way from rib to arm: the
        V of a raised arm. The elbow and wrist keep dual quaternions."""
        def share(names):
            ids = [self.idx[n] for n in names if n in self.idx]
            return np.where(np.isin(self.bi, ids), self.bw, 0.0).sum(1)
        arm = share(("LeftArm", "RightArm"))
        fore = share(("LeftForeArm", "RightForeArm", "LeftHand", "RightHand"))
        trunk = 1.0 - arm - fore
        return (np.clip((arm + fore) / 0.05, 0.0, 1.0)
                * np.maximum(np.clip(1.0 - fore / 0.10, 0.0, 1.0), np.clip(trunk / 0.05, 0.0, 1.0))).astype(np.float32)

    def _hair_mask(self) -> np.ndarray:
        """0..1 per vertex: hair hanging below and behind the skull (skinned to the head / neck).
        It swings on a spring driven by the head's motion (secondary motion; the models have no
        hair bones)."""
        R, A, idx = self.rest, self.A, self.idx
        if "Head" not in idx or "LeftArm" not in idx:
            return np.zeros(len(self.pos), np.float32)
        head = lambda n: (A @ R[idx[n]])[:3, 3]
        right = head("RightArm") - head("LeftArm")
        right[2] = 0.0
        right /= max(1e-6, float(np.linalg.norm(right)))
        fwd = np.cross(np.array((0.0, 0.0, 1.0)), right)
        ids = [idx[n] for n in ("Head", "Neck", "HeadTop_End") if n in idx]
        wh = np.zeros(len(self.pos))
        for k in range(4):
            wh += np.where(np.isin(self.bi[:, k], ids), self.bw[:, k], 0.0)
        rel = self.pos.astype(float) - head("Head")
        back = -(rel @ fwd)
        below = -rel[:, 2]
        m = np.clip(wh, 0, 1) * np.clip((back + 0.5) / 3.0, 0, 1) * np.clip((below + 2.0) / 6.0, 0, 1)
        return m.astype(np.float32)

    def _tassel_mask(self):
        """0..1 per vertex + arm channel: strands hanging off the arms (vivid pink / orange / yellow
        texture, skinned to an arm bone, standing off the bone line further than the arm's own
        surface) - Warrior's tassels. Models without any find nothing."""
        n = len(self.pos)
        m, ch = np.zeros(n, np.float32), np.zeros(n, np.int32)
        try:
            import pygame
            surf = pygame.image.load(str(tex_path(self.legend)))
        except Exception:
            return m, ch
        tw, th = surf.get_size()
        arr = pygame.surfarray.pixels3d(surf)
        u = np.clip((self.uv[:, 0] % 1.0) * (tw - 1), 0, tw - 1).astype(int)
        v = np.clip((1.0 - self.uv[:, 1] % 1.0) * (th - 1), 0, th - 1).astype(int)
        col = arr[u, v].astype(float) / 255.0
        del arr
        mx, mn = col.max(1), col.min(1)
        sat = (mx - mn) / np.maximum(1e-3, mx)
        r, g, b = col[:, 0], col[:, 1], col[:, 2]
        hue = np.degrees(np.arctan2(np.sqrt(3.0) * (g - b), 2.0 * r - g - b)) % 360.0
        vivid = (sat > 0.62) & (mx > 0.5) & (((hue > 290) & (hue < 345)) | ((hue > 14) & (hue < 42))
                                             | ((hue > 45) & (hue < 66)))
        R, A, idx = self.rest, self.A, self.idx
        head = lambda nm: (A @ R[idx[nm]])[:3, 3]
        pos = self.pos.astype(float)
        dom = self.bi[np.arange(n), np.argmax(self.bw, 1)]
        for side, a, bn in ((1, "LeftArm", "LeftForeArm"), (1, "LeftForeArm", "LeftHand"),
                            (2, "RightArm", "RightForeArm"), (2, "RightForeArm", "RightHand")):
            if a not in idx or bn not in idx:
                continue
            pa, pb = head(a), head(bn)
            seg = pb - pa
            L = float(np.linalg.norm(seg))
            d = seg / max(1e-6, L)
            tp = np.clip((pos - pa) @ d, 0.0, L)
            radial = np.linalg.norm(pos - (pa + np.outer(tp, d)), axis=1)
            mine = dom == idx[a]
            if mine.sum() < 10:
                continue
            r75 = float(np.percentile(radial[mine], 75))
            sel = mine & vivid & (radial > r75)
            m = np.where(sel, np.clip((radial - r75) / 1.2 + 0.4, 0.4, 1.0), m)
            ch = np.where(sel, side, ch)
        # real tassels are a big bunch on each arm (Warrior: 200+ points); a few stray vivid points near
        # the shoulder (a singlet strap, a wristband) are not
        for side in (1, 2):
            if int((ch == side).sum()) < TASSEL_MIN_VERTS:
                m = np.where(ch == side, 0.0, m)
                ch = np.where(ch == side, 0, ch)
        return m.astype(np.float32), ch

    def _dom(self, names, wmin=0.5):
        ids = [self.idx[n] for n in names if n in self.idx]
        w = np.zeros(len(self.pos))
        for k in range(4):
            w += np.where(np.isin(self.bi[:, k], ids), self.bw[:, k], 0.0)
        return w >= wmin

    def anatomy_measure(self) -> dict:
        """Rest-pose sizes in inches: foot length (heel to toe), hand length (wrist to fingertip),
        head height (chin to crown, approximated from the neck joint), and the height."""
        P = self.pos.astype(float)
        H = float(np.ptp(P[:, 2]))
        z0 = float(P[:, 2].min())
        head = lambda n: (self.A @ self.rest[self.idx[n]])[:3, 3]
        foot, foot_w, hand = [], [], []
        self._foot_axes = {}
        for pre in ("Left", "Right"):
            a = head(pre + "Foot")
            d = head(pre + "ToeBase") - a
            d[2] = 0.0
            d /= max(1e-6, float(np.linalg.norm(d)))
            across = np.array((-d[1], d[0], 0.0))
            self._foot_axes[pre] = (across, d)
            # the whole boot: every vertex below the ankle on this side (heels are often skinned to the shin)
            fp = P[(P[:, 2] < a[2]) & (np.sign(P[:, 0] - (head("Hips")[0])) == np.sign(a[0] - head("Hips")[0]))]
            if len(fp):
                foot.append(float(np.ptp(fp @ d)))
                foot_w.append(float(np.ptp(fp @ across)))
            hp = P[self._dom((pre + "Hand",))]
            hd = head(pre + "Hand") - head(pre + "ForeArm")
            hd /= max(1e-6, float(np.linalg.norm(hd)))
            if len(hp):
                hand.append(float(((hp - head(pre + "Hand")) @ hd).max()))
        return {"height": H, "foot": float(np.mean(foot)) if foot else 0.0,
                "foot_w": float(np.mean(foot_w)) if foot_w else 0.0,
                "hand": float(np.mean(hand)) if hand else 0.0,
                "head": float(P[:, 2].max() - head("Neck")[2]) * 0.86}

    def drawn_mesh(self) -> tuple[np.ndarray, np.ndarray]:
        """WRC44.1: what the GPU draws, (vertices, triangle corners): this mesh with rounder hands that close
        finger by finger (render3d.hands). Everything measured on the man still uses `pos`."""
        with _MESH_LOCK:
            if self._drawn is None:
                from render3d import hands
                self._drawn = hands.drawn(self, LIVE_CACHE_DIR, self.legend)
            return self._drawn

    def _anatomy_scales(self) -> list:
        """[(bone indices, pivot (rest world), scale)] for feet, hands and head."""
        if not all(n in self.idx for n in ("LeftFoot", "LeftHand", "Head", "Neck")):
            return []
        m = self.anatomy_measure()
        H = m["height"]
        lo, hi = ANATOMY_CLAMP
        sc = {k: max(lo, min(hi, ANATOMY_TARGET[k] * H / m[k])) if m[k] > 0 else 1.0 for k in ANATOMY_TARGET}
        self.anatomy_scale = sc
        head = lambda n: (self.A @ self.rest[self.idx[n]])[:3, 3]
        out = []
        for pre in ("Left", "Right"):
            across, along = self._foot_axes[pre]
            Rf = np.column_stack((across, along, (0.0, 0.0, 1.0)))
            from render3d import style
            fl, fh = style.get(self.legend, "foot_len"), style.get(self.legend, "foot_h")
            # length and width toward typical; a per-wrestler extra (style: foot_len / foot_h)
            k = Rf @ np.diag((sc["foot_w"] * fl, sc["foot"] * fl, fh)) @ Rf.T
            out.append(([self.idx[n] for n in (pre + "Foot", pre + "ToeBase") if n in self.idx], head(pre + "Foot"), k))
            out.append(([self.idx[pre + "Hand"]], head(pre + "Hand"), sc["hand"]))
        out.append(([self.idx[n] for n in ("Head", "HeadTop_End", "headfront") if n in self.idx], head("Head"), sc["head"]))
        return [(ids, piv, k if np.ndim(k) == 2 else np.eye(3) * k) for ids, piv, k in out
                if np.ndim(k) == 2 or abs(k - 1.0) > 0.01]

    def bone_world(self, name: str, skin: np.ndarray, M: np.ndarray) -> np.ndarray:
        b = self.idx[name]
        return (M @ skin[b] @ (self.A @ self.rest[b])[:, 3])[:3]

    def head_world(self, skin: np.ndarray, M: np.ndarray) -> np.ndarray:
        h = self.idx["Head"]
        return (M @ skin[h] @ (self.A @ self.rest[h])[:, 3])[:3]

    # ---- pose ----------------------------------------------------------------------------------
    def _look_rot(self, J, yaw: float, pitch: float) -> np.ndarray:
        """Armature-space rotation turning the head by (yaw, pitch) radians in figure space:
        pitch about the shoulder line (up positive), then yaw about the vertical."""
        right = np.array(J["shR"], float) - np.array(J["shL"], float)
        right[2] = 0.0
        right = _unit(right) if vlen(right) > 1e-6 else np.array((1.0, 0.0, 0.0))
        c, s = math.cos(pitch), math.sin(pitch)
        kx = np.array(((0, -right[2], right[1]), (right[2], 0, -right[0]), (-right[1], right[0], 0)))
        Rp = np.eye(3) + s * kx + (1.0 - c) * (kx @ kx)
        cy, sy = math.cos(yaw), math.sin(yaw)
        Ry = np.array(((cy, -sy, 0.0), (sy, cy, 0.0), (0.0, 0.0, 1.0)))
        Ar = self.A[:3, :3] / self._arm_scale
        return Ar.T @ (Ry @ Rp) @ Ar

    def _prep(self, joint_names):
        """Per-bone constants of the retarget (computed once)."""
        R, idx = self.rest, self.idx
        self._jn = {n: i for i, n in enumerate(joint_names)}
        jn = self._jn
        head_of = lambda n: R[idx[n]][:3, 3]
        plan = []
        for b in self.order:
            n = self.names[b]
            p = int(self.parents[b])
            R0 = R[b][:3, :3].copy()
            local = self.rest_inv[p] @ R[b] if p >= 0 else None
            if n in TORSO:
                uf, ut, rf, rt = (jn[x] for x in TORSO[n])
                if n == "Hips":
                    up0 = head_of("Spine") - head_of("Hips")
                    right0 = head_of("RightUpLeg") - head_of("LeftUpLeg")
                else:
                    up0 = R0[:, 1]
                    right0 = head_of("RightArm") - head_of("LeftArm")
                plan.append(("T", b, p, n, local, _frame(up0, right0).T @ R0, (uf, ut, rf, rt)))
            elif n in LIMB:
                leg = ("Leg" in n) or ("Foot" in n) or ("Toe" in n)
                plan.append(("L", b, p, n, local, R0, (jn[LIMB[n][0]], jn[LIMB[n][1]], leg)))
            elif n in SHOULDERS:
                el_j = jn["elL" if n == "LeftShoulder" else "elR"]
                plan.append(("S", b, p, n, local, R0, (jn[SHOULDERS[n]], jn["shL"], jn["shR"], el_j)))
            else:
                plan.append(("F", b, p, n, local, R0, None))
        self._plan = plan
        head = lambda n: R[idx[n]][:3, 3]
        self._legs = {}
        for side, pre in (("L", "Left"), ("R", "Right")):
            self._legs[side] = {
                "names": (pre + "UpLeg", pre + "Leg", pre + "Foot", pre + "ToeBase"),
                "l1": float(np.linalg.norm(head(pre + "Leg") - head(pre + "UpLeg"))),
                "l2": float(np.linalg.norm(head(pre + "Foot") - head(pre + "Leg"))),
                "knee_j": jn["kn" + side], "hip_j": jn["hip" + side],
                "an_j": jn["an" + side], "to_j": jn["to" + side],
                "lf": float(np.linalg.norm(head(pre + "ToeBase") - head(pre + "Foot"))),
            }
        self._up_a = _unit(self.Ainv[:3, :3] @ np.array((0.0, 0.0, 1.0)))   # world up, in armature space
        # each leg's knee hinge in the thigh's and shin's own bone frames: the hips' left-right axis in the
        # rest pose (the kneecaps face the hips' front; the toes turn out a little on their own)
        right0 = head("RightUpLeg") - head("LeftUpLeg")
        for side, pre in (("L", "Left"), ("R", "Right")):
            t0 = _unit(head(pre + "Leg") - head(pre + "UpLeg"))
            h0 = _unit(right0 - t0 * float(np.dot(right0, t0)))
            for key, bn in (("hinge_up", pre + "UpLeg"), ("hinge_lo", pre + "Leg")):
                Rb = R[idx[bn]][:3, :3]
                Rb = Rb / np.linalg.norm(Rb, axis=0)
                hl = Rb.T @ h0
                yl = np.array((0.0, 1.0, 0.0))
                self._legs[side][key] = _unit(hl - yl * float(np.dot(hl, yl)))
        # The model's foot bone (ankle -> ball) slopes steeply down on a flat foot (the ankle sits high
        # in the boot); the game figure's ankle -> toe line is much flatter. Aiming the bone along the
        # figure's line tipped every boot toe-up (and the ankle / toes then crumpled getting it back
        # flat). So a figure foot direction is turned down by the difference before it aims the bone.
        from render3d import poses as _P
        fj = _P.pose(ground=True)
        for side, pre in (("L", "Left"), ("R", "Right")):
            fd = np.asarray(fj["to" + side], float) - np.asarray(fj["an" + side], float)
            fig_pitch = math.atan2(fd[2], math.hypot(fd[0], fd[1]))
            md = head(pre + "ToeBase") - head(pre + "Foot")
            mod_pitch = math.asin(max(-1.0, min(1.0, float(np.dot(_unit(md), self._up_a)))))
            self._legs[side]["foot_drop"] = fig_pitch - mod_pitch          # radians, > 0: turn down
            sh = head(pre + "Foot") - head(pre + "Leg")
            self._legs[side]["ankle0"] = math.acos(max(-1.0, min(1.0, float(np.dot(_unit(sh), _unit(md))))))
        self._arms = {}
        for side, pre in (("L", "Left"), ("R", "Right")):
            self._arms[side] = {
                "names": (pre + "Arm", pre + "ForeArm", pre + "Hand"),
                "l1": float(np.linalg.norm(head(pre + "ForeArm") - head(pre + "Arm"))),
                "l2": float(np.linalg.norm(head(pre + "Hand") - head(pre + "ForeArm"))),
                "knee_j": jn["el" + side], "hip_j": jn["sh" + side], "ha_j": jn["ha" + side],
            }
            # the elbow's hinge in the upper arm's own frame: at rest the forearm folds to the front
            a0 = _unit(head(pre + "ForeArm") - head(pre + "Arm"))
            fr = _cross(self._up_a, right0) if float(np.dot(_cross(self._up_a, right0), head("LeftToeBase") - head("LeftFoot"))) > 0 \
                else _cross(right0, self._up_a)
            Rb = R[idx[pre + "Arm"]][:3, :3]
            self._arms[side]["hinge"] = _unit((Rb / np.linalg.norm(Rb, axis=0)).T @ _unit(_cross(a0, fr)))
        hips = idx["Hips"]
        self._hips_idx = hips
        self._Ainv_R = self.Ainv[:3, :3].copy()
        self._Ainv_t = self.Ainv[:3, 3].copy()
        self._A_z = (float(self.A[2, 0]), float(self.A[2, 1]), float(self.A[2, 2]), float(self.A[2, 3]))
        R_hips_T = R[hips][:3, :3].T
        for side, pre in (("L", "Left"), ("R", "Right")):
            L = self._legs[side]
            l1, l2 = L["l1"], L["l2"]
            L["reach"] = (l1 + l2) * 0.986
            L["min_reach"] = math.sqrt(max(1e-6, l1 * l1 + l2 * l2 - 2.0 * l1 * l2 * math.cos(math.radians(32.0))))
            L["ankle_lo"] = max(0.05, L["ankle0"] - math.radians(ANKLE_POINT))
            L["ankle_hi"] = L["ankle0"] + math.radians(ANKLE_FLEX)
            up_b = idx[pre + "UpLeg"]
            rel = R_hips_T @ R[up_b][:3, :3]
            rel_n = rel / np.linalg.norm(rel, axis=0)
            L["hip_rest_rel"] = rel
            L["hip_down_loc"] = _unit(rel[:, 1])
            L["hip_hinge_loc"] = rel @ L["hinge_up"]
            L["hip_hinge_loc_n"] = rel_n @ L["hinge_up"]
            L["hip_down_loc_n"] = rel_n[:, 1]
        self._hip_s = (self.A @ np.append(R[hips][:3, 3], 1.0))[2] / max(1e-6, self.fig_pelvis_z)
        self._arm_scale = float(np.linalg.norm(self.A[:3, 0])) or 1.0
        self._fig_to_arm_rot = self.Ainv[:3, :3] * self._arm_scale
        self._torso_clear_r = (0.095 * self.height) / self._arm_scale
        # Rest floor heights of left/right ankles in figure space (for support-foot-aware grounding)
        self._rest_ankle_z = {}
        for side, pre in (("L", "Left"), ("R", "Right")):
            fn = pre + "Foot"
            if fn in idx:
                self._rest_ankle_z[side] = float((self.A @ R[idx[fn]])[2, 3])
            else:
                self._rest_ankle_z[side] = 3.5

    joint_cap = MAX_JOINT_DEG_PER_S

    def _limit_fast(self, posed: np.ndarray, prev: dict, dt: float):
        """{bone: parent-relative rotation} when no bone exceeds its speed limit, else None."""
        lp = getattr(self, "_lim_plan", None)
        if lp is None:
            kids = np.array([b for b in self.order if int(self.parents[b]) >= 0], dtype=np.int64)
            pars = np.array([int(self.parents[b]) for b in kids], dtype=np.int64)
            neck = np.array([self.names[b] in ("Neck", "Head") for b in kids])
            lp = self._lim_plan = (kids, pars, neck)
        kids, pars, neck = lp
        if any(int(b) not in prev for b in kids):
            return None
        R = posed[:, :3, :3]
        L = np.einsum("nji,njk->nik", R[pars], R[kids])                     # parent^T @ child
        P0 = np.stack([prev[int(b)] for b in kids])
        tr = np.einsum("nij,nij->n", P0, L)                                # trace(P0^T @ L)
        lim = np.where(neck, math.radians(MAX_NECK_DEG_PER_S), math.radians(self.joint_cap)) * dt
        if np.any(tr < 1.0 + 2.0 * np.cos(lim)):
            return None
        return {int(b): L[i] for i, b in enumerate(kids)}

    def limit_speed(self, posed: np.ndarray, state: dict, now: float, active: bool = True) -> np.ndarray:
        """Joint speed limit across drawn frames: each bone's rotation relative to its parent turns at
        most self.joint_cap * dt for strictly advancing simulation time `dt`.

        Zero-time redraws (`abs(dt) < 1e-6`) reuse the cached posed result without mutating history.
        Negative or stale gaps (`dt < 0` or `dt > 0.25`) reset history cleanly (teleport/reset).
        """
        prev = state.get("lim_L")
        last_t = state.get("lim_t")
        dt = (now - last_t) if last_t is not None else None
        if active and dt is not None and abs(dt) < 1e-6 and "lim_posed" in state:
            return state["lim_posed"].copy()
        stale = dt is None or dt < -1e-6 or dt > 0.25
        if stale or not active:
            L_now = {b: posed[int(self.parents[b])][:3, :3].T @ posed[b][:3, :3]
                     for b in self.order if int(self.parents[b]) >= 0}
            state["lim_L"] = L_now
            state["lim_t"] = now
            state["lim_posed"] = posed.copy()
            return posed.copy()
        # WRC14.1 fast path: every bone's parent-relative rotation at once; when none turns faster than
        # its limit (most frames), the pose stands as it is and the per-bone loop is skipped
        if prev is not None and dt > 0.0:
            fast = self._limit_fast(posed, prev, dt)
            if fast is not None:
                state["lim_L"] = fast
                state["lim_t"] = now
                state["lim_posed"] = posed.copy()
                return posed.copy()
        out = posed.copy()
        L_now = {}
        for b in self.order:
            p = int(self.parents[b])
            if p < 0:
                continue
            L = posed[p][:3, :3].T @ posed[b][:3, :3]
            if prev is not None and dt > 0.0 and b in prev:
                bname = self.names[b]
                max_dps = MAX_NECK_DEG_PER_S if bname in ("Neck", "Head") else self.joint_cap
                lim = math.radians(max_dps) * dt
                P0 = prev[b]
                tr = (P0[0, 0] * L[0, 0] + P0[1, 0] * L[1, 0] + P0[2, 0] * L[2, 0] + P0[0, 1] * L[0, 1]
                      + P0[1, 1] * L[1, 1] + P0[2, 1] * L[2, 1] + P0[0, 2] * L[0, 2] + P0[1, 2] * L[1, 2]
                      + P0[2, 2] * L[2, 2])
                if tr < 1.0 + 2.0 * math.cos(lim):
                    L = _limit_rot(P0, L, lim)
            L_now[b] = L
            M = out[p] @ (self.rest_inv[p] @ self.rest[b])
            out[b][:3, 3] = M[:3, 3]
            out[b][:3, :3] = out[p][:3, :3] @ L
        state["lim_L"] = L_now
        state["lim_t"] = now
        state["lim_posed"] = out.copy()
        return out

    def bone_mats(self, joints: dict, look=None, feet=None, hands=None) -> np.ndarray:
        """Armature-space posed matrices (n, 4, 4), port of render_sprites_rig.pose_to.
        look: (yaw, pitch) head turn in radians relative to the chest (the neck takes 35 %).
        feet: {"L"/"R": (ankle, toe)} figure-space targets for the MODEL's own feet (leg IK with the
        model's thigh / shin lengths, knee toward the figure's knee) - planted feet, exact strides."""
        if getattr(self, "_plan", None) is None:
            self._prep(list(joints.keys()))
        jn = self._jn
        Jw = np.array([joints[n] for n in jn], float)            # figure space
        # WRC14.1: footwork asks for the same plain pose several times a frame (model_feet / hands /
        # the skin): remember the last few results with no foot / hand targets
        memo_key = None
        # (WRC35: not a pose eased from his last frame, and never one solved with another knee reach)
        if feet is None and hands is None and self._step_mem is None:
            memo_key = Jw.tobytes() + (b"" if look is None else np.asarray(look, float).tobytes()) + b"%f" % self.walk_reach
            memo = self.__dict__.setdefault("_bm_memo", {})
            hit = memo.get(memo_key)
            if hit is not None:
                return hit.copy()
        posed = self._bone_mats(joints, jn, Jw, look, feet, hands)
        if memo_key is not None:
            if len(memo) >= 6:
                memo.pop(next(iter(memo)))
            memo[memo_key] = posed.copy()
        return posed

    palms: dict | None = None    # WRC49: {side: (weight, the way his fingers point)}: palms flat on the mat in this solve

    def _palm_frame(self, side: str) -> np.ndarray:
        """The hand's fingers, palm and thumb side in the rest pose (armature space, columns)."""
        got = self.__dict__.setdefault("_palm_rest", {})
        if side not in got:
            pre = "Left" if side == "L" else "Right"
            X = self.pos[self._dom((pre + "Hand",))].astype(float)
            wrist, other = ((self.A @ self.rest[self.idx[p + "Hand"]])[:3, 3] for p in (pre, "Right" if side == "L" else "Left"))
            f = _unit(X.mean(0) - wrist)
            n = np.linalg.svd(X - X.mean(0), full_matrices=False)[2][2]       # a hand is thinnest through its palm
            n = _unit(n - f * float(n @ f))
            n = n if float(n @ (other - wrist)) > 0.0 else -n                 # arms down, the palms face each other
            F = self._fig_to_arm_rot @ np.column_stack((f, n, _cross(f, n)))
            got[side] = F / np.linalg.norm(F, axis=0)
        return got[side]

    def _palm_down(self, side: str, posed, fore: int, local, C) -> np.ndarray:
        """WRC49: the hand of an arm that carries him lies flat on the mat. The forearm turns with it (that is where a
        palm turns), the wrist only bends."""
        w, way = self.palms[side]
        f = _unit(self._fig_to_arm_rot @ np.asarray(way, float))
        n = -self._up_a
        f = _unit(f - n * float(f @ n))
        want = np.column_stack((f, n, _cross(f, n))) @ self._palm_frame(side).T @ C
        Rf = posed[fore][:3, :3]
        ax = _unit(Rf[:, 1])
        unit = lambda R: R / np.linalg.norm(R, axis=0)
        q = _quat(unit(want) @ unit(Rf @ local[:3, :3]).T)
        tw = 2.0 * math.atan2(float(np.dot(q[1:], ax)), float(q[0]))
        tw = (tw + math.pi) % (2.0 * math.pi) - math.pi
        tw = max(-PALM_TURN, min(PALM_TURN, tw)) * w
        posed[fore][:3, :3] = Rf = _spin(ax, tw) @ Rf
        have = Rf @ local[:3, :3]
        q = _quat(unit(want) @ unit(have).T)
        q = -q if q[0] < 0.0 else q
        a = 2.0 * math.acos(max(-1.0, min(1.0, float(q[0]))))
        return have if a < 1e-5 else _spin(_unit(np.asarray(q[1:])), min(a, WRIST_BEND) * w) @ have

    def _feet_clear(self, feet: dict, Jw, jn) -> dict:
        """Feet never cross: the left ankle stays FEET_GAP_K x hip width left of the right one (along the
        hips' left-right axis). The higher (swinging) foot moves out; a planted foot isn't dragged."""
        fl, fr = feet.get("L"), feet.get("R")
        if fl is None or fr is None or fl[0] is None or fr[0] is None:
            return feet
        right = np.asarray(Jw[jn["hipR"]], float) - np.asarray(Jw[jn["hipL"]], float)
        right[2] = 0.0
        hw = _norm(right)
        if hw < 1e-3:
            return feet
        right /= hw
        aL, aR = np.asarray(fl[0], float), np.asarray(fr[0], float)
        gap = float(np.dot(aR - aL, right))
        need = FEET_GAP_K * hw
        if gap >= need:
            return feet
        deficit = need - gap
        zl, zr = float(aL[2]), float(aR[2])
        wl = min(1.0, max(0.0, 0.5 + (zl - zr) / 3.0))       # the higher foot moves more (smoothly)
        wr = 1.0 - wl
        out = dict(feet)
        for side, w_, sg in (("L", wl, -1.0), ("R", wr, 1.0)):
            if w_ <= 0.0:
                continue
            f = feet[side]
            sh = right * (sg * deficit * w_)
            out[side] = (np.asarray(f[0], float) + sh, None if f[1] is None else np.asarray(f[1], float) + sh) + tuple(f[2:])
        return out

    _step_mem = None        # WRC35: (state, seconds since its last drawn frame) for one solve, on his feet only

    def _step_memory(self, state, now):
        """WRC35: what a walking or standing man's leg solve carries from frame to frame (None: nothing)."""
        if state is None or now is None or state.get("mode") not in STEP_EASED:
            if state is not None:
                state.pop("step_mem", None)
            return None
        mem = state.get("step_mem")
        dt = now - mem["t"] if mem is not None else -1.0
        if not -1e-6 <= dt <= 0.25:
            mem, dt = {}, 0.0
            state["step_mem"] = mem
        mem["t"] = now
        return mem, max(0.0, dt)

    def _ease_clear(self, feet: dict, clear: dict) -> dict:
        """WRC35: the shift that keeps the boots from crossing comes on and goes off with a boot's weight
        (a sharp turn threw a boot up to 27 in in a few frames), and is never more than a short side step."""
        mem, dt = self._step_mem
        out = dict(feet)
        for side in ("L", "R"):
            f = feet.get(side)
            if f is None or f[0] is None:
                continue
            want = np.asarray(clear[side][0], float) - np.asarray(f[0], float)
            n = _norm(want)
            if n > CLEAR_MOST_IN:
                want = want * (CLEAR_MOST_IN / n)
            now = mem.get("clr" + side)
            if now is None:
                now = [want, np.zeros(3)]
            elif dt > 0.0:
                sh, vel = now
                acc = (want - sh) * CLEAR_W * CLEAR_W - vel * 2.0 * CLEAR_W
                vel = (vel + acc * dt) / (1.0 + CLEAR_W * CLEAR_W * dt * dt)
                now = [sh + vel * dt, vel]
            mem["clr" + side] = now
            sh = now[0]
            out[side] = (np.asarray(f[0], float) + sh, None if f[1] is None else np.asarray(f[1], float) + sh) + tuple(f[2:])
        return out

    def _ease_pole(self, side: str, pole, u):
        """WRC35: the knee comes round to a new direction at a leg's speed (it flicked over in one frame
        when a stride became a stance)."""
        mem, dt = self._step_mem
        o = mem.get("pole" + side)
        if o is not None:
            o = o - u * float(np.dot(o, u))
            n = _norm(o)
            if n > 0.2:
                o = o / n
                q = _cross(u, o)
                a = math.atan2(float(np.dot(pole, q)), float(np.dot(pole, o)))
                m = KNEE_TURN_RATE * dt
                if abs(a) > m:
                    a = math.copysign(m, a)
                    pole = o * math.cos(a) + q * math.sin(a)
        mem["pole" + side] = pole
        return pole

    own_knees = False       # WRC47: this solve bends the knees where the pose has them (the toes of a lying man say nothing)
    walk_reach = 0.0        # WRC35: a stride straightens the knee (the usual limit leaves 19 degrees); one solve

    def _leg_mats(self, joints: dict, look=None) -> np.ndarray:
        """WRC30.4: bone_mats for the hips and legs only (the other rows are not filled in): the gait asks
        where the feet are every frame before the whole body is solved. Same numbers, half the work."""
        if getattr(self, "_plan", None) is None:
            self._prep(list(joints.keys()))
        jn = self._jn
        Jw = np.array([joints[n] for n in jn], float)
        key = Jw.tobytes() + (b"" if look is None else np.asarray(look, float).tobytes()) + b"%f" % self.walk_reach
        hit = self.__dict__.setdefault("_bm_memo", {}).get(key)
        if hit is not None:
            return hit
        memo = self.__dict__.setdefault("_leg_memo", {})
        hit = memo.get(key)
        if hit is not None:
            return hit
        plan = self.__dict__.get("_leg_plan")
        if plan is None or plan[0] is not self._plan:
            parent = {e[1]: e[2] for e in self._plan}
            need = {self._hips_idx}
            for s_ in ("L", "R"):
                for n in self._legs[s_]["names"]:
                    b = self.idx[n]
                    while b >= 0 and b not in need:
                        need.add(b)
                        b = parent.get(b, -1)
            plan = self._leg_plan = (self._plan, [e for e in self._plan if e[1] in need])
        posed = self._bone_mats(joints, jn, Jw, look, None, None, plan[1])
        if len(memo) >= 6:
            memo.pop(next(iter(memo)))
        memo[key] = posed
        return posed

    def _bone_mats(self, joints, jn, Jw, look, feet, hands, plan=None) -> np.ndarray:
        if feet and not self.own_knees:                       # (a man on the mat may cross his feet)
            clear = self._feet_clear(feet, Jw, jn)
            feet = clear if self._step_mem is None else self._ease_clear(feet, clear)
        Ja = Jw @ self.Ainv[:3, :3].T                              # directions in armature space
        hip_head = (self.Ainv @ np.append(Jw[jn["pelvis"]] * self._hip_s, 1.0))[:3]
        posed = np.empty_like(self.rest)
        base = {}
        ik = {}
        eye3 = np.eye(3)
        for kind, b, p, n, local, C, ref in (self._plan if plan is None else plan):
            follow = posed[p] @ local if p >= 0 else self.rest[b]
            if kind == "F":
                posed[b] = follow
                continue
            if kind == "T":
                uf, ut, rf, rt = ref
                Rot = _frame(Ja[ut] - Ja[uf], Ja[rt] - Ja[rf])
                Rd = Rot @ C
                base[n] = Rot @ (C @ self.rest[b][:3, :3].T)
                if look is not None and (n == "Neck" or n == "Head"):
                    share = 0.35 if n == "Neck" else 1.0
                    Rd = self._look_rot(joints, look[0] * share, look[1] * share) @ Rd
            elif kind == "L":
                a, t, leg = ref
                if n in CHILD_LIMBS:
                    # forearm / hand / shin / foot / toe: start from the parent bone's posed frame and swing
                    # the shortest way onto the target - the joint bends like a hinge and never gathers
                    # twist (a hand that follows its forearm can't spin round; the elbow can't corkscrew)
                    R1 = follow[:3, :3]
                else:
                    R1 = base.get("Hips" if leg else "Spine2", eye3) @ C
                dirv = Ja[t] - Ja[a]
                if leg and (feet or AUTO_LEG_IK):
                    if n.endswith("UpLeg"):
                        # WRC20.2: pass hips' posed rotation directly (rest-relative axes precomputed in _prep)
                        self._leg_ik(n, follow[:3, 3], Ja, feet or {}, ik, posed[self._hips_idx][:3, :3])
                elif hands and not leg and n in ("LeftArm", "RightArm"):
                    side_arm = "L" if n.startswith("Left") else "R"
                    sp1 = posed[self.idx["Spine1"]][:3, 3] if "Spine1" in self.idx else None
                    sp2 = posed[self.idx["Spine2"]][:3, 3] if "Spine2" in self.idx else None
                    self._chain_ik(self._arms[side_arm], follow[:3, 3], Ja,
                                   hands.get(side_arm), ik, side=side_arm, spine_seg=(sp1, sp2))
                if not leg and n in ("LeftArm", "RightArm"):
                    side_arm = "L" if n[0] == "L" else "R"
                    Rd = self._arm_turn(self._arms[side_arm], R1, Ja, ik, posed[self.idx["Spine2"]][:3, 1])
                    pb = posed[b]
                    pb[:3, :3] = Rd
                    pb[:3, 3] = follow[:3, 3]
                    pb[3] = _ROW_W
                    continue
                if n in ik:
                    dirv = ik[n]
                elif n in ("LeftForeArm", "RightForeArm") and dirv is not None:
                    # Anatomical elbow flexion guard for non-IK arms: clamp against parent upper-arm axis
                    # so interior elbow angle stays >= ~35 deg (dot(upper_arm, forearm) >= -0.82),
                    # preventing elbow collapse and anti-parallel _rot_between 180-deg whips.
                    dn = _norm(dirv)
                    if dn > 1e-6:
                        ud = dirv / dn
                        u1 = _unit(posed[p][:3, 1]) if p >= 0 else R1[:, 1]
                        cd = float(np.dot(u1, ud))
                        if cd < -0.82:
                            perp = ud - u1 * cd
                            pn = _norm(perp)
                            if pn < 1e-6:
                                perp = _cross(u1, np.array((0.0, 0.0, 1.0)) if abs(u1[2]) < 0.9 else np.array((1.0, 0.0, 0.0)))
                                pn = _norm(perp)
                            dirv = (u1 * (-0.82) + (perp / max(pn, 1e-9)) * math.sqrt(1.0 - 0.82 * 0.82)) * dn
                Rd = R1 if dirv is None else _rot_between(R1[:, 1], dirv) @ R1
                if self.palms and n in ("LeftHand", "RightHand") and n[0] in self.palms:
                    Rd = self._palm_down(n[0], posed, p, local, C)
                if leg and n in ik and dirv is not None:
                    Rd = self._leg_twist(n, Rd, dirv, ik)
            else:
                sh, l, r, el_j = ref
                R1 = base.get("Spine2", eye3) @ C
                clav_v = Ja[sh] - (Ja[l] + Ja[r]) * 0.5
                # WRC21.3: Anatomical scapulohumeral rhythm — elevate clavicle upward when upper arm rises overhead
                arm_v = Ja[el_j] - Ja[sh]
                arm_n = _norm(arm_v)
                if arm_n > 1e-6 and p >= 0:
                    sp_up = posed[p][:3, 1]
                    elev = max(0.0, min(1.0, float(np.dot(arm_v, sp_up)) / arm_n + 0.15))
                    if elev > 0.02:
                        clav_v = clav_v + sp_up * (0.34 * elev * _norm(clav_v))
                Rd = _rot_between(R1[:, 1], clav_v) @ R1
            pb = posed[b]                         # WRC14.1: written in place (no 4x4 identity per bone)
            pb[:3, :3] = Rd
            pb[:3, 3] = hip_head if n == "Hips" else follow[:3, 3]
            pb[3] = _ROW_W
        return posed

    def _chain_ik(self, L: dict, root_arm, Ja, tgt, out: dict, side: str = "R", spine_seg=None) -> None:
        """Constrained two-bone arm IK (armature space): root -> elbow -> hand target.

        Supports either:
          - `tgt = (x, y, z)` figure-space wrist target (backward compatible), or
          - `tgt = (wrist_xyz, elbow_pole_xyz)` with an explicit figure-space elbow bend direction.

        Enforces anatomical elbow limits (~34 deg .. ~166 deg), singularity-safe pole vectors,
        and torso-cylinder clearance so arms never snap, hyperextend, fold to 0 deg, or clip
        through the wrestler's chest.
        """
        if tgt is None:
            return
        pole_fig = None
        if isinstance(tgt, tuple) and len(tgt) == 2 and not isinstance(tgt[0], (int, float, np.floating)):
            tgt_pt, pole_fig = tgt[0], tgt[1]
        else:
            tgt_pt = tgt
        hand = (self.Ainv @ np.append(np.asarray(tgt_pt, float), 1.0))[:3]
        d_vec = hand - root_arm
        d = _norm(d_vec)
        l1, l2 = L["l1"], L["l2"]
        # Anatomical elbow bounds: max ~166 deg (no lock/hyperextension), min ~34 deg (no collapse/flip)
        max_reach = (l1 + l2) * 0.972
        min_reach = math.sqrt(max(1e-6, l1 * l1 + l2 * l2 - 2.0 * l1 * l2 * math.cos(math.radians(34.0))))
        if d < 1e-6:
            sgn_f = 1.0 if side == "R" else -1.0
            d_vec = self._fig_to_arm_rot @ np.array((sgn_f * 0.25, 0.9, -0.35))
            d = _norm(d_vec)
        if d > max_reach:
            hand = root_arm + d_vec / d * max_reach
            d = max_reach
        elif d < min_reach:
            hand = root_arm + d_vec / d * min_reach
            d = min_reach
        u = (hand - root_arm) / max(1e-9, _norm(hand - root_arm))
        sgn = 1.0 if side == "R" else -1.0
        fallback_pole = _unit(self._fig_to_arm_rot @ np.array((sgn * 0.62, -0.22, -0.75)))
        if pole_fig is not None:
            raw_pole = self._fig_to_arm_rot @ np.asarray(pole_fig, float)
        else:
            raw_pole = Ja[L["knee_j"]] - Ja[L["hip_j"]]
        pole = raw_pole - u * float(np.dot(raw_pole, u))
        pn = _norm(pole)
        if pn < 0.22 * max(1e-4, _norm(raw_pole)):
            fb = fallback_pole - u * float(np.dot(fallback_pole, u))
            fbn = _norm(fb)
            if fbn > 1e-6:
                fb = fb / fbn
                w_raw = min(1.0, pn / max(1e-6, 0.22 * _norm(raw_pole)))
                pole = (pole / max(pn, 1e-9)) * w_raw + fb * (1.0 - w_raw)
                pn = _norm(pole)
        pole = pole / pn if pn > 1e-6 else _unit(fallback_pole - u * float(np.dot(fallback_pole, u)))
        a = (l1 * l1 - l2 * l2 + d * d) / (2.0 * d)
        h = math.sqrt(max(0.0, l1 * l1 - a * a))
        elbow = root_arm + u * a + pole * h

        # Torso clearance: prevent the solved elbow from cutting through the ribcage
        if spine_seg is not None and spine_seg[0] is not None and spine_seg[1] is not None:
            s0, s1 = spine_seg
            seg = s1 - s0
            sl2 = float(np.dot(seg, seg))
            if sl2 > 1e-8:
                t_c = max(0.0, min(1.0, float(np.dot(elbow - s0, seg)) / sl2))
                closest = s0 + seg * t_c
                diff = elbow - closest
                dist_c = _norm(diff)
                min_r = getattr(self, "_torso_clear_r", 0.0)
                if 1e-6 < dist_c < min_r:
                    push = diff / dist_c
                    # Deflect pole outward away from spine center and re-solve
                    blend = min(1.0, (min_r - dist_c) / max(1e-4, min_r * 0.5))
                    pole2 = pole + push * (1.4 * blend)
                    pole2 = pole2 - u * float(np.dot(pole2, u))
                    pn2 = _norm(pole2)
                    if pn2 > 1e-6:
                        pole = pole2 / pn2
                        elbow = root_arm + u * a + pole * h

        up, lo, hd = L["names"]
        out[up] = elbow - root_arm
        out[lo] = hand - elbow
        out[hd] = hand - elbow

    def _arm_turn(self, L: dict, R1, Ja, out: dict, chest_up) -> np.ndarray:
        """WRC24: the upper arm's rotation: swung onto its direction, then turned about its axis so the
        elbow's hinge is square to the bend (an elbow never folds sideways). Past ARM_ROT_MAX the
        shoulder can't turn, so the elbow swings round the shoulder-hand line instead; the hand stays."""
        up, lo, hd = L["names"]
        if up in out:
            v1, v2 = out[up], out[lo]
        else:
            v1, v2 = Ja[L["knee_j"]] - Ja[L["hip_j"]], Ja[L["ha_j"]] - Ja[L["knee_j"]]
        lim = math.radians(self.arm_rot)
        y0, h0 = R1[:, 1], R1 @ L["hinge"]
        for it in range(5):
            t = _unit(v1)
            Rs = _rot_between(y0, t)
            f = _unit(v2)
            c = max(-1.0, min(1.0, float(np.dot(f, t))))
            front = f - t * c
            sn = _norm(front)
            if sn < 1e-4:
                return Rs @ R1
            h = Rs @ h0
            des = _cross(t, front / sn)                      # the hinge this bend needs
            phi = math.atan2(float(np.dot(_cross(h, des), t)), float(np.dot(h, des)))
            ex = abs(phi) - lim
            if ex <= 1e-3 or it == 4:
                break
            # swing the elbow round the shoulder-hand line by the excess (a nearly straight arm has no say)
            ax = _unit(v1 + v2)
            k = -math.copysign(ex, phi)
            cs, sn_ = math.cos(k), math.sin(k)
            v1n = v1 * cs + _cross(ax, v1) * sn_ + ax * (float(np.dot(ax, v1)) * (1.0 - cs))
            v2 = v1 + v2 - v1n
            v1 = v1n
        bend = math.degrees(math.atan2(sn, c))
        w = max(0.0, min(1.0, (bend - ARM_ROT_BENT[0]) / (ARM_ROT_BENT[1] - ARM_ROT_BENT[0])))
        hi = max(0.0, min(1.0, (float(np.dot(t, chest_up)) / (_norm(chest_up) or 1.0) - 0.3) / 0.6))
        lim = min(lim, math.radians(ARM_ROT_MAX if lim < 2.0 else ARM_SKIN_MAT))      # (how far the skin turns)
        lim -= math.radians(ARM_ROT_MAX - ARM_ROT_HIGH) * hi * hi * (3.0 - 2.0 * hi)
        phi = max(-lim, min(lim, phi)) * w * w * (3.0 - 2.0 * w)
        if it:
            out[up], out[lo], out[hd] = v1, v2, v2
        cs, sn_ = math.cos(phi), math.sin(phi)
        x, y, z = _xyz(t)
        o = 1.0 - cs
        Rt = np.array(((cs + x * x * o, x * y * o - z * sn_, x * z * o + y * sn_),
                       (y * x * o + z * sn_, cs + y * y * o, y * z * o - x * sn_),
                       (z * x * o - y * sn_, z * y * o + x * sn_, cs + z * z * o)))
        return Rt @ (Rs @ R1)

    def _leg_ik(self, upleg: str, hip_arm, Ja, feet, out: dict, R_hip=None) -> None:
        """Two-bone leg IK on the MODEL's own thigh / shin.

        Target: feet[side] = (ankle, toe[, knee direction]) in figure space, or - with no target -
        the game figure's own ankle and toe, measured from its hip and scaled to this model's leg
        length (so feet land where the pose means them, on legs 15-25 % shorter than the figure's).
        Knee direction: the explicit one, else a blend of the figure's knee and the foot's forward
        direction; it never points back past the foot (no knee flipping through a deep bend)."""
        side = "L" if upleg.startswith("Left") else "R"
        L = self._legs[side]
        l1, l2 = L["l1"], L["l2"]
        tgt = feet.get(side)
        pole_hint = None
        if tgt is None:
            fh, fk, fa, ft = Ja[L["hip_j"]], Ja[L["knee_j"]], Ja[L["an_j"]], Ja[L["to_j"]]
            fig_len = _norm(fk - fh) + _norm(fa - fk)
            k = (l1 + l2) / max(1e-6, fig_len)
            ankle = hip_arm + (fa - fh) * k
            fdir = ft - fa
            toe_a = (ankle + self._model_foot_dir(fdir, fk - fa, L["foot_drop"]) * L["lf"]
                     if _norm(fdir) > 1e-6 else None)
        else:
            AiR, Ait = self._Ainv_R, self._Ainv_t
            ankle = AiR @ tgt[0] + Ait
            toe_a = (AiR @ tgt[1] + Ait) if tgt[1] is not None else None
            if len(tgt) > 2 and tgt[2] is not None:
                pole_hint = AiR @ tgt[2]
        d_vec = ankle - hip_arm
        d = _norm(d_vec)
        reach = L["reach"] if not self.walk_reach else (l1 + l2) * self.walk_reach
        min_reach = L["min_reach"]
        if d > reach:
            ankle = hip_arm + d_vec * (reach / d)
            d = reach
        elif d < min_reach:
            ankle = hip_arm + d_vec * (min_reach / max(d, 1e-6))
            d = min_reach
        u = (ankle - hip_arm) / max(1e-9, d)

        def perp(v):
            vx, vy, vz = _xyz(v)
            ux, uy, uz = _xyz(u)
            dot_ = vx * ux + vy * uy + vz * uz
            px_, py_, pz_ = vx - ux * dot_, vy - uy * dot_, vz - uz * dot_
            n_ = math.sqrt(px_ * px_ + py_ * py_ + pz_ * pz_)
            return (np.array((px_ / n_, py_ / n_, pz_ / n_)), n_) if n_ > 1e-6 else (None, 0.0)
        if pole_hint is not None:
            pole, _ = perp(pole_hint)
        else:
            kp, km = perp(Ja[L["knee_j"]] - Ja[L["hip_j"]])
            fwd = (toe_a - ankle) if toe_a is not None else (Ja[L["to_j"]] - Ja[L["an_j"]])
            ua = self._up_a
            fwd = fwd - ua * (float(fwd[0]) * float(ua[0]) + float(fwd[1]) * float(ua[1]) + float(fwd[2]) * float(ua[2]))
            fp, fm = perp(fwd)
            fig_len = _norm(Ja[L["knee_j"]] - Ja[L["hip_j"]]) or 1.0
            wk = min(1.0, km / (0.25 * fig_len))
            if kp is not None and self.own_knees:
                pole = kp
            elif kp is not None and fp is not None:
                pole = _unit(kp * (0.35 + 0.65 * wk) + fp * (1.0 - 0.5 * wk))
                if (float(pole[0]) * float(fp[0]) + float(pole[1]) * float(fp[1]) + float(pole[2]) * float(fp[2])) < 0.0 and wk < 0.5:
                    pole = fp
            else:
                pole = kp if kp is not None else fp
            if pole is None:
                pole, _ = perp(ua)
        if pole is None:
            pole = np.array((0.0, 0.0, 1.0))
        if self._step_mem is not None:
            pole = self._ease_pole(side, pole, u)
        a = (l1 * l1 - l2 * l2 + d * d) / (2.0 * d)
        h = math.sqrt(max(0.0, l1 * l1 - a * a))
        hip_axes = None
        if R_hip is not None:
            # WRC20.2: compute R_full = posed[Hips] @ hip_rest_rel ONCE per leg (exact match to original)
            R_full = R_hip @ L["hip_rest_rel"]
            yv = R_full[:, 1]
            yn = _norm(yv) or 1.0
            y_t = (float(yv[0]) / yn, float(yv[1]) / yn, float(yv[2]) / yn)
            hv = R_full @ L["hinge_up"]
            h_t = (float(hv[0]), float(hv[1]), float(hv[2]))
            hip_axes = (y_t, h_t)
            pole = self._hip_rot_limit(pole, u, hip_axes, a, h)
            t_try = _unit(u * a + pole * h)
            tw_ex = abs(self._hip_twist_f(float(pole[0]), float(pole[1]), float(pole[2]),
                                          float(t_try[0]), float(t_try[1]), float(t_try[2]),
                                          y_t[0], y_t[1], y_t[2], h_t[0], h_t[1], h_t[2])) - math.radians(HIP_ROT_MAX)
            # WRC23.1: an aimed kick keeps its path (this swung the boot 20 in out and back in two frames)
            if tw_ex > 0.0 and not _AIMED[0] and not self.own_knees:   # (WRC49: nor is a boot on the mat swung off its place)
                Rs = _rot_between(R_full[:, 1], u) @ R_full
                Rs = Rs / cols(Rs)
                f0 = _cross(Rs @ L["hinge_up"], u)
                if _norm(f0) > 1e-6:
                    f0 = _unit(f0)
                    cos_i = max(-1.0, min(1.0, (l1 * l1 + l2 * l2 - d * d) / (2.0 * l1 * l2)))
                    beta = math.pi - math.acos(cos_i)
                    knee_n = hip_arm + u * l1
                    ankle_n = knee_n + (u * math.cos(beta) - f0 * math.sin(beta)) * l2
                    w_ = min(1.0, tw_ex / math.radians(20.0))
                    w_ = w_ * w_ * (3.0 - 2.0 * w_) * _HIP_CAP[0]
                    ankle_n = ankle + (ankle_n - ankle) * w_
                    if toe_a is not None:
                        toe_a = toe_a + (ankle_n - ankle)
                    ankle = ankle_n
                    d_n = _norm(ankle - hip_arm)
                    u = (ankle - hip_arm) / max(1e-9, d_n)
                    d = max(min_reach, min(reach, d_n))
                    a = (l1 * l1 - l2 * l2 + d * d) / (2.0 * d)
                    h = math.sqrt(max(0.0, l1 * l1 - a * a))
                    pole = _unit(f0 * w_ + pole * (1.0 - w_))
                    pole = _unit(pole - u * float(np.dot(pole, u)))
                    pole = self._hip_rot_limit(pole, u, hip_axes, a, h)
        knee = hip_arm + u * a + pole * h
        if R_hip is not None and not _PAIRED[0]:
            az0, az1, az2, azt = self._A_z
            hz = az0 * float(ankle[0]) + az1 * float(ankle[1]) + az2 * float(ankle[2]) + azt
            if toe_a is not None:
                hz_t = az0 * float(toe_a[0]) + az1 * float(toe_a[1]) + az2 * float(toe_a[2]) + azt
                if hz_t < hz:
                    hz = hz_t
            cone_w = min(1.0, max(0.0, (hz - 3.0) / 12.0))
            cone_w = cone_w * cone_w * (3.0 - 2.0 * cone_w)
            # Precompute hip cone orthonormal frame ONCE for all 3 iterations (exact R_full normalization)
            Rn = R_full / cols(R_full)
            dn = Rn[:, 1]
            rt = Rn @ L["hinge_up"]
            rt = _unit(rt - dn * (float(rt[0]) * float(dn[0]) + float(rt[1]) * float(dn[1]) + float(rt[2]) * float(dn[2])))
            fw = _cross(rt, dn)
            cone_frame = (dn, rt if side == "R" else -rt, fw)
            for _it in range(3 if _HIP_CAP[0] >= 1.0 else 1):     # (each pass would apply the eased cap again)
                knee2, ankle2, toe2, pole2 = self._hip_cone(hip_arm, knee, ankle, toe_a, pole, cone_frame, cone_w)
                if knee2 is knee:
                    break
                if self.own_knees and toe_a is not None:      # (WRC49: on the mat the boot stays as flat as it was)
                    toe2 = ankle2 + (toe_a - ankle)
                knee, ankle, toe_a = knee2, ankle2, toe2
                u = _unit(ankle - hip_arm)
                pole = _unit(pole2 - u * float(np.dot(pole2, u)))
                if _it == 2:
                    break
                pole = self._hip_rot_limit(pole, u, hip_axes, a, h)
                knee = hip_arm + u * a + pole * h
        up, lo, foot, toe = L["names"]
        out[up] = knee - hip_arm
        out[lo] = ankle - knee
        out[up + "#front"] = pole
        if toe_a is not None and _norm(toe_a - ankle) > 1e-6:
            fvec, tw = self._tibia_and_foot(toe_a - ankle, knee - hip_arm, ankle - knee, pole)
            out[lo + "#twist"] = tw
            toe_a = ankle + self._ankle_limit(fvec, ankle - knee, L["ankle_lo"], L["ankle_hi"])
            out[foot] = toe_a - ankle
            out[toe] = None

    @staticmethod
    def _hip_twist_f(p0: float, p1: float, p2: float, t0: float, t1: float, t2: float,
                     y0: float, y1: float, y2: float, h0: float, h1: float, h2: float) -> float:
        """Pure-float thigh twist about its axis (radians) from hip rest frame onto t."""
        c = y0 * t0 + y1 * t1 + y2 * t2
        if c > -0.9999:
            k0, k1, k2 = y1 * t2 - y2 * t1, y2 * t0 - y0 * t2, y0 * t1 - y1 * t0
            kh = (k0 * h0 + k1 * h1 + k2 * h2) / (1.0 + c)
            h0, h1, h2 = (h0 * c + (k1 * h2 - k2 * h1) + k0 * kh,
                          h1 * c + (k2 * h0 - k0 * h2) + k1 * kh,
                          h2 * c + (k0 * h1 - k1 * h0) + k2 * kh)
        f00, f01, f02 = h1 * t2 - h2 * t1, h2 * t0 - h0 * t2, h0 * t1 - h1 * t0
        pt = p0 * t0 + p1 * t1 + p2 * t2
        g0, g1, g2 = p0 - t0 * pt, p1 - t1 * pt, p2 - t2 * pt
        if f00 * f00 + f01 * f01 + f02 * f02 < 1e-12 or g0 * g0 + g1 * g1 + g2 * g2 < 1e-12:
            return 0.0
        cx0, cx1, cx2 = f01 * g2 - f02 * g1, f02 * g0 - f00 * g2, f00 * g1 - f01 * g0
        return math.atan2(cx0 * t0 + cx1 * t1 + cx2 * t2, f00 * g0 + f01 * g1 + f02 * g2)

    def _hip_rot_limit(self, pole, u, hip_axes, a=None, h=None) -> np.ndarray:
        """Keep the hip's rotation within HIP_ROT_MAX (pure-float fast path, zero loop allocations)."""
        lim = math.radians(HIP_ROT_MAX)
        (y0, y1, y2), (h0, h1, h2) = hip_axes
        u0, u1, u2 = _xyz(u)
        p0, p1, p2 = _xyz(pole)
        tw_f = self._hip_twist_f

        def twist_of(x0: float, x1: float, x2: float) -> float:
            if a is None:
                return tw_f(x0, x1, x2, u0, u1, u2, y0, y1, y2, h0, h1, h2)
            t0, t1, t2 = u0 * a + x0 * h, u1 * a + x1 * h, u2 * a + x2 * h
            tn = math.sqrt(t0 * t0 + t1 * t1 + t2 * t2) or 1.0
            return tw_f(x0, x1, x2, t0 / tn, t1 / tn, t2 / tn, y0, y1, y2, h0, h1, h2)

        tw0 = twist_of(p0, p1, p2)
        if abs(tw0) <= lim:
            return pole
        s0, s1, s2 = u1 * p2 - u2 * p1, u2 * p0 - u0 * p2, u0 * p1 - u1 * p0

        def at_f(phi: float):
            cp, sp = math.cos(phi), math.sin(phi)
            return p0 * cp + s0 * sp, p1 * cp + s1 * sp, p2 * cp + s2 * sp

        e = 0.05
        tw_p = twist_of(*at_f(e))
        tw_m = twist_of(*at_f(-e))
        dir_ = 1.0 if abs(tw_p) < abs(tw_m) else -1.0
        if abs(tw0) < math.pi - 0.35:
            dir_ = -1.0 if (tw_p - tw0) * tw0 > 0.0 else 1.0
        best, least, least_tw = None, 0.0, 9.0
        step = dir_ * (math.pi / 8.0)
        for k in range(1, 16):
            phi = k * step
            tw = abs(twist_of(*at_f(phi)))
            if tw <= lim:
                best = phi
                break
            if tw < least_tw:
                least, least_tw = phi, tw
        if best is None:
            return np.array(at_f(least))
        lo, hi = 0.0, best
        for _ in range(5):
            mid = 0.5 * (lo + hi)
            if abs(twist_of(*at_f(mid))) <= lim:
                hi = mid
            else:
                lo = mid
        return np.array(at_f(hi))

    def _hip_cone(self, hip, knee, ankle, toe_a, pole, cone_frame, weight: float = 1.0):
        """Keep the thigh inside the hip's anatomical range (pure-float fast early exit)."""
        down, out_ax, fwd = cone_frame
        kx, ky, kz = float(knee[0]) - float(hip[0]), float(knee[1]) - float(hip[1]), float(knee[2]) - float(hip[2])
        kn = math.sqrt(kx * kx + ky * ky + kz * kz) or 1.0
        tx, ty, tz = kx / kn, ky / kn, kz / kn
        tf = tx * float(fwd[0]) + ty * float(fwd[1]) + tz * float(fwd[2])
        td = tx * float(down[0]) + ty * float(down[1]) + tz * float(down[2])
        to = tx * float(out_ax[0]) + ty * float(out_ax[1]) + tz * float(out_ax[2])
        flex = math.atan2(tf, td)
        abd = math.atan2(to, math.hypot(tf, td))
        sx, sy, sz = float(ankle[0]) - float(knee[0]), float(ankle[1]) - float(knee[1]), float(ankle[2]) - float(knee[2])
        sn = math.sqrt(sx * sx + sy * sy + sz * sz) or 1.0
        bend = math.degrees(math.acos(max(-1.0, min(1.0, (tx * sx + ty * sy + tz * sz) / sn))))
        fmax = HIP_FLEX_STRAIGHT + (self.hip_flex - HIP_FLEX_STRAIGHT) * min(1.0, max(0.0, (bend - 15.0) / 45.0))
        f_hi, f_lo = math.radians(fmax), -math.radians(HIP_EXT_MAX + HIP_EXT_PLANTED * (1.0 - weight))
        mid = (f_hi + (f_lo + 2.0 * math.pi)) * 0.5 - 2.0 * math.pi
        if f_lo <= flex <= f_hi:
            flex_c = flex
        elif flex > f_hi or flex <= mid:
            flex_c = f_hi
        else:
            flex_c = f_lo
        abd_c = max(-math.radians(HIP_ADD_MAX), min(math.radians(HIP_ABD_MAX), abd))
        k_cap = _HIP_CAP[0]
        if k_cap < 1.0:
            flex_c, abd_c = flex + (flex_c - flex) * k_cap, abd + (abd_c - abd) * k_cap
        if abs(flex_c - flex) < 1e-4 and abs(abd_c - abd) < 1e-4:
            return knee, ankle, toe_a, pole
        r = math.cos(abd_c)
        t2 = _unit(fwd * (r * math.sin(flex_c)) + down * (r * math.cos(flex_c)) + out_ax * math.sin(abd_c))
        Rc = _rot_between((tx, ty, tz), t2)
        knee2 = hip + Rc @ (knee - hip)
        ankle2 = hip + Rc @ (ankle - hip)
        toe2 = None if toe_a is None else hip + Rc @ (toe_a - hip)
        return knee2, ankle2, toe2, Rc @ pole

    def _tibia_and_foot(self, fvec, thigh, shin, front):
        """The shin's twist toward the foot's heading and the foot direction capped at FOOT_TURN_MAX."""
        sx, sy, sz = _xyz(shin)
        sn = math.sqrt(sx * sx + sy * sy + sz * sz) or 1.0
        sdx, sdy, sdz = sx / sn, sy / sn, sz / sn
        fx, fy, fz = _xyz(fvec)
        fn = math.sqrt(fx * fx + fy * fy + fz * fz)
        # shin's front perpendicular to shin
        px, py, pz = _xyz(front)
        ps = px * sdx + py * sdy + pz * sdz
        sfx, sfy, sfz = px - sdx * ps, py - sdy * ps, pz - sdz * ps
        sfn = math.sqrt(sfx * sfx + sfy * sfy + sfz * sfz)
        if sfn < 1e-6:
            return fvec, 0.0
        sfx, sfy, sfz = sfx / sfn, sfy / sfn, sfz / sfn
        fs = fx * sdx + fy * sdy + fz * sdz
        fpx, fpy, fpz = fx - sdx * fs, fy - sdy * fs, fz - sdz * fs
        fpn = math.sqrt(fpx * fpx + fpy * fpy + fpz * fpz)
        if fpn < 0.25 * fn:
            return fvec, 0.0
        cx, cy, cz = sfy * fpz - sfz * fpy, sfz * fpx - sfx * fpz, sfx * fpy - sfy * fpx
        psi = math.atan2(cx * sdx + cy * sdy + cz * sdz, sfx * fpx + sfy * fpy + sfz * fpz)
        tx, ty, tz = _xyz(thigh)
        tn = math.sqrt(tx * tx + ty * ty + tz * tz) or 1.0
        bend = math.acos(max(-1.0, min(1.0, (tx * sdx + ty * sdy + tz * sdz) / tn)))
        tib_lim = math.radians(TIBIA_ROT_MAX) * (0.33 + 0.67 * min(1.0, bend / math.radians(60.0)))
        tw = max(-tib_lim, min(tib_lim, psi))
        rest = psi - tw
        lim = math.radians(FOOT_TURN_MAX)
        if abs(rest) > lim:
            back = rest - math.copysign(lim, rest)
            c, s_ = math.cos(-back), math.sin(-back)
            oc = 1.0 - c
            crx, cry, crz = sdy * fz - sdz * fy, sdz * fx - sdx * fz, sdx * fy - sdy * fx
            fvec = np.array((fx * c + crx * s_ + sdx * fs * oc,
                             fy * c + cry * s_ + sdy * fs * oc,
                             fz * c + crz * s_ + sdz * fs * oc))
        return fvec, tw

    def _leg_twist(self, n: str, Rd, dirv, ik) -> np.ndarray:
        """Thigh: turn it about its axis so its knee hinge is square to the bend. Shin: add tibial rotation."""
        tx, ty, tz = _xyz(dirv)
        tn = math.sqrt(tx * tx + ty * ty + tz * tz) or 1.0
        tx, ty, tz = tx / tn, ty / tn, tz / tn
        if n.endswith("UpLeg"):
            f = ik.get(n + "#front")
            if f is None:
                return Rd
            fx, fy, fz = _xyz(f)
            ft = fx * tx + fy * ty + fz * tz
            fx, fy, fz = fx - tx * ft, fy - ty * ft, fz - tz * ft
            fn = math.sqrt(fx * fx + fy * fy + fz * fz)
            if fn < 1e-6:
                return Rd
            fx, fy, fz = fx / fn, fy / fn, fz / fn
            # h_des = unit(t x f)
            dx, dy, dz = ty * fz - tz * fy, tz * fx - tx * fz, tx * fy - ty * fx
            dn = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
            dx, dy, dz = dx / dn, dy / dn, dz / dn
            side = "L" if n.startswith("Left") else "R"
            hu = self._legs[side]["hinge_up"]
            h0, h1, h2 = _xyz(hu)
            # Rn @ hu with column norms (Rd columns are nearly unit; normalize directly)
            (r00, r01, r02), (r10, r11, r12), (r20, r21, r22) = Rd.tolist()
            c0 = math.sqrt(r00 ** 2 + r10 ** 2 + r20 ** 2) or 1.0
            c1 = math.sqrt(r01 ** 2 + r11 ** 2 + r21 ** 2) or 1.0
            c2 = math.sqrt(r02 ** 2 + r12 ** 2 + r22 ** 2) or 1.0
            h0 /= c0
            h1 /= c1
            h2 /= c2
            hx = r00 * h0 + r01 * h1 + r02 * h2
            hy = r10 * h0 + r11 * h1 + r12 * h2
            hz = r20 * h0 + r21 * h1 + r22 * h2
            cx, cy, cz = hy * dz - hz * dy, hz * dx - hx * dz, hx * dy - hy * dx
            phi = math.atan2(cx * tx + cy * ty + cz * tz, hx * dx + hy * dy + hz * dz)
        else:
            phi = float(ik.get(n + "#twist", 0.0))
        if abs(phi) < 1e-5:
            return Rd
        c, s_ = math.cos(phi), math.sin(phi)
        oc = 1.0 - c
        Rt = np.array((
            (c + tx * tx * oc, tx * ty * oc - tz * s_, tx * tz * oc + ty * s_),
            (ty * tx * oc + tz * s_, c + ty * ty * oc, ty * tz * oc - tx * s_),
            (tz * tx * oc - ty * s_, tz * ty * oc + tx * s_, c + tz * tz * oc),
        ))
        return Rt @ Rd

    def _ankle_limit(self, fvec, shin, lo: float, hi: float) -> np.ndarray:
        """Keep the ankle inside what a booted ankle can do (pure-float fast path)."""
        fx, fy, fz = _xyz(fvec)
        n_f = math.sqrt(fx * fx + fy * fy + fz * fz) or 1.0
        sx, sy, sz = _xyz(shin)
        sn = math.sqrt(sx * sx + sy * sy + sz * sz) or 1.0
        sdx, sdy, sdz = sx / sn, sy / sn, sz / sn
        fdx, fdy, fdz = fx / n_f, fy / n_f, fz / n_f
        dot_ = fdx * sdx + fdy * sdy + fdz * sdz
        a = math.acos(max(-1.0, min(1.0, dot_)))
        if lo <= a <= hi:
            return fvec
        px, py, pz = fdx - sdx * dot_, fdy - sdy * dot_, fdz - sdz * dot_
        pn = math.sqrt(px * px + py * py + pz * pz)
        if pn < 1e-6:
            return fvec
        a2 = min(hi, max(lo, a))
        ca, sa = math.cos(a2) * n_f, (math.sin(a2) / pn) * n_f
        return np.array((sdx * ca + px * sa, sdy * ca + py * sa, sdz * ca + pz * sa))

    def _model_foot_dir(self, fdir, shin_up, drop: float) -> np.ndarray:
        """The figure's ankle -> toe direction turned down by `drop` about the foot's own side axis,
        so it aims the model's (steeper) ankle -> ball bone."""
        f = _unit(np.asarray(fdir, float))
        ax = _cross(f, self._up_a)
        if _norm(ax) < 0.2:                   # foot pointing straight up / down
            ax = _cross(f, np.asarray(shin_up, float))
        n_ = _norm(ax)
        if n_ < 1e-6:
            return f
        ax = ax / n_
        c, s_ = math.cos(-drop), math.sin(-drop)           # about (foot x up): negative turns it down
        return f * c + _cross(ax, f) * s_ + ax * float(np.dot(ax, f)) * (1.0 - c)

    def arm_reach(self, side: str = "R") -> float:
        """Total model shoulder-to-wrist reach (upper arm + forearm) in figure-space inches."""
        A = self._arms[side]
        sc = float(np.linalg.norm(self.A[:3, 0]))
        return float((A["l1"] + A["l2"]) * sc)

    def leg_info(self, joints: dict, side: str = "R"):
        """(hip, thigh length, shin length) of the MODEL's leg for this pose, in figure space / inches."""
        P = self.bone_mats(joints)
        L = self._legs[side]
        sc = float(np.linalg.norm(self.A[:3, 0]))
        hip = (self.A @ P[self.idx[L["names"][0]]])[:3, 3].copy()
        return hip, L["l1"] * sc, L["l2"] * sc

    def model_feet(self, joints: dict, look=None) -> dict:
        """Where the MODEL's feet are for this pose (figure space, before grounding):
        {"L"/"R": (ankle, toe)} from its LeftFoot / LeftToeBase bone heads."""
        P = self._leg_mats(joints, look)
        out = {}
        for side, (_up, _lo, foot, toe) in ((s_, self._legs[s_]["names"]) for s_ in ("L", "R")):
            out[side] = ((self.A @ P[self.idx[foot]])[:3, 3].copy(), (self.A @ P[self.idx[toe]])[:3, 3].copy())
        return out

    def cycle_in(self, clip: str = "walk", samples: int = 48, sampler=None) -> float:
        """Body travel per cycle of a locomotion clip ON THIS MODEL (its own leg lengths): the
        backward sweep of the supporting (lower) foot, summed over the cycle. Feet don't skate when
        the cycle phase advances by distance travelled / this."""
        cache = self.__dict__.setdefault("_cycle_in", {})
        if clip in cache:
            return cache[clip]
        if sampler is None:
            from render3d import poses as P
            sampler = {"walk": P.walk, "run": P.run}.get(clip)     # what the live gait actually plays
        fl, fr = self.idx["LeftFoot"], self.idx["RightFoot"]
        pts = []
        for i in range(samples):
            P = self.bone_mats(sampler(i / samples) if sampler is not None else self.clip_joints(clip, i / samples, True))
            pts.append(((self.A @ P[fl])[:3, 3], (self.A @ P[fr])[:3, 3]))
        tot = 0.0
        for i in range(samples):
            a0, b0 = pts[i]
            a1, b1 = pts[(i + 1) % samples]
            tot += -((a1[1] - a0[1]) if a0[2] < b0[2] else (b1[1] - b0[1]))
        cache[clip] = max(8.0, tot)
        floors = self.__dict__.setdefault("gait_floor", {})
        floors[clip] = float(min(min(a[2], b[2]) for a, b in pts))     # lowest ankle over the cycle
        return cache[clip]

    def model_hands(self, joints: dict, look=None) -> dict:
        """Where the MODEL's hands (wrists) are for this pose (figure space, before grounding):
        {"L"/"R": wrist_xyz}."""
        P = self.bone_mats(joints, look)
        out = {}
        for side, (_up, _lo, hd) in ((s_, self._arms[s_]["names"]) for s_ in ("L", "R")):
            out[side] = (self.A @ P[self.idx[hd]])[:3, 3].copy()
        return out

    def _ensure_skin_cache(self) -> None:
        if getattr(self, "_skin_cache_ready", False):
            return
        M = self.rest_inv @ self.Ainv
        for ids, piv, k in getattr(self, "anatomy", ()):
            Sc = np.eye(4)
            Sc[:3, :3] = k
            Sc[:3, 3] = piv - k @ piv
            M[ids] = M[ids] @ Sc
        self._rest_inv_Ainv_anat = M
        self._A_R = self.A[:3, :3].copy()
        self._A_t = self.A[:3, 3].copy()
        p4_all = np.hstack([self.pos.astype(np.float64), np.ones((len(self.pos), 1), dtype=np.float64)])

        def _pack(sub):
            sub = np.asarray(sub, dtype=np.int64)
            return (np.ascontiguousarray(p4_all[sub]),
                    np.ascontiguousarray(self.bi[sub]),
                    np.ascontiguousarray(self.bw[sub].astype(np.float64)))

        packs = {"body": _pack(self._sub)}
        if self._foot_sub:
            fl = self._foot_sub.get("L")
            fr = self._foot_sub.get("R")
            if fl is not None:
                packs["L"] = _pack(fl)
            if fr is not None:
                packs["R"] = _pack(fr)
            both = [v for v in (fl, fr) if v is not None]
            if both:
                fcat = np.concatenate(both)
                packs["LR"] = _pack(fcat)
                packs["all"] = _pack(np.concatenate([self._sub, fcat]))
        self._zpacks = packs
        if "_legs" not in self.__dict__:                                  # a man first drawn on the mat: nothing has posed him yet
            from render3d import poses as P
            self.bone_mats(P.getup(1.0))
        self._l_foot_i = self.idx[self._legs["L"]["names"][2]]
        self._l_toe_i = self.idx[self._legs["L"]["names"][3]]
        self._r_foot_i = self.idx[self._legs["R"]["names"][2]]
        self._r_toe_i = self.idx[self._legs["R"]["names"][3]]
        self._l_hand_i = self.idx[self._arms["L"]["names"][2]]
        self._r_hand_i = self.idx[self._arms["R"]["names"][2]]
        self._head_i = self.idx.get("Head", -1)
        self._skin_cache_ready = True

    @staticmethod
    def _min_z(S: np.ndarray, pack) -> float:
        p4, bi, bw = pack
        Sz = np.ascontiguousarray(S[:, 2, :], dtype=np.float64)
        z = (bw[:, 0] * np.einsum("ij,ij->i", Sz[bi[:, 0]], p4)
             + bw[:, 1] * np.einsum("ij,ij->i", Sz[bi[:, 1]], p4)
             + bw[:, 2] * np.einsum("ij,ij->i", Sz[bi[:, 2]], p4)
             + bw[:, 3] * np.einsum("ij,ij->i", Sz[bi[:, 3]], p4))
        return float(z.min())

    def skin_mats(self, joints: dict, ground: bool = True, look=None, feet=None, hands=None,
                  state: dict | None = None, now: float = 0.0, limit: bool = True,
                  ground_on: tuple | None = None) -> np.ndarray:
        """World(figure)-space skinning matrices (n, 4, 4): rest world vertex -> posed figure space.
        state / now: per-wrestler memory for the joint speed limit (None: no limit).
        ground_on (WRC6.1, the run): the planted boots ("L", "R") to ground on; () = both feet are in
        the air, so the body keeps the last grounded height (a run's flight)."""
        self._step_mem = self._step_memory(state, now)
        try:
            posed = self.bone_mats(joints, look, feet, hands)
        finally:
            self.walk_reach, self._step_mem, self.own_knees, self.palms = 0.0, None, False, None
        if state is not None and MAX_JOINT_DEG_PER_S:
            posed = self.limit_speed(posed, state, now, limit)
        self._ensure_skin_cache()
        AR, At = self._A_R, self._A_t
        self.last_feet = {
            "L": (AR @ posed[self._l_foot_i, :3, 3] + At, AR @ posed[self._l_toe_i, :3, 3] + At),
            "R": (AR @ posed[self._r_foot_i, :3, 3] + At, AR @ posed[self._r_toe_i, :3, 3] + At),
        }
        self.last_hands = {
            "L": AR @ posed[self._l_hand_i, :3, 3] + At,
            "R": AR @ posed[self._r_hand_i, :3, 3] + At,
        }
        S = self.A @ posed @ self._rest_inv_Ainv_anat
        if ground:
            az0, az1, az2, azt = self._A_z
            hp = posed[self._hips_idx, :3, 3]
            hips_z = az0 * float(hp[0]) + az1 * float(hp[1]) + az2 * float(hp[2]) + azt
            if self._head_i >= 0:
                hdp = posed[self._head_i, :3, 3]
                head_z = az0 * float(hdp[0]) + az1 * float(hdp[1]) + az2 * float(hdp[2]) + azt
            else:
                head_z = hips_z + 30.0
            upright = (head_z - hips_z) > 12.0
            packs = self._zpacks
            run_dz = state.get("run_dz") if state is not None else None
            if ground_on == () and run_dz is not None and hips_z > 22.0 and upright and "LR" in packs:
                dz = max(run_dz, -self._min_z(S, packs["LR"]))
                S[:, 2, 3] += dz
                self.last_ground_dz = dz
                return S
            if not upright:
                pack = packs.get("all", packs["body"])
            elif ground_on and hips_z > 22.0 and self._foot_sub:
                if len(ground_on) == 1 and ground_on[0] in packs:
                    pack = packs[ground_on[0]]
                else:
                    pack = packs.get("LR", packs["body"])
            elif hips_z > 22.0 and self._foot_sub:
                ank_l_z = float(self.last_feet["L"][0][2])
                ank_r_z = float(self.last_feet["R"][0][2])
                if abs(ank_l_z - ank_r_z) > 3.5:
                    pack = packs.get("L" if ank_l_z <= ank_r_z else "R", packs["body"])
                else:
                    pack = packs.get("LR", packs["body"])
            else:
                pack = packs["body"]
            zmin = self._min_z(S, pack)
            dz = -zmin
            if state is not None and now is not None:
                prev, pt = state.get("ground_dz"), state.get("ground_dz_t")
                if prev is not None and pt is not None and 0.0 < now - pt < 0.1 and abs(prev - dz) < GROUND_SNAP_IN:
                    step = GROUND_DROP_RATE * (now - pt)
                    if dz < prev:
                        dz = max(dz, prev - step)
                state["ground_dz"], state["ground_dz_t"] = dz, now
            S[:, 2, 3] += dz
            self.last_ground_dz = dz
            if ground_on is not None and state is not None:
                state["run_dz"] = dz
        else:
            self.last_ground_dz = 0.0
        return S

    # --- WRC49: on the mat ------------------------------------------------------------------------------------------
    hip_flex = HIP_FLEX_MAX
    arm_rot = ARM_ROT_MAX

    def _mat_packs(self) -> dict:
        """Vertices of the parts that touch the mat."""
        got = self.__dict__.get("_mat_pk")
        if got is None:
            self._ensure_skin_cache()
            joint = lambda n: float((self.A @ self.rest[self.idx[n]])[2, 3])
            parts = {"trunk": self._dom(("Hips", "Spine", "Spine1", "Spine2", "LeftUpLeg", "RightUpLeg"))
                     & (self.pos[:, 2] > joint("LeftUpLeg") - 9.0)}
            for s, pre in (("L", "Left"), ("R", "Right")):
                z = joint(pre + "Leg")
                parts["knee" + s] = self._dom((pre + "UpLeg", pre + "Leg")) & (np.abs(self.pos[:, 2] - z) < 4.0)
                parts["foot" + s] = self._dom((pre + "Foot", pre + "ToeBase", pre + "Leg")) & (self.pos[:, 2] < 0.6 * z)
                sole = self._dom((pre + "Foot", pre + "ToeBase")) & (self.pos @ self.A[2, :3] + self.A[2, 3] < 1.0)
                ank, toe = ((self.A @ self.rest[self.idx[pre + n]])[:3, 3] for n in ("Foot", "ToeBase"))
                along = (self.pos @ self.A[:3, :3].T + self.A[:3, 3]) @ (_unit(toe - ank) * (1.0, 1.0, 0.0))
                parts["heel" + s] = sole & (along < np.quantile(along[sole], 0.25))
                parts["toes" + s] = sole & (along > np.quantile(along[sole], 0.75))
                parts["hand" + s] = self._dom((pre + "Hand",))
                parts["fore" + s] = self._dom((pre + "ForeArm",))
            p4 = np.hstack([self.pos.astype(np.float64), np.ones((len(self.pos), 1))])
            got = self._mat_pk = {}
            for k, m in parts.items():
                ids = np.nonzero(m)[0]
                ids = ids[::max(1, len(ids) // (240 if k == "trunk" else 90))]
                got[k] = (np.ascontiguousarray(p4[ids]), np.ascontiguousarray(self.bi[ids]),
                          np.ascontiguousarray(self.bw[ids].astype(np.float64)))
        return got

    def _hip_tilt(self) -> float:
        """Degrees this model's thigh bones lean ahead of its pelvis at rest: the hip's range counts from the pelvis."""
        got = self.__dict__.get("_hip_lean")
        if got is None:
            W = lambda n: (self.A @ self.rest[self.idx[n]])[:3]
            right = _unit(W("RightUpLeg")[:, 3] - W("LeftUpLeg")[:, 3])
            up = W("Spine")[:, 3] - W("Hips")[:, 3]
            up = _unit(up - right * float(up @ right))
            ahead = np.cross(up, right)
            if float(ahead @ (W("LeftToeBase")[:, 3] - W("LeftFoot")[:, 3])) < 0.0:
                ahead = -ahead
            d = _unit(W("LeftUpLeg")[:, 1])
            got = self._hip_lean = math.degrees(math.atan2(float(d @ ahead), -float(d @ up)))
        return got

    def _raw(self, joints, look=None, feet=None, hands=None, palms=None):
        """(posed bones, skin matrices) as posed, not grounded."""
        self.own_knees, self.palms, self.hip_flex, self.arm_rot = True, palms, HIP_FLEX_MAT - self._hip_tilt(), ARM_ROT_MAT
        try:
            posed = self.bone_mats(joints, look, feet, hands)
        finally:
            self.own_knees, self.palms, self.hip_flex, self.arm_rot = False, None, HIP_FLEX_MAX, ARM_ROT_MAX
        return posed, self.A @ posed @ self._rest_inv_Ainv_anat

    def _mat_heights(self) -> dict:
        """How far this body is lifted off its pose to sit, lie on its front, kneel and stand on the mat (inches)."""
        got = self.__dict__.get("_mat_h")
        if got is None:
            from render3d import getup_moves as GM, mat_motion as MM, poses as P
            pk = self._mat_packs()
            low = lambda j, *parts: -min(self._min_z(self._raw(j)[1], pk[p]) for p in parts)
            stand = P.getup(1.0)
            got = self._mat_h = {"sit": low(MM.seated(), "trunk"), "prone": low(MM.lie(0.0, 0.5, 0, True), "trunk"),
                                 "kneel": low(GM.pose("front_l", GM.ON_KNEES)[0], "kneeL", "kneeR"),
                                 "stand": low(stand, "footL", "footR"), "stand_z": float(stand["pelvis"][2])}
        return got

    def mat_skin(self, joints: dict, on: dict, state: dict, now: float, look=None) -> np.ndarray:
        """WRC49: a man who lies, sits up or gets up, held by what touches the mat. His seat, knees or boots set how high
        he is; the hands that carry him are put flat on the mat and the boots down on it, on this body's own arms and
        legs. on: recovery.holds."""
        self._ensure_skin_cache()
        pk = self._mat_packs()
        posed, S = self._raw(joints, look)
        at = lambda b: self._A_R @ posed[self.idx[b], :3, 3] + self._A_t
        fig = {n: np.asarray(joints[n], float) for n in ("anL", "anR", "toL", "toR", "haL", "haR", "knL", "knR", "hipL", "hipR", "shL", "shR", "elL", "elR")}
        z, k = float(joints["pelvis"][2]), float(on["k"])
        lying = -min(self._min_z(S, pk[p]) for p in ("trunk", "kneeL", "kneeR"))
        up = lying
        if k > 0.0:
            H = self._mat_heights()
            up = float(np.interp(z, (4.2, 18.4, H["stand_z"]), (H[on["from"]], H["kneel"], H["stand"])))
            up = lying + (up - lying) * (k * k * (3.0 - 2.0 * k))
        was, when = state.get("ground_dz"), state.get("ground_dz_t")
        settling = was is not None and when is not None and 0.0 <= now - when < 0.1
        step = MAT_SETTLE_RATE * (now - when) if settling else 0.0        # out of a fall, he settles
        if settling:
            up = max(was - step, min(was + step, up))
        elif "last_clip" in state and k < 1.0:                             # out of a throw: from how it left him, whatever is lowest
            up = max(up, -min(self._min_z(S, p) for p in pk.values()))
        state["ground_dz"], state["ground_dz_t"] = up, now
        feet, legs = {}, on.get("legs") or {}
        for s, pre in (("L", "Left"), ("R", "Right")):
            ank, toe = at(pre + "Foot"), at(pre + "ToeBase")
            if s in legs:
                down, given = legs[s]
            else:
                h = min(float(fig["an" + s][2]) - 2.8, float(fig["to" + s][2]) - 1.3)
                down, given = max(0.0, min(1.0, 1.5 - h / 4.0)), 0.0
            low = self._min_z(S, pk["foot" + s]) + up
            drop = low * down if low > 0.0 else low
            had = state.get("mat_drop" + s)
            if settling and had is not None and drop > 0.0:       # (a boot held off the mat as he lay comes down, it doesn't snap)
                drop = max(0.0, had - step, min(had + step, drop))
            state["mat_drop" + s] = drop
            to = ank + np.array((given * (fig["an" + s][0] - ank[0]), given * (fig["an" + s][1] - ank[1]), -drop))
            if given > 0.0:                                       # a boot put down points the way it is meant to
                G, L = self._fig_to_arm_rot, self._legs[s]
                aim = self._model_foot_dir(G @ (fig["to" + s] - fig["an" + s]), G @ (fig["kn" + s] - fig["an" + s]), L["foot_drop"])
                toe = toe + (ank + self._A_R @ aim * L["lf"] - toe) * given
            feet[s] = (to, toe + (to - ank), fig["kn" + s] - 0.5 * (fig["hip" + s] + fig["an" + s]))
        hands, flat = {}, {}
        for s, pre in (("L", "Left"), ("R", "Right")):
            hand = at(pre + "Hand")
            pole = fig["el" + s] - 0.5 * (fig["sh" + s] + fig["ha" + s])
            if s in on["palms"]:
                w, p, way = on["palms"][s]
                hands[s] = [hand + (np.array((p[0], p[1], p[2] - up)) - hand) * w, pole]
                flat[s] = (w, way)
            elif s in (on.get("rests") or {}):
                w, leg, where = on["rests"][s]
                pl = "Left" if leg == "L" else "Right"
                kn, hp = at(pl + "Leg"), at(pl + "UpLeg")
                p = kn + (hp - kn) * (0.10 if where == "knee" else 0.42) + np.array((0.0, -1.0, KNEE_REST_IN))
                hands[s] = [hand + (p - hand) * w, pole]
                flat[s] = (0.8 * w, (0.25 if s == "R" else -0.25, 1.0, 0.0))
            else:
                hands[s] = [hand - np.array((0.0, 0.0, min(0.0, self._min_z(S, pk["hand" + s]) + up))), pole]
        for s, pre in (("L", "Left"), ("R", "Right")):        # a hand comes to where it carries him, and leaves it, in its own time
            hand = at(pre + "Hand")
            off, had = hands[s][0] - hand, state.get("mat_off" + s)
            if settling and had is not None and _norm(hands[s][0] - had[1]) > step * MAT_HAND_RATE:      # (a planted one stays)
                far = _norm(off - had[0])
                off = had[0] + (off - had[0]) * min(1.0, step * MAT_HAND_RATE / max(1e-6, far))
                hands[s][0] = hand + off
            state["mat_off" + s] = (off, hands[s][0])
        self._step_mem = None
        for again in (True, True, False):
            posed, S = self._raw(joints, look, feet, {s: (tuple(p), tuple(q)) for s, (p, q) in hands.items()}, flat or None)
            if not again:
                break
            # nothing goes into the mat: seat and knees lift all of him, a hand or a boot only itself
            sunk = max(0.0, -up - min(self._min_z(S, pk[p]) for p in ("trunk", "kneeL", "kneeR"))) if k > 0.0 else 0.0
            deep = {(d, s): -up - sunk - self._min_z(S, pk[n + s]) for n, d in (("hand", 0), ("foot", 1)) for s in "LR"}
            up += sunk
            state["ground_dz"] = up
            for s in "LR":
                hands[s][0] = hands[s][0] + np.array((0.0, 0.0, max(0.0, deep[0, s]) - (sunk * flat[s][0] if s in on["palms"] else 0.0)))
                lift = np.array((0.0, 0.0, max(0.0, deep[1, s]) - sunk * (legs[s][0] if s in legs else 1.0)))
                tip = np.zeros(3)
                if s in legs and fig["to" + s][1] - fig["an" + s][1] > 3.0:       # a boot that stands lies flat on its own sole
                    flat_by = self._min_z(S, pk["heel" + s]) - self._min_z(S, pk["toes" + s])
                    tip[2] = 0.6 * max(-1.5, min(1.5, flat_by)) * legs[s][0] * legs[s][1]
                feet[s] = (feet[s][0] + lift, feet[s][1] + lift + tip, feet[s][2])
        if MAX_JOINT_DEG_PER_S:
            self.joint_cap = MAT_JOINT_DEG_PER_S if legs else MAX_JOINT_DEG_PER_S
            posed = self.limit_speed(posed, state, now, True)
            self.joint_cap = MAX_JOINT_DEG_PER_S
            self._mat_pushes(posed, up)
        A, At = self._A_R, self._A_t
        self.last_feet = {"L": (A @ posed[self._l_foot_i, :3, 3] + At, A @ posed[self._l_toe_i, :3, 3] + At),
                          "R": (A @ posed[self._r_foot_i, :3, 3] + At, A @ posed[self._r_toe_i, :3, 3] + At)}
        self.last_hands = {"L": A @ posed[self._l_hand_i, :3, 3] + At, "R": A @ posed[self._r_hand_i, :3, 3] + At}
        S = self.A @ posed @ self._rest_inv_Ainv_anat
        S[:, 2, 3] += up
        self.last_ground_dz = up
        self.walk_reach = 0.0
        return S

    def _mat_pushes(self, posed, up: float) -> None:
        """WRC49: an arm, a hand or a boot still on its way when the speed limit held it back is bent (a boot: lifted) by the
        mat, not let through it. (Only as drawn: the limit goes on from its own pose, or the two would hold each other up.)"""
        pk, S = self._mat_packs(), self.A @ posed @ self._rest_inv_Ainv_anat
        A_R = self._A_R / np.linalg.norm(self._A_R, axis=0)
        armL, armR = ("LeftArm", "LeftForeArm", "LeftHand"), ("RightArm", "RightForeArm", "RightHand")
        for part, bones in (("foreL", armL), ("foreR", armR), ("handL", ("LeftHand",)), ("handR", ("RightHand",)),
                            ("handL", armL), ("handR", armR),            # a wrist bent as far as it goes: the arm comes up
                            ("footL", ("LeftFoot", "LeftToeBase")), ("footR", ("RightFoot", "RightToeBase")),
                            # (the ankle gives a little, then the leg lifts it: bent far, a boot twists)
                            ("footL", ("LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase")),
                            ("footR", ("RightUpLeg", "RightLeg", "RightFoot", "RightToeBase"))):
            ids, left = [self.idx[b] for b in bones], ANKLE_GIVE if len(bones) == 2 else MAT_BEND
            p4, bi, bw = pk[part]
            b0 = ids[0]
            if len(bones) == 1:
                f, h = posed[int(self.parents[b0]), :3, 1], posed[b0, :3, 1]
                left = min(left, WRIST_BEND - math.acos(max(-1.0, min(1.0, float(f @ h) / (_norm(f) * _norm(h))))))
            for _ in range(4):
                if self._min_z(S, pk[part]) + up > -0.4 or left <= 0.0:
                    break
                X = sum(bw[:, k, None] * np.einsum("nij,nj->ni", S[bi[:, k]], p4)[:, :3] for k in range(4))
                i = int(np.argmin(X[:, 2]))
                swing = ids
                if bones in (armL, armR):                           # from the shoulder or the elbow: whichever swings him less
                    d = [(X[i] - (self._A_R @ posed[b, :3, 3] + self._A_t))[:2] for b in ids[:2]]
                    swing = ids[1:] if math.hypot(*d[1]) > math.hypot(*d[0]) else ids
                b0 = swing[0]
                r = X - (self._A_R @ posed[b0, :3, 3] + self._A_t)
                far = math.hypot(float(r[i, 0]), float(r[i, 1]))
                if far < 0.5:
                    break
                a = min(left, 0.35, float(-up - X[i, 2]) / far)
                left -= a
                R = A_R.T @ _spin(np.array((r[i, 1] / far, -r[i, 0] / far, 0.0)), a) @ A_R
                at = posed[b0, :3, 3].copy()
                for b in swing:
                    posed[b, :3, :3] = R @ posed[b, :3, :3]
                    posed[b, :3, 3] = at + R @ (posed[b, :3, 3] - at)
                    S[b] = self.A @ posed[b] @ self._rest_inv_Ainv_anat[b]

    def clip_joints(self, clip: str, u: float, loop: bool, smooth: bool = True) -> dict | None:
        j = self._clip_joints(clip, u, loop, smooth)
        if j is not None and clip == "stance" and STANCE_UPRIGHT_DEG:
            # a fighter's stance, more upright than the lock-up-ready crouch the clip was made for,
            # so two men squared up leave room for a punch to travel
            from render3d.alive import UPPER, _pitch_about
            j = {n: list(v) for n, v in j.items()}
            _pitch_about(j, UPPER, list(j["pelvis"]), -math.radians(STANCE_UPRIGHT_DEG))
            if STANCE_GUARD:
                guard_pose(j, STANCE_GUARD)
        return j

    def _clip_joints(self, clip: str, u: float, loop: bool, smooth: bool = True) -> dict | None:
        frames = self.clips.get(clip)
        if not frames:
            return None
        n = len(frames)
        if not smooth:
            i = int(u * n) % n if loop else min(n - 1, max(0, int(round(u * (n - 1)))))
            return frames[i]
        f = (u * n) % n if loop else min(n - 1.0, max(0.0, u * (n - 1)))
        i0 = int(math.floor(f))
        i1 = (i0 + 1) % n if loop else min(n - 1, i0 + 1)
        t = f - i0
        a, b = frames[i0], frames[i1]
        return {k: [a[k][c] * (1.0 - t) + b[k][c] * t for c in range(3)] for k in a}


# ---- GPU side ------------------------------------------------------------------------------------
HAND_POSES: dict[str, tuple[float, float]] = {
    "open": (0.0, 0.0),
    "grip": (0.55, 0.55),
    "fist": (1.0, 1.0),
}
FACIAL_EXPRESSIONS: tuple[str, ...] = ("neutral", "grit", "pain", "roar", "exhausted")
USE_DQ_SKINNING: bool = True    # AAA-3: GPU Dual-Quaternion skinning eliminates shoulder/wrist candy-wrapper pinch!


def _rig_anatomy_mats32(rig) -> tuple[np.ndarray, np.ndarray, bytes]:
    """Build constant (32,4,4) rest-space anatomy scale matrices `Sc`, their inverses `Sc_inv`,
    and GL column-major bytes so DQ skinning preserves exact head/hand/foot proportions!"""
    sc = np.broadcast_to(np.eye(4, dtype=np.float64), (32, 4, 4)).copy()
    sc_inv = np.broadcast_to(np.eye(4, dtype=np.float64), (32, 4, 4)).copy()
    for ids, piv, k in getattr(rig, "anatomy", ()):
        M = np.eye(4, dtype=np.float64)
        M[:3, :3] = k
        M[:3, 3] = piv - k @ piv
        M_inv = np.linalg.inv(M)
        for bi in ids:
            if 0 <= int(bi) < 32:
                sc[int(bi)] = sc[int(bi)] @ M
                sc_inv[int(bi)] = M_inv @ sc_inv[int(bi)]
    gl_bytes = np.ascontiguousarray(sc.astype(np.float32).transpose(0, 2, 1), dtype="f4").tobytes()
    return sc.astype(np.float32), sc_inv.astype(np.float32), gl_bytes


def _skin_mats_to_dq32(mats: np.ndarray, sc_inv: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Convert up to 32 (4,4) bone skin matrices to unit dual quaternions (dq_real, dq_dual) of shape (32, 4).
    When `sc_inv` is provided, removes rest-space anatomy scale first so `S = S_rigid @ Sc` is exact."""
    from render3d.rig_solver import skin_mats_to_dual_quats
    n = min(32, len(mats))
    padded = np.broadcast_to(np.eye(4, dtype=np.float32), (32, 4, 4)).copy()
    padded[:n] = mats[:n]
    if sc_inv is not None:
        padded = padded @ sc_inv
    r, d, _sc = skin_mats_to_dual_quats(padded)
    return r[:32].astype(np.float32), d[:32].astype(np.float32)


# WRC44.1: a hand on its way from open through half closed (0.5) to a fist (1)
_CLOSING = """
vec3 closing(float f, vec3 half_way, vec3 fist) { return half_way * (4.0 * f * (1.0 - f)) + fist * (f * (2.0 * f - 1.0)); }
"""
VS = """
#version 330
""" + _CLOSING + """
uniform mat4 u_vp;
uniform mat4 u_model;
uniform mat4 u_bones[32];
uniform mat4 u_scale[32];
uniform vec4 u_dq_real[32];
uniform vec4 u_dq_dual[32];
uniform float u_use_dq;
uniform mat4 u_light_vp;
uniform vec3 u_dangle[3];
uniform vec3 u_fist;          // fist amount per hand channel: (none, left, right)
in vec3 in_pos; in vec3 in_norm; in vec2 in_uv; in vec4 in_bi; in vec4 in_bw; in float in_ao; in float in_dangle;
in float in_dch; in vec3 in_half; in float in_fch; in float in_lin; in vec3 in_fist; in vec3 in_nhalf; in vec3 in_nfist;
out vec3 v_n; out vec2 v_uv; out float v_ao; out vec4 v_shadow; out vec3 v_world; out vec3 v_rest;
void skin_dq32(in vec3 p, in vec3 n, in vec4 ji_f, in vec4 w, out vec3 po, out vec3 no) {
    ivec4 ji = ivec4(ji_f + 0.5);
    vec4 r0 = u_dq_real[ji.x], d0 = u_dq_dual[ji.x];
    vec4 r1 = u_dq_real[ji.y], d1 = u_dq_dual[ji.y];
    vec4 r2 = u_dq_real[ji.z], d2 = u_dq_dual[ji.z];
    vec4 r3 = u_dq_real[ji.w], d3 = u_dq_dual[ji.w];
    if (dot(r0, r1) < 0.0) { r1 = -r1; d1 = -d1; }
    if (dot(r0, r2) < 0.0) { r2 = -r2; d2 = -d2; }
    if (dot(r0, r3) < 0.0) { r3 = -r3; d3 = -d3; }
    vec4 br = r0 * w.x + r1 * w.y + r2 * w.z + r3 * w.w;
    vec4 bd = d0 * w.x + d1 * w.y + d2 * w.z + d3 * w.w;
    float il = 1.0 / max(length(br), 1e-6);
    br *= il; bd *= il;
    po = p + 2.0 * cross(br.xyz, cross(br.xyz, p) + br.w * p)
           + 2.0 * (br.w * bd.xyz - bd.w * br.xyz + cross(br.xyz, bd.xyz));
    no = n + 2.0 * cross(br.xyz, cross(br.xyz, n) + br.w * n);
}
void main() {
    float f = u_fist[int(in_fch + 0.5)];
    vec3 p0 = in_pos + closing(f, in_half, in_fist);
    vec3 n0 = (f > 0.0) ? normalize(in_norm + closing(f, in_nhalf - in_norm, in_nfist - in_norm)) : in_norm;
    vec3 sp, sn;
    if (u_use_dq > 0.5) {
        ivec4 ji = ivec4(in_bi + 0.5);
        mat4 Sc = u_scale[ji.x] * in_bw.x + u_scale[ji.y] * in_bw.y
                + u_scale[ji.z] * in_bw.z + u_scale[ji.w] * in_bw.w;
        vec3 ps = (Sc * vec4(p0, 1.0)).xyz;
        vec3 ns = mat3(Sc) * n0;
        skin_dq32(ps, ns, in_bi, in_bw, sp, sn);
        if (in_lin > 0.001) {      // the shoulder and armpit: blended straight (see LiveRig.linear_skin)
            mat4 S = u_bones[ji.x] * in_bw.x + u_bones[ji.y] * in_bw.y
                   + u_bones[ji.z] * in_bw.z + u_bones[ji.w] * in_bw.w;
            sp = mix(sp, (S * vec4(p0, 1.0)).xyz, in_lin);
            sn = mix(sn, mat3(S) * n0, in_lin);
        }
    } else {
        mat4 S = u_bones[int(in_bi.x)] * in_bw.x + u_bones[int(in_bi.y)] * in_bw.y
               + u_bones[int(in_bi.z)] * in_bw.z + u_bones[int(in_bi.w)] * in_bw.w;
        sp = (S * vec4(p0, 1.0)).xyz;
        sn = mat3(S) * n0;
    }
    vec4 p = u_model * vec4(sp, 1.0);
    p.xyz += u_dangle[int(in_dch + 0.5)] * in_dangle;
    v_world = p.xyz;
    v_rest = in_pos;
    v_n = normalize(mat3(u_model) * sn);
    v_uv = in_uv;
    v_ao = in_ao;
    v_shadow = u_light_vp * p;
    gl_Position = u_vp * p;
}
"""
FS = """
#version 330
uniform sampler2D u_tex;
uniform vec3 u_l0; uniform vec3 u_l1; uniform vec3 u_l2;
uniform vec3 u_view;
uniform vec4 u_tint;
uniform sampler2DShadow u_shadow_map;
uniform vec3 u_arena_key;    // the arena key light (the one that casts the ring's shadows)
uniform float u_shadow_on;
uniform float u_toon;        // 0 = smooth realistic .. 1 = crisp 3-band arcade cel shading
uniform float u_sat;         // saturation multiplier (1.0 normal, ~1.22 vibrant arcade)
uniform float u_rim;         // dramatic arcade rim-light boost
uniform float u_contour;     // soft dark Fresnel contour strength (0 = none, 1 = bold sprite edge)
uniform float u_sweat;       // 0..1 progressive match sweat sheen (GGX specular)
uniform sampler2D u_surf;    // WRC43: normal x, y | roughness | 1 - metal, from the wrestler's own model
in vec3 v_n; in vec2 v_uv; in float v_ao; in vec4 v_shadow; in vec3 v_world; in vec3 v_rest;
out vec4 f_col;

// tangent frame from how the texture lies on screen: right for any pose without storing tangents
vec3 bumped(vec3 N, vec2 m) {
    vec3 dp1 = dFdx(v_world), dp2 = dFdy(v_world);
    vec2 du1 = dFdx(v_uv), du2 = dFdy(v_uv);
    vec3 a = cross(dp2, N), b = cross(N, dp1);
    vec3 T = a * du1.x + b * du2.x, B = a * du1.y + b * du2.y;
    float k = inversesqrt(max(dot(T, T), dot(B, B)) + 1e-12);
    return normalize(T * k * m.x + B * k * m.y + N * sqrt(max(0.05, 1.0 - dot(m, m))));
}
float ggx_lobe(vec3 N, vec3 V, vec3 L, float rough) {
    float ndh = max(dot(N, normalize(L + V)), 0.0), ndv = max(dot(N, V), 0.05), ndl = max(dot(N, L), 1e-3);
    float a2 = rough * rough * rough * rough;
    float d = ndh * ndh * (a2 - 1.0) + 1.0;
    float k = (rough + 1.0) * (rough + 1.0) * 0.125;
    return a2 / (3.14159 * max(d * d, 1e-4)) / (4.0 * (ndv * (1.0 - k) + k) * (ndl * (1.0 - k) + k));
}
float shadow_at(vec4 sc, float ndl) {
    vec3 pr = sc.xyz / sc.w * 0.5 + 0.5;
    if (pr.x < 0.0 || pr.x > 1.0 || pr.y < 0.0 || pr.y > 1.0 || pr.z > 1.0) return 1.0;
    float bias = max(0.0025 * (1.0 - ndl), 0.0009);
    vec2 tx = 1.0 / vec2(textureSize(u_shadow_map, 0));
    float s = 0.0;
    for (int dx = -1; dx <= 1; dx++)
        for (int dy = -1; dy <= 1; dy++)
            s += texture(u_shadow_map, vec3(pr.xy + vec2(dx, dy) * tx * 1.5, pr.z - bias));
    return s / 9.0;
}
void main() {
    vec3 alb = pow(texture(u_tex, v_uv).rgb, vec3(2.2));
    vec3 ng = normalize(v_n);
    if (dot(ng, u_view) < 0.0) ng = -ng;
    vec4 sf = texture(u_surf, v_uv);
    vec3 n = bumped(ng, (sf.xy * 2.0 - 1.0) * 1.15);
    if (dot(n, u_view) < 0.02) n = normalize(n + u_view * (0.02 - dot(n, u_view)));
    // pores, on skin seen close enough to have any (they also break up a waxy highlight)
    float close_up = 1.0 - smoothstep(0.03, 0.11, max(fwidth(v_rest.z), fwidth(v_rest.x)));
    vec3 pq = v_rest * 13.0;
    n = normalize(n + 0.018 * close_up * vec3(sin(pq.x + 1.7 * sin(pq.z)), sin(pq.y + 1.3 * sin(pq.x)), sin(pq.z + 1.9 * sin(pq.y))));
    float rough = clamp(sf.z, 0.20, 0.98), metal = clamp(1.0 - sf.w, 0.0, 1.0);
    float ndv = max(dot(n, u_view), 0.0);
    float ao = mix(0.38, 1.0, smoothstep(0.0, 0.9, v_ao));
    // living skin, by its colour (redder than green, green over blue), whatever its shade
    float luma = dot(alb, vec3(0.299, 0.587, 0.114));
    float rg = alb.r / max(alb.g, 0.0015), rb = alb.r / max(alb.b, 0.0015);
    float skin = smoothstep(0.004, 0.018, luma) * smoothstep(1.08, 1.25, rg) * (1.0 - smoothstep(2.7, 3.4, rg))
               * smoothstep(1.25, 1.55, rb) * (1.0 - smoothstep(9.0, 14.0, rb)) * (1.0 - smoothstep(0.1, 0.3, metal));
    float sweat = clamp(u_sweat, 0.0, 1.0) * skin * mix(0.5, 1.0, smoothstep(30.0, 56.0, v_rest.z));
    rough = mix(mix(rough, max(rough, 0.56), skin), 0.32, sweat * 0.60);
    // body-on-body shadows from the arena key light (an arm across the chest, a man carried)
    float sh = (u_shadow_on > 0.5) ? shadow_at(v_shadow, max(dot(ng, u_arena_key), 0.0)) : 1.0;
    float occl = mix(0.50, 1.0, sh);
    vec3 world_k = (u_shadow_on > 0.5) ? normalize(mix(u_l0, u_arena_key, 0.42)) : u_l0;
    float raw0 = dot(n, world_k);
    float k0 = max(raw0, 0.0), k1 = max(dot(n, u_l1), 0.0), k2 = max(dot(n, u_l2), 0.0);
    // light bleeds round the edge of a shadow on skin, and comes out red
    float wrap = 0.24 * skin;
    float d0 = clamp((raw0 + wrap) / (1.0 + wrap), 0.0, 1.0);
    vec3 bleed = vec3(0.60, 0.16, 0.07) * exp(-pow((raw0 - 0.03) * 3.0, 2.0)) * skin * occl * ao * 0.30;
    vec3 key_c = vec3(1.0, 0.965, 0.91) * 1.24, back_c = vec3(0.90, 0.95, 1.0) * 0.66;
    vec3 lit = mix(vec3(0.20, 0.215, 0.235), vec3(0.17, 0.185, 0.225), n.z * 0.5 + 0.5) * ao   // canvas below, rig above
             + key_c * d0 * mix(0.66, 1.0, ao) * occl
             + vec3(0.85, 0.90, 1.0) * 0.32 * k1 * ao
             + back_c * k2 * mix(0.78, 1.0, ao);
    vec3 F0 = mix(vec3(mix(0.040, 0.030, skin) + 0.018 * sweat), alb, metal);
    vec3 F = F0 + (1.0 - F0) * pow(1.0 - max(dot(u_view, normalize(world_k + u_view)), 0.0), 5.0);
    float s0 = ggx_lobe(n, u_view, world_k, rough) * k0 * occl;
    float s2 = ggx_lobe(n, u_view, normalize(u_l2), max(rough, 0.30)) * k2 * 0.6;
    vec3 shine = F * 3.14159 * (key_c * min(s0, 2.4) + back_c * min(s2, 1.2)) * mix(0.6, 1.0, ao);
    // sweat: a thin wet film over the skin, sharper than the skin's own sheen
    if (sweat > 0.02) {
        float film = ggx_lobe(n, u_view, world_k, 0.27) * k0 * occl;
        shine += vec3(1.0, 0.97, 0.92) * min(film * 0.070, 0.30) * sweat;
        alb *= 1.0 - 0.07 * sweat;
    }
    float edge_l = pow(1.0 - ndv, 3.6);
    shine += vec3(0.78, 0.86, 0.98) * edge_l * (0.05 + 0.13 * k2) * ao;
    vec3 c = alb * ((1.0 - metal * 0.8) * lit + bleed) + shine;

    if (u_toon > 0.01) {
        // Stylized 3-band arcade cel shading with warm/cool hue-shifted shadow bands & crisp specular pop
        float luma_k = (k0 * 0.80 * occl + k1 * 0.25 + k2 * 0.35) * mix(0.62, 1.0, ao);
        float band = 0.44
                   + 0.46 * smoothstep(0.18, 0.26, luma_k)
                   + 0.28 * smoothstep(0.58, 0.66, luma_k);
        // Warm-tinted deep shadow so skin & gear look rich like arcade illustration rather than muddy grey
        vec3 shadow_tint = mix(vec3(0.76, 0.66, 0.78), vec3(1.0), smoothstep(0.46, 0.72, band));
        vec3 H = normalize(normalize(u_l0) + u_view);
        float spec_band = smoothstep(0.86, 0.91, max(dot(n, H), 0.0)) * occl * 0.28;
        vec3 toon_c = alb * (band * 1.24 * shadow_tint) + vec3(1.0, 0.96, 0.88) * spec_band;
        c = mix(c, toon_c, clamp(u_toon, 0.0, 1.0));
    }

    if (u_rim > 0.01) {
        // Punchy broadcast-arena rim highlight separating wrestlers cleanly from the ring & crowd
        float fres = pow(1.0 - ndv, 2.2);
        vec3 rim_col = mix(vec3(0.55, 0.78, 1.0), vec3(1.0, 0.92, 0.72), k0);
        c += rim_col * fres * (0.35 + 0.65 * k2) * u_rim * 0.65;
    }

    c = c / (1.0 + c * 0.35);
    c = pow(c, vec3(1.0 / 2.2));
    c = max((c - 0.5) * 1.12 + 0.5, 0.0);
    // pale skin and white tape roll off toward white and keep their shape, not clip flat
    vec3 over = max(c - 0.68, 0.0);
    c = min(c, 0.68) + 0.32 * (1.0 - exp(-over / 0.32));

    if (abs(u_sat - 1.0) > 0.005) {
        float g = dot(c, vec3(0.299, 0.587, 0.114));
        c = clamp(mix(vec3(g), c, u_sat), 0.0, 1.0);
    }
    if (u_contour > 0.01) {
        // Crisp dark inner contour rim (like hand-inked arcade sprites)
        float edge = smoothstep(0.06, 0.32, ndv);
        c *= mix(1.0, mix(0.22, 1.0, edge), clamp(u_contour, 0.0, 1.0));
    }
    f_col = vec4(c * u_tint.rgb, 1.0);
}
"""

VS_OUTLINE = """
#version 330
""" + _CLOSING + """
uniform mat4 u_vp;
uniform mat4 u_model;
uniform mat4 u_bones[32];
uniform vec3 u_dangle[3];
uniform vec3 u_fist;
uniform float u_width;
in vec3 in_pos; in vec3 in_norm; in vec4 in_bi; in vec4 in_bw; in float in_dangle; in float in_dch; in vec3 in_half; in float in_fch; in vec3 in_fist; in vec3 in_nhalf; in vec3 in_nfist;
void main() {
    mat4 S = u_bones[int(in_bi.x)] * in_bw.x + u_bones[int(in_bi.y)] * in_bw.y
           + u_bones[int(in_bi.z)] * in_bw.z + u_bones[int(in_bi.w)] * in_bw.w;
    vec4 p = u_model * S * vec4(in_pos + closing(u_fist[int(in_fch + 0.5)], in_half, in_fist), 1.0);
    p.xyz += u_dangle[int(in_dch + 0.5)] * in_dangle;
    vec3 n = normalize(mat3(u_model) * mat3(S) * (in_norm + closing(u_fist[int(in_fch + 0.5)], in_nhalf - in_norm, in_nfist - in_norm)));
    p.xyz += n * u_width;
    gl_Position = u_vp * p;
}
"""

FS_OUTLINE = """
#version 330
uniform vec3 u_col;
out vec4 f_col;
void main() { f_col = vec4(u_col, 1.0); }
"""

VS_SHADOW = """
#version 330
""" + _CLOSING + """
uniform mat4 u_light_vp;
uniform mat4 u_model;
uniform mat4 u_bones[32];
uniform vec3 u_dangle[3];
uniform vec3 u_fist;
in vec3 in_pos; in vec4 in_bi; in vec4 in_bw; in float in_dangle; in float in_dch; in vec3 in_half; in float in_fch; in vec3 in_fist;
void main() {
    mat4 S = u_bones[int(in_bi.x)] * in_bw.x + u_bones[int(in_bi.y)] * in_bw.y
           + u_bones[int(in_bi.z)] * in_bw.z + u_bones[int(in_bi.w)] * in_bw.w;
    vec4 p = u_model * S * vec4(in_pos + closing(u_fist[int(in_fch + 0.5)], in_half, in_fist), 1.0);
    p.xyz += u_dangle[int(in_dch + 0.5)] * in_dangle;
    gl_Position = u_light_vp * p;
}
"""

# sprite renderer lights (Blender sun rotations, camera at azimuth -90)
_BLENDER_SUNS = ((50.0, 0.0, -35.0), (70.0, 0.0, 60.0), (-60.0, 0.0, 15.0))


def _sun_dir(rx, ry, rz):
    """Direction TOWARD a Blender sun with XYZ euler rotation (degrees)."""
    rx, ry, rz = (math.radians(a) for a in (rx, ry, rz))
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    Rx = np.array(((1, 0, 0), (0, cx, -sx), (0, sx, cx)))
    Ry = np.array(((cy, 0, sy), (0, 1, 0), (-sy, 0, cy)))
    Rz = np.array(((cz, -sz, 0), (sz, cz, 0), (0, 0, 1)))
    return (Rz @ Ry @ Rx) @ np.array((0.0, 0.0, 1.0))


_TEX_READY: dict = {}          # WRC14.2: (legend, attire) -> ((w, h), RGBA bytes, flipped), decoded ahead
_TEX_BUSY: dict = {}           # WRC40.3: (legend, attire) -> an Event, while some thread is decoding it
_TEX_LOCK = threading.Lock()


def _decode_texture(legend: str, ahead: bool = False):
    """One thread decodes a texture and the others wait for it (the referee was decoded twice at once, and
    the entrance froze for 270 ms). ahead: called by the prefetch, which leaves one under way alone."""
    import pygame
    from render3d import attire
    key = (legend, attire.attire_of(legend))
    with _TEX_LOCK:
        if key in _TEX_READY:
            return key, _TEX_READY[key]
        busy = _TEX_BUSY.get(key)
        if busy is None:
            _TEX_BUSY[key] = threading.Event()
    if busy is not None:
        if ahead:
            return key, None
        busy.wait(5.0)
        with _TEX_LOCK:
            if key in _TEX_READY:
                return key, _TEX_READY[key]
    try:
        surf = pygame.transform.flip(_attire_texture(legend), False, True)
        val = (surf.get_size(), pygame.image.tobytes(surf, "RGBA"))
        sp = surf_path(legend)
        if sp is not None:                                       # one picture's rows after the other's
            s2 = pygame.transform.flip(pygame.image.load(str(sp)), False, True)
            val += (s2.get_size(), pygame.image.tobytes(s2, "RGBA"))
        with _TEX_LOCK:
            _TEX_READY[key] = val
        return key, val
    finally:
        with _TEX_LOCK:
            ev = _TEX_BUSY.pop(key, None)
        if ev is not None:
            ev.set()


def prefetch_textures(legends) -> threading.Thread | None:
    """Decode these wrestlers' textures on a background thread (a 4096 px texture took ~270 ms to
    decode on the frame a wrestler first appeared: the second man's entrance stalled)."""
    todo = [str(l) for l in dict.fromkeys(legends) if l]
    if not todo:
        return None

    def work():
        for lid in todo:
            try:
                get_live_rig(lid).drawn_mesh()                   # before the texture: that one says he is ready
                _decode_texture(lid, ahead=True)
            except Exception:
                pass
    t = threading.Thread(target=work, name="tex-prefetch", daemon=True)
    t.start()
    return t


class LiveDrawer:
    """GL resources for live characters; draw() is called inside WrestlingRenderer.render."""

    def __init__(self, ctx: moderngl.Context):
        self.ctx = ctx
        self.prog = ctx.program(vertex_shader=VS, fragment_shader=FS)
        self.prog_sh = ctx.program(vertex_shader=VS_SHADOW, fragment_shader="#version 330\nvoid main() {}")
        self.prog_out = ctx.program(vertex_shader=VS_OUTLINE, fragment_shader=FS_OUTLINE)
        self.models: dict[str, tuple] = {}
        self.tex_ahead: dict = {}                                # (legend, attire[, "surf"]) -> [texture, rows it has]
        self._plain = ctx.texture((1, 1), 4, bytes((128, 128, 158, 255)))    # no detail: flat, soft, not metal

    def _upload(self, key, val, rows: int) -> bool:
        """The next rows of a texture to the GPU; True when it is all there. (In one piece it took 35-50 ms.)"""
        if len(val) == 4:                                        # his colours, then his surface detail
            if self._upload(key, val[:2], rows):
                return self._upload(key + ("surf",), val[2:], rows)
            return False
        (w, h), data = val
        at = self.tex_ahead.get(key)
        if at is None:
            tex = self.ctx.texture((w, h), 4)
            tex.build_mipmaps()                                  # makes room for the smaller copies
            tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
            tex.anisotropy = 4.0
            at = self.tex_ahead[key] = [tex, 0]
            if rows < h:
                return False
        tex, y = at
        if y >= h:
            return True
        end, view = min(h, y + rows), memoryview(data)
        while y < end:
            n = min(128, end - y)
            tex.write(view[y * w * 4:(y + n) * w * 4], viewport=(0, y, w, n))
            y += n
        at[1] = y
        if y >= h:
            tex.build_mipmaps()
        return y >= h

    def load_ahead(self) -> None:
        """WRC42.2: a little of the next man's texture each frame, then his body, so that the frame he comes on
        has nothing left to load."""
        from render3d import attire
        with _TEX_LOCK:
            todo = next(((k, v) for k, v in _TEX_READY.items() if k not in self.models), None)
        if todo is None:
            return
        (legend, dress), val = todo
        if attire.attire_of(legend) != dress:                    # he has changed since
            with _TEX_LOCK:
                _TEX_READY.pop(todo[0], None)
            for k in (todo[0], todo[0] + ("surf",)):
                old = self.tex_ahead.pop(k, None)
                if old is not None:
                    old[0].release()
        elif self._all_there(todo[0], val):
            self.model(legend)
        else:
            self._upload(todo[0], val, 256)

    def _all_there(self, key, val) -> bool:
        have = self.tex_ahead.get(key, (None, 0))[1] >= val[0][1]
        return have and (len(val) < 4 or self.tex_ahead.get(key + ("surf",), (None, 0))[1] >= val[2][1])

    def model(self, legend: str):
        from render3d import attire
        key = (legend, attire.attire_of(legend))
        m = self.models.get(key)
        if m is None:
            import pygame
            rig = get_live_rig(legend)
            verts, corners = rig.drawn_mesh()
            vbo, ibo = self.ctx.buffer(verts.tobytes()), self.ctx.buffer(corners.tobytes())
            vao = self.ctx.vertex_array(self.prog, [(vbo, "3f 3f 2f 4f 4f 1f 1f 1f 3f 1f 1f 3f 3f 3f", "in_pos", "in_norm",
                                                     "in_uv", "in_bi", "in_bw", "in_ao", "in_dangle", "in_dch", "in_half",
                                                     "in_fch", "in_lin", "in_fist", "in_nhalf", "in_nfist")], ibo)
            vao_sh = self.ctx.vertex_array(self.prog_sh, [(vbo, "3f 12x 8x 4f 4f 4x 1f 1f 3f 1f 4x 3f 24x", "in_pos", "in_bi",
                                                           "in_bw", "in_dangle", "in_dch", "in_half", "in_fch",
                                                           "in_fist")], ibo)
            vao_out = self.ctx.vertex_array(self.prog_out, [(vbo, "3f 3f 8x 4f 4f 4x 1f 1f 3f 1f 4x 3f 3f 3f", "in_pos",
                                                            "in_norm", "in_bi", "in_bw", "in_dangle", "in_dch", "in_half",
                                                            "in_fch", "in_fist", "in_nhalf", "in_nfist")], ibo)
            _k, val = _decode_texture(legend)                    # ready if prefetched
            while not self._upload(_k, val, 1024):
                pass
            tex = self.tex_ahead.pop(_k)[0]
            detail = self.tex_ahead.pop(_k + ("surf",), (None, 0))[0]
            with _TEX_LOCK:
                _TEX_READY.pop(_k, None)                         # the GPU holds it now
            _sc, sc_inv, sc_gl = _rig_anatomy_mats32(rig)
            m = self.models[key] = (rig, vao, tex, len(corners), vao_sh, vao_out, sc_inv, sc_gl, detail)
        return m

    @staticmethod
    def _bones_model(it):
        bones = np.zeros((32, 4, 4), np.float32)
        bones[:len(it["skin"])] = it["skin"]
        a = it["facing"] - math.pi / 2.0
        ca, sa = math.cos(a), math.sin(a)
        M = np.eye(4)
        M[0, 0], M[0, 1], M[1, 0], M[1, 1] = ca, -sa, sa, ca
        M[:3, 3] = it["foot"]
        return np.ascontiguousarray(bones.transpose(0, 2, 1), dtype="f4").tobytes(), M

    def draw_shadow(self, light_vp: np.ndarray, items: list[dict]) -> None:
        """Depth into the renderer's shadow map (bound by the caller): live bodies cast shadows."""
        from render3d.renderer import _gl
        ps = self.prog_sh
        ps["u_light_vp"].write(_gl(light_vp))
        for it in items:
            _rig, _vao, _tex, n, vao_sh, _vo, _sc_inv, _sc_gl, _det = self.model(it["legend"])
            bones, M = self._bones_model(it)
            ps["u_bones"].write(bones)
            ps["u_model"].write(_gl(M))
            ps["u_dangle"].write(np.asarray(it.get("dangle", np.zeros((3, 3))), dtype="f4").reshape(3, 3).tobytes())
            fl, fr = it.get("fist", (0.0, 0.0))
            ps["u_fist"].value = (0.0, float(fl), float(fr))
            vao_sh.render(moderngl.TRIANGLES, vertices=n)

    def draw(self, vp: np.ndarray, cam, items: list[dict], light_vp=None, shadow_tex=None, key_dir=None,
             style: dict | None = None) -> None:
        """items: {legend, skin (n,4,4) figure-space skinning mats, foot (x,y,z), facing, tint?}"""
        self.load_ahead()
        if not items:
            return
        from render3d.renderer import _gl
        st = style or {}
        ctx, pr = self.ctx, self.prog
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.CULL_FACE)
        pr["u_vp"].write(_gl(vp))
        pr["u_toon"].value = float(st.get("toon", 0.0))
        pr["u_sat"].value = float(st.get("sat", 1.0))
        pr["u_rim"].value = float(st.get("rim", 0.0))
        pr["u_contour"].value = float(st.get("contour", 0.0))
        if light_vp is not None and shadow_tex is not None:
            pr["u_light_vp"].write(_gl(light_vp))
            shadow_tex.use(location=7)
            pr["u_shadow_map"].value = 7
            pr["u_shadow_on"].value = 1.0
            pr["u_arena_key"].value = tuple(float(x) for x in key_dir)
        else:
            pr["u_light_vp"].write(_gl(np.eye(4)))
            pr["u_shadow_on"].value = 0.0
        turn = math.radians(cam.azimuth_deg + 90.0)       # Blender camera sat at azimuth -90
        c, s = math.cos(turn), math.sin(turn)
        Rz = np.array(((c, -s, 0), (s, c, 0), (0, 0, 1)))
        for name, sun in zip(("u_l0", "u_l1", "u_l2"), _BLENDER_SUNS):
            pr[name].value = tuple(float(x) for x in Rz @ _sun_dir(*sun))
        az, el = math.radians(cam.azimuth_deg), math.radians(cam.elevation_deg)
        pr["u_view"].value = (math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el))
        prepared = []
        for it in items:
            rig, vao, tex, n, _vsh, vao_out, sc_inv, sc_gl, detail = self.model(it["legend"])
            bones, M = self._bones_model(it)
            dangle = np.asarray(it.get("dangle", np.zeros((3, 3))), dtype="f4").reshape(3, 3).tobytes()
            fl, fr = it.get("fist", (0.0, 0.0))
            fist_v = (0.0, float(fl), float(fr))
            pr["u_bones"].write(bones)
            pr["u_scale"].write(sc_gl)
            if USE_DQ_SKINNING:
                dqr, dqd = _skin_mats_to_dq32(it["skin"], sc_inv=sc_inv)
                pr["u_dq_real"].write(dqr.tobytes())
                pr["u_dq_dual"].write(dqd.tobytes())
                pr["u_use_dq"].value = 1.0
            else:
                pr["u_use_dq"].value = 0.0
            pr["u_sweat"].value = float(it.get("sweat", 0.25))
            pr["u_model"].write(_gl(M))
            pr["u_dangle"].write(dangle)
            pr["u_fist"].value = fist_v
            pr["u_tint"].value = tuple(float(x) for x in it.get("tint", (1.0, 1.0, 1.0, 1.0)))
            tex.use(location=6)
            pr["u_tex"].value = 6
            (detail or self._plain).use(location=8)
            pr["u_surf"].value = 8
            vao.render(moderngl.TRIANGLES, vertices=n)
            prepared.append((vao_out, n, bones, M, dangle, fist_v))

        outline_w = float(st.get("outline_in", 0.0))
        if outline_w > 0.001:
            po = self.prog_out
            po["u_vp"].write(_gl(vp))
            po["u_width"].value = outline_w
            po["u_col"].value = tuple(float(x) for x in st.get("outline_col", (0.05, 0.04, 0.05)))
            ctx.enable(moderngl.CULL_FACE)
            ctx.cull_face = "front"
            for vao_out, n, bones, M, dangle, fist_v in prepared:
                po["u_bones"].write(bones)
                po["u_model"].write(_gl(M))
                po["u_dangle"].write(dangle)
                po["u_fist"].value = fist_v
                vao_out.render(moderngl.TRIANGLES, vertices=n)
            ctx.cull_face = "back"
            ctx.disable(moderngl.CULL_FACE)
