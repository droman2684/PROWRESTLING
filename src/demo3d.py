"""3D renderer demo: two wrestlers + referee in the broadcast arena (Phases 1-2).

Choreography loop (20 s): circle -> close in -> collar-and-elbow tie-up -> break -> the blue
wrestler runs off the ropes (ropes bounce) and comes back -> circle. The broadcast camera follows
and zooms; the crowd reacts. Renderer test only: the match sim is wired to 3D in later phases.

    .venv\\Scripts\\python src\\demo3d.py                       live window (Esc quits, Q/E orbit, +/- zoom bias)
    .venv\\Scripts\\python src\\demo3d.py --shots 60,420,560 --out screenshots/3d/demo
    .venv\\Scripts\\python src\\demo3d.py --bench 600           headless timing over N frames
    options: --zoom N (fixed camera half-height instead of the director), --big (super-heavy), --size WxH
"""
from __future__ import annotations

import math
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import moderngl  # noqa: E402
import pygame  # noqa: E402

from render3d import poses  # noqa: E402
from render3d import ring_spec as RS  # noqa: E402
from render3d.camera import CameraDirector  # noqa: E402
from render3d.renderer import SKIN_TONES, Actor, Camera, Look, WrestlingRenderer  # noqa: E402

DT = 1.0 / 60.0
LOOP_S = 20.0

RED = Look(build="heavy", skin=SKIN_TONES[1], trunks=(0.62, 0.05, 0.06), boots=(0.08, 0.08, 0.09),
           kneepads=(0.08, 0.08, 0.09), tape=(0.92, 0.92, 0.90), hair=(0.06, 0.05, 0.04))
BLUE = Look(build="cruiser", skin=SKIN_TONES[0], trunks=(0.10, 0.18, 0.55), boots=(0.10, 0.18, 0.55),
            kneepads=(0.92, 0.92, 0.94), tape=(0.92, 0.92, 0.90), hair=(0.35, 0.22, 0.10))
BIG = Look(build="super", skin=SKIN_TONES[3], trunks=(0.08, 0.08, 0.08), boots=(0.55, 0.45, 0.10),
           kneepads=(0.55, 0.45, 0.10), hair=(0.04, 0.03, 0.03))
REF = Look(build="referee", skin=SKIN_TONES[2], shirt=(0.95, 0.95, 0.95), trunks=(0.06, 0.06, 0.07),
           boots=(0.04, 0.04, 0.04), sole=(0.04, 0.04, 0.04), hair=(0.05, 0.04, 0.03))

CIRCLE_R = 46.0
TIE_R = 14.5


def _smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


