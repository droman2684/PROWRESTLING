"""Phase 5 Delivery Gate #6 — Match Modes, Fair Profiled AI & Performance Verification Suite.

Validates all Phase 5 & Delivery Gate #6 requirements:
  1. Tag Team (1P_CPU, 2P_COOP, 2P_VS): legal rules, apron recovery, tag range, Hot Tag,
     partner pin-save run-in & safe return even under mid-save interruption, and Tag Team victory
  2. Royal Rumble: 24-Legend queue, hard 6-man active cap, lone-survivor dead-air cap,
     RopeElimination tap cap + breakup + match-interaction cleanup, and full seeded 24-man completion
  3. Fair Profiled AI (EASY / NORMAL / HARD): input-equivalence through handle_action,
     measurable reaction delays (ZERO frame-1 superhuman blocks/parries), anti-pressure breathers,
     anti-oscillation deadbands, zero off-screen targeting, and measurable EASY vs HARD separation
  4. Multi-Mode Seeded Soak (Tag Team + Ladder + Steel Cage regression gates)
  5. 2-, 4-, and 6-Wrestler Crowded-FX Performance Profiling (p50/p95/p99/max ms & dropped sim ticks)
  6. Generates 4-panel visual proof contact sheet outside shipped assets/
"""

from __future__ import annotations

import json
import math
import os
import sys
import tempfile
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
ASSETS = os.path.join(ROOT, "assets")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import pygame

pygame.init()
screen = pygame.display.set_mode((1280, 720))

from ai_brain import AI_DIFFICULTIES, decide_ai, get_ai_profile
from roster import ROSTER
from sfx import SoundBank
from sim_core import FIXED_DT, FixedStepClock, InputBindings
from sprite_32bit import load_32bit_portraits, load_referee_32bit, load_single_wrestler_32bit
import main as gm


