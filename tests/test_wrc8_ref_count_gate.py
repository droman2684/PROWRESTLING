"""WRC8.2 gate: the referee's count and the HUD count stay in step.

Seeded CPU matches (singles, tag, Triple Threat). For every count the pin reaches:

  slap on the count   the ref's slapping hand is at the mat (<= 9 in) on the tick the count goes up,
                      and lowest within one tick of it
  a real swing        the hand comes down over several frames (no frame drops it > 14 in) and is
                      up (>= 40 in) 0.3 s before the count
  beside the cover    the ref is within 115 px of the pin when he counts
  HUD in step         the count badge first shows on the count's tick, never before it
"""
from __future__ import annotations

import math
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
    import pygame
    import match_harness
    match_harness.setup()
    import play3d
    from render3d import sim_bridge as SB
    surf = pygame.Surface((640, 360), pygame.SRCALPHA)
    counts = []          # (hand z at count, min z tick offset, max drop, z 0.3 s before, ref dist, badge ok)
    for seed in range(6):
        mode = ("singles", "tag", "triple")[seed % 3]
        sim, sfx = play3d.make_match("hogan", "bret", 500 + seed, headless=True, mode=mode, cpu_only=True)
        for w in sim.wrestlers:
            w.control = "CPU"
        hist: list[float] = []
        cur, seen_n, badge_before = None, 0, False
        t = 0
        pending = None
        while t < 60 * 60 * 6 and not sim.match.is_victory:
            sim.step_fixed_tick(sim.clock.tick + 1, (0, 0, False), (0, 0, False), sfx)
            sim.clock.tick += 1
            t += 1
            pin = sim.match.active_pin_or_sub()
            if pin is None or pin.kind != "pin":
                cur, hist, pending = None, [], None
                continue
            if pin is not cur:
                cur, hist, seen_n, pending = pin, [], 0, None
            z = float(SB.ref_pose(sim, sim.ref)["haR"][2])
            hist.append(z)
            surf.fill((0, 0, 0, 0))
            badge = SB.draw_count_overlay(surf, sim, None) and int(getattr(sim.match, "ringout_count", 0)) == 0
            n = int(pin.pin_count)
            if pending is not None:                 # one tick after a count: was the low point there?
                zc, i_c, rec = pending
                lo = min(range(max(0, i_c - 2), len(hist)), key=lambda i: hist[i])
                rec[1] = lo - i_c
                counts.append(tuple(rec))
                pending = None
            if n > seen_n:
                seen_n = n
                i_c = len(hist) - 1
                win = hist[max(0, i_c - 18): i_c + 1]
                drop = max((a - b for a, b in zip(win, win[1:])), default=0.0)
                before = hist[i_c - 18] if i_c >= 18 else 99.0
                d = math.hypot(sim.ref.x - pin.victim.x, sim.ref.y - pin.victim.y)
                pending = (z, i_c, [z, 0, drop, before, d, badge and not badge_before])
                badge_before = False
            elif n == seen_n and n == 0:
                badge_before = badge_before or badge
    print(f"    {len(counts)} counts")
    check(len(counts) >= 8, f"{len(counts)} counts seen (>= 8)")
    check(all(c[0] <= 9.0 for c in counts), f"hand at the mat on the count: worst {max(c[0] for c in counts):.1f} in (<= 9)")
    check(all(abs(c[1]) <= 1 for c in counts), f"lowest within a tick of the count: offsets {sorted(set(c[1] for c in counts))}")
    check(all(c[2] <= 14.0 for c in counts), f"a swing, not a snap: biggest one-frame drop {max(c[2] for c in counts):.1f} in (<= 14)")
    check(all(c[3] >= 40.0 for c in counts), f"arm up 0.3 s before: lowest {min(c[3] for c in counts):.1f} in (>= 40)")
    check(all(c[4] <= 115.0 for c in counts), f"ref beside the cover: farthest {max(c[4] for c in counts):.0f} px (<= 115)")
    check(all(c[5] for c in counts), f"HUD badge first shows on the count's tick ({sum(c[5] for c in counts)}/{len(counts)})")
    print(f"\nWRC8.2 REF COUNT GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
