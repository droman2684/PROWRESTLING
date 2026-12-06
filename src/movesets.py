"""Empire Sports Pro Wrestling — 5-Archetype Directional Move Sets (Direction + A / B / X).

Single source of truth mapping each wrestler's archetype (Powerhouse, Technician,
Showstopper, Brawler, Dirty Heel) to distinct controller-driven moves for:
  - Standing A (Punch / Strike)   : Neutral, Toward, Away, Side (Up/Down)
  - Standing B (Kick / Strike)    : Neutral, Toward, Away, Side (Up/Down)
  - In-Grapple A / B / X          : Neutral, Toward, Away, Side (Up/Down)
  - Running / Rebound A / B / X   : Lariat / Forearm, Dropkick / Big Boot, Spear
  - Pause Menu Move List display rows
"""
from __future__ import annotations

from typing import Dict, List, Tuple

ARCHETYPE_LABELS: Dict[str, str] = {
    "powerhouse": "POWERHOUSE / GIANT",
    "technician": "TECHNICIAN / SUBMISSION",
    "showstopper": "SHOWSTOPPER / HIGH-FLYER",
    "brawler": "BRAWLER / STRIKER",
    "dirty_heel": "DIRTY HEEL / RING GENERAL",
}

_ROSTER_ARCHETYPE: Dict[str, str] = {
    # Powerhouse / Giant
    "hogan": "powerhouse", "warrior": "powerhouse", "undertaker": "powerhouse",
    "vader": "powerhouse", "bundy": "powerhouse", "bambam": "powerhouse",
    "bossman": "powerhouse", "hawk": "powerhouse", "animal": "powerhouse",
    "anvil": "powerhouse", "andre": "powerhouse", "yokozuna": "powerhouse",
    "earthquake": "powerhouse", "sid": "powerhouse", "kane": "powerhouse",
    "goldberg": "powerhouse", "lesnar": "powerhouse", "nash": "powerhouse",
    "diesel": "powerhouse", "luger": "powerhouse", "bulldog": "powerhouse",
    "cena": "powerhouse",
    # Technician / Submission
    "bret": "technician", "owen": "technician", "perfect": "technician",
    "angle": "technician", "tito": "technician", "danroman": "technician",
    "cmpunk": "technician", "triple_h": "technician",
    # Showstopper / High-Flyer
    "hbk": "showstopper", "macho": "showstopper", "jannetty": "showstopper",
    "sting": "showstopper", "xpac": "showstopper", "booker": "showstopper",
    "ddp": "showstopper", "brutus": "showstopper",
    # Brawler / Striker
    "austin": "brawler", "rock": "brawler", "razor": "brawler",
    "hall": "brawler", "duggan": "brawler", "ax": "brawler",
    "smash": "brawler", "mankind": "brawler", "piper": "brawler",
    # Dirty Heel / Ring General
    "flair": "dirty_heel", "dibiase": "dirty_heel", "rude": "dirty_heel",
    "irs": "dirty_heel", "honky": "dirty_heel", "mountie": "dirty_heel",
    "jake": "dirty_heel", "jarrett": "dirty_heel", "goldust": "dirty_heel",
}

# Exact STRIKE_LIBRARY IDs for Standing A / B by (archetype, btn, direction)
STANDING_STRIKES: Dict[str, Dict[str, Dict[str, str]]] = {
    "powerhouse": {
        "A": {"neutral": "straight_punch", "toward": "forearm_smash", "away": "uppercut", "side": "body_punch"},
        "B": {"neutral": "front_kick", "toward": "big_boot", "away": "side_kick", "side": "low_kick"},
    },
    "technician": {
        "A": {"neutral": "jab", "toward": "backhand_chop", "away": "uppercut", "side": "body_punch"},
        "B": {"neutral": "front_kick", "toward": "side_kick", "away": "superkick", "side": "low_kick"},
    },
    "showstopper": {
        "A": {"neutral": "jab", "toward": "backhand_chop", "away": "uppercut", "side": "open_hand_slap"},
        "B": {"neutral": "front_kick", "toward": "roundhouse_kick", "away": "superkick", "side": "low_kick"},
    },
    "brawler": {
        "A": {"neutral": "right_hook", "toward": "forearm_smash", "away": "left_hook", "side": "body_punch"},
        "B": {"neutral": "front_kick", "toward": "big_boot", "away": "side_kick", "side": "low_kick"},
    },
    "dirty_heel": {
        "A": {"neutral": "open_hand_slap", "toward": "backhand_chop", "away": "uppercut", "side": "body_punch"},
        "B": {"neutral": "low_kick", "toward": "front_kick", "away": "side_kick", "side": "low_kick"},
    },
}

