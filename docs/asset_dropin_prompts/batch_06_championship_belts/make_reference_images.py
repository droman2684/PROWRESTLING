"""Regenerate the reference images for the championship belt prompts in this folder.

Run from the repo root:
    .venv/Scripts/python.exe docs/asset_dropin_prompts/batch_06_championship_belts/make_reference_images.py

Writes into this folder:
  ref_<belt>_blockout.png  1536x640 flat colour blockout on #FF00FF: attach to the image generator as the
                            composition + palette reference (no text, no labels).
  ref_<belt>_spec.png      the same layout on a dark sheet with zone callouts and hex swatches (for you).
  ingame_current_<kind>.png the belts the game draws today (WORLD / IC / TAG), for comparison.
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))

import pygame  # noqa: E402

pygame.init()
pygame.display.set_mode((1, 1))

W, H = 1536, 640
CX, CY = W // 2, H // 2
MAGENTA = (255, 0, 255)

LEATHER = (20, 20, 22)
LEATHER_HI = (58, 56, 54)
STITCH = (150, 140, 120)
GOLD = (232, 185, 35)
GOLD_HI = (255, 241, 160)
GOLD_LO = (138, 90, 12)
BLUE = (30, 79, 184)
RED = (194, 31, 46)
SILVER = (196, 200, 208)
WHITE = (246, 246, 246)
BLACK_PAINT = (14, 14, 14)

BELTS = {
    "wwf_heavyweight": {
        "title": "WWF HEAVYWEIGHT (WINGED EAGLE)",
        "palette": [("Leather", LEATHER), ("Gold", GOLD), ("Gold highlight", GOLD_HI), ("Gold shadow", GOLD_LO),
                    ("Blue enamel", BLUE), ("Red enamel", RED)],
    },
    "wwf_intercontinental": {
        "title": "WWF INTERCONTINENTAL (CLASSIC OVAL)",
        "palette": [("Leather", LEATHER), ("Gold", GOLD), ("Gold highlight", GOLD_HI), ("Gold shadow", GOLD_LO),
                    ("Blue enamel", BLUE), ("Red enamel", RED)],
    },
    "wwf_tag_team": {
        "title": "WWF TAG TEAM (CLASSIC CREST)",
        "palette": [("Leather", LEATHER), ("Gold", GOLD), ("Gold highlight", GOLD_HI), ("Gold shadow", GOLD_LO),
                    ("Blue enamel", BLUE), ("Red enamel", RED)],
    },
    "wcw_heavyweight": {
        "title": "WCW WORLD HEAVYWEIGHT (BIG GOLD)",
        "palette": [("Leather", LEATHER), ("Gold", GOLD), ("Gold highlight", GOLD_HI), ("Gold shadow", GOLD_LO),
                    ("Red enamel", RED), ("Engraving", (176, 128, 22))],
    },
    "nwo_heavyweight": {
        "title": "nWo WORLD HEAVYWEIGHT (SPRAY-PAINTED)",
        "palette": [("Leather", LEATHER), ("Gold", GOLD), ("Gold shadow", GOLD_LO), ("Black spray", BLACK_PAINT),
                    ("White spray", WHITE), ("Silver", SILVER)],
    },
}


# --------------------------------------------------------------------- shared parts

def strap(s: pygame.Surface) -> None:
    """Black leather strap: wide behind the centre plate, tapering toward snap tabs at both ends."""
    pts = [(40, CY - 70), (CX - 360, CY - 110), (CX - 300, CY - 150), (CX + 300, CY - 150), (CX + 360, CY - 110),
           (W - 40, CY - 70), (W - 40, CY + 70), (CX + 360, CY + 110), (CX + 300, CY + 150), (CX - 300, CY + 150),
           (CX - 360, CY + 110), (40, CY + 70)]
    pygame.draw.polygon(s, LEATHER, pts)
    pygame.draw.polygon(s, LEATHER_HI, pts, 3)
    inner = [(x + (12 if x < CX else -12), y + (12 if y < CY else -12)) for x, y in pts]
    for i in range(len(inner)):
        a, b = inner[i], inner[(i + 1) % len(inner)]
        dist = math.hypot(b[0] - a[0], b[1] - a[1])
        for k in range(0, int(dist), 16):
            t0, t1 = k / dist, min(1.0, (k + 8) / dist)
            pygame.draw.line(s, STITCH, (a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0),
                             (a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1), 2)
    for x in (70, 110, W - 110, W - 70):  # snap studs
        pygame.draw.circle(s, SILVER, (x, CY), 9)
        pygame.draw.circle(s, (90, 92, 98), (x, CY), 9, 2)


def gold_shape(s: pygame.Surface, pts, rim: int = 6) -> None:
    pygame.draw.polygon(s, GOLD_LO, [(x + 4, y + 6) for x, y in pts])
    pygame.draw.polygon(s, GOLD, pts)
    pygame.draw.polygon(s, GOLD_LO, pts, rim)
    pygame.draw.polygon(s, GOLD_HI, pts, 2)


def gold_ellipse(s: pygame.Surface, r: pygame.Rect, rim: int = 6) -> None:
    pygame.draw.ellipse(s, GOLD_LO, r.move(4, 6))
    pygame.draw.ellipse(s, GOLD, r)
    pygame.draw.ellipse(s, GOLD_LO, r, rim)
    pygame.draw.ellipse(s, GOLD_HI, r.inflate(-14, -14), 2)


def side_plates(s: pygame.Surface, inner, shape: str = "rect") -> None:
    for side in (-1, 1):
        for off in (390, 580):
            r = pygame.Rect(0, 0, 150, 176)
            r.center = (CX + side * off, CY)
            if shape == "oval":
                gold_ellipse(s, r)
                pygame.draw.ellipse(s, inner, r.inflate(-56, -70))
            else:
                pygame.draw.rect(s, GOLD_LO, r.move(4, 6), border_radius=18)
                pygame.draw.rect(s, GOLD, r, border_radius=18)
                pygame.draw.rect(s, GOLD_LO, r, 6, border_radius=18)
                pygame.draw.rect(s, GOLD_HI, r.inflate(-14, -14), 2, border_radius=14)
                pygame.draw.circle(s, inner, r.center, 42)
                pygame.draw.circle(s, GOLD_HI, r.center, 42, 3)


def globe(s: pygame.Surface, c, r: int, sea=BLUE, land=GOLD) -> None:
    pygame.draw.circle(s, sea, c, r)
    for dx, dy, rw, rh in ((-0.35, -0.2, 0.45, 0.55), (0.3, 0.15, 0.38, 0.6), (-0.1, 0.45, 0.3, 0.22)):
        pygame.draw.ellipse(s, land, pygame.Rect(c[0] + dx * r - rw * r / 2, c[1] + dy * r - rh * r / 2, rw * r, rh * r))
    for k in (-0.5, 0, 0.5):  # latitude lines
        yy = c[1] + k * r
        hw = math.sqrt(max(0.0, r * r - (k * r) ** 2))
        pygame.draw.line(s, GOLD_HI, (c[0] - hw, yy), (c[0] + hw, yy), 2)
    pygame.draw.ellipse(s, GOLD_HI, pygame.Rect(c[0] - r * 0.45, c[1] - r, r * 0.9, 2 * r), 2)
    pygame.draw.circle(s, GOLD_LO, c, r, 6)
    pygame.draw.circle(s, GOLD_HI, c, r - 6, 2)


def banner(s: pygame.Surface, r: pygame.Rect, col) -> None:
    pts = [(r.x - 26, r.y + 6), (r.x, r.y), (r.right, r.y), (r.right + 26, r.y + 6), (r.right + 10, r.centery),
           (r.right + 26, r.bottom - 6), (r.right, r.bottom), (r.x, r.bottom), (r.x - 26, r.bottom - 6), (r.x - 10, r.centery)]
    pygame.draw.polygon(s, col, pts)
    pygame.draw.polygon(s, GOLD_LO, pts, 4)
    for k in range(5):  # placeholder lettering bars (no real text)
        bx = r.x + 18 + k * (r.w - 36) // 5
        pygame.draw.rect(s, GOLD_HI, (bx, r.centery - 5, (r.w - 36) // 5 - 10, 10), border_radius=3)


def filigree_ring(s: pygame.Surface, r: pygame.Rect, n: int, dot: int, col) -> None:
    for i in range(n):
        a = 2 * math.pi * i / n
        x = r.centerx + math.cos(a) * r.w / 2
        y = r.centery + math.sin(a) * r.h / 2
        pygame.draw.circle(s, col, (int(x), int(y)), dot)


# --------------------------------------------------------------------- centre plates

def wwf_heavyweight(s: pygame.Surface) -> None:
    strap(s)
    side_plates(s, RED)
    body = [(CX - 230, CY - 120), (CX + 230, CY - 120), (CX + 250, CY + 40), (CX + 150, CY + 170), (CX, CY + 215),
            (CX - 150, CY + 170), (CX - 250, CY + 40)]
    gold_shape(s, body)
    wings = [(CX - 330, CY - 250), (CX - 200, CY - 200), (CX - 60, CY - 175), (CX, CY - 225), (CX + 60, CY - 175),
             (CX + 200, CY - 200), (CX + 330, CY - 250), (CX + 290, CY - 140), (CX + 170, CY - 105), (CX - 170, CY - 105),
             (CX - 290, CY - 140)]
    gold_shape(s, wings)
    for k in range(4):  # feather ridges
        for side in (-1, 1):
            x0 = CX + side * (90 + k * 60)
            pygame.draw.line(s, GOLD_LO, (x0, CY - 200 + k * 6), (x0 + side * 30, CY - 128), 4)
    pygame.draw.circle(s, GOLD, (CX, CY - 215), 34)
    pygame.draw.circle(s, GOLD_LO, (CX, CY - 215), 34, 5)
    globe(s, (CX, CY), 100)
    banner(s, pygame.Rect(CX - 190, CY + 92, 380, 52), RED)
    banner(s, pygame.Rect(CX - 150, CY - 110, 300, 36), BLUE)


def wwf_intercontinental(s: pygame.Surface) -> None:
    strap(s)
    side_plates(s, BLUE, shape="oval")
    outer = pygame.Rect(0, 0, 560, 400)
    outer.center = (CX, CY)
    gold_ellipse(s, outer, rim=8)
    band = outer.inflate(-60, -60)
    pygame.draw.ellipse(s, BLUE, band)
    pygame.draw.ellipse(s, GOLD_LO, band, 4)
    inner = outer.inflate(-150, -140)
    gold_ellipse(s, inner)
    globe(s, (CX - 62, CY + 10), 64)
    globe(s, (CX + 62, CY + 10), 64)
    banner(s, pygame.Rect(CX - 160, CY - 168, 320, 46), RED)
    banner(s, pygame.Rect(CX - 200, CY + 104, 400, 46), RED)


def wwf_tag_team(s: pygame.Surface) -> None:
    strap(s)
    side_plates(s, BLUE)
    crest = [(CX - 250, CY - 190), (CX - 120, CY - 230), (CX, CY - 205), (CX + 120, CY - 230), (CX + 250, CY - 190),
             (CX + 240, CY + 60), (CX + 130, CY + 175), (CX, CY + 220), (CX - 130, CY + 175), (CX - 240, CY + 60)]
    gold_shape(s, crest, rim=8)
    panel = pygame.Rect(0, 0, 380, 220)
    panel.center = (CX, CY - 20)
    pygame.draw.rect(s, BLUE, panel, border_radius=30)
    pygame.draw.rect(s, GOLD_LO, panel, 5, border_radius=30)
    globe(s, (CX, CY - 20), 92, sea=(22, 60, 150))
    for side in (-1, 1):  # two grappling wrestler silhouettes (lock-up) in front of the globe
        x = CX + side * 70
        pygame.draw.circle(s, GOLD, (x, CY - 80), 22)
        pygame.draw.polygon(s, GOLD, [(x - side * 10, CY - 58), (x + side * 40, CY - 58), (x + side * 30, CY + 40),
                                      (x + side * 50, CY + 90), (x + side * 20, CY + 90), (x, CY + 40), (x - side * 15, CY + 90),
                                      (x - side * 40, CY + 90), (x - side * 20, CY + 30)])
        pygame.draw.line(s, GOLD, (x + side * 0, CY - 40), (CX, CY - 52), 14)
    banner(s, pygame.Rect(CX - 200, CY + 110, 400, 50), RED)
    banner(s, pygame.Rect(CX - 120, CY - 205, 240, 34), RED)


def big_gold(s: pygame.Surface, enamel=RED) -> None:
    strap(s)
    side_plates(s, enamel)
    outer = pygame.Rect(0, 0, 640, 440)
    outer.center = (CX, CY + 10)
    gold_ellipse(s, outer, rim=10)
    filigree_ring(s, outer.inflate(-34, -34), 64, 7, GOLD_LO)
    filigree_ring(s, outer.inflate(-34, -34), 64, 3, GOLD_HI)
    for k in range(3):  # engraved scroll rings
        pygame.draw.ellipse(s, (176, 128, 22), outer.inflate(-80 - k * 60, -80 - k * 46), 3)
    nameplate = pygame.Rect(0, 0, 300, 58)
    nameplate.center = (CX, CY - 168)
    pygame.draw.rect(s, GOLD_LO, nameplate.move(3, 4), border_radius=12)
    pygame.draw.rect(s, GOLD, nameplate, border_radius=12)
    pygame.draw.rect(s, enamel, nameplate.inflate(-20, -20), border_radius=8)
    crown = [(CX - 70, CY - 196), (CX - 50, CY - 250), (CX - 25, CY - 214), (CX, CY - 262), (CX + 25, CY - 214),
             (CX + 50, CY - 250), (CX + 70, CY - 196)]
    gold_shape(s, crown, rim=4)
    raised = pygame.Rect(0, 0, 210, 210)
    raised.center = (CX, CY + 20)
    gold_ellipse(s, raised, rim=8)
    globe(s, (CX, CY + 20), 82, sea=(176, 128, 22), land=GOLD_HI)  # all-gold engraved globe
    banner(s, pygame.Rect(CX - 220, CY + 140, 440, 46), enamel)


def wcw_heavyweight(s: pygame.Surface) -> None:
    big_gold(s, RED)


def nwo_heavyweight(s: pygame.Surface) -> None:
    big_gold(s, BLACK_PAINT)
    # Rough black spray over-paint and crude white sprayed lettering placeholders
    spray = pygame.Surface((W, H), pygame.SRCALPHA)
    for i, (x0, y0, x1, y1) in enumerate(((CX - 300, CY - 120, CX + 290, CY - 60), (CX - 310, CY + 60, CX + 300, CY + 120),
                                          (CX - 250, CY - 10, CX + 260, CY + 20))):
        pygame.draw.line(spray, (*BLACK_PAINT, 200), (x0, y0), (x1, y1), 70 - i * 10)
    s.blit(spray, (0, 0))
    f = pygame.font.SysFont("impact", 190)
    t = f.render("nWo", True, WHITE)
    t = pygame.transform.rotate(t, 6)
    s.blit(t, t.get_rect(center=(CX, CY + 10)))
    for x in range(CX - 260, CX + 260, 37):  # drips
        pygame.draw.line(s, WHITE, (x, CY + 70), (x + 2, CY + 70 + (x * 7) % 60), 4)


DRAWERS = {
    "wwf_heavyweight": wwf_heavyweight,
    "wwf_intercontinental": wwf_intercontinental,
    "wwf_tag_team": wwf_tag_team,
    "wcw_heavyweight": wcw_heavyweight,
    "nwo_heavyweight": nwo_heavyweight,
}


# --------------------------------------------------------------------- spec sheet

def spec_sheet(slug: str, blockout: pygame.Surface) -> pygame.Surface:
    sheet = pygame.Surface((1600, 900))
    sheet.fill((14, 16, 24))
    big = pygame.font.SysFont("segoeui", 34, bold=True)
    med = pygame.font.SysFont("segoeui", 20, bold=True)
    sm = pygame.font.SysFont("segoeui", 16)
    sheet.blit(big.render(BELTS[slug]["title"], True, (255, 226, 110)), (40, 24))
    sheet.blit(sm.render(f"Layout & palette reference  •  target file: assets/belts/belt_{slug}.png  •  1536x640, background #FF00FF",
                         True, (170, 184, 210)), (42, 72))
    view = blockout.copy()
    px = pygame.PixelArray(view)
    px.replace(MAGENTA, (30, 34, 48))
    del px
    scaled = pygame.transform.smoothscale(view, (1152, 480))
    ox, oy = 40, 110
    sheet.blit(scaled, (ox, oy))
    pygame.draw.rect(sheet, (60, 70, 96), (ox, oy, 1152, 480), 1)
    k = 1152 / W

    def callout(text: str, pt: tuple[int, int], lbl: tuple[int, int]) -> None:
        p = (ox + int(pt[0] * k), oy + int(pt[1] * k))
        pygame.draw.line(sheet, (120, 220, 255), p, lbl, 2)
        pygame.draw.circle(sheet, (120, 220, 255), p, 5)
        t = sm.render(text, True, (210, 236, 255))
        sheet.blit(t, (lbl[0] - (t.get_width() if lbl[0] < p[0] else 0), lbl[1] - 10))

    callout("Centre plate (hero piece, ~40% of width)", (CX + 120, CY - 150), (1230, 150))
    callout("Black leather strap, white/gold stitching", (CX + 700, CY - 60), (1230, 230))
    callout("Inner side plates", (CX + 390, CY - 70), (1230, 300))
    callout("Outer side plates", (CX + 580, CY + 70), (1230, 400))
    callout("Snap studs / keeper tabs", (W - 70, CY), (1230, 470))

    sheet.blit(med.render("PALETTE", True, (255, 226, 110)), (40, 612))
    for i, (name, col) in enumerate(BELTS[slug]["palette"]):
        x = 40 + i * 255
        pygame.draw.rect(sheet, col, (x, 646, 60, 60), border_radius=8)
        pygame.draw.rect(sheet, (90, 100, 124), (x, 646, 60, 60), 1, border_radius=8)
        sheet.blit(sm.render(name, True, (226, 232, 244)), (x + 70, 652))
        sheet.blit(sm.render("#%02X%02X%02X" % col, True, (150, 164, 190)), (x + 70, 676))
    notes = [
        "Yellow bars inside banners are placeholders for engraved/enamel lettering; they are not the real wording.",
        "Blockout shapes show proportion and placement only. The prompt describes the real detail (engraving, gems, bevels).",
        "Attach ref_<belt>_blockout.png (the magenta one) to the generator, not this sheet.",
    ]
    for i, n in enumerate(notes):
        sheet.blit(sm.render(f"•  {n}", True, (160, 174, 198)), (40, 740 + i * 28))
    return sheet


def main() -> None:
    for slug, fn in DRAWERS.items():
        s = pygame.Surface((W, H))
        s.fill(MAGENTA)
        fn(s)
        pygame.image.save(s, str(HERE / f"ref_{slug}_blockout.png"))
        pygame.image.save(spec_sheet(slug, s), str(HERE / f"ref_{slug}_spec.png"))

    from career_mode import draw_championship_belt
    for kind in ("WORLD", "IC", "TAG"):
        s = pygame.Surface((520, 240))
        s.fill((14, 16, 24))
        draw_championship_belt(s, pygame.Rect(20, 20, 480, 200), kind, unlocked=True)
        pygame.image.save(s, str(HERE / f"ingame_current_{kind.lower()}.png"))
    print(f"Wrote reference images to {HERE}")


if __name__ == "__main__":
    main()
