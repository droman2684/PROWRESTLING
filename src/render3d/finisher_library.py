"""Bespoke 3D Signature Finisher Library (Batches 3–12 — completing all 36 Live 3D Legends!).

Provides authored biomechanical base poses, custom surface-socket hand IK grips, and
multi-beat `GrappleDef` choreographies registered cleanly into `render3d.grapple_library`.

Batches 1–2 (Hogan, Undertaker, Bret, Macho, Warrior, HBK) live directly in `grapple_library.py`.
This module supplies Batches 3–12 so EVERY SINGLE ONE of the 36 live 3D legends has a
distinct, iconic, zero-fallback signature finisher:
  Batch 3:  Flair (3-beat Figure-Four in grapple_library), Sting (Scorpion Death Drop), Vader (Vader Bomb)
  Batch 4:  Razor (Razor's Edge), Diesel (Jackknife Powerbomb), Mr. Perfect (Perfect-Plex)
  Batch 5:  Jake (Snake DDT), DiBiase (3-beat Million Dollar Dream in grapple_library), Rude (Rude Awakening)
  Batch 6:  Bulldog (Running Powerslam), Owen (3-beat Sharpshooter), Bam Bam (Greetings From Asbury Park)
  Batch 7:  Bundy (Avalanche Splash), Earthquake (Earthquake Splash), Sid (Sycho Powerbomb)
  Batch 8:  Boss Man (Boss Man Slam), Hawk (Doomsday Device), Animal (LOD Powerslam)
  Batch 9:  Ax (Demolition Decapitation), Smash (Smash Powerslam), Anvil (Anvil Flattener)
  Batch 10: I.R.S. (The Write-Off), Jannetty (Rocker Dropper), Brutus (3-beat Sleeper Hold)
  Batch 11: Duggan (Three-Point Stance), Tito (3-beat Figure-Four Leglock), Honky (Shake Rattle & Roll)
  Batch 12: Mountie (Shock Stick Slam), Tatanka (Samoan Drop), Dan Roman (Roman Powerbomb)
"""
from __future__ import annotations

from typing import Callable, Dict, Optional, Tuple
import numpy as np


def _make_finisher_poses(_mk_pose: Callable) -> Dict[str, Callable[[], dict]]:
    return {
        # Batch 3 (Sting, Vader)
        "atk_stinger_howl":   lambda: _mk_pose(lean=-14, legs=((16, 24), (4, 18)), arms=((132, 62, 42), (132, 62, 42)), stance_w=11, head_pitch=-30),
        "atk_inv_ddt_hold":   lambda: _mk_pose(lean=-8, legs=((22, 34), (8, 24)), arms=((76, 32, 64), (154, 24, 18)), stance_w=10, twist=18),
        "atk_vader_salute":   lambda: _mk_pose(lean=-6, legs=((18, 28), (6, 20)), arms=((138, 46, 36), (138, 46, 36)), stance_w=12, head_pitch=-14),
        "atk_rope_bounce":    lambda: _mk_pose(lean=14, legs=((44, 68), (44, 68)), arms=((92, 58, 34), (92, 58, 34)), stance_w=11, ground=False),
        "vic_inverted_arch":  lambda: _mk_pose(lean=-46, legs=((18, 28), (10, 22)), arms=((98, 56, 32), (96, 54, 30)), stance_w=8, head_pitch=-38),

        # Batch 4 (Razor, Diesel, Mr. Perfect)
        "atk_razor_machismo": lambda: _mk_pose(lean=-8, legs=((12, 18), (0, 14)), arms=((86, 86, 10), (86, 86, 10)), stance_w=11, head_pitch=-10),
        "atk_diesel_smirk":   lambda: _mk_pose(lean=-6, legs=((10, 14), (-2, 10)), arms=((48, 26, 78), (66, 36, 92)), stance_w=10, head_pitch=-8),
        "atk_diesel_drop":    lambda: _mk_pose(lean=-4, legs=((12, 18), (0, 12)), arms=((104, 36, 22), (104, 36, 22)), stance_w=11, head_pitch=14),
        "atk_perfect_bridge": lambda: _mk_pose(lean=-28, legs=((38, 92), (38, 92)), arms=((148, 18, 26), (148, 18, 26)), stance_w=9, ground=False),
        "vic_crucifix":       lambda: _mk_pose(lean=-4, legs=((14, 22), (14, 22)), arms=((90, 90, 6), (90, 90, 6)), stance_w=5, ground=False),

        # Batch 5 (Jake, Rude)
        "atk_jake_taunt":     lambda: _mk_pose(lean=-4, legs=((16, 24), (2, 18)), arms=((84, 78, 14), (84, 78, 14)), stance_w=10, twist=-14),
        "atk_rude_swivel":    lambda: _mk_pose(lean=-10, legs=((20, 32), (6, 24)), arms=((142, 48, 108), (142, 48, 108)), stance_w=10, twist=28),
        "atk_neck_lock":      lambda: _mk_pose(lean=-8, legs=((24, 38), (10, 28)), arms=((82, 34, 72), (68, 38, 64)), stance_w=11, twist=22),

        # Batch 6 (Bulldog, Bam Bam)
        "atk_shoulder_carry": lambda: _mk_pose(lean=8, legs=((22, 34), (4, 22)), arms=((92, 32, 74), (112, 30, 76)), stance_w=11),

        # Batch 7 (Bundy, Earthquake, Sid)
        "atk_five_count":     lambda: _mk_pose(lean=-6, legs=((14, 22), (0, 16)), arms=((42, 26, 42), (166, 22, 12)), stance_w=11, head_pitch=-12),
        "atk_quake_stomp_l":  lambda: _mk_pose(lean=14, legs=((66, 94), (18, 28)), arms=((74, 58, 42), (74, 58, 42)), stance_w=12),
        "atk_quake_stomp_r":  lambda: _mk_pose(lean=14, legs=((18, 28), (66, 94)), arms=((74, 58, 42), (74, 58, 42)), stance_w=12),
        "atk_sid_glare":      lambda: _mk_pose(lean=-10, legs=((14, 20), (2, 16)), arms=((104, 28, 18), (54, 28, 72)), stance_w=12, head_pitch=-10),

        # Batch 8–12 (Hawk, I.R.S., Duggan, Tatanka, Mountie, Dan Roman)
        "atk_flying_lariat":  lambda: _mk_pose(lean=14, legs=((28, 52), (-22, 38)), arms=((48, 58, 34), (96, 84, 8)), stance_w=9, twist=-32, ground=False),
        "atk_three_point":    lambda: _mk_pose(lean=64, legs=((68, 92), (34, 72)), arms=((72, 24, 20), (88, 16, 12)), stance_w=11, head_pitch=-28),
        "atk_war_dance":      lambda: _mk_pose(lean=12, legs=((58, 86), (14, 24)), arms=((132, 42, 34), (96, 48, 58)), stance_w=10, twist=18),
        "atk_salute":         lambda: _mk_pose(lean=-6, legs=((10, 16), (0, 12)), arms=((26, 16, 28), (138, 28, 108)), stance_w=8, head_pitch=-8),
        "atk_bearhug_lift":   lambda: _mk_pose(lean=-16, legs=((22, 34), (6, 24)), arms=((78, 34, 78), (78, 34, 78)), stance_w=12),
    }


NON_GROUNDED_FINISHER_POSES = frozenset({
    "atk_rope_bounce",
    "atk_perfect_bridge",
    "atk_flying_lariat",
    "atk_quake_stomp_l",
    "atk_quake_stomp_r",
    "atk_three_point",
    "atk_war_dance",
})


