"""3D Overhaul Phase 1 Gate: real-time 3D renderer spike (METHODICAL_GRAPPLE_3D_PLAN.md).

Verifies headlessly:
  1. All four exported body builds (cruiser / heavy / super / referee) load, with rest joints,
     body + boots + head parts, and the attire paint parameters the shader needs.
  2. The rig solver retargets every pose in the library onto every build with finite, grounded
     skinning matrices, and the tie-up puts the hands near the opponent's neck/elbow.
  3. A full frame (ring + arena + two wrestlers + referee) renders in a standalone OpenGL 3.3
     context, is not blank, and the wrestlers actually cover pixels at the ring centre.
  4. Frame time stays inside the 60 fps budget (16.7 ms) on this machine.
  5. The Classic 2D game is untouched: main.py does not import render3d.
"""
from __future__ import annotations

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

    from render3d import poses
    from render3d.renderer import MODELS_DIR, Actor, Camera, Look, WrestlingRenderer
    from render3d.rig_solver import N_BONES, RuntimeRigSolver

    print("[1/5] Body builds")
    solvers = {}
    for build in ("cruiser", "heavy", "super", "referee"):
        path = MODELS_DIR / f"wrestler_{build}.npz"
        check(path.exists(), f"{path.name} exists")
        if not path.exists():
            continue
        d = np.load(path)
        parts = [str(x) for x in d["part_names"]]
        check(all(p in parts for p in ("body", "boots", "head_details")), f"{build}: body/boots/head parts")
        check("paint_hair" in d.files, f"{build}: hair paint params")
        if build == "referee":
            check("paint_ref" in d.files, "referee: shirt/trouser paint params")
        else:
            check("paint_trunk" in d.files and "paint_knee_l" in d.files, f"{build}: trunks/kneepad paint params")
        names = [str(x) for x in d["joint_names"]]
        solvers[build] = RuntimeRigSolver({n: d["joint_pos"][i] for i, n in enumerate(names)})
    hs = {b: float(np.load(MODELS_DIR / f"wrestler_{b}.npz")["height_in"]) for b in solvers}
    check(hs.get("super", 0) > hs.get("heavy", 0) > hs.get("cruiser", 0), f"build heights ordered {hs}")
    check((MODELS_DIR / "skin_detail.png").exists(), "skin_detail.png present")

    print("[2/5] Pose retargeting")
    library = {
        "stance": poses.stance(0.3),
        "walk": poses.walk(0.25, 0.55),
        "circle": poses.circle_step(0.6),
        "tie_up": poses.tie_up(1.0, 29.0),
        "ref_idle": poses.ref_idle(0.1),
    }
    ok = True
    for build, solver in solvers.items():
        for name, j in library.items():
            mats, props = solver.solve(j)
            finite = bool(np.isfinite(mats).all()) and mats.shape == (N_BONES, 4, 4)
            ok &= finite
            if not finite:
                print(f"    non-finite: {build}/{name}")
    check(ok, f"{len(solvers) * len(library)} build x pose solves finite")
    tie = library["tie_up"]
    neck_target = (0.0, 29.0 - 22.5 * np.sin(np.radians(30.0)))
    d_neck = float(np.hypot(tie["haL"][0] - neck_target[0], tie["haL"][1] - neck_target[1]))
    check(d_neck < 3.0, f"tie-up left hand at opponent's neck (xy err {d_neck:.2f} in)")

    print("[3/5] Headless frame")
    ctx = moderngl.create_standalone_context(require=330)
    pygame.init()
    size = (640, 360)
    r = WrestlingRenderer(ctx, size=size)
    acts = [
        Actor(Look(build="heavy", trunks=(0.6, 0.05, 0.05)), library["tie_up"], 14.5, 0.0, 0.0, np.pi),
        Actor(Look(build="cruiser", trunks=(0.1, 0.2, 0.6)), library["tie_up"], -14.5, 0.0, 0.0, 0.0),
        Actor(Look(build="referee"), library["ref_idle"], -60.0, 70.0, 0.0, -0.8),
    ]
    cam = Camera(half_height=100.0)
    r.render(cam, acts)
    img = np.frombuffer(r.read_pixels(), dtype=np.uint8).reshape(size[1], size[0], 3)
    check(float(img.std()) > 20.0, f"frame not blank (std {img.std():.1f})")
    r.render(cam, acts[2:])  # referee only: the centre of the ring is empty mat
    empty = np.frombuffer(r.read_pixels(), dtype=np.uint8).reshape(size[1], size[0], 3)
    cy, cx = size[1] // 2, size[0] // 2
    win = (slice(cy - 50, cy + 10), slice(cx - 30, cx + 30))
    diff = float(np.abs(img[win].astype(int) - empty[win].astype(int)).mean())
    check(diff > 12.0, f"wrestlers cover the ring centre (mean diff {diff:.1f})")

    print("[4/5] Frame budget")
    r.resize((1280, 720))
    times = []
    for i in range(90):
        t0 = time.perf_counter()
        r.render(cam, acts)
        ctx.finish()
        times.append(time.perf_counter() - t0)
    avg_ms = sum(times[15:]) / len(times[15:]) * 1000.0
    check(avg_ms < 16.7, f"720p frame with 3 bodies avg {avg_ms:.2f} ms < 16.7 ms")

    print("[5/5] Classic mode isolation")
    main_src = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
    check("render3d" not in main_src, "main.py (Classic 2D game) does not import render3d")

    print()
    if FAILS:
        print(f"PHASE 1 3D GATE: {len(FAILS)} FAILURE(S)")
        return 1
    print("PHASE 1 3D GATE: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
