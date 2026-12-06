"""Recreate & upgrade the 2048x1152 ring and crowd plates in build/arcade2d/arenas/
with detailed WrestleFest-style multi-row cheering spectators, fan signs, canvas texture,
clean ringside floor (zero distracting foreground heads), and crisp apron banners,
while preserving arena_spec.json coordinates 100% intact.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

import numpy as np
import pygame

ROOT = Path(__file__).resolve().parents[1]
ARENA_DIR = ROOT / "build" / "arcade2d" / "arenas"
THEMES = ("wwf", "wcw", "nwo", "ecw", "tna", "aew")

THEME_PALETTES = {
    "wwf": {
        "mat": (116, 162, 228),
        "apron": (20, 48, 138),
        "trim": (244, 212, 42),
        "banner_title": "WWF WRESTLEFEST",
        "banner_sub": "WORLD WRESTLING FEDERATION",
        "signs": [("HULKAMANIA", (248, 212, 42), (186, 24, 32)), ("HITMAN!", (242, 86, 168), (18, 18, 24)),
                  ("OH YEAH!", (252, 164, 36), (24, 18, 42)), ("WWF", (246, 248, 255), (22, 54, 152))],
    },
    "wcw": {
        "mat": (132, 164, 210),
        "apron": (24, 38, 96),
        "trim": (236, 198, 48),
        "banner_title": "WCW NITRO",
        "banner_sub": "WORLD CHAMPIONSHIP WRESTLING",
        "signs": [("WOO!!", (248, 216, 52), (176, 24, 38)), ("STING!", (244, 246, 252), (14, 14, 18)),
                  ("TOO SWEET", (240, 242, 248), (14, 14, 18)), ("WCW", (248, 212, 44), (18, 48, 126))],
    },
    "nwo": {
        "mat": (196, 200, 208),
        "apron": (16, 18, 24),
        "trim": (238, 242, 248),
        "banner_title": "nWo",
        "banner_sub": "NEW WORLD ORDER",
        "signs": [("nWo 4 LIFE", (248, 250, 255), (12, 12, 16)), ("TOO SWEET", (242, 244, 248), (16, 16, 20)),
                  ("HOLLYWOOD", (248, 250, 255), (14, 14, 18)), ("4-LIFE", (248, 250, 255), (12, 12, 16))],
    },
    "ecw": {
        "mat": (152, 156, 164),
        "apron": (28, 28, 34),
        "trim": (214, 42, 50),
        "banner_title": "E C W",
        "banner_sub": "EXTREME CHAMPIONSHIP WRESTLING",
        "signs": [("E-C-W!!", (246, 248, 252), (178, 22, 32)), ("TABLES!", (246, 210, 48), (24, 18, 16)),
                  ("EXTREME!", (236, 44, 52), (14, 14, 18)), ("HARDCORE", (242, 244, 248), (22, 22, 28))],
    },
    "tna": {
        "mat": (136, 156, 198),
        "apron": (146, 24, 32),
        "trim": (244, 214, 54),
        "banner_title": "TNA IMPACT",
        "banner_sub": "TOTAL NONSTOP ACTION",
        "signs": [("TNA!!", (246, 248, 252), (186, 28, 36)), ("IMPACT!", (248, 214, 48), (18, 24, 48)),
                  ("STING!", (244, 246, 252), (14, 14, 18)), ("WOO!!", (248, 216, 52), (176, 24, 38))],
    },
    "aew": {
        "mat": (168, 172, 180),
        "apron": (18, 18, 22),
        "trim": (238, 198, 52),
        "banner_title": "A E W",
        "banner_sub": "ALL ELITE WRESTLING",
        "signs": [("A-E-W!!", (248, 216, 54), (14, 14, 18)), ("DYNAMITE!", (248, 208, 44), (24, 18, 20)),
                  ("ALL ELITE", (246, 248, 252), (16, 16, 22)), ("AEW", (248, 216, 54), (14, 14, 18))],
    },
}

SHIRT_COLS = [
    (196, 44, 44), (38, 88, 186), (222, 178, 38), (44, 148, 72),
    (218, 218, 224), (48, 48, 56), (178, 64, 152), (218, 108, 34),
]
SKIN_COLS = [(236, 182, 142), (214, 156, 114), (172, 118, 82), (124, 78, 52), (242, 196, 160)]
HAIR_COLS = [(34, 24, 20), (88, 54, 28), (196, 154, 52), (156, 56, 32), (160, 160, 170)]


def _draw_arcade_crowd(surf: pygame.Surface, theme: str, frame_i: int, font_sign: pygame.font.Font) -> None:
    w = surf.get_width()
    # Dark arena upper rafters & warm spotlight beams
    pygame.draw.rect(surf, (14, 14, 22), (0, 0, w, 396))
    beam = pygame.Surface((w, 396), pygame.SRCALPHA)
    pygame.draw.polygon(beam, (255, 244, 205, 18), [(380, 0), (640, 0), (960, 396), (220, 396)])
    pygame.draw.polygon(beam, (255, 244, 205, 18), [(1408, 0), (1668, 0), (1828, 396), (1088, 396)])
    surf.blit(beam, (0, 0))

    rng = random.Random(1991 + hash(theme) % 1000)
    signs = THEME_PALETTES[theme]["signs"]
    outline = (16, 14, 20)

    # 3 dense staggered rows of crisp pixel-outlined arcade fans
    for row in range(3):
        base_y = 66 + row * 94
        sc = 0.88 + row * 0.10
        step_x = int(74 * sc)
        offset_x = (row % 2) * (step_x // 2)
        for x in range(-20 + offset_x, w + 40, step_x):
            skin = rng.choice(SKIN_COLS)
            shirt = rng.choice(SHIRT_COLS)
            hair = rng.choice(HAIR_COLS)
            cheering = (frame_i == 2) or (frame_i == 1 and rng.random() < 0.55)
            bob = -int(6 * sc) if cheering and rng.random() < 0.5 else 0
            cx = x + rng.randint(-6, 6)
            cy = base_y + bob

            # Shoulders & torso
            tw, th = int(52 * sc), int(62 * sc)
            pygame.draw.rect(surf, outline, (cx - tw // 2 - 2, cy + int(24 * sc) - 2, tw + 4, th + 4), border_radius=8)
            pygame.draw.rect(surf, shirt, (cx - tw // 2, cy + int(24 * sc), tw, th), border_radius=7)
            # Shirt collar/highlight
            pygame.draw.rect(surf, tuple(min(255, c + 36) for c in shirt), (cx - tw // 3, cy + int(28 * sc), tw * 2 // 3, int(10 * sc)), border_radius=3)

            # Raised cheering arms on pop frames
            if cheering:
                for side in (-1, 1):
                    ax = cx + side * (tw // 2 + int(2 * sc))
                    pygame.draw.rect(surf, outline, (ax - 7, cy - int(6 * sc), 14, int(38 * sc)), border_radius=4)
                    pygame.draw.rect(surf, skin, (ax - 5, cy - int(4 * sc), 10, int(34 * sc)), border_radius=3)

            # Head, hair & facial features
            hr = int(17 * sc)
            hy = cy + int(8 * sc)
            pygame.draw.circle(surf, outline, (cx, hy), hr + 2)
            pygame.draw.circle(surf, skin, (cx, hy), hr)
            pygame.draw.arc(surf, hair, (cx - hr, hy - hr, hr * 2, hr * 2), 0.15, 3.0, max(4, int(7 * sc)))
            pygame.draw.rect(surf, hair, (cx - hr + 2, hy - hr, hr * 2 - 4, int(9 * sc)), border_radius=3)
            # Eyes & cheering mouth
            pygame.draw.circle(surf, (24, 20, 24), (cx - int(5 * sc), hy - int(1 * sc)), max(1, int(2 * sc)))
            pygame.draw.circle(surf, (24, 20, 24), (cx + int(5 * sc), hy - int(1 * sc)), max(1, int(2 * sc)))
            if cheering:
                pygame.draw.ellipse(surf, (48, 16, 20), (cx - int(4 * sc), hy + int(4 * sc), int(8 * sc), int(6 * sc)))
            else:
                pygame.draw.line(surf, (48, 22, 24), (cx - int(4 * sc), hy + int(6 * sc)), (cx + int(4 * sc), hy + int(6 * sc)), 2)

            # Occasional fan sign on row 1/2
            if row in (1, 2) and rng.random() < (0.14 if frame_i >= 1 else 0.06):
                txt, fg, bg = rng.choice(signs)
                lbl = font_sign.render(txt, True, fg)
                sw, sh = lbl.get_width() + 18, lbl.get_height() + 10
                sy_sign = cy - int(22 * sc) - (10 if cheering else 0)
                pygame.draw.rect(surf, outline, (cx - sw // 2 - 2, sy_sign - 2, sw + 4, sh + 4), border_radius=4)
                pygame.draw.rect(surf, bg, (cx - sw // 2, sy_sign, sw, sh), border_radius=3)
                surf.blit(lbl, (cx - lbl.get_width() // 2, sy_sign + 5))

    # Crisp steel ringside barricade at y=342..394
    pygame.draw.rect(surf, (24, 26, 34), (0, 342, w, 52))
    for rx in range(28, w, 44):
        pygame.draw.rect(surf, (132, 140, 156), (rx, 346, 6, 44))
    pygame.draw.rect(surf, (186, 194, 210), (0, 344, w, 7))
    pygame.draw.rect(surf, (14, 14, 20), (0, 351, w, 3))
    pygame.draw.rect(surf, (148, 156, 172), (0, 382, w, 6))


def _polish_ring_and_apron(surf: pygame.Surface, spec: dict, theme: str, font_big: pygame.font.Font, font_sub: pygame.font.Font) -> None:
    w, h = surf.get_size()
    pal = THEME_PALETTES[theme]
    cm = spec["corners_mat"]
    tl, tr, br, bl = cm["TL"], cm["TR"], cm["BR"], cm["BL"]

    # 1. Clean dark ringside floor at bottom (no foreground fan heads blocking the view!)
    pygame.draw.rect(surf, (18, 22, 34), (0, 1020, w, h - 1020))
    pygame.draw.line(surf, (38, 44, 64), (0, 1020), (w, 1020), 4)

    # 2. Subtle canvas weave & spotlight over the ring mat polygon
    mat_fx = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.polygon(mat_fx, (*pal["mat"], 42), [tl, tr, br, bl])
    for y in range(int(tl[1]), int(br[1]), 6):
        pygame.draw.line(mat_fx, (255, 255, 255, 14), (int(tl[0]), y), (int(tr[0]), y), 1)
    surf.blit(mat_fx, (0, 0))
    pygame.draw.polygon(surf, (18, 22, 34), [tl, tr, br, bl], 3)

    # 3. Crisp WrestleFest Front Apron Skirt (y=918..1020)
    ax0, ax1 = int(bl[0]) - 24, int(br[0]) + 24
    ay0, ay1 = int(bl[1]), 1020
    pygame.draw.rect(surf, (14, 14, 22), (ax0 - 3, ay0, ax1 - ax0 + 6, ay1 - ay0 + 3))
    pygame.draw.rect(surf, pal["apron"], (ax0, ay0 + 2, ax1 - ax0, ay1 - ay0 - 2))
    pygame.draw.rect(surf, pal["trim"], (ax0, ay0 + 2, ax1 - ax0, 6))
    pygame.draw.rect(surf, pal["trim"], (ax0, ay1 - 6, ax1 - ax0, 6))

    t1 = font_big.render(pal["banner_title"], True, (255, 255, 255))
    t1_sh = font_big.render(pal["banner_title"], True, (12, 12, 18))
    t2 = font_sub.render(pal["banner_sub"], True, pal["trim"])
    cx = (ax0 + ax1) // 2
    surf.blit(t1_sh, (cx - t1.get_width() // 2 + 3, ay0 + 18))
    surf.blit(t1, (cx - t1.get_width() // 2, ay0 + 15))
    surf.blit(t2, (cx - t2.get_width() // 2, ay0 + 68))


def main() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    spec = json.loads((ARENA_DIR / "arena_spec.json").read_text(encoding="utf-8"))
    font_sign = pygame.font.SysFont("impact", 18)
    font_big = pygame.font.SysFont("impact", 44)
    font_sub = pygame.font.SysFont("consolas", 20, bold=True)

    for theme in THEMES:
        for i in range(3):
            p = ARENA_DIR / f"{theme}_{i}.png"
            if not p.is_file():
                continue
            img = pygame.image.load(str(p)).convert()
            _draw_arcade_crowd(img, theme, i, font_sign)
            _polish_ring_and_apron(img, spec, theme, font_big, font_sub)
            pygame.image.save(img, str(p))
            print(f"[UPGRADED] {p.name}")


if __name__ == "__main__":
    main()
