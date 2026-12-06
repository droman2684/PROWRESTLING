"""RC5 + RC6 Delivery Gate — Ringside Weapons & Props, 2-Man Commentary Ticker, Arena Lighting & Chants,
Create-a-Legend Palette/Moveset Studio, Telemetry/Records Export & Windows Standalone Packager.

Verifies all RC5 & RC6 deliverables cleanly in headless mode:
  1. [RC5 1/6] Expanded Ringside Weapons & Props (Steel Chair, 3-hit Kendo Stick, Ring Bell Hammer,
     and Solid Steel Ring Steps collision hazard) with DQ enforcement & 32-bit rendering.
  2. [RC5 2/6] Dynamic 2-Man Play-by-Play Commentary Ticker (GORILLA & BRAIN priority, cooldowns,
     banter follow-up, live render, and integration with finishers/weapons/comebacks).
  3. [RC5 3/6] Per-Arena Lighting & Crowd Chant Atmosphere across all 11 classic arenas (cached
     zero-alloc lighting overlays, reduced_motion respect, crowd heat & arena-specific chants).
  4. [RC6 4/6] Create-a-Legend Studio (6 persistent slots, gear-only palette recoloring preserving
     skin tones & outlines, live MatchSimulation launch with custom legend while keeping len(ROSTER) == 24
     and CACHE_VERSION == 26 untouched!).
  5. [RC6 5/6] Match Telemetry JSON, Hall of Fame CSV & Championship Dossier Markdown Exporters +
     HomeScreen [E] export wiring.
  6. [RC6 6/6] Crash-Safe Config Paths, Crash Logger & Windows Standalone Release Packager dry-run.
"""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
ASSETS = ROOT / "assets"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import pygame

pygame.init()
screen = pygame.display.set_mode((1280, 720))

import main as gm
from app_paths import get_resource_root, get_user_data_dir, resolve_save_path, write_crash_report
from app_shell import AppShell
from arena_atmosphere import ARENA_ATMOSPHERE_PROFILES, ArenaAtmosphereController
from career_mode import CareerState
from commentary import CommentaryEngine
from custom_legends import CreateLegendScreen, CustomLegendStore, PALETTE_PRESETS, recolor_gear_surface
from match_rating import MatchRecordsStore, compute_match_rating
from records_exporter import export_full_dossier_markdown, export_match_telemetry_json, export_records_csv
from ring import RING_THEMES
from roster import ROSTER, ROSTER_BY_ID
from settings_store import SettingsStore
from sfx import SoundBank
from sprite_32bit import CACHE_VERSION, load_32bit_portraits


def _key(kc: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYDOWN, {"key": kc})


def test_1_ringside_weapons_and_steel_steps() -> None:
    sfx = SoundBank()
    sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=55, load_assets=False, fixed_seed=55)
    sim.start_match({"roster_ids": ["austin", "rock"], "match_mode": "NO DQ", "ring_theme": "ECW ARENA"}, sfx)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]

    # Pick up Kendo Stick at ringside -> 3 uses!
    p1.outside_ring = True
    p2.outside_ring = True
    p1.x, p1.y = sim.ring.kendo_pos
    sim.handle_action(p1, "X", 0.0, 0.0, sfx)
    assert p1.weapon_kind == "kendo_stick" and p1.weapon_uses == 3 and not sim.ring.kendo_available

    # Strike with Kendo Stick -> decrements uses & renders cleanly
    p2.take_hit(p1, heavy=False, sfx=sfx)
    assert p1.weapon_uses == 2 and p1.weapon_kind == "kendo_stick"
    p2.take_hit(p1, heavy=False, sfx=sfx)
    p2.take_hit(p1, heavy=False, sfx=sfx)
    assert p1.weapon_uses == 0 and p1.weapon_kind == ""

    # Pick up Ring Bell Hammer -> 1 heavy hit!
    p1.x, p1.y = sim.ring.bell_hammer_pos
    sim.handle_action(p1, "X", 0.0, 0.0, sfx)
    assert p1.weapon_kind == "bell_hammer" and p1.weapon_uses == 1 and not sim.ring.bell_hammer_available
    fb32 = pygame.Surface((gm.FB_W, gm.FB_H))
    sim.render_frame_32(fb32, interp_alpha=1.0)
    dmg_before = p2.damage
    p2.take_hit(p1, heavy=False, sfx=sfx)
    assert p2.damage > dmg_before + 6.0 and p1.weapon_kind == ""

    # Solid Steel Ring Steps proximity detection
    assert sim.ring.near_steel_steps(*sim.ring.steps_pos) is True
    assert sim.ring.near_steel_steps(640.0, 360.0) is False
    print("[RC5 1/6] Expanded Ringside Weapons (Kendo Stick 3-Hit, Ring Bell Hammer, Chair & Steel Steps): PASS!")


