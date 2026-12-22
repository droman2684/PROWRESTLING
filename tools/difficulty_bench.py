"""Difficulty bench: an expert-human bot plays headless 3D matches against the CPU at each level.

The bot plays the way a strong player beats the CPU today: it mashes lock-ups at the credited cap,
throws its finisher the moment the meter is full, taunts for meter when safe, counters strikes and
throws with the guard, stomps a downed man and covers him once he's beaten, and times kick-outs.
Its reactions are human (delays and misses set by `Skill`), not frame-perfect.

It drives the match the way the game loop in exhibition3d.py does: P1 button edges go through
combat_tactics.on_p1_action first, then sim.push_edge; every tick runs sim.step_fixed_tick with the
held stick / guard, then combat_tactics.step.

Usage:
    python tools/difficulty_bench.py                 # 12 matches per level, prints win rates
    python tools/difficulty_bench.py --n 50 --levels HARD LEGEND
"""
from __future__ import annotations

import argparse
import math
import os
import random
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "CLASSIC")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

# Target bot win rates per level (the plan's D5 targets) and the tolerance band the gate allows.
TARGETS = {"EASY": 0.90, "NORMAL": 0.65, "HARD": 0.40, "LEGEND": 0.20}
MATCHUPS = (("hogan", "bret"), ("austin", "rock"), ("flair", "hbk"), ("macho", "warrior"),
            ("bret", "hogan"), ("rock", "austin"), ("hbk", "flair"), ("warrior", "macho"))


@dataclass
class Skill:
    """How good the bot's hands are. The defaults are a strong, practised player."""
    mash_every: int = 5               # ticks between lock-up presses (12 / s; the cap is 12.5)
    counter_rate: float = 0.60        # share of CPU strikes it reads and counters with the guard
    counter_delay: tuple = (8, 15)    # ticks from the strike starting to the guard press
    lift_rev_rate: float = 0.45       # share of CPU throws it tries to reverse with the guard
    kickout_sigma: float = 0.050      # timing error (s, 1 sd) of a kick-out press aimed at the zone's middle
    lockup_share: float = 0.50        # of its standing attacks, the share that are lock-ups (rest: strikes)
    taunt_rate: float = 0.5           # chance to taunt when the opponent is down and far away
    hold_rev_rate: float = 0.55       # in a hold: share of beats it goes for the reversal ...
    hold_rev_sigma: float = 0.045     # ... aimed at the window's middle, with this timing error (s)
    hold_finish_at: float = 0.15      # holding: finishes once it has this much control


# WRC7.1: a second scripted player, a casual one: slower hands, fewer reads, looser timing
CASUAL = Skill(mash_every=8, counter_rate=0.25, counter_delay=(12, 22), lift_rev_rate=0.15, kickout_sigma=0.09,
               lockup_share=0.6, taunt_rate=0.2, hold_rev_rate=0.30, hold_rev_sigma=0.08, hold_finish_at=0.25)
SKILLS = {"expert": None, "casual": CASUAL}


@dataclass
class Result:
    level: str
    seed: int
    p1: str
    p2: str
    bot_won: bool | None              # None = no winner (time limit / draw / cap)
    seconds: float
    stats: dict = field(default_factory=dict)


_ready = False


def _setup() -> None:
    global _ready
    if _ready:
        return
    import pygame
    pygame.init()
    import prototype
    prototype.install()
    from render3d import sim_bridge as SB
    from render3d.live_rig import LIVE_DIR
    SB.LIVE_LEGENDS = {q.stem for q in LIVE_DIR.glob("*.npz")}
    prototype.allow_legends(SB.LIVE_LEGENDS)
    _ready = True


def _pin_on(sim, w):
    for it in sim.match.interactions:
        if not it.done and it.kind in ("pin", "submission") and getattr(it, "victim", None) is w:
            return it
    return None


def _grapple_of(sim, w):
    for it in sim.match.interactions:
        if not it.done and it.kind == "grapple" and it.involves(w):
            return it
    return None


