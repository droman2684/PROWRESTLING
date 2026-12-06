"""Read-only ROM/palette asset extractor & procedural fallback for WWF WrestleFest.

Decodes Technos wwfwfest ROMs (gfx1, gfx2, gfx3) when wwfwfest.zip is present,
caches verified ring/crowd/font/UI layers into build/wfest_cache/, and provides a
complete 320x240 procedural fallback when the external ROM is absent.
"""
from __future__ import annotations

import hashlib
import struct
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pygame

from .reference import (
    BUNDLED_CACHE_DIR,
    CACHE_DIR,
    DEFAULT_ROM_PATH,
    LOGICAL_H,
    LOGICAL_W,
    MAME_DUMP_DIR,
    ROM_SHA256,
    ROOT_DIR,
    ROSTER,
    WrestlerSpec,
)

# ---------------------------------------------------------------------------
# Verified Technos wwfwfest ROM decoders
# ---------------------------------------------------------------------------

GFX1_ROM = "wwfwfest/31e12-0.ic33"
GFX2_ROMS = (
    "wwfwfest/31j3.ic9",
    "wwfwfest/31j2.ic8",
    "wwfwfest/31j5.ic11",
    "wwfwfest/31j4.ic10",
    "wwfwfest/31j6.ic12",
    "wwfwfest/31j7.ic13",
    "wwfwfest/31j9.ic15",
    "wwfwfest/31j8.ic14",
)
GFX3_IC2 = "wwfwfest/31j1.ic2"
GFX3_IC1 = "wwfwfest/31j0.ic1"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest().upper()


def decode_gfx1(data: bytes) -> np.ndarray:
    """8x8 4bpp HUD/text tiles: 4 vertical 2-pixel strips x 8 rows."""
    n = len(data) // 32
    raw = np.frombuffer(data, dtype=np.uint8).reshape(n, 4, 8)
    out = np.empty((n, 8, 8), dtype=np.uint8)
    for s in range(4):
        out[:, :, s * 2] = (raw[:, s, :] >> 4) & 0xF
        out[:, :, s * 2 + 1] = raw[:, s, :] & 0xF
    return out


def _dec_2bpp_planar(buf: bytes) -> np.ndarray:
    n = len(buf) // 16
    raw = np.frombuffer(buf, dtype=np.uint8).reshape(n, 8, 2)
    out = np.empty((n, 8, 8), dtype=np.uint8)
    for b in range(8):
        out[:, :, b] = ((raw[:, :, 0] >> (7 - b)) & 1) | (((raw[:, :, 1] >> (7 - b)) & 1) << 1)
    return out


def decode_gfx3(ic2: bytes, ic1: bytes) -> np.ndarray:
    """16x16 4bpp bg/fg tiles: RGN_FRAC(1,2) 2bpp planar, ic1=low, ic2=high."""
    a = _dec_2bpp_planar(ic2).reshape(-1, 4, 8, 8)
    b = _dec_2bpp_planar(ic1).reshape(-1, 4, 8, 8)
    q = b | (a << 2)
    n = q.shape[0]
    out = np.empty((n, 16, 16), dtype=np.uint8)
    out[:, 0:8, 0:8], out[:, 8:16, 0:8], out[:, 0:8, 8:16], out[:, 8:16, 8:16] = (
        q[:, 0],
        q[:, 1],
        q[:, 2],
        q[:, 3],
    )
    return out


def _dec_1bpp(buf: bytes) -> np.ndarray:
    n = len(buf) // 8
    raw = np.frombuffer(buf, dtype=np.uint8).reshape(n, 8)
    out = np.empty((n, 8, 8), dtype=np.uint8)
    for b in range(8):
        out[:, :, b] = (raw >> (7 - b)) & 1
    return out


def decode_gfx2(g2_bytes: bytes) -> np.ndarray:
    """16x16 4bpp sprites: RGN_FRAC(1,4) 1bpp planar, TL/BL/TR/BR quadrants."""
    qsz = len(g2_bytes) // 4
    q0 = _dec_1bpp(g2_bytes[0:qsz]).reshape(-1, 4, 8, 8)
    q1 = _dec_1bpp(g2_bytes[qsz : 2 * qsz]).reshape(-1, 4, 8, 8)
    q2 = _dec_1bpp(g2_bytes[2 * qsz : 3 * qsz]).reshape(-1, 4, 8, 8)
    q3 = _dec_1bpp(g2_bytes[3 * qsz : 4 * qsz]).reshape(-1, 4, 8, 8)
    q = q0 | (q1 << 1) | (q2 << 2) | (q3 << 3)
    n = q.shape[0]
    out = np.empty((n, 16, 16), dtype=np.uint8)
    out[:, 0:8, 0:8], out[:, 8:16, 0:8], out[:, 0:8, 8:16], out[:, 8:16, 8:16] = (
        q[:, 0],
        q[:, 1],
        q[:, 2],
        q[:, 3],
    )
    return out


