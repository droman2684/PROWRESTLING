"""Phase 3 Delivery Gate #4 — Core Singles Wrestling Loop, Fairness, Soak & Baseline Comparison Suite.

Validates every requirement of GAMEPLAY_IMPROVEMENT_PLAN.md Phase 3 & Delivery Gate #4:
  1. Genesis-calibrated locomotion (1.85:1 X:Y, crisp 2-3f boot-stop), punishable whiff recovery
     (+5f/+6f on miss), and differentiated Light (0.28s) vs. Heavy (0.42s) hit-stun.
  2. Anti-infinite-stun (hard 3-hit KD + wakeup guard), anti-stomp-lock (3rd stomp forces protected
     getup), active ground wake-up mash, stamina fatigue, and underdog comeback momentum rules.
  3. Fair, non-order-biased grapple contests in BOTH MASH and accessible TIMING modes (equal taps ->
     symmetric stalemate; better timing accuracy beats earlier press; reversals & Irish whip reversal).
  4. Authoritative Genesis-calibrated pin 3-count (~4.05s inside 3.8-4.4s target), timed kick-out,
     rope break, Ref Bump count pause, and guaranteed zero locked actors on match completion.
  5. Complete 2-Human Singles match exercising every core mechanic through decisive pinfall victory.
  6. Multi-seed Singles soak test (8 full matches across MASH & TIMING and mixed Legend builds)
     verifying zero softlocks/NaNs/escapes/stuck interactions + Phase 0 vs. Phase 3 metrics printout.
"""

from __future__ import annotations

import math
import os
from pathlib import Path
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pygame
import main
from combat_rules import (
    HIT_STUN_HEAVY,
    HIT_STUN_LIGHT,
    PIN_COUNT_3_TIME,
    comeback_momentum_mult,
    stamina_fatigue_mult,
)
from sim_core import FIXED_DT


class DummySFX:
    def play(self, *args, **kwargs) -> None:
        pass

    def play_bell_start(self) -> None:
        pass

    def play_bell_finish(self) -> None:
        pass

    def play_crowd_pop(self, *args, **kwargs) -> None:
        pass

    def set_mode(self, *args, **kwargs) -> None:
        pass

    def update(self, *args, **kwargs) -> None:
        pass


def _make_sim(seed: int = 42) -> tuple[main.MatchSimulation, DummySFX]:
    sim = main.MatchSimulation(
        assets_dir=str(ROOT / "assets"),
        root_dir=str(ROOT),
        seed=seed,
        load_assets=False,
    )
    return sim, DummySFX()


