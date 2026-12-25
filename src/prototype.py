"""Hogan vs Warrior prototype: a complete SIM 3D match drawn entirely with the pre-rendered 3D
characters (build/sprites/<legend>_rig, tools/blender3d/render_sprites_rig.py).

The move set (classic controls):
    A  punch            B  kick            X  grapple (lock-up)       Y  run the ropes (stick: direction)
    running:  A clothesline   B dropkick   X catch a runner          (Y again: stop)
    in the lock-up: MASH any button to win the tug-of-war; the winner's last button is the move -
        A / B / X throw a move that grows with the opponent's damage (GRAPPLE_TABLE), stick toward the
        opponent + A / B / X the TOWARD_TABLE move, Y the Irish whip; X with a full SPECIAL meter is
        the wrestler's finisher
    at a corner: Y climbs the turnbuckle - then A diving body attack, B crossbody, Y climb down
    a man slumped in the corner: run at him + A / B corner splash, X up on the ropes for 10 punches
    a dive that misses crashes to the mat
    opponent down:   A stomp   B elbow drop   Y leg drop   X cover
    Irish whip: the stick picks the direction (whip him into a corner: he slumps against the turnbuckle)
No running, Irish whips, drops, stomps, holds, top rope or finishers, for the player or the CPU.

    .venv\\Scripts\\python src\\play3d.py --proto            (or launch_proto_hogan_warrior.bat)

Drawn as live skinned models (render3d.live_rig) with the render3d.alive breathing layer;
--sprites draws the pre-rendered frames instead.
"""
from __future__ import annotations

import cage_escape
import match_flow

SLAM = "BODY SLAM"
SUPLEX = "VERTICAL SUPLEX"
# Lock-up moves by button and the opponent's damage (Fire Pro style: takedowns first, then the big
# throws, then the damage moves). Each column carries its success tier: the fresh moves nearly
# always land; the worn / beaten ones need the opponent that worn down (sim_grapple.TIER_NEED) and
# are blocked or reversed otherwise.
GRAPPLE_TABLE = {
    #     fresh (< 25 %)  worn (25-50 %)       beaten (50 %+)
    "A": ("BODY SLAM",   "BODY SLAM",       "BACKBREAKER"),
    "B": ("SNAPMARE",    "VERTICAL SUPLEX", "GERMAN SUPLEX"),
    "X": ("ARM DRAG",    "HIP TOSS",        "PILEDRIVER"),
}
# stick toward the opponent + A / B / X: distinct moves per button across damage phases
TOWARD_TABLE = ("HEADBUTT", "DDT", "POWERBOMB")   # legacy tuple preserved for compatibility
TOWARD_MAP = {
    #      fresh (< 25 %)  worn (25-50 %)    beaten (50 %+)
    "TA": ("HEADBUTT",     "DDT",            "DDT"),
    "TB": ("HIP TOSS",     "SPINEBUSTER",    "POWERBOMB"),
    "TX": ("SNAPMARE",     "BACKBREAKER",    "CHOKESLAM"),
}
WHIP = "IRISH WHIP"

# Declarative per-legend grapple override kits: (legend_id) -> {(btn, phase): move_name}
# Shared GRAPPLE_TABLE / TOWARD_MAP remain the fallback so every legend feels distinct without duplicating definitions.
LEGEND_GRAPPLE_OVERRIDES: dict[str, dict[tuple[str, int], str]] = {
    "hogan":      {("A", 1): "BODY SLAM", ("A", 2): "BODY SLAM", ("TB", 2): "POWERBOMB", ("TX", 2): "CHOKESLAM"},
    "undertaker": {("A", 1): "BODY SLAM", ("B", 1): "SPINEBUSTER", ("X", 2): "TOMBSTONE PILEDRIVER", ("TX", 2): "CHOKESLAM"},
    "vader":      {("A", 1): "BODY SLAM", ("A", 2): "SPINEBUSTER", ("X", 2): "VADER BOMB", ("TB", 2): "POWERBOMB", ("TX", 2): "CHOKESLAM"},
    "bambam":     {("A", 1): "BODY SLAM", ("A", 2): "SPINEBUSTER", ("X", 2): "GREETINGS FROM ASBURY PARK", ("TB", 2): "POWERBOMB"},
    "bundy":      {("A", 1): "BODY SLAM", ("A", 2): "SPINEBUSTER", ("X", 2): "AVALANCHE SPLASH", ("TB", 2): "POWERBOMB", ("TX", 2): "CHOKESLAM"},
    "bret":       {("A", 1): "VERTICAL SUPLEX", ("B", 1): "BACKBREAKER", ("X", 2): "PILEDRIVER", ("TA", 1): "DDT"},
    "owen":       {("X", 0): "ARM DRAG", ("A", 1): "BELLY-TO-BELLY SUPLEX", ("B", 2): "GERMAN SUPLEX", ("X", 2): "PILEDRIVER"},
    "perfect":    {("B", 0): "SNAPMARE", ("B", 1): "VERTICAL SUPLEX", ("X", 2): "PERFECT-PLEX", ("TA", 1): "DDT"},
    "warrior":    {("A", 1): "BODY SLAM", ("A", 2): "SPINEBUSTER", ("TB", 2): "POWERBOMB", ("TX", 2): "CHOKESLAM"},
    "bossman":    {("A", 1): "BODY SLAM", ("A", 2): "SPINEBUSTER", ("B", 2): "BOSS MAN SLAM", ("TB", 2): "POWERBOMB"},
    "dibiase":    {("TA", 0): "EYE RAKE", ("X", 1): "BACKBREAKER", ("X", 2): "PILEDRIVER", ("TB", 2): "POWERBOMB"},
    "honky":      {("TA", 0): "EYE RAKE", ("A", 1): "DDT", ("X", 2): "SHAKE RATTLE & ROLL", ("B", 2): "PILEDRIVER"},
    "hbk":        {("X", 0): "ARM DRAG", ("B", 1): "HIP TOSS", ("B", 2): "GERMAN SUPLEX", ("TA", 1): "DDT"},
    "jannetty":   {("X", 0): "ARM DRAG", ("B", 1): "HIP TOSS", ("B", 2): "GERMAN SUPLEX", ("TA", 2): "ROCKER DROPPER"},
    "duggan":     {("A", 1): "BODY SLAM", ("A", 2): "SPINEBUSTER", ("X", 2): "THREE-POINT STANCE", ("TB", 2): "POWERBOMB"},
    "tito":       {("X", 0): "ARM DRAG", ("A", 1): "VERTICAL SUPLEX", ("B", 2): "GERMAN SUPLEX", ("TA", 1): "DDT"},
    "hawk":       {("A", 1): "BODY SLAM", ("A", 2): "SPINEBUSTER", ("X", 2): "DOOMSDAY DEVICE", ("TB", 2): "POWERBOMB"},
    "animal":     {("A", 1): "BODY SLAM", ("A", 2): "SPINEBUSTER", ("X", 2): "LOD POWERSLAM", ("TB", 2): "POWERBOMB"},
    "ax":         {("A", 1): "BODY SLAM", ("A", 2): "SPINEBUSTER", ("X", 2): "DEMOLITION DECAPITATION", ("TB", 2): "POWERBOMB"},
    "smash":      {("A", 1): "BODY SLAM", ("A", 2): "SPINEBUSTER", ("X", 2): "SMASH POWERSLAM", ("TB", 2): "POWERBOMB"},
    "rude":       {("TA", 0): "EYE RAKE", ("B", 1): "BACKBREAKER", ("X", 2): "RUDE AWAKENING", ("B", 2): "PILEDRIVER"},
    "razor":      {("A", 1): "BODY SLAM", ("B", 1): "BACK DROP", ("X", 2): "RAZOR'S EDGE", ("TB", 2): "POWERBOMB"},
    "danroman":   {("A", 1): "BODY SLAM", ("A", 2): "SPINEBUSTER", ("X", 2): "ROMAN POWERBOMB", ("TB", 2): "POWERBOMB"},
    "mountie":    {("TA", 0): "EYE RAKE", ("B", 1): "BACKBREAKER", ("X", 2): "SHOCK STICK SLAM", ("B", 2): "PILEDRIVER"},
    "brutus":     {("A", 1): "BODY SLAM", ("B", 1): "VERTICAL SUPLEX", ("X", 2): "PILEDRIVER", ("TA", 1): "DDT"},
    "macho":      {("A", 1): "BODY SLAM", ("B", 1): "VERTICAL SUPLEX", ("X", 2): "PILEDRIVER", ("TA", 2): "DDT"},
    # WRC26.3: the ten 3D wrestlers who only had their archetype's table
    "anvil":      {("A", 1): "BODY SLAM", ("B", 1): "BACKBREAKER", ("A", 2): "SCOOP POWERSLAM", ("B", 2): "SPINEBUSTER", ("X", 2): "POWERBOMB"},
    "bulldog":    {("B", 0): "SNAP SUPLEX", ("A", 1): "VERTICAL SUPLEX", ("X", 1): "SCOOP POWERSLAM", ("B", 2): "BELLY-TO-BELLY SUPLEX", ("X", 2): "PILEDRIVER"},
    "diesel":     {("A", 1): "SIDEWALK SLAM", ("B", 1): "BACKBREAKER", ("B", 2): "POWERBOMB", ("X", 2): "CHOKESLAM", ("TA", 2): "SPINEBUSTER"},
    "earthquake": {("A", 1): "SCOOP POWERSLAM", ("B", 1): "SIDEWALK SLAM", ("X", 1): "BACKBREAKER", ("B", 2): "BELLY-TO-BELLY SUPLEX", ("X", 2): "POWERBOMB"},
    "flair":      {("A", 0): "EYE RAKE", ("TA", 0): "SNAPMARE", ("A", 1): "BACKBREAKER", ("B", 1): "VERTICAL SUPLEX", ("TA", 1): "CHOKEHOLD", ("B", 2): "ATOMIC DROP", ("X", 2): "PILEDRIVER"},
    "irs":        {("A", 0): "BODY SLAM", ("TA", 0): "EYE RAKE", ("B", 1): "VERTICAL SUPLEX", ("X", 1): "RUSSIAN LEG SWEEP", ("A", 2): "SPINEBUSTER", ("X", 2): "PILEDRIVER"},
    "jake":       {("A", 0): "BODY SLAM", ("X", 0): "ARM DRAG", ("A", 1): "SWINGING NECKBREAKER", ("B", 1): "ATOMIC DROP", ("B", 2): "BACK DROP", ("X", 2): "DDT"},
    "sid":        {("A", 1): "BODY SLAM", ("B", 1): "CHOKESLAM", ("X", 1): "SIDEWALK SLAM", ("A", 2): "SPINEBUSTER", ("X", 2): "POWERBOMB"},
    "sting":      {("X", 0): "ARM DRAG", ("A", 1): "VERTICAL SUPLEX", ("B", 1): "SWINGING NECKBREAKER", ("X", 1): "DDT", ("B", 2): "GERMAN SUPLEX", ("X", 2): "PILEDRIVER"},
    "tatanka":    {("X", 0): "ARM DRAG", ("A", 1): "BODY SLAM", ("B", 1): "BACKBREAKER", ("B", 2): "SCOOP POWERSLAM", ("X", 2): "SAMOAN DROP"},
}

# WRC26.2: X on a groggy man throws him at once, and X on a man coming back off the whip catches him.
# (stick neutral, stick toward him, stick any other way) by archetype; no fouls in either table.
GROGGY_MOVES: dict[str, tuple[str, str, str]] = {
    "powerhouse": ("SIDEWALK SLAM", "SCOOP POWERSLAM", "FULL NELSON SLAM"),
    "technician": ("RUSSIAN LEG SWEEP", "DDT", "BELLY-TO-BELLY SUPLEX"),
    "showstopper": ("SWINGING NECKBREAKER", "DDT", "VERTICAL SUPLEX"),
    "brawler": ("DDT", "HEADBUTT", "SPINEBUSTER"),
    "dirty_heel": ("ATOMIC DROP", "SWINGING NECKBREAKER", "DDT"),
}
WHIP_CATCHES: dict[str, tuple[str, str, str]] = {
    "powerhouse": ("SCOOP POWERSLAM", "SIDEWALK SLAM", "BACK DROP"),
    "technician": ("HIP TOSS", "BELLY-TO-BELLY SUPLEX", "ARM DRAG"),
    "showstopper": ("ARM DRAG", "SWINGING NECKBREAKER", "HIP TOSS"),
    "brawler": ("BACK DROP", "SPINEBUSTER", "SCOOP POWERSLAM"),
    "dirty_heel": ("BACK DROP", "RUSSIAN LEG SWEEP", "SWINGING NECKBREAKER"),
}
_SITUATION_LIFTS = {"SCOOP POWERSLAM", "SIDEWALK SLAM", "BELLY-TO-BELLY SUPLEX", "SPINEBUSTER", "VERTICAL SUPLEX", "CHOKESLAM",
                    "FULL NELSON SLAM"}


def stick_side(actor, target, stick_x, stick_y) -> str:
    """'neutral' | 'toward' | 'away' | 'side': where the stick points, seen from `actor` to `target`."""
    from movesets import stick_to_direction
    return stick_to_direction(float(stick_x), float(stick_y), float(target.x - actor.x), float(target.y - actor.y))


def situational_move(table: dict, actor, target, side: str, rng, fallback: str = "DDT") -> str:
    """WRC26.2: this wrestler's move from `table` for the stick's side (the CPU picks at random);
    `fallback` when the other man is too heavy for him to lift."""
    from combat_rules import can_execute_pack03_lift
    row = table.get(archetype_of(actor), table["brawler"])
    mv = row[rng.randrange(3) if getattr(actor, "control", "") == "CPU" else {"neutral": 0, "toward": 1}.get(side, 2)]
    if mv in _SITUATION_LIFTS and not can_execute_pack03_lift(
            getattr(actor, "weight_class", "heavy"), getattr(target, "weight_class", "heavy"), "SCOOP POWERSLAM")[0]:
        return fallback if fallback not in _SITUATION_LIFTS else "BACK DROP"
    return mv


def whip_catch(actor, runner, fallback: str, rng) -> str:
    """The move for a man coming back off the whip; the engine's own choice when the lift is too much."""
    return situational_move(WHIP_CATCHES, actor, runner, getattr(actor, "proto_x_side", "neutral"), rng, fallback)


# a runner caught or countered (match_manager.try_running_catch_grapple / try_counter_running)
RUNNING_MOVES = {"SCOOP POWERSLAM", "BELLY-TO-BELLY SUPLEX", "BACK DROP", "RUNNING BULLDOG", "DIAMOND CUTTER",
                 "HIP TOSS", "ARM DRAG"}
RUNNING_SUBSTITUTE = {"LOU THESZ PRESS": "SCOOP POWERSLAM"}
DAMAGE_PHASES = (25.0, 50.0)
PHASE_TIER = ("weak", "medium", "strong")
CORNER_MOVES = {"splash": "STINGER SPLASH", "grapple": "CORNER 10-PUNCH"}
# WRC5.3: top-rope, corner and ground moves by archetype (at least three of each, and they differ).
#   top     A / X onto a downed man, B at a standing one: (name, dive_variant)
#   corner  running A at a man slumped in the corner; X; the third is running B if it's a charge, else X + stick
#   ground  B over a downed man, B + stick, the wear-down hold (X + stick up; the CPU's hold)
ARCHETYPE_MOVES: dict[str, dict[str, tuple]] = {
    "powerhouse": {
        "top": {"A": ("BIG SPLASH", "big_splash"), "X": ("DIVING HEADBUTT", "headbutt"),
                "B": ("FLYING SHOULDER BLOCK", "shoulder")},
        "corner": ("CORNER AVALANCHE", "SHOULDER THRUSTS", "CORNER CLOTHESLINE"),
        "ground": ("LEG DROP", "ELBOW DROP", "CAMEL CLUTCH"),
    },
    "technician": {
        "top": {"A": ("DIVING ELBOW", ""), "X": ("DIVING HEADBUTT", "headbutt"), "B": ("MISSILE DROPKICK", "missile")},
        "corner": ("RUNNING CORNER KNEE", "EUROPEAN UPPERCUTS", "CORNER 10-PUNCH"),
        "ground": ("KNEE DROP", "ELBOW DROP", "BOSTON CRAB"),
    },
    "showstopper": {
        "top": {"A": ("FROG SPLASH", "frog_splash"), "X": ("MOONSAULT", "moonsault"), "B": ("FLYING CROSSBODY", "crossbody")},
        "corner": ("STINGER SPLASH", "CORNER 10-PUNCH", "CORNER CHOPS"),
        "ground": ("ELBOW DROP", "FIST DROP", "BOSTON CRAB"),
    },
    "brawler": {
        "top": {"A": ("DIVING ELBOW", ""), "X": ("DIVING KNEE DROP", "knee"), "B": ("DOUBLE AXE HANDLE", "axe")},
        "corner": ("CORNER CLOTHESLINE", "CORNER STOMPS", "CORNER 10-PUNCH"),
        "ground": ("STOMP", "FIST DROP", "CAMEL CLUTCH"),
    },
    "dirty_heel": {
        "top": {"A": ("DIVING KNEE DROP", "knee"), "X": ("DIVING SENTON", "senton"), "B": ("DOUBLE AXE HANDLE", "axe")},
        "corner": ("RUNNING CORNER KNEE", "CORNER CHOPS", "BOOT CHOKE"),
        "ground": ("KNEE DROP", "STOMP", "CAMEL CLUTCH"),
    },
}
# corner move -> (style, variant) for the 3D corner animation and the sim's timing
CORNER_STYLES: dict[str, tuple[str, str]] = {
    "STINGER SPLASH": ("charge", "splash"), "CORNER AVALANCHE": ("charge", "avalanche"),
    "CORNER CLOTHESLINE": ("charge", "clothesline"), "RUNNING CORNER KNEE": ("charge", "knee"),
    "CORNER 10-PUNCH": ("mount", ""),
    "SHOULDER THRUSTS": ("stand", "shoulder"), "EUROPEAN UPPERCUTS": ("stand", "uppercut"),
    "CORNER STOMPS": ("stand", "stomp"), "CORNER CHOPS": ("stand", "chop"), "BOOT CHOKE": ("stand", "choke"),
}


def archetype_of(w) -> str:
    from movesets import wrestler_archetype
    lid = str(getattr(w, "roster_id", "") or "")
    return wrestler_archetype(lid, str(getattr(w, "ai_style", "")))


def archetype_moves(w) -> dict:
    return ARCHETYPE_MOVES.get(archetype_of(w), ARCHETYPE_MOVES["brawler"])
# RC1.5 Archetype Grapple Tables: every archetype plays a genuinely different lock-up game
# across fresh (<25%), worn (25-50%), and beaten (50%+) phases from the opening bell!
ARCHETYPE_GRAPPLE_TABLE: dict[str, dict[str, tuple[str, str, str]]] = {
    "powerhouse": {
        "A":  ("BODY SLAM",       "SCOOP POWERSLAM",      "SPINEBUSTER"),
        "B":  ("HEADBUTT",        "FULL NELSON SLAM",     "POWERBOMB"),
        "X":  ("BODY SLAM",       "BACKBREAKER",          "CHOKESLAM"),
        "TA": ("HEADBUTT",        "SCOOP POWERSLAM",      "DDT"),
        "TB": ("BODY SLAM",       "SIDEWALK SLAM",        "FULL NELSON SLAM"),
        "TX": ("SIDEWALK SLAM",   "BACKBREAKER",          "CHOKESLAM"),
    },
    "technician": {
        "A":  ("ARM DRAG",        "RUSSIAN LEG SWEEP",    "BELLY-TO-BELLY SUPLEX"),
        "B":  ("SNAPMARE",        "VERTICAL SUPLEX",      "GERMAN SUPLEX"),
        "X":  ("HIP TOSS",        "BACKBREAKER",          "PILEDRIVER"),
        "TA": ("SNAPMARE",        "DDT",                  "DDT"),
        "TB": ("ARM DRAG",        "VERTICAL SUPLEX",      "GERMAN SUPLEX"),
        "TX": ("HIP TOSS",        "BACKBREAKER",          "PILEDRIVER"),
    },
    "showstopper": {
        "A":  ("HIP TOSS",        "ARM DRAG",             "SWINGING NECKBREAKER"),
        "B":  ("ARM DRAG",        "DDT",                  "GERMAN SUPLEX"),
        "X":  ("SNAPMARE",        "VERTICAL SUPLEX",      "BACK DROP"),
        "TA": ("HIP TOSS",        "DDT",                  "SWINGING NECKBREAKER"),
        "TB": ("ARM DRAG",        "VERTICAL SUPLEX",      "SPINEBUSTER"),
        "TX": ("SNAPMARE",        "SWINGING NECKBREAKER", "PILEDRIVER"),
    },
    "brawler": {
        "A":  ("HEADBUTT",        "BODY SLAM",            "DDT"),
        "B":  ("BODY SLAM",       "SPINEBUSTER",          "POWERBOMB"),
        "X":  ("EYE RAKE",        "SWINGING NECKBREAKER", "PILEDRIVER"),
        "TA": ("HEADBUTT",        "DDT",                  "DDT"),
        "TB": ("BODY SLAM",       "SPINEBUSTER",          "POWERBOMB"),
        "TX": ("EYE RAKE",        "BACKBREAKER",          "PILEDRIVER"),
    },
    "dirty_heel": {
        "A":  ("EYE RAKE",        "HAIR-PULL MAT SLAM",   "BACKBREAKER"),
        "B":  ("SNAPMARE",        "ATOMIC DROP",          "SWINGING NECKBREAKER"),
        "X":  ("HIP TOSS",        "BACKBREAKER",          "PILEDRIVER"),
        "TA": ("EYE RAKE",        "DDT",                  "CHOKEHOLD"),
        "TB": ("HAIR-PULL MAT SLAM", "ATOMIC DROP",          "BACK DROP"),
        "TX": ("EYE RAKE",        "BACKBREAKER",          "PILEDRIVER"),
    },
}

