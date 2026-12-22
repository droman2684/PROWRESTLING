"""3D Overhaul Phase 2 Gate: ring, arena, crowd and broadcast camera (METHODICAL_GRAPPLE_3D_PLAN.md).

Verifies headlessly:
  1. Blender arena export + painted textures are present and carry mat / apron / banner texture ids.
  2. Crowd atlas + layout metadata exist; ~1,000+ seated fans sit behind the barricade facing the ring.
  3. Ropes: a press deflects the nearest side outward, a kick oscillates, and both settle back to rest.
  4. Camera director: frames the ring while the action is inside, follows it to the floor and widens
     the shot outside, and eases without overshooting.
  5. A full broadcast frame renders with crowd and textured mat inside the 60 fps budget.
"""
from __future__ import annotations

import math
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def main() -> int:
    import moderngl
    import pygame

    from render3d import camera as C
    from render3d import crowd
    from render3d import ring_spec as RS
    from render3d.renderer import MODELS_DIR, Actor, Look, WrestlingRenderer
    from render3d.ropes import Ropes
    from render3d import poses

    print("[1/5] Arena assets")
    npz = MODELS_DIR / "arena_classic.npz"
    check(npz.exists(), "arena_classic.npz exists")
    d = np.load(npz)
    tex = set(np.unique(d["tex"]).astype(int).tolist())
    check({RS.TEX_MAT, RS.TEX_APRON, RS.TEX_BANNER} <= tex, f"mat/apron/banner texture ids present {sorted(tex)}")
    check(5_000 < len(d["pos"]) // 3 < 200_000, f"arena triangle count {len(d['pos']) // 3:,}")
    for name in ("tex_mat.png", "tex_apron.png", "tex_banner.png"):
        check((MODELS_DIR / name).exists(), f"{name} exists")
    mat_pts = d["pos"][d["tex"] == RS.TEX_MAT]
    check(abs(float(mat_pts[:, 2].max()) - RS.MAT_H) < 0.5, "mat surface at MAT_H")

    print("[2/5] Crowd")
    meta = crowd.load_meta(MODELS_DIR)
    check(meta is not None and (MODELS_DIR / crowd.ATLAS_PNG).exists(), "crowd atlas + json exist")
    inst = crowd.instances(n_variants=meta["variants"])
    check(len(inst) > 1000, f"{len(inst)} fans seated")
    dist = np.maximum(np.abs(inst[:, 0]), np.abs(inst[:, 1]))
    check(bool((dist > RS.BARRICADE_DIST).all()), "every fan is behind the barricade")
    to_c = np.stack((-inst[:, 0], -inst[:, 1]), axis=1)
    to_c /= np.linalg.norm(to_c, axis=1, keepdims=True)
    face = np.stack((np.cos(inst[:, 3]), np.sin(inst[:, 3])), axis=1)
    check(float((face * to_c).sum(axis=1).min()) > 0.3, "every fan faces the ring")
    check(meta["variants"] * meta["poses"] * meta["cell_px"][1] == pygame.image.load(
        str(MODELS_DIR / crowd.ATLAS_PNG)).get_height(), "atlas height matches layout")

    print("[3/5] Ropes")
    ropes = Ropes()
    side, along, dist0 = ropes.side_of(0.0, -RS.RING_HALF + 5.0)
    check(side == 0 and abs(along - 0.5) < 0.01 and abs(dist0 - 5.0) < 1e-6, "side_of finds the near side")
    ropes.press(0.0, -RS.RING_HALF + 5.0, depth=10.0, z=34.0)
    mid = ropes.strand_points(0, 1)[len(ropes._t) // 2]
    check(mid[1] < -RS.RING_HALF - 8.0, f"press pushes the middle strand outward (y={mid[1]:.1f})")
    check(ropes.disp[2].max() == 0.0, "the far side is untouched")
    ropes.kick(0.0, -RS.RING_HALF + 5.0, 140.0)
    peak = 0.0
    for _ in range(int(3.0 * 60)):
        ropes.update(1 / 60)
        peak = max(peak, float(np.abs(ropes.disp).max()))
    check(peak > 2.0, f"kick oscillates (peak {peak:.1f} in)")
    check(ropes.energy() < 0.05, f"ropes settle within 3 s (energy {ropes.energy():.4f})")

    print("[4/5] Camera director")
    di = C.CameraDirector(aspect=16 / 9)
    inside = [(30.0, 20.0, RS.MAT_H), (-30.0, -10.0, RS.MAT_H)]
    gx, gy, gh, _gz = di.goal(inside)
    check(abs(gx) < 30.0 and abs(gy) < 20.0, f"in-ring target stays near centre ({gx:.0f},{gy:.0f})")
    check(C.MIN_HALF_H <= gh <= C.MAX_HALF_H, f"in-ring zoom within limits ({gh:.0f})")
    outside = [(RS.APRON_HALF + 30.0, 0.0, 0.0), (RS.APRON_HALF + 10.0, 40.0, 0.0)]
    ox, oy, oh, oz = di.goal(outside)
    check(ox > RS.APRON_HALF - 10.0, f"floor action: target follows outside ({ox:.0f})")
    check(oh > gh + 10.0, f"floor action widens the shot ({oh:.0f} > {gh:.0f})")
    check(oz < RS.MAT_H, f"floor action: camera aims down at floor height ({oz:.0f} in)")
    di.snap(inside)
    xs = []
    for _ in range(240):
        cam = di.update(1 / 60, outside)
        xs.append(cam.target[0])
    check(abs(xs[-1] - ox) < 3.0, f"camera arrives at the floor target ({xs[-1]:.0f} ~ {ox:.0f})")
    check(max(xs) <= ox + 1.0, "no overshoot past the goal")
    check(max(abs(b - a) for a, b in zip(xs, xs[1:])) < 12.0, "smooth pan (no jumps > 12 in/frame)")

    print("[5/5] Broadcast frame")
    ctx = moderngl.create_standalone_context(require=330)
    pygame.init()
    size = (1280, 720)
    r = WrestlingRenderer(ctx, size=size)
    check(r.crowd_count == len(inst), "renderer instanced the crowd")
    acts = [Actor(Look(build="heavy"), poses.stance(), 30.0, 0.0, 0.0, math.pi),
            Actor(Look(build="cruiser"), poses.stance(), -30.0, 0.0, 0.0, 0.0)]
    di = C.CameraDirector(aspect=16 / 9)
    cam = di.snap([(a.x, a.y, RS.MAT_H) for a in acts])
    r.render(cam, acts)
    img = np.frombuffer(r.read_pixels(), dtype=np.uint8).reshape(size[1], size[0], 3)[::-1]
    top = img[:90]
    check(float(top.std()) > 25.0, f"crowd visible across the top of frame (std {top.std():.1f})")
    # the canvas is a pale blue (about 171, 192, 203): bluish and bright
    blueish = (((img[..., 2].astype(int) - img[..., 0].astype(int)) > 12) & (img[..., 2] > 170)).mean()
    check(blueish > 0.12, f"blue mat fills the shot ({blueish:.0%})")
    times = []
    for _ in range(90):
        r.update(1 / 60)
        t0 = time.perf_counter()
        r.render(cam, acts)
        ctx.finish()
        times.append(time.perf_counter() - t0)
    avg = sum(times[15:]) / len(times[15:]) * 1000.0
    check(avg < 16.7, f"720p broadcast frame avg {avg:.2f} ms < 16.7 ms")

    print()
    if FAILS:
        print(f"PHASE 2 3D GATE: {len(FAILS)} FAILURE(S)")
        return 1
    print("PHASE 2 3D GATE: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
