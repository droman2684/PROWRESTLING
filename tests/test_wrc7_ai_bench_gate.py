"""WRC7.1 gate: the AI bench (tools/difficulty_bench.py).

Two scripted players play headless 3D singles against the CPU at each difficulty, the way the game
loop drives a human (button edges through combat_tactics, the held stick and guard each tick):

  expert (12 matches, HARD 96)  win rate falls from EASY to LEGEND (no level more than 10 points
                                above the one before), EASY >= 60 %, LEGEND <= 35 %, and each level
                                but NORMAL within 25 points of the plan's targets (90 / - / 40 / 20 %)
  casual (16, NORMAL 96)         EASY is winnable (>= 50 %); NORMAL is an even fight (25-75 %); HARD is
                                no easier for the casual player than for the expert
  match quality                 matches last 30 s or more on average; from HARD up the CPU lands
                                finishers (>= 0.5 a match)

Difficulty knobs only touch CPU-vs-human matches (CPU-vs-CPU cards play the same at every level),
so the levels are measured against the scripted players.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["FPSPW_FEEL"] = "CLASSIC"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def main() -> int:
    import difficulty_bench as DB
    DB._setup()
    levels = ("EASY", "NORMAL", "HARD", "LEGEND")
    ex = DB.bench(levels, n=12, verbose=True)
    ex.update(DB.bench(("HARD",), n=96, verbose=True))     # WRC39: near even, so few matches swing on luck. WRC49: 96, it was 24 (67 %; over 96, 53 %, and 52 % before WRC49)
    ca = DB.bench(("EASY", "HARD"), n=16, skill=DB.CASUAL, verbose=True)
    ca.update(DB.bench(("NORMAL",), n=96, skill=DB.CASUAL, verbose=True))     # WRC47: 16 matches swing by 12 points on luck. WRC49: 96, it was 48 (77 %; over 96, 66 %, and 64 % before WRC49)
    rates = [ex[lv]["win_rate"] for lv in levels]
    check(all(rates[i + 1] <= rates[i] + 0.10 for i in range(3)),
          "expert win rate falls level by level: " + " / ".join(f"{r * 100:.0f}" for r in rates) + " %")
    check(rates[0] >= 0.60 and rates[3] <= 0.35, f"EASY >= 60 % ({rates[0] * 100:.0f}), LEGEND <= 35 % ({rates[3] * 100:.0f})")
    # WRC30.3: NORMAL is set for the casual player (below); the expert's 65 % there would leave him under 20 %
    off = {lv: abs(ex[lv]["win_rate"] - DB.TARGETS[lv]) for lv in levels if lv != "NORMAL"}
    check(0.25 <= ca["NORMAL"]["win_rate"] <= 0.75, f"NORMAL is an even fight for the casual player ({ca['NORMAL']['win_rate'] * 100:.0f} %, 25-75)")
    check(all(v <= 0.25 for v in off.values()), "each level within 25 points of its target "
          + str({lv: f"{ex[lv]['win_rate'] * 100:.0f}/{DB.TARGETS[lv] * 100:.0f}" for lv in off}))
    check(ca["EASY"]["win_rate"] >= 0.50, f"casual player wins EASY ({ca['EASY']['win_rate'] * 100:.0f} %)")
    check(ca["HARD"]["win_rate"] <= ex["HARD"]["win_rate"] + 0.10,
          f"HARD is no easier for the casual player ({ca['HARD']['win_rate'] * 100:.0f} vs {ex['HARD']['win_rate'] * 100:.0f} %)")
    check(all(ex[lv]["avg_s"] >= 30.0 for lv in levels), "matches last 30 s or more on average "
          + str({lv: round(ex[lv]["avg_s"]) for lv in levels}))
    check(all(ex[lv]["per_match"].get("cpu_fin", 0.0) >= 0.5 for lv in ("HARD", "LEGEND")),
          "from HARD up the CPU lands finishers " + str({lv: ex[lv]["per_match"].get("cpu_fin") for lv in ("HARD", "LEGEND")}))
    print(f"\nWRC7.1 AI BENCH GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