ALLOWED = (
    {m for row in GRAPPLE_TABLE.values() for m in row}
    | {m for row in TOWARD_MAP.values() for m in row}
    | {m for tbl in ARCHETYPE_GRAPPLE_TABLE.values() for row in tbl.values() for m in row}
    | {m for kit in LEGEND_GRAPPLE_OVERRIDES.values() for m in kit.values()}
    | set(TOWARD_TABLE)
    | {WHIP}
    | RUNNING_MOVES
    | {"SUPERPLEX"}                         # WRC33: X on a worn man slumped in the corner
    | set(CORNER_MOVES.values()) | set(CORNER_STYLES)
    | match_flow.STANDING                   # WRC32: set-up moves that leave him on his feet
    | {"HEADLOCK TAKEDOWN"}                 # chain wrestling: the side headlock's takedown (3D choreography)
)
FINISHER_TIER = "medium"              # finisher on a fresh opponent: needs him a little worn
FINISHER_SURE_DMG = 35.0              # from this damage on, a full meter's finisher lands
# the CPU's lock-up buttons (T = stick toward the opponent) — default fallback + RC1.5 archetype profiles
CPU_GRAPPLE_WEIGHTS = (("A", 0.22), ("B", 0.20), ("X", 0.18), ("TA", 0.12), ("TB", 0.08), ("TX", 0.06), ("Y", 0.14))
ARCHETYPE_CPU_PROFILE: dict[str, dict] = {
    "powerhouse": {
        "grapple_w": (("A", 0.26), ("B", 0.18), ("X", 0.14), ("TA", 0.10), ("TB", 0.14), ("TX", 0.08), ("Y", 0.10)),
        "guard_mult": 0.72,
        "react_mult": 0.80,
        "top_rope_mult": 0.35,
        "lockup_gap_mult": 1.05,
    },
    "technician": {
        "grapple_w": (("A", 0.18), ("B", 0.26), ("X", 0.22), ("TA", 0.12), ("TB", 0.08), ("TX", 0.04), ("Y", 0.10)),
        "guard_mult": 1.28,
        "react_mult": 1.00,
        "top_rope_mult": 0.75,
        "lockup_gap_mult": 0.84,
    },
    "showstopper": {
        "grapple_w": (("A", 0.16), ("B", 0.20), ("X", 0.16), ("TA", 0.12), ("TB", 0.08), ("TX", 0.06), ("Y", 0.22)),
        "guard_mult": 0.95,
        "react_mult": 1.00,
        "top_rope_mult": 1.75,
        "lockup_gap_mult": 1.08,
    },
    "brawler": {
        "grapple_w": (("A", 0.24), ("B", 0.16), ("X", 0.14), ("TA", 0.16), ("TB", 0.14), ("TX", 0.06), ("Y", 0.10)),
        "guard_mult": 0.78,
        "react_mult": 0.88,
        "top_rope_mult": 0.55,
        "lockup_gap_mult": 1.12,
    },
    "dirty_heel": {
        "grapple_w": (("A", 0.20), ("B", 0.18), ("X", 0.16), ("TA", 0.18), ("TB", 0.08), ("TX", 0.12), ("Y", 0.08)),
        "guard_mult": 1.35,
        "react_mult": 1.00,
        "top_rope_mult": 0.40,
        "lockup_gap_mult": 0.95,
    },
}


def _cpu_profile(w) -> dict:
    from movesets import wrestler_archetype
    lid = str(getattr(w, "roster_id", "") or "").lower()
    arch = wrestler_archetype(lid, str(getattr(w, "ai_style", "")))
    prof = dict(ARCHETYPE_CPU_PROFILE.get(arch, ARCHETYPE_CPU_PROFILE["brawler"]))
    if lid in ("vader", "bambam"):
        # Agile super-heavy monsters famous for moonsaults & Vader Bombs!
        prof["top_rope_mult"] = 1.15
    return prof
GRAPPLE_BUTTONS = ("A", "B", "X", "Y")

# ---- the mash lock-up (classic tug-of-war + rate cap + timed leverage window) ----
MASH_PER_PRESS = 0.24                 # meter per credited press (a full meter is 1.0 either way)
MASH_HUMAN_MAX_HZ = 5.0               # cap credited human mash cadence (5 presses/sec = 0.20s min gap)
MASH_LEVERAGE_WINDOW = (0.60, 0.80)   # 200ms timed leverage cue awarding 1.75x surge once per lock-up
MASH_LEVERAGE_MULT = 1.75
LOCKUP_MODES: tuple[str, ...] = ("MASH", "TIMING")
LOCKUP_SETTINGS_KEY = "lockup_mode"
TIMING_SWEET_WINDOW = (0.48, 0.78)    # WRC18.1: Fire Pro-style single-press sweet spot (300 ms)
TIMING_NEAR_WINDOW = (0.28, 1.02)
_LOCKUP_CACHE: list = [-1.0, "MASH"]


def load_lockup_mode() -> str:
    """WRC18.1: saved lock-up input mode ('MASH' | 'TIMING') from game_settings.json."""
    import json
    try:
        from audio3d import _settings_path
        v = str(json.loads(_settings_path().read_text(encoding="utf-8")).get(LOCKUP_SETTINGS_KEY, "")).upper()
        return v if v in LOCKUP_MODES else "MASH"
    except Exception:
        return "MASH"


def save_lockup_mode(mode: str) -> str:
    import json
    m = str(mode or "").strip().upper()
    m = m if m in LOCKUP_MODES else "MASH"
    try:
        from audio3d import _settings_path
        p = _settings_path()
        data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        data[LOCKUP_SETTINGS_KEY] = m
        p.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass
    _LOCKUP_CACHE[:] = [-1.0, m]
    return m


def active_lockup_mode() -> str:
    import time
    now = time.perf_counter()
    if now - _LOCKUP_CACHE[0] > 0.5:
        _LOCKUP_CACHE[:] = [now, load_lockup_mode()]
    return str(_LOCKUP_CACHE[1])
REVERSAL_DEPTH_MAX = 2                # C3: a reversal can be reversed back once (then it lands)
REVERSAL_DEPTH_SHRINK = 0.70          # ... inside a window this much shorter each time
REVERSAL_MOVES = ("ARM DRAG", "HIP TOSS", "BACK DROP")
LIFT_REVERSAL_WINDOW_S = 0.24         # defender single-attempt Guard counter window during throw setup
MASH_CPU_RATE = 5.2                   # CPU presses per second, before strength and wear (CPU vs CPU)
MASH_CPU_VS_HUMAN_VAR = 0.15          # +- per lock-up on the CPU's push against a human
MASH_TIMEOUT = 4.0                    # seconds of tug-of-war: then the man ahead wins it
MASH_EVEN = 0.06                      # ... unless it's this close: the referee breaks them up
MASH_SURE_LEAD = 0.25                 # a lead this big at the bell always holds; less, it may break
MASH_GRACE = 0.25                     # seconds after the tie-up before pushing counts
# 2D-game buttons (feel_profile turns these on for the CLASSIC feel)
FIN_BUTTON = False                    # the finisher button: full SPECIAL meter + opponent in reach = finisher
TAUNT_BUTTON = False                  # the taunt button: play to the crowd for SPECIAL meter
FIN_REACH = 148.0                     # px, as in the 2D game
# The 2D game's buttons over a downed man (CLASSIC feel): A pulls him up into a lock-up, B stomps /
# knee drops (stick sideways or up) / elbow drops (stick down), Y elbow drops / fist drops (stick up)
# / leg drops (stick sideways or down), X pins, X + stick up puts on a wear-down hold.
GROUND_2D = False
PULLUP_TIME = 0.50            # seconds from grabbing him to both on their feet, tied up
PULLUP_BIAS = 0.30            # the lock-up starts in favour of the man who pulled him up
CPU_PULLUP_CHANCE = 0.22      # of the CPU's stomps on a fresh downed man
CPU_GROUND_HOLD_CHANCE = 0.30  # of the CPU's pin tries on a man too fresh to pin
FIN_TARGET_STATES = {"idle", "walk", "run", "block", "hit", "dizzy", "taunt", "getup", "punch", "kick"}


def damage_phase(defender) -> int:
    """0 fresh, 1 worn, 2 beaten (the opponent's damage)."""
    d = float(getattr(defender, "damage", 0.0))
    return 0 if d < DAMAGE_PHASES[0] else (1 if d < DAMAGE_PHASES[1] else 2)


def grapple_move(btn: str, defender, attacker=None, phase: int | None = None) -> tuple[str, str]:
    """(move, success tier) for a lock-up button against this opponent.

    Resolves per-legend overrides first (`LEGEND_GRAPPLE_OVERRIDES`), then distinct
    `TOWARD_MAP` (TA/TB/TX) or `GRAPPLE_TABLE` (A/B/X). X with a full special meter
    triggers the legend's signature finisher. `phase` overrides the damage phase (match_flow).
    """
    ph = damage_phase(defender) if phase is None else phase
    if btn == "Y":
        return WHIP, "weak"
    if btn == "X" and attacker is not None and float(getattr(attacker, "momentum", 0.0)) >= 100.0:
        return "__FINISHER__", ("weak" if float(getattr(defender, "damage", 0.0)) >= FINISHER_SURE_DMG else FINISHER_TIER)
    lid = str(getattr(attacker, "roster_id", "") or "") if attacker is not None else ""
    ov = LEGEND_GRAPPLE_OVERRIDES.get(lid, {}).get((btn, ph))
    if ov:
        return ov, PHASE_TIER[ph]
    if lid:
        from movesets import wrestler_archetype
        arch = wrestler_archetype(lid, str(getattr(attacker, "ai_style", "")))
        atbl = ARCHETYPE_GRAPPLE_TABLE.get(arch)
        if atbl and btn in atbl:
            return atbl[btn][ph], PHASE_TIER[ph]
    if btn in TOWARD_MAP:
        return TOWARD_MAP[btn][ph], PHASE_TIER[ph]
    if btn.startswith("T") and len(btn) == 2:
        return TOWARD_TABLE[ph], PHASE_TIER[ph]
    return GRAPPLE_TABLE.get(btn, GRAPPLE_TABLE["A"])[ph], PHASE_TIER[ph]


def cpu_foul_would_dq(manager, w, move) -> bool:
    """True when this foul (Eye Rake, Low Blow) would be a second warning in front of the referee:
    a CPU heel then picks a clean move. Heels whose lock-up opener is an Eye Rake (Mountie, Honky Tonk,
    DiBiase, Rick Rude) got themselves disqualified inside a minute (WRC3, tools/match_harness.py)."""
    from moves import MOVE_DEFS
    if not MOVE_DEFS.get(str(move), {}).get("is_foul", False):
        return False
    ref, rules = getattr(manager, "_proto_ref", None), getattr(manager, "rules", None)
    if ref is None or not getattr(rules, "dq_enabled", True) or getattr(manager, "match_mode", "") not in ("SINGLES", "TAG TEAM"):
        return False
    warns = max(ref.dq_warnings.get(id(w), 0), ref.dq_warnings.get(getattr(w, "team", id(w)), 0))
    # he can't count on the ref still looking away when it lands (WRC23.4: a 9-second DQ): only a downed ref
    return warns >= 1 and not ref.is_bumped


def lockup_hint(defender, attacker=None) -> list[tuple[str, str]]:
    """What each lock-up input does right now (for the HUD)."""
    out = []
    for b in ("A", "B", "X"):
        out.append((b, match_flow.choose(b, defender, attacker)[0]))
    out.append(("->+A/B/X", match_flow.choose("TA", defender, attacker)[0]))
    out.append(("Y", WHIP))
    return [(b, attacker.finisher_name if m == "__FINISHER__" and attacker is not None else m) for b, m in out]


# AAA-2: 75% Signature -> 100% Finisher Two-Stage Climax
SIGNATURE_THRESHOLD = 75.0
SIGNATURE_MOVES: dict[str, str] = {
    "hogan": "BODY SLAM",
    "warrior": "BODY SLAM",
    "bret": "BACKBREAKER",
    "owen": "GERMAN SUPLEX",
    "hbk": "SWINGING NECKBREAKER",
    "macho": "VERTICAL SUPLEX",
    "undertaker": "CHOKESLAM",
    "vader": "POWERBOMB",
    "flair": "BACKBREAKER",
    "perfect": "VERTICAL SUPLEX",
    "razor": "BACK DROP",
    "diesel": "CHOKESLAM",
    "dibiase": "BACKBREAKER",
    "rude": "SWINGING NECKBREAKER",
    "yokozuna": "BODY SLAM",
    "andre": "CHOKESLAM",
    "bulldog": "VERTICAL SUPLEX",
    "sting": "DDT",
    "jake": "SWINGING NECKBREAKER",
    "bossman": "SPINEBUSTER",
    "bambam": "POWERBOMB",
    "bundy": "BODY SLAM",
}
ARCHETYPE_SIGNATURE_MOVES: dict[str, str] = {
    "powerhouse": "SPINEBUSTER",
    "giant": "CHOKESLAM",
    "technician": "GERMAN SUPLEX",
    "showstopper": "SWINGING NECKBREAKER",
    "brawler": "POWERBOMB",
    "dirty_heel": "DDT",
}


def is_signature_ready(w) -> bool:
    """True when momentum is in the 75%..99.9% Signature Climax band."""
    mom = float(getattr(w, "momentum", 0.0))
    return SIGNATURE_THRESHOLD <= mom < 100.0


def signature_move_for(w) -> str:
    lid = str(getattr(w, "roster_id", "") or "").lower()
    if lid in SIGNATURE_MOVES:
        return SIGNATURE_MOVES[lid]
    from movesets import wrestler_archetype
    arch = wrestler_archetype(lid, str(getattr(w, "ai_style", "")))
    return ARCHETYPE_SIGNATURE_MOVES.get(arch, "SPINEBUSTER")


# AAA-2: Paired Mid-Move Counter Map (authentic wrestling reversals by incoming throw)
# WRC5.2: an authored counter for every grapple, signature and finisher the 3D game throws. The value
# is the paired move the defender turns it into (every one is in grapple_moves_v2.PAIRED_MOVE_SPECS).
PAIRED_REVERSAL_MAP: dict[str, str] = {
    # suplexes: block the lift and take him over yourself
    "VERTICAL SUPLEX": "HIP TOSS", "GERMAN SUPLEX": "HIP TOSS", "BELLY-TO-BELLY SUPLEX": "HIP TOSS",
    "PERFECT-PLEX": "SNAP SUPLEX", "SNAP SUPLEX": "VERTICAL SUPLEX",
    # powerbombs and piledrivers: back-drop out of the lift (the Undertaker way: tombstone him back)
    "POWERBOMB": "BACK DROP", "JACKKNIFE POWERBOMB": "BACK DROP", "ROMAN POWERBOMB": "BACK DROP",
    "SYCHO POWERBOMB": "BACK DROP", "DEMOLITION DECAPITATION": "BACK DROP", "PILEDRIVER": "BACK DROP",
    "TOMBSTONE PILEDRIVER": "TOMBSTONE PILEDRIVER", "GREETINGS FROM ASBURY PARK": "BACK DROP",
    "RAZOR'S EDGE": "BACK DROP", "DOOMSDAY DEVICE": "BACK DROP",
    # slams and powerslams: slip down the back and drop him
    "BODY SLAM": "ARM DRAG", "GORILLA PRESS": "ATOMIC DROP", "BOSS MAN SLAM": "DDT", "LOD POWERSLAM": "DDT",
    "SMASH POWERSLAM": "DDT", "RUNNING POWERSLAM": "DDT", "SHOCK STICK SLAM": "DDT", "ANVIL FLATTENER": "ATOMIC DROP",
    "SAMOAN DROP": "SNAPMARE", "CHOKESLAM": "ARM DRAG", "BACKBREAKER": "SNAPMARE", "SPINEBUSTER": "DDT",
    "SCOOP POWERSLAM": "DDT", "SIDEWALK SLAM": "DDT", "FULL NELSON SLAM": "BACK DROP",
    # neck attacks: lift him out of it
    "DDT": "VERTICAL SUPLEX", "SNAKE DDT": "VERTICAL SUPLEX", "SCORPION DEATH DROP": "VERTICAL SUPLEX",
    "RUDE AWAKENING": "BACK DROP", "SWINGING NECKBREAKER": "BACK DROP", "SHAKE RATTLE & ROLL": "BACK DROP",
    "ROCKER DROPPER": "BACK DROP", "STONE COLD STUNNER": "BACK DROP", "DIAMOND CUTTER": "BACK DROP",
    # charges and strikes: catch the man coming in
    "THREE-POINT STANCE": "SPINEBUSTER", "THE WRITE-OFF": "SPINEBUSTER", "SPEAR": "SPINEBUSTER",
    "SWEET CHIN MUSIC": "RUSSIAN LEG SWEEP",
    # holds: break the grip and throw him off
    "CHOKEHOLD": "SNAPMARE", "SLEEPER HOLD": "BACK DROP", "MILLION DOLLAR DREAM": "BACK DROP",
    "FIGURE-FOUR": "RUSSIAN LEG SWEEP", "FIGURE-FOUR LEGLOCK": "RUSSIAN LEG SWEEP", "SHARPSHOOTER": "RUSSIAN LEG SWEEP",
    "EYE RAKE": "ARM DRAG", "ARM DRAG": "HIP TOSS", "HIP TOSS": "ARM DRAG", "SNAPMARE": "ARM DRAG",
    "BACK DROP": "HIP TOSS",
    # WRC26: kit and groggy moves
    "ATOMIC DROP": "SNAPMARE", "RUSSIAN LEG SWEEP": "HIP TOSS", "HEADBUTT": "EUROPEAN UPPERCUT",
    # WRC32: a set-up blow is answered with another
    "KNEE LIFT": "EUROPEAN UPPERCUT", "CLUBBING FOREARM": "KNEE LIFT", "EUROPEAN UPPERCUT": "CLUBBING FOREARM",
}
# Finishers that land on a man already down: the counter is to roll out of the way so the attacker crashes.
ROLL_AWAY_FINISHERS = frozenset({"ATOMIC LEG DROP", "MACHO ELBOW DROP", "EARTHQUAKE SPLASH", "AVALANCHE SPLASH",
                                 "VADER BOMB", "LEG DROP", "FROG SPLASH", "STINGER SPLASH", "FIST DROP"})
# WRC5.2: strike counters catch the strike and turn it into a throw (by the attacker's strike).
STRIKE_COUNTERS: dict[str, tuple[str, ...]] = {
    # WRC32: every other counter hurts him on his feet
    "punch": ("KNEE LIFT", "ARM DRAG", "EUROPEAN UPPERCUT", "HIP TOSS", "CLUBBING FOREARM", "SNAPMARE"),
    "kick": ("ATOMIC DROP", "RUSSIAN LEG SWEEP", "CLUBBING FOREARM"),
    "clothesline": ("BACK DROP", "ARM DRAG"),
    "dropkick": ("SIDEWALK SLAM",),
    "rope_rebound": ("SPINEBUSTER", "SIDEWALK SLAM", "SCOOP POWERSLAM"),
}


def start_strike_counter(sim, defender, attacker, sfx) -> str:
    """WRC5.2: the defender catches the attacker's strike and throws him with an authored counter.
    Returns the counter's name, or "" when it can't start (then the caller falls back to a plain stagger)."""
    m = getattr(sim, "match", None)
    if m is None or defender is attacker or m.is_busy(defender) or m.is_busy(attacker):
        return ""
    if defender.outside_ring != attacker.outside_ring:
        return ""
    choices = STRIKE_COUNTERS.get(str(getattr(attacker, "state", "")), STRIKE_COUNTERS["punch"])
    nth = int(getattr(defender, "proto_counter_n", 0))
    defender.proto_counter_n = nth + 1
    move = choices[nth % len(choices)]
    import math as _m
    from match_manager import Interaction
    it = Interaction("grapple", m.paired_anims, m.grapple_mode, rng=m.rng)
    it.p1, it.p2 = defender, attacker
    it.winner, it.loser = defender, attacker
    it.anchor_x = (defender.x + attacker.x) * 0.5
    it.anchor_y = (defender.y + attacker.y) * 0.5
    defender.set_facing_angle(_m.atan2(attacker.y - defender.y, attacker.x - defender.x))
    m.interactions.append(it)
    it.start_throw(move, sfx, m, whip_dir=0.0, callouts=None, allow_reverse=False, input_btn="X")
    it.proto_is_reversal = True
    tel = getattr(m, "telemetry", None)
    if tel is not None:
        tel.grapple_reversals += 1
    m.flash_banner(f"COUNTER!! {defender.name} — {move}!", 1.05)
    try:
        sfx.play("parry", x=defender.x)
        sfx.play_crowd_pop(0.7)
    except Exception:
        pass
    return move


def roll_away(it, defender, sfx, manager=None) -> bool:
    """WRC5.2: a finisher aimed at a downed man is countered by rolling clear: the attacker crashes."""
    atk = it.winner
    it.done = True
    defender.start_state("getup")
    import math as _m
    ang = _m.atan2(defender.y - atk.y, defender.x - atk.x)
    defender.x += _m.cos(ang) * 46.0
    defender.y += _m.sin(ang) * 46.0
    atk.start_state("down")
    atk.damage = min(100.0, float(atk.damage) + 8.0)
    atk.momentum = max(0.0, float(getattr(atk, "momentum", 0.0)) - 50.0)
    if manager is not None:
        manager.flash_banner(f"{defender.name} ROLLS AWAY!! {atk.name} CRASHES!", 1.2)
        tel = getattr(manager, "telemetry", None)
        if tel is not None:
            tel.grapple_reversals += 1
    try:
        sfx.play("mat", x=atk.x)
        sfx.play_crowd_pop(0.9)
    except Exception:
        pass
    return True


def try_evade_dodge(actor, stick_x: float, stick_y: float, ring, sfx=None) -> bool:
    """AAA-2: Crisp Guard+Stick Evade / Sidestep Dodge (0.24s invuln, 10 stamina, 0.85s cd)."""
    import math as _m
    if str(getattr(actor, "state", "")) not in ("idle", "walk", "run", "block"):
        return False
    now = float(getattr(actor, "proto_clock", 0.0))
    if now < float(getattr(actor, "evade_cd_until", 0.0)):
        return False
    if float(getattr(actor, "stamina", 100.0)) < 12.0:
        return False
    mag = _m.hypot(stick_x, stick_y)
    if mag < 0.35:
        return False
    ux, uy = stick_x / mag, stick_y / mag
    step = 42.0
    nx, ny = float(actor.x) + ux * step, float(actor.y) + uy * step
    if ring is not None:
        if getattr(actor, "outside_ring", False) and hasattr(ring, "clamp_ringside"):
            nx, ny = ring.clamp_ringside(nx, ny)
        else:
            lo_x, hi_x = ring.bounds_at_y(ny)
            nx = max(lo_x + 8.0, min(hi_x - 8.0, nx))
            ny = max(ring.min_y + 8.0, min(ring.max_y - 8.0, ny))
    actor.x, actor.y = nx, ny
    actor.stamina = max(0.0, float(getattr(actor, "stamina", 100.0)) - 10.0)
    actor.evade_invuln_until = now + 0.24
    actor.evade_cd_until = now + 0.85
    if sfx is not None:
        try:
            sfx.play("whiff", x=actor.x)
        except Exception:
            pass
    return True


GASSED_THRESHOLD = 22.0            # matches hud3d GASSED! warning (<= 22% stamina)
GASSED_SPEED_MULT = 0.78           # WRC16.2: visibly slower footwork & no sprint when gassed
GASSED_MASH_MULT = 0.76            # WRC16.2: weaker lock-up tug-of-war push when gassed
GASSED_REV_WINDOW_MULT = 1.35      # WRC16.2: wider opponent reversal window against a gassed attacker


def is_gassed(w) -> bool:
    """WRC16.2: Winded state at <= 22% stamina (matches HUD GASSED! badge)."""
    return float(getattr(w, "stamina", 100.0)) <= GASSED_THRESHOLD


def try_ringside_weapon_pull(sim, actor, sfx) -> str:
    """AAA-2: Pull a Steel Chair, Kendo Stick, or Trash Can from under the apron while outside."""
    if not getattr(actor, "outside_ring", False) or getattr(actor, "held_weapon", ""):
        return ""
    ring = getattr(sim, "ring", None)
    if ring is None or not hasattr(ring, "try_pickup_ringside_weapon"):
        return ""
    wpn = ring.try_pickup_ringside_weapon(actor.x, actor.y)
    if not wpn:
        return ""
    actor.held_weapon = wpn
    actor.weapon_uses = 3
    try:
        sfx.play("chair_pickup", x=actor.x)
    except Exception:
        pass
    sim.match.flash_banner(f"{actor.name} PULLS A {wpn}!", 1.1)
    return wpn


