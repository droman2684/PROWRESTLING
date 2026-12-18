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
        import audio_mix                 # WRC10.4: the mixer's effects / crowd / commentary levels
        mix = audio_mix.load()
        sfx.sfx_volume = float(mix["effects_volume"])
        sfx.crowd_volume = audio_mix.CROWD_BASE * float(mix["crowd_volume"])
        sfx.commentary_volume = float(mix["commentary_volume"])
    except Exception:
        pass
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


# WRC9.3 / WRC17.3: 14 distinct entrance theme clusters with anti-repeat guard (tools/bake_music.py)
_entrance_theme: str | None = None
_last_entrance_theme: str | None = None
_theme_gen = 0                 # bumps each walk-out, so the same theme restarts when needed
THEME_GAIN = 0.40

THEME_CLUSTERS: tuple[str, ...] = (
    "theme_patriotic_rock",
    "theme_gothic_bell",
    "theme_monster_industrial",
    "theme_hart_rock",
    "theme_regal_brass",
    "theme_neon_glam",
    "theme_warrior_thrash",
    "theme_heavy_metal",
    "theme_sleaze_strut",
    "theme_southern_brawl",
    "theme_sinister_stalk",
    "theme_honky_rockabilly",
    "theme_tribal_drums",
    "theme_latin_hero",
)

LEGEND_THEME_CLUSTER: dict[str, str] = {
    "hogan": "theme_patriotic_rock",
    "duggan": "theme_patriotic_rock",
    "bulldog": "theme_patriotic_rock",
    "undertaker": "theme_gothic_bell",
    "vader": "theme_monster_industrial",
    "bambam": "theme_monster_industrial",
    "bundy": "theme_monster_industrial",
    "earthquake": "theme_monster_industrial",
    "sid": "theme_monster_industrial",
    "bret": "theme_hart_rock",
    "owen": "theme_hart_rock",
    "anvil": "theme_hart_rock",
    "flair": "theme_regal_brass",
    "dibiase": "theme_regal_brass",
    "irs": "theme_regal_brass",
    "hbk": "theme_neon_glam",
    "jannetty": "theme_neon_glam",
    "brutus": "theme_neon_glam",
    "macho": "theme_neon_glam",
    "warrior": "theme_warrior_thrash",
    "hawk": "theme_warrior_thrash",
    "animal": "theme_warrior_thrash",
    "ax": "theme_heavy_metal",
    "smash": "theme_heavy_metal",
    "rude": "theme_sleaze_strut",
    "razor": "theme_sleaze_strut",
    "perfect": "theme_sleaze_strut",
    "bossman": "theme_southern_brawl",
    "diesel": "theme_southern_brawl",
    "danroman": "theme_southern_brawl",
    "jake": "theme_sinister_stalk",
    "mountie": "theme_sinister_stalk",
    "honky": "theme_honky_rockabilly",
    "tatanka": "theme_tribal_drums",
    "tito": "theme_latin_hero",
    "sting": "theme_latin_hero",
}

_ARCHETYPE_CLUSTER: dict[str, tuple[str, ...]] = {
    "powerhouse": ("theme_patriotic_rock", "theme_monster_industrial", "theme_southern_brawl"),
    "technician": ("theme_hart_rock", "theme_regal_brass", "theme_latin_hero"),
    "showstopper": ("theme_neon_glam", "theme_latin_hero", "theme_warrior_thrash"),
    "brawler": ("theme_southern_brawl", "theme_heavy_metal", "theme_warrior_thrash"),
    "dirty_heel": ("theme_sleaze_strut", "theme_sinister_stalk", "theme_regal_brass"),
}


def theme_for(roster_id: str, ai_style: str = "", *, avoid: str | None = None) -> str:
    """Return the entrance theme stem for a legend or CAW, honoring WRC20.1 custom entrance_theme."""
    rid = str(roster_id or "").strip().lower()
    try:
        import roster
        ent = roster.ROSTER_BY_ID.get(rid) or {}
        custom = str(ent.get("entrance_theme") or "").strip()
        if custom and custom in THEME_CLUSTERS:
            return custom
    except Exception:
        pass
    from movesets import wrestler_archetype
    arch = wrestler_archetype(rid, str(ai_style or ""))
    primary = LEGEND_THEME_CLUSTER.get(rid)
    if primary is None:
        pool = _ARCHETYPE_CLUSTER.get(arch, THEME_CLUSTERS)
        idx = sum(ord(c) for c in rid) % len(pool) if rid else 0
        primary = pool[idx]
    if avoid and primary == avoid:
        alts = list(_ARCHETYPE_CLUSTER.get(arch, ())) + [f"theme_{arch}"] + list(THEME_CLUSTERS)
        for cand in alts:
            if cand != avoid:
                return cand
    return primary


def set_entrance_theme(roster_id: str | None, ai_style: str = "") -> str | None:
    """The theme under the entrance from now on (anti-repeat guard prevents back-to-back duplicates)."""
    global _entrance_theme, _last_entrance_theme, _theme_gen
    if not roster_id:
        _entrance_theme = None
        _last_entrance_theme = None
    else:
        picked = theme_for(roster_id, ai_style, avoid=_last_entrance_theme)
        _entrance_theme = picked
        _last_entrance_theme = picked
    _theme_gen += 1
    return _entrance_theme


