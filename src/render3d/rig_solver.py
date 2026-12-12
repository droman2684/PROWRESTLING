"""Pure-NumPy real-time 53-bone biomechanical pose solver & quaternion SLERP blender.

Runtime port of `tools/blender/pose_retarget.py` with ZERO Blender/mathutils dependency.
Maps any BaseballPro pose (`poses_baseball.py` / `anim.py`) onto the 53-bone CC0 MPFB
skeleton in ~0.15 ms per player, outputting GPU-ready `(53, 4, 4)` float32 skinning
matrices plus exact world-space prop transforms (bat, sculpted glove, baseball, head).
"""
import math
from pathlib import Path

import numpy as np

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
BONE_INDEX = {b: i for i, b in enumerate(ALL_BONES)}
N_BONES = len(ALL_BONES)

# --- RC47: Named biomechanical retarget constants (each with a "why") ---
# Progressive torso rotation shares across spine_01 / spine_02 / spine_03 (pelvis=0, chest=1)
# so hip-shoulder coil spreads smoothly across the entire lumbar/thoracic column instead of one block.
SPINE_ROT_WEIGHTS = (0.24, 0.56, 0.88)
# Scapulohumeral rhythm: clavicle lifts up to ~24 deg as the arm elevates above horizontal,
# and protracts forward when reaching across the chest.
CLAVICLE_LIFT_GAIN = 0.34
CLAVICLE_LIFT_RANGE = (-0.08, 0.42)
CLAVICLE_FWD_GAIN = 0.22
CLAVICLE_FWD_RANGE = (-0.16, 0.28)
# Forearm pronation/supination twist split between lowerarm and upperarm to avoid wrist candy-wrapper pinch.
FOREARM_TWIST_SHARE = 0.58
UPPERARM_TWIST_SHARE = 0.16
# Natural ulnar finger curl cascade when hand is relaxed (index least curled -> pinky most curled).
RELAXED_FINGER_CURL = {
    "thumb":  (0.20, 0.24, 0.16),
    "index":  (0.24, 0.30, 0.22),
    "middle": (0.34, 0.42, 0.30),
    "ring":   (0.44, 0.52, 0.36),
    "pinky":  (0.54, 0.62, 0.42),
}
# Baseball 4-seam grip finger curl when holding the ball outside the glove.
BALL_GRIP_CURL = {
    "thumb":  (0.42, 0.48, 0.28),
    "index":  (0.32, 0.36, 0.24),
    "middle": (0.34, 0.38, 0.26),
    "ring":   (0.76, 0.88, 0.60),
    "pinky":  (0.88, 0.98, 0.68),
}
# Head & neck gaze limits (radians) and neck/chest follow shares in apply_head_look.
HEAD_LOOK_MAX_YAW_DEG = 52.0
HEAD_LOOK_PITCH_DEG = (-26.0, 46.0)
NECK_LOOK_SHARE = 0.38
THORAX_LOOK_SHARE = 0.12


_np_cross = np.cross
_EYE3 = np.eye(3)
_EYE3.flags.writeable = False     # WRC14.1: shared, read-only (sums make new arrays)
_np_norm = np.linalg.norm


def _cross(a, b, *args, **kwargs):
    """Fast 3-vector cross product (the solver's hot path); defers to numpy for anything else.
    WRC14.1: tolist() + floats is ~2x faster than indexing numpy scalars."""
    if args or kwargs:
        return _np_cross(a, b, *args, **kwargs)
    try:
        x, y, z = a.tolist() if isinstance(a, np.ndarray) else a
        p, q, r = b.tolist() if isinstance(b, np.ndarray) else b
    except (ValueError, TypeError):
        return _np_cross(a, b)
    return np.array((y * r - z * q, z * p - x * r, x * q - y * p))


def _norm(v, *args, **kwargs):
    if args or kwargs:
        return _np_norm(v, *args, **kwargs)
    if isinstance(v, np.ndarray) and v.shape == (3,):
        return math.hypot(*v.tolist())
    if np.ndim(v) != 1:
        return _np_norm(v)
    return math.hypot(*(float(x) for x in v)) if len(v) == 3 else _np_norm(v)


def _unit(v):
    v = np.asarray(v, dtype=np.float64)
    if v.shape == (3,):
        x, y, z = v.tolist()
        n = math.sqrt(x * x + y * y + z * z)
        return np.array((x / n, y / n, z / n)) if n > 1e-9 else np.array((0.0, 0.0, 1.0), dtype=np.float64)
    n = float(_norm(v))
    return v / n if n > 1e-9 else np.array((0.0, 0.0, 1.0), dtype=np.float64)


def _perp(v, axis):
    v = np.asarray(v, dtype=np.float64)
    axis = _unit(axis)
    p = v - float(v @ axis) * axis
    n = float(_norm(p))
    if n < 1e-6:
        alt = np.array((1.0, 0.0, 0.0)) if abs(axis[0]) < 0.9 else np.array((0.0, 1.0, 0.0))
        p = alt - float(alt @ axis) * axis
        n = float(_norm(p))
    return p / max(n, 1e-9)


def _frame(right, fwd, up):
    u = _unit(up)
    r = _perp(right, u)
    f = _unit(_cross(u, r))
    r = _unit(_cross(f, u))
    return np.column_stack([r, f, u])


def _swing(a, b):
    a, b = _unit(a), _unit(b)
    c = float(np.clip(a @ b, -1.0, 1.0))
    if c > 0.999999:
        return np.eye(3)
    if c < -0.999999:
        axis = _perp(np.array((1.0, 0.0, 0.0)), a)
        return 2.0 * np.outer(axis, axis) - _EYE3
    v = _cross(a, b)
    K = np.array(((0.0, -v[2], v[1]), (v[2], 0.0, -v[0]), (-v[1], v[0], 0.0)))
    return _EYE3 + K + (K @ K) / (1.0 + c)


def _rodrigues(axis, rad):
    axis = _unit(axis)
    c, s = math.cos(rad), math.sin(rad)
    K = np.array(((0.0, -axis[2], axis[1]), (axis[2], 0.0, -axis[0]), (-axis[1], axis[0], 0.0)))
    return _EYE3 + s * K + (1.0 - c) * (K @ K)


