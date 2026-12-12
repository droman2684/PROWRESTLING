"""Federation Mode — 3D Booker & Playable Calendar Campaign Engine.

Calendar structure:
  - 12 months per year, 4 weeks per month (Weeks 1..4).
  - Every Week (1..4) has a MONDAY WEEKLY SHOW with 3 booked matches.
  - Every Month's Week 4 also has a SATURDAY PAY-PER-VIEW with 4 booked matches.
  - Exact 12 Monthly Pay-Per-Views (Months 1..12):
      1. Royal Rumble           (20-Man Royal Rumble -> WrestleMania World Title Shot!)
      2. Elimination Chamber
      3. WrestleMania           (Auto-books Royal Rumble Winner's World Heavyweight Title Shot!)
      4. Spring Stampede
      5. King of the Ring
      6. The Great American Bash
      7. Bash at the Beach
      8. SummerSlam
      9. Fall Brawl WarGames
     10. Halloween Havoc
     11. Survivor Series
     12. Starrcade

Championships:
  - World Heavyweight Championship ("world")
  - Intercontinental Championship ("ic")

The user is the Booker:
  - Customize any match on the card (match type, wrestlers, title on the line, or Auto-Book).
  - Compete in ANY match on the card (play as Side A or Side B, watch CPU vs CPU in 3D, or Quick-Sim).
  - Persistent JSON save (`federation_3d_save.json`).
"""
from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import random
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[1]
SAVE_FILENAME = "federation_3d_save.json"

WEEKLY_SHOW_NAME = "MONDAY NIGHT WRESTLING"
WEEKLY_MATCH_COUNT = 3
PPV_MATCH_COUNT = 4
WEEKS_PER_MONTH = 4

# Exact 12 monthly Pay-Per-Views in chronological order (Month 1 .. Month 12)
PPV_CALENDAR: tuple[dict[str, Any], ...] = (
    {"month": 1,  "name": "ROYAL RUMBLE",            "ring": "wwf", "theme_mode": "rumble",  "tagline": "20 MEN ENTER  •  WINNER HEADLINES WRESTLEMANIA"},
    {"month": 2,  "name": "ELIMINATION CHAMBER",     "ring": "wwf", "theme_mode": "cage",    "tagline": "NO ESCAPE ON THE ROAD TO WRESTLEMANIA"},
    {"month": 3,  "name": "WRESTLEMANIA",            "ring": "wwf", "theme_mode": "singles", "tagline": "THE GRANDEST STAGE OF THEM ALL"},
    {"month": 4,  "name": "SPRING STAMPEDE",         "ring": "wcw", "theme_mode": "fca",     "tagline": "WILD BRAWLS  •  FALLS COUNT ANYWHERE"},
    {"month": 5,  "name": "KING OF THE RING",        "ring": "wwf", "theme_mode": "singles", "tagline": "CROWN THE SOVEREIGN OF THE SQUARED CIRCLE"},
    {"month": 6,  "name": "THE GREAT AMERICAN BASH", "ring": "wcw", "theme_mode": "nodq",    "tagline": "STARS, STRIPES & NO RULES"},
    {"month": 7,  "name": "BASH AT THE BEACH",       "ring": "wcw", "theme_mode": "tag",     "tagline": "SUMMER HEAT AT RINGSIDE"},
    {"month": 8,  "name": "SUMMERSLAM",              "ring": "wwf", "theme_mode": "lms",     "tagline": "THE BIGGEST PARTY OF THE SUMMER"},
    {"month": 9,  "name": "FALL BRAWL WARGAMES",     "ring": "wcw", "theme_mode": "cage",    "tagline": "STEEL CAGE WARFARE"},
    {"month": 10, "name": "HALLOWEEN HAVOC",         "ring": "wcw", "theme_mode": "fca",     "tagline": "TERROR INSIDE THE SQUARED CIRCLE"},
    {"month": 11, "name": "SURVIVOR SERIES",         "ring": "wwf", "theme_mode": "tag",     "tagline": "TAG TEAM WARFARE & SURVIVAL"},
    {"month": 12, "name": "STARRCADE",               "ring": "wcw", "theme_mode": "cage",    "tagline": "THE GRAND FINALE OF THE WRESTLING YEAR"},
)

MONTH_NAMES: tuple[str, ...] = (
    "JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE",
    "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER",
)

TITLE_DEFS: dict[str, dict[str, str]] = {
    "world": {"id": "world", "name": "WORLD HEAVYWEIGHT CHAMPIONSHIP", "short": "WORLD HEAVYWEIGHT TITLE"},
    "ic":    {"id": "ic",    "name": "INTERCONTINENTAL CHAMPIONSHIP",  "short": "INTERCONTINENTAL TITLE"},
    "tag":   {"id": "tag",   "name": "WORLD TAG TEAM CHAMPIONSHIP",    "short": "WORLD TAG TEAM TITLES"},
}

def _live_mode(m) -> str:
    """A booked mode from a save; Tables was cut after 2.0, so a saved Tables match plays as No DQ."""
    m = str(m)
    return "nodq" if m == "tables" else m


BOOKABLE_MODES: tuple[str, ...] = ("singles", "tag", "cage", "lms", "fca", "hiac", "ladder", "nodq", "rumble")
MODE_LABELS: dict[str, str] = {
    "singles": "SINGLES",
    "nodq":    "NO DQ / EXTREME",
    "tag":     "TAG TEAM",
    "cage":    "STEEL CAGE",
    "lms":     "LAST MAN STANDING",
    "fca":     "FALLS COUNT ANYWHERE",
    "hiac":    "HELL IN A CELL",
    "ladder":  "LADDER MATCH",
    "rumble":  "20-MAN ROYAL RUMBLE",
}
SINGLES_TITLE_MODES: frozenset[str] = frozenset({"singles", "nodq", "cage", "hiac", "ladder", "lms", "fca"})
TAG_TITLE_MODES: frozenset[str] = frozenset({"tag"})

DEFAULT_ALIGNMENTS: dict[str, str] = {
    "hogan": "FACE", "macho": "FACE", "warrior": "FACE", "bret": "FACE",
    "hbk": "FACE", "jannetty": "FACE", "hawk": "FACE", "animal": "FACE",
    "brutus": "FACE", "duggan": "FACE", "tito": "FACE", "bossman": "FACE",
    "undertaker": "FACE", "danroman": "FACE", "razor": "HEEL",
    "perfect": "HEEL", "rude": "HEEL", "dibiase": "HEEL", "honky": "HEEL",
    "vader": "HEEL", "bambam": "HEEL", "bundy": "HEEL", "owen": "HEEL",
    "mountie": "HEEL", "ax": "HEEL", "smash": "HEEL", "anvil": "FACE", "irs": "HEEL",
}

DEFAULT_TAG_TEAMS: tuple[tuple[str, str, str, str, str], ...] = (
    ("ax", "smash", "DEMOLITION", "HERE COMES THE AX... AND HERE COMES THE SMASHER!!", "HEEL"),
    ("hawk", "animal", "THE LEGION OF DOOM", "OOOOOH WHAT A RUSH!!", "FACE"),
    ("hbk", "jannetty", "THE ROCKERS", "SHAWN MICHAELS & MARTY JANNETTY", "FACE"),
    ("bret", "anvil", "THE HART FOUNDATION", "BRET HART & JIM 'THE ANVIL' NEIDHART", "FACE"),
    ("dibiase", "irs", "MONEY INC.", "TED DIBIASE & I.R.S. — PAY YOUR TAXES!", "HEEL"),
    ("bret", "owen", "THE HART BROTHERS", "BRET HART & OWEN HART", "FACE"),
    ("hogan", "macho", "THE MEGA POWERS", "HULK HOGAN & MACHO MAN", "FACE"),
    ("hogan", "brutus", "THE MEGA-MANIACS", "HULK HOGAN & BRUTUS BEEFCAKE", "FACE"),
)

PRE_ANGLES: tuple[str, ...] = ("none", "staredown", "callout", "ambush")
PRE_ANGLE_LABELS: dict[str, str] = {
    "none": "NONE",
    "staredown": "STAREDOWN",
    "callout": "MIC CALLOUT",
    "ambush": "PRE-BELL AMBUSH",
}
PRE_ANGLE_HEAT: dict[str, int] = {"none": 0, "staredown": 6, "callout": 10, "ambush": 15}

POST_ANGLES: tuple[str, ...] = ("none", "handshake", "beatdown", "run_in")
POST_ANGLE_LABELS: dict[str, str] = {
    "none": "NONE",
    "handshake": "HANDSHAKE",
    "beatdown": "POST-MATCH BEATDOWN",
    "run_in": "RIVAL RUN-IN",
}
POST_ANGLE_HEAT: dict[str, int] = {"none": 0, "handshake": -6, "beatdown": 16, "run_in": 20}
MAX_ACTIVE_RIVALRIES = 6


VALID_RING_IDS: tuple[str, ...] = ("wwf", "wcw", "nwo", "ecw", "tna", "aew")
VALID_DIFFICULTIES: tuple[str, ...] = ("EASY", "NORMAL", "HARD", "LEGEND")
MAX_SAVE_SLOTS: int = 3


def default_save_path(slot: int = 1) -> Path:
    s = max(1, min(MAX_SAVE_SLOTS, int(slot)))
    fname = SAVE_FILENAME if s == 1 else f"federation_3d_save_slot{s}.json"
    try:
        from app_paths import resolve_save_path
        return Path(resolve_save_path(fname))
    except Exception:
        return ROOT / fname


def _available_3d_roster() -> list[str]:
    import roster
    ids = list(roster.game_ids())        # WRC13.1: legends with a rig + created wrestlers
    if ids:
        return ids
    return ["hogan", "macho", "bret", "hbk", "undertaker", "warrior", "perfect", "dibiase"]


def _legend_name(lid: str) -> str:
    import roster
    ent = roster.ROSTER_BY_ID.get(str(lid), {})
    return str(ent.get("name", lid)).upper()


def _close_reign(belt) -> None:
    """WRC12.4: the reign ending now keeps its defence count in the title history."""
    if belt.history and isinstance(belt.history[-1], dict):
        belt.history[-1]["defenses"] = int(belt.defenses)


