"""WRC8.1: camera occlusion audit. How much of the wrestlers the cage hides, per match type.

For each match type a seeded CPU match plays headless under the game's camera director; every
`--every` ticks the frame is drawn three ways at a small size:

  actors only, on two clear colours  ->  the wrestlers' pixel mask (where the two agree)
  the full scene with the cage       ->  A
  the full scene, the cage casting shadows but not drawn  ->  B

An actor pixel that differs between A and B is hidden behind a cage bar. Match types without a
cage report 0 by construction (the audit still runs them, so a new wall would show up).

Usage:
    python tools/occlusion_audit.py                      # all 15 match types
    python tools/occlusion_audit.py --modes cage hiac --ticks 3600 --every 30
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT / "tools"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

DIFF = 40          # summed RGB change that counts as hidden


def audit_mode(mode: str, ticks: int = 2400, every: int = 40, size=(640, 360), seed: int = 7, r=None, ctx=None):
    import numpy as np
    import play3d
    from render3d.camera import CameraDirector
    from render3d import sim_bridge as SB

    sim, sfx = play3d.make_match("hogan", "undertaker", seed, headless=True, mode=mode)
    for w in sim.wrestlers:
        if w.control == "P1":
            w.control = "CPU"
    director = CameraDirector(aspect=size[0] / size[1])
    director.snap(SB.focus_points(sim))
    w_, h_ = size

    def grab():
        return np.frombuffer(r.read_pixels(), dtype=np.uint8).reshape(h_, w_, 3).astype(np.int16)

    frames, worst, hidden_sum, actor_sum, cage_px = 0, 0.0, 0, 0, 0.0
    for f in range(ticks):
        sim.step_fixed_tick(sim.clock.tick + 1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        sim.clock.tick += 1
        SB.feed_ropes(r.ropes, sim)
        r.update(play3d.DT)
        cam = director.update(play3d.DT, SB.focus_points(sim))
        if sim.match.is_victory:
            break
        if f % every or f < 60:
            continue
        cage, props = SB.scene_props(sim)
        acts, spr = SB.scene(sim, cam)
        live = SB.take_live()
        kc = SB.kicked_camera(cam)
        wrestlers = [a for a in acts if getattr(a.look, "build", "") != "referee"]
        live_w = [it for it in live if it.get("legend") != "referee"]
        r.render(kc, wrestlers, draw_world=False, clear=(1.0, 0.0, 1.0, 1.0), live=live_w)
        m1 = grab()
        r.render(kc, wrestlers, draw_world=False, clear=(0.0, 1.0, 0.0, 1.0), live=live_w)
        m2 = grab()
        mask = np.abs(m1 - m2).sum(axis=2) < 6
        n = int(mask.sum())
        if n < 50:
            continue
        hidden = 0
        if cage:
            r.render(kc, acts, cage=cage, props=props, sprites=spr, live=live)
            A = grab()
            r.cage_in_view = False          # same cage shadows, no cage in the picture
            r.render(kc, acts, cage=cage, props=props, sprites=spr, live=live)
            r.cage_in_view = True
            B = grab()
            diff = np.abs(A - B).sum(axis=2) > DIFF
            hidden = int((mask & diff).sum())
            cage_px += float((diff & ~mask).mean())
        frames += 1
        hidden_sum += hidden
        actor_sum += n
        if cage and hidden / n > worst and os.environ.get("OCC_DUMP"):
            import pygame
            img = A.astype(np.uint8).copy()
            hm = mask & (np.abs(A - B).sum(axis=2) > DIFF)
            img[hm] = (255, 0, 255)
            surf = pygame.image.frombytes(img[::-1].tobytes(), (w_, h_), "RGB")
            pygame.image.save(surf, os.path.join(os.environ["OCC_DUMP"], f"worst_{mode}.png"))
        worst = max(worst, hidden / n)
    return {"mode": mode, "frames": frames, "hidden": hidden_sum / max(1, actor_sum), "worst": worst,
            "cage_px": cage_px / max(1, frames)}


def make_renderer(size=(640, 360)):
    import moderngl
    import pygame
    from render3d.renderer import WrestlingRenderer
    pygame.init()
    ctx = moderngl.create_standalone_context(require=330)
    r = WrestlingRenderer(ctx, size=size)
    r.set_ring_theme("wwf")
    return r, ctx


def main() -> int:
    import match_harness
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--modes", nargs="*", default=list(match_harness.EXHIBITION_MODES + match_harness.MULTI_MAN_MODES))
    ap.add_argument("--ticks", type=int, default=2400)
    ap.add_argument("--every", type=int, default=40)
    a = ap.parse_args()
    match_harness.setup()
    r, ctx = make_renderer()
    for m in a.modes:
        res = audit_mode(m, a.ticks, a.every, r=r, ctx=ctx)
        print(f"{m:10s} frames {res['frames']:3d}  hidden {res['hidden'] * 100:5.2f} %  worst frame {res['worst'] * 100:5.1f} %  cage on screen {res['cage_px'] * 100:4.1f} %")
    return 0


if __name__ == "__main__":
    sys.exit(main())
