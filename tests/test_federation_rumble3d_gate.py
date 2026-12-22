"""Automated gate for Federation Mode (Booker + Calendar + 12 PPVs + World/IC Titles + Rumble->WM Shot)
and 20-Man Royal Rumble in 3D (5 max in ring, 30s intervals, 20 live 3D legends, HUD & Studio UI).
"""
from __future__ import annotations

import os as _os_feel
_os_feel.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # this gate covers the original (Methodical) tuning

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import numpy as np
import pygame


def test_royal_rumble_20_man_5_max_30s() -> None:
    import play3d
    import prototype as PR
    import roster
    from render3d import hud3d, sim_bridge as SB
    from render3d.camera import CameraDirector

    pygame.init()
    PR.install()
    three_d = set(roster.three_d_ids())
    assert len(three_d) >= 20, f"Expected >= 20 live 3D legends for 20-Man Rumble, got {len(three_d)}"
    SB.LIVE_LEGENDS = three_d

    sim, sfx = play3d.make_match(
        "hogan", "macho", seed=501, headless=True, mode="rumble",
        rumble_size=20, rumble_max_active=5, rumble_interval="30s OFFICIAL",
    )
    rm = sim.rumble
    assert sim.match_mode == "ROYAL RUMBLE"
    assert rm.active is True
    assert rm.size == 20, f"Expected 20-man Rumble, got {rm.size}"
    assert rm.max_active == 5, f"Expected 5-in-ring max, got {rm.max_active}"
    assert rm.interval == 30.0, f"Expected 30.0s interval, got {rm.interval}"
    assert len(rm.stats) == 20
    assert set(rm.stats.keys()).issubset(three_d), "All 20 Rumble entrants must be live 3D legends"
    assert len(rm.active_fighters(sim.wrestlers)) == 2
    assert rm.remaining_total(sim.wrestlers) == 20

    # Pop 3 more entrants -> 5 active in ring -> RING FULL pauses countdown!
    for _ in range(3):
        nxt = rm.pop_next_entrant(sim.match_elapsed)
        assert nxt is not None
        sim.wrestlers.append(sim.spawn_rumble_entrant(*nxt, opening=False))
    assert len(rm.active_fighters(sim.wrestlers)) == 5

    prev_cd = rm.countdown
    for t in range(1, 30):
        sim.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
    assert rm.ring_full_paused is True, "Ring with 5 active fighters must pause countdown at RING FULL"
    assert len(rm.active_fighters(sim.wrestlers)) <= 5

    # Verify 3D sim_bridge emits all 5 finite live rigs & Royal Rumble HUD renders cleanly
    cam = CameraDirector(aspect=16.0 / 9.0)
    cam.snap(SB.focus_points(sim))
    SB.scene(sim, cam.cam)
    live_items = SB.take_live()
    assert len(live_items) == len(rm.active_fighters(sim.wrestlers))
    for it in live_items:
        assert np.all(np.isfinite(it["foot"]))
    surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
    hud3d.draw(surf, sim, 2.0)

    # Eliminating one fighter unpauses RING FULL and sets dramatic 3s countdown for entrant #6!
    victim = next(w for w in rm.active_fighters(sim.wrestlers) if w.control == "CPU")
    attacker = next(w for w in rm.active_fighters(sim.wrestlers) if w is not victim)
    rm.execute_elimination(victim, attacker, "right", sim.wrestlers, sim.ring, sfx, sim.crowd_fx, sim.callouts, sim.match_elapsed, match=sim.match)
    assert len(rm.active_fighters(sim.wrestlers)) == 4
    assert rm.ring_full_paused is False
    assert rm.countdown <= 3.05 and rm.remaining_total(sim.wrestlers) == 19
    print("[PASS] 1. 20-Man Royal Rumble 3D (20 live 3D legends, 5 max in ring, 30s interval, RING FULL pause & elim)")


