"""Arena crowd: fans baked from our 3D bodies into a sprite atlas, drawn as instanced billboards.

  - `fan_looks()` / `FAN_POSES`: what tools/bake_crowd_atlas.py renders (variants x poses x yaws).
  - `instances()`: deterministic seating of ~1,600 fans on the tiered risers, all facing the ring.
The renderer animates them (sitting <-> clapping, standers cheering) and scales the excitement.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import numpy as np

from render3d import poses
from render3d import ring_spec as RS

ATLAS_PNG = "crowd_atlas.png"
ATLAS_JSON = "crowd_atlas.json"
N_YAWS = 8
CELL_PX = (128, 192)            # final cell size in the atlas
CELL_IN = (64.0, 96.0)          # inches covered by a cell (width, height)
ORIGIN_V = 0.08                 # feet sit this fraction of the cell above its bottom edge
SEAT_SPACING = 24.0


def seated(clap: float = 0.0):
    """Seated fan. clap 0..1 brings both hands together in front of the chest."""
    arms_rest = ((18, 10, 72, 0.35), (16, 10, 74, 0.35))
    arms_clap = ((58, 4, 92, 0.95), (58, 4, 92, 0.95))
    a = arms_clap if clap > 0.5 else arms_rest
    return poses.pose(lean=6, legs=((86, 90), (82, 86)), arms=a, stance_w=4.0, head_pitch=-4.0)


def standing_cheer():
    return poses.pose(lean=2, legs=((4, 6), (-4, 4)), arms=((160, 24, 24), (156, 28, 28)),
                      stance_w=5.0, head_pitch=-10.0)


FAN_POSES = (("sit", lambda: seated(0.0)), ("clap", lambda: seated(1.0)), ("cheer", standing_cheer))

# WRC19.2: Realistic muted 1990s arena apparel palette (charcoal, denim, faded crimson, slate, heather)
SHIRTS = [(0.52, 0.16, 0.17), (0.16, 0.22, 0.42), (0.76, 0.75, 0.72), (0.11, 0.11, 0.13),
          (0.18, 0.34, 0.22), (0.64, 0.52, 0.22), (0.36, 0.22, 0.38), (0.28, 0.39, 0.52),
          (0.62, 0.35, 0.20), (0.38, 0.39, 0.42), (0.48, 0.16, 0.28), (0.18, 0.30, 0.32),
          (0.72, 0.66, 0.52), (0.26, 0.20, 0.16), (0.14, 0.24, 0.18), (0.46, 0.48, 0.54)]
PANTS = [(0.16, 0.24, 0.42), (0.10, 0.10, 0.11), (0.60, 0.52, 0.38), (0.30, 0.32, 0.36)]
SKINS = [(0.93, 0.76, 0.62), (0.82, 0.62, 0.47), (0.62, 0.43, 0.30), (0.40, 0.27, 0.18)]
HAIRS = [(0.06, 0.05, 0.04), (0.30, 0.19, 0.09), (0.55, 0.42, 0.22), (0.50, 0.50, 0.50)]


def fan_looks():
    from render3d.renderer import Look
    rng = random.Random(11)
    looks = []
    for i, shirt in enumerate(SHIRTS):
        looks.append(Look(build="referee", shirt=shirt, trunks=rng.choice(PANTS), skin=SKINS[i % 4],
                          hair=rng.choice(HAIRS), boots=(0.12, 0.12, 0.13), sole=(0.9, 0.9, 0.9),
                          bald=(i % 7 == 3), stripes=False, scale=rng.uniform(0.94, 1.03)))
    return looks


def load_meta(models_dir: Path):
    p = models_dir / ATLAS_JSON
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def instances(seed: int = 5, n_variants: int = len(SHIRTS)) -> np.ndarray:
    """(N, 8) float32 rows: x, y, z, facing, variant, phase, scale, mode (0 seated, 1 stander)."""
    rng = random.Random(seed)
    rows = []
    for side in range(4):
        ang = side * math.pi / 2.0
        ca, sa = math.cos(ang), math.sin(ang)
        for row in range(RS.CROWD_ROWS):
            d = RS.CROWD_FIRST + row * RS.CROWD_ROW_DEPTH + RS.CROWD_ROW_DEPTH * 0.40
            z = row * RS.CROWD_ROW_RISE
            span = d + RS.CROWD_ROW_DEPTH * 0.6
            n = int(2 * span // SEAT_SPACING)
            for k in range(n):
                if rng.random() < 0.07:
                    continue
                s = -span + (k + 0.5) * (2 * span / n) + rng.uniform(-2.5, 2.5)
                lx, ly = s, -d
                x, y = lx * ca - ly * sa, lx * sa + ly * ca
                # Leave a clean entrance aisle corridor along the -x (camera upper-left) side
                if x < -RS.BARRICADE_DIST and abs(y) < 55.0:
                    continue
                # face the ring: blend of "straight across" and "toward centre"
                to_c = math.atan2(-y, -x)
                facing = to_c + _wrap(ang + math.pi / 2.0 - to_c) * 0.6 + rng.uniform(-0.15, 0.15)
                stander = 1.0 if rng.random() < (0.16 if row < 2 else 0.06) else 0.0
                rows.append((x, y, z, facing, rng.randrange(n_variants), rng.random() * 10.0,
                             rng.uniform(0.95, 1.05), stander))
    return np.asarray(rows, dtype=np.float32)


def _wrap(a: float) -> float:
    return (a + math.pi) % (2.0 * math.pi) - math.pi


# WRC19.2: Classic wrestling arena fan posterboard signs held up in the crowd risers
SIGN_COLORS: tuple[tuple[float, float, float], ...] = (
    (0.94, 0.88, 0.32),   # classic poster yellow
    (0.92, 0.92, 0.90),   # white posterboard
    (0.86, 0.24, 0.22),   # crimson poster
    (0.30, 0.72, 0.92),   # neon cyan poster
    (0.92, 0.54, 0.18),   # bright orange poster
    (0.46, 0.84, 0.36),   # lime green poster
)


def sign_instances(seed: int = 19) -> np.ndarray:
    """(N, 9) float32 rows: x, y, z, r, g, b, phase, width_in, height_in for animated fan signs."""
    rng = random.Random(seed)
    rows = []
    for side in range(4):
        ang = side * math.pi / 2.0
        ca, sa = math.cos(ang), math.sin(ang)
        # Keep rows 1..5 lively with signs while leaving front row 0 unobstructed for ringside action
        for row in range(1, min(6, RS.CROWD_ROWS)):
            d = RS.CROWD_FIRST + row * RS.CROWD_ROW_DEPTH + RS.CROWD_ROW_DEPTH * 0.42
            z = row * RS.CROWD_ROW_RISE + 56.0 + rng.uniform(-2.0, 4.0)
            span = d + RS.CROWD_ROW_DEPTH * 0.4
            n = max(1, int(2 * span // (SEAT_SPACING * 3.0)))
            for k in range(n):
                if rng.random() > (0.38 if row < 4 else 0.24):
                    continue
                s = -span + (k + 0.5) * (2 * span / n) + rng.uniform(-14.0, 14.0)
                lx, ly = s, -d
                x, y = lx * ca - ly * sa, lx * sa + ly * ca
                if x < -RS.BARRICADE_DIST and abs(y) < 62.0:
                    continue
                r, g, b = rng.choice(SIGN_COLORS)
                w = rng.uniform(17.0, 24.0)
                h = rng.uniform(11.0, 16.0)
                rows.append((x, y, z, r, g, b, rng.random() * 12.0, w, h))
    return np.asarray(rows, dtype=np.float32) if rows else np.zeros((0, 9), dtype=np.float32)
