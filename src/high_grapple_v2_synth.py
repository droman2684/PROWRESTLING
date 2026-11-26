"""Additive 42-Pose High-Damage Grapple v2 Native-Art Synthesizer (All 24 Wrestlers).

Generates non-destructive additive 6x7 chroma-green sheets (`assets/<id>_high_grapple_v2.png`,
1568x1260) directly from each wrestler's untouched original `assets/*_firepro.png` sheet,
preserving 100% character identity, palette, attire, hair, facial hair, proportions, shading,
outline thickness, and bright-green gear protection (Mr. Perfect / John Cena).
ZERO existing graphical files are modified.

Exact 6x7 layout (`HIGH_GRAPPLE_V2_KEYS`):
  Row 0 (Powerbomb Attacker Prep..Drive):
    hg_pb_prep, hg_pb_crouch_deep, hg_pb_lift_rise, hg_pb_hoist_hi, hg_pb_apex_stand, hg_pb_drive_1, hg_pb_drive_2
  Row 1 (Powerbomb Attacker Release/Recoil + Defender Ascent & Seated Apex):
    hg_pb_release, hg_pb_impact_recoil, hg_vic_pb_curl, hg_vic_pb_inv_lift, hg_vic_pb_rot_up, hg_vic_pb_seated_apex, hg_vic_pb_tilt_back
  Row 2 (Powerbomb Defender Descent/Impact + Spinebuster Attacker Squat..Pivot):
    hg_vic_pb_desc_1, hg_vic_pb_desc_2, hg_vic_pb_pre_imp, hg_vic_pb_impact, hg_sb_squat, hg_sb_carry, hg_sb_pivot_1
  Row 3 (Spinebuster Attacker Turn..Withdraw + Defender Air..Turn):
    hg_sb_turn_34, hg_sb_drive_low, hg_sb_impact_low, hg_sb_withdraw, hg_vic_sb_air, hg_vic_sb_turn_1, hg_vic_sb_turn_2
  Row 4 (Spinebuster Defender Desc..Impact + Swinging Neckbreaker Attacker Hold..Fall):
    hg_vic_sb_desc, hg_vic_sb_pre_imp, hg_vic_sb_impact, hg_nb_hold, hg_nb_pivot, hg_nb_swing_turn, hg_nb_fall_diag
  Row 5 (Swinging Neckbreaker Attacker Land/Roll + Defender Turn..Impact):
    hg_nb_land_side, hg_nb_roll_recover, hg_vic_nb_turn_1, hg_vic_nb_turn_2, hg_vic_nb_fall_diag, hg_vic_nb_pre_imp, hg_vic_nb_impact

Usage:
  python src/high_grapple_v2_synth.py --all
  python src/high_grapple_v2_synth.py --ids bret hbk hogan yokozuna perfect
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
    CELL_H,
    CELL_W,
    COLS_N,
    ROWS_N,
    SHEET_H,
    SHEET_W,
    _bend_supine_body,
    _compose_backward_fall,
    _compose_sup_side_roll,
    _pack_6x7_sheet,
)
from roster import ROSTER, ROSTER_BY_ID

HIGH_GRAPPLE_V2_KEYS: tuple[tuple[str, ...], ...] = (
    ("hg_pb_prep", "hg_pb_crouch_deep", "hg_pb_lift_rise", "hg_pb_hoist_hi", "hg_pb_apex_stand", "hg_pb_drive_1", "hg_pb_drive_2"),
    ("hg_pb_release", "hg_pb_impact_recoil", "hg_vic_pb_curl", "hg_vic_pb_inv_lift", "hg_vic_pb_rot_up", "hg_vic_pb_seated_apex", "hg_vic_pb_tilt_back"),
    ("hg_vic_pb_desc_1", "hg_vic_pb_desc_2", "hg_vic_pb_pre_imp", "hg_vic_pb_impact", "hg_sb_squat", "hg_sb_carry", "hg_sb_pivot_1"),
    ("hg_sb_turn_34", "hg_sb_drive_low", "hg_sb_impact_low", "hg_sb_withdraw", "hg_vic_sb_air", "hg_vic_sb_turn_1", "hg_vic_sb_turn_2"),
    ("hg_vic_sb_desc", "hg_vic_sb_pre_imp", "hg_vic_sb_impact", "hg_nb_hold", "hg_nb_pivot", "hg_nb_swing_turn", "hg_nb_fall_diag"),
    ("hg_nb_land_side", "hg_nb_roll_recover", "hg_vic_nb_turn_1", "hg_vic_nb_turn_2", "hg_vic_nb_fall_diag", "hg_vic_nb_pre_imp", "hg_vic_nb_impact"),
)


def _compose_seated_high_perch(
    hit_raw: pygame.Surface,
    kick_raw: pygame.Surface,
    idle_h: int,
    *,
    torso_deg: float = 8.0,
    shin_deg: float = -84.0,
    overall_deg: float = 0.0,
) -> pygame.Surface:
    """Dedicated elevated seated-high silhouette (Powerbomb seated apex & upright airborne Spinebuster carry!).

    Composes upright braced upper torso (`hit_raw`) + horizontal forward thighs + bent hanging shins/boots
    (`kick_raw`) — anatomically accurate seated posture with ZERO stretched/rotated standing sprites!
    """
    u_src = _scale_to_h(hit_raw, int(round(idle_h * 0.92)))
    k_src = _scale_to_h(kick_raw, int(round(idle_h * 0.92)))
    uw, uh = u_src.get_size()
    kw, kh = k_src.get_size()
    u_wx = _waist_x(u_src, 0.44, 0.56)
    k_wx = _waist_x(k_src, 0.46, 0.58)

    # 1) Braced upper body down through bottom of trunks/belt (above standing leg split!)
    waist_y = int(uh * 0.51)
    up_crop = pygame.Surface((uw, waist_y), pygame.SRCALPHA)
    up_crop.blit(u_src, (0, 0), pygame.Rect(0, 0, uw, waist_y))
    up_rot, (up_px, up_py) = _rotate_around_pivot(up_crop, (float(u_wx), float(waist_y - 3)), torso_deg)

    # 2) Forward horizontal thigh from kick_raw (hip to knee only — no horizontal shin stub protruding past knee!)
    th_x0 = max(0, k_wx - int(idle_h * 0.16))
    th_x1 = min(kw, k_wx + int(idle_h * 0.23))
    th_y0 = int(kh * 0.36)
    th_y1 = int(kh * 0.64)
    th_raw = pygame.Surface((max(8, th_x1 - th_x0), max(8, th_y1 - th_y0)), pygame.SRCALPHA)
    th_raw.blit(k_src, (0, 0), pygame.Rect(th_x0, th_y0, th_raw.get_width(), th_raw.get_height()))
    tw_r, th_r = th_raw.get_size()
    th_raw.fill((0, 0, 0, 0), pygame.Rect(0, 0, int(tw_r * 0.24), int(th_r * 0.28)))
    thigh = _trim(_scale_xy(th_raw, 1.02, 0.96))

    # 3) Bent hanging lower shin & boot (including knee cap overlap) folded cleanly downward!
    sh_x0 = max(0, k_wx + int(idle_h * 0.14))
    sh_w = max(8, kw - sh_x0)
    sh_y0 = int(kh * 0.30)
    sh_y1 = int(kh * 0.68)
    sh_raw = pygame.Surface((sh_w, max(8, sh_y1 - sh_y0)), pygame.SRCALPHA)
    sh_raw.blit(k_src, (0, 0), pygame.Rect(sh_x0, sh_y0, sh_w, sh_raw.get_height()))
    shin_hang = _trim(pygame.transform.rotozoom(_trim(sh_raw), shin_deg, 0.88).convert_alpha())

    cw = max(uw, kw) + 150
    ch = idle_h + 140
    canvas = pygame.Surface((cw, ch), pygame.SRCALPHA)
    hip_x = cw // 2 - int(idle_h * 0.08)
    hip_y = ch // 2 + int(idle_h * 0.06)

    # Assemble: hanging shin flush at outer knee -> horizontal thigh -> upper torso seated solidly onto hip!
    tcw, tch = thigh.get_size()
    knee_x = hip_x + int(round(tcw * 0.60))
    svw, svh = shin_hang.get_size()
    canvas.blit(shin_hang, (knee_x - int(svw * 0.42), hip_y - int(tch * 0.26)))
    canvas.blit(thigh, (hip_x - int(tcw * 0.26), hip_y - int(tch * 0.44)))
    canvas.blit(up_rot, (int(round(hip_x - up_px + idle_h * 0.02)), int(round(hip_y - up_py + int(tch * 0.26)))))

    out = _clean_specks(_trim(canvas))
    if abs(overall_deg) >= 0.5:
        out = _clean_specks(_trim(pygame.transform.rotozoom(out, overall_deg, 1.0).convert_alpha()))
    return out


def synthesize_wrestler_high_grapple_v2(wid: str, assets_dir: str = ASSETS) -> str:
    """Generate `assets/<wid>_high_grapple_v2.png` (6x7, 1568x1260) for wrestler `wid`."""
    entry = ROSTER_BY_ID[wid]
    keep_green = bool(entry.get("preserve_bright_green", False))
    sheet_path = os.path.join(assets_dir, entry["sheet"])
    b_raw = _extract_highres_3x5_cells(sheet_path, preserve_bright_green=keep_green)
    b0, b1, b2 = b_raw[0], b_raw[1], b_raw[2]

    idle_raw = b0[0]
    idle_h = idle_raw.get_height()
    walk_raw = b0[2]
    kick_raw = b1[3]
    grapple_raw = b2[4] if (wid in ("bret", "owen") and entry.get("grapple_r2c4")) else b1[4]
    lift_raw = b2[0]
    hit_raw = b2[1]
    down_raw = b2[3]
    getup_raw = b2[4]  # Single-wrestler pose for ALL 24 wrestlers (never dual lockup b1[4]!)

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

    # =========================================================================
    # A (HIGH) — STANDING RELEASE POWERBOMB (18 DEDICATED POSES: 9 ATK + 9 DEF)
    # =========================================================================
    hg_pb_prep = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-18.0, lower_sy=0.80, width_sx=1.04, leg_spread=0.26, arm_extend=0.06, waist_frac=0.52,
    ))
    hg_pb_crouch_deep = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-26.0, lower_sy=0.68, width_sx=1.08, leg_spread=0.34, arm_extend=0.04, waist_frac=0.52, upper_shift_xy=(0.0, 0.04),
    ))
    hg_pb_lift_rise = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-4.0, lower_sy=0.88, width_sx=1.04, leg_spread=0.22, arm_extend=-0.08, waist_frac=0.52,
    ))
    hg_pb_hoist_hi = _clean_specks(_rigid_pivot_pose(
        l_base, torso_deg=6.0, lower_sy=0.98, width_sx=1.02, leg_spread=0.16, waist_frac=0.50,
    ))
    # Reference upright calibration cell (Row 0 Col 4 locked strictly to idle_h!)
    hg_pb_apex_stand = _scale_to_h(
        _clean_specks(_rigid_pivot_pose(
            l_base, torso_deg=2.0, lower_sy=1.00, width_sx=1.03, leg_spread=0.20, waist_frac=0.50,
        )),
        idle_h,
    )
    hg_pb_drive_1 = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-16.0, lower_sy=0.84, width_sx=1.04, leg_spread=0.26, arm_extend=0.14, waist_frac=0.52,
    ))
    hg_pb_drive_2 = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-30.0, lower_sy=0.74, width_sx=1.06, leg_spread=0.32, arm_extend=0.22, waist_frac=0.52, upper_shift_xy=(0.0, 0.04),
    ))
    hg_pb_release = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-34.0, lower_sy=0.72, width_sx=1.06, leg_spread=0.34, arm_extend=0.28, waist_frac=0.52, upper_shift_xy=(0.0, 0.05),
    ))
    # Standing impact knee-dip recoil (NEVER sits out!)
    hg_pb_impact_recoil = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-20.0, lower_sy=0.78, width_sx=1.05, leg_spread=0.30, arm_extend=0.16, waist_frac=0.52, upper_shift_xy=(0.0, 0.02),
    ))

    # Defender Powerbomb poses (continuous lift -> inverted -> HIGH SEATED APEX -> slam -> compression!)
    hg_vic_pb_curl = _bend_supine_body(down_norm, knee_bend_deg=-46.0, arch_frac=-0.10, overall_deg=152.0)
    hg_vic_pb_inv_lift = _bend_supine_body(down_norm, knee_bend_deg=-36.0, arch_frac=-0.04, overall_deg=116.0)
    hg_vic_pb_rot_up = _bend_supine_body(down_norm, knee_bend_deg=-52.0, arch_frac=0.06, overall_deg=66.0)
    hg_vic_pb_seated_apex = _compose_seated_high_perch(hit_raw, kick_raw, idle_h, torso_deg=8.0, shin_deg=-84.0, overall_deg=0.0)
    hg_vic_pb_tilt_back = _compose_seated_high_perch(hit_raw, kick_raw, idle_h, torso_deg=18.0, shin_deg=-58.0, overall_deg=32.0)
    hg_vic_pb_desc_1 = _bend_supine_body(down_norm, knee_bend_deg=24.0, arch_frac=0.10, overall_deg=44.0)
    hg_vic_pb_desc_2 = _bend_supine_body(down_norm, knee_bend_deg=28.0, arch_frac=0.12, overall_deg=22.0)
    hg_vic_pb_pre_imp = _bend_supine_body(down_norm, knee_bend_deg=30.0, arch_frac=0.08, overall_deg=8.0)
    hg_vic_pb_impact = _bend_supine_body(down_norm, knee_bend_deg=42.0, arch_frac=0.20, torso_tilt_deg=-8.0, overall_deg=0.0)

    # =========================================================================
    # B (HIGH) — ROTATING SPINEBUSTER (13 DEDICATED POSES: 7 ATK + 6 DEF)
    #            Classic Arn Anderson-inspired short lift + explosive pivot slam!
    # =========================================================================
    hg_sb_squat = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-22.0, lower_sy=0.70, width_sx=1.08, leg_spread=0.32, arm_extend=0.04, waist_frac=0.52, upper_shift_xy=(0.0, 0.04),
    ))
    hg_sb_carry = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=6.0, lower_sy=0.94, width_sx=1.06, leg_spread=0.22, arm_extend=-0.12, waist_frac=0.52,
    ))
    hg_sb_pivot_1 = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=12.0, lower_sy=0.92, width_sx=1.04, leg_spread=0.28, arm_extend=-0.10, waist_frac=0.52,
    ))
    # Genuine waist-wrapping three-quarter turning support silhouette (never raised victory arms!)
    hg_sb_turn_34 = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=4.0, lower_sy=0.88, width_sx=1.08, leg_spread=0.30, arm_extend=-0.06, waist_frac=0.52,
    ))
    hg_sb_drive_low = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-28.0, lower_sy=0.72, width_sx=1.06, leg_spread=0.36, arm_extend=0.14, waist_frac=0.52, upper_shift_xy=(0.0, 0.04),
    ))
    hg_sb_impact_low = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-34.0, lower_sy=0.64, width_sx=1.08, leg_spread=0.40, arm_extend=0.22, waist_frac=0.52, upper_shift_xy=(0.0, 0.06),
    ))
    hg_sb_withdraw = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-10.0, lower_sy=0.86, width_sx=1.03, leg_spread=0.22, arm_extend=0.04, waist_frac=0.52,
    ))

    # Defender Spinebuster poses: upright waist-high carry -> reclined pivot (NO inversion!) -> flat back-first slam!
    hg_vic_sb_air = _compose_seated_high_perch(hit_raw, kick_raw, idle_h, torso_deg=12.0, shin_deg=-94.0, overall_deg=10.0)
    hg_vic_sb_turn_1 = _compose_seated_high_perch(hit_raw, kick_raw, idle_h, torso_deg=20.0, shin_deg=-72.0, overall_deg=18.0)
    hg_vic_sb_turn_2 = _bend_supine_body(down_norm, knee_bend_deg=28.0, arch_frac=0.08, overall_deg=-16.0)
    hg_vic_sb_desc = _bend_supine_body(down_norm, knee_bend_deg=24.0, arch_frac=0.10, overall_deg=-6.0)
    hg_vic_sb_pre_imp = _bend_supine_body(down_norm, knee_bend_deg=22.0, arch_frac=0.08, overall_deg=-2.0)
    hg_vic_sb_impact = _bend_supine_body(down_norm, knee_bend_deg=38.0, arch_frac=0.24, torso_tilt_deg=-6.0, overall_deg=0.0)

    # =========================================================================
    # X (HIGH) — SWINGING NECKBREAKER (11 DEDICATED POSES: 6 ATK + 5 DEF)
    #            Fast, fluid, low-elevation rotational snap -> back/shoulder landing!
    # =========================================================================
    hg_nb_hold = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=-8.0, lower_sy=0.92, width_sx=1.03, leg_spread=0.20, arm_extend=-0.10, waist_frac=0.52,
    ))
    hg_nb_pivot = _clean_specks(_rigid_pivot_pose(
        i_base, torso_deg=14.0, lower_sy=0.92, width_sx=1.02, leg_spread=0.22, arm_extend=-0.06, waist_frac=0.52,
    ))
    hg_nb_swing_turn = _clean_specks(_rigid_pivot_pose(
        g_base, torso_deg=16.0, lower_sy=0.86, width_sx=1.03, leg_spread=0.26, arm_extend=0.10, waist_frac=0.52,
    ))
    hg_nb_fall_diag = _compose_backward_fall(g_base, fall_deg=44.0, knee_soften=0.84)
    hg_nb_land_side = _bend_supine_body(down_norm, knee_bend_deg=32.0, arch_frac=0.14, torso_tilt_deg=-14.0, overall_deg=8.0)
    hg_nb_roll_recover = _compose_sup_side_roll(down_norm, getup_raw, idle_h)

    # Defender Swinging Neckbreaker poses (whole-body rotation -> low diagonal back-down -> shoulder impact!)
    hg_vic_nb_turn_1 = _clean_specks(_rigid_pivot_pose(
        w_base, torso_deg=10.0, lower_sy=0.92, leg_spread=0.20, waist_frac=0.52,
    ))
    hg_vic_nb_turn_2 = _clean_specks(_rigid_pivot_pose(
        h_base, torso_deg=20.0, lower_sy=0.86, leg_spread=0.22, waist_frac=0.52,
    ))
    hg_vic_nb_fall_diag = _bend_supine_body(down_norm, knee_bend_deg=22.0, arch_frac=0.10, overall_deg=36.0)
    hg_vic_nb_pre_imp = _bend_supine_body(down_norm, knee_bend_deg=18.0, arch_frac=0.08, overall_deg=12.0)
    hg_vic_nb_impact = _bend_supine_body(down_norm, knee_bend_deg=30.0, arch_frac=0.18, torso_tilt_deg=-6.0, overall_deg=0.0)

    grid = [
        [hg_pb_prep, hg_pb_crouch_deep, hg_pb_lift_rise, hg_pb_hoist_hi, hg_pb_apex_stand, hg_pb_drive_1, hg_pb_drive_2],
        [hg_pb_release, hg_pb_impact_recoil, hg_vic_pb_curl, hg_vic_pb_inv_lift, hg_vic_pb_rot_up, hg_vic_pb_seated_apex, hg_vic_pb_tilt_back],
        [hg_vic_pb_desc_1, hg_vic_pb_desc_2, hg_vic_pb_pre_imp, hg_vic_pb_impact, hg_sb_squat, hg_sb_carry, hg_sb_pivot_1],
        [hg_sb_turn_34, hg_sb_drive_low, hg_sb_impact_low, hg_sb_withdraw, hg_vic_sb_air, hg_vic_sb_turn_1, hg_vic_sb_turn_2],
        [hg_vic_sb_desc, hg_vic_sb_pre_imp, hg_vic_sb_impact, hg_nb_hold, hg_nb_pivot, hg_nb_swing_turn, hg_nb_fall_diag],
        [hg_nb_land_side, hg_nb_roll_recover, hg_vic_nb_turn_1, hg_vic_nb_turn_2, hg_vic_nb_fall_diag, hg_vic_nb_pre_imp, hg_vic_nb_impact],
    ]
    out_sheet = _pack_6x7_sheet(grid)
    out_path = os.path.join(assets_dir, f"{wid}_high_grapple_v2.png")
    pygame.image.save(out_sheet, out_path)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Synthesize additive 42-pose High-Damage Grapple v2 sheets.")
    parser.add_argument("--all", action="store_true", help="Synthesize all 24 wrestlers")
    parser.add_argument("--ids", nargs="+", help="Specific wrestler IDs")
    args = parser.parse_args()

    pygame.init()
    pygame.display.set_mode((1, 1))

    targets = args.ids if args.ids else [r["id"] for r in ROSTER]
    for idx, wid in enumerate(targets, 1):
        out_p = synthesize_wrestler_high_grapple_v2(wid, ASSETS)
        print(f"[{idx:02d}/{len(targets):02d}] Generated {os.path.basename(out_p)}")


if __name__ == "__main__":
    main()
