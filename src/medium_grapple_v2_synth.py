"""Additive 42-Pose Medium-Damage Grapple v2 Native-Art Synthesizer (All 24 Wrestlers).

Generates non-destructive additive 6x7 chroma-green sheets (`assets/<id>_medium_grapple_v2.png`,
1568x1260) directly from each wrestler's untouched original `assets/*_firepro.png` sheet,
preserving 100% character palette, gear, hair, facial hair, proportions, shading, outline weight,
and bright-green gear protection (Mr. Perfect / John Cena). ZERO existing files are modified.

Exact 6x7 layout (`MEDIUM_GRAPPLE_V2_KEYS`):
  Row 0 (Vertical Suplex Attacker Lift & Fall):
    mg_sup_crouch, mg_sup_lift_mid, mg_sup_apex, mg_sup_fall_1, mg_sup_fall_2, mg_sup_fall_3, mg_sup_impact
  Row 1 (Vertical Suplex Attacker Roll + Defender Ascent & Descent):
    mg_sup_roll, mg_vic_sup_toeoff, mg_vic_sup_diag_up, mg_vic_sup_near_inv, mg_vic_sup_inverted, mg_vic_sup_desc_1, mg_vic_sup_desc_2
  Row 2 (Vertical Suplex Descent 3 + Piledriver Attacker Crouch..Drop):
    mg_vic_sup_desc_3, mg_pd_wide_crouch, mg_pd_lift_mid, mg_pd_apex_hold, mg_pd_drop_1, mg_pd_drop_2, mg_pd_drop_3
  Row 3 (Piledriver Attacker Impact..Turn + Defender Setup..Apex):
    mg_pd_sit_impact, mg_pd_sit_release, mg_pd_turn_hand, mg_vic_pd_folded, mg_vic_pd_toeoff, mg_vic_pd_diag_inv, mg_vic_pd_inverted
  Row 4 (Piledriver Defender Drop..Back Roll + Headbutt Attacker Grip..Cock):
    mg_vic_pd_drop, mg_vic_pd_impact, mg_vic_pd_tip_away, mg_vic_pd_roll_out, mg_vic_pd_back_roll, mg_hb_grip, mg_hb_cock
  Row 5 (Headbutt Attacker Lunge..Recoil + Defender Held..Stagger):
    mg_hb_lunge, mg_hb_contact, mg_hb_recoil, mg_vic_hb_held, mg_vic_hb_impact, mg_vic_hb_stagger_1, mg_vic_hb_stagger_2

Usage:
  python src/medium_grapple_v2_synth.py --all
  python src/medium_grapple_v2_synth.py --ids bret hbk hogan yokozuna perfect
"""

from __future__ import annotations

import argparse
import math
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
    _compose_piledriver_sit,
    _extract_highres_3x5_cells,
    _rigid_pivot_pose,
    _rotate_around_pivot,
    _scale_to_h,
    _scale_xy,
    _trim,
    _waist_x,
)
from roster import ROSTER, ROSTER_BY_ID

CELL_W = 224
CELL_H = 210
ROWS_N = 6
COLS_N = 7
SHEET_W = CELL_W * COLS_N  # 1568 (<= 1600 -> zero downscale in _slice_grid_raw!)
SHEET_H = CELL_H * ROWS_N  # 1260

MEDIUM_GRAPPLE_V2_KEYS: tuple[tuple[str, ...], ...] = (
    ("mg_sup_crouch", "mg_sup_lift_mid", "mg_sup_apex", "mg_sup_fall_1", "mg_sup_fall_2", "mg_sup_fall_3", "mg_sup_impact"),
    ("mg_sup_roll", "mg_vic_sup_toeoff", "mg_vic_sup_diag_up", "mg_vic_sup_near_inv", "mg_vic_sup_inverted", "mg_vic_sup_desc_1", "mg_vic_sup_desc_2"),
    ("mg_vic_sup_desc_3", "mg_pd_wide_crouch", "mg_pd_lift_mid", "mg_pd_apex_hold", "mg_pd_drop_1", "mg_pd_drop_2", "mg_pd_drop_3"),
    ("mg_pd_sit_impact", "mg_pd_sit_release", "mg_pd_turn_hand", "mg_vic_pd_folded", "mg_vic_pd_toeoff", "mg_vic_pd_diag_inv", "mg_vic_pd_inverted"),
    ("mg_vic_pd_drop", "mg_vic_pd_impact", "mg_vic_pd_tip_away", "mg_vic_pd_roll_out", "mg_vic_pd_back_roll", "mg_hb_grip", "mg_hb_cock"),
    ("mg_hb_lunge", "mg_hb_contact", "mg_hb_recoil", "mg_vic_hb_held", "mg_vic_hb_impact", "mg_vic_hb_stagger_1", "mg_vic_hb_stagger_2"),
)


