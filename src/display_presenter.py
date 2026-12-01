"""RC1 Desktop Display Presenter: Windowed, Borderless Fullscreen, Exclusive Fullscreen & Integer Pixel Scaling.

Renders the game cleanly onto a fixed 1280x720 logical canvas and presents it to any
OS display size with either aspect-preserving fit or crisp integer pixel scaling.
Safely handles headless/dummy SDL video drivers used by automated verification suites.
"""

from __future__ import annotations

import os
import pygame

LOGICAL_W, LOGICAL_H = 1280, 720
DISPLAY_MODES: tuple[str, ...] = ("WINDOWED", "BORDERLESS", "FULLSCREEN")


def compute_present_rect(
    target_w: int,
    target_h: int,
    logical_w: int = LOGICAL_W,
    logical_h: int = LOGICAL_H,
    integer_scale: bool = False,
) -> pygame.Rect:
    """Compute centered destination rect preserving 16:9 aspect ratio (or exact integer pixel multiple)."""
    tw = max(1, int(target_w))
    th = max(1, int(target_h))
    lw = max(1, int(logical_w))
    lh = max(1, int(logical_h))

    if integer_scale and tw >= lw and th >= lh:
        mult = max(1, min(tw // lw, th // lh))
        dw, dh = lw * mult, lh * mult
    elif integer_scale and tw >= 640 and th >= 360:
        # Support 1x native 640x360 integer step if shrunk below 1280x720
        dw, dh = 640, 360
    else:
        scale = min(tw / float(lw), th / float(lh))
        dw = max(1, int(round(lw * scale)))
        dh = max(1, int(round(lh * scale)))

    ox = (tw - dw) // 2
    oy = (th - dh) // 2
    return pygame.Rect(ox, oy, dw, dh)


class DisplayPresenter:
    """Manages OS display window creation, mode switching, resize events, and scaled presentation."""

    def __init__(
        self,
        display_mode: str = "WINDOWED",
        integer_scale: bool = False,
        caption: str = "Front Page Sports: Pro Wrestling — 32-Bit Arcade",
    ) -> None:
        self.display_mode: str = display_mode if display_mode in DISPLAY_MODES else "WINDOWED"
        self.mode = self.display_mode
        self.integer_scale: bool = bool(integer_scale)
        self.caption: str = caption
        self.windowed_size: tuple[int, int] = (LOGICAL_W, LOGICAL_H)
        self.canvas: pygame.Surface = pygame.Surface((LOGICAL_W, LOGICAL_H))
        self.display_surf: pygame.Surface | None = None
        self._last_present_rect: pygame.Rect = pygame.Rect(0, 0, LOGICAL_W, LOGICAL_H)
        self.apply_mode(self.display_mode, self.integer_scale, force=True)

    @property
    def is_dummy_video(self) -> bool:
        try:
            drv = pygame.display.get_driver()
        except Exception:
            drv = os.environ.get("SDL_VIDEODRIVER", "")
        return str(drv).lower() == "dummy"

    def _desktop_size(self) -> tuple[int, int]:
        try:
            if hasattr(pygame.display, "get_desktop_sizes"):
                sizes = pygame.display.get_desktop_sizes()
                if sizes and sizes[0][0] >= 640 and sizes[0][1] >= 360:
                    return int(sizes[0][0]), int(sizes[0][1])
            info = pygame.display.Info()
            if info.current_w >= 640 and info.current_h >= 360:
                return int(info.current_w), int(info.current_h)
        except Exception:
            pass
        return LOGICAL_W, LOGICAL_H

    def apply_mode(self, display_mode: str | None = None, integer_scale: bool | None = None, force: bool = False) -> pygame.Surface:
        new_mode = display_mode if (display_mode in DISPLAY_MODES) else self.display_mode
        new_int = self.integer_scale if integer_scale is None else bool(integer_scale)
        if not force and self.display_surf is not None and new_mode == self.display_mode and new_int == self.integer_scale:
            return self.display_surf

        self.display_mode = new_mode
        self.integer_scale = new_int

        # Keep dummy SDL safe at 1280x720 while still recording mode & computing rects identically
        if self.is_dummy_video:
            self.display_surf = pygame.display.set_mode((LOGICAL_W, LOGICAL_H))
            self._last_present_rect = compute_present_rect(LOGICAL_W, LOGICAL_H, LOGICAL_W, LOGICAL_H, self.integer_scale)
            return self.display_surf

        try:
            if new_mode == "FULLSCREEN":
                desk_w, desk_h = self._desktop_size()
                self.display_surf = pygame.display.set_mode((desk_w, desk_h), pygame.FULLSCREEN)
            elif new_mode == "BORDERLESS":
                desk_w, desk_h = self._desktop_size()
                os.environ["SDL_VIDEO_WINDOW_POS"] = "0,0"
                self.display_surf = pygame.display.set_mode((desk_w, desk_h), pygame.NOFRAME)
            else:
                w, h = self.windowed_size
                self.display_surf = pygame.display.set_mode((max(640, w), max(360, h)), pygame.RESIZABLE)
        except Exception:
            self.display_surf = pygame.display.set_mode((LOGICAL_W, LOGICAL_H))

        try:
            pygame.display.set_caption(self.caption)
        except Exception:
            pass
        dw, dh = self.display_surf.get_size()
        self._last_present_rect = compute_present_rect(dw, dh, LOGICAL_W, LOGICAL_H, self.integer_scale)
        return self.display_surf

    def apply_settings(self, settings) -> None:
        self.apply_mode(
            getattr(settings, "display_mode", "WINDOWED"),
            getattr(settings, "integer_scale", False),
        )

    def handle_resize(self, w: int, h: int) -> None:
        if self.display_mode != "WINDOWED" or self.is_dummy_video:
            return
        nw = max(640, int(w))
        nh = max(360, int(h))
        self.windowed_size = (nw, nh)
        try:
            self.display_surf = pygame.display.set_mode((nw, nh), pygame.RESIZABLE)
        except Exception:
            pass
        if self.display_surf is not None:
            dw, dh = self.display_surf.get_size()
            self._last_present_rect = compute_present_rect(dw, dh, LOGICAL_W, LOGICAL_H, self.integer_scale)

    def present(self, source: pygame.Surface | None = None) -> pygame.Rect:
        """Present logical 1280x720 canvas onto the active display surface and flip."""
        src = source if source is not None else self.canvas
        if self.display_surf is None:
            self.apply_mode(force=True)
        assert self.display_surf is not None
        dw, dh = self.display_surf.get_size()
        rect = compute_present_rect(dw, dh, src.get_width(), src.get_height(), self.integer_scale)
        self._last_present_rect = rect
        if rect.size == (dw, dh) and rect.topleft == (0, 0) and src.get_size() == (dw, dh):
            self.display_surf.blit(src, (0, 0))
        else:
            self.display_surf.fill((0, 0, 0))
            if self.integer_scale or (rect.w % src.get_width() == 0 and rect.h % src.get_height() == 0):
                scaled = pygame.transform.scale(src, rect.size)
            else:
                scaled = pygame.transform.smoothscale(src, rect.size)
            self.display_surf.blit(scaled, rect.topleft)
        pygame.display.flip()
        return rect
