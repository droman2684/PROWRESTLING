"""Main-app presentation swap for SIM3D matches.

When a match starts in the 3D sim style, the main loop hands each match frame to `Match3D`:
the window is re-created as an OpenGL window, the real-time renderer draws the arena and wrestlers
from the live MatchSimulation, and the app's normal 2D screens that matter during a match (pause
menu, results panel) are drawn onto a transparent overlay on top. Leaving the match restores the
regular 2D window through the DisplayPresenter, so every menu, career, tournament, booking and PPV
screen keeps working unchanged.

Input is camera-relative in 3D: held sticks are rotated here before the sim advances, and button
edges are rotated by `sim.stick_transform` inside MatchSimulation.push_edge.
"""
from __future__ import annotations

import pygame

_ACTIVE: "Match3D | None" = None


def available() -> bool:
    try:
        import moderngl  # noqa: F401
        from render3d.renderer import MODELS_DIR
        return (MODELS_DIR / "wrestler_heavy.npz").exists()
    except Exception:
        return False


class Match3D:
    def __init__(self, presenter, sim):
        import moderngl
        from render3d.camera import CameraDirector
        from render3d.renderer import WrestlingRenderer
        from render3d import sim_bridge as SB
        self.SB = SB
        try:
            from roster import three_d_ids
            SB.LIVE_LEGENDS = set(three_d_ids())     # legends with a live 3D model are drawn with it
        except Exception:
            SB.LIVE_LEGENDS = set()
        self.presenter = presenter
        flags = pygame.OPENGL | pygame.DOUBLEBUF
        cur = pygame.display.get_surface()
        size = cur.get_size() if cur is not None else (1280, 720)
        if getattr(presenter, "mode", "") == "FULLSCREEN" or (cur is not None and cur.get_flags() & pygame.FULLSCREEN):
            flags |= pygame.FULLSCREEN
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 3)
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE)
        pygame.display.set_mode(size, flags)
        self.size = size
        self.ctx = moderngl.create_context()
        self.renderer = WrestlingRenderer(self.ctx, size=size)
        self.director = CameraDirector(aspect=size[0] / size[1])
        self.director.snap(SB.focus_points(sim))
        self.overlay = pygame.Surface((1280, 720), pygame.SRCALPHA)
        self.sim = sim
        sim.stick_transform = self.stick
        self._last_tick = sim.clock.tick

    def stick(self, sx: float, sy: float) -> tuple[float, float]:
        return self.SB.stick_to_sim(sx, sy, self.director.cam)

    def held(self, held):
        mx, my, blk = held
        gx, gy = self.stick(mx, my)
        return gx, gy, blk

    def frame(self, overlay_drawn: bool) -> None:
        """Advance the camera / ropes / crowd to the sim's tick and draw one frame + overlay."""
        sim, r, SB = self.sim, self.renderer, self.SB
        ticks = max(0, sim.clock.tick - self._last_tick)
        self._last_tick = sim.clock.tick
        for _ in range(min(ticks, 8)):
            SB.feed_ropes(r.ropes, sim)
            r.update(1.0 / 60.0)
            self.director.update(1.0 / 60.0, SB.focus_points(sim))
        from render3d import feel
        r.excite = min(1.0, 0.3 + float(getattr(sim.crowd_fx, "excitement", 0.0)) * 0.7 + 0.5 * feel.crowd_excite())
        cage, props = SB.scene_props(sim)
        acts, spr = SB.scene(sim, self.director.cam)
        r.render(SB.kicked_camera(self.director.cam), acts, target=self.ctx.screen, cage=cage, props=props,
                 sprites=spr, live=SB.take_live())
        counts = pygame.Surface((1280, 720), pygame.SRCALPHA)
        drew = SB.draw_count_overlay(counts, sim, self.director.cam)
        import time as _time
        from render3d import hud3d
        hud3d.draw(counts, sim, _time.perf_counter())
        drew = True
        comm = getattr(sim, "commentary", None)
        if comm is not None and hasattr(comm, "draw_3d"):
            comm.draw_3d(counts)
        atmo = getattr(sim, "atmosphere", None)
        if atmo is not None and hasattr(atmo, "draw_chant_3d"):
            atmo.draw_chant_3d(counts)
        if overlay_drawn:
            counts.blit(self.overlay, (0, 0))
            drew = True
        if drew:
            surf = counts if self.size == (1280, 720) else pygame.transform.smoothscale(counts, self.size)
            r.draw_overlay(surf, target=self.ctx.screen)
        pygame.display.flip()

    def close(self) -> None:
        self.sim.stick_transform = None
        try:
            self.renderer = None
            self.ctx.release()
        except Exception:
            pass


def active() -> "Match3D | None":
    return _ACTIVE


def ensure(presenter, sim) -> Match3D:
    global _ACTIVE
    if _ACTIVE is None or _ACTIVE.sim is not sim:
        if _ACTIVE is not None:
            _ACTIVE.close()
        _ACTIVE = Match3D(presenter, sim)
    return _ACTIVE


def release(presenter) -> None:
    """Back to the 2D window (called when the app leaves the match)."""
    global _ACTIVE
    if _ACTIVE is None:
        return
    _ACTIVE.close()
    _ACTIVE = None
    try:
        presenter.apply_mode(force=True)
    except TypeError:
        presenter.apply_mode()
