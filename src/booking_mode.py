"""Universe Booking Mode: run the whole promotion as the booker.

Seeds a persistent wrestling universe from the Championship Career save (champions, contender
ladders, the career superstar's overness/record and rival heat), then lets you:
  - Book weekly TV shows and Pay-Per-Views from the career's Road-to-WrestleMania calendar
    (or flip any week to a PPV, change arena, add/remove bouts, auto-book a card from rankings).
  - Put the World, Intercontinental and Tag Team titles on the line in any bout, and add the
    optional WCW World Heavyweight and nWo World Heavyweight championships (each with its own
    division) to the universe whenever you like.
  - Pick every competitor yourself from a roster picker (rankings, popularity and card conflicts shown).
  - Run each bout as a CPU SIMULATION (optionally with a booker-decided winner), PLAY it live
    controlling any participant/team, or run it as 2-player VERSUS.
  - Watch results drive the universe: popularity, momentum, W-L-D records, division rankings,
    tag team rankings, rivalries, title reigns/history, show ratings and promotion prestige.
  - Take full creative control on the Rankings desk: reorder contenders, move wrestlers between
    divisions and award or strip championships.
"""

from __future__ import annotations

import json
import os
import random
from typing import Any

import pygame

from career_mode import (
    CAREER_LADDERS,
    DEFAULT_TAG_PARTNERS,
    SEASON_CALENDAR,
    draw_championship_belt,
)
from event_presentation import EVENT_BRANDING
from match_rating import draw_star_rating, grade_for_stars
from rumble_manager import coerce_rumble_size
from menu_system import read_menu_pad_dir
from ring import RING_THEMES
from roster import ROSTER, ROSTER_BY_ID, active_only, is_playable, playable_id


class _PlayableIds:
    """`wid in _PLAYABLE`: a known legend on the active roster (stored legends sit out of booking)."""

    def __contains__(self, wid) -> bool:
        return wid in ROSTER_BY_ID and is_playable(wid)


_PLAYABLE = _PlayableIds()
from ui_kit import (
    THEME,
    display_font,
    draw_backdrop,
    draw_hgrad,
    draw_panel,
    draw_select_bar,
    draw_slant,
    draw_vgrad,
    font as ui_font,
)
from universe_model import (
    BRAND_COLOURS,
    BRAND_LIBRARY,
    DEFAULT_PRESET,
    EXTRA_BRAND_TEMPLATES,
    MONTHS,
    PRESETS,
    PRESET_ORDER,
    SEASON_WEEKS,
    TITLE_LIBRARY,
    WEEKDAYS,
    BrandDraft,
    assign_brands,
    compare_dates,
    count_events_until,
    current_event,
    default_alignment,
    event_index_of,
    events_for_week,
    legacy_show_defs,
    month_of_week,
    next_event_cursor,
    preset_data,
    schedule_key,
    show_def,
    week_label,
    week_of_month,
)

WINDOW_W, WINDOW_H = 1280, 720

BOOKING_SAVE_VERSION = 2  # v2: brands, title records, show definitions, alignment (v1 saves migrate on load)
BOOKING_DIVISIONS: tuple[str, ...] = ("WORLD", "IC")  # core singles divisions (always present)
BOOKING_BELTS: tuple[str, ...] = ("WORLD", "IC", "TAG")  # core championships (always present)
OPTIONAL_BELTS: tuple[str, ...] = ("WCW", "NWO")  # booker can add/retire these; each is a singles division
ALL_BELTS: tuple[str, ...] = ("WORLD", "IC", "TAG", "WCW", "NWO")
BELT_NAMES: dict[str, str] = {
    "WORLD": "WORLD HEAVYWEIGHT",
    "IC": "INTERCONTINENTAL",
    "TAG": "TAG TEAM",
    "WCW": "WCW WORLD HEAVYWEIGHT",
    "NWO": "nWo WORLD HEAVYWEIGHT",
}
BELT_SHORT: dict[str, str] = {"WORLD": "WORLD", "IC": "IC", "TAG": "TAG", "WCW": "WCW", "NWO": "nWo"}
# Who moves into a newly created optional division (first available, non-champions, in this order).
OPTIONAL_TITLE_SEEDS: dict[str, tuple[str, ...]] = {
    "WCW": ("sting", "flair", "luger", "ddp", "booker", "rude", "sid"),
    "NWO": ("hall", "nash", "hogan", "macho", "dibiase", "sid", "piper"),
}
OPTIONAL_TITLE_SEEDS = {k: tuple(active_only(v)) + tuple(r["id"] for r in ROSTER if r["id"] not in v)
                        for k, v in OPTIONAL_TITLE_SEEDS.items()}

BOOKING_MODES: tuple[str, ...] = (
    "SINGLES",
    "TAG TEAM",
    "NO DQ",
    "STEEL CAGE",
    "LADDER",
    "TRIPLE THREAT",
    "FATAL 4-WAY",
    "ROYAL RUMBLE",
)
BOOKING_RUMBLE_SIZE = 30            # booked Royal Rumbles are the 30-man main-event size

RUMBLE_ENTRY_CHOICES: tuple[str, ...] = ("RANDOM", "#1 IRONMAN", "#10 MID", "#18 LATE")
CONTROL_MODES: tuple[str, ...] = ("SIM", "PLAY", "2P VS")
DIFFICULTIES: tuple[str, ...] = ("EASY", "NORMAL", "HARD")
MAX_CARD: int = 8
HISTORY_KEEP: int = 40
TITLE_HISTORY_KEEP: int = 60


def _shade(c, k: float) -> tuple[int, int, int]:
    return (int(c[0] * k), int(c[1] * k), int(c[2] * k))


def _glass(surf: pygame.Surface, r: pygame.Rect, top, bottom, alpha: int = 230) -> None:
    """Hard-cornered translucent vertical-gradient tile (2K broadcast style)."""
    tile = pygame.Surface(r.size, pygame.SRCALPHA)
    draw_vgrad(tile, tile.get_rect(), top, bottom, alpha, alpha)
    surf.blit(tile, r.topleft)


def _render_fit(font: pygame.font.Font, text: str, color: tuple[int, int, int], max_w: int) -> pygame.Surface:
    surf = font.render(text, True, color)
    if surf.get_width() > max_w > 0:
        nh = max(8, int(round(surf.get_height() * (max_w / float(surf.get_width())))))
        surf = pygame.transform.smoothscale(surf, (max_w, nh))
    return surf


def _name(wid: str) -> str:
    return str(ROSTER_BY_ID[wid]["name"]) if wid in _PLAYABLE else "TBD"


def _base_strength(wid: str) -> float:
    e = ROSTER_BY_ID.get(wid, ROSTER[0])
    return float(e.get("power", 1.0)) * 0.55 + float(e.get("speed", 1.0)) * 0.45


def _core_division_for(wid: str) -> str:
    return "WORLD" if _base_strength(wid) >= 1.03 else "IC"


def _required_fighters(mode: str) -> int:
    if mode in ("TAG TEAM", "FATAL 4-WAY", "ROYAL RUMBLE"):
        return 4
    if mode == "TRIPLE THREAT":
        return 3
    return 2


def match_sides(mode: str, ids: list[str]) -> list[list[str]]:
    """Group a bout's roster ids into competing sides (teams for tag, individuals otherwise)."""
    if mode == "TAG TEAM":
        return [list(ids[0:2]), list(ids[2:4])]
    return [[i] for i in ids]


def side_label(side: list[str]) -> str:
    return " & ".join(_name(w) for w in side)


def _rival_key(a: str, b: str) -> str:
    return "|".join(sorted((a, b)))


def _team_key(team: list[str]) -> tuple[str, ...]:
    return tuple(sorted(team))


def _slot_weight(idx: int, total: int) -> float:
    if idx == total - 1:
        return 1.50
    if idx == total - 2 and total >= 3:
        return 1.25
    return 1.00


def show_grade(stars: float, is_ppv: bool) -> str:
    if stars >= 4.50:
        return "SHOW OF THE YEAR!!" if not is_ppv else "PPV OF THE YEAR!!"
    if stars >= 4.00:
        return "ALL-TIME CLASSIC"
    if stars >= 3.50:
        return "RED-HOT BROADCAST"
    if stars >= 2.75:
        return "SOLID SHOW"
    return "MIXED CROWD REACTION"


def _slot_labels(n: int, is_ppv: bool) -> list[str]:
    if n <= 0:
        return []
    if n == 1:
        return ["MAIN EVENT"]
    labels = ["OPENER" if is_ppv else "OPENING CONTEST"]
    mids = ["UNDERCARD", "MIDCARD", "FEATURED BOUT", "SPOTLIGHT BOUT", "UPPER MIDCARD"]
    while len(labels) < n - 2:
        labels.append(mids[min(len(labels) - 1, len(mids) - 1)])
    if n >= 3:
        labels.append("CO-MAIN EVENT")
    labels.append("MAIN EVENT")
    return labels[:n]


