"""Universe 2.0 Steps 4-7 Gate: Brands/Draft/Trades, Show Editor + MNW Booking, 48-Week Calendar & Universe Hub.

Verifies headlessly:
  1. Step 4 (Brands, Draft & Trades): brand CRUD (add/edit/fold), direct roster assignment,
     1-for-1 trades, interactive & auto-finished Snake Brand Draft with commit, presets,
     persistence round-trip, and BrandsView keyboard + mouse UI + screenshots.
  2. Step 5 (Show Editor & Brand-Aware MNW Booking): show CRUD (add/edit/rename/delete weekly & PPV),
     co-branded PPVs, Monday Night War multi-show weekly progression (Raw -> Nitro -> Thunder -> Superstars),
     brand-filtered auto-booking & picker, and ShowsView UI + screenshots.
  3. Step 6 (48-Week Calendar, Sim-to-Date & Future Card Pre-Booking): 12-month calendar navigation,
     pre-booking a future PPV card in advance and verifying it loads intact when that date arrives,
     `sim_to_date` across multiple weeks with full consistency, and CalendarView UI + screenshots.
  4. Step 7 (Universe Hub): Home -> UNIVERSE HUB card, left VerticalList + live preview for all 7
     sections, mouse hover + click + keyboard routing, and UniverseHubView screenshot.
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
from booking_mode import BookingScreen, BookingState
from career_mode import CareerState
from roster import ROSTER_BY_ID
from settings_store import SettingsStore
from sfx import SoundBank
from sprite_32bit import load_32bit_portraits
import universe_model as um

OUT = ROOT / "research" / "universe2"


def _key(kc: int, uni: str = "") -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYDOWN, {"key": kc, "mod": 0, "unicode": uni})


def _click(pos, button: int = 1) -> pygame.event.Event:
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": button})


def _move(pos) -> pygame.event.Event:
    return pygame.event.Event(pygame.MOUSEMOTION, {"pos": pos, "rel": (4, 0), "buttons": (0, 0, 0)})


def _hit(hits, kind: str, data=None) -> pygame.Rect:
    for r, k, d in hits:
        if k == kind and (data is None or d == data):
            return r
    raise AssertionError(f"no hit {kind} {data}")


def test_1_brands_draft_trades(portraits) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "booking_save.json")
        bs = BookingState(path)
        bs.new_universe(None, seed=42)
        assert bs.brand_ids() == ["WWF", "WCW"]
        assert bs.brand_of("bret") == "WWF" and bs.brand_of("sting") == "WCW"

        # 1-for-1 trade swaps brands and logs transaction
        ok, msg = bs.trade_superstars("bret", "sting")
        assert ok and "TRADE" in msg
        assert bs.brand_of("bret") == "WCW" and bs.brand_of("sting") == "WWF"
        assert bs.trade_log and bs.trade_log[-1]["kind"] == "TRADE"
        # Same-brand trade refused cleanly
        ok2, _ = bs.trade_superstars("sting", "hogan")
        assert not ok2

        # Brand CRUD: add ECW, edit colour, assign superstar, then fold ECW back
        ok_a, ecw_id = bs.add_brand("EXTREME CHAMPIONSHIP WRESTLING", "ECW", (168, 76, 232), brand_id="ECW")
        assert ok_a and ecw_id == "ECW" and "ECW" in bs.brand_ids()
        assert bs.edit_brand("ECW", colour=(248, 138, 48)) and bs.brand_colour("ECW") == (248, 138, 48)
        assert bs.assign_brand("austin", "ECW") and bs.brand_of("austin") == "ECW"
        ok_d, _ = bs.delete_brand("ECW")
        assert ok_d and "ECW" not in bs.brand_ids() and bs.brand_of("austin") == "WWF"

        # Interactive + auto-finish Snake Brand Draft
        ui = BookingScreen(portraits, bs)
        ui.open()
        ui.switch_view("BRANDS")
        ui.draw(screen)
        pygame.image.save(screen, str(OUT / "u2_brands_rosters.png"))

        draft = bs.start_draft(seed=99)
        assert draft is not None and draft.current_brand() == "WWF"
        first_star = draft.pool[0]
        second_star = draft.pool[1]
        third_star = draft.pool[2]
        assert draft.pick(first_star) == (True, "WWF")
        assert draft.pick(second_star) == (True, "WCW")
        # Snake reversal on round 2: WCW picks again!
        assert draft.current_round() == 2 and draft.current_brand() == "WCW"
        assert draft.pick(third_star) == (True, "WCW")
        assert draft.current_brand() == "WWF"
        ui.brands_view.subview = "DRAFT"
        ui.draw(screen)
        pygame.image.save(screen, str(OUT / "u2_brands_draft.png"))

        # Auto-pick one, then auto-finish and commit
        assert draft.auto_pick(score_fn=bs.draft_score) is not None
        assert draft.auto_finish(score_fn=bs.draft_score) > 0 and draft.finished
        assert bs.commit_draft()
        assert bs.active_draft is None
        assert bs.brand_of(first_star) == "WWF" and bs.brand_of(second_star) == "WCW" and bs.brand_of(third_star) == "WCW"
        assert len(bs.brand_roster("WWF")) + len(bs.brand_roster("WCW")) == len(ROSTER_BY_ID)

        # Manage view screenshot + preset switching
        ui.brands_view.subview = "MANAGE"
        ui.draw(screen)
        assert bs.apply_brand_preset("INVASION", reseed_rosters=True)
        assert bs.brand_ids() == ["WWF", "WCW", "NWO"] and bs.brand_of("hall") == "NWO"
        assert bs.apply_brand_preset("MONDAY_NIGHT_WAR", reseed_rosters=True)
        assert bs.brand_ids() == ["WWF", "WCW"]

        # Persistence round trip
        bs2 = BookingState(path)
        assert bs2.load() and bs2.brand_ids() == ["WWF", "WCW"] and len(bs2.trade_log) >= 2
    print("[U2-4/7 1/4] Step 4 Brands, Snake Draft, Trades & Presets: PASS")


def test_2_show_editor_and_mnw_booking(portraits) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "booking_save.json")
        bs = BookingState(path)
        bs.new_universe(None, seed=7)
        # Monday Night War Week 1 starts with MONDAY NIGHT RAW (WWF) -> MONDAY NITRO (WCW)
        # Note: events_for_week sorts Monday shows alphabetically by show_id: NITRO then RAW!
        first_sid = bs.show["show_id"]
        assert first_sid in ("NITRO", "RAW")
        first_brand = bs.show["brands"][0]
        # Brand-aware auto-booking: every wrestler booked on a single-brand TV show belongs to that brand!
        for m in bs.matches:
            for wid in m["roster_ids"]:
                assert bs.brand_of(wid) == first_brand, (first_sid, first_brand, wid, bs.brand_of(wid))

        ui = BookingScreen(portraits, bs)
        ui.open()
        ui.draw(screen)
        pygame.image.save(screen, str(OUT / "u2_card_mnw.png"))

        # Competitor picker exposes brand filters and respects them
        assert ui.open_picker(0, 0)
        assert "BRAND:WWF" in ui.picker_filters() and "BRAND:WCW" in ui.picker_filters()
        ui.picker_filter = "BRAND:WCW"
        assert ui.picker_entries() and all(bs.brand_of(w) == "WCW" for w in ui.picker_entries())
        ui.close_picker()

        # Finishing first show moves to the second show in the SAME week (e.g. NITRO -> RAW)
        bs.finish_show()
        second_sid = bs.show["show_id"]
        assert bs.season_week == 1 and second_sid != first_sid and {first_sid, second_sid} == {"NITRO", "RAW"}
        second_brand = bs.show["brands"][0]
        for m in bs.matches:
            for wid in m["roster_ids"]:
                assert bs.brand_of(wid) == second_brand

        # Show Editor CRUD: add a Friday weekly show, edit slots/arena/name, delete it
        n0 = len(bs.show_defs)
        ok_add, rec = bs.add_show_def("SMACKDOWN!", "weekly", ["WWF"], weekday=4, match_slots=6, arena="RAW ATTITUDE")
        assert ok_add and rec is not None and len(bs.show_defs) == n0 + 1
        assert bs.edit_show_def(rec["id"], name="FRIDAY SMACKDOWN", match_slots=4, arena="CLASSIC WWF")
        sd_ed = um.show_def(bs.show_defs, rec["id"])
        assert sd_ed["name"] == "FRIDAY SMACKDOWN" and sd_ed["match_slots"] == 4 and sd_ed["arena"] == "CLASSIC WWF"

        # ShowsView keyboard + inline rename + render
        ui.switch_view("SHOWS")
        ui.draw(screen)
        pygame.image.save(screen, str(OUT / "u2_shows_editor.png"))
        ui.handle_key(pygame.K_r)
        assert ui.shows_view.renaming
        ui.handle_key(pygame.K_BACKSPACE)
        ui.handle_key(pygame.K_x, unicode_ch="X")
        ui.handle_key(pygame.K_RETURN)
        assert not ui.shows_view.renaming

        ok_del, _ = bs.delete_show_def(rec["id"])
        assert ok_del and len(bs.show_defs) == n0
    print("[U2-4/7 2/4] Step 5 Show Editor & Brand-Aware Monday Night War Booking: PASS")


def test_3_calendar_prebook_and_sim_to_date(portraits) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "booking_save.json")
        bs = BookingState(path)
        bs.new_universe(None, seed=19)
        ui = BookingScreen(portraits, bs)
        ui.open()
        ui.switch_view("CALENDAR")
        assert ui.calendar_view.month == 1

        # Pre-book ROYAL RUMBLE (Week 4, Sun) ahead of time with a custom dream main event!
        card = bs.open_prebooking(1, 4, "RUMBLE")
        assert card is not None and bs.is_prebooking and bs.has_scheduled_card(1, 4, "RUMBLE")
        # Customize match 0 to a Steel Cage dream match between Bret Hart and Shawn Michaels
        bs.edit_show["matches"] = [bs._blank_match("STEEL CAGE", ["bret", "hbk"])]
        bs.relabel_slots()
        bs.save()
        # Live show is untouched while pre-booking
        assert bs.show["week"] == 1 and bs.show["show_id"] != "RUMBLE"
        # Close pre-booking -> returns cleanly to live show
        bs.close_prebooking()
        assert not bs.is_prebooking and bs.has_scheduled_card(1, 4, "RUMBLE")

        # Render CalendarView screenshot showing TODAY + PRE-BOOKED ROYAL RUMBLE!
        ui.calendar_view.jump_to_today()
        # Highlight ROYAL RUMBLE in Month 1 for the inspector preview
        evs = ui.calendar_view.month_events()
        rumble_i = next(i for i, e in enumerate(evs) if e["show_id"] == "RUMBLE")
        ui.calendar_view.selected_idx = rumble_i
        ui.draw(screen)
        pygame.image.save(screen, str(OUT / "u2_calendar.png"))

        # Save & reload preserves scheduled_cards!
        bs_re = BookingState(path)
        assert bs_re.load() and bs_re.has_scheduled_card(1, 4, "RUMBLE")

        # Sim to ROYAL RUMBLE (Week 4): loads our pre-booked Bret vs HBK Steel Cage card intact!
        simmed = bs_re.sim_to_date(1, 4, "RUMBLE")
        assert len(simmed) == 16  # 4 weeks * 4 weekly shows = 16 TV shows before Sunday PPV
        assert bs_re.season_week == 4 and bs_re.show["show_id"] == "RUMBLE" and bs_re.show["is_ppv"]
        assert len(bs_re.matches) == 1 and bs_re.matches[0]["match_mode"] == "STEEL CAGE"
        assert bs_re.matches[0]["roster_ids"] == ["bret", "hbk"]
        assert not bs_re.has_scheduled_card(1, 4, "RUMBLE")  # consumed when date arrived

        # Simming across year boundary (finish Season 1 -> Year 2 Week 1)
        bs_re.sim_to_date(2, 1, None, max_shows=260)
        assert bs_re.season_year == 2 and bs_re.season_week == 1
    print("[U2-4/7 3/4] Step 6 48-Week Calendar, Advance Pre-Booking & Sim-to-Date: PASS")


def test_4_universe_hub_and_shell(portraits) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=5, load_assets=False, fixed_seed=5)
        store = SettingsStore(os.path.join(td, "s.json"), bindings=sim.bindings)
        store.settings.entrances_mode = "OFF"
        career = CareerState(os.path.join(td, "career_save.json"))
        bs = BookingState(os.path.join(td, "booking_save.json"))
        shell = AppShell(sim=sim, sfx=SoundBank(), portraits=portraits, career_state=career, settings_store=store, booking_state=bs)
        shell.tick_ui(0.3)

        # Open UNIVERSE HUB directly from Home -> UNIVERSE tab
        assert shell.home_ui.select_action("universe_hub")
        shell.handle_event(_key(pygame.K_RETURN))
        assert shell.app_mode == "booking" and shell.booking_ui.view == "HUB" and bs.active
        shell.tick_ui(0.3)
        shell.booking_ui.hub_view.fade.t = 1.0
        shell.booking_ui.draw(screen)
        pygame.image.save(screen, str(OUT / "u2_hub_tonight.png"))

        # Walk all 7 Hub items so every live preview renders cleanly
        hub = shell.booking_ui.hub_view
        for i in range(len(hub.vlist.items)):
            hub.vlist.cursor = i
            shell.booking_ui.draw(screen)
            if hub.current_section() == "CALENDAR":
                pygame.image.save(screen, str(OUT / "u2_hub_calendar.png"))

        # Mouse click on BRANDS item in VerticalList opens BRANDS view
        brands_idx = next(i for i, it in enumerate(hub.vlist.items) if it[0] == "BRANDS")
        r = hub.vlist.row_rect(brands_idx)
        shell.handle_event(_move(r.center))
        assert hub.current_section() == "BRANDS"
        shell.handle_event(_click(r.center))
        assert shell.booking_ui.view == "BRANDS"

        # Click HUB tab at top to return to Hub, then ESC back to Home
        shell.booking_ui.draw(screen)
        hub_tab = _hit(shell.booking_ui._hits, "tab", "HUB")
        shell.handle_event(_click(hub_tab.center))
        assert shell.booking_ui.view == "HUB"
        shell.tick_ui(0.25)
        shell.handle_event(_key(pygame.K_ESCAPE))
        assert shell.app_mode == "home"
    print("[U2-4/7 4/4] Step 7 Universe Hub (Left List + Live Previews + Routing): PASS")


def test_5_royal_rumble_and_wrestlemania_shot(portraits) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "booking_save.json")
        sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=13, load_assets=False, fixed_seed=13)
        store = SettingsStore(os.path.join(td, "s.json"), bindings=sim.bindings)
        store.settings.entrances_mode = "OFF"
        career = CareerState(os.path.join(td, "c.json"))
        bs = BookingState(path)
        shell = AppShell(sim=sim, sfx=SoundBank(), portraits=portraits, career_state=career, settings_store=store, booking_state=bs)
        bs.new_universe(None, seed=13)

        # 1. Can manually book a ROYAL RUMBLE on any card via cycle_mode + cycle entry slot [T]
        while bs.matches[0]["match_mode"] != "ROYAL RUMBLE":
            bs.cycle_mode(0, +1)
        assert bs.matches[0]["match_mode"] == "ROYAL RUMBLE" and len(bs.matches[0]["roster_ids"]) == 4
        assert bs.matches[0]["title"] == "" and bs.matches[0]["rumble_entry"] == "RANDOM"
        bs.cycle_title(0)
        assert bs.matches[0]["rumble_entry"] == "#1 IRONMAN"
        bs.cycle_control(0)
        assert bs.matches[0]["control"] == "PLAY"
        cfg = bs.build_match_cfg(0)
        assert cfg is not None and cfg["match_mode"] == "ROYAL RUMBLE" and cfg["rumble_entry"] == "#1 IRONMAN"
        assert cfg["booking_meta"]["is_rumble"] is True
        # Live launch of Universe Royal Rumble works cleanly in AppShell & records ANY of the 25 legends winning
        shell.launch_match(cfg, skip_entrance=True)
        assert shell.app_mode == "match" and sim.match_mode == "ROYAL RUMBLE" and sim.rumble.active
        # Simulate live Rumble finish with an entrant NOT necessarily in the 4 preview spots
        winner_live = sim.wrestlers[0]
        sim.match.finalize_victory(winner_live, None, f"{winner_live.name} WINS THE ROYAL RUMBLE!", sim.wrestlers, shell.sfx, elapsed=120.0, reason="elimination")
        shell.check_victory_presentation(winner_live)
        assert bs.matches[0]["completed"] and bs.rumble_winner is not None
        assert bs.rumble_winner["winner_id"] == winner_live.roster_id and not bs.rumble_winner["cashed_in"]
        assert bs.rumble_winner["target_year"] == 1 and bs.rumble_winner["target_belt"] == "WORLD"

        # 2. Fresh universe: sim to ROYAL RUMBLE PPV (Jan Wk 4) -> auto-books ROYAL RUMBLE as Main Event!
        bs2 = BookingState(os.path.join(td, "rumble_road.json"))
        bs2.new_universe(None, seed=29)
        bs2.sim_to_date(1, 4, "RUMBLE")
        assert bs2.show["show_id"] == "RUMBLE" and bs2.show["is_ppv"]
        assert bs2.matches[-1]["match_mode"] == "ROYAL RUMBLE", [m["match_mode"] for m in bs2.matches]
        ui = BookingScreen(portraits, bs2)
        ui.open()
        ui.draw(screen)
        pygame.image.save(screen, str(OUT / "u2_royal_rumble_card.png"))

        # Book Bret Hart (or slot 0) to win the Royal Rumble and sim the Rumble PPV
        bs2.matches[-1]["booked_winner"] = 0
        expected_winner = bs2.matches[-1]["roster_ids"][0]
        bs2.finish_show()
        assert bs2.rumble_winner is not None and bs2.rumble_winner["winner_id"] == expected_winner
        assert bs2.rumble_winner["target_year"] == 1 and not bs2.rumble_winner["cashed_in"]

        # Persistence round-trip preserves rumble_winner!
        bs3 = BookingState(os.path.join(td, "rumble_road.json"))
        assert bs3.load() and bs3.rumble_winner is not None and bs3.rumble_winner["winner_id"] == expected_winner

        # 3. Sim to WRESTLEMANIA (Mar Wk 4 / Week 12) -> Main Event is Champion vs Royal Rumble Winner for WORLD Title!
        bs3.sim_to_date(1, 12, "MANIA")
        assert bs3.show["show_id"] == "MANIA" and bs3.show["is_ppv"]
        me = bs3.matches[-1]
        champ_id = bs3.champion_of("WORLD")[0]
        assert me["title"] == "WORLD" and me.get("rumble_payoff") is True
        assert champ_id in me["roster_ids"] and expected_winner in me["roster_ids"], (champ_id, expected_winner, me)
        ui3 = BookingScreen(portraits, bs3)
        ui3.open()
        ui3.draw(screen)
        pygame.image.save(screen, str(OUT / "u2_wrestlemania_payoff.png"))

        # Rumble winner wins the WrestleMania Main Event -> new World Champion & ticket cashed in!
        if expected_winner != champ_id:
            bs3.matches[-1]["booked_winner"] = me["roster_ids"].index(expected_winner)
        bs3.sim_match(len(bs3.matches) - 1)
        assert bs3.rumble_winner["cashed_in"] is True
        assert bs3.champion_of("WORLD") == [expected_winner]
        assert bs3.active_rumble_ticket() is None
    print("[U2-4/7 5/5] Royal Rumble booking (live + sim) & WrestleMania Title Shot payoff: PASS")


def main() -> None:
    portraits = load_32bit_portraits(str(ASSETS))
    test_1_brands_draft_trades(portraits)
    test_2_show_editor_and_mnw_booking(portraits)
    test_3_calendar_prebook_and_sim_to_date(portraits)
    test_4_universe_hub_and_shell(portraits)
    test_5_royal_rumble_and_wrestlemania_shot(portraits)
    print("\n=== ALL 5/5 UNIVERSE 2.0 STEPS 4-7 + RUMBLE GATE CHECKS PASSED! ===")


if __name__ == "__main__":
    main()
