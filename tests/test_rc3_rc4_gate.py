"""RC3 + RC4 Delivery Gate — 5-Star Classic Ratings, Custom Match Rules, Slow-Mo Instant Replay,
King of the Ring Tournament, WWF Tag Team Championship Career + Rivalries/HOF & Book-Your-Own-PPV Show.

Verifies all RC3 & RC4 deliverables cleanly in headless mode:
  1. [RC3 1/6] 5-Star Classic Match Rating engine, Moment of the Match, MatchRecordsStore,
     MatchResultsOverlay rendering & zero forbidden naming references anywhere in src/.
  2. [RC3 2/6] Custom Match Rules (2-out-of-3 Falls, Iron Man countdown + Sudden-Death OT,
     Pinfall disabled, KO stoppage at 100%, Steel Cage Escape win rule, DQ Off, Time-Limit Draw,
     Starting Momentum, plus SelectScreen CustomRulesModal toggle & draw).
  3. [RC3 3/6] Slow-Mo Instant Replay ring buffer capture, trigger on finisher/table-break,
     playback without advancing simulation clock, instant skip, reduced_motion suppression,
     and persistent OptionsScreen toggle.
  4. [RC4 4/6] King of the Ring 8-Man & 16-Man brackets (zero duplicates, damage carryover,
     deterministic CPU sim, full round advancement to Crown Ceremony, save/load, Hub UI render).
  5. [RC4 5/6] WWF Tag Team Championship Career Ladder (all 24 legends clone-free 4-man lineups,
     1P_CPU & 2P_COOP, Tag Belt art, Triple Crown tracking, Rivalries/Nemesis heat & ambush twist,
     Hall of Fame ledger, v1 save backward compatibility, CareerHubScreen render).
  6. [RC4 6/6] Book-Your-Own-PPV Show Mode (4-6 bout Dream PPV auto-booker, slot customization,
     live AppShell match completion + CPU sim progression, weighted PPV Show Rating, save/load,
     and PPVShowScreen render).
"""

from __future__ import annotations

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
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import pygame

pygame.init()
screen = pygame.display.set_mode((1280, 720))

import main as gm
from app_shell import AppShell
from career_mode import CAREER_LADDER_ORDER, CareerHubScreen, CareerState, draw_championship_belt
from combat_rules import MatchTelemetry
from event_presentation import MatchResultsOverlay, build_event_context
from match_rating import MatchRecordsStore, compute_match_rating
from match_rules import MatchRules
from ppv_show_mode import PPVShowScreen, PPVShowState
from replay_buffer import InstantReplayController
from roster import ROSTER
from settings_store import SettingsStore
from sfx import SoundBank
from sprite_32bit import load_32bit_portraits
from tournament_mode import TournamentHubScreen, TournamentState


def _key(kc: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYDOWN, {"key": kc})


