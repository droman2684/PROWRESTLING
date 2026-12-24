"""Arena crowd: fans baked from the real wrestler bodies into a sprite atlas, drawn as instanced billboards.

  - `FANS` / `FAN_POSES`: what tools/bake_crowd_atlas.py draws (people x poses x yaws), in street clothes.
  - `instances()`: deterministic seating of ~1,600 fans on the tiered risers, all facing the ring.
  - `outfits()`: each fan's own shirt, trousers, hair and skin colours (the atlas has them in grey, with a
    second picture saying which part is which), so a dozen people fill the stands without twins.
The renderer animates them (watching <-> clapping, standers cheering) and scales the excitement.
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
MASK_PNG = "crowd_mask.png"     # shirt, trousers, hair, skin: how much of each pixel is which (half size)
ATLAS_JSON = "crowd_atlas.json"
SIGNS_PNG = "crowd_signs.png"
N_YAWS = 5                      # facing the camera to facing away; the other side is the mirror picture
CELL_PX = (184, 336)            # final cell size in the atlas
CELL_IN = (48.0, 87.65)         # inches covered by a cell (width, height)
ORIGIN_V = 0.055                # feet sit this fraction of the cell above its bottom edge
ELEVATION = 24.0                # between the TV view (18) and the wide one (40)
SEAT_SPACING = 24.0
SEAT_H = 17.5                   # folding chairs

# WRC44.2: who sits there: (body and head, height in inches, sleeve 0 short .. 1 long, a print on the shirt)
FANS = (("referee", 69.0, 0.0, 1), ("irs", 68.0, 1.0, 0), ("tito", 67.0, 0.0, 0), ("owen", 68.0, 0.0, 2),
        ("jake", 68.0, 1.0, 0), ("razor", 69.0, 0.0, 1), ("dibiase", 69.0, 1.0, 0), ("honky", 68.0, 0.0, 0),
        ("mountie", 69.0, 0.0, 2), ("bundy", 69.0, 0.0, 0), ("hbk", 66.0, 1.0, 1), ("duggan", 69.0, 0.0, 0))


def _seated(arms, lean=4.0, head=-4.0, twist=0.0):
    return poses.pose(lean=lean, legs=((84, 86), (80, 84)), arms=arms, stance_w=3.5, head_pitch=head, twist=twist,
                      ground=False)


def _standing(arms, lean=1.0, head=-8.0, twist=0.0):
    return poses.pose(lean=lean, legs=((4, 6), (-4, 4)), arms=arms, stance_w=4.0, head_pitch=head, twist=twist)


DARK_HAIRED = {"referee", "tito", "jake", "razor", "honky"}      # fair hair looks wrong on these faces

# (name, joints, sitting, fists)
FAN_POSES = (
    ("sit", lambda: _seated(((22, 8, 62, 0.45), (20, 8, 64, 0.45))), True, 0.25),
    ("lean", lambda: _seated(((52, 4, 66, 0.75), (50, 4, 70, 0.75)), lean=20.0, head=-18.0), True, 0.45),
    ("clap", lambda: _seated(((58, 16, 88, 0.42), (58, 16, 88, 0.42)), head=-6.0), True, 0.0),
    ("clap2", lambda: _seated(((60, 6, 92, 0.70), (60, 6, 92, 0.70)), head=-6.0), True, 0.0),
    ("cheer", lambda: _standing(((158, 22, 26), (152, 26, 34))), False, 0.0),
    ("cheer2", lambda: _standing(((112, 24, 88), (164, 18, 14)), twist=8.0), False, 1.0),
)

# WRC19.2: Realistic muted 1990s arena apparel palette (charcoal, denim, faded crimson, slate, heather)
SHIRTS = [(0.52, 0.16, 0.17), (0.16, 0.22, 0.42), (0.76, 0.75, 0.72), (0.11, 0.11, 0.13),
          (0.18, 0.34, 0.22), (0.64, 0.52, 0.22), (0.36, 0.22, 0.38), (0.28, 0.39, 0.52),
          (0.62, 0.35, 0.20), (0.38, 0.39, 0.42), (0.48, 0.16, 0.28), (0.18, 0.30, 0.32),
          (0.72, 0.66, 0.52), (0.26, 0.20, 0.16), (0.14, 0.24, 0.18), (0.46, 0.48, 0.54)]
PANTS = [(0.17, 0.24, 0.40), (0.26, 0.34, 0.50), (0.10, 0.10, 0.12), (0.50, 0.44, 0.34), (0.24, 0.25, 0.29)]
SKINS = [(1.06, 1.05, 1.04), (1.0, 1.0, 1.0), (0.86, 0.82, 0.78), (0.62, 0.55, 0.50), (0.40, 0.34, 0.31)]
HAIRS = [(0.07, 0.055, 0.045), (0.17, 0.10, 0.06), (0.30, 0.19, 0.10), (0.55, 0.42, 0.24), (0.42, 0.18, 0.08),
         (0.27, 0.265, 0.255)]


def outfits(inst: np.ndarray, seed: int = 23) -> np.ndarray:
    """(N, 12) float32 rows: shirt, trousers, hair and skin colours for the fans of instances()."""
    rng = random.Random(seed)
    rows = []
    for fan in inst:
        dark = FANS[int(fan[4]) % len(FANS)][0] in DARK_HAIRED
        wash = rng.uniform(0.82, 1.14)                   # no two shirts have been through the same washes
        shirt = [min(0.92, c * wash * rng.uniform(0.94, 1.06)) for c in rng.choice(SHIRTS)]
        pants = [c * rng.uniform(0.85, 1.12) for c in rng.choice(PANTS)]
        skin = rng.choices(SKINS, (3, 4, 2, 1.4, 1.2))[0]
        hair = rng.choices(HAIRS, (9, 2, 0, 0, 0, 1) if skin[0] < 0.7 else (5, 4, 1, 0, 0, 0.8) if dark
                           else (3, 4, 3, 2.4, 0.7, 1.2))[0]
        rows.append((*shirt, *pants, *hair, *skin))
    return np.asarray(rows, dtype=np.float32)


def load_meta(models_dir: Path):
    p = models_dir / ATLAS_JSON
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def instances(seed: int = 5, n_variants: int = len(FANS)) -> np.ndarray:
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


# WRC19.2 / WRC44.2: posterboards held up in the risers: lettering ("/" starts a line), card, two inks
SIGN_PX, SIGNS_ACROSS = (256, 168), 4
_W, _Y, _O, _G, _B = (236, 234, 228), (238, 214, 84), (232, 142, 52), (128, 206, 104), (112, 190, 224)
_K, _R, _U = (22, 22, 28), (188, 28, 32), (28, 48, 140)
SIGNS = (("HULK/RULES!", _Y, _R, _R), ("REST IN/PEACE", _W, _K, _U), ("OOOH/YEAH!", _O, _K, _K), ("BRET/#1", (238, 130, 190), _K, _K),
         ("WHAT A/RUSH!", _W, _R, _K), ("HI MOM!", _W, _U, _U), ("RAVISHING", _W, (120, 30, 120), _K), ("WHOOO!", _B, _U, _U),
         ("HE CHEATS/REF!", _Y, _K, _R), ("I DROVE/9 HOURS", _W, _K, _R), ("SLAM/HIM!", _G, _K, _K), ("BAD GUY/FAN CLUB", _W, _K, _R),
         ("DDT!", _G, _K, _K), ("SECTION 12/IS LOUD", _B, _K, _R), ("USA", _W, _R, _U), ("DOWN IN/FRONT!", _O, _K, _K))


def sign_instances(seed: int = 19) -> np.ndarray:
    """(N, 9) float32 rows: x, y, z, which of SIGNS, two spare, phase, width_in, height_in for the fan signs."""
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
                w = rng.uniform(20.0, 26.0)
                h = w * rng.uniform(0.62, 0.68)
                rows.append((x, y, z, len(rows) * 7 % len(SIGNS), 0.0, 0.0, rng.random() * 12.0, w, h))
    return np.asarray(rows, dtype=np.float32) if rows else np.zeros((0, 9), dtype=np.float32)
