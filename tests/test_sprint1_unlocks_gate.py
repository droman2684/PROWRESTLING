"""Sprint 1 Delivery Gate ("Unlock What You Already Built"):
Verifies all Sprint 1 career bugfixes, Create-a-Legend Career wiring, referee 12-pose
unlock & cached shadow, delayed instant replay with zoom framing, weapon hitboxes,
legacy finisher damage-on-impact, and UI/routing polish!
"""

from __future__ import annotations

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
from career_mode import CareerHubScreen, CareerState, DEFAULT_TAG_PARTNERS
from collision_shapes import get_strike_hitbox_spec
from custom_legends import CustomLegendStore
from event_presentation import MatchResultsOverlay, build_event_context
from referee import Referee, _REF_SHADOW_CACHE
from replay_buffer import InstantReplayController
from roster import ROSTER, ROSTER_BY_ID
from settings_store import SettingsStore
from sfx import SoundBank
from sprite_32bit import CACHE_VERSION, load_32bit_portraits, load_referee_32bit


def _key(kc: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYDOWN, {"key": kc})


def test_1_career_difficulty_rematch_draw_and_defense_rematch(portraits) -> None:
    with tempfile.TemporaryDirectory() as td:
        sfx = SoundBank()
        sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=101, load_assets=False, fixed_seed=101)
        store = SettingsStore(os.path.join(td, "settings.json"), bindings=sim.bindings)
        store.settings.ai_difficulty = "EASY"
        store.settings.entrances_mode = "OFF"
        career = CareerState(os.path.join(td, "career.json"))
        career.new_career("bret", ladder_key="WORLD", grapple_mode="MASH")
        career.ladders["WORLD"]["rung"] = 5  # LEGEND difficulty main event!
        career.save()

        shell = AppShell(sim=sim, sfx=sfx, portraits=portraits, career_state=career, settings_store=store)
        cfg = career.build_next_match_cfg()
        assert cfg["ai_difficulty"] == "HARD"
        shell.launch_match(cfg)
        assert sim.ai_difficulty == "HARD", f"Settings overwrote Career difficulty: got {sim.ai_difficulty}"

        # Win the World Title -> verify post-win Rematch CANNOT farm defenses or duplicate HOF!
        _, p1, p2, _ = sim.resolve_players()
        sim.match.finalize_victory(p1, p2, f"1 - 2 - 3! {p1.name} WINS!", sim.wrestlers, sfx, elapsed=77.5, reason="pinfall")
        shell.check_victory_presentation(p1)
        assert career.ladders["WORLD"]["champion"] is True
        wins_after_title = career.wins
        hof_after_title = len(career.hall_of_fame)

        # Post-win Rematch launches as exhibition (career_meta=None) and cannot advance career again
        shell._launch_rematch()
        assert sim.career_meta is None
        _, p1r, p2r, _ = sim.resolve_players()
        sim.match.finalize_victory(p1r, p2r, f"1 - 2 - 3! {p1r.name} WINS!", sim.wrestlers, sfx, elapsed=50.0, reason="pinfall")
        shell.check_victory_presentation(p1r)
        assert career.wins == wins_after_title and len(career.hall_of_fame) == hof_after_title

        # Direct stale career_meta call also guarded cleanly!
        stale_res = career.record_match_result(True, cfg["career_meta"])
        assert stale_res.get("ignored_stale") is True and career.wins == wins_after_title

        # Champion's Advantage on Double Count-Out Draw during Title Defense!
        def_cfg = career.build_next_match_cfg()
        assert def_cfg["career_meta"]["is_defense"] is True
        shell.launch_match(def_cfg)
        _, p1d, _, _ = sim.resolve_players()
        sim.match.finalize_victory(None, None, "DOUBLE COUNT-OUT!", sim.wrestlers, sfx, elapsed=88.0, reason="double_countout")
        res_draw = shell.check_victory_presentation(p1d)
        assert res_draw is not None and res_draw.get("retained_on_draw") is True
        assert career.ladders["WORLD"]["champion"] is True and career.losses == 0

        # Losing a Title Defense puts the conquering opponent onto Rung 6 for the promised rematch!
        def_cfg2 = career.build_next_match_cfg()
        conqueror_id = def_cfg2["career_meta"]["opp_id"]
        shell.launch_match(def_cfg2)
        _, p1l, p2l, _ = sim.resolve_players()
        sim.match.finalize_victory(p2l, p1l, f"1 - 2 - 3! {p2l.name} WINS!", sim.wrestlers, sfx, elapsed=95.0, reason="pinfall")
        res_loss = shell.check_victory_presentation(p1l)
        assert res_loss is not None and res_loss["title_lost"] is True
        assert career.ladders["WORLD"]["champion"] is False and career.ladders["WORLD"]["rung"] == 5
        assert career.ladders["WORLD"]["opponents"][5] == conqueror_id
        assert len(set(career.ladders["WORLD"]["opponents"])) == 6

        # Post-loss Rematch refreshes cfg cleanly to challenge conqueror for the title!
        shell._launch_rematch()
        assert sim.career_meta is not None and sim.career_meta["is_defense"] is False
        assert sim.career_meta["opp_id"] == conqueror_id
    print("[SPRINT1 1/5] Career Difficulty, Rematch Anti-Exploit, Champion's Advantage Draw & Defense Rematch: PASS!")


