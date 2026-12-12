"""WRC11.3 / 11.4: accessibility and feel settings, shown on the Settings screen.

    COLOUR MODE     OFF, DEUTERANOPIA, PROTANOPIA, TRITANOPIA: the HUD's status colours (health,
                    stamina, sides, warnings) switch to a palette built from the Okabe-Ito set
    TEXT SIZE       100 / 110 / 120 %: every studio_ui text
    HUD SCALE       90 / 100 / 110 / 125 %: the in-match HUD (nameplates, meters, banners)
    CAMERA SHAKE    0-100 %
    FLASHES         ON, REDUCED, OFF: impact flashes, flashbulbs, finisher light surges
    RUMBLE          0-100 %: pad rumble on impacts, reversals and finishers

Stored in game_settings.json ("a11y_*"), merged so other keys survive. `apply()` pushes them into
studio_ui (palette, text and HUD scale) and the HUD's colour tables; feel and rumble read
`current()` each frame.
"""
from __future__ import annotations

import json

DEFAULTS = {"colour_mode": "OFF", "text_size": 100, "hud_scale": 100, "camera_shake": 1.0,
            "flashes": "ON", "rumble": 1.0}
CHOICES = {
    "colour_mode": ("OFF", "DEUTERANOPIA", "PROTANOPIA", "TRITANOPIA"),
    "text_size": (100, 110, 120),
    "hud_scale": (90, 100, 110, 125),
    "flashes": ("ON", "REDUCED", "OFF"),
}
SLIDERS = ("camera_shake", "rumble")
LABELS = {"colour_mode": "COLOUR MODE", "text_size": "TEXT SIZE", "hud_scale": "HUD SCALE",
          "camera_shake": "CAMERA SHAKE", "flashes": "FLASHES", "rumble": "PAD RUMBLE"}
ORDER = ("colour_mode", "text_size", "hud_scale", "camera_shake", "flashes", "rumble")

# Okabe-Ito colours
_OI = {"blue": (0, 114, 178), "sky": (86, 180, 233), "green": (0, 158, 115), "yellow": (240, 228, 66),
       "orange": (230, 159, 0), "vermillion": (213, 94, 0), "purple": (204, 121, 167)}
# semantic studio_ui names -> colour, per mode (OFF keeps the originals)
PALETTES = {
    "DEUTERANOPIA": {"GREEN": _OI["sky"], "AMBER": _OI["yellow"], "ORANGE": _OI["orange"],
                     "DANGER": _OI["vermillion"], "RED": _OI["vermillion"], "BLUE": _OI["blue"]},
    "PROTANOPIA": {"GREEN": _OI["sky"], "AMBER": _OI["yellow"], "ORANGE": _OI["orange"],
                   "DANGER": (255, 120, 40), "RED": (255, 120, 40), "BLUE": _OI["blue"]},
    "TRITANOPIA": {"GREEN": _OI["green"], "AMBER": _OI["purple"], "ORANGE": _OI["vermillion"],
                   "DANGER": (180, 20, 60), "RED": (180, 20, 60), "BLUE": _OI["green"]},
}
_ORIGINAL: dict = {}
_cache = [-1.0, dict(DEFAULTS)]


def _path():
    from audio3d import _settings_path
    return _settings_path()


def load() -> dict:
    out = dict(DEFAULTS)
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
    except Exception:
        return out
    for k in ORDER:
        v = data.get(f"a11y_{k}", None)
        if v is None:
            continue
        if k in SLIDERS:
            try:
                out[k] = max(0.0, min(1.0, float(v)))
            except Exception:
                pass
        elif v in CHOICES[k]:
            out[k] = v
    return out


def current() -> dict:
    """load(), from disk at most twice a second."""
    import time
    if time.perf_counter() - _cache[0] > 0.5:
        _cache[:] = [time.perf_counter(), load()]
    return _cache[1]


def set_value(key: str, value) -> dict:
    if key not in DEFAULTS:
        return load()
    p = _path()
    try:
        data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except Exception:
        data = {}
    if key in SLIDERS:
        data[f"a11y_{key}"] = round(max(0.0, min(1.0, float(value))), 2)
    elif value in CHOICES[key]:
        data[f"a11y_{key}"] = value
    try:
        p.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass
    _cache[0] = -1.0
    apply()
    return load()


def settings_rows() -> list[dict]:
    """Rows for settings3d.SettingsScreen (after the audio rows), then CONTROLS."""
    s = load()
    rows = []
    for k in ORDER:
        if k in SLIDERS:
            rows.append({"key": k, "label": LABELS[k], "kind": "slider", "value": s[k]})
        else:
            vals = CHOICES[k]
            lab = {v: (f"{v}%" if isinstance(v, int) else v) for v in vals}
            rows.append({"key": k, "label": LABELS[k], "kind": "choice", "value": s[k], "choices": vals,
                         "show": lab})
    rows.append({"key": "controls", "label": "CONTROLS  (REMAP KEYS AND PAD)", "kind": "action"})
    return rows


def apply() -> None:
    """Push the settings into studio_ui and the HUD tables (cheap; call after any change)."""
    s = load()
    try:
        from render3d import studio_ui as UI
    except Exception:
        return
    if not _ORIGINAL:
        for name in ("GREEN", "AMBER", "ORANGE", "DANGER", "RED", "BLUE"):
            if hasattr(UI, name):
                _ORIGINAL[name] = getattr(UI, name)
    pal = PALETTES.get(s["colour_mode"], {})
    for name, orig in _ORIGINAL.items():
        setattr(UI, name, pal.get(name, orig))
    UI.TEXT_SCALE = s["text_size"] / 100.0
    UI.HUD_SCALE = s["hud_scale"] / 100.0
    try:
        from render3d import hud3d
        hud3d.rebuild_palette()
    except Exception:
        pass


def shake_mult() -> float:
    return float(current()["camera_shake"])


def flash_mult() -> float:
    return {"ON": 1.0, "REDUCED": 0.35, "OFF": 0.0}.get(current()["flashes"], 1.0)


def rumble_mult() -> float:
    return float(current()["rumble"])
