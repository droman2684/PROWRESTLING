"""WRC8.1 / WRC28.1 gate: the cage stands whole, and the wrestlers still read through it.

tools/occlusion_audit.py plays every match type under the game's camera director and, every
second, compares the frame drawn with the cage against the same frame with the cage casting its
shadows but not drawn, over the wrestlers' pixels. The renderer cuts the cage away along the line
of sight through each wrestler only when renderer.CAGE_CUTAWAY is on. The user turned that down
(2026-12-22: "I don't like the see through cage"), so it is off and bars may cross the wrestlers.

  whole           the cutaway is off
  hidden          share of wrestler pixels a bar or pane touches, at 640x360 where a thin bar fills a whole
                  pixel: under HIDDEN_MAX (a denser cage than now would bury them)
  still a cage    the cage covers >= 2 % of the picture in those four
  other types     no match type without a cage hides anything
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
# WRC32: war games measured 13-30 % over six seeds, before and after the match flow change: one seed's 9 % was luck
HIDDEN_MAX = {"cage": 0.40, "hiac": 0.20, "wargames": 0.32, "chamber": 0.50}      # measured 0.30 0.12 0.18 0.43
CAGED = tuple(HIDDEN_MAX)


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def main() -> int:
    import match_harness
    import occlusion_audit as OA
    match_harness.setup()
    r, ctx = OA.make_renderer()
    modes = list(match_harness.EXHIBITION_MODES + match_harness.MULTI_MAN_MODES)
    res = {}
    for m in modes:
        res[m] = OA.audit_mode(m, ticks=1800 if m in CAGED else 600, every=60, r=r, ctx=ctx)
        x = res[m]
        print(f"    {m:9s} frames {x['frames']:3d}  hidden {x['hidden'] * 100:5.2f} %  worst {x['worst'] * 100:4.1f} %  "
              f"cage on screen {x['cage_px'] * 100:4.1f} %")
    from render3d import renderer as RR
    check(not RR.CAGE_CUTAWAY, "the cage is drawn whole (no cutaway)")
    for m in CAGED:
        x = res[m]
        check(x["frames"] >= 15 and x["hidden"] <= HIDDEN_MAX[m],
              f"{m}: {x['hidden'] * 100:.2f} % of wrestler pixels behind the cage (<= {HIDDEN_MAX[m] * 100:.0f} %)")
        check(x["cage_px"] >= 0.02, f"{m}: the cage still covers {x['cage_px'] * 100:.1f} % of the picture (>= 2 %)")
    others = [m for m in modes if m not in CAGED and res[m]["hidden"] > 0.0]
    check(not others, f"match types without a cage hide nothing ({', '.join(others) or 'none'})")
    print(f"\nWRC8.1 OCCLUSION GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
