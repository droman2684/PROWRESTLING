"""Universe 2.0 data model (step 3): brands, show definitions, title records and the season calendar.

Pure data + helpers (no pygame). `BookingState` stores these in its v2 save:

  brands      [{id, name, short, colour}]                       roster lives on each superstar's "brand"
  titles      {belt_key: {name, belt_art, kind, brand, tier}}   belt_key matches champions / divisions
  show_defs   [{id, name, brands[], type, weekday, month, week_of_month, match_slots, arena}]
  season      48 weeks = 12 months x 4 weeks; weekly shows recur every week, PPVs once a month

Presets: WWF_ONLY, MONDAY_NIGHT_WAR (default for new universes) and INVASION.
"""

from __future__ import annotations

import copy
import random
from typing import Any, Callable

SEASON_WEEKS: int = 48
WEEKS_PER_MONTH: int = 4
MONTHS: tuple[str, ...] = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
MONTH_NAMES: tuple[str, ...] = (
    "JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE",
    "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER",
)
WEEKDAYS: tuple[str, ...] = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
DEFAULT_PRESET: str = "MONDAY_NIGHT_WAR"
PRESET_ORDER: tuple[str, ...] = ("MONDAY_NIGHT_WAR", "WWF_ONLY", "INVASION")

BRAND_COLOURS: tuple[tuple[str, tuple[int, int, int]], ...] = (
    ("RAW CRIMSON", (232, 62, 62)),
    ("NITRO BLUE", (60, 132, 236)),
    ("nWo SILVER", (210, 210, 210)),
    ("EXTREME PURPLE", (168, 76, 232)),
    ("CHAMPION GOLD", (248, 206, 56)),
    ("SMACKDOWN CYAN", (56, 198, 232)),
    ("EMERALD", (72, 212, 132)),
    ("HOT MAGENTA", (232, 62, 152)),
    ("BLAZE ORANGE", (248, 138, 48)),
)

EXTRA_BRAND_TEMPLATES: tuple[dict[str, Any], ...] = (
    {"id": "ECW", "name": "EXTREME CHAMPIONSHIP WRESTLING", "short": "ECW", "colour": (168, 76, 232)},
    {"id": "NWO", "name": "NEW WORLD ORDER", "short": "nWo", "colour": (210, 210, 210)},
    {"id": "WCW", "name": "WORLD CHAMPIONSHIP WRESTLING", "short": "WCW", "colour": (60, 132, 236)},
    {"id": "SD", "name": "SMACKDOWN!", "short": "SD!", "colour": (56, 198, 232)},
    {"id": "NWA", "name": "NATIONAL WRESTLING ALLIANCE", "short": "NWA", "colour": (248, 206, 56)},
    {"id": "AWA", "name": "AMERICAN WRESTLING ASSOCIATION", "short": "AWA", "colour": (72, 212, 132)},
)

BRAND_LIBRARY: dict[str, dict[str, Any]] = {
    "WWF": {"id": "WWF", "name": "WORLD WRESTLING FEDERATION", "short": "WWF", "colour": (232, 62, 62)},
    "WCW": {"id": "WCW", "name": "WORLD CHAMPIONSHIP WRESTLING", "short": "WCW", "colour": (60, 132, 236)},
    "NWO": {"id": "NWO", "name": "NEW WORLD ORDER", "short": "nWo", "colour": (210, 210, 210)},
    "ECW": {"id": "ECW", "name": "EXTREME CHAMPIONSHIP WRESTLING", "short": "ECW", "colour": (168, 76, 232)},
}

# Title records keyed by belt key (the same keys used for champions / divisions / belt images).
TITLE_LIBRARY: dict[str, dict[str, Any]] = {
    "WORLD": {"name": "WWF WORLD HEAVYWEIGHT", "belt_art": "WORLD", "kind": "singles", "tier": "world"},
    "IC": {"name": "WWF INTERCONTINENTAL", "belt_art": "IC", "kind": "singles", "tier": "midcard"},
    "TAG": {"name": "WWF WORLD TAG TEAM", "belt_art": "TAG", "kind": "tag", "tier": "tag"},
    "WCW": {"name": "WCW WORLD HEAVYWEIGHT", "belt_art": "WCW", "kind": "singles", "tier": "world"},
    "NWO": {"name": "nWo WORLD HEAVYWEIGHT", "belt_art": "NWO", "kind": "singles", "tier": "world"},
}


def _weekly(sid: str, name: str, brand: str, weekday: int, slots: int, arena: str) -> dict[str, Any]:
    return {"id": sid, "name": name, "brands": [brand], "type": "weekly", "weekday": weekday,
            "month": 0, "week_of_month": 0, "match_slots": slots, "arena": arena}


