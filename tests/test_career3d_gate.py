"""Comprehensive Verification Gate for Superstar Career Mode 3D (CM-1 through CM-6).

Verifies:
  1. Rookie CAW (68 OVR) & 36-Legend onboarding, live 3D rig alias registration, and 3-slot JSON persistence
  2. RPG Training Gym upgrades, Perks (3 slots), Managers, 36-Finisher swap & live MatchSimulation combat modifiers
  3. Weekly Backstage Actions, Live 3D AngleDirector3D promo cutscenes, Backstage Dilemmas & TV Quick-Sim vs PPV lock
  4. Multi-month calendar (4 wks/mo x 12 PPVs), Royal Rumble -> WrestleMania, MITB Cash-In, Titles & Hall of Fame Induction
  5. Broadcast Studio 5-Tab Career Hub UI rendering (all 7 Career screens + TITLE_TILES integration + clickable hit targets)
"""
from __future__ import annotations

import os
from pathlib import Path
import sys
import tempfile

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import pygame

import career3d as C3
from render3d import sim_bridge as SB


def test_1_onboarding_caw_legend_and_3_slot_saves() -> None:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        store = C3.CareerStore(root_dir=tmp)

        # Path A: Rookie CAW starting at 68 OVR with bespoke finisher
        st_caw = C3.create_caw_career(
            1, "IRON TITAN", archetype="powerhouse", alignment="FACE",
            base_legend="hogan", finisher="TOMBSTONE PILEDRIVER", finisher_type="impact",
        )
        assert st_caw.is_caw and 66 <= st_caw.ovr <= 70, f"Expected ~68 OVR Rookie CAW, got {st_caw.ovr}"
        assert st_caw.player_id in SB.LIVE_LEGENDS
        rig = SB._live_rig(st_caw.player_id)
        assert rig is not None and rig.legend == "hogan"
        assert store.save(st_caw)

        # Path B: Any of the 36 Legends in Slot 2
        st_leg = C3.create_legend_career(2, "bret", difficulty="HARD")
        assert not st_leg.is_caw and st_leg.player_id == "bret" and st_leg.finisher == "SHARPSHOOTER"
        assert store.save(st_leg)

        # Reload store from disk and verify summaries & persistence
        store2 = C3.CareerStore(root_dir=tmp)
        s1 = store2.slot_summary(1)
        s2 = store2.slot_summary(2)
        s3 = store2.slot_summary(3)
        assert s1 is not None and s1["player_name"] == "IRON TITAN" and s1["is_caw"]
        assert s2 is not None and s2["player_name"] == "BRET HART" and not s2["is_caw"]
        assert s3 is None
        loaded = store2.load_slot(1)
        assert loaded is not None and loaded.finisher == "TOMBSTONE PILEDRIVER" and loaded.next_match is not None
        store2.delete_slot(2)
        assert store2.slot_summary(2) is None
    print("[PASS] 1. Rookie CAW (68 OVR + LiveRig alias) & Legend onboarding + 3-slot save/load/delete")