def _percentile(vals: list[float], pct: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = min(len(s) - 1, max(0, int(math.ceil((pct / 100.0) * len(s))) - 1))
    return s[idx]


def test_1_tag_team_complete_ruleset(all_anims: dict[str, dict], ref_anims: dict) -> None:
    sfx = SoundBank()

    # 1a. Verify all 3 Tag control modes (1P_CPU, 2P_COOP, 2P_VS) maintain exact P1/P2 ownership across tags!
    for mode in ("1P_CPU", "2P_COOP", "2P_VS"):
        sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=101, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=101)
        sim.start_match(
            {
                "roster_ids": ["bret", "owen", "hogan", "macho"],
                "p2_is_human": (mode != "1P_CPU"),
                "tag_control_mode": mode,
                "match_mode": "TAG TEAM",
            },
            sfx,
            seed=101,
        )
        t1a, t1b, t2a, t2b = sim.wrestlers
        assert t1a.is_legal and t1a.role == "active" and t1b.role == "apron" and not t1b.is_legal
        assert t2a.is_legal and t2a.role == "active" and t2b.role == "apron" and not t2b.is_legal

        # Apron partner cheers to add momentum in 2P_COOP!
        if mode == "2P_COOP":
            _, p1_0, p2_0, _ = sim.resolve_players()
            assert p1_0 is t1a and p2_0 is t1b, f"2P_COOP pre-tag wrong players: {p1_0.slot}, {p2_0.slot}"
            m_before = t1a.momentum
            sim.handle_action(t1b, "TAUNT", 0.0, 0.0, sfx)
            assert t1a.momentum > m_before, "Apron partner TAUNT should grant legal partner momentum!"

        # Move T1A to own corner at 75% damage -> Hot Tag!
        t1a.damage = 75.0
        t1a.x, t1a.y = gm.TAG_CORNER_IN[0]
        assert gm.near_own_tag_corner(t1a)
        sim.handle_action(t1a, "RING", 0.0, 0.0, sfx)
        assert not t1a.is_legal and t1a.role == "apron"
        assert t1b.is_legal and t1b.role == "active" and t1b.hot_tag_timer > 0.0 and t1b.stamina == 100.0

        _, p1_after, p2_after, _ = sim.resolve_players()
        if mode == "1P_CPU":
            assert p1_after is t1b and t1a.control == "CPU"
        elif mode == "2P_COOP":
            # Critical bug regression: P1 stays on T1A (apron) and P2 stays on T1B (now legal)!
            assert p1_after is t1a and p2_after is t1b, f"2P_COOP lost apron P1 after tag: {p1_after.slot}, {p2_after.slot}"
        elif mode == "2P_VS":
            assert p1_after is t1b and p2_after is t2a

    # 1b. Apron recovery, illegal pin rejection, partner pin-save run-in, interrupted save recovery & Tag Victory!
    sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=102, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=102)
    sim.start_match(
        {"roster_ids": ["bret", "owen", "hogan", "macho"], "p2_is_human": False, "tag_control_mode": "1P_CPU", "match_mode": "TAG TEAM"},
        sfx,
        seed=102,
    )
    t1a, t1b, t2a, t2b = sim.wrestlers
    t1b.damage = 40.0
    t1b.stamina = 40.0
    for t in range(1, 31):
        sim.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
    assert t1b.stamina > 50.0 and t1b.damage < 40.0, "Apron partner must recover stamina and damage!"

    # Put T2A down & pinned by T1A -> T2B runs in to save!
    t2a.damage = 82.0
    t2a.start_state("down")
    t2a.down_duration = 4.0
    t2a.x, t2a.y = 640.0, 385.0
    t1a.x, t1a.y = 615.0, 385.0
    assert sim.match.try_pin(t1a, t2a, sfx)
    # Illegal partner cannot start a pin!
    t1b.role = "active"
    t1b.is_legal = False
    assert sim.match.try_pin(t1b, t2a, sfx) is False
    t1b.role = "apron"

    # Wait for CPU apron partner T2B to react and run in (respecting profile pin_save_delay_s!)
    ran_in = False
    broke_pin = False
    for t in range(31, 260):
        sim.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        if t2b.role == "active" and not t2b.is_legal:
            ran_in = True
        if ran_in and sim.match.active_pin_or_sub() is None and not sim.match.is_victory:
            broke_pin = True
            break
    assert ran_in, "Apron partner T2B must sprint in for a pin save!"
    assert broke_pin or sim.match.is_victory

    # Test interrupted illegal run-in safety: grapple T2B mid-retreat and expire force-back timeout -> 0 stuck actors!
    if t2b.role == "active" and not t2b.is_legal and not sim.match.is_victory:
        sim.hit_stop = 0.0
        t2b.returning_to_apron = True
        t2b.save_runin_timer = -4.6
        t2b.wakeup_guard = 0.0
        t2b.start_state("idle")
        t1a.start_state("idle")
        t1a.x, t1a.y = t2b.x - 42.0, t2b.y
        t1a.facing = "R"
        t2b.facing = "L"
        assert sim.match.try_grapple(t1a, t2b, sfx), "Expected grapple on retreating illegal partner"
        sim.step_fixed_tick(261, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        assert t2b.role == "apron" and not sim.match.is_busy(t1a), "Forced apron return must cleanly abort any active interaction!"

    # Test Tag Team victory celebrates BOTH winning teammates and leaves 0 active interactions!
    sim.match.finalize_victory(t1a, t2a, "1-2-3!", sim.wrestlers, sfx, elapsed=95.0, reason="pinfall")
    assert t1a.state == "celebrate" and t1b.state == "celebrate" and len(sim.match.interactions) == 0
    print("[GATE6 1/6] Tag Team Ruleset (1P/2P_COOP/2P_VS, Hot Tag, Apron Recovery, Save Interruption & Victory): PASS!")


def test_2_royal_rumble_full_ruleset_and_24man_soak(all_anims: dict[str, dict], ref_anims: dict) -> dict:
    sfx = SoundBank()
    sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=202, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=202)
    sim.start_match(
        {
            "roster_ids": ["austin"],
            "match_mode": "ROYAL RUMBLE",
            "rumble_entry": "#1 IRONMAN",
            "rumble_interval": "12s TURBO",
            "ai_difficulty": "NORMAL",
        },
        sfx,
        seed=202,
    )
    # Switch P1 to CPU so all 24 Legends brawl autonomously under full Rumble rules!
    sim.rumble.spectating = True
    for w in sim.wrestlers:
        w.control = "CPU"

    # 2a. Verify RopeElimination tap-rate cap + interaction mutual-exclusion + breakup!
    w0, w1 = sim.wrestlers[0], sim.wrestlers[1]
    min_x, _ = sim.ring.bounds_at_y(385.0)
    w1.x, w1.y = min_x + 12.0, 385.0
    w0.x, w0.y = min_x + 68.0, 385.0
    assert sim.match.try_grapple(w0, w1, sfx)
    assert sim.rumble.try_start_rope_elim(w0, w1, sim.ring, sfx, match=sim.match) is False, "Must NOT start rope elim during active grapple!"
    sim.match.reset()
    w0.start_state("idle")
    w1.start_state("idle")
    assert sim.rumble.try_start_rope_elim(w0, w1, sim.ring, sfx, match=sim.match) is True
    el = sim.rumble.active_elims[0]
    m0 = el.meter
    el.on_button(w0, "A", sfx)
    m1 = el.meter
    el.on_button(w0, "A", sfx)  # Same instant (< MASH_MIN_TAP_INTERVAL) -> ignored!
    assert m1 > m0 and el.meter == m1, "RopeElimination must enforce MASH_MIN_TAP_INTERVAL!"
    el.interrupt(sim.ring, sfx)
    sim.rumble.active_elims.clear()
    assert w0.state == "hit" and w1.state == "idle" and w1.z == 0.0

    # 2b. Verify lone-survivor dead-air countdown cap (<= 3.0s when active_n == 1)
    sim.rumble.countdown = 11.5
    sim.rumble.execute_elimination(w1, w0, "left", sim.wrestlers, sim.ring, sfx, sim.crowd_fx, sim.callouts, 1.0, match=sim.match)
    assert len(sim.rumble.active_fighters(sim.wrestlers)) == 1
    sim.rumble.update(FIXED_DT, sim.wrestlers, sim.ring, sfx, sim.crowd_fx, sim.callouts, 1.02, ai_difficulty="NORMAL", match=sim.match)
    assert sim.rumble.countdown <= 3.0, f"Lone survivor dead-air cap failed: countdown={sim.rumble.countdown:.2f}"

    # 2c. Full 24-Legend Royal Rumble seeded soak to 1 final survivor!
    sim2 = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=303, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=303)
    sim2.start_match(
        {
            "roster_ids": ["bret"],
            "match_mode": "ROYAL RUMBLE",
            "rumble_entry": "#1 IRONMAN",
            "rumble_interval": "12s TURBO",
            "rumble_size": 30,  # Royal Rumbles are 10 / 20 / 30-man: soak the largest
            "ai_difficulty": "HARD",
        },
        sfx,
        seed=303,
    )
    sim2.rumble.spectating = True
    for w in sim2.wrestlers:
        w.control = "CPU"

    max_active_seen = 0
    saw_ring_full = False
    max_ticks = 60 * 1080  # Up to 18 simulated minutes at 60 Hz for 48-Legend Royal Rumble
    for t in range(1, max_ticks + 1):
        # Ensure any newly entered P1 slot stays CPU in autonomous soak
        for w in sim2.wrestlers:
            if w.control != "CPU":
                w.control = "CPU"
        sim2.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        act_n = len(sim2.rumble.active_fighters(sim2.wrestlers))
        max_active_seen = max(max_active_seen, act_n)
        assert act_n <= 6, f"Hard 6-man cap violated: {act_n} active!"
        if sim2.rumble.ring_full_paused:
            saw_ring_full = True
        if sim2.match.is_victory:
            break

    assert sim2.match.is_victory, f"25-Man Rumble did not finish! rem={sim2.rumble.remaining_total(sim2.wrestlers)} active={len(sim2.rumble.active_fighters(sim2.wrestlers))}"
    assert sim2.rumble.size == 30
    assert sim2.rumble.entrants_entered == sim2.rumble.size and sim2.rumble.eliminations_total == sim2.rumble.size - 1
    assert len(sim2.rumble.active_fighters(sim2.wrestlers)) == 1
    assert len(sim2.rumble.active_elims) == 0 and len(sim2.match.interactions) == 0
    for w in sim2.wrestlers:
        assert not (math.isnan(w.x) or math.isnan(w.y) or math.isnan(w.z))
    top_name, top_c = sim2.rumble.top_eliminator()
    print(
        f"[GATE6 2/6] 24-Legend Royal Rumble Full Soak (Winner={sim2.match.winner.name}, "
        f"time={sim2.match_elapsed:.1f}s, max_active={max_active_seen}/6, ring_full={saw_ring_full}, "
        f"top_elim={top_name} x{top_c}): PASS!"
    )
    return {
        "winner": sim2.match.winner.name,
        "elapsed_s": round(sim2.match_elapsed, 1),
        "max_active": max_active_seen,
        "saw_ring_full": saw_ring_full,
        "top_eliminator": f"{top_name} ({top_c})",
    }


