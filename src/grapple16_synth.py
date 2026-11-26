"""Deterministic High-Res 16-Frame Grapple & Throw Sprite Sheet Synthesizer.

Synthesizes crisp, anatomically distinct 4x4 (16-frame) `assets/<id>_grapple16.png`
chroma-green sprite sheets directly from each wrestler's own high-resolution
`assets/*_firepro.png` sheet (preserving 100% character palette, gear, hair, and
proportions — zero AI drift, zero touched `*_firepro.png` source files!).

Uses RIGID UPPER-BODY PIVOT ROTATION around the waist (ZERO diagonal head/face
shear distortion!) + continuous monotonic leg-stance widening (ZERO stray pixel
strands!) + true part-level composites for `clinch_knee` and `piledriver_sit`.

Exact 4x4 layout matching `GRAPPLE16_SHEET_KEYS` in `src/sprite_32bit.py`:
  Row 0 (Collar-and-Elbow): grapple_reach, grapple_lock, grapple_drive, grapple_resist
  Row 1 (Holds & Softener): grapple_hold_dom, grapple_headlock_vic, clinch_knee, grapple_waistlock
  Row 2 (Core Throws):      scoop_crouch, overhead_hold, suplex_hold, suplex_bridge
  Row 3 (Heavy & Victim):   piledriver_sit, whip_hurl, vic_cradled, vic_mat_bounce

Usage:
  python src/grapple16_synth.py --pilot          # HBK, Scott Hall, Hulk Hogan, Bret Hart
  python src/grapple16_synth.py --all            # All 24 Legends in ROSTER
  python src/grapple16_synth.py --ids hbk hall   # Specific roster IDs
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

from roster import ROSTER, ROSTER_BY_ID
from sprite_32bit import GRAPPLE16_SHEET_KEYS
from sprite_loader import _key_out_chroma_green_global

# Uniform matte chroma-green matching *_firepro.png & _key_out_chroma_green_global
CHROMA_GREEN = (45, 122, 71)
CELL_W = 320
CELL_H = 280
SHEET_W = CELL_W * 4  # 1280 (<= 1600 -> zero downscale in _slice_grid_raw!)
SHEET_H = CELL_H * 4  # 1120
PILOT_IDS = ("hbk", "hall", "hogan", "bret")


def _extract_highres_3x5_cells(sheet_path: str, preserve_bright_green: bool) -> list[list[pygame.Surface]]:
    """Load & slice a wrestler's 3x5 *_firepro.png at exact native post-1408 high resolution."""
    raw = pygame.image.load(sheet_path)
    if raw.get_width() > 1600:
        nw = 1408
        nh = max(64, int(round(raw.get_height() * (nw / float(raw.get_width())))))
        raw = pygame.transform.smoothscale(raw, (nw, nh))
    keyed, w, h = _key_out_chroma_green_global(
        raw,
        strip_grid=False,
        preserve_bright_green=preserve_bright_green,
    )

    row_bands = [(0, int(h * 0.35)), (int(h * 0.35), int(h * 0.67)), (int(h * 0.67), h)]
    grid: list[list[pygame.Surface]] = []
    for y0, y1 in row_bands:
        band = keyed.subsurface(pygame.Rect(0, y0, w, y1 - y0))
        mask = pygame.mask.from_surface(band, threshold=128)
        rects = [pygame.Rect(r.x, r.y + y0, r.w, r.h) for r in mask.get_bounding_rects() if r.w >= 24 and r.h >= 24]
        merged: list[pygame.Rect] = []
        for r in sorted(rects, key=lambda rc: rc.w * rc.h, reverse=True):
            expanded = r.inflate(6, 6)
            hit_idx = None
            for i, m in enumerate(merged):
                if m.colliderect(expanded):
                    hit_idx = i
                    break
            if hit_idx is not None:
                merged[hit_idx] = merged[hit_idx].union(r)
            else:
                merged.append(r.copy())
        merged = sorted(merged, key=lambda rc: rc.w * rc.h, reverse=True)[:5]
        merged.sort(key=lambda rc: rc.centerx)
        while len(merged) < 5:
            merged.append(merged[-1] if merged else pygame.Rect(0, y0, 32, 32))

        row_surfs: list[pygame.Surface] = []
        for rc in merged:
            sub = pygame.Surface((rc.w, rc.h), pygame.SRCALPHA)
            sub.blit(keyed, (0, 0), rc)
            smask = pygame.mask.from_surface(sub, threshold=128)
            comps = smask.get_bounding_rects()
            if len(comps) > 1:
                main_rects = [c for c in comps if c.w * c.h >= 240]
                if main_rects:
                    union = main_rects[0].copy()
                    for c in main_rects[1:]:
                        union.union_ip(c)
                    cleaned = pygame.Surface((union.w, union.h), pygame.SRCALPHA)
                    cleaned.blit(sub, (0, 0), union)
                    sub = cleaned
            row_surfs.append(sub)
        grid.append(row_surfs)
    return grid


