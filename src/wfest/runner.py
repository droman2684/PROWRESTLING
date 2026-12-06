"""High-level 15625/272 Hz session runner for embedding WrestleFest inside main.py."""
from __future__ import annotations

from fractions import Fraction

import pygame

from .audio import ArcadeAudio
from .reference import DEFAULT_ROM_PATH, REF_FPS
from .render import ArcadeRenderer, present_integer_scaled
from .rom_assets import AssetBank
from .scenes import SceneController


class WrestleFestRunner:
    def __init__(self, rom_path=DEFAULT_ROM_PATH) -> None:
        self.assets = AssetBank.load(rom_path=rom_path)
        self.renderer = ArcadeRenderer(self.assets)
        self.scene = SceneController(self.assets, self.renderer)
        self.audio = ArcadeAudio(enabled=True)
        self.tick_dt = float(Fraction(1, 1) / REF_FPS)
        self._accum = 0.0

    def reset_to_title(self) -> None:
        self.scene.stage = "title"
        self.scene.match = None
        self.scene.tick = 0
        self._accum = 0.0

    def update_and_draw(self, dt: float, target: pygame.Surface) -> None:
        self._accum = min(0.1, self._accum + max(0.0, dt))
        while self._accum >= self.tick_dt:
            self._accum -= self.tick_dt
            inp = self.scene.read_keyboard()
            events = self.scene.step(inp)
            for ev in events:
                self.audio.play_event(ev)

        if self.scene.stage == "match" and self.scene.match is not None:
            if self.scene.match.match_over:
                self.audio.sync_bgm("victory")
            elif self.scene.match.mode == "rumble":
                self.audio.sync_bgm("match_rumble")
            else:
                self.audio.sync_bgm("match_tag")
        else:
            self.audio.sync_bgm(self.scene.stage)

        logical = self.scene.render()
        present_integer_scaled(logical, target)

    def stop(self) -> None:
        self.audio.stop_bgm()
