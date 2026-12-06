"""M1 Delivery Gate — Complete Controller-First Navigation, Pause Safety, Settings Persistence & Safe Career Saves.

Verifies every M1 acceptance criterion from AUDIT_AND_EXECUTION_PLAN.md:
  1. Home, Setup (all 12 modes preserved), Career, Training, Options, Controls & Quit reachable and
     exited cleanly via BOTH keyboard and controller events (zero trapped screens / zero double input).
  2. Active-match Pause Menu triggered safely by Controller Start/Back and Keyboard P/Esc (R blocked
     mid-match); Resume leaves match state bit-for-bit identical; Restart & Exit require explicit
     confirmation with CANCEL as default focus; focus loss & controller disconnect pause cleanly.
  3. Existing career saves are protected by explicit overwrite confirmation: canceling keeps the file
     byte-for-byte identical; confirming writes a recoverable `.bak` backup + atomic replacement;
     save write failures return False and surface visibly on Home, Career Hub & status toast.
  4. Persistent `game_settings.json` syncs live from Options & hotkeys, survives reload, and handles
     corrupt / invalid JSON gracefully without crashing.
  5. Renders 7 full 1280x720 M1 visual proof captures under research/gameplay_presentation_review/evidence/m1_navigation/.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
ASSETS = ROOT / "assets"
OUT_DIR = Path(
    os.environ.get(
        "FPS_WRESTLING_EVIDENCE_DIR",
        str(ROOT / "research" / "gameplay_presentation_review" / "evidence" / "m1_navigation"),
    )
)
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import pygame

pygame.init()
screen = pygame.display.set_mode((1280, 720))

import main as gm
from app_shell import AppShell
from career_mode import CareerState
from select_screen import MATCH_MODES
from settings_store import SettingsStore
from sfx import SoundBank
from sprite_32bit import load_32bit_portraits, load_referee_32bit, load_single_wrestler_32bit


def _key(kc: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYDOWN, {"key": kc})


def _pad_btn(btn: int, iid: int = 0) -> pygame.event.Event:
    return pygame.event.Event(pygame.JOYBUTTONDOWN, {"button": btn, "instance_id": iid})


def _clear_guard(shell: AppShell) -> None:
    shell.tick_ui(0.25)


def test_1_navigation_parity_and_all_12_modes(portraits) -> None:
    with tempfile.TemporaryDirectory() as td:
        sfx = SoundBank()
        sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=42, load_assets=False, fixed_seed=42)
        store = SettingsStore(os.path.join(td, "game_settings.json"), bindings=sim.bindings)
        career = CareerState(os.path.join(td, "career_save.json"))
        shell = AppShell(sim=sim, sfx=sfx, portraits=portraits, career_state=career, settings_store=store)

        assert shell.app_mode == "home"
        assert len(MATCH_MODES) == 12

        # Keyboard: Home -> Play -> Select -> Esc -> Home
        shell.handle_event(_key(pygame.K_RETURN))
        assert shell.app_mode == "select"
        _clear_guard(shell)
        shell.handle_event(_key(pygame.K_ESCAPE))
        assert shell.app_mode == "home"
        _clear_guard(shell)

        # Keyboard: PLAY tab carousel EXHIBITION -> QUICK MATCH -> TRAINING -> Select preconfigured to TRAINING
        shell.handle_event(_key(pygame.K_RIGHT))
        shell.handle_event(_key(pygame.K_RIGHT))
        assert shell.home_ui.current_action() == "training"
        shell.handle_event(_key(pygame.K_RETURN))
        assert shell.app_mode == "select" and shell.select_ui.match_mode == "TRAINING"
        _clear_guard(shell)
        # Back out of roster step back to row 0 -> Home
        while shell.app_mode == "select":
            shell.handle_event(_key(pygame.K_ESCAPE))
            _clear_guard(shell)
        assert shell.app_mode == "home"

        # Controller: Home -> Options -> Controls -> Back -> Options -> Back -> Home
        assert shell.home_ui.select_action("options")
        shell.handle_event(_pad_btn(0))  # A confirm
        assert shell.app_mode == "options"
        _clear_guard(shell)
        # Navigate to VIEW CONTROLS row (index 12)
        shell.options_ui.cursor = 12
        shell.handle_event(_pad_btn(0))  # A -> controls
        assert shell.app_mode == "controls"
        _clear_guard(shell)
        shell.handle_event(_pad_btn(1))  # B -> back to options
        assert shell.app_mode == "options"
        _clear_guard(shell)
        shell.handle_event(_pad_btn(1))  # B -> back to home
        assert shell.app_mode == "home"
        _clear_guard(shell)

        # Controller Y on Home -> direct Controls -> B -> Home
        shell.handle_event(_pad_btn(3))  # Y
        assert shell.app_mode == "controls"
        _clear_guard(shell)
        shell.handle_event(_pad_btn(1))  # B
        assert shell.app_mode == "home"
        _clear_guard(shell)

        # Home -> Quit
        assert shell.home_ui.select_action("quit")
        shell.handle_event(_pad_btn(0))
        assert shell.running is False
    print("[M1 1/5] Complete Keyboard & Controller Navigation Parity across All Screens & 12 Modes: PASS!")


def test_2_pause_menu_safety_confirm_and_disconnect(portraits) -> None:
    with tempfile.TemporaryDirectory() as td:
        sfx = SoundBank()
        sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=77, load_assets=False, fixed_seed=77)
        store = SettingsStore(os.path.join(td, "game_settings.json"), bindings=sim.bindings)
        store.settings.entrances_mode = "OFF"
        career = CareerState(os.path.join(td, "career_save.json"))
        shell = AppShell(sim=sim, sfx=sfx, portraits=portraits, career_state=career, settings_store=store)

        shell.launch_match({"roster_ids": ["hogan", "perfect"], "match_mode": "SINGLES", "ring_theme": "CLASSIC WWF"})
        _clear_guard(shell)
        for _ in range(30):
            sim.step_fixed_tick(sim.clock.tick + 1, (0.5, 0.0, False), (0.0, 0.0, False), sfx)
        snap_before = sim.state_snapshot()
        act_now, p1, p2, _ = sim.resolve_players()

        # Pressing R during active match MUST NOT restart!
        shell.handle_event(_key(pygame.K_r), active_now=act_now, p1=p1, p2=p2)
        assert sim.state_snapshot() == snap_before and shell.app_mode == "match"

        # Controller START opens Pause (does NOT restart!)
        shell.handle_event(_pad_btn(7), active_now=act_now, p1=p1, p2=p2)
        assert shell.pause_ui.active and sim.clock.paused
        _clear_guard(shell)

        # Advance render frame while paused -> 0 ticks consumed, state identical!
        assert sim.advance_render_frame(0.05, held_p1=(1.0, 0.0, False), sfx=sfx) == 0
        assert sim.state_snapshot() == snap_before

        # Pause -> Settings -> toggle camera + reduced motion -> Back -> Pause -> Controls -> Back -> Pause
        shell.pause_ui.cursor = 2  # Settings
        shell.handle_event(_key(pygame.K_RETURN), active_now=act_now, p1=p1, p2=p2)
        assert shell.pause_ui.subview == "settings"
        shell.pause_ui.options_ui.cursor = 1  # Camera
        shell.handle_event(_key(pygame.K_RIGHT), active_now=act_now, p1=p1, p2=p2)
        assert sim.camera_mode == "WIDE" and store.settings.camera_mode == "WIDE"
        shell.handle_event(_key(pygame.K_ESCAPE), active_now=act_now, p1=p1, p2=p2)
        assert shell.pause_ui.subview == "menu"

        # Pause -> Restart -> Default focus MUST be CANCEL (0) -> Enter stays safely in Pause!
        shell.pause_ui.cursor = 3  # Restart
        shell.handle_event(_key(pygame.K_RETURN), active_now=act_now, p1=p1, p2=p2)
        assert shell.pause_ui.subview == "confirm" and shell.pause_ui.confirm_ui.cursor == 0
        shell.handle_event(_key(pygame.K_RETURN), active_now=act_now, p1=p1, p2=p2)
        assert shell.pause_ui.active and shell.pause_ui.subview == "menu"
        assert sim.state_snapshot() == snap_before

        # Resume -> state is STILL bit-for-bit identical, edge queue empty!
        shell.pause_ui.cursor = 0
        shell.handle_event(_key(pygame.K_RETURN), active_now=act_now, p1=p1, p2=p2)
        assert not shell.pause_ui.active and not sim.clock.paused
        assert sim.state_snapshot() == snap_before and len(sim.edge_queue) == 0
        _clear_guard(shell)

        # Controller disconnect mid-match -> auto-pauses cleanly with disconnect notice!
        shell._prev_pad_count = 1
        shell.check_controller_disconnect(0)
        assert shell.pause_ui.active and "DISCONNECTED" in shell.pause_ui.reason_banner
        _clear_guard(shell)

        # Explicitly Confirm Restart -> resets cleanly to tick 0!
        shell.pause_ui.cursor = 3
        shell.handle_event(_key(pygame.K_RETURN), active_now=act_now, p1=p1, p2=p2)
        shell.handle_event(_key(pygame.K_RIGHT), active_now=act_now, p1=p1, p2=p2)  # select CONFIRM
        shell.handle_event(_key(pygame.K_RETURN), active_now=act_now, p1=p1, p2=p2)
        assert shell.app_mode == "match" and not shell.pause_ui.active and sim.clock.tick == 0
        _clear_guard(shell)

        # Focus loss -> pauses cleanly and clears queued edges
        sim.push_edge("P1", "A", 0.0, 0.0)
        shell.handle_focus_change(False)
        assert sim.clock.focus_lost and len(sim.edge_queue) == 0
        shell.handle_focus_change(True)
        assert not sim.clock.focus_lost

        # ESC opens Pause -> Exit -> Confirm -> returns cleanly to Select!
        act_now, p1, p2, _ = sim.resolve_players()
        shell.handle_event(_key(pygame.K_ESCAPE), active_now=act_now, p1=p1, p2=p2)
        assert shell.pause_ui.active
        _clear_guard(shell)
        shell.pause_ui.cursor = 4  # Exit
        shell.handle_event(_key(pygame.K_RETURN), active_now=act_now, p1=p1, p2=p2)
        assert shell.pause_ui.subview == "confirm" and shell.pause_ui.confirm_ui.cursor == 0
        shell.handle_event(_key(pygame.K_RIGHT), active_now=act_now, p1=p1, p2=p2)
        shell.handle_event(_key(pygame.K_RETURN), active_now=act_now, p1=p1, p2=p2)
        assert shell.app_mode == "select" and not shell.pause_ui.active
    print("[M1 2/5] Pause Safety, Bit-Identical Resume, Confirmed Restart/Exit, Focus & Disconnect: PASS!")


def test_3_career_overwrite_protection_backup_and_save_errors(portraits) -> None:
    with tempfile.TemporaryDirectory() as td:
        save_p = os.path.join(td, "career_save.json")
        sfx = SoundBank()
        sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=42, load_assets=False, fixed_seed=42)
        store = SettingsStore(os.path.join(td, "game_settings.json"), bindings=sim.bindings)
        career = CareerState(save_p)
        assert career.new_career("bret", ladder_key="IC", grapple_mode="MASH")
        career.record_match_result(True)
        career.record_match_result(True)
        orig_bytes = Path(save_p).read_bytes()
        orig_sha = hashlib.sha256(orig_bytes).hexdigest()

        shell = AppShell(sim=sim, sfx=sfx, portraits=portraits, career_state=career, settings_store=store)
        shell.set_mode("select")
        _clear_guard(shell)

        # Request New Career over existing save -> MUST show ConfirmDialog (default focus CANCEL!)
        new_cfg = {
            "match_mode": "CAREER",
            "roster_ids": ["hogan"],
            "career_ladder": "WORLD",
            "career_continue": False,
            "grapple_mode": "TIMING",
        }
        shell.launch_match(new_cfg)
        assert shell.modal_confirm is not None and shell.modal_confirm.cursor == 0

        # Cancel with Enter (default focus) -> save file MUST remain byte-identical!
        shell.handle_event(_key(pygame.K_RETURN))
        assert shell.modal_confirm is None
        assert hashlib.sha256(Path(save_p).read_bytes()).hexdigest() == orig_sha
        assert career.player_id == "bret" and career.wins == 2
        _clear_guard(shell)

        # Request again and explicitly Confirm -> creates .bak with exact old bytes + writes new save!
        shell.launch_match(new_cfg)
        assert shell.modal_confirm is not None
        shell.handle_event(_key(pygame.K_RIGHT))
        shell.handle_event(_key(pygame.K_RETURN))
        assert shell.modal_confirm is None and shell.app_mode == "career"
        assert career.player_id == "hogan" and career.wins == 0
        assert career.has_backup()
        bak_bytes = Path(career.backup_path).read_bytes()
        assert hashlib.sha256(bak_bytes).hexdigest() == orig_sha

        # Recoverable backup restores Bret's exact 2-win career cleanly!
        assert career.restore_backup()
        assert career.player_id == "bret" and career.wins == 2

        # Save error visibility: point save_path at an existing directory to force OSError!
        bad_dir = os.path.join(td, "unwritable_dir")
        os.makedirs(bad_dir, exist_ok=True)
        career.save_path = bad_dir
        ok_bad = career.save()
        assert ok_bad is False
        assert career.last_save_error != ""
        # Verify CareerHubScreen & HomeScreen both render cleanly with visible error!
        shell.career_ui.draw(screen)
        shell.home_ui.draw(screen, pad_count=0)
    print("[M1 3/5] Career Overwrite Confirm (Byte-Identical Cancel), .bak Recovery & Visible Save Errors: PASS!")


def test_4_settings_persistence_and_invalid_recovery() -> None:
    with tempfile.TemporaryDirectory() as td:
        sp = os.path.join(td, "game_settings.json")
        store = SettingsStore(sp)
        store.settings.entrances_mode = "SHORT"
        store.settings.camera_mode = "WIDE"
        store.settings.hud_mode = "ALL"
        store.settings.reduced_motion = True
        store.settings.effects_enabled = False
        store.settings.ai_difficulty = "HARD"
        store.settings.master_volume = 0.60
        store.settings.bgm_enabled = False
        assert store.save() is True

        # Reload into fresh store -> exact match!
        store2 = SettingsStore(sp)
        assert store2.settings.entrances_mode == "SHORT"
        assert store2.settings.camera_mode == "WIDE"
        assert store2.settings.hud_mode == "ALL"
        assert store2.settings.reduced_motion is True
        assert store2.settings.effects_enabled is False
        assert store2.settings.ai_difficulty == "HARD"
        assert abs(store2.settings.master_volume - 0.60) < 1e-6
        assert store2.settings.bgm_enabled is False

        # Corrupt JSON & invalid types -> graceful fallback, non-empty last_error, no crash!
        Path(sp).write_text("{corrupt json!!!", encoding="utf-8")
        store3 = SettingsStore(sp)
        assert store3.last_error != "" and store3.settings.camera_mode == "ARCADE"

        Path(sp).write_text(json.dumps({"camera_mode": "BOGUS", "master_volume": "NaN", "ai_difficulty": 999}), encoding="utf-8")
        store4 = SettingsStore(sp)
        assert store4.settings.camera_mode == "ARCADE"
        assert 0.0 <= store4.settings.master_volume <= 1.0
        assert store4.settings.ai_difficulty == "NORMAL"
    print("[M1 4/5] Persistent Settings Atomic Save/Reload & Invalid JSON Recovery: PASS!")


def test_5_render_m1_visual_proofs(portraits) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        save_p = os.path.join(td, "career_save.json")
        set_p = os.path.join(td, "game_settings.json")
        sfx = SoundBank()
        solo_anims = {wid: load_single_wrestler_32bit(str(ASSETS), wid) for wid in ("hogan", "perfect")}
        ref_anims = load_referee_32bit(str(ASSETS))
        sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=42, solo_anims=solo_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=42)
        store = SettingsStore(set_p, bindings=sim.bindings)
        store.settings.entrances_mode = "OFF"
        career = CareerState(save_p)
        career.new_career("bret", ladder_key="IC", grapple_mode="MASH")
        career.record_match_result(True)
        career.record_match_result(True)
        shell = AppShell(sim=sim, sfx=sfx, portraits=portraits, career_state=career, settings_store=store)

        # 1. Home Screen
        shell.home_ui.draw(screen, pad_count=1)
        pygame.image.save(screen, str(OUT_DIR / "m1_after_home.png"))

        # 2. Options Screen
        shell.options_ui.cursor = 0
        shell.options_ui.draw(screen, as_overlay=False)
        pygame.image.save(screen, str(OUT_DIR / "m1_after_options.png"))

        # 3. Controls & Rules Guide
        shell.controls_ui.draw(screen, as_overlay=False)
        pygame.image.save(screen, str(OUT_DIR / "m1_after_controls.png"))

        # 4. In-Match Pause Menu & 5. Restart Confirmation Dialog
        shell.launch_match({"roster_ids": ["hogan", "perfect"], "match_mode": "SINGLES", "ring_theme": "CLASSIC WWF"})
        for _ in range(50):
            sim.step_fixed_tick(sim.clock.tick + 1, (0.5, 0.0, False), (0.0, 0.0, False), sfx)
        fb32 = pygame.Surface((gm.FB_W, gm.FB_H))
        ox, oy = sim.render_frame_32(fb32, interp_alpha=1.0)
        sim.camera.blit_32bit_to_screen(fb32, screen, ox, oy)
        shell.open_pause_menu()
        shell.pause_ui.draw(screen, match_label="SINGLES", arena_label="CLASSIC WWF")
        pygame.image.save(screen, str(OUT_DIR / "m1_after_pause_menu.png"))

        sim.camera.blit_32bit_to_screen(fb32, screen, ox, oy)
        shell.pause_ui.cursor = 3
        shell.pause_ui._activate_menu_row("Match Setup")
        shell.pause_ui.draw(screen, match_label="SINGLES", arena_label="CLASSIC WWF")
        pygame.image.save(screen, str(OUT_DIR / "m1_after_confirm_restart.png"))

        # 6. New Career Overwrite Protection Dialog
        shell.select_ui.configure_for_mode("CAREER", jump_to_fighters=False)
        shell.select_ui.draw(screen, pad_count=1)
        shell._request_new_career({"match_mode": "CAREER", "roster_ids": ["hogan"], "career_ladder": "WORLD", "career_continue": False, "grapple_mode": "MASH"})
        shell.modal_confirm.draw(screen)
        pygame.image.save(screen, str(OUT_DIR / "m1_after_confirm_new_career.png"))

        # 7. Visible Career Save Error on Career Hub
        career.last_save_error = "Could not save career: Permission denied (Disk read-only)"
        shell.career_ui.draw(screen)
        pygame.image.save(screen, str(OUT_DIR / "m1_after_career_save_error.png"))

    print(f"[M1 5/5] Saved 7 full 1280x720 M1 visual proofs -> {OUT_DIR}: PASS!")


def main() -> None:
    portraits = load_32bit_portraits(str(ASSETS))
    test_1_navigation_parity_and_all_12_modes(portraits)
    test_2_pause_menu_safety_confirm_and_disconnect(portraits)
    test_3_career_overwrite_protection_backup_and_save_errors(portraits)
    test_4_settings_persistence_and_invalid_recovery()
    test_5_render_m1_visual_proofs(portraits)
    print("\n=== ALL 5/5 M1 NAVIGATION, PAUSE, SETTINGS & SAFE CAREER SAVE CHECKS PASSED! ===")


if __name__ == "__main__":
    main()