def try_weapon_swing(sim, actor, target, sfx) -> bool:
    """AAA-2: Swing held ringside weapon with heavy impact, commentary & Ref DQ check."""
    import math as _m
    wpn = str(getattr(actor, "held_weapon", "") or "")
    if not wpn or target is None or target.outside_ring != actor.outside_ring:
        return False
    if _m.hypot(target.x - actor.x, target.y - actor.y) > 128.0:
        return False
    # WRC16.1: Visually swing the held weapon using a crisp strike animation
    try:
        actor.facing_angle = _m.atan2(target.y - actor.y, target.x - actor.x)
        actor.start_state("punch")
    except Exception:
        pass
    dmg = 12.5 * float(getattr(target, "sim_dmg_scale", 1.0))
    target.damage = min(100.0, float(target.damage) + dmg)
    target.start_state("down")
    target.down_duration = max(float(getattr(target, "down_duration", 1.4)), 2.2)
    actor.add_momentum(14.0)
    uses = int(getattr(actor, "weapon_uses", 1)) - 1
    actor.weapon_uses = max(0, uses)
    if uses <= 0:
        actor.held_weapon = ""
    try:
        sfx.play("chair", x=target.x)
        sfx.play_crowd_pop(0.75)
    except Exception:
        pass
    sim.match.flash_banner(f"{wpn} SHOT BY {actor.name}!!", 1.2)
    comm = getattr(sim, "commentary", None)
    if comm is not None:
        comm.trigger("weapon_hit", a=actor.name, b=target.name, move=wpn, priority=82)
    # Referee DQ check in standard DQ-enabled singles/tag matches when Ref is watching!
    rules = getattr(sim, "rules", None)
    ref = getattr(sim, "ref", None)
    if (
        rules is not None
        and getattr(rules, "dq_enabled", True)
        and getattr(sim, "match_mode", "SINGLES") in ("SINGLES", "TAG TEAM")
        and ref is not None
        and ref.is_watching(actor.x, actor.y)
    ):
        wid = id(actor)
        warns = ref.dq_warnings.get(wid, 0) + 1
        ref.dq_warnings[wid] = warns
        if warns >= 2:
            sim.match.finalize_victory(
                target, actor,
                f"DISQUALIFICATION!! {actor.name} USED A {wpn}!",
                sim.wrestlers, sfx,
                elapsed=float(getattr(sim, "match_elapsed", 0.0)),
                reason="dq",
            )
        else:
            sim.match.flash_banner(f"REFEREE WARNING! DROP THE {wpn}!", 1.2)
    return True


def try_suicide_dive(sim, actor, sfx) -> bool:
    """AAA-2: Leap through the ropes onto an opponent standing on the ringside floor!"""
    import math as _m
    if getattr(actor, "outside_ring", False) or str(getattr(actor, "state", "")) not in ("rope_run", "rope_rebound"):
        return False
    from main import active_enemies
    out_foe = next(
        (e for e in active_enemies(actor, sim.wrestlers)
         if getattr(e, "outside_ring", False) and _m.hypot(e.x - actor.x, e.y - actor.y) <= 260.0),
        None,
    )
    if out_foe is None:
        return False
    actor.outside_ring = True
    actor.x, actor.y = out_foe.x, out_foe.y
    actor.vx = actor.vy = 0.0
    from ratings import aerial_power_mult
    dmg = 11.0 * aerial_power_mult(actor) * float(getattr(out_foe, "sim_dmg_scale", 1.0))
    out_foe.damage = min(100.0, float(out_foe.damage) + dmg)
    out_foe.start_state("down")
    out_foe.down_duration = 2.4
    actor.start_state("down")
    actor.down_duration = 1.25
    actor.add_momentum(18.0)
    try:
        sfx.play("dive_whoosh", x=actor.x)
        sfx.play("slam_heavy", x=out_foe.x)
        sfx.play_crowd_pop(0.92)
    except Exception:
        pass
    sim.match.flash_banner(f"SUICIDE DIVE BY {actor.name}!!", 1.35)
    comm = getattr(sim, "commentary", None)
    if comm is not None:
        comm.trigger("top_dive", a=actor.name, b=out_foe.name, priority=88)
    return True


def try_crawling_cover(sim, actor, sfx) -> bool:
    """AAA-2: Exhausted wrestler who is down near a heavily damaged downed foe crawls over for a desperation pin!"""
    import math as _m
    if str(getattr(actor, "state", "")) != "down" or getattr(sim.match, "is_victory", False):
        return False
    if not getattr(getattr(sim, "rules", None), "win_pin", True):
        return False
    from main import active_enemies
    foe = next(
        (e for e in active_enemies(actor, sim.wrestlers)
         if e.outside_ring == actor.outside_ring and str(getattr(e, "state", "")) == "down"
         and float(getattr(e, "damage", 0.0)) >= 70.0
         and _m.hypot(e.x - actor.x, e.y - actor.y) <= 135.0
         and not sim.match.is_busy(e)),
        None,
    )
    if foe is None:
        return False
    actor.x = foe.x + (-18.0 if actor.x < foe.x else 18.0)
    actor.y = foe.y
    actor.start_state("idle")
    sim.match.flash_banner("DESPERATION CRAWLING COVER!!", 1.2)
    return bool(sim.match.try_pin(actor, foe, sfx))
LEGENDS = ("hogan", "warrior")
PASS_BUTTONS = {"TARGET", "GUARD", "BACK", "START"}       # non-move inputs pass straight through
_installed = False


def allow_legends(ids) -> None:
    """Make these legends playable in the prototype even when they are stored (not in
    assets/roster_active.json): every legend with a live model can be picked with --p1 / --p2.
    The game's own active roster is not changed."""
    import roster
    roster._ACTIVE_SET = frozenset(roster._ACTIVE_SET) | frozenset(ids)


def substitute(move: str, attacker=None, btn: str = "A", defender=None) -> str:
    """Every throw in the prototype comes from the tables (a reversal is the A move for the reverser
    against this opponent); finishers and the running counters stay as they are."""
    if move in RUNNING_SUBSTITUTE:
        return RUNNING_SUBSTITUTE[move]
    if move in ALLOWED or move == str(getattr(attacker, "finisher_name", "")):
        return move
    if defender is not None:
        return grapple_move(btn, defender)[0]
    return GRAPPLE_TABLE.get(btn, GRAPPLE_TABLE["A"])[0]


CLIPS = ("stance", "walk", "run", "punch", "kick", "hit", "body_hit", "fall", "down", "getup", "tie", "cover",
         "taunt", "mv-body-slam-atk", "mv-body-slam-vic", "mv-vertical-suplex-atk", "mv-vertical-suplex-vic")
SPACING_IN = 40.0                     # centre to centre: room for a punch to travel (stances lean in)
STRIKE_REACH_PLUS = {"punch": 24.0, "kick": 26.0}   # px added to the sim's strike reach to match
STEP_IN_FROM_PX = 150.0               # a strike steps in from this far (about 55 in)
STEP_IN_MAX_V = 330.0                 # ... at most this fast (px/s): one quick step
CPU_FIN_FROM_DMG = 50.0               # WRC32: the CPU keeps its finisher for a man this beaten
CPU_LOCKUP_GAP = (7.0, 12.0)          # seconds between CPU lock-up attempts
HIT_KNOCKBACK = {"punch": 1.4, "kick": 3.2}   # x the sim's hit push (about 4 in): punch ~6 in, kick ~13 in
CIRCLE_PERIOD, CIRCLE_TICKS = 480, 230   # later in the match: circle ~4 s of every 8 s (when in range)
FREE_STATES = {"idle", "walk", "run", "block", "punch", "kick", "hit", "taunt", "dizzy", "getup"}   # no walking through a groggy man or one getting up


SUPLEX_SLOW = ((0.0, 0.42, 0.55), (0.42, 0.8, 0.22))   # (from, to, speed) over the choreography progress


def suplex_time_scale(it) -> float:
    """On-screen speed through the delayed suplex: a deliberate lift, a long hang upside down,
    then the fall at full speed (about 1.7 s from the lift to the landing)."""
    from render3d.sim_bridge import move_progress
    p = move_progress(it)
    for a, b, s in SUPLEX_SLOW:
        if a <= p < b:
            return s
    return 1.0


SPRINT_TIME = 1.4                     # seconds a Y press sprints for
SPRINT_MULT = 1.95                    # x walking speed
CPU_SPRINT_FROM_IN = 100.0            # the CPU sprints to close a gap at least this wide


def sprint_speed(sim) -> None:
    """Sprinting: walking speed scaled up while the sprint lasts (Y for a player; the CPU runs at a
    far-off opponent). Only plain movement - no rope runs, no running attacks."""
    from sim_style import PX_PER_IN
    now = float(getattr(sim, "match_elapsed", 0.0))
    ws = [w for w in sim.wrestlers if getattr(w, "role", "active") == "active"]
    for w in ws:
        base = getattr(w, "proto_base_speed", None)
        if base is None:
            base = w.proto_base_speed = float(getattr(w, "speed_mult", 1.0))
        sprint = now < float(getattr(w, "proto_sprint_until", -1.0))
        if w.control == "CPU" and str(w.state) == "walk":
            opp = min((o for o in ws if o is not w), key=lambda o: (o.x - w.x) ** 2 + (o.y - w.y) ** 2, default=None)
            if opp is not None and ((opp.x - w.x) ** 2 + (opp.y - w.y) ** 2) ** 0.5 / PX_PER_IN > CPU_SPRINT_FROM_IN:
                sprint = True
        if is_gassed(w):
            w.speed_mult = base * GASSED_SPEED_MULT
        else:
            w.speed_mult = base * (SPRINT_MULT if (sprint and str(w.state) == "walk") else 1.0)


# CPU fighting style overrides for the prototype. Mr. Perfect's "technical" style makes the CPU lock
# up almost every exchange; with the basics move set that meant long chains of low-damage takedowns
# and 13-minute matches (others ~8). As an all-rounder he still wins plenty, in ~9.5.
CPU_STYLE = {"perfect": "allrounder"}
HEAL_KEEP = 0.8                       # resting can heal at most 20 % of the damage taken
CPU_DROPPED_BUTTONS = {"TAUNT", "RING"}   # CPU decisions with no move in the prototype (FIN becomes a lock-up)
SPIN_KICKERS: set = set()             # (Owen's spinning heel kick: removed - it never read right)
CPU_GUARD_UP_PER_S = 0.55             # chance per second of covering up with the opponent close
CPU_GUARD_HOLD = (0.5, 1.0)           # seconds the guard stays up
CPU_REACT_BLOCK = 0.08                # chance of throwing the guard up at a strike already coming (a parry)
CPU_ATTACK_BLOCKER = 0.35             # chance per decision of punching a covered-up opponent (to the body)
BODY_SHOT_BEATS_GUARD = 0.6           # share of body shots that get in under a high guard
GUARD_RANGE_IN = 54.0


def cpu_guard_tactics(w, dec, rng=None):
    """The CPU and the guard: it covers up now and then when the opponent is in range (a held guard
    blocks; a guard thrown up as a strike arrives is a parry - kept rare), and when the opponent is
    covered up it goes to the body, which gets in under the guard."""
    import random as _random
    from sim_style import PX_PER_IN
    r = rng or _random
    if getattr(w, "control", "CPU") != "CPU":
        return dec
    opp = getattr(w, "target", None)
    if opp is None or str(w.state) not in ("idle", "walk", "block"):
        return dec
    now = float(getattr(w, "proto_clock", 0.0))
    dist = ((opp.x - w.x) ** 2 + (opp.y - w.y) ** 2) ** 0.5 / PX_PER_IN
    ost = str(opp.state)
    # covered-up opponent in range: punch (trigger_punch turns it into a body shot)
    if ost == "block" and dist <= GUARD_RANGE_IN and getattr(w, "ai_attack_cooldown", 0.0) <= 0.0 \
            and str(w.state) != "block" and r.random() < CPU_ATTACK_BLOCKER:
        w.ai_attack_cooldown = 0.45
        dec.btn = "A"
        dec.blocking = False
        return dec
    if now < float(getattr(w, "proto_block_until", -1.0)):
        dec.blocking, dec.btn = True, ""
        dec.move_x = dec.move_y = 0.0
        return dec
    if dist > GUARD_RANGE_IN or dec.btn:
        return dec
    # a strike already on its way: rarely reacts in time (a late guard is a parry)
    prof = _cpu_profile(w)
    if ost in ("punch", "kick"):
        n = (id(opp), int(getattr(opp, "proto_strike_n", 0)))
        if getattr(w, "proto_seen_strike", None) != n:
            w.proto_seen_strike = n
            if r.random() < CPU_REACT_BLOCK * prof["react_mult"] * float(getattr(w, "diff_react_block", 1.0)):
                w.proto_block_until = now + 0.45
                dec.blocking, dec.btn = True, ""
        return dec
    # squared up: cover up for a moment now and then
    if ost in ("idle", "walk") and r.random() < (CPU_GUARD_UP_PER_S * prof["guard_mult"]) / 60.0:
        w.proto_block_until = now + CPU_GUARD_HOLD[0] + (CPU_GUARD_HOLD[1] - CPU_GUARD_HOLD[0]) * r.random()
        dec.blocking, dec.btn = True, ""
        dec.move_x = dec.move_y = 0.0
    return dec


CPU_ADAPT_MEMORY = 25.0               # seconds the CPU remembers having its strikes countered
CPU_ADAPT_PER_COUNTER = 0.22          # ... each one makes its next strike this much likelier a lock-up


def cpu_adapt(w, dec, rng=None):
    """D3 habit-reading: a player who keeps countering the CPU's strikes sees fewer of them - the
    CPU goes to the lock-up instead (odds by level, w.diff_adapt; it forgets after 25 s)."""
    import random as _random
    k = float(getattr(w, "diff_adapt", 0.0))
    if k <= 0.0 or dec.btn not in ("A", "B"):
        return dec
    now = float(getattr(w, "proto_clock", 0.0))
    hist = [t for t in w.__dict__.get("proto_countered_at", ()) if now - t < CPU_ADAPT_MEMORY]
    w.__dict__["proto_countered_at"] = hist
    if hist and (rng or _random).random() < min(0.85, k * CPU_ADAPT_PER_COUNTER * len(hist)):
        dec.btn = "X"
    return dec


def let_him_up(w, dec):
    """WRC31.1: the CPU gives a rising man room and squares up, instead of swinging at him."""
    t = getattr(w, "target", None)
    if t is None or str(w.state) not in ("idle", "walk", "block"):
        return dec
    rising = str(t.state) == "getup" and float(t.state_time) < 0.85 * max(0.1, float(getattr(t, "getup_dur", 1.0) or 1.0))
    if not rising and float(getattr(t, "wakeup_guard", 0.0)) <= 0.40:
        return dec
    if dec.btn in ("A", "B", "X", "FIN"):
        dec.btn = ""
        w.ai_attack_cooldown = min(float(getattr(w, "ai_attack_cooldown", 0.0)), 0.15)
    dx, dy = t.x - w.x, t.y - w.y
    d = (dx * dx + dy * dy) ** 0.5 or 1.0
    k = -0.45 if d < LET_UP_PX - 15.0 else (0.5 if d > LET_UP_PX + 25.0 else 0.0)
    dec.move_x, dec.move_y = dx / d * k, dy / d * k
    return dec


LET_UP_PX = 125.0                     # ... about 45 in away: one step from a strike

CPU_COVER_FROM_DMG = 50.0             # the CPU covers a downed opponent this beaten ...
CPU_COVER_PER_S = 1.2                 # ... about this often per second once standing over him


def cpu_cover(w, dec, rng=None):
    """Go for the pin on a downed, beaten opponent (disabled automatically in LMS / Tables Match)."""
    import random as _random
    r = rng or _random
    t = getattr(w, "target", None)
    if getattr(w, "_proto_no_pin", False):
        return dec
    if (t is None or dec.btn or str(w.state) not in ("idle", "walk") or str(t.state) != "down"
            or float(getattr(t, "damage", 0.0)) < CPU_COVER_FROM_DMG or not w.near_downed(t)):
        return dec
    if r.random() < CPU_COVER_PER_S / 60.0:
        dec.btn = "X"
        dec.move_x = dec.move_y = 0.0
    return dec


def mash_strength(w) -> float:
    """How hard a wrestler pushes in the tug-of-war: power + grapple skill (moderated so technical
    wrestlers can still beat giants), less as he wears down and tires."""
    from sim_grapple import wear
    try:
        from ratings import grapple_advantage_mult
        g_adv = 0.5 + 0.5 * grapple_advantage_mult(w)
    except Exception:
        g_adv = 1.0
    pm = (0.55 + 0.45 * float(getattr(w, "power_mult", 1.0))) * g_adv
    gassed_k = GASSED_MASH_MULT if is_gassed(w) else 1.0
    return pm * (1.0 - 0.45 * wear(w)) * (0.75 + 0.25 * float(getattr(w, "stamina", 100.0)) / 100.0) * gassed_k


def _toward(it, who, sx, sy) -> bool:
    other = it.p2 if who is it.p1 else it.p1
    dx, dy = other.x - who.x, other.y - who.y
    d = (dx * dx + dy * dy) ** 0.5 or 1.0
    return (sx * dx + sy * dy) / d > 0.5


def mash_press(it, who, btn, sx, sy) -> None:
    """A player's button press in the lock-up: always latches move choice immediately,
    while capping credited mash push rate to `MASH_HUMAN_MAX_HZ` and rewarding the
    200 ms timed leverage window (`MASH_LEVERAGE_WINDOW`) with a 1.75x surge."""
    # Always latch the selected move even during grace or between rate-limited pushes - except a
    # CPU's: it planned its move when the tie began (tier by match psychology and difficulty), and
    # its pushes during the tug-of-war are just pushes (they used to overwrite the plan with
    # whatever it pressed, so a CPU that meant a big move threw a headbutt)
    plan = getattr(it, "sim_cpu_plan", {}).get(id(who)) if getattr(who, "control", "") == "CPU" else None
    if plan is not None:
        it.proto_last[id(who)] = plan[1]
    else:
        it.proto_last[id(who)] = ("T" + btn) if (btn in ("A", "B", "X") and _toward(it, who, sx, sy)) else btn
        it.proto_human_pressed = True
    it.__dict__.setdefault("proto_stick", {})[id(who)] = (sx, sy)
    # WRC18.1: Optional Timing Lock-Up mode (single timed button press in the gold leverage sweet spot)
    if getattr(who, "control", "CPU") != "CPU" and active_lockup_mode() == "TIMING":
        tried = it.__dict__.setdefault("proto_timing_tried", set())
        wid = id(who)
        if wid in tried:
            return
        tried.add(wid)
        sign = 1.0 if who is it.p1 else -1.0
        t_now = float(it.sim_tie_t)
        if TIMING_SWEET_WINDOW[0] <= t_now <= TIMING_SWEET_WINDOW[1]:
            it.proto_timing_result = "PERFECT!"
            it.proto_mash = sign * 1.0
        elif TIMING_NEAR_WINDOW[0] <= t_now <= TIMING_NEAR_WINDOW[1]:
            it.proto_timing_result = "EARLY" if t_now < TIMING_SWEET_WINDOW[0] else "LATE"
            it.proto_mash = max(-1.0, min(1.0, it.proto_mash + sign * 0.52 * mash_strength(who)))
        else:
            it.proto_timing_result = "WHIFF"
            it.proto_mash = max(-1.0, min(1.0, it.proto_mash - sign * 0.25))
        return
    if it.sim_tie_t < MASH_GRACE:
        return
    # Token-bucket rate limiter capped at MASH_HUMAN_MAX_HZ: prevents macro spam while ensuring
    # faster human mashing (e.g. 7-9 Hz) saturates smoothly at the cap instead of aliasing down
    # to half rate (dropping every other press).
    buckets = it.__dict__.setdefault("proto_mash_bucket", {})
    wid = id(who)
    rate_cap = max(1.0, float(MASH_HUMAN_MAX_HZ))
    if wid not in buckets:
        tokens = min(1.0, 0.50 + max(0.0, it.sim_tie_t - MASH_GRACE) * rate_cap)
    else:
        prev_tok, prev_t = buckets[wid]
        tokens = min(1.0, prev_tok + max(0.0, it.sim_tie_t - prev_t) * rate_cap)
    if tokens < 0.15:
        return
    credit = min(1.0, tokens)
    buckets[wid] = (tokens - credit, it.sim_tie_t)
    lev_bonus = 0.0
    lev_used = it.__dict__.setdefault("proto_lev_used", set())
    if MASH_LEVERAGE_WINDOW[0] <= it.sim_tie_t <= MASH_LEVERAGE_WINDOW[1] and wid not in lev_used:
        lev_used.add(wid)
        lev_bonus = MASH_LEVERAGE_MULT - 1.0
    sign = 1.0 if who is it.p1 else -1.0
    it.proto_mash = max(-1.0, min(1.0, it.proto_mash + sign * MASH_PER_PRESS * (credit + lev_bonus) * mash_strength(who)))


def try_lift_reversal(it, defender, sfx, manager=None) -> bool:
    """Single-attempt Guard reversal window during the first `LIFT_REVERSAL_WINDOW_S` of a throw setup.

    One attempt per throw (`proto_rev_tried`). C3: a reversal can itself be reversed, up to
    `REVERSAL_DEPTH_MAX` deep, each time inside a window `REVERSAL_DEPTH_SHRINK` x shorter.
    """
    if it is None or it.done or it.kind != "grapple" or it.phase != "throw":
        return False
    depth = int(getattr(it, "proto_rev_depth", 0))
    if it.loser is not defender or depth >= REVERSAL_DEPTH_MAX:
        return False
    if getattr(it, "proto_rev_tried", False):
        return False
    it.proto_rev_tried = True
    el = float(getattr(it, "timer", 0.0))
    win = LIFT_REVERSAL_WINDOW_S
    if str(it.move_name) == str(getattr(it.winner, "finisher_name", "")):
        # difficulty: a finisher can be reversed only on HARD / LEGEND (tighter there), both ways
        win = float(getattr(defender, "diff_fin_window", LIFT_REVERSAL_WINDOW_S))
    win *= REVERSAL_DEPTH_SHRINK ** depth
    if is_gassed(it.winner):
        win *= GASSED_REV_WINDOW_MULT
    if not (0.04 <= el <= win):
        return False
    # Clean lift reversal: authentic paired counter escape (or Shock Roll-Up on a Finisher reversal!)
    orig_atk = it.winner
    orig_move = str(getattr(it, "move_name", "") or "").upper()
    if orig_move in ROLL_AWAY_FINISHERS:
        it.proto_rolled = True
        return roll_away(it, defender, sfx, manager)
    is_fin_rev = (orig_move == str(getattr(orig_atk, "finisher_name", "")).upper())
    it.winner = defender
    it.loser = orig_atk
    it.move_name = PAIRED_REVERSAL_MAP.get(orig_move, REVERSAL_MOVES[depth % len(REVERSAL_MOVES)])
    it.proto_shock_rollup = bool(is_fin_rev and float(getattr(defender, "damage", 0.0)) >= 55.0)
    it.timer = 0.0
    it.move_tick = 0
    it.impact_fired = False
    it.secondary_impact_fired = False
    it.damage_applied = False
    it.defender_released = False
    it.throw_start_atk = (defender.x, defender.y, defender.z)
    it.throw_start_vic = (orig_atk.x, orig_atk.y, orig_atk.z)
    defender.start_state("throw_atk")
    orig_atk.start_state("throw_vic")
    it.sim_result = "reversed"
    it.proto_is_reversal = True
    it.proto_rev_depth = depth + 1
    it.proto_rev_tried = False                # the man just reversed gets his own single try (C3)
    it.__dict__.pop("proto_cpu_rev", None)
    try:
        sfx.play("guard_block")
    except Exception:
        pass
    return True


