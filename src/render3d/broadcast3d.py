"""AAA-4: Unified Broadcast 3D Presentation Pipeline.

Single shared presentation helper used by exhibition3d.py, play3d.py, and present3d.py
so HUD, Tactical Overlays, 2-Man Commentary, Crowd Chants, Live Banners & Instant Replay
never drift between entry points.
"""
from __future__ import annotations

import pygame


def draw_broadcast_overlay(
    overlay: pygame.Surface,
    sim,
    now: float,
    *,
    ladder_banner=None,
    commentary_enabled: bool = True,
    replay=None,
) -> None:
    """Draw the unified 3D TV Broadcast HUD stack onto `overlay`."""
    from render3d import hud3d
    if replay is not None and getattr(replay, "active", False):
        replay.draw_overlay(overlay, now)
        return
    hud3d.draw(overlay, sim, now, ladder_banner=ladder_banner)
    from combat_tactics import draw_tactical_hud
    draw_tactical_hud(overlay, sim, now)
    if commentary_enabled:
        comm = getattr(sim, "commentary", None)
        if comm is not None and hasattr(comm, "draw_3d"):
            comm.draw_3d(overlay)
    atmo = getattr(sim, "atmosphere", None)
    if atmo is not None and hasattr(atmo, "draw_chant_3d"):
        atmo.draw_chant_3d(overlay)
