"""WRC6.6 gate: posed hand shapes for grips.

The live models have one rigid open hand and a fist morph (live_rig.HAND_POSES: open 0, grip 0.55,
fist 1). Two seeded CPU-vs-CPU matches on the live rigs; each frame's live items are read per
wrestler and state:

  lock-up (grapple)            both hands hold: median curl 0.35 .. 0.75
  throwing (before impact)     the holding hands curl: median of the more-curled hand 0.35 .. 0.75
  striking (punch)             the striking hand closes to a fist (>= 0.9) in most punches
  down / pinned                hands open (median <= 0.1)
"""
from __future__ import annotations

import os
import statistics
import sys
from collections import defaultdict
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
    match_harness.setup()
    import play3d
    from render3d import sim_bridge as SB
    from render3d.camera import CameraDirector
    samples: dict[str, list] = defaultdict(list)
    punches: dict[tuple, float] = {}
    for p1, p2, seed in (("hogan", "bret", 11), ("vader", "hbk", 12)):
        sim, sfx = play3d.make_match(p1, p2, seed, headless=True, mode="singles")
        for w in sim.wrestlers:
            w.control = "CPU"
        director = CameraDirector(aspect=16 / 9)
        director.snap(SB.focus_points(sim))
        by_legend = {w.roster_id: w for w in sim.wrestlers if w.role == "active"}
        for f in range(60 * 70):
            sim.clock.tick += 1
            sim.step_fixed_tick(sim.clock.tick, (0, 0, False), (0, 0, False), sfx)
            cam = director.update(1 / 60, SB.focus_points(sim))
            SB.scene(sim, cam)
            for it in SB.take_live():
                w = by_legend.get(it.get("legend"))
                if w is None or "fist" not in it:
                    continue
                st = str(w.state)
                fl, fr = it["fist"]
                if st == "grapple" and w.state_time > 0.3:
                    samples["tie"].append(min(fl, fr))
                elif st == "throw_atk" and w.state_time > 0.25:
                    it_t = next((i for i in sim.match.interactions if i.kind == "grapple" and i.phase == "throw"
                                 and i.winner is w), None)
                    if it_t is not None and SB.move_progress(it_t) < 0.85:     # before the impact lets go
                        samples["throw"].append(max(fl, fr))
                elif st in ("down", "pin_vic"):
                    samples["down"].append(max(fl, fr))
                elif st == "punch":
                    key = (seed, w.roster_id, getattr(w, "live_strike_id", None) or round(sim.clock.tick / 30))
                    punches[key] = max(punches.get(key, 0.0), fl, fr)
    for k in ("tie", "throw", "down"):
        print(f"    {k}: {len(samples[k])} samples, median {statistics.median(samples[k]) if samples[k] else float('nan'):.2f}")
    check(len(samples["tie"]) > 30 and 0.35 <= statistics.median(samples["tie"]) <= 0.75,
          "lock-up: both hands curl to a grip (median 0.35 .. 0.75)")
    check(len(samples["throw"]) > 30 and 0.35 <= statistics.median(samples["throw"]) <= 0.75,
          "throws: the holding hands curl to a grip (median 0.35 .. 0.75)")
    check(len(samples["down"]) > 30 and statistics.median(samples["down"]) <= 0.1, "down and pinned: hands open")
    fisted = sum(v >= 0.9 for v in punches.values())
    check(len(punches) >= 5 and fisted >= 0.7 * len(punches), f"punches: the striking hand is a fist ({fisted}/{len(punches)})")
    print(f"\nWRC6.6 HAND SHAPE GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