def _music_path(scene: str) -> str:
    """The file for a music scene: an entrance theme, or the menu / title / victory music in the
    player's style (WRC10.1: CLASSIC = the WrestleFest pack, ORIGINAL = tools/bake_music.py)."""
    import os
    from app_paths import get_resource_root
    root = get_resource_root()
    if scene.startswith("theme_"):
        return os.path.join(root, "assets", "music", f"{scene}.wav")
    try:
        import audio_mix
        style = audio_mix.cached()["music_style"]
    except Exception:
        style = "CLASSIC"
    if style == "ORIGINAL" and scene in ("title", "menu", "victory"):
        orig = os.path.join(root, "assets", "music", f"{scene}.wav")
        if os.path.exists(orig):
            return orig
    return os.path.join(root, "assets", "audio_wrestlefest", MUSIC_FOR_SCENE[scene])


def music_gain(scene: str | None) -> float:
    """The streamed music's volume for a scene: master x the mixer's MUSIC x the scene's level."""
    import time
    if time.perf_counter() - _vol_cache[0] > 0.5:
        _vol_cache[:] = [time.perf_counter(), *load()]
    vol, muted = _vol_cache[1], _vol_cache[2]
    try:
        import audio_mix
        mv = float(audio_mix.cached()["music_volume"])
    except Exception:
        mv = 1.0
    is_theme = str(scene).startswith("theme_")
    return 0.0 if muted else vol * mv * (THEME_GAIN if is_theme else MUSIC_GAIN.get(scene or "", 0.0))


def restart_music() -> None:
    """Load the current scene's music again (the style changed)."""
    global _music_scene
    _music_scene = "__restart__"


def music(scene: str | None) -> None:
    """Play the music for `scene` (None = silence); cheap to call every frame."""
    global _music_scene
    import os
    import pygame
    if not pygame.mixer.get_init():
        return
    if scene == "entrance" and _entrance_theme and os.path.exists(_music_path(_entrance_theme)):
        scene = _entrance_theme
    is_theme = str(scene).startswith("theme_")
    gain = music_gain(scene)
    key = f"{scene}#{_theme_gen}" if is_theme else scene
    if key == _music_scene:
        if scene is not None:
            pygame.mixer.music.set_volume(gain)
        return
    _music_scene = key
    try:
        if scene is None:
            pygame.mixer.music.fadeout(600)
            return
        path = _music_path(scene)
        if not os.path.exists(path):
            return
        pygame.mixer.music.load(path)
        pygame.mixer.music.set_volume(gain)
        pygame.mixer.music.play(loops=0 if (scene in ("entrance", "victory") or scene.startswith("theme_")) else -1,
                                fade_ms=500)
    except Exception:
        pass


# --- AAA-4: Camera-Aligned 3D Stereo Panning & Menu UI SFX / Broadcast Toggles ---
def screen_pan_for(world_x: float, world_y: float, cam=None, span_in: float = 160.0) -> float:
    """Compute stereo pan in [-1.0 (left), +1.0 (right)] aligned to the active 3D camera's screen-right."""
    import math
    if cam is None:
        return max(-1.0, min(1.0, float(world_x) / max(1.0, span_in)))
    az = math.radians(float(getattr(cam, "azimuth_deg", -62.0)))
    rx, ry = -math.sin(az), math.cos(az)
    tx, ty = float(cam.target[0]), float(cam.target[1])
    proj = (float(world_x) - tx) * rx + (float(world_y) - ty) * ry
    return max(-1.0, min(1.0, proj / max(1.0, span_in)))


def load_broadcast_prefs() -> dict[str, bool]:
    """Load persistent commentary & instant-replay toggles from game_settings.json."""
    try:
        data = json.loads(_settings_path().read_text(encoding="utf-8"))
        return {
            "commentary": bool(data.get("commentary_enabled", True)),
            "replay": bool(data.get("replay_enabled", True)),
        }
    except Exception:
        return {"commentary": True, "replay": True}


def save_broadcast_prefs(*, commentary: bool | None = None, replay: bool | None = None) -> dict[str, bool]:
    prefs = load_broadcast_prefs()
    if commentary is not None:
        prefs["commentary"] = bool(commentary)
    if replay is not None:
        prefs["replay"] = bool(replay)
    try:
        sp = _settings_path()
        data = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else {}
        data["commentary_enabled"] = prefs["commentary"]
        data["replay_enabled"] = prefs["replay"]
        sp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass
    return prefs


_UI_SFX_CACHE: dict[str, object] = {}


def play_ui(kind: str = "move") -> None:
    """Crisp synthesized menu navigation / confirm / cancel UI cue (respects saved volume & mute)."""
    import pygame
    if not pygame.mixer.get_init():
        return
    vol, muted = load()
    if muted or vol <= 0.01:
        return
    snd = _UI_SFX_CACHE.get(kind)
    if snd is None:
        try:
            import numpy as np
            sr = 22050
            dur = 0.045 if kind == "move" else (0.09 if kind == "confirm" else 0.075)
            n = int(sr * dur)
            t = np.linspace(0.0, dur, n, endpoint=False)
            f0, f1 = (540.0, 620.0) if kind == "move" else ((520.0, 880.0) if kind == "confirm" else (420.0, 260.0))
            freq = f0 + (f1 - f0) * (t / max(1e-4, dur))
            env = np.exp(-t * (42.0 if kind == "move" else 22.0))
            wave = (np.sin(2.0 * np.pi * freq * t) * env * 0.28 * 32767).astype(np.int16)
            ch = pygame.mixer.get_init()[2]
            arr = np.ascontiguousarray(np.repeat(wave[:, None], ch, axis=1) if ch > 1 else wave)
            snd = _UI_SFX_CACHE[kind] = pygame.sndarray.make_sound(arr)
        except Exception:
            return
    try:
        snd.set_volume(vol * 0.45)
        snd.play()
    except Exception:
        pass