def _mash_won(it, sfx, manager, callouts, sg) -> bool:
    if abs(it.proto_mash) < 1.0:
        return False
    win = it.p1 if it.proto_mash > 0 else it.p2
    lose = it.p2 if win is it.p1 else it.p1
    sg.execute(it, win, lose, it.proto_last.get(id(win), "A"), 0.0, sfx, manager, callouts)
    return True


_CPU_MASH_REACT = {"EASY": 0.42, "NORMAL": 0.34, "HARD": 0.08, "LEGEND": 0.0}


def mash_update(it, dt, sfx, manager, callouts, sg) -> None:
    it.sim_tie_t += dt
    for w in (it.p1, it.p2):
        w.pose_override = "grapple_lock"
    # a press that filled the meter wins before the CPU's push this frame (checking only after it
    # meant a human could never quite reach the end - every lock-up went to the CPU or timed out)
    if _mash_won(it, sfx, manager, callouts, sg):
        return
    if it.sim_tie_t >= MASH_GRACE:
        for w, sign in ((it.p1, 1.0), (it.p2, -1.0)):
            if w.control == "CPU":
                other = it.p2 if w is it.p1 else it.p1
                if other.control != "CPU":
                    # D2: the CPU pushes at a share of the cap a human is credited (the 'mash'
                    # knob: under 1 below HARD, parity at HARD, a little over it at LEGEND).
                    # Give a real human a brief visual reaction window before the CPU starts
                    # pushing (unless the human already began pressing).
                    diff = str(getattr(manager, "ai_difficulty", "NORMAL")).upper()
                    react = _CPU_MASH_REACT.get(diff, 0.25)
                    if active_lockup_mode() == "TIMING" and id(other) not in it.__dict__.get("proto_timing_tried", ()) and it.sim_tie_t < TIMING_SWEET_WINDOW[1] + 0.08:
                        continue
                    if not getattr(it, "proto_human_pressed", False) and it.sim_tie_t < MASH_GRACE + react:
                        continue
                    import difficulty3d
                    rate = MASH_HUMAN_MAX_HZ * difficulty3d.cpu_mash(w, diff) * (
                        1.0 + MASH_CPU_VS_HUMAN_VAR * max(-1.0, min(1.0, it.proto_noise / 0.6)))
                    cpu_leverage(it, w, sign, difficulty3d.cpu_leverage_chance(w, diff))
                else:
                    rate = MASH_CPU_RATE * (1.0 + (it.proto_noise if sign > 0 else -it.proto_noise))
                it.proto_mash += sign * rate * dt * MASH_PER_PRESS * mash_strength(w)
                plan = it.sim_cpu_plan.get(id(w))
                if plan is not None:
                    it.proto_last.setdefault(id(w), plan[1])
        it.proto_mash = max(-1.0, min(1.0, it.proto_mash))
    if _mash_won(it, sfx, manager, callouts, sg):
        return
    if it.sim_tie_t >= MASH_TIMEOUT:
        # D2: equal pushes can't settle it, so the bell does: the man ahead wins, dead even breaks
        # (a narrow lead only sometimes holds: the closer it is, the likelier a break - so a CPU
        # a shade faster than you wins more lock-ups, not all of them)
        lead = abs(it.proto_mash)
        if lead < MASH_EVEN or it.rng.random() > min(1.0, lead / MASH_SURE_LEAD):
            it.sim_result = "stalemate"
            it._break_stalemate(sfx, manager, callouts=callouts)
        else:
            win = it.p1 if it.proto_mash > 0 else it.p2
            btn = it.proto_last.get(id(win), "A")
            import chain_wrestling as CW
            if CW.wants_hold(it, win, btn, at_bell=True, manager=manager):
                CW.start_hold(it, win, it.p2 if win is it.p1 else it.p1, CW.HOLD_FOR_BUTTON[btn], sfx, manager)
                return
            it.proto_mash = 1.0 if it.proto_mash > 0 else -1.0
            _mash_won(it, sfx, manager, callouts, sg)


def cpu_leverage(it, w, sign: float, p: float) -> None:
    """D2: the CPU finds the timed leverage burst too (rolled once per lock-up, odds by level)."""
    if p <= 0.0 or not (MASH_LEVERAGE_WINDOW[0] <= it.sim_tie_t <= MASH_LEVERAGE_WINDOW[1]):
        return
    lev_used = it.__dict__.setdefault("proto_lev_used", set())
    if id(w) in lev_used:
        return
    lev_used.add(id(w))
    if it.rng.random() < p:
        it.proto_mash += sign * MASH_PER_PRESS * (MASH_LEVERAGE_MULT - 1.0) * mash_strength(w)


BRIDGE_PIN_MOVES = {"PERFECT-PLEX"}
RIP_PIN_MOVES = {"TOMBSTONE PILEDRIVER"}
DOWNED_FINISHER_MOVES = {
    "ATOMIC LEG DROP", "HOLLYWOOD LEG DROP", "SHARPSHOOTER", "MACHO ELBOW DROP",
    "VADER BOMB", "EARTHQUAKE SPLASH",
    "FIGURE-FOUR", "FIGURE-FOUR LEGLOCK", "SLEEPER HOLD", "MILLION DOLLAR DREAM",
}


def bridge_pin(sim, att, vic, sfx) -> bool:
    """Roll straight into a bridging pin: the attacker ends beside the man's shoulders (in reach of
    the cover) and the pin starts at once."""
    import math as _m
    if str(att.state) in ("getup", "down", "fall"):
        att.start_state("idle")
    hx, hy = vic.forward() if getattr(vic, "down_prone", False) else (-vic.forward()[0], -vic.forward()[1])
    from sim_style import PX_PER_IN
    att.x, att.y = vic.x + hx * 14.0 * PX_PER_IN, vic.y + hy * 14.0 * PX_PER_IN
    att.set_facing_angle(_m.atan2(vic.y - att.y, vic.x - att.x))
    att.proto_bridge_pin = True
    ok = bool(sim.match.try_pin(att, vic, sfx))
    if not ok:
        att.proto_bridge_pin = False
    return ok


def rip_pin(sim, att, vic, sfx) -> bool:
    """Undertaker's Rest In Peace pin cover after Tombstone Piledriver: stays kneeling and folds
    the opponent's arms cleanly across their chest into the iconic RIP pinfall cover."""
    import math as _m
    if not bool(getattr(getattr(sim.match, "rules", None), "win_pin", True)):
        return False
    if str(getattr(sim.match, "match_mode", "")) in ("LADDER", "ROYAL RUMBLE", "LAST MAN STANDING", "TABLES"):
        return False
    if str(att.state) in ("getup", "down", "fall"):
        att.start_state("idle")
    from sim_style import PX_PER_IN
    hx, hy = vic.forward() if getattr(vic, "down_prone", False) else (-vic.forward()[0], -vic.forward()[1])
    att.x, att.y = vic.x + hx * 16.0 * PX_PER_IN, vic.y + hy * 16.0 * PX_PER_IN
    att.set_facing_angle(_m.atan2(vic.y - att.y, vic.x - att.x))
    att.proto_rip_pin = True
    ok = bool(sim.match.try_pin(att, vic, sfx))
    if not ok:
        att.proto_rip_pin = False
    return ok
CPU_WHIP_CORNER = 0.35                # how often the CPU whips the man into a corner


def whip_direction(sim) -> None:
    """The Irish whip sends the man where the stick points (a neutral stick: straight away from the
    attacker; the CPU now and then picks a corner). The engine's free-facing release kept a stale
    running direction."""
    import math as _m
    for it in sim.match.interactions:
        if (it.done or it.kind != "grapple" or str(it.move_name) != WHIP or not getattr(it, "defender_released", False)
                or getattr(it, "proto_whip_set", False) or it.loser is None or it.winner is None):
            continue
        it.proto_whip_set = True
        att, vic = it.winner, it.loser
        sx, sy = getattr(it, "proto_stick", {}).get(id(att), (0.0, 0.0))
        if att.control == "CPU" and it.rng.random() < (0.9 if superplex_ready(att, vic) else CPU_WHIP_CORNER):
            cs = [(cx, cy) for _, cx, cy in getattr(sim.ring, "corner_points", lambda: [])()] if hasattr(sim.ring, "corner_points") else []
            if not cs:
                from sim_style import CENTER_X, CENTER_Y, ROPE_HALF
                cs = [(CENTER_X + ax * ROPE_HALF, CENTER_Y + ay * ROPE_HALF) for ax in (-1, 1) for ay in (-1, 1)]
            cx, cy = min(cs, key=lambda c: (c[0] - vic.x) ** 2 + (c[1] - vic.y) ** 2)
            sx, sy = cx - vic.x, cy - vic.y
        m = _m.hypot(sx, sy)
        if m > 0.35 or (m > 1e-6 and att.control == "CPU"):
            dx, dy = sx / m, sy / m
        else:
            dx, dy = vic.x - att.x, vic.y - att.y
            d = _m.hypot(dx, dy) or 1.0
            dx, dy = dx / d, dy / d
        vic.rope_vec = (dx, dy)
        vic.rope_dir = 1.0 if dx >= 0.0 else -1.0
        vic.whipped_run = True
        vic.whipped_by = att
        vic.whipped_dropkick_used = False
        vic.set_facing_angle(_m.atan2(dy, dx))


DIVE_MISS_DAMAGE = 7.0                # a dive onto nothing: crashes and sells
DIVE_MISS_DOWN = 1.8
CPU_CLIMB_CHANCE = 0.4                # per knockdown, when the CPU is near enough to a corner
CPU_CLIMB_FROM_IN = 170.0
CPU_DIVE_REACH_IN = 110.0             # the dive's homing can't cover more than this (its speed is capped)
CPU_SPLASH_PER_S = 1.5                # chance per second of charging a man slumped in the corner
CPU_PERCH_WAIT = 2.0                  # seconds on top before he gives up and climbs down


SUPERPLEX_FROM_DMG = 40.0             # a man slumped in the corner this beaten gets the superplex ...
ONE_ON_ONE = ("SINGLES", "TAG TEAM", "STEEL CAGE", "NO DQ")     # in a crowd it only leaves hurt men by the ropes
CPU_SUPERPLEX_TRY = 0.45              # a set-up man this worn: the CPU whips him into the corner for it
SUPERPLEX_REST_S = 45.0               # ... at most this often


def superplex_ready(attacker, victim) -> bool:
    from combat_rules import can_use_pack06_move
    now = float(getattr(attacker, "proto_clock", 0.0))
    return (float(getattr(victim, "damage", 0.0)) >= SUPERPLEX_FROM_DMG
            and can_use_pack06_move(attacker, "SUPERPLEX") and can_use_pack06_move(victim, "SUPERPLEX")
            and now >= float(getattr(attacker, "proto_superplex_at", -1.0)))


def _square_up_in_corner(attacker, victim) -> None:
    """In front of him, facing out over the turnbuckle: the climb and the fall back into the ring follow
    the corner's diagonal."""
    import math as _m
    from sim_style import CENTER_X, CENTER_Y, PX_PER_IN, ROPE_HALF
    ax, ay = (1.0 if victim.x > CENTER_X else -1.0), (1.0 if victim.y > CENTER_Y else -1.0)
    k = ROPE_HALF - 24.0
    victim.x, victim.y = CENTER_X + ax * k, CENTER_Y + ay * k
    u = 26.0 * PX_PER_IN / _m.sqrt(2.0)
    attacker.x, attacker.y = victim.x - ax * u, victim.y - ay * u
    attacker.set_facing_angle(_m.atan2(ay, ax))
    victim.set_facing_angle(_m.atan2(-ay, -ax))
    attacker.proto_superplex_at = float(getattr(attacker, "proto_clock", 0.0)) + SUPERPLEX_REST_S


def corner_move(manager, attacker, victim, sfx, kind="grapple", callouts=None, stick_y=0.0) -> bool:
    """On a man slumped in the corner: the archetype's running corner move, or its X / X + stick move
    (WRC5.3: three per archetype)."""
    from match_manager import Interaction
    from sim_style import PX_PER_IN
    if manager.is_busy(attacker) or manager.is_busy(victim) or str(getattr(victim, "state", "")) != "corner_stun":
        return False
    d = ((attacker.x - victim.x) ** 2 + (attacker.y - victim.y) ** 2) ** 0.5 / PX_PER_IN
    corner = archetype_moves(attacker)["corner"]
    third_charges = CORNER_STYLES.get(corner[2], ("", ""))[0] == "charge"
    if kind == "splash":                       # running A
        mv = corner[0]
    elif kind == "splash_b":                   # running B: the second charge, if the archetype has one
        mv = corner[2] if third_charges else corner[0]
    else:                                      # X, X + stick
        mv = corner[2] if (abs(float(stick_y)) > 0.35 and not third_charges) else corner[1]
    if kind == "grapple" and superplex_ready(attacker, victim) and d <= 46.0:
        mv = "SUPERPLEX"
    style = "stand" if mv == "SUPERPLEX" else CORNER_STYLES.get(mv, ("charge", ""))[0]
    if d > (64.0 if style == "charge" else 46.0):
        return False
    it = Interaction("grapple", manager.paired_anims, manager.grapple_mode, rng=manager.rng)
    it.winner = it.p1 = attacker
    it.loser = it.p2 = victim
    attacker.stamina = max(0.0, float(getattr(attacker, "stamina", 100.0)) - 6.0)
    if mv == "SUPERPLEX":
        _square_up_in_corner(attacker, victim)
    it.start_throw(mv, sfx, manager, callouts=callouts, allow_reverse=False)
    manager.interactions.append(it)
    return True


GROUND_FNS = {"STOMP": "trigger_stomp", "ELBOW DROP": "trigger_elbow_drop", "KNEE DROP": "trigger_knee_drop",
              "FIST DROP": "trigger_fist_drop", "LEG DROP": "trigger_leg_drop"}


def _ground_fn(w, name: str):
    """The Wrestler method for a ground attack by name (knee and fist drops in every feel, WRC5.3)."""
    meth = GROUND_FNS.get(str(name).upper(), "trigger_stomp")
    if meth in ("trigger_knee_drop", "trigger_fist_drop"):
        raw = getattr(type(w), "_proto_raw_" + meth, None)
        if raw is not None:
            return lambda *a, **k: raw(w, *a, **k)
    return getattr(w, meth)


def top_rope_move(w, btn: str) -> tuple[str, str]:
    """WRC5.3: (name, dive_variant) of this wrestler's top-rope move for A / X / B. Super-heavyweights
    keep to a second-rope splash (combat_rules' rule)."""
    try:
        from combat_rules import _is_super_heavy_actor
        if _is_super_heavy_actor(w):
            return "2ND ROPE SPLASH", ""
    except Exception:
        pass
    top = archetype_moves(w)["top"]
    return top.get(btn if btn in top else "A")


def dive_landing(w, hit: bool) -> None:
    """A dive that found nobody: he crashes face first and stays down selling it."""
    if hit:
        return
    w.damage = min(100.0, float(w.damage) + DIVE_MISS_DAMAGE * float(getattr(w, "sim_dmg_scale", 1.0)))
    w.since_hit_timer = 0.0
    w.start_state("down")
    w.down_prone = True                       # face first (after start_state, which resets it)
    w.down_duration = DIVE_MISS_DOWN
    w.proto_dive_crash = float(getattr(w, "proto_clock", 0.0))


def cpu_top_rope(w, dec, ring, rng=None):
    """The CPU goes up top: when the opponent is knocked down near a corner it heads there and
    climbs; from the top it dives at him (a body attack onto a downed man, a crossbody at a
    standing one), or climbs back down if he's up and out of range."""
    import math as _m
    import random as _random
    from sim_style import PX_PER_IN
    r = rng or _random
    t = getattr(w, "target", None)
    now = float(getattr(w, "proto_clock", 0.0))
    if t is None or ring is None:
        return dec
    st, tst = str(w.state), str(t.state)
    if st == "top_rope":
        if getattr(w, "corner_climb_t", 0.0) > 0.0:
            dec.btn = ""
            return dec
        w.proto_perch_t = getattr(w, "proto_perch_t", None) or now
        dist = _m.hypot(t.x - w.x, t.y - w.y) / PX_PER_IN
        if tst in ("down", "floor_flat") and dist < CPU_DIVE_REACH_IN:
            dec.btn = "A" if r.random() < 0.55 else "X"
        elif tst in ("idle", "walk", "hit", "block", "getup") and 40.0 < dist < CPU_DIVE_REACH_IN and r.random() < 0.08:
            dec.btn = "B"
        elif now - w.proto_perch_t > CPU_PERCH_WAIT:
            dec.btn = "Y"
        else:
            dec.btn = ""
        dec.move_x = dec.move_y = 0.0
        return dec
    w.proto_perch_t = None
    # a man slumped in the corner: run at him and splash him (A on arrival)
    if tst == "corner_stun":
        dist = _m.hypot(t.x - w.x, t.y - w.y) / PX_PER_IN
        if st in ("rope_run", "rope_rebound") and dist < 60.0:
            dec.btn, dec.move_x, dec.move_y = "A", 0.0, 0.0
            return dec
        if st in ("idle", "walk") and superplex_ready(w, t):
            # WRC33: a worn man in the corner: walk in on him and take him up top
            if dist < 40.0:
                dec.btn, dec.move_x, dec.move_y = "X", 0.0, 0.0
            else:
                m = _m.hypot(t.x - w.x, t.y - w.y) or 1.0
                dec.btn, dec.move_x, dec.move_y = "", (t.x - w.x) / m, (t.y - w.y) / m
            return dec
        if st in ("idle", "walk") and 70.0 < dist < 220.0 and not dec.btn and r.random() < CPU_SPLASH_PER_S / 60.0:
            dec.btn = "Y"
            w.proto_run_at = (t.x - w.x, t.y - w.y)
            return dec
    plan = getattr(w, "proto_tr_plan", None)
    if plan is not None:
        cx, cy, until = plan
        if tst not in ("down", "floor_flat") or now > until or st not in ("idle", "walk", "run"):
            w.proto_tr_plan = None
            return dec
        if ring.nearest_corner(w.x, w.y) is not None:
            w.proto_tr_plan = None
            dec.btn, dec.move_x, dec.move_y = "Y", 0.0, 0.0     # climb
            w.proto_climb_now = True
            return dec
        dx, dy = cx - w.x, cy - w.y
        m = _m.hypot(dx, dy) or 1.0
        dec.btn, dec.move_x, dec.move_y = "", dx / m, dy / m
        return dec
    # a fresh knockdown, the opponent's down long enough, a corner near: maybe go up
    if tst in ("down", "floor_flat") and st in ("idle", "walk") and not dec.btn:
        key = (id(t), round(float(getattr(t, "down_duration", 0.0)), 2), int(getattr(t, "proto_kd_n", 0)))
        if getattr(w, "proto_tr_key", None) != key:
            w.proto_tr_key = key
            left = float(getattr(t, "down_duration", 0.0)) - float(getattr(t, "state_time", 0.0))
            from sim_style import CENTER_X, CENTER_Y, ROPE_HALF
            cs = [(CENTER_X + ax * ROPE_HALF * 0.97, CENTER_Y + ay * ROPE_HALF * 0.97) for ax in (-1, 1) for ay in (-1, 1)]
            cx, cy = min(cs, key=lambda c: (c[0] - w.x) ** 2 + (c[1] - w.y) ** 2)
            d = _m.hypot(cx - w.x, cy - w.y) / PX_PER_IN
            climb_ch = min(0.85, CPU_CLIMB_CHANCE * _cpu_profile(w)["top_rope_mult"])
            if left > 2.2 and d < CPU_CLIMB_FROM_IN and r.random() < climb_ch:
                w.proto_tr_plan = (cx, cy, now + left - 0.6)
    return dec


_ENGINE_ROPE_OR_CORNER: dict = {}
CPU_CAGE_CLIMB_DMG = 62.0             # the opponent at least this hurt (and down) before the CPU climbs
CPU_CAGE_CLIMB_CHANCE = 0.45          # per knockdown that qualifies
CPU_CAGE_DIVE_CHANCE = 0.2            # on top with the man down below: sometimes dive instead of escaping
CPU_ESCAPE_PRESS_PER_S = 2.2          # escape presses per second on top (a human mashes to beat it)
ESCAPE_PER_PRESS = 0.06               # escape progress per press on top (plus 0.34/s holding up)
CPU_CLIMB_PRESS_PER_S = 3.0


def _cage_wall_point(ring, x: float, y: float):
    """The nearest point at the foot of a cage wall (inside the ring)."""
    lo_x, hi_x = ring.bounds_at_y(y)
    cs = [(x, ring.min_y + 12.0), (x, ring.max_y - 12.0), (lo_x + 12.0, y), (hi_x - 12.0, y)]
    return min(cs, key=lambda c: (c[0] - x) ** 2 + (c[1] - y) ** 2)


CPU_TABLE_SET_DIST = 42.0        # px: the CPU sets the table this far from the downed man, beside him
CPU_TABLE_AGAINST = 72.0         # px: a man this close to a table's centre is up against it
CPU_TABLE_THROW_REACH = 102.0    # px: a grapple stands the victim this far in front of the thrower
CPU_TABLE_FETCH_DMG = 55.0       # the CPU only plays for the table once the opponent is this hurt


def _face_to(w, dx, dy):
    import math as _m
    if abs(dx) + abs(dy) > 1e-6 and hasattr(w, "set_facing_angle"):
        w.set_facing_angle(_m.atan2(dy, dx))


def cpu_tables(w, dec, match, ring, rng=None):
    """The CPU in a Tables match (WRC2.4: it had no plan, so a match ended only when a throw happened to
    land on the table, and one ran 30 minutes). With the opponent down and hurt it fetches the table
    and sets it beside him; with him up against a table it comes at him from the far side and locks up,
    so the throw puts him through it. Returns a decision, or None to carry on with the normal CPU."""
    import math as _m
    T = getattr(match, "tables_ctrl", None)
    if T is None or match.is_victory or match.is_busy(w) or getattr(w, "outside_ring", False):
        return None
    if str(w.state) not in ("idle", "walk", "run", "block"):
        return None
    t = getattr(w, "target", None)
    if t is None or getattr(t, "outside_ring", False) or getattr(t, "role", "active") != "active":
        return None
    now = float(getattr(w, "proto_clock", 0.0))
    ready = now >= float(getattr(w, "proto_table_cd", 0.0))
    t_down = str(t.state) in ("down", "getup", "floor_flat")
    if float(getattr(t, "damage", 0.0)) < CPU_TABLE_FETCH_DMG and T.carried_by(w) is None:
        return None

    def inside(x, y, m=34.0):
        lo, hi = ring.bounds_at_y(y)
        return lo + m <= x <= hi - m and ring.min_y + m <= y <= ring.max_y - m

    def act(btn, fx=None, fy=None):
        if fx is not None:
            _face_to(w, fx, fy)
        dec.move_x, dec.move_y, dec.btn = 0.0, 0.0, (btn if ready else "")
        if hasattr(dec, "blocking"):
            dec.blocking = False
        if btn and ready:
            w.proto_table_cd = now + 0.6
        return dec

    def go(x, y):
        dx, dy = x - w.x, y - w.y
        d = _m.hypot(dx, dy) or 1.0
        dec.btn, dec.move_x, dec.move_y = "", dx / d, dy / d
        if hasattr(dec, "blocking"):
            dec.blocking = False
        return dec

    from match_modes3d import TABLE_PLACE_OFFSET_PX, TABLE_PICKUP_DIST_PX
    if T.carried_by(w) is not None:
        # set it beside him on the ring-centre side (there's always room there), long side to him
        from sim_style import CENTER_X, CENTER_Y
        ux, uy = CENTER_X - t.x, CENTER_Y - t.y
        u = ((1.0 if ux >= 0 else -1.0), 0.0) if abs(ux) >= abs(uy) else (0.0, (1.0 if uy >= 0 else -1.0))
        cx = t.x + u[0] * (CPU_TABLE_SET_DIST + TABLE_PLACE_OFFSET_PX)
        cy = t.y + u[1] * (CPU_TABLE_SET_DIST + TABLE_PLACE_OFFSET_PX)
        if _m.hypot(cx - w.x, cy - w.y) <= 16.0:
            return act("RING", -u[0], -u[1])
        return go(cx, cy)

    tables = T.standing_tables()
    if not tables:
        return None
    tb = min(tables, key=lambda b: _m.hypot(b.x - t.x, b.y - t.y))
    d_t = _m.hypot(t.x - tb.x, t.y - tb.y)
    if 1.0 < d_t <= CPU_TABLE_AGAINST:
        # he's up against it: come at him from the far side, so the table is behind him, and lock up
        ux, uy = (t.x - tb.x) / d_t, (t.y - tb.y) / d_t
        ax, ay = t.x + ux * CPU_TABLE_THROW_REACH, t.y + uy * CPU_TABLE_THROW_REACH
        if not inside(ax, ay):
            return None
        if _m.hypot(ax - w.x, ay - w.y) <= 20.0:
            return act("" if t_down else "X", t.x - w.x, t.y - w.y)
        return go(ax, ay)
    if t_down:
        if _m.hypot(tb.x - w.x, tb.y - w.y) <= TABLE_PICKUP_DIST_PX - 8.0:
            return act("RING")
        return go(tb.x, tb.y)
    return None


