"""WRC10 gate: the audio playtest checklist (docs/WRC10_audio_checklist.md) and no clipping at full mix.

Muted (SDL_AUDIODRIVER=dummy): nothing is heard; channel plays are recorded and summed offline.
Never touches the player's game_settings.json: the settings path points at a temporary file.
"""
from __future__ import annotations

import os
import sys
import tempfile
import wave
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT / "tools"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

_TMP = Path(tempfile.mkdtemp(prefix="wrc10_")) / "game_settings.json"


def _temp_settings():
    import audio3d
    audio3d._settings_path = lambda: _TMP          # never the player's file
    import audio_mix
    audio_mix._cache[0] = -1.0
    audio3d._vol_cache[0] = -1.0


class _Fake:
    """Stands in for a mixer channel: remembers what it was told to play and how loud."""
    def __init__(self):
        self.snd, self.v = None, (1.0, 1.0)

    def play(self, snd, loops=0, **_k):
        self.snd = snd

    def set_volume(self, left, right=None):
        self.v = (left, left if right is None else right)

    def get_busy(self):
        return self.snd is not None

    def stop(self):
        self.snd = None

    def fadeout(self, _ms):
        pass

    def pause(self):
        pass

    def unpause(self):
        pass


def _bank():
    import pygame
    pygame.init()
    import sfx as SFX
    sb = SFX.SoundBank()
    assert sb.enabled, "sound bank did not start"
    return sb


def _record(sb):
    fakes = []

    def sel(bus, group, prio, bell):
        f = _Fake()
        fakes.append((group, f))
        return 99, f
    sb._select_channel = sel
    return fakes


def _arr(snd, vol=(1.0, 1.0)):
    import pygame
    a = pygame.sndarray.array(snd).astype(np.float32) / 32768.0
    if a.ndim == 1:
        a = np.column_stack([a, a])
    return a * np.array(vol, dtype=np.float32)


def _mix(parts):
    n = max(len(p) for p in parts)
    out = np.zeros((n, 2), dtype=np.float32)
    for p in parts:
        out[:len(p)] += p
    return out


# 1 ------------------------------------------------------------------------------------------------
def test_music_files():
    import audio3d
    names = [f"theme_{a}" for a in ("powerhouse", "technician", "showstopper", "brawler", "dirty_heel")] + \
        list(audio3d.THEME_CLUSTERS) + ["title", "menu", "victory"]
    for nm in names:
        f = ROOT / "assets" / "music" / f"{nm}.wav"
        assert f.exists(), f"missing {f.name}: run tools/bake_music.py"
        with wave.open(str(f)) as w:
            assert w.getsampwidth() == 2 and w.getnchannels() == 1
            x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        peak, rms, dc = float(np.abs(x).max()), float(np.sqrt((x ** 2).mean())), float(x.mean())
        assert 0.3 < peak <= 0.95, (nm, peak)
        assert rms > 0.05, (nm, rms)
        assert abs(dc) < 0.01, (nm, dc)
    print("1 music files OK")


# 2 ------------------------------------------------------------------------------------------------
def test_music_styles():
    _temp_settings()
    import audio3d
    import audio_mix as AM
    for style in AM.STYLES:
        AM.save({"music_style": style})
        for scene in ("title", "menu", "entrance", "victory"):
            p = Path(audio3d._music_path(scene))
            assert p.exists(), (style, scene, p)
            assert ("audio_wrestlefest" in str(p) or p.name.startswith("arcade_")) == (style == "CLASSIC") or scene == "entrance", (style, scene, p)
    AM.save({"music_style": "CLASSIC"})
    print("2 music styles OK")


# 3 ------------------------------------------------------------------------------------------------
def test_bank_sounds():
    sb = _bank()
    bad = []
    for name, snd in sb.sounds.items():
        a = _arr(snd)
        pk = float(np.abs(a).max())
        if pk < 0.01 or pk >= 0.9995:
            bad.append((name, round(pk, 4)))
    assert not bad, f"silent or clipped: {bad[:8]}"
    for stem in ("body_thud_light_0", "body_thud_heavy_0", "body_thud_super_0", "ring_rattle_0"):
        assert stem in sb.sounds, stem
    print(f"3 bank OK: {len(sb.sounds)} sounds")


