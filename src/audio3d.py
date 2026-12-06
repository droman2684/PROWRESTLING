"""Audio settings for the 3D game (S1): the player's master volume and mute, shared with the 2D game.

They live in game_settings.json ("master_volume", "muted"), the same keys the 2D game's
SettingsStore writes. This module reads and merges them directly so the 3D game's own keys in
that file ("difficulty3d", the feel profile) are never dropped.

Keys in the 3D game (menus and matches): F9 mute / unmute, - quieter, = (or +) louder.
"""
from __future__ import annotations

import json
from pathlib import Path

DEFAULT_VOLUME = 0.88
STEP = 0.10


def _settings_path() -> Path:
    try:
        from app_paths import get_user_data_path
        return Path(get_user_data_path("game_settings.json"))
    except Exception:
        return Path(__file__).resolve().parents[1] / "game_settings.json"


def load() -> tuple[float, bool]:
    """(master volume 0-1, muted) as saved; defaults when there is nothing saved."""
    try:
        data = json.loads(_settings_path().read_text(encoding="utf-8"))
        vol = float(data.get("master_volume", DEFAULT_VOLUME))
        return max(0.0, min(1.0, vol)), bool(data.get("muted", False))
    except Exception:
        return DEFAULT_VOLUME, False


def save(volume: float, muted: bool) -> None:
    try:
        sp = _settings_path()
        data = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else {}
        data["master_volume"] = round(max(0.0, min(1.0, float(volume))), 2)
        data["muted"] = bool(muted)
        sp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass


def apply(sfx) -> None:
    """Give a freshly made sound bank the saved volume and mute."""
    if sfx is None or not hasattr(sfx, "master_volume"):
        return
    vol, muted = load()
    sfx.master_volume = vol
    sfx.muted = muted
    try:
        sfx._apply_bus_volumes()
    except Exception:
        pass


def handle_key(key: int, sfx=None) -> str | None:
    """An audio key: change, save, apply to the live sound bank (if any). Returns the toast to show,
    or None when the key isn't an audio key."""
    import pygame
    vol, muted = load()
    if key == pygame.K_F9:
        muted = not muted
    elif key in (pygame.K_MINUS, pygame.K_KP_MINUS):
        vol, muted = max(0.0, round(vol - STEP, 2)), False
    elif key in (pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS):
        vol, muted = min(1.0, round(vol + STEP, 2)), False
    else:
        return None
    save(vol, muted)
    if sfx is not None and hasattr(sfx, "master_volume"):
        was_muted = bool(getattr(sfx, "muted", False))
        sfx.master_volume = vol
        sfx.muted = muted
        try:
            sfx._apply_bus_volumes()
            if muted and not was_muted and getattr(sfx, "enabled", False):
                pygame.mixer.stop()
        except Exception:
            pass
    return "AUDIO: MUTED (F9)" if muted else f"VOLUME: {int(round(vol * 100))}%  (-/= , F9 mute)"


# --- S4: menu and entrance music ---------------------------------------------------------------
# The 3D app had no music outside matches (its sound bank only exists during a match, and the match
# stays music-free by design: the crowd is the soundtrack). This streams the WrestleFest pack's
# loops through pygame.mixer.music: the title rock on the main menu, the select loop on the other
# menus, the attract theme under the ring entrances; it fades out when the bell rings.
MUSIC_FOR_SCENE = {
    "title": "wf_bgm_title.wav",
    "menu": "wf_bgm_menu.wav",
    "entrance": "wf_bgm_intro.wav",
    "victory": "wf_bgm_victory.wav",
}
MUSIC_GAIN = {"title": 0.55, "menu": 0.50, "entrance": 0.32, "victory": 0.48}
_music_scene = None
_vol_cache = [-1.0, 1.0, False]          # (read at, volume, muted): the settings file, at most twice a second


def music_scene_for(state: str, *, is_victory: bool = False) -> str | None:
    if state == "match":
        return "victory" if is_victory else None
    if state == "entrance":
        return "entrance"
    return "title" if state == "main" else "menu"


def music(scene: str | None) -> None:
    """Play the music for `scene` (None = silence); cheap to call every frame."""
    global _music_scene
    import os
    import pygame
    if not pygame.mixer.get_init():
        return
    import time
    if time.perf_counter() - _vol_cache[0] > 0.5:
        _vol_cache[:] = [time.perf_counter(), *load()]
    vol, muted = _vol_cache[1], _vol_cache[2]
    gain = 0.0 if muted else vol * MUSIC_GAIN.get(scene or "", 0.0)
    if scene == _music_scene:
        if scene is not None:
            pygame.mixer.music.set_volume(gain)
        return
    _music_scene = scene
    try:
        if scene is None:
            pygame.mixer.music.fadeout(600)
            return
        from app_paths import get_resource_root
        path = os.path.join(get_resource_root(), "assets", "audio_wrestlefest", MUSIC_FOR_SCENE[scene])
        if not os.path.exists(path):
            return
        pygame.mixer.music.load(path)
        pygame.mixer.music.set_volume(gain)
        pygame.mixer.music.play(loops=0 if scene in ("entrance", "victory") else -1, fade_ms=500)
    except Exception:
        pass
