"""FPS:PW 3D - Exhibition: the 3D-only version of the game.

One thing, nothing else: an exhibition singles match in the live 3D presentation.
    title  ->  pick your wrestler  ->  pick the CPU opponent  ->  match  ->  result (rematch / new match)

Only legends with a live 3D model (build/live/<id>.npz, tools/blender3d/export_live_rig.py) are on
offer; the match uses the prototype's rules and animation (src/prototype.py, render3d.live_rig):
    A punch   B kick   Y sprint   X lock-up (then A / B / X / Y: moves grow with his damage)
    X on a downed opponent: cover          Esc in a match: back to fighter select

    .venv\\Scripts\\python src\\exhibition3d.py            (or launch_exhibition_3d.bat)
"""
from __future__ import annotations

import math
import os
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

SIZE = (1280, 720)
DT = 1.0 / 60.0
ACCENT = (232, 40, 52)
GOLD = (255, 214, 72)


class Menu:
    """Title and fighter select, drawn onto a transparent 1280x720 overlay."""

    def __init__(self, legends, portraits):
        import pygame
        import ui_kit as UI
        self.pg, self.UI = pygame, UI
        self.legends = legends                    # roster entries
        self.portraits = portraits
        self.big = UI.display_font(64)
        self.mid = UI.display_font(30)
        self.small = UI.font(18)
        self.tiny = UI.font(14)

    def _text(self, surf, fnt, text, col, center=None, topleft=None):
        img = fnt.render(text, True, col)
        r = img.get_rect(center=center) if center else img.get_rect(topleft=topleft)
        surf.blit(img, r)
        return r

    def draw_title(self, surf, t):
        pg = self.pg
        shade = pg.Surface(SIZE, pg.SRCALPHA)
        shade.fill((0, 0, 0, 110))
        surf.blit(shade, (0, 0))
        self._text(surf, self.big, "FRONT PAGE SPORTS", (255, 255, 255), center=(640, 270))
        self._text(surf, self.mid, "PRO WRESTLING  3D", ACCENT, center=(640, 330))
        self._text(surf, self.small, "EXHIBITION MATCH", GOLD, center=(640, 380))
        if int(t * 2) % 2 == 0:
            self._text(surf, self.small, "PRESS ENTER / START", (230, 230, 230), center=(640, 520))
        self._text(surf, self.tiny, "ESC: QUIT", (170, 170, 170), center=(640, 690))

    def draw_select(self, surf, t, cursor, p1_pick, step):
        pg, UI = self.pg, self.UI
        shade = pg.Surface(SIZE, pg.SRCALPHA)
        shade.fill((0, 0, 0, 120))
        surf.blit(shade, (0, 0))
        head = "CHOOSE YOUR WRESTLER" if step == 0 else "CHOOSE YOUR OPPONENT (CPU)"
        self._text(surf, self.mid, head, (255, 255, 255), center=(640, 90))
        n = len(self.legends)
        cw, ch, gap = 250, 330, 40
        x0 = 640 - (n * cw + (n - 1) * gap) // 2
        for i, e in enumerate(self.legends):
            rect = pg.Rect(x0 + i * (cw + gap), 170, cw, ch)
            hover = i == cursor
            taken = step == 1 and i == p1_pick
            UI.draw_panel(surf, rect, ACCENT if hover else (60, 60, 70))
            if hover:
                pg.draw.rect(surf, GOLD, rect.inflate(6, 6), 3, border_radius=12)
            por = self.portraits.get(e["id"])
            if por is not None:
                ph = 210
                img = pg.transform.smoothscale(por, (int(por.get_width() * ph / por.get_height()), ph))
                if taken:
                    img.set_alpha(90)
                surf.blit(img, img.get_rect(midtop=(rect.centerx, rect.top + 16)))
            self._text(surf, self.small, e["name"], (255, 255, 255), center=(rect.centerx, rect.bottom - 78))
            self._text(surf, self.tiny, e.get("nickname", ""), (200, 200, 200), center=(rect.centerx, rect.bottom - 52))
            if taken:
                self._text(surf, self.small, "P1", ACCENT, topleft=(rect.left + 12, rect.top + 10))
        hint = "LEFT / RIGHT: CHOOSE    ENTER / A: CONFIRM    ESC / B: BACK"
        self._text(surf, self.tiny, hint, (210, 210, 210), center=(640, 560))
        ctrl = "IN THE MATCH:  A punch   B kick   Y sprint   X lock-up (then A / B / X / Y)   X on a downed man: cover"
        self._text(surf, self.tiny, ctrl, (170, 170, 170), center=(640, 600))

    def draw_after(self, surf):
        self._text(surf, self.small, "ENTER / A: REMATCH      ESC / B: NEW MATCH", (240, 240, 240), center=(640, 680))


