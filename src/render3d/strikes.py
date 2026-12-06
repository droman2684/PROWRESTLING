"""Biomechanical strike façade for live 3D wrestlers (render3d.live_rig).

Delegates all standing punches, kicks, wrestling strikes, ground stomps, and matched
opponent hit reactions to the data-driven `render3d.strike_library` (18 moves total)
while preserving backward-compatible helper signatures for existing callers & tests.
"""
from __future__ import annotations

import math
from typing import Optional

import numpy as np

from render3d.alive import UPPER, _pitch_about
from render3d.strike_library import (
    FOUNDATIONAL_ORDER,
    FULL_LIBRARY_ORDER,
    STRIKE_LIBRARY,
    StrikeDef,
    evaluate_hit_reaction,
    evaluate_strike,
    get_strike,
)

# Legacy duration constants preserved for prototype/test compatibility
PUNCH_DUR = (0.25, 0.28, 0.34)
PUNCH_DUR_SCALE = (
    STRIKE_LIBRARY["jab"].duration_s / PUNCH_DUR[0],
    STRIKE_LIBRARY["straight_punch"].duration_s / PUNCH_DUR[1],
    STRIKE_LIBRARY["right_hook"].duration_s / PUNCH_DUR[2],
)
KICK_DUR = 0.38
KICK_DUR_SCALE = STRIKE_LIBRARY["front_kick"].duration_s / KICK_DUR
STOMP_DUR_SCALE = STRIKE_LIBRARY["standing_stomp"].duration_s / 0.32
SPIN_DUR_SCALE = 2.0
ROUNDHOUSE_AFTER_PUNCH = 0.85
FIST_IN = 3.2


def punch_dur(step: int, running: bool = False, move_id: Optional[str] = None) -> float:
    if move_id and move_id in STRIKE_LIBRARY:
        return STRIKE_LIBRARY[move_id].duration_s
    step = max(0, min(2, int(step)))
    if running:
        return 0.42
    default_ids = ("jab", "straight_punch", "right_hook")
    return STRIKE_LIBRARY[default_ids[step]].duration_s


def kick_dur(move_id: Optional[str] = None) -> float:
    if move_id and move_id in STRIKE_LIBRARY:
        return STRIKE_LIBRARY[move_id].duration_s
    return STRIKE_LIBRARY["front_kick"].duration_s


def move_dur(move_id: str, landed: bool = True) -> float:
    sdef = get_strike(move_id)
    return sdef.duration_s if landed else sdef.whiff_duration_s


# Per-legend wrestling personality strike kits (deterministic variety by strike count)
_HEAVY_PUNCH_KIT = {
    "hogan": ("right_hook", "overhead_club", "forearm_smash"),
    "warrior": ("overhead_club", "forearm_smash", "right_hook"),
    "bret": ("forearm_smash", "uppercut", "left_hook"),
    "owen": ("forearm_smash", "backhand_chop", "left_hook"),
    "perfect": ("backhand_chop", "right_hook", "forearm_smash"),
    "dibiase": ("forearm_smash", "right_hook", "open_hand_slap"),
    "hbk": ("backhand_chop", "forearm_smash", "right_hook"),
    "macho": ("overhead_club", "forearm_smash", "right_hook"),
    "undertaker": ("uppercut", "right_hook", "overhead_club"),
    "vader": ("overhead_club", "right_hook", "forearm_smash"),
    "bossman": ("right_hook", "uppercut", "overhead_club"),
    "bundy": ("overhead_club", "forearm_smash", "right_hook"),
    "bambam": ("overhead_club", "right_hook", "forearm_smash"),
    "jannetty": ("backhand_chop", "left_hook", "forearm_smash"),
    "tito": ("forearm_smash", "backhand_chop", "right_hook"),
    "duggan": ("right_hook", "overhead_club", "forearm_smash"),
    "honky": ("left_hook", "open_hand_slap", "right_hook"),
    "hawk": ("forearm_smash", "overhead_club", "right_hook"),
    "animal": ("overhead_club", "right_hook", "forearm_smash"),
    "ax": ("overhead_club", "forearm_smash", "right_hook"),
    "smash": ("forearm_smash", "right_hook", "overhead_club"),
    "rude": ("uppercut", "forearm_smash", "right_hook"),
    "mountie": ("overhead_club", "open_hand_slap", "right_hook"),
    "razor": ("right_hook", "backhand_chop", "forearm_smash"),
    "danroman": ("right_hook", "forearm_smash", "overhead_club"),
    "brutus": ("backhand_chop", "right_hook", "uppercut"),
    "anvil": ("overhead_club", "forearm_smash", "right_hook"),
    "irs": ("forearm_smash", "open_hand_slap", "right_hook"),
}