def test_2_tag_partner_isolation_cal_career_backup_and_navigation(portraits) -> None:
    assert "isabel" in DEFAULT_TAG_PARTNERS
    with tempfile.TemporaryDirectory() as td:
        sfx = SoundBank()
        sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=102, load_assets=False, fixed_seed=102)
        store = SettingsStore(os.path.join(td, "settings.json"), bindings=sim.bindings)
        store.settings.entrances_mode = "OFF"
        cal = CustomLegendStore(os.path.join(td, "cal.json"))
        career = CareerState(os.path.join(td, "career.json"), custom_lookup=cal.lookup)

        # Create-a-Legend Career without mutating global ROSTER/ROSTER_BY_ID!
        cal_slot = cal.slots[0]
        assert career.new_career(cal_slot["id"], ladder_key="TAG", grapple_mode="MASH") is True
        assert len(ROSTER) == 48 and len(ROSTER_BY_ID) == 48
        assert career.player_entry["id"] == cal_slot["id"]

        # Tag Career excludes tag_partner_id from opponent team cleanly (zero clones!)
        for _ in range(6):
            cfg_t = career.build_next_match_cfg()
            rids = cfg_t["roster_ids"]
            assert len(rids) == 4 and len(set(rids)) == 4, f"Clone in Tag Career roster_ids: {rids}"
            career.cycle_tag_partner(+1)

        # Bidirectional Left/Right ladder switching on CareerHubScreen!
        hub = CareerHubScreen(portraits, career)
        hub.menu_cursor = 1
        assert career.active_ladder == "TAG"
        hub.handle_horizontal(-1)
        assert career.active_ladder == "WORLD"
        hub.handle_horizontal(+1)
        assert career.active_ladder == "TAG"
        hub.draw(screen)

        # Backup restore (.bak) via AppShell Career Hub K_r confirmation!
        career.wins = 7
        career.save()
        career.new_career("hogan", ladder_key="IC", create_backup=True)
        assert career.player_id == "hogan" and career.has_backup()
        shell = AppShell(sim=sim, sfx=sfx, portraits=portraits, career_state=career, settings_store=store, custom_legends=cal)
        shell.set_mode("career")
        shell.tick_ui(0.25)
        shell.handle_event(_key(pygame.K_r))
        assert shell.modal_confirm is not None and shell.modal_confirm.action_id == "confirm_restore_career_backup"
        shell.handle_event(_key(pygame.K_RIGHT))
        shell.handle_event(_key(pygame.K_RETURN))
        assert career.player_id == cal_slot["id"] and career.wins == 7

        # Tag Championship EventContext marks BOTH defending teammates as champions!
        career.new_career("bret", ladder_key="TAG", create_backup=False)
        career.ladders["TAG"]["champion"] = True
        career.ladders["TAG"]["rung"] = 6
        t_def_cfg = career.build_next_match_cfg()
        shell.launch_match(t_def_cfg)
        ctx = build_event_context(sim, t_def_cfg, career_state=career)
        team0_champs = [p["is_champion"] for p in ctx.participants if p["team_id"] == 0]
        team1_champs = [p["is_champion"] for p in ctx.participants if p["team_id"] == 1]
        assert team0_champs == [True, True] and team1_champs == [False, False]
    print("[SPRINT1 2/5] Tag Clone-Free Opponents, CAL Career, Left/Right Ladders, .bak Restore & Tag Belt Flags: PASS!")