# 4 ------------------------------------------------------------------------------------------------
def test_impact_layers():
    sb = _bank()
    sb.master_volume, sb.muted = 1.0, False
    out = {}
    for cue in ("mat", "slam", "slam_heavy", "slam_finisher"):
        for wc in ("light", "heavy", "super_heavy"):
            fakes = _record(sb)
            sb._last_play_tick.clear()
            sb._last_play_t.clear()
            import random
            random.seed(3)                              # the impact level variety, held still
            sb.impact_weight = wc
            sb.play(cue, x=640)
            energy = sum(float((_arr(f.snd, f.v) ** 2).sum()) for _g, f in fakes if f.snd is not None)
            out[(cue, wc)] = (sum(1 for _g, f in fakes if f.snd is not None), energy)
            assert sb.impact_weight == "heavy", "the weight hint is used once"
    for wc in ("light", "heavy", "super_heavy"):
        n = [out[(c, wc)][0] for c in ("mat", "slam", "slam_heavy", "slam_finisher")]
        assert n == sorted(n) and n[-1] > n[0], (wc, n)
    for c in ("slam", "slam_heavy", "slam_finisher"):
        e = [out[(c, wc)][1] for wc in ("light", "heavy", "super_heavy")]
        assert e[0] < e[1] < e[2], (c, e)
    print("4 impact layers OK", {k: v[0] for k, v in out.items() if k[1] == "heavy"})


# 5 ------------------------------------------------------------------------------------------------
def test_crowd_builds():
    from types import SimpleNamespace as NS
    import crowd3d

    class Snd:
        enabled = False
        sounds = {}
        played = []

        def play(self, cue, x=None, volume=1.0):
            self.played.append((cue, volume))
    snd = Snd()
    tel = NS(finishers_hit=0)
    w1 = NS(role="active", state="idle", x=500.0, momentum=0.0)
    w2 = NS(role="active", state="idle", x=700.0, momentum=0.0)
    m = NS(is_victory=False, interactions=[], telemetry=tel, atmosphere=None)
    sim = NS(match=m, wrestlers=[w1, w2], _tactics=None)
    cm = crowd3d.CrowdMood(snd)
    dt = 1 / 60

    def run(sec):
        ex = 0.0
        for _ in range(int(sec / dt)):
            ex = cm.update(sim, snd, dt, 0.3)
        return ex

    def near_fall():
        class Pin:                                       # interactions are hashed by the crowd
            kind, done, pin_count = "pin", False, 0
        pin = Pin()
        m.interactions = [pin]
        peak = 0.0
        for c in (1, 2):
            pin.pin_count = c
            peak = max(peak, run(0.9))
        pin.done = True
        after = run(0.6)
        m.interactions = []
        return peak, after

    run(2.0)
    base = run(0.1)
    p1, a1 = near_fall()
    run(1.0)
    p2, a2 = near_fall()
    assert p1 > base + 0.1, (base, p1)                   # the count swells
    assert a2 > a1, (a1, a2)                            # the second near-fall lifts it more
    assert cm.drama > 0.0
    snd.played.clear()
    tel.finishers_hit = 1
    ex_f = run(0.3)
    assert any(c == "crowd_pop_big" for c, _v in snd.played), snd.played
    assert ex_f > base + 0.25, (base, ex_f)
    print(f"5 crowd OK: base {base:.2f}, near-falls {a1:.2f} -> {a2:.2f}, finisher {ex_f:.2f}")


