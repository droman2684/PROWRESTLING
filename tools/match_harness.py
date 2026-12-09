"""WRC2.4: seeded CPU-vs-CPU match harness for every match type.

Sets the game up the way exhibition3d._setup does (prototype rules, live 3D legends), starts each
match with play3d.make_match(cpu_only=True) and steps it through the same fixed tick the game loop
uses (sim.step_fixed_tick, then combat_tactics). No window or GPU: the simulation only.

A match passes when it reaches a decision (match.is_victory) inside the tick cap, without raising.

Usage:
    python tools/match_harness.py                     # every mode, 10 seeds
    python tools/match_harness.py --modes singles tag --seeds 3
    python tools/match_harness.py --json out.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

DT = 1.0 / 60.0
# The 10 exhibition match types, then the multi-man modes play3d also offers.
EXHIBITION_MODES = ("singles", "tag", "rumble", "cage", "ladder", "nodq", "lms", "fca", "tables", "hiac")
MULTI_MAN_MODES = ("triple", "fatal4", "chamber", "survivor", "wargames")
# Game-time cap per match: 30 minutes (a Rumble gets 60), in 60 Hz ticks.
CAP_TICKS = {"default": 30 * 60 * 60, "rumble": 60 * 60 * 60}
MATCHUPS = (("hogan", "undertaker"), ("bret", "hbk"), ("macho", "warrior"), ("flair", "sting"),
            ("razor", "diesel"), ("owen", "perfect"), ("vader", "bulldog"), ("dibiase", "jake"),
            ("rude", "tito"), ("sid", "earthquake"))

_READY = False


def setup() -> list[str]:
    """Prototype rules and live legends, as exhibition3d._setup does; returns the live ids."""
    global _READY
    import pygame
    import prototype
    import roster
    from render3d import sim_bridge as SB
    if not _READY:
        pygame.init()
        prototype.install()
        ids = roster.three_d_ids()
        SB.LIVE_LEGENDS = set(ids)
        prototype.allow_legends(ids)
        import match_manager
        cls = next(c for c in vars(match_manager).values()
                   if isinstance(c, type) and "finalize_victory" in vars(c))
        orig = cls.finalize_victory

        def finalize_victory(self, winner, loser, banner, wrestlers, sfx, elapsed=0.0, reason=""):
            self._harness_reason = reason or banner     # how the match ended, for the report
            return orig(self, winner, loser, banner, wrestlers, sfx, elapsed=elapsed, reason=reason)

        cls.finalize_victory = finalize_victory
        _READY = True
    return sorted(SB.LIVE_LEGENDS)


def play(mode: str, seed: int, p1: str, p2: str, difficulty: str = "NORMAL") -> dict:
    """One CPU-vs-CPU match; returns how it ended."""
    import play3d
    from combat_tactics import ensure_tactics
    t0 = time.perf_counter()
    sim, sfx = play3d.make_match(p1, p2, seed, headless=True, mode=mode, ai_difficulty=difficulty,
                                 cpu_only=True, rumble_size=20, rumble_max_active=5,
                                 rumble_interval="30s OFFICIAL")
    for w in sim.wrestlers:
        w.control = "CPU"
    cap = CAP_TICKS.get(mode, CAP_TICKS["default"])
    still = (0.0, 0.0, False)
    tac = ensure_tactics(sim)
    ticks = 0
    while ticks < cap and not getattr(sim.match, "is_victory", False):
        sim.step_fixed_tick(sim.clock.tick + 1, still, still, sfx)
        sim.clock.tick += 1
        tac.step(sim, DT, (0.0, 0.0), False, sfx)
        ticks += 1
    m = sim.match
    winner = getattr(m, "winner", None)
    return {
        "mode": mode, "seed": seed, "p1": p1, "p2": p2,
        "decided": bool(getattr(m, "is_victory", False)),
        "ticks": ticks, "game_min": round(ticks / 3600.0, 2),
        "winner": getattr(winner, "roster_id", None) if winner is not None else None,
        "how": str(getattr(m, "_harness_reason", "") or ""),
        "wall_s": round(time.perf_counter() - t0, 2),
        "stats": _stats(m),
    }


STAT_KEYS = ("near_falls_29", "pin_kickouts", "pins_started", "grapple_reversals", "finishers_hit",
             "rope_breaks", "strikes_landed", "distinct_moves")


def _stats(m) -> dict:
    """WRC5.6: the match's telemetry (near-falls, reversals, finishers ...) for the balance gate."""
    tel = getattr(m, "telemetry", None)
    if tel is None or not hasattr(tel, "summary"):
        return {}
    sm = tel.summary()
    return {k: (len(v) if isinstance(v, (set, list)) else v) for k, v in sm.items() if k in STAT_KEYS}


def run(modes, seeds: int) -> list[dict]:
    live = setup()
    out = []
    for mode in modes:
        for i in range(seeds):
            p1, p2 = MATCHUPS[i % len(MATCHUPS)]
            if p1 not in live or p2 not in live:
                p1, p2 = live[i % len(live)], live[(i + 1) % len(live)]
            seed = 1000 + i
            try:
                res = play(mode, seed, p1, p2)
            except Exception as exc:
                res = {"mode": mode, "seed": seed, "p1": p1, "p2": p2, "decided": False,
                       "error": f"{type(exc).__name__}: {exc}", "trace": traceback.format_exc()}
            out.append(res)
            status = "ok " if res.get("decided") else ("ERR" if "error" in res else "CAP")
            print(f"{status} {mode:9s} seed {seed} {p1:>10s} v {p2:<10s} "
                  f"{res.get('game_min', '-')} min  winner {res.get('winner')}  {res.get('how', '')}  "
                  f"{res.get('error', '')}", flush=True)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--modes", nargs="*", default=list(EXHIBITION_MODES + MULTI_MAN_MODES))
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    res = run(a.modes, a.seeds)
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1), encoding="utf-8")
    bad = [r for r in res if not r.get("decided")]
    print(f"\n{len(res) - len(bad)}/{len(res)} matches reached a decision")
    for mode in dict.fromkeys(r["mode"] for r in res):
        rs = [r for r in res if r["mode"] == mode]
        ok = sum(1 for r in rs if r.get("decided"))
        mins = [r["game_min"] for r in rs if r.get("decided")]
        avg = f"{sum(mins) / len(mins):.1f}" if mins else "-"
        st = [r.get("stats") or {} for r in rs if r.get("decided")]
        per = "  ".join(f"{k.split('_')[0][:6]} {sum(x.get(k, 0) for x in st) / max(1, len(st)):.1f}"
                        for k in ("near_falls_29", "grapple_reversals", "finishers_hit", "pin_kickouts"))
        print(f"  {mode:9s} {ok}/{len(rs)}  avg {avg} game min   {per}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
