"""Data-driven WWF Royal Rumble (Genesis) grapple move & finisher definitions.

Standard wrestling moves are restricted strictly to verified Sega Genesis
*WWF Royal Rumble* (1993) ROM moves (`WWF Royal Rumble (JUE) [!].bin`):
  - Neutral:  BODY SLAM (0xB8), SUPLEX (0xB4), BACK DROP (0xC4), IRISH WHIP (0xBC)
  - Tech/Dir: HIP TOSS (0xC0), HEADBUTT (0xB0), ATOMIC DROP (0xD4), PILEDRIVER (0xD8)
  - Fouls:    EYE RAKE (0xCC), CHOKEHOLD (0xD0)

All 24 roster finishers are preserved: Royal Rumble finishers mirror the ROM directly,
while non-RR legends' finishers use Royal Rumble's stepped-cel animation style.
"""

ROYAL_RUMBLE_STANDARD_MOVES: frozenset[str] = frozenset({
    "BODY SLAM",
    "BACKBREAKER",
    "DDT",
    "IRISH WHIP",
    "VERTICAL SUPLEX",
    "POWERBOMB",
    "SPINEBUSTER",
    "SWINGING NECKBREAKER",
    "RAZOR'S EDGE",
    "SPEAR",
    "F5",
    "SUPLEX",
    "BACK DROP",
    "HIP TOSS",
    "SNAPMARE",
    "ARM DRAG",
    "RUNNING BULLDOG",
    "LOU THESZ PRESS",
    "SCOOP POWERSLAM",
    "SIDEWALK SLAM",
    "SAMOAN DROP",
    "SNAP SUPLEX",
    "GERMAN SUPLEX",
    "BELLY-TO-BELLY SUPLEX",
    "RUSSIAN LEG SWEEP",
    "FULL NELSON SLAM",
    "CORNER 10-PUNCH",
    "STINGER SPLASH",
    "SUPERPLEX",
    "FLYING CROSSBODY",
    "FROG SPLASH",
    "LOW BLOW",
    "HAIR-PULL MAT SLAM",
    "DOUBLE CLOTHESLINE",
    "HART ATTACK",
    "CHOKESLAM",
    "TOMBSTONE PILEDRIVER",
    "HEADBUTT",
    "ATOMIC DROP",
    "PILEDRIVER",
    "EYE RAKE",
    "CHOKEHOLD",
})

PACK01_BASICS_MOVES: frozenset[str] = frozenset({
    "SNAPMARE",
    "ARM DRAG",
    "HIP TOSS",
})

PACK02_RUNNING_MOVES: frozenset[str] = frozenset({
    "RUNNING BULLDOG",
    "LOU THESZ PRESS",
})

PACK03_GRAPPLE_MOVES: frozenset[str] = frozenset({
    "SCOOP POWERSLAM",
    "SIDEWALK SLAM",
    "SAMOAN DROP",
    "SNAP SUPLEX",
    "ATOMIC DROP",
})

PACK04_REAR_MOVES: frozenset[str] = frozenset({
    "GERMAN SUPLEX",
    "BELLY-TO-BELLY SUPLEX",
    "BACK DROP",
    "RUSSIAN LEG SWEEP",
    "FULL NELSON SLAM",
})

PACK05_GROUND_MOVES: frozenset[str] = frozenset({
    "LEG DROP",
    "FIST DROP",
})

PACK05_MIDMATCH_SUBMISSIONS: frozenset[str] = frozenset({
    "BOSTON CRAB",
    "CAMEL CLUTCH",
    "ABDOMINAL STRETCH",
})

PACK06_AERIAL_MOVES: frozenset[str] = frozenset({
    "CORNER 10-PUNCH",
    "STINGER SPLASH",
    "SUPERPLEX",
    "FLYING CROSSBODY",
    "FROG SPLASH",
})

PACK07_HEEL_TAG_MOVES: frozenset[str] = frozenset({
    "LOW BLOW",
    "EYE RAKE",
    "HAIR-PULL MAT SLAM",
    "DOUBLE CLOTHESLINE",
    "HART ATTACK",
})

PACK08_FINISHER_MOVES: frozenset[str] = frozenset({
    "CHOKESLAM",
    "TOMBSTONE PILEDRIVER",
    "STONE COLD STUNNER",
    "SWEET CHIN MUSIC",
    "DIAMOND CUTTER",
})

FRONT_GRAPPLE_CORE_MOVES: frozenset[str] = frozenset({
    "BODY SLAM",
    "BACKBREAKER",
    "DDT",
    "IRISH WHIP",
})

FRONT_GRAPPLE_MEDIUM_MOVES: frozenset[str] = frozenset({
    "VERTICAL SUPLEX",
    "PILEDRIVER",
    "HEADBUTT",
    "IRISH WHIP",
})

FRONT_GRAPPLE_HIGH_MOVES: frozenset[str] = frozenset({
    "POWERBOMB",
    "SPINEBUSTER",
    "SWINGING NECKBREAKER",
    "IRISH WHIP",
})

FRONT_GRAPPLE_CRITICAL_MOVES: frozenset[str] = frozenset({
    "RAZOR'S EDGE",
    "SPEAR",
    "F5",
    "IRISH WHIP",
})

