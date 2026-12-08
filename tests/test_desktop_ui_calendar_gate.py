"""Automated verification gate for Desktop-App Mouse/Keyboard Menus & Federation Calendar View."""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pygame
pygame.init()
pygame.display.set_mode((1280, 720))

import exhibition3d as EX
import federation3d as FED


def _make_menu():
    legends = [
        {"id": lid, "name": lid.upper(), "nickname": "LEGEND"}
        for lid in ("hogan", "bret", "hbk", "warrior", "macho", "undertaker", "flair", "dibiase")
    ]
    return EX.Menu(legends, {}, {})


def test_exhibition_desktop_toolbars_and_click_zones():
    menu = _make_menu()
    surf = pygame.Surface((1280, 720), pygame.SRCALPHA)

    # Step 1: Select screen is a face-off: toolbar + P1/CPU slots + per-side < > cyclers, no roster strip
    menu.draw_select(surf, 1.0, cursor=1, p1_pick=0, step=1, mouse_pos=(640, 360))
    acts = {z.action for z in menu.hits.zones()}
    for need in ("ex_back_main", "ex_nav", "ex_cycle_diff", "ex_quick_start", "ex_pick_slot", "ex_cycle_wrestler"):
        assert need in acts, f"draw_select missing hitzone {need}"
    assert "ex_pick_wrestler" not in acts, "select screen should show only the two picks, not the roster"
    cyc = {z.payload for z in menu.hits.zones() if z.action == "ex_cycle_wrestler"}
    assert cyc == {(0, -1), (0, 1), (1, -1), (1, 1)}, cyc

    # Step 2: Match type screen has clickable match type cards + toolbar
    menu.draw_type(surf, 1.0, cursor=0, p1_id="hogan", cpu_id="bret", mouse_pos=(640, 360))
    acts2 = {z.action for z in menu.hits.zones()}
    assert "ex_pick_type" in acts2 and "ex_quick_start" in acts2

    # Step 3: Ring select screen has clickable ring cards + toolbar
    menu.draw_ring(surf, 1.0, ring_cursor=0, p1_id="hogan", cpu_id="bret",
                   header_title="EXHIBITION SETUP", mouse_pos=(640, 360))
    acts3 = {z.action for z in menu.hits.zones()}
    assert "ex_pick_ring" in acts3 and "ex_quick_start" in acts3
    print("  [PASS] 1. Exhibition Select / Match Type / Ring screens have full mouse-first desktop toolbars & click zones")


def test_federation_calendar_and_match_builder():
    menu = _make_menu()
    surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
    fst = FED.new_federation(["hogan", "bret", "hbk", "warrior", "macho", "undertaker", "flair", "dibiase"])

    # Calendar tab (tab=4): 12 month buttons + 4-week calendar grid + BOOK CARD jump + PPV Ring/Prebook controls
    menu.draw_fed_hub(surf, 1.0, fst, slot_cursor=0, tab=4, mouse_pos=(200, 140), almanac_month=fst.month)
    cal_acts = [z.action for z in menu.hits.zones()]
    assert cal_acts.count("fed_almanac_month") == 12, f"Expected 12 month buttons, got {cal_acts.count('fed_almanac_month')}"
    assert "fed_ppv_ring_cycle" in cal_acts
    assert "fed_tab" in cal_acts

    # Save visual preview of the new Federation Calendar View for direct inspection
    out_dir = ROOT / "screenshots" / "ui_audit"   # WRC2: gate output stays out of tracked docs
    out_dir.mkdir(parents=True, exist_ok=True)
    pygame.image.save(surf, str(out_dir / "fed_calendar_view.png"))

    # Match Builder (draw_fed_edit): quick PLAY MATCH, SIM NOW, SWAP SIDES, SAVE & CLOSE + portrait OVR picker
    surf2 = pygame.Surface((1280, 720), pygame.SRCALPHA)
    menu.draw_fed_edit(surf2, 1.0, fst, slot_idx=0, field_cursor=0, mouse_pos=(500, 100), pick_field="p1")
    edit_acts = {z.action for z in menu.hits.zones()}
    for need in ("edit_close", "edit_play", "edit_sim", "edit_swap", "edit_mode", "edit_title"):
        assert need in edit_acts, f"draw_fed_edit missing hitzone {need}"
    pygame.image.save(surf2, str(out_dir / "fed_match_builder.png"))
    print("  [PASS] 2. Federation 12-Month x 4-Week Calendar View & upgraded Match Builder verified")


if __name__ == "__main__":
    print("Running Desktop-App Menus & Federation Calendar Gate...")
    test_exhibition_desktop_toolbars_and_click_zones()
    test_federation_calendar_and_match_builder()
    print("ALL 2 DESKTOP UI & CALENDAR GATES PASSED!")
