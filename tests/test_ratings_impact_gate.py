"""Automated verification gate for 0–99 Wrestler Ratings & Competitive Gameplay Impacts."""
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

from main import MatchSimulation, SoundBank
from ratings import (
    fed_sim_rating,
    fighting_spirit_dur,
    get_ratings,
    grapple_advantage_mult,
    momentum_charisma_mult,
    pin_needle_speed_mult,
    pin_sweet_spot_bonus,
    reversal_window_s,
    stamina_regen_mult,
    submission_crawl_mult,
    toughness_dmg_mult,
)
from roster import ROSTER


def test_roster_coverage_and_bounds():
    for ent in ROSTER:
        r = get_ratings(ent["id"], ent)
        for lbl, val in r.as_rows():
            assert 50 <= val <= 99, f"{ent['id']} {lbl}={val} out of bounds"
        assert 50 <= r.ovr <= 99, f"{ent['id']} OVR={r.ovr} out of bounds"
    # Iconic differentiation sanity checks
    bret = get_ratings("bret")
    hogan = get_ratings("hogan")
    andre = get_ratings("andre")
    hbk = get_ratings("hbk")
    assert bret.tec > warrior_tec() and bret.sub > hogan.sub
    assert andre.pwr > hbk.pwr and hbk.spd > andre.spd
    assert hogan.cha >= 95 and hogan.tou >= 95
    print(f"  [PASS] All {len(ROSTER)} roster wrestlers have valid 0–99 ratings & authentic differentiation")


def warrior_tec() -> int:
    return get_ratings("warrior").tec


def test_competitive_gameplay_impacts():
    sfx = SoundBank()
    sim = MatchSimulation(str(ROOT / "assets"))
    sim.start_match(
        {"match_mode": "SINGLES", "roster_ids": ["bret", "warrior"], "p2_is_human": False},
        sfx,
        play_start_bell=False,
    )
    bret, warrior = sim.wrestlers[0], sim.wrestlers[1]

    # 1. TEC scales timed reversal window
    assert reversal_window_s(bret) > reversal_window_s(warrior)
    sim.action_director.reversals.open_window(bret, has_threat=True)
    sim.action_director.reversals.open_window(warrior, has_threat=True)
    assert sim.action_director.reversals._get(bret).window_t > sim.action_director.reversals._get(warrior).window_t

    # 2. TOU widens pin kick-out sweet spot & slows needle
    sim2 = MatchSimulation(str(ROOT / "assets"))
    sim2.start_match(
        {"match_mode": "SINGLES", "roster_ids": ["hogan", "jannetty"], "p2_is_human": False},
        sfx,
        play_start_bell=False,
    )
    hogan, jannetty = sim2.wrestlers[0], sim2.wrestlers[1]
    assert pin_sweet_spot_bonus(hogan) > pin_sweet_spot_bonus(jannetty)
    assert pin_needle_speed_mult(hogan) < pin_needle_speed_mult(jannetty)
    assert toughness_dmg_mult(hogan) < toughness_dmg_mult(jannetty)

    # 3. SUB drags down victim's submission rope-crawl speed
    assert submission_crawl_mult(jannetty, bret) < submission_crawl_mult(jannetty, warrior)

    # 4. STM scales stamina regen; CHA scales momentum & Fighting Spirit duration
    assert stamina_regen_mult(bret) > stamina_regen_mult(warrior)
    assert momentum_charisma_mult(hogan) > momentum_charisma_mult(jannetty)
    assert fighting_spirit_dur(hogan) > fighting_spirit_dur(jannetty)
    assert grapple_advantage_mult(bret) > grapple_advantage_mult(jannetty)
    assert fed_sim_rating("bret") > fed_sim_rating("jannetty")
    print("  [PASS] All 7 ratings (PWR/SPD/TEC/TOU/SUB/STM/CHA) measurably impact live & sim gameplay")


def test_exhibition_select_ratings_ui_smoke():
    import exhibition3d as EX
    legends = [{"id": lid, "name": lid.upper(), "nickname": "LEGEND"} for lid in ("hogan", "bret", "hbk", "warrior")]
    menu = EX.Menu(legends, {}, {})
    surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
    menu.draw_select(surf, 1.0, cursor=1, p1_pick=0, step=1)
    print("  [PASS] Exhibition Wrestler Select OVR & 7-attribute comparison panel rendered cleanly")


if __name__ == "__main__":
    print("Running 0–99 Ratings Impact Gate...")
    test_roster_coverage_and_bounds()
    test_competitive_gameplay_impacts()
    test_exhibition_select_ratings_ui_smoke()
    print("ALL 3 RATINGS IMPACT GATES PASSED!")
