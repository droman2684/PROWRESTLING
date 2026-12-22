"""Gameplay feel profiles for the 3D game.

CLASSIC     - the default: brisk movement and a busy CPU, with strikes, throws, knockdowns and get-ups at
              about three quarters of full weight (WRC23; docs/DREAMCAST_BEST_PRACTICES.md).
METHODICAL  - the slower, deliberate Fire Pro style pace the 3D game was first built with.

A profile is a table of tuning constants by module. `apply()` writes them onto the modules; the
METHODICAL values are whatever the modules were loaded with, captured the first time a profile is
applied, so that profile stays exactly the original tuning. Code that reads these constants must
look them up on the module at call time (`sim_style.SIM3D_TIME_SCALE`), not bind them at import.

The choice is stored in game_settings.json ("feel3d"); FPSPW_FEEL overrides it (tests, launchers).
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

CLASSIC = "CLASSIC"
METHODICAL = "METHODICAL"
PROFILES = (CLASSIC, METHODICAL)
DEFAULT = CLASSIC
SETTINGS_KEY = "feel3d"
def _settings_path() -> Path:
    try:
        from app_paths import get_user_data_path
        return Path(get_user_data_path("game_settings.json"))
    except Exception:
        return Path(__file__).resolve().parents[1] / "game_settings.json"

# module -> {constant: value}. Anything not listed keeps the METHODICAL (module) value.
CLASSIC_TUNING: dict[str, dict[str, object]] = {
    "sim_style": {
        # Classic crosses its ring in ~2.8 s; the same crossing time on the square ring.
        "SIM3D_WALK_SPEED": 205.0,
        "SIM3D_TURN_RATE": math.radians(660.0),    # snappy yet human pivot (~0.27 s for 180 deg)
        "SIM3D_ACCEL_RATE": 26.0,                  # brisk athletic first step without instant snap
        "SIM3D_BRAKE_TAU": 0.058,                  # crisp ~0.12 s catch-step stop (not a 4-frame brick wall)
        "SIM3D_TIME_SCALE": 1.0,
        "SIM3D_DAMAGE_MULT": 0.50,                 # WRC23.3: 4-5.5 min matches at the slower, heavier pace
        "SIM3D_DOWN_MULT": 1.15,
        "SIM3D_DOWN_ADD": 0.75,                    # WRC23.3: about 1.2 s down when fresh, after the mash
        "SIM3D_GETUP_FRESH": 1.15,                 # WRC23.3: a big man gets up in stages, not in 0.5 s
        "SIM3D_GETUP_SPENT": 2.10,
        "SIM3D_HITSTUN_MULT": 1.0,
    },
    "prototype": {
        "HIT_KNOCKBACK": {"punch": 1.0, "kick": 1.6},
        "CPU_LOCKUP_GAP": (2.5, 5.0),
        "CIRCLE_TICKS": 40,                        # little circling: the 2D CPU comes straight at you
        "SUPLEX_SLOW": (),                         # no whole-game slow motion on the suplex
        # the lock-up (D2 "capped mash"): both sides are credited at most 6 pushes a second, so
        # mashing harder than that buys nothing; the CPU's push climbs toward that cap by level
        "MASH_HUMAN_MAX_HZ": 6.0,
        "MASH_PER_PRESS": 0.34,
        "MASH_GRACE": 0.12,
        "MASH_CPU_RATE": 8.0,                      # CPU vs CPU lock-ups resolve in about a second
        "MASH_TIMEOUT": 1.3,                       # then the man ahead wins it (dead even: a break)
        "FIN_BUTTON": True,
        "TAUNT_BUTTON": True,
        "GROUND_2D": True,                         # pull-up, knee / fist drops, wear-down holds
    },
    "match_manager": {
        "CPU_KICKOUT_DMG_WEIGHT": 0.50,            # WRC16.3: deeper late-match drama & 2.9 near-falls
    },
    "sim_grapple": {
        "THROW_TIME_SCALE": 0.68,                  # WRC23.2: throws carry weight
        "THROW_FULL_SHARE": 0.75,                  # slam lands at 1.05 s, suplex 1.4, piledriver 1.6
        # win the lock-up and the move happens: the dice roll only rarely blocks or reverses it
        "FLOOR": {"weak": 0.97, "medium": 0.90, "strong": 0.76, "finisher": 0.92},
    },
    "sim_ai": {
        "ACT1_SECONDS": 12.0,
        "ACT_GAP": {1: 0.80, 2: 0.62, 3: 0.50},    # classic CPU: 0.42-0.85 s between actions
    },
    "render3d.strike_library": {
        "TIME_SCALE": 0.95,                        # WRC23.1: jab 0.32 s, straight 0.41, hook 0.50, front kick 0.57
    },
}

_active: str | None = None
_originals: dict[str, dict[str, object]] = {}


def normalize(name) -> str:
    n = str(name or "").strip().upper()
    return n if n in PROFILES else DEFAULT


def saved() -> str:
    """The profile to use: FPSPW_FEEL, else game_settings.json, else the default."""
    env = os.environ.get("FPSPW_FEEL")
    if env:
        return normalize(env)
    try:
        return normalize(json.loads(_settings_path().read_text(encoding="utf-8")).get(SETTINGS_KEY))
    except Exception:
        return DEFAULT


def save(name: str) -> str:
    name = normalize(name)
    try:
        sp = _settings_path()
        data = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else {}
        data[SETTINGS_KEY] = name
        sp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass
    return name


def active() -> str:
    return _active or METHODICAL


def apply(name: str | None = None) -> str:
    """Write a profile's constants onto the modules. Takes effect for the next match started
    (wrestlers copy their movement profile when a match starts)."""
    global _active
    import importlib
    name = normalize(name) if name else saved()
    for mod_name, table in CLASSIC_TUNING.items():
        mod = importlib.import_module(mod_name)
        orig = _originals.setdefault(mod_name, {})
        for key, val in table.items():
            if key not in orig:
                orig[key] = getattr(mod, key)
            setattr(mod, key, val if name == CLASSIC else orig[key])
    _active = name
    return name
