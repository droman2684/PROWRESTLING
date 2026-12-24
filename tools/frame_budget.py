"""WRC14.1 Frame-time budget: whole frames of a CPU-vs-CPU match, timed the way the game spends them.

Each frame: the sim's fixed tick, the scene bridge, the 3D render at the chosen resolution, the broadcast
HUD drawn and composited, and a GPU finish, so the time is what a player waits for (no vsync).

    python tools/frame_budget.py                         # 1920x1080, singles / tag / rumble / hiac
    python tools/frame_budget.py --preset low --size 1280x720
    python tools/frame_budget.py --json out.json

Reports p50 / p95 / p99 / worst ms per mode, and exits non-zero when p95 is over --budget-ms (16.7).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
# without a real window SDL's raw-input pads leak ~600 window handles a second, and at 10,000 no GL context can be made
os.environ.setdefault("SDL_JOYSTICK_RAWINPUT", "0")

MODES = ("singles", "tag", "rumble", "hiac")
DT = 1.0 / 60.0


def measure(mode: str, size=(1920, 1080), frames: int = 900, preset: str = "high", seed: int = 4,
            warmup: int = 90, strict: bool = False) -> dict:
    """strict: finish the GPU every frame (CPU and GPU strictly in turn). Default: like the game, which
    flips without waiting, so the GPU draws one frame while the CPU builds the next; a frame's time is
    from its start to the next frame's start (the driver blocks the CPU when the GPU falls behind)."""
    import moderngl
    import pygame
    import play3d
    import graphics_preset as GP
    from render3d.camera import CameraDirector
    from render3d import sim_bridge as SB
    from render3d.broadcast3d import draw_broadcast_overlay
    import present_voice as PV

    pygame.init()
    import exhibition3d as EX
    EX._setup()                                   # prototype rules + live rigs, exactly as the game starts
    sim, sfx = play3d.make_match("hogan", "undertaker", seed, headless=True, mode=mode, rumble_size=20)
    for w in sim.wrestlers:
        w.control = "CPU"
    ctx = moderngl.create_standalone_context(require=330)
    r = GP.make_renderer(ctx, size, preset)
    director = CameraDirector(aspect=size[0] / size[1])
    director.snap(SB.focus_points(sim))
    hud = pygame.Surface((1280, 720), pygame.SRCALPHA)
    import cpu_speed
    cpu_speed.full_speed()                        # as the game does
    from render3d.fastmath import settle_gc
    settle_gc()                                   # as the game does when a match has been built
    times, sim_ms, render_ms, hud_ms = [], [], [], []
    still = (0.0, 0.0, False)
    for f in range(warmup + frames):
        t0 = time.perf_counter()
        sim.step_fixed_tick(sim.clock.tick + 1, still, still, sfx)
        sim.clock.tick += 1
        t1 = time.perf_counter()
        SB.feed_ropes(r.ropes, sim)
        r.update(DT)
        cam = director.update(DT, SB.focus_points(sim))
        cage, props = SB.scene_props(sim)
        acts, spr = SB.scene(sim, cam)
        r.render(SB.kicked_camera(cam), acts, cage=cage, props=props, sprites=spr, live=SB.take_live())
        t2 = time.perf_counter()
        hud.fill((0, 0, 0, 0))
        draw_broadcast_overlay(hud, sim, f * DT, commentary_enabled=True)
        PV.tick(sim, None, DT)
        PV.draw(hud, sim)
        r.draw_overlay(GP.overlay_for(hud, r.size))
        if strict:
            ctx.finish()
        # else: no wait, as the game's flip (the driver blocks this thread itself when the GPU falls 2-3
        # frames behind, which then shows in these times)
        t3 = time.perf_counter()
        if f >= warmup:
            times.append((t3 - t0) * 1000.0)
            sim_ms.append((t1 - t0) * 1000.0)
            render_ms.append((t2 - t1) * 1000.0)
            hud_ms.append((t3 - t2) * 1000.0)
        if getattr(sim.match, "is_victory", False) and f > warmup + 60:
            break
    t_fin = time.perf_counter()
    ctx.finish()                                  # the GPU's backlog counts too (in the average)
    backlog_ms = (time.perf_counter() - t_fin) * 1000.0
    ctx.release()

    def pct(v, q):
        s = sorted(v)
        return round(s[min(len(s) - 1, int(q * len(s)))], 2)
    return {"mode": mode, "size": list(size), "preset": preset, "frames": len(times),
            "p50": pct(times, 0.50), "p95": pct(times, 0.95), "p99": pct(times, 0.99), "worst": round(max(times), 2),
            "avg_fps": round(1000.0 / ((sum(times) + backlog_ms) / len(times)), 1),
            "sim_p95": pct(sim_ms, 0.95), "render_p95": pct(render_ms, 0.95), "hud_p95": pct(hud_ms, 0.95)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--modes", default=",".join(MODES))
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--frames", type=int, default=900)
    ap.add_argument("--preset", default="high")
    ap.add_argument("--budget-ms", type=float, default=16.7)
    ap.add_argument("--json", default=None)
    ap.add_argument("--strict", action="store_true", help="finish the GPU every frame (no CPU/GPU overlap)")
    a = ap.parse_args()
    size = tuple(int(x) for x in a.size.lower().split("x"))
    out = []
    for m in a.modes.split(","):
        res = measure(m, size, a.frames, a.preset, strict=a.strict)
        out.append(res)
        flag = "ok " if res["p95"] <= a.budget_ms else "OVER"
        print(f"{flag} {m:8s} {size[0]}x{size[1]} {a.preset:5s}  p50 {res['p50']:6.2f}  p95 {res['p95']:6.2f}  "
              f"p99 {res['p99']:6.2f}  worst {res['worst']:6.2f} ms  ({res['avg_fps']} fps avg; "
              f"sim {res['sim_p95']}  render {res['render_p95']}  hud {res['hud_p95']})")
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1), encoding="utf-8")
    return 0 if all(r["p95"] <= a.budget_ms for r in out) else 1


if __name__ == "__main__":
    sys.exit(main())
