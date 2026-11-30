"""Paint the 3D arena textures (all original art: our FPS emblem and fictional sponsors).

    .venv\\Scripts\\python tools\\make_arena_textures.py

Writes to assets/models3d/:
  tex_mat.png     2048x2048  ring canvas + apron top (covers +-APRON_HALF), image row 0 = +y side
  tex_apron.png   2048x320   apron skirt, one side (u along the side, v up the skirt)
  tex_banner.png  320x1280   hanging vertical banner
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pygame  # noqa: E402

from render3d import ring_spec as RS  # noqa: E402

OUT = ROOT / "assets" / "models3d"

MAT_BLUE = (112, 184, 228)
MAT_BLUE_EDGE = (98, 168, 214)
APRON_TOP = (226, 230, 236)
NAVY = (22, 34, 82)
RED = (196, 30, 36)
GOLD = (236, 178, 40)
WHITE = (246, 246, 248)
BLACK = (14, 14, 16)

SPONSORS = (
    ("IRONCLAD", "GYM & FITNESS", NAVY, RED),
    ("THUNDER", "COLA", RED, NAVY),
    ("NIGHTHAWK", "ENERGY", BLACK, GOLD),
    ("FRONT PAGE", "SPORTS", NAVY, GOLD),
)


def font(size: int, bold: bool = True) -> pygame.font.Font:
    f = pygame.font.Font(None, size)
    f.set_bold(bold)
    return f


def text(surf, s, size, color, center, angle=0.0, bold=True, outline=None):
    img = font(size, bold).render(s, True, color)
    if outline:
        base = pygame.Surface((img.get_width() + 8, img.get_height() + 8), pygame.SRCALPHA)
        o = font(size, bold).render(s, True, outline)
        for dx in (-3, 0, 3):
            for dy in (-3, 0, 3):
                base.blit(o, (4 + dx, 4 + dy))
        base.blit(img, (4, 4))
        img = base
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


def emblem(size: int) -> pygame.Surface:
    """Centre-mat emblem: winged star shield with FPS lettering (our own design)."""
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    c = size // 2
    # Wings
    for side in (-1, 1):
        for k in range(5):
            w = int(size * (0.42 - k * 0.06))
            h = int(size * 0.07)
            y = int(c - size * 0.16 + k * size * 0.075)
            x0 = c + side * int(size * 0.18)
            x1 = c + side * (int(size * 0.18) + w)
            pygame.draw.polygon(s, (GOLD if k % 2 == 0 else (250, 210, 110)),
                                [(x0, y), (x1, y + h // 3), (x1 - side * int(w * 0.15), y + h), (x0, y + h)])
    pygame.draw.circle(s, NAVY, (c, c), int(size * 0.30))
    pygame.draw.circle(s, GOLD, (c, c), int(size * 0.30), int(size * 0.025))
    pygame.draw.circle(s, RED, (c, c), int(size * 0.24))
    star(s, GOLD, (c, c - int(size * 0.05)), size * 0.13, size * 0.055)
    text(s, "FPS", int(size * 0.17), WHITE, (c, c + int(size * 0.13)), outline=NAVY)
    # Ribbon
    rw, rh = int(size * 0.86), int(size * 0.13)
    rib = pygame.Rect(0, 0, rw, rh)
    rib.center = (c, c + int(size * 0.33))
    pygame.draw.rect(s, NAVY, rib, border_radius=int(rh * 0.25))
    pygame.draw.rect(s, GOLD, rib, int(size * 0.012), border_radius=int(rh * 0.25))
    text(s, "PRO WRESTLING", int(size * 0.10), WHITE, rib.center)
    return s


def sponsor_panel(w: int, h: int, name: str, sub: str, fg, accent) -> pygame.Surface:
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(s, WHITE, s.get_rect(), border_radius=int(h * 0.08))
    pygame.draw.rect(s, accent, pygame.Rect(0, h - int(h * 0.16), w, int(h * 0.16)),
                     border_bottom_left_radius=int(h * 0.08), border_bottom_right_radius=int(h * 0.08))
    text(s, name, int(h * 0.50), fg, (w // 2, int(h * 0.38)))
    text(s, sub, int(h * 0.24), accent if accent != WHITE else fg, (w // 2, int(h * 0.70)))
    return s


def make_mat(px: int = 2048) -> pygame.Surface:
    s = pygame.Surface((px, px))
    s.fill(MAT_BLUE_EDGE)
    k = px / (2.0 * RS.APRON_HALF)                 # pixels per inch

    def to_px(x, y):
        # image column 0 = -x, row 0 = +y
        return int((x + RS.APRON_HALF) * k), int((RS.APRON_HALF - y) * k)

    # Apron top: light band around the outside of the ring.
    pygame.draw.rect(s, APRON_TOP, s.get_rect())
    inner = int((RS.APRON_HALF - RS.APRON_OUT + 6.0) * k)
    pygame.draw.rect(s, MAT_BLUE_EDGE, pygame.Rect(px // 2 - inner, px // 2 - inner, 2 * inner, 2 * inner))
    canvas = int(RS.RING_HALF * k)
    pygame.draw.rect(s, MAT_BLUE, pygame.Rect(px // 2 - canvas, px // 2 - canvas, 2 * canvas, 2 * canvas))
    # Subtle canvas weave / scuff noise
    import random
    rng = random.Random(3)
    for _ in range(9000):
        x, y = rng.randrange(px // 2 - canvas, px // 2 + canvas), rng.randrange(px // 2 - canvas, px // 2 + canvas)
        d = rng.choice((-6, -4, 4))
        c = tuple(max(0, min(255, v + d)) for v in MAT_BLUE)
        s.fill(c, pygame.Rect(x, y, rng.randint(2, 6), 2))
    # Centre: white square panel with the emblem.
    panel = int(46.0 * k)
    pr = pygame.Rect(0, 0, 2 * panel, 2 * panel)
    pr.center = (px // 2, px // 2)
    pygame.draw.rect(s, WHITE, pr)
    em = emblem(int(2 * panel * 0.98))
    s.blit(em, em.get_rect(center=pr.center))
    # Sponsor panels inside each rope line, reading outward toward that side's crowd.
    pw, ph = int(64.0 * k), int(17.0 * k)
    off = RS.RING_HALF - 22.0
    sides = ((0.0, -off, 0), (off, 0.0, 90), (0.0, off, 180), (-off, 0.0, 270))
    for (x, y, ang), (name, sub, fg, acc) in zip(sides, SPONSORS):
        p = sponsor_panel(pw, ph, name, sub, fg, acc)
        p = pygame.transform.rotate(p, ang)
        s.blit(p, p.get_rect(center=to_px(x, y)))
    # Small corner logos (stars) near each turnbuckle.
    for cx, cy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        star(s, WHITE, to_px(cx * (RS.RING_HALF - 20), cy * (RS.RING_HALF - 20)), 9 * k, 3.8 * k)
    # Apron-top lettering on each side.
    band_mid = RS.APRON_HALF - RS.APRON_OUT * 0.45
    for (x, y, ang) in ((0.0, -band_mid, 0), (band_mid, 0.0, 90), (0.0, band_mid, 180), (-band_mid, 0.0, 270)):
        text(s, "FRONT PAGE SPORTS  *  PRO WRESTLING", int(9.0 * k), NAVY, to_px(x, y), angle=ang)
    return s


def make_apron(w: int = 2048, h: int = 320) -> pygame.Surface:
    s = pygame.Surface((w, h))
    s.fill(BLACK)
    # Top trim + red stripe
    pygame.draw.rect(s, (60, 62, 68), pygame.Rect(0, 0, w, int(h * 0.05)))
    pygame.draw.rect(s, RED, pygame.Rect(0, int(h * 0.80), w, int(h * 0.06)))
    # Lay the three pieces out from their measured widths so nothing overlaps at any font size.
    left = font(int(h * 0.30)).render("FRONT PAGE SPORTS", True, WHITE)
    right = font(int(h * 0.30)).render("PRO WRESTLING", True, GOLD)
    em = emblem(int(h * 0.74))
    gap = (w - left.get_width() - right.get_width() - em.get_width()) // 4
    x = gap
    cy = int(h * 0.44)
    for piece in (left, em, right):
        s.blit(piece, piece.get_rect(midleft=(x, cy)))
        x += piece.get_width() + gap
    return s


def make_banner(w: int = 320, h: int = 1280) -> pygame.Surface:
    s = pygame.Surface((w, h))
    s.fill((232, 122, 40))
    pygame.draw.rect(s, WHITE, pygame.Rect(int(w * 0.08), int(h * 0.03), int(w * 0.84), int(h * 0.94)))
    pygame.draw.rect(s, (232, 122, 40), pygame.Rect(int(w * 0.14), int(h * 0.05), int(w * 0.72), int(h * 0.90)), 6)
    for i, ch in enumerate("FPSPW"):
        text(s, ch, int(w * 0.62), (150, 40, 20), (w // 2, int(h * (0.15 + i * 0.165))))
    return s


def main():
    pygame.init()
    OUT.mkdir(parents=True, exist_ok=True)
    for name, surf in (("tex_mat.png", make_mat()), ("tex_apron.png", make_apron()), ("tex_banner.png", make_banner())):
        path = OUT / name
        pygame.image.save(surf, str(path))
        print("wrote", path, surf.get_size())


if __name__ == "__main__":
    main()
