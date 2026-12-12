"""WRC6.4 gate: blends between states, measured by bone velocity (tools/blend_audit.py).

Two seeded CPU-vs-CPU singles matches on the live rigs; six bones per wrestler tracked on the skinned
model. A pop is a one-frame jump of 3 in or more that is 2.5 times its neighbours' moves.

  pops per 1000 wrestler-frames   <= 24   (58 before WRC6.4; most left are 3-6 in boot steps at a
                                           gait switch, where the grounding must lift the body at once
                                           so no boot dips under the mat)
  big pops (>= 8 in) outside the paired moves (WRC6.5)   <= 1.5 per 1000
  no state family is a pop factory: no one state change carries more than 30% of the pops
"""
from __future__ import annotations

import os
import sys
from collections import Counter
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
    import blend_audit as BA
    r = BA.audit(seeds=2, frames=2400, verbose=False)
    n = max(1, r["frames"])
    check(r["frames"] > 3000, f"{r['frames']} wrestler-frames measured (> 3000)")
    check(r["pops_per_1000"] <= 24.0, f"{r['pops_per_1000']:.1f} pops per 1000 wrestler-frames (<= 24; 58 before WRC6.4)")
    big = [p for p in r["all"] if p["jump_in"] >= 8.0 and not str(p["mode"]).startswith("mv-")]
    check(1000.0 * len(big) / n <= 1.5, f"{len(big)} big pops (>= 8 in) outside paired moves: {1000.0 * len(big) / n:.2f} per 1000 (<= 1.5)")
    fam = Counter(f"{p['change'][2]}->{p['change'][3]}" if p["change"] else f"(in {p['mode']})" for p in r["all"])
    top, cnt = fam.most_common(1)[0] if fam else ("-", 0)
    check(cnt <= 0.30 * max(1, r["pops"]), f"largest pop family {top}: {cnt} of {r['pops']} (<= 30%)")
    print(f"\nWRC6.4 BLEND GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