def _ppv(sid: str, name: str, brands: list[str], month: int, arena: str, slots: int = 7) -> dict[str, Any]:
    # PPVs run on the Sunday of the last week of their month
    return {"id": sid, "name": name, "brands": list(brands), "type": "ppv", "weekday": 6,
            "month": month, "week_of_month": WEEKS_PER_MONTH, "match_slots": slots, "arena": arena}


PRESETS: dict[str, dict[str, Any]] = {
    "WWF_ONLY": {
        "label": "WWF ONLY",
        "description": "One promotion. Raw on Mondays, Superstars on Saturdays, a WWF PPV every month.",
        "brands": ["WWF"],
        "titles": {"WORLD": "WWF", "IC": "WWF", "TAG": "WWF"},
        "rosters": {},  # everyone on the only brand
        "show_defs": [
            _weekly("RAW", "MONDAY NIGHT RAW", "WWF", 0, 5, "RAW ATTITUDE"),
            _weekly("SUPERSTARS", "WWF SUPERSTARS", "WWF", 5, 4, "CLASSIC WWF"),
            _ppv("RUMBLE", "ROYAL RUMBLE", ["WWF"], 1, "ROYAL RUMBLE"),
            _ppv("NOWAYOUT", "NO WAY OUT", ["WWF"], 2, "IN YOUR HOUSE"),
            _ppv("MANIA", "WRESTLEMANIA", ["WWF"], 3, "WRESTLEMANIA", 8),
            _ppv("BACKLASH", "BACKLASH", ["WWF"], 4, "IN YOUR HOUSE"),
            _ppv("IYH", "IN YOUR HOUSE", ["WWF"], 5, "IN YOUR HOUSE"),
            _ppv("KOTR", "KING OF THE RING", ["WWF"], 6, "CLASSIC WWF"),
            _ppv("FULLYLOADED", "FULLY LOADED", ["WWF"], 7, "RAW ATTITUDE"),
            _ppv("SUMMERSLAM", "SUMMERSLAM", ["WWF"], 8, "SUMMERSLAM", 8),
            _ppv("UNFORGIVEN", "UNFORGIVEN", ["WWF"], 9, "IN YOUR HOUSE"),
            _ppv("NOMERCY", "NO MERCY", ["WWF"], 10, "RAW ATTITUDE"),
            _ppv("SURVIVOR", "SURVIVOR SERIES", ["WWF"], 11, "SURVIVOR SERIES"),
            _ppv("ARMAGEDDON", "ARMAGEDDON", ["WWF"], 12, "CLASSIC WWF"),
        ],
    },
    "MONDAY_NIGHT_WAR": {
        "label": "MONDAY NIGHT WAR",
        "description": "WWF vs WCW. Raw and Nitro go head to head on Mondays; each brand has its own roster, titles and PPVs.",
        "brands": ["WWF", "WCW"],
        "titles": {"WORLD": "WWF", "IC": "WWF", "TAG": "WWF", "WCW": "WCW", "NWO": "WCW"},
        "rosters": {
            "WCW": [
                "flair", "sting", "hall", "nash", "ddp", "booker", "luger", "sid",
                "macho", "rude", "piper", "hollywood_hogan", "goldberg", "jarrett",
                "xpac", "goldust", "bossman", "anvil", "bulldog", "honky", "irs",
                "nailz", "mankind",
            ],
        },
        "show_defs": [
            _weekly("RAW", "MONDAY NIGHT RAW", "WWF", 0, 5, "RAW ATTITUDE"),
            _weekly("SUPERSTARS", "WWF SUPERSTARS", "WWF", 5, 4, "CLASSIC WWF"),
            _weekly("NITRO", "MONDAY NITRO", "WCW", 0, 5, "WCW NITRO"),
            _weekly("THUNDER", "THURSDAY THUNDER", "WCW", 3, 4, "WCW NITRO"),
            _ppv("RUMBLE", "ROYAL RUMBLE", ["WWF"], 1, "ROYAL RUMBLE"),
            _ppv("SUPERBRAWL", "SUPERBRAWL", ["WCW"], 2, "WCW NITRO"),
            _ppv("MANIA", "WRESTLEMANIA", ["WWF"], 3, "WRESTLEMANIA", 8),
            _ppv("STAMPEDE", "SPRING STAMPEDE", ["WCW"], 4, "WCW NITRO"),
            _ppv("GAB", "GREAT AMERICAN BASH", ["WCW"], 5, "STARRCADE"),
            _ppv("KOTR", "KING OF THE RING", ["WWF"], 6, "CLASSIC WWF"),
            _ppv("BEACH", "BASH AT THE BEACH", ["WCW"], 7, "WCW NITRO"),
            _ppv("SUMMERSLAM", "SUMMERSLAM", ["WWF"], 8, "SUMMERSLAM", 8),
            _ppv("IYH", "IN YOUR HOUSE", ["WWF"], 9, "IN YOUR HOUSE"),
            _ppv("HAVOC", "HALLOWEEN HAVOC", ["WCW"], 10, "HALLOWEEN HAVOC"),
            _ppv("SURVIVOR", "SURVIVOR SERIES", ["WWF", "WCW"], 11, "SURVIVOR SERIES", 8),
            _ppv("STARRCADE", "STARRCADE", ["WCW"], 12, "STARRCADE", 8),
        ],
    },
    "INVASION": {
        "label": "INVASION",
        "description": "Three brands: WWF, WCW and the nWo, each with its own roster, weekly show and world title.",
        "brands": ["WWF", "WCW", "NWO"],
        "titles": {"WORLD": "WWF", "IC": "WWF", "TAG": "WWF", "WCW": "WCW", "NWO": "NWO"},
        "rosters": {
            "WCW": [
                "flair", "sting", "ddp", "booker", "luger", "rude", "piper",
                "goldberg", "goldust", "bulldog", "anvil", "mankind", "honky", "nailz",
            ],
            "NWO": [
                "hall", "nash", "macho", "sid", "dibiase", "hollywood_hogan",
                "xpac", "jarrett", "irs", "bossman", "perfect",
            ],
        },
        "show_defs": [
            _weekly("RAW", "MONDAY NIGHT RAW", "WWF", 0, 5, "RAW ATTITUDE"),
            _weekly("NITRO", "MONDAY NITRO", "WCW", 0, 5, "WCW NITRO"),
            _weekly("NWOTHUNDER", "nWo THUNDER", "NWO", 3, 4, "ECW ARENA"),
            _ppv("RUMBLE", "ROYAL RUMBLE", ["WWF"], 1, "ROYAL RUMBLE"),
            _ppv("SOULEDOUT", "SOULED OUT", ["NWO"], 2, "ECW ARENA"),
            _ppv("MANIA", "WRESTLEMANIA", ["WWF"], 3, "WRESTLEMANIA", 8),
            _ppv("STAMPEDE", "SPRING STAMPEDE", ["WCW"], 4, "WCW NITRO"),
            _ppv("IYH", "IN YOUR HOUSE", ["WWF"], 5, "IN YOUR HOUSE"),
            _ppv("GAB", "GREAT AMERICAN BASH", ["WCW", "NWO"], 6, "STARRCADE"),
            _ppv("BEACH", "BASH AT THE BEACH", ["WCW"], 7, "WCW NITRO"),
            _ppv("SUMMERSLAM", "SUMMERSLAM", ["WWF"], 8, "SUMMERSLAM", 8),
            _ppv("FALLBRAWL", "FALL BRAWL", ["NWO"], 9, "ECW ARENA"),
            _ppv("HAVOC", "HALLOWEEN HAVOC", ["WCW"], 10, "HALLOWEEN HAVOC"),
            _ppv("SURVIVOR", "SURVIVOR SERIES", ["WWF", "WCW", "NWO"], 11, "SURVIVOR SERIES", 8),
            _ppv("STARRCADE", "STARRCADE", ["WCW", "NWO"], 12, "STARRCADE", 8),
        ],
    },
}


