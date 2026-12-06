"""Broadcast-studio UI kit for the 3D game's menus and HUD (the look of Front Page Sports Baseball
Pro's 2K26 menus: deep navy bands with a gold rule, Barlow Condensed type, rounded translucent cards
with a gold selection edge, and a keycap hint bar along the bottom).

Everything draws onto a pygame surface (the renderer's 2D overlay); sizes are given for a 1280x720
design and scale with the surface height.
"""
from __future__ import annotations

import math
from pathlib import Path

import pygame

try:
    from app_paths import get_resource_root
    _ROOT = Path(get_resource_root())
except Exception:
    _ROOT = Path(__file__).resolve().parents[2]
FONT_DIR = _ROOT / "assets" / "fonts"
UI3D_DIR = _ROOT / "assets" / "ui3d"

_ART_RAW: dict[str, pygame.Surface | None] = {}
_TILE_FILES = {
    "exhibition": "tile_exhibition.png",
    "title_ladder": "tile_title_ladder.png",
    "federation": "tile_federation.png",
    "belt": "tile_title_ladder.png",
    "quit": "tile_quit.png",
    "regular": "tile_regular_match.png",
    "tag": "tile_tag_team.png",
    "rumble": "tile_royal_rumble.png",
    "cage": "tile_steel_cage.png",
    "lms": "tile_last_man_standing.png",
    "fca": "tile_falls_count_anywhere.png",
    "tables": "tile_tables_match.png",
    "hiac": "tile_hell_in_a_cell.png",
}


def _load_art(filename: str) -> pygame.Surface | None:
    if filename not in _ART_RAW:
        path = UI3D_DIR / filename
        if path.exists():
            try:
                _ART_RAW[filename] = pygame.image.load(str(path))
            except Exception:
                _ART_RAW[filename] = None
        else:
            _ART_RAW[filename] = None
    return _ART_RAW[filename]


