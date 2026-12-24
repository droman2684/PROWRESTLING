"""WRC25.2, WRC46: how far each paired move buries one man's head in the other.

For every move and frame: the depth (inches) of the attacker's head centre and face under the victim's skin,
and of the victim's head centre under the skin of the attacker's trunk and legs (a hand on the head is a hold).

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


# WRC46: the thrown man's head in the thrower. A hand or a forearm on the head is a hold; in the trunk or a leg it is not
ARMS = ("LeftArm", "RightArm", "LeftForeArm", "RightForeArm", "LeftHand", "RightHand")


DEEPEST_IN = 10.0      # no point of a body is further than this from its skin: past it the side test has misread


def trunk(GL, rig, skin, foot, facing, step: int = 4):
    """(points, normals) of a man's skin without his arms."""
    pts, nrm = GL.surface_world(rig, skin, foot, facing, step=step)
    m = rig.__dict__.setdefault("_no_arms", {}).get(step)
    if m is None:
        ix = np.arange(0, len(rig.pos), step)
        on = rig.bi[ix, np.argmax(rig.bw[ix], axis=1)]
        arms = {rig.idx[n] for n in ARMS}
        m = rig._no_arms[step] = np.array([int(b) not in arms for b in on])
    return pts[m], nrm[m]


def head(rig, skin, foot, facing) -> np.ndarray:
    from render3d import footwork as FW
    M = np.eye(4)
    M[:3, :3], M[:3, 3] = FW._rot(facing), foot
    return np.asarray(rig.head_world(skin, M), float)


def under(pts, nrm, C) -> np.ndarray:
    """Inches each point of C lies under the skin (negative: outside it)."""
    out = np.empty(len(C))
    P, N = np.asarray(pts, np.float32), np.asarray(nrm, np.float32)
    C = np.asarray(C, np.float32)
    PP = (P * P).sum(1)
    for k in range(0, len(C), 256):
        c = C[k:k + 256]
        D2 = np.maximum(0.0, (c * c).sum(1)[:, None] + PP[None] - 2.0 * c @ P.T)
        near = np.argpartition(D2, 12, axis=1)[:, :12]
        side = np.einsum("ijk,ijk->ij", P[near] - c[:, None], N[near]).mean(1)
        d = np.sqrt(D2.min(1))
        out[k:k + 256] = np.where((side > 0.0) & (d < DEEPEST_IN), d, -d)
    return out


def audit(pairs, moves=None) -> dict:
    """{move: [(pair, p, depth of the attacker's head, depth of the victim's head), ...]}"""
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
                rows.append((f"{a}:{b}", round(float(p), 3), depth(GL, ra, r, rb),
                             float(under(*trunk(GL, ra, r["atk_skin"], r["atk_foot"], r["atk_facing"]),
                                         head(rb, r["vic_skin"], r["vic_foot"], r["vic_facing"])[None])[0])))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pairs", default="hogan:vader,hbk:hogan")
    ap.add_argument("--moves", default="")
    ap.add_argument("--deep", type=float, default=0.0)
    a = ap.parse_args()
    res = audit([tuple(x.split(":")) for x in a.pairs.split(",")], set(filter(None, a.moves.split(","))) or None)
    for c, who in ((2, "the attacker's head in the victim"), (3, "the victim's head in the attacker")):
        tot = bad = 0
        for gid, rows in sorted(res.items(), key=lambda kv: -sum(x[c] > a.deep for x in kv[1])):
            n = [x for x in rows if x[c] > a.deep]
            tot, bad = tot + len(rows), bad + len(n)
            if n:
                w = max(n, key=lambda x: x[c])
                print(f"  {gid:28s} {len(n):4d}/{len(rows):4d} frames  worst {w[c]:4.1f} in  {w[0]} p={w[1]}  span p {min(x[1] for x in n)}-{max(x[1] for x in n)}")
        print(f"{who}: {bad}/{tot} frames")


if __name__ == "__main__":
    main()
