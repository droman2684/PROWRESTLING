"""AAA-2 Gate: Next-Gen Combat Depth, Physics, 360° Ref AI & 4-Sided Ringside Payoffs."""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import pygame


def test_aaa2_combat_physics_ref() -> None:
    pygame.init()
    import prototype as PR
    import play3d
    import chain_wrestling as CW
    import sim_grapple as SG
    from referee import Referee
    from sim_style import SquareRing, CENTER_X, CENTER_Y, APRON_HALF, FLOOR_HALF

    PR.install()

    # 1. 75% Signature -> 100% Finisher Two-Stage Climax + fixed lockup_hint(defender, attacker)
    sim, sfx = play3d.make_match("bret", "vader", 21, headless=True, mode="singles")
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p1.x, p1.y = CENTER_X - 30.0, CENTER_Y
    p2.x, p2.y = CENTER_X + 30.0, CENTER_Y
    p2.damage = 0.0
    hints_bret = PR.lockup_hint(p2, p1)
    hints_vader = PR.lockup_hint(p1, p2)
    assert dict(hints_bret)["->+A/B/X"] != dict(hints_vader)["->+A/B/X"], "lockup_hint must respect attacker archetype for TA"

    p1.momentum = 80.0
    assert PR.is_signature_ready(p1) is True
    assert PR.signature_move_for(p1) == "BACKBREAKER"
    p2.state = "dizzy"
    kind_sig, _ = PR.filter_action(sim, p1, "X")
    assert kind_sig == "signature_move", f"Expected signature_move at 80 mom on dizzy foe, got {kind_sig}"
    sim.handle_action(p1, "X", 0.0, 0.0, sfx)
    assert p1.momentum == 100.0, "Signature move must unlock 100% Finisher Ready!"

    # 2. Paired Mid-Move Counter Map + Shock Roll-Up flag on Finisher reversal
    from match_manager import Interaction
    it = Interaction("grapple", sim.match.paired_anims, sim.match.grapple_mode, rng=sim.match.rng)
    it.p1, it.p2 = p1, p2
    it.winner, it.loser = p1, p2
    it.phase = "throw"
    it.move_name = "POWERBOMB"
    it.timer = 0.12
    assert PR.try_lift_reversal(it, p2, sfx) is True
    assert it.move_name == "BACK DROP", f"Expected paired counter BACK DROP for POWERBOMB, got {it.move_name}"

    it2 = Interaction("grapple", sim.match.paired_anims, sim.match.grapple_mode, rng=sim.match.rng)
    it2.p1, it2.p2 = p1, p2
    it2.winner, it2.loser = p1, p2
    it2.phase = "throw"
    it2.move_name = p1.finisher_name
    it2.timer = 0.10
    p2.damage = 68.0
    p2.diff_fin_window = 0.22
    assert PR.try_lift_reversal(it2, p2, sfx) is True
    assert getattr(it2, "proto_shock_rollup", False) is True

    # 3. Guard+Stick Evade Dodge (invulnerability frames) + GASSED state
    p1.state = "idle"
    p1.stamina = 80.0
    p1.proto_clock = 5.0
    x0 = p1.x
    assert PR.try_evade_dodge(p1, 0.0, 1.0, sim.ring, sfx) is True
    assert p1.stamina == 70.0 and p1.evade_invuln_until > 5.0
    # Incoming strike during evade invulnerability deals 0 damage
    dmg_before = p1.damage
    kd, blk, par, _, _ = p1.take_hit(p2, True, sfx)
    assert p1.damage == dmg_before and not kd
    p1.stamina = 8.0
    assert PR.is_gassed(p1) is True

    # 4. Chain Wrestling: 5 distinct hold poses & Stamina Siphon
    assert len(set(CW.HOLD_POSES.values())) == 5
    it_c = Interaction("grapple", sim.match.paired_anims, sim.match.grapple_mode, rng=sim.match.rng)
    it_c.p1, it_c.p2 = p1, p2
    p1.stamina = 50.0
    p2.stamina = 80.0
    CW.start_hold(it_c, p1, p2, "SIDE HEADLOCK", sfx, sim.match)
    assert p1.pose_override == "hold_headlock"
    CW.update(it_c, 0.25, sfx, sim.match, None, SG)
    assert p1.stamina > 50.0, "Dominant holder should siphon stamina"
    assert p2.stamina < 80.0, "Victim should lose stamina in chain hold"
    CW.transition(it_c, sfx, sim.match)
    assert p1.pose_override == "hold_facelock"

    # 5. 360° Referee Vision Cone, FCA Outside-Ring Tracking & Heavy Ref Bump
    ring = SquareRing()
    ref = Referee()
    ref.x, ref.y = CENTER_X, CENTER_Y
    ref.facing_angle = 0.0  # facing +X
    assert ref.is_watching(CENTER_X + 120.0, CENTER_Y) is True
    assert ref.is_watching(CENTER_X - 120.0, CENTER_Y) is False, "Ref should NOT see directly behind 110° cone"
    assert ref.is_watching(CENTER_X, CENTER_Y + 120.0) is False, "90° off-axis should be outside ±55° cone"

    ref.trigger_bump(1.0, duration=9.5)
    assert ref.is_bumped and ref.bump_timer >= 9.0
    assert ref.is_watching(CENTER_X + 10.0, CENTER_Y) is False, "Bumped ref cannot see fouls"

    ref.bump_timer = 0.0
    ref.state = "idle"
    out_x, out_y = CENTER_X + APRON_HALF + 85.0, CENTER_Y + 40.0
    for _ in range(120):
        ref.update(1.0 / 60.0, [p1, p2], "pin", out_x, out_y, ring)
    assert ref.x > CENTER_X + APRON_HALF, f"FCA pin should allow Referee outside ropes (ref.x={ref.x:.1f})"

    # 6. 4-Sided SquareRing Props: Steel Steps, Announce Table, Barricade, Under-Apron Weapons, Suicide Dive & Crawling Cover
    sx0, sy0 = ring.steel_steps_pos[0]
    assert ring.near_steel_steps(sx0 + 10.0, sy0) is True
    tx0, ty0 = ring.announce_table_pos
    assert ring.try_break_table(tx0, ty0) is True
    assert ring.try_break_table(tx0, ty0) is False  # already broken
    assert ring.near_barricade(CENTER_X + FLOOR_HALF - 10.0, CENTER_Y) is True

    sim2, sfx2 = play3d.make_match("hogan", "macho", 22, headless=True, mode="nodq")
    a, b = sim2.wrestlers[0], sim2.wrestlers[1]
    a.outside_ring = b.outside_ring = True
    a.x, a.y = CENTER_X + APRON_HALF + 40.0, CENTER_Y
    b.x, b.y = a.x + 55.0, CENTER_Y
    wpn = PR.try_ringside_weapon_pull(sim2, a, sfx2)
    assert wpn in ("CHAIR", "KENDO STICK", "TRASH CAN")
    assert PR.try_weapon_swing(sim2, a, b, sfx2) is True
    assert b.damage > 0.0 and b.state == "down"

    # Suicide dive
    a.outside_ring = False
    a.x, a.y = CENTER_X + 200.0, CENTER_Y
    a.state = "rope_run"
    b.outside_ring = True
    b.x, b.y = CENTER_X + APRON_HALF + 65.0, CENTER_Y
    assert PR.try_suicide_dive(sim2, a, sfx2) is True
    assert a.outside_ring is True

    # Crawling cover
    sim3, sfx3 = play3d.make_match("hogan", "macho", 23, headless=True, mode="singles")
    c1, c2 = sim3.wrestlers[0], sim3.wrestlers[1]
    c1.x, c1.y = CENTER_X - 35.0, CENTER_Y
    c2.x, c2.y = CENTER_X + 35.0, CENTER_Y
    c1.state = "down"
    c2.state = "down"
    c2.damage = 78.0
    assert PR.try_crawling_cover(sim3, c1, sfx3) is True

    # 7. Tag Double-Team is no longer stubbed out
    from match_manager import MatchManager
    assert MatchManager.try_tag_double_team.__name__ != "_no"

    print("AAA-2 COMBAT, PHYSICS, REF AI & RINGSIDE GATE PASSED!")


if __name__ == "__main__":
    test_aaa2_combat_physics_ref()
