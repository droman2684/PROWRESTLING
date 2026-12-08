"""AAA-4: 60 FPS Alternate-Angle 3D Instant Replay Buffer & Director.

Records lightweight 3D scene snapshots (90-frame ring buffer = 1.5s of live action)
and plays them back in 0.35x slow-motion from a dramatic alternate broadcast angle
(telephoto perspective lens, +58 deg reverse angle) on Finishers, Superplexes & Table Breaks.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import math
from typing import Any

import pygame

from render3d.renderer import Camera


@dataclass
class ReplayFrame:
    live: list[dict]
    actors: list[Any]
    props: list[Any]
    cage: Any
    target: tuple[float, float, float]
    half_height: float
    azimuth_deg: float
    elevation_deg: float


class InstantReplay3D:
    """90-frame ring buffer + alternate-angle 0.35x slow-motion 3D replay playback."""

    MAX_FRAMES = 90
    SLOW_RATE = 0.35

    def __init__(self, enabled: bool = True) -> None:
        self.enabled: bool = bool(enabled)
        self.buf: deque[ReplayFrame] = deque(maxlen=self.MAX_FRAMES)
        self.active: bool = False
        self.clip: list[ReplayFrame] = []
        self.cursor: float = 0.0
        self.label: str = "INSTANT REPLAY"
        self.cooldown_s: float = 0.0
        self._last_banner: str = ""

    def clear(self) -> None:
        self.buf.clear()
        self.active = False
        self.clip.clear()
        self.cursor = 0.0
        self.cooldown_s = 0.0
        self._last_banner = ""

    def record(self, cam: Camera, actors: list, live: list | None, props: list | None, cage: Any) -> None:
        """Record one live frame into the ring buffer (deep-copies lightweight per-frame dicts)."""
        if self.active or not self.enabled:
            return
        live_copy = []
        for it in (live or ()):
            d = dict(it)
            if "skin" in d and hasattr(d["skin"], "copy"):
                d["skin"] = d["skin"].copy()
            live_copy.append(d)
        self.buf.append(ReplayFrame(
            live=live_copy,
            actors=list(actors or ()),
            props=list(props or ()),
            cage=cage,
            target=tuple(float(v) for v in cam.target),
            half_height=float(cam.half_height),
            azimuth_deg=float(cam.azimuth_deg),
            elevation_deg=float(cam.elevation_deg),
        ))

    def maybe_trigger_from_sim(self, sim, dt: float) -> bool:
        """Watch for Finisher / Superplex / Table Break highlights and launch instant replay."""
        if self.cooldown_s > 0.0:
            self.cooldown_s = max(0.0, self.cooldown_s - dt)
        if not self.enabled or self.active or self.cooldown_s > 0.0 or len(self.buf) < 24:
            return False
        m = getattr(sim, "match", None)
        if m is None or getattr(m, "is_victory", False):
            return False
        bt = str(getattr(m, "banner_text", "") or "").upper()
        bt_t = float(getattr(m, "banner_timer", 0.0))
        if bt_t <= 0.0 or not bt or bt == self._last_banner:
            return False
        triggers = ("FINISHER", "SUPERPLEX", "THROUGH THE TABLE", "TABLE BREAK", "SHARPSHOOTER", "STUNNER", "LEG DROP", "CHOKESLAM", "TOMBSTONE", "PEDIGREE")
        # "SIGNATURE MOVE!! X — FINISHER READY!" announces a finisher to come: no replay for it (WRC3:
        # the word FINISHER set one off, labelled with the banner cut mid-word at 34 characters)
        if any(tok in bt for tok in triggers) and "READY" not in bt:
            self._last_banner = bt
            label = bt if len(bt) <= 34 else (bt[:34].rsplit(" ", 1)[0].rstrip(" —-!") + "!")
            return self.trigger(label)
        return False

    def trigger(self, label: str = "INSTANT REPLAY") -> bool:
        if not self.enabled or len(self.buf) < 12:
            return False
        self.clip = list(self.buf)[-66:]
        self.cursor = 0.0
        self.label = str(label or "INSTANT REPLAY").upper()
        self.active = True
        self.cooldown_s = 14.0
        return True

    def skip(self) -> None:
        self.active = False
        self.clip.clear()
        self.cursor = 0.0

    def step(self, dt: float) -> tuple[Camera, ReplayFrame] | None:
        """Advance slow-mo playback; returns `(alt_camera, frame)` while active, or `None` when done."""
        if not self.active or not self.clip:
            self.active = False
            return None
        self.cursor += float(dt) * 60.0 * self.SLOW_RATE
        idx = int(self.cursor)
        if idx >= len(self.clip):
            self.skip()
            return None
        fr = self.clip[idx]
        prog = idx / max(1, len(self.clip) - 1)
        # Dramatic alternate reverse-angle telephoto TV camera with gentle slow orbit
        alt_cam = Camera(
            target=fr.target,
            azimuth_deg=fr.azimuth_deg + 54.0 + 14.0 * prog,
            elevation_deg=max(18.0, fr.elevation_deg - 9.0),
            half_height=max(62.0, fr.half_height * 0.80),
            projection="perspective",
            fov_deg=28.0,
        )
        return alt_cam, fr

    def draw_overlay(self, surface: pygame.Surface, t: float) -> None:
        """Draw crisp TV broadcast 'INSTANT REPLAY' bug + subtle letterbox bars."""
        if not self.active:
            return
        from render3d import studio_ui as UI
        u = UI.scale(surface)
        W, H = surface.get_size()
        # Sleek cinema letterbox bars
        bar_h = int(28 * u)
        pygame.draw.rect(surface, (8, 9, 14, 232), (0, 0, W, bar_h))
        pygame.draw.rect(surface, (8, 9, 14, 232), (0, H - bar_h, W, bar_h))
        pygame.draw.rect(surface, UI.CRIMSON, (0, bar_h - 2, W, 2))
        pygame.draw.rect(surface, UI.CRIMSON, (0, H - bar_h, W, 2))

        # Top-left broadcast bug
        bw, bh = int(272 * u), int(46 * u)
        r = UI.panel(surface, (int(22 * u), int(38 * u), bw, bh), alpha=232, radius=int(7 * u),
                     edge=UI.CRIMSON, top_rule=UI.CRIMSON)
        if int(t * 4.0) % 2 == 0:
            pygame.draw.circle(surface, UI.CRIMSON, (r.left + int(16 * u), r.top + int(16 * u)), max(4, int(5 * u)))
        UI.text(surface, r.left + int(30 * u), r.top + int(8 * u), "INSTANT REPLAY  •  0.35x", int(12 * u),
                UI.GOLD, "ExtraBold", anchor="topleft", shadow=False)
        UI.text(surface, r.left + int(30 * u), r.bottom - int(8 * u), self.label[:28], int(11 * u),
                UI.WHITE, "Bold", anchor="bottomleft", shadow=False)
        UI.text(surface, W - int(22 * u), H - bar_h // 2, "PRESS ENTER / A TO SKIP REPLAY",
                int(11 * u), UI.MUTED, "SemiBold", anchor="midright", shadow=False)
