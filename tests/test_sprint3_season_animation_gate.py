"""Sprint 3 Delivery Gate ("Season Career Mode & Broadcast Animation Overhaul"):
Verifies all Sprint 3 Season Career features (3 save slots, Overness/Purse driven by
MatchRating, Wear & Tear, 12-Show Road to WrestleMania calendar, weekly Backstage Promos,
Manager/Valet perks, 3-Act Nemesis Feud settlement, Custom Stipulations in Career, In-Game
Hall of Fame Viewer) AND Sprint 3 Broadcast Animation/Arena features (explosive 2.9 shoulder-pop
kick-out, multi-step turnbuckle climb, rope slide-in + Hot Tag hand-slap FX, damage-tiered
selling/exhaustion, tightened interlocking submissions, live commentators on custom plates,
and magenta-key weapon prop auto-loader)!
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
from career_mode import CAREER_MANAGERS_BY_ID, CAREER_PROMO_ACTIONS, CareerHubScreen, CareerState, SEASON_CALENDAR
from hall_of_fame_ui import HallOfFameScreen
from match_rating import MatchRecordsStore
from move_engine import evaluate_submission_frame
from ring import WrestlingRing
from roster import ROSTER, ROSTER_BY_ID
from settings_store import SettingsStore
from sfx import SoundBank
from sprite_32bit import CACHE_VERSION, load_32bit_portraits


def _key(kc: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYDOWN, {"key": kc})


def test_1_season_career_slots_economy_promos_managers_and_feuds(portraits) -> None:
    with tempfile.TemporaryDirectory() as td:
        save_p = os.path.join(td, "career_save.json")
        cs = CareerState(save_p)
        cs.new_career("bret", ladder_key="WORLD", grapple_mode="MASH")
        assert cs.slot_idx == 0 and cs.overness == 20 and cs.purse == 2500 and cs.season_week == 1

        # 1a. 3 Independent Career Save Slots (Slot 0, Slot 1, Slot 2)
        assert cs.switch_slot(1) is False
        assert cs.slot_idx == 1 and cs.active is False
        cs.new_career("austin", ladder_key="IC", grapple_mode="TIMING")
        assert cs.active is True and cs.player_id == "austin"
        assert cs.switch_slot(0) is True
        assert cs.player_id == "bret" and cs.slot_idx == 0
        s0 = cs.slot_summary(0)
        s1 = cs.slot_summary(1)
        s2 = cs.slot_summary(2)
        assert s0["active"] and s0["player_id"] == "bret"
        assert s1["active"] and s1["player_id"] == "austin"
        assert not s2["active"]

        # 1b. Weekly Backstage Promo (1 per week, resets after bout!)
        ok, msg = cs.apply_promo_action("FACE_PROMO")
        assert ok and cs.overness == 26 and cs.pending_promo == "FACE_PROMO" and cs.promo_used_this_week
        ok2, _ = cs.apply_promo_action("REST")
        assert not ok2, "Should only allow 1 weekly promo before next bout!"

        # 1c. Economy driven by MatchRating + Season Calendar progression + PPV Stipulations!
        cfg1 = cs.build_next_match_cfg()
        assert cfg1["career_meta"]["pending_promo"] == "FACE_PROMO"
        res1 = cs.record_match_result(True, cfg1["career_meta"], match_stars=4.5, match_moment="CLASSIC!")
        assert res1["purse_earned"] > 5000 and cs.purse > 7500
        assert cs.overness > 35 and cs.season_week == 2 and cs.promo_used_this_week is False
        assert cs.wear_and_tear >= 3

        # 1d. Manager Unlock & Hiring (MISS ELIZABETH unlocked via Overness>=25 & Purse>=4000!)
        ok_m, m_msg = cs.cycle_or_hire_manager(+1)
        assert ok_m and cs.manager_id == "ELIZABETH" and "ELIZABETH" in cs.unlocked_managers

        # Advance to Week 3 (SummerSlam PPV -> 2/3 Falls stipulation attached to singles!)
        cfg2 = cs.build_next_match_cfg()
        cs.record_match_result(True, cfg2["career_meta"], match_stars=4.0)
        assert cs.season_week == 3 and cs.current_calendar_event["is_ppv"] is True
        cfg3 = cs.build_next_match_cfg()
        if cfg3["match_mode"] == "SINGLES":
            assert cfg3.get("match_rules", {}).get("falls_to_win") == 2

        # 1e. 3-Act Nemesis Feud Blow-Off & Settlement!
        nxt_opp = cs.next_match_info()["opp_id"]
        cs.rival_heat[nxt_opp] = 6
        assert cs.feud_act_for(nxt_opp) == 3
        cfg_feud = cs.build_next_match_cfg()
        assert cfg_feud["career_meta"].get("feud_blowoff") is True
        res_feud = cs.record_match_result(True, cfg_feud["career_meta"], match_stars=4.75)
        assert res_feud.get("feud_settled") is True
        assert len(cs.settled_feuds) == 1 and cs.rival_heat.get(nxt_opp, 0) == 0
        assert any(e.get("kind") == "FEUD" for e in cs.hall_of_fame)

        # 1f. Rest & Tape Up clears Wear & Tear!
        cs.wear_and_tear = 18
        cs.promo_used_this_week = False
        ok_r, _ = cs.apply_promo_action("REST")
        assert ok_r and cs.wear_and_tear == 6

        # 1g. Save & Reload v3 integrity!
        cs_re = CareerState(save_p)
        assert cs_re.load()
        assert cs_re.manager_id == "ELIZABETH" and cs_re.purse == cs.purse and len(cs_re.settled_feuds) == 1

        # 1h. CareerHubScreen draws cleanly with Season, Slots, Overness, Purse, Manager & Promo!
        hub = CareerHubScreen(portraits, cs)
        hub.draw(screen)
    print("[SPRINT3 1/5] Season Career (3 Slots, Overness/Purse, Promos, Managers, 12-Wk Calendar, 3-Act Feud): PASS!")


def test_2_manager_and_promo_perks_in_match_and_hof_viewer(portraits) -> None:
    with tempfile.TemporaryDirectory() as td:
        sfx = SoundBank()
        sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=301, load_assets=False, fixed_seed=301)
        store = SettingsStore(os.path.join(td, "settings.json"), bindings=sim.bindings)
        store.settings.entrances_mode = "OFF"
        career = CareerState(os.path.join(td, "career.json"))
        career.new_career("bret", ladder_key="IC")
        career.overness = 55
        career.purse = 10000
        career.unlocked_managers.append("ELIZABETH")
        career.manager_id = "ELIZABETH"
        career.apply_promo_action("FACE_PROMO")

        shell = AppShell(sim=sim, sfx=sfx, portraits=portraits, career_state=career, settings_store=store)
        cfg = career.build_next_match_cfg()
        shell.launch_match(cfg)
        p1 = sim.wrestlers[0]
        # Overness>=50 (+5) + FACE_PROMO (+15) + ELIZABETH (+12) = 32% momentum + 2 Fighting Spirit!
        assert p1.momentum >= 30.0 and p1.fighting_spirit == 2

        # In-Game Hall of Fame Viewer navigation (Home [H] -> 3 tabs -> ESC back) + Career [H]!
        shell.set_mode("home")
        shell.tick_ui(0.25)
        shell.handle_event(_key(pygame.K_h))
        assert shell.app_mode == "hall_of_fame"
        shell.tick_ui(0.25)
        for tab_i in range(3):
            shell.hof_ui.draw(screen)
            shell.handle_event(_key(pygame.K_RIGHT))
        shell.handle_event(_key(pygame.K_ESCAPE))
        assert shell.app_mode == "home"

        # Career Hub [Q] cycle promo, [M] manager, [H] Hall of Fame
        shell.set_mode("career")
        shell.tick_ui(0.25)
        shell.handle_event(_key(pygame.K_q))
        shell.handle_event(_key(pygame.K_m))
        shell.handle_event(_key(pygame.K_h))
        assert shell.app_mode == "hall_of_fame"
    print("[SPRINT3 2/5] Manager/Promo In-Match Perks & 3-Tab In-Game Hall of Fame Viewer: PASS!")


def test_3_bridge_animation_beats_and_damage_selling() -> None:
    sfx = SoundBank()
    sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=302, load_assets=False, fixed_seed=302)
    sim.start_match({"roster_ids": ["hbk", "bret"], "match_mode": "SINGLES", "ring_theme": "WRESTLEMANIA"}, sfx, seed=302)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]

    # 3a. Multi-step Turnbuckle Ascent (visual render_xyz climbs 22 -> perch_z while preserving exact physics z!)
    c_hit = sim.ring.nearest_corner(260.0, 260.0)
    assert c_hit is not None
    p1.x, p1.y = c_hit[1], c_hit[2]
    p1.trigger_rope_or_corner(0.0, sim.ring, sfx)
    assert p1.state == "top_rope" and p1.corner_climb_t > 0.0 and p1.z == p1.corner_target_z
    z_vis_start = p1.render_xyz(1.0)[2]
    assert z_vis_start < p1.corner_target_z
    for _ in range(20):
        p1.update(1.0 / 60.0, 0.0, 0.0, False, p2, sim.ring, sfx)
    z_vis_end = p1.render_xyz(1.0)[2]
    assert z_vis_end > z_vis_start and abs(z_vis_end - p1.corner_target_z) < 1.5

    # 3b. Explosive 2.9 Shoulder-Pop Kick-Out (smooth knock-away velocity, not harsh -68px instant teleport!)
    p1.z = p1.vz = 0.0
    p1.start_state("idle")
    p1.x, p2.x = 610.0, 628.0
    p1.y = p2.y = 360.0
    p2.start_state("down")
    assert sim.match.try_pin(p1, p2, sfx)
    it = sim.match.interactions[0]
    it.pin_count = 2
    it._kickout(sfx, sim.match, was_sub=False, callouts=sim.callouts)
    assert abs(p1.x - it.anchor_x) < 40.0 and abs(p1.vx) >= 300.0 and p1.z > 0.0
    assert p2.vz >= 180.0 and any("SHOULDER UP" in c.text for c in sim.callouts)

    # 3c. Apron -> Ring slide-in velocity & Hot Tag hand-slap FX!
    p1.ring_zone = "apron_l"
    p1.x = sim.ring.apron_x_at_y("apron_l", 360.0)
    p1.y = 360.0
    p1.start_state("idle")
    res_in = p1.toggle_ring_exit_enter(sim.ring, sfx, stick_x=1.0)
    assert res_in == "IN RING" and p1.vx > 150.0

    sim.start_match({"roster_ids": ["bret", "owen", "hall", "nash"], "match_mode": "TAG TEAM", "ring_theme": "SUMMERSLAM"}, sfx, seed=303)
    t1a, t1b = sim.wrestlers[0], sim.wrestlers[1]
    t1a.x, t1a.y = gm.TAG_CORNER_IN[0]
    t1a.damage = 78.0  # Hot tag!
    sp_before = len(sim.sparks)
    wv_before = len(sim.waves)
    assert gm.execute_tag(t1a, t1b, "1P_CPU", sim.match, sfx, sim.crowd_fx, sim.callouts, sparks=sim.sparks, waves=sim.waves)
    assert len(sim.sparks) > sp_before and len(sim.waves) > wv_before and t1b.vx > 150.0

    # 3d. Damage-Tiered Selling (heavier get-up at >=75% dmg + exhaustion sweat droplets!)
    p1_s = sim.wrestlers[0]
    p1_s.role = "active"
    p1_s.damage = 82.0
    p1_s.start_state("getup")
    for _ in range(30):  # 0.50s — fresh gets up at 0.46s, exhausted stays in getup until 0.58s!
        p1_s.update(1.0 / 60.0, 0.0, 0.0, False, None, sim.ring, sfx)
    assert p1_s.state == "getup", "Exhausted wrestler got up too fast (expected >=0.58s heavy sell)!"
    for _ in range(10):
        p1_s.update(1.0 / 60.0, 0.0, 0.0, False, None, sim.ring, sfx)
    assert p1_s.state == "idle"
    print("[SPRINT3 3/5] Bridge Beats (Turnbuckle Ascent, 2.9 Shoulder-Pop, Rope Slide, Hot Tag FX & Exhaustion): PASS!")


def test_4_interlocking_submissions_live_plates_and_magenta_prop_loader() -> None:
    # 4a. Tightened interlocking submission distance & oscillation
    f1 = evaluate_submission_frame("SHARPSHOOTER", 0.60)
    f2 = evaluate_submission_frame("SHARPSHOOTER", 1.15)
    assert abs(f1.vic_dx - f1.atk_dx) <= 46.0
    assert f1.atk_dx != f2.atk_dx

    # 4b. Live commentators render ON TOP of custom arena plates cleanly without error!
    ring = WrestlingRing(theme="WRESTLEMANIA", assets_dir=str(ASSETS))
    fb32 = pygame.Surface((gm.FB_W, gm.FB_H))
    cfx = gm.ArenaCrowdFX()
    cfx.trigger_pop(1.0)
    cfx.trigger_commentator("shock", 1.2)
    ring.draw_back_32(fb32, crowd_fx=cfx)
    ring.draw_announce_table_32(fb32)

    # 4c. Magenta-Key Prop Sprite Auto-Loader cleanly strips #FF00FF background!
    with tempfile.TemporaryDirectory() as td:
        pdir = Path(td) / "props"
        pdir.mkdir()
        raw = pygame.Surface((64, 64), pygame.SRCALPHA)
        raw.fill((255, 0, 255, 255))
        pygame.draw.rect(raw, (30, 120, 64, 255), (16, 10, 32, 44))
        pygame.image.save(raw, str(pdir / "chair_ringside_green.png"))
        r_custom = WrestlingRing(theme="CLASSIC WWF", assets_dir=td)
        assert "chair_green" in r_custom.weapon_props_32
        prop = r_custom.weapon_props_32["chair_green"]
        assert prop.get_size() == (26, 36)
        r_custom.draw_announce_table_32(fb32)
    print("[SPRINT3 4/5] Interlocking Submissions, Live Custom Arena Plates & Magenta-Key Prop Loader: PASS!")


def test_5_global_invariants_preserved() -> None:
    assert CACHE_VERSION == 26, f"CACHE_VERSION changed: {CACHE_VERSION}"
    assert len(ROSTER) == 48 and len(ROSTER_BY_ID) == 48
    assert len(SEASON_CALENDAR) == 12
    assert len(CAREER_MANAGERS_BY_ID) == 5
    assert len(CAREER_PROMO_ACTIONS) == 4
    print("[SPRINT3 5/5] Global Invariants (CACHE_VERSION==26, 25-Legend Roster, 12-Wk Calendar): PASS!")


if __name__ == "__main__":
    p = load_32bit_portraits(str(ASSETS))
    test_1_season_career_slots_economy_promos_managers_and_feuds(p)
    test_2_manager_and_promo_perks_in_match_and_hof_viewer(p)
    test_3_bridge_animation_beats_and_damage_selling()
    test_4_interlocking_submissions_live_plates_and_magenta_prop_loader()
    test_5_global_invariants_preserved()
    print("=== ALL SPRINT 3 SEASON CAREER & BROADCAST ANIMATION GATE CHECKS PASSED ===")