def compute_finisher_socket(
    grip: str,
    vb,
    sc: float,
    hips: np.ndarray,
    sp1: np.ndarray,
    sp2: np.ndarray,
    neck: np.ndarray,
    head: np.ndarray,
    right: np.ndarray,
    fwd: np.ndarray,
    up: np.ndarray,
    near_sign,
) -> Optional[Tuple[np.ndarray, np.ndarray]]:
    """Custom dual-character surface-socket hand IK targets for Batches 3–12 finishers."""
    if grip == "inverted_facelock":
        # Sting Scorpion Death Drop: right arm wraps under victim's chin from behind, left braces shoulder
        lh = neck - right * (3.2 * sc) + fwd * (3.2 * sc)
        rh = head + right * (2.2 * sc) + fwd * (3.5 * sc) - up * (1.2 * sc)
        return lh, rh

    if grip == "neckbreaker_lock":
        # Rude Awakening / Shake Rattle & Roll: arms lock around victim's head/neck across attacker's shoulder
        lh = neck - right * (3.0 * sc) + fwd * (3.2 * sc)
        rh = neck + right * (3.0 * sc) + fwd * (3.2 * sc)
        return lh, rh

    if grip == "fisherman_hook":
        # Mr. Perfect Perfect-Plex: left arm traps head/neck in front facelock, right hooks near thigh/knee!
        ns = near_sign(head)
        lh = neck + right * (2.2 * sc) - fwd * (ns * 3.6 * sc) + up * (1.0 * sc)
        kn = 0.5 * (vb("LeftUpLeg") + vb("LeftLeg"))
        rh = kn + fwd * (ns * 4.2 * sc)
        return lh, rh

    if grip == "crucifix_lift":
        # Razor's Edge: attacker's hands grip victim's upper arms / shoulders splayed high overhead!
        lh = vb("LeftArm") + np.array((0.0, 0.0, -2.5 * sc))
        rh = vb("RightArm") + np.array((0.0, 0.0, -2.5 * sc))
        return lh, rh

    if grip == "shoulder_carry":
        # Bulldog Running Powerslam / LOD Powerslam / Tatanka Samoan Drop
        ns = near_sign(sp2)
        thigh = 0.5 * (vb("RightUpLeg") + vb("RightLeg"))
        lh = sp2 + fwd * (ns * 5.2 * sc)
        rh = thigh + fwd * (ns * 4.4 * sc)
        return lh, rh

    return None


