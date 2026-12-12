"""WRC14.3 Graphics presets: HIGH (the default look) and LOW (for weaker GPUs).

A preset sets the renderer's anti-aliasing samples and shadow map size; Settings >
GRAPHICS picks one and it is saved in game_settings.json (settings_store). The renderer is made with
make_renderer(); a change takes effect the next time the game starts.
"""
from __future__ import annotations

PRESETS = {
    "high": {"samples": 4, "shadow_size": 2048, "max_h": 0, "crowd": 1.0, "label": "HIGH"},
    # no MSAA, half-size shadow map, the 3D scene at 720p at most (the HUD stays sharp), a lighter crowd
    "low": {"samples": 0, "shadow_size": 1024, "max_h": 720, "crowd": 0.6, "label": "LOW"},
}
DEFAULT = "high"
INTEGRATED = ("intel", "uhd graphics", "iris", "radeon(tm) graphics", "radeon graphics", "vega",
              "microsoft basic render", "llvmpipe", "swiftshader", "mali", "adreno")
FALLBACK_NOTE = ""        # set when the renderer had to fall back (shown as a toast by the game)


def _path():
    from audio3d import _settings_path
    return _settings_path()


def is_integrated(renderer_name: str) -> bool:
    n = (renderer_name or "").lower()
    if "nvidia" in n or "geforce" in n or "rtx" in n or "arc(tm)" in n or "intel arc" in n:
        return False                          # (Intel Arc is a discrete card)
    if "radeon" in n and any(c.isdigit() for c in n.replace("radeon(tm) graphics", "")):
        return False                          # a numbered Radeon (RX 6600 ...) is a discrete card
    return any(k in n for k in INTEGRATED)


def saved() -> str | None:
    """The preset the player picked in Settings, or None if they never did."""
    import json
    try:
        v = json.loads(_path().read_text(encoding="utf-8")).get("graphics_preset")
        v = str(v).lower() if v is not None else None
        return v if v in PRESETS else None
    except Exception:
        return None


def current(ctx=None) -> str:
    """The saved preset; never saved: LOW on integrated graphics (given a ctx), else HIGH."""
    v = saved()
    if v is not None:
        return v
    if ctx is not None:
        try:
            if is_integrated(ctx.info.get("GL_RENDERER", "")):
                return "low"
        except Exception:
            pass
    return DEFAULT


def save(name: str) -> None:
    """Merged into game_settings.json so the other keys survive."""
    import json
    if name not in PRESETS:
        raise KeyError(name)
    p = _path()
    try:
        data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except Exception:
        data = {}
    data["graphics_preset"] = name
    p.write_text(json.dumps(data, indent=2), encoding="utf-8")


_STARTED = None          # the preset this run's renderer was made with


def started_with() -> str:
    return _STARTED or current()


def make_renderer(ctx, size, preset: str | None = None):
    """The renderer for a preset (default: current(ctx)). If it cannot be built (a GPU or driver
    fault: MSAA or a shadow map the card refuses), LOW is tried, then no MSAA with a small shadow
    map, and FALLBACK_NOTE says so; the game keeps running."""
    global _STARTED, FALLBACK_NOTE
    from render3d.renderer import WrestlingRenderer
    name = (preset or current(ctx)).lower()
    if name not in PRESETS:
        name = DEFAULT
    tries = [(name, PRESETS[name])]
    if name != "low":
        tries.append(("low", PRESETS["low"]))
    tries.append(("low", dict(PRESETS["low"], shadow_size=512)))
    err = None
    for i, (nm, p) in enumerate(tries):
        try:
            r = WrestlingRenderer(ctx, size=size, samples=p["samples"], shadow_size=p["shadow_size"])
        except Exception as e:          # moderngl.Error and driver faults
            err = e
            continue
        if p.get("max_h"):
            r.set_max_render_height(p["max_h"])
        if p.get("crowd", 1.0) < 1.0:
            r.set_crowd_density(p["crowd"])
        r.graphics_preset = nm
        _STARTED = nm
        FALLBACK_NOTE = "" if i == 0 else f"GRAPHICS FELL BACK TO LOW ({type(err).__name__})"
        return r
    raise err


def overlay_for(surface, size):
    """The HUD surface as the renderer composites it (any size is stretched to the frame)."""
    return surface
