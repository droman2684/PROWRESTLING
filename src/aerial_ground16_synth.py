"""Deterministic High-Res 16-Frame Ground, Aerial & Match-Prop Sprite Sheet Synthesizer.

Synthesizes crisp, anatomically distinct 4x4 (16-frame) `assets/<id>_aerial_ground16.png`
chroma-green sprite sheets directly from each wrestler's own high-resolution
`assets/*_firepro.png` sheet (preserving 100% character palette, gear, hair, and
proportions — zero touched `*_firepro.png` source files!).

Exact 4x4 layout matching `AERIAL_GROUND16_SHEET_KEYS` in `src/sprite_32bit.py`:
  Row 0 (Ground Drops):    elbow_jump, elbow_dive, elbow_impact, knee_drop_tuck
  Row 1 (Aerial Dives):    top_rope_ready, dive_launch, dive_apex, dive_drop
  Row 2 (Dropkick & Roll): dropkick, knee_drop_land, roll_tuck, roll_belly
  Row 3 (Pin/Pull/Props):  pin_cover, hair_pull_reach, climb_l, climb_belt_reach

Usage:
  python src/aerial_ground16_synth.py --pilot        # HBK, Macho Man, Hogan, Bret
  python src/aerial_ground16_synth.py --all          # All 24 Legends in ROSTER
  python src/aerial_ground16_synth.py --ids hbk macho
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
    _waist_x,
)
from roster import ROSTER, ROSTER_BY_ID
from sprite_32bit import AERIAL_GROUND16_SHEET_KEYS

CELL_W = 340
CELL_H = 290
SHEET_W = CELL_W * 4  # 1360 (<= 1600 -> exact 1:1 scale with *_firepro.png!)
SHEET_H = CELL_H * 4  # 1160
PILOT_IDS = ("hbk", "macho", "hogan", "bret")


def _make_elbow_jump(lift_base: pygame.Surface) -> pygame.Surface:
    """Upward coiled leaping elbow-drop takeoff (arms cocked high, knees bent!)."""
    return _rigid_pivot_pose(
        lift_base,
        torso_deg=-10.0,
        lower_sy=0.76,
        upper_sy=0.98,
        leg_spread=0.14,
    )


def _make_elbow_dive(p_wind_base: pygame.Surface, fall_base: pygame.Surface) -> pygame.Surface:
    """Classic horizontal flying elbow drop silhouette (cocked leading elbow pointing downward!)."""
    # p_wind_base has a crisp bent punching elbow; cocked forward & rotated horizontally -58 deg CW!
    coiled = _rigid_pivot_pose(p_wind_base, torso_deg=-14.0, lower_sy=0.84, leg_spread=0.14)
    rot = pygame.transform.rotozoom(coiled, -56.0, 0.96).convert_alpha()
    return _clean_specks(_trim(rot))


def _make_elbow_impact(p_wind_base: pygame.Surface) -> pygame.Surface:
    """Hard flat side-body mat crash continuing straight from elbow_dive (-56 -> -86 deg CW, elbow buried in mat!)."""
    coiled = _rigid_pivot_pose(p_wind_base, torso_deg=-10.0, lower_sy=0.86, leg_spread=0.10)
    rot = pygame.transform.rotozoom(coiled, -86.0, 0.96).convert_alpha()
    squashed = _scale_xy(_trim(rot), 1.04, 0.84)
    return _clean_specks(_trim(squashed))


def _make_knee_drop_tuck(grapple_base: pygame.Surface, k_ext_raw: pygame.Surface, idle_h: int) -> pygame.Surface:
    """Mid-air leaping knee drop: raised bent knee rotated forward-downward aiming straight at the mat!"""
    knee_pose = _compose_clinch_knee(grapple_base, k_ext_raw, idle_h)
    tucked = _scale_xy(knee_pose, 0.96, 0.92)
    rot = pygame.transform.rotozoom(tucked, -20.0, 1.0).convert_alpha()
    return _clean_specks(_trim(rot))


def _make_dive_launch(lift_base: pygame.Surface) -> pygame.Surface:
    """Springboard leap off turnbuckle/cage/ladder (arms flung wide, body launching forward-right!)."""
    sprung = _rigid_pivot_pose(lift_base, torso_deg=-12.0, lower_sy=0.80, leg_spread=0.12)
    rot = pygame.transform.rotozoom(sprung, -28.0, 0.98).convert_alpha()
    return _clean_specks(_trim(rot))


def _make_dive_apex(lift_base: pygame.Surface) -> pygame.Surface:
    """Iconic horizontal Superfly Splash / Crossbody soar (chest facing mat, arms & legs stretched wide!)."""
    wide = _rigid_pivot_pose(lift_base, torso_deg=6.0, lower_sy=0.96, width_sx=1.06, leg_spread=0.14)
    rot = pygame.transform.rotozoom(wide, -78.0, 0.96).convert_alpha()
    return _clean_specks(_trim(rot))


def _make_dive_drop(lift_base: pygame.Surface) -> pygame.Surface:
    """Steep downward diving impact plunge onto a downed victim!"""
    tuck = _rigid_pivot_pose(lift_base, torso_deg=-10.0, lower_sy=0.84, width_sx=0.94, leg_spread=0.06)
    rot = pygame.transform.rotozoom(tuck, -104.0, 0.95).convert_alpha()
    return _clean_specks(_trim(rot))


def _make_dropkick(k_ext_base: pygame.Surface) -> pygame.Surface:
    """Solid single-piece horizontal mid-air flying dropkick (ZERO split leg, crisp horizontal launch!)."""
    stretched = _scale_xy(k_ext_base, 1.06, 0.96)
    rot = pygame.transform.rotozoom(stretched, 32.0, 0.98).convert_alpha()
    return _clean_specks(_trim(rot))


def _make_knee_drop_land(kneel_raw: pygame.Surface, grapple_base: pygame.Surface, is_bret_r2c4: bool, idle_h: int) -> pygame.Surface:
    """Upright driven single-knee landing spike right into the mat!"""
    if is_bret_r2c4:
        return _rigid_pivot_pose(
            grapple_base,
            torso_deg=-18.0,
            lower_sy=0.66,
            width_sx=0.96,
            leg_spread=0.20,
            arm_extend=-0.08,
            upper_shift_xy=(0.0, 0.04),
        )
    k = _scale_xy(kneel_raw, 0.88, 1.02)
    return _clean_specks(_trim(k))


def _make_roll_tuck(fall_raw: pygame.Surface, idle_h: int) -> pygame.Surface:
    """Compact tucked barrel-roll dodge mid-frame (curled +20 deg CCW ball — distinct from elbow_impact!)."""
    src = _scale_to_h(fall_raw, int(round(idle_h * 0.76)))
    squashed = _scale_xy(src, 0.82, 0.74)
    rot = pygame.transform.rotozoom(squashed, 20.0, 1.0).convert_alpha()
    return _clean_specks(_trim(rot))


def _make_roll_belly(down_raw: pygame.Surface) -> pygame.Surface:
    """Belly-down rolled-over mat frame (360-deg visual roll contrast against face-up `down`!)."""
    flipped = pygame.transform.flip(down_raw, False, True).convert_alpha()
    w, h = flipped.get_size()
    arch_px = max(8, int(round(h * 0.16)))
    canvas = pygame.Surface((w, h + arch_px * 2), pygame.SRCALPHA)
    mid = w * 0.5
    for x in range(w):
        nx = (x - mid) / max(1.0, mid)
        dy = int(round(-arch_px * (1.0 - nx * nx)))
        canvas.blit(flipped, (x, arch_px + dy), pygame.Rect(x, 0, 1, h))
    canvas.fill((18, 18, 22, 0), special_flags=pygame.BLEND_RGB_SUB)
    return _clean_specks(_trim(_scale_xy(canvas, 0.96, 0.86)))


def _make_pin_cover(kneel_raw: pygame.Surface, grapple_base: pygame.Surface, is_bret_r2c4: bool) -> pygame.Surface:
    """Low flat hook-the-leg pinfall cover pressing chest flat onto downed opponent!"""
    if is_bret_r2c4:
        low = _rigid_pivot_pose(
            grapple_base,
            torso_deg=-28.0,
            lower_sy=0.54,
            width_sx=1.18,
            leg_spread=0.24,
            arm_extend=0.16,
            upper_shift_xy=(0.0, 0.05),
        )
        return _clean_specks(_trim(_scale_xy(low, 1.08, 0.76)))
    cov = _scale_xy(kneel_raw, 1.18, 0.68)
    rot = pygame.transform.rotozoom(cov, -6.0, 1.0).convert_alpha()
    return _clean_specks(_trim(rot))


def _make_climb_rung(lift_base: pygame.Surface, side: int = 1) -> pygame.Surface:
    """High-res alternating hand-over-hand Steel Cage & Ladder climb pose (locked spine, raised opposite hand/knee!)."""
    w, h = lift_base.get_size()
    cx = _waist_x(lift_base)
    pad = max(16, int(round(h * 0.08)))
    canvas = pygame.Surface((w, h + pad * 2), pygame.SRCALPHA)
    spine_hw = max(10.0, w * 0.13)
    limb_span = max(14.0, w * 0.22)
    shift_max = max(12.0, h * 0.065)
    for x in range(w):
        dx = float(x - cx)
        if abs(dx) <= spine_hw:
            dy = 0
        elif dx < 0.0:
            t = min(1.0, (-dx - spine_hw) / limb_span)
            dy = int(round(-side * shift_max * t))
        else:
            t = min(1.0, (dx - spine_hw) / limb_span)
            dy = int(round(side * shift_max * t))
        canvas.blit(lift_base, (x, pad + dy), pygame.Rect(x, 0, 1, h))
    return _clean_specks(_trim(canvas))


def _make_belt_reach(lift_base: pygame.Surface) -> pygame.Surface:
    """Tall ladder-top reach straining both hands sky-high to unhook the championship belt!"""
    w, h = lift_base.get_size()
    # Narrow arms slightly inward overhead and stretch upper torso skyward!
    tall = _rigid_pivot_pose(
        lift_base,
        torso_deg=0.0,
        lower_sy=0.98,
        upper_sy=1.10,
        width_sx=0.90,
        leg_spread=-0.04,
    )
    return _clean_specks(_trim(tall))


def synthesize_wrestler_aerial_ground16(wid: str, assets_dir: str = ASSETS) -> str:
    """Generate `assets/<wid>_aerial_ground16.png` (4x4, 1360x1160) and return its path."""
    entry = ROSTER_BY_ID[wid]
    keep_green = bool(entry.get("preserve_bright_green", False))
    is_bret_r2c4 = bool(wid in ("bret", "owen") and entry.get("grapple_r2c4"))
    sheet_path = os.path.join(assets_dir, entry["sheet"])
    b_raw = _extract_highres_3x5_cells(sheet_path, preserve_bright_green=keep_green)
    b0, b1, b2 = b_raw[0], b_raw[1], b_raw[2]

    idle_raw = b0[0]
    idle_h = idle_raw.get_height()
    p_wind_raw = b1[1]
    k_ext_raw = b1[3]
    grapple_raw = b2[4] if is_bret_r2c4 else b1[4]
    lift_raw = b2[0]
    fall_raw = b2[2]
    down_raw = b2[3]
    kneel_raw = b2[4]

    g_base = _scale_to_h(grapple_raw, idle_h)
    l_base = _scale_to_h(lift_raw, idle_h)
    pw_base = _scale_to_h(p_wind_raw, idle_h)
    k_base = _scale_to_h(k_ext_raw, idle_h)

    poses: dict[str, pygame.Surface] = {
        # Row 0 — Leaping Ground Drops (Elbow Drop & Knee Drop)
        "elbow_jump": _make_elbow_jump(l_base),
        "elbow_dive": _make_elbow_dive(pw_base, fall_raw),
        "elbow_impact": _make_elbow_impact(pw_base),
        "knee_drop_tuck": _make_knee_drop_tuck(g_base, k_ext_raw, idle_h),

        # Row 1 — Turnbuckle / Cage Perch & Aerial Dives
        "top_rope_ready": _rigid_pivot_pose(
            g_base,
            torso_deg=-15.0,
            lower_sy=0.72,
            width_sx=1.04,
            leg_spread=0.22,
            arm_extend=-0.04,
            upper_shift_xy=(0.0, 0.03),
        ),
        "dive_launch": _make_dive_launch(l_base),
        "dive_apex": _make_dive_apex(l_base),
        "dive_drop": _make_dive_drop(l_base),

        # Row 2 — Flying Dropkick, Knee Drop Impact & Downed Roll Dodge
        "dropkick": _make_dropkick(k_base),
        "knee_drop_land": _make_knee_drop_land(kneel_raw, g_base, is_bret_r2c4, idle_h),
        "roll_tuck": _make_roll_tuck(fall_raw, idle_h),
        "roll_belly": _make_roll_belly(down_raw),

        # Row 3 — Pinfall Cover, Hair Pull-Up & Steel Cage / Ladder Prop Climbing
        "pin_cover": _make_pin_cover(kneel_raw, g_base, is_bret_r2c4),
        "hair_pull_reach": _rigid_pivot_pose(
            g_base,
            torso_deg=-27.0,
            lower_sy=0.80,
            width_sx=1.03,
            leg_spread=0.20,
            arm_extend=0.16,
            upper_shift_xy=(0.0, 0.03),
        ),
        "climb_l": _make_climb_rung(l_base, side=1),
        "climb_belt_reach": _make_belt_reach(l_base),
    }

    sheet = pygame.Surface((SHEET_W, SHEET_H), pygame.SRCALPHA)
    sheet.fill((*CHROMA_GREEN, 255))

    pad_margin = 14
    max_cw = CELL_W - pad_margin * 2
    max_ch = CELL_H - pad_margin * 2
    grounded_keys = {
        "elbow_jump",
        "top_rope_ready",
        "knee_drop_land",
        "pin_cover",
        "hair_pull_reach",
        "climb_l",
        "climb_belt_reach",
    }

    for ridx, row_keys in enumerate(AERIAL_GROUND16_SHEET_KEYS):
        for cidx, key in enumerate(row_keys):
            spr = poses[key]
            sw, sh = spr.get_size()
            if sw > max_cw or sh > max_ch:
                fit = min(max_cw / float(max(1, sw)), max_ch / float(max(1, sh)))
                spr = _scale_xy(spr, fit, fit)
                sw, sh = spr.get_size()
            cell_x = cidx * CELL_W
            cell_y = ridx * CELL_H
            px = cell_x + (CELL_W - sw) // 2
            if key in grounded_keys:
                py = cell_y + CELL_H - pad_margin - sh
            else:
                py = cell_y + (CELL_H - sh) // 2
            sheet.blit(spr, (px, py))

    out_path = os.path.join(assets_dir, f"{wid}_aerial_ground16.png")
    rgb_out = pygame.Surface((SHEET_W, SHEET_H))
    rgb_out.fill(CHROMA_GREEN)
    rgb_out.blit(sheet, (0, 0))
    pygame.image.save(rgb_out, out_path)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Synthesize 16-Frame Ground, Aerial & Match-Prop sprite sheets.")
    parser.add_argument("--pilot", action="store_true", help="Generate the 4 pilot legends (hbk, macho, hogan, bret).")
    parser.add_argument("--all", action="store_true", help="Generate all 24 legends in ROSTER.")
    parser.add_argument("--ids", nargs="+", help="Explicit roster IDs to generate.")
    args = parser.parse_args()

    pygame.init()
    pygame.display.set_mode((1, 1))

    if args.all:
        targets = [e["id"] for e in ROSTER]
    elif args.ids:
        targets = list(args.ids)
    else:
        targets = list(PILOT_IDS)

    for wid in targets:
        out = synthesize_wrestler_aerial_ground16(wid, ASSETS)
        print(f"  [OK] {wid:10s} -> {os.path.basename(out)}")
    print(f"Synthesized {len(targets)} aerial_ground16 sheets cleanly!")


if __name__ == "__main__":
    main()