_KICK_KIT = {
    "hogan": ("big_boot", "front_kick", "low_kick"),
    "warrior": ("big_boot", "front_kick", "side_kick"),
    "bret": ("front_kick", "low_kick", "side_kick"),
    "owen": ("superkick", "side_kick", "low_kick"),
    "perfect": ("superkick", "front_kick", "low_kick"),
    "dibiase": ("low_kick", "front_kick", "side_kick"),
    "hbk": ("superkick", "side_kick", "front_kick"),
    "macho": ("front_kick", "side_kick", "low_kick"),
    "undertaker": ("big_boot", "front_kick", "side_kick"),
    "vader": ("big_boot", "front_kick", "low_kick"),
    "bossman": ("big_boot", "front_kick", "low_kick"),
    "bundy": ("big_boot", "front_kick", "low_kick"),
    "bambam": ("big_boot", "side_kick", "front_kick"),
    "jannetty": ("superkick", "roundhouse_kick", "front_kick"),
    "tito": ("front_kick", "roundhouse_kick", "low_kick"),
    "duggan": ("big_boot", "front_kick", "low_kick"),
    "honky": ("front_kick", "low_kick", "side_kick"),
    "hawk": ("big_boot", "side_kick", "front_kick"),
    "animal": ("big_boot", "front_kick", "low_kick"),
    "ax": ("big_boot", "front_kick", "low_kick"),
    "smash": ("big_boot", "front_kick", "side_kick"),
    "rude": ("side_kick", "front_kick", "low_kick"),
    "mountie": ("low_kick", "front_kick", "side_kick"),
    "razor": ("front_kick", "low_kick", "side_kick"),
    "danroman": ("front_kick", "low_kick", "side_kick"),
    "brutus": ("front_kick", "side_kick", "low_kick"),
    "anvil": ("big_boot", "front_kick", "low_kick"),
    "irs": ("low_kick", "front_kick", "side_kick"),
}


def select_punch_move(step: int, style: str = "head", legend: str = "", strike_n: int = 0,
                      direction: str = "neutral", running: bool = False) -> str:
    """Choose a specific biomechanical StrikeDef id for a standing or running upper-body strike."""
    if running:
        if direction == "away":
            return "flying_forearm"
        return "flying_forearm" if (str(legend) in ("owen", "bret") and int(strike_n) % 2 == 1) else "running_lariat"
    step = max(0, min(2, int(step)))
    if style == "uppercut":
        return "uppercut"
    if style == "body":
        return "body_punch"
    if style in STRIKE_LIBRARY:
        return style
    if direction in ("toward", "away", "side"):
        from movesets import resolve_directional_strike
        mv = resolve_directional_strike("A", direction, str(legend or ""), running=False)
        if mv in STRIKE_LIBRARY:
            return mv
    if step == 0:
        if legend:
            from movesets import STANDING_STRIKES, wrestler_archetype
            lid_l = str(legend).lower()
            arch = wrestler_archetype(lid_l)
            # Signature press-#1 strike identity so every archetype feels distinct on the very first punch!
            if lid_l in ("flair", "rude", "jake"):
                return "backhand_chop"
            if lid_l in ("vader", "bundy", "undertaker", "bambam", "bossman", "earthquake", "andre", "yokozuna"):
                return "overhead_club" if (int(strike_n) % 2 == 0) else "forearm_smash"
            mv0 = STANDING_STRIKES.get(arch, {}).get("A", {}).get("neutral", "jab")
            if mv0 in STRIKE_LIBRARY:
                return mv0
        return "jab"
    if step == 1:
        if legend:
            from movesets import wrestler_archetype
            lid_l = str(legend).lower()
            arch = wrestler_archetype(lid_l)
            if arch == "dirty_heel":
                return "backhand_chop" if (int(strike_n) % 2 == 0) else "open_hand_slap"
            if arch == "brawler":
                return "forearm_smash" if (int(strike_n) % 2 == 0) else "left_hook"
            if arch == "powerhouse":
                return "forearm_smash"
            if arch == "showstopper":
                return "backhand_chop" if (int(strike_n) % 2 == 0) else "open_hand_slap"
            if arch == "technician":
                return "uppercut" if (int(strike_n) % 2 == 0) else "backhand_chop"
        return "straight_punch"
    kit = _HEAVY_PUNCH_KIT.get(str(legend), ("right_hook", "forearm_smash", "left_hook"))
    return kit[int(strike_n) % len(kit)]