def build_batch3_to_12_finishers(GrappleDef, GrappleKeyframe) -> Dict[str, object]:
    """Return all 26 bespoke live 3D `GrappleDef` finishers covering Batches 3–12."""
    KF = GrappleKeyframe
    GD = GrappleDef

    return {
        # ===================================================================
        # BATCH 3: STING (Scorpion Death Drop), VADER (Vader Bomb)
        # (Ric Flair Figure-Four upgraded directly in evaluate_submission_pair!)
        # ===================================================================
        "scorpion_death_drop": GD(
            move_id="scorpion_death_drop",
            display_name="Scorpion Death Drop",
            category="finisher",
            tier="finisher",
            patterns=(r"SCORPION DEATH DROP",),
            duration_s=1.80,
            damage=10.2,
            stamina_cost=8.8,
            sfx_impact="slam_finisher",
            camera_shake_in=2.70,
            hit_stop_frames=6,
            heavy=True,
            phases=(
                # Beat 1 — Stinger Howl & spin behind into Inverted Facelock (both facing same way, yaw=0!)
                KF(0.00, "atk_stinger_howl", "vic_stand", (0, -8, None), (0, 0), (0, 22, None), (0, 0, 180),
                   grip=None, grip_w=0.0, aground=True, vic_standing=True),
                KF(0.26, "atk_inv_ddt_hold", "vic_stand", (0, 0, None), (0, 0), (0, 16, None), (-10, 0, 0),
                   grip="inverted_facelock", grip_w=1.0, ease="out", aground=True, vic_standing=True),
                # Beat 2 — Dramatic Inverted Arch Hang (victim staring straight at the rafters!)
                KF(0.56, "atk_inv_ddt_hold", "vic_inverted_arch", (0, -2, None), (-6, 0), (0, 18, None), (-22, 0, 0),
                   grip="inverted_facelock", grip_w=1.0, aground=True, vic_standing=True),
                # Beat 3 — Explosive Backward Inverted DDT Drop!
                KF(0.80, "atk_sit", "vic_tuck", (0, -10, 16), (-56, 0), (0, 22, 22), (-68, 0, 0),
                   grip="inverted_facelock", grip_w=0.95, ease="in", aground=False),
                KF(1.00, "atk_lying", "vic_flat", (-10, -16, 6), (-90, 0), (10, 24, 8), (-90, 0, 0),
                   grip="inverted_facelock", grip_w=0.25, ease="snap", aground=True, vground=True),
                KF(1.16, "atk_lying", "vic_flat", (-10, -16, 6), (-90, 0), (12, 26, 8), (-90, 0, 0),
                   grip=None, grip_w=0.0, aground=True, vground=True, bounce=1.20),
                KF(1.34, "atk_crouch_ready", "vic_flat", (-14, 12, None), (0, 0), (12, 26, 8), (-90, 0, 0),
                   grip=None, grip_w=0.0, ease="inout", aground=True, vground=True),
            ),
        ),

        "vader_bomb": GD(
            move_id="vader_bomb",
            display_name="Vader Bomb",
            category="finisher",
            tier="finisher",
            patterns=(r"VADER BOMB",),
            duration_s=2.10,
            damage=11.0,
            stamina_cost=9.5,
            sfx_impact="slam_finisher",
            camera_shake_in=3.10,
            hit_stop_frames=7,
            heavy=True,
            phases=(
                # Beat 1 — Powerhouse knockdown near corner (skipped when already downed!)
                KF(0.00, "atk_stance", "vic_stand", (0, 0, None), (0, 0), (0, 24, None), (0, 0, 180),
                   grip="collar", grip_w=1.0, aground=True, vic_standing=True),
                KF(0.14, "atk_carry", "vic_tuck", (0, 2, None), (0, 0), (0, 16, 52), (-86, 0, 90),
                   grip="cradle", grip_w=1.0, ease="out", aground=True),
                KF(0.28, "atk_slam", "vic_flat", (0, 0, None), (0, 0), (0, 34, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="in", aground=True, vground=True),
                # Beat 2 — "IT'S VADER TIME!" Salute & Middle-Rope Slingshot Bounce!
                KF(0.44, "atk_vader_salute", "vic_flat", (0, -28, None), (0, 0), (0, 34, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="out", aground=True, vground=True),
                KF(0.58, "atk_rope_bounce", "vic_flat", (0, -32, 56), (0, 0), (0, 34, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="out", aground=False, vground=True),
                KF(0.70, "atk_rope_bounce", "vic_flat", (0, -30, 48), (6, 0), (0, 34, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="inout", aground=False, vground=True),
                # Beat 3 — 450-lb Slingshot Vader Bomb Splash!
                KF(0.84, "atk_splash_air", "vic_flat", (0, 8, 66), (76, 0), (0, 34, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="out", aground=False, vground=True),
                KF(1.00, "atk_splash_land", "vic_flat", (0, 26, 18), (86, 0), (0, 34, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="in", aground=True, vground=True),
                KF(1.16, "atk_splash_land", "vic_flat", (-6, 26, 16), (78, 0), (0, 34, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="out", aground=True, vground=True, bounce=1.55),
                KF(1.34, "atk_crouch_ready", "vic_flat", (-16, 24, None), (0, 0), (0, 34, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="inout", aground=True, vground=True),
            ),
        ),

        # ===================================================================
        # BATCH 4: RAZOR RAMON (Razor's Edge), DIESEL (Jackknife), MR. PERFECT (Perfect-Plex)
        # ===================================================================
        "razors_edge": GD(
            move_id="razors_edge",
            display_name="Razor's Edge",
            category="finisher",
            tier="finisher",
            patterns=(r"RAZOR'S EDGE|OUTSIDER'S EDGE",),
            duration_s=1.95,
            damage=10.8,
            stamina_cost=9.5,
            sfx_impact="slam_finisher",
            camera_shake_in=2.85,
            hit_stop_frames=7,
            heavy=True,
            phases=(
                # Beat 1 — Machismo double-arm spread taunt -> head-between-legs tuck
                KF(0.00, "atk_razor_machismo", "vic_bent_deep", (0, 0, None), (0, 0), (0, 24, None), (0, 0, 180),
                   grip=None, grip_w=0.0, aground=True, vic_standing=True),
                KF(0.22, "atk_squat", "vic_bent_deep", (0, 2, None), (0, 0), (0, 20, None), (0, 0, 180),
                   grip="powerbomb_lift", grip_w=1.0, ease="out", aground=True, vic_standing=True),
                # Beat 2 — Towering High Crucifix Hoist (arms spread wide in T-pose at z=76"!)
                KF(0.52, "atk_press_overhead", "vic_crucifix", (0, 0, None), (-6, 0), (0, 8, 76), (-18, 0, 180),
                   grip="crucifix_lift", grip_w=1.0, ease="out", aground=True),
                # Dramatic 2-step Bad Guy stalk forward carrying them high in crucifix!
                KF(0.78, "atk_press_overhead", "vic_crucifix", (0, 10, None), (-8, 0), (0, 18, 78), (-24, 0, 180),
                   grip="crucifix_lift", grip_w=1.0, aground=True),
                # Beat 3 — Explosive Forward Crucifix Powerbomb Launch!
                KF(1.00, "atk_slam", "vic_flat", (0, 10, None), (0, 0), (0, 46, 8), (-90, 0, 180),
                   grip=None, grip_w=0.0, ease="in", aground=True, vground=True),
                KF(1.18, "atk_razor_machismo", "vic_flat", (0, 6, None), (0, 0), (0, 48, 8), (-90, 0, 180),
                   grip=None, grip_w=0.0, ease="out", aground=True, vground=True, bounce=1.40),
                KF(1.34, "atk_stance", "vic_flat", (0, 4, None), (0, 0), (0, 48, 8), (-90, 0, 180),
                   grip=None, grip_w=0.0, aground=True, vground=True),
            ),
        ),

        "jackknife_powerbomb": GD(
            move_id="jackknife_powerbomb",
            display_name="Jackknife Powerbomb",
            category="finisher",
            tier="finisher",
            patterns=(r"JACKKNIFE POWERBOMB",),
            duration_s=1.85,
            damage=11.0,
            stamina_cost=9.5,
            sfx_impact="slam_finisher",
            camera_shake_in=2.95,
            hit_stop_frames=7,
            heavy=True,
            phases=(
                # Beat 1 — Big Daddy Cool glove-pull smirk & effortless hoist
                KF(0.00, "atk_diesel_smirk", "vic_bent_deep", (0, 0, None), (0, 0), (0, 24, None), (0, 0, 180),
                   grip=None, grip_w=0.0, aground=True, vic_standing=True),
                KF(0.22, "atk_squat", "vic_bent_deep", (0, 2, None), (0, 0), (0, 20, None), (0, 0, 180),
                   grip="powerbomb_lift", grip_w=1.0, ease="out", aground=True, vic_standing=True),
                # Beat 2 — Sky-High 7-Foot Peak Stack!
                KF(0.56, "atk_overhead", "vic_seated", (0, 0, None), (-6, 0), (0, 11, 74), (-10, 0, 180),
                   grip="powerbomb_lift", grip_w=1.0, ease="out", aground=True),
                KF(0.76, "atk_overhead", "vic_seated", (0, 0, None), (-8, 0), (0, 12, 78), (-16, 0, 180),
                   grip="powerbomb_lift", grip_w=1.0, aground=True),
                # Beat 3 — Iconic Standing Release Jackknife Drop (Diesel stays tall & drops them straight down!)
                KF(1.00, "atk_diesel_drop", "vic_flat", (0, 0, None), (0, 0), (0, 38, 8), (-90, 0, 180),
                   grip=None, grip_w=0.0, ease="in", aground=True, vground=True),
                KF(1.18, "atk_diesel_smirk", "vic_flat", (0, -2, None), (0, 0), (0, 40, 8), (-90, 0, 180),
                   grip=None, grip_w=0.0, ease="out", aground=True, vground=True, bounce=1.45),
                KF(1.34, "atk_stance", "vic_flat", (0, -4, None), (0, 0), (0, 40, 8), (-90, 0, 180),
                   grip=None, grip_w=0.0, aground=True, vground=True),
            ),
        ),

        "perfect_plex": GD(
            move_id="perfect_plex",
            display_name="Perfect-Plex",
            category="finisher",
            tier="finisher",
            patterns=(r"PERFECT-PLEX|FISHERMAN",),
            duration_s=1.75,
            damage=10.4,
            stamina_cost=8.5,
            sfx_impact="slam_finisher",
            camera_shake_in=2.45,
            hit_stop_frames=6,
            heavy=True,
            phases=(
                # Beat 1 — Technical Front Facelock & Fisherman Leg-Hook!
                KF(0.00, "atk_stance", "vic_bent", (0, 0, None), (0, 0), (0, 25, None), (0, 0, 180),
                   grip="fisherman_hook", grip_w=1.0, aground=True, vic_standing=True),
                KF(0.22, "atk_squat", "vic_bent_deep", (0, 2, None), (0, 0), (0, 21, None), (0, 0, 180),
                   grip="fisherman_hook", grip_w=1.0, ease="out", aground=True, vic_standing=True),
                # Beat 2 — Fluid One-Motion Fisherman Overhead Arc!
                KF(0.56, "atk_overhead", "vic_tuck", (0, -2, None), (-12, 0), (0, 10, 68), (168, 0, 180),
                   grip="fisherman_hook", grip_w=1.0, ease="out", aground=True),
                KF(0.80, "atk_perfect_bridge", "vic_tuck", (0, -8, 18), (-56, 0), (0, -22, 42), (235, 0, 180),
                   grip="fisherman_hook", grip_w=0.95, ease="in", aground=False),
                # Beat 3 — Textbook High Arching Bridge Impact (rolls directly into BRIDGE_PIN_MOVES!)
                KF(1.00, "atk_perfect_bridge", "vic_flat", (-6, -12, 12), (-76, 0), (10, -40, 8), (270, 0, 180),
                   grip="fisherman_hook", grip_w=0.85, ease="in", aground=True, vground=True),
                KF(1.30, "atk_perfect_bridge", "vic_flat", (-6, -12, 12), (-76, 0), (10, -42, 8), (270, 0, 180),
                   grip="fisherman_hook", grip_w=0.85, aground=True, vground=True, bounce=0.95),
            ),
        ),

        # ===================================================================
        # BATCH 5: JAKE ROBERTS (Snake DDT), RICK RUDE (Rude Awakening)
        # (Ted DiBiase Million Dollar Dream upgraded in evaluate_submission_pair!)
        # ===================================================================
        "snake_ddt": GD(
            move_id="snake_ddt",
            display_name="Snake DDT",
            category="finisher",
            tier="finisher",
            patterns=(r"SNAKE DDT",),
            duration_s=1.65,
            damage=10.6,
            stamina_cost=8.5,
            sfx_impact="slam_finisher",
            camera_shake_in=2.75,
            hit_stop_frames=6,
            heavy=True,
            phases=(
                # Beat 1 — Eerie "It's Over" Arms-Out Snake Taunt -> Tight Cobra Front Facelock!
                KF(0.00, "atk_jake_taunt", "vic_dazed_turn", (0, 0, None), (0, 0), (0, 26, None), (0, 0, 180),
                   grip=None, grip_w=0.0, aground=True, vic_standing=True),
                KF(0.28, "atk_stance", "vic_bent", (0, 0, None), (0, 0), (0, 24, None), (0, 0, 180),
                   grip="ddt_lock", grip_w=1.0, ease="out", aground=True, vic_standing=True),
                # Beat 2 — Deliberate Hypnotic Clinch Pause
                KF(0.56, "atk_squat", "vic_bent_deep", (0, -2, None), (0, 0), (0, 22, None), (0, 0, 180),
                   grip="ddt_lock", grip_w=1.0, aground=True, vic_standing=True),
                # Beat 3 — Lightning Snap DDT Vertical Skull Spike!
                KF(0.80, "atk_sit", "vic_tuck", (0, -12, 16), (-54, 0), (0, 22, 24), (88, 0, 180),
                   grip="ddt_lock", grip_w=0.95, ease="in", aground=False),
                KF(1.00, "atk_lying", "vic_prone", (-11, -18, 6), (-90, 0), (12, 24, 6), (94, 0, 180),
                   grip="ddt_lock", grip_w=0.25, ease="snap", aground=True, vground=True),
                KF(1.18, "atk_lying", "vic_prone", (-12, -20, 6), (-90, 0), (14, 26, 6), (90, 0, 180),
                   grip=None, grip_w=0.0, aground=True, vground=True, bounce=1.10),
                KF(1.34, "atk_crouch_ready", "vic_prone", (-14, -4, None), (0, 0), (14, 26, 6), (90, 0, 180),
                   grip=None, grip_w=0.0, ease="inout", aground=True, vground=True),
            ),
        ),

        "rude_awakening": GD(
            move_id="rude_awakening",
            display_name="Rude Awakening",
            category="finisher",
            tier="finisher",
            patterns=(r"RUDE AWAKENING",),
            duration_s=1.80,
            damage=10.2,
            stamina_cost=8.5,
            sfx_impact="slam_finisher",
            camera_shake_in=2.65,
            hit_stop_frames=6,
            heavy=True,
            phases=(
                # Beat 1 — Iconic Ravishing Hip-Swivel Taunt -> Back-to-Back Neckbreaker Lock!
                KF(0.00, "atk_rude_swivel", "vic_dazed_turn", (0, -6, None), (0, 0), (0, 22, None), (0, 0, 180),
                   grip=None, grip_w=0.0, aground=True, vic_standing=True),
                KF(0.32, "atk_neck_lock", "vic_stand", (0, 0, None), (0, 0), (4, 16, None), (-12, 0, 0),
                   grip="neckbreaker_lock", grip_w=1.0, ease="out", aground=True, vic_standing=True),
                # Beat 2 — High Chest-Puff Pause holding victim draped over right shoulder!
                KF(0.60, "atk_neck_lock", "vic_inverted_arch", (0, 0, None), (-6, 0), (4, 15, None), (-22, 0, 0),
                   grip="neckbreaker_lock", grip_w=1.0, aground=True, vic_standing=True, turn=45.0),
                # Beat 3 — Explosive Twisting Drop Neckbreaker!
                KF(1.00, "atk_lying", "vic_flat", (-12, -10, 6), (-90, 0), (12, 22, 8), (-90, 0, 0),
                   grip="neckbreaker_lock", grip_w=0.35, ease="snap", aground=True, vground=True, turn=90.0),
                KF(1.18, "atk_lying", "vic_flat", (-14, -12, 6), (-90, 0), (14, 24, 8), (-90, 0, 0),
                   grip=None, grip_w=0.0, aground=True, vground=True, turn=90.0, bounce=1.10),
                KF(1.34, "atk_rude_swivel", "vic_flat", (-14, -4, None), (0, 0), (14, 24, 8), (-90, 0, 0),
                   grip=None, grip_w=0.0, ease="inout", aground=True, vground=True, turn=90.0),
            ),
        ),

        # ===================================================================
        # BATCH 6: BRITISH BULLDOG (Running Powerslam), BAM BAM (Asbury Park)
        # (Owen Hart shares 3-beat Sharpshooter + bespoke King of Harts call!)
        # ===================================================================
        "running_powerslam": GD(
            move_id="running_powerslam",
            display_name="Running Powerslam",
            category="finisher",
            tier="finisher",
            patterns=(r"RUNNING POWERSLAM",),
            duration_s=1.90,
            damage=10.6,
            stamina_cost=9.2,
            sfx_impact="slam_finisher",
            camera_shake_in=2.85,
            hit_stop_frames=7,
            heavy=True,
            phases=(
                # Beat 1 — Hoist opponent high over right shoulder
                KF(0.00, "atk_stance", "vic_stand", (0, 0, None), (0, 0), (0, 24, None), (0, 0, 180),
                   grip="collar", grip_w=1.0, aground=True, vic_standing=True),
                KF(0.22, "atk_squat", "vic_bent", (0, 2, None), (0, 0), (4, 18, None), (0, 0, 180),
                   grip="shoulder_carry", grip_w=1.0, ease="out", aground=True, vic_standing=True),
                KF(0.42, "atk_shoulder_carry", "vic_tuck", (0, -18, None), (0, 0), (6, -12, 62), (-86, 0, 0),
                   grip="shoulder_carry", grip_w=1.0, ease="out", aground=True),
                # Beat 2 — Full-Ring Running Charge carrying victim high on shoulder!
                KF(0.72, "atk_shoulder_carry", "vic_flail", (0, 18, None), (8, 0), (6, 26, 62), (-90, 0, 0),
                   grip="shoulder_carry", grip_w=1.0, ease="in", aground=True, turn=40.0),
                # Beat 3 — Explosive Leaping Pivot Running Powerslam!
                KF(0.86, "atk_splash_air", "vic_flat", (0, 24, 34), (62, 0), (0, 34, 34), (-90, 0, 90),
                   grip="shoulder_carry", grip_w=0.80, ease="in", aground=False, turn=85.0),
                KF(1.00, "atk_splash_land", "vic_flat", (0, 26, 18), (86, 0), (0, 38, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="in", aground=True, vground=True, turn=90.0),
                KF(1.16, "atk_splash_land", "vic_flat", (-6, 26, 16), (78, 0), (0, 40, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, aground=True, vground=True, turn=90.0, bounce=1.40),
                KF(1.34, "atk_crouch_ready", "vic_flat", (-14, 24, None), (0, 0), (0, 40, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="inout", aground=True, vground=True, turn=90.0),
            ),
        ),

        "asbury_park": GD(
            move_id="asbury_park",
            display_name="Greetings From Asbury Park",
            category="finisher",
            tier="finisher",
            patterns=(r"ASBURY PARK|GREETINGS FROM",),
            duration_s=1.95,
            damage=11.0,
            stamina_cost=9.5,
            sfx_impact="slam_finisher",
            camera_shake_in=2.95,
            hit_stop_frames=7,
            heavy=True,
            phases=(
                # Beat 1 — Reverse Fireman's / Beast From The East Hoist
                KF(0.00, "atk_stance", "vic_stand", (0, 0, None), (0, 0), (0, 24, None), (0, 0, 180),
                   grip="collar", grip_w=1.0, aground=True, vic_standing=True),
                KF(0.24, "atk_squat", "vic_bent", (0, 2, None), (0, 0), (0, 18, None), (0, 0, 180),
                   grip="cradle", grip_w=1.0, ease="out", aground=True, vic_standing=True),
                KF(0.48, "atk_carry", "vic_piked", (0, 0, None), (-4, 0), (0, 12, 60), (180, 0, 180),
                   grip="piledriver_lock", grip_w=1.0, ease="out", aground=True, turn=35.0),
                # Beat 2 — 90-deg Spinning Beast Pivot at peak height
                KF(0.78, "atk_carry", "vic_piked", (0, 0, None), (-6, 0), (0, 12, 64), (180, 0, 180),
                   grip="piledriver_lock", grip_w=1.0, aground=True, turn=90.0),
                # Beat 3 — 390-lb Kneeling Reverse Piledriver Spike!
                KF(1.00, "atk_tombstone_kneel", "vic_piked", (0, 0, None), (0, 0), (0, 12, 32), (180, 0, 180),
                   grip="piledriver_lock", grip_w=0.95, ease="snap", aground=True, vground=True, turn=90.0),
                KF(1.34, "atk_stance", "vic_flat", (0, -4, None), (0, 0), (0, 30, 8), (-90, 0, 180),
                   grip=None, grip_w=0.0, ease="out", aground=True, vground=True, turn=90.0, bounce=1.10),
            ),
        ),

        # ===================================================================
        # BATCH 7: KING KONG BUNDY (Avalanche), EARTHQUAKE (Splash), SID (Sycho Powerbomb)
        # ===================================================================
        "avalanche_splash": GD(
            move_id="avalanche_splash",
            display_name="Avalanche Splash",
            category="finisher",
            tier="finisher",
            patterns=(r"AVALANCHE SPLASH",),
            duration_s=2.05,
            damage=11.0,
            stamina_cost=9.5,
            sfx_impact="slam_finisher",
            camera_shake_in=3.15,
            hit_stop_frames=7,
            heavy=True,
            phases=(
                # Beat 1 — Shove opponent staggering back -> 458-lb Freight Train Avalanche Charge!
                KF(0.00, "atk_stance", "vic_boot_stagger", (0, -28, None), (0, 0), (0, 34, None), (0, 0, 180),
                   grip=None, grip_w=0.0, aground=True, vic_standing=True),
                KF(0.28, "atk_sprint", "vic_boot_stagger", (0, 10, None), (0, 0), (0, 34, None), (0, 0, 180),
                   grip=None, grip_w=0.0, ease="in", aground=True, vic_standing=True),
                # Beat 2 — Colossal Standing Avalanche Crush flattening opponent dead-center!
                KF(0.46, "atk_slam", "vic_flat", (0, 14, None), (0, 0), (0, 36, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="snap", aground=True, vground=True),
                KF(0.68, "atk_sprint", "vic_flat", (0, -18, None), (0, 0), (0, 36, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="out", aground=True, vground=True),
                # Beat 3 — 458-lb Big Splash Climax!
                KF(0.84, "atk_splash_air", "vic_flat", (0, 14, 48), (82, 0), (0, 36, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="out", aground=False, vground=True),
                KF(1.00, "atk_splash_land", "vic_flat", (0, 26, 18), (86, 0), (0, 36, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="in", aground=True, vground=True),
                KF(1.18, "atk_splash_land", "vic_flat", (-8, 24, 16), (76, 0), (0, 36, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, aground=True, vground=True, bounce=1.55),
                # Beat 4 — Iconic "FIVE COUNT!!" arm raised!
                KF(1.36, "atk_five_count", "vic_flat", (-14, 20, None), (0, 0), (0, 36, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="inout", aground=True, vground=True),
            ),
        ),

        "earthquake_splash": GD(
            move_id="earthquake_splash",
            display_name="Earthquake Splash",
            category="finisher",
            tier="finisher",
            patterns=(r"EARTHQUAKE SPLASH",),
            duration_s=2.15,
            damage=11.2,
            stamina_cost=9.5,
            sfx_impact="slam_finisher",
            camera_shake_in=3.20,
            hit_stop_frames=7,
            heavy=True,
            phases=(
                # Beat 1 — Heavy Slam flattening opponent (skipped if already downed!)
                KF(0.00, "atk_stance", "vic_stand", (0, 0, None), (0, 0), (0, 24, None), (0, 0, 180),
                   grip="collar", grip_w=1.0, aground=True, vic_standing=True),
                KF(0.18, "atk_slam", "vic_flat", (0, 0, None), (0, 0), (0, 36, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="in", aground=True, vground=True),
                # Beat 2 — Iconic Seismic Stomp Dance shaking the entire ring!
                KF(0.32, "atk_quake_stomp_l", "vic_flat", (0, -24, None), (0, 0), (0, 36, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="snap", aground=True, vground=True),
                KF(0.44, "atk_quake_stomp_r", "vic_flat", (0, -24, None), (0, 0), (0, 36, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="snap", aground=True, vground=True),
                KF(0.56, "atk_quake_stomp_l", "vic_flat", (0, -24, None), (0, 0), (0, 36, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="snap", aground=True, vground=True),
                # Beat 3 — Rope Rebound & 468-lb Seated Earthquake Splash!
                KF(0.70, "atk_sprint", "vic_flat", (0, -40, None), (0, 0), (0, 36, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="inout", aground=True, vground=True),
                KF(0.84, "atk_legdrop_air", "vic_flat", (0, 16, 54), (0, 0), (0, 36, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="out", aground=False, vground=True),
                KF(1.00, "atk_sit", "vic_flat", (0, 26, 12), (0, 0), (0, 36, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="in", aground=True, vground=True),
                KF(1.18, "atk_sit", "vic_flat", (-6, 24, 12), (0, 0), (0, 36, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="out", aground=True, vground=True, bounce=1.60),
                KF(1.34, "atk_crouch_ready", "vic_flat", (-14, 20, None), (0, 0), (0, 36, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="inout", aground=True, vground=True),
            ),
        ),

        "sycho_powerbomb": GD(
            move_id="sycho_powerbomb",
            display_name="Sycho Powerbomb",
            category="finisher",
            tier="finisher",
            patterns=(r"SYCHO POWERBOMB",),
            duration_s=1.90,
            damage=11.0,
            stamina_cost=9.5,
            sfx_impact="slam_finisher",
            camera_shake_in=3.00,
            hit_stop_frames=7,
            heavy=True,
            phases=(
                # Beat 1 — "WHO'S THE MAN?!" Psycho Glare & Raw Deadlift
                KF(0.00, "atk_sid_glare", "vic_bent_deep", (0, 0, None), (0, 0), (0, 24, None), (0, 0, 180),
                   grip=None, grip_w=0.0, aground=True, vic_standing=True),
                KF(0.24, "atk_squat", "vic_bent_deep", (0, 2, None), (0, 0), (0, 20, None), (0, 0, 180),
                   grip="powerbomb_lift", grip_w=1.0, ease="out", aground=True, vic_standing=True),
                # Beat 2 — Monstrous High-Altitude Stack!
                KF(0.56, "atk_press_overhead", "vic_seated", (0, 0, None), (-6, 0), (0, 10, 76), (-14, 0, 180),
                   grip="powerbomb_lift", grip_w=1.0, ease="out", aground=True),
                KF(0.78, "atk_press_overhead", "vic_seated", (0, 2, None), (-8, 0), (0, 11, 80), (-18, 0, 180),
                   grip="powerbomb_lift", grip_w=1.0, aground=True),
                # Beat 3 — Vicious Driving Sit-Down / Slam Powerbomb!
                KF(1.00, "atk_slam", "vic_flat", (0, 4, None), (0, 0), (0, 34, 8), (-90, 0, 180),
                   grip="powerbomb_lift", grip_w=0.45, ease="snap", aground=True, vground=True),
                KF(1.18, "atk_sid_glare", "vic_flat", (0, -2, None), (0, 0), (0, 36, 8), (-90, 0, 180),
                   grip=None, grip_w=0.0, ease="out", aground=True, vground=True, bounce=1.50),
                KF(1.34, "atk_stance", "vic_flat", (0, -4, None), (0, 0), (0, 36, 8), (-90, 0, 180),
                   grip=None, grip_w=0.0, aground=True, vground=True),
            ),
        ),

        # ===================================================================
        # BATCH 8: BIG BOSS MAN, ROAD WARRIOR HAWK, ROAD WARRIOR ANIMAL
        # ===================================================================
        "boss_man_slam": GD(
            move_id="boss_man_slam",
            display_name="Boss Man Slam",
            category="finisher",
            tier="finisher",
            patterns=(r"BOSS MAN SLAM",),
            duration_s=1.65,
            damage=10.4,
            stamina_cost=8.8,
            sfx_impact="slam_finisher",
            camera_shake_in=2.75,
            hit_stop_frames=6,
            heavy=True,
            phases=(
                # Beat 1 — Explosive Spinning Sidewalk Catch!
                KF(0.00, "atk_stance", "vic_stand", (0, 0, None), (0, 0), (0, 24, None), (0, 0, 180),
                   grip="cradle", grip_w=1.0, aground=True, vic_standing=True),
                KF(0.28, "atk_squat", "vic_tuck", (0, 4, None), (0, 0), (6, 15, 48), (-64, 0, 120),
                   grip="cradle", grip_w=1.0, ease="out", aground=True, turn=60.0),
                # Beat 2 — Full 180-deg Whirlybird Spinning Sidewalk Hoist!
                KF(0.66, "atk_carry", "vic_flat", (0, 8, None), (0, 0), (6, 16, 54), (-90, 0, 90),
                   grip="cradle", grip_w=1.0, ease="out", aground=True, turn=150.0),
                # Beat 3 — Thunderous Kneeling Sidewalk Slam!
                KF(1.00, "atk_kneel", "vic_flat", (0, 10, None), (0, 0), (0, 32, 8), (-90, 0, 90),
                   grip="cradle", grip_w=0.45, ease="snap", aground=True, vground=True, turn=180.0),
                KF(1.32, "atk_stance", "vic_flat", (0, 4, None), (0, 0), (0, 34, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="out", aground=True, vground=True, turn=180.0, bounce=1.35),
            ),
        ),

        "doomsday_device": GD(
            move_id="doomsday_device",
            display_name="Doomsday Device",
            category="finisher",
            tier="finisher",
            patterns=(r"DOOMSDAY DEVICE",),
            duration_s=1.95,
            damage=10.8,
            stamina_cost=9.2,
            sfx_impact="slam_finisher",
            camera_shake_in=2.95,
            hit_stop_frames=7,
            heavy=True,
            phases=(
                # Beat 1 — Groggy opponent staggered -> Hawk sprints & vaults to top turnbuckle!
                KF(0.00, "atk_throat_slash", "vic_dazed_turn", (0, -24, None), (0, 0), (0, 26, None), (0, 0, 180),
                   grip=None, grip_w=0.0, aground=True, vic_standing=True),
                KF(0.32, "atk_sprint", "vic_dazed_turn", (0, -38, None), (0, 0), (0, 26, None), (0, 0, 180),
                   grip=None, grip_w=0.0, ease="out", aground=True, vic_standing=True),
                # Beat 2 — Top-Rope Launch & Flying Decapitating Lariat!
                KF(0.56, "atk_sky_point", "vic_stand", (0, -38, 72), (0, 0), (0, 26, None), (0, 0, 180),
                   grip=None, grip_w=0.0, ease="out", aground=False, vic_standing=True),
                KF(0.80, "atk_flying_lariat", "vic_stand", (0, -6, 62), (24, 0), (0, 26, None), (0, 0, 180),
                   grip=None, grip_w=0.0, ease="in", aground=False, vic_standing=True),
                # Beat 3 — Mid-Air Doomsday Collision flipping opponent 360-deg inside-out!
                KF(1.00, "atk_flying_lariat", "vic_chin_whiplash", (0, 14, 44), (36, 0), (0, 32, 46), (-145, 0, 180),
                   grip=None, grip_w=0.0, ease="snap", aground=False),
                KF(1.18, "atk_kneel", "vic_flat", (0, 16, None), (0, 0), (0, 48, 8), (-270, 0, 180),
                   grip=None, grip_w=0.0, ease="in", aground=True, vground=True, bounce=1.45),
                KF(1.36, "atk_crouch_ready", "vic_flat", (0, 14, None), (0, 0), (0, 50, 8), (-270, 0, 180),
                   grip=None, grip_w=0.0, ease="out", aground=True, vground=True),
            ),
        ),

        "lod_powerslam": GD(
            move_id="lod_powerslam",
            display_name="LOD Powerslam",
            category="finisher",
            tier="finisher",
            patterns=(r"LOD POWERSLAM",),
            duration_s=1.80,
            damage=10.6,
            stamina_cost=9.0,
            sfx_impact="slam_finisher",
            camera_shake_in=2.85,
            hit_stop_frames=7,
            heavy=True,
            phases=(
                KF(0.00, "atk_warrior_snarl", "vic_stand", (0, 0, None), (0, 0), (0, 24, None), (0, 0, 180),
                   grip=None, grip_w=0.0, aground=True, vic_standing=True),
                KF(0.24, "atk_squat", "vic_bent", (0, 2, None), (0, 0), (4, 18, None), (0, 0, 180),
                   grip="shoulder_carry", grip_w=1.0, ease="out", aground=True, vic_standing=True),
                KF(0.56, "atk_shoulder_carry", "vic_flail", (0, 8, None), (-4, 0), (6, 16, 62), (-90, 0, 0),
                   grip="shoulder_carry", grip_w=1.0, ease="out", aground=True, turn=85.0),
                KF(1.00, "atk_slam", "vic_flat", (0, 10, None), (0, 0), (0, 36, 8), (-90, 0, 90),
                   grip="shoulder_carry", grip_w=0.45, ease="snap", aground=True, vground=True, turn=120.0),
                KF(1.32, "atk_crouch_ready", "vic_flat", (0, 6, None), (0, 0), (0, 38, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="out", aground=True, vground=True, turn=120.0, bounce=1.35),
            ),
        ),

        # ===================================================================
        # BATCH 9: DEMOLITION AX, DEMOLITION SMASH, JIM "THE ANVIL" NEIDHART
        # ===================================================================
        "demolition_decapitation": GD(
            move_id="demolition_decapitation",
            display_name="Demolition Decapitation",
            category="finisher",
            tier="finisher",
            patterns=(r"DEMOLITION DECAPITATION",),
            duration_s=1.95,
            damage=10.6,
            stamina_cost=9.0,
            sfx_impact="slam_finisher",
            camera_shake_in=2.85,
            hit_stop_frames=7,
            heavy=True,
            phases=(
                # Beat 1 — Heavy Backbreaker / Cradle Drop flattening opponent
                KF(0.00, "atk_stance", "vic_stand", (0, 0, None), (0, 0), (0, 24, None), (0, 0, 180),
                   grip="cradle", grip_w=1.0, aground=True, vic_standing=True),
                KF(0.24, "atk_carry", "vic_flat", (0, 2, None), (0, 0), (0, 15, 54), (-90, 0, 90),
                   grip="cradle", grip_w=1.0, ease="out", aground=True),
                KF(0.46, "atk_slam", "vic_flat", (0, 0, None), (0, 0), (0, 34, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="in", aground=True, vground=True),
                # Beat 2 — High-Impact Demolition Diving Elbow Smash!
                KF(0.76, "atk_elbow_fly", "vic_flat", (-4, 8, 60), (70, 20), (0, 34, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="out", aground=False, vground=True),
                KF(1.00, "atk_elbow_land", "vic_flat", (-4, 24, 14), (82, 18), (0, 34, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="in", aground=True, vground=True),
                KF(1.34, "atk_crouch_ready", "vic_flat", (-14, 22, None), (0, 0), (0, 34, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="out", aground=True, vground=True, bounce=1.40),
            ),
        ),

        "smash_powerslam": GD(
            move_id="smash_powerslam",
            display_name="Smash Powerslam",
            category="finisher",
            tier="finisher",
            patterns=(r"SMASH POWERSLAM",),
            duration_s=1.75,
            damage=10.5,
            stamina_cost=9.0,
            sfx_impact="slam_finisher",
            camera_shake_in=2.80,
            hit_stop_frames=6,
            heavy=True,
            phases=(
                KF(0.00, "atk_stance", "vic_stand", (0, 0, None), (0, 0), (0, 24, None), (0, 0, 180),
                   grip="waist", grip_w=1.0, aground=True, vic_standing=True),
                KF(0.28, "atk_squat", "vic_tuck", (0, 4, None), (0, 0), (0, 16, 46), (-36, 0, 140),
                   grip="waist", grip_w=1.0, ease="out", aground=True, turn=45.0),
                KF(0.64, "atk_carry", "vic_flat", (0, 6, None), (-4, 0), (0, 15, 58), (-90, 0, 90),
                   grip="cradle", grip_w=1.0, ease="out", aground=True, turn=135.0),
                KF(1.00, "atk_splash_land", "vic_flat", (0, 24, 18), (82, 0), (0, 36, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="snap", aground=True, vground=True, turn=135.0),
                KF(1.32, "atk_crouch_ready", "vic_flat", (-12, 22, None), (0, 0), (0, 38, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="out", aground=True, vground=True, turn=135.0, bounce=1.35),
            ),
        ),

        "anvil_flattener": GD(
            move_id="anvil_flattener",
            display_name="Anvil Flattener",
            category="finisher",
            tier="finisher",
            patterns=(r"ANVIL FLATTENER",),
            duration_s=1.80,
            damage=10.6,
            stamina_cost=9.0,
            sfx_impact="slam_finisher",
            camera_shake_in=2.85,
            hit_stop_frames=7,
            heavy=True,
            phases=(
                # Beat 1 — Explosive Front Bearhug Waistlock Deadlift!
                KF(0.00, "atk_stance", "vic_stand", (0, 0, None), (0, 0), (0, 22, None), (0, 0, 180),
                   grip="waist", grip_w=1.0, aground=True, vic_standing=True),
                KF(0.32, "atk_bearhug_lift", "vic_tuck", (0, 2, None), (-8, 0), (0, 14, 52), (-18, 0, 180),
                   grip="waist", grip_w=1.0, ease="out", aground=True),
                # Beat 2 — High-Altitude Bearhug Crush & 90-deg Pivot!
                KF(0.66, "atk_bearhug_lift", "vic_flail", (0, 4, None), (-12, 0), (0, 14, 58), (-42, 0, 135),
                   grip="waist", grip_w=1.0, aground=True, turn=90.0),
                # Beat 3 — Crushing Front Powerslam ("Anvil Flattener!")
                KF(1.00, "atk_splash_land", "vic_flat", (0, 24, 18), (84, 0), (0, 34, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="snap", aground=True, vground=True, turn=90.0),
                KF(1.32, "atk_crouch_ready", "vic_flat", (-12, 22, None), (0, 0), (0, 36, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="out", aground=True, vground=True, turn=90.0, bounce=1.40),
            ),
        ),

        # ===================================================================
        # BATCH 10: I.R.S. (The Write-Off), MARTY JANNETTY (Rocker Dropper)
        # (Brutus Beefcake uses upgraded 3-beat Sleeper Hold!)
        # ===================================================================
        "the_write_off": GD(
            move_id="the_write_off",
            display_name="The Write-Off",
            category="finisher",
            tier="finisher",
            patterns=(r"THE WRITE-OFF|WRITE-OFF",),
            duration_s=1.65,
            damage=10.2,
            stamina_cost=8.5,
            sfx_impact="slam_finisher",
            camera_shake_in=2.70,
            hit_stop_frames=6,
            heavy=True,
            phases=(
                # Beat 1 — Smug Tie-Adjust Windup -> Full-Speed Running Lariat Charge!
                KF(0.00, "atk_diesel_smirk", "vic_dazed_turn", (0, -26, None), (0, 0), (0, 26, None), (0, 0, 180),
                   grip=None, grip_w=0.0, aground=True, vic_standing=True),
                KF(0.42, "atk_sprint", "vic_stand", (0, -18, None), (0, 0), (0, 26, None), (0, 0, 180),
                   grip=None, grip_w=0.0, ease="in", aground=True, vic_standing=True),
                KF(0.76, "atk_sprint", "vic_stand", (0, 0, None), (0, 0), (0, 26, None), (0, 0, 180),
                   grip=None, grip_w=0.0, ease="in", aground=True, vic_standing=True),
                # Beat 2 — Flying Write-Off Clothesline!
                KF(1.00, "atk_flying_lariat", "vic_chin_whiplash", (0, 14, 36), (26, 0), (0, 32, 42), (-148, 0, 180),
                   grip=None, grip_w=0.0, ease="snap", aground=False),
                # Beat 3 — Inside-Out Flip Bump!
                KF(1.18, "atk_kneel", "vic_flat", (0, 16, None), (0, 0), (0, 48, 8), (-270, 0, 180),
                   grip=None, grip_w=0.0, ease="in", aground=True, vground=True, bounce=1.35),
                KF(1.34, "atk_diesel_smirk", "vic_flat", (0, 12, None), (0, 0), (0, 50, 8), (-270, 0, 180),
                   grip=None, grip_w=0.0, ease="out", aground=True, vground=True),
            ),
        ),

        "rocker_dropper": GD(
            move_id="rocker_dropper",
            display_name="Rocker Dropper",
            category="finisher",
            tier="finisher",
            patterns=(r"ROCKER DROPPER",),
            duration_s=1.60,
            damage=10.2,
            stamina_cost=8.5,
            sfx_impact="slam_finisher",
            camera_shake_in=2.70,
            hit_stop_frames=6,
            heavy=True,
            phases=(
                # Beat 1 — Victim bent forward -> High-Flying Leg-Over-Neck Fameasser Vault!
                KF(0.00, "atk_stance", "vic_bent", (0, -8, None), (0, 0), (0, 24, None), (0, 0, 180),
                   grip=None, grip_w=0.0, aground=True, vic_standing=True),
                KF(0.32, "atk_sprint", "vic_bent_deep", (0, 2, None), (0, 0), (0, 24, None), (0, 0, 180),
                   grip=None, grip_w=0.0, ease="in", aground=True, vic_standing=True),
                KF(0.68, "atk_legdrop_air", "vic_bent_deep", (-4, 14, 58), (0, 0), (0, 24, None), (0, 0, 180),
                   grip=None, grip_w=0.0, ease="out", aground=False, vic_standing=True),
                # Beat 2 — Snap Face-First Rocker Dropper Spike!
                KF(1.00, "atk_legdrop_land", "vic_prone", (-6, 18, 14), (0, 0), (0, 32, 6), (90, 0, 180),
                   grip=None, grip_w=0.0, ease="snap", aground=True, vground=True),
                KF(1.18, "atk_legdrop_land", "vic_prone", (-8, 16, 14), (0, 0), (0, 34, 6), (90, 0, 180),
                   grip=None, grip_w=0.0, ease="out", aground=True, vground=True, bounce=1.25),
                KF(1.34, "atk_crouch_ready", "vic_prone", (-12, 14, None), (0, 0), (0, 34, 6), (90, 0, 180),
                   grip=None, grip_w=0.0, ease="inout", aground=True, vground=True),
            ),
        ),

        # ===================================================================
        # BATCH 11: HACKSAW JIM DUGGAN, HONKY TONK MAN
        # (Tito Santana uses upgraded 3-beat Figure-Four Leglock!)
        # ===================================================================
        "three_point_stance": GD(
            move_id="three_point_stance",
            display_name="Three-Point Stance",
            category="finisher",
            tier="finisher",
            patterns=(r"THREE-POINT STANCE",),
            duration_s=1.80,
            damage=10.4,
            stamina_cost=8.8,
            sfx_impact="slam_finisher",
            camera_shake_in=2.80,
            hit_stop_frames=6,
            heavy=True,
            phases=(
                # Beat 1 — Thumbs-Up "HOOOOO!!" -> Coiled Football Three-Point Stance!
                KF(0.00, "atk_fistpump", "vic_dazed_turn", (0, -28, None), (0, 0), (0, 26, None), (0, 0, 180),
                   grip=None, grip_w=0.0, aground=True, vic_standing=True),
                KF(0.34, "atk_three_point", "vic_dazed_turn", (0, -28, None), (0, 0), (0, 26, None), (0, 0, 180),
                   grip=None, grip_w=0.0, ease="out", aground=True, vic_standing=True),
                # Beat 2 — Explosive Defensive-Tackle Charge!
                KF(0.74, "atk_sprint", "vic_stand", (0, -2, None), (0, 0), (0, 26, None), (0, 0, 180),
                   grip=None, grip_w=0.0, ease="in", aground=True, vic_standing=True),
                # Beat 3 — Devastating Three-Point Stance Clothesline!
                KF(1.00, "atk_flying_lariat", "vic_chin_whiplash", (0, 14, 34), (20, 0), (0, 32, 42), (-145, 0, 180),
                   grip=None, grip_w=0.0, ease="snap", aground=False),
                KF(1.18, "atk_stance", "vic_flat", (0, 16, None), (0, 0), (0, 48, 8), (-270, 0, 180),
                   grip=None, grip_w=0.0, ease="in", aground=True, vground=True, bounce=1.40),
                KF(1.36, "atk_fistpump", "vic_flat", (0, 14, None), (0, 0), (0, 50, 8), (-270, 0, 180),
                   grip=None, grip_w=0.0, ease="out", aground=True, vground=True),
            ),
        ),

        "shake_rattle_roll": GD(
            move_id="shake_rattle_roll",
            display_name="Shake Rattle & Roll",
            category="finisher",
            tier="finisher",
            patterns=(r"SHAKE RATTLE",),
            duration_s=1.80,
            damage=10.2,
            stamina_cost=8.5,
            sfx_impact="slam_finisher",
            camera_shake_in=2.65,
            hit_stop_frames=6,
            heavy=True,
            phases=(
                # Beat 1 — Elvis Hip-Shake Taunt -> Swinging Neckbreaker Lock!
                KF(0.00, "atk_rude_swivel", "vic_dazed_turn", (0, -4, None), (0, 0), (0, 22, None), (0, 0, 180),
                   grip=None, grip_w=0.0, aground=True, vic_standing=True),
                KF(0.32, "atk_neck_lock", "vic_stand", (0, 0, None), (0, 0), (4, 16, None), (-10, 0, 0),
                   grip="neckbreaker_lock", grip_w=1.0, ease="out", aground=True, vic_standing=True),
                # Beat 2 — Showboat Hip-Shimmy Spin!
                KF(0.62, "atk_neck_lock", "vic_inverted_arch", (0, 0, None), (-4, 0), (4, 16, None), (-18, 0, 0),
                   grip="neckbreaker_lock", grip_w=1.0, aground=True, vic_standing=True, turn=65.0),
                # Beat 3 — Twisting Swinging Neckbreaker Drop!
                KF(1.00, "atk_lying", "vic_flat", (-12, -10, 6), (-90, 0), (12, 22, 8), (-90, 0, 0),
                   grip="neckbreaker_lock", grip_w=0.35, ease="snap", aground=True, vground=True, turn=110.0),
                KF(1.34, "atk_rude_swivel", "vic_flat", (-12, -4, None), (0, 0), (14, 24, 8), (-90, 0, 0),
                   grip=None, grip_w=0.0, ease="out", aground=True, vground=True, turn=110.0, bounce=1.15),
            ),
        ),

        # ===================================================================
        # BATCH 12: THE MOUNTIE, TATANKA, DAN ROMAN
        # ===================================================================
        "shock_stick_slam": GD(
            move_id="shock_stick_slam",
            display_name="Shock Stick Slam",
            category="finisher",
            tier="finisher",
            patterns=(r"SHOCK STICK SLAM",),
            duration_s=1.80,
            damage=10.4,
            stamina_cost=8.8,
            sfx_impact="slam_finisher",
            camera_shake_in=2.75,
            hit_stop_frames=6,
            heavy=True,
            phases=(
                # Beat 1 — "I ALWAYS GET MY MAN!" Salute -> Throat Clutch Hoist!
                KF(0.00, "atk_salute", "vic_dazed_turn", (0, 0, None), (0, 0), (0, 24, None), (0, 0, 180),
                   grip=None, grip_w=0.0, aground=True, vic_standing=True),
                KF(0.28, "atk_squat", "vic_stand", (0, 2, None), (0, 0), (0, 20, 42), (-4, 0, 180),
                   grip="throat", grip_w=1.0, ease="out", aground=True),
                # Beat 2 — High-Voltage Overhead Jolt (sparks burst at p=0.66!)
                KF(0.66, "atk_overhead", "vic_flail", (0, 2, None), (-6, 0), (0, 16, 66), (-18, 0, 180),
                   grip="throat", grip_w=1.0, ease="out", aground=True),
                # Beat 3 — Driving Mountie Slam!
                KF(1.00, "atk_slam", "vic_flat", (0, 4, None), (0, 0), (0, 32, 8), (-90, 0, 180),
                   grip="throat", grip_w=0.40, ease="snap", aground=True, vground=True),
                KF(1.32, "atk_salute", "vic_flat", (0, -2, None), (0, 0), (0, 34, 8), (-90, 0, 180),
                   grip=None, grip_w=0.0, ease="out", aground=True, vground=True, bounce=1.30),
            ),
        ),

        "samoan_drop": GD(
            move_id="samoan_drop",
            display_name="Samoan Drop",
            category="finisher",
            tier="finisher",
            patterns=(r"SAMOAN DROP",),
            duration_s=1.85,
            damage=10.5,
            stamina_cost=9.0,
            sfx_impact="slam_finisher",
            camera_shake_in=2.80,
            hit_stop_frames=6,
            heavy=True,
            phases=(
                # Beat 1 — Iconic Tatanka War-Dance Stomp -> Fireman's Carry Hoist across both shoulders!
                KF(0.00, "atk_war_dance", "vic_dazed_turn", (0, 0, None), (0, 0), (0, 24, None), (0, 0, 180),
                   grip=None, grip_w=0.0, aground=True, vic_standing=True),
                KF(0.28, "atk_squat", "vic_bent", (0, 2, None), (0, 0), (0, 18, None), (0, 0, 180),
                   grip="shoulder_carry", grip_w=1.0, ease="out", aground=True, vic_standing=True),
                KF(0.56, "atk_shoulder_carry", "vic_tuck", (0, 4, None), (0, 0), (0, 6, 66), (-90, 0, 90),
                   grip="shoulder_carry", grip_w=1.0, ease="out", aground=True),
                # Beat 2 — High-Apex Backward Arch Leap ("End of the Trail!")
                KF(0.82, "atk_bridge", "vic_flat", (0, -2, 48), (-42, 0), (0, -10, 62), (-142, 0, 90),
                   grip="shoulder_carry", grip_w=0.90, ease="in", aground=False),
                # Beat 3 — Explosive Samoan Drop Crash!
                KF(1.00, "atk_lying", "vic_flat", (-8, -10, 6), (-90, 0), (12, -26, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="snap", aground=True, vground=True),
                KF(1.18, "atk_lying", "vic_flat", (-10, -12, 6), (-90, 0), (14, -28, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, aground=True, vground=True, bounce=1.35),
                KF(1.34, "atk_crouch_ready", "vic_flat", (-14, -12, None), (0, 0), (14, -28, 8), (-90, 0, 90),
                   grip=None, grip_w=0.0, ease="out", aground=True, vground=True),
            ),
        ),

        "roman_powerbomb": GD(
            move_id="roman_powerbomb",
            display_name="Roman Powerbomb",
            category="finisher",
            tier="finisher",
            patterns=(r"ROMAN POWERBOMB",),
            duration_s=1.95,
            damage=11.0,
            stamina_cost=9.5,
            sfx_impact="slam_finisher",
            camera_shake_in=3.05,
            hit_stop_frames=7,
            heavy=True,
            phases=(
                # Beat 1 — Championship Glare & Powerful Deadlift
                KF(0.00, "atk_stinger_howl", "vic_bent_deep", (0, 0, None), (0, 0), (0, 24, None), (0, 0, 180),
                   grip=None, grip_w=0.0, aground=True, vic_standing=True),
                KF(0.24, "atk_squat", "vic_bent_deep", (0, 2, None), (0, 0), (0, 20, None), (0, 0, 180),
                   grip="powerbomb_lift", grip_w=1.0, ease="out", aground=True, vic_standing=True),
                # Beat 2 — Elevated 90-deg Showcase Turn-Around Powerbomb Stack!
                KF(0.56, "atk_press_overhead", "vic_seated", (0, 0, None), (-6, 0), (0, 10, 76), (-14, 0, 180),
                   grip="powerbomb_lift", grip_w=1.0, ease="out", aground=True, turn=45.0),
                KF(0.78, "atk_press_overhead", "vic_seated", (0, 2, None), (-8, 0), (0, 11, 80), (-18, 0, 180),
                   grip="powerbomb_lift", grip_w=1.0, aground=True, turn=90.0),
                # Beat 3 — Thunderous Sit-Out Roman Powerbomb!
                KF(1.00, "atk_sit", "vic_flat", (0, 2, 10), (0, 0), (0, 30, 8), (-90, 0, 180),
                   grip="powerbomb_lift", grip_w=0.50, ease="snap", aground=True, vground=True, turn=90.0),
                KF(1.18, "atk_sit", "vic_flat", (0, 0, 10), (0, 0), (0, 32, 8), (-90, 0, 180),
                   grip=None, grip_w=0.0, aground=True, vground=True, turn=90.0, bounce=1.50),
                KF(1.34, "atk_crouch_ready", "vic_flat", (0, -4, None), (0, 0), (0, 32, 8), (-90, 0, 180),
                   grip=None, grip_w=0.0, ease="inout", aground=True, vground=True, turn=90.0),
            ),
        ),
    }


BATCH3_TO_12_ORDER: Tuple[str, ...] = (
    "scorpion_death_drop", "vader_bomb",
    "razors_edge", "jackknife_powerbomb", "perfect_plex",
    "snake_ddt", "rude_awakening",
    "running_powerslam", "asbury_park",
    "avalanche_splash", "earthquake_splash", "sycho_powerbomb",
    "boss_man_slam", "doomsday_device", "lod_powerslam",
    "demolition_decapitation", "smash_powerslam", "anvil_flattener",
    "the_write_off", "rocker_dropper",
    "three_point_stance", "shake_rattle_roll",
    "shock_stick_slam", "samoan_drop", "roman_powerbomb",
)
