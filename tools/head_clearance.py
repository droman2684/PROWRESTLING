"""WRC25.2: how far each paired move buries the lifter's head in the man he lifts.

For every move and frame: the depth (inches) of the attacker's head centre and face under the victim's skin.

    python tools/head_clearance.py [--pairs hogan:vader,hbk:hogan] [--moves a,b] [--deep 2.0]
"""
from __future__ import annotations

import argparse
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "src"), os.path.join(ROOT, "tools")]

import numpy as np  # noqa: E402


def depth(GL, rig_a, r, rig_v) -> float:
    """Inches the attacker's head centre lies under the victim's skin (<= 0: outside it)."""
    from render3d import footwork as FW
    M = np.eye(4)
    M[:3, :3] = FW._rot(r["atk_facing"])
    M[:3, 3] = r["atk_foot"]
    c = np.asarray(rig_a.head_world(r["atk_skin"], M), float)
    pts, nrm = GL.surface_world(rig_v, r["vic_skin"], r["vic_foot"], r["vic_facing"], step=4)
    d = pts - c
    dist = np.linalg.norm(d, axis=1)
    near = np.argsort(dist)[:12]                    # inside when the nearby skin faces away from it
    side = float(np.mean(np.einsum("ij,ij->i", d[near], nrm[near])))
    return float(dist[near[0]]) if side > 0.0 else -float(dist[near[0]])


def audit(pairs, moves=None) -> dict:
    """{move: [(pair, p, depth), ...]}"""
    import anim_review_sheet as ARS
    from render3d import grapple_library as GL
    from render3d.live_rig import get_live_rig
    out = {}
    for gid, gdef in GL.GRAPPLE_LIBRARY.items():
        if moves and gid not in moves:
            continue
        rows = out[gid] = []
        for a, b in pairs:
            ra, rb, gs = get_live_rig(a), get_live_rig(b), {}
            for p in ARS._frames(gdef):
                r = GL.evaluate_grapple_pair(gdef, p, ra, rb, ARS.ORIGIN, ARS.FLOOR, t_clock=p * gdef.duration_s, grip_state=gs)
                rows.append((f"{a}:{b}", round(float(p), 3), depth(GL, ra, r, rb)))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pairs", default="hogan:vader,hbk:hogan")
    ap.add_argument("--moves", default="")
    ap.add_argument("--deep", type=float, default=0.0)
    a = ap.parse_args()
    res = audit([tuple(x.split(":")) for x in a.pairs.split(",")], set(filter(None, a.moves.split(","))) or None)
    tot = bad = 0
    for gid, rows in sorted(res.items(), key=lambda kv: -sum(d > a.deep for _, _, d in kv[1])):
        n = [x for x in rows if x[2] > a.deep]
        tot, bad = tot + len(rows), bad + len(n)
        if n:
            w = max(n, key=lambda x: x[2])
            print(f"  {gid:28s} {len(n):4d}/{len(rows):4d} frames  worst {w[2]:4.1f} in  {w[0]} p={w[1]}  span p {min(x[1] for x in n)}-{max(x[1] for x in n)}")
    print(f"head inside the other man: {bad}/{tot} frames")


if __name__ == "__main__":
    main()