# ----------------------------------------------------------------------------- calendar maths

def month_of_week(week: int) -> int:
    """1-based month (1..12) for a 1-based season week (1..48)."""
    w = (max(1, int(week)) - 1) % SEASON_WEEKS
    return w // WEEKS_PER_MONTH + 1


def week_of_month(week: int) -> int:
    w = (max(1, int(week)) - 1) % SEASON_WEEKS
    return w % WEEKS_PER_MONTH + 1


def week_label(week: int) -> str:
    return f"{MONTHS[month_of_week(week) - 1]} WK {week_of_month(week)}"


def events_for_week(show_defs: list[dict[str, Any]], week: int) -> list[dict[str, Any]]:
    """Every show that airs in a given season week, in broadcast order (weekday, then weekly before PPV)."""
    m, wom = month_of_week(week), week_of_month(week)
    out = []
    for sd in show_defs:
        if sd.get("type") == "ppv":
            if int(sd.get("month", 0)) == m and int(sd.get("week_of_month", WEEKS_PER_MONTH)) == wom:
                out.append({"week": week, "weekday": int(sd.get("weekday", 6)), "show_id": sd["id"], "is_ppv": True})
        else:
            out.append({"week": week, "weekday": int(sd.get("weekday", 0)), "show_id": sd["id"], "is_ppv": False})
    out.sort(key=lambda e: (e["weekday"], 1 if e["is_ppv"] else 0, e["show_id"]))
    return out


