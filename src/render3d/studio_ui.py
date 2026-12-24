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
    "career": "tile_career.png",
    "title_ladder": "tile_title_ladder.png",
    "federation": "tile_federation.png",
    "belt": "tile_title_ladder.png",
    "quit": "tile_quit.png",
    "regular": "tile_regular_match.png",
    "tag": "tile_tag_team.png",
    "rumble": "tile_royal_rumble.png",
    "cage": "tile_steel_cage.png",
    "ladder": "tile_ladder_match.png",
    "nodq": "tile_nodq_extreme.png",
    "lms": "tile_last_man_standing.png",
    "fca": "tile_falls_count_anywhere.png",
    "tables": "tile_tables_match.png",
    "hiac": "tile_hell_in_a_cell.png",
    # after 2.0: rendered in the game's own engine (tools/make_menu_tiles.py)
    "roster": "tile_roster.png",
    "settings": "tile_settings.png",
    "dojo": "tile_dojo.png",
    "chamber": "tile_elimination_chamber.png",
    "triple": "tile_triple_threat.png",
    "fatal4": "tile_fatal_4way.png",
    "survivor": "tile_survivor_series.png",
    "wargames": "tile_wargames.png",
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
            grade.fill((12, 13, 18, 86))
        else:
            # Subtle top broadcast sheen
            pygame.draw.rect(grade, (255, 255, 255, 22), (0, 0, r.w, max(6, r.h // 5)))
        # Bottom gradient vignette so text/badges always pop cleanly
        vh = max(12, r.h // 3)
        for dy in range(vh):
            a = int(140 * (dy / max(1, vh - 1)) ** 1.4)
            pygame.draw.line(grade, (8, 9, 14, a), (0, r.h - vh + dy), (r.w, r.h - vh + dy))
        scaled.blit(grade, (0, 0))

        # Apply crisp rounded-corner alpha mask
        mask = pygame.Surface(r.size, pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=radius)
        rounded = pygame.Surface(r.size, pygame.SRCALPHA)
        rounded.blit(scaled, (0, 0))
        rounded.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

        # Clean inner frame line
        edge_col = (*WHITE, 235) if selected else (96, 102, 118, 140)
        pygame.draw.rect(rounded, edge_col, rounded.get_rect(), 2 if selected else 1, border_radius=radius)
        cached = _CACHE[key] = rounded
    surf.blit(cached, r)
    return True

NAVY_TOP = (24, 26, 33)
NAVY_LOW = (10, 11, 15)
BAND = (10, 11, 16)
CARD_BG = (20, 22, 28)
CARD_EDGE = (74, 78, 92)
CRIMSON = (204, 24, 38)
CRIMSON_DARK = (118, 12, 20)
GOLD = (245, 196, 48)
RED = (218, 28, 42)
BLUE = (56, 134, 245)
WHITE = (248, 250, 252)
INK = (224, 228, 238)
MUTED = (156, 162, 178)
KEYCAP_BG = (28, 30, 38)
KEYCAP_EDGE = (116, 122, 138)
GREEN = (56, 208, 114)
AMBER = (246, 196, 52)
ORANGE = (246, 132, 44)
DANGER = (232, 52, 60)

_FONTS: dict = {}
_CACHE: dict = {}


TEXT_SCALE = 1.0       # WRC11.4: Settings > TEXT SIZE (accessibility.apply)
HUD_SCALE = 1.0        # WRC11.4: Settings > HUD SCALE: the in-match overlays that size by scale()


_TEXT: dict = {}        # (font, text, colour) -> (its picture, its shadow)
_WIDTH: dict = {}       # (font, text) -> width in pixels


def font(px: int, weight: str = "Bold") -> pygame.font.Font:
    """Barlow Condensed (ExtraBold / Bold / SemiBold / Medium) at a pixel size; system fallback."""
    px = max(6, int(round(px * TEXT_SCALE)))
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
    return max(0.6, min(2.0, surf.get_height() / 720.0 * HUD_SCALE))


def text(surf, x, y, s, px, col=WHITE, weight="Bold", anchor="topleft", shadow=True):
    """Text with a soft drop shadow; returns its rect."""
    f = font(px, weight)
    key = (f, str(s), tuple(col))
    pair = _TEXT.get(key)
    if pair is None:                                 # WRC40: a HUD draws the same ~25 labels every frame
        sh = f.render(str(s), True, (0, 0, 0))
        sh.set_alpha(150)
        if len(_TEXT) >= 600:
            _TEXT.clear()
        pair = _TEXT[key] = (f.render(str(s), True, col), sh)
    img, sh = pair
    r = img.get_rect(**{anchor: (int(x), int(y))})
    if shadow:
        surf.blit(sh, r.move(max(1, px // 18), max(1, px // 14)))
    surf.blit(img, r)
    return r


def text_w(s, px, weight="Bold") -> int:
    f = font(px, weight)
    key = (f, str(s))
    w = _WIDTH.get(key)
    if w is None:
        if len(_WIDTH) >= 2000:
            _WIDTH.clear()
        w = _WIDTH[key] = f.size(str(s))[0]
    return w


def fit(s, px, weight, max_w) -> str:
    """s as drawn at px/weight, cut to max_w pixels on a whole word with an ellipsis if it overflows."""
    s = str(s)
    if max_w <= 0 or text_w(s, px, weight) <= max_w:
        return s
    words = s.split(" ")
    while len(words) > 1:
        words.pop()
        cut = " ".join(words).rstrip(" ,.;:-—•&(+") + "…"
        if text_w(cut, px, weight) <= max_w:
            return cut
    while len(s) > 1 and text_w(s + "…", px, weight) > max_w:
        s = s[:-1]
    return s + "…"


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
    """Dark broadcast-studio charcoal gradient with soft arena overhead spotlights and vignette."""
    W, H = surf.get_size()
    key = ("veil2k", W, H, alpha)
    v = _CACHE.get(key)
    if v is None:
        w, h = max(160, W // 4), max(90, H // 4)
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        for y in range(h):
            k = (y / max(1, h - 1)) ** 0.85
            col = tuple(int(a + (b - a) * k) for a, b in zip(NAVY_TOP, NAVY_LOW))
            pygame.draw.line(s, (*col, min(255, int(alpha + 66 * k))), (0, y), (w, y))
        glow = pygame.Surface((w, h), pygame.SRCALPHA)
        # Soft overhead stadium spotlight glow (WWE 2K17/2K25 studio feel)
        for sx in (int(w * 0.50), int(w * 0.72), int(w * 0.28)):
            for i in range(18, 0, -1):
                rr = int(w * 0.34 * i / 18)
                a_g = 5 if sx == int(w * 0.50) else 3
                pygame.draw.ellipse(glow, (220, 226, 240, a_g), (sx - rr, int(-rr * 0.55), 2 * rr, int(rr * 1.05)))
        s.blit(glow, (0, 0))
        for i in range(14):
            a = int(92 * (1.0 - i / 14.0) ** 2)
            pygame.draw.rect(s, (0, 0, 0, max(1, a // 4)), (i * 2, i, w - i * 4, h - i * 2), 3)
        v = _CACHE[key] = pygame.transform.smoothscale(s, (W, H))
    surf.blit(v, (0, 0))


def stage_backdrop(surf, show_title: str = "", brand_logo=None, accent=CRIMSON, is_ppv: bool = False):
    """WWE 2K25/2K26 Universe broadcast stage backdrop: rich opaque obsidian studio wall,
    soft radial spotlight behind the Titantron, diagonal brand laser beams, side LED truss strips,
    and giant backlit centered show/PPV logo."""
    W, H = surf.get_size()
    key = ("stage2k_v2", W, H, tuple(accent[:3]), bool(is_ppv))
    bg = _CACHE.get(key)
    if bg is None:
        bg = pygame.Surface((W, H), pygame.SRCALPHA)
        # 1. Rich opaque obsidian studio wall (never washes out on alpha compositing!)
        for y in range(H):
            k = y / max(1, H - 1)
            c0 = (20, 21, 26) if not is_ppv else (26, 22, 16)
            c1 = (8, 9, 13)
            col = tuple(int(a + (b - a) * k) for a, b in zip(c0, c1))
            pygame.draw.line(bg, (*col, 255), (0, y), (W, y))
        # 2. Soft backlit radial glow behind the center Titantron logo
        glow = pygame.Surface((W, H), pygame.SRCALPHA)
        for i in range(22, 0, -1):
            rx = int(W * 0.38 * i / 22)
            ry = int(H * 0.30 * i / 22)
            pygame.draw.ellipse(glow, (*accent[:3], 8), (W // 2 - rx, int(H * 0.25) - ry, 2 * rx, 2 * ry))
        bg.blit(glow, (0, 0))
        # 3. Subtle diagonal broadcast LED laser beams (blitted cleanly on an overlay layer)
        fx = pygame.Surface((W, H), pygame.SRCALPHA)
        pygame.draw.line(fx, (*accent[:3], 44), (0, int(H * 0.14)), (W, int(H * 0.25)), 16)
        pygame.draw.line(fx, (*accent[:3], 185), (0, int(H * 0.14)), (W, int(H * 0.25)), 3)
        pygame.draw.line(fx, (*accent[:3], 30), (0, int(H * 0.37)), (W, int(H * 0.28)), 10)
        pygame.draw.line(fx, (*accent[:3], 150), (0, int(H * 0.37)), (W, int(H * 0.28)), 2)
        # Left & right vertical LED stage truss strips (like RAW stage columns)
        for side_x, tilt in ((0, 1), (W - 72, -1)):
            for row in range(10):
                ry = int(H * 0.08) + row * 46
                pts = [
                    (side_x, ry),
                    (side_x + 72, ry + tilt * 12),
                    (side_x + 72, ry + tilt * 12 + 11),
                    (side_x, ry + 11),
                ]
                pygame.draw.polygon(fx, (220, 224, 236, 46 if row % 2 == 0 else 24), pts)
        bg.blit(fx, (0, 0))
        # 4. Smooth dark lower stage vignette (blitted via SRCALPHA layer so alpha stays 255!)
        vig = pygame.Surface((W, H), pygame.SRCALPHA)
        vh = int(H * 0.46)
        for dy in range(vh):
            a = int(210 * (dy / max(1, vh - 1)) ** 1.15)
            pygame.draw.line(vig, (5, 6, 9, a), (0, H - vh + dy), (W, H - vh + dy))
        bg.blit(vig, (0, 0))
        _CACHE[key] = bg
    surf.blit(bg, (0, 0))

    # WRC16.4: Backlit show / PPV logo positioned in upper Titantron header clear of wrestler heads
    cx, cy = W // 2, int(H * 0.125)
    if brand_logo is not None:
        lr = brand_logo.get_rect(center=(cx, cy))
        surf.blit(brand_logo, lr)
    elif show_title:
        txt = str(show_title).upper()
        px = 46
        while px > 28 and text_w(txt, px, "ExtraBold") > int(W * 0.52):
            px -= 2
        tw = text_w(txt, px, "ExtraBold")
        bar_y = cy + int(px * 0.40)
        pts = [
            (cx - tw // 2 - 20, bar_y),
            (cx + tw // 2 + 24, bar_y - 4),
            (cx + tw // 2 + 14, bar_y + 8),
            (cx - tw // 2 - 28, bar_y + 10),
        ]
        bar_s = pygame.Surface((W, H), pygame.SRCALPHA)
        pygame.draw.polygon(bar_s, (*accent[:3], 228), pts)
        surf.blit(bar_s, (0, 0))
        text(surf, cx, cy, txt, px, WHITE, "ExtraBold", anchor="center")


def calendar_backdrop(surf):
    """WWE 2K17 Universe Calendar studio backdrop: deep opaque charcoal with soft overhead
    stadium spotlight bank on top-right and smooth edge vignette."""
    W, H = surf.get_size()
    key = ("cal2k17_bg", W, H)
    bg = _CACHE.get(key)
    if bg is None:
        bg = pygame.Surface((W, H), pygame.SRCALPHA)
        for y in range(H):
            k = y / max(1, H - 1)
            c_v = int(34 - 14 * k)
            pygame.draw.line(bg, (c_v, c_v + 1, c_v + 4, 255), (0, y), (W, y))
        glow = pygame.Surface((W, H), pygame.SRCALPHA)
        # Top-right overhead arena stadium lights (signature WWE 2K17 calendar look)
        for lx in (int(W * 0.65), int(W * 0.70), int(W * 0.75), int(W * 0.84)):
            for i in range(14, 0, -1):
                rr = int(58 * i / 14)
                pygame.draw.ellipse(glow, (235, 240, 250, 5), (lx - rr, int(H * 0.11) - rr // 2, 2 * rr, rr))
        # Subtle radial vignette around outer edges
        for i in range(18):
            a = int(120 * (1.0 - i / 18.0) ** 2)
            pygame.draw.rect(glow, (6, 7, 10, max(1, a // 3)), (i * 8, i * 5, W - i * 16, H - i * 10), 10)
        bg.blit(glow, (0, 0))
        _CACHE[key] = bg
    surf.blit(bg, (0, 0))


def alpha_rect(surf, rect, rgba, border_col=None, border_w: int = 1, radius: int = 0):
    """Blit a translucent rectangle cleanly onto `surf` (properly alpha-blends even on SRCALPHA targets)."""
    r = pygame.Rect(rect)
    if r.w < 1 or r.h < 1:
        return r
    box = pygame.Surface(r.size, pygame.SRCALPHA)
    pygame.draw.rect(box, rgba, box.get_rect(), border_radius=radius)
    if border_col is not None and border_w > 0:
        pygame.draw.rect(box, border_col, box.get_rect(), border_w, border_radius=radius)
    surf.blit(box, r)
    return r


def match_card_tile(
    surf,
    rect,
    slot_label: str,
    format_label: str,
    stip_label: str,
    side1_lines: list[str],
    side2_lines: list[str],
    selected: bool = False,
    hovered: bool = False,
    accent=CRIMSON,
    footer_badge: str = "",
    footer_col=WHITE,
    completed: bool = False,
    top_tag: str = "",
    t: float = 0.0,
):
    """WWE 2K25/2K26 Universe horizontal Match Card tile with crimson/brand selected highlight,
    crisp white outer frame, angled corner tabs, centered format/stipulation, and VS matchup."""
    r = pygame.Rect(rect)
    if selected:
        r = r.move(0, -6)
    body = pygame.Surface(r.size, pygame.SRCALPHA)
    if selected:
        # Rich crimson / brand vertical gradient fill (WWE 2K25 active match card)
        c_hi = tuple(min(255, int(c * 0.96)) for c in accent[:3])
        c_lo = tuple(max(8, int(c * 0.42)) for c in accent[:3])
        for y in range(r.h):
            k = y / max(1, r.h - 1)
            col = tuple(int(a + (b - a) * k) for a, b in zip(c_hi, c_lo))
            pygame.draw.line(body, (*col, 242), (0, y), (r.w, y))
        # Subtle inner inset highlight frame
        pygame.draw.rect(body, (255, 255, 255, 42), (6, 6, r.w - 12, r.h - 12), 1)
    else:
        # Dark matte translucent slate tile
        base_a = 224 if hovered else (172 if completed else 208)
        for y in range(r.h):
            k = y / max(1, r.h - 1)
            c_v = int(34 - 12 * k)
            pygame.draw.line(body, (c_v, c_v + 2, c_v + 6, base_a), (0, y), (r.w, y))
        border_c = (210, 216, 228, 210) if hovered else (82, 86, 100, 175)
        pygame.draw.rect(body, border_c, body.get_rect(), 1)

    surf.blit(body, r)

    # Crisp white outer border + angled white corner tabs on the selected card
    if selected:
        pygame.draw.rect(surf, WHITE, r, 3)
        # Signature 2K25 small corner accent notches
        pygame.draw.polygon(surf, WHITE, [(r.left, r.top + 18), (r.left + 8, r.top + 24), (r.left, r.top + 30)])
        pygame.draw.polygon(surf, WHITE, [(r.right, r.bottom - 30), (r.right - 8, r.bottom - 24), (r.right, r.bottom - 18)])
        pygame.draw.rect(surf, WHITE, (r.centerx + 4, r.bottom - 7, r.w // 2 - 14, 5))

    # Optional small top-left status ribbon (e.g., "TITLE MATCH" / "MODIFIED")
    if top_tag:
        tr = pygame.Rect(r.left, r.top - 18, min(r.w, text_w(top_tag, 10, "ExtraBold") + 16), 18)
        alpha_rect(surf, tr, (18, 20, 26, 236))
        pygame.draw.rect(surf, accent[:3], (tr.left, tr.top, 3, tr.h))
        text(surf, tr.left + 8, tr.centery, top_tag, 10, INK, "ExtraBold", anchor="midleft", shadow=False)

    # Top-right slot index ("MATCH 1", "MAIN EVENT")
    text(surf, r.right - 10, r.top + 8, slot_label, 10, (240, 224, 224) if selected else MUTED,
         "SemiBold", anchor="topright", shadow=False)

    # Centered Match Format ("ONE ON ONE" / "TWO ON TWO") & Stipulation ("NORMAL" / "STEEL CAGE")
    text(surf, r.centerx, r.top + 22, format_label, 15, WHITE, "ExtraBold", anchor="midtop", shadow=False)
    text(surf, r.centerx, r.top + 41, stip_label, 12, (248, 236, 236) if selected else INK,
         "SemiBold", anchor="midtop", shadow=False)

    # Thin crimson/white horizontal accent rule below header
    rule_col = WHITE if selected else accent[:3]
    pygame.draw.line(surf, rule_col, (r.left + 12, r.top + 60), (r.right - 12, r.top + 60), 2)

    # Centered matchup block: Side 1 / — VS. — / Side 2
    mid_y = r.top + int((r.h - 60) * 0.44) + 56
    max_tw = r.w - 22

    def _fit_line(s: str, base_px: int) -> int:
        px = base_px
        while px > 10 and text_w(s, px, "ExtraBold") > max_tw:
            px -= 1
        return px

    if side2_lines:
        # Draw — VS. — centered
        vs_r = text(surf, r.centerx, mid_y, "VS.", 11, (250, 230, 230) if selected else MUTED,
                    "ExtraBold", anchor="center", shadow=False)
        pygame.draw.line(surf, (230, 210, 210) if selected else (102, 108, 124),
                         (vs_r.left - 24, mid_y), (vs_r.left - 6, mid_y), 1)
        pygame.draw.line(surf, (230, 210, 210) if selected else (102, 108, 124),
                         (vs_r.right + 6, mid_y), (vs_r.right + 24, mid_y), 1)
        # Side 1 above VS
        step1 = 17 if len(side1_lines) > 1 else 0
        y1_start = mid_y - 16 - step1 * (len(side1_lines) - 1)
        for i, ln in enumerate(side1_lines[:2]):
            px = _fit_line(ln, 14 if len(side1_lines) == 1 else 13)
            text(surf, r.centerx, y1_start + i * 16, ln, px, WHITE, "ExtraBold", anchor="center", shadow=False)
        # Side 2 below VS
        y2_start = mid_y + 16
        for i, ln in enumerate(side2_lines[:2]):
            px = _fit_line(ln, 14 if len(side2_lines) == 1 else 13)
            text(surf, r.centerx, y2_start + i * 16, ln, px, WHITE, "ExtraBold", anchor="center", shadow=False)
    else:
        for i, ln in enumerate(side1_lines[:3]):
            px = _fit_line(ln, 15 if i == 0 else 12)
            text(surf, r.centerx, mid_y - 14 + i * 20, ln, px, WHITE if i == 0 else INK,
                 "ExtraBold", anchor="center", shadow=False)

    # Bottom status badge ("RIVALRY ACTION" / "WORLD TITLE" / "4.50 ★ DONE")
    if footer_badge:
        text(surf, r.centerx, r.bottom - 14, footer_badge, 11, WHITE if selected else footer_col,
             "ExtraBold", anchor="center", shadow=False)
    return r


def controller_footer(surf, items):
    """WWE 2K25/2K26 sleek dark footer bar with circular colored gamepad buttons (A/B/X/Y/LB/RB/START)
    and crisp uppercase labels."""
    W, H = surf.get_size()
    u = scale(surf)
    bh = int(40 * u)
    y0 = H - bh
    pygame.draw.rect(surf, (8, 9, 13, 255), (0, y0, W, bh))
    pygame.draw.rect(surf, (48, 52, 64), (0, y0, W, 1))
    btn_cols = {
        "A": (52, 186, 86),
        "B": (214, 46, 56),
        "X": (48, 132, 232),
        "Y": (236, 184, 38),
    }
    cy = y0 + bh // 2
    x = int(32 * u)
    gap = int(20 * u)
    t_px = int(13 * u)
    for key, label in items:
        k_up = str(key).upper()
        if k_up in btn_cols:
            rad = int(10 * u)
            pygame.draw.circle(surf, (18, 20, 26), (x + rad, cy), rad)
            pygame.draw.circle(surf, btn_cols[k_up], (x + rad, cy), rad, 2)
            text(surf, x + rad, cy, k_up, int(11 * u), btn_cols[k_up], "ExtraBold", anchor="center", shadow=False)
            x += rad * 2 + int(7 * u)
        elif k_up:
            kw = text_w(k_up, int(10 * u), "ExtraBold") + int(12 * u)
            kh = int(18 * u)
            kr = pygame.Rect(x, cy - kh // 2, kw, kh)
            pygame.draw.rect(surf, (26, 28, 36), kr, border_radius=4)
            pygame.draw.rect(surf, (176, 182, 196), kr, 1, border_radius=4)
            text(surf, kr.centerx, kr.centery, k_up, int(10 * u), WHITE, "ExtraBold", anchor="center", shadow=False)
            x += kw + int(7 * u)
        tr = text(surf, x, cy, str(label).upper(), t_px, INK, "SemiBold", anchor="midleft", shadow=False)
        x = tr.right + gap
    return bh


def header(surf, title, subtitle="", accent=(RED, GOLD), title_x=None):
    """Full-width dark broadcast header band: crisp title, crimson/gold trim line, subtitle on right.
    title_x: where the title starts, for screens with a back button in the band (in 1280-wide px)."""
    W = surf.get_width()
    u = scale(surf)
    hh = int(56 * u)
    pygame.draw.rect(surf, BAND, (0, 0, W, hh))
    pygame.draw.rect(surf, accent[0], (0, hh - max(2, int(2 * u)), W, max(2, int(2 * u))))
    pygame.draw.rect(surf, (46, 50, 62), (0, hh, W, 1))
    # Subtle left brand accent tab
    pygame.draw.rect(surf, accent[0], (0, 0, int(6 * u), hh))
    tx = int((26 if title_x is None else title_x) * u)
    text(surf, tx, hh // 2, str(title).upper(), int(28 * u), WHITE, "ExtraBold", anchor="midleft")
    if subtitle:
        text(surf, W - int(26 * u), hh // 2, str(subtitle).upper(), int(15 * u), GOLD, "SemiBold", anchor="midright")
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


HINT_RECTS: list = []     # the last hint bar's item rects (WRC11.2: the results screen makes them buttons)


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
    HINT_RECTS.clear()
    for (key, label), w in zip(items, widths):
        HINT_RECTS.append(pygame.Rect(x - int(8 * u), y0 + int(4 * u), w + int(16 * u), bh - int(8 * u)))
        xx = x
        if key:
            xx += keycap(surf, x, cy, key, k_px) + int(7 * u)
        text(surf, xx, cy, str(label).upper(), t_px, INK, "SemiBold", anchor="midleft", shadow=False)
        x += w + gap
    return bh


def card(surf, rect, selected=False, t=0.0, alpha=226, radius=8, accent=CARD_EDGE, sel_col=CRIMSON):
    """A 2K broadcast menu card: dark charcoal matte surface, crimson/gold lifted highlight + crisp white edge when selected."""
    r = pygame.Rect(rect)
    if selected:
        r = r.move(0, -4)
        body = pygame.Surface(r.size, pygame.SRCALPHA)
        c_hi = tuple(min(255, int(c * 0.85)) for c in sel_col[:3])
        c_lo = tuple(max(12, int(c * 0.34)) for c in sel_col[:3])
        for y in range(r.h):
            k = y / max(1, r.h - 1)
            col = tuple(int(a + (b - a) * k) for a, b in zip(c_hi, c_lo))
            pygame.draw.line(body, (*col, min(246, alpha + 16)), (0, y), (r.w, y))
        sh = pygame.Surface(r.size, pygame.SRCALPHA)
        pygame.draw.rect(sh, (0, 0, 0, 120), sh.get_rect(), border_radius=radius)
        surf.blit(sh, r.move(3, 6))
        surf.blit(body, r)
        pulse = 0.5 + 0.5 * math.sin(t * 5.0)
        ec = tuple(min(255, int(225 + 30 * pulse)) for _ in range(3))
        pygame.draw.rect(surf, ec, r, 2, border_radius=radius)
        pygame.draw.rect(surf, sel_col, (r.left + 2, r.top, r.w - 4, 3))
    else:
        panel(surf, r, alpha=alpha, radius=radius, edge=accent, top_rule=None)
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
    elif kind == "career":                         # Superstar Career trophy & rising star icon
        pts = []
        for k in range(10):
            ang = math.radians(-90.0 + k * 36.0)
            rad = s * (0.42 if k % 2 == 0 else 0.19)
            pts.append((cx + int(math.cos(ang) * rad), cy - int(s * 0.06) + int(math.sin(ang) * rad)))
        pygame.draw.polygon(surf, GOLD, pts, 0)
        pygame.draw.polygon(surf, col, pts, max(2, lw - 1))
        base_r = pygame.Rect(cx - int(s * 0.28), cy + int(s * 0.30), int(s * 0.56), max(4, int(s * 0.10)))
        pygame.draw.rect(surf, col, base_r, border_radius=2)
    elif kind == "roster":                         # WRC13.2: three figures, the front one with a pencil
        for k, (dx, sc) in enumerate(((-0.26, 0.8), (0.26, 0.8), (0.0, 1.0))):
            hx, r_h = cx + int(s * dx), int(s * 0.11 * sc)
            hy = cy - int(s * 0.16 * sc) + (0 if k == 2 else int(s * 0.04))
            c = col if k == 2 else tuple(int(v * 0.7) for v in col[:3])
            pygame.draw.circle(surf, c, (hx, hy), r_h, lw)
            body = pygame.Rect(0, 0, int(s * 0.36 * sc), int(s * 0.30 * sc))
            body.midtop = (hx, hy + r_h + 3)
            pygame.draw.arc(surf, c, body.inflate(0, body.h), 0.0, math.pi, lw)
        px, py = cx + int(s * 0.30), cy + int(s * 0.10)
        pygame.draw.line(surf, GOLD, (px - int(s * 0.12), py + int(s * 0.18)), (px + int(s * 0.10), py - int(s * 0.04)), lw + 2)
        pygame.draw.circle(surf, GOLD, (px - int(s * 0.12), py + int(s * 0.18)), max(2, lw - 1))
    elif kind == "settings":                       # WRC10.4: a gear and three slider lines
        teeth = 8
        ro, ri = s * 0.34, s * 0.25
        pts = []
        for k in range(teeth * 2):
            ang = math.pi * k / teeth
            for da, rad in ((-0.17, ro if k % 2 == 0 else ri), (0.17, ro if k % 2 == 0 else ri)):
                pts.append((cx - int(s * 0.12) + math.cos(ang + da * (math.pi / teeth)) * rad,
                            cy + math.sin(ang + da * (math.pi / teeth)) * rad))
        pygame.draw.polygon(surf, col, pts, lw)
        pygame.draw.circle(surf, GOLD, (cx - int(s * 0.12), cy), int(s * 0.10), lw)
        for k, f in enumerate((0.3, 0.7, 0.5)):
            y = cy - int(s * 0.22) + k * int(s * 0.22)
            x0, x1 = cx + int(s * 0.30), cx + int(s * 0.62)
            pygame.draw.line(surf, col, (x0, y), (x1, y), max(1, lw - 1))
            pygame.draw.circle(surf, GOLD, (int(x0 + (x1 - x0) * f), y), max(3, int(s * 0.05)))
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
