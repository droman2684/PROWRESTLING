"""Data-driven biomechanical striking library & runtime pose solver for 3D live wrestlers.

Every strike follows the mandatory 9-phase biomechanical kinetic chain:
  1. Neutral fighting stance
  2. Anticipation & preparation (coil / weight load / chamber)
  3. Weight transfer (COM shift over support foot / rear-leg drive)
  4. Coordinated body movement (hips lead shoulders — X-factor torque)
  5. Strike delivery (explosive proximal-to-distal whip)
  6. Contact / maximum extension (synchronized with active hitbox window)
  7. Follow-through (controlled momentum deceleration)
  8. Controlled recovery (re-chamber / retraction)
  9. Return to balanced fighting stance

Figure space: inches, facing +y, +x wrestler's right, +z up.
All spatial offsets scale cleanly by (rig_height / 74.0) and model leg lengths so
cruiserweights (70 in) through super-heavyweights (79+ in) animate with authentic proportions.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Dict, Optional, Tuple

import numpy as np

from render3d.fastmath import vlen

from render3d.alive import HIPS, UPPER, _pitch_about

REF_HEIGHT_IN = 74.0
FIST_OFFSET_IN = 3.2          # wrist to striking knuckles
SOLE_OFFSET_IN = 3.2          # ankle to striking sole / instep
FPS_REF = 60.0
TIME_SCALE = 1.15     # every strike's length x this (feel_profile: the CLASSIC feel plays strikes faster)

Vec3 = Tuple[float, float, float]


# ---------------------------------------------------------------------------
# Easing & math helpers
# ---------------------------------------------------------------------------

def ease_curve(k: float, kind: str = "smooth") -> float:
    """Non-linear biomechanical easing curves for anticipation, snap, and recovery.
    Bounded peak slope (< 2.6x linear) so 60 FPS and slow-motion playback stay fluid without frame-to-frame snaps."""
    k = max(0.0, min(1.0, float(k)))
    if kind == "linear":
        return k
    if kind == "ease_in":
        return k * k * (2.0 - k) * 0.35 + (k * k) * 0.65
    if kind == "ease_out":
        return 1.0 - (1.0 - k) ** 2.2
    if kind == "snap":
        # Snappy athletic acceleration with smooth deceleration into impact (peak slope ~2.3x)
        return 1.0 - (1.0 - k) ** 2.35
    if kind == "heavy_snap":
        # Smooth S-curve with brisk mid-swing whip (peak slope ~2.2x, C1 continuous)
        s = k * k * (3.0 - 2.0 * k)
        return s * s * (3.0 - 2.0 * s) * 0.45 + s * 0.55
    if kind == "recoil":
        # Quick initial pull-back, settling smoothly into guard
        return 1.0 - (1.0 - k) ** 2.0
    # default "smooth": C1 cubic smoothstep
    return k * k * (3.0 - 2.0 * k)


def _v(p) -> np.ndarray:
    return np.asarray(p, dtype=np.float64)


def _unit(v: np.ndarray, fallback=(0.0, 1.0, 0.0)) -> np.ndarray:
    n = vlen(v)
    if n < 1e-8:
        return np.asarray(fallback, dtype=np.float64)
    return v / n


def _lerp(a, b, k: float) -> np.ndarray:
    return _v(a) + (_v(b) - _v(a)) * k


def _rot_z(v: np.ndarray, rad: float) -> np.ndarray:
    c, s = math.cos(rad), math.sin(rad)
    return np.array((v[0] * c - v[1] * s, v[0] * s + v[1] * c, v[2]), dtype=np.float64)


def _rot_pt_z(pt: np.ndarray, pivot: np.ndarray, rad: float) -> np.ndarray:
    c, s = math.cos(rad), math.sin(rad)
    dx, dy = pt[0] - pivot[0], pt[1] - pivot[1]
    return np.array((pivot[0] + dx * c - dy * s, pivot[1] + dx * s + dy * c, pt[2]), dtype=np.float64)


def _twist_joints(j: dict, names, pivot, rad: float) -> None:
    """Rotate joints around vertical Z axis through pivot.
    +rad = CCW from above -> right side moves forward (+y), left side moves back (-y)."""
    if abs(rad) < 1e-6:
        return
    c, s = math.cos(rad), math.sin(rad)
    px, py = pivot[0], pivot[1]
    for n in names:
        x, y, z = j[n]
        dx, dy = x - px, y - py
        j[n] = [px + dx * c - dy * s, py + dx * s + dy * c, z]


def _roll_joints(j: dict, names, pivot, rad: float) -> None:
    """Lateral roll around forward Y axis through pivot (+rad = head leans right +x)."""
    if abs(rad) < 1e-6:
        return
    c, s = math.cos(rad), math.sin(rad)
    px, pz = pivot[0], pivot[2]
    for n in names:
        x, y, z = j[n]
        dx, dz = x - px, z - pz
        j[n] = [px + dx * c + dz * s, y, pz - dx * s + dz * c]


def _add_joints(j: dict, names, delta) -> None:
    dx, dy, dz = float(delta[0]), float(delta[1]), float(delta[2])
    if abs(dx) + abs(dy) + abs(dz) < 1e-7:
        return
    for n in names:
        p = j[n]
        j[n] = [p[0] + dx, p[1] + dy, p[2] + dz]


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class StrikeKeyframe:
    """Full-body biomechanical keyframe at normalized time u in [0.0 .. 1.0]."""
    u: float
    ease: str = "smooth"
    # Center-of-mass / pelvis translation (inches on 74 in reference wrestler)
    com_dx: float = 0.0          # + right, - left (shift over left support foot = negative!)
    com_dy: float = 0.0          # + forward weight transfer
    com_dz: float = 0.0          # - knee flexion dip, + drive up
    # Ground-up torso & hip rotation (degrees; +yaw drives RIGHT side forward!)
    pelvis_yaw: float = 0.0
    chest_yaw: float = 0.0       # total chest yaw (hip-shoulder separation = chest_yaw - pelvis_yaw)
    torso_lean: float = 0.0      # + lean forward, - lean back (counterbalance)
    torso_roll: float = 0.0      # + lean right, - lean left
    head_pitch: float = 0.0      # + chin down/tucked, - chin up
    # Footwork & pivot (degrees / inches)
    support_pivot: float = 0.0   # planted support foot yaw (+ = CCW = outward for left support foot!)
    rear_pivot: float = 0.0      # rear heel pivot on right punches (0..1)
    lead_step_y: float = 0.0     # controlled forward lead-foot step-in (inches)
    lead_step_x: float = 0.0     # lateral step adjustment (inches)
    lead_step_z: float = 0.0     # subtle foot skim lift during step (inches)
    # Shoulder protraction (inches along forward chest axis)
    sh_protract_l: float = 0.0
    sh_protract_r: float = 0.0
    # Left & Right hand positions relative to shoulder (inches in torso-aligned/figure frame)
    # Used when aim_blend < 1.0; blended smoothly with live target when aim_blend > 0.
    hand_l: Vec3 = (-2.0, 9.5, -6.5)
    hand_r: Vec3 = (2.0, 7.5, -7.0)
    # Additional curved arc offset during aim (inches in figure space: e.g. hook wide arc!)
    arc_l: Vec3 = (0.0, 0.0, 0.0)
    arc_r: Vec3 = (0.0, 0.0, 0.0)
    # Target aim blend (0 = authored hand_l/r, 1 = steered onto opponent target + arc)
    aim_l: float = 0.0
    aim_r: float = 0.0
    # Explicit figure-space elbow pole direction (eliminates IK pole flips!)
    pole_l: Vec3 = (-0.55, -0.15, -0.82)
    pole_r: Vec3 = (0.55, -0.15, -0.82)
    # Kicking leg parameters (active when StrikeDef.kick_leg is "R" or "L")
    # kick_ank: offset from kicking hip in LEG-LENGTH fractions (x right, y forward, z up)
    kick_active: float = 0.0     # 0 = planted on base_feet, 1 = controlled by kick_ank / kick_aim
    kick_ank: Vec3 = (0.05, -0.05, -0.95)
    kick_arc: Vec3 = (0.0, 0.0, 0.0)   # curved swing offset in inches when kick_aim > 0
    kick_aim: float = 0.0        # 0..1 steer ankle/sole onto live opponent target
    kick_pole: Vec3 = (0.15, 0.90, 0.35)
    kick_toe: Vec3 = (0.0, 0.92, -0.38)  # unit direction ankle -> toe in figure space


@dataclass(frozen=True)
class StrikeDef:
    """Reusable, engine-wide strike definition synchronizing animation, timing, collision & feel."""
    move_id: str
    display_name: str
    category: str                # "punch" | "kick" | "wrestling_strike" | "ground_strike"
    classification: str          # "quick" | "standard" | "heavy" | "contextual"
    limb: str                    # "L_hand" | "R_hand" | "both_hands" | "R_foot" | "L_foot" | "R_knee"
    starting_stance: str = "orthodox"
    # Timing in 60 FPS reference frames (frame-rate independent via duration_s property)
    anticipation_frames: int = 6
    execution_frames: int = 6
    followthrough_frames: int = 5
    recovery_frames: int = 10
    contact_frame: int = 12
    active_window_frames: Tuple[int, int] = (11, 15)
    # Gameplay & collision parameters
    damage: float = 4.5
    stamina_cost: float = 4.0
    effective_range_in: float = 44.0     # center-to-center max honest reach in inches
    min_range_in: float = 14.0
    target_height: str = "head"          # "head" | "chest" | "midsection" | "low" | "ground"
    target_height_in: Tuple[float, float] = (50.0, 74.0)
    forward_displacement_in: float = 3.0
    max_facing_angle_deg: float = 52.0
    hitbox_radius_in: float = 8.0
    # Reactions & presentation
    hit_reaction: str = "head_medium"
    reaction_dir: float = -1.0           # -1 = knocks opp head to opp's left, +1 = right, 0 = straight back
    block_reaction: str = "guard_light"
    miss_reaction: str = "whiff_light"
    sfx_event: str = "punch_2"
    hit_stop_frames: int = 3
    camera_shake_in: float = 0.8
    cancel_window_u: float = 0.72
    heavy: bool = False
    knockdown_on_counter: bool = False
    hand_fist: Tuple[float, float] = (1.0, 1.0)
    kick_leg: Optional[str] = None       # "R" | "L" | None
    support_leg: Optional[str] = None    # "L" | "R" | None
    whiff_extra_frames: int = 5
    phases: Tuple[StrikeKeyframe, ...] = field(default_factory=tuple)

    @property
    def total_frames(self) -> int:
        return self.anticipation_frames + self.execution_frames + self.followthrough_frames + self.recovery_frames

    @property
    def duration_s(self) -> float:
        return self.total_frames / FPS_REF * TIME_SCALE

    @property
    def whiff_duration_s(self) -> float:
        return (self.total_frames + self.whiff_extra_frames) / FPS_REF * TIME_SCALE

    @property
    def contact_u(self) -> float:
        return self.contact_frame / max(1, self.total_frames)

    @property
    def active_u_window(self) -> Tuple[float, float]:
        # WRC23.1: the limb arrives at contact_frame now, not five frames early, so nothing lands
        # before it (hits used to register with the fist still 7 in short)
        t = max(1, self.total_frames)
        lo, hi = self.active_window_frames
        if self.move_id == "running_spear":             # the whole body hits, whenever it gets there
            return (lo / t, hi / t)
        return (max(lo, min(hi - 1, self.contact_frame)) / t, hi / t)

    @property
    def hit_stop_s(self) -> float:
        return self.hit_stop_frames / FPS_REF

    def active_limb_bones(self) -> Tuple[str, ...]:
        if self.limb == "L_hand":
            return ("LeftHand", "LeftForeArm")
        if self.limb == "R_hand":
            return ("RightHand", "RightForeArm")
        if self.limb == "both_hands":
            return ("LeftHand", "RightHand", "LeftForeArm", "RightForeArm")
        if self.limb == "R_foot":
            return ("RightFoot", "RightToeBase", "RightLeg")
        if self.limb == "L_foot":
            return ("LeftFoot", "LeftToeBase", "LeftLeg")
        if self.limb == "R_knee":
            return ("RightLeg", "RightUpLeg")
        return ("RightHand",)


# ---------------------------------------------------------------------------
# Keyframe interpolation
# ---------------------------------------------------------------------------

_SCALAR_FIELDS = (
    "com_dx", "com_dy", "com_dz",
    "pelvis_yaw", "chest_yaw", "torso_lean", "torso_roll", "head_pitch",
    "support_pivot", "rear_pivot", "lead_step_y", "lead_step_x", "lead_step_z",
    "sh_protract_l", "sh_protract_r",
    "aim_l", "aim_r", "kick_active", "kick_aim",
)
_VEC3_FIELDS = (
    "hand_l", "hand_r", "arc_l", "arc_r", "pole_l", "pole_r",
    "kick_ank", "kick_arc", "kick_pole", "kick_toe",
)


def sample_keyframes(phases: Tuple[StrikeKeyframe, ...], u: float) -> Dict[str, object]:
    """Sample StrikeKeyframe sequence at normalized time u in [0.0 .. 1.0]."""
    u = max(0.0, min(1.0, float(u)))
    if u <= phases[0].u:
        kf = phases[0]
        return {f: getattr(kf, f) for f in _SCALAR_FIELDS + _VEC3_FIELDS}
    for k0, k1 in zip(phases, phases[1:]):
        if u <= k1.u:
            span = max(1e-6, k1.u - k0.u)
            t = ease_curve((u - k0.u) / span, k1.ease)
            out: Dict[str, object] = {}
            for f in _SCALAR_FIELDS:
                a, b = getattr(k0, f), getattr(k1, f)
                out[f] = a + (b - a) * t
            for f in _VEC3_FIELDS:
                a, b = getattr(k0, f), getattr(k1, f)
                out[f] = (
                    a[0] + (b[0] - a[0]) * t,
                    a[1] + (b[1] - a[1]) * t,
                    a[2] + (b[2] - a[2]) * t,
                )
            return out
    kf = phases[-1]
    return {f: getattr(kf, f) for f in _SCALAR_FIELDS + _VEC3_FIELDS}


# WRC23.1: the kinetic chain in time. Every channel is one continuous curve through its keys (no stop at
# each key), the hips run ahead of the chest and the chest ahead of the limb, and the limb is still
# gathering speed when it lands: it is the opponent that stops it, not the easing.
_HIP_FIELDS = frozenset(("com_dx", "com_dy", "com_dz", "pelvis_yaw"))
_CHEST_FIELDS = frozenset(("chest_yaw", "torso_lean", "torso_roll", "sh_protract_l", "sh_protract_r"))
HIP_LEAD_FRAMES = 2.4           # 60 fps frames the hips are ahead of the striking limb
CHEST_LEAD_FRAMES = 1.2
CONTACT_SLOPE = 1.9             # limb speed on landing, x its average over the last key segment
MIN_DELIVERY_FRAMES = {"hand": 7.0, "foot": 9.0}     # cocked -> contact: 0.12 s / 0.15 s
_CURVES: Dict[str, dict] = {}


def pchip_tangents(t: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Monotone cubic (Fritsch-Carlson) tangents: zero where a channel turns round, never an overshoot."""
    h = np.diff(t)[:, None]
    d = np.diff(y, axis=0) / h
    m = np.zeros_like(y)
    if len(t) > 2:
        w1, w2 = 2.0 * h[1:] + h[:-1], h[1:] + 2.0 * h[:-1]
        same = d[:-1] * d[1:] > 1e-12
        with np.errstate(divide="ignore", invalid="ignore"):
            hm = (w1 + w2) / (w1 / d[:-1] + w2 / d[1:])
        m[1:-1] = np.where(same, hm, 0.0)
    return m


def hermite(y0, y1, m0, m1, h: float, k: float):
    k2, k3 = k * k, k * k * k
    return ((2.0 * k3 - 3.0 * k2 + 1.0) * y0 + (k3 - 2.0 * k2 + k) * h * m0
            + (3.0 * k2 - 2.0 * k3) * y1 + (k3 - k2) * h * m1)


def _strike_curves(strike: StrikeDef) -> dict:
    c = _CURVES.get(strike.move_id)
    if c is not None and c["phases"] is strike.phases:
        return c
    ph = strike.phases
    t = np.array([kf.u for kf in ph], dtype=np.float64)
    names, cols, group = [], [], []
    for f in _SCALAR_FIELDS + _VEC3_FIELDS:
        v = np.array([np.atleast_1d(getattr(kf, f)) for kf in ph], dtype=np.float64)
        g = 0 if f in _HIP_FIELDS else (1 if f in _CHEST_FIELDS else 2)
        names.append((f, len(group), v.shape[1]))
        cols.append(v)
        group += [g] * v.shape[1]
    y, group = np.concatenate(cols, axis=1), np.array(group)
    ci = int(np.argmin(np.abs(t - strike.contact_u)))
    frames = float(strike.total_frames)
    k0 = max(0, ci - 1)
    if strike.kick_leg != "BOTH" and ci >= 2:
        # the cocked key: where the striking limb is farthest from where it lands
        foot = strike.kick_leg in ("L", "R")
        fld = "kick_ank" if foot else ("hand_l" if strike.limb == "L_hand" else "hand_r")
        i0 = next(i for n, i, _w in names if n == fld)
        far = np.linalg.norm(y[1:ci, i0:i0 + 3] - y[ci, i0:i0 + 3], axis=1)
        k0 = 1 + int(np.argmax(far))
        want = t[ci] - MIN_DELIVERY_FRAMES["foot" if foot else "hand"] / frames
        cocked = max(0.35 * t[ci], min(t[k0], want))
        if cocked < t[k0] - 1e-6:                      # give the delivery its time out of the wind-up
            old = t.copy()
            t[:k0 + 1] = old[:k0 + 1] * cocked / old[k0]
            t[k0:ci + 1] = cocked + (old[k0:ci + 1] - old[k0]) * (old[ci] - cocked) / (old[ci] - old[k0])
    right = pchip_tangents(t, y)
    left = right.copy()
    if strike.kick_leg != "BOTH" and ci >= 1:
        sec = (y[ci] - y[ci - 1]) / (t[ci] - t[ci - 1])
        left[ci] = np.where(group == 2, CONTACT_SLOPE * sec, left[ci])
    c = _CURVES[strike.move_id] = {"phases": ph, "t": t, "y": y, "l": left, "r": right, "names": names, "group": group,
                                   "ci": ci, "cocked": k0,
                                   "lead": (HIP_LEAD_FRAMES / frames, CHEST_LEAD_FRAMES / frames, 0.0)}
    return c


def _delivery_warp(strike: StrikeDef):
    """(u values, warped u values) from the cocked key to contact, so the striking limb covers ground like
    a thrown one: slowly out of the wind-up, fastest as it lands. Measured on the limb's real path (the aim
    and the body's turn bend it, so the keys alone can't say where it is), on a reference figure."""
    from render3d import poses as P
    c = _strike_curves(strike)
    if "warp" in c:
        return c["warp"]
    c["warp"] = None                                   # evaluate_strike below samples the plain curves
    base = {n: list(v) for n, v in P.stance().items()}
    feet = {s_: (_v(base["an" + s_]), _v(base["to" + s_])) for s_ in ("L", "R")}
    foot = bool(strike.kick_leg)
    side = "L" if (strike.limb.startswith("L") or strike.kick_leg == "L") else "R"
    u1 = float(c["t"][c["ci"]])
    u0 = 0.0 if strike.kick_leg == "BOTH" else float(c["t"][c["cocked"]])
    us = np.linspace(u0, u1, 65)
    high = {"head": 58.0, "chest": 48.0, "midsection": 40.0, "low": 22.0}.get(strike.target_height, 6.0)
    tgt = np.array((0.0, 24.0 if strike.category == "ground_strike" else 34.0, high))
    pts = []
    for u in us:
        _j, hands, ft = evaluate_strike(strike, base, feet, float(u), target_fig=tgt)
        pts.append(_v(ft[side][0]) if foot else _v(hands[side][0]))
    step = np.linalg.norm(np.diff(np.array(pts), axis=0), axis=1)
    if step.sum() < 4.0:
        return None
    # a floor under each step keeps the warp from skipping a pause in one frame
    s = np.concatenate([[0.0], np.cumsum(np.maximum(step, 0.12 * step.mean()))])
    tau = np.linspace(0.0, 1.0, 65)
    want = tau ** CONTACT_SLOPE * 0.88 + tau * 0.12
    c["warp"] = (us, np.interp(want * s[-1], s, us))
    return c["warp"]


def sample_strike(strike: StrikeDef, u: float) -> Dict[str, object]:
    """All channels of `strike` at u, on continuous curves with the hips and chest leading the limb."""
    c = _strike_curves(strike)
    t, y = c["t"], c["y"]
    u = max(0.0, min(1.0, float(u)))
    w = _delivery_warp(strike)
    if w is not None and w[0][0] < u < w[0][-1]:
        u = float(np.interp(u, w[0], w[1]))
    bump = min(1.0, 6.0 * u, 3.0 * (1.0 - u))          # no lead at either end: both are the guard
    row = np.empty(y.shape[1])
    for g, lead in enumerate(c["lead"]):
        ug = min(1.0, u + lead * bump)
        i = min(len(t) - 2, max(0, int(np.searchsorted(t, ug, side="left")) - 1))
        h = t[i + 1] - t[i]
        sel = c["group"] == g
        k = max(0.0, min(1.0, (ug - t[i]) / max(1e-9, h)))
        row[sel] = hermite(y[i, sel], y[i + 1, sel], c["r"][i, sel], c["l"][i + 1, sel], h, k)
    return {f: (float(row[i]) if w == 1 else (float(row[i]), float(row[i + 1]), float(row[i + 2])))
            for f, i, w in c["names"]}


# ---------------------------------------------------------------------------
# Biomechanical Pose Evaluator
# ---------------------------------------------------------------------------