# Running strike IDs by archetype
RUNNING_STRIKES: Dict[str, Dict[str, str]] = {
    "powerhouse":  {"A": "running_lariat", "B": "running_big_boot", "X": "running_spear"},
    "technician":  {"A": "flying_forearm", "B": "dropkick",         "X": "running_spear"},
    "showstopper": {"A": "flying_forearm", "B": "dropkick",         "X": "running_spear"},
    "brawler":     {"A": "running_lariat", "B": "running_big_boot", "X": "running_spear"},
    "dirty_heel":  {"A": "running_lariat", "B": "dropkick",         "X": "running_spear"},
}

# Exact MOVE_DEFS names for In-Grapple (A / B / X) x (neutral / toward / away / side)
GRAPPLE_MOVES: Dict[str, Dict[str, Dict[str, str]]] = {
    "powerhouse": {
        "A": {"neutral": "BODY SLAM",       "toward": "SCOOP POWERSLAM", "away": "CHOKESLAM",         "side": "HEADBUTT"},
        "B": {"neutral": "VERTICAL SUPLEX", "toward": "SPINEBUSTER",     "away": "BACKBREAKER",       "side": "SIDEWALK SLAM"},
        "X": {"neutral": "POWERBOMB",       "toward": "PILEDRIVER",      "away": "CHOKEHOLD",         "side": "FULL NELSON SLAM"},
    },
    "technician": {
        "A": {"neutral": "ARM DRAG",        "toward": "SNAPMARE",        "away": "HIP TOSS",          "side": "RUSSIAN LEG SWEEP"},
        "B": {"neutral": "VERTICAL SUPLEX", "toward": "SNAP SUPLEX",     "away": "BELLY-TO-BELLY SUPLEX", "side": "BACKBREAKER"},
        "X": {"neutral": "DDT",             "toward": "PILEDRIVER",      "away": "GERMAN SUPLEX",     "side": "ATOMIC DROP"},
    },
    "showstopper": {
        "A": {"neutral": "HIP TOSS",        "toward": "ARM DRAG",        "away": "SNAPMARE",          "side": "SWINGING NECKBREAKER"},
        "B": {"neutral": "DDT",             "toward": "VERTICAL SUPLEX", "away": "SNAP SUPLEX",       "side": "ATOMIC DROP"},
        "X": {"neutral": "PILEDRIVER",      "toward": "SPINEBUSTER",     "away": "BACK DROP",         "side": "DDT"},
    },
    "brawler": {
        "A": {"neutral": "BODY SLAM",       "toward": "DDT",             "away": "HEADBUTT",          "side": "EYE RAKE"},
        "B": {"neutral": "SPINEBUSTER",     "toward": "SWINGING NECKBREAKER", "away": "VERTICAL SUPLEX", "side": "ATOMIC DROP"},
        "X": {"neutral": "POWERBOMB",       "toward": "PILEDRIVER",      "away": "BACKBREAKER",       "side": "CHOKEHOLD"},
    },
    "dirty_heel": {
        "A": {"neutral": "SNAPMARE",        "toward": "EYE RAKE",        "away": "HIP TOSS",          "side": "HEADBUTT"},
        "B": {"neutral": "VERTICAL SUPLEX", "toward": "BACKBREAKER",     "away": "ATOMIC DROP",       "side": "SWINGING NECKBREAKER"},
        "X": {"neutral": "PILEDRIVER",      "toward": "CHOKEHOLD",       "away": "BACK DROP",         "side": "EYE RAKE"},
    },
}


def wrestler_archetype(roster_id: str, ai_style: str = "", alignment: str = "") -> str:
    """Resolve a wrestler to one of the 5 canonical move-set archetypes."""
    key = str(roster_id or "").strip().lower()
    if key in _ROSTER_ARCHETYPE:
        return _ROSTER_ARCHETYPE[key]
    st = str(ai_style or "").lower()
    if st == "powerhouse":
        return "powerhouse"
    if st == "technical":
        return "technician"
    if st == "highflyer":
        return "showstopper"
    if st == "dirty_tech" or str(alignment or "").lower() == "heel":
        return "dirty_heel"
    return "brawler"


def stick_to_direction(stick_x: float, stick_y: float, facing_x: float = 1.0, facing_y: float = 0.0) -> str:
    """Convert stick vector + facing vector into 'neutral' | 'toward' | 'away' | 'side'."""
    mag = (stick_x * stick_x + stick_y * stick_y) ** 0.5
    if mag < 0.35:
        return "neutral"
    ux, uy = stick_x / mag, stick_y / mag
    fmag = (facing_x * facing_x + facing_y * facing_y) ** 0.5 or 1.0
    fx, fy = facing_x / fmag, facing_y / fmag
    dot = ux * fx + uy * fy
    if dot >= 0.45:
        return "toward"
    if dot <= -0.45:
        return "away"
    return "side"