def cpu_cage(w, dec, ring, rng=None):
    """The CPU in a cage match: climbs out when it has the opponent down and hurt, mashes its way
    over the top, now and then dives on him instead; pulls a climbing opponent back down (the
    engine's X yank). Returns a decision, or None to carry on with the normal CPU."""
    import math as _m
    import random as _random
    r = rng or _random
    t = getattr(w, "target", None)
    st = str(w.state)
    now = float(getattr(w, "proto_clock", 0.0))
    if cage_escape.is_out(w):
        dec.btn, dec.move_x, dec.move_y = "", 0.0, 0.0      # over the rail and on his way down
        return dec
    escape_on = bool(getattr(ring, "cage_escape_on", True))
    if st in ("cage_climb", "cage_top") and not escape_on and w.state_time > 0.4 \
            and (t is None or str(t.state) not in ("down", "floor_flat")):
        dec.btn, dec.move_x, dec.move_y = ("B" if st == "cage_climb" else "X"), 0.0, 0.0     # nothing to win up here
        return dec
    if st == "cage_climb":
        dec.btn, dec.move_x, dec.move_y = ("Y" if r.random() < CPU_CLIMB_PRESS_PER_S / 60.0 else ""), 0.0, -1.0
        return dec
    if st == "cage_top":
        if getattr(w, "proto_cage_dive", None) is None:
            down_below = t is not None and str(t.state) in ("down", "floor_flat")
            w.proto_cage_dive = bool(down_below and (not escape_on or r.random() < CPU_CAGE_DIVE_CHANCE))
        if w.proto_cage_dive and t is not None and str(t.state) in ("down", "floor_flat") and w.state_time > 0.5:
            dec.btn, dec.move_x, dec.move_y = "A", 0.0, 0.0
        else:
            dec.btn = "Y" if r.random() < CPU_ESCAPE_PRESS_PER_S / 60.0 else ""
            dec.move_x, dec.move_y = 0.0, -1.0
        return dec
    w.proto_cage_dive = None
    if t is None:
        return None
    # the opponent's climbing: get over there and pull him down (X when close)
    if str(t.state) in ("cage_climb", "cage_top"):
        dx, dy = t.x - w.x, t.y - w.y
        d = _m.hypot(dx, dy) or 1.0
        if abs(dx) <= 90.0 and abs(dy) <= 60.0 and w.can_act():
            dec.btn, dec.move_x, dec.move_y = ("X" if r.random() < 0.18 else ""), 0.0, 0.0
        else:
            dec.btn, dec.move_x, dec.move_y = "", dx / d, dy / d
        return dec
    plan = getattr(w, "proto_cage_plan", None)
    if plan is not None:
        px, py, until = plan
        if str(t.state) not in ("down", "floor_flat") or now > until or st not in ("idle", "walk", "run"):
            w.proto_cage_plan = None
            return None
        if ring.nearest_cage_wall(w.x, w.y) is not None and ring.nearest_corner(w.x, w.y) is None:
            w.proto_cage_plan = None
            w.proto_climb_now = True
            dec.btn, dec.move_x, dec.move_y = "Y", 0.0, 0.0
            return dec
        dx, dy = px - w.x, py - w.y
        d = _m.hypot(dx, dy) or 1.0
        dec.btn, dec.move_x, dec.move_y = "", dx / d, dy / d
        return dec
    if str(t.state) in ("down", "floor_flat") and st in ("idle", "walk") and not dec.btn \
            and float(getattr(t, "damage", 0.0)) >= CPU_CAGE_CLIMB_DMG:
        key = (round(float(getattr(t, "down_duration", 0.0)), 2), int(getattr(t, "proto_kd_n", 0)))
        if getattr(w, "proto_cage_key", None) != key:
            w.proto_cage_key = key
            left = float(getattr(t, "down_duration", 0.0)) - float(getattr(t, "state_time", 0.0))
            if left > 1.6 and r.random() < CPU_CAGE_CLIMB_CHANCE:
                px, py = _cage_wall_point(ring, w.x, w.y)
                w.proto_cage_plan = (px, py, now + left + 1.0)
    return None


def run_ropes(w, stick_x: float, stick_y: float, sfx, ring=None) -> None:
    """Y: run the ropes off in the stick's direction (or straight ahead), rebound and come back; at a
    corner, climb the turnbuckle instead; on the turnbuckle, climb down. Y while running stops."""
    import math as _m
    st = str(w.state)
    if st == "top_rope":
        w.z = 0.0
        w.start_state("idle")
        return
    if st in ("rope_run", "rope_rebound"):
        w.start_state("idle")
        return
    if st not in ("idle", "walk", "run", "block"):
        return
    if w.outside_ring:
        # Outside the ring: Y triggers a brisk ringside sprint burst for chasing/brawling around the apron!
        now = float(getattr(w, "proto_clock", 0.0))
        if now < float(getattr(w, "proto_sprint_until", -1.0)):
            w.proto_sprint_until = -1.0
        else:
            w.proto_sprint_until = now + SPRINT_TIME
            w.stamina = max(0.0, float(getattr(w, "stamina", 100.0)) - 6.0)
        return
    corner = ring.nearest_corner(w.x, w.y) if ring is not None else None
    if (ring is not None and getattr(ring, "steel_cage", False) and corner is None
            and ring.nearest_cage_wall(w.x, w.y) is not None):
        _ENGINE_ROPE_OR_CORNER["f"](w, stick_x, ring, sfx, stick_y)      # up the cage wall (the engine's climb)
        return
    if corner is not None:
        # Only climb the turnbuckle when NOT actively pushing away from the corner into the ring to run!
        from sim_style import CENTER_X, CENTER_Y
        _, cx, cy = corner
        mag_c = _m.hypot(stick_x, stick_y)
        away_from_corner = False
        if mag_c > 0.35:
            to_ctr_x, to_ctr_y = CENTER_X - cx, CENTER_Y - cy
            d_ctr = _m.hypot(to_ctr_x, to_ctr_y) or 1.0
            if (stick_x * to_ctr_x + stick_y * to_ctr_y) / (mag_c * d_ctr) > 0.45:
                away_from_corner = True
        if not away_from_corner:
            from main import turnbuckle_perch_z
            perch_z = turnbuckle_perch_z(w.weight_class)
            w.corner_climb_start = (float(w.x), float(w.y), float(w.z))
            w._last_reloc_reason = "top_rope_climb"
            w.x, w.y, w.z = cx, cy, perch_z
            w.corner_target_z = perch_z
            w.corner_climb_t = 0.24
            # perched facing the middle of the ring
            w.set_facing_angle(_m.atan2(CENTER_Y - cy, CENTER_X - cx))
            w.start_state("top_rope")
            return
    mag = _m.hypot(stick_x, stick_y)
    if mag > 0.20:
        vx_, vy_ = stick_x / mag, stick_y / mag
    else:
        # Neutral Y tap: charge straight toward active opponent if nearby, else straight ahead!
        tgt = getattr(w, "target", None)
        if tgt is not None and getattr(tgt, "role", "active") == "active" and tgt.outside_ring == w.outside_ring:
            ddx, ddy = tgt.x - w.x, tgt.y - w.y
            dd = _m.hypot(ddx, ddy)
            vx_, vy_ = (ddx / dd, ddy / dd) if dd > 25.0 else w.forward()
        else:
            vx_, vy_ = w.forward()
    w.rope_vec = (vx_, vy_)
    w.rope_dir = 1.0 if vx_ >= 0.0 else -1.0
    w.set_facing_angle(_m.atan2(vy_, vx_))
    w.start_state("rope_run")


_SPACING_MAX_PUSH_IN = 7.5     # bounded per-tick separation (eliminates 14-in getup->idle pops!)
_WEIGHT_MASS_MULT = {"cruiser": 0.78, "cruiserweight": 0.78, "light": 0.85, "medium": 1.0,
                     "heavy": 1.18, "heavyweight": 1.18, "super_heavy": 1.42}


def _effective_mass(w) -> float:
    wc = str(getattr(w, "weight_class", "heavy") or "heavy").lower()
    base = _WEIGHT_MASS_MULT.get(wc, 1.0)
    return max(0.65, base * (0.65 + 0.35 * float(getattr(w, "power_mult", 1.0))))


KNOCKDOWN_CARRY = 0.70                # x the sim's knockdown launch speed at equal size (it threw a man ~50 in)
KNOCKDOWN_CARRY_RANGE = (0.62, 1.30)  # by attacker mass over victim mass


def knockdown_carry(attacker, victim) -> float:
    """How far a knockdown sends the victim, x the sim's launch: attacker mass over victim mass."""
    r = (_effective_mass(attacker) / max(0.3, _effective_mass(victim))) ** 0.75
    return KNOCKDOWN_CARRY * max(KNOCKDOWN_CARRY_RANGE[0], min(KNOCKDOWN_CARRY_RANGE[1], r))


def keep_spacing(sim) -> None:
    """Smoothly separate free-standing wrestlers toward SPACING_IN using bounded per-tick
    inverse-mass correction, deterministic coincident-center fallback, and ring bounds clamping."""
    from sim_style import PX_PER_IN
    # (WRC45: not a partner on the apron: a man near the ropes shoved him 16 in through them, into the ring)
    ws = [w for w in sim.wrestlers if str(w.state) in FREE_STATES and w.z <= 1.0 and w.role != "apron" and not sim.match.is_busy(w)]
    gap = SPACING_IN * PX_PER_IN
    max_step = _SPACING_MAX_PUSH_IN * PX_PER_IN
    ring = getattr(sim, "ring", None)
    for i in range(len(ws)):
        for j in range(i + 1, len(ws)):
            a, b = ws[i], ws[j]
            if a.outside_ring != b.outside_ring:
                continue
            dx, dy = b.x - a.x, b.y - a.y
            d = (dx * dx + dy * dy) ** 0.5
            if d >= gap:
                continue
            if d < 1e-6:
                # Deterministic coincident-center axis (never silently skip overlapping roots!)
                fx, fy = a.forward() if hasattr(a, "forward") else (1.0, 0.0)
                if abs(fx) + abs(fy) < 1e-6:
                    fx, fy = (1.0, 0.0)
                ux, uy = (fx, fy) if id(a) < id(b) else (-fx, -fy)
            else:
                ux, uy = dx / d, dy / d
            total_push = min(gap - d, max_step)
            inv_a = 1.0 / _effective_mass(a)
            inv_b = 1.0 / _effective_mass(b)
            frac_a = max(0.35, min(0.65, inv_a / (inv_a + inv_b)))
            frac_b = 1.0 - frac_a
            a.x -= ux * total_push * frac_a
            a.y -= uy * total_push * frac_a
            b.x += ux * total_push * frac_b
            b.y += uy * total_push * frac_b
            if ring is not None and hasattr(ring, "bounds_at_y"):
                for w in (a, b):
                    if not w.outside_ring:
                        w.y = max(ring.min_y, min(ring.max_y, w.y))
                        lo, hi = ring.bounds_at_y(w.y)
                        w.x = max(lo, min(hi, w.x))
                    elif hasattr(ring, "clamp_ringside"):
                        w.x, w.y = ring.clamp_ringside(w.x, w.y)


def _interaction_of(match, w):
    for it in getattr(match, "interactions", []):
        if not it.done and w in (getattr(it, "p1", None), getattr(it, "p2", None),
                                 getattr(it, "attacker", None), getattr(it, "victim", None),
                                 getattr(it, "winner", None), getattr(it, "loser", None)):
            return it
    return None


def _pushes_wall(sim, actor, ring) -> bool:
    """The stick (or his feet) points at the cage wall he stands by."""
    wall = ring.nearest_cage_wall(actor.x, actor.y)
    if wall is None:
        return False
    nx, ny = {"left": (-1, 0), "right": (1, 0), "back": (0, -1), "front": (0, 1)}[wall[0]]
    sx, sy = actor.__dict__.get("proto_stick", (0.0, 0.0))
    return sx * nx + sy * ny > 0.35


def _downed_near(sim, actor):
    from main import active_enemies
    for e in active_enemies(actor, sim.wrestlers):
        if e.outside_ring == actor.outside_ring and actor.near_downed(e) and not sim.match.is_busy(e):
            return e
    return None


def start_pullup(sim, actor, victim, sfx) -> bool:
    """The 2D game's hair pull-up: haul a downed man to his feet, straight into a lock-up."""
    m = sim.match
    if m.is_busy(actor) or m.is_busy(victim) or str(victim.state) != "down" or actor.outside_ring != victim.outside_ring:
        return False
    from match_manager import Interaction
    it = Interaction("pullup", m.paired_anims, m.grapple_mode, rng=m.rng)
    it.actor, it.victim = actor, victim
    it.anchor_x, it.anchor_y = victim.x, victim.y
    it._pull_prone = bool(getattr(victim, "down_prone", False))
    it._pull_seated = bool(getattr(victim, "sim_seated", False))
    for w in (actor, victim):
        w.vx = w.vy = 0.0
        w.z = w.vz = 0.0
    actor.face_toward(victim.x, victim.y)
    actor.start_state("pull_atk")
    victim.start_state("pull_vic")
    sfx.play("grab", x=victim.x)
    m.interactions.append(it)
    return True


def ground_hold(sim, actor, victim, sfx) -> bool:
    """A wear-down hold on a downed man (the 2D game's mid-match submissions)."""
    from combat_rules import get_available_midmatch_submission
    mv = archetype_moves(actor)["ground"][2] if getattr(actor, "roster_id", "") else ""
    mv = mv or get_available_midmatch_submission(actor, victim, sim.ring) or "BOSTON CRAB"
    if mv == "ABDOMINAL STRETCH":
        mv = "BOSTON CRAB"
    fn = _ENGINE_MOVES.get("try_midmatch_submission")
    return bool(fn and fn(sim.match, actor, victim, sim.ring, sfx, force_move=mv, callouts=getattr(sim, "callouts", None)))


_ENGINE_MOVES: dict = {}


def finisher_target(sim, actor):
    """The 2D game's finisher button: with a full SPECIAL meter, the nearest opponent in reach
    (standing foes for all finishers, plus downed foes for ground-capable finishers like Atomic Leg Drop & Sharpshooter)."""
    if float(getattr(actor, "momentum", 0.0)) < 100.0 or sim.match.is_busy(actor):
        return None
    from main import active_enemies
    fin_up = str(getattr(actor, "finisher_name", "")).upper()
    allowed_states = FIN_TARGET_STATES | ({"down", "floor_flat"} if fin_up in DOWNED_FINISHER_MOVES else set())
    best, best_d = None, FIN_REACH ** 2
    for e in active_enemies(actor, sim.wrestlers):
        if e.outside_ring != actor.outside_ring or str(e.state) not in allowed_states or sim.match.is_busy(e):
            continue
        d = (e.x - actor.x) ** 2 + (e.y - actor.y) ** 2
        if d <= best_d:
            best, best_d = e, d
    return best


CPU_TAUNT_GAP = 6.0                   # seconds between CPU taunts (a heel can't stall over a downed man)
CPU_REV_AT = (0.06, 0.20)             # when in the throw's lift a CPU reversal lands (inside the 0.04-0.24 window)


def cpu_wants_fin_button(sim, actor) -> bool:
    """D1: the CPU's finisher button. Whether it uses it is rolled once per full meter (so NORMAL's
    0.5 means about every other meter, not 'eventually always'), then it waits for a target in reach."""
    p = float(getattr(actor, "diff_fin_button", 0.0))
    if not FIN_BUTTON or p <= 0.0 or float(getattr(actor, "momentum", 0.0)) < 100.0:
        return False
    if str(actor.state) not in ("idle", "walk", "run", "block") or finisher_target(sim, actor) is None:
        return False
    fill = int(getattr(actor, "proto_fin_fills", 0))
    rolls = actor.__dict__.setdefault("proto_fin_roll", {})
    if fill not in rolls:
        rolls[fill] = sim.match.rng.random() < p
    return bool(rolls[fill])


def cpu_taunt_ok(w, rng=None) -> bool:
    """D1: let a CPU taunt through (difficulty-scaled, rate-limited, only over a downed man)."""
    import random as _random
    r = rng or _random
    p = float(getattr(w, "diff_taunt", 0.0))
    t = getattr(w, "target", None)
    now = float(getattr(w, "proto_clock", 0.0))
    if not TAUNT_BUTTON or p <= 0.0 or t is None or str(t.state) not in ("down", "floor_flat"):
        return False
    if float(getattr(w, "momentum", 0.0)) >= 100.0 or now < float(getattr(w, "proto_next_taunt", -1.0)):
        return False
    w.proto_next_taunt = now + CPU_TAUNT_GAP
    return r.random() < p


def cpu_throw_reversals(sim, sfx) -> None:
    """D1: the CPU reverses a human's throw with the same single guard counter a player has
    (try_lift_reversal). Rolled once per throw; finishers use the HARD / LEGEND-only odds."""
    for it in list(sim.match.interactions):
        if it.done or it.kind != "grapple" or getattr(it, "phase", "") != "throw":
            continue
        atk, vic = getattr(it, "winner", None), getattr(it, "loser", None)
        if atk is None or vic is None or vic.control != "CPU" or atk.control == "CPU":
            continue
        plan = it.__dict__.get("proto_cpu_rev")
        if plan is None:
            is_fin = str(it.move_name) == str(getattr(atk, "finisher_name", ""))
            p = float(getattr(vic, "diff_fin_rev" if is_fin else "diff_throw_rev", 0.0))
            if p > 0.0 and is_gassed(atk):
                p = min(0.90, p + 0.12)
            rng = sim.match.rng
            import difficulty3d
            plan = it.proto_cpu_rev = (difficulty3d.may_counter(vic) and rng.random() < p, CPU_REV_AT[0] + (CPU_REV_AT[1] - CPU_REV_AT[0]) * rng.random())
        go, at = plan
        at = min(at, float(getattr(vic, "diff_fin_window", 1.0)) - 0.02) if is_fin_throw(it, atk) else at
        if go and not getattr(it, "proto_rev_tried", False) and float(getattr(it, "timer", 0.0)) >= at:
            if try_lift_reversal(it, vic, sfx, sim.match):
                import difficulty3d
                difficulty3d.note_counter(vic)
                if not getattr(it, "proto_rolled", False):
                    sim.match.flash_banner("REVERSED!", 0.80)
                cpu_comeback(sim, vic, sfx)


def is_fin_throw(it, atk) -> bool:
    return str(it.move_name) == str(getattr(atk, "finisher_name", ""))


def hold_press(it, who, btn, sx, sy) -> None:
    """C1-C3: a player's press while a hold is on (the CPU's holds run on their own, C4)."""
    if getattr(who, "control", "CPU") == "CPU":
        return
    ctx = getattr(it, "_proto_ctx", None)
    if ctx is None:
        return
    import chain_wrestling as CW
    import sim_grapple
    CW.press(it, who, btn, sx, sy, ctx[0], ctx[1], ctx[2], sim_grapple)


def cpu_comeback(sim, w, sfx) -> None:
    """D1: the once-per-match Fighting Spirit comeback for the CPU (it fires only past 65 damage)."""
    if w.control != "CPU" or float(getattr(w, "diff_comeback", 0.0)) <= 0.0:
        return
    try:
        from combat_tactics import ensure_tactics
        ensure_tactics(sim)._trigger_comeback(w, sim, sfx)
    except Exception:
        pass