def _setup():
    """Prototype rules, live models for every 3D legend; returns the roster entries on offer."""
    import prototype
    import roster
    from render3d import sim_bridge as SB
    prototype.install()
    ids = roster.three_d_ids()
    if len(ids) < 2:
        raise SystemExit("Exhibition 3D needs at least two legends with a live model in build/live "
                         "(tools/blender3d/export_live_rig.py).")
    SB.LIVE_LEGENDS = set(ids)
    prototype.allow_legends(ids)
    return [roster.ROSTER_BY_ID[i] for i in ids]


def _load_portraits(legends):
    import pygame
    out = {}
    try:
        from sprite_32bit import load_32bit_portraits
        out = load_32bit_portraits(str(ROOT / "assets"))
    except Exception:
        out = {}
    return {e["id"]: out[e["id"]] for e in legends if e["id"] in out}


def run(max_frames: int = 0, script=None) -> None:
    """The exhibition app. script: optional list of (frame, key) presses for automated runs."""
    import moderngl
    import pygame
    import play3d
    from render3d.camera import CameraDirector
    from render3d.renderer import Camera, WrestlingRenderer
    from render3d import sim_bridge as SB, arena
    from sim_core import read_gamepad_axes_clean
    from sim_style import SIM3D_TIME_SCALE
    import sim_grapple as SG

    pygame.init()
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE)
    pygame.display.set_mode(SIZE, pygame.OPENGL | pygame.DOUBLEBUF)
    pygame.display.set_caption("FPS:PW 3D - Exhibition")
    ctx = moderngl.create_context()
    legends = _setup()
    menu = Menu(legends, _load_portraits(legends))
    r = WrestlingRenderer(ctx, size=SIZE)
    overlay = pygame.Surface(SIZE, pygame.SRCALPHA)
    pad = None
    if pygame.joystick.get_count() > 0:
        pad = pygame.joystick.Joystick(0)
        pad.init()
    clock = pygame.time.Clock()

    state = "title"
    cursor, p1_pick, step = 0, 0, 0
    sim = sfx = director = None
    t0 = time.perf_counter()
    acc = 0.0
    frame = 0
    over_t = None
    script = list(script or [])

    def new_match(p1, p2):
        nonlocal sim, sfx, director, acc, over_t
        sim, sfx = play3d.make_match(p1, p2, random.randrange(1 << 30), headless=False)
        for w in sim.wrestlers:
            if w.control not in ("P1",):
                w.control = "CPU"
        director = CameraDirector(aspect=SIZE[0] / SIZE[1])
        director.snap(SB.focus_points(sim))
        acc, over_t = 0.0, None

    def menu_press(kind):
        nonlocal state, cursor, p1_pick, step
        n = len(legends)
        if state == "title":
            if kind == "ok":
                state, step, cursor = "select", 0, 0
            elif kind == "back":
                return "quit"
        elif state == "select":
            if kind in ("left", "right"):
                d = -1 if kind == "left" else 1
                cursor = (cursor + d) % n
                if step == 1 and cursor == p1_pick:
                    cursor = (cursor + d) % n
            elif kind == "ok":
                if step == 0:
                    p1_pick, step = cursor, 1
                    cursor = (cursor + 1) % n
                else:
                    new_match(legends[p1_pick]["id"], legends[cursor]["id"])
                    state = "match"
            elif kind == "back":
                if step == 1:
                    step, cursor = 0, p1_pick
                else:
                    state = "title"
        return None

    KEYMAP = {pygame.K_LEFT: "left", pygame.K_a: "left", pygame.K_RIGHT: "right", pygame.K_d: "right",
              pygame.K_RETURN: "ok", pygame.K_KP_ENTER: "ok", pygame.K_SPACE: "ok", pygame.K_ESCAPE: "back"}
    running = True
    orbit = 0.0
    while running:
        dt = clock.tick(144) / 1000.0
        now = time.perf_counter() - t0
        events = pygame.event.get()
        while script and script[0][0] <= frame:
            _, key = script.pop(0)
            events.append(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode="", scancode=0))
        presses = []
        for ev in events:
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.KEYDOWN and state != "match":
                if ev.key in KEYMAP:
                    presses.append(KEYMAP[ev.key])
            elif ev.type == pygame.JOYBUTTONDOWN and state != "match":
                presses.append({0: "ok", 7: "ok", 1: "back", 6: "back"}.get(ev.button, ""))
            elif ev.type == pygame.JOYHATMOTION and state != "match" and ev.value[0]:
                presses.append("left" if ev.value[0] < 0 else "right")
        was_match = state == "match"
        for kind in presses:
            if menu_press(kind) == "quit":
                running = False
        if state == "match" and not was_match:
            events = []                      # the press that started the match is not a move

        overlay.fill((0, 0, 0, 0))
        if state in ("title", "select"):
            # empty ring behind the menus, the camera slowly circling it
            orbit += dt * 6.0
            cam = Camera(target=(0.0, 0.0, arena.MAT_H + 30.0), azimuth_deg=-62.0 + orbit, half_height=170.0)
            r.update(dt)
            r.render(cam, [], target=ctx.screen)
            if state == "title":
                menu.draw_title(overlay, now)
            else:
                menu.draw_select(overlay, now, cursor, p1_pick, step)
        else:
            binds = sim.bindings
            keys = pygame.key.get_pressed()
            kx = (1.0 if (keys[pygame.K_d] or keys[pygame.K_RIGHT]) else 0.0) - (1.0 if (keys[pygame.K_a] or keys[pygame.K_LEFT]) else 0.0)
            ky = (1.0 if (keys[pygame.K_s] or keys[pygame.K_DOWN]) else 0.0) - (1.0 if (keys[pygame.K_w] or keys[pygame.K_UP]) else 0.0)
            if pad is not None:
                px, py, _a = read_gamepad_axes_clean(pad, binds.deadzone)
                if abs(px) + abs(py) > abs(kx) + abs(ky):
                    kx, ky = px, py
            mx, my = SB.stick_to_sim(kx, ky, director.cam)
            guard = binds.is_guard_held(keys, "P1")
            for ev in events:
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                    state, step, cursor = "select", 0, p1_pick            # leave the match
                elif ev.type == pygame.KEYDOWN and over_t is not None and now - over_t > 1.5 \
                        and ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                    new_match(sim.wrestlers[0].roster_id, sim.wrestlers[1].roster_id)   # rematch
                elif ev.type == pygame.KEYDOWN:
                    act = binds.action_for_p1_key(ev.key)
                    if act and act != "GUARD":
                        sim.push_edge("P1", act, mx, my)
                elif ev.type == pygame.JOYBUTTONDOWN:
                    if over_t is not None and now - over_t > 1.5 and ev.button in (0, 7):
                        new_match(sim.wrestlers[0].roster_id, sim.wrestlers[1].roster_id)
                    elif over_t is not None and now - over_t > 1.5 and ev.button in (1, 6):
                        state, step, cursor = "select", 0, p1_pick
                    else:
                        act = binds.action_for_pad_button(ev.button)
                        if act and act not in ("BACK", "START"):
                            sim.push_edge("P1", act, mx, my)
            if state == "match":
                acc += min(dt, 0.1) * SIM3D_TIME_SCALE * SG.presentation_time_scale(sim)
                while acc >= DT:
                    sim.step_fixed_tick(sim.clock.tick + 1, (mx, my, guard), (0.0, 0.0, False), sfx)
                    sim.clock.tick += 1
                    SB.feed_ropes(r.ropes, sim)
                    r.update(DT)
                    director.update(DT, SB.focus_points(sim))
                    acc -= DT
                from render3d import feel
                r.excite = min(1.0, 0.3 + sum(w.damage for w in sim.wrestlers[:2]) / 160.0 + 0.5 * feel.crowd_excite())
                acts, spr = SB.scene(sim, director.cam)
                r.render(SB.kicked_camera(director.cam), acts, target=ctx.screen, sprites=spr, live=SB.take_live())
                SB.draw_count_overlay(overlay, sim, director.cam)
                if sim.match.is_victory:
                    if over_t is None:
                        over_t = now
                    SB.draw_result_overlay(overlay, sim)
                    if now - over_t > 1.5:
                        menu.draw_after(overlay)
            else:
                cam = Camera(target=(0.0, 0.0, arena.MAT_H + 30.0), azimuth_deg=-62.0 + orbit, half_height=170.0)
                r.render(cam, [], target=ctx.screen)
                menu.draw_select(overlay, now, cursor, p1_pick, step)
        r.draw_overlay(overlay, target=ctx.screen)
        pygame.display.flip()
        frame += 1
        if max_frames and frame >= max_frames:
            running = False
    pygame.quit()


if __name__ == "__main__":
    mf = 0
    if "--frames" in sys.argv:
        mf = int(sys.argv[sys.argv.index("--frames") + 1])
    run(mf)
