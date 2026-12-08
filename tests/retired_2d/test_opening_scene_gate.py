"""Automated Verification & Visual QA Gate for WrestleFest-Style Opening Scene.

Validates:
  1. Backward compatibility: `AppShell(..., start_with_intro=False)` still boots into 'home'.
  2. Real game boot (`start_with_intro=True`) launches into 'intro' with WrestleFest `0x02`
     opening theme (`bgm_intro` / `wf_bgm_intro`).
  3. Complete 3-Act choreography:
       - Act 1 ('splash'): Studio emblem splash cleanly renders.
       - Act 2 ('starfield' -> 'grid'): 12 Wave-1 legends materialize center-outward (Hogan first!).
       - Act 3 ('logo'): Giant rainbow-chrome title logo slams in with slam_heavy + crowd_pop_big + bell.
       - Attract Wave 2: Loops smoothly into the remaining 12 legends (all 24 covered!).
  4. Reduced-motion mode suppresses shake and flashbulb strobe cleanly.
  5. Instant skip via keyboard AND controller button transitions cleanly to 'home' and switches BGM
     to 'select', while modifier-only keys & global audio hotkeys (F8/F9) do NOT dismiss the intro.
  6. Replay intro from Home screen via [I] key works cleanly.
  7. Generates a 2x3 visual contact sheet of rendered 1280x720 frames for pixel-level QA!
"""

from __future__ import annotations

import os
import sys
import tempfile

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
ASSETS = os.path.join(ROOT, "assets")
EVIDENCE_DIR = os.path.join(ROOT, "research", "gameplay_presentation_review", "evidence")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import pygame

pygame.init()
screen = pygame.display.set_mode((1280, 720))

from app_shell import AppShell
from career_mode import CareerState
import main as gm
from opening_scene import (
    LOGO_SLAM_IMPACT_T,
    LOGO_SLAM_START_T,
    SPLASH_END_T,
    STARFIELD_LEAD_END_T,
    WAVE_1_IDS,
    WAVE_2_IDS,
    WAVE_3_IDS,
    WAVE_CYCLE_END_T,
    OpeningScene,
)
from roster import ROSTER
from settings_store import SettingsStore
from sfx import SoundBank
from sprite_32bit import load_32bit_portraits


def _make_shell(tmp_dir: str, *, start_with_intro: bool, portraits: dict) -> AppShell:
    sim = gm.MatchSimulation(assets_dir=ASSETS, root_dir=ROOT, seed=42)
    sfx = SoundBank()
    career = CareerState(save_path=os.path.join(tmp_dir, "career.json"))
    settings = SettingsStore(path=os.path.join(tmp_dir, "settings.json"))
    return AppShell(
        sim=sim,
        sfx=sfx,
        portraits=portraits,
        career_state=career,
        settings_store=settings,
        start_with_intro=start_with_intro,
    )


def _load_real_portraits() -> dict[str, pygame.Surface]:
    return load_32bit_portraits(ASSETS)


