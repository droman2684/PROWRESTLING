"""AAA-5: Generalized 3D Multi-Man Match Modes & 8-Man King of the Ring Tournament Bracket.

Supports:
  - TRIPLE THREAT       (3 active simultaneously, No DQ, first fall wins)
  - FATAL 4-WAY         (4 active simultaneously, No DQ, first fall wins)
  - ELIMINATION CHAMBER (6-man HIAC, 2 start + 4 glass pods opening every 25s, pin/sub elimination)
  - SURVIVOR SERIES     (4v4 Elimination Tag Team, last surviving team wins)
  - WARGAMES            (3v3 staggered entry inside Steel Cage; Match Beyond unlocks once all enter)
  - KOTRBracket         (8-Man single-elimination King of the Ring Tournament with JSON save)
"""
from __future__ import annotations

from dataclasses import dataclass, field
import ring_cross
import json
from pathlib import Path
import random
from typing import Any

MULTI_MAN_MODES: frozenset[str] = frozenset({
    "TRIPLE THREAT",
    "FATAL 4-WAY",
    "ELIMINATION CHAMBER",
    "SURVIVOR SERIES",
    "WARGAMES",
})


class MultiManController:
    """Deterministic 60Hz controller for Triple Threat, Fatal 4-Way, Chamber, Survivor Series & WarGames."""

    def __init__(self, mode: str, pod_interval_s: float = 25.0) -> None:
        self.mode: str = str(mode).upper()
        self.pod_interval_s: float = float(pod_interval_s)
        self.timer: float = float(pod_interval_s)
        self.pods_queue: list[Any] = []
        self.eliminated_ids: list[str] = []
        self.match_beyond: bool = (self.mode != "WARGAMES")
        self.total_entrants: int = 0

    def configure(self, sim) -> None:
        """Configure rules, initial active fighters, and pod/entry queues."""
        sim.rules.dq_enabled = False
        sim.rules.countout_enabled = False
        sim.match.rules = sim.rules
        ws = list(getattr(sim, "wrestlers", ()))
        self.total_entrants = len(ws)
        if self.mode in ("SURVIVOR SERIES", "ELIMINATION CHAMBER"):
            # WRC5.5: a pin or submission eliminates the loser; the match ends when one man / team is left
            sim.match.fall_hook = lambda winner, loser, reason, sfx: self.on_fall(sim, winner, loser, sfx)
        self.eliminated_ids.clear()
        if self.mode in ("TRIPLE THREAT", "FATAL 4-WAY"):
            for i, w in enumerate(ws):
                w.team_id = i
                w.role = "active"
                w.is_legal = True
            self.pods_queue = []
            self.match_beyond = True
        elif self.mode == "ELIMINATION CHAMBER":
            sim.rules.win_cage_escape = False      # WRC5.5: only eliminations win a Chamber (no escape)
            sim.ring.steel_cage = True
            sim.cage_enabled = True
            for i, w in enumerate(ws):
                w.team_id = i
                if i < 2:
                    w.role = "active"
                    w.is_legal = True
                    w.pod_index = -1
                else:
                    w.role = "pod"
                    w.is_legal = False
                    w.pod_index = (i - 2) % 4      # WRC19.1: fixed corner plexiglass pod slot (0..3)
            self.pods_queue = ws[2:]
            self.timer = self.pod_interval_s
            self.match_beyond = True
        elif self.mode == "SURVIVOR SERIES":
            half = max(1, len(ws) // 2)
            for i, w in enumerate(ws):
                w.team_id = 0 if i < half else 1
                if i in (0, half):
                    w.role = "active"
                    w.is_legal = True
                else:
                    w.role = "apron"
                    w.is_legal = False
            self.pods_queue = []
            self.match_beyond = True
        elif self.mode == "WARGAMES":
            sim.rules.win_cage_escape = False      # no escape: only a pin or submission wins WarGames
            sim.ring.steel_cage = True
            sim.cage_enabled = True
            half = max(1, len(ws) // 2)
            for i, w in enumerate(ws):
                w.team_id = 0 if i < half else 1
                if i in (0, half):
                    w.role = "active"
                    w.is_legal = True
                else:
                    w.role = "pod"
                    w.is_legal = False
            self.pods_queue = [w for w in ws if w.role == "pod"]
            self.timer = self.pod_interval_s
            self.match_beyond = (len(self.pods_queue) == 0)

    def active_fighters(self, sim) -> list[Any]:
        return [w for w in getattr(sim, "wrestlers", ()) if getattr(w, "role", "active") == "active"]

    def eliminate(self, sim, victim, sfx=None) -> bool:
        """Eliminate one wrestler in Elimination Chamber or Survivor Series."""
        if victim is None or getattr(victim, "role", "") == "eliminated":
            return False
        victim.role = "eliminated"
        victim.is_legal = False
        self.eliminated_ids.append(str(getattr(victim, "roster_id", "")))
        sim.match.flash_banner(f"{victim.name} HAS BEEN ELIMINATED!", 1.8)
        if self.mode == "SURVIVOR SERIES":
            # Tag next fresh teammate into the ring automatically
            nxt = next(
                (w for w in sim.wrestlers if w.team_id == victim.team_id and w.role == "apron"),
                None,
            )
            if nxt is not None:
                nxt.role = "active"
                nxt.is_legal = True
                nxt.outside_ring = False
                ring_cross.step_in(nxt, 1.25)          # WRC45: through the ropes from his place on the apron
                sim.match.flash_banner(f"{nxt.name} ENTERS FOR TEAM {nxt.team_id + 1}!", 1.5)
        self._check_survivor_victory(sim, sfx)
        return True

    def on_fall(self, sim, winner, loser, sfx=None) -> bool:
        """A fall in an elimination match: eliminate the loser. True if the match goes on."""
        if loser is None or getattr(loser, "role", "") == "eliminated":
            return False
        m = sim.match
        for it in list(m.interactions):
            if loser in it.participants():
                it.done = True
                m.interactions.remove(it)
        for w in (winner, loser):
            if w is not None:
                w.z = w.vz = 0.0
                w.start_state("idle")
        self.eliminate(sim, loser, sfx)
        if getattr(m, "is_victory", False):
            return True                  # the elimination decided it (finalize_victory already ran)
        loser.outside_ring = True        # he walks to the back
        loser.x, loser.y = -400.0, -400.0
        return True

    def _check_survivor_victory(self, sim, sfx=None) -> bool:
        if getattr(sim.match, "is_victory", False):
            return False
        alive = [w for w in sim.wrestlers if getattr(w, "role", "") not in ("eliminated",)]
        if self.mode == "ELIMINATION CHAMBER":
            if len(alive) == 1 and not self.pods_queue:
                w = alive[0]
                sim.match.finalize_victory(
                    w, None, f"ELIMINATION CHAMBER WINNER: {w.name}!!",
                    sim.wrestlers, sfx, elapsed=float(getattr(sim, "match_elapsed", 0.0)),
                    reason="chamber_survivor",
                )
                return True
        elif self.mode == "SURVIVOR SERIES":
            t0 = [w for w in alive if w.team_id == 0]
            t1 = [w for w in alive if w.team_id == 1]
            if not t0 or not t1:
                winners = t0 if t0 else t1
                sim.match.finalize_victory(
                    winners[0], None, f"SURVIVOR SERIES SOLE SURVIVORS: TEAM {winners[0].team_id + 1}!!",
                    sim.wrestlers, sfx, elapsed=float(getattr(sim, "match_elapsed", 0.0)),
                    reason="survivor_series",
                )
                return True
        return False

    def step(self, sim, dt: float, sfx=None) -> None:
        if getattr(sim.match, "is_victory", False):
            return
        if self.pods_queue:
            self.timer -= float(dt)
            if self.timer <= 0.0:
                entrant = self.pods_queue.pop(0)
                entrant.role = "active"
                entrant.is_legal = True
                entrant.outside_ring = False
                pidx = int(getattr(entrant, "pod_index", -1))
                if self.mode == "ELIMINATION CHAMBER" and 0 <= pidx < 4:
                    # WRC19.1: emerge from the wrestler's assigned corner pod into the ring
                    corners = ((-115.0, -95.0), (115.0, -95.0), (-115.0, 95.0), (115.0, 95.0))
                    ox, oy = corners[pidx]
                    entrant.x = 640.0 + ox
                    entrant.y = 360.0 + oy
                else:
                    entrant.x = 640.0 + (-110.0 if len(self.pods_queue) % 2 == 0 else 110.0)
                    entrant.y = 360.0 + (-90.0 if len(self.pods_queue) < 2 else 90.0)
                self.timer = self.pod_interval_s
                try:
                    if sfx is not None:
                        sfx.play("buzzer")
                        sfx.play_crowd_pop(0.85)
                except Exception:
                    pass
                sim.match.flash_banner(f"POD OPEN!! {entrant.name} ENTERS!", 1.8)
                if not self.pods_queue and self.mode == "WARGAMES":
                    self.match_beyond = True
                    sim.match.flash_banner("WARGAMES: THE MATCH BEYOND HAS BEGUN!!", 2.4)


@dataclass
class KOTRMatch:
    round_idx: int       # 0 = Quarterfinal, 1 = Semifinal, 2 = Final
    slot_idx: int
    p1: str
    p2: str
    winner: str | None = None
    stars: float = 0.0


class KOTRBracket:
    """8-Man King of the Ring Single-Elimination Tournament Bracket with JSON persistence."""

    def __init__(self, entrants: list[str], player_id: str | None = None) -> None:
        ids = list(dict.fromkeys(entrants))[:8]
        if len(ids) < 8:
            raise ValueError(f"KOTRBracket requires 8 unique legends, got {len(ids)}")
        self.entrants: list[str] = ids
        self.player_id: str = player_id or ids[0]
        self.rounds: list[list[KOTRMatch]] = [
            [KOTRMatch(0, i, ids[2 * i], ids[2 * i + 1]) for i in range(4)],
            [KOTRMatch(1, i, "", "") for i in range(2)],
            [KOTRMatch(2, 0, "", "")],
        ]
        self.king: str | None = None

    def next_playable(self) -> KOTRMatch | None:
        for rnd in self.rounds:
            for m in rnd:
                if m.winner is None and m.p1 and m.p2:
                    return m
        return None

    def record_result(self, round_idx: int, slot_idx: int, winner_id: str, stars: float = 3.5) -> str | None:
        m = self.rounds[round_idx][slot_idx]
        if winner_id not in (m.p1, m.p2):
            winner_id = m.p1
        m.winner = winner_id
        m.stars = float(stars)
        if round_idx + 1 < len(self.rounds):
            nxt = self.rounds[round_idx + 1][slot_idx // 2]
            if slot_idx % 2 == 0:
                nxt.p1 = winner_id
            else:
                nxt.p2 = winner_id
        else:
            self.king = winner_id
        return self.king

    def sim_match(self, round_idx: int, slot_idx: int, seed: int = 1993) -> str:
        m = self.rounds[round_idx][slot_idx]
        rng = random.Random(seed + round_idx * 31 + slot_idx * 7)
        try:
            from ratings import fed_sim_rating
            s1, s2 = fed_sim_rating(m.p1), fed_sim_rating(m.p2)
            p1_w = max(0.25, min(0.75, 0.5 + (s1 - s2) * 0.25))
        except Exception:
            p1_w = 0.5
        win = m.p1 if rng.random() < p1_w else m.p2
        self.record_result(round_idx, slot_idx, win, stars=round(rng.uniform(3.25, 4.75), 2))
        return win

    def to_dict(self) -> dict[str, Any]:
        return {
            "entrants": list(self.entrants),
            "player_id": self.player_id,
            "king": self.king,
            "rounds": [
                [{"round_idx": m.round_idx, "slot_idx": m.slot_idx, "p1": m.p1, "p2": m.p2,
                  "winner": m.winner, "stars": m.stars} for m in rnd]
                for rnd in self.rounds
            ],
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "KOTRBracket":
        b = cls(d["entrants"], player_id=d.get("player_id"))
        b.king = d.get("king")
        for ri, rnd in enumerate(d.get("rounds") or ()):
            for si, md in enumerate(rnd):
                b.rounds[ri][si] = KOTRMatch(
                    round_idx=ri, slot_idx=si, p1=str(md.get("p1", "")), p2=str(md.get("p2", "")),
                    winner=md.get("winner"), stars=float(md.get("stars", 0.0)),
                )
        return b
