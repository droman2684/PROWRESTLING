"""Shared menu UI kit — modern "2K broadcast" presentation layer.

Building blocks every menu screen uses so they look and behave the same:

  - `INPUT`: tracks the last input device (keyboard / mouse / gamepad) so prompts show the right glyphs.
  - `draw_prompt_bar`: bottom bar of button prompts ("(A) SELECT  (B) BACK") that follows `INPUT.device`.
  - `TabBar`: top tab strip (LB / RB, Q / E or click).
  - `Carousel`: horizontal row of large tiles with smooth scrolling, hover and click.
  - `VerticalList`: left-hand menu list for list + preview layouts.
  - `draw_page_header`: italic page title with breadcrumbs ("UNIVERSE > CALENDAR > NITRO").
  - `Transition`: short fade-in when a screen opens (disabled by Reduced Motion).

Visual language (modern sports-entertainment broadcast package):
  - near-black charcoal backdrops with a diagonal accent light wash and fine stripe texture,
  - hard-edged angled (parallelogram) shapes instead of rounded pills,
  - heavy condensed italic display type, wide-tracked small caps labels,
  - focus = solid white angled bar with dark text and an accent edge,
  - circular face-button glyphs, keycaps for keyboard.

All coordinates are on the fixed 1280x720 logical canvas.
"""

from __future__ import annotations

import math
from typing import Any

import pygame

WINDOW_W, WINDOW_H = 1280, 720
MARGIN_X = 40

THEME: dict[str, tuple[int, int, int]] = {
    "bg": (10, 10, 14),
    "header": (6, 6, 9),
    "panel": (19, 20, 27),
    "panel_hi": (38, 40, 52),
    "border": (56, 58, 72),
    "text": (244, 244, 248),
    "dim": (158, 160, 174),
    "faint": (104, 106, 120),
    "gold": (255, 200, 46),
    "live": (60, 226, 138),
    "danger": (236, 40, 58),
    "accent": (226, 24, 46),
    "select": (246, 246, 250),
    "select_text": (12, 12, 16),
}

# Font stacks (first installed face wins). Bahnschrift / Franklin Gothic ship with Windows 10+ / Office.
BODY_FACE = "bahnschrift,segoeui,arial"
DISPLAY_FACE = "franklingothicheavy,impact,arialblack"
SKEW = 12  # default horizontal slant (px) for angled shapes

_FONT_CACHE: dict[tuple[str, int, bool, bool], pygame.font.Font] = {}


def font(size: int, bold: bool = True, name: str = BODY_FACE, italic: bool = False) -> pygame.font.Font:
    if name == "segoeui":  # legacy callers: upgrade to the modern body face
        name = BODY_FACE
    key = (name, size, bold, italic)
    f = _FONT_CACHE.get(key)
    if f is None:
        f = pygame.font.SysFont(name, size, bold=bold, italic=italic)
        _FONT_CACHE[key] = f
    return f


def display_font(size: int) -> pygame.font.Font:
    """Heavy condensed italic headline face."""
    return font(size, bold=False, name=DISPLAY_FACE, italic=True)


def label_font(size: int) -> pygame.font.Font:
    return font(size, bold=True, name=BODY_FACE)


def render_fit(fnt: pygame.font.Font, text: str, color, max_w: int) -> pygame.Surface:
    surf = fnt.render(text, True, color)
    if surf.get_width() > max_w > 0:
        nh = max(8, int(round(surf.get_height() * (max_w / float(surf.get_width())))))
        surf = pygame.transform.smoothscale(surf, (max_w, nh))
    return surf


def render_spaced(fnt: pygame.font.Font, text: str, color, spacing: int = 2) -> pygame.Surface:
    """Wide-tracked caps label (broadcast lower-third style)."""
    glyphs = [fnt.render(ch, True, color) for ch in text]
    if not glyphs:
        return pygame.Surface((1, 1), pygame.SRCALPHA)
    w = sum(g.get_width() for g in glyphs) + spacing * (len(glyphs) - 1)
    out = pygame.Surface((max(1, w), fnt.get_height()), pygame.SRCALPHA)
    x = 0
    for g in glyphs:
        out.blit(g, (x, 0))
        x += g.get_width() + spacing
    return out


def wrap_text(fnt: pygame.font.Font, text: str, max_w: int, max_lines: int = 3) -> list[str]:
    lines: list[str] = []
    cur = ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if fnt.size(trial)[0] <= max_w:
            cur = trial
            continue
        if cur:
            lines.append(cur)
        cur = word
        if len(lines) >= max_lines:
            return lines
    if cur and len(lines) < max_lines:
        lines.append(cur)
    return lines


def lerp_col(a, b, t: float) -> tuple[int, int, int]:
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))  # type: ignore[return-value]


# =============================================================================
#  Angled-shape primitives
# =============================================================================