MOVE_DEFS = {
    # -------------------------------------------------------------------------
    #  STEP-1 FRONT GRAPPLE CORE MOVES (60 Hz Tick-Authored Paired Specs!)
    #  A = BODY SLAM (54t) | B = BACKBREAKER (65t) | X = DDT (67t) | Y = IRISH WHIP (26t)
    # -------------------------------------------------------------------------
    # A — Scoop Body Slam (54 ticks / 900 ms, impact tick 34; attacker stays standing, defender supine)
    "BODY SLAM": {
        "dur": 54.0 / 60.0, "dmg": 3.4, "impact_t": 34.0 / 54.0, "attacker_falls": False,
        "end_atk_dx": -24.0, "end_vic_dx": 62.0, "kind": "bodyslam", "tier": "neutral",
        "rr_action": "0x0B8/0x0BA", "tick_spec": True,
    },
    # B — Pendulum / Knee Backbreaker (65 ticks / 1,083 ms, knee impact tick 34, mat landing tick 49)
    "BACKBREAKER": {
        "dur": 65.0 / 60.0, "dmg": 4.0, "impact_t": 34.0 / 65.0, "attacker_falls": False,
        "end_atk_dx": -24.0, "end_vic_dx": 64.0, "kind": "backbreaker", "tier": "neutral",
        "tick_spec": True,
    },
    # X — Classic Front Facelock DDT (67 ticks / 1,117 ms, impact tick 31, grounded attacker recovery 34..66)
    "DDT": {
        "dur": 67.0 / 60.0, "dmg": 4.4, "impact_t": 31.0 / 67.0, "attacker_falls": False,
        "end_atk_dx": -52.0, "end_vic_dx": 56.0, "kind": "ddt", "tier": "neutral",
        "tick_spec": True,
    },
    # -------------------------------------------------------------------------
    #  STEP-2 MEDIUM-DAMAGE FRONT GRAPPLE MOVES (60 Hz Tick-Authored Paired Specs!)
    #  A = VERTICAL SUPLEX (66t) | B = PILEDRIVER (72t) | X = HEADBUTT (30t) | Y = IRISH WHIP (26t)
    # -------------------------------------------------------------------------
    "VERTICAL SUPLEX": {
        "dur": 66.0 / 60.0, "dmg": 4.0, "impact_t": 34.0 / 66.0, "attacker_falls": False,
        "end_atk_dx": 12.0, "end_vic_dx": -102.0, "kind": "vertical_suplex", "tier": "neutral",
        "rr_action": "0x0B4/0x0B6", "tick_spec": True,
    },
    # -------------------------------------------------------------------------
    #  STEP-3 HIGH-DAMAGE FRONT GRAPPLE MOVES (60 Hz Tick-Authored Paired Specs!)
    #  A = POWERBOMB (78t) | B = SPINEBUSTER (66t) | X = SWINGING NECKBREAKER (60t) | Y = IRISH WHIP (26t)
    # -------------------------------------------------------------------------
    "POWERBOMB": {
        "dur": 78.0 / 60.0, "dmg": 6.6, "impact_t": 48.0 / 78.0, "attacker_falls": False,
        "end_atk_dx": -30.0, "end_vic_dx": 88.0, "kind": "standing_powerbomb", "tier": "heavy",
        "tick_spec": True,
    },
    "SPINEBUSTER": {
        "dur": 66.0 / 60.0, "dmg": 6.0, "impact_t": 39.0 / 66.0, "attacker_falls": False,
        "end_atk_dx": -22.0, "end_vic_dx": 86.0, "kind": "rotating_spinebuster", "tier": "heavy",
        "tick_spec": True,
    },
    "SWINGING NECKBREAKER": {
        "dur": 60.0 / 60.0, "dmg": 5.6, "impact_t": 32.0 / 60.0, "attacker_falls": False,
        "end_atk_dx": -46.0, "end_vic_dx": 66.0, "kind": "swinging_neckbreaker", "tier": "heavy",
        "tick_spec": True,
    },
    # -------------------------------------------------------------------------
    #  STEP-4 CRITICAL-DAMAGE UNIVERSAL FINISHERS (60 Hz Tick-Authored Paired Specs!)
    #  A = RAZOR'S EDGE (96t/67) | B = SPEAR (60t/32) | X = F5 (90t/62, prone) | Y = IRISH WHIP (26t)
    # -------------------------------------------------------------------------
    "RAZOR'S EDGE": {
        "dur": 96.0 / 60.0, "dmg": 8.4, "impact_t": 67.0 / 96.0, "attacker_falls": False,
        "end_atk_dx": -30.0, "end_vic_dx": 90.0, "kind": "razors_edge", "tier": "critical",
        "tick_spec": True,
    },
    "SPEAR": {
        "dur": 60.0 / 60.0, "dmg": 7.6, "impact_t": 32.0 / 60.0, "attacker_falls": False,
        "end_atk_dx": 8.0, "end_vic_dx": 88.0, "kind": "spear", "tier": "critical",
        "tick_spec": True,
    },
    "F5": {
        "dur": 90.0 / 60.0, "dmg": 8.0, "impact_t": 62.0 / 90.0, "attacker_falls": False,
        "victim_prone": True,
        "end_atk_dx": -28.0, "end_vic_dx": 92.0, "kind": "f5_facebuster", "tier": "critical",
        "tick_spec": True,
    },
    # -------------------------------------------------------------------------
    #  LEGACY / STEP-2 ASSIGNABLE WRESTLER & DAMAGE-TIER MOVE LIBRARY
    # -------------------------------------------------------------------------
    # Grapple B+C / Y (0x0B4/0x0B6, 7f x 11 = 77f): Vertical hoist + bridging suplex; attacker gets up
    "SUPLEX": {
        "dur": 0.88, "dmg": 4.0, "impact_t": 0.74, "attacker_falls": True,
        "end_atk_dx": 28.0, "end_vic_dx": -74.0, "kind": "suplex", "tier": "neutral",
        "rr_action": "0x0B4/0x0B6",
    },
    # Counter / Rear Grapple (0x0C4/0x0C6 -> Pack 04 60 Hz v2 Upgrade: 52 ticks, impact t=32, bounce t=36)
    "BACK DROP": {
        "dur": 52.0 / 60.0, "dmg": 3.6, "impact_t": 32.0 / 52.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": -82.0, "kind": "backdrop", "tier": "neutral",
        "rr_action": "0x0C4/0x0C6", "tick_spec": True,
    },
    # Pack 04 — Rear Waistlock & Technical Suplexes (60 Hz Tick-Authored Paired Specs!)
    # German Suplex (62 ticks / 1,033 ms, impact t=28, bounce t=33; germ_bridge vs germ_release branching)
    "GERMAN SUPLEX": {
        "dur": 62.0 / 60.0, "dmg": 5.0, "impact_t": 28.0 / 62.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": -92.0, "kind": "german_suplex", "tier": "heavy",
        "tick_spec": True, "power_scale": 0.55, "speed_scale": 0.45,
    },
    # Belly-to-Belly Suplex (56 ticks / 933 ms, impact t=32, bounce t=36; NEVER bare "BELLY-TO-BELLY"!)
    "BELLY-TO-BELLY SUPLEX": {
        "dur": 56.0 / 60.0, "dmg": 4.7, "impact_t": 32.0 / 56.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": -98.0, "kind": "belly_to_belly_suplex", "tier": "neutral",
        "tick_spec": True,
    },
    # Russian Leg Sweep (48 ticks / 800 ms, impact t=24, bounce t=30; head + legs wear technical setup)
    "RUSSIAN LEG SWEEP": {
        "dur": 48.0 / 60.0, "dmg": 4.0, "impact_t": 24.0 / 48.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": -36.0, "kind": "russian_leg_sweep", "tier": "neutral",
        "tick_spec": True, "speed_scale": 0.60, "power_scale": 0.40,
    },
    # Full Nelson Slam (60 ticks / 1,000 ms, impact t=38, bounce t=42; dominant upright standing finish)
    "FULL NELSON SLAM": {
        "dur": 60.0 / 60.0, "dmg": 5.6, "impact_t": 38.0 / 60.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": 76.0, "kind": "full_nelson_slam", "tier": "heavy",
        "tick_spec": True,
    },
    # Pack 06 — Corner Turnbuckle & Top-Rope High-Flying (60 Hz Tick-Authored Paired Specs!)
    # Corner 10-Punch Mount (86 ticks / 1,433 ms, 5 arcade punch beats t=18/28/38/48/58 -> 5.0 dmg, +16 mom!)
    "CORNER 10-PUNCH": {
        "dur": 86.0 / 60.0, "dmg": 1.0, "impact_t": 18.0 / 86.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": 14.0, "kind": "corner_10_punch", "tier": "neutral",
        "tick_spec": True, "speed_scale": 0.50, "power_scale": 0.50,
    },
    # Stinger Splash / Corner Avalanche (48 ticks / 800 ms, impact t=22, bounce t=42)
    "STINGER SPLASH": {
        "dur": 48.0 / 60.0, "dmg": 5.2, "impact_t": 22.0 / 48.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": 24.0, "kind": "stinger_splash", "tier": "heavy",
        "tick_spec": True,
    },
    # Superplex (96 ticks / 1,600 ms, sky-high z=132, mega crash t=68, bounce t=74; triggers Instant Replay!)
    "SUPERPLEX": {
        "dur": 96.0 / 60.0, "dmg": 7.2, "impact_t": 68.0 / 96.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": -70.0, "kind": "superplex", "tier": "heavy",
        "tick_spec": True, "power_scale": 0.50, "speed_scale": 0.50,
    },
    # Flying Crossbody (44 ticks / 733 ms, impact t=25, bounce t=34; pin-ready top-rope press!)
    "FLYING CROSSBODY": {
        "dur": 44.0 / 60.0, "dmg": 4.8, "impact_t": 25.0 / 44.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": 86.0, "kind": "flying_crossbody", "tier": "neutral",
        "tick_spec": True, "speed_scale": 0.60, "power_scale": 0.40,
    },
    # Frog Splash / Five-Star Diving Splash (50 ticks / 833 ms, peak z=134, impact t=32, bounce t=36)
    "FROG SPLASH": {
        "dur": 50.0 / 60.0, "dmg": 6.4, "impact_t": 32.0 / 50.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": 76.0, "kind": "frog_splash", "tier": "heavy",
        "tick_spec": True, "speed_scale": 0.55, "power_scale": 0.45,
    },
    # Pack 01 — Bread-and-Butter Basics (60 Hz Tick-Authored Paired Specs!)
    # Snapmare (42 ticks / 700 ms, impact tick 23; short stun fast ground setup)
    "SNAPMARE": {
        "dur": 42.0 / 60.0, "dmg": 3.0, "impact_t": 23.0 / 42.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": 58.0, "kind": "snapmare", "tier": "neutral",
        "tick_spec": True, "short_stun": True,
    },
    # Arm Drag (44 ticks / 733 ms, impact tick 24; agile high-momentum tumble counter/grapple)
    "ARM DRAG": {
        "dur": 44.0 / 60.0, "dmg": 3.2, "impact_t": 24.0 / 44.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": 86.0, "kind": "armdrag", "tier": "neutral",
        "tick_spec": True,
    },
    # Counter / Grapple (0x0C0/0x0C2 -> Pack 01 60 Hz v2 Upgrade: 46 ticks / 767 ms, impact tick 28, bounce tick 32)
    "HIP TOSS": {
        "dur": 46.0 / 60.0, "dmg": 3.5, "impact_t": 28.0 / 46.0, "attacker_falls": False,
        "end_atk_dx": 24.0, "end_vic_dx": -86.0, "kind": "hiptoss", "tier": "neutral",
        "rr_action": "0x0C0/0x0C2", "tick_spec": True,
    },
    # Pack 02 — Running, Rebound & Counter Attacks (60 Hz Tick-Authored Paired Specs!)
    # Running Bulldog (52 ticks / 867 ms, faceplant impact tick 30, bounce 34; defender lands PRONE!)
    "RUNNING BULLDOG": {
        "dur": 52.0 / 60.0, "dmg": 5.4, "impact_t": 30.0 / 52.0, "attacker_falls": False,
        "victim_prone": True,
        "end_atk_dx": 0.0, "end_vic_dx": 54.0, "kind": "running_bulldog", "tier": "neutral",
        "tick_spec": True, "speed_scale": 0.55, "power_scale": 0.45,
    },
    # Lou Thesz Press & Mounted Punches (74 ticks / 1,233 ms, slam tick 12 + 3 mounted punches t=18/28/38 -> 6.3 total!)
    "LOU THESZ PRESS": {
        "dur": 74.0 / 60.0, "dmg": 1.8, "impact_t": 12.0 / 74.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": 36.0, "kind": "lou_thesz_press", "tier": "neutral",
        "tick_spec": True, "comeback_callout": True,
    },
    # Pack 03 — Core Classic Grapples & Slams (60 Hz Tick-Authored Paired Specs!)
    # Scoop Powerslam (58 ticks / 967 ms, impact tick 34; NEVER bare "POWERSLAM"!)
    "SCOOP POWERSLAM": {
        "dur": 58.0 / 60.0, "dmg": 4.8, "impact_t": 34.0 / 58.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": 52.0, "kind": "scoop_powerslam", "tier": "heavy",
        "tick_spec": True,
    },
    # Sidewalk Slam (56 ticks / 933 ms, impact tick 34, secondary bounce tick 38)
    "SIDEWALK SLAM": {
        "dur": 56.0 / 60.0, "dmg": 4.5, "impact_t": 34.0 / 56.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": 36.0, "kind": "sidewalk_slam", "tier": "neutral",
        "tick_spec": True,
    },
    # Samoan Drop (64 ticks / 1,067 ms, impact tick 38, secondary bounce tick 42)
    "SAMOAN DROP": {
        "dur": 64.0 / 60.0, "dmg": 5.2, "impact_t": 38.0 / 64.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": -34.0, "kind": "samoan_drop", "tier": "heavy",
        "tick_spec": True,
    },
    # Snap Suplex (48 ticks / 800 ms, impact tick 22; shortened 7-tick reversal window!)
    "SNAP SUPLEX": {
        "dur": 48.0 / 60.0, "dmg": 4.2, "impact_t": 22.0 / 48.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": -46.0, "kind": "snap_suplex", "tier": "neutral",
        "tick_spec": True, "speed_scale": 0.55, "power_scale": 0.45,
    },
    # Medium-Tier X / provisional C (30 ticks / 500 ms, contact tick 11): Non-knockdown snapping headbutt stagger
    "HEADBUTT": {
        "dur": 30.0 / 60.0, "dmg": 3.2, "impact_t": 11.0 / 30.0, "attacker_falls": False,
        "victim_knockdown": False, "victim_end_state": "hit",
        "end_atk_dx": -28.0, "end_vic_dx": 74.0, "kind": "headbutt", "tier": "neutral",
        "rr_action": "0x0B0/0x0B2", "tick_spec": True,
    },
    # Grapple X / Rear B (0x0D4/0x0D6 -> Pack 03 60 Hz v2 Upgrade: 54 ticks, knee spike t=30 -> DIZZY!)
    "ATOMIC DROP": {
        "dur": 54.0 / 60.0, "dmg": 4.4, "impact_t": 30.0 / 54.0, "attacker_falls": False,
        "victim_knockdown": False, "victim_end_state": "dizzy",
        "end_atk_dx": 0.0, "end_vic_dx": 48.0, "kind": "atomic_drop", "tier": "heavy",
        "rr_action": "0x0D4/0x0D6", "tick_spec": True, "speed_scale": 0.40, "power_scale": 0.60,
    },
    # Medium-Tier B (72 ticks / 1,200 ms, seated impact tick 36, rollover mat tick 49): Classic front-facing seated piledriver
    "PILEDRIVER": {
        "dur": 72.0 / 60.0, "dmg": 5.4, "impact_t": 36.0 / 72.0, "attacker_falls": False,
        "end_atk_dx": -40.0, "end_vic_dx": 64.0, "kind": "piledriver", "tier": "heavy",
        "rr_action": "0x0D8/0x0DA", "tick_spec": True,
    },
    # Standing/Grapple Foul X (0x0CC/0x0CE -> Pack 07 60 Hz v2 Upgrade: 36 ticks, swipe t=17 -> standing "hit"!)
    "EYE RAKE": {
        "dur": 36.0 / 60.0, "dmg": 2.8, "impact_t": 17.0 / 36.0, "attacker_falls": False,
        "victim_knockdown": False, "victim_end_state": "hit", "is_foul": True,
        "end_atk_dx": 0.0, "end_vic_dx": 38.0, "kind": "eye_rake", "tier": "neutral",
        "rr_action": "0x0CC/0x0CE", "tick_spec": True, "speed_scale": 1.0, "power_scale": 0.0,
    },
    # Pack 07 — Heel Dirty Tactics & Tag Team Double Teams (60 Hz Tick-Authored Paired Specs!)
    # Low Blow (34 ticks / 567 ms, impact t=16, is_foul=True -> Ref 2-strike DQ + dirty_heel bonus!)
    "LOW BLOW": {
        "dur": 34.0 / 60.0, "dmg": 4.2, "impact_t": 16.0 / 34.0, "attacker_falls": False,
        "is_foul": True,
        "end_atk_dx": 0.0, "end_vic_dx": 24.0, "kind": "low_blow", "tier": "neutral",
        "tick_spec": True,
    },
    # Back Rake & Hair-Pull Mat Slam (44 ticks / 733 ms, impact t=22, bounce t=28)
    "HAIR-PULL MAT SLAM": {
        "dur": 44.0 / 60.0, "dmg": 3.8, "impact_t": 22.0 / 44.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": -44.0, "kind": "hair_pull_mat_slam", "tier": "neutral",
        "tick_spec": True, "power_scale": 0.55, "speed_scale": 0.45,
    },
    # Double Clothesline (46 ticks / 767 ms, impact t=22, bounce t=28; 3-actor Tag Corner Double-Team!)
    "DOUBLE CLOTHESLINE": {
        "dur": 46.0 / 60.0, "dmg": 5.8, "impact_t": 22.0 / 46.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": 84.0, "kind": "double_clothesline", "tier": "heavy",
        "tick_spec": True,
    },
    # Hart Attack / Doomsday Clothesline (74 ticks / 1,233 ms, impact t=42, bounce t=49; 3-actor Tag Finisher!)
    "HART ATTACK": {
        "dur": 74.0 / 60.0, "dmg": 8.2, "impact_t": 42.0 / 74.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": -22.0, "kind": "hart_attack", "tier": "heavy",
        "tick_spec": True,
    },
    # Pack 08 — Flagship Finishers & PPV Spectacles (60 Hz Tick-Authored Paired Specs!)
    # Chokeslam (76 ticks / 1,267 ms, peak z=112, impact t=46, bounce t=50; giant powerhouse showcase!)
    "CHOKESLAM": {
        "dur": 76.0 / 60.0, "dmg": 8.6, "impact_t": 46.0 / 76.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": 42.0, "kind": "chokeslam", "tier": "critical",
        "stamina": 8.5, "limb_wear": {"torso": 11.0, "head": 6.0},
        "finisher_stun": 7.0, "mat_bounce": 148.0, "replay_label": "MONSTER CHOKESLAM!!",
        "tick_spec": True,
    },
    # Tombstone Piledriver (84 ticks / 1,400 ms, impact t=46, bounce t=52; distinct from 72t seated PILEDRIVER!)
    "TOMBSTONE PILEDRIVER": {
        "dur": 84.0 / 60.0, "dmg": 9.2, "impact_t": 46.0 / 84.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": 26.0, "kind": "tombstone_piledriver", "tier": "critical",
        "stamina": 9.0, "limb_wear": {"head": 14.0},
        "finisher_stun": 8.5, "mat_bounce": 145.0, "replay_label": "TOMBSTONE PILEDRIVER!!",
        "tick_spec": True,
    },
    # Standing/Grapple Foul Z (0x0D0/0x0D2, 6f x 12 = 72f -> nxt=0x150 Dizzy): Two-hand standing choke
    "CHOKEHOLD": {
        "dur": 0.76, "dmg": 3.8, "impact_t": 0.76, "attacker_falls": False,
        "victim_knockdown": False, "victim_end_state": "dizzy", "is_foul": True,
        "end_atk_dx": -18.0, "end_vic_dx": 46.0, "kind": "chokehold", "tier": "heavy",
        "rr_action": "0x0D0/0x0D2",
    },

    # -------------------------------------------------------------------------
    #  SIGNATURE FINISHERS — DIRECT RR MIRRORS + RR-STYLE ADAPTED FINISHERS
    # -------------------------------------------------------------------------
    # Direct Genesis RR Finisher: Hulk Hogan (0x170, 6f x 10, oy=-52) -> Batch 1 AAA 4-beat Atomic Leg Drop
    "ATOMIC LEG DROP": {
        "dur": 1.95, "dmg": 10.2, "impact_t": 0.72, "attacker_falls": False,
        "end_atk_dx": 10.0, "end_vic_dx": 38.0, "kind": "leg_drop", "tier": "finisher",
        "replay_label": "FINISHER: ATOMIC LEG DROP!!",
        "rr_action": "0x170",
    },
    # Direct Genesis RR Finisher: Razor Ramon / Scott Hall (0x16E/0x15A, 7f x 26, oy=-59)
    "OUTSIDER'S EDGE": {
        "dur": 0.96, "dmg": 10.2, "impact_t": 0.78, "attacker_falls": False,
        "end_atk_dx": -16.0, "end_vic_dx": 84.0, "kind": "crucifix_bomb", "tier": "finisher",
        "rr_action": "0x16E/0x15A",
    },
    # Direct Genesis RR Finisher: Randy Savage (0x166/0x152, 6f x 19, oy=-68) -> Batch 2 AAA 4-beat Macho Elbow Drop
    "MACHO ELBOW DROP": {
        "dur": 2.05, "dmg": 10.4, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": 14.0, "end_vic_dx": 34.0, "kind": "elbow_drop", "tier": "finisher",
        "replay_label": "FINISHER: MACHO ELBOW DROP!!",
        "rr_action": "0x166/0x152",
    },
    # Batch 2 AAA 4-beat Gorilla Press + Ultimate Running Splash
    "GORILLA PRESS": {
        "dur": 2.15, "dmg": 10.6, "impact_t": 0.76, "attacker_falls": False,
        "end_atk_dx": -24.0, "end_vic_dx": 72.0, "kind": "gorilla_press", "tier": "finisher",
        "replay_label": "FINISHER: GORILLA PRESS & SPLASH!!",
    },
    "SCORPION DEATH DROP": {
        "dur": 1.80, "dmg": 10.2, "impact_t": 0.72, "attacker_falls": False,
        "end_atk_dx": -32.0, "end_vic_dx": 46.0, "kind": "reverse_ddt", "tier": "finisher",
        "replay_label": "FINISHER: SCORPION DEATH DROP!!",
    },
    "JACKKNIFE POWERBOMB": {
        "dur": 1.85, "dmg": 11.0, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": -24.0, "end_vic_dx": 74.0, "kind": "powerbomb", "tier": "finisher",
        "replay_label": "FINISHER: JACKKNIFE POWERBOMB!!",
    },
    "SWEET CHIN MUSIC": {
        "dur": 58.0 / 60.0, "dmg": 9.5, "impact_t": 28.0 / 58.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": 96.0, "kind": "superkick", "tier": "finisher",
        "stamina": 8.5, "limb_wear": {"head": 13.5}, "finisher_stun": 8.0,
        "mat_bounce": 132.0, "replay_label": "FINISHER: SWEET CHIN MUSIC!!",
        "tick_spec": True,
    },
    "STONE COLD STUNNER": {
        "dur": 64.0 / 60.0, "dmg": 10.5, "primary_dmg": 9.5, "impact_t": 34.0 / 64.0, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": -64.0, "kind": "stunner", "tier": "finisher",
        "stamina": 9.5, "limb_wear": {"head": 13.0}, "finisher_stun": 8.5,
        "mat_bounce": 140.0, "replay_label": "FINISHER: STONE COLD STUNNER!!",
        "tick_spec": True,
    },
    "ROCK BOTTOM": {
        "dur": 0.74, "dmg": 10.2, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": 14.0, "end_vic_dx": 60.0, "kind": "rock_bottom", "tier": "finisher",
    },
    "DIAMOND CUTTER": {
        "dur": 54.0 / 60.0, "dmg": 10.0, "impact_t": 32.0 / 54.0, "attacker_falls": False,
        "victim_prone": True,
        "end_atk_dx": 0.0, "end_vic_dx": 48.0, "kind": "cutter", "tier": "finisher",
        "stamina": 9.0, "limb_wear": {"head": 13.0}, "finisher_stun": 8.0,
        "mat_bounce": 142.0, "replay_label": "FINISHER: DIAMOND CUTTER!!",
        "tick_spec": True,
    },
    "SCISSOR KICK": {
        "dur": 0.68, "dmg": 9.5, "impact_t": 0.66, "attacker_falls": False,
        "end_atk_dx": -12.0, "end_vic_dx": 68.0, "kind": "scissor_kick", "tier": "finisher",
    },
    "EARTHQUAKE SPLASH": {
        "dur": 2.15, "dmg": 11.2, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": 14.0, "end_vic_dx": 34.0, "kind": "splash", "tier": "finisher",
        "replay_label": "FINISHER: EARTHQUAKE SPLASH!!",
    },
    "BANZAI DROP": {
        "dur": 0.92, "dmg": 11.5, "impact_t": 0.72, "attacker_falls": False,
        "end_atk_dx": 14.0, "end_vic_dx": 32.0, "kind": "banzai_drop", "tier": "finisher",
    },
    "SYCHO POWERBOMB": {
        "dur": 1.90, "dmg": 11.0, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": 6.0, "end_vic_dx": 72.0, "kind": "sycho_powerbomb", "tier": "finisher",
        "replay_label": "FINISHER: SYCHO POWERBOMB!!",
    },
    "ATTITUDE ADJUSTMENT": {
        "dur": 0.86, "dmg": 10.2, "impact_t": 0.78, "attacker_falls": False,
        "end_atk_dx": -22.0, "end_vic_dx": 68.0, "kind": "firemans_carry", "tier": "finisher",
    },
    "SNAKE DDT": {
        "dur": 1.65, "dmg": 10.6, "impact_t": 0.72, "attacker_falls": False,
        "end_atk_dx": -44.0, "end_vic_dx": 62.0, "kind": "snake_ddt", "tier": "finisher",
        "replay_label": "FINISHER: SNAKE DDT!!",
    },
    "PERFECT-PLEX": {
        "dur": 1.75, "dmg": 10.4, "impact_t": 0.74, "attacker_falls": True,
        "end_atk_dx": 28.0, "end_vic_dx": -68.0, "kind": "perfect_plex", "tier": "finisher",
        "replay_label": "FINISHER: PERFECT-PLEX!!",
    },
    "RUDE AWAKENING": {
        "dur": 1.80, "dmg": 10.2, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": -30.0, "end_vic_dx": 50.0, "kind": "rude_awakening", "tier": "finisher",
        "replay_label": "FINISHER: RUDE AWAKENING!!",
    },
    "ISABEL'S EDGE": {
        "dur": 0.78, "dmg": 10.2, "impact_t": 0.62, "attacker_falls": False,
        "end_atk_dx": -14.0, "end_vic_dx": 94.0, "kind": "knockout_uppercut", "tier": "finisher",
    },
    # Expanded 23-Legend Roster Signature Finishers
    "SHAKE RATTLE & ROLL": {
        "dur": 1.80, "dmg": 10.2, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": -30.0, "end_vic_dx": 50.0, "kind": "rude_awakening", "tier": "finisher",
        "replay_label": "FINISHER: SHAKE RATTLE & ROLL!!",
    },
    "THE STROKE": {
        "dur": 0.74, "dmg": 9.8, "impact_t": 0.72, "attacker_falls": True,
        "end_atk_dx": -32.0, "end_vic_dx": 46.0, "kind": "reverse_ddt", "tier": "finisher",
    },
    "THE WRITE-OFF": {
        "dur": 1.65, "dmg": 10.2, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": -12.0, "end_vic_dx": 68.0, "kind": "cutter", "tier": "finisher",
        "replay_label": "FINISHER: THE WRITE-OFF!!",
    },
    "X-FACTOR": {
        "dur": 0.78, "dmg": 9.8, "impact_t": 0.68, "attacker_falls": False,
        "end_atk_dx": -18.0, "end_vic_dx": 58.0, "kind": "stunner", "tier": "finisher",
    },
    "ANVIL FLATTENER": {
        "dur": 1.80, "dmg": 10.6, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": 14.0, "end_vic_dx": 60.0, "kind": "rock_bottom", "tier": "finisher",
        "replay_label": "FINISHER: ANVIL FLATTENER!!",
    },
    "SHATTERED DREAMS": {
        "dur": 0.78, "dmg": 10.0, "impact_t": 0.68, "attacker_falls": False,
        "end_atk_dx": -14.0, "end_vic_dx": 82.0, "kind": "rude_awakening", "tier": "finisher",
    },
    "BOSS MAN SLAM": {
        "dur": 1.65, "dmg": 10.4, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": 14.0, "end_vic_dx": 62.0, "kind": "rock_bottom", "tier": "finisher",
        "replay_label": "FINISHER: BOSS MAN SLAM!!",
    },
    "VOODOO SHOULDERBREAKER": {
        "dur": 0.88, "dmg": 10.2, "impact_t": 0.78, "attacker_falls": False,
        "end_atk_dx": -20.0, "end_vic_dx": 68.0, "kind": "gorilla_press", "tier": "finisher",
    },
    "HOLLYWOOD LEG DROP": {
        "dur": 0.80, "dmg": 9.8, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": 10.0, "end_vic_dx": 38.0, "kind": "leg_drop", "tier": "finisher",
    },
    "GO TO SLEEP": {
        "dur": 0.84, "dmg": 10.4, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": -18.0, "end_vic_dx": 74.0, "kind": "firemans_carry", "tier": "finisher",
    },
    "WHOOPIE CUSHION": {
        "dur": 0.88, "dmg": 10.0, "impact_t": 0.72, "attacker_falls": False,
        "end_atk_dx": 14.0, "end_vic_dx": 34.0, "kind": "splash", "tier": "finisher",
    },
    "RUNNING POWERSLAM": {
        "dur": 1.90, "dmg": 10.6, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": -18.0, "end_vic_dx": 68.0, "kind": "gorilla_press", "tier": "finisher",
        "replay_label": "FINISHER: RUNNING POWERSLAM!!",
    },
    "JACKHAMMER": {
        "dur": 0.90, "dmg": 11.0, "impact_t": 0.78, "attacker_falls": True,
        "end_atk_dx": 22.0, "end_vic_dx": -64.0, "kind": "perfect_plex", "tier": "finisher",
    },
    "PEDIGREE": {
        "dur": 0.86, "dmg": 10.8, "impact_t": 0.74, "attacker_falls": True,
        "end_atk_dx": -26.0, "end_vic_dx": 62.0, "kind": "snake_ddt", "tier": "finisher",
    },
    "GIANT ELBOW DROP": {
        "dur": 0.92, "dmg": 11.4, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": 14.0, "end_vic_dx": 34.0, "kind": "splash", "tier": "finisher",
    },
    # Complete 36-Legend 3D Roster Signature Finishers (Batches 3–12)
    "VADER BOMB": {
        "dur": 2.10, "dmg": 11.0, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": 14.0, "end_vic_dx": 34.0, "kind": "splash", "tier": "finisher",
        "replay_label": "FINISHER: IT'S VADER TIME — VADER BOMB!!",
    },
    "GREETINGS FROM ASBURY PARK": {
        "dur": 1.95, "dmg": 11.0, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": 0.0, "end_vic_dx": 34.0, "kind": "piledriver", "tier": "finisher",
        "replay_label": "FINISHER: GREETINGS FROM ASBURY PARK!!",
    },
    "AVALANCHE SPLASH": {
        "dur": 2.05, "dmg": 11.0, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": 14.0, "end_vic_dx": 36.0, "kind": "splash", "tier": "finisher",
        "replay_label": "FINISHER: FIVE-COUNT AVALANCHE SPLASH!!",
    },
    "SHOCK STICK SLAM": {
        "dur": 1.80, "dmg": 10.4, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": 10.0, "end_vic_dx": 42.0, "kind": "chokeslam", "tier": "finisher",
        "replay_label": "FINISHER: SHOCK STICK SLAM!!",
    },
    "DOOMSDAY DEVICE": {
        "dur": 1.95, "dmg": 10.8, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": 16.0, "end_vic_dx": 64.0, "kind": "superkick", "tier": "finisher",
        "replay_label": "FINISHER: DOOMSDAY DEVICE!!",
    },
    "LOD POWERSLAM": {
        "dur": 1.80, "dmg": 10.6, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": 10.0, "end_vic_dx": 48.0, "kind": "gorilla_press", "tier": "finisher",
        "replay_label": "FINISHER: LOD POWERSLAM!!",
    },
    "DEMOLITION DECAPITATION": {
        "dur": 1.95, "dmg": 10.6, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": 14.0, "end_vic_dx": 36.0, "kind": "elbow_drop", "tier": "finisher",
        "replay_label": "FINISHER: DEMOLITION DECAPITATION!!",
    },
    "SMASH POWERSLAM": {
        "dur": 1.75, "dmg": 10.5, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": 10.0, "end_vic_dx": 44.0, "kind": "rock_bottom", "tier": "finisher",
        "replay_label": "FINISHER: SMASH POWERSLAM!!",
    },
    "THREE-POINT STANCE": {
        "dur": 1.80, "dmg": 10.4, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": 16.0, "end_vic_dx": 64.0, "kind": "superkick", "tier": "finisher",
        "replay_label": "FINISHER: THREE-POINT STANCE!!",
    },
    "ROCKER DROPPER": {
        "dur": 1.60, "dmg": 10.2, "impact_t": 0.74, "attacker_falls": False,
        "victim_prone": True,
        "end_atk_dx": 10.0, "end_vic_dx": 42.0, "kind": "leg_drop", "tier": "finisher",
        "replay_label": "FINISHER: ROCKER DROPPER!!",
    },
    "ROMAN POWERBOMB": {
        "dur": 1.95, "dmg": 11.0, "impact_t": 0.74, "attacker_falls": False,
        "end_atk_dx": 6.0, "end_vic_dx": 48.0, "kind": "powerbomb", "tier": "finisher",
        "replay_label": "FINISHER: ROMAN POWERBOMB!!",
    },
}


