"""60 FPS Articulated HD Painterly Fire Pro Skeletal Renderer.

Combines each Legend's REAL high-res painted Fire Pro head with 2x-supersampled,
comic-inked painterly muscular body parts at crisp native 1:1 HD resolution —
delivering realistic painted Fire Pro graphics with true 60 FPS fluid video game motion!
"""

from __future__ import annotations

import math
from dataclasses import dataclass
import pygame

from hd_parts import blit_rotated_part, get_hd_rig

HD_CANVAS = 320
HD_ANCHOR_X = HD_CANVAS // 2   # 160
HD_ANCHOR_Y = 258              # Ground mat contact Y inside native HD canvas


@dataclass
class Pose:
    """Character-local skeletal pose (defined facing right; mirrored cleanly for facing left).

    Angle convention (degrees, counter-clockwise from straight down):
       0   = straight down  (0, +1)
      +90  = straight right (+1, 0)  [forward when facing R]
      180  = straight up    (0, -1)
      -90  = straight left  (-1, 0)  [backward when facing R]
    body_angle:
        0  = standing upright
      +90  = lying flat on back (head left, feet right, chest facing up)
      -90  = diving forward / lying face-down (head right, feet left, chest down)
      180  = completely upside-down (head down, feet straight up)
    """

    root_dx: float = 0.0
    root_dy: float = -41.0
    body_angle: float = 0.0
    torso_bend: float = 10.0
    shoulder_twist: float = 0.12
    head_tilt: float = -4.0

    # Front leg (near camera)
    f_hip: float = 22.0
    f_knee: float = -24.0
    f_ankle: float = 2.0

    # Back leg (far side)
    b_hip: float = -22.0
    b_knee: float = -16.0
    b_ankle: float = 38.0

    # Front arm (near camera)
    f_shldr: float = 18.0
    f_elbow: float = 84.0

    # Back arm (far side)
    b_shldr: float = 50.0
    b_elbow: float = 62.0

    expr: str = "neutral"  # 'neutral', 'fierce', 'grit', 'pain', 'shout', 'ko'
    f_hand_open: bool = False
    b_hand_open: bool = False
    chair_angle: float | None = None

    def copy(self) -> "Pose":
        return Pose(
            self.root_dx, self.root_dy, self.body_angle, self.torso_bend,
            self.shoulder_twist, self.head_tilt,
            self.f_hip, self.f_knee, self.f_ankle,
            self.b_hip, self.b_knee, self.b_ankle,
            self.f_shldr, self.f_elbow, self.b_shldr, self.b_elbow,
            self.expr, self.f_hand_open, self.b_hand_open, self.chair_angle,
        )