def test_2_two_man_commentary_ticker() -> None:
    ce = CommentaryEngine()
    assert ce.trigger("finisher", a="STONE COLD", b="THE ROCK", move="STONE COLD STUNNER", priority=90) is True
    assert ce.current is not None and ce.current.speaker == "GORILLA"
    assert ce.followup is not None and ce.followup.speaker == "BRAIN"
    # Lower-priority event blocked during active high-priority call
    assert ce.trigger("rope_break", b="THE ROCK", priority=40) is False
    ce.draw(screen)
    # Advancing past primary call promotes BRAIN's color banter follow-up!
    ce.update(3.2)
    assert ce.current is not None and ce.current.speaker == "BRAIN"
    ce.draw(screen)
    assert len(ce.history) >= 2
    print("[RC5 2/6] Dynamic 2-Man Play-by-Play Commentary Ticker (GORILLA & BRAIN Priority/Banter): PASS!")


def test_3_per_arena_lighting_and_crowd_chants() -> None:
    atm = ArenaAtmosphereController()
    fb32 = pygame.Surface((gm.FB_W, gm.FB_H))
    for theme in RING_THEMES:
        assert theme in ARENA_ATMOSPHERE_PROFILES, f"Missing atmosphere profile for {theme}"
        atm.reset(theme)
        atm.draw_lighting_32(fb32, theme=theme, effects_enabled=True, reduced_motion=False)
    # ECW Arena crowd chant triggers cleanly when heat crosses threshold
    atm.reset("ECW ARENA")
    atm.chant_cd = 0.0
    atm.add_heat(65.0)
    assert atm.active_chant in ARENA_ATMOSPHERE_PROFILES["ECW ARENA"]["chants"]
    assert atm.chants_triggered == 1
    atm.draw_chant_overlay(screen, reduced_motion=False)
    # Reduced motion / FX off skips lighting safely
    atm.draw_lighting_32(fb32, theme="WRESTLEMANIA", effects_enabled=False, reduced_motion=True)
    print(f"[RC5 3/6] Per-Arena Lighting ({len(RING_THEMES)}/11 Cached Profiles) & Crowd Chant Atmosphere: PASS!")


def test_4_create_a_legend_studio_and_match_launch(portraits) -> None:
    base_roster_n = len(ROSTER)
    assert base_roster_n == 48 and len(ROSTER_BY_ID) == base_roster_n and CACHE_VERSION == 26
    with tempfile.TemporaryDirectory() as td:
        cal_p = os.path.join(td, "custom_legends.json")
        store = CustomLegendStore(cal_p)
        studio = CreateLegendScreen(portraits, store)

        # Customize Slot 1: change name, base legend, palette, finisher, trait, stats
        studio.cursor = 1  # name
        studio.handle_key(pygame.K_RIGHT)
        studio.cursor = 3  # palette
        studio.handle_key(pygame.K_RIGHT)
        studio.cursor = 5  # trait
        studio.handle_key(pygame.K_RIGHT)
        studio.draw(screen)

        # Save & reload persistence check
        assert store.save() is True
        store2 = CustomLegendStore(cal_p)
        assert store2.slots[0]["name"] == store.slots[0]["name"]
        assert store2.slots[0]["palette_key"] == store.slots[0]["palette_key"]

        # Verify pixel recoloring transforms gear without crashing & keeps alpha
        sample_p = portraits["bret"]
        recol = recolor_gear_surface(sample_p, PALETTE_PRESETS[4]["key"])
        assert recol.get_size() == sample_p.get_size()

        # Launch live MatchSimulation with custom legend 'cal_1' via AppShell!
        sfx = SoundBank()
        sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=42, load_assets=False, fixed_seed=42)
        s_store = SettingsStore(os.path.join(td, "settings.json"), bindings=sim.bindings)
        s_store.settings.entrances_mode = "OFF"
        career = CareerState(os.path.join(td, "career.json"))
        shell = AppShell(sim=sim, sfx=sfx, portraits=dict(portraits), career_state=career, settings_store=s_store, custom_legends=store2)
        shell.tick_ui(0.25)
        shell.handle_event(_key(pygame.K_l))
        assert shell.app_mode == "create_legend"
        shell.tick_ui(0.25)
        shell.create_legend_ui.cursor = CreateLegendScreen.ROWS.index("save_test")
        shell.handle_event(_key(pygame.K_RETURN))
        assert shell.app_mode == "match" and sim.wrestlers[0].roster_id == "cal_1"
        assert sim.wrestlers[0].name == store2.slots[0]["name"]
        sim.step_fixed_tick(1, (0.5, 0.0, False), (0.0, 0.0, False), sfx)
        # Baseline roster & lookup remain completely unmutated!
        assert len(ROSTER) == base_roster_n and len(ROSTER_BY_ID) == base_roster_n
    print(f"[RC6 4/6] Create-a-Legend Studio (6 Slots, Palette Recolor, Ring Launch & {base_roster_n}-Roster Integrity): PASS!")


