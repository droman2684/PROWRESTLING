"""WRC42 gate: the referee stops without a jolt, and nothing is left to load while the men walk out.

  stops     in two CPU matches no boot of his jumps as he pulls up (it did, by 12 in/frame2, with his legs crossed)
  disk      the save folder is probed once, not several times a frame
  walk      the old cycle measurement (45 ms on a man's first step) is not made
  texture   sent to the GPU a little each frame, and the same in every size as in one piece
"""
from __future__ import annotations

import os
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import test_wrc38_gate as G
from test_wrc35_gate import SB, play3d

BAD = []


def check(ok, what):
    print(("  PASS " if ok else "  FAIL ") + what)
    if not ok:
        BAD.append(what)


def stops(job):
    """One CPU match, 65 s: (stops, worst boot jolt in the half second after each)."""
    a, b, seed = job
    sim, sfx = play3d.make_match(a, b, seed, headless=True, mode="singles", cpu_only=True)
    for w in sim.wrestlers:
        w.control = "CPU"
    prev = vel = was = None
    since, n, worst = 99, 0, 0.0
    for _ in range(3900):
        G.tick(sim, sfx)
        P, body = G.draw(sim)
        if body.state == "ref:stand" and was in ("walk", "run"):
            since, n = 0, n + 1
        was = body.state
        if prev is not None:
            v = P[4:6] - prev[4:6]
            if vel is not None and was == "ref:stand" and since < 30:
                worst = max(worst, float(np.linalg.norm(v - vel, axis=1).max()))
            vel = v
        prev, since = P, since + 1
    return n, worst


def disk():
    import app_paths as A
    with tempfile.TemporaryDirectory() as d:
        real, wrote = A.os.remove, []
        A.os.remove = lambda p: (wrote.append(p), real(p))[1]
        old = os.environ.get("FPSPW_USER_DIR")
        os.environ["FPSPW_USER_DIR"] = d
        try:
            same = {A.get_user_data_dir() for _ in range(50)}
        finally:
            A.os.remove = real
            if old is None:
                os.environ.pop("FPSPW_USER_DIR")
            else:
                os.environ["FPSPW_USER_DIR"] = old
        check(len(wrote) == 1 and same == {os.path.abspath(d)}, f"disk: 50 look-ups write {len(wrote)} probe file (1)")
    check(not A._dir_is_writable(os.path.join(__file__, "x")), "disk: a place that can't be written is still refused")


def textures():
    import moderngl
    from render3d import footwork as FW, live_rig as LR
    ctx = moderngl.create_standalone_context(require=330)
    D = LR.LiveDrawer(ctx)
    key, val = LR._decode_texture("hogan")                         # WRC43: his colours, and his surface detail
    whole = [ctx.texture(val[i], 4, val[i + 1]) for i in (0, 2)]
    for t in whole:
        t.build_mipmaps()
    frames = 0
    while key not in D.models and frames < 100:
        D.load_ahead()
        frames += 1
    check(5 < frames < 60, f"texture: his body is ready after {frames} frames of a little each (6-59)")
    got = (D.models[key][2], D.models[key][8])
    check(all(w.read(level=i) == t.read(level=i) for w, t in zip(whole, got) for i in (0, 1, 4)), "texture: the same as in one piece, small copies too")
    check(not LR._TEX_READY and not D.tex_ahead, "texture: nothing is kept twice")
    rig = LR.get_live_rig("hogan")
    FW.cycles(rig)
    check("_cycle_in" not in rig.__dict__, "walk: the old cycle is not measured")


def main() -> int:
    with ProcessPoolExecutor(3) as ex:
        R = [ex.submit(stops, j) for j in (("hogan", "bret", 501), ("vader", "bret", 7), ("hogan", "undertaker", 300))]
        disk()
        textures()
        R = [x.result() for x in R]
    n, worst = sum(x[0] for x in R), max(x[1] for x in R)
    check(n >= 10 and worst < 8.0, f"stops: {n} of them, the worst jolt of a boot {worst:.1f} in/frame2 (< 8; it was 12.1)")
    print(f"WRC42 GATE: {'ALL CHECKS PASSED' if not BAD else f'{len(BAD)} FAILURE(S)'}")
    return 1 if BAD else 0


if __name__ == "__main__":
    sys.exit(main())