_SLANT_CACHE: dict[tuple, pygame.Surface] = {}


def slant_points(rect: pygame.Rect, skew: int = SKEW) -> list[tuple[int, int]]:
    """Parallelogram leaning right (top edge shifted right by `skew`)."""
    r = pygame.Rect(rect)
    return [(r.x + skew, r.y), (r.right, r.y), (r.right - skew, r.bottom - 1), (r.x, r.bottom - 1)]


def draw_slant(surf: pygame.Surface, rect: pygame.Rect, color, skew: int = SKEW, alpha: int | None = None, width: int = 0) -> None:
    r = pygame.Rect(rect)
    if alpha is None or alpha >= 255:
        pygame.draw.polygon(surf, color, slant_points(r, skew), width)
        return
    key = (r.w, r.h, tuple(color[:3]), alpha, skew, width)
    tmp = _SLANT_CACHE.get(key)
    if tmp is None:
        tmp = pygame.Surface((r.w + 2, r.h + 2), pygame.SRCALPHA)
        pygame.draw.polygon(tmp, (*color[:3], alpha), slant_points(pygame.Rect(0, 0, r.w, r.h), skew), width)
        if len(_SLANT_CACHE) > 384:
            _SLANT_CACHE.clear()
        _SLANT_CACHE[key] = tmp
    surf.blit(tmp, r.topleft)


_GRAD_CACHE: dict[tuple, pygame.Surface] = {}


def _grad_surface(kind: str, c0, c1, a0: int, a1: int, size: tuple[int, int]) -> pygame.Surface:
    key = (kind, tuple(c0[:3]), tuple(c1[:3]), int(a0), int(a1), size)
    s = _GRAD_CACHE.get(key)
    if s is None:
        n = size[0] if kind == "h" else size[1]
        strip = pygame.Surface((n, 1) if kind == "h" else (1, n), pygame.SRCALPHA)
        for i in range(n):
            t = i / max(1, n - 1)
            strip.set_at((i, 0) if kind == "h" else (0, i), (*lerp_col(c0, c1, t), int(a0 + (a1 - a0) * t)))
        s = pygame.transform.scale(strip, size)
        if len(_GRAD_CACHE) > 384:
            _GRAD_CACHE.clear()
        _GRAD_CACHE[key] = s
    return s


def draw_hgrad(surf: pygame.Surface, rect: pygame.Rect, c0, c1, a0: int = 255, a1: int = 255) -> None:
    """Horizontal colour/alpha gradient fill (cached per size/colours)."""
    r = pygame.Rect(rect)
    if r.w > 0 and r.h > 0:
        surf.blit(_grad_surface("h", c0, c1, a0, a1, r.size), r.topleft)


def draw_vgrad(surf: pygame.Surface, rect: pygame.Rect, c0, c1, a0: int = 255, a1: int = 255) -> None:
    """Vertical colour/alpha gradient fill (cached per size/colours)."""
    r = pygame.Rect(rect)
    if r.w > 0 and r.h > 0:
        surf.blit(_grad_surface("v", c0, c1, a0, a1, r.size), r.topleft)


