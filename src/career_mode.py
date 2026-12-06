"""Classic 32-Bit Arcade Career Mode: WWF World Heavyweight & WWF Intercontinental Championship Ladders.

Provides:
  - Two distinct 6-rung Championship Ladders (WWF Intercontinental & WWF World Heavyweight)
    built from the 24-legend roster, escalating across authentic WWF PPV show arenas
    (CLASSIC WWF, ROYAL RUMBLE, SURVIVOR SERIES, SUMMERSLAM, WRESTLEMANIA) and stipulations
    (SINGLES, NO DQ, STEEL CAGE, LADDER).
  - Automatic clone-free opponent substitution whenever the player chooses a legend who
    normally occupies a ladder rung.
  - Persistent JSON career save (`career_save.json`), Championship Trophy Case, Double-Champion
    tracking, and endless Post-Title Defense mode.
  - Dedicated 1280x720 32-Bit Arcade Career Hub screen (`CareerHubScreen`) with custom-drawn
    Winged Eagle & Classic Intercontinental championship belts.
"""

from __future__ import annotations

import json
import math
import os
import shutil
from typing import Any

import pygame

from roster import ROSTER, ROSTER_BY_ID, active_only, playable_id, playable_ids

WINDOW_W, WINDOW_H = 1280, 720

CAREER_LADDER_ORDER: tuple[str, ...] = ("IC", "WORLD", "TAG")
CAREER_SLOT_COUNT: int = 3

# Sprint 3: 12-Show Road to WrestleMania Season Calendar (TV -> Big-4 PPV cycle!)
SEASON_CALENDAR: tuple[dict[str, Any], ...] = (
    {"week": 1, "show": "WWF SUPERSTARS TV", "arena": "CLASSIC WWF", "is_ppv": False, "purse_mult": 1.0},
    {"week": 2, "show": "MONDAY NIGHT SHOWDOWN", "arena": "RAW ATTITUDE", "is_ppv": False, "purse_mult": 1.0},
    {"week": 3, "show": "SUMMERSLAM PPV", "arena": "SUMMERSLAM", "is_ppv": True, "purse_mult": 1.5, "stipulation": "2/3_FALLS"},
    {"week": 4, "show": "PRIME TIME WRESTLING", "arena": "IN YOUR HOUSE", "is_ppv": False, "purse_mult": 1.0},
    {"week": 5, "show": "NITRO CROSSOVER TV", "arena": "WCW NITRO", "is_ppv": False, "purse_mult": 1.1},
    {"week": 6, "show": "SURVIVOR SERIES PPV", "arena": "SURVIVOR SERIES", "is_ppv": True, "purse_mult": 1.5, "stipulation": "KO_ALLOWED"},
    {"week": 7, "show": "RAW IS WAR TV", "arena": "RAW ATTITUDE", "is_ppv": False, "purse_mult": 1.0},
    {"week": 8, "show": "HARDCORE EXTREME TV", "arena": "ECW ARENA", "is_ppv": False, "purse_mult": 1.15},
    {"week": 9, "show": "ROYAL RUMBLE PPV", "arena": "ROYAL RUMBLE", "is_ppv": True, "purse_mult": 1.6, "stipulation": "RUMBLE_SPECIAL"},
    {"week": 10, "show": "ROAD TO MANIA TV", "arena": "IN YOUR HOUSE", "is_ppv": False, "purse_mult": 1.1},
    {"week": 11, "show": "STARRCADE GO-HOME TV", "arena": "STARRCADE", "is_ppv": False, "purse_mult": 1.2},
    {"week": 12, "show": "WRESTLEMANIA MAIN EVENT", "arena": "WRESTLEMANIA", "is_ppv": True, "purse_mult": 2.0, "stipulation": "MANIA_EPIC"},
)

# Sprint 3: Ringside Managers & Valets (unlocked with Career Purse & Overness!)
CAREER_MANAGERS: tuple[dict[str, Any], ...] = (
    {"id": "NONE", "name": "SOLO (NO MANAGER)", "cost": 0, "overness_req": 0, "perk": "Pure solo competition — no ringside perks"},
    {"id": "ELIZABETH", "name": "MISS ELIZABETH", "cost": 4000, "overness_req": 25, "perk": "+12% Starting Momentum & +1 Fighting Spirit"},
    {"id": "JIMMY_HART", "name": "JIMMY HART", "cost": 5000, "overness_req": 30, "perk": "Megaphone Distraction: Opponent starts +8% dmg"},
    {"id": "HEENAN", "name": "BOBBY HEENAN", "cost": 6000, "overness_req": 35, "perk": "Brain Trust: Blocks Nemesis Ambush & +15% Mom"},
    {"id": "MR_FUJI", "name": "MR. FUJI", "cost": 7500, "overness_req": 45, "perk": "Ceremonial Salt: Opponent starts +12% dmg"},
)
CAREER_MANAGERS_BY_ID: dict[str, dict[str, Any]] = {m["id"]: m for m in CAREER_MANAGERS}

# Sprint 3: 10-Second Backstage / Promo Weekly Decisions (1 per week on Career Hub!)
CAREER_PROMO_ACTIONS: tuple[dict[str, Any], ...] = (
    {"key": "FACE_PROMO", "label": "CUT BABYFACE PROMO", "desc": "+6 Overness & +15% Start Momentum next bout"},
    {"key": "CALL_OUT", "label": "CALL OUT RIVAL (HEAT)", "desc": "+2 Rival Heat & +$2,500 bonus purse next bout"},
    {"key": "AMBUSH", "label": "BACKSTAGE AMBUSH", "desc": "Foe starts +14% dmg (+2 Heat, -4 Overness)"},
    {"key": "REST", "label": "REST & TAPE UP", "desc": "Clears -12 Wear & Tear for 100% ring freshness"},
)

DEFAULT_TAG_PARTNERS: dict[str, str] = {
    "bret": "owen",
    "owen": "bret",
    "hall": "nash",
    "nash": "hall",
    "hogan": "macho",
    "macho": "hogan",
    "austin": "rock",
    "rock": "austin",
    "flair": "rude",
    "rude": "flair",
    "hbk": "hall",
    "perfect": "dibiase",
    "dibiase": "perfect",
    "yokozuna": "earthquake",
    "earthquake": "yokozuna",
    "sting": "luger",
    "luger": "sting",
    "ddp": "booker",
    "booker": "ddp",
    "warrior": "hogan",
    "piper": "jake",
    "jake": "piper",
    "sid": "flair",
    "cena": "rock",
    "isabel": "hbk",
    "honky": "jarrett",
    "jarrett": "honky",
    "irs": "dibiase",
    "xpac": "triple_h",
    "anvil": "bret",
    "nailz": "bossman",
    "goldust": "booker",
    "bossman": "slaughter",
    "diesel": "hbk",
    "razor": "diesel",
    "shango": "kane",
    "hollywood_hogan": "nash",
    "cmpunk": "austin",
    "doink": "honky",
    "angle": "lesnar",
    "lesnar": "angle",
    "bulldog": "owen",
    "goldberg": "sting",
    "mankind": "kane",
    "triple_h": "xpac",
    "kane": "mankind",
    "slaughter": "bossman",
    "andre": "dibiase",
    "hawk": "animal",
    "animal": "hawk",
    "ax": "smash",
    "smash": "ax",
    "mountie": "bossman",
}

CAREER_LADDERS: dict[str, dict[str, Any]] = {
    "IC": {
        "key": "IC",
        "title": "WWF INTERCONTINENTAL CHAMPIONSHIP",
        "short": "WWF INTERCONTINENTAL",
        "badge": "IC TITLE",
        "subtitle": "THE WORKHORSE TITLE • 6-MATCH CHAMPIONSHIP LADDER",
        "accent": (242, 198, 44),
        "secondary": (34, 96, 218),
        "rungs": (
            {"label": "#5 CONTENDER", "opp": "owen", "mode": "SINGLES", "arena": "CLASSIC WWF", "diff": "EASY"},
            {"label": "#4 CONTENDER", "opp": "piper", "mode": "SINGLES", "arena": "CLASSIC WWF", "diff": "NORMAL"},
            {"label": "#3 CONTENDER", "opp": "rude", "mode": "NO DQ", "arena": "ROYAL RUMBLE", "diff": "NORMAL"},
            {"label": "#2 CONTENDER", "opp": "hall", "mode": "SINGLES", "arena": "SURVIVOR SERIES", "diff": "NORMAL"},
            {"label": "#1 CONTENDER", "opp": "hbk", "mode": "LADDER", "arena": "SUMMERSLAM", "diff": "HARD"},
            {"label": "IC CHAMPION", "opp": "perfect", "mode": "SINGLES", "arena": "WRESTLEMANIA", "diff": "HARD"},
        ),
        "reserves": ("dibiase", "jake", "bret", "macho", "ddp", "booker", "luger"),
        "defense_pool": ("perfect", "hbk", "hall", "rude", "owen", "piper", "bret", "jake", "macho", "booker"),
        "defense_arenas": ("SUMMERSLAM", "ROYAL RUMBLE", "SURVIVOR SERIES", "WRESTLEMANIA", "CLASSIC WWF"),
    },
    "WORLD": {
        "key": "WORLD",
        "title": "WWF WORLD HEAVYWEIGHT CHAMPIONSHIP",
        "short": "WWF WORLD HEAVYWEIGHT",
        "badge": "WWF WORLD",
        "subtitle": "THE WINGED EAGLE • ROAD TO WRESTLEMANIA LADDER",
        "accent": (248, 214, 58),
        "secondary": (214, 34, 46),
        "rungs": (
            {"label": "#5 CONTENDER", "opp": "dibiase", "mode": "SINGLES", "arena": "CLASSIC WWF", "diff": "NORMAL"},
            {"label": "#4 CONTENDER", "opp": "sid", "mode": "SINGLES", "arena": "SURVIVOR SERIES", "diff": "NORMAL"},
            {"label": "#3 CONTENDER", "opp": "yokozuna", "mode": "NO DQ", "arena": "ROYAL RUMBLE", "diff": "NORMAL"},
            {"label": "#2 CONTENDER", "opp": "bret", "mode": "STEEL CAGE", "arena": "SUMMERSLAM", "diff": "HARD"},
            {"label": "#1 CONTENDER", "opp": "macho", "mode": "SINGLES", "arena": "ROYAL RUMBLE", "diff": "HARD"},
            {"label": "WWF CHAMPION", "opp": "hogan", "mode": "SINGLES", "arena": "WRESTLEMANIA", "diff": "HARD"},
        ),
        "reserves": ("warrior", "flair", "austin", "rock", "nash", "sting", "earthquake"),
        "defense_pool": ("hogan", "macho", "bret", "warrior", "austin", "rock", "flair", "yokozuna", "sid", "sting"),
        "defense_arenas": ("WRESTLEMANIA", "SUMMERSLAM", "SURVIVOR SERIES", "ROYAL RUMBLE", "STARRCADE"),
    },
    "TAG": {
        "key": "TAG",
        "title": "WWF TAG TEAM CHAMPIONSHIP",
        "short": "WWF TAG TEAM",
        "badge": "TAG TITLES",
        "subtitle": "2 VS 2 TAG TEAM GOLD • 1P+CPU OR 2P CO-OP LADDER",
        "accent": (72, 224, 152),
        "secondary": (32, 118, 224),
        "rungs": (
            {"label": "#5 TAG TEAM", "opp": "piper", "partner": "jake", "mode": "TAG TEAM", "arena": "CLASSIC WWF", "diff": "EASY"},
            {"label": "#4 TAG TEAM", "opp": "dibiase", "partner": "perfect", "mode": "TAG TEAM", "arena": "SURVIVOR SERIES", "diff": "NORMAL"},
            {"label": "#3 TAG TEAM", "opp": "ddp", "partner": "booker", "mode": "TAG TEAM", "arena": "WCW NITRO", "diff": "NORMAL"},
            {"label": "#2 TAG TEAM", "opp": "flair", "partner": "rude", "mode": "TAG TEAM", "arena": "ROYAL RUMBLE", "diff": "NORMAL"},
            {"label": "#1 CONTENDERS", "opp": "hall", "partner": "nash", "mode": "TAG TEAM", "arena": "SUMMERSLAM", "diff": "HARD"},
            {"label": "TAG CHAMPIONS", "opp": "yokozuna", "partner": "earthquake", "mode": "TAG TEAM", "arena": "WRESTLEMANIA", "diff": "HARD"},
        ),
        "reserves": ("owen", "bret", "sting", "luger", "sid", "austin", "rock", "hbk", "hogan", "macho"),
        "defense_pool": ("yokozuna", "hall", "flair", "dibiase", "ddp", "bret", "hogan", "austin", "sting", "hbk"),
        "defense_arenas": ("WRESTLEMANIA", "SUMMERSLAM", "SURVIVOR SERIES", "WCW NITRO", "CLASSIC WWF"),
    },
}

