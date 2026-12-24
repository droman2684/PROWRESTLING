"""WRC20.2: Live 3D Match Loop helpers (texture prefetch, theme cue hook, input shim, clipboard).

Extracted cleanly from `src/exhibition3d.py` to separate live match orchestration from menu shell code.
"""
from __future__ import annotations

import sys


def _entrance_theme_hook(sim):
    """WRC9.3: the entrance director calls this as each man starts his walk: cue his theme."""
    def hook(legend_id: str) -> None:
        import audio3d as _A3
        w = next((w for w in getattr(sim, "wrestlers", ()) if str(getattr(w, "roster_id", "")) == str(legend_id)), None)
        _A3.set_entrance_theme(legend_id, str(getattr(w, "ai_style", "") if w is not None else ""))
    import audio3d as _A3
    _A3.set_entrance_theme(None)
    return hook




class _HeldKeys:
    """pygame.key.get_pressed() plus the keys a test bot holds."""

    def __init__(self, real, held):
        self.real, self.held = real, held

    def __getitem__(self, k):
        return bool(self.real[k]) or k in self.held





def read_clipboard_text() -> str:
    """Read plain text from the OS clipboard (Windows / tkinter / pygame scrap fallback)."""
    try:
        import tkinter as _tk
        rt = _tk.Tk()
        rt.withdraw()
        txt = rt.clipboard_get()
        rt.destroy()
        return str(txt or "")
    except Exception:
        pass
    try:
        import pygame as _pg
        if _pg.scrap.get_init():
            raw = _pg.scrap.get(_pg.SCRAP_TEXT)
            if raw:
                return raw.decode("utf-8", errors="ignore").rstrip("\x00")
    except Exception:
        pass
    return ""


def prefetch_upcoming_rigs(sim_, renderer) -> None:
    """WRC14.2: Decode textures of everyone on screen and the next two waiting (Rumble/Chamber)
    in the background so nobody's first frame stalls."""
    from render3d import live_rig as _LRp, attire as _ATp
    done = sim_.__dict__.setdefault("_tex_prefetched", set())
    have = set(getattr(getattr(renderer, "_live", None), "models", {}) or {})
    ws = list(getattr(sim_, "wrestlers", ()))
    on = [w for w in ws if getattr(w, "role", "active") in ("active", "apron", "entering", "pod")]
    waiting = [w for w in ws if getattr(w, "role", "active") not in ("active", "apron", "entering", "pod", "eliminated")]
    nxt = [str(wid) for _n, wid in list(getattr(getattr(sim_, "rumble", None), "queue", None) or [])[:2]]
    ids = ["referee"] + [str(getattr(w, "roster_id", "")) for w in on + waiting[:2]] + nxt   # (he is in the ring from the first frame)
    todo = [i for i in dict.fromkeys(ids) if i not in done and (i, _ATp.attire_of(i)) not in have]
    if todo:
        done.update(todo)
        _LRp.prefetch_textures(todo)