def test_federation_full_12_month_calendar_and_ppvs() -> None:
    import federation3d as FED

    fed = FED.new_federation(world_champ="hogan", ic_champ="perfect")
    expected_ppvs = [
        "ROYAL RUMBLE",
        "ELIMINATION CHAMBER",
        "WRESTLEMANIA",
        "SPRING STAMPEDE",
        "KING OF THE RING",
        "THE GREAT AMERICAN BASH",
        "BASH AT THE BEACH",
        "SUMMERSLAM",
        "FALL BRAWL WARGAMES",
        "HALLOWEEN HAVOC",
        "SURVIVOR SERIES",
        "STARRCADE",
    ]
    seen_ppvs: list[str] = []
    weekly_shows = 0
    ppv_shows = 0

    # Walk an entire 12-month year: 4 Mondays (3 matches each) + 1 Saturday PPV (4 matches) per month = 60 shows!
    for step_i in range(60):
        if fed.is_ppv:
            assert fed.week == 4, f"PPV must be on Week 4 Saturday, got week {fed.week}"
            assert len(fed.card) == 4, f"PPV {fed.show_name()} must have 4 matches, got {len(fed.card)}"
            seen_ppvs.append(fed.show_name())
            ppv_shows += 1
        else:
            assert 1 <= fed.week <= 4
            assert len(fed.card) == 3, f"Weekly show must have 3 matches, got {len(fed.card)}"
            weekly_shows += 1

        # Quick-sim every match on the card
        for si in range(len(fed.card)):
            fed.quick_sim_match(si)
        assert fed.card_complete() is True
        fed.advance_calendar()

    assert weekly_shows == 48, f"Expected 48 weekly Monday shows/year, got {weekly_shows}"
    assert ppv_shows == 12, f"Expected 12 Saturday PPVs/year, got {ppv_shows}"
    assert seen_ppvs == expected_ppvs, f"PPV order mismatch:\n  got: {seen_ppvs}\n  exp: {expected_ppvs}"
    assert fed.year == 2 and fed.month == 1 and fed.week == 1 and not fed.is_ppv, \
        f"Expected wrap to Year 2 Month 1 Week 1 Monday, got Y{fed.year} M{fed.month} W{fed.week} {fed.show_kind}"
    print("[PASS] 2. Federation 12-month calendar (4 wks/mo, 48x3-match Mondays, exact 12x4-match PPVs, Year 2 wrap)")


def test_rumble_winner_to_wrestlemania_title_shot_and_belts() -> None:
    import federation3d as FED

    fed = FED.new_federation(world_champ="hogan", ic_champ="perfect")
    assert set(fed.titles.keys()) == {"world", "ic", "tag"}
    assert fed.title_holder("world") == "hogan"
    assert fed.title_holder("ic") == "perfect"

    # Jump to Month 1 Week 4 Saturday PPV: ROYAL RUMBLE
    fed.month, fed.week, fed.show_kind = 1, 4, "ppv"
    fed.auto_book_card(force=True)
    assert fed.show_name() == "ROYAL RUMBLE"
    assert fed.card[3].mode == "rumble", "Month 1 Royal Rumble PPV main event must be the 20-Man Royal Rumble"

    # Record Undertaker winning the 20-Man Royal Rumble!
    out_rr = fed.record_match_result(3, "undertaker", stars=4.8)
    assert fed.rumble_winner == "undertaker"
    assert fed.rumble_shot_pending is True
    assert "WRESTLEMANIA" in out_rr["subline"]

    # Advance to Month 3 Week 4 Saturday PPV: WRESTLEMANIA
    fed.month, fed.week, fed.show_kind = 3, 4, "ppv"
    fed.auto_book_card(force=True)
    assert fed.show_name() == "WRESTLEMANIA"
    me = fed.card[3]
    assert me.title_id == "world" and me.is_rumble_shot is True
    assert {me.p1, me.p2} == {"hogan", "undertaker"}, f"Expected Hogan vs Undertaker WM Main Event, got {me.p1} vs {me.p2}"

    # Undertaker defeats Hogan at WrestleMania -> NEW WORLD HEAVYWEIGHT CHAMPION & shot consumed!
    out_wm = fed.record_match_result(3, "undertaker", stars=5.0)
    assert fed.title_holder("world") == "undertaker"
    assert fed.titles["world"].defenses == 0
    assert fed.rumble_shot_pending is False
    assert out_wm["outcome"] == "NEW_CHAMPION" and me.title_changed is True

    # Intercontinental Champion defends successfully -> defense count increments!
    ic_m = fed.card[1]
    assert ic_m.title_id == "ic"
    out_ic = fed.record_match_result(1, "perfect", stars=4.3)
    assert fed.title_holder("ic") == "perfect"
    assert fed.titles["ic"].defenses == 1
    assert out_ic["outcome"] == "TITLE_RETAINED"
    print("[PASS] 3. World & IC Titles, defense/change tracking & Royal Rumble Winner -> WrestleMania Title Shot")