ARENA_BADGE_COLORS: dict[str, tuple[int, int, int]] = {
    "CLASSIC WWF": (38, 102, 224),
    "WRESTLEMANIA": (224, 178, 34),
    "ROYAL RUMBLE": (198, 36, 48),
    "SUMMERSLAM": (26, 178, 198),
    "SURVIVOR SERIES": (166, 28, 36),
    "STARRCADE": (52, 86, 196),
    "HALLOWEEN HAVOC": (224, 102, 22),
    "WCW NITRO": (228, 184, 34),
    "ECW ARENA": (196, 30, 36),
    "RAW ATTITUDE": (208, 30, 38),
    "IN YOUR HOUSE": (34, 88, 206),
}

DIFF_BADGE_COLORS: dict[str, tuple[int, int, int]] = {
    "EASY": (68, 192, 112),
    "NORMAL": (72, 168, 236),
    "HARD": (236, 86, 68),
}



def _glyph_safe(text: str) -> str:
    """Modern UI faces lack ★/►: render star ratings as '4.00 STARS' and drop arrow glyphs."""
    import re as _re
    s = _re.sub(r"(\d)\s*★", lambda m: m.group(1) + " STARS", str(text))
    return s.replace("★", "").replace("►", "").replace("▶", "")


def _render_fit(font: pygame.font.Font, text: str, color: tuple[int, int, int], max_w: int) -> pygame.Surface:
    surf = font.render(text, True, color)
    if surf.get_width() > max_w > 0:
        nh = max(8, int(round(surf.get_height() * (max_w / float(surf.get_width())))))
        surf = pygame.transform.smoothscale(surf, (max_w, nh))
    return surf



def _fit_ladders_to_active_roster() -> None:
    """Ladders are written for the full legend roster; stand in active legends for stored ones."""
    for k, v in list(DEFAULT_TAG_PARTNERS.items()):
        DEFAULT_TAG_PARTNERS[k] = playable_id(v, taken={k})
    for spec in CAREER_LADDERS.values():
        rungs = spec["rungs"]
        opps = playable_ids([r["opp"] for r in rungs])
        for r, o in zip(rungs, opps):
            r["opp"] = o
            if "partner" in r:
                r["partner"] = playable_id(r["partner"], taken={o})
        for key in ("reserves", "defense_pool"):
            if key in spec:
                kept = active_only(spec[key])
                spec[key] = tuple(kept) if kept else tuple(e["id"] for e in ROSTER)


_fit_ladders_to_active_roster()

def _default_partner_for(player_id: str) -> str:
    cand = DEFAULT_TAG_PARTNERS.get(player_id, "")
    if cand and cand != player_id and cand in ROSTER_BY_ID:
        return cand
    for r in ROSTER:
        if r["id"] != player_id:
            return r["id"]
    return "owen"


def _build_ladder_opponents(ladder_key: str, player_id: str) -> list[str]:
    """Return 6 unique opponent IDs for `ladder_key`, substituting cleanly if `player_id` is on the ladder."""
    spec = CAREER_LADDERS[ladder_key]
    raw = [r["opp"] for r in spec["rungs"]]
    used = {player_id} | {oid for oid in raw if oid != player_id}
    reserves = [oid for oid in spec["reserves"] if oid in ROSTER_BY_ID and oid not in used]
    fallback = [r["id"] for r in ROSTER if r["id"] not in used and r["id"] not in reserves]
    pool = reserves + fallback
    out: list[str] = []
    for oid in raw:
        if oid == player_id or oid not in ROSTER_BY_ID:
            sub = pool.pop(0) if pool else ROSTER[0]["id"]
            out.append(sub)
        else:
            out.append(oid)
    return out


