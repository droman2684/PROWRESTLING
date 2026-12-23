"""WRC10.4: the audio mixer: music, effects, crowd and commentary volumes (plus the menu-music style).

Stored in game_settings.json beside the master volume and mute (audio3d), merged so other keys
survive. `apply(sfx)` hands the levels to a live sound bank; audio3d.music() and the voice player
read them too.
"""
from __future__ import annotations

import json

DEFAULTS = {
    "music_volume": 0.80,
    "effects_volume": 1.00,
    "crowd_volume": 1.00,
    "commentary_volume": 1.00,
    "music_style": "CLASSIC",        # CLASSIC = the WrestleFest pack; ORIGINAL = tools/bake_music.py
    "match_music": "",               # WRC34: ROCK, ARCADE, MY MUSIC or OFF; "" = not chosen (audio3d.match_style)
}
LEVELS = ("music_volume", "effects_volume", "crowd_volume", "commentary_volume")
STYLES = ("CLASSIC", "ORIGINAL")
MATCH_STYLES = ("ARCADE", "ROCK", "MY MUSIC", "OFF")
CROWD_BASE = 0.72                    # the sound bank's crowd bus level at 100 %
STEP = 0.10


def _path():
    from audio3d import _settings_path
    return _settings_path()


def load() -> dict:
    out = dict(DEFAULTS)
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
    except Exception:
        return out
    for k in LEVELS:
        try:
            out[k] = max(0.0, min(1.0, float(data.get(k, out[k]))))
        except Exception:
            pass
    if str(data.get("music_style", "")).upper() in STYLES:
        out["music_style"] = str(data["music_style"]).upper()
    if str(data.get("match_music", "")).upper() in MATCH_STYLES:
        out["match_music"] = str(data["match_music"]).upper()
    return out


def save(mix: dict) -> dict:
    p = _path()
    try:
        data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except Exception:
        data = {}
    for k in LEVELS:
        if k in mix:
            data[k] = round(max(0.0, min(1.0, float(mix[k]))), 2)
    if str(mix.get("music_style", "")).upper() in STYLES:
        data["music_style"] = str(mix["music_style"]).upper()
    if str(mix.get("match_music", "")).upper() in MATCH_STYLES:
        data["match_music"] = str(mix["match_music"]).upper()
    try:
        p.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass
    _cache[0] = -1.0
    return load()


def apply(sfx, mix: dict | None = None) -> None:
    """Give a live sound bank the mixer levels (effects and UI bus, crowd bus, commentary)."""
    if sfx is None:
        return
    mix = mix or load()
    try:
        sfx.sfx_volume = float(mix["effects_volume"])
        sfx.crowd_volume = CROWD_BASE * float(mix["crowd_volume"])
        sfx.commentary_volume = float(mix["commentary_volume"])
        if hasattr(sfx, "_apply_bus_volumes"):
            sfx._apply_bus_volumes()
    except Exception:
        pass


_cache = [-1.0, dict(DEFAULTS)]


def cached() -> dict:
    """load(), read from disk at most twice a second (for per-frame callers)."""
    import time
    if time.perf_counter() - _cache[0] > 0.5:
        _cache[:] = [time.perf_counter(), load()]
    return _cache[1]