class BookingState:
    """Authoritative persistent universe: roster standing, rankings, titles, rivalries and the weekly show."""

    def __init__(self, save_path: str | None = None) -> None:
        self.save_path = save_path
        self.active: bool = False
        self.imported_from_career: bool = False
        self.season_year: int = 1
        self.season_week: int = 1
        self.seed: int = 1987
        self.prestige: int = 50
        self.ai_difficulty: str = "NORMAL"
        self.grapple_mode: str = "MASH"
        self.wrestlers: dict[str, dict[str, Any]] = {}
        self.rankings: dict[str, list[str]] = {"WORLD": [], "IC": []}
        self.enabled_titles: list[str] = []  # optional championships added by the booker (WCW / NWO)
        # Universe 2.0 (v2 save): brands, title records, weekly / PPV show definitions, season length
        self.preset: str = DEFAULT_PRESET
        self.brands: list[dict[str, Any]] = []
        self.titles: dict[str, dict[str, Any]] = {}
        self.show_defs: list[dict[str, Any]] = []
        self.season_weeks: int = SEASON_WEEKS
        self.week_event_idx: int = 0
        self.scheduled_cards: dict[str, dict[str, Any]] = {}
        self.trade_log: list[dict[str, Any]] = []
        self.rumble_winner: dict[str, Any] | None = None  # Royal Rumble winner's WrestleMania title shot
        self._editing_key: str = ""  # transient: non-empty while pre-booking a future show
        self.active_draft: BrandDraft | None = None
        self.tag_rankings: list[list[str]] = []
        self.champions: dict[str, dict[str, Any]] = {}
        self.title_history: list[dict[str, Any]] = []
        self.rivalries: dict[str, int] = {}
        self.show: dict[str, Any] = {}
        self.history: list[dict[str, Any]] = []
        self.last_banner: str = ""
        self.last_save_error: str = ""

    # ------------------------------------------------------------------ seeding

    def new_universe(self, career_state=None, seed: int | None = None, save: bool = True, preset: str | None = None) -> None:
        """Create a fresh universe, importing rankings/champions/heat from an active career save if given.

        `preset` picks the brand setup (WWF_ONLY / MONDAY_NIGHT_WAR / INVASION); default keeps the current one.
        """
        self._apply_preset(preset or self.preset or DEFAULT_PRESET)
        self.seed = int(seed) if seed is not None else random.SystemRandom().randrange(1, 2**30)
        keep_titles = [b for b in self.enabled_titles if b in OPTIONAL_BELTS]  # survive a re-import
        self.enabled_titles = []
        career = career_state if (career_state is not None and getattr(career_state, "active", False)) else None
        self.imported_from_career = career is not None
        self.active = True
        self.prestige = 50
        self.history = []
        self.title_history = []
        self.rivalries = {}
        self.wrestlers = {}
        self.week_event_idx = 0
        self.scheduled_cards = {}
        self.trade_log = []
        self.rumble_winner = None
        self._editing_key = ""
        self.active_draft = None
        player_id = ""
        if career is not None and getattr(career, "player_id", "") in _PLAYABLE:
            player_id = str(career.player_id)

        def _ladder_opps(k: str) -> list[str]:
            if career is not None and k in getattr(career, "ladders", {}):
                opps = list(career.ladders[k].get("opponents", []))
                if len(opps) == 6 and all(o in _PLAYABLE for o in opps):
                    return opps
            return [r["opp"] for r in CAREER_LADDERS[k]["rungs"]]

        def _ladder(k: str) -> dict[str, Any]:
            if career is not None and k in getattr(career, "ladders", {}):
                return dict(career.ladders[k])
            return {"rung": 0, "champion": False, "defenses": 0}

        # ---- divisions: career ladder opponents first, then reserves, then everyone else by power
        div_of: dict[str, str] = {}
        ordered: dict[str, list[str]] = {"WORLD": [], "IC": []}
        for k in ("WORLD", "IC"):
            opps = _ladder_opps(k)

            # rungs[5] is the reigning champion; rungs[4] is the #1 contender ... rungs[0] is #5
            for oid in [opps[4], opps[3], opps[2], opps[1], opps[0]]:
                if oid not in div_of and oid != player_id:
                    div_of[oid] = k
                    ordered[k].append(oid)
        for k in ("WORLD", "IC"):
            for oid in CAREER_LADDERS[k]["reserves"]:
                if oid in _PLAYABLE and oid not in div_of and oid != player_id:
                    div_of[oid] = k
                    ordered[k].append(oid)

        # ---- champions (career boss of each ladder, or the career superstar if they hold the gold)
        self.champions = {}
        champ_ids: dict[str, list[str]] = {}
        for k in ("WORLD", "IC"):
            ls = _ladder(k)
            boss = _ladder_opps(k)[5]
            if player_id and bool(ls.get("champion")):
                champ_ids[k] = [player_id]
            elif boss == player_id or (champ_ids.get("WORLD") == [boss]):
                # never let one legend hold both singles belts unless the career earned it
                spare = next((o for o in ordered[k] if o not in sum(champ_ids.values(), [])), ROSTER[0]["id"])
                champ_ids[k] = [spare]
            else:
                champ_ids[k] = [boss]
        tag_ls = _ladder("TAG")
        if player_id and bool(tag_ls.get("champion")):
            partner = str(getattr(career, "tag_partner_id", "")) if career is not None else ""
            if partner not in _PLAYABLE or partner == player_id:
                partner = playable_id(DEFAULT_TAG_PARTNERS.get(player_id, "owen"), taken={player_id})
            champ_ids["TAG"] = [player_id, partner]
        else:
            t_rungs = CAREER_LADDERS["TAG"]["rungs"]
            boss = _ladder_opps("TAG")[5]
            partner = playable_id(str(t_rungs[5].get("partner", DEFAULT_TAG_PARTNERS.get(boss, "earthquake"))), taken={boss})
            if partner == boss or partner == player_id or partner not in _PLAYABLE:
                partner = next(r["id"] for r in ROSTER if r["id"] not in (boss, player_id))
            if boss == player_id:
                boss = next(r["id"] for r in ROSTER if r["id"] not in (partner, player_id))
            champ_ids["TAG"] = [boss, partner]

        # Remove singles champions from contender lists; give the career superstar their ladder position
        for k in ("WORLD", "IC"):
            ordered[k] = [o for o in ordered[k] if o not in champ_ids[k]]
        if player_id:
            w_ls, ic_ls = _ladder("WORLD"), _ladder("IC")
            if w_ls.get("champion"):
                p_div = "WORLD"
            elif ic_ls.get("champion"):
                p_div = "IC"
            elif getattr(career, "active_ladder", "IC") in ("WORLD", "IC"):
                p_div = str(career.active_ladder)
            else:
                p_div = "WORLD" if int(w_ls.get("rung", 0)) >= int(ic_ls.get("rung", 0)) else "IC"
            div_of[player_id] = p_div
            if player_id not in champ_ids[p_div]:
                rung = int(_ladder(p_div).get("rung", 0))
                ins = max(0, min(len(ordered[p_div]), 5 - rung))
                ordered[p_div].insert(ins, player_id)
        for k in ("WORLD", "IC"):
            for cid in champ_ids[k]:
                div_of.setdefault(cid, k)
        for r in ROSTER:
            wid = r["id"]
            if wid not in div_of:
                strength = float(r.get("power", 1.0)) * 0.55 + float(r.get("speed", 1.0)) * 0.45
                k = "WORLD" if strength >= 1.03 else "IC"
                div_of[wid] = k
                if wid not in champ_ids[k]:
                    ordered[k].append(wid)
        self.rankings = {k: [o for o in ordered[k] if o in _PLAYABLE] for k in ("WORLD", "IC")}

        # ---- per-wrestler standing
        for r in ROSTER:
            wid = r["id"]
            strength = float(r.get("power", 1.0)) * 0.55 + float(r.get("speed", 1.0)) * 0.45
            pop = 38 + int(round((strength - 0.95) * 80))
            d = div_of.get(wid, "IC")
            if wid in self.rankings.get(d, []):
                pop += max(0, 26 - self.rankings[d].index(wid) * 3)
            if any(wid in v for v in champ_ids.values()):
                pop += 30
            if d == "WORLD":
                pop += 6
            self.wrestlers[wid] = {"div": d, "pop": max(10, min(95, pop)), "mom": 0, "w": 0, "l": 0, "d": 0}
        brand_of = assign_brands([r["id"] for r in ROSTER], self.preset)
        for r in ROSTER:
            st_r = self.wrestlers[r["id"]]
            st_r["brand"] = brand_of.get(r["id"], self.brands[0]["id"])
            st_r["alignment"] = default_alignment(r)
            st_r["allies"] = []
        if player_id and career is not None:
            pw = self.wrestlers[player_id]
            pw["pop"] = max(10, min(99, max(int(pw["pop"]), int(getattr(career, "overness", 20)) + 30)))
            pw["w"] = max(0, int(getattr(career, "wins", 0)))
            pw["l"] = max(0, int(getattr(career, "losses", 0)))
            pw["mom"] = max(-10, min(10, int(getattr(career, "streak", 0))))
            for oid, heat in dict(getattr(career, "rival_heat", {})).items():
                if oid in _PLAYABLE and oid != player_id and int(heat) > 0:
                    self.rivalries[_rival_key(player_id, oid)] = int(heat)
            self.season_year = max(1, int(getattr(career, "season_year", 1)))
            self.season_week = max(1, min(len(SEASON_CALENDAR), int(getattr(career, "season_week", 1))))
            self.grapple_mode = str(getattr(career, "grapple_mode", "MASH"))
        else:
            self.season_year, self.season_week = 1, 1
        for k, ids in champ_ids.items():
            self.champions[k] = {"holder": list(ids), "since_year": self.season_year, "since_week": self.season_week, "defenses": 0}
            self.title_history.append({
                "belt": k, "holder": list(ids), "names": side_label(ids), "year": self.season_year,
                "week": self.season_week, "show": "UNIVERSE START", "how": "INAUGURAL CHAMPION",
            })

        # ---- tag team rankings: career tag ladder teams, then classic pairings
        self.tag_rankings = []
        taken: set[str] = set(champ_ids["TAG"])
        t_rungs = CAREER_LADDERS["TAG"]["rungs"]
        cand: list[list[str]] = [[str(t_rungs[i]["opp"]), str(t_rungs[i].get("partner", ""))] for i in (4, 3, 2, 1, 0)]
        if player_id and player_id not in champ_ids["TAG"] and career is not None:
            partner = str(getattr(career, "tag_partner_id", ""))
            if partner in _PLAYABLE and partner != player_id:
                rung = int(tag_ls.get("rung", 0))
                cand.insert(max(0, min(5, 5 - rung)), [player_id, partner])
        cand += [[a, b] for a, b in DEFAULT_TAG_PARTNERS.items()]
        for team in cand:
            a, b = team[0], team[1]
            if a in _PLAYABLE and b in _PLAYABLE and a != b and a not in taken and b not in taken:
                self.tag_rankings.append([a, b])
                taken.update((a, b))
        for b in keep_titles:
            self.enable_title(b, save=False)
        self._new_show_for_week()
        self.auto_book_card(save=False)
        src = "CAREER SAVE" if self.imported_from_career else "CLASSIC ROSTER"
        self.last_banner = f"NEW UNIVERSE CREATED FROM {src}!  BOOK YOUR FIRST SHOW."
        if save:
            self.save()

    # ------------------------------------------------------------------ queries

    # ------------------------------------------------------------------ Universe 2.0 data helpers

    def _apply_preset(self, preset: str) -> None:
        data = preset_data(preset)
        self.preset = data["preset"]
        self.brands = data["brands"]
        self.titles = data["titles"]
        self.show_defs = data["show_defs"]
        self.season_weeks = SEASON_WEEKS

    def brand_ids(self) -> list[str]:
        return [str(b["id"]) for b in self.brands]

    def brand(self, brand_id: str) -> dict[str, Any] | None:
        return next((b for b in self.brands if b.get("id") == brand_id), None)

    def brand_of(self, wid: str) -> str:
        return str(self.wrestlers.get(wid, {}).get("brand", self.brands[0]["id"] if self.brands else "WWF"))

    def brand_roster(self, brand_id: str) -> list[str]:
        return [w for w, st in self.wrestlers.items() if st.get("brand") == brand_id]

    def brand_colour(self, brand_id: str) -> tuple[int, int, int]:
        b = self.brand(brand_id)
        if b and isinstance(b.get("colour"), (list, tuple)) and len(b["colour"]) == 3:
            return (int(b["colour"][0]), int(b["colour"][1]), int(b["colour"][2]))
        return (232, 62, 62)

    def brand_short(self, brand_id: str) -> str:
        b = self.brand(brand_id)
        return str(b.get("short") or b.get("id") or brand_id) if b else str(brand_id)

    def brand_shows(self, brand_id: str) -> list[dict[str, Any]]:
        return [sd for sd in self.show_defs if brand_id in sd.get("brands", [])]

    def brand_titles(self, brand_id: str) -> list[str]:
        return [b for b in self.active_belts if self.title_meta(b).get("brand") in (brand_id, "shared")]

    # ---- Step 4: Brands, Draft & Trades

    def add_brand(
        self,
        name: str,
        short: str,
        colour: tuple[int, int, int] | list[int],
        brand_id: str | None = None,
        save: bool = True,
    ) -> tuple[bool, str]:
        if len(self.brands) >= 4:
            self.last_banner = "MAXIMUM OF 4 BRANDS REACHED"
            return False, self.last_banner
        raw_id = (brand_id or short or name).upper()
        bid = "".join(ch for ch in raw_id if ch.isalnum())[:10] or f"BR{len(self.brands) + 1}"
        if bid in self.brand_ids():
            n = 2
            while f"{bid}{n}" in self.brand_ids():
                n += 1
            bid = f"{bid}{n}"
        rec = {
            "id": bid,
            "name": str(name).strip().upper() or bid,
            "short": str(short).strip()[:8] or bid[:4],
            "colour": [int(colour[0]), int(colour[1]), int(colour[2])],
        }
        self.brands.append(rec)
        self.last_banner = f"BRAND CREATED: {rec['name']} ({rec['short']})"
        if save:
            self.save()
        return True, bid

    def edit_brand(
        self,
        brand_id: str,
        name: str | None = None,
        short: str | None = None,
        colour: tuple[int, int, int] | list[int] | None = None,
        save: bool = True,
    ) -> bool:
        b = self.brand(brand_id)
        if b is None:
            return False
        if name is not None and name.strip():
            b["name"] = str(name).strip().upper()
        if short is not None and short.strip():
            b["short"] = str(short).strip()[:8]
        if colour is not None and len(colour) == 3:
            b["colour"] = [int(colour[0]), int(colour[1]), int(colour[2])]
        self.last_banner = f"UPDATED BRAND: {b['name']}"
        if save:
            self.save()
        return True

    def delete_brand(self, brand_id: str, save: bool = True) -> tuple[bool, str]:
        if len(self.brands) <= 1:
            self.last_banner = "CANNOT DELETE THE LAST REMAINING BRAND"
            return False, self.last_banner
        b = self.brand(brand_id)
        if b is None:
            return False, "BRAND NOT FOUND"
        self.brands = [x for x in self.brands if x.get("id") != brand_id]
        fallback = self.brands[0]["id"]
        for st in self.wrestlers.values():
            if st.get("brand") == brand_id:
                st["brand"] = fallback
        for rec in self.titles.values():
            if rec.get("brand") == brand_id:
                rec["brand"] = fallback
        for sd in self.show_defs:
            sd["brands"] = [x for x in sd.get("brands", []) if x != brand_id] or [fallback]
        if brand_id in self.show.get("brands", []):
            self.show["brands"] = [x for x in self.show.get("brands", []) if x != brand_id] or [fallback]
        self.last_banner = f"BRAND {b['short']} FOLDED — ROSTER & SHOWS MOVED TO {self.brand_short(fallback)}"
        if save:
            self.save()
        return True, self.last_banner

    def assign_brand(self, wid: str, brand_id: str, save: bool = True) -> bool:
        if wid not in self.wrestlers or brand_id not in self.brand_ids():
            return False
        old = self.brand_of(wid)
        if old == brand_id:
            return False
        self.wrestlers[wid]["brand"] = brand_id
        self.trade_log.append({
            "year": self.season_year,
            "week": self.season_week,
            "kind": "MOVE",
            "text": f"{_name(wid)}: {self.brand_short(old)} -> {self.brand_short(brand_id)}",
        })
        self.trade_log = self.trade_log[-30:]
        self.last_banner = f"{_name(wid)} ASSIGNED TO {self.brand_short(brand_id)}"
        if save:
            self.save()
        return True

    def trade_superstars(self, wid_a: str, wid_b: str, save: bool = True) -> tuple[bool, str]:
        if wid_a not in self.wrestlers or wid_b not in self.wrestlers or wid_a == wid_b:
            return False, "SELECT TWO DIFFERENT SUPERSTARS TO TRADE"
        ba, bb = self.brand_of(wid_a), self.brand_of(wid_b)
        if ba == bb:
            msg = f"{_name(wid_a)} & {_name(wid_b)} ARE ALREADY ON {self.brand_short(ba)}"
            self.last_banner = msg
            return False, msg
        self.wrestlers[wid_a]["brand"] = bb
        self.wrestlers[wid_b]["brand"] = ba
        msg = f"BLOCKBUSTER TRADE! {_name(wid_a)} -> {self.brand_short(bb)}  FOR  {_name(wid_b)} -> {self.brand_short(ba)}"
        self.trade_log.append({"year": self.season_year, "week": self.season_week, "kind": "TRADE", "text": msg})
        self.trade_log = self.trade_log[-30:]
        self.last_banner = msg
        if save:
            self.save()
        return True, msg

    def apply_brand_preset(self, preset_key: str, reseed_rosters: bool = True, save: bool = True) -> bool:
        """Switch the active universe's brands, show schedule and (optionally) roster split to a preset."""
        if preset_key not in PRESETS:
            return False
        self.close_prebooking(save=False)
        self._apply_preset(preset_key)
        if reseed_rosters:
            bm = assign_brands(list(self.wrestlers.keys()), self.preset)
            for wid, st in self.wrestlers.items():
                st["brand"] = bm.get(wid, self.brands[0]["id"])
        self._normalise_v2()
        self.scheduled_cards = {}
        self.week_event_idx = 0
        if not any(m.get("completed") for m in self.show.get("matches", [])):
            self._new_show_for_week()
            self.auto_book_card(save=False)
        self.last_banner = f"PRESET APPLIED: {PRESETS[self.preset]['label']} ({len(self.brands)} BRANDS, {len(self.show_defs)} SHOWS)"
        if save:
            self.save()
        return True

    def start_draft(self, seed: int | None = None) -> BrandDraft | None:
        if len(self.brands) < 2:
            self.last_banner = "ADD A SECOND BRAND (OR PICK MONDAY NIGHT WAR) BEFORE STARTING A DRAFT"
            return None
        pool = sorted(self.wrestlers.keys(), key=lambda w: (-int(self.wrestlers[w].get("pop", 50)), -self._strength(w), _name(w)))
        draft_seed = int(seed) if seed is not None else (self.seed + self.season_year * 313 + self.season_week * 19)
        self.active_draft = BrandDraft(self.brand_ids(), pool, seed=draft_seed)
        self.last_banner = f"BRAND DRAFT STARTED! {self.brand_short(self.active_draft.current_brand())} IS ON THE CLOCK!"
        return self.active_draft

    def draft_score(self, wid: str) -> float:
        return self._strength(wid) + int(self.wrestlers.get(wid, {}).get("pop", 50)) * 0.01

    def commit_draft(self, draft: BrandDraft | None = None, save: bool = True) -> bool:
        d = draft or self.active_draft
        if d is None or not d.finished:
            self.last_banner = "FINISH ALL DRAFT PICKS BEFORE COMMITTING"
            return False
        for wid, bid in d.assignment_map().items():
            if wid in self.wrestlers and bid in self.brand_ids():
                self.wrestlers[wid]["brand"] = bid
        counts = "  •  ".join(f"{self.brand_short(b)}: {len(self.brand_roster(b))}" for b in self.brand_ids())
        self.trade_log.append({
            "year": self.season_year,
            "week": self.season_week,
            "kind": "DRAFT",
            "text": f"BRAND DRAFT COMPLETE ({counts})",
        })
        self.trade_log = self.trade_log[-30:]
        self.active_draft = None
        if not any(m.get("completed") for m in self.show.get("matches", [])):
            self.auto_book_card(save=False)
        self.last_banner = f"BRAND DRAFT COMMITTED!  {counts}"
        if save:
            self.save()
        return True

    # ---- Step 5: Show Editor CRUD

    def add_show_def(
        self,
        name: str,
        show_type: str = "weekly",
        brands: list[str] | None = None,
        weekday: int = 0,
        month: int = 1,
        match_slots: int = 5,
        arena: str = "CLASSIC WWF",
        save: bool = True,
    ) -> tuple[bool, dict[str, Any] | None]:
        st = "ppv" if str(show_type).lower() == "ppv" else "weekly"
        valid_ids = self.brand_ids()
        host = [b for b in (brands or [valid_ids[0]]) if b in valid_ids] or [valid_ids[0]]
        raw_id = "".join(ch for ch in str(name).upper() if ch.isalnum())[:12] or ("PPV" if st == "ppv" else "SHOW")
        existing = {str(sd["id"]) for sd in self.show_defs}
        sid = raw_id
        n = 2
        while sid in existing:
            sid = f"{raw_id[:10]}{n}"
            n += 1
        rec: dict[str, Any] = {
            "id": sid,
            "name": str(name).strip().upper() or sid,
            "brands": host,
            "type": st,
            "weekday": 6 if st == "ppv" else max(0, min(6, int(weekday))),
            "month": max(1, min(12, int(month))) if st == "ppv" else 0,
            "week_of_month": 4 if st == "ppv" else 0,
            "match_slots": max(3, min(MAX_CARD, int(match_slots))),
            "arena": arena if arena in RING_THEMES else "CLASSIC WWF",
        }
        self.show_defs.append(rec)
        self._sync_current_show_meta()
        self.last_banner = f"SHOW ADDED: {rec['name']} ({'PPV' if st == 'ppv' else WEEKDAYS[rec['weekday']]})"
        if save:
            self.save()
        return True, rec

    def edit_show_def(self, show_id: str, save: bool = True, **fields: Any) -> bool:
        sd = show_def(self.show_defs, show_id)
        if sd is None:
            return False
        if "name" in fields and str(fields["name"]).strip():
            sd["name"] = str(fields["name"]).strip().upper()
        if "type" in fields:
            st = "ppv" if str(fields["type"]).lower() == "ppv" else "weekly"
            sd["type"] = st
            if st == "ppv":
                sd["weekday"] = 6
                sd["month"] = max(1, min(12, int(fields.get("month", sd.get("month") or 1))))
                sd["week_of_month"] = 4
            else:
                sd["month"] = 0
                sd["week_of_month"] = 0
        if "weekday" in fields and sd.get("type") != "ppv":
            sd["weekday"] = max(0, min(6, int(fields["weekday"])))
        if "month" in fields and sd.get("type") == "ppv":
            sd["month"] = max(1, min(12, int(fields["month"])))
            sd["week_of_month"] = 4
        if "match_slots" in fields:
            sd["match_slots"] = max(3, min(MAX_CARD, int(fields["match_slots"])))
        if "arena" in fields and fields["arena"] in RING_THEMES:
            sd["arena"] = str(fields["arena"])
        if "brands" in fields:
            valid_ids = self.brand_ids()
            nb = [b for b in fields["brands"] if b in valid_ids]
            if nb:
                sd["brands"] = nb
        self._sync_current_show_meta()
        self.last_banner = f"UPDATED SHOW: {sd['name']}"
        if save:
            self.save()
        return True

    def delete_show_def(self, show_id: str, save: bool = True) -> tuple[bool, str]:
        weekly_count = sum(1 for sd in self.show_defs if sd.get("type") != "ppv")
        sd = show_def(self.show_defs, show_id)
        if sd is None:
            return False, "SHOW NOT FOUND"
        if sd.get("type") != "ppv" and weekly_count <= 1:
            self.last_banner = "UNIVERSE MUST HAVE AT LEAST ONE WEEKLY SHOW"
            return False, self.last_banner
        self.show_defs = [x for x in self.show_defs if x.get("id") != show_id]
        # Clean out any future scheduled cards for the deleted show
        self.scheduled_cards = {k: v for k, v in self.scheduled_cards.items() if v.get("show_id") != show_id}
        evs = events_for_week(self.show_defs, self.season_week)
        self.week_event_idx = max(0, min(max(0, len(evs) - 1), self.week_event_idx))
        if self.show.get("show_id") == show_id and not any(m.get("completed") for m in self.show.get("matches", [])):
            self._new_show_for_week()
            self.auto_book_card(save=False)
        self.last_banner = f"DELETED SHOW: {sd['name']}"
        if save:
            self.save()
        return True, self.last_banner

    def _sync_current_show_meta(self) -> None:
        """Keep the current unstarted show aligned with edits to its ShowDef."""
        sid = str(self.show.get("show_id", ""))
        sd = show_def(self.show_defs, sid)
        if sd is not None and not any(m.get("completed") for m in self.show.get("matches", [])):
            self.show["name"] = str(sd["name"])
            self.show["arena"] = str(sd["arena"]) if sd.get("arena") in RING_THEMES else "CLASSIC WWF"
            self.show["is_ppv"] = sd.get("type") == "ppv"
            self.show["brands"] = list(sd.get("brands", self.brand_ids()[:1]))
            self.show["weekday"] = int(sd.get("weekday", 0))
            self.show["match_slots"] = int(sd.get("match_slots", 5))
            self.relabel_slots()

    # ---- Step 6: Calendar, Future Pre-Booking & Sim To Date

    @property
    def is_prebooking(self) -> bool:
        return bool(self._editing_key and self._editing_key in self.scheduled_cards)

    @property
    def edit_show(self) -> dict[str, Any]:
        if self._editing_key and self._editing_key in self.scheduled_cards:
            return self.scheduled_cards[self._editing_key]
        return self.show

    def has_scheduled_card(self, year: int, week: int, show_id: str) -> bool:
        return schedule_key(year, week, show_id) in self.scheduled_cards

    def clear_scheduled_card(self, year: int, week: int, show_id: str, save: bool = True) -> bool:
        key = schedule_key(year, week, show_id)
        if key not in self.scheduled_cards:
            return False
        if self._editing_key == key:
            self._editing_key = ""
        self.scheduled_cards.pop(key, None)
        self.last_banner = "PRE-BOOKED CARD CLEARED (WILL AUTO-BOOK ON SHOW NIGHT)"
        if save:
            self.save()
        return True

    def open_prebooking(self, year: int, week: int, show_id: str, save: bool = True) -> dict[str, Any] | None:
        """Open a future show on the calendar for advance card booking (or current show if matching)."""
        cur_sid = str(self.show.get("show_id", ""))
        if int(year) == self.season_year and int(week) == self.season_week and show_id == cur_sid:
            self._editing_key = ""
            return self.show
        t_idx = event_index_of(self.show_defs, week, show_id)
        if compare_dates(year, week, t_idx, self.season_year, self.season_week, self.week_event_idx) < 0:
            self.last_banner = "THAT SHOW IS ALREADY IN THE PAST — VIEW RESULTS IN HISTORY"
            return None
        sd = show_def(self.show_defs, show_id)
        if sd is None:
            return None
        key = schedule_key(year, week, show_id)
        if key not in self.scheduled_cards:
            self.scheduled_cards[key] = self._build_show_shell(sd, int(year), int(week))
            self._editing_key = key
            self.auto_book_card(save=False)
        else:
            self._editing_key = key
        self.last_banner = f"PRE-BOOKING {week_label(week)} (Y{year}) • {sd['name']} — EDITS SAVE AUTOMATICALLY"
        if save:
            self.save()
        return self.scheduled_cards[key]

    def close_prebooking(self, save: bool = True) -> None:
        if self._editing_key:
            self._editing_key = ""
            if save:
                self.save()

    def sim_to_date(
        self,
        target_year: int,
        target_week: int,
        target_show_id: str | None = None,
        max_shows: int = 260,
    ) -> list[dict[str, Any]]:
        """Simulate every show up to (but not including) the target calendar event."""
        self.close_prebooking(save=False)
        t_idx = event_index_of(self.show_defs, target_week, target_show_id) if target_show_id else 0
        if compare_dates(self.season_year, self.season_week, self.week_event_idx, target_year, target_week, t_idx) >= 0:
            self.last_banner = "ALREADY AT OR PAST THAT DATE"
            return []
        simmed: list[dict[str, Any]] = []
        title_changes = 0
        while (
            len(simmed) < max_shows
            and compare_dates(self.season_year, self.season_week, self.week_event_idx, target_year, target_week, t_idx) < 0
        ):
            before_th = len(self.title_history)
            entry = self.finish_show(save=False)
            simmed.append(entry)
            if len(self.title_history) > before_th:
                title_changes += len(self.title_history) - before_th
        tc_s = f" • {title_changes} TITLE CHANGE(S)!" if title_changes else ""
        self.last_banner = f"SIMMED {len(simmed)} SHOW(S) TO {week_label(self.season_week)} • {self.show.get('name', '')}{tc_s}"
        self.save()
        return simmed

    def title_meta(self, belt: str) -> dict[str, Any]:
        rec = dict(TITLE_LIBRARY.get(belt, {"name": BELT_NAMES.get(belt, belt), "belt_art": belt, "kind": "singles", "tier": "midcard"}))
        rec.update(self.titles.get(belt, {}))
        rec.setdefault("brand", self.brands[0]["id"] if self.brands else "WWF")
        return rec

    def _normalise_v2(self) -> None:
        """Make brands / titles / show defs / per-wrestler brand + alignment valid (used after load / migration)."""
        if not self.brands:
            self.brands = [dict(BRAND_LIBRARY["WWF"], colour=list(BRAND_LIBRARY["WWF"]["colour"]))]
        ids = self.brand_ids()
        for b in ALL_BELTS:
            if b in self.titles or b in self.active_belts:
                rec = self.title_meta(b)
                if rec.get("brand") not in ids and rec.get("brand") != "shared":
                    rec["brand"] = ids[0]
                self.titles[b] = rec
        if not self.show_defs:
            self.show_defs = legacy_show_defs()
        for sd in self.show_defs:
            sd["brands"] = [x for x in sd.get("brands", []) if x in ids] or [ids[0]]
            sd.setdefault("match_slots", 7 if sd.get("type") == "ppv" else 5)
            if sd.get("arena") not in RING_THEMES:
                sd["arena"] = "CLASSIC WWF"
        for wid, st in self.wrestlers.items():
            if st.get("brand") not in ids:
                st["brand"] = ids[0]
            if st.get("alignment") not in ("face", "heel", "tweener"):
                st["alignment"] = default_alignment(ROSTER_BY_ID.get(wid, {}))
            st["allies"] = [a for a in st.get("allies", []) if a in _PLAYABLE and a != wid]
        evs = events_for_week(self.show_defs, self.season_week)
        self.week_event_idx = max(0, min(max(0, len(evs) - 1), int(self.week_event_idx)))

    def champion_of(self, belt: str) -> list[str]:
        return list(self.champions.get(belt, {}).get("holder", []))

    @property
    def active_belts(self) -> list[str]:
        """Championships currently in the universe (core three plus any optional titles added)."""
        return [b for b in ALL_BELTS if b in BOOKING_BELTS or b in self.enabled_titles]

    @property
    def divisions(self) -> list[str]:
        """Singles divisions currently in the universe (one per singles championship)."""
        return [b for b in self.active_belts if b != "TAG"]

    def belts_held_by(self, wid: str) -> list[str]:
        return [b for b in self.active_belts if wid in self.champion_of(b)]

    def heat(self, a: str, b: str) -> int:
        return int(self.rivalries.get(_rival_key(a, b), 0))

    def top_rivalries(self, n: int = 5) -> list[tuple[str, str, int]]:
        out = []
        for k, v in self.rivalries.items():
            a, b = k.split("|")
            out.append((a, b, int(v)))
        out.sort(key=lambda t: -t[2])
        return out[:n]

    def record_str(self, wid: str) -> str:
        w = self.wrestlers.get(wid, {})
        return f"{w.get('w', 0)}-{w.get('l', 0)}-{w.get('d', 0)}"

    def rank_label(self, wid: str) -> str:
        belts = self.belts_held_by(wid)
        if belts:
            return " / ".join(f"{BELT_SHORT.get(b, b)} CHAMP" for b in belts)
        d = self.wrestlers.get(wid, {}).get("div", "IC")
        lst = self.rankings.get(d, [])
        if wid in lst:
            return f"#{lst.index(wid) + 1} {BELT_SHORT.get(d, d)}"
        return BELT_SHORT.get(d, d)

    def booked_slot_of(self, wid: str, exclude_slot: int | None = None) -> int:
        """Index of the bout on the active card that `wid` is booked in (-1 when free)."""
        for i, m in enumerate(self.edit_show.get("matches", [])):
            if i != exclude_slot and wid in m.get("roster_ids", []):
                return i
        return -1

    def card_used_ids(self, exclude_slot: int | None = None) -> set[str]:
        used: set[str] = set()
        for i, m in enumerate(self.edit_show.get("matches", [])):
            if i != exclude_slot:
                used.update(m.get("roster_ids", []))
        return used

    @property
    def matches(self) -> list[dict[str, Any]]:
        return self.edit_show.setdefault("matches", [])

    @property
    def all_completed(self) -> bool:
        return bool(self.matches) and all(bool(m.get("completed")) for m in self.matches)

    def next_unplayed_idx(self) -> int | None:
        for i, m in enumerate(self.matches):
            if not m.get("completed"):
                return i
        return None

    def show_rating_stars(self) -> float:
        total_w, total_s = 0.0, 0.0
        n = len(self.matches)
        for i, m in enumerate(self.matches):
            if m.get("completed"):
                w = _slot_weight(i, n)
                total_w += w
                total_s += float(m.get("stars", 0.0)) * w
        if total_w <= 0.0:
            return 0.0
        return round((total_s / total_w) * 4.0) / 4.0

    # ------------------------------------------------------------------ show / card editing

    def _build_show_shell(self, sd: dict[str, Any], year: int, week: int) -> dict[str, Any]:
        arena = str(sd.get("arena", "CLASSIC WWF"))
        return {
            "show_id": str(sd.get("id", "RAW")),
            "name": str(sd.get("name", "SHOW")),
            "arena": arena if arena in RING_THEMES else "CLASSIC WWF",
            "is_ppv": sd.get("type") == "ppv",
            "brands": list(sd.get("brands") or self.brand_ids()[:1] or ["WWF"]),
            "weekday": int(sd.get("weekday", 0)),
            "match_slots": max(3, min(MAX_CARD, int(sd.get("match_slots", 7 if sd.get("type") == "ppv" else 5)))),
            "year": int(year),
            "week": int(week),
            "matches": [],
        }

    def _validate_prebooked_card(self, card_show: dict[str, Any]) -> None:
        """Keep a pre-booked future card valid when its air date arrives (e.g., title holders changed)."""
        active = set(self.active_belts)
        valid_matches = []
        for m in card_show.get("matches", []):
            if (
                not isinstance(m, dict)
                or not all(x in _PLAYABLE for x in m.get("roster_ids", []))
                or len(m.get("roster_ids", [])) != _required_fighters(str(m.get("match_mode", "SINGLES")))
            ):
                continue
            m["completed"] = False
            m["winner_side"] = -1
            m["winner_name"] = ""
            m["finish_reason"] = ""
            m["stars"] = 0.0
            m["moment"] = ""
            m["title_change"] = False
            t = str(m.get("title", ""))
            if t and t not in active:
                m["title"] = ""
            elif t:
                champ = self.champion_of(t)
                if champ and not (set(champ) <= set(m["roster_ids"])):
                    others = [w for w in m["roster_ids"] if w not in champ]
                    req = _required_fighters(m["match_mode"])
                    m["roster_ids"] = (champ + others)[:req]
            valid_matches.append(m)
        card_show["matches"] = valid_matches

    def _new_show_for_week(self) -> bool:
        """Load the current calendar event into `self.show`. Returns True if a pre-booked card was loaded."""
        ev = current_event(self.show_defs, self.season_week, self.week_event_idx)
        self.week_event_idx = int(ev.get("event_idx", 0))
        sid = str(ev["show_id"])
        key = schedule_key(self.season_year, self.season_week, sid)
        if key in self.scheduled_cards:
            card_show = self.scheduled_cards.pop(key)
            self._validate_prebooked_card(card_show)
            if card_show.get("matches"):
                self.show = card_show
                self.relabel_slots()
                return True
        sd = show_def(self.show_defs, sid)
        if sd is None:
            cal = SEASON_CALENDAR[(self.season_week - 1) % len(SEASON_CALENDAR)]
            self.show = {
                "show_id": sid,
                "name": str(cal["show"]),
                "arena": str(cal["arena"]) if cal["arena"] in RING_THEMES else "CLASSIC WWF",
                "is_ppv": bool(cal["is_ppv"]),
                "brands": list(self.brand_ids()[:1] or ["WWF"]),
                "weekday": 6 if cal["is_ppv"] else 0,
                "match_slots": 7 if cal["is_ppv"] else 5,
                "year": self.season_year,
                "week": self.season_week,
                "matches": [],
            }
            return False
        self.show = self._build_show_shell(sd, self.season_year, self.season_week)
        return False

    def _mania_week(self) -> int:
        for sd in self.show_defs:
            if sd.get("type") == "ppv" and (
                str(sd.get("id", "")).upper() == "MANIA" or "WRESTLEMANIA" in str(sd.get("name", "")).upper()
            ):
                m = max(1, min(12, int(sd.get("month", 3))))
                wom = max(1, min(4, int(sd.get("week_of_month", 4))))
                return (m - 1) * 4 + wom
        return 12

    @staticmethod
    def _is_rumble_show(sh: dict[str, Any]) -> bool:
        return str(sh.get("show_id", "")).upper() == "RUMBLE" or "ROYAL RUMBLE" in str(sh.get("name", "")).upper()

    @staticmethod
    def _is_mania_show(sh: dict[str, Any]) -> bool:
        return str(sh.get("show_id", "")).upper() == "MANIA" or "WRESTLEMANIA" in str(sh.get("name", "")).upper()

    def active_rumble_ticket(self, for_year: int | None = None) -> dict[str, Any] | None:
        rw = self.rumble_winner
        if not isinstance(rw, dict) or rw.get("cashed_in"):
            return None
        wid = str(rw.get("winner_id", ""))
        if wid not in _PLAYABLE:
            return None
        if for_year is not None and int(for_year) < int(rw.get("target_year", for_year)):
            return None
        return rw

    def _award_rumble_shot(self, winner_id: str) -> dict[str, Any]:
        """Grant the Royal Rumble winner a guaranteed World Championship shot at WrestleMania."""
        mania_wk = self._mania_week()
        cur_yr = int(self.show.get("year", self.season_year))
        cur_wk = int(self.show.get("week", self.season_week))
        # Same year's WrestleMania if won before WrestleMania week, else next year's WrestleMania
        target_yr = cur_yr if cur_wk < mania_wk else (cur_yr + 1)
        belt = "WORLD"
        if belt not in self.active_belts and self.divisions:
            belt = self.divisions[0]
        rec = {
            "winner_id": winner_id,
            "winner_name": _name(winner_id),
            "year": cur_yr,
            "week": cur_wk,
            "target_year": target_yr,
            "target_belt": belt,
            "cashed_in": False,
        }
        self.rumble_winner = rec
        # Elevate the Rumble winner to #1 contender if they're in that division (and not already champ)
        if winner_id not in self.champion_of(belt):
            lst = self.rankings.get(belt, [])
            if winner_id in lst:
                lst.remove(winner_id)
                lst.insert(0, winner_id)
        return rec

    def _blank_match(self, mode: str, ids: list[str], title: str = "") -> dict[str, Any]:
        m: dict[str, Any] = {
            "match_mode": mode,
            "roster_ids": list(ids),
            "title": title,
            "control": "SIM",
            "control_side": 0,
            "booked_winner": -1,
            "completed": False,
            "winner_side": -1,
            "winner_name": "",
            "finish_reason": "",
            "stars": 0.0,
            "moment": "",
            "title_change": False,
        }
        if mode == "ROYAL RUMBLE":
            m["rumble_entry"] = "RANDOM"
        return m

    def relabel_slots(self) -> None:
        sh = self.edit_show
        labels = _slot_labels(len(self.matches), bool(sh.get("is_ppv")))
        for i, m in enumerate(self.matches):
            m["slot_label"] = labels[i]

    def _fill_unused(self, count: int, used: set[str], prefer: list[str] | None = None) -> list[str]:
        out: list[str] = []
        for wid in list(prefer or []) + [r["id"] for r in ROSTER]:
            if len(out) >= count:
                break
            if wid in _PLAYABLE and wid not in used and wid not in out:
                out.append(wid)
        while len(out) < count:  # roster exhausted — allow repeats from other bouts, never within this bout
            for r in ROSTER:
                if r["id"] not in out:
                    out.append(r["id"])
                    break
        return out

    def auto_book_card(self, save: bool = True) -> None:
        """Book a brand-aware card from the current rankings, champions and hottest rivalries."""
        sh = self.edit_show
        yr = int(sh.get("year", self.season_year))
        wk = int(sh.get("week", self.season_week))
        sid_hash = sum((i + 1) * ord(ch) for i, ch in enumerate(str(sh.get("show_id", "RAW"))))
        rng = random.Random(self.seed + yr * 977 + wk * 31 + sid_hash * 7)
        is_ppv = bool(sh.get("is_ppv"))
        show_brands = [b for b in sh.get("brands", []) if b in self.brand_ids()] or list(self.brand_ids())
        brand_pool = [w for w in self.wrestlers if self.brand_of(w) in show_brands]
        use_brand_filter = len(brand_pool) >= 4
        allowed_set = set(brand_pool) if use_brand_filter else set(self.wrestlers.keys())
        brand_sorted = sorted(
            brand_pool if use_brand_filter else list(self.wrestlers.keys()),
            key=lambda w: (-int(self.wrestlers.get(w, {}).get("pop", 50)), _name(w)),
        )
        show_belts = [
            b for b in self.active_belts
            if self.title_meta(b).get("brand") in show_brands or self.title_meta(b).get("brand") == "shared"
        ]
        # Respect explicit match_slots on the show definition, bounded cleanly by available roster so nobody double-books
        desired_slots = max(3, min(MAX_CARD, int(sh.get("match_slots", 7 if is_ppv else 5))))
        if use_brand_filter:
            desired_slots = min(desired_slots, max(2, len(brand_pool) // 2))
        used: set[str] = set()
        card: list[dict[str, Any]] = []

        # Champions of this show's belts are held back for their own title bouts
        reserved: set[str] = {w for b in show_belts for w in self.champion_of(b)}
        is_rumble_ppv = is_ppv and self._is_rumble_show(sh)
        mania_ticket = self.active_rumble_ticket(for_year=yr) if (is_ppv and self._is_mania_show(sh)) else None
        if mania_ticket is not None:
            t_belt = str(mania_ticket.get("target_belt", "WORLD"))
            if t_belt not in self.active_belts:
                t_belt = "WORLD"
            reserved.add(str(mania_ticket["winner_id"]))
            reserved.update(self.champion_of(t_belt))

        def free(ids: list[str], allow_champs: bool = False, require_brand: bool = True) -> bool:
            if not allow_champs and set(ids) & reserved:
                return False
            if require_brand and use_brand_filter and not all(i in allowed_set for i in ids):
                return False
            return all(i in _PLAYABLE and i not in used for i in ids) and len(set(ids)) == len(ids)

        def take(ids: list[str]) -> list[str]:
            used.update(ids)
            return ids

        def title_bout(belt: str, mode: str = "SINGLES") -> dict[str, Any] | None:
            if belt not in self.active_belts:
                return None
            champ = self.champion_of(belt)
            # The reigning champion of one of this show's belts always appears to defend it
            if not free(champ, allow_champs=True, require_brand=False):
                return None
            if belt == "TAG":
                for team in self.tag_rankings:
                    if free(team, require_brand=True) and not set(team) & set(champ):
                        return self._blank_match("TAG TEAM", take(champ + list(team)), "TAG")
                if use_brand_filter:
                    pair = [w for w in brand_sorted if free([w], require_brand=True) and w not in champ][:2]
                    if len(pair) == 2:
                        return self._blank_match("TAG TEAM", take(champ + pair), "TAG")
                for team in self.tag_rankings:
                    if free(team, require_brand=False) and not set(team) & set(champ):
                        return self._blank_match("TAG TEAM", take(champ + list(team)), "TAG")
                return None
            for cid in self.rankings.get(belt, []):
                if free([cid], require_brand=True) and cid not in champ:
                    return self._blank_match(mode, take(champ + [cid]), belt)
            if use_brand_filter:
                for cid in brand_sorted:
                    if free([cid], require_brand=True) and cid not in champ:
                        return self._blank_match(mode, take(champ + [cid]), belt)
            for cid in self.rankings.get(belt, []):
                if free([cid], require_brand=False) and cid not in champ:
                    return self._blank_match(mode, take(champ + [cid]), belt)
            return None

        def rivalry_bout(mode: str) -> dict[str, Any] | None:
            for a, b, h in self.top_rivalries(18):
                if h >= 2 and free([a, b]):
                    return self._blank_match(mode, take([a, b]))
            return None

        def contender_bout(div: str, lo: int, hi: int, mode: str = "SINGLES") -> dict[str, Any] | None:
            pool = [w for w in self.rankings.get(div, [])[lo:hi] if free([w])]
            if len(pool) >= _required_fighters(mode):
                rng.shuffle(pool)
                return self._blank_match(mode, take(pool[: _required_fighters(mode)]))
            return None

        def brand_featured_bout(mode: str = "SINGLES") -> dict[str, Any] | None:
            pool = [w for w in brand_sorted if free([w])]
            req = _required_fighters(mode)
            if len(pool) >= req:
                pick = pool[: min(len(pool), max(req + 2, 6))]
                rng.shuffle(pick)
                return self._blank_match(mode, take(pick[:req]))
            return None

        def tag_bout() -> dict[str, Any] | None:
            teams = [t for t in self.tag_rankings if free(t)]
            if len(teams) >= 2:
                a, b = teams[0], teams[1]
                return self._blank_match("TAG TEAM", take(list(a) + list(b)))
            return None

        def rumble_bout() -> dict[str, Any]:
            # Pick 4 marquee non-champion entrants to headline the 25-Legend Royal Rumble card preview
            pref = [w for w in brand_sorted if free([w])]
            if len(pref) < 4:
                pref += [w for w in [r["id"] for r in ROSTER] if w not in pref and w not in used and w not in reserved]
            if len(pref) < 4:
                pref = self._fill_unused(4, used, prefer=brand_sorted)
            return self._blank_match("ROYAL RUMBLE", take(pref[:4]))

        def mania_main_event() -> dict[str, Any] | None:
            if mania_ticket is None:
                return None
            t_belt = str(mania_ticket.get("target_belt", "WORLD"))
            if t_belt not in self.active_belts:
                t_belt = "WORLD"
            champ = self.champion_of(t_belt)
            challenger = str(mania_ticket["winner_id"])
            if not champ:
                return None
            if challenger in champ:
                # Rumble winner already holds the belt -> defend against #1 contender
                alt = next((w for w in self.rankings.get(t_belt, []) if w not in champ and w not in used), None)
                if alt is None:
                    alt = next((w for w in brand_sorted if w not in champ and w not in used), ROSTER[0]["id"])
                bout = self._blank_match("SINGLES", take(champ + [alt]), t_belt)
            else:
                bout = self._blank_match("SINGLES", take(champ + [challenger]), t_belt)
            bout["rumble_payoff"] = True
            return bout

        extra = [b for b in OPTIONAL_BELTS if b in self.enabled_titles and b in show_belts]
        has_world = "WORLD" in show_belts
        has_ic = "IC" in show_belts
        has_tag = "TAG" in show_belts
        if is_ppv:
            plan: list[Any] = []
            plan.append(lambda: contender_bout("IC", 2, 10) if has_ic else brand_featured_bout("SINGLES"))
            if has_tag:
                plan.append(lambda: title_bout("TAG"))
            plan.append(lambda: rivalry_bout(rng.choice(("NO DQ", "STEEL CAGE"))) or brand_featured_bout("NO DQ"))
            plan.append(lambda: contender_bout("WORLD", 1, 9, "TRIPLE THREAT") if has_world else brand_featured_bout("TRIPLE THREAT"))
            for b in extra:
                plan.append((lambda b=b: title_bout(b, "NO DQ" if (b == "NWO" and rng.random() < 0.5) else "SINGLES")))
            if has_ic:
                plan.append(lambda: title_bout("IC", "LADDER" if rng.random() < 0.35 else "SINGLES"))
            if is_rumble_ppv:
                if has_world:
                    plan.append(lambda: title_bout("WORLD", "SINGLES"))
                plan.append(rumble_bout)
            elif mania_ticket is not None:
                plan.append(mania_main_event)
            elif has_world:
                plan.append(lambda: title_bout("WORLD", "STEEL CAGE" if rng.random() < 0.25 else "SINGLES"))
            while len(plan) < desired_slots:
                plan.insert(1, lambda: brand_featured_bout(rng.choice(("SINGLES", "NO DQ"))))
        else:
            tv_belts = [b for b in (["IC", "TAG", "WORLD"] + extra) if b in show_belts] + [""]
            belt_tv = tv_belts[(wk - 1) % len(tv_belts)]
            plan = [
                lambda: (contender_bout("IC", 1, 12) if has_ic else None) or brand_featured_bout("SINGLES"),
                lambda: tag_bout() or brand_featured_bout("SINGLES"),
            ]
            for b in extra:
                plan.append((lambda b=b: contender_bout(b, 0, 6) or brand_featured_bout("SINGLES")))
            plan.append(lambda: (title_bout(belt_tv) if belt_tv else rivalry_bout("NO DQ")) or brand_featured_bout("NO DQ"))
            plan.append(lambda: (contender_bout("WORLD", 0, 5) if has_world else None) or brand_featured_bout("SINGLES"))
            while len(plan) < desired_slots:
                plan.insert(0, lambda: brand_featured_bout("SINGLES"))
        # Trim to desired_slots while preserving the main event (end of plan)
        if len(plan) > desired_slots:
            keep_tail = min(len(plan), max(2, desired_slots))
            plan = plan[-keep_tail:]
        for idx_s, step in enumerate(plan):
            rem_after = len(plan) - 1 - idx_s
            avail_brand = len([w for w in allowed_set if w not in used])
            snap_used = set(used)
            bout = step()
            # Never let a 3/4-person bout starve remaining slots out of the host brand (keep Royal Rumble intact)
            if bout is not None and bout.get("match_mode") != "ROYAL RUMBLE" and use_brand_filter and len(bout["roster_ids"]) > 2:
                left_after = len([w for w in allowed_set if w not in used])
                if left_after < rem_after * 2 and avail_brand >= (rem_after + 1) * 2:
                    used.clear()
                    used.update(snap_used)
                    bout = brand_featured_bout("SINGLES")
            if bout is None:
                # Prefer brand roster (even champions if needed) before ever crossing brands
                cand = [w for w in brand_sorted if w not in used and w not in reserved]
                if len(cand) < 2:
                    cand = [w for w in brand_sorted if w not in used]
                if len(cand) >= 2:
                    bout = self._blank_match("SINGLES", take(cand[:2]))
                else:
                    bout = self._blank_match("SINGLES", take(self._fill_unused(2, used | reserved, prefer=brand_sorted)))
            card.append(bout)
        sh["matches"] = card
        self.relabel_slots()
        self.last_banner = f"{sh['name']} AUTO-BOOKED ({len(card)} BOUTS)!"
        if save:
            self.save()

    def _editable(self, slot_idx: int) -> dict[str, Any] | None:
        if 0 <= slot_idx < len(self.matches) and not self.matches[slot_idx].get("completed"):
            return self.matches[slot_idx]
        return None

    def add_match(self) -> int | None:
        if len(self.matches) >= MAX_CARD:
            self.last_banner = f"CARD IS FULL ({MAX_CARD} BOUTS MAX)"
            return None
        ids = self._fill_unused(2, self.card_used_ids())

        # insert before the main event so the main event stays last
        pos = max(0, len(self.matches) - 1) if self.matches else 0
        self.matches.insert(pos, self._blank_match("SINGLES", ids))
        self.relabel_slots()
        self.last_banner = "NEW BOUT ADDED TO THE CARD"
        self.save()
        return pos

    def remove_match(self, slot_idx: int) -> bool:
        if self._editable(slot_idx) is None or len(self.matches) <= 1:
            return False
        self.matches.pop(slot_idx)
        self.relabel_slots()
        self.last_banner = "BOUT REMOVED FROM THE CARD"
        self.save()
        return True

    def cycle_mode(self, slot_idx: int, delta: int = 1) -> None:
        m = self._editable(slot_idx)
        if m is None:
            return
        cur = BOOKING_MODES.index(m["match_mode"]) if m["match_mode"] in BOOKING_MODES else 0
        mode = BOOKING_MODES[(cur + delta) % len(BOOKING_MODES)]
        req = _required_fighters(mode)
        ids = list(m["roster_ids"])[:req]
        if len(ids) < req:
            ids += self._fill_unused(req - len(ids), self.card_used_ids() | set(ids))
        m["match_mode"] = mode
        m["roster_ids"] = ids

        # keep the title stake consistent with the new format
        if mode == "ROYAL RUMBLE":
            m["title"] = ""
            m.setdefault("rumble_entry", "RANDOM")
        elif m.get("title") == "TAG" and mode != "TAG TEAM":
            m["title"] = ""
        elif m.get("title") and m.get("title") != "TAG" and mode == "TAG TEAM":
            m["title"] = ""
        if m.get("control") == "2P VS" and mode in ("TRIPLE THREAT", "FATAL 4-WAY", "ROYAL RUMBLE"):
            m["control"] = "PLAY"
        m["control_side"] = min(int(m.get("control_side", 0)), len(match_sides(mode, ids)) - 1)
        m["booked_winner"] = -1
        self.save()

    def cycle_fighter(self, slot_idx: int, pos: int, delta: int = 1) -> None:
        m = self._editable(slot_idx)
        if m is None:
            return
        ids = list(m["roster_ids"])
        if not (0 <= pos < len(ids)):
            return
        if m.get("title") and ids[pos] in self.champion_of(str(m["title"])):
            self.last_banner = "CHAMPION LOCKED IN — REMOVE THE TITLE STAKE [T] TO SWAP"
            return
        blocked = self.card_used_ids(exclude_slot=slot_idx) | set(ids)
        all_ids = [r["id"] for r in ROSTER]
        cur_i = all_ids.index(ids[pos]) if ids[pos] in all_ids else 0
        for step in range(1, len(all_ids) + 1):
            cand = all_ids[(cur_i + delta * step) % len(all_ids)]
            if cand not in blocked:
                ids[pos] = cand
                break
        m["roster_ids"] = ids
        m["booked_winner"] = -1
        self.save()

    def set_fighter(self, slot_idx: int, pos: int, wid: str) -> bool:
        """Book `wid` into position `pos` of a bout. Swaps positions if they're already in this bout.

        Refuses (with a banner explaining why) when the bout is done, the spot holds a locked-in
        champion, or the wrestler is already booked in another bout on this card.
        """
        m = self._editable(slot_idx)
        if m is None:
            self.last_banner = "THAT BOUT IS ALREADY IN THE BOOKS"
            return False
        ids = list(m["roster_ids"])
        if not (0 <= pos < len(ids)) or wid not in _PLAYABLE or ids[pos] == wid:
            return False
        champ = self.champion_of(str(m["title"])) if m.get("title") else []
        if ids[pos] in champ or wid in champ:
            self.last_banner = "CHAMPION LOCKED IN — REMOVE THE TITLE STAKE [T] TO CHANGE THIS SPOT"
            return False
        other = self.booked_slot_of(wid, exclude_slot=slot_idx)
        if other >= 0:
            self.last_banner = f"{_name(wid)} IS ALREADY BOOKED IN BOUT #{other + 1} ({self.matches[other].get('slot_label', '')})"
            return False
        if wid in ids:
            j = ids.index(wid)
            ids[pos], ids[j] = ids[j], ids[pos]
        else:
            ids[pos] = wid
        m["roster_ids"] = ids
        m["booked_winner"] = -1
        self.last_banner = f"{_name(wid)} BOOKED IN {m.get('slot_label', 'THE BOUT')}"
        self.save()
        return True

    def cycle_title(self, slot_idx: int) -> None:
        m = self._editable(slot_idx)
        if m is None:
            return
        if m["match_mode"] == "ROYAL RUMBLE":
            cur_e = str(m.get("rumble_entry", "RANDOM"))
            idx_e = RUMBLE_ENTRY_CHOICES.index(cur_e) if cur_e in RUMBLE_ENTRY_CHOICES else 0
            m["rumble_entry"] = RUMBLE_ENTRY_CHOICES[(idx_e + 1) % len(RUMBLE_ENTRY_CHOICES)]
            self.last_banner = f"ROYAL RUMBLE PLAYER ENTRY SLOT: {m['rumble_entry']}  •  WINNER HEADLINES WRESTLEMANIA!"
            self.save()
            return
        valid = ["", "TAG"] if m["match_mode"] == "TAG TEAM" else [""] + self.divisions
        cur = str(m.get("title", ""))
        order = valid[valid.index(cur) + 1:] + valid[: valid.index(cur) + 1] if cur in valid else valid
        others = {str(x.get("title")) for i, x in enumerate(self.matches) if i != slot_idx and x.get("title")}
        for nxt in order:
            if nxt == cur:
                continue
            if nxt and nxt in others:
                continue
            if not nxt:
                m["title"] = ""
                self.last_banner = "NON-TITLE BOUT"
                self.save()
                return
            champ = self.champion_of(nxt)
            clash = [c for c in champ if c in self.card_used_ids(exclude_slot=slot_idx)]
            if clash:
                self.last_banner = f"{_name(clash[0])} IS ALREADY BOOKED ELSEWHERE ON THIS CARD"
                continue
            ids = list(m["roster_ids"])
            if not set(champ) <= set(ids):
                others_ids = [i for i in ids if i not in champ]
                ids = champ + others_ids
                need = _required_fighters(m["match_mode"]) - len(ids)
                if need > 0:
                    ids += self._fill_unused(need, self.card_used_ids(exclude_slot=slot_idx) | set(ids))
                ids = ids[: _required_fighters(m["match_mode"])]
            m["roster_ids"] = ids
            m["title"] = nxt
            m["booked_winner"] = -1
            self.last_banner = f"{BELT_NAMES[nxt]} TITLE ON THE LINE!"
            self.save()
            return
        self.save()

    def cycle_control(self, slot_idx: int) -> None:
        m = self._editable(slot_idx)
        if m is None:
            return
        sides = match_sides(m["match_mode"], m["roster_ids"])
        cur = str(m.get("control", "SIM"))
        if cur == "SIM":
            m["control"], m["control_side"] = "PLAY", 0
        elif cur == "PLAY" and int(m.get("control_side", 0)) < len(sides) - 1:
            m["control_side"] = int(m.get("control_side", 0)) + 1
        elif cur == "PLAY" and len(sides) == 2 and m["match_mode"] != "ROYAL RUMBLE":
            m["control"], m["control_side"] = "2P VS", 0
        else:
            m["control"], m["control_side"] = "SIM", 0
        self.save()

    def cycle_booked_winner(self, slot_idx: int) -> None:
        m = self._editable(slot_idx)
        if m is None:
            return
        n = len(match_sides(m["match_mode"], m["roster_ids"]))
        bw = int(m.get("booked_winner", -1)) + 1
        m["booked_winner"] = -1 if bw >= n else bw
        self.save()

    def control_label(self, m: dict[str, Any]) -> str:
        ctl = str(m.get("control", "SIM"))
        sides = match_sides(m["match_mode"], m["roster_ids"])
        is_rumble = m.get("match_mode") == "ROYAL RUMBLE"
        if ctl == "PLAY":
            cs = max(0, min(len(sides) - 1, int(m.get("control_side", 0))))
            if is_rumble:
                return f"YOU PLAY: {side_label(sides[cs])}  •  ENTRY: {m.get('rumble_entry', 'RANDOM')} [T]  ({BOOKING_RUMBLE_SIZE}-MAN RUMBLE)"
            return f"YOU PLAY: {side_label(sides[cs])}"
        if ctl == "2P VS":
            return "2-PLAYER VERSUS"
        bw = int(m.get("booked_winner", -1))
        if 0 <= bw < len(sides):
            return f"SIM • BOOKED WINNER: {side_label(sides[bw])}"
        if is_rumble:
            return f"SIM {BOOKING_RUMBLE_SIZE}-LEGEND ROYAL RUMBLE • WINNER GETS WRESTLEMANIA TITLE SHOT!"
        return "SIM • LET THEM FIGHT"

    def cycle_arena(self, delta: int = 1) -> None:
        sh = self.edit_show
        cur = RING_THEMES.index(sh.get("arena", "CLASSIC WWF")) if sh.get("arena") in RING_THEMES else 0
        sh["arena"] = RING_THEMES[(cur + delta) % len(RING_THEMES)]
        self.save()

    def toggle_ppv(self) -> None:
        sh = self.edit_show
        if any(m.get("completed") for m in self.matches):
            self.last_banner = "SHOW ALREADY UNDERWAY — CAN'T CHANGE THE BROADCAST TYPE"
            return
        sh["is_ppv"] = not bool(sh.get("is_ppv"))
        nm = str(sh.get("name", "SHOW"))
        if sh["is_ppv"] and "PPV" not in nm:
            sh["name"] = f"{nm} PPV SPECIAL"
        elif not sh["is_ppv"]:
            sh["name"] = nm.replace(" PPV SPECIAL", "")
        self.relabel_slots()
        self.last_banner = "BROADCAST: PAY-PER-VIEW" if sh["is_ppv"] else "BROADCAST: WEEKLY TV"
        self.save()

    def cycle_difficulty(self) -> str:
        cur = DIFFICULTIES.index(self.ai_difficulty) if self.ai_difficulty in DIFFICULTIES else 1
        self.ai_difficulty = DIFFICULTIES[(cur + 1) % len(DIFFICULTIES)]
        self.save()
        return self.ai_difficulty

    # ------------------------------------------------------------------ running bouts

    def build_match_cfg(self, slot_idx: int) -> dict[str, Any] | None:
        """Config for playing this bout live (None when pre-booking, SIM, or already done)."""
        if self.is_prebooking:
            self.last_banner = "PRE-BOOKING FUTURE SHOW — SIM TO DATE ON CALENDAR TO PLAY IT"
            return None
        if not (0 <= slot_idx < len(self.matches)):
            return None
        m = self.matches[slot_idx]
        ctl = str(m.get("control", "SIM"))
        if ctl == "SIM":
            return None
        sides = match_sides(m["match_mode"], m["roster_ids"])
        cs = max(0, min(len(sides) - 1, int(m.get("control_side", 0)))) if ctl == "PLAY" else 0
        ordered = sides[cs] + [w for i, s in enumerate(sides) if i != cs for w in s]
        is_tag = m["match_mode"] == "TAG TEAM"
        is_rumble = m["match_mode"] == "ROYAL RUMBLE"
        two_p = ctl == "2P VS" and len(sides) == 2 and not is_rumble
        title = str(m.get("title", ""))
        cfg: dict[str, Any] = {
            "roster_ids": [ordered[0]] if is_rumble else ordered,
            "p2_is_human": two_p,
            "tag_control_mode": ("2P_VS" if two_p else "1P_CPU") if is_tag else ("2P_LOCAL" if two_p else "1P_CPU"),
            "match_mode": m["match_mode"],
            "ring_theme": self.show.get("arena", "CLASSIC WWF"),
            "grapple_mode": self.grapple_mode,
            "ai_difficulty": self.ai_difficulty,
            "booking_meta": {
                "slot_idx": slot_idx,
                "slot_label": m.get("slot_label", "BOUT"),
                "show_id": self.show.get("show_id", ""),
                "show_name": self.show.get("name", "SHOW"),
                "brand": self.show.get("name", "SHOW"),
                "year": int(self.show.get("year", self.season_year)),
                "week": int(self.show.get("week", self.season_week)),
                "is_title": bool(title),
                "belt_kind": title,
                "is_ppv": bool(self.show.get("is_ppv")),
                "is_rumble": is_rumble,
                "is_rumble_payoff": bool(m.get("rumble_payoff")),
            },
        }
        if is_rumble:
            cfg["rumble_entry"] = str(m.get("rumble_entry", "RANDOM"))
            cfg["rumble_interval"] = "20s FAST"
            cfg["rumble_size"] = coerce_rumble_size(BOOKING_RUMBLE_SIZE)   # capped by the active roster
        return cfg

    def _strength(self, wid: str) -> float:
        e = ROSTER_BY_ID.get(wid, ROSTER[0])
        w = self.wrestlers.get(wid, {})
        return (
            float(e.get("power", 1.0)) * 0.55
            + float(e.get("speed", 1.0)) * 0.45
            + int(w.get("pop", 50)) * 0.0035
            + int(w.get("mom", 0)) * 0.012
        )

    def sim_match(self, slot_idx: int, save: bool = True) -> dict[str, Any]:
        """CPU-simulate a bout (honoring any booked winner) and commit the result to the universe."""
        if self.is_prebooking:
            self.last_banner = "PRE-BOOKING FUTURE SHOW — SIM TO DATE ON CALENDAR TO RUN IT"
            return {}
        m = self._editable(slot_idx)
        if m is None:
            return {}
        sid_hash = sum((i + 1) * ord(ch) for i, ch in enumerate(str(self.show.get("show_id", "RAW"))))
        rng = random.Random(self.seed + self.season_year * 7919 + self.season_week * 131 + sid_hash * 17 + slot_idx * 41)
        if m["match_mode"] == "ROYAL RUMBLE":
            world_champs = set(self.champion_of("WORLD"))
            field = [r["id"] for r in ROSTER if r["id"] not in world_champs] or [r["id"] for r in ROSTER]
            if len(field) > BOOKING_RUMBLE_SIZE:      # Royal Rumbles are 10 / 20 / 30-man only
                field = rng.sample(field, BOOKING_RUMBLE_SIZE)
            f_scores = [(w, self._strength(w) + rng.uniform(-0.28, 0.32)) for w in field]
            f_scores.sort(key=lambda t: -t[1])
            bw = int(m.get("booked_winner", -1))
            sides_r = match_sides(m["match_mode"], m["roster_ids"])
            if 0 <= bw < len(sides_r):
                pinner = sides_r[bw][0]
            else:
                pinner = f_scores[0][0]
            runner_up = next((w for w, _ in f_scores if w != pinner), field[-1])
            stars = round(max(3.25, min(5.0, 3.85 + rng.uniform(-0.25, 0.90))) * 4.0) / 4.0
            moment = f"{_name(pinner)} LAST ELIMINATES {_name(runner_up)} TO WIN THE ROYAL RUMBLE!!"
            return self.record_result(slot_idx, pinner, "elimination", stars, moment, save=save)
        sides = match_sides(m["match_mode"], m["roster_ids"])
        champ = set(self.champion_of(str(m.get("title", "")))) if m.get("title") else set()
        scores = []
        for s in sides:
            base = sum(self._strength(w) for w in s) / max(1, len(s))
            if champ and set(s) & champ:
                base += 0.03
            scores.append(base + rng.uniform(-0.22, 0.22))
        bw = int(m.get("booked_winner", -1))
        win_idx = bw if 0 <= bw < len(sides) else max(range(len(sides)), key=lambda i: scores[i])
        winner = sides[win_idx]
        pinner = rng.choice(winner)
        we = ROSTER_BY_ID.get(pinner, ROSTER[0])
        mode = m["match_mode"]
        if mode == "LADDER":
            finish = "ladder"
        elif mode == "STEEL CAGE" and rng.random() < 0.35:
            finish = "escape"
        elif we.get("finisher_type") == "submission" and rng.random() < 0.58:
            finish = "submission"
        else:
            finish = "pinfall"
        ordered = sorted(scores, reverse=True)
        closeness = max(0.0, 1.0 - abs(ordered[0] - ordered[1]) * 3.0) if len(ordered) >= 2 else 0.5
        all_ids = [w for s in sides for w in s]
        avg_pop = sum(int(self.wrestlers.get(w, {}).get("pop", 50)) for w in all_ids) / max(1, len(all_ids))
        heat = max((self.heat(a, b) for i, sa in enumerate(sides) for sb in sides[i + 1:] for a in sa for b in sb), default=0)
        is_main = slot_idx == len(self.matches) - 1
        raw = (
            2.10
            + closeness * 1.10
            + (avg_pop - 50) * 0.018
            + min(0.60, heat * 0.08)
            + (0.30 if m.get("title") else 0.0)
            + (0.35 if (is_main and self.show.get("is_ppv")) else 0.0)
            + (0.15 if mode in ("STEEL CAGE", "LADDER", "NO DQ") else 0.0)
            + rng.uniform(-0.30, 0.50)
        )
        stars = round(max(1.0, min(5.0, raw)) * 4.0) / 4.0
        moment = f"{we['name']} HITS THE {we['finisher']} FOR THE WIN!"
        return self.record_result(slot_idx, pinner, finish, stars, moment, save=save)

    def record_result(
        self,
        slot_idx: int,
        winner_id: str,
        finish_reason: str,
        stars: float,
        moment: str = "",
        meta: dict[str, Any] | None = None,
        save: bool = True,
    ) -> dict[str, Any]:
        """Commit a bout result (live or simulated). Stale results from earlier shows are ignored."""
        if meta is not None and (
            int(meta.get("year", -1)) != int(self.show.get("year", -2))
            or int(meta.get("week", -1)) != int(self.show.get("week", -2))
            or (meta.get("show_id") and str(meta.get("show_id")) != str(self.show.get("show_id", "")))
        ):
            return {"ignored_stale": True}
        m = self._editable(slot_idx)
        if m is None:
            return {"ignored_stale": True}
        sides = match_sides(m["match_mode"], m["roster_ids"])
        if m["match_mode"] == "ROYAL RUMBLE":
            m["completed"] = True
            m["finish_reason"] = str(finish_reason or "elimination")
            m["stars"] = round(float(stars), 2)
            m["moment"] = str(moment or "")
            m["title_change"] = False
            if winner_id not in _PLAYABLE:
                m["winner_side"] = -1
                m["winner_name"] = "DRAW"
                self.last_banner = f"ROYAL RUMBLE: NO CONTEST ({m['stars']:.2f}/5)"
                if save:
                    self.save()
                return m
            win_idx = next((i for i, s in enumerate(sides) if winner_id in s), 0)
            m["winner_side"] = win_idx
            m["winner_id"] = winner_id
            m["winner_name"] = _name(winner_id)
            st_w = self.wrestlers.get(winner_id)
            if st_w is not None:
                st_w["w"] += 1
                st_w["mom"] = min(10, int(st_w["mom"]) + 4)
                st_w["pop"] = min(100, int(st_w["pop"]) + 10)
            for fid in m["roster_ids"]:
                if fid != winner_id and fid in self.wrestlers:
                    self.wrestlers[fid]["l"] += 1
            ticket = self._award_rumble_shot(winner_id)
            belt_nm = BELT_NAMES.get(ticket["target_belt"], ticket["target_belt"])
            self.last_banner = (
                f"{_name(winner_id)} WINS THE ROYAL RUMBLE!!  GOING TO WRESTLEMANIA (Y{ticket['target_year']}) FOR THE {belt_nm} TITLE!!"
            )
            if save:
                self.save()
            return m
        win_idx = next((i for i, s in enumerate(sides) if winner_id in s), -1)
        m["completed"] = True
        m["winner_side"] = win_idx
        m["finish_reason"] = str(finish_reason or "")
        m["stars"] = round(float(stars), 2)
        m["moment"] = str(moment or "")
        title = str(m.get("title", ""))
        if win_idx < 0:
            m["winner_name"] = "DRAW"
            for w in (x for s in sides for x in s):
                if w in self.wrestlers:
                    self.wrestlers[w]["d"] += 1
            if title:
                self.champions[title]["defenses"] = int(self.champions[title].get("defenses", 0)) + 1
            self.last_banner = f"{m['slot_label']}: DRAW! ({m['stars']:.2f}/5)"
            self.save()
            return m
        winners = sides[win_idx]
        losers = [s for i, s in enumerate(sides) if i != win_idx]
        m["winner_name"] = side_label(winners)
        star_bonus = (float(stars) - 2.75) * 1.6
        for w in winners:
            st = self.wrestlers.get(w)
            if st is None:
                continue
            st["w"] += 1
            st["mom"] = min(10, int(st["mom"]) + 2)
            st["pop"] = max(5, min(100, int(round(st["pop"] + 2 + star_bonus))))
        for s in losers:
            for w in s:
                st = self.wrestlers.get(w)
                if st is None:
                    continue
                st["l"] += 1
                st["mom"] = max(-10, int(st["mom"]) - 2)
                st["pop"] = max(5, min(100, int(round(st["pop"] - 1 + max(0.0, star_bonus) * 0.5))))

        # Rivalry heat between opposing sides
        for i, sa in enumerate(sides):
            for sb in sides[i + 1:]:
                for a in sa:
                    for b in sb:
                        gain = 1 + (1 if (title or float(stars) >= 4.0) else 0)
                        self.rivalries[_rival_key(a, b)] = self.heat(a, b) + gain

        # Rankings: a winner leapfrogs any higher-ranked loser in the same division
        if m["match_mode"] == "TAG TEAM":
            self._tag_leapfrog(winners, losers[0])
        else:
            for w in winners:
                for s in losers:
                    for loser in s:
                        self._leapfrog(w, loser)

        # Titles & WrestleMania Royal Rumble title shot payoff
        m["title_change"] = False
        if title:
            champ = self.champion_of(title)
            if set(champ) <= set(winners):
                self.champions[title]["defenses"] = int(self.champions[title].get("defenses", 0)) + 1
                self.last_banner = f"AND STILL!! {side_label(winners)} RETAINS THE {BELT_NAMES[title]} TITLE!"
            else:
                self._crown(title, list(winners), how=f"DEFEATED {side_label(champ)}")
                m["title_change"] = True
                self.last_banner = f"AND NEW!! {side_label(winners)} WINS THE {BELT_NAMES[title]} TITLE!!"
            if m.get("rumble_payoff") and isinstance(self.rumble_winner, dict) and not self.rumble_winner.get("cashed_in"):
                self.rumble_winner["cashed_in"] = True
                rw_id = str(self.rumble_winner.get("winner_id", ""))
                if rw_id in winners and m["title_change"]:
                    self.last_banner = f"WRESTLEMANIA MOMENT!! {_name(rw_id)} CASHES IN THEIR ROYAL RUMBLE VICTORY FOR THE {BELT_NAMES[title]} TITLE!!"
        else:
            self.last_banner = f"{m['slot_label']}: {m['winner_name']} WINS ({m['stars']:.2f}/5)!"
        if self.all_completed:
            sr = self.show_rating_stars()
            self.last_banner = f"{self.show['name']} IS IN THE BOOKS!  {sr:.2f}/5 — {show_grade(sr, bool(self.show.get('is_ppv')))}  •  [N] NEXT WEEK"
        if save:
            self.save()
        return m

    def _leapfrog(self, winner: str, loser: str) -> None:
        d = self.wrestlers.get(winner, {}).get("div")
        if not d or self.wrestlers.get(loser, {}).get("div") != d:
            return
        lst = self.rankings.get(d, [])
        if winner not in lst:
            return
        if loser in self.champion_of(d):
            # beating the champion (non-title) makes you the #1 contender
            lst.remove(winner)
            lst.insert(0, winner)
            return
        if loser in lst and lst.index(winner) > lst.index(loser):
            lst.remove(winner)
            lst.insert(lst.index(loser), winner)

    def _tag_leapfrog(self, winners: list[str], losers: list[str]) -> None:
        keys = [_team_key(t) for t in self.tag_rankings]
        wk, lk = _team_key(winners), _team_key(losers)
        if wk == _team_key(self.champion_of("TAG")):
            return
        if wk not in keys:
            # a new team forms: drop members from old teams, enter at the bottom
            self.tag_rankings = [t for t in self.tag_rankings if not set(t) & set(winners)]
            self.tag_rankings.append(list(winners))
            keys = [_team_key(t) for t in self.tag_rankings]
            lk_present = lk in keys
        else:
            lk_present = lk in keys
        wi = keys.index(wk)
        if lk == _team_key(self.champion_of("TAG")):
            team = self.tag_rankings.pop(wi)
            self.tag_rankings.insert(0, team)
        elif lk_present and wi > keys.index(lk):
            team = self.tag_rankings.pop(wi)
            self.tag_rankings.insert(keys.index(lk), team)

    def _crown(self, belt: str, holder: list[str], how: str = "") -> None:
        """Make `holder` champion of `belt`, sending the old champion(s) back into the rankings."""
        old = self.champion_of(belt)
        self.champions[belt] = {
            "holder": list(holder),
            "since_year": int(self.show.get("year", self.season_year)),
            "since_week": int(self.show.get("week", self.season_week)),
            "defenses": 0,
        }
        if belt == "TAG":
            self.tag_rankings = [t for t in self.tag_rankings if not set(t) & set(holder)]
            if old and not set(old) & set(holder):
                self.tag_rankings = [t for t in self.tag_rankings if not set(t) & set(old)]
                self.tag_rankings.insert(0, list(old))
        else:
            lst = self.rankings.setdefault(belt, [])
            for h in holder:
                if h in lst:
                    lst.remove(h)
                # A singles champion belongs to that belt's division (unless they still hold another singles belt)
                st_h = self.wrestlers.get(h)
                if st_h is not None and st_h.get("div") != belt:
                    other_singles = [b for b in self.divisions if b != belt and h in self.champion_of(b)]
                    if not other_singles:
                        old_div = str(st_h.get("div", ""))
                        if h in self.rankings.get(old_div, []):
                            self.rankings[old_div].remove(h)
                        st_h["div"] = belt
            for o in old:
                if o not in holder and self.wrestlers.get(o, {}).get("div") == belt and o not in lst:
                    lst.insert(0, o)
        for h in holder:
            if h in self.wrestlers:
                self.wrestlers[h]["pop"] = min(100, int(self.wrestlers[h]["pop"]) + 6)
        self.title_history.append({
            "belt": belt,
            "holder": list(holder),
            "names": side_label(holder),
            "year": int(self.show.get("year", self.season_year)),
            "week": int(self.show.get("week", self.season_week)),
            "show": str(self.show.get("name", "")),
            "how": how,
        })
        self.title_history = self.title_history[-TITLE_HISTORY_KEEP:]

    def sim_remaining(self, save: bool = True) -> int:
        if self.is_prebooking:
            return 0
        n = 0
        for i, m in enumerate(self.matches):
            if not m.get("completed"):
                self.sim_match(i, save=False)
                n += 1
        if n and save:
            self.save()
        return n

    @staticmethod
    def _result_line(m: dict[str, Any]) -> str:
        if m.get("match_mode") == "ROYAL RUMBLE":
            wn = m.get("winner_name") or "DRAW"
            return f"ROYAL RUMBLE: {wn} WINS (WRESTLEMANIA TITLE SHOT!)"
        sides = match_sides(m["match_mode"], m["roster_ids"])
        ws = int(m.get("winner_side", -1))
        if ws < 0:
            return " vs ".join(side_label(s) for s in sides) + " — DRAW"
        losers = " / ".join(side_label(s) for i, s in enumerate(sides) if i != ws)
        tail = " (NEW CHAMPION!)" if m.get("title_change") else (f" ({m['title']} TITLE)" if m.get("title") else "")
        return f"{side_label(sides[ws])} def. {losers}{tail}"

    def finish_show(self, save: bool = True) -> dict[str, Any]:
        """Sim anything left, archive the show, update prestige, advance to the next scheduled show."""
        self.close_prebooking(save=False)
        self.sim_remaining(save=False)
        sr = self.show_rating_stars()
        is_ppv = bool(self.show.get("is_ppv"))
        all_ids = [w for m in self.matches for w in m.get("roster_ids", [])]
        star_power = sum(int(self.wrestlers.get(w, {}).get("pop", 50)) for w in all_ids) / max(1, len(all_ids))
        if is_ppv:
            audience = int(round((120_000 + star_power * 3_800 + sr * 42_000) * (0.6 + self.prestige / 100.0)))
            aud_s = f"{audience:,} BUYS"
        else:
            tv = (1.2 + star_power * 0.035 + sr * 0.55) * (0.7 + self.prestige / 160.0)
            aud_s = f"{tv:.1f} TV RATING"
        self.prestige = max(0, min(100, self.prestige + int(round((sr - 3.0) * (4 if is_ppv else 2)))))
        main = self.matches[-1] if self.matches else {}
        entry = {
            "year": int(self.show.get("year", self.season_year)),
            "week": int(self.show.get("week", self.season_week)),
            "weekday": int(self.show.get("weekday", 0)),
            "show_id": str(self.show.get("show_id", "")),
            "brands": list(self.show.get("brands", [])),
            "name": str(self.show.get("name", "")),
            "arena": str(self.show.get("arena", "")),
            "is_ppv": is_ppv,
            "rating": sr,
            "audience": aud_s,
            "main_event": f"{main.get('winner_name', '?')} WON ({str(main.get('match_mode', '')).title()})" if main else "",
            "results": [self._result_line(m) for m in self.matches],
        }
        self.history.append(entry)
        self.history = self.history[-HISTORY_KEEP:]

        # Advance to the next show on the 48-week multi-show calendar
        prev_week = self.season_week
        self.season_year, self.season_week, self.week_event_idx = next_event_cursor(
            self.show_defs, self.season_year, self.season_week, self.week_event_idx, season_weeks=self.season_weeks
        )
        if self.season_week != prev_week:
            for st in self.wrestlers.values():
                mom = int(st.get("mom", 0))
                st["mom"] = mom - 1 if mom > 0 else (mom + 1 if mom < 0 else 0)
            if self.season_week % 4 == 1:  # rivalries cool off a little every month
                self.rivalries = {k: v - 1 for k, v in self.rivalries.items() if v > 1}
            for d in self.divisions:
                lst = self.rankings.get(d, [])
                head, tail = lst[:5], lst[5:]
                tail.sort(key=lambda w: -int(self.wrestlers.get(w, {}).get("pop", 0)))
                self.rankings[d] = head + tail
        loaded_prebooked = self._new_show_for_week()
        if not loaded_prebooked:
            self.auto_book_card(save=False)
        pre_tag = " (PRE-BOOKED CARD LOADED!)" if loaded_prebooked else ""
        self.last_banner = f"{entry['name']}: {sr:.2f}/5 • {aud_s}  —  NOW BOOKING {self.show['name']}{pre_tag}"
        if save:
            self.save()
        return entry

    # ------------------------------------------------------------------ universe control (rankings desk)

    def move_in_rankings(self, div: str, wid: str, delta: int) -> None:
        if div == "TAG":
            keys = [_team_key(t) for t in self.tag_rankings]
            team = next((t for t in self.tag_rankings if wid in t), None)
            if team is None:
                return
            i = keys.index(_team_key(team))
            j = max(0, min(len(self.tag_rankings) - 1, i + delta))
            self.tag_rankings.insert(j, self.tag_rankings.pop(i))
        else:
            lst = self.rankings.get(div, [])
            if wid not in lst:
                return
            i = lst.index(wid)
            j = max(0, min(len(lst) - 1, i + delta))
            lst.insert(j, lst.pop(i))
        self.save()

    def switch_division(self, wid: str) -> str:
        st = self.wrestlers.get(wid)
        if st is None:
            return ""
        old = str(st["div"])
        divs = self.divisions
        new = divs[(divs.index(old) + 1) % len(divs)] if old in divs else "IC"
        if new == old:
            return old
        if wid in self.rankings.get(old, []):
            self.rankings[old].remove(wid)
        st["div"] = new
        if wid not in self.champion_of(new) and wid not in self.rankings.setdefault(new, []):
            self.rankings[new].append(wid)
        self.last_banner = f"{_name(wid)} MOVES TO THE {BELT_NAMES[new]} DIVISION"
        self.save()
        return new

    def award_title(self, belt: str, wid: str) -> bool:
        """Booker's decree: hand a belt to `wid` (for TAG, to wid's ranked team)."""
        if belt == "TAG":
            team = next((list(t) for t in self.tag_rankings if wid in t), None)
            if team is None:
                partner = DEFAULT_TAG_PARTNERS.get(wid, "")
                if partner not in _PLAYABLE or partner == wid:
                    return False
                team = [wid, partner]
            holder = team
        else:
            holder = [wid]
        if _team_key(holder) == _team_key(self.champion_of(belt)):
            return False
        self._crown(belt, holder, how="AWARDED BY THE BOOKER")
        self.last_banner = f"BY ORDER OF THE BOOKER: {side_label(holder)} IS {BELT_NAMES[belt]} CHAMPION!"
        self.save()
        return True

    def enable_title(self, belt: str, save: bool = True) -> bool:
        """Add an optional championship (WCW / NWO) with its own division and an inaugural champion."""
        if belt not in OPTIONAL_BELTS or belt in self.enabled_titles:
            return False
        champs_all = {w for b in self.active_belts for w in self.champion_of(b)}
        members = [
            w for w in OPTIONAL_TITLE_SEEDS[belt]
            if w in self.wrestlers and w not in champs_all and self.wrestlers[w].get("div") in BOOKING_DIVISIONS
        ][:6]
        if len(members) < 3:  # top up from the bottom of the deeper core division
            for d in sorted(BOOKING_DIVISIONS, key=lambda k: -len(self.rankings.get(k, []))):
                for w in reversed(self.rankings.get(d, [])):
                    if len(members) >= 3:
                        break
                    if w not in members and w not in champs_all:
                        members.append(w)
        if len(members) < 2:
            self.last_banner = f"NOT ENOUGH FREE WRESTLERS TO CREATE THE {BELT_NAMES[belt]} TITLE"
            return False
        for w in members:
            old = str(self.wrestlers[w].get("div", ""))
            if w in self.rankings.get(old, []):
                self.rankings[old].remove(w)
            self.wrestlers[w]["div"] = belt
        champ = members[0]  # seed lists lead with the belt's iconic first champion (Sting / Scott Hall)
        contenders = sorted(members[1:], key=lambda w: -int(self.wrestlers[w].get("pop", 0)))
        self.enabled_titles.append(belt)
        self.rankings[belt] = contenders
        yr = int(self.show.get("year", self.season_year)) if self.show else self.season_year
        wk = int(self.show.get("week", self.season_week)) if self.show else self.season_week
        self.champions[belt] = {"holder": [champ], "since_year": yr, "since_week": wk, "defenses": 0}
        self.wrestlers[champ]["pop"] = min(100, int(self.wrestlers[champ]["pop"]) + 6)
        self.title_history.append({
            "belt": belt, "holder": [champ], "names": _name(champ), "year": yr, "week": wk,
            "show": str(self.show.get("name", "UNIVERSE")) if self.show else "UNIVERSE", "how": "INAUGURAL CHAMPION",
        })
        self.title_history = self.title_history[-TITLE_HISTORY_KEEP:]
        self.last_banner = f"{BELT_NAMES[belt]} TITLE ADDED!  {_name(champ)} IS THE FIRST CHAMPION ({len(members)}-MAN DIVISION)"
        if save:
            self.save()
        return True

    def disable_title(self, belt: str, save: bool = True) -> bool:
        """Retire an optional championship: its division members return to the World / IC divisions."""
        if belt not in self.enabled_titles:
            return False
        for m in self.matches:
            if m.get("title") == belt and not m.get("completed"):
                m["title"] = ""
                m["booked_winner"] = -1
        champ = self.champion_of(belt)
        members = [w for w, st in self.wrestlers.items() if st.get("div") == belt]
        for w in sorted(members, key=lambda x: -int(self.wrestlers[x].get("pop", 0))):
            d = _core_division_for(w)
            self.wrestlers[w]["div"] = d
            lst = self.rankings.setdefault(d, [])
            if w in lst or w in self.champion_of(d):
                continue
            if w in champ:
                lst.insert(min(len(lst), 2), w)  # the retired belt's last champion stays a top contender
            else:
                lst.append(w)
        self.rankings.pop(belt, None)
        self.champions.pop(belt, None)
        self.enabled_titles = [b for b in self.enabled_titles if b != belt]
        self.title_history.append({
            "belt": belt, "holder": list(champ), "names": side_label(champ) if champ else "VACANT",
            "year": int(self.show.get("year", self.season_year)), "week": int(self.show.get("week", self.season_week)),
            "show": str(self.show.get("name", "")), "how": "TITLE RETIRED BY THE BOOKER",
        })
        self.title_history = self.title_history[-TITLE_HISTORY_KEEP:]
        self.last_banner = f"{BELT_NAMES[belt]} TITLE RETIRED — ITS DIVISION JOINS WORLD / IC"
        if save:
            self.save()
        return True

    # ------------------------------------------------------------------ persistence

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": BOOKING_SAVE_VERSION,
            "active": self.active,
            "imported_from_career": self.imported_from_career,
            "season_year": self.season_year,
            "season_week": self.season_week,
            "seed": self.seed,
            "prestige": self.prestige,
            "ai_difficulty": self.ai_difficulty,
            "grapple_mode": self.grapple_mode,
            "wrestlers": self.wrestlers,
            "rankings": self.rankings,
            "enabled_titles": self.enabled_titles,
            "preset": self.preset,
            "brands": self.brands,
            "titles": self.titles,
            "show_defs": self.show_defs,
            "season_weeks": self.season_weeks,
            "week_event_idx": self.week_event_idx,
            "scheduled_cards": self.scheduled_cards,
            "trade_log": self.trade_log,
            "rumble_winner": self.rumble_winner,
            "tag_rankings": self.tag_rankings,
            "champions": self.champions,
            "title_history": self.title_history,
            "rivalries": self.rivalries,
            "show": self.show,
            "history": self.history,
            "last_banner": self.last_banner,
        }

    def save(self, path: str | None = None) -> bool:
        target = path or self.save_path
        if not target:
            return False
        tmp = f"{target}.tmp"
        try:
            parent = os.path.dirname(os.path.abspath(target))
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.to_dict(), fh, indent=2)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, target)
            self.last_save_error = ""
            return True
        except OSError as exc:
            self.last_save_error = f"Booking save error: {exc.strerror or type(exc).__name__}"
            return False

    def load(self, path: str | None = None) -> bool:
        target = path or self.save_path
        if not target or not os.path.exists(target):
            return False
        try:
            with open(target, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if not isinstance(data, dict) or not data.get("active"):
                return False
            wrestlers = {k: dict(v) for k, v in dict(data.get("wrestlers", {})).items() if k in _PLAYABLE}

            # Legends added to the roster since this universe was created join the IC division
            for r in ROSTER:
                if r["id"] not in wrestlers:
                    wrestlers[r["id"]] = {"div": "IC", "pop": 40, "mom": 0, "w": 0, "l": 0, "d": 0}
            version = int(data.get("version", 1))
            enabled = [b for b in OPTIONAL_BELTS if b in list(data.get("enabled_titles", []))]
            active = [b for b in ALL_BELTS if b in BOOKING_BELTS or b in enabled]
            divisions = [b for b in active if b != "TAG"]
            champs = {k: dict(v) for k, v in dict(data.get("champions", {})).items() if k in active}
            if set(champs) != set(active) or not all(
                v.get("holder") and all(h in _PLAYABLE for h in v["holder"]) for v in champs.values()
            ):
                self.last_save_error = "Booking save has invalid champions"
                return False
            self.active = True
            self.imported_from_career = bool(data.get("imported_from_career", False))
            self.season_weeks = max(4, int(data.get("season_weeks", SEASON_WEEKS))) if version >= 2 else SEASON_WEEKS
            self.season_year = max(1, int(data.get("season_year", 1)))
            self.season_week = max(1, min(self.season_weeks, int(data.get("season_week", 1))))
            self.week_event_idx = max(0, int(data.get("week_event_idx", 0)))
            self._editing_key = ""
            self.active_draft = None
            self.seed = int(data.get("seed", 1987))
            self.prestige = max(0, min(100, int(data.get("prestige", 50))))
            ad = str(data.get("ai_difficulty", "NORMAL"))
            self.ai_difficulty = ad if ad in DIFFICULTIES else "NORMAL"
            gm = str(data.get("grapple_mode", "MASH"))
            self.grapple_mode = gm if gm in ("MASH", "TIMING") else "MASH"
            self.wrestlers = wrestlers
            self.enabled_titles = enabled
            rk = dict(data.get("rankings", {}))
            self.rankings = {d: [w for w in rk.get(d, []) if w in _PLAYABLE] for d in divisions}
            for wid, st in self.wrestlers.items():
                d = st.get("div") if st.get("div") in divisions else _core_division_for(wid)
                st["div"] = d
                if wid not in self.rankings[d] and wid not in champs[d]["holder"]:
                    self.rankings[d].append(wid)
            for d in divisions:
                self.rankings[d] = [w for w in dict.fromkeys(self.rankings[d]) if self.wrestlers[w]["div"] == d]
            self.tag_rankings = [list(t) for t in data.get("tag_rankings", []) if len(t) == 2 and all(x in _PLAYABLE for x in t)]
            self.champions = champs
            self.title_history = list(data.get("title_history", []))[-TITLE_HISTORY_KEEP:]
            self.rivalries = {str(k): int(v) for k, v in dict(data.get("rivalries", {})).items() if int(v) > 0}
            self.history = list(data.get("history", []))[-HISTORY_KEEP:]
            # Universe 2.0 fields (v1 saves migrate to a single WWF brand with the WWF-only show list)
            if version >= 2 and isinstance(data.get("brands"), list) and data.get("brands"):
                self.preset = str(data.get("preset", DEFAULT_PRESET))
                self.brands = [dict(b) for b in data["brands"] if isinstance(b, dict) and b.get("id")]
                self.titles = {str(k): dict(v) for k, v in dict(data.get("titles", {})).items() if isinstance(v, dict)}
                self.show_defs = [dict(sd) for sd in data.get("show_defs", []) if isinstance(sd, dict) and sd.get("id")]
                self.season_weeks = max(4, int(data.get("season_weeks", SEASON_WEEKS)))
                raw_sched = data.get("scheduled_cards", {})
                self.scheduled_cards = {str(k): dict(v) for k, v in raw_sched.items() if isinstance(v, dict)} if isinstance(raw_sched, dict) else {}
                self.trade_log = list(data.get("trade_log", []))[-30:]
                rw = data.get("rumble_winner")
                self.rumble_winner = dict(rw) if isinstance(rw, dict) and rw.get("winner_id") in _PLAYABLE else None
            else:
                self.preset = "LEGACY_V1"
                self.brands = []
                self.titles = {}
                self.show_defs = []
                self.season_weeks = SEASON_WEEKS
                self.scheduled_cards = {}
                self.trade_log = []
                self.rumble_winner = None
            self._normalise_v2()
            self.show = dict(data.get("show", {}))
            self.show["matches"] = [
                m for m in self.show.get("matches", [])
                if isinstance(m, dict) and all(x in _PLAYABLE for x in m.get("roster_ids", []))
                and len(m.get("roster_ids", [])) == _required_fighters(str(m.get("match_mode", "SINGLES")))
            ]
            for m in self.show["matches"]:
                if m.get("title") and m["title"] not in active and not m.get("completed"):
                    m["title"] = ""
            if not self.show.get("name"):
                self._new_show_for_week()
            if not self.show["matches"]:
                self.auto_book_card(save=False)
            self.relabel_slots()
            if not self.show.get("brands"):
                self.show["brands"] = list(self.brand_ids()[:1])
            if not self.show.get("show_id"):
                ev = current_event(self.show_defs, self.season_week, self.week_event_idx)
                self.show["show_id"] = str(ev["show_id"])
            if "weekday" not in self.show:
                self.show["weekday"] = 6 if self.show.get("is_ppv") else 0
            self.last_banner = str(data.get("last_banner", ""))
            self.last_save_error = ""
            return True
        except Exception as exc:
            self.last_save_error = f"Booking load error: {type(exc).__name__}"
            return False


# =============================================================================
#  BOOKING DESK SCREEN (HUB / CARD / CALENDAR / BRANDS / SHOWS / RANKINGS / HISTORY)
# =============================================================================

VIEWS: tuple[str, ...] = ("HUB", "CARD", "CALENDAR", "BRANDS", "SHOWS", "RANKINGS", "HISTORY")
RANK_COLUMNS: tuple[str, ...] = ("WORLD", "IC", "TAG")  # core columns; optional divisions are inserted live
PICKER_COLS: int = 5
PICKER_ROWS: int = 5


class BookingScreen:
    """1280x720 Universe Command Center & Booking Desk."""

    def __init__(self, portraits: dict[str, pygame.Surface], state: BookingState, career_state=None) -> None:
        self.state = state
        self.career_state = career_state
        self.portraits = portraits
        self.view: str = "CARD"
        self.cursor: int = 0
        self.rank_col: int = 0
        self.rank_cursor: int = 0
        self.hist_scroll: int = 0
        self.reimport_armed: bool = False
        self.finish_armed: bool = False
        self.title_toggle_armed: str = ""  # optional belt awaiting a second press to retire
        # Competitor picker overlay (choose who fills each spot of a bout)
        self.picker_open: bool = False
        self.picker_slot: int = 0
        self.picker_pos: int = 0
        self.picker_cursor: int = 0
        self.picker_filter: str = "ALL"
        self.axis_cooldown: float = 0.0
        self.anim_time: float = 0.0
        # Mouse: clickable regions rebuilt every draw (rect, kind, data); later entries sit on top.
        self._hits: list[tuple[pygame.Rect, str, Any]] = []
        self.hover_pos: tuple[int, int] = (-1, -1)
        self.hero_font = display_font(34)
        self.title_font = ui_font(18)
        self.sec_font = ui_font(15)
        self.row_font = ui_font(13)
        self.small_font = ui_font(11)
        self.badge_font = ui_font(10)
        self._mini: dict[str, pygame.Surface] = {}
        self._pick_heads: dict[str, pygame.Surface] = {}
        for wid, raw in portraits.items():
            try:
                src = raw if isinstance(raw, pygame.Surface) else raw["lift"]["R"][0][0]
                self._mini[wid] = pygame.transform.scale(src, (34, 34))
                self._pick_heads[wid] = pygame.transform.scale(src, (48, 48))
            except (KeyError, IndexError, TypeError):
                continue
        from universe_brands import BrandsView
        from universe_calendar import CalendarView
        from universe_hub import UniverseHubView
        from universe_shows import ShowsView

        self.hub_view = UniverseHubView(state, self._mini)
        self.brands_view = BrandsView(state, self._mini)
        self.shows_view = ShowsView(state)
        self.calendar_view = CalendarView(state)

    def open(self, view: str = "CARD") -> None:
        if not self.state.active:
            self.state.new_universe(self.career_state)
        self.state.close_prebooking(save=False)
        self.view = view if view in VIEWS else "CARD"
        nxt = self.state.next_unplayed_idx()
        self.cursor = nxt if nxt is not None else 0
        self.reimport_armed = False
        self.finish_armed = False
        self.title_toggle_armed = ""
        self.picker_open = False
        self.brands_view.reset()
        self.shows_view.reset()
        self.calendar_view.jump_to_today()
        if self.view == "HUB":
            self.hub_view.open()

    def switch_view(self, view: str, subview: str | None = None) -> None:
        if view not in VIEWS:
            return
        if view != "CARD" and self.state.is_prebooking:
            self.state.close_prebooking()
        self.view = view
        self.reimport_armed = False
        self.finish_armed = False
        self.title_toggle_armed = ""
        if view == "HUB":
            self.hub_view.open()
        elif view == "CALENDAR":
            self.calendar_view.jump_to_today()
        elif view == "BRANDS":
            if subview in ("ROSTERS", "DRAFT", "MANAGE"):
                self.brands_view.subview = subview
            else:
                self.brands_view.reset()
        elif view == "SHOWS":
            self.shows_view.reset()
        elif view == "CARD":
            nxt = self.state.next_unplayed_idx()
            self.cursor = nxt if nxt is not None else 0

    # ---------------------------------------------------------------- input

    def _rank_entries(self, col: str) -> list[str]:
        """Wrestler ids shown in a rankings column (TAG: first member of each team)."""
        if col == "TAG":
            return [t[0] for t in self.state.tag_rankings]
        return list(self.state.rankings.get(col, []))

    def rank_columns(self) -> list[str]:
        """Rankings columns: every singles division in the universe, then tag teams."""
        return self.state.divisions + ["TAG"]

    def rank_col_key(self) -> str:
        cols = self.rank_columns()
        self.rank_col = max(0, min(len(cols) - 1, self.rank_col))
        return cols[self.rank_col]

    def selected_rank_id(self) -> str:
        entries = self._rank_entries(self.rank_col_key())
        if not entries:
            return ""
        self.rank_cursor = max(0, min(len(entries) - 1, self.rank_cursor))
        return entries[self.rank_cursor]

    def handle_key(self, key: int, unicode_ch: str = "") -> tuple[str, dict[str, Any] | None]:
        """Returns (action, match_cfg_or_None). Actions: back / move / stay / launch / ''."""
        if self.picker_open:
            return self._handle_picker_key(key)
        if self.view == "SHOWS" and self.shows_view.renaming:
            return self.shows_view.handle_key(key, unicode_ch=unicode_ch)
        if self.view == "HUB":
            if key == pygame.K_TAB:
                self.switch_view("CARD")
                return "move", None
            act, data = self.hub_view.handle_key(key)
            if act == "open_view" and isinstance(data, tuple):
                self.switch_view(data[0], data[1])
                return "stay", None
            return act, None
        if key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            if self.view == "CARD" and self.state.is_prebooking:
                self.state.close_prebooking()
                self.view = "CALENDAR"
                return "move", None
            return "back", None
        if key == pygame.K_TAB:
            nxt = VIEWS[(VIEWS.index(self.view) + 1) % len(VIEWS)]
            self.switch_view(nxt)
            return "move", None
        if self.view == "CARD":
            if key == pygame.K_d:
                d = self.state.cycle_difficulty()
                self.state.last_banner = f"CPU DIFFICULTY FOR LIVE BOUTS: {d}"
                return "move", None
            return self._handle_card_key(key)
        if self.view == "CALENDAR":
            act, cfg = self.calendar_view.handle_key(key)
            if act == "open_card":
                self.view = "CARD"
                self.cursor = 0
                return "stay", None
            return act, cfg
        if self.view == "BRANDS":
            return self.brands_view.handle_key(key)
        if self.view == "SHOWS":
            return self.shows_view.handle_key(key, unicode_ch=unicode_ch)
        if self.view == "RANKINGS":
            if key == pygame.K_d:
                d = self.state.cycle_difficulty()
                self.state.last_banner = f"CPU DIFFICULTY FOR LIVE BOUTS: {d}"
                return "move", None
            return self._handle_rank_key(key)
        return self._handle_history_key(key)

    def _handle_card_key(self, key: int) -> tuple[str, dict[str, Any] | None]:
        st = self.state
        if key != pygame.K_n:
            self.finish_armed = False
        n = max(1, len(st.matches))
        self.cursor = max(0, min(n - 1, self.cursor))
        if key in (pygame.K_UP, pygame.K_w):
            self.cursor = (self.cursor - 1) % n
            return "move", None
        if key in (pygame.K_DOWN, pygame.K_s):
            self.cursor = (self.cursor + 1) % n
            return "move", None
        if key in (pygame.K_LEFT, pygame.K_a):
            st.cycle_mode(self.cursor, -1)
            return "move", None
        if key in (pygame.K_RIGHT,):
            st.cycle_mode(self.cursor, +1)
            return "move", None
        if key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_f):
            pos = 0 if key == pygame.K_f else key - pygame.K_1
            return ("move", None) if self.open_picker(self.cursor, pos) else ("", None)
        if key == pygame.K_t:
            st.cycle_title(self.cursor)
            return "move", None
        if key == pygame.K_c:
            st.cycle_control(self.cursor)
            return "move", None
        if key == pygame.K_v:
            st.cycle_booked_winner(self.cursor)
            return "move", None
        if key == pygame.K_r:
            st.cycle_arena(+1)
            return "move", None
        if key == pygame.K_p:
            st.toggle_ppv()
            return "move", None
        if key in (pygame.K_INSERT, pygame.K_o):
            pos = st.add_match()
            if pos is not None:
                self.cursor = pos
            return "stay", None
        if key in (pygame.K_DELETE, pygame.K_l):
            if st.remove_match(self.cursor):
                self.cursor = max(0, min(len(st.matches) - 1, self.cursor))
            return "stay", None
        if key == pygame.K_b:
            if any(m.get("completed") for m in st.matches):
                st.last_banner = "SHOW ALREADY UNDERWAY — CAN'T RE-BOOK THE WHOLE CARD"
                return "move", None
            st.auto_book_card()
            self.cursor = 0
            return "stay", None
        if key == pygame.K_x:
            if st.matches and not st.matches[self.cursor].get("completed"):
                st.sim_match(self.cursor)
                nxt = st.next_unplayed_idx()
                if nxt is not None:
                    self.cursor = nxt
                return "stay", None
            return "", None
        if key == pygame.K_n:
            if st.is_prebooking:
                st.last_banner = "PRE-BOOKING FUTURE SHOW — PRESS [ESC] TO SAVE & RETURN TO CALENDAR"
                return "move", None
            left = sum(1 for m in st.matches if not m.get("completed"))
            if left and not self.finish_armed:
                self.finish_armed = True
                st.last_banner = f"{left} BOUT(S) NOT RUN YET — PRESS [N] AGAIN TO SIM THEM AND CLOSE THE SHOW"
                return "move", None
            self.finish_armed = False
            st.finish_show()
            self.cursor = 0
            return "stay", None
        if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
            if not st.matches or st.matches[self.cursor].get("completed"):
                return "", None
            cfg = st.build_match_cfg(self.cursor)
            if cfg is not None:
                return "launch", cfg
            st.sim_match(self.cursor)
            nxt = st.next_unplayed_idx()
            if nxt is not None:
                self.cursor = nxt
            return "stay", None
        return "", None

    def _handle_rank_key(self, key: int) -> tuple[str, dict[str, Any] | None]:
        st = self.state
        col = self.rank_col_key()
        n_cols = len(self.rank_columns())
        toggle = {pygame.K_c: "WCW", pygame.K_n: "NWO"}.get(key)
        if toggle is not None:
            return self.toggle_optional_title(toggle)
        self.title_toggle_armed = ""
        if key in (pygame.K_LEFT, pygame.K_a):
            self.rank_col = (self.rank_col - 1) % n_cols
            self.rank_cursor = 0
            return "move", None
        if key in (pygame.K_RIGHT,):
            self.rank_col = (self.rank_col + 1) % n_cols
            self.rank_cursor = 0
            return "move", None
        entries = self._rank_entries(col)
        if key in (pygame.K_UP, pygame.K_w):
            self.rank_cursor = max(0, self.rank_cursor - 1)
            return "move", None
        if key in (pygame.K_DOWN, pygame.K_s):
            self.rank_cursor = min(max(0, len(entries) - 1), self.rank_cursor + 1)
            return "move", None
        wid = self.selected_rank_id()
        if key == pygame.K_q and wid:
            st.move_in_rankings(col, wid, -1)
            self.rank_cursor = max(0, self.rank_cursor - 1)
            return "move", None
        if key == pygame.K_e and wid:
            st.move_in_rankings(col, wid, +1)
            self.rank_cursor = min(max(0, len(entries) - 1), self.rank_cursor + 1)
            return "move", None
        if key == pygame.K_m and wid and col != "TAG":
            st.switch_division(wid)
            return "stay", None
        if key == pygame.K_g and wid:
            st.award_title(col, wid)
            self.rank_cursor = 0
            return "stay", None
        if key == pygame.K_i:
            if not self.reimport_armed:
                self.reimport_armed = True
                st.last_banner = "PRESS [I] AGAIN TO WIPE THIS UNIVERSE AND RE-IMPORT FROM THE CAREER SAVE"
                return "move", None
            self.reimport_armed = False
            st.new_universe(self.career_state)
            self.cursor = self.rank_cursor = 0
            return "stay", None
        return "", None

    def toggle_optional_title(self, belt: str) -> tuple[str, dict[str, Any] | None]:
        """Add an optional title immediately; retiring one needs a second press (it vacates the belt)."""
        st = self.state
        if belt not in st.enabled_titles:
            self.title_toggle_armed = ""
            if st.enable_title(belt):
                return "stay", None
            return "move", None
        if self.title_toggle_armed != belt:
            self.title_toggle_armed = belt
            st.last_banner = f"PRESS AGAIN TO RETIRE THE {BELT_NAMES[belt]} TITLE (ITS DIVISION MOVES TO WORLD / IC)"
            return "move", None
        self.title_toggle_armed = ""
        st.disable_title(belt)
        self.rank_col = 0
        self.rank_cursor = 0
        return "stay", None

    # ---------------------------------------------------------------- competitor picker

    def open_picker(self, slot_idx: int, pos: int = 0) -> bool:
        st = self.state
        if not (0 <= slot_idx < len(st.matches)) or st.matches[slot_idx].get("completed"):
            st.last_banner = "THAT BOUT IS ALREADY IN THE BOOKS"
            return False
        ids = st.matches[slot_idx]["roster_ids"]
        self.cursor = slot_idx
        self.picker_open = True
        self.picker_slot = slot_idx
        self.picker_pos = max(0, min(len(ids) - 1, pos))
        self.finish_armed = False
        entries = self.picker_entries()
        cur = ids[self.picker_pos]
        self.picker_cursor = entries.index(cur) if cur in entries else 0
        return True

    def close_picker(self) -> None:
        self.picker_open = False

    def picker_filters(self) -> list[str]:
        brand_filters = [f"BRAND:{b}" for b in self.state.brand_ids()] if len(self.state.brands) > 1 else []
        return ["ALL"] + brand_filters + self.state.divisions + ["FREE"]

    def picker_entries(self) -> list[str]:
        """Roster for the picker: grouped by division (champions first, then by ranking)."""
        st = self.state
        divs = st.divisions
        filt = self.picker_filter if self.picker_filter in self.picker_filters() else "ALL"

        def sort_key(w: str) -> tuple:
            d = st.wrestlers.get(w, {}).get("div", "IC")
            lst = st.rankings.get(d, [])
            champ = 0 if st.belts_held_by(w) else 1
            return (divs.index(d) if d in divs else 99, champ, lst.index(w) if w in lst else 999, _name(w))

        out = []
        for r in ROSTER:
            w = r["id"]
            d = st.wrestlers.get(w, {}).get("div", "IC")
            if filt == "FREE" and st.booked_slot_of(w, exclude_slot=self.picker_slot) >= 0:
                continue
            if filt.startswith("BRAND:"):
                if st.brand_of(w) != filt.split(":", 1)[1]:
                    continue
            elif filt not in ("ALL", "FREE") and d != filt:
                continue
            out.append(w)
        return sorted(out, key=sort_key)

    def _picker_locked(self, pos: int) -> bool:
        m = self.state.matches[self.picker_slot]
        champ = self.state.champion_of(str(m["title"])) if m.get("title") else []
        return 0 <= pos < len(m["roster_ids"]) and m["roster_ids"][pos] in champ

    def picker_choose(self, wid: str) -> tuple[str, dict[str, Any] | None]:
        st = self.state
        if not (0 <= self.picker_slot < len(st.matches)):
            self.close_picker()
            return "move", None
        if not st.set_fighter(self.picker_slot, self.picker_pos, wid):
            return "move", None
        n = len(st.matches[self.picker_slot]["roster_ids"])
        for step in range(1, n):  # jump to the next spot that can still be changed
            nxt = (self.picker_pos + step) % n
            if not self._picker_locked(nxt):
                self.picker_pos = nxt
                break
        return "stay", None

    def _handle_picker_key(self, key: int) -> tuple[str, dict[str, Any] | None]:
        st = self.state
        if not (0 <= self.picker_slot < len(st.matches)) or st.matches[self.picker_slot].get("completed"):
            self.close_picker()
            return "move", None
        n = len(st.matches[self.picker_slot]["roster_ids"])
        entries = self.picker_entries()
        if key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            self.close_picker()
            return "move", None
        if key in (pygame.K_TAB, pygame.K_e):
            self.picker_pos = (self.picker_pos + 1) % n
            return "move", None
        if key == pygame.K_q:
            self.picker_pos = (self.picker_pos - 1) % n
            return "move", None
        if key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
            if key - pygame.K_1 < n:
                self.picker_pos = key - pygame.K_1
            return "move", None
        if key == pygame.K_f:
            fl = self.picker_filters()
            self.picker_filter = fl[(fl.index(self.picker_filter) + 1) % len(fl)] if self.picker_filter in fl else "ALL"
            self.picker_cursor = 0
            return "move", None
        if not entries:
            return "", None
        c = max(0, min(len(entries) - 1, self.picker_cursor))
        moves = {pygame.K_LEFT: -1, pygame.K_a: -1, pygame.K_RIGHT: 1, pygame.K_d: 1,
                 pygame.K_UP: -PICKER_COLS, pygame.K_w: -PICKER_COLS, pygame.K_DOWN: PICKER_COLS, pygame.K_s: PICKER_COLS}
        if key in moves:
            self.picker_cursor = max(0, min(len(entries) - 1, c + moves[key]))
            return "move", None
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_z, pygame.K_j):
            return self.picker_choose(entries[c])
        return "", None

    def _handle_history_key(self, key: int) -> tuple[str, dict[str, Any] | None]:
        if key in (pygame.K_UP, pygame.K_w):
            self.hist_scroll = max(0, self.hist_scroll - 1)
            return "move", None
        if key in (pygame.K_DOWN, pygame.K_s):
            self.hist_scroll = min(max(0, len(self.state.history) - 1), self.hist_scroll + 1)
            return "move", None
        return "", None

    def handle_pad_button(self, act_pad: str) -> tuple[str, dict[str, Any] | None]:
        if self.picker_open:
            pad_map = {"B": pygame.K_ESCAPE, "BACK": pygame.K_ESCAPE, "A": pygame.K_RETURN, "START": pygame.K_ESCAPE,
                       "RING": pygame.K_q, "FIN": pygame.K_e, "Y": pygame.K_f}
            return self.handle_key(pad_map[act_pad]) if act_pad in pad_map else ("", None)
        if act_pad in ("B", "BACK"):
            return "back", None
        if act_pad == "START" and self.view == "CARD":
            return self.handle_key(pygame.K_f)
        if act_pad in ("A", "START"):
            if self.view == "RANKINGS":
                return self.handle_key(pygame.K_g)
            return self.handle_key(pygame.K_RETURN)
        if act_pad == "Y":
            return self.handle_key(pygame.K_TAB)
        if act_pad == "X":
            return self.handle_key(pygame.K_x if self.view == "CARD" else pygame.K_m)
        if act_pad == "RING":
            return self.handle_key(pygame.K_c if self.view == "CARD" else pygame.K_q)
        if act_pad == "FIN":
            return self.handle_key(pygame.K_t if self.view == "CARD" else pygame.K_e)
        if act_pad == "TAUNT" and self.view == "CARD":
            return self.handle_key(pygame.K_n)
        return "", None

    def handle_mouse(self, etype: int, pos: tuple[int, int], button: int = 0, wheel: int = 0) -> tuple[str, dict[str, Any] | None]:
        """Mouse: hover tracking, wheel = up/down, left click on tabs, bouts, portraits and toolbar."""
        self.hover_pos = (int(pos[0]), int(pos[1]))
        if self.view == "HUB":
            act, data = self.hub_view.handle_mouse(etype, pos, button, wheel)
            if act == "open_view" and isinstance(data, tuple):
                self.switch_view(data[0], data[1])
                return "stay", None
            return act, None
        # Keep top header tabs clickable across all subviews
        if etype == pygame.MOUSEBUTTONDOWN and button == 1 and not self.picker_open:
            for rect, kind, data in reversed(self._hits):
                if kind in ("tab", "key") and rect.y < 70 and rect.collidepoint(pos):
                    return self._activate_hit(kind, data)
        if not self.picker_open:
            if self.view == "CALENDAR":
                act, cfg = self.calendar_view.handle_mouse(etype, pos, button, wheel)
                if act == "open_card":
                    self.view = "CARD"
                    self.cursor = 0
                    return "stay", None
                return act, cfg
            if self.view == "BRANDS":
                return self.brands_view.handle_mouse(etype, pos, button, wheel)
            if self.view == "SHOWS":
                return self.shows_view.handle_mouse(etype, pos, button, wheel)
        if etype == pygame.MOUSEWHEEL and wheel:
            return self.handle_key(pygame.K_UP if wheel > 0 else pygame.K_DOWN)  # picker: moves a row
        if etype != pygame.MOUSEBUTTONDOWN or button != 1:
            return "", None
        for rect, kind, data in reversed(self._hits):
            if rect.collidepoint(pos):
                return self._activate_hit(kind, data)
        return "", None

    def _activate_hit(self, kind: str, data: Any) -> tuple[str, dict[str, Any] | None]:
        st = self.state
        if kind == "key":
            return self.handle_key(int(data))
        if kind == "tab":
            self.switch_view(str(data))
            return "move", None
        if kind == "pk_close":
            self.close_picker()
            return "move", None
        if kind == "pk_pos":
            self.picker_pos = int(data)
            return "move", None
        if kind == "pk_filter":
            self.picker_filter = str(data)
            self.picker_cursor = 0
            return "move", None
        if kind == "pk_pick":
            entries = self.picker_entries()
            if data in entries:
                self.picker_cursor = entries.index(data)
            return self.picker_choose(str(data))
        if kind in ("row", "mode", "fighter", "run"):
            idx = int(data[0] if isinstance(data, tuple) else data)
            if not (0 <= idx < len(st.matches)):
                return "", None
            self.finish_armed = False
            self.cursor = idx
            if kind == "mode":
                st.cycle_mode(idx, +1)
            elif kind == "fighter":
                self.open_picker(idx, int(data[1]))
            elif kind == "run":
                return self.handle_key(pygame.K_RETURN)
            return "move", None
        if kind == "rank_col":
            self.title_toggle_armed = ""
            if self.rank_col != int(data):
                self.rank_col = int(data)
                self.rank_cursor = 0
            return "move", None
        if kind == "rank_row":
            self.title_toggle_armed = ""
            self.rank_col, self.rank_cursor = int(data[0]), int(data[1])
            return "move", None
        return "", None

    def update(self, dt: float, pad1, sfx=None) -> None:
        self.anim_time += dt
        if self.view == "HUB":
            self.hub_view.update(dt)
        if self.axis_cooldown > 0.0:
            self.axis_cooldown = max(0.0, self.axis_cooldown - dt)
        if pad1 is None or self.axis_cooldown > 0.0:
            return
        dx, dy = read_menu_pad_dir(pad1)
        key = None
        if abs(dy) >= abs(dx) and dy != 0:
            key = pygame.K_UP if dy < 0 else pygame.K_DOWN
        elif dx != 0:
            key = pygame.K_LEFT if dx < 0 else pygame.K_RIGHT
        if key is not None:
            self.handle_key(key)
            if sfx:
                sfx.play("ui_move")
            self.axis_cooldown = 0.20

    # ---------------------------------------------------------------- drawing

    def _accent(self) -> tuple[int, int, int]:
        sh = self.state.edit_show
        spec = EVENT_BRANDING.get(sh.get("arena", "CLASSIC WWF"), EVENT_BRANDING["CLASSIC WWF"])
        return tuple(spec["accent"])  # type: ignore[return-value]

    def _portrait(self, surf: pygame.Surface, wid: str, x: int, y: int) -> None:
        if wid in self._mini:
            surf.blit(self._mini[wid], (x, y))
        else:
            pygame.draw.rect(surf, (34, 35, 44), (x, y, 34, 34))
        pygame.draw.rect(surf, ROSTER_BY_ID.get(wid, ROSTER[0])["color"], (x, y, 34, 34), 1)

    def _hit(self, rect: pygame.Rect, kind: str, data: Any = None) -> None:
        self._hits.append((pygame.Rect(rect), kind, data))

    def _hovered(self, rect: pygame.Rect) -> bool:
        return rect.collidepoint(self.hover_pos)

    def _draw_toolbar(self, surf: pygame.Surface, buttons: list[tuple[str, str, int, bool]], accent, y: int | None = None) -> None:
        """Row of clickable buttons: (label, key hint, keycode, is_primary)."""
        y = WINDOW_H - 48 if y is None else y
        gap = 6
        n = max(1, len(buttons))
        w = (WINDOW_W - 48 - gap * (n - 1)) // n
        band = pygame.Surface((WINDOW_W, WINDOW_H - y + 8), pygame.SRCALPHA)
        band.fill((0, 0, 0, 150))
        surf.blit(band, (0, y - 4))
        for i, (label, hint, keycode, primary) in enumerate(buttons):
            r = pygame.Rect(24 + i * (w + gap), y, w, 40)
            hov = self._hovered(r)
            armed = (self.view == "CARD" and keycode == pygame.K_n and self.finish_armed) or (
                self.view == "RANKINGS" and {pygame.K_c: "WCW", pygame.K_n: "NWO"}.get(keycode) == self.title_toggle_armed != ""
            )
            lbl = ("CONFIRM FINISH" if self.view == "CARD" else "CONFIRM RETIRE") if armed else label
            if hov and not armed:
                draw_slant(surf, r, THEME["select"], 8)
                draw_slant(surf, pygame.Rect(r.x, r.y, 14, r.h), accent, 8)
                lc, hc = THEME["select_text"], (70, 72, 84)
            elif armed:
                draw_slant(surf, r, THEME["danger"], 8)
                lc, hc = (255, 255, 255), (255, 220, 214)
            elif primary:
                draw_slant(surf, r, _shade(accent, 0.55), 8)
                draw_slant(surf, r, accent, 8, width=1)
                lc, hc = (255, 255, 255), (232, 232, 240)
            else:
                draw_slant(surf, r, (24, 25, 32), 8, alpha=235)
                draw_slant(surf, r, (62, 64, 78), 8, width=1)
                lc, hc = THEME["text"], THEME["dim"]
            lt = _render_fit(self.small_font, lbl.upper(), lc, r.w - 18)
            surf.blit(lt, (r.centerx - lt.get_width() // 2, r.y + 5))
            ht = _render_fit(self.badge_font, hint, hc, r.w - 18)
            surf.blit(ht, (r.centerx - ht.get_width() // 2, r.y + 23))
            self._hit(r, "key", keycode)

    def draw(self, surf: pygame.Surface) -> None:
        st = self.state
        self._hits = []
        accent = self._accent()
        if self.view == "HUB":
            self.hub_view.draw(surf, accent)
            return
        hdr_acc = (92, 214, 255) if st.is_prebooking else accent
        draw_backdrop(surf, hdr_acc, self.anim_time, reduced=True)
        band = pygame.Surface((WINDOW_W, 66), pygame.SRCALPHA)
        band.fill((0, 0, 0, 170))
        surf.blit(band, (0, 0))
        draw_hgrad(surf, pygame.Rect(0, 64, WINDOW_W, 2), hdr_acc, (30, 30, 36), 255, 0)
        draw_slant(surf, pygame.Rect(10, 10, 12, 44), hdr_acc, 6)

        # View tabs (right-aligned first so title fits cleanly without overlap)
        tx = WINDOW_W - 24
        ht = self.small_font.render("HOME", True, THEME["text"])
        hr = pygame.Rect(tx - ht.get_width() - 24, 18, ht.get_width() + 24, 28)
        draw_slant(surf, hr, THEME["danger"] if self._hovered(hr) else (40, 16, 20), 8)
        draw_slant(surf, hr, THEME["danger"], 8, width=1)
        surf.blit(ht, ht.get_rect(center=hr.center))
        self._hit(hr, "key", pygame.K_ESCAPE)
        tx = hr.x - 10
        for v in reversed(VIEWS):
            on = v == self.view
            t = self.small_font.render(v, True, THEME["select_text"] if on else THEME["dim"])
            r = pygame.Rect(tx - t.get_width() - 22, 18, t.get_width() + 22, 28)
            if on:
                draw_slant(surf, r, THEME["select"], 8)
                pygame.draw.rect(surf, hdr_acc, (r.x + 6, r.bottom - 3, r.w - 12, 3))
            elif self._hovered(r):
                draw_slant(surf, r, (255, 255, 255), 8, alpha=34)
                t = self.small_font.render(v, True, THEME["text"])
            else:
                draw_slant(surf, r, (0, 0, 0), 8, alpha=140)
            surf.blit(t, t.get_rect(center=r.center))
            self._hit(r, "tab", v)
            tx = r.x - 3

        sh = st.edit_show
        kind = "PPV" if sh.get("is_ppv") else "TV"
        brands_s = "+".join(st.brand_short(b) for b in sh.get("brands", [])) or "WWF"
        wd = WEEKDAYS[int(sh.get("weekday", 0)) % 7]
        title_prefix = "PRE-BOOK  —  " if st.is_prebooking else "UNIVERSE  —  "
        max_title_w = max(260, tx - 46)
        surf.blit(_render_fit(self.hero_font, f"{title_prefix}{sh.get('name', '')}".upper(), THEME["text"], max_title_w), (32, 4))
        sub = (
            f"Y{sh.get('year', st.season_year)} • {week_label(int(sh.get('week', st.season_week)))} ({wd}) • {brands_s} {kind}"
            f" • {sh.get('arena', '')} • PRESTIGE {st.prestige} • CPU {st.ai_difficulty}"
        )
        surf.blit(_render_fit(self.small_font, sub.upper(), hdr_acc, max_title_w), (34, 44))

        sb = pygame.Rect(24, 74, WINDOW_W - 48, 30)
        draw_slant(surf, sb, (0, 0, 0), 10, alpha=170)
        draw_slant(surf, pygame.Rect(sb.x, sb.y, 22, sb.h), THEME["danger"] if st.last_save_error else hdr_acc, 10)
        msg = st.last_save_error or st.last_banner or "BOOK THE CARD, THEN PLAY OR SIM EVERY BOUT!"
        bt = _render_fit(self.row_font, msg.upper(), (255, 120, 110) if st.last_save_error else ((136, 232, 255) if st.is_prebooking else THEME["gold"]), sb.w - 60)
        surf.blit(bt, (sb.centerx - bt.get_width() // 2, sb.centery - bt.get_height() // 2))
        if self.view == "CARD":
            self._draw_card(surf, hdr_acc)
        elif self.view == "CALENDAR":
            self.calendar_view.draw(surf, accent)
        elif self.view == "BRANDS":
            self.brands_view.draw(surf, accent)
        elif self.view == "SHOWS":
            self.shows_view.draw(surf, accent)
        elif self.view == "RANKINGS":
            self._draw_rankings(surf, accent)
        else:
            self._draw_history(surf, accent)
        if self.picker_open:
            if 0 <= self.picker_slot < len(st.matches) and not st.matches[self.picker_slot].get("completed"):
                self._hits = []  # only the picker is clickable while it's open
                self._draw_picker(surf, hdr_acc)
            else:
                self.picker_open = False

    def _draw_champ_strip(self, surf: pygame.Surface, y: int) -> None:
        st = self.state
        belts = st.active_belts
        w = (WINDOW_W - 48 - 10 * (len(belts) - 1)) // len(belts)
        for i, b in enumerate(belts):
            r = pygame.Rect(24 + i * (w + 10), y, w, 50)
            _glass(surf, r, (40, 34, 18), (10, 10, 14))
            pygame.draw.rect(surf, THEME["gold"], (r.x, r.bottom - 3, r.w, 3))
            draw_championship_belt(surf, pygame.Rect(r.x + 6, r.y + 11, 64, 28), b, unlocked=True)
            ch = st.champions.get(b, {})
            surf.blit(_render_fit(self.badge_font, f"{BELT_NAMES[b]} CHAMPION", THEME["gold"], w - 90), (r.x + 78, r.y + 5))
            surf.blit(_render_fit(self.row_font, side_label(ch.get("holder", [])).upper(), THEME["text"], w - 90), (r.x + 78, r.y + 18))
            info = f"SINCE Y{ch.get('since_year', 1)} W{ch.get('since_week', 1)} • {ch.get('defenses', 0)} DEFENSES"
            surf.blit(_render_fit(self.badge_font, info, THEME["dim"], w - 90), (r.x + 78, r.y + 34))

    def _draw_card(self, surf: pygame.Surface, accent) -> None:
        st = self.state
        self._draw_champ_strip(surf, 112)
        sr = st.show_rating_stars()
        if st.is_prebooking:
            rr_s = "PRE-BOOKING FUTURE CARD  •  EDITS SAVE AUTOMATICALLY  •  PRESS [ESC] TO RETURN TO CALENDAR"
            rr_col = (136, 232, 255)
        else:
            rr_s = f"LIVE SHOW RATING: {sr:.2f}/5  {show_grade(sr, bool(st.show.get('is_ppv')))}" if sr > 0 else "SHOW RATING: AWAITING FIRST BOUT"
            rr_col = THEME["gold"]
        surf.blit(_render_fit(self.small_font, rr_s.upper(), rr_col, 720), (26, 166))
        rw = st.active_rumble_ticket()
        if rw is not None:
            rt_s = f"ROAD TO WRESTLEMANIA (Y{rw.get('target_year', 1)}): {rw.get('winner_name', '')} -> {BELT_SHORT.get(rw.get('target_belt', 'WORLD'), 'WORLD')} TITLE SHOT"
            rt_surf = _render_fit(self.small_font, rt_s.upper(), THEME["gold"], 510)
            surf.blit(rt_surf, (WINDOW_W - 26 - rt_surf.get_width(), 166))
        n = max(1, len(st.matches))
        top, avail = 184, WINDOW_H - 184 - 74
        row_h = min(80, (avail - (n - 1) * 6) // n)
        for idx, m in enumerate(st.matches):
            ry = top + idx * (row_h + 6)
            sel = idx == self.cursor
            done = bool(m.get("completed"))
            is_main = idx == n - 1
            rr = pygame.Rect(24, ry, WINDOW_W - 48, row_h)
            self._hit(rr, "row", idx)
            hov = (not sel) and self._hovered(rr)
            if sel:
                _glass(surf, rr, (44, 46, 58), (26, 27, 34))
                pygame.draw.rect(surf, THEME["select"], rr, 2)
                pygame.draw.rect(surf, THEME["gold"] if is_main else accent, (rr.x, rr.y, 6, rr.h))
            else:
                _glass(surf, rr, (30, 31, 40) if hov else (22, 23, 30), (12, 12, 16))
                pygame.draw.rect(surf, (52, 54, 66), rr, 1)
                stripe = THEME["live"] if done else (THEME["gold"] if is_main else (62, 64, 78))
                pygame.draw.rect(surf, stripe, (rr.x, rr.y, 4, rr.h))
            lx = rr.x + 14
            # text rows: slot, mode, title | names, ranks, status (compact when 7-8 bouts squeeze the rows)
            oy = (6, 20, 42, 6, 30, 44) if row_h >= 60 else (3, 15, 34, 2, 22, 35)
            surf.blit(self.badge_font.render(f"#{idx + 1}  {m.get('slot_label', '')}".upper(), True, THEME["gold"] if is_main else THEME["dim"]), (lx, rr.y + oy[0]))
            mode_s = f"< {m['match_mode']} >" if (sel and not done) else m["match_mode"]
            mode_t = self.sec_font.render(mode_s, True, (255, 255, 255))
            surf.blit(mode_t, (lx, rr.y + oy[1]))
            if not done:
                self._hit(pygame.Rect(lx - 4, rr.y + oy[1] - 2, mode_t.get_width() + 8, mode_t.get_height() + 4), "mode", idx)
            if m.get("match_mode") == "ROYAL RUMBLE":
                surf.blit(_render_fit(self.badge_font, "WRESTLEMANIA TITLE SHOT", THEME["gold"], 192), (lx, rr.y + oy[2]))
            elif m.get("title"):
                lbl_t = f"{BELT_NAMES[m['title']]} TITLE" + (" • RUMBLE SHOT" if m.get("rumble_payoff") else "")
                surf.blit(_render_fit(self.badge_font, lbl_t, (136, 232, 255) if m.get("rumble_payoff") else THEME["gold"], 192), (lx, rr.y + oy[2]))
            sides = match_sides(m["match_mode"], m["roster_ids"])
            fx = rr.x + 210
            for fi, wid in enumerate(m["roster_ids"][:4]):
                py = rr.y + max(4, (row_h - 34) // 2)
                self._portrait(surf, wid, fx + fi * 38, py)
                if not done:
                    self._hit(pygame.Rect(fx + fi * 38, py, 34, 34), "fighter", (idx, fi))
            nx = fx + 4 * 38 + 10
            if m.get("match_mode") == "ROYAL RUMBLE":
                feat = ", ".join(_name(w) for w in m["roster_ids"][:4])
                headline = f"{BOOKING_RUMBLE_SIZE}-LEGEND ROYAL RUMBLE  (FEAT: {feat})"
            else:
                parts = []
                for si, s in enumerate(sides):
                    lbl = side_label(s)
                    if done and si == m.get("winner_side"):
                        lbl = f"» {lbl}"
                    parts.append(lbl)
                headline = "  vs  ".join(parts)
            surf.blit(_render_fit(self.title_font if row_h >= 64 else self.sec_font, headline.upper(), (250, 250, 255), 560), (nx, rr.y + oy[3]))
            ranks = "  |  ".join(
                " & ".join(
                    (f"[{st.brand_short(st.brand_of(w))}] " if len(st.brands) > 1 else "") + st.rank_label(w)
                    for w in s
                )
                for s in sides
            )
            surf.blit(_render_fit(self.badge_font, ranks, THEME["dim"], 560), (nx, rr.y + oy[4]))
            if done:
                res = f"WINNER: {m.get('winner_name', '')} • {str(m.get('finish_reason', '')).upper()}"
                if m.get("title_change"):
                    res += " • NEW CHAMPION!"
                surf.blit(_render_fit(self.small_font, res.upper(), THEME["live"], 560), (nx, rr.y + oy[5]))
            else:
                surf.blit(_render_fit(self.small_font, st.control_label(m).upper(), (255, 190, 120) if m.get("control") != "SIM" else THEME["dim"], 560), (nx, rr.y + oy[5]))
            rx = rr.right - 196
            if done:
                stars = float(m.get("stars", 0.0))
                draw_star_rating(surf, rx, rr.y + 10, stars, star_sz=15, gap=3)
                surf.blit(_render_fit(self.small_font, f"{stars:.2f}/5 {grade_for_stars(stars)}", THEME["gold"], 184), (rx, rr.y + 32))
            elif st.is_prebooking:
                pr = pygame.Rect(rx + 16, rr.y + (row_h - 28) // 2, 160, 28)
                draw_slant(surf, pr, (16, 34, 46), 8)
                draw_slant(surf, pr, (92, 214, 255), 8, width=1)
                pl = self.row_font.render("PRE-BOOKED", True, (136, 232, 255))
                surf.blit(pl, pl.get_rect(center=pr.center))
            else:
                pr = pygame.Rect(rx + 16, rr.y + (row_h - 28) // 2, 160, 28)
                p_on = sel or self._hovered(pr)
                if p_on:
                    draw_slant(surf, pr, accent, 8)
                else:
                    draw_slant(surf, pr, (0, 0, 0), 8, alpha=160)
                    draw_slant(surf, pr, (72, 74, 88), 8, width=1)
                lbl = "PLAY LIVE" if m.get("control") != "SIM" else "SIMULATE"
                pl = self.row_font.render(lbl, True, (255, 255, 255) if p_on else THEME["dim"])
                self._hit(pr, "run", idx)
                surf.blit(pl, (pr.centerx - pl.get_width() // 2, pr.centery - pl.get_height() // 2))
        tip = ("CLICK a bout to select it  •  click its match type (or LEFT/RIGHT) to change it  •  click a portrait (or 1-4) to choose competitors"
               "  •  PLAY LIVE / SIMULATE (or ENTER) runs it  •  TAB: next view  •  ESC / right-click: " + ("Calendar" if st.is_prebooking else "Home"))
        surf.blit(_render_fit(self.badge_font, tip, THEME["faint"], WINDOW_W - 48), (26, WINDOW_H - 66))
        end_btn = ("DONE -> CALENDAR", "ESC", pygame.K_ESCAPE, True) if st.is_prebooking else ("FINISH SHOW", "N  NEXT SHOW", pygame.K_n, True)
        self._draw_toolbar(surf, [
            ("COMPETITORS", "F / 1-4", pygame.K_f, True),
            ("MATCH TYPE", "LEFT / RIGHT", pygame.K_RIGHT, False),
            ("TITLE", "T", pygame.K_t, False),
            ("CONTROL", "C  SIM / PLAY / 2P", pygame.K_c, False),
            ("WINNER", "V  BOOKED RESULT", pygame.K_v, False),
            ("SIM BOUT", "X", pygame.K_x, False),
            ("REMOVE", "L / DEL", pygame.K_l, False),
            ("ADD BOUT", "O / INS", pygame.K_o, False),
            ("AUTO-BOOK", "B  WHOLE CARD", pygame.K_b, False),
            ("ARENA", "R", pygame.K_r, False),
            ("TV / PPV", "P", pygame.K_p, False),
            ("CPU", f"D  {st.ai_difficulty}", pygame.K_d, False),
            end_btn,
        ], accent)

    def _draw_rankings(self, surf: pygame.Surface, accent) -> None:
        st = self.state
        cols = self.rank_columns()
        self.rank_col_key()
        col_w = (WINDOW_W - 48 - 10 * (len(cols) - 1)) // len(cols)
        top = 114
        list_rows = 12
        for ci, col in enumerate(cols):
            active = ci == self.rank_col
            cr = pygame.Rect(24 + ci * (col_w + 10), top, col_w, 452)
            self._hit(cr, "rank_col", ci)
            draw_panel(surf, cr, accent=accent if active else (70, 72, 86))
            if active:
                pygame.draw.rect(surf, accent, cr, 1)
            surf.blit(_render_fit(display_font(17), f"{BELT_NAMES[col]} {'TEAMS' if col == 'TAG' else 'DIVISION'}".upper(), THEME["text"] if active else THEME["dim"], cr.w - 20), (cr.x + 12, cr.y + 7))
            champ = st.champion_of(col)
            chr_ = pygame.Rect(cr.x + 8, cr.y + 32, cr.w - 16, 44)
            _glass(surf, chr_, (46, 38, 16), (16, 14, 10))
            pygame.draw.rect(surf, THEME["gold"], (chr_.x, chr_.bottom - 2, chr_.w, 2))
            draw_championship_belt(surf, pygame.Rect(chr_.x + 4, chr_.y + 8, 56, 26), col, unlocked=True)
            surf.blit(self.badge_font.render("CHAMPION", True, THEME["gold"]), (chr_.x + 66, chr_.y + 5))
            surf.blit(_render_fit(self.row_font, side_label(champ).upper(), (255, 255, 255), chr_.w - 74), (chr_.x + 66, chr_.y + 19))
            entries = self._rank_entries(col)
            start = max(0, self.rank_cursor - list_rows + 1) if active else 0
            for ri, wid in enumerate(entries[start:start + list_rows]):
                rank_i = start + ri
                ry = cr.y + 84 + ri * 28
                sel = active and rank_i == self.rank_cursor
                rr = pygame.Rect(cr.x + 8, ry, cr.w - 16, 26)
                self._hit(rr, "rank_row", (ci, rank_i))
                if not sel and self._hovered(rr):
                    draw_slant(surf, rr, (255, 255, 255), 6, alpha=26)
                if sel:
                    draw_select_bar(surf, rr, accent, self.anim_time, skew=6, reduced=True)
                if col == "TAG":
                    label = side_label(st.tag_rankings[rank_i])
                    pop = sum(int(st.wrestlers.get(w, {}).get("pop", 0)) for w in st.tag_rankings[rank_i]) // 2
                else:
                    label = _name(wid)
                    pop = int(st.wrestlers.get(wid, {}).get("pop", 0))
                num_c = THEME["select_text"] if sel else (THEME["gold"] if rank_i < 5 else THEME["dim"])
                surf.blit(self.row_font.render(f"#{rank_i + 1}", True, num_c), (rr.x + 14, rr.y + 5))
                surf.blit(_render_fit(self.row_font, label.upper(), THEME["select_text"] if sel else THEME["text"], rr.w - 116), (rr.x + 46, rr.y + 5))
                surf.blit(self.badge_font.render(f"POP {pop}", True, (60, 62, 74) if sel else (140, 210, 255)), (rr.right - 58, rr.y + 7))
            if len(entries) > list_rows:
                more = f"{len(entries)} RANKED  •  SCROLL: WHEEL OR UP/DOWN"
                surf.blit(self.badge_font.render(more, True, THEME["faint"]), (cr.x + 12, cr.bottom - 16))

        # Selected wrestler dossier
        wid = self.selected_rank_id()
        dr = pygame.Rect(24, 574, WINDOW_W - 48, 88)
        draw_panel(surf, dr, accent=accent)
        if wid:
            ids = st.tag_rankings[self.rank_cursor] if self.rank_col_key() == "TAG" and st.tag_rankings else [wid]
            for i, w in enumerate(ids):
                self._portrait(surf, w, dr.x + 10 + i * 40, dr.y + 10)
            x0 = dr.x + 20 + len(ids) * 40
            for i, w in enumerate(ids):
                s = st.wrestlers.get(w, {})
                rivals = sorted(((b if a == w else a, h) for a, b, h in st.top_rivalries(50) if w in (a, b)), key=lambda t: -t[1])[:2]
                riv_s = ", ".join(f"{_name(r)} ({h})" for r, h in rivals) or "NONE"
                line = (
                    f"{_name(w)}  •  {st.rank_label(w)}  •  REC {st.record_str(w)}  •  POP {s.get('pop', 0)}"
                    f"  •  MOMENTUM {int(s.get('mom', 0)):+d}  •  RIVALS: {riv_s}"
                )
                surf.blit(_render_fit(self.row_font, line.upper(), THEME["text"], dr.right - x0 - 12), (x0, dr.y + 12 + i * 22))
        tip = "CLICK a wrestler to select (or arrows)  •  TAB: next view  •  ESC / right-click: Home"
        surf.blit(_render_fit(self.badge_font, tip, THEME["faint"], dr.w - 20), (dr.x + 10, dr.bottom - 18))
        self._draw_toolbar(surf, [
            ("MOVE UP", "Q", pygame.K_q, False),
            ("MOVE DOWN", "E", pygame.K_e, False),
            ("SWITCH DIVISION", "M  NEXT DIVISION", pygame.K_m, False),
            ("AWARD TITLE", "G", pygame.K_g, True),
            (f"WCW TITLE: {'ON' if 'WCW' in st.enabled_titles else 'OFF'}",
             "C  CLICK TO RETIRE" if "WCW" in st.enabled_titles else "C  CLICK TO ADD", pygame.K_c, False),
            (f"nWo TITLE: {'ON' if 'NWO' in st.enabled_titles else 'OFF'}",
             "N  CLICK TO RETIRE" if "NWO" in st.enabled_titles else "N  CLICK TO ADD", pygame.K_n, False),
            ("RE-IMPORT CAREER", "I  PRESS TWICE", pygame.K_i, False),
        ], accent, y=WINDOW_H - 50)

    def _draw_picker(self, surf: pygame.Surface, accent) -> None:
        st = self.state
        m = st.matches[self.picker_slot]
        ids = list(m["roster_ids"])
        n = len(ids)
        self.picker_pos = max(0, min(n - 1, self.picker_pos))
        champ = st.champion_of(str(m["title"])) if m.get("title") else []

        dim = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 215))
        surf.blit(dim, (0, 0))
        pr = pygame.Rect(70, 40, WINDOW_W - 140, WINDOW_H - 80)
        draw_panel(surf, pr, accent=accent)
        pygame.draw.rect(surf, accent, (pr.x, pr.y, 6, pr.h))

        title_s = f"{BELT_NAMES[m['title']]} TITLE  •  " if m.get("title") else ""
        surf.blit(display_font(32).render("CHOOSE COMPETITORS", True, THEME["text"]), (pr.x + 22, pr.y + 8))
        sub = f"BOUT #{self.picker_slot + 1}  {m.get('slot_label', '')}  •  {m['match_mode']}  •  {title_s}{st.show.get('name', '')}"
        surf.blit(_render_fit(self.small_font, sub.upper(), accent, pr.w - 380), (pr.x + 24, pr.y + 52))
        done_r = pygame.Rect(pr.right - 150, pr.y + 16, 128, 34)
        if self._hovered(done_r):
            draw_slant(surf, done_r, THEME["select"], 10)
            dt = self.row_font.render("DONE", True, THEME["select_text"])
        else:
            draw_slant(surf, done_r, accent, 10)
            dt = self.row_font.render("DONE", True, (255, 255, 255))
        surf.blit(dt, dt.get_rect(center=done_r.center))
        self._hit(done_r, "pk_close")

        # Spots in this bout
        sides = match_sides(m["match_mode"], ids)
        chip_w = min(250, (pr.w - 44 - 12 * (n - 1)) // n)
        cy = pr.y + 76
        pos_i = 0
        for si, side in enumerate(sides):
            for k, wid in enumerate(side):
                cr = pygame.Rect(pr.x + 22 + pos_i * (chip_w + 12), cy, chip_w, 52)
                on = pos_i == self.picker_pos
                locked = wid in champ
                _glass(surf, cr, (50, 52, 66) if on else (26, 27, 34), (16, 16, 20))
                pygame.draw.rect(surf, THEME["select"] if on else (THEME["gold"] if locked else (56, 58, 72)), cr, 2 if on else 1)
                if on:
                    pygame.draw.rect(surf, accent, (cr.x, cr.bottom - 4, cr.w, 4))
                self._portrait(surf, wid, cr.x + 8, cr.y + 9)
                side_s = (f"TEAM {'AB'[si]} • #{k + 1}" if m["match_mode"] == "TAG TEAM" else f"SPOT {pos_i + 1}") + ("  •  CHAMPION (LOCKED)" if locked else "")
                surf.blit(_render_fit(self.badge_font, side_s, THEME["gold"] if locked else THEME["dim"], cr.w - 56), (cr.x + 50, cr.y + 8))
                surf.blit(_render_fit(self.row_font, _name(wid).upper(), (255, 255, 255), cr.w - 56), (cr.x + 50, cr.y + 24))
                self._hit(cr, "pk_pos", pos_i)
                pos_i += 1

        # Filters
        fx, fy = pr.x + 22, pr.y + 140
        surf.blit(self.small_font.render("SHOW:", True, THEME["dim"]), (fx, fy + 6))
        fx += 50
        for f in self.picker_filters():
            if f == "FREE":
                lbl = "NOT BOOKED"
            elif f == "ALL":
                lbl = "ALL"
            elif f.startswith("BRAND:"):
                lbl = st.brand_short(f.split(":", 1)[1])
            else:
                lbl = f"{BELT_SHORT.get(f, f)} DIV"
            on = f == self.picker_filter
            t = self.small_font.render(lbl, True, THEME["select_text"] if on else THEME["text"])
            r = pygame.Rect(fx, fy, t.get_width() + 18, 26)
            if on:
                draw_slant(surf, r, THEME["select"], 7)
            else:
                draw_slant(surf, r, (255, 255, 255) if self._hovered(r) else (0, 0, 0), 7, alpha=40 if self._hovered(r) else 150)
                draw_slant(surf, r, (62, 64, 78), 7, width=1)
            surf.blit(t, t.get_rect(center=r.center))
            self._hit(r, "pk_filter", f)
            fx = r.right + 6
        cur_wid = ids[self.picker_pos]
        surf.blit(_render_fit(self.small_font, f"FILLING SPOT {self.picker_pos + 1}: CURRENTLY {_name(cur_wid).upper()}", THEME["gold"], 420),
                  (pr.right - 440, fy + 6))

        # Roster grid
        entries = self.picker_entries()
        self.picker_cursor = max(0, min(max(0, len(entries) - 1), self.picker_cursor))
        gx, gy = pr.x + 22, pr.y + 178
        cw = (pr.w - 44 - 10 * (PICKER_COLS - 1)) // PICKER_COLS
        ch = 62
        cur_row = self.picker_cursor // PICKER_COLS
        start_row = max(0, cur_row - PICKER_ROWS + 1)
        visible = entries[start_row * PICKER_COLS:(start_row + PICKER_ROWS) * PICKER_COLS]
        if not entries:
            surf.blit(self.row_font.render("NOBODY MATCHES THIS FILTER", True, THEME["dim"]), (gx, gy + 10))
        for i, wid in enumerate(visible):
            gi = start_row * PICKER_COLS + i
            r = pygame.Rect(gx + (i % PICKER_COLS) * (cw + 10), gy + (i // PICKER_COLS) * (ch + 8), cw, ch)
            in_bout = wid in ids
            elsewhere = st.booked_slot_of(wid, exclude_slot=self.picker_slot)
            blocked = elsewhere >= 0 or (wid in champ and wid != cur_wid)
            sel = gi == self.picker_cursor
            hov = self._hovered(r)
            if blocked:
                _glass(surf, r, (18, 18, 22), (10, 10, 12))
            else:
                _glass(surf, r, (48, 50, 64) if (sel or hov) else (28, 29, 37), (14, 14, 18))
            bd = THEME["select"] if sel else (THEME["live"] if in_bout else (50, 52, 64))
            pygame.draw.rect(surf, bd, r, 2 if (sel or in_bout) else 1)
            if sel:
                pygame.draw.rect(surf, accent, (r.x, r.bottom - 4, r.w, 4))
            head = self._pick_heads.get(wid)
            if head is not None:
                if blocked:
                    head = head.copy()
                    head.fill((90, 90, 100), special_flags=pygame.BLEND_RGB_MULT)
                surf.blit(head, (r.x + 7, r.y + 7))
            ent = ROSTER_BY_ID.get(wid, ROSTER[0])
            pygame.draw.rect(surf, ent["color"], (r.x + 7, r.y + 7, 48, 48), 1)
            tx = r.x + 62
            surf.blit(_render_fit(self.row_font, _name(wid).upper(), (110, 112, 124) if blocked else (250, 250, 255), r.right - tx - 8), (tx, r.y + 6))
            b_tag = f"[{st.brand_short(st.brand_of(wid))}] " if len(st.brands) > 1 else ""
            surf.blit(_render_fit(self.badge_font, f"{b_tag}{st.rank_label(wid)}", THEME["gold"] if st.belts_held_by(wid) else (150, 176, 210), r.right - tx - 8), (tx, r.y + 24))
            stw = st.wrestlers.get(wid, {})
            if in_bout:
                tag, tcol = ("IN THIS BOUT" if wid != cur_wid else "IN THIS SPOT"), THEME["live"]
            elif elsewhere >= 0:
                tag, tcol = f"BOOKED IN BOUT #{elsewhere + 1}", (232, 120, 110)
            else:
                tag, tcol = f"POP {stw.get('pop', 0)}  •  {st.record_str(wid)}  •  MOM {int(stw.get('mom', 0)):+d}", THEME["dim"]
            surf.blit(_render_fit(self.badge_font, tag, tcol, r.right - tx - 8), (tx, r.y + 40))
            self._hit(r, "pk_pick", wid)
        if len(entries) > PICKER_ROWS * PICKER_COLS:
            more = f"{len(entries)} WRESTLERS  •  SCROLL WITH ARROWS / WHEEL"
            surf.blit(self.badge_font.render(more, True, THEME["faint"]), (gx, pr.bottom - 50))
        tip = ("CLICK a wrestler to put them in the highlighted spot (already in this bout = swap)  •  CLICK a spot above to change which one you're filling"
               "  •  Keys: arrows + ENTER, Q/E or 1-4 spot, F filter, ESC done")
        surf.blit(_render_fit(self.badge_font, tip, THEME["faint"], pr.w - 44), (pr.x + 22, pr.bottom - 28))

    def _draw_history(self, surf: pygame.Surface, accent) -> None:
        st = self.state
        lr = pygame.Rect(24, 114, 760, 552)
        rr = pygame.Rect(lr.right + 12, 114, WINDOW_W - 48 - lr.w - 12, 552)
        for r, ttl in ((lr, "SHOW HISTORY"), (rr, "TITLE HISTORY")):
            draw_panel(surf, r, accent=accent)
            surf.blit(display_font(20).render(ttl, True, THEME["text"]), (r.x + 12, r.y + 6))
        shows = list(reversed(st.history))
        if not shows:
            surf.blit(self.row_font.render("NO SHOWS IN THE BOOKS YET — FINISH A SHOW WITH [N]", True, THEME["dim"]), (lr.x + 14, lr.y + 40))
        y = lr.y + 36
        for e in shows[self.hist_scroll:]:
            block_h = 22 + 15 * min(4, len(e.get("results", [])))
            if y + block_h > lr.bottom - 6:
                break
            tag = "PPV" if e.get("is_ppv") else "TV"
            head = f"Y{e.get('year')} W{e.get('week')} • {tag} • {e.get('name')} @ {e.get('arena')} • {float(e.get('rating', 0)):.2f}/5 • {e.get('audience', '')}"
            pygame.draw.rect(surf, THEME["gold"] if e.get("is_ppv") else accent, (lr.x + 8, y + 2, 3, block_h - 6))
            surf.blit(_render_fit(self.row_font, head.upper(), THEME["gold"] if e.get("is_ppv") else THEME["text"], lr.w - 28), (lr.x + 16, y))
            for i, res in enumerate(e.get("results", [])[-4:]):
                surf.blit(_render_fit(self.badge_font, res, THEME["dim"], lr.w - 44), (lr.x + 30, y + 20 + i * 15))
            y += block_h + 6
        y = rr.y + 36
        for t in reversed(st.title_history):
            if y > rr.bottom - 36:
                break
            surf.blit(_render_fit(self.row_font, f"{BELT_NAMES.get(t.get('belt'), t.get('belt'))}: {t.get('names', '')}".upper(), (255, 236, 196), rr.w - 24), (rr.x + 12, y))
            surf.blit(_render_fit(self.badge_font, f"Y{t.get('year')} W{t.get('week')} • {t.get('show', '')} • {t.get('how', '')}", THEME["dim"], rr.w - 24), (rr.x + 12, y + 17))
            pygame.draw.line(surf, (40, 42, 52), (rr.x + 12, y + 32), (rr.right - 12, y + 32), 1)
            y += 36
        surf.blit(_render_fit(self.small_font, "SCROLL: Mouse Wheel or UP/DOWN  •  TAB or click a tab: Switch View  •  ESC / right-click: Home", THEME["faint"], WINDOW_W - 36), (24, WINDOW_H - 24))
