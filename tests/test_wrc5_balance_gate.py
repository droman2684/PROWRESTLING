"""WRC5.6 gate: match balance on 30 seeds (CPU vs CPU singles, the CLASSIC feel).

Bands are fitted to the CLASSIC pace (the 2D game's: a singles match runs about 2 game minutes) and
are wide enough for seed noise, narrow enough that a broken system fails them:

  every match is decided                     (no stalls)
  average length        1.2 - 4.0 game min   (no squashes, no marathons)
  no match under 0.4 game min                (no one-move wins)
  near-falls (2.9)      >= 0.4 a match       (the needle kick-out makes drama)
  pins started          >= 1.5 a match       (pins are the way matches end and nearly end)
  finishers hit         0.8 - 4.0 a match    (finishers matter, but aren't spammed)
  reversals             >= 0.3 a match       (WRC5.2 counters fire)
  distinct moves        >= 5 a match         (WRC5.3: a match isn't one move)
  the better man wins   no side wins more than 80% of the 30
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

SEEDS = 30
FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def main() -> int:
    import match_harness as H
    res = H.run(["singles"], SEEDS)
    n = len(res)
    dec = [r for r in res if r.get("decided")]
    check(len(dec) == n, f"{len(dec)}/{n} matches decided")
    if not dec:
        return 1

    def avg(key):
        return sum(r["stats"].get(key, 0) for r in dec) / len(dec)

    mins = [r["game_min"] for r in dec]
    am = sum(mins) / len(mins)
    check(4.0 <= am <= 6.0, f"average length {am:.2f} game min (4.0-6.0)")
    check(min(mins) >= 0.6, f"shortest match {min(mins):.2f} game min (>= 0.6)")
    check(avg("near_falls_29") >= 2.0, f"near-falls {avg('near_falls_29'):.2f} a match (>= 2.0)")
    check(avg("pins_started") >= 2.5, f"pins started {avg('pins_started'):.2f} a match (>= 2.5)")
    check(1.0 <= avg("finishers_hit") <= 5.0, f"finishers {avg('finishers_hit'):.2f} a match (1.0-5.0)")
    check(avg("grapple_reversals") >= 1.0, f"reversals {avg('grapple_reversals'):.2f} a match (>= 1.0)")
    check(avg("distinct_moves") >= 8, f"distinct moves {avg('distinct_moves'):.1f} a match (>= 8)")
    p1_wins = sum(1 for r in dec if r.get("winner") == r.get("p1"))
    share = p1_wins / len(dec)
    check(0.2 <= share <= 0.8, f"P1 side wins {p1_wins}/{len(dec)} ({share:.0%}; 20-80%)")

    print(f"\nWRC5 BALANCE GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
