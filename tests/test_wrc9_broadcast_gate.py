"""WRC9 gate: broadcast presentation.

A full CPU match with presentation on (HUD drawn, commentary voiced, ring announcer, replay
buffer recording, auto replays watched) plays out the same as the same match with it off, tick for
tick, and costs no more than a set time over it. Plus the parts: the voice bank covers every
commentary and announcer line, lines assemble, the announcer introduces and calls the result,
each archetype has its entrance theme, the replay menu scrubs / changes camera / speed, and a
near-fall sets off an auto replay.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ.setdefault("FPSPW_FEEL", "CLASSIC")
ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT / "tools"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

DT = 1.0 / 60.0
CAP = 60 * 60 * 6
TIME_BUDGET = 1.75          # presentation on may take at most this times the off run (+ 4 s)


def _match(seed: int, present: bool):
    import random
    import numpy as np
    import pygame
    import play3d
    import present_voice as PV
    from combat_tactics import ensure_tactics
    from render3d import sim_bridge as SB
    from render3d.broadcast3d import draw_broadcast_overlay
    from render3d.camera import CameraDirector
    from render3d.replay3d import InstantReplay3D
    random.seed(seed)
    np.random.seed(seed)
    SB.reset_match_caches()
    sim, sfx = play3d.make_match("hogan", "undertaker", seed, headless=True, mode="singles", cpu_only=True)
    for w in sim.wrestlers:
        w.control = "CPU"
    director = CameraDirector(aspect=16 / 9)
    director.snap(SB.focus_points(sim))
    rep = InstantReplay3D(enabled=True)
    ov = pygame.Surface((1280, 720), pygame.SRCALPHA)
    tac = ensure_tactics(sim)
    still = (0.0, 0.0, False)
    trace = []
    replays = 0
    t0 = time.perf_counter()
    ticks = 0
    if present:                                  # the entrances: the ring announcer introduces them
        for _ in range(int(20 / DT)):
            PV.tick(sim, sfx, DT, in_match=False)
    while ticks < CAP:
        sim.step_fixed_tick(sim.clock.tick + 1, still, still, sfx)
        sim.clock.tick += 1
        tac.step(sim, DT, (0.0, 0.0), False, sfx)
        ticks += 1
        cam = director.update(DT, SB.focus_points(sim))
        cage, props = SB.scene_props(sim)
        acts, _spr = SB.scene(sim, cam)
        live = SB.take_live()
        if present:
            rep.record(cam, acts, live, props, cage)
            if rep.maybe_trigger_from_sim(sim, DT):
                replays += 1
            if rep.active:                      # the game shows the replay; the match is unaffected
                while rep.step(DT * 6) is not None:
                    pass
            PV.tick(sim, sfx, DT, commentary=True)
            if ticks % 2 == 0:
                ov.fill((0, 0, 0, 0))
                draw_broadcast_overlay(ov, sim, ticks * DT, commentary_enabled=True)
                PV.draw(ov, sim)
        if ticks % 30 == 0:
            trace.append(tuple(round(float(v), 3) for w in sim.wrestlers[:2] for v in (w.x, w.y, w.damage)))
        if getattr(sim.match, "is_victory", False) and ticks > 200 and getattr(sim, "_post", 0) > 150:
            break
        if getattr(sim.match, "is_victory", False):
            sim._post = getattr(sim, "_post", 0) + 1
    m = sim.match
    out = {
        "winner": getattr(getattr(m, "winner", None), "roster_id", None),
        "ticks": ticks, "trace": trace, "wall": time.perf_counter() - t0, "replays": replays,
        "near_falls": int(getattr(getattr(m, "telemetry", None), "near_falls_29", 0) or 0),
    }
    if present:
        st = PV.state(sim)
        out["said"] = list(st.announcer.said)
        out["voiced"] = list(st.player.spoken)
    return out


def test_voice_bank_covers_scripts():
    import bake_voices
    import voice_bank as VB
    vb = VB.VoiceBank()
    assert len(vb) > 500, "voice bank missing: run tools/bake_voices.py"
    want = bake_voices.collect()
    missing = [(v, t) for v, ts in want.items() for t in ts if not vb.has(v, t)]
    assert not missing, f"{len(missing)} pieces not baked, e.g. {missing[:5]}"
    parts = VB.pieces("OH MY GOODNESS!! {a} CONNECTS WITH {move}!!", {"a": "HULK HOGAN", "move": "ATOMIC LEG DROP"})
    assert [k for k, _ in parts] == ["t", "s", "t", "s"]
    x = vb.line("pbp", parts)
    assert x is not None and 1.0 < len(x) / VB.RATE < 8.0
    # colour man is higher and quicker than play-by-play; ring announcer slower, with echo
    a, b = vb.clip("pbp", "HULK HOGAN"), vb.clip("color", "HULK HOGAN")
    c = vb.clip("ring", "HULK HOGAN")
    assert len(b) < len(a) < len(c)
    print(f"voices OK: {len(vb)} clips")


def test_override_folder(tmp_path=None):
    import tempfile
    import wave
    import numpy as np
    import voice_bank as VB
    d = Path(tmp_path or tempfile.mkdtemp()) / "pbp"
    d.mkdir(parents=True, exist_ok=True)
    with wave.open(str(d / "hulk hogan.wav"), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes((np.ones((44100, 2)) * 1000).astype(np.int16).tobytes())
    ov = VB.load_overrides(d.parent)
    k = VB.clip_key("pbp", "HULK HOGAN")
    assert k in ov and abs(len(ov[k]) - VB.RATE) < 4
    print("override OK")


def test_announcer_lines():
    import match_harness
    match_harness.setup()
    import play3d
    import ring_announcer as RA
    import voice_bank as VB
    vb = VB.VoiceBank()
    for mode in ("singles", "tag", "cage", "rumble", "triple"):
        try:
            sim, _ = play3d.make_match("hogan", "undertaker", 3, headless=True, mode=mode, cpu_only=True)
        except Exception:
            continue
        calls = RA.intro_calls(sim, title=True)
        assert calls and calls[0].text.startswith("LADIES AND GENTLEMEN")
        for c in calls:
            assert vb.line("ring", c.parts) is not None, f"unvoiced: {c.text}"
    print("announcer OK")


def test_entrance_themes():
    import wave
    import audio3d
    for arch in ("powerhouse", "technician", "showstopper", "brawler", "dirty_heel"):
        f = ROOT / "assets" / "music" / f"theme_{arch}.wav"
        assert f.exists(), f"missing {f.name}: run tools/bake_music.py"
        with wave.open(str(f)) as w:
            secs = w.getnframes() / w.getframerate()
        assert 20.0 < secs < 60.0, (arch, secs)
    a = audio3d.set_entrance_theme("hogan")
    b = audio3d.set_entrance_theme("bret")
    assert a and b and a.startswith("theme_") and a != b
    audio3d.set_entrance_theme(None)
    print("themes OK", a, b)


def test_replay_menu():
    import pygame
    from render3d.renderer import Camera
    from render3d.replay3d import ANGLES, InstantReplay3D
    pygame.init()
    rep = InstantReplay3D()
    cam = Camera(target=(0.0, 0.0, 30.0), azimuth_deg=-62.0, elevation_deg=40.0, half_height=150.0)
    for i in range(600):
        rep.record(cam, [], [{"legend": "hogan", "foot": (float(i), 0.0, 0.0)}], [], None)
    assert len(rep.buf) == rep.MAX_FRAMES == 480
    assert rep.open_menu() and rep.manual and rep.rate == 0.5
    c0 = rep.cursor
    key = lambda k: pygame.event.Event(pygame.KEYDOWN, key=k)  # noqa: E731
    rep.handle_event(key(pygame.K_LEFT))
    assert rep.cursor == c0 - 30
    rep.handle_event(key(pygame.K_UP))
    assert rep.rate == 1.0
    cams = set()
    for _ in ANGLES:
        cam_i, _fr = rep.step(DT)
        cams.add((round(cam_i.azimuth_deg), round(cam_i.elevation_deg)))
        rep.handle_event(key(pygame.K_TAB))
    assert len(cams) == len(ANGLES)
    rep.handle_event(key(pygame.K_SPACE))
    c1 = rep.cursor
    rep.step(DT)
    assert rep.cursor == c1 and rep.hold
    surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
    rep.draw_overlay(surf, 0.0)
    rep.handle_event(key(pygame.K_ESCAPE))
    assert not rep.active and not rep.manual
    print("replay menu OK")


def test_presentation_on_off_same_match():
    import match_harness
    match_harness.setup()
    off = _match(5, present=False)
    on = _match(5, present=True)
    assert off["winner"] is not None, "match not decided"
    assert on["winner"] == off["winner"] and on["ticks"] == off["ticks"], (on["winner"], on["ticks"], off["ticks"])
    assert on["trace"] == off["trace"], "presentation changed the match"
    assert on["wall"] <= off["wall"] * TIME_BUDGET + 4.0, f"on {on['wall']:.1f}s vs off {off['wall']:.1f}s"
    said = on["said"]
    assert said and said[0].startswith("LADIES AND GENTLEMEN"), said[:2]
    assert any(s.startswith("HERE IS YOUR WINNER") for s in said), said[-3:]
    assert len(on["voiced"]) >= 15, f"only {len(on['voiced'])} lines voiced"
    print(f"on/off OK: winner {on['winner']} at {on['ticks']} ticks; on {on['wall']:.1f}s off {off['wall']:.1f}s; "
          f"{len(on['voiced'])} voiced, {on['replays']} replays, {on['near_falls']} near-falls")


def test_skipped_entrance_drops_intros():
    from types import SimpleNamespace
    import present_voice as PV
    w = lambda n, t: SimpleNamespace(name=n, roster_id=n.lower(), team_id=t, role="active")  # noqa: E731
    sim = SimpleNamespace(match_mode="SINGLES", wrestlers=[w("A", 0), w("B", 1)],
                          match=SimpleNamespace(is_victory=False), commentary=None)
    for _ in range(600):
        PV.tick(sim, None, DT)                   # straight to the bell
    assert PV.state(sim).announcer.said == []
    sim2 = SimpleNamespace(match_mode="SINGLES", wrestlers=[w("A", 0), w("B", 1)],
                           match=SimpleNamespace(is_victory=False), commentary=None)
    PV.tick(sim2, None, DT, in_match=False)      # one entrance frame, then skipped
    for _ in range(1200):
        PV.tick(sim2, None, DT)
    assert len(PV.state(sim2).announcer.said) == 1, PV.state(sim2).announcer.said
    print("skipped entrance OK")


def test_near_fall_replay():
    import pygame
    from types import SimpleNamespace
    from render3d.renderer import Camera
    from render3d.replay3d import InstantReplay3D
    pygame.init()
    rep = InstantReplay3D()
    cam = Camera(target=(0.0, 0.0, 30.0), azimuth_deg=-62.0, elevation_deg=40.0, half_height=150.0)
    tel = SimpleNamespace(near_falls_29=0)
    sim = SimpleNamespace(match=SimpleNamespace(is_victory=False, telemetry=tel, banner_text="", banner_timer=0.0))
    for _ in range(200):
        rep.record(cam, [], [], [], None)
        rep.maybe_trigger_from_sim(sim, DT)
    assert not rep.active
    rep.cooldown_s = 5.0                       # even right after another replay
    tel.near_falls_29 = 1
    fired = False
    for _ in range(80):
        rep.record(cam, [], [], [], None)
        fired = rep.maybe_trigger_from_sim(sim, DT) or fired
    assert fired and rep.active and len(rep.clip) == 150 and "NEAR-FALL" in rep.label
    print("near-fall replay OK")


if __name__ == "__main__":
    test_voice_bank_covers_scripts()
    test_override_folder()
    test_announcer_lines()
    test_entrance_themes()
    test_replay_menu()
    test_near_fall_replay()
    test_skipped_entrance_drops_intros()
    test_presentation_on_off_same_match()
    print("WRC9 gate passed")
