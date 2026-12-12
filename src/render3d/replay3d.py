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


# WRC9.4: the replay menu's cameras: (label, azimuth offset, elevation, zoom factor, fov)
ANGLES = (
    ("REVERSE", 54.0, -9.0, 0.80, 28.0),
    ("HARD CAM", 0.0, 0.0, 0.92, 32.0),
    ("RINGSIDE", 180.0, None, 0.62, 34.0),
    ("OVERHEAD", 20.0, 64.0, 1.15, 40.0),
    ("TIGHT", 90.0, -4.0, 0.48, 24.0),
)
SPEEDS = (0.25, 0.5, 1.0)


class InstantReplay3D:
    """Ring buffer of the last 8 s of 3D frames: an automatic 0.35x replay of big moments from a
    reverse angle, and (WRC9.4) a replay menu: scrub, pause, pick a camera, pick a speed."""

    MAX_FRAMES = 480
    AUTO_FRAMES = 66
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
        self._nf_seen: int | None = None   # telemetry near_falls_29 last looked at
        self._nf_wait: float = 0.0
        self.manual: bool = False        # the replay menu (vs the automatic replay)
        self.angle: int = 0
        self.speed_i: int = 1
        self.hold: bool = False

    @property
    def rate(self) -> float:
        return SPEEDS[self.speed_i] if self.manual else self.SLOW_RATE

    def open_menu(self) -> bool:
        """WRC9.4: watch the last 8 s back: starts 4 s from the end at half speed."""
        if len(self.buf) < 12:
            return False
        self.clip = list(self.buf)
        self.cursor = float(max(0, len(self.clip) - 240))
        self.manual, self.active, self.hold = True, True, False
        self.angle, self.speed_i = 0, 1
        self.label = "REPLAY"
        return True

    def handle_event(self, ev) -> None:
        """Replay menu controls: LEFT/RIGHT scrub, UP/DOWN speed, TAB / Y / RB camera,
        SPACE / A pause, ESC / ENTER / B close. In the automatic replay any of them skips."""
        if not self.active:
            return
        k = getattr(ev, "key", None) if ev.type == pygame.KEYDOWN else None
        b = getattr(ev, "button", None) if ev.type == pygame.JOYBUTTONDOWN else None
        hat = getattr(ev, "value", (0, 0)) if ev.type == pygame.JOYHATMOTION else (0, 0)
        if not self.manual:
            if k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_ESCAPE) or b in (0, 1, 7):
                self.skip()
            return
        if k in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_BACKSPACE) or b in (1, 7):
            self.skip()
        elif k in (pygame.K_LEFT, pygame.K_a) or hat[0] < 0:
            self.cursor = max(0.0, self.cursor - 30.0)
        elif k in (pygame.K_RIGHT, pygame.K_d) or hat[0] > 0:
            self.cursor = min(float(len(self.clip) - 1), self.cursor + 30.0)
        elif k in (pygame.K_UP, pygame.K_w) or hat[1] > 0:
            self.speed_i = min(len(SPEEDS) - 1, self.speed_i + 1)
        elif k in (pygame.K_DOWN, pygame.K_s) or hat[1] < 0:
            self.speed_i = max(0, self.speed_i - 1)
        elif k in (pygame.K_TAB, pygame.K_c) or b in (3, 5):
            self.angle = (self.angle + 1) % len(ANGLES)
        elif k == pygame.K_SPACE or b == 0:
            self.hold = not self.hold
            if not self.hold and self.cursor >= len(self.clip) - 1:
                self.cursor = 0.0

    def clear(self) -> None:
        self.buf.clear()
        self.active = False
        self.clip.clear()
        self.cursor = 0.0
        self.cooldown_s = 0.0
        self._last_banner = ""
        self._nf_seen = None
        self._nf_wait = 0.0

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
        m = getattr(sim, "match", None)
        # WRC9.4: a 2.9 near-fall: the cover and the kick-out, shown once the kicker is up
        nf = int(getattr(getattr(m, "telemetry", None), "near_falls_29", 0) or 0)
        if self._nf_seen is None or nf < self._nf_seen:
            self._nf_seen = nf
        elif nf > self._nf_seen:
            self._nf_seen = nf
            self._nf_wait = 0.9
        nf_due = False
        if self._nf_wait > 0.0:
            self._nf_wait -= dt
            nf_due = self._nf_wait <= 0.0
        if not self.enabled or self.active or len(self.buf) < 24:
            return False
        if m is None or getattr(m, "is_victory", False):
            return False
        if nf_due:                              # a near-fall beats the cooldown: it is the big moment
            return self.trigger("NEAR-FALL!! 2.9!", frames=150)
        if self.cooldown_s > 0.0 or self._nf_wait > 0.0:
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

    def trigger(self, label: str = "INSTANT REPLAY", frames: int | None = None) -> bool:
        if not self.enabled or len(self.buf) < 12:
            return False
        self.clip = list(self.buf)[-int(frames or self.AUTO_FRAMES):]
        self.cursor = 0.0
        self.label = str(label or "INSTANT REPLAY").upper()
        self.manual, self.angle, self.hold = False, 0, False
        self.active = True
        self.cooldown_s = 14.0
        return True

    def skip(self) -> None:
        self.active = False
        self.manual = False
        self.hold = False
        self.clip.clear()
        self.cursor = 0.0

    def step(self, dt: float) -> tuple[Camera, ReplayFrame] | None:
        """Advance slow-mo playback; returns `(alt_camera, frame)` while active, or `None` when done."""
        if not self.active or not self.clip:
            self.active = False
            return None
        if not self.hold:
            self.cursor += float(dt) * 60.0 * self.rate
        idx = int(self.cursor)
        if idx >= len(self.clip):
            if not self.manual:
                self.skip()
                return None
            idx, self.cursor, self.hold = len(self.clip) - 1, float(len(self.clip) - 1), True
        fr = self.clip[idx]
        prog = idx / max(1, len(self.clip) - 1)
        return self.camera_for(fr, prog), fr

    def camera_for(self, fr: ReplayFrame, prog: float = 0.0) -> Camera:
        _lbl, d_az, elev, zoom, fov = ANGLES[self.angle % len(ANGLES)]
        orbit = 14.0 * prog if (self.angle == 0) else 0.0
        if elev is None:
            el = 7.0                                  # ringside: at the apron, looking up
        elif self.angle == 3:
            el = elev
        else:
            el = max(18.0, fr.elevation_deg + elev)
        tgt = fr.target if self.angle != 2 else (fr.target[0], fr.target[1], fr.target[2] + 6.0)
        return Camera(target=tgt, azimuth_deg=fr.azimuth_deg + d_az + orbit, elevation_deg=el,
                      half_height=max(44.0, fr.half_height * zoom), projection="perspective", fov_deg=fov)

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
        head = "REPLAY" if self.manual else "INSTANT REPLAY"
        spd = f"{self.rate:g}x" + ("  •  PAUSED" if self.hold else "")
        UI.text(surface, r.left + int(30 * u), r.top + int(8 * u), f"{head}  •  {spd}", int(12 * u),
                UI.GOLD, "ExtraBold", anchor="topleft", shadow=False)
        sub = ANGLES[self.angle][0] + " CAM" if self.manual else self.label[:28]
        UI.text(surface, r.left + int(30 * u), r.bottom - int(8 * u), sub, int(11 * u),
                UI.WHITE, "Bold", anchor="bottomleft", shadow=False)
        if self.manual:
            # scrub bar across the bottom letterbox
            n = max(1, len(self.clip) - 1)
            x0, x1 = int(22 * u), int(W * 0.42)
            y = H - bar_h // 2
            pygame.draw.line(surface, UI.MUTED, (x0, y), (x1, y), max(1, int(2 * u)))
            px = x0 + int((x1 - x0) * min(1.0, self.cursor / n))
            pygame.draw.circle(surface, UI.GOLD, (px, y), max(3, int(5 * u)))
            UI.text(surface, W - int(22 * u), y, "←→ SCRUB   ↑↓ SPEED   TAB/Y CAMERA   SPACE/A PAUSE   ESC/B BACK",
                    int(11 * u), UI.MUTED, "SemiBold", anchor="midright", shadow=False)
        else:
            UI.text(surface, W - int(22 * u), H - bar_h // 2, "PRESS ENTER / A TO SKIP REPLAY",
                    int(11 * u), UI.MUTED, "SemiBold", anchor="midright", shadow=False)