def select_kick_move(roundhouse: bool = False, legend: str = "", dist_in: float = 40.0,
                     strike_n: int = 0, forced: str = "", direction: str = "neutral",
                     running: bool = False) -> str:
    """Choose a specific biomechanical StrikeDef id for a standing or running lower-body strike."""
    if forced and forced in STRIKE_LIBRARY:
        return forced
    if running:
        if direction == "toward" or str(legend) in ("hogan", "warrior", "undertaker", "vader", "bossman", "bundy", "bambam", "duggan", "hawk", "animal", "ax", "smash"):
            return "running_big_boot" if direction != "away" else "dropkick"
        return "dropkick"
    if dist_in < 20.0:
        return "knee_lift"
    if direction in ("toward", "away", "side"):
        from movesets import resolve_directional_strike
        mv = resolve_directional_strike("B", direction, str(legend or ""), running=False)
        if mv in STRIKE_LIBRARY:
            return mv
    if roundhouse:
        return "roundhouse_kick" if (int(strike_n) % 2 == 0) else "side_kick"
    kit = _KICK_KIT.get(str(legend), ("front_kick", "low_kick", "side_kick"))
    return kit[int(strike_n) % len(kit)]


def strike_pose(
    move_id: str,
    base: dict,
    base_feet: dict,
    u: float,
    target_fig=None,
    whiff: float = 0.0,
    legs=None,
    support_fig=None,
    rig_height: float = 74.0,
    mirror_x: bool = False,
):
    """Evaluate any library strike. Returns `(joints, hands, feet, StrikeDef)`."""
    sdef = get_strike(move_id)
    j, hands, feet = evaluate_strike(
        sdef,
        base=base,
        base_feet=base_feet,
        u=u,
        target_fig=target_fig,
        legs=legs,
        rig_height=rig_height,
        whiff=whiff,
        support_fig=support_fig,
        mirror_x=mirror_x,
    )
    return j, hands, feet, sdef


def _fallback_feet(base: dict) -> dict:
    return {
        "L": (np.asarray(base["anL"], float), np.asarray(base["toL"], float)),
        "R": (np.asarray(base["anR"], float), np.asarray(base["toR"], float)),
    }


def punch(base: dict, step: int, u: float, target_fig=None, whiff: float = 0.0,
          style: str = "head", base_feet: dict | None = None, rig_height: float = 74.0):
    """Backward-compatible punch entry point returning `(joints, hands)`."""
    move_id = select_punch_move(step, style=style)
    j, hands, _feet, _sdef = strike_pose(
        move_id, base, base_feet or _fallback_feet(base), u, target_fig=target_fig,
        whiff=whiff, rig_height=rig_height,
    )
    return j, hands


def kick(base: dict, base_feet: dict, u: float, target_fig=None, roundhouse: bool = False,
         support_fig=None, whiff: float = 0.0, legs=None, chamber: float = 1.0,
         move_id: str = "", rig_height: float = 74.0):
    """Backward-compatible kick entry point returning `(joints, hands, feet)`."""
    mid = move_id if (move_id in STRIKE_LIBRARY) else ("roundhouse_kick" if roundhouse else "front_kick")
    j, hands, feet, _sdef = strike_pose(
        mid, base, base_feet, u, target_fig=target_fig, whiff=whiff,
        legs=legs, support_fig=support_fig, rig_height=rig_height,
    )
    return j, hands, feet


def learned_stomp(base: dict, base_feet: dict, u: float, target_fig=None, rig_height: float = 74.0):
    """Standing stomp against a grounded opponent using biomechanical strike library."""
    j, hands, feet, _sdef = strike_pose(
        "standing_stomp", base, base_feet, u, target_fig=target_fig, rig_height=rig_height,
    )
    return j, hands, feet


