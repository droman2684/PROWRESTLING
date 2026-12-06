"""Automated verification gate for 5-Archetype Direction + A/B/X Move Sets & Pause Move List UI."""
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

from moves import MOVE_DEFS, resolve_grapple_move
from movesets import (
    ARCHETYPE_LABELS,
    GRAPPLE_MOVES,
    RUNNING_STRIKES,
    STANDING_STRIKES,
    pause_movelist_rows,
    resolve_directional_grapple,
    resolve_directional_strike,
    wrestler_archetype,
)
from render3d import strikes as SK


def test_all_five_archetype_tables_valid():
    for arch in ARCHETYPE_LABELS:
        for btn in ("A", "B"):
            for d in ("neutral", "toward", "away", "side"):
                mid = STANDING_STRIKES[arch][btn][d]
                assert mid in SK.STRIKE_LIBRARY, f"Invalid strike {arch}/{btn}/{d}: {mid}"
        for btn in ("A", "B", "X"):
            rmid = RUNNING_STRIKES[arch][btn]
            assert rmid in SK.STRIKE_LIBRARY, f"Invalid running strike {arch}/{btn}: {rmid}"
            for d in ("neutral", "toward", "away", "side"):
                gmv = GRAPPLE_MOVES[arch][btn][d]
                assert gmv in MOVE_DEFS, f"Invalid grapple move {arch}/{btn}/{d}: {gmv}"
    print("  [PASS] 1. All 5 archetype directional tables resolve to valid 3D strikes & grapple MOVE_DEFS")


def test_directional_dispatch_strikes_and_grapples():
    # Powerhouse vs Technician vs Showstopper vs Brawler vs Dirty Heel distinctness
    assert wrestler_archetype("hogan") == "powerhouse"
    assert wrestler_archetype("bret") == "technician"
    assert wrestler_archetype("hbk") == "showstopper"
    assert wrestler_archetype("razor") == "brawler"
    assert wrestler_archetype("flair") == "dirty_heel"

    # Standing directional strikes via strikes.py
    assert SK.select_punch_move(0, legend="hogan", direction="toward") == "forearm_smash"
    assert SK.select_punch_move(0, legend="bret", direction="toward") == "backhand_chop"
    assert SK.select_punch_move(0, legend="hbk", direction="side") == "open_hand_slap"
    assert SK.select_kick_move(legend="hbk", direction="toward") == "roundhouse_kick"
    assert SK.select_kick_move(legend="hogan", direction="side") == "low_kick"

    # Directional grapples via moves.resolve_grapple_move
    assert resolve_grapple_move("A", 1.0, 0.0, wrestler_id="hogan") == "SCOOP POWERSLAM"
    assert resolve_grapple_move("X", -1.0, 0.0, wrestler_id="bret") == "GERMAN SUPLEX"
    assert resolve_grapple_move("A", 1.0, 0.0, wrestler_id="flair") == "EYE RAKE"
    assert resolve_grapple_move("X", -1.0, 0.0, wrestler_id="flair") == "BACK DROP"
    assert resolve_grapple_move("B", 0.0, 1.0, wrestler_id="hogan") == "SIDEWALK SLAM"
    print("  [PASS] 2. Directional A/B/X strike & grapple dispatch verified across all 5 archetypes")


def test_pause_movelist_ui_smoke():
    import exhibition3d as EX
    legends = [{"id": lid, "name": lid.upper(), "nickname": "LEGEND"} for lid in ("hogan", "bret", "hbk", "razor", "flair")]
    menu = EX.Menu(legends, {}, {})
    surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
    for lid in ("hogan", "bret", "hbk", "razor", "flair"):
        lbl, rows = pause_movelist_rows(lid)
        assert len(rows) == 6
        menu.draw_pause(surf, 1, "NORMAL", "NORMAL", free_play=True, show_movelist=True, p1_id=lid, p1_name=lid.upper())
    print("  [PASS] 3. Pause Menu Move List overlay rendered cleanly for all 5 archetypes")


if __name__ == "__main__":
    print("Running 5-Archetype Directional Move Sets Gate...")
    test_all_five_archetype_tables_valid()
    test_directional_dispatch_strikes_and_grapples()
    test_pause_movelist_ui_smoke()
    print("ALL 3 ARCHETYPE MOVESETS GATES PASSED!")
