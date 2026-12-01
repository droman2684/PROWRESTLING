"""Create-a-Legend 3D: edit how any legend looks in the 3D sim style.

    .venv\\Scripts\\python src\\create3d.py              editor window
    .venv\\Scripts\\python src\\create3d.py --id bret --shot screenshots/3d/create.png   headless preview

Up/Down pick a slider, Left/Right change it, PgUp/PgDn (or [ / ]) switch legend,
R resets the legend to its default look, S saves, Esc quits (unsaved changes are dropped).
Saved looks go to appearance3d.json and are used by every 3D match (launch_3d_play.bat).
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def _parse(flag, default=None):
    if flag in sys.argv:
        i = sys.argv.index(flag)
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    return default


class Editor:
    def __init__(self, start_id: str | None = None):
        from roster import ROSTER
        from render3d import appearance as AP
        self.AP = AP
        self.roster = [e for e in ROSTER]
        ids = [e["id"] for e in self.roster]
        self.idx = ids.index(start_id) if start_id in ids else 0
        self.overrides = dict(AP.load_overrides())
        self.field = 0
        self.dirty = False
        self.message = ""
        self.message_t = 0.0
        self._load()

    @property
    def entry(self) -> dict:
        return self.roster[self.idx]

    def _load(self):
        self.look = self.AP.look_for_entry(self.entry, self.overrides)
        self.dirty = False

    def switch(self, d: int):
        self.idx = (self.idx + d) % len(self.roster)
        self._load()

    def change(self, d: int):
        name = self.AP.EDITOR_FIELDS[self.field][0]
        self.look = self.AP.step_field(self.look, name, d)
        self.dirty = True

    def reset(self):
        self.look = self.AP.default_look(self.entry)
        self.dirty = True
        self.flash("DEFAULT LOOK RESTORED (S TO SAVE)")

    def save(self):
        self.overrides[str(self.entry["id"])] = self.AP.look_to_dict(self.look)
        self.AP.save_overrides(self.overrides)
        self.dirty = False
        self.flash(f"SAVED {self.entry['name']}")

    def flash(self, text: str):
        self.message, self.message_t = text, 2.5

    # -- drawing ----------------------------------------------------------------------------
    def draw_panel(self, surf):
        import pygame
        w, h = surf.get_size()
        AP = self.AP
        pw = int(w * 0.34)
        panel = pygame.Surface((pw, h), pygame.SRCALPHA)
        panel.fill((10, 12, 18, 210))
        surf.blit(panel, (0, 0))
        f_title = pygame.font.Font(None, int(h * 0.050))
        f_title.set_bold(True)
        f_row = pygame.font.Font(None, int(h * 0.036))
        f_small = pygame.font.Font(None, int(h * 0.028))
        x0, y = int(w * 0.025), int(h * 0.04)
        surf.blit(f_title.render("CREATE-A-LEGEND 3D", True, (255, 214, 72)), (x0, y))
        y += int(h * 0.065)
        name = self.entry["name"] + ("  *" if self.dirty else "")
        surf.blit(f_row.render(name, True, (240, 240, 244)), (x0, y))
        y += int(h * 0.060)
        row_h = int(h * 0.052)
        for i, (fname, label, kind, _opts) in enumerate(AP.EDITOR_FIELDS):
            sel = i == self.field
            if sel:
                pygame.draw.rect(surf, (60, 70, 110, 255), (x0 - 8, y - 4, pw - x0, row_h - 6), border_radius=6)
            surf.blit(f_row.render(label, True, (255, 255, 255) if sel else (170, 176, 190)), (x0, y))
            vx = x0 + int(pw * 0.50)
            if kind == "palette":
                col = tuple(int(255 * c) for c in getattr(self.look, fname))
                pygame.draw.rect(surf, col, (vx, y, int(pw * 0.30), row_h - 16), border_radius=4)
                pygame.draw.rect(surf, (230, 230, 236), (vx, y, int(pw * 0.30), row_h - 16), 2, border_radius=4)
            else:
                txt = ("< " if sel else "") + AP.describe(self.look, fname) + (" >" if sel else "")
                surf.blit(f_row.render(txt, True, (255, 230, 140) if sel else (220, 220, 228)), (vx, y))
            y += row_h
        y = h - int(h * 0.15)
        for line in ("UP/DOWN  SLIDER     LEFT/RIGHT  CHANGE",
                     "PGUP/PGDN  LEGEND   R  RESET   S  SAVE   ESC  QUIT"):
            surf.blit(f_small.render(line, True, (170, 176, 190)), (x0, y))
            y += int(h * 0.035)
        if self.message_t > 0.0:
            m = f_row.render(self.message, True, (120, 240, 150))
            surf.blit(m, m.get_rect(center=(int(w * 0.67), int(h * 0.93))))


def make_scene(size):
    import moderngl
    from render3d.renderer import WrestlingRenderer
    return moderngl, WrestlingRenderer


def render_frame(r, ed, t: float):
    from render3d import poses
    from render3d import ring_spec as RS
    from render3d.renderer import Actor, Camera
    cam = Camera(target=(-14.0, 0.0, RS.MAT_H + 37.0), half_height=46.0, elevation_deg=16.0)
    facing = math.radians(cam.azimuth_deg) + 0.55 * math.sin(t * 0.6) + t * 0.0
    actor = Actor(ed.look, poses.stance(t * 0.3), 0.0, 0.0, 0.0, facing)
    r.render(cam, [actor])


def run_shot(path: str, start_id: str | None, size):
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    import moderngl
    import pygame
    from render3d.renderer import WrestlingRenderer
    pygame.init()
    ed = Editor(start_id)
    ctx = moderngl.create_standalone_context(require=330)
    r = WrestlingRenderer(ctx, size=size)
    render_frame(r, ed, 0.8)
    ov = pygame.Surface(size, pygame.SRCALPHA)
    ed.draw_panel(ov)
    r.draw_overlay(ov)
    img = pygame.transform.flip(pygame.image.frombytes(r.read_pixels(), size, "RGB"), False, True)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(img, path)
    print("saved", path)


def run_window(start_id: str | None, size):
    import time
    import moderngl
    import pygame
    from render3d.renderer import WrestlingRenderer
    pygame.init()
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE)
    pygame.display.set_mode(size, pygame.OPENGL | pygame.DOUBLEBUF)
    pygame.display.set_caption("FPS:PW  Create-a-Legend 3D")
    ctx = moderngl.create_context()
    r = WrestlingRenderer(ctx, size=size)
    ed = Editor(start_id)
    ov = pygame.Surface(size, pygame.SRCALPHA)
    clock = pygame.time.Clock()
    t0 = time.perf_counter()
    max_frames = int(_parse("--frames", "0"))
    running = True
    while running:
        dt = clock.tick(60) / 1000.0
        ed.message_t = max(0.0, ed.message_t - dt)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.KEYDOWN:
                k = ev.key
                if k == pygame.K_ESCAPE:
                    running = False
                elif k == pygame.K_UP:
                    ed.field = (ed.field - 1) % len(ed.AP.EDITOR_FIELDS)
                elif k == pygame.K_DOWN:
                    ed.field = (ed.field + 1) % len(ed.AP.EDITOR_FIELDS)
                elif k == pygame.K_LEFT:
                    ed.change(-1)
                elif k == pygame.K_RIGHT:
                    ed.change(1)
                elif k in (pygame.K_PAGEUP, pygame.K_LEFTBRACKET):
                    ed.switch(-1)
                elif k in (pygame.K_PAGEDOWN, pygame.K_RIGHTBRACKET):
                    ed.switch(1)
                elif k == pygame.K_r:
                    ed.reset()
                elif k in (pygame.K_s, pygame.K_RETURN):
                    ed.save()
        render_frame(r, ed, time.perf_counter() - t0)
        ctx.copy_framebuffer(ctx.screen, r.resolve_fbo)
        ov.fill((0, 0, 0, 0))
        ed.draw_panel(ov)
        r.draw_overlay(ov, target=ctx.screen)
        pygame.display.flip()
        if max_frames:
            max_frames -= 1
            running = running and max_frames > 0
    pygame.quit()


def main():
    w, h = (int(v) for v in _parse("--size", "1280x720").split("x"))
    start = _parse("--id")
    shot = _parse("--shot")
    if shot:
        run_shot(shot, start, (w, h))
    else:
        run_window(start, (w, h))


if __name__ == "__main__":
    main()