def _bend_supine_body(
    down_norm: pygame.Surface,
    *,
    knee_bend_deg: float = 0.0,
    arch_frac: float = 0.0,
    torso_tilt_deg: float = 0.0,
    overall_deg: float = 0.0,
    scale_mul: float = 1.0,
) -> pygame.Surface:
    """Articulate a supine body (`down_norm`: head LEFT, hips CENTER, legs RIGHT) with real knee/hip bend
    and spine contour before placing it at its target choreography orientation.

    Produces anatomically authentic airborne/inverted poses with bent knees, arched spines, and intact
    character attire/faces — never flat rigid standing-sprite rotation!
    """
    w, h = down_norm.get_size()
    # 1) Optional subtle parabolic spinal arch/flex across full body
    if abs(arch_frac) >= 0.01:
        arch_px = int(round(h * arch_frac))
        pad = abs(arch_px) + 12
        arched = pygame.Surface((w, h + pad * 2), pygame.SRCALPHA)
        mid = w * 0.5
        for x in range(w):
            nx = (x - mid) / max(1.0, mid)
            dy = int(round(-arch_px * (1.0 - nx * nx)))
            arched.blit(down_norm, (x, pad + dy), pygame.Rect(x, 0, 1, h))
        body = _trim(arched)
    else:
        body = down_norm.copy()

    bw, bh = body.get_size()
    # 2) Optional hip/knee articulation split (left 58% = head+torso+hips, right 42% = thighs/knees/boots)
    if abs(knee_bend_deg) >= 1.0 or abs(torso_tilt_deg) >= 1.0:
        hip_x = int(bw * 0.56)
        ov = max(8, int(bw * 0.06))
        left_w = min(bw, hip_x + ov)
        right_x0 = max(0, hip_x - ov)
        right_w = bw - right_x0

        left_part = pygame.Surface((left_w, bh), pygame.SRCALPHA)
        left_part.blit(body, (0, 0), pygame.Rect(0, 0, left_w, bh))
        right_part = pygame.Surface((right_w, bh), pygame.SRCALPHA)
        right_part.blit(body, (0, 0), pygame.Rect(right_x0, 0, right_w, bh))

        # Taper overlapping seam softly so knees/hips join organically without a seam step
        pivot_y = float(bh) * 0.54
        lp_rot, (lpx, lpy) = _rotate_around_pivot(left_part, (float(hip_x), pivot_y), torso_tilt_deg)
        rp_rot, (rpx, rpy) = _rotate_around_pivot(right_part, (float(hip_x - right_x0), pivot_y), knee_bend_deg)

        cw = lp_rot.get_width() + rp_rot.get_width() + 80
        ch = max(lp_rot.get_height(), rp_rot.get_height()) + 80
        comp = pygame.Surface((cw, ch), pygame.SRCALPHA)
        ax, ay = cw // 2, ch // 2
        comp.blit(rp_rot, (int(round(ax - rpx)), int(round(ay - rpy))))
        comp.blit(lp_rot, (int(round(ax - lpx)), int(round(ay - lpy))))
        body = _trim(comp)

    if abs(overall_deg) >= 0.5 or abs(scale_mul - 1.0) >= 0.005:
        body = _trim(pygame.transform.rotozoom(body, overall_deg, scale_mul).convert_alpha())
    return _clean_specks(body)


