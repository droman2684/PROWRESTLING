"""Automated verification gate for Phases 1-4 Competitive Action Match Mechanics."""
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
pygame.display.set_mode((640, 360))

from main import MatchSimulation, SoundBank
from match_action import (
    archetype_of,
    attach_action_director,
    REVERSAL_WINDOW_S,
    REVERSAL_LOCKOUT_S,
    SUB_ROPE_BREAK_PX,
)
from render3d import hud3d


def _make_sim(mode: str = "SINGLES", roster_ids=("hogan", "bret")):
    sfx = SoundBank()
    sim = MatchSimulation(str(ROOT / "assets"))
    sim.start_match(
        {
            "match_mode": mode,
            "roster_ids": list(roster_ids),
            "p2_is_human": False,
        },
        sfx,
        play_start_bell=False,
    )
    return sim, sfx


def test_phase1_reversal_window_and_lockout():
    sim, sfx = _make_sim()
    ad = sim.action_director
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]

    # Mistimed press with no threat -> lockout triggers, no window
    assert not ad.reversals.open_window(p1, has_threat=False)
    assert not ad.reversals.is_window_active(p1)
    assert ad.reversals._get(p1).lockout_t >= REVERSAL_LOCKOUT_S - 0.01

    # Advance past lockout
    ad.reversals.step(REVERSAL_LOCKOUT_S + 0.05)

    # Threat active -> window opens and consumes incoming strike cleanly
    assert ad.reversals.open_window(p1, has_threat=True)
    assert ad.reversals.is_window_active(p1)
    mom_before = p1.momentum
    assert ad.reversals.consume_strike_reversal(sim, p1, p2, sfx)
    assert ad.reversals.total_reversals == 1
    assert p1.momentum > mom_before
    # WRC5.2: the strike is caught and thrown with an authored counter (a stagger only if that can't start)
    it_c = sim.match.interaction_for(p1)
    assert (it_c is not None and it_c.winner is p1 and it_c.loser is p2) or p2.state == "dizzy"
    print("  [PASS] Phase 1: timed reversal window + anti-spam lockout")


def test_phase1_whip_rebound_clash():
    sim, sfx = _make_sim()
    ad = sim.action_director
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p1.x, p1.y = 620.0, 420.0
    p2.x, p2.y = 660.0, 420.0
    p1.state = "rope_rebound"
    p2.state = "punch"
    assert ad.reversals.check_whip_rebound_clash(sim, 1 / 60.0, sfx)
    assert ad.reversals.total_whip_clashes == 1
    assert p1.state == "fall" and p2.state == "fall"
    print("  [PASS] Phase 1: whip-rebound counter clash")


def test_phase2_pin_kickout_tension_bar_and_fighting_spirit():
    sim, sfx = _make_sim()
    ad = sim.action_director
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p1.damage = 75.0
    p1.state = "down"
    p2.x, p2.y = p1.x + 20.0, p1.y
    assert sim.match.try_pin(p2, p1, sfx)
    it = sim.match.active_pin_or_sub()
    assert it is not None and it.kind == "pin"
    it.pin_count = 2  # Simulate dramatic 2.9 near-fall!

    ad.step(sim, 1 / 60.0, (0.0, 0.0), (0.0, 0.0), sfx)
    assert ad.pin_meter.active
    # WRC5.1: one kick-out system, the needle. A press in its green zone at 2 kicks out at 2.9
    assert not ad.on_defensive_press(sim, p1, "A", sfx)          # the watcher takes no presses
    it.pin_lockout = 0.0
    it.pin_cursor = 0.5 * (it.pin_zone_lo + it.pin_zone_hi)
    it.attempt_timed_escape(sfx, sim.match, was_sub=False)
    assert it.done
    ad.step(sim, 1 / 60.0, (0.0, 0.0), (0.0, 0.0), sfx)
    assert ad.pin_meter.near_falls >= 1
    assert ad.pacing.has_fighting_spirit(p1)
    print("  [PASS] Phase 2: needle kick-out at 2.9 counts a near-fall and gives Fighting Spirit")


