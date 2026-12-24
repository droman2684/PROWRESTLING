"""WRC43 gate: real ring corners and ropes, and the wrestlers' own surface detail.

  corners   the arena's old posts and pads are gone; the new ones stand in their place, in every promotion's colours,
            and leave the ropes' play lines alone
  ropes     drawn round the simulated strands, at rest and pressed; every triangle says how far along the rope it is
  detail    every active wrestler with a source model has a map that fits; it reaches the GPU with his colours
  picture   the detail is seen: a wrestler drawn with his map differs from the same man without it
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]
import numpy as np

BAD = []
NO_SOURCE = {"anvil", "irs", "referee"}      # their models did not come with the maps


def check(ok, what):
    print(("  PASS " if ok else "  FAIL ") + what)
    if not ok:
        BAD.append(what)


def corners():
    from render3d import arena, ring_hardware as RH, ring_spec as RS
    from render3d.ring_themes import RING_THEMES
    d = np.load(ROOT / "assets" / "models3d" / "arena_classic.npz")
    old = tuple(d[k] for k in ("pos", "norm", "col", "uv", "tex"))
    new = RH.strip_old_corners(*old)
    cut = (len(old[0]) - len(new[0])) // 3
    a = np.abs(new[0].reshape(-1, 3, 3))
    left = ((a[..., :2] > 112) & (a[..., :2] < 128)).all(axis=(1, 2)) & (a[..., 2].max(1) > RS.MAT_H + 1)
    check(cut > 3000 and not left.any(), f"corners: {cut} old triangles taken out, {int(left.sum())} left")
    looks = set()
    for t in RING_THEMES:
        pos, nrm, col, uv, tex = RH.corners(t)
        looks.add(col.tobytes())
        ok = (np.isfinite(pos).all() and np.abs(np.linalg.norm(nrm, axis=1) - 1).max() < 1e-3
              and set(np.unique(tex)) == {6.0, 7.0, 8.0} and pos[:, 2].max() < RS.MAT_H + RS.POST_H + 4)
        pads = pos[(tex == 6.0) & (uv[:, 1] < 50)]
        ok = ok and np.abs(pads[:, :2]).min() > 105 and len(pos) < 60000
        if not ok:
            check(False, f"corners: {t['id']}")
    check(len(looks) == len(RING_THEMES), f"corners: {len(looks)} promotions, each in its own colours")
    assert arena.build_ring_hardware().arrays()[0].size


def ropes():
    from render3d.ropes import DRAW_R, SLEEVE_R, Ropes
    r = Ropes()
    worst = 0.0
    for pressed in (False, True):
        if pressed:
            r.press(0.0, -120.0, 14.0)
        pos, nrm, col, uv, mat = r.triangles(colors=((1, 0, 0), (0, 1, 0), (0, 0, 1)))
        n = len(pos) // 12
        for side in range(4):
            for k in range(3):
                s = slice((side * 3 + k) * n, (side * 3 + k + 1) * n)
                line = r.strand_points(side, k)
                at = uv[s, 0] / 240.0
                mid = np.stack([np.interp(at, r._t, line[:, i]) for i in range(3)], 1)
                rad = np.linalg.norm(pos[s] - mid, axis=1)
                worst = max(worst, float(np.maximum(DRAW_R - rad, rad - SLEEVE_R).max()))
                assert col[s][:, k].min() == 1.0
    check(worst < 0.02, f"ropes: drawn on the simulated strands (off by {worst:.4f} in at most)")
    check(uv[:, 0].min() == 0 and abs(uv[:, 0].max() - 240) < 1e-3 and set(np.unique(mat)) == {5.0},
          "ropes: marked from one corner to the other")


def detail():
    import pygame
    from render3d import live_rig as LR
    names = sorted(p.name[:-9] for p in LR.LIVE_DIR.glob("*_tex0.png"))
    missing = [n for n in names if LR.surf_path(n) is None]
    check(set(missing) <= NO_SOURCE, f"detail: {len(names) - len(missing)} wrestlers have maps (none: {missing})")
    odd = []
    for n in set(names) - set(missing):
        s = pygame.image.load(str(LR.surf_path(n)))
        a = pygame.surfarray.array3d(s)[::16, ::16].astype(float)
        if s.get_size() != (2048, 2048) or abs(np.median(a[..., :2]) - 128) > 4 or a[..., 2].std() < 3:
            odd.append(n)
    check(not odd, f"detail: maps are upright normals and varied roughness (odd: {odd})")


def picture():
    import match_harness
    import moderngl
    import play3d
    import pygame
    from render3d import live_rig as LR
    from render3d import sim_bridge as SB
    from render3d.renderer import Camera, WrestlingRenderer
    match_harness.setup()
    pygame.init()
    ctx = moderngl.create_standalone_context(require=330)
    r = WrestlingRenderer(ctx, size=(480, 480))
    sim, sfx = play3d.make_match("hogan", "bret", 7, headless=True, mode="singles")
    for _ in range(20):
        sim.step_fixed_tick(sim.clock.tick + 1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        sim.clock.tick += 1
    SB.scene(sim, Camera())
    man = next(x for x in SB.take_live() if x["legend"] == "hogan")
    x, y, z = man["foot"]
    cam = Camera((x, y, z + 55), float(np.degrees(man["facing"])), 8, 24, tv=1.0)

    def shot():
        r.render(cam, [], live=[man])
        return np.frombuffer(r.read_pixels(), np.uint8).astype(float)
    LR.prefetch_textures(["hogan"]).join()
    for n in range(80):                                            # as in an entrance: a little each frame
        r._live and r._live.load_ahead() if getattr(r, "_live", None) else shot()
    with_map = shot()
    dr = r._live
    key = next(k for k in dr.models if k[0] == "hogan")
    check(dr.models[key][8] is not None and not dr.tex_ahead, "detail: on the GPU with his colours, nothing left behind")
    dr.models[key] = dr.models[key][:8] + (None,)
    d = np.abs(shot() - with_map)
    check(d.mean() > 0.8, f"picture: the detail changes his picture by {d.mean():.2f} levels on average")


def main() -> int:
    corners()
    ropes()
    detail()
    picture()
    print(f"\nWRC43 GATE: {'ALL CHECKS PASSED' if not BAD else f'{len(BAD)} FAILURE(S)'}")
    return 1 if BAD else 0


if __name__ == "__main__":
    sys.exit(main())