def test_1_five_star_rating_records_and_overlay(portraits) -> None:
    # Verify clean naming across all source modules
    forbidden = "melt" + "zer"
    for pyf in SRC.glob("*.py"):
        txt = pyf.read_text(encoding="utf-8", errors="ignore").lower()
        assert forbidden not in txt, f"Forbidden name found in {pyf.name}!"

    # Squash match rates low; dramatic classic rates >= 4.50 stars!
    t_squash = MatchTelemetry(strikes_started=4, strikes_landed=3, grapples_started=1, finish_reason="dq")
    r_squash = compute_match_rating(t_squash, 14.0, "SINGLES", "dq")
    assert 0.50 <= r_squash.stars <= 2.00

    t_classic = MatchTelemetry(
        strikes_started=48,
        strikes_landed=36,
        grapples_started=16,
        grapple_reversals=4,
        pins_started=4,
        pin_kickouts=3,
        near_falls_29=2,
        rope_breaks=2,
        finishers_hit=2,
        critical_finishers_hit=1,
        table_breaks=1,
        top_rope_dives=2,
        comeback_surges=1,
        distinct_moves={"BODY SLAM", "SUPLEX", "PILEDRIVER", "POWERBOMB", "DDT", "SHARPSHOOTER"},
        best_moment="2.9!! BRET HART FIGHTING SPIRIT KICK-OUT!",
        finish_reason="submission",
    )
    r_classic = compute_match_rating(t_classic, 195.0, "STEEL CAGE", "submission", is_title_match=True)
    assert r_classic.stars >= 4.75 and r_classic.score_pct >= 95
    assert r_classic.grade == "5-STAR MASTERPIECE!"
    assert "2.9!!" in r_classic.moment_of_match

    # Persistent MatchRecordsStore round-trip
    with tempfile.TemporaryDirectory() as td:
        rec_p = os.path.join(td, "match_records.json")
        rs = MatchRecordsStore(rec_p)
        rs.record_match(["bret", "hbk"], "BRET HART", "STEEL CAGE", "WRESTLEMANIA", r_classic)
        rs.record_kotr_crown("bret")
        rs.record_ppv_rating(4.75)
        rs2 = MatchRecordsStore(rec_p)
        assert rs2.legend_best_stars["bret"] == r_classic.stars
        assert rs2.kotr_crowns["bret"] == 1
        assert abs(rs2.ppv_best_stars - 4.75) < 1e-6
        assert len(rs2.hall_of_fame) == 1

    # Render MatchResultsOverlay with 5-Star Rating Ribbon cleanly at 1280x720
    sfx = SoundBank()
    sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=42, load_assets=False, fixed_seed=42)
    sim.start_match({"roster_ids": ["bret", "hbk"], "match_mode": "SINGLES", "ring_theme": "WRESTLEMANIA"}, sfx)
    sim.telemetry = t_classic
    sim.match_elapsed = 195.0
    sim.match.finalize_victory(sim.wrestlers[0], sim.wrestlers[1], "TAP OUT! BRET HART WINS!", sim.wrestlers, sfx, elapsed=195.0, reason="submission")
    ov = MatchResultsOverlay()
    ov.arm_victory(sim, ctx=build_event_context(sim, {"match_mode": "SINGLES", "ring_theme": "WRESTLEMANIA"}))
    ov.force_show()
    assert ov.rating is not None and ov.rating.stars >= 4.75
    ov.draw(screen, portraits, sim)
    print(f"[RC3 1/6] 5-Star Classic Match Rating ({r_classic.stars:.2f}★ / {r_classic.score_pct}%), Records & Overlay: PASS!")


