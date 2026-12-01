"""In-match broadcast overlay primitives (modern TV-package look).

Thin helpers on top of `ui_kit` for overlays drawn over live gameplay: angled text plates,
modal boxes, option rows and slanted meters. All are cheap (no per-pixel loops); text plates
are cached by content so a toast that stays on screen costs one blit per frame.
"""

from __future__ import annotations

import pygame

from ui_kit import THEME, display_font, draw_slant, font, render_fit, render_spaced, slant_points

SKEW = 10

_PLATE_CACHE: dict[tuple, pygame.Surface] = {}


def _cache_put(key: tuple, surf: pygame.Surface) -> pygame.Surface:
    if len(_PLATE_CACHE) > 160:
        _PLATE_CACHE.clear()
    _PLATE_CACHE[key] = surf
    return surf


def build_text_plate(
    text: str,
    fnt: pygame.font.Font,
    color=(246, 246, 250),
    accent=None,
    bg=(8, 8, 12),
    alpha: int = 222,
    pad_x: int = 18,
    height: int | None = None,
    tag: str = "",
    max_w: int | None = None,
) -> pygame.Surface:
    """Angled dark plate with an accent wedge on the left (and optional accent tag block)."""
    acc = tuple(accent[:3]) if accent is not None else THEME["accent"]
    key = ("tp", text, id(fnt), tuple(color[:3]), acc, tuple(bg[:3]), alpha, pad_x, height, tag, max_w)
    hit = _PLATE_CACHE.get(key)
    if hit is not None:
        return hit
    ts = fnt.render(text, True, color)
    if max_w is not None and ts.get_width() > max_w > 0:
        ts = pygame.transform.smoothscale(ts, (max_w, max(8, int(ts.get_height() * max_w / ts.get_width()))))
    h = height or (ts.get_height() + 8)
    tag_w = 0
    tag_s = None
    if tag:
        tag_s = render_spaced(font(10), tag.upper(), (255, 255, 255) if sum(acc) < 560 else (12, 12, 16), 2)
        tag_w = tag_s.get_width() + 22
    w = ts.get_width() + pad_x * 2 + tag_w + SKEW
    out = pygame.Surface((w + 2, h + 2), pygame.SRCALPHA)
    draw_slant(out, pygame.Rect(0, 0, w, h), bg, SKEW, alpha=alpha)
    pygame.draw.line(out, (255, 255, 255, 46), (SKEW, 0), (w - 1, 0))
    if tag_s is not None:
        draw_slant(out, pygame.Rect(0, 0, tag_w + SKEW, h), acc, SKEW)
        out.blit(tag_s, (SKEW // 2 + (tag_w - tag_s.get_width()) // 2 + 2, (h - tag_s.get_height()) // 2))
    else:
        draw_slant(out, pygame.Rect(0, 0, 8 + SKEW, h), acc, SKEW)
    out.blit(ts, (tag_w + SKEW + pad_x - 4, (h - ts.get_height()) // 2))
    return _cache_put(key, out)


def text_plate(surf: pygame.Surface, text: str, fnt: pygame.font.Font, cx: int, y: int, color=(246, 246, 250), accent=None, **kw) -> pygame.Rect:
    """Blit a centred angled text plate (auto-fits to the screen width); returns its rect."""
    kw.setdefault("max_w", surf.get_width() - 120)
    p = build_text_plate(text, fnt, color, accent, **kw)
    r = p.get_rect(midtop=(cx, y))
    surf.blit(p, r)
    return r


def headline_plate(surf: pygame.Surface, text: str, cx: int, y: int, size: int = 30, accent=None, color=(255, 255, 255)) -> pygame.Rect:
    """Big italic headline on an angled bar with accent underline (TV announcement)."""
    acc = tuple(accent[:3]) if accent is not None else THEME["accent"]
    key = ("hl", text, size, acc, tuple(color[:3]))
    p = _PLATE_CACHE.get(key)
    if p is None:
        ts = display_font(size).render(text.upper(), True, color)
        w, h = ts.get_width() + 64, ts.get_height() + 10
        p = pygame.Surface((w + 2, h + 6), pygame.SRCALPHA)
        draw_slant(p, pygame.Rect(0, 0, w, h), (8, 8, 12), 16, alpha=228)
        draw_slant(p, pygame.Rect(0, h, w - 8, 5), acc, 2)
        draw_slant(p, pygame.Rect(0, 0, 22, h), acc, 16)
        p.blit(ts, (36, 5))
        _cache_put(key, p)
    r = p.get_rect(midtop=(cx, y))
    surf.blit(p, r)
    return r


def modal_box(surf: pygame.Surface, rect: pygame.Rect, accent=None, alpha: int = 236, dim_screen: bool = False) -> None:
    """Hard-cornered dark modal with a thick accent top bar and angled corner slab."""
    acc = tuple(accent[:3]) if accent is not None else THEME["accent"]
    r = pygame.Rect(rect)
    if dim_screen:
        veil = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
        veil.fill((0, 0, 0, 150))
        surf.blit(veil, (0, 0))
    box = pygame.Surface(r.size, pygame.SRCALPHA)
    box.fill((12, 12, 17, alpha))
    surf.blit(box, r.topleft)
    slab = pygame.Surface(r.size, pygame.SRCALPHA)
    pygame.draw.polygon(slab, (*acc, 22), [(r.w - 150, 0), (r.w, 0), (r.w, r.h), (r.w - 60, r.h)])
    surf.blit(slab, r.topleft)
    pygame.draw.rect(surf, (58, 60, 74), r, 1)
    pygame.draw.rect(surf, acc, (r.x, r.y, r.w, 4))


def modal_title(surf: pygame.Surface, rect: pygame.Rect, title: str, size: int = 30, color=(255, 255, 255), centered: bool = True) -> int:
    t = display_font(size).render(title.upper(), True, color)
    x = rect.centerx - t.get_width() // 2 if centered else rect.x + 24
    surf.blit(t, (x, rect.y + 14))
    return rect.y + 14 + t.get_height()


def option_row(surf: pygame.Surface, rect: pygame.Rect, label: str, selected: bool, accent=None, fnt: pygame.font.Font | None = None, danger: bool = False) -> None:
    """Menu row: selected = solid white angled bar with dark text + accent wedge."""
    acc = tuple(accent[:3]) if accent is not None else THEME["accent"]
    r = pygame.Rect(rect)
    f = fnt or font(15)
    if selected:
        draw_slant(surf, r.move(3, 3), (0, 0, 0), SKEW, alpha=110)
        draw_slant(surf, r, THEME["select"], SKEW)
        draw_slant(surf, pygame.Rect(r.x, r.y, 10 + SKEW, r.h), THEME["danger"] if danger else acc, SKEW)
        col = THEME["select_text"]
    else:
        draw_slant(surf, r, (0, 0, 0), SKEW, alpha=130)
        col = (236, 150, 150) if danger else (226, 226, 234)
    t = render_fit(f, label.upper(), col, r.w - SKEW * 2 - 34)
    surf.blit(t, (r.x + SKEW + 22, r.centery - t.get_height() // 2))


def slant_meter(surf: pygame.Surface, rect: pygame.Rect, frac: float, fill, back=(30, 30, 38), skew: int = 6, frame=(0, 0, 0)) -> None:
    r = pygame.Rect(rect)
    pygame.draw.polygon(surf, frame, slant_points(r.inflate(6, 6), skew))
    pygame.draw.polygon(surf, back, slant_points(r, skew))
    fw = int(r.w * max(0.0, min(1.0, frac)))
    if fw > skew:
        pygame.draw.polygon(surf, fill, slant_points(pygame.Rect(r.x, r.y, fw, r.h), skew))
        hi = tuple(min(255, c + 60) for c in fill[:3])
        pygame.draw.line(surf, hi, (r.x + skew, r.y), (r.x + fw - 1, r.y))


def tracked(text: str, size: int = 11, color=(158, 160, 174), spacing: int = 2) -> pygame.Surface:
    key = ("tr", text, size, tuple(color[:3]), spacing)
    hit = _PLATE_CACHE.get(key)
    if hit is None:
        hit = _cache_put(key, render_spaced(font(size), text, color, spacing))
    return hit
