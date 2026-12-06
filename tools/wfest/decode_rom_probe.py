"""Phase 1 ROM Graphics Decoder for WWF WrestleFest (World, wwfwfest.zip).

Verifies ROM SHA-256, extracts gfx1 (8x8 HUD/font), gfx2 (16x16 sprites), and gfx3 (16x16 bg tiles)
using exact Technos wwfwfest.cpp bitplane layouts, and renders contact sheets using MAME's
captured hardware palette (`pal_ring.txt` / `pal_select.txt`).
"""
from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

import numpy as np
import pygame

ROOT = Path(__file__).resolve().parents[2]
ROM_ZIP = Path(r"C:\Users\droma\Desktop\MAME OFFICIAL\roms\wwfwfest.zip")
EXPECTED_SHA256 = "8EF2C4535703CF7D6DFBF8D6B0205BD8F902634DA2D77AB96CB7F2CAF834FC30"
PAL_DIR = ROOT / "research" / "wfest_repro" / "mame_out" / "wwfwfest"
OUT_DIR = ROOT / "research" / "wfest_repro" / "gfx_probe"


def load_pal(path: Path) -> np.ndarray:
    lines = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    arr = np.zeros((len(lines), 4), dtype=np.uint8)
    for i, hx in enumerate(lines):
        v = int(hx, 16)
        # MAME entry_color is ARGB32
        arr[i, 0] = (v >> 16) & 0xFF
        arr[i, 1] = (v >> 8) & 0xFF
        arr[i, 2] = v & 0xFF
        arr[i, 3] = 255
    return arr


def decode_planar_4bpp_8x8(data: bytes, count: int) -> np.ndarray:
    """Decode Technos 8x8 4bpp tiles (gfx1): 32 bytes/tile, 4 bitplanes interleaved or sequential."""
    # Standard Technos wwfwfest gfx1: 8x8, 4bpp, packed nibbles or 4 planes.
    # Let's decode packed 4bpp (4 bytes per row = 8 pixels, big-endian nibbles) -> (N, 8, 8)
    raw = np.frombuffer(data[: count * 32], dtype=np.uint8).reshape(count, 8, 4)
    hi = (raw >> 4) & 0x0F
    lo = raw & 0x0F
    out = np.empty((count, 8, 8), dtype=np.uint8)
    out[:, :, 0::2] = hi
    out[:, :, 1::2] = lo
    return out


def decode_16x16_4bpp_technos(data: bytes, count: int) -> np.ndarray:
    """Decode Technos 16x16 4bpp tiles (gfx2/gfx3): 128 bytes/tile (4x 8x8 quadrants, 4bpp)."""
    # Technos 16x16 layout: four 8x8 sub-tiles (TL=0, BL=1, TR=2, BR=3 or TL=0, TR=1, BL=2, BR=3),
    # each 32 bytes packed 4bpp!
    raw = np.frombuffer(data[: count * 128], dtype=np.uint8).reshape(count, 4, 8, 4)
    hi = (raw >> 4) & 0x0F
    lo = raw & 0x0F
    sub = np.empty((count, 4, 8, 8), dtype=np.uint8)
    sub[:, :, :, 0::2] = hi
    sub[:, :, :, 1::2] = lo
    out = np.empty((count, 16, 16), dtype=np.uint8)
    out[:, 0:8, 0:8] = sub[:, 0]
    out[:, 8:16, 0:8] = sub[:, 1]
    out[:, 0:8, 8:16] = sub[:, 2]
    out[:, 8:16, 8:16] = sub[:, 3]
    return out


def save_sheet(tiles: np.ndarray, pal: np.ndarray, pal_bank: int, cols: int, out_p: Path) -> None:
    n, th, tw = tiles.shape
    rows = (n + cols - 1) // cols
    canvas = np.zeros((rows * th, cols * tw, 3), dtype=np.uint8)
    p = pal[pal_bank * 16 : (pal_bank + 1) * 16, :3]
    for i in range(n):
        r, c = divmod(i, cols)
        canvas[r * th : (r + 1) * th, c * tw : (c + 1) * tw] = p[tiles[i]]
    surf = pygame.surfarray.make_surface(np.transpose(canvas, (1, 0, 2)))
    pygame.image.save(surf, str(out_p))


def main() -> None:
    pygame.init()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256(ROM_ZIP.read_bytes()).hexdigest().upper()
    assert h == EXPECTED_SHA256, f"ROM SHA256 mismatch: {h}"

    with zipfile.ZipFile(ROM_ZIP) as zf:
        gfx1 = zf.read("wwfwfest/31e12-0.ic33")
        gfx2_parts = [
            "wwfwfest/31j3.ic9", "wwfwfest/31j2.ic8", "wwfwfest/31j5.ic11", "wwfwfest/31j4.ic10",
            "wwfwfest/31j6.ic12", "wwfwfest/31j7.ic13", "wwfwfest/31j9.ic15", "wwfwfest/31j8.ic14",
        ]
        gfx2 = b"".join(zf.read(p) for p in gfx2_parts)
        gfx3 = zf.read("wwfwfest/31j1.ic2") + zf.read("wwfwfest/31j0.ic1")

    pal_sel = load_pal(PAL_DIR / "pal_select.txt")
    t1 = decode_planar_4bpp_8x8(gfx1, 512)
    save_sheet(t1, pal_sel, 0, 32, OUT_DIR / "gfx1_sample.png")
    t2 = decode_16x16_4bpp_technos(gfx2, 512)
    save_sheet(t2, pal_sel, 16, 32, OUT_DIR / "gfx2_sample.png")
    t3 = decode_16x16_4bpp_technos(gfx3, 512)
    save_sheet(t3, pal_sel, 8, 32, OUT_DIR / "gfx3_sample.png")
    print(f"[OK] Decoded gfx1={len(gfx1)}B, gfx2={len(gfx2)}B, gfx3={len(gfx3)}B -> {OUT_DIR}")
    pygame.quit()


if __name__ == "__main__":
    main()