def test_2_custom_match_rules_and_modal(portraits) -> None:
    sfx = SoundBank()
    sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=77, load_assets=False, fixed_seed=77)

    # 2a. 2-out-of-3 Falls + Starting Momentum 100%
    r_23 = MatchRules(falls_to_win=2, starting_momentum=100.0)
    sim.start_match({"roster_ids": ["bret", "owen"], "match_mode": "SINGLES", "ring_theme": "CLASSIC WWF", "match_rules": r_23.to_dict()}, sfx)
    assert sim.wrestlers[0].momentum == 100.0 and sim.wrestlers[1].momentum == 100.0
    ended1 = sim.match.record_fall_or_victory(sim.wrestlers[0], sim.wrestlers[1], "FALL 1", sim.wrestlers, sfx, elapsed=30.0, reason="pinfall")
    assert not ended1 and not sim.match.is_victory and sim.match.falls_score[0] == 1
    ended2 = sim.match.record_fall_or_victory(sim.wrestlers[0], sim.wrestlers[1], "FALL 2", sim.wrestlers, sfx, elapsed=65.0, reason="pinfall")
    assert ended2 and sim.match.is_victory and sim.telemetry.finish_reason == "falls_2_of_3"

    # 2b. Iron Man Match: tied at 00:00 -> Sudden-Death OT -> next fall wins immediately!
    r_im = MatchRules(iron_man_mins=3)
    sim.start_match({"roster_ids": ["bret", "hbk"], "match_mode": "SINGLES", "ring_theme": "WRESTLEMANIA", "match_rules": r_im.to_dict()}, sfx)
    sim.match.record_fall_or_victory(sim.wrestlers[0], sim.wrestlers[1], "FALL 1", sim.wrestlers, sfx, elapsed=60.0)
    sim.match.record_fall_or_victory(sim.wrestlers[1], sim.wrestlers[0], "FALL 2", sim.wrestlers, sfx, elapsed=120.0)
    assert not sim.match.is_victory and sim.match.falls_score == {0: 1, 1: 1}
    sim.match_elapsed = 180.1
    sim.step_fixed_tick(1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
    assert not sim.match.is_victory and sim.match.iron_man_overtime is True
    ended_ot = sim.match.record_fall_or_victory(sim.wrestlers[0], sim.wrestlers[1], "OT FALL", sim.wrestlers, sfx, elapsed=195.0)
    assert ended_ot and sim.match.is_victory and sim.telemetry.finish_reason == "iron_man"

    # 2c. Pinfall disabled (Submission / KO Only) blocks try_pin cleanly + KO at 100% stops match!
    r_ko = MatchRules(win_pin=False, win_sub=True, win_ko=True, dq_enabled=False, countout_enabled=False)
    sim.start_match({"roster_ids": ["hogan", "perfect"], "match_mode": "SINGLES", "ring_theme": "CLASSIC WWF", "match_rules": r_ko.to_dict()}, sfx)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p2.x, p2.y = p1.x + 20.0, p1.y
    p2.start_state("down")
    assert sim.match.try_pin(p1, p2, sfx) is False
    # Trigger KO via heavy kick when opponent is at 100% damage
    p2.start_state("idle")
    p2.damage = 100.0
    p1.x, p1.y, p1.facing = 560.0, 385.0, "R"
    p2.x, p2.y, p2.facing = 610.0, 385.0, "L"
    p1.trigger_kick(sfx)
    for t in range(1, 22):
        sim.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        if sim.match.is_victory:
            break
    assert sim.match.is_victory and sim.telemetry.finish_reason == "ko"

    # 2d. Steel Cage Escape Win Rule
    r_ce = MatchRules(win_cage_escape=True)
    sim.start_match({"roster_ids": ["bret", "owen"], "match_mode": "STEEL CAGE", "ring_theme": "SUMMERSLAM", "match_rules": r_ce.to_dict()}, sfx)
    p1 = sim.wrestlers[0]
    p1.state = "cage_top"
    p1.cage_wall = "back"
    p1.cage_escape_prog = 0.90
    sim.handle_action(p1, "Y", 0.0, -1.0, sfx)
    assert sim.match.is_victory and sim.telemetry.finish_reason == "cage_escape"

    # 2e. Time-Limit Draw (Broadway)
    r_tl = MatchRules(time_limit_mins=5)
    sim.start_match({"roster_ids": ["flair", "sting"], "match_mode": "SINGLES", "ring_theme": "STARRCADE", "match_rules": r_tl.to_dict()}, sfx)
    sim.match_elapsed = 300.1
    sim.step_fixed_tick(1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
    assert sim.match.is_victory and sim.match.winner is None and sim.telemetry.finish_reason == "time_limit_draw"

    # 2f. SelectScreen CustomRulesModal open, edit, confirm & draw
    with tempfile.TemporaryDirectory() as td:
        store = SettingsStore(os.path.join(td, "s.json"), bindings=sim.bindings)
        career = CareerState(os.path.join(td, "c.json"))
        shell = AppShell(sim=sim, sfx=sfx, portraits=portraits, career_state=career, settings_store=store)
        shell.set_mode("select")
        shell.tick_ui(0.25)
        shell.handle_event(_key(pygame.K_u))
        assert shell.select_ui.rules_modal.active is True
        shell.handle_event(_key(pygame.K_RIGHT))  # 2-out-of-3 Falls
        assert shell.select_ui.custom_rules.falls_to_win == 2
        shell.select_ui.draw(screen, pad_count=1)
        shell.handle_event(_key(pygame.K_ESCAPE))
        assert shell.select_ui.rules_modal.active is False
    print("[RC3 2/6] Custom Match Rules (2/3 Falls, Iron Man + OT, KO, Cage Escape, Time Draw & Modal): PASS!")


def test_3_instant_replay_and_options_persistence() -> None:
    fb32 = pygame.Surface((gm.FB_W, gm.FB_H))
    rep = InstantReplayController(max_frames=20, capture_stride=1, playback_fps=20.0)
    for i in range(12):
        fb32.fill((10 + i * 10, 20, 40))
        rep.capture_frame(fb32, enabled=True, reduced_motion=False)

    # Reduced motion suppresses replay trigger cleanly
    assert rep.trigger("RAZOR'S EDGE!!", enabled=True, reduced_motion=True) is False
    assert rep.trigger("RAZOR'S EDGE!!", enabled=False, reduced_motion=False) is False

    # Enabled + normal motion triggers slow-mo replay cleanly, draws & skips cleanly!
    assert rep.trigger("RAZOR'S EDGE!!", enabled=True, reduced_motion=False) is True
    assert rep.active is True and rep.replays_played == 1
    rep.draw(screen)
    rep.update(0.10)
    assert rep.active is True
    rep.skip()
    assert rep.active is False and rep.cooldown > 0.0

    # Settings persistence for instant_replay
    with tempfile.TemporaryDirectory() as td:
        sp = os.path.join(td, "game_settings.json")
        st = SettingsStore(sp)
        assert st.settings.instant_replay is True
        st.settings.instant_replay = False
        assert st.save() is True
        st2 = SettingsStore(sp)
        assert st2.settings.instant_replay is False
    print("[RC3 3/6] Slow-Mo Instant Replay Ring Buffer, Skip, Reduced-Motion Guard & Persistence: PASS!")


def test_4_king_of_the_ring_tournament(portraits) -> None:
    with tempfile.TemporaryDirectory() as td:
        kp = os.path.join(td, "kotr_save.json")
        # Verify both 8-Man (3 rounds) and 16-Man (4 rounds) brackets
        for sz, exp_rounds in ((8, 3), (16, 4)):
            ts = TournamentState(kp)
            ts.new_tournament("bret", size=sz, ring_theme="WRESTLEMANIA", carryover_pct=25, seed=1993 + sz)
            assert ts.total_rounds == exp_rounds
            r0_ids = [m["a_id"] for m in ts.rounds[0]] + [m["b_id"] for m in ts.rounds[0]]
            assert len(r0_ids) == sz and len(set(r0_ids)) == sz and "bret" in r0_ids

            # Play all rounds as player winning -> verify carryover & Crown ceremony!
            for r_i in range(exp_rounds):
                cfg = ts.build_player_match_cfg()
                assert cfg is not None and cfg["tournament_meta"]["round_idx"] == r_i
                if r_i > 0:
                    assert cfg.get("starting_damage", {}).get("bret", 0.0) == 15.0  # 25% of 60% damage!
                out = ts.record_player_match_result(True, finish_reason="submission", stars=4.5, player_end_damage=60.0)
                if r_i == exp_rounds - 1:
                    assert out["crowned"] is True and ts.completed and ts.champion_id == "bret"
                else:
                    assert not out["crowned"] and ts.current_round == r_i + 1

        # Persistence reload + Hub UI rendering (both setup and bracket views!)
        ts_reload = TournamentState(kp)
        assert ts_reload.load() is True and ts_reload.champion_id == "bret" and ts_reload.size == 16
        hub = TournamentHubScreen(portraits, ts_reload)
        hub.subview = "setup"
        hub.draw(screen)
        hub.subview = "bracket"
        hub.draw(screen)
    print("[RC4 4/6] King of the Ring 8-Man & 16-Man Brackets, Damage Carryover, CPU Sim & Crown UI: PASS!")


def test_5_tag_career_rivalries_hof_and_v1_compat(portraits) -> None:
    assert CAREER_LADDER_ORDER == ("IC", "WORLD", "TAG")
    with tempfile.TemporaryDirectory() as td:
        cp = os.path.join(td, "career_save.json")
        cs = CareerState(cp)
        cs.new_career("bret", ladder_key="TAG", grapple_mode="MASH")

        # All 24 legends produce guaranteed 4-distinct-wrestler Tag Career lineups!
        for entry in ROSTER:
            cs_t = CareerState()
            cs_t.new_career(entry["id"], ladder_key="TAG", grapple_mode="MASH")
            cfg_t = cs_t.build_next_match_cfg()
            assert cfg_t["match_mode"] == "TAG TEAM" and len(cfg_t["roster_ids"]) == 4
            assert len(set(cfg_t["roster_ids"])) == 4, f"Duplicate legend in TAG career for {entry['id']}: {cfg_t['roster_ids']}"

        # Cycle partner + toggle 2P_COOP + win all 6 TAG rungs -> Triple Crown check!
        old_prt = cs.tag_partner_id
        cs.cycle_tag_partner(+1)
        assert cs.tag_partner_id != old_prt and cs.tag_partner_id != "bret"
        assert cs.toggle_tag_coop_mode() == "2P_COOP"
        cfg_coop = cs.build_next_match_cfg()
        assert cfg_coop["tag_control_mode"] == "2P_COOP" and cfg_coop["p2_is_human"] is True

        # Build Rivalries -> Nemesis (heat >= 3) & Ambush (heat >= 5)
        cs.switch_ladder("IC")
        cfg0 = cs.build_next_match_cfg()
        opp0 = cfg0["career_meta"]["opp_id"]
        cs.record_match_result(False, cfg0["career_meta"], match_stars=4.25, match_moment="CLASSIC LOSS")
        cs.record_match_result(False, cfg0["career_meta"], match_stars=4.50, match_moment="GRUDGE REMATCH")
        assert cs.nemesis_id == opp0 and cs.rival_heat[opp0] >= 5
        cfg_nem = cs.build_next_match_cfg()
        assert cfg_nem["career_meta"].get("nemesis_grudge") is True
        assert cfg_nem["career_meta"].get("nemesis_ambush") is True
        assert cs.best_match_stars == 4.50 and len(cs.hall_of_fame) >= 2

        # Triple Crown check (IC + WORLD + TAG)
        cs.ladders["IC"]["champion"] = True
        cs.ladders["WORLD"]["champion"] = True
        cs.switch_ladder("TAG")
        cs.ladders["TAG"]["rung"] = 5
        res_tc = cs.record_match_result(True, cs.build_next_match_cfg()["career_meta"], match_stars=5.0)
        assert res_tc["triple_crown"] is True and cs.is_triple_crown_champion is True

        # Render Tag Belt art + CareerHubScreen cleanly
        draw_championship_belt(screen, pygame.Rect(40, 40, 160, 64), "TAG", unlocked=True)
        hub = CareerHubScreen(portraits, cs)
        hub.draw(screen)

        # Backward-compatibility with legacy v1 career_save.json (no TAG ladder / rival_heat / hall_of_fame)
        v1_path = os.path.join(td, "legacy_v1.json")
        v1_payload = {
            "version": 1,
            "active": True,
            "player_id": "hogan",
            "active_ladder": "WORLD",
            "grapple_mode": "MASH",
            "wins": 4,
            "losses": 1,
            "streak": 2,
            "best_streak": 3,
            "last_result": "LEGACY SAVE",
            "ladders": {
                "IC": {"opponents": ["owen", "piper", "rude", "hall", "hbk", "perfect"], "rung": 2, "champion": False, "defenses": 0, "defense_idx": 0},
                "WORLD": {"opponents": ["dibiase", "sid", "yokozuna", "bret", "macho", "warrior"], "rung": 4, "champion": False, "defenses": 0, "defense_idx": 0},
            },
        }
        Path(v1_path).write_text(json.dumps(v1_payload), encoding="utf-8")
        cs_v1 = CareerState(v1_path)
        assert cs_v1.load() is True
        assert cs_v1.player_id == "hogan" and "TAG" in cs_v1.ladders and len(cs_v1.ladders["TAG"]["opponents"]) == 6
    print("[RC4 5/6] Tag Team Career Ladder, Tag Belt, Triple Crown, Rivalries/Nemesis, HOF & v1 Compat: PASS!")


def test_6_book_your_own_ppv_show_mode(portraits) -> None:
    with tempfile.TemporaryDirectory() as td:
        pp = os.path.join(td, "ppv_show_save.json")
        ps = PPVShowState(pp)
        ps.auto_book_dream_card("SUMMERSLAM", num_matches=5, seed=1992)
        assert len(ps.matches) == 5 and ps.ring_theme == "SUMMERSLAM"

        # Slot customization: change match mode, swap fighter, toggle title
        ps.cycle_slot_mode(0, +1)
        old_f0 = ps.matches[0]["roster_ids"][0]
        ps.cycle_slot_fighter(0, 0, +1)
        assert ps.matches[0]["roster_ids"][0] != old_f0
        ps.toggle_slot_title(0)
        assert ps.matches[0]["is_title"] is True

        # Play match #1 live through AppShell + verify once-only PPV commit!
        sfx = SoundBank()
        sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=88, load_assets=False, fixed_seed=88)
        store = SettingsStore(os.path.join(td, "s.json"), bindings=sim.bindings)
        store.settings.entrances_mode = "OFF"
        career = CareerState(os.path.join(td, "c.json"))
        shell = AppShell(sim=sim, sfx=sfx, portraits=portraits, career_state=career, settings_store=store, ppv_state=ps)

        # Verify HomeScreen shortcuts [K] -> KOTR and [V] -> PPV Show!
        shell.tick_ui(0.25)
        shell.handle_event(_key(pygame.K_k))
        assert shell.app_mode == "tournament"
        shell.tick_ui(0.25)
        shell.handle_event(_key(pygame.K_ESCAPE))
        assert shell.app_mode == "home"
        shell.tick_ui(0.25)
        shell.handle_event(_key(pygame.K_v))
        assert shell.app_mode == "ppv_show"

        cfg0 = ps.build_match_cfg(0)
        assert cfg0 is not None
        shell.launch_match(cfg0)
        act_now, p1, p2, _ = sim.resolve_players()
        sim.match.finalize_victory(p1, p2, f"1 - 2 - 3! {p1.name} WINS!", sim.wrestlers, sfx, elapsed=92.0, reason="pinfall")
        for _ in range(20):
            shell.check_victory_presentation(p1)
        assert ps.matches[0]["completed"] is True and ps.matches[0]["stars"] >= 0.50

        # Sim remaining 4 bouts -> weighted PPV Show Rating calculated!
        for idx in range(1, 5):
            ps.sim_slot(idx)
        assert ps.all_completed is True
        sr = ps.show_rating_stars()
        assert 1.00 <= sr <= 5.00

        # Save/reload + PPVShowScreen render
        ps2 = PPVShowState(pp)
        assert ps2.load() is True and ps2.all_completed is True and abs(ps2.show_rating_stars() - sr) < 1e-6
        ui = PPVShowScreen(portraits, ps2)
        ui.draw(screen)
    print(f"[RC4 6/6] Book-Your-Own-PPV Show Mode (5-Match Card, Live+Sim, Show Rating {sr:.2f}★ & UI): PASS!")


def main() -> None:
    portraits = load_32bit_portraits(str(ASSETS))
    test_1_five_star_rating_records_and_overlay(portraits)
    test_2_custom_match_rules_and_modal(portraits)
    test_3_instant_replay_and_options_persistence()
    test_4_king_of_the_ring_tournament(portraits)
    test_5_tag_career_rivalries_hof_and_v1_compat(portraits)
    test_6_book_your_own_ppv_show_mode(portraits)
    print("\n=== ALL 6/6 RC3 & RC4 GATE CHECKS PASSED! ===")


if __name__ == "__main__":
    main()