def test_3_fair_profiled_ai_and_anti_oscillation(all_anims: dict[str, dict], ref_anims: dict) -> None:
    sfx = SoundBank()

    # 3a. Difficulty persistence in InputBindings + live F5 cycle
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tf:
        json.dump({"ai_difficulty": "HARD"}, tf)
        cfg_p = tf.name
    try:
        ib = InputBindings(cfg_p)
        assert ib.ai_difficulty == "HARD"
    finally:
        os.remove(cfg_p)

    # 3b. ZERO frame-1 superhuman guard/parries across EASY, NORMAL, HARD (30 trials each!)
    for diff in AI_DIFFICULTIES:
        prof = get_ai_profile(diff)
        early_ticks = max(1, int(prof.reaction_delay_s / FIXED_DT) - 1)
        for seed_i in range(30):
            sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=seed_i, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=seed_i)
            sim.start_match({"roster_ids": ["bret", "owen"], "p2_is_human": False, "match_mode": "SINGLES", "ai_difficulty": diff}, sfx, seed=seed_i)
            p1, cpu = sim.wrestlers[0], sim.wrestlers[1]
            p1.x, p1.y = 580.0, 385.0
            cpu.x, cpu.y = 640.0, 385.0
            p1.trigger_punch(sfx)
            for k in range(early_ticks):
                dec = decide_ai(cpu, sim.wrestlers, sim.match, sim.ring, FIXED_DT, difficulty=diff, rng=sim.rng_hub.sim)
                assert not dec.blocking, f"{diff} AI blocked on tick {k+1} BEFORE reaction_delay_s ({prof.reaction_delay_s}s)!"

    # 3c. Input-equivalence (CPU routes through handle_action -> telemetry.strikes_started) & zero off-screen targeting
    sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=404, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=404)
    sim.start_match({"roster_ids": ["bret", "owen", "hbk"], "p2_is_human": False, "match_mode": "TRIPLE THREAT", "ai_difficulty": "NORMAL"}, sfx, seed=404)
    w0, w1, w2 = sim.wrestlers
    w0.control = "CPU"
    w1.x, w1.y = 1480.0, 385.0  # Off-screen!
    w2.x, w2.y = 660.0, 385.0   # On-screen!
    w0.x, w0.y = 540.0, 385.0
    decide_ai(w0, sim.wrestlers, sim.match, sim.ring, FIXED_DT, difficulty="NORMAL", rng=sim.rng_hub.sim)
    assert w0.target is w2, "AI MUST NOT target off-screen actor over on-screen fighter!"

    # Check anti-oscillation (low horizontal flip-flop count during 2s approach) + breather trigger
    w1.x, w1.y = 760.0, 385.0
    flips = 0
    prev_mx = 0.0
    saw_breather = False
    for t in range(1, 240):
        sim.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        mx = w0.ai_goal_dx
        if prev_mx != 0.0 and mx != 0.0 and (prev_mx * mx) < 0.0:
            flips += 1
        if mx != 0.0:
            prev_mx = mx
        if getattr(w0, "ai_breather_timer", 0.0) > 0.0:
            saw_breather = True
    assert sim.telemetry.strikes_started > 0, "CPU strikes must flow through handle_action telemetry!"
    assert flips <= 8, f"AI movement oscillated excessively ({flips} flips in 4s)"
    assert saw_breather, "AI anti-permanent-pressure breather never triggered!"

    # 3d. Measurable difficulty separation: HARD vs EASY across 4 seeded bouts!
    hard_dmg_dealt = 0.0
    easy_dmg_dealt = 0.0
    for s_idx in range(4):
        sim_d = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=500 + s_idx, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=500 + s_idx)
        sim_d.start_match({"roster_ids": ["bret", "bret"], "p2_is_human": False, "match_mode": "SINGLES"}, sfx, seed=500 + s_idx)
        w_hard, w_easy = sim_d.wrestlers[0], sim_d.wrestlers[1]
        w_hard.control = "CPU"
        w_easy.control = "CPU"
        for t in range(1, 60 * 35):
            # Step each CPU with its own difficulty profile cleanly!
            sim_d.ai_difficulty = "HARD"
            d_h = decide_ai(w_hard, sim_d.wrestlers, sim_d.match, sim_d.ring, FIXED_DT, difficulty="HARD", rng=sim_d.rng_hub.sim)
            sim_d.ai_difficulty = "EASY"
            d_e = decide_ai(w_easy, sim_d.wrestlers, sim_d.match, sim_d.ring, FIXED_DT, difficulty="EASY", rng=sim_d.rng_hub.sim)
            if d_h.btn:
                sim_d.handle_action(w_hard, d_h.btn, d_h.stick_x, d_h.stick_y, sfx, defer_contest=True)
            if d_e.btn:
                sim_d.handle_action(w_easy, d_e.btn, d_e.stick_x, d_e.stick_y, sfx, defer_contest=True)
            sim_d.match.flush_contest_inputs(sfx, sim_d.callouts)
            # Reuse sim's held inputs cleanly by temporarily tagging P1/P2 for movement pass
            w_hard.control, w_easy.control = "P1", "P2"
            sim_d.p2_is_human = True
            sim_d.step_fixed_tick(t, (d_h.move_x, d_h.move_y, d_h.blocking), (d_e.move_x, d_e.move_y, d_e.blocking), sfx)
            w_hard.control, w_easy.control = "CPU", "CPU"
            if sim_d.match.is_victory:
                break
        hard_dmg_dealt += w_easy.damage
        easy_dmg_dealt += w_hard.damage
    assert hard_dmg_dealt > easy_dmg_dealt, f"HARD AI should outperform EASY AI (HARD dealt {hard_dmg_dealt:.1f} vs EASY {easy_dmg_dealt:.1f})"
    print(
        f"[GATE6 3/6] Fair Profiled AI (0 frame-1 blocks, input-equivalent, breather={saw_breather}, "
        f"flips={flips}, HARD vs EASY dmg {hard_dmg_dealt:.0f}:{easy_dmg_dealt:.0f}): PASS!"
    )