def test_booker_editor_persistence_and_ui_smoke() -> None:
    import exhibition3d as EX
    import federation3d as FED
    import prototype as PR

    pygame.init()
    PR.install()

    with tempfile.TemporaryDirectory() as tmp:
        save_path = Path(tmp) / "federation_3d_save.json"
        store = FED.FederationStore(path=save_path)
        fst = store.start_new(world_champ="hogan", ic_champ="perfect")

        # Booker edits Match 0: cycle mode -> tag, verify 4 unique wrestlers, cycle back -> singles, put World Title on line!
        fst.cycle_match_mode(0, 1)
        assert fst.card[0].mode == "tag"
        m0 = fst.card[0]
        assert len({m0.p1, m0.p2, m0.p1_partner, m0.p2_partner}) == 4, "Tag edit must keep 4 clone-free wrestlers"
        fst.cycle_match_mode(0, -1)
        assert fst.card[0].mode == "singles"
        fst.cycle_match_title(0)
        assert fst.card[0].title_id == "world"
        assert "hogan" in (fst.card[0].p1, fst.card[0].p2), "Putting World Title on line must include World Champion"
        fst.cycle_wrestler(0, "p2", 1)
        assert fst.card[0].p1 != fst.card[0].p2

        # Save & reload JSON persistence check
        store.save()
        assert save_path.exists()
        store2 = FED.FederationStore(path=save_path)
        assert store2.state is not None
        assert store2.state.title_holder("world") == "hogan"
        assert store2.state.card[0].title_id == "world"
        assert store2.state.card[0].p2 == fst.card[0].p2

        # Studio UI smoke test: 4-tile Main Menu, 7-mode Match Type, Federation Hub & Booker Editor
        legends = EX._setup()
        surf = pygame.Surface(EX.SIZE, pygame.SRCALPHA)
        menu = EX.Menu(legends, {}, {})
        # WRC2.2: the mode tiles plus SETTINGS, ROSTER and QUIT
        modes = [t[2] for t in EX.TITLE_TILES if t[2] not in ("quit", "settings", "roster")]   # WRC10.4 SETTINGS, WRC13 ROSTER
        assert modes == ["exhibition", "career", "title_ladder", "federation", "rumble", "dojo"], modes   # WRC18, WRC22
        assert (ROOT / "assets" / "ui3d" / "tile_federation.png").exists()
        assert (ROOT / "assets" / "ui3d" / "tile_royal_rumble.png").exists()

        menu.draw_title(surf, 1.0, 2, store=None, fed_store=store2)
        menu.draw_type(surf, 1.0, 2, "hogan", "undertaker")
        menu.draw_fed_hub(surf, 1.0, store2.state, 0, toast="BOOKER TEST")
        menu.draw_fed_edit(surf, 1.0, store2.state, 0, 0)
    print("[PASS] 4. Booker editor, clone-free cycling, JSON save/reload & Studio UI smoke tests")