def _lerp_angle(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def lerp_pose(a: Pose, b: Pose, t: float, ease: bool = False) -> Pose:
    u = smoothstep(t) if ease else max(0.0, min(1.0, t))
    ch = b.chair_angle if u >= 0.5 else a.chair_angle
    if a.chair_angle is not None and b.chair_angle is not None:
        ch = _lerp_angle(a.chair_angle, b.chair_angle, u)
    return Pose(
        root_dx=a.root_dx + (b.root_dx - a.root_dx) * u,
        root_dy=a.root_dy + (b.root_dy - a.root_dy) * u,
        body_angle=_lerp_angle(a.body_angle, b.body_angle, u),
        torso_bend=_lerp_angle(a.torso_bend, b.torso_bend, u),
        shoulder_twist=a.shoulder_twist + (b.shoulder_twist - a.shoulder_twist) * u,
        head_tilt=_lerp_angle(a.head_tilt, b.head_tilt, u),
        f_hip=_lerp_angle(a.f_hip, b.f_hip, u),
        f_knee=_lerp_angle(a.f_knee, b.f_knee, u),
        f_ankle=_lerp_angle(a.f_ankle, b.f_ankle, u),
        b_hip=_lerp_angle(a.b_hip, b.b_hip, u),
        b_knee=_lerp_angle(a.b_knee, b.b_knee, u),
        b_ankle=_lerp_angle(a.b_ankle, b.b_ankle, u),
        f_shldr=_lerp_angle(a.f_shldr, b.f_shldr, u),
        f_elbow=_lerp_angle(a.f_elbow, b.f_elbow, u),
        b_shldr=_lerp_angle(a.b_shldr, b.b_shldr, u),
        b_elbow=_lerp_angle(a.b_elbow, b.b_elbow, u),
        expr=b.expr if u >= 0.45 else a.expr,
        f_hand_open=b.f_hand_open if u >= 0.45 else a.f_hand_open,
        b_hand_open=b.b_hand_open if u >= 0.45 else a.b_hand_open,
        chair_angle=ch,
    )


def _dir_vec(deg: float) -> tuple[float, float]:
    rad = math.radians(deg)
    return math.sin(rad), math.cos(rad)


def _compute_hd_joints(pose: Pose, scale: float, bulk: float) -> dict:
    """Forward kinematics in crisp native 1:1 HD screen-pixel coordinates."""
    pelvis = (HD_ANCHOR_X + pose.root_dx * 2.0 * scale, HD_ANCHOR_Y + pose.root_dy * 2.0 * scale)
    torso_ang = pose.body_angle - pose.torso_bend

    ux, uy = _dir_vec(torso_ang + 180.0)
    rx, ry = _dir_vec(torso_ang + 90.0)

    torso_len = 45.0 * scale
    chest = (pelvis[0] + ux * torso_len, pelvis[1] + uy * torso_len)
    neck = (chest[0] + ux * 3.8 * scale + rx * 2.5 * scale, chest[1] + uy * 3.8 * scale + ry * 2.5 * scale)

    tw = pose.shoulder_twist * 13.0 * bulk * scale
    f_shldr = (chest[0] - rx * (9.5 * bulk * scale - tw), chest[1] - ry * (9.5 * bulk * scale - tw))
    b_shldr = (chest[0] + rx * (12.0 * bulk * scale - tw * 0.65), chest[1] + ry * (12.0 * bulk * scale - tw * 0.65))

    ua_len = 28.0 * scale
    fa_len = 26.5 * scale
    fa1 = pose.body_angle + pose.f_shldr
    f_el = (f_shldr[0] + _dir_vec(fa1)[0] * ua_len, f_shldr[1] + _dir_vec(fa1)[1] * ua_len)
    fa2 = fa1 + pose.f_elbow
    f_hd = (f_el[0] + _dir_vec(fa2)[0] * fa_len, f_el[1] + _dir_vec(fa2)[1] * fa_len)

    ba1 = pose.body_angle + pose.b_shldr
    b_el = (b_shldr[0] + _dir_vec(ba1)[0] * ua_len, b_shldr[1] + _dir_vec(ba1)[1] * ua_len)
    ba2 = ba1 + pose.b_elbow
    b_hd = (b_el[0] + _dir_vec(ba2)[0] * fa_len, b_el[1] + _dir_vec(ba2)[1] * fa_len)

    th_len = 38.5 * scale
    f_hip_p = (pelvis[0] + rx * 5.0 * scale, pelvis[1] + ry * 5.0 * scale)
    b_hip_p = (pelvis[0] - rx * 5.5 * scale, pelvis[1] - ry * 5.5 * scale)

    fl1 = pose.body_angle + pose.f_hip
    f_kn = (f_hip_p[0] + _dir_vec(fl1)[0] * th_len, f_hip_p[1] + _dir_vec(fl1)[1] * th_len)
    fl2 = fl1 + pose.f_knee

    bl1 = pose.body_angle + pose.b_hip
    b_kn = (b_hip_p[0] + _dir_vec(bl1)[0] * th_len, b_hip_p[1] + _dir_vec(bl1)[1] * th_len)
    bl2 = bl1 + pose.b_knee

    return {
        "pelvis": pelvis, "chest": chest, "neck": neck,
        "f_shldr": f_shldr, "f_elbow": f_el, "f_hand": f_hd,
        "b_shldr": b_shldr, "b_elbow": b_el, "b_hand": b_hd,
        "f_hip": f_hip_p, "f_knee": f_kn,
        "b_hip": b_hip_p, "b_knee": b_kn,
        "torso_ang": torso_ang,
        "head_ang": torso_ang - pose.head_tilt,
        "fa1": fa1, "fa2": fa2,
        "ba1": ba1, "ba2": ba2,
        "fl1": fl1, "fl2": fl2,
        "bl1": bl1, "bl2": bl2,
    }


_HD_SCRATCH: pygame.Surface | None = None


def _get_scratch() -> pygame.Surface:
    global _HD_SCRATCH
    if _HD_SCRATCH is None:
        _HD_SCRATCH = pygame.Surface((HD_CANVAS, HD_CANVAS), pygame.SRCALPHA)
    return _HD_SCRATCH


def render_wrestler_sprite(
    roster_id: str,
    pose: Pose,
    facing: str = "R",
    vel: tuple[float, float] = (0.0, 0.0),
    hit_flash: bool = False,
    scale_override: float = 1.0,
) -> tuple[pygame.Surface, int, int]:
    """Assemble and render a realistic HD painted Fire Pro wrestler at crisp 1:1 native resolution!"""
    rig = get_hd_rig(roster_id)
    j = _compute_hd_joints(pose, rig.scale, rig.bulk)

    surf = _get_scratch()
    surf.fill((0, 0, 0, 0))

    # 1. Back Arm (far side, shaded deeper for 2.5D depth)
    farm_b, farm_b_piv = rig.farm_b_open if pose.b_hand_open else rig.farm_b
    blit_rotated_part(surf, rig.uarm_b[0], rig.uarm_b[1], j["b_shldr"], j["ba1"])
    blit_rotated_part(surf, farm_b, farm_b_piv, j["b_elbow"], j["ba2"])

    # 2. Back Leg (far side thigh -> calf+laced boot)
    blit_rotated_part(surf, rig.thigh_b[0], rig.thigh_b[1], j["b_hip"], j["bl1"])
    blit_rotated_part(surf, rig.calf_b[0], rig.calf_b[1], j["b_knee"], j["bl2"])

    # 3. Sculpted HD Painterly Torso (pecs, abs, traps, singlet/trunks/kilt/emblem)
    blit_rotated_part(surf, rig.torso[0], rig.torso[1], j["pelvis"], j["torso_ang"])

    # 4. REAL High-Res Painted Fire Pro Head (switches automatically to Pain/Hit expression!)
    use_pain = pose.expr in ("pain", "ko")
    head_s = rig.head_pain if use_pain else rig.head_normal
    head_p = rig.head_pain_piv if use_pain else rig.head_norm_piv
    blit_rotated_part(surf, head_s, head_p, j["neck"], j["head_ang"])

    # 5. Front Leg (near side thigh -> calf+kneepad/knee braces+laced boot)
    blit_rotated_part(surf, rig.thigh_f[0], rig.thigh_f[1], j["f_hip"], j["fl1"])
    blit_rotated_part(surf, rig.calf_f[0], rig.calf_f[1], j["f_knee"], j["fl2"])

    # 6. Optional Folded Steel Chair gripped directly in the animated hand!
    if pose.chair_angle is not None:
        blit_rotated_part(surf, rig.chair[0], rig.chair[1], j["f_hand"], pose.body_angle + pose.chair_angle)

    # 7. Front Arm (near side bicep + forearm + wrist tape + fist/open grapple hand)
    farm_f, farm_f_piv = rig.farm_f_open if pose.f_hand_open else rig.farm_f
    blit_rotated_part(surf, rig.uarm_f[0], rig.uarm_f[1], j["f_shldr"], j["fa1"])
    blit_rotated_part(surf, farm_f, farm_f_piv, j["f_elbow"], j["fa2"])

    # Tightly crop occupied bounding box
    bbox = surf.get_bounding_rect(min_alpha=12)
    if bbox.w <= 0 or bbox.h <= 0:
        empty = pygame.Surface((4, 4), pygame.SRCALPHA)
        return empty, 2, 2

    cropped = surf.subsurface(bbox).copy()
    if hit_flash:
        cropped.fill((95, 82, 58, 0), special_flags=pygame.BLEND_RGB_ADD)

    ax = HD_ANCHOR_X - bbox.x
    ay = HD_ANCHOR_Y - bbox.y

    if facing == "L":
        cropped = pygame.transform.flip(cropped, True, False)
        ax = bbox.w - ax

    if abs(scale_override - 1.0) > 0.01:
        nw = max(2, int(round(cropped.get_width() * scale_override)))
        nh = max(2, int(round(cropped.get_height() * scale_override)))
        cropped = pygame.transform.smoothscale(cropped, (nw, nh))
        ax = int(round(ax * scale_override))
        ay = int(round(ay * scale_override))

    return cropped, int(round(ax)), int(round(ay))
