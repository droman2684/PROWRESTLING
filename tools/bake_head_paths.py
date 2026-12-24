"""WRC46: work out the path that takes the thrown man's head past the thrower's body in every paired move.

The holds were posed on the game's plain figure; on the models the held man's head went through the thrower's
chest, hips or thighs. For each move, over four pairs of different sizes, this finds the smallest smooth shift of
the held man (in the thrower's own directions: right, ahead, up) that keeps the middle of his head outside the
thrower's trunk and legs, and writes src/render3d/head_paths.py. Run it again after changing a move's keys.

    python tools/bake_head_paths.py [--only move,move] [--dry]
"""
from __future__ import annotations

import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]

import numpy as np  # noqa: E402

PAIRS = (("hogan", "bret"), ("hbk", "vader"), ("vader", "hbk"), ("hogan", "vader"))
FLOOR = 44.0
CLEAR = 3.5                     # the middle of his head this far outside the skin, if it costs little
GRID = 2.0                      # inches between the shifts tried
SIDE = np.arange(-12.0, 12.1, GRID)
UP = np.arange(0.0, 8.1, GRID)
# the side of the thrower a head may go to (1: his right, -1: his left), where the free choice made the holding arm
# reach too far across his own chest (tests/test_wrc24_gate.py)
SIDE_OF = {"swinging_neckbreaker": -1}
LEAVE = ("tombstone_piledriver",)           # 2 in of help, and it cost him an arm across the chest
W_IN, W_NEAR, W_FAR, W_SPEED = 3.0, 0.25, 0.012, 1.2


def frames(gid: str, pair, step: int = 2) -> list:
    """[(p, head, chest, trunk points, normals, the thrower's directions, free to rise)] of one move, un-shifted"""
    import head_clearance as HC
    from render3d import footwork as FW, grapple_library as GL, sim_bridge as SB
    A, V = (SB._live_rig(x) for x in pair)
    g, st, out = GL.GRAPPLE_LIBRARY[gid], {}, []
    n = int(g.duration_s * 60 * g.end_p)
    for i in range(n + 1):
        p = i / n * g.end_p
        r = GL.evaluate_grapple_pair(g, p, A, V, (0.0, 0.0, FLOOR, 0.3), FLOOR, t_clock=i / 60, grip_state=st)
        if i % step:
            continue
        pts, nrm = HC.trunk(GL, A, r["atk_skin"], r["atk_foot"], r["atk_facing"])
        head = HC.head(V, r["vic_skin"], r["vic_foot"], r["vic_facing"])
        chest = np.array(GL._bone_world_pos(V, r["vic_skin"], r["vic_foot"], r["vic_facing"], "Spine2"))
        a, b, _k = GL._seg_g(g.phases, p)
        up = not (a.vic_standing or b.vic_standing or a.vground or b.vground) and p < 0.97
        out.append((p, head, chest, pts, nrm, FW._rot(r["atk_facing"]), up))
    return out


def solve(gid: str):
    import head_clearance as HC
    from render3d import grapple_library as GL, head_paths as HP
    HP.PATHS.pop(gid, None)
    if gid in LEAVE:
        return gid, 0.0, ()
    off = np.array([(x, y, z) for z in UP for y in SIDE for x in SIDE])
    F = [frames(gid, pr) for pr in PAIRS]
    worst = max(HC.under(f[3], f[4], f[1][None])[0] for q in F for f in q)
    if worst < -0.5:
        return gid, worst, ()
    n, sec = len(F[0]), GL.GRAPPLE_LIBRARY[gid].duration_s
    cost = np.zeros((n, len(off)))
    for q in F:
        for i, (_p, head, chest, pts, nrm, R, up) in enumerate(q):
            d = HC.under(pts, nrm, head + off @ R.T)
            cost[i] += W_IN * np.maximum(0.0, d + 1.0) ** 2 + W_NEAR * np.maximum(0.0, d + CLEAR) ** 2
            c = HC.under(pts, nrm, np.vstack((chest[None], chest + off @ R.T)))
            cost[i] += W_NEAR * np.maximum(0.0, c[1:] - max(c[0], -3.0)) ** 2      # nor his chest deeper than it was
            if not up:
                cost[i][off[:, 2] > 0.0] = 1e6
    if gid in SIDE_OF:
        cost[:, off[:, 0] * SIDE_OF[gid] < 0.0] += 1e4
    cost += W_FAR * len(F) * (off ** 2).sum(1)
    cost[-1] += 50.0 * (off ** 2).sum(1)                       # he ends where the move leaves him
    step = W_SPEED * len(F) * ((off[:, None] - off[None]) ** 2).sum(2) * 0.25
    best, back = cost[0], []
    for i in range(1, n):
        t = best[:, None] + step
        k = t.argmin(0)
        back.append(k)
        best = t[k, np.arange(len(off))] + cost[i]
    k = int(best.argmin())
    path = [k]
    for b in reversed(back):
        path.append(int(b[path[-1]]))
    X, P = off[path[::-1]], np.array([f[0] for f in F[0]])
    w = 0.045 / sec                                            # rounded off: the shifts tried are 2 in apart
    G = np.exp(-0.5 * ((P[:, None] - P[None]) / w) ** 2)
    X = (G @ X) / G.sum(1)[:, None]
    X[-1] = 0.0
    at = np.unique(np.concatenate((np.arange(0, n, 2), [n - 1])))
    rows = [(round(float(P[i]), 3), *(round(float(v), 1) + 0.0 for v in X[i])) for i in at]
    if max(abs(v) for r in rows for v in r[1:]) < 0.3:
        return gid, worst, ()
    keep = [r for j, r in enumerate(rows) if j in (0, len(rows) - 1) or any(any(v for v in rows[m][1:]) for m in (j - 1, j, j + 1))]
    return gid, worst, tuple(keep)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", default="")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    from render3d import grapple_library as GL, head_paths as HP
    ids = [x for x in a.only.split(",") if x] or list(GL.GRAPPLE_LIBRARY)
    old = dict(HP.PATHS)
    with ProcessPoolExecutor(6) as ex:
        for gid, worst, path in ex.map(solve, ids):
            old.pop(gid, None)
            if path:
                old[gid] = path
            print(f"{gid:26s} head {worst:5.1f} in under the skin; " + (f"moved up to {max(np.linalg.norm(r[1:]) for r in path):.1f} in" if path else "left alone"), flush=True)
    if not a.dry:
        p = ROOT / "src" / "render3d" / "head_paths.py"
        top = p.read_text(encoding="utf-8").split("PATHS = {")[0]
        body = "".join(f'    "{g}": (\n' + "".join(f"        {r},\n" for r in old[g]) + "    ),\n" for g in GL.GRAPPLE_LIBRARY if g in old)
        p.write_text(top + "PATHS = {\n" + body + "}\n", encoding="utf-8")


if __name__ == "__main__":
    main()
