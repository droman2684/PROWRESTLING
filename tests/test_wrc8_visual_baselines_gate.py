"""WRC8.4 gate: visual regression baselines for every match type and arena.

tools/visual_regression.py holds a reference frame for each of the 15 match types (match_*: a
seeded CPU match drawn as the game draws it, live rigs, crowd, cage and props) and each of the six
ring themes (arena_*); test_render3d_rc12_gate.py compares them all on every gate run.

  coverage        a reference for every match type and every ring theme
  reproducible    a match scene drawn again in the same process, after other matches, is byte
                  for byte the same (but for the GPU's last-digit rounding): no render cache carries over from one match to the next
                  (they were keyed by id(), and a new match's men could get a finished match's
                  addresses), and cosmetic sway is seeded per match, not by id()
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
    import match_harness
    from render3d.ring_themes import RING_THEMES
    import visual_regression as VR
    modes = list(match_harness.EXHIBITION_MODES + match_harness.MULTI_MAN_MODES)
    missing = [m for m in modes if not (VR.REFS / f"match_{m}.png").exists()]
    missing += [t["id"] for t in RING_THEMES if not (VR.REFS / f"arena_{t['id']}.png").exists()]
    check(not missing, f"references for all {len(modes)} match types and {len(RING_THEMES)} arenas (missing {missing})")

    import moderngl
    import pygame
    pygame.init()
    from render3d.renderer import WrestlingRenderer
    ctx = moderngl.create_standalone_context(require=330)
    r = WrestlingRenderer(ctx, size=VR.SIZE)
    keep = (match_harness.EXHIBITION_MODES, match_harness.MULTI_MAN_MODES)
    try:
        match_harness.EXHIBITION_MODES, match_harness.MULTI_MAN_MODES = ("singles", "cage", "tag"), ()
        first = VR._match_scenes(r)
        match_harness.EXHIBITION_MODES = ("tag", "singles", "cage")
        again = VR._match_scenes(r)
    finally:
        match_harness.EXHIBITION_MODES, match_harness.MULTI_MAN_MODES = keep
    # WRC43: the skin detail uses screen derivatives, which the GPU may round either way from draw to draw (seen:
    # 2 pixels, by 1 level of 255). Anything a cache carried over would show far more than that.
    import numpy as np

    def alike(a, b):
        d = np.abs(np.frombuffer(a, np.uint8).astype(int) - np.frombuffer(b, np.uint8)).reshape(-1, 3).max(axis=1)
        return d.max() <= 1 and np.count_nonzero(d) <= 1e-4 * len(d)
    same = [k for k in first if alike(first[k], again[k])]
    check(len(same) == len(first), f"match scenes drawn again, in another order, are identical ({len(same)}/{len(first)})")
    print(f"\nWRC8.4 VISUAL BASELINES GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