def test_mouse_booker_desk_and_rivalries_engine() -> None:
    """Gate 5: Mouse+KB hit-map scaling, visual 24-portrait Match Builder, Rivalries & Pre/Post hooks."""
    import pygame
    import exhibition3d as EX
    import federation3d as FED
    from ui_mouse import UiHitMap, screen_to_logical

    pygame.init()
    # Resolution scaling & hit priority check
    assert screen_to_logical(960, 540, (1920, 1080), (1280, 720)) == (640, 360)
    hm = UiHitMap()
    hm.add(pygame.Rect(10, 10, 100, 100), "bg", None, priority=1)
    hm.add(pygame.Rect(20, 20, 40, 40), "modal_btn", "ok", priority=12)
    assert hm.hit(30, 30).action == "modal_btn"
    assert hm.hit(90, 90).action == "bg"

    with tempfile.TemporaryDirectory() as tmp:
        sp = Path(tmp) / "fed_v2.json"
        store = FED.FederationStore(path=sp)
        fst = store.start_new(world_champ="hogan", ic_champ="perfect")
        assert len(fst.active_rivalries()) >= 2, "New federation should seed starter rivalries"

        # Create custom rivalry, escalate to Blood Feud, book onto tonight's card, set pre/post hooks
        riv = fst.create_rivalry(["rude"], ["mountie"], kind="singles", heat=40, target_ppv_month=4)
        assert riv is not None and riv.intensity_label() == "HEATED"
        fst.escalate_rivalry(riv.rivalry_id, 35, "SHOCK STICK AMBUSH")
        assert riv.heat == 75 and riv.intensity_label() == "BLOOD FEUD"
        assert fst.book_rivalry_on_card(riv.rivalry_id, 0)
        assert fst.card[0].rivalry_id == riv.rivalry_id
        fst.set_match_angles(0, pre_angle="ambush", post_angle="beatdown")

        # Direct mouse portrait assignment (clone-free swap!) + slot reorder + swap sides
        assert fst.set_wrestler(1, "p1", "ax") and fst.set_wrestler(1, "p2", "hawk")
        assert fst.swap_match_sides(1) and fst.card[1].p1 == "hawk" and fst.card[1].p2 == "ax"
        p0_before = fst.card[0].p1
        assert fst.swap_match_slots(0, 2) and fst.card[2].p1 == p0_before

        # Playing linked Blood Feud match adds star bonus & increases heat from pre/post hooks
        h_before = riv.heat
        out = fst.record_match_result(2, "rude", stars=3.6)
        assert fst.card[2].stars > 4.0, f"Expected Blood Feud star bonus, got {fst.card[2].stars}"
        assert riv.heat > h_before, f"Expected pre/post hooks to boost heat ({h_before} -> {riv.heat})"
        assert out.get("rivalry_note")

        # Persist v2 JSON & reload cleanly
        store.save()
        store2 = FED.FederationStore(path=sp)
        assert store2.state is not None
        assert any(r.rivalry_id == riv.rivalry_id and r.heat == riv.heat for r in store2.state.rivalries)
        assert store2.state.card[2].pre_angle == "ambush" and store2.state.card[2].post_angle == "beatdown"

        # Verify clickable hit zones across Tab 0 (Card), Tab 1 (Rivalries), Match Builder, and New Rivalry modal
        legends = EX._setup()
        surf = pygame.Surface(EX.SIZE, pygame.SRCALPHA)
        menu = EX.Menu(legends, {}, {})
        menu.draw_fed_hub(surf, 1.0, store2.state, 0, tab=0, mouse_pos=(600, 200))
        acts0 = {z.action for z in menu.hits.zones()}
        assert {"fed_tab", "fed_select_slot", "fed_play1", "fed_change_wrestler", "edit_mode", "edit_title", "fed_sim_all"}.issubset(acts0), acts0

        menu.draw_fed_hub(surf, 1.0, store2.state, 0, tab=1, mouse_pos=(200, 200))
        acts1 = {z.action for z in menu.hits.zones()}
        assert {"fed_tab", "fed_new_rivalry", "fed_book_rivalry", "fed_promo_rivalry", "fed_end_rivalry"}.issubset(acts1)

        menu.draw_fed_edit(surf, 1.0, store2.state, 0, 0, mouse_pos=(300, 420), pick_field="p2")
        acts_e = {z.action for z in menu.hits.zones()}
        assert {"edit_mode", "edit_title", "edit_pre_angle", "edit_post_angle", "edit_pick_legend", "edit_close"}.issubset(acts_e)
        assert sum(1 for z in menu.hits.zones() if z.action == "edit_pick_legend") == len(legends)

        draft = {"kind": "singles", "title_id": None, "heat": 55, "target_ppv_month": 3, "a1": "hogan", "b1": "rude", "a2": "macho", "b2": "perfect", "focus": "a1"}
        menu.draw_fed_rivalry_new(surf, 1.0, store2.state, draft, mouse_pos=(300, 420))
        assert {"riv_confirm", "riv_kind", "riv_pick_legend"}.issubset({z.action for z in menu.hits.zones()})
    print("[PASS] 5. Mouse+KB Booker Desk (24-portrait picker, clickable tabs/cards) & Rivalries/Pre-Post Hooks engine verified")