def filter_action(sim, actor, btn: str):
    """What a button press becomes in the prototype: (kind, btn) with kind in
    'pass' (original handler), 'punch', 'kick', 'pin', or None (ignored)."""
    if btn in PASS_BUTTONS:
        return "pass", btn
    sim.match._proto_ref = getattr(sim, "ref", None)      # for pick_move's foul check (the manager has no ref)
    if actor.control == "CPU" and btn == "FIN":
        if cpu_wants_fin_button(sim, actor):
            return "fin_finisher", btn                # difficulty: the CPU has the finisher button too
        btn = "X"                                     # the CPU's finisher urge becomes a lock-up
    if sim.match.is_busy(actor):
        it = _interaction_of(sim.match, actor)
        if it is not None and it.kind == "grapple" and getattr(it, "phase", "") == "tie":
            return ("pass", btn) if btn in GRAPPLE_BUTTONS else (None, btn)
        if it is not None and it.kind == "grapple":
            return None, btn                          # mid-move: nothing to press
        return "pass", btn                            # pins: kick-out presses
    if str(actor.state) in ("cage_climb", "cage_top"):
        if str(actor.state) == "cage_top" and btn in ("Y", "RING") and not cage_escape.is_out(actor):
            # each press over the top counts for less than the engine's (0.16): an escape takes a few
            # seconds of mashing, long enough for the other man to get there and pull him down
            from sim_grapple import wear
            gain = ESCAPE_PER_PRESS * (1.0 - 0.4 * wear(actor))
            actor.cage_escape_prog = max(0.0, float(actor.cage_escape_prog) - (0.16 - gain))
        return "pass", btn                            # the cage: Y / A climb and escape, A / B dive, X down
    ring = getattr(sim, "ring", None)
    if ring is not None and getattr(ring, "steel_cage", False):
        if btn == "X" and any(str(e.state) in ("cage_climb", "cage_top") and not cage_escape.is_out(e)
                              for e in sim.wrestlers if e is not actor and e.team_id != actor.team_id):
            return "pass", btn                        # X: yank the climber off the cage
        if btn == "Y" and ring.nearest_cage_wall(actor.x, actor.y) is not None \
                and ring.nearest_corner(actor.x, actor.y) is None \
                and (getattr(actor, "proto_climb_now", False) or _downed_near(sim, actor) is None
                     or _pushes_wall(sim, actor, ring)):    # WRC33: a man down beside him did a leg drop instead
            actor.proto_climb_now = False
            return "ropes", btn                       # Y at the wall: climb the cage
    lad = getattr(sim, "ladder", None)
    if getattr(sim, "match_mode", "") == "LADDER" and lad is not None:
        # The ladder's own buttons go to the engine (Y here used to run the ropes, so a carried ladder
        # was never set up and nobody could climb; found by tools/match_harness.py, WRC2.4)
        if str(actor.state) in ("ladder_climb", "ladder_top"):
            return "pass", btn                        # on the ladder: climb, punch the rival, grab the belt
        if lad.state == "carried" and lad.carrier is actor and btn in ("Y", "RING", "B"):
            return "pass", btn                        # Y / RING: stand it up; B: drop it
        if lad.state == "standing" and btn in ("Y", "X") and lad.near_base(actor.x, actor.y, radius=110.0):
            return "pass", btn                        # at the base: Y climbs, X tips it over
    if getattr(sim, "match_mode", "") == "ROYAL RUMBLE":
        rm = getattr(sim, "rumble", None)
        if rm is not None and rm.active and rm.is_in_elim(actor):
            return "pass", btn                        # over-the-top-rope struggle: every mash passes straight through!
    downed = _downed_near(sim, actor)
    if str(actor.state) == "top_rope":
        return {"A": "dive", "X": "dive", "B": "crossbody", "Y": "ropes"}.get(btn, None), btn
    if btn == "Y":
        if getattr(actor, "proto_climb_now", False):
            actor.proto_climb_now = False
            return "ropes", btn
        if downed is not None:
            return ("drop_y" if GROUND_2D and actor.control != "CPU" else "legdrop"), btn
        return "ropes", btn                           # Y: run the ropes / climb at a corner (Y again stops)
    if btn == "RING":
        m3d = getattr(sim, "mode3d", None)
        if m3d is not None and m3d.tables is not None:
            # In Tables Match: interact with a table if carrying or near one; otherwise allow rope-side ring exit/re-entry!
            if m3d.tables.carried_by(actor) is not None or m3d.tables.nearest_to(actor) is not None:
                return "table_use", btn
        return "pass", btn
    if btn == "FIN" and FIN_BUTTON and str(actor.state) in ("idle", "walk", "run", "block"):
        if finisher_target(sim, actor) is not None:
            return "fin_finisher", btn
        if is_signature_ready(actor):
            from main import active_enemies
            sig_t = next((
                e for e in active_enemies(actor, sim.wrestlers)
                if e.outside_ring == actor.outside_ring and str(e.state) in FIN_TARGET_STATES
                and ((e.x - actor.x) ** 2 + (e.y - actor.y) ** 2) <= FIN_REACH ** 2
                and not sim.match.is_busy(e)
            ), None)
            if sig_t is not None:
                return "signature_move", btn
        return None, btn
    if btn == "TAUNT" and TAUNT_BUTTON and str(actor.state) in ("idle", "walk")             and (actor.control != "CPU" or float(getattr(actor, "diff_taunt", 0.0)) > 0.0):
        return "pass", btn
    if btn not in ("A", "B", "X"):
        return None, btn                              # FIN: gone
    if str(actor.state) == "down" and btn == "X":
        return "crawling_cover", btn
    if getattr(actor, "held_weapon", "") and btn == "A" and str(actor.state) in ("idle", "walk", "run"):
        return "weapon_swing", btn
    if btn == "X" and getattr(actor, "outside_ring", False) and not getattr(actor, "held_weapon", "")             and str(actor.state) in ("idle", "walk") and getattr(sim, "rules", None) is not None:
        # WRC3: X by the apron with no one in reach pulls a weapon from under the ring
        from main import active_enemies
        ring_ = getattr(sim, "ring", None)
        near_apron = ring_ is not None and hasattr(ring_, "nearest_apron_side_outside")             and ring_.nearest_apron_side_outside(actor.x, actor.y, margin=96.0) is not None
        foe_close = any(e.outside_ring and ((e.x - actor.x) ** 2 + (e.y - actor.y) ** 2) <= 130.0 ** 2
                        for e in active_enemies(actor, sim.wrestlers))
        cpu_dq_risk = actor.control == "CPU" and getattr(sim.rules, "dq_enabled", True)
        if near_apron and not foe_close and not cpu_dq_risk:
            return "weapon_pull", btn
    if str(actor.state) in ("rope_run", "rope_rebound") and btn == "B":
        from main import active_enemies
        if any(getattr(e, "outside_ring", False) for e in active_enemies(actor, sim.wrestlers)):
            return "suicide_dive", btn
    if str(actor.state) in ("rope_run", "rope_rebound") and btn == "X":
        # Running X = Explosive SPEAR / TACKLE (unless another runner is coming head-on for a catch-counter!)
        from main import active_enemies
        opp_running = any(
            e.outside_ring == actor.outside_ring and str(e.state) in ("rope_run", "rope_rebound")
            and ((e.x - actor.x) ** 2 + (e.y - actor.y) ** 2) <= 165.0 ** 2
            for e in active_enemies(actor, sim.wrestlers)
        )
        if not opp_running:
            return "spear", btn
    if downed is not None:
        rules_ = getattr(sim, "rules", None)
        if btn == "X" and not getattr(rules_, "win_pin", True) and getattr(rules_, "win_sub", False) \
                and getattr(sim, "match_mode", "") != "ROYAL RUMBLE" and str(downed.state) == "down":
            return "pin", btn                         # Submission Only: the cover is a hold (handle_action)
        if btn == "X" and (not getattr(rules_, "win_pin", True) or getattr(sim, "match_mode", "") == "ROYAL RUMBLE"):
            return "stomp", "A"                       # LMS / Tables / Royal Rumble: X over downed foe stomps instead of pin
        if GROUND_2D and actor.control != "CPU":
            return {"A": "pullup", "B": "drop_b", "X": "pin"}[btn], btn
        if GROUND_2D and btn == "A" and str(downed.state) == "down" and float(downed.damage) < 60.0 \
                and not getattr(downed, "sim_seated", False) \
                and sim.match.rng.random() < CPU_PULLUP_CHANCE:
            return "pullup", btn
        ring_ = getattr(sim, "ring", None)
        if btn == "X" and actor.control == "CPU" and ring_ is not None and not getattr(downed, "outside_ring", False) \
                and ring_.is_near_ropes(downed.x, downed.y):
            # A CPU pinning a man by the ropes only earns a rope break; it pulls him up instead. A tag match
            # went 30 minutes on 56 rope-broken covers (tools/match_harness.py, WRC2.4).
            return "pullup", "A"
        return {"A": "stomp", "B": "elbow", "X": "pin"}[btn], btn
    # Groggy (STUNNED!) opponent payoff: X at 100% Momentum triggers instant Finisher; A/B lands a heavy power strike!
    if str(actor.state) in ("idle", "walk", "run") and btn in ("A", "B", "X"):
        from main import active_enemies
        stunned = next((
            e for e in active_enemies(actor, sim.wrestlers)
            if e.outside_ring == actor.outside_ring and str(e.state) == "dizzy"
            and ((e.x - actor.x) ** 2 + (e.y - actor.y) ** 2) <= 150.0 ** 2
            and not sim.match.is_busy(e)
        ), None)
        if stunned is not None:
            if btn == "X" and float(getattr(actor, "momentum", 0.0)) >= 100.0 \
                    and (actor.control != "CPU" or float(getattr(stunned, "damage", 0.0)) >= CPU_FIN_FROM_DMG):
                return "stun_finisher", btn
            if btn == "X" and is_signature_ready(actor):
                return "signature_move", btn
            if btn == "X" and str(actor.state) in ("idle", "walk") and getattr(sim, "match_mode", "") != "ROYAL RUMBLE":
                return "groggy_move", btn             # WRC26.2: no lock-up to win: he can't fight it
            if btn == "A":
                actor.combo_step = 1
                actor.combo_window = 0.68
    if btn == "X" and actor.control == "CPU":
        # pacing: the CPU works the opponent over with strikes between lock-ups
        now = float(getattr(sim, "match_elapsed", 0.0))
        if now < getattr(actor, "proto_next_lockup", 0.0):
            return "pass", ("A" if sim.match.rng.random() < 0.67 else "B")
        # difficulty (D3) + archetype lock-up cadence (Technicians tie up more often than Brawlers)
        gap = CPU_LOCKUP_GAP[0] + (CPU_LOCKUP_GAP[1] - CPU_LOCKUP_GAP[0]) * sim.match.rng.random()
        actor.proto_next_lockup = now + gap * float(getattr(actor, "diff_gap", 1.0)) * _cpu_profile(actor)["lockup_gap_mult"]
    return "pass", btn


IMPACT_SOUNDS = {"punch_1", "punch_2", "punch_3", "kick", "chop", "slap", "club", "body_hit", "superkick", "stomp",
                 "slam", "slam_heavy", "slam_finisher", "mat", "bounce", "rope", "corner_crash", "shoulder_bump",
                 "guard_block", "parry", "whiff", "miss", "lockup", "grab", "step_run",
                 "buzzer", "rumble_tick", "rumble_tick_final",
                 # S1: bodies too - grunts on the big hits, the lift, the dive, the stomp, the push
                 "impact_grunt", "impact_grunt_heavy", "lift", "dive_whoosh", "stomp_mat", "mash",
                 # WRC10.2: landing layers by weight
                 "body_thud_light", "body_thud_heavy", "body_thud_super", "ring_rattle"}

ENTRANCE_AUDIO_ACTIVE: bool = False
LIVE_CROWD_AUDIO: bool = False
ENTRANCE_SOUNDS = {
    "crowd_pop", "crowd_pop_light", "crowd_pop_med", "crowd_pop_big",
    "crowd_boo", "crowd_ooh", "crowd_roar_pop", "bell", "bell_hi", "rope",
    "announcer_one_fall", "announcer_teamwork", "announcer_king_rumble",
    "ui_move", "ui_confirm", "ui_cancel", "ui_start_match",
}
LIVE_CROWD_SOUNDS = {
    "crowd_pop", "crowd_pop_light", "crowd_pop_med", "crowd_pop_big",
    "crowd_boo", "crowd_ooh", "crowd_roar_pop",
    "bell", "bell_hi", "count_1", "count_2", "count_3", "ref_count",
    "kickout", "finisher", "finisher_ready", "hot_tag", "tag_slap", "partner_save",
    "dizzy", "table_break", "cage_clang", "cage_climb",
    "chair", "chair_pickup", "ladder_pickup", "ladder_setup", "ladder_climb",
    "ladder_bash", "ladder_crash", "belt_chain",
    "ref_whistle", "ref_bump", "ringout_tick", "ringout_urgent", "tier_up",
    "announcer_top_rope", "announcer_oh_no", "announcer_one_fall", "announcer_teamwork",
    "announcer_congrats", "announcer_king_rumble", "crowd_clap",
    "ui_move", "ui_confirm", "ui_cancel", "ui_start_match",
}
_ORIG_START_CROWD_BEDS = None


def sound_allowed(event_id: str) -> bool:
    """The prototype's sound: bodies making contact (strikes, blocks, lock-ups, landings, ropes),
    plus arena crowd reactions & bell during entrances and live 3D matches (no arcade BGM loops)."""
    from sfx import SEMANTIC_EVENT_TO_CUE
    cue = SEMANTIC_EVENT_TO_CUE.get(event_id, event_id)
    if cue in IMPACT_SOUNDS:
        return True
    if ENTRANCE_AUDIO_ACTIVE and (
        event_id in ENTRANCE_SOUNDS
        or cue in ENTRANCE_SOUNDS
        or str(event_id).startswith(("crowd.", "match.bell", "announcer.", "intro_"))
        or str(cue).startswith(("crowd_", "bell", "intro_", "announcer_", "ui_"))
    ):
        return True
    if LIVE_CROWD_AUDIO and (
        event_id in LIVE_CROWD_SOUNDS
        or cue in LIVE_CROWD_SOUNDS
        or str(event_id).startswith(("crowd.", "match.bell", "referee.pin.", "announcer.", "call_", "intro_", "chair_", "ladder_", "cage_", "menu_"))
        or str(cue).startswith(("crowd_", "bell", "count_", "call_", "intro_", "announcer_", "ui_", "chair_", "ladder_", "cage_", "menu_"))
    ):
        return True
    return False


def set_live_crowd_bed(sfx, active: bool) -> None:
    """Start or fade out the dynamic intensity-scaled arena crowd bed during live 3D matches."""
    set_entrance_crowd_bed(sfx, active)


def set_entrance_crowd_bed(sfx, active: bool) -> None:
    """Start or fade out the arena crowd bed exclusively for ring entrances (no music)."""
    if sfx is None:
        return
    try:
        if active:
            fn = _ORIG_START_CROWD_BEDS
            if fn is not None:
                fn(sfx)
            elif hasattr(sfx, "_start_crowd_beds"):
                sfx._start_crowd_beds()
        else:
            if hasattr(sfx, "_stop_crowd_beds"):
                sfx._stop_crowd_beds()
    except Exception:
        pass


def install_audio() -> None:
    global _ORIG_START_CROWD_BEDS
    import sfx
    SB = sfx.SoundBank
    orig_emit = SB.emit_audio
    if _ORIG_START_CROWD_BEDS is None:
        _ORIG_START_CROWD_BEDS = SB._start_crowd_beds

    def emit_audio(self, event_id, *args, **kwargs):
        if not sound_allowed(str(event_id)):
            return False
        return orig_emit(self, event_id, *args, **kwargs)

    def no_music(self, force=False):
        try:
            self.stop_bgm()
        except Exception:
            pass
    SB.emit_audio = emit_audio
    SB._start_crowd_beds = lambda self: None          # no crowd bed loops during match
    SB._sync_bgm_for_mode = no_music                  # no match / victory music


SIGNATURE_BASES = ((r"POWERBOMB|BOMB", "POWERBOMB"), (r"DROPPER|DDT", "RUDE AWAKENING"), (r"", "SPINEBUSTER"))


def register_signature_finishers() -> list[str]:
    """Give every impact finisher in the roster a move definition. A signature name with none of
    its own (VADER BOMB, DOOMSDAY DEVICE ...) borrows the numbers and 2D timeline of the nearest
    base move at finisher strength; the 3D choreography is picked from the name as before."""
    import re
    import move_engine
    import roster
    from moves import MOVE_DEFS
    added = []
    for entry in roster.FULL_ROSTER:
        name = str(entry.get("finisher", ""))
        if not name or name in MOVE_DEFS or entry.get("finisher_type") == "submission":
            continue
        base = next(b for rx, b in SIGNATURE_BASES if re.search(rx, name.upper()) and b in MOVE_DEFS)
        md = dict(MOVE_DEFS[base])
        md["tier"] = "finisher"
        md["dmg"] = max(10.0, float(md.get("dmg", 10.0)))
        MOVE_DEFS[name] = md
        for table in (move_engine.MOVE_TIMELINES, move_engine.MOVE_RR_CADENCE, move_engine.MOVE_SFX_CUES):
            if base in table and name not in table:
                table[name] = table[base]
        added.append(name)
    return added


def register_archetype_moves() -> None:
    """WRC5.3: the new corner moves reuse the corner splash's (charge) or the 10-punch's (stand / mount)
    timing; the 3D layer gives each its own animation (render3d.sim_bridge._live_corner)."""
    import dataclasses
    import grapple_moves_v2 as G
    from moves import MOVE_DEFS
    for mv, (style, _v) in CORNER_STYLES.items():
        base = "STINGER SPLASH" if style == "charge" else "CORNER 10-PUNCH"
        if mv not in G.PAIRED_MOVE_SPECS:
            G.PAIRED_MOVE_SPECS[mv] = dataclasses.replace(G.PAIRED_MOVE_SPECS[base], move_id=mv)
        if mv not in MOVE_DEFS:
            MOVE_DEFS[mv] = dict(MOVE_DEFS[base])


