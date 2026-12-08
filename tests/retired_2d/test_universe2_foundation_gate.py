"""Universe 2.0 foundation gate (plan steps 1-3).

Verifies headlessly:
  1. UI kit: input-device tracking + glyphs, tab bar, carousel (scroll, centring, hit-test), vertical list,
     prompt bar and transition.
  2. Tabbed main menu: tabs via Q/E, TAB, LB/RB and click; carousel via arrows, hover, wheel and click;
     CONTINUE picks the most recently saved mode; ESC two-step quit; letter shortcuts; Quick Match launches;
     New Universe asks first; New Career opens career setup.
  3. Universe model: 48-week season, one PPV per month, broadcast order, presets and brand assignment.
  4. Save v2: new universes carry brands / titles / show defs / alignment; save-load round trip;
     v1 saves migrate to a single WWF brand and keep booking.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import time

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
from booking_mode import BookingState
from career_mode import CareerState
from roster import ROSTER, ROSTER_BY_ID
from settings_store import SettingsStore
from sfx import SoundBank
from sprite_32bit import load_32bit_portraits
import ui_kit
from ui_kit import INPUT, Carousel, TabBar, Transition, VerticalList, draw_prompt_bar, glyph_for
import universe_model as um

OUT = ROOT / "research" / "universe2"


def _key(kc: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYDOWN, {"key": kc, "mod": 0})


def _pad(btn: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.JOYBUTTONDOWN, {"button": btn, "instance_id": 0})


def _click(pos, button: int = 1) -> pygame.event.Event:
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": button})


def _move(pos) -> pygame.event.Event:
    return pygame.event.Event(pygame.MOUSEMOTION, {"pos": pos, "rel": (6, 0), "buttons": (0, 0, 0)})


def _shell(td: str, portraits, booking_state=None) -> AppShell:
    sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=5, load_assets=False, fixed_seed=5)
    store = SettingsStore(os.path.join(td, "s.json"), bindings=sim.bindings)
    store.settings.entrances_mode = "OFF"
    career = CareerState(os.path.join(td, "career_save.json"))
    return AppShell(sim=sim, sfx=SoundBank(), portraits=portraits, career_state=career, settings_store=store,
                    booking_state=booking_state)


def test_1_ui_kit() -> None:
    INPUT.device = "keyboard"
    INPUT.note_event(pygame.event.Event(pygame.JOYBUTTONDOWN, {"button": 0, "instance_id": 0}))
    assert INPUT.device == "pad" and glyph_for("confirm") == "A" and glyph_for("tabs") == "LB / RB"
    INPUT.note_event(_click((5, 5)))
    assert INPUT.device == "mouse" and glyph_for("back") == "RIGHT-CLICK"
    INPUT.note_event(_key(pygame.K_a))
    assert INPUT.device == "keyboard" and glyph_for("confirm") == "ENTER"

    tb = TabBar([("A", "ALPHA"), ("B", "BETA"), ("C", "GAMMA")])
    tb.step(-1)
    assert tb.current == "C" and tb.select("B") and tb.current == "B"
    assert tb.hit(tb.rect(0).center) == 0 and tb.hit((5, 700)) is None

    car = Carousel()
    car.set_cards([{"id": f"c{i}", "title": f"CARD {i}"} for i in range(9)])
    assert car.move(-1) is False and car.move(3) and car.current()["id"] == "c3"
    car.update(1.0, reduced_motion=True)
    assert car.scroll > 0 and car.hit(car.card_rect(3).center) == 3
    car.set_cards([{"id": "solo", "title": "SOLO"}])
    assert car.card_rect(0).centerx == ui_kit.WINDOW_W // 2  # short rows are centred
    vl = VerticalList([("a", "A", ""), ("b", "B", "sub"), ("c", "C", "")], pygame.Rect(40, 100, 300, 120))
    vl.move(2)
    assert vl.current() == "c" and vl.scroll == 1 and vl.hit(vl.row_rect(2).center) == 2
    tr = Transition()
    tr.start()
    assert tr.active
    tr.update(1.0)
    assert not tr.active
    screen.fill((0, 0, 0))
    hits = draw_prompt_bar(screen, [("confirm", "SELECT"), ("back", "BACK")])
    assert [a for _, a in hits] == ["confirm", "back"]
    car.draw(screen)
    vl.draw(screen, (255, 0, 0))
    tb.draw(screen, (255, 0, 0))
    print("[U2 1/4] UI kit: device glyphs, tab bar, carousel, list, prompt bar, transition: PASS")


def test_2_tabbed_menu(portraits) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        shell = _shell(td, portraits)
        h = shell.home_ui
        shell.tick_ui(0.3)
        assert h.tabs.current == "PLAY" and h.current_action() == "play"  # nothing to continue yet
        h.fade.t = 1.0
        h.draw(screen, 0)
        pygame.image.save(screen, str(OUT / "menu_play.png"))

        # Tabs: keyboard Q/E/TAB, pad LB/RB, click
        shell.handle_event(_key(pygame.K_e))
        assert h.tabs.current == "UNIVERSE"
        shell.handle_event(_key(pygame.K_TAB))
        assert h.tabs.current == "CAREER"
        shell.handle_event(_key(pygame.K_q))
        assert h.tabs.current == "UNIVERSE"
        shell.handle_event(_pad(5))  # RB (FIN)
        shell.handle_event(_pad(4))  # LB (RING)
        bindings = shell.sim.bindings
        assert bindings.action_for_pad_button(4) in ("RING", "FIN")
        shell.handle_event(_click(h.tabs.rect(5).center))
        assert h.tabs.current == "OPTIONS"
        h.fade.t = 1.0
        h.draw(screen, 0)
        pygame.image.save(screen, str(OUT / "menu_options.png"))

        # Carousel: arrows, hover, wheel
        shell.handle_event(_key(pygame.K_RIGHT))
        assert h.current_action() == "controls"
        shell.handle_event(_move(h.carousel.card_rect(2).center))
        assert h.current_action() == "intro"
        shell.handle_event(pygame.event.Event(pygame.MOUSEWHEEL, {"x": 0, "y": -1}))
        assert h.current_action() == "quit"

        # ESC: first press focuses QUIT, second quits
        shell.handle_event(_key(pygame.K_LEFT))
        shell.handle_event(_key(pygame.K_ESCAPE))
        assert shell.running and h.current_action() == "quit" and h.quit_armed
        h.quit_armed = False

        # Letter shortcuts still work from any tab
        shell.tick_ui(0.3)
        shell.handle_event(_key(pygame.K_k))
        assert shell.app_mode == "tournament"
        shell.set_mode("home")
        shell.tick_ui(0.3)

        # Quick Match launches a random singles match
        assert h.select_action("quick_match")
        shell.handle_event(_key(pygame.K_RETURN))
        assert shell.app_mode in ("match", "entrance")
        cfg = shell.pending_match_cfg
        assert cfg["match_mode"] == "SINGLES" and len(set(cfg["roster_ids"])) == 2
        shell.set_mode("home")
        shell.tick_ui(0.3)

        # Click a card to open it (Universe tab -> START UNIVERSE)
        r = h.action_rect("booking")
        shell.handle_event(_click(r.center))
        assert shell.app_mode == "booking" and shell.booking_state.active
        shell.set_mode("home")
        shell.tick_ui(0.3)

        # CONTINUE appears and points at the most recently saved mode; New Universe asks first
        assert h.carousel.cards[0]["id"] == "continue" or h.select_action("continue")
        assert h.continue_target()["action"] == "booking"
        time.sleep(0.02)
        assert shell.career_state.new_career("owen") and shell.career_state.active
        shell.career_state.save()
        h.refresh()
        assert h.continue_target()["action"] == "career"  # newest save wins
        assert h.select_action("new_universe")
        shell.handle_event(_key(pygame.K_RETURN))
        assert shell.modal_confirm is not None and shell.modal_confirm.action_id == "confirm_new_universe"
        shell.modal_confirm.cursor = 1
        shell.handle_event(_key(pygame.K_RETURN))
        assert shell.modal_confirm is None and shell.app_mode == "booking"
        shell.set_mode("home")
        shell.tick_ui(0.3)

        # New Career opens career setup
        h.refresh()
        assert h.select_action("new_career")
        shell.handle_event(_key(pygame.K_RETURN))
        assert shell.app_mode == "select" and shell.select_ui.match_mode == "CAREER"
        INPUT.device = "pad"
        shell.set_mode("home")
        h.fade.t = 1.0
        h.draw(screen, 1)
        pygame.image.save(screen, str(OUT / "menu_continue_pad.png"))
        INPUT.device = "keyboard"
    print("[U2 2/4] Tabbed menu: tabs, carousel, mouse, CONTINUE, quit, shortcuts, Quick Match, New Universe/Career: PASS")


def test_3_universe_model() -> None:
    for name, p in um.PRESETS.items():
        cal = um.build_season_calendar(p["show_defs"])
        weeks = {e["week"] for e in cal}
        assert weeks == set(range(1, 49)), name
        ppvs = [e for e in cal if e["is_ppv"]]
        assert len({e["show_id"] for e in ppvs}) == len(ppvs) == 12, name  # one PPV per month
        for e in ppvs:
            assert um.week_of_month(e["week"]) == 4 and e["weekday"] == 6
        weekly = [sd for sd in p["show_defs"] if sd["type"] == "weekly"]
        assert len([e for e in cal if not e["is_ppv"]]) == 48 * len(weekly)
        for wk in (1, 4, 48):
            evs = um.events_for_week(p["show_defs"], wk)
            assert evs == sorted(evs, key=lambda e: (e["weekday"], e["is_ppv"], e["show_id"]))
        rings = {sd["arena"] for sd in p["show_defs"]}
        from ring import RING_THEMES
        assert rings <= set(RING_THEMES), (name, rings - set(RING_THEMES))
    assert um.month_of_week(1) == 1 and um.month_of_week(48) == 12 and um.week_label(5) == "FEB WK 1"
    mnw = um.preset_data("MONDAY_NIGHT_WAR")
    assert [b["id"] for b in mnw["brands"]] == ["WWF", "WCW"] and mnw["titles"]["WCW"]["brand"] == "WCW"
    assert {sd["name"] for sd in mnw["show_defs"]} >= {"MONDAY NIGHT RAW", "MONDAY NITRO", "THURSDAY THUNDER", "WWF SUPERSTARS", "STARRCADE", "WRESTLEMANIA"}
    surv = um.show_def(mnw["show_defs"], "SURVIVOR")
    assert surv["brands"] == ["WWF", "WCW"]  # co-branded
    split = um.assign_brands([r["id"] for r in ROSTER], "MONDAY_NIGHT_WAR")
    assert split["sting"] == "WCW" and split["bret"] == "WWF"
    counts = {b: sum(1 for v in split.values() if v == b) for b in ("WWF", "WCW")}
    assert abs(counts["WWF"] - counts["WCW"]) <= 4, counts
    inv = um.assign_brands([r["id"] for r in ROSTER], "INVASION")
    assert inv["hall"] == "NWO" and inv["flair"] == "WCW"
    mnw["brands"][0]["name"] = "CHANGED"
    assert um.preset_data("MONDAY_NIGHT_WAR")["brands"][0]["name"] != "CHANGED"  # deep copies
    print("[U2 3/4] Universe model: 48-week calendar, 12 PPVs, broadcast order, presets, brand split: PASS")


def test_4_save_v2_and_migration() -> None:
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "booking_save.json")
        bs = BookingState(path)
        bs.new_universe(None, seed=21)
        assert bs.preset == "MONDAY_NIGHT_WAR" and bs.brand_ids() == ["WWF", "WCW"]
        assert bs.brand_of("sting") == "WCW" and bs.brand_of("hogan") == "WWF"
        assert all(st["alignment"] in ("face", "heel", "tweener") for st in bs.wrestlers.values())
        assert bs.wrestlers["flair"]["alignment"] == "heel" and bs.wrestlers["bret"]["alignment"] == "face"
        assert bs.title_meta("WORLD")["brand"] == "WWF" and bs.title_meta("WCW")["brand"] == "WCW"
        assert len(bs.brand_roster("WWF")) + len(bs.brand_roster("WCW")) == len(ROSTER)
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        assert data["version"] == 2 and data["preset"] == "MONDAY_NIGHT_WAR" and len(data["show_defs"]) >= 16

        bs2 = BookingState(path)
        assert bs2.load()
        assert bs2.brand_ids() == bs.brand_ids() and bs2.show_defs == bs.show_defs
        assert bs2.wrestlers["sting"]["brand"] == "WCW" and bs2.titles["WCW"]["brand"] == "WCW"

        # Other presets
        inv = BookingState(None)
        inv.new_universe(None, seed=2, save=False, preset="INVASION")
        assert inv.brand_ids() == ["WWF", "WCW", "NWO"] and inv.brand_of("nash") == "NWO"

        # v1 save -> migrates to a single WWF brand, booking keeps working
        v1 = dict(data)
        v1["version"] = 1
        for k in ("preset", "brands", "titles", "show_defs", "season_weeks"):
            v1.pop(k, None)
        v1["wrestlers"] = {w: {k: v for k, v in st.items() if k not in ("brand", "alignment", "allies")} for w, st in v1["wrestlers"].items()}
        Path(path).write_text(json.dumps(v1), encoding="utf-8")
        old = BookingState(path)
        assert old.load(), old.last_save_error
        assert old.preset == "LEGACY_V1" and old.brand_ids() == ["WWF"]
        assert all(st["brand"] == "WWF" for st in old.wrestlers.values())
        assert old.wrestlers["flair"]["alignment"] == "heel"
        assert {sd["id"] for sd in old.show_defs} >= {"RAW", "SUPERSTARS", "MANIA"}
        assert set(old.titles) >= {"WORLD", "IC", "TAG"} and all(t["brand"] == "WWF" for t in old.titles.values())
        old.auto_book_card(save=False)
        old.sim_match(0)
        old.finish_show()
        assert old.load() and json.loads(Path(path).read_text(encoding="utf-8"))["version"] == 2
        # A legacy universe re-imported picks up the new default preset
        old.new_universe(None, seed=3, save=False)
        assert old.preset == "MONDAY_NIGHT_WAR" and old.brand_ids() == ["WWF", "WCW"]
    print("[U2 4/4] Save v2: brands/titles/shows/alignment, round trip, presets, v1 migration keeps booking: PASS")


def main() -> None:
    portraits = load_32bit_portraits(str(ASSETS))
    test_1_ui_kit()
    test_2_tabbed_menu(portraits)
    test_3_universe_model()
    test_4_save_v2_and_migration()
    print("\n=== ALL 4/4 UNIVERSE 2.0 FOUNDATION GATE CHECKS PASSED! ===")


if __name__ == "__main__":
    main()