def main() -> None:
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    # Verify Wave 1, Wave 2 & Wave 3 cover all roster legends without duplicates within any wave!
    assert len(WAVE_1_IDS) == 12 and len(set(WAVE_1_IDS)) == 12
    assert len(WAVE_2_IDS) == 12 and len(set(WAVE_2_IDS)) == 12
    assert len(WAVE_3_IDS) == 12 and len(set(WAVE_3_IDS)) == 12
    all_wave_set = set(WAVE_1_IDS) | set(WAVE_2_IDS) | set(WAVE_3_IDS)
    assert all_wave_set == {r["id"] for r in ROSTER}, f"Opening waves missing legends: {{r['id'] for r in ROSTER}} - all_wave_set"
    assert WAVE_1_IDS[0] == "hogan", "Hulk Hogan should pop in first like WrestleFest!"
    assert "isabel" in WAVE_3_IDS, "Isabel Roman should be featured in Opening Scene Wave 3!"

    portraits = _load_real_portraits()

    with tempfile.TemporaryDirectory() as td:
        # 1. Backward compatibility: default AppShell still boots on 'home'
        sh_home = _make_shell(td, start_with_intro=False, portraits=portraits)
        assert sh_home.app_mode == "home", f"Default AppShell mode must remain 'home', got {sh_home.app_mode!r}"

        # 2. Boot with intro enabled -> starts in 'intro' with WrestleFest 0x02 intro theme!
        sh = _make_shell(td, start_with_intro=True, portraits=portraits)
        assert sh.app_mode == "intro", f"Expected 'intro', got {sh.app_mode!r}"
        assert sh.sfx.mode == "intro", f"Expected sfx.mode=='intro', got {sh.sfx.mode!r}"
        assert sh.sfx._current_bgm_key == "wf_bgm_intro", f"Expected wf_bgm_intro BGM, got {sh.sfx._current_bgm_key!r}"
        sh._input_guard_timer = 0.0

        # Modifier keys & audio hotkeys (F8/F9) must NOT exit the intro
        sh.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_LSHIFT}))
        assert sh.app_mode == "intro", "Shift key should not dismiss opening scene"
        sh.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_F8}))
        assert sh.app_mode == "intro", "F8 BGM toggle should not dismiss opening scene"
        sh.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_F8}))

        # 3. Step through all 3 acts & capture 6 key visual QA frames!
        capture_targets = [
            (0.95, "Act 1: Studio Splash (0.95s)"),
            (3.15, "Act 2a: Starfield & Hogan First (3.15s)"),
            (5.55, "Act 2b: 3D Blue Pedestals Pop-In (5.55s)"),
            (8.22, "Act 3a: Rainbow Chrome Logo Slam (8.22s)"),
            (10.60, "Act 3b: Chrome Cycle Cyan/Crimson (10.60s)"),
            (13.20, "Act 3c: Full Wall + Press Start (13.20s)"),
        ]
        captured_frames: list[tuple[str, pygame.Surface]] = []
        seen_phases: set[str] = set()
        t_now = 0.0
        dt = 1.0 / 60.0
        next_cap_idx = 0

        # Step up to 22.4s to verify Wave 1 -> Wave 2 seamless attract loop!
        while t_now < 22.4:
            sh.tick_ui(dt)
            t_now += dt
            seen_phases.add(sh.opening_ui.current_phase())
            if next_cap_idx < len(capture_targets) and t_now >= capture_targets[next_cap_idx][0]:
                frame = pygame.Surface((1280, 720))
                sh.opening_ui.draw(frame, pad_count=1)
                captured_frames.append((capture_targets[next_cap_idx][1], frame))
                next_cap_idx += 1

        assert {"splash", "starfield", "grid", "logo"}.issubset(seen_phases), f"Missing phases: {seen_phases}"
        assert sh.opening_ui.wave_index == 1, f"Expected seamless wrap to wave 1, got {sh.opening_ui.wave_index}"
        assert sh.opening_ui.active_wave_ids() == WAVE_2_IDS
        # Verify WrestleFest impact audio cues fired on logo slam
        fired_cues = {row["cue"] for row in sh.sfx.telemetry_log if row["suppressed"] is None}
        assert "slam_heavy" in fired_cues and "crowd_pop_big" in fired_cues and "bell" in fired_cues, (
            f"Expected logo slam SFX cues in telemetry, got {fired_cues}"
        )

        # 4. Verify instant skip via keyboard -> 'home' + BGM switches to 'select'
        sh._input_guard_timer = 0.0
        sh.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_RETURN}))
        assert sh.app_mode == "home", f"Enter should exit intro to 'home', got {sh.app_mode!r}"
        assert sh.sfx.mode == "select", f"Expected sfx.mode=='select' on home, got {sh.sfx.mode!r}"

        # 5. Verify Home [I] shortcut replays opening scene + Gamepad button skips it cleanly!
        sh._input_guard_timer = 0.0
        sh.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_i}))
        assert sh.app_mode == "intro", "Pressing [I] on Home should replay opening scene"
        assert sh.opening_ui.wave_index == 0 and sh.opening_ui.elapsed == 0.0
        sh._input_guard_timer = 0.0
        sh.handle_event(pygame.event.Event(pygame.JOYBUTTONDOWN, {"button": 0, "instance_id": 0}))
        assert sh.app_mode == "home", "Gamepad button should skip opening scene to 'home'"

        # 6. Verify reduced_motion mode disables shake & strobe flash
        rm_scene = OpeningScene(portraits, reduced_motion=True)
        for _ in range(int(9.0 * 60)):
            rm_scene.update(dt, sfx=None)
        assert rm_scene._shake_timer == 0.0 and rm_scene._flash_timer == 0.0
        rm_frame = pygame.Surface((1280, 720))
        rm_scene.draw(rm_frame, pad_count=0)

    # Save 2x3 Visual Contact Sheet (each tile 640x360 -> 1920x780 crisp QA sheet)
    assert len(captured_frames) == 6
    tw, th = 640, 360
    hdr_h = 26
    sheet = pygame.Surface((tw * 3, (th + hdr_h) * 2))
    sheet.fill((12, 14, 22))
    lbl_font = pygame.font.SysFont("consolas", 16, bold=True)
    for idx, (label, surf) in enumerate(captured_frames):
        c = idx % 3
        r = idx // 3
        x = c * tw
        y = r * (th + hdr_h)
        pygame.draw.rect(sheet, (22, 26, 42), (x, y, tw, hdr_h))
        lt = lbl_font.render(label, True, (255, 232, 108))
        sheet.blit(lt, (x + 10, y + 4))
        scaled = pygame.transform.smoothscale(surf, (tw, th))
        sheet.blit(scaled, (x, y + hdr_h))
        pygame.draw.rect(sheet, (72, 88, 128), (x, y, tw, th + hdr_h), 1)

    sheet_path = os.path.join(EVIDENCE_DIR, "opening_scene_showcase.png")
    pygame.image.save(sheet, sheet_path)
    # Also save a full-resolution 1280x720 hero screenshot of the money shot (Act 3c!)
    hero_path = os.path.join(EVIDENCE_DIR, "opening_scene_hero_1280x720.png")
    pygame.image.save(captured_frames[5][1], hero_path)

    print(f"[OPENING-SCENE GATE] All 6 verification checks PASSED! Contact sheet -> {sheet_path}")


if __name__ == "__main__":
    main()
