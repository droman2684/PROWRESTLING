"""WRC24 gate: arms, spine and neck stay inside human ranges (tools/joint_audit.py).

Rates are violations per 1000 joints measured. Before WRC24 elbows folded sideways in 182 of 1000 match
arms and 256 of 1000 in the paired moves. The lifts whose grips sit across the lifter's body keep an arm
too far across the chest: those limits hold the line until WRC25 moves the grips.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["FPSPW_FEEL"] = "CLASSIC"
ROOT = Path(__file__).resolve().parents[1]
for p in ("src", "tools"):
    sys.path.insert(0, str(ROOT / p))

CORE = {k: 0.5 for k in ("forearm_twist", "wrist", "spine_flex", "spine_ext", "spine_side", "spine_twist",
                         "neck_flex", "neck_ext", "neck_side", "neck_twist")}
MATCH_MAX = dict(CORE, elbow_flex=1.0, elbow_side=5.0, elbow_hyper=1.0, arm_twist=1.0, arm_back=3.0, arm_across=10.0)
MOVES_MAX = dict(CORE, elbow_flex=1.0, elbow_side=18.0, elbow_hyper=2.0, arm_twist=1.0, arm_back=6.0, arm_across=22.0)


def main() -> int:
    import joint_audit as JA
    bad = 0
    for name, res, lim in (("matches", JA.audit(verbose=False), MATCH_MAX), ("paired moves", JA.audit_moves(verbose=False), MOVES_MAX)):
        print(f"{name}: {res['n']} bodies")
        for k, m in lim.items():
            r = res["per_1000"][k]
            ok = r <= m
            bad += not ok
            print(f"  {'PASS' if ok else 'FAIL'} {k} {r:.2f}/1000 (<= {m:g})")
        ok = res["n"] >= 9000
        bad += not ok
        print(f"  {'PASS' if ok else 'FAIL'} enough measured")
    print(f"\nWRC24 GATE: {'ALL CHECKS PASSED' if not bad else f'{bad} FAILURE(S)'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
