"""WRC6.1 gate: foot locking at a sprint.

A rope run (start, full-speed strides, the brace and turn on the ropes, the launch back) for a
light, a middle and a super-heavy wrestler, measured on the skinned boots (tools/running_kick_audit_lab):

  planted-boot slide       p95 under 2 in a frame
  no boot under the mat    lowest sole >= 0 in
  a real flight phase      the swing boot clears the mat by >= 6 in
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
    import pygame
    pygame.init()
    import running_kick_audit_lab as LAB
    res = LAB.audit_running("gate", render=False)
    for legend in ("hbk", "bret", "vader"):
        r = res[legend]
        check(r["planted_drift_in_p95"] < 2.0, f"{legend}: planted-boot slide p95 {r['planted_drift_in_p95']:.2f} in (< 2)")
        check(r["min_sole_z_above_mat_in"] >= 0.0, f"{legend}: lowest sole {r['min_sole_z_above_mat_in']:.2f} in above the mat (>= 0)")
        check(r["max_swing_lift_in"] >= 6.0, f"{legend}: swing boot lifts {r['max_swing_lift_in']:.1f} in (>= 6)")
    print(f"\nWRC6 FOOT LOCK GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
