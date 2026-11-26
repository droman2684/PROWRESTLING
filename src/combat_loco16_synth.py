"""Deterministic High-Res 16-Frame Combat Strikes & Zero-Bounce Locomotion Synthesizers.

Generates BOTH auto-discovered 4x4 sheets directly from each wrestler's `assets/*_firepro.png`:
  1. `assets/<id>_combat16.png` (1360x1160):
       - Cells 0..5:   6-Frame Punch progression (0-2 windup -> 3 PEAK EXTENSION -> 4-5 retract)
       - Cells 6..11:  6-Frame Kick/Big Boot progression (6-8 chamber/snap -> 9 PEAK BOOT -> 10-11 retract)
       - Cells 12..15: 4-Frame Ground Stomp progression (12-13 lift/cock -> 14 PEAK CRUSH -> 15 recover)
  2. `assets/<id>_loco16.png` (1360x1160):
       - Cells 0..7:   8-Frame smooth Zero-Bounce Walk cycle (exact idle_h locked -> 0px head bounce!)
       - Cells 8..15:  8-Frame smooth Zero-Bounce Run cycle (exact idle_h locked -> 0px head bounce!)

Usage:
  python src/combat_loco16_synth.py --pilot
  python src/combat_loco16_synth.py --all
"""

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
    _compose_clinch_knee,
    _extract_highres_3x5_cells,
    _rigid_pivot_pose,
    _scale_to_h,
    _scale_xy,
    _trim,
)
from roster import ROSTER, ROSTER_BY_ID

CELL_W = 340
CELL_H = 290
SHEET_W = CELL_W * 4  # 1360 <= 1600 -> 1:1 scale with *_firepro.png!
SHEET_H = CELL_H * 4  # 1160
PILOT_IDS = ("hbk", "hall", "hogan", "bret")


