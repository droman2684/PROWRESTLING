"""Sega Genesis *WWF Royal Rumble* (1993) Stepped-Cel Move Choreography Engine.

Mimics Genesis *WWF Royal Rumble*'s exact animation language WITHOUT changing any
32-bit sprite art in assets/:
  - Authentic 6-frame (10 Hz) & 7-frame (8.57 Hz) discrete cel beat cadence decoded
    from ROM table 0x0014FC (`WWF Royal Rumble (JUE) [!].bin`) — plus 9f standing
    submission wrench cadence modeled on Crush's Cranium Crunch (0x16A/0x156).
  - Crisp Genesis silhouette snaps (15-degree stepped angles, rapid snap-into-cel +
    solid cel hold) eliminating floaty continuous mid-air drifting while preserving
    Phase 4 smooth entry lock-in, dual-height grip alignment, and 0px landing stability.
  - Standard grapple moves restricted strictly to verified Royal Rumble ROM moves:
    BODY SLAM (0xB8), SUPLEX (0xB4), BACK DROP (0xC4), HIP TOSS (0xC0),
    HEADBUTT (0xB0), ATOMIC DROP (0xD4), PILEDRIVER (0xD8), IRISH WHIP (0xBC),
    EYE RAKE (0xCC), CHOKEHOLD (0xD0), HAIR PULL (0xC8).
  - All 24 Legends' finishers: direct ROM choreography mirrors for Hogan, Macho Man,
    Scott Hall (Razor Ramon), Bret/Owen Hart; RR stepped-cel adaptations for the rest!
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from combat_rules import (
    CHOKESLAM_ELIGIBLE_IDS,
    DIRTY_HEEL_IDS,
    FOUL_MOVE_IDS,
    PACK05_MIDMATCH_SUBMISSIONS,
    SUPER_HEAVY_IDS,
    TOMBSTONE_ELIGIBLE_IDS,
    apply_superplex_self_sell,
    can_chain_tombstone_pin,
    can_trigger_cutter_outta_nowhere,
    can_use_chokeslam,
    can_use_pack05_ground_attack,
    can_use_pack06_move,
    can_use_tombstone,
    evaluate_pack05_submission_tick,
    execute_hart_attack_resources,
    get_available_midmatch_submission,
    get_corner_splash_branch,
    is_scm_exhausted,
    resolve_foul_impact,
    resolve_top_rope_dive_variant,
    try_corner_double_team,
    turnbuckle_perch_z,
)


@dataclass
class MoveFrameState:
    """Exact per-frame visual & spatial state for both attacker and victim during a full move."""

    atk_pose: str
    atk_angle: int          # Snapped compass angle in {0, 15, 30, ..., 345} (RR crisp silhouette steps)
    atk_dx: float           # Offset from anchor_x in attacker-facing direction (+ is forward)
    atk_dy: float           # Fine Y depth offset
    atk_z: float            # Height above mat

    vic_pose: str
    vic_angle: int
    vic_dx: float
    vic_dy: float
    vic_z: float
    vic_same_facing: bool = False
    atk_in_front: bool = True
    vic_trail: bool = False  # Afterimage trail during high-speed drops
    grip: str = "none"       # Authored attachment point: collar/waist/facelock/cradle/shoulder/overhead/wrist/none
    grip_dx: float = 0.0     # Shared-root grip socket X offset (in facing direction)
    grip_z: float = 0.0      # Shared-root grip socket height above mat


# Anatomical grip attachment points: (atk_socket_z, vic_ref_z, dual_height_z_comp)
GRIP_ANCHORS: dict[str, tuple[float, float, float]] = {
    "none":     (0.0,   0.0,  0.0),
    "collar":   (104.0, 100.0, 18.0),
    "waist":    (76.0,  74.0,  22.0),
    "facelock": (92.0,  96.0,  20.0),
    "wrist":    (88.0,  86.0,  16.0),
    "cradle":   (86.0,  64.0,  26.0),
    "shoulder": (118.0, 92.0,  28.0),
    "overhead": (132.0, 108.0, 32.0),
}


# Authentic Genesis *WWF Royal Rumble* cel cadence per move: (frames_per_cel, total_cels)
# Directly decoded from ROM 0x0014FC (6f = 10 Hz snappy throws/strikes, 7f = 8.57 Hz heavy grapples)
MOVE_RR_CADENCE: dict[str, tuple[int, int]] = {
    # Step-1 Tick-Authored Front Grapple Core Moves + Verified Legacy Standard Moves
    "BODY SLAM": (3, 18),       # 54t / 60Hz exact tick spec
    "BACKBREAKER": (3, 22),     # 65t / 60Hz exact tick spec
    "DDT": (3, 22),             # 67t / 60Hz exact tick spec
    "VERTICAL SUPLEX": (3, 22), # 66t / 60Hz exact tick spec (Tier-2 Medium A)
    "POWERBOMB": (3, 26),       # 78t / 60Hz exact tick spec (Tier-3 High A)
    "SPINEBUSTER": (3, 22),     # 66t / 60Hz exact tick spec (Tier-3 High B)
    "SWINGING NECKBREAKER": (3, 20),  # 60t / 60Hz exact tick spec (Tier-3 High X)
    "RAZOR'S EDGE": (3, 32),    # 96t / 60Hz exact tick spec (Tier-4 Critical A)
    "SPEAR": (3, 20),           # 60t / 60Hz exact tick spec (Tier-4 Critical B)
    "F5": (3, 30),              # 90t / 60Hz exact tick spec (Tier-4 Critical X, prone!)
    "SUPLEX": (7, 11),          # 0x0B4/0x0B6: 7f x 11
    "BACK DROP": (3, 17),       # 0x0C4/0x0C6 -> Pack 04 52t / 60Hz exact tick spec
    "HIP TOSS": (3, 16),        # 0x0C0/0x0C2 -> Pack 01 46t / 60Hz exact tick spec
    "SNAPMARE": (3, 14),        # Pack 01 42t / 60Hz exact tick spec
    "ARM DRAG": (3, 15),        # Pack 01 44t / 60Hz exact tick spec
    "RUNNING BULLDOG": (3, 17), # Pack 02 52t / 60Hz exact tick spec (down_prone)
    "LOU THESZ PRESS": (3, 25), # Pack 02 74t / 60Hz multi-hit comeback spec
    "SCOOP POWERSLAM": (3, 19), # Pack 03 58t / 60Hz exact tick spec
    "SIDEWALK SLAM": (3, 19),   # Pack 03 56t / 60Hz exact tick spec
    "SAMOAN DROP": (3, 21),     # Pack 03 64t / 60Hz exact tick spec
    "SNAP SUPLEX": (3, 16),     # Pack 03 48t / 60Hz exact tick spec
    "GERMAN SUPLEX": (3, 21),   # Pack 04 62t / 60Hz bridge/release spec
    "BELLY-TO-BELLY SUPLEX": (3, 19),  # Pack 04 56t / 60Hz exact tick spec
    "RUSSIAN LEG SWEEP": (3, 16),      # Pack 04 48t / 60Hz exact tick spec
    "FULL NELSON SLAM": (3, 20),       # Pack 04 60t / 60Hz exact tick spec
    "CORNER 10-PUNCH": (3, 29),        # Pack 06 86t / 60Hz 5-punch corner mount spec
    "STINGER SPLASH": (3, 16),         # Pack 06 48t / 60Hz corner splash / avalanche spec
    "SUPERPLEX": (3, 32),              # Pack 06 96t / 60Hz top-rope superplex spec
    "FLYING CROSSBODY": (3, 15),       # Pack 06 44t / 60Hz flying crossbody spec
    "FROG SPLASH": (3, 17),            # Pack 06 50t / 60Hz frog splash spec
    "LOW BLOW": (3, 11),               # Pack 07 34t / 60Hz heel low blow foul spec
    "HAIR-PULL MAT SLAM": (3, 15),     # Pack 07 44t / 60Hz hair-pull mat slam spec
    "DOUBLE CLOTHESLINE": (3, 15),     # Pack 07 46t / 60Hz 3-actor tag double-team spec
    "HART ATTACK": (3, 25),            # Pack 07 74t / 60Hz 3-actor tag finisher spec
    "CHOKESLAM": (3, 25),              # Pack 08 76t / 60Hz giant powerhouse chokeslam spec
    "TOMBSTONE PILEDRIVER": (3, 28),   # Pack 08 84t / 60Hz inverted kneeling tombstone spec
    "HEADBUTT": (3, 10),        # 30t / 60Hz exact tick spec (Tier-2 Medium X)
    "ATOMIC DROP": (3, 18),     # 0x0D4/0x0D6 -> Pack 03 54t / 60Hz v2 dizzy spec
    "PILEDRIVER": (3, 24),      # 72t / 60Hz exact tick spec (Tier-2 Medium B)
    "IRISH WHIP": (3, 9),       # 26t / 60Hz exact tick spec (release t=18)
    "EYE RAKE": (3, 12),        # 0x0CC/0x0CE -> Pack 07 36t / 60Hz v2 non-knockdown foul spec
    "CHOKEHOLD": (6, 12),       # 0x0D0/0x0D2: 6f x 12
    "HAIR PULL": (6, 6),        # 0x0C8/0x0CA: 6f x 6
    # Direct Genesis Royal Rumble Finishers
    "ATOMIC LEG DROP": (6, 10), # 0x170: 6f x 10
    "OUTSIDER'S EDGE": (7, 13), # 0x16E/0x15A: 7f cadence crucifix bomb
    "MACHO ELBOW DROP": (6, 12),# 0x166/0x152: 6f cadence top-rope elbow
    # RR-Style Adapted Roster Finishers (6f/7f stepped cel cadence)
    "GORILLA PRESS": (7, 11),
    "SCORPION DEATH DROP": (7, 9),
    "JACKKNIFE POWERBOMB": (7, 11),
    "SWEET CHIN MUSIC": (6, 10),
    "STONE COLD STUNNER": (6, 10),
    "ROCK BOTTOM": (6, 9),
    "DIAMOND CUTTER": (6, 9),
    "SCISSOR KICK": (6, 9),
    "EARTHQUAKE SPLASH": (6, 11),
    "BANZAI DROP": (7, 10),
    "SYCHO POWERBOMB": (7, 11),
    "ATTITUDE ADJUSTMENT": (7, 11),
    "SNAKE DDT": (7, 10),
    "PERFECT-PLEX": (7, 11),
    "RUDE AWAKENING": (7, 10),
    "ISABEL'S EDGE": (6, 11),
}


def _infer_grip_kind(stage: dict, vz: float) -> str:
    explicit = stage.get("grip")
    if explicit is not None:
        return str(explicit)
    ap = stage.get("ap", "")
    vp = stage.get("vp", "")
    if vp in ("down", "vic_mat_bounce") and vz <= 1.0:
        return "none"
    if ap == "overhead_hold":
        return "overhead" if vz >= 55.0 else "shoulder"
    if ap == "cradle_lift":
        return "cradle"
    if ap in ("suplex_hold", "suplex_bridge"):
        return "shoulder" if vz >= 40.0 else "facelock"
    if ap == "facelock":
        return "facelock"
    if ap in ("whip_pull", "whip_hurl"):
        return "wrist"
    if ap in ("scoop_crouch", "backdrop_duck"):
        return "waist"
    if ap == "grapple":
        return "collar"
    return "none"


def evaluate_move_grip_world(
    anchor_x: float,
    anchor_y: float,
    facing: str,
    mf: MoveFrameState,
) -> tuple[float, float, float] | None:
    """Return authoritative world (x, y, z) of the active hand/shoulder/hip attachment point, or None."""
    if mf.grip == "none":
        return None
    fdir = 1.0 if facing == "R" else -1.0
    return (
        anchor_x + fdir * mf.grip_dx,
        anchor_y + (mf.atk_dy + mf.vic_dy) * 0.5,
        max(0.0, mf.grip_z),
    )


# Mid-move audio cue beats: (normalized progress, sfx_key)
MOVE_SFX_CUES: dict[str, list[tuple[float, str]]] = {
    # Verified Royal Rumble Standard Moves
    "BODY SLAM": [(0.08, "grab"), (0.32, "lift"), (0.88, "bounce")],
    "SUPLEX": [(0.08, "grab"), (0.34, "lift"), (0.88, "bounce")],
    "BACK DROP": [(0.18, "lift"), (0.86, "bounce")],
    "HIP TOSS": [(0.10, "grab"), (0.28, "lift"), (0.86, "bounce")],
    "HEADBUTT": [(0.10, "grab"), (0.46, "punch_3")],
    "ATOMIC DROP": [(0.08, "grab"), (0.28, "lift"), (0.66, "kick")],
    "PILEDRIVER": [(0.10, "grab"), (0.34, "lift"), (0.88, "bounce")],
    "IRISH WHIP": [(0.10, "grab"), (0.48, "whiff")],
    "EYE RAKE": [(0.10, "grab"), (0.54, "whiff")],
    "CHOKEHOLD": [(0.08, "grab"), (0.36, "grab"), (0.76, "whiff")],
    # Direct Royal Rumble Finishers + RR-Style Adapted Finishers
    "JACKKNIFE POWERBOMB": [(0.10, "grab"), (0.36, "lift"), (0.90, "bounce")],
    "OUTSIDER'S EDGE": [(0.08, "grab"), (0.22, "crowd_pop"), (0.42, "lift"), (0.88, "bounce")],
    "GORILLA PRESS": [(0.10, "grab"), (0.32, "lift"), (0.52, "lift"), (0.90, "bounce")],
    "ROCK BOTTOM": [(0.10, "grab"), (0.28, "lift"), (0.88, "bounce")],
    "STONE COLD STUNNER": [(0.04, "kick"), (0.26, "grab"), (0.88, "bounce")],
    "SWEET CHIN MUSIC": [(0.04, "stomp_mat"), (0.14, "stomp_mat"), (0.48, "whiff"), (0.86, "mat")],
    "SCISSOR KICK": [(0.26, "lift"), (0.58, "whiff"), (0.86, "mat")],
    "ATOMIC LEG DROP": [(0.34, "lift"), (0.88, "bounce")],
    "DIAMOND CUTTER": [(0.16, "grab"), (0.36, "whiff"), (0.88, "bounce")],
    "SCORPION DEATH DROP": [(0.14, "grab"), (0.38, "whiff"), (0.88, "bounce")],
    "EARTHQUAKE SPLASH": [(0.04, "stomp_mat"), (0.16, "stomp_mat"), (0.44, "lift"), (0.88, "bounce")],
    "BANZAI DROP": [(0.08, "stomp_mat"), (0.34, "lift"), (0.86, "bounce")],
    "SYCHO POWERBOMB": [(0.06, "stomp_mat"), (0.16, "grab"), (0.38, "lift"), (0.90, "bounce")],
    "ATTITUDE ADJUSTMENT": [(0.10, "grab"), (0.32, "lift"), (0.58, "whiff"), (0.90, "bounce")],
    "MACHO ELBOW DROP": [(0.18, "dive_whoosh"), (0.86, "bounce")],
    "SNAKE DDT": [(0.06, "grab"), (0.20, "whiff"), (0.44, "whiff"), (0.86, "bounce")],
    "PERFECT-PLEX": [(0.08, "grab"), (0.30, "lift"), (0.78, "bounce")],
    "RUDE AWAKENING": [(0.08, "grab"), (0.24, "lift"), (0.44, "whiff"), (0.86, "bounce")],
    "ISABEL'S EDGE": [(0.14, "punch_1"), (0.28, "punch_2"), (0.44, "whiff"), (0.62, "punch_3"), (0.86, "bounce")],
}


def _smooth(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def _ease_in(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t


def _ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 2


def _snap_angle_360(deg: float, step: int = 15) -> int:
    """Snap angle into crisp Genesis Royal Rumble silhouette steps (multiples of 15 deg, never reverses!)."""
    return (int(round(deg / float(step))) * step) % 360


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _rr_quantize_progress(p: float, total_cels: int, smooth_run: bool = False) -> tuple[float, float]:
    """Map continuous progress `p` onto Sega Genesis *WWF Royal Rumble*'s stepped cel beat rhythm.

    Returns `(p_pose, p_pos)`:
      - `p_pose` steps cleanly on discrete RR cel boundaries so sprites & angles hold bold,
        unmistakable 16-bit wrestling poses for the full 6f / 7f cel duration!
      - `p_pos` uses a crisp RR Snap-and-Hold curve (rapid 35% snap into the cel's target
        position, then rock-solid 65% cel hold) so trajectories pop like authentic RR cels
        without causing multi-pixel landing snaps or clipping!
    """
    p = max(0.0, min(1.0, p))
    if p <= 0.0:
        return 0.0, 0.0
    if p >= 1.0:
        return 1.0, 1.0
    if smooth_run:
        # Irish Whip keeps smooth running handoff velocity while stepping attacker pose cleanly
        n = max(4, total_cels)
        ci = min(n - 1, int(p * n))
        return ci / float(n), p
    n = max(4, total_cels)
    cf = p * n
    ci = min(n - 1, int(cf))
    frac = cf - ci
    # Rapid 35% snap into cel coordinate -> rock-solid 65% cel hold (6-7f RR cadence!)
    snap = _smooth(min(1.0, frac / 0.35))
    p_pos = min(1.0, (ci + snap) / float(n))
    p_pose = min(1.0, (ci + (1.0 if frac >= 0.35 else 0.0)) / float(n))
    return p_pose, p_pos


def _sample_stages(stages: list[tuple[float, dict]], p: float) -> tuple[dict, float, float, float, float, float, float, float, float]:
    if p <= stages[0][0]:
        s = stages[0][1]
        return s, float(s["aa"]), float(s["va"]), float(s["ax"]), float(s.get("ay", 0.0)), float(s["az"]), float(s["vx"]), float(s.get("vy", 0.0)), float(s["vz"])

    for i in range(len(stages) - 1):
        t0, s0 = stages[i]
        t1, s1 = stages[i + 1]
        if p <= t1:
            raw = 0.0 if t1 <= t0 else (p - t0) / (t1 - t0)
            curve = s1.get("ease", "smooth")
            u = _ease_in(raw) if curve == "in" else (_ease_out(raw) if curve == "out" else (_smooth(raw) if curve == "smooth" else raw))
            aa = (float(s1["aa"]) if raw >= 0.50 else float(s0["aa"])) if s1.get("no_lerp_aa", False) else _lerp(s0["aa"], s1["aa"], u)
            va = (float(s1["va"]) if raw >= 0.50 else float(s0["va"])) if s1.get("no_lerp_va", False) else _lerp(s0["va"], s1["va"], u)
            ax = _lerp(s0["ax"], s1["ax"], u)
            ay = _lerp(s0.get("ay", 0.0), s1.get("ay", 0.0), u)
            az = _lerp(s0["az"], s1["az"], u)
            vx = _lerp(s0["vx"], s1["vx"], u)
            vy = _lerp(s0.get("vy", 0.0), s1.get("vy", 0.0), u)
            vz = _lerp(s0["vz"], s1["vz"], u)
            cur = s1 if raw >= 0.50 else s0
            pose_src = dict(cur)
            pose_src["ap"] = (s1["ap"] if raw >= 0.50 else s0["ap"]) if s1.get("no_lerp_aa", False) else (s0["ap"] if raw < 0.60 else s1["ap"])
            pose_src["vp"] = (s1["vp"] if raw >= 0.50 else s0["vp"]) if s1.get("no_lerp_va", False) else (s0["vp"] if raw < 0.60 else s1["vp"])
            pose_src["tremble"] = s0.get("tremble", False) and s1.get("tremble", False)
            pose_src["trail"] = s1.get("trail", False) and raw >= 0.15
            return pose_src, aa, va, ax, ay, az, vx, vy, vz

    s = stages[-1][1]
    return s, float(s["aa"]), float(s["va"]), float(s["ax"]), float(s.get("ay", 0.0)), float(s["az"]), float(s["vx"]), float(s.get("vy", 0.0)), float(s["vz"])


def _eval_keyframes(
    stages: list[tuple[float, dict]],
    p: float,
    atk_h_scale: float = 1.0,
    vic_h_scale: float = 1.0,
    rr_cels: int = 10,
    smooth_run: bool = False,
) -> MoveFrameState:
    """Evaluate RR stepped-cel silhouettes + snap-and-hold trajectories + dual-height grips."""
    p = max(0.0, min(1.0, p))
    p_pose, p_pos = _rr_quantize_progress(p, rr_cels, smooth_run=smooth_run)

    ahs = max(0.88, min(1.16, atk_h_scale))
    vhs = max(0.88, min(1.16, vic_h_scale))
    pair_hs = 0.55 * ahs + 0.45 * vhs

    pose_src, aa, va, _, _, _, _, _, _ = _sample_stages(stages, p_pose)
    _, _, _, ax, ay, az, vx, vy, vz = _sample_stages(stages, p_pos)

    # Crisp 2px Genesis strain buzz on apex holds (steps at RR ~10 Hz cadence)
    tremble = (2.0 if int(p * rr_cels * 2.0) % 2 == 0 else -2.0) if pose_src.get("tremble", False) else 0.0
    grip = _infer_grip_kind(pose_src, vz)
    atk_dx = ax * ahs
    atk_z = max(0.0, az * ahs)
    if grip != "none":
        _, _, z_comp = GRIP_ANCHORS.get(grip, (0.0, 0.0, 0.0))
        vic_dx = atk_dx + (vx - ax) * pair_hs + tremble
        if vz > 0.0:
            vic_z = max(0.0, vz * ahs + (ahs - vhs) * z_comp)
        else:
            vic_z = 0.0
        sock_z = GRIP_ANCHORS.get(grip, (80.0, 80.0, 0.0))[0] * ahs
        grip_dx = (atk_dx + vic_dx) * 0.5
        grip_z = max(vic_z + 18.0, min(sock_z, (sock_z + vic_z + 36.0) * 0.5))
    else:
        vic_dx = vx * ahs + tremble
        vic_z = max(0.0, vz * ahs)
        grip_dx = 0.0
        grip_z = 0.0

    return MoveFrameState(
        atk_pose=pose_src["ap"],
        atk_angle=_snap_angle_360(aa, step=15),
        atk_dx=atk_dx,
        atk_dy=ay,
        atk_z=atk_z,
        vic_pose=pose_src["vp"],
        vic_angle=_snap_angle_360(va, step=15),
        vic_dx=vic_dx,
        vic_dy=vy,
        vic_z=vic_z,
        vic_same_facing=pose_src.get("same", False),
        atk_in_front=pose_src.get("front", True),
        vic_trail=pose_src.get("trail", False),
        grip=grip,
        grip_dx=grip_dx,
        grip_z=grip_z,
    )


# =============================================================================
#  SEGA GENESIS WWF ROYAL RUMBLE MOVE CHOREOGRAPHY LIBRARY
#  10 Verified Standard Royal Rumble Moves + Hair Pull + All 18 Impact Finishers
# =============================================================================

MOVE_TIMELINES: dict[str, list[tuple[float, dict]]] = {
    # -------------------------------------------------------------------------
    #  1. BODY SLAM (RR 0x0B8/0x0BA — 6f x 8 = 48f, oy: +2 -> -44 -> -42 -> -22 -> +2)
    #     Fast crisp scoop-flip slam; attacker stays standing tall (nxt=0x000)!
    # -------------------------------------------------------------------------
    "BODY SLAM": [
        (0.00, dict(ap="grapple", aa=0, ax=-24, az=0, vp="hit", va=0, vx=24, vz=0, front=True, grip="collar")),
        (0.14, dict(ap="scoop_crouch", aa=-30, ax=-16, az=0, vp="vic_cradled", va=30, vx=14, vz=28, ease="out", front=True, grip="waist")),
        (0.26, dict(ap="cradle_lift", aa=0, ax=-8, az=0, vp="vic_cradled", va=60, vx=6, vz=66, ease="smooth", front=False, grip="cradle")),
        (0.40, dict(ap="cradle_lift", aa=0, ax=-6, az=0, vp="vic_cradled", va=75, vx=2, vz=86, ease="out", front=False, grip="cradle")),
        (0.44, dict(ap="overhead_hold", aa=0, ax=-4, az=0, vp="vic_overhead_flat", va=0, vx=2, vz=104, no_lerp_va=True, front=False, tremble=True, grip="overhead")),
        (0.58, dict(ap="overhead_hold", aa=0, ax=-4, az=0, vp="vic_overhead_flat", va=0, vx=6, vz=104, front=False, tremble=True, grip="overhead")),
        (0.75, dict(ap="slam_drive", aa=-30, ax=4, az=0, vp="vic_overhead_flat", va=0, vx=56, vz=0, ease="in", front=True, trail=True, grip="none")),
        (0.88, dict(ap="slam_drive", aa=-30, ax=-12, az=0, vp="vic_mat_bounce", va=0, vx=58, vz=18, ease="out", front=True, grip="none")),
        (1.00, dict(ap="idle", aa=0, ax=-24, az=0, vp="down", va=0, vx=58, vz=0, ease="in", front=True, grip="none")),
    ],

    # -------------------------------------------------------------------------
    #  2. VERTICAL SUPLEX (RR 0x0B4/0x0B6 — 7f x 11 = 77f, oy: +5 -> -52 -> -43 -> +5)
    #     Front facelock -> vertical hoist stall -> bridging throw (attacker nxt=0x04C)!
    # -------------------------------------------------------------------------
    "SUPLEX": [
        (0.00, dict(ap="facelock", aa=0, ax=-22, az=0, vp="vic_facelocked", va=0, vx=22, vz=0, front=True, grip="facelock")),
        (0.14, dict(ap="facelock", aa=-30, ax=-16, az=0, vp="vic_suplex_vert", va=-60, vx=10, vz=30, ease="out", front=True, grip="facelock")),
        (0.30, dict(ap="suplex_hold", aa=0, ax=-8, az=0, vp="vic_suplex_vert", va=-150, vx=-6, vz=98, ease="smooth", front=True, grip="shoulder")),
        (0.44, dict(ap="suplex_hold", aa=0, ax=-6, az=0, vp="vic_suplex_vert", va=-180, vx=-14, vz=116, ease="out", front=True, tremble=True, grip="shoulder")),
        (0.56, dict(ap="suplex_hold", aa=30, ax=-4, az=0, vp="vic_suplex_vert", va=-180, vx=-20, vz=114, front=True, tremble=True, grip="shoulder")),
        (0.66, dict(ap="suplex_bridge", aa=60, ax=8, az=10, vp="vic_suplex_vert", va=-240, vx=-48, vz=66, ease="in", front=False, trail=True, grip="shoulder")),
        (0.74, dict(ap="suplex_bridge", aa=90, ax=22, az=0, vp="vic_suplex_vert", va=-270, vx=-72, vz=0, ease="in", front=False, trail=True, grip="none")),
        (0.78, dict(ap="down", aa=0, ax=24, az=0, vp="vic_mat_bounce", va=0, vx=-74, vz=0, no_lerp_aa=True, no_lerp_va=True, front=False, grip="none")),
        (0.89, dict(ap="down", aa=0, ax=26, az=6, vp="vic_mat_bounce", va=0, vx=-74, vz=20, ease="out", front=False, grip="none")),
        (1.00, dict(ap="down", aa=0, ax=28, az=0, vp="down", va=0, vx=-74, vz=0, ease="in", front=False, grip="none")),
    ],

    # -------------------------------------------------------------------------
    #  3. BACK BODY DROP (RR 0x0C4/0x0C6 — 6f x 7/11, oy=-45, dX=+123)
    #     Standing duck -> explosive back-toss launch -> crash!
    # -------------------------------------------------------------------------
    "BACK DROP": [
        (0.00, dict(ap="backdrop_duck", aa=-15, ax=-14, az=0, vp="hit", va=0, vx=24, vz=0, front=True, grip="waist")),
        (0.15, dict(ap="backdrop_duck", aa=-30, ax=-8, az=0, vp="hit", va=-60, vx=16, vz=36, ease="out", front=True, grip="waist")),
        (0.30, dict(ap="backdrop_launch", aa=0, ax=2, az=0, vp="hit", va=-135, vx=2, vz=100, ease="out", front=False, trail=True, grip="shoulder")),
        (0.45, dict(ap="backdrop_launch", aa=15, ax=12, az=0, vp="hit", va=-180, vx=-24, vz=124, ease="smooth", front=False, trail=True, grip="none")),
        (0.58, dict(ap="backdrop_launch", aa=0, ax=18, az=0, vp="hit", va=-240, vx=-52, vz=72, ease="in", front=True, trail=True, grip="none")),
        (0.70, dict(ap="grapple", aa=0, ax=22, az=0, vp="hit", va=-270, vx=-74, vz=0, ease="in", front=True, trail=True, grip="none")),
        (0.73, dict(ap="grapple", aa=0, ax=24, az=0, vp="vic_mat_bounce", va=0, vx=-76, vz=0, no_lerp_va=True, front=True, grip="none")),
        (0.87, dict(ap="grapple", aa=0, ax=26, az=0, vp="vic_mat_bounce", va=0, vx=-76, vz=20, ease="out", front=True, grip="none")),
        (1.00, dict(ap="idle", aa=0, ax=26, az=0, vp="down", va=0, vx=-76, vz=0, ease="in", front=True, grip="none")),
    ],

    # -------------------------------------------------------------------------
    #  4. HIP TOSS (RR 0x0C0/0x0C2 — 6f x 7/11, oy=-87!!, dX=+183!!)
    #     Signature sky-high Genesis Royal Rumble hip toss launching victim far!
    # -------------------------------------------------------------------------
    "HIP TOSS": [
        (0.00, dict(ap="grapple", aa=0, ax=-18, az=0, vp="hit", va=0, vx=22, vz=0, front=True, grip="collar")),
        (0.14, dict(ap="hiptoss_pivot", aa=-15, ax=-12, az=0, vp="vic_cradled", va=-45, vx=10, vz=38, ease="out", front=True, grip="wrist")),
        (0.28, dict(ap="hiptoss_pivot", aa=0, ax=-2, az=0, vp="vic_cradled", va=-120, vx=-8, vz=112, ease="out", front=False, trail=True, grip="shoulder")),
        (0.42, dict(ap="hiptoss_hurl", aa=15, ax=10, az=0, vp="hit", va=-180, vx=-38, vz=142, ease="smooth", front=False, trail=True, grip="none")),
        (0.56, dict(ap="hiptoss_hurl", aa=0, ax=18, az=0, vp="hit", va=-240, vx=-66, vz=84, ease="in", front=True, trail=True, grip="none")),
        (0.68, dict(ap="slam_drive", aa=0, ax=22, az=0, vp="hit", va=-270, vx=-84, vz=0, ease="in", front=True, trail=True, grip="none")),
        (0.72, dict(ap="idle", aa=0, ax=24, az=0, vp="vic_mat_bounce", va=0, vx=-86, vz=0, no_lerp_va=True, front=True, grip="none")),
        (0.86, dict(ap="idle", aa=0, ax=24, az=0, vp="vic_mat_bounce", va=0, vx=-86, vz=24, ease="out", front=True, grip="none")),
        (1.00, dict(ap="idle", aa=0, ax=24, az=0, vp="down", va=0, vx=-86, vz=0, ease="in", front=True, grip="none")),
    ],

    # -------------------------------------------------------------------------
    #  5. HEADBUTT (RR 0x0B0/0x0B2 — 7f x 9 = 63f, non-knockdown stagger!)
    #     Collar clinch -> cock head back -> violent forehead smash -> recoil!
    # -------------------------------------------------------------------------
    "HEADBUTT": [
        (0.00, dict(ap="grapple", aa=0, ax=-22, az=0, vp="grapple", va=0, vx=22, vz=0, front=True, grip="collar")),
        (0.22, dict(ap="headbutt_cock", aa=15, ax=-26, az=0, vp="grapple", va=0, vx=20, vz=0, ease="out", front=True, grip="collar")),
        (0.36, dict(ap="headbutt_cock", aa=15, ax=-28, az=0, vp="hit", va=0, vx=18, vz=0, front=True, grip="collar")),
        (0.46, dict(ap="headbutt_smash", aa=-15, ax=-6, az=4, vp="hit", va=30, vx=16, vz=0, ease="in", front=True, grip="collar")),
        (0.62, dict(ap="headbutt_smash", aa=0, ax=-10, az=0, vp="hit", va=30, vx=34, vz=0, ease="out", front=True, grip="none")),
        (0.82, dict(ap="idle", aa=0, ax=-16, az=0, vp="gut_hit", va=15, vx=46, vz=0, ease="out", front=True, grip="none")),
        (1.00, dict(ap="idle", aa=0, ax=-16, az=0, vp="hit", va=0, vx=46, vz=0, ease="in", front=True, grip="none")),
    ],

    # -------------------------------------------------------------------------
    #  6. ATOMIC DROP (RR 0x0D4/0x0D6 — 7f x 15, oy=-61 -> knee spike -> 0x150 DIZZY!)
    #     Waist scoop -> high hoist -> drop onto attacker's raised knee -> tailbone hop!
    # -------------------------------------------------------------------------
    "ATOMIC DROP": [
        (0.00, dict(ap="atomic_scoop", aa=-15, ax=-20, az=0, vp="hit", va=0, vx=18, vz=0, same=True, front=False, grip="waist")),
        (0.18, dict(ap="cradle_lift", aa=0, ax=-14, az=0, vp="hit", va=0, vx=14, vz=64, ease="out", same=True, front=False, grip="cradle")),
        (0.36, dict(ap="atomic_hoist", aa=0, ax=-12, az=0, vp="hit", va=0, vx=12, vz=108, ease="out", same=True, front=False, tremble=True, grip="overhead")),
        (0.50, dict(ap="atomic_hoist", aa=0, ax=-12, az=0, vp="hit", va=0, vx=14, vz=104, same=True, front=False, tremble=True, grip="overhead")),
        (0.67, dict(ap="atomic_knee_spike", aa=0, ax=-14, az=0, vp="vic_tailbone_hop", va=0, vx=18, vz=20, ease="in", same=True, front=True, trail=True, grip="waist")),
        (0.80, dict(ap="atomic_knee_spike", aa=0, ax=-18, az=0, vp="vic_tailbone_hop", va=15, vx=38, vz=36, ease="out", same=True, front=True, grip="none")),
        (0.92, dict(ap="idle", aa=0, ax=-18, az=0, vp="vic_tailbone_hop", va=0, vx=44, vz=0, ease="in", same=True, front=True, grip="none")),
        (1.00, dict(ap="idle", aa=0, ax=-18, az=0, vp="dizzy", va=0, vx=44, vz=0, ease="in", same=True, front=True, grip="none")),
    ],

    # -------------------------------------------------------------------------
    #  7. PILEDRIVER (RR 0x0D8/0x0DA — 7f x 10 = 70f, oy=-49, nxt=0x000)
    #     Facelock -> vertical inverted hoist -> sit-out skull spike -> attacker stands!
    # -------------------------------------------------------------------------
    "PILEDRIVER": [
        (0.00, dict(ap="facelock", aa=0, ax=-20, az=0, vp="vic_facelocked", va=0, vx=22, vz=0, front=True, grip="facelock")),
        (0.16, dict(ap="scoop_crouch", aa=-30, ax=-14, az=0, vp="vic_suplex_vert", va=-90, vx=10, vz=30, ease="out", front=True, grip="waist")),
        (0.32, dict(ap="suplex_hold", aa=0, ax=-10, az=0, vp="vic_suplex_vert", va=-150, vx=-2, vz=76, ease="smooth", front=True, grip="shoulder")),
        (0.46, dict(ap="suplex_hold", aa=0, ax=-10, az=0, vp="vic_suplex_vert", va=-180, vx=-8, vz=98, ease="out", front=True, tremble=True, grip="shoulder")),
        (0.58, dict(ap="suplex_hold", aa=0, ax=-10, az=22, vp="vic_suplex_vert", va=-180, vx=-8, vz=112, ease="out", front=True, grip="shoulder")),
        (0.72, dict(ap="piledriver_sit", aa=0, ax=-14, az=0, vp="vic_suplex_vert", va=-180, vx=-4, vz=8, ease="in", front=True, trail=True, grip="none")),
        (0.84, dict(ap="piledriver_sit", aa=0, ax=-16, az=0, vp="vic_suplex_vert", va=-240, vx=26, vz=24, ease="out", front=True, trail=True, grip="none")),
        (0.90, dict(ap="scoop_crouch", aa=0, ax=-16, az=0, vp="vic_mat_bounce", va=0, vx=40, vz=14, no_lerp_va=True, front=True, grip="none")),
        (1.00, dict(ap="idle", aa=0, ax=-16, az=0, vp="down", va=0, vx=42, vz=0, ease="in", front=True, grip="none")),
    ],

    # -------------------------------------------------------------------------
    #  8. IRISH WHIP (RR 0x0BC/0x0BE — 6f x 7 = 42f, dX=+80 -> 0x62 run)
    # -------------------------------------------------------------------------
    "IRISH WHIP": [
        (0.00, dict(ap="whip_pull", aa=30, ax=-24, az=0, vp="grapple", va=0, vx=24, vz=0, front=True, grip="wrist")),
        (0.20, dict(ap="whip_pull", aa=30, ax=-34, az=0, vp="hit", va=-30, vx=10, vz=0, ease="out", front=True, grip="wrist")),
        (0.42, dict(ap="grapple", aa=0, ax=-18, az=0, vp="hit", va=-30, vx=30, vz=0, ease="smooth", same=True, front=False, grip="wrist")),
        (0.64, dict(ap="whip_hurl", aa=-30, ax=-4, az=0, vp="run", va=0, vx=72, vz=0, ease="in", same=True, front=True, trail=True, grip="none")),
        (0.82, dict(ap="whip_hurl", aa=0, ax=-8, az=0, vp="run", va=0, vx=104, vz=0, ease="linear", same=True, front=True, trail=True, grip="none")),
        (1.00, dict(ap="idle", aa=0, ax=-14, az=0, vp="run", va=0, vx=134, vz=0, ease="linear", same=True, front=True, grip="none")),
    ],

    # -------------------------------------------------------------------------
    #  9. EYE RAKE (RR Foul 0x0CC/0x0CE — 7f x 11 = 77f, imp cel 6)
    #     Reaches across face -> quick claw rake across eyes -> victim blinded!
    # -------------------------------------------------------------------------
    "EYE RAKE": [
        (0.00, dict(ap="grapple", aa=0, ax=-22, az=0, vp="grapple", va=0, vx=22, vz=0, front=True, grip="collar")),
        (0.24, dict(ap="eye_rake_wind", aa=0, ax=-20, az=0, vp="hit", va=0, vx=18, vz=0, ease="out", front=True, grip="collar")),
        (0.44, dict(ap="eye_rake_swipe", aa=0, ax=-8, az=0, vp="vic_blinded", va=15, vx=22, vz=0, ease="in", front=True, grip="collar")),
        (0.58, dict(ap="eye_rake_swipe", aa=-15, ax=-10, az=0, vp="vic_blinded", va=15, vx=34, vz=0, ease="out", front=True, grip="none")),
        (0.80, dict(ap="idle", aa=0, ax=-18, az=0, vp="vic_blinded", va=0, vx=46, vz=0, ease="out", front=True, grip="none")),
        (1.00, dict(ap="idle", aa=0, ax=-18, az=0, vp="vic_blinded", va=0, vx=48, vz=0, ease="in", front=True, grip="none")),
    ],

    # -------------------------------------------------------------------------
    #  10. CHOKEHOLD (RR Foul 0x0D0/0x0D2 — 6f x 12 = 72f -> nxt=0x150 DIZZY!)
    #      Two hands locked around throat -> 3 crisp RR choke-shake cels -> shove!
    # -------------------------------------------------------------------------
    "CHOKEHOLD": [
        (0.00, dict(ap="choke_grab", aa=0, ax=-20, az=0, vp="vic_choked", va=0, vx=20, vz=0, front=True, grip="collar")),
        (0.20, dict(ap="choke_wrench", aa=0, ax=-16, az=0, vp="vic_choked", va=15, vx=16, vz=0, front=True, tremble=True, grip="collar")),
        (0.38, dict(ap="choke_grab", aa=0, ax=-22, az=0, vp="vic_choked", va=0, vx=14, vz=0, front=True, tremble=True, grip="collar")),
        (0.56, dict(ap="choke_wrench", aa=0, ax=-14, az=0, vp="vic_choked", va=15, vx=18, vz=0, front=True, tremble=True, grip="collar")),
        (0.76, dict(ap="whip_hurl", aa=-15, ax=-8, az=0, vp="hit", va=30, vx=36, vz=0, ease="out", front=True, grip="none")),
        (0.90, dict(ap="idle", aa=0, ax=-18, az=0, vp="dizzy", va=0, vx=46, vz=0, ease="out", front=True, grip="none")),
        (1.00, dict(ap="idle", aa=0, ax=-18, az=0, vp="dizzy", va=0, vx=46, vz=0, ease="in", front=True, grip="none")),
    ],

    # -------------------------------------------------------------------------
    #  11. HAIR PULL / PICK UP (RR 0x0C8/0x0CA — 6f x 6 = 36f -> chains to Grapple)
    # -------------------------------------------------------------------------
    "HAIR PULL": [
        (0.00, dict(ap="hair_pull_reach", aa=-30, ax=-46, az=0, vp="down", va=0, vx=0, vz=0, front=True, grip="collar")),
        (0.35, dict(ap="hair_pull_reach", aa=0, ax=-40, az=0, vp="getup", va=0, vx=4, vz=0, front=True, grip="collar")),
        (0.72, dict(ap="grapple", aa=0, ax=-34, az=0, vp="hit", va=0, vx=16, vz=0, front=True, grip="collar")),
        (1.00, dict(ap="grapple", aa=0, ax=-32, az=0, vp="grapple", va=0, vx=28, vz=0, front=True, grip="collar")),
    ],

    # =========================================================================
    #  DIRECT GENESIS WWF ROYAL RUMBLE FINISHERS + 16-FRAME SIGNATURE ART (`fin_00..fin_13`)
    # =========================================================================

    # HULK HOGAN — ATOMIC LEG DROP (RR 0x170: 6f x 10)
    "ATOMIC LEG DROP": [
        (0.00, dict(ap="fin_00", aa=0, ax=-62, az=0, vp="down", va=0, vx=36, vz=0, front=True, grip="none")),
        (0.24, dict(ap="fin_03", aa=0, ax=-18, az=14, vp="down", va=0, vx=36, vz=0, ease="linear", front=True, grip="none")),
        (0.46, dict(ap="fin_07", aa=0, ax=10, az=94, vp="down", va=0, vx=36, vz=0, ease="out", front=True, trail=True, grip="none")),
        (0.60, dict(ap="fin_09", aa=0, ax=16, az=82, vp="down", va=0, vx=36, vz=0, front=True, trail=True, grip="none")),
        (0.74, dict(ap="fin_10", aa=0, ax=18, az=0, vp="vic_mat_bounce", va=0, vx=36, vz=0, ease="in", front=True, grip="none")),
        (0.87, dict(ap="fin_11", aa=0, ax=14, az=0, vp="vic_mat_bounce", va=0, vx=38, vz=24, ease="out", front=True, grip="none")),
        (1.00, dict(ap="fin_13", aa=0, ax=10, az=0, vp="down", va=0, vx=38, vz=0, ease="in", front=True, grip="none")),
    ],

    # SCOTT HALL — OUTSIDER'S EDGE (RR Razor Ramon 0x16E/0x15A — keeps `taunt` at 0.18 & 1.00!)
    "OUTSIDER'S EDGE": [
        (0.00, dict(ap="fin_00", aa=0, ax=-22, az=0, vp="vic_facelocked", va=0, vx=22, vz=0, front=True, grip="facelock")),
        (0.16, dict(ap="taunt", aa=0, ax=-22, az=0, vp="vic_facelocked", va=0, vx=16, vz=0, ease="out", front=True, grip="facelock")),
        (0.32, dict(ap="fin_05", aa=0, ax=-14, az=0, vp="vic_cradled", va=60, vx=4, vz=76, ease="out", front=False, grip="cradle")),
        (0.44, dict(ap="fin_07", aa=0, ax=-10, az=0, vp="vic_overhead_flat", va=0, vx=-2, vz=132, no_lerp_va=True, front=False, tremble=True, grip="overhead")),
        (0.62, dict(ap="fin_09", aa=0, ax=6, az=4, vp="vic_overhead_flat", va=0, vx=16, vz=138, ease="linear", front=False, tremble=True, grip="overhead")),
        (0.78, dict(ap="fin_10", aa=0, ax=-6, az=0, vp="vic_overhead_flat", va=0, vx=82, vz=0, ease="in", front=True, trail=True, grip="none")),
        (0.89, dict(ap="fin_12", aa=0, ax=-14, az=0, vp="vic_mat_bounce", va=0, vx=84, vz=26, ease="out", front=True, grip="none")),
        (1.00, dict(ap="taunt", aa=0, ax=-16, az=0, vp="down", va=0, vx=84, vz=0, ease="in", front=True, grip="none")),
    ],

    # MACHO MAN — MACHO ELBOW DROP (RR Randy Savage 0x166/0x152)
    "MACHO ELBOW DROP": [
        (0.00, dict(ap="fin_01", aa=0, ax=-50, az=0, vp="down", va=0, vx=34, vz=0, front=True, grip="none")),
        (0.16, dict(ap="fin_04", aa=0, ax=-26, az=54, vp="down", va=0, vx=34, vz=0, ease="out", front=True, trail=True, grip="none")),
        (0.36, dict(ap="fin_07", aa=0, ax=8, az=118, vp="down", va=0, vx=34, vz=0, ease="out", front=True, trail=True, grip="none")),
        (0.52, dict(ap="fin_08", aa=0, ax=16, az=114, vp="down", va=0, vx=34, vz=0, front=True, trail=True, grip="none")),
        (0.62, dict(ap="fin_09", aa=0, ax=22, az=64, vp="down", va=0, vx=34, vz=0, ease="in", front=True, trail=True, grip="none")),
        (0.72, dict(ap="fin_10", aa=0, ax=22, az=0, vp="vic_mat_bounce", va=0, vx=34, vz=0, ease="in", front=True, grip="none")),
        (0.86, dict(ap="fin_12", aa=0, ax=18, az=0, vp="vic_mat_bounce", va=0, vx=34, vz=24, ease="out", front=True, grip="none")),
        (1.00, dict(ap="fin_13", aa=0, ax=14, az=0, vp="down", va=0, vx=34, vz=0, ease="in", front=True, grip="none")),
    ],

    # =========================================================================
    #  ROYAL RUMBLE-STYLE ADAPTED SIGNATURE FINISHERS (15 NON-RR IMPACT LEGENDS)
    # =========================================================================

    # STONE COLD STUNNER
    "STONE COLD STUNNER": [
        (0.00, dict(ap="fin_00", aa=0, ax=-34, az=0, vp="gut_hit", va=0, vx=24, vz=0, front=True, grip="none")),
        (0.16, dict(ap="fin_02", aa=0, ax=-30, az=0, vp="vic_facelocked", va=0, vx=20, vz=0, ease="out", front=True, grip="collar")),
        (0.32, dict(ap="fin_05", aa=0, ax=8, az=0, vp="vic_facelocked", va=0, vx=-8, vz=0, same=True, front=True, grip="facelock")),
        (0.48, dict(ap="fin_08", aa=0, ax=-4, az=22, vp="gut_hit", va=0, vx=8, vz=14, ease="out", same=True, front=True, grip="facelock")),
        (0.66, dict(ap="fin_10", aa=0, ax=-18, az=0, vp="gut_hit", va=0, vx=16, vz=10, ease="in", same=True, front=True, trail=True, grip="none")),
        (0.78, dict(ap="fin_11", aa=0, ax=-26, az=0, vp="vic_suplex_vert", va=60, vx=46, vz=56, ease="out", same=True, front=True, trail=True, grip="none")),
        (0.88, dict(ap="fin_12", aa=0, ax=-28, az=0, vp="vic_suplex_vert", va=90, vx=64, vz=14, ease="in", same=True, front=True, trail=True, grip="none")),
        (0.91, dict(ap="fin_12", aa=0, ax=-28, az=0, vp="vic_mat_bounce", va=0, vx=68, vz=16, no_lerp_va=True, same=True, front=True, grip="none")),
        (1.00, dict(ap="fin_13", aa=0, ax=-28, az=0, vp="down", va=0, vx=68, vz=0, ease="in", same=True, front=True, grip="none")),
    ],

    # ROCK BOTTOM
    "ROCK BOTTOM": [
        (0.00, dict(ap="fin_01", aa=0, ax=-18, az=0, vp="hit", va=0, vx=18, vz=0, front=True, grip="collar")),
        (0.20, dict(ap="fin_05", aa=0, ax=-8, az=12, vp="vic_cradled", va=60, vx=8, vz=64, ease="out", front=True, trail=True, grip="cradle")),
        (0.40, dict(ap="fin_07", aa=0, ax=8, az=28, vp="vic_overhead_flat", va=0, vx=24, vz=100, no_lerp_va=True, front=True, trail=True, grip="shoulder")),
        (0.56, dict(ap="fin_08", aa=0, ax=12, az=22, vp="vic_overhead_flat", va=0, vx=34, vz=84, front=True, trail=True, grip="shoulder")),
        (0.74, dict(ap="fin_10", aa=0, ax=22, az=0, vp="vic_overhead_flat", va=0, vx=58, vz=0, ease="in", front=True, trail=True, grip="none")),
        (0.87, dict(ap="fin_12", aa=0, ax=18, az=0, vp="vic_mat_bounce", va=0, vx=60, vz=22, ease="out", front=True, grip="none")),
        (1.00, dict(ap="fin_13", aa=0, ax=14, az=0, vp="down", va=0, vx=60, vz=0, ease="in", front=True, grip="none")),
    ],

    # SWEET CHIN MUSIC
    "SWEET CHIN MUSIC": [
        (0.00, dict(ap="fin_00", aa=0, ax=-54, az=0, vp="hit", va=0, vx=42, vz=0, front=True, grip="none")),
        (0.12, dict(ap="fin_01", aa=0, ax=-52, az=10, vp="hit", va=0, vx=42, vz=0, ease="out", front=True, grip="none")),
        (0.22, dict(ap="fin_02", aa=0, ax=-52, az=0, vp="hit", va=0, vx=42, vz=0, ease="in", front=True, grip="none")),
        (0.38, dict(ap="fin_05", aa=0, ax=-24, az=0, vp="hit", va=0, vx=40, vz=0, ease="linear", front=True, grip="none")),
        (0.56, dict(ap="fin_09", aa=0, ax=-10, az=12, vp="hit", va=30, vx=44, vz=16, ease="out", front=True, trail=True, grip="none")),
        (0.72, dict(ap="fin_10", aa=0, ax=-12, az=0, vp="vic_cradled", va=60, vx=74, vz=48, ease="out", front=True, trail=True, grip="none")),
        (0.84, dict(ap="fin_12", aa=0, ax=-14, az=0, vp="vic_cradled", va=90, vx=92, vz=14, ease="in", front=True, trail=True, grip="none")),
        (0.88, dict(ap="fin_12", aa=0, ax=-16, az=0, vp="vic_mat_bounce", va=0, vx=96, vz=16, no_lerp_va=True, front=True, grip="none")),
        (1.00, dict(ap="fin_13", aa=0, ax=-18, az=0, vp="down", va=0, vx=96, vz=0, ease="in", front=True, grip="none")),
    ],

    # SCISSOR KICK
    "SCISSOR KICK": [
        (0.00, dict(ap="fin_01", aa=0, ax=-52, az=0, vp="vic_facelocked", va=0, vx=32, vz=0, front=True, grip="none")),
        (0.22, dict(ap="fin_04", aa=0, ax=-22, az=0, vp="vic_facelocked", va=0, vx=32, vz=0, ease="linear", front=True, grip="none")),
        (0.42, dict(ap="fin_08", aa=0, ax=0, az=68, vp="vic_facelocked", va=0, vx=32, vz=0, ease="out", front=True, trail=True, grip="none")),
        (0.66, dict(ap="fin_10", aa=0, ax=12, az=10, vp="vic_cradled", va=90, vx=52, vz=0, ease="in", front=True, trail=True, grip="none")),
        (0.72, dict(ap="fin_11", aa=0, ax=4, az=0, vp="vic_mat_bounce", va=0, vx=62, vz=8, no_lerp_va=True, front=True, grip="none")),
        (0.86, dict(ap="fin_12", aa=0, ax=-8, az=0, vp="vic_mat_bounce", va=0, vx=68, vz=20, ease="out", front=True, grip="none")),
        (1.00, dict(ap="fin_13", aa=0, ax=-12, az=0, vp="down", va=0, vx=68, vz=0, ease="in", front=True, grip="none")),
    ],

    # EARTHQUAKE SPLASH
    "EARTHQUAKE SPLASH": [
        (0.00, dict(ap="fin_00", aa=0, ax=-62, az=0, vp="down", va=0, vx=34, vz=0, front=True, grip="none")),
        (0.10, dict(ap="fin_01", aa=0, ax=-60, az=12, vp="down", va=0, vx=34, vz=0, ease="out", front=True, grip="none")),
        (0.18, dict(ap="fin_02", aa=0, ax=-58, az=0, vp="down", va=0, vx=34, vz=0, ease="in", front=True, grip="none")),
        (0.28, dict(ap="fin_03", aa=0, ax=-56, az=12, vp="down", va=0, vx=34, vz=0, ease="out", front=True, grip="none")),
        (0.44, dict(ap="fin_05", aa=0, ax=-18, az=8, vp="down", va=0, vx=34, vz=0, ease="linear", front=True, grip="none")),
        (0.58, dict(ap="fin_08", aa=0, ax=18, az=90, vp="down", va=0, vx=34, vz=0, ease="out", front=True, trail=True, grip="none")),
        (0.74, dict(ap="fin_10", aa=0, ax=22, az=0, vp="vic_mat_bounce", va=0, vx=34, vz=0, ease="in", front=True, trail=True, grip="none")),
        (0.87, dict(ap="fin_11", aa=0, ax=18, az=0, vp="vic_mat_bounce", va=0, vx=34, vz=24, ease="out", front=True, grip="none")),
        (1.00, dict(ap="fin_13", aa=0, ax=14, az=0, vp="down", va=0, vx=34, vz=0, ease="in", front=True, grip="none")),
    ],

    # BANZAI DROP
    "BANZAI DROP": [
        (0.00, dict(ap="fin_01", aa=0, ax=-34, az=0, vp="down", va=0, vx=32, vz=0, front=True, grip="none")),
        (0.16, dict(ap="fin_04", aa=0, ax=-24, az=0, vp="down", va=0, vx=32, vz=0, ease="out", front=True, grip="none")),
        (0.36, dict(ap="fin_07", aa=0, ax=8, az=108, vp="down", va=0, vx=32, vz=0, ease="out", front=True, trail=True, grip="none")),
        (0.54, dict(ap="fin_08", aa=0, ax=18, az=104, vp="down", va=0, vx=32, vz=0, front=True, tremble=True, grip="none")),
        (0.72, dict(ap="fin_10", aa=0, ax=20, az=0, vp="vic_mat_bounce", va=0, vx=32, vz=0, ease="in", front=True, trail=True, grip="none")),
        (0.86, dict(ap="fin_11", aa=0, ax=16, az=0, vp="vic_mat_bounce", va=0, vx=32, vz=26, ease="out", front=True, grip="none")),
        (1.00, dict(ap="fin_13", aa=0, ax=14, az=0, vp="down", va=0, vx=32, vz=0, ease="in", front=True, grip="none")),
    ],

    # SYCHO POWERBOMB
    "SYCHO POWERBOMB": [
        (0.00, dict(ap="fin_00", aa=0, ax=-22, az=0, vp="vic_facelocked", va=0, vx=22, vz=0, front=True, grip="facelock")),
        (0.12, dict(ap="fin_02", aa=0, ax=-20, az=0, vp="gut_hit", va=0, vx=20, vz=0, ease="out", front=True, grip="collar")),
        (0.24, dict(ap="fin_04", aa=0, ax=-16, az=0, vp="vic_cradled", va=30, vx=12, vz=36, ease="out", front=True, grip="waist")),
        (0.38, dict(ap="fin_06", aa=0, ax=-10, az=0, vp="vic_cradled", va=75, vx=4, vz=94, ease="smooth", front=False, grip="cradle")),
        (0.46, dict(ap="fin_08", aa=0, ax=-8, az=0, vp="vic_overhead_flat", va=0, vx=0, vz=134, no_lerp_va=True, front=False, tremble=True, grip="overhead")),
        (0.64, dict(ap="fin_09", aa=0, ax=8, az=6, vp="vic_overhead_flat", va=0, vx=18, vz=142, ease="smooth", front=False, tremble=True, grip="overhead")),
        (0.79, dict(ap="fin_10", aa=0, ax=14, az=0, vp="vic_overhead_flat", va=0, vx=68, vz=0, ease="in", front=True, trail=True, grip="none")),
        (0.90, dict(ap="fin_11", aa=0, ax=10, az=0, vp="vic_mat_bounce", va=0, vx=72, vz=26, ease="out", front=True, grip="none")),
        (1.00, dict(ap="fin_12", aa=0, ax=6, az=0, vp="down", va=0, vx=72, vz=0, ease="in", front=True, grip="none")),
    ],

    # ATTITUDE ADJUSTMENT
    "ATTITUDE ADJUSTMENT": [
        (0.00, dict(ap="fin_01", aa=0, ax=-22, az=0, vp="hit", va=0, vx=20, vz=0, front=True, grip="waist")),
        (0.16, dict(ap="fin_05", aa=0, ax=-14, az=0, vp="vic_cradled", va=60, vx=4, vz=62, ease="out", front=False, grip="cradle")),
        (0.30, dict(ap="fin_07", aa=0, ax=-10, az=0, vp="vic_overhead_flat", va=0, vx=0, vz=100, no_lerp_va=True, front=False, tremble=True, grip="shoulder")),
        (0.50, dict(ap="fin_08", aa=0, ax=-10, az=0, vp="vic_overhead_flat", va=0, vx=2, vz=104, front=False, tremble=True, grip="shoulder")),
        (0.64, dict(ap="fin_10", aa=0, ax=-4, az=0, vp="vic_cradled", va=180, vx=38, vz=106, no_lerp_va=True, ease="out", front=True, trail=True, grip="none")),
        (0.76, dict(ap="fin_11", aa=0, ax=-14, az=0, vp="vic_cradled", va=270, vx=66, vz=14, ease="in", front=True, trail=True, grip="none")),
        (0.80, dict(ap="fin_12", aa=0, ax=-16, az=0, vp="vic_mat_bounce", va=0, vx=68, vz=0, no_lerp_va=True, front=True, grip="none")),
        (0.90, dict(ap="fin_12", aa=0, ax=-20, az=0, vp="vic_mat_bounce", va=0, vx=68, vz=22, ease="out", front=True, grip="none")),
        (1.00, dict(ap="fin_13", aa=0, ax=-22, az=0, vp="down", va=0, vx=68, vz=0, ease="in", front=True, grip="none")),
    ],

    # SNAKE DDT
    "SNAKE DDT": [
        (0.00, dict(ap="fin_00", aa=0, ax=-20, az=0, vp="vic_facelocked", va=0, vx=20, vz=0, front=True, grip="facelock")),
        (0.16, dict(ap="fin_02", aa=0, ax=-24, az=0, vp="vic_facelocked", va=0, vx=16, vz=0, ease="out", front=True, grip="facelock")),
        (0.30, dict(ap="fin_05", aa=0, ax=-18, az=0, vp="vic_facelocked", va=-30, vx=12, vz=6, ease="smooth", front=True, tremble=True, grip="facelock")),
        (0.44, dict(ap="fin_08", aa=0, ax=-30, az=10, vp="vic_suplex_vert", va=-120, vx=16, vz=36, ease="out", front=True, trail=True, grip="facelock")),
        (0.58, dict(ap="fin_10", aa=0, ax=-40, az=4, vp="vic_suplex_vert", va=-165, vx=26, vz=20, ease="in", front=True, trail=True, grip="facelock")),
        (0.68, dict(ap="fin_11", aa=0, ax=-44, az=0, vp="vic_suplex_vert", va=-180, vx=36, vz=10, no_lerp_aa=True, ease="in", front=True, trail=True, grip="none")),
        (0.81, dict(ap="fin_12", aa=0, ax=-44, az=0, vp="vic_suplex_vert", va=-270, vx=58, vz=16, ease="out", front=True, trail=True, grip="none")),
        (0.85, dict(ap="fin_12", aa=0, ax=-44, az=0, vp="vic_mat_bounce", va=0, vx=62, vz=20, no_lerp_va=True, front=True, grip="none")),
        (1.00, dict(ap="fin_12", aa=0, ax=-44, az=0, vp="down", va=0, vx=62, vz=0, ease="in", front=True, grip="none")),
    ],

    # PERFECT-PLEX
    "PERFECT-PLEX": [
        (0.00, dict(ap="fin_00", aa=0, ax=-22, az=0, vp="vic_facelocked", va=0, vx=22, vz=0, front=True, grip="facelock")),
        (0.14, dict(ap="fin_04", aa=0, ax=-16, az=0, vp="vic_cradled", va=-60, vx=10, vz=32, ease="out", front=True, grip="cradle")),
        (0.30, dict(ap="fin_06", aa=0, ax=-8, az=0, vp="vic_suplex_vert", va=-150, vx=-6, vz=108, ease="smooth", front=True, grip="shoulder")),
        (0.44, dict(ap="fin_08", aa=0, ax=-4, az=4, vp="vic_suplex_vert", va=-180, vx=-14, vz=126, ease="out", front=True, tremble=True, grip="shoulder")),
        (0.58, dict(ap="fin_09", aa=0, ax=8, az=14, vp="vic_suplex_vert", va=-225, vx=-38, vz=94, ease="in", front=False, trail=True, grip="shoulder")),
        (0.76, dict(ap="fin_10", aa=0, ax=24, az=2, vp="vic_suplex_vert", va=-270, vx=-66, vz=0, ease="in", front=False, trail=True, grip="waist")),
        (0.81, dict(ap="fin_11", aa=0, ax=24, az=0, vp="vic_mat_bounce", va=0, vx=-68, vz=14, no_lerp_va=True, ease="out", front=False, grip="waist")),
        (0.92, dict(ap="fin_11", aa=0, ax=26, az=0, vp="down", va=0, vx=-68, vz=0, ease="smooth", front=False, grip="waist")),
        (1.00, dict(ap="fin_12", aa=0, ax=28, az=0, vp="down", va=0, vx=-68, vz=0, no_lerp_aa=True, ease="in", front=False, grip="none")),
    ],

    # RUDE AWAKENING
    "RUDE AWAKENING": [
        (0.00, dict(ap="fin_00", aa=0, ax=10, az=0, vp="hit", va=0, vx=-12, vz=0, same=True, front=True, grip="collar")),
        (0.14, dict(ap="fin_02", aa=0, ax=14, az=0, vp="gut_hit", va=-15, vx=-6, vz=6, ease="out", same=True, front=True, tremble=True, grip="waist")),
        (0.28, dict(ap="fin_05", aa=0, ax=10, az=0, vp="gut_hit", va=15, vx=-4, vz=12, ease="smooth", same=True, front=True, tremble=True, grip="waist")),
        (0.44, dict(ap="fin_08", aa=0, ax=-6, az=34, vp="vic_suplex_vert", va=45, vx=16, vz=48, no_lerp_aa=True, no_lerp_va=True, ease="out", same=True, front=True, trail=True, grip="shoulder")),
        (0.60, dict(ap="fin_10", aa=0, ax=-24, az=10, vp="vic_suplex_vert", va=90, vx=38, vz=16, ease="in", same=True, front=True, trail=True, grip="shoulder")),
        (0.72, dict(ap="fin_11", aa=0, ax=-30, az=0, vp="vic_mat_bounce", va=0, vx=48, vz=0, no_lerp_aa=True, no_lerp_va=True, same=True, front=True, grip="none")),
        (0.86, dict(ap="fin_12", aa=0, ax=-30, az=4, vp="vic_mat_bounce", va=0, vx=50, vz=22, ease="out", same=True, front=True, grip="none")),
        (1.00, dict(ap="fin_12", aa=0, ax=-30, az=0, vp="down", va=0, vx=50, vz=0, ease="in", same=True, front=True, grip="none")),
    ],

    # JACKKNIFE POWERBOMB
    "JACKKNIFE POWERBOMB": [
        (0.00, dict(ap="fin_00", aa=0, ax=-22, az=0, vp="vic_facelocked", va=0, vx=22, vz=0, front=True, grip="facelock")),
        (0.16, dict(ap="fin_04", aa=0, ax=-16, az=0, vp="vic_cradled", va=30, vx=12, vz=30, ease="out", front=True, grip="waist")),
        (0.32, dict(ap="fin_06", aa=0, ax=-12, az=0, vp="vic_cradled", va=60, vx=4, vz=78, ease="smooth", front=False, grip="cradle")),
        (0.44, dict(ap="fin_08", aa=0, ax=-10, az=0, vp="vic_overhead_flat", va=0, vx=0, vz=124, no_lerp_va=True, front=False, tremble=True, grip="overhead")),
        (0.62, dict(ap="fin_09", aa=0, ax=-10, az=0, vp="vic_overhead_flat", va=0, vx=4, vz=130, front=False, tremble=True, grip="overhead")),
        (0.80, dict(ap="fin_10", aa=0, ax=-16, az=0, vp="vic_overhead_flat", va=0, vx=72, vz=0, ease="in", front=True, trail=True, grip="none")),
        (0.90, dict(ap="fin_12", aa=0, ax=-20, az=0, vp="vic_mat_bounce", va=0, vx=74, vz=24, ease="out", front=True, grip="none")),
        (1.00, dict(ap="fin_13", aa=0, ax=-24, az=0, vp="down", va=0, vx=74, vz=0, ease="in", front=True, grip="none")),
    ],

    # GORILLA PRESS
    "GORILLA PRESS": [
        (0.00, dict(ap="fin_01", aa=0, ax=-22, az=0, vp="hit", va=0, vx=22, vz=0, front=True, grip="waist")),
        (0.14, dict(ap="fin_05", aa=0, ax=-14, az=0, vp="vic_cradled", va=60, vx=6, vz=64, ease="out", front=False, grip="cradle")),
        (0.28, dict(ap="fin_07", aa=0, ax=-8, az=0, vp="vic_overhead_flat", va=0, vx=0, vz=114, no_lerp_va=True, front=False, tremble=True, grip="overhead")),
        (0.42, dict(ap="fin_08", aa=0, ax=-8, az=0, vp="vic_overhead_flat", va=0, vx=0, vz=134, ease="out", front=False, tremble=True, grip="overhead")),
        (0.52, dict(ap="fin_07", aa=0, ax=-8, az=0, vp="vic_overhead_flat", va=0, vx=0, vz=114, ease="in", front=False, tremble=True, grip="overhead")),
        (0.64, dict(ap="fin_09", aa=0, ax=-8, az=0, vp="vic_overhead_flat", va=0, vx=2, vz=138, ease="out", front=False, tremble=True, grip="overhead")),
        (0.80, dict(ap="fin_10", aa=0, ax=-18, az=0, vp="vic_overhead_flat", va=0, vx=70, vz=0, ease="in", front=True, trail=True, grip="none")),
        (0.90, dict(ap="fin_12", aa=0, ax=-22, az=0, vp="vic_mat_bounce", va=0, vx=72, vz=22, ease="out", front=True, grip="none")),
        (1.00, dict(ap="fin_13", aa=0, ax=-24, az=0, vp="down", va=0, vx=72, vz=0, ease="in", front=True, grip="none")),
    ],

    # DIAMOND CUTTER
    "DIAMOND CUTTER": [
        (0.00, dict(ap="fin_01", aa=0, ax=10, az=0, vp="hit", va=0, vx=-10, vz=0, same=True, front=True, grip="collar")),
        (0.16, dict(ap="fin_04", aa=0, ax=12, az=0, vp="hit", va=-30, vx=-4, vz=0, ease="out", same=True, front=True, grip="facelock")),
        (0.36, dict(ap="fin_08", aa=0, ax=-2, az=38, vp="vic_suplex_vert", va=-60, vx=12, vz=38, no_lerp_aa=True, ease="out", same=True, front=True, trail=True, grip="facelock")),
        (0.54, dict(ap="fin_10", aa=0, ax=-18, az=20, vp="vic_suplex_vert", va=-90, vx=30, vz=22, ease="in", same=True, front=True, trail=True, grip="facelock")),
        (0.70, dict(ap="fin_11", aa=0, ax=-26, az=0, vp="vic_suplex_vert", va=-90, vx=50, vz=0, no_lerp_aa=True, ease="in", same=True, front=True, trail=True, grip="none")),
        (0.74, dict(ap="fin_12", aa=0, ax=-26, az=0, vp="vic_mat_bounce", va=0, vx=54, vz=4, no_lerp_va=True, same=False, front=True, grip="none")),
        (0.87, dict(ap="fin_12", aa=0, ax=-26, az=0, vp="vic_mat_bounce", va=0, vx=56, vz=20, ease="out", same=False, front=True, grip="none")),
        (1.00, dict(ap="fin_12", aa=0, ax=-26, az=0, vp="down", va=0, vx=56, vz=0, ease="in", same=False, front=True, grip="none")),
    ],

    # SCORPION DEATH DROP
    "SCORPION DEATH DROP": [
        (0.00, dict(ap="fin_00", aa=0, ax=-16, az=0, vp="hit", va=0, vx=10, vz=0, same=True, front=False, grip="facelock")),
        (0.20, dict(ap="fin_04", aa=0, ax=-18, az=0, vp="gut_hit", va=0, vx=10, vz=0, ease="out", same=True, front=False, grip="facelock")),
        (0.42, dict(ap="fin_08", aa=0, ax=-22, az=22, vp="vic_suplex_vert", va=60, vx=20, vz=24, no_lerp_aa=True, no_lerp_va=True, ease="out", same=True, front=False, trail=True, grip="facelock")),
        (0.60, dict(ap="fin_10", aa=0, ax=-28, az=8, vp="vic_suplex_vert", va=90, vx=36, vz=10, ease="in", same=True, front=False, trail=True, grip="facelock")),
        (0.72, dict(ap="fin_11", aa=0, ax=-32, az=0, vp="vic_mat_bounce", va=0, vx=44, vz=0, no_lerp_aa=True, no_lerp_va=True, same=True, front=True, grip="none")),
        (0.86, dict(ap="fin_12", aa=0, ax=-32, az=4, vp="vic_mat_bounce", va=0, vx=46, vz=20, ease="out", same=True, front=True, grip="none")),
        (1.00, dict(ap="fin_12", aa=0, ax=-32, az=0, vp="down", va=0, vx=46, vz=0, ease="in", same=True, front=True, grip="none")),
    ],

    # ISABEL ROMAN — ISABEL'S EDGE (Peek-a-boo Guard -> Body Blow -> Jab/Cross -> Sky-High Knockout Uppercut!)
    "ISABEL'S EDGE": [
        (0.00, dict(ap="fin_00", aa=0, ax=-46, az=0, vp="hit", va=0, vx=32, vz=0, front=True, grip="none")),
        (0.14, dict(ap="fin_02", aa=0, ax=-24, az=0, vp="gut_hit", va=0, vx=28, vz=0, ease="out", front=True, grip="none")),
        (0.28, dict(ap="fin_04", aa=0, ax=-20, az=0, vp="hit", va=0, vx=30, vz=0, ease="linear", front=True, grip="none")),
        (0.44, dict(ap="fin_06", aa=0, ax=-26, az=0, vp="gut_hit", va=0, vx=28, vz=0, ease="out", front=True, grip="none")),
        (0.62, dict(ap="fin_09", aa=0, ax=-6, az=18, vp="hit", va=30, vx=42, vz=28, ease="out", front=True, trail=True, grip="none")),
        (0.76, dict(ap="fin_10", aa=0, ax=-10, az=0, vp="vic_cradled", va=75, vx=76, vz=52, ease="out", front=True, trail=True, grip="none")),
        (0.86, dict(ap="fin_12", aa=0, ax=-12, az=0, vp="vic_mat_bounce", va=0, vx=92, vz=18, no_lerp_va=True, front=True, grip="none")),
        (1.00, dict(ap="fin_13", aa=0, ax=-14, az=0, vp="down", va=0, vx=94, vz=0, ease="in", front=True, grip="none")),
    ],
}

# Alias expanded-roster signature impact finishers onto their exact matching choreography family
_FINISHER_TIMELINE_ALIASES: dict[str, str] = {
    "SHAKE RATTLE & ROLL": "RUDE AWAKENING",
    "THE STROKE": "SCORPION DEATH DROP",
    "THE WRITE-OFF": "DIAMOND CUTTER",
    "X-FACTOR": "STONE COLD STUNNER",
    "ANVIL FLATTENER": "ROCK BOTTOM",
    "SHATTERED DREAMS": "RUDE AWAKENING",
    "BOSS MAN SLAM": "ROCK BOTTOM",
    "VOODOO SHOULDERBREAKER": "GORILLA PRESS",
    "HOLLYWOOD LEG DROP": "ATOMIC LEG DROP",
    "GO TO SLEEP": "ATTITUDE ADJUSTMENT",
    "WHOOPIE CUSHION": "EARTHQUAKE SPLASH",
    "RUNNING POWERSLAM": "GORILLA PRESS",
    "JACKHAMMER": "PERFECT-PLEX",
    "PEDIGREE": "SNAKE DDT",
    "GIANT ELBOW DROP": "EARTHQUAKE SPLASH",
}
for _alias_fin, _base_fin in _FINISHER_TIMELINE_ALIASES.items():
    if _base_fin in MOVE_TIMELINES and _alias_fin not in MOVE_TIMELINES:
        MOVE_TIMELINES[_alias_fin] = MOVE_TIMELINES[_base_fin]
    if _base_fin in MOVE_RR_CADENCE and _alias_fin not in MOVE_RR_CADENCE:
        MOVE_RR_CADENCE[_alias_fin] = MOVE_RR_CADENCE[_base_fin]
    if _base_fin in MOVE_SFX_CUES and _alias_fin not in MOVE_SFX_CUES:
        MOVE_SFX_CUES[_alias_fin] = MOVE_SFX_CUES[_base_fin]


def evaluate_move_frame(
    move_name: str,
    progress: float,
    atk_h_scale: float = 1.0,
    vic_h_scale: float = 1.0,
    atk_anims: dict | None = None,
    vic_anims: dict | None = None,
    atk_facing: str = "R",
) -> MoveFrameState:
    """Evaluate exact height-scaled frame state (uses tick-authored v2 spec for core front-grapple moves!)."""
    from grapple_moves_v2 import PAIRED_MOVE_SPECS, evaluate_tick_move_frame
    if move_name in PAIRED_MOVE_SPECS:
        spec = PAIRED_MOVE_SPECS[move_name]
        p = max(0.0, min(1.0, float(progress)))
        tick = min(spec.end_tick - 1, int(round(p * (spec.end_tick - 1))))
        mf, _, _ = evaluate_tick_move_frame(
            move_name,
            tick,
            atk_h_scale=atk_h_scale,
            vic_h_scale=vic_h_scale,
            atk_anims=atk_anims,
            vic_anims=vic_anims,
            atk_facing=atk_facing,
        )
        return mf
    stages = MOVE_TIMELINES.get(move_name, MOVE_TIMELINES["BODY SLAM"])
    _, rr_cels = MOVE_RR_CADENCE.get(move_name, (7, 10))
    return _eval_keyframes(
        stages,
        progress,
        atk_h_scale=atk_h_scale,
        vic_h_scale=vic_h_scale,
        rr_cels=rr_cels,
        smooth_run=(move_name == "IRISH WHIP"),
    )


def evaluate_submission_frame(
    move_name: str,
    timer: float,
    atk_h_scale: float = 1.0,
    vic_h_scale: float = 1.0,
    *,
    rope_cheat: bool = False,
    near_rope: bool = False,
    single_leg: bool = False,
) -> MoveFrameState:
    """Genesis *WWF Royal Rumble* stepped-cel submission lock-in & wrench loop + Pack 05 Mid-Match Submissions!

    - SHARPSHOOTER (Bret/Owen): Direct RR 0x16C/0x158 (7f/cel flip-over + sit-back torque!)
    - FIGURE-FOUR (Flair): RR 0x17C/0x162 Boston Crab seated leglock 7f/cel torque rhythm!
    - SLEEPER HOLD / MILLION DOLLAR DREAM (Piper/DiBiase): RR 0x16A/0x156 Cranium Crunch 9f/cel wrench!
    - TORTURE RACK (Luger): RR 0x17A shoulder hoist + 7f/cel rhythmic overhead bounce!
    - Pack 05 Mid-Match Holds (`angle == 0`): BOSTON CRAB (28t lock + 7f/cel), CAMEL CLUTCH (30t lock + 8f/cel),
      ABDOMINAL STRETCH (26t lock + 9f/cel with Dirty Heel Rope-Cheat variant!).
    """
    ahs = max(0.88, min(1.16, atk_h_scale))
    vhs = max(0.88, min(1.16, vic_h_scale))
    pair_hs = 0.55 * ahs + 0.45 * vhs

    # Pack 05 Move 23: Boston Crab / Single-Leg Crab (28t lock-in -> 4-cel 7t/cel wrench loop, angle == 0!)
    if move_name == "BOSTON CRAB":
        tk = int(max(0.0, timer) * 60.0)
        if tk < 28:
            if tk < 8:
                ap, vp, ax, vx, vz, same = "crab_grab", "down", 0.0, 24.0, 0.0, False
            elif tk < 15:
                ap, vp, ax, vx, vz, same = "crab_ankle_cinch", "vic_crab_turn", 6.0, 24.0, 6.0, False
            else:
                ap, vp, ax, vx, vz, same = "crab_stepover", "vic_crab_prone", 14.0, 26.0, 0.0, True
            return MoveFrameState(
                atk_pose=ap, atk_angle=0, atk_dx=ax * ahs, atk_dy=0.0, atk_z=0.0,
                vic_pose=vp, vic_angle=0, vic_dx=vx * pair_hs, vic_dy=2.0, vic_z=vz,
                vic_same_facing=same, atk_in_front=True,
                grip="waist", grip_dx=(ax + vx) * 0.5 * ahs, grip_z=38.0 * ahs,
            )
        cel = ((tk - 28) // 7) % 4
        atk_poses = ("crab_single_leg_var" if single_leg else "crab_sit_1", "crab_sit_2", "crab_sit_1", "crab_sit_2")
        vic_poses = ("vic_crab_arch_1", "vic_crab_arch_2", "vic_crab_crawl", "vic_crab_rope_reach" if near_rope else "vic_crab_arch_2")
        ax_l = (16.0, 18.0, 20.0, 22.0)[cel]
        vx_l = (32.0, 34.0, 38.0, 40.0)[cel]
        return MoveFrameState(
            atk_pose=atk_poses[cel], atk_angle=0, atk_dx=ax_l * ahs, atk_dy=0.0, atk_z=0.0,
            vic_pose=vic_poses[cel], vic_angle=0, vic_dx=vx_l * pair_hs, vic_dy=2.0, vic_z=0.0,
            vic_same_facing=True, atk_in_front=True,
            grip="waist", grip_dx=(ax_l + vx_l) * 0.5 * ahs, grip_z=36.0 * ahs,
        )

    # Pack 05 Move 24: Camel Clutch (30t lock-in -> 4-cel 8t/cel chin-pull wrench loop, angle == 0!)
    if move_name == "CAMEL CLUTCH":
        tk = int(max(0.0, timer) * 60.0)
        if tk < 30:
            if tk < 9:
                ap, vp, ax, vx = "clutch_mount", "cg_vic_f5_prone", 8.0, 12.0
            elif tk < 15:
                ap, vp, ax, vx = "clutch_thigh_hook", "cg_vic_f5_prone", 10.0, 12.0
            else:
                ap, vp, ax, vx = "clutch_lock", "vic_clutch_lift", 10.0, 14.0
            return MoveFrameState(
                atk_pose=ap, atk_angle=0, atk_dx=ax * ahs, atk_dy=2.0, atk_z=0.0,
                vic_pose=vp, vic_angle=0, vic_dx=vx * pair_hs, vic_dy=-2.0, vic_z=0.0,
                vic_same_facing=True, atk_in_front=True,
                grip="collar", grip_dx=(ax + vx) * 0.5 * ahs, grip_z=44.0 * ahs,
            )
        cel = ((tk - 30) // 8) % 4
        atk_poses = ("clutch_pull_1", "clutch_pull_2", "clutch_knee_brace", "clutch_pull_2")
        vic_poses = ("vic_clutch_strain_1", "vic_clutch_strain_2", "vic_clutch_strain_1", "vic_clutch_strain_2")
        return MoveFrameState(
            atk_pose=atk_poses[cel], atk_angle=0, atk_dx=10.0 * ahs, atk_dy=2.0, atk_z=0.0,
            vic_pose=vic_poses[cel], vic_angle=0, vic_dx=14.0 * pair_hs, vic_dy=-2.0, vic_z=0.0,
            vic_same_facing=True, atk_in_front=True,
            grip="collar", grip_dx=12.0 * ahs, grip_z=48.0 * ahs,
        )

    # Pack 05 Move 25: Abdominal Stretch (26t lock-in -> 4-cel 9t/cel standing wrench + Dirty Heel Rope-Cheat!)
    if move_name == "ABDOMINAL STRETCH":
        tk = int(max(0.0, timer) * 60.0)
        if tk < 26:
            if tk < 7:
                ap, vp, ax, vx = "ab_enter", "vic_ab_caught", 0.0, 12.0
            elif tk < 14:
                ap, vp, ax, vx = "ab_grapevine_set", "vic_ab_caught", 2.0, 12.0
            else:
                ap, vp, ax, vx = "ab_lock", "vic_ab_stretch", 4.0, 14.0
            return MoveFrameState(
                atk_pose=ap, atk_angle=0, atk_dx=ax * ahs, atk_dy=2.0, atk_z=0.0,
                vic_pose=vp, vic_angle=0, vic_dx=vx * pair_hs, vic_dy=-2.0, vic_z=0.0,
                vic_same_facing=True, atk_in_front=True,
                grip="waist", grip_dx=(ax + vx) * 0.5 * ahs, grip_z=76.0 * ahs,
            )
        cel = ((tk - 26) // 9) % 4
        atk_poses = (
            "ab_wrench",
            "ab_rope_cheat" if rope_cheat else "ab_wrench",
            "ab_ref_glance" if rope_cheat else "ab_wrench",
            "ab_rope_cheat" if rope_cheat else "ab_wrench",
        )
        vic_poses = (
            "vic_ab_strain_1",
            "vic_ab_rope_pull" if rope_cheat else "vic_ab_strain_2",
            "vic_ab_strain_1",
            "vic_ab_strain_2",
        )
        return MoveFrameState(
            atk_pose=atk_poses[cel], atk_angle=0, atk_dx=4.0 * ahs, atk_dy=2.0, atk_z=0.0,
            vic_pose=vic_poses[cel], vic_angle=0, vic_dx=14.0 * pair_hs, vic_dy=-2.0, vic_z=0.0,
            vic_same_facing=True, atk_in_front=True,
            grip="waist", grip_dx=9.0 * ahs, grip_z=78.0 * ahs,
        )

    if timer < 0.45:
        p = timer / 0.45
        if move_name == "TORTURE RACK":
            return _eval_keyframes([
                (0.00, dict(ap="fin_00", aa=0, ax=-18, az=0, vp="hit", va=0, vx=18, vz=0, front=True, grip="waist")),
                (0.45, dict(ap="fin_04", aa=0, ax=-8, az=0, vp="vic_cradled", va=60, vx=4, vz=66, ease="out", front=False, grip="cradle")),
                (0.80, dict(ap="fin_07", aa=0, ax=-4, az=0, vp="vic_cradled", va=90, vx=0, vz=96, ease="out", front=False, grip="overhead")),
                (1.00, dict(ap="fin_08", aa=0, ax=-4, az=0, vp="vic_overhead_flat", va=0, vx=0, vz=106, no_lerp_va=True, front=False, grip="overhead")),
            ], p, atk_h_scale=atk_h_scale, vic_h_scale=vic_h_scale, rr_cels=5)
        if move_name in ("SLEEPER HOLD", "MILLION DOLLAR DREAM", "COBRA CLUTCH", "MANDIBLE CLAW", "CONVICT CHOKEHOLD"):
            return _eval_keyframes([
                (0.00, dict(ap="fin_01", aa=0, ax=-34, az=0, vp="hit", va=0, vx=16, vz=0, same=True, front=False, grip="collar")),
                (1.00, dict(ap="fin_06", aa=0, ax=-14, az=0, vp="gut_hit", va=0, vx=10, vz=0, same=True, front=False, grip="collar")),
            ], p, atk_h_scale=atk_h_scale, vic_h_scale=vic_h_scale, rr_cels=4)
        if move_name in ("FIGURE-FOUR", "ANKLE LOCK"):
            return _eval_keyframes([
                (0.00, dict(ap="fin_01", aa=0, ax=-42, az=0, vp="down", va=0, vx=14, vz=0, front=True, grip="waist")),
                (0.55, dict(ap="fin_05", aa=0, ax=-34, az=0, vp="vic_mat_bounce", va=0, vx=14, vz=10, front=True, grip="waist")),
                (1.00, dict(ap="fin_08", aa=0, ax=-30, az=0, vp="down", va=0, vx=16, vz=0, front=True, grip="waist")),
            ], p, atk_h_scale=atk_h_scale, vic_h_scale=vic_h_scale, rr_cels=5)
        # SHARPSHOOTER (RR 0x16C/0x158): step between legs -> dramatic flip-over -> deep sit-back arch!
        return _eval_keyframes([
            (0.00, dict(ap="fin_01", aa=0, ax=-42, az=0, vp="down", va=0, vx=16, vz=0, front=True, grip="waist")),
            (0.45, dict(ap="fin_05", aa=0, ax=-32, az=0, vp="vic_mat_bounce", va=0, vx=14, vz=12, same=True, front=True, grip="waist")),
            (1.00, dict(ap="fin_08", aa=0, ax=-28, az=0, vp="down", va=0, vx=18, vz=0, same=True, front=True, grip="waist")),
        ], p, atk_h_scale=atk_h_scale, vic_h_scale=vic_h_scale, rr_cels=5)

    ahs = max(0.88, min(1.16, atk_h_scale))
    vhs = max(0.88, min(1.16, vic_h_scale))
    pair_hs = 0.55 * ahs + 0.45 * vhs

    # Discrete RR cel-stepped wrench beat + subtle rope-crawl struggle tension!
    cel_s = 0.150 if move_name in ("SLEEPER HOLD", "MILLION DOLLAR DREAM", "COBRA CLUTCH", "MANDIBLE CLAW", "CONVICT CHOKEHOLD") else (7.0 / 60.0)
    beat_idx = int((timer - 0.45) / cel_s) % 4
    wrench = (0.0, 0.85, 1.0, -0.35)[beat_idx]
    crawl_osc = math.sin((timer - 0.45) * 3.8) * 3.5
    fin_loop = ("fin_08", "fin_09", "fin_10", "fin_11")[beat_idx]

    if move_name == "TORTURE RACK":
        atk_dx = (-4.0 + wrench * 4.0) * ahs
        vic_dx = atk_dx + 2.0 * pair_hs
        vic_z = max(0.0, (104.0 + wrench * 9.0) * ahs + (ahs - vhs) * 32.0)
        return MoveFrameState(
            atk_pose=fin_loop,
            atk_angle=0,
            atk_dx=atk_dx, atk_dy=-2.0, atk_z=0.0,
            vic_pose="vic_mat_bounce" if wrench >= 0.8 else "vic_overhead_flat",
            vic_angle=0,
            vic_dx=vic_dx, vic_dy=2.0, vic_z=vic_z,
            vic_same_facing=False, atk_in_front=False,
            grip="overhead", grip_dx=(atk_dx + vic_dx) * 0.5, grip_z=vic_z + 18.0,
        )

    if move_name in ("SLEEPER HOLD", "MILLION DOLLAR DREAM", "COBRA CLUTCH", "MANDIBLE CLAW", "CONVICT CHOKEHOLD"):
        atk_ang = 0
        vic_ang = _snap_angle_360(-15.0 + wrench * 15.0, step=15)
        atk_dx = (-12.0 - wrench * 4.5 + crawl_osc * 0.5) * ahs
        vic_dx = atk_dx + (19.0 + wrench * 2.0) * pair_hs
        return MoveFrameState(
            atk_pose=fin_loop,
            atk_angle=atk_ang,
            atk_dx=atk_dx, atk_dy=-2.0, atk_z=0.0,
            vic_pose="vic_choked" if wrench > 0.2 else "hit",
            vic_angle=vic_ang,
            vic_dx=vic_dx, vic_dy=2.0, vic_z=0.0,
            vic_same_facing=True, atk_in_front=False,
            grip="collar", grip_dx=(atk_dx + vic_dx) * 0.5, grip_z=102.0 * ahs,
        )

    if move_name in ("FIGURE-FOUR", "ANKLE LOCK"):
        atk_dx = (-25.0 - wrench * 4.5 + crawl_osc * 0.6) * ahs
        vic_dx = atk_dx + (38.0 + wrench * 5.0) * pair_hs
        return MoveFrameState(
            atk_pose=fin_loop,
            atk_angle=0,
            atk_dx=atk_dx, atk_dy=0.0, atk_z=0.0,
            vic_pose="vic_mat_bounce" if wrench >= 0.8 else "down",
            vic_angle=0,
            vic_dx=vic_dx, vic_dy=2.0, vic_z=max(0.0, wrench * 6.0),
            vic_same_facing=False, atk_in_front=True,
            grip="waist", grip_dx=(atk_dx + vic_dx) * 0.5, grip_z=42.0 * ahs,
        )

    # SHARPSHOOTER (RR 0x16C/0x158 tightened interlocking legs + rope-crawl tension!)
    atk_dx = (-24.0 - wrench * 4.5 + crawl_osc * 0.7) * ahs
    vic_dx = atk_dx + (38.0 + wrench * 6.0) * pair_hs
    return MoveFrameState(
        atk_pose=fin_loop,
        atk_angle=0,
        atk_dx=atk_dx, atk_dy=0.0, atk_z=0.0,
        vic_pose="vic_mat_bounce" if wrench >= 0.8 else "down",
        vic_angle=0,
        vic_dx=vic_dx, vic_dy=2.0, vic_z=max(0.0, wrench * 8.0),
        vic_same_facing=True, atk_in_front=True,
        grip="waist", grip_dx=(atk_dx + vic_dx) * 0.5, grip_z=48.0 * ahs,
    )
