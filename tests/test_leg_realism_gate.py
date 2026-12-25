"""Leg-realism gate (after 2.0): legs and feet stay inside what a human body can do.

CPU singles and tag matches on the live rigs, every wrestler's legs measured every frame
(tools/leg_audit.py), plus every paired move stepped at 60 fps on two body pairs:

  joint ranges (per 1000 leg-frames)   knee bends sideways / backwards, hip turned past 45 deg,
                                       hip flexed / spread / extended past its range, shin or foot
                                       twisted past the ankle's range
  body                                 legs through each other, boots crossing, joints under the mat
  paired moves                         the same joint ranges on attacker and victim

Before the pass (singles, 1 seed): knee bent sideways 519/1000, foot turned 115/1000,
hip turned 21/1000.
"""
from __future__ import annotations

import os
import sys
from concurrent.futures import ProcessPoolExecutor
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


# per 1000 leg-frames; the joint limits themselves are tools/leg_audit.LIMITS
MATCH_MAX = {
    "knee_hyper": 0.5, "knee_side": 3.0, "knee_twist": 1.0, "hip_twist": 1.0, "hip_flex": 1.0,
    "hip_ext": 1.0, "hip_abd": 1.0, "hip_add": 1.0, "tibia_rot": 0.5, "foot_roll": 1.0, "foot_turn": 4.0,
    "knee_flex": 1.0, "ankle_dorsi": 2.0, "ankle_plantar": 2.0, "hamstring": 1.0,
    "floor": 3.0, "cross": 1.5, "touch": 3.0,
}
HIP_RANGE = ("hip_flex", "hip_ext", "hip_abd", "hip_add", "hamstring")
MOVES_MAX = {"knee_hyper": 0.5, "knee_side": 1.0, "hip_twist": 1.0, "tibia_rot": 1.0, "foot_turn": 15.0,
             "hamstring": 4.0}


def matches(mode: str) -> dict:
    import leg_audit as LA
    return LA.audit(seeds=6, frames=2400, modes=(mode,), verbose=False)


def main() -> int:
    import leg_audit as LA
    print("LEG REALISM GATE")
    # WRC32: three matches a mode, not one: a single match full of rope runs decided the hip range on its own
    # WRC47: six, and longer: legs touch while walking about 2.3-2.8 times per 1000 with or without it, and three
    # matches with much walking in them read 3.0 (12 matches: 2.3)
    # WRC49: touch may be 3.0, it was 2.5, which is inside that spread: over 36 matches 2.45, and 2.65 before
    # WRC49; this gate's own matches read 2.57-2.61
    with ProcessPoolExecutor(2) as ex:
        rs = list(ex.map(matches, ("singles", "tag")))
    n = sum(r["leg_frames"] for r in rs)
    check(n > 15000, f"{n} leg-frames measured (> 15000)")
    counts = {k: sum(r["counts"].get(k, 0) for r in rs) for k in LA.CHECKS}
    rate = {k: round(1000.0 * v / max(1, n), 2) for k, v in counts.items()}
    # aimed kicks (the "kick" clip) keep their authored path to the contact point and skip the hip range
    # cap on purpose (render3d.sim_bridge, like the paired moves): their hip range is not counted here
    for k in HIP_RANGE:
        kicks = sum(dict(r["by_mode"].get(k, [])).get("kick", 0) for r in rs)
        if kicks:
            rate[k] = round(1000.0 * (counts.get(k, 0) - kicks) / max(1, n), 2)
            print(f"  (matches: {k} leaves out {kicks} aimed-kick leg-frames)")
    for k, lim in MATCH_MAX.items():
        check(rate.get(k, 0.0) <= lim, f"matches: {k} {rate.get(k, 0.0):.2f}/1000 (<= {lim})")
    m = LA.audit_moves(verbose=False)
    mr = m["per_1000"]
    for k, lim in MOVES_MAX.items():
        check(mr.get(k, 0.0) <= lim, f"paired moves: {k} {mr.get(k, 0.0):.2f}/1000 (<= {lim})")
    print()
    print("LEG REALISM GATE: " + ("ALL CHECKS PASSED" if not FAILS else f"{len(FAILS)} FAILURE(S)"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