def _default_target(strike: StrikeDef, base: dict, sc: float) -> np.ndarray:
    """Fallback target in figure space when shadow-boxing / whiffing into air."""
    hd = _v(base["head"])
    pel = _v(base["pelvis"])
    y_reach = max(24.0, (strike.effective_range_in - 9.0) * sc)
    if strike.target_height == "head":
        return np.array((0.0, y_reach, hd[2] - 2.5 * sc), dtype=np.float64)
    if strike.target_height == "chest":
        return np.array((0.0, y_reach, pel[2] + 16.0 * sc), dtype=np.float64)
    if strike.target_height == "midsection":
        return np.array((0.0, y_reach, pel[2] + 5.5 * sc), dtype=np.float64)
    if strike.target_height == "low":
        return np.array((3.5 * sc, y_reach * 0.90, 21.0 * sc), dtype=np.float64)
    # ground
    return np.array((0.0, 18.0 * sc, 6.0 * sc), dtype=np.float64)


def _mirror_keyframe_sample(k: Dict[str, object]) -> Dict[str, object]:
    """Mirror a sampled StrikeKeyframe dict across the sagittal (X=0) plane for southpaw stance."""
    m = dict(k)
    m["com_dx"] = -float(k["com_dx"])
    m["pelvis_yaw"] = -float(k["pelvis_yaw"])
    m["chest_yaw"] = -float(k["chest_yaw"])
    m["torso_roll"] = -float(k["torso_roll"])
    m["support_pivot"] = -float(k["support_pivot"])
    m["rear_pivot"] = -float(k["rear_pivot"])
    m["lead_step_x"] = -float(k["lead_step_x"])
    m["sh_protract_l"], m["sh_protract_r"] = k["sh_protract_r"], k["sh_protract_l"]
    m["aim_l"], m["aim_r"] = k["aim_r"], k["aim_l"]

    def _mx(v):
        return (-float(v[0]), float(v[1]), float(v[2]))

    m["hand_l"], m["hand_r"] = _mx(k["hand_r"]), _mx(k["hand_l"])
    m["arc_l"], m["arc_r"] = _mx(k["arc_r"]), _mx(k["arc_l"])
    m["pole_l"], m["pole_r"] = _mx(k["pole_r"]), _mx(k["pole_l"])
    m["kick_ank"] = _mx(k["kick_ank"])
    m["kick_arc"] = _mx(k["kick_arc"])
    m["kick_pole"] = _mx(k["kick_pole"])
    m["kick_toe"] = _mx(k["kick_toe"])
    return m


def evaluate_strike(
    strike: StrikeDef,
    base: dict,
    base_feet: dict,
    u: float,
    target_fig=None,
    legs=None,
    rig_height: float = REF_HEIGHT_IN,
    whiff: float = 0.0,
    support_fig=None,
    mirror_x: bool = False,
):
    """Evaluate full-body biomechanical pose for `strike` at normalized time `u`.

    When `mirror_x=True` (southpaw stance), all lateral COM shifts, yaw/roll angles,
    left/right hand targets, elbow poles, footwork steps, and kicking/support legs mirror
    symmetrically across the sagittal plane while still aiming cleanly at `target_fig`.

    Returns `(joints, hands, feet)`:
      - `joints`: figure-space dict for LiveRig
      - `hands`: `{"L": (wrist_xyz, elbow_pole_xyz), "R": (wrist_xyz, elbow_pole_xyz)}`
      - `feet`: `{"L": (ankle, toe, pole_or_None), "R": (ankle, toe, pole_or_None)}`
    """
    sc = max(0.80, min(1.22, float(rig_height) / REF_HEIGHT_IN))
    u_clamped = max(0.0, min(1.0, float(u)))
    over = max(0.0, float(u) - 1.0)
    from render3d import strike_mocap
    k = strike_mocap.apply(strike, u_clamped, sample_strike(strike, u_clamped))      # WRC27.3
    if mirror_x:
        k = _mirror_keyframe_sample(k)

    j = {n: list(v) for n, v in base.items()}
    pelvis0 = _v(j["pelvis"])

    # Whiff overrun: subtle forward momentum carry-through when a heavy strike misses
    whiff_lean = 0.0
    whiff_fwd = 0.0
    if whiff > 0.0 and u > strike.contact_u:
        w_env = float(whiff) * math.sin(math.pi * min(1.0, (u - strike.contact_u) / max(0.25, 1.0 - strike.contact_u + 0.2)))
        whiff_lean = (6.5 if strike.heavy else 3.5) * w_env
        whiff_fwd = (2.2 if strike.heavy else 1.2) * w_env * sc

    # 1. Center-of-Mass / Pelvis Weight Transfer (scaled to character height)
    # Single-leg standing kicks rise smoothly out of the crouched fighting stance onto a tall,
    # athletic support leg (prevents the deep one-legged "chair squat" silhouette during kicks).
    kick_stand_dz = 0.0
    if strike.kick_leg in ("L", "R") and strike.category != "ground_strike":
        kick_stand_dz = 2.4 * float(k["kick_active"]) * sc
    com = np.array((k["com_dx"] * sc, k["com_dy"] * sc + whiff_fwd, k["com_dz"] * sc + kick_stand_dz), dtype=np.float64)
    _add_joints(j, UPPER + HIPS, com)
    _add_joints(j, ("knL", "knR"), com * 0.45)

    # Pivot ALL torso/hip rotations about the MOVED pelvis (prevents bogus lever-arm translation!)
    pelvis = _v(j["pelvis"])

    # 2. Ground-Up Kinetic Chain: Pelvis rotation -> Progressive Spine Twist -> Torso Lean & Roll
    pel_yaw = math.radians(k["pelvis_yaw"])
    ch_yaw = math.radians(k["chest_yaw"])
    lean_rad = math.radians(k["torso_lean"] + whiff_lean)
    roll_rad = math.radians(k["torso_roll"])

    # Pelvis rotates hips & belly
    _twist_joints(j, ("hipL", "hipR"), pelvis, pel_yaw)
    _twist_joints(j, ("belly",), pelvis, pel_yaw + (ch_yaw - pel_yaw) * 0.45)
    # Upper body rotates to full chest_yaw (creating true hip-shoulder X-factor separation!)
    _twist_joints(j, UPPER, pelvis, ch_yaw)

    # Torso lean (pitch) & lateral counterbalance (roll)
    if abs(lean_rad) > 1e-5:
        _pitch_about(j, UPPER, pelvis, lean_rad)
        if strike.kick_leg == "BOTH" and lean_rad < 0.0:
            # WRC30.5: off his feet the hips lie back with the chest (upright hips bent the back 53 degrees)
            _pitch_about(j, ("belly",), pelvis, lean_rad * 0.6)
    if abs(roll_rad) > 1e-5:
        _roll_joints(j, UPPER, pelvis, roll_rad)

    # 3. Head Stabilization: gentle chin tuck only (LiveRig orients Head via shR-shL + neck->head,
    # so avoiding extra head-point twist prevents 1-frame neck-axis jitter while keeping eyes forward)
    neck_p = _v(j["neck"])
    hp_rad = math.radians(k["head_pitch"] * 0.55)
    if abs(hp_rad) > 1e-5:
        _pitch_about(j, ("head",), neck_p, hp_rad)

    # 4. Clavicle / Shoulder Protraction along chest forward vector
    sh_fwd = _rot_z(np.array((0.0, 1.0, 0.0)), ch_yaw)
    if abs(k["sh_protract_l"]) > 1e-4:
        _add_joints(j, ("shL",), sh_fwd * (k["sh_protract_l"] * sc))
    if abs(k["sh_protract_r"]) > 1e-4:
        _add_joints(j, ("shR",), sh_fwd * (k["sh_protract_r"] * sc))

    # 5. Coordinated Arms (Shoulder -> Elbow Pole -> Wrist/Knuckles)
    T = _v(target_fig) if target_fig is not None else _default_target(strike, base, sc)
    # Cap target reach smoothly so arm IK never over-stretches into singularity
    hands = {}
    for side, sgn, hk, ak, aimk, pk in (
        ("L", -1.0, "hand_l", "arc_l", "aim_l", "pole_l"),
        ("R", +1.0, "hand_r", "arc_r", "aim_r", "pole_r"),
    ):
        sh = _v(j["sh" + side])
        # Authored hand offset rotates partially with chest yaw for natural anatomical framing
        h_off = _rot_z(np.array(k[hk], dtype=np.float64) * sc, ch_yaw * 0.72)
        authored_wrist = sh + h_off
        aim_w = float(k[aimk])
        if aim_w > 1e-4:
            # Aim knuckles (wrist backed off by FIST_OFFSET_IN along shoulder->target)
            d_t = T - sh
            dist_t = float(np.linalg.norm(d_t))
            u_t = d_t / max(1e-6, dist_t)
            # Clamp target distance to honest arm reach (~24.5 in on 74 in wrestler)
            max_arm = 24.8 * sc
            eff_dist = min(dist_t, max_arm)
            fist_tgt = sh + u_t * eff_dist
            wrist_tgt = fist_tgt - u_t * (FIST_OFFSET_IN * sc)
            arc_off = np.array(k[ak], dtype=np.float64) * sc
            wrist = _lerp(authored_wrist, wrist_tgt, aim_w) + arc_off
        else:
            arc_off = np.array(k[ak], dtype=np.float64) * sc
            wrist = authored_wrist + arc_off

        # Transform pole hint cleanly with chest orientation
        pole_dir = _rot_z(np.array(k[pk], dtype=np.float64), ch_yaw * 0.55)
        pole_dir = _unit(pole_dir, fallback=(sgn * 0.6, -0.2, -0.8))

        # Keep game-joint elbow synced too (for fallback/debug visualization)
        mid = 0.5 * (sh + wrist) + pole_dir * (5.5 * sc)
        j["el" + side] = list(mid)
        j["ha" + side] = list(wrist)
        hands[side] = (wrist, pole_dir)

    # 6. Grounded Footwork, Pivots, & Kicking Leg Kinematics
    # Start from the model's EXACT stance feet so planted feet never slide!
    aL0, tL0 = _v(base_feet["L"][0]), _v(base_feet["L"][1])
    aR0, tR0 = _v(base_feet["R"][0]), _v(base_feet["R"][1])

    if strike.kick_leg in ("L", "R"):
        k_side = strike.kick_leg
        if mirror_x:
            k_side = "L" if k_side == "R" else "R"
        s_side = "L" if k_side == "R" else "R"
        sa0, st0 = (aL0, tL0) if s_side == "L" else (aR0, tR0)
        if support_fig is not None:
            sa0, st0 = _v(support_fig[0]), _v(support_fig[1])
        ka0, kt0 = (aR0, tR0) if k_side == "R" else (aL0, tL0)

        # Support foot: pinned at sa0, pivoting cleanly on ball/ankle!
        sup_piv = math.radians(k["support_pivot"])
        st_piv = _rot_pt_z(st0, sa0, sup_piv) if abs(sup_piv) > 1e-5 else st0.copy()
        feet_map = {s_side: (sa0.copy(), st_piv, None)}

        # Kicking leg: hip -> chamber -> target extension -> re-chamber -> plant
        if legs is not None and not mirror_x:
            H0, th, sh_len = _v(legs[0]), float(legs[1]), float(legs[2])
        elif legs is not None and mirror_x:
            H0, th, sh_len = _v(base["hip" + k_side]), float(legs[1]), float(legs[2])
        else:
            H0, th, sh_len = _v(base["hip" + k_side]), 17.2 * sc, 16.8 * sc
        Lg = th + sh_len
        # Shift kicking hip along with pelvis COM & yaw
        H_cur = _rot_pt_z(H0 + com, pelvis, pel_yaw)

        k_act = float(k["kick_active"])
        if k_act <= 1e-4:
            feet_map[k_side] = (ka0.copy(), kt0.copy(), None)
        else:
            k_rel = np.array(k["kick_ank"], dtype=np.float64) * Lg
            authored_ank = H_cur + k_rel
            k_aim = float(k["kick_aim"])
            # Strict forward-facing reachable cone for single-leg kicks:
            # Never drag or wrap the kicking boot sideways/behind the torso to chase an off-axis target!
            eff_aim = 0.0
            if k_aim > 1e-4 and target_fig is not None:
                d_leg = T - H_cur
                dy_l = float(d_leg[1])
                dx_l = float(d_leg[0])
                dh_l = math.hypot(dx_l, dy_l)
                # WRC23.1: the limits come in over a few inches (as switches they threw the boot 20 in in a frame)
                near_w = max(0.0, min(1.0, (dy_l - 4.0) / 10.0)) * max(0.0, min(1.0, (Lg * 1.42 - dh_l) / (Lg * 0.10)))
                if near_w > 0.0:
                    ang_l = abs(math.atan2(dx_l, dy_l))
                    cone_full = math.radians(20.0)
                    cone_max = math.radians(34.0)
                    if ang_l < cone_max:
                        cone_w = 1.0 if ang_l <= cone_full else (cone_max - ang_l) / (cone_max - cone_full)
                        eff_aim = k_aim * cone_w * near_w
            if eff_aim > 1e-4:
                d_leg = T - H_cur
                dl = float(np.linalg.norm(d_leg))
                u_leg = d_leg / max(1e-6, dl)
                # Keep ankle within honest 94.5% of leg length so knee stays athletic (never hyperextended!)
                reach_leg = Lg * 0.945
                aim_ank = H_cur + u_leg * min(dl, reach_leg) - u_leg * (SOLE_OFFSET_IN * sc * 0.65)
                # Clamp lateral steering to the kicking leg's forward corridor (symmetric for R and L!)
                if k_side == "R":
                    aim_ank[0] = max(H_cur[0] - 0.24 * Lg, min(H_cur[0] + 0.34 * Lg, aim_ank[0]))
                else:
                    aim_ank[0] = max(H_cur[0] - 0.34 * Lg, min(H_cur[0] + 0.24 * Lg, aim_ank[0]))
                aim_ank[1] = max(H_cur[1] + 6.0 * sc, aim_ank[1])
                # Ensure kicking ankle never clips beneath the mat
                aim_ank[2] = max(ka0[2], aim_ank[2])
                target_ank = _lerp(authored_ank, aim_ank, eff_aim) + np.array(k["kick_arc"], dtype=np.float64) * sc
            else:
                target_ank = authored_ank + np.array(k["kick_arc"], dtype=np.float64) * sc

            # Blend smoothly from planted stance foot ka0 into active kicking trajectory
            ankle = _lerp(ka0, target_ank, k_act)
            ankle[2] = max(ka0[2], ankle[2])

            # Foot presentation (sole forward vs instep pointed vs flat plant)
            flen = max(5.5, float(np.linalg.norm(kt0 - ka0)))
            toe_dir = _unit(np.array(k["kick_toe"], dtype=np.float64), fallback=(0.0, 0.92, -0.38))
            toe_active = ankle + toe_dir * flen
            toe_planted = kt0 + (ankle - ka0)
            lift_w = min(1.0, max(0.0, (ankle[2] - ka0[2]) / 3.5)) * k_act
            toe = _lerp(toe_planted, toe_active, lift_w)

            # Explicit continuous knee pole vector (co-rotates cleanly with pelvis yaw)
            pole_raw = _rot_z(np.array(k["kick_pole"], dtype=np.float64), pel_yaw * 0.45)
            pole_k = _unit(pole_raw, fallback=(0.15, 0.9, 0.35))
            feet_map[k_side] = (ankle, toe, pole_k if lift_w > 0.08 else None)

        feet = feet_map
    elif strike.kick_leg == "BOTH":
        # Airborne two-boot dropkick: plant & crouch -> release BOTH foot locks -> chamber -> two boots forward -> land
        if legs is not None:
            H0_r, th, sh_len = _v(legs[0]), float(legs[1]), float(legs[2])
        else:
            H0_r, th, sh_len = _v(base["hipR"]), 17.2 * sc, 16.8 * sc
        Lg = th + sh_len
        k_act = float(k["kick_active"])
        feet_map = {}
        for s_side, sgn, a0, t0 in (("L", -1.0, aL0, tL0), ("R", +1.0, aR0, tR0)):
            if k_act <= 1e-4:
                feet_map[s_side] = (a0.copy(), t0.copy(), None)
                continue
            H0_s = np.array((sgn * abs(float(H0_r[0])), float(H0_r[1]), float(H0_r[2])), dtype=np.float64)
            H_cur = _rot_pt_z(H0_s + com, pelvis, pel_yaw)
            k_rel = np.array(k["kick_ank"], dtype=np.float64) * Lg
            k_rel[0] = sgn * 3.2 * sc
            authored_ank = H_cur + k_rel
            k_aim = float(k["kick_aim"])
            eff_aim = 0.0
            if k_aim > 1e-4 and target_fig is not None:
                # Measure forward cone from attacker's pelvis/root (never penalize close-range chest contact!)
                dy_r, dx_r = float(T[1]), float(T[0])
                dh_r = math.hypot(dx_r, dy_r)
                if dy_r > 2.0 and dh_r <= Lg * 1.65:
                    ang_r = abs(math.atan2(dx_r, dy_r))
                    if ang_r < math.radians(38.0):
                        cone_w = 1.0 if ang_r <= math.radians(24.0) else (math.radians(38.0) - ang_r) / math.radians(14.0)
                        eff_aim = k_aim * cone_w
            if eff_aim > 1e-4:
                T_side = T + np.array((sgn * 2.4 * sc, 0.0, 0.0), dtype=np.float64)
                d_leg = T_side - H_cur
                dl = float(np.linalg.norm(d_leg))
                u_leg = d_leg / max(1e-6, dl)
                aim_ank = H_cur + u_leg * min(dl, Lg * 0.95) - u_leg * (SOLE_OFFSET_IN * sc * 0.55)
                aim_ank[2] = max(a0[2], aim_ank[2])
                target_ank = _lerp(authored_ank, aim_ank, eff_aim)
            else:
                target_ank = authored_ank
            ankle = _lerp(a0, target_ank, k_act)
            ankle[2] = max(a0[2], ankle[2])
            flen = max(5.5, float(np.linalg.norm(t0 - a0)))
            toe_dir = _unit(np.array((sgn * 0.06, k["kick_toe"][1], k["kick_toe"][2]), dtype=np.float64), fallback=(0.0, 0.45, 0.88))
            lift_w = min(1.0, max(0.0, (ankle[2] - a0[2]) / 3.0)) * k_act
            toe = _lerp(t0 + (ankle - a0), ankle + toe_dir * flen, lift_w)
            pole_k = _unit(np.array((sgn * 0.22, 0.72, 0.65), dtype=np.float64), fallback=(0.0, 0.72, 0.69))
            feet_map[s_side] = (ankle, toe, pole_k if lift_w > 0.08 else None)
        feet = feet_map
    else:
        # Bilateral grounded punch / upper-body strike:
        # Lead foot performs optional controlled step-in; Rear foot stays planted & pivots heel!
        lead_side = "R" if mirror_x else "L"
        rear_side = "L" if mirror_x else "R"
        aLead0, tLead0 = (aR0, tR0) if lead_side == "R" else (aL0, tL0)
        aRear0, tRear0 = (aL0, tL0) if rear_side == "L" else (aR0, tR0)

        ls_off = np.array((k["lead_step_x"] * sc, k["lead_step_y"] * sc, k["lead_step_z"] * sc), dtype=np.float64)
        aLead = aLead0 + ls_off
        tLead = tLead0 + ls_off
        if abs(k["support_pivot"]) > 1e-5:
            tLead = _rot_pt_z(tLead, aLead, math.radians(k["support_pivot"]))

        aRear = aRear0.copy()
        tRear = tRear0.copy()
        rp = float(k["rear_pivot"])
        if abs(rp) > 1e-4:
            # Pivot rear foot on the ball (tRear stays anchored on mat; ankle/heel swings out and rises slightly!)
            piv_ang = math.radians((-30.0 if not mirror_x else 30.0) * abs(rp))
            aR_rot = _rot_pt_z(aRear0, tRear0, piv_ang)
            aRear = np.array((aR_rot[0], aR_rot[1], aRear0[2] + 1.3 * abs(rp) * sc), dtype=np.float64)
            tRear = tRear0.copy()

        feet = {
            lead_side: (aLead, tLead, None),
            rear_side: (aRear, tRear, None),
        }

    # Whiff overrun smooth ease back to guard
    if over > 0.0:
        rk = ease_curve(min(1.0, over / 0.35), "smooth")
        hd0 = _v(base["head"])
        gL = hd0 + np.array((-3.5 * sc, 7.5 * sc, -6.5 * sc))
        gR = hd0 + np.array((3.5 * sc, 5.0 * sc, -7.2 * sc))
        hands["L"] = (_lerp(hands["L"][0], gL, rk), hands["L"][1])
        hands["R"] = (_lerp(hands["R"][0], gR, rk), hands["R"][1])

    return j, hands, feet


# ---------------------------------------------------------------------------
# Guard pose defaults (used at u=0.0 and u=1.0 for seamless stance transitions)
# Fists up by chin/collarbone, elbows tucked — matches live_rig.guard_pose cleanly!
# ---------------------------------------------------------------------------
_GUARD_HL: Vec3 = (-1.4, 8.2, -1.8)
_GUARD_HR: Vec3 = (1.8, 5.8, -2.8)
_GUARD_PL: Vec3 = (-0.52, -0.15, -0.84)
_GUARD_PR: Vec3 = (0.52, -0.15, -0.84)


def _kf_guard(u: float, ease: str = "smooth") -> StrikeKeyframe:
    return StrikeKeyframe(
        u=u, ease=ease,
        hand_l=_GUARD_HL, hand_r=_GUARD_HR,
        pole_l=_GUARD_PL, pole_r=_GUARD_PR,
    )


# ---------------------------------------------------------------------------
# THE SIX FOUNDATIONAL STRIKES (Prioritized & Biomechanically Authored)
# ---------------------------------------------------------------------------