def load_pal(path: Path) -> np.ndarray:
    lines = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    arr = np.zeros((len(lines), 3), dtype=np.uint8)
    for i, hx in enumerate(lines):
        v = int(hx, 16)
        arr[i, 0] = (v >> 16) & 0xFF
        arr[i, 1] = (v >> 8) & 0xFF
        arr[i, 2] = v & 0xFF
    return arr


def _blit_tile(
    canvas: np.ndarray,
    tile: np.ndarray,
    pal16: np.ndarray,
    x: int,
    y: int,
    transparent: bool = True,
) -> None:
    th, tw = tile.shape
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(canvas.shape[1], x + tw), min(canvas.shape[0], y + th)
    if x0 >= x1 or y0 >= y1:
        return
    sub = tile[y0 - y : y1 - y, x0 - x : x1 - x]
    dst = canvas[y0:y1, x0:x1]
    if transparent:
        m = sub != 0
        dst[m] = pal16[sub[m]]
    else:
        dst[:] = pal16[sub]


def _surf_from_rgb(arr: np.ndarray) -> pygame.Surface:
    return pygame.surfarray.make_surface(np.transpose(arr, (1, 0, 2))).convert()


# ---------------------------------------------------------------------------
# FirePro / Arcade Wrestler Sprite Sheet Slicer & Cache
# ---------------------------------------------------------------------------

FIREPRO_SHEET_MAP: dict[str, str] = {
    "hogan": "hulk_hogan_firepro.png",
    "warrior": "ultimate_warrior_firepro.png",
    "slaughter": "sgt_slaughter_firepro.png",
    "perfect": "mr_perfect_firepro.png",
    "roberts": "jake_roberts_firepro.png",
    "dibiase": "million_dollar_man_firepro.png",
    "bossman": "big_boss_man_firepro.png",
    "earthquake": "earthquake_firepro.png",
    "hawk": "sycho_sid_firepro.png",
    "animal": "british_bulldog_firepro.png",
    "smash": "nailz_firepro.png",
    "crush": "kane_firepro.png",
    "referee": "referee_firepro.png",
}

POSE_CELL_MAP: dict[str, tuple[int, int]] = {
    "idle": (0, 0),
    "walk_a": (0, 1),
    "walk_b": (0, 2),
    "punch": (1, 2),
    "kick": (1, 3),
    "grapple": (1, 4),
    "lift": (2, 0),
    "celebrate": (2, 0),
    "climb": (2, 0),
    "slam_hit": (2, 2),
    "downed": (2, 3),
    "getup": (2, 4),
    "pin": (2, 4),
}


