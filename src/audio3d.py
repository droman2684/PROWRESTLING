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
# Streamed through pygame.mixer.music: the title rock on the main menu, the select loop on the other
# menus, each wrestler's own theme under his entrance, and (WRC34) music under the match, low, below
# the crowd, and lower still during a pin or a hold.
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
        return "victory" if is_victory else "match"
    if state == "entrance":
        return "entrance"
    return "title" if state == "main" else "menu"


# WRC9.3 / WRC17.3: 14 distinct entrance theme clusters with anti-repeat guard (tools/bake_music.py)
_entrance_theme: str | None = None
_last_entrance_theme: str | None = None
_theme_start = 0               # WRC34: the second his own song starts at
_theme_gen = 0                 # bumps each walk-out, so the same theme restarts when needed
THEME_GAIN = 0.58             # WRC34: the entrance is his music (was 0.40)
MATCH_GAIN = 0.24             # under the crowd and the bumps
DUCK_PIN = 0.45               # a pin, a hold or the pause menu: the music steps back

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
        import my_media                      # WRC34: his own song beats every built-in theme
        own = my_media.song_of(rid)
        if own is not None:
            return my_media.FILE + own.name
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
    global _entrance_theme, _last_entrance_theme, _theme_gen, _theme_start
    _theme_start = 0
    if not roster_id:
        _entrance_theme = None
        _last_entrance_theme = None
    else:
        picked = theme_for(roster_id, ai_style, avoid=_last_entrance_theme)
        _entrance_theme = picked
        _last_entrance_theme = picked
        if picked.startswith("file:"):
            import my_media
            _theme_start = my_media.start_of(str(roster_id).strip().lower())
    _theme_gen += 1
    return _entrance_theme


def _music_path(scene: str) -> str:
    """The file for a music scene: an entrance theme, or the menu / title / victory music in the
    player's style (WRC10.1: CLASSIC = the WrestleFest pack, ORIGINAL = tools/bake_music.py)."""
    import os
    from app_paths import get_resource_root
    root = get_resource_root()
    if scene.startswith("file:"):
        import my_media
        return str(my_media.songs_dir() / scene[5:])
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
    whole = os.path.join(root, "assets", "music", {"title": "arcade_title", "menu": "arcade_select"}.get(scene, "") + ".wav")
    if os.path.exists(whole):                 # WRC37: the whole tune, not one phrase of it
        return whole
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
    if muted:
        return 0.0
    if str(scene).startswith("theme_"):
        k = THEME_GAIN
    elif str(scene).startswith("file:"):
        k = THEME_GAIN * _song_level(_music_path(str(scene)))
    elif scene == "match":
        k = MATCH_GAIN * _match_level * _duck[0]
    else:
        k = MUSIC_GAIN.get(scene or "", 0.0)
    return min(1.0, vol * mv * k)


def _song_level(path: str) -> float:
    import my_media
    if path not in _levels:
        _levels[path] = my_media.level(Path(path))
    return _levels[path]


_levels: dict[str, float] = {}


# --- WRC34: music under the match ---------------------------------------------------------------
from audio_mix import MATCH_STYLES  # noqa: E402
MATCH_TRACKS = ("match_drive", "match_groove", "match_stomp", "match_rush")   # tools/bake_music.py
# WRC37: WrestleFest's own tunes, whole (tools/bake_arcade_music.py). As in the arcade's program: one tune a
# match, in this order, the fifth for a title match, and the last on the match clock's final stretch.
ARCADE_TRACKS = ("arcade_match_1", "arcade_match_2", "arcade_match_3", "arcade_match_4", "arcade_match_5")
ARCADE_TITLE, ARCADE_FINAL = "arcade_match_5", "arcade_final"
FINAL_AFTER_S = 200.7         # no time limit: the arcade's 25 clock minutes, in seconds
FINAL_SHARE = 5.0 / 6.0       # with a time limit: 25 of its 30 minutes
_arcade_n = -1                # matches played with the arcade's music
_final = False
_playlist: list[str] = []
_match_level = 1.0
_match_t0 = 0.0
_duck = [1.0, 1.0, 0.0]          # (now, wanted, last change)
_winner_song: str | None = None


def match_style() -> str:
    """ROCK / ARCADE / MY MUSIC / OFF. Not chosen yet: the player's own songs if there are any, else ARCADE."""
    try:
        import audio_mix
        v = audio_mix.cached()["match_music"]
    except Exception:
        v = ""
    if v in MATCH_STYLES:
        return v
    import my_media
    return "MY MUSIC" if my_media.match_songs() else "ARCADE"


def match_tracks(style: str | None = None) -> list[str]:
    """The files the match music is drawn from."""
    import os
    from app_paths import get_resource_root
    style = style or match_style()
    base = os.path.join(get_resource_root(), "assets")
    if style == "OFF":
        return []
    if style == "MY MUSIC":
        import my_media
        own = [str(p) for p in my_media.match_songs()]
        if own:
            return own                       # an empty folder: the game's own rock
    if style == "ARCADE":
        return [os.path.join(base, "music", f"{n}.wav") for n in ARCADE_TRACKS]
    return [os.path.join(base, "music", f"{n}.wav") for n in MATCH_TRACKS]