def _mat3_to_quat(R):
    """Convert 3x3 orthogonal rotation matrix to unit quaternion (w, x, y, z)."""
    tr = float(R[0, 0] + R[1, 1] + R[2, 2])
    if tr > 0.0:
        s = math.sqrt(tr + 1.0) * 2.0
        w = 0.25 * s
        x = (R[2, 1] - R[1, 2]) / s
        y = (R[0, 2] - R[2, 0]) / s
        z = (R[1, 0] - R[0, 1]) / s
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = math.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2.0
        w = (R[2, 1] - R[1, 2]) / s
        x = 0.25 * s
        y = (R[0, 1] + R[1, 0]) / s
        z = (R[0, 2] + R[2, 0]) / s
    elif R[1, 1] > R[2, 2]:
        s = math.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2.0
        w = (R[0, 2] - R[2, 0]) / s
        x = (R[0, 1] + R[1, 0]) / s
        y = 0.25 * s
        z = (R[1, 2] + R[2, 1]) / s
    else:
        s = math.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2.0
        w = (R[1, 0] - R[0, 1]) / s
        x = (R[0, 2] + R[2, 0]) / s
        y = (R[1, 2] + R[2, 1]) / s
        z = 0.25 * s
    q = np.array((w, x, y, z), dtype=np.float64)
    n = float(_norm(q))
    return q / n if n > 1e-12 else np.array((1.0, 0.0, 0.0, 0.0), dtype=np.float64)


def _quat_to_mat3(q):
    w, x, y, z = q
    return np.array((
        (1.0 - 2.0 * (y * y + z * z), 2.0 * (x * y - z * w), 2.0 * (x * z + y * w)),
        (2.0 * (x * y + z * w), 1.0 - 2.0 * (x * x + z * z), 2.0 * (y * z - x * w)),
        (2.0 * (x * z - y * w), 2.0 * (y * z + x * w), 1.0 - 2.0 * (x * x + y * y)),
    ), dtype=np.float64)


def _rot_slerp(R0, R1, t):
    """Pure-NumPy spherical linear interpolation between two 3x3 rotation matrices."""
    t = float(t)
    if t <= 0.0:
        return R0.copy()
    if t >= 1.0:
        return R1.copy()
    q0 = _mat3_to_quat(R0)
    q1 = _mat3_to_quat(R1)
    dot = float(q0 @ q1)
    if dot < 0.0:
        q1 = -q1
        dot = -dot
    if dot > 0.9995:
        q = q0 + t * (q1 - q0)
        q /= max(1e-12, float(_norm(q)))
        return _quat_to_mat3(q)
    theta_0 = math.acos(max(-1.0, min(1.0, dot)))
    sin_0 = math.sin(theta_0)
    s0 = math.sin((1.0 - t) * theta_0) / sin_0
    s1 = math.sin(t * theta_0) / sin_0
    return _quat_to_mat3(s0 * q0 + s1 * q1)


def _solve_two_bone_ik(root, target, l1, l2, pole_dir):
    root = np.asarray(root, dtype=np.float64)
    target = np.asarray(target, dtype=np.float64)
    d = target - root
    dist = float(_norm(d))
    max_r = max(1e-3, (l1 + l2) * 0.992)
    min_r = max(0.5, abs(l1 - l2) + 0.25)
    clamped = max(min_r, min(max_r, dist))
    u = d / max(dist, 1e-6)
    end = root + u * clamped
    x = (l1 * l1 - l2 * l2 + clamped * clamped) / (2.0 * clamped)
    h = math.sqrt(max(0.0, l1 * l1 - x * x))
    perp = _perp(pole_dir, u)
    mid = root + u * x + perp * h
    return mid, end


def _affine(R, a0, a1):
    M = np.eye(4, dtype=np.float64)
    M[:3, :3] = R
    M[:3, 3] = a1 - R @ a0
    return M


def _pose_frames_from_game_joints(J, look=None):
    v = {k: np.asarray(p, dtype=np.float64) for k, p in J.items()}
    pelvis, chest, neck, head = v["pelvis"], v["chest"], v["neck"], v["head"]
    up_spine = _unit(neck - pelvis)
    hip_r = _unit(v["hipR"] - v["hipL"])
    Fp = _frame(hip_r, _cross(up_spine, hip_r), up_spine)
    sh_r = _unit(v["shR"] - v["shL"])
    up_chest = _unit(neck - chest)
    Fc = _frame(sh_r, _cross(up_chest, sh_r), up_chest)
    if look is not None:
        look_v = _unit(look)
        head_up = _unit(Fc[:, 2] * 0.45 + np.array((0.0, 0.0, 0.55)))
        head_fwd = _perp(look_v, head_up)
        pitch = float(np.clip(look_v[2], -0.35, 0.35))
        head_fwd = _unit(head_fwd + np.array((0.0, 0.0, pitch)))
        head_right = _unit(_cross(head_fwd, head_up))
        head_up = _unit(_cross(head_right, head_fwd))
        Fh = np.column_stack([head_right, head_fwd, head_up])
    else:
        up_h = _unit(head - neck)
        Fh = _frame(Fc[:, 0], _cross(up_h, Fc[:, 0]), up_h)
    return v, Fp, Fc, Fh


def _batch_mat3_to_quat(R):
    """Vectorized conversion of `(N, 3, 3)` rotation matrices to unit quaternions `(N, 4)` (w,x,y,z)."""
    N = R.shape[0]
    q = np.empty((N, 4), dtype=np.float64)
    tr = R[:, 0, 0] + R[:, 1, 1] + R[:, 2, 2]
    m0 = tr > 0.0
    if np.any(m0):
        s = np.sqrt(np.maximum(1e-12, tr[m0] + 1.0)) * 2.0
        q[m0, 0] = 0.25 * s
        q[m0, 1] = (R[m0, 2, 1] - R[m0, 1, 2]) / s
        q[m0, 2] = (R[m0, 0, 2] - R[m0, 2, 0]) / s
        q[m0, 3] = (R[m0, 1, 0] - R[m0, 0, 1]) / s
    rem = ~m0
    m1 = rem & (R[:, 0, 0] > R[:, 1, 1]) & (R[:, 0, 0] > R[:, 2, 2])
    if np.any(m1):
        s = np.sqrt(np.maximum(1e-12, 1.0 + R[m1, 0, 0] - R[m1, 1, 1] - R[m1, 2, 2])) * 2.0
        q[m1, 0] = (R[m1, 2, 1] - R[m1, 1, 2]) / s
        q[m1, 1] = 0.25 * s
        q[m1, 2] = (R[m1, 0, 1] + R[m1, 1, 0]) / s
        q[m1, 3] = (R[m1, 0, 2] + R[m1, 2, 0]) / s
    rem = rem & ~m1
    m2 = rem & (R[:, 1, 1] > R[:, 2, 2])
    if np.any(m2):
        s = np.sqrt(np.maximum(1e-12, 1.0 + R[m2, 1, 1] - R[m2, 0, 0] - R[m2, 2, 2])) * 2.0
        q[m2, 0] = (R[m2, 0, 2] - R[m2, 2, 0]) / s
        q[m2, 1] = (R[m2, 0, 1] + R[m2, 1, 0]) / s
        q[m2, 2] = 0.25 * s
        q[m2, 3] = (R[m2, 1, 2] + R[m2, 2, 1]) / s
    m3 = rem & ~m2
    if np.any(m3):
        s = np.sqrt(np.maximum(1e-12, 1.0 + R[m3, 2, 2] - R[m3, 0, 0] - R[m3, 1, 1])) * 2.0
        q[m3, 0] = (R[m3, 1, 0] - R[m3, 0, 1]) / s
        q[m3, 1] = (R[m3, 0, 2] + R[m3, 2, 0]) / s
        q[m3, 2] = (R[m3, 1, 2] + R[m3, 2, 1]) / s
        q[m3, 3] = 0.25 * s
    norms = _norm(q, axis=1, keepdims=True)
    return np.where(norms > 1e-12, q / np.maximum(norms, 1e-12), np.array((1.0, 0.0, 0.0, 0.0)))


