"""Universe Booking Mode Gate.

Verifies headlessly:
  1. Default universe seeding (classic champions, clone-free divisions, unique auto-booked card).
  2. Career import (career champion/rung/overness/record/rival heat carried into the universe).
  3. Card booking controls (match type, wrestler swaps, title stakes lock in the champion,
     control modes, booked winners) and simulated results driving titles/rankings/records.
  4. Live play through AppShell (Home [B] -> Booking Desk -> play as the chosen side -> once-only
     result commit -> exhibition rematch never double-records -> results routing back to the desk).
  5. Rankings desk universe control (reorder, switch division, award title), show rollover to the
     next calendar week, save/load round trip and rendering of all three desk views.
  7. Optional WCW / nWo championships (add, divisions, title bouts, auto-booking, save/load, retire)
     and the competitor picker's booking rules (swap, champion lock, already-booked guard).
  6. Mouse flow: click the UNIVERSE tile on the home hub, click tabs / bouts / portraits / toolbar
     buttons / PLAY LIVE on the desk, right-click back to the hub, and scaled-window coordinate mapping.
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
from booking_mode import BookingScreen, BookingState, match_sides
from career_mode import CareerState
from event_presentation import build_event_context
from roster import ROSTER_BY_ID
from settings_store import SettingsStore
from sfx import SoundBank
from sprite_32bit import load_32bit_portraits


def _key(kc: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYDOWN, {"key": kc})


def _assert_universe_consistent(bs: BookingState) -> None:
    assert set(bs.rankings) == set(bs.divisions) and set(bs.champions) == set(bs.active_belts)
    for w, st in bs.wrestlers.items():
        assert st["div"] in bs.divisions, f"{w} in unknown division {st['div']}"
    for d in bs.divisions:
        lst = bs.rankings[d]
        assert len(lst) == len(set(lst)), f"duplicate in {d} rankings"
        for w in lst:
            assert bs.wrestlers[w]["div"] == d
            assert w not in bs.champion_of(d)
    seen: set[str] = set()
    for t in bs.tag_rankings:
        assert len(t) == 2 and not (set(t) & seen)
        assert not (set(t) & set(bs.champion_of("TAG")))
        seen.update(t)
    for m in bs.matches:
        assert len(set(m["roster_ids"])) == len(m["roster_ids"])


def test_1_default_seed() -> None:
    bs = BookingState(None)
    bs.new_universe(None, seed=7, save=False)
    assert bs.champion_of("WORLD") == ["hogan"]
    assert bs.champion_of("IC") == ["perfect"]
    assert bs.champion_of("TAG") == ["yokozuna", "earthquake"]
    assert bs.rankings["WORLD"][0] == "macho" and bs.rankings["IC"][0] == "hbk"
    assert len(bs.wrestlers) == len(ROSTER_BY_ID)
    assert 3 <= len(bs.matches) <= 8
    used = [w for m in bs.matches for w in m["roster_ids"]]
    assert len(used) == len(set(used)), "auto-booked card double-books a wrestler"
    _assert_universe_consistent(bs)
    print("[BOOK 1/7] Default universe seed + clone-free auto-booked card: PASS")


def test_2_career_import() -> None:
    with tempfile.TemporaryDirectory() as td:
        cs = CareerState(os.path.join(td, "career.json"))
        cs.new_career("bret", ladder_key="WORLD", create_backup=False)
        cs.ladders["IC"]["rung"] = 6
        cs.ladders["IC"]["champion"] = True
        cs.ladders["WORLD"]["rung"] = 3
        cs.overness = 60
        cs.wins, cs.losses = 9, 2
        cs.rival_heat = {"hbk": 5}
        cs.season_week = 5
        bs = BookingState(None)
        bs.new_universe(cs, seed=3, save=False)
        assert bs.imported_from_career
        assert bs.champion_of("IC") == ["bret"]
        assert bs.wrestlers["bret"]["div"] == "IC"
        assert bs.wrestlers["bret"]["w"] == 9 and bs.wrestlers["bret"]["l"] == 2
        assert bs.wrestlers["bret"]["pop"] >= 90
        assert bs.heat("bret", "hbk") == 5
        assert bs.season_week == 5 and bs.show["week"] == 5
        _assert_universe_consistent(bs)

        # Climbing career superstar is slotted at their ladder position
        cs2 = CareerState(os.path.join(td, "career2.json"))
        cs2.new_career("cena", ladder_key="WORLD", create_backup=False)
        cs2.ladders["WORLD"]["rung"] = 4  # beat #5..#2 -> now #2 contender
        bs2 = BookingState(None)
        bs2.new_universe(cs2, seed=3, save=False)
        assert bs2.wrestlers["cena"]["div"] == "WORLD"
        assert bs2.rankings["WORLD"].index("cena") == 1, bs2.rankings["WORLD"][:5]
        _assert_universe_consistent(bs2)
    print("[BOOK 2/7] Career import (champion, rung, overness, record, heat, calendar): PASS")


def test_3_card_controls_and_sim() -> None:
    bs = BookingState(None)
    bs.new_universe(None, seed=11, save=False)
    # Clean slate card: one singles bout
    bs.show["matches"] = [bs._blank_match("SINGLES", ["bret", "owen"])]
    bs.relabel_slots()
    bs.cycle_title(0)
    m = bs.matches[0]
    assert m["title"] == "WORLD" and m["roster_ids"][0] == "hogan", m
    old = m["roster_ids"][0]
    bs.cycle_fighter(0, 0, +1)
    assert m["roster_ids"][0] == old, "champion must stay locked in a title bout"
    challenger = m["roster_ids"][1]
    # Book the challenger to win and simulate
    bs.cycle_booked_winner(0)
    bs.cycle_booked_winner(0)
    assert m["booked_winner"] == 1
    bs.sim_match(0)
    assert m["completed"] and m["winner_side"] == 1 and m["title_change"]
    assert bs.champion_of("WORLD") == [challenger]
    assert bs.rankings["WORLD"][0] == "hogan", "dethroned champion becomes #1 contender"
    assert bs.title_history[-1]["holder"] == [challenger]
    assert bs.wrestlers[challenger]["w"] == 1 and bs.wrestlers["hogan"]["l"] == 1
    assert bs.heat("hogan", challenger) >= 2

    # Mode cycling resizes the lineup and drops incompatible title stakes
    bs.show["matches"].append(bs._blank_match("SINGLES", ["sting", "luger"]))
    bs.cycle_title(1)
    bs.cycle_mode(1, +1)  # -> TAG TEAM
    m2 = bs.matches[1]
    assert m2["match_mode"] == "TAG TEAM" and len(m2["roster_ids"]) == 4 and m2["title"] == ""
    bs.cycle_title(1)
    assert m2["title"] == "TAG" and m2["roster_ids"][:2] == ["yokozuna", "earthquake"]
    # Control cycling: SIM -> PLAY side0 -> PLAY side1 -> 2P VS -> SIM
    seq = []
    for _ in range(4):
        bs.cycle_control(1)
        seq.append((m2["control"], m2["control_side"]))
    assert seq == [("PLAY", 0), ("PLAY", 1), ("2P VS", 0), ("SIM", 0)], seq
    m2["control"], m2["control_side"] = "PLAY", 1
    cfg = bs.build_match_cfg(1)
    assert cfg["roster_ids"][:2] == m2["roster_ids"][2:4] and cfg["p2_is_human"] is False
    m2["control"] = "2P VS"
    cfg2 = bs.build_match_cfg(1)
    assert cfg2["p2_is_human"] is True and cfg2["tag_control_mode"] == "2P_VS"
    assert cfg2["booking_meta"]["is_title"] and cfg2["booking_meta"]["belt_kind"] == "TAG"
    _assert_universe_consistent(bs)
    print("[BOOK 3/7] Card controls, title lock-in, booked-winner sim & title change: PASS")


def test_4_live_play_through_shell(portraits) -> None:
    with tempfile.TemporaryDirectory() as td:
        bs = BookingState(os.path.join(td, "booking_save.json"))
        sfx = SoundBank()
        sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=21, load_assets=False, fixed_seed=21)
        store = SettingsStore(os.path.join(td, "s.json"), bindings=sim.bindings)
        store.settings.entrances_mode = "OFF"
        career = CareerState(os.path.join(td, "c.json"))
        shell = AppShell(sim=sim, sfx=sfx, portraits=portraits, career_state=career, settings_store=store, booking_state=bs)

        shell.tick_ui(0.25)
        shell.handle_event(_key(pygame.K_b))
        assert shell.app_mode == "booking" and bs.active

        bs.show["matches"] = [bs._blank_match("SINGLES", ["bret", "owen"]), bs._blank_match("SINGLES", ["sting", "flair"])]
        bs.relabel_slots()
        bs.matches[0]["control"], bs.matches[0]["control_side"] = "PLAY", 1  # play as OWEN
        shell.booking_ui.cursor = 0
        shell.tick_ui(0.25)
        shell.handle_event(_key(pygame.K_RETURN))
        assert shell.app_mode in ("match", "entrance")
        assert sim.booking_meta is not None and sim.wrestlers[0].roster_id == "owen"
        ctx = build_event_context(sim, shell.pending_match_cfg)
        assert "BOUT" in ctx.stakes_title or bs.show["name"] in ctx.stakes_title

        _, p1, p2, _ = sim.resolve_players()
        assert p1.roster_id == "owen"
        sim.match.finalize_victory(p1, p2, f"1 - 2 - 3! {p1.name} WINS!", sim.wrestlers, sfx, elapsed=88.0, reason="pinfall")
        for _ in range(10):
            shell.check_victory_presentation(p1)
        m0 = bs.matches[0]
        assert m0["completed"] and m0["winner_side"] == 1 and bs.wrestlers["owen"]["w"] == 1
        wins_before = bs.wrestlers["owen"]["w"]

        # Exhibition rematch never re-records the booked bout
        shell._launch_rematch()
        _, p1b, p2b, _ = sim.resolve_players()
        sim.match.finalize_victory(p1b, p2b, "WIN", sim.wrestlers, sfx, elapsed=60.0, reason="pinfall")
        for _ in range(5):
            shell.check_victory_presentation(p1b)
        assert bs.wrestlers["owen"]["w"] == wins_before

        assert any(a[0] == "booking" for a in shell.results_ui.actions)
        shell.return_from_match("auto")
        assert shell.app_mode == "booking"
        # ENTER on a SIM bout simulates instead of launching
        shell.booking_ui.cursor = 1
        shell.tick_ui(0.25)
        shell.handle_event(_key(pygame.K_RETURN))
        assert shell.app_mode == "booking" and bs.matches[1]["completed"]
    print("[BOOK 4/7] Live play as chosen side via AppShell, once-only commit & routing: PASS")


def test_5_desk_rollover_persistence_render(portraits) -> None:
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "booking_save.json")
        bs = BookingState(path)
        bs.new_universe(None, seed=5)
        ui = BookingScreen(portraits, bs)
        ui.open()

        # Rankings desk control
        target = bs.rankings["IC"][3]
        bs.move_in_rankings("IC", target, -3)
        assert bs.rankings["IC"][0] == target
        bs.switch_division(target)
        assert target in bs.rankings["WORLD"] and target not in bs.rankings["IC"]
        assert bs.award_title("IC", bs.rankings["IC"][0])
        assert "perfect" in bs.rankings["IC"][:1]
        _assert_universe_consistent(bs)

        # Finishing a show with unplayed bouts needs a confirm press, then advances to the next show
        week0 = bs.season_week
        ev0 = bs.week_event_idx
        ui.view = "CARD"
        ui.handle_key(pygame.K_n)
        assert bs.season_week == week0 and bs.week_event_idx == ev0 and ui.finish_armed
        ui.handle_key(pygame.K_n)
        assert len(bs.history) == 1 and (bs.season_week, bs.week_event_idx) != (week0, ev0)
        assert bs.history[0]["rating"] > 0 and bs.matches and not any(m["completed"] for m in bs.matches)
        # Sim through the rest of Month 1 (4 weekly shows/wk + Jan Wk 4 Royal Rumble PPV = 17 shows)
        for _ in range(16):
            bs.finish_show()
        assert len(bs.history) == 17 and any(h["is_ppv"] for h in bs.history) and bs.season_week == 5
        _assert_universe_consistent(bs)

        bs2 = BookingState(path)
        assert bs2.load()
        assert bs2.to_dict()["champions"] == bs.to_dict()["champions"]
        assert bs2.season_week == bs.season_week and len(bs2.history) == 17
        _assert_universe_consistent(bs2)

        ui2 = BookingScreen(portraits, bs2)
        ui2.open()
        for view in ("HUB", "CARD", "CALENDAR", "BRANDS", "SHOWS", "RANKINGS", "HISTORY"):
            ui2.switch_view(view)
            ui2.draw(screen)
        ui2.view = "RANKINGS"
        ui2.rank_col = 2
        ui2.draw(screen)
    print("[BOOK 5/7] Rankings desk control, show rollover, save/load & desk render: PASS")


def _click(pos, button: int = 1) -> pygame.event.Event:
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": button})


def _move(pos) -> pygame.event.Event:
    return pygame.event.Event(pygame.MOUSEMOTION, {"pos": pos, "rel": (0, 0), "buttons": (0, 0, 0)})


def _hit_rect(ui: BookingScreen, kind: str, data=None) -> pygame.Rect:
    for r, k, d in ui._hits:
        if k == kind and (data is None or d == data):
            return r
    raise AssertionError(f"no hit region {kind} {data}")


def test_6_mouse_flow(portraits) -> None:
    out_dir = ROOT / "research" / "booking_mode"
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        bs = BookingState(os.path.join(td, "booking_save.json"))
        sfx = SoundBank()
        sim = gm.MatchSimulation(str(ASSETS), root_dir=str(ROOT), seed=31, load_assets=False, fixed_seed=31)
        store = SettingsStore(os.path.join(td, "s.json"), bindings=sim.bindings)
        store.settings.entrances_mode = "OFF"
        career = CareerState(os.path.join(td, "c.json"))
        shell = AppShell(sim=sim, sfx=sfx, portraits=portraits, career_state=career, settings_store=store, booking_state=bs)
        shell.tick_ui(0.25)

        # Home hub: hover focuses, click opens the UNIVERSE (booking) mode
        uni_r = shell.home_ui.action_rect("booking")
        shell.handle_event(_move(uni_r.center))
        assert shell.home_ui.current_action() == "booking"
        shell.home_ui.draw(screen, 0)
        pygame.image.save(screen, str(out_dir / "home_hub.png"))
        shell.handle_event(_click(uni_r.center))
        assert shell.app_mode == "booking" and bs.active
        shell.tick_ui(0.25)

        ui = shell.booking_ui
        ui.draw(screen)
        shell.handle_event(_click(_hit_rect(ui, "tab", "RANKINGS").center))
        assert ui.view == "RANKINGS"
        ui.draw(screen)
        pygame.image.save(screen, str(out_dir / "desk_rankings.png"))
        shell.handle_event(_click(_hit_rect(ui, "rank_row", (1, 2)).center))
        assert ui.rank_col == 1 and ui.rank_cursor == 2
        shell.handle_event(_click(_hit_rect(ui, "tab", "CARD").center))
        assert ui.view == "CARD"
        ui.draw(screen)

        # Select bout 2 by clicking its row, change match type by clicking it, swap a wrestler via a portrait
        shell.handle_event(_click(_hit_rect(ui, "row", 1).move(560, 0).midleft))
        assert ui.cursor == 1
        ui.draw(screen)
        mode_before = bs.matches[1]["match_mode"]
        shell.handle_event(_click(_hit_rect(ui, "mode", 1).center))
        assert bs.matches[1]["match_mode"] != mode_before
        ui.draw(screen)
        # Clicking a portrait opens the competitor picker on that spot; clicking a free wrestler books them
        shell.handle_event(_click(_hit_rect(ui, "fighter", (1, 0)).center))
        assert ui.picker_open and ui.picker_slot == 1 and ui.picker_pos == 0
        ui.draw(screen)
        visible_ids = [d for _, k, d in ui._hits if k == "pk_pick"]
        free = next(w for w in visible_ids if bs.booked_slot_of(w) < 0)
        shell.handle_event(_move(_hit_rect(ui, "pk_pick", free).center))
        ui.draw(screen)
        pygame.image.save(screen, str(out_dir / "desk_picker.png"))
        shell.handle_event(_click(_hit_rect(ui, "pk_pick", free).center))
        assert bs.matches[1]["roster_ids"][0] == free
        ui.draw(screen)
        shell.handle_event(_click((640, 360), 3))  # right-click closes the picker, stays on the desk
        assert not ui.picker_open and shell.app_mode == "booking"
        ui.draw(screen)

        # Toolbar: ADD BOUT, then hover FINISH SHOW for the screenshot
        n_before = len(bs.matches)
        shell.handle_event(_click(_hit_rect(ui, "key", pygame.K_o).center))
        assert len(bs.matches) == n_before + 1
        ui.draw(screen)
        shell.handle_event(_move(_hit_rect(ui, "key", pygame.K_n).center))
        ui.draw(screen)
        pygame.image.save(screen, str(out_dir / "desk_card.png"))

        # Bout 1 -> CONTROL toolbar button -> PLAY, then launch from its PLAY LIVE pill
        shell.handle_event(_click(_hit_rect(ui, "row", 0).move(560, 0).midleft))
        assert ui.cursor == 0
        ui.draw(screen)
        shell.handle_event(_click(_hit_rect(ui, "key", pygame.K_c).center))
        assert bs.matches[0]["control"] == "PLAY"
        ui.draw(screen)
        shell.tick_ui(0.25)
        shell.handle_event(_click(_hit_rect(ui, "run", 0).center))
        assert shell.app_mode in ("match", "entrance") and sim.booking_meta is not None
        shell.handle_event(_click((640, 360), 3))  # mouse ignored mid-match
        assert shell.app_mode in ("match", "entrance")
        shell.return_from_match("booking")
        assert shell.app_mode == "booking"
        shell.tick_ui(0.25)

        # Right-click backs out to the hub; ESC on the hub focuses QUIT first instead of quitting
        shell.handle_event(_click((640, 360), 3))
        assert shell.app_mode == "home"
        shell.tick_ui(0.25)
        shell.handle_event(_key(pygame.K_ESCAPE))
        assert shell.running and shell.home_ui.current_action() == "quit" and shell.home_ui.quit_armed

        # Scaled-window coordinate mapping
        class _Pres:
            canvas = pygame.Surface((1280, 720))
            _last_present_rect = pygame.Rect(0, 0, 1920, 1080)
        shell.display_presenter = _Pres()
        assert shell.logical_mouse_pos((960, 540)) == (640, 360)
        _Pres._last_present_rect = pygame.Rect(100, 0, 1280, 720)  # pillarboxed
        assert shell.logical_mouse_pos((100, 10)) == (0, 10)
    print("[BOOK 6/7] Mouse: hub tile click, desk tabs/bouts/portraits/toolbar/play, right-click back, scaling: PASS")


def test_7_optional_titles_and_picker(portraits) -> None:
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "booking_save.json")
        bs = BookingState(path)
        bs.new_universe(None, seed=11)
        assert bs.active_belts == ["WORLD", "IC", "TAG"] and bs.divisions == ["WORLD", "IC"]

        # Add both optional titles: own division, inaugural non-duplicate champion, nobody holds two singles belts
        assert bs.enable_title("WCW") and bs.enable_title("NWO")
        assert not bs.enable_title("WCW")
        assert bs.active_belts == ["WORLD", "IC", "TAG", "WCW", "NWO"]
        for b in ("WCW", "NWO"):
            champ = bs.champion_of(b)
            assert len(champ) == 1 and bs.wrestlers[champ[0]]["div"] == b
            assert len(bs.rankings[b]) >= 1
            assert all(bs.wrestlers[w]["div"] == b for w in bs.rankings[b])
        singles = [bs.champion_of(b)[0] for b in bs.divisions]
        assert len(singles) == len(set(singles))
        assert "sting" in [bs.champion_of("WCW")[0]] + bs.rankings["WCW"]
        assert "hall" in [bs.champion_of("NWO")[0]] + bs.rankings["NWO"]
        _assert_universe_consistent(bs)

        # Title bouts for the new belts: stake, champion locked in, title change recorded
        bs.show["matches"] = [bs._blank_match("SINGLES", ["bret", "owen"])]
        bs.relabel_slots()
        while bs.matches[0].get("title") != "WCW":
            bs.cycle_title(0)
        wcw = bs.champion_of("WCW")[0]
        assert wcw in bs.matches[0]["roster_ids"]
        challenger = next(w for w in bs.matches[0]["roster_ids"] if w != wcw)
        bs.matches[0]["booked_winner"] = bs.matches[0]["roster_ids"].index(challenger)
        bs.sim_match(0)
        assert bs.champion_of("WCW") == [challenger] and bs.matches[0]["title_change"]
        assert bs.title_history[-1]["belt"] == "WCW"

        # Picker rules via set_fighter
        bs.show["matches"] = [bs._blank_match("SINGLES", ["bret", "owen"]), bs._blank_match("SINGLES", ["rock", "austin"])]
        bs.relabel_slots()
        assert not bs.set_fighter(0, 0, "rock") and "ALREADY BOOKED" in bs.last_banner
        assert bs.set_fighter(0, 1, "bret") and bs.matches[0]["roster_ids"] == ["owen", "bret"]  # swap
        assert bs.set_fighter(0, 0, "piper") and bs.matches[0]["roster_ids"] == ["piper", "bret"]
        bs.cycle_title(1)  # WORLD title onto bout 2 -> champion locked in
        champ_w = bs.champion_of("WORLD")[0]
        assert bs.matches[1]["title"] == "WORLD" and champ_w in bs.matches[1]["roster_ids"]
        lock_pos = bs.matches[1]["roster_ids"].index(champ_w)
        assert not bs.set_fighter(1, lock_pos, "jake") and "LOCKED" in bs.last_banner
        assert bs.set_fighter(1, 1 - lock_pos, "jake")

        # Picker screen: keyboard flow, filters, divisions list optional divisions
        ui = BookingScreen(portraits, bs)
        ui.view = "CARD"
        ui.cursor = 0
        assert ui.handle_key(pygame.K_2)[0] == "move" and ui.picker_open and ui.picker_pos == 1
        assert "WCW" in ui.picker_filters() and "NWO" in ui.picker_filters()
        ui.picker_filter = "NWO"
        assert all(bs.wrestlers[w]["div"] == "NWO" for w in ui.picker_entries())
        ui.picker_filter = "FREE"
        assert all(bs.booked_slot_of(w, exclude_slot=0) < 0 for w in ui.picker_entries())
        target = ui.picker_entries()[0]
        ui.picker_cursor = 0
        assert ui.handle_key(pygame.K_RETURN)[0] == "stay"
        assert bs.matches[0]["roster_ids"][1] == target
        ui.draw(screen)
        assert ui.handle_key(pygame.K_ESCAPE) == ("move", None) and not ui.picker_open

        # Rankings desk shows 5 columns; M cycles through all divisions; toolbar toggles
        ui.view = "RANKINGS"
        assert ui.rank_columns() == ["WORLD", "IC", "WCW", "NWO", "TAG"]
        ui.draw(screen)
        mover = bs.rankings["IC"][-1]
        assert bs.switch_division(mover) == "WCW" and bs.switch_division(mover) == "NWO" and bs.switch_division(mover) == "WORLD"

        # Auto-booking uses the new belts on a PPV
        bs.show["is_ppv"] = True
        bs.auto_book_card(save=False)
        titles = [m.get("title") for m in bs.matches]
        assert "WCW" in titles and "NWO" in titles and len(bs.matches) <= 8
        assert len({w for m in bs.matches for w in m["roster_ids"]}) == sum(len(m["roster_ids"]) for m in bs.matches)

        # Save / load round trip keeps optional titles and divisions
        bs.save()
        bs2 = BookingState(path)
        assert bs2.load() and bs2.enabled_titles == ["WCW", "NWO"]
        assert bs2.champion_of("NWO") == bs.champion_of("NWO") and bs2.rankings["WCW"] == bs.rankings["WCW"]
        _assert_universe_consistent(bs2)

        # Retiring nWo: needs two presses on the desk, members return to WORLD / IC, title stakes cleared
        ui2 = BookingScreen(portraits, bs2)
        ui2.view = "RANKINGS"
        nwo_members = [w for w, s in bs2.wrestlers.items() if s["div"] == "NWO"]
        ui2.handle_key(pygame.K_n)
        assert "NWO" in bs2.enabled_titles and ui2.title_toggle_armed == "NWO"
        ui2.draw(screen)
        ui2.handle_key(pygame.K_n)
        assert bs2.enabled_titles == ["WCW"] and "NWO" not in bs2.champions and "NWO" not in bs2.rankings
        assert all(bs2.wrestlers[w]["div"] in ("WORLD", "IC") for w in nwo_members)
        assert all(m.get("title") != "NWO" for m in bs2.matches if not m.get("completed"))
        _assert_universe_consistent(bs2)

        # Re-importing keeps the optional titles the booker added
        bs2.new_universe(None, seed=5, save=False)
        assert bs2.enabled_titles == ["WCW"] and bs2.champion_of("WCW")
        _assert_universe_consistent(bs2)

        # Old saves (no enabled_titles) still load as core-only universes
        import json as _json
        data = _json.loads(Path(path).read_text(encoding="utf-8"))
        data.pop("enabled_titles", None)
        for b in ("WCW", "NWO"):
            data["champions"].pop(b, None)
            data["rankings"].pop(b, None)
        Path(path).write_text(_json.dumps(data), encoding="utf-8")
        bs3 = BookingState(path)
        assert bs3.load() and bs3.enabled_titles == [] and bs3.divisions == ["WORLD", "IC"]
        _assert_universe_consistent(bs3)
    print("[BOOK 7/7] Optional WCW/nWo titles (divisions, title bouts, auto-book, save/load, retire) + competitor picker: PASS")


def main() -> None:
    portraits = load_32bit_portraits(str(ASSETS))
    test_1_default_seed()
    test_2_career_import()
    test_3_card_controls_and_sim()
    test_4_live_play_through_shell(portraits)
    test_5_desk_rollover_persistence_render(portraits)
    test_6_mouse_flow(portraits)
    test_7_optional_titles_and_picker(portraits)
    print("\n=== ALL 7/7 BOOKING MODE GATE CHECKS PASSED! ===")


if __name__ == "__main__":
    main()