def _slice_firepro_sheet(sheet_path: Path, target_idle_h: int = 128) -> tuple[dict[str, pygame.Surface], pygame.Surface]:
    """Chroma-key and slice a 5x3 FirePro sprite sheet into proportional poses + portrait."""
    surf = pygame.image.load(str(sheet_path)).convert_alpha()
    arr = pygame.surfarray.pixels3d(surf).copy()
    r = arr[:, :, 0].astype(np.int16)
    g = arr[:, :, 1].astype(np.int16)
    b = arr[:, :, 2].astype(np.int16)
    is_bg = (g > 85) & (g > r + 20) & (g > b + 20)
    alpha = np.where(is_bg, 0, 255).astype(np.uint8)
    rgba = np.dstack([arr, alpha])

    cw = surf.get_width() // 5
    ch = surf.get_height() // 3

    def extract_cell(row: int, col: int) -> pygame.Surface | None:
        x_start, y_start = col * cw, row * ch
        cell = rgba[x_start : x_start + cw, y_start : y_start + ch]
        pts = np.where(cell[:, :, 3] > 0)
        if len(pts[0]) == 0:
            return None
        x0, x1 = int(pts[0].min()), int(pts[0].max()) + 1
        y0, y1 = int(pts[1].min()), int(pts[1].max()) + 1
        crop = cell[x0:x1, y0:y1]
        return pygame.image.frombuffer(
            np.transpose(crop, (1, 0, 2)).tobytes(), (x1 - x0, y1 - y0), "RGBA"
        ).convert_alpha()

    idle_raw = extract_cell(0, 0)
    scale = (target_idle_h / idle_raw.get_height()) if idle_raw else 0.5

    poses: dict[str, pygame.Surface] = {}
    cell_cache: dict[tuple[int, int], pygame.Surface] = {}
    for pose, (row, col) in POSE_CELL_MAP.items():
        if (row, col) not in cell_cache:
            raw = extract_cell(row, col) or idle_raw
            if raw is None:
                continue
            nw = max(1, int(round(raw.get_width() * scale)))
            nh = max(1, int(round(raw.get_height() * scale)))
            cell_cache[(row, col)] = pygame.transform.smoothscale(raw, (nw, nh))
        if (row, col) in cell_cache:
            poses[pose] = cell_cache[(row, col)]

    # Crisp 48x48 headshot portrait from upper-torso/head of idle
    portrait = pygame.Surface((48, 48), pygame.SRCALPHA)
    portrait.fill((20, 26, 56, 255))
    if idle_raw is not None:
        iw, ih = idle_raw.get_size()
        head_crop = idle_raw.subsurface(pygame.Rect(0, 0, iw, max(1, int(ih * 0.42))))
        pw = max(1, int(head_crop.get_width() * (44 / head_crop.get_height())))
        head_scaled = pygame.transform.smoothscale(head_crop, (pw, 44))
        portrait.blit(head_scaled, ((48 - pw) // 2, 2))
    pygame.draw.rect(portrait, (210, 210, 230), (0, 0, 48, 48), 2)
    return poses, portrait


# ---------------------------------------------------------------------------
# Procedural 320x240 Sprite & Arena Synthesis (fallback only)
# ---------------------------------------------------------------------------

POSES = (
    "idle",
    "walk_a",
    "walk_b",
    "punch",
    "kick",
    "grapple",
    "lift",
    "slam_hit",
    "downed",
    "getup",
    "pin",
    "climb",
    "celebrate",
)


def _shade(rgb: tuple[int, int, int], factor: float) -> tuple[int, int, int]:
    return (
        max(0, min(255, int(rgb[0] * factor))),
        max(0, min(255, int(rgb[1] * factor))),
        max(0, min(255, int(rgb[2] * factor))),
    )


def _draw_pixel_wrestler(spec: WrestlerSpec, pose: str) -> pygame.Surface:
    """Draw a crisp 48x56 arcade-proportioned pixel-art wrestler sprite."""
    w, h = 48, 56
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    outline = (16, 12, 16)
    skin = spec.skin_rgb
    skin_hi = _shade(skin, 1.15)
    skin_sh = _shade(skin, 0.72)
    pri = spec.primary_rgb
    pri_sh = _shade(pri, 0.68)
    trim = spec.trim_rgb
    hair = spec.hair_rgb

    if pose in ("downed", "slam_hit"):
        # Horizontal downed body (48x28 centered at bottom)
        by = 34
        # Shadow
        pygame.draw.ellipse(s, (0, 0, 0, 90), (4, 46, 40, 8))
        # Legs
        pygame.draw.rect(s, outline, (26, by + 2, 18, 12))
        pygame.draw.rect(s, skin, (27, by + 3, 10, 10))
        pygame.draw.rect(s, pri, (37, by + 3, 6, 10))  # boots
        # Torso & trunks
        pygame.draw.rect(s, outline, (12, by, 18, 14))
        pygame.draw.rect(s, pri, (22, by + 1, 7, 12))
        pygame.draw.rect(s, skin, (13, by + 1, 10, 12))
        pygame.draw.rect(s, skin_sh, (13, by + 9, 10, 4))
        # Head
        pygame.draw.rect(s, outline, (4, by + 1, 10, 11))
        pygame.draw.rect(s, skin, (5, by + 2, 8, 9))
        pygame.draw.rect(s, hair, (5, by + 2, 4, 8))
        return s

    if pose == "pin":
        # Low crouched pin pose
        pygame.draw.ellipse(s, (0, 0, 0, 90), (8, 46, 32, 8))
        pygame.draw.rect(s, outline, (10, 28, 28, 18))
        pygame.draw.rect(s, skin, (12, 30, 14, 12))
        pygame.draw.rect(s, pri, (24, 30, 12, 14))
        pygame.draw.rect(s, outline, (8, 22, 10, 10))
        pygame.draw.rect(s, skin, (9, 23, 8, 8))
        pygame.draw.rect(s, hair, (9, 23, 8, 3))
        return s

    # Standing / action poses (facing RIGHT by default)
    cx = 24
    stride = 3 if pose == "walk_a" else (-3 if pose == "walk_b" else 0)
    lean = 3 if pose in ("punch", "grapple", "lift") else 0
    bob = -2 if pose in ("celebrate", "climb", "lift") else (3 if pose == "getup" else 0)

    # Drop shadow
    pygame.draw.ellipse(s, (0, 0, 0, 95), (10, 48, 28, 7))

    # Legs & boots
    lx = cx - 7 + stride
    rx = cx + 2 - stride
    by = 34 + bob
    for leg_x in (lx, rx):
        pygame.draw.rect(s, outline, (leg_x, by, 7, 17))
        pygame.draw.rect(s, skin, (leg_x + 1, by, 5, 7))
        pygame.draw.rect(s, trim, (leg_x + 1, by + 5, 5, 3))  # kneepad
        pygame.draw.rect(s, pri, (leg_x + 1, by + 8, 5, 8))  # boot
        pygame.draw.rect(s, pri_sh, (leg_x + 4, by + 8, 2, 8))

    if pose == "kick":
        # Extended kicking leg to the right
        pygame.draw.rect(s, outline, (cx + 4, by - 4, 16, 7))
        pygame.draw.rect(s, skin, (cx + 5, by - 3, 8, 5))
        pygame.draw.rect(s, pri, (cx + 13, by - 3, 6, 5))

    # Trunks
    ty = 26 + bob
    pygame.draw.rect(s, outline, (cx - 8 + lean // 2, ty, 17, 10))
    pygame.draw.rect(s, pri, (cx - 7 + lean // 2, ty + 1, 15, 8))
    pygame.draw.rect(s, pri_sh, (cx - 7 + lean // 2, ty + 6, 15, 3))

    # Muscular torso
    my = 13 + bob
    pygame.draw.rect(s, outline, (cx - 10 + lean, my, 21, 15))
    pygame.draw.rect(s, skin, (cx - 9 + lean, my + 1, 19, 13))
    pygame.draw.rect(s, skin_hi, (cx - 7 + lean, my + 2, 7, 5))
    pygame.draw.rect(s, skin_hi, (cx + 1 + lean, my + 2, 7, 5))
    pygame.draw.rect(s, skin_sh, (cx - 8 + lean, my + 9, 17, 5))

    # Singlet strap for Earthquake / Boss Man / Perfect
    if spec.key in ("earthquake", "perfect", "bossman"):
        pygame.draw.rect(s, pri, (cx - 8 + lean, my + 1, 17, 13))
        if spec.key == "bossman":
            pygame.draw.rect(s, (238, 204, 0), (cx + 2 + lean, my + 4, 3, 3))  # badge

    # Head + hair
    hy = 3 + bob
    pygame.draw.rect(s, outline, (cx - 5 + lean, hy, 11, 11))
    pygame.draw.rect(s, skin, (cx - 4 + lean, hy + 1, 9, 9))
    pygame.draw.rect(s, hair, (cx - 5 + lean, hy, 10, 4))
    pygame.draw.rect(s, hair, (cx - 5 + lean, hy + 3, 3, 6))
    # Eyes / headband
    if spec.key == "hogan":
        pygame.draw.rect(s, trim, (cx - 4 + lean, hy + 2, 9, 2))  # red bandana
        pygame.draw.rect(s, hair, (cx - 2 + lean, hy + 7, 6, 2))  # stache
    elif spec.key in ("hawk", "animal", "warrior"):
        pygame.draw.rect(s, pri, (cx + lean, hy + 4, 4, 3))  # facepaint

    # Arms
    if pose == "punch":
        pygame.draw.rect(s, outline, (cx + 6 + lean, my + 2, 14, 6))
        pygame.draw.rect(s, skin, (cx + 7 + lean, my + 3, 10, 4))
        pygame.draw.rect(s, trim, (cx + 15 + lean, my + 3, 4, 4))
    elif pose in ("grapple", "grapple_lock"):
        pygame.draw.rect(s, outline, (cx + 6 + lean, my + 1, 11, 7))
        pygame.draw.rect(s, skin, (cx + 7 + lean, my + 2, 9, 5))
    elif pose in ("lift", "celebrate"):
        pygame.draw.rect(s, outline, (cx - 12 + lean, my - 9, 6, 12))
        pygame.draw.rect(s, skin, (cx - 11 + lean, my - 8, 4, 10))
        pygame.draw.rect(s, outline, (cx + 8 + lean, my - 9, 6, 12))
        pygame.draw.rect(s, skin, (cx + 9 + lean, my - 8, 4, 10))
    else:
        # Resting / guard arms
        pygame.draw.rect(s, outline, (cx - 13 + lean, my + 2, 5, 11))
        pygame.draw.rect(s, skin, (cx - 12 + lean, my + 3, 3, 9))
        pygame.draw.rect(s, outline, (cx + 9 + lean, my + 2, 6, 11))
        pygame.draw.rect(s, skin, (cx + 10 + lean, my + 3, 4, 9))

    return s


def _draw_referee_sprite(pose: str) -> pygame.Surface:
    spec = WrestlerSpec(
        "referee", "REFEREE", "REF", 9, 1.0, 50, 100, "COUNT",
        (34, 34, 44), (225, 225, 235), (238, 175, 130), (221, 187, 68), 0x0044, False,
    )
    s = _draw_pixel_wrestler(spec, pose if pose in ("idle", "walk_a", "walk_b", "pin") else "idle")
    # Paint white referee shirt with black stripes over torso
    if pose not in ("downed", "slam_hit"):
        pygame.draw.rect(s, (235, 235, 240), (15, 14, 19, 13))
        for sx in range(16, 33, 4):
            pygame.draw.line(s, (24, 24, 32), (sx, 14), (sx, 26))
        pygame.draw.rect(s, (24, 24, 32), (22, 14, 4, 2))  # bow tie
    return s


def _draw_portrait(spec: WrestlerSpec) -> pygame.Surface:
    s = pygame.Surface((24, 24))
    s.fill((20, 24, 48))
    pygame.draw.rect(s, (200, 200, 215), (0, 0, 24, 24), 1)
    pygame.draw.rect(s, spec.skin_rgb, (5, 5, 14, 15))
    pygame.draw.rect(s, spec.hair_rgb, (4, 3, 16, 5))
    if spec.key == "hogan":
        pygame.draw.rect(s, spec.trim_rgb, (5, 4, 14, 3))
        pygame.draw.rect(s, spec.hair_rgb, (7, 14, 10, 3))
    else:
        pygame.draw.rect(s, spec.primary_rgb, (5, 17, 14, 6))
    pygame.draw.rect(s, (20, 20, 24), (8, 9, 2, 2))
    pygame.draw.rect(s, (20, 20, 24), (14, 9, 2, 2))
    return s


def _build_procedural_ring_bg() -> pygame.Surface:
    surf = pygame.Surface((LOGICAL_W, LOGICAL_H))
    # Crowd upper stand (y=0..64)
    surf.fill((28, 16, 12))
    rng = np.random.default_rng(1991)
    shirt_cols = [(180, 40, 30), (30, 80, 170), (210, 160, 40), (50, 130, 60), (190, 190, 190)]
    for row in range(3):
        y = 4 + row * 19
        for col in range(20):
            x = col * 16 + (row % 2) * 6
            sc = shirt_cols[int(rng.integers(0, len(shirt_cols)))]
            pygame.draw.rect(surf, sc, (x + 2, y + 8, 12, 11))
            pygame.draw.circle(surf, (220, 155, 110), (x + 8, y + 5), 4)
            pygame.draw.rect(surf, (45, 30, 20), (x + 5, y + 1, 6, 3))

    # Blue mats & apron
    pygame.draw.rect(surf, (18, 42, 110), (0, 62, LOGICAL_W, 178))
    # Ring canvas polygon (3/4 arcade perspective)
    poly = [(44, 68), (276, 68), (308, 224), (12, 224)]
    pygame.draw.polygon(surf, (118, 152, 220), poly)
    pygame.draw.polygon(surf, (152, 186, 252), poly, 2)
    # Center WWF-style ring emblem
    pygame.draw.rect(surf, (24, 72, 176), (112, 108, 96, 56))
    pygame.draw.rect(surf, (242, 224, 24), (116, 112, 88, 48))
    pygame.draw.rect(surf, (24, 72, 176), (124, 120, 72, 32))
    pygame.draw.rect(surf, (242, 224, 24), (132, 124, 56, 24))
    # Apron edge
    pygame.draw.rect(surf, (22, 22, 34), (0, 222, LOGICAL_W, 18))
    pygame.draw.rect(surf, (238, 204, 34), (0, 222, LOGICAL_W, 2))
    # Ring posts
    for px in (38, 276):
        pygame.draw.rect(surf, (34, 85, 204), (px, 34, 8, 42))
        for py in (36, 48, 60):
            pygame.draw.rect(surf, (24, 48, 136), (px - 2, py, 12, 8))
    return surf


# ---------------------------------------------------------------------------
# AssetBank loader (ROM + MAME cache first, procedural fallback second)
# ---------------------------------------------------------------------------

@dataclass
class AssetBank:
    rom_loaded: bool = False
    status_note: str = ""
    ring_bg: pygame.Surface = field(default_factory=lambda: pygame.Surface((LOGICAL_W, LOGICAL_H)))
    title_bg: pygame.Surface | None = None
    portraits: dict[str, pygame.Surface] = field(default_factory=dict)
    sprites: dict[str, dict[str, pygame.Surface]] = field(default_factory=dict)
    ref_sprites: dict[str, pygame.Surface] = field(default_factory=dict)
    rom_g1_tiles: np.ndarray | None = None
    rom_pal_fg0: np.ndarray | None = None

    @classmethod
    def load(cls, rom_path: Path | None = DEFAULT_ROM_PATH, verify_hash: bool = True, use_cache: bool = True) -> "AssetBank":
        bank = cls()
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        ring_cache = CACHE_DIR / "ring_bg_320x240.png"
        bundled_ring = BUNDLED_CACHE_DIR / "ring_bg_320x240.png"

        # 1. Try external ROM + MAME dump extraction
        if rom_path is not None and rom_path.is_file():
            try:
                ok_hash = (not verify_hash) or (sha256_file(rom_path) == ROM_SHA256)
                if ok_hash:
                    bank._extract_rom_assets(rom_path, ring_cache if ring_cache.is_file() else bundled_ring)
                    bank.rom_loaded = True
                    bank.status_note = f"ROM VERIFIED ({rom_path.name})"
                else:
                    bank.status_note = "ROM SHA-256 MISMATCH — FALLBACK"
            except Exception as exc:
                bank.status_note = f"ROM EXTRACT ERROR ({exc}) — FALLBACK"
        elif use_cache and ring_cache.is_file():
            bank.ring_bg = pygame.image.load(str(ring_cache)).convert()
            bank.rom_loaded = True
            bank.status_note = "CACHED ROM ASSETS"
        elif use_cache and bundled_ring.is_file():
            bank.ring_bg = pygame.image.load(str(bundled_ring)).convert()
            bank.rom_loaded = True
            bank.status_note = "BUNDLED ARCADE ASSETS"
        else:
            bank.status_note = "ROM ABSENT — PROCEDURAL FALLBACK"

        if not bank.rom_loaded or bank.ring_bg.get_size() != (LOGICAL_W, LOGICAL_H):
            bank.ring_bg = _build_procedural_ring_bg()

        # 2. Populate FirePro wrestler & referee sprite sets + portraits (cached -> assets -> fallback)
        assets_dir = ROOT_DIR / "assets"
        for spec in ROSTER:
            loaded = cls._load_or_slice_actor(spec.key, assets_dir, use_cache=use_cache)
            if loaded is not None:
                bank.sprites[spec.key], bank.portraits[spec.key] = loaded
            else:
                bank.portraits[spec.key] = _draw_portrait(spec)
                bank.sprites[spec.key] = {pose: _draw_pixel_wrestler(spec, pose) for pose in POSES}

        ref_loaded = cls._load_or_slice_actor("referee", assets_dir, use_cache=use_cache)
        if ref_loaded is not None:
            bank.ref_sprites = ref_loaded[0]
        else:
            for pose in ("idle", "walk_a", "walk_b", "pin"):
                bank.ref_sprites[pose] = _draw_referee_sprite(pose)
        return bank

    @staticmethod
    def _load_or_slice_actor(
        key: str, assets_dir: Path, use_cache: bool = True
    ) -> tuple[dict[str, pygame.Surface], pygame.Surface] | None:
        cache_dirs = [CACHE_DIR / "sprites" / key, BUNDLED_CACHE_DIR / "sprites" / key]
        if use_cache:
            for cdir in cache_dirs:
                port_p = cdir / "portrait.png"
                if port_p.is_file() and (cdir / "idle.png").is_file():
                    poses: dict[str, pygame.Surface] = {}
                    for pose, cell in POSE_CELL_MAP.items():
                        cname = f"cell_{cell[0]}_{cell[1]}.png"
                        p = cdir / cname
                        if not p.is_file():
                            p = cdir / f"{pose}.png"
                        if p.is_file():
                            poses[pose] = pygame.image.load(str(p)).convert_alpha()
                    if "idle" in poses:
                        return poses, pygame.image.load(str(port_p)).convert_alpha()

        sheet_name = FIREPRO_SHEET_MAP.get(key)
        if sheet_name:
            sheet_p = assets_dir / sheet_name
            if sheet_p.is_file():
                poses, portrait = _slice_firepro_sheet(sheet_p, target_idle_h=126 if key != "referee" else 120)
                if use_cache:
                    try:
                        out_dir = CACHE_DIR / "sprites" / key
                        out_dir.mkdir(parents=True, exist_ok=True)
                        pygame.image.save(portrait, str(out_dir / "portrait.png"))
                        pygame.image.save(poses["idle"], str(out_dir / "idle.png"))
                        saved_cells: set[tuple[int, int]] = set()
                        for pose, cell in POSE_CELL_MAP.items():
                            if cell not in saved_cells and pose in poses:
                                pygame.image.save(poses[pose], str(out_dir / f"cell_{cell[0]}_{cell[1]}.png"))
                                saved_cells.add(cell)
                    except OSError:
                        pass
                return poses, portrait
        return None

    def _extract_rom_assets(self, rom_path: Path, ring_cache: Path) -> None:
        with zipfile.ZipFile(rom_path, "r") as zf:
            g1 = decode_gfx1(zf.read(GFX1_ROM))
            self.rom_g1_tiles = g1
            if ring_cache.is_file():
                self.ring_bg = pygame.image.load(str(ring_cache)).convert()
            elif (MAME_DUMP_DIR / "pal_rumble_a.txt").is_file() and (MAME_DUMP_DIR / "fg_rumble_a.bin").is_file():
                g3 = decode_gfx3(zf.read(GFX3_IC2), zf.read(GFX3_IC1))
                pal = load_pal(MAME_DUMP_DIR / "pal_rumble_a.txt")
                self.rom_pal_fg0 = pal[: 16 * 16]
                fg_b = (MAME_DUMP_DIR / "fg_rumble_a.bin").read_bytes()
                fg_words = struct.unpack(f">{len(fg_b)//2}H", fg_b)
                canvas = np.zeros((LOGICAL_H, LOGICAL_W, 3), dtype=np.uint8)
                # Composite 3 rows of crowd at top + ring mat shifted to align with 0004.png
                for r in range(3):
                    for col in range(20):
                        w_idx = (col % 6)
                        code = 0x230 + w_idx
                        _blit_tile(canvas, g3[code], pal[(256 + 9) * 16 : (256 + 10) * 16], col * 16, r * 16, transparent=False)
                # Composite fg rows 2..14 shifted +16px down so mat/WWF logo matches MAME 0004.png
                for row in range(2, 14):
                    y_dst = (row + 1) * 16
                    if y_dst >= LOGICAL_H:
                        break
                    for col in range(20):
                        attr = fg_words[(row * 32 + col) * 2]
                        code = fg_words[(row * 32 + col) * 2 + 1] & 0x0FFF
                        col_bank = attr & 0x0F
                        if code < len(g3):
                            tile = g3[code]
                            if attr & 0x4000:
                                tile = np.fliplr(tile)
                            _blit_tile(
                                canvas,
                                tile,
                                pal[(256 + col_bank) * 16 : (256 + col_bank + 1) * 16],
                                col * 16,
                                y_dst,
                                transparent=False,
                            )
                surf = _surf_from_rgb(canvas)
                pygame.image.save(surf, str(ring_cache))
                self.ring_bg = surf
            else:
                self.ring_bg = _build_procedural_ring_bg()
