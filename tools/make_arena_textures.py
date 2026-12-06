"""Paint realistic high-detail 3D arena textures for all 6 promotion rings (WWF, WCW, nWo, ECW, TNA, AEW).

Produces authentic heavy woven wrestling canvas (warp/weft weave, sewn panel seams, corner tension
creases, center rosin & boot scuff wear, perimeter ambient shading, screen-printed canvas logos),
draped fabric ring aprons (vertical pleats, overhang cast shadow, stitched trim), and arena banners.

    .venv\\Scripts\\python tools\\make_arena_textures.py

Writes to assets/models3d/:
  tex_mat_<id>.png     2048x2048  ring canvas + apron top (covers +-APRON_HALF)
  tex_apron_<id>.png   2048x320   apron skirt, one side
  tex_banner_<id>.png  320x1280   hanging vertical arena banner
Plus default tex_mat.png / tex_apron.png / tex_banner.png copied from `wwf`.
"""
from __future__ import annotations

import math
import os
import shutil
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
import pygame  # noqa: E402

from render3d import ring_spec as RS  # noqa: E402
from render3d.ring_themes import DEFAULT_RING_ID, RING_THEMES, ring_logo_path, ring_texture_names  # noqa: E402

OUT = ROOT / "assets" / "models3d"
FONT_DIR = ROOT / "assets" / "fonts"
WHITE = (242, 240, 236)


def font(size: int, weight: str = "ExtraBold") -> pygame.font.Font:
    p = FONT_DIR / f"BarlowCondensed-{weight}.ttf"
    if p.exists():
        return pygame.font.Font(str(p), int(size))
    f = pygame.font.Font(None, int(size))
    f.set_bold(True)
    return f


def text(surf, s, size, color, center, angle=0.0, weight="ExtraBold"):
    img = font(size, weight).render(str(s), True, color)
    if angle:
        img = pygame.transform.rotozoom(img, angle, 1.0)
    surf.blit(img, img.get_rect(center=center))


def star(surf, color, center, r_out, r_in, n=5, rot=-math.pi / 2):
    pts = []
    for i in range(n * 2):
        r = r_out if i % 2 == 0 else r_in
        a = rot + i * math.pi / n
        pts.append((center[0] + r * math.cos(a), center[1] + r * math.sin(a)))
    pygame.draw.polygon(surf, color, pts)


def _load_logo_scaled(theme_id: str, max_w: int, max_h: int) -> pygame.Surface:
    p = ring_logo_path(theme_id)
    raw = pygame.image.load(str(p))
    sw, sh = raw.get_size()
    sc = min(max_w / max(1, sw), max_h / max(1, sh))
    tw, th = max(1, int(round(sw * sc))), max(1, int(round(sh * sc)))
    out = pygame.Surface((tw, th), pygame.SRCALPHA)
    out.blit(pygame.transform.smoothscale(raw, (tw, th)), (0, 0))
    return out


def _surf_to_rgb(surf: pygame.Surface) -> np.ndarray:
    """Return (H, W, 3) float32 array in 0..255."""
    arr = pygame.surfarray.array3d(surf).transpose(1, 0, 2)
    return arr.astype(np.float32)


def _rgb_to_surf(rgb: np.ndarray) -> pygame.Surface:
    u8 = np.clip(rgb, 0.0, 255.0).astype(np.uint8).transpose(1, 0, 2)
    return pygame.surfarray.make_surface(u8)


def _smooth_noise(h: int, w: int, gh: int, gw: int, rng: np.random.Generator) -> np.ndarray:
    """Bilinearly upsampled smooth 2D noise in [-1, 1]."""
    grid = rng.uniform(-1.0, 1.0, size=(gh + 1, gw + 1)).astype(np.float32)
    ys = np.linspace(0.0, gh - 1e-4, h, dtype=np.float32)
    xs = np.linspace(0.0, gw - 1e-4, w, dtype=np.float32)
    yi = ys.astype(np.int32)
    xi = xs.astype(np.int32)
    fy = (ys - yi)[:, None]
    fx = (xs - xi)[None, :]
    fy = fy * fy * (3.0 - 2.0 * fy)
    fx = fx * fx * (3.0 - 2.0 * fx)
    v00 = grid[yi[:, None], xi[None, :]]
    v10 = grid[yi[:, None], xi[None, :] + 1]
    v01 = grid[yi[:, None] + 1, xi[None, :]]
    v11 = grid[yi[:, None] + 1, xi[None, :] + 1]
    top = v00 + (v10 - v00) * fx
    bot = v01 + (v11 - v01) * fx
    return top + (bot - top) * fy


