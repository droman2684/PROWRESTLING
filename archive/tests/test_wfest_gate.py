"""Phase 5 Acceptance Gate for WWF WrestleFest (src/wfest/)."""
from __future__ import annotations

import os
import sys
import time
from fractions import Fraction
from pathlib import Path

import pygame

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from wfest.ai import compute_ai_input
from wfest.audio import ArcadeAudio
from wfest.combat import InputState, SemanticEvent
from wfest.reference import DEFAULT_ROM_PATH, LOGICAL_H, LOGICAL_W, REF_FPS, resolve_wrestler
from wfest.render import ArcadeRenderer, present_integer_scaled
from wfest.replay import ReplayScript
from wfest.rom_assets import AssetBank
from wfest.rumble import create_rumble_match, step_rumble
from wfest.scenes import SceneController
from wfest.tag import create_tag_match, step_tag


def _init_headless() -> None:
    pygame.init()
    if pygame.display.get_surface() is None:
        pygame.display.set_mode((640, 480))


def test_clock_and_integer_scaling() -> None:
    _init_headless()
    assert REF_FPS == Fraction(15625, 272)
    assert LOGICAL_W == 320 and LOGICAL_H == 240
    logical = pygame.Surface((LOGICAL_W, LOGICAL_H))
    logical.fill((20, 40, 200))
    target = pygame.Surface((1280, 720))
    present_integer_scaled(logical, target)
    # 3x scale = 960x720 centered at x=160, y=0 -> letterbox (0,0) is black, (640,360) is blue
    assert target.get_at((0, 0))[:3] == (0, 0, 0)
    assert target.get_at((640, 360))[:3] == (20, 40, 200)


def test_missing_rom_fallback_and_extended_roster() -> None:
    _init_headless()
    bank = AssetBank.load(rom_path=Path("Z:/definitely_missing_wwfwfest.zip"), verify_hash=True, use_cache=False)
    assert bank.rom_loaded is False
    assert bank.ring_bg.get_size() == (320, 240)
    assert "hogan" in bank.sprites and "idle" in bank.sprites["hogan"]
    assert "idle" in bank.ref_sprites
    assert resolve_wrestler("Yokozuna").key == "earthquake"
    assert resolve_wrestler("Bret Hart").key == "perfect"


def test_rom_assets_and_scene_flow() -> None:
    _init_headless()
    bank = AssetBank.load(rom_path=DEFAULT_ROM_PATH, verify_hash=True)
    if DEFAULT_ROM_PATH.is_file():
        assert bank.rom_loaded is True
    renderer = ArcadeRenderer(bank)
    sc = SceneController(bank, renderer)

    assert sc.render().get_size() == (640, 480)
    sc.step(InputState(start_pressed=True))
    assert sc.stage == "game_select"
    assert sc.render().get_size() == (640, 480)

    sc.step(InputState(btn1_pressed=True))
    assert sc.stage == "player_select"
    assert sc.render().get_size() == (640, 480)

    sc.step(InputState(btn1_pressed=True))
    assert sc.stage == "entrance"
    assert sc.render().get_size() == (640, 480)

    for _ in range(140):
        sc.step(InputState())
    assert sc.stage == "match"
    assert sc.match is not None
    assert sc.render().get_size() == (640, 480)


def test_rumble_6_wrestlers_and_elimination() -> None:
    _init_headless()
    bank = AssetBank.load(rom_path=DEFAULT_ROM_PATH, verify_hash=False)
    renderer = ArcadeRenderer(bank)
    m = create_rumble_match(player_picks=["hogan"], seed=42, total_entrants=8, initial_in_ring=6)
    assert len([w for w in m.wrestlers if not w.eliminated]) == 6

    times_ms: list[float] = []
    for _ in range(180):
        t0 = time.perf_counter()
        inps = {w.uid: compute_ai_input(m, w) for w in m.wrestlers}
        step_rumble(m, inps)
        renderer.render_match(m)
        times_ms.append((time.perf_counter() - t0) * 1000.0)

    times_ms.sort()
    p99 = times_ms[int(len(times_ms) * 0.99)]
    assert p99 < 16.0, f"p99 tick+render too slow: {p99:.2f}ms"

    # Force over-the-top-rope elimination condition
    victim = m.wrestlers[1]
    victim.action = "slam_hit"
    victim.x = 42.0
    victim.vx = -3.0
    step_rumble(m, {w.uid: InputState() for w in m.wrestlers})
    assert victim.eliminated is True
    assert any(ev.kind == "eliminated" for ev in m.events)


def test_tag_match_pinfall_and_getup_overlay() -> None:
    _init_headless()
    bank = AssetBank.load(rom_path=None)
    renderer = ArcadeRenderer(bank)
    m = create_tag_match(team_a=["slaughter", "hogan"], team_b=["smash", "crush"], seed=7)

    # Human downed with low HP -> GET UP! overlay renders cleanly
    m.wrestlers[0].hp = 15
    m.wrestlers[0].action = "downed"
    m.wrestlers[0].getup_needed = 8
    surf = renderer.render_match(m)
    assert surf.get_size() == (640, 480)

    # Pinfall count 1..2..3
    m.wrestlers[0].action = "idle"
    m.wrestlers[2].hp = 5
    m.wrestlers[2].action = "downed"
    m.wrestlers[0].x = m.wrestlers[2].x
    m.wrestlers[0].y = m.wrestlers[2].y
    step_tag(m, {1: InputState(btn2_pressed=True, btn2=True)})
    assert m.active_pin == (1, 3)

    for _ in range(200):
        if m.match_over:
            break
        step_tag(m, {1: InputState(), 3: InputState()})
    assert m.match_over is True
    assert m.pin_count == 3


def test_deterministic_replay_and_audio_dedup() -> None:
    frames = [
        {1: InputState(dx=1, btn1_pressed=(i % 15 == 0), btn1=(i % 15 == 0))}
        for i in range(120)
    ]
    _, h1 = ReplayScript(mode="rumble", seed=1991, picks=["hogan"], frames=frames).run()
    _, h2 = ReplayScript(mode="rumble", seed=1991, picks=["hogan"], frames=frames).run()
    assert h1 == h2

    audio = ArcadeAudio(enabled=False)
    assert audio.play_event(SemanticEvent(tick=10, kind="hit")) is True
    assert audio.play_event(SemanticEvent(tick=10, kind="hit")) is False
    assert audio.play_event(SemanticEvent(tick=12, kind="hit")) is False
    assert audio.play_event(SemanticEvent(tick=15, kind="hit")) is True


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"[PASS] {name}")
    print("ALL WFEST GATE CHECKS PASSED")