def test_tag_team_title_teams_manager_and_contender_rankings() -> None:
    """Gate 6: World Tag Team Championship, Custom Tag Teams + 3D Entrance Chyrons,
    Face/Heel turns, Top-5 Contender Rankings, v2->v3 save migration & Tabs 3-4 UI."""
    import json
    import tempfile
    import pygame
    import exhibition3d as EX
    import federation3d as FED
    import play3d
    from render3d.entrance3d import EntranceDirector

    pygame.init()
    with tempfile.TemporaryDirectory() as tmp:
        sp = Path(tmp) / "fed_v3.json"
        store = FED.FederationStore(path=sp)
        fst = store.start_new(world_champ="hogan", ic_champ="perfect")

        # 1. World Tag Team Title + seeded iconic teams
        assert "tag" in fst.titles and fst.titles["tag"].holder_partner is not None
        assert len(fst.active_teams()) >= 4

        # 2. Custom Tag Team creation + live 3D EntranceDirector duo chyron integration
        custom_tm = fst.create_team("rude", "mountie", "THE EMPIRE SYNDICATE", tagline="RAVISHING LAW & ORDER", alignment="HEEL")
        assert custom_tm is not None and custom_tm.name == "THE EMPIRE SYNDICATE"
        sim, _ = play3d.make_match(
            "rude", "hawk", 777, headless=True, mode="tag",
            p1_partner="mountie", p2_partner="animal",
        )
        ent_dir = EntranceDirector(sim, is_title_match=True, custom_teams=fst.custom_teams_map())
        slot_names = {s.name for s in ent_dir.slots}
        assert "THE EMPIRE SYNDICATE" in slot_names, f"Expected custom team chyron in {slot_names}"
        assert "THE LEGION OF DOOM" in slot_names

        # 3. Face/Heel alignment flip + Top-5 Contender Rankings + #1 promotion + 1-click Title Defense
        al0 = fst.alignment_for("hogan")
        assert fst.toggle_alignment("hogan") != al0
        assert fst.set_number_one_contender("world", "rude")
        w_ranks = fst.contender_rankings("world", limit=5)
        assert len(w_ranks) == 5 and w_ranks[0]["id"] == "rude" and w_ranks[0]["is_manual"]

        assert fst.set_number_one_contender("tag", custom_tm.team_id)
        t_ranks = fst.contender_rankings("tag", limit=5)
        assert t_ranks and t_ranks[0]["id"] == custom_tm.team_id

        # 1-click Book Tag Title Defense Tonight & verify title change + Tag Team W-L tracking!
        assert fst.book_title_defense_on_card("tag", 0)
        bm0 = fst.card[0]
        assert bm0.mode == "tag" and bm0.title_id == "tag"
        assert {bm0.p2, bm0.p2_partner} == {"rude", "mountie"}
        out = fst.record_match_result(0, "rude", stars=4.2, winner_side=1)
        assert out["outcome"] == "NEW_CHAMPION" and bm0.title_changed
        assert fst.titles["tag"].holder_pair() == {"rude", "mountie"}
        assert fst.titles["tag"].team_name == "THE EMPIRE SYNDICATE"
        assert custom_tm.wins == 1 and len(fst.titles["tag"].history) >= 1

        # Match Builder allows "tag" title on tag mode & rejects "world" on tag mode
        fst.set_match_mode(1, "tag")
        fst.set_match_title(1, "tag")
        assert fst.card[1].title_id == "tag"
        assert fst.titles["tag"].holder_pair() == {fst.card[1].p1, fst.card[1].p1_partner}

        # 4. v3 persistence + seamless v2 -> v3 migration check
        store.save()
        raw_v3 = json.loads(sp.read_text(encoding="utf-8"))
        assert raw_v3["version"] >= 3
        store_re = FED.FederationStore(path=sp)
        assert store_re.state is not None
        assert store_re.state.titles["tag"].team_name == "THE EMPIRE SYNDICATE"
        assert store_re.state.alignment_for("hogan") != al0

        # Simulate legacy v2 save without tag title or teams
        v2_dict = dict(raw_v3)
        v2_dict["version"] = 2
        v2_dict["titles"] = {k: v for k, v in raw_v3["titles"].items() if k != "tag"}
        v2_dict.pop("teams", None)
        v2_dict.pop("roster_alignment", None)
        migrated = FED.FederationState.from_dict(v2_dict)
        assert "tag" in migrated.titles and migrated.titles["tag"].holder_partner is not None
        assert len(migrated.active_teams()) >= 4

        # 5. Tabs 3 (Roster + Tag Teams), Tab 4 (Titles & Ranks), and Create Team Modal UI HitZones
        legends = EX._setup()
        surf = pygame.Surface(EX.SIZE, pygame.SRCALPHA)
        menu = EX.Menu(legends, {}, {})
        menu.draw_fed_hub(surf, 1.0, store_re.state, 0, tab=2, roster_subtab=0, sel_lid="rude", mouse_pos=(900, 480))
        acts_r0 = {z.action for z in menu.hits.zones()}
        assert {"fed_roster_sub", "fed_roster_pick", "fed_toggle_align", "fed_set_contender", "fed_crown_single", "fed_new_team"}.issubset(acts_r0)

        menu.draw_fed_hub(surf, 1.0, store_re.state, 0, tab=2, roster_subtab=1, mouse_pos=(200, 200))
        acts_r1 = {z.action for z in menu.hits.zones()}
        assert {"fed_book_team", "fed_set_contender", "fed_crown_tag", "fed_disband_team", "fed_new_team"}.issubset(acts_r1)

        menu.draw_fed_hub(surf, 1.0, store_re.state, 0, tab=3, mouse_pos=(200, 280))
        acts_t3 = {z.action for z in menu.hits.zones()}
        assert {"fed_book_title", "fed_set_contender"}.issubset(acts_t3)

        tdraft = {"name": "POWER & GLORY", "alignment": "HEEL", "m1": "rude", "m2": "mountie", "focus": "m1"}
        menu.draw_fed_team_new(surf, 1.0, store_re.state, tdraft, mouse_pos=(400, 420))
        acts_tm = {z.action for z in menu.hits.zones()}
        assert {"team_confirm", "team_cancel", "team_preset_name", "team_align", "team_pick_legend"}.issubset(acts_tm)
        assert sum(1 for z in menu.hits.zones() if z.action == "team_pick_legend") == len(legends)
    print("[PASS] 6. World Tag Team Title, Custom Teams + 3D Entrance Chyrons, Face/Heel & Top-5 Rankings verified")


