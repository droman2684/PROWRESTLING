"""Standalone launcher for WWF WrestleFest (320x240 integer-scaled arcade edition)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pygame

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from wfest.runner import WrestleFestRunner


def main() -> None:
    try:
        pygame.mixer.pre_init(44100, -16, 2, 512)
    except Exception:
        pass
    pygame.init()

    win_w, win_h = 960, 720
    fullscreen = False
    flags = pygame.RESIZABLE
    screen = pygame.display.set_mode((win_w, win_h), flags)
    pygame.display.set_caption("WWF WrestleFest — Arcade Reproduction")

    runner = WrestleFestRunner()
    clock = pygame.time.Clock()
    quit_after = int(os.environ.get("WFEST_QUIT_AFTER", "0") or "0")
    frames = 0
    running = True

    while running:
        dt = clock.tick(120) / 1000.0
        frames += 1
        if quit_after and frames >= quit_after:
            break

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.VIDEORESIZE and not fullscreen:
                win_w, win_h = max(320, ev.w), max(240, ev.h)
                screen = pygame.display.set_mode((win_w, win_h), pygame.RESIZABLE)
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_F11:
                    fullscreen = not fullscreen
                    if fullscreen:
                        screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
                    else:
                        screen = pygame.display.set_mode((win_w, win_h), pygame.RESIZABLE)
                elif ev.key == pygame.K_ESCAPE:
                    if runner.scene.stage == "title":
                        running = False
                    else:
                        runner.reset_to_title()

        runner.update_and_draw(dt, screen)
        pygame.display.flip()

    runner.stop()
    pygame.quit()


if __name__ == "__main__":
    main()