def install() -> None:
    register_archetype_moves()
    match_flow.register()
    """Restrict the match to punch / kick / lock-up / body slam / cover (idempotent)."""
    global _installed
    if _installed:
        return
    _installed = True
    register_signature_finishers()
    import moves as _moves
    # the headlock takedown had 3D choreography but no move entry, so nothing could reach it; the
    # chain-wrestling side headlock finishes with it (3D only: the 2D game's move list is unchanged)
    _moves.MOVE_DEFS.setdefault("HEADLOCK TAKEDOWN", dict(_moves.MOVE_DEFS["SNAPMARE"], dur=48.0 / 60.0,
                                                           dmg=3.4, impact_t=30.0 / 48.0, end_vic_dx=40.0))
    import main
    import sim_grapple
    from match_manager import Interaction

    # --- throws: always the body slam ------------------------------------------------------------
    orig_throw = Interaction.start_throw

    def start_throw(self, move_name, *args, **kwargs):
        new = substitute(move_name, getattr(self, "winner", None), kwargs.get("input_btn", "A"),
                         getattr(self, "loser", None))
        if new != move_name:
            manager = args[1] if len(args) > 1 else kwargs.get("manager")
            log = getattr(manager, "sim_log", None)
            if log and log[-1].get("kind") == "move" and log[-1].get("move") == move_name:
                log[-1]["move"] = new             # the match rating sees what was performed
        match_flow.before_move(getattr(self, "loser", None), new)
        return orig_throw(self, new, *args, **kwargs)
    Interaction.start_throw = start_throw

    # --- lock-up: A / B / X / Y from GRAPPLE_TABLE by the opponent's damage -------------------------
    orig_begin, orig_press = sim_grapple.begin_tie, sim_grapple.press

    def _cpu_button(rng, w=None):
        weights = _cpu_profile(w)["grapple_w"] if w is not None else CPU_GRAPPLE_WEIGHTS
        r, acc = rng.random(), 0.0
        for b, wgt in weights:
            acc += wgt
            if r < acc:
                return b
        return "A"

    def begin_tie(it, manager):
        orig_begin(it, manager)
        it.proto_hold = None
        plan = {}
        for k, p_ in it.sim_cpu_plan.items():
            w = it.p1 if id(it.p1) == k else it.p2
            other = it.p2 if w is it.p1 else it.p1
            # the CPU saves its finisher for a worn opponent (where it lands); until then, X is only an X move
            ready = (float(getattr(w, "momentum", 0.0)) >= 100.0
                     and float(getattr(other, "damage", 0.0)) >= CPU_FIN_FROM_DMG)
            b = "X" if ready else _cpu_button(it.rng, w)
            # difficulty (D3): a harder CPU goes with its planned tier (match psychology, cap lifted
            # by level) instead of a random button - the way a player picks his best move
            planned = str(p_[1])
            if not ready and planned in ("A", "B", "X") and it.rng.random() < 2.0 * float(getattr(w, "diff_aggr", 0.0)):
                b = ("T" + planned) if it.rng.random() < 0.5 else planned
            if b == "X" and not ready and float(getattr(w, "momentum", 0.0)) >= 100.0:
                b = "A"
            if b in ("A", "TA") and not match_flow.is_set_up(other) and it.rng.random() > match_flow.CPU_TAKEDOWN:
                b = "X"                           # WRC32: it works him over on his feet instead
            if not ready and match_flow.is_set_up(other) and superplex_ready(w, other) \
                    and str(getattr(manager, "match_mode", "")) in ONE_ON_ONE and it.rng.random() < CPU_SUPERPLEX_TRY:
                b = "Y"                           # WRC33: into the corner, then up top with him
            plan[k] = (p_[0], b, 0.0, 0.0)
        it.sim_cpu_plan = plan
        it.sim_cpu_move = {}
        it.proto_mash = match_flow.lockup_lead(it, manager)   # + : p1 winning, - : p2 winning
        it.proto_last = {}                        # id -> the last button pressed (with toward)
        it.proto_noise = it.rng.uniform(0.25, 0.6) * (1 if it.rng.random() < 0.5 else -1)   # one CPU leans in harder

    def press(it, who, btn, sx, sy):
        if btn not in GRAPPLE_BUTTONS:
            return
        if getattr(it, "proto_hold", None) is not None:
            hold_press(it, who, btn, sx, sy)
            return
        if getattr(it, "phase", "") == "tie" and it.sim_rear_lead is None and hasattr(it, "proto_mash"):
            mash_press(it, who, btn, sx, sy)
            return
        orig_press(it, who, btn, sx, sy)

    def pick_move(it, winner, loser, btn, sx, manager):
        if getattr(it, "grapple_stance", "front") == "rear":
            if btn == "Y":
                return WHIP, "weak"
            if btn in ("B", "X", "TB", "TX") or damage_phase(loser) >= 1:
                return "GERMAN SUPLEX", ("weak" if damage_phase(loser) >= 1 else "medium")
            return "BACK DROP", "weak"
        mv, tier = match_flow.choose(btn, loser, winner)
        if getattr(winner, "control", "") == "CPU" and cpu_foul_would_dq(manager, winner, mv):
            mv = GRAPPLE_TABLE["A"][damage_phase(loser)]
        return mv, tier

    orig_update_tie = sim_grapple.update_tie

    def update_tie(it, dt, sfx, manager, callouts):
        if it.sim_rear_lead is not None or not hasattr(it, "proto_mash"):
            return orig_update_tie(it, dt, sfx, manager, callouts)
        it._proto_ctx = (sfx, manager, callouts)
        if getattr(it, "proto_hold", None) is not None:
            import chain_wrestling as CW
            CW.update(it, dt, sfx, manager, callouts, sim_grapple)
            return
        mash_update(it, dt, sfx, manager, callouts, sim_grapple)
    sim_grapple.update_tie = update_tie
    sim_grapple.begin_tie, sim_grapple.press, sim_grapple.pick_move = begin_tie, press, pick_move
    import match_manager as _MM
    if hasattr(_MM, "sim_grapple"):
        _MM.sim_grapple.update_tie = update_tie

    from render3d import choreo
    choreo.SUPLEX_DELAYED = True              # the held, Fire Pro style delayed suplex the sprites show
    choreo.BODY_SLAM_STYLE = "fp"             # scoop, carry with a step, slam (live models)
    choreo._CACHE.clear()

    # the suplex hang plays slowed on screen (the sim's timing and rules are unchanged)
    orig_scale = sim_grapple.presentation_time_scale

    def presentation_time_scale(sim):
        s = orig_scale(sim)
        for it in getattr(getattr(sim, "match", None), "interactions", ()):
            if not it.done and it.kind == "grapple" and it.phase == "throw" and it.move_name == SUPLEX:
                s = min(s, suplex_time_scale(it))
        return s
    sim_grapple.presentation_time_scale = presentation_time_scale

    # --- every button press ----------------------------------------------------------------------
    orig_handle = main.MatchSimulation.handle_action

    def handle_action(self, actor, btn, stick_x, stick_y, sfx, *args, **kwargs):
        actor.proto_stick = (float(stick_x or 0.0), float(stick_y or 0.0))
        if btn == "GUARD":
            it = _interaction_of(self.match, actor)
            if it is not None and getattr(it, "proto_hold", None) is not None and getattr(it, "phase", "") == "tie":
                hold_press(it, actor, "GUARD", 0.0, 0.0)
                return
            if it is not None and it.kind == "grapple" and getattr(it, "phase", "") == "throw":
                if try_lift_reversal(it, actor, sfx, self.match):
                    if not getattr(it, "proto_rolled", False):
                        self.match.flash_banner("REVERSED!", 0.80)
                return
        match_flow.shake_off(actor)
        # WRC48: a man on the mat only fights to get up (with the other man down beside him his mash was read as a
        # ground attack, and he was on his feet dropping a knee in one frame)
        floored = str(actor.state) in ("down", "down_roll", "fall", "getup")
        kind, b = ("pass", btn) if floored else filter_action(self, actor, btn)
        if kind == "pass":
            if b == "X":
                # WRC26.2: for whip_catch, read here: the match turns the pair into its own frame (pair_frame)
                from main import active_enemies
                run_e = min((e for e in active_enemies(actor, self.wrestlers) if getattr(e, "whipped_run", False)),
                            key=lambda e: (e.x - actor.x) ** 2 + (e.y - actor.y) ** 2, default=None)
                actor.proto_x_side = "neutral" if run_e is None else stick_side(actor, run_e, stick_x, stick_y)
            out = orig_handle(self, actor, b, stick_x, stick_y, sfx, *args, **kwargs)
            if b == "TAUNT" and actor.control == "CPU" and str(actor.state) == "taunt":
                cpu_comeback(self, actor, sfx)
            return out
        if kind == "ropes":
            ra = getattr(actor, "proto_run_at", None)
            if ra is not None:
                actor.proto_run_at = None
                stick_x, stick_y = ra
            run_ropes(actor, stick_x, stick_y, sfx, self.ring)
        elif kind in ("dive", "crossbody"):
            from main import active_enemies
            tgt = min(active_enemies(actor, self.wrestlers),
                      key=lambda e: (e.x - actor.x) ** 2 + (e.y - actor.y) ** 2, default=None)
            name, dv = top_rope_move(actor, b if kind == "dive" else "B")
            actor.trigger_dive(sfx, target=tgt, dive_variant=dv)
            self.match.flash_banner(f"{actor.name} — {name}!!", 0.9)
            tel = getattr(self.match, "telemetry", None) or getattr(self, "telemetry", None)
            if tel is not None:
                tel.top_rope_dives += 1
                tel.record_move(name)
        elif kind == "pullup":
            tgt = _downed_near(self, actor)
            if tgt is not None and not start_pullup(self, actor, tgt, sfx):
                actor.trigger_stomp(tgt, sfx)
        elif kind in ("drop_b", "drop_y"):
            tgt = _downed_near(self, actor)
            if tgt is not None:
                side, up, down = abs(stick_x) > 0.35, stick_y < -0.35, stick_y > 0.35
                if kind == "drop_b":
                    fn = actor.trigger_elbow_drop if down else (actor.trigger_knee_drop if (side or up) else actor.trigger_stomp)
                else:
                    fn = actor.trigger_fist_drop if up else (actor.trigger_leg_drop if (side or down) else actor.trigger_elbow_drop)
                if fn(tgt, sfx) is False:
                    actor.trigger_stomp(tgt, sfx)
        elif kind in ("stomp", "elbow", "legdrop"):
            tgt = _downed_near(self, actor)
            if tgt is not None and kind in ("stomp", "elbow"):
                # WRC5.3: archetype ground attacks. The CPU's stomp / elbow are its archetype's first / second;
                # a player's A stays the stomp (CLASSIC keeps the 2D game's B / Y drops in drop_b / drop_y)
                g = archetype_moves(actor)["ground"]
                pick = None
                if actor.control == "CPU":
                    pick = g[0] if kind == "stomp" else g[1]
                elif kind == "elbow":
                    pick = g[0] if g[0] != "STOMP" else g[1]
                if pick is not None and _ground_fn(actor, pick)(tgt, sfx) is not False:
                    return
            if tgt is not None:
                {"stomp": actor.trigger_stomp, "elbow": actor.trigger_elbow_drop,
                 "legdrop": actor.trigger_leg_drop}[kind](tgt, sfx)
        elif kind == "punch":
            actor.proto_strike_dir = _strike_direction(actor, stick_x, stick_y)
            actor.trigger_punch(sfx)
        elif kind == "spear":
            if actor.trigger_spear(sfx):
                _start_attack_record(actor, "running_spear")
                self.match.flash_banner(f"{actor.name} — SPEAR!!", 0.75)
        elif kind == "stun_finisher":
            from main import active_enemies
            tgt_s = next((
                e for e in active_enemies(actor, self.wrestlers)
                if e.outside_ring == actor.outside_ring and str(e.state) == "dizzy"
                and ((e.x - actor.x) ** 2 + (e.y - actor.y) ** 2) <= 155.0 ** 2
                and not self.match.is_busy(e)
            ), None)
            if tgt_s is not None and not self.match.is_busy(actor):
                it_f = Interaction("grapple", self.match.paired_anims, self.match.grapple_mode, rng=self.match.rng)
                it_f.p1 = actor
                it_f.p2 = tgt_s
                it_f.winner = actor
                it_f.loser = tgt_s
                it_f.anchor_x = (actor.x + tgt_s.x) * 0.5
                it_f.anchor_y = (actor.y + tgt_s.y) * 0.5
                import math as _m
                actor.set_facing_angle(_m.atan2(tgt_s.y - actor.y, tgt_s.x - actor.x))
                self.match.interactions.append(it_f)
                # AAA-1 fix: route through sim_grapple._finisher so momentum resets to 0, finisher_stun_timer
                # is set, and submission finishers lock in cleanly (closes infinite stun-finisher exploit!)
                if str(getattr(actor, "finisher_name", "")).upper() == "TOMBSTONE PILEDRIVER":
                    try:
                        sfx.play("bell", volume=0.72, use_bell_bus=True)
                    except Exception:
                        pass
                sim_grapple._finisher(it_f, actor, tgt_s, 0.0, sfx, self.match, None)
                sfx.play_crowd_pop(0.95)
                self.match.flash_banner(f"{actor.name} — {actor.finisher_name}!!", 1.1)
            else:
                return orig_handle(self, actor, "X", stick_x, stick_y, sfx, *args, **kwargs)
        elif kind == "groggy_move":
            from main import active_enemies
            import math as _m
            tgt_g = min((e for e in active_enemies(actor, self.wrestlers)
                         if e.outside_ring == actor.outside_ring and str(e.state) == "dizzy" and not self.match.is_busy(e)),
                        key=lambda e: (e.x - actor.x) ** 2 + (e.y - actor.y) ** 2, default=None)
            if tgt_g is not None and not self.match.is_busy(actor):
                it_g = Interaction("grapple", self.match.paired_anims, self.match.grapple_mode, rng=self.match.rng)
                it_g.p1, it_g.p2 = actor, tgt_g
                it_g.winner, it_g.loser = actor, tgt_g
                it_g.anchor_x = (actor.x + tgt_g.x) * 0.5
                it_g.anchor_y = (actor.y + tgt_g.y) * 0.5
                actor.set_facing_angle(_m.atan2(tgt_g.y - actor.y, tgt_g.x - actor.x))
                self.match.interactions.append(it_g)
                # WRC32: the big move once he is set up; until then another blow that keeps him on his feet
                mv_g = (situational_move(GROGGY_MOVES, actor, tgt_g, stick_side(actor, tgt_g, stick_x, stick_y), self.match.rng)
                        if match_flow.is_set_up(tgt_g) else match_flow.setup_move(actor))
                if (actor.control == "CPU" and match_flow.is_set_up(tgt_g) and superplex_ready(actor, tgt_g)
                        and str(self.match_mode) in ONE_ON_ONE and self.match.rng.random() < CPU_SUPERPLEX_TRY):
                    mv_g = WHIP                       # WRC33: into the corner, then up top with him
                it_g.start_throw(mv_g, sfx, self.match, whip_dir=0.0, callouts=self.callouts, allow_reverse=False, input_btn="X")
        elif kind == "signature_move":
            from main import active_enemies
            tgt_sig = next((
                e for e in active_enemies(actor, self.wrestlers)
                if e.outside_ring == actor.outside_ring and str(e.state) in FIN_TARGET_STATES
                and ((e.x - actor.x) ** 2 + (e.y - actor.y) ** 2) <= FIN_REACH ** 2
                and not self.match.is_busy(e)
            ), None)
            if tgt_sig is not None and not self.match.is_busy(actor):
                sig_mv = signature_move_for(actor)
                it_s = Interaction("grapple", self.match.paired_anims, self.match.grapple_mode, rng=self.match.rng)
                it_s.p1, it_s.p2 = actor, tgt_sig
                it_s.winner, it_s.loser = actor, tgt_sig
                it_s.anchor_x = (actor.x + tgt_sig.x) * 0.5
                it_s.anchor_y = (actor.y + tgt_sig.y) * 0.5
                import math as _m
                actor.set_facing_angle(_m.atan2(tgt_sig.y - actor.y, tgt_sig.x - actor.x))
                self.match.interactions.append(it_s)
                it_s.start_throw(sig_mv, sfx, self.match, whip_dir=0.0, callouts=None, allow_reverse=True, input_btn="X")
                actor.momentum = 100.0   # Signature connects -> unlocks 100% Finisher Climax!
                try:
                    sfx.play_crowd_pop(0.85)
                except Exception:
                    pass
                self.match.flash_banner(f"SIGNATURE MOVE!! {sig_mv} — FINISHER READY!", 1.35)
        elif kind == "fin_finisher":
            tgt_f = finisher_target(self, actor)
            if tgt_f is not None:
                was_down = str(getattr(tgt_f, "state", "")) in ("down", "floor_flat")
                fin_up = str(getattr(actor, "finisher_name", "")).upper()
                it_f = Interaction("grapple", self.match.paired_anims, self.match.grapple_mode, rng=self.match.rng)
                it_f.p1, it_f.p2 = actor, tgt_f
                it_f.winner, it_f.loser = actor, tgt_f
                it_f.anchor_x = (actor.x + tgt_f.x) * 0.5
                it_f.anchor_y = (actor.y + tgt_f.y) * 0.5
                import math as _m
                actor.set_facing_angle(_m.atan2(tgt_f.y - actor.y, tgt_f.x - actor.x))
                self.match.interactions.append(it_f)
                if fin_up == "TOMBSTONE PILEDRIVER":
                    try:
                        sfx.play("bell", volume=0.72, use_bell_bus=True)
                    except Exception:
                        pass
                sim_grapple._finisher(it_f, actor, tgt_f, 0.0, sfx, self.match, None)
                if was_down and fin_up in ("ATOMIC LEG DROP", "HOLLYWOOD LEG DROP") and it_f.kind == "grapple":
                    # Opponent already flattened on back -> skip Beat 1 Big Boot straight into Rope Rebound & Leg Drop!
                    it_f.timer = max(float(getattr(it_f, "timer", 0.0)), 0.52)
                elif was_down and fin_up == "MACHO ELBOW DROP" and it_f.kind == "grapple":
                    # Opponent already flattened -> skip Beat 1 Scoop Slam straight into Top-Rope Ascent & Sky-Point!
                    it_f.timer = max(float(getattr(it_f, "timer", 0.0)), 0.54)
                elif was_down and fin_up == "VADER BOMB" and it_f.kind == "grapple":
                    # Opponent already flattened -> skip Beat 1 slam straight into Vader Time Salute & Middle-Rope Slingshot!
                    it_f.timer = max(float(getattr(it_f, "timer", 0.0)), 0.56)
                elif was_down and fin_up == "EARTHQUAKE SPLASH" and it_f.kind == "grapple":
                    # Opponent already flattened -> skip Beat 1 slam straight into Seismic Stomp Dance & Splash!
                    it_f.timer = max(float(getattr(it_f, "timer", 0.0)), 0.42)
                self.match.flash_banner(f"{actor.name} — {actor.finisher_name}!!", 1.1)
        elif kind == "kick":
            actor.proto_strike_dir = _strike_direction(actor, stick_x, stick_y)
            actor.trigger_kick(sfx)
        elif kind == "crawling_cover":
            try_crawling_cover(self, actor, sfx)
            return
        elif kind == "weapon_pull":
            if try_ringside_weapon_pull(self, actor, sfx):
                from main import FloatingCallout
                self.callouts.append(FloatingCallout(f"{actor.held_weapon}!", actor.x, actor.y - 125.0, (214, 224, 240)))
                return
        elif kind == "weapon_swing":
            from main import active_enemies
            tgt_w = next((e for e in active_enemies(actor, self.wrestlers) if e.outside_ring == actor.outside_ring), None)
            if tgt_w is not None and try_weapon_swing(self, actor, tgt_w, sfx):
                return
            actor.trigger_punch(sfx)
            return
        elif kind == "suicide_dive":
            if try_suicide_dive(self, actor, sfx):
                return
            actor.trigger_kick(sfx)
            return
        elif kind == "table_use":
            m3d = getattr(self, "mode3d", None)
            if m3d is not None and m3d.tables is not None:
                m3d.tables.try_interact(self, actor, sfx)
        elif kind == "pin":
            tgt = _downed_near(self, actor)
            if tgt is not None:
                # Ground submission lock-in (e.g. Bret Hart Backbreaker -> Sharpshooter) when stick held up/away on worn downed foe
                if (
                    getattr(actor, "finisher_type", "") == "submission"
                    and stick_y < -0.35
                    and float(getattr(tgt, "damage", 0.0)) >= 40.0
                    and getattr(self.match.rules, "win_sub", True)
                    and self.match.match_mode not in ("LADDER", "ROYAL RUMBLE")
                ):
                    it_sub = Interaction("submission", self.match.paired_anims, self.match.grapple_mode, rng=self.match.rng)
                    it_sub.actor = actor
                    it_sub.victim = tgt
                    it_sub.move_name = actor.finisher_name
                    it_sub.is_midmatch_sub = float(getattr(actor, "momentum", 0.0)) < 100.0
                    if not it_sub.is_midmatch_sub:
                        actor.momentum = 0.0
                    it_sub.setup_timed_escape(tgt, is_sub=True, is_midmatch_sub=it_sub.is_midmatch_sub)
                    it_sub.anchor_x, it_sub.anchor_y = tgt.x, tgt.y
                    actor.facing = "R" if tgt.x >= actor.x else "L"
                    actor.start_state("sub_atk")
                    tgt.start_state("sub_vic")
                    actor.x = tgt.x - (32.0 if actor.facing == "R" else -32.0)
                    actor.y = tgt.y + 4.0
                    self.match.flash_banner(f"{actor.finisher_name}!", 1.25)
                    self.match.interactions.append(it_sub)
                    return
                if GROUND_2D and float(getattr(actor, "momentum", 0.0)) < 100.0 and not actor.outside_ring \
                        and str(tgt.state) == "down" and not getattr(tgt, "sim_seated", False) \
                        and getattr(self.match.rules, "win_sub", True) \
                        and self.match.match_mode not in ("LADDER", "ROYAL RUMBLE"):
                    want = stick_y < -0.35 if actor.control != "CPU" else (
                        float(tgt.damage) < 55.0
                        and self.match.rng.random() < CPU_GROUND_HOLD_CHANCE)
                    if want and ground_hold(self, actor, tgt, sfx):
                        return
                # Submission Only (pins can't win, submissions can): the cover becomes a hold, so any
                # wrestler can win it. It used to need a submission finisher, so Hogan v Undertaker in
                # Submission Only never ended (WRC3 playbot). Holds only make a man tap from 75 damage.
                if not getattr(self.match.rules, "win_pin", True) and getattr(self.match.rules, "win_sub", True) \
                        and not actor.outside_ring and str(tgt.state) == "down" \
                        and self.match.match_mode not in ("LADDER", "ROYAL RUMBLE"):
                    if ground_hold(self, actor, tgt, sfx):
                        return
                self.match.try_pin(actor, tgt, sfx)
    main.MatchSimulation.handle_action = handle_action
    _MM.MatchManager.whip_pick = staticmethod(whip_catch)

    # --- strikes: B is a plain front kick to the body (not the big boot knockdown) ----------------
    W = main.Wrestler
    orig_kick, orig_take, orig_punch = W.trigger_kick, W.take_hit, W.trigger_punch
    orig_stomp, orig_start_state = W.trigger_stomp, W.start_state

    def _has_weapon(actor) -> bool:
        return bool(
            getattr(actor, "has_ladder", False)
            or getattr(actor, "has_chair", False)
            or getattr(actor, "weapon_kind", "")
        )

    def start_state(self, new_state, *a, **k):
        out = orig_start_state(self, new_state, *a, **k)
        # Clear stale strike identity & attack record whenever leaving strike states!
        if str(new_state) not in ("punch", "kick", "stomp"):
            self.live_strike_id = ""
            self.combat_attack_record = None
        return out

    def _strike_direction(actor, sx: float, sy: float) -> str:
        """Map player stick vector relative to target into 'toward', 'away', 'side', or 'neutral'."""
        if getattr(actor, "control", "CPU") == "CPU":
            return "neutral"
        mag = (sx * sx + sy * sy) ** 0.5
        if mag < 0.45:
            return "neutral"
        tgt = getattr(actor, "target", None)
        if tgt is None:
            return "neutral"
        dx, dy = tgt.x - actor.x, tgt.y - actor.y
        d = (dx * dx + dy * dy) ** 0.5 or 1.0
        dot = (sx * dx + sy * dy) / (mag * d)
        if dot > 0.50:
            return "toward"
        if dot < -0.50:
            return "away"
        return "side"

    def trigger_stomp(self, target, sfx):
        orig_stomp(self, target, sfx)
        if self.state == "stomp":
            self.live_strike_id = "standing_stomp"
            _start_attack_record(self, "standing_stomp")

    def trigger_kick(self, sfx):
        orig_kick(self, sfx)
        if self.state == "kick":
            from render3d import strikes as _SK
            from sim_style import PX_PER_IN
            self.proto_strike_n = int(getattr(self, "proto_strike_n", 0)) + 1
            now = float(getattr(self, "proto_clock", 0.0))
            after_punch = now - float(getattr(self, "proto_last_punch", -99.0)) < _SK.ROUNDHOUSE_AFTER_PUNCH
            self.proto_spin = False
            import math as _m
            tgt = getattr(self, "target", None)
            dist_in = _m.hypot(tgt.x - self.x, tgt.y - self.y) / PX_PER_IN if tgt is not None else 40.0
            sdir = str(getattr(self, "proto_strike_dir", "neutral") or "neutral")
            forced_dk = "dropkick" if getattr(self, "whip_rebound_dropkick", False) else ""
            self.live_strike_id = _SK.select_kick_move(
                roundhouse=after_punch,
                legend=str(getattr(self, "roster_id", "")),
                dist_in=dist_in,
                strike_n=self.proto_strike_n,
                forced=forced_dk,
                direction=sdir,
                running=bool(self.attack_momentum),
            )
            # Sync sim strike_variant cleanly with live_strike_id (never wipe dropkick/big_boot knockdowns!)
            if self.live_strike_id == "running_big_boot":
                self.strike_variant = "big_boot_running"
            elif self.live_strike_id == "big_boot":
                self.strike_variant = "big_boot"
            elif self.live_strike_id == "dropkick":
                self.strike_variant = "dropkick_v2"
            elif not self.attack_momentum:
                self.strike_variant = ""
            self.proto_strike_dir = "neutral"
            _start_attack_record(self, self.live_strike_id)

    def _start_attack_record(actor, move_id: str) -> None:
        from render3d.strike_combat import AttackRecord, stamina_penalties
        aid = int(getattr(actor, "combat_attack_seq", 0)) + 1
        actor.combat_attack_seq = aid
        rec_m, dmg_m = stamina_penalties(float(getattr(actor, "stamina", 100.0)))
        actor.combat_attack_record = AttackRecord(
            attack_id=aid,
            move_id=str(move_id),
            start_tick=int(round(float(getattr(actor, "proto_clock", 0.0)) * 60.0)),
            recovery_mult=rec_m,
            damage_mult=dmg_m,
        )

    def trigger_punch(self, sfx):
        orig_punch(self, sfx)
        if self.state == "punch":
            # Weapons use dedicated Priority-3 weapon boxes & manifests, never barehanded strike IDs!
            if _has_weapon(self):
                self.live_strike_id = ""
                self.combat_attack_record = None
                return
            from render3d import strikes as _SK
            self.proto_last_punch = float(getattr(self, "proto_clock", 0.0))
            self.proto_strike_n = int(getattr(self, "proto_strike_n", 0)) + 1
            self.proto_punch_style = ""
            tgt = getattr(self, "target", None)
            if tgt is not None and str(tgt.state) == "block" and not self.attack_momentum:
                # a high guard: go downstairs - a body punch under the forearms
                self.combo_step = max(1, int(self.combo_step))
                self.proto_punch_style = "body"
            sdir = str(getattr(self, "proto_strike_dir", "neutral") or "neutral")
            self.live_strike_id = _SK.select_punch_move(
                int(getattr(self, "combo_step", 0)),
                style=self.proto_punch_style or "head",
                legend=str(getattr(self, "roster_id", "")),
                strike_n=self.proto_strike_n,
                direction=sdir,
                running=bool(self.attack_momentum),
            )
            self.proto_strike_dir = "neutral"
            _start_attack_record(self, self.live_strike_id)

    def take_hit(self, attacker, heavy, sfx, is_kick=False):
        import math as _m
        from render3d.strike_library import STRIKE_LIBRARY as _SL
        from render3d.strike_combat import resolve_guard_outcome, stamina_penalties
        mid = str(getattr(attacker, "live_strike_id", "") or "")
        sdef = _SL.get(mid)
        rec = getattr(attacker, "combat_attack_record", None)
        sx_hit = (float(attacker.x) + float(self.x)) * 0.5
        sy_hit = float(self.y) - 86.0
        # AAA-2: Evade dodge invulnerability frames cleanly avoid incoming strike!
        if float(getattr(self, "proto_clock", 0.0)) < float(getattr(self, "evade_invuln_until", 0.0)):
            return (False, False, False, sx_hit, sy_hit)
        # Authoritative duplicate-hit guard per unique attack_id (returns exact 5-tuple expected by main.py!)
        if rec is not None and id(self) in rec.hit_target_ids:
            return (False, False, False, sx_hit, sy_hit)
        was_attacking = str(self.state) in ("punch", "kick") and float(getattr(self, "state_time", 0.0)) < 0.25
        was_blocking = str(self.state) == "block"
        self.struck_kind = "kick" if is_kick else "punch"      # the sell: doubled over vs rocked back
        self.struck_by = attacker                              # live reactions match the blow
        self.struck_step = int(getattr(attacker, "combo_step", 0))
        self.struck_move_id = mid

        # Unified guard / parry / guard-break / rear-bypass / low-body-bypass rules (shared with lab!)
        gres = None
        if sdef is not None and was_blocking:
            def_face = float(getattr(self, "facing_angle", 0.0 if self.facing == "R" else _m.pi))
            gres = resolve_guard_outcome(
                sdef,
                (float(attacker.x), float(attacker.y)),
                (float(self.x), float(self.y)),
                def_face,
                True,
                def_stamina=float(getattr(self, "stamina", 100.0)),
                def_block_hold_s=float(getattr(self, "block_hold_time", 1.0)),
            )
            if not gres.blocked:
                # Rear attack or low/body strike cleanly bypasses standing high guard!
                self.state = "idle"
                self.block_hold_time = 0.0
            elif gres.parried:
                try:
                    sfx.play("guard_block")
                except Exception:
                    pass
                # Legible parry: defender takes 0 damage, attacker recoils, returns (kd, blocked, parried, sx, sy)!
                attacker.start_state("hit")
                attacker.state_time = 0.0
                if rec is not None:
                    rec.hit_target_ids.add(id(self))
                    rec.outcome = "parry"
                    attacker.combat_attack_record = rec
                return (False, True, True, sx_hit, sy_hit)
            else:
                self.stamina = max(0.0, float(getattr(self, "stamina", 100.0)) - gres.guard_stamina_drain)
                if gres.guard_broken:
                    self.state = "idle"
                    self.block_hold_time = 0.0

        # RC1.5: Giant / Super-Heavyweight Poise — fresh monsters shrug off light Step-0 punches
        # from smaller foes without staggering, forcing combos, kicks, or heavy blows to rock them!
        from ratings import giant_poise_active, strike_impact_mult
        if not was_blocking and giant_poise_active(self, attacker, is_kick=is_kick, heavy=heavy):
            base_chip = (float(sdef.damage) if sdef is not None else 2.2) * 0.65 * strike_impact_mult(attacker)
            self.damage = min(100.0, float(getattr(self, "damage", 0.0)) + base_chip * float(getattr(self, "sim_dmg_scale", 1.0)))
            self.since_hit_timer = 0.0
            if rec is not None:
                rec.hit_target_ids.add(id(self))
                rec.outcome = "hit"
            try:
                sfx.play("body_hit", x=self.x)
            except Exception:
                pass
            return (False, False, False, sx_hit, sy_hit)

        dmg_before = float(getattr(self, "damage", 0.0))
        _state_before = str(self.state)
        out = orig_take(self, attacker, heavy, sfx, is_kick)
        if rec is not None:
            rec.hit_target_ids.add(id(self))
            if gres is not None and gres.blocked and not gres.guard_broken:
                rec.outcome = "block"
            else:
                rec.outcome = "hit"

        # Apply authoritative low-stamina + per-wrestler impact power scaling
        if sdef is not None and float(self.damage) > dmg_before:
            _rm, dm = stamina_penalties(float(getattr(attacker, "stamina", 100.0)))
            imp_m = strike_impact_mult(attacker)
            tot_m = dm * imp_m
            if abs(tot_m - 1.0) > 1e-3:
                delta = float(self.damage) - dmg_before
                self.damage = min(100.0, dmg_before + delta * tot_m)

        if str(self.state) == "hit":
            if sdef is not None and sdef.sfx_event in ("chop", "slap", "superkick", "club", "body_hit"):
                try:
                    sfx.play(sdef.sfx_event)
                except Exception:
                    pass
            if was_attacking and sdef is not None and sdef.knockdown_on_counter:
                # Counter-hit heavy strike bonus damage & extra pushback
                self.damage = min(100.0, float(getattr(self, "damage", 0.0)) + sdef.damage * 0.25)
                self.vx, self.vy = self.vx * 1.35, self.vy * 1.35
            k = HIT_KNOCKBACK["kick" if is_kick else "punch"]
            self.vx, self.vy = self.vx * k, self.vy * k
        elif str(self.state) == "fall" and _state_before != "fall":
            # a knockdown carries by who hit whom: a big man barely moves a bigger one, and sends a
            # small one further (the sim's launch was the same for everybody)
            k = knockdown_carry(attacker, self)
            self.vx, self.vy = self.vx * k, self.vy * k
        if (gres is None or not gres.blocked or gres.guard_broken) and str(self.state) in ("hit", "dizzy", "fall") \
                and _state_before not in ("down", "floor_flat", "fall"):
            match_flow.after_strike(attacker, self, heavy, _state_before == "dizzy")   # WRC32: set-up work
        return out
    W.trigger_kick, W.take_hit, W.trigger_punch = trigger_kick, take_hit, trigger_punch
    W.trigger_stomp, W.start_state = trigger_stomp, start_state

    # --- the spinning heel kick runs longer (its hit window stretches with it) --------------------
    import anim_manifest as AM
    from render3d.strikes import SPIN_DUR_SCALE, PUNCH_DUR_SCALE, KICK_DUR_SCALE, STOMP_DUR_SCALE
    orig_window = AM.strike_window_from_manifest
    orig_total = main.strike_total_duration
    orig_update = W.update
    _upd = {"w": None}

    def strike_window_from_manifest(actor):
        dur, p_now, lo, hi = orig_window(actor)
        if _has_weapon(actor):
            return dur, p_now, lo, hi
        st = str(getattr(actor, "state", ""))
        from render3d.strike_library import STRIKE_LIBRARY
        mid = str(getattr(actor, "live_strike_id", "") or "")
        if st == "stomp":
            sdef = STRIKE_LIBRARY["standing_stomp"]
            dur = sdef.duration_s
            p_now = float(actor.state_time) / max(1e-4, dur)
            lo, hi = sdef.active_u_window
        elif st in ("punch", "kick"):
            if mid not in STRIKE_LIBRARY:
                if getattr(actor, "attack_momentum", False):
                    mid = "running_big_boot" if st == "kick" else "running_lariat"
                elif st == "kick":
                    mid = "front_kick"
                else:
                    step = max(0, min(2, int(getattr(actor, "combo_step", 0))))
                    mid = ("jab", "straight_punch", "right_hook")[step]
            sdef = STRIKE_LIBRARY[mid]
            from ratings import strike_tempo_mult
            tempo = 1.0 if bool(getattr(actor, "attack_momentum", False)) else strike_tempo_mult(actor)
            dur = sdef.duration_s * tempo
            p_now = float(actor.state_time) / max(1e-4, dur)
            lo, hi = sdef.active_u_window
        return dur, p_now, lo, hi

    def strike_total_duration(state, *a, **k):
        from render3d.strike_library import STRIKE_LIBRARY
        from render3d.strike_combat import stamina_penalties
        w = _upd["w"]
        if w is not None and _has_weapon(w):
            return orig_total(state, *a, **k)
        running = (a[1] if len(a) > 1 else k.get("attack_momentum", False))
        landed = (a[2] if len(a) > 2 else k.get("landed", True))
        mid = str(getattr(w, "live_strike_id", "") or "") if w is not None else ""
        rec = getattr(w, "combat_attack_record", None) if w is not None else None
        rec_mult = rec.recovery_mult if rec is not None else (
            stamina_penalties(float(getattr(w, "stamina", 100.0)))[0] if w is not None else 1.0
        )
        if state == "stomp":
            sdef = STRIKE_LIBRARY["standing_stomp"]
            base = sdef.duration_s if landed else sdef.whiff_duration_s
            return base + (sdef.recovery_frames / 60.0) * max(0.0, rec_mult - 1.0)
        if state in ("punch", "kick"):
            if mid not in STRIKE_LIBRARY:
                if running:
                    mid = "running_big_boot" if state == "kick" else "running_lariat"
                elif state == "kick":
                    mid = "front_kick"
                else:
                    step = a[0] if a else k.get("combo_step", getattr(w, "combo_step", 0) if w is not None else 0)
                    mid = ("jab", "straight_punch", "right_hook")[max(0, min(2, int(step or 0)))]
            sdef = STRIKE_LIBRARY[mid]
            from ratings import strike_tempo_mult
            tempo = 1.0 if (w is None or running or bool(getattr(w, "attack_momentum", False))) else strike_tempo_mult(w)
            base = (sdef.duration_s if landed else sdef.whiff_duration_s) * tempo
            return base + (sdef.recovery_frames / 60.0) * tempo * max(0.0, rec_mult - 1.0)
        return orig_total(state, *a, **k)

    def update(self, *a, **k):
        _upd["w"] = self
        before = float(getattr(self, "damage", 0.0))
        was_dive = str(self.state) == "dive"
        dive_hit = bool(getattr(self, "attack_has_hit", False) or getattr(self, "attack_hit_ids", None))
        try:
            return orig_update(self, *a, **k)
        finally:
            _upd["w"] = None
            if was_dive and str(self.state) == "getup":
                dive_landing(self, dive_hit or bool(getattr(self, "attack_has_hit", False)
                                                    or getattr(self, "attack_hit_ids", None)))
            # resting heals some of a beating, not all of it: damage can't recover below
            # HEAL_KEEP x the most it has been (a good defender can't reset to fresh forever)
            peak = max(float(getattr(self, "proto_peak_damage", 0.0)), before, float(self.damage))
            self.proto_peak_damage = peak
            floor = HEAL_KEEP * peak
            if self.damage < before and self.damage < floor:
                self.damage = min(before, floor)
    AM.strike_window_from_manifest = strike_window_from_manifest

    # WRC31.1: a punch or kick from just out of reach steps in, to arrive as the blow does
    orig_root = W._root_motion

    def _root_motion(self, *a, **k):
        vx, vy = orig_root(self, *a, **k)
        st, t = str(self.state), getattr(self, "target", None)
        if st not in ("punch", "kick") or not getattr(self, "free_facing", False) or self.attack_momentum \
                or t is None or t.outside_ring != self.outside_ring or not main.can_be_struck(t):
            return vx, vy
        dur, p_now, lo, _hi = strike_window_from_manifest(self)
        left = (lo - p_now) * dur
        if left <= 0.0:
            return vx, vy
        dx, dy = t.x - self.x, t.y - self.y
        d = (dx * dx + dy * dy) ** 0.5 or 1.0
        fx, fy = self.forward()
        if d > STEP_IN_FROM_PX or (dx * fx + dy * fy) / d < 0.6:
            return vx, vy
        lb = CS.get_strike_hitbox_spec(self)[0]
        need = d - (lb.front_hi + float(t.body_rx) - 8.0) if lb is not None else 0.0
        if need <= 0.0:
            return vx, vy
        v = min(STEP_IN_MAX_V, need / max(left, 1.0 / 60.0))
        if vx * dx / d + vy * dy / d < v:
            vx, vy = dx / d * v, dy / d * v
        return vx, vy
    W._root_motion = _root_motion
    main.strike_total_duration = strike_total_duration
    W.update = update

    # --- CPU defence and offence around the guard -----------------------------------------------
    orig_decide = main.decide_ai

    def decide_ai(w, *args, **kwargs):
        match_flow.cpu_urgency(w)
        cd0 = float(getattr(w, "ai_attack_cooldown", 0.0))
        dec = orig_decide(w, *args, **kwargs)
        match_ = args[1] if len(args) > 1 else kwargs.get("match")
        ring_ = args[2] if len(args) > 2 else kwargs.get("ring")
        if match_ is not None and ring_ is not None and getattr(match_, "tables_ctrl", None) is not None:
            td = cpu_tables(w, dec, match_, ring_, kwargs.get("rng"))
            if td is not None:
                return td
        if dec.btn == "TAUNT" and cpu_taunt_ok(w, kwargs.get("rng")):
            return dec                                # difficulty: the CPU plays to the crowd for meter
        if dec.btn in CPU_DROPPED_BUTTONS:
            # Allow CPU RING transitions when following a ringside opponent or returning from ringside!
            t_ai = getattr(w, "target", None)
            allow_ring = (
                dec.btn == "RING"
                and (bool(getattr(w, "outside_ring", False)) or (t_ai is not None and bool(getattr(t_ai, "outside_ring", False)))
                     # a tag at his own corner (WRC3: dropping it left both legal men waiting in their
                     # corners for a tag that never came, and a tag match ran 30 minutes; match_harness)
                     or (getattr(ring_, "tag_team", False) and main.near_own_tag_corner(w)))
            )
            if not allow_ring:
                # a taunt / ring exit the prototype drops during normal in-ring brawling: give
                # back the cooldown it cost so the CPU carries on instead of standing around
                dec.btn = ""
                w.ai_attack_cooldown = min(float(getattr(w, "ai_attack_cooldown", 0.0)), cd0)
                if hasattr(w, "ai_bailout_stall_t"):
                    w.ai_bailout_stall_t = 0.0
                w._heel_bailout_pending = False
        ring = args[2] if len(args) > 2 else kwargs.get("ring")
        if ring is not None and getattr(ring, "steel_cage", False):
            cd = cpu_cage(w, dec, ring, kwargs.get("rng"))
            if cd is not None:
                return cd
        dec = cpu_top_rope(w, dec, ring, kwargs.get("rng"))
        dec = let_him_up(w, cpu_adapt(w, dec, kwargs.get("rng")))
        return cpu_cover(w, cpu_guard_tactics(w, dec, kwargs.get("rng")), kwargs.get("rng"))
    main.decide_ai = decide_ai

    # --- strike reach: longer, to match the wider fighting distance (not the classic numbers) -------
    import collision_shapes as CS
    orig_spec = CS.get_strike_hitbox_spec

    def get_strike_hitbox_spec(actor):
        lb, heavy, sweep, prio = orig_spec(actor)
        # Preserve authoritative Priority-3 weapon boxes (chair, kendo stick, bell hammer, ladder)!
        if lb is None or _has_weapon(actor):
            return lb, heavy, sweep, prio
        st = str(getattr(actor, "state", ""))
        from render3d.strike_library import STRIKE_LIBRARY
        from sim_style import PX_PER_IN
        mid = str(getattr(actor, "live_strike_id", "") or "")
        if st in ("punch", "kick") and mid in STRIKE_LIBRARY:
            sdef = STRIKE_LIBRARY[mid]
            is_run = bool(getattr(actor, "attack_momentum", False))
            # Honest range in sim pixels: effective_range_in minus defender hurtbox radius (~9 in);
            # running clotheslines/spears/boots get wider sweep forgiveness so charging tackles connect reliably!
            reach_px = max(72.0, (sdef.effective_range_in - 9.0) * PX_PER_IN) + (16.0 if is_run else 0.0)
            z_lo_px = max(0.0, sdef.target_height_in[0] * PX_PER_IN * 0.65)
            z_hi_px = max(z_lo_px + 28.0, sdef.target_height_in[1] * PX_PER_IN * 0.85)
            lb = CS.LocalBox(lb.front_lo, reach_px, lb.depth_half + (11.0 if is_run else 5.0), z_lo_px, z_hi_px,
                             kind=lb.kind, label=sdef.move_id)
            out_prio = 2 if is_run else (1 if sdef.heavy else 0)
            return lb, bool(sdef.heavy or is_run), bool(sweep or is_run), out_prio
        if st in STRIKE_REACH_PLUS and lb.label in ("jab", "cross", "haymaker", "big_boot"):
            lb = CS.LocalBox(lb.front_lo, lb.front_hi + STRIKE_REACH_PLUS[st], lb.depth_half, lb.z_lo, lb.z_hi,
                             kind=lb.kind, label=lb.label)
        return lb, heavy, sweep, prio
    CS.get_strike_hitbox_spec = get_strike_hitbox_spec

    # --- spacing: free-standing wrestlers keep about an arm's length apart -------------------------
    orig_step = main.MatchSimulation.step_fixed_tick

    def step_fixed_tick(self, *args, **kwargs):
        sprint_speed(self)
        # Rising-edge GUARD detection for single-attempt lift reversals during throw setup
        held_map = {}
        if len(args) >= 3:
            held_map["P1"] = bool(args[1][2]) if isinstance(args[1], (tuple, list)) and len(args[1]) >= 3 else False
            held_map["P2"] = bool(args[2][2]) if isinstance(args[2], (tuple, list)) and len(args[2]) >= 3 else False
        extra = getattr(self, "held_extra", None) or {}       # P3 / P4 in the Rumble (WRC22)
        held_map.update({k: bool(v[2]) for k, v in extra.items()})
        sfx_arg = args[3] if len(args) >= 4 else kwargs.get("sfx")
        for w in self.wrestlers:
            if w.control in held_map:
                blk = held_map[w.control]
                prev_blk = bool(getattr(w, "_proto_prev_blk", False))
                w._proto_prev_blk = blk
                if blk and not prev_blk:
                    it_g = _interaction_of(self.match, w)
                    if it_g is not None and getattr(it_g, "proto_hold", None) is not None and getattr(it_g, "phase", "") == "tie":
                        hold_press(it_g, w, "GUARD", 0.0, 0.0)
                    elif it_g is not None and it_g.kind == "grapple" and getattr(it_g, "phase", "") == "throw":
                        if try_lift_reversal(it_g, w, sfx_arg, self.match):
                            if not getattr(it_g, "proto_rolled", False):
                                self.match.flash_banner("REVERSED!", 0.80)
                # AAA-2 evade: hold guard and flick the stick out of neutral to sidestep. try_evade_dodge
                # was written but never called, so nobody could dodge (WRC3)
                held = args[1] if w.control == "P1" else (args[2] if w.control == "P2" else extra[w.control])
                mx, my = float(held[0]), float(held[1])
                mag = (mx * mx + my * my) ** 0.5
                was_neutral = bool(getattr(w, "_proto_stick_neutral", True))
                w._proto_stick_neutral = mag < 0.35
                if blk and was_neutral and mag >= 0.6 and not self.match.is_busy(w)                         and try_evade_dodge(w, mx, my, self.ring, sfx_arg):
                    from main import FloatingCallout
                    self.callouts.append(FloatingCallout("DODGE!", w.x, w.y - 118.0, (160, 220, 255)))
            w.proto_clock = float(getattr(self, "match_elapsed", 0.0))
            match_flow.announce(w, self.match)
            full = float(getattr(w, "momentum", 0.0)) >= 100.0
            if full and not getattr(w, "proto_fin_full", False):
                w.proto_fin_fills = int(getattr(w, "proto_fin_fills", 0)) + 1
            w.proto_fin_full = full
            w._proto_no_pin = not bool(getattr(getattr(self, "rules", None), "win_pin", True))
            cs = CPU_STYLE.get(str(getattr(w, "roster_id", "")))
            if cs and w.control == "CPU" and getattr(w, "ai_style", "") != cs:
                w.ai_style = cs
        from render3d import choreo as _ch, grapple_library as _GL, sim_bridge as _SB

        def _atk_grounds(it_g) -> bool:
            w_a, w_v = getattr(it_g, "winner", None), getattr(it_g, "loser", None)
            if (w_a is not None and w_v is not None
                    and getattr(w_a, "roster_id", "") in _SB.LIVE_LEGENDS
                    and getattr(w_v, "roster_id", "") in _SB.LIVE_LEGENDS):
                gid = _GL.match_grapple_id(str(it_g.move_name))
                if gid is not None:
                    return _GL.attacker_ends_down(_GL.get_grapple(gid))
            ks = _ch.keys_for(it_g.move_name)
            return bool(ks and ks[-1].aground)

        throwing = [it for it in self.match.interactions
                    if not it.done and it.kind == "grapple" and it.phase == "throw"
                    and _atk_grounds(it)]
        bridging = [it for it in self.match.interactions
                    if not it.done and it.kind == "grapple" and it.phase == "throw"
                    and it.winner is not None and it.move_name in BRIDGE_PIN_MOVES]
        ripping = [it for it in self.match.interactions
                   if not it.done and it.kind == "grapple" and it.phase == "throw"
                   and it.winner is not None and it.move_name in RIP_PIN_MOVES]
        cpu_throw_reversals(self, sfx_arg)
        out = orig_step(self, *args, **kwargs)
        whip_direction(self)
        self.ring.cage_escape_on = bool(getattr(self.rules, "win_cage_escape", True))      # for cpu_cage
        for it in bridging:
            # Perfect-plex: the suplex rolls straight into a bridging pin
            if it.done and it.loser is not None and str(it.loser.state) in ("down", "floor_flat") \
                    and getattr(it, "sim_result", "landed") != "reversed":
                bridge_pin(self, it.winner, it.loser, sfx_arg)
        for it in ripping:
            # Undertaker's Tombstone Piledriver -> iconic Rest In Peace crossed-arms kneeling pin cover!
            if it.done and it.loser is not None and str(it.loser.state) in ("down", "floor_flat") \
                    and getattr(it, "sim_result", "landed") != "reversed":
                rip_pin(self, it.winner, it.loser, sfx_arg)
        for w in self.wrestlers:
            if getattr(w, "proto_bridge_pin", False) and not any(
                    i.kind == "pin" and not i.done and getattr(i, "actor", None) is w for i in self.match.interactions):
                if str(w.state) not in ("throw_atk", "pin_atk"):
                    w.proto_bridge_pin = False
            if getattr(w, "proto_rip_pin", False) and not any(
                    i.kind == "pin" and not i.done and getattr(i, "actor", None) is w for i in self.match.interactions):
                if str(w.state) not in ("throw_atk", "pin_atk"):
                    w.proto_rip_pin = False
        for it in throwing:
            # moves that take the attacker down with them (suplexes, DDT, piledriver): he gets up off
            # the mat, not out of thin air
            if it.done and it.winner is not None and str(it.winner.state) in FREE_STATES:
                it.winner.start_state("getup")
        keep_spacing(self)
        m3d = getattr(self, "mode3d", None)
        if m3d is not None and m3d.active:
            m3d.step(self, 1.0 / 60.0, sfx_arg)
        return out
    main.MatchSimulation.step_fixed_tick = step_fixed_tick

    # --- audio: contact sounds only (no music, crowd, announcer, calls, grunts, bell or UI) --------
    install_audio()

    # --- CPU circling: after the feel-out it still circles now and then between exchanges ---------
    import sim_ai
    orig_feel = sim_ai.feel_out_motion

    def feel_out_motion(w, target, dec, act):
        if act != 1 and not dec.btn:
            n = int(getattr(w, "proto_circle_ticks", 0)) + 1
            w.proto_circle_ticks = n
            # difficulty (D3): a harder CPU spends less of the match circling (w.diff_gap)
            if n % CIRCLE_PERIOD < CIRCLE_TICKS * min(1.5, float(getattr(w, "diff_gap", 1.0))):
                return orig_feel(w, target, dec, 1)
        return orig_feel(w, target, dec, act)
    sim_ai.feel_out_motion = feel_out_motion

    # --- only the clips this prototype draws are loaded --------------------------------------------
    from render3d import sim_bridge as SB
    SB.RIG_CLIP_FILTER = set(CLIPS)

    # --- safety net: the other move entry points do nothing --------------------------------------

    def _no(*_a, **_k):
        return False

    _ENGINE_ROPE_OR_CORNER["f"] = W.trigger_rope_or_corner     # kept for the cage climb

    def trigger_rope_or_corner(self, stick_x, ring, sfx, stick_y=0.0):
        run_ropes(self, stick_x, stick_y, sfx, ring)
    W.trigger_rope_or_corner = trigger_rope_or_corner
    for name in ("trigger_knee_drop", "trigger_fist_drop"):
        if not hasattr(W, "_proto_raw_" + name):
            setattr(W, "_proto_raw_" + name, getattr(W, name))   # archetype ground moves use them in any feel
        def _drop(self, *a, _f=getattr(W, "_proto_raw_" + name), **k):
            return _f(self, *a, **k) if GROUND_2D else False      # the 2D game's Y drops: CLASSIC feel only
        setattr(W, name, _drop)
    from match_manager import MatchManager
    def try_corner_interaction(self, attacker, victim, sfx, kind="grapple", stick_y=0.0, callouts=None, **_k):
        return corner_move(self, attacker, victim, sfx, kind, callouts, stick_y=stick_y)
    MatchManager.try_corner_interaction = try_corner_interaction
    _ENGINE_MOVES["try_midmatch_submission"] = MatchManager.try_midmatch_submission
    from match_manager import Interaction as _It
    _orig_it_update = _It.update

    def it_update(self, dt, ring, ref, sfx, *a, **k):
        if self.kind == "pullup" and not self.done and getattr(self.actor, "free_facing", False):
            atk, vic = self.actor, self.victim
            self.timer += dt
            for w in (atk, vic):
                w.vx = w.vy = 0.0
            atk.face_toward(vic.x, vic.y)
            if self.timer >= PULLUP_TIME:
                vic.down_prone = False
                vic.sim_seated = False
                vic.face_toward(atk.x, atk.y)
                self.chain_grapple = (atk, vic, PULLUP_BIAS)
                self.done = True
            return 0.0, 0.0
        return _orig_it_update(self, dt, ring, ref, sfx, *a, **k)
    _It.update = it_update
    for name in ("try_finisher", "try_midmatch_submission"):
        if hasattr(MatchManager, name):
            setattr(MatchManager, name, _no)