class Choreo:
    """Deterministic demo choreography. All state advances in step() at 60 Hz."""

    def __init__(self, a_look=RED, b_look=BLUE, renderer: WrestlingRenderer | None = None):
        self.t = 0.0
        self.a_look, self.b_look = a_look, b_look
        self.r = renderer
        self.theta = 0.6
        self.ref_x, self.ref_y = -60.0, 70.0
        self.excite = 0.3
        self._hit_ropes = False
        self._state = None
        self.step(0.0)

    # -------------------------------------------------------------------------------------
    def step(self, dt):
        self.t += dt
        lt = self.t % LOOP_S
        th = self.theta
        mode, k = "circle", 0.0
        r_a = r_b = CIRCLE_R
        b_override = None
        if lt < 6.0:
            self.theta += 0.33 * dt
        elif lt < 7.6:
            k = _smooth((lt - 6.0) / 1.6)
            r_a = r_b = CIRCLE_R + (TIE_R - CIRCLE_R) * k
            mode = "approach"
        elif lt < 10.8:
            k = _smooth((lt - 7.6) / 0.35)
            r_a = r_b = TIE_R
            mode = "tie"
        elif lt < 12.0:
            k = _smooth((lt - 10.8) / 1.2)
            r_a = r_b = TIE_R + (CIRCLE_R - TIE_R) * k
            mode = "break"
        elif lt < 15.6:
            # Blue runs to the ropes behind him, rebounds, and runs back.
            mode = "run"
            rope_r = RS.RING_HALF - 9.0
            u = (lt - 12.0) / 3.6
            if u < 0.45:
                rb = CIRCLE_R + (rope_r - CIRCLE_R) * _smooth(u / 0.45)
                out_dir = 1.0
            elif u < 0.55:
                rb = rope_r + 6.0 * math.sin((u - 0.45) / 0.10 * math.pi)   # sink into the ropes
                out_dir = 1.0 if u < 0.5 else -1.0
            else:
                rb = rope_r + (CIRCLE_R - rope_r) * _smooth((u - 0.55) / 0.45)
                out_dir = -1.0
            r_b = rb
            b_override = out_dir
            # Square the run to the nearest side so it hits the middle of the ropes.
            if lt - 12.0 < DT * 1.5:
                self._run_angle = round((th + math.pi) / (math.pi / 2.0)) * (math.pi / 2.0)
                self._hit_ropes = False
        else:
            self.theta += 0.33 * dt

        ax, ay = r_a * math.cos(th), r_a * math.sin(th)
        if mode == "run":
            ang = self._run_angle
            bx, by = r_b * math.cos(ang), r_b * math.sin(ang)
            side, _along, dist = (self.r.ropes.side_of(bx, by) if self.r else (0, 0.5, 99.0))
            if dist < 14.0 and self.r:
                self.r.ropes.press(bx, by, depth=14.0 - dist + 2.0, z=34.0)
                if not self._hit_ropes:
                    self.r.ropes.kick(bx, by, 140.0)
                    self._hit_ropes = True
        else:
            bx, by = -r_b * math.cos(th), -r_b * math.sin(th)
        face_a = math.atan2(by - ay, bx - ax)
        face_b = face_a + math.pi
        if mode == "run":
            face_b = self._run_angle if b_override > 0 else self._run_angle + math.pi

        ph = (self.t * 0.9) % 1.0
        if mode == "circle":
            ja, jb = poses.circle_step(ph, 1), poses.circle_step((ph + 0.5) % 1.0, 1)
        elif mode == "approach":
            wa = poses.walk((self.t * 0.75) % 1.0, speed=0.55)
            wb = poses.walk((self.t * 0.75 + 0.5) % 1.0, speed=0.55)
            blend = 1.0 - abs(2.0 * k - 1.0)
            ja, jb = poses.lerp_pose(poses.stance(), wa, blend), poses.lerp_pose(poses.stance(), wb, blend)
        elif mode == "tie":
            sway = 0.85 + 0.15 * math.sin(self.t * 5.0)
            ja, jb = poses.tie_up(k * sway, 2 * TIE_R), poses.tie_up(k * (1.85 - sway) * 0.98, 2 * TIE_R)
        elif mode == "break":
            ja = poses.lerp_pose(poses.tie_up(1.0, 2 * TIE_R), poses.stance(), k)
            jb = poses.lerp_pose(poses.tie_up(1.0, 2 * TIE_R), poses.stance(), k)
        else:  # run
            ja = poses.stance(self.t * 0.4)
            jb = poses.walk((self.t * 1.6) % 1.0, speed=1.0)

        # Referee drifts to stay off to the side of the action, facing it.
        mx, my = (ax + bx) / 2.0, (ay + by) / 2.0
        perp = th + math.pi / 2.0
        tx, ty = mx + 78.0 * math.cos(perp), my + 78.0 * math.sin(perp)
        lim = RS.RING_HALF - 16.0
        tx, ty = max(-lim, min(lim, tx)), max(-lim, min(lim, ty))
        self.ref_x += (tx - self.ref_x) * 0.6 * dt
        self.ref_y += (ty - self.ref_y) * 0.6 * dt
        rf = math.atan2(my - self.ref_y, mx - self.ref_x)

        goal_ex = {"circle": 0.30, "approach": 0.45, "tie": 0.6, "break": 0.5, "run": 0.95}[mode]
        self.excite += (goal_ex - self.excite) * min(1.0, 1.5 * dt)
        if self.r:
            self.r.excite = self.excite

        self._state = [
            Actor(self.a_look, ja, ax, ay, 0.0, face_a),
            Actor(self.b_look, jb, bx, by, 0.0, face_b),
            Actor(REF, poses.ref_idle(self.t * 0.25), self.ref_x, self.ref_y, 0.0, rf),
        ]

    def actors(self):
        return self._state

    def focus(self):
        return [(a.x, a.y, RS.MAT_H + a.z) for a in self._state[:2]]


