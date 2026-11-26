"""Additive 18-Pose Front Grapple v2 Native-Art Synthesizer (All 24 Wrestlers).

Generates non-destructive additive 3x6 chroma-green sheets (`assets/<id>_front_grapple_v2.png`,
1536x720) directly from each wrestler's untouched original `assets/*_firepro.png` sheet,
preserving 100% character palette, gear, hair, proportions, and bright-green gear protection
(Mr. Perfect / John Cena). ZERO original files are modified.

Exact 3x6 layout (`FRONT_GRAPPLE_V2_KEYS`):
  Row 0 (Body Slam + Irish Whip):
    fg_scoop_lift, fg_cradle_hold, fg_slam_release, fg_vic_bs_descend, fg_whip_wrist, fg_vic_whip_turn
  Row 1 (Backbreaker — Half-Kneeling Anvil & Arched Defender):
    fg_bb_lunge, fg_bb_knee_ready, fg_bb_knee_impact, fg_bb_release, fg_vic_bb_arch, fg_vic_bb_rolloff
  Row 2 (DDT — Facelock Lean, Synchronized Fall, Staged Impact & Prone Rollover):
    fg_ddt_lean, fg_ddt_fall, fg_ddt_land, fg_vic_ddt_pitch, fg_vic_ddt_spike, fg_vic_ddt_prone_roll

Usage:
  python src/front_grapple_v2_synth.py --all
  python src/front_grapple_v2_synth.py --ids hbk bret hogan yokozuna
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
    _extract_highres_3x5_cells,
    _rigid_pivot_pose,
    _rotate_around_pivot,
    _scale_to_h,
    _scale_xy,
    _trim,
    _waist_x,
)
from roster import ROSTER, ROSTER_BY_ID

CELL_W = 256
CELL_H = 240
ROWS_N = 3
COLS_N = 6
SHEET_W = CELL_W * COLS_N  # 1536 (<= 1600 -> zero downscale!)
SHEET_H = CELL_H * ROWS_N  # 720

FRONT_GRAPPLE_V2_KEYS: tuple[tuple[str, ...], ...] = (
    ("fg_scoop_lift", "fg_cradle_hold", "fg_slam_release", "fg_vic_bs_descend", "fg_whip_wrist", "fg_vic_whip_turn"),
    ("fg_bb_lunge", "fg_bb_knee_ready", "fg_bb_knee_impact", "fg_bb_release", "fg_vic_bb_arch", "fg_vic_bb_rolloff"),
    ("fg_ddt_lean", "fg_ddt_fall", "fg_ddt_land", "fg_vic_ddt_pitch", "fg_vic_ddt_spike", "fg_vic_ddt_prone_roll"),
)


def _arch_supine(down_raw: pygame.Surface, arch_frac: float, droop_ends: float = 0.35, tilt_deg: float = 0.0) -> pygame.Surface:
    """Explicit arched-back pose from native supine sprite (convex back bow up/down without standing rotation!)."""
    w, h = down_raw.get_size()
    arch_px = max(10, int(round(h * arch_frac)))
    pad = abs(arch_px) + 18
    canvas = pygame.Surface((w, h + pad * 2), pygame.SRCALPHA)
    mid = w * 0.5
    for x in range(w):
        nx = (x - mid) / max(1.0, mid)  # -1..+1
        # Parabolic arch: center rises (-arch_px), head & boots droop smoothly down (+droop)
        dy = int(round(-arch_px * (1.0 - nx * nx) + arch_px * droop_ends * (nx * nx)))
        canvas.blit(down_raw, (x, pad + dy), pygame.Rect(x, 0, 1, h))
    out = _trim(canvas)
    if abs(tilt_deg) >= 0.5:
        out = _trim(pygame.transform.rotozoom(out, tilt_deg, 1.0).convert_alpha())
    return _clean_specks(out)


def _compose_half_kneel_anvil(
    grapple_raw: pygame.Surface,
    kick_raw: pygame.Surface,
    getup_raw: pygame.Surface,
    idle_h: int,
    *,
    torso_deg: float = -6.0,
    arm_extend: float = 0.06,
    arm_drop_px: int = 4,
) -> pygame.Surface:
    """True half-kneeling Backbreaker lunge: rear knee grounded, front thigh horizontal anvil, front boot planted!"""
    g = _scale_to_h(grapple_raw, int(round(idle_h * 0.94)))
    if abs(arm_extend) >= 0.01:
        g = _rigid_pivot_pose(g, torso_deg=0.0, lower_sy=1.0, arm_extend=arm_extend, waist_frac=0.52)
    k = _scale_to_h(kick_raw, int(round(idle_h * 0.94)))
    gu = _scale_to_h(getup_raw, int(round(idle_h * 0.72)))

    gw, gh = g.get_size()
    kw, kh = k.get_size()
    guw, guh = gu.get_size()
    g_wx = _waist_x(g, 0.44, 0.56)
    k_wx = _waist_x(k, 0.46, 0.58)

    # 1) Upper gripping torso (head + chest + forward-supporting arms) cleanly cut at waist
    g_waist_y = int(gh * 0.54)
    up_crop = pygame.Surface((gw, g_waist_y), pygame.SRCALPHA)
    up_crop.blit(g, (0, 0), pygame.Rect(0, 0, gw, g_waist_y))
    # Taper bottom rear corner cleanly so waist seats naturally onto kneeling hip
    for y in range(int(g_waist_y * 0.80), g_waist_y):
        t = (y - int(g_waist_y * 0.80)) / float(max(1, g_waist_y - int(g_waist_y * 0.80)))
        cut_l = max(0, g_wx - int(idle_h * (0.20 - 0.05 * t)))
        if cut_l > 0:
            up_crop.fill((0, 0, 0, 0), pygame.Rect(0, y, cut_l, 1))
    up_rot, (up_px, up_py) = _rotate_around_pivot(up_crop, (float(g_wx), float(g_waist_y - 4)), torso_deg)

    # 2) Rear grounded kneeling leg (from getup_raw rear/lower leg band, flattened to sit firmly on mat!)
    rear_y0 = int(guh * 0.46)
    rear_leg = pygame.Surface((int(guw * 0.62), guh - rear_y0), pygame.SRCALPHA)
    rear_leg.blit(gu, (0, 0), pygame.Rect(0, rear_y0, int(guw * 0.62), guh - rear_y0))
    rear_leg = _trim(_scale_xy(rear_leg, 0.96, 0.86))

    # 3) Raised horizontal front thigh + planted vertical front shin/boot (from kick_raw's extended front leg!)
    # Extract thigh band (mid-hip to knee joint)
    thigh_x0 = max(0, k_wx - int(idle_h * 0.14))
    thigh_x1 = min(kw, k_wx + int(idle_h * 0.38))
    thigh_y0 = int(kh * 0.36)
    thigh_y1 = int(kh * 0.68)
    thigh_raw = pygame.Surface((max(8, thigh_x1 - thigh_x0), max(8, thigh_y1 - thigh_y0)), pygame.SRCALPHA)
    thigh_raw.blit(k, (0, 0), pygame.Rect(thigh_x0, thigh_y0, thigh_raw.get_width(), thigh_raw.get_height()))
    # Clear upper-back arm sliver above hip on left side of thigh crop
    tw_r, th_r = thigh_raw.get_size()
    thigh_raw.fill((0, 0, 0, 0), pygame.Rect(0, 0, int(tw_r * 0.34), int(th_r * 0.34)))
    thigh_clean = _trim(_scale_xy(thigh_raw, 1.02, 0.92))

    # Extract front shin+boot (outermost right section of kick_raw) and fold straight downward (-92 deg) onto mat!
    shin_x0 = max(0, k_wx + int(idle_h * 0.24))
    shin_w = max(8, kw - shin_x0)
    shin_y0 = int(kh * 0.30)
    shin_y1 = int(kh * 0.66)
    shin_raw = pygame.Surface((shin_w, max(8, shin_y1 - shin_y0)), pygame.SRCALPHA)
    shin_raw.blit(k, (0, 0), pygame.Rect(shin_x0, shin_y0, shin_w, shin_raw.get_height()))
    shin_crop = _trim(shin_raw)
    shin_vert = _trim(pygame.transform.rotozoom(shin_crop, -92.0, 0.86).convert_alpha())

    # Assemble everything cleanly onto a grounded half-kneeling canvas!
    cw = max(gw, kw) + 160
    ch = idle_h + 120
    canvas = pygame.Surface((cw, ch), pygame.SRCALPHA)
    mat_y = ch - 24
    hip_x = cw // 2 - int(idle_h * 0.06)
    knee_h_above_mat = max(int(round(idle_h * 0.28)), int(round(shin_vert.get_height() * 0.86)))
    knee_top_y = mat_y - knee_h_above_mat

    # A) Rear kneeling thigh/shin sitting flat on mat_y behind hip
    rlw, rlh = rear_leg.get_size()
    canvas.blit(rear_leg, (hip_x - int(rlw * 0.72), mat_y - rlh))

    # B) Front vertical shin + planted boot flat on mat_y at forward knee joint
    knee_x = hip_x + int(round(thigh_clean.get_width() * 0.64))
    svw, svh = shin_vert.get_size()
    canvas.blit(shin_vert, (knee_x - int(svw * 0.56), mat_y - svh))

    # C) Horizontal raised front thigh bridging hip_x -> knee_x at exact knee_top_y!
    tcw, tch = thigh_clean.get_size()
    canvas.blit(thigh_clean, (hip_x - int(tcw * 0.26), knee_top_y - int(tch * 0.20)))

    # D) Braced gripping torso seated solidly on the kneeling hip!
    hip_y = knee_top_y + int(tch * 0.22) + arm_drop_px
    canvas.blit(up_rot, (int(round(hip_x - up_px + idle_h * 0.04)), int(round(hip_y - up_py))))

    # Clip any stray 1-2px overhang below mat_y so rear knee & front boot share exact flat mat line!
    canvas.fill((0, 0, 0, 0), pygame.Rect(0, mat_y, cw, ch - mat_y))
    return _clean_specks(_trim(canvas))


def _compose_ddt_land(down_raw: pygame.Surface, grapple_raw: pygame.Surface, idle_h: int) -> pygame.Surface:
    """Attacker DDT impact landing: hips/back landing flat on mat while head & gripping arm stay hooked!"""
    dw, dh = down_raw.get_size()
    # Slight upward curl on left (head/shoulders propped ~16 deg) keeping legs/hips flat on mat
    lift_px = max(10, int(round(dh * 0.26)))
    canvas = pygame.Surface((dw + 16, dh + lift_px + 8), pygame.SRCALPHA)
    for x in range(dw):
        t = max(0.0, 1.0 - (x / float(max(1, int(dw * 0.52)))))
        dy = int(round(-lift_px * (t ** 1.4)))
        canvas.blit(down_raw, (8 + x, lift_px + dy), pygame.Rect(x, 0, 1, dh))
    return _clean_specks(_trim(canvas))


def _compose_ddt_spike(down_raw: pygame.Surface, fall_raw: pygame.Surface, idle_h: int) -> pygame.Surface:
    """Defender staged DDT upper-body impact (canonical R): face-down with head/shoulders on mat (RIGHT)
    and hips/boots angled sharply UP (LEFT) — mirrors cleanly when facing L so head lands beside attacker!"""
    # Flip X (head -> RIGHT, boots -> LEFT) and flip Y (chest/face downward toward mat!)
    src = pygame.transform.flip(down_raw, True, True)
    w, h = src.get_size()
    rise_px = max(32, int(round(w * 0.54)))
    pad_t = rise_px + 12
    canvas = pygame.Surface((w + 16, h + pad_t + 8), pygame.SRCALPHA)
    for x in range(w):
        # t=1 on LEFT (boots angled skyward!), t=0 on RIGHT (head/upper shoulders at mat plane!)
        t = 1.0 - (x / float(max(1, w - 1)))
        dy = int(round(-rise_px * (t ** 1.18)))
        canvas.blit(src, (8 + x, pad_t + dy), pygame.Rect(x, 0, 1, h))
    return _clean_specks(_trim(canvas))


def _compose_ddt_prone_roll(down_raw: pygame.Surface) -> pygame.Surface:
    """Defender prone stretch / transition rollover frame bridging face-down DDT spike into supine knockdown."""
    src = pygame.transform.flip(down_raw, True, True)
    sq = _scale_xy(src, 1.04, 0.84)
    return _arch_supine(sq, arch_frac=0.12, droop_ends=0.20, tilt_deg=4.0)


def _pack_3x6_sheet(cells: list[list[pygame.Surface]]) -> pygame.Surface:
    """Pack 3x6 pose surfaces cleanly centered onto uniform CHROMA_GREEN (1536x720) sheet."""
    sheet = pygame.Surface((SHEET_W, SHEET_H))
    sheet.fill(CHROMA_GREEN)
    margin_x, margin_y = 14, 14
    max_w = CELL_W - margin_x * 2
    max_h = CELL_H - margin_y * 2
    for r in range(ROWS_N):
        for c in range(COLS_N):
            spr = _trim(cells[r][c])
            sw, sh = spr.get_size()
            if sw > max_w or sh > max_h:
                sc = min(max_w / float(max(1, sw)), max_h / float(max(1, sh)))
                spr = pygame.transform.smoothscale(spr, (max(4, int(round(sw * sc))), max(4, int(round(sh * sc))))).convert_alpha()
                sw, sh = spr.get_size()
            cx = c * CELL_W + (CELL_W - sw) // 2
            cy = r * CELL_H + CELL_H - margin_y - sh
            sheet.blit(spr, (cx, cy))
    return sheet


def synthesize_wrestler_front_grapple_v2(wid: str, assets_dir: str = ASSETS) -> str:
    """Generate `assets/<wid>_front_grapple_v2.png` (3x6, 1536x720) for wrestler `wid`."""
    entry = ROSTER_BY_ID[wid]
    keep_green = bool(entry.get("preserve_bright_green", False))
    sheet_path = os.path.join(assets_dir, entry["sheet"])
    b_raw = _extract_highres_3x5_cells(sheet_path, preserve_bright_green=keep_green)
    b0, b1, b2 = b_raw[0], b_raw[1], b_raw[2]

    idle_raw = b0[0]
    idle_h = idle_raw.get_height()
    run_raw = b0[4]
    kick_raw = b1[3]
    grapple_raw = b2[4] if (wid in ("bret", "owen") and entry.get("grapple_r2c4")) else b1[4]
    hit_raw = b2[1]
    fall_raw = b2[2]
    down_raw = b2[3]
    getup_raw = b2[4] if wid not in ("bret", "owen") else b1[4]

    # Normalize down_raw horizontal width relative to idle_h (consistent across all 24 sheets!)
    dw, dh = down_raw.get_size()
    if dw < idle_h * 0.72:
        sc_d = (idle_h * 0.94) / max(1.0, float(dw))
        down_norm = _scale_xy(down_raw, sc_d, sc_d)
    else:
        down_norm = down_raw.copy()

    # =========================================================================
    # ROW 0: BODY SLAM (A) SCOOP / CRADLE / RELEASE + IRISH WHIP (Y)
    # =========================================================================
    fg_scoop_lift = _clean_specks(_rigid_pivot_pose(
        grapple_raw, torso_deg=5.0, lower_sy=0.86, width_sx=1.02, leg_spread=0.18, arm_extend=-0.10, waist_frac=0.52,
    ))
    fg_cradle_hold = _clean_specks(_rigid_pivot_pose(
        grapple_raw, torso_deg=12.0, lower_sy=0.98, width_sx=1.04, leg_spread=0.14, arm_extend=-0.14, waist_frac=0.50,
    ))
    fg_slam_release = _clean_specks(_rigid_pivot_pose(
        grapple_raw, torso_deg=-26.0, lower_sy=0.84, width_sx=1.02, leg_spread=0.22, arm_extend=0.24, waist_frac=0.52,
    ))
    # Angled back-down Body Slam falling silhouette from native supine `down_norm`
    fg_vic_bs_descend = _arch_supine(down_norm, arch_frac=0.12, droop_ends=0.20, tilt_deg=-24.0)
    # Irish Whip wrist-control coil + defender pivot acceleration stride
    fg_whip_wrist = _clean_specks(_rigid_pivot_pose(
        grapple_raw, torso_deg=18.0, lower_sy=0.94, leg_spread=0.16, arm_extend=0.06, waist_frac=0.52,
    ))
    fg_vic_whip_turn = _clean_specks(_rigid_pivot_pose(
        run_raw, torso_deg=-16.0, lower_sy=0.94, leg_spread=0.14, arm_extend=-0.06, waist_frac=0.52,
    ))

    # =========================================================================
    # ROW 1: BACKBREAKER (B) — LUNGE, HALF-KNEEL ANVIL, ARCHED DEFENDER
    # =========================================================================
    fg_bb_lunge = _clean_specks(_rigid_pivot_pose(
        grapple_raw, torso_deg=-6.0, lower_sy=0.76, width_sx=1.04, leg_spread=0.34, arm_extend=-0.08, waist_frac=0.52,
    ))
    fg_bb_knee_ready = _compose_half_kneel_anvil(
        grapple_raw, kick_raw, getup_raw, idle_h, torso_deg=-2.0, arm_extend=0.04, arm_drop_px=2,
    )
    fg_bb_knee_impact = _compose_half_kneel_anvil(
        grapple_raw, kick_raw, getup_raw, idle_h, torso_deg=-12.0, arm_extend=0.08, arm_drop_px=6,
    )
    fg_bb_release = _compose_half_kneel_anvil(
        grapple_raw, kick_raw, getup_raw, idle_h, torso_deg=-18.0, arm_extend=0.20, arm_drop_px=8,
    )
    # Signature Backbreaker arched spine over raised thigh + guided roll-off!
    fg_vic_bb_arch = _arch_supine(down_norm, arch_frac=0.54, droop_ends=0.58, tilt_deg=0.0)
    fg_vic_bb_rolloff = _arch_supine(down_norm, arch_frac=0.18, droop_ends=0.24, tilt_deg=18.0)

    # =========================================================================
    # ROW 2: DDT (X) — FACELOCK LEAN, FALL, STAGED IMPACT & PRONE ROLLOVER
    # =========================================================================
    fg_ddt_lean = _clean_specks(_rigid_pivot_pose(
        grapple_raw, torso_deg=26.0, lower_sy=0.86, leg_spread=0.22, arm_extend=0.04, waist_frac=0.52,
    ))
    # Mid-fall backward diagonal drop (attacker falling back with facelock arm forward!)
    ddt_fall_base = _rigid_pivot_pose(
        grapple_raw, torso_deg=18.0, lower_sy=0.88, leg_spread=0.14, arm_extend=0.08, waist_frac=0.52,
    )
    fg_ddt_fall = _clean_specks(_trim(pygame.transform.rotozoom(ddt_fall_base, 54.0, 0.96).convert_alpha()))
    fg_ddt_land = _compose_ddt_land(down_norm, grapple_raw, idle_h)

    # Defender DDT: sharp bent-over pitch from grapple_raw (unmistakably bent forward into facelock!)
    fg_vic_ddt_pitch = _clean_specks(_rigid_pivot_pose(
        grapple_raw, torso_deg=-42.0, lower_sy=0.84, leg_spread=0.18, arm_extend=-0.16, waist_frac=0.52,
    ))
    fg_vic_ddt_spike = _compose_ddt_spike(down_norm, fall_raw, idle_h)
    fg_vic_ddt_prone_roll = _compose_ddt_prone_roll(down_norm)

    grid = [
        [fg_scoop_lift, fg_cradle_hold, fg_slam_release, fg_vic_bs_descend, fg_whip_wrist, fg_vic_whip_turn],
        [fg_bb_lunge, fg_bb_knee_ready, fg_bb_knee_impact, fg_bb_release, fg_vic_bb_arch, fg_vic_bb_rolloff],
        [fg_ddt_lean, fg_ddt_fall, fg_ddt_land, fg_vic_ddt_pitch, fg_vic_ddt_spike, fg_vic_ddt_prone_roll],
    ]
    out_sheet = _pack_3x6_sheet(grid)
    out_path = os.path.join(assets_dir, f"{wid}_front_grapple_v2.png")
    pygame.image.save(out_sheet, out_path)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Synthesize additive 18-pose Front Grapple v2 sheets.")
    parser.add_argument("--all", action="store_true", help="Synthesize all 24 wrestlers")
    parser.add_argument("--ids", nargs="+", help="Specific wrestler IDs")
    args = parser.parse_args()

    pygame.init()
    pygame.display.set_mode((1, 1))

    if args.ids:
        targets = args.ids
    else:
        targets = [r["id"] for r in ROSTER]

    for idx, wid in enumerate(targets, 1):
        out_p = synthesize_wrestler_front_grapple_v2(wid, ASSETS)
        print(f"[{idx:02d}/{len(targets):02d}] Generated {os.path.basename(out_p)}")


if __name__ == "__main__":
    main()