def test_2_rpg_gym_perks_managers_and_live_combat_modifiers() -> None:
    st = C3.create_caw_career(1, "NOVA STRIKER", archetype="showstopper", alignment="FACE", base_legend="hbk")
    st.sp = 25
    st.cash = 30000
    st.overness = 60

    old_str = st.attrs["strength"]
    ok_u, _ = C3.upgrade_attribute(st, "strength")
    assert ok_u and st.attrs["strength"] == old_str + 2

    # Equip 3 perks + hire manager + swap finisher from 36-finisher library
    for pid in ("crowd_darling", "second_wind", "dirty_strategist"):
        ok_p, _ = C3.toggle_or_buy_perk(st, pid)
        assert ok_p
    assert len(st.equipped_perks) == 3

    ok_m, _ = C3.hire_or_select_manager(st, "ELIZABETH")
    assert ok_m and st.manager_id == "ELIZABETH"

    fins = C3.all_36_finisher_choices()
    assert len(fins) >= 30
    ok_f, _ = C3.set_career_finisher(st, "VADER BOMB", "impact")
    assert ok_f and st.finisher == "VADER BOMB"

    # Launch real live 3D MatchSimulation with Rookie CAW and verify modifiers apply!
    import play3d
    import prototype
    prototype.install()
    sim, sfx = play3d.make_match(st.player_id, "rude", seed=42, headless=True)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    C3.apply_career_modifiers_to_sim(st, sim, p1, p2)
    assert p1.finisher_name == "VADER BOMB"
    assert p1.momentum >= 28.0, f"Expected Elizabeth (+15) + Second Wind (+14) momentum, got {p1.momentum}"
    assert p2.damage >= 8.0, f"Expected Dirty Strategist opponent start damage >= 8, got {p2.damage}"
    assert getattr(p1, "career_mom_mult", 1.0) > 1.0
    for _ in range(12):
        sim.step_fixed_tick(1.0 / 60.0, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
    print("[PASS] 2. RPG Gym, 3-slot Perks, Managers, 36-Finisher swap & live Rookie CAW combat modifiers")


def test_3_weekly_promos_dilemmas_and_quick_sim_vs_ppv() -> None:
    st = C3.create_legend_career(1, "macho")
    # Weekly 3D Promo Action
    ok_a, msg_a, ang = C3.perform_weekly_action(st, "promo_face")
    assert ok_a and ang is not None and len(ang.beats) >= 2
    ang.update(0.5)
    assert not ang.done
    ang.skip()
    assert ang.done
    # Second weekly action in same week must be blocked
    ok_dup, _, _ = C3.perform_weekly_action(st, "media")
    assert not ok_dup

    # Quick-Sim TV weeks 1, 2, 3 -> reaches Week 4 PPV!
    for wk in (1, 2, 3):
        assert st.week == wk and not st.is_ppv
        ok_s, rec = C3.quick_sim_tv_match(st)
        assert ok_s and isinstance(rec, C3.CareerRecap) and rec.simmed
        if st.pending_dilemma:
            hl = C3.resolve_dilemma(st, 0)
            assert hl and st.pending_dilemma is None

    # Week 4 is PPV -> Quick-Sim MUST refuse so PPVs are played live!
    assert st.week == 4 and st.is_ppv
    ok_ppv_sim, err_msg = C3.quick_sim_tv_match(st)
    assert not ok_ppv_sim and "PPV" in str(err_msg)
    print("[PASS] 3. Weekly 3D Promo (AngleDirector3D), Dilemma resolution, TV Quick-Sim & Week-4 PPV live gate")


def test_4_titles_rumble_mitb_and_hall_of_fame() -> None:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        st = C3.create_legend_career(1, "undertaker")
        # Win Month 1 Royal Rumble
        st.month, st.week = 1, 4
        C3.generate_next_match(st)
        assert st.next_match.mode == "rumble"
        rec_rr = C3.record_career_match_result(st, won=True, stars=4.6, finishers_hit=2)
        assert st.royal_rumble_winner_year == 1 and "royal_rumble_winner" in st.milestones

        # Jump to Month 3 WrestleMania -> auto-booked into World Title Main Event!
        st.month, st.week = 3, 4
        C3.generate_next_match(st)
        assert st.next_match.title_id == "world" and "WRESTLEMANIA" in st.next_match.label
        rec_wm = C3.record_career_match_result(st, won=True, stars=4.9, finishers_hit=2)
        assert st.holds_title("world")
        assert "world_champion" in st.milestones and "wrestlemania_main_event" in st.milestones
        assert "five_star_classic" in st.milestones

        # Capture IC Title & MITB cash-in test on fresh state
        st.champions["world"] = "hogan"
        st.mitb_holder = True
        ok_ci, _ = C3.trigger_mitb_cash_in(st)
        assert ok_ci and st.next_match.is_cash_in and st.next_match.title_id == "world"
        C3.record_career_match_result(st, won=True, stars=4.2, finishers_hit=1)
        assert st.holds_title("world") and not st.mitb_holder

        # Unlock IC & Tag + 90 OVR to easily cross 6/10 Hall of Fame threshold
        for k in C3.ATTR_NAMES:
            st.attrs[k] = 92
        C3.challenge_for_title(st, "tag")
        C3.record_career_match_result(st, won=True, stars=4.1, finishers_hit=1)
        assert st.can_induct_hof(), f"Expected HOF qualification, milestones={st.milestones}"
        ok_h, msg_h = C3.induct_into_hall_of_fame(st, root_dir=tmp)
        assert ok_h and st.hof_inducted
        plaques = C3.load_hall_of_fame(root_dir=tmp)
        assert len(plaques) == 1 and plaques[0]["player_id"] == "undertaker"
    print(f"[PASS] 4. Royal Rumble -> WrestleMania World Title, MITB Cash-In, Tag Title & Hall of Fame Induction ({len(st.milestones)}/10 milestones)")


def test_5_broadcast_career_hub_ui_all_screens() -> None:
    pygame.init()
    surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
    import exhibition3d as EX
    from ui3d import career_hub as CHUB
    import roster as R

    assert any(t[0] == "CAREER MODE" for t in EX.TITLE_TILES), "CAREER MODE tile missing from TITLE_TILES!"
    legends = [R.ROSTER_BY_ID[i] for i in R.three_d_ids()]
    dummy_img = pygame.Surface((64, 64), pygame.SRCALPHA)
    menu = EX.Menu(legends, {x["id"]: dummy_img for x in legends}, {x["id"]: dummy_img for x in legends})

    with tempfile.TemporaryDirectory() as td:
        store = C3.CareerStore(root_dir=Path(td))
        st = C3.create_caw_career(1, "ATLAS", archetype="technician", alignment="FACE", base_legend="bret")
        store.save(st)

        # Render Title with Career badge
        menu.draw_title(surf, 0.5, 1, career_store=store)
        assert any(z.action == "main_tile" for z in menu.hits.zones())

        # Render Save Slots
        CHUB.draw_career_slots(menu, surf, 0.5, store, 0)
        assert any(z.action == "career_slot_resume" for z in menu.hits.zones())

        # Render Rookie CAW & Legend Onboarding
        draft = {"slot": 2, "name": "BLITZ", "archetype": "brawler", "alignment": "HEEL",
                 "base_legend": "vader", "finisher": "VADER BOMB", "finisher_type": "impact", "difficulty": "NORMAL"}
        CHUB.draw_career_new_caw(menu, surf, 0.5, draft, 0)
        assert any(z.action == "caw_confirm_start" for z in menu.hits.zones())
        CHUB.draw_career_new_legend(menu, surf, 0.5, 2, 0, 1)
        assert any(z.action == "career_legend_confirm" for z in menu.hits.zones())

        # Render ALL 5 Career Hub Tabs
        for tab_i in range(len(CHUB.CAREER_TABS)):
            CHUB.draw_career_hub(menu, surf, 0.5, st, tab_i, 0)
            assert any(z.action == "career_tab" for z in menu.hits.zones())

        # Render Dilemma & Recap
        st.pending_dilemma = C3.CAREER_DILEMMAS[0]
        CHUB.draw_career_dilemma(menu, surf, 0.5, st)
        assert any(z.action == "career_dilemma_choice" for z in menu.hits.zones())

        rec = C3.record_career_match_result(st, won=True, stars=4.2, finishers_hit=1)
        CHUB.draw_career_recap(menu, surf, 0.5, st, rec)
        assert any(z.action == "career_recap_continue" for z in menu.hits.zones())
    print("[PASS] 5. Broadcast Studio Career UI: Title tile, Slots, CAW/Legend Creators, all 5 Hub tabs, Dilemma & Recap")


if __name__ == "__main__":
    test_1_onboarding_caw_legend_and_3_slot_saves()
    test_2_rpg_gym_perks_managers_and_live_combat_modifiers()
    test_3_weekly_promos_dilemmas_and_quick_sim_vs_ppv()
    test_4_titles_rumble_mitb_and_hall_of_fame()
    test_5_broadcast_career_hub_ui_all_screens()
    print("\nALL 5 CAREER MODE 3D VERIFICATION GATES PASSED!")