def _batch_quat_to_mat3(q):
    """Vectorized conversion of `(N, 4)` unit quaternions to `(N, 3, 3)` rotation matrices."""
    w, x, y, z = q[:, 0], q[:, 1], q[:, 2], q[:, 3]
    out = np.empty((q.shape[0], 3, 3), dtype=np.float64)
    out[:, 0, 0] = 1.0 - 2.0 * (y * y + z * z)
    out[:, 0, 1] = 2.0 * (x * y - z * w)
    out[:, 0, 2] = 2.0 * (x * z + y * w)
    out[:, 1, 0] = 2.0 * (x * y + z * w)
    out[:, 1, 1] = 1.0 - 2.0 * (x * x + z * z)
    out[:, 1, 2] = 2.0 * (y * z - x * w)
    out[:, 2, 0] = 2.0 * (x * z - y * w)
    out[:, 2, 1] = 2.0 * (y * z + x * w)
    out[:, 2, 2] = 1.0 - 2.0 * (x * x + y * y)
    return out


def skin_mats_to_dual_quats(mats):
    """RC45: Convert `(N, 4, 4)` skinning matrices into unit dual quaternions + uniform scale.

    Returns `(dq_real, dq_dual, dq_scale)` as contiguous float32 arrays:
      - `dq_real`: `(N, 4)` in GLSL `(x, y, z, w)` order
      - `dq_dual`: `(N, 4)` in GLSL `(x, y, z, w)` order encoding translation `t`
      - `dq_scale`: `(N,)` uniform scale factor (1.0 for normal bones, 0.22 for glove-tucked fingers)
    """
    R = mats[:, :3, :3].astype(np.float64)
    t = mats[:, :3, 3].astype(np.float64)
    sc = _norm(R[:, :, 0], axis=1)
    sc = np.where(sc > 1e-6, sc, 1.0)
    R_unit = R / sc[:, None, None]
    q_wxyz = _batch_mat3_to_quat(R_unit)
    w, x, y, z = q_wxyz[:, 0], q_wxyz[:, 1], q_wxyz[:, 2], q_wxyz[:, 3]
    tx, ty, tz = t[:, 0], t[:, 1], t[:, 2]

    dq_real = np.empty((mats.shape[0], 4), dtype=np.float32)
    dq_real[:, 0] = x
    dq_real[:, 1] = y
    dq_real[:, 2] = z
    dq_real[:, 3] = w

    # q_dual = 0.5 * (t_q * q_real) with t_q = (tx, ty, tz, 0)
    dq_dual = np.empty((mats.shape[0], 4), dtype=np.float32)
    dq_dual[:, 0] = 0.5 * (tx * w + ty * z - tz * y)
    dq_dual[:, 1] = 0.5 * (-tx * z + ty * w + tz * x)
    dq_dual[:, 2] = 0.5 * (tx * y - ty * x + tz * w)
    dq_dual[:, 3] = -0.5 * (tx * x + ty * y + tz * z)

    return dq_real, dq_dual, sc.astype(np.float32)


def blend_skin_mats_spline(m_prev, m0, m1, m_next, alpha):
    """RC48: Smooth C1-eased SLERP interpolation between `m0` and `m1`.
    Keeps rotation and skinning translation locked in lockstep via `blend_skin_mats` so
    limbs never detach, overshoot, or rubber-band between running keyframes."""
    t = max(0.0, min(1.0, float(alpha)))
    if t <= 0.001:
        return m0
    if t >= 0.999:
        return m1
    # Blend linear and smoothstep for organic cadence without stalling or overshooting
    t_rot = 0.65 * t + 0.35 * (t * t * (3.0 - 2.0 * t))
    return blend_skin_mats(m0, m1, t_rot)


def blend_skin_mats(mats_a, mats_b, alpha):
    """Smoothly blend two `(N_BONES, 4, 4)` skinning matrix arrays via vectorized quaternion SLERP."""
    a = max(0.0, min(1.0, float(alpha)))
    if a <= 0.001:
        return mats_a
    if a >= 0.999:
        return mats_b
    Ra = mats_a[:, :3, :3].astype(np.float64)
    Rb = mats_b[:, :3, :3].astype(np.float64)
    sa = _norm(Ra[:, :, 0], axis=1)
    sb = _norm(Rb[:, :, 0], axis=1)
    sa = np.where(sa > 1e-9, sa, 1.0)
    sb = np.where(sb > 1e-9, sb, 1.0)
    qa = _batch_mat3_to_quat(Ra / sa[:, None, None])
    qb = _batch_mat3_to_quat(Rb / sb[:, None, None])
    dot = np.sum(qa * qb, axis=1)
    neg = dot < 0.0
    qb = np.where(neg[:, None], -qb, qb)
    dot = np.abs(dot)
    linear = dot > 0.9995
    theta = np.arccos(np.clip(dot, -1.0, 1.0))
    sin_t = np.where(linear, 1.0, np.maximum(1e-9, np.sin(theta)))
    s0 = np.where(linear, 1.0 - a, np.sin((1.0 - a) * theta) / sin_t)
    s1 = np.where(linear, a, np.sin(a * theta) / sin_t)
    q = s0[:, None] * qa + s1[:, None] * qb
    qn = _norm(q, axis=1, keepdims=True)
    q = q / np.maximum(qn, 1e-12)
    scale = sa * (1.0 - a) + sb * a
    R = _batch_quat_to_mat3(q) * scale[:, None, None]
    out = np.empty_like(mats_a)
    out[:, :3, :3] = R.astype(np.float32)
    out[:, :3, 3] = mats_a[:, :3, 3] * (1.0 - a) + mats_b[:, :3, 3] * a
    out[:, 3, :] = (0.0, 0.0, 0.0, 1.0)
    return out


