"""Additive 48-Pose Critical-Damage Grapple Finisher v2 Native-Art Synthesizer (All 24 Wrestlers).

Generates strictly additive 6x8 chroma-green sheets (`assets/<id>_critical_grapple_v2.png`,
1792x1260, 224x210 px/cell) exclusively from each wrestler's own untouched `assets/*_firepro.png`
and `assets/*_aerial_ground16.png` sheets, preserving 100% character identity, palette, attire,
hair, facial hair, proportions, shading, outline thickness, and bright-green gear protection
(Mr. Perfect / John Cena). ZERO existing graphical files are modified.

Exact 6x8 layout (`CRITICAL_GRAPPLE_V2_KEYS`):
  Row 0 (Razor's Edge Attacker — 8 poses):
    cg_re_prep, cg_re_crouch_deep, cg_re_lift_rise, cg_re_hoist_hi,
    cg_re_crucifix_hold [cal=idle_h], cg_re_crucifix_flex, cg_re_release_drive, cg_re_impact_recoil
  Row 1 (Razor's Edge Defender Prep..Release — 8 poses):
    cg_vic_re_fold, cg_vic_re_inv_lift, cg_vic_re_rot_up, cg_vic_re_arms_open,
    cg_vic_re_crucifix_hold, cg_vic_re_crucifix_settle, cg_vic_re_tilt_release, cg_vic_re_desc_1
  Row 2 (Razor's Edge Def End [2] + Spear Attacker [6]):
    cg_vic_re_pre_imp, cg_vic_re_impact,
    cg_sp_crouch, cg_sp_coil, cg_sp_burst_1, cg_sp_contact_drive, cg_sp_fall_horiz, cg_sp_impact_low
  Row 3 (Spear Atk End [1] + Spear Defender [7]):
    cg_sp_kneel_sep,
    cg_vic_sp_exposed, cg_vic_sp_react, cg_vic_sp_fold_back, cg_vic_sp_lifted,
    cg_vic_sp_air_back, cg_vic_sp_pre_imp, cg_vic_sp_impact
  Row 4 (F5 Attacker [7] + F5 Def Prep [1]):
    cg_f5_prep_low, cg_f5_lift_mid, cg_f5_carry_hold, cg_f5_carry_settle,
    cg_f5_pivot_turn, cg_f5_spin_release, cg_f5_impact_low, cg_vic_f5_fold
  Row 5 (F5 Defender Lift..Prone — 8 poses):
    cg_vic_f5_lift_diag, cg_vic_f5_carry_horiz, cg_vic_f5_spin_1, cg_vic_f5_release_diag,
    cg_vic_f5_desc_1, cg_vic_f5_pre_imp, cg_vic_f5_impact, cg_vic_f5_prone

Usage:
  python src/critical_grapple_v2_synth.py --all
  python src/critical_grapple_v2_synth.py --ids bret perfect yokozuna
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
    _extract_highres_3x5_cells,
    _rigid_pivot_pose,
    _rotate_around_pivot,
    _scale_to_h,
    _scale_xy,
    _trim,
    _waist_x,
)
from medium_grapple_v2_synth import (
    _bend_supine_body,
    _compose_backward_fall,
)
from roster import ROSTER, ROSTER_BY_ID
from sprite_loader import _key_out_chroma_green_global

CELL_W = 224
CELL_H = 210
ROWS_N = 6
COLS_N = 8
SHEET_W = CELL_W * COLS_N  # 1792
SHEET_H = CELL_H * ROWS_N  # 1260

CRITICAL_GRAPPLE_V2_KEYS: tuple[tuple[str, ...], ...] = (
    ("cg_re_prep", "cg_re_crouch_deep", "cg_re_lift_rise", "cg_re_hoist_hi",
     "cg_re_crucifix_hold", "cg_re_crucifix_flex", "cg_re_release_drive", "cg_re_impact_recoil"),
    ("cg_vic_re_fold", "cg_vic_re_inv_lift", "cg_vic_re_rot_up", "cg_vic_re_arms_open",
     "cg_vic_re_crucifix_hold", "cg_vic_re_crucifix_settle", "cg_vic_re_tilt_release", "cg_vic_re_desc_1"),
    ("cg_vic_re_pre_imp", "cg_vic_re_impact",
     "cg_sp_crouch", "cg_sp_coil", "cg_sp_burst_1", "cg_sp_contact_drive", "cg_sp_fall_horiz", "cg_sp_impact_low"),
    ("cg_sp_kneel_sep",
     "cg_vic_sp_exposed", "cg_vic_sp_react", "cg_vic_sp_fold_back", "cg_vic_sp_lifted",
     "cg_vic_sp_air_back", "cg_vic_sp_pre_imp", "cg_vic_sp_impact"),
    ("cg_f5_prep_low", "cg_f5_lift_mid", "cg_f5_carry_hold", "cg_f5_carry_settle",
     "cg_f5_pivot_turn", "cg_f5_spin_release", "cg_f5_impact_low", "cg_vic_f5_fold"),
    ("cg_vic_f5_lift_diag", "cg_vic_f5_carry_horiz", "cg_vic_f5_spin_1", "cg_vic_f5_release_diag",
     "cg_vic_f5_desc_1", "cg_vic_f5_pre_imp", "cg_vic_f5_impact", "cg_vic_f5_prone"),
)


def _extract_4x4_cells(sheet_path: str, *, preserve_bright_green: bool = False) -> list[list[pygame.Surface]]:
    """Read-only extraction of 4x4 cells from untouched `assets/<id>_aerial_ground16.png`."""
    raw = pygame.image.load(sheet_path)
    keyed, sw, sh = _key_out_chroma_green_global(
        raw,
        strip_grid=False,
        preserve_bright_green=preserve_bright_green,
    )
    cw, ch = sw // 4, sh // 4
    grid: list[list[pygame.Surface]] = []
    for r in range(4):
        row: list[pygame.Surface] = []
        for c in range(4):
            cell = pygame.Surface((cw, ch), pygame.SRCALPHA)
            cell.blit(keyed, (0, 0), pygame.Rect(c * cw, r * ch, cw, ch))
            row.append(_clean_specks(_trim(cell)))
        grid.append(row)
    return grid


def _pack_6x8_sheet(grid: list[list[pygame.Surface]]) -> pygame.Surface:
    sheet = pygame.Surface((SHEET_W, SHEET_H), pygame.SRCALPHA)
    sheet.fill(CHROMA_GREEN)
    pad = 8
    max_w = CELL_W - pad * 2
    max_h = CELL_H - pad * 2
    for r in range(ROWS_N):
        for c in range(COLS_N):
            spr = grid[r][c]
            sw, sh = spr.get_size()
            if sw > max_w or sh > max_h:
                sc = min(max_w / float(max(1, sw)), max_h / float(max(1, sh)))
                spr = pygame.transform.smoothscale(
                    spr, (max(4, int(round(sw * sc))), max(4, int(round(sh * sc))))
                )
                sw, sh = spr.get_size()
            cx = c * CELL_W + (CELL_W - sw) // 2
            cy = r * CELL_H + (CELL_H - sh) // 2
            sheet.blit(spr, (cx, cy))
    return sheet


def _compose_crucifix_upright(
    lift_raw: pygame.Surface,
    idle_h: int,
    *,
    arm_out_deg: float = 54.0,
    overall_deg: float = 0.0,
    leg_len_sy: float = 1.00,
) -> pygame.Surface:
    """Dedicated Razor's Edge elevated upright wide-arm Crucifix (T-cross) silhouette!

    Builds directly from the wrestler's own raised-arm `lift_raw` (`b2[0]`) by pivoting BOTH
    raised arms cleanly outward horizontally at the deltoid shoulder joints while keeping the
    upright torso and straight elongated legs intact — zero stretched arms, zero seated curl,
    unmistakably distinct from Powerbomb!
    """
    src = _scale_to_h(lift_raw, int(round(idle_h * 0.96)))
    w, h = src.get_size()
    cx = _waist_x(src, 0.34, 0.56)

    # Locate exact deltoid shoulder centers so wide-arm crucifix pivots seamlessly into shoulder sockets!
    sh_y = int(round(h * 0.34))
    arm_cut_y = int(round(h * 0.44))
    head_clear_y = int(round(h * 0.29))
    sh_half = max(12, int(round(max(idle_h * 0.15, w * 0.19))))
    lx_cut = max(4, cx - sh_half)
    rx_cut = min(w - 4, cx + sh_half)

    # 1) Central upright torso + head + elongated legs (arms cropped cleanly outside shoulders)
    body = src.copy()
    if lx_cut > 0:
        body.fill((0, 0, 0, 0), pygame.Rect(0, 0, lx_cut, arm_cut_y))
    if rx_cut < w:
        body.fill((0, 0, 0, 0), pygame.Rect(rx_cut, 0, w - rx_cut, arm_cut_y))
    if abs(leg_len_sy - 1.0) > 0.01:
        body = _scale_xy(body, 1.0, leg_len_sy)

    # 2) Left arm (deltoid overlap below neck only — zero hair/head sliver above head_clear_y!)
    l_crop_x1 = min(w, lx_cut + max(6, int(idle_h * 0.06)))
    l_arm = pygame.Surface((max(8, l_crop_x1), max(8, arm_cut_y)), pygame.SRCALPHA)
    l_arm.blit(src, (0, 0), pygame.Rect(0, 0, l_crop_x1, arm_cut_y))
    if lx_cut < l_crop_x1:
        l_arm.fill((0, 0, 0, 0), pygame.Rect(max(0, lx_cut - 2), 0, l_crop_x1 - max(0, lx_cut - 2), head_clear_y))
    l_piv = (float(lx_cut + 2), float(min(arm_cut_y - 4, sh_y)))
    l_rot, (lp_x, lp_y) = _rotate_around_pivot(l_arm, l_piv, +arm_out_deg)

    # 3) Right arm (deltoid overlap below neck only — zero hair/head sliver above head_clear_y!)
    r_crop_x0 = max(0, rx_cut - max(6, int(idle_h * 0.06)))
    r_arm = pygame.Surface((max(8, w - r_crop_x0), max(8, arm_cut_y)), pygame.SRCALPHA)
    r_arm.blit(src, (0, 0), pygame.Rect(r_crop_x0, 0, w - r_crop_x0, arm_cut_y))
    r_inner_w = min(r_arm.get_width(), (rx_cut - r_crop_x0) + 2)
    if r_inner_w > 0:
        r_arm.fill((0, 0, 0, 0), pygame.Rect(0, 0, r_inner_w, head_clear_y))
    r_piv = (float(max(2, rx_cut - r_crop_x0 - 2)), float(min(arm_cut_y - 4, sh_y)))
    r_rot, (rp_x, rp_y) = _rotate_around_pivot(r_arm, r_piv, -arm_out_deg)

    cw = w + idle_h + 60
    ch = int(h * max(1.0, leg_len_sy)) + 80
    canvas = pygame.Surface((cw, ch), pygame.SRCALPHA)
    ox = (cw - w) // 2
    oy = (ch - body.get_height()) // 2

    # Seat rotated arms 5 px inward inside deltoid sockets, then draw torso over inner seam!
    inward = max(4, int(round(idle_h * 0.032)))
    canvas.blit(l_rot, (int(round(ox + lx_cut - lp_x + inward)), int(round(oy + sh_y - lp_y + 2))))
    canvas.blit(r_rot, (int(round(ox + rx_cut - rp_x - inward)), int(round(oy + sh_y - rp_y + 2))))
    canvas.blit(body, (ox, oy))

    out = _clean_specks(_trim(canvas))
    if abs(overall_deg) >= 0.5:
        out = _clean_specks(_trim(pygame.transform.rotozoom(out, overall_deg, 1.0).convert_alpha()))
    return out


def _bend_prone_body(
    prone_norm: pygame.Surface,
    *,
    arch_frac: float = 0.0,
    overall_deg: float = 0.0,
    width_sx: float = 1.0,
) -> pygame.Surface:
    """Articulate a wrestler's genuine face-down prone sprite (`roll_belly`) cleanly!

    Preserves face-down chest/stomach orientation (NEVER flips a back-down sprite):
      - `arch_frac < 0`: gentle across-the-shoulders fireman's carry drape (head & feet droop slightly)
      - `arch_frac > 0`: mat-impact face-down bounce compression (heels kick slightly upward)
      - `width_sx < 1.0`: subtle horizontal foreshortening during F5 rotational sweep!
    """
    src = prone_norm.copy()
    if abs(width_sx - 1.0) > 0.01:
        src = _scale_xy(src, width_sx, 1.0)
    w, h = src.get_size()
    if abs(arch_frac) > 0.005:
        pad_y = max(14, int(round(h * 0.55)))
        canvas = pygame.Surface((w, h + pad_y * 2), pygame.SRCALPHA)
        for x in range(w):
            # Normalized [-1..+1] across horizontal prone body length (head=left, feet=right)
            u = (x - w * 0.5) / max(1.0, w * 0.5)
            # Negative arch_frac -> center arches UP (draped over shoulders), ends droop DOWN!
            # Positive arch_frac -> center slams DOWN onto mat, head/heels kick UP!
            dy = int(round((-arch_frac) * (1.0 - u * u) * h * 0.85))
            canvas.blit(src, (x, pad_y + dy), pygame.Rect(x, 0, 1, h))
        out = _clean_specks(_trim(canvas))
    else:
        out = _clean_specks(_trim(src))
    if abs(overall_deg) >= 0.5:
        out = _clean_specks(_trim(pygame.transform.rotozoom(out, overall_deg, 1.0).convert_alpha()))
    return out


def synthesize_wrestler_critical_grapple_v2(wid: str, assets_dir: str = ASSETS) -> str:
    """Generate `assets/<wid>_critical_grapple_v2.png` (6x8, 1792x1260) for wrestler `wid`."""
    entry = ROSTER_BY_ID[wid]
    keep_green = bool(entry.get("preserve_bright_green", False))
    sheet_path = os.path.join(assets_dir, entry["sheet"])
    ag_path = os.path.join(assets_dir, f"{wid}_aerial_ground16.png")

    b_raw = _extract_highres_3x5_cells(sheet_path, preserve_bright_green=keep_green)
    b0, b1, b2 = b_raw[0], b_raw[1], b_raw[2]
    ag = _extract_4x4_cells(ag_path, preserve_bright_green=keep_green)

    idle_raw = b0[0]
    idle_h = idle_raw.get_height()
    walk_raw = b0[2]
    grapple_raw = b2[4] if (wid in ("bret", "owen") and entry.get("grapple_r2c4")) else b1[4]
    lift_raw = b2[0]
    hit_raw = b2[1]
    down_raw = b2[3]

    # Genuine untouched aerial_ground16 source cells (read-only!)
    ag_elbow_dive = ag[0][1]
    ag_elbow_impact = ag[0][2]
    ag_dive_drop = ag[1][3]
    ag_roll_belly = ag[2][3]   # Genuine face-down prone body!
    ag_pin_cover = ag[3][0]

    i_base = _scale_to_h(idle_raw, idle_h)
    g_base = _scale_to_h(grapple_raw, idle_h)
    l_base = _scale_to_h(lift_raw, idle_h)
    h_base = _scale_to_h(hit_raw, idle_h)
    w_base = _scale_to_h(walk_raw, idle_h)

    dw, dh = down_raw.get_size()
    if dw < idle_h * 0.76:
        sc_d = (idle_h * 0.96) / max(1.0, float(dw))
        down_norm = _scale_xy(down_raw, sc_d, sc_d)
    else:
        down_norm = down_raw.copy()

    # Normalize genuine face-down prone (`roll_belly`) to match exact supine body length!
    pw, ph = ag_roll_belly.get_size()
    target_prone_w = max(int(round(idle_h * 0.96)), down_norm.get_width())
    sc_p = float(target_prone_w) / float(max(1, pw))
    prone_norm = _scale_xy(ag_roll_belly, sc_p, sc_p)

    # =========================================================================
    # A (CRITICAL) — RAZOR'S EDGE (18 DEDICATED POSES: 8 ATK + 10 DEF)
    #                Iconic Standing Release Crucifix Powerbomb!
    # =========================================================================
    cg_re_prep = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-16.0, lower_sy=0.82, width_sx=1.04, leg_spread=0.26, arm_extend=0.06, waist_frac=0.52,
    ))
    cg_re_crouch_deep = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-28.0, lower_sy=0.66, width_sx=1.08, leg_spread=0.36, arm_extend=0.04, waist_frac=0.52, upper_shift_xy=(0.0, 0.04),
    ))
    cg_re_lift_rise = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-4.0, lower_sy=0.88, width_sx=1.05, leg_spread=0.24, arm_extend=-0.08, waist_frac=0.52,
    ))
    cg_re_hoist_hi = _clean_specks(_rigid_pivot_pose(
        l_base, torso_deg=5.0, lower_sy=0.96, width_sx=1.04, leg_spread=0.22, waist_frac=0.50,
    ))
    # Calibration cell Row 0 Col 4 locked strictly to exact idle_h!
    cg_re_crucifix_hold = _scale_to_h(
        _clean_specks(_rigid_pivot_pose(
            l_base, torso_deg=0.0, lower_sy=1.00, width_sx=1.05, leg_spread=0.28, waist_frac=0.50,
        )),
        idle_h,
    )
    cg_re_crucifix_flex = _clean_specks(_rigid_pivot_pose(
        l_base, torso_deg=-4.0, lower_sy=0.91, width_sx=1.07, leg_spread=0.32, waist_frac=0.50, upper_shift_xy=(0.0, 0.02),
    ))
    cg_re_release_drive = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-30.0, lower_sy=0.74, width_sx=1.06, leg_spread=0.34, arm_extend=0.26, waist_frac=0.52, upper_shift_xy=(0.0, 0.04),
    ))
    cg_re_impact_recoil = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-18.0, lower_sy=0.80, width_sx=1.05, leg_spread=0.30, arm_extend=0.16, waist_frac=0.52, upper_shift_xy=(0.0, 0.02),
    ))

    # Defender Razor's Edge: fold -> inverted hoist -> WIDE-ARM UPRIGHT CRUCIFIX -> explosive back-down slam!
    cg_vic_re_fold = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-32.0, lower_sy=0.82, leg_spread=0.22, waist_frac=0.52,
    ))
    cg_vic_re_inv_lift = _bend_supine_body(down_norm, knee_bend_deg=-26.0, arch_frac=-0.04, overall_deg=118.0)
    cg_vic_re_rot_up = _bend_supine_body(down_norm, knee_bend_deg=-30.0, arch_frac=0.04, overall_deg=68.0)
    cg_vic_re_arms_open = _compose_crucifix_upright(lift_raw, idle_h, arm_out_deg=24.0, overall_deg=6.0, leg_len_sy=0.98)
    cg_vic_re_crucifix_hold = _compose_crucifix_upright(lift_raw, idle_h, arm_out_deg=44.0, overall_deg=0.0, leg_len_sy=1.02)
    cg_vic_re_crucifix_settle = _compose_crucifix_upright(lift_raw, idle_h, arm_out_deg=39.0, overall_deg=-4.0, leg_len_sy=1.00)
    cg_vic_re_tilt_release = _compose_crucifix_upright(lift_raw, idle_h, arm_out_deg=34.0, overall_deg=26.0, leg_len_sy=0.98)
    cg_vic_re_desc_1 = _bend_supine_body(down_norm, knee_bend_deg=20.0, arch_frac=0.10, overall_deg=38.0)
    cg_vic_re_pre_imp = _bend_supine_body(down_norm, knee_bend_deg=26.0, arch_frac=0.08, overall_deg=10.0)
    cg_vic_re_impact = _bend_supine_body(down_norm, knee_bend_deg=42.0, arch_frac=0.24, torso_tilt_deg=-8.0, overall_deg=0.0)

    # =========================================================================
    # B (CRITICAL) — SPEAR (14 DEDICATED POSES: 7 ATK + 7 DEF)
    #                Explosive Short-Range Front-Grapple Tackle!
    # =========================================================================
    cg_sp_crouch = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-22.0, lower_sy=0.74, width_sx=1.05, leg_spread=0.28, arm_extend=-0.04, waist_frac=0.52,
    ))
    cg_sp_coil = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-34.0, lower_sy=0.64, width_sx=1.08, leg_spread=0.38, arm_extend=-0.10, waist_frac=0.52, upper_shift_xy=(0.0, 0.04),
    ))
    cg_sp_burst_1 = _clean_specks(_rigid_pivot_pose(
        w_base, torso_deg=-36.0, lower_sy=0.80, width_sx=1.06, leg_spread=0.40, arm_extend=0.20, waist_frac=0.52,
    ))
    # Horizontal shoulder-first diving tackle from own untouched aerial_ground16 elbow_dive / elbow_impact!
    sp_dive_norm = _scale_to_h(ag_elbow_dive, int(round(idle_h * 0.72)))
    cg_sp_contact_drive = _clean_specks(_trim(pygame.transform.rotozoom(sp_dive_norm, 6.0, 1.0).convert_alpha()))
    cg_sp_fall_horiz = _clean_specks(_trim(pygame.transform.rotozoom(sp_dive_norm, -6.0, 1.0).convert_alpha()))
    cg_sp_impact_low = _clean_specks(_scale_to_h(ag_elbow_impact, int(round(idle_h * 0.62))))
    cg_sp_kneel_sep = _clean_specks(_scale_to_h(ag_pin_cover, int(round(idle_h * 0.66))))

    # Defender Spear: exposed -> brief react -> dramatic torso fold-back on contact -> airborne -> back impact!
    cg_vic_sp_exposed = _clean_specks(_rigid_pivot_pose(
        i_base, torso_deg=4.0, lower_sy=0.98, leg_spread=0.14, waist_frac=0.52,
    ))
    cg_vic_sp_react = _clean_specks(_rigid_pivot_pose(
        h_base, torso_deg=12.0, lower_sy=0.94, leg_spread=0.18, waist_frac=0.52,
    ))
    cg_vic_sp_fold_back = _clean_specks(_rigid_pivot_pose(
        h_base, torso_deg=32.0, lower_sy=0.88, leg_spread=0.24, waist_frac=0.52,
    ))
    cg_vic_sp_lifted = _compose_backward_fall(h_base, fall_deg=52.0, knee_soften=0.84)
    cg_vic_sp_air_back = _bend_supine_body(down_norm, knee_bend_deg=34.0, arch_frac=0.16, overall_deg=24.0)
    cg_vic_sp_pre_imp = _bend_supine_body(down_norm, knee_bend_deg=24.0, arch_frac=0.10, overall_deg=7.0)
    cg_vic_sp_impact = _bend_supine_body(down_norm, knee_bend_deg=44.0, arch_frac=0.24, torso_tilt_deg=-8.0, overall_deg=0.0)

    # =========================================================================
    # X (CRITICAL) — F5 (16 DEDICATED POSES: 7 ATK + 9 DEF)
    #                Rotational Fireman's Carry Facebuster -> Face-Down Prone!
    # =========================================================================
    cg_f5_prep_low = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-26.0, lower_sy=0.70, width_sx=1.06, leg_spread=0.34, arm_extend=-0.06, waist_frac=0.52, upper_shift_xy=(0.0, 0.04),
    ))
    cg_f5_lift_mid = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-10.0, lower_sy=0.86, width_sx=1.05, leg_spread=0.26, arm_extend=-0.12, waist_frac=0.52,
    ))
    cg_f5_carry_hold = _clean_specks(_rigid_pivot_pose(
        l_base, torso_deg=0.0, lower_sy=0.96, width_sx=1.06, leg_spread=0.24, waist_frac=0.50,
    ))
    cg_f5_carry_settle = _clean_specks(_rigid_pivot_pose(
        l_base, torso_deg=-3.0, lower_sy=0.89, width_sx=1.08, leg_spread=0.28, waist_frac=0.50, upper_shift_xy=(0.0, 0.02),
    ))
    cg_f5_pivot_turn = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=10.0, lower_sy=0.88, width_sx=1.06, leg_spread=0.30, arm_extend=0.08, waist_frac=0.52,
    ))
    cg_f5_spin_release = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-20.0, lower_sy=0.80, width_sx=1.06, leg_spread=0.36, arm_extend=0.26, waist_frac=0.52, upper_shift_xy=(0.0, 0.02),
    ))
    cg_f5_impact_low = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-28.0, lower_sy=0.72, width_sx=1.05, leg_spread=0.34, arm_extend=0.14, waist_frac=0.52, upper_shift_xy=(0.0, 0.04),
    ))

    # Defender F5: genuine face-down prone fireman's carry -> rotational sweep -> face-down impact & prone state!
    cg_vic_f5_fold = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-28.0, lower_sy=0.84, leg_spread=0.22, waist_frac=0.52,
    ))
    cg_vic_f5_lift_diag = _bend_prone_body(prone_norm, arch_frac=-0.04, overall_deg=-30.0)
    cg_vic_f5_carry_horiz = _bend_prone_body(prone_norm, arch_frac=-0.09, overall_deg=0.0)
    cg_vic_f5_spin_1 = _bend_prone_body(prone_norm, arch_frac=0.06, overall_deg=12.0, width_sx=0.90)
    f5_drop_norm = _scale_to_h(ag_dive_drop, int(round(idle_h * 0.68)))
    cg_vic_f5_release_diag = _clean_specks(_trim(pygame.transform.rotozoom(f5_drop_norm, -12.0, 1.0).convert_alpha()))
    cg_vic_f5_desc_1 = _bend_prone_body(prone_norm, arch_frac=0.12, overall_deg=-18.0)
    cg_vic_f5_pre_imp = _bend_prone_body(prone_norm, arch_frac=0.08, overall_deg=-6.0)
    cg_vic_f5_impact = _bend_prone_body(prone_norm, arch_frac=0.22, overall_deg=0.0)
    cg_vic_f5_prone = _bend_prone_body(prone_norm, arch_frac=0.0, overall_deg=0.0)

    grid = [
        [cg_re_prep, cg_re_crouch_deep, cg_re_lift_rise, cg_re_hoist_hi,
         cg_re_crucifix_hold, cg_re_crucifix_flex, cg_re_release_drive, cg_re_impact_recoil],
        [cg_vic_re_fold, cg_vic_re_inv_lift, cg_vic_re_rot_up, cg_vic_re_arms_open,
         cg_vic_re_crucifix_hold, cg_vic_re_crucifix_settle, cg_vic_re_tilt_release, cg_vic_re_desc_1],
        [cg_vic_re_pre_imp, cg_vic_re_impact,
         cg_sp_crouch, cg_sp_coil, cg_sp_burst_1, cg_sp_contact_drive, cg_sp_fall_horiz, cg_sp_impact_low],
        [cg_sp_kneel_sep,
         cg_vic_sp_exposed, cg_vic_sp_react, cg_vic_sp_fold_back, cg_vic_sp_lifted,
         cg_vic_sp_air_back, cg_vic_sp_pre_imp, cg_vic_sp_impact],
        [cg_f5_prep_low, cg_f5_lift_mid, cg_f5_carry_hold, cg_f5_carry_settle,
         cg_f5_pivot_turn, cg_f5_spin_release, cg_f5_impact_low, cg_vic_f5_fold],
        [cg_vic_f5_lift_diag, cg_vic_f5_carry_horiz, cg_vic_f5_spin_1, cg_vic_f5_release_diag,
         cg_vic_f5_desc_1, cg_vic_f5_pre_imp, cg_vic_f5_impact, cg_vic_f5_prone],
    ]
    out_sheet = _pack_6x8_sheet(grid)
    out_path = os.path.join(assets_dir, f"{wid}_critical_grapple_v2.png")
    pygame.image.save(out_sheet, out_path)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Synthesize additive 48-pose Critical-Damage Finisher v2 sheets.")
    parser.add_argument("--all", action="store_true", help="Synthesize all 24 wrestlers")
    parser.add_argument("--ids", nargs="+", help="Specific wrestler IDs")
    args = parser.parse_args()

    pygame.init()
    pygame.display.set_mode((1, 1))

    targets = args.ids if args.ids else [r["id"] for r in ROSTER]
    for idx, wid in enumerate(targets, 1):
        out_p = synthesize_wrestler_critical_grapple_v2(wid, ASSETS)
        print(f"[{idx:02d}/{len(targets):02d}] Generated {os.path.basename(out_p)}")


if __name__ == "__main__":
    main()
