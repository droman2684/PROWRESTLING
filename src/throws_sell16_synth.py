"""Deterministic High-Res 16-Frame Standard Throws/Fouls & Selling/Recovery/Taunt Synthesizers.

Generates BOTH 4x4 sheets directly from each wrestler's `assets/*_firepro.png`:
  1. `assets/<id>_throws16.png` (1360x1160 — `THROWS16_SHEET_KEYS`):
       - Row 0: headbutt_cock, headbutt_smash, eye_rake_wind, eye_rake_swipe
       - Row 1: choke_grab, choke_wrench, vic_blinded, vic_choked
       - Row 2: atomic_scoop, atomic_hoist, atomic_knee_spike, vic_tailbone_hop
       - Row 3: hiptoss_pivot, hiptoss_hurl, backdrop_duck, backdrop_launch
  2. `assets/<id>_sell_taunt16.png` (1360x1160 — `SELL_TAUNT16_SHEET_KEYS`):
       - Row 0: hit_snap, hit_stagger, gut_fold, gut_clutch
       - Row 1: dizzy_sway_l, dizzy_sway_r, corner_stun, rope_brace
       - Row 2: getup_elbow, getup_knee, getup_push, getup_rise
       - Row 3: taunt_prep, taunt_peak, celebrate_arms, celebrate_belt (gleaming WWF gold belt!)

Usage:
  python src/throws_sell16_synth.py --pilot
  python src/throws_sell16_synth.py --all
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

from combat_loco16_synth import _pack_4x4_sheet
from grapple16_synth import (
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
from sprite_32bit import SELL_TAUNT16_SHEET_KEYS, THROWS16_SHEET_KEYS

PILOT_IDS = ("hbk", "hall", "hogan", "bret")


def _draw_gold_championship_belt(w: int, h: int) -> pygame.Surface:
    """Render a gleaming high-res Winged-Eagle WWF Championship Belt held triumphantly overhead!"""
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cy = h // 2
    # Curved black leather strap with subtle arch
    pts_top = []
    pts_bot = []
    for i in range(17):
        t = i / 16.0
        x = int(round(t * (w - 4))) + 2
        arch = int(round(math.sin(t * math.pi) * (h * 0.22)))
        strap_h = max(6, int(round(h * (0.28 + 0.12 * math.sin(t * math.pi)))))
        pts_top.append((x, cy - strap_h // 2 - arch + 4))
        pts_bot.append((x, cy + strap_h // 2 - arch + 4))
    poly = pts_top + list(reversed(pts_bot))
    pygame.draw.polygon(surf, (24, 22, 26, 255), poly)
    pygame.draw.lines(surf, (10, 10, 14, 255), True, poly, 3)

    # Gold side plates (2 on each side)
    for frac in (0.22, 0.34, 0.66, 0.78):
        px = int(w * frac)
        arch = int(round(math.sin(frac * math.pi) * (h * 0.22)))
        py = cy - arch + 4
        pw = max(10, int(w * 0.08))
        ph = max(12, int(h * 0.36))
        pygame.draw.rect(surf, (186, 132, 24, 255), (px - pw // 2, py - ph // 2, pw, ph), border_radius=3)
        pygame.draw.rect(surf, (252, 218, 76, 255), (px - pw // 2 + 2, py - ph // 2 + 2, pw - 4, ph - 4), border_radius=2)
        pygame.draw.rect(surf, (18, 16, 20, 255), (px - pw // 2, py - ph // 2, pw, ph), 2, border_radius=3)

    # Center Winged-Eagle Main Gold Plate!
    mx = w // 2
    my = cy - int(h * 0.22) + 4
    mw = max(24, int(w * 0.25))
    mh = max(22, int(h * 0.64))
    pygame.draw.ellipse(surf, (182, 126, 22, 255), (mx - mw // 2 - 2, my - mh // 2 - 2, mw + 4, mh + 4))
    pygame.draw.ellipse(surf, (254, 222, 74, 255), (mx - mw // 2, my - mh // 2, mw, mh))
    # Winged eagle silhouette highlight & blue globe accent
    pygame.draw.ellipse(surf, (44, 118, 214, 255), (mx - mw // 5, my - mh // 6, mw * 2 // 5, mh // 3))
    pygame.draw.line(surf, (255, 248, 186, 255), (mx - mw // 3, my - mh // 5), (mx + mw // 3, my - mh // 5), 3)
    pygame.draw.ellipse(surf, (18, 16, 20, 255), (mx - mw // 2 - 2, my - mh // 2 - 2, mw + 4, mh + 4), 2)
    return surf


def _compose_celebrate_belt(lift_base: pygame.Surface) -> pygame.Surface:
    """Triumphant victory pose raising a gleaming gold WWF Championship Belt between both hands!"""
    pose = _rigid_pivot_pose(lift_base, torso_deg=4.0, lower_sy=1.00, upper_sy=1.03, leg_spread=0.10)
    pw, ph = pose.get_size()
    # Find upper hands span in top 22% of sprite
    top_band = pose.subsurface(pygame.Rect(0, 0, pw, max(12, int(ph * 0.26))))
    bb = top_band.get_bounding_rect(min_alpha=96)
    belt_w = max(72, min(pw + 24, int(bb.w * 0.94))) if bb.w > 30 else int(pw * 0.85)
    belt_h = max(36, int(ph * 0.22))
    belt = _draw_gold_championship_belt(belt_w, belt_h)

    pad_t = max(18, belt_h // 2)
    pad_x = 24
    canvas = pygame.Surface((pw + pad_x * 2, ph + pad_t), pygame.SRCALPHA)
    canvas.blit(pose, (pad_x, pad_t))
    bx = pad_x + (bb.centerx if bb.w > 20 else pw // 2) - belt_w // 2
    by = max(2, pad_t + (bb.y if bb.h > 4 else 8) - int(belt_h * 0.28))
    canvas.blit(belt, (bx, by))
    return _clean_specks(_trim(canvas))


def _compose_getup_elbow(down_raw: pygame.Surface, idle_h: int) -> pygame.Surface:
    """Stage 1 Get-Up: propping upper shoulders/torso 28 degrees up off the mat!"""
    rot = pygame.transform.rotozoom(down_raw, -22.0, 0.96).convert_alpha()
    return _clean_specks(_trim(_scale_xy(rot, 0.95, 1.06)))


def synthesize_wrestler_throws16(wid: str, assets_dir: str = ASSETS) -> str:
    """Generate `assets/<wid>_throws16.png` (Headbutt, Eye Rake, Chokehold, Atomic Drop, Hip Toss, Back Drop)."""
    entry = ROSTER_BY_ID[wid]
    keep_green = bool(entry.get("preserve_bright_green", False))
    is_bret_r2c4 = bool(wid in ("bret", "owen") and entry.get("grapple_r2c4"))
    b_raw = _extract_highres_3x5_cells(os.path.join(assets_dir, entry["sheet"]), preserve_bright_green=keep_green)
    b0, b1, b2 = b_raw[0], b_raw[1], b_raw[2]

    idle_h = b0[0].get_height()
    g_base = _scale_to_h(b2[4] if is_bret_r2c4 else b1[4], idle_h)
    pe_base = _scale_to_h(b1[2], idle_h)
    pw_base = _scale_to_h(b1[1], idle_h)
    l_base = _scale_to_h(b2[0], idle_h)
    h_base = _scale_to_h(b2[1], idle_h)

    poses: dict[str, pygame.Surface] = {
        # Row 0: Headbutt & Eye Rake
        "headbutt_cock": _rigid_pivot_pose(g_base, torso_deg=19.0, lower_sy=0.96, leg_spread=0.18, arm_extend=0.06),
        "headbutt_smash": _rigid_pivot_pose(g_base, torso_deg=-23.0, lower_sy=0.88, leg_spread=0.22, arm_extend=-0.08, upper_shift_xy=(0.0, 0.02)),
        "eye_rake_wind": _rigid_pivot_pose(pw_base, torso_deg=12.0, lower_sy=0.96, leg_spread=0.12, arm_extend=0.05),
        "eye_rake_swipe": _rigid_pivot_pose(pe_base, torso_deg=-15.0, lower_sy=0.93, leg_spread=0.18, arm_extend=0.16),

        # Row 1: Chokehold & Foul Victim Sells
        "choke_grab": _rigid_pivot_pose(g_base, torso_deg=-6.0, lower_sy=0.96, leg_spread=0.16, arm_extend=0.14, upper_shift_xy=(0.0, -0.02)),
        "choke_wrench": _rigid_pivot_pose(g_base, torso_deg=-16.0, lower_sy=0.90, width_sx=1.05, leg_spread=0.24, arm_extend=0.10),
        "vic_blinded": _rigid_pivot_pose(h_base, torso_deg=16.0, lower_sy=0.96, leg_spread=0.14),
        "vic_choked": _rigid_pivot_pose(g_base, torso_deg=-15.0, lower_sy=0.90, leg_spread=0.14, arm_extend=-0.12),

        # Row 2: Atomic Drop
        "atomic_scoop": _rigid_pivot_pose(g_base, torso_deg=-22.0, lower_sy=0.76, width_sx=1.04, leg_spread=0.24, arm_extend=0.10, upper_shift_xy=(0.0, 0.03)),
        "atomic_hoist": _rigid_pivot_pose(l_base, torso_deg=8.0, lower_sy=0.98, upper_sy=1.04, leg_spread=0.14),
        "atomic_knee_spike": _compose_clinch_knee(g_base, b1[3], idle_h),
        "vic_tailbone_hop": _rigid_pivot_pose(h_base, torso_deg=22.0, lower_sy=0.84, width_sx=1.02, leg_spread=0.20),

        # Row 3: Hip Toss & Back Drop
        "hiptoss_pivot": _rigid_pivot_pose(g_base, torso_deg=-14.0, lower_sy=0.84, width_sx=1.05, leg_spread=0.24, arm_extend=-0.06),
        "hiptoss_hurl": _rigid_pivot_pose(pe_base, torso_deg=14.0, lower_sy=0.92, leg_spread=0.22, arm_extend=0.14),
        "backdrop_duck": _rigid_pivot_pose(g_base, torso_deg=-26.0, lower_sy=0.72, width_sx=1.06, leg_spread=0.26, arm_extend=0.06, upper_shift_xy=(0.0, 0.04)),
        "backdrop_launch": _rigid_pivot_pose(l_base, torso_deg=16.0, lower_sy=1.00, upper_sy=1.05, leg_spread=0.18),
    }

    flat = [poses[k] for row in THROWS16_SHEET_KEYS for k in row]
    return _pack_4x4_sheet(flat, os.path.join(assets_dir, f"{wid}_throws16.png"), ground_align=True)


def synthesize_wrestler_sell_taunt16(wid: str, assets_dir: str = ASSETS) -> str:
    """Generate `assets/<wid>_sell_taunt16.png` (Hit/Gut/Dizzy/Corner/Rope/4-Stage Getup/Taunt/Belt Victory!)."""
    entry = ROSTER_BY_ID[wid]
    keep_green = bool(entry.get("preserve_bright_green", False))
    is_bret_r2c4 = bool(wid in ("bret", "owen") and entry.get("grapple_r2c4"))
    b_raw = _extract_highres_3x5_cells(os.path.join(assets_dir, entry["sheet"]), preserve_bright_green=keep_green)
    b0, b1, b2 = b_raw[0], b_raw[1], b_raw[2]

    idle_h = b0[0].get_height()
    idle_b = _scale_to_h(b0[0], idle_h)
    g_base = _scale_to_h(b2[4] if is_bret_r2c4 else b1[4], idle_h)
    l_base = _scale_to_h(b2[0], idle_h)
    h_base = _scale_to_h(b2[1], idle_h)
    down_raw = b2[3]
    kneel_raw = b2[4]

    if is_bret_r2c4:
        getup_knee = _rigid_pivot_pose(g_base, torso_deg=-22.0, lower_sy=0.66, leg_spread=0.20, upper_shift_xy=(0.0, 0.04))
    else:
        getup_knee = _clean_specks(_trim(_scale_xy(kneel_raw, 0.96, 0.98)))

    poses: dict[str, pygame.Surface] = {
        # Row 0: Hit-Stun Whiplash & Gut-Hit Fold
        "hit_snap": _rigid_pivot_pose(h_base, torso_deg=18.0, lower_sy=0.95, leg_spread=0.14),
        "hit_stagger": _rigid_pivot_pose(h_base, torso_deg=7.0, lower_sy=0.98, leg_spread=0.08),
        "gut_fold": _rigid_pivot_pose(g_base, torso_deg=-26.0, lower_sy=0.84, leg_spread=0.16, arm_extend=-0.10, upper_shift_xy=(0.0, 0.03)),
        "gut_clutch": _rigid_pivot_pose(g_base, torso_deg=-15.0, lower_sy=0.90, leg_spread=0.12, arm_extend=-0.08),

        # Row 1: Dizzy Wobble, Corner Slump & Rope Rebound Brace
        "dizzy_sway_l": _rigid_pivot_pose(h_base, torso_deg=13.0, lower_sy=0.94, leg_spread=0.10),
        "dizzy_sway_r": _rigid_pivot_pose(idle_b, torso_deg=-14.0, lower_sy=0.93, leg_spread=0.14),
        "corner_stun": _rigid_pivot_pose(h_base, torso_deg=20.0, lower_sy=0.82, width_sx=1.04, leg_spread=0.18),
        "rope_brace": _rigid_pivot_pose(h_base, torso_deg=16.0, lower_sy=0.90, leg_spread=0.20),

        # Row 2: 4-Stage Progressive Get-Up
        "getup_elbow": _compose_getup_elbow(down_raw, idle_h),
        "getup_knee": getup_knee,
        "getup_push": _rigid_pivot_pose(g_base, torso_deg=-18.0, lower_sy=0.82, leg_spread=0.18, arm_extend=-0.06, upper_shift_xy=(0.0, 0.02)),
        "getup_rise": _rigid_pivot_pose(idle_b, torso_deg=-6.0, lower_sy=0.94, leg_spread=0.10),

        # Row 3: Signature Taunts & Championship Belt Victory Pose!
        "taunt_prep": _rigid_pivot_pose(l_base, torso_deg=-4.0, lower_sy=0.94, width_sx=1.04, leg_spread=0.14),
        "taunt_peak": _rigid_pivot_pose(l_base, torso_deg=7.0, lower_sy=1.00, upper_sy=1.04, width_sx=1.02, leg_spread=0.16),
        "celebrate_arms": _rigid_pivot_pose(l_base, torso_deg=11.0, lower_sy=0.98, upper_sy=1.05, leg_spread=0.18),
        "celebrate_belt": _compose_celebrate_belt(l_base),
    }

    flat = [poses[k] for row in SELL_TAUNT16_SHEET_KEYS for k in row]
    return _pack_4x4_sheet(flat, os.path.join(assets_dir, f"{wid}_sell_taunt16.png"), ground_align=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Synthesize 16-Frame Standard Throws/Fouls & Selling/Taunt sheets.")
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--ids", nargs="+")
    args = parser.parse_args()

    pygame.init()
    pygame.display.set_mode((1, 1))
    targets = [e["id"] for e in ROSTER] if args.all else (list(args.ids) if args.ids else list(PILOT_IDS))
    for wid in targets:
        t = synthesize_wrestler_throws16(wid, ASSETS)
        s = synthesize_wrestler_sell_taunt16(wid, ASSETS)
        print(f"  [OK] {wid:10s} -> {os.path.basename(t)}, {os.path.basename(s)}")
    print(f"Synthesized throws16 & sell_taunt16 for {len(targets)} legends cleanly!")


if __name__ == "__main__":
    main()
