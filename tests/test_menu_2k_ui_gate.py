"""RC1 Gate: WWE 2K25/2K26 Broadcast Match Card, WWE 2K17 7-Day Calendar & Unified Studio Menus."""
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


def _load_real_art(legends):
    """Load cached live hero cut-outs & cards when present so visual audit matches the live app."""
    cache = ROOT / "build" / "live" / "cache"
    heroes, cards = {}, {}
    for e in legends:
        lid = e["id"]
        hp = cache / f"hero_{lid}.png"
        cp = cache / f"card_{lid}.png"
        if hp.exists():
            try:
                heroes[lid] = pygame.image.load(str(hp))
            except Exception:
                pass
        if cp.exists():
            try:
                cards[lid] = pygame.image.load(str(cp))
            except Exception:
                pass
    return cards, heroes


def main() -> None:
    legends = EX._setup()
    cards, heroes = _load_real_art(legends)
    menu = EX.Menu(legends, cards, heroes)
    out_dir = ROOT / "screenshots" / "ui_audit"   # WRC2: gate output stays out of tracked docs
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Title screen (2K broadcast stage + dual featured heroes + crimson highlight)
    s_title = pygame.Surface((1280, 720), pygame.SRCALPHA)
    menu.featured = ["hogan", "macho"]
    menu.draw_title(s_title, 1.0, cursor=2, mouse_pos=(640, 360))
    assert "main_tile" in {z.action for z in menu.hits.zones()}
    pygame.image.save(s_title, str(out_dir / "rc1_title_2k.png"))

    # 2. Federation 1v1 Title Match Card (WWE 2K25/2K26 horizontal carousel + stage heroes + belt)
    ids = [e["id"] for e in legends]
    fst = FED.new_federation(ids)
    fst.card[0].mode = "singles"
    fst.card[0].p1 = "hogan"
    fst.card[0].p2 = "macho"
    fst.card[0].title_id = "world"
    if len(fst.card) >= 2:
        fst.card[1].mode = "tag"
        fst.card[1].p1 = "bret"
        fst.card[1].p1_partner = "owen"
        fst.card[1].p2 = "hbk"
        fst.card[1].p2_partner = "perfect"
        fst.card[1].title_id = "tag"

    s_card1 = pygame.Surface((1280, 720), pygame.SRCALPHA)
    menu.draw_fed_hub(s_card1, 1.0, fst, slot_cursor=0, tab=0, mouse_pos=(640, 200))
    acts0 = {z.action for z in menu.hits.zones()}
    for need in ("fed_tab", "fed_select_slot", "fed_play1", "fed_edit", "fed_sim",
                 "fed_set_entrances", "fed_change_wrestler", "edit_mode", "edit_title"):
        assert need in acts0, f"Tab 0 missing hitzone {need}"
    pygame.image.save(s_card1, str(out_dir / "rc1_fed_card_1v1.png"))

    # 3. Federation 2v2 Tag Team Match Card (WWE 2K26 4-hero showcase)
    s_card2 = pygame.Surface((1280, 720), pygame.SRCALPHA)
    menu.draw_fed_hub(s_card2, 1.0, fst, slot_cursor=1, tab=0, mouse_pos=(640, 200))
    pygame.image.save(s_card2, str(out_dir / "rc1_fed_card_2v2.png"))

    # 4. Federation Calendar (WWE 2K17 7-day MON-SUN grid + 12 month pills + Rivalries & Unread News dock)
    s_cal = pygame.Surface((1280, 720), pygame.SRCALPHA)
    menu.draw_fed_hub(s_cal, 1.0, fst, slot_cursor=0, tab=4, mouse_pos=(200, 200), almanac_month=3)
    cal_acts = [z.action for z in menu.hits.zones()]
    assert cal_acts.count("fed_almanac_month") == 12, f"Expected 12 month buttons, got {cal_acts.count('fed_almanac_month')}"
    for need in ("fed_almanac_step", "fed_ppv_ring_cycle", "fed_prebook_world", "fed_prebook_feud", "fed_prebook_tag"):
        assert need in cal_acts, f"Tab 4 Calendar missing hitzone {need}"
    pygame.image.save(s_cal, str(out_dir / "rc1_fed_calendar_2k17.png"))

    print("ALL RC1 2K MENU & CALENDAR UI GATES PASSED!")


if __name__ == "__main__":
    main()