@dataclass
class TitleBelt:
    belt_id: str
    name: str
    holder: str
    defenses: int = 0
    won_at: str = "YEAR 1 • OPENING"
    history: list[dict[str, Any]] = field(default_factory=list)
    holder_partner: Optional[str] = None
    team_name: str = ""

    def is_tag(self) -> bool:
        return self.belt_id == "tag" or bool(self.holder_partner)

    def holder_pair(self) -> set[str]:
        return {x for x in (self.holder, self.holder_partner) if x}

    def holder_label(self) -> str:
        if self.holder_partner:
            if self.team_name:
                return self.team_name.upper()
            return f"{_legend_name(self.holder)} & {_legend_name(self.holder_partner)}"
        return _legend_name(self.holder)

    def to_dict(self) -> dict[str, Any]:
        return {
            "belt_id": self.belt_id,
            "name": self.name,
            "holder": self.holder,
            "holder_partner": self.holder_partner,
            "team_name": self.team_name,
            "defenses": int(self.defenses),
            "won_at": self.won_at,
            "history": list(self.history[-400:]),       # WRC12.4: full title histories
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "TitleBelt":
        bid = str(d.get("belt_id", "world"))
        return cls(
            belt_id=bid,
            name=str(d.get("name", TITLE_DEFS.get(bid, TITLE_DEFS["world"])["name"])),
            holder=str(d.get("holder", "hogan")),
            holder_partner=d.get("holder_partner"),
            team_name=str(d.get("team_name", "")),
            defenses=int(d.get("defenses", 0)),
            won_at=str(d.get("won_at", "YEAR 1 • OPENING")),
            history=list(d.get("history") or []),
        )


@dataclass
class TagTeam:
    team_id: str
    name: str
    members: tuple[str, str]
    tagline: str = "TAG TEAM CONTENDERS"
    alignment: str = "FACE"            # "FACE" | "HEEL"
    wins: int = 0
    losses: int = 0
    active: bool = True

    def pair(self) -> frozenset[str]:
        return frozenset((self.members[0], self.members[1]))

    def to_dict(self) -> dict[str, Any]:
        return {
            "team_id": self.team_id,
            "name": self.name,
            "members": [self.members[0], self.members[1]],
            "tagline": self.tagline,
            "alignment": self.alignment if self.alignment in ("FACE", "HEEL") else "FACE",
            "wins": int(self.wins),
            "losses": int(self.losses),
            "active": bool(self.active),
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "TagTeam":
        raw_m = [str(x) for x in (d.get("members") or []) if x]
        m0 = raw_m[0] if len(raw_m) >= 1 else "hogan"
        m1 = raw_m[1] if len(raw_m) >= 2 else "macho"
        al = str(d.get("alignment", "FACE")).upper()
        return cls(
            team_id=str(d.get("team_id", "team_1")),
            name=str(d.get("name", f"{_legend_name(m0)} & {_legend_name(m1)}")).upper(),
            members=(m0, m1),
            tagline=str(d.get("tagline", "TAG TEAM CONTENDERS")).upper(),
            alignment=al if al in ("FACE", "HEEL") else "FACE",
            wins=int(d.get("wins", 0)),
            losses=int(d.get("losses", 0)),
            active=bool(d.get("active", True)),
        )


@dataclass
class Rivalry:
    rivalry_id: str
    kind: str = "singles"              # "singles" | "tag"
    side_a: list[str] = field(default_factory=list)
    side_b: list[str] = field(default_factory=list)
    heat: int = 35                     # 0..100 (Brewing / Heated / Blood Feud)
    target_ppv_month: int = 3          # 1..12 target blowoff PPV month
    weeks_active: int = 0
    title_id: Optional[str] = None     # None | "world" | "ic"
    active: bool = True
    beats: list[str] = field(default_factory=list)

    def intensity_label(self) -> str:
        if self.heat >= 70:
            return "BLOOD FEUD"
        if self.heat >= 35:
            return "HEATED"
        return "BREWING"

    def star_bonus(self) -> float:
        if self.heat >= 70:
            return 0.65
        if self.heat >= 35:
            return 0.35
        return 0.10

    def suggested_ppv_mode(self) -> str:
        if self.kind == "tag":
            return "tag"
        if self.heat >= 75:
            return "cage"
        if self.heat >= 60:
            return "lms"
        return "nodq"

    def label(self) -> str:
        sa = " & ".join(_legend_name(x) for x in self.side_a if x)
        sb = " & ".join(_legend_name(x) for x in self.side_b if x)
        return f"{sa} VS {sb}"

    def matches_participants(
        self, p1: str, p2: str, p1p: Optional[str] = None, p2p: Optional[str] = None
    ) -> bool:
        a = set(self.side_a)
        b = set(self.side_b)
        if not a or not b:
            return False
        s0 = {x for x in (p1, p1p) if x}
        s1 = {x for x in (p2, p2p) if x}
        return (bool(a & s0) and bool(b & s1)) or (bool(a & s1) and bool(b & s0))

    def to_dict(self) -> dict[str, Any]:
        return {
            "rivalry_id": self.rivalry_id,
            "kind": self.kind,
            "side_a": list(self.side_a),
            "side_b": list(self.side_b),
            "heat": int(max(0, min(100, self.heat))),
            "target_ppv_month": int(max(1, min(12, self.target_ppv_month))),
            "weeks_active": int(self.weeks_active),
            "title_id": self.title_id,
            "active": bool(self.active),
            "beats": list(self.beats[-16:]),
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Rivalry":
        return cls(
            rivalry_id=str(d.get("rivalry_id", "riv_1")),
            kind=str(d.get("kind", "singles")),
            side_a=[str(x) for x in (d.get("side_a") or []) if x],
            side_b=[str(x) for x in (d.get("side_b") or []) if x],
            heat=int(max(0, min(100, int(d.get("heat", 35))))),
            target_ppv_month=int(max(1, min(12, int(d.get("target_ppv_month", 3))))),
            weeks_active=int(d.get("weeks_active", 0)),
            title_id=d.get("title_id"),
            active=bool(d.get("active", True)),
            beats=[str(x) for x in (d.get("beats") or [])],
        )


@dataclass
class BookedMatch:
    slot_idx: int
    label: str                    # e.g. "OPENER", "MATCH 2", "CO-MAIN EVENT", "MAIN EVENT"
    mode: str                     # singles | tag | cage | lms | fca | tables | rumble
    p1: str
    p2: str
    p1_partner: Optional[str] = None
    p2_partner: Optional[str] = None
    title_id: Optional[str] = None    # None | "world" | "ic"
    rivalry_id: Optional[str] = None  # linked Rivalry id (if any)
    pre_angle: str = "none"           # none | staredown | callout | ambush
    post_angle: str = "none"          # none | handshake | beatdown | run_in
    is_rumble_shot: bool = False      # True for WrestleMania Rumble-winner World Title shot
    played: bool = False
    winner_id: Optional[str] = None
    winner_side: Optional[int] = None  # 0 = p1 side, 1 = p2 side, None = rumble/draw
    stars: float = 0.0
    summary: str = ""
    title_changed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "slot_idx": int(self.slot_idx),
            "label": self.label,
            "mode": self.mode,
            "p1": self.p1,
            "p2": self.p2,
            "p1_partner": self.p1_partner,
            "p2_partner": self.p2_partner,
            "title_id": self.title_id,
            "rivalry_id": self.rivalry_id,
            "pre_angle": self.pre_angle,
            "post_angle": self.post_angle,
            "is_rumble_shot": bool(self.is_rumble_shot),
            "played": bool(self.played),
            "winner_id": self.winner_id,
            "winner_side": self.winner_side,
            "stars": round(float(self.stars), 2),
            "summary": self.summary,
            "title_changed": bool(self.title_changed),
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "BookedMatch":
        pre = str(d.get("pre_angle", "none"))
        post = str(d.get("post_angle", "none"))
        return cls(
            slot_idx=int(d.get("slot_idx", 0)),
            label=str(d.get("label", "MATCH")),
            mode=_live_mode(d.get("mode", "singles")),
            p1=str(d.get("p1", "hogan")),
            p2=str(d.get("p2", "macho")),
            p1_partner=d.get("p1_partner"),
            p2_partner=d.get("p2_partner"),
            title_id=d.get("title_id"),
            rivalry_id=d.get("rivalry_id"),
            pre_angle=pre if pre in PRE_ANGLES else "none",
            post_angle=post if post in POST_ANGLES else "none",
            is_rumble_shot=bool(d.get("is_rumble_shot", False)),
            played=bool(d.get("played", False)),
            winner_id=d.get("winner_id"),
            winner_side=d.get("winner_side"),
            stars=float(d.get("stars", 0.0)),
            summary=str(d.get("summary", "")),
            title_changed=bool(d.get("title_changed", False)),
        )


@dataclass
class FederationState:
    year: int = 1
    month: int = 1                # 1..12
    week: int = 1                 # 1..4
    show_kind: str = "weekly"     # "weekly" (Monday, 3 matches) | "ppv" (Saturday Wk 4, 4 matches)
    ring_theme: str = "wwf"
    fed_name: str = "EMPIRE SPORTS PRO WRESTLING"
    weekly_show_name: str = WEEKLY_SHOW_NAME
    default_ring: str = "wwf"
    ai_difficulty: str = "NORMAL"
    entrances_enabled: bool = True
    titles: dict[str, TitleBelt] = field(default_factory=dict)
    rumble_winner: Optional[str] = None
    rumble_shot_pending: bool = False
    rumble_winner_year: int = 0
    records: dict[str, dict[str, int]] = field(default_factory=dict)  # lid -> {"w": int, "l": int}
    streaks: dict[str, int] = field(default_factory=dict)             # lid -> consecutive wins
    card: list[BookedMatch] = field(default_factory=list)
    show_history: list[dict[str, Any]] = field(default_factory=list)
    rivalries: list[Rivalry] = field(default_factory=list)
    teams: list[TagTeam] = field(default_factory=list)
    roster_alignment: dict[str, str] = field(default_factory=dict)
    manual_contenders: dict[str, str] = field(default_factory=dict)   # belt_id -> lid or team_id
    prebooked_ppv: dict[str, list[dict[str, Any]]] = field(default_factory=dict)  # str(month) -> list[BookedMatch dict]
    ppv_ring_overrides: dict[str, str] = field(default_factory=dict)  # str(month) -> ring_id
    year_awards: list[dict[str, Any]] = field(default_factory=list)
    best_match_year: Optional[dict[str, Any]] = None
    news_feed: list[str] = field(default_factory=list)
    rivalry_seq: int = 1
    team_seq: int = 1
    seed_counter: int = 1000
    # AAA-6: Living Universe 2.0 — GM Mode / Ratings War, Fatigue/Morale, MITB & Promo Scripts
    gm_mode: bool = False
    budget: int = 250000
    tv_rating: float = 3.2
    rival_rating: float = 3.0
    brand_map: dict[str, str] = field(default_factory=dict)         # lid -> "RAW" | "NITRO"
    fatigue: dict[str, int] = field(default_factory=dict)           # lid -> 0..100
    morale: dict[str, int] = field(default_factory=dict)            # lid -> 0..100
    mitb_holder: Optional[str] = None
    pending_promos: list[dict[str, Any]] = field(default_factory=list)
    custom_commentary: list[str] = field(default_factory=list)
    # WRC12.4 (fed_depth): lid -> {"shows": left, "salary": per show}; unsigned talent; one row per show
    contracts: dict[str, dict[str, int]] = field(default_factory=dict)
    free_agents: list[str] = field(default_factory=list)
    ratings_history: list[dict[str, Any]] = field(default_factory=list)

    def roster_ids(self) -> list[str]:
        """WRC12.4: who this promotion can book (the wrestlers under contract)."""
        import fed_depth
        return fed_depth.roster_ids(self, _available_3d_roster())

    # ---- Show & Calendar Metadata ----
    @property
    def is_ppv(self) -> bool:
        return self.show_kind == "ppv"

    def current_ppv(self) -> dict[str, Any]:
        return PPV_CALENDAR[(self.month - 1) % len(PPV_CALENDAR)]

    def ppv_ring_for(self, month: int) -> str:
        ov = self.ppv_ring_overrides.get(str(int(month)))
        if ov in VALID_RING_IDS:
            return ov
        return str(PPV_CALENDAR[(int(month) - 1) % 12].get("ring", self.default_ring))

    def set_ppv_ring(self, month: int, ring_id: str) -> None:
        m = max(1, min(12, int(month)))
        if ring_id in VALID_RING_IDS:
            self.ppv_ring_overrides[str(m)] = ring_id
            if self.is_ppv and self.month == m:
                self.ring_theme = ring_id

    def cycle_ppv_ring(self, month: int, step: int = 1) -> str:
        """Cycle the promotion ring override for `month` across VALID_RING_IDS."""
        m = max(1, min(12, int(month)))
        cur = self.ppv_ring_for(m)
        idx = VALID_RING_IDS.index(cur) if cur in VALID_RING_IDS else 0
        nxt = VALID_RING_IDS[(idx + int(step)) % len(VALID_RING_IDS)]
        self.set_ppv_ring(m, nxt)
        return nxt

    def show_name(self) -> str:
        if self.is_ppv:
            return str(self.current_ppv()["name"])
        return str(self.weekly_show_name or WEEKLY_SHOW_NAME).upper()

    def date_label(self) -> str:
        m_name = MONTH_NAMES[(self.month - 1) % 12]
        day = "SATURDAY PPV" if self.is_ppv else "MONDAY"
        return f"{self.fed_name}  •  YEAR {self.year} {m_name} W{self.week} {day}"

    def short_date(self) -> str:
        m_name = MONTH_NAMES[(self.month - 1) % 12][:3]
        return f"Y{self.year} {m_name} W{self.week} {'PPV' if self.is_ppv else 'MON'}"

    def match_count(self) -> int:
        return PPV_MATCH_COUNT if self.is_ppv else WEEKLY_MATCH_COUNT

    def card_complete(self) -> bool:
        return bool(self.card) and all(m.played for m in self.card)

    def show_avg_stars(self) -> float:
        done = [m.stars for m in self.card if m.played and m.stars > 0.0]
        return round(sum(done) / len(done), 2) if done else 0.0

    def record_for(self, lid: str) -> tuple[int, int]:
        rec = self.records.get(str(lid), {})
        return int(rec.get("w", 0)), int(rec.get("l", 0))

    def win_streak(self, lid: str) -> int:
        return int(self.streaks.get(str(lid), 0))

    def _add_record(self, lid: str, won: bool) -> None:
        if not lid:
            return
        key = str(lid)
        rec = self.records.setdefault(key, {"w": 0, "l": 0})
        if won:
            rec["w"] = int(rec.get("w", 0)) + 1
            self.streaks[key] = max(0, int(self.streaks.get(key, 0))) + 1
        else:
            rec["l"] = int(rec.get("l", 0)) + 1
            self.streaks[key] = 0

    # ---- PPV Pre-Booking & Year-End Awards / Hall of Fame ----
    def prebooked_matches_for(self, month: int) -> list[BookedMatch]:
        raw = self.prebooked_ppv.get(str(int(month))) or []
        return [BookedMatch.from_dict(m) for m in raw if isinstance(m, dict)]

    def prebook_ppv_match(
        self,
        month: int,
        mode: str,
        p1: str,
        p2: str,
        *,
        p1_partner: Optional[str] = None,
        p2_partner: Optional[str] = None,
        title_id: Optional[str] = None,
        label: str = "PRE-BOOKED MARQUEE",
        pre_angle: str = "none",
        post_angle: str = "none",
    ) -> bool:
        m = max(1, min(12, int(month)))
        if mode not in BOOKABLE_MODES or not p1 or not p2:
            return False
        key = str(m)
        cur = list(self.prebooked_ppv.get(key) or [])
        if len(cur) >= PPV_MATCH_COUNT:
            cur.pop(0)
        bm = BookedMatch(
            slot_idx=len(cur),
            label=str(label).upper(),
            mode=mode,
            p1=p1,
            p2=p2,
            p1_partner=p1_partner,
            p2_partner=p2_partner,
            title_id=title_id if title_id in TITLE_DEFS else None,
            pre_angle=pre_angle if pre_angle in PRE_ANGLES else "none",
            post_angle=post_angle if post_angle in POST_ANGLES else "none",
        )
        cur.append(bm.to_dict())
        self.prebooked_ppv[key] = cur
        ppv_nm = PPV_CALENDAR[(m - 1) % 12]["name"]
        self._push_news(f"PRE-BOOKED FOR {ppv_nm}: {_legend_name(p1)} VS {_legend_name(p2)}!")
        return True

    def clear_prebooked_ppv(self, month: int) -> None:
        self.prebooked_ppv.pop(str(max(1, min(12, int(month)))), None)

    def shows_for_month(self, month: int, year: Optional[int] = None) -> list[dict[str, Any]]:
        tgt_y = self.year if year is None else int(year)
        return [s for s in self.show_history if int(s.get("month", 0)) == int(month) and int(s.get("year", 0)) == tgt_y]

    def compute_year_awards(self, target_year: Optional[int] = None) -> dict[str, Any]:
        yr = self.year if target_year is None else int(target_year)
        # Wrestler of the Year: best W-L differential, tie-break wins + reigning World Champ bonus
        pool = list(self.roster_ids())
        w_champ = self.title_holder("world")
        best_w = max(
            pool,
            key=lambda lid: (
                self.record_for(lid)[0] - self.record_for(lid)[1] + (2 if lid == w_champ else 0),
                self.record_for(lid)[0],
            ),
        )
        w_w, w_l = self.record_for(best_w)

        # Tag Team of the Year
        teams = self.active_teams()
        tag_belt = self.titles.get("tag")
        tag_pair = tag_belt.holder_pair() if tag_belt else set()
        if teams:
            best_t = max(
                teams,
                key=lambda tm: (tm.wins - tm.losses + (2 if set(tm.members) == tag_pair else 0), tm.wins),
            )
            tag_str = f"{best_t.name} ({best_t.wins}-{best_t.losses})"
        else:
            tag_str = "NONE"

        # Feud of the Year
        if self.rivalries:
            best_r = max(self.rivalries, key=lambda r: (r.heat, len(r.beats)))
            if best_r.kind == "tag" and len(best_r.side_a) >= 2 and len(best_r.side_b) >= 2:
                ta = self.find_team_for_pair(best_r.side_a[0], best_r.side_a[1])
                tb = self.find_team_for_pair(best_r.side_b[0], best_r.side_b[1])
                la = ta.name if ta is not None else " & ".join(_legend_name(x).split()[-1] for x in best_r.side_a)
                lb = tb.name if tb is not None else " & ".join(_legend_name(x).split()[-1] for x in best_r.side_b)
                feud_str = f"{la} VS {lb} ({best_r.heat})"
            else:
                feud_str = f"{best_r.label()} ({best_r.heat})"
        else:
            feud_str = "NONE"

        # Match of the Year
        if self.best_match_year:
            bm = self.best_match_year
            moty_str = f"{bm['summary']} ({bm['stars']:.2f}/5 @ {bm['event']})"
        else:
            moty_str = "TBD — COMPLETE MATCHES TO QUALIFY"

        # Top Rated Show of the Year
        yr_shows = [s for s in self.show_history if int(s.get("year", 0)) == yr and float(s.get("avg_stars", 0.0)) > 0.0]
        if yr_shows:
            top_s = max(yr_shows, key=lambda s: float(s.get("avg_stars", 0.0)))
            show_str = f"{top_s['show_name']} ({float(top_s['avg_stars']):.2f}/5)"
            avg_yr = round(sum(float(s["avg_stars"]) for s in yr_shows) / len(yr_shows), 2)
        else:
            show_str = "TBD"
            avg_yr = self.show_avg_stars()

        return {
            "year": yr,
            "wrestler_of_year": f"{_legend_name(best_w)} ({w_w}-{w_l})",
            "tag_team_of_year": tag_str,
            "feud_of_year": feud_str,
            "match_of_year": moty_str,
            "top_show": show_str,
            "avg_rating": avg_yr,
        }

    def title_holder(self, belt_id: str) -> str:
        tb = self.titles.get(belt_id)
        if tb is not None:
            return tb.holder
        if belt_id == "world":
            return "hogan"
        if belt_id == "tag":
            return "ax"
        return "perfect"

    def title_holders(self, belt_id: str) -> tuple[str, Optional[str]]:
        tb = self.titles.get(belt_id)
        if tb is not None:
            return tb.holder, tb.holder_partner
        if belt_id == "tag":
            return "ax", "smash"
        return self.title_holder(belt_id), None

    # ---- Roster Alignments, Tag Teams & Contender Rankings ----
    def alignment_for(self, lid: str) -> str:
        val = self.roster_alignment.get(str(lid))
        if val in ("FACE", "HEEL"):
            return val
        return DEFAULT_ALIGNMENTS.get(str(lid), "FACE")

    def toggle_alignment(self, lid: str) -> str:
        cur = self.alignment_for(lid)
        nxt = "HEEL" if cur == "FACE" else "FACE"
        self.roster_alignment[str(lid)] = nxt
        self._push_news(f"TURN: {_legend_name(lid)} TURNED {nxt}!")
        return nxt

    def active_teams(self) -> list[TagTeam]:
        return [t for t in self.teams if t.active]

    def get_team(self, team_id: Optional[str]) -> Optional[TagTeam]:
        if not team_id:
            return None
        for t in self.teams:
            if t.team_id == team_id:
                return t
        return None

    def find_team_for_pair(self, a: Optional[str], b: Optional[str]) -> Optional[TagTeam]:
        if not a or not b or a == b:
            return None
        pair = frozenset((str(a), str(b)))
        for t in self.active_teams():
            if t.pair() == pair:
                return t
        return None

    def find_team_for_member(self, lid: str) -> Optional[TagTeam]:
        for t in self.active_teams():
            if lid in t.members:
                return t
        return None

    def custom_teams_map(self) -> dict[frozenset[str], tuple[str, str]]:
        """Map frozenset({lid_a, lid_b}) -> (team_name, tagline) for live 3D duo entrances."""
        return {t.pair(): (t.name, t.tagline) for t in self.active_teams()}

    def _seed_default_teams(self) -> None:
        pool = set(self.roster_ids())
        existing_pairs = {t.pair() for t in self.teams}
        for a, b, nm, tagl, al in DEFAULT_TAG_TEAMS:
            if a in pool and b in pool and frozenset((a, b)) not in existing_pairs:
                tid = f"team_{self.team_seq}"
                self.team_seq += 1
                self.teams.append(TagTeam(tid, nm, (a, b), tagline=tagl, alignment=al))
                existing_pairs.add(frozenset((a, b)))

    def create_team(
        self,
        member_a: str,
        member_b: str,
        name: str,
        tagline: str = "",
        alignment: str = "FACE",
    ) -> Optional[TagTeam]:
        pool = self.roster_ids()
        if not member_a or not member_b or member_a == member_b:
            return None
        if member_a not in pool or member_b not in pool:
            return None
        clean_name = " ".join(str(name or "").strip().split()).upper()[:26]
        if not clean_name:
            clean_name = f"{_legend_name(member_a).split()[-1]} & {_legend_name(member_b).split()[-1]}"
        clean_tag = " ".join(str(tagline or "").strip().split()).upper()[:56]
        if not clean_tag:
            clean_tag = f"{_legend_name(member_a)} & {_legend_name(member_b)}"
        al = str(alignment or "FACE").upper()
        if al not in ("FACE", "HEEL"):
            al = "FACE"
        existing = self.find_team_for_pair(member_a, member_b)
        if existing is not None:
            existing.name = clean_name
            existing.tagline = clean_tag
            existing.alignment = al
            # Sync Tag Championship display name if they hold the gold
            tag_belt = self.titles.get("tag")
            if tag_belt is not None and tag_belt.holder_pair() == {member_a, member_b}:
                tag_belt.team_name = clean_name
            self._push_news(f"TAG TEAM UPDATED: {clean_name}")
            return existing
        tid = f"team_{self.team_seq}"
        self.team_seq += 1
        team = TagTeam(tid, clean_name, (member_a, member_b), tagline=clean_tag, alignment=al)
        self.teams.append(team)
        self._push_news(f"NEW TAG TEAM FORMED: {clean_name} ({_legend_name(member_a)} & {_legend_name(member_b)})")
        return team

    def delete_team(self, team_id: str) -> bool:
        t = self.get_team(team_id)
        if t is None or not t.active:
            return False
        t.active = False
        if self.manual_contenders.get("tag") == team_id:
            self.manual_contenders.pop("tag", None)
        self._push_news(f"TAG TEAM DISBANDED: {t.name}")
        return True

    def contender_rankings(self, belt_id: str, limit: int = 5) -> list[dict[str, Any]]:
        """Top-N Ranked Contenders for 'world', 'ic', or 'tag' with manual #1 Contender support."""
        import roster
        if belt_id == "tag":
            belt = self.titles.get("tag")
            champ_pair = belt.holder_pair() if belt is not None else set()
            manual_tid = self.manual_contenders.get("tag")
            cands = [t for t in self.active_teams() if set(t.members) != champ_pair]
            def _tkey(tm: TagTeam) -> tuple:
                m_w = self.record_for(tm.members[0])[0] + self.record_for(tm.members[1])[0]
                return (1 if tm.team_id == manual_tid else 0, tm.wins - tm.losses, tm.wins, m_w)
            ranked = sorted(cands, key=_tkey, reverse=True)[:max(1, int(limit))]
            return [
                {
                    "rank": i + 1,
                    "id": tm.team_id,
                    "name": tm.name,
                    "members": tm.members,
                    "wins": tm.wins,
                    "losses": tm.losses,
                    "alignment": tm.alignment,
                    "is_manual": (tm.team_id == manual_tid),
                }
                for i, tm in enumerate(ranked)
            ]

        pool = list(self.roster_ids())
        champ = self.title_holder(belt_id)
        other_exclude = {champ}
        if belt_id == "ic":
            other_exclude.add(self.title_holder("world"))
        cands_l = [lid for lid in pool if lid not in other_exclude]
        if not cands_l:
            cands_l = [lid for lid in pool if lid != champ]
        manual_lid = self.manual_contenders.get(belt_id)

        def _skey(lid: str) -> tuple:
            from ratings import fed_sim_rating
            w, l = self.record_for(lid)
            ov = fed_sim_rating(lid)
            return (1 if lid == manual_lid else 0, w - l, w, round(ov, 3))

        ranked_l = sorted(cands_l, key=_skey, reverse=True)[:max(1, int(limit))]
        return [
            {
                "rank": i + 1,
                "id": lid,
                "name": _legend_name(lid),
                "wins": self.record_for(lid)[0],
                "losses": self.record_for(lid)[1],
                "alignment": self.alignment_for(lid),
                "is_manual": (lid == manual_lid),
            }
            for i, lid in enumerate(ranked_l)
        ]

    def set_number_one_contender(self, belt_id: str, target_id: str) -> bool:
        if belt_id not in TITLE_DEFS or not target_id:
            return False
        if belt_id == "tag":
            tm = self.get_team(target_id)
            belt = self.titles.get("tag")
            if tm is None or not tm.active or (belt is not None and set(tm.members) == belt.holder_pair()):
                return False
            self.manual_contenders["tag"] = tm.team_id
            self._push_news(f"#1 TAG CONTENDERS: {tm.name}")
            return True
        if target_id not in self.roster_ids() or target_id == self.title_holder(belt_id):
            return False
        self.manual_contenders[belt_id] = target_id
        self._push_news(f"#1 {TITLE_DEFS[belt_id]['short']} CONTENDER: {_legend_name(target_id)}")
        return True

    def assign_title_holder(
        self,
        belt_id: str,
        holder_id: str,
        partner_id: Optional[str] = None,
        team_name: str = "",
    ) -> bool:
        if belt_id not in self.titles or not holder_id:
            return False
        belt = self.titles[belt_id]
        if belt_id == "tag":
            if not partner_id or partner_id == holder_id:
                return False
            old_lbl = belt.holder_label()
            tm = self.find_team_for_pair(holder_id, partner_id)
            tnm = team_name.upper() if team_name else (tm.name if tm is not None else f"{_legend_name(holder_id)} & {_legend_name(partner_id)}")
            belt.holder = holder_id
            belt.holder_partner = partner_id
            belt.team_name = tnm
            _close_reign(belt)
            belt.defenses = 0
            belt.won_at = f"BOOKER CROWNED ({self.short_date()})"
            belt.history.append({
                "winner": holder_id,
                "winner_partner": partner_id,
                "team_name": tnm,
                "defeated": old_lbl,
                "event": "BOOKER DECREE",
                "date": self.short_date(),
            })
            if tm is not None and self.manual_contenders.get("tag") == tm.team_id:
                self.manual_contenders.pop("tag", None)
            self._push_news(f"NEW WORLD TAG CHAMPS CROWNED: {tnm}!")
            return True
        if holder_id not in self.roster_ids():
            return False
        old_holder = belt.holder
        if old_holder == holder_id:
            return False
        belt.holder = holder_id
        _close_reign(belt)
        belt.defenses = 0
        belt.won_at = f"BOOKER CROWNED ({self.short_date()})"
        belt.history.append({
            "winner": holder_id,
            "defeated": old_holder,
            "event": "BOOKER DECREE",
            "date": self.short_date(),
        })
        if self.manual_contenders.get(belt_id) == holder_id:
            self.manual_contenders.pop(belt_id, None)
        self._push_news(f"NEW {TITLE_DEFS[belt_id]['short']} CROWNED: {_legend_name(holder_id)}!")
        return True

    def book_title_defense_on_card(
        self, belt_id: str, slot_idx: int, challenger_id: Optional[str] = None
    ) -> bool:
        """One-click booking of a World, IC, or World Tag Team Title defense into an open card slot."""
        if belt_id not in self.titles or not (0 <= slot_idx < len(self.card)):
            return False
        m = self.card[slot_idx]
        if m.played:
            return False
        belt = self.titles[belt_id]
        if belt_id == "tag":
            c1, c2 = belt.holder, belt.holder_partner
            if not c2:
                pool = self.roster_ids()
                c2 = next((x for x in pool if x != c1), c1)
            chal_tm = self.get_team(challenger_id) if challenger_id else None
            if chal_tm is None or not chal_tm.active or (set(chal_tm.members) & {c1, c2}):
                ranks = self.contender_rankings("tag", limit=6)
                for rk in ranks:
                    if not (set(rk["members"]) & {c1, c2}):
                        chal_tm = self.get_team(rk["id"])
                        break
            if chal_tm is not None:
                o1, o2 = chal_tm.members
            else:
                pool = [x for x in self.roster_ids() if x not in (c1, c2)]
                o1, o2 = pool[0], pool[1]
            m.mode = "tag"
            m.p1, m.p1_partner = c1, c2
            m.p2, m.p2_partner = o1, o2
            m.title_id = "tag"
            self._link_card_rivalries()
            return True

        champ = belt.holder
        chal = challenger_id if (challenger_id and challenger_id != champ and challenger_id in self.roster_ids()) else None
        if chal is None:
            ranks = self.contender_rankings(belt_id, limit=5)
            chal = ranks[0]["id"] if ranks else next((x for x in self.roster_ids() if x != champ), "macho")
        m.mode = "singles" if m.mode not in SINGLES_TITLE_MODES else m.mode
        m.p1, m.p2 = champ, chal
        m.p1_partner = None
        m.p2_partner = None
        m.title_id = belt_id
        self._link_card_rivalries()
        return True

    def book_team_match_on_card(self, team_id: str, slot_idx: int) -> bool:
        """One-click booking of a Tag Team against the highest-ranked non-overlapping opposing team."""
        tm = self.get_team(team_id)
        if tm is None or not tm.active or not (0 <= slot_idx < len(self.card)):
            return False
        m = self.card[slot_idx]
        if m.played:
            return False
        tag_belt = self.titles.get("tag")
        opp = next((t for t in self.active_teams() if t.team_id != tm.team_id and not (set(t.members) & set(tm.members))), None)
        if opp is not None:
            o1, o2 = opp.members
        else:
            pool = [x for x in self.roster_ids() if x not in tm.members]
            o1, o2 = pool[0], pool[1]
        m.mode = "tag"
        m.p1, m.p1_partner = tm.members
        m.p2, m.p2_partner = o1, o2
        is_tag_title = (
            tag_belt is not None
            and (tag_belt.holder_pair() == set(tm.members) or tag_belt.holder_pair() == {o1, o2})
        )
        m.title_id = "tag" if is_tag_title else None
        self._link_card_rivalries()
        return True

    def top_contender(self, exclude: set[str], rng: random.Random, belt_id: Optional[str] = None) -> str:
        if belt_id in ("world", "ic"):
            manual = self.manual_contenders.get(belt_id)
            if manual and manual not in exclude and manual in self.roster_ids():
                return manual
        pool = [lid for lid in self.roster_ids() if lid not in exclude]
        if not pool:
            pool = self.roster_ids()
        # Weight slightly toward winning records while keeping fresh variety
        ranked = sorted(pool, key=lambda lid: (self.record_for(lid)[0] - self.record_for(lid)[1], rng.random()), reverse=True)
        return ranked[0]

    # ---- Smart Auto-Booking ----
    def auto_book_card(self, force: bool = False) -> list[BookedMatch]:
        """Auto-book the current show (3 matches on Monday Weekly, 4 matches on Saturday PPV).
        Preserves already-played matches unless `force=True`."""
        if self.card and not force and any(m.played for m in self.card):
            return self.card
        import fed_depth
        fed_depth.ensure(self)                    # WRC12.4: contracts and free agents (older saves too)
        rng = random.Random(self.year * 10000 + self.month * 100 + self.week * 10 + (7 if self.is_ppv else 1) + self.seed_counter)
        self.seed_counter += 1
        pool = list(self.roster_ids())
        rng.shuffle(pool)

        world_champ = self.title_holder("world")
        ic_champ = self.title_holder("ic")
        used: set[str] = set()

        import booker_rules as BR                 # WRC12.2: the rules-based booker fills open slots

        def _pick(avoid: set[str]) -> str:
            return BR.pick(self, pool, avoid, rng)

        def _pair(avoid: set[str]) -> tuple[str, str]:
            return BR.singles_pair(self, pool, avoid, rng)

        def _pick_tag_title_match(avoid: set[str], slot_i: int, lbl: str) -> BookedMatch:
            tag_belt = self.titles.get("tag")
            if tag_belt is not None and tag_belt.holder_partner:
                c1, c2 = tag_belt.holder, tag_belt.holder_partner
                if c1 not in avoid and c2 not in avoid:
                    chal_tm = None
                    for rk in self.contender_rankings("tag", limit=6):
                        if not (set(rk["members"]) & (avoid | {c1, c2})):
                            chal_tm = self.get_team(rk["id"])
                            break
                    if chal_tm is not None:
                        o1, o2 = chal_tm.members
                        avoid.update({c1, c2, o1, o2})
                        return BookedMatch(slot_i, lbl, "tag", c1, o1, p1_partner=c2, p2_partner=o2, title_id="tag")
            t1a, t1b, t2a, t2b = _pick(avoid), _pick(avoid), _pick(avoid), _pick(avoid)
            return BookedMatch(slot_i, lbl, "tag", t1a, t2a, p1_partner=t1b, p2_partner=t2b)

        matches: list[BookedMatch] = []
        if not self.is_ppv:
            # Monday Weekly Show: 3 matches (Opener, Featured Tag/Stip, Main Event)
            labels = ("OPENER", "FEATURED BOUT", "MAIN EVENT")
            # Slot 0 (WRC13): anyone benched 6+ shows gets the opener; else the hottest free feud (heat 70+);
            # else a showcase for whoever has sat out longest
            benched = [x for x in pool if x not in used and BR.shows_idle(self, x) >= BR.BENCHED]
            rv0 = None if benched else BR.rivalry_pair(self, used, min_heat=BR.HOT)
            if rv0 is not None:
                a0, b0 = rv0[0], rv0[1]
            else:
                a0 = _pick(used)
                b0 = BR.pick(self, pool, used, rng, against=a0)
            matches.append(BookedMatch(0, labels[0], "singles", a0, b0))

            # Slot 1: Tag Team or Specialty match
            if self.week % 2 == 1 and len(pool) >= 8:
                # Prefer booking two real Tag Teams if available
                teams_avail = [t for t in self.active_teams() if not (set(t.members) & used)]
                if len(teams_avail) >= 2:
                    tA = teams_avail[0]
                    tB = next((t for t in teams_avail[1:] if not (set(t.members) & set(tA.members))), None)
                    if tB is not None:
                        used.update(tA.members)
                        used.update(tB.members)
                        matches.append(BookedMatch(1, labels[1], "tag", tA.members[0], tB.members[0],
                                                   p1_partner=tA.members[1], p2_partner=tB.members[1]))
                    else:
                        t1a, t1b, t2a, t2b = _pick(used), _pick(used), _pick(used), _pick(used)
                        matches.append(BookedMatch(1, labels[1], "tag", t1a, t2a, p1_partner=t1b, p2_partner=t2b))
                else:
                    t1a, t1b, t2a, t2b = _pick(used), _pick(used), _pick(used), _pick(used)
                    matches.append(BookedMatch(1, labels[1], "tag", t1a, t2a, p1_partner=t1b, p2_partner=t2b))
            else:
                stip = ("fca", "nodq", "lms", "cage")[(self.month + self.week) % 4]
                a1, b1 = _pair(used)
                matches.append(BookedMatch(1, labels[1], stip, a1, b1))

            # Slot 2: Main Event — IC Title defense on Week 2, World Champion non-title/title preview otherwise
            if self.week == 2 and ic_champ not in used:
                used.add(ic_champ)
                chal = self.top_contender(used | {world_champ}, rng, belt_id="ic")
                used.add(chal)
                matches.append(BookedMatch(2, labels[2], "singles", ic_champ, chal, title_id="ic"))
            else:
                lead = world_champ if world_champ not in used else _pick(used)
                used.add(lead)
                rv_hold = BR.rivalry_pair(self, set(used))          # WRC13: leave the hottest free feud for
                hold = set(rv_hold[:2]) if rv_hold else set()        # the rivalry slot below
                opp = self.top_contender(used | hold, rng, belt_id="world")
                used.add(opp)
                matches.append(BookedMatch(2, labels[2], "singles", lead, opp))
        else:
            # Saturday Pay-Per-View: 4 matches!
            ppv = self.current_ppv()
            m_idx = int(ppv["month"])
            self.ring_theme = self.ppv_ring_for(m_idx)
            labels = ("PPV OPENER", "INTERCONTINENTAL TITLE", "CO-MAIN EVENT", "PPV MAIN EVENT")

            if m_idx == 1:
                # Month 1: ROYAL RUMBLE!
                # Slot 0: World Tag Team Championship!
                matches.append(_pick_tag_title_match(used, 0, "WORLD TAG TEAM TITLES"))
                # Slot 1: Intercontinental Championship
                ic_used = {ic_champ, world_champ}
                ic_chal = self.top_contender(ic_used | used, rng, belt_id="ic")
                used.update({ic_champ, ic_chal})
                matches.append(BookedMatch(1, "INTERCONTINENTAL TITLE", "singles", ic_champ, ic_chal, title_id="ic"))
                # Slot 2: World Heavyweight Championship
                w_chal = self.top_contender(used | {world_champ}, rng, belt_id="world")
                used.update({world_champ, w_chal})
                matches.append(BookedMatch(2, "WORLD HEAVYWEIGHT TITLE", "singles", world_champ, w_chal, title_id="world"))
                # Slot 3: 20-MAN ROYAL RUMBLE MAIN EVENT!
                r_p1 = self.top_contender({world_champ}, rng)
                r_p2 = next((x for x in self.roster_ids() if x != r_p1), "macho")
                matches.append(BookedMatch(3, "20-MAN ROYAL RUMBLE", "rumble", r_p1, r_p2))
            elif m_idx == 3:
                # Month 3: WRESTLEMANIA — Main Event = Royal Rumble Winner's World Heavyweight Title Shot!
                chal_wm = self.rumble_winner if (self.rumble_shot_pending and self.rumble_winner and self.rumble_winner != world_champ) else None
                if chal_wm is None:
                    chal_wm = self.top_contender({world_champ, ic_champ}, rng, belt_id="world")
                # Reserve Main Event & IC Title participants first
                used.update({world_champ, chal_wm, ic_champ})
                ic_chal = self.top_contender(used, rng, belt_id="ic")
                used.add(ic_chal)
                # Slot 0: Grudge Tables/FCA opener
                a0, b0 = _pair(used)
                matches.append(BookedMatch(0, "WRESTLEMANIA OPENER", "nodq", a0, b0))
                # Slot 1: Intercontinental Championship
                matches.append(BookedMatch(1, "INTERCONTINENTAL TITLE", "singles", ic_champ, ic_chal, title_id="ic"))
                # Slot 2: World Tag Team Championship Co-Main!
                matches.append(_pick_tag_title_match(used, 2, "WORLD TAG TEAM TITLES"))
                # Slot 3: WRESTLEMANIA MAIN EVENT (World Heavyweight Title + Rumble Shot!)
                me_lbl = "WRESTLEMANIA MAIN EVENT • RUMBLE SHOT" if self.rumble_shot_pending else "WRESTLEMANIA MAIN EVENT"
                matches.append(BookedMatch(
                    3, me_lbl, "singles", world_champ, chal_wm,
                    title_id="world", is_rumble_shot=bool(self.rumble_shot_pending),
                ))
            else:
                # All other 10 PPVs: 4-match marquee card honoring PPV's signature stipulation!
                theme_mode = str(ppv.get("theme_mode", "singles"))
                used.update({world_champ, ic_champ})
                w_chal = self.top_contender(used, rng, belt_id="world")
                used.add(w_chal)
                ic_chal = self.top_contender(used, rng, belt_id="ic")
                used.add(ic_chal)

                # Slot 0: PPV Opener (World Tag Team Titles on Tag PPVs, else Singles)
                if theme_mode == "tag":
                    matches.append(_pick_tag_title_match(used, 0, "WORLD TAG TEAM TITLES"))
                else:
                    a0, b0 = _pair(used)
                    matches.append(BookedMatch(0, labels[0], "singles", a0, b0))

                # Slot 1: Intercontinental Championship
                ic_mode = "lms" if m_idx == 8 else ("fca" if m_idx in (4, 10) else "singles")
                matches.append(BookedMatch(1, labels[1], ic_mode, ic_champ, ic_chal, title_id="ic"))

                # Slot 2: Co-Main Event (Tag Team / World Tag Titles or Signature Stipulation)
                if theme_mode == "tag" or (len(pool) - len(used) >= 4 and m_idx in (5, 7, 11)):
                    matches.append(_pick_tag_title_match(used, 2, labels[2]))
                else:
                    co_mode = theme_mode if theme_mode in SINGLES_TITLE_MODES else "nodq"
                    a2, b2 = _pair(used)
                    matches.append(BookedMatch(2, labels[2], co_mode, a2, b2))

                # Slot 3: World Heavyweight Championship Main Event!
                me_mode = theme_mode if theme_mode in SINGLES_TITLE_MODES else "singles"
                matches.append(BookedMatch(3, labels[3], me_mode, world_champ, w_chal, title_id="world"))

        # Inject any Booker Pre-Booked PPV marquee matches cleanly into the Saturday PPV card!
        if self.is_ppv:
            pre_raw = self.prebooked_ppv.pop(str(self.month), None)
            if pre_raw:
                for pi, raw_m in enumerate(pre_raw[:len(matches)]):
                    bm_pre = BookedMatch.from_dict(raw_m)
                    # Place pre-booked World Title matches in Main Event (slot 3), else fill from top down
                    tgt_i = (len(matches) - 1) if (bm_pre.title_id == "world" and matches[-1].mode != "rumble") else (len(matches) - 1 - pi)
                    tgt_i = max(0, min(len(matches) - 1, tgt_i))
                    bm_pre.slot_idx = tgt_i
                    matches[tgt_i] = bm_pre
                for si, mm in enumerate(matches):
                    mm.slot_idx = si

        self.card = matches
        # AAA-6: Auto-inject active Rivalries onto weekly/PPV cards & auto-blowoff at target_ppv_month!
        self._link_card_rivalries()
        if self.active_rivalries():
            linked_ids = {m.rivalry_id for m in self.card if m.rivalry_id}
            # Prioritize blowoff feuds due at this PPV month, then hottest unbooked rivalry
            cands = sorted(
                (r for r in self.active_rivalries() if r.rivalry_id not in linked_ids),
                key=lambda r: (1 if (self.is_ppv and r.target_ppv_month == self.month) else 0, r.heat),
                reverse=True,
            )
            top_r, slot_i = None, None
            for cand in cands:                    # WRC12.6: the first feud whose wrestlers are free elsewhere
                open_slots = [i for i, m in enumerate(self.card) if not m.played and not m.title_id and m.mode != "rumble"]
                if not self.is_ppv and len(open_slots) > 1 and open_slots[0] == 0:
                    open_slots = open_slots[1:] + [0]     # WRC13: keep the weekly opener as the rotation showcase
                s_i = open_slots[0] if open_slots else None
                if s_i is None and self.is_ppv and cand.target_ppv_month == self.month:
                    s_i = next((i for i, m in enumerate(self.card) if not m.played and m.title_id != "world" and m.mode != "rumble"), None)
                if s_i is None:
                    continue
                elsewhere = {x for j, m in enumerate(self.card) if j != s_i and m.mode != "rumble"
                             for x in (m.p1, m.p2, m.p1_partner, m.p2_partner) if x}
                if not (set(cand.side_a) | set(cand.side_b)) & elsewhere:
                    top_r, slot_i = cand, s_i
                    break
            if top_r is not None:
                if slot_i is not None:
                    self.book_rivalry_on_card(top_r.rivalry_id, slot_i)
                    if self.is_ppv and top_r.target_ppv_month == self.month:
                        self.card[slot_i].pre_angle = "callout"
                        self.card[slot_i].mode = "cage" if top_r.kind == "singles" else "tag"
        self._dedupe_card(rng)
        return self.card

    def _dedupe_card(self, rng: random.Random) -> None:
        """WRC12.6 (the soak found 446 of 600 cards with someone booked twice): nobody works twice on a
        show. Slots are kept from the most important (main event) down; a repeat lower on the card is
        recast by the rules booker, and a title match that lost its champion becomes non-title."""
        import booker_rules as BR
        pool = list(self.roster_ids())
        signed = set(pool)
        used: set[str] = set()
        for m in reversed(self.card):
            if m.mode == "rumble" or m.played:
                continue
            for fld in ("p1", "p1_partner", "p2", "p2_partner"):
                lid = getattr(m, fld)
                if not lid:
                    continue
                if lid in used or lid not in signed:     # twice on the card, or no longer under contract
                    setattr(m, fld, BR.pick(self, pool, used, rng))
                    m.rivalry_id = None
                else:
                    used.add(lid)
            self._validate_match_title(m)
        self._link_card_rivalries()

    # ---- AAA-6: Living Universe 2.0 (GM Ratings War, Fatigue/Morale, MITB Cash-In & Season Progression) ----
    def enable_gm_mode(self, enabled: bool = True) -> None:
        self.gm_mode = bool(enabled)
        if self.gm_mode and not self.brand_map:
            pool = list(self.roster_ids())
            for i, lid in enumerate(pool):
                self.brand_map[lid] = "RAW" if i % 2 == 0 else "NITRO"
            self._push_news("GM RATINGS WAR LAUNCHED! ROSTER DRAFTED ACROSS RAW & NITRO!")

    def evaluate_weekly_ratings(self) -> dict[str, Any]:
        """The last show's TV rating and money (WRC12.4: fed_depth.after_show rates each show as the
        calendar advances; this reads the result rather than rating it twice)."""
        last = self.ratings_history[-1] if self.ratings_history else {}
        return {"tv_rating": self.tv_rating, "rival_rating": self.rival_rating,
                "won_night": self.tv_rating >= self.rival_rating, "budget": self.budget, **last}

    def trigger_mitb_cashin(self, challenger_id: Optional[str] = None, title_id: str = "world") -> Optional[BookedMatch]:
        """AAA-6: Cash in the Money in the Bank contract for an immediate championship match!"""
        holder = challenger_id or self.mitb_holder
        champ = self.title_holder(title_id)
        if not holder or not champ or holder == champ:
            return None
        bm = BookedMatch(
            len(self.card), "MITB CASH-IN!!", "singles", champ, holder,
            title_id=title_id, pre_angle="ambush",
        )
        self.card.append(bm)
        self.mitb_holder = None
        self._push_news(f"CASH-IN ALERT!! {_legend_name(holder)} CASHES IN ON {_legend_name(champ)}!!")
        return bm

    # ---- Rivalries & Storyline Engine ----
    def _push_news(self, headline: str) -> None:
        if not headline:
            return
        self.news_feed.insert(0, f"[{self.short_date()}] {headline}")
        self.news_feed = self.news_feed[:24]

    def active_rivalries(self) -> list[Rivalry]:
        return [r for r in self.rivalries if r.active]

    def get_rivalry(self, rivalry_id: Optional[str]) -> Optional[Rivalry]:
        if not rivalry_id:
            return None
        for r in self.rivalries:
            if r.rivalry_id == rivalry_id:
                return r
        return None

    def find_rivalry_for_match(self, m: BookedMatch) -> Optional[Rivalry]:
        if m.rivalry_id:
            r = self.get_rivalry(m.rivalry_id)
            if r is not None and r.active and r.matches_participants(m.p1, m.p2, m.p1_partner, m.p2_partner):
                return r
        for r in self.active_rivalries():
            if r.matches_participants(m.p1, m.p2, m.p1_partner, m.p2_partner):
                return r
        return None

    def _link_card_rivalries(self) -> None:
        for m in self.card:
            if m.mode == "rumble":
                m.rivalry_id = None
                continue
            r = self.find_rivalry_for_match(m)
            m.rivalry_id = r.rivalry_id if r is not None else None
            if r is not None and r.heat >= 70 and m.pre_angle == "none" and not m.played:
                m.pre_angle = "staredown"

    def create_rivalry(
        self,
        side_a: list[str],
        side_b: list[str],
        kind: str = "singles",
        heat: int = 38,
        title_id: Optional[str] = None,
        target_ppv_month: Optional[int] = None,
    ) -> Optional[Rivalry]:
        sa = [str(x) for x in side_a if x]
        sb = [str(x) for x in side_b if x]
        if not sa or not sb or (set(sa) & set(sb)):
            return None
        # Prevent duplicate active feud between identical sides
        for r in self.active_rivalries():
            if (set(r.side_a) == set(sa) and set(r.side_b) == set(sb)) or (
                set(r.side_a) == set(sb) and set(r.side_b) == set(sa)
            ):
                return r
        if len(self.active_rivalries()) >= MAX_ACTIVE_RIVALRIES:
            return None
        rid = f"riv_{self.rivalry_seq}"
        self.rivalry_seq += 1
        tgt_m = int(target_ppv_month) if target_ppv_month is not None else (((self.month) % 12) + 1)
        riv = Rivalry(
            rivalry_id=rid,
            kind="tag" if (kind == "tag" or len(sa) > 1 or len(sb) > 1) else "singles",
            side_a=sa,
            side_b=sb,
            heat=max(10, min(100, int(heat))),
            target_ppv_month=max(1, min(12, tgt_m)),
            weeks_active=0,
            title_id=title_id if title_id in TITLE_DEFS else None,
            active=True,
            beats=[f"{self.short_date()}: RIVALRY IGNITED — { ' & '.join(_legend_name(x) for x in sa) } VS { ' & '.join(_legend_name(x) for x in sb) }!"],
        )
        self.rivalries.append(riv)
        self._push_news(f"NEW FEUD: {riv.label()} ({riv.intensity_label()} • HEAT {riv.heat})")
        self._link_card_rivalries()
        return riv

    def escalate_rivalry(self, rivalry_id: str, delta: int, beat_text: str) -> Optional[Rivalry]:
        r = self.get_rivalry(rivalry_id)
        if r is None or not r.active:
            return None
        r.heat = max(5, min(100, int(r.heat) + int(delta)))
        sign = "+" if delta >= 0 else ""
        r.beats.append(f"{self.short_date()}: {beat_text} ({sign}{delta} HEAT)")
        r.beats = r.beats[-16:]
        self._push_news(f"{r.intensity_label()}: {beat_text} (HEAT {r.heat})")
        return r

    def end_rivalry(self, rivalry_id: str, reason: str = "FEUD SETTLED") -> bool:
        r = self.get_rivalry(rivalry_id)
        if r is None or not r.active:
            return False
        r.active = False
        r.beats.append(f"{self.short_date()}: {reason}")
        self._push_news(f"RIVALRY CONCLUDED: {r.label()} — {reason}")
        for m in self.card:
            if m.rivalry_id == rivalry_id and not m.played:
                m.rivalry_id = None
        return True

    def book_rivalry_on_card(self, rivalry_id: str, slot_idx: int) -> bool:
        """One-click booking of an active rivalry into a card slot with PPV gimmick & title auto-sync."""
        r = self.get_rivalry(rivalry_id)
        if r is None or not r.active or not (0 <= slot_idx < len(self.card)):
            return False
        m = self.card[slot_idx]
        if m.played:
            return False
        if r.kind == "tag" and len(r.side_a) >= 2 and len(r.side_b) >= 2:
            m.mode = "tag"
            m.p1, m.p1_partner = r.side_a[0], r.side_a[1]
            m.p2, m.p2_partner = r.side_b[0], r.side_b[1]
            tag_belt = self.titles.get("tag")
            champs_in = tag_belt is not None and (
                tag_belt.holder_pair() == {m.p1, m.p1_partner} or tag_belt.holder_pair() == {m.p2, m.p2_partner}
            )
            m.title_id = "tag" if (champs_in and (r.title_id == "tag" or self.is_ppv)) else None
        else:
            m.mode = r.suggested_ppv_mode() if (self.is_ppv and r.heat >= 60) else "singles"
            m.p1 = r.side_a[0]
            m.p2 = r.side_b[0]
            m.p1_partner = None
            m.p2_partner = None
            if r.title_id in ("world", "ic") and self.title_holder(r.title_id) in (m.p1, m.p2):
                m.title_id = r.title_id
            elif m.title_id in ("world", "ic") and self.title_holder(m.title_id) not in (m.p1, m.p2):
                m.title_id = None
            elif m.title_id == "tag":
                m.title_id = None
        m.rivalry_id = r.rivalry_id
        if r.heat >= 70 and m.pre_angle == "none":
            m.pre_angle = "staredown"
        return True

    # ---- Booker Slot Editing Helpers (Keyboard + Mouse Direct Setters) ----
    def _validate_match_title(self, m: BookedMatch) -> None:
        if m.title_id is None:
            return
        if m.title_id == "tag":
            tag_belt = self.titles.get("tag")
            if m.mode != "tag" or tag_belt is None:
                m.title_id = None
                return
            cp = tag_belt.holder_pair()
            if {m.p1, m.p1_partner} != cp and {m.p2, m.p2_partner} != cp:
                m.title_id = None
        elif m.title_id in ("world", "ic"):
            if m.mode not in SINGLES_TITLE_MODES or self.title_holder(m.title_id) not in (m.p1, m.p2):
                m.title_id = None
        else:
            m.title_id = None

    def set_match_mode(self, slot_idx: int, mode: str) -> None:
        m = self.card[slot_idx]
        if m.played or mode not in BOOKABLE_MODES:
            return
        m.mode = mode
        if mode == "tag":
            if m.title_id != "tag":
                m.title_id = None
            pool = self.roster_ids()
            used = {m.p1, m.p2}
            if not m.p1_partner or m.p1_partner in used:
                m.p1_partner = next((x for x in pool if x not in used), m.p1)
            used.add(m.p1_partner)
            if not m.p2_partner or m.p2_partner in used:
                m.p2_partner = next((x for x in pool if x not in used), m.p2)
        elif mode not in SINGLES_TITLE_MODES:
            m.title_id = None
        elif m.title_id == "tag":
            m.title_id = None
        self._validate_match_title(m)
        self._link_card_rivalries()

    def set_match_title(self, slot_idx: int, title_id: Optional[str]) -> None:
        m = self.card[slot_idx]
        if m.played:
            return
        if m.mode == "tag":
            if title_id != "tag":
                m.title_id = None
                self._link_card_rivalries()
                return
            tag_belt = self.titles.get("tag")
            if tag_belt is None or not tag_belt.holder_partner:
                return
            c1, c2 = tag_belt.holder, tag_belt.holder_partner
            m.title_id = "tag"
            if {m.p1, m.p1_partner} != {c1, c2} and {m.p2, m.p2_partner} != {c1, c2}:
                m.p1, m.p1_partner = c1, c2
                if m.p2 in (c1, c2) or m.p2_partner in (c1, c2) or not m.p2_partner or m.p2 == m.p2_partner:
                    ranks = self.contender_rankings("tag", limit=4)
                    opp = next((r["members"] for r in ranks if not (set(r["members"]) & {c1, c2})), None)
                    if opp is not None:
                        m.p2, m.p2_partner = opp
                    else:
                        pool = [x for x in self.roster_ids() if x not in (c1, c2)]
                        m.p2, m.p2_partner = pool[0], pool[1]
            self._link_card_rivalries()
            return

        if m.mode not in SINGLES_TITLE_MODES:
            return
        nxt = title_id if title_id in ("world", "ic") else None
        m.title_id = nxt
        if nxt is not None:
            holder = self.title_holder(nxt)
            if holder not in (m.p1, m.p2):
                m.p1 = holder
                if m.p2 == holder:
                    pool = self.roster_ids()
                    m.p2 = next((x for x in pool if x != holder), "macho")
        self._link_card_rivalries()

    def set_wrestler(self, slot_idx: int, field_name: str, lid: str) -> bool:
        """Directly assign a wrestler portrait click into p1 / p2 / p1_partner / p2_partner clone-free."""
        m = self.card[slot_idx]
        if m.played or field_name not in ("p1", "p2", "p1_partner", "p2_partner"):
            return False
        pool = self.roster_ids()
        if lid not in pool:
            return False
        # If wrestler is already in another slot of this match, swap them smoothly!
        active_fields = ("p1", "p2", "p1_partner", "p2_partner") if m.mode == "tag" else ("p1", "p2")
        cur_val = getattr(m, field_name, None)
        for fn in active_fields:
            if fn != field_name and getattr(m, fn, None) == lid:
                setattr(m, fn, cur_val)
                break
        setattr(m, field_name, lid)
        self._validate_match_title(m)
        self._link_card_rivalries()
        return True

    def set_match_angles(self, slot_idx: int, pre_angle: Optional[str] = None, post_angle: Optional[str] = None) -> None:
        m = self.card[slot_idx]
        if m.played:
            return
        if pre_angle is not None and pre_angle in PRE_ANGLES:
            m.pre_angle = pre_angle
        if post_angle is not None and post_angle in POST_ANGLES:
            m.post_angle = post_angle

    def swap_match_sides(self, slot_idx: int) -> bool:
        m = self.card[slot_idx]
        if m.played or m.mode == "rumble":
            return False
        m.p1, m.p2 = m.p2, m.p1
        if m.mode == "tag":
            m.p1_partner, m.p2_partner = m.p2_partner, m.p1_partner
        return True

    def swap_match_slots(self, idx_a: int, idx_b: int) -> bool:
        """Reorder card slots (e.g., promote a Blood Feud up to Main Event) while preserving labels."""
        n = len(self.card)
        if not (0 <= idx_a < n and 0 <= idx_b < n) or idx_a == idx_b:
            return False
        ma, mb = self.card[idx_a], self.card[idx_b]
        if ma.played or mb.played:
            return False
        la, lb = ma.label, mb.label
        self.card[idx_a], self.card[idx_b] = mb, ma
        self.card[idx_a].slot_idx, self.card[idx_b].slot_idx = idx_a, idx_b
        self.card[idx_a].label, self.card[idx_b].label = la, lb
        return True

    def sim_all_remaining(self) -> list[dict[str, Any]]:
        outs: list[dict[str, Any]] = []
        for idx, m in enumerate(self.card):
            if not m.played:
                outs.append(self.quick_sim_match(idx))
        return outs
    def cycle_match_mode(self, slot_idx: int, step: int = 1) -> None:
        m = self.card[slot_idx]
        if m.played:
            return
        cur = BOOKABLE_MODES.index(m.mode) if m.mode in BOOKABLE_MODES else 0
        nxt = BOOKABLE_MODES[(cur + step) % len(BOOKABLE_MODES)]
        self.set_match_mode(slot_idx, nxt)

    def cycle_match_title(self, slot_idx: int) -> None:
        m = self.card[slot_idx]
        if m.played:
            return
        if m.mode == "tag":
            self.set_match_title(slot_idx, None if m.title_id == "tag" else "tag")
            return
        if m.mode not in SINGLES_TITLE_MODES:
            return
        opts: tuple[Optional[str], ...] = (None, "world", "ic")
        cur = opts.index(m.title_id) if m.title_id in opts else 0
        self.set_match_title(slot_idx, opts[(cur + 1) % len(opts)])

    def cycle_wrestler(self, slot_idx: int, field_name: str, step: int = 1) -> None:
        """Cycle p1 / p2 / p1_partner / p2_partner clone-free across the live 3D legends."""
        m = self.card[slot_idx]
        if m.played:
            return
        pool = self.roster_ids()
        cur_id = getattr(m, field_name, None) or pool[0]
        others = {
            getattr(m, fn)
            for fn in ("p1", "p2", "p1_partner", "p2_partner")
            if fn != field_name and getattr(m, fn) is not None and (m.mode == "tag" or fn in ("p1", "p2"))
        }
        idx = pool.index(cur_id) if cur_id in pool else 0
        for _ in range(len(pool)):
            idx = (idx + step) % len(pool)
            cand = pool[idx]
            if cand not in others:
                setattr(m, field_name, cand)
                break
        # If title was on the line and champion was removed, drop title automatically
        self._validate_match_title(m)
        self._link_card_rivalries()

    # ---- Recording Results & Quick-Sim ----
    def record_match_result(
        self,
        slot_idx: int,
        winner_id: Optional[str],
        stars: float = 3.5,
        winner_side: Optional[int] = None,
    ) -> dict[str, Any]:
        """Record a completed booked match (played live in 3D or quick-simulated),
        update W-L records, process championship changes/defenses, and award the
        Royal Rumble -> WrestleMania World Title Shot!"""
        m = self.card[slot_idx]
        m.played = True
        riv = self.find_rivalry_for_match(m)
        riv_bonus = riv.star_bonus() if riv is not None else 0.0
        import fed_depth
        mor = fed_depth.morale_star_mod(self, (m.p1, m.p2, m.p1_partner, m.p2_partner))   # WRC12.4
        m.stars = round(max(0.5, min(5.0, float(stars) + riv_bonus + mor)), 2)
        m.winner_id = winner_id
        m.winner_side = winner_side
        m.title_changed = False

        outcome: dict[str, Any] = {
            "headline": f"{_legend_name(winner_id)} WINS!" if winner_id else "DRAW",
            "subline": f"{self.show_name()}  •  {m.stars:.2f}/5",
            "is_title": bool(m.title_id),
            "outcome": "WIN",
        }

        if m.mode == "rumble":
            if winner_id:
                self._add_record(winner_id, True)
                self.rumble_winner = winner_id
                self.rumble_shot_pending = True
                self.rumble_winner_year = self.year
                m.summary = f"{_legend_name(winner_id)} WON THE 20-MAN ROYAL RUMBLE!"
                outcome["headline"] = "ROYAL RUMBLE WINNER!!"
                outcome["subline"] = f"{_legend_name(winner_id)} EARNS A WRESTLEMANIA WORLD TITLE SHOT!"
                outcome["is_title"] = True
                outcome["outcome"] = "NEW_CHAMPION"
            else:
                m.summary = "ROYAL RUMBLE ENDED IN NO CONTEST"
            return outcome

        # Determine winning & losing sides for Singles / Tag / Specialty
        if winner_side is None and winner_id is not None:
            if winner_id in (m.p1, m.p1_partner):
                winner_side = 0
            elif winner_id in (m.p2, m.p2_partner):
                winner_side = 1
        m.winner_side = winner_side

        if m.mode == "tag":
            team0 = [x for x in (m.p1, m.p1_partner) if x]
            team1 = [x for x in (m.p2, m.p2_partner) if x]
            tm0 = self.find_team_for_pair(m.p1, m.p1_partner)
            tm1 = self.find_team_for_pair(m.p2, m.p2_partner)
            lbl0 = tm0.name if tm0 is not None else f"{_legend_name(m.p1)} & {_legend_name(m.p1_partner or m.p1)}"
            lbl1 = tm1.name if tm1 is not None else f"{_legend_name(m.p2)} & {_legend_name(m.p2_partner or m.p2)}"
            if winner_side in (0, 1):
                win_pair = team0 if winner_side == 0 else team1
                lose_pair = team1 if winner_side == 0 else team0
                win_tm = tm0 if winner_side == 0 else tm1
                lose_tm = tm1 if winner_side == 0 else tm0
                win_lbl = lbl0 if winner_side == 0 else lbl1
                lose_lbl = lbl1 if winner_side == 0 else lbl0
                for x in win_pair:
                    self._add_record(x, True)
                for x in lose_pair:
                    self._add_record(x, False)
                if win_tm is not None:
                    win_tm.wins += 1
                if lose_tm is not None:
                    lose_tm.losses += 1
                m.winner_id = win_pair[0]
                m.summary = f"{win_lbl} DEF. {lose_lbl}"
                outcome["headline"] = "TAG TEAM VICTORY!"

                # World Tag Team Championship processing!
                if m.title_id == "tag" and "tag" in self.titles and len(win_pair) >= 2:
                    belt = self.titles["tag"]
                    old_pair = belt.holder_pair()
                    old_lbl = belt.holder_label()
                    if set(win_pair) != old_pair:
                        belt.holder = win_pair[0]
                        belt.holder_partner = win_pair[1]
                        belt.team_name = win_lbl
                        _close_reign(belt)
                        belt.defenses = 0
                        belt.won_at = f"{self.show_name()} ({self.short_date()})"
                        belt.history.append({
                            "winner": win_pair[0],
                            "winner_partner": win_pair[1],
                            "team_name": win_lbl,
                            "defeated": old_lbl,
                            "event": self.show_name(),
                            "date": self.short_date(),
                        })
                        m.title_changed = True
                        m.summary = f"NEW WORLD TAG CHAMPS: {win_lbl}!"
                        outcome["headline"] = "NEW WORLD TAG TEAM CHAMPIONS!!"
                        outcome["subline"] = f"{win_lbl} DEFEAT {old_lbl}!"
                        outcome["outcome"] = "NEW_CHAMPION"
                        self._push_news(f"TITLE CHANGE: {win_lbl} WON THE WORLD TAG TEAM TITLES!")
                        if win_tm is not None and self.manual_contenders.get("tag") == win_tm.team_id:
                            self.manual_contenders.pop("tag", None)
                    else:
                        belt.defenses += 1
                        m.summary = f"{win_lbl} RETAINED WORLD TAG TITLES (DEF #{belt.defenses})"
                        outcome["headline"] = "WORLD TAG TEAM TITLES RETAINED!"
                        outcome["subline"] = f"{win_lbl}  •  DEFENSE #{belt.defenses}"
                        outcome["outcome"] = "TITLE_RETAINED"
            else:
                m.summary = "TAG TEAM DRAW"
                outcome["headline"] = "DRAW"
                if m.title_id == "tag" and "tag" in self.titles:
                    outcome["subline"] = f"{self.titles['tag'].holder_label()} RETAIN ON DRAW"
        elif winner_id is not None:
            # Singles / Cage / LMS / FCA / Tables
            loser_id = m.p2 if winner_id == m.p1 else m.p1
            self._add_record(winner_id, True)
            self._add_record(loser_id, False)
            m.summary = f"{_legend_name(winner_id)} DEF. {_legend_name(loser_id)}"

            # Championship processing!
            if m.title_id in self.titles:
                belt = self.titles[m.title_id]
                old_holder = belt.holder
                if winner_id != old_holder:
                    belt.holder = winner_id
                    _close_reign(belt)
                    belt.defenses = 0
                    belt.won_at = f"{self.show_name()} ({self.short_date()})"
                    belt.history.append({
                        "winner": winner_id,
                        "defeated": old_holder,
                        "event": self.show_name(),
                        "date": self.short_date(),
                    })
                    m.title_changed = True
                    m.summary = f"NEW {TITLE_DEFS[m.title_id]['short']}: {_legend_name(winner_id)}!"
                    outcome["headline"] = f"NEW {TITLE_DEFS[m.title_id]['short']}!!"
                    outcome["subline"] = f"{_legend_name(winner_id)} DEFEATS {_legend_name(old_holder)}!"
                    outcome["outcome"] = "NEW_CHAMPION"
                else:
                    belt.defenses += 1
                    m.summary = f"{_legend_name(winner_id)} RETAINED {TITLE_DEFS[m.title_id]['short']} (DEF #{belt.defenses})"
                    outcome["headline"] = f"{TITLE_DEFS[m.title_id]['short']} RETAINED!"
                    outcome["subline"] = f"{_legend_name(winner_id)}  •  DEFENSE #{belt.defenses}"
                    outcome["outcome"] = "TITLE_RETAINED"

            if m.is_rumble_shot:
                self.rumble_shot_pending = False
        else:
            m.summary = f"{_legend_name(m.p1)} vs {_legend_name(m.p2)} — DRAW"
            outcome["headline"] = "DRAW — NO CONTEST"
            if m.title_id in self.titles:
                outcome["subline"] = f"{_legend_name(self.titles[m.title_id].holder)} RETAINS ON DRAW"

        # Track Match of the Year front-runner
        if m.stars > 0.0 and (self.best_match_year is None or m.stars >= float(self.best_match_year.get("stars", 0.0))):
            self.best_match_year = {
                "stars": m.stars,
                "summary": m.summary,
                "event": self.show_name(),
                "date": self.short_date(),
            }

        # Live 3D Post-Match Angle payoff banner metadata
        if m.post_angle == "beatdown":
            outcome["post_angle_code"] = "beatdown"
            outcome["post_angle_text"] = "POST-MATCH BEATDOWN!! OFFICIALS RUSH THE RING!"
        elif m.post_angle == "run_in":
            outcome["post_angle_code"] = "run_in"
            outcome["post_angle_text"] = "RIVAL RUN-IN AFTER THE BELL!! CHAOS IN THE ARENA!"
        elif m.post_angle == "handshake":
            outcome["post_angle_code"] = "handshake"
            outcome["post_angle_text"] = "SIGN OF RESPECT — BOTH COMPETITORS SHAKE HANDS!"

        # Process linked Rivalry & Pre/Post-Match Angle Heat!
        angle_delta = PRE_ANGLE_HEAT.get(m.pre_angle, 0) + POST_ANGLE_HEAT.get(m.post_angle, 0)
        if riv is not None:
            base_heat = 10 if self.is_ppv else 7
            total_delta = base_heat + angle_delta
            beat_parts = [m.summary]
            if m.pre_angle != "none":
                beat_parts.append(PRE_ANGLE_LABELS.get(m.pre_angle, m.pre_angle.upper()))
            if m.post_angle != "none":
                beat_parts.append(POST_ANGLE_LABELS.get(m.post_angle, m.post_angle.upper()))
            self.escalate_rivalry(riv.rivalry_id, total_delta, " • ".join(beat_parts))
            outcome["rivalry_note"] = f"{riv.intensity_label()}  •  HEAT {riv.heat}/100"
            # AAA-6: Auto-resolve rivalry blowoff cleanly at target PPV month!
            if self.is_ppv and riv.target_ppv_month == self.month:
                self.end_rivalry(riv.rivalry_id, f"PPV BLOWOFF SETTLED AT {self.show_name()}")
                outcome["rivalry_note"] = f"PPV BLOWOFF SETTLED! ({self.show_name()})"
        elif m.title_changed and winner_id is not None and m.mode == "tag":
            sa = [m.p1, m.p1_partner] if m.p1_partner else [m.p1]
            sb = [m.p2, m.p2_partner] if m.p2_partner else [m.p2]
            sparked = self.create_rivalry(sa, sb, kind="tag", heat=52, title_id="tag")
            if sparked is not None:
                outcome["rivalry_note"] = f"TAG REMATCH FEUD IGNITED  •  HEAT {sparked.heat}/100"
        elif m.title_changed and winner_id is not None and m.mode != "tag":
            loser_id = m.p2 if winner_id == m.p1 else m.p1
            sparked = self.create_rivalry([winner_id], [loser_id], kind="singles", heat=48, title_id=m.title_id)
            if sparked is not None:
                outcome["rivalry_note"] = f"REMATCH FEUD IGNITED  •  HEAT {sparked.heat}/100"
        elif (m.pre_angle == "ambush" or m.post_angle in ("beatdown", "run_in")) and m.mode != "rumble":
            sa = [m.p1, m.p1_partner] if (m.mode == "tag" and m.p1_partner) else [m.p1]
            sb = [m.p2, m.p2_partner] if (m.mode == "tag" and m.p2_partner) else [m.p2]
            sparked = self.create_rivalry(sa, sb, kind="tag" if m.mode == "tag" else "singles", heat=42 + max(0, angle_delta // 2), title_id=m.title_id)
            if sparked is not None:
                outcome["rivalry_note"] = f"NEW RIVALRY SPARKED  •  HEAT {sparked.heat}/100"

        return outcome

    def quick_sim_match(self, slot_idx: int) -> dict[str, Any]:
        """Instant booker simulation for any match on the card the user skips playing manually."""
        import roster
        m = self.card[slot_idx]
        if m.played:
            return {"headline": m.summary, "subline": f"{m.stars:.2f}/5", "is_title": bool(m.title_id), "outcome": "WIN"}
        rng = random.Random(self.year * 9973 + self.month * 317 + self.week * 47 + slot_idx * 13 + self.seed_counter)
        self.seed_counter += 1

        if m.mode == "rumble":
            pool = self.roster_ids()
            from ratings import fed_sim_rating
            weights = []
            for lid in pool:
                w_rec, l_rec = self.record_for(lid)
                score = fed_sim_rating(lid) + max(0, w_rec - l_rec) * 0.12
                weights.append(max(0.2, score))
            winner = rng.choices(pool, weights=weights, k=1)[0]
            stars = round(rng.uniform(3.75, 4.95), 2)
            return self.record_match_result(slot_idx, winner, stars=stars)

        def _rating(lid: str) -> float:
            from ratings import fed_sim_rating
            w_rec, l_rec = self.record_for(lid)
            bonus = 0.18 if lid in (self.title_holder("world"), self.title_holder("ic")) else 0.0
            return fed_sim_rating(lid) + bonus + (w_rec - l_rec) * 0.05

        s0 = _rating(m.p1) + (_rating(m.p1_partner) if (m.mode == "tag" and m.p1_partner) else 0.0)
        s1 = _rating(m.p2) + (_rating(m.p2_partner) if (m.mode == "tag" and m.p2_partner) else 0.0)
        p0_prob = max(0.25, min(0.75, 0.5 + (s0 - s1) * 0.25))
        side = 0 if rng.random() < p0_prob else 1
        win_id = m.p1 if side == 0 else m.p2
        base_stars = 3.6 if self.is_ppv else 3.1
        if m.title_id:
            base_stars += 0.45
        stars = round(min(5.0, max(2.0, base_stars + rng.uniform(-0.55, 0.95))), 2)
        return self.record_match_result(slot_idx, win_id, stars=stars, winner_side=side)

    # ---- Calendar Advancement ----
    def advance_calendar(self) -> dict[str, Any]:
        """Archive the completed show and advance to the next Monday Weekly Show or Saturday PPV."""
        summary = {
            "year": self.year,
            "month": self.month,
            "week": self.week,
            "show_kind": self.show_kind,
            "show_name": self.show_name(),
            "date": self.short_date(),
            "avg_stars": self.show_avg_stars(),
            "results": [m.summary for m in self.card],
            "workers": sorted({x for m in self.card for x in (m.p1, m.p2, m.p1_partner, m.p2_partner) if x}),
        }
        import fed_depth
        summary["ratings"] = fed_depth.after_show(self)        # WRC12.4: TV rating, money, morale, contracts
        self.show_history.append(summary)
        self.show_history = self.show_history[-36:]

        if self.show_kind == "weekly":
            if self.week < WEEKS_PER_MONTH:
                self.week += 1
                self.show_kind = "weekly"
                self.ring_theme = self.default_ring
            else:
                # Week 4 Monday -> Week 4 Saturday Pay-Per-View!
                self.show_kind = "ppv"
                self.ring_theme = self.ppv_ring_for(self.month)
        else:
            # Week 4 Saturday PPV -> Next Month Week 1 Monday!
            self.show_kind = "weekly"
            self.week = 1
            self.ring_theme = self.default_ring
            if self.month < 12:
                self.month += 1
            else:
                # Completed full 12-month year -> Archive Year-End Awards & Hall of Fame!
                awards = self.compute_year_awards(target_year=self.year)
                self.year_awards.append(awards)
                self.year_awards = self.year_awards[-12:]
                self._push_news(f"YEAR {self.year} AWARDS: WOTY {awards['wrestler_of_year']} • MOTY {awards['match_of_year'][:34]}")
                self.best_match_year = None
                self.month = 1
                self.year += 1

        self.card = []
        for r in self.active_rivalries():
            r.weeks_active += 1
        self.auto_book_card(force=True)
        return summary

    # ---- Serialization ----
    def to_dict(self) -> dict[str, Any]:
        return {
            "version": 5,
            "year": int(self.year),
            "month": int(self.month),
            "week": int(self.week),
            "show_kind": self.show_kind,
            "ring_theme": self.ring_theme,
            "fed_name": self.fed_name,
            "weekly_show_name": self.weekly_show_name,
            "default_ring": self.default_ring,
            "ai_difficulty": self.ai_difficulty,
            "entrances_enabled": bool(self.entrances_enabled),
            "titles": {k: v.to_dict() for k, v in self.titles.items()},
            "rumble_winner": self.rumble_winner,
            "rumble_shot_pending": bool(self.rumble_shot_pending),
            "rumble_winner_year": int(self.rumble_winner_year),
            "records": {k: dict(v) for k, v in self.records.items()},
            "streaks": {str(k): int(v) for k, v in self.streaks.items()},
            "card": [m.to_dict() for m in self.card],
            "show_history": list(self.show_history[-64:]),
            "rivalries": [r.to_dict() for r in self.rivalries[-24:]],
            "teams": [t.to_dict() for t in self.teams[-24:]],
            "roster_alignment": dict(self.roster_alignment),
            "manual_contenders": dict(self.manual_contenders),
            "prebooked_ppv": {str(k): list(v) for k, v in self.prebooked_ppv.items() if v},
            "ppv_ring_overrides": {str(k): str(v) for k, v in self.ppv_ring_overrides.items() if v in VALID_RING_IDS},
            "year_awards": list(self.year_awards[-12:]),
            "best_match_year": dict(self.best_match_year) if isinstance(self.best_match_year, dict) else None,
            "news_feed": list(self.news_feed[:24]),
            "rivalry_seq": int(self.rivalry_seq),
            "team_seq": int(self.team_seq),
            "seed_counter": int(self.seed_counter),
            "gm_mode": bool(self.gm_mode),
            "budget": int(self.budget),
            "tv_rating": float(self.tv_rating),
            "rival_rating": float(self.rival_rating),
            "brand_map": dict(self.brand_map),
            "fatigue": dict(self.fatigue),
            "morale": dict(self.morale),
            "mitb_holder": self.mitb_holder,
            "pending_promos": list(self.pending_promos[-12:]),
            "custom_commentary": list(self.custom_commentary[-16:]),
            "contracts": {k: dict(v) for k, v in self.contracts.items()},
            "free_agents": list(self.free_agents),
            "ratings_history": list(self.ratings_history[-600:]),
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "FederationState":
        import save_schema
        d = save_schema.migrate("federation", d)        # WRC12.5
        pool = _available_3d_roster()
        titles_raw = d.get("titles") or {}
        titles: dict[str, TitleBelt] = {}
        for bid in ("world", "ic"):
            if bid in titles_raw and isinstance(titles_raw[bid], dict):
                titles[bid] = TitleBelt.from_dict(titles_raw[bid])
            else:
                holder = "hogan" if bid == "world" else "perfect"
                titles[bid] = TitleBelt(bid, TITLE_DEFS[bid]["name"], holder)
        if "tag" in titles_raw and isinstance(titles_raw["tag"], dict):
            titles["tag"] = TitleBelt.from_dict(titles_raw["tag"])
        else:
            if "ax" in pool and "smash" in pool:
                th1, th2, tnm = "ax", "smash", "DEMOLITION"
            elif "hawk" in pool and "animal" in pool:
                th1, th2, tnm = "hawk", "animal", "THE LEGION OF DOOM"
            else:
                th1, th2 = pool[0], (pool[1] if len(pool) > 1 else pool[0])
                tnm = f"{_legend_name(th1)} & {_legend_name(th2)}"
            titles["tag"] = TitleBelt(
                "tag", TITLE_DEFS["tag"]["name"], th1,
                defenses=0, won_at="YEAR 1 • INAUGURAL",
                holder_partner=th2, team_name=tnm,
            )

        raw_teams = [TagTeam.from_dict(t) for t in (d.get("teams") or []) if isinstance(t, dict)]
        def_ring = str(d.get("default_ring", "wwf"))
        if def_ring not in VALID_RING_IDS:
            def_ring = "wwf"
        diff = str(d.get("ai_difficulty", "NORMAL")).upper()
        if diff not in VALID_DIFFICULTIES:
            diff = "NORMAL"
        st = cls(
            year=int(d.get("year", 1)),
            month=max(1, min(12, int(d.get("month", 1)))),
            week=max(1, min(WEEKS_PER_MONTH, int(d.get("week", 1)))),
            show_kind=str(d.get("show_kind", "weekly")),
            ring_theme=str(d.get("ring_theme", def_ring)),
            fed_name=str(d.get("fed_name", "EMPIRE SPORTS PRO WRESTLING")).upper()[:28] or "EMPIRE SPORTS PRO WRESTLING",
            weekly_show_name=str(d.get("weekly_show_name", WEEKLY_SHOW_NAME)).upper()[:28] or WEEKLY_SHOW_NAME,
            default_ring=def_ring,
            ai_difficulty=diff,
            entrances_enabled=bool(d.get("entrances_enabled", True)),
            titles=titles,
            rumble_winner=d.get("rumble_winner"),
            rumble_shot_pending=bool(d.get("rumble_shot_pending", False)),
            rumble_winner_year=int(d.get("rumble_winner_year", 0)),
            records={str(k): {"w": int(v.get("w", 0)), "l": int(v.get("l", 0))}
                     for k, v in (d.get("records") or {}).items() if isinstance(v, dict)},
            streaks={str(k): int(v) for k, v in (d.get("streaks") or {}).items()},
            card=[BookedMatch.from_dict(m) for m in (d.get("card") or []) if isinstance(m, dict)],
            show_history=list(d.get("show_history") or []),
            rivalries=[Rivalry.from_dict(r) for r in (d.get("rivalries") or []) if isinstance(r, dict)],
            teams=raw_teams,
            roster_alignment={str(k): str(v).upper() for k, v in (d.get("roster_alignment") or {}).items() if str(v).upper() in ("FACE", "HEEL")},
            manual_contenders={str(k): str(v) for k, v in (d.get("manual_contenders") or {}).items() if k in TITLE_DEFS and v},
            prebooked_ppv={str(k): list(v) for k, v in (d.get("prebooked_ppv") or {}).items() if isinstance(v, list)},
            ppv_ring_overrides={str(k): str(v) for k, v in (d.get("ppv_ring_overrides") or {}).items() if str(v) in VALID_RING_IDS},
            year_awards=[dict(a) for a in (d.get("year_awards") or []) if isinstance(a, dict)],
            best_match_year=dict(d["best_match_year"]) if isinstance(d.get("best_match_year"), dict) else None,
            news_feed=[str(x) for x in (d.get("news_feed") or [])],
            rivalry_seq=int(d.get("rivalry_seq", 1 + len(d.get("rivalries") or []))),
            team_seq=int(d.get("team_seq", 1 + len(raw_teams))),
            seed_counter=int(d.get("seed_counter", 1000)),
            gm_mode=bool(d.get("gm_mode", False)),
            budget=int(d.get("budget", 250000)),
            tv_rating=float(d.get("tv_rating", 3.2)),
            rival_rating=float(d.get("rival_rating", 3.0)),
            brand_map={str(k): str(v) for k, v in (d.get("brand_map") or {}).items()},
            fatigue={str(k): int(v) for k, v in (d.get("fatigue") or {}).items()},
            morale={str(k): int(v) for k, v in (d.get("morale") or {}).items()},
            mitb_holder=d.get("mitb_holder"),
            pending_promos=[dict(x) for x in (d.get("pending_promos") or []) if isinstance(x, dict)],
            custom_commentary=[str(x) for x in (d.get("custom_commentary") or [])],
            contracts={str(k): {"shows": int(v.get("shows", 0)), "salary": int(v.get("salary", 0))}
                       for k, v in (d.get("contracts") or {}).items() if isinstance(v, dict)},
            free_agents=[str(x) for x in (d.get("free_agents") or [])],
            ratings_history=[dict(x) for x in (d.get("ratings_history") or []) if isinstance(x, dict)],
        )
        if not st.teams:
            st._seed_default_teams()
        if not st.card:
            st.auto_book_card(force=True)
        else:
            st._link_card_rivalries()
        return st


def new_federation(
    world_champ: str = "hogan",
    ic_champ: str = "perfect",
    *,
    fed_name: str = "EMPIRE SPORTS PRO WRESTLING",
    weekly_show_name: str = WEEKLY_SHOW_NAME,
    default_ring: str = "wwf",
    ai_difficulty: str = "NORMAL",
    entrances_enabled: bool = True,
) -> FederationState:
    pool = _available_3d_roster()
    wc = world_champ if world_champ in pool else pool[0]
    ic = ic_champ if (ic_champ in pool and ic_champ != wc) else next((x for x in pool if x != wc), pool[0])
    use_ring = default_ring if default_ring in VALID_RING_IDS else "wwf"
    use_diff = str(ai_difficulty).upper() if str(ai_difficulty).upper() in VALID_DIFFICULTIES else "NORMAL"
    if "ax" in pool and "smash" in pool:
        tc1, tc2, tnm = "ax", "smash", "DEMOLITION"
    elif "hawk" in pool and "animal" in pool:
        tc1, tc2, tnm = "hawk", "animal", "THE LEGION OF DOOM"
    else:
        tc1, tc2 = pool[0], (pool[1] if len(pool) > 1 else pool[0])
        tnm = f"{_legend_name(tc1)} & {_legend_name(tc2)}"
    st = FederationState(
        year=1,
        month=1,
        week=1,
        show_kind="weekly",
        ring_theme=use_ring,
        fed_name=str(fed_name or "EMPIRE SPORTS PRO WRESTLING").strip().upper()[:28] or "EMPIRE SPORTS PRO WRESTLING",
        weekly_show_name=str(weekly_show_name or WEEKLY_SHOW_NAME).strip().upper()[:28] or WEEKLY_SHOW_NAME,
        default_ring=use_ring,
        ai_difficulty=use_diff,
        entrances_enabled=bool(entrances_enabled),
        titles={
            "world": TitleBelt("world", TITLE_DEFS["world"]["name"], wc, defenses=0, won_at="YEAR 1 • INAUGURAL"),
            "ic":    TitleBelt("ic",    TITLE_DEFS["ic"]["name"],    ic, defenses=0, won_at="YEAR 1 • INAUGURAL"),
            "tag":   TitleBelt("tag",   TITLE_DEFS["tag"]["name"],   tc1, defenses=0, won_at="YEAR 1 • INAUGURAL",
                               holder_partner=tc2, team_name=tnm),
        },
        roster_alignment={lid: DEFAULT_ALIGNMENTS.get(lid, "FACE") for lid in pool},
    )
    st._seed_default_teams()
    # Seed 2 iconic starter feuds so Federation Mode feels alive from Week 1!
    rival_w = "undertaker" if ("undertaker" in pool and "undertaker" != wc) else next((x for x in pool if x not in (wc, ic)), ic)
    st.create_rivalry([wc], [rival_w], kind="singles", heat=52, title_id="world", target_ppv_month=3)
    if all(x in pool for x in ("ax", "smash", "hawk", "animal")):
        st.create_rivalry(["ax", "smash"], ["hawk", "animal"], kind="tag", heat=64, title_id="tag", target_ppv_month=2)
    else:
        rival_ic = "bret" if ("bret" in pool and "bret" not in (wc, ic, rival_w)) else next((x for x in pool if x not in (wc, ic, rival_w)), wc)
        st.create_rivalry([ic], [rival_ic], kind="singles", heat=44, title_id="ic", target_ppv_month=2)
    st.auto_book_card(force=True)
    return st


class FederationStore:
    """Multi-slot (Slots 1..3) JSON-backed persistence for Federation Mode."""

    def __init__(self, path: Optional[Path] = None, slot: int = 1) -> None:
        self._explicit_path: Optional[Path] = Path(path) if path is not None else None
        self.active_slot: int = max(1, min(MAX_SAVE_SLOTS, int(slot)))
        self.path: Path = self._slot_path(self.active_slot)
        self.state: Optional[FederationState] = None
        self.load()

    def _slot_path(self, slot: int) -> Path:
        s = max(1, min(MAX_SAVE_SLOTS, int(slot)))
        if self._explicit_path is not None:
            if s == 1:
                return self._explicit_path
            return self._explicit_path.with_name(f"{self._explicit_path.stem}_slot{s}{self._explicit_path.suffix}")
        return default_save_path(s)

    def switch_slot(self, slot: int) -> Optional[FederationState]:
        s = max(1, min(MAX_SAVE_SLOTS, int(slot)))
        if self.state is not None:
            self.save()
        self.active_slot = s
        self.path = self._slot_path(s)
        self.load()
        return self.state

    def slot_summary(self, slot: int) -> dict[str, Any]:
        s = max(1, min(MAX_SAVE_SLOTS, int(slot)))
        if s == self.active_slot and self.state is not None:
            st = self.state
            return {
                "slot": s, "exists": True, "fed_name": st.fed_name,
                "date": st.short_date(), "world_champ": _legend_name(st.title_holder("world")),
                "ring": st.default_ring.upper(), "shows": len(st.show_history),
            }
        p = self._slot_path(s)
        if not p.exists():
            return {"slot": s, "exists": False, "fed_name": "EMPTY SAVE SLOT", "date": "—", "world_champ": "—", "ring": "—", "shows": 0}
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            st = FederationState.from_dict(raw)
            return {
                "slot": s, "exists": True, "fed_name": st.fed_name,
                "date": st.short_date(), "world_champ": _legend_name(st.title_holder("world")),
                "ring": st.default_ring.upper(), "shows": len(st.show_history),
            }
        except Exception:
            return {"slot": s, "exists": False, "fed_name": "EMPTY SAVE SLOT", "date": "—", "world_champ": "—", "ring": "—", "shows": 0}

    def load(self) -> None:
        if not self.path.exists():
            self.state = None
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(raw, dict) and raw.get("titles"):
                self.state = FederationState.from_dict(raw)
            else:
                self.state = None
        except Exception:
            self.state = None

    def save(self) -> None:
        if self.state is None:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.state.to_dict(), indent=2), encoding="utf-8")
        except Exception:
            pass

    def ensure_active(self, world_champ: str = "hogan", ic_champ: str = "perfect") -> FederationState:
        if self.state is None:
            self.state = new_federation(world_champ=world_champ, ic_champ=ic_champ)
            self.save()
        return self.state

    def start_new(
        self,
        world_champ: str = "hogan",
        ic_champ: str = "perfect",
        *,
        fed_name: str = "EMPIRE SPORTS PRO WRESTLING",
        weekly_show_name: str = WEEKLY_SHOW_NAME,
        default_ring: str = "wwf",
        ai_difficulty: str = "NORMAL",
        entrances_enabled: bool = True,
    ) -> FederationState:
        self.state = new_federation(
            world_champ=world_champ,
            ic_champ=ic_champ,
            fed_name=fed_name,
            weekly_show_name=weekly_show_name,
            default_ring=default_ring,
            ai_difficulty=ai_difficulty,
            entrances_enabled=entrances_enabled,
        )
        self.save()
        return self.state
