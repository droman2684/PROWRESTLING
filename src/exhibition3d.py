"""FPS:PW 3D - Exhibition: the 3D-only version of the game.

One thing, nothing else: an exhibition singles match in the live 3D presentation.
    main menu (EXHIBITION MATCH / QUIT)  ->  pick your wrestler  ->  pick the CPU opponent  ->  match
    ->  result (rematch / new match)
The fighter select shows real in-ring screenshots of each wrestler, rendered live from his 3D model
at startup (render_cards).

Only legends with a live 3D model (build/live/<id>.npz, tools/blender3d/export_live_rig.py) are on
offer; the match uses the prototype's rules and animation (src/prototype.py, render3d.live_rig):
    A punch   B kick   Y run the ropes (running: A clothesline, B dropkick)   X lock-up (mash; A / B / X,
    stick toward + A / B / X, Y Irish whip; a full SPECIAL meter puts the finisher on X)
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


MAIN_ITEMS = ("EXHIBITION MATCH", "QUIT")
PANEL = (28, 36, 70)
PANEL_HI = (70, 86, 140)
PANEL_LO = (10, 12, 26)


def bevel(surf, rect, face, hi, lo, width=3):
    """A raised 90s-style button / panel: light top-left edge, dark bottom-right edge."""
    import pygame as pg
    pg.draw.rect(surf, face, rect)
    for i in range(width):
        pg.draw.line(surf, hi, (rect.left + i, rect.top + i), (rect.right - 1 - i, rect.top + i))
        pg.draw.line(surf, hi, (rect.left + i, rect.top + i), (rect.left + i, rect.bottom - 1 - i))
        pg.draw.line(surf, lo, (rect.left + i, rect.bottom - 1 - i), (rect.right - 1 - i, rect.bottom - 1 - i))
        pg.draw.line(surf, lo, (rect.right - 1 - i, rect.top + i), (rect.right - 1 - i, rect.bottom - 1 - i))


class Menu:
    """Main menu and fighter select, drawn onto a transparent 1280x720 overlay."""

    def __init__(self, legends, cards):
        import pygame
        import ui_kit as UI
        self.pg, self.UI = pygame, UI
        self.legends = legends                    # roster entries
        self.cards = cards                        # id -> in-ring screenshot (render_cards)
        self.big = UI.display_font(56)
        self.mid = UI.display_font(30)
        self.item = UI.display_font(26)
        self.small = UI.font(18)
        self.tiny = UI.font(14)

    def _text(self, surf, fnt, text, col, center=None, topleft=None, shadow=True):
        if shadow:
            sh = fnt.render(text, True, (0, 0, 0))
            r = sh.get_rect(center=center) if center else sh.get_rect(topleft=topleft)
            surf.blit(sh, r.move(2, 2))
        img = fnt.render(text, True, col)
        r = img.get_rect(center=center) if center else img.get_rect(topleft=topleft)
        surf.blit(img, r)
        return r

    def _dim(self, surf, alpha):
        shade = self.pg.Surface(SIZE, self.pg.SRCALPHA)
        shade.fill((0, 0, 0, alpha))
        surf.blit(shade, (0, 0))

    def draw_main(self, surf, t, cursor):
        pg = self.pg
        self._dim(surf, 90)
        # masthead
        band = pg.Rect(0, 70, SIZE[0], 120)
        bevel(surf, band, PANEL, PANEL_HI, PANEL_LO, 4)
        self._text(surf, self.big, "FRONT PAGE SPORTS", (255, 255, 255), center=(640, 112))
        self._text(surf, self.mid, "PRO WRESTLING  3D", GOLD, center=(640, 160))
        # the menu panel
        panel = pg.Rect(440, 250, 400, 60 + 70 * len(MAIN_ITEMS))
        bevel(surf, panel, PANEL, PANEL_HI, PANEL_LO, 4)
        self._text(surf, self.small, "MAIN MENU", (200, 210, 240), center=(640, 278))
        for i, name in enumerate(MAIN_ITEMS):
            r = pg.Rect(470, 300 + 70 * i, 340, 54)
            sel = i == cursor
            if sel:
                bevel(surf, r, (210, 160, 30), (255, 226, 120), (120, 80, 10))
            else:
                bevel(surf, r, (52, 62, 104), (110, 124, 180), (18, 22, 44))
            self._text(surf, self.item, name, (20, 16, 8) if sel else (235, 238, 250), center=r.center, shadow=not sel)
        self._text(surf, self.tiny, "UP / DOWN: CHOOSE      ENTER / A: SELECT      ESC: QUIT",
                   (210, 210, 220), center=(640, 690))

    def draw_select(self, surf, t, cursor, p1_pick, step):
        pg = self.pg
        self._dim(surf, 140)
        band = pg.Rect(0, 40, SIZE[0], 70)
        bevel(surf, band, PANEL, PANEL_HI, PANEL_LO, 3)
        head = "EXHIBITION MATCH  -  CHOOSE YOUR WRESTLER" if step == 0 else "EXHIBITION MATCH  -  CHOOSE YOUR OPPONENT (CPU)"
        self._text(surf, self.mid, head, (255, 255, 255), center=(640, 75))
        n = len(self.legends)
        gap = 18
        cw = min(240, (1220 - (n - 1) * gap) // n)
        ch = int(cw * 4 / 3) + 70
        x0 = 640 - (n * cw + (n - 1) * gap) // 2
        y0 = 140
        for i, e in enumerate(self.legends):
            rect = pg.Rect(x0 + i * (cw + gap), y0, cw, ch)
            hover = i == cursor
            taken = step == 1 and i == p1_pick
            bevel(surf, rect, (210, 160, 30) if hover else PANEL, (255, 226, 120) if hover else PANEL_HI,
                  (120, 80, 10) if hover else PANEL_LO, 4)
            shot = self.cards.get(e["id"])
            pic = pg.Rect(rect.left + 6, rect.top + 6, cw - 12, ch - 76)
            if shot is not None:
                img = pg.transform.smoothscale(shot, pic.size)
                if taken:
                    img.set_alpha(80)
                surf.blit(img, pic)
            pg.draw.rect(surf, (0, 0, 0), pic, 2)
            col = (20, 16, 8) if hover else (255, 255, 255)
            self._text(surf, self.small, e["name"], col, center=(rect.centerx, rect.bottom - 48), shadow=not hover)
            self._text(surf, self.tiny, e.get("nickname", ""), (60, 40, 10) if hover else (190, 196, 220),
                       center=(rect.centerx, rect.bottom - 24), shadow=False)
            if taken:
                tag = pg.Rect(pic.left + 8, pic.top + 8, 44, 26)
                bevel(surf, tag, ACCENT, (255, 120, 120), (100, 10, 20), 2)
                self._text(surf, self.small, "P1", (255, 255, 255), center=tag.center)
        hint = "LEFT / RIGHT: CHOOSE    ENTER / A: CONFIRM    ESC / B: BACK"
        self._text(surf, self.tiny, hint, (220, 220, 230), center=(640, 655))
        ctrl = "A punch  B kick  Y run the ropes (A clothesline, B dropkick)  X lock-up: MASH, then A/B/X, stick+A/B/X, Y whip  X on a downed man: cover"
        self._text(surf, self.tiny, ctrl, (170, 176, 196), center=(640, 685))

    def draw_after(self, surf):
        self._text(surf, self.small, "ENTER / A: REMATCH      ESC / B: NEW MATCH", (240, 240, 240), center=(640, 680))


def render_cards(ctx, legends, size=(300, 400)):
    """In-ring screenshots for the fighter select: each wrestler alone in the ring, in his fighting
    stance, turned a little toward a low broadcast camera. Rendered live from his 3D model."""
    import math
    import pygame
    from render3d import arena, footwork as FW
    from render3d.live_rig import LiveRig
    from render3d.renderer import Camera, WrestlingRenderer
    rr = WrestlingRenderer(ctx, size=size)
    F = arena.MAT_H
    az = -62.0
    out = {}
    for e in legends:
        rig = LiveRig(e["id"])
        base, bfeet = FW._base_feet(rig)
        skin = rig.skin_mats(base, feet=bfeet)
        item = {"legend": e["id"], "skin": skin, "foot": (0.0, 0.0, F), "facing": math.radians(az) + 0.45}
        # high enough that the ringside rows fall below the frame (they would block his legs)
        cam = Camera(target=(0.0, 0.0, F + 37.0), azimuth_deg=az, elevation_deg=24.0, half_height=46.0)
        rr.render(cam, [], live=[item], sprites=[{"shadow_only": True, "foot": (0.0, 0.0, F), "floor_z": F}])
        img = pygame.image.frombytes(rr.read_pixels(), size, "RGB")
        out[e["id"]] = pygame.transform.flip(img, False, True)
    return out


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
    menu = Menu(legends, render_cards(ctx, legends))
    r = WrestlingRenderer(ctx, size=SIZE)
    overlay = pygame.Surface(SIZE, pygame.SRCALPHA)
    pad = None
    if pygame.joystick.get_count() > 0:
        pad = pygame.joystick.Joystick(0)
        pad.init()
    clock = pygame.time.Clock()

    state = "main"
    cursor, p1_pick, step = 0, 0, 0
    main_cursor = 0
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
        nonlocal state, cursor, p1_pick, step, main_cursor
        n = len(legends)
        if state == "main":
            if kind in ("up", "down"):
                main_cursor = (main_cursor + (-1 if kind == "up" else 1)) % len(MAIN_ITEMS)
            elif kind == "ok":
                if MAIN_ITEMS[main_cursor] == "EXHIBITION MATCH":
                    state, step, cursor = "select", 0, 0
                else:
                    return "quit"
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
                    state = "main"
        return None

    KEYMAP = {pygame.K_LEFT: "left", pygame.K_a: "left", pygame.K_RIGHT: "right", pygame.K_d: "right",
              pygame.K_UP: "up", pygame.K_w: "up", pygame.K_DOWN: "down", pygame.K_s: "down",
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
            elif ev.type == pygame.JOYHATMOTION and state != "match" and ev.value[1]:
                presses.append("up" if ev.value[1] > 0 else "down")
        was_match = state == "match"
        for kind in presses:
            if menu_press(kind) == "quit":
                running = False
        if state == "match" and not was_match:
            events = []                      # the press that started the match is not a move

        overlay.fill((0, 0, 0, 0))
        if state in ("main", "select"):
            # empty ring behind the menus, the camera slowly circling it
            orbit += dt * 6.0
            cam = Camera(target=(0.0, 0.0, arena.MAT_H + 30.0), azimuth_deg=-62.0 + orbit, half_height=170.0)
            r.update(dt)
            r.render(cam, [], target=ctx.screen)
            if state == "main":
                menu.draw_main(overlay, now, main_cursor)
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
                from render3d import hud3d
                hud3d.draw(overlay, sim, now)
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
