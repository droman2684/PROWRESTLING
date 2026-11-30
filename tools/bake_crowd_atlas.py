"""Bake the crowd sprite atlas from our own 3D bodies (render3d.crowd fan looks and poses).

    .venv\\Scripts\\python tools\\bake_crowd_atlas.py

Each cell is one fan variant x pose x yaw, rendered with the live renderer at the broadcast
elevation onto a transparent background at 2x, then downsampled. Writes:
  assets/models3d/crowd_atlas.png   (yaws across, variant*poses down)
  assets/models3d/crowd_atlas.json  (layout the crowd shader needs)
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import moderngl  # noqa: E402
import numpy as np  # noqa: E402
import pygame  # noqa: E402

from render3d import crowd  # noqa: E402
from render3d import ring_spec as RS  # noqa: E402
from render3d.renderer import MODELS_DIR, Actor, Camera, WrestlingRenderer  # noqa: E402

SS = 2
BAKE_AZIMUTH = -90.0          # bake camera sits on -y looking +y
ELEVATION = Camera().elevation_deg


def main():
    t0 = time.time()
    pygame.init()
    ctx = moderngl.create_standalone_context(require=330)
    cw, ch = crowd.CELL_PX
    r = WrestlingRenderer(ctx, size=(cw * SS, ch * SS))
    looks = crowd.fan_looks()
    n_v, n_p, n_y = len(looks), len(crowd.FAN_POSES), crowd.N_YAWS
    atlas = pygame.Surface((cw * n_y, ch * n_v * n_p), pygame.SRCALPHA)

    half_h = crowd.CELL_IN[1] / 2.0
    az, el = math.radians(BAKE_AZIMUTH), math.radians(ELEVATION)
    to_cam = np.array((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
    f = -to_cam
    right = np.cross(f, (0.0, 0.0, 1.0))
    right /= np.linalg.norm(right)
    up = np.cross(right, f)
    origin = np.array((0.0, 0.0, RS.MAT_H))
    target = origin + up * (0.5 - crowd.ORIGIN_V) * crowd.CELL_IN[1]
    cam = Camera(target=tuple(target), azimuth_deg=BAKE_AZIMUTH, elevation_deg=ELEVATION, half_height=half_h)
    face_cam = math.radians(BAKE_AZIMUTH)        # facing angle that looks straight at the camera

    for vi, look in enumerate(looks):
        for pi, (_name, fn) in enumerate(crowd.FAN_POSES):
            joints = fn()
            for k in range(n_y):
                facing = face_cam + k * 2.0 * math.pi / n_y
                r.render(cam, [Actor(look, joints, 0.0, 0.0, 0.0, facing)], draw_world=False,
                         clear=(0.0, 0.0, 0.0, 0.0))
                raw = r.read_pixels(components=4)
                surf = pygame.image.frombytes(raw, (cw * SS, ch * SS), "RGBA")
                surf = pygame.transform.flip(surf, False, True)
                surf = pygame.transform.smoothscale(surf, (cw, ch))
                atlas.blit(surf, (k * cw, (vi * n_p + pi) * ch))
        print(f"  variant {vi + 1}/{n_v}")

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    pygame.image.save(atlas, str(MODELS_DIR / crowd.ATLAS_PNG))
    meta = {"yaws": n_y, "poses": n_p, "variants": n_v, "cell_px": [cw, ch],
            "cell_in": list(crowd.CELL_IN), "origin_v": crowd.ORIGIN_V, "elevation_deg": ELEVATION,
            "pose_names": [n for n, _ in crowd.FAN_POSES]}
    (MODELS_DIR / crowd.ATLAS_JSON).write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"wrote crowd atlas {atlas.get_size()} in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