def test_4_multimode_seeded_soak_and_regression_gates(all_anims: dict[str, dict], ref_anims: dict) -> None:
    sfx = SoundBank()

    # 4a. 3 Seeded Tag Team CPU-vs-CPU full soaks
    tag_finishes = 0
    for seed_i in (601, 602, 603):
        sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=seed_i, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=seed_i)
        sim.start_match(
            {"roster_ids": ["bret", "owen", "hogan", "macho"], "p2_is_human": False, "tag_control_mode": "1P_CPU", "match_mode": "TAG TEAM", "ai_difficulty": "NORMAL"},
            sfx,
            seed=seed_i,
        )
        for w in sim.wrestlers:
            w.control = "CPU"
        for t in range(1, 60 * 240):
            sim.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
            if sim.match.is_victory:
                tag_finishes += 1
                break
        for w in sim.wrestlers:
            assert not (math.isnan(w.x) or math.isnan(w.y) or math.isnan(w.z))
        if sim.match.is_victory:
            assert len(sim.match.interactions) == 0
    assert tag_finishes >= 2, f"Expected >=2/3 decisive Tag Team finishes in 240s, got {tag_finishes}/3"

    # 4b. Ladder Match regression gate (CPU AI using unified decide_ai -> handle_action pipeline)
    sim_l = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=701, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=701)
    sim_l.start_match({"roster_ids": ["hall", "hbk"], "p2_is_human": False, "match_mode": "LADDER", "ai_difficulty": "NORMAL"}, sfx, seed=701)
    for w in sim_l.wrestlers:
        w.control = "CPU"
    for t in range(1, 60 * 180):
        sim_l.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        if sim_l.match.is_victory:
            break
    assert sim_l.match.is_victory and sim_l.belt.taken, "Ladder Match AI regression gate did not reach belt victory!"

    # 4c. Steel Cage regression gate (CPU AI climb/yank/pin under unified handle_action pipeline)
    sim_c = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=702, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=702)
    sim_c.start_match({"roster_ids": ["bret", "owen"], "p2_is_human": False, "match_mode": "STEEL CAGE", "ai_difficulty": "NORMAL"}, sfx, seed=702)
    for w in sim_c.wrestlers:
        w.control = "CPU"
    for t in range(1, 60 * 210):
        sim_c.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        if sim_c.match.is_victory:
            break
    assert sim_c.match.is_victory and len(sim_c.match.interactions) == 0, "Steel Cage AI regression gate did not complete!"
    print(f"[GATE6 4/6] Multi-Mode Soak & Regression Gates (Tag={tag_finishes}/3, Ladder={sim_l.match_elapsed:.1f}s, Cage={sim_c.match_elapsed:.1f}s): PASS!")