def build_season_calendar(show_defs: list[dict[str, Any]], season_weeks: int = SEASON_WEEKS) -> list[dict[str, Any]]:
    """Whole-season list of events: [{week, weekday, show_id, is_ppv}] sorted by date."""
    cal: list[dict[str, Any]] = []
    for wk in range(1, season_weeks + 1):
        cal.extend(events_for_week(show_defs, wk))
    return cal


def show_def(show_defs: list[dict[str, Any]], show_id: str) -> dict[str, Any] | None:
    return next((s for s in show_defs if s.get("id") == show_id), None)


# ----------------------------------------------------------------------------- presets -> universe data

def preset_data(preset: str) -> dict[str, Any]:
    """Deep copy of a preset's brands / titles / show defs (safe to mutate and store in a save)."""
    p = PRESETS.get(preset, PRESETS[DEFAULT_PRESET])
    brands = [copy.deepcopy(BRAND_LIBRARY[b]) for b in p["brands"]]
    for b in brands:
        b["colour"] = list(b["colour"])
    titles = {}
    for key, brand in p["titles"].items():
        rec = copy.deepcopy(TITLE_LIBRARY[key])
        rec["brand"] = brand
        titles[key] = rec
    return {
        "preset": preset if preset in PRESETS else DEFAULT_PRESET,
        "brands": brands,
        "titles": titles,
        "show_defs": copy.deepcopy(p["show_defs"]),
        "rosters": copy.deepcopy(p["rosters"]),
    }


def assign_brands(roster_ids: list[str], preset: str) -> dict[str, str]:
    """wrestler id -> brand id for a preset (named roster lists first, everyone else to the first brand)."""
    p = PRESETS.get(preset, PRESETS[DEFAULT_PRESET])
    first = p["brands"][0]
    out = {wid: first for wid in roster_ids}
    for brand, ids in p["rosters"].items():
        for wid in ids:
            if wid in out:
                out[wid] = brand
    return out


def default_alignment(roster_entry: dict[str, Any]) -> str:
    a = str(roster_entry.get("alignment", "face")).lower()
    return a if a in ("face", "heel", "tweener") else "face"


def legacy_show_defs() -> list[dict[str, Any]]:
    """Show definitions for a migrated v1 universe: the WWF-only preset (single brand)."""
    return copy.deepcopy(PRESETS["WWF_ONLY"]["show_defs"])


# ----------------------------------------------------------------------------- schedule cursor & month helpers

def schedule_key(year: int, week: int, show_id: str) -> str:
    """Canonical key for a specific scheduled show instance (e.g. '1:4:RUMBLE')."""
    return f"{int(year)}:{int(week)}:{str(show_id)}"


def events_for_month(show_defs: list[dict[str, Any]], month: int) -> list[dict[str, Any]]:
    """Every show airing across the 4 weeks of a 1-based month (1..12)."""
    m = max(1, min(12, int(month)))
    start_wk = (m - 1) * WEEKS_PER_MONTH + 1
    out: list[dict[str, Any]] = []
    for wk in range(start_wk, start_wk + WEEKS_PER_MONTH):
        out.extend(events_for_week(show_defs, wk))
    return out


def current_event(show_defs: list[dict[str, Any]], week: int, event_idx: int) -> dict[str, Any]:
    """Resolve the active broadcast event at (week, event_idx), with a safe fallback."""
    evs = events_for_week(show_defs, week)
    if evs:
        idx = max(0, min(len(evs) - 1, int(event_idx)))
        ev = dict(evs[idx])
        ev["event_idx"] = idx
        return ev
    if show_defs:
        sd = show_defs[0]
        return {"week": week, "weekday": int(sd.get("weekday", 0)), "show_id": str(sd["id"]),
                "is_ppv": sd.get("type") == "ppv", "event_idx": 0}
    return {"week": week, "weekday": 0, "show_id": "RAW", "is_ppv": False, "event_idx": 0}


def next_event_cursor(
    show_defs: list[dict[str, Any]],
    year: int,
    week: int,
    event_idx: int,
    season_weeks: int = SEASON_WEEKS,
) -> tuple[int, int, int]:
    """Advance (year, week, event_idx) to the next scheduled show in the season calendar."""
    evs = events_for_week(show_defs, week)
    if event_idx + 1 < len(evs):
        return year, week, event_idx + 1
    y, w = int(year), int(week)
    for _ in range(max(1, season_weeks)):
        w += 1
        if w > season_weeks:
            w = 1
            y += 1
        if events_for_week(show_defs, w):
            return y, w, 0
    return y, w, 0