def resolve_directional_strike(
    btn: str,
    direction: str,
    roster_id: str,
    *,
    running: bool = False,
) -> str:
    """Return the exact STRIKE_LIBRARY move_id for (btn, direction, roster_id)."""
    arch = wrestler_archetype(roster_id)
    b = str(btn or "A").upper()
    if running:
        return RUNNING_STRIKES[arch].get(b, "running_lariat" if b == "A" else "dropkick")
    d = direction if direction in ("neutral", "toward", "away", "side") else "neutral"
    return STANDING_STRIKES[arch].get(b, STANDING_STRIKES[arch]["A"]).get(d, "jab")


def resolve_directional_grapple(
    btn: str,
    direction: str,
    roster_id: str,
) -> str:
    """Return the exact MOVE_DEFS grapple move name for (btn, direction, roster_id)."""
    arch = wrestler_archetype(roster_id)
    b = str(btn or "A").upper()
    if b == "Y":
        return "IRISH WHIP"
    d = direction if direction in ("neutral", "toward", "away", "side") else "neutral"
    return GRAPPLE_MOVES[arch].get(b, GRAPPLE_MOVES[arch]["A"]).get(d, "BODY SLAM")


TOP_ROPE_MOVES: Dict[str, Dict[str, str]] = {
    "powerhouse":  {"A": "BIG SPLASH",        "B": "FLYING AXE HANDLE"},
    "technician":  {"A": "DIVING KNEE DROP",  "B": "DIVING CROSSBODY"},
    "showstopper": {"A": "FLYING ELBOW DROP", "B": "DIVING CROSSBODY"},
    "brawler":     {"A": "FLYING ELBOW DROP", "B": "FLYING AXE HANDLE"},
    "dirty_heel":  {"A": "FLYING AXE HANDLE", "B": "DIVING KNEE DROP"},
}

GROUND_ATTACKS: Dict[str, Dict[str, str]] = {
    "powerhouse":  {"B": "knee_drop",  "Y": "leg_drop"},
    "technician":  {"B": "knee_drop",  "Y": "elbow_drop"},
    "showstopper": {"B": "elbow_drop", "Y": "leg_drop"},
    "brawler":     {"B": "stomp",      "Y": "fist_drop"},
    "dirty_heel":  {"B": "stomp",      "Y": "elbow_drop"},
}


def resolve_top_rope_move(btn: str, roster_id: str) -> str:
    arch = wrestler_archetype(roster_id)
    b = str(btn or "A").upper()
    return TOP_ROPE_MOVES[arch].get(b, "FLYING ELBOW DROP")


def resolve_ground_attack(btn: str, roster_id: str) -> str:
    arch = wrestler_archetype(roster_id)
    b = str(btn or "B").upper()
    return GROUND_ATTACKS[arch].get(b, "elbow_drop")


def _pretty(move_id: str) -> str:
    return str(move_id).replace("_", " ").upper()


def pause_movelist_rows(roster_id: str) -> Tuple[str, List[Tuple[str, str, str, str, str]]]:
    """Return `(archetype_label, rows)` where each row is `(action, neutral, toward, away, side)`."""
    arch = wrestler_archetype(roster_id)
    lbl = ARCHETYPE_LABELS[arch]
    st = STANDING_STRIKES[arch]
    gr = GRAPPLE_MOVES[arch]
    rn = RUNNING_STRIKES[arch]
    tr = TOP_ROPE_MOVES[arch]
    rows = [
        ("STAND A",  _pretty(st["A"]["neutral"]), _pretty(st["A"]["toward"]), _pretty(st["A"]["away"]), _pretty(st["A"]["side"])),
        ("STAND B",  _pretty(st["B"]["neutral"]), _pretty(st["B"]["toward"]), _pretty(st["B"]["away"]), _pretty(st["B"]["side"])),
        ("GRAPPLE A", gr["A"]["neutral"], gr["A"]["toward"], gr["A"]["away"], gr["A"]["side"]),
        ("GRAPPLE B", gr["B"]["neutral"], gr["B"]["toward"], gr["B"]["away"], gr["B"]["side"]),
        ("GRAPPLE X", gr["X"]["neutral"], gr["X"]["toward"], gr["X"]["away"], gr["X"]["side"]),
        ("RUN / DIVE", f"A: {_pretty(rn['A'])}", f"B: {_pretty(rn['B'])}", f"X: {_pretty(rn['X'])}", f"TOP: {tr['A'][:15]}"),
    ]
    return lbl, rows