def _compose_seated_piledriver_variant(
    grapple_raw: pygame.Surface,
    down_raw: pygame.Surface,
    idle_h: int,
    *,
    torso_deg: float = 3.0,
    arm_extend: float = 0.0,
    leg_lift_deg: float = 0.0,
    seat_squish_y: float = 1.0,
) -> pygame.Surface:
    """Dedicated front-facing seated Piledriver pose family (drop -> seated impact -> hand release!)."""
    g = _scale_to_h(grapple_raw, int(round(idle_h * 0.95)))
    if abs(arm_extend) >= 0.01:
        g = _rigid_pivot_pose(g, torso_deg=0.0, lower_sy=1.0, arm_extend=arm_extend, waist_frac=0.52)
    gw, gh = g.get_size()
    g_wx = _waist_x(g)

    dw, dh = down_raw.get_size()
    if dw < idle_h * 0.72:
        sc = (idle_h * 0.92) / max(1.0, float(dw))
        d_src = _scale_xy(down_raw, sc, sc)
    else:
        d_src = down_raw.copy()
    dw, dh = d_src.get_size()
    hip_cut_x = int(dw * 0.52)
    legs_raw = pygame.Surface((dw - hip_cut_x, dh), pygame.SRCALPHA)
    legs_raw.blit(d_src, (0, 0), pygame.Rect(hip_cut_x, 0, dw - hip_cut_x, dh))
    lrw, lrh = legs_raw.get_size()
    legs_raw.fill((0, 0, 0, 0), pygame.Rect(0, int(lrh * 0.76), int(lrw * 0.34), lrh - int(lrh * 0.76)))
    legs = _clean_specks(_trim(_scale_xy(legs_raw, 0.98, 0.90)))
    if abs(leg_lift_deg) >= 0.5:
        legs = _trim(pygame.transform.rotozoom(legs, leg_lift_deg, 1.0).convert_alpha())
    lw, lh = legs.get_size()

    upper_h = int(gh * 0.61)
    up_crop = pygame.Surface((gw, upper_h), pygame.SRCALPHA)
    up_crop.blit(g, (0, 0), pygame.Rect(0, 0, gw, upper_h))
    seat_y0 = int(gh * 0.54)
    for y in range(seat_y0, upper_h):
        t = (y - seat_y0) / float(max(1, upper_h - seat_y0))
        hw = max(16.0, gw * (0.28 - 0.06 * t))
        x_lo = max(0, int(round(g_wx - hw)))
        x_hi = min(gw, int(round(g_wx + hw * 1.15)))
        if x_lo > 0:
            up_crop.fill((0, 0, 0, 0), pygame.Rect(0, y, x_lo, 1))
        if x_hi < gw:
            up_crop.fill((0, 0, 0, 0), pygame.Rect(x_hi, y, gw - x_hi, 1))
    if abs(seat_squish_y - 1.0) >= 0.01:
        up_crop = _scale_xy(up_crop, 1.03, seat_squish_y)
    up_rot, (up_px, up_py) = _rotate_around_pivot(
        up_crop, (float(g_wx), float(up_crop.get_height() - 4)), torso_deg
    )

    cw = max(gw, lw) + 128
    ch = up_rot.get_height() + lh + 72
    canvas = pygame.Surface((cw, ch), pygame.SRCALPHA)
    hip_x = cw // 2 - int(lw * 0.14)
    seat_bottom_y = up_rot.get_height() + 26

    canvas.blit(legs, (hip_x - int(lw * 0.06), seat_bottom_y - lh))
    canvas.blit(up_rot, (int(round(hip_x - up_px)), seat_bottom_y - up_rot.get_height()))
    if abs(leg_lift_deg) < 2.0:
        canvas.fill((0, 0, 0, 0), pygame.Rect(0, seat_bottom_y, cw, ch - seat_bottom_y))
    return _clean_specks(_trim(canvas))


def _compose_headbutt_pose(
    src_pose: pygame.Surface,
    idle_h: int,
    *,
    torso_deg: float,
    lower_sy: float = 0.94,
    leg_spread: float = 0.18,
    arm_extend: float = 0.04,
    upper_shift_xy: tuple[float, float] = (0.0, 0.0),
) -> pygame.Surface:
    """Author crisp rigid-pivot torso & neck headbutt pose (ZERO horizontal face scanline smear!)."""
    return _clean_specks(_rigid_pivot_pose(
        src_pose,
        torso_deg=torso_deg,
        lower_sy=lower_sy,
        width_sx=1.02,
        leg_spread=leg_spread,
        arm_extend=arm_extend,
        waist_frac=0.52,
        upper_shift_xy=upper_shift_xy,
    ))


