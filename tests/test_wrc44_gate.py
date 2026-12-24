"""WRC44: hands that close finger by finger, and a crowd of real people.

    .venv\\Scripts\\python tests\\test_wrc44_gate.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]

import numpy as np  # noqa: E402

from render3d import hands  # noqa: E402
from render3d.live_rig import LIVE_DIR, LiveRig  # noqa: E402

POS, NRM, HALF, FCH, FIST, N_FIST = slice(0, 3), slice(3, 6), slice(19, 22), 22, slice(24, 27), slice(30, 33)


def test_every_hand_closes() -> None:
    names = [p.stem for p in sorted(LIVE_DIR.glob("*.npz"))]
    assert len(names) >= 36

    def one(name):
        rig = LiveRig(name)
        v, idx = rig.drawn_mesh()
        assert np.isfinite(v).all() and v.shape[1] == hands.ROW and idx.max() < len(v), name
        tris = len(idx) // 3
        assert len(rig.pos) // 3 < tris < 34_000, (name, tris)
        still = v[:, FCH] < 0.5
        assert not v[still][:, HALF].any() and not v[still][:, FIST].any(), name       # only hands move
        t = v[idx]                                                # a triangle at a time, as the finder wants it
        p = t[:, POS].astype(float)
        out_n = hands.welded_normals(p, hands.weld(p))
        out_n *= np.where((out_n * t[:, NRM]).sum(1) < 0.0, -1.0, 1.0)[:, None]
        got = []
        for ch, pre in ((1.0, "Left"), (2.0, "Right")):
            share = np.where(t[:, 8:12] == rig.idx[pre + "Hand"], t[:, 12:16], 0.0).sum(1)
            h = hands.Hand(rig, pre, p, share, out_n)
            assert h.ok and len(h.fingers) == 4 and h.thumb is not None, (name, pre)
            m = v[:, FCH] == ch
            q = (v[m][:, POS] - h.wrist) @ h.B
            tips = q[:, 0] > 0.86 * h.L
            half, fist = q + v[m][:, HALF] @ h.B, q + v[m][:, FIST] @ h.B
            # the fingertips come back over the palm, by way of the front of the hand, not through it
            assert fist[tips, 0].mean() < 0.66 * h.L < q[tips, 0].mean(), (name, pre, fist[tips, 0].mean() / h.L)
            assert half[tips, 2].mean() > q[tips, 2].mean() - 0.05 * h.L, (name, pre)
            assert np.percentile(fist[:, 0], 99) < 0.80 * h.L, (name, pre)
            n = np.linalg.norm(v[m][:, N_FIST], axis=1)
            assert abs(np.median(n) - 1.0) < 0.02, (name, pre)
            got.append(np.percentile(fist[:, 0], 99) / h.L)
        return got

    with ThreadPoolExecutor(3) as ex:
        reach = [x for r in ex.map(one, names) for x in r]
    print(f"[PASS] hands: {len(names)} men, four fingers and a thumb each; a fist is {np.mean(reach):.2f} of the open hand's length")


def test_nothing_measured_has_changed() -> None:
    """The game measures men on LiveRig.pos; the rounder hands are for drawing only."""
    rig = LiveRig("hogan")
    with np.load(LIVE_DIR / "hogan.npz") as d:
        assert len(rig.pos) == len(d["pos"])
    with tempfile.TemporaryDirectory() as t:                     # worked out afresh, then from the cache: the same
        a = hands.drawn(rig, Path(t), "hogan")
        assert len(list(Path(t).glob("*_derived_hands.npz"))) == 1 and not list(Path(t).glob("*.tmp*"))
        b = hands.drawn(rig, Path(t), "hogan")
    c = rig.drawn_mesh()
    assert all(np.array_equal(x, y) and np.array_equal(x, z) for x, y, z in zip(a, b, c)), "stale hands in the cache: run tools/bake_hands.py"
    print("[PASS] the measured body is untouched; the cache holds the same hands")


def test_crowd() -> None:
    import pygame

    from render3d import crowd
    from render3d.renderer import MODELS_DIR
    meta = crowd.load_meta(MODELS_DIR)
    pygame.init()
    atlas = pygame.image.load(str(MODELS_DIR / crowd.ATLAS_PNG))
    mask = pygame.image.load(str(MODELS_DIR / crowd.MASK_PNG))
    cw, ch = meta["cell_px"]
    assert atlas.get_size() == (meta["columns"] * cw, meta["rows"] * ch) and mask.get_width() * 2 == atlas.get_width()
    assert meta["variants"] == len(crowd.FANS) >= 12 and meta["poses"] == len(crowd.FAN_POSES) >= 6
    al = pygame.surfarray.array_alpha(atlas).swapaxes(0, 1)
    per = meta["poses_across"]
    for v in range(meta["variants"]):                            # nobody missing, nobody cut off by his cell
        for p in range(meta["poses"]):
            for k in range(meta["yaws"]):
                y, x = (v * (meta["rows"] // meta["variants"]) + p // per) * ch, ((p % per) * meta["yaws"] + k) * cw
                c = al[y:y + ch, x:x + cw] > 128
                assert 0.08 < c.mean() < 0.55, (v, p, k, c.mean())
                assert c[0].sum() == 0 and c[:, 0].sum() < 12 and c[:, -1].sum() < 12, (v, p, k)
    inst = crowd.instances()
    fits = crowd.outfits(inst)
    assert len(fits) == len(inst) and np.isfinite(fits).all() and np.array_equal(fits, crowd.outfits(inst))
    twins = len(inst) - len(np.unique(np.round(np.hstack((inst[:, 4:5], fits)), 3), axis=0))
    assert twins < 3, twins
    signs = crowd.sign_instances()
    assert len(np.unique(signs[:, 3])) == len(crowd.SIGNS) and signs[:, 3].max() < len(crowd.SIGNS)
    print(f"[PASS] crowd: {len(inst)} fans, {meta['variants']} people x {meta['poses']} poses, {twins} twins, {len(signs)} signs")


def test_picture() -> None:
    """The stands show faces and colour, and move."""
    import moderngl
    import pygame

    from render3d.renderer import Camera, WrestlingRenderer
    pygame.init()
    r = WrestlingRenderer(moderngl.create_standalone_context(require=330), size=(960, 540))
    cam = Camera(target=(0.0, 330.0, 100.0), azimuth_deg=-90.0, elevation_deg=18.0, half_height=60.0)
    shots = []
    for t in (0.0, 0.31, 0.9):
        r.time, r.excite = t, 0.6
        r.render(cam, [])
        shots.append(np.frombuffer(r.read_pixels(), np.uint8).reshape(540, 960, 3).astype(float))
    lum = shots[0].mean(2)
    assert lum.std() > 30.0 and 40.0 < lum.mean() < 150.0, (lum.std(), lum.mean())
    moved = [float((np.abs(a - shots[0]).max(2) > 20).mean()) for a in shots[1:]]
    assert min(moved) > 0.02, moved
    print(f"[PASS] picture: light {lum.mean():.0f}, spread {lum.std():.0f}, moving {moved[0]:.0%} / {moved[1]:.0%}")


if __name__ == "__main__":
    test_every_hand_closes()
    test_nothing_measured_has_changed()
    test_crowd()
    test_picture()
    print("ALL WRC44 CHECKS PASSED")