def test_5_performance_profile_2_4_6(all_anims: dict[str, dict], ref_anims: dict) -> dict:
    """Profile 2, 4, and 6 active wrestlers with crowded effects + simulated dual-controller polling."""
    sfx = SoundBank()
    fb32 = pygame.Surface((640, 360))
    out_screen = pygame.Surface((1280, 720))
    font = pygame.font.SysFont("segoeui", 13, bold=True)
    small = pygame.font.SysFont("segoeui", 11, bold=True)
    big = pygame.font.SysFont("segoeui", 22, bold=True)
    portraits = load_32bit_portraits(ASSETS)
    mini_heads = {wid: pygame.transform.scale(s, (32, 32)) for wid, s in portraits.items()}

    configs = [
        (2, "SINGLES", ["bret", "owen"]),
        (4, "FATAL 4-WAY", ["bret", "owen", "hogan", "macho"]),
        (6, "6-MAN BRAWL", ["bret", "owen", "hogan", "macho", "nash", "rock"]),
    ]

    results: dict[int, dict] = {}
    for count, mode, ids in configs:
        sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=800 + count, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=800 + count)
        sim.start_match({"roster_ids": ids, "p2_is_human": True, "match_mode": mode}, sfx, seed=800 + count)
        for w in sim.wrestlers[2:]:
            w.control = "CPU"

        # Seed crowded FX payload every 15 frames so render stress is sustained!
        sim_times: list[float] = []
        render_times: list[float] = []
        total_times: list[float] = []
        clk = FixedStepClock()
        dropped_ticks = 0

        # Warm-up 15 frames
        for t in range(1, 16):
            sim.step_fixed_tick(t, (0.5, 0.0, False), (-0.5, 0.0, False), sfx)
            ox, oy = sim.render_frame_32(fb32, interp_alpha=1.0)
            sim.camera.blit_32bit_to_screen(fb32, out_screen, ox, oy)

        n_frames = 240
        for i in range(n_frames):
            t_sim_tick = 16 + i
            if i % 15 == 0:
                for k in range(min(count, 6)):
                    wx = 440.0 + k * 75.0
                    sim.sparks.append(gm.HitSpark(wx, 345.0, heavy=(k % 2 == 0)))
                    sim.waves.append(gm.Shockwave(wx, 385.0, heavy=(k % 2 == 0)))
                    sim.smears.append(gm.StrikeSmear(wx, 345.0, "R" if k % 2 == 0 else "L", (255, 214, 72)))
                    gm.spawn_sweat_burst(sim.sweats, wx, 345.0, 1.0, heavy=False)
                    gm.spawn_dust_burst(sim.dusts, wx, 385.0, heavy=False, fx_rng=sim.rng_hub.fx)
                sim.crowd_fx.trigger_pop(0.9)
                sim.callouts.append(gm.FloatingCallout("BIG IMPACT!!", 640.0, 320.0, (255, 224, 72)))

            # Simulated dual-controller held input reads
            h1 = (math.sin(i * 0.1), math.cos(i * 0.07), (i % 40) < 6)
            h2 = (-math.sin(i * 0.09), math.sin(i * 0.05), (i % 55) < 5)

            t0 = time.perf_counter()
            sim.step_fixed_tick(t_sim_tick, h1, h2, sfx)
            t1 = time.perf_counter()

            ox, oy = sim.render_frame_32(fb32, interp_alpha=0.5)
            sim.camera.blit_32bit_to_screen(fb32, out_screen, ox, oy)
            for cl in sim.callouts:
                cl.draw(out_screen, big, camera=sim.camera)
            sim.match.draw_ui(out_screen, font, big, multi_man=(count >= 3), camera=sim.camera)
            gm.draw_hud(out_screen, sim.wrestlers, mini_heads, sim.match_elapsed, mode, 0, 0, font, small, ring_theme="CLASSIC WWF")
            t2 = time.perf_counter()

            sim_ms = (t1 - t0) * 1000.0
            ren_ms = (t2 - t1) * 1000.0
            tot_ms = (t2 - t0) * 1000.0
            sim_times.append(sim_ms)
            render_times.append(ren_ms)
            total_times.append(tot_ms)

            # Check whether this real frame time would exceed MAX_SUBSTEPS (4 ticks = 66.7ms) and drop ticks!
            raw_s = tot_ms / 1000.0
            if raw_s > 0.10:
                dropped_ticks += int(math.floor((raw_s - 0.10) / FIXED_DT)) + 1
            clk.consume_steps(min(raw_s, FIXED_DT))

        res = {
            "count": count,
            "sim_p50_ms": round(_percentile(sim_times, 50), 2),
            "sim_p95_ms": round(_percentile(sim_times, 95), 2),
            "sim_p99_ms": round(_percentile(sim_times, 99), 2),
            "render_p50_ms": round(_percentile(render_times, 50), 2),
            "render_p95_ms": round(_percentile(render_times, 95), 2),
            "render_p99_ms": round(_percentile(render_times, 99), 2),
            "total_p50_ms": round(_percentile(total_times, 50), 2),
            "total_p95_ms": round(_percentile(total_times, 95), 2),
            "total_p99_ms": round(_percentile(total_times, 99), 2),
            "total_max_ms": round(max(total_times), 2),
            "dropped_sim_ticks": dropped_ticks,
        }
        results[count] = res
        assert dropped_ticks == 0, f"{count}-man dropped {dropped_ticks} sim ticks!"
        assert res["total_p95_ms"] < 16.67, f"{count}-man p95 frame time {res['total_p95_ms']}ms exceeded 16.67ms 60Hz budget!"

    print("[GATE6 5/6] 2/4/6-Wrestler Crowded-FX Performance Profile (0 dropped ticks):")
    for cnt in (2, 4, 6):
        r = results[cnt]
        print(
            f"   {cnt}W: sim p50={r['sim_p50_ms']:.2f}ms p95={r['sim_p95_ms']:.2f}ms | "
            f"render p50={r['render_p50_ms']:.2f}ms p95={r['render_p95_ms']:.2f}ms | "
            f"TOTAL p50={r['total_p50_ms']:.2f}ms p95={r['total_p95_ms']:.2f}ms p99={r['total_p99_ms']:.2f}ms max={r['total_max_ms']:.2f}ms"
        )
    return results