def _compose_sup_impact_recoil(down_norm: pygame.Surface) -> pygame.Surface:
    """Attacker Vertical Suplex back-landing recoil: back flat on canvas with knees flexed upward."""
    return _bend_supine_body(
        down_norm,
        knee_bend_deg=26.0,   # Knees bend/flex upward on mat impact!
        arch_frac=0.14,
        torso_tilt_deg=-6.0,  # Slight shoulder recoil
        overall_deg=0.0,
    )


def _compose_sup_side_roll(down_norm: pygame.Surface, getup_raw: pygame.Surface, idle_h: int) -> pygame.Surface:
    """Attacker rolling onto side & planting arm toward mat to transition cleanly into getup_knee."""
    gu = _scale_to_h(getup_raw, int(round(idle_h * 0.78)))
    rot = _rigid_pivot_pose(gu, torso_deg=-26.0, lower_sy=0.72, leg_spread=0.20, arm_extend=0.12, waist_frac=0.52, upper_shift_xy=(0.0, 0.03))
    tilted = _trim(pygame.transform.rotozoom(rot, 18.0, 0.96).convert_alpha())
    return _clean_specks(tilted)


def _compose_backward_fall(
    base_pose: pygame.Surface,
    fall_deg: float,
    knee_soften: float = 0.92,
) -> pygame.Surface:
    """Authored backward suplex fall intermediate with spine arch and softened knees."""
    pre = _rigid_pivot_pose(
        base_pose,
        torso_deg=min(24.0, fall_deg * 0.30),
        lower_sy=knee_soften,
        leg_spread=0.16,
        arm_extend=-0.06,
        waist_frac=0.52,
    )
    rot = _trim(pygame.transform.rotozoom(pre, fall_deg, 0.98).convert_alpha())
    return _clean_specks(rot)


def _pack_6x7_sheet(cells: list[list[pygame.Surface]]) -> pygame.Surface:
    """Pack 6x7 pose surfaces cleanly centered onto uniform CHROMA_GREEN (1568x1260) sheet."""
    sheet = pygame.Surface((SHEET_W, SHEET_H))
    sheet.fill(CHROMA_GREEN)
    margin_x, margin_y = 12, 12
    max_w = CELL_W - margin_x * 2
    max_h = CELL_H - margin_y * 2
    for r in range(ROWS_N):
        for c in range(COLS_N):
            spr = _trim(cells[r][c])
            sw, sh = spr.get_size()
            if sw > max_w or sh > max_h:
                sc = min(max_w / float(max(1, sw)), max_h / float(max(1, sh)))
                spr = pygame.transform.smoothscale(
                    spr, (max(4, int(round(sw * sc))), max(4, int(round(sh * sc))))
                ).convert_alpha()
                sw, sh = spr.get_size()
            cx = c * CELL_W + (CELL_W - sw) // 2
            cy = r * CELL_H + CELL_H - margin_y - sh
            sheet.blit(spr, (cx, cy))
    return sheet


