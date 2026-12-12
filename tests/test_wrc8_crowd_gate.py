"""WRC8.3 gate: a lit crowd that reacts to the match.

  pops fire       in four CPU singles a big impact (a slam, a dive, a finisher; not a strike) pops
                  the crowd (feel.crowd_pop): 2-30 a match, each settled inside 2.6 s
  excitement      crowd excitement climbs on big moments: its peak beats its quiet (10th
                  percentile) level by >= 0.3
  pop is local    the same frame drawn with a pop on one side of the ring changes more crowd pixels
                  on that side of the picture than on the other (that section stands)
  lit stands      excitement brings the follow-spots: >= 1 % of the crowd's pixels lit brighter at
                  excitement 1.0 than at 0.3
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


def match_reactions():
    import play3d
    from render3d import feel
    pops, settle_ok, rises = [], True, []
    for seed in range(4):
        sim, sfx = play3d.make_match("hogan", "bret", 600 + seed, headless=True, mode="singles", cpu_only=True)
        for w in sim.wrestlers:
            w.control = "CPU"
        n, last, started, ex = 0, 0.0, None, []
        t = 0
        while t < 60 * 60 * 5 and not sim.match.is_victory:
            sim.step_fixed_tick(sim.clock.tick + 1, (0, 0, False), (0, 0, False), sfx)
            sim.clock.tick += 1
            t += 1
            feel.update(sim)
            k = feel.crowd_pop()[0]
            if k > last + 0.05:
                n += 1
                started = t
            if started is not None and k == 0.0:
                settle_ok = settle_ok and (t - started) <= 60 * 2.6
                started = None
            last = k
            ex.append(feel.crowd_excite())
        pops.append(n)
        ex.sort()
        rises.append(ex[-1] - ex[len(ex) // 10])
    return pops, settle_ok, rises


def render_checks():
    import numpy as np
    import play3d
    import occlusion_audit as OA
    from render3d.camera import CameraDirector
    from render3d import sim_bridge as SB
    r, ctx = OA.make_renderer((640, 360))
    sim, sfx = play3d.make_match("hogan", "bret", 600, headless=True, mode="singles", cpu_only=True)
    director = CameraDirector(aspect=16 / 9)
    director.snap(SB.focus_points(sim))
    for _ in range(120):
        sim.step_fixed_tick(sim.clock.tick + 1, (0, 0, False), (0, 0, False), sfx)
        sim.clock.tick += 1
        cam = director.update(play3d.DT, SB.focus_points(sim))
    cage, props = SB.scene_props(sim)
    acts, spr = SB.scene(sim, cam)
    live = SB.take_live()

    def frame(excite, pop, crowd=True):
        r.excite, r.pop = excite, pop
        keep = r._crowd
        if not crowd:
            r._crowd = None
        r.render(cam, acts, cage=cage, props=props, sprites=spr, live=live)
        r._crowd = keep
        return np.frombuffer(r.read_pixels(), dtype=np.uint8).reshape(360, 640, 3).astype(np.int16)[::-1]

    base = frame(0.3, (0.0, 0.0, 0.0))
    no_crowd = frame(0.3, (0.0, 0.0, 0.0), crowd=False)
    mask = np.abs(base - no_crowd).sum(axis=2) > 30
    # a pop beside the ring on the picture's left (camera's -x side) and one on its right
    from render3d import ring_spec as RS
    pa, pb = (-260.0, 0.0), (260.0, 0.0)
    xa = SB.project(cam, (640, 360), pa[0], pa[1], RS.MAT_H)[0]
    xb = SB.project(cam, (640, 360), pb[0], pb[1], RS.MAT_H)[0]
    if xa > xb:
        pa, pb = pb, pa                     # pa lands on the picture's left
    left = frame(0.3, (1.0, pa[0], pa[1]))
    right = frame(0.3, (1.0, pb[0], pb[1]))
    h = mask.shape[1] // 2

    def changed(img, side):                 # share of that half's crowd that changed, in 0.1 %
        d = (np.abs(img - base).sum(axis=2) > 40) & mask
        sl = slice(None, h) if side == "L" else slice(h, None)
        return int(1000 * d[:, sl].sum() / max(1, mask[:, sl].sum()))
    loud = frame(1.0, (0.0, 0.0, 0.0))
    lum = lambda img: float((((img - base).sum(axis=2) > 60) & mask).mean() / max(1e-9, mask.mean()))
    return {
        "crowd_px": int(mask.sum()),
        "left": (changed(left, "L"), changed(left, "R")),
        "right": (changed(right, "R"), changed(right, "L")),
        "lum_quiet": 0.0, "lum_loud": lum(loud),
    }


def main() -> int:
    import match_harness
    match_harness.setup()
    pops, settle_ok, rises = match_reactions()
    print(f"    pops a match {pops}, excitement rise {[round(x, 2) for x in rises]}")
    check(2.0 <= sum(pops) / len(pops) <= 30.0, f"big moments pop the crowd: {sum(pops) / len(pops):.1f} a match (2-30)")
    check(settle_ok, "every pop settles inside 2.6 s")
    check(min(rises) >= 0.3, f"excitement climbs on big moments: smallest rise {min(rises):.2f} (>= 0.3)")
    rc = render_checks()
    print(f"    crowd pixels {rc['crowd_px']}, pop left changes L/R {rc['left']}, pop right R/L {rc['right']}, "
          f"spot-lit at full excitement {rc['lum_loud'] * 100:.1f} % of the crowd")
    check(rc["crowd_px"] > 5000, f"the crowd is on screen ({rc['crowd_px']} px)")
    check(rc["left"][0] > rc["left"][1] and rc["right"][0] > rc["right"][1] and min(rc["left"][0], rc["right"][0]) > 20,
          f"a pop stands up its own side (permille of each half's crowd): left pop {rc['left'][0]} vs {rc['left'][1]}, right pop {rc['right'][0]} vs {rc['right'][1]}")
    check(rc["lum_loud"] >= 0.01, f"excitement brings the follow-spots: {rc['lum_loud'] * 100:.1f} % of the crowd lit brighter (>= 1 %)")
    print(f"\nWRC8.3 CROWD GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