# 6 ------------------------------------------------------------------------------------------------
def test_mixer():
    import json
    _temp_settings()
    _TMP.write_text(json.dumps({"difficulty3d": "HARD", "master_volume": 0.5}), encoding="utf-8")
    import audio3d
    import audio_mix as AM
    mix = AM.save({"music_volume": 0.4, "effects_volume": 0.6, "crowd_volume": 0.3, "commentary_volume": 0.2})
    assert (mix["music_volume"], mix["effects_volume"], mix["crowd_volume"], mix["commentary_volume"]) == (0.4, 0.6, 0.3, 0.2)
    data = json.loads(_TMP.read_text(encoding="utf-8"))
    assert data["difficulty3d"] == "HARD" and data["master_volume"] == 0.5, data
    sb = _bank()
    AM.apply(sb)
    assert sb.sfx_volume == 0.6 and abs(sb.crowd_volume - AM.CROWD_BASE * 0.3) < 1e-6 and sb.commentary_volume == 0.2
    from voice_bank import VoicePlayer
    sb.master_volume, sb.muted = 1.0, False
    import voice_bank as VB
    assert abs(VoicePlayer(sb)._volume() - 0.2 * VB.VOICE_GAIN) < 1e-6
    g40 = audio3d.music_gain("menu")
    AM.save({"music_volume": 0.8})
    assert abs(audio3d.music_gain("menu") - 2 * g40) < 1e-6
    import settings3d
    import pygame
    scr = settings3d.SettingsScreen(sb)
    rows = scr.rows()
    keys = [r["key"] for r in rows]
    assert keys[:6] == ["master", "music_volume", "effects_volume", "crowd_volume", "commentary_volume", "music_style"]
    scr.cursor = 2
    scr.handle("right")
    assert AM.load()["effects_volume"] == 0.7
    surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
    scr.draw(surf, 0.0)
    assert scr.handle("back") == "back"
    print("6 mixer OK")


# 7 ------------------------------------------------------------------------------------------------
def test_no_clipping_full_mix():
    import pygame
    _temp_settings()
    import audio3d
    import audio_mix as AM
    AM.save({k: 1.0 for k in AM.LEVELS})
    audio3d.save(1.0, False)
    sb = _bank()
    sb.master_volume, sb.muted = 1.0, False
    AM.apply(sb)
    beds = []
    for nm in ("_crowd_low_ch", "_crowd_roar_ch", "_bgm_ch"):
        f = _Fake()
        beds.append(f)
        setattr(sb, nm, f)
    try:
        sb._start_crowd_beds()
    except Exception:
        pass
    for _ in range(240):
        sb.update(1 / 60, crowd_excitement=1.0)
    fakes = _record(sb)
    sb.impact_weight = "super_heavy"
    for cue in ("slam_finisher", "impact_grunt_heavy", "crowd_pop_big", "crowd_ooh", "bell", "kickout", "superkick"):
        sb.play(cue, x=640)
    parts = [_arr(f.snd, f.v) for f in beds if f.snd is not None]
    parts += [_arr(f.snd, f.v) for _g, f in fakes if f.snd is not None]
    # WRC17.1: silent-booth mode plays no baked TTS voices (only optional human overrides)
    import voice_bank as VB
    vb = VB.bank()
    line = vb.line("pbp", VB.pieces("{a} CONNECTS WITH {move}!!", {"a": "HULK HOGAN", "move": "ATOMIC LEG DROP"}))
    assert line is None, "silent-booth mode must not return baked TTS audio"
    # the victory music (louder of the two styles), as audio3d.music sets it
    for style in AM.STYLES:
        AM.save({"music_style": style})
        g = audio3d.music_gain("victory")
        mus = pygame.mixer.Sound(audio3d._music_path("victory"))
        parts_s = parts + [_arr(mus, (g, g))]
        peak = float(np.abs(_mix(parts_s)).max())
        assert peak < 1.0, f"full mix clips ({style}): peak {peak:.3f} from {len(parts_s)} sounds"
        print(f"7 full mix ({style}): {len(parts_s)} sounds, peak {peak:.3f}")
    AM.save({"music_style": "CLASSIC"})


if __name__ == "__main__":
    test_music_files()
    test_music_styles()
    test_bank_sounds()
    test_impact_layers()
    test_crowd_builds()
    test_mixer()
    test_no_clipping_full_mix()
    print("WRC10 gate passed")
