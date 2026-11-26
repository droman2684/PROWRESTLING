"""RC3: Optional Slow-Motion Finisher & Table-Break Instant Replay Ring Buffer.

Captures lightweight 640x360 framebuffer snapshots at 30 Hz during live gameplay. When a
signature finisher, critical finisher, or announce-table crash lands (and instant_replay is
enabled with reduced_motion OFF), plays back the last ~1.4 seconds in crisp 0.45x slow-motion
without mutating or advancing MatchSimulation ticks — instantly skippable on any button!
"""

from __future__ import annotations

from collections import deque
import pygame

WINDOW_W, WINDOW_H = 1280, 720


class InstantReplayController:
    """Zero-sim-impact ring buffer and slow-motion broadcast replay player."""

    def __init__(self, max_frames: int = 42, capture_stride: int = 2, playback_fps: float = 14.0) -> None:
        self.max_frames = max(8, int(max_frames))
        self.capture_stride = max(1, int(capture_stride))
        self.playback_fps = max(6.0, float(playback_fps))
        self._ring: deque[pygame.Surface] = deque(maxlen=self.max_frames)
        self._clip: list[pygame.Surface] = []
        self._frame_counter: int = 0
        self.active: bool = False
        self.label: str = ""
        self._play_idx: float = 0.0
        self.cooldown: float = 0.0
        self.replays_played: int = 0
        self._pending_label: str = ""
        self._pending_delay: float = 0.0
        self._badge_font: pygame.font.Font | None = None
        self._sub_font: pygame.font.Font | None = None

    def reset(self) -> None:
        self._ring.clear()
        self._clip.clear()
        self._frame_counter = 0
        self.active = False
        self.label = ""
        self._play_idx = 0.0
        self.cooldown = 0.0
        self._pending_label = ""
        self._pending_delay = 0.0

    def arm_delayed_trigger(self, label: str, delay_s: float = 0.42) -> None:
        """Schedule slow-motion playback after a brief post-impact tail (~0.42s) so mat bounce & aftermath are captured."""
        if self.active or self.cooldown > 0.0:
            return
        self._pending_label = (label or "HIGHLIGHT REPLAY").upper()
        self._pending_delay = max(0.0, float(delay_s))

    def tick_pending(self, dt: float, *, enabled: bool = True, reduced_motion: bool = False, min_frames: int = 6) -> bool:
        """Count down any pending post-impact replay tail and launch playback once aftermath frames are captured."""
        if not self._pending_label:
            return False
        if self.active or (not enabled) or reduced_motion or self.cooldown > 0.0:
            self._pending_label = ""
            self._pending_delay = 0.0
            return False
        self._pending_delay -= max(0.0, float(dt))
        if self._pending_delay <= 0.0:
            lbl = self._pending_label
            self._pending_label = ""
            self._pending_delay = 0.0
            return self.trigger(lbl, enabled=enabled, reduced_motion=reduced_motion, min_frames=min_frames)
        return False

    def capture_frame(self, fb32: pygame.Surface, *, enabled: bool = True, reduced_motion: bool = False) -> None:
        """Store a 640x360 snapshot into the rolling ring buffer (no-op while replaying or disabled)."""
        if self.active or (not enabled) or reduced_motion:
            return
        self._frame_counter += 1
        if (self._frame_counter % self.capture_stride) != 0:
            return
        self._ring.append(fb32.copy())

    def trigger(self, label: str, *, enabled: bool = True, reduced_motion: bool = False, min_frames: int = 6) -> bool:
        """Start slow-motion playback of the buffered highlight window if enabled and ready."""
        if self.active or (not enabled) or reduced_motion or self.cooldown > 0.0:
            return False
        if len(self._ring) < min_frames:
            return False
        self._clip = list(self._ring)
        self.active = True
        self.label = (label or "HIGHLIGHT REPLAY").upper()
        self._play_idx = 0.0
        self.replays_played += 1
        return True

    def skip(self) -> None:
        """Immediately exit slow-motion replay back to live action cleanly."""
        if not self.active:
            return
        self.active = False
        self._clip.clear()
        self._play_idx = 0.0
        self.cooldown = 3.5

    def update(self, dt: float) -> bool:
        """Advance slow-mo playback clock (or cooldown when idle). Returns True while replay is active."""
        if not self.active:
            if self.cooldown > 0.0:
                self.cooldown = max(0.0, self.cooldown - dt)
            return False
        self._play_idx += dt * self.playback_fps
        if self._play_idx >= len(self._clip):
            self.skip()
            return False
        return True

    def current_frame(self) -> pygame.Surface | None:
        if not self.active or not self._clip:
            return None
        idx = max(0, min(len(self._clip) - 1, int(self._play_idx)))
        return self._clip[idx]

    def draw(self, screen: pygame.Surface) -> None:
        """Upscale active slow-mo frame to 1280x720 with classic PPV INSTANT REPLAY broadcast chrome."""
        frame = self.current_frame()
        if frame is None:
            return
        if self._badge_font is None:
            self._badge_font = pygame.font.SysFont("impact", 26)
            self._sub_font = pygame.font.SysFont("segoeui", 13, bold=True)

        # Subtle 1.10x centered PPV replay zoom framing so finisher/table crashes pop like a real TV camera cut!
        fw, fh = frame.get_size()
        crop_w = max(64, int(round(fw / 1.10)))
        crop_h = max(36, int(round(fh / 1.10)))
        cx = max(0, (fw - crop_w) // 2)
        cy = max(0, (fh - crop_h) // 2)
        sub = frame.subsurface(pygame.Rect(cx, cy, crop_w, crop_h))
        pygame.transform.scale(sub, (WINDOW_W, WINDOW_H), screen)

        # Subtle warm vintage broadcast letterbox & border framing
        bar_h = 36
        pygame.draw.rect(screen, (8, 10, 16), (0, 0, WINDOW_W, bar_h))
        pygame.draw.rect(screen, (8, 10, 16), (0, WINDOW_H - bar_h, WINDOW_W, bar_h))
        pygame.draw.rect(screen, (244, 198, 48), (4, bar_h, WINDOW_W - 8, WINDOW_H - bar_h * 2), 3)

        # Top-Left Broadcast Bug: pulsing red dot + INSTANT REPLAY
        bug = pygame.Rect(20, bar_h + 14, 248, 42)
        bg = pygame.Surface((bug.w, bug.h), pygame.SRCALPHA)
        pygame.draw.rect(bg, (12, 16, 26, 224), (0, 0, bug.w, bug.h), border_radius=6)
        screen.blit(bg, bug.topleft)
        pygame.draw.rect(screen, (238, 52, 58), bug, 2, border_radius=6)
        if int(self._play_idx) % 4 < 3:
            pygame.draw.circle(screen, (242, 46, 52), (bug.x + 20, bug.centery), 7)
        rt = self._badge_font.render("INSTANT REPLAY", True, (255, 236, 128))
        screen.blit(rt, (bug.x + 36, bug.y + 5))

        # Highlight Callout Pill at Top-Center
        if self.label:
            lt = self._sub_font.render(f"SLOW-MO HIGHLIGHT  •  {self.label}", True, (255, 240, 152))
            screen.blit(lt, (WINDOW_W // 2 - lt.get_width() // 2, 10))

        # Playback Progress Bar + Skip Tip in Bottom Letterbox
        prog = min(1.0, self._play_idx / float(max(1, len(self._clip))))
        pw = 260
        px = 24
        py = WINDOW_H - 22
        pygame.draw.rect(screen, (34, 40, 56), (px, py, pw, 8), border_radius=4)
        pygame.draw.rect(screen, (244, 198, 48), (px, py, int(pw * prog), 8), border_radius=4)
        sk = self._sub_font.render("PRESS ANY BUTTON TO SKIP REPLAY", True, (226, 234, 246))
        screen.blit(sk, (WINDOW_W - sk.get_width() - 24, WINDOW_H - 27))