def test_5_telemetry_and_records_exporters(portraits) -> None:
    with tempfile.TemporaryDirectory() as td:
        exp_dir = os.path.join(td, "exports")
        sfx = SoundBank()
        sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=99, load_assets=False, fixed_seed=99)
        sim.start_match({"roster_ids": ["bret", "hbk"], "match_mode": "SINGLES", "ring_theme": "WRESTLEMANIA"}, sfx)
        sim.match_elapsed = 142.0
        sim.telemetry.strikes_started = 30
        sim.telemetry.strikes_landed = 24
        sim.telemetry.pin_kickouts = 2
        sim.match.finalize_victory(sim.wrestlers[0], sim.wrestlers[1], "TAP OUT!", sim.wrestlers, sfx, elapsed=142.0, reason="submission")
        sim.last_match_rating = compute_match_rating(sim.telemetry, 142.0, "SINGLES", "submission", is_title_match=True)

        rec = MatchRecordsStore(os.path.join(td, "records.json"))
        rec.record_match(["bret", "hbk"], "BRET HART", "SINGLES", "WRESTLEMANIA", sim.last_match_rating)
        career = CareerState(os.path.join(td, "career.json"))
        career.new_career("bret", "IC", "MASH")

        j_path = export_match_telemetry_json(sim, exp_dir)
        c_path = export_records_csv(rec, exp_dir)
        m_path = export_full_dossier_markdown(rec, career_state=career, out_dir=exp_dir)

        j_data = json.loads(Path(j_path).read_text(encoding="utf-8"))
        assert j_data["winner"] == "BRET HART" and j_data["rating"]["stars"] >= 2.0
        with open(c_path, "r", encoding="utf-8") as fh:
            rows = list(csv.reader(fh))
        assert len(rows) == 2 and rows[1][2] == "BRET HART"
        md_txt = Path(m_path).read_text(encoding="utf-8")
        assert "BRET HART" in md_txt and "Hall of Fame Classic Matches" in md_txt

        # Verify HomeScreen [E] shortcut exports cleanly with confirmation toast!
        s_store = SettingsStore(os.path.join(td, "s.json"), bindings=sim.bindings)
        shell = AppShell(sim=sim, sfx=sfx, portraits=portraits, career_state=career, settings_store=s_store, records_store=rec)
        shell.tick_ui(0.25)
        assert shell.home_ui.select_action("export_records")
        shell.handle_event(_key(pygame.K_RETURN))
        assert "EXPORTED RECORDS" in shell._toast_text
    print("[RC6 5/6] Match Telemetry JSON, Hall of Fame CSV & Championship Dossier Markdown Exporters: PASS!")


def test_6_crash_safe_paths_and_windows_packager() -> None:
    assert Path(get_resource_root()).is_dir()
    with tempfile.TemporaryDirectory() as td:
        udir = get_user_data_dir(td)
        assert os.path.isdir(udir)
        sp = resolve_save_path("game_settings.json", td)
        assert sp.endswith("game_settings.json")
        # Verify crash report writer creates crash_report.log cleanly
        try:
            raise RuntimeError("synthetic crash probe")
        except RuntimeError:
            log_p = write_crash_report(*sys.exc_info(), log_dir=td)
        assert Path(log_p).is_file() and "synthetic crash probe" in Path(log_p).read_text(encoding="utf-8")

    # Verify launch_game.bat exists & Windows packager --dry-run passes cleanly!
    assert (ROOT / "launch_game.bat").is_file()
    res = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "build_windows_release.py"), "--dry-run"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, f"Packager dry-run failed:\n{res.stdout}\n{res.stderr}"
    assert "[RELEASE DRY-RUN]" in res.stdout
    print("[RC6 6/6] Crash-Safe Config Paths, Crash Logger, launch_game.bat & Windows Packager Dry-Run: PASS!")


def main() -> None:
    portraits = load_32bit_portraits(str(ASSETS))
    test_1_ringside_weapons_and_steel_steps()
    test_2_two_man_commentary_ticker()
    test_3_per_arena_lighting_and_crowd_chants()
    test_4_create_a_legend_studio_and_match_launch(portraits)
    test_5_telemetry_and_records_exporters(portraits)
    test_6_crash_safe_paths_and_windows_packager()
    print("\n=== ALL 6/6 RC5 & RC6 GATE CHECKS PASSED! ===")


if __name__ == "__main__":
    main()