def test_phase2_submission_rope_crawl_and_rope_break():
    sim, sfx = _make_sim()
    ad = sim.action_director
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p1.damage = 40.0
    p1.state = "down"
    min_x, _ = sim.ring.bounds_at_y(420.0)
    p1.x, p1.y = min_x + SUB_ROPE_BREAK_PX + 14.0, 420.0
    p2.x, p2.y = p1.x + 10.0, 420.0
    from match_manager import Interaction
    it = Interaction("submission", sim.match.paired_anims, sim.match.grapple_mode, rng=sim.match.rng)
    it.actor = p2
    it.victim = p1
    it.anchor_x = p1.x
    it.anchor_y = p1.y
    sim.match.interactions.append(it)
    broke = False
    for _ in range(90):
        ad.step(sim, 1 / 60.0, (-1.0, 0.0), (0.0, 0.0), sfx)
        if ad.sub_crawl.rope_breaks >= 1:
            broke = True
            break
    assert broke, "Submission rope-crawl did not reach ropes for Rope Break"
    print("  [PASS] Phase 2: submission rope-crawl + authentic Rope Break")


def test_phase3_pacing_archetypes_and_stalemate():
    sim, sfx = _make_sim(roster_ids=("hogan", "hbk"))
    ad = sim.action_director
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    assert archetype_of(p1) == "powerhouse"
    assert archetype_of(p2) == "showstopper"

    # Act 1 -> Act 2 -> Act 3 transitions
    p1.damage, p2.damage = 10.0, 10.0
    ad.pacing.step(sim, 0.1)
    assert ad.pacing.act == 1
    p1.damage, p2.damage = 45.0, 40.0
    ad.pacing.step(sim, 0.1)
    assert ad.pacing.act == 2
    p1.damage, p2.damage = 80.0, 75.0
    ad.pacing.step(sim, 0.1)
    assert ad.pacing.act == 3

    # Anti-stalemate pressure ramps after 3.5s without damage
    for _ in range(50):
        ad.pacing.step(sim, 0.1)
    assert ad.pacing.stalemate_pressure >= 0.5
    print("  [PASS] Phase 3: 3-Act pacing, archetypes & anti-stalemate pressure")


def test_phase4_variety_cage_pulldown_and_hud():
    sim, sfx = _make_sim(mode="STEEL CAGE")
    ad = sim.action_director
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]

    # Momentum variety bonus (scaled by CHA rating) vs spam decay
    from ratings import momentum_charisma_mult
    exp_fresh = 1.45 * momentum_charisma_mult(p1)
    m_fresh = ad.variety.record_and_multiplier(p1, "punch")
    assert abs(m_fresh - exp_fresh) < 1e-6
    ad.variety.record_and_multiplier(p1, "punch")
    m_spam = ad.variety.record_and_multiplier(p1, "punch")
    assert abs(m_spam - 0.55) < 1e-6
    m_mix = ad.variety.record_and_multiplier(p1, "kick")
    assert abs(m_mix - exp_fresh) < 1e-6

    # Steel Cage wall pull-down super-slam
    p1.state = "idle"
    p2.state = "cage_climb"
    p2.x, p2.y, p2.z = p1.x + 30.0, p1.y, 48.0
    assert ad.on_defensive_press(sim, p1, "X", sfx)
    assert ad.cage_pulldowns == 1
    assert p2.state == "fall"

    # Broadcast 3D HUD smoke test with pin meter + rope crawl + Fighting Spirit active
    surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
    ad.pin_meter.active = True
    ad.sub_crawl.active = True
    ad.pacing.trigger_fighting_spirit(sim, p1, dur=3.0)
    p1.momentum = 100.0
    hud3d.draw(surf, sim, 1.25)
    print("  [PASS] Phase 4: momentum variety, cage wall pull-down & 3D HUD smoke test")


if __name__ == "__main__":
    print("Running Competitive Action Match Gate (Phases 1-4)...")
    test_phase1_reversal_window_and_lockout()
    test_phase1_whip_rebound_clash()
    test_phase2_pin_kickout_tension_bar_and_fighting_spirit()
    test_phase2_submission_rope_crawl_and_rope_break()
    test_phase3_pacing_archetypes_and_stalemate()
    test_phase4_variety_cage_pulldown_and_hud()
    print("ALL 6 COMPETITIVE ACTION GATES PASSED!")