FOUNDATIONAL_STRIKES: Dict[str, StrikeDef] = {
    # 1. LEFT JAB (Quick: 4 ant / 5 exec / 3 follow / 8 rec = 20 frames @ 60fps = 0.333s)
    "jab": StrikeDef(
        move_id="jab",
        display_name="Left Jab",
        category="punch",
        classification="quick",
        limb="L_hand",
        starting_stance="orthodox",
        anticipation_frames=4,
        execution_frames=5,
        followthrough_frames=3,
        recovery_frames=8,
        contact_frame=9,
        active_window_frames=(8, 11),
        damage=3.2,
        stamina_cost=2.5,
        effective_range_in=44.0,
        min_range_in=14.0,
        target_height="head",
        target_height_in=(52.0, 74.0),
        forward_displacement_in=2.4,
        max_facing_angle_deg=48.0,
        hitbox_radius_in=6.5,
        hit_reaction="head_light",
        reaction_dir=1.0,
        block_reaction="guard_light",
        miss_reaction="whiff_light",
        sfx_event="punch_1",
        hit_stop_frames=2,
        camera_shake_in=0.45,
        cancel_window_u=0.68,
        heavy=False,
        hand_fist=(1.0, 1.0),
        whiff_extra_frames=4,
        phases=(
            _kf_guard(0.00, "smooth"),
            # Max anticipation (u=0.20, frame 4): crisp visible rear coil, lead shoulder loads back, knees flex
            StrikeKeyframe(
                u=0.20, ease="ease_out",
                com_dx=0.9, com_dy=-1.4, com_dz=-1.6,
                pelvis_yaw=9.0, chest_yaw=15.0, torso_lean=2.0, head_pitch=4.0,
                lead_step_y=0.8, lead_step_z=0.55,
                sh_protract_l=-1.5, sh_protract_r=0.7,
                hand_l=(-2.4, 5.2, -1.8), hand_r=(1.5, 5.4, -2.4),
                pole_l=(-0.58, -0.26, -0.77), pole_r=(0.50, -0.15, -0.85),
            ),
            # Mid-execution (u=0.33): lead foot plants forward, hips whip left first (X-factor!)
            StrikeKeyframe(
                u=0.33, ease="smooth",
                com_dx=-0.5, com_dy=1.6, com_dz=-0.9,
                pelvis_yaw=-11.0, chest_yaw=-7.0, torso_lean=5.0, head_pitch=5.0,
                lead_step_y=2.4, lead_step_z=0.2,
                sh_protract_l=1.4, sh_protract_r=-0.6,
                hand_l=(0.4, 15.6, -0.3), hand_r=(0.6, 5.0, -2.0),
                aim_l=0.55,
                pole_l=(-0.48, -0.08, -0.87), pole_r=(0.46, -0.12, -0.88),
            ),
            # Contact / max extension (u=0.45, frame 9): crisp straight extension, left shoulder protects chin, right fist glued to jaw
            StrikeKeyframe(
                u=0.45, ease="snap",
                com_dx=-0.8, com_dy=3.0, com_dz=-0.7,
                pelvis_yaw=-15.0, chest_yaw=-24.0, torso_lean=7.5, head_pitch=6.0,
                lead_step_y=2.9, lead_step_z=0.0,
                sh_protract_l=2.9, sh_protract_r=-1.4,
                hand_l=(1.8, 23.4, 0.8), hand_r=(0.2, 4.8, -1.8),
                aim_l=1.0,
                pole_l=(-0.42, 0.05, -0.90), pole_r=(0.44, -0.12, -0.89),
            ),
            # Follow-through (u=0.60, frame 12): crisp snap-back initiation, balanced stance
            StrikeKeyframe(
                u=0.60, ease="ease_out",
                com_dx=-0.4, com_dy=1.8, com_dz=-0.4,
                pelvis_yaw=-9.0, chest_yaw=-15.0, torso_lean=5.0, head_pitch=4.0,
                lead_step_y=2.0, lead_step_z=0.0,
                sh_protract_l=1.5, sh_protract_r=-0.7,
                hand_l=(0.6, 16.5, -0.6), hand_r=(0.8, 5.2, -2.2),
                aim_l=0.56,
                pole_l=(-0.48, -0.06, -0.88), pole_r=(0.48, -0.12, -0.87),
            ),
            # Recovery (u=0.82): brisk straight-line retraction to guard, lead foot recovers
            StrikeKeyframe(
                u=0.82, ease="recoil",
                com_dx=-0.1, com_dy=0.5, com_dz=-0.2,
                pelvis_yaw=-2.5, chest_yaw=-4.0, torso_lean=1.5, head_pitch=1.5,
                lead_step_y=0.7, lead_step_z=0.3,
                sh_protract_l=0.3, sh_protract_r=-0.2,
                hand_l=(-1.0, 9.4, -1.6), hand_r=(1.5, 5.6, -2.6),
                aim_l=0.10,
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),

    # 2. STANDARD WRESTLING PUNCH (Reference-matched theatrical worked punch:
    #    15 ant [0-250ms] / 7 exec [250-367ms] / 14 follow [367-600ms] / 15 rec [600-850ms] = 51 frames = 850ms)
    "straight_punch": StrikeDef(
        move_id="straight_punch",
        display_name="Standard Wrestling Punch",
        category="punch",
        classification="standard",
        limb="R_hand",
        starting_stance="orthodox",
        anticipation_frames=8,
        execution_frames=5,
        followthrough_frames=6,
        recovery_frames=7,
        contact_frame=12,
        active_window_frames=(11, 14),
        damage=5.0,
        stamina_cost=4.0,
        effective_range_in=46.0,
        min_range_in=14.0,
        target_height="head",
        target_height_in=(50.0, 74.0),
        forward_displacement_in=3.0,
        max_facing_angle_deg=50.0,
        hitbox_radius_in=7.0,
        hit_reaction="head_medium",
        reaction_dir=-1.0,
        block_reaction="guard_light",
        miss_reaction="whiff_light",
        sfx_event="punch_2",
        hit_stop_frames=3,
        camera_shake_in=0.85,
        cancel_window_u=0.72,
        heavy=False,
        hand_fist=(1.0, 1.0),
        whiff_extra_frames=6,
        phases=(
            _kf_guard(0.00, "smooth"),
            # Early wind-up (u=0.14): smooth weight load onto rear leg, asymmetric silhouette begins
            StrikeKeyframe(
                u=0.14, ease="smooth",
                com_dx=1.2, com_dy=-1.1, com_dz=-1.1,
                pelvis_yaw=-10.0, chest_yaw=-18.0, torso_lean=1.0, torso_roll=3.0, head_pitch=2.0,
                rear_pivot=0.0, lead_step_y=0.0,
                sh_protract_l=0.6, sh_protract_r=-1.2,
                hand_l=(-2.0, 10.2, -1.2), hand_r=(6.0, 2.0, -2.8),
                pole_l=(-0.52, -0.10, -0.85), pole_r=(0.68, -0.36, -0.64),
            ),
            # Peak theatrical anticipation (u=0.294, 250ms): wide readable wind-up, clear arm/torso negative space,
            # lead left arm extended forward as sighting/balance arm
            StrikeKeyframe(
                u=0.294, ease="ease_out",
                com_dx=2.1, com_dy=-2.0, com_dz=-1.9,
                pelvis_yaw=-18.0, chest_yaw=-34.0, torso_lean=2.0, torso_roll=5.5, head_pitch=3.0,
                rear_pivot=0.0, lead_step_y=0.0,
                sh_protract_l=1.2, sh_protract_r=-2.2,
                hand_l=(-2.6, 12.2, -0.8), hand_r=(8.6, -3.2, -3.2),
                pole_l=(-0.52, -0.08, -0.85), pole_r=(0.74, -0.44, -0.51),
            ),
            # Mid-delivery sweep (u=0.37, 315ms): rear heel pivots, hips whip ahead of chest (X-factor), wide sweeping arc
            StrikeKeyframe(
                u=0.37, ease="smooth",
                com_dx=-0.3, com_dy=1.2, com_dz=-1.4,
                pelvis_yaw=14.0, chest_yaw=2.0, torso_lean=5.5, torso_roll=-1.5, head_pitch=4.5,
                rear_pivot=0.65, lead_step_y=0.0,
                sh_protract_l=-0.6, sh_protract_r=1.0,
                hand_l=(-1.8, 7.2, -2.4), hand_r=(6.4, 11.5, -1.2),
                arc_r=(3.8, 0.0, 0.3),
                aim_r=0.42,
                pole_l=(-0.48, -0.10, -0.87), pole_r=(0.76, -0.06, -0.65),
            ),
            # Virtual contact presentation (u=0.445, ~378ms): collision-safe endpoint outside opponent mesh,
            # full hip-to-shoulder drive, left hand counter-balanced back
            StrikeKeyframe(
                u=0.445, ease="snap",
                com_dx=-1.5, com_dy=3.0, com_dz=-1.1,
                pelvis_yaw=26.0, chest_yaw=38.0, torso_lean=9.0, torso_roll=-4.5, head_pitch=5.5,
                rear_pivot=1.0, lead_step_y=0.0,
                sh_protract_l=-2.0, sh_protract_r=2.9,
                hand_l=(-3.0, 3.4, -4.4), hand_r=(-0.8, 22.8, 0.6),
                arc_r=(1.4, -1.4, 0.5),
                aim_r=0.90,
                pole_l=(-0.46, -0.16, -0.87), pole_r=(0.72, 0.14, -0.68),
            ),
            # Early follow-through sweep (u=0.52, ~442ms): smooth continuous arc past contact (zero pole snap)
            StrikeKeyframe(
                u=0.52, ease="smooth",
                com_dx=-1.7, com_dy=3.2, com_dz=-1.4,
                pelvis_yaw=29.0, chest_yaw=43.0, torso_lean=11.5, torso_roll=-5.2, head_pitch=6.0,
                rear_pivot=1.0, lead_step_y=0.0,
                sh_protract_l=-2.1, sh_protract_r=2.7,
                hand_l=(-3.5, 2.6, -5.0), hand_r=(-4.5, 18.8, -1.2),
                aim_r=0.35,
                pole_l=(-0.47, -0.19, -0.86), pole_r=(0.64, 0.24, -0.73),
            ),
            # Pronounced theatrical follow-through (u=0.62, ~527ms): sweeping cross-body arc,
            # continued trunk turn & expressive forward inclination (no abrupt reversal)
            StrikeKeyframe(
                u=0.62, ease="ease_out",
                com_dx=-1.9, com_dy=3.4, com_dz=-1.7,
                pelvis_yaw=32.0, chest_yaw=48.0, torso_lean=13.5, torso_roll=-5.8, head_pitch=6.5,
                rear_pivot=1.0, lead_step_y=0.0,
                sh_protract_l=-2.2, sh_protract_r=2.4,
                hand_l=(-4.0, 1.8, -5.6), hand_r=(-7.2, 13.8, -3.0),
                aim_r=0.0,
                pole_l=(-0.48, -0.22, -0.85), pole_r=(0.54, 0.34, -0.77),
            ),
            # Controlled recovery (u=0.82, ~700ms): trunk unwinds, rear heel settles, hands arc smoothly back to guard
            StrikeKeyframe(
                u=0.82, ease="smooth",
                com_dx=-0.6, com_dy=1.0, com_dz=-0.5,
                pelvis_yaw=10.0, chest_yaw=14.0, torso_lean=4.5, torso_roll=-2.0, head_pitch=2.0,
                rear_pivot=0.32, lead_step_y=0.0,
                sh_protract_l=-0.6, sh_protract_r=0.6,
                hand_l=(-1.8, 7.8, -2.2), hand_r=(1.8, 8.8, -2.8),
                aim_r=0.0,
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),

    # 3. RIGHT HOOK (Standard: 8 ant / 7 exec / 5 follow / 12 rec = 32 frames = 0.533s)
    "right_hook": StrikeDef(
        move_id="right_hook",
        display_name="Right Hook",
        category="punch",
        classification="standard",
        limb="R_hand",
        starting_stance="orthodox",
        anticipation_frames=8,
        execution_frames=7,
        followthrough_frames=5,
        recovery_frames=12,
        contact_frame=15,
        active_window_frames=(13, 18),
        damage=6.4,
        stamina_cost=5.5,
        effective_range_in=44.0,
        min_range_in=14.0,
        target_height="head",
        target_height_in=(50.0, 74.0),
        forward_displacement_in=2.8,
        max_facing_angle_deg=55.0,
        hitbox_radius_in=8.0,
        hit_reaction="head_heavy",
        reaction_dir=-1.0,
        block_reaction="guard_heavy",
        miss_reaction="whiff_heavy",
        sfx_event="punch_3",
        hit_stop_frames=4,
        camera_shake_in=1.35,
        cancel_window_u=0.76,
        heavy=True,
        hand_fist=(1.0, 1.0),
        whiff_extra_frames=6,
        phases=(
            _kf_guard(0.00, "smooth"),
            # Max anticipation (u=0.25, frame 8): clear weight load right, coil pelvis -18° & chest -30°, right fist cocks outside shoulder with elbow lifting!
            StrikeKeyframe(
                u=0.25, ease="ease_out",
                com_dx=2.2, com_dy=-1.4, com_dz=-2.0,
                pelvis_yaw=-18.0, chest_yaw=-30.0, torso_lean=1.0, torso_roll=5.5, head_pitch=3.5,
                rear_pivot=0.0, lead_step_y=0.0,
                sh_protract_l=1.0, sh_protract_r=-2.0,
                hand_l=(-1.0, 7.6, -1.8), hand_r=(10.5, 4.2, -1.5),
                pole_l=(-0.48, -0.14, -0.86), pole_r=(0.88, -0.30, -0.36),
            ),
            # Mid-execution (u=0.37): explosive hip whip (+16°), elbow rides up to horizontal plane, fist sweeps wide circular arc!
            StrikeKeyframe(
                u=0.37, ease="smooth",
                com_dx=-0.4, com_dy=1.2, com_dz=-1.3,
                pelvis_yaw=16.0, chest_yaw=4.0, torso_lean=4.5, torso_roll=-1.5, head_pitch=4.5,
                rear_pivot=0.68, lead_step_y=0.0,
                sh_protract_l=-0.6, sh_protract_r=1.0,
                hand_l=(-0.6, 5.8, -1.6), hand_r=(12.0, 15.5, 0.5),
                arc_r=(6.5, 0.5, 0.5),
                aim_r=0.48,
                pole_l=(-0.46, -0.12, -0.88), pole_r=(0.94, 0.22, 0.14),
            ),
            # Contact (u=0.469, frame 15): unmistakable curved hook silhouette (~95 deg elbow) driving cleanly across jaw with head clear!
            StrikeKeyframe(
                u=0.469, ease="snap",
                com_dx=-1.6, com_dy=2.6, com_dz=-0.9,
                pelvis_yaw=28.0, chest_yaw=40.0, torso_lean=7.0, torso_roll=-5.0, head_pitch=5.0,
                rear_pivot=1.0, lead_step_y=0.0,
                sh_protract_l=-2.0, sh_protract_r=2.6,
                hand_l=(-0.4, 5.2, -1.8), hand_r=(-2.2, 20.5, 1.0),
                arc_r=(2.2, -0.5, 0.5),
                aim_r=1.0,
                pole_l=(-0.44, -0.12, -0.89), pole_r=(0.92, 0.36, 0.12),
            ),
            # Follow-through (u=0.625, frame 20): fist carries across centerline cleanly (NO arm-through-chest!), elbow relaxes gently
            StrikeKeyframe(
                u=0.625, ease="ease_out",
                com_dx=-1.8, com_dy=2.4, com_dz=-0.7,
                pelvis_yaw=30.0, chest_yaw=46.0, torso_lean=7.5, torso_roll=-5.5, head_pitch=4.0,
                rear_pivot=0.95, lead_step_y=0.0,
                sh_protract_l=-2.2, sh_protract_r=2.0,
                hand_l=(-0.8, 5.8, -2.4), hand_r=(-6.0, 17.0, -0.8),
                arc_r=(-2.2, -1.5, -0.5),
                aim_r=0.42,
                pole_l=(-0.46, -0.12, -0.88), pole_r=(0.76, 0.38, -0.52),
            ),
            # Recovery (u=0.84): hips & chest unwind smoothly back to guard
            StrikeKeyframe(
                u=0.84, ease="recoil",
                com_dx=-0.4, com_dy=0.7, com_dz=-0.2,
                pelvis_yaw=7.0, chest_yaw=10.0, torso_lean=2.0, torso_roll=-1.2, head_pitch=1.2,
                rear_pivot=0.25, lead_step_y=0.0,
                sh_protract_l=-0.4, sh_protract_r=0.4,
                hand_l=(-1.2, 7.6, -1.9), hand_r=(1.2, 7.6, -2.5),
                aim_r=0.05,
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),

    # 4. WRESTLING FOREARM SMASH (Standard: 7 ant / 7 exec / 5 follow / 11 rec = 30 frames = 0.500s)
    "forearm_smash": StrikeDef(
        move_id="forearm_smash",
        display_name="Wrestling Forearm Smash",
        category="wrestling_strike",
        classification="standard",
        limb="R_hand",
        starting_stance="orthodox",
        anticipation_frames=7,
        execution_frames=7,
        followthrough_frames=5,
        recovery_frames=11,
        contact_frame=14,
        active_window_frames=(12, 17),
        damage=6.2,
        stamina_cost=5.0,
        effective_range_in=44.5,
        min_range_in=14.0,
        target_height="head",
        target_height_in=(48.0, 72.0),
        forward_displacement_in=3.5,
        max_facing_angle_deg=55.0,
        hitbox_radius_in=8.5,
        hit_reaction="head_heavy",
        reaction_dir=-1.0,
        block_reaction="guard_heavy",
        miss_reaction="whiff_heavy",
        sfx_event="punch_3",
        hit_stop_frames=4,
        camera_shake_in=1.40,
        cancel_window_u=0.75,
        heavy=True,
        hand_fist=(1.0, 1.0),
        whiff_extra_frames=6,
        phases=(
            _kf_guard(0.00, "smooth"),
            # Anticipation (u=0.233, frame 7): compact elbow-chamber coil — knees sink, right forearm tucks low-outside at 90 deg!
            StrikeKeyframe(
                u=0.233, ease="ease_out",
                com_dx=1.8, com_dy=-1.6, com_dz=-2.4,
                pelvis_yaw=-16.0, chest_yaw=-28.0, torso_lean=4.0, torso_roll=5.0, head_pitch=3.5,
                rear_pivot=0.0, lead_step_y=0.9, lead_step_z=0.7,
                sh_protract_l=1.0, sh_protract_r=-2.2,
                hand_l=(-2.0, 8.8, -2.0), hand_r=(7.6, 2.4, -6.6),
                pole_l=(-0.54, -0.10, -0.83), pole_r=(0.74, -0.44, -0.50),
            ),
            # Execution drive (u=0.37): lead boot plants forward, ELBOW leads forward-up carrying the tucked meaty forearm!
            StrikeKeyframe(
                u=0.37, ease="smooth",
                com_dx=-0.4, com_dy=1.8, com_dz=-1.1,
                pelvis_yaw=16.0, chest_yaw=8.0, torso_lean=7.5, torso_roll=-2.0, head_pitch=3.5,
                rear_pivot=0.62, lead_step_y=2.5, lead_step_z=0.15,
                sh_protract_l=-0.6, sh_protract_r=1.8,
                hand_l=(-2.4, 6.2, -2.6), hand_r=(2.2, 11.8, -0.4),
                arc_r=(1.2, 0.5, -0.2),
                aim_r=0.36,
                pole_l=(-0.50, -0.15, -0.85), pole_r=(0.56, 0.80, -0.20),
            ),
            # Contact (u=0.467, frame 14): distinct elbow-leading forearm smash! Fist tucks across chest while elbow/forearm spear forward!
            StrikeKeyframe(
                u=0.467, ease="snap",
                com_dx=-1.5, com_dy=3.6, com_dz=-0.5,
                pelvis_yaw=26.0, chest_yaw=40.0, torso_lean=10.5, torso_roll=-6.0, head_pitch=3.5,
                rear_pivot=1.0, lead_step_y=2.8, lead_step_z=0.0,
                sh_protract_l=-2.0, sh_protract_r=3.2,
                hand_l=(-2.8, 5.0, -3.0), hand_r=(-5.8, 13.4, 2.2),
                arc_r=(-2.2, -2.0, 0.8),
                aim_r=0.48,
                pole_l=(-0.48, -0.16, -0.86), pole_r=(0.38, 0.90, 0.22),
            ),
            # Follow-through (u=0.633, frame 19): dramatic follow-through across left shoulder, strong wrestling silhouette!
            StrikeKeyframe(
                u=0.633, ease="ease_out",
                com_dx=-1.6, com_dy=2.8, com_dz=-0.5,
                pelvis_yaw=28.0, chest_yaw=46.0, torso_lean=7.5, torso_roll=-5.0, head_pitch=2.5,
                rear_pivot=0.92, lead_step_y=2.3, lead_step_z=0.0,
                sh_protract_l=-2.2, sh_protract_r=2.2,
                hand_l=(-2.8, 5.6, -3.4), hand_r=(-7.2, 15.2, 2.8),
                arc_r=(-3.5, -2.5, 1.4),
                aim_r=0.32,
                pole_l=(-0.48, -0.14, -0.86), pole_r=(0.68, 0.58, -0.44),
            ),
            # Recovery (u=0.84): deliberate reset back into fighting base
            StrikeKeyframe(
                u=0.84, ease="recoil",
                com_dx=-0.4, com_dy=0.9, com_dz=-0.2,
                pelvis_yaw=7.0, chest_yaw=10.0, torso_lean=2.0, torso_roll=-1.2, head_pitch=1.0,
                rear_pivot=0.22, lead_step_y=0.8, lead_step_z=0.35,
                sh_protract_l=-0.4, sh_protract_r=0.5,
                hand_l=(-1.6, 7.6, -2.2), hand_r=(0.8, 7.2, -2.6),
                aim_r=0.0,
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),

    # 5. LOW KICK (Quick: 6 ant / 7 exec / 4 follow / 10 rec = 27 frames = 0.450s)
    "low_kick": StrikeDef(
        move_id="low_kick",
        display_name="Low Kick",
        category="kick",
        classification="quick",
        limb="R_foot",
        starting_stance="orthodox",
        anticipation_frames=6,
        execution_frames=7,
        followthrough_frames=4,
        recovery_frames=10,
        contact_frame=13,
        active_window_frames=(11, 15),
        damage=4.4,
        stamina_cost=3.8,
        effective_range_in=46.0,
        min_range_in=15.0,
        target_height="low",
        target_height_in=(10.0, 32.0),
        forward_displacement_in=2.2,
        max_facing_angle_deg=55.0,
        hitbox_radius_in=8.0,
        hit_reaction="low_buck",
        reaction_dir=-1.0,
        block_reaction="guard_light",
        miss_reaction="whiff_light",
        sfx_event="kick",
        hit_stop_frames=3,
        camera_shake_in=0.75,
        cancel_window_u=0.74,
        heavy=False,
        hand_fist=(1.0, 1.0),
        kick_leg="R",
        support_leg="L",
        whiff_extra_frames=5,
        phases=(
            _kf_guard(0.00, "smooth"),
            # Anticipation (u=0.222, frame 6): shift weight over planted left foot, pivot left foot +10 deg outward (CCW), lift right knee forward
            StrikeKeyframe(
                u=0.222, ease="ease_out",
                com_dx=-3.8, com_dy=0.6, com_dz=-0.2,
                pelvis_yaw=4.0, chest_yaw=0.0, torso_lean=1.0, torso_roll=-4.5, head_pitch=4.0,
                support_pivot=8.0,
                hand_l=(-1.5, 7.6, -1.6), hand_r=(4.2, 5.4, -4.6),
                pole_l=(-0.48, -0.10, -0.87), pole_r=(0.64, -0.15, -0.75),
                kick_active=0.85,
                kick_ank=(0.10, 0.24, -0.60),
                kick_pole=(0.06, 0.94, 0.34),
                kick_toe=(0.02, 0.82, -0.57),
            ),
            # Mid-execution (u=0.37): knee drives straight forward toward lead thigh, tall support leg
            StrikeKeyframe(
                u=0.37, ease="smooth",
                com_dx=-4.0, com_dy=1.8, com_dz=0.3,
                pelvis_yaw=12.0, chest_yaw=6.0, torso_lean=-2.0, torso_roll=-6.5, head_pitch=4.0,
                support_pivot=12.0,
                hand_l=(-1.8, 7.0, -1.4), hand_r=(6.4, 2.4, -8.0),
                pole_l=(-0.45, -0.10, -0.89), pole_r=(0.70, -0.22, -0.68),
                kick_active=1.0,
                kick_ank=(0.08, 0.62, -0.46),
                kick_arc=(0.8, -0.3, 0.2),
                kick_aim=0.52,
                kick_pole=(-0.04, 0.92, 0.38),
                kick_toe=(-0.04, 0.88, -0.46),
            ),
            # Contact (u=0.481, frame 13): crisp straight-forward low shin/boot kick into lead thigh
            StrikeKeyframe(
                u=0.481, ease="snap",
                com_dx=-4.2, com_dy=2.4, com_dz=0.5,
                pelvis_yaw=16.0, chest_yaw=8.0, torso_lean=-3.5, torso_roll=-7.5, head_pitch=4.0,
                support_pivot=14.0,
                hand_l=(-1.6, 6.8, -1.4), hand_r=(7.2, 0.8, -9.2),
                pole_l=(-0.45, -0.10, -0.89), pole_r=(0.72, -0.24, -0.65),
                kick_active=1.0,
                kick_ank=(0.04, 0.84, -0.38),
                kick_arc=(0.0, 0.0, 0.0),
                kick_aim=1.0,
                kick_pole=(-0.08, 0.90, 0.42),
                kick_toe=(-0.06, 0.88, -0.46),
            ),
            # Follow-through (u=0.630, frame 17): controlled forward retraction, immediate re-chamber prep
            StrikeKeyframe(
                u=0.630, ease="ease_out",
                com_dx=-3.6, com_dy=1.6, com_dz=0.2,
                pelvis_yaw=10.0, chest_yaw=5.0, torso_lean=-2.0, torso_roll=-5.5, head_pitch=3.0,
                support_pivot=10.0,
                hand_l=(-1.6, 7.2, -1.6), hand_r=(6.0, 1.8, -7.8),
                pole_l=(-0.48, -0.10, -0.87), pole_r=(0.68, -0.20, -0.70),
                kick_active=1.0,
                kick_ank=(0.06, 0.54, -0.56),
                kick_arc=(0.2, -0.6, -0.2),
                kick_aim=0.35,
                kick_pole=(-0.04, 0.92, 0.36),
                kick_toe=(-0.04, 0.84, -0.54),
            ),
            # Recovery / Retraction (u=0.82): knee re-chambers smoothly, support foot unwinds, right boot lowers to mat
            StrikeKeyframe(
                u=0.82, ease="recoil",
                com_dx=-1.4, com_dy=0.5, com_dz=0.0,
                pelvis_yaw=4.0, chest_yaw=2.0, torso_lean=0.0, torso_roll=-2.0, head_pitch=1.5,
                support_pivot=4.0,
                hand_l=(-1.4, 7.8, -1.8), hand_r=(3.2, 5.2, -4.6),
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
                kick_active=0.40,
                kick_ank=(0.12, 0.12, -0.78),
                kick_aim=0.0,
                kick_pole=(0.04, 0.92, 0.36),
                kick_toe=(0.02, 0.86, -0.50),
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),

    # 6. FRONT KICK TO MIDSECTION (Standard: 9 ant / 8 exec / 5 follow / 14 rec = 36 frames = 0.600s)
    "front_kick": StrikeDef(
        move_id="front_kick",
        display_name="Front Kick",
        category="kick",
        classification="standard",
        limb="R_foot",
        starting_stance="orthodox",
        anticipation_frames=9,
        execution_frames=8,
        followthrough_frames=5,
        recovery_frames=14,
        contact_frame=17,
        active_window_frames=(15, 20),
        damage=6.0,
        stamina_cost=5.5,
        effective_range_in=48.0,
        min_range_in=15.0,
        target_height="midsection",
        target_height_in=(32.0, 56.0),
        forward_displacement_in=2.2,
        max_facing_angle_deg=48.0,
        hitbox_radius_in=8.0,
        hit_reaction="body_fold",
        reaction_dir=0.0,
        block_reaction="guard_heavy",
        miss_reaction="whiff_heavy",
        sfx_event="kick",
        hit_stop_frames=4,
        camera_shake_in=1.25,
        cancel_window_u=0.78,
        heavy=True,
        hand_fist=(1.0, 1.0),
        kick_leg="R",
        support_leg="L",
        whiff_extra_frames=6,
        phases=(
            _kf_guard(0.00, "smooth"),
            # Max anticipation / High Knee Chamber (u=0.25, frame 9): COM shifts over tall planted left foot,
            # left foot pivots slightly outward (+6 deg CCW), right knee chambers cleanly forward!
            StrikeKeyframe(
                u=0.25, ease="ease_out",
                com_dx=-4.0, com_dy=-0.2, com_dz=0.2,
                pelvis_yaw=4.0, chest_yaw=2.0, torso_lean=-3.0, torso_roll=-2.5, head_pitch=3.5,
                support_pivot=4.0,
                hand_l=(-1.8, 7.4, -1.6), hand_r=(4.0, 5.0, -4.4),
                pole_l=(-0.50, -0.10, -0.86), pole_r=(0.58, -0.15, -0.80),
                kick_active=1.0,
                kick_ank=(0.06, 0.30, -0.40),
                kick_pole=(0.04, 0.94, 0.34),
                kick_toe=(0.0, 0.85, -0.52),
            ),
            # Mid-execution (u=0.37): hips drive forward over tall support leg, foot snaps straight out of chamber
            StrikeKeyframe(
                u=0.37, ease="smooth",
                com_dx=-4.2, com_dy=1.2, com_dz=0.8,
                pelvis_yaw=10.0, chest_yaw=5.0, torso_lean=-7.5, torso_roll=-3.5, head_pitch=6.5,
                support_pivot=8.0,
                hand_l=(-2.2, 7.0, -1.4), hand_r=(6.8, 1.8, -8.4),
                pole_l=(-0.50, -0.10, -0.86), pole_r=(0.68, -0.22, -0.70),
                kick_active=1.0,
                kick_ank=(0.04, 0.66, -0.06),
                kick_aim=0.52,
                kick_pole=(0.02, 0.72, 0.69),
                kick_toe=(0.0, 0.62, 0.78),
            ),
            # Contact / Maximum Extension (u=0.472, frame 17): sole drives squarely into midsection, tall athletic support leg!
            StrikeKeyframe(
                u=0.472, ease="snap",
                com_dx=-4.4, com_dy=2.2, com_dz=1.2,
                pelvis_yaw=12.0, chest_yaw=6.0, torso_lean=-10.5, torso_roll=-4.5, head_pitch=8.5,
                support_pivot=10.0,
                hand_l=(-2.4, 6.8, -1.4), hand_r=(7.6, 0.6, -9.8),
                pole_l=(-0.52, -0.10, -0.85), pole_r=(0.72, -0.22, -0.66),
                kick_active=1.0,
                kick_ank=(0.02, 0.92, 0.14),
                kick_aim=1.0,
                kick_pole=(0.0, 0.46, 0.89),
                kick_toe=(0.0, 0.34, 0.94),
            ),
            # Follow-through / Brief Thrust Hold (u=0.611, frame 22): readable silhouette then clean re-chamber
            StrikeKeyframe(
                u=0.611, ease="ease_out",
                com_dx=-4.0, com_dy=1.6, com_dz=0.8,
                pelvis_yaw=9.0, chest_yaw=4.5, torso_lean=-8.0, torso_roll=-3.5, head_pitch=6.5,
                support_pivot=8.0,
                hand_l=(-2.2, 7.2, -1.6), hand_r=(6.4, 1.8, -8.6),
                pole_l=(-0.50, -0.10, -0.86), pole_r=(0.66, -0.18, -0.72),
                kick_active=1.0,
                kick_ank=(0.04, 0.72, 0.00),
                kick_aim=0.62,
                kick_pole=(0.02, 0.68, 0.73),
                kick_toe=(0.0, 0.50, 0.86),
            ),
            # Controlled Re-Chamber (u=0.77): shin folds cleanly back under knee BEFORE planting foot!
            StrikeKeyframe(
                u=0.77, ease="smooth",
                com_dx=-2.6, com_dy=0.5, com_dz=0.2,
                pelvis_yaw=4.0, chest_yaw=2.0, torso_lean=-2.5, torso_roll=-1.5, head_pitch=2.5,
                support_pivot=4.0,
                hand_l=(-1.6, 7.8, -1.8), hand_r=(3.4, 5.0, -5.2),
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
                kick_active=0.82,
                kick_ank=(0.08, 0.24, -0.56),
                kick_aim=0.0,
                kick_pole=(0.06, 0.92, 0.38),
                kick_toe=(0.0, 0.82, -0.57),
            ),
            # Controlled Plant & Weight Restoration (u=0.90)
            StrikeKeyframe(
                u=0.90, ease="recoil",
                com_dx=-0.8, com_dy=0.2, com_dz=0.0,
                pelvis_yaw=1.5, chest_yaw=0.5, torso_lean=0.0, torso_roll=-0.5, head_pitch=1.0,
                support_pivot=1.5,
                hand_l=(-1.4, 8.0, -1.8), hand_r=(2.0, 5.6, -3.2),
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
                kick_active=0.25,
                kick_ank=(0.08, 0.04, -0.88),
                kick_aim=0.0,
                kick_pole=(0.08, 0.92, 0.36),
                kick_toe=(0.0, 0.90, -0.44),
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),
}

# ---------------------------------------------------------------------------
# EXPANDED PRO-WRESTLING STRIKE LIBRARY (12 additional moves -> 18 total!)
# Added only after all 6 foundational strikes passed visual & biomechanical QA.
# ---------------------------------------------------------------------------

EXPANDED_STRIKES: Dict[str, StrikeDef] = {
    # 7. LEFT HOOK (Standard: 8/7/5/12 = 32 frames = 0.533s)
    "left_hook": StrikeDef(
        move_id="left_hook",
        display_name="Left Hook",
        category="punch",
        classification="standard",
        limb="L_hand",
        starting_stance="orthodox",
        anticipation_frames=8,
        execution_frames=7,
        followthrough_frames=5,
        recovery_frames=12,
        contact_frame=15,
        active_window_frames=(13, 18),
        damage=5.8,
        stamina_cost=4.8,
        effective_range_in=43.0,
        min_range_in=14.0,
        target_height="head",
        target_height_in=(50.0, 74.0),
        forward_displacement_in=2.4,
        max_facing_angle_deg=54.0,
        hitbox_radius_in=7.5,
        hit_reaction="head_heavy",
        reaction_dir=1.0,
        block_reaction="guard_heavy",
        miss_reaction="whiff_heavy",
        sfx_event="punch_2",
        hit_stop_frames=4,
        camera_shake_in=1.20,
        cancel_window_u=0.75,
        heavy=True,
        hand_fist=(1.0, 1.0),
        whiff_extra_frames=6,
        phases=(
            _kf_guard(0.00, "smooth"),
            StrikeKeyframe(
                u=0.25, ease="ease_out",
                com_dx=-2.0, com_dy=-0.8, com_dz=-1.8,
                pelvis_yaw=16.0, chest_yaw=26.0, torso_lean=2.0, torso_roll=-5.0, head_pitch=3.5,
                support_pivot=0.0, lead_step_y=0.4,
                sh_protract_l=-2.0, sh_protract_r=1.0,
                hand_l=(-10.2, 4.8, -1.6), hand_r=(1.2, 5.4, -2.2),
                pole_l=(-0.86, -0.30, -0.40), pole_r=(0.48, -0.14, -0.86),
            ),
            StrikeKeyframe(
                u=0.37, ease="smooth",
                com_dx=0.6, com_dy=1.2, com_dz=-1.1,
                pelvis_yaw=-14.0, chest_yaw=-4.0, torso_lean=4.5, torso_roll=2.0, head_pitch=4.5,
                support_pivot=20.0, lead_step_y=0.6,
                sh_protract_l=1.2, sh_protract_r=-0.6,
                hand_l=(-11.5, 15.8, 0.4), hand_r=(0.6, 5.2, -1.8),
                arc_l=(-6.0, 0.5, 0.5),
                aim_l=0.48,
                pole_l=(-0.94, 0.22, 0.14), pole_r=(0.46, -0.12, -0.88),
            ),
            StrikeKeyframe(
                u=0.469, ease="snap",
                com_dx=1.8, com_dy=2.4, com_dz=-0.8,
                pelvis_yaw=-26.0, chest_yaw=-38.0, torso_lean=6.5, torso_roll=5.0, head_pitch=5.0,
                support_pivot=28.0, lead_step_y=0.8,
                sh_protract_l=2.6, sh_protract_r=-1.8,
                hand_l=(2.2, 20.5, 1.0), hand_r=(0.4, 5.0, -1.8),
                arc_l=(-2.0, -0.5, 0.5),
                aim_l=1.0,
                pole_l=(-0.92, 0.36, 0.12), pole_r=(0.44, -0.12, -0.89),
            ),
            StrikeKeyframe(
                u=0.625, ease="ease_out",
                com_dx=1.8, com_dy=2.0, com_dz=-0.6,
                pelvis_yaw=-28.0, chest_yaw=-42.0, torso_lean=6.5, torso_roll=5.0, head_pitch=4.0,
                support_pivot=24.0, lead_step_y=0.6,
                sh_protract_l=1.8, sh_protract_r=-1.8,
                hand_l=(5.8, 16.5, -0.8), hand_r=(0.8, 5.4, -2.2),
                arc_l=(2.0, -1.5, -0.5),
                aim_l=0.40,
                pole_l=(-0.76, 0.38, -0.52), pole_r=(0.46, -0.12, -0.88),
            ),
            StrikeKeyframe(
                u=0.84, ease="recoil",
                com_dx=0.4, com_dy=0.6, com_dz=-0.2,
                pelvis_yaw=-6.0, chest_yaw=-9.0, torso_lean=1.8, torso_roll=1.2, head_pitch=1.2,
                support_pivot=6.0, lead_step_y=0.2,
                sh_protract_l=0.4, sh_protract_r=-0.4,
                hand_l=(-1.0, 8.6, -1.8), hand_r=(1.6, 5.6, -2.6),
                aim_l=0.05,
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),

    # 8. UPPERCUT (Heavy: 10/7/6/14 = 37 frames = 0.617s)
    "uppercut": StrikeDef(
        move_id="uppercut",
        display_name="Uppercut",
        category="punch",
        classification="heavy",
        limb="R_hand",
        starting_stance="orthodox",
        anticipation_frames=10,
        execution_frames=7,
        followthrough_frames=6,
        recovery_frames=14,
        contact_frame=17,
        active_window_frames=(15, 21),
        damage=7.2,
        stamina_cost=6.2,
        effective_range_in=41.0,
        min_range_in=13.0,
        target_height="head",
        target_height_in=(44.0, 74.0),
        forward_displacement_in=2.6,
        max_facing_angle_deg=50.0,
        hitbox_radius_in=7.5,
        hit_reaction="head_snap_up",
        reaction_dir=-0.35,
        block_reaction="guard_heavy",
        miss_reaction="whiff_heavy",
        sfx_event="punch_3",
        hit_stop_frames=5,
        camera_shake_in=1.55,
        cancel_window_u=0.78,
        heavy=True,
        knockdown_on_counter=True,
        hand_fist=(1.0, 1.0),
        whiff_extra_frames=7,
        phases=(
            _kf_guard(0.00, "smooth"),
            # Deep level-change coil: knees bend -3.8 in, right shoulder dips, fist drops compactly to rib/hip level
            StrikeKeyframe(
                u=0.27, ease="ease_out",
                com_dx=2.0, com_dy=-0.8, com_dz=-3.8,
                pelvis_yaw=-14.0, chest_yaw=-24.0, torso_lean=7.0, torso_roll=8.0, head_pitch=4.0,
                rear_pivot=0.0,
                sh_protract_l=0.8, sh_protract_r=-1.6,
                hand_l=(-1.0, 7.6, -2.0), hand_r=(4.2, 6.2, -15.5),
                pole_l=(-0.48, -0.14, -0.86), pole_r=(0.55, -0.32, -0.77),
            ),
            # Explosive leg extension + vertical drive upward
            StrikeKeyframe(
                u=0.38, ease="smooth",
                com_dx=0.0, com_dy=1.4, com_dz=-1.2,
                pelvis_yaw=14.0, chest_yaw=4.0, torso_lean=1.0, torso_roll=0.0, head_pitch=0.0,
                rear_pivot=0.65,
                sh_protract_l=-0.6, sh_protract_r=1.0,
                hand_l=(-0.8, 6.0, -1.8), hand_r=(2.2, 13.5, -6.5),
                arc_r=(0.5, -1.0, -4.0),
                aim_r=0.52,
                pole_l=(-0.46, -0.12, -0.88), pole_r=(0.35, 0.15, -0.92),
            ),
            # Contact: legs fully driven upward (+0.8 in), fist drives vertically under opponent's chin!
            StrikeKeyframe(
                u=0.459, ease="snap",
                com_dx=-1.2, com_dy=2.4, com_dz=0.6,
                pelvis_yaw=24.0, chest_yaw=34.0, torso_lean=-4.5, torso_roll=-6.0, head_pitch=-3.0,
                rear_pivot=1.0,
                sh_protract_l=-1.8, sh_protract_r=2.4,
                hand_l=(-0.6, 5.4, -2.0), hand_r=(-0.8, 17.5, 4.5),
                arc_r=(0.0, -1.0, 1.5),
                aim_r=1.0,
                pole_l=(-0.44, -0.12, -0.89), pole_r=(0.28, 0.32, -0.90),
            ),
            # Follow-through high past brow level
            StrikeKeyframe(
                u=0.622, ease="ease_out",
                com_dx=-1.2, com_dy=2.0, com_dz=0.3,
                pelvis_yaw=22.0, chest_yaw=32.0, torso_lean=-3.0, torso_roll=-4.5, head_pitch=-1.5,
                rear_pivot=0.85,
                sh_protract_l=-1.4, sh_protract_r=1.8,
                hand_l=(-0.8, 5.8, -2.2), hand_r=(-1.2, 15.5, 6.2),
                arc_r=(-0.5, -1.5, 3.2),
                aim_r=0.45,
                pole_l=(-0.46, -0.12, -0.88), pole_r=(0.32, 0.35, -0.88),
            ),
            StrikeKeyframe(
                u=0.84, ease="recoil",
                com_dx=-0.3, com_dy=0.5, com_dz=-0.1,
                pelvis_yaw=5.0, chest_yaw=8.0, torso_lean=0.0, torso_roll=-1.0, head_pitch=0.0,
                rear_pivot=0.22,
                hand_l=(-1.2, 7.6, -1.9), hand_r=(1.4, 7.2, -1.6),
                aim_r=0.05,
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),

    # 9. BACKHAND CHOP (Standard: 8/6/5/11 = 30 frames = 0.500s, open right hand!)
    "backhand_chop": StrikeDef(
        move_id="backhand_chop",
        display_name="Backhand Chop",
        category="wrestling_strike",
        classification="standard",
        limb="R_hand",
        starting_stance="orthodox",
        anticipation_frames=8,
        execution_frames=6,
        followthrough_frames=5,
        recovery_frames=11,
        contact_frame=14,
        active_window_frames=(12, 17),
        damage=5.4,
        stamina_cost=4.5,
        effective_range_in=45.0,
        min_range_in=14.0,
        target_height="chest",
        target_height_in=(42.0, 62.0),
        forward_displacement_in=3.0,
        max_facing_angle_deg=58.0,
        hitbox_radius_in=8.5,
        hit_reaction="chest_chop",
        reaction_dir=-1.0,
        block_reaction="guard_light",
        miss_reaction="whiff_light",
        sfx_event="chop",
        hit_stop_frames=4,
        camera_shake_in=1.15,
        cancel_window_u=0.74,
        heavy=True,
        hand_fist=(1.0, 0.0),      # Open knife-edge right hand!
        whiff_extra_frames=5,
        phases=(
            _kf_guard(0.00, "smooth"),
            # Theatrical Ric Flair / Gunther wind-up: right hand opens wide & high back, chest coiled -34°!
            StrikeKeyframe(
                u=0.267, ease="ease_out",
                com_dx=2.2, com_dy=-1.4, com_dz=-1.6,
                pelvis_yaw=-18.0, chest_yaw=-34.0, torso_lean=-2.0, torso_roll=6.0, head_pitch=2.0,
                rear_pivot=0.0, lead_step_y=0.6,
                sh_protract_l=1.2, sh_protract_r=-2.2,
                hand_l=(-1.6, 8.5, -2.0), hand_r=(14.5, 2.0, 2.5),
                pole_l=(-0.50, -0.12, -0.86), pole_r=(0.88, -0.32, -0.35),
            ),
            # Whipping horizontal sweep across chest height
            StrikeKeyframe(
                u=0.38, ease="smooth",
                com_dx=-0.4, com_dy=1.4, com_dz=-1.0,
                pelvis_yaw=16.0, chest_yaw=4.0, torso_lean=4.5, torso_roll=-2.0, head_pitch=3.5,
                rear_pivot=0.68, lead_step_y=1.4,
                sh_protract_l=-0.6, sh_protract_r=1.2,
                hand_l=(-2.0, 6.4, -2.6), hand_r=(12.5, 16.0, -2.0),
                arc_r=(7.5, 0.5, -0.5),
                aim_r=0.50,
                pole_l=(-0.48, -0.14, -0.86), pole_r=(0.94, 0.20, -0.25),
            ),
            # Contact: flat knife-edge slap across opponent's pecs!
            StrikeKeyframe(
                u=0.467, ease="snap",
                com_dx=-1.5, com_dy=2.8, com_dz=-0.7,
                pelvis_yaw=28.0, chest_yaw=42.0, torso_lean=7.5, torso_roll=-5.0, head_pitch=4.0,
                rear_pivot=1.0, lead_step_y=1.8,
                sh_protract_l=-2.0, sh_protract_r=2.8,
                hand_l=(-2.4, 5.4, -3.2), hand_r=(-3.0, 21.0, -3.5),
                arc_r=(1.2, 0.0, -0.5),
                aim_r=1.0,
                pole_l=(-0.46, -0.14, -0.88), pole_r=(0.90, 0.34, -0.26),
            ),
            # Dramatic sweeping follow-through across left side
            StrikeKeyframe(
                u=0.633, ease="ease_out",
                com_dx=-1.8, com_dy=2.5, com_dz=-0.6,
                pelvis_yaw=32.0, chest_yaw=50.0, torso_lean=8.0, torso_roll=-5.5, head_pitch=3.0,
                rear_pivot=0.95, lead_step_y=1.6,
                sh_protract_l=-2.2, sh_protract_r=2.0,
                hand_l=(-2.8, 5.8, -3.8), hand_r=(-9.5, 15.5, -4.5),
                arc_r=(-5.5, -2.0, -1.0),
                aim_r=0.35,
                pole_l=(-0.48, -0.14, -0.86), pole_r=(0.72, 0.42, -0.55),
            ),
            StrikeKeyframe(
                u=0.84, ease="recoil",
                com_dx=-0.4, com_dy=0.7, com_dz=-0.2,
                pelvis_yaw=8.0, chest_yaw=11.0, torso_lean=2.0, torso_roll=-1.2, head_pitch=1.0,
                rear_pivot=0.25, lead_step_y=0.5,
                hand_l=(-1.4, 7.6, -2.0), hand_r=(1.0, 7.2, -3.0),
                aim_r=0.0,
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),

    # 10. OPEN-HAND SLAP (Quick: 5/5/4/9 = 23 frames = 0.383s, open right hand!)
    "open_hand_slap": StrikeDef(
        move_id="open_hand_slap",
        display_name="Open-Hand Slap",
        category="wrestling_strike",
        classification="quick",
        limb="R_hand",
        starting_stance="orthodox",
        anticipation_frames=5,
        execution_frames=5,
        followthrough_frames=4,
        recovery_frames=9,
        contact_frame=10,
        active_window_frames=(9, 13),
        damage=3.6,
        stamina_cost=2.8,
        effective_range_in=43.5,
        min_range_in=14.0,
        target_height="head",
        target_height_in=(50.0, 74.0),
        forward_displacement_in=2.2,
        max_facing_angle_deg=52.0,
        hitbox_radius_in=7.5,
        hit_reaction="head_light",
        reaction_dir=-1.0,
        block_reaction="guard_light",
        miss_reaction="whiff_light",
        sfx_event="chop",
        hit_stop_frames=3,
        camera_shake_in=0.65,
        cancel_window_u=0.70,
        heavy=False,
        hand_fist=(1.0, 0.0),      # Open palm slap!
        whiff_extra_frames=4,
        phases=(
            _kf_guard(0.00, "smooth"),
            StrikeKeyframe(
                u=0.217, ease="ease_out",
                com_dx=1.4, com_dy=-0.9, com_dz=-1.0,
                pelvis_yaw=-10.0, chest_yaw=-20.0, torso_lean=0.5, torso_roll=3.5, head_pitch=2.0,
                sh_protract_l=0.6, sh_protract_r=-1.6,
                hand_l=(-1.2, 8.0, -1.8), hand_r=(11.5, 4.8, 0.8),
                pole_l=(-0.50, -0.12, -0.86), pole_r=(0.86, -0.25, -0.44),
            ),
            StrikeKeyframe(
                u=0.34, ease="smooth",
                com_dx=-0.3, com_dy=1.0, com_dz=-0.7,
                pelvis_yaw=12.0, chest_yaw=4.0, torso_lean=3.5, torso_roll=-1.5, head_pitch=3.5,
                rear_pivot=0.50,
                sh_protract_l=-0.5, sh_protract_r=1.0,
                hand_l=(-0.8, 6.2, -1.8), hand_r=(8.5, 16.5, 1.0),
                arc_r=(4.5, 0.2, 0.4),
                aim_r=0.52,
                pole_l=(-0.48, -0.12, -0.87), pole_r=(0.90, 0.20, -0.38),
            ),
            StrikeKeyframe(
                u=0.435, ease="snap",
                com_dx=-1.0, com_dy=2.2, com_dz=-0.5,
                pelvis_yaw=22.0, chest_yaw=32.0, torso_lean=6.0, torso_roll=-3.5, head_pitch=4.0,
                rear_pivot=0.80,
                sh_protract_l=-1.4, sh_protract_r=2.2,
                hand_l=(-0.6, 5.6, -2.0), hand_r=(-2.5, 21.0, 1.2),
                arc_r=(0.5, 0.0, 0.2),
                aim_r=1.0,
                pole_l=(-0.46, -0.12, -0.88), pole_r=(0.86, 0.32, -0.40),
            ),
            StrikeKeyframe(
                u=0.609, ease="ease_out",
                com_dx=-1.0, com_dy=1.8, com_dz=-0.4,
                pelvis_yaw=22.0, chest_yaw=34.0, torso_lean=5.5, torso_roll=-3.5, head_pitch=3.0,
                rear_pivot=0.70,
                hand_l=(-0.8, 6.0, -2.0), hand_r=(-6.5, 16.5, 0.0),
                arc_r=(-3.0, -1.0, -0.4),
                aim_r=0.35,
                pole_l=(-0.48, -0.12, -0.87), pole_r=(0.72, 0.35, -0.60),
            ),
            StrikeKeyframe(
                u=0.83, ease="recoil",
                com_dx=-0.2, com_dy=0.5, com_dz=-0.1,
                pelvis_yaw=5.0, chest_yaw=7.0, torso_lean=1.5, torso_roll=-0.8, head_pitch=1.0,
                rear_pivot=0.18,
                hand_l=(-1.3, 7.8, -1.9), hand_r=(1.4, 6.8, -2.4),
                aim_r=0.0,
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),

    # 11. OVERHEAD CLUBBING STRIKE / DOUBLE AXE HANDLE (Heavy: 11/8/6/14 = 39 frames = 0.650s)
    "overhead_club": StrikeDef(
        move_id="overhead_club",
        display_name="Overhead Clubbing Strike",
        category="wrestling_strike",
        classification="heavy",
        limb="both_hands",
        starting_stance="orthodox",
        anticipation_frames=11,
        execution_frames=8,
        followthrough_frames=6,
        recovery_frames=14,
        contact_frame=19,
        active_window_frames=(17, 23),
        damage=7.6,
        stamina_cost=6.8,
        effective_range_in=43.0,
        min_range_in=14.0,
        target_height="head",
        target_height_in=(42.0, 76.0),
        forward_displacement_in=3.4,
        max_facing_angle_deg=52.0,
        hitbox_radius_in=9.0,
        hit_reaction="club_crunch",
        reaction_dir=0.0,
        block_reaction="guard_heavy",
        miss_reaction="whiff_heavy",
        sfx_event="punch_3",
        hit_stop_frames=5,
        camera_shake_in=1.65,
        cancel_window_u=0.78,
        heavy=True,
        knockdown_on_counter=True,
        hand_fist=(1.0, 1.0),
        whiff_extra_frames=7,
        phases=(
            _kf_guard(0.00, "smooth"),
            # High overhead anticipation: both fists clasped above head, spine extends back -9°, knees coil!
            StrikeKeyframe(
                u=0.282, ease="ease_out",
                com_dx=0.0, com_dy=-1.4, com_dz=-1.2,
                pelvis_yaw=0.0, chest_yaw=-4.0, torso_lean=-9.0, head_pitch=-8.0,
                lead_step_y=0.6, lead_step_z=0.5,
                hand_l=(5.5, 4.5, 16.5), hand_r=(-5.5, 4.5, 16.5),
                pole_l=(-0.62, 0.50, -0.60), pole_r=(0.62, 0.50, -0.60),
            ),
            # Downward trunk crunch & forward step
            StrikeKeyframe(
                u=0.40, ease="smooth",
                com_dx=0.0, com_dy=1.6, com_dz=-1.4,
                pelvis_yaw=2.0, chest_yaw=4.0, torso_lean=6.0, head_pitch=4.0,
                lead_step_y=2.2, lead_step_z=0.1,
                hand_l=(4.5, 14.5, 9.5), hand_r=(-4.5, 14.5, 9.5),
                arc_l=(1.0, 0.0, 4.5), arc_r=(-1.0, 0.0, 4.5),
                aim_l=0.50, aim_r=0.50,
                pole_l=(-0.55, 0.42, -0.72), pole_r=(0.55, 0.42, -0.72),
            ),
            # Contact: both fists smash straight down onto opponent's head/shoulders, torso crunches forward +14°!
            StrikeKeyframe(
                u=0.487, ease="snap",
                com_dx=0.0, com_dy=3.0, com_dz=-2.8,
                pelvis_yaw=4.0, chest_yaw=6.0, torso_lean=14.0, head_pitch=10.0,
                lead_step_y=2.6, lead_step_z=0.0,
                sh_protract_l=1.8, sh_protract_r=1.8,
                hand_l=(4.0, 19.0, -3.0), hand_r=(-4.0, 19.0, -3.0),
                arc_l=(1.2, 0.0, -2.0), arc_r=(-1.2, 0.0, -2.0),
                aim_l=0.95, aim_r=0.95,
                pole_l=(-0.56, 0.30, -0.77), pole_r=(0.56, 0.30, -0.77),
            ),
            # Heavy follow-through down to waist height
            StrikeKeyframe(
                u=0.641, ease="ease_out",
                com_dx=0.0, com_dy=2.8, com_dz=-3.0,
                pelvis_yaw=4.0, chest_yaw=6.0, torso_lean=15.0, head_pitch=10.0,
                lead_step_y=2.4, lead_step_z=0.0,
                hand_l=(3.5, 16.5, -9.5), hand_r=(-3.5, 16.5, -9.5),
                arc_l=(0.8, -1.0, -6.5), arc_r=(-0.8, -1.0, -6.5),
                aim_l=0.40, aim_r=0.40,
                pole_l=(-0.55, 0.20, -0.81), pole_r=(0.55, 0.20, -0.81),
            ),
            StrikeKeyframe(
                u=0.84, ease="recoil",
                com_dx=0.0, com_dy=0.8, com_dz=-0.8,
                pelvis_yaw=1.0, chest_yaw=1.5, torso_lean=4.0, head_pitch=3.0,
                lead_step_y=0.7, lead_step_z=0.3,
                hand_l=(-0.5, 9.0, -3.2), hand_r=(0.8, 7.2, -3.8),
                aim_l=0.0, aim_r=0.0,
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),

    # 12. BODY PUNCH (Standard: 6/6/5/10 = 27 frames = 0.450s, explicit level change!)
    "body_punch": StrikeDef(
        move_id="body_punch",
        display_name="Body Punch",
        category="punch",
        classification="standard",
        limb="R_hand",
        starting_stance="orthodox",
        anticipation_frames=6,
        execution_frames=6,
        followthrough_frames=5,
        recovery_frames=10,
        contact_frame=12,
        active_window_frames=(11, 15),
        damage=5.2,
        stamina_cost=4.2,
        effective_range_in=43.0,
        min_range_in=14.0,
        target_height="midsection",
        target_height_in=(30.0, 52.0),
        forward_displacement_in=3.0,
        max_facing_angle_deg=50.0,
        hitbox_radius_in=7.5,
        hit_reaction="body_fold",
        reaction_dir=-0.5,
        block_reaction="guard_light",
        miss_reaction="whiff_light",
        sfx_event="punch_2",
        hit_stop_frames=3,
        camera_shake_in=0.95,
        cancel_window_u=0.72,
        heavy=False,
        hand_fist=(1.0, 1.0),
        whiff_extra_frames=5,
        phases=(
            _kf_guard(0.00, "smooth"),
            # Explicit level change: knees flex -3.6 in, right hand chambers low at rib height
            StrikeKeyframe(
                u=0.222, ease="ease_out",
                com_dx=1.6, com_dy=-0.8, com_dz=-3.6,
                pelvis_yaw=-14.0, chest_yaw=-24.0, torso_lean=8.0, torso_roll=5.0, head_pitch=4.0,
                sh_protract_l=0.6, sh_protract_r=-1.6,
                hand_l=(-1.0, 7.6, -1.6), hand_r=(4.8, 4.8, -11.5),
                pole_l=(-0.48, -0.10, -0.87), pole_r=(0.68, -0.25, -0.69),
            ),
            StrikeKeyframe(
                u=0.34, ease="smooth",
                com_dx=-0.4, com_dy=1.4, com_dz=-4.0,
                pelvis_yaw=14.0, chest_yaw=4.0, torso_lean=12.0, torso_roll=-2.0, head_pitch=5.0,
                rear_pivot=0.60,
                sh_protract_l=-0.6, sh_protract_r=1.2,
                hand_l=(-0.6, 5.6, -1.6), hand_r=(3.2, 14.5, -10.0),
                arc_r=(2.0, 0.0, -1.0),
                aim_r=0.52,
                pole_l=(-0.46, -0.10, -0.88), pole_r=(0.66, -0.05, -0.75),
            ),
            # Contact: tight shovel-hook into solar plexus under a high guard!
            StrikeKeyframe(
                u=0.444, ease="snap",
                com_dx=-1.2, com_dy=2.6, com_dz=-4.2,
                pelvis_yaw=24.0, chest_yaw=34.0, torso_lean=14.0, torso_roll=-4.5, head_pitch=6.0,
                rear_pivot=1.0,
                sh_protract_l=-1.8, sh_protract_r=2.8,
                hand_l=(-0.4, 5.2, -1.6), hand_r=(-0.8, 21.5, -10.5),
                aim_r=1.0,
                pole_l=(-0.44, -0.10, -0.89), pole_r=(0.64, 0.12, -0.76),
            ),
            StrikeKeyframe(
                u=0.63, ease="ease_out",
                com_dx=-1.0, com_dy=2.2, com_dz=-3.0,
                pelvis_yaw=20.0, chest_yaw=28.0, torso_lean=11.0, torso_roll=-3.5, head_pitch=4.5,
                rear_pivot=0.80,
                hand_l=(-0.8, 5.8, -1.8), hand_r=(-0.4, 16.5, -9.0),
                aim_r=0.58,
                pole_l=(-0.48, -0.12, -0.87), pole_r=(0.62, 0.0, -0.78),
            ),
            StrikeKeyframe(
                u=0.84, ease="recoil",
                com_dx=-0.3, com_dy=0.6, com_dz=-0.9,
                pelvis_yaw=6.0, chest_yaw=8.0, torso_lean=3.0, torso_roll=-1.0, head_pitch=1.5,
                rear_pivot=0.22,
                hand_l=(-1.2, 7.6, -1.9), hand_r=(1.4, 7.2, -4.0),
                aim_r=0.08,
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),

    # 13. SIDE KICK (Standard: 9/8/5/14 = 36 frames = 0.600s, 90° pivot, linear heel thrust!)
    "side_kick": StrikeDef(
        move_id="side_kick",
        display_name="Side Kick",
        category="kick",
        classification="standard",
        limb="R_foot",
        starting_stance="orthodox",
        anticipation_frames=9,
        execution_frames=8,
        followthrough_frames=5,
        recovery_frames=14,
        contact_frame=17,
        active_window_frames=(15, 20),
        damage=6.4,
        stamina_cost=5.8,
        effective_range_in=49.0,
        min_range_in=16.0,
        target_height="chest",
        target_height_in=(34.0, 58.0),
        forward_displacement_in=2.4,
        max_facing_angle_deg=50.0,
        hitbox_radius_in=8.0,
        hit_reaction="body_fold",
        reaction_dir=-0.5,
        block_reaction="guard_heavy",
        miss_reaction="whiff_heavy",
        sfx_event="kick",
        hit_stop_frames=4,
        camera_shake_in=1.35,
        cancel_window_u=0.78,
        heavy=True,
        hand_fist=(1.0, 1.0),
        kick_leg="R",
        support_leg="L",
        whiff_extra_frames=6,
        phases=(
            _kf_guard(0.00, "smooth"),
            # Support foot pivots +16 deg outward (CCW) IN HARMONY with +24 deg pelvis open; right knee chambers forward-open!
            StrikeKeyframe(
                u=0.25, ease="ease_out",
                com_dx=-4.2, com_dy=0.0, com_dz=0.3,
                pelvis_yaw=22.0, chest_yaw=14.0, torso_lean=-3.0, torso_roll=-7.0, head_pitch=3.0,
                support_pivot=14.0,
                hand_l=(-1.8, 7.2, -1.6), hand_r=(4.5, 4.8, -5.2),
                pole_l=(-0.50, -0.10, -0.86), pole_r=(0.64, -0.16, -0.75),
                kick_active=1.0,
                kick_ank=(0.04, 0.36, -0.34),
                kick_pole=(-0.22, 0.86, 0.46),
                kick_toe=(-0.24, 0.84, -0.48),
            ),
            # Mid-execution: crisp open-hip thrust straight forward toward chest, tall support leg, knee pointing toward open front-left (-x)!
            StrikeKeyframe(
                u=0.37, ease="smooth",
                com_dx=-4.4, com_dy=1.2, com_dz=0.9,
                pelvis_yaw=32.0, chest_yaw=22.0, torso_lean=-6.0, torso_roll=-10.0, head_pitch=3.5,
                support_pivot=20.0,
                hand_l=(-2.2, 6.8, -1.4), hand_r=(7.2, 1.8, -8.2),
                pole_l=(-0.50, -0.10, -0.86), pole_r=(0.72, -0.20, -0.66),
                kick_active=1.0,
                kick_ank=(0.04, 0.66, 0.04),
                kick_aim=0.52,
                kick_pole=(-0.28, 0.76, 0.58),
                kick_toe=(-0.36, 0.74, 0.56),
            ),
            # Contact: clean forward-angled side-blade / heel impact at chest, hips & support foot aligned (diff ~3 deg)!
            StrikeKeyframe(
                u=0.472, ease="snap",
                com_dx=-4.6, com_dy=2.2, com_dz=1.3,
                pelvis_yaw=36.0, chest_yaw=24.0, torso_lean=-7.5, torso_roll=-12.0, head_pitch=3.5,
                support_pivot=24.0,
                hand_l=(-2.4, 6.6, -1.4), hand_r=(8.2, 0.6, -9.2),
                pole_l=(-0.52, -0.10, -0.85), pole_r=(0.74, -0.22, -0.64),
                kick_active=1.0,
                kick_ank=(0.0, 0.92, 0.24),
                kick_aim=1.0,
                kick_pole=(-0.30, 0.68, 0.67),
                kick_toe=(-0.42, 0.64, 0.64),
            ),
            StrikeKeyframe(
                u=0.611, ease="ease_out",
                com_dx=-4.0, com_dy=1.4, com_dz=0.8,
                pelvis_yaw=28.0, chest_yaw=18.0, torso_lean=-5.5, torso_roll=-9.0, head_pitch=2.5,
                support_pivot=18.0,
                hand_l=(-2.0, 7.0, -1.6), hand_r=(6.4, 2.0, -7.8),
                pole_l=(-0.50, -0.10, -0.86), pole_r=(0.68, -0.18, -0.71),
                kick_active=1.0,
                kick_ank=(0.04, 0.66, 0.04),
                kick_aim=0.55,
                kick_pole=(-0.26, 0.78, 0.56),
                kick_toe=(-0.34, 0.74, 0.58),
            ),
            StrikeKeyframe(
                u=0.78, ease="smooth",
                com_dx=-2.4, com_dy=0.4, com_dz=0.2,
                pelvis_yaw=12.0, chest_yaw=8.0, torso_lean=-2.0, torso_roll=-4.0, head_pitch=1.5,
                support_pivot=8.0,
                hand_l=(-1.6, 7.6, -1.8), hand_r=(3.2, 4.8, -4.8),
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
                kick_active=0.72,
                kick_ank=(0.08, 0.34, -0.44),
                kick_aim=0.0,
                kick_pole=(-0.12, 0.88, 0.45),
                kick_toe=(-0.14, 0.86, -0.48),
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),

    # 14. ROUNDHOUSE KICK (Heavy: 10/8/6/15 = 39 frames = 0.650s, full hip turnover & horizontal shin whip!)
    "roundhouse_kick": StrikeDef(
        move_id="roundhouse_kick",
        display_name="Roundhouse Kick",
        category="kick",
        classification="heavy",
        limb="R_foot",
        starting_stance="orthodox",
        anticipation_frames=10,
        execution_frames=8,
        followthrough_frames=6,
        recovery_frames=15,
        contact_frame=18,
        active_window_frames=(16, 21),
        damage=7.4,
        stamina_cost=6.6,
        effective_range_in=48.0,
        min_range_in=16.0,
        target_height="chest",
        target_height_in=(38.0, 66.0),
        forward_displacement_in=2.4,
        max_facing_angle_deg=56.0,
        hitbox_radius_in=8.5,
        hit_reaction="head_heavy",
        reaction_dir=-1.0,
        block_reaction="guard_heavy",
        miss_reaction="whiff_heavy",
        sfx_event="kick",
        hit_stop_frames=5,
        camera_shake_in=1.55,
        cancel_window_u=0.80,
        heavy=True,
        knockdown_on_counter=True,
        hand_fist=(1.0, 1.0),
        kick_leg="R",
        support_leg="L",
        whiff_extra_frames=7,
        phases=(
            _kf_guard(0.00, "smooth"),
            # Anticipation: support foot pivots +10 deg outward (CCW) with opening hip, knee chambers cleanly forward!
            StrikeKeyframe(
                u=0.256, ease="ease_out",
                com_dx=-4.0, com_dy=0.4, com_dz=0.2,
                pelvis_yaw=12.0, chest_yaw=6.0, torso_lean=-2.5, torso_roll=-6.0, head_pitch=3.5,
                support_pivot=10.0,
                hand_l=(-1.8, 7.2, -1.6), hand_r=(4.8, 4.4, -5.2),
                pole_l=(-0.50, -0.10, -0.86), pole_r=(0.68, -0.18, -0.71),
                kick_active=1.0,
                kick_ank=(0.12, 0.38, -0.28),
                kick_pole=(-0.10, 0.88, 0.46),
                kick_toe=(-0.08, 0.84, -0.52),
            ),
            # Mid-execution: tall athletic support leg, crisp forward-angled kick extension (no sideways wrap!)
            StrikeKeyframe(
                u=0.37, ease="smooth",
                com_dx=-4.2, com_dy=1.6, com_dz=0.8,
                pelvis_yaw=18.0, chest_yaw=11.0, torso_lean=-5.5, torso_roll=-8.5, head_pitch=3.5,
                support_pivot=14.0,
                hand_l=(-2.0, 6.8, -1.4), hand_r=(7.2, 1.8, -8.6),
                pole_l=(-0.48, -0.10, -0.87), pole_r=(0.74, -0.24, -0.63),
                kick_active=1.0,
                kick_ank=(0.10, 0.66, 0.08),
                kick_arc=(1.0, -0.3, 0.2),
                kick_aim=0.52,
                kick_pole=(-0.14, 0.84, 0.52),
                kick_toe=(-0.10, 0.92, 0.36),
            ),
            # Contact: snapping forward chest-high kick with hips & support foot aligned!
            StrikeKeyframe(
                u=0.462, ease="snap",
                com_dx=-4.4, com_dy=2.4, com_dz=1.1,
                pelvis_yaw=22.0, chest_yaw=14.0, torso_lean=-7.0, torso_roll=-10.0, head_pitch=3.5,
                support_pivot=16.0,
                hand_l=(-2.0, 6.6, -1.4), hand_r=(8.0, 0.6, -9.6),
                pole_l=(-0.48, -0.10, -0.87), pole_r=(0.76, -0.26, -0.60),
                kick_active=1.0,
                kick_ank=(0.04, 0.88, 0.26),
                kick_arc=(0.0, 0.0, 0.0),
                kick_aim=1.0,
                kick_pole=(-0.16, 0.80, 0.58),
                kick_toe=(-0.12, 0.90, 0.42),
            ),
            # Controlled forward re-chamber retraction
            StrikeKeyframe(
                u=0.615, ease="ease_out",
                com_dx=-3.6, com_dy=1.6, com_dz=0.6,
                pelvis_yaw=14.0, chest_yaw=8.0, torso_lean=-5.0, torso_roll=-7.0, head_pitch=2.5,
                support_pivot=10.0,
                hand_l=(-1.8, 7.0, -1.6), hand_r=(6.0, 2.0, -8.0),
                pole_l=(-0.50, -0.10, -0.86), pole_r=(0.70, -0.20, -0.68),
                kick_active=1.0,
                kick_ank=(0.08, 0.58, 0.04),
                kick_arc=(0.3, -0.5, -0.3),
                kick_aim=0.35,
                kick_pole=(-0.12, 0.86, 0.48),
                kick_toe=(-0.08, 0.90, -0.32),
            ),
            StrikeKeyframe(
                u=0.80, ease="smooth",
                com_dx=-2.0, com_dy=0.4, com_dz=0.1,
                pelvis_yaw=6.0, chest_yaw=3.0, torso_lean=-1.5, torso_roll=-3.0, head_pitch=1.0,
                support_pivot=5.0,
                hand_l=(-1.5, 7.6, -1.8), hand_r=(3.0, 5.0, -4.5),
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
                kick_active=0.58,
                kick_ank=(0.14, 0.28, -0.56),
                kick_aim=0.0,
                kick_pole=(-0.04, 0.90, 0.42),
                kick_toe=(-0.04, 0.88, -0.46),
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),

    # 15. BIG BOOT (Heavy: 12/9/7/17 = 45 frames = 0.750s, classic pro-wrestling heavyweight stopper!)
    "big_boot": StrikeDef(
        move_id="big_boot",
        display_name="Big Boot",
        category="kick",
        classification="heavy",
        limb="R_foot",
        starting_stance="orthodox",
        anticipation_frames=12,
        execution_frames=9,
        followthrough_frames=7,
        recovery_frames=17,
        contact_frame=21,
        active_window_frames=(18, 25),
        damage=8.2,
        stamina_cost=7.5,
        effective_range_in=51.0,
        min_range_in=16.0,
        target_height="head",
        target_height_in=(46.0, 74.0),
        forward_displacement_in=2.8,
        max_facing_angle_deg=48.0,
        hitbox_radius_in=9.0,
        hit_reaction="head_heavy",
        reaction_dir=0.0,
        block_reaction="guard_heavy",
        miss_reaction="whiff_heavy",
        sfx_event="kick",
        hit_stop_frames=5,
        camera_shake_in=1.80,
        cancel_window_u=0.82,
        heavy=True,
        knockdown_on_counter=True,
        hand_fist=(1.0, 1.0),
        kick_leg="R",
        support_leg="L",
        whiff_extra_frames=8,
        phases=(
            _kf_guard(0.00, "smooth"),
            # Heavy anticipation: plant tall on left boot (+6 deg CCW), right knee lifts boldly forward-up
            StrikeKeyframe(
                u=0.267, ease="ease_out",
                com_dx=-4.2, com_dy=-0.2, com_dz=0.2,
                pelvis_yaw=6.0, chest_yaw=3.0, torso_lean=-4.0, torso_roll=-3.0, head_pitch=4.0,
                support_pivot=6.0,
                hand_l=(-2.6, 6.8, -2.0), hand_r=(5.5, 4.0, -5.5),
                pole_l=(-0.54, -0.10, -0.84), pole_r=(0.66, -0.16, -0.73),
                kick_active=1.0,
                kick_ank=(0.06, 0.34, -0.34),
                kick_pole=(0.04, 0.90, 0.43),
                kick_toe=(0.0, 0.78, -0.62),
            ),
            # High rising drive — tall standing leg drives the big boot straight up to face height!
            StrikeKeyframe(
                u=0.38, ease="smooth",
                com_dx=-4.5, com_dy=1.2, com_dz=1.0,
                pelvis_yaw=10.0, chest_yaw=5.0, torso_lean=-9.5, torso_roll=-4.5, head_pitch=7.5,
                support_pivot=8.0,
                hand_l=(-4.5, 5.5, -2.6), hand_r=(8.2, 1.2, -8.2),
                pole_l=(-0.60, -0.12, -0.79), pole_r=(0.74, -0.20, -0.64),
                kick_active=1.0,
                kick_ank=(0.04, 0.68, 0.14),
                kick_aim=0.52,
                kick_pole=(0.02, 0.62, 0.78),
                kick_toe=(0.0, 0.42, 0.91),
            ),
            # Contact: towering Big Boot sole wall at face height, tall support leg, aligned hips!
            StrikeKeyframe(
                u=0.467, ease="snap",
                com_dx=-4.6, com_dy=3.8, com_dz=1.8,
                pelvis_yaw=14.0, chest_yaw=7.0, torso_lean=-13.0, torso_roll=-5.0, head_pitch=10.0,
                support_pivot=10.0,
                hand_l=(-5.2, 4.8, -3.0), hand_r=(9.6, 0.0, -9.4),
                pole_l=(-0.64, -0.14, -0.76), pole_r=(0.78, -0.22, -0.59),
                kick_active=1.0,
                kick_ank=(0.02, 0.88, 0.44),
                kick_aim=1.0,
                kick_pole=(0.0, 0.36, 0.93),
                kick_toe=(0.0, 0.24, 0.97),
            ),
            # Theatrical hold / heavy follow-through
            StrikeKeyframe(
                u=0.622, ease="ease_out",
                com_dx=-4.2, com_dy=1.8, com_dz=1.0,
                pelvis_yaw=10.0, chest_yaw=5.0, torso_lean=-11.0, torso_roll=-4.0, head_pitch=8.5,
                support_pivot=8.0,
                hand_l=(-4.4, 5.6, -2.6), hand_r=(8.0, 1.2, -8.4),
                pole_l=(-0.60, -0.12, -0.79), pole_r=(0.72, -0.18, -0.67),
                kick_active=1.0,
                kick_ank=(0.04, 0.72, 0.24),
                kick_aim=0.68,
                kick_pole=(0.02, 0.56, 0.83),
                kick_toe=(0.0, 0.32, 0.95),
            ),
            # Heavy deliberate re-chamber & descent
            StrikeKeyframe(
                u=0.80, ease="smooth",
                com_dx=-2.4, com_dy=0.5, com_dz=0.2,
                pelvis_yaw=4.0, chest_yaw=2.0, torso_lean=-3.5, torso_roll=-1.5, head_pitch=3.0,
                support_pivot=4.0,
                hand_l=(-2.0, 7.2, -2.0), hand_r=(3.6, 4.8, -5.0),
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
                kick_active=0.72,
                kick_ank=(0.08, 0.24, -0.54),
                kick_aim=0.0,
                kick_pole=(0.06, 0.90, 0.42),
                kick_toe=(0.0, 0.80, -0.60),
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),

    # 16. SUPERKICK (Heavy: 12/8/7/18 = 45 frames = 0.750s, Sweet Chin Music side-thrust!)
    "superkick": StrikeDef(
        move_id="superkick",
        display_name="Superkick",
        category="kick",
        classification="heavy",
        limb="R_foot",
        starting_stance="orthodox",
        anticipation_frames=12,
        execution_frames=8,
        followthrough_frames=7,
        recovery_frames=18,
        contact_frame=20,
        active_window_frames=(18, 24),
        damage=8.8,
        stamina_cost=8.0,
        effective_range_in=51.0,
        min_range_in=16.0,
        target_height="head",
        target_height_in=(48.0, 74.0),
        forward_displacement_in=2.6,
        max_facing_angle_deg=52.0,
        hitbox_radius_in=9.0,
        hit_reaction="head_heavy",
        reaction_dir=-1.0,
        block_reaction="guard_heavy",
        miss_reaction="whiff_heavy",
        sfx_event="superkick",
        hit_stop_frames=6,
        camera_shake_in=2.10,
        cancel_window_u=0.84,
        heavy=True,
        knockdown_on_counter=True,
        hand_fist=(1.0, 1.0),
        kick_leg="R",
        support_leg="L",
        whiff_extra_frames=8,
        phases=(
            _kf_guard(0.00, "smooth"),
            # Open-hip chamber: support foot pivots +20 deg outward (CCW) IN HARMONY with +28 deg pelvis open!
            StrikeKeyframe(
                u=0.267, ease="ease_out",
                com_dx=-4.4, com_dy=0.0, com_dz=0.4,
                pelvis_yaw=28.0, chest_yaw=18.0, torso_lean=-5.0, torso_roll=-10.0, head_pitch=3.5,
                support_pivot=18.0,
                hand_l=(-2.6, 6.4, -2.0), hand_r=(6.0, 3.6, -6.4),
                pole_l=(-0.54, -0.10, -0.84), pole_r=(0.70, -0.18, -0.69),
                kick_active=1.0,
                kick_ank=(0.08, 0.34, 0.04),
                kick_pole=(-0.28, 0.78, 0.56),
                kick_toe=(-0.28, 0.78, -0.55),
            ),
            # Explosive upward thrust snap over tall springing support leg!
            StrikeKeyframe(
                u=0.37, ease="smooth",
                com_dx=-4.8, com_dy=1.6, com_dz=1.2,
                pelvis_yaw=38.0, chest_yaw=26.0, torso_lean=-9.5, torso_roll=-14.0, head_pitch=4.5,
                support_pivot=26.0,
                hand_l=(-4.6, 5.2, -3.2), hand_r=(8.6, 0.8, -10.2),
                pole_l=(-0.60, -0.12, -0.79), pole_r=(0.76, -0.22, -0.61),
                kick_active=1.0,
                kick_ank=(0.04, 0.70, 0.26),
                kick_aim=0.58,
                kick_pole=(-0.34, 0.68, 0.65),
                kick_toe=(-0.38, 0.62, 0.69),
            ),
            # Contact: iconic Sweet Chin Music silhouette! Tall support leg, aligned open hips (+44 deg) & left foot (+47 deg)!
            StrikeKeyframe(
                u=0.444, ease="snap",
                com_dx=-5.0, com_dy=3.2, com_dz=1.8,
                pelvis_yaw=44.0, chest_yaw=30.0, torso_lean=-12.0, torso_roll=-16.0, head_pitch=5.0,
                support_pivot=32.0,
                hand_l=(-5.6, 4.4, -3.8), hand_r=(9.6, -0.4, -11.4),
                pole_l=(-0.64, -0.14, -0.76), pole_r=(0.78, -0.24, -0.58),
                kick_active=1.0,
                kick_ank=(0.0, 0.88, 0.54),
                kick_aim=1.0,
                kick_pole=(-0.36, 0.60, 0.71),
                kick_toe=(-0.40, 0.52, 0.76),
            ),
            # Dramatic follow-through hold
            StrikeKeyframe(
                u=0.600, ease="ease_out",
                com_dx=-4.4, com_dy=1.6, com_dz=1.0,
                pelvis_yaw=32.0, chest_yaw=20.0, torso_lean=-9.0, torso_roll=-12.0, head_pitch=4.0,
                support_pivot=22.0,
                hand_l=(-4.2, 5.4, -3.0), hand_r=(7.4, 1.2, -9.4),
                pole_l=(-0.58, -0.12, -0.80), pole_r=(0.72, -0.18, -0.67),
                kick_active=1.0,
                kick_ank=(0.04, 0.66, 0.22),
                kick_aim=0.60,
                kick_pole=(-0.28, 0.70, 0.66),
                kick_toe=(-0.32, 0.66, 0.68),
            ),
            # Controlled re-chamber and pivot back to square
            StrikeKeyframe(
                u=0.80, ease="smooth",
                com_dx=-2.4, com_dy=0.4, com_dz=0.2,
                pelvis_yaw=12.0, chest_yaw=8.0, torso_lean=-3.0, torso_roll=-4.5, head_pitch=1.5,
                support_pivot=8.0,
                hand_l=(-1.8, 7.2, -2.0), hand_r=(3.4, 4.8, -5.0),
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
                kick_active=0.72,
                kick_ank=(0.08, 0.36, -0.34),
                kick_aim=0.0,
                kick_pole=(-0.14, 0.86, 0.49),
                kick_toe=(-0.14, 0.86, -0.49),
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),

    # 17. KNEE LIFT (Standard: 6/6/5/11 = 28 frames = 0.467s, close-range gut knee!)
    "knee_lift": StrikeDef(
        move_id="knee_lift",
        display_name="Knee Lift",
        category="kick",
        classification="standard",
        limb="R_knee",
        starting_stance="orthodox",
        anticipation_frames=6,
        execution_frames=6,
        followthrough_frames=5,
        recovery_frames=11,
        contact_frame=12,
        active_window_frames=(10, 15),
        damage=5.8,
        stamina_cost=4.6,
        effective_range_in=42.0,
        min_range_in=12.0,
        target_height="midsection",
        target_height_in=(28.0, 50.0),
        forward_displacement_in=3.0,
        max_facing_angle_deg=50.0,
        hitbox_radius_in=8.0,
        hit_reaction="body_fold",
        reaction_dir=0.0,
        block_reaction="guard_heavy",
        miss_reaction="whiff_light",
        sfx_event="kick",
        hit_stop_frames=4,
        camera_shake_in=1.20,
        cancel_window_u=0.74,
        heavy=False,
        hand_fist=(0.0, 0.0),      # Open clinch-frame hands pulling opponent into the knee!
        kick_leg="R",
        support_leg="L",
        whiff_extra_frames=5,
        phases=(
            _kf_guard(0.00, "smooth"),
            # Anticipation: hands reach forward slightly to frame/clinch, weight settles over left boot
            StrikeKeyframe(
                u=0.214, ease="ease_out",
                com_dx=-3.2, com_dy=0.2, com_dz=-1.2,
                pelvis_yaw=-4.0, chest_yaw=-4.0, torso_lean=5.0, torso_roll=-2.5, head_pitch=3.0,
                hand_l=(-1.5, 13.5, -1.0), hand_r=(1.5, 13.5, -1.0),
                pole_l=(-0.55, 0.0, -0.84), pole_r=(0.55, 0.0, -0.84),
                kick_active=0.55,
                kick_ank=(0.08, -0.08, -0.80),
                kick_pole=(0.06, 0.94, 0.34),
                kick_toe=(0.0, 0.65, -0.76),
            ),
            # Mid-execution: hands pull down toward hip while pelvis thrusts forward and bent knee rockets up!
            StrikeKeyframe(
                u=0.34, ease="smooth",
                com_dx=-3.8, com_dy=2.0, com_dz=-0.5,
                pelvis_yaw=10.0, chest_yaw=4.0, torso_lean=-4.0, torso_roll=-3.5, head_pitch=4.0,
                hand_l=(-2.8, 9.0, -6.5), hand_r=(2.8, 9.0, -6.5),
                pole_l=(-0.58, -0.16, -0.80), pole_r=(0.58, -0.16, -0.80),
                kick_active=1.0,
                kick_ank=(0.06, 0.14, -0.44),
                kick_pole=(0.05, 0.84, 0.54),
                kick_toe=(0.0, 0.35, -0.94),
            ),
            # Contact: tight bent knee (~48 deg!) jammed high & forward into opponent's solar plexus, foot tucked cleanly underneath!
            StrikeKeyframe(
                u=0.429, ease="snap",
                com_dx=-4.0, com_dy=3.2, com_dz=0.2,
                pelvis_yaw=16.0, chest_yaw=6.0, torso_lean=-10.0, torso_roll=-4.5, head_pitch=6.0,
                hand_l=(-3.6, 5.5, -10.5), hand_r=(3.6, 5.5, -10.5),
                pole_l=(-0.62, -0.25, -0.74), pole_r=(0.62, -0.25, -0.74),
                kick_active=1.0,
                kick_ank=(0.06, 0.22, -0.24),
                kick_pole=(0.04, 0.68, 0.73),
                kick_toe=(0.0, 0.20, -0.98),
            ),
            StrikeKeyframe(
                u=0.607, ease="ease_out",
                com_dx=-3.4, com_dy=2.2, com_dz=-0.2,
                pelvis_yaw=12.0, chest_yaw=4.0, torso_lean=-6.5, torso_roll=-3.0, head_pitch=4.0,
                hand_l=(-2.8, 7.2, -7.2), hand_r=(2.8, 7.2, -7.2),
                pole_l=(-0.56, -0.18, -0.81), pole_r=(0.56, -0.18, -0.81),
                kick_active=0.90,
                kick_ank=(0.06, 0.16, -0.42),
                kick_pole=(0.06, 0.84, 0.54),
                kick_toe=(0.0, 0.40, -0.92),
            ),
            StrikeKeyframe(
                u=0.82, ease="recoil",
                com_dx=-1.2, com_dy=0.6, com_dz=-0.3,
                pelvis_yaw=3.0, chest_yaw=1.0, torso_lean=-1.0, torso_roll=-1.0, head_pitch=1.0,
                hand_l=(-1.6, 7.8, -2.5), hand_r=(2.0, 5.8, -3.5),
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
                kick_active=0.30,
                kick_ank=(0.06, 0.04, -0.84),
                kick_pole=(0.08, 0.92, 0.38),
                kick_toe=(0.0, 0.82, -0.57),
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),

    # 18. STANDING STOMP AGAINST GROUNDED OPPONENT (Contextual: 10/7/5/12 = 34 frames = 0.567s)
    "standing_stomp": StrikeDef(
        move_id="standing_stomp",
        display_name="Standing Stomp",
        category="ground_strike",
        classification="contextual",
        limb="R_foot",
        starting_stance="grounded_target",
        anticipation_frames=10,
        execution_frames=7,
        followthrough_frames=5,
        recovery_frames=12,
        contact_frame=17,
        active_window_frames=(15, 20),
        damage=5.0,
        stamina_cost=4.0,
        effective_range_in=34.0,
        min_range_in=6.0,
        target_height="ground",
        target_height_in=(0.0, 18.0),
        forward_displacement_in=1.0,
        max_facing_angle_deg=65.0,
        hitbox_radius_in=9.0,
        hit_reaction="body_fold",
        reaction_dir=0.0,
        block_reaction="guard_light",
        miss_reaction="whiff_light",
        sfx_event="stomp",
        hit_stop_frames=3,
        camera_shake_in=1.10,
        cancel_window_u=0.78,
        heavy=False,
        hand_fist=(1.0, 1.0),
        kick_leg="R",
        support_leg="L",
        whiff_extra_frames=5,
        phases=(
            _kf_guard(0.00, "smooth"),
            # High theatrical stomp hoist: weight locks over left boot, right knee hoists high above hip, torso leans back slightly looking down!
            StrikeKeyframe(
                u=0.294, ease="ease_out",
                com_dx=-3.8, com_dy=-0.4, com_dz=0.4,
                pelvis_yaw=-6.0, chest_yaw=-10.0, torso_lean=-7.0, torso_roll=-4.0, head_pitch=18.0,
                hand_l=(-4.0, 6.2, -2.0), hand_r=(6.5, 2.5, -2.5),
                pole_l=(-0.60, -0.10, -0.79), pole_r=(0.72, -0.22, -0.66),
                kick_active=1.0,
                kick_ank=(0.12, 0.36, -0.18),
                kick_pole=(0.14, 0.90, 0.42),
                kick_toe=(0.0, 0.92, -0.38),
            ),
            # Mid-stomp downward drive: hips drop into the stomp, arms drive down for power
            StrikeKeyframe(
                u=0.41, ease="smooth",
                com_dx=-3.0, com_dy=0.8, com_dz=-1.2,
                pelvis_yaw=4.0, chest_yaw=6.0, torso_lean=8.0, torso_roll=-2.0, head_pitch=24.0,
                hand_l=(-3.5, 7.2, -4.5), hand_r=(5.0, 5.2, -6.5),
                pole_l=(-0.56, -0.12, -0.82), pole_r=(0.66, -0.14, -0.74),
                kick_active=1.0,
                kick_ank=(0.10, 0.44, -0.58),
                kick_aim=0.55,
                kick_pole=(0.12, 0.92, 0.38),
                kick_toe=(0.0, 0.95, -0.30),
            ),
            # Contact: heavy boot sole slams down onto grounded opponent!
            StrikeKeyframe(
                u=0.500, ease="snap",
                com_dx=-2.0, com_dy=1.4, com_dz=-2.2,
                pelvis_yaw=10.0, chest_yaw=12.0, torso_lean=15.0, torso_roll=0.0, head_pitch=28.0,
                hand_l=(-3.0, 8.0, -6.2), hand_r=(4.0, 7.2, -8.5),
                pole_l=(-0.54, -0.12, -0.83), pole_r=(0.62, -0.12, -0.78),
                kick_active=1.0,
                kick_ank=(0.08, 0.46, -0.92),
                kick_aim=1.0,
                kick_pole=(0.10, 0.94, 0.32),
                kick_toe=(0.0, 0.98, -0.18),
            ),
            # Brief planted stomp hold
            StrikeKeyframe(
                u=0.647, ease="ease_out",
                com_dx=-1.8, com_dy=1.2, com_dz=-1.8,
                pelvis_yaw=8.0, chest_yaw=10.0, torso_lean=12.0, torso_roll=0.0, head_pitch=22.0,
                hand_l=(-2.6, 8.0, -5.0), hand_r=(3.4, 6.8, -6.8),
                pole_l=(-0.52, -0.12, -0.84), pole_r=(0.58, -0.14, -0.80),
                kick_active=0.85,
                kick_ank=(0.08, 0.38, -0.86),
                kick_aim=0.70,
                kick_pole=(0.10, 0.94, 0.32),
                kick_toe=(0.0, 0.96, -0.26),
            ),
            # Lift & step cleanly back into fighting stance
            StrikeKeyframe(
                u=0.82, ease="recoil",
                com_dx=-0.8, com_dy=0.4, com_dz=-0.5,
                pelvis_yaw=3.0, chest_yaw=3.0, torso_lean=3.5, torso_roll=0.0, head_pitch=8.0,
                hand_l=(-1.6, 8.0, -2.5), hand_r=(2.2, 6.2, -3.6),
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
                kick_active=0.35,
                kick_ank=(0.10, 0.16, -0.76),
                kick_aim=0.0,
                kick_pole=(0.12, 0.92, 0.36),
                kick_toe=(0.0, 0.92, -0.38),
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),
}

# ---------------------------------------------------------------------------
# RUNNING & IRISH-WHIP COUNTER STRIKES (4 momentum-carrying pro-wrestling strikes)
# ---------------------------------------------------------------------------
RUNNING_STRIKES: Dict[str, StrikeDef] = {
    # 19. RUNNING LARIAT / CLOTHESLINE (Heavy: 8/7/6/14 = 35 frames = 0.583s)
    "running_lariat": StrikeDef(
        move_id="running_lariat",
        display_name="Running Lariat",
        category="running_strike",
        classification="heavy",
        limb="R_hand",
        starting_stance="running",
        anticipation_frames=8,
        execution_frames=7,
        followthrough_frames=6,
        recovery_frames=14,
        contact_frame=15,
        active_window_frames=(12, 18),
        damage=8.0,
        stamina_cost=7.0,
        effective_range_in=52.0,
        min_range_in=12.0,
        target_height="head",
        target_height_in=(44.0, 72.0),
        forward_displacement_in=6.5,
        max_facing_angle_deg=60.0,
        hitbox_radius_in=10.5,
        hit_reaction="head_heavy",
        reaction_dir=-1.0,
        block_reaction="guard_heavy",
        miss_reaction="whiff_heavy",
        sfx_event="punch_3",
        hit_stop_frames=5,
        camera_shake_in=1.95,
        cancel_window_u=0.80,
        heavy=True,
        knockdown_on_counter=True,
        hand_fist=(1.0, 1.0),
        whiff_extra_frames=8,
        phases=(
            _kf_guard(0.00, "smooth"),
            # Charging coil: right arm draws wide-back & stiff like Stan Hansen / JBL lariat, run-driven forward torso!
            StrikeKeyframe(
                u=0.229, ease="ease_out",
                com_dx=2.2, com_dy=1.8, com_dz=-2.5,
                pelvis_yaw=-20.0, chest_yaw=-36.0, torso_lean=11.0, torso_roll=5.5, head_pitch=4.0,
                rear_pivot=0.0, lead_step_y=3.2, lead_step_z=0.9,
                sh_protract_l=1.2, sh_protract_r=-2.8,
                hand_l=(-3.6, 9.4, -3.4), hand_r=(16.5, -4.0, -2.0),
                pole_l=(-0.56, -0.10, -0.82), pole_r=(0.94, -0.28, -0.18),
            ),
            # Mid-execution: chest explodes forward, stiff right bicep/arm sweeps horizontally at throat/chest level
            StrikeKeyframe(
                u=0.34, ease="smooth",
                com_dx=-0.5, com_dy=4.4, com_dz=-1.3,
                pelvis_yaw=16.0, chest_yaw=6.0, torso_lean=14.5, torso_roll=-2.5, head_pitch=4.0,
                rear_pivot=0.68, lead_step_y=4.8, lead_step_z=0.2,
                sh_protract_l=-0.9, sh_protract_r=1.8,
                hand_l=(-5.0, 4.4, -4.8), hand_r=(13.6, 13.6, -0.4),
                arc_r=(4.6, 0.5, 0.0),
                aim_r=0.52,
                pole_l=(-0.56, -0.15, -0.82), pole_r=(0.95, 0.24, 0.10),
            ),
            # Contact: devastating run-driven stiff-arm lariat smashing across upper chest/jaw!
            StrikeKeyframe(
                u=0.429, ease="snap",
                com_dx=-1.9, com_dy=6.4, com_dz=-0.8,
                pelvis_yaw=30.0, chest_yaw=48.0, torso_lean=17.0, torso_roll=-6.5, head_pitch=4.0,
                rear_pivot=1.0, lead_step_y=5.2, lead_step_z=0.0,
                sh_protract_l=-2.6, sh_protract_r=3.5,
                hand_l=(-6.5, 1.5, -5.8), hand_r=(-4.5, 21.5, 0.5),
                arc_r=(0.0, 0.0, 0.2),
                aim_r=0.95,
                pole_l=(-0.54, -0.16, -0.83), pole_r=(0.92, 0.36, 0.14),
            ),
            # Heavy momentum follow-through
            StrikeKeyframe(
                u=0.600, ease="ease_out",
                com_dx=-2.0, com_dy=5.0, com_dz=-1.0,
                pelvis_yaw=32.0, chest_yaw=50.0, torso_lean=12.0, torso_roll=-5.0, head_pitch=3.0,
                rear_pivot=0.92, lead_step_y=4.2, lead_step_z=0.0,
                sh_protract_l=-2.2, sh_protract_r=2.4,
                hand_l=(-4.6, 4.2, -4.6), hand_r=(-7.8, 15.2, 0.5),
                arc_r=(-3.2, -2.0, 0.0),
                aim_r=0.25,
                pole_l=(-0.50, -0.14, -0.85), pole_r=(0.70, 0.52, -0.48),
            ),
            StrikeKeyframe(
                u=0.82, ease="recoil",
                com_dx=-0.5, com_dy=1.6, com_dz=-0.4,
                pelvis_yaw=8.0, chest_yaw=10.0, torso_lean=3.0, torso_roll=-1.0, head_pitch=1.0,
                rear_pivot=0.22, lead_step_y=1.2, lead_step_z=0.3,
                sh_protract_l=-0.4, sh_protract_r=0.5,
                hand_l=(-1.8, 7.6, -2.0), hand_r=(1.2, 7.2, -2.6),
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),

    # 20. RUNNING BIG BOOT (Heavy: 9/8/7/16 = 40 frames = 0.667s)
    "running_big_boot": StrikeDef(
        move_id="running_big_boot",
        display_name="Running Big Boot",
        category="running_strike",
        classification="heavy",
        limb="R_foot",
        starting_stance="running",
        anticipation_frames=9,
        execution_frames=8,
        followthrough_frames=7,
        recovery_frames=16,
        contact_frame=17,
        active_window_frames=(15, 22),
        damage=8.4,
        stamina_cost=7.6,
        effective_range_in=54.0,
        min_range_in=14.0,
        target_height="head",
        target_height_in=(46.0, 74.0),
        forward_displacement_in=6.0,
        max_facing_angle_deg=50.0,
        hitbox_radius_in=9.5,
        hit_reaction="head_heavy",
        reaction_dir=0.0,
        block_reaction="guard_heavy",
        miss_reaction="whiff_heavy",
        sfx_event="kick",
        hit_stop_frames=5,
        camera_shake_in=2.00,
        cancel_window_u=0.82,
        heavy=True,
        knockdown_on_counter=True,
        hand_fist=(1.0, 1.0),
        kick_leg="R",
        support_leg="L",
        whiff_extra_frames=8,
        phases=(
            _kf_guard(0.00, "smooth"),
            StrikeKeyframe(
                u=0.225, ease="ease_out",
                com_dx=-4.0, com_dy=1.4, com_dz=0.2,
                pelvis_yaw=6.0, chest_yaw=3.0, torso_lean=-3.0, torso_roll=-3.0, head_pitch=4.0,
                support_pivot=6.0,
                hand_l=(-3.0, 6.8, -2.2), hand_r=(6.0, 3.8, -5.5),
                pole_l=(-0.56, -0.10, -0.82), pole_r=(0.68, -0.16, -0.71),
                kick_active=1.0,
                kick_ank=(0.06, 0.36, -0.32),
                kick_pole=(0.04, 0.90, 0.43),
                kick_toe=(0.0, 0.78, -0.62),
            ),
            StrikeKeyframe(
                u=0.35, ease="smooth",
                com_dx=-4.4, com_dy=3.8, com_dz=1.0,
                pelvis_yaw=10.0, chest_yaw=5.0, torso_lean=-9.0, torso_roll=-4.5, head_pitch=7.5,
                support_pivot=8.0,
                hand_l=(-4.8, 5.4, -2.8), hand_r=(8.6, 1.0, -8.4),
                pole_l=(-0.60, -0.12, -0.79), pole_r=(0.74, -0.20, -0.64),
                kick_active=1.0,
                kick_ank=(0.04, 0.70, 0.16),
                kick_aim=0.55,
                kick_pole=(0.02, 0.60, 0.80),
                kick_toe=(0.0, 0.40, 0.92),
            ),
            StrikeKeyframe(
                u=0.425, ease="snap",
                com_dx=-4.6, com_dy=5.4, com_dz=1.8,
                pelvis_yaw=14.0, chest_yaw=7.0, torso_lean=-13.0, torso_roll=-5.0, head_pitch=10.0,
                support_pivot=10.0,
                hand_l=(-5.4, 4.6, -3.2), hand_r=(9.8, -0.2, -9.4),
                pole_l=(-0.64, -0.14, -0.76), pole_r=(0.78, -0.22, -0.59),
                kick_active=1.0,
                kick_ank=(0.02, 0.90, 0.44),
                kick_aim=1.0,
                kick_pole=(0.0, 0.36, 0.93),
                kick_toe=(0.0, 0.24, 0.97),
            ),
            StrikeKeyframe(
                u=0.600, ease="ease_out",
                com_dx=-4.0, com_dy=3.8, com_dz=1.0,
                pelvis_yaw=10.0, chest_yaw=5.0, torso_lean=-10.0, torso_roll=-4.0, head_pitch=7.5,
                support_pivot=8.0,
                hand_l=(-4.2, 5.6, -2.6), hand_r=(7.8, 1.2, -8.2),
                pole_l=(-0.60, -0.12, -0.79), pole_r=(0.72, -0.18, -0.67),
                kick_active=1.0,
                kick_ank=(0.04, 0.72, 0.24),
                kick_aim=0.65,
                kick_pole=(0.02, 0.56, 0.83),
                kick_toe=(0.0, 0.34, 0.94),
            ),
            StrikeKeyframe(
                u=0.80, ease="smooth",
                com_dx=-2.2, com_dy=1.2, com_dz=0.2,
                pelvis_yaw=4.0, chest_yaw=2.0, torso_lean=-3.0, torso_roll=-1.5, head_pitch=2.5,
                support_pivot=4.0,
                hand_l=(-2.0, 7.2, -2.0), hand_r=(3.6, 4.8, -5.0),
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
                kick_active=0.68,
                kick_ank=(0.08, 0.26, -0.54),
                kick_aim=0.0,
                kick_pole=(0.06, 0.90, 0.42),
                kick_toe=(0.0, 0.80, -0.60),
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),

    # 21. FLYING FOREARM SMASH (Standard: 8/8/6/14 = 36 frames = 0.600s, leaping forearm impact!)
    "flying_forearm": StrikeDef(
        move_id="flying_forearm",
        display_name="Flying Forearm Smash",
        category="running_strike",
        classification="standard",
        limb="R_hand",
        starting_stance="running",
        anticipation_frames=8,
        execution_frames=8,
        followthrough_frames=6,
        recovery_frames=14,
        contact_frame=16,
        active_window_frames=(13, 19),
        damage=7.0,
        stamina_cost=6.0,
        effective_range_in=52.0,
        min_range_in=14.0,
        target_height="head",
        target_height_in=(48.0, 76.0),
        forward_displacement_in=6.8,
        max_facing_angle_deg=55.0,
        hitbox_radius_in=9.5,
        hit_reaction="head_heavy",
        reaction_dir=-1.0,
        block_reaction="guard_heavy",
        miss_reaction="whiff_heavy",
        sfx_event="punch_3",
        hit_stop_frames=4,
        camera_shake_in=1.60,
        cancel_window_u=0.80,
        heavy=True,
        knockdown_on_counter=True,
        hand_fist=(1.0, 1.0),
        whiff_extra_frames=7,
        phases=(
            _kf_guard(0.00, "smooth"),
            # Crouch spring loading legs before leap
            StrikeKeyframe(
                u=0.222, ease="ease_out",
                com_dx=1.4, com_dy=0.5, com_dz=-4.0,
                pelvis_yaw=-14.0, chest_yaw=-24.0, torso_lean=10.0, torso_roll=4.0, head_pitch=4.0,
                lead_step_y=2.2, lead_step_z=0.5,
                sh_protract_l=0.8, sh_protract_r=-2.0,
                hand_l=(-2.6, 8.6, -2.4), hand_r=(9.2, 2.0, -5.0),
                pole_l=(-0.54, -0.10, -0.83), pole_r=(0.82, -0.34, -0.45),
            ),
            # Spring launch upward & forward
            StrikeKeyframe(
                u=0.35, ease="smooth",
                com_dx=-0.4, com_dy=3.8, com_dz=2.2,
                pelvis_yaw=14.0, chest_yaw=6.0, torso_lean=12.0, torso_roll=-2.0, head_pitch=4.0,
                rear_pivot=0.65, lead_step_y=4.0, lead_step_z=2.2,
                sh_protract_l=-0.6, sh_protract_r=1.8,
                hand_l=(-3.0, 6.2, -3.2), hand_r=(6.4, 14.2, 0.2),
                arc_r=(2.5, 0.5, 0.5),
                aim_r=0.52,
                pole_l=(-0.52, -0.14, -0.84), pole_r=(0.86, 0.36, -0.34),
            ),
            # Contact at peak leaping forearm extension
            StrikeKeyframe(
                u=0.444, ease="snap",
                com_dx=-1.4, com_dy=6.0, com_dz=3.4,
                pelvis_yaw=26.0, chest_yaw=42.0, torso_lean=14.0, torso_roll=-6.0, head_pitch=3.5,
                rear_pivot=1.0, lead_step_y=4.8, lead_step_z=2.6,
                sh_protract_l=-2.2, sh_protract_r=3.2,
                hand_l=(-3.2, 4.8, -3.4), hand_r=(-3.5, 19.6, 2.2),
                arc_r=(-0.8, -0.6, 1.0),
                aim_r=0.96,
                pole_l=(-0.48, -0.16, -0.86), pole_r=(0.82, 0.54, 0.18),
            ),
            # Touchdown cushion crouch
            StrikeKeyframe(
                u=0.611, ease="ease_out",
                com_dx=-1.4, com_dy=4.4, com_dz=-2.2,
                pelvis_yaw=24.0, chest_yaw=38.0, torso_lean=10.0, torso_roll=-4.0, head_pitch=2.5,
                rear_pivot=0.80, lead_step_y=3.6, lead_step_z=0.0,
                sh_protract_l=-1.6, sh_protract_r=1.8,
                hand_l=(-2.8, 5.8, -3.4), hand_r=(-6.4, 14.8, 2.0),
                aim_r=0.28,
                pole_l=(-0.48, -0.14, -0.86), pole_r=(0.68, 0.54, -0.48),
            ),
            StrikeKeyframe(
                u=0.82, ease="recoil",
                com_dx=-0.4, com_dy=1.2, com_dz=-0.5,
                pelvis_yaw=6.0, chest_yaw=8.0, torso_lean=2.5, torso_roll=-1.0, head_pitch=1.0,
                rear_pivot=0.20, lead_step_y=1.0, lead_step_z=0.2,
                hand_l=(-1.6, 7.8, -2.0), hand_r=(1.0, 7.0, -2.6),
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),

    # 22. DROPKICK (Heavy: 9/8/7/18 = 42 frames = 0.700s, explosive airborne thrust kick!)
    "dropkick": StrikeDef(
        move_id="dropkick",
        display_name="Dropkick",
        category="running_strike",
        classification="heavy",
        limb="R_foot",
        starting_stance="running",
        anticipation_frames=9,
        execution_frames=8,
        followthrough_frames=7,
        recovery_frames=18,
        contact_frame=17,
        active_window_frames=(15, 22),
        damage=7.6,
        stamina_cost=7.2,
        effective_range_in=54.0,
        min_range_in=16.0,
        target_height="chest",
        target_height_in=(34.0, 66.0),
        forward_displacement_in=6.5,
        max_facing_angle_deg=50.0,
        hitbox_radius_in=9.5,
        hit_reaction="head_heavy",
        reaction_dir=0.0,
        block_reaction="guard_heavy",
        miss_reaction="whiff_heavy",
        sfx_event="kick",
        hit_stop_frames=5,
        camera_shake_in=1.85,
        cancel_window_u=0.84,
        heavy=True,
        knockdown_on_counter=True,
        hand_fist=(1.0, 1.0),
        kick_leg="BOTH",
        support_leg="NONE",
        whiff_extra_frames=8,
        phases=(
            _kf_guard(0.00, "smooth"),
            # Plant & deep explosive takeoff crouch (both feet loaded on mat)
            StrikeKeyframe(
                u=0.07, ease="ease_out",
                com_dx=0.0, com_dy=1.2, com_dz=-4.4,
                pelvis_yaw=0.0, chest_yaw=0.0, torso_lean=12.0, torso_roll=0.0, head_pitch=4.0,
                support_pivot=0.0,
                hand_l=(-4.5, 4.5, -4.5), hand_r=(4.5, 4.5, -4.5),
                pole_l=(-0.60, -0.18, -0.78), pole_r=(0.60, -0.18, -0.78),
                kick_active=0.0,
                kick_ank=(0.0, 0.15, -0.80),
                kick_pole=(0.0, 0.85, 0.50),
                kick_toe=(0.0, 0.90, -0.40),
            ),
            # Airborne takeoff & two-knee chamber (both foot locks released!)
            StrikeKeyframe(
                u=0.13, ease="smooth",
                com_dx=0.0, com_dy=3.8, com_dz=4.6,
                pelvis_yaw=0.0, chest_yaw=0.0, torso_lean=-22.0, torso_roll=0.0, head_pitch=12.0,
                support_pivot=0.0,
                hand_l=(-8.5, 2.0, -3.5), hand_r=(8.5, 2.0, -3.5),
                pole_l=(-0.78, -0.15, -0.60), pole_r=(0.78, -0.15, -0.60),
                kick_active=1.0,
                kick_ank=(0.0, 0.54, 0.04),
                kick_aim=0.65,
                kick_pole=(0.0, 0.68, 0.72),
                kick_toe=(0.0, 0.45, 0.88),
            ),
            # Contact: full horizontal two-boot dropkick thrust straight forward into chest!
            StrikeKeyframe(
                u=0.19, ease="snap",
                com_dx=0.0, com_dy=6.2, com_dz=6.2,
                pelvis_yaw=0.0, chest_yaw=0.0, torso_lean=-34.0, torso_roll=0.0, head_pitch=16.0,
                support_pivot=0.0,
                hand_l=(-10.2, 0.5, -4.2), hand_r=(10.2, 0.5, -4.2),
                pole_l=(-0.82, -0.20, -0.54), pole_r=(0.82, -0.20, -0.54),
                kick_active=1.0,
                kick_ank=(0.0, 0.90, 0.30),
                kick_aim=1.0,
                kick_pole=(0.0, 0.52, 0.85),
                kick_toe=(0.0, 0.28, 0.96),
            ),
            # Sustained peak horizontal two-boot extension across full contact window
            StrikeKeyframe(
                u=0.405, ease="smooth",
                com_dx=0.0, com_dy=6.4, com_dz=6.8,
                pelvis_yaw=0.0, chest_yaw=0.0, torso_lean=-36.0, torso_roll=0.0, head_pitch=16.0,
                support_pivot=0.0,
                hand_l=(-10.2, 0.5, -4.2), hand_r=(10.2, 0.5, -4.2),
                pole_l=(-0.82, -0.20, -0.54), pole_r=(0.82, -0.20, -0.54),
                kick_active=1.0,
                kick_ank=(0.0, 0.90, 0.30),
                kick_aim=1.0,
                kick_pole=(0.0, 0.52, 0.85),
                kick_toe=(0.0, 0.28, 0.96),
            ),
            # Post-impact back-bump landing: drop to mat with torso reclined & knees tucked!
            StrikeKeyframe(
                u=0.60, ease="ease_out",
                com_dx=0.0, com_dy=2.2, com_dz=-8.5,
                pelvis_yaw=0.0, chest_yaw=0.0, torso_lean=-46.0, torso_roll=0.0, head_pitch=20.0,
                support_pivot=0.0,
                hand_l=(-10.5, -1.5, -9.5), hand_r=(10.5, -1.5, -9.5),
                pole_l=(-0.78, -0.20, -0.60), pole_r=(0.78, -0.20, -0.60),
                kick_active=0.72,
                kick_ank=(0.0, 0.36, -0.34),
                kick_aim=0.0,
                kick_pole=(0.0, 0.78, 0.62),
                kick_toe=(0.0, 0.62, 0.78),
            ),
            # Kip-up / roll-up recovery: tuck feet under hips & drive chest forward back into stance
            StrikeKeyframe(
                u=0.80, ease="smooth",
                com_dx=0.0, com_dy=1.0, com_dz=-2.4,
                pelvis_yaw=0.0, chest_yaw=0.0, torso_lean=10.0, torso_roll=0.0, head_pitch=-4.0,
                support_pivot=-10.0,
                hand_l=(-2.2, 6.8, -2.5), hand_r=(3.4, 4.8, -4.6),
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
                kick_active=0.35,
                kick_ank=(0.08, 0.24, -0.58),
                kick_aim=0.0,
                kick_pole=(0.15, 0.88, 0.45),
                kick_toe=(0.08, 0.82, -0.56),
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),

    # 23. RUNNING SPEAR (Heavy: 7/8/7/15 = 37 frames = 0.617s, explosive low shoulder-drive tackle!)
    "running_spear": StrikeDef(
        move_id="running_spear",
        display_name="Running Spear",
        category="running_strike",
        classification="heavy",
        limb="R_hand",
        starting_stance="running",
        anticipation_frames=7,
        execution_frames=8,
        followthrough_frames=7,
        recovery_frames=15,
        contact_frame=15,
        active_window_frames=(11, 20),
        damage=10.5,
        stamina_cost=8.5,
        effective_range_in=58.0,
        min_range_in=10.0,
        target_height="body",
        target_height_in=(26.0, 56.0),
        forward_displacement_in=8.0,
        max_facing_angle_deg=65.0,
        hitbox_radius_in=12.0,
        hit_reaction="body_fold",
        reaction_dir=0.0,
        block_reaction="guard_heavy",
        miss_reaction="whiff_heavy",
        sfx_event="slam_heavy",
        hit_stop_frames=6,
        camera_shake_in=2.35,
        cancel_window_u=0.84,
        heavy=True,
        knockdown_on_counter=True,
        hand_fist=(1.0, 1.0),
        whiff_extra_frames=9,
        phases=(
            _kf_guard(0.00, "smooth"),
            # Low explosive launch crouch: hips drop deep, torso pitches forward, arms draw back to wrap!
            StrikeKeyframe(
                u=0.19, ease="ease_out",
                com_dx=0.0, com_dy=1.2, com_dz=-4.8,
                pelvis_yaw=-6.0, chest_yaw=-10.0, torso_lean=28.0, torso_roll=2.0, head_pitch=-12.0,
                rear_pivot=0.25, lead_step_y=2.2, lead_step_z=0.5,
                sh_protract_l=-1.2, sh_protract_r=-1.0,
                hand_l=(-9.5, 4.0, -5.5), hand_r=(9.5, 4.0, -5.5),
                pole_l=(-0.72, -0.25, -0.64), pole_r=(0.72, -0.25, -0.64),
            ),
            # Horizontal torpedo drive: shoulder rockets forward into opponent's midsection!
            StrikeKeyframe(
                u=0.34, ease="smooth",
                com_dx=-0.5, com_dy=5.5, com_dz=-4.2,
                pelvis_yaw=6.0, chest_yaw=10.0, torso_lean=42.0, torso_roll=-4.0, head_pitch=-18.0,
                rear_pivot=0.80, lead_step_y=4.8, lead_step_z=1.2,
                sh_protract_l=1.5, sh_protract_r=2.8,
                hand_l=(-8.0, 15.5, -5.0), hand_r=(7.5, 18.0, -5.2),
                aim_r=0.75,
                pole_l=(-0.68, 0.12, -0.72), pole_r=(0.68, 0.14, -0.72),
            ),
            # Impact contact (u=0.405): full shoulder collision + both arms wrapping hard around waist!
            StrikeKeyframe(
                u=0.405, ease="snap",
                com_dx=-0.8, com_dy=7.8, com_dz=-3.8,
                pelvis_yaw=12.0, chest_yaw=16.0, torso_lean=46.0, torso_roll=-6.0, head_pitch=-20.0,
                rear_pivot=1.0, lead_step_y=6.2, lead_step_z=0.6,
                sh_protract_l=2.6, sh_protract_r=3.2,
                hand_l=(-3.5, 22.0, -4.5), hand_r=(3.0, 23.0, -4.5),
                aim_r=1.0,
                pole_l=(-0.58, 0.22, -0.78), pole_r=(0.58, 0.22, -0.78),
            ),
            # Follow-through drive
            StrikeKeyframe(
                u=0.60, ease="ease_out",
                com_dx=-0.5, com_dy=6.4, com_dz=-3.0,
                pelvis_yaw=10.0, chest_yaw=12.0, torso_lean=34.0, torso_roll=-4.0, head_pitch=-12.0,
                rear_pivot=0.85, lead_step_y=4.8, lead_step_z=0.2,
                sh_protract_l=1.5, sh_protract_r=2.0,
                hand_l=(-4.0, 16.0, -4.0), hand_r=(4.0, 16.5, -4.0),
                aim_r=0.45,
                pole_l=(-0.54, 0.10, -0.83), pole_r=(0.54, 0.10, -0.83),
            ),
            # Recovery back up to stance
            StrikeKeyframe(
                u=0.82, ease="recoil",
                com_dx=-0.2, com_dy=2.2, com_dz=-1.0,
                pelvis_yaw=3.0, chest_yaw=4.0, torso_lean=10.0, torso_roll=-1.0, head_pitch=-2.0,
                rear_pivot=0.25, lead_step_y=1.6, lead_step_z=0.0,
                hand_l=(-1.8, 8.2, -2.2), hand_r=(1.8, 7.6, -2.5),
                pole_l=_GUARD_PL, pole_r=_GUARD_PR,
            ),
            _kf_guard(1.00, "smooth"),
        ),
    ),
}

# Master strike registry — 6 foundational + 12 expanded + 5 running = 23 individually configurable strikes!
STRIKE_LIBRARY: Dict[str, StrikeDef] = {**FOUNDATIONAL_STRIKES, **EXPANDED_STRIKES, **RUNNING_STRIKES}

# Ordered lists for UI, test environments & verification
FOUNDATIONAL_ORDER: Tuple[str, ...] = (
    "jab", "straight_punch", "right_hook", "front_kick", "low_kick", "forearm_smash",
)
STANDARD_18_ORDER: Tuple[str, ...] = (
    # Punches & Upper-Body Strikes (10)
    "jab", "straight_punch", "left_hook", "right_hook", "uppercut",
    "forearm_smash", "backhand_chop", "open_hand_slap", "overhead_club", "body_punch",
    # Kicks & Lower-Body Strikes (8)
    "front_kick", "low_kick", "side_kick", "roundhouse_kick",
    "big_boot", "superkick", "knee_lift", "standing_stomp",
)
RUNNING_ORDER: Tuple[str, ...] = (
    "running_lariat", "running_big_boot", "flying_forearm", "dropkick", "running_spear",
)
FULL_LIBRARY_ORDER: Tuple[str, ...] = STANDARD_18_ORDER + RUNNING_ORDER


def get_strike(move_id: str) -> StrikeDef:
    return STRIKE_LIBRARY.get(move_id, STRIKE_LIBRARY["straight_punch"])


# ---------------------------------------------------------------------------
# Biomechanical Opponent Hit Reactions (Phase 7 foundation, built cleanly here)
# ---------------------------------------------------------------------------

def evaluate_hit_reaction(
    reaction_kind: str,
    u: float,
    base: dict,
    base_feet: dict,
    hit_side: float = -1.0,
    intensity: float = 1.0,
    rig_height: float = REF_HEIGHT_IN,
):
    """Evaluate physically believable opponent hit reaction with grounded/stepping feet and zero flailing.

    reaction_kind:
      - "head_light"   : crisp chin snap & slight shoulder recoil (jab / slap)
      - "head_medium"  : sharp head turn, torso rock back, rear stagger step (straight punch / body recovery)
      - "head_heavy"   : big head & shoulder torque, torso recoil, heavy stagger step (hook / forearm / superkick / big boot)
      - "head_snap_up" : chin snaps vertically upward & back (uppercut)
      - "body_fold"    : doubles over clutching midsection, hips pull back, knees flex (front kick / body punch / knee lift)
      - "chest_chop"   : chest arches back, one hand flies to chest, face winces (backhand chop)
      - "low_buck"     : lead knee buckles inward & drops, brief stagger recovery (low kick)
      - "club_crunch"  : shoulders/head driven downward by overhead club, knees buckle then straighten
      - "guard_light" / "guard_heavy": high guard absorbs impact, forearms jolt back, knees brace

    Returns `(joints, hands, feet)`.
    """
    sc = max(0.80, min(1.22, float(rig_height) / REF_HEIGHT_IN))
    u = max(0.0, min(1.0, float(u)))
    s = max(0.5, min(1.5, float(intensity)))
    sgn = 1.0 if hit_side >= 0.0 else -1.0

    # Envelope: fast snap into peak recoil (u=0.0..0.18), brief sell (0.18..0.46), controlled recovery (0.46..1.0)
    if u < 0.18:
        env = ease_curve(u / 0.18, "snap")
        stag = ease_curve(u / 0.28, "ease_out")
    elif u < 0.46:
        t_mid = (u - 0.18) / 0.28
        env = 1.0 - 0.18 * ease_curve(t_mid, "smooth")
        stag = 0.65 + 0.35 * ease_curve(t_mid, "ease_out")
    else:
        t_rec = (u - 0.46) / 0.54
        env = 0.82 * (1.0 - ease_curve(t_rec, "smooth"))
        stag = 1.0 - ease_curve(t_rec, "smooth")

    j = {n: list(v) for n, v in base.items()}
    aL0, tL0 = _v(base_feet["L"][0]), _v(base_feet["L"][1])
    aR0, tR0 = _v(base_feet["R"][0]), _v(base_feet["R"][1])
    aL, tL = aL0.copy(), tL0.copy()
    aR, tR = aR0.copy(), tR0.copy()
    pole_l_leg = None
    pole_r_leg = None

    com = np.zeros(3, dtype=np.float64)
    pel_yaw = 0.0
    ch_yaw = 0.0
    lean = 0.0
    roll = 0.0
    head_pitch = 0.0
    head_yaw = 0.0

    hl_off = np.array(_GUARD_HL, dtype=np.float64)
    hr_off = np.array(_GUARD_HR, dtype=np.float64)
    pl = np.array(_GUARD_PL, dtype=np.float64)
    pr = np.array(_GUARD_PR, dtype=np.float64)

    if reaction_kind in ("head_light", "head_medium", "head_heavy", "head_snap_up"):
        mag = {"head_light": 0.55, "head_medium": 0.90, "head_heavy": 1.25, "head_snap_up": 1.15}[reaction_kind] * s
        if reaction_kind == "head_snap_up":
            lean = -16.0 * mag * env
            head_pitch = -30.0 * mag * env
            ch_yaw = 10.0 * sgn * mag * env
            pel_yaw = 4.0 * sgn * mag * env
            com = np.array((0.0, -2.5 * mag * env, 0.8 * mag * env)) * sc
        else:
            lean = -11.5 * mag * env
            head_pitch = -18.0 * mag * env
            head_yaw = 24.0 * sgn * mag * env
            ch_yaw = 20.0 * sgn * mag * env
            pel_yaw = 8.0 * sgn * mag * env
            roll = 4.5 * sgn * mag * env
            com = np.array((1.0 * sgn * mag * env, -3.2 * mag * env, -0.6 * mag * env)) * sc
        # Controlled defensive arm flinch (stays compact in front of torso — NEVER windmill flailing!)
        hl_off = _lerp(_GUARD_HL, (-4.2, 8.8, -5.2), min(1.0, env * mag * 0.75))
        hr_off = _lerp(_GUARD_HR, (4.2, 7.2, -5.8), min(1.0, env * mag * 0.75))
        # Rear foot takes a subtle stabilizing stagger step back on medium/heavy blows
        if mag > 0.7:
            step_back = -4.2 * min(1.3, mag) * stag * sc
            lift = 1.4 * math.sin(math.pi * min(1.0, u / 0.42)) * sc if u < 0.42 else 0.0
            aR = aR0 + np.array((0.6 * sgn * stag * sc, step_back, lift))
            tR = tR0 + np.array((0.6 * sgn * stag * sc, step_back, lift))

    elif reaction_kind == "body_fold":
        mag = 1.0 * s
        lean = 30.0 * mag * env
        head_pitch = 16.0 * mag * env
        ch_yaw = 8.0 * sgn * mag * env
        com = np.array((0.0, -4.6 * mag * env, -3.2 * mag * env)) * sc
        # Hands tuck tightly against solar plexus / stomach (not hanging forward toward attacker!)
        hl_off = _lerp(_GUARD_HL, (2.6, 4.4, -12.8), min(1.0, env * 0.95))
        hr_off = _lerp(_GUARD_HR, (-2.6, 4.4, -12.8), min(1.0, env * 0.95))
        pl = np.array((-0.65, 0.25, -0.72))
        pr = np.array((0.65, 0.25, -0.72))
        step_back = -3.8 * stag * sc
        lift = 1.2 * math.sin(math.pi * min(1.0, u / 0.38)) * sc if u < 0.38 else 0.0
        aR = aR0 + np.array((0.0, step_back, lift))
        tR = tR0 + np.array((0.0, step_back, lift))

    elif reaction_kind == "chest_chop":
        mag = 1.05 * s
        lean = -16.0 * mag * env
        head_pitch = -22.0 * mag * env
        ch_yaw = 22.0 * sgn * mag * env
        pel_yaw = 8.0 * sgn * mag * env
        com = np.array((0.8 * sgn * env, -3.0 * env, -0.5 * env)) * sc
        # Right hand clutches the stinging chest; left arm braces out slightly
        hr_off = _lerp(_GUARD_HR, (-3.2, 5.2, -5.8), min(1.0, env * 0.95))
        hl_off = _lerp(_GUARD_HL, (-5.6, 6.2, -3.2), min(1.0, env * 0.85))
        step_back = -3.2 * stag * sc
        aR = aR0 + np.array((0.0, step_back, 0.0))
        tR = tR0 + np.array((0.0, step_back, 0.0))

    elif reaction_kind == "low_buck":
        mag = 1.0 * s
        # Lead leg (L) buckles inward/drops briefly from thigh kick; torso dips and pitches slightly forward
        lean = 11.0 * mag * env
        roll = -8.0 * mag * env
        pel_yaw = -16.0 * mag * env
        ch_yaw = -8.0 * mag * env
        head_pitch = 9.0 * mag * env
        com = np.array((-2.2 * mag * env, -1.5 * mag * env, -3.5 * mag * env)) * sc
        # Lead foot lifts slightly off outer edge & drags in briefly as thigh gets swept
        buck_lift = 2.6 * env * sc
        aL = aL0 + np.array((2.8 * env * sc, -1.6 * env * sc, buck_lift))
        tL = tL0 + np.array((2.8 * env * sc, -1.6 * env * sc, buck_lift * 0.5))
        pole_l_leg = np.array((0.35, 0.88, 0.25))
        hl_off = _lerp(_GUARD_HL, (-3.4, 5.4, -3.8), min(1.0, env * 0.85))
        hr_off = _lerp(_GUARD_HR, (3.4, 4.8, -4.2), min(1.0, env * 0.85))

    elif reaction_kind == "club_crunch":
        mag = 1.15 * s
        lean = 22.0 * mag * env
        head_pitch = 20.0 * mag * env
        com = np.array((0.0, -1.5 * env, -4.8 * mag * env)) * sc
        hl_off = _lerp(_GUARD_HL, (-3.8, 9.2, -9.0), min(1.0, env * 0.85))
        hr_off = _lerp(_GUARD_HR, (3.8, 9.2, -9.0), min(1.0, env * 0.85))

    elif reaction_kind in ("guard_light", "guard_heavy"):
        mag = 0.65 if reaction_kind == "guard_light" else 1.15
        lean = 4.0 - 9.0 * mag * env
        com = np.array((0.0, -2.2 * mag * env, -1.8 * sc)) * sc
        # High tight shell guard absorbs blow
        hl_off = np.array((-1.8, 8.8 - 2.0 * mag * env, -2.2))
        hr_off = np.array((1.8, 8.4 - 2.0 * mag * env, -2.4))
        pl = np.array((-0.22, 0.55, -0.80))
        pr = np.array((0.22, 0.55, -0.80))

    _add_joints(j, UPPER + HIPS, com)
    _add_joints(j, ("knL", "knR"), com * 0.45)
    pelvis = _v(j["pelvis"])
    _twist_joints(j, ("hipL", "hipR"), pelvis, math.radians(pel_yaw))
    _twist_joints(j, ("belly",), pelvis, math.radians(pel_yaw + (ch_yaw - pel_yaw) * 0.45))
    _twist_joints(j, UPPER, pelvis, math.radians(ch_yaw))
    if abs(lean) > 1e-4:
        _pitch_about(j, UPPER, pelvis, math.radians(lean))
    if abs(roll) > 1e-4:
        _roll_joints(j, UPPER, pelvis, math.radians(roll))
    neck_p = _v(j["neck"])
    if abs(head_yaw) > 1e-4:
        _twist_joints(j, ("head",), neck_p, math.radians(head_yaw))
    if abs(head_pitch) > 1e-4:
        _pitch_about(j, ("head",), neck_p, math.radians(head_pitch))

    hands = {}
    for side, off, pole in (("L", hl_off, pl), ("R", hr_off, pr)):
        sh = _v(j["sh" + side])
        w_pt = sh + _rot_z(off * sc, math.radians(ch_yaw) * 0.7)
        p_dir = _unit(_rot_z(pole, math.radians(ch_yaw) * 0.5))
        j["ha" + side] = list(w_pt)
        j["el" + side] = list(0.5 * (sh + w_pt) + p_dir * (5.0 * sc))
        hands[side] = (w_pt, p_dir)

    feet = {
        "L": (aL, tL, pole_l_leg),
        "R": (aR, tR, pole_r_leg),
    }
    return j, hands, feet
