"""3D Ring-Rope Detection & Physical Clearance Solver for 3D Exhibition.

Detects when a wrestler's 3D skeleton approaches or crosses any of the 4 ring-rope planes
(x = +/-120 in, y = +/-120 in) and enforces physical rope parting + clearance-safe body
choreography so wrestlers never simply walk through the ropes:

  - 'between_mid_bot': Hands grip and lift the middle rope UP while pressing the bottom rope
    DOWN, lifting the lead/trailing boots over the bottom rope and ducking torso/head cleanly
    through the parted window.
  - 'under_bot': Athletic low slide/dive underneath a lifted bottom rope (Ultimate Warrior).
  - Real geometric penetration audit (`detect_rope_penetrations`) verifies every major body
    segment (head, torso, thighs, shins) against the live deformed 3D rope polylines.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np

from render3d import poses as P, ring_spec as RS


ROPE_APPROACH_ZONE_IN: float = 28.0     # distance from rope plane where detection activates
CLEARANCE_MARGIN_IN: float = 5.2        # minimum vertical clearance kept from parted strands

# Body segments audited for illegal rope slicing (hands/forearms excluded: they intentionally grip ropes)
AUDIT_BONES: Tuple[Tuple[str, str], ...] = (
    ("pelvis", "belly"),
    ("belly", "chest"),
    ("chest", "neck"),
    ("neck", "head"),
    ("hipL", "knL"),
    ("knL", "anL"),
    ("hipR", "knR"),
    ("knR", "anR"),
)


@dataclass(frozen=True)
class RopeProximity:
    side: int                   # 0: -y, 1: +x, 2: +y, 3: -x
    along: float                # 0..1 along that side
    signed_dist: float          # + outside ring, - inside ring (inches)
    abs_dist: float             # unsigned distance to rope plane (inches)
    strand_z_world: Tuple[float, float, float]   # live world Z of bottom, middle, top strands
    strand_z_mat: Tuple[float, float, float]     # live mat-relative Z of bottom, middle, top strands


@dataclass(frozen=True)
class RopePenetration:
    side: int
    strand_k: int
    bone: str
    dist_in: float
    strand_z: float
    bone_z: float


def _smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, float(t)))
    return t * t * (3.0 - 2.0 * t)


def detect_rope_proximity(x: float, y: float, ropes=None) -> RopeProximity:
    """Detect nearest rope side, signed distance (+ outside, - inside), and live strand heights."""
    H = float(RS.RING_HALF)
    F = float(RS.MAT_H)
    if ropes is not None:
        side, along, adist = ropes.side_of(x, y)
        sdist = ropes.signed_dist(side, x, y)
        zs_w = tuple(ropes.strand_height_at(side, k, along) for k in range(len(RS.ROPE_HEIGHTS)))
    else:
        cands = [
            (abs(H + y), 0, (x + H) / (2.0 * H), -(y + H)),
            (abs(H - x), 1, (y + H) / (2.0 * H), x - H),
            (abs(H - y), 2, (H - x) / (2.0 * H), y - H),
            (abs(H + x), 3, (H - y) / (2.0 * H), -(x + H)),
        ]
        adist, side, along, sdist = min(cands)
        along = min(1.0, max(0.0, along))
        sag = RS.ROPE_SAG * 4.0 * along * (1.0 - along)
        zs_w = tuple(F + rh - sag for rh in RS.ROPE_HEIGHTS)
    zs_m = tuple(z - F for z in zs_w)
    return RopeProximity(
        side=side,
        along=along,
        signed_dist=sdist,
        abs_dist=abs(sdist),
        strand_z_world=zs_w,
        strand_z_mat=zs_m,
    )


def _world_joints_from_figure(
    joints: dict,
    foot: Tuple[float, float, float],
    facing: float,
    scale: float = 1.0,
) -> Dict[str, np.ndarray]:
    """Transform figure-space joints (+y forward, z up) into 3D world space."""
    a = float(facing) - math.pi * 0.5
    c, s = math.cos(a), math.sin(a)
    fx, fy, fz = float(foot[0]), float(foot[1]), float(foot[2])
    out: Dict[str, np.ndarray] = {}
    for name, p in joints.items():
        px, py, pz = float(p[0]) * scale, float(p[1]) * scale, float(p[2]) * scale
        out[name] = np.array((fx + px * c - py * s, fy + px * s + py * c, fz + pz), dtype=float)
    return out


def _seg_dist_3d(p0: np.ndarray, p1: np.ndarray, q0: np.ndarray, q1: np.ndarray) -> Tuple[float, np.ndarray, np.ndarray]:
    """Closest distance and closest points between 3D segments p0-p1 and q0-q1."""
    u = p1 - p0
    v = q1 - q0
    w = p0 - q0
    a = float(np.dot(u, u))
    b = float(np.dot(u, v))
    c = float(np.dot(v, v))
    d = float(np.dot(u, w))
    e = float(np.dot(v, w))
    denom = a * c - b * b
    if denom < 1e-8:
        sc = 0.0
        tc = max(0.0, min(1.0, e / c)) if c > 1e-8 else 0.0
    else:
        sc = max(0.0, min(1.0, (b * e - c * d) / denom))
        tc = max(0.0, min(1.0, (a * e - b * d) / denom))
    # Re-project sc/tc for endpoint clamping accuracy
    c1 = p0 + sc * u
    # Closest point on q to c1
    tc = max(0.0, min(1.0, float(np.dot(c1 - q0, v)) / c)) if c > 1e-8 else 0.0
    c2 = q0 + tc * v
    sc = max(0.0, min(1.0, float(np.dot(c2 - p0, u)) / a)) if a > 1e-8 else 0.0
    c1 = p0 + sc * u
    return float(np.linalg.norm(c1 - c2)), c1, c2


def detect_rope_penetrations(
    world_joints: Dict[str, np.ndarray],
    ropes,
    *,
    body_radius: float = 3.0,
) -> List[RopePenetration]:
    """Audit a wrestler's 3D world-space skeleton against the live deformed 3D rope strands.

    Flags two classes of illegal rope walk-through:
      1. Direct segment collision: any audited bone passes within `body_radius` of a rope strand.
      2. Straddle slicing: a vertical torso/leg segment straddles the rope plane laterally while
         its vertical Z span brackets a rope strand (meaning the rope slices right through it).
    """
    if ropes is None or "pelvis" not in world_joints:
        return []
    pel = world_joints["pelvis"]
    prox = detect_rope_proximity(float(pel[0]), float(pel[1]), ropes)
    if prox.abs_dist > 34.0:
        return []

    side = prox.side
    nx, ny = ropes.normals[side]
    hits: List[RopePenetration] = []

    for k in range(len(RS.ROPE_HEIGHTS)):
        pts = ropes.strand_points(side, k)
        for a_name, b_name in AUDIT_BONES:
            if a_name not in world_joints or b_name not in world_joints:
                continue
            p0 = world_joints[a_name]
            p1 = world_joints[b_name]
            # Check closest segment distance against every sub-segment of the strand polyline
            best_d = 999.0
            best_bz = float(0.5 * (p0[2] + p1[2]))
            best_rz = prox.strand_z_world[k]
            for i in range(len(pts) - 1):
                q0, q1 = pts[i], pts[i + 1]
                # Quick AABB reject
                if max(p0[0], p1[0]) + body_radius + 4.0 < min(q0[0], q1[0]):
                    continue
                if min(p0[0], p1[0]) - body_radius - 4.0 > max(q0[0], q1[0]):
                    continue
                if max(p0[1], p1[1]) + body_radius + 4.0 < min(q0[1], q1[1]):
                    continue
                if min(p0[1], p1[1]) - body_radius - 4.0 > max(q0[1], q1[1]):
                    continue
                dist, cp_b, cp_r = _seg_dist_3d(p0, p1, q0, q1)
                if dist < best_d:
                    best_d = dist
                    best_bz = float(cp_b[2])
                    best_rz = float(cp_r[2])

            if best_d < body_radius:
                hits.append(RopePenetration(side, k, f"{a_name}-{b_name}", best_d, best_rz, best_bz))
                continue

            # Straddle check: bone endpoints on opposite sides of the live strand's lateral plane
            # while its Z span brackets the strand's Z height
            ref_pt = pts[min(len(pts) - 1, max(0, int(round(prox.along * (len(pts) - 1)))))]
            s0 = (p0[0] - ref_pt[0]) * nx + (p0[1] - ref_pt[1]) * ny
            s1 = (p1[0] - ref_pt[0]) * nx + (p1[1] - ref_pt[1]) * ny
            if s0 * s1 <= 0.0 and abs(s0 - s1) > 1e-4:
                t_cross = abs(s0) / (abs(s0) + abs(s1))
                z_cross = float(p0[2] + (p1[2] - p0[2]) * t_cross)
                if abs(z_cross - float(ref_pt[2])) < body_radius + 1.5:
                    hits.append(RopePenetration(side, k, f"{a_name}-{b_name}", 0.0, float(ref_pt[2]), z_cross))
    return hits


def _lerp_joints(a: dict, b: dict, k: float) -> dict:
    k = max(0.0, min(1.0, float(k)))
    return {n: [a[n][c] * (1.0 - k) + b[n][c] * k for c in range(3)] for n in a if n in b}


def _shift_joints(j: dict, dz: float = 0.0, dy: float = 0.0) -> dict:
    return {n: [v[0], v[1] + dy, v[2] + dz] for n, v in j.items()}


def solve_rope_crossing(
    foot: Tuple[float, float, float],
    facing: float,
    base_joints: dict,
    *,
    style: str = "between_top_mid",
    entering: bool = True,
    ropes=None,
    rig_height: float = 72.0,
) -> Tuple[dict, bool, float, Optional[dict]]:
    """Detect rope proximity, physically part the nearest rope strands, and produce a
    clearance-enforced 3D skeleton pose + hand-grip IK so the wrestler never walks
    through the ropes.

    Returns:
        (joints, active, part_amount, hands_override)
    """
    fx, fy, fz = float(foot[0]), float(foot[1]), float(foot[2])
    prox = detect_rope_proximity(fx, fy, ropes)
    if prox.abs_dist > ROPE_APPROACH_ZONE_IN:
        return base_joints, False, 0.0, None

    # Normalised crossing progress u in [0 .. 1]:
    #   entering:  sdist goes +28 -> -28  => u goes 0 -> 1 (0.5 right at the rope plane!)
    #   exiting:   sdist goes -28 -> +28  => u goes 0 -> 1
    zone = ROPE_APPROACH_ZONE_IN
    u = ((zone - prox.signed_dist) / (2.0 * zone)) if entering else ((zone + prox.signed_dist) / (2.0 * zone))
    u = max(0.0, min(1.0, u))

    # Smooth bell envelope peaking while torso is crossing the rope plane (u in [0.18 .. 0.84])
    if u < 0.22:
        part_amt = _smoothstep(u / 0.22)
    elif u > 0.82:
        part_amt = _smoothstep((1.0 - u) / 0.18)
    else:
        part_amt = 1.0

    # 1. Physically part the live rope strands!
    push_dir = -1.0 if entering else 1.0
    if ropes is not None and part_amt > 0.01:
        mat_zs = ropes.part(fx, fy, style=style, amount=part_amt, push_dir=push_dir, width=0.14)
        z_bot_mat = float(mat_zs[0])
        z_mid_mat = float(mat_zs[1])
        z_top_mat = float(mat_zs[2])
    else:
        if style == "between_top_mid":
            z_bot_mat = RS.ROPE_HEIGHTS[0] - 2.0 * part_amt
            z_mid_mat = RS.ROPE_HEIGHTS[1] - 8.5 * part_amt
            z_top_mat = RS.ROPE_HEIGHTS[2] + 16.5 * part_amt
        elif style == "under_bot":
            z_bot_mat = RS.ROPE_HEIGHTS[0] + 14.5 * part_amt
            z_mid_mat = RS.ROPE_HEIGHTS[1] + 4.5 * part_amt
            z_top_mat = RS.ROPE_HEIGHTS[2]
        else:
            z_bot_mat = RS.ROPE_HEIGHTS[0] - 9.5 * part_amt
            z_mid_mat = RS.ROPE_HEIGHTS[1] + 15.5 * part_amt
            z_top_mat = RS.ROPE_HEIGHTS[2] + 4.5 * part_amt

    # Convert mat-relative rope heights into this actor's foot-relative figure Z
    fig_scale = max(0.85, float(rig_height) / 72.0)
    z_bot_fig = (float(RS.MAT_H) + z_bot_mat - fz) / fig_scale
    z_mid_fig = (float(RS.MAT_H) + z_mid_mat - fz) / fig_scale
    z_top_fig = (float(RS.MAT_H) + z_top_mat - fz) / fig_scale

    if style == "under_bot":
        # Low athletic slide/dive cleanly underneath the lifted bottom rope
        slide = P.pose(
            lean=68.0,
            legs=((12.0, 26.0), (-14.0, 22.0)),
            arms=((145.0, 24.0, 18.0), (145.0, 24.0, 18.0)),
            stance_w=6.5,
            head_pitch=-38.0,
            ground=False,
        )
        slide = P.tilt(slide, 18.0, lift=0.0)
        low_z = min(v[2] for v in slide.values())
        slide = _shift_joints(slide, dz=4.5 - low_z)
        blend = math.sin(math.pi * u) ** 0.72
        j = _lerp_joints(base_joints, slide, blend)
        ceil_z = z_bot_fig - (CLEARANCE_MARGIN_IN + 1.5) / fig_scale
        if part_amt > 0.35:
            max_body_z = max(j[n][2] for n in ("pelvis", "belly", "chest", "neck", "head", "knL", "knR"))
            if max_body_z > ceil_z:
                drop = (max_body_z - ceil_z) * part_amt
                for n in j:
                    j[n] = [j[n][0], j[n][1], max(2.2, j[n][2] - drop)]
        return j, True, part_amt, None

    # Active window bounds:
    #   between_top_mid: step OVER 2nd (middle) rope (z_mid_fig ~ 25.5 in), duck UNDER lifted 3rd (top) rope (z_top_fig ~ 64.5 in)
    #   between_mid_bot: step OVER 1st (bottom) rope (z_bot_fig ~ 10.5 in), duck UNDER lifted 2nd (middle) rope (z_mid_fig ~ 49.5 in)
    is_top_mid = (style == "between_top_mid")
    z_low_fig = z_mid_fig if is_top_mid else z_bot_fig
    z_high_fig = z_top_fig if is_top_mid else z_mid_fig

    # Classic pro-wrestling lift-and-enter choreography:
    #   Beat 1 (u: 0.06 -> 0.44): Left hand lifts upper rope UP, right hand pushes lower rope DOWN,
    #                             lead (right) leg swings cleanly HIGH over the depressed lower rope!
    #   Beat 2 (u: 0.25 -> 0.65): Lead boot plants inside ring, natural athletic forward bow (no deep squat
    #                             for top/mid!) glides head & shoulders cleanly beneath the lifted upper rope.
    #   Beat 3 (u: 0.48 -> 0.88): Trailing (left) leg lifts cleanly OVER the lower rope onto the canvas,
    #                             hands release upper rope cleanly as wrestler stands tall inside the ring.
    lead_lift = math.sin(math.pi * max(0.0, min(1.0, (u - 0.06) / 0.44)))
    trail_lift = math.sin(math.pi * max(0.0, min(1.0, (u - 0.48) / 0.42)))
    duck_env = math.sin(math.pi * max(0.0, min(1.0, (u - 0.14) / 0.72))) ** 0.85

    if is_top_mid:
        # Standing tall and athletic! Only a crisp ~26 deg head/shoulder dip is needed under the 64.5 in top rope,
        # with a decisive high leg-step over the 25.5 in second rope!
        r_hip_p = 10.0 + 82.0 * lead_lift
        r_kn_b = 12.0 + 86.0 * lead_lift
        l_hip_p = 10.0 + 78.0 * trail_lift
        l_kn_b = 12.0 + 84.0 * trail_lift
        lean_deg = 26.0 * duck_env + 4.0
        squat_dz = -2.2 * duck_env
    else:
        r_hip_p = 14.0 + 68.0 * lead_lift
        r_kn_b = 18.0 + 76.0 * lead_lift
        l_hip_p = 12.0 + 64.0 * trail_lift
        l_kn_b = 16.0 + 74.0 * trail_lift
        lean_deg = 46.0 * duck_env + 6.0
        squat_dz = -6.5 * duck_env

    turn_tw = 18.0 * math.sin(math.pi * u)
    cross_pose = P.pose(
        lean=lean_deg,
        twist=turn_tw,
        legs=((l_hip_p, l_kn_b), (r_hip_p, r_kn_b)),
        arms=((142.0 if is_top_mid else 118.0, 28.0, 26.0), (54.0, 26.0, 32.0)),
        stance_w=9.5,
        head_pitch=-16.0 * duck_env,
        ground=True,
    )
    cross_pose = _shift_joints(cross_pose, dz=squat_dz)
    support_ank = "anL" if u < 0.48 else "anR"
    supp_drop = 3.0 - cross_pose[support_ank][2]
    cross_pose = _shift_joints(cross_pose, dz=supp_drop)

    blend_k = max(duck_env, lead_lift, trail_lift, part_amt * 0.78)
    j = _lerp_joints(base_joints, cross_pose, min(1.0, blend_k))

    # Hard geometric clearance enforcement against the LIVE parted rope heights!
    # 1) Upper body (head, neck, chest, shoulders) stays strictly BELOW the lifted upper rope:
    ceil_z = z_high_fig - CLEARANCE_MARGIN_IN / fig_scale
    if part_amt > 0.18:
        upper_names = ("head", "neck", "chest", "shL", "shR")
        peak_u = max(j[n][2] for n in upper_names)
        if peak_u > ceil_z:
            excess = (peak_u - ceil_z) * min(1.0, part_amt * 1.25)
            for n in ("head", "neck", "chest", "shL", "shR", "belly", "pelvis", "hipL", "hipR"):
                w_n = 1.0 if n in upper_names else 0.55
                j[n] = [j[n][0], j[n][1], max(z_low_fig + 4.0 / fig_scale, j[n][2] - excess * w_n)]

    # 2) Whichever leg is stepping across the rope plane lifts cleanly OVER the depressed lower rope
    #    with a natural bent-knee tuck (knee stays above ankle, never kicking straight out!)
    floor_clear_z = z_low_fig + (CLEARANCE_MARGIN_IN + 0.6) / fig_scale
    for lift_w, kn_n, an_n, to_n in (
        (lead_lift, "knR", "anR", "toR"),
        (trail_lift, "knL", "anL", "toL"),
    ):
        if lift_w > 0.22:
            k_l = min(1.0, lift_w * 1.35)
            if j[an_n][2] < floor_clear_z:
                dz_leg = (floor_clear_z - j[an_n][2]) * k_l
                j[an_n][2] += dz_leg
                j[to_n][2] = max(j[to_n][2] + dz_leg * 0.9, j[an_n][2] - 1.5)
                # Keep knee naturally above the lifted ankle (tucked step-over, not a straight kick)
                j[kn_n][2] = max(j[kn_n][2] + dz_leg * 0.85, j[an_n][2] + 5.5)
                # Tuck ankle slightly beneath knee along forward axis
                j[an_n][1] = j[an_n][1] * (1.0 - 0.35 * k_l) + (j[kn_n][1] - 2.0) * (0.35 * k_l)
                j[to_n][1] = j[an_n][1] + 4.0

    # 3) Pelvis/belly stay strictly ABOVE the depressed lower rope (with generous room in top/mid!)
    torso_floor_z = z_low_fig + (CLEARANCE_MARGIN_IN + 1.5) / fig_scale
    if part_amt > 0.25:
        for n in ("pelvis", "belly", "hipL", "hipR"):
            if j[n][2] < torso_floor_z:
                j[n][2] = torso_floor_z

    # 4) Exact Hand-to-Rope IK! Lock left hand onto the LIFTED upper rope (holding it up overhead)
    #    and right hand onto the DEPRESSED lower rope (Beat 1) -> shifting up to steady the upper rope!
    hands_ik: Optional[dict] = None
    grip_w = math.sin(math.pi * max(0.0, min(1.0, (u - 0.06) / 0.74)))
    if grip_w > 0.15:
        rope_y_fig = (prox.signed_dist if entering else -prox.signed_dist) / fig_scale
        # Left hand lifts the upper (3rd) rope UP overhead!
        l_raw = np.array((-11.0, max(-10.0, min(18.0, rope_y_fig)), z_high_fig), dtype=float)
        sh_l = np.asarray(j["shL"], dtype=float)
        d_l = l_raw - sh_l
        len_l = float(np.linalg.norm(d_l))
        if len_l > 23.5:
            l_raw = sh_l + d_l * (23.5 / len_l)
        j["haL"] = [j["haL"][c] * (1.0 - grip_w) + float(l_raw[c]) * grip_w for c in range(3)]
        j["elL"] = [
            j["shL"][0] * 0.45 + j["haL"][0] * 0.55 - 3.5 * grip_w,
            j["shL"][1] * 0.45 + j["haL"][1] * 0.55 + 2.0 * grip_w,
            j["shL"][2] * 0.45 + j["haL"][2] * 0.55 - 2.0 * grip_w,
        ]
        hands_ik = {"L": tuple(j["haL"])}

        # Right hand presses the lower (2nd) rope DOWN while stepping lead leg in, then steadies upper rope!
        low_w = max(0.0, min(1.0, (0.50 - u) / 0.22))
        r_z = z_low_fig * low_w + z_high_fig * (1.0 - low_w)
        r_raw = np.array((11.0, max(-10.0, min(18.0, rope_y_fig)), r_z), dtype=float)
        sh_r = np.asarray(j["shR"], dtype=float)
        d_r = r_raw - sh_r
        len_r = float(np.linalg.norm(d_r))
        if len_r > 23.5:
            r_raw = sh_r + d_r * (23.5 / len_r)
        j["haR"] = [j["haR"][c] * (1.0 - grip_w) + float(r_raw[c]) * grip_w for c in range(3)]
        j["elR"] = [
            j["shR"][0] * 0.45 + j["haR"][0] * 0.55 + 3.5 * grip_w,
            j["shR"][1] * 0.45 + j["haR"][1] * 0.55 + 2.0 * grip_w,
            j["shR"][2] * 0.45 + j["haR"][2] * 0.55 - 2.0 * grip_w,
        ]
        hands_ik["R"] = tuple(j["haR"])

    return j, True, part_amt, hands_ik