def make_mat(theme: dict, px: int = 2048) -> pygame.Surface:
    s = pygame.Surface((px, px))
    mat_col = theme["mat_color"]
    mat_edge = theme["mat_edge"]
    apron_top = theme["apron_top"]
    s.fill(apron_top)
    k = px / (2.0 * RS.APRON_HALF)

    def to_px(x, y):
        return int((x + RS.APRON_HALF) * k), int((RS.APRON_HALF - y) * k)

    # Outer apron-top canvas border + stepped inner canvas piping
    inner = int((RS.APRON_HALF - RS.APRON_OUT + 5.5) * k)
    pygame.draw.rect(s, mat_edge, pygame.Rect(px // 2 - inner, px // 2 - inner, 2 * inner, 2 * inner))
    canvas = int(RS.RING_HALF * k)
    pygame.draw.rect(s, mat_col, pygame.Rect(px // 2 - canvas, px // 2 - canvas, 2 * canvas, 2 * canvas))

    # Subtle sewn canvas border line & inner corner stars
    border_col = tuple(max(0, int(v * 0.78)) for v in mat_edge)
    pygame.draw.rect(s, border_col, pygame.Rect(px // 2 - canvas, px // 2 - canvas, 2 * canvas, 2 * canvas), max(3, int(0.85 * k)))
    if theme.get("corner_stars"):
        star_col = tuple(min(255, int(v * 0.25 + 236 * 0.75)) for v in mat_col)
        for cx, cy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            star(s, star_col, to_px(cx * (RS.RING_HALF - 20), cy * (RS.RING_HALF - 20)), 8.2 * k, 3.5 * k)

    # Clean promotion lettering along apron top border
    band_mid = RS.APRON_HALF - RS.APRON_OUT * 0.46
    top_txt = str(theme.get("apron_top_text", "")).upper()
    if top_txt:
        for (x, y, ang) in ((0.0, -band_mid, 0), (band_mid, 0.0, 90), (0.0, band_mid, 180), (-band_mid, 0.0, 270)):
            text(s, top_txt, int(8.6 * k), theme["apron_top_text_col"], to_px(x, y), angle=ang)

    # Center promotion logo screen-printed onto the canvas (90% alpha so canvas weave shows through!)
    logo_w = int(float(theme.get("mat_logo_w_in", 88.0)) * k)
    logo = _load_logo_scaled(theme["id"], logo_w, logo_w)
    logo.set_alpha(228)
    s.blit(logo, logo.get_rect(center=(px // 2, px // 2)))

    # ---- Physically-inspired woven canvas texture, tension creases, seams & wear ----
    rng = np.random.default_rng(abs(hash(theme["id"])) % (2**32))
    rgb = _surf_to_rgb(s)
    yy = np.linspace(-RS.APRON_HALF, RS.APRON_HALF, px, dtype=np.float32)[:, None]
    xx = np.linspace(-RS.APRON_HALF, RS.APRON_HALF, px, dtype=np.float32)[None, :]
    in_ring = (np.abs(xx) <= RS.RING_HALF) & (np.abs(yy) <= RS.RING_HALF)

    # 1. Cross-hatched heavy duck-canvas weave (fine warp/weft fabric grain)
    idx = np.arange(px, dtype=np.float32)
    wx = np.sin(idx * (math.pi * 0.65))[None, :]
    wy = np.sin(idx * (math.pi * 0.65))[:, None]
    weave = (wx * 0.55 + wy * 0.55 + wx * wy * 0.35) * 4.2
    micro = rng.normal(0.0, 2.2, size=(px, px)).astype(np.float32)

    # 2. Broad organic canvas mottling + subtle rosin/chalk center wear (real wrestling ring patina!)
    n_broad = _smooth_noise(px, px, 16, 16, rng)
    n_med = _smooth_noise(px, px, 48, 48, rng)
    r_center = np.sqrt(xx * xx + yy * yy) / RS.RING_HALF
    center_wear = np.clip(1.0 - r_center * 1.15, 0.0, 1.0) ** 1.6
    # Subtle warm chalky wear in the middle where wrestlers grapple & bump
    wear_tint = (center_wear * (7.5 + 4.0 * n_med)) * in_ring

    # 3. Subtle stitched canvas panel seams (3 realistic sewn strips across the ring)
    seam_mask = np.zeros((px, px), dtype=np.float32)
    for seam_pos in (-44.0, 44.0):
        dist_s = np.abs(xx - seam_pos)
        seam_mask = np.maximum(seam_mask, np.exp(-((dist_s / 0.55) ** 2)) * in_ring)
        # faint highlight beside the stitched seam lip
        seam_mask -= np.exp(-(((dist_s - 0.9) / 0.45) ** 2)) * 0.35 * in_ring
    # Subtle tension pull creases radiating slightly from the 4 turnbuckle corners
    crease = np.zeros((px, px), dtype=np.float32)
    for cx, cy in ((-RS.RING_HALF, -RS.RING_HALF), (RS.RING_HALF, -RS.RING_HALF),
                   (RS.RING_HALF, RS.RING_HALF), (-RS.RING_HALF, RS.RING_HALF)):
        dx = xx - cx
        dy = yy - cy
        dc = np.sqrt(dx * dx + dy * dy) + 1e-4
        ang = np.arctan2(dy, dx)
        pull = np.exp(-dc / 44.0) * np.sin(ang * 14.0) * 3.8
        crease += pull * in_ring

    # 4. Soft ambient occlusion darkening around rope perimeter, corner posts, and outer apron drop-off
    edge_d = np.maximum(np.abs(xx), np.abs(yy))
    rope_ao = 1.0 - 0.085 * np.clip((edge_d - (RS.RING_HALF - 18.0)) / 18.0, 0.0, 1.0) * in_ring
    apron_edge_ao = 1.0 - 0.14 * np.clip((edge_d - (RS.APRON_HALF - 7.0)) / 7.0, 0.0, 1.0)
    post_ao = np.ones((px, px), dtype=np.float32)
    for cx, cy in ((-122.5, -122.5), (122.5, -122.5), (122.5, 122.5), (-122.5, 122.5)):
        d2 = (xx - cx) ** 2 + (yy - cy) ** 2
        post_ao *= 1.0 - 0.28 * np.exp(-d2 / (11.5 ** 2))

    # 5. Subtle rubber boot scuffs scattered realistically across the center wrestling area
    scuff = np.zeros((px, px), dtype=np.float32)
    for _ in range(140):
        sx = float(rng.uniform(-RS.RING_HALF * 0.78, RS.RING_HALF * 0.78))
        sy = float(rng.uniform(-RS.RING_HALF * 0.78, RS.RING_HALF * 0.78))
        ix0 = int((sx + RS.APRON_HALF) * k)
        iy0 = int((RS.APRON_HALF - sy) * k)
        rw = int(rng.integers(5, 18))
        rh = int(rng.integers(2, 6))
        val = float(rng.uniform(-9.0, -3.5))
        y0, y1 = max(0, iy0 - rh), min(px, iy0 + rh)
        x0, x1 = max(0, ix0 - rw), min(px, ix0 + rw)
        scuff[y0:y1, x0:x1] += val

    delta = (weave + micro + n_broad * 6.5 + n_med * 3.2 + crease - seam_mask * 12.0 + scuff)
    rgb = rgb + delta[:, :, None]
    # Warm chalky center patina (slight warm ivory shift)
    rgb[:, :, 0] += wear_tint * 1.05
    rgb[:, :, 1] += wear_tint * 1.00
    rgb[:, :, 2] += wear_tint * 0.90
    rgb *= (rope_ao * apron_edge_ao * post_ao)[:, :, None]
    return _rgb_to_surf(rgb)


def make_apron(theme: dict, w: int = 2048, h: int = 320) -> pygame.Surface:
    s = pygame.Surface((w, h))
    s.fill(theme["apron_bg"])
    # Stitched top binding trim + dual bottom accent stripes
    pygame.draw.rect(s, (56, 60, 70), pygame.Rect(0, 0, w, int(h * 0.055)))
    pygame.draw.rect(s, theme["apron_stripe"], pygame.Rect(0, int(h * 0.79), w, int(h * 0.068)))
    pygame.draw.rect(s, theme["apron_stripe2"], pygame.Rect(0, int(h * 0.88), w, int(h * 0.032)))

    # Center large promotion logo flanked by bold promotion lettering
    logo = _load_logo_scaled(theme["id"], int(w * 0.27), int(h * 0.64))
    left = font(int(h * 0.27), "ExtraBold").render(str(theme["apron_text_l"]).upper(), True, theme["apron_text_col"])
    right = font(int(h * 0.27), "ExtraBold").render(str(theme["apron_text_r"]).upper(), True, theme["accent"])
    gap = max(24, (w - left.get_width() - right.get_width() - logo.get_width()) // 4)
    x = gap
    cy = int(h * 0.43)
    for piece in (left, logo, right):
        s.blit(piece, piece.get_rect(midleft=(x, cy)))
        x += piece.get_width() + gap

    # ---- Draped heavy vinyl/fabric apron realism: overhang cast shadow, vertical pleats & weave ----
    rng = np.random.default_rng((abs(hash(theme["id"])) + 77) % (2**32))
    rgb = _surf_to_rgb(s)
    v = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    u = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]

    # 1. Strong overhang cast shadow right under the mat lip (top 22% of skirt) + subtle bottom floor AO
    top_sh = 0.40 + 0.60 * np.clip(v / 0.22, 0.0, 1.0) ** 0.75
    bot_sh = 0.76 + 0.24 * np.clip((1.0 - v) / 0.14, 0.0, 1.0)
    # Corner edge darkening where the skirt wraps tightly around the steel frame
    side_sh = 0.78 + 0.22 * np.clip(np.minimum(u, 1.0 - u) / 0.055, 0.0, 1.0)

    # 2. Natural vertical drapery pleats (heavier near top tie-down & bottom hem)
    pleat_amp = (0.045 + 0.035 * np.abs(v - 0.5))
    pleats = (
        0.55 * np.sin(u * math.pi * 22.0 + 0.4)
        + 0.30 * np.sin(u * math.pi * 46.0 + 1.7)
        + 0.15 * np.sin(u * math.pi * 92.0)
    ) * pleat_amp

    # 3. Fine vinyl/canvas weave + subtle vertical dust/wear near floor
    grain = rng.normal(0.0, 2.0, size=(h, w)).astype(np.float32)
    rgb = rgb * (top_sh * bot_sh * side_sh * (1.0 + pleats))[:, :, None] + grain[:, :, None]
    return _rgb_to_surf(rgb)


def make_banner(theme: dict, w: int = 320, h: int = 1280) -> pygame.Surface:
    s = pygame.Surface((w, h))
    s.fill(theme["banner_bg"])
    acc = theme["banner_accent"]
    pygame.draw.rect(s, acc, pygame.Rect(int(w * 0.06), int(h * 0.025), int(w * 0.88), int(h * 0.95)), 8)
    logo = _load_logo_scaled(theme["id"], int(w * 0.78), int(h * 0.16))
    s.blit(logo, logo.get_rect(center=(w // 2, int(h * 0.16))))
    letters = str(theme.get("banner_letters", theme["id"].upper()))
    for i, ch in enumerate(letters):
        text(s, ch, int(w * 0.56), WHITE, (w // 2, int(h * (0.38 + i * 0.18))))
    rgb = _surf_to_rgb(s)
    v = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    u = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    fold = 1.0 + 0.04 * np.sin(u * math.pi * 10.0)
    grad = 0.84 + 0.16 * (1.0 - np.abs(v - 0.42))
    return _rgb_to_surf(rgb * (fold * grad)[:, :, None])


def main():
    pygame.init()
    OUT.mkdir(parents=True, exist_ok=True)
    for theme in RING_THEMES:
        tid = theme["id"]
        mat_name, apron_name, banner_name = ring_texture_names(tid)
        for fname, surf in (
            (mat_name, make_mat(theme)),
            (apron_name, make_apron(theme)),
            (banner_name, make_banner(theme)),
        ):
            path = OUT / fname
            pygame.image.save(surf, str(path))
            print(f"wrote {path.name} {surf.get_size()}")

    # Keep default tex_mat.png / tex_apron.png / tex_banner.png synced to Classic WWF
    def_names = ring_texture_names(DEFAULT_RING_ID)
    for src_name, dst_name in zip(def_names, ("tex_mat.png", "tex_apron.png", "tex_banner.png")):
        shutil.copy2(OUT / src_name, OUT / dst_name)
    print(f"synced defaults -> {DEFAULT_RING_ID}")
    pygame.quit()


if __name__ == "__main__":
    main()
