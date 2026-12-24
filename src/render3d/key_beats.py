"""WRC38.4: hand-posed beats between the key poses of the big moves (render3d.grapple_library).

A beat pulls both bodies towards a pose of its own part of the way between two keys, and moves them a little:
the reach, the dip before a lift, the heave, the wobble at the top, the start of the drop, the arch on the mat.
It is laid over the move's curves as an offset that is zero at every one of the move's own keys, so grips,
contacts, falls and landing spots stay as they were authored. A pose name ending in "^" moves only what is above
the hips: a kneeling man stays on his knee, a planted boot where it is.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass(frozen=True)
class Beat:
    p: float
    atk: Optional[str] = None
    vic: Optional[str] = None
    aw: float = 0.75                                # how much of the pose
    vw: float = 0.75
    apos: Tuple[float, float, float] = (0.0, 0.0, 0.0)      # moved from the curve, inches
    arot: Tuple[float, float] = (0.0, 0.0)                  # pitch, roll, degrees
    vpos: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    vrot: Tuple[float, float, float] = (0.0, 0.0, 0.0)


def poses(mk) -> dict:
    return {
        # the thrower
        "kb_reach":   lambda: mk(lean=24, legs=((36, 46), (-10, 22)), arms=((76, 32, 28), (70, 26, 36)), stance_w=10),
        "kb_gather":  lambda: mk(lean=46, legs=((46, 68), (26, 54)), arms=((70, 22, 40, 0.3), (70, 22, 40, 0.3)), stance_w=11, head_pitch=-14),
        "kb_load":    lambda: mk(lean=34, legs=((60, 94), (46, 84)), arms=((60, 22, 44, 0.3), (60, 22, 44, 0.3)), stance_w=13, head_pitch=-20),
        "kb_heave":   lambda: mk(lean=-16, legs=((32, 50), (14, 40)), arms=((106, 24, 62, 0.3), (106, 24, 62, 0.3)), stance_w=13, head_pitch=-20),
        "kb_drive_up": lambda: mk(lean=-4, legs=((36, 58), (18, 46)), arms=((136, 24, 46), (136, 24, 46)), stance_w=13, head_pitch=-24),
        "kb_wobble":  lambda: mk(lean=-18, legs=((14, 22), (26, 50)), arms=((174, 20, 8), (170, 20, 14)), stance_w=14, head_pitch=-18, twist=8),
        "kb_launch":  lambda: mk(lean=16, legs=((44, 60), (-10, 30)), arms=((134, 22, 22), (134, 22, 22)), stance_w=12, head_pitch=4),
        "kb_carry_l": lambda: mk(lean=-12, legs=((34, 46), (-12, 26)), arms=((88, 24, 70, 0.3), (92, 22, 66, 0.3)), stance_w=11, twist=16, head_pitch=-8),
        "kb_carry_r": lambda: mk(lean=-8, legs=((-8, 24), (36, 50)), arms=((92, 22, 66, 0.3), (88, 24, 70, 0.3)), stance_w=11, twist=-14, head_pitch=-6),
        "kb_sprint_b": lambda: mk(lean=28, legs=((-26, 48), (44, 66)), arms=((-24, 22, 74), (64, 22, 86)), stance_w=8, twist=-14),
        "kb_dig":     lambda: mk(lean=42, legs=((62, 84), (-22, 40)), arms=((66, 22, 80), (-30, 24, 60)), stance_w=9, twist=14, head_pitch=-24),
        "kb_cock":    lambda: mk(lean=16, legs=((40, 56), (-18, 34)), arms=((64, 30, 40), (34, 86, 34)), stance_w=9, twist=30),
        "kb_crowd":   lambda: mk(lean=-10, legs=((14, 22), (0, 16)), arms=((44, 34, 62), (150, 40, 26)), stance_w=11, head_pitch=-16, twist=-18),
        "kb_glare":   lambda: mk(lean=18, legs=((26, 38), (6, 26)), arms=((40, 34, 72), (40, 34, 72)), stance_w=12, head_pitch=-10),
        "kb_hip_l":   lambda: mk(lean=-6, legs=((30, 46), (2, 18)), arms=((126, 52, 100), (142, 46, 108)), stance_w=11, twist=-24),
        "kb_neck_set": lambda: mk(lean=10, legs=((36, 54), (18, 42)), arms=((84, 32, 76), (70, 36, 68)), stance_w=12, twist=34, head_pitch=-6),
        "kb_neck_drop": lambda: mk(lean=-18, legs=((46, 70), (34, 60)), arms=((88, 32, 74), (76, 34, 66)), stance_w=12, twist=26, head_pitch=14),
        "kb_push_up": lambda: mk(lean=-16, legs=((26, 44), (-8, 20)), arms=((66, 34, 74), (66, 34, 74)), stance_w=9, head_pitch=-14),
        "kb_rise":    lambda: mk(lean=36, legs=((84, 104), (24, 84)), arms=((44, 24, 40), (66, 30, 26)), stance_w=9, head_pitch=-12),
        "kb_hands_knees": lambda: mk(lean=30, legs=((50, 74), (36, 66)), arms=((40, 18, 24), (40, 18, 24)), stance_w=12, head_pitch=-8),
        "kb_climb":   lambda: mk(lean=22, legs=((74, 100), (12, 26)), arms=((128, 26, 34), (96, 30, 60)), stance_w=8, head_pitch=-22),
        "kb_spring":  lambda: mk(lean=20, legs=((54, 88), (54, 88)), arms=((-20, 34, 30), (-20, 34, 30)), stance_w=9, head_pitch=-20),
        # the thrown man
        "kv_stagger": lambda: mk(lean=6, legs=((24, 36), (-16, 26)), arms=((52, 46, 40), (28, 30, 58)), stance_w=9, head_pitch=26, twist=18),
        "kv_reel":    lambda: mk(lean=-10, legs=((8, 28), (22, 36)), arms=((62, 52, 30), (44, 40, 44)), stance_w=9, head_pitch=-12, twist=-22),
        "kv_resist":  lambda: mk(lean=60, legs=((34, 48), (0, 28)), arms=((62, 26, 40), (50, 22, 62)), stance_w=11, head_pitch=-8),
        "kv_kick_l":  lambda: mk(lean=-8, legs=((56, 78), (4, 24)), arms=((112, 46, 38), (58, 38, 70)), stance_w=7, head_pitch=-12),
        "kv_kick_r":  lambda: mk(lean=4, legs=((6, 26), (58, 80)), arms=((56, 40, 68), (108, 48, 40)), stance_w=7, head_pitch=10),
        "kv_flung":   lambda: mk(lean=-6, legs=((74, 54), (96, 30)), arms=((132, 52, 28), (104, 62, 28)), stance_w=9, head_pitch=-18),
        "kv_brace":   lambda: mk(lean=14, legs=((42, 50), (26, 40)), arms=((82, 62, 18), (82, 62, 18)), stance_w=9, head_pitch=22),
        "kv_pike_kick": lambda: mk(lean=-4, legs=((26, 34), (-12, 22)), arms=((34, 34, 40), (52, 30, 24)), stance_w=5, head_pitch=-6),
        "kv_crux":    lambda: mk(lean=6, legs=((40, 60), (4, 26)), arms=((90, 84, 24), (96, 78, 34)), stance_w=7, head_pitch=20),
        "kv_arch":    lambda: mk(lean=-14, legs=((34, 66), (2, 12)), arms=((14, 28, 92), (44, 62, 36)), stance_w=9, head_pitch=-16),
        "kv_curl":    lambda: mk(lean=12, legs=((52, 88), (10, 24)), arms=((12, 22, 104), (36, 40, 66)), stance_w=9, head_pitch=12, twist=8),
        "kv_prone":   lambda: mk(lean=-4, legs=((-8, 54), (-2, 12)), arms=((20, 62, 40), (36, 34, 60)), stance_w=9),   # face down: nothing below him
        # waiting on his back for the man coming down on him (WRC41): clutching his back, dazed, looking up, hands up
        "kv_hurt":    lambda: mk(lean=-10, legs=((36, 66), (2, 12)), arms=((18, 26, 96), (44, 60, 30)), stance_w=9, head_pitch=-14, twist=8),
        "kv_daze":    lambda: mk(lean=6, legs=((14, 30), (48, 80)), arms=((50, 30, 112), (24, 60, 36)), stance_w=9, head_pitch=10, twist=-12),
        "kv_look":    lambda: mk(lean=20, legs=((40, 68), (18, 38)), arms=((12, 50, 56), (20, 46, 64)), stance_w=9, head_pitch=24),
        "kv_guard":   lambda: mk(lean=12, legs=((54, 86), (28, 52)), arms=((90, 34, 38), (82, 38, 46)), stance_w=9, head_pitch=18),
        # fighting a choke
        "kv_choke_l": lambda: mk(lean=-6, legs=((34, 56), (-12, 30)), arms=((74, 18, 100), (98, 44, 48)), stance_w=9, head_pitch=-22, twist=16),
        "kv_choke_r": lambda: mk(lean=-20, legs=((-6, 28), (30, 52)), arms=((100, 46, 44), (72, 18, 102)), stance_w=9, head_pitch=-6, twist=-16),
        "kb_choke_dn": lambda: mk(lean=32, legs=((46, 64), (-10, 30)), arms=((84, 12, 30), (84, 12, 30)), stance_w=11, head_pitch=10, twist=-10),
        "kb_choke_up": lambda: mk(lean=2, legs=((24, 34), (4, 22)), arms=((94, 12, 44), (94, 12, 44)), stance_w=11, head_pitch=-8, twist=12),
        # after the impact: the jolt through the man on the mat, the thrower getting his breath
        "kv_jolt":    lambda: mk(lean=10, legs=((40, 46), (30, 38)), arms=((48, 66, 24), (52, 62, 28)), stance_w=10, head_pitch=14),
        "kv_prone_b": lambda: mk(lean=-4, legs=((-2, 12), (-8, 50)), arms=((38, 36, 58), (18, 60, 42)), stance_w=9),
        "kb_pant":    lambda: mk(lean=22, legs=((26, 40), (8, 28)), arms=((22, 20, 34), (30, 24, 40)), stance_w=12, head_pitch=8, twist=6),
        "kv_neck":    lambda: mk(lean=-6, legs=((16, 34), (44, 78)), arms=((104, 40, 118), (100, 40, 116)), stance_w=9, head_pitch=10),
    }


B = Beat
ENABLED = True                 # switch (diagnostics; before a move is first drawn)


def _powerbomb(top: float, kick: str = "kv_flung") -> tuple:
    """The lift out of the head scissors, the wobble at the top, the drop (keys .22-.24, .56, .76-.78, 1)."""
    return (B(0.12, "kb_reach", "kv_resist", 0.7, 0.6),
            B(0.32, "kb_load", "kv_resist", 0.8, 0.45, apos=(0, 0, -2.5)),
            B(0.44, "kb_drive_up", kick, 0.75, 0.6, vrot=(8, 0, 0)),
            B(top, "kb_wobble", kick, 0.7, 0.7, apos=(0, -3, 0), vpos=(0, -2, 1.5), vrot=(7, 3, 0)),
            B(0.89, "kb_launch", "kv_brace", 0.75, 0.7, vpos=(0, 2, 3)))


BEATS = {
    "lod_powerslam": (
        B(0.12, "kb_reach", "kv_stagger", 0.7, 0.8),
        B(0.35, "kb_load", "kv_resist", 0.8, 0.5, apos=(0, 0, -3)),
        B(0.46, "kb_heave", "kv_kick_l", 0.7, 0.8, vrot=(0, 5, 0)),
        B(0.71, "kb_carry_l", "kv_kick_r", 0.7, 0.8, apos=(0, -3, -1)),
        B(0.86, "kb_launch", "kv_brace", 0.7, 0.75, vpos=(0, 0, 3)),
        B(1.16, "kb_hands_knees", "kv_arch", 0.7, 0.7)),
    "rude_awakening": (
        B(0.11, "kb_hip_l", "kv_stagger", 0.9, 0.8),
        B(0.21, "kb_reach", "kv_reel", 0.6, 0.6),
        B(0.46, "kb_neck_set", "kv_reel", 0.8, 0.45, apos=(0, 0, -2)),
        B(0.73, "kb_neck_drop", "vic_inverted_arch", 0.45, 0.4, apos=(0, 0, 1.5)),
        B(0.87, "kb_neck_drop", "kv_brace", 0.7, 0.7),
        B(1.26, "kb_push_up", "kv_neck", 0.5, 0.8)),
    "three_point_stance": (
        B(0.17, "kb_crowd", "kv_stagger", 0.8, 0.9, apos=(0, -2, 0)),
        B(0.44, "kb_dig", "kv_reel", 0.55, 0.9),
        B(0.55, "kb_dig", "kv_stagger", 0.8, 0.8),
        B(0.65, "kb_sprint_b", "kv_reel", 0.85, 0.7),
        B(0.87, "kb_cock", "kv_stagger", 0.85, 0.6),
        B(1.27, "kb_hands_knees", "kv_prone", 0.6, 0.8)),
    "the_write_off": (
        B(0.14, "kb_glare", "kv_stagger", 0.8, 0.9),
        B(0.28, "kb_dig", "kv_reel", 0.8, 0.9),
        B(0.59, "kb_sprint_b", "kv_stagger", 0.9, 0.8),
        B(0.88, "kb_cock", "kv_reel", 0.85, 0.6),
        B(1.26, "kb_rise", "kv_prone", 0.6, 0.8)),
    "shake_rattle_roll": (
        B(0.10, "kb_hip_l", "kv_stagger", 0.95, 0.8),
        B(0.21, "atk_rude_swivel", "kv_reel", 0.7, 0.7),
        B(0.47, "kb_neck_set", "kv_reel", 0.85, 0.45, apos=(0, 0, -2)),
        B(0.75, "kb_neck_drop", "vic_inverted_arch", 0.45, 0.4, apos=(0, 0, 1.5)),
        B(0.88, "kb_neck_drop", "kv_brace", 0.7, 0.7),
        B(1.17, "kb_rise", "kv_neck", 0.75, 0.8)),
    "shock_stick_slam": (
        B(0.14, "kb_reach", "kv_stagger", 0.7, 0.8),
        B(0.40, "kb_load", "vic_choked", 0.7, 0.8, apos=(0, 0, -2)),
        B(0.53, "kb_drive_up", "kv_kick_l", 0.7, 0.8),
        B(0.77, "kb_wobble", "kv_kick_r", 0.6, 0.85, vrot=(5, 3, 0), vpos=(0, 0, 2)),
        B(0.89, "kb_launch", "kv_brace", 0.75, 0.7, vpos=(0, 1, 3)),
        B(1.16, "kb_glare", "kv_arch", 0.7, 0.75)),
    "smash_powerslam": (
        B(0.14, "kb_gather", "kv_resist", 0.6, 0.4, apos=(0, 0, -2)),
        B(0.40, "kb_heave", "kv_kick_l", 0.8, 0.75),
        B(0.52, "kb_carry_l", "kv_kick_r", 0.8, 0.75),
        B(0.76, "kb_carry_r", "kv_kick_l", 0.8, 0.6, apos=(0, -3, 1)),
        B(0.88, "kb_launch", "kv_brace", 0.6, 0.7, vpos=(0, 0, 3)),
        B(1.16, "kb_push_up", "kv_arch", 0.7, 0.6)),
    "jackknife_powerbomb": _powerbomb(0.66) + (B(1.09, "kb_glare", "kv_arch", 0.6, 0.6),),
    "sycho_powerbomb": _powerbomb(0.67) + (B(1.26, "kb_glare", "kv_arch", 0.7, 0.7),),
    "roman_powerbomb": _powerbomb(0.67) + (B(1.26, "kb_rise", "kv_arch", 0.6, 0.7),),
    "boss_man_slam": (
        B(0.14, "kb_gather", "kv_reel", 0.6, 0.6, apos=(0, 0, -2)),
        B(0.41, "kb_carry_l", "kv_kick_l", 0.85, 0.75),
        B(0.54, "kb_carry_r", "kv_kick_r", 0.85, 0.6),
        B(0.78, "kb_heave", "kv_kick_l", 0.7, 0.55, vpos=(0, 0, 3)),
        B(0.90, "kb_launch", "kv_brace", 0.5, 0.65, vpos=(0, 0, 2)),
        B(1.16, "kb_rise", "kv_arch", 0.6, 0.7)),
    "doomsday_device": (
        B(0.11, "kb_crowd", "kv_stagger", 0.7, 0.9),
        B(0.22, "kb_dig", "kv_reel", 0.8, 0.9),
        B(0.44, "kb_climb", "kv_stagger", 0.85, 0.9),
        B(0.68, "kb_spring", "kv_reel", 0.6, 0.8),
        B(0.90, "kb_cock", "kv_stagger", 0.6, 0.5),
        B(1.27, "kb_rise", "kv_prone", 0.6, 0.8)),
    "anvil_flattener": (
        B(0.11, "kb_gather", "kv_reel", 0.6, 0.5, apos=(0, 0, -2)),
        B(0.21, "kb_load", "kv_resist", 0.6, 0.3, apos=(0, 0, -2)),
        B(0.43, "kb_heave", "kv_kick_l", 0.7, 0.75),
        B(0.55, "kb_carry_l", "kv_kick_r", 0.6, 0.8, vrot=(0, 5, 0)),
        B(0.78, "kb_carry_r", "kv_kick_l", 0.6, 0.7, apos=(0, -3, 0)),
        B(0.89, "kb_launch", "kv_brace", 0.55, 0.7, vpos=(0, 0, 3)),
        B(1.16, "kb_push_up", "kv_arch", 0.7, 0.6)),
    "perfect_plex": (
        B(0.11, "kb_gather", "kv_resist", 0.7, 0.6, apos=(0, 0, -1.5)),
        B(0.33, "kb_load", "kv_resist", 0.75, 0.4, apos=(0, 0, -2.5)),
        B(0.45, "kb_heave", "kv_kick_l", 0.7, 0.25),
        B(0.68, "kb_wobble", "kv_pike_kick", 0.6, 0.5),
        B(1.15, None, "kv_brace", 0.0, 0.5)),
    "asbury_park": (
        B(0.12, "kb_reach", "kv_stagger", 0.6, 0.6),
        B(0.36, "kb_heave", "kv_kick_l", 0.7, 0.5),
        B(0.58, "kb_carry_l", "kv_pike_kick", 0.8, 0.9, vrot=(4, 3, 0)),
        B(0.68, "kb_carry_r", "vic_flail", 0.8, 0.5, vrot=(-4, -3, 0)),
        B(0.90, "kb_heave", "kv_pike_kick", 0.6, 0.6, vpos=(0, 0, 3)),
        B(1.17, "kb_rise", "kv_neck", 0.6, 0.6)),
    "razors_edge": (
        B(0.11, "kb_reach", "kv_resist", 0.7, 0.6),
        B(0.32, "kb_load", "kv_resist", 0.8, 0.4, apos=(0, 0, -2.5)),
        B(0.42, "kb_drive_up", "kv_crux", 0.75, 0.3),
        B(0.65, "kb_wobble", "kv_crux", 0.75, 0.8, vrot=(5, 3, 0)),
        B(0.89, "kb_launch", "kv_brace", 0.8, 0.6, vpos=(0, 0, 3)),
        B(1.09, "kb_glare", "kv_arch", 0.6, 0.6)),
    "demolition_decapitation": (
        B(0.12, "kb_gather", "kv_reel", 0.6, 0.5, apos=(0, 0, -2)),
        B(0.35, "kb_launch", "kv_kick_l", 0.5, 0.7),
        B(0.56, "kb_crowd", "kv_arch", 0.75, 0.7),
        B(0.66, "kb_spring", "kv_curl", 0.75, 0.6),
        B(0.88, "atk_elbow_fly", "kv_arch", 0.6, 0.4),
        B(1.17, "kb_push_up", "kv_curl", 0.6, 0.75)),
    "rocker_dropper": (
        B(0.16, "kb_dig", "kv_resist", 0.85, 0.7),
        B(0.44, "kb_spring", "kv_resist", 0.7, 0.6),
        B(0.56, "kb_spring", "vic_bent", 0.45, 0.6),
        B(0.84, "atk_legdrop_air", "kv_brace", 0.5, 0.4)),
    "avalanche_splash": (
        B(0.09, "kb_glare", "kv_reel", 0.9, 0.6),
        B(0.19, "kb_dig", "kv_stagger", 0.8, 0.5),
        B(0.57, "kb_crowd", "kv_arch", 0.7, 0.8),
        B(0.76, "kb_spring", "kv_curl", 0.7, 0.6),
        B(1.27, "kb_push_up", "kv_arch", 0.6, 0.6)),
    "running_powerslam": (
        B(0.11, "kb_reach", "kv_stagger", 0.6, 0.6),
        B(0.32, "kb_load", "kv_resist", 0.7, 0.4, apos=(0, 0, -2.5)),
        B(0.52, "kb_carry_l", "kv_kick_l", 0.7, 0.85),
        B(0.62, "kb_carry_r", "kv_kick_r", 0.7, 0.85),
        B(1.25, "kb_push_up", "kv_arch", 0.6, 0.6)),
    "scorpion_death_drop": (
        B(0.13, "kb_reach", "kv_stagger", 0.7, 0.7),
        B(0.36, "kb_neck_set", "kv_reel", 0.6, 0.5),
        B(0.46, "kb_crowd", "vic_inverted_arch", 0.25, 0.4),
        B(0.68, "kb_neck_drop", "vic_inverted_arch", 0.5, 0.4),
        B(1.25, "kb_rise", "kv_neck", 0.6, 0.8)),
    "samoan_drop": (
        B(0.14, "kb_reach", "kv_stagger", 0.35, 0.4),
        B(0.37, "kb_load", "kv_resist", 0.8, 0.5, apos=(0, 0, -2.5)),
        B(0.46, "kb_heave", "kv_kick_l", 0.5, 0.7),
        B(0.69, "kb_spring", "kv_kick_r", 0.45, 0.7),
        B(1.26, "kb_rise", "kv_arch", 0.6, 0.7)),
    "tombstone_piledriver": (
        B(0.12, "kb_reach", "kv_stagger", 0.75, 0.9),
        B(0.33, "kb_heave", "kv_kick_l", 0.6, 0.6),
        B(0.52, "kb_carry_l", "kv_kick_r", 0.6, 0.5),
        B(0.72, "kb_carry_r", "kv_pike_kick", 0.95, 0.9, apos=(5, -3, -2.5), arot=(-3, 3), vpos=(5, -3, -2.5), vrot=(4, 3, 0)),
        B(0.92, "kb_heave", "kv_pike_kick", 0.4, 0.4, vpos=(0, 0, 2)),
        B(1.24, None, "kv_neck", 0.0, 0.5)),
    "snake_ddt": (
        B(0.14, "kb_glare", "kv_stagger", 0.4, 0.45),
        B(0.42, "kb_crowd", "kv_resist", 0.45, 0.8),
        B(0.68, "kb_load", "kv_resist", 0.6, 0.5),
        B(1.26, "kb_rise", "kv_prone", 0.6, 0.5)),
    # the moves that are not finishers
    "vertical_suplex": (
        B(0.09, "kb_gather", "kv_resist", 0.5, 0.5),
        B(0.31, "kb_load", "kv_resist", 0.7, 0.4, apos=(0, 0, -2.5)),
        B(0.58, "kb_wobble", "kv_pike_kick", 0.6, 0.8, vrot=(4, 3, 0)),
        B(1.08, "kv_arch", None, 0.4, 0.0),
        B(1.24, "kv_curl", "kv_arch", 0.6, 0.5)),
    "ddt": (
        B(0.18, "kb_gather", "kv_resist", 0.4, 0.8),
        B(0.54, "kb_load", "kv_resist", 0.5, 0.5),
        B(0.86, None, "kv_brace", 0.0, 0.4),
        B(1.24, None, "kv_prone", 0.0, 0.4)),
    "powerbomb": _powerbomb(0.66) + (B(1.24, "kb_glare", "kv_arch", 0.6, 0.7),),
    "piledriver": (
        B(0.12, "kb_reach", "kv_resist", 0.6, 0.6),
        B(0.35, "kb_load", "kv_resist", 0.7, 0.4, apos=(0, 0, -2.5)),
        B(0.47, "kb_heave", "kv_kick_l", 0.6, 0.5),
        B(0.69, "kb_carry_l", "kv_pike_kick", 0.9, 0.9, apos=(-4, -3, -2), arot=(-3, -2), vpos=(-4, -3, -2), vrot=(4, 3, 0)),
        B(0.90, "kb_heave", "kv_pike_kick", 0.4, 0.5, vpos=(0, 0, 2)),
        B(1.16, None, "kv_neck", 0.0, 0.5)),
    "german_suplex": (
        B(0.11, "kb_gather", "kv_reel", 0.4, 0.7),
        B(0.35, "kb_load", "kv_resist", 0.7, 0.2, apos=(0, 0, -2.5)),
        B(0.48, "kb_heave", "kv_kick_l", 0.6, 0.7),
        B(0.74, None, "kv_flung", 0.0, 0.6),
        B(0.88, None, "kv_brace", 0.0, 0.5),
        B(1.15, None, "kv_curl", 0.0, 0.5)),
    "backbreaker": (
        B(0.11, "kb_reach", "kv_stagger", 0.5, 0.6),
        B(0.34, "kb_load", "kv_resist", 0.7, 0.4, apos=(0, 0, -2.5)),
        B(0.46, "kb_heave", "kv_kick_l", 0.6, 0.7),
        B(0.72, "kb_carry_l", "kv_kick_r", 0.6, 0.7),
        B(0.86, "kb_heave", "kv_brace", 0.4, 0.6, vpos=(0, 0, 3)),
        B(1.16, None, "kv_arch", 0.0, 0.8)),
    "hip_toss": (
        B(0.14, "kb_reach", "kv_stagger", 0.4, 0.6),
        B(0.45, "kb_load", "kv_kick_l", 0.4, 0.6),
        B(0.81, "kb_launch", "kv_flung", 0.5, 0.6),
        B(1.14, "kb_glare", "kv_arch", 0.6, 0.6)),
    "snapmare": (
        B(0.23, "kb_load", "kv_resist", 0.6, 0.5),
        B(0.73, "kb_load", "kv_curl", 0.3, 0.5)),
    "spinebuster": (
        B(0.12, "kb_gather", "kv_reel", 0.6, 0.6, apos=(0, 0, -2)),
        B(0.43, "kb_carry_l", "kv_kick_l", 0.6, 0.7),
        B(0.81, "kb_launch", "kv_brace", 0.5, 0.7, vpos=(0, 0, 3)),
        B(1.14, None, "kv_arch", 0.0, 0.7)),
    "chokeslam": (
        B(0.12, "kb_reach", "vic_choked", 0.5, 0.7),
        B(0.37, "kb_load", "vic_choked", 0.5, 0.7, apos=(0, 0, -2)),
        B(0.50, "kb_drive_up", "kv_kick_l", 0.6, 0.8),
        B(0.75, "kb_wobble", "kv_kick_r", 0.5, 0.8, vrot=(5, 3, 0)),
        B(0.88, "kb_launch", "kv_brace", 0.7, 0.7, vpos=(0, 0, 3)),
        B(1.24, "kb_glare", "kv_arch", 0.6, 0.7)),
    "eye_rake": (
        B(0.20, "kb_glare", "kv_reel", 0.5, 0.6),
        B(0.40, "kb_crowd", "vic_face_back", 0.3, 0.4),
        B(0.80, "atk_rake_pull", "vic_face_back", 0.3, 0.4),
        B(1.22, "kb_glare", "vic_blinded_grope", 0.5, 0.6),
        B(1.67, "kb_crowd", "vic_blinded_grope", 0.35, 0.8),
        B(1.89, "kb_glare", "kv_stagger", 0.4, 0.35)),
    # WRC41: the men who were left lying or standing still
    "earthquake_splash": (
        B(0.09, "kb_glare", "kv_reel", 0.6, 0.7),
        B(1.08, None, "kv_curl", 0.0, 0.45),
        B(1.25, "kb_push_up", "kv_hurt", 0.5, 0.8)),
    "vader_bomb": (
        B(1.08, None, "kv_curl", 0.0, 0.45),
        B(1.25, "kb_push_up", "kv_hurt", 0.5, 0.8)),
    "macho_elbow_drop": (
        B(1.08, None, "kv_curl", 0.0, 0.45),
        B(1.25, "kb_push_up", "kv_hurt", 0.5, 0.8)),
    "atomic_leg_drop": (
        B(0.09, "kb_glare", "kv_reel", 0.5, 0.6),
        B(0.28, None, "kv_flung", 0.0, 0.4),
        B(1.08, None, "kv_curl", 0.0, 0.45),
        B(1.25, "kb_rise", "kv_hurt", 0.5, 0.8)),
    "gorilla_press": (
        B(1.08, None, "kv_curl", 0.0, 0.45),
        B(1.25, "kb_push_up", "kv_hurt", 0.5, 0.8)),
    "sweet_chin_music": (
        B(0.62, None, "kv_reel", 0.0, 0.5),
        B(0.78, None, "kv_stagger", 0.0, 0.7),
        B(1.27, "kb_glare", "kv_neck", 0.4, 0.7)),
    "chokehold": (
        B(0.11, "kb_reach", "kv_resist", 0.4, 0.25),
        B(0.32, "kb_choke_dn", "kv_choke_l", 0.7, 0.8),
        B(0.51, "kb_choke_up", "kv_choke_r", 0.7, 0.8),
        B(0.70, "kb_choke_dn", "kv_choke_l", 0.7, 0.7),
        B(0.90, "kb_choke_up", "kv_choke_r", 0.6, 0.5)),
    "body_slam": (
        B(0.09, "kb_reach", "kv_reel", 0.4, 0.5),
        B(0.65, "kb_carry_l", "kv_kick_l", 0.5, 0.7),
        B(0.88, "kb_heave", "kv_brace", 0.4, 0.6, vpos=(0, 0, 3)),
        B(1.07, None, "kv_curl", 0.0, 0.4),
        B(1.23, "kb_glare", "kv_hurt", 0.4, 0.8)),
    "snap_suplex": (
        B(0.15, "kb_gather", "kv_resist", 0.5, 0.5),
        B(0.48, "kb_heave", "kv_kick_l", 0.4, 0.4),
        B(0.83, None, "kv_flung", 0.0, 0.35),
        B(1.14, "kv_curl", "kv_arch", 0.6, 0.7)),
    "back_drop": (
        B(0.15, "kb_glare", None, 0.5, 0.0),
        B(0.43, None, "kv_kick_l", 0.0, 0.5),
        B(0.66, "kb_launch", "kv_flung", 0.15, 0.5),
        B(0.88, "kb_crowd", "kv_flung", 0.4, 0.7),
        B(1.14, "kb_glare", "kv_arch", 0.6, 0.8)),
    "belly_to_belly": (
        B(0.13, "kb_reach", "kv_reel", 0.6, 0.6),
        B(0.39, "kb_load", "kv_kick_l", 0.2, 0.25, apos=(0, 0, -2)),
        B(0.65, None, "kv_kick_r", 0.0, 0.7),
        B(0.89, None, "kv_flung", 0.0, 0.25),
        B(1.15, "kv_curl", "kv_arch", 0.6, 0.7)),
    "headbutt": (
        B(0.28, "kb_reach", "kv_stagger", 0.4, 0.5),
        B(0.78, "atk_butt_back", "kv_reel", 0.35, 0.3),
        B(1.20, "kb_glare", "kv_reel", 0.5, 0.5),
        B(1.60, "kb_glare", "kv_reel", 0.6, 0.7),
        B(1.80, "kb_crowd", "kv_stagger", 0.3, 0.7)),
    "knee_lift": (
        B(0.25, "kb_gather", "kv_resist", 0.4, 0.5),
        B(0.75, "kb_dig", "kv_stagger", 0.25, 0.4),
        B(1.18, "kb_glare", "vic_knee_sell", 0.4, 0.4),
        B(1.57, "kb_glare", "kv_curl", 0.6, 0.3),
        B(1.79, "kb_crowd", "kv_stagger", 0.3, 0.7)),
    "clubbing_forearm": (
        B(0.28, "kb_cock", "kv_stagger", 0.3, 0.5),
        B(0.78, "atk_club_up", "kv_resist", 0.3, 0.4),
        B(1.20, "kb_glare", "kv_curl", 0.5, 0.35),
        B(1.60, "kb_glare", "kv_resist", 0.6, 0.6),
        B(1.80, "kb_crowd", "kv_stagger", 0.3, 0.7)),
    "european_uppercut": (
        B(0.28, "kb_glare", "kv_stagger", 0.5, 0.6),
        B(0.78, "atk_upper_load", "kv_reel", 0.35, 0.3),
        B(1.18, "kb_crowd", "kv_reel", 0.3, 0.5),
        B(1.57, "kb_glare", "kv_reel", 0.6, 0.7),
        B(1.79, "kb_crowd", "kv_stagger", 0.3, 0.7)),
    "atomic_drop": (
        B(0.14, "kb_gather", "kv_reel", 0.4, 0.6),
        B(0.40, "kb_load", "kv_resist", 0.6, 0.3, apos=(0, 0, -2)),
        B(0.52, "kb_heave", "kv_kick_l", 0.6, 0.6),
        B(0.82, "kb_heave", "kv_flung", 0.4, 0.5, vpos=(0, 0, 3)),
        B(1.17, "kb_rise", "kv_reel", 0.3, 0.4),
        B(1.49, "kb_rise", "kv_reel", 0.5, 0.6),
        B(1.64, "kb_glare", "kv_stagger", 0.5, 0.4)),
    "swinging_neckbreaker": (
        B(0.16, "kb_gather", "kv_resist", 0.2, 0.8),
        B(0.50, "kb_neck_set", "kv_reel", 0.35, 0.4),
        B(0.84, "kb_neck_drop", "kv_brace", 0.6, 0.5),
        B(1.15, None, "kv_neck", 0.0, 0.7)),
    "russian_leg_sweep": (
        B(0.21, "kb_glare", "kv_reel", 0.4, 0.7),
        B(0.56, None, "kv_flung", 0.0, 0.4),
        B(0.85, None, "kv_brace", 0.0, 0.5),
        B(1.15, "kv_curl", "kv_arch", 0.6, 0.7)),
    "headlock_takedown": (
        B(0.18, "kb_glare", "kv_resist", 0.4, 0.7),
        B(0.52, "kb_load", "kv_kick_l", 0.4, 0.4),
        B(0.84, None, "kv_flung", 0.0, 0.5),
        B(1.14, None, "kv_arch", 0.0, 0.7)),
    "full_nelson_slam": (
        B(0.12, "kb_reach", "kv_reel", 0.5, 0.6),
        B(0.55, "kb_load", "kv_kick_l", 0.5, 0.5, apos=(0, 0, -2)),
        B(0.89, "kb_launch", "kv_brace", 0.4, 0.6, vpos=(0, 0, 2)),
        B(1.16, "kb_glare", "kv_arch", 0.6, 0.8)),
    "superplex": (
        B(0.18, "kb_load", "kv_resist", 0.5, 0.3),
        B(0.33, "kb_climb", "kv_reel", 0.4, 0.3),
        B(0.60, None, "kv_pike_kick", 0.0, 0.3),
        B(1.11, "kv_curl", "kv_arch", 0.7, 0.8)),
    "running_bulldog": (
        B(0.18, "kb_dig", "kv_stagger", 0.3, 0.3),
        B(0.54, "kb_sprint_b", "kv_resist", 0.6, 0.6),
        B(0.86, None, "kv_brace", 0.0, 0.5),
        B(1.14, None, "kv_prone", 0.0, 0.5)),
    "sidewalk_slam": (
        B(0.14, "kb_gather", "kv_reel", 0.5, 0.6, apos=(0, 0, -2)),
        B(0.40, "kb_carry_l", "kv_kick_l", 0.7, 0.7),
        B(0.53, "kb_carry_r", "kv_kick_r", 0.7, 0.6),
        B(0.83, "kb_heave", "kv_brace", 0.4, 0.6, vpos=(0, 0, 3)),
        B(1.16, "kb_rise", "kv_arch", 0.6, 0.7)),
    "scoop_powerslam": (
        B(0.14, "kb_gather", "kv_reel", 0.5, 0.6, apos=(0, 0, -2)),
        B(0.40, "kb_heave", "kv_kick_l", 0.6, 0.7),
        B(0.52, "kb_carry_l", "kv_kick_r", 0.6, 0.6),
        B(0.82, "kb_launch", "kv_brace", 0.5, 0.6, vpos=(0, 0, 3)),
        B(1.16, "kb_push_up", "kv_arch", 0.6, 0.6)),
}
# The second pass: a pose for every wait still over a quarter of a second, lighter than the first ones.
MORE = {
    "body_slam": (B(0.28, "kb_load", "kv_resist", 0.4, 0.3),),
    "vertical_suplex": (B(0.80, "kb_heave", "kv_brace", 0.3, 0.4),),
    "powerbomb": (B(1.08, "kb_pant^", "kv_jolt", 0.4, 0.4),),
    "piledriver": (
        B(1.08, "kb_pant^", "kv_neck", 0.3, 0.25),
        B(1.24, "kb_pant^", "kv_arch", 0.3, 0.4),),
    "snapmare": (
        B(0.60, None, "kv_kick_l", 0.0, 0.4),
        B(0.86, "kb_pant^", "kv_brace", 0.3, 0.35),
        B(1.13, "kb_glare^", "kv_neck^", 0.4, 0.4),),
    "arm_drag": (
        B(0.14, "kb_reach", "kv_reel", 0.5, 0.5),
        B(0.45, "kb_load", "kv_kick_l", 0.35, 0.5),
        B(0.81, "kb_launch^", "kv_brace", 0.35, 0.5),),
    "spinebuster": (
        B(0.33, "kb_heave", "kv_kick_r", 0.5, 0.5),
        B(0.53, "kb_carry_r", "kv_kick_r", 0.5, 0.5),
        B(0.72, "kb_heave", "kv_kick_l", 0.4, 0.5),
        B(0.90, "kb_launch^", "kv_brace", 0.3, 0.35),),
    "atomic_leg_drop": (
        B(0.47, "kb_sprint_b", "kv_hurt", 0.5, 0.5),
        B(0.63, "kb_dig", "kv_curl", 0.35, 0.35),
        B(0.77, "kb_spring", "kv_hurt", 0.35, 0.4),
        B(0.92, "kb_launch^", "kv_brace", 0.25, 0.3),),
    "tombstone_piledriver": (B(1.07, "kb_pant^", "kv_pike_kick", 0.35, 0.3),),
    "macho_elbow_drop": (
        B(0.07, "kb_gather", "kv_reel", 0.4, 0.5),
        B(0.22, "kb_heave", "kv_kick_l", 0.5, 0.6),
        B(0.37, "kb_glare", "kv_hurt", 0.4, 0.5),
        B(0.76, "kb_spring^", "kv_curl", 0.3, 0.4),
        B(0.92, "kb_launch^", "kv_brace", 0.25, 0.3),),
    "gorilla_press": (
        B(0.07, "kb_glare^", "kv_reel", 0.4, 0.5),
        B(0.21, "kb_load", "kv_resist", 0.5, 0.35),
        B(0.55, "kb_launch", "kv_brace", 0.4, 0.5),
        B(0.69, "kb_dig", "kv_hurt", 0.4, 0.5),
        B(0.82, "kb_spring", "kv_curl", 0.3, 0.4),
        B(0.94, "kb_launch^", "kv_brace", 0.25, 0.3),),
    "sweet_chin_music": (
        B(0.10, "kb_crowd^", "kv_stagger", 0.35, 0.5),
        B(0.29, "kb_glare^", "kv_reel", 0.4, 0.5),
        B(0.46, "kb_crowd^", "kv_reel", 0.35, 0.5),
        B(0.93, "kb_cock^", "kv_reel", 0.35, 0.35),
        B(1.09, "kb_pant^", "kv_brace", 0.4, 0.4),),
    "eye_rake": (
        B(1.11, "kb_crowd^", "kv_stagger^", 0.3, 0.25),
        B(1.33, "kb_glare^", "kv_stagger^", 0.35, 0.3),
        B(1.56, "kb_crowd^", "kv_reel^", 0.3, 0.3),
        B(1.78, "kb_glare^", "kv_stagger^", 0.35, 0.35),),
    "chokehold": (B(1.23, "kb_glare^", "kv_stagger", 0.4, 0.5),),
    "scorpion_death_drop": (
        B(0.90, "kb_pant^", "kv_brace", 0.25, 0.4),
        B(1.08, "kv_curl", "kv_jolt", 0.35, 0.4),),
    "vader_bomb": (
        B(0.07, "kb_gather", "kv_reel", 0.4, 0.5),
        B(0.21, "kb_heave", "kv_kick_l", 0.5, 0.6),
        B(0.36, "kb_glare", "kv_hurt", 0.4, 0.5),
        B(0.51, "kb_crowd^", "kv_curl", 0.35, 0.4),
        B(0.77, "kb_spring^", "kv_curl", 0.3, 0.4),
        B(0.92, "kb_launch^", "kv_brace", 0.25, 0.3),),
    "razors_edge": (B(1.26, "kb_pant^", "kv_curl", 0.5, 0.5),),
    "jackknife_powerbomb": (B(1.26, "kb_pant^", "kv_curl", 0.5, 0.5),),
    "perfect_plex": (
        B(0.90, None, "kv_brace", 0.0, 0.35),
        B(1.08, None, "kv_jolt", 0.0, 0.3),
        B(1.23, None, "kv_curl", 0.0, 0.3),),
    "snake_ddt": (
        B(0.90, "kb_pant^", "kv_brace", 0.25, 0.35),
        B(1.09, "kv_curl", "kv_prone", 0.35, 0.5),),
    "rude_awakening": (B(1.09, "kv_curl", "kv_jolt", 0.35, 0.4),),
    "running_powerslam": (
        B(0.79, "kb_spring^", "kv_kick_l", 0.3, 0.4),
        B(0.93, "kb_launch^", "kv_brace", 0.25, 0.35),
        B(1.08, "kb_push_up", "kv_jolt", 0.35, 0.4),),
    "asbury_park": (
        B(1.08, "kb_pant^", "kv_pike_kick", 0.35, 0.3),
        B(1.25, "kb_glare^", "kv_arch", 0.4, 0.5),),
    "avalanche_splash": (
        B(0.37, "kb_heave", "kv_kick_l", 0.4, 0.5),
        B(0.92, "kb_launch^", "kv_brace", 0.25, 0.3),
        B(1.09, "kb_push_up", "kv_jolt", 0.4, 0.4),),
    "earthquake_splash": (
        B(0.25, "kb_glare", "kv_hurt", 0.4, 0.5),
        B(0.38, "kb_crowd^", "kv_curl", 0.4, 0.4),
        B(0.50, "kb_glare^", "kv_hurt", 0.4, 0.4),
        B(0.63, "kb_dig", "kv_curl", 0.4, 0.4),
        B(0.77, "kb_spring", "kv_hurt", 0.35, 0.4),
        B(0.92, "kb_launch^", "kv_brace", 0.25, 0.3),),
    "sycho_powerbomb": (B(1.09, "kb_pant^", "kv_jolt", 0.5, 0.4),),
    "boss_man_slam": (
        B(1.08, "kb_pant^", "kv_jolt", 0.4, 0.4),
        B(1.24, "kb_glare", "kv_curl", 0.4, 0.5),),
    "doomsday_device": (B(1.09, "kb_pant^", "kv_brace", 0.35, 0.4),),
    "lod_powerslam": (
        B(0.63, "kb_carry_r", "kv_kick_l", 0.5, 0.5),
        B(0.79, "kb_heave", "kv_kick_l", 0.5, 0.6),
        B(1.08, "kb_pant^", "kv_jolt", 0.5, 0.4),
        B(1.24, "kb_glare", "kv_curl", 0.4, 0.5),),
    "demolition_decapitation": (
        B(1.08, "kb_push_up", "kv_jolt", 0.3, 0.4),
        B(1.25, "kb_rise", "kv_hurt", 0.4, 0.5),),
    "smash_powerslam": (
        B(1.08, "kb_push_up", "kv_jolt", 0.35, 0.4),
        B(1.24, "kb_rise", "kv_curl", 0.4, 0.5),),
    "anvil_flattener": (
        B(1.08, "kb_push_up", "kv_jolt", 0.35, 0.4),
        B(1.24, "kb_rise", "kv_curl", 0.4, 0.5),),
    "the_write_off": (
        B(0.50, "kb_dig", "kv_reel", 0.5, 0.5),
        B(0.67, "kb_dig", "kv_reel", 0.5, 0.5),
        B(1.09, "kb_pant^", "kv_brace", 0.35, 0.4),),
    "rocker_dropper": (
        B(0.08, "kb_glare^", "kv_resist", 0.25, 0.25),
        B(0.24, "kb_sprint_b", "kv_resist", 0.4, 0.3),
        B(0.76, "kb_launch^", "kv_resist", 0.25, 0.3),
        B(0.92, "kb_launch^", "kv_brace", 0.25, 0.3),
        B(1.09, "kb_pant^", "kv_prone", 0.35, 0.5),
        B(1.26, "kb_rise", "kv_prone_b", 0.4, 0.5),),
    "three_point_stance": (
        B(0.08, "kb_glare^", "kv_reel", 0.5, 0.6),
        B(0.25, "kb_gather", "kv_reel", 0.5, 0.6),
        B(1.09, "kb_pant^", "kv_brace", 0.4, 0.4),),
    "shake_rattle_roll": (
        B(0.40, "kb_hip_l^", "kv_reel", 0.35, 0.4),
        B(0.55, "kb_neck_set^", "kv_reel", 0.4, 0.3),
        B(1.08, "kv_curl", "kv_jolt", 0.35, 0.4),
        B(1.25, "kb_glare", "kv_curl", 0.4, 0.5),),
    "shock_stick_slam": (
        B(1.08, "kb_pant^", "kv_jolt", 0.5, 0.4),
        B(1.24, "kb_crowd^", "kv_curl", 0.4, 0.5),),
    "samoan_drop": (
        B(0.07, "kb_crowd^", "kv_reel", 0.4, 0.5),
        B(0.21, "kb_gather", "kv_resist", 0.5, 0.4),
        B(0.91, "kv_flung", "kv_brace", 0.25, 0.4),
        B(1.09, "kv_curl", "kv_jolt", 0.35, 0.4),),
    "roman_powerbomb": (B(1.09, "kb_pant^", "kv_jolt", 0.5, 0.4),),
    "headbutt": (
        B(0.14, "kb_glare", "kv_reel", 0.4, 0.4),
        B(0.41, "kb_crowd^", "kv_reel", 0.3, 0.4),),
    "clubbing_forearm": (
        B(0.14, "kb_glare", "kv_reel", 0.4, 0.4),
        B(0.41, "kb_crowd^", "kv_resist", 0.3, 0.3),),
    "european_uppercut": (
        B(0.14, "kb_reach", "kv_reel", 0.35, 0.4),
        B(0.41, "kb_cock^", "kv_reel", 0.35, 0.4),),
    "russian_leg_sweep": (
        B(0.11, "kb_reach", "kv_stagger", 0.4, 0.4),
        B(0.31, "kb_neck_set^", "kv_stagger", 0.35, 0.35),),
    "full_nelson_slam": (B(0.33, "kb_gather", "kv_resist", 0.4, 0.4),),
    "hair_pull_mat_slam": (
        B(0.17, "kb_reach", "kv_reel", 0.5, 0.5),
        B(1.17, "kb_pant^", "kv_prone", 0.5, 0.6),),
    "superplex": (
        B(0.46, "kb_climb^", "kv_reel^", 0.35, 0.3),
        B(0.83, None, "kv_pike_kick", 0.0, 0.35),
        B(1.05, "kv_jolt", "kv_jolt", 0.3, 0.35),
        B(1.17, "kv_arch", "kv_curl", 0.4, 0.4),),
}
BEATS = {k: tuple(sorted(BEATS.get(k, ()) + MORE.get(k, ()), key=lambda b: b.p)) for k in {**BEATS, **MORE}}