def test_3_referee_12_poses_cached_shadow_and_behaviors() -> None:
    assert CACHE_VERSION == 26, f"CACHE_VERSION mutated: {CACHE_VERSION}"
    ref_anims = load_referee_32bit(str(ASSETS))
    for k in ("idle", "walk", "run", "kneel", "slap_up", "slap_down", "bell", "rope_break", "sub_check", "count_out", "victory", "hit"):
        assert k in ref_anims, f"Missing referee pose: {k}"

    ref = Referee(ref_anims)
    ring = gm.WrestlingRing()
    fb32 = pygame.Surface((gm.FB_W, gm.FB_H))

    # Bumped state renders cleanly using hand-drawn hit sprite and caches shadows!
    _REF_SHADOW_CACHE.clear()
    ref.trigger_bump(1.0)
    ref.update(0.05, [], "none", 640.0, 360.0, ring)
    assert ref.state == "bumped"
    ref.draw_32(fb32)
    assert len(_REF_SHADOW_CACHE) >= 1

    # Rope break pose triggers cleanly
    ref.reset_match()
    ref.trigger_rope_break()
    ref.update(0.05, [], "none", 640.0, 360.0, ring)
    assert ref.state == "rope_break"
    ref.draw_32(fb32)

    # Count-out pose activates cleanly near ring edge
    ref.reset_match()
    ref.x, ref.y = 640.0, ring.max_y - 18.0
    ref.update(0.05, [], "count_out", 640.0, 480.0, ring)
    assert ref.state == "count_out"
    ref.draw_32(fb32)

    # Victory mode walks over toward winner before holding victory arm-raise!
    ref.reset_match()
    ref.x, ref.y = 350.0, 280.0
    ref.update(0.05, [], "victory", 860.0, 380.0, ring)
    assert ref.state == "walk" and ref.x > 350.0
    for _ in range(90):
        ref.update(0.05, [], "victory", 860.0, 380.0, ring)
    assert ref.state == "victory"
    print("[SPRINT1 3/5] Referee 12-Pose Load (CACHE_VERSION==26), Cached Shadow, Hit/RopeBreak/CountOut/Victory Walk: PASS!")


