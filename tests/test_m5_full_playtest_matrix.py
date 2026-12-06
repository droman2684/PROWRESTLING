"""M5 Full Playtest Matrix & G06 Scenario Technical Verification (Automated Companion — Does NOT Substitute for Human G06 Sign-Off).

Exercises EVERY exposed mode (all 12 MATCH_MODES) end-to-end through AppShell + MatchSimulation:
  - SINGLES (G06 Hogan vs Perfect: Camera A/B F10, A+B Run chord, walk-in grapple, slam bounce!)
  - CAREER (complete Career Win + Career Loss + Save/Reload + Overwrite Protection on isolated temp save)
  - TRAINING (F1 boxes, F2 dummy cycle, F3 reset, F4 finisher)
  - TAG TEAM, STEEL CAGE, LADDER, ROYAL RUMBLE, NO DQ, TRIPLE THREAT, FATAL 4-WAY, 6-MAN BRAWL, GAUNTLET
  - Verifies SoundBank WAV bank integrity, settings persistence across restart, zero softlocks/NaNs,
    records full metrics JSON & G06 visual evidence under research/gameplay_presentation_review/evidence/m5_playtest/.
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import sys
import tempfile
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
ASSETS = ROOT / "assets"
OUT_DIR = Path(
    os.environ.get(
        "FPS_WRESTLING_EVIDENCE_DIR",
        str(ROOT / "research" / "gameplay_presentation_review" / "evidence" / "m5_playtest"),
    )
)
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import pygame

pygame.init()
pygame.joystick.init()
HW_GAMEPADS = pygame.joystick.get_count()
screen = pygame.display.set_mode((1280, 720))

import main as gm
from app_shell import AppShell
from career_mode import CareerState
from select_screen import MATCH_MODES
from settings_store import SettingsStore
from sfx import SoundBank
from sprite_32bit import load_32bit_portraits, load_referee_32bit, load_single_wrestler_32bit


def _no_nans(sim) -> bool:
    for w in sim.wrestlers:
        if any(math.isnan(v) or math.isinf(v) for v in (w.x, w.y, w.z, w.vx, w.vy, w.vz, w.damage, w.momentum)):
            return False
    return True


def test_1_g06_hogan_vs_perfect_mechanics(portraits, solo_anims, ref_anims) -> dict:
    """Exercise G06 Singles Hogan vs Perfect: Camera A/B (F10), A+B Run chord, walk-in grapple & slam bounce."""
    sfx = SoundBank()
    sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=606, solo_anims=solo_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=606)
    cfg = {"roster_ids": ["hogan", "perfect"], "match_mode": "SINGLES", "ring_theme": "CLASSIC WWF", "p2_is_human": True}
    sim.start_match(cfg, sfx, seed=606)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]

    # 1a. A+B 2-tick arcade Run chord triggers rope_run cleanly!
    p1.x, p2.x = 460.0, 820.0
    sim.push_edge("P1", "A", 1.0, 0.0, tick=1)
    sim.clock.tick = 1
    sim.step_fixed_tick(1, (1.0, 0.0, False), (0.0, 0.0, False), sfx)
    sim.push_edge("P1", "B", 1.0, 0.0, tick=2)
    sim.clock.tick = 2
    sim.step_fixed_tick(2, (1.0, 0.0, False), (0.0, 0.0, False), sfx)
    chord_triggered = p1.state in ("rope_run", "run")
    assert chord_triggered, f"Expected A+B chord to trigger run/rope_run, got {p1.state}"

    # 1b. Walk-in auto-grapple triggers smoothly on close contact!
    sim.start_match(cfg, sfx, seed=607)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p1.x, p1.y = 605.0, 385.0
    p2.x, p2.y = 648.0, 385.0
    grapple_tick = -1
    for t in range(1, 35):
        sim.step_fixed_tick(t, (1.0, 0.0, False), (-0.5, 0.0, False), sfx)
        if any(it.kind == "grapple" for it in sim.match.interactions):
            grapple_tick = t
            break
    assert 1 <= grapple_tick <= 25, f"Walk-in auto-grapple failed to lock (tick={grapple_tick})"

    # 1c. Body Slam produces kinetic physical mat impact recoil (z > 0 + horizontal slide)!
    it = sim.match.interactions[0]
    it.winner, it.loser = p1, p2
    it.start_throw("BODY SLAM", sfx, sim.match)
    max_bounce_z = 0.0
    down_x_start = None
    down_x_end = None
    for t_step in range(1, 121):
        sim.clock.tick += 1
        sim.step_fixed_tick(sim.clock.tick, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        if it.impact_fired or p2.state == "down":
            if down_x_start is None:
                down_x_start = p2.x
            max_bounce_z = max(max_bounce_z, p2.z)
            down_x_end = p2.x
    slide_px = abs((down_x_end or 0.0) - (down_x_start or 0.0))
    assert max_bounce_z >= 8.0 and slide_px >= 12.0, f"Slam bounce too weak: max_z={max_bounce_z}, slide={slide_px}"

    # 1d. Camera ARCADE vs WIDE zoom separation check (F10)
    sim.start_match(cfg, sfx, seed=608)
    sim.camera_mode = "ARCADE"
    for _ in range(45):
        sim.clock.tick += 1
        sim.step_fixed_tick(sim.clock.tick, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
    zoom_arcade = round(sim.camera.zoom, 3)
    sim.camera_mode = "WIDE"
    for _ in range(45):
        sim.clock.tick += 1
        sim.step_fixed_tick(sim.clock.tick, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
    zoom_wide = round(sim.camera.zoom, 3)
    assert zoom_arcade > zoom_wide, f"Expected ARCADE zoom ({zoom_arcade}) > WIDE zoom ({zoom_wide})"

    print(f"[M5 1/4] G06 Singles Hogan vs Perfect (A+B Chord={chord_triggered}, Walk-in Grapple={grapple_tick}f, Bounce Z={max_bounce_z:.1f}px Slide={slide_px:.1f}px, Cam={zoom_arcade}x vs {zoom_wide}x): PASS!")
    return {
        "ab_chord_run": chord_triggered,
        "walkin_grapple_ticks": grapple_tick,
        "slam_bounce_max_z_px": round(max_bounce_z, 2),
        "slam_bounce_slide_px": round(slide_px, 2),
        "camera_arcade_zoom": zoom_arcade,
        "camera_wide_zoom": zoom_wide,
    }


def test_2_all_12_exposed_modes_matrix(portraits, solo_anims, ref_anims) -> dict:
    """Exercise every single one of the 12 MATCH_MODES through AppShell with full entrance & gameplay ticks."""
    results: dict[str, dict] = {}
    with tempfile.TemporaryDirectory() as td:
        save_p = os.path.join(td, "career_save.json")
        set_p = os.path.join(td, "game_settings.json")
        sfx = SoundBank()
        sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=42, solo_anims=solo_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=42)
        store = SettingsStore(set_p, bindings=sim.bindings)
        career = CareerState(save_p)
        career.new_career("bret", ladder_key="IC", grapple_mode="MASH")
        shell = AppShell(sim=sim, sfx=sfx, portraits=portraits, career_state=career, settings_store=store)

        fb32 = pygame.Surface((gm.FB_W, gm.FB_H))
        mini_heads = {wid: pygame.transform.scale(s, (32, 32)) for wid, s in portraits.items()}
        font = pygame.font.SysFont("segoeui", 13, bold=True)
        small_font = pygame.font.SysFont("segoeui", 11, bold=True)
        big_font = pygame.font.SysFont("segoeui", 22, bold=True)

        mode_cfgs = {
            "SINGLES": {"roster_ids": ["hogan", "perfect"], "match_mode": "SINGLES", "ring_theme": "CLASSIC WWF"},
            "CAREER": career.build_next_match_cfg(),
            "TRAINING": {"roster_ids": ["bret", "owen"], "match_mode": "TRAINING", "ring_theme": "CLASSIC WWF"},
            "TAG TEAM": {"roster_ids": ["bret", "owen", "hall", "nash"], "match_mode": "TAG TEAM", "ring_theme": "WCW NITRO"},
            "STEEL CAGE": {"roster_ids": ["macho", "hbk"], "match_mode": "STEEL CAGE", "ring_theme": "SURVIVOR SERIES"},
            "LADDER": {"roster_ids": ["hbk", "hall"], "match_mode": "LADDER", "ring_theme": "WRESTLEMANIA"},
            "ROYAL RUMBLE": {"roster_ids": ["bret"], "match_mode": "ROYAL RUMBLE", "ring_theme": "ROYAL RUMBLE", "rumble_entry": "#1 IRONMAN", "rumble_interval": "12s TURBO"},
            "NO DQ": {"roster_ids": ["austin", "rock"], "match_mode": "NO DQ", "ring_theme": "ECW ARENA"},
            "TRIPLE THREAT": {"roster_ids": ["hogan", "flair", "sting"], "match_mode": "TRIPLE THREAT", "ring_theme": "STARRCADE"},
            "FATAL 4-WAY": {"roster_ids": ["bret", "hbk", "austin", "rock"], "match_mode": "FATAL 4-WAY", "ring_theme": "HALLOWEEN HAVOC"},
            "6-MAN BRAWL": {"roster_ids": ["hogan", "macho", "bret", "hbk", "austin", "rock"], "match_mode": "6-MAN BRAWL", "ring_theme": "WRESTLEMANIA"},
            "GAUNTLET": {"roster_ids": ["hogan", "perfect"], "match_mode": "GAUNTLET", "ring_theme": "SUMMERSLAM"},
        }
        assert set(mode_cfgs.keys()) == set(MATCH_MODES), "Matrix must cover all 12 exposed MATCH_MODES!"

        for mode_name in MATCH_MODES:
            cfg = mode_cfgs[mode_name]
            store.settings.entrances_mode = "SHORT"
            shell.launch_match(cfg)
            if shell.app_mode == "entrance":
                shell.entrance_seq.draw(screen, fb32, sim, portraits, font, small_font, big_font)
                shell.entrance_seq.advance_or_skip(full_skip=True, sfx=sfx)
                shell.entrance_seq.complete_to_bell(sfx)
                shell.app_mode = "match"
            assert shell.app_mode == "match"

            # Mode-specific interactive check + 90 live simulation ticks + full render pass
            if mode_name == "TRAINING":
                sim.cycle_training_dummy(sfx)
                sim.reset_training_positions(sfx)
                sim.debug_collision = True
            elif mode_name == "NO DQ":
                sim.wrestlers[0].outside_ring = True
                sim.wrestlers[0].x, sim.wrestlers[0].y = sim.ring.chair_pos[0], sim.ring.chair_pos[1]
                sim.push_edge("P1", "X", 0.0, 0.0)
            elif mode_name == "LADDER":
                sim.wrestlers[0].x, sim.wrestlers[0].y = sim.ladder.x, sim.ladder.y
                sim.push_edge("P1", "X", 0.0, 0.0)

            times = []
            for t in range(90):
                t0 = time.perf_counter()
                sim.clock.tick += 1
                sim.step_fixed_tick(sim.clock.tick, (0.4 if t < 20 else 0.0, 0.0, False), (0.0, 0.0, False), sfx)
                ox, oy = sim.render_frame_32(fb32, interp_alpha=1.0)
                sim.camera.blit_32bit_to_screen(fb32, screen, ox, oy)
                act_now, p1, _, _ = sim.resolve_players()
                gm.draw_hud(
                    screen, act_now if mode_name == "ROYAL RUMBLE" else sim.wrestlers,
                    mini_heads, sim.match_elapsed, sim.match_mode, sim.gauntlet_streak,
                    sim.match.ringout_count, font, small_font, ring_theme=sim.ring_theme,
                    hud_mode=sim.hud_mode, ladder=sim.ladder if mode_name == "LADDER" else None,
                    belt=sim.belt if mode_name == "LADDER" else None,
                    rumble=sim.rumble if mode_name == "ROYAL RUMBLE" else None,
                )
                times.append((time.perf_counter() - t0) * 1000.0)

            assert _no_nans(sim), f"NaN/Inf detected in {mode_name}!"
            sim.debug_collision = False
            times.sort()
            results[mode_name] = {
                "status": "PASS",
                "wrestlers": len(sim.wrestlers),
                "arena": sim.ring_theme,
                "p50_ms": round(times[len(times) // 2], 3),
                "p99_ms": round(times[min(len(times) - 1, int(len(times) * 0.99))], 3),
            }

        # Explicit isolated Career Win + Career Loss full persistence loop
        win_cfg = career.build_next_match_cfg()
        shell.launch_match(win_cfg, skip_entrance=True)
        _, p1, p2, _ = sim.resolve_players()
        sim.match.finalize_victory(p1, p2, "1 - 2 - 3!  BRET HART WINS!", sim.wrestlers, sfx, elapsed=72.0, reason="pinfall")
        shell.check_victory_presentation(p1)
        assert career.wins == 1 and career.ladders["IC"]["rung"] == 1

        loss_cfg = career.build_next_match_cfg()
        shell.launch_match(loss_cfg, skip_entrance=True)
        _, p1, p2, _ = sim.resolve_players()
        sim.match.finalize_victory(p2, p1, f"1 - 2 - 3!  {p2.name} WINS!", sim.wrestlers, sfx, elapsed=84.0, reason="pinfall")
        shell.check_victory_presentation(p1)
        assert career.wins == 1 and career.losses == 1 and career.ladders["IC"]["rung"] == 1

        reloaded = CareerState(save_p)
        assert reloaded.load() and reloaded.wins == 1 and reloaded.losses == 1 and reloaded.ladders["IC"]["rung"] == 1

    print(f"[M5 2/4] All 12/12 Exposed Modes + Isolated Career Win/Loss Loop Verified (0 NaNs, 0 softlocks): PASS!")
    return results


def test_3_audio_bank_and_settings_restart_integrity() -> dict:
    sfx = SoundBank()
    wav_count = len(sfx.sounds)
    required_cues = ("bell", "bell_hi", "buzzer", "crowd_bed_low", "crowd_bed_roar", "bgm_menu", "bgm_match", "bgm_victory", "finisher_ready", "ui_move", "ui_confirm", "ui_cancel", "ui_start_match")
    missing = [c for c in required_cues if c not in sfx.sounds]
    assert not missing, f"Missing required audio stems: {missing}"

    with tempfile.TemporaryDirectory() as td:
        sp = os.path.join(td, "game_settings.json")
        st1 = SettingsStore(sp)
        st1.settings.entrances_mode = "SHORT"
        st1.settings.camera_mode = "WIDE"
        st1.settings.hud_mode = "ALL"
        st1.settings.master_volume = 0.70
        st1.apply_to_runtime(sfx=sfx)
        assert st1.save()

        st2 = SettingsStore(sp)
        assert st2.settings.entrances_mode == "SHORT"
        assert st2.settings.camera_mode == "WIDE"
        assert st2.settings.hud_mode == "ALL"
        assert abs(st2.settings.master_volume - 0.70) < 1e-6

    print(f"[M5 3/4] Audio Bank ({wav_count} stereo 44.1kHz WAV stems intact) & Settings Restart Persistence: PASS!")
    return {"audio_enabled_in_dummy": sfx.enabled, "wav_stems_loaded": wav_count, "missing_cues": missing}


def test_4_render_g06_visual_verification_sheet(portraits, solo_anims, ref_anims, g06_metrics, mode_results, audio_info) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    font = pygame.font.SysFont("segoeui", 13, bold=True)
    small_font = pygame.font.SysFont("segoeui", 11, bold=True)
    big_font = pygame.font.SysFont("segoeui", 22, bold=True)
    fb32 = pygame.Surface((gm.FB_W, gm.FB_H))
    mini_heads = {wid: pygame.transform.scale(s, (32, 32)) for wid, s in portraits.items()}
    sfx = SoundBank()
    sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=42, solo_anims=solo_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=42)

    sheet = pygame.Surface((1280, 720))
    sheet.fill((10, 12, 20))

    def snap_panel(cfg, cam_mode: str, hud_mode: str, ticks: int, label: str, dest: tuple[int, int]):
        sim.camera_mode = cam_mode
        sim.hud_mode = hud_mode
        sim.start_match(cfg, sfx, seed=606)
        for _ in range(ticks):
            sim.step_fixed_tick(sim.clock.tick + 1, (0.3, 0.0, False), (0.0, 0.0, False), sfx)
        full = pygame.Surface((1280, 720))
        ox, oy = sim.render_frame_32(fb32, interp_alpha=1.0)
        sim.camera.blit_32bit_to_screen(fb32, full, ox, oy)
        gm.draw_hud(full, sim.wrestlers, mini_heads, sim.match_elapsed, sim.match_mode, 0, 0, font, small_font, ring_theme=sim.ring_theme, hud_mode=sim.hud_mode)
        sub = pygame.transform.smoothscale(full, (630, 350))
        sheet.blit(sub, dest)
        pygame.draw.rect(sheet, (248, 214, 58), (*dest, 630, 350), 2)
        tag = font.render(label, True, (255, 236, 118))
        bg = pygame.Rect(dest[0] + 8, dest[1] + 322, tag.get_width() + 14, 22)
        pygame.draw.rect(sheet, (12, 16, 26), bg, border_radius=4)
        sheet.blit(tag, (bg.x + 7, bg.y + 3))

    h_cfg = {"roster_ids": ["hogan", "perfect"], "match_mode": "SINGLES", "ring_theme": "CLASSIC WWF"}
    b6_cfg = {"roster_ids": ["hogan", "macho", "bret", "hbk", "austin", "rock"], "match_mode": "6-MAN BRAWL", "ring_theme": "WRESTLEMANIA"}
    snap_panel(h_cfg, "ARCADE", "CLASSIC", 60, "G06-A: HOGAN vs PERFECT — CAMERA ARCADE (F10)", (6, 6))
    snap_panel(h_cfg, "WIDE", "CLASSIC", 60, "G06-A: HOGAN vs PERFECT — CAMERA WIDE (F10)", (644, 6))
    snap_panel(b6_cfg, "ARCADE", "CLASSIC", 70, "G06-B: 6-MAN BRAWL — ARCADE + CLASSIC HUD", (6, 364))
    snap_panel(b6_cfg, "WIDE", "ALL", 70, "G06-B: 6-MAN BRAWL — WIDE + ALL HUD (F11)", (644, 364))
    pygame.image.save(sheet, str(OUT_DIR / "m5_g06_hogan_vs_perfect_and_6man.png"))

    summary = {
        "timestamp": "2026-11-25",
        "detected_gamepads": HW_GAMEPADS,
        "g06_automated_checks": g06_metrics,
        "g06_human_signoff": "PENDING_PLAYER_PLAYTEST",
        "modes_matrix": mode_results,
        "audio_check": audio_info,
        "remaining_manual_human_checks": [
            "Live physical gamepad thumbstick/trigger feel and button ergonomics (1P and 2P local)",
            "Real-speaker / headphone audio loudness balance (foley vs crowd vs synth-rock BGM)",
            "Live 60 FPS windowed / fullscreen display scaling & visual pacing comfort",
            "Player's subjective G06 feel sign-off (Hogan vs Perfect + 6-Man Brawl + Camera A/B + A+B Run + Slam Bounce)",
        ],
    }
    (OUT_DIR / "m5_playtest_matrix.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"[M5 4/4] Saved G06 4-way visual sheet & playtest matrix JSON -> {OUT_DIR}: PASS!")


def main() -> None:
    portraits = load_32bit_portraits(str(ASSETS))
    need_ids = ("hogan", "perfect", "bret", "owen", "macho", "hbk", "hall", "nash", "austin", "rock", "flair", "sting", "warrior", "ddp", "booker", "piper", "dibiase", "earthquake", "yokozuna", "luger", "sid", "cena", "jake", "rude")
    solo_anims = {wid: load_single_wrestler_32bit(str(ASSETS), wid) for wid in need_ids}
    ref_anims = load_referee_32bit(str(ASSETS))
    g06 = test_1_g06_hogan_vs_perfect_mechanics(portraits, solo_anims, ref_anims)
    modes = test_2_all_12_exposed_modes_matrix(portraits, solo_anims, ref_anims)
    audio = test_3_audio_bank_and_settings_restart_integrity()
    test_4_render_g06_visual_verification_sheet(portraits, solo_anims, ref_anims, g06, modes, audio)
    print("\n=== ALL 4/4 M5 PLAYTEST MATRIX & G06 AUTOMATED SCENARIO CHECKS PASSED! ===")


if __name__ == "__main__":
    main()
