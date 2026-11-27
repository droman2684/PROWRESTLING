"""Deterministic Additive 6x8 (#FF00FF Magenta) Sprite Sheet Synthesizer for Move Animation Packs 01-08.

Generates all 8 additive 6x8 (1024x768, 48 uniform 128x128 cells: 44 active + 4 empty reserved
#FF00FF cells) v2 sidecar sprite sheets across all 25 Legends in `ROSTER`:
  - Pack 01: assets/<id>_pack01_basics_v2.png    (skips `bret` by default to preserve AI pilot!)
  - Pack 02: assets/<id>_pack02_running_v2.png
  - Pack 03: assets/<id>_pack03_grapples_v2.png
  - Pack 04: assets/<id>_pack04_rear_v2.png
  - Pack 05: assets/<id>_pack05_ground_v2.png
  - Pack 06: assets/<id>_pack06_aerial_v2.png
  - Pack 07: assets/<id>_pack07_heel_tag_v2.png
  - Pack 08: assets/<id>_pack08_finishers_v2.png

Reads exclusively from each wrestler's existing untouched sheets (`*_firepro.png`, `*_grapple16.png`,
`*_aerial_ground16.png`, `*_throws16.png`, `*_sell_taunt16.png`, `*_finisher16.png`, and
`*_medium/high/critical_grapple_v2.png`), preserving 100% character identity, attire colors (including
Bret/Owen/Macho/Rude pink/purple and Cena/Perfect bright green), proportions, and shading.
ZERO existing shipped baseline PNGs are ever modified (`CACHE_VERSION == 26` untouched).

Usage:
  python src/pack01_08_v2_synth.py --all
  python src/pack01_08_v2_synth.py --ids bret austin hbk --packs 1 8
  python src/pack01_08_v2_synth.py --all --overwrite-ai
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from typing import Callable

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
ASSETS = os.path.join(ROOT, "assets")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import pygame

from critical_grapple_v2_synth import _bend_prone_body, _compose_crucifix_upright
from grapple16_synth import (
    _clean_specks,
    _extract_highres_3x5_cells,
    _rigid_pivot_pose,
    _scale_to_h,
    _scale_xy,
    _trim,
)
from high_grapple_v2_synth import _compose_seated_high_perch
from medium_grapple_v2_synth import _bend_supine_body, _compose_backward_fall
from roster import ROSTER, ROSTER_BY_ID
from sprite_32bit import (
    AERIAL_GROUND16_SHEET_KEYS,
    CRITICAL_GRAPPLE_V2_SHEET_KEYS,
    FINISHER16_SHEET_KEYS,
    GRAPPLE16_SHEET_KEYS,
    HIGH_GRAPPLE_V2_SHEET_KEYS,
    MEDIUM_GRAPPLE_V2_SHEET_KEYS,
    PACK01_BASICS_V2_SHEET_KEYS,
    PACK01_RESERVED_KEYS,
    PACK02_RESERVED_KEYS,
    PACK02_RUNNING_V2_SHEET_KEYS,
    PACK03_GRAPPLES_V2_SHEET_KEYS,
    PACK03_RESERVED_KEYS,
    PACK04_REAR_V2_SHEET_KEYS,
    PACK04_RESERVED_KEYS,
    PACK05_GROUND_V2_SHEET_KEYS,
    PACK05_RESERVED_KEYS,
    PACK06_AERIAL_V2_SHEET_KEYS,
    PACK06_RESERVED_KEYS,
    PACK07_HEEL_TAG_V2_SHEET_KEYS,
    PACK07_RESERVED_KEYS,
    PACK08_FINISHERS_V2_SHEET_KEYS,
    PACK08_RESERVED_KEYS,
    SELL_TAUNT16_SHEET_KEYS,
    THROWS16_SHEET_KEYS,
)
from sprite_loader import _key_out_chroma_green_global

CHROMA_MAGENTA = (255, 0, 255)
CELL_W = 128
CELL_H = 128
ROWS_N = 6
COLS_N = 8
SHEET_W = CELL_W * COLS_N  # 1024
SHEET_H = CELL_H * ROWS_N  # 768

# Consistent upright standing reference height inside each 128x128 cell (leaves generous #FF00FF margin!)
TARGET_UPRIGHT_H = 100
CELL_PAD = 4

# Bespoke AI-drawn sheets already curated in assets/ (never overwritten unless --overwrite-ai)
PRESERVED_AI_SHEETS: frozenset[str] = frozenset({
    "bret_pack01_basics_v2.png",
})

PACK_SPEC_TABLE: dict[int, tuple[str, tuple[tuple[str, ...], ...], frozenset[str]]] = {
    1: ("pack01_basics_v2.png",    PACK01_BASICS_V2_SHEET_KEYS,    PACK01_RESERVED_KEYS),
    2: ("pack02_running_v2.png",   PACK02_RUNNING_V2_SHEET_KEYS,   PACK02_RESERVED_KEYS),
    3: ("pack03_grapples_v2.png",  PACK03_GRAPPLES_V2_SHEET_KEYS,  PACK03_RESERVED_KEYS),
    4: ("pack04_rear_v2.png",      PACK04_REAR_V2_SHEET_KEYS,      PACK04_RESERVED_KEYS),
    5: ("pack05_ground_v2.png",    PACK05_GROUND_V2_SHEET_KEYS,    PACK05_RESERVED_KEYS),
    6: ("pack06_aerial_v2.png",    PACK06_AERIAL_V2_SHEET_KEYS,    PACK06_RESERVED_KEYS),
    7: ("pack07_heel_tag_v2.png",  PACK07_HEEL_TAG_V2_SHEET_KEYS,  PACK07_RESERVED_KEYS),
    8: ("pack08_finishers_v2.png", PACK08_FINISHERS_V2_SHEET_KEYS, PACK08_RESERVED_KEYS),
}


def _extract_grid_map(
    sheet_path: str,
    keys_grid: tuple[tuple[str, ...], ...],
    *,
    preserve_bright_green: bool = False,
) -> dict[str, pygame.Surface]:
    """Read-only extraction of a uniform chroma-green grid sheet into `{pose_key: Surface}`."""
    if not os.path.exists(sheet_path):
        return {}
    raw = pygame.image.load(sheet_path)
    keyed, sw, sh = _key_out_chroma_green_global(
        raw,
        strip_grid=False,
        preserve_bright_green=preserve_bright_green,
    )
    rows_n = len(keys_grid)
    cols_n = len(keys_grid[0])
    cw = sw / float(cols_n)
    ch = sh / float(rows_n)
    out: dict[str, pygame.Surface] = {}
    for r, row_keys in enumerate(keys_grid):
        y0 = int(round(r * ch))
        y1 = int(round((r + 1) * ch))
        for c, k in enumerate(row_keys):
            x0 = int(round(c * cw))
            x1 = int(round((c + 1) * cw))
            cell = pygame.Surface((max(2, x1 - x0), max(2, y1 - y0)), pygame.SRCALPHA)
            cell.blit(keyed, (0, 0), pygame.Rect(x0, y0, max(2, x1 - x0), max(2, y1 - y0)))
            trimmed = _clean_specks(_trim(cell, min_alpha=96))
            if trimmed.get_bounding_rect(min_alpha=96).w > 4:
                out[k] = trimmed
    return out


def _load_source_bank(assets_dir: str, entry: dict) -> tuple[dict[str, pygame.Surface], int]:
    """Read-only extraction of all existing untouched baseline sheets for one legend (~220+ source poses)."""
    wid = entry["id"]
    keep_green = bool(entry.get("preserve_bright_green", False))
    bank: dict[str, pygame.Surface] = {}

    # 1. Core 3x5 *_firepro.png base poses
    fp_path = os.path.join(assets_dir, entry["sheet"])
    bgrid = _extract_highres_3x5_cells(fp_path, preserve_bright_green=keep_green)
    fp_names = (
        ("idle", "walk1", "walk2", "walk3", "run1"),
        ("run2", "punch1", "punch2", "kick", "grapple"),
        ("lift", "hit", "fall", "down", "kneel"),
    )
    for r in range(3):
        for c in range(5):
            bank[fp_names[r][c]] = _trim(bgrid[r][c])

    idle_h = max(64, bank["idle"].get_height())

    # 2. All existing 4x4 & v2 additive chroma-green sheets (read-only!)
    sheet_specs = (
        (f"{wid}_grapple16.png",          GRAPPLE16_SHEET_KEYS),
        (f"{wid}_aerial_ground16.png",    AERIAL_GROUND16_SHEET_KEYS),
        (f"{wid}_throws16.png",           THROWS16_SHEET_KEYS),
        (f"{wid}_sell_taunt16.png",       SELL_TAUNT16_SHEET_KEYS),
        (f"{wid}_finisher16.png",         FINISHER16_SHEET_KEYS),
        (f"{wid}_medium_grapple_v2.png",  MEDIUM_GRAPPLE_V2_SHEET_KEYS),
        (f"{wid}_high_grapple_v2.png",    HIGH_GRAPPLE_V2_SHEET_KEYS),
        (f"{wid}_critical_grapple_v2.png", CRITICAL_GRAPPLE_V2_SHEET_KEYS),
    )
    for fname, keys in sheet_specs:
        fpath = os.path.join(assets_dir, fname)
        if os.path.exists(fpath):
            extracted = _extract_grid_map(fpath, keys, preserve_bright_green=keep_green)
            for k, surf in extracted.items():
                if k not in bank:
                    bank[k] = surf

    # Normalize supine & prone reference bodies cleanly relative to `idle_h`
    down_raw = bank["down"]
    dw, dh = down_raw.get_size()
    if dw < idle_h * 0.72:
        sc = (idle_h * 0.96) / max(1.0, float(dw))
        bank["_down_norm"] = _scale_xy(down_raw, sc, sc)
    else:
        bank["_down_norm"] = down_raw.copy()

    prone_src = bank.get("cg_vic_f5_prone") or bank.get("roll_belly") or down_raw
    pw, ph = prone_src.get_size()
    if pw < idle_h * 0.72:
        sc_p = (idle_h * 0.96) / max(1.0, float(pw))
        bank["_prone_norm"] = _scale_xy(prone_src, sc_p, sc_p)
    else:
        bank["_prone_norm"] = prone_src.copy()

    return bank, idle_h


def _get(bank: dict[str, pygame.Surface], *names: str) -> pygame.Surface:
    for n in names:
        if n in bank:
            return bank[n]
    return bank["idle"]


def _piv(
    bank: dict[str, pygame.Surface],
    idle_h: int,
    sources: tuple[str, ...],
    *,
    h_frac: float = 1.0,
    torso_deg: float = 0.0,
    lower_sy: float = 1.0,
    leg_spread: float = 0.0,
    arm_extend: float = 0.0,
    waist_frac: float = 0.54,
    rot_deg: float = 0.0,
    flip_x: bool = False,
    flip_y: bool = False,
    sx: float = 1.0,
    sy: float = 1.0,
) -> pygame.Surface:
    """Anatomical rigid-pivot pose composer operating at full source resolution."""
    src = _get(bank, *sources)
    target_h = max(24, int(round(idle_h * h_frac)))
    base = _scale_to_h(src, target_h)
    if abs(torso_deg) > 0.4 or abs(lower_sy - 1.0) > 0.01 or abs(leg_spread) > 0.01 or abs(arm_extend) > 0.01:
        base = _rigid_pivot_pose(
            base,
            torso_deg=torso_deg,
            lower_sy=lower_sy,
            leg_spread=leg_spread,
            arm_extend=arm_extend,
            waist_frac=waist_frac,
        )
    if abs(sx - 1.0) > 0.01 or abs(sy - 1.0) > 0.01:
        base = _scale_xy(base, sx, sy)
    if flip_x or flip_y:
        base = pygame.transform.flip(base, flip_x, flip_y).convert_alpha()
    if abs(rot_deg) > 0.5:
        base = _trim(pygame.transform.rotozoom(base, rot_deg, 1.0).convert_alpha())
    return _clean_specks(_trim(base))


def _sup(
    bank: dict[str, pygame.Surface],
    *,
    knee_bend_deg: float = 0.0,
    arch_frac: float = 0.0,
    torso_tilt_deg: float = 0.0,
    overall_deg: float = 0.0,
    scale_mul: float = 1.0,
    flip_x: bool = False,
) -> pygame.Surface:
    s = _bend_supine_body(
        bank["_down_norm"],
        knee_bend_deg=knee_bend_deg,
        arch_frac=arch_frac,
        torso_tilt_deg=torso_tilt_deg,
        overall_deg=overall_deg,
        scale_mul=scale_mul,
    )
    if flip_x:
        s = pygame.transform.flip(s, True, False).convert_alpha()
    return _clean_specks(_trim(s))


def _prone(
    bank: dict[str, pygame.Surface],
    *,
    arch_frac: float = 0.0,
    overall_deg: float = 0.0,
    width_sx: float = 1.0,
    flip_x: bool = False,
) -> pygame.Surface:
    s = _bend_prone_body(
        bank["_prone_norm"],
        arch_frac=arch_frac,
        overall_deg=overall_deg,
        width_sx=width_sx,
    )
    if flip_x:
        s = pygame.transform.flip(s, True, False).convert_alpha()
    return _clean_specks(_trim(s))


def _bfall(bank: dict[str, pygame.Surface], idle_h: int, key: str, fall_deg: float) -> pygame.Surface:
    base = _scale_to_h(bank.get(key, bank["hit"]), int(round(idle_h * 0.96)))
    return _compose_backward_fall(base, fall_deg=fall_deg)


def _sanitize_for_magenta_chroma(surf: pygame.Surface) -> pygame.Surface:
    """Enforce razor-sharp alpha cutoff (zero anti-alias fringe!) & protect pink/purple attire
    pixels from ever overlapping the #FF00FF pure-magenta chroma-key range.
    """
    rgba = surf.convert_alpha()
    w, h = rgba.get_size()
    buf = bytearray(pygame.image.tobytes(rgba, "RGBA"))
    total = w * h

    # 1. Hard alpha threshold so ZERO semi-transparent edge pixels blend with #FF00FF!
    for i in range(total):
        o = i * 4
        if buf[o + 3] < 140:
            buf[o] = 0
            buf[o + 1] = 0
            buf[o + 2] = 0
            buf[o + 3] = 0
        else:
            buf[o + 3] = 255
            r, g, b = buf[o], buf[o + 1], buf[o + 2]
            # Protect any attire pixel near pure magenta (#FF00FF) from Pass 1 keyer:
            # Pass 1 keys `r>=198 and b>=198 and g<=58 and abs(r-b)<=36`.
            if r >= 186 and b >= 186 and g <= 68 and abs(r - b) <= 44:
                # Preserve vibrant hot-pink look (like Bret Hart #E83E98) with |r-b| >= 48!
                buf[o + 2] = max(0, min(b, r - 48))
                buf[o + 1] = max(g, 42)

    # 2. Protect outer 1-2px border pixels from Pass 2/3 magenta border de-spill if they happen to be purplish
    for y in range(h):
        row = y * w
        for x in range(w):
            idx = row + x
            o = idx * 4
            if buf[o + 3] == 0:
                continue
            on_edge = (
                x == 0 or y == 0 or x == w - 1 or y == h - 1
                or buf[(idx - 1) * 4 + 3] == 0
                or buf[(idx + 1) * 4 + 3] == 0
                or buf[(idx - w) * 4 + 3] == 0
                or buf[(idx + w) * 4 + 3] == 0
            )
            if on_edge:
                r, g, b = buf[o], buf[o + 1], buf[o + 2]
                if r > g + 16 and b > g + 16 and abs(r - b) <= 44 and g <= 96:
                    # Crisp dark ink perimeter pixel (matches existing #100E16 arcade outline!)
                    buf[o] = 16
                    buf[o + 1] = 14
                    buf[o + 2] = 22

    return pygame.image.frombytes(bytes(buf), (w, h), "RGBA")


def _pack_6x8_magenta_sheet(
    keys_grid: tuple[tuple[str, ...], ...],
    reserved_keys: frozenset[str],
    pose_surfs: dict[str, pygame.Surface],
    idle_h: int,
) -> pygame.Surface:
    """Pack 44 active poses + 4 blank #FF00FF reserved cells into an exact 1024x768 (6x8) PNG.

    All poses share a uniform scale factor (`TARGET_UPRIGHT_H / idle_h`) so upright standing
    poses sit cleanly at ~100px tall inside each 128x128 cell while crouched, horizontal,
    and airborne poses preserve exact anatomical proportions!
    """
    sheet = pygame.Surface((SHEET_W, SHEET_H))
    sheet.fill(CHROMA_MAGENTA)

    base_sc = float(TARGET_UPRIGHT_H) / float(max(32, idle_h))
    max_w = CELL_W - CELL_PAD * 2
    max_h = CELL_H - CELL_PAD * 2

    for r in range(ROWS_N):
        for c in range(COLS_N):
            k = keys_grid[r][c]
            if k in reserved_keys:
                continue
            raw_spr = pose_surfs.get(k)
            if raw_spr is None:
                continue
            sw, sh = raw_spr.get_size()
            tw = max(6, int(round(sw * base_sc)))
            th = max(6, int(round(sh * base_sc)))
            if tw > max_w or th > max_h:
                fit = min(max_w / float(tw), max_h / float(th))
                tw = max(6, int(round(tw * fit)))
                th = max(6, int(round(th * fit)))
            scaled = pygame.transform.smoothscale(raw_spr, (tw, th)).convert_alpha()
            clean = _sanitize_for_magenta_chroma(scaled)
            cw, ch = clean.get_size()
            dx = c * CELL_W + (CELL_W - cw) // 2
            # Ground-align tall poses near bottom of cell; center compact horizontal/air poses
            if ch >= 62:
                dy = r * CELL_H + (CELL_H - CELL_PAD - ch)
            else:
                dy = r * CELL_H + (CELL_H - ch) // 2
            sheet.blit(clean, (dx, dy))

    return sheet


# =============================================================================
#  PER-PACK ANATOMICAL POSE COMPOSERS (PACKS 01 THROUGH 08 — ALL 352 POSES!)
# =============================================================================

def _build_pack01_poses(bank: dict[str, pygame.Surface], idle_h: int, wid: str) -> dict[str, pygame.Surface]:
    """Pack 01 — Bread-and-Butter Basics (Chop, Lariat, Snapmare, Arm Drag, Hip Toss v2)."""
    p = {}
    # Knife-Edge Chop (R0C0 = chop_windup is scale ref!)
    p["chop_windup"]       = _piv(bank, idle_h, ("punch1", "idle"), torso_deg=14.0, leg_spread=0.06, arm_extend=-0.06)
    p["chop_swing"]        = _piv(bank, idle_h, ("punch1", "punch2"), torso_deg=-8.0, leg_spread=0.10, arm_extend=0.12)
    p["chop_contact"]      = _piv(bank, idle_h, ("punch2", "whip_hurl"), torso_deg=-16.0, leg_spread=0.14, arm_extend=0.22)
    p["chop_follow"]       = _piv(bank, idle_h, ("punch2", "grapple"), torso_deg=-10.0, lower_sy=0.96, leg_spread=0.10, arm_extend=0.08)
    p["vic_chest_recoil"]  = _piv(bank, idle_h, ("hit_snap", "hit"), torso_deg=18.0, leg_spread=0.08)
    p["vic_chest_clutch"]  = _piv(bank, idle_h, ("gut_clutch", "gut_fold", "hit"), torso_deg=-14.0, lower_sy=0.94)
    p["chop_corner_pin"]   = _piv(bank, idle_h, ("grapple_drive", "punch2"), torso_deg=-14.0, arm_extend=0.16)
    p["vic_corner_recoil"] = _piv(bank, idle_h, ("corner_stun", "hit_snap", "hit"), torso_deg=20.0, lower_sy=0.95)
    # Running Lariat
    p["lariat_prep"]        = _piv(bank, idle_h, ("run1", "punch1"), torso_deg=-16.0, lower_sy=0.92, leg_spread=0.16)
    p["lariat_extend"]      = _piv(bank, idle_h, ("punch2", "run2"), torso_deg=-20.0, lower_sy=0.94, leg_spread=0.20, arm_extend=0.26)
    p["lariat_follow"]      = _piv(bank, idle_h, ("whip_hurl", "punch2"), torso_deg=-12.0, lower_sy=0.92, leg_spread=0.16, arm_extend=0.14)
    p["lariat_brake"]       = _piv(bank, idle_h, ("run2", "grapple_resist", "idle"), torso_deg=10.0, lower_sy=0.94, leg_spread=0.14)
    p["lariat_heavy_drive"] = _piv(bank, idle_h, ("cg_sp_burst_1", "punch2", "run2"), torso_deg=-26.0, lower_sy=0.88, leg_spread=0.22, arm_extend=0.24)
    p["vic_lariat_whip"]    = _bfall(bank, idle_h, "hit", 42.0)
    p["vic_lariat_flip"]    = _sup(bank, knee_bend_deg=48.0, arch_frac=-0.16, overall_deg=142.0)
    p["vic_lariat_spin"]    = _sup(bank, knee_bend_deg=36.0, arch_frac=0.12, overall_deg=-132.0)
    # Snapmare
    p["snapmare_grab"]   = _piv(bank, idle_h, ("grapple_hold_dom", "grapple_lock", "grapple"), torso_deg=-10.0, lower_sy=0.94)
    p["snapmare_turn"]   = _piv(bank, idle_h, ("hg_nb_pivot", "hiptoss_pivot", "grapple"), torso_deg=-16.0, lower_sy=0.88, leg_spread=0.12)
    p["snapmare_pull"]   = _piv(bank, idle_h, ("whip_hurl", "hiptoss_hurl", "scoop_crouch"), torso_deg=-26.0, lower_sy=0.82, leg_spread=0.16, arm_extend=0.14)
    p["snapmare_kneel"]  = _piv(bank, idle_h, ("getup_knee", "kneel"), h_frac=0.78, torso_deg=-10.0)
    p["snapmare_ready"]  = _piv(bank, idle_h, ("idle", "walk1"), torso_deg=-4.0, lower_sy=0.98)
    p["vic_snap_lean"]   = _piv(bank, idle_h, ("grapple_headlock_vic", "gut_fold", "hit"), torso_deg=-24.0, lower_sy=0.92)
    p["vic_snap_invert"] = _sup(bank, knee_bend_deg=55.0, arch_frac=-0.18, overall_deg=155.0)
    p["vic_snap_seat"]   = _compose_seated_high_perch(bank["hit"], bank["kick"], idle_h, torso_deg=6.0, shin_deg=-22.0)
    # Arm Drag
    p["armdrag_catch"]   = _piv(bank, idle_h, ("grapple_reach", "grapple"), torso_deg=-10.0, arm_extend=0.14)
    p["armdrag_drop"]    = _piv(bank, idle_h, ("scoop_crouch", "getup_knee"), h_frac=0.82, torso_deg=16.0, leg_spread=0.18)
    p["armdrag_pull"]    = _sup(bank, knee_bend_deg=38.0, torso_tilt_deg=18.0, overall_deg=-16.0)
    p["armdrag_sit"]     = _piv(bank, idle_h, ("getup_push", "piledriver_sit"), h_frac=0.72, torso_deg=6.0)
    p["armdrag_kipup"]   = _sup(bank, knee_bend_deg=52.0, arch_frac=0.22, overall_deg=26.0)
    p["vic_armdrag_lift"] = _piv(bank, idle_h, ("fall", "hit"), torso_deg=-28.0, rot_deg=-24.0)
    p["vic_armdrag_arc"]  = _sup(bank, knee_bend_deg=42.0, arch_frac=-0.14, overall_deg=128.0)
    p["vic_armdrag_roll"] = _piv(bank, idle_h, ("roll_tuck", "vic_mat_bounce", "down"), h_frac=0.58)
    # Hip Toss v2 (R4C4 = hiptoss_reset is scale ref!)
    p["hiptoss_enter"]       = _piv(bank, idle_h, ("hiptoss_pivot", "grapple_lock", "grapple"), torso_deg=-8.0, lower_sy=0.94)
    p["hiptoss_load"]        = _piv(bank, idle_h, ("scoop_crouch", "hiptoss_pivot"), h_frac=0.88, torso_deg=-18.0, lower_sy=0.84, leg_spread=0.16)
    p["hiptoss_hurl"]        = _piv(bank, idle_h, ("hiptoss_hurl", "whip_hurl"), torso_deg=-16.0, leg_spread=0.14, arm_extend=0.18)
    p["hiptoss_follow"]      = _piv(bank, idle_h, ("whip_hurl", "punch2"), torso_deg=10.0, lower_sy=0.94, leg_spread=0.14)
    p["hiptoss_reset"]       = _piv(bank, idle_h, ("idle", "walk2"), h_frac=1.0, torso_deg=0.0)
    p["hiptoss_taunt_wrist"] = _piv(bank, idle_h, ("taunt_prep", "taunt_peak", "lift"), torso_deg=4.0)
    p["vic_hiptoss_load"]    = _piv(bank, idle_h, ("vic_cradled", "fall"), h_frac=0.92, rot_deg=-35.0)
    p["vic_hiptoss_apex"]    = _sup(bank, knee_bend_deg=24.0, arch_frac=-0.12, overall_deg=108.0)
    p["vic_hiptoss_drop"]    = _sup(bank, knee_bend_deg=18.0, arch_frac=0.06, overall_deg=28.0)
    p["vic_hiptoss_impact"]  = _sup(bank, knee_bend_deg=10.0, arch_frac=0.14, overall_deg=0.0)
    p["vic_hiptoss_slide"]   = _sup(bank, knee_bend_deg=4.0, arch_frac=0.02, overall_deg=0.0)
    p["vic_hiptoss_groan"]   = _sup(bank, knee_bend_deg=24.0, arch_frac=-0.10, overall_deg=0.0)
    return p


def _build_pack02_poses(bank: dict[str, pygame.Surface], idle_h: int, wid: str) -> dict[str, pygame.Surface]:
    """Pack 02 — Running, Rebound & Counter Attacks (Big Boot, Dropkick v2, Shoulder Block, Bulldog, Lou Thesz Press)."""
    p = {}
    # Big Boot (R0C0 = bigboot_chamber & R0C3 = bigboot_land are scale refs!)
    p["bigboot_chamber"]     = _piv(bank, idle_h, ("clinch_knee", "kick", "idle"), h_frac=1.0, torso_deg=8.0)
    p["bigboot_chamber_alt"] = _piv(bank, idle_h, ("clinch_knee", "kick"), h_frac=0.98, torso_deg=14.0, leg_spread=0.08)
    p["bigboot_extend"]      = _piv(bank, idle_h, ("kick",), h_frac=1.02, torso_deg=18.0, arm_extend=0.10)
    p["bigboot_hold"]        = _piv(bank, idle_h, ("kick",), h_frac=1.0, torso_deg=22.0, leg_spread=0.12)
    p["bigboot_land"]        = _piv(bank, idle_h, ("idle", "walk1"), h_frac=1.0, torso_deg=-4.0)
    p["vic_boot_jaw"]        = _piv(bank, idle_h, ("hit_snap", "hit"), torso_deg=26.0, leg_spread=0.10)
    p["vic_boot_flyback"]    = _bfall(bank, idle_h, "hit", 52.0)
    p["vic_boot_stumble"]    = _piv(bank, idle_h, ("hit_stagger", "dizzy_sway_l", "hit"), torso_deg=14.0, lower_sy=0.95)
    # Shoulder Block
    p["shblock_tuck"]            = _piv(bank, idle_h, ("run1", "cg_sp_coil"), torso_deg=-22.0, lower_sy=0.90, leg_spread=0.18)
    p["shblock_drive"]           = _piv(bank, idle_h, ("cg_sp_burst_1", "run2", "punch2"), torso_deg=-28.0, lower_sy=0.88, leg_spread=0.22, arm_extend=0.10)
    p["shblock_brake"]           = _piv(bank, idle_h, ("grapple_resist", "run2", "idle"), torso_deg=12.0, lower_sy=0.92, leg_spread=0.16)
    p["shblock_rebound_stagger"] = _bfall(bank, idle_h, "hit", 34.0)
    p["vic_chest_impact"]        = _piv(bank, idle_h, ("hit_snap", "cg_vic_sp_react", "hit"), torso_deg=22.0, lower_sy=0.94)
    p["vic_armor_recoil"]        = _piv(bank, idle_h, ("grapple_resist", "idle"), torso_deg=6.0, lower_sy=0.98)
    # Flying Dropkick v2
    p["dk_launch"]       = _piv(bank, idle_h, ("dive_launch", "dropkick", "kick"), h_frac=0.92, torso_deg=24.0, rot_deg=18.0)
    p["dk_extend_1"]     = _piv(bank, idle_h, ("dropkick", "kick"), h_frac=0.86, rot_deg=38.0)
    p["dk_extend_2"]     = _piv(bank, idle_h, ("dropkick", "kick"), h_frac=0.84, rot_deg=48.0)
    p["dk_apex_hold"]    = _piv(bank, idle_h, ("dropkick", "dive_apex"), h_frac=0.82, rot_deg=56.0)
    p["dk_land_back"]    = _sup(bank, knee_bend_deg=28.0, arch_frac=0.10, overall_deg=6.0)
    p["dk_roll_up"]      = _piv(bank, idle_h, ("roll_tuck", "getup_push", "getup_knee"), h_frac=0.68)
    p["vic_chest_blast"] = _bfall(bank, idle_h, "hit", 56.0)
    p["vic_dk_crumple"]  = _sup(bank, knee_bend_deg=34.0, arch_frac=-0.08, overall_deg=-10.0)
    # Running Bulldog
    p["bdog_grab"]            = _piv(bank, idle_h, ("grapple_hold_dom", "grapple_lock"), torso_deg=-12.0, lower_sy=0.94)
    p["bdog_headlock_clinch"] = _piv(bank, idle_h, ("hg_nb_hold", "grapple_hold_dom"), torso_deg=-16.0, lower_sy=0.92, arm_extend=0.10)
    p["bdog_run_1"]           = _piv(bank, idle_h, ("run1",), torso_deg=-16.0, lower_sy=0.94, leg_spread=0.14)
    p["bdog_run_2"]           = _piv(bank, idle_h, ("run2",), torso_deg=-20.0, lower_sy=0.92, leg_spread=0.18)
    p["bdog_leap"]            = _piv(bank, idle_h, ("dive_launch", "elbow_jump", "run2"), h_frac=0.88, rot_deg=-18.0)
    p["bdog_sit_impact"]      = _piv(bank, idle_h, ("piledriver_sit", "mg_pd_sit_impact", "getup_push"), h_frac=0.72)
    p["vic_bdog_bend"]        = _piv(bank, idle_h, ("grapple_headlock_vic", "gut_fold"), torso_deg=-28.0, lower_sy=0.90)
    p["vic_bdog_drag"]        = _piv(bank, idle_h, ("run1", "gut_fold"), torso_deg=-32.0, lower_sy=0.88, leg_spread=0.16)
    p["vic_bdog_air"]         = _prone(bank, arch_frac=-0.10, overall_deg=-18.0)
    p["vic_bdog_faceplant"]   = _prone(bank, arch_frac=0.16, overall_deg=0.0)
    p["vic_bdog_skid"]        = _prone(bank, arch_frac=0.04, overall_deg=0.0)
    # Lou Thesz Press
    p["thesz_leap"]          = _piv(bank, idle_h, ("dive_launch", "cg_sp_burst_1", "run2"), h_frac=0.90, torso_deg=-24.0, rot_deg=-14.0)
    p["thesz_mount"]         = _piv(bank, idle_h, ("pin_cover", "getup_knee", "kneel"), h_frac=0.74, torso_deg=-12.0)
    p["thesz_mount_posture"] = _piv(bank, idle_h, ("getup_knee", "kneel"), h_frac=0.78, torso_deg=4.0)
    p["thesz_punch_l"]       = _piv(bank, idle_h, ("getup_knee", "punch1"), h_frac=0.76, torso_deg=-16.0, arm_extend=0.14)
    p["thesz_punch_r"]       = _piv(bank, idle_h, ("getup_knee", "punch2"), h_frac=0.76, torso_deg=-24.0, arm_extend=0.22)
    p["thesz_popup_fist"]    = _piv(bank, idle_h, ("taunt_peak", "lift"), h_frac=1.0, torso_deg=6.0)
    p["vic_thesz_caught"]    = _piv(bank, idle_h, ("hit_snap", "cg_vic_sp_react", "hit"), torso_deg=24.0)
    p["vic_thesz_pinned"]    = _sup(bank, knee_bend_deg=18.0, arch_frac=0.08, overall_deg=0.0)
    p["vic_thesz_hit_l"]     = _sup(bank, knee_bend_deg=26.0, torso_tilt_deg=12.0, arch_frac=0.14, overall_deg=0.0)
    p["vic_thesz_hit_r"]     = _sup(bank, knee_bend_deg=20.0, torso_tilt_deg=-10.0, arch_frac=0.16, overall_deg=0.0)
    p["vic_thesz_cover"]     = _sup(bank, knee_bend_deg=32.0, arch_frac=-0.06, overall_deg=0.0)
    return p


def _build_pack03_poses(bank: dict[str, pygame.Surface], idle_h: int, wid: str) -> dict[str, pygame.Surface]:
    """Pack 03 — Core Classic Grapples & Slams (Scoop Powerslam, Sidewalk Slam, Samoan Drop, Snap Suplex, Atomic Drop v2)."""
    p = {}
    # Scoop Powerslam (R0C2 = pslam_shoulder_carry is scale ref!)
    p["pslam_catch"]          = _piv(bank, idle_h, ("grapple_lock", "grapple"), torso_deg=-10.0, lower_sy=0.94, leg_spread=0.10)
    p["pslam_scoop_low"]      = _piv(bank, idle_h, ("scoop_crouch", "cg_f5_prep_low"), h_frac=0.86, torso_deg=-18.0, lower_sy=0.82, leg_spread=0.16)
    p["pslam_shoulder_carry"] = _piv(bank, idle_h, ("cg_f5_carry_hold", "hg_sb_carry", "overhead_hold"), h_frac=1.0, torso_deg=4.0)
    p["pslam_strain_hold"]    = _piv(bank, idle_h, ("cg_f5_carry_settle", "grapple_resist", "scoop_crouch"), h_frac=0.92, torso_deg=-8.0, lower_sy=0.88, leg_spread=0.18)
    p["pslam_pivot_turn"]     = _piv(bank, idle_h, ("hg_sb_pivot_1", "cg_f5_pivot_turn", "run1"), torso_deg=-18.0, lower_sy=0.90, leg_spread=0.18)
    p["pslam_drive_slam"]     = _piv(bank, idle_h, ("hg_sb_impact_low", "cg_f5_impact_low", "getup_knee"), h_frac=0.78, torso_deg=-24.0)
    p["vic_pslam_tuck"]       = _piv(bank, idle_h, ("vic_cradled", "gut_fold"), h_frac=0.82, rot_deg=-30.0)
    p["vic_pslam_perched"]    = _prone(bank, arch_frac=-0.12, overall_deg=-8.0)
    p["vic_pslam_whip_arc"]   = _sup(bank, knee_bend_deg=34.0, arch_frac=-0.12, overall_deg=132.0)
    p["vic_pslam_mat_crush"]  = _sup(bank, knee_bend_deg=14.0, arch_frac=0.18, overall_deg=0.0)
    # Sidewalk Slam
    p["swslam_waist_hook"]  = _piv(bank, idle_h, ("grapple_waistlock", "grapple_lock"), torso_deg=-8.0, lower_sy=0.94)
    p["swslam_side_hoist"]  = _piv(bank, idle_h, ("hg_sb_carry", "scoop_crouch"), h_frac=0.96, torso_deg=6.0, leg_spread=0.14)
    p["swslam_apex_hold"]   = _piv(bank, idle_h, ("hg_sb_carry", "lift"), h_frac=1.0, torso_deg=10.0, leg_spread=0.12)
    p["swslam_pivot_step"]  = _piv(bank, idle_h, ("hg_sb_turn_34", "walk2"), torso_deg=-12.0, lower_sy=0.92, leg_spread=0.16)
    p["swslam_sitout_drop"] = _piv(bank, idle_h, ("hg_sb_impact_low", "piledriver_sit", "getup_knee"), h_frac=0.74, torso_deg=-14.0)
    p["vic_swslam_tucked"]  = _piv(bank, idle_h, ("vic_cradled", "hg_vic_sb_air"), h_frac=0.78, rot_deg=18.0)
    p["vic_swslam_horiz"]   = _sup(bank, knee_bend_deg=26.0, arch_frac=-0.06, overall_deg=12.0)
    p["vic_swslam_impact"]  = _sup(bank, knee_bend_deg=16.0, arch_frac=0.16, overall_deg=0.0)
    # Samoan Drop (R2C1 = samoan_carry_stand is scale ref!)
    p["samoan_fireman_load"] = _piv(bank, idle_h, ("cg_f5_prep_low", "scoop_crouch"), h_frac=0.88, torso_deg=-18.0, lower_sy=0.84)
    p["samoan_carry_stand"]  = _piv(bank, idle_h, ("cg_f5_carry_hold", "overhead_hold", "idle"), h_frac=1.0, torso_deg=4.0)
    p["samoan_step_set"]     = _piv(bank, idle_h, ("cg_f5_carry_settle", "walk1"), h_frac=0.96, torso_deg=10.0, leg_spread=0.14)
    p["samoan_leap_back"]    = _bfall(bank, idle_h, "lift", 46.0)
    p["samoan_bridge_land"]  = _sup(bank, knee_bend_deg=34.0, arch_frac=0.14, overall_deg=0.0)
    p["vic_samoan_drape"]    = _prone(bank, arch_frac=-0.16, overall_deg=0.0)
    p["vic_samoan_air_arch"] = _sup(bank, knee_bend_deg=28.0, arch_frac=-0.18, overall_deg=-24.0)
    p["vic_samoan_flatten"]  = _sup(bank, knee_bend_deg=12.0, arch_frac=0.18, overall_deg=0.0)
    # Snap Suplex
    p["snapsup_front_lock"]   = _piv(bank, idle_h, ("grapple_hold_dom", "mg_sup_crouch", "grapple"), torso_deg=-14.0, lower_sy=0.92)
    p["snapsup_whip_lift"]    = _piv(bank, idle_h, ("mg_sup_lift_mid", "suplex_hold"), h_frac=0.98, torso_deg=12.0)
    p["snapsup_fast_arch"]    = _piv(bank, idle_h, ("mg_sup_fall_2", "suplex_bridge"), h_frac=0.88, torso_deg=28.0)
    p["snapsup_land_back"]    = _piv(bank, idle_h, ("mg_sup_impact", "down"), h_frac=0.52)
    p["snapsup_sit_recovery"] = _piv(bank, idle_h, ("getup_push", "mg_sup_roll", "getup_knee"), h_frac=0.72)
    p["vic_snapsup_shoot"]    = _piv(bank, idle_h, ("mg_vic_sup_diag_up", "vic_cradled"), h_frac=0.92, rot_deg=32.0)
    p["vic_snapsup_whip_apex"] = _sup(bank, knee_bend_deg=20.0, arch_frac=-0.14, overall_deg=118.0)
    p["vic_snapsup_slam"]     = _sup(bank, knee_bend_deg=14.0, arch_frac=0.18, overall_deg=0.0)
    # Atomic Drop v2
    p["atom_rear_waist"]      = _piv(bank, idle_h, ("atomic_scoop", "grapple_waistlock"), torso_deg=-12.0, lower_sy=0.90)
    p["atom_rear_cinch"]      = _piv(bank, idle_h, ("grapple_waistlock", "scoop_crouch"), torso_deg=-6.0, lower_sy=0.88, leg_spread=0.14)
    p["atom_hoist_up"]        = _piv(bank, idle_h, ("atomic_hoist", "overhead_hold", "lift"), h_frac=1.02, torso_deg=8.0)
    p["atom_knee_cock"]       = _piv(bank, idle_h, ("clinch_knee", "atomic_knee_spike"), h_frac=0.94, torso_deg=6.0)
    p["atom_knee_spike"]      = _piv(bank, idle_h, ("atomic_knee_spike", "clinch_knee"), h_frac=0.90, torso_deg=-6.0, leg_spread=0.14)
    p["atom_shove_off"]       = _piv(bank, idle_h, ("whip_hurl", "punch2"), torso_deg=-12.0, arm_extend=0.18)
    p["vic_atom_hoisted"]     = _piv(bank, idle_h, ("hit", "idle"), h_frac=0.96, torso_deg=8.0, lower_sy=0.94)
    p["vic_atom_tailbone_hit"] = _piv(bank, idle_h, ("vic_tailbone_hop", "gut_fold", "hit"), h_frac=0.92, torso_deg=22.0, lower_sy=0.86)
    p["vic_atom_hop_clutch"]  = _piv(bank, idle_h, ("vic_tailbone_hop", "gut_clutch", "hit_stagger"), h_frac=0.94, torso_deg=16.0)
    p["vic_atom_stumble_fwd"] = _piv(bank, idle_h, ("dizzy_sway_l", "hit_stagger"), torso_deg=-14.0, lower_sy=0.94)
    return p


def _build_pack04_poses(bank: dict[str, pygame.Surface], idle_h: int, wid: str) -> dict[str, pygame.Surface]:
    """Pack 04 — Rear Waistlock & Technical Suplexes (German Suplex, Belly-to-Belly, Back Drop v2, Russian Leg Sweep, Full Nelson Slam)."""
    p = {}
    # German Suplex
    p["germ_waistlock"]   = _piv(bank, idle_h, ("grapple_waistlock", "grapple_lock"), torso_deg=-12.0, lower_sy=0.92)
    p["germ_arch_1"]      = _piv(bank, idle_h, ("mg_sup_apex", "suplex_hold"), h_frac=0.98, torso_deg=18.0)
    p["germ_arch_2"]      = _piv(bank, idle_h, ("mg_sup_fall_2", "suplex_bridge"), h_frac=0.88, torso_deg=34.0)
    p["germ_bridge"]      = _piv(bank, idle_h, ("suplex_bridge", "mg_sup_fall_3"), h_frac=0.68, rot_deg=14.0)
    p["germ_bridge_hold"] = _piv(bank, idle_h, ("suplex_bridge", "mg_sup_impact"), h_frac=0.64, rot_deg=20.0)
    p["germ_release"]     = _sup(bank, knee_bend_deg=26.0, arch_frac=0.14, overall_deg=-10.0)
    p["vic_germ_trapped"] = _piv(bank, idle_h, ("grapple_headlock_vic", "hit"), torso_deg=12.0, lower_sy=0.96)
    p["vic_germ_air_1"]   = _sup(bank, knee_bend_deg=24.0, arch_frac=-0.16, overall_deg=134.0)
    p["vic_germ_inv"]     = _sup(bank, knee_bend_deg=16.0, arch_frac=-0.10, overall_deg=102.0)
    p["vic_germ_spike"]   = _sup(bank, knee_bend_deg=32.0, arch_frac=0.18, overall_deg=22.0)
    # Belly-to-Belly Suplex
    p["b2b_clasp"]       = _piv(bank, idle_h, ("grapple_lock", "grapple_waistlock"), torso_deg=-8.0, lower_sy=0.92, leg_spread=0.12)
    p["b2b_catch_brace"] = _piv(bank, idle_h, ("grapple_resist", "scoop_crouch"), torso_deg=10.0, lower_sy=0.88, leg_spread=0.18)
    p["b2b_arch"]        = _piv(bank, idle_h, ("mg_sup_fall_1", "suplex_hold"), h_frac=0.96, torso_deg=24.0)
    p["b2b_release"]     = _bfall(bank, idle_h, "lift", 44.0)
    p["b2b_land"]        = _sup(bank, knee_bend_deg=24.0, arch_frac=0.10, overall_deg=0.0)
    p["vic_b2b_hugged"]  = _piv(bank, idle_h, ("grapple_lock", "hit"), torso_deg=10.0, lower_sy=0.94)
    p["vic_b2b_launch"]  = _sup(bank, knee_bend_deg=30.0, arch_frac=-0.14, overall_deg=140.0)
    p["vic_b2b_flip"]    = _sup(bank, knee_bend_deg=22.0, arch_frac=-0.10, overall_deg=96.0)
    p["vic_b2b_impact"]  = _sup(bank, knee_bend_deg=14.0, arch_frac=0.16, overall_deg=0.0)
    # Back Drop v2
    p["bdrop_duck"]      = _piv(bank, idle_h, ("backdrop_duck", "scoop_crouch"), h_frac=0.86, torso_deg=-22.0, lower_sy=0.84)
    p["bdrop_hip_set"]   = _piv(bank, idle_h, ("scoop_crouch", "grapple_waistlock"), h_frac=0.90, torso_deg=-10.0, lower_sy=0.88, leg_spread=0.14)
    p["bdrop_hoist"]     = _piv(bank, idle_h, ("backdrop_launch", "suplex_hold", "lift"), h_frac=1.0, torso_deg=14.0)
    p["bdrop_fall"]      = _bfall(bank, idle_h, "lift", 48.0)
    p["bdrop_impact"]    = _sup(bank, knee_bend_deg=20.0, arch_frac=0.12, overall_deg=0.0)
    p["vic_bdrop_lock"]  = _piv(bank, idle_h, ("hit", "grapple_lock"), torso_deg=12.0)
    p["vic_bdrop_high"]  = _sup(bank, knee_bend_deg=22.0, arch_frac=-0.14, overall_deg=116.0)
    p["vic_bdrop_desc"]  = _sup(bank, knee_bend_deg=18.0, arch_frac=0.06, overall_deg=32.0)
    p["vic_bdrop_impact"] = _sup(bank, knee_bend_deg=12.0, arch_frac=0.18, overall_deg=0.0)
    # Russian Leg Sweep
    p["rls_hook"]       = _piv(bank, idle_h, ("hg_nb_hold", "grapple_hold_dom"), torso_deg=-6.0, lower_sy=0.96)
    p["rls_leg_trip"]   = _piv(bank, idle_h, ("hg_nb_pivot", "kick"), torso_deg=12.0, lower_sy=0.92, leg_spread=0.18)
    p["rls_sweep"]      = _piv(bank, idle_h, ("hg_nb_fall_diag", "fall"), h_frac=0.84, rot_deg=22.0)
    p["rls_land"]       = _sup(bank, knee_bend_deg=16.0, arch_frac=0.12, overall_deg=0.0)
    p["vic_rls_hooked"] = _piv(bank, idle_h, ("hg_vic_nb_turn_1", "hit"), torso_deg=10.0)
    p["vic_rls_fall"]   = _bfall(bank, idle_h, "hit", 54.0)
    p["vic_rls_impact"] = _sup(bank, knee_bend_deg=14.0, arch_frac=0.18, overall_deg=0.0)
    # Full Nelson Slam (R3C7 = fn_lock & R4C2 = fn_release are scale refs!)
    p["fn_lock"]         = _piv(bank, idle_h, ("grapple_waistlock", "grapple_hold_dom", "grapple"), h_frac=1.0, torso_deg=-6.0)
    p["fn_shake_strain"] = _piv(bank, idle_h, ("grapple_drive", "grapple_waistlock"), h_frac=0.98, torso_deg=8.0, leg_spread=0.14)
    p["fn_lift"]         = _piv(bank, idle_h, ("overhead_hold", "cg_re_hoist_hi", "lift"), h_frac=1.02, torso_deg=10.0)
    p["fn_whip"]         = _piv(bank, idle_h, ("whip_hurl", "hg_pb_drive_1", "punch2"), h_frac=0.96, torso_deg=-22.0, arm_extend=0.18)
    p["fn_release"]      = _piv(bank, idle_h, ("taunt_prep", "idle"), h_frac=1.0, torso_deg=4.0)
    p["vic_fn_trapped"]  = _compose_crucifix_upright(bank["lift"], idle_h, arm_out_deg=34.0)
    p["vic_fn_dangling"] = _compose_crucifix_upright(bank["lift"], idle_h, arm_out_deg=46.0, overall_deg=-10.0)
    p["vic_fn_desc"]     = _sup(bank, knee_bend_deg=24.0, arch_frac=-0.08, overall_deg=30.0)
    p["vic_fn_impact"]   = _sup(bank, knee_bend_deg=12.0, arch_frac=0.18, overall_deg=0.0)
    return p


def _build_pack05_poses(bank: dict[str, pygame.Surface], idle_h: int, wid: str) -> dict[str, pygame.Surface]:
    """Pack 05 — Ground Attacks & Classic Submissions (Leg Drop, Fist Drop, Boston Crab, Camel Clutch, Abdominal Stretch)."""
    p = {}
    # Leg Drop & Fist Drop (R0C3 = fdrop_windup is scale ref!)
    p["legdrop_run_hop"]    = _piv(bank, idle_h, ("run2", "elbow_jump"), h_frac=0.96, torso_deg=-12.0, leg_spread=0.16)
    p["legdrop_jump"]       = _piv(bank, idle_h, ("kick", "dropkick"), h_frac=0.94, torso_deg=20.0, rot_deg=14.0)
    p["legdrop_apex"]       = _piv(bank, idle_h, ("dropkick", "kick"), h_frac=0.86, rot_deg=36.0)
    p["legdrop_land"]       = _compose_seated_high_perch(bank["hit"], bank["kick"], idle_h, torso_deg=14.0, shin_deg=-8.0)
    p["legdrop_sit_bounce"] = _compose_seated_high_perch(bank["idle"], bank["kick"], idle_h, torso_deg=22.0, shin_deg=-16.0)
    p["fdrop_windup"]       = _piv(bank, idle_h, ("taunt_peak", "punch1", "lift"), h_frac=1.0, torso_deg=8.0)
    p["fdrop_taunt_shake"]  = _piv(bank, idle_h, ("taunt_prep", "taunt_peak"), h_frac=1.0, torso_deg=-6.0)
    p["fdrop_leap"]         = _piv(bank, idle_h, ("elbow_jump", "dive_launch", "punch2"), h_frac=0.90, torso_deg=-18.0, rot_deg=-16.0)
    p["fdrop_impact"]       = _piv(bank, idle_h, ("elbow_impact", "knee_drop_land", "getup_knee"), h_frac=0.68, torso_deg=-20.0)
    p["fdrop_kneel_follow"] = _piv(bank, idle_h, ("getup_knee", "kneel"), h_frac=0.76, torso_deg=-8.0)
    # Boston Crab
    p["crab_grab"]           = _piv(bank, idle_h, ("scoop_crouch", "hair_pull_reach"), h_frac=0.86, torso_deg=-24.0, lower_sy=0.86)
    p["crab_ankle_cinch"]    = _piv(bank, idle_h, ("scoop_crouch", "grapple_lock"), h_frac=0.90, torso_deg=-16.0, lower_sy=0.88)
    p["crab_stepover"]       = _piv(bank, idle_h, ("clinch_knee", "walk2"), h_frac=0.96, torso_deg=-8.0, leg_spread=0.18)
    p["crab_sit_1"]          = _piv(bank, idle_h, ("piledriver_sit", "mg_pd_sit_impact", "scoop_crouch"), h_frac=0.84, torso_deg=16.0, lower_sy=0.84)
    p["crab_sit_2"]          = _piv(bank, idle_h, ("piledriver_sit", "scoop_crouch"), h_frac=0.80, torso_deg=24.0, lower_sy=0.80)
    p["crab_single_leg_var"] = _piv(bank, idle_h, ("getup_knee", "piledriver_sit"), h_frac=0.82, torso_deg=18.0)
    p["vic_crab_turn"]       = _piv(bank, idle_h, ("roll_tuck", "vic_mat_bounce"), h_frac=0.56, rot_deg=-14.0)
    p["vic_crab_prone"]      = _prone(bank, arch_frac=0.02, overall_deg=0.0)
    p["vic_crab_arch_1"]     = _prone(bank, arch_frac=0.22, overall_deg=-6.0)
    p["vic_crab_arch_2"]     = _prone(bank, arch_frac=0.30, overall_deg=-10.0)
    p["vic_crab_crawl"]      = _prone(bank, arch_frac=0.12, overall_deg=0.0, width_sx=1.06)
    p["vic_crab_rope_reach"] = _prone(bank, arch_frac=0.16, overall_deg=4.0, width_sx=1.08)
    # Camel Clutch
    p["clutch_mount"]            = _piv(bank, idle_h, ("getup_knee", "pin_cover"), h_frac=0.78, torso_deg=-12.0)
    p["clutch_thigh_hook"]       = _piv(bank, idle_h, ("getup_knee", "kneel"), h_frac=0.76, torso_deg=-18.0)
    p["clutch_lock"]             = _piv(bank, idle_h, ("getup_knee", "grapple_hold_dom"), h_frac=0.78, torso_deg=6.0)
    p["clutch_pull_1"]           = _piv(bank, idle_h, ("getup_knee", "grapple_resist"), h_frac=0.78, torso_deg=18.0)
    p["clutch_pull_2"]           = _piv(bank, idle_h, ("getup_knee", "grapple_resist"), h_frac=0.76, torso_deg=26.0)
    p["clutch_knee_brace"]       = _piv(bank, idle_h, ("getup_knee", "kneel"), h_frac=0.74, torso_deg=14.0, leg_spread=0.14)
    p["vic_clutch_lift"]         = _prone(bank, arch_frac=0.24, overall_deg=-8.0)
    p["vic_clutch_strain_1"]     = _prone(bank, arch_frac=0.32, overall_deg=-12.0)
    p["vic_clutch_strain_2"]     = _prone(bank, arch_frac=0.38, overall_deg=-16.0)
    p["vic_clutch_escape_surge"] = _piv(bank, idle_h, ("getup_push", "getup_elbow"), h_frac=0.66, torso_deg=-10.0)
    # Abdominal Stretch (R2C6 = ab_enter is scale ref!)
    p["ab_enter"]            = _piv(bank, idle_h, ("grapple_lock", "grapple"), h_frac=1.0, torso_deg=-6.0)
    p["ab_grapevine_set"]    = _piv(bank, idle_h, ("grapple_waistlock", "walk2"), h_frac=0.98, torso_deg=-10.0, leg_spread=0.18)
    p["ab_lock"]             = _piv(bank, idle_h, ("grapple_hold_dom", "grapple_waistlock"), h_frac=0.98, torso_deg=10.0, leg_spread=0.14)
    p["ab_wrench"]           = _piv(bank, idle_h, ("grapple_resist", "grapple_hold_dom"), h_frac=0.96, torso_deg=20.0, leg_spread=0.18)
    p["ab_rope_cheat"]       = _piv(bank, idle_h, ("grapple_resist", "whip_pull"), h_frac=0.96, torso_deg=26.0, arm_extend=0.18)
    p["ab_ref_glance"]       = _piv(bank, idle_h, ("taunt_prep", "grapple_lock"), h_frac=0.98, torso_deg=6.0)
    p["vic_ab_caught"]       = _piv(bank, idle_h, ("hit_stagger", "grapple_headlock_vic"), torso_deg=14.0)
    p["vic_ab_stretch"]      = _piv(bank, idle_h, ("hit_snap", "hit"), torso_deg=26.0, leg_spread=0.16)
    p["vic_ab_strain_1"]     = _piv(bank, idle_h, ("hit_snap", "gut_clutch"), torso_deg=32.0, leg_spread=0.18)
    p["vic_ab_strain_2"]     = _piv(bank, idle_h, ("hit_snap", "hit"), torso_deg=38.0, leg_spread=0.20)
    p["vic_ab_rope_pull"]    = _piv(bank, idle_h, ("hit_snap", "fall"), torso_deg=42.0, leg_spread=0.20)
    p["vic_ab_hip_counter"]  = _piv(bank, idle_h, ("hiptoss_hurl", "whip_hurl"), torso_deg=-18.0, arm_extend=0.16)
    return p


def _build_pack06_poses(bank: dict[str, pygame.Surface], idle_h: int, wid: str) -> dict[str, pygame.Surface]:
    """Pack 06 — Corner Turnbuckle & Top-Rope High-Flying (10-Punch, Stinger Splash/Avalanche, Superplex, Crossbody, Frog Splash)."""
    p = {}
    # Corner 10-Punch
    p["c10_climb"]     = _piv(bank, idle_h, ("climb_l", "top_rope_ready"), h_frac=0.96, torso_deg=-8.0)
    p["c10_wind"]      = _piv(bank, idle_h, ("punch1", "taunt_prep"), h_frac=0.96, torso_deg=14.0)
    p["c10_punch"]     = _piv(bank, idle_h, ("punch2",), h_frac=0.96, torso_deg=-16.0, arm_extend=0.20)
    p["c10_punch_alt"] = _piv(bank, idle_h, ("punch2", "punch1"), h_frac=0.96, torso_deg=-22.0, arm_extend=0.24)
    p["c10_fist_pump"] = _piv(bank, idle_h, ("taunt_peak", "celebrate_arms", "lift"), h_frac=1.02, torso_deg=6.0)
    p["c10_hop_off"]   = _piv(bank, idle_h, ("dive_launch", "idle"), h_frac=0.92, torso_deg=10.0)
    p["vic_c10_hit_1"] = _piv(bank, idle_h, ("corner_stun", "hit_snap"), torso_deg=16.0)
    p["vic_c10_hit_2"] = _piv(bank, idle_h, ("hit_snap", "corner_stun"), torso_deg=26.0, lower_sy=0.94)
    p["vic_c10_slump"] = _piv(bank, idle_h, ("gut_fold", "getup_knee"), h_frac=0.80, torso_deg=-14.0)
    # Stinger Splash / Corner Avalanche
    p["csplash_leap"]        = _piv(bank, idle_h, ("dive_launch", "run2"), h_frac=0.94, torso_deg=-20.0, rot_deg=-12.0)
    p["csplash_impact"]      = _piv(bank, idle_h, ("dive_apex", "cg_sp_contact_drive", "punch2"), h_frac=0.92, torso_deg=-16.0, arm_extend=0.14)
    p["csplash_land"]        = _piv(bank, idle_h, ("scoop_crouch", "idle"), h_frac=0.92, torso_deg=-8.0, lower_sy=0.90)
    p["csplash_backpedal"]   = _piv(bank, idle_h, ("walk2", "grapple_resist"), h_frac=0.98, torso_deg=10.0)
    p["cavalanche_charge"]   = _piv(bank, idle_h, ("run1", "cg_sp_burst_1"), h_frac=0.98, torso_deg=-24.0, lower_sy=0.92, leg_spread=0.18)
    p["cavalanche_crush"]    = _piv(bank, idle_h, ("cg_sp_contact_drive", "grapple_drive"), h_frac=0.96, torso_deg=-18.0, lower_sy=0.90, leg_spread=0.20)
    p["vic_csplash_squash"]  = _piv(bank, idle_h, ("corner_stun", "gut_fold", "hit"), torso_deg=22.0, lower_sy=0.88)
    p["vic_csplash_rebound"] = _piv(bank, idle_h, ("hit_stagger", "dizzy_sway_r"), torso_deg=-16.0, lower_sy=0.92)
    # Superplex (R1C4 = splex_hoist is scale ref!)
    p["splex_hoist"]         = _piv(bank, idle_h, ("grapple_hold_dom", "mg_sup_lift_mid", "grapple"), h_frac=1.0, torso_deg=-8.0)
    p["splex_step_up"]       = _piv(bank, idle_h, ("climb_l", "clinch_knee"), h_frac=0.98, torso_deg=-12.0)
    p["splex_lock_top"]      = _piv(bank, idle_h, ("mg_sup_apex", "suplex_hold"), h_frac=1.0, torso_deg=10.0)
    p["splex_arc_1"]         = _piv(bank, idle_h, ("mg_sup_fall_1", "suplex_bridge"), h_frac=0.92, rot_deg=26.0)
    p["splex_arc_2"]         = _piv(bank, idle_h, ("mg_sup_fall_3", "suplex_bridge"), h_frac=0.84, rot_deg=48.0)
    p["splex_impact"]        = _sup(bank, knee_bend_deg=20.0, arch_frac=0.18, overall_deg=0.0)
    p["vic_splex_perch"]     = _compose_seated_high_perch(bank["hit"], bank["kick"], idle_h, torso_deg=4.0, shin_deg=-72.0)
    p["vic_splex_dazed_top"] = _compose_seated_high_perch(bank["dizzy_sway_l"] if "dizzy_sway_l" in bank else bank["hit"], bank["kick"], idle_h, torso_deg=16.0, shin_deg=-68.0)
    p["vic_splex_lock_top"]  = _piv(bank, idle_h, ("mg_vic_sup_diag_up", "vic_cradled"), h_frac=0.94, rot_deg=34.0)
    p["vic_splex_inv_1"]     = _sup(bank, knee_bend_deg=16.0, arch_frac=-0.12, overall_deg=104.0)
    p["vic_splex_inv_2"]     = _sup(bank, knee_bend_deg=20.0, arch_frac=-0.10, overall_deg=54.0)
    p["vic_splex_impact"]    = _sup(bank, knee_bend_deg=12.0, arch_frac=0.20, overall_deg=0.0)
    # Flying Crossbody (R3C1 = vic_brace is scale ref!)
    p["xbody_launch"]      = _piv(bank, idle_h, ("dive_launch", "elbow_jump"), h_frac=0.90, rot_deg=-24.0)
    p["xbody_soar"]        = _prone(bank, arch_frac=-0.08, overall_deg=-10.0)
    p["xbody_impact"]      = _prone(bank, arch_frac=0.12, overall_deg=8.0)
    p["xbody_roll_cover"]  = _piv(bank, idle_h, ("pin_cover", "roll_tuck"), h_frac=0.62)
    p["vic_brace"]         = _piv(bank, idle_h, ("grapple_resist", "idle"), h_frac=1.0, torso_deg=6.0)
    p["vic_xbody_caught"]  = _bfall(bank, idle_h, "hit", 46.0)
    p["vic_xbody_flatten"] = _sup(bank, knee_bend_deg=18.0, arch_frac=0.16, overall_deg=0.0)
    # Frog Splash
    p["frog_launch"]       = _piv(bank, idle_h, ("dive_launch", "top_rope_ready"), h_frac=0.92, rot_deg=-28.0)
    p["frog_tuck"]         = _piv(bank, idle_h, ("roll_tuck", "knee_drop_tuck"), h_frac=0.68, rot_deg=-18.0)
    p["frog_apex_spread"]  = _prone(bank, arch_frac=-0.22, overall_deg=-4.0, width_sx=1.06)
    p["frog_extend"]       = _prone(bank, arch_frac=-0.12, overall_deg=14.0)
    p["frog_impact"]       = _prone(bank, arch_frac=0.20, overall_deg=0.0)
    p["frog_bounce"]       = _prone(bank, arch_frac=0.26, overall_deg=-8.0)
    p["frog_rib_clutch"]   = _piv(bank, idle_h, ("getup_elbow", "getup_knee"), h_frac=0.68, torso_deg=-14.0)
    p["vic_frog_flattened"] = _sup(bank, knee_bend_deg=14.0, arch_frac=0.22, overall_deg=0.0)
    return p


def _build_pack07_poses(bank: dict[str, pygame.Surface], idle_h: int, wid: str) -> dict[str, pygame.Surface]:
    """Pack 07 — Heel Dirty Tactics & Tag Team Double Teams (Low Blow, Eye Rake v2, Hair-Pull Mat Slam, Double Clothesline, Hart Attack)."""
    p = {}
    # Low Blow
    p["lblow_drop"]        = _piv(bank, idle_h, ("getup_knee", "scoop_crouch"), h_frac=0.82, torso_deg=-14.0)
    p["lblow_strike"]      = _piv(bank, idle_h, ("punch2", "getup_knee"), h_frac=0.86, torso_deg=-20.0, arm_extend=0.22)
    p["lblow_mule_kick"]   = _piv(bank, idle_h, ("kick",), h_frac=0.94, torso_deg=-18.0, flip_x=False)
    p["lblow_smirk"]       = _piv(bank, idle_h, ("taunt_prep", "taunt_peak"), h_frac=1.0, torso_deg=6.0)
    p["lblow_dust_hands"]  = _piv(bank, idle_h, ("idle", "taunt_prep"), h_frac=1.0, torso_deg=-2.0)
    p["lblow_ref_peek"]    = _piv(bank, idle_h, ("grapple_lock", "idle"), h_frac=0.98, torso_deg=8.0)
    p["vic_lblow_jolt"]    = _piv(bank, idle_h, ("gut_fold", "hit_snap"), h_frac=0.94, torso_deg=-18.0, lower_sy=0.90)
    p["vic_lblow_kneel"]   = _piv(bank, idle_h, ("getup_knee", "gut_clutch", "kneel"), h_frac=0.76, torso_deg=-20.0)
    p["vic_lblow_crumple"] = _sup(bank, knee_bend_deg=44.0, arch_frac=-0.10, overall_deg=0.0)
    # Eye Rake v2 (R0C5 = erake_wind is scale ref!)
    p["erake_wind"]        = _piv(bank, idle_h, ("eye_rake_wind", "punch1", "grapple"), h_frac=1.0, torso_deg=8.0)
    p["erake_swipe"]       = _piv(bank, idle_h, ("eye_rake_swipe", "punch2"), h_frac=1.0, torso_deg=-14.0, arm_extend=0.20)
    p["erake_thumb_jab"]   = _piv(bank, idle_h, ("eye_rake_swipe", "punch2"), h_frac=0.98, torso_deg=-18.0, arm_extend=0.24)
    p["erake_laugh"]       = _piv(bank, idle_h, ("taunt_peak", "taunt_prep"), h_frac=1.0, torso_deg=10.0)
    p["erake_ref_plead"]   = _piv(bank, idle_h, ("taunt_prep", "lift", "idle"), h_frac=1.0, torso_deg=-4.0)
    p["vic_erake_flinch"]  = _piv(bank, idle_h, ("vic_blinded", "hit_snap"), torso_deg=18.0)
    p["vic_blinded_1"]     = _piv(bank, idle_h, ("vic_blinded", "hit_stagger"), torso_deg=10.0, lower_sy=0.96)
    p["vic_blinded_2"]     = _piv(bank, idle_h, ("vic_blinded", "dizzy_sway_l"), torso_deg=-12.0, lower_sy=0.94)
    p["vic_blinded_grope"] = _piv(bank, idle_h, ("vic_blinded", "dizzy_sway_r"), torso_deg=-18.0, arm_extend=0.14)
    # Hair-Pull Mat Slam (R1C5 = hairslam_finish is scale ref!)
    p["hairslam_grab"]      = _piv(bank, idle_h, ("hair_pull_reach", "grapple_waistlock"), h_frac=0.96, torso_deg=-14.0)
    p["hairslam_back_rake"] = _piv(bank, idle_h, ("punch2", "eye_rake_swipe"), h_frac=0.98, torso_deg=-18.0, arm_extend=0.16)
    p["hairslam_whip"]      = _piv(bank, idle_h, ("whip_hurl", "hiptoss_hurl"), h_frac=0.96, torso_deg=18.0, arm_extend=0.18)
    p["hairslam_finish"]    = _piv(bank, idle_h, ("idle", "taunt_prep"), h_frac=1.0, torso_deg=4.0)
    p["hairslam_strut"]     = _piv(bank, idle_h, ("taunt_peak", "walk2"), h_frac=1.0, torso_deg=8.0)
    p["vic_hair_yank"]      = _piv(bank, idle_h, ("hit_snap", "hit"), torso_deg=24.0)
    p["vic_hair_arc"]       = _bfall(bank, idle_h, "hit", 52.0)
    p["vic_hair_mat_slap"]  = _sup(bank, knee_bend_deg=14.0, arch_frac=0.16, overall_deg=0.0)
    # Double Clothesline
    p["dt_apron_reach"] = _piv(bank, idle_h, ("grapple_reach", "run1"), h_frac=0.98, torso_deg=-14.0, arm_extend=0.14)
    p["dt_sync_prep"]   = _piv(bank, idle_h, ("run1", "punch1"), h_frac=0.96, torso_deg=-16.0, leg_spread=0.14)
    p["dt_twin_lariat"] = _piv(bank, idle_h, ("punch2", "run2"), h_frac=0.98, torso_deg=-20.0, leg_spread=0.20, arm_extend=0.24)
    p["dt_step_back"]   = _piv(bank, idle_h, ("walk2", "grapple_resist"), h_frac=0.98, torso_deg=10.0)
    p["dt_double_flex"] = _piv(bank, idle_h, ("celebrate_arms", "taunt_peak", "lift"), h_frac=1.02, torso_deg=4.0)
    p["vic_dt_trapped"] = _piv(bank, idle_h, ("hit_stagger", "grapple_lock"), torso_deg=8.0)
    p["vic_dt_launch"]  = _sup(bank, knee_bend_deg=38.0, arch_frac=-0.16, overall_deg=148.0)
    # Hart Attack
    p["hart_bearhug"]      = _piv(bank, idle_h, ("grapple_waistlock", "grapple_lock"), h_frac=0.98, torso_deg=-10.0, lower_sy=0.94)
    p["hart_bearhug_lift"] = _piv(bank, idle_h, ("overhead_hold", "grapple_waistlock", "lift"), h_frac=1.02, torso_deg=8.0)
    p["hart_lariat_wind"]  = _piv(bank, idle_h, ("run1", "punch1"), h_frac=0.96, torso_deg=-18.0, leg_spread=0.16)
    p["hart_fly_lariat"]   = _piv(bank, idle_h, ("dive_launch", "punch2", "run2"), h_frac=0.92, torso_deg=-24.0, rot_deg=-12.0, arm_extend=0.22)
    p["hart_hit"]          = _piv(bank, idle_h, ("punch2", "whip_hurl"), h_frac=0.96, torso_deg=-22.0, leg_spread=0.18, arm_extend=0.24)
    p["hart_release"]      = _piv(bank, idle_h, ("taunt_prep", "idle"), h_frac=1.0, torso_deg=6.0)
    p["hart_cover_ready"]  = _piv(bank, idle_h, ("pin_cover", "getup_knee"), h_frac=0.76, torso_deg=-12.0)
    p["hart_partner_exit"] = _piv(bank, idle_h, ("walk2", "run1"), h_frac=0.98, torso_deg=-8.0)
    p["vic_hart_held"]     = _piv(bank, idle_h, ("grapple_headlock_vic", "hit_stagger"), torso_deg=12.0)
    p["vic_hart_neck_snap"] = _bfall(bank, idle_h, "hit", 48.0)
    p["vic_hart_whip_flip"] = _sup(bank, knee_bend_deg=44.0, arch_frac=-0.18, overall_deg=144.0)
    return p


def _build_pack08_poses(bank: dict[str, pygame.Surface], idle_h: int, wid: str) -> dict[str, pygame.Surface]:
    """Pack 08 — Flagship Finishers & PPV Spectacles (Chokeslam, Tombstone, Stunner v2, Sweet Chin Music v2)."""
    p = {}
    is_austin = (wid == "austin")
    is_hbk = (wid == "hbk")

    # Chokeslam (R0C0 = cslam_grab is scale ref!)
    p["cslam_grab"]       = _piv(bank, idle_h, ("choke_grab", "grapple_lock", "grapple"), h_frac=1.0, torso_deg=-6.0, arm_extend=0.14)
    p["cslam_glare"]      = _piv(bank, idle_h, ("choke_wrench", "choke_grab", "taunt_prep"), h_frac=1.02, torso_deg=4.0, arm_extend=0.16)
    p["cslam_lift_mid"]   = _piv(bank, idle_h, ("overhead_hold", "lift"), h_frac=1.04, torso_deg=8.0, arm_extend=0.10)
    p["cslam_apex"]       = _piv(bank, idle_h, ("cg_re_hoist_hi", "overhead_hold", "lift"), h_frac=1.06, torso_deg=10.0)
    p["cslam_drive"]      = _piv(bank, idle_h, ("hg_pb_drive_1", "slam_drive", "whip_hurl"), h_frac=0.94, torso_deg=-22.0, lower_sy=0.88, leg_spread=0.18, arm_extend=0.18)
    p["cslam_impact"]     = _piv(bank, idle_h, ("hg_pb_impact_recoil", "getup_knee", "scoop_crouch"), h_frac=0.82, torso_deg=-26.0, lower_sy=0.80, leg_spread=0.22)
    p["cslam_stand"]      = _piv(bank, idle_h, ("celebrate_arms", "taunt_peak", "lift"), h_frac=1.02, torso_deg=4.0)
    p["vic_cslam_choked"] = _piv(bank, idle_h, ("vic_choked", "hit_stagger"), torso_deg=10.0)
    p["vic_cslam_kick"]   = _piv(bank, idle_h, ("vic_choked", "fall", "hit"), h_frac=0.96, torso_deg=16.0, leg_spread=0.16)
    p["vic_cslam_air_1"]  = _compose_crucifix_upright(bank["lift"], idle_h, arm_out_deg=38.0, overall_deg=-6.0)
    p["vic_cslam_apex"]   = _compose_crucifix_upright(bank["lift"], idle_h, arm_out_deg=52.0, overall_deg=8.0)
    p["vic_cslam_desc"]   = _sup(bank, knee_bend_deg=20.0, arch_frac=-0.08, overall_deg=24.0)
    p["vic_cslam_impact"] = _sup(bank, knee_bend_deg=12.0, arch_frac=0.20, overall_deg=0.0)

    # Tombstone Piledriver (R1C7 = tomb_hold_tall is scale ref!)
    p["tomb_scoop"]        = _piv(bank, idle_h, ("scoop_crouch", "mg_pd_wide_crouch"), h_frac=0.88, torso_deg=-18.0, lower_sy=0.84)
    p["tomb_invert"]       = _piv(bank, idle_h, ("mg_pd_lift_mid", "grapple_waistlock", "lift"), h_frac=0.98, torso_deg=6.0)
    p["tomb_hold_tall"]    = _piv(bank, idle_h, ("mg_pd_apex_hold", "grapple_hold_dom", "idle"), h_frac=1.0, torso_deg=2.0)
    p["tomb_jump"]         = _piv(bank, idle_h, ("mg_pd_drop_1", "mg_pd_apex_hold", "idle"), h_frac=0.98, torso_deg=0.0, lower_sy=0.96)
    p["tomb_kneel_impact"] = _piv(bank, idle_h, ("getup_knee", "kneel"), h_frac=0.76, torso_deg=2.0)
    p["tomb_release"]      = _piv(bank, idle_h, ("getup_knee", "taunt_prep"), h_frac=0.80, torso_deg=8.0, arm_extend=0.12)
    p["tomb_pin_cross"]    = _piv(bank, idle_h, ("pin_cover", "getup_knee"), h_frac=0.72, torso_deg=-10.0)
    p["vic_tomb_flip_1"]   = _piv(bank, idle_h, ("mg_vic_pd_diag_inv", "vic_cradled"), h_frac=0.92, rot_deg=42.0)
    p["vic_tomb_flip_2"]   = _piv(bank, idle_h, ("mg_vic_pd_inverted", "mg_vic_sup_inverted"), h_frac=0.96, rot_deg=12.0)
    p["vic_tomb_inverted"] = _piv(bank, idle_h, ("mg_vic_pd_inverted",), h_frac=0.98) if "mg_vic_pd_inverted" in bank else _sup(bank, knee_bend_deg=8.0, overall_deg=92.0)
    p["vic_tomb_drop"]     = _piv(bank, idle_h, ("mg_vic_pd_drop", "mg_vic_pd_inverted"), h_frac=0.96) if "mg_vic_pd_drop" in bank else _sup(bank, knee_bend_deg=6.0, overall_deg=90.0)
    p["vic_tomb_spike"]    = _piv(bank, idle_h, ("mg_vic_pd_impact", "mg_vic_pd_drop"), h_frac=0.90) if "mg_vic_pd_impact" in bank else _sup(bank, knee_bend_deg=12.0, overall_deg=90.0)
    p["vic_tomb_collapse"] = _sup(bank, knee_bend_deg=14.0, arch_frac=0.12, overall_deg=0.0)

    # Stone Cold Stunner v2 (uses Austin's own bespoke fin_00..fin_12 when wid == "austin"!)
    p["stun_kick"]       = _piv(bank, idle_h, ("fin_00", "kick") if is_austin else ("kick",), h_frac=0.98, torso_deg=8.0)
    p["stun_pivot_lock"] = _piv(bank, idle_h, ("fin_05", "hg_nb_hold") if is_austin else ("hg_nb_hold", "grapple_hold_dom"), h_frac=0.98, torso_deg=-8.0)
    p["stun_drop"]       = _piv(bank, idle_h, ("fin_08", "piledriver_sit") if is_austin else ("piledriver_sit", "mg_pd_drop_2"), h_frac=0.84, torso_deg=10.0)
    p["stun_sit_impact"] = _piv(bank, idle_h, ("fin_10", "piledriver_sit") if is_austin else ("mg_pd_sit_impact", "piledriver_sit"), h_frac=0.74, torso_deg=14.0)
    p["stun_sit_recoil"] = _piv(bank, idle_h, ("fin_11", "getup_push") if is_austin else ("getup_push", "piledriver_sit"), h_frac=0.76, torso_deg=22.0)
    p["vic_gut_fold"]    = _piv(bank, idle_h, ("gut_fold", "gut_clutch", "hit"), h_frac=0.90, torso_deg=-26.0, lower_sy=0.90)
    p["vic_stun_hooked"] = _piv(bank, idle_h, ("grapple_headlock_vic", "gut_fold"), h_frac=0.92, torso_deg=-20.0)
    p["vic_stun_snap"]   = _piv(bank, idle_h, ("hit_snap", "hit"), h_frac=0.96, torso_deg=28.0)
    p["vic_stun_launch"] = _sup(bank, knee_bend_deg=38.0, arch_frac=-0.20, overall_deg=-48.0)
    p["vic_stun_flip"]   = _sup(bank, knee_bend_deg=44.0, arch_frac=-0.16, overall_deg=-138.0)

    # Sweet Chin Music v2 (uses HBK's own bespoke fin_00..fin_11 when wid == "hbk"!)
    p["scm_stomp_1"]       = _piv(bank, idle_h, ("fin_01", "clinch_knee") if is_hbk else ("clinch_knee", "taunt_prep"), h_frac=0.98, torso_deg=-6.0)
    p["scm_stomp_2"]       = _piv(bank, idle_h, ("fin_02", "scoop_crouch") if is_hbk else ("scoop_crouch", "idle"), h_frac=0.94, torso_deg=-10.0, lower_sy=0.92)
    p["scm_step_turn"]     = _piv(bank, idle_h, ("fin_05", "walk2") if is_hbk else ("walk2", "kick"), h_frac=0.98, torso_deg=12.0, leg_spread=0.14)
    p["scm_kick_extend"]   = _piv(bank, idle_h, ("fin_09", "kick") if is_hbk else ("kick",), h_frac=1.02, torso_deg=26.0, arm_extend=0.14)
    p["scm_follow"]        = _piv(bank, idle_h, ("fin_10", "kick") if is_hbk else ("kick",), h_frac=0.98, torso_deg=18.0)
    p["scm_exhaust_drop"]  = _piv(bank, idle_h, ("getup_knee", "kneel"), h_frac=0.74, torso_deg=-16.0)
    p["vic_scm_chin_snap"] = _piv(bank, idle_h, ("hit_snap", "hit"), h_frac=0.98, torso_deg=30.0)
    p["vic_scm_limp_air"]  = _bfall(bank, idle_h, "hit", 58.0)
    return p


PACK_BUILDERS: dict[int, Callable[[dict[str, pygame.Surface], int, str], dict[str, pygame.Surface]]] = {
    1: _build_pack01_poses,
    2: _build_pack02_poses,
    3: _build_pack03_poses,
    4: _build_pack04_poses,
    5: _build_pack05_poses,
    6: _build_pack06_poses,
    7: _build_pack07_poses,
    8: _build_pack08_poses,
}


def synthesize_wrestler_packs(
    assets_dir: str,
    entry: dict,
    packs: tuple[int, ...],
    *,
    overwrite_ai: bool = False,
) -> tuple[int, int]:
    """Synthesize requested Pack 01-08 #FF00FF sheets for one legend. Returns `(written, skipped)`."""
    wid = entry["id"]
    bank, idle_h = _load_source_bank(assets_dir, entry)
    written = 0
    skipped = 0
    for pack_num in packs:
        suffix, keys_grid, reserved = PACK_SPEC_TABLE[pack_num]
        fname = f"{wid}_{suffix}"
        out_path = os.path.join(assets_dir, fname)
        if not overwrite_ai and fname in PRESERVED_AI_SHEETS and os.path.exists(out_path):
            skipped += 1
            continue
        poses = PACK_BUILDERS[pack_num](bank, idle_h, wid)
        sheet = _pack_6x8_magenta_sheet(keys_grid, reserved, poses, idle_h)
        pygame.image.save(sheet, out_path)
        written += 1
    return written, skipped


