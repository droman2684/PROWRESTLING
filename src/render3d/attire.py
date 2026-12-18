"""WRC13.3 Attire recolour for created wrestlers (and edited legends) on a live rig.

A created wrestler borrows a legend's rig. Their attire colour goes into the rig's texture: every
saturated pixel that is not skin (trunks, boots, kneepads, tassels, wristbands) takes the attire hue and
saturation and keeps its own brightness, so folds, shading and printed detail survive. Skin, hair,
dark outlines and greys are left alone.
"""
from __future__ import annotations

import colorsys

import numpy as np

SAT_MIN = 0.22          # below this a pixel is grey / white / black and stays as it is
DARK_MIN = 88           # r+g+b below this is an outline or deep shadow


def skin_mask(rgb: np.ndarray) -> np.ndarray:
    """Warm human skin tones including deep tanned shadow skin (vectorised). rgb: (..., 3) int."""
    r, g, b = (rgb[..., i].astype(np.int32) for i in range(3))
    base_skin = (r > 125) & (g > 75) & (b > 45) & (r > g) & (g > b) & ((r - b) >= 24) & ((r - g) <= 78)
    # Catch deeper bronzed/shadow skin on tanned legends (e.g. Hogan/Warrior) without touching vivid red/orange gear
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0.0)
    shadow_skin = (
        (r > 82) & (g > 48) & (b > 26)
        & (r > g) & (g > b)
        & ((r - b) >= 18) & ((r - g) <= 68)
        & ((g - b) >= 10) & (sat < 0.72)
    )
    return base_skin | shadow_skin


def gear_mask(rgba: np.ndarray) -> np.ndarray:
    rgb = rgba[..., :3].astype(np.int32)
    mx = rgb.max(axis=-1)
    mn = rgb.min(axis=-1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0.0)
    # hue 0..1 (only needed to keep gold / yellow trim: it stays as the second colour)
    r, g, b = (rgb[..., i].astype(np.float32) for i in range(3))
    d = np.maximum(mx - mn, 1).astype(np.float32)
    hue = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) / 6.0
    gold = (hue > 0.095) & (hue < 0.2) & (sat > 0.45)
    return (rgba[..., 3] >= 100) & (rgb.sum(axis=-1) >= DARK_MIN) & ~skin_mask(rgb) & (sat >= SAT_MIN) & ~gold


def trim_mask(rgba: np.ndarray, primary: np.ndarray | None = None) -> np.ndarray:
    """WRC20.1: Secondary gear / trim / boot accent mask strictly disjoint from skin and primary gear.
    Captures gold/yellow trim accents plus bright white/silver boot/wrist/pad trim bands."""
    rgb = rgba[..., :3].astype(np.int32)
    mx = rgb.max(axis=-1)
    mn = rgb.min(axis=-1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0.0)
    r, g, b = (rgb[..., i].astype(np.float32) for i in range(3))
    d = np.maximum(mx - mn, 1).astype(np.float32)
    hue = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) / 6.0
    gold = (hue > 0.095) & (hue < 0.2) & (sat > 0.45)
    # Bright neutral bands (white/silver tape, boot trim, kneepads) while excluding dark shadows & skin
    bright_trim = (sat < SAT_MIN) & (mn >= 182)
    valid = (rgba[..., 3] >= 100) & (rgb.sum(axis=-1) >= DARK_MIN) & ~skin_mask(rgb)
    if primary is None:
        primary = gear_mask(rgba)
    return valid & ~primary & (gold | bright_trim)


def _apply_recolor(out: np.ndarray, rgba: np.ndarray, mask: np.ndarray, target_rgb) -> None:
    if not mask.any():
        return
    th, ts, tv = colorsys.rgb_to_hsv(*(max(0, min(255, int(c))) / 255.0 for c in target_rgb[:3]))
    px = rgba[mask][:, :3].astype(np.float32) / 255.0
    v = px.max(axis=1)
    v = v * (max(tv, 0.08) / max(float(np.percentile(v, 95)), 1e-3))
    v = np.clip(v, 0.0, 1.0)
    r, g, b = colorsys.hsv_to_rgb(th, ts, 1.0)
    rgb = v[:, None] * np.array((r, g, b), dtype=np.float32)[None, :]
    out[mask, :3] = np.clip(rgb * 255.0 + 0.5, 0, 255).astype(np.uint8)


def recolor_array(rgba: np.ndarray, target_rgb, trim_rgb=None) -> np.ndarray:
    """A copy of rgba (H, W, 4 uint8) with primary gear in target_rgb and optional secondary
    trim/boots in trim_rgb (WRC20.1 two-tone gear)."""
    out = rgba.copy()
    m = gear_mask(rgba)
    if target_rgb is not None:
        _apply_recolor(out, rgba, m, target_rgb)
    if trim_rgb is not None:
        tm = trim_mask(rgba, primary=m)
        _apply_recolor(out, rgba, tm, trim_rgb)
    return out


def recolor_surface(surf, target_rgb, trim_rgb=None):
    """pygame Surface in, recoloured Surface out (same size, RGBA)."""
    import pygame
    w, h = surf.get_size()
    arr = np.frombuffer(pygame.image.tobytes(surf, "RGBA"), dtype=np.uint8).reshape(h, w, 4)
    return pygame.image.frombytes(recolor_array(arr, target_rgb, trim_rgb=trim_rgb).tobytes(), (w, h), "RGBA")


def attire_of(wid: str):
    """The primary attire colour a wrestler wears, or None for the rig's own look."""
    try:
        import roster
        ent = roster.ROSTER_BY_ID.get(wid) or {}
        rgb = ent.get("attire_rgb")
        return tuple(int(c) for c in rgb[:3]) if rgb else None
    except Exception:
        return None


def trim_of(wid: str):
    """WRC20.1: Secondary trim / boots attire colour, or None when using the rig's default trim."""
    try:
        import roster
        ent = roster.ROSTER_BY_ID.get(wid) or {}
        rgb = ent.get("trim_rgb")
        return tuple(int(c) for c in rgb[:3]) if rgb else None
    except Exception:
        return None


def attire_pair_of(wid: str):
    """Return (attire_rgb, trim_rgb) for a wrestler (either may be None)."""
    return attire_of(wid), trim_of(wid)
