"""Biomechanical Paired 3D Grappling Library, Surface-Socket IK Solver & Submission Engine.

Replaces rigid, scale-blind, non-IK paired choreography with a unified, data-driven
two-character kinematic system built natively for `render3d.live_rig.LiveRig`:

  1. Standing bent-over victims keep BOTH feet planted on the mat (upper-body hip hinge,
     never rotating straight legs into mid-air!).
  2. True Dual-Character Surface-Socket Hand IK: victim is posed first, real skinned 3D
     bone positions define anatomically grounded surface sockets (`collar`, `facelock`,
     `waist`, `cradle`, `powerbomb_lift`, `piledriver_lock`, `throat`, `wrist`, `ankles`,
     `sleeper`, `figure_four`) with smooth continuous blending (`0 -> 1`, zero 1-frame hand
     teleports) and anatomical elbow pole hints fed straight into `LiveRig._chain_ik()`.
  3. Height-adaptive separation & lift arcs (`(atk.height + vic.height) / 148.0`) so
     cruiserweight vs. powerhouse matchups (`owen` 70" vs `hogan` 79") never float or clip.
  4. Grounded attacker foot IK (`atk_feet`) during all standing lifts/carries/slams and
     exact skinned-mesh vertical floor clamping (`_mesh_min_z_world`) so landed bodies sit
     flush on `MAT_H` (zero hovering, zero mat penetration) with damped flat-back bounce.
  5. Complete library:
       - 12 Paired Grapple Throws: body_slam, vertical_suplex, ddt, powerbomb, piledriver,
         german_suplex, backbreaker, hip_toss, snapmare, arm_drag, spinebuster, chokeslam
       - 4 Live 3D Submission Holds: sharpshooter, sleeper_hold, boston_crab, figure_four
       - Upgraded Collar-and-Elbow Lock-Up (`evaluate_lockup_pair`) with anatomical poles.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import re
from typing import Dict, Optional, Tuple

import numpy as np

from render3d.fastmath import vlen

from render3d import footwork as FW, poses as P
from render3d.live_rig import LiveRig
from render3d import finisher_library as FL
from render3d import named_throws as NT
from render3d import head_paths as HP, key_beats as KB, move_body as MB

REF_HEIGHT_IN = 74.0
Vec3 = Tuple[float, float, float]


# ---------------------------------------------------------------------------
# Easing & math helpers
# ---------------------------------------------------------------------------

from render3d.strike_library import hermite, pchip_tangents


def ease_g(t: float, kind: str = "inout") -> float:
    t = max(0.0, min(1.0, float(t)))
    if kind == "lin":
        return t
    if kind == "in":
        # a driven fall: gathers speed, but the last frames no faster than ~1.65x the average (the old
        # cubic ended at 2.55x: a slam's final frame covered 14-28 in)
        return t * (0.35 + 0.65 * t)
    if kind == "out":
        u = 1.0 - t
        return 1.0 - u * u * (0.45 + 0.55 * u)
    if kind == "snap":
        u = 1.0 - t
        return 1.0 - u * u * u
    return t * t * (3.0 - 2.0 * t)


def _v(x) -> np.ndarray:
    return np.asarray(x, dtype=np.float64)


def _unit(v: np.ndarray, fallback=(0.0, 1.0, 0.0)) -> np.ndarray:
    n = vlen(v)
    if n < 1e-6:
        return np.asarray(fallback, dtype=np.float64)
    return v / n


def _lerp(a, b, t: float):
    return a + (b - a) * t


def _rot_fig_about_pelvis(j: dict, pitch_deg: float, roll_deg: float) -> dict:
    """Rotate a joint dict about its pelvis: +pitch tips head forward (+y), +roll tips head right (+x)."""
    if abs(pitch_deg) < 1e-4 and abs(roll_deg) < 1e-4:
        px, py, pz = j["pelvis"]
        return {n: (p[0] - px, p[1] - py, p[2] - pz) for n, p in j.items()}
    px, py, pz = j["pelvis"]
    a, b = math.radians(pitch_deg), math.radians(roll_deg)
    ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
    out = {}
    for n, (x, y, z) in j.items():
        x, y, z = x - px, y - py, z - pz
        y, z = y * ca + z * sa, -y * sa + z * ca
        x, z = x * cb + z * sb, -x * sb + z * cb
        out[n] = (x, y, z)
    return out


def _place_in_world(j_pel: dict, pelvis_rel: Vec3, origin_xf: Tuple[float, float, float, float], yaw_deg: float = 0.0):
    """Place pelvis-centred joints at `pelvis_rel` inside `origin_xf=(ox, oy, oz, ofacing)`.
    Returns `(wx, wy, oz, facing_rad, joints_with_pelvis_z)`."""
    ox, oy, oz, of = origin_xf
    a = of - math.pi / 2.0
    c, s = math.cos(a), math.sin(a)
    px, py, pz = pelvis_rel
    wx = ox + px * c - py * s
    wy = oy + px * s + py * c
    facing = of + math.radians(yaw_deg)
    jj = {n: (p[0], p[1], p[2] + pz) for n, p in j_pel.items()}
    return wx, wy, oz, facing, jj


def _bone_world_pos(rig: LiveRig, skin: np.ndarray, foot: Tuple[float, float, float], facing: float, name: str) -> np.ndarray:
    b = rig.idx[name]
    p_rest = (rig.A @ rig.rest[b])[:3, 3]
    p_fig = (skin[b] @ np.append(p_rest, 1.0))[:3]
    return FW._rot(facing) @ p_fig + np.asarray(foot, dtype=np.float64)


def _mesh_min_z_world(rig: LiveRig, skin: np.ndarray, foot: Tuple[float, float, float], facing: float) -> float:
    """Exact lowest skinned world-Z coordinate using `LiveRig`'s cached rest vertex subsample."""
    pos = getattr(rig, "pos", None)
    bi = getattr(rig, "bi", None)
    if pos is None or bi is None or len(pos) == 0:
        zs = [_bone_world_pos(rig, skin, foot, facing, bn)[2]
              for bn in ("Hips", "Spine2", "Head", "LeftFoot", "RightFoot", "LeftArm", "RightArm")]
        return min(zs)
    sub = getattr(rig, "_sub", slice(None, None, max(1, len(pos) // 400)))
    pts = pos[sub]
    b_idx = bi[sub, 0]
    S = skin[b_idx]  # (M, 4, 4)
    # Z component only: S[:, 2, :3] @ pts + S[:, 2, 3] (rotation about world Z preserves Z!)
    z_fig = np.einsum("mj,mj->m", S[:, 2, :3], pts) + S[:, 2, 3]
    return float(np.min(z_fig)) + float(foot[2])


SKIN_GRIP = True           # WRC6.5 switch (diagnostics)
HEAD_CLEAR = True          # WRC25.2 switch (diagnostics)
PULL_RATE = 350.0          # in per whole move: how fast the grip may pull his body in
PULL_PASSES = 5
HAND_SURFACE_IN = 1.2      # WRC6.5: wrist bone to palm skin: a gripping hand's bone sits this far off the body


def surface_world(rig: LiveRig, skin: np.ndarray, foot, facing: float, step: int = 6):
    """WRC6.5: skinned surface points and normals in world space (linear blend, every `step`-th vertex)."""
    key = ("_surf_idx", step)
    cache = rig.__dict__.setdefault("_surf_cache", {})
    if key not in cache:
        ix = np.arange(0, len(rig.pos), max(1, step))
        W = np.zeros((len(ix), len(skin)))                 # WRC30.4: each point's weight on every bone
        np.add.at(W, (np.arange(len(ix))[:, None], rig.bi[ix]), np.asarray(rig.bw[ix], dtype=np.float64))
        cache[key] = (np.asarray(rig.pos[ix], dtype=np.float64), np.asarray(rig.nrm[ix], dtype=np.float64), W)
    pts, nrm, W = cache[key]
    M = (W @ np.asarray(skin, dtype=np.float64)[:, :3, :].reshape(len(skin), 12)).reshape(-1, 3, 4)   # blended
    p_fig = np.einsum("mij,mj->mi", M[:, :3, :3], pts) + M[:, :3, 3]
    n_fig = np.einsum("mij,mj->mi", M[:, :3, :3], nrm)
    n_fig /= np.maximum(1e-9, np.linalg.norm(n_fig, axis=1))[:, None]
    R = FW._rot(facing)
    return p_fig @ R.T + np.asarray(foot, dtype=np.float64), n_fig @ R.T


GRIP_SOFT_IN = 0.6          # soft-min width: the grip point glides over the skin instead of hopping


GRIP_REPICK_IN = 5.0        # a held spot this far from the wanted one is let go of, for the new one
GRIP_MOVE_P_PER_IN = 0.003  # WRC25.1: ... and longer for a long way (13 in took 3 frames)
GRIP_MOVE_P = 0.025         # progress over which a hand slides to a new hold


SWAP_P = 0.08               # WRC25.1: progress over which two holding hands trade sides
HEAD_CLEAR_IN = 4.0         # WRC25.2: the lifter's head centre stays this far outside the other man's skin
HEAD_CLEAR_MAX_IN = 11.0    # ... by moving him at most this far
HEAD_UP_IN = 3.0            # the middle of the skull above the head bone


def _clear_of_head(rig: LiveRig, skin: np.ndarray, foot, facing: float, head_w: np.ndarray, fwd: np.ndarray,
                   stand_w: float) -> np.ndarray:
    """WRC25.2: how far to move the held man so the lifter's head is beside him, not inside him.

    He is moved along the skin's own outward direction where the head is, leaning to forward and up
    (where a carried man lies) when the head is so deep that no side is nearest."""
    pts, nrm = surface_world(rig, skin, foot, facing)
    off = np.zeros(3)
    lean = np.array((-0.8 * fwd[0], -0.8 * fwd[1], -0.35 * (1.0 - stand_w)))
    for _ in range(4):
        d = pts + off - head_w
        dist = np.linalg.norm(d, axis=1)
        d0 = float(dist.min())
        if d0 > HEAD_CLEAR_IN + 1.0:
            break
        w = np.exp(-(dist - d0) / 1.2)
        w /= w.sum()
        side = float(np.einsum("i,ij,ij->", w, d, nrm)) / max(1e-6, float(w @ dist))   # > 0: under the skin
        depth = d0 * (1.0 if side > 0.0 else -1.0)
        need = HEAD_CLEAR_IN + depth
        if need <= 0.05:
            break
        n = (w[:, None] * nrm).sum(axis=0)
        u_in = max(0.0, min(1.0, 0.5 + 0.25 * depth))
        n = n + lean * (0.3 + 0.5 * u_in)
        n[2] *= 1.0 - stand_w                    # a standing man's boots stay on the mat
        n = _unit(n, fallback=(-float(fwd[0]), -float(fwd[1]), 0.0))
        off = off - n * need
    k = float(np.linalg.norm(off))
    return off * (HEAD_CLEAR_MAX_IN / k) if k > HEAD_CLEAR_MAX_IN else off


def _tracked_grip(state: dict, side: str, want: np.ndarray, surf, p: float,
                  sh_w: Optional[np.ndarray] = None, reach: float = 1e9,
                  key_p: Optional[float] = None) -> np.ndarray:
    """The hand keeps hold of one skin vertex (it moves with the body, so it never hops). When the
    wanted spot drifts GRIP_REPICK_IN away, the hand slides to the new spot over GRIP_MOVE_P."""
    pts, nrm = surf
    tgt = pts + nrm * HAND_SURFACE_IN
    e = state.get(side)
    i_new = int(np.argmin(np.linalg.norm(tgt - want, axis=1)))
    last_p = state.get("_p")
    if e is None or last_p is None or abs(p - last_p) > 0.1:
        e = state[side] = {"idx": i_new, "from": None, "k": 1.0}
    else:
        if e["from"] is not None:
            gap = float(np.linalg.norm(tgt[e["idx"]] - tgt[e["from"]]))
            e["k"] = min(1.0, e["k"] + max(0.0, p - last_p) / max(GRIP_MOVE_P, min(e.get("room", 1.0), GRIP_MOVE_P_PER_IN * gap)))
            if e["k"] >= 1.0:
                e["from"] = None
        held = tgt[e["idx"]]
        out_of_reach = sh_w is not None and float(np.linalg.norm(held - sh_w)) > reach * 1.02
        # WRC28: a slide that cannot end by the next key pose waits for it, on the hold it has
        late = key_p is not None and 0.0 < key_p - p < 0.8 * GRIP_MOVE_P
        if e["from"] is None and ((float(np.linalg.norm(held - want)) > GRIP_REPICK_IN and not late) or out_of_reach):
            # (the hand has its hold by the next key pose)
            e.update({"from": e["idx"], "idx": i_new, "k": 0.0, "room": (key_p - p) if key_p is not None and key_p > p else 1.0})
    state["_p_next"] = p
    if e["from"] is not None:
        u = e["k"] * e["k"] * (3.0 - 2.0 * e["k"])
        return tgt[e["from"]] + (tgt[e["idx"]] - tgt[e["from"]]) * u
    return tgt[e["idx"]]


def _reachable_grip(sock_w: np.ndarray, sh_w: np.ndarray, reach: float, surf) -> Optional[np.ndarray]:
    """The point on the victim's skin (lifted off by HAND_SURFACE_IN) nearest the socket that the
    shoulder can reach. A soft minimum (out-of-reach skin costs 12x its excess) keeps it continuous
    from frame to frame: a hard nearest point hopped between vertices."""
    pts, nrm = surf
    tgt = pts + nrm * HAND_SURFACE_IN
    cost = np.linalg.norm(tgt - sock_w, axis=1) + 12.0 * np.maximum(0.0, np.linalg.norm(tgt - sh_w, axis=1) - reach)
    c0 = float(np.min(cost))
    near = cost < c0 + 6.0 * GRIP_SOFT_IN
    w = np.exp(-(cost[near] - c0) / GRIP_SOFT_IN)
    g = (tgt[near] * w[:, None]).sum(axis=0) / float(w.sum())
    return g


# ---------------------------------------------------------------------------
# Authored Biomechanical Base Poses (Feet STAY planted on standing/bent poses!)
# ---------------------------------------------------------------------------

def _mk_pose(**kw) -> dict:
    kw.setdefault("ground", True)
    return P.pose(**kw)


_POSES_FN = {
    # Attacker poses
    "atk_stance":   lambda: _mk_pose(lean=14, legs=((18, 28), (4, 22)), arms=((58, 26, 68, 0.4), (54, 26, 72, 0.4)), stance_w=9),
    "atk_squat":    lambda: _mk_pose(lean=26, legs=((46, 74), (32, 62)), arms=((68, 22, 54, 0.3), (68, 22, 54, 0.3)), stance_w=11),
    "atk_carry":    lambda: _mk_pose(lean=-10, legs=((14, 22), (-4, 14)), arms=((86, 22, 68, 0.3), (86, 22, 68, 0.3)), stance_w=10),
    "atk_overhead": lambda: _mk_pose(lean=-8, legs=((12, 18), (-4, 14)), arms=((158, 18, 14), (158, 18, 14)), stance_w=10),
    "atk_slam":     lambda: _mk_pose(lean=40, legs=((38, 62), (10, 38)), arms=((74, 20, 26), (74, 20, 26)), stance_w=11),
    "atk_kneel":    lambda: _mk_pose(lean=12, legs=((88, 92), (4, 92)), arms=((62, 24, 44), (62, 24, 44)), stance_w=8),
    "atk_sit":      lambda: _mk_pose(lean=8, legs=((86, 12), (86, 12)), arms=((48, 28, 34), (48, 28, 34)), stance_w=9),
    "atk_lying":    lambda: _mk_pose(lean=0, legs=((6, 12), (-2, 8)), arms=((38, 36, 30), (38, 36, 30)), stance_w=7),
    "atk_bridge":   lambda: _mk_pose(lean=-22, legs=((32, 82), (32, 82)), arms=((144, 20, 24), (144, 20, 24)), stance_w=9),
    "atk_turn":     lambda: _mk_pose(lean=18, legs=((26, 42), (8, 30)), arms=((78, 28, 56), (44, 28, 58)), stance_w=10, twist=38),
    # Batch 1 bespoke finisher poses (Hulk Hogan Atomic Leg Drop & Undertaker Tombstone Piledriver)
    "atk_big_boot":        lambda: _mk_pose(lean=-14, legs=((8, 12), (88, 6)), arms=((44, 48, 34), (44, 48, 34)), stance_w=8, twist=-14),
    "atk_sprint":          lambda: _mk_pose(lean=26, legs=((42, 64), (-26, 48)), arms=((62, 22, 86), (-22, 22, 74)), stance_w=8, twist=12),
    "atk_legdrop_air":     lambda: _mk_pose(lean=-14, legs=((38, 92), (94, 8)), arms=((72, 68, 22), (72, 68, 22)), stance_w=7, ground=False),
    "atk_legdrop_land":    lambda: _mk_pose(lean=-8, legs=((72, 86), (88, 10)), arms=((38, 52, 28), (38, 52, 28)), stance_w=8, ground=False),
    "atk_fistpump":        lambda: _mk_pose(lean=-4, legs=((16, 24), (-4, 16)), arms=((42, 26, 44), (162, 18, 18)), stance_w=10, twist=-10),
    "atk_throat_slash":    lambda: _mk_pose(lean=-4, legs=((10, 14), (-2, 10)), arms=((30, 18, 36), (86, 36, 98)), stance_w=9, head_pitch=-6),
    "atk_tombstone_kneel": lambda: _mk_pose(lean=4, legs=((88, 96), (88, 96)), arms=((66, 22, 56, 0.35), (66, 22, 56, 0.35)), stance_w=9),
    # Batch 2 bespoke finisher poses (Macho Elbow Drop, Warrior Gorilla Press + Splash, HBK Sweet Chin Music)
    "atk_sky_point":       lambda: _mk_pose(lean=-8, legs=((14, 22), (4, 16)), arms=((168, 16, 12), (168, 16, 12)), stance_w=10, head_pitch=-22, ground=False),
    "atk_elbow_fly":       lambda: _mk_pose(lean=6, legs=((46, 84), (36, 76)), arms=((62, 58, 22), (82, 16, 118)), stance_w=7, ground=False),
    "atk_elbow_land":      lambda: _mk_pose(lean=10, legs=((64, 88), (48, 72)), arms=((52, 42, 46), (86, 14, 116)), stance_w=8, ground=False),
    "atk_crouch_ready":    lambda: _mk_pose(lean=34, legs=((72, 92), (48, 86)), arms=((64, 24, 62), (56, 36, 84)), stance_w=10),
    "atk_warrior_snarl":   lambda: _mk_pose(lean=16, legs=((34, 52), (34, 52)), arms=((78, 62, 74), (78, 62, 74)), stance_w=13, head_pitch=-16),
    "atk_press_pump_lo":   lambda: _mk_pose(lean=-6, legs=((28, 46), (16, 38)), arms=((122, 32, 72), (122, 32, 72)), stance_w=13),
    "atk_press_overhead":  lambda: _mk_pose(lean=-10, legs=((20, 34), (10, 26)), arms=((172, 20, 10), (172, 20, 10)), stance_w=13),
    "atk_splash_air":      lambda: _mk_pose(lean=4, legs=((-16, 28), (-16, 28)), arms=((84, 76, 18), (84, 76, 18)), stance_w=9, ground=False),
    "atk_splash_land":     lambda: _mk_pose(lean=4, legs=((-10, 18), (-10, 18)), arms=((76, 62, 22), (76, 62, 22)), stance_w=9, ground=False),
    "atk_band_crouch":     lambda: _mk_pose(lean=32, legs=((44, 68), (28, 56)), arms=((56, 34, 48), (56, 34, 48)), stance_w=11),
    "atk_band_stomp":      lambda: _mk_pose(lean=26, legs=((36, 56), (68, 96)), arms=((64, 42, 44), (64, 42, 44)), stance_w=10),
    "atk_superkick":       lambda: _mk_pose(lean=-28, legs=((10, 14), (108, 6)), arms=((42, 56, 26), (52, 22, 44)), stance_w=8, twist=-38),

    # WRC26.1: Eye Rake and Chokehold
    "atk_rake_reach":      lambda: _mk_pose(lean=10, legs=((22, 30), (0, 18)), arms=((72, 24, 74), (84, 20, 84)), stance_w=9, twist=-16),
    "atk_rake_pull":       lambda: _mk_pose(lean=18, legs=((26, 38), (4, 24)), arms=((72, 24, 74), (72, 14, 62)), stance_w=10, twist=20),
    "atk_plead":           lambda: _mk_pose(lean=-4, legs=((10, 16), (-4, 12)), arms=((46, 44, 70), (46, 44, 70)), stance_w=9),
    "atk_choke_drive":     lambda: _mk_pose(lean=20, legs=((34, 46), (-6, 22)), arms=((84, 12, 34), (84, 12, 34)), stance_w=10, head_pitch=6),
    "atk_choke_shake":     lambda: _mk_pose(lean=12, legs=((30, 40), (-4, 20)), arms=((86, 14, 52), (86, 14, 52)), stance_w=10, twist=7),
    "atk_choke_shove":     lambda: _mk_pose(lean=24, legs=((36, 44), (-10, 20)), arms=((82, 16, 8), (82, 16, 8)), stance_w=10),

    # Victim poses (NOTE: vic_bent keeps BOTH feet planted cleanly on the mat — NO mid-air legs!)
    "vic_stand":         lambda: _mk_pose(lean=8, legs=((10, 16), (-2, 12)), arms=((26, 20, 34), (26, 20, 34)), stance_w=7),
    "vic_boot_stagger":  lambda: _mk_pose(lean=-22, legs=((14, 24), (-10, 18)), arms=((78, 52, 34), (74, 48, 30)), stance_w=8, head_pitch=-28),
    "vic_dazed_turn":    lambda: _mk_pose(lean=12, legs=((18, 28), (6, 22)), arms=((44, 34, 46), (38, 30, 52)), stance_w=8, head_pitch=18, twist=-18),
    "vic_chin_whiplash": lambda: _mk_pose(lean=-34, legs=((12, 20), (-14, 24)), arms=((96, 64, 24), (92, 60, 22)), stance_w=8, head_pitch=-38, twist=22),
    "vic_blinded":       lambda: _mk_pose(lean=22, legs=((22, 32), (4, 22)), arms=((74, 14, 136), (74, 14, 136)), stance_w=9, head_pitch=16),
    "vic_blinded_grope": lambda: _mk_pose(lean=16, legs=((10, 24), (16, 30)), arms=((76, 14, 138), (62, 38, 54)), stance_w=9, head_pitch=12, twist=14),
    "vic_face_back":     lambda: _mk_pose(lean=-10, legs=((14, 24), (-8, 18)), arms=((54, 40, 60), (54, 40, 60)), stance_w=8, head_pitch=-18),
    "vic_choked":        lambda: _mk_pose(lean=-14, legs=((18, 34), (-6, 26)), arms=((66, 14, 106), (66, 14, 106)), stance_w=8, head_pitch=-14),
    "vic_choked_sag":    lambda: _mk_pose(lean=-8, legs=((26, 50), (8, 44)), arms=((58, 16, 98), (50, 18, 84)), stance_w=9, head_pitch=-4),
    "vic_bent":     lambda: _mk_pose(lean=68, legs=((18, 28), (8, 22)), arms=((34, 20, 36), (34, 20, 36)), stance_w=8, head_pitch=16),
    "vic_bent_deep":lambda: _mk_pose(lean=82, legs=((24, 36), (14, 28)), arms=((28, 18, 32), (28, 18, 32)), stance_w=8, head_pitch=14),
    "vic_tuck":     lambda: _mk_pose(lean=20, legs=((68, 92), (56, 86)), arms=((62, 32, 58), (62, 32, 58)), stance_w=5),
    "vic_flail":    lambda: _mk_pose(lean=-4, legs=((28, 42), (-6, 30)), arms=((74, 34, 62), (66, 30, 56)), stance_w=6),
    "vic_piked":    lambda: _mk_pose(lean=-4, legs=((6, 8), (2, 8)), arms=((20, 22, 32), (20, 22, 32)), stance_w=3),
    "vic_seated":   lambda: _mk_pose(lean=12, legs=((84, 34), (84, 34)), arms=((56, 30, 44), (56, 30, 44)), stance_w=7),
    "vic_flat":     lambda: _mk_pose(lean=0, legs=((4, 8), (-2, 6)), arms=((32, 48, 24), (32, 48, 24)), stance_w=8),
    "vic_prone":    lambda: _mk_pose(lean=0, legs=((4, 10), (-2, 10)), arms=((36, 44, 32), (36, 44, 32)), stance_w=7),
}
_POSES_FN.update(FL._make_finisher_poses(_mk_pose))
_POSES_FN.update(NT.poses(_mk_pose))
_POSES_FN.update(KB.poses(_mk_pose))
_POSE_CACHE: Dict[str, dict] = {}


def _base_pose(name: str) -> dict:
    j = _POSE_CACHE.get(name)
    if j is None:
        j = _POSE_CACHE[name] = _POSES_FN[name]()
    return j


# ---------------------------------------------------------------------------
# Grapple Keyframe & Definition Dataclasses
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class GrappleKeyframe:
    p: float                                # normalized progress (0.0 start .. 1.0 impact .. ~1.32 sell)
    atk: str = "atk_stance"
    vic: str = "vic_stand"
    apos: Tuple[float, float, Optional[float]] = (0.0, 0.0, None)
    arot: Tuple[float, float] = (0.0, 0.0)  # (pitch_deg, roll_deg)
    vpos: Tuple[float, float, Optional[float]] = (0.0, 24.0, None)
    vrot: Tuple[float, float, float] = (0.0, 0.0, 180.0)   # (pitch, roll, yaw) deg; 180 = facing attacker
    grip: Optional[str] = "collar"          # surface socket key on victim
    grip_w: float = 1.0                     # continuous grip IK blend weight [0..1]
    ease: str = "inout"
    aground: bool = True                    # keep attacker grounded on mat
    vground: bool = False                   # flush victim lowest skinned vertex onto mat
    vic_standing: bool = False              # pin victim feet cleanly on mat (standing setup!)
    turn: float = 0.0                       # attacker turn carrying victim (degrees, +left)
    bounce: float = 0.0                     # mat-bounce impulse amplitude post-impact
    settle: bool = False                    # both bodies come to rest at this key (a grip needs the time)


@dataclass(frozen=True)
class GrappleDef:
    move_id: str
    display_name: str
    category: str                           # slam | suplex | driver | throw | breaker
    tier: str                               # weak | medium | strong | finisher
    patterns: Tuple[str, ...]               # uppercase regexes matching SIM3D move names
    duration_s: float                       # nominal total duration (s)
    impact_p: float = 1.0                   # progress of primary canvas impact
    damage: float = 9.0
    stamina_cost: float = 8.0
    sfx_impact: str = "slam"                # slam | slam_heavy | slam_finisher | mat
    camera_shake_in: float = 1.8
    hit_stop_frames: int = 5
    heavy: bool = True
    phases: Tuple[GrappleKeyframe, ...] = ()

    @property
    def end_p(self) -> float:
        return self.phases[-1].p if self.phases else 1.30


# ---------------------------------------------------------------------------
# Surface-Socket Hand IK on REAL Skinned Victim Bones (Scale-Invariant!)
# ---------------------------------------------------------------------------

def _victim_surface_sockets(
    grip: str,
    vic_rig: LiveRig,
    vic_skin: np.ndarray,
    vic_foot: Tuple[float, float, float],
    vic_facing: float,
    atk_chest_w: np.ndarray,
) -> Optional[Tuple[np.ndarray, np.ndarray]]:
    """Compute exact world-space `(left_hand_w, right_hand_w)` on the posed victim's surface."""
    vb = lambda bn: _bone_world_pos(vic_rig, vic_skin, vic_foot, vic_facing, bn)
    sc = vic_rig.height / REF_HEIGHT_IN

    hips = vb("Hips")
    sp1 = vb("Spine1")
    sp2 = vb("Spine2")
    neck = vb("Neck")
    head = vb("Head")
    shL = vb("LeftArm")
    shR = vb("RightArm")

    up = _unit(neck - hips, fallback=(0.0, 0.0, 1.0))
    raw_r = shR - shL
    raw_r = raw_r - up * float(np.dot(raw_r, up))
    right = _unit(raw_r, fallback=(1.0, 0.0, 0.0))
    fwd = _unit(np.cross(up, right), fallback=(0.0, 1.0, 0.0))

    def near_sign(base_pt: np.ndarray) -> float:
        # WRC6.6 review: a soft sign. A hard one flipped the grip to the body's other side in one
        # frame as the victim turned through side-on (8-30 in jumps mid-carry).
        return math.tanh(float(np.dot(atk_chest_w - base_pt, fwd)) / (4.0 * sc))

    if grip == "collar":
        ns = near_sign(neck)
        lh = neck - right * (3.0 * sc) - fwd * (ns * 3.8 * sc) + up * (0.8 * sc)
        elL = vb("LeftForeArm")
        rh = elL + _unit(atk_chest_w - elL) * (1.5 * sc)
        return lh, rh

    if grip == "facelock":
        # Left arm traps victim's head/neck cleanly; right hand hooks waist/hip for lift leverage
        ns = near_sign(head)
        lh = neck + right * (2.6 * sc) - fwd * (ns * 3.8 * sc) + up * (1.2 * sc)
        rh = sp1 + right * (5.2 * sc) + fwd * (ns * 4.5 * sc)
        return lh, rh

    if grip == "ddt_lock":
        ns = near_sign(head)
        lh = head - right * (2.2 * sc) - fwd * (ns * 3.6 * sc)
        rh = neck + right * (2.8 * sc) + fwd * (ns * 3.8 * sc) - up * (1.0 * sc)
        return lh, rh

    if grip == "waist":
        ns = near_sign(hips)
        lh = sp1 - right * (7.2 * sc) - fwd * (ns * 1.2 * sc)
        rh = sp1 + right * (7.2 * sc) - fwd * (ns * 1.2 * sc)
        return lh, rh

    if grip == "rear_waist":
        # Rear waistlock (German suplex): hands clasp across front of victim's belly
        lh = sp1 - right * (5.6 * sc) + fwd * (5.2 * sc)
        rh = sp1 + right * (5.6 * sc) + fwd * (5.2 * sc)
        return lh, rh

    if grip == "cradle":
        # Body slam / backbreaker scoop cradle: L supports upper torso/chest, R hooks thigh/leg!
        ns = near_sign(sp2)
        thigh = 0.5 * (vb("LeftUpLeg") + vb("LeftLeg"))
        lh = sp2 + fwd * (ns * 6.5 * sc) + up * (1.0 * sc)
        rh = thigh + fwd * (ns * 4.5 * sc)
        return lh, rh

    if grip == "overhead_press":
        # Gorilla Press military hoist: L braces under chest/ribs, R braces under hips/thigh from below!
        thigh = 0.5 * (vb("LeftUpLeg") + vb("RightUpLeg"))
        lh = sp2 + np.array((0.0, 0.0, -4.5 * sc))
        rh = thigh + np.array((0.0, 0.0, -4.5 * sc))
        return lh, rh

    if grip == "powerbomb_lift":
        ns = near_sign(hips)
        thL = 0.5 * (vb("LeftUpLeg") + vb("LeftLeg"))
        thR = 0.5 * (vb("RightUpLeg") + vb("RightLeg"))
        lh = 0.55 * hips + 0.45 * thR + fwd * (ns * 5.2 * sc) - right * (3.5 * sc)
        rh = 0.55 * hips + 0.45 * thL + fwd * (ns * 5.2 * sc) + right * (3.5 * sc)
        return lh, rh

    if grip == "piledriver_lock":
        ns = near_sign(hips)
        lh = hips - right * (6.8 * sc) + fwd * (ns * 3.2 * sc)
        rh = hips + right * (6.8 * sc) + fwd * (ns * 3.2 * sc)
        return lh, rh

    if grip == "throat":
        # Chokeslam: right hand locks firmly on front of throat, left braces opponent's shoulder
        ns = near_sign(neck)
        rh = neck + fwd * (ns * 4.2 * sc) - up * (0.6 * sc)
        lh = shR + fwd * (ns * 3.5 * sc) - up * (1.5 * sc)
        return lh, rh

    if grip == "wrist":
        # Hip toss / Arm drag: L grips victim's right wrist/forearm, R hooks behind shoulder/torso
        ns = near_sign(sp2)
        lh = 0.5 * (vb("RightForeArm") + vb("RightHand"))
        rh = sp2 - fwd * (ns * 5.0 * sc) + right * (4.0 * sc)
        return lh, rh

    if grip in ("eyes", "eyes_end"):
        # WRC26.1 Eye Rake: the left hand cups the back of the neck, the right hand's fingers start on one
        # brow and drag down across to the far cheek
        ns = near_sign(head)
        lh = neck - fwd * (ns * 3.6 * sc) + right * (1.4 * sc) + up * (1.2 * sc)
        rh = (head + fwd * (ns * 4.6 * sc) + right * (2.0 * sc) + up * (4.4 * sc) if grip == "eyes"
              else head + fwd * (ns * 4.6 * sc) - right * (2.4 * sc) + up * (1.4 * sc))
        return lh, rh

    if grip == "choke":
        # WRC26.1 Chokehold: both hands round the front of the throat, thumbs in
        ns = near_sign(neck)
        lh = neck - right * (2.6 * sc) + fwd * (ns * 2.8 * sc) + up * (0.6 * sc)
        rh = neck + right * (2.6 * sc) + fwd * (ns * 2.8 * sc) + up * (0.6 * sc)
        return lh, rh

    if grip == "ankles":
        lh = vb("LeftFoot") + np.array((0.0, 0.0, 1.5 * sc))
        rh = vb("RightFoot") + np.array((0.0, 0.0, 1.5 * sc))
        return lh, rh

    if grip == "sleeper":
        rh = neck + fwd * (3.6 * sc) - right * (1.8 * sc)
        lh = head - fwd * (2.6 * sc) + right * (2.2 * sc)
        return lh, rh

    if grip == "figure_four":
        lh = 0.5 * (vb("LeftLeg") + vb("LeftFoot"))
        rh = 0.5 * (vb("RightLeg") + vb("RightFoot"))
        return lh, rh

    pts = NT.sockets(grip, vb, sc, sp1, sp2, neck, head, right, fwd, up, near_sign)
    if pts is not None:
        return pts
    return FL.compute_finisher_socket(grip, vb, sc, hips, sp1, sp2, neck, head, right, fwd, up, near_sign)


def _attacker_grip_hands(
    atk_rig: LiveRig,
    atk_joints: dict,
    atk_foot: Tuple[float, float, float],
    atk_facing: float,
    grip_a: Optional[str],
    grip_b: Optional[str],
    blend_t: float,
    grip_w: float,
    vic_rig: LiveRig,
    vic_skin: np.ndarray,
    vic_foot: Tuple[float, float, float],
    vic_facing: float,
    atk_ground_dz: float = 0.0,
    atk_sh_fig: Optional[dict] = None,
    override_w: Optional[dict] = None,
    nat_hands: Optional[dict] = None,
    memo: Optional[dict] = None,
) -> Tuple[Optional[dict], Optional[dict]]:
    """Compute smooth, scale-invariant `(wrist_fig, elbow_pole_fig)` hand IK targets for attacker.

    Compensates exact `atk_ground_dz` (from `LiveRig.skin_mats(..., ground=True)`) and uses the
    rig's real shoulder positions & arm lengths so final world-space hands land directly on the
    victim's surface sockets. Returns `(hands_dict, raw_sockets_world_dict)`.
    """
    if grip_w <= 1e-3 or (grip_a is None and grip_b is None):
        return None, None
    R_atk = FW._rot(atk_facing)
    Rt = R_atk.T
    af = np.asarray(atk_foot, dtype=np.float64)
    gdz_vec = np.array((0.0, 0.0, float(atk_ground_dz)), dtype=np.float64)
    atk_chest_w = R_atk @ (_v(atk_joints["chest"]) + gdz_vec) + af

    pts_a = _victim_surface_sockets(grip_a, vic_rig, vic_skin, vic_foot, vic_facing, atk_chest_w) if grip_a else None
    pts_b = _victim_surface_sockets(grip_b, vic_rig, vic_skin, vic_foot, vic_facing, atk_chest_w) if grip_b else None
    if pts_a is None and pts_b is None:
        return None, None

    # Two-handed body grips: the hand on the attacker's left takes the left socket. Decided for each
    # grip on its own before the blend (deciding on the outgoing grip alone swapped the hands, 20 in,
    # at the keyframe where the grip changed).
    _two_hand = ("waist", "rear_waist", "powerbomb_lift", "piledriver_lock", "ankles", "figure_four",
                 "cradle", "overhead_press", "shoulder_carry", "crucifix_lift", "choke", *NT.TWO_HAND)          # WRC25: a carried man lies either way across him; crossed arms

    def _side_fix(grip, pts):
        if pts is None or grip not in _two_hand:
            return pts
        dx = float((Rt @ (pts[0] - af))[0]) - float((Rt @ (pts[1] - af))[0])
        if memo is None:
            swap = dx > 0.0
        else:
            # hysteresis: the hands change sides only once the sockets have crossed by 4 in (a turning
            # victim's sockets cross the attacker's middle; deciding each frame swapped hands 13 in)
            key = ("_swap", grip)
            fresh = key not in memo
            swap = memo.get(key, dx > 0.0)
            if swap and dx < -4.0:
                swap = False
            elif not swap and dx > 4.0:
                swap = True
            memo[key] = swap
            # WRC25.1: the hands change over in SWAP_P of the move, one passing the other (not in one frame)
            wk, last = ("_swap_w", grip), memo.get("_swap_p", {}).get(grip)
            sw = memo.get(wk, 1.0 if swap else 0.0)
            now = memo.get("_tp", 0.0)
            if not fresh and last is not None and now > last:
                step = (now - last) / SWAP_P
                sw = min(1.0, sw + step) if swap else max(0.0, sw - step)
            memo[wk] = sw
            memo.setdefault("_swap_p", {})[grip] = now
            u = sw * sw * (3.0 - 2.0 * sw)
            return (_lerp(pts[0], pts[1], u), _lerp(pts[1], pts[0], u))
        return (pts[1], pts[0]) if swap else pts
    pts_a, pts_b = _side_fix(grip_a, pts_a), _side_fix(grip_b, pts_b)
    if pts_a is None:
        wL_w, wR_w = pts_b
    elif pts_b is None:
        wL_w, wR_w = pts_a
    else:
        wL_w = _lerp(pts_a[0], pts_b[0], blend_t)
        wR_w = _lerp(pts_a[1], pts_b[1], blend_t)

    # Convert world targets into pre-ground attacker figure space (exact inverse of skin_mats grounding!)
    wL_f = Rt @ (wL_w - af) - gdz_vec
    wR_f = Rt @ (wR_w - af) - gdz_vec
    if override_w:
        if "L" in override_w:
            wL_w = np.asarray(override_w["L"], dtype=np.float64)
            wL_f = Rt @ (wL_w - af) - gdz_vec
        if "R" in override_w:
            wR_w = np.asarray(override_w["R"], dtype=np.float64)
            wR_f = Rt @ (wR_w - af) - gdz_vec

    sc = atk_rig.height / REF_HEIGHT_IN
    hands = {}
    raw_sockets = {"L": wL_w.copy(), "R": wR_w.copy()}
    for side, sgn, tgt_f in (("L", -1.0, wL_f), ("R", +1.0, wR_f)):
        sh = atk_sh_fig[side] if (atk_sh_fig is not None and side in atk_sh_fig) else _v(atk_joints["sh" + side])
        # the free hand is where the model's own arm puts it (the figure's "ha" joint is not on the
        # model: fading toward it, then letting go of the IK, jumped the hand 4-6 in)
        nat_h = _v(nat_hands[side]) if nat_hands is not None and side in nat_hands else _v(atk_joints["ha" + side])
        max_arm = atk_rig.arm_reach(side) * 0.96
        min_arm = atk_rig.arm_reach(side) * 0.32
        blended = _lerp(nat_h, tgt_f, grip_w)
        dv = blended - sh
        d = float(np.linalg.norm(dv))
        if d > max_arm and d > 1e-6:
            blended = sh + (dv / d) * max_arm
        elif d < min_arm:
            dir_v = (dv / d) if d > 1e-6 else np.array((0.0, 1.0, 0.0), dtype=np.float64)
            blended = sh + dir_v * min_arm
        above = max(0.0, min(1.0, (blended[2] - sh[2]) / (14.0 * sc)))
        pole = _unit(np.array((sgn * (0.72 - 0.15 * above), -0.18 + 0.30 * above, -0.66 + 0.55 * above)))
        hands[side] = (blended, pole)
    return hands, raw_sockets


# ---------------------------------------------------------------------------
# THE 12 FUNDAMENTAL BIOMECHANICAL PAIRED GRAPPLE THROWS
# ---------------------------------------------------------------------------

GRAPPLE_LIBRARY: Dict[str, GrappleDef] = {
    # 1. BODY SLAM (Fire Pro scoop -> quarter-turn carry -> flat-back slam -> pause -> reset)
    "body_slam": GrappleDef(
        move_id="body_slam",
        display_name="Body Slam",
        category="slam",
        tier="weak",
        patterns=(r"BODY ?SLAM|SCOOP|POWERSLAM|SLAM",),
        duration_s=1.45,
        damage=7.5,
        stamina_cost=6.0,
        sfx_impact="slam",
        camera_shake_in=1.65,
        hit_stop_frames=4,
        heavy=False,
        phases=(
            GrappleKeyframe(0.00, "atk_stance", "vic_stand", (0, 0, None), (0, 0), (0, 26, None), (0, 0, 180),
                            grip="collar", grip_w=1.0, aground=True, vic_standing=True),
            # Deep squat scoop: attacker drops hips, hooks thigh & torso, victim bends forward with feet planted!
            GrappleKeyframe(0.18, "atk_squat", "vic_bent", (0, 2, None), (0, 0), (0, 21, None), (0, 0, 180),
                            grip="cradle", grip_w=1.0, ease="out", aground=True, vic_standing=True),
            # Triple-extension lift: victim scooped cleanly IN FRONT of chest (y=14, NOT inside torso!)
            GrappleKeyframe(0.38, "atk_carry", "vic_tuck", (0, 2, None), (0, 0), (0, 15, 50), (-68, -8, 90),
                            grip="cradle", grip_w=1.0, ease="out", aground=True),
            # Peak horizontal cradle hold across chest with counter-arch
            GrappleKeyframe(0.54, "atk_carry", "vic_flail", (0, 2, None), (0, 0), (0, 14, 56), (-90, -14, 90),
                            grip="cradle", grip_w=1.0, aground=True, turn=32.0),
            # Authoritative quarter-turn carry stepping forward
            GrappleKeyframe(0.76, "atk_carry", "vic_flat", (0, 5, None), (0, 0), (0, 16, 56), (-90, -8, 90),
                            grip="cradle", grip_w=1.0, aground=True, turn=82.0),
            # Impact (p=1.0): explosive slam landing victim cleanly IN FRONT of attacker's feet (y=37, zero foot-on-leg clip!)
            GrappleKeyframe(1.00, "atk_slam", "vic_flat", (0, 0, None), (0, 0), (0, 37, 8), (-90, 0, 90),
                            grip="cradle", grip_w=0.55, ease="in", aground=True, vground=True, turn=90.0),
            # Mat bounce + pause over slammed opponent
            GrappleKeyframe(1.14, "atk_slam", "vic_flat", (0, -1, None), (0, 0), (0, 38, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="out", aground=True, vground=True, turn=90.0, bounce=1.0),
            # Attacker straightens cleanly into stance
            GrappleKeyframe(1.32, "atk_stance", "vic_flat", (0, -4, None), (0, 0), (0, 39, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="inout", aground=True, vground=True, turn=90.0),
        ),
    ),

    # 2. DELAYED VERTICAL SUPLEX (Front facelock -> squat -> vertical hang -> synchronized backward fall)
    "vertical_suplex": GrappleDef(
        move_id="vertical_suplex",
        display_name="Vertical Suplex",
        category="suplex",
        tier="medium",
        patterns=(r"SUPLEX|BRAINBUSTER|SUPERPLEX|PERFECT-PLEX|FISHERMAN|EXPLODER|BELLY TO BELLY|BELLY-TO-BELLY",),
        duration_s=1.80,
        damage=9.5,
        stamina_cost=8.0,
        sfx_impact="slam_heavy",
        camera_shake_in=2.10,
        hit_stop_frames=5,
        heavy=True,
        phases=(
            # Front facelock with victim bent at waist and BOTH FEET PLANTED on the mat!
            GrappleKeyframe(0.00, "atk_stance", "vic_bent", (0, 0, None), (0, 0), (0, 26, None), (0, 0, 180),
                            grip="facelock", grip_w=1.0, aground=True, vic_standing=True),
            # Squat load: attacker drops hips beneath opponent's center of mass
            GrappleKeyframe(0.18, "atk_squat", "vic_bent_deep", (0, 2, None), (0, 0), (0, 22, None), (0, 0, 180),
                            grip="facelock", grip_w=1.0, ease="out", aground=True, vic_standing=True),
            # Triple-extension vertical hoist cleanly in front of chest (y=14, NOT through attacker's face!)
            GrappleKeyframe(0.44, "atk_overhead", "vic_piked", (0, 0, None), (0, 0), (0, 13, 68), (174, 0, 180),
                            grip="facelock", grip_w=1.0, ease="out", aground=True),
            # Dramatic delayed vertical suspension hold
            GrappleKeyframe(0.72, "atk_overhead", "vic_piked", (0, -1, None), (-5, 0), (0, 12, 72), (180, 0, 180),
                            grip="facelock", grip_w=1.0, aground=True),
            # Synchronized backward topple arc (attacker arches back, victim arcs over behind!)
            GrappleKeyframe(0.88, "atk_bridge", "vic_piked", (0, -6, 20), (-52, 0), (0, -18, 48), (235, 0, 180),
                            grip="facelock", grip_w=0.85, ease="in", aground=False),
            # Canvas impact (p=1.0): clean side-by-side suplex landing (zero head/shoulder overlap!)
            GrappleKeyframe(1.00, "atk_lying", "vic_flat", (-8, -8, 6), (-90, 0), (14, -44, 6), (270, 0, 180),
                            grip=None, grip_w=0.0, ease="in", aground=True, vground=True),
            GrappleKeyframe(1.16, "atk_lying", "vic_flat", (-9, -8, 6), (-90, 0), (16, -46, 6), (270, 0, 180),
                            grip=None, grip_w=0.0, aground=True, vground=True, bounce=1.0),
            GrappleKeyframe(1.32, "atk_lying", "vic_flat", (-9, -8, 6), (-90, 0), (16, -46, 6), (270, 0, 180),
                            grip=None, grip_w=0.0, aground=True, vground=True),
        ),
    ),

    # 3. DDT (Tight front facelock -> wrench -> sudden backward drop spiking victim face-first!)
    "ddt": GrappleDef(
        move_id="ddt",
        display_name="DDT",
        category="driver",
        tier="medium",
        patterns=(r"DDT|IMPLANT|ROCKER DROPPER|SHAKE RATTLE|RUDE AWAKENING|SCORPION DEATH DROP",),
        duration_s=1.25,
        damage=9.2,
        stamina_cost=7.5,
        sfx_impact="slam_heavy",
        camera_shake_in=2.05,
        hit_stop_frames=5,
        heavy=True,
        phases=(
            # Front facelock: victim bent forward with BOTH FEET PLANTED!
            GrappleKeyframe(0.00, "atk_stance", "vic_bent", (0, 0, None), (0, 0), (0, 26, None), (0, 0, 180),
                            grip="ddt_lock", grip_w=1.0, aground=True, vic_standing=True),
            # Tight clinch wrench (anticipation pause)
            GrappleKeyframe(0.36, "atk_squat", "vic_bent_deep", (0, -1, None), (0, 0), (0, 23, None), (0, 0, 180),
                            grip="ddt_lock", grip_w=1.0, ease="out", aground=True, vic_standing=True),
            # Explosive backward drop: attacker shoots legs out & falls back, victim springs into steep spike!
            GrappleKeyframe(0.72, "atk_sit", "vic_tuck", (0, -10, 16), (-48, 0), (0, 24, 24), (82, 0, 180),
                            grip="ddt_lock", grip_w=0.95, ease="in", aground=False),
            # Canvas impact (p=1.0): victim spikes face-first cleanly BESIDE attacker's hip (zero chest-over-thigh overlap!)
            GrappleKeyframe(1.00, "atk_lying", "vic_prone", (-11, -18, 6), (-90, 0), (12, 24, 6), (90, 0, 180),
                            grip="ddt_lock", grip_w=0.25, ease="snap", aground=True, vground=True),
            GrappleKeyframe(1.16, "atk_lying", "vic_prone", (-12, -20, 6), (-90, 0), (14, 26, 6), (90, 0, 180),
                            grip=None, grip_w=0.0, aground=True, vground=True, bounce=0.8),
            GrappleKeyframe(1.32, "atk_lying", "vic_prone", (-12, -20, 6), (-90, 0), (14, 26, 6), (90, 0, 180),
                            grip=None, grip_w=0.0, aground=True, vground=True),
        ),
    ),

    # 4. POWERBOMB (Deep bent waistlock -> high seated shoulder stack -> thunderous forward slam!)
    "powerbomb": GrappleDef(
        move_id="powerbomb",
        display_name="Powerbomb",
        category="slam",
        tier="strong",
        patterns=(r"POWERBOMB|VADER BOMB|JACKKNIFE|LAST RIDE|SIT-OUT|RAZOR'S EDGE|CRUCIFIX",),
        duration_s=1.65,
        damage=11.5,
        stamina_cost=9.5,
        sfx_impact="slam_finisher",
        camera_shake_in=2.55,
        hit_stop_frames=6,
        heavy=True,
        phases=(
            # Victim bent deeply between attacker's hands, BOTH FEET PLANTED!
            GrappleKeyframe(0.00, "atk_stance", "vic_bent_deep", (0, 0, None), (0, 0), (0, 25, None), (0, 0, 180),
                            grip="waist", grip_w=1.0, aground=True, vic_standing=True),
            # Deep deadlift squat hooking waist & thighs
            GrappleKeyframe(0.22, "atk_squat", "vic_bent_deep", (0, 2, None), (0, 0), (0, 21, None), (0, 0, 180),
                            grip="powerbomb_lift", grip_w=1.0, ease="out", aground=True, vic_standing=True),
            # Explosive hoist upright onto high chest/shoulders stack (y=11 keeps torso clear of attacker's head!)
            GrappleKeyframe(0.56, "atk_overhead", "vic_seated", (0, 0, None), (-4, 0), (0, 11, 66), (-8, 0, 180),
                            grip="powerbomb_lift", grip_w=1.0, ease="out", aground=True),
            # Dramatic apex stack pause
            GrappleKeyframe(0.76, "atk_overhead", "vic_seated", (0, 1, None), (-6, 0), (0, 12, 70), (-14, 0, 180),
                            grip="powerbomb_lift", grip_w=1.0, aground=True),
            # Thunderous forward slam driving victim flat onto back at y=30
            GrappleKeyframe(1.00, "atk_slam", "vic_flat", (0, 3, None), (0, 0), (0, 30, 8), (-90, 0, 180),
                            grip="powerbomb_lift", grip_w=0.45, ease="in", aground=True, vground=True),
            GrappleKeyframe(1.16, "atk_slam", "vic_flat", (0, 2, None), (0, 0), (0, 32, 8), (-90, 0, 180),
                            grip=None, grip_w=0.0, aground=True, vground=True, bounce=1.25),
            GrappleKeyframe(1.32, "atk_stance", "vic_flat", (0, -2, None), (0, 0), (0, 33, 8), (-90, 0, 180),
                            grip=None, grip_w=0.0, aground=True, vground=True),
        ),
    ),

    # 5. PILEDRIVER (Deep bent waistlock -> inverted hoist -> poised drop to seated spike -> topple)
    "piledriver": GrappleDef(
        move_id="piledriver",
        display_name="Piledriver",
        category="driver",
        tier="strong",
        patterns=(r"PILEDRIVER|ASBURY PARK",),
        duration_s=1.65,
        damage=11.8,
        stamina_cost=9.5,
        sfx_impact="slam_finisher",
        camera_shake_in=2.60,
        hit_stop_frames=6,
        heavy=True,
        phases=(
            GrappleKeyframe(0.00, "atk_stance", "vic_bent_deep", (0, 0, None), (0, 0), (0, 25, None), (0, 0, 180),
                            grip="waist", grip_w=1.0, aground=True, vic_standing=True),
            GrappleKeyframe(0.24, "atk_squat", "vic_bent_deep", (0, 2, None), (0, 0), (0, 20, None), (0, 0, 180),
                            grip="piledriver_lock", grip_w=1.0, ease="out", aground=True, vic_standing=True),
            # Inverted waistlock hoist cleanly in front of attacker's chest (y=12)
            GrappleKeyframe(0.58, "atk_carry", "vic_piked", (0, 0, None), (-4, 0), (0, 12, 56), (180, 0, 180),
                            grip="piledriver_lock", grip_w=1.0, ease="out", aground=True),
            # Poised dramatic hang before drop
            GrappleKeyframe(0.80, "atk_carry", "vic_piked", (0, 0, None), (-5, 0), (0, 12, 58), (180, 0, 180),
                            grip="piledriver_lock", grip_w=1.0, aground=True),
            # Seated spike impact (p=1.0): attacker drops cleanly to mat while victim's head stops at thigh pocket
            GrappleKeyframe(1.00, "atk_sit", "vic_piked", (0, -4, 6), (0, 0), (0, 14, 34), (180, 0, 180),
                            grip="piledriver_lock", grip_w=0.90, ease="snap", aground=True, vground=True),
            # Victim topples forward onto back cleanly in front
            GrappleKeyframe(1.32, "atk_sit", "vic_flat", (0, -6, 6), (0, 0), (0, 32, 8), (-90, 0, 180),
                            grip=None, grip_w=0.0, ease="out", aground=True, vground=True, bounce=0.7),
        ),
    ),

    # 6. GERMAN SUPLEX (Rear waistlock -> deep hip load -> explosive arching overhead bridge!)
    "german_suplex": GrappleDef(
        move_id="german_suplex",
        display_name="German Suplex",
        category="suplex",
        tier="strong",
        patterns=(r"GERMAN|BELLY TO BACK|BELLY-TO-BACK|FULL NELSON",),
        duration_s=1.45,
        damage=10.5,
        stamina_cost=8.8,
        sfx_impact="slam_heavy",
        camera_shake_in=2.25,
        hit_stop_frames=5,
        heavy=True,
        phases=(
            # Rear waistlock: both facing same direction (yaw=0), victim standing cleanly in front
            GrappleKeyframe(0.00, "atk_stance", "vic_stand", (0, 0, None), (0, 0), (0, 18, None), (0, 0, 0),
                            grip="rear_waist", grip_w=1.0, aground=True, vic_standing=True),
            GrappleKeyframe(0.22, "atk_squat", "vic_stand", (0, 1, None), (0, 0), (0, 16, None), (-6, 0, 0),
                            grip="rear_waist", grip_w=1.0, ease="out", aground=True, vic_standing=True),
            # Explosive backward arch launching victim overhead
            GrappleKeyframe(0.60, "atk_bridge", "vic_tuck", (0, -4, None), (-38, 0), (0, -6, 62), (-148, 0, 0),
                            grip="rear_waist", grip_w=1.0, ease="out", aground=True),
            # Peak bridging impact (p=1.0)
            GrappleKeyframe(1.00, "atk_bridge", "vic_tuck", (0, -10, 14), (-82, 0), (0, -34, 14), (-218, 0, 0),
                            grip="rear_waist", grip_w=0.80, ease="in", aground=True, vground=True),
            # Release & clean flat-back sell clear of attacker's chest
            GrappleKeyframe(1.30, "atk_lying", "vic_flat", (-8, -10, 6), (-90, 0), (12, -48, 6), (-270, 0, 0),
                            grip=None, grip_w=0.0, ease="out", aground=True, vground=True, bounce=0.9),
        ),
    ),

    # 7. BACKBREAKER (Horizontal cradle scoop -> drop to one knee driving spine across thigh -> roll off)
    "backbreaker": GrappleDef(
        move_id="backbreaker",
        display_name="Backbreaker",
        category="breaker",
        tier="strong",
        patterns=(r"BACKBREAKER|BACK BREAKER",),
        duration_s=1.45,
        damage=9.8,
        stamina_cost=8.0,
        sfx_impact="slam_heavy",
        camera_shake_in=2.10,
        hit_stop_frames=5,
        heavy=True,
        phases=(
            GrappleKeyframe(0.00, "atk_stance", "vic_stand", (0, 0, None), (0, 0), (0, 26, None), (0, 0, 180),
                            grip="collar", grip_w=1.0, aground=True, vic_standing=True),
            GrappleKeyframe(0.22, "atk_squat", "vic_bent", (0, 2, None), (0, 0), (0, 20, None), (0, 0, 180),
                            grip="cradle", grip_w=1.0, ease="out", aground=True, vic_standing=True),
            # High horizontal cradle carry across chest
            GrappleKeyframe(0.58, "atk_carry", "vic_flat", (0, 2, None), (0, 0), (0, 15, 56), (-90, 0, 90),
                            grip="cradle", grip_w=1.0, ease="out", aground=True),
            # Impact (p=1.0): drop onto right knee driving victim's lumbar spine squarely over raised left thigh!
            GrappleKeyframe(1.00, "atk_kneel", "vic_flat", (0, 2, None), (0, 0), (0, 16, 26), (-98, 0, 90),
                            grip="cradle", grip_w=0.95, ease="snap", aground=True),
            # Roll victim cleanly off knee onto mat in front
            GrappleKeyframe(1.32, "atk_kneel", "vic_flat", (0, 0, None), (0, 0), (0, 30, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="out", aground=True, vground=True, bounce=0.6),
        ),
    ),

    # 8. HIP TOSS (Side hip entry -> fulcrum turn -> crisp rotational flip into flat-back bump)
    "hip_toss": GrappleDef(
        move_id="hip_toss",
        display_name="Hip Toss",
        category="throw",
        tier="medium",
        patterns=(r"HIP TOSS|MONKEY FLIP|HIPTOSS",),
        duration_s=1.15,
        damage=6.8,
        stamina_cost=5.2,
        sfx_impact="slam",
        camera_shake_in=1.50,
        hit_stop_frames=4,
        heavy=False,
        phases=(
            GrappleKeyframe(0.00, "atk_stance", "vic_stand", (0, 0, None), (0, 0), (6, 22, None), (0, 0, 180),
                            grip="wrist", grip_w=1.0, aground=True, vic_standing=True),
            # Hip-entry fulcrum turn
            GrappleKeyframe(0.28, "atk_turn", "vic_stand", (0, 2, None), (0, 0), (9, 14, 40), (32, 0, 180),
                            grip="wrist", grip_w=1.0, ease="out", aground=True),
            # High arc flip over attacker's hip
            GrappleKeyframe(0.62, "atk_turn", "vic_flail", (0, 3, None), (0, 0), (4, 18, 60), (156, 0, 180),
                            grip="wrist", grip_w=0.90, ease="out", aground=True),
            # Crisp flat-back bump in front (y=34)
            GrappleKeyframe(1.00, "atk_slam", "vic_flat", (0, 2, None), (0, 0), (0, 34, 8), (270, 0, 180),
                            grip="wrist", grip_w=0.25, ease="in", aground=True, vground=True),
            GrappleKeyframe(1.28, "atk_stance", "vic_flat", (0, 0, None), (0, 0), (0, 36, 8), (270, 0, 180),
                            grip=None, grip_w=0.0, aground=True, vground=True, bounce=0.9),
        ),
    ),

    # 9. SNAPMARE (Quick front-headlock shoulder roll into seated stun!)
    "snapmare": GrappleDef(
        move_id="snapmare",
        display_name="Snapmare",
        category="throw",
        tier="weak",
        patterns=(r"SNAPMARE",),
        duration_s=1.00,
        damage=5.5,
        stamina_cost=4.5,
        sfx_impact="mat",
        camera_shake_in=1.15,
        hit_stop_frames=3,
        heavy=False,
        phases=(
            GrappleKeyframe(0.00, "atk_stance", "vic_bent", (0, 0, None), (0, 0), (0, 24, None), (0, 0, 180),
                            grip="ddt_lock", grip_w=1.0, aground=True, vic_standing=True),
            GrappleKeyframe(0.46, "atk_kneel", "vic_tuck", (0, 0, None), (0, 0), (6, 16, 36), (132, 0, 180),
                            grip="ddt_lock", grip_w=0.85, ease="in", aground=True),
            GrappleKeyframe(1.00, "atk_kneel", "vic_seated", (0, -2, None), (0, 0), (4, 28, 12), (0, 0, 0),
                            grip=None, grip_w=0.0, ease="out", aground=True, vground=True),
            GrappleKeyframe(1.26, "atk_stance", "vic_seated", (0, -4, None), (0, 0), (4, 28, 12), (0, 0, 0),
                            grip=None, grip_w=0.0, aground=True, vground=True),
        ),
    ),

    # 10. ARM DRAG (Fast crisp wrist-leverage pivot whip!)
    "arm_drag": GrappleDef(
        move_id="arm_drag",
        display_name="Arm Drag",
        category="throw",
        tier="weak",
        patterns=(r"ARM DRAG|ARMDRAG",),
        duration_s=0.95,
        damage=5.8,
        stamina_cost=4.5,
        sfx_impact="mat",
        camera_shake_in=1.25,
        hit_stop_frames=3,
        heavy=False,
        phases=(
            GrappleKeyframe(0.00, "atk_stance", "vic_stand", (0, 0, None), (0, 0), (8, 22, None), (0, 0, 180),
                            grip="wrist", grip_w=1.0, aground=True, vic_standing=True),
            GrappleKeyframe(0.28, "atk_turn", "vic_flail", (0, 2, None), (0, 0), (10, 16, 46), (80, 0, 180),
                            grip="wrist", grip_w=1.0, ease="out", aground=True),
            GrappleKeyframe(0.62, "atk_kneel", "vic_flail", (0, 2, None), (0, 0), (4, 22, 54), (185, 0, 180),
                            grip="wrist", grip_w=0.75, ease="out", aground=True),
            GrappleKeyframe(1.00, "atk_kneel", "vic_flat", (0, 0, None), (0, 0), (0, 36, 8), (270, 0, 180),
                            grip=None, grip_w=0.0, ease="in", aground=True, vground=True),
            GrappleKeyframe(1.26, "atk_stance", "vic_flat", (0, -2, None), (0, 0), (0, 38, 8), (270, 0, 180),
                            grip=None, grip_w=0.0, aground=True, vground=True, bounce=0.8),
        ),
    ),

    # 11. SPINEBUSTER (Double-leg waist scoop -> 90° pivot -> heavy kneeling flat-back slam!)
    "spinebuster": GrappleDef(
        move_id="spinebuster",
        display_name="Spinebuster",
        category="slam",
        tier="strong",
        patterns=(r"SPINEBUSTER|SPINE BUSTER|BOSS MAN SLAM|SAMOAN DROP|AVALANCHE SPLASH|THREE-POINT STANCE|LOD POWERSLAM|DOOMSDAY DEVICE|DEMOLITION DECAPITATION|SMASH POWERSLAM|SHOCK STICK SLAM",),
        duration_s=1.35,
        damage=10.2,
        stamina_cost=8.5,
        sfx_impact="slam_heavy",
        camera_shake_in=2.35,
        hit_stop_frames=5,
        heavy=True,
        phases=(
            GrappleKeyframe(0.00, "atk_stance", "vic_stand", (0, 0, None), (0, 0), (0, 24, None), (0, 0, 180),
                            grip="waist", grip_w=1.0, aground=True, vic_standing=True),
            GrappleKeyframe(0.24, "atk_squat", "vic_tuck", (0, 4, None), (0, 0), (0, 20, 44), (-16, 0, 165),
                            grip="waist", grip_w=1.0, ease="out", aground=True),
            # High explosive pivot scoop
            GrappleKeyframe(0.62, "atk_carry", "vic_tuck", (0, 6, None), (0, 0), (0, 14, 54), (-48, 0, 115),
                            grip="waist", grip_w=1.0, ease="out", aground=True, turn=75.0),
            # Thunderous kneeling flat-back impact
            GrappleKeyframe(1.00, "atk_kneel", "vic_flat", (0, 8, None), (0, 0), (0, 32, 8), (-90, 0, 90),
                            grip="waist", grip_w=0.50, ease="in", aground=True, vground=True, turn=90.0),
            GrappleKeyframe(1.28, "atk_kneel", "vic_flat", (0, 6, None), (0, 0), (0, 34, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, aground=True, vground=True, turn=90.0, bounce=1.15),
        ),
    ),

    # 12. CHOKESLAM (Throat grab -> towering vertical hoist -> explosive downward flat-back slam!)
    "chokeslam": GrappleDef(
        move_id="chokeslam",
        display_name="Chokeslam",
        category="slam",
        tier="strong",
        patterns=(r"CHOKESLAM|CHOKE SLAM",),
        duration_s=1.55,
        damage=11.0,
        stamina_cost=9.0,
        sfx_impact="slam_finisher",
        camera_shake_in=2.45,
        hit_stop_frames=6,
        heavy=True,
        phases=(
            GrappleKeyframe(0.00, "atk_stance", "vic_stand", (0, 0, None), (0, 0), (0, 25, None), (0, 0, 180),
                            grip="throat", grip_w=1.0, aground=True, vic_standing=True),
            GrappleKeyframe(0.24, "atk_squat", "vic_stand", (0, 2, None), (0, 0), (0, 22, 42), (-4, 0, 180),
                            grip="throat", grip_w=1.0, ease="out", aground=True),
            # Towering throat hoist with victim flailing in mid-air!
            GrappleKeyframe(0.62, "atk_overhead", "vic_flail", (0, 2, None), (-6, 0), (0, 18, 62), (-14, 0, 180),
                            grip="throat", grip_w=1.0, ease="out", aground=True),
            # Driving downward flat-back slam
            GrappleKeyframe(1.00, "atk_slam", "vic_flat", (0, 4, None), (0, 0), (0, 30, 8), (-90, 0, 180),
                            grip="throat", grip_w=0.45, ease="in", aground=True, vground=True),
            GrappleKeyframe(1.16, "atk_slam", "vic_flat", (0, 3, None), (0, 0), (0, 32, 8), (-90, 0, 180),
                            grip=None, grip_w=0.0, aground=True, vground=True, bounce=1.2),
            GrappleKeyframe(1.32, "atk_stance", "vic_flat", (0, 0, None), (0, 0), (0, 33, 8), (-90, 0, 180),
                            grip=None, grip_w=0.0, aground=True, vground=True),
        ),
    ),

    # -----------------------------------------------------------------------
    # BESPOKE SIGNATURE FINISHERS (Batch 1: Hogan & Undertaker)
    # -----------------------------------------------------------------------

    # HULK HOGAN — ATOMIC LEG DROP
    # Beat 1: Towering Big Boot flattens victim dead-center -> Beat 2: Rope Rebound ->
    # Beat 3: High Vertical Leap & Horizontal Atomic Leg Drop across throat -> Beat 4: Fist-Pump Pop-Up!
    "atomic_leg_drop": GrappleDef(
        move_id="atomic_leg_drop",
        display_name="Atomic Leg Drop",
        category="finisher",
        tier="finisher",
        patterns=(r"ATOMIC LEG DROP|HOLLYWOOD LEG DROP",),
        duration_s=1.95,
        damage=10.2,
        stamina_cost=9.0,
        sfx_impact="slam_finisher",
        camera_shake_in=2.85,
        hit_stop_frames=7,
        heavy=True,
        phases=(
            # Face-to-face setup
            GrappleKeyframe(0.00, "atk_stance", "vic_stand", (0, 0, None), (0, 0), (0, 26, None), (0, 0, 180),
                            grip=None, grip_w=0.0, aground=True, vic_standing=True),
            # Beat 1 — THE BIG BOOT: towering straight boot right into the jaw!
            GrappleKeyframe(0.18, "atk_big_boot", "vic_boot_stagger", (0, 4, None), (0, 0), (0, 28, None), (0, 0, 180),
                            grip=None, grip_w=0.0, ease="snap", aground=True, vic_standing=True),
            # Victim crashes flat on back dead-center; Hogan pivots away to hit the ropes
            GrappleKeyframe(0.38, "atk_sprint", "vic_flat", (0, -24, None), (0, 0), (0, 36, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="out", aground=True, vground=True),
            # Beat 2 — ROPE REBOUND: full-tilt bounce off the ropes charging back in!
            GrappleKeyframe(0.56, "atk_sprint", "kv_hurt", (0, -44, None), (0, 0), (0, 36, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="inout", aground=True, vground=True),
            GrappleKeyframe(0.70, "atk_sprint", "kv_daze", (-4, -10, None), (0, 0), (0, 36, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="in", aground=True, vground=True),
            # Beat 3 — HIGH VERTICAL LEAP: right leg extended horizontally right over victim's throat/chest!
            GrappleKeyframe(0.84, "atk_legdrop_air", "kv_guard", (-6, 16, 48), (0, 0), (0, 36, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="out", aground=False, vground=True),
            # ATOMIC LEG DROP IMPACT (p=1.0): driving leg down across throat/chest with thunderous bounce!
            GrappleKeyframe(1.00, "atk_legdrop_land", "vic_flat", (-6, 20, 14), (0, 0), (0, 36, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="in", aground=True, vground=True),
            # Heavy mat shockwave bounce sell
            GrappleKeyframe(1.16, "atk_legdrop_land", "vic_flat", (-8, 18, 14), (0, 0), (0, 36, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="out", aground=True, vground=True, bounce=1.40),
            # Beat 4 — Pop up pumping fist to the crowd, poised beside opponent for hook-the-leg pin!
            GrappleKeyframe(1.34, "atk_fistpump", "vic_flat", (-10, 14, None), (0, 0), (0, 36, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="inout", aground=True, vground=True),
        ),
    ),

    # THE UNDERTAKER — TOMBSTONE PILEDRIVER
    # Beat 1: Throat-Slash Tease & Over-Shoulder Scoop -> Belly-to-Belly Inverted Hang ->
    # Beat 2: Straight Vertical Drop onto BOTH KNEES (NOT sit-out!) -> Beat 3: Collapse into RIP Pin!
    "tombstone_piledriver": GrappleDef(
        move_id="tombstone_piledriver",
        display_name="Tombstone Piledriver",
        category="finisher",
        tier="finisher",
        patterns=(r"TOMBSTONE",),
        duration_s=2.05,
        damage=11.8,
        stamina_cost=9.5,
        sfx_impact="slam_finisher",
        camera_shake_in=2.90,
        hit_stop_frames=7,
        heavy=True,
        phases=(
            # Beat 1 — Eerie Throat-Slash Tease as house lights dim
            GrappleKeyframe(0.00, "atk_throat_slash", "vic_stand", (0, 0, None), (0, 0), (0, 24, None), (0, 0, 180),
                            grip=None, grip_w=0.0, aground=True, vic_standing=True),
            # Scoop up over right shoulder
            GrappleKeyframe(0.24, "atk_squat", "vic_bent", (0, 2, None), (0, 0), (4, 18, None), (0, 0, 180),
                            grip="cradle", grip_w=1.0, ease="out", aground=True, vic_standing=True, settle=True),
            GrappleKeyframe(0.42, "atk_carry", "vic_tuck", (0, 0, None), (-4, 0), (6, 14, 54), (-78, -14, 180),
                            grip="cradle", grip_w=1.0, ease="out", aground=True, settle=True),
            # Slide smoothly vertically upside-down BELLY-TO-BELLY (yaw=0 with pitch=180 faces attacker!)
            GrappleKeyframe(0.62, "atk_carry", "vic_piked", (0, 0, None), (-4, 0), (0, 12, 58), (180, 0, 0),
                            grip="piledriver_lock", grip_w=1.0, ease="out", aground=True),
            # 0.25s Dramatic Hang at Peak Height — arms locked tight around waist!
            GrappleKeyframe(0.82, "atk_carry", "vic_piked", (0, 0, None), (-5, 0), (0, 11, 61), (180, 0, 0),
                            grip="piledriver_lock", grip_w=1.0, aground=True),
            # Beat 2 — KNEELING TOMBSTONE DROP (p=1.0): straight down onto BOTH KNEES!
            GrappleKeyframe(1.00, "atk_tombstone_kneel", "vic_piked", (0, 0, None), (0, 0), (0, 12, 32), (180, 0, 0),
                            grip="piledriver_lock", grip_w=0.95, ease="snap", aground=True, vground=True),
            # Hold kneeling impact beat
            GrappleKeyframe(1.14, "atk_tombstone_kneel", "vic_piked", (0, 0, None), (0, 0), (0, 13, 32), (180, 0, 0),
                            grip="piledriver_lock", grip_w=0.60, aground=True, vground=True),
            # Beat 3 — Victim collapses flat onto back cleanly in front; Undertaker stays kneeling poised for RIP Pin!
            GrappleKeyframe(1.34, "atk_tombstone_kneel", "vic_flat", (0, -2, None), (0, 0), (0, 26, 8), (-90, 0, 180),
                            grip=None, grip_w=0.0, ease="out", aground=True, vground=True, bounce=0.85),
        ),
    ),

    # -----------------------------------------------------------------------
    # BESPOKE SIGNATURE FINISHERS (Batch 2: Macho Man, Ultimate Warrior, HBK)
    # -----------------------------------------------------------------------

    # MACHO MAN RANDY SAVAGE — MACHO ELBOW DROP
    # Beat 1: Scoop Slam plants victim flat -> Beat 2: Top-Rope Ascent & Iconic Double-Finger Sky-Point ->
    # Beat 3: Soaring Horizontal Diving Macho Elbow Drop -> Beat 4: Ready-to-Pin Crouch!
    "macho_elbow_drop": GrappleDef(
        move_id="macho_elbow_drop",
        display_name="Macho Elbow Drop",
        category="finisher",
        tier="finisher",
        patterns=(r"MACHO ELBOW",),
        duration_s=2.05,
        damage=10.4,
        stamina_cost=9.0,
        sfx_impact="slam_finisher",
        camera_shake_in=2.85,
        hit_stop_frames=7,
        heavy=True,
        phases=(
            # Beat 1 — Quick Scoop Slam setup (skipped when opponent is already downed!)
            GrappleKeyframe(0.00, "atk_stance", "vic_stand", (0, 0, None), (0, 0), (0, 24, None), (0, 0, 180),
                            grip="collar", grip_w=1.0, aground=True, vic_standing=True),
            GrappleKeyframe(0.14, "atk_carry", "vic_tuck", (0, 2, None), (0, 0), (0, 15, 52), (-86, -8, 90),
                            grip="cradle", grip_w=1.0, ease="out", aground=True),
            GrappleKeyframe(0.30, "atk_slam", "vic_flat", (0, 0, None), (0, 0), (0, 34, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="in", aground=True, vground=True),
            # Sprint back to the corner & launch up to top-turnbuckle altitude!
            GrappleKeyframe(0.44, "atk_sprint", "kv_hurt", (0, -34, None), (0, 0), (0, 34, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="out", aground=True, vground=True),
            # Beat 2 — Iconic Double-Finger Sky-Point Pose ("OOOOH YEAH!!")
            GrappleKeyframe(0.56, "atk_sky_point", "kv_daze", (0, -36, 70), (0, 0), (0, 34, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="out", aground=False, vground=True),
            GrappleKeyframe(0.68, "atk_sky_point", "kv_look", (0, -34, 72), (0, 0), (0, 34, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, aground=False, vground=True),
            # Beat 3 — Soaring Horizontal Diving Macho Elbow Drop!
            GrappleKeyframe(0.84, "atk_elbow_fly", "kv_guard", (-4, 4, 62), (72, 22), (0, 34, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="out", aground=False, vground=True),
            # MACHO ELBOW IMPACT (p=1.0): elbow tucked driving straight into sternum!
            GrappleKeyframe(1.00, "atk_elbow_land", "vic_flat", (-4, 24, 14), (82, 18), (0, 34, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="in", aground=True, vground=True),
            GrappleKeyframe(1.16, "atk_elbow_land", "vic_flat", (-12, 22, 14), (72, 10), (0, 34, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="out", aground=True, vground=True, bounce=1.45),
            # Beat 4 — Pop into ready-to-pin crouch beside the flattened victim
            GrappleKeyframe(1.34, "atk_crouch_ready", "vic_flat", (-18, 22, None), (0, 0), (0, 34, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="inout", aground=True, vground=True),
        ),
    ),

    # ULTIMATE WARRIOR — GORILLA PRESS + BIG RUNNING SPLASH
    # Beat 1: Warrior Snarl & Deep Scoop -> Beat 2: Towering 2-Pump Overhead Military Press ->
    # Beat 3: Forward Gorilla Press Drop -> Beat 4: Rope Rebound & Big Running Splash!
    "gorilla_press": GrappleDef(
        move_id="gorilla_press",
        display_name="Gorilla Press",
        category="finisher",
        tier="finisher",
        patterns=(r"GORILLA PRESS",),
        duration_s=2.15,
        damage=10.6,
        stamina_cost=9.5,
        sfx_impact="slam_finisher",
        camera_shake_in=2.90,
        hit_stop_frames=7,
        heavy=True,
        phases=(
            # Beat 1 — Ferocious Warrior Snarl & Deep Scoop
            GrappleKeyframe(0.00, "atk_warrior_snarl", "vic_stand", (0, 0, None), (0, 0), (0, 24, None), (0, 0, 180),
                            grip=None, grip_w=0.0, aground=True, vic_standing=True),
            GrappleKeyframe(0.14, "atk_squat", "vic_bent", (0, 2, None), (0, 0), (0, 19, None), (0, 0, 180),
                            grip="cradle", grip_w=1.0, ease="out", aground=True, vic_standing=True),
            # Beat 2 — Towering Overhead Military Press (Pump 1!)
            GrappleKeyframe(0.28, "atk_press_overhead", "vic_flail", (0, 0, None), (-6, 0), (0, 6, 78), (-90, -8, 90),
                            grip="overhead_press", grip_w=1.0, ease="out", aground=True),
            # Overhead Pump Dip (load knees & elbows)
            GrappleKeyframe(0.38, "atk_press_pump_lo", "vic_flail", (0, 0, None), (-2, 0), (0, 8, 66), (-90, 0, 90),
                            grip="overhead_press", grip_w=1.0, ease="inout", aground=True),
            # Overhead Military Press Pump 2 — Towering Peak Hoist!
            GrappleKeyframe(0.48, "atk_press_overhead", "vic_flail", (0, 0, None), (-8, 0), (0, 6, 82), (-90, -10, 90),
                            grip="overhead_press", grip_w=1.0, ease="out", aground=True),
            # Beat 3 — Forward Gorilla Press Drop flattening opponent dead-center!
            GrappleKeyframe(0.62, "atk_slam", "vic_flat", (0, 2, None), (0, 0), (0, 36, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="in", aground=True, vground=True),
            # Beat 4 — Ultimate Rope Rebound Charge & Big Running Splash!
            GrappleKeyframe(0.76, "atk_sprint", "kv_hurt", (0, -32, None), (0, 0), (0, 36, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="out", aground=True, vground=True),
            GrappleKeyframe(0.88, "atk_splash_air", "kv_guard", (0, 14, 44), (82, 0), (0, 36, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="out", aground=False, vground=True),
            # ULTIMATE SPLASH IMPACT (p=1.0)!
            GrappleKeyframe(1.00, "atk_splash_land", "vic_flat", (0, 26, 18), (86, 0), (0, 36, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="in", aground=True, vground=True),
            GrappleKeyframe(1.16, "atk_splash_land", "vic_flat", (-6, 26, 16), (78, 0), (0, 36, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="out", aground=True, vground=True, bounce=1.45),
            GrappleKeyframe(1.34, "atk_crouch_ready", "vic_flat", (-14, 24, None), (0, 0), (0, 36, 8), (-90, 0, 90),
                            grip=None, grip_w=0.0, ease="inout", aground=True, vground=True),
        ),
    ),

    # SHAWN MICHAELS — SWEET CHIN MUSIC
    # Beat 1: Tuning Up The Band (3 rhythmic mat stomps!) -> Beat 2: Lightning Chin-Height Superkick ->
    # Beat 3: Timber Collapse flat onto back!
    "sweet_chin_music": GrappleDef(
        move_id="sweet_chin_music",
        display_name="Sweet Chin Music",
        category="finisher",
        tier="finisher",
        patterns=(r"SWEET CHIN MUSIC|SUPERKICK",),
        duration_s=1.85,
        damage=10.0,
        stamina_cost=8.5,
        sfx_impact="slam_finisher",
        camera_shake_in=2.75,
        hit_stop_frames=6,
        heavy=True,
        phases=(
            # Beat 1 — Tuning Up The Band (3 rhythmic stomps as groggy victim turns!)
            GrappleKeyframe(0.00, "atk_band_stomp", "vic_dazed_turn", (0, -24, None), (0, 0), (0, 26, None), (0, 0, 180),
                            grip=None, grip_w=0.0, aground=True, vic_standing=True),
            GrappleKeyframe(0.20, "atk_band_crouch", "kv_reel", (0, -24, None), (0, 0), (0, 26, None), (0, 0, 180),
                            grip=None, grip_w=0.0, ease="snap", aground=True, vic_standing=True),
            GrappleKeyframe(0.38, "atk_band_stomp", "kv_stagger", (0, -22, None), (0, 0), (0, 26, None), (0, 0, 180),
                            grip=None, grip_w=0.0, ease="out", aground=True, vic_standing=True),
            GrappleKeyframe(0.54, "atk_band_crouch", "vic_dazed_turn", (0, -22, None), (0, 0), (0, 26, None), (0, 0, 180),
                            grip=None, grip_w=0.0, ease="snap", aground=True, vic_standing=True),
            GrappleKeyframe(0.70, "atk_band_stomp", "kv_reel", (0, -16, None), (0, 0), (0, 26, None), (0, 0, 180),
                            grip=None, grip_w=0.0, ease="out", aground=True, vic_standing=True),
            # Explosive step-in charge!
            GrappleKeyframe(0.86, "atk_sprint", "vic_stand", (0, -2, None), (0, 0), (0, 26, None), (0, 0, 180),
                            grip=None, grip_w=0.0, ease="in", aground=True, vic_standing=True),
            # Beat 2 — SWEET CHIN MUSIC IMPACT (p=1.0): full-extension high superkick straight to the jaw!
            GrappleKeyframe(1.00, "atk_superkick", "vic_chin_whiplash", (0, 6, None), (0, 0), (0, 28, None), (0, 0, 180),
                            grip=None, grip_w=0.0, ease="snap", aground=True, vic_standing=True),
            # Beat 3 — Timber Collapse straight backward flat like a felled tree!
            GrappleKeyframe(1.18, "atk_kneel", "vic_flat", (0, 6, None), (0, 0), (0, 42, 16), (-68, 0, 180),
                            grip=None, grip_w=0.0, ease="in", aground=True, vground=True),
            GrappleKeyframe(1.36, "atk_crouch_ready", "vic_flat", (0, 8, None), (0, 0), (0, 46, 8), (-90, 0, 180),
                            grip=None, grip_w=0.0, ease="out", aground=True, vground=True, bounce=1.15),
        ),
    ),
}

# WRC26.1: two moves the kits throw that had no 3D animation (both men stood in a stance).
_KF = GrappleKeyframe
GRAPPLE_LIBRARY.update({
    "eye_rake": GrappleDef(
        move_id="eye_rake", display_name="Eye Rake", category="strike", tier="weak", patterns=(r"EYE ?RAKE|EYE POKE",),
        duration_s=1.20, damage=2.8, stamina_cost=2.0, sfx_impact="punch_1", camera_shake_in=0.35, hit_stop_frames=2,
        heavy=False,
        phases=(
            _KF(0.00, "atk_stance", "vic_stand", (0, 0, None), (0, 0), (0, 25, None), (0, 0, 180),
                grip="collar", grip_w=1.0, aground=True, vic_standing=True),
            _KF(0.60, "atk_rake_reach", "vic_stand", (0, 1, None), (0, 0), (0, 24, None), (0, 0, 180),
                grip="eyes", grip_w=1.0, ease="out", aground=True, vic_standing=True),
            _KF(1.00, "atk_rake_pull", "vic_face_back", (0, 2, None), (0, 0), (0, 25, None), (0, 0, 180),
                grip="eyes_end", grip_w=1.0, ease="in", aground=True, vic_standing=True),
            _KF(1.45, "atk_plead", "vic_blinded", (0, 0, None), (0, 0), (0, 32, None), (0, 0, 180),
                grip=None, grip_w=0.0, ease="out", aground=True, vic_standing=True),
            _KF(2.10, "atk_plead", "vic_blinded_grope", (0, -2, None), (0, 0), (0, 36, None), (0, 0, 190),
                grip=None, grip_w=0.0, aground=True, vic_standing=True),
        ),
    ),
    "chokehold": GrappleDef(
        move_id="chokehold", display_name="Chokehold", category="strike", tier="strong", patterns=(r"CHOKE ?HOLD|TWO.HANDED CHOKE",),
        duration_s=1.55, damage=3.8, stamina_cost=4.0, sfx_impact="grab", camera_shake_in=0.35, hit_stop_frames=2,
        heavy=False,
        phases=(
            _KF(0.00, "atk_stance", "vic_stand", (0, 0, None), (0, 0), (0, 25, None), (0, 0, 180),
                grip="collar", grip_w=1.0, aground=True, vic_standing=True),
            _KF(0.22, "atk_choke_drive", "vic_choked", (0, 1, None), (0, 0), (0, 25, None), (0, 0, 180),
                grip="choke", grip_w=1.0, ease="out", aground=True, vic_standing=True),
            _KF(0.42, "atk_choke_shake", "vic_choked", (0, 2, None), (0, 0), (0, 24, None), (0, 0, 174),
                grip="choke", grip_w=1.0, aground=True, vic_standing=True),
            _KF(0.60, "atk_choke_drive", "vic_choked", (0, 3, None), (0, 0), (0, 27, None), (0, 0, 186),
                grip="choke", grip_w=1.0, aground=True, vic_standing=True),
            _KF(0.80, "atk_choke_shake", "vic_choked_sag", (0, 4, None), (0, 0), (0, 27, None), (0, 0, 175),
                grip="choke", grip_w=1.0, aground=True, vic_standing=True),
            _KF(1.00, "atk_choke_drive", "vic_choked_sag", (0, 5, None), (0, 0), (0, 29, None), (0, 0, 180),
                grip="choke", grip_w=1.0, aground=True, vic_standing=True),
            _KF(1.14, "atk_choke_shove", "vic_boot_stagger", (0, 6, None), (0, 0), (0, 36, None), (0, 0, 180),
                grip=None, grip_w=0.0, ease="out", aground=True, vic_standing=True),
            _KF(1.32, "atk_stance", "vic_dazed_turn", (0, 6, None), (0, 0), (0, 40, None), (0, 0, 180),
                grip=None, grip_w=0.0, aground=True, vic_standing=True),
        ),
    ),
})
GRAPPLE_LIBRARY.update(FL.build_batch3_to_12_finishers(GrappleDef, GrappleKeyframe))
NAMED = NT.build(GrappleDef, GrappleKeyframe, GRAPPLE_LIBRARY)      # WRC30: moves that borrowed another's animation
GRAPPLE_LIBRARY.update(NAMED)

GRAPPLE_ORDER: Tuple[str, ...] = (
    "body_slam", "vertical_suplex", "ddt", "powerbomb", "piledriver", "german_suplex",
    "backbreaker", "hip_toss", "snapmare", "arm_drag", "spinebuster", "chokeslam",
)
FINISHER_ORDER: Tuple[str, ...] = (
    "atomic_leg_drop", "tombstone_piledriver",
    "macho_elbow_drop", "gorilla_press", "sweet_chin_music",
) + FL.BATCH3_TO_12_ORDER
SUBMISSION_ORDER: Tuple[str, ...] = ("sharpshooter", "sleeper_hold", "boston_crab", "figure_four")

# Match more specific names first (ALL 30 bespoke impact finishers before generic archetypes!)
_MATCH_PRIORITY: Tuple[str, ...] = (
    "tombstone_piledriver", "atomic_leg_drop",
    "macho_elbow_drop", "gorilla_press", "sweet_chin_music",
) + FL.BATCH3_TO_12_ORDER + tuple(NAMED) + (
    "german_suplex", "piledriver", "powerbomb", "ddt", "backbreaker",
    "eye_rake", "chokehold", "chokeslam", "spinebuster", "hip_toss", "snapmare", "arm_drag",
    "vertical_suplex", "body_slam",
)
_COMPILED_PATTERNS = [
    (re.compile("|".join(GRAPPLE_LIBRARY[gid].patterns)), gid)
    for gid in _MATCH_PRIORITY
]


_BY_NAME = {g.display_name.upper(): gid for gid, g in GRAPPLE_LIBRARY.items()}


def match_grapple_id(move_name: str) -> Optional[str]:
    """Resolve a SIM3D move name (e.g. 'BODY SLAM', 'VERTICAL SUPLEX', 'DDT') to a GrappleDef id."""
    up = (move_name or "").upper().strip()
    if not up:
        return None
    if up.lower() in GRAPPLE_LIBRARY:
        return up.lower()
    if up in _BY_NAME:                      # WRC30: a move's own name comes before any pattern
        return _BY_NAME[up]
    for rx, gid in _COMPILED_PATTERNS:
        if rx.search(up):
            return gid
    return None


def get_grapple(move_id: str) -> GrappleDef:
    return GRAPPLE_LIBRARY.get(move_id, GRAPPLE_LIBRARY["body_slam"])


def attacker_ends_down(gdef: GrappleDef) -> bool:
    """True only when the attacker finishes the throw lying/seated on the mat (needing a get-up)."""
    last = gdef.phases[-1]
    return bool(last.atk in ("atk_lying", "atk_sit") or abs(last.arot[0]) >= 45.0)


def evaluate_grapple_endpoints(
    gdef: GrappleDef,
    atk_height: float,
    vic_height: float,
    origin_xf: Tuple[float, float, float, float],
    p: Optional[float] = None,
) -> dict:
    """Lightweight authoritative world endpoints for `gdef` at progress `p` (default `gdef.end_p`).

    Uses the exact same phase interpolation, height scaling, and `_place_in_world` transform as
    `evaluate_grapple_pair` so simulation handoff (`sim_grapple.land_on_choreography`) and live
    3D paired choreography agree to sub-millimeter precision even when a move finishes before `end_p`.
    """
    p_eval = gdef.end_p if p is None else max(0.0, min(float(p), gdef.end_p))
    c = _sample_g(gdef, p_eval)
    sc_a = float(atk_height) / REF_HEIGHT_IN
    sc_v = float(vic_height) / REF_HEIGHT_IN
    sc_pair = 0.5 * (sc_a + sc_v)
    turn_rad = math.radians(c["turn"])
    ox, oy, oz, of = origin_xf
    frame = (ox, oy, oz, of + turn_rad)
    apos = (c["apos"][0] * sc_a, c["apos"][1] * sc_a, 0.0)
    vpos = (c["vpos"][0] * sc_pair, c["vpos"][1] * sc_pair, 0.0)
    vrot_x, _, vrot_z = c["vrot"]
    ax, ay, _, af, _ = _place_in_world({}, apos, frame, 0.0)
    vx, vy, _, vf, _ = _place_in_world({}, vpos, frame, vrot_z)
    last = gdef.phases[-1]
    pitch = vrot_x % 360.0
    return {
        "atk_xy": (ax, ay),
        "atk_facing": af,
        "vic_xy": (vx, vy),
        "vic_facing": vf,
        "vground": bool(last.vground),
        "aground": bool(last.aground),
        "down_prone": bool(last.vground and (45.0 < pitch < 135.0)),
    }


# ---------------------------------------------------------------------------
# Core Paired Grapple Evaluator (Real Rig Scale + Dual IK + Flush Floor)
# ---------------------------------------------------------------------------

def _seg_flag_w(fa: bool, fb: bool, k: float) -> float:
    """A key flag as a weight across its segment: held, or eased over the middle half (k 0.25-0.75)."""
    if fa == fb:
        return 1.0 if fa else 0.0
    u = max(0.0, min(1.0, (k - 0.25) / 0.5))
    u = u * u * (3.0 - 2.0 * u)
    return 1.0 - u if fa else u


# WRC23.2: both bodies move on continuous curves through the keys (each key used to be a dead stop), and
# whatever lands at a key arrives there still moving: the mat stops it, not the easing.
HOLD_BY = 0.65                 # share of a segment by which its hold is taken
LANDING_SLOPE = 1.6            # speed on arrival, x the average over the segment
_G_CURVES: Dict[int, tuple] = {}


def _is_landing(a: GrappleKeyframe, b: GrappleKeyframe) -> bool:
    if abs(b.p - 1.0) < 1e-6:
        return True
    za, zb = _pelvis_z(a.vpos, a.vic), _pelvis_z(b.vpos, b.vic)
    ya, yb = _pelvis_z(a.apos, a.atk), _pelvis_z(b.apos, b.atk)
    return bool(b.vground and za - zb > 8.0) or bool((not b.aground or yb < 20.0) and ya - yb > 14.0)


def _pelvis_z(pos, pose: str) -> float:
    return float(pos[2]) if pos[2] is not None else float(_base_pose(pose)["pelvis"][2])


def _g_curves(gdef: GrappleDef):
    c = _G_CURVES.get(id(gdef))
    if c is not None and c[0] is gdef:
        return c
    ph = gdef.phases
    an, vn = list(_base_pose(ph[0].atk)), list(_base_pose(ph[0].vic))
    rows = []
    for q in ph:
        A, V = _base_pose(q.atk), _base_pose(q.vic)
        rows.append([x for n in an for x in A[n]] + [x for n in vn for x in V[n]]
                    + [q.apos[0], q.apos[1], _pelvis_z(q.apos, q.atk), q.arot[0], q.arot[1],
                       q.vpos[0], q.vpos[1], _pelvis_z(q.vpos, q.vic), q.vrot[0], q.vrot[1], q.vrot[2], q.turn])
    t, y = np.array([q.p for q in ph], dtype=np.float64), np.array(rows, dtype=np.float64)
    # pitch turns the short way (180 to -90 is a quarter turn onto the back, not three quarters upright)
    y[:, -4] = np.unwrap(y[:, -4], period=360.0)
    right = pchip_tangents(t, y)
    right[[i for i, q in enumerate(ph) if q.settle]] = 0.0
    left = right.copy()
    for i in range(1, len(ph)):
        if _is_landing(ph[i - 1], ph[i]):
            # after the move's own impact the bodies only settle: a topple, not a second slam
            left[i] = (LANDING_SLOPE if t[i] <= 1.0 + 1e-6 else 1.0) * (y[i] - y[i - 1]) / (t[i] - t[i - 1])
    c = (gdef, t, y, left, right, an, vn)
    c = _G_CURVES[id(gdef)] = c + (_beat_curves(gdef, c),)
    return c


def _beat_curves(gdef: GrappleDef, c):
    """WRC38.4: the hand-posed beats as offsets from the move's curves, zero at each of its own keys, or None."""
    beats = KB.BEATS.get(gdef.move_id) if KB.ENABLED else None
    if not beats or gdef is not GRAPPLE_LIBRARY.get(gdef.move_id):
        return None
    _, t, y, left, right, an, vn = c[:7]
    pts = {float(q): np.zeros(y.shape[1]) for q in t}
    na, m = 3 * len(an), 3 * (len(an) + len(vn))
    for b in beats:
        i = min(len(t) - 2, max(0, int(np.searchsorted(t, b.p, side="left")) - 1))
        h = t[i + 1] - t[i]
        at = hermite(y[i], y[i + 1], right[i], left[i + 1], h, (b.p - t[i]) / h)
        d = np.zeros(y.shape[1])
        for name, w, order, o in ((b.atk, b.aw, an, 0), (b.vic, b.vw, vn, na)):
            if name and w:
                P_ = _base_pose(name.rstrip("^"))
                now, to = at[o:o + 3 * len(order)], np.array([x for n in order for x in P_[n]])
                k = 3 * order.index("pelvis") + 2            # the pose, on the pelvis height the curve has
                lift = np.zeros(len(to))
                lift[2::3] = now[k] - to[k]
                d[o:o + len(to)] = w * (to + lift - now)
                if name.endswith("^"):                       # above the hips only
                    for j, n in enumerate(order):
                        if n.startswith(("hip", "kn", "an", "to")):
                            d[o + 3 * j:o + 3 * j + 3] = 0.0
        d[m:m + 3], d[m + 3:m + 5], d[m + 5:m + 8], d[m + 8:m + 11] = b.apos, b.arot, b.vpos, b.vrot
        pts[float(b.p)] = d
    bt = np.array(sorted(pts))
    by = np.array([pts[q] for q in bt])
    return bt, by, pchip_tangents(bt, by)


def _sample_g(gdef: GrappleDef, p: float) -> dict:
    """Both poses, pelvis positions, pitches and the turn at progress p."""
    c = _g_curves(gdef)
    _, t, y, left, right, an, vn, beats = c
    p = max(float(t[0]), min(float(t[-1]), float(p)))
    i = min(len(t) - 2, max(0, int(np.searchsorted(t, p, side="left")) - 1))
    h = t[i + 1] - t[i]
    v = hermite(y[i], y[i + 1], right[i], left[i + 1], h, max(0.0, min(1.0, (p - t[i]) / max(1e-9, h))))
    if beats is not None:
        bt, by, bs = beats
        i = min(len(bt) - 2, max(0, int(np.searchsorted(bt, p, side="left")) - 1))
        h = bt[i + 1] - bt[i]
        v = v + hermite(by[i], by[i + 1], bs[i], bs[i + 1], h, max(0.0, min(1.0, (p - bt[i]) / h)))
    v = v.tolist()
    na, m = 3 * len(an), 3 * (len(an) + len(vn))
    return {"atk": {n: (v[3 * j], v[3 * j + 1], v[3 * j + 2]) for j, n in enumerate(an)},
            "vic": {n: (v[na + 3 * j], v[na + 3 * j + 1], v[na + 3 * j + 2]) for j, n in enumerate(vn)},
            "apos": v[m:m + 3], "arot": (v[m + 3], v[m + 4]), "vpos": v[m + 5:m + 8],
            "vrot": (v[m + 8], v[m + 9], v[m + 10]), "turn": v[m + 11]}


def _seg_g(phases: Tuple[GrappleKeyframe, ...], p: float):
    if p <= phases[0].p:
        return phases[0], phases[0], 0.0
    for a, b in zip(phases, phases[1:]):
        if p <= b.p:
            t = ease_g((p - a.p) / max(1e-6, b.p - a.p), "in" if _is_landing(a, b) else "inout")
            return a, b, t
    return phases[-1], phases[-1], 0.0


FACE_HOLD_POSES = {"vic_blinded": 1.0, "vic_blinded_grope": 0.55}     # WRC26.1: hands over his own eyes


def _victim_hands(vic_rig: LiveRig, vic_skin, vic_foot, vf: float, atk_rig: LiveRig, atk_skin, atk_foot, af: float,
                  choke_w: float, face_w: float) -> Optional[dict]:
    """WRC26.1: what the held man does with his own hands: pull at the wrists round his throat, or cover
    his eyes. {side: (figure target, pole)} or None."""
    k = max(choke_w, face_w)
    lh = getattr(vic_rig, "last_hands", None)
    if k <= 1e-3 or not lh:
        return None
    R, sc = FW._rot(vf), vic_rig.height / REF_HEIGHT_IN
    gdz = np.array((0.0, 0.0, float(getattr(vic_rig, "last_ground_dz", 0.0))))
    f = np.asarray(vic_foot, dtype=np.float64)
    head, neck = (_bone_world_pos(vic_rig, vic_skin, vic_foot, vf, b) for b in ("Head", "Neck"))
    up = _unit(head - neck, fallback=(0.0, 0.0, 1.0))
    right = R @ np.array((1.0, 0.0, 0.0))
    fwd = _unit(np.cross(up, right), fallback=(0.0, 1.0, 0.0))
    out = {}
    for side, sgn, other in (("L", -1.0, "Right"), ("R", 1.0, "Left")):
        face = head + up * (3.6 * sc) + fwd * (5.4 * sc) + right * (sgn * 2.0 * sc)
        wrist = _bone_world_pos(atk_rig, atk_skin, atk_foot, af, other + "Hand")
        elbow = _bone_world_pos(atk_rig, atk_skin, atk_foot, af, other + "ForeArm")
        grab = wrist + (elbow - wrist) * 0.3 + right * (sgn * 2.4 * sc) + np.array((0.0, 0.0, 1.0 * sc))
        tgt = R.T @ ((grab if choke_w >= face_w else face) - f) - gdz
        out[side] = (_lerp(np.asarray(lh[side], dtype=np.float64), tgt, k), _unit(np.array((sgn * 0.6, -0.1, -0.8))))
    return out


NON_GROUNDED_POSES = (
    "atk_kneel", "atk_tombstone_kneel", "atk_sit", "atk_lying",
    "atk_legdrop_air", "atk_legdrop_land", "atk_sky_point",
    "atk_elbow_fly", "atk_elbow_land", "atk_splash_air", "atk_splash_land",
    "atk_crouch_ready", "atk_superkick", "atk_band_stomp", "atk_knee_drive",
) + tuple(FL.NON_GROUNDED_FINISHER_POSES)


def _boot_path(gdef: GrappleDef, role: str, scale: float):
    """WRC38.3: p -> (x, y, heading, on his feet, load) of the attacker / victim in the move's frame."""
    def path(p: float):
        a, b, k = _seg_g(gdef.phases, p)
        c = _sample_g(gdef, p)
        turn = math.radians(c["turn"])
        x, y = c[role[0] + "pos"][0] * scale, c[role[0] + "pos"][1] * scale
        ct, st = math.cos(turn), math.sin(turn)
        if role == "atk":
            on = (_seg_flag_w(a.aground and a.atk not in NON_GROUNDED_POSES, b.aground and b.atk not in NON_GROUNDED_POSES, k) > 0.0
                  and abs(c["arot"][0]) < 22.0)
            load = max(0.0, min(1.0, (c["vpos"][2] - 40.0) / 20.0))
        else:
            on, load = _seg_flag_w(a.vic_standing, b.vic_standing, k) > 0.0, 0.0
            turn += math.radians(c["vrot"][2])
        return x * ct - y * st, x * st + y * ct, turn, on, load
    return path


def _boots(gdef: GrappleDef, role: str, rig: LiveRig, scale: float, base: dict, p: float) -> dict:
    path = _boot_path(gdef, role, scale)
    return MB.boots((id(gdef), role, rig.legend, round(scale, 4)), path, base, max(0.2, gdef.duration_s), gdef.end_p, p, path(p)[:3])


def evaluate_grapple_pair(
    gdef: GrappleDef,
    p: float,
    atk_rig: LiveRig,
    vic_rig: LiveRig,
    origin_xf: Tuple[float, float, float, float],
    floor_z: float,
    t_clock: float = 0.0,
    grip_state: Optional[dict] = None,
) -> dict:
    """Evaluate synchronized biomechanical poses, hands IK, feet IK, and skinned matrices for BOTH rigs.

    `grip_state` (WRC6.6 review): a dict kept for one move; with it each gripping hand stays on the
    victim's skin where it took hold instead of re-picking the nearest skin every frame.

    `origin_xf = (ax, ay, az, afacing_rad)` is the attacker's world root at grapple start.
    Returns dict with keys:
      `atk_foot`, `atk_facing`, `atk_joints`, `atk_hands`, `atk_feet`, `atk_skin`,
      `vic_foot`, `vic_facing`, `vic_joints`, `vic_hands`, `vic_feet`, `vic_skin`,
      `grip_name`, `grip_w`, `impact_now`
    """
    p = max(0.0, float(p))
    a, b, k = _seg_g(gdef.phases, p)          # k: the keys' flags and weights
    c = _sample_g(gdef, p)
    beat = quiet = None
    if MB.ENABLED:                             # WRC38.3: the body between the keys
        beat = MB.Beat(gdef, min(p, gdef.end_p))
        quiet = 1.0 - MB._sm(MB.overlap(gdef, c, beat) / MB.QUIET_IN_S)
        if beat.since is not None:
            quiet *= MB._sm((beat.since - 0.1) / 0.4)
        quiet *= beat.free
    # hands take a new hold a little before the key (they need the last fifth to settle on the skin)
    kh = k
    if b.grip is not None and b.p > a.p:
        kh = max(k, ease_g((p - a.p) / (HOLD_BY * (b.p - a.p))))
    # the move's step since the last frame (None: first frame, a seek, or no memory)
    dp = None
    if grip_state is not None and grip_state.get("_tp") is not None and 0.0 <= p - grip_state["_tp"] <= 0.1:
        dp = p - grip_state["_tp"]
    if grip_state is not None:
        grip_state["_tp"] = p

    # Height scaling factor so cruiserweight vs powerhouse maintains realistic separation & lift clearance
    sc_a = atk_rig.height / REF_HEIGHT_IN
    sc_v = vic_rig.height / REF_HEIGHT_IN
    sc_pair = 0.5 * (sc_a + sc_v)

    # Interpolate upright base poses
    aj_raw, vj_raw = c["atk"], c["vic"]
    arot, vrot = c["arot"], c["vrot"]
    turn_rad = math.radians(c["turn"])

    # Pelvis positions (scaled gracefully to pair proportions)

    apos = (
        c["apos"][0] * sc_a,
        c["apos"][1] * sc_a,
        c["apos"][2] * sc_a,
    )
    vpos_z_raw = c["vpos"][2]
    # Cap lifted victim altitude to attacker's own scale so smaller attackers never hoist beyond overhead reach
    lift_w = max(0.0, min(1.0, (vpos_z_raw - 34.0) / 16.0))          # blended in (a switch at 42 in stepped)
    sc_v_z = sc_pair + (min(sc_a, sc_pair) - sc_pair) * lift_w
    vpos = (
        c["vpos"][0] * sc_pair,
        c["vpos"][1] * sc_pair,
        vpos_z_raw * sc_v_z,
    )

    # WRC21.2: Load-bearing lift physics — when hoisting an opponent high, attacker's knees bend & brace
    # wider, hips drop into the load with subtle muscular exertion sway, and the airborne victim exhibits
    # natural gravity sag & subtle limb struggle instead of hanging like a rigid plank.
    aground_w = (1.0 if a.aground else 0.0) * (1.0 - k) + (1.0 if b.aground else 0.0) * k
    # WRC6.6 review: the attacker's standing is a weight too (the pitch and the keys' flags switched
    # the planted boots on and off: 5-23 in boot pops)
    stand_a = _seg_flag_w(a.aground, b.aground, k) * max(0.0, min(1.0, (28.0 - abs(arot[0])) / 6.0))
    atk_standing = stand_a >= 0.5
    lift_load = 0.0
    if stand_a > 0.0 and vpos[2] > 40.0 * sc_a:
        lift_load = stand_a * max(0.0, min(1.0, (vpos[2] - 40.0 * sc_a) / (26.0 * sc_a)))
        aj_raw = P._upper_shift(aj_raw, dy=-2.6 * lift_load, dz=-1.6 * lift_load)
        aj_raw = {n: list(v) for n, v in aj_raw.items()}
        # Compress hips into athletic load-bearing squat (lower apos Z so pelvis drops in world space
        # while planted feet stay anchored on the mat!) + organic muscular exertion sway
        hip_drop = 2.4 * lift_load
        apos = (apos[0], apos[1], apos[2] - hip_drop * sc_a)
        sway_x = 0.55 * lift_load * math.sin(t_clock * 7.5 + p * 6.0)
        sway_z = 0.22 * lift_load * math.cos(t_clock * 11.0 + p * 4.0)
        for n in ("belly", "chest", "neck", "head", "shL", "shR", "elL", "elR", "haL", "haR"):
            aj_raw[n][0] += sway_x
            aj_raw[n][2] += sway_z
        # Keep ankles near mat relative to dropped pelvis & bend/brace knees outward under load
        for ft_k in ("anL", "anR", "toL", "toR"):
            aj_raw[ft_k][2] += hip_drop
        aj_raw["knL"][0] -= 0.65 * lift_load
        aj_raw["knR"][0] += 0.65 * lift_load
        for kn_k in ("knL", "knR"):
            aj_raw[kn_k][1] += 1.55 * lift_load
            aj_raw[kn_k][2] += 0.35 * hip_drop

    vground_preview = (1.0 if a.vground else 0.0) * (1.0 - k) + (1.0 if b.vground else 0.0) * k
    vstand_preview = (1.0 if a.vic_standing else 0.0) * (1.0 - k) + (1.0 if b.vic_standing else 0.0) * k
    if vground_preview < 0.25 and vstand_preview < 0.25 and vpos[2] > 42.0 * sc_v:
        air_w = (1.0 - vground_preview * 4.0) * (1.0 - vstand_preview * 4.0) * max(
            0.0, min(1.0, (vpos[2] - 42.0 * sc_v) / (18.0 * sc_v))
        )
        if air_w > 0.05:
            vj_raw = {n: list(v) for n, v in vj_raw.items()}
            strug = math.sin(t_clock * 8.5 + p * 7.5)
            strug2 = math.cos(t_clock * 6.2 + p * 5.0)
            # Subtle alive arm flail & knee gravity sag while suspended (length-safe offsets)
            for sgn, s_ in ((-1.0, "L"), (1.0, "R")):
                vj_raw["ha" + s_][0] += sgn * 0.9 * air_w * strug
                vj_raw["ha" + s_][2] += 1.1 * air_w * (strug if sgn < 0 else -strug)
                vj_raw["el" + s_][2] += 0.55 * air_w * (strug if sgn < 0 else -strug)
                vj_raw["kn" + s_][1] += 0.85 * air_w * (0.5 + 0.5 * (strug2 if sgn < 0 else -strug2))
                vj_raw["an" + s_][1] -= 0.65 * air_w * (0.5 + 0.5 * (strug2 if sgn < 0 else -strug2))

    atk_boots = vic_boots = None
    if beat is not None:
        held = 1.0 - max(vground_preview * 0.4, 0.35 * vstand_preview)
        aj_raw = MB.strain(aj_raw, t_clock, quiet, lift_load, 0.1, 0.0,
                           0.0 if beat.since is None else MB._sm(beat.since / 0.6))
        vj_raw = MB.strain(vj_raw, t_clock, quiet, 0.0, 0.6, held)
        if stand_a > 0.0:
            gv = MB.give(beat.since) * stand_a
            if gv > 0.01:
                apos = (apos[0], apos[1], apos[2] - gv)
                aj_raw = dict(aj_raw)
                MB._shift(aj_raw, ("anL", "anR", "toL", "toR"), dz=gv)
                MB._shift(aj_raw, ("head", "neck", "chest", "shL", "shR"), dy=0.5 * gv)
            atk_boots = _boots(gdef, "atk", atk_rig, sc_a, FW._base_feet(atk_rig)[1], p)
            atk_boots = MB.in_reach(atk_boots, FW._base_feet(atk_rig)[1])
            aj_raw = MB.lean_on(aj_raw, atk_boots)
        if vstand_preview > 0.0:
            vic_boots = _boots(gdef, "vic", vic_rig, sc_pair, FW._base_feet(vic_rig)[1], p)
            vj_raw = MB.lean_on(vj_raw, vic_boots)
            # the grip pulls his body in (below): his boots stay where they stood (the pull as of the last frame)
            off = grip_state.get("_pull_off") if grip_state is not None and dp is not None else None
            if off is not None:
                hv = origin_xf[3] + turn_rad + math.radians(vrot[2])
                vic_boots = MB.moved(vic_boots, FW._rot(hv).T @ np.array((-off[0], -off[1], 0.0)) * MB._sm(p * beat.sec / 0.3))
            vic_boots = MB.in_reach(vic_boots, FW._base_feet(vic_rig)[1])
    aj_pel = _rot_fig_about_pelvis(aj_raw, arot[0], arot[1])
    vj_pel = _rot_fig_about_pelvis(vj_raw, vrot[0], vrot[1])
    if beat is not None:
        if beat.since is not None and abs(arot[0]) > 50.0 and apos[2] < 24.0 * sc_a:      # he went down with him
            aj_pel = MB.flop(aj_pel, beat.since, 0.55)
        vj_pel = MB.drag(gdef, vj_raw, vj_pel, beat, _rot_fig_about_pelvis, (1.0 - vstand_preview) * (1.0 - vground_preview))
        if beat.since is not None and vground_preview > 0.5 and abs(vrot[0]) > 50.0:
            vj_pel = MB.flop(vj_pel, beat.since, vground_preview * (1.0 if gdef.heavy else 0.7))

    ox, oy, oz, of = origin_xf
    frame = (ox, oy, floor_z, of + turn_rad)
    ax, ay, _, af, a_j = _place_in_world(aj_pel, apos, frame, 0.0)
    vx, vy, _, vf, v_j = _place_in_world(vj_pel, vpos, frame, vrot[2])

    # Post-impact flat-back mat bounce (1 damped physical bounce on p in [1.0, 1.24])
    bounce_z = 0.0
    if (a.vground or b.vground) and 1.00 < p < 1.24:
        ub = (p - 1.00) / 0.24
        b_env = math.sin(math.pi * ub) * (1.0 - ub)
        amp = max(a.bounce, b.bounce, 0.85)
        bounce_z = 3.2 * amp * b_env * sc_v

    # 1. Pose VICTIM first with exact mesh-aware floor clamping so victim never sinks or hovers!
    # WRC6.6 review: leaving the feet / landing on them is a weight across the segment, not a switch
    # at k = 0.25 / 0.75: the planted boots ease to the keyed legs and the body's lowest point eases
    # off the mat (a switch snapped the legs by up to 50 in and the hips by 8 in in one frame).
    if a.vic_standing and b.vic_standing:
        stand_w = 1.0
    elif a.vic_standing or b.vic_standing:
        u_s = max(0.0, min(1.0, (k - 0.25) / 0.5))
        u_s = u_s * u_s * (3.0 - 2.0 * u_s)
        stand_w = 1.0 - u_s if a.vic_standing else u_s
    else:
        stand_w = 0.0
    vic_standing = stand_w >= 0.5                      # reported / used by the attacker's grip pull
    transition = a.vic_standing != b.vic_standing
    vic_feet = None
    vic_foot = (vx, vy, floor_z)
    if stand_w >= 1.0:
        vic_ground_flag = True
        vbf = vic_boots or FW._base_feet(vic_rig)[1]
        vic_feet = {"L": (vbf["L"][0].copy(), vbf["L"][1].copy(), None),
                    "R": (vbf["R"][0].copy(), vbf["R"][1].copy(), None)}
        vic_skin = vic_rig.skin_mats(v_j, ground=True, feet=vic_feet)
    else:
        vic_ground_flag = False
        if stand_w > 1e-3:
            fk = vic_rig.model_feet(v_j)                         # the keyed legs' boots
            vbf = vic_boots or FW._base_feet(vic_rig)[1]
            vic_feet = {s_: (np.asarray(fk[s_][0]) + (vbf[s_][0] - np.asarray(fk[s_][0])) * stand_w,
                             np.asarray(fk[s_][1]) + (vbf[s_][1] - np.asarray(fk[s_][1])) * stand_w, None)
                        for s_ in ("L", "R")}
        vic_skin = vic_rig.skin_mats(v_j, ground=False, feet=vic_feet)

    # Flush-to-mat clamp for grounded impacts/landings (exact skinned vertex min-Z == floor_z + bounce_z!)
    # the mat takes hold only over the end of a fall (from the start it dragged him down 8 in in a frame)
    if a.vground == b.vground:
        vground_w = 1.0 if a.vground else 0.0
    else:
        near = max(0.0, min(1.0, ((k if b.vground else 1.0 - k) - 0.3) / 0.7))
        vground_w = near * near * (3.0 - 2.0 * near)
    if stand_w < 1.0 and vground_w > 0.05:
        min_z = _mesh_min_z_world(vic_rig, vic_skin, vic_foot, vf)
        corr = (floor_z + bounce_z - min_z) * vground_w
        # Also NEVER allow victim to penetrate beneath the mat even mid-arc!
        if min_z + corr < floor_z:
            corr = floor_z - min_z
        vic_foot = (vx, vy, floor_z + corr)
    elif stand_w < 1.0:
        min_z = _mesh_min_z_world(vic_rig, vic_skin, vic_foot, vf)
        if min_z < floor_z:
            vic_foot = (vx, vy, floor_z + (floor_z - min_z))
    # Leaving the feet / coming back to them: the body's lowest point sits on the mat by the standing
    # weight and eases to the keyed height as it falls to 0.
    if transition and stand_w < 1.0:
        min_z = _mesh_min_z_world(vic_rig, vic_skin, vic_foot, vf)
        vic_foot = (vic_foot[0], vic_foot[1], vic_foot[2] + (floor_z - min_z) * stand_w)

    # 2. Compute ATTACKER grounded feet & continuous dual-character Surface-Socket Hand IK!
    atk_feet = None
    plant_w = (_seg_flag_w(a.aground and a.atk not in NON_GROUNDED_POSES, b.aground and b.atk not in NON_GROUNDED_POSES, k)
               * max(0.0, min(1.0, (22.0 - abs(arot[0])) / 6.0)))
    if grip_state is not None:
        # planted boots let go / take hold over at least 0.08 of the move: a fast pitch crossed the
        # 6-degree window in one frame and the boots snapped 15-25 in
        prev_pw = grip_state.get("_plant")
        if prev_pw is not None and dp is not None:
            lim = dp / 0.08
            plant_w = max(prev_pw - lim, min(prev_pw + lim, plant_w))
        grip_state["_plant"] = plant_w
    atk_ground_flag = plant_w >= 1.0
    if plant_w > 1e-3:
        abf = atk_boots or FW._base_feet(atk_rig)[1]
        # Slightly wider athletic base during heavy lifts/slams (blended smoothly with lift_load!)
        wide = ("atk_squat", "atk_slam", "atk_press_overhead", "atk_press_pump_lo")
        wid_scale = 1.0 + 0.15 * _lerp(1.0 if a.atk in wide else 0.0, 1.0 if b.atk in wide else 0.0, k) + 0.14 * lift_load
        aL, tL = abf["L"][0].copy(), abf["L"][1].copy()
        aR, tR = abf["R"][0].copy(), abf["R"][1].copy()
        aL[0] *= wid_scale
        tL[0] *= wid_scale
        aR[0] *= wid_scale
        tR[0] *= wid_scale
        if plant_w < 1.0:
            fk = atk_rig.model_feet(a_j)                         # the keyed legs' boots
            mix = lambda f, t: np.asarray(f) + (t - np.asarray(f)) * plant_w
            aL, tL = mix(fk["L"][0], aL), mix(fk["L"][1], tL)
            aR, tR = mix(fk["R"][0], aR), mix(fk["R"][1], tR)
        atk_feet = {"L": (aL, tL, None), "R": (aR, tR, None)}

    grip_w = _lerp(a.grip_w, b.grip_w, kh)
    atk_foot = (ax, ay, floor_z)

    # Pre-pose attacker (without hands) to obtain exact post-grounded floor height & real model shoulders!
    pre_skin = atk_rig.skin_mats(a_j, ground=atk_ground_flag, feet=atk_feet)
    atk_gdz = float(getattr(atk_rig, "last_ground_dz", 0.0))
    lh = getattr(atk_rig, "last_hands", None)
    nat_hands = {s_: np.asarray(lh[s_], dtype=np.float64).copy() for s_ in ("L", "R")} if lh else None
    aground_w = (1.0 if a.aground else 0.0) * (1.0 - k) + (1.0 if b.aground else 0.0) * k
    if not atk_ground_flag:
        min_az = _mesh_min_z_world(atk_rig, pre_skin, atk_foot, af)
        if max(aground_w, plant_w) > 0.05:
            corr_a = (floor_z - min_az) * max(aground_w, plant_w)
            if min_az + corr_a < floor_z:
                corr_a = floor_z - min_az
            atk_foot = (ax, ay, floor_z + corr_a)
        elif min_az < floor_z:
            atk_foot = (ax, ay, floor_z + (floor_z - min_az))

    R_atk = FW._rot(af)
    Rt_atk = R_atk.T
    af_arr = np.asarray(atk_foot, dtype=np.float64)
    gdz_vec = np.array((0.0, 0.0, atk_gdz), dtype=np.float64)
    shL_w = _bone_world_pos(atk_rig, pre_skin, atk_foot, af, "LeftArm")
    shR_w = _bone_world_pos(atk_rig, pre_skin, atk_foot, af, "RightArm")
    atk_sh_fig = {
        "L": Rt_atk @ (shL_w - af_arr) - gdz_vec,
        "R": Rt_atk @ (shR_w - af_arr) - gdz_vec,
    }

    # Bounded paired reach alignment: if victim socket exceeds attacker arm reach during full grip,
    # pull airborne/carried victim smoothly into reachable range (never sinking beneath floor_z).
    atk_hands, raw_sockets = _attacker_grip_hands(
        atk_rig, a_j, atk_foot, af,
        a.grip, b.grip, kh, grip_w,
        vic_rig, vic_skin, vic_foot, vf,
        atk_ground_dz=atk_gdz,
        atk_sh_fig=atk_sh_fig,
        nat_hands=nat_hands,
        memo=grip_state,
    )
    # WRC6.5: close the whole gap (was 55 % in one pass, capped 8 / 18 in): up to three passes, so a
    # full grip's hands land on the victim's body within about 3 cm
    passes = 0
    vf_keyed = vic_foot
    # faded in by the grip's weight and out as the victim is laid on the mat (thresholds at 0.65 /
    # 0.5 dropped a carried body 33 in in one frame)
    u_g = max(0.0, min(1.0, (grip_w - 0.5) / 0.35))
    lay = (1.0 if a.vground else 0.0) * (1.0 - k) + (1.0 if b.vground else 0.0) * k
    u_v = max(0.0, min(1.0, 1.0 - lay / 0.6))
    pull_w = (u_g * u_g * (3.0 - 2.0 * u_g)) * (u_v * u_v * (3.0 - 2.0 * u_v))
    while raw_sockets is not None and pull_w > 1e-3 and passes < PULL_PASSES:
        passes += 1
        pull_vec = np.zeros(3, dtype=np.float64)
        n_over = 0
        for side, sh_w in (("L", shL_w), ("R", shR_w)):
            dv = raw_sockets[side] - sh_w
            dist = float(np.linalg.norm(dv))
            reach = atk_rig.arm_reach(side) * 0.95
            if dist > reach and dist > 1e-6:
                cap = 30.0 - 16.0 * stand_w
                excess = min(dist - reach, cap)
                pull_vec += (-dv / dist) * excess * 0.6 * pull_w     # summed, never averaged: continuous in time
                n_over += 1
        if n_over == 0:
            break
        pull_vec[2] *= 1.0 - stand_w   # a standing victim's boots stay on the mat: only close the horizontal gap
        if pull_vec[2] < 0.0:
            pull_vec[2] *= 0.5         # a hoisted body comes down only half as far: lifts keep their height
        if float(np.linalg.norm(pull_vec)) <= 0.25:
            break
        cand_vf = (vic_foot[0] + float(pull_vec[0]), vic_foot[1] + float(pull_vec[1]), vic_foot[2] + float(pull_vec[2]))
        min_z2 = _mesh_min_z_world(vic_rig, vic_skin, cand_vf, vf)
        if min_z2 < floor_z:
            cand_vf = (cand_vf[0], cand_vf[1], cand_vf[2] + (floor_z - min_z2))
        vic_foot = cand_vf
        atk_hands, raw_sockets = _attacker_grip_hands(
            atk_rig, a_j, atk_foot, af,
            a.grip, b.grip, kh, grip_w,
            vic_rig, vic_skin, vic_foot, vf,
            atk_ground_dz=atk_gdz,
            atk_sh_fig=atk_sh_fig,
            nat_hands=nat_hands,
            memo=grip_state,
        )

    # WRC25.2: his weight lies beside the lifter's head, never through it
    if HEAD_CLEAR and grip_w > 0.05:
        head_w = _bone_world_pos(atk_rig, pre_skin, atk_foot, af, "Head") + np.array((0.0, 0.0, HEAD_UP_IN * sc_a * stand_a))
        clr = _clear_of_head(vic_rig, vic_skin, vic_foot, vf, head_w, R_atk @ np.array((0.0, 1.0, 0.0)), stand_w)
        clr = clr * min(1.0, grip_w / 0.4)
        if float(np.linalg.norm(clr)) > 0.05:
            cand_vf = tuple(float(x) for x in np.asarray(vic_foot, dtype=np.float64) + clr)
            min_z2 = _mesh_min_z_world(vic_rig, vic_skin, cand_vf, vf)
            if min_z2 < floor_z:
                cand_vf = (cand_vf[0], cand_vf[1], cand_vf[2] + (floor_z - min_z2))
            vic_foot = cand_vf
            atk_hands, raw_sockets = _attacker_grip_hands(
                atk_rig, a_j, atk_foot, af, a.grip, b.grip, kh, grip_w,
                vic_rig, vic_skin, vic_foot, vf, atk_ground_dz=atk_gdz, atk_sh_fig=atk_sh_fig,
                nat_hands=nat_hands, memo=grip_state)

    # WRC46: his own head goes past the thrower's body, not through it
    way = HP.shift(gdef.move_id, p) if gdef is GRAPPLE_LIBRARY.get(gdef.move_id) else None
    if way is not None and float(np.abs(way).max()) > 0.02:
        cand_vf = tuple(float(x) for x in np.asarray(vic_foot, dtype=np.float64) + R_atk @ (way * sc_pair))
        min_z2 = _mesh_min_z_world(vic_rig, vic_skin, cand_vf, vf)
        if min_z2 < floor_z:
            cand_vf = (cand_vf[0], cand_vf[1], cand_vf[2] + (floor_z - min_z2))
        vic_foot = cand_vf
        atk_hands, raw_sockets = _attacker_grip_hands(
            atk_rig, a_j, atk_foot, af, a.grip, b.grip, kh, grip_w,
            vic_rig, vic_skin, vic_foot, vf, atk_ground_dz=atk_gdz, atk_sh_fig=atk_sh_fig,
            nat_hands=nat_hands, memo=grip_state)

    # WRC6.5: a full grip holds skin: each hand goes to the reachable skin point nearest its socket
    # (an out-of-reach socket left the hand hanging short of the body)
    if grip_state is not None:
        # the pull moves the victim no faster than 2 in per 0.01 of the move
        off = np.asarray(vic_foot, dtype=np.float64) - np.asarray(vf_keyed, dtype=np.float64)
        prev_off = grip_state.get("_pull_off")
        if prev_off is not None and dp is not None:
            d_off = off - prev_off
            lim = max(0.3, PULL_RATE * dp)
            n_off = float(np.linalg.norm(d_off))
            if n_off > lim:
                off = prev_off + d_off * (lim / n_off)
                cand_vf = tuple(float(x) for x in np.asarray(vf_keyed, dtype=np.float64) + off)
                min_z2 = _mesh_min_z_world(vic_rig, vic_skin, cand_vf, vf)
                if min_z2 < floor_z:
                    cand_vf = (cand_vf[0], cand_vf[1], cand_vf[2] + (floor_z - min_z2))
                    off = np.asarray(cand_vf) - np.asarray(vf_keyed, dtype=np.float64)
                vic_foot = cand_vf
                atk_hands, raw_sockets = _attacker_grip_hands(
                    atk_rig, a_j, atk_foot, af, a.grip, b.grip, kh, grip_w,
                    vic_rig, vic_skin, vic_foot, vf, atk_ground_dz=atk_gdz, atk_sh_fig=atk_sh_fig,
                    nat_hands=nat_hands, memo=grip_state)
        grip_state["_pull_off"] = off

    skin_w = max(0.0, min(1.0, (grip_w - 0.4) / 0.35))
    if SKIN_GRIP and raw_sockets is not None and skin_w > 1e-3:
        over = {}
        surf = None
        for side, sh_w in (("L", shL_w), ("R", shR_w)):
            reach = atk_rig.arm_reach(side) * 0.95
            if surf is None:
                surf = surface_world(vic_rig, vic_skin, vic_foot, vf)
            g = _reachable_grip(raw_sockets[side], sh_w, reach, surf)
            if g is not None and grip_state is not None:
                g = _tracked_grip(grip_state, side, g, surf, p, sh_w, reach, b.p)
            if g is not None:
                # the socket's spot, moved onto the skin (sockets are authored a little off the body);
                # faded by the grip's weight so letting go is not a jump
                over[side] = raw_sockets[side] + (g - raw_sockets[side]) * skin_w
        if grip_state is not None and "_p_next" in grip_state:
            grip_state["_p"] = grip_state.pop("_p_next")
        if over:
            atk_hands, raw_sockets = _attacker_grip_hands(
                atk_rig, a_j, atk_foot, af,
                a.grip, b.grip, kh, grip_w,
                vic_rig, vic_skin, vic_foot, vf,
                atk_ground_dz=atk_gdz,
                atk_sh_fig=atk_sh_fig,
                nat_hands=nat_hands,
                memo=grip_state,
                override_w=over,
            )

    atk_skin = atk_rig.skin_mats(a_j, ground=atk_ground_flag, feet=atk_feet, hands=atk_hands)

    vic_hands = _victim_hands(
        vic_rig, vic_skin, vic_foot, vf, atk_rig, atk_skin, atk_foot, af,
        _lerp(float(a.grip == "choke"), float(b.grip == "choke"), kh) * min(1.0, grip_w),
        _lerp(FACE_HOLD_POSES.get(a.vic, 0.0), FACE_HOLD_POSES.get(b.vic, 0.0), k))
    if vic_hands is not None:
        vic_skin = vic_rig.skin_mats(v_j, ground=vic_ground_flag, feet=vic_feet, hands=vic_hands)

    # Final safety floor check if hand IK shifted lowest vertex slightly below floor_z
    if not atk_ground_flag:
        min_az2 = _mesh_min_z_world(atk_rig, atk_skin, atk_foot, af)
        if min_az2 < floor_z:
            atk_foot = (atk_foot[0], atk_foot[1], atk_foot[2] + (floor_z - min_az2))

    # Measure final rendered per-hand world-space IK & socket error for telemetry / gates
    debug_hands = {}
    if atk_hands is not None:
        gdz_final = np.array((0.0, 0.0, float(getattr(atk_rig, "last_ground_dz", 0.0))), dtype=np.float64)
        af_final = np.asarray(atk_foot, dtype=np.float64)
        for side, bn in (("L", "LeftHand"), ("R", "RightHand")):
            hw = _bone_world_pos(atk_rig, atk_skin, atk_foot, af, bn)
            ik_tgt_w = R_atk @ (np.asarray(atk_hands[side][0], dtype=np.float64) + gdz_final) + af_final
            sock_w = raw_sockets[side] if raw_sockets is not None else ik_tgt_w
            debug_hands[side] = {
                "hand_w": hw,
                "ik_target_w": ik_tgt_w,
                "socket_w": sock_w,
                "ik_err_in": float(np.linalg.norm(hw - ik_tgt_w)),
                "socket_err_in": float(np.linalg.norm(hw - sock_w)),
            }

    return {
        "atk_foot": atk_foot,
        "atk_facing": af,
        "atk_joints": a_j,
        "atk_hands": atk_hands,
        "atk_feet": atk_feet,
        "atk_skin": atk_skin,
        "atk_ground": atk_ground_flag,
        "vic_foot": vic_foot,
        "vic_facing": vf,
        "vic_joints": v_j,
        "vic_hands": vic_hands,
        "vic_feet": vic_feet,
        "vic_skin": vic_skin,
        "vic_ground": vic_ground_flag,
        "grip_name": b.grip if k > 0.5 else a.grip,
        "grip_w": grip_w,
        "impact_now": abs(p - gdef.impact_p) <= 0.03,
        "debug_hands": debug_hands,
    }


# ---------------------------------------------------------------------------
# Upgraded Collar-and-Elbow Lock-Up & 4 Live 3D Submission Holds
# ---------------------------------------------------------------------------

def evaluate_lockup_pair(
    rig1: LiveRig,
    rig2: LiveRig,
    center_xy: Tuple[float, float],
    ang: float,
    floor_z: float,
    t_clock: float,
    push: float = 0.0,
) -> dict:
    """Biomechanical collar-and-elbow lock-up with height-adaptive grip IK & anatomical elbow poles."""
    from render3d import alive
    sc_pair = 0.5 * (rig1.height + rig2.height) / REF_HEIGHT_IN
    gap = 25.5 * sc_pair
    ux, uy = math.cos(ang), math.sin(ang)
    shift = 2.6 * push
    mx, my = center_xy

    bodies = []
    for rig, sign in ((rig1, -1.0), (rig2, 1.0)):
        role = -sign
        foot = (mx + ux * (sign * gap * 0.5 + shift), my + uy * (sign * gap * 0.5 + shift), floor_z)
        facing = ang if sign < 0 else ang + math.pi
        base, bfeet = FW._base_feet(rig)
        j = {n: list(v) for n, v in base.items()}
        lean = math.radians(17.0 + 7.0 * push * role)
        alive._pitch_about(j, alive.UPPER, j["pelvis"], lean)
        for n in ("head", "neck"):
            j[n][0] -= 2.4
        for n in ("pelvis", "belly", "hipL", "hipR"):
            j[n][1] -= 1.4 + 0.9 * push * role
        feet = {
            "L": (bfeet["L"][0] + np.array((-1.5, 4.5, 0.0)), bfeet["L"][1] + np.array((-1.5, 4.5, 0.0)), None),
            "R": (bfeet["R"][0] + np.array((1.5, -4.5, 0.0)), bfeet["R"][1] + np.array((1.5, -4.5, 0.0)), None),
        }
        skin0 = rig.skin_mats(j, ground=True, feet=feet)
        bodies.append((rig, j, feet, foot, facing, skin0))

    out = []
    for i, (rig, j, feet, foot, facing, _) in enumerate(bodies):
        orig_o, _, _, ofoot, ofacing, oskin = bodies[1 - i]
        o_neck = _bone_world_pos(orig_o, oskin, ofoot, ofacing, "Neck")
        o_elL = _bone_world_pos(orig_o, oskin, ofoot, ofacing, "LeftForeArm")
        o_back = np.array((-math.cos(ofacing), -math.sin(ofacing), 0.0))
        Rt = FW._rot(facing).T
        fo = np.asarray(foot, dtype=np.float64)
        wL = Rt @ (o_neck + o_back * 2.4 + np.array((0.0, 0.0, 1.0)) - fo)
        wR = Rt @ (o_elL - fo)
        pL = _unit(np.array((-0.72, -0.15, -0.68)))
        pR = _unit(np.array((0.72, -0.15, -0.68)))
        hands = {"L": (wL, pL), "R": (wR, pR)}
        skin = rig.skin_mats(j, ground=True, feet=feet, hands=hands, look=(math.radians(22.0), -0.10))
        out.append({
            "foot": foot, "facing": facing, "joints": j, "feet": feet, "hands": hands,
            "look": (math.radians(22.0), -0.10), "skin": skin,
        })
    return {"p1": out[0], "p2": out[1]}


def evaluate_submission_pair(
    sub_id: str,
    atk_rig: LiveRig,
    vic_rig: LiveRig,
    vic_xy: Tuple[float, float],
    vic_facing: float,
    floor_z: float,
    t_clock: float,
    hold_elapsed: float = 1.5,
    near_rope: bool = False,
) -> dict:
    """Evaluate any of the 4 live 3D submission holds with real dual-rig surface-socket IK:
      - `sharpshooter`
      - `sleeper_hold`
      - `boston_crab`
      - `figure_four`
    """
    from render3d.alive import UPPER, _pitch_about
    sub_key = sub_id.lower()
    crank = 0.5 + 0.5 * math.sin(t_clock * 2.5)
    vx, vy = vic_xy
    vfoot = (vx, vy, floor_z)
    ux, uy = math.cos(vic_facing), math.sin(vic_facing)

    if sub_key == "sleeper_hold":
        # 3-Beat Choreographed Sleeper Hold / Million Dollar Dream (DiBiase & Brutus Beefcake!)
        # Beat 1 (0.00..0.45s): Spin behind standing/kneeling victim & hook Cobra Clutch / Sleeper wrap
        # Beat 2 (0.45..1.00s): Drag victim smoothly down to the mat onto one knee
        # Beat 3 (1.00s+):      Deep wrenching crank & gradual fade as victim paws weakly at the arm
        t_sub = max(0.0, float(hold_elapsed))
        v_stand = P.pose(lean=10, legs=((14, 22), (2, 16)), arms=((62, 34, 68), (52, 30, 56)), stance_w=7, ground=True)
        v_seat = {n: list(v) for n, v in P.getup(P.GETUP_SEATED).items()}
        if t_sub < 0.45:
            k1 = ease_g(t_sub / 0.45, "inout")
            vj = {n: list(v) for n, v in v_stand.items()}
            _pitch_about(vj, UPPER, list(vj["pelvis"]), math.radians(-12.0 * k1))
            vskin = vic_rig.skin_mats(vj, ground=True)
            vfoot = (vx, vy, floor_z)
            pel_w = _bone_world_pos(vic_rig, vskin, vfoot, vic_facing, "Hips")
            afoot = (float(pel_w[0] - ux * (20.0 - 6.0 * k1)), float(pel_w[1] - uy * (20.0 - 6.0 * k1)), floor_z)
            aj = {n: list(v) for n, v in P.pose(lean=16.0 - 10.0 * k1, legs=((22, 34), (4, 24)),
                                                arms=((74, 34, 64), (74, 34, 64)), stance_w=8.5, ground=True).items()}
            atk_rig.skin_mats(aj, ground=True)
            ahands, _ = _attacker_grip_hands(atk_rig, aj, afoot, vic_facing, "sleeper", "sleeper", 0.0, 0.4 + 0.6 * k1,
                                             vic_rig, vskin, vfoot, vic_facing,
                                             atk_ground_dz=float(getattr(atk_rig, "last_ground_dz", 0.0)))
            askin = atk_rig.skin_mats(aj, ground=True, hands=ahands)
            return {"atk_foot": afoot, "atk_facing": vic_facing, "atk_joints": aj, "atk_hands": ahands,
                    "atk_feet": None, "atk_skin": askin, "atk_ground": True,
                    "vic_foot": vfoot, "vic_facing": vic_facing, "vic_joints": vj, "vic_hands": None,
                    "vic_feet": None, "vic_skin": vskin, "vic_ground": True}
        if t_sub < 1.00:
            k2 = ease_g((t_sub - 0.45) / 0.55, "inout")
            vj = {n: list(v) for n, v in P.lerp_pose(v_stand, v_seat, k2).items()}
            _pitch_about(vj, UPPER, list(vj["pelvis"]), math.radians(-12.0))
            vskin = vic_rig.skin_mats(vj, ground=False)
            min_vz = _mesh_min_z_world(vic_rig, vskin, vfoot, vic_facing)
            vfoot = (vx, vy, floor_z + (floor_z - min_vz))
            pel_w = _bone_world_pos(vic_rig, vskin, vfoot, vic_facing, "Hips")
            afoot = (float(pel_w[0] - ux * 14.0), float(pel_w[1] - uy * 14.0), floor_z)
            a_st = P.pose(lean=8, legs=((22, 34), (4, 24)), arms=((74, 34, 64), (74, 34, 64)), stance_w=8.5, ground=True)
            a_kn = P.pose(lean=14, legs=((84, 92), (6, 100)), arms=((60, 40, 30), (60, 40, 30)), stance_w=6.5, ground=True)
            aj = {n: list(v) for n, v in P.lerp_pose(a_st, a_kn, k2).items()}
            atk_rig.skin_mats(aj, ground=True)
            ahands, _ = _attacker_grip_hands(atk_rig, aj, afoot, vic_facing, "sleeper", "sleeper", 0.0, 1.0,
                                             vic_rig, vskin, vfoot, vic_facing,
                                             atk_ground_dz=float(getattr(atk_rig, "last_ground_dz", 0.0)))
            askin = atk_rig.skin_mats(aj, ground=True, hands=ahands)
            return {"atk_foot": afoot, "atk_facing": vic_facing, "atk_joints": aj, "atk_hands": ahands,
                    "atk_feet": None, "atk_skin": askin, "atk_ground": True,
                    "vic_foot": vfoot, "vic_facing": vic_facing, "vic_joints": vj, "vic_hands": None,
                    "vic_feet": None, "vic_skin": vskin, "vic_ground": False}
        fade = min(1.0, max(0.0, t_sub - 1.00) / 5.5)
        vj = v_seat
        _pitch_about(vj, UPPER, list(vj["pelvis"]), math.radians(-10.0 + 16.0 * fade - 6.0 * crank))
        if near_rope:
            vj["haR"] = list(_v(vj["chest"]) + np.array((6.0, 14.0, 4.0 * crank)))
        else:
            vj["haR"] = list(_v(vj["neck"]) + np.array((2.5, 4.0, -1.0)))
        vj["elR"] = list(_v(vj["shR"]) + np.array((4.0, 5.0, -6.0)))
        vskin = vic_rig.skin_mats(vj, ground=False)
        min_vz = _mesh_min_z_world(vic_rig, vskin, vfoot, vic_facing)
        vfoot = (vx, vy, floor_z + (floor_z - min_vz))

        pel_w = _bone_world_pos(vic_rig, vskin, vfoot, vic_facing, "Hips")
        afoot = (float(pel_w[0] - ux * 13.5), float(pel_w[1] - uy * 13.5), floor_z)
        aj = {n: list(v) for n, v in P.pose(lean=14 - 8 * crank, legs=((84, 92), (6, 100)),
                                            arms=((60, 40, 30), (60, 40, 30)), stance_w=6.5, ground=True).items()}
        atk_rig.skin_mats(aj, ground=True)
        ahands, _ = _attacker_grip_hands(atk_rig, aj, afoot, vic_facing, "sleeper", "sleeper", 0.0, 1.0,
                                         vic_rig, vskin, vfoot, vic_facing,
                                         atk_ground_dz=float(getattr(atk_rig, "last_ground_dz", 0.0)))
        askin = atk_rig.skin_mats(aj, ground=True, hands=ahands)
        return {"atk_foot": afoot, "atk_facing": vic_facing, "atk_joints": aj, "atk_hands": ahands,
                "atk_feet": None, "atk_skin": askin, "atk_ground": True,
                "vic_foot": vfoot, "vic_facing": vic_facing, "vic_joints": vj, "vic_hands": None,
                "vic_feet": None, "vic_skin": vskin, "vic_ground": False}

    if sub_key == "camel_clutch":
        # WRC30: victim face down, chest hauled up off the mat; attacker sat astride the small of his
        # back, facing the same way, hands clasped under the chin, leaning back
        vj = P.pose(lean=0, legs=((-4, 12), (-8, 14)), arms=((62, 40, 70), (62, 40, 70)), stance_w=7.0,
                    head_pitch=-20.0 - 8.0 * crank, ground=False)
        vj = {n: list(v) for n, v in P.tilt(vj, 90.0).items()}
        _pitch_about(vj, UPPER, list(vj["pelvis"]), -math.radians(50.0 + 9.0 * crank))
        vskin = vic_rig.skin_mats(vj, ground=False)
        min_vz = _mesh_min_z_world(vic_rig, vskin, vfoot, vic_facing)
        vfoot = (vx, vy, floor_z + (floor_z - min_vz))
        ux, uy = math.cos(vic_facing), math.sin(vic_facing)
        pel_w = _bone_world_pos(vic_rig, vskin, vfoot, vic_facing, "Hips")
        afoot = (float(pel_w[0] + ux * 3.0), float(pel_w[1] + uy * 3.0), floor_z)
        aj = {n: list(v) for n, v in P.pose(lean=30 - 10 * crank, legs=((74, 142), (74, 142)),
                                             arms=((70, 14, 50), (70, 14, 50)), stance_w=20.0, ground=True).items()}
        atk_rig.skin_mats(aj, ground=True)
        ahands, _ = _attacker_grip_hands(atk_rig, aj, afoot, vic_facing, "chinlock", "chinlock", 0.0, 1.0,
                                         vic_rig, vskin, vfoot, vic_facing,
                                         atk_ground_dz=float(getattr(atk_rig, "last_ground_dz", 0.0)))
        askin = atk_rig.skin_mats(aj, ground=True, hands=ahands)
        return {"atk_foot": afoot, "atk_facing": vic_facing, "atk_joints": aj, "atk_hands": ahands,
                "atk_feet": None, "atk_skin": askin, "atk_ground": True,
                "vic_foot": vfoot, "vic_facing": vic_facing, "vic_joints": vj, "vic_hands": None,
                "vic_feet": None, "vic_skin": vskin, "vic_ground": False}

    if sub_key == "boston_crab":
        # Victim face down, knees bent high back; attacker stands behind facing away, leaning back pulling ankles!
        vj = P.pose(lean=-8, legs=((-36, 106 + 12 * crank), (-36, 106 + 12 * crank)),
                    arms=((148, 38, 28), (148, 38, 28)), stance_w=4.5, head_pitch=-32.0, ground=False)
        vj = {n: list(v) for n, v in P.tilt(vj, 90.0).items()}
        vskin = vic_rig.skin_mats(vj, ground=False)
        min_vz = _mesh_min_z_world(vic_rig, vskin, vfoot, vic_facing)
        vfoot = (vx, vy, floor_z + (floor_z - min_vz))

        aface = vic_facing + math.pi
        aux, auy = math.cos(aface), math.sin(aface)
        pel_w = _bone_world_pos(vic_rig, vskin, vfoot, vic_facing, "Hips")
        afoot = (float(pel_w[0] + aux * 24.0), float(pel_w[1] + auy * 24.0), floor_z)
        base_a, bf_a = FW._base_feet(atk_rig)
        aj = {n: list(v) for n, v in base_a.items()}
        # WRC21.2: Deeper athletic leverage squat & braced wide stance on Boston Crab
        _pitch_about(aj, UPPER, list(aj["pelvis"]), -math.radians(24.0 + 10.0 * crank))
        for n in ("pelvis", "belly", "hipL", "hipR") + UPPER:
            aj[n][2] -= 6.8 + 2.8 * crank
        afeet = FW.set_width(bf_a, 19.0, toe_out_deg=20.0)
        afeet = {
            "L": (afeet["L"][0] + np.array((0.0, 2.5, 0.0)), afeet["L"][1] + np.array((0.0, 2.5, 0.0)), None),
            "R": (afeet["R"][0] + np.array((0.0, -2.5, 0.0)), afeet["R"][1] + np.array((0.0, -2.5, 0.0)), None),
        }
        atk_rig.skin_mats(aj, ground=True, feet=afeet)
        ahands, _ = _attacker_grip_hands(atk_rig, aj, afoot, aface, "ankles", "ankles", 0.0, 1.0,
                                         vic_rig, vskin, vfoot, vic_facing,
                                         atk_ground_dz=float(getattr(atk_rig, "last_ground_dz", 0.0)))
        askin = atk_rig.skin_mats(aj, ground=True, feet=afeet, hands=ahands)
        return {"atk_foot": afoot, "atk_facing": aface, "atk_joints": aj, "atk_hands": ahands,
                "atk_feet": afeet, "atk_skin": askin, "atk_ground": True,
                "vic_foot": vfoot, "vic_facing": vic_facing, "vic_joints": vj, "vic_hands": None,
                "vic_feet": None, "vic_skin": vskin, "vic_ground": False}

    if sub_key == "figure_four":
        # 3-Beat Choreographed Ric Flair / Tito Santana FIGURE-FOUR LEGLOCK!
        # Beat 1 (0.00..0.45s): Shin-wrap setup — grabs left ankle & hooks leg behind knee
        # Beat 2 (0.45..1.05s): Iconic 360-degree spinning Figure-Four lock-in dropping straight to mat!
        # Beat 3 (1.05s+):      Deep lean-back bridge torque (+ dirty bottom-rope leverage when near_rope!)
        t_sub = max(0.0, float(hold_elapsed))
        base_a, bf_a = FW._base_feet(atk_rig)
        if t_sub < 1.05:
            if t_sub < 0.45:
                k1 = ease_g(t_sub / 0.45, "inout")
                vj = P.pose(lean=0, legs=((44.0 + 12.0 * k1, 34.0), (18.0 + 10.0 * k1, 24.0)),
                            arms=((58.0, 46.0, 26.0), (68.0, 44.0, 26.0)),
                            stance_w=4.5 - 2.0 * k1, head_pitch=-14.0, ground=False)
                vj = {n: list(v) for n, v in P.tilt(vj, -90.0).items()}
                vskin = vic_rig.skin_mats(vj, ground=False)
                min_vz = _mesh_min_z_world(vic_rig, vskin, vfoot, vic_facing)
                vfoot = (vx, vy, floor_z + (floor_z - min_vz))

                aface = vic_facing + math.pi
                pel_w = _bone_world_pos(vic_rig, vskin, vfoot, vic_facing, "Hips")
                afoot = (float(pel_w[0] + ux * (40.0 - 4.0 * k1)), float(pel_w[1] + uy * (40.0 - 4.0 * k1)), floor_z)
                aj = {n: list(v) for n, v in base_a.items()}
                _pitch_about(aj, UPPER, list(aj["pelvis"]), math.radians(24.0 + 10.0 * k1))
                for n in ("pelvis", "belly", "hipL", "hipR") + UPPER:
                    aj[n][2] -= 2.5 * k1
                atk_rig.skin_mats(aj, ground=True)
                ahands, _ = _attacker_grip_hands(atk_rig, aj, afoot, aface, "figure_four", "figure_four", 0.0, 0.35 + 0.65 * k1,
                                                 vic_rig, vskin, vfoot, vic_facing,
                                                 atk_ground_dz=float(getattr(atk_rig, "last_ground_dz", 0.0)))
                askin = atk_rig.skin_mats(aj, ground=True, hands=ahands)
                return {"atk_foot": afoot, "atk_facing": aface, "atk_joints": aj, "atk_hands": ahands,
                        "atk_feet": None, "atk_skin": askin, "atk_ground": True,
                        "vic_foot": vfoot, "vic_facing": vic_facing, "vic_joints": vj, "vic_hands": None,
                        "vic_feet": None, "vic_skin": vskin, "vic_ground": False}

            # Beat 2 (0.45..1.05s): Full 360-degree spinning lock-in & drop to mat!
            k2 = ease_g((t_sub - 0.45) / 0.60, "inout")
            vj = P.pose(lean=0, legs=((56.0 - 30.0 * k2, 34.0 - 10.0 * k2), (28.0 - 6.0 * k2, 34.0)),
                        arms=((62.0, 48.0, 28.0), (88.0, 42.0, 24.0)),
                        stance_w=2.5, head_pitch=-18.0, ground=False)
            vj = {n: list(v) for n, v in P.tilt(vj, -90.0).items()}
            vskin = vic_rig.skin_mats(vj, ground=False)
            min_vz = _mesh_min_z_world(vic_rig, vskin, vfoot, vic_facing)
            vfoot = (vx, vy, floor_z + (floor_z - min_vz))

            # Full 360-degree Nature Boy spin around victim's trapped leg!
            aface = vic_facing + math.pi + 2.0 * math.pi * k2
            pel_w = _bone_world_pos(vic_rig, vskin, vfoot, vic_facing, "Hips")
            afoot = (float(pel_w[0] + ux * _lerp(36.0, 44.0, k2)), float(pel_w[1] + uy * _lerp(36.0, 44.0, k2)), floor_z)
            a_st = base_a
            a_se = P.getup(P.GETUP_SEATED)
            aj = {n: list(v) for n, v in P.lerp_pose(a_st, a_se, k2).items()}
            _pitch_about(aj, UPPER, list(aj["pelvis"]), math.radians(_lerp(28.0, -16.0, k2)))
            pre_s = atk_rig.skin_mats(aj, ground=False)
            min_az = _mesh_min_z_world(atk_rig, pre_s, afoot, aface)
            afoot = (afoot[0], afoot[1], floor_z + (floor_z - min_az))
            ahands, _ = _attacker_grip_hands(atk_rig, aj, afoot, aface, "figure_four", "figure_four", 0.0, 1.0,
                                             vic_rig, vskin, vfoot, vic_facing)
            askin = atk_rig.skin_mats(aj, ground=False, hands=ahands)
            return {"atk_foot": afoot, "atk_facing": aface, "atk_joints": aj, "atk_hands": ahands,
                    "atk_feet": None, "atk_skin": askin, "atk_ground": False,
                    "vic_foot": vfoot, "vic_facing": vic_facing, "vic_joints": vj, "vic_hands": None,
                    "vic_feet": None, "vic_skin": vskin, "vic_ground": False}

        # Beat 3 (1.05s+): Deep Lean-Back Bridge & Heel Rope Leverage!
        vj = P.pose(lean=0, legs=((26, 24), (22, 34)),
                    arms=((55 + 24 * math.sin(t_clock * 3.5), 48, 28), (95, 40, 22)),
                    stance_w=2.5, head_pitch=-18.0 + 8.0 * crank, ground=False)
        vj = {n: list(v) for n, v in P.tilt(vj, -90.0).items()}
        vskin = vic_rig.skin_mats(vj, ground=False)
        min_vz = _mesh_min_z_world(vic_rig, vskin, vfoot, vic_facing)
        vfoot = (vx, vy, floor_z + (floor_z - min_vz))

        aface = vic_facing + math.pi
        pel_w = _bone_world_pos(vic_rig, vskin, vfoot, vic_facing, "Hips")
        afoot = (float(pel_w[0] + ux * 44.0), float(pel_w[1] + uy * 44.0), floor_z)
        aj = {n: list(v) for n, v in P.getup(P.GETUP_SEATED).items()}
        _pitch_about(aj, UPPER, list(aj["pelvis"]), -math.radians(18.0 + 12.0 * crank))
        if near_rope:
            # Dirty Nature Boy bottom-rope leverage behind his back!
            aj["haR"] = list(_v(aj["shR"]) + np.array((4.0, -14.0, 12.0)))
        pre_s = atk_rig.skin_mats(aj, ground=False)
        min_az = _mesh_min_z_world(atk_rig, pre_s, afoot, aface)
        afoot = (afoot[0], afoot[1], floor_z + (floor_z - min_az))
        ahands, _ = _attacker_grip_hands(atk_rig, aj, afoot, aface, "figure_four", "figure_four", 0.0, 1.0,
                                         vic_rig, vskin, vfoot, vic_facing)
        if near_rope and ahands is not None and "R" in ahands:
            ahands = {"L": ahands["L"]}
        askin = atk_rig.skin_mats(aj, ground=False, hands=ahands)
        return {"atk_foot": afoot, "atk_facing": aface, "atk_joints": aj, "atk_hands": ahands,
                "atk_feet": None, "atk_skin": askin, "atk_ground": False,
                "vic_foot": vfoot, "vic_facing": vic_facing, "vic_joints": vj, "vic_hands": None,
                "vic_feet": None, "vic_skin": vskin, "vic_ground": False}

    # Default: BRET HART SHARPSHOOTER (3-Beat Choreographed Entry -> Deep Sit-Down Torque Crank!)
    # Beat 1 (0.00s..0.45s): Step-through & cross victim's ankles around left thigh while victim is supine
    # Beat 2 (0.45s..1.05s): Clean 180-degree counterclockwise turnover flipping victim onto stomach
    # Beat 3 (1.05s+):       Deep sit-down crank with back-arch torque & rope-crawl reach when near ropes
    t_sub = max(0.0, float(hold_elapsed))
    ux, uy = math.cos(vic_facing), math.sin(vic_facing)
    base_a, bf_a = FW._base_feet(atk_rig)

    if t_sub < 1.05:
        if t_sub < 0.45:
            # Beat 1 — Step-Through & Cross Ankles (victim supine on back, legs raised into Bret's grasp)
            k1 = ease_g(t_sub / 0.45, "inout")
            vj = P.pose(
                lean=0,
                legs=((56.0 + 18.0 * k1, 46.0 + 26.0 * k1), (50.0 + 22.0 * k1, 52.0 + 24.0 * k1)),
                arms=((44.0 + 18.0 * k1, 46.0, 32.0), (50.0 + 14.0 * k1, 46.0, 32.0)),
                stance_w=5.0 - 3.5 * k1,
                head_pitch=-10.0,
                ground=False,
            )
            vj = {n: list(v) for n, v in P.tilt(vj, -90.0).items()}
            # Smoothly cross victim's ankles around Bret's stepping left leg
            vj["anL"][0] = _lerp(-4.0, 2.2, k1)
            vj["anR"][0] = _lerp(4.0, -2.2, k1)
            vskin = vic_rig.skin_mats(vj, ground=False)
            min_vz = _mesh_min_z_world(vic_rig, vskin, vfoot, vic_facing)
            vfoot = (vx, vy, floor_z + (floor_z - min_vz))

            # Bret stands at victim's feet facing victim's head (vic_facing), stepping left leg through!
            pel_w = _bone_world_pos(vic_rig, vskin, vfoot, vic_facing, "Hips")
            aface = vic_facing
            afoot = (float(pel_w[0] + ux * (28.0 - 10.0 * k1)), float(pel_w[1] + uy * (28.0 - 10.0 * k1)), floor_z)
            aj = {n: list(v) for n, v in base_a.items()}
            _pitch_about(aj, UPPER, list(aj["pelvis"]), math.radians(26.0 + 8.0 * k1))
            for n in ("pelvis", "belly", "hipL", "hipR") + UPPER:
                aj[n][2] -= 2.5 + 2.0 * k1
            afeet = {
                "L": (bf_a["L"][0] + np.array((-1.0, 7.0 * k1, 0.0)), bf_a["L"][1] + np.array((-1.0, 7.0 * k1, 0.0)), None),
                "R": (bf_a["R"][0] + np.array((2.5 * k1, -4.0 * k1, 0.0)), bf_a["R"][1] + np.array((2.5 * k1, -4.0 * k1, 0.0)), None),
            }
            atk_rig.skin_mats(aj, ground=True, feet=afeet)
            ahands, _ = _attacker_grip_hands(atk_rig, aj, afoot, aface, "ankles", "ankles", 0.0, 0.35 + 0.65 * k1,
                                             vic_rig, vskin, vfoot, vic_facing,
                                             atk_ground_dz=float(getattr(atk_rig, "last_ground_dz", 0.0)))
            askin = atk_rig.skin_mats(aj, ground=True, feet=afeet, hands=ahands)
            return {"atk_foot": afoot, "atk_facing": aface, "atk_joints": aj, "atk_hands": ahands,
                    "atk_feet": afeet, "atk_skin": askin, "atk_ground": True,
                    "vic_foot": vfoot, "vic_facing": vic_facing, "vic_joints": vj, "vic_hands": None,
                    "vic_feet": None, "vic_skin": vskin, "vic_ground": False}

        # Beat 2 (0.45s..1.05s) — The 180-Degree Counterclockwise Turnover!
        k2 = ease_g((t_sub - 0.45) / 0.60, "inout")
        # Victim rolls 180 deg around long spine axis from supine (-90 pitch) -> prone (+90 pitch)
        v_sup = P.pose(
            lean=0, legs=((74.0, 72.0), (72.0, 76.0)),
            arms=((62.0, 46.0, 32.0), (64.0, 46.0, 32.0)),
            stance_w=1.5, head_pitch=-12.0, ground=False,
        )
        v_prn = P.pose(
            lean=0, legs=((-18.0, 118.0), (-14.0, 124.0)),
            arms=((148.0, 40.0, 28.0), (148.0, 40.0, 28.0)),
            stance_w=1.5, head_pitch=-30.0, ground=False,
        )
        vj_u = P.lerp_pose(v_sup, v_prn, k2)
        # Rotate cleanly about long body axis by spinning supine->side->prone with smooth arc clearance
        v_sup_t = P.tilt(vj_u, -90.0)
        # Rotate around figure Y-axis (long spine axis once tilted horizontal!) by pi * k2
        roll_a = math.pi * k2
        cr, sr = math.cos(roll_a), math.sin(roll_a)
        py_c = float(v_sup_t["pelvis"][1])
        pz_c = float(v_sup_t["pelvis"][2])
        vj = {}
        for nm, (jx, jy, jz) in v_sup_t.items():
            dx_r, dz_r = jx, jz - pz_c
            nx = dx_r * cr - dz_r * sr
            nz = dx_r * sr + dz_r * cr + pz_c
            vj[nm] = [nx, jy, nz]
        vj["anL"][0], vj["anR"][0] = 1.8, -1.8
        vskin = vic_rig.skin_mats(vj, ground=False)
        min_vz = _mesh_min_z_world(vic_rig, vskin, vfoot, vic_facing)
        roll_lift = 3.5 * math.sin(math.pi * k2)
        vfoot = (vx, vy, floor_z + (floor_z - min_vz) + roll_lift)

        # Bret pivots smoothly 180 deg counterclockwise (vic_facing -> vic_facing + pi) stepping over victim's legs!
        aface = vic_facing + math.pi * k2
        pel_w = _bone_world_pos(vic_rig, vskin, vfoot, vic_facing, "Hips")
        off_d = _lerp(18.0, -8.0, k2)
        afoot = (float(pel_w[0] + ux * off_d), float(pel_w[1] + uy * off_d), floor_z)
        aj = {n: list(v) for n, v in base_a.items()}
        lean_deg = _lerp(32.0, -18.0, k2)
        _pitch_about(aj, UPPER, list(aj["pelvis"]), math.radians(lean_deg))
        drop_z = _lerp(4.5, 6.5, k2)
        for n in ("pelvis", "belly", "hipL", "hipR") + UPPER:
            aj[n][2] -= drop_z
            aj[n][1] -= 3.0 * k2
        afeet = FW.set_width(bf_a, _lerp(12.0, 18.0, k2))
        atk_rig.skin_mats(aj, ground=True, feet=afeet)
        ahands, _ = _attacker_grip_hands(atk_rig, aj, afoot, aface, "ankles", "ankles", 0.0, 1.0,
                                         vic_rig, vskin, vfoot, vic_facing,
                                         atk_ground_dz=float(getattr(atk_rig, "last_ground_dz", 0.0)))
        askin = atk_rig.skin_mats(aj, ground=True, feet=afeet, hands=ahands)
        return {"atk_foot": afoot, "atk_facing": aface, "atk_joints": aj, "atk_hands": ahands,
                "atk_feet": afeet, "atk_skin": askin, "atk_ground": True,
                "vic_foot": vfoot, "vic_facing": vic_facing, "vic_joints": vj, "vic_hands": None,
                "vic_feet": None, "vic_skin": vskin, "vic_ground": False}

    # Beat 3 (1.05s+) — Deep Sit-Down Crank (visible torque waves, deep back arch & rope-crawl reach!)
    k3 = ease_g(min(1.0, (t_sub - 1.05) / 0.30), "out")
    if near_rope:
        crawl = 0.5 + 0.5 * math.sin(t_clock * 5.2)
        v_arms = ((166.0 + 6.0 * crawl, 22.0, 16.0), (160.0 - 6.0 * crawl, 24.0, 18.0))
    else:
        v_arms = ((148.0, 40.0, 28.0), (148.0, 40.0, 28.0))
    vj = P.pose(
        lean=0,
        legs=((-20.0 - 4.0 * k3, 120.0 + 11.0 * crank), (-16.0 - 4.0 * k3, 126.0 + 11.0 * crank)),
        arms=v_arms,
        stance_w=1.5,
        head_pitch=-32.0 - 7.0 * crank * k3,
        ground=False,
    )
    vj = {n: list(v) for n, v in P.tilt(vj, 90.0).items()}
    vj["anL"][0], vj["anR"][0] = 1.5, -1.5
    vskin = vic_rig.skin_mats(vj, ground=False)
    min_vz = _mesh_min_z_world(vic_rig, vskin, vfoot, vic_facing)
    vfoot = (vx, vy, floor_z + (floor_z - min_vz))

    aface = vic_facing + math.pi
    aux, auy = math.cos(aface), math.sin(aface)
    pel_w = _bone_world_pos(vic_rig, vskin, vfoot, vic_facing, "Hips")
    afoot = (float(pel_w[0] + aux * 8.0), float(pel_w[1] + auy * 8.0), floor_z)
    aj = {n: list(v) for n, v in base_a.items()}
    # WRC21.2: Authentic Bret Hart Sharpshooter — deep rooted squat, staggered wide bracing feet,
    # toes turned out for mat traction, and strong back-arch torque wrench!
    _pitch_about(aj, UPPER, list(aj["pelvis"]), -math.radians(28.0 + 11.0 * crank * k3))
    for n in ("pelvis", "belly", "hipL", "hipR") + UPPER:
        aj[n][2] -= 8.4 + 3.6 * crank * k3
        aj[n][1] -= 3.6
    afeet_w = FW.set_width(bf_a, 20.5, toe_out_deg=22.0)
    # Keep a strong, natural athletic stagger (~14-16 in total, never over-stretched!)
    cur_y = 0.5 * (float(afeet_w["L"][0][1]) + float(afeet_w["R"][0][1]))
    dL_y = (cur_y + 7.5) - float(afeet_w["L"][0][1])
    dR_y = (cur_y - 7.5) - float(afeet_w["R"][0][1])
    afeet = {
        "L": (afeet_w["L"][0] + np.array((0.0, dL_y, 0.0)), afeet_w["L"][1] + np.array((0.0, dL_y, 0.0)), None),
        "R": (afeet_w["R"][0] + np.array((0.0, dR_y, 0.0)), afeet_w["R"][1] + np.array((0.0, dR_y, 0.0)), None),
    }
    atk_rig.skin_mats(aj, ground=True, feet=afeet)
    ahands, _ = _attacker_grip_hands(atk_rig, aj, afoot, aface, "ankles", "ankles", 0.0, 1.0,
                                     vic_rig, vskin, vfoot, vic_facing,
                                     atk_ground_dz=float(getattr(atk_rig, "last_ground_dz", 0.0)))
    askin = atk_rig.skin_mats(aj, ground=True, feet=afeet, hands=ahands)
    return {"atk_foot": afoot, "atk_facing": aface, "atk_joints": aj, "atk_hands": ahands,
            "atk_feet": afeet, "atk_skin": askin, "atk_ground": True,
            "vic_foot": vfoot, "vic_facing": vic_facing, "vic_joints": vj, "vic_hands": None,
            "vic_feet": None, "vic_skin": vskin, "vic_ground": False}


# =============================================================================================
# Chain-wrestling holds (C5): two-man poses for the holds in chain_wrestling.HOLDS, built like the
# lock-up - both live bodies from their stance, bent / turned, the holder's hands IK'd onto the
# victim's bones. `ctrl` (-1..1, + = the holder in control) deepens or eases the victim's bend.
# =============================================================================================
# family: victim lean (deg), holder lean, holder place in the victim's frame (right, forward, in),
#         holder facing relative to the victim's (deg), holder hand targets (victim bone, offset in
#         the victim's frame), victim hand targets in his own frame (or None)
HOLD_POSES = {
    "FRONT FACELOCK": dict(v_lean=58.0, h_lean=24.0, place=(0.0, 23.0), rel=180.0,
                           grip={"L": ("Neck", (-3.0, 0.0, 2.0)), "R": ("Head", (3.0, 0.0, 1.0))}, v_hands=None),
    "SIDE HEADLOCK":  dict(v_lean=40.0, h_lean=10.0, place=(11.0, 4.0), rel=0.0,
                           grip={"L": ("Head", (-2.0, 1.0, 1.0)), "R": ("Head", (2.0, 2.0, -1.0))}, v_hands=None),
    "REAR WAISTLOCK": dict(v_lean=12.0, h_lean=16.0, place=(0.0, -12.0), rel=0.0,
                           grip={"L": ("Spine", (-6.5, 2.5, 0.0)), "R": ("Spine", (6.5, 2.5, 0.0))}, v_hands=None),
    "HAMMERLOCK":     dict(v_lean=22.0, h_lean=14.0, place=(2.0, -13.0), rel=0.0,
                           grip={"L": ("LeftHand", (0.0, -1.0, 0.0)), "R": ("LeftArm", (0.0, -2.0, 0.0))},
                           v_hands={"L": ((3.0, -5.0, 38.0), (-0.6, -0.5, -0.6))}),
    "WRISTLOCK":      dict(v_lean=10.0, h_lean=8.0, place=(4.0, 29.0), rel=180.0,
                           grip={"L": ("RightHand", (0.0, 0.0, 1.0)), "R": ("RightHand", (0.0, 0.0, -1.5))},
                           v_hands={"R": ((5.0, 17.0, 44.0), (0.7, 0.0, -0.7))}),
}


def evaluate_hold_pair(
    hold: str,
    holder_rig: LiveRig,
    victim_rig: LiveRig,
    victim_xy: Tuple[float, float],
    victim_facing: float,
    floor_z: float,
    t_clock: float,
    ctrl: float = 0.0,
) -> dict:
    """{"holder": {...}, "victim": {...}} in the lock-up's item format (foot, facing, joints, feet,
    hands, look). Unknown holds fall back to the front facelock."""
    from render3d import alive
    spec = HOLD_POSES.get(hold, HOLD_POSES["FRONT FACELOCK"])
    sc = 0.5 * (holder_rig.height + victim_rig.height) / REF_HEIGHT_IN
    k = max(-1.0, min(1.0, float(ctrl)))
    jostle = 0.5 * math.sin(2.0 * math.pi * 1.7 * t_clock) + 0.3 * math.sin(2.0 * math.pi * 3.3 * t_clock + 0.7)

    def body(rig, lean_deg, v_hands=None):
        base, bfeet = FW._base_feet(rig)
        j = {n: list(v) for n, v in base.items()}
        alive._pitch_about(j, alive.UPPER, j["pelvis"], math.radians(lean_deg))
        feet = {
            "L": (bfeet["L"][0] + np.array((-1.5, 2.5, 0.0)), bfeet["L"][1] + np.array((-1.5, 2.5, 0.0)), None),
            "R": (bfeet["R"][0] + np.array((1.5, -2.5, 0.0)), bfeet["R"][1] + np.array((1.5, -2.5, 0.0)), None),
        }
        hands = None
        if v_hands:
            hands = {s: (np.array(p, dtype=np.float64) * sc, _unit(np.array(pole, dtype=np.float64)))
                     for s, (p, pole) in v_hands.items()}
        return j, feet, hands

    # the victim: bent deeper the more the holder has him
    v_lean = spec["v_lean"] * (0.85 + 0.25 * k) + 3.0 * jostle
    vj, vfeet, vhands = body(victim_rig, v_lean, spec["v_hands"])
    vfoot = (float(victim_xy[0]), float(victim_xy[1]), floor_z)
    vlook = (0.0, -0.25 if spec["v_lean"] > 30 else 0.0)
    vskin = victim_rig.skin_mats(vj, ground=True, feet=vfeet, hands=vhands, look=vlook)

    # the holder: placed in the victim's frame, hands on the victim's bones
    Rv = FW._rot(victim_facing)
    right, fwd = spec["place"]
    off = Rv @ np.array((right * sc, fwd * sc, 0.0))
    hfoot = (vfoot[0] + float(off[0]) + 0.6 * jostle, vfoot[1] + float(off[1]), floor_z)
    hfacing = victim_facing + math.radians(spec["rel"])
    hj, hfeet, _ = body(holder_rig, spec["h_lean"] + 4.0 * k)
    Rh_t = FW._rot(hfacing).T
    fo = np.asarray(hfoot, dtype=np.float64)
    hands = {}
    for side, (bone, offs) in spec["grip"].items():
        tgt = _bone_world_pos(victim_rig, vskin, vfoot, victim_facing, bone) + Rv @ (np.array(offs, dtype=np.float64) * sc)
        pole = _unit(np.array((-0.7 if side == "L" else 0.7, -0.2, -0.65)))
        hands[side] = (Rh_t @ (tgt - fo), pole)
    hlook = (math.radians(10.0), -0.15)
    hskin = holder_rig.skin_mats(hj, ground=True, feet=hfeet, hands=hands, look=hlook)
    return {
        "victim": {"foot": vfoot, "facing": victim_facing, "joints": vj, "feet": vfeet, "hands": vhands,
                   "look": vlook, "skin": vskin},
        "holder": {"foot": hfoot, "facing": hfacing, "joints": hj, "feet": hfeet, "hands": hands,
                   "look": hlook, "skin": hskin},
    }


# leg-realism pass: paired moves pose both bodies together; the live rig's hip range cap (which moves a
# foot that asks for more than a hip allows) is left out of them, or a victim's flung legs jumped
def _paired_wrap(fn):
    import functools
    from render3d import live_rig as _LR

    @functools.wraps(fn)
    def run(*a, **k):
        with _LR.paired_pose():
            return fn(*a, **k)
    return run


evaluate_grapple_pair = _paired_wrap(evaluate_grapple_pair)
evaluate_lockup_pair = _paired_wrap(evaluate_lockup_pair)
evaluate_submission_pair = _paired_wrap(evaluate_submission_pair)
evaluate_hold_pair = _paired_wrap(evaluate_hold_pair)
