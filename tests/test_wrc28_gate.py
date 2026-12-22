"""WRC28.2 gate: no parachute under a raised arm.

Every rig, arms overhead (a cage climb) and straight out: the skin of the flank stays near where it is with
the arms down. The skin shared by arm and trunk must be blended straight (LiveRig.linear_skin), so the linear blend
measured here is what the GPU draws.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402

FAILS: list[str] = []
GROW_MAX = 4.3      # inches the flank may move out against arms down (4.1 now; 5.7 with the weights as bound)


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def bulge(rig, joints, weights) -> float:
    """Inches the skin below the armpit stands outside the shoulder joints."""
    s = rig.skin_mats(joints, ground=False)
    arm_ids = [rig.idx["LeftArm"], rig.idx["RightArm"]]
    arm = np.where(np.isin(rig.bi, arm_ids), weights, 0.0).sum(1)
    rest = lambda n: (rig.A @ rig.rest[rig.idx[n]])[:3, 3]  # noqa: E731
    pz = rest("LeftArm")[2]
    m = (arm < 0.6) & (rig.pos[:, 2] < pz - 2.0) & (rig.pos[:, 2] > pz - 12.0) & (np.abs(rig.pos[:, 0]) < abs(rest("LeftArm")[0]) + 1.0)
    fore = [rig.idx[n] for n in ("LeftForeArm", "RightForeArm", "LeftHand", "RightHand")]
    m &= ~(np.where(np.isin(rig.bi, fore), weights, 0.0).sum(1) > 0.02)
    p = np.c_[rig.pos[m], np.ones(int(m.sum()))]
    x = np.einsum("mk,mkij,mj->mi", weights[m].astype(float), s[rig.bi[m]], p)[:, :3]
    sh = [(s[rig.idx[n]] @ np.r_[rest(n), 1.0])[:3] for n in ("LeftArm", "RightArm")]
    mid, across = (sh[0] + sh[1]) / 2.0, sh[0] - sh[1]
    half = float(np.linalg.norm(across)) / 2.0
    return float(np.abs((x - mid) @ (across / (2.0 * half))).max()) - half


def main() -> int:
    from render3d import live_rig as LR, poses as P
    poses = {"overhead": P.pose(lean=6, legs=((58, 88), (58, 88)), arms=((158, 12, 30), (158, 12, 30)), stance_w=7.0, ground=False),
             "out": P.pose(legs=((5, 10), (5, 10)), arms=((20, 90, 10), (20, 90, 10)), stance_w=7.0)}
    down = P.pose(legs=((5, 10), (5, 10)), arms=((5, 14, 10), (5, 14, 10)), stance_w=7.0)
    ids = sorted(p.stem for p in LR.LIVE_DIR.glob("*.npz"))
    worst = {k: (0.0, "") for k in poses}
    straight = True
    for rid in ids:
        rig = LR.get_live_rig(rid)
        arm = np.where(np.isin(rig.bi, [rig.idx["LeftArm"], rig.idx["RightArm"]]), rig.bw, 0.0).sum(1)
        fore = np.where(np.isin(rig.bi, [rig.idx[n] for n in ("LeftForeArm", "RightForeArm", "LeftHand", "RightHand")]), rig.bw, 0.0).sum(1)
        straight &= bool((rig.linear_skin()[(arm + fore > 0.05) & (arm + fore < 0.94)] > 0.99).all())
        base = bulge(rig, down, rig.bw)
        for k, j in poses.items():
            worst[k] = max(worst[k], (bulge(rig, j, rig.bw) - base, rid))
    check(len(ids) >= 36, f"{len(ids)} rigs measured")
    check(straight, "the skin shared by arm and trunk is blended straight on every rig")
    for k, (d, rid) in worst.items():
        check(d <= GROW_MAX, f"arms {k}: the flank moves out {d:.1f} in at most ({rid}; <= {GROW_MAX})")
    print(f"\nWRC28 GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