def _parse(flag, default=None):
    if flag in sys.argv:
        i = sys.argv.index(flag)
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    return default


def run_headless(shots, out_prefix, size, bench_frames=0, big=False):
    ctx = moderngl.create_standalone_context(require=330)
    r = WrestlingRenderer(ctx, size=size)
    ch = Choreo(RED, BIG if big else BLUE, renderer=r)
    zoom = _parse("--zoom")
    director = CameraDirector(aspect=size[0] / size[1])
    director.snap(ch.focus())
    Path(out_prefix).parent.mkdir(parents=True, exist_ok=True)
    last = max(shots) if shots else bench_frames
    times = []
    for f in range(last + 1):
        ch.step(DT)
        r.update(DT)
        cam = director.update(DT, ch.focus())
        if zoom:
            cam.half_height = float(zoom)
        t0 = time.perf_counter()
        r.render(cam, ch.actors())
        if bench_frames:
            ctx.finish()
            times.append(time.perf_counter() - t0)
        if f in shots:
            surf = pygame.image.frombytes(r.read_pixels(), size, "RGB")
            surf = pygame.transform.flip(surf, False, True)
            path = f"{out_prefix}_{f:05d}.png"
            pygame.image.save(surf, path)
            print("saved", path)
    if times:
        times = times[30:] or times
        avg = sum(times) / len(times) * 1000.0
        worst = max(times) * 1000.0
        print(f"bench: {len(times)} frames  avg {avg:.2f} ms ({1000.0 / avg:.0f} fps)  worst {worst:.2f} ms")
    return times


def run_window(size, max_frames=0):
    pygame.init()
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE)
    pygame.display.set_mode(size, pygame.OPENGL | pygame.DOUBLEBUF)
    ctx = moderngl.create_context()
    r = WrestlingRenderer(ctx, size=size)
    ch = Choreo(renderer=r)
    director = CameraDirector(aspect=size[0] / size[1])
    director.snap(ch.focus())
    zoom_bias = 0.0
    clock = pygame.time.Clock()
    acc, frames, t_fps = 0.0, 0, time.perf_counter()
    running = True
    cam = director.cam
    while running:
        dt = clock.tick(144) / 1000.0
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT or (ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE):
                running = False
        keys = pygame.key.get_pressed()
        if keys[pygame.K_q]:
            cam.azimuth_deg -= 40.0 * dt
        if keys[pygame.K_e]:
            cam.azimuth_deg += 40.0 * dt
        if keys[pygame.K_EQUALS] or keys[pygame.K_KP_PLUS]:
            zoom_bias = max(-60.0, zoom_bias - 80.0 * dt)
        if keys[pygame.K_MINUS] or keys[pygame.K_KP_MINUS]:
            zoom_bias = min(220.0, zoom_bias + 80.0 * dt)
        acc += min(dt, 0.1)
        while acc >= DT:
            ch.step(DT)
            r.update(DT)
            cam = director.update(DT, ch.focus())
            acc -= DT
        cam.half_height = max(50.0, cam.half_height + zoom_bias)
        r.render(cam, ch.actors(), target=ctx.screen)
        cam.half_height -= zoom_bias
        pygame.display.flip()
        frames += 1
        if max_frames:
            max_frames -= 1
            if max_frames == 0:
                running = False
        now = time.perf_counter()
        if now - t_fps >= 1.0:
            pygame.display.set_caption(f"FPS:PW 3D  {frames / (now - t_fps):.0f} fps")
            frames, t_fps = 0, now
    pygame.quit()


def main():
    w, h = (int(v) for v in _parse("--size", "1280x720").split("x"))
    shots = _parse("--shots")
    bench = _parse("--bench")
    big = "--big" in sys.argv
    if shots or bench:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        pygame.init()
        run_headless([int(s) for s in shots.split(",")] if shots else [],
                     _parse("--out", "screenshots/3d/demo"), (w, h), int(bench or 0), big=big)
    else:
        run_window((w, h), int(_parse("--frames", "0")))


if __name__ == "__main__":
    main()