def play_match(level: str, seed: int, p1: str = "hogan", p2: str = "bret", skill: Skill | None = None,
               max_seconds: float = 420.0) -> Result:
    """One headless match: the bot is P1, the CPU is P2 at `level`."""
    _setup()
    import play3d
    import prototype
    from combat_tactics import ensure_tactics

    sk = skill or Skill()
    rng = random.Random(seed * 7919 + 17)
    sim, sfx = play3d.make_match(p1, p2, seed, headless=True, ai_difficulty=level)
    me, cpu = sim.wrestlers[0], sim.wrestlers[1]
    tac = ensure_tactics(sim)
    stats = {"lockups": 0, "lockups_won": 0, "lockups_cpu": 0, "fin": 0, "cpu_fin": 0, "counters": 0, "taunts": 0,
             "kickouts_tried": 0, "pins_on_bot": 0}
    guard_hold = 0
    pending_guard = -1                # tick to raise the guard on (a reaction in flight)
    seen_strike = None
    seen_throw = None
    seen_pin = None
    kick_at = -1                      # tick of the planned kick-out press
    hold_plan: dict = {}              # chain wrestling: the beat it's aiming a reversal at
    max_ticks = int(max_seconds * 60)

    def press(btn: str, sx: float = 0.0, sy: float = 0.0) -> None:
        if not tac.on_p1_action(sim, btn, sfx):
            sim.push_edge("P1", btn, sx, sy)

    for t in range(max_ticks):
        if sim.match.is_victory:
            break
        dx, dy = cpu.x - me.x, cpu.y - me.y
        d = math.hypot(dx, dy) or 1.0
        ux, uy = dx / d, dy / d
        mx = my = 0.0
        mst, cst = str(me.state), str(cpu.state)

        # --- defence: reactions to the CPU -------------------------------------------------------
        if cst in ("punch", "kick") and d < 118.0:
            key = (id(cpu), int(getattr(cpu, "proto_strike_n", 0)), cst)
            if key != seen_strike:
                seen_strike = key
                if rng.random() < sk.counter_rate:
                    pending_guard = t + rng.randint(*sk.counter_delay)
        g = _grapple_of(sim, me)
        if g is not None and g.phase == "throw" and g.loser is me:
            if g is not seen_throw:
                seen_throw = g
                if g.winner is cpu and g.move_name == getattr(cpu, "finisher_name", None):
                    stats["cpu_fin"] += 1
                if rng.random() < sk.lift_rev_rate:
                    pending_guard = t + rng.randint(3, 13)      # 0.05-0.22 s: inside the 0.04-0.24 window
        if pending_guard == t:
            guard_hold = 4
            pending_guard = -1
            stats["counters"] += 1

        pin = _pin_on(sim, me)
        if pin is not None:
            if pin is not seen_pin:
                seen_pin = pin
                stats["pins_on_bot"] += pin.kind == "pin"
            if pin.kind == "pin" and getattr(pin, "pin_lockout", 0.0) <= 0.0:
                # aim at the zone's middle as the needle sweeps in, with a human's timing error
                lo, hi, cur = (float(getattr(pin, "pin_zone_lo", 0.0)), float(getattr(pin, "pin_zone_hi", 1.0)),
                               float(getattr(pin, "pin_cursor", 0.5)))
                sp = float(getattr(pin, "pin_cursor_speed", 1.25)) * float(getattr(pin, "pin_cursor_dir", 1.0))
                eta = ((lo + hi) * 0.5 - cur) / sp if sp else -1.0
                if kick_at < t and eta > 0.0:
                    kick_at = t + max(1, round((eta + rng.gauss(0.0, sk.kickout_sigma)) * 60.0))
                if t == kick_at:
                    stats["kickouts_tried"] += 1
                    press("A")
            elif pin.kind != "pin" and t % 9 == 0:
                press("A")                                      # struggle out of the hold
        elif g is not None and g.phase == "tie" and getattr(g, "proto_hold", None) is not None:
            # chain wrestling: in his hold, mash and reverse on the beat; holding, finish when ahead
            import chain_wrestling as CW
            h = g.proto_hold
            if h["victim"] is me:
                if t % sk.mash_every == 0:
                    press("A")
                beat_n = int(h["t"] // CW.BEAT)
                if hold_plan.get("beat") != (id(h), beat_n) and h["t"] >= CW.BEAT * 0.5:
                    hold_plan["beat"] = (id(h), beat_n)
                    hold_plan["at"] = None
                    if rng.random() < sk.hold_rev_rate:
                        mid = (beat_n + 1) * CW.BEAT - CW.window_len(h) * 0.5
                        hold_plan["at"] = t + max(1, round((mid - h["t"] + rng.gauss(0.0, sk.hold_rev_sigma)) * 60.0))
                if hold_plan.get("at") == t:
                    guard_hold = 2
            else:
                if float(h["ctrl"]) >= sk.hold_finish_at and h["t"] > 0.5 and t % 10 == 0:
                    press("X" if float(cpu.damage) >= 50.0 else "B")
                elif t % sk.mash_every == 0:
                    press("A")                                  # keep control
        elif g is not None and g.phase == "tie":
            if t % sk.mash_every == 0:
                # X toward him: the big move (finisher at full meter). Once warned, not a foul in front of the
                # referee (WRC30: as Flair and Austin the bot was disqualified for Eye Rakes, even on EASY)
                foul = prototype.cpu_foul_would_dq(sim.match, me, prototype.grapple_move("TX", cpu, me)[0])
                press("B" if foul else "X", ux, uy)
        elif g is None and mst in ("idle", "walk", "block") and not sim.match.is_busy(me):
            # --- offence ---------------------------------------------------------------------------
            full = float(getattr(me, "momentum", 0.0)) >= 100.0
            if cst in ("down", "floor_flat") and not sim.match.is_busy(cpu):
                if d > 170.0 and not full and rng.random() < sk.taunt_rate / 60.0:
                    press("TAUNT")
                    stats["taunts"] += 1
                elif me.near_downed(cpu):
                    if t % 20 == 0:
                        press("X" if float(cpu.damage) >= 55.0 else "B")
                else:
                    mx, my = ux, uy
            elif full and d < prototype.FIN_REACH and t % 6 == 0 and cst in prototype.FIN_TARGET_STATES:
                press("FIN")
                stats["fin"] += 1
            elif d > 125.0:
                mx, my = ux, uy
            elif t % 14 == 0:
                if rng.random() < sk.lockup_share:
                    press("X", ux, uy)
                else:
                    press("A" if rng.random() < 0.6 else "B", ux, uy)
        elif mst in ("down", "fall", "floor_flat") and t % 8 == 0:
            press("A")                                          # wake-up mash

        tie_before = g if (g is not None and g.phase == "tie") else None
        guard = guard_hold > 0
        guard_hold = max(0, guard_hold - 1)
        sim.step_fixed_tick(sim.clock.tick + 1, (mx, my, guard), (0.0, 0.0, False), sfx)
        sim.clock.tick += 1
        tac.step(sim, 1.0 / 60.0, (mx, my), guard, sfx)
        if tie_before is not None and (tie_before.done or tie_before.phase != "tie"):
            stats["lockups"] += 1
            if getattr(tie_before, "sim_result", "") != "stalemate":
                stats["lockups_won"] += getattr(tie_before, "winner", None) is me
                stats["lockups_cpu"] += getattr(tie_before, "winner", None) is cpu

    winner = getattr(sim.match, "winner", None)
    won = None if (not sim.match.is_victory or winner is None) else (winner is me or getattr(winner, "team_id", -1) == me.team_id)
    stats["bot_dmg"] = round(float(me.damage), 1)
    stats["cpu_dmg"] = round(float(cpu.damage), 1)
    return Result(level, seed, p1, p2, won, float(getattr(sim, "match_elapsed", 0.0)), stats)


def bench(levels=("EASY", "NORMAL", "HARD", "LEGEND"), n: int = 12, skill: Skill | None = None,
          seed0: int = 100, verbose: bool = True) -> dict:
    """Win rate of the bot at each level over `n` matches (rotating match-ups and seeds)."""
    out = {}
    for lv in levels:
        res = []
        t0 = time.perf_counter()
        jobs = [(lv, seed0 + i, *MATCHUPS[i % len(MATCHUPS)], skill) for i in range(n)]
        if n >= 8:                                      # WRC30: seeded matches, four at a time
            with ProcessPoolExecutor(4) as ex:
                res = list(ex.map(play_match, *zip(*jobs)))
        else:
            res = [play_match(*j) for j in jobs]
        decided = [r for r in res if r.bot_won is not None]
        wins = sum(1 for r in decided if r.bot_won)
        agg = {}
        for r in res:
            for k, v in r.stats.items():
                agg[k] = agg.get(k, 0) + v
        # share of the lock-ups that had a winner (a break at the bell is nobody's)
        lock_rate = agg.get("lockups_won", 0) / max(1, agg.get("lockups_won", 0) + agg.get("lockups_cpu", 0))
        out[lv] = {"win_rate": wins / max(1, len(decided)), "wins": wins, "decided": len(decided), "n": n,
                   "avg_s": sum(r.seconds for r in res) / max(1, n), "lockup_win": lock_rate,
                   "per_match": {k: round(v / max(1, n), 2) for k, v in agg.items()}}
        if verbose:
            o = out[lv]
            print(f"{lv:7s} bot wins {o['wins']:2d}/{o['decided']:2d} ({o['win_rate'] * 100:3.0f} %, target "
                  f"{TARGETS[lv] * 100:.0f} %)  lock-ups won {lock_rate * 100:3.0f} %  avg {o['avg_s']:5.0f} s  "
                  f"[{time.perf_counter() - t0:.0f} s]  {o['per_match']}", flush=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--n", type=int, default=12)
    ap.add_argument("--levels", nargs="+", default=["EASY", "NORMAL", "HARD", "LEGEND"])
    ap.add_argument("--seed", type=int, default=100)
    ap.add_argument("--skill", default="expert", choices=sorted(SKILLS))
    a = ap.parse_args()
    bench(tuple(x.upper() for x in a.levels), a.n, skill=SKILLS[a.skill], seed0=a.seed)