def block(base: dict, jolt: float = 0.0, base_feet: dict | None = None, rig_height: float = 74.0):
    """Tight defensive guard shell; `jolt` in [0..1] drives arms & torso back on blocked impact."""
    j, hands, _feet = evaluate_hit_reaction(
        "guard_heavy" if jolt > 0.45 else "guard_light",
        u=0.18 if jolt > 0.01 else 0.0,
        base=base,
        base_feet=base_feet or _fallback_feet(base),
        hit_side=0.0,
        intensity=max(0.25, float(jolt)),
        rig_height=rig_height,
    )
    return j, hands


def hit_reaction_pose(
    reaction_kind: str,
    u: float,
    base: dict,
    base_feet: dict,
    hit_side: float = -1.0,
    intensity: float = 1.0,
    rig_height: float = 74.0,
):
    """Full-body biomechanical opponent hit reaction returning `(joints, hands, feet)`."""
    return evaluate_hit_reaction(
        reaction_kind, u, base, base_feet, hit_side=hit_side, intensity=intensity, rig_height=rig_height,
    )


REACTION_POWER = {0: 0.65, 1: 0.95, 2: 1.30}


def reaction(u: float, struck_step: int, side: float, power: float | None = None,
             base: dict | None = None, base_feet: dict | None = None):
    """Backward-compatible reaction pose helper."""
    if base is not None:
        p = REACTION_POWER.get(int(struck_step), 1.0) if power is None else float(power)
        kind = "head_light" if p < 0.75 else ("head_heavy" if p > 1.1 else "head_medium")
        j, _h, _f = evaluate_hit_reaction(kind, u, base, base_feet or _fallback_feet(base), hit_side=side, intensity=p)
        return j
    from render3d import poses as P
    return P.hit_react(u, side, REACTION_POWER.get(int(struck_step), 1.0) if power is None else power)


def dropkick(u: float) -> dict:
    """Running dropkick: take-off, legs drive out together at chest height, land flat on back."""
    from render3d import poses as P
    keys = (
        (0.00, 0.0, 20.0, 40.0),
        (0.18, -35.0, 70.0, 70.0),
        (0.34, -28.0, 84.0, 8.0),
        (0.55, -55.0, 84.0, 14.0),
        (0.85, -88.0, 30.0, 30.0),
        (1.00, -90.0, 10.0, 20.0),
    )
    u = max(0.0, min(1.0, float(u)))
    tilt, leg, kn = keys[-1][1:]
    for a, b in zip(keys, keys[1:]):
        if u <= b[0]:
            t = (u - a[0]) / max(1e-6, b[0] - a[0])
            sm = t * t * (3.0 - 2.0 * t)
            tilt = a[1] + (b[1] - a[1]) * sm
            leg = a[2] + (b[2] - a[2]) * sm
            kn = a[3] + (b[3] - a[3]) * sm
            break
    j = P.pose(lean=0, legs=((leg, kn), (leg, kn)), arms=((70, 60, 30), (70, 60, 30)),
               stance_w=2.0, ground=False)
    return P.tilt(j, tilt, lift=-3.5)


def clothesline_hands(j: dict, u: float):
    """Running clothesline: right arm drives out horizontally at neck height with elbow pole controlled."""
    head = np.asarray(j["head"], float)
    sh = np.asarray(j["shR"], float)
    k = min(1.0, max(0.0, u / 0.28)) * (1.0 - max(0.0, (u - 0.74) / 0.26))
    out_ = sh + np.array((18.5, 11.5, 1.0))
    guard_r = head + np.array((3.0, 5.0, -5.0))
    guard_l = head + np.array((-3.0, 5.0, -5.0))
    return {
        "L": (guard_l, np.array((-0.55, -0.15, -0.82))),
        "R": (guard_r + (out_ - guard_r) * k, np.array((0.88, 0.30, -0.35))),
    }


__all__ = [
    "FOUNDATIONAL_ORDER",
    "FULL_LIBRARY_ORDER",
    "STRIKE_LIBRARY",
    "StrikeDef",
    "PUNCH_DUR",
    "PUNCH_DUR_SCALE",
    "KICK_DUR",
    "KICK_DUR_SCALE",
    "STOMP_DUR_SCALE",
    "SPIN_DUR_SCALE",
    "ROUNDHOUSE_AFTER_PUNCH",
    "punch_dur",
    "kick_dur",
    "move_dur",
    "select_punch_move",
    "select_kick_move",
    "strike_pose",
    "punch",
    "kick",
    "learned_stomp",
    "block",
    "hit_reaction_pose",
    "reaction",
    "dropkick",
    "clothesline_hands",
]
