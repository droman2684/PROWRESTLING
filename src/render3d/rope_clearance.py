"""Where a body is against the ring ropes: which side it is near (`RopeProximity`), and an audit of its
bones against the live strands (`detect_rope_penetrations`), used by the tests.

How a man goes through them is in ring_cross.py / rope_cross.py, and what pushes them in rope_contact.py (WRC45).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np

from render3d import ring_spec as RS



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