def _pack_4x4_sheet(frames_16: list[pygame.Surface], out_path: str, ground_align: bool = True) -> str:
    """Pack 16 high-res RGBA poses cleanly into a 4x4 1360x1160 solid chroma-green PNG."""
    sheet = pygame.Surface((SHEET_W, SHEET_H), pygame.SRCALPHA)
    sheet.fill((*CHROMA_GREEN, 255))
    pad = 14
    max_cw = CELL_W - pad * 2
    max_ch = CELL_H - pad * 2
    for idx in range(16):
        spr = frames_16[idx]
        sw, sh = spr.get_size()
        if sw > max_cw or sh > max_ch:
            fit = min(max_cw / float(max(1, sw)), max_ch / float(max(1, sh)))
            spr = _scale_xy(spr, fit, fit)
            sw, sh = spr.get_size()
        ridx, cidx = divmod(idx, 4)
        cx, cy = cidx * CELL_W, ridx * CELL_H
        px = cx + (CELL_W - sw) // 2
        py = (cy + CELL_H - pad - sh) if ground_align else (cy + (CELL_H - sh) // 2)
        sheet.blit(spr, (px, py))

    rgb_out = pygame.Surface((SHEET_W, SHEET_H))
    rgb_out.fill(CHROMA_GREEN)
    rgb_out.blit(sheet, (0, 0))
    pygame.image.save(rgb_out, out_path)
    return out_path


def synthesize_wrestler_combat16(wid: str, assets_dir: str = ASSETS) -> str:
    """Generate `assets/<wid>_combat16.png` (6 Punch + 6 Kick + 4 Stomp)."""
    entry = ROSTER_BY_ID[wid]
    keep_green = bool(entry.get("preserve_bright_green", False))
    b_raw = _extract_highres_3x5_cells(os.path.join(assets_dir, entry["sheet"]), preserve_bright_green=keep_green)
    b0, b1 = b_raw[0], b_raw[1]

    idle_h = b0[0].get_height()
    idle_b = _scale_to_h(b0[0], idle_h)
    w1_b = _scale_to_h(b0[1], idle_h)
    w3_b = _scale_to_h(b0[3], idle_h)
    pw_b = _scale_to_h(b1[1], idle_h)
    pe_b = _scale_to_h(b1[2], idle_h)
    ke_b = _scale_to_h(b1[3], idle_h)

    # 6-Frame Punch Progression (peak contact = idx 3!)
    p0 = _scale_to_h(_rigid_pivot_pose(pw_b, torso_deg=11.0, lower_sy=0.98, leg_spread=0.06), idle_h)
    p1 = _scale_to_h(_rigid_pivot_pose(pw_b, torso_deg=2.0, lower_sy=0.98, leg_spread=0.10, arm_extend=0.06), idle_h)
    p2 = _scale_to_h(_rigid_pivot_pose(pe_b, torso_deg=-5.0, lower_sy=0.97, leg_spread=0.12, arm_extend=0.05), idle_h)
    p3 = _scale_to_h(_rigid_pivot_pose(pe_b, torso_deg=-13.0, lower_sy=0.95, leg_spread=0.18, arm_extend=0.16), idle_h)
    p4 = _scale_to_h(_rigid_pivot_pose(pe_b, torso_deg=-7.0, lower_sy=0.98, leg_spread=0.10, arm_extend=0.02), idle_h)
    p5 = _scale_to_h(_rigid_pivot_pose(pw_b, torso_deg=-2.0, lower_sy=1.00, leg_spread=0.04), idle_h)

    # 6-Frame Kick / Big Boot Progression (peak contact = idx 3 -> cell 9!)
    knee_chamber = _scale_to_h(_compose_clinch_knee(idle_b, b1[3], idle_h), idle_h)
    k0 = _scale_to_h(_rigid_pivot_pose(w1_b, torso_deg=8.0, lower_sy=0.98, leg_spread=0.04), idle_h)
    k1 = _scale_to_h(_rigid_pivot_pose(knee_chamber, torso_deg=6.0, lower_sy=0.99), idle_h)
    k2 = _scale_to_h(_clean_specks(_trim(_scale_xy(ke_b, 0.98, 1.00))), idle_h)
    k3 = _scale_to_h(_clean_specks(_trim(pygame.transform.rotozoom(_scale_xy(ke_b, 1.08, 1.00), 6.0, 1.0).convert_alpha())), idle_h)
    k4 = _scale_to_h(_rigid_pivot_pose(knee_chamber, torso_deg=2.0, lower_sy=1.00), idle_h)
    k5 = _scale_to_h(_rigid_pivot_pose(idle_b, torso_deg=2.0, lower_sy=1.00), idle_h)

    # 4-Frame Ground Stomp Progression (peak impact = idx 2 -> cell 14!)
    stomp_lift = _scale_to_h(_compose_clinch_knee(pw_b, b1[3], idle_h), idle_h)
    s0 = _scale_to_h(_rigid_pivot_pose(stomp_lift, torso_deg=9.0, lower_sy=1.00), idle_h)
    s1 = _scale_to_h(_rigid_pivot_pose(stomp_lift, torso_deg=-4.0, lower_sy=0.98), idle_h)
    s2 = _scale_to_h(_rigid_pivot_pose(w3_b, torso_deg=-15.0, lower_sy=0.88, leg_spread=0.18, arm_extend=0.06), idle_h)
    s3 = _scale_to_h(_rigid_pivot_pose(w3_b, torso_deg=-5.0, lower_sy=0.96, leg_spread=0.08), idle_h)

    frames = [p0, p1, p2, p3, p4, p5, k0, k1, k2, k3, k4, k5, s0, s1, s2, s3]
    return _pack_4x4_sheet(frames, os.path.join(assets_dir, f"{wid}_combat16.png"), ground_align=True)


def synthesize_wrestler_loco16(wid: str, assets_dir: str = ASSETS) -> str:
    """Generate `assets/<wid>_loco16.png` (8-Frame Walk + 8-Frame Run, strictly exact idle_h -> 0px jitter!)."""
    entry = ROSTER_BY_ID[wid]
    keep_green = bool(entry.get("preserve_bright_green", False))
    b_raw = _extract_highres_3x5_cells(os.path.join(assets_dir, entry["sheet"]), preserve_bright_green=keep_green)
    b0, b1 = b_raw[0], b_raw[1]

    idle_h = b0[0].get_height()
    w1 = _scale_to_h(b0[1], idle_h)
    w2 = _scale_to_h(b0[2], idle_h)
    w3 = _scale_to_h(b0[3], idle_h)
    r1 = _scale_to_h(b0[4], idle_h)
    r2 = _scale_to_h(b1[0], idle_h)

    # 8-Frame Smooth Walk Cycle (contact -> down -> passing -> high-point -> mirror stride)
    walk_8 = [
        _scale_to_h(_rigid_pivot_pose(w1, torso_deg=-2.0, lower_sy=1.00, leg_spread=0.08), idle_h),
        _scale_to_h(_rigid_pivot_pose(w1, torso_deg=-4.0, lower_sy=0.98, leg_spread=0.14), idle_h),
        _scale_to_h(_rigid_pivot_pose(w2, torso_deg=-1.0, lower_sy=1.00, leg_spread=-0.04), idle_h),
        _scale_to_h(_rigid_pivot_pose(w2, torso_deg=2.0, lower_sy=1.00, leg_spread=0.02), idle_h),
        _scale_to_h(_rigid_pivot_pose(w3, torso_deg=-2.0, lower_sy=1.00, leg_spread=0.08), idle_h),
        _scale_to_h(_rigid_pivot_pose(w3, torso_deg=-5.0, lower_sy=0.98, leg_spread=0.15), idle_h),
        _scale_to_h(_rigid_pivot_pose(w2, torso_deg=-1.0, lower_sy=1.00, leg_spread=-0.06), idle_h),
        _scale_to_h(_rigid_pivot_pose(w1, torso_deg=1.0, lower_sy=1.00, leg_spread=0.00), idle_h),
    ]

    # 8-Frame Smooth Explosive Run Cycle (alternating drive -> flight -> reach -> plant!)
    run_8 = [
        _scale_to_h(_rigid_pivot_pose(r1, torso_deg=-5.0, lower_sy=0.98, leg_spread=0.04), idle_h),
        _scale_to_h(_rigid_pivot_pose(r1, torso_deg=-9.0, lower_sy=0.96, leg_spread=0.14), idle_h),
        _scale_to_h(_rigid_pivot_pose(r1, torso_deg=-12.0, lower_sy=0.95, leg_spread=0.18), idle_h),
        _scale_to_h(_rigid_pivot_pose(r2, torso_deg=-7.0, lower_sy=0.99, leg_spread=-0.04), idle_h),
        _scale_to_h(_rigid_pivot_pose(r2, torso_deg=-5.0, lower_sy=0.98, leg_spread=0.06), idle_h),
        _scale_to_h(_rigid_pivot_pose(r2, torso_deg=-10.0, lower_sy=0.96, leg_spread=0.16), idle_h),
        _scale_to_h(_rigid_pivot_pose(r2, torso_deg=-13.0, lower_sy=0.95, leg_spread=0.20), idle_h),
        _scale_to_h(_rigid_pivot_pose(r1, torso_deg=-7.0, lower_sy=0.99, leg_spread=-0.05), idle_h),
    ]

    return _pack_4x4_sheet(walk_8 + run_8, os.path.join(assets_dir, f"{wid}_loco16.png"), ground_align=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Synthesize 16-Frame Combat & Locomotion sheets.")
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--ids", nargs="+")
    args = parser.parse_args()

    pygame.init()
    pygame.display.set_mode((1, 1))
    targets = [e["id"] for e in ROSTER] if args.all else (list(args.ids) if args.ids else list(PILOT_IDS))
    for wid in targets:
        c = synthesize_wrestler_combat16(wid, ASSETS)
        l = synthesize_wrestler_loco16(wid, ASSETS)
        print(f"  [OK] {wid:10s} -> {os.path.basename(c)}, {os.path.basename(l)}")
    print(f"Synthesized combat16 & loco16 for {len(targets)} legends cleanly!")


if __name__ == "__main__":
    main()
