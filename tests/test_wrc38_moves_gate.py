"""WRC38.3 / WRC38.4 gate: the body between a paired move's key poses (render3d.move_body), on every grapple at 60 fps,
with the layer off and on.

  boots     a planted boot stays where it was put (they glided 25 in a move)
  still     neither man is a still picture
  smooth    nothing the layer adds is thrown about
  keys      at each landing both men are where the move puts them
  beats     (WRC38.4) no move goes over about 0.25 s without a new pose; its hand-posed beats leave its own keys alone
            and throw nobody about
  statues   (WRC41) nobody stays within 3 in of one pose for over 0.45 s, waiting on the mat included
  cost      a frame, and the first frame of a move (when the steps are planned)
"""
from __future__ import annotations

import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np

BONES = ("Hips", "Spine2", "Head", "LeftHand", "RightHand", "LeftFoot", "RightFoot")
PAIRS = (("hogan", "bret"), ("bret", "vader"))
FLOOR = 48.0


def longest_hold(X, n, sec):
    """The longest time (s) in which none of a man's bones strays 3 in from where it was."""
    best = 0
    for i in range(len(X)):
        far = np.linalg.norm(X[i:] - X[i], axis=2).max(1) > 3.0
        best = max(best, int(np.argmax(far)) if far.any() else len(far) - 1)
    return best * sec / n


def beats(gid):
    """A move's longest wait for a new pose (s), how far its beats move its own keys, jolts without / with them."""
    from render3d import grapple_library as GL, key_beats as KB, sim_bridge as SB
    g = GL.GRAPPLE_LIBRARY[gid]
    ps = sorted([q.p for q in g.phases] + [b.p for b in KB.BEATS.get(gid, ())])
    gap = max(b - a for a, b in zip(ps, ps[1:])) * g.duration_s
    A, V = SB._live_rig("hogan"), SB._live_rig("bret")
    n = int(g.duration_s * 60 * g.end_p)
    keys, jolt = [], []
    for on in (False, True):
        KB.ENABLED = on
        GL._G_CURVES.clear()
        GL.MB._PLANS.clear()
        c = [GL._sample_g(g, q.p) for q in g.phases]
        keys.append(np.array([[x for w in ("atk", "vic") for v in k[w].values() for x in v] + list(k["apos"]) + list(k["vpos"]) for k in c]))
        st, X = {}, []
        for i in range(n + 1):
            r = GL.evaluate_grapple_pair(g, i / n * g.end_p, A, V, (0.0, 0.0, FLOOR, 0.5), FLOOR, t_clock=i / 60, grip_state=st)
            X.append([GL._bone_world_pos(rig, r[q + "_skin"], r[q + "_foot"], r[q + "_facing"], b)
                      for rig, q in ((A, "atk"), (V, "vic")) for b in BONES])
        jolt.append(float(np.linalg.norm(np.diff(np.array(X), 2, axis=0), axis=2).max()))
    return gid, gap, float(np.abs(keys[1] - keys[0]).max()), jolt[0], jolt[1]


def play(job):
    """One move, one pair, layer off / on -> per man: (boot glide in, share of still frames, jolts), landings, ms."""
    gid, pair, on = job
    from render3d import grapple_library as GL, move_body as MB, sim_bridge as SB
    MB.ENABLED = on
    g = GL.GRAPPLE_LIBRARY[gid]
    A, V = (SB._live_rig(x) for x in pair)
    n = max(30, int(g.duration_s * 60 * g.end_p))
    lands = MB._lands(g)
    st, P, G, ms, at = {}, ([], []), [], [], []
    ps = sorted(set([i / n * g.end_p for i in range(n + 1)]))
    for p in ps:
        t0 = time.perf_counter()
        r = GL.evaluate_grapple_pair(g, p, A, V, (0.0, 0.0, FLOOR, 0.5), FLOOR, t_clock=p * g.duration_s, grip_state=st)
        ms.append((time.perf_counter() - t0) * 1e3)
        for k, (rig, q) in enumerate(((A, "atk"), (V, "vic"))):
            P[k].append([GL._bone_world_pos(rig, r[q + "_skin"], r[q + "_foot"], r[q + "_facing"], b) for b in BONES])
        G.append((r["atk_ground"], r["vic_ground"]))
    for p in lands:
        r = GL.evaluate_grapple_pair(g, p, A, V, (0.0, 0.0, FLOOR, 0.5), FLOOR, t_clock=p * g.duration_s)
        at.append([GL._bone_world_pos(rig, r[q + "_skin"], r[q + "_foot"], r[q + "_facing"], b)
                   for rig, q in ((A, "atk"), (V, "vic")) for b in ("Hips", "Spine2", "Head")])
    out = []
    for k in (0, 1):
        X = np.array(P[k])
        v = np.linalg.norm(np.diff(X, axis=0), axis=2)
        glide = 0.0
        on_mat = np.array([x[k] for x in G])[1:]
        for f in (5, 6):
            low = X[1:, f, 2] < X[:, f, 2].min() + 1.2
            glide += float(np.linalg.norm(np.diff(X[:, f, :2], axis=0), axis=1)[on_mat & low].sum())
        out.append((glide, float((v.max(1) < 0.05).mean()), float(np.linalg.norm(np.diff(X, 2, axis=0), axis=2).max()),
                    longest_hold(X, n, g.duration_s * g.end_p)))
    return gid, pair, on, out, np.array(at), ms


