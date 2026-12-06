"""WWF World Heavyweight Championship — 3D Title Ladder game mode engine.

Provides a clone-free, escalating 7-rung championship ladder built exclusively
from the live 3D roster (`roster.three_d_ids()`), progressing from WWF Superstars
through Survivor Series (Steel Cage) and Royal Rumble to the WrestleMania main
event for the Winged Eagle WWF World Heavyweight Championship.

Features:
  - Prestige-ordered opponent assignment with zero clones (Hulk Hogan defends the
    WWF Championship at WrestleMania; if you play as Hogan, Macho Man Randy Savage
    steps into the Champion slot).
  - Escalating CPU difficulty (`EASY` -> `NORMAL` -> `HARD`) and stipulation
    escalation (Regular Singles & Steel Cage).
  - Post-Championship Title Defense mode with rotating #1 challengers & streak
    tracking.
  - Persistent JSON save (`title_ladder_3d_save.json`) storing the active ladder
    run and the Hall of Champions.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import json
from pathlib import Path
import random
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[1]
SAVE_FILENAME = "title_ladder_3d_save.json"

CHAMPIONSHIP_NAME = "WWF WORLD HEAVYWEIGHT CHAMPIONSHIP"
CHAMPIONSHIP_SHORT = "WWF HEAVYWEIGHT TITLE"
CHAMPIONSHIP_SUBTITLE = "THE WINGED EAGLE  •  ROAD TO WRESTLEMANIA"

# AAA-5: 3 Selectable Championship Ladders (World Heavyweight, Intercontinental & World Tag Team)
LADDER_DIVISIONS: dict[str, dict[str, Any]] = {
    "world": {
        "name": "WWF WORLD HEAVYWEIGHT CHAMPIONSHIP",
        "short": "WWF HEAVYWEIGHT TITLE",
        "subtitle": "THE WINGED EAGLE  •  ROAD TO WRESTLEMANIA",
        "templates": (
            {"rank": "#7 CONTENDER", "event": "WWF SUPERSTARS", "mode": "singles", "diff": "EASY", "is_title": False},
            {"rank": "#6 CONTENDER", "event": "MAIN EVENT", "mode": "singles", "diff": "EASY", "is_title": False},
            {"rank": "#5 CONTENDER", "event": "IN YOUR HOUSE", "mode": "nodq", "diff": "NORMAL", "is_title": False},
            {"rank": "#4 CONTENDER", "event": "KING OF THE RING", "mode": "singles", "diff": "NORMAL", "is_title": False},
            {"rank": "#3 CONTENDER", "event": "SURVIVOR SERIES", "mode": "cage", "diff": "NORMAL", "is_title": False},
            {"rank": "#1 CONTENDER", "event": "ROYAL RUMBLE", "mode": "lms", "diff": "HARD", "is_title": False},
            {"rank": "WWF CHAMPION", "event": "WRESTLEMANIA", "mode": "singles", "diff": "LEGEND", "is_title": True},
        ),
    },
    "ic": {
        "name": "INTERCONTINENTAL CHAMPIONSHIP",
        "short": "INTERCONTINENTAL TITLE",
        "subtitle": "WORKHORSE LADDER  •  ROAD TO SUMMERSLAM",
        "templates": (
            {"rank": "#6 CONTENDER", "event": "WWF CHALLENGE", "mode": "singles", "diff": "EASY", "is_title": False},
            {"rank": "#5 CONTENDER", "event": "PRIME TIME", "mode": "singles", "diff": "NORMAL", "is_title": False},
            {"rank": "#4 CONTENDER", "event": "SPRING STAMPEDE", "mode": "fca", "diff": "NORMAL", "is_title": False},
            {"rank": "#3 CONTENDER", "event": "KING OF THE RING", "mode": "singles", "diff": "HARD", "is_title": False},
            {"rank": "#1 CONTENDER", "event": "IN YOUR HOUSE", "mode": "cage", "diff": "HARD", "is_title": False},
            {"rank": "IC CHAMPION", "event": "SUMMERSLAM", "mode": "ladder", "diff": "LEGEND", "is_title": True},
        ),
    },
    "tag": {
        "name": "WORLD TAG TEAM CHAMPIONSHIP",
        "short": "WORLD TAG TEAM TITLES",
        "subtitle": "2v2 TAG GAUNTLET  •  ROAD TO SURVIVOR SERIES",
        "templates": (
            {"rank": "#4 TAG TEAM", "event": "WWF SUPERSTARS", "mode": "tag", "diff": "EASY", "is_title": False},
            {"rank": "#3 TAG TEAM", "event": "BASH AT THE BEACH", "mode": "tag", "diff": "NORMAL", "is_title": False},
            {"rank": "#2 TAG TEAM", "event": "SUMMERSLAM", "mode": "tag", "diff": "HARD", "is_title": False},
            {"rank": "TAG CHAMPIONS", "event": "SURVIVOR SERIES", "mode": "tag", "diff": "LEGEND", "is_title": True},
        ),
    },
}

# Bottom-to-top prestige order across the live 3D roster.
# Any newly exported live 3D legends not listed here slot smoothly into the mid-card.
PRESTIGE_ORDER: tuple[str, ...] = (
    "jannetty",
    "honky",
    "tito",
    "brutus",
    "duggan",
    "owen",
    "dibiase",
    "bossman",
    "mountie",
    "perfect",
    "rude",
    "bundy",
    "bambam",
    "animal",
    "hawk",
    "smash",
    "ax",
    "hbk",
    "bret",
    "warrior",
    "vader",
    "undertaker",
    "macho",
    "hogan",
)

# 7 escalating ladder rungs from opener to WrestleMania Championship Main Event.
RUNG_TEMPLATES: tuple[dict[str, Any], ...] = (
    {"rank": "#7 CONTENDER", "event": "WWF SUPERSTARS", "mode": "singles", "diff": "EASY", "is_title": False},
    {"rank": "#6 CONTENDER", "event": "MAIN EVENT", "mode": "singles", "diff": "EASY", "is_title": False},
    {"rank": "#5 CONTENDER", "event": "IN YOUR HOUSE", "mode": "singles", "diff": "NORMAL", "is_title": False},
    {"rank": "#4 CONTENDER", "event": "KING OF THE RING", "mode": "singles", "diff": "NORMAL", "is_title": False},
    {"rank": "#3 CONTENDER", "event": "SURVIVOR SERIES", "mode": "cage", "diff": "NORMAL", "is_title": False},
    {"rank": "#1 CONTENDER", "event": "ROYAL RUMBLE", "mode": "singles", "diff": "HARD", "is_title": False},
    {"rank": "WWF CHAMPION", "event": "WRESTLEMANIA", "mode": "singles", "diff": "HARD", "is_title": True},
)

DEFENSE_EVENTS: tuple[str, ...] = (
    "IN YOUR HOUSE",
    "KING OF THE RING",
    "SUMMERSLAM",
    "SURVIVOR SERIES",
    "ROYAL RUMBLE",
    "WRESTLEMANIA",
)


def default_save_path() -> Path:
    try:
        from app_paths import resolve_save_path
        return Path(resolve_save_path(SAVE_FILENAME))
    except Exception:
        return ROOT / SAVE_FILENAME


def ordered_opponents(player_id: str, available_ids: list[str] | tuple[str, ...]) -> list[str]:
    """Return clone-free opponents ordered from opener up to the reigning WWF Champion."""
    avail = [str(i) for i in available_ids if str(i) != str(player_id)]
    if not avail:
        return []
    known = [lid for lid in PRESTIGE_ORDER if lid in avail]
    extras = [lid for lid in avail if lid not in PRESTIGE_ORDER]
    if extras:
        # Insert any future live 3D legends into the mid-card, keeping the top 3 legends at the peak
        split = max(0, len(known) - 3)
        ordered = known[:split] + extras + known[split:]
    else:
        ordered = known
    # Cap to the number of templates (keep the highest-prestige opponents including the Champion)
    max_rungs = len(RUNG_TEMPLATES)
    if len(ordered) > max_rungs:
        ordered = ordered[-max_rungs:]
    return ordered


def build_rungs(player_id: str, available_ids: list[str] | tuple[str, ...], division: str = "world") -> list[dict[str, Any]]:
    """Build the clone-free championship ladder rungs for `player_id` across 'world', 'ic', or 'tag'."""
    div_key = str(division or "world").lower()
    if div_key != "world" and div_key in LADDER_DIVISIONS:
        tmpls = list(LADDER_DIVISIONS[div_key]["templates"])
        opps = ordered_opponents(player_id, available_ids)[-len(tmpls):]
        n = len(opps)
        if n == 0:
            return []
        templates = tmpls[-n:]
    else:
        opps = ordered_opponents(player_id, available_ids)
        n = len(opps)
        if n == 0:
            return []
        # Always align the final rung with the WrestleMania WWF Championship template
        templates = list(RUNG_TEMPLATES[-n:])
    rungs: list[dict[str, Any]] = []
    for idx, (opp_id, tmpl) in enumerate(zip(opps, templates)):
        rungs.append({
            "index": idx,
            "rank": str(tmpl["rank"]),
            "event": str(tmpl["event"]),
            "opp_id": str(opp_id),
            "mode": str(tmpl["mode"]),
            "diff": str(tmpl["diff"]),
            "is_title": bool(tmpl["is_title"]),
            "completed": False,
            "stars": 0.0,
            "method": "",
            "duration_s": 0.0,
            "attempts": 0,
        })
    return rungs


def make_defense_match(
    player_id: str,
    available_ids: list[str] | tuple[str, ...],
    defense_num: int,
    last_opp: str = "",
    rng: Optional[random.Random] = None,
) -> dict[str, Any]:
    """Generate the next WWF World Heavyweight Championship Title Defense bout."""
    pool = ordered_opponents(player_id, available_ids)
    candidates = [o for o in pool if o != last_opp] or pool
    picker = rng if rng is not None else random
    # Bias toward top contenders while keeping variety across defenses
    if len(candidates) >= 3 and defense_num % 2 == 1:
        opp_id = picker.choice(candidates[-3:])
    else:
        opp_id = picker.choice(candidates)
    event = DEFENSE_EVENTS[(defense_num - 1) % len(DEFENSE_EVENTS)]
    # Every 3rd title defense is a high-stakes Steel Cage Championship Defense!
    mode = "cage" if (defense_num % 3 == 0) else "singles"
    return {
        "index": -1,
        "rank": f"TITLE DEFENSE #{defense_num}",
        "event": event,
        "opp_id": opp_id,
        "mode": mode,
        "diff": "HARD",
        "is_title": True,
        "is_defense": True,
        "defense_num": defense_num,
        "completed": False,
        "stars": 0.0,
        "method": "",
        "duration_s": 0.0,
        "attempts": 0,
    }


@dataclass
class TitleLadderRun:
    """Active WWF Heavyweight Championship Ladder run."""

    player_id: str
    rungs: list[dict[str, Any]] = field(default_factory=list)
    current_idx: int = 0
    is_champion: bool = False
    reign_ended: bool = False
    wins: int = 0
    losses: int = 0
    defenses: int = 0
    next_defense: Optional[dict[str, Any]] = None
    history: list[dict[str, Any]] = field(default_factory=list)
    started_at: str = ""
    reign_id: str = ""

    @classmethod
    def new(cls, player_id: str, available_ids: list[str] | tuple[str, ...]) -> "TitleLadderRun":
        rungs = build_rungs(player_id, available_ids)
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        return cls(
            player_id=str(player_id),
            rungs=rungs,
            current_idx=0,
            is_champion=False,
            reign_ended=False,
            wins=0,
            losses=0,
            defenses=0,
            next_defense=None,
            history=[],
            started_at=now,
            reign_id=f"{player_id}_{int(datetime.now().timestamp())}",
        )

    @property
    def total_rungs(self) -> int:
        return len(self.rungs)

    @property
    def avg_stars(self) -> float:
        rated = [float(h.get("stars", 0.0)) for h in self.history if float(h.get("stars", 0.0)) > 0.0]
        if not rated:
            return 0.0
        return sum(rated) / len(rated)

    @property
    def reigning_champion_id(self) -> str:
        if self.is_champion and not self.reign_ended:
            return self.player_id
        if self.rungs:
            return str(self.rungs[-1]["opp_id"])
        return "hogan"

    def current_bout(self) -> Optional[dict[str, Any]]:
        """Return the active bout dict (current ladder rung or next title defense)."""
        if self.reign_ended:
            return None
        if self.is_champion:
            return self.next_defense
        if 0 <= self.current_idx < len(self.rungs):
            return self.rungs[self.current_idx]
        return None

    def match_banner(self) -> tuple[str, str]:
        """Short top-center HUD title & gold-badge flag text for the current bout."""
        bout = self.current_bout()
        if bout is None:
            return (CHAMPIONSHIP_SHORT, "")
        ev = str(bout.get("event", "")).upper()
        if bout.get("is_defense"):
            return (f"WWF TITLE DEFENSE #{bout.get('defense_num', 1)}", ev)
        if bout.get("is_title"):
            return ("WWF HEAVYWEIGHT TITLE", ev)
        return (f"RUNG {self.current_idx + 1}/{self.total_rungs}  •  {ev}", str(bout.get("rank", "")))

    def record_result(
        self,
        player_won: bool,
        available_ids: list[str] | tuple[str, ...],
        stars: float = 0.0,
        method: str = "",
        duration_s: float = 0.0,
        rng: Optional[random.Random] = None,
    ) -> dict[str, Any]:
        """Apply match outcome to the ladder run and return presentation metadata."""
        bout = self.current_bout()
        if bout is None:
            return {"outcome": "NONE", "headline": "RUN COMPLETE", "subline": ""}

        stars = round(max(0.0, min(5.0, float(stars))), 2)
        duration_s = round(max(0.0, float(duration_s)), 1)
        bout["attempts"] = int(bout.get("attempts", 0)) + 1

        entry = {
            "opp_id": str(bout["opp_id"]),
            "event": str(bout["event"]),
            "rank": str(bout["rank"]),
            "mode": str(bout["mode"]),
            "is_title": bool(bout.get("is_title", False)),
            "is_defense": bool(bout.get("is_defense", False)),
            "won": bool(player_won),
            "stars": stars,
            "method": str(method or ""),
            "duration_s": duration_s,
        }
        self.history.append(entry)

        if player_won:
            self.wins += 1
            bout["completed"] = True
            bout["stars"] = stars
            bout["method"] = str(method or "")
            bout["duration_s"] = duration_s

            if bout.get("is_defense"):
                self.defenses += 1
                last_opp = str(bout["opp_id"])
                self.next_defense = make_defense_match(
                    self.player_id, available_ids, self.defenses + 1, last_opp=last_opp, rng=rng,
                )
                return {
                    "outcome": "TITLE_RETAINED",
                    "headline": "STILL WWF HEAVYWEIGHT CHAMPION!",
                    "subline": f"TITLE DEFENSE #{self.defenses} SUCCESSFUL  •  {bout['event']}",
                    "is_title": True,
                    "stars": stars,
                }

            if bout.get("is_title") or self.current_idx >= len(self.rungs) - 1:
                self.current_idx = len(self.rungs)
                self.is_champion = True
                self.next_defense = make_defense_match(
                    self.player_id, available_ids, 1, last_opp=str(bout["opp_id"]), rng=rng,
                )
                return {
                    "outcome": "NEW_CHAMPION",
                    "headline": "NEW WWF HEAVYWEIGHT CHAMPION!",
                    "subline": f"VICTORY AT {bout['event']}  •  THE WINGED EAGLE IS YOURS",
                    "is_title": True,
                    "stars": stars,
                }

            self.current_idx += 1
            nxt = self.rungs[self.current_idx]
            return {
                "outcome": "ADVANCE",
                "headline": "LADDER RUNG CLEARED!",
                "subline": f"NEXT UP: {nxt['rank']} AT {nxt['event']}",
                "is_title": False,
                "stars": stars,
            }

        # Defeat path
        self.losses += 1
        if bout.get("is_defense"):
            self.reign_ended = True
            self.is_champion = False
            return {
                "outcome": "TITLE_LOST",
                "headline": "CHAMPIONSHIP REIGN ENDED!",
                "subline": f"LOST THE WWF TITLE AFTER {self.defenses} DEFENSE{'S' if self.defenses != 1 else ''}",
                "is_title": True,
                "stars": stars,
            }

        return {
            "outcome": "LOSS_RETRY",
            "headline": "DEFEATED ON THE LADDER",
            "subline": f"REMATCH AVAILABLE AT {bout['event']} ({bout['rank']})",
            "is_title": bool(bout.get("is_title", False)),
            "stars": stars,
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "player_id": self.player_id,
            "rungs": list(self.rungs),
            "current_idx": int(self.current_idx),
            "is_champion": bool(self.is_champion),
            "reign_ended": bool(self.reign_ended),
            "wins": int(self.wins),
            "losses": int(self.losses),
            "defenses": int(self.defenses),
            "next_defense": dict(self.next_defense) if self.next_defense else None,
            "history": list(self.history),
            "started_at": self.started_at,
            "reign_id": self.reign_id,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TitleLadderRun":
        return cls(
            player_id=str(data.get("player_id", "hogan")),
            rungs=list(data.get("rungs", [])),
            current_idx=int(data.get("current_idx", 0)),
            is_champion=bool(data.get("is_champion", False)),
            reign_ended=bool(data.get("reign_ended", False)),
            wins=int(data.get("wins", 0)),
            losses=int(data.get("losses", 0)),
            defenses=int(data.get("defenses", 0)),
            next_defense=dict(data["next_defense"]) if data.get("next_defense") else None,
            history=list(data.get("history", [])),
            started_at=str(data.get("started_at", "")),
            reign_id=str(data.get("reign_id", "")),
        )


class TitleLadderStore:
    """Persistent JSON storage for the active 3D WWF Title Ladder run & Hall of Champions."""

    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path) if path is not None else default_save_path()
        self.active_run: Optional[TitleLadderRun] = None
        self.hall_of_champions: list[dict[str, Any]] = []
        self.reigning_champion: str = "hogan"
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            return
        if not isinstance(raw, dict):
            return
        if isinstance(raw.get("active_run"), dict) and raw["active_run"].get("rungs"):
            self.active_run = TitleLadderRun.from_dict(raw["active_run"])
        else:
            self.active_run = None
        hoc = raw.get("hall_of_champions", [])
        self.hall_of_champions = [dict(x) for x in hoc if isinstance(x, dict)]
        self.reigning_champion = str(raw.get("reigning_champion", "hogan"))

    def save(self) -> None:
        payload = {
            "version": 1,
            "reigning_champion": self.reigning_champion,
            "active_run": self.active_run.to_dict() if self.active_run is not None else None,
            "hall_of_champions": self.hall_of_champions[-24:],
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except Exception:
            pass

    def start_new_run(self, player_id: str, available_ids: list[str] | tuple[str, ...]) -> TitleLadderRun:
        self.active_run = TitleLadderRun.new(player_id, available_ids)
        self.save()
        return self.active_run

    def record_match_outcome(
        self,
        player_won: bool,
        available_ids: list[str] | tuple[str, ...],
        stars: float = 0.0,
        method: str = "",
        duration_s: float = 0.0,
        rng: Optional[random.Random] = None,
    ) -> dict[str, Any]:
        if self.active_run is None:
            return {"outcome": "NONE", "headline": "", "subline": ""}
        res = self.active_run.record_result(
            player_won, available_ids, stars=stars, method=method, duration_s=duration_s, rng=rng,
        )
        out = res.get("outcome")
        if out == "NEW_CHAMPION":
            self.reigning_champion = self.active_run.player_id
            self._upsert_hall_entry(self.active_run)
        elif out == "TITLE_RETAINED":
            self.reigning_champion = self.active_run.player_id
            self._upsert_hall_entry(self.active_run)
        elif out == "TITLE_LOST":
            last = self.active_run.history[-1] if self.active_run.history else {}
            if last.get("opp_id"):
                self.reigning_champion = str(last["opp_id"])
            self._upsert_hall_entry(self.active_run)
        self.save()
        return res

    def _upsert_hall_entry(self, run: TitleLadderRun) -> None:
        entry = {
            "reign_id": run.reign_id,
            "legend_id": run.player_id,
            "wins": run.wins,
            "losses": run.losses,
            "defenses": run.defenses,
            "avg_stars": round(run.avg_stars, 2),
            "won_at": datetime.now().strftime("%Y-%m-%d"),
        }
        for i, old in enumerate(self.hall_of_champions):
            if old.get("reign_id") == run.reign_id:
                self.hall_of_champions[i] = entry
                return
        self.hall_of_champions.append(entry)

    def champion_titles_for(self, legend_id: str) -> int:
        return sum(1 for e in self.hall_of_champions if e.get("legend_id") == legend_id)

    def best_defenses_for(self, legend_id: str) -> int:
        vals = [int(e.get("defenses", 0)) for e in self.hall_of_champions if e.get("legend_id") == legend_id]
        return max(vals) if vals else 0