def _trim(surf: pygame.Surface, min_alpha: int = 96) -> pygame.Surface:
    bb = surf.get_bounding_rect(min_alpha=min_alpha)
    if bb.w <= 2 or bb.h <= 2:
        return surf
    out = pygame.Surface((bb.w, bb.h), pygame.SRCALPHA)
    out.blit(surf, (0, 0), bb)
    return out


def _scale_to_h(surf: pygame.Surface, target_h: int) -> pygame.Surface:
    w, h = surf.get_size()
    if h <= 4 or h == target_h:
        return surf.copy()
    nw = max(4, int(round(w * (target_h / float(h)))))
    return pygame.transform.smoothscale(surf, (nw, target_h)).convert_alpha()


def _scale_xy(surf: pygame.Surface, sx: float, sy: float) -> pygame.Surface:
    w, h = surf.get_size()
    nw = max(4, int(round(w * sx)))
    nh = max(4, int(round(h * sy)))
    return pygame.transform.smoothscale(surf, (nw, nh)).convert_alpha()


def _waist_x(surf: pygame.Surface, f0: float = 0.46, f1: float = 0.60) -> int:
    w, h = surf.get_size()
    y0 = max(0, int(h * f0))
    y1 = min(h, max(y0 + 2, int(h * f1)))
    sub = surf.subsurface(pygame.Rect(0, y0, w, y1 - y0))
    bb = sub.get_bounding_rect(min_alpha=96)
    return (bb.x + bb.w // 2) if bb.w > 4 else (w // 2)


def _rotate_around_pivot(surf: pygame.Surface, pivot: tuple[float, float], angle_deg: float) -> tuple[pygame.Surface, tuple[float, float]]:
    """Rotate `surf` cleanly by `angle_deg` (CCW: + tilts back/left, - tilts forward/right) and return (rotated, new_pivot)."""
    if abs(angle_deg) < 0.25:
        return surf.copy(), pivot
    w, h = surf.get_size()
    cx, cy = w * 0.5, h * 0.5
    vx, vy = pivot[0] - cx, pivot[1] - cy
    rot = pygame.transform.rotozoom(surf, angle_deg, 1.0).convert_alpha()
    rw, rh = rot.get_size()
    rad = math.radians(-angle_deg)  # pygame rotozoom is CCW in screen Y-down coords
    rx = vx * math.cos(rad) - vy * math.sin(rad)
    ry = vx * math.sin(rad) + vy * math.cos(rad)
    return rot, (rw * 0.5 + rx, rh * 0.5 + ry)


def _extend_forearms(surf: pygame.Surface, extend_frac: float, arm_band: tuple[float, float] = (0.24, 0.52)) -> pygame.Surface:
    """Subtly push or pull ONLY the outstretched leading forearms (leaving head/chest 100% crisp!)."""
    if abs(extend_frac) < 0.01:
        return surf.copy()
    w, h = surf.get_size()
    wx = _waist_x(surf)
    split_x = max(4, min(w - 6, wx + int(w * 0.14)))
    y0, y1 = int(h * arm_band[0]), int(h * arm_band[1])
    ymid = (y0 + y1) * 0.5
    yhalf = max(1.0, (y1 - y0) * 0.5)
    ext_max = int(round(extend_frac * w))
    pad_r = max(0, ext_max) + 4
    out = pygame.Surface((w + pad_r, h), pygame.SRCALPHA)
    for y in range(h):
        if y0 <= y <= y1:
            aw = max(0.0, math.cos(((y - ymid) / yhalf) * (math.pi * 0.5)))
            dx = int(round(ext_max * aw))
            out.blit(surf, (0, y), pygame.Rect(0, y, split_x, 1))
            arm_w = w - split_x
            if arm_w > 2:
                src_x = max(0, split_x - 2)
                src_w = w - src_x
                new_w = max(4, src_w + dx)
                row_s = surf.subsurface(pygame.Rect(src_x, y, src_w, 1))
                out.blit(pygame.transform.smoothscale(row_s, (new_w, 1)), (src_x, y))
        else:
            out.blit(surf, (0, y), pygame.Rect(0, y, w, 1))
    return _trim(out)


def _rigid_pivot_pose(
    surf: pygame.Surface,
    *,
    torso_deg: float = 0.0,
    lower_sy: float = 1.0,
    upper_sy: float = 1.0,
    width_sx: float = 1.0,
    leg_spread: float = 0.0,
    arm_extend: float = 0.0,
    waist_frac: float = 0.53,
    arm_band: tuple[float, float] = (0.24, 0.52),
    upper_shift_xy: tuple[float, float] = (0.0, 0.0),
) -> pygame.Surface:
    """Rigid-torso waist-pivot articulation (ZERO head/face shear smear, ZERO split-leg strands!).

    - `torso_deg`: rigid upper-body rotation around the waist pivot (+ tilts backward/left, - leans forward/right).
    - `leg_spread`: smooth monotonic horizontal stance widening below the waist (never splits a thigh!).
    - `lower_sy`: vertical leg crouch compression (bends knees cleanly!).
    """
    src = _scale_xy(surf, width_sx, 1.0)
    if abs(arm_extend) >= 0.01:
        src = _extend_forearms(src, arm_extend, arm_band=arm_band)
    w, h = src.get_size()
    waist_y = int(round(h * waist_frac))
    # Measure EXACT center & half-width of the pixels crossing waist_y so upper & lower NEVER separate!
    wb_y0 = max(0, waist_y - int(h * 0.04))
    wb_y1 = min(h, waist_y + int(h * 0.05))
    waist_bb = src.subsurface(pygame.Rect(0, wb_y0, w, max(2, wb_y1 - wb_y0))).get_bounding_rect(min_alpha=96)
    wx = (waist_bb.x + waist_bb.w // 2) if waist_bb.w > 4 else _waist_x(src)
    waist_hw = max(14.0, (waist_bb.w * 0.56) if waist_bb.w > 4 else (w * 0.28))
    overlap = max(12, int(round(h * 0.09)))

    # 1) LOWER BODY (waist - overlap -> boots): crouch vertically + smooth continuous horizontal stance widening!
    lo_y0 = max(0, waist_y - overlap)
    lo_raw = src.subsurface(pygame.Rect(0, lo_y0, w, h - lo_y0))
    lo_h_new = max(8, int(round(lo_raw.get_height() * lower_sy)))
    lo_scaled = pygame.transform.smoothscale(lo_raw, (w, lo_h_new)).convert_alpha()
    lo_pivot_y = int(round((waist_y - lo_y0) * lower_sy))

    pad_lo = int(abs(leg_spread) * w * 0.65) + 20
    lo_canvas = pygame.Surface((w + pad_lo * 2, lo_h_new), pygame.SRCALPHA)
    lo_pivot_x = pad_lo + wx
    for y in range(lo_h_new):
        if y <= lo_pivot_y or abs(leg_spread) < 0.005:
            lo_canvas.blit(lo_scaled, (pad_lo, y), pygame.Rect(0, y, w, 1))
        else:
            t = (y - lo_pivot_y) / float(max(1, lo_h_new - lo_pivot_y))
            row_scale = max(0.75, 1.0 + leg_spread * (t ** 1.15))
            nw = max(4, int(round(w * row_scale)))
            row_s = pygame.transform.smoothscale(lo_scaled.subsurface(pygame.Rect(0, y, w, 1)), (nw, 1))
            rx = int(round(lo_pivot_x - wx * row_scale))
            lo_canvas.blit(row_s, (rx, y))

    # 2) UPPER BODY (top -> waist + overlap): RIGID ROTATION around waist pivot — 100% crisp undistorted face!
    # Smooth curved hip-socket bevel computed from actual waist_hw (ZERO waist split, ZERO sharp hip corner!)
    up_h = min(h, waist_y + overlap)
    up_raw = pygame.Surface((w, up_h), pygame.SRCALPHA)
    up_raw.blit(src, (0, 0), pygame.Rect(0, 0, w, up_h))
    bevel_y0 = max(0, waist_y)
    bevel_h = max(1, up_h - bevel_y0)
    for y in range(bevel_y0, up_h):
        t = (y - bevel_y0) / float(bevel_h)
        keep_hw = waist_hw * math.sqrt(max(0.0, 1.0 - (t * t) * 0.72))
        x_lo = max(0, int(round(wx - keep_hw)))
        x_hi = min(w, int(round(wx + keep_hw)))
        if x_lo > 0:
            up_raw.fill((0, 0, 0, 0), pygame.Rect(0, y, x_lo, 1))
        if x_hi < w:
            up_raw.fill((0, 0, 0, 0), pygame.Rect(x_hi, y, w - x_hi, 1))

    if abs(upper_sy - 1.0) > 0.005:
        up_raw = _scale_xy(up_raw, 1.0, upper_sy)
        up_piv = (float(wx), float(waist_y * upper_sy))
    else:
        up_piv = (float(wx), float(waist_y))

    up_rot, (up_px, up_py) = _rotate_around_pivot(up_raw, up_piv, torso_deg)

    # 3) COMPOSITE UPPER ONTO LOWER ALIGNED AT EXACT WAIST PIVOT!
    cw = max(lo_canvas.get_width(), up_rot.get_width()) + 120
    ch = lo_h_new + up_rot.get_height() + 80
    canvas = pygame.Surface((cw, ch), pygame.SRCALPHA)
    anchor_x = cw // 2
    anchor_y = up_rot.get_height() + 30

    canvas.blit(lo_canvas, (int(round(anchor_x - lo_pivot_x)), int(round(anchor_y - lo_pivot_y))))
    sh_x = upper_shift_xy[0] * h
    sh_y = upper_shift_xy[1] * h
    canvas.blit(up_rot, (int(round(anchor_x - up_px + sh_x)), int(round(anchor_y - up_py + sh_y))))
    return _clean_specks(_trim(canvas))


def _clean_specks(surf: pygame.Surface, min_area: int = 120) -> pygame.Surface:
    """Remove any tiny disconnected pixel specks without touching the main figure."""
    mask = pygame.mask.from_surface(surf, threshold=96)
    comps = mask.get_bounding_rects()
    if len(comps) <= 1:
        return surf
    keep = [c for c in comps if c.w * c.h >= min_area]
    if not keep:
        return surf
    out = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    for c in keep:
        out.blit(surf, c.topleft, c)
    return _trim(out)


def _compose_clinch_knee(grapple_raw: pygame.Surface, kick_raw: pygame.Surface, idle_h: int) -> pygame.Surface:
    """Part-level composite: gripping upper body + standing leg & raised bent driving knee from kick_raw!"""
    g = _scale_to_h(grapple_raw, int(round(idle_h * 0.98)))
    k = _scale_to_h(kick_raw, int(round(idle_h * 0.98)))
    gw, gh = g.get_size()
    kw, kh = k.get_size()
    g_wx = _waist_x(g, 0.42, 0.54)
    k_wx = _waist_x(k, 0.46, 0.58)

    # Cut gripping upper torso cleanly at the ribcage/abdomen (y=0.47) with curved waist taper
    g_waist_y = int(gh * 0.47)
    g_ov = max(8, int(gh * 0.05))
    g_up_h = min(gh, g_waist_y + g_ov)
    g_up_raw = pygame.Surface((gw, g_up_h), pygame.SRCALPHA)
    g_up_raw.blit(g, (0, 0), pygame.Rect(0, 0, gw, g_up_h))
    for y in range(max(0, g_waist_y - g_ov // 2), g_up_h):
        t = (y - max(0, g_waist_y - g_ov // 2)) / float(max(1, g_up_h - max(0, g_waist_y - g_ov // 2)))
        left_cut = max(0, g_wx - int(idle_h * (0.13 - 0.04 * t)))
        if left_cut > 0:
            g_up_raw.fill((0, 0, 0, 0), pygame.Rect(0, y, left_cut, 1))
    g_up, (g_px, g_py) = _rotate_around_pivot(g_up_raw, (float(g_wx), float(g_waist_y)), 5.0)

    # Build lower body + raised bent knee from kick_raw (mask out k_ext_raw's back elbow above y=0.52!)
    k_waist_y = int(kh * 0.46)
    knee_x_cut = min(kw, k_wx + int(idle_h * 0.34))
    shin_x0 = max(0, knee_x_cut - int(idle_h * 0.08))
    shin_w = kw - shin_x0
    back_hip_x = max(0, k_wx - int(idle_h * 0.11))

    cw = max(gw, kw) + 120
    ch = max(gh, kh) + 80
    canvas = pygame.Surface((cw, ch), pygame.SRCALPHA)
    ax = cw // 2
    ay = int(ch * 0.50)

    # A) Standing leg + full trunks/hips + lifted thigh/knee from kick_raw (ZERO back-elbow tail!)
    k_ox = ax - k_wx
    k_oy = ay - k_waist_y
    lower_part = pygame.Surface((knee_x_cut, kh), pygame.SRCALPHA)
    for y in range(kh):
        if y >= int(kh * 0.52):
            lower_part.blit(k, (0, y), pygame.Rect(0, y, knee_x_cut, 1))
        elif y >= k_waist_y - 2:
            if knee_x_cut > back_hip_x:
                lower_part.blit(k, (back_hip_x, y), pygame.Rect(back_hip_x, y, knee_x_cut - back_hip_x, 1))
        elif y >= int(kh * 0.33):
            fx0 = min(knee_x_cut, k_wx + int(idle_h * 0.06))
            if knee_x_cut > fx0:
                lower_part.blit(k, (fx0, y), pygame.Rect(fx0, y, knee_x_cut - fx0, 1))
    canvas.blit(lower_part, (k_ox, k_oy))

    # B) Fold extended front shin/boot downward beneath the raised knee -> lethal BENT CLINCH KNEE!
    if shin_w >= 14:
        shin_y0 = int(kh * 0.30)
        shin_y1 = int(kh * 0.64)
        shin_src = pygame.Surface((shin_w, shin_y1 - shin_y0), pygame.SRCALPHA)
        shin_src.blit(k, (0, 0), pygame.Rect(shin_x0, shin_y0, shin_w, shin_y1 - shin_y0))
        shin_bb = shin_src.get_bounding_rect(min_alpha=96)
        if shin_bb.w >= 10 and shin_bb.h >= 10:
            shin_crop = pygame.Surface((shin_bb.w, shin_bb.h), pygame.SRCALPHA)
            shin_crop.blit(shin_src, (0, 0), shin_bb)
            shin_bent = pygame.transform.rotozoom(shin_crop, -104.0, 0.86).convert_alpha()
            knee_joint_x = k_ox + knee_x_cut - int(idle_h * 0.05)
            knee_joint_y = k_oy + shin_y0 + shin_bb.y + shin_bb.h // 2
            canvas.blit(shin_bent, (knee_joint_x - int(shin_bent.get_width() * 0.58), knee_joint_y - 2))

    # C) Draw gripping upper body + collar-grabbing hands seamlessly aligned over the standing hip!
    canvas.blit(g_up, (int(round(ax - g_px + idle_h * 0.045)), int(round(ay - g_py + 4))))
    return _clean_specks(_trim(canvas))


def _compose_piledriver_sit(grapple_raw: pygame.Surface, down_raw: pygame.Surface, idle_h: int) -> pygame.Surface:
    """Single-headed sit-out piledriver: upright gripping torso seated seamlessly onto splayed forward legs!"""
    g = _scale_to_h(grapple_raw, int(round(idle_h * 0.96)))
    gw, gh = g.get_size()
    g_wx = _waist_x(g)

    # Extract STRICTLY the legs + knees + boots from down_raw (x >= 53% — ZERO forearm/head!)
    dw, dh = down_raw.get_size()
    if dw < idle_h * 0.72:
        sc = (idle_h * 0.90) / max(1.0, float(dw))
        d_src = _scale_xy(down_raw, sc, sc)
    else:
        d_src = down_raw.copy()
    dw, dh = d_src.get_size()
    hip_cut_x = int(dw * 0.53)
    legs_raw = pygame.Surface((dw - hip_cut_x, dh), pygame.SRCALPHA)
    legs_raw.blit(d_src, (0, 0), pygame.Rect(hip_cut_x, 0, dw - hip_cut_x, dh))
    # Clear any low lying-down hand sliver under the left hip corner
    lrw, lrh = legs_raw.get_size()
    legs_raw.fill((0, 0, 0, 0), pygame.Rect(0, int(lrh * 0.76), int(lrw * 0.34), lrh - int(lrh * 0.76)))
    legs = _clean_specks(_trim(_scale_xy(legs_raw, 0.96, 0.90)))
    lw, lh = legs.get_size()

    # Upright gripping torso (trunks sitting flat & solid on the canvas!)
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
    up_rot, (up_px, up_py) = _rotate_around_pivot(up_crop, (float(g_wx), float(upper_h - 4)), 3.0)

    cw = max(gw, lw) + 120
    ch = up_rot.get_height() + lh + 60
    canvas = pygame.Surface((cw, ch), pygame.SRCALPHA)
    hip_x = cw // 2 - int(lw * 0.14)
    seat_bottom_y = up_rot.get_height() + 20

    # Align bottom of seated legs & bottom of seated trunks to the EXACT same flat mat baseline!
    canvas.blit(legs, (hip_x - int(lw * 0.04), seat_bottom_y - lh))
    canvas.blit(up_rot, (int(round(hip_x - up_px)), seat_bottom_y - up_rot.get_height()))
    # Enforce crisp flat mat bottom (clip any 1-2px overhang below seat_bottom_y)
    canvas.fill((0, 0, 0, 0), pygame.Rect(0, seat_bottom_y, cw, ch - seat_bottom_y))
    return _clean_specks(_trim(canvas))


def _compose_mat_bounce(down_raw: pygame.Surface) -> pygame.Surface:
    """Parabolic center-back arch rebound off the mat (hips/chest arch up while head & boots snap!)."""
    w, h = down_raw.get_size()
    arch_px = max(14, int(round(h * 0.30)))
    canvas = pygame.Surface((w, h + arch_px * 2), pygame.SRCALPHA)
    mid = w * 0.5
    for x in range(w):
        nx = (x - mid) / max(1.0, mid)
        dy = int(round(-arch_px * (1.0 - nx * nx) + arch_px * 0.32 * (nx ** 4)))
        canvas.blit(down_raw, (x, arch_px + dy), pygame.Rect(x, 0, 1, h))
    return _trim(canvas)


def _compose_suplex_bridge(lift_raw: pygame.Surface) -> pygame.Surface:
    """Dramatic 55-degree backward arching suplex bridge with rigid arched spine!"""
    arched = _rigid_pivot_pose(lift_raw, torso_deg=18.0, lower_sy=0.98, leg_spread=0.14)
    rot = pygame.transform.rotozoom(arched, 55.0, 1.0).convert_alpha()
    return _trim(rot)


def _compose_vic_cradled(fall_raw: pygame.Surface, idle_h: int) -> pygame.Surface:
    """Compact tucked airborne cradle pose (rotates cleanly through Body Slam & Suplex!)."""
    src = _scale_to_h(fall_raw, int(round(idle_h * 0.88)))
    rot = pygame.transform.rotozoom(src, 14.0, 0.96).convert_alpha()
    return _trim(rot)


def synthesize_wrestler_grapple16(wid: str, assets_dir: str = ASSETS) -> str:
    """Generate `assets/<wid>_grapple16.png` (4x4, 1280x1120) and return its path."""
    entry = ROSTER_BY_ID[wid]
    keep_green = bool(entry.get("preserve_bright_green", False))
    sheet_path = os.path.join(assets_dir, entry["sheet"])
    b_raw = _extract_highres_3x5_cells(sheet_path, preserve_bright_green=keep_green)
    b0, b1, b2 = b_raw[0], b_raw[1], b_raw[2]

    idle_raw = b0[0]
    idle_h = idle_raw.get_height()
    p_ext_raw = b1[2]
    k_ext_raw = b1[3]
    grapple_raw = b2[4] if (wid in ("bret", "owen") and entry.get("grapple_r2c4")) else b1[4]
    lift_raw = b2[0]
    fall_raw = b2[2]
    down_raw = b2[3]

    g_base = _scale_to_h(grapple_raw, idle_h)
    l_base = _scale_to_h(lift_raw, idle_h)
    p_base = _scale_to_h(p_ext_raw, idle_h)

    poses: dict[str, pygame.Surface] = {
        # Row 0 — Collar-and-Elbow Lockup & Tug-of-War Spectrum (ZERO face smear!)
        "grapple_reach": _scale_to_h(
            _rigid_pivot_pose(
                g_base,
                torso_deg=-5.0,
                lower_sy=1.00,
                leg_spread=0.06,
                arm_extend=0.17,
            ),
            idle_h,  # Cell (0,0) locked strictly to idle_h so _slice_grid_raw derives 1:1 scale!
        ),
        "grapple_lock": _rigid_pivot_pose(
            g_base,
            torso_deg=-7.0,
            lower_sy=0.94,
            width_sx=1.02,
            leg_spread=0.22,  # Classic wide planted Royal Rumble collar-and-elbow stance!
            arm_extend=0.04,
        ),
        "grapple_drive": _rigid_pivot_pose(
            g_base,
            torso_deg=-17.0,
            lower_sy=0.88,
            width_sx=1.03,
            leg_spread=0.22,
            arm_extend=0.08,
            upper_shift_xy=(0.0, 0.02),
        ),
        "grapple_resist": _rigid_pivot_pose(
            g_base,
            torso_deg=15.0,
            lower_sy=0.96,
            leg_spread=0.18,
            arm_extend=0.05,
        ),

        # Row 1 — Dominant Headlock, Bent-Over Victim, High Clinch Knee & Rear Waistlock
        "grapple_hold_dom": _rigid_pivot_pose(
            g_base,
            torso_deg=-13.0,
            lower_sy=0.91,
            width_sx=1.04,
            leg_spread=0.18,
            arm_extend=-0.10,  # Arms cinched tightly in front of chest locking the headlock!
            upper_shift_xy=(0.0, 0.02),
        ),
        "grapple_headlock_vic": _rigid_pivot_pose(
            g_base,
            torso_deg=-26.0,  # Deep crisp waist bend — ZERO face smear, ZERO waist gap!
            lower_sy=0.86,
            width_sx=1.02,
            leg_spread=0.16,
            arm_extend=-0.06,
            upper_shift_xy=(0.0, 0.03),
        ),
        "clinch_knee": _compose_clinch_knee(g_base, k_ext_raw, idle_h),
        "grapple_waistlock": _rigid_pivot_pose(
            g_base,
            torso_deg=-15.0,
            lower_sy=0.82,
            width_sx=1.04,
            leg_spread=0.20,
            arm_extend=0.10,
            upper_shift_xy=(0.0, 0.03),  # Drops chest/arms down to opponent's hip level!
        ),

        # Row 2 — Core Throws (Deep Scoop Crouch, High Overhead Hoist, Arched Suplex Hold & Bridge)
        "scoop_crouch": _rigid_pivot_pose(
            g_base,
            torso_deg=-21.0,
            lower_sy=0.74,
            width_sx=1.05,
            leg_spread=0.24,
            arm_extend=0.12,
            upper_shift_xy=(0.0, 0.03),
        ),
        "overhead_hold": _rigid_pivot_pose(
            l_base,
            torso_deg=0.0,
            lower_sy=1.02,
            upper_sy=1.03,
            width_sx=0.97,
            leg_spread=0.06,
        ),
        "suplex_hold": _rigid_pivot_pose(
            l_base,
            torso_deg=18.0,  # Distinct arched-back vertical suplex stall!
            lower_sy=0.96,
            leg_spread=0.18,
        ),
        "suplex_bridge": _compose_suplex_bridge(l_base),

        # Row 3 — Heavy Throws & Victim Impacts
        "piledriver_sit": _compose_piledriver_sit(g_base, down_raw, idle_h),
        "whip_hurl": _rigid_pivot_pose(
            p_base,
            torso_deg=-15.0,
            lower_sy=0.92,
            leg_spread=0.20,
            arm_extend=0.12,
        ),
        "vic_cradled": _compose_vic_cradled(fall_raw, idle_h),
        "vic_mat_bounce": _compose_mat_bounce(down_raw),
    }

    sheet = pygame.Surface((SHEET_W, SHEET_H), pygame.SRCALPHA)
    sheet.fill((*CHROMA_GREEN, 255))

    pad_margin = 14
    max_cw = CELL_W - pad_margin * 2
    max_ch = CELL_H - pad_margin * 2

    for ridx, row_keys in enumerate(GRAPPLE16_SHEET_KEYS):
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
            if ridx in (0, 1) or key in ("scoop_crouch", "overhead_hold", "suplex_hold", "whip_hurl", "piledriver_sit"):
                py = cell_y + CELL_H - pad_margin - sh
            else:
                py = cell_y + (CELL_H - sh) // 2
            sheet.blit(spr, (px, py))

    out_path = os.path.join(assets_dir, f"{wid}_grapple16.png")
    rgb_out = pygame.Surface((SHEET_W, SHEET_H))
    rgb_out.fill(CHROMA_GREEN)
    rgb_out.blit(sheet, (0, 0))
    pygame.image.save(rgb_out, out_path)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Synthesize 16-Frame Grapple & Throw sprite sheets.")
    parser.add_argument("--pilot", action="store_true", help="Generate the 4 pilot legends (hbk, hall, hogan, bret).")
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
        out = synthesize_wrestler_grapple16(wid, ASSETS)
        print(f"  [OK] {wid:10s} -> {os.path.basename(out)}")
    print(f"Synthesized {len(targets)} grapple16 sheets cleanly!")


if __name__ == "__main__":
    main()