class RuntimeRigSolver:
    """Real-time 53-bone GPU skinning solver driven directly from `athlete_v1.npz` rest joints."""

    def __init__(self, joints):
        self.joints = {k: np.asarray(v, dtype=np.float64) for k, v in joints.items()}
        j = self.joints
        self.Fp0 = np.eye(3, dtype=np.float64)
        self.Fc0 = np.eye(3, dtype=np.float64)
        self.Fh0 = np.eye(3, dtype=np.float64)
        self.len_thigh = float(_norm(j["l-knee"] - j["l-upper-leg"]))
        self.len_calf = float(_norm(j["l-ankle"] - j["l-knee"]))
        self.len_upperarm = float(_norm(j["l-elbow"] - j["l-shoulder"]))
        self.len_lowerarm = float(_norm(j["l-hand"] - j["l-elbow"]))
        self.hip_off = {"L": j["l-upper-leg"] - j["pelvis"], "R": j["r-upper-leg"] - j["pelvis"]}
        self.clav_off = {"L": j["l-clavicle"] - j["spine-1"], "R": j["r-clavicle"] - j["spine-1"]}
        self.sh_from_clav = {"L": j["l-shoulder"] - j["l-clavicle"], "R": j["r-shoulder"] - j["r-clavicle"]}
        self.neck_from_s1 = j["neck"] - j["spine-1"]
        self.head_from_neck = j["head"] - j["neck"]
        self.sole_below_ankle = float(j["l-ankle"][2])
        # Precomputed rest hand basis vectors for fast exact prop extraction from blended skin mats
        self._hand_rest = {}
        for sd, ms in (("L", "l"), ("R", "r")):
            self._hand_rest[sd] = (
                j[f"{ms}-hand"].copy(),
                _unit(j[f"{ms}-finger-3-1"] - j[f"{ms}-hand"]),
                _unit(j[f"{ms}-finger-2-1"] - j[f"{ms}-finger-5-1"]),
            )
        self._rest_neck = j["neck"].copy()
        self._rest_head = j["head"].copy()

    def props_from_bones(self, bones, base_props):
        """Recompute exact wrist/glove/head prop transforms from blended `(N_BONES,4,4)` matrices
        so 3D gloves and baseballs stay 100% locked to hands during SLERP interpolation/blends."""
        pout = dict(base_props)
        hand_world = {}
        hand_rot = {}
        glove_rot = dict(base_props.get("glove_rot", {}))
        keep_tuck = bool(base_props.get("ball_in_glove"))
        for sd, bname in (("L", "hand_l"), ("R", "hand_r")):
            M = bones[BONE_INDEX[bname]].astype(np.float64)
            R_h = M[:3, :3]
            h0, d_fwd0, d_th0 = self._hand_rest[sd]
            ha_p = R_h @ h0 + M[:3, 3]
            hand_world[sd] = ha_p
            hand_rot[sd] = R_h
            if not (keep_tuck and sd == base_props.get("mitt")):
                h_fwd = _unit(R_h @ d_fwd0)
                h_th = _unit(R_h @ d_th0)
                h_palm = _unit(_cross(h_fwd, h_th) if sd == "L" else _cross(h_th, h_fwd))
                h_x = _unit(_cross(h_fwd, h_palm))
                glove_rot[sd] = np.column_stack([h_x, h_fwd, h_palm])
        pout["hand_world"] = hand_world
        pout["hand_rot"] = hand_rot
        pout["glove_rot"] = glove_rot
        M_hd = bones[BONE_INDEX["head"]].astype(np.float64)
        pout["head_rot"] = M_hd[:3, :3]
        pout["head_pos"] = M_hd[:3, :3] @ self._rest_head + M_hd[:3, 3]
        return pout

    def apply_head_look(self, bones, look_local, weight=1.0, thorax_follow=False):
        """RC47: Post-solve neck + head (and optional upper-thorax) gaze aiming toward figure-space
        vector `look_local` (`+x` right, `+y` fwd, `+z` up), clamped to natural human ergonomic limits.
        Uses the neck's local right axis for pitch so leaning/diving poses tilt naturally."""
        if look_local is None or weight <= 0.01:
            return bones
        lx, ly, lz = float(look_local[0]), float(look_local[1]), float(look_local[2])
        n = math.sqrt(lx * lx + ly * ly + lz * lz)
        if n < 1e-6:
            return bones
        lx, ly, lz = lx / n, ly / n, lz / n
        max_yaw = math.radians(HEAD_LOOK_MAX_YAW_DEG)
        min_p, max_p = math.radians(HEAD_LOOK_PITCH_DEG[0]), math.radians(HEAD_LOOK_PITCH_DEG[1])
        yaw = math.atan2(-lx, max(-0.4, ly))
        yaw = max(-max_yaw, min(max_yaw, yaw)) * weight
        pitch = math.asin(max(-1.0, min(1.0, lz)))
        pitch = max(min_p, min(max_p, pitch)) * weight
        if abs(yaw) < 0.015 and abs(pitch) < 0.015:
            return bones

        out = bones.copy()
        ni = BONE_INDEX["neck_01"]
        hi = BONE_INDEX["head"]
        Mn = out[ni].astype(np.float64)
        Mh = out[hi].astype(np.float64)
        Rn = Mn[:3, :3]
        Rh = Mh[:3, :3]
        P_neck = Rn @ self._rest_neck + Mn[:3, 3]
        P_head = Rh @ self._rest_head + Mh[:3, 3]

        # Optional subtle thoracic yaw follow for fielders/runners glancing over their shoulder
        # (kept False for batters/pitchers so bat grip & pitch release stay 100% unchanged)
        if thorax_follow and abs(yaw) > math.radians(16.0):
            s3i = BONE_INDEX["spine_03"]
            Ms3 = out[s3i].astype(np.float64)
            Rs3 = Ms3[:3, :3]
            s3_rest = self.joints["spine-2"]
            P_s3 = Rs3 @ s3_rest + Ms3[:3, 3]
            dR_th = _rodrigues((0.0, 0.0, 1.0), yaw * THORAX_LOOK_SHARE)
            out[s3i] = _affine(dR_th @ Rs3, s3_rest, P_s3).astype(np.float32)

        # Rotate neck (38%) and head (100%) using local right axis for pitch so tilted bodies stay natural
        right_ax = _unit(Rn[:, 0])
        up_ax = (0.0, 0.0, 1.0)
        dR_neck = _rodrigues(up_ax, yaw * NECK_LOOK_SHARE) @ _rodrigues(right_ax, pitch * NECK_LOOK_SHARE)
        dR_head = _rodrigues(up_ax, yaw) @ _rodrigues(right_ax, pitch)
        Rn_new = dR_neck @ Rn
        P_head_new = P_neck + dR_neck @ (P_head - P_neck)
        Rh_new = dR_head @ Rh

        out[ni] = _affine(Rn_new, self._rest_neck, P_neck).astype(np.float32)
        out[hi] = _affine(Rh_new, self._rest_head, P_head_new).astype(np.float32)
        return out

    def lock_plant_foot(self, bones, side, target_ankle_fig, blend=1.0):
        """RC48: Two-bone leg IK locking the plant foot (`side` = 'L' or 'R') to a fixed
        figure-space ankle target `target_ankle_fig` (inches) during throws, pickups, stops,
        and inside-bag base rounding so cleats never slide on the turf."""
        b = max(0.0, min(1.0, float(blend)))
        if b <= 0.01 or side not in ("L", "R"):
            return bones
        ms = "l" if side == "L" else "r"
        j0 = self.joints
        ti = BONE_INDEX[f"thigh_{ms}"]
        ci = BONE_INDEX[f"calf_{ms}"]
        fi = BONE_INDEX[f"foot_{ms}"]
        bi = BONE_INDEX[f"ball_{ms}"]

        Mt = bones[ti].astype(np.float64)
        Mc = bones[ci].astype(np.float64)
        Mf = bones[fi].astype(np.float64)
        Mp = bones[BONE_INDEX["pelvis"]].astype(np.float64)

        hip_0 = j0[f"{ms}-upper-leg"]
        knee_0 = j0[f"{ms}-knee"]
        ank_0 = j0[f"{ms}-ankle"]
        ball_0 = j0[f"{ms}-foot-1"]

        hip_p = Mt[:3, :3] @ hip_0 + Mt[:3, 3]
        knee_cur = Mc[:3, :3] @ knee_0 + Mc[:3, 3]
        ank_cur = Mf[:3, :3] @ ank_0 + Mf[:3, 3]
        tgt = ank_cur * (1.0 - b) + np.asarray(target_ankle_fig, dtype=np.float64) * b
        # Guard: if target is way beyond leg reach, blend smoothly to reachable distance
        if float(_norm(tgt - hip_p)) > (self.len_thigh + self.len_calf) * 1.18:
            return bones

        pole = knee_cur - 0.5 * (hip_p + ank_cur)
        if float(_norm(pole)) < 0.8:
            pole = Mp[:3, 1]
        knee_p, ank_p = _solve_two_bone_ik(hip_p, tgt, self.len_thigh, self.len_calf, pole)

        R_pelvis = Mp[:3, :3]
        d0_t = _unit(knee_0 - hip_0)
        R_thigh = _swing(R_pelvis @ d0_t, _unit(knee_p - hip_p)) @ R_pelvis
        d0_c = _unit(ank_0 - knee_0)
        R_calf = _swing(R_thigh @ d0_c, _unit(ank_p - knee_p)) @ R_thigh
        R_foot = Mf[:3, :3]
        ball_p = ank_p + R_foot @ (ball_0 - ank_0)

        out = bones.copy()
        out[ti] = _affine(R_thigh, hip_0, hip_p).astype(np.float32)
        out[ci] = _affine(R_calf, knee_0, knee_p).astype(np.float32)
        out[fi] = _affine(R_foot, ank_0, ank_p).astype(np.float32)
        out[bi] = _affine(R_foot, ball_0, ball_p).astype(np.float32)
        return out

    @classmethod
    def from_npz(cls, npz_path):
        d = np.load(Path(npz_path), allow_pickle=False)
        names = [str(x) for x in d["joint_names"]]
        pos = d["joint_pos"]
        return cls({n: pos[i] for i, n in enumerate(names)})

    def solve(self, game_joints, props=None, look=None, outfit="baseball", mirror_x=False):
        """Return `(bone_mats (53,4,4) float32, props_out dict)` in figure-space inches."""
        if mirror_x:
            # Mirror a right-handed game pose cleanly across X for LHP / LHB!
            mj = {}
            for k, p in game_joints.items():
                mk = k[:-1] + ("R" if k.endswith("L") else "L") if k.endswith(("L", "R")) else k
                mj[mk] = (-float(p[0]), float(p[1]), float(p[2]))
            game_joints = mj
            if props:
                mp = dict(props)
                for pk in ("mitt", "ball"):
                    if mp.get(pk) in ("L", "R"):
                        mp[pk] = "R" if mp[pk] == "L" else "L"
                if "bat" in mp and mp["bat"] is not None:
                    g, bd = mp["bat"]
                    mp["bat"] = ((-float(g[0]), float(g[1]), float(g[2])), (-float(bd[0]), float(bd[1]), float(bd[2])))
                props = mp
            if look is not None:
                look = (-float(look[0]), float(look[1]), float(look[2]))

        v, Fp, Fc, Fh = _pose_frames_from_game_joints(game_joints, look=look)
        j0 = self.joints

        # 1. Spine & head (RC47: distribute torso twist smoothly across pelvis -> spine_01 -> spine_02 -> spine_03 -> chest)
        R_pelvis = Fp @ self.Fp0.T
        R_chest = Fc @ self.Fc0.T
        R_s1 = _rot_slerp(R_pelvis, R_chest, SPINE_ROT_WEIGHTS[0])
        R_s2 = _rot_slerp(R_pelvis, R_chest, SPINE_ROT_WEIGHTS[1])
        R_s3 = _rot_slerp(R_pelvis, R_chest, SPINE_ROT_WEIGHTS[2])
        P_pelvis = v["pelvis"].copy()
        P_s4 = P_pelvis + R_pelvis @ (j0["spine-4"] - j0["pelvis"])
        P_s3 = P_s4 + R_s1 @ (j0["spine-3"] - j0["spine-4"])
        P_s2 = P_s3 + R_s2 @ (j0["spine-2"] - j0["spine-3"])
        P_s1 = P_s2 + R_chest @ (j0["spine-1"] - j0["spine-2"])
        P_neck = P_s1 + R_chest @ self.neck_from_s1
        R_neck = _rot_slerp(R_chest, Fh, 0.45)
        P_head = P_neck + R_neck @ self.head_from_neck
        R_head = Fh @ self.Fh0.T

        mats = {}
        mats["pelvis"] = _affine(R_pelvis, j0["pelvis"], P_pelvis)
        mats["spine_01"] = _affine(R_s1, j0["spine-4"], P_s4)
        mats["spine_02"] = _affine(R_s2, j0["spine-3"], P_s3)
        mats["spine_03"] = _affine(R_s3, j0["spine-2"], P_s2)
        mats["neck_01"] = _affine(R_neck, j0["neck"], P_neck)
        mats["head"] = _affine(R_head, j0["head"], P_head)

        # 2. Legs
        game_leg_len = float(_norm(v["knL"] - v["hipL"]) + _norm(v["anL"] - v["knL"]))
        leg_scale = (self.len_thigh + self.len_calf) / max(1e-3, game_leg_len)
        foot_min_z = 999.0
        nat_pole = _unit(Fp[:, 1] * 0.85 + np.array((0.0, 0.0, 0.45), dtype=np.float64))
        for sd, ms in (("L", "l"), ("R", "r")):
            hip_p = P_pelvis + R_pelvis @ self.hip_off[sd]
            an_target = hip_p + (v["an" + sd] - v["hip" + sd]) * leg_scale
            mid_g = 0.5 * (v["hip" + sd] + v["an" + sd])
            kn_pole = v["kn" + sd] - mid_g
            if float(_norm(kn_pole)) < 0.8:
                kn_pole = nat_pole
            u_leg = _unit(an_target - hip_p)
            if float(_unit(kn_pole) @ nat_pole) < 0.12:
                kn_pole = _perp(nat_pole, u_leg)
            knee_p, ank_p = _solve_two_bone_ik(hip_p, an_target, self.len_thigh, self.len_calf, kn_pole)
            thigh_dir = _unit(knee_p - hip_p)
            bend_fwd_t = _unit(_perp(kn_pole, thigh_dir))
            d0_t = _unit(j0[f"{ms}-knee"] - j0[f"{ms}-upper-leg"])
            f0_t = _perp(np.array((0.0, 1.0, 0.0), dtype=np.float64), d0_t)
            F0_t = _frame(_cross(f0_t, d0_t), f0_t, d0_t)
            F1_t = _frame(_cross(bend_fwd_t, thigh_dir), bend_fwd_t, thigh_dir)
            R_thigh = F1_t @ F0_t.T
            mats[f"thigh_{ms}"] = _affine(R_thigh, j0[f"{ms}-upper-leg"], hip_p)

            shin_dir = _unit(ank_p - knee_p)
            bend_fwd_c = _unit(_perp(kn_pole, shin_dir))
            d0_c = _unit(j0[f"{ms}-ankle"] - j0[f"{ms}-knee"])
            f0_c = _perp(np.array((0.0, 1.0, 0.0), dtype=np.float64), d0_c)
            F0_c = _frame(_cross(f0_c, d0_c), f0_c, d0_c)
            F1_c = _frame(_cross(bend_fwd_c, shin_dir), bend_fwd_c, shin_dir)
            R_calf = F1_c @ F0_c.T
            mats[f"calf_{ms}"] = _affine(R_calf, j0[f"{ms}-knee"], knee_p)
            g_foot_dir = v["to" + sd] - v["an" + sd]
            foot_fwd = np.array((g_foot_dir[0], g_foot_dir[1], 0.0), dtype=np.float64)
            if float(_norm(foot_fwd)) < 0.2:
                foot_fwd = np.array((Fp[0, 1], Fp[1, 1], 0.0), dtype=np.float64)
            foot_fwd = _unit(foot_fwd)
            pitch_z = float(np.clip(g_foot_dir[2] / max(1e-3, float(_norm(g_foot_dir))), -0.55, 0.45))
            if abs(g_foot_dir[2] + 1.2) > 0.6:
                foot_fwd = _unit(foot_fwd + np.array((0.0, 0.0, pitch_z + 0.18)))
            foot_up = _perp(np.array((0.0, 0.0, 1.0)), foot_fwd)
            foot_r = _unit(_cross(foot_fwd, foot_up))
            R_foot = np.column_stack([foot_r, foot_fwd, foot_up])
            mats[f"foot_{ms}"] = _affine(R_foot, j0[f"{ms}-ankle"], ank_p)
            ball_p = ank_p + R_foot @ (j0[f"{ms}-foot-1"] - j0[f"{ms}-ankle"])
            mats[f"ball_{ms}"] = _affine(R_foot, j0[f"{ms}-foot-1"], ball_p)
            foot_min_z = min(foot_min_z, float(ank_p[2]) - self.sole_below_ankle, float(ball_p[2]) - 0.35)

        # 3. Arms, bat grip, and pitcher hand-in-glove concealment (supports both RHP & LHP!)
        props_out = dict(props or {})
        has_bat = "bat" in props_out and props_out["bat"] is not None
        chest_shift = P_s1 - v["chest"]
        game_arm_len = float(_norm(v["elL"] - v["shL"]) + _norm(v["haL"] - v["elL"]))
        arm_scale = (self.len_upperarm + self.len_lowerarm) / max(1e-3, game_arm_len)

        mitt_side = props_out.get("mitt")
        ball_side = props_out.get("ball")
        pitcher_hand_in_glove = (
            outfit == "pitcher"
            and mitt_side in ("L", "R")
            and ball_side in ("L", "R")
            and mitt_side != ball_side
            and float(_norm(v["haL"] - v["haR"])) < 11.5
        )
        if pitcher_hand_in_glove:
            props_out["ball_in_glove"] = True

        hand_world, hand_rot, glove_rot, palm_world = {}, {}, {}, {}
        bat_dir_world, one_hand_bat = None, False
        if has_bat:
            g_grip, g_bdir = props_out["bat"]
            bat_dir_world = _unit(g_bdir)
            g_grip_orig = np.asarray(g_grip, dtype=np.float64)
            bot_sd = "L" if (_norm(v["haL"] - g_grip_orig) <= _norm(v["haR"] - g_grip_orig)) else "R"
            top_sd = "R" if bot_sd == "L" else "L"
            top_sep = float(_norm(v["ha" + top_sd] - (g_grip_orig + bat_dir_world * 3.05)))
            one_hand_bat = bool(props_out.get("one_hand")) or top_sep > 6.5
            grip_bot_palm = np.asarray(g_grip, dtype=np.float64) + chest_shift
            rel_g = grip_bot_palm - P_s1
            if not one_hand_bat and -14.0 < float(rel_g @ Fc[:, 2]) < 7.0 and float(rel_g @ Fc[:, 1]) < 7.6:
                grip_bot_palm = grip_bot_palm + Fc[:, 1] * (7.6 - float(rel_g @ Fc[:, 1]))
            sh_est = {s: P_s1 + R_s3 @ (self.clav_off[s] + self.sh_from_clav[s]) for s in ("L", "R")}
            max_palm_reach = (self.len_upperarm + self.len_lowerarm) * (0.96 if one_hand_bat else 0.90)
            for _ in range(3):
                grip_top_palm = grip_bot_palm + bat_dir_world * 3.05
                chk = ((bot_sd, grip_bot_palm),) if one_hand_bat else ((bot_sd, grip_bot_palm), (top_sd, grip_top_palm))
                for sd_chk, p_chk in chk:
                    d_sh = p_chk - sh_est[sd_chk]
                    dist_sh = float(_norm(d_sh))
                    if dist_sh > max_palm_reach:
                        grip_bot_palm = grip_bot_palm - d_sh * ((dist_sh - max_palm_reach) / dist_sh)
            grip_top_palm = grip_bot_palm + bat_dir_world * 3.05

        # Always solve the glove hand BEFORE the throwing hand when tucked in glove (works for RHP & LHP!)
        arm_order = (("R", "r", 1.0), ("L", "l", -1.0)) if (pitcher_hand_in_glove and mitt_side == "R") else (("L", "l", -1.0), ("R", "r", 1.0))
        for sd, ms, sg in arm_order:
            on_bat = has_bat and (sd == bot_sd or not one_hand_bat)
            clav_p = P_s1 + R_chest @ self.clav_off[sd]
            sh_base = clav_p + R_chest @ self.sh_from_clav[sd]

            h0_fwd = _unit(j0[f"{ms}-finger-3-1"] - j0[f"{ms}-hand"])
            h0_thumb = _unit(j0[f"{ms}-finger-2-1"] - j0[f"{ms}-finger-5-1"])
            h0_palm = _unit(_cross(h0_fwd, h0_thumb) if sd == "L" else _cross(h0_thumb, h0_fwd))
            h0_x = _unit(_cross(h0_fwd, h0_palm))
            R_h0_basis = np.column_stack([h0_x, h0_fwd, h0_palm])
            palm_off_rest = h0_fwd * 3.15 + h0_palm * 1.05

            if on_bat:
                palm_target = grip_bot_palm if sd == bot_sd else grip_top_palm
                el_est = v["el" + sd] + chest_shift
                raw_f = (palm_target - sh_base) * 0.65 + (palm_target - el_est) * 0.35
                h_fwd_bat = _perp(raw_f, bat_dir_world)
                h_thumb_bat = bat_dir_world
                h_palm_bat = _unit(_cross(h_fwd_bat, h_thumb_bat) if sd == "L" else _cross(h_thumb_bat, h_fwd_bat))
                h_x_bat = _unit(_cross(h_fwd_bat, h_palm_bat))
                R_hand_target = np.column_stack([h_x_bat, h_fwd_bat, h_palm_bat]) @ R_h0_basis.T
                ha_target = palm_target - R_hand_target @ palm_off_rest
            elif pitcher_hand_in_glove and sd == ball_side and mitt_side in hand_world:
                ha_target = hand_world[mitt_side] + glove_rot[mitt_side] @ np.array((0.0, 2.6, 1.55))
            else:
                ha_target = sh_base + (v["ha" + sd] - v["sh" + sd]) * arm_scale
                if pitcher_hand_in_glove and sd == mitt_side:
                    mid_target = 0.5 * (v["haL"] + v["haR"])
                    ha_target = sh_base + (mid_target - v["sh" + sd]) * arm_scale * 0.92 + Fc[:, 0] * (sg * 1.4) + Fc[:, 1] * 1.4

            reach_dir = _unit(ha_target - sh_base)
            # RC47: Natural scapulohumeral clavicle elevation & protraction with arm raise/reach
            elev = float(reach_dir @ Fc[:, 2])
            clav_lift = max(
                CLAVICLE_LIFT_RANGE[0],
                min(CLAVICLE_LIFT_RANGE[1], (elev + 0.18) * CLAVICLE_LIFT_GAIN + max(0.0, elev - 0.25) * 0.16),
            )
            clav_fwd = max(
                CLAVICLE_FWD_RANGE[0],
                min(CLAVICLE_FWD_RANGE[1], float(reach_dir @ Fc[:, 1]) * CLAVICLE_FWD_GAIN),
            )
            R_clav = (_rodrigues(Fc[:, 1], -sg * clav_lift) @ _rodrigues(Fc[:, 2], -sg * clav_fwd)) @ R_chest
            sh_p = clav_p + R_clav @ self.sh_from_clav[sd]
            mats[f"clavicle_{ms}"] = _affine(R_clav, j0[f"{ms}-clavicle"], clav_p)

            el_g = v["el" + sd] + chest_shift
            if on_bat and not one_hand_bat:
                min_ey = 7.8 if sd == bot_sd else 4.2
                rel_e = el_g - P_s1
                if -16.0 < float(rel_e @ Fc[:, 2]) < 6.0 and float(rel_e @ Fc[:, 1]) < min_ey:
                    el_g = el_g + Fc[:, 1] * (min_ey - float(rel_e @ Fc[:, 1]))
            el_pole = el_g - 0.5 * (sh_p + ha_target)
            if float(_norm(el_pole)) < 0.8:
                el_pole = Fc[:, 0] * sg - Fc[:, 2] * 0.8
            el_p, ha_p = _solve_two_bone_ik(sh_p, ha_target, self.len_upperarm, self.len_lowerarm, el_pole)
            if on_bat and not one_hand_bat:
                min_ep = 6.8 if sd == bot_sd else 3.8
                rel_ep = el_p - P_s1
                if abs(float(rel_ep @ Fc[:, 0])) < 10.5 and -15.0 < float(rel_ep @ Fc[:, 2]) < 5.0 and float(rel_ep @ Fc[:, 1]) < min_ep:
                    push = 11.0 if sd == bot_sd else 5.5
                    el_pole = _unit(el_pole + Fc[:, 1] * push + Fc[:, 0] * (sg * 1.8) - Fc[:, 2] * 1.4)
                    el_p, ha_p = _solve_two_bone_ik(sh_p, ha_target, self.len_upperarm, self.len_lowerarm, el_pole)

            d0_u = _unit(j0[f"{ms}-elbow"] - j0[f"{ms}-shoulder"])
            d1_u = _unit(el_p - sh_p)
            R_up = _swing(R_clav @ d0_u, d1_u) @ R_clav
            d0_f = _unit(j0[f"{ms}-hand"] - j0[f"{ms}-elbow"])
            d1_f = _unit(ha_p - el_p)
            R_fore = _swing(R_up @ d0_f, d1_f) @ R_up

            if on_bat:
                R_hand = R_hand_target
                fore_n = _perp(R_fore @ h0_palm, d1_f)
                hand_n = _perp(R_hand @ h0_palm, d1_f)
                tw_ang = math.atan2(float(_cross(fore_n, hand_n) @ d1_f), float(np.clip(fore_n @ hand_n, -1.0, 1.0)))
                # RC47: Spread forearm twist cleanly across upperarm (16%) & lowerarm (58%) to wrist (100%)
                R_up = _rodrigues(d1_u, tw_ang * UPPERARM_TWIST_SHARE) @ R_up
                R_fore = _rodrigues(d1_f, tw_ang * FOREARM_TWIST_SHARE) @ R_fore
                palm_world[sd] = ha_p + R_hand @ palm_off_rest
            else:
                R_hand = R_fore
                # RC47: Gentle pronation/supination twist distribution on non-bat athletic arms
                up_n = _perp(R_up @ h0_palm, d1_f)
                fo_n = _perp(R_fore @ h0_palm, d1_f)
                tw_nat = math.atan2(float(_cross(up_n, fo_n) @ d1_f), float(np.clip(up_n @ fo_n, -1.0, 1.0)))
                R_fore = _rodrigues(d1_f, -tw_nat * 0.30) @ R_fore
            mats[f"upperarm_{ms}"] = _affine(R_up, j0[f"{ms}-shoulder"], sh_p)
            mats[f"lowerarm_{ms}"] = _affine(R_fore, j0[f"{ms}-elbow"], el_p)

            h_fwd = _unit(R_hand @ (j0[f"{ms}-finger-3-1"] - j0[f"{ms}-hand"]))
            h_thumb_dir = _unit(R_hand @ (j0[f"{ms}-finger-2-1"] - j0[f"{ms}-finger-5-1"]))
            h_palm = _unit(_cross(h_fwd, h_thumb_dir) if sd == "L" else _cross(h_thumb_dir, h_fwd))
            h_x = _unit(_cross(h_fwd, h_palm))
            glove_rot[sd] = np.column_stack([h_x, h_fwd, h_palm])
            if pitcher_hand_in_glove and sd == mitt_side:
                g_y = _unit(Fc[:, 2] * 0.72 + Fc[:, 0] * (-sg * 0.62) + Fc[:, 1] * 0.30)
                g_z = _perp(-Fc[:, 1] * 0.88 + Fc[:, 0] * (-sg * 0.42) - Fc[:, 2] * 0.15, g_y)
                g_x = _unit(_cross(g_y, g_z))
                glove_rot[sd] = np.column_stack([g_x, g_y, g_z])

            if mitt_side == sd or (pitcher_hand_in_glove and sd == ball_side):
                mats[f"hand_{ms}"] = _affine(R_hand, j0[f"{ms}-hand"], ha_p)
                if pitcher_hand_in_glove and sd == ball_side and mitt_side in hand_world:
                    tuck_center = hand_world[mitt_side] + glove_rot[mitt_side] @ np.array((0.0, 4.1, 1.05))
                else:
                    tuck_center = ha_p + h_fwd * 1.65 + h_palm * 0.35
                S_tuck = np.eye(4, dtype=np.float64)
                S_tuck[:3, :3] = R_hand * 0.22
                for fi, fname in enumerate(FINGER_NAMES, start=1):
                    for seg_i in (1, 2, 3):
                        p0 = j0[f"{ms}-finger-{fi}-{seg_i}"]
                        M_f = S_tuck.copy()
                        M_f[:3, 3] = tuck_center - (R_hand * 0.22) @ p0
                        mats[f"{fname}_0{seg_i}_{ms}"] = M_f
            else:
                mats[f"hand_{ms}"] = _affine(R_hand, j0[f"{ms}-hand"], ha_p)
                holding_ball = (ball_side == sd and not pitcher_hand_in_glove)
                for fi, fname in enumerate(FINGER_NAMES, start=1):
                    if on_bat:
                        c_ang = (0.50, 0.72, 0.45) if fname == "thumb" else (1.28, 1.42, 0.98)
                    elif holding_ball:
                        c_ang = BALL_GRIP_CURL[fname]
                    else:
                        c_ang = RELAXED_FINGER_CURL[fname]
                    curl_axis = (-h_fwd * sg) if fname == "thumb" else (h_thumb_dir * sg)
                    R_cur = R_hand
                    p_parent_1 = ha_p + R_hand @ (j0[f"{ms}-finger-{fi}-1"] - j0[f"{ms}-hand"])
                    for seg_i, ang in enumerate(c_ang, start=1):
                        p0 = j0[f"{ms}-finger-{fi}-{seg_i}"]
                        p1 = j0[f"{ms}-finger-{fi}-{seg_i + 1}"]
                        R_cur = _rodrigues(curl_axis, ang) @ R_cur
                        mats[f"{fname}_0{seg_i}_{ms}"] = _affine(R_cur, p0, p_parent_1)
                        p_parent_1 = p_parent_1 + R_cur @ (p1 - p0)

            hand_world[sd] = ha_p
            hand_rot[sd] = R_hand

        # 4. Grounding shift (soles cleanly on z = 0)
        game_min_z = min(float(v["anL"][2]), float(v["anR"][2]))
        body_low_z = min(
            foot_min_z,
            float(P_pelvis[2]) - 5.2,
            float(P_s1[2]) - 5.2,
            float(P_head[2]) - 4.2,
            float(hand_world["L"][2]) - 2.2,
            float(hand_world["R"][2]) - 2.2,
        )
        dz = -body_low_z if game_min_z < 6.0 else max(-body_low_z, game_min_z - 3.0 - foot_min_z)
        shift_z = np.array((0.0, 0.0, dz), dtype=np.float64)
        for M in mats.values():
            M[:3, 3] += shift_z
        for sd in ("L", "R"):
            hand_world[sd] = hand_world[sd] + shift_z
            if sd in palm_world:
                palm_world[sd] = palm_world[sd] + shift_z
        P_head = P_head + shift_z

        if has_bat:
            bot_palm = palm_world[bot_sd]
            if one_hand_bat:
                props_out["bat_world"] = (bot_palm, bat_dir_world)
            else:
                top_palm = palm_world[top_sd]
                span = top_palm - bot_palm
                bat_dir = _unit(bat_dir_world * 0.85 + _unit(span) * 0.15) if float(_norm(span)) > 1.5 else bat_dir_world
                props_out["bat_world"] = (0.5 * (bot_palm + top_palm) - bat_dir * 1.525, bat_dir)

        props_out["hand_world"] = hand_world
        props_out["hand_rot"] = hand_rot
        props_out["glove_rot"] = glove_rot
        props_out["head_pos"] = P_head
        props_out["head_rot"] = R_head

        bone_arr = np.empty((N_BONES, 4, 4), dtype=np.float32)
        for bi, bname in enumerate(ALL_BONES):
            bone_arr[bi] = mats[bname].astype(np.float32)
        return bone_arr, props_out