def main() -> int:
    from render3d import grapple_library as GL
    jobs = [(gid, pr, on) for gid in GL.GRAPPLE_LIBRARY for pr in PAIRS for on in (False, True)]
    with ProcessPoolExecutor(5) as ex:
        R = list(ex.map(play, jobs, chunksize=4))
        F = list(ex.map(beats, list(GL.GRAPPLE_LIBRARY)))
    off, on = ([r for r in R if r[2] is w] for w in (False, True))
    bad = []

    def check(ok, what):
        print(("  PASS " if ok else "  FAIL ") + what)
        if not ok:
            bad.append(what)
    for k, who in enumerate(("thrower", "thrown man")):
        g0, g1 = (np.mean([r[3][k][0] for r in x]) for x in (off, on))
        check(g1 < 0.65 * g0, f"boots, {who}: they glide {g1:.1f} in a move (off: {g0:.1f}; < 65 %)")
        s0, s1 = (np.mean([r[3][k][1] for r in x]) for x in (off, on))
        check(s1 < 0.7 * s0, f"still, {who}: {100 * s1:.0f} % of the frames (off: {100 * s0:.0f} %; < 70 % of that)")
        j0, j1 = (np.percentile([r[3][k][2] for r in x], 95) for x in (off, on))
        check(j1 < 1.2 * j0 + 0.5, f"smooth, {who}: worst jolts {j1:.1f} in/frame2, p95 of the moves (off: {j0:.1f})")
    d = [(float(np.linalg.norm(a[4] - b[4], axis=2).max()), a[0]) for a, b in zip(on, off) if len(a[4])]
    check(max(d)[0] < 2.0, f"keys: at the landings nobody is more than {max(d)[0]:.1f} in from the move's own pose ({max(d)[1]}; < 2)")
    h = max((r[3][k][3], r[0], who) for r in on for k, who in enumerate(("thrower", "thrown man"))
            if (r[0], k) != ("perfect_plex", 0))              # his bridge is a pin: it is meant to hold
    check(h[0] <= 0.45, f"statues: the longest anyone holds still is {h[0]:.2f} s ({h[1]}, {h[2]}; <= 0.45, it was 1.80)")
    c0, c1 = (np.median(np.concatenate([r[5][1:] for r in x])) for x in (off, on))
    check(c1 < c0 + 0.9, f"cost: {c1:.2f} ms a frame (off: {c0:.2f}; < +0.9)")
    f0, f1 = (np.median([r[5][0] for r in x]) for x in (off, on))
    check(f1 < f0 + 8.0, f"cost: {f1:.1f} ms for a move's first frame (off: {f0:.1f}; < +8)")
    f = max(F, key=lambda x: x[1])
    check(f[1] <= 0.256, f"beats: no move waits over {f[1]:.3f} s for a new pose ({f[0]}; about 0.25, it was 0.79)")
    f = max(F, key=lambda x: x[2])
    check(f[2] < 1e-6, f"beats: the moves' own keys are where they were ({f[2]:.1e})")
    f = max(F, key=lambda x: x[4] - max(x[3], 9.0))
    check(f[4] <= max(f[3], 9.0) + 2.5, f"beats: the worst added jolt is {f[0]}'s: {f[3]:.1f} -> {f[4]:.1f} in/frame2 (< +2.5)")
    print(f"WRC38 MOVES GATE: {'ALL CHECKS PASSED' if not bad else f'{len(bad)} FAILURE(S)'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