def tile_art(surf, kind: str, rect, selected: bool = False, radius: int = 8) -> bool:
    """Draw cropped, rounded-corner AAA broadcast tile artwork inside `rect`. Returns True if art loaded."""
    r = pygame.Rect(rect)
    fname = _TILE_FILES.get(str(kind))
    raw = _load_art(fname) if fname else None
    if raw is None or r.w < 8 or r.h < 8:
        return False
    key = ("tile_art", fname, r.size, bool(selected), int(radius))
    cached = _CACHE.get(key)
    if cached is None:
        sw, sh = raw.get_size()
        target_ar = r.w / max(1, r.h)
        src_ar = sw / max(1, sh)
        if src_ar > target_ar:
            crop_w = max(1, int(round(sh * target_ar)))
            crop_rect = pygame.Rect((sw - crop_w) // 2, 0, crop_w, sh)
        else:
            crop_h = max(1, int(round(sw / target_ar)))
            crop_rect = pygame.Rect(0, (sh - crop_h) // 2, sw, crop_h)
        cropped = raw.subsurface(crop_rect)
        scaled = pygame.Surface(r.size, pygame.SRCALPHA)
        scaled.blit(pygame.transform.smoothscale(cropped, r.size), (0, 0))

        # Subtle dark mood tint when unselected; crisp full-vibrance + subtle bottom vignette when selected
        grade = pygame.Surface(r.size, pygame.SRCALPHA)
        if not selected:
            grade.fill((10, 18, 42, 72))
        else:
            # Subtle top broadcast sheen
            pygame.draw.rect(grade, (255, 255, 255, 18), (0, 0, r.w, max(6, r.h // 5)))
        # Bottom gradient vignette so text/badges always pop cleanly
        vh = max(12, r.h // 3)
        for dy in range(vh):
            a = int(120 * (dy / max(1, vh - 1)) ** 1.4)
            pygame.draw.line(grade, (6, 10, 24, a), (0, r.h - vh + dy), (r.w, r.h - vh + dy))
        scaled.blit(grade, (0, 0))

        # Apply crisp rounded-corner alpha mask
        mask = pygame.Surface(r.size, pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=radius)
        rounded = pygame.Surface(r.size, pygame.SRCALPHA)
        rounded.blit(scaled, (0, 0))
        rounded.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

        # Clean inner frame line
        edge_col = (*GOLD, 210) if selected else (86, 114, 178, 130)
        pygame.draw.rect(rounded, edge_col, rounded.get_rect(), 1, border_radius=radius)
        cached = _CACHE[key] = rounded
    surf.blit(cached, r)
    return True

NAVY_TOP = (16, 26, 58)
NAVY_LOW = (5, 9, 22)
BAND = (8, 12, 28)
CARD_BG = (13, 21, 46)
CARD_EDGE = (74, 102, 168)
GOLD = (255, 200, 46)
RED = (226, 36, 52)
BLUE = (64, 140, 255)
WHITE = (246, 248, 252)
INK = (218, 226, 242)
MUTED = (150, 164, 196)
KEYCAP_BG = (22, 32, 64)
KEYCAP_EDGE = (118, 144, 202)
GREEN = (60, 214, 120)
AMBER = (246, 196, 52)
ORANGE = (246, 132, 44)
DANGER = (232, 52, 60)

_FONTS: dict = {}
_CACHE: dict = {}


def font(px: int, weight: str = "Bold") -> pygame.font.Font:
    """Barlow Condensed (ExtraBold / Bold / SemiBold / Medium) at a pixel size; system fallback."""
    key = (int(px), weight)
    f = _FONTS.get(key)
    if f is None:
        path = FONT_DIR / f"BarlowCondensed-{weight}.ttf"
        try:
            f = pygame.font.Font(str(path), int(px))
        except (OSError, FileNotFoundError):
            f = pygame.font.SysFont("bahnschrift,arialnarrow,arial", int(px), bold=True)
        _FONTS[key] = f
    return f


def scale(surf) -> float:
    return max(0.6, min(1.6, surf.get_height() / 720.0))


def text(surf, x, y, s, px, col=WHITE, weight="Bold", anchor="topleft", shadow=True):
    """Text with a soft drop shadow; returns its rect."""
    f = font(px, weight)
    img = f.render(str(s), True, col)
    r = img.get_rect(**{anchor: (int(x), int(y))})
    if shadow:
        sh = f.render(str(s), True, (0, 0, 0))
        sh.set_alpha(150)
        surf.blit(sh, r.move(max(1, px // 18), max(1, px // 14)))
    surf.blit(img, r)
    return r


def text_w(s, px, weight="Bold") -> int:
    return font(px, weight).size(str(s))[0]


def panel(surf, rect, alpha=214, radius=10, edge=CARD_EDGE, fill=CARD_BG, top_rule=None, shadow=True):
    """A rounded translucent studio panel (drop shadow, sheen, edge, optional coloured top rule)."""
    r = pygame.Rect(rect)
    if r.w < 4 or r.h < 4:
        return r
    key = ("panel", r.size, alpha, radius, edge, fill, top_rule)
    cached = _CACHE.get(key)
    if cached is None:
        body = pygame.Surface(r.size, pygame.SRCALPHA)
        pygame.draw.rect(body, (*fill, alpha), body.get_rect(), border_radius=radius)
        pygame.draw.rect(body, (255, 255, 255, 12), (3, 3, r.w - 6, min(18, r.h // 4)), border_radius=max(2, radius - 2))
        if edge is not None:
            pygame.draw.rect(body, (*edge, 200), body.get_rect(), 1, border_radius=radius)
        if top_rule is not None:
            pygame.draw.rect(body, (*top_rule, 240), (radius, 0, r.w - 2 * radius, 3))
        sh = pygame.Surface(r.size, pygame.SRCALPHA)
        pygame.draw.rect(sh, (0, 0, 0, 96), sh.get_rect(), border_radius=radius)
        cached = _CACHE[key] = (sh, body)
    sh, body = cached
    if shadow:
        surf.blit(sh, r.move(3, 5))
    surf.blit(body, r)
    return r


def veil(surf, alpha=150):
    """The studio gradient laid over the live 3D scene behind a menu (navy, darker toward the
    bottom, a soft overhead spotlight and an edge vignette)."""
    W, H = surf.get_size()
    key = ("veil", W, H, alpha)
    v = _CACHE.get(key)
    if v is None:
        w, h = max(160, W // 4), max(90, H // 4)
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        for y in range(h):
            k = (y / max(1, h - 1)) ** 0.8
            col = tuple(int(a + (b - a) * k) for a, b in zip(NAVY_TOP, NAVY_LOW))
            pygame.draw.line(s, (*col, min(255, int(alpha + 60 * k))), (0, y), (w, y))
        glow = pygame.Surface((w, h), pygame.SRCALPHA)
        for i in range(24, 0, -1):
            rr = int(w * 0.55 * i / 24)
            pygame.draw.ellipse(glow, (96, 132, 255, 4), (w // 2 - rr, int(-rr * 0.5), 2 * rr, int(rr * 1.1)))
        s.blit(glow, (0, 0))
        for i in range(14):
            a = int(80 * (1.0 - i / 14.0) ** 2)
            pygame.draw.rect(s, (0, 0, 0, max(1, a // 4)), (i * 2, i, w - i * 4, h - i * 2), 3)
        v = _CACHE[key] = pygame.transform.smoothscale(s, (W, H))
    surf.blit(v, (0, 0))


def header(surf, title, subtitle="", accent=(RED, GOLD)):
    """Full-width header band: gold title, gold rule, two trim stripes, subtitle on the right."""
    W = surf.get_width()
    u = scale(surf)
    hh = int(60 * u)
    pygame.draw.rect(surf, BAND, (0, 0, W, hh))
    pygame.draw.rect(surf, GOLD, (0, hh - max(2, int(2 * u)), W, max(2, int(2 * u))))
    pygame.draw.rect(surf, accent[0], (0, hh, W, max(2, int(3 * u))))
    text(surf, int(34 * u), hh // 2, str(title).upper(), int(32 * u), GOLD, "ExtraBold", anchor="midleft")
    if subtitle:
        text(surf, W - int(30 * u), hh // 2, str(subtitle).upper(), int(16 * u), MUTED, "SemiBold", anchor="midright")
    return hh


def keycap(surf, x, cy, label, px):
    """A keyboard / pad keycap pill; returns its width."""
    w = text_w(label, px, "ExtraBold") + int(px * 1.1)
    h = int(px * 1.75)
    r = pygame.Rect(int(x), int(cy - h // 2), w, h)
    pygame.draw.rect(surf, KEYCAP_BG, r, border_radius=max(3, h // 4))
    pygame.draw.rect(surf, KEYCAP_EDGE, r, 1, border_radius=max(3, h // 4))
    pygame.draw.line(surf, (166, 188, 236), (r.x + 4, r.y + 1), (r.right - 4, r.y + 1), 1)
    text(surf, r.centerx, r.centery, label, px, GOLD, "ExtraBold", anchor="center", shadow=False)
    return w


def hint_bar(surf, items, band=True):
    """Bottom bar of (keycap, label) hints, centred."""
    W, H = surf.get_size()
    u = scale(surf)
    bh = int(38 * u)
    y0 = H - bh
    if band:
        pygame.draw.rect(surf, BAND, (0, y0, W, bh))
        pygame.draw.rect(surf, (56, 78, 134), (0, y0, W, 1))
    t_px, k_px, gap = int(15 * u), int(12 * u), int(24 * u)
    widths = []
    for key, label in items:
        kw = (text_w(key, k_px, "ExtraBold") + int(k_px * 1.1) + int(7 * u)) if key else 0
        widths.append(kw + text_w(str(label).upper(), t_px, "SemiBold"))
    x = (W - (sum(widths) + gap * max(0, len(items) - 1))) // 2
    cy = y0 + bh // 2
    for (key, label), w in zip(items, widths):
        xx = x
        if key:
            xx += keycap(surf, x, cy, key, k_px) + int(7 * u)
        text(surf, xx, cy, str(label).upper(), t_px, INK, "SemiBold", anchor="midleft", shadow=False)
        x += w + gap
    return bh


def card(surf, rect, selected=False, t=0.0, alpha=226, radius=12, accent=CARD_EDGE, sel_col=GOLD):
    """A menu card: rounded, translucent, lifted with a pulsing edge when selected."""
    r = pygame.Rect(rect)
    if selected:
        r = r.move(0, -4)
    panel(surf, r, alpha=alpha, radius=radius, edge=sel_col if selected else accent, top_rule=sel_col)
    if selected:
        pulse = 0.5 + 0.5 * math.sin(t * 6.0)
        c = tuple(min(255, int(v * (0.75 + 0.25 * pulse))) for v in sel_col)
        pygame.draw.rect(surf, c, r.inflate(6, 6), 3, border_radius=radius + 3)
    return r


def pill_bar(surf, rect, frac, col, back=(10, 14, 30), right_to_left=False, segments=0, glow=False):
    """A rounded meter: fill fraction in a dark track, optional segment ticks, top highlight."""
    r = pygame.Rect(rect)
    rad = r.h // 2
    pygame.draw.rect(surf, back, r, border_radius=rad)
    w = int(r.w * max(0.0, min(1.0, frac)))
    if w > 0:
        fr = pygame.Rect(r.right - w if right_to_left else r.left, r.top, w, r.h)
        pygame.draw.rect(surf, col, fr, border_radius=rad)
        hi = tuple(min(255, int(c * 1.25 + 30)) for c in col)
        pygame.draw.rect(surf, hi, (fr.x + rad // 2, fr.y + 1, max(1, fr.w - rad), max(1, r.h // 4)),
                         border_radius=max(1, r.h // 8))
        if glow:
            g = pygame.Surface((r.w + 16, r.h + 16), pygame.SRCALPHA)
            pygame.draw.rect(g, (*col, 70), g.get_rect(), border_radius=rad + 8)
            surf.blit(g, (r.x - 8, r.y - 8))
    if segments:
        for i in range(1, segments):
            x = r.left + r.w * i // segments
            pygame.draw.line(surf, (4, 6, 14), (x, r.top + 1), (x, r.bottom - 2), 2)
    pygame.draw.rect(surf, (70, 92, 150), r, 1, border_radius=rad)


def tag(surf, x, cy, label, col, px, anchor="midleft"):
    """A small solid colour tag (P1 / CPU)."""
    w = text_w(label, px, "ExtraBold") + int(px * 0.9)
    h = int(px * 1.45)
    r = pygame.Rect(0, 0, w, h)
    setattr(r, anchor, (int(x), int(cy)))
    pygame.draw.rect(surf, col, r, border_radius=max(2, h // 4))
    text(surf, r.centerx, r.centery, label, px, WHITE, "ExtraBold", anchor="center", shadow=False)
    return r


# ---- line icons for the menu tiles -------------------------------------------------------------
def icon(surf, kind, center, size, col=WHITE):
    cx, cy = center
    s = size
    lw = max(2, int(s * 0.07))
    if kind == "exhibition":                       # two figures squared up: a ring with corner posts
        ring = pygame.Rect(0, 0, int(s * 0.9), int(s * 0.62))
        ring.center = (cx, cy + int(s * 0.08))
        for k in range(3):
            pygame.draw.line(surf, col, (ring.left, ring.top + k * ring.h // 3 + 2),
                             (ring.right, ring.top + k * ring.h // 3 + 2), lw)
        for x in (ring.left, ring.right):
            pygame.draw.line(surf, col, (x, ring.top - int(s * 0.12)), (x, ring.bottom), lw + 1)
        pygame.draw.circle(surf, GOLD, (cx, ring.top - int(s * 0.2)), int(s * 0.1), lw)
    elif kind == "quit":
        r = pygame.Rect(0, 0, int(s * 0.5), int(s * 0.7))
        r.midright = (cx + int(s * 0.05), cy)
        pygame.draw.lines(surf, col, False, [(r.right, r.top + int(s * 0.15)), (r.right, r.top), r.topleft,
                                              r.bottomleft, (r.right, r.bottom), (r.right, r.bottom - int(s * 0.15))], lw)
        pygame.draw.line(surf, col, (cx - int(s * 0.1), cy), (cx + int(s * 0.42), cy), lw)
        pygame.draw.lines(surf, col, False, [(cx + int(s * 0.28), cy - int(s * 0.14)), (cx + int(s * 0.42), cy),
                                              (cx + int(s * 0.28), cy + int(s * 0.14))], lw)
    elif kind == "regular":                        # the ring: posts and three ropes in perspective
        top = [(cx - int(s * 0.32), cy - int(s * 0.18)), (cx + int(s * 0.32), cy - int(s * 0.18))]
        bot = [(cx - int(s * 0.46), cy + int(s * 0.26)), (cx + int(s * 0.46), cy + int(s * 0.26))]
        pygame.draw.polygon(surf, col, [top[0], top[1], bot[1], bot[0]], lw)
        for k in (1, 2):
            f = k / 3.0
            pygame.draw.line(surf, col, (top[0][0] + (bot[0][0] - top[0][0]) * f, top[0][1] + (bot[0][1] - top[0][1]) * f),
                             (top[1][0] + (bot[1][0] - top[1][0]) * f, top[1][1] + (bot[1][1] - top[1][1]) * f), max(1, lw - 1))
        for p in top + bot:
            pygame.draw.line(surf, GOLD, p, (p[0], p[1] - int(s * 0.16)), lw + 1)
    elif kind == "cage":                           # a steel cage: a square grid of bars
        r = pygame.Rect(0, 0, int(s * 0.8), int(s * 0.8))
        r.center = center
        pygame.draw.rect(surf, col, r, lw + 1, border_radius=3)
        for k in range(1, 5):
            x = r.left + r.w * k // 5
            y = r.top + r.h * k // 5
            pygame.draw.line(surf, col, (x, r.top), (x, r.bottom), max(1, lw - 1))
            pygame.draw.line(surf, col, (r.left, y), (r.right, y), max(1, lw - 1))
    elif kind == "belt":                           # Winged Eagle championship belt icon
        strap = pygame.Rect(0, 0, int(s * 0.96), int(s * 0.30))
        strap.center = (cx, cy + int(s * 0.04))
        pygame.draw.rect(surf, (18, 22, 36), strap, border_radius=max(3, int(s * 0.08)))
        pygame.draw.rect(surf, col, strap, max(2, lw - 1), border_radius=max(3, int(s * 0.08)))
        for sx in (-0.31, 0.31):
            sp = pygame.Rect(0, 0, int(s * 0.17), int(s * 0.24))
            sp.center = (cx + int(s * sx), strap.centery)
            pygame.draw.rect(surf, GOLD, sp, border_radius=3)
            pygame.draw.rect(surf, (40, 28, 6), sp, 1, border_radius=3)
        # Center winged plate
        wings = [
            (cx - int(s * 0.24), cy - int(s * 0.20)),
            (cx - int(s * 0.09), cy - int(s * 0.30)),
            (cx, cy - int(s * 0.16)),
            (cx + int(s * 0.09), cy - int(s * 0.30)),
            (cx + int(s * 0.24), cy - int(s * 0.20)),
            (cx + int(s * 0.19), cy + int(s * 0.24)),
            (cx, cy + int(s * 0.30)),
            (cx - int(s * 0.19), cy + int(s * 0.24)),
        ]
        pygame.draw.polygon(surf, GOLD, wings)
        pygame.draw.polygon(surf, col, wings, max(1, lw - 1))
        pygame.draw.circle(surf, BLUE, (cx, cy + int(s * 0.04)), max(3, int(s * 0.085)))
        pygame.draw.circle(surf, (40, 28, 6), (cx, cy + int(s * 0.04)), max(3, int(s * 0.085)), 1)


def winged_eagle_belt(surf, center, w: int, t: float = 0.0, glow: bool = True):
    """Draw the high-res Winged Eagle WWF World Heavyweight Championship belt showcase graphic."""
    cx, cy = int(center[0]), int(center[1])
    raw = _load_art("winged_eagle_belt.png")
    if raw is not None:
        sw, sh = raw.get_size()
        tw = max(40, int(w))
        th = max(16, int(round(tw * sh / max(1, sw))))
        if glow:
            gkey = ("belt_glow", tw, th)
            g = _CACHE.get(gkey)
            if g is None:
                gw, gh = int(tw * 1.18), int(th * 1.55)
                g = pygame.Surface((gw, gh), pygame.SRCALPHA)
                for i in range(12, 0, -1):
                    a = int(15 * (1.0 - i / 13.0))
                    rx = int(gw * 0.48 * i / 12)
                    ry = int(gh * 0.44 * i / 12)
                    pygame.draw.ellipse(g, (*GOLD, max(2, a)), (gw // 2 - rx, gh // 2 - ry, rx * 2, ry * 2))
                _CACHE[gkey] = g
            surf.blit(g, g.get_rect(center=(cx, cy)))
        bkey = ("belt_scaled", tw, th)
        img = _CACHE.get(bkey)
        if img is None:
            img = _CACHE[bkey] = pygame.transform.smoothscale(raw, (tw, th))
        surf.blit(img, img.get_rect(center=(cx, cy)))
        return

    # Vector fallback if asset is unavailable
    u = w / 360.0
    h = int(124 * u)
    if glow:
        g = pygame.Surface((int(w * 1.18), int(h * 1.45)), pygame.SRCALPHA)
        gw, gh = g.get_size()
        for i in range(10, 0, -1):
            a = int(14 * (1.0 - i / 11.0))
            rx = int(gw * 0.48 * i / 10)
            ry = int(gh * 0.44 * i / 10)
            pygame.draw.ellipse(g, (*GOLD, max(2, a)), (gw // 2 - rx, gh // 2 - ry, rx * 2, ry * 2))
        surf.blit(g, (cx - gw // 2, cy - gh // 2))

    # Black leather strap (tapered classic WWF silhouette)
    strap_pts = [
        (cx - 176 * u, cy - 22 * u),
        (cx - 120 * u, cy - 30 * u),
        (cx - 56 * u, cy - 34 * u),
        (cx + 56 * u, cy - 34 * u),
        (cx + 120 * u, cy - 30 * u),
        (cx + 176 * u, cy - 22 * u),
        (cx + 180 * u, cy),
        (cx + 176 * u, cy + 22 * u),
        (cx + 120 * u, cy + 30 * u),
        (cx + 56 * u, cy + 34 * u),
        (cx - 56 * u, cy + 34 * u),
        (cx - 120 * u, cy + 30 * u),
        (cx - 176 * u, cy + 22 * u),
        (cx - 180 * u, cy),
    ]
    pygame.draw.polygon(surf, (16, 18, 24), strap_pts)
    pygame.draw.polygon(surf, (92, 76, 36), strap_pts, max(2, int(2.2 * u)))

    # Gold snaps on strap ends
    for sx in (-160, -148, 148, 160):
        for sy in (-10, 10):
            pygame.draw.circle(surf, (186, 146, 44), (int(cx + sx * u), int(cy + sy * u)), max(2, int(3.0 * u)))

    # Four gold side plates (2 per side)
    gold_hi = (255, 224, 96)
    gold_mid = (232, 178, 36)
    gold_lo = (144, 102, 16)
    for sx, pw, ph in ((-116, 30, 38), (-78, 34, 46), (78, 34, 46), (116, 30, 38)):
        pr = pygame.Rect(0, 0, int(pw * u), int(ph * u))
        pr.center = (int(cx + sx * u), cy)
        pygame.draw.rect(surf, gold_mid, pr, border_radius=max(3, int(6 * u)))
        pygame.draw.rect(surf, gold_hi, pr.inflate(-int(4 * u), -int(4 * u)), max(1, int(1.5 * u)), border_radius=max(2, int(4 * u)))
        pygame.draw.rect(surf, gold_lo, pr, max(1, int(1.6 * u)), border_radius=max(3, int(6 * u)))
        pygame.draw.circle(surf, (38, 78, 166), pr.center, max(3, int(min(pw, ph) * 0.22 * u)))
        pygame.draw.circle(surf, gold_hi, pr.center, max(3, int(min(pw, ph) * 0.22 * u)), 1)

    # Iconic Winged Eagle center plate
    plate = [
        (cx - 56 * u, cy - 30 * u),
        (cx - 46 * u, cy - 48 * u),
        (cx - 22 * u, cy - 58 * u),
        (cx, cy - 42 * u),
        (cx + 22 * u, cy - 58 * u),
        (cx + 46 * u, cy - 48 * u),
        (cx + 56 * u, cy - 30 * u),
        (cx + 52 * u, cy + 28 * u),
        (cx + 32 * u, cy + 50 * u),
        (cx, cy + 56 * u),
        (cx - 32 * u, cy + 50 * u),
        (cx - 52 * u, cy + 28 * u),
    ]
    pygame.draw.polygon(surf, gold_mid, plate)
    inner_plate = [(cx + (x - cx) * 0.88, cy + (y - cy) * 0.88) for x, y in plate]
    pygame.draw.polygon(surf, gold_hi, inner_plate, max(1, int(2.0 * u)))
    pygame.draw.polygon(surf, gold_lo, plate, max(2, int(2.5 * u)))

    # Eagle wing feather accents
    for side in (-1, 1):
        for k in range(3):
            y0 = cy - (34 - k * 11) * u
            pygame.draw.line(surf, gold_lo, (cx + side * 14 * u, y0 + 5 * u), (cx + side * (46 - k * 3) * u, y0 - 8 * u), max(1, int(2 * u)))

    # Blue globe centerpiece
    gr = max(6, int(22 * u))
    pygame.draw.circle(surf, (24, 68, 162), (cx, int(cy + 4 * u)), gr)
    pygame.draw.circle(surf, (78, 138, 240), (cx, int(cy + 4 * u)), gr, max(1, int(2 * u)))
    for dy in (-9, 0, 9):
        pygame.draw.line(surf, (132, 184, 255), (cx - int(gr * 0.82), int(cy + (4 + dy) * u)),
                         (cx + int(gr * 0.82), int(cy + (4 + dy) * u)), 1)
    pygame.draw.ellipse(surf, (132, 184, 255), (cx - int(gr * 0.48), int(cy + 4 * u) - gr, int(gr * 0.96), gr * 2), 1)

    # Classic red CHAMPION banner across bottom of center plate
    br = pygame.Rect(0, 0, int(84 * u), int(18 * u))
    br.center = (cx, int(cy + 34 * u))
    pygame.draw.rect(surf, RED, br, border_radius=max(2, int(4 * u)))
    pygame.draw.rect(surf, gold_hi, br, 1, border_radius=max(2, int(4 * u)))
    if w >= 180:
        text(surf, br.centerx, br.centery, "WWF CHAMPION", max(8, int(10 * u)), WHITE, "ExtraBold", anchor="center", shadow=False)

    # Animated metallic shimmer sweep
    if t > 0.0:
        shimmer = (math.sin(t * 2.4) * 0.5 + 0.5)
        sx = cx - 44 * u + shimmer * 88 * u
        pygame.draw.line(surf, (255, 252, 220), (sx - 6 * u, cy - 38 * u), (sx + 10 * u, cy + 38 * u), max(1, int(2.2 * u)))


def logo(surf, center, w):
    """The game's modern 3D metallic broadcast logo (assets/ui3d/logo_fps_wrestling.png)."""
    cx, cy = int(center[0]), int(center[1])
    raw = _load_art("logo_fps_wrestling.png")
    if raw is not None:
        sw, sh = raw.get_size()
        tw = max(80, int(w))
        th = max(40, int(round(tw * sh / max(1, sw))))
        key = ("logo_3d", tw, th)
        cached = _CACHE.get(key)
        if cached is None:
            img = pygame.Surface((tw, th), pygame.SRCALPHA)
            img.blit(pygame.transform.smoothscale(raw, (tw, th)), (0, 0))
            # Soft dark drop-shadow behind the 3D metallic emblem for maximum broadcast pop
            sh_img = img.copy()
            sh_img.fill((0, 0, 0, 140), special_flags=pygame.BLEND_RGBA_MULT)
            cached = _CACHE[key] = (sh_img, img)
        sh_img, img = cached
        r = img.get_rect(center=(cx, cy))
        surf.blit(sh_img, r.move(4, 7))
        surf.blit(img, r)
        return

    # Vector fallback if asset is unavailable
    u = w / 520.0
    # shield
    sh = [(cx - 250 * u, cy - 120 * u), (cx + 250 * u, cy - 120 * u), (cx + 228 * u, cy + 70 * u),
          (cx, cy + 150 * u), (cx - 228 * u, cy + 70 * u)]
    g = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    pygame.draw.polygon(g, (10, 16, 40, 225), sh)
    pygame.draw.polygon(g, (*GOLD, 255), sh, max(3, int(6 * u)))
    inner = [(x * 0.92 + cx * 0.08, y * 0.92 + cy * 0.08) for x, y in sh]
    pygame.draw.polygon(g, (*BLUE, 200), inner, max(1, int(2 * u)))
    surf.blit(g, (0, 0))
    # FPS
    big = int(150 * u)
    text(surf, cx, cy - 30 * u, "FPS", big, WHITE, "ExtraBold", anchor="center")
    # banner
    b = pygame.Rect(0, 0, int(470 * u), int(62 * u))
    b.center = (cx, int(cy + 52 * u))
    pygame.draw.polygon(surf, (140, 14, 26), [(b.left - 26 * u, b.top + 10 * u), (b.left, b.top + 10 * u),
                                               (b.left, b.bottom + 6 * u), (b.left - 26 * u, b.bottom + 6 * u),
                                               (b.left - 12 * u, b.centery + 8 * u)])
    pygame.draw.polygon(surf, (140, 14, 26), [(b.right + 26 * u, b.top + 10 * u), (b.right, b.top + 10 * u),
                                               (b.right, b.bottom + 6 * u), (b.right + 26 * u, b.bottom + 6 * u),
                                               (b.right + 12 * u, b.centery + 8 * u)])
    pygame.draw.rect(surf, RED, b, border_radius=int(6 * u))
    pygame.draw.rect(surf, GOLD, b, max(2, int(3 * u)), border_radius=int(6 * u))
    text(surf, cx, b.centery, "PRO WRESTLING", int(46 * u), WHITE, "ExtraBold", anchor="center")
    t3 = pygame.Rect(0, 0, int(96 * u), int(40 * u))
    t3.center = (cx, int(cy + 116 * u))
    pygame.draw.rect(surf, GOLD, t3, border_radius=int(8 * u))
    text(surf, t3.centerx, t3.centery, "3D", int(34 * u), (20, 16, 8), "ExtraBold", anchor="center", shadow=False)
