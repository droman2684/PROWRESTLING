"""Resolution-safe Mouse & Keyboard UI Hit-Map and Button Helpers for Exhibition / Federation 3D."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional


@dataclass
class HitZone:
    rect: Any          # pygame.Rect in logical (1280x720) coordinates
    action: str
    payload: Any = None
    priority: int = 0
    tooltip: str = ""


def screen_to_logical(
    mx: int,
    my: int,
    window_size: tuple[int, int],
    logical_size: tuple[int, int] = (1280, 720),
) -> tuple[int, int]:
    """Convert raw window pixel coordinates into logical UI surface coordinates."""
    ww = max(1, int(window_size[0]))
    wh = max(1, int(window_size[1]))
    lw, lh = int(logical_size[0]), int(logical_size[1])
    lx = int(round(mx * (lw / ww)))
    ly = int(round(my * (lh / wh)))
    return max(0, min(lw - 1, lx)), max(0, min(lh - 1, ly))


class UiHitMap:
    """Per-frame clickable/hoverable rectangle registry for mouse-first management UIs."""

    def __init__(self) -> None:
        self._zones: list[HitZone] = []

    def clear(self) -> None:
        self._zones.clear()

    def add(
        self,
        rect,
        action: str,
        payload: Any = None,
        priority: int = 0,
        tooltip: str = "",
    ) -> None:
        self._zones.append(HitZone(rect=rect.copy(), action=action, payload=payload, priority=priority, tooltip=tooltip))

    def hit(self, lx: int, ly: int) -> Optional[HitZone]:
        """Return the highest-priority (and last-drawn within same priority) HitZone containing (lx, ly)."""
        best: Optional[HitZone] = None
        for z in self._zones:
            if z.rect.collidepoint(lx, ly):
                if best is None or z.priority >= best.priority:
                    best = z
        return best

    def zones(self) -> list[HitZone]:
        return list(self._zones)


def draw_pill_button(
    surf,
    pg,
    UI,
    rect,
    label: str,
    hovered: bool = False,
    active: bool = False,
    accent: tuple[int, int, int] = (48, 86, 168),
    disabled: bool = False,
    text_size: int = 12,
    radius: int = 6,
) -> None:
    """Draw a crisp broadcast clickable pill/action button with hover & active feedback."""
    if disabled:
        bg = (16, 22, 42, 160)
        edge = (46, 56, 86)
        txt_col = (108, 118, 146)
    elif active:
        bg = (min(255, accent[0] + 18), min(255, accent[1] + 18), min(255, accent[2] + 18), 240)
        edge = UI.GOLD if hovered else (246, 222, 130)
        txt_col = UI.WHITE
    elif hovered:
        bg = (min(255, accent[0] + 10), min(255, accent[1] + 10), min(255, accent[2] + 10), 232)
        edge = UI.GOLD
        txt_col = UI.WHITE
    else:
        bg = (max(14, accent[0] // 2), max(20, accent[1] // 2), max(40, accent[2] // 2), 210)
        edge = accent
        txt_col = UI.INK
    pg.draw.rect(surf, bg, rect, border_radius=radius)
    pg.draw.rect(surf, edge, rect, 2 if (hovered or active) else 1, border_radius=radius)
    UI.text(surf, rect.centerx, rect.centery, label, text_size, txt_col, "ExtraBold", anchor="center", shadow=False)


def draw_tooltip(surf, pg, UI, lx: int, ly: int, text: str) -> None:
    """Draw a compact hover tooltip clamped cleanly inside the logical surface."""
    if not text:
        return
    tw = UI.text_w(text, 12, "SemiBold") + 18
    th = 26
    sw, sh = surf.get_size()
    tx = min(max(8, lx + 14), sw - tw - 8)
    ty = ly - th - 10 if ly > th + 20 else min(sh - th - 8, ly + 18)
    tr = pg.Rect(tx, ty, tw, th)
    pg.draw.rect(surf, (8, 12, 28, 242), tr, border_radius=6)
    pg.draw.rect(surf, UI.GOLD, tr, 1, border_radius=6)
    UI.text(surf, tr.centerx, tr.centery, text, 12, UI.WHITE, "SemiBold", anchor="center", shadow=False)