def new_match_music(seed: int | None = None, title: bool = False) -> None:
    """A new match: shuffle the songs, no winner yet. ARCADE: the next of its tunes, all match long."""
    import os
    import random
    global _winner_song, _arcade_n, _final
    _final = False
    if match_style() == "ARCADE":
        if title:
            pick = ARCADE_TITLE
        else:
            _arcade_n += 1
            pick = ARCADE_TRACKS[_arcade_n % len(ARCADE_TRACKS)]
        _playlist[:] = [p for p in match_tracks("ARCADE") if os.path.basename(p) == f"{pick}.wav"]
        _winner_song = None
        _duck[:] = [1.0, 1.0, 0.0]
        return
    last = _playlist[0] if _playlist else None
    _playlist[:] = match_tracks()
    random.Random(seed).shuffle(_playlist)
    if len(_playlist) > 1 and _playlist[0] == last:
        _playlist.append(_playlist.pop(0))
    _winner_song = None
    _duck[:] = [1.0, 1.0, 0.0]


def match_clock(elapsed: float, limit_s: float = 0.0) -> None:
    """The match clock, every frame. ARCADE: the closing tune takes over for the final stretch."""
    import os
    global _final, _music_scene
    if _final or not _playlist or not os.path.basename(_playlist[0]).startswith("arcade_match_"):
        return
    if elapsed >= (limit_s * FINAL_SHARE if limit_s > 0.0 else FINAL_AFTER_S):
        _final = True
        _playlist[:] = [os.path.join(os.path.dirname(_playlist[0]), f"{ARCADE_FINAL}.wav")]
        if _music_scene == "match":
            _music_scene = "__final__"


def duck(on: bool) -> None:
    """Drop the match music under a pin, a hold or the pause menu (eased, call every frame)."""
    import math
    import time
    now = time.perf_counter()
    dt = min(0.1, max(0.0, now - _duck[2]))
    _duck[1], _duck[2] = (DUCK_PIN if on else 1.0), now
    _duck[0] += (_duck[1] - _duck[0]) * (1.0 - math.exp(-dt / 0.18))


def set_winner(roster_id: str | None) -> None:
    """The winner's own song, if the player gave him one, plays over his celebration."""
    global _winner_song
    try:
        import my_media
        p = my_media.song_of(str(roster_id)) if roster_id else None
        _winner_song = f"file:{p.name}" if p is not None else None
        if p is not None:
            _winner_start[0] = my_media.start_of(str(roster_id))
    except Exception:
        _winner_song = None


_winner_start = [0]
_preview: list = [None, 0.0, 0]          # a theme heard in the roster editor: (theme, until, start)


def preview(theme: str | None, seconds: float = 15.0, start: int = 0) -> None:
    """Play a theme over the menu music for a few seconds (None: stop)."""
    import time
    _preview[:] = [theme, time.perf_counter() + seconds, int(start)]
    if theme is not None:
        restart_music()


def restart_music() -> None:
    """Load the current scene's music again (the style changed)."""
    global _music_scene
    _music_scene = "__restart__"


def _play(path: str, gain: float, loops: int, start: int = 0) -> None:
    import pygame
    pygame.mixer.music.load(path)
    pygame.mixer.music.set_volume(gain)
    try:
        pygame.mixer.music.play(loops=loops, start=float(start), fade_ms=80 if start else 500)
    except pygame.error:                      # the song is shorter than its start, or can not seek
        pygame.mixer.music.play(loops=loops, fade_ms=500)


def _match_music() -> None:
    """The match playlist: one song after another."""
    global _music_scene, _match_level, _match_t0
    import os
    import time
    import pygame
    now = time.perf_counter()
    if _music_scene == "match":
        if now - _match_t0 < 2.0 or pygame.mixer.music.get_busy():
            pygame.mixer.music.set_volume(music_gain("match"))
            return
        _playlist.append(_playlist.pop(0))    # it ended: the next one
    _music_scene, _match_t0 = "match", now
    import my_media
    own = {str(p) for p in my_media.match_songs()}
    for _ in range(len(_playlist)):
        path = _playlist[0]
        try:
            _match_level = _song_level(path) if path in own else 1.0
            _play(path, music_gain("match"), -1 if len(_playlist) == 1 else 0)
            return
        except Exception:
            _playlist.append(_playlist.pop(0))       # moved or unreadable: skip it


def music(scene: str | None) -> None:
    """Play the music for `scene` (None = silence); cheap to call every frame."""
    global _music_scene
    import os
    import time
    import pygame
    if not pygame.mixer.get_init():
        return
    start = 0
    if scene == "match":
        if not _playlist and _music_scene != "match":
            _playlist[:] = match_tracks()
        if _playlist:
            _match_music()
            return
        scene = None
    elif scene == "entrance" and _entrance_theme and os.path.exists(_music_path(_entrance_theme)):
        scene, start = _entrance_theme, _theme_start
    elif scene == "victory" and _winner_song and os.path.exists(_music_path(_winner_song)):
        scene, start = _winner_song, _winner_start[0]
    elif scene == "menu" and _preview[0]:
        if time.perf_counter() < _preview[1] and os.path.exists(_music_path(_preview[0])):
            scene, start = _preview[0], _preview[2]
        else:
            _preview[0] = None
    is_theme = str(scene).startswith(("theme_", "file:"))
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
        # WRC34: a 30 s entrance outlasts the shorter themes, so they loop
        _play(path, gain, 0 if scene in ("entrance", "victory") else -1, start)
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
