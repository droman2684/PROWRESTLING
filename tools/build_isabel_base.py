"""Build Isabel Roman's canonical 3x5 Fire Pro base sheet (`assets/isabel_roman_firepro.png`)
and 1x2 boxer extras sheet (`assets/isabel_roman_boxer_extras.png`: High Guard + Body Blow Lunge)
from her uploaded 3x5 chroma-green artwork."""

from __future__ import annotations

import argparse
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
ASSETS = os.path.join(ROOT, "assets")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import pygame

from grapple16_synth import (
    CHROMA_GREEN,
    _clean_specks,
    _rigid_pivot_pose,
    _scale_to_h,
    _scale_xy,
    _trim,
)
from sprite_loader import _key_out_chroma_green_global

DEFAULT_SRC = r"C:\Users\droma\.gemini\antigravity-cli\brain\d46d02e9-ca15-411c-bdab-6be611e1c345\.user_uploaded\uploaded_media_1795707114455.jpg"
SHEET_W, SHEET_H = 1376, 768


def _extract_exact_3x5_cells(sheet_path: str) -> list[list[pygame.Surface]]:
    """Slice a 3x5 chroma-green sheet at FULL native resolution via exact pixel connected components
    (zero row-band clipping and zero cross-row bleed even when poses sit 1px apart vertically!)."""
    raw = pygame.image.load(sheet_path)
    keyed, w, h = _key_out_chroma_green_global(raw, strip_grid=False, preserve_bright_green=False)

    mask = pygame.mask.from_surface(keyed, threshold=128)
    comps = mask.connected_components(minimum=400)
    assert len(comps) == 15, f"Expected 15 figure components, got {len(comps)}"

    # Extract each component strictly masked to its own pixels (so overlapping bounding boxes NEVER bleed!)
    items: list[tuple[pygame.Rect, pygame.Surface]] = []
    for cm in comps:
        bbs = cm.get_bounding_rects()
        if not bbs:
            continue
        rc = bbs[0].copy()
        for b in bbs[1:]:
            rc.union_ip(b)
        sub = pygame.Surface((rc.w, rc.h), pygame.SRCALPHA)
        # Copy only pixels belonging to this component (with 1px soft outline tolerance)
        comp_mask_sub = pygame.Surface((rc.w, rc.h), pygame.SRCALPHA)
        cm_surf = cm.to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 0))
        comp_mask_sub.blit(cm_surf, (0, 0), rc)
        sub.blit(keyed, (0, 0), rc)
        sub.blit(comp_mask_sub, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        items.append((rc, _clean_specks(_trim(sub), min_area=200)))

    assert len(items) == 15, f"Expected 15 extracted poses, got {len(items)}"
    items.sort(key=lambda it: it[0].centery)
    rows = [
        sorted(items[0:5], key=lambda it: it[0].centerx),
        sorted(items[5:10], key=lambda it: it[0].centerx),
        sorted(items[10:15], key=lambda it: it[0].centerx),
    ]
    return [[s for _, s in row] for row in rows]


def _fit_into_box(surf: pygame.Surface, max_w: int, max_h: int) -> pygame.Surface:
    sw, sh = surf.get_size()
    if sw <= max_w and sh <= max_h:
        return surf
    sc = min(max_w / float(max(1, sw)), max_h / float(max(1, sh)))
    return _scale_xy(surf, sc, sc)


def build_isabel_sheets(src_path: str = DEFAULT_SRC, assets_dir: str = ASSETS) -> tuple[str, str]:
    pygame.init()
    pygame.display.set_mode((1, 1))

    u = _extract_exact_3x5_cells(src_path)
    u0, u1, u2 = u[0], u[1], u[2]

    # Reference standing height (matches ~236px tall cells inside 1376x768 *_firepro.png sheets)
    std_h = 236
    idle_s = _scale_to_h(u0[0], std_h)
    walk1_s = _scale_to_h(u0[1], std_h)
    walk2_s = _scale_to_h(u0[2], std_h)
    guard_s = _scale_to_h(u0[3], std_h)
    crouch_s = _scale_to_h(u0[4], int(round(std_h * 0.86)))

    jab_s = _scale_to_h(u1[0], std_h)
    cross_s = _scale_to_h(u1[1], std_h)
    step3_s = _scale_to_h(u1[2], std_h)
    uppercut_s = _scale_to_h(u1[3], std_h)
    bodyblow_s = _scale_to_h(u1[4], int(round(std_h * 0.78)))

    # Dynamic second sprint stride + upright boxer clinch stance from her native poses
    run1_s = _scale_to_h(_rigid_pivot_pose(u0[4], torso_deg=-7.0, lower_sy=1.02, leg_spread=0.10), int(round(std_h * 0.94)))
    run2_s = _scale_to_h(_rigid_pivot_pose(u0[1], torso_deg=-12.0, lower_sy=0.96, leg_spread=0.16), int(round(std_h * 0.96)))
    grapple_s = _scale_to_h(_rigid_pivot_pose(u1[2], torso_deg=-8.0, lower_sy=0.96, arm_extend=0.10), std_h)

    # Row 2 matches canonical *_firepro.png layout 1:1 (lift/headshot, hit, fall, down, kneel)!
    lift_s = _scale_to_h(u2[0], std_h)
    hit_s = _scale_to_h(u2[1], std_h)
    scale_r2 = std_h / float(max(1, u0[0].get_height()))
    fall_s = _scale_xy(u2[2], scale_r2, scale_r2)
    down_s = _scale_xy(u2[3], scale_r2, scale_r2)
    kneel_s = _scale_xy(u2[4], scale_r2, scale_r2)

    # Canonical 3x5 Fire Pro grid
    grid = [
        [idle_s, walk1_s, walk2_s, step3_s, run1_s],
        [run2_s, jab_s, cross_s, uppercut_s, grapple_s],
        [lift_s, hit_s, fall_s, down_s, kneel_s],
    ]

    # Band baselines strictly inside _slice_3x5_raw row bands:
    #   Row 0: 0..268  |  Row 1: 268..514  |  Row 2: 522..768 (headshot starts at y=0.68*768=522!)
    row_specs = [
        (8, 260),    # top_min, bottom_y (max_h=252)
        (274, 510),  # top_min, bottom_y (max_h=236)
        (526, 762),  # top_min, bottom_y (max_h=236)
    ]
    col_centers = (136, 412, 688, 964, 1240)
    max_col_w = 246

    sheet = pygame.Surface((SHEET_W, SHEET_H))
    sheet.fill(CHROMA_GREEN)
    for ridx, (y_top, y_bot) in enumerate(row_specs):
        max_h = y_bot - y_top
        for cidx, cx in enumerate(col_centers):
            spr = _clean_specks(_trim(grid[ridx][cidx]), min_area=180)
            spr = _fit_into_box(spr, max_col_w, max_h)
            sw, sh = spr.get_size()
            px = max(4, min(SHEET_W - sw - 4, cx - sw // 2))
            py = y_bot - sh
            sheet.blit(spr, (px, py))

    base_out = os.path.join(assets_dir, "isabel_roman_firepro.png")
    pygame.image.save(sheet, base_out)

    # Save dedicated 1x2 boxer extras sheet: [0] High Boxing Guard, [1] Low Body-Blow Lunge
    ex_cw, ex_ch = 320, 280
    extras = pygame.Surface((ex_cw * 2, ex_ch))
    extras.fill(CHROMA_GREEN)
    for idx, sp in enumerate((guard_s, bodyblow_s)):
        sp_c = _fit_into_box(_clean_specks(_trim(sp), min_area=180), ex_cw - 24, ex_ch - 24)
        sw, sh = sp_c.get_size()
        extras.blit(sp_c, (idx * ex_cw + (ex_cw - sw) // 2, ex_ch - 12 - sh))
    extras_out = os.path.join(assets_dir, "isabel_roman_boxer_extras.png")
    pygame.image.save(extras, extras_out)

    print(f"[OK] Wrote {base_out} ({SHEET_W}x{SHEET_H}) + {extras_out} ({ex_cw*2}x{ex_ch})")
    return base_out, extras_out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--src", default=DEFAULT_SRC)
    args = parser.parse_args()
    build_isabel_sheets(args.src, ASSETS)