def compare_dates(
    y0: int, w0: int, idx0: int,
    y1: int, w1: int, idx1: int,
) -> int:
    """Compare two calendar cursors: -1 if before, 0 if equal, +1 if after."""
    a, b = (int(y0), int(w0), int(idx0)), (int(y1), int(w1), int(idx1))
    return -1 if a < b else (1 if a > b else 0)


def event_index_of(show_defs: list[dict[str, Any]], week: int, show_id: str) -> int:
    evs = events_for_week(show_defs, week)
    for i, ev in enumerate(evs):
        if ev["show_id"] == show_id:
            return i
    return 0


def count_events_until(
    show_defs: list[dict[str, Any]],
    y0: int, w0: int, idx0: int,
    y1: int, w1: int, target_show_id: str | None = None,
    season_weeks: int = SEASON_WEEKS,
    limit: int = 300,
) -> int:
    """How many shows must be simulated to reach (y1, w1, target_show_id)."""
    t_idx = event_index_of(show_defs, w1, target_show_id) if target_show_id else 0
    if compare_dates(y0, w0, idx0, y1, w1, t_idx) >= 0:
        return 0
    y, w, idx = int(y0), int(w0), int(idx0)
    steps = 0
    while steps < limit and compare_dates(y, w, idx, y1, w1, t_idx) < 0:
        y, w, idx = next_event_cursor(show_defs, y, w, idx, season_weeks=season_weeks)
        steps += 1
    return steps


# ----------------------------------------------------------------------------- snake brand draft

class BrandDraft:
    """Interactive / auto-resolvable snake draft splitting the full roster across brands."""

    def __init__(self, brand_ids: list[str], pool: list[str], seed: int = 1997) -> None:
        self.brand_ids: list[str] = list(brand_ids)
        self.pool: list[str] = list(pool)
        self.picks: dict[str, list[str]] = {b: [] for b in self.brand_ids}
        self.pick_log: list[dict[str, Any]] = []
        self.pick_num: int = 0
        self.seed: int = int(seed)
        self.finished: bool = len(self.pool) == 0 or len(self.brand_ids) == 0

    @property
    def total_picks(self) -> int:
        return len(self.pool) + len(self.pick_log)

    def current_round(self) -> int:
        if not self.brand_ids:
            return 1
        return self.pick_num // len(self.brand_ids) + 1

    def current_brand(self) -> str:
        if not self.brand_ids:
            return ""
        n = len(self.brand_ids)
        rnd = self.pick_num // n
        pos = self.pick_num % n
        return self.brand_ids[n - 1 - pos] if (rnd % 2 == 1) else self.brand_ids[pos]

    def pick(self, wid: str) -> tuple[bool, str]:
        if self.finished or not self.brand_ids:
            return False, "DRAFT IS ALREADY COMPLETE"
        if wid not in self.pool:
            return False, "SUPERSTAR ALREADY DRAFTED"
        b = self.current_brand()
        rnd = self.current_round()
        self.pool.remove(wid)
        self.picks[b].append(wid)
        self.pick_log.append({"pick": self.pick_num + 1, "round": rnd, "brand": b, "wid": wid})
        self.pick_num += 1
        self.finished = len(self.pool) == 0
        return True, b

    def auto_pick(
        self,
        score_fn: Callable[[str], float] | None = None,
        rng: random.Random | None = None,
    ) -> str | None:
        if self.finished or not self.pool:
            return None
        r = rng or random.Random(self.seed + self.pick_num * 97)
        ranked = sorted(self.pool, key=lambda w: -(score_fn(w) if score_fn else 0.0))
        top_k = ranked[: min(3, len(ranked))]
        chosen = r.choice(top_k) if len(top_k) > 1 else top_k[0]
        ok, _ = self.pick(chosen)
        return chosen if ok else None

    def auto_finish(
        self,
        score_fn: Callable[[str], float] | None = None,
        rng: random.Random | None = None,
    ) -> int:
        r = rng or random.Random(self.seed + 503)
        n = 0
        while not self.finished:
            if self.auto_pick(score_fn=score_fn, rng=r) is None:
                break
            n += 1
        return n

    def assignment_map(self) -> dict[str, str]:
        out: dict[str, str] = {}
        for b, wids in self.picks.items():
            for w in wids:
                out[w] = b
        return out