def test_phase4_and_phase5_almanac_slots_prebooking_awards_and_3d_payoffs() -> None:
    """Gate 7: Multi-slot saves (1..3), PPV pre-booking & ring overrides, Year-End Awards,
    Tabs 5 & 6 UI hit zones, hot streaks, rivalry entrance chyrons & post-match 3D payoffs."""
    import tempfile
    import pygame
    import commentary
    import exhibition3d as EX
    import federation3d as FED
    import play3d
    from render3d.entrance3d import EntranceDirector
    from render3d import hud3d

    pygame.init()
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "fed_slots.json"
        store = FED.FederationStore(path=base, slot=1)
        s1 = store.start_new(world_champ="hogan", ic_champ="perfect", fed_name="GOLDEN ERA WWF", default_ring="wwf")
        assert store.active_slot == 1 and s1.fed_name == "GOLDEN ERA WWF"

        # Switch to Slot 2 & verify complete isolation from Slot 1
        store.switch_slot(2)
        s2 = store.start_new(world_champ="rude", ic_champ="vader", fed_name="WCW NITRO", weekly_show_name="MONDAY NITRO", default_ring="wcw")
        assert store.active_slot == 2 and s2.show_name() == "MONDAY NITRO"
        assert store.slot_summary(1)["fed_name"] == "GOLDEN ERA WWF"
        assert store.slot_summary(2)["fed_name"] == "WCW NITRO"
        assert store.slot_summary(3)["exists"] is False

        # Switch back to Slot 1 & verify PPV Pre-Booking + Ring Override injection!
        store.switch_slot(1)
        fst = store.ensure_active()
        assert fst.fed_name == "GOLDEN ERA WWF"
        fst.set_ppv_ring(1, "nwo")
        assert fst.ppv_ring_for(1) == "nwo"
        assert fst.prebook_ppv_match(1, "cage", "hogan", "rude", title_id="world", label="PREBOOKED CAGE")
        assert len(fst.prebooked_matches_for(1)) == 1

        # Advance through Month 1 Weeks 1..4 Mondays -> Saturday PPV (Royal Rumble)
        for _ in range(4):
            fst.sim_all_remaining()
            fst.advance_calendar()
        assert fst.is_ppv and fst.month == 1 and fst.ring_theme == "nwo"
        assert any(m.mode == "cage" and m.p1 == "hogan" and m.p2 == "rude" and m.title_id == "world" for m in fst.card), \
            "Pre-booked PPV match should auto-inject onto the Week 4 Saturday PPV card!"

        # Track hot-streak + post-match angle payoff metadata
        fst.set_match_angles(0, post_angle="beatdown")
        out = fst.record_match_result(0, fst.card[0].p1, stars=4.6)
        assert out.get("post_angle_code") == "beatdown" and "BEATDOWN" in str(out.get("post_angle_text", ""))

        # Simulate rest of Year 1 (through Month 12 Saturday PPV -> Year 2) and verify Year-End Awards!
        guard = 0
        while fst.year == 1 and guard < 80:
            fst.sim_all_remaining()
            fst.advance_calendar()
            guard += 1
        assert fst.year == 2 and len(fst.year_awards) == 1
        aw = fst.year_awards[0]
        assert aw["year"] == 1 and aw["wrestler_of_year"] and aw["match_of_year"]

        # Phase 5: Commentary storyline hooks + Rivalry Entrance Chyron + Post-Match Payoff Result Card
        ce = commentary.CommentaryEngine()
        for ev_k in ("fed_blood_feud", "fed_title_defense", "fed_hot_streak", "fed_post_beatdown", "fed_post_run_in", "fed_post_handshake"):
            assert ce.trigger(ev_k, a="HULK HOGAN", b="RICK RUDE", move="WORLD TITLE", arena="WRESTLEMANIA", priority=99)
            ce.reset()

        sim, _ = play3d.make_match("hogan", "rude", 101, headless=True, mode="cage")
        ent = EntranceDirector(
            sim, is_title_match=True, champ_id="hogan",
            rivalry_banner=("BLOOD FEUD", 92), title_ribbon="WORLD HEAVYWEIGHT CHAMPION",
        )
        assert ent.rivalry_banner == ("BLOOD FEUD", 92) and ent.excite >= 0.65
        ent.active_idx = 1
        ent.t = 3.0
        surf = pygame.Surface(EX.SIZE, pygame.SRCALPHA)
        hud3d.draw_entrance(surf, ent, 3.0, ladder_banner=("WRESTLEMANIA", "WORLD TITLE", True))
        mock_sim = type("S", (), {"match": type("M", (), {
            "is_victory": True, "winner": sim.wrestlers[0], "banner_text": "PINFALL!",
            "sim_rating": type("R", (), {"stars": 4.8})(),
        })()})()
        assert hud3d.draw_result(surf, mock_sim, 2.0, ladder_outcome=out)

        # Tabs 5 (Almanac) & 6 (Settings) clickable hit zones
        legends = EX._setup()
        menu = EX.Menu(legends, {}, {})
        menu.draw_fed_hub(surf, 1.0, fst, 0, tab=4, mouse_pos=(200, 200), almanac_month=3, fed_store=store)
        acts4 = {z.action for z in menu.hits.zones()}
        assert {"fed_almanac_month", "fed_ppv_ring_cycle", "fed_prebook_world", "fed_prebook_feud", "fed_prebook_tag"}.issubset(acts4)

        menu.draw_fed_hub(surf, 1.0, fst, 0, tab=5, mouse_pos=(200, 200), fed_store=store, settings_focus="fed_name")
        acts5 = {z.action for z in menu.hits.zones()}
        assert {"fed_switch_slot", "fed_save_now", "fed_focus_input", "fed_set_ring", "fed_set_diff", "fed_set_entrances", "fed_wiz_launch"}.issubset(acts5)
    print("[PASS] 7. Multi-Slot Saves, PPV Pre-Booking, Year-End Awards, Tabs 5-6 & Phase 5 3D Storyline Payoffs verified")