class CareerState:
    """Authoritative career progression state for both WWF Championship Ladders with JSON persistence."""

    def __init__(self, save_path: str | None = None, custom_lookup=None) -> None:
        self._base_save_path = save_path
        self.slot_idx: int = 0
        self.save_path = save_path
        self.custom_lookup = custom_lookup
        self.active: bool = False
        self.player_id: str = "bret"
        self.tag_partner_id: str = _default_partner_for("bret")
        self.tag_coop_mode: str = "1P_CPU"  # "1P_CPU" or "2P_COOP"
        self.active_ladder: str = "IC"
        self.grapple_mode: str = "MASH"
        self.wins: int = 0
        self.losses: int = 0
        self.streak: int = 0
        self.best_streak: int = 0
        self.last_result: str = ""
        self.last_save_error: str = ""
        self.rival_heat: dict[str, int] = {}
        self.settled_feuds: list[dict[str, Any]] = []
        self.best_match_stars: float = 0.0
        self.best_match_label: str = ""
        self.hall_of_fame: list[dict[str, Any]] = []
        # Sprint 3 Season Career progression, Economy, Managers & Weekly Promos
        self.season_year: int = 1
        self.season_week: int = 1
        self.overness: int = 20
        self.purse: int = 2500
        self.wear_and_tear: int = 0
        self.manager_id: str = "NONE"
        self.unlocked_managers: list[str] = ["NONE"]
        self.promo_used_this_week: bool = False
        self.pending_promo: str = ""
        self.ladders: dict[str, dict[str, Any]] = {}
        self._init_empty_ladders("bret")

    def path_for_slot(self, slot_idx: int) -> str | None:
        """Resolve save path for Slot 0 (career_save.json) or Slots 1..2 (career_slot_2/3.json)."""
        base = self._base_save_path or self.save_path
        if not base:
            return None
        s = int(slot_idx) % CAREER_SLOT_COUNT
        if s == 0:
            return base
        parent = os.path.dirname(base)
        return os.path.join(parent, f"career_slot_{s + 1}.json")

    def switch_slot(self, slot_idx: int) -> bool:
        """Switch between the 3 persistent Career Save Slots without overwriting other slots."""
        target_s = int(slot_idx) % CAREER_SLOT_COUNT
        if target_s == self.slot_idx:
            return self.active
        if self.active and self.save_path:
            self.save()
        self.slot_idx = target_s
        self.save_path = self.path_for_slot(target_s)
        if self.save_path and os.path.exists(self.save_path):
            return self.load(self.save_path)
        # Empty slot -> clean inactive state ready for a brand-new Superstar career!
        self.active = False
        self.wins = self.losses = self.streak = self.best_streak = 0
        self.rival_heat = {}
        self.settled_feuds = []
        self.hall_of_fame = []
        self.best_match_stars = 0.0
        self.best_match_label = ""
        self.season_year = 1
        self.season_week = 1
        self.overness = 20
        self.purse = 2500
        self.wear_and_tear = 0
        self.manager_id = "NONE"
        self.unlocked_managers = ["NONE"]
        self.promo_used_this_week = False
        self.pending_promo = ""
        self.last_result = f"SLOT {target_s + 1} EMPTY — START A NEW CAREER!"
        self._init_empty_ladders("bret")
        return False

    def slot_summary(self, slot_idx: int) -> dict[str, Any]:
        """Lightweight metadata summary for Career Slot 1..3 badges."""
        s = int(slot_idx) % CAREER_SLOT_COUNT
        if s == self.slot_idx:
            if not self.active:
                return {"slot": s, "active": False, "label": f"SLOT {s + 1}: EMPTY"}
            return {
                "slot": s,
                "active": True,
                "player_id": self.player_id,
                "name": self.player_entry["name"],
                "wins": self.wins,
                "losses": self.losses,
                "label": f"SLOT {s + 1}: {self.player_entry['name']} ({self.wins}W-{self.losses}L)",
            }
        p = self.path_for_slot(s)
        if not p or not os.path.exists(p):
            return {"slot": s, "active": False, "label": f"SLOT {s + 1}: EMPTY"}
        try:
            with open(p, "r", encoding="utf-8") as fh:
                d = json.load(fh)
            pid = str(d.get("player_id", "bret"))
            ent = self._resolve_meta(pid) or ROSTER[0]
            w = int(d.get("wins", 0))
            l = int(d.get("losses", 0))
            return {"slot": s, "active": bool(d.get("active", True)), "player_id": pid, "name": ent["name"], "wins": w, "losses": l, "label": f"SLOT {s + 1}: {ent['name']} ({w}W-{l}L)"}
        except Exception:
            return {"slot": s, "active": False, "label": f"SLOT {s + 1}: EMPTY"}

    @property
    def current_calendar_event(self) -> dict[str, Any]:
        idx = (max(1, int(self.season_week)) - 1) % len(SEASON_CALENDAR)
        return SEASON_CALENDAR[idx]

    @property
    def manager_spec(self) -> dict[str, Any]:
        return CAREER_MANAGERS_BY_ID.get(self.manager_id, CAREER_MANAGERS[0])

    @property
    def manager_label(self) -> str:
        return str(self.manager_spec["name"])

    def feud_act_for(self, opp_id: str) -> int:
        """3-Act Nemesis Feud Stage: 0=None, 1=Tension (1-2), 2=Grudge (3-4), 3=PPV Blow-Off (5+)."""
        h = int(self.rival_heat.get(opp_id, 0))
        if h >= 5:
            return 3
        if h >= 3:
            return 2
        if h >= 1:
            return 1
        return 0

    def apply_promo_action(self, action_key: str) -> tuple[bool, str]:
        """Execute 1 weekly Backstage / Promo choice before your upcoming match."""
        if self.promo_used_this_week:
            return False, "BACKSTAGE PROMO ALREADY USED THIS WEEK!"
        k = str(action_key).upper()
        nxt = self.next_match_info()
        opp_id = str(nxt.get("opp_id", ""))
        opp_name = (self._resolve_meta(opp_id) or ROSTER[0])["name"]
        if k == "FACE_PROMO":
            self.overness = min(100, self.overness + 6)
            self.pending_promo = "FACE_PROMO"
            msg = "BABYFACE PROMO! +6 OVERNESS & +15% START MOMENTUM!"
        elif k == "CALL_OUT":
            if opp_id and opp_id != self.player_id:
                self.rival_heat[opp_id] = int(self.rival_heat.get(opp_id, 0)) + 2
            self.pending_promo = "CALL_OUT"
            msg = f"CALLED OUT {opp_name}! +2 FEUD HEAT & +$2,500 BONUS PURSE!"
        elif k == "AMBUSH":
            if opp_id and opp_id != self.player_id:
                self.rival_heat[opp_id] = int(self.rival_heat.get(opp_id, 0)) + 2
            self.overness = max(0, self.overness - 4)
            self.pending_promo = "AMBUSH"
            msg = f"BACKSTAGE AMBUSH ON {opp_name}! FOE STARTS +14% DMG!"
        elif k == "REST":
            self.wear_and_tear = max(0, self.wear_and_tear - 12)
            self.pending_promo = "REST"
            msg = f"RESTED & TAPED UP! WEAR & TEAR DOWN TO {self.wear_and_tear}!"
        else:
            return False, "UNKNOWN PROMO ACTION"
        self.promo_used_this_week = True
        self.last_result = msg
        self.save()
        return True, msg

    def cycle_or_hire_manager(self, delta: int = 1) -> tuple[bool, str]:
        """Cycle through managers (auto-hiring if Purse & Overness requirements are met!)."""
        ids = [m["id"] for m in CAREER_MANAGERS]
        cur_i = ids.index(self.manager_id) if self.manager_id in ids else 0
        for step in range(1, len(ids) + 1):
            cand_id = ids[(cur_i + step * (1 if delta >= 0 else -1)) % len(ids)]
            spec = CAREER_MANAGERS_BY_ID[cand_id]
            if cand_id in self.unlocked_managers:
                self.manager_id = cand_id
                self.last_result = f"RINGSIDE MANAGER: {spec['name']} ({spec['perk']})"
                self.save()
                return True, self.last_result
            if self.purse >= int(spec["cost"]) and self.overness >= int(spec["overness_req"]):
                self.purse -= int(spec["cost"])
                self.unlocked_managers.append(cand_id)
                self.manager_id = cand_id
                self.last_result = f"HIRED {spec['name']} FOR ${spec['cost']:,}! ({spec['perk']})"
                self.save()
                return True, self.last_result
        # Report next locked manager requirement cleanly
        nxt_locked = next((m for m in CAREER_MANAGERS if m["id"] not in self.unlocked_managers), None)
        if nxt_locked is not None:
            msg = f"NEED ${nxt_locked['cost']:,} & {nxt_locked['overness_req']} OVERNESS FOR {nxt_locked['name']}!"
            self.last_result = msg
            return False, msg
        return False, "NO MANAGER CHANGE"

    @property
    def backup_path(self) -> str | None:
        if not self.save_path:
            return None
        return f"{self.save_path}.bak"

    def has_existing_save_file(self) -> bool:
        return bool(self.save_path and os.path.exists(self.save_path))

    def has_backup(self) -> bool:
        bp = self.backup_path
        return bool(bp and os.path.exists(bp))

    def backup_current_save(self) -> bool:
        """Create a recoverable `.bak` copy of the current career save before destructive replacement."""
        if not self.save_path or not os.path.exists(self.save_path):
            return False
        bp = self.backup_path
        if not bp:
            return False
        try:
            shutil.copy2(self.save_path, bp)
            return True
        except OSError as exc:
            self.last_save_error = f"Backup failed: {exc.strerror or type(exc).__name__}"
            return False

    def restore_backup(self) -> bool:
        """Restore the most recent `.bak` career backup and reload it cleanly."""
        bp = self.backup_path
        if not self.save_path or not bp or not os.path.exists(bp):
            return False
        try:
            shutil.copy2(bp, self.save_path)
            ok = self.load()
            if ok:
                self.last_save_error = ""
            return ok
        except OSError as exc:
            self.last_save_error = f"Restore failed: {exc.strerror or type(exc).__name__}"
            return False

    def _init_empty_ladders(self, player_id: str) -> None:
        self.ladders = {}
        for k in CAREER_LADDER_ORDER:
            self.ladders[k] = {
                "opponents": _build_ladder_opponents(k, player_id),
                "rung": 0,  # 0..5 = climbing; 6 = Champion!
                "champion": False,
                "defenses": 0,
                "defense_idx": 0,
            }

    def _resolve_meta(self, wid: str) -> dict[str, Any] | None:
        if wid in ROSTER_BY_ID:
            return ROSTER_BY_ID[wid]
        if self.custom_lookup is not None:
            return self.custom_lookup(wid)
        return None

    def new_career(self, player_id: str, ladder_key: str = "IC", grapple_mode: str = "MASH", create_backup: bool = True) -> bool:
        if create_backup and self.has_existing_save_file():
            self.backup_current_save()
        pid = player_id if self._resolve_meta(player_id) is not None else "bret"
        lkey = ladder_key if ladder_key in CAREER_LADDERS else "IC"
        self.active = True
        self.player_id = pid
        self.tag_partner_id = _default_partner_for(pid)
        self.tag_coop_mode = "1P_CPU"
        self.active_ladder = lkey
        self.grapple_mode = grapple_mode if grapple_mode in ("MASH", "TIMING") else "MASH"
        self.wins = 0
        self.losses = 0
        self.streak = 0
        self.best_streak = 0
        self.rival_heat = {}
        self.settled_feuds = []
        self.best_match_stars = 0.0
        self.best_match_label = ""
        self.hall_of_fame = []
        self.season_year = 1
        self.season_week = 1
        self.overness = 20
        self.purse = 2500
        self.wear_and_tear = 0
        self.manager_id = "NONE"
        self.unlocked_managers = ["NONE"]
        self.promo_used_this_week = False
        self.pending_promo = ""
        self.last_result = f"CAREER STARTED — CLIMB THE {CAREER_LADDERS[lkey]['short']} LADDER!"
        self._init_empty_ladders(pid)
        return self.save()

    @property
    def player_entry(self) -> dict[str, Any]:
        found = self._resolve_meta(self.player_id)
        return found if found is not None else ROSTER[0]

    @property
    def is_double_champion(self) -> bool:
        return bool(self.ladders["IC"]["champion"] and self.ladders["WORLD"]["champion"])

    @property
    def is_triple_crown_champion(self) -> bool:
        return bool(
            self.ladders["IC"]["champion"]
            and self.ladders["WORLD"]["champion"]
            and self.ladders.get("TAG", {}).get("champion", False)
        )

    @property
    def nemesis_id(self) -> str:
        """Return highest-heat career rival once heat reaches >= 3 (empty if none)."""
        best_id = ""
        best_h = 2
        for oid, h in self.rival_heat.items():
            if oid != self.player_id and oid in ROSTER_BY_ID and int(h) > best_h:
                best_h = int(h)
                best_id = oid
        return best_id

    def cycle_tag_partner(self, delta: int = 1) -> str:
        all_ids = [r["id"] for r in ROSTER if r["id"] != self.player_id]
        if not all_ids:
            return self.tag_partner_id
        cur_i = all_ids.index(self.tag_partner_id) if self.tag_partner_id in all_ids else 0
        self.tag_partner_id = all_ids[(cur_i + delta) % len(all_ids)]
        self.save()
        return self.tag_partner_id

    def toggle_tag_coop_mode(self) -> str:
        self.tag_coop_mode = "2P_COOP" if self.tag_coop_mode == "1P_CPU" else "1P_CPU"
        self.save()
        return self.tag_coop_mode

    def _resolve_tag_match_roster(self, opp_lead: str, pref_opp_partner: str = "") -> list[str]:
        """Build a guaranteed clone-free 4-legend Tag Team lineup [P1, Partner, Opp1, Opp2]."""
        p1 = self.player_id
        p1_prt = self.tag_partner_id if (self.tag_partner_id != p1 and self.tag_partner_id in ROSTER_BY_ID) else _default_partner_for(p1)
        used = {p1, p1_prt}

        lead = opp_lead if (opp_lead in ROSTER_BY_ID and opp_lead not in used) else ""
        if not lead:
            for r in ROSTER:
                if r["id"] not in used:
                    lead = r["id"]
                    break
        used.add(lead)

        opp_prt = pref_opp_partner if (pref_opp_partner in ROSTER_BY_ID and pref_opp_partner not in used) else ""
        if not opp_prt:
            def_p = DEFAULT_TAG_PARTNERS.get(lead, "")
            if def_p in ROSTER_BY_ID and def_p not in used:
                opp_prt = def_p
        if not opp_prt:
            for r in ROSTER:
                if r["id"] not in used:
                    opp_prt = r["id"]
                    break
        return [p1, p1_prt, lead, opp_prt]

    def ladder_state(self, ladder_key: str | None = None) -> dict[str, Any]:
        k = ladder_key or self.active_ladder
        return self.ladders[k]

    def switch_ladder(self, target_key: str | None = None, delta: int = 1) -> str:
        if target_key in CAREER_LADDERS:
            self.active_ladder = target_key
        else:
            cur_i = CAREER_LADDER_ORDER.index(self.active_ladder) if self.active_ladder in CAREER_LADDER_ORDER else 0
            step = -1 if int(delta) < 0 else 1
            self.active_ladder = CAREER_LADDER_ORDER[(cur_i + step) % len(CAREER_LADDER_ORDER)]
        self.save()
        return self.active_ladder

    def toggle_grapple_mode(self) -> str:
        self.grapple_mode = "TIMING" if self.grapple_mode == "MASH" else "MASH"
        self.save()
        return self.grapple_mode

    def next_match_info(self, ladder_key: str | None = None) -> dict[str, Any]:
        """Describe the upcoming ladder match (or championship title defense if already Champion!)."""
        k = ladder_key or self.active_ladder
        spec = CAREER_LADDERS[k]
        ls = self.ladders[k]
        excl = {self.player_id} | ({self.tag_partner_id} if k == "TAG" else set())
        if ls["champion"]:
            pool = [oid for oid in spec["defense_pool"] if oid not in excl and oid in ROSTER_BY_ID]
            if not pool:
                pool = [r["id"] for r in ROSTER if r["id"] not in excl]
            d_idx = int(ls["defense_idx"])
            opp_id = pool[d_idx % len(pool)]
            arena = spec["defense_arenas"][d_idx % len(spec["defense_arenas"])]
            stip_cycle = ("TAG TEAM",) if k == "TAG" else ("SINGLES", "NO DQ", "STEEL CAGE", "SINGLES", "LADDER")
            mode = stip_cycle[d_idx % len(stip_cycle)]
            def_num = int(ls["defenses"]) + 1
            opp_prt = ""
            if k == "TAG":
                resolved = self._resolve_tag_match_roster(opp_id, DEFAULT_TAG_PARTNERS.get(opp_id, ""))
                opp_id, opp_prt = resolved[2], resolved[3]
            return {
                "ladder_key": k,
                "rung_idx": 6,
                "rung_label": f"TITLE DEFENSE #{def_num}",
                "opp_id": opp_id,
                "opp_partner_id": opp_prt,
                "mode": mode,
                "arena": arena,
                "diff": "HARD",
                "is_title_match": True,
                "is_defense": True,
                "banner": f"{spec['badge']} DEFENSE #{def_num} • {arena}",
            }

        r_idx = max(0, min(5, int(ls["rung"])))
        r_def = spec["rungs"][r_idx]
        opp_id = ls["opponents"][r_idx]
        opp_prt = str(r_def.get("partner", "")) if k == "TAG" else ""
        if k == "TAG":
            resolved = self._resolve_tag_match_roster(opp_id, opp_prt)
            opp_id, opp_prt = resolved[2], resolved[3]
        is_final = (r_idx == 5)
        return {
            "ladder_key": k,
            "rung_idx": r_idx,
            "rung_label": r_def["label"],
            "opp_id": opp_id,
            "opp_partner_id": opp_prt,
            "mode": r_def["mode"],
            "arena": r_def["arena"],
            "diff": r_def["diff"],
            "is_title_match": is_final,
            "is_defense": False,
            "banner": (
                f"{spec['short']} TITLE MATCH!"
                if is_final
                else f"{spec['badge']} LADDER {r_idx + 1}/6 • {r_def['label']}"
            ),
        }

    def build_next_match_cfg(self) -> dict[str, Any]:
        """Build a complete MatchSimulation.start_match config dict for the active ladder's next bout."""
        info = dict(self.next_match_info())
        cal = self.current_calendar_event
        info["season_year"] = int(self.season_year)
        info["season_week"] = int(self.season_week)
        info["show_name"] = str(cal["show"])
        info["is_ppv_week"] = bool(cal["is_ppv"])
        info["manager_id"] = self.manager_id
        info["pending_promo"] = self.pending_promo
        info["overness"] = int(self.overness)
        info["wear_and_tear"] = int(self.wear_and_tear)

        # 3-Act Nemesis Feud Escalation (Act 2: Grudge Match / Act 3: PPV Blow-Off!)
        opp_id = str(info["opp_id"])
        act = self.feud_act_for(opp_id)
        info["feud_act"] = act
        match_rules: dict[str, Any] = {}
        nem = self.nemesis_id
        if nem and opp_id == nem:
            info["nemesis_grudge"] = True
            info["rival_heat"] = int(self.rival_heat.get(nem, 0))
            if act >= 3 and info["mode"] != "TAG TEAM":
                info["feud_blowoff"] = True
                if self.manager_id != "HEENAN":
                    info["nemesis_ambush"] = True
                if info["mode"] == "SINGLES":
                    info["mode"] = "STEEL CAGE" if cal["is_ppv"] else "NO DQ"
                info["banner"] = f"ACT III BLOW-OFF!! • {info['banner']}"
            else:
                if info["mode"] == "SINGLES" and cal["is_ppv"]:
                    match_rules["falls_to_win"] = 2
                info["banner"] = f"NEMESIS GRUDGE! • {info['banner']}"
        elif cal["is_ppv"] and info["mode"] == "SINGLES":
            stip = str(cal.get("stipulation", ""))
            if stip == "2/3_FALLS":
                match_rules["falls_to_win"] = 2
            elif stip == "KO_ALLOWED":
                match_rules["win_ko"] = True
            elif stip == "MANIA_EPIC" and info.get("is_title_match"):
                match_rules["win_ko"] = True

        # Starting damage from Wear & Tear + Manager/Promo perks
        start_dmg: dict[str, float] = {}
        if self.wear_and_tear >= 6:
            start_dmg[self.player_id] = round(min(18.0, self.wear_and_tear * 0.45), 1)
        opp_bonus_dmg = 0.0
        if self.pending_promo == "AMBUSH":
            opp_bonus_dmg += 14.0
        if self.manager_id == "JIMMY_HART":
            opp_bonus_dmg += 8.0
        elif self.manager_id == "MR_FUJI":
            opp_bonus_dmg += 12.0
        if opp_bonus_dmg > 0.0:
            start_dmg[opp_id] = round(min(26.0, opp_bonus_dmg), 1)

        if info["mode"] == "TAG TEAM":
            roster_ids = self._resolve_tag_match_roster(info["opp_id"], str(info.get("opp_partner_id", "")))
            info["opp_id"] = roster_ids[2]
            info["opp_partner_id"] = roster_ids[3]
            info["partner_id"] = roster_ids[1]
            cfg_t: dict[str, Any] = {
                "roster_ids": roster_ids,
                "p2_is_human": (self.tag_coop_mode == "2P_COOP"),
                "tag_control_mode": self.tag_coop_mode,
                "match_mode": "TAG TEAM",
                "ring_theme": info["arena"],
                "grapple_mode": self.grapple_mode,
                "ai_difficulty": info["diff"],
                "career_meta": info,
            }
            if start_dmg:
                cfg_t["starting_damage"] = start_dmg
            if match_rules:
                cfg_t["match_rules"] = match_rules
            return cfg_t

        cfg_s: dict[str, Any] = {
            "roster_ids": [self.player_id, info["opp_id"]],
            "p2_is_human": False,
            "tag_control_mode": "1P_CPU",
            "match_mode": info["mode"],
            "ring_theme": info["arena"],
            "grapple_mode": self.grapple_mode,
            "ai_difficulty": info["diff"],
            "career_meta": info,
        }
        if start_dmg:
            cfg_s["starting_damage"] = start_dmg
        if match_rules:
            cfg_s["match_rules"] = match_rules
        return cfg_s

    def record_match_result(
        self,
        player_won: bool,
        career_meta: dict[str, Any] | None = None,
        finish_reason: str = "",
        *,
        match_stars: float = 0.0,
        match_moment: str = "",
        is_draw: bool = False,
    ) -> dict[str, Any]:
        """Record match outcome, advance the ladder rung safely (immune to stale rematch exploits!), update rivalries/HOF, and persist."""
        info = career_meta or self.next_match_info()
        k = str(info.get("ladder_key", self.active_ladder))
        if k not in self.ladders:
            k = self.active_ladder
        spec = CAREER_LADDERS[k]
        ls = self.ladders[k]
        opp_id = str(info.get("opp_id", ""))
        opp_prt_id = str(info.get("opp_partner_id", ""))
        opp_name = ROSTER_BY_ID.get(opp_id, ROSTER[0])["name"]
        is_defense = bool(info.get("is_defense", False))
        is_title = bool(info.get("is_title_match", False))
        meta_rung = info.get("rung_idx")

        # Update Career Rivalries & Nemesis Heat (including Tag opponent partner!)
        heat_targets = [oid for oid in (opp_id, opp_prt_id) if oid and oid in ROSTER_BY_ID and oid != self.player_id]
        for ht_id in dict.fromkeys(heat_targets):
            heat_gain = 1 if (player_won or is_draw) else 2
            if is_title or is_defense or match_stars >= 4.0:
                heat_gain += 1
            self.rival_heat[ht_id] = int(self.rival_heat.get(ht_id, 0)) + heat_gain

        new_best = False
        if match_stars > self.best_match_stars:
            self.best_match_stars = round(float(match_stars), 2)
            self.best_match_label = f"vs {opp_name} ({info.get('arena', 'WWF')})"
            new_best = True

        out = {
            "won": bool(player_won),
            "draw": bool(is_draw),
            "retained_on_draw": False,
            "ignored_stale": False,
            "ladder_key": k,
            "crowned_champion": False,
            "double_champion": False,
            "triple_crown": False,
            "defense_won": False,
            "title_lost": False,
            "nemesis_id": self.nemesis_id,
            "new_best_rating": new_best,
            "message": "",
        }

        # Anti-exploit / stale rematch guard: ensure rung/champion state matches this career_meta!
        stale_climbing = (not is_defense) and (
            bool(ls["champion"]) or (meta_rung is not None and int(meta_rung) != int(ls["rung"]))
        )
        stale_defense = is_defense and (not bool(ls["champion"]))

        if is_draw:
            if is_defense and ls["champion"]:
                ls["defense_idx"] = int(ls["defense_idx"]) + 1
                out["defense_won"] = True
                out["retained_on_draw"] = True
                out["message"] = f"DRAW vs {opp_name} — RETAINED {spec['short']} BY CHAMPION'S ADVANTAGE!"
            else:
                out["message"] = f"DRAW vs {opp_name} — NO RUNG CHANGE! REMATCH TO SETTLE IT!"
        elif stale_climbing or stale_defense:
            out["ignored_stale"] = True
            out["message"] = f"EXHIBITION REMATCH vs {opp_name}! (LADDER UNCHANGED)"
        elif player_won:
            self.wins += 1
            self.streak += 1
            self.best_streak = max(self.best_streak, self.streak)
            if is_defense:
                ls["defenses"] = int(ls["defenses"]) + 1
                ls["defense_idx"] = int(ls["defense_idx"]) + 1
                out["defense_won"] = True
                out["message"] = f"RETAINED {spec['short']} vs {opp_name}! (DEFENSE #{ls['defenses']})"
            else:
                ls["rung"] = min(6, int(ls["rung"]) + 1)
                if ls["rung"] >= 6:
                    ls["champion"] = True
                    out["crowned_champion"] = True
                    if self.is_triple_crown_champion:
                        out["triple_crown"] = True
                        out["double_champion"] = True
                        out["message"] = f"TRIPLE CROWN CHAMPION!! {self.player_entry['name']} HOLDS ALL 3 WWF BELTS!!"
                    elif self.is_double_champion:
                        out["double_champion"] = True
                        out["message"] = f"DOUBLE CHAMPION!! {self.player_entry['name']} HOLDS BOTH WWF TITLES!!"
                    else:
                        out["message"] = f"NEW {spec['title']}!! {self.player_entry['name']} WINS THE GOLD!"
                    self.hall_of_fame.append({
                        "kind": "TITLE",
                        "title": spec["short"],
                        "opp": opp_name,
                        "arena": str(info.get("arena", "WRESTLEMANIA")),
                        "stars": round(float(match_stars), 2),
                        "moment": match_moment or out["message"],
                    })
                else:
                    out["message"] = f"DEFEATED {opp_name}! ADVANCED TO RUNG {ls['rung'] + 1}/6!"
        else:
            self.losses += 1
            self.streak = 0
            if is_defense:
                # Losing a title defense drops you to Rung 6 rematch against the NEW champion who beat you!
                ls["champion"] = False
                ls["rung"] = 5
                ls["defense_idx"] = int(ls["defense_idx"]) + 1
                if opp_id and opp_id in ROSTER_BY_ID and opp_id != self.player_id:
                    opps_l = list(ls["opponents"])
                    if len(opps_l) == 6:
                        old_boss = opps_l[5]
                        if opp_id in opps_l[:5]:
                            opps_l[opps_l.index(opp_id)] = old_boss
                        opps_l[5] = opp_id
                        ls["opponents"] = opps_l
                out["title_lost"] = True
                out["message"] = f"LOST THE {spec['short']} TO {opp_name}! WIN THE REMATCH TO RECLAIM GOLD!"
            else:
                r_num = min(6, int(ls["rung"]) + 1)
                out["message"] = f"STOPPED BY {opp_name} ON RUNG {r_num}/6 — RETRY OR SWITCH LADDERS!"

        if match_stars >= 4.0 and not out["crowned_champion"]:
            self.hall_of_fame.append({
                "kind": "CLASSIC",
                "title": f"{match_stars:.2f}★ CLASSIC",
                "opp": opp_name,
                "arena": str(info.get("arena", "WWF")),
                "stars": round(float(match_stars), 2),
                "moment": match_moment or f"CLASSIC BOUT vs {opp_name}",
            })

        # Sprint 3: Economy (Purse & Overness from MatchRating), 3-Act Feud Blow-Off Settlement, Wear & Calendar!
        if not out["ignored_stale"]:
            cal = self.current_calendar_event
            p_mult = float(cal.get("purse_mult", 1.0))
            eff_stars = float(match_stars) if match_stars > 0.0 else (3.25 if player_won else 2.50)
            base_purse = 1500 + (2000 if player_won else 600) + int(round(eff_stars * 1200.0))
            if out["crowned_champion"]:
                base_purse += 3000
            if self.pending_promo == "CALL_OUT":
                base_purse += 2500
            earned_purse = int(round(base_purse * p_mult))
            ov_delta = int(round((eff_stars - 2.0) * 5.0)) + (4 if player_won else -1)
            if self.pending_promo == "CALL_OUT" and player_won:
                ov_delta += 4
            if cal.get("is_ppv"):
                ov_delta += 3

            # Check Act 3 Nemesis Feud Blow-Off Settlement!
            feud_settled = False
            if player_won and bool(info.get("feud_blowoff")) and opp_id:
                feud_settled = True
                earned_purse += 5000
                ov_delta += 10
                self.rival_heat[opp_id] = 0
                f_rec = {
                    "opp_id": opp_id,
                    "opp_name": opp_name,
                    "arena": str(info.get("arena", "PPV")),
                    "stars": round(eff_stars, 2),
                    "season": int(self.season_year),
                }
                self.settled_feuds.append(f_rec)
                self.settled_feuds = self.settled_feuds[-12:]
                self.hall_of_fame.append({
                    "kind": "FEUD",
                    "title": "FEUD SETTLED",
                    "opp": opp_name,
                    "arena": str(info.get("arena", "PPV")),
                    "stars": round(eff_stars, 2),
                    "moment": f"ENDED 3-ACT NEMESIS FEUD vs {opp_name}!",
                })
                out["message"] = f"FEUD SETTLED vs {opp_name}!! (+${earned_purse:,})"

            self.purse = max(0, self.purse + earned_purse)
            self.overness = max(0, min(100, self.overness + ov_delta))
            brutal = str(info.get("mode", "")) in ("STEEL CAGE", "LADDER", "NO DQ") or eff_stars >= 4.25
            self.wear_and_tear = min(30, self.wear_and_tear + (6 if brutal else 3))
            # Advance 12-Show Road to WrestleMania Season Calendar & unlock next week's Backstage Promo!
            self.season_week += 1
            if self.season_week > len(SEASON_CALENDAR):
                self.season_week = 1
                self.season_year += 1
            self.promo_used_this_week = False
            self.pending_promo = ""
            out["purse_earned"] = earned_purse
            out["overness_delta"] = ov_delta
            out["feud_settled"] = feud_settled
        self.hall_of_fame = self.hall_of_fame[-12:]

        self.last_result = out["message"]
        self.save()
        return out

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": 3,
            "slot_idx": self.slot_idx,
            "active": self.active,
            "player_id": self.player_id,
            "tag_partner_id": self.tag_partner_id,
            "tag_coop_mode": self.tag_coop_mode,
            "active_ladder": self.active_ladder,
            "grapple_mode": self.grapple_mode,
            "wins": self.wins,
            "losses": self.losses,
            "streak": self.streak,
            "best_streak": self.best_streak,
            "last_result": self.last_result,
            "rival_heat": dict(self.rival_heat),
            "settled_feuds": list(self.settled_feuds),
            "best_match_stars": self.best_match_stars,
            "best_match_label": self.best_match_label,
            "hall_of_fame": list(self.hall_of_fame),
            "season_year": self.season_year,
            "season_week": self.season_week,
            "overness": self.overness,
            "purse": self.purse,
            "wear_and_tear": self.wear_and_tear,
            "manager_id": self.manager_id,
            "unlocked_managers": list(self.unlocked_managers),
            "promo_used_this_week": self.promo_used_this_week,
            "pending_promo": self.pending_promo,
            "ladders": self.ladders,
        }

    def save(self, path: str | None = None) -> bool:
        target = path or self.save_path
        if not target:
            return False
        tmp_path = f"{target}.tmp"
        try:
            parent = os.path.dirname(os.path.abspath(target))
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(tmp_path, "w", encoding="utf-8") as fh:
                json.dump(self.to_dict(), fh, indent=2)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_path, target)
            self.last_save_error = ""
            return True
        except OSError as exc:
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except OSError:
                pass
            self.last_save_error = f"Could not save career: {exc.strerror or type(exc).__name__}"
            return False

    def load(self, path: str | None = None) -> bool:
        target = path or self.save_path
        if not target or not os.path.exists(target):
            return False
        try:
            with open(target, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            pid = str(data.get("player_id", "bret"))
            if self._resolve_meta(pid) is None:
                self.last_save_error = "Saved career superstar not found in roster"
                return False
            self.active = bool(data.get("active", True))
            self.player_id = pid
            tp = str(data.get("tag_partner_id", ""))
            self.tag_partner_id = tp if (tp in ROSTER_BY_ID and tp != pid) else _default_partner_for(pid)
            tc = str(data.get("tag_coop_mode", "1P_CPU"))
            self.tag_coop_mode = tc if tc in ("1P_CPU", "2P_COOP") else "1P_CPU"
            lk = str(data.get("active_ladder", "IC"))
            self.active_ladder = lk if lk in CAREER_LADDERS else "IC"
            gm = str(data.get("grapple_mode", "MASH"))
            self.grapple_mode = gm if gm in ("MASH", "TIMING") else "MASH"
            self.wins = max(0, int(data.get("wins", 0)))
            self.losses = max(0, int(data.get("losses", 0)))
            self.streak = max(0, int(data.get("streak", 0)))
            self.best_streak = max(self.streak, int(data.get("best_streak", 0)))
            self.last_result = str(data.get("last_result", ""))
            rh = data.get("rival_heat", {})
            self.rival_heat = {str(k): max(0, int(v)) for k, v in rh.items()} if isinstance(rh, dict) else {}
            sf = data.get("settled_feuds", [])
            self.settled_feuds = [e for e in sf if isinstance(e, dict)][-12:] if isinstance(sf, list) else []
            self.best_match_stars = max(0.0, min(5.0, float(data.get("best_match_stars", 0.0))))
            self.best_match_label = str(data.get("best_match_label", ""))
            hof = data.get("hall_of_fame", [])
            self.hall_of_fame = [e for e in hof if isinstance(e, dict)][-12:] if isinstance(hof, list) else []
            self.season_year = max(1, int(data.get("season_year", 1)))
            self.season_week = max(1, min(len(SEASON_CALENDAR), int(data.get("season_week", 1))))
            self.overness = max(0, min(100, int(data.get("overness", 20))))
            self.purse = max(0, int(data.get("purse", 2500)))
            self.wear_and_tear = max(0, min(30, int(data.get("wear_and_tear", 0))))
            mgr = str(data.get("manager_id", "NONE"))
            self.manager_id = mgr if mgr in CAREER_MANAGERS_BY_ID else "NONE"
            um = data.get("unlocked_managers", ["NONE"])
            self.unlocked_managers = [m for m in um if m in CAREER_MANAGERS_BY_ID] if isinstance(um, list) else ["NONE"]
            if "NONE" not in self.unlocked_managers:
                self.unlocked_managers.insert(0, "NONE")
            self.promo_used_this_week = bool(data.get("promo_used_this_week", False))
            self.pending_promo = str(data.get("pending_promo", ""))
            self._init_empty_ladders(pid)
            saved_ladders = data.get("ladders", {})
            for k in CAREER_LADDER_ORDER:
                if isinstance(saved_ladders.get(k), dict):
                    sl = saved_ladders[k]
                    opps = sl.get("opponents", [])
                    if isinstance(opps, list) and len(opps) == 6 and all(o in ROSTER_BY_ID and o != pid for o in opps):
                        self.ladders[k]["opponents"] = list(opps)
                    self.ladders[k]["rung"] = max(0, min(6, int(sl.get("rung", 0))))
                    self.ladders[k]["champion"] = bool(sl.get("champion", self.ladders[k]["rung"] >= 6))
                    self.ladders[k]["defenses"] = max(0, int(sl.get("defenses", 0)))
                    self.ladders[k]["defense_idx"] = max(0, int(sl.get("defense_idx", 0)))
            self.last_save_error = ""
            return True
        except Exception as exc:
            self.last_save_error = f"Could not load career save: {type(exc).__name__}"
            return False


# =============================================================================
#  CHAMPIONSHIP BELT ART: drop-in images from assets/belts/, procedural fallback
# =============================================================================

# Belt key -> image file in assets/belts/ (see docs/asset_dropin_prompts/batch_06_championship_belts/).
BELT_IMAGE_FILES: dict[str, str] = {
    "WORLD": "belt_wwf_heavyweight.png",
    "IC": "belt_wwf_intercontinental.png",
    "TAG": "belt_wwf_tag_team.png",
    "WCW": "belt_wcw_heavyweight.png",
    "NWO": "belt_nwo_heavyweight.png",
}
BELT_DISPLAY_NAMES: dict[str, str] = {
    "WORLD": "WWF HEAVYWEIGHT",
    "IC": "WWF INTERCONTINENTAL",
    "TAG": "WWF TAG TEAM",
    "WCW": "WCW WORLD HEAVYWEIGHT",
    "NWO": "nWo WORLD HEAVYWEIGHT",
}
_BELT_SRC_MAX_W = 1024  # downscale huge generator output once on load to keep memory small
_BELT_SCALED_CACHE_MAX = 96
_belt_src_cache: dict[str, pygame.Surface | None] = {}
_belt_scaled_cache: dict[tuple[str, int, int, bool], pygame.Surface] = {}
_belt_font_cache: dict[int, pygame.font.Font] = {}


def _belts_dir() -> str:
    try:
        from app_paths import get_resource_root
        root = get_resource_root()
    except Exception:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(root, "assets", "belts")


def _key_out_magenta(img: pygame.Surface) -> pygame.Surface:
    """Make the #FF00FF background transparent (tolerant of JPG noise), crop to the belt, despill edges."""
    src = img.convert_alpha() if pygame.display.get_surface() is not None else img.copy()
    if src.get_flags() & pygame.SRCALPHA == 0:
        tmp = pygame.Surface(src.get_size(), pygame.SRCALPHA)
        tmp.blit(src, (0, 0))
        src = tmp
    bg = pygame.mask.from_threshold(src, (255, 0, 255, 255), (96, 96, 96, 255))
    # Grow the background by 1px so the belt's outer edge pixels (pink compression fringe) are dropped too.
    bg_grown = bg.convolve(pygame.mask.Mask((3, 3), fill=True), None, (-1, -1))
    # Also drop darker pink/purple blend pixels (magenta mixed into dark leather edges) near the background.
    near_bg = bg.convolve(pygame.mask.Mask((9, 9), fill=True), None, (-4, -4))
    fringe = pygame.mask.from_threshold(src, (150, 30, 150, 255), (110, 40, 110, 255))
    fringe_near = near_bg.overlap_mask(fringe, (0, 0))
    bg_grown.draw(fringe_near, (0, 0))
    fg = pygame.mask.Mask(src.get_size())
    fg.draw(bg_grown, (0, 0))
    fg.invert()
    alpha = fg.to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 0))
    src.blit(alpha, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    rects = fg.get_bounding_rects()
    if rects:
        box = rects[0].unionall(rects[1:])
        if box.w > 8 and box.h > 8:
            src = src.subsurface(box).copy()
    return src


def _load_belt_image(belt_kind: str) -> pygame.Surface | None:
    if belt_kind in _belt_src_cache:
        return _belt_src_cache[belt_kind]
    surf: pygame.Surface | None = None
    fname = BELT_IMAGE_FILES.get(belt_kind)
    if fname:
        path = os.path.join(_belts_dir(), fname)
        if os.path.isfile(path):
            try:
                surf = _key_out_magenta(pygame.image.load(path))
                if surf.get_width() > _BELT_SRC_MAX_W:
                    k = _BELT_SRC_MAX_W / surf.get_width()
                    surf = pygame.transform.smoothscale(surf, (_BELT_SRC_MAX_W, max(1, int(surf.get_height() * k))))
            except (pygame.error, OSError, ValueError):
                surf = None
    _belt_src_cache[belt_kind] = surf
    return surf


def reload_belt_images() -> None:
    """Forget cached belt art so newly dropped-in files are picked up."""
    _belt_src_cache.clear()
    _belt_scaled_cache.clear()


def has_belt_image(belt_kind: str) -> bool:
    return _load_belt_image(belt_kind) is not None


def _draw_belt_image(surf: pygame.Surface, rect: pygame.Rect, belt_kind: str, unlocked: bool) -> bool:
    src = _load_belt_image(belt_kind)
    if src is None or rect.w < 4 or rect.h < 4:
        return False
    key = (belt_kind, rect.w, rect.h, bool(unlocked))
    img = _belt_scaled_cache.get(key)
    if img is None:
        sw, sh = src.get_size()
        k = min(rect.w / sw, rect.h / sh)
        img = pygame.transform.smoothscale(src, (max(1, int(sw * k)), max(1, int(sh * k))))
        if not unlocked:
            img = pygame.transform.grayscale(img)
            img.fill((110, 110, 120, 255), special_flags=pygame.BLEND_RGBA_MULT)
        if len(_belt_scaled_cache) >= _BELT_SCALED_CACHE_MAX:
            _belt_scaled_cache.clear()
        _belt_scaled_cache[key] = img
    surf.blit(img, img.get_rect(center=rect.center))
    return True


def draw_championship_belt(
    surf: pygame.Surface,
    rect: pygame.Rect,
    belt_kind: str,
    unlocked: bool = True,
) -> None:
    """Draw a championship belt: the drop-in image from assets/belts/ when present, else procedural art.

    Belt kinds: WORLD (WWF Winged Eagle), IC, TAG, WCW (Big Gold), NWO (spray-painted Big Gold).
    `unlocked=False` renders a dimmed greyscale silhouette (title not yet won).
    """
    if _draw_belt_image(surf, rect, belt_kind, unlocked):
        return
    cx, cy = rect.centerx, rect.centery
    bw, bh = rect.w, rect.h

    # Black leather championship strap with beveled border
    strap_h = max(14, int(bh * 0.48))
    strap_r = pygame.Rect(rect.x + 4, cy - strap_h // 2, bw - 8, strap_h)
    pygame.draw.rect(surf, (10, 12, 16), strap_r.inflate(4, 4), border_radius=6)
    pygame.draw.rect(surf, (24, 24, 30) if unlocked else (18, 20, 26), strap_r, border_radius=5)
    pygame.draw.rect(surf, (78, 72, 56) if unlocked else (40, 44, 54), strap_r, 1, border_radius=5)

    # Gold palette (gleaming championship gold when unlocked vs dim brushed bronze silhouette when chasing)
    if unlocked:
        g_out = (128, 76, 12)
        g_main = (238, 192, 38)
        g_hi = (255, 242, 148)
        accent = (34, 92, 212) if belt_kind in ("IC", "TAG") else ((18, 18, 20) if belt_kind == "NWO" else (196, 28, 38))
    else:
        g_out = (26, 28, 36)
        g_main = (74, 72, 66)
        g_hi = (106, 102, 94)
        accent = (44, 48, 58)

    # Side plates (2 left, 2 right)
    sp_w = max(10, int(bw * 0.11))
    sp_h = max(12, int(strap_h * 0.86))
    for side in (-1, 1):
        for mult in (0.25, 0.40):
            sx = int(cx + side * bw * mult) - sp_w // 2
            sr = pygame.Rect(sx, cy - sp_h // 2, sp_w, sp_h)
            pygame.draw.rect(surf, g_out, sr.inflate(2, 2), border_radius=3)
            pygame.draw.rect(surf, g_main, sr, border_radius=2)
            pygame.draw.line(surf, g_hi, (sr.x + 2, sr.y + 2), (sr.right - 2, sr.y + 2), 1)
            pygame.draw.rect(surf, accent, sr.inflate(-4, -6), border_radius=1)

    # Iconic Center Championship Plate!
    cp_w = max(26, int(bw * 0.30))
    cp_h = max(22, int(bh * 0.88))
    if belt_kind == "WORLD":
        # CLASSIC WINGED EAGLE: flared upper wings + royal-blue globe + bold gold crown crest!
        wing_pts = [
            (cx - cp_w // 2 - 7, cy - cp_h // 3),
            (cx - cp_w // 4, cy - cp_h // 2),
            (cx, cy - cp_h // 2 - 2),
            (cx + cp_w // 4, cy - cp_h // 2),
            (cx + cp_w // 2 + 7, cy - cp_h // 3),
            (cx + cp_w // 2 + 2, cy + cp_h // 4),
            (cx, cy + cp_h // 2),
            (cx - cp_w // 2 - 2, cy + cp_h // 4),
        ]
        pygame.draw.polygon(surf, (12, 12, 16), [(x, y) for x, y in wing_pts])
        pygame.draw.polygon(surf, g_main, wing_pts)
        pygame.draw.polygon(surf, g_out, wing_pts, 2)
        # Inner gleaming eagle wing ribs + blue globe center
        pygame.draw.line(surf, g_hi, (cx - cp_w // 2 - 3, cy - cp_h // 4), (cx + cp_w // 2 + 3, cy - cp_h // 4), 2)
        globe_r = max(5, min(cp_w, cp_h) // 4)
        pygame.draw.circle(surf, (24, 72, 186) if unlocked else (38, 42, 52), (cx, cy + 1), globe_r)
        pygame.draw.circle(surf, g_hi, (cx, cy + 1), globe_r, 1)
        pygame.draw.line(surf, g_out, (cx - globe_r + 1, cy + 1), (cx + globe_r - 1, cy + 1), 1)
        # Crimson champion ribbon accent below globe
        pygame.draw.rect(surf, accent, (cx - cp_w // 3, cy + globe_r + 1, (cp_w * 2) // 3, 3), border_radius=1)
    elif belt_kind == "TAG":
        # CLASSIC WWF TAG TEAM BELT: tall scalloped double-crest gold shield + twin blue globes + crimson banner!
        sh_pts = [
            (cx - cp_w // 2 - 4, cy - cp_h // 2 + 2),
            (cx - cp_w // 5, cy - cp_h // 2 - 2),
            (cx + cp_w // 5, cy - cp_h // 2 - 2),
            (cx + cp_w // 2 + 4, cy - cp_h // 2 + 2),
            (cx + cp_w // 2 + 2, cy + cp_h // 4),
            (cx, cy + cp_h // 2),
            (cx - cp_w // 2 - 2, cy + cp_h // 4),
        ]
        pygame.draw.polygon(surf, (12, 12, 16), [(x, y + 1) for x, y in sh_pts])
        pygame.draw.polygon(surf, g_main, sh_pts)
        pygame.draw.polygon(surf, g_out, sh_pts, 2)
        gr = max(3, cp_h // 6)
        g_blue = (30, 96, 208) if unlocked else (40, 44, 54)
        pygame.draw.circle(surf, g_blue, (cx - gr - 2, cy - 2), gr)
        pygame.draw.circle(surf, g_blue, (cx + gr + 2, cy - 2), gr)
        pygame.draw.circle(surf, g_hi, (cx - gr - 2, cy - 2), gr, 1)
        pygame.draw.circle(surf, g_hi, (cx + gr + 2, cy - 2), gr, 1)
        pygame.draw.rect(surf, (198, 34, 46) if unlocked else (52, 46, 52), (cx - cp_w // 2 + 2, cy + gr - 1, cp_w - 4, 4), border_radius=1)
        pygame.draw.line(surf, g_hi, (cx - cp_w // 3, cy - cp_h // 2 + 2), (cx + cp_w // 3, cy - cp_h // 2 + 2), 1)
    elif belt_kind in ("WCW", "NWO"):
        # BIG GOLD: large engraved oval, beaded rim, raised gold globe and small crown; nWo adds black/white spray
        oval_r = pygame.Rect(cx - cp_w // 2 - 6, cy - cp_h // 2 - 1, cp_w + 12, cp_h + 2)
        pygame.draw.ellipse(surf, (12, 12, 16), oval_r.inflate(4, 4))
        pygame.draw.ellipse(surf, g_main, oval_r)
        pygame.draw.ellipse(surf, g_out, oval_r, 2)
        pygame.draw.ellipse(surf, g_out, oval_r.inflate(-oval_r.w // 3, -oval_r.h // 3), 1)
        gr = max(3, cp_h // 5)
        pygame.draw.circle(surf, g_hi, (cx, cy + 1), gr)
        pygame.draw.circle(surf, g_out, (cx, cy + 1), gr, 1)
        crown = [(cx - 5, cy - cp_h // 2 + 1), (cx - 4, cy - cp_h // 2 - 4), (cx, cy - cp_h // 2 - 1),
                 (cx + 4, cy - cp_h // 2 - 4), (cx + 5, cy - cp_h // 2 + 1)]
        pygame.draw.polygon(surf, g_main, crown)
        if belt_kind == "NWO" and unlocked:
            pygame.draw.line(surf, (14, 14, 14), (oval_r.x + 3, cy - 2), (oval_r.right - 3, cy - 5), max(3, cp_h // 3))
            f_sz = max(8, int(cp_h * 0.55))
            f_n = _belt_font_cache.get(f_sz)
            if f_n is None:
                f_n = _belt_font_cache[f_sz] = pygame.font.SysFont("impact", f_sz)
            t_n = f_n.render("nWo", True, (246, 246, 246))
            surf.blit(t_n, t_n.get_rect(center=(cx, cy - 2)))
        else:
            pygame.draw.rect(surf, (196, 28, 38) if unlocked else accent, (cx - cp_w // 3, cy + gr + 1, (cp_w * 2) // 3, 3), border_radius=1)
    else:
        # CLASSIC INTERCONTINENTAL: iconic oval gold plate + twin globe hemispheres + royal-blue IC sash!
        oval_r = pygame.Rect(cx - cp_w // 2 - 2, cy - cp_h // 2, cp_w + 4, cp_h)
        pygame.draw.ellipse(surf, (12, 12, 16), oval_r.inflate(4, 4))
        pygame.draw.ellipse(surf, g_main, oval_r)
        pygame.draw.ellipse(surf, g_out, oval_r, 2)
        pygame.draw.ellipse(surf, g_hi, oval_r.inflate(-6, -6), 1)
        # Classic twin ocean-blue IC globe medallions + center gold banner bar
        hr = max(4, cp_h // 5)
        pygame.draw.circle(surf, accent, (cx - hr, cy), hr)
        pygame.draw.circle(surf, accent, (cx + hr, cy), hr)
        pygame.draw.rect(surf, g_hi, (cx - cp_w // 2 + 3, cy - 2, cp_w - 6, 4), border_radius=1)
        pygame.draw.rect(surf, g_out, (cx - cp_w // 2 + 3, cy - 2, cp_w - 6, 4), 1, border_radius=1)


# =============================================================================
#  32-BIT ARCADE CAREER LADDER HUB SCREEN
# =============================================================================

class CareerHubScreen:
    """Interactive 1280x720 Championship Career Hub showing both WWF Title Ladders & Trophy Case."""

    def __init__(self, portraits: dict[str, pygame.Surface], career: CareerState) -> None:
        self.career = career
        self.menu_cursor: int = 0  # 0=Play Next / Defend, 1=Switch Ladder, 2=Grapple Mode, 3=Back to Setup
        self.promo_cursor: int = 0
        self.anim_time: float = 0.0
        self.axis_cooldown: float = 0.0

        self.title_font = pygame.font.SysFont("segoeui", 24, bold=True)
        self.hdr_font = pygame.font.SysFont("segoeui", 17, bold=True)
        self.sec_font = pygame.font.SysFont("segoeui", 15, bold=True)
        self.row_font = pygame.font.SysFont("segoeui", 13, bold=True)
        self.sub_font = pygame.font.SysFont("segoeui", 11, bold=True)
        self.badge_font = pygame.font.SysFont("segoeui", 10, bold=True)

        self._big_heads: dict[str, pygame.Surface] = {}
        self._rung_heads: dict[str, pygame.Surface] = {}
        for wid, raw_p in portraits.items():
            src = raw_p if isinstance(raw_p, pygame.Surface) else raw_p["lift"]["R"][0][0]
            self._big_heads[wid] = pygame.transform.scale(src, (96, 96))
            self._rung_heads[wid] = pygame.transform.scale(src, (50, 50))

    def move_cursor(self, dy: int) -> bool:
        if dy == 0:
            return False
        self.menu_cursor = (self.menu_cursor + dy) % 4
        return True

    def handle_horizontal(self, dx: int) -> bool:
        if dx == 0:
            return False
        if self.menu_cursor == 1:
            self.career.switch_ladder(delta=(-1 if dx < 0 else 1))
            return True
        if self.menu_cursor == 2:
            self.career.toggle_grapple_mode()
            return True
        return False

    def activate(self) -> tuple[str, dict[str, Any] | None]:
        """Execute active menu item. Returns ('launch', cfg) | ('back', None) | ('stay', None)."""
        if self.menu_cursor == 0:
            return "launch", self.career.build_next_match_cfg()
        if self.menu_cursor == 1:
            self.career.switch_ladder()
            return "stay", None
        if self.menu_cursor == 2:
            self.career.toggle_grapple_mode()
            return "stay", None
        return "back", None

    def update(self, dt: float, pad1, sfx=None) -> None:
        self.anim_time += dt
        if self.axis_cooldown > 0.0:
            self.axis_cooldown = max(0.0, self.axis_cooldown - dt)
        if pad1 is not None and self.axis_cooldown <= 0.0:
            ax = pad1.get_axis(0) if pad1.get_numaxes() >= 1 else 0.0
            ay = pad1.get_axis(1) if pad1.get_numaxes() >= 2 else 0.0
            hx, hy = pad1.get_hat(0) if pad1.get_numhats() >= 1 else (0, 0)
            dx = hx if hx != 0 else (1 if ax > 0.55 else -1 if ax < -0.55 else 0)
            dy = -hy if hy != 0 else (1 if ay > 0.55 else -1 if ay < -0.55 else 0)
            moved = False
            if abs(dy) >= abs(dx) and dy != 0:
                moved = self.move_cursor(dy)
            elif dx != 0:
                moved = self.handle_horizontal(dx)
            if moved:
                if sfx is not None:
                    sfx.play("ui_move")
                self.axis_cooldown = 0.20

    def cycle_promo_choice(self, delta: int = 1) -> dict[str, Any]:
        self.promo_cursor = (self.promo_cursor + delta) % len(CAREER_PROMO_ACTIONS)
        return CAREER_PROMO_ACTIONS[self.promo_cursor]

    def execute_selected_promo(self) -> tuple[bool, str]:
        act = CAREER_PROMO_ACTIONS[self.promo_cursor % len(CAREER_PROMO_ACTIONS)]
        return self.career.apply_promo_action(act["key"])

    def draw(self, surf: pygame.Surface) -> None:
        from ui_kit import (
            THEME, draw_backdrop, draw_panel, draw_prompt_bar, draw_section_label, draw_select_bar,
            draw_slant, display_font, font as ui_font, render_spaced,
        )

        spec = CAREER_LADDERS[self.career.active_ladder]
        ls = self.career.ladder_state()
        p_ent = self.career.player_entry
        next_info = self.career.next_match_info()
        cal = self.career.current_calendar_event
        accent = spec["accent"]
        gold = THEME["gold"]
        draw_backdrop(surf, accent, self.anim_time)

        # ---- TOP HEADER ----
        band = pygame.Surface((WINDOW_W, 62), pygame.SRCALPHA)
        band.fill((0, 0, 0, 160))
        surf.blit(band, (0, 0))
        pygame.draw.rect(surf, accent, (0, 61, WINDOW_W, 2))
        draw_slant(surf, pygame.Rect(16, 10, 14, 44), accent, 8)
        cal_s = f"CAREER  /  SLOT {self.career.slot_idx + 1}/3  /  S{self.career.season_year} WK {self.career.season_week}/12: {cal['show']}  /  {spec['subtitle']}"
        surf.blit(_render_fit(ui_font(11), cal_s.upper(), gold if cal["is_ppv"] else THEME["dim"], WINDOW_W - 330), (40, 8))
        surf.blit(_render_fit(display_font(30), spec["title"].upper(), THEME["text"], WINDOW_W - 330), (38, 22))

        if self.career.is_triple_crown_champion or self.career.is_double_champion:
            lbl = "TRIPLE CROWN CHAMPION" if self.career.is_triple_crown_champion else "DOUBLE CHAMPION"
            dt = ui_font(13).render(lbl, True, THEME["select_text"])
            dc_r = pygame.Rect(WINDOW_W - dt.get_width() - 64, 16, dt.get_width() + 40, 30)
            draw_slant(surf, dc_r, gold, 10)
            surf.blit(dt, dt.get_rect(center=dc_r.center))

        # ---- LEFT PANEL: SUPERSTAR PROFILE, TROPHY CASE & ACTIONS ----
        lp = pygame.Rect(18, 72, 418, 596)
        draw_panel(surf, lp, accent=p_ent["color"])

        p_card = pygame.Rect(lp.x + 12, lp.y + 10, lp.w - 24, 118)
        hbox = pygame.Rect(p_card.x + 4, p_card.y + 11, 96, 96)
        draw_slant(surf, hbox.inflate(16, 0), p_ent["color"], 12, alpha=90)
        if p_ent["id"] in self._big_heads:
            surf.blit(self._big_heads[p_ent["id"]], hbox.topleft)
        pygame.draw.rect(surf, p_ent["color"], (hbox.x, hbox.bottom - 3, hbox.w, 3))

        tx = hbox.right + 14
        tw = p_card.right - tx - 4
        surf.blit(render_spaced(ui_font(9), "YOUR SUPERSTAR", THEME["dim"], 2), (tx, p_card.y + 6))
        surf.blit(_render_fit(display_font(22), p_ent["name"].upper(), THEME["text"], tw), (tx, p_card.y + 16))
        surf.blit(_render_fit(self.sub_font, f"{p_ent['nickname']}  •  {p_ent['finisher']}".upper(), p_ent["color"], tw), (tx, p_card.y + 45))
        rec_s = f"{self.career.wins}W-{self.career.losses}L  |  OVR {self.career.overness}  |  ${self.career.purse:,}  |  WEAR {self.career.wear_and_tear}"
        surf.blit(_render_fit(self.row_font, rec_s, gold, tw), (tx, p_card.y + 60))
        nem_id = self.career.nemesis_id
        prt_n = ROSTER_BY_ID.get(self.career.tag_partner_id, ROSTER[0])["name"]
        if nem_id:
            nem_n = ROSTER_BY_ID[nem_id]["name"]
            nem_act = self.career.feud_act_for(nem_id)
            nem_h = int(self.career.rival_heat.get(nem_id, 0))
            surf.blit(_render_fit(self.badge_font, f"NEMESIS ACT {nem_act}: {nem_n} (H:{nem_h}) • TAG: {prt_n}", (255, 118, 92), tw), (tx, p_card.y + 80))
        else:
            surf.blit(_render_fit(self.sub_font, f"MGR: {self.career.manager_label} [M] • TAG: {prt_n}", THEME["live"], tw), (tx, p_card.y + 80))
        promo_now = CAREER_PROMO_ACTIONS[self.promo_cursor % len(CAREER_PROMO_ACTIONS)]
        promo_s = (
            f"PROMO DONE: {self.career.pending_promo}  •  MGR: {self.career.manager_label} [M]"
            if self.career.promo_used_this_week
            else f"BACKSTAGE [Q/E]: {promo_now['label']}  •  MGR [M]"
        )
        surf.blit(_render_fit(self.badge_font, promo_s, (166, 224, 255) if not self.career.promo_used_this_week else (136, 214, 152), tw), (tx, p_card.y + 98))

        # Championship Trophy Case
        tc_y = p_card.bottom + 8
        draw_section_label(surf, lp.x + 14, tc_y + 2, "CHAMPIONSHIP TROPHY CASE", gold)
        tc_y += 22
        for bk, b_label in (("WORLD", "WWF WORLD HEAVYWEIGHT"), ("IC", "WWF INTERCONTINENTAL"), ("TAG", "WWF TAG TEAM TITLES")):
            bl = self.career.ladders[bk]
            is_sel = (bk == self.career.active_ladder)
            won = bool(bl["champion"])
            brow = pygame.Rect(lp.x + 12, tc_y, lp.w - 24, 58)
            row_bg = pygame.Surface(brow.size, pygame.SRCALPHA)
            row_bg.fill((255, 255, 255, 18) if is_sel else (0, 0, 0, 110))
            surf.blit(row_bg, brow.topleft)
            pygame.draw.rect(surf, gold if won else (accent if is_sel else (52, 54, 66)), (brow.x, brow.y, 4, brow.h))

            belt_rect = pygame.Rect(brow.x + 10, brow.y + 8, 108, 42)
            draw_championship_belt(surf, belt_rect, bk, unlocked=won)

            bx_t = belt_rect.right + 10
            surf.blit(_render_fit(self.row_font, b_label, THEME["text"] if (won or is_sel) else THEME["dim"], brow.right - bx_t - 8), (bx_t, brow.y + 6))
            if won:
                st_s, st_c = f"CHAMPION! ({bl['defenses']} DEF)", gold
            else:
                st_s = f"RUNG {bl['rung'] + 1} OF 6" + (" • ACTIVE" if is_sel else "")
                st_c = accent if is_sel else THEME["faint"]
            surf.blit(self.sub_font.render(st_s, True, st_c), (bx_t, brow.y + 25))
            if bk == "TAG":
                prt_nm = ROSTER_BY_ID.get(self.career.tag_partner_id, ROSTER[0])["name"]
                surf.blit(_render_fit(self.badge_font, f"PARTNER: {prt_nm} ({self.career.tag_coop_mode})", THEME["live"], brow.right - bx_t - 8), (bx_t, brow.y + 41))
            else:
                act_tag = "ACTIVE LADDER" if is_sel else "SWITCH TO CHALLENGE"
                surf.blit(self.badge_font.render(act_tag, True, THEME["live"] if is_sel else THEME["faint"]), (bx_t, brow.y + 41))
            tc_y += 63

        # Action Menu
        cur_li = CAREER_LADDER_ORDER.index(self.career.active_ladder) if self.career.active_ladder in CAREER_LADDER_ORDER else 0
        other_k = CAREER_LADDER_ORDER[(cur_li + 1) % len(CAREER_LADDER_ORDER)]
        other_short = CAREER_LADDERS[other_k]["short"]
        opp_next_name = ROSTER_BY_ID[next_info["opp_id"]]["name"]
        if next_info.get("mode") == "TAG TEAM" and next_info.get("opp_partner_id") in ROSTER_BY_ID:
            opp_next_name = f"{opp_next_name} & {ROSTER_BY_ID[next_info['opp_partner_id']]['name']}"
        nem_active_next = bool(self.career.nemesis_id and next_info["opp_id"] == self.career.nemesis_id)
        nem_heat_next = int(self.career.rival_heat.get(self.career.nemesis_id, 0)) if nem_active_next else 0
        nem_sub_tag = (" • NEMESIS AMBUSH!!" if (nem_heat_next >= 5 and next_info["mode"] != "TAG TEAM") else (" • NEMESIS GRUDGE!" if nem_active_next else ""))
        play_lbl = (
            f"DEFEND TITLE vs {opp_next_name}"
            if next_info["is_defense"]
            else (
                f"TITLE MATCH vs {opp_next_name}!"
                if next_info["is_title_match"]
                else f"FIGHT RUNG {next_info['rung_idx'] + 1}: vs {opp_next_name}"
            )
        )
        menu_items = [
            (play_lbl, f"{next_info['mode']}  •  {next_info['arena']}  •  CPU: {next_info['diff']}{nem_sub_tag}"),
            (f"SWITCH TO {other_short}", "Climb IC, World & Tag ladders for Triple Crown!"),
            (f"GRAPPLE MODE:  < {self.career.grapple_mode} >", "Left/Right or Enter to toggle MASH / TIMING"),
            ("RETURN TO HOME", "Career, Rivalries & Hall of Fame auto-save!"),
        ]
        my = tc_y + 6
        for idx, (m_title, m_sub) in enumerate(menu_items):
            is_cur = (idx == self.menu_cursor)
            mrect = pygame.Rect(lp.x + 12, my, lp.w - 24, 50)
            if is_cur:
                draw_select_bar(surf, mrect, accent, self.anim_time)
            else:
                draw_slant(surf, mrect, (0, 0, 0), 12, alpha=120)
                if idx == 0:
                    draw_slant(surf, pygame.Rect(mrect.x, mrect.y, 18, mrect.h), accent, 12)
            tx0 = mrect.x + 30
            tcol = THEME["select_text"] if is_cur else THEME["text"]
            scol = (70, 72, 84) if is_cur else THEME["dim"]
            surf.blit(_render_fit(ui_font(15), m_title.upper(), tcol, mrect.right - tx0 - 16), (tx0, mrect.y + 6))
            surf.blit(_render_fit(self.sub_font, m_sub.upper(), scol, mrect.right - tx0 - 20), (tx0, mrect.y + 29))
            my += 55

        # ---- RIGHT PANEL: 6-RUNG CHAMPIONSHIP LADDER TOWER ----
        rp = pygame.Rect(452, 72, WINDOW_W - 470, 596)
        draw_panel(surf, rp, accent=accent)

        rhdr = pygame.Rect(rp.x + 12, rp.y + 10, rp.w - 24, 62)
        hdr_bg = pygame.Surface(rhdr.size, pygame.SRCALPHA)
        hdr_bg.fill((0, 0, 0, 120))
        surf.blit(hdr_bg, rhdr.topleft)
        pygame.draw.rect(surf, spec["secondary"], (rhdr.x, rhdr.bottom - 2, rhdr.w, 2))
        draw_championship_belt(surf, pygame.Rect(rhdr.x + 12, rhdr.y + 7, 118, 48), self.career.active_ladder, unlocked=True)
        surf.blit(_render_fit(display_font(24), spec["title"].upper(), gold, rhdr.w - 160), (rhdr.x + 144, rhdr.y + 4))
        sub_hdr = (
            f"REIGNING CHAMPION!  NEXT CHALLENGER: {opp_next_name} ({next_info['mode']} @ {next_info['arena']})"
            if ls["champion"]
            else f"CLIMB FROM RUNG 1 TO WRESTLEMANIA TO CLAIM THE {spec['short']}!"
        )
        surf.blit(_render_fit(self.sub_font, sub_hdr.upper(), THEME["dim"], rhdr.w - 160), (rhdr.x + 144, rhdr.y + 40))

        rail_x = rp.x + 42
        row_h = 72
        top_y0 = rhdr.bottom + 12
        spine_bot = top_y0 + 6 * (row_h + 6) - 6
        pygame.draw.line(surf, (70, 72, 86), (rail_x - 8, top_y0 + 10), (rail_x - 8, spine_bot - 10), 4)
        pygame.draw.line(surf, (70, 72, 86), (rail_x + 8, top_y0 + 10), (rail_x + 8, spine_bot - 10), 4)

        cur_rung = int(ls["rung"])
        pulse = 0.5 + 0.5 * math.sin(self.anim_time * 6.0)
        for disp_i, r_idx in enumerate(range(5, -1, -1)):
            ry = top_y0 + disp_i * (row_h + 6)
            r_def = spec["rungs"][r_idx]
            opp_id = ls["opponents"][r_idx]
            opp_ent = ROSTER_BY_ID[opp_id]
            is_done = (r_idx < cur_rung) or bool(ls["champion"])
            is_next = (not ls["champion"]) and (r_idx == cur_rung)
            is_champ_rung = (r_idx == 5)

            step_col = gold if is_next else (THEME["live"] if is_done else (88, 90, 104))
            pygame.draw.rect(surf, step_col, (rail_x - 14, ry + row_h // 2 - 4, 28, 8))
            rb = pygame.Rect(rail_x - 13, ry + row_h // 2 - 12, 26, 24)
            draw_slant(surf, rb, (12, 12, 16), 6)
            draw_slant(surf, rb, step_col, 6, width=2)
            num_t = self.row_font.render(str(r_idx + 1), True, step_col if not is_next else THEME["text"])
            surf.blit(num_t, num_t.get_rect(center=rb.center))

            card = pygame.Rect(rp.x + 74, ry, rp.w - 88, row_h)
            cbg = pygame.Surface(card.size, pygame.SRCALPHA)
            if is_next:
                cbg.fill((255, 255, 255, 26))
            elif is_done:
                cbg.fill((40, 160, 90, 30))
            else:
                cbg.fill((0, 0, 0, 120) if not is_champ_rung else (90, 70, 10, 60))
            surf.blit(cbg, card.topleft)
            edge = (255, int(180 + 60 * pulse), 40) if is_next else (THEME["live"] if is_done else (gold if is_champ_rung else (52, 54, 66)))
            pygame.draw.rect(surf, edge, (card.x, card.y, 4, card.h))
            if is_next:
                pygame.draw.rect(surf, edge, card, 2)

            ohx, ohy = card.x + 12, card.centery - 25
            pygame.draw.rect(surf, (10, 10, 14), (ohx, ohy, 50, 50))
            if opp_id in self._rung_heads:
                surf.blit(self._rung_heads[opp_id], (ohx, ohy))
            pygame.draw.rect(surf, opp_ent["color"] if (is_next or is_champ_rung) else (62, 64, 76), (ohx, ohy + 47, 50, 3))

            nx = ohx + 62
            lbl_col = gold if is_champ_rung else (THEME["live"] if is_done else THEME["dim"])
            lbl_prefix = "TITLE MATCH - " if is_champ_rung else ""
            is_nem_card = bool(self.career.nemesis_id and opp_id == self.career.nemesis_id)
            nem_flag = "  •  NEMESIS!" if is_nem_card else ""
            surf.blit(self.badge_font.render(f"RUNG {r_idx + 1}  •  {lbl_prefix}{r_def['label']}{nem_flag}".upper(), True, (255, 118, 92) if is_nem_card else lbl_col), (nx, card.y + 7))
            opp_disp_name = opp_ent["name"]
            if self.career.active_ladder == "TAG":
                res_tag = self.career._resolve_tag_match_roster(opp_id, str(r_def.get("partner", "")))
                opp_ent = ROSTER_BY_ID.get(res_tag[2], opp_ent)
                p2_ent = ROSTER_BY_ID.get(res_tag[3])
                if p2_ent is not None:
                    opp_disp_name = f"{opp_ent['name']} & {p2_ent['name']}"
            surf.blit(_render_fit(display_font(20), opp_disp_name.upper(), THEME["text"] if (is_next or is_champ_rung) else (196, 198, 210), 240), (nx, card.y + 19))
            surf.blit(_render_fit(self.sub_font, f"{opp_ent['nickname']}  •  {opp_ent['finisher']}".upper(), opp_ent["color"], 240), (nx, card.y + 48))

            px_p = card.x + 332
            a_col = ARENA_BADGE_COLORS.get(r_def["arena"], (58, 92, 168))
            a_rect = pygame.Rect(px_p, card.y + 12, 150, 22)
            draw_slant(surf, a_rect, a_col, 8)
            atxt = _render_fit(self.badge_font, r_def["arena"], (14, 14, 18) if sum(a_col) > 420 else (248, 248, 252), a_rect.w - 20)
            surf.blit(atxt, atxt.get_rect(center=a_rect.center))

            m_rect = pygame.Rect(px_p, card.y + 40, 88, 20)
            draw_slant(surf, m_rect, (20, 20, 26), 7)
            draw_slant(surf, m_rect, (110, 112, 128), 7, width=1)
            mtxt = _render_fit(self.badge_font, r_def["mode"], THEME["text"], m_rect.w - 14)
            surf.blit(mtxt, mtxt.get_rect(center=m_rect.center))

            d_col = DIFF_BADGE_COLORS.get(r_def["diff"], (72, 168, 236))
            d_rect = pygame.Rect(m_rect.right + 4, card.y + 40, 58, 20)
            draw_slant(surf, d_rect, d_col, 7)
            dtxt = self.badge_font.render(r_def["diff"], True, (12, 14, 18))
            surf.blit(dtxt, dtxt.get_rect(center=d_rect.center))

            st_rect = pygame.Rect(card.right - 122, card.centery - 15, 110, 30)
            if is_done:
                draw_slant(surf, st_rect, (40, 150, 84), 10)
                st_txt = self.row_font.render("DEFEATED", True, (248, 252, 248))
            elif is_next:
                draw_slant(surf, st_rect, THEME["select"], 10)
                pygame.draw.polygon(surf, accent, [(st_rect.x + 10, st_rect.y), (st_rect.x + 18, st_rect.y), (st_rect.x + 8, st_rect.bottom - 1), (st_rect.x, st_rect.bottom - 1)])
                st_txt = self.row_font.render("NEXT UP", True, THEME["select_text"])
            else:
                draw_slant(surf, st_rect, (16, 16, 20), 10)
                draw_slant(surf, st_rect, (62, 64, 76), 10, width=1)
                st_txt = self.row_font.render("CHAMPION" if is_champ_rung else "LOCKED", True, gold if is_champ_rung else THEME["faint"])
            surf.blit(st_txt, st_txt.get_rect(center=st_rect.center))

        # Result ticker (surfaces save errors prominently)
        res_rect = pygame.Rect(rp.x + 12, rp.bottom - 38, rp.w - 24, 28)
        save_err = getattr(self.career, "last_save_error", "")
        tick = pygame.Surface(res_rect.size, pygame.SRCALPHA)
        tick.fill((70, 12, 18, 220) if save_err else (0, 0, 0, 170))
        surf.blit(tick, res_rect.topleft)
        lab_col = THEME["danger"] if save_err else accent
        lab = pygame.Rect(res_rect.x, res_rect.y, 92, res_rect.h)
        draw_slant(surf, lab, lab_col, 8)
        lt = self.badge_font.render("SAVE ERROR" if save_err else "LATEST", True, THEME["text"])
        surf.blit(lt, lt.get_rect(center=lab.center))
        if save_err:
            surf.blit(_render_fit(self.row_font, f"SAVE ERROR: {save_err}", (255, 214, 198), res_rect.w - 112), (lab.right + 10, res_rect.y + 6))
        else:
            res_s = self.career.last_result or "SELECT 'FIGHT' TO BEGIN YOUR CHAMPIONSHIP CLIMB!"
            surf.blit(_render_fit(self.row_font, _glyph_safe(res_s).upper(), gold, res_rect.w - 112), (lab.right + 10, res_rect.y + 6))

        # Footer prompts
        bak_hint = "   R .BAK" if self.career.has_backup() else ""
        draw_prompt_bar(
            surf,
            [("confirm", "Fight"), ("back", "Home")],
            right_text=f"L/R LADDER   Q/E PROMO   M MANAGER   1-3 SAVE SLOTS   H HALL OF FAME   P/T TAG{bak_hint}",
        )