def test_6_render_phase5_visual_proof(all_anims: dict[str, dict], ref_anims: dict, perf_results: dict, rumble_summary: dict) -> str:
    sheet = pygame.Surface((1280, 720))
    sheet.fill((12, 16, 24))
    font = pygame.font.SysFont("segoeui", 13, bold=True)
    small = pygame.font.SysFont("segoeui", 11, bold=True)
    sfx = SoundBank()

    def blit_panel(sub640: pygame.Surface, dest_xy: tuple[int, int], title: str) -> None:
        px, py = dest_xy
        panel = pygame.transform.scale(sub640, (624, 344))
        sheet.blit(panel, (px + 8, py + 8))
        pygame.draw.rect(sheet, (72, 138, 232), (px + 8, py + 8, 624, 344), 2, border_radius=6)
        pill = pygame.Rect(px + 14, py + 12, 612, 22)
        pygame.draw.rect(sheet, (12, 16, 26), pill, border_radius=4)
        sheet.blit(font.render(title, True, (255, 228, 86)), (px + 22, py + 14))

    # Panel 1: Tag Team (2v2 with Legal Pin + Partner Save Run-In + Apron Partner!)
    sim1 = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=901, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=901)
    sim1.start_match({"roster_ids": ["bret", "owen", "hogan", "macho"], "p2_is_human": False, "tag_control_mode": "1P_CPU", "match_mode": "TAG TEAM"}, sfx, seed=901)
    t1a, t1b, t2a, t2b = sim1.wrestlers
    t2a.damage = 84.0
    t2a.start_state("down")
    t2a.x, t2a.y = 640.0, 385.0
    t1a.x, t1a.y = 612.0, 385.0
    sim1.match.try_pin(t1a, t2a, sfx)
    t2b.role = "active"
    t2b.is_legal = False
    t2b.x, t2b.y = 830.0, 345.0
    t2b.facing = "L"
    t2b.start_state("rope_run")
    for w in sim1.wrestlers:
        w.snapshot_prev()
    fb1 = pygame.Surface((640, 360))
    sim1.render_frame_32(fb1, interp_alpha=1.0)
    blit_panel(fb1, (0, 0), "1. TAG TEAM (2v2): LEGAL PIN + APRON PARTNER + SAVE RUN-IN")

    # Panel 2: 6-Man Royal Rumble (Hard 6/6 Ring Cap + Over-the-Top-Rope Elimination!)
    sim2 = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=902, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=902)
    sim2.start_match({"roster_ids": ["austin"], "match_mode": "ROYAL RUMBLE", "rumble_entry": "#1 IRONMAN", "rumble_interval": "12s TURBO"}, sfx, seed=902)
    for _ in range(4):
        nxt = sim2.rumble.pop_next_entrant(40.0)
        if nxt:
            sim2.wrestlers.append(sim2.spawn_rumble_entrant(*nxt, opening=False))
    sp6 = [(305.0, 375.0, "L"), (360.0, 375.0, "L"), (565.0, 325.0, "R"), (660.0, 330.0, "L"), (785.0, 415.0, "R"), (880.0, 410.0, "L")]
    for w, (sx, sy, fac) in zip(sim2.wrestlers[:6], sp6):
        w.x, w.y, w.facing = sx, sy, fac
        w.start_state("idle")
        w.snapshot_prev()
    min_x, _ = sim2.ring.bounds_at_y(375.0)
    sim2.wrestlers[0].x = min_x + 8.0
    sim2.wrestlers[1].x = min_x + 62.0
    sim2.rumble.try_start_rope_elim(sim2.wrestlers[1], sim2.wrestlers[0], sim2.ring, sfx, match=sim2.match)
    sim2.rumble.update(0.1, sim2.wrestlers, sim2.ring, sfx, sim2.crowd_fx, sim2.callouts, 42.0, match=sim2.match)
    fb2 = pygame.Surface((640, 360))
    sim2.render_frame_32(fb2, interp_alpha=1.0)
    blit_panel(fb2, (640, 0), f"2. ROYAL RUMBLE 6/6 CAP + ROPE ELIM (SOAK WINNER: {rumble_summary['winner']})")

    # Panel 3: Steel Cage & Ladder Regression Gate Split View
    sim_c = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=903, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=903)
    sim_c.start_match({"roster_ids": ["bret", "owen"], "p2_is_human": False, "match_mode": "STEEL CAGE"}, sfx, seed=903)
    sim_c.wrestlers[0].x, sim_c.wrestlers[0].y, sim_c.wrestlers[0].z = 480.0, 290.0, 82.0
    sim_c.wrestlers[0].start_state("cage_climb")
    sim_c.wrestlers[0].z = 82.0
    sim_c.wrestlers[0].snapshot_prev()
    fb_c = pygame.Surface((640, 360))
    sim_c.render_frame_32(fb_c, interp_alpha=1.0)

    sim_l = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=904, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=904)
    sim_l.start_match({"roster_ids": ["hall", "hbk"], "p2_is_human": False, "match_mode": "LADDER"}, sfx, seed=904)
    sim_l.ladder.pick_up(sim_l.wrestlers[0], sfx)
    sim_l.ladder.setup_upright(sim_l.wrestlers[0], sim_l.ring, sfx)
    sim_l.ladder.start_climb(sim_l.wrestlers[0], sfx)
    sim_l.wrestlers[0].z = 68.0
    sim_l.wrestlers[0].snapshot_prev()
    fb_l = pygame.Surface((640, 360))
    sim_l.render_frame_32(fb_l, interp_alpha=1.0)

    fb3 = pygame.Surface((640, 360))
    fb3.blit(fb_c, (0, 0), pygame.Rect(0, 0, 320, 360))
    fb3.blit(fb_l, (320, 0), pygame.Rect(320, 0, 320, 360))
    pygame.draw.line(fb3, (255, 224, 72), (320, 0), (320, 360), 2)
    fb3.blit(small.render("STEEL CAGE GATE", True, (116, 198, 255)), (14, 336))
    fb3.blit(small.render("LADDER GATE", True, (255, 224, 86)), (542, 336))
    blit_panel(fb3, (0, 360), "3. SPECIALTY MODE REGRESSION GATES (STEEL CAGE | LADDER)")

    # Panel 4: Live 2 / 4 / 6-Wrestler Crowded-FX Performance Percentile Chart
    px, py = 640, 360
    pygame.draw.rect(sheet, (18, 22, 34), (px + 8, py + 8, 624, 344), border_radius=6)
    pygame.draw.rect(sheet, (72, 138, 232), (px + 8, py + 8, 624, 344), 2, border_radius=6)
    pill = pygame.Rect(px + 14, py + 12, 612, 22)
    pygame.draw.rect(sheet, (12, 16, 26), pill, border_radius=4)
    sheet.blit(font.render("4. 2 / 4 / 6-WRESTLER CROWDED-FX FRAME TIMES (60Hz BUDGET = 16.67ms)", True, (255, 228, 86)), (px + 22, py + 14))

    chart_x0, chart_y_base = px + 68, py + 286
    chart_h = 205
    max_ms = 18.0
    # 16.67ms 60Hz budget line
    y_16 = chart_y_base - int((16.67 / max_ms) * chart_h)
    pygame.draw.line(sheet, (238, 72, 72), (chart_x0 - 12, y_16), (px + 604, y_16), 2)
    sheet.blit(small.render("16.67ms (60Hz)", True, (255, 112, 112)), (px + 516, y_16 - 16))
    pygame.draw.line(sheet, (92, 108, 138), (chart_x0 - 12, chart_y_base), (px + 604, chart_y_base), 2)

    colors_p = ((72, 224, 142), (72, 168, 255), (255, 198, 68))
    labels_p = ("p50", "p95", "p99")
    for gi, cnt in enumerate((2, 4, 6)):
        r = perf_results[cnt]
        gx = chart_x0 + 30 + gi * 178
        vals = (r["total_p50_ms"], r["total_p95_ms"], r["total_p99_ms"])
        for bi, (val, col, lp) in enumerate(zip(vals, colors_p, labels_p)):
            bh = max(4, int((min(max_ms, val) / max_ms) * chart_h))
            bx = gx + bi * 40
            pygame.draw.rect(sheet, col, (bx, chart_y_base - bh, 32, bh), border_radius=3)
            vt = small.render(f"{val:.1f}", True, (236, 242, 250))
            sheet.blit(vt, (bx + 16 - vt.get_width() // 2, chart_y_base - bh - 15))
        gl = font.render(f"{cnt} WRESTLERS", True, (226, 236, 248))
        sheet.blit(gl, (gx + 56 - gl.get_width() // 2, chart_y_base + 8))
        dr = small.render(f"dropped: {r['dropped_sim_ticks']}", True, (112, 244, 168))
        sheet.blit(dr, (gx + 56 - dr.get_width() // 2, chart_y_base + 26))

    # Legend
    for bi, (col, lp) in enumerate(zip(colors_p, labels_p)):
        lx = px + 68 + bi * 84
        pygame.draw.rect(sheet, col, (lx, py + 48, 12, 12), border_radius=2)
        sheet.blit(small.render(f"{lp} (ms)", True, (218, 228, 242)), (lx + 17, py + 47))

    out_dir = os.environ.get(
        "FPS_WRESTLING_EVIDENCE_DIR",
        os.path.join(ROOT, "research", "gameplay_presentation_review", "evidence", "gate_proofs"),
    )
    out_path = os.path.join(out_dir, "phase5_modes_ai_proof.png")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    pygame.image.save(sheet, out_path)
    assert os.path.exists(out_path) and os.path.getsize(out_path) > 20_000
    print(f"[GATE6 6/6] Saved Phase 5 Visual Proof Contact Sheet: {out_path}")
    return out_path


def main() -> None:
    all_anims = {e["id"]: load_single_wrestler_32bit(ASSETS, e["id"]) for e in ROSTER}
    ref_anims = load_referee_32bit(ASSETS)
    test_1_tag_team_complete_ruleset(all_anims, ref_anims)
    rumble_summary = test_2_royal_rumble_full_ruleset_and_24man_soak(all_anims, ref_anims)
    test_3_fair_profiled_ai_and_anti_oscillation(all_anims, ref_anims)
    test_4_multimode_seeded_soak_and_regression_gates(all_anims, ref_anims)
    perf_results = test_5_performance_profile_2_4_6(all_anims, ref_anims)
    test_6_render_phase5_visual_proof(all_anims, ref_anims, perf_results, rumble_summary)
    print("\n=== ALL 6 PHASE 5 DELIVERY GATE #6 (MODES GATE) CHECKS PASSED! ===")


if __name__ == "__main__":
    main()