def main() -> None:
    parser = argparse.ArgumentParser(description="Synthesize additive Pack 01-08 6x8 #FF00FF sprite sheets.")
    parser.add_argument("--all", action="store_true", help="Generate for all 25 legends in ROSTER.")
    parser.add_argument("--ids", nargs="+", default=[], help="Specific legend roster IDs.")
    parser.add_argument("--packs", nargs="+", type=int, default=[1, 2, 3, 4, 5, 6, 7, 8], help="Pack numbers (1-8).")
    parser.add_argument("--overwrite-ai", action="store_true", help="Overwrite curated AI sheets (default preserves them).")
    args = parser.parse_args()

    pygame.init()
    pygame.display.set_mode((1, 1))

    if args.all or not args.ids:
        entries = list(ROSTER)
    else:
        entries = [ROSTER_BY_ID[i] for i in args.ids if i in ROSTER_BY_ID]

    packs = tuple(sorted(set(p for p in args.packs if p in PACK_SPEC_TABLE)))
    t0 = time.perf_counter()
    total_w = 0
    total_s = 0
    for idx, entry in enumerate(entries, start=1):
        w_n, s_n = synthesize_wrestler_packs(ASSETS, entry, packs, overwrite_ai=args.overwrite_ai)
        total_w += w_n
        total_s += s_n
        print(f"[{idx:02d}/{len(entries):02d}] {entry['id']:10s} -> wrote {w_n} sheets (preserved {s_n})")
    dt = time.perf_counter() - t0
    print(f"\nDONE! Wrote {total_w} Pack 01-08 #FF00FF sprite sheets (preserved {total_s} AI sheet) in {dt:.1f}s.")


if __name__ == "__main__":
    main()