def draw_select_bar(surf: pygame.Surface, rect: pygame.Rect, accent, t: float = 0.0, skew: int = SKEW, reduced: bool = False) -> None:
    """Focused-row highlight: solid white angled bar with an accent wedge and a slow light sheen."""
    r = pygame.Rect(rect)
    draw_slant(surf, r.move(4, 4), (0, 0, 0), skew, alpha=110)
    draw_slant(surf, r, THEME["select"], skew)
    wedge = pygame.Rect(r.x, r.y, 10 + skew, r.h)
    draw_slant(surf, wedge, accent, skew)
    if not reduced and r.w > 40:
        phase = (t * 0.55) % 1.6
        if phase < 1.0:
            sx = r.x + int((r.w + 60) * phase) - 30
            sheen = pygame.Surface((r.w, r.h), pygame.SRCALPHA)
            pygame.draw.polygon(sheen, (255, 255, 255, 0), [(0, 0), (1, 0), (1, 1), (0, 1)])
            for k, a in ((0, 70), (6, 40), (12, 18)):
                pts = [(sx - r.x + k + 14, 0), (sx - r.x + k + 22, 0), (sx - r.x + k + 8, r.h), (sx - r.x + k, r.h)]
                pygame.draw.polygon(sheen, (accent[0], accent[1], accent[2], a // 2), pts)
            mask = pygame.Surface((r.w, r.h), pygame.SRCALPHA)
            pygame.draw.polygon(mask, (255, 255, 255, 255), slant_points(pygame.Rect(0, 0, r.w, r.h), skew))
            sheen.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
            surf.blit(sheen, r.topleft)


# =============================================================================
#  Backdrop
# =============================================================================

_BACKDROP_CACHE: dict[tuple[int, int, int], pygame.Surface] = {}
_BEAM: pygame.Surface | None = None


def _build_backdrop(accent) -> pygame.Surface:
    W, H = WINDOW_W, WINDOW_H
    base = pygame.Surface((W, H))
    draw_vgrad(base, base.get_rect(), (20, 20, 27), (5, 5, 8))
    # Diagonal accent light wash from the upper-left
    wash = pygame.Surface((W, H), pygame.SRCALPHA)
    for i in range(14):
        a = int(34 * (1.0 - i / 14.0))
        x0 = -200 + i * 36
        pygame.draw.polygon(wash, (*accent, a), [(x0, 0), (x0 + 420, 0), (x0 + 120, H), (x0 - 300, H)])
    base.blit(wash, (0, 0))
    # Big angled slabs (broadcast set-dressing)
    slabs = pygame.Surface((W, H), pygame.SRCALPHA)
    pygame.draw.polygon(slabs, (255, 255, 255, 7), [(W - 520, 0), (W - 300, 0), (W - 620, H), (W - 840, H)])
    pygame.draw.polygon(slabs, (*accent, 18), [(W - 260, 0), (W - 228, 0), (W - 548, H), (W - 580, H)])
    pygame.draw.polygon(slabs, (255, 255, 255, 5), [(W - 200, 0), (W, 0), (W, H), (W - 520, H)])
    base.blit(slabs, (0, 0))
    # Fine diagonal stripe texture
    tex = pygame.Surface((W, H), pygame.SRCALPHA)
    for x in range(-H, W, 6):
        pygame.draw.line(tex, (255, 255, 255, 6), (x, H), (x + H, 0), 1)
    base.blit(tex, (0, 0))
    # Vignette
    vig = pygame.Surface((W, H), pygame.SRCALPHA)
    for i in range(40):
        a = int(150 * (i / 40.0) ** 2.2)
        pygame.draw.rect(vig, (0, 0, 0, max(0, a - (a * i // 60))), (i * 6 - 240, i * 4 - 160, W - (i * 12) + 480, H - (i * 8) + 320), 7)
    base.blit(vig, (0, 0))
    bottom = pygame.Surface((W, 220), pygame.SRCALPHA)
    draw_vgrad(bottom, bottom.get_rect(), (0, 0, 0), (0, 0, 0), 0, 170)
    base.blit(bottom, (0, H - 220))
    return base


def draw_backdrop(surf: pygame.Surface, accent=None, t: float = 0.0, reduced: bool = False) -> None:
    """Full-screen modern menu backdrop (cached per accent colour) with a slow drifting light beam."""
    acc = tuple(accent[:3]) if accent is not None else THEME["accent"]
    bg = _BACKDROP_CACHE.get(acc)  # type: ignore[arg-type]
    if bg is None:
        if len(_BACKDROP_CACHE) > 16:
            _BACKDROP_CACHE.clear()
        bg = _build_backdrop(acc)
        _BACKDROP_CACHE[acc] = bg  # type: ignore[index]
    surf.blit(bg, (0, 0))
    if not reduced:
        global _BEAM
        if _BEAM is None:
            _BEAM = pygame.Surface((420, WINDOW_H), pygame.SRCALPHA)
            pygame.draw.polygon(_BEAM, (255, 255, 255, 9), [(300, 0), (420, 0), (120, WINDOW_H), (0, WINDOW_H)])
        bx = int((t * 60.0) % (WINDOW_W + 600)) - 300
        surf.blit(_BEAM, (bx - 300, 0))


# =============================================================================
#  Input device tracking + prompt bar
# =============================================================================

class InputTracker:
    """Remembers which device the player used last so on-screen prompts match it."""

    def __init__(self) -> None:
        self.device: str = "keyboard"

    def note_event(self, event: pygame.event.Event) -> None:
        t = event.type
        if t == pygame.KEYDOWN:
            self.device = "keyboard"
        elif t in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEWHEEL):
            self.device = "mouse"
        elif t == pygame.MOUSEMOTION:
            rel = getattr(event, "rel", (0, 0))
            if abs(rel[0]) + abs(rel[1]) >= 3:
                self.device = "mouse"
        elif t in (pygame.JOYBUTTONDOWN, pygame.JOYHATMOTION):
            self.device = "pad"
        elif t == pygame.JOYAXISMOTION and abs(float(getattr(event, "value", 0.0))) > 0.6:
            self.device = "pad"


INPUT = InputTracker()

# action -> glyph per device
GLYPHS: dict[str, dict[str, str]] = {
    "confirm": {"keyboard": "ENTER", "mouse": "CLICK", "pad": "A"},
    "back": {"keyboard": "ESC", "mouse": "RIGHT-CLICK", "pad": "B"},
    "tabs": {"keyboard": "Q / E", "mouse": "CLICK TAB", "pad": "LB / RB"},
    "move": {"keyboard": "ARROWS", "mouse": "HOVER", "pad": "D-PAD"},
    "alt": {"keyboard": "X", "mouse": "X", "pad": "X"},
    "extra": {"keyboard": "Y", "mouse": "Y", "pad": "Y"},
    "start": {"keyboard": "SPACE", "mouse": "SPACE", "pad": "START"},
    "scroll": {"keyboard": "UP / DOWN", "mouse": "WHEEL", "pad": "D-PAD"},
}
_PAD_GLYPH_COLOURS = {"A": (96, 214, 96), "B": (236, 72, 64), "X": (72, 144, 248), "Y": (246, 200, 52)}


def glyph_for(action: str, device: str | None = None) -> str:
    dev = device or INPUT.device
    g = GLYPHS.get(action)
    if g is None:
        return action.upper()
    return g.get(dev, g["keyboard"])


def draw_button_glyph(surf: pygame.Surface, x: int, cy: int, glyph: str, device: str | None = None) -> pygame.Rect:
    """Draw a controller face button (dark disc + coloured letter) or a keycap. Returns its rect."""
    dev = device or INPUT.device
    if dev == "pad" and glyph in _PAD_GLYPH_COLOURS:
        col = _PAD_GLYPH_COLOURS[glyph]
        r = pygame.Rect(x, cy - 12, 24, 24)
        pygame.draw.circle(surf, (16, 16, 20), r.center, 12)
        pygame.draw.circle(surf, col, r.center, 12, 2)
        gt = font(13).render(glyph, True, col)
        surf.blit(gt, gt.get_rect(center=(r.centerx, r.centery)))
        return r
    gt = font(11).render(glyph, True, (16, 16, 20))
    w = max(24, gt.get_width() + 14)
    r = pygame.Rect(x, cy - 11, w, 22)
    pygame.draw.rect(surf, (120, 122, 134), r.move(0, 2), border_radius=3)
    pygame.draw.rect(surf, (236, 236, 242), r, border_radius=3)
    surf.blit(gt, gt.get_rect(center=r.center))
    return r


def draw_prompt_bar(
    surf: pygame.Surface,
    prompts: list[tuple[str, str]],
    device: str | None = None,
    y: int | None = None,
    right_text: str = "",
) -> list[tuple[pygame.Rect, str]]:
    """Bottom prompt bar (right-aligned button prompts, hotkey hint on the left).
    `prompts` are (action, label) pairs. Returns clickable (rect, action) pairs in prompt order."""
    y = WINDOW_H - 38 if y is None else y
    band = pygame.Surface((WINDOW_W, WINDOW_H - y + 10), pygame.SRCALPHA)
    draw_vgrad(band, band.get_rect(), (0, 0, 0), (0, 0, 0), 120, 235)
    surf.blit(band, (0, y - 10))
    draw_hgrad(surf, pygame.Rect(0, y - 10, WINDOW_W, 1), THEME["accent"], (60, 60, 70), 220, 40)
    dev = device or INPUT.device
    lf = font(13)
    cy = y + 15
    # measure right-to-left
    items = []
    for action, label in prompts:
        glyph = glyph_for(action, dev) if action in GLYPHS else action
        lt = lf.render(label.upper(), True, THEME["text"])
        if dev == "pad" and glyph in _PAD_GLYPH_COLOURS:
            gw = 24
        else:
            gw = max(24, font(11).size(glyph)[0] + 14)
        items.append((action, glyph, lt, gw))
    total = sum(gw + 8 + lt.get_width() for _, _, lt, gw in items) + 28 * max(0, len(items) - 1)
    x = WINDOW_W - MARGIN_X - total
    hits: list[tuple[pygame.Rect, str]] = []
    for action, glyph, lt, gw in items:
        gr = draw_button_glyph(surf, x, cy, glyph, dev)
        surf.blit(lt, (gr.right + 8, cy - lt.get_height() // 2))
        full = pygame.Rect(gr.x, y, gr.w + 8 + lt.get_width(), 30)
        hits.append((full, action))
        x = full.right + 28
    if right_text:
        max_w = max(80, (WINDOW_W - MARGIN_X - total) - MARGIN_X - 30)
        rt = render_fit(font(11, bold=False), right_text, THEME["faint"], max_w)
        surf.blit(rt, (MARGIN_X, cy - rt.get_height() // 2))
    return hits


# =============================================================================
#  Page header + breadcrumbs
# =============================================================================

def draw_page_header(surf: pygame.Surface, title: str, crumbs: list[str], accent, chips: list[tuple[str, Any]] | None = None) -> None:
    band = pygame.Surface((WINDOW_W, 80), pygame.SRCALPHA)
    draw_vgrad(band, band.get_rect(), (0, 0, 0), (0, 0, 0), 215, 120)
    surf.blit(band, (0, 0))
    draw_hgrad(surf, pygame.Rect(0, 78, WINDOW_W, 2), accent, (40, 40, 48), 255, 0)
    # accent slab marker
    draw_slant(surf, pygame.Rect(MARGIN_X - 14, 30, 16, 38), accent, 8)
    if crumbs:
        ct = render_spaced(font(11), "  /  ".join(c.upper() for c in crumbs), THEME["dim"], 2)
        surf.blit(ct, (MARGIN_X + 10, 12))
    tt = render_fit(display_font(40), title.upper(), THEME["text"], 760)
    surf.blit(tt, (MARGIN_X + 8, 72 - tt.get_height() + 4))
    x = WINDOW_W - MARGIN_X
    for txt, col in (chips or []):
        t = font(11).render(str(txt).upper(), True, col)
        r = pygame.Rect(x - t.get_width() - 30, 32, t.get_width() + 30, 26)
        draw_slant(surf, r, (14, 14, 18), 8, alpha=220)
        draw_slant(surf, r, col, 8, width=1)
        surf.blit(t, t.get_rect(center=r.center))
        x = r.x - 8


# =============================================================================
#  Tab bar
# =============================================================================

class TabBar:
    """Horizontal tab strip. Switch with Q/E, LB/RB or a click."""

    def __init__(self, tabs: list[tuple[str, str]], y: int = 92, height: int = 40) -> None:
        self.tabs = list(tabs)
        self.index = 0
        self.y = y
        self.height = height
        self._rects: list[pygame.Rect] = []
        self._layout()

    def _layout(self) -> None:
        f = font(17)
        x = MARGIN_X + 34
        self._rects = []
        for _, label in self.tabs:
            w = f.size(label.upper())[0] + 44
            self._rects.append(pygame.Rect(x, self.y, w, self.height))
            x += w + 4

    @property
    def current(self) -> str:
        return self.tabs[self.index][0]

    def select(self, tab_id: str) -> bool:
        for i, (tid, _) in enumerate(self.tabs):
            if tid == tab_id:
                self.index = i
                return True
        return False

    def step(self, delta: int) -> None:
        self.index = (self.index + delta) % len(self.tabs)

    def hit(self, pos: tuple[int, int]) -> int | None:
        for i, r in enumerate(self._rects):
            if r.collidepoint(pos):
                return i
        return None

    def rect(self, i: int) -> pygame.Rect:
        return self._rects[i]

    def draw(self, surf: pygame.Surface, accent, hover_pos: tuple[int, int] = (-1, -1)) -> None:
        f = font(17)
        dev = INPUT.device
        if self._rects:
            strip = pygame.Rect(self._rects[0].x - 8, self.y + 2, self._rects[-1].right - self._rects[0].x + 16, self.height - 4)
            draw_slant(surf, strip, (0, 0, 0), 10, alpha=150)
        for i, ((_, label), r) in enumerate(zip(self.tabs, self._rects)):
            on = i == self.index
            hov = r.collidepoint(hover_pos)
            if on:
                draw_slant(surf, r, THEME["select"], 10)
                pygame.draw.polygon(surf, accent, slant_points(pygame.Rect(r.x + 6, r.bottom - 4, r.w - 12, 4), 1))
            elif hov:
                draw_slant(surf, r, (255, 255, 255), 10, alpha=28)
            col = THEME["select_text"] if on else (THEME["text"] if hov else THEME["dim"])
            t = f.render(label.upper(), True, col)
            surf.blit(t, t.get_rect(center=(r.centerx, r.centery - 1)))
        if dev != "mouse" and self._rects:
            lg = "LB" if dev == "pad" else "Q"
            rg = "RB" if dev == "pad" else "E"
            for g, x, right in ((lg, self._rects[0].x - 10, True), (rg, self._rects[-1].right + 10, False)):
                gt = font(11).render(g, True, (16, 16, 20))
                gr = pygame.Rect(0, 0, gt.get_width() + 14, 20)
                if right:
                    gr.right = x
                else:
                    gr.x = x
                gr.centery = self.y + self.height // 2
                pygame.draw.rect(surf, (210, 212, 222), gr, border_radius=3)
                surf.blit(gt, gt.get_rect(center=gr.center))


# =============================================================================
#  Carousel of large tiles
# =============================================================================

_CARD_BODY_CACHE: dict[tuple, pygame.Surface] = {}


class Carousel:
    """Horizontal row of large tiles. Card dicts need 'id' and 'title'; optional keys:
    'subtitle', 'status', 'live' (bool), 'accent' (rgb), 'art' (Surface), 'badge', 'disabled' (bool).
    """

    def __init__(self, y: int = 156, card_w: int = 228, card_h: int = 300, gap: int = 18) -> None:
        self.cards: list[dict[str, Any]] = []
        self.focus = 0
        self.y = y
        self.card_w = card_w
        self.card_h = card_h
        self.gap = gap
        self.scroll = 0.0  # pixels, animated toward target
        self.view_w = WINDOW_W - 2 * MARGIN_X
        self._focus_anim = 1.0
        self._last_focus = -1

    def set_cards(self, cards: list[dict[str, Any]], keep_id: str | None = None) -> None:
        self.cards = list(cards)
        if keep_id is not None:
            for i, c in enumerate(self.cards):
                if c["id"] == keep_id:
                    self.focus = i
                    break
        self.focus = max(0, min(len(self.cards) - 1, self.focus)) if self.cards else 0
        self.scroll = self._target_scroll()

    def current(self) -> dict[str, Any] | None:
        return self.cards[self.focus] if self.cards else None

    def move(self, delta: int) -> bool:
        if not self.cards:
            return False
        nf = max(0, min(len(self.cards) - 1, self.focus + delta))
        changed = nf != self.focus
        self.focus = nf
        return changed

    def _target_scroll(self) -> float:
        step = self.card_w + self.gap
        total = len(self.cards) * step - self.gap
        if total <= self.view_w:
            return 0.0
        want = self.focus * step - (self.view_w - self.card_w) / 2
        return max(0.0, min(float(total - self.view_w), want))

    def update(self, dt: float, reduced_motion: bool = False) -> None:
        tgt = self._target_scroll()
        if self._last_focus != self.focus:
            self._last_focus = self.focus
            self._focus_anim = 0.0
        self._focus_anim = min(1.0, self._focus_anim + dt * 6.0)
        if reduced_motion:
            self.scroll = tgt
            self._focus_anim = 1.0
        else:
            self.scroll += (tgt - self.scroll) * min(1.0, dt * 14.0)

    def card_rect(self, i: int) -> pygame.Rect:
        total = len(self.cards) * (self.card_w + self.gap) - self.gap
        base = MARGIN_X + max(0, (self.view_w - total) // 2)  # centre short rows
        x = base + i * (self.card_w + self.gap) - int(round(self.scroll))
        return pygame.Rect(x, self.y, self.card_w, self.card_h)

    def index_of(self, card_id: str) -> int:
        for i, c in enumerate(self.cards):
            if c["id"] == card_id:
                return i
        return -1

    def hit(self, pos: tuple[int, int]) -> int | None:
        for i in range(len(self.cards)):
            r = self.card_rect(i)
            if r.collidepoint(pos) and r.right > 0 and r.x < WINDOW_W:
                return i
        return None

    def draw(self, surf: pygame.Surface, anim_time: float = 0.0, reduced_motion: bool = False) -> None:
        clip = surf.get_clip()
        surf.set_clip(pygame.Rect(0, self.y - 24, WINDOW_W, self.card_h + 48))
        order = [i for i in range(len(self.cards)) if i != self.focus] + ([self.focus] if self.cards else [])
        for i in order:
            card = self.cards[i]
            r = self.card_rect(i)
            if r.right < -20 or r.x > WINDOW_W + 20:
                continue
            self._draw_card(surf, card, r, i == self.focus, anim_time, reduced_motion)
        surf.set_clip(clip)
        # edge arrows when more cards are off-screen
        if self.cards:
            if self.card_rect(0).x < MARGIN_X - 4:
                self._arrow(surf, 16, -1)
            if self.card_rect(len(self.cards) - 1).right > WINDOW_W - MARGIN_X + 4:
                self._arrow(surf, WINDOW_W - 16, 1)

    def _arrow(self, surf: pygame.Surface, x: int, d: int) -> None:
        cy = self.y + self.card_h // 2
        pygame.draw.polygon(surf, (0, 0, 0), [(x - 12 * d, cy - 22), (x + 6 * d, cy), (x - 12 * d, cy + 22)])
        pts = [(x - 8 * d, cy - 16), (x + 4 * d, cy), (x - 8 * d, cy + 16)]
        pygame.draw.polygon(surf, THEME["text"], pts)

    def _draw_card(self, surf: pygame.Surface, card: dict[str, Any], r: pygame.Rect, sel: bool, t: float, reduced: bool) -> None:
        acc = card.get("accent", THEME["accent"])
        disabled = bool(card.get("disabled"))
        ease = 1.0 - (1.0 - self._focus_anim) ** 3
        if sel:
            grow = int(round(10 * ease))
            r = r.inflate(grow * 2, grow * 2).move(0, -grow)
        # drop shadow
        sh = pygame.Surface((r.w, r.h), pygame.SRCALPHA)
        sh.fill((0, 0, 0, 120 if sel else 70))
        surf.blit(sh, (r.x + 8, r.y + 10))
        # body: accent-tinted top fading to near-black, with diagonal stripe texture
        bkey = (r.size, tuple(acc[:3]), sel)
        body = _CARD_BODY_CACHE.get(bkey)
        if body is None:
            body = pygame.Surface(r.size, pygame.SRCALPHA)
            top_c = tuple(min(255, int(v * (0.42 if sel else 0.20)) + 10) for v in acc)
            draw_vgrad(body, body.get_rect(), top_c, (12, 12, 16))
            for x in range(-r.h, r.w, 10):
                pygame.draw.line(body, (255, 255, 255, 10 if sel else 6), (x, r.h), (x + r.h, 0), 2)
            pygame.draw.polygon(body, (*acc, 40 if sel else 22), [(r.w * 0.55, 0), (r.w, 0), (r.w, r.h * 0.45)])
            if len(_CARD_BODY_CACHE) > 128:
                _CARD_BODY_CACHE.clear()
            _CARD_BODY_CACHE[bkey] = body
        surf.blit(body, r.topleft)

        art = card.get("art")
        if isinstance(art, pygame.Surface):
            ar = art.get_rect(center=(r.centerx, r.y + 26 + art.get_height() // 2))
            if disabled:
                art = art.copy()
                art.fill((90, 90, 90), special_flags=pygame.BLEND_RGB_MULT)
            surf.blit(art, ar)

        # title plate: dark gradient footer with italic title
        plate_h = 96
        plate = pygame.Surface((r.w, plate_h), pygame.SRCALPHA)
        draw_vgrad(plate, plate.get_rect(), (0, 0, 0), (0, 0, 0), 0, 235)
        surf.blit(plate, (r.x, r.bottom - plate_h))
        tt = render_fit(display_font(28), str(card["title"]).upper(), THEME["text"] if not disabled else THEME["faint"], r.w - 28)
        status = str(card.get("status", ""))
        title_y = r.bottom - (76 if status else 58)
        surf.blit(tt, (r.x + 14, title_y))
        if card.get("subtitle"):
            st = render_fit(font(11), str(card["subtitle"]).upper(), acc if sel else THEME["dim"], r.w - 28)
            surf.blit(st, (r.x + 15, title_y - st.get_height() - 2))
        if status:
            live = bool(card.get("live"))
            sx = r.x + 15
            if live:
                pulse = 1.0 if reduced else 0.6 + 0.4 * math.sin(t * 5.0)
                pygame.draw.circle(surf, lerp_col((20, 60, 40), THEME["live"], pulse), (sx + 4, r.bottom - 22), 4)
                sx += 14
            ct = render_fit(font(11), status.upper(), THEME["live"] if live else THEME["dim"], r.right - sx - 14)
            surf.blit(ct, (sx, r.bottom - 22 - ct.get_height() // 2))
        # accent base bar + frame
        pygame.draw.rect(surf, acc, (r.x, r.bottom - 5, r.w, 5))
        if sel:
            pygame.draw.rect(surf, acc, r.inflate(6, 6), 2)
            pygame.draw.rect(surf, THEME["select"], r, 3)
        else:
            pygame.draw.rect(surf, (48, 50, 62), r, 1)
            if not reduced:
                veil = pygame.Surface(r.size, pygame.SRCALPHA)
                veil.fill((0, 0, 0, 70))
                surf.blit(veil, r.topleft)
        badge = card.get("badge")
        if badge:
            bt = font(11).render(str(badge).upper(), True, (14, 14, 18))
            br = pygame.Rect(r.right - bt.get_width() - 28, r.y + 12, bt.get_width() + 20, 20)
            draw_slant(surf, br, acc, 6)
            surf.blit(bt, bt.get_rect(center=br.center))


# =============================================================================
#  Vertical list (left menu of list + preview layouts)
# =============================================================================

class VerticalList:
    """Left-hand list of items (id, label, sub). Draws into `rect`; hover + click + keyboard."""

    def __init__(self, items: list[tuple[str, str, str]], rect: pygame.Rect, row_h: int = 54) -> None:
        self.items = list(items)
        self.rect = pygame.Rect(rect)
        self.row_h = row_h
        self.cursor = 0
        self.scroll = 0

    def current(self) -> str:
        return self.items[self.cursor][0] if self.items else ""

    def move(self, delta: int) -> bool:
        if not self.items:
            return False
        nc = (self.cursor + delta) % len(self.items)
        changed = nc != self.cursor
        self.cursor = nc
        vis = max(1, self.rect.h // self.row_h)
        if self.cursor < self.scroll:
            self.scroll = self.cursor
        elif self.cursor >= self.scroll + vis:
            self.scroll = self.cursor - vis + 1
        return changed

    def row_rect(self, i: int) -> pygame.Rect:
        return pygame.Rect(self.rect.x, self.rect.y + (i - self.scroll) * self.row_h, self.rect.w, self.row_h - 6)

    def hit(self, pos: tuple[int, int]) -> int | None:
        vis = max(1, self.rect.h // self.row_h)
        for i in range(self.scroll, min(len(self.items), self.scroll + vis)):
            if self.row_rect(i).collidepoint(pos):
                return i
        return None

    def draw(self, surf: pygame.Surface, accent, hover_pos: tuple[int, int] = (-1, -1), anim_time: float = 0.0) -> None:
        vis = max(1, self.rect.h // self.row_h)
        for i in range(self.scroll, min(len(self.items), self.scroll + vis)):
            _, label, sub = self.items[i]
            r = self.row_rect(i)
            on = i == self.cursor
            hov = r.collidepoint(hover_pos)
            if on:
                draw_select_bar(surf, r, accent, anim_time)
            else:
                draw_slant(surf, r, (0, 0, 0) if not hov else (255, 255, 255), SKEW, alpha=120 if not hov else 26)
            tx = r.x + (SKEW + 22 if on else 18)
            lc = THEME["select_text"] if on else THEME["text"]
            surf.blit(render_fit(font(17), label.upper(), lc, r.w - (tx - r.x) - 16), (tx, r.y + 6))
            if sub:
                sc = lerp_col(accent, (0, 0, 0), 0.25) if on else THEME["dim"]
                surf.blit(render_fit(font(11), sub.upper(), sc, r.w - (tx - r.x) - 16), (tx, r.y + 29))
        # scroll indicator
        n = len(self.items)
        if n > vis:
            track = pygame.Rect(self.rect.right + 6, self.rect.y, 3, vis * self.row_h - 6)
            pygame.draw.rect(surf, (40, 42, 52), track)
            th = max(16, int(track.h * vis / n))
            ty = track.y + int((track.h - th) * self.scroll / max(1, n - vis))
            pygame.draw.rect(surf, accent, (track.x, ty, 3, th))


# =============================================================================
#  Transition
# =============================================================================

class Transition:
    """Quick fade-in (150 ms) when a screen opens. No-op under Reduced Motion."""

    DURATION = 0.15

    def __init__(self) -> None:
        self.t = self.DURATION

    def start(self) -> None:
        self.t = 0.0

    def update(self, dt: float) -> None:
        self.t = min(self.DURATION, self.t + dt)

    @property
    def active(self) -> bool:
        return self.t < self.DURATION

    def draw(self, surf: pygame.Surface, reduced_motion: bool = False) -> None:
        if reduced_motion or not self.active:
            return
        p = self.t / self.DURATION
        a = int(255 * (1.0 - p))
        veil = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
        veil.fill((6, 6, 9, a))
        surf.blit(veil, (0, 0))
        # angled accent wipe sweeping off to the right
        wx = int(-200 + (WINDOW_W + 400) * p)
        draw_slant(surf, pygame.Rect(wx, 0, 60, WINDOW_H), THEME["accent"], 220, alpha=int(200 * (1.0 - p)))


def draw_panel(surf: pygame.Surface, rect: pygame.Rect, accent=None, radius: int = 12) -> None:
    """Translucent dark glass panel with hard corners and an accent top rule (`radius` kept for API compat)."""
    r = pygame.Rect(rect)
    if r.w <= 0 or r.h <= 0:
        return
    glass = pygame.Surface(r.size, pygame.SRCALPHA)
    draw_vgrad(glass, glass.get_rect(), (24, 25, 33), (12, 12, 17), 225, 235)
    surf.blit(glass, r.topleft)
    pygame.draw.rect(surf, (52, 54, 66), r, 1)
    acc = accent if accent is not None else THEME["accent"]
    if accent is None or tuple(accent[:3]) == THEME["border"]:
        acc = THEME["accent"]
    pygame.draw.rect(surf, acc, (r.x, r.y, min(r.w, 90), 3))
    draw_hgrad(surf, pygame.Rect(r.x + min(r.w, 90), r.y, max(0, r.w - 90), 1), acc, (52, 54, 66), 200, 60)


def draw_section_label(surf: pygame.Surface, x: int, y: int, text: str, accent=None) -> int:
    """Small wide-tracked caps label with an accent tick. Returns width."""
    acc = accent if accent is not None else THEME["accent"]
    draw_slant(surf, pygame.Rect(x, y + 2, 8, 12), acc, 4)
    t = render_spaced(font(11), text.upper(), THEME["dim"], 2)
    surf.blit(t, (x + 14, y))
    return 14 + t.get_width()


def round_portrait(src: pygame.Surface, size: int) -> pygame.Surface:
    """Scale a portrait and crop it to a circle (transparent corners)."""
    out = pygame.Surface((size, size), pygame.SRCALPHA)
    out.blit(pygame.transform.scale(src, (size, size)), (0, 0))
    mask = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.circle(mask, (255, 255, 255, 255), (size // 2, size // 2), size // 2)
    out.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    return out