def test_4_delayed_replay_weapons_and_legacy_finisher_impact() -> None:
    # 4a. Delayed Instant Replay + zoom draw + immediate trigger compatibility
    fb32 = pygame.Surface((gm.FB_W, gm.FB_H))
    rep = InstantReplayController(max_frames=24, capture_stride=1, playback_fps=16.0)
    for i in range(10):
        fb32.fill((20 + i * 10, 24, 42))
        rep.capture_frame(fb32, enabled=True, reduced_motion=False)
    rep.arm_delayed_trigger("STONE COLD STUNNER!!", delay_s=0.40)
    assert rep.active is False
    rep.tick_pending(0.20, enabled=True, reduced_motion=False)
    assert rep.active is False
    rep.tick_pending(0.25, enabled=True, reduced_motion=False)
    assert rep.active is True and rep.replays_played == 1
    rep.draw(screen)
    rep.skip()

    # 4b. Weapon hitboxes cover kendo_stick & bell_hammer (not just has_chair)
    sfx = SoundBank()
    sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=104, load_assets=False, fixed_seed=104)
    sim.start_match({"roster_ids": ["austin", "rock"], "match_mode": "NO DQ", "ring_theme": "RAW ATTITUDE"}, sfx, seed=104)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p1.state = "punch"
    p1.has_chair = False
    p1.weapon_kind = "kendo_stick"
    lb_k, heavy_k, _, prio_k = get_strike_hitbox_spec(p1)
    assert lb_k is not None and lb_k.label == "kendo_strike" and heavy_k and prio_k == 3
    p1.weapon_kind = "bell_hammer"
    lb_b, heavy_b, _, prio_b = get_strike_hitbox_spec(p1)
    assert lb_b is not None and lb_b.label == "bell_shot" and heavy_b and prio_b == 3

    # 4c. Legacy Finisher applies damage RIGHT at impact_t (not waiting for p>=1.0) & zero double-damage!
    p1.weapon_kind = ""
    p1.start_state("idle")
    p1.momentum = 100.0
    p2.damage = 50.0
    p1.x, p2.x = 580.0, 640.0
    p1.y = p2.y = 360.0
    assert sim.match.try_finisher(p1, p2, sfx) is True
    it = sim.match.interactions[0]
    dmg_before = p2.damage
    dmg_at_impact = None
    for _ in range(180):
        sim.match.update(1.0 / 60.0, sim.ring, sim.ref, sfx, sim.sparks, sim.waves, sim.dusts, sim.callouts, sim.trails, sim._spawn_slam_fx, wrestlers=sim.wrestlers, crowd_fx=sim.crowd_fx, elapsed=42.5)
        if it.impact_fired and dmg_at_impact is None:
            dmg_at_impact = p2.damage
            assert dmg_at_impact > dmg_before, "Legacy finisher did NOT apply damage on impact_t!"
        if it.done:
            break
    assert dmg_at_impact is not None and abs(p2.damage - dmg_at_impact) < 1e-6, "Legacy finisher double-applied damage at p>=1.0!"

    # 4d. MatchManager.update passes real elapsed timestamp to falls_history!
    sim.start_match({"roster_ids": ["bret", "owen"], "match_mode": "SINGLES", "ring_theme": "CLASSIC WWF", "match_rules": {"falls_to_win": 2}}, sfx, seed=105)
    a, b = sim.wrestlers[0], sim.wrestlers[1]
    a.x, b.x = 610.0, 628.0
    a.y = b.y = 360.0
    b.start_state("down")
    assert sim.match.try_pin(a, b, sfx) is True
    pin_it = sim.match.interactions[0]
    pin_it.match_winner = a
    pin_it.match_loser = b
    pin_it.victory_banner = "1-2-3!"
    pin_it.done = True
    sim.match.update(1.0 / 60.0, sim.ring, sim.ref, sfx, sim.sparks, sim.waves, sim.dusts, sim.callouts, sim.trails, sim._spawn_slam_fx, wrestlers=sim.wrestlers, elapsed=63.25)
    assert len(sim.match.falls_history) == 1 and sim.match.falls_history[0]["time"] == 63.25
    print("[SPRINT1 4/5] Delayed Replay + Zoom, Weapon Hitboxes, Legacy Finisher Damage-on-Impact & Falls Timestamp: PASS!")


def test_5_results_escape_routing() -> None:
    ov = MatchResultsOverlay()
    ov.visible = True
    ov.input_guard = 0.0
    ov.actions = [("tournament", "CONTINUE TO KOTR BRACKET"), ("home", "RETURN TO HOME")]
    assert ov.handle_key(pygame.K_ESCAPE) == "tournament"
    assert ov.handle_pad_button("B") == "tournament"
    ov.actions = [("ppv_show", "CONTINUE TO PPV CARD"), ("home", "RETURN TO HOME")]
    assert ov.handle_key(pygame.K_ESCAPE) == "ppv_show"
    assert ov.handle_pad_button("B") == "ppv_show"
    ov.actions = [("career", "CONTINUE TO CAREER LADDER"), ("home", "RETURN TO HOME")]
    assert ov.handle_key(pygame.K_ESCAPE) == "career"
    print("[SPRINT1 5/5] MatchResultsOverlay Escape/Back Routing (KOTR / PPV / Career): PASS!")


if __name__ == "__main__":
    p = load_32bit_portraits(str(ASSETS))
    test_1_career_difficulty_rematch_draw_and_defense_rematch(p)
    test_2_tag_partner_isolation_cal_career_backup_and_navigation(p)
    test_3_referee_12_poses_cached_shadow_and_behaviors()
    test_4_delayed_replay_weapons_and_legacy_finisher_impact()
    test_5_results_escape_routing()
    print("=== ALL SPRINT 1 UNLOCK GATE CHECKS PASSED ===")
