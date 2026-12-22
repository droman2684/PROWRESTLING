"""WRC29 gate: the low TV camera.

  switch     F8's angle settles at 18 deg (TV) and back at 40 (CLASSIC); CLASSIC is the default; the choice is saved
  stands     in the TV view no fan stands between the camera and the ring; the far crowd is dimmer
  referee    he counts a pin from the far side of the pinned man (he hid it in the TV view)
  aiming     from a neutral stick a punch and a lock-up reach a man in all 12 directions (depth is hard to judge low)
"""
from __future__ import annotations

import math
import os
import random
import sys
import tempfile
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["FPSPW_FEEL"] = "CLASSIC"
os.environ["FPSPW_USER_DIR"] = tempfile.mkdtemp(prefix="wrc29_")       # never the player's settings
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def switch() -> None:
    from render3d import camera as C
    check(C.saved_angle() == "CLASSIC", "CLASSIC until the player chooses")
    d = C.CameraDirector(angle=C.saved_angle())
    pts = [(-20.0, 0.0, 0.0), (20.0, 0.0, 0.0)]
    d.snap(pts)
    check(abs(d.cam.elevation_deg - 40.0) < 0.01 and d.cam.tv == 0.0, "the classic view is as it was (40 deg)")
    zoom = C.save_zoom("MEDIUM")
    C.save_angle(d.cycle_angle())
    for _ in range(90):
        d.update(1 / 60, pts)
    check(abs(d.cam.elevation_deg - 18.0) < 0.3 and d.cam.tv == 1.0, f"TV settles at {d.cam.elevation_deg:.1f} deg in 1.5 s")
    check(C.saved_angle() == "TV" and C.saved_zoom() == zoom, "the angle is remembered, and the zoom with it")
    d.cycle_angle()
    for _ in range(90):
        d.update(1 / 60, pts)
    check(abs(d.cam.elevation_deg - 40.0) < 0.3 and d.cam.tv == 0.0, "and back")


def stands() -> None:
    import moderngl
    import numpy as np
    from render3d.camera import CameraDirector
    from render3d.renderer import WrestlingRenderer
    r = WrestlingRenderer(moderngl.create_standalone_context(require=330), size=(480, 270))
    r.excite = 0.0
    d = CameraDirector(angle="TV", zoom_preset="WIDE")
    d.snap([(0.0, 0.0, 0.0)])

    def frame(tv: float, crowd: bool = True):
        keep, d.cam.tv = r._crowd, tv
        signs = r.sign_count
        if not crowd:
            r._crowd, r.sign_count = None, 0
        r.render(d.cam, [])
        r._crowd, r.sign_count = keep, signs
        return np.flipud(np.frombuffer(r.read_pixels(), np.uint8).reshape(270, 480, 3)).astype(int)
    empty = frame(1.0, crowd=False)
    tv, plain = frame(1.0), frame(0.0)
    low = slice(200, 270)
    near_tv = float((np.abs(tv - empty)[low].max(2) > 12).mean())
    near_plain = float((np.abs(plain - empty)[low].max(2) > 12).mean())
    check(near_tv < 0.01 < near_plain, f"fans over the bottom of the picture: {near_tv * 100:.1f} % ({near_plain * 100:.0f} % without the TV view's clearing)")
    m = np.abs(plain - empty)[:80].max(2) > 25
    a, b = float(tv[:80][m].mean()), float(plain[:80][m].mean())
    check(a < 0.85 * b, f"the far crowd is dimmer ({a:.0f} against {b:.0f})")


def matches() -> None:
    import match_harness
    import numpy as np
    import play3d
    from referee import FAR_X, FAR_Y
    match_harness.setup()
    behind = []
    for a, b, seed in (("macho", "hogan", 4), ("bret", "rude", 6), ("austin", "rock", 21)):
        random.seed(seed)
        np.random.seed(seed)
        sim, sfx = play3d.make_match(a, b, seed, headless=True, mode="singles", cpu_only=True)
        for w in sim.wrestlers:
            w.control = "CPU"
        seen = None
        for _ in range(18000):
            sim.step_fixed_tick(sim.clock.tick + 1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
            sim.clock.tick += 1
            pin = sim.match.active_pin_or_sub()
            if pin is not None and pin.kind == "pin" and pin.pin_count >= 1 and pin is not seen:
                seen = pin
                behind.append(((sim.ref.x - pin.victim.x) * FAR_X + (sim.ref.y - pin.victim.y) * FAR_Y) / 2.75)
            if sim.match.is_victory:
                break
    good = sum(d > 0.0 for d in behind)
    check(len(behind) >= 4 and good >= 0.8 * len(behind), f"the referee counts from the far side in {good} of {len(behind)} pins")
    for btn, what in (("A", "a punch"), ("X", "a lock-up")):
        hits = 0
        for k in range(12):
            random.seed(3)
            sim, sfx = play3d.make_match("bret", "rude", 3, headless=True, mode="singles")
            p, o = sim.wrestlers[:2]
            p.control, o.control = "P1", "NONE"
            th = k * math.pi / 6
            p.x, p.y, o.x, o.y = 640.0, 360.0, 640.0 + math.cos(th) * 110.0, 360.0 + math.sin(th) * 110.0
            d0 = o.damage
            for t in range(70):
                if t == 25:
                    sim.handle_action(p, btn, 0.0, 0.0, sfx)
                sim.step_fixed_tick(sim.clock.tick + 1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
                sim.clock.tick += 1
                if o.damage > d0 or any(i.kind == "grapple" for i in sim.match.interactions):
                    hits += 1
                    break
        check(hits == 12, f"{what} from a neutral stick reaches him in {hits} of 12 directions")


def main() -> int:
    switch()
    stands()
    matches()
    print(f"\nWRC29 GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