def synthesize_wrestler_medium_grapple_v2(wid: str, assets_dir: str = ASSETS) -> str:
    """Generate `assets/<wid>_medium_grapple_v2.png` (6x7, 1568x1260) for wrestler `wid`."""
    entry = ROSTER_BY_ID[wid]
    keep_green = bool(entry.get("preserve_bright_green", False))
    sheet_path = os.path.join(assets_dir, entry["sheet"])
    b_raw = _extract_highres_3x5_cells(sheet_path, preserve_bright_green=keep_green)
    b0, b1, b2 = b_raw[0], b_raw[1], b_raw[2]

    idle_raw = b0[0]
    idle_h = idle_raw.get_height()
    walk_raw = b0[2]
    grapple_raw = b2[4] if (wid in ("bret", "owen") and entry.get("grapple_r2c4")) else b1[4]
    lift_raw = b2[0]
    hit_raw = b2[1]
    down_raw = b2[3]
    # Bret/Owen have dual lockup in b1[4], so use single-wrestler b2[4] for kneeling/roll recovery!
    getup_raw = b2[4]

    i_base = _scale_to_h(idle_raw, idle_h)
    g_base = _scale_to_h(grapple_raw, idle_h)
    l_base = _scale_to_h(lift_raw, idle_h)
    h_base = _scale_to_h(hit_raw, idle_h)
    w_base = _scale_to_h(walk_raw, idle_h)

    # Normalize down_raw horizontal span consistently relative to idle_h across all 24 wrestlers
    dw, dh = down_raw.get_size()
    if dw < idle_h * 0.76:
        sc_d = (idle_h * 0.96) / max(1.0, float(dw))
        down_norm = _scale_xy(down_raw, sc_d, sc_d)
    else:
        down_norm = down_raw.copy()

    # =========================================================================
    # A — VERTICAL SUPLEX (15 DEDICATED POSES: 8 ATTACKER + 7 DEFENDER)
    # =========================================================================
    # Attacker: deep facelock preload -> rising lift -> upright apex -> 3 backward falls -> impact -> roll
    mg_sup_crouch = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-18.0, lower_sy=0.72, width_sx=1.05, leg_spread=0.28, arm_extend=0.06, waist_frac=0.52,
    ))
    mg_sup_lift_mid = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=10.0, lower_sy=0.92, width_sx=1.03, leg_spread=0.20, arm_extend=-0.10, waist_frac=0.50,
    ))
    # Reference upright calibration pose (Row 0 Col 2 locked tightly to idle_h!)
    mg_sup_apex = _scale_to_h(
        _clean_specks(_rigid_pivot_pose(
            l_base, torso_deg=12.0, lower_sy=0.98, width_sx=1.00, leg_spread=0.14, waist_frac=0.50,
        )),
        idle_h,
    )
    mg_sup_fall_1 = _compose_backward_fall(l_base, fall_deg=26.0, knee_soften=0.92)
    mg_sup_fall_2 = _compose_backward_fall(l_base, fall_deg=54.0, knee_soften=0.88)
    mg_sup_fall_3 = _compose_backward_fall(l_base, fall_deg=78.0, knee_soften=0.84)
    mg_sup_impact = _compose_sup_impact_recoil(down_norm)
    mg_sup_roll = _compose_sup_side_roll(down_norm, getup_raw, idle_h)

    # Defender (rendered facing L via vic_same_facing=False, so canonical R mirrors horizontally!):
    # Smooth continuous arc: toe-off -> diagonal up -> near-inverted -> FULL 180 INVERTED -> 3 descent angles!
    mg_vic_sup_toeoff = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-38.0, lower_sy=0.82, leg_spread=0.20, arm_extend=-0.12, waist_frac=0.52,
    ))
    mg_vic_sup_toeoff = _clean_specks(_trim(pygame.transform.rotozoom(mg_vic_sup_toeoff, -22.0, 0.96).convert_alpha()))
    mg_vic_sup_diag_up = _bend_supine_body(down_norm, knee_bend_deg=-24.0, arch_frac=-0.08, overall_deg=142.0)
    mg_vic_sup_near_inv = _bend_supine_body(down_norm, knee_bend_deg=-12.0, arch_frac=0.06, overall_deg=114.0)
    # Full vertical inverted apex (head down, costume/face preserved, straight-relaxed legs skyward!)
    mg_vic_sup_inverted = _bend_supine_body(down_norm, knee_bend_deg=-6.0, arch_frac=0.08, overall_deg=90.0)
    mg_vic_sup_desc_1 = _bend_supine_body(down_norm, knee_bend_deg=8.0, arch_frac=0.12, overall_deg=66.0)
    mg_vic_sup_desc_2 = _bend_supine_body(down_norm, knee_bend_deg=14.0, arch_frac=0.14, overall_deg=40.0)
    mg_vic_sup_desc_3 = _bend_supine_body(down_norm, knee_bend_deg=18.0, arch_frac=0.10, overall_deg=16.0)

    # =========================================================================
    # B — PILEDRIVER (18 DEDICATED POSES: 9 ATTACKER + 9 DEFENDER)
    #     Classic seated front-facing variant, visually distinct from Suplex!
    # =========================================================================
    mg_pd_wide_crouch = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-28.0, lower_sy=0.70, width_sx=1.08, leg_spread=0.34, arm_extend=0.04, waist_frac=0.52,
    ))
    mg_pd_lift_mid = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-8.0, lower_sy=0.86, width_sx=1.06, leg_spread=0.26, arm_extend=-0.12, waist_frac=0.52,
    ))
    # Distinct chest-hugging upright hold (arms wrapped tightly in front of torso, NOT overhead like Suplex!)
    mg_pd_apex_hold = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=8.0, lower_sy=0.98, width_sx=1.05, leg_spread=0.20, arm_extend=-0.18, waist_frac=0.50,
    ))
    mg_pd_drop_1 = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=4.0, lower_sy=0.74, width_sx=1.07, leg_spread=0.36, arm_extend=-0.14, waist_frac=0.52,
    ))
    mg_pd_drop_2 = _compose_seated_piledriver_variant(
        grapple_raw, down_raw, idle_h, torso_deg=10.0, arm_extend=-0.12, leg_lift_deg=18.0, seat_squish_y=1.02,
    )
    mg_pd_drop_3 = _compose_seated_piledriver_variant(
        grapple_raw, down_raw, idle_h, torso_deg=6.0, arm_extend=-0.08, leg_lift_deg=8.0, seat_squish_y=1.00,
    )
    mg_pd_sit_impact = _compose_seated_piledriver_variant(
        grapple_raw, down_raw, idle_h, torso_deg=0.0, arm_extend=-0.10, leg_lift_deg=0.0, seat_squish_y=0.95,
    )
    mg_pd_sit_release = _compose_seated_piledriver_variant(
        grapple_raw, down_raw, idle_h, torso_deg=12.0, arm_extend=0.20, leg_lift_deg=0.0, seat_squish_y=1.00,
    )
    mg_pd_turn_hand = _clean_specks(_rigid_pivot_pose(
        _scale_to_h(getup_raw, int(round(idle_h * 0.78))),
        torso_deg=-22.0, lower_sy=0.76, width_sx=1.04, leg_spread=0.22, arm_extend=0.16, waist_frac=0.50,
    ))

    # Defender Piledriver poses:
    # Setup (t=6..18, vic_same_facing=False -> facing L): folded -> toe-off -> diagonal inverted climb
    mg_vic_pd_folded = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-34.0, lower_sy=0.80, width_sx=1.02, leg_spread=0.18, arm_extend=-0.12, waist_frac=0.52, upper_shift_xy=(0.0, 0.04),
    ))
    mg_vic_pd_toeoff = _clean_specks(_trim(pygame.transform.rotozoom(
        _rigid_pivot_pose(g_base, torso_deg=-32.0, lower_sy=0.82, leg_spread=0.12, arm_extend=-0.12, waist_frac=0.52, upper_shift_xy=(0.0, 0.03)),
        -30.0, 0.96,
    ).convert_alpha()))
    mg_vic_pd_diag_inv = _bend_supine_body(down_norm, knee_bend_deg=-34.0, arch_frac=-0.06, overall_deg=132.0)

    # Inverted Hold -> Drop -> Staged Impact -> Tip Away -> Roll Out -> Back Roll
    # (rendered with vic_same_facing=True so head stays on LEFT beside seated attacker & legs tip RIGHT!)
    mg_vic_pd_inverted = _bend_supine_body(down_norm, knee_bend_deg=-32.0, arch_frac=0.06, overall_deg=86.0)
    mg_vic_pd_drop = _bend_supine_body(down_norm, knee_bend_deg=-42.0, arch_frac=0.10, overall_deg=82.0)
    mg_vic_pd_impact = _bend_supine_body(down_norm, knee_bend_deg=-48.0, arch_frac=0.16, torso_tilt_deg=8.0, overall_deg=78.0)
    mg_vic_pd_tip_away = _bend_supine_body(down_norm, knee_bend_deg=-26.0, arch_frac=0.10, overall_deg=54.0)
    mg_vic_pd_roll_out = _bend_supine_body(down_norm, knee_bend_deg=-14.0, arch_frac=0.08, overall_deg=28.0)
    mg_vic_pd_back_roll = _bend_supine_body(down_norm, knee_bend_deg=8.0, arch_frac=0.12, overall_deg=10.0)

    # =========================================================================
    # X (PROVISIONAL C) — GRAPPLE HEADBUTT (9 DEDICATED POSES: 5 ATK + 4 DEF)
    # =========================================================================
    mg_hb_grip = _compose_headbutt_pose(
        g_base, idle_h, torso_deg=-4.0, lower_sy=0.95, leg_spread=0.18, arm_extend=0.02,
    )
    mg_hb_cock = _compose_headbutt_pose(
        g_base, idle_h, torso_deg=20.0, lower_sy=0.90, leg_spread=0.22, arm_extend=0.08, upper_shift_xy=(-0.02, 0.01),
    )
    mg_hb_lunge = _compose_headbutt_pose(
        g_base, idle_h, torso_deg=-12.0, lower_sy=0.92, leg_spread=0.22, arm_extend=0.02, upper_shift_xy=(0.02, 0.02),
    )
    mg_hb_contact = _compose_headbutt_pose(
        g_base, idle_h, torso_deg=-26.0, lower_sy=0.88, leg_spread=0.24, arm_extend=-0.06, upper_shift_xy=(0.04, 0.04),
    )
    mg_hb_recoil = _compose_headbutt_pose(
        g_base, idle_h, torso_deg=5.0, lower_sy=0.96, leg_spread=0.14, arm_extend=0.10,
    )

    # Defender Headbutt poses: clean universal upright restrained stance (b0[0]) -> crisp head-snap recoil -> stagger steps!
    mg_vic_hb_held = _clean_specks(_rigid_pivot_pose(
        i_base, torso_deg=-4.0, lower_sy=0.95, leg_spread=0.14, arm_extend=0.0, waist_frac=0.52,
    ))
    mg_vic_hb_impact = _compose_headbutt_pose(
        h_base, idle_h, torso_deg=14.0, lower_sy=0.93, leg_spread=0.18, arm_extend=0.04, upper_shift_xy=(-0.02, 0.0),
    )
    mg_vic_hb_stagger_1 = _clean_specks(_rigid_pivot_pose(
        h_base, torso_deg=24.0, lower_sy=0.90, leg_spread=0.26, arm_extend=0.14, waist_frac=0.52,
    ))
    mg_vic_hb_stagger_2 = _clean_specks(_rigid_pivot_pose(
        w_base, torso_deg=14.0, lower_sy=0.92, leg_spread=0.22, arm_extend=0.06, waist_frac=0.52,
    ))

    grid = [
        [mg_sup_crouch, mg_sup_lift_mid, mg_sup_apex, mg_sup_fall_1, mg_sup_fall_2, mg_sup_fall_3, mg_sup_impact],
        [mg_sup_roll, mg_vic_sup_toeoff, mg_vic_sup_diag_up, mg_vic_sup_near_inv, mg_vic_sup_inverted, mg_vic_sup_desc_1, mg_vic_sup_desc_2],
        [mg_vic_sup_desc_3, mg_pd_wide_crouch, mg_pd_lift_mid, mg_pd_apex_hold, mg_pd_drop_1, mg_pd_drop_2, mg_pd_drop_3],
        [mg_pd_sit_impact, mg_pd_sit_release, mg_pd_turn_hand, mg_vic_pd_folded, mg_vic_pd_toeoff, mg_vic_pd_diag_inv, mg_vic_pd_inverted],
        [mg_vic_pd_drop, mg_vic_pd_impact, mg_vic_pd_tip_away, mg_vic_pd_roll_out, mg_vic_pd_back_roll, mg_hb_grip, mg_hb_cock],
        [mg_hb_lunge, mg_hb_contact, mg_hb_recoil, mg_vic_hb_held, mg_vic_hb_impact, mg_vic_hb_stagger_1, mg_vic_hb_stagger_2],
    ]
    out_sheet = _pack_6x7_sheet(grid)
    out_path = os.path.join(assets_dir, f"{wid}_medium_grapple_v2.png")
    pygame.image.save(out_sheet, out_path)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Synthesize additive 42-pose Medium-Damage Grapple v2 sheets.")
    parser.add_argument("--all", action="store_true", help="Synthesize all 24 wrestlers")
    parser.add_argument("--ids", nargs="+", help="Specific wrestler IDs")
    args = parser.parse_args()

    pygame.init()
    pygame.display.set_mode((1, 1))

    targets = args.ids if args.ids else [r["id"] for r in ROSTER]
    for idx, wid in enumerate(targets, 1):
        out_p = synthesize_wrestler_medium_grapple_v2(wid, ASSETS)
        print(f"[{idx:02d}/{len(targets):02d}] Generated {os.path.basename(out_p)}")


if __name__ == "__main__":
    main()