def test_claude_cli_booker_bridge_and_modal() -> None:
    """Gate 8: Claude CLI Booker JSON envelope parsing, alias resolution, played-slot protection,
    async ClaudeBookerSession worker & in-game `draw_fed_claude` modal hit zones."""
    import json
    import time
    import pygame
    import claude_booker as CB
    import exhibition3d as EX
    import federation3d as FED

    pygame.init()
    fst = FED.new_federation(world_champ="hogan", ic_champ="perfect")
    # Lock slot 0 as played so we verify Claude can NEVER overwrite a finished match!
    fst.quick_sim_match(0)
    locked_summary = fst.card[0].summary

    # Verify prompt construction includes all live 3D roster IDs & locked slot marker
    prompt_str = CB.build_booker_prompt(fst, "Book Hogan vs Rick Rude in a Steel Cage!")
    assert "PLAYED-LOCKED" in prompt_str and "rude=" in prompt_str and "mountie=" in prompt_str

    # Verify envelope extraction (Claude CLI --output-format json wrapping fenced JSON)
    sample_plan = {
        "booker_note": "Main Event Steel Cage set & new heel syndicate formed!",
        "turns": [{"id": "The Undertaker", "alignment": "HEEL"}],
        "create_teams": [{"member_a": "Rick Rude", "member_b": "The Mountie", "name": "RAVISHING LAW", "alignment": "HEEL"}],
        "create_rivalries": [{"kind": "singles", "side_a": ["Hulk Hogan"], "side_b": ["Rick Rude"], "heat": 82, "title_id": "world", "target_ppv_month": 3}],
        "card_slots": [
            {"slot_idx": 0, "mode": "tables", "p1": "vader", "p2": "bundy"},  # MUST be ignored (played!)
            {"slot_idx": 2, "mode": "cage", "p1": "Hulk Hogan", "p2": "Rick Rude", "title_id": "world", "pre_angle": "ambush", "post_angle": "beatdown"},
        ],
        "prebook_ppv": [{"month": 3, "mode": "cage", "p1": "hogan", "p2": "rude", "title_id": "world", "label": "WRESTLEMANIA BLOWOFF"}],
        "headlines": ["RAVISHING LAW FORMS ON MONDAY NIGHT!"],
    }
    envelope = json.dumps({"type": "result", "is_error": False, "result": f"```json\n{json.dumps(sample_plan)}\n```"})
    parsed = CB.extract_json_object(envelope)
    assert parsed["booker_note"] == sample_plan["booker_note"]

    # Verify async background session submit + poll_apply
    sess = CB.ClaudeBookerSession(runner=lambda _p: parsed)
    sess.cli_path = "claude.exe"
    assert sess.submit(fst, "Book Hogan vs Rick Rude")
    res = None
    for _ in range(80):
        res = sess.poll_apply(fst)
        if res is not None:
            break
        time.sleep(0.01)
    assert res is not None and len(res["changes"]) >= 4
    assert fst.card[0].summary == locked_summary, "Played match slot 0 must never be overwritten!"
    assert fst.card[2].mode == "cage" and fst.card[2].p1 == "hogan" and fst.card[2].p2 == "rude" and fst.card[2].title_id == "world"
    assert fst.card[2].pre_angle == "ambush" and fst.card[2].post_angle == "beatdown"
    assert fst.alignment_for("undertaker") == "HEEL"
    assert fst.find_team_for_pair("rude", "mountie") is not None
    assert len(fst.prebooked_matches_for(3)) == 1

    # Verify Claude AI Booker button on Tab 0 + Modal HitZones
    legends = EX._setup()
    surf = pygame.Surface(EX.SIZE, pygame.SRCALPHA)
    menu = EX.Menu(legends, {}, {})
    menu.draw_fed_hub(surf, 1.0, fst, 0, tab=0, mouse_pos=(800, 78))
    assert "fed_claude" in {z.action for z in menu.hits.zones()}
    menu.draw_fed_claude(surf, 1.0, fst, sess, "Book Hogan vs Rude", mouse_pos=(200, 260))
    acts_c = {z.action for z in menu.hits.zones()}
    assert {"claude_send", "claude_paste", "claude_clear", "claude_preset", "claude_close", "claude_view_card"}.issubset(acts_c)
    print("[PASS] 8. Claude CLI AI Head Booker bridge, async session, played-slot guard & modal UI verified")


def main() -> None:
    test_royal_rumble_20_man_5_max_30s()
    test_federation_full_12_month_calendar_and_ppvs()
    test_rumble_winner_to_wrestlemania_title_shot_and_belts()
    test_booker_editor_persistence_and_ui_smoke()
    test_mouse_booker_desk_and_rivalries_engine()
    test_tag_team_title_teams_manager_and_contender_rankings()
    test_phase4_and_phase5_almanac_slots_prebooking_awards_and_3d_payoffs()
    test_claude_cli_booker_bridge_and_modal()
    print("\nALL 8 FEDERATION MODE, CLAUDE CLI BOOKER & ROYAL RUMBLE 3D GATES PASSED!")


if __name__ == "__main__":
    main()
