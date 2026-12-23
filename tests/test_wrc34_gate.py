"""WRC34 gate: music under the match, 30 second entrances with real footwork, the player's own songs and
pictures, the big screen. Everything of the player's goes to a temporary folder here."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
_TMP = tempfile.mkdtemp(prefix="wrc34_")
os.environ["FPSPW_USER_DIR"] = os.environ["FPSPW_ROSTER_DIR"] = _TMP
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]

import shutil

import numpy as np
import pygame

import audio3d
import my_media as MM
import play3d
import roster_store as RS
from render3d import entrance_walk as EW, footwork as FW, ring_spec as RING
from render3d.entrance3d import EntranceDirector
from render3d.live_rig import get_live_rig
from render3d.titantron import Titantron

pygame.init()
pygame.display.set_mode((640, 360))
pygame.mixer.init()


def test_own_music():
    assert str(MM.songs_dir()).startswith(_TMP), MM.songs_dir()
    MM.make_folders()
    built_in = RS.current("bret")["entrance_theme"]
    assert not built_in.startswith(MM.FILE)
    src = Path(_TMP) / "my song.wav"
    shutil.copy(ROOT / "assets/music/theme_brawler.wav", src)
    MM.add_file("bret", str(src))                                   # dropped on the roster screen
    theme = audio3d.theme_for("bret")
    assert theme.startswith(MM.FILE) and os.path.exists(audio3d._music_path(theme)), theme
    assert theme in dict(RS.entrance_theme_choices())
    assert not audio3d.theme_for("hogan").startswith(MM.FILE), "one man's song is his alone"
    MM.set_start("bret", 20)
    assert MM.start_of("bret") == 20 and MM.start_of("hogan") == 0
    shutil.copy(src, MM.songs_dir() / "The Undertaker.wav")         # or just named after him in the folder
    assert audio3d.theme_for("undertaker").startswith(MM.FILE)
    try:
        MM.add_file("bret", str(ROOT / "README.md"))
        raise AssertionError("a text file is not a song")
    except ValueError:
        pass
    print("own music OK")


def test_match_music():
    assert audio3d.music_scene_for("match") == "match" and audio3d.MATCH_GAIN < audio3d.THEME_GAIN
    tracks = audio3d.match_tracks()
    assert len(tracks) >= 4 and all(os.path.exists(t if os.path.isabs(str(t)) else audio3d._music_path(t)) for t in tracks), tracks
    audio3d.new_match_music(3)
    audio3d.music("match")
    audio3d.duck(True)
    audio3d.duck(False)
    audio3d.music(None)
    print("match music OK")


def test_entrance_footwork():
    """At 60 a second: boots stay where they land, land on the steps' treads, and no part of him jumps."""
    for a, b, mode in (("hogan", "undertaker", "singles"), ("bret", "hogan", "singles"), ("hogan", "warrior", "singles")):
        sim, _ = play3d.make_match(a, b, 5, headless=True, mode=mode)
        ed = EntranceDirector(sim)
        slot, rig, dt = ed.slots[0], get_live_rig(b), 1.0 / 60.0
        prev, slide, treads = None, [], set()
        while ed.active_idx == 0:
            ed.update(dt)
            if ed.active_idx or ed.t < EW.HIDE_S + 0.02:
                continue
            it = ed.build_live_items(include_referee=False)[0]
            _foot, _face, seg, _u = EW.at(slot.timeline, ed.t)
            M = np.eye(4)
            M[:3, :3], M[:3, 3] = FW._rot(it["facing"]), it["foot"]
            head = rig.head_world(it["skin"], M)
            feet = {s: np.asarray(v[0], float) for s, v in slot.body.st.last_feet_world.items()}
            if prev is not None:
                assert np.linalg.norm(head - prev[0]) < 6.0, f"{b}: his head jumps at {ed.t:.2f}s in {seg['name']}"
                low = min(feet, key=lambda s: feet[s][2])
                if seg["kind"] == "walk" and prev[1][low][2] < min(v[2] for v in prev[1].values()) + 0.5:
                    slide.append(float(np.hypot(*(feet[low] - prev[1][low])[:2])))
                if seg["kind"] == "climb":
                    for s, p in feet.items():
                        if np.linalg.norm(p - prev[1][s]) < 0.02:
                            treads.add(round(float(p[2])))
            prev = (head, feet)
        assert np.median(slide) < 0.35, (b, float(np.median(slide)))
        # an ankle stands 3 to 6 in above its tread: 13.75, 27.5, 41.25 and the apron at 44
        for z in (13.75, 27.5, float(RING.MAT_H)):
            assert any(1.5 < t - z < 8.0 for t in treads), (b, z, sorted(treads))
    print("entrance footwork OK")


def test_big_screen():
    pic = pygame.Surface((300, 200))
    pic.fill((10, 200, 30))
    pygame.image.save(pic, str(Path(_TMP) / "shot.png"))
    MM.add_file("hogan", str(Path(_TMP) / "shot.png"))
    sim, _ = play3d.make_match("bret", "hogan", 5, headless=True, mode="singles")
    ed = EntranceDirector(sim)
    tron = Titantron("wwf")
    seen = set()
    for i in range(int(8 * 15)):
        ed.update(1 / 15)
        tron.entrance(i / 15, ed)
        seen.add(tron.version)
    assert len(seen) > 5, "the picture moves"
    a = pygame.surfarray.array3d(tron.surf).astype(int)
    assert ((a[..., 1] > 120) & (a[..., 0] < 90) & (a[..., 2] < 90)).mean() > 0.10, "his own picture is on the screen"
    v = tron.version
    tron.match(20.0, sim)
    assert tron.version > v
    print("big screen OK")


if __name__ == "__main__":
    test_own_music()
    test_match_music()
    test_entrance_footwork()
    test_big_screen()
    print("WRC34 GATE PASSED")