def resolve_grapple_move(
    btn: str,
    stick_x: float = 0.0,
    stick_y: float = 0.0,
    *,
    wrestler_id: str | None = None,
    target_damage: float = 0.0,
    roster_entry: dict | None = None,
    stance: str = "front",
    use_signature_loadout: bool = False,
) -> str:
    """Resolve standing front-grapple or rear-waistlock button (A/B/X/Y) via 4-tier & per-legend loadouts."""
    from grapple_moves_v2 import resolve_front_grapple_move, resolve_rear_grapple_move
    if stance == "rear":
        return resolve_rear_grapple_move(
            btn,
            wrestler_id=wrestler_id,
            target_damage=target_damage,
            roster_entry=roster_entry,
        )
    if stance == "front" and btn in ("A", "B", "X") and wrestler_id and (abs(stick_x) >= 0.45 or abs(stick_y) >= 0.45):
        from movesets import resolve_directional_grapple, stick_to_direction
        gdir = stick_to_direction(stick_x, stick_y)
        dmv = resolve_directional_grapple(btn, gdir, wrestler_id)
        if dmv in MOVE_DEFS:
            return dmv
    return resolve_front_grapple_move(
        btn,
        wrestler_id=wrestler_id,
        target_damage=target_damage,
        roster_entry=roster_entry,
        use_signature_loadout=use_signature_loadout,
    )
