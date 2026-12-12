"""WRC6 RC gate: the animation review sheet of every move (tools/anim_review_sheet.py).

All 42 paired moves of render3d.grapple_library, light-on-heavy (Hogan on Vader) and heavy-on-light
(HBK on Hogan), stepped at 60 fps with the move's grip memory as the game plays them:

  pops       one-frame bone jumps (3 in, 2.5x both neighbours), both men, 6 bones each:
             <= 0.75 per move run (1527 in 84 runs before the WRC6.6 review), none of 15 in or more
  slides     an attacker boot on the mat moving over 1.5 in in a frame: none
  floating   a gripping hand or a laid-down victim off the skin / mat by over 3 cm: <= 1%

Pops between states in play are tests/test_wrc6_blend_gate.py; foot slide in locomotion is
test_wrc6_foot_lock_gate.py. `python tools/anim_review_sheet.py --sheet DIR` renders the sheet.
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

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def main() -> int:
    import anim_review_sheet as R
    r = R.audit_all(verbose=False)
    runs = len(r["moves"])
    big = [(m["gid"], m["pair"], x["p"], x["bone"], x["jump_in"]) for m in r["moves"] for x in m["pops"] if x["jump_in"] >= 15.0]
    check(runs >= 80, f"{runs} move runs reviewed")
    check(r["pops"] <= 0.75 * runs, f"{r['pops']} pops in {runs} move runs (<= {0.75 * runs:.0f}; 1527 before the review)")
    check(not big, f"no pop of 15 in or more {big[:3]}")
    check(r["slides"] == 0, f"{r['slides']} attacker boot slides")
    check(r["floating"] <= 0.01 * max(1, r["contact_n"]), f"{r['floating']}/{r['contact_n']} floating contacts (<= 1%)")
    print(f"\nWRC6 REVIEW SHEET GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