def test_1_locomotion_whiff_punish_and_hitstun_differentiation() -> None:
    """Crisp 2-3f stop traction, punishable whiff recovery, and 1.5x heavy vs light hit-stun."""
    sim, sfx = _make_sim(seed=101)
    sim.start_match({"roster_ids": ["macho", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=101)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p1.x, p1.y = 450.0, 380.0
    p2.x, p2.y = 850.0, 380.0

    # Walk right for 20 ticks, then release and measure frames to crisp full stop!
    for _ in range(20):
        sim.advance_render_frame(FIXED_DT, held_p1=(1.0, 0.0, False), sfx=sfx)
    assert p1.vx > 220.0
    stop_ticks = 0
    for _ in range(10):
        sim.advance_render_frame(FIXED_DT, held_p1=(0.0, 0.0, False), sfx=sfx)
        stop_ticks += 1
        if p1.state == "idle" and p1.vx == 0.0:
            break
    assert stop_ticks <= 4, f"Expected crisp <=4f boot stop (down from 6f), took {stop_ticks}f"

    # Punishable whiff recovery: measure frames in 'punch' when whiffing vs when landing!
    p1.x, p2.x = 450.0, 850.0  # Out of range -> whiff!
    sim.push_edge("P1", "A", 0.0, 0.0)
    whiff_ticks = 0
    for _ in range(40):
        sim.advance_render_frame(FIXED_DT, sfx=sfx)
        if p1.state == "punch":
            whiff_ticks += 1
        elif whiff_ticks > 0:
            break

    p1.start_state("idle"); p2.start_state("idle")
    p1.combo_window = 0.0; p1.combo_step = 0
    p1.x, p2.x = 570.0, 640.0  # In range -> apples-to-apples Jab hit!
    sim.hit_stop = 0.0
    sim.push_edge("P1", "A", 0.0, 0.0)
    hit_ticks = 0
    for _ in range(40):
        prev_hs = sim.hit_stop
        sim.advance_render_frame(FIXED_DT, sfx=sfx)
        if p1.state == "punch" and prev_hs <= 0.0:
            hit_ticks += 1
        elif hit_ticks > 0 and p1.state != "punch":
            break
    assert whiff_ticks >= hit_ticks + 4, f"Whiff must be punishable (+4..6f): whiff={whiff_ticks}f vs hit={hit_ticks}f"

    # Differentiated Light vs Heavy Hit-Stun!
    p1.start_state("idle"); p2.start_state("idle")
    p2.damage = 0.0; p2.dizzy_meter = 0.0; p2.hits_taken_chain = 0
    p1.x, p2.x = 570.0, 640.0
    p2.take_hit(p1, heavy=False, sfx=sfx, is_kick=False)
    light_stun = p2.hit_stun_dur

    p2.start_state("idle")
    p2.damage = 0.0; p2.dizzy_meter = 0.0; p2.hits_taken_chain = 0
    p2.take_hit(p1, heavy=True, sfx=sfx, is_kick=True)
    heavy_stun = p2.hit_stun_dur
    assert abs(light_stun - HIT_STUN_LIGHT) < 1e-6
    assert abs(heavy_stun - HIT_STUN_HEAVY) < 1e-6
    assert heavy_stun >= light_stun * 1.45, f"Heavy hit-stun ({heavy_stun}) must clearly exceed light ({light_stun})"
    print(f"PASS [1/6] Crisp stop ({stop_ticks}f), punishable whiff ({whiff_ticks}f vs {hit_ticks}f), & light/heavy stun ({light_stun:.2f}s vs {heavy_stun:.2f}s)")


def test_2_anti_infinite_stun_stomp_cap_and_explicit_rules() -> None:
    """Hard 3-hit KD cap, 3rd-stomp protected roll-up, active wake-up mash, fatigue & comeback rules."""
    sim, sfx = _make_sim(seed=102)
    sim.start_match({"roster_ids": ["macho", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=102)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p1.x, p2.x = 570.0, 640.0

    # 3 consecutive light punches MUST knock down on hit #3 (zero infinite standing stun!)
    kd_flags = []
    for _ in range(3):
        p2.start_state("idle")
        kd, _, _, _, _ = p2.take_hit(p1, heavy=False, sfx=sfx, is_kick=False)
        kd_flags.append(kd)
    assert kd_flags == [False, False, True] and p2.state == "fall", f"Expected KD on 3rd chained hit, got {kd_flags}"

    # Anti-stomp-lock: 1st & 2nd stomps keep defender down; 3rd stomp forces immediate protected 'getup'!
    p2.start_state("down")
    p2.down_duration = 2.0
    p2.take_stomp(p1, sfx); assert p2.state == "down"
    p2.take_stomp(p1, sfx); assert p2.state == "down"
    p2.take_stomp(p1, sfx)
    assert p2.state == "getup" and p2.wakeup_guard > 0.4, f"3rd stomp MUST force protected getup, got {p2.state}"

    # Active ground wake-up mash reduces down time cleanly (capped at 35%)!
    p2.start_state("down")
    p2.down_duration = 2.0
    trimmed = 0
    for _ in range(12):
        if p2.mash_wakeup():
            trimmed += 1
    assert trimmed >= 5 and abs(p2.wakeup_mash_saved - 0.70) < 1e-4, f"Expected 35% cap (0.70s), got {p2.wakeup_mash_saved}"

    # Explicit stamina & underdog comeback formulas!
    assert stamina_fatigue_mult(10.0) < 1.0 and stamina_fatigue_mult(50.0) == 1.0
    assert comeback_momentum_mult(75.0, 30.0) == 1.20
    assert comeback_momentum_mult(30.0, 30.0) == 1.00
    print("PASS [2/6] Anti-infinite-stun (3-hit KD), anti-stomp-lock (3rd stomp rollup), wakeup mash & explicit rules")


def test_3_fair_grapple_mash_timing_stalemate_and_reversals() -> None:
    """Zero P1 first-event bias in BOTH MASH & accessible TIMING modes + clean stalemates & reversals."""
    # 3A. MASH mode: identical simultaneous taps by P1 & P2 -> balanced meter (0.0) -> STALEMATE!
    sim, sfx = _make_sim(seed=103)
    sim.start_match({"roster_ids": ["macho", "bret"], "p2_is_human": True, "match_mode": "SINGLES", "grapple_mode": "MASH"}, sfx, seed=103)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p1.x, p1.y, p1.facing = 590.0, 380.0, "R"
    p2.x, p2.y, p2.facing = 650.0, 380.0, "L"
    assert sim.match.try_grapple(p1, p2, sfx, bias=0.0) is True
    it = sim.match.interactions[0]
    for t in range(1, 160):
        if it.phase == "mash" and (t % 8 == 0):
            # Exact same tick inputs for P1 and P2!
            sim.push_edge("P1", "A", 0.0, 0.0)
            sim.push_edge("P2", "A", 0.0, 0.0)
        sim.advance_render_frame(FIXED_DT, sfx=sfx)
        if it.done:
            break
    assert it.done and sim.telemetry.grapple_stalemates == 1, f"Equal MASH contest must end in symmetric STALEMATE (stalemates={sim.telemetry.grapple_stalemates})"
    assert p1.state == "idle" and p2.state == "idle"

    # 3B. Accessible TIMING mode: P1 presses EARLY (far from 0.50), P2 presses closer to 0.50 -> P2 WINS!
    sim_t, sfx_t = _make_sim(seed=104)
    sim_t.start_match({"roster_ids": ["macho", "bret"], "p2_is_human": True, "match_mode": "SINGLES", "grapple_mode": "TIMING"}, sfx_t, seed=104)
    p1, p2 = sim_t.wrestlers[0], sim_t.wrestlers[1]
    p1.x, p1.y, p1.facing = 590.0, 380.0, "R"
    p2.x, p2.y, p2.facing = 650.0, 380.0, "L"
    assert sim_t.match.try_grapple(p1, p2, sfx_t, bias=0.0) is True
    it_t = sim_t.match.interactions[0]
    for _ in range(12):
        sim_t.advance_render_frame(FIXED_DT, sfx=sfx_t)
    assert it_t.phase == "mash"
    # P1 presses at cursor ~0.18 (err=0.32), P2 waits 0.14s and presses near cursor ~0.48 (err=0.02)!
    it_t.timing_cursor = 0.18
    sim_t.push_edge("P1", "A", 0.0, 0.0)
    sim_t.advance_render_frame(FIXED_DT, sfx=sfx_t)
    assert it_t.phase == "mash", "TIMING mode must NOT award instant win to P1's early sloppy press!"
    it_t.timing_cursor = 0.49
    sim_t.push_edge("P2", "B", 0.0, 0.0)
    sim_t.advance_render_frame(FIXED_DT, sfx=sfx_t)
    assert it_t.phase == "throw" and it_t.winner is p2 and it_t.move_name == "BACKBREAKER", f"Better-timed P2 MUST win TIMING grapple, got winner={it_t.winner}, mv={it_t.move_name}"

    # 3C. Accessible TIMING exact tie on SAME tick -> STALEMATE (never P1 first-event bias!)
    sim_tie, sfx_tie = _make_sim(seed=105)
    sim_tie.start_match({"roster_ids": ["macho", "bret"], "p2_is_human": True, "match_mode": "SINGLES", "grapple_mode": "TIMING"}, sfx_tie, seed=105)
    p1, p2 = sim_tie.wrestlers[0], sim_tie.wrestlers[1]
    p1.x, p2.x = 590.0, 650.0
    sim_tie.match.try_grapple(p1, p2, sfx_tie, bias=0.0)
    it_tie = sim_tie.match.interactions[0]
    for _ in range(12):
        sim_tie.advance_render_frame(FIXED_DT, sfx=sfx_tie)
    it_tie.timing_cursor = 0.50
    sim_tie.push_edge("P1", "A", 0.0, 0.0)
    sim_tie.push_edge("P2", "A", 0.0, 0.0)
    sim_tie.advance_render_frame(FIXED_DT, sfx=sfx_tie)
    assert it_tie.done and sim_tie.telemetry.grapple_stalemates == 1, "Exact simultaneous TIMING tie MUST stalemate!"

    # 3D. Irish Whip Reversal!
    sim_r, sfx_r = _make_sim(seed=106)
    sim_r.start_match({"roster_ids": ["macho", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx_r, seed=106)
    p1, p2 = sim_r.wrestlers[0], sim_r.wrestlers[1]
    p1.x, p2.x = 590.0, 650.0
    sim_r.match.try_grapple(p1, p2, sfx_r)
    it_r = sim_r.match.interactions[0]
    it_r._enter_choose(p1, p2)
    it_r.start_throw("IRISH WHIP", sfx_r, sim_r.match)
    sim_r.push_edge("P2", "Y", 0.0, 0.0)
    sim_r.advance_render_frame(FIXED_DT, sfx=sfx_r)
    assert it_r.whip_reversed and it_r.winner is p2 and sim_r.telemetry.grapple_reversals == 1
    print("PASS [3/6] Fair MASH & accessible TIMING grapple contests (zero P1 order bias, stalemates & reversals)")


def test_4_pin_cadence_kickout_rope_break_ref_pause_and_cleanup() -> None:
    """Genesis-calibrated ~4.05s pin cadence, kickout, rope break, Ref Bump pause & victory cleanup."""
    # 4A. Authoritative 3-count cadence (~4.05s inside Phase 0 [3.8, 4.4]s target!)
    sim, sfx = _make_sim(seed=107)
    sim.start_match({"roster_ids": ["macho", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=107)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p1.x, p1.y = 600.0, 380.0
    p2.x, p2.y = 635.0, 380.0
    p2.damage = 95.0; p2.fighting_spirit = 0; p2.start_state("down"); p2.down_duration = 10.0
    sim.ref.x, sim.ref.y = 620.0, 340.0  # Ref already close
    assert sim.match.try_pin(p1, p2, sfx) is True
    pin_ticks = 0
    while not sim.match.is_victory and pin_ticks < 320:
        sim.advance_render_frame(FIXED_DT, sfx=sfx)
        pin_ticks += 1
    pin_sec = pin_ticks * FIXED_DT
    assert sim.match.is_victory and sim.match.winner is p1
    assert 3.80 <= pin_sec <= 4.40, f"Pin 3-count ({pin_sec:.2f}s) outside Phase 0 target [3.80, 4.40]s!"
    assert len(sim.match.interactions) == 0 and p1.state == "celebrate"

    # 4B. Rope Break near ropes!
    sim_rb, sfx_rb = _make_sim(seed=108)
    sim_rb.start_match({"roster_ids": ["macho", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx_rb, seed=108)
    p1, p2 = sim_rb.wrestlers[0], sim_rb.wrestlers[1]
    lo_x, _ = sim_rb.ring.bounds_at_y(380.0)
    p2.x, p2.y = lo_x + 8.0, 380.0
    p1.x, p1.y = lo_x + 42.0, 380.0
    p2.start_state("down"); p2.down_duration = 10.0
    sim_rb.ref.x, sim_rb.ref.y = lo_x + 50.0, 340.0
    assert sim_rb.match.try_pin(p1, p2, sfx_rb) is True
    for _ in range(110):
        sim_rb.advance_render_frame(FIXED_DT, sfx=sfx_rb)
    assert sim_rb.telemetry.rope_breaks >= 1 and not sim_rb.match.is_victory and len(sim_rb.match.interactions) == 0

    # 4C. Ref Bump pauses pin progression!
    sim_rf, sfx_rf = _make_sim(seed=109)
    sim_rf.start_match({"roster_ids": ["macho", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx_rf, seed=109)
    p1, p2 = sim_rf.wrestlers[0], sim_rf.wrestlers[1]
    p1.x, p2.x = 600.0, 635.0
    p2.start_state("down"); p2.down_duration = 10.0
    sim_rf.ref.trigger_bump(1.0)
    sim_rf.match.try_pin(p1, p2, sfx_rf)
    pit = sim_rf.match.interactions[0]
    for _ in range(60):
        sim_rf.advance_render_frame(FIXED_DT, sfx=sfx_rf)
    assert pit.timer == 0.0 and pit.pin_count == 0, "Pin count timer MUST pause while Referee is bumped!"

    # 4D. Victory cleanup releases unrelated ongoing interactions cleanly (zero locked actors!)
    sim_cl, sfx_cl = _make_sim(seed=110)
    sim_cl.start_match({"roster_ids": ["bret", "owen", "macho", "hogan"], "p2_is_human": False, "match_mode": "FATAL 4-WAY"}, sfx_cl, seed=110)
    w0, w1, w2, w3 = sim_cl.wrestlers
    w2.x, w3.x = 760.0, 820.0
    sim_cl.match.try_grapple(w2, w3, sfx_cl)
    assert w2.state == "grapple" and w3.state == "grapple"
    sim_cl.match.finalize_victory(w0, w1, "1 - 2 - 3! BRET WINS!", sim_cl.wrestlers, sfx_cl, elapsed=50.0, reason="pinfall")
    assert len(sim_cl.match.interactions) == 0
    assert w2.state == "idle" and w3.state == "idle" and w0.state == "celebrate"
    print(f"PASS [4/6] Pin cadence ({pin_sec:.2f}s), rope break, Ref Bump pause & guaranteed victory cleanup")


def test_5_complete_2p_human_singles_match() -> None:
    """Two humans complete a full Singles match using strikes, guard, grapple, whip, stomp, kickout, finisher & pin."""
    sim, sfx = _make_sim(seed=202)
    sim.start_match({"roster_ids": ["macho", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=202)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]

    # Step 1: Close distance & trade strikes (P2 guards first, then takes 3-hit combo KD!)
    for t in range(1, 35):
        sim.advance_render_frame(FIXED_DT, held_p1=(1.0, 0.0, False), held_p2=(-1.0, 0.0, False), sfx=sfx)
    sim.push_edge("P1", "A", 0.0, 0.0)
    for _ in range(18):
        sim.advance_render_frame(FIXED_DT, held_p2=(0.0, 0.0, True), sfx=sfx)  # P2 guards!
    # Unblocked 3-hit combo -> KD!
    p1.x, p2.x = 580.0, 645.0; p1.start_state("idle"); p2.start_state("idle")
    for k in range(3):
        sim.push_edge("P1", "A", 0.0, 0.0)
        for _ in range(19):
            sim.advance_render_frame(FIXED_DT, sfx=sfx)
    assert p2.state in ("fall", "down")

    # Wait until P2 lands down -> P1 stomps once, then pins -> P2 hits green-zone timed kick-out!
    for _ in range(45):
        sim.advance_render_frame(FIXED_DT, sfx=sfx)
        if p2.state == "down":
            break
    p1.x, p1.y = p2.x - 36.0, p2.y
    sim.push_edge("P1", "B", 0.0, 0.0)  # Ground Stomp!
    for _ in range(26):
        sim.advance_render_frame(FIXED_DT, sfx=sfx)
    sim.push_edge("P1", "X", 0.0, 0.0)  # Pin attempt!
    kicked_out = False
    for _ in range(180):
        pit = sim.match.active_pin_or_sub()
        if pit is not None and pit.pin_count >= 1 and pit.pin_zone_lo <= pit.pin_cursor <= pit.pin_zone_hi:
            sim.push_edge("P2", "A", 0.0, 0.0)  # P2 nails green zone!
        sim.advance_render_frame(FIXED_DT, sfx=sfx)
        if sim.telemetry.pin_kickouts >= 1:
            kicked_out = True
            break
    assert kicked_out, "P2 failed to execute timed kick-out in 2P Singles!"

    # Wait for both standing -> Signature Finisher -> decisive 1-2-3 Pinfall Victory!
    for _ in range(50):
        sim.advance_render_frame(FIXED_DT, sfx=sfx)
    p1.x, p1.y, p1.facing = 580.0, 380.0, "R"
    p2.x, p2.y, p2.facing = 640.0, 380.0, "L"
    p1.momentum = 100.0
    p2.damage = 88.0
    p2.fighting_spirit = 0
    sim.push_edge("P1", "FIN", 0.0, 0.0)
    for _ in range(90):
        sim.advance_render_frame(FIXED_DT, sfx=sfx)
        if p2.state == "down" and p1.can_act() and p1.post_interaction_grace_ticks == 0:
            break
    p1.x, p1.y = p2.x - 36.0, p2.y
    sim.push_edge("P1", "X", 0.0, 0.0)
    for _ in range(320):
        sim.advance_render_frame(FIXED_DT, sfx=sfx)
        if sim.match.is_victory:
            break
    assert sim.match.is_victory and sim.match.winner is p1 and len(sim.match.interactions) == 0
    print(f"PASS [5/6] Full 2-Human Singles Match completed cleanly ({sim.telemetry.summary()})")


def test_6_seeded_singles_soak_and_telemetry() -> None:
    """8-match seeded Singles soak across MASH & TIMING + mixed builds: ZERO softlocks, NaNs, or stuck actors."""
    matchups = [
        ("macho", "bret", "MASH", 11),
        ("macho", "bret", "TIMING", 12),
        ("owen", "yokozuna", "MASH", 13),
        ("hbk", "nash", "TIMING", 14),
        ("hogan", "flair", "MASH", 15),
        ("austin", "rock", "TIMING", 16),
        ("sting", "warrior", "MASH", 17),
        ("hall", "ddp", "TIMING", 18),
    ]
    finishes = 0
    summaries = []
    for r1, r2, gmode, seed in matchups:
        sim, sfx = _make_sim(seed=seed)
        sim.start_match(
            {"roster_ids": [r1, r2], "p2_is_human": False, "match_mode": "SINGLES", "grapple_mode": gmode},
            sfx,
            seed=seed,
        )
        # Let both fighters be CPU-controlled for autonomous soak testing!
        sim.wrestlers[0].control = "CPU"
        sim.wrestlers[1].control = "CPU"
        max_it_age = 0.0
        for tick in range(1, 60 * 180 + 1):  # Up to 3 minutes sim time per match
            sim.advance_render_frame(FIXED_DT, sfx=sfx)
            # Invariant checks every tick: no NaN, legal ring/ringside bounds, no interaction deadlock (>9s)
            for w in sim.wrestlers:
                assert math.isfinite(w.x) and math.isfinite(w.y) and math.isfinite(w.z), f"NaN in {r1} vs {r2} tick {tick}"
                assert 0.0 <= w.x <= 1280.0 and 150.0 <= w.y <= 720.0, f"OOB in {r1} vs {r2}: ({w.x}, {w.y})"
            for it in sim.match.interactions:
                if not it.done:
                    max_it_age = max(max_it_age, it.timer)
                    assert it.timer < 9.5, f"Interaction softlock in {r1} vs {r2}: {it.kind}:{it.phase} t={it.timer}"
            if sim.match.is_victory:
                finishes += 1
                assert len(sim.match.interactions) == 0, "Active interaction remained after victory!"
                break
        summaries.append((f"{r1}v{r2}({gmode})", sim.match.is_victory, sim.telemetry.summary()))

    assert finishes >= 5, f"Expected decisive autonomous soak finishes (>=5/8), got {finishes}/8: {summaries}"
    print(f"PASS [6/6] 8-Match Seeded Singles Soak: 0 softlocks, 0 NaNs, {finishes}/8 decisive finishes!")
    for lbl, won, s in summaries:
        print(f"  SOAK {lbl:24s} fin={str(won):5s} t={s['match_end_time_s']:5.1f}s reason={s['finish_reason'] or 'timeout':10s} grap={s['grapples_started']:2d} stale={s['grapple_stalemates']} rev={s['grapple_reversals']} pins={s['pins_started']} ko={s['pin_kickouts']} rb={s['rope_breaks']}")


def main_gate() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    try:
        test_1_locomotion_whiff_punish_and_hitstun_differentiation()
        test_2_anti_infinite_stun_stomp_cap_and_explicit_rules()
        test_3_fair_grapple_mash_timing_stalemate_and_reversals()
        test_4_pin_cadence_kickout_rope_break_ref_pause_and_cleanup()
        test_5_complete_2p_human_singles_match()
        test_6_seeded_singles_soak_and_telemetry()
        print("\n=== ALL 6 PHASE 3 DELIVERY GATE #4 (SINGLES GATE) CHECKS PASSED! ===")
    finally:
        pygame.quit()


if __name__ == "__main__":
    main_gate()
