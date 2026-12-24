"""WRC40 gate: the frame-time savings change nothing that is drawn.

The fast vector helpers give numpy's numbers to the bit, the HUD's remembered text is the text as it would be
drawn afresh, and the match-start clean-up frees the last match and leaves the collector on."""
from __future__ import annotations

import gc
import os
import sys
import weakref
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import pygame

FAILS: list[str] = []


def check(ok: bool, msg: str) -> None:
    print(("  PASS " if ok else "  FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


def maths() -> None:
    from render3d import fastmath as F
    from render3d import live_rig as L
    rng = np.random.default_rng(40)
    A, B = rng.normal(0.0, 30.0, (4000, 3)), rng.normal(0.0, 30.0, (4000, 3))
    check(all(F.vlen(a) == np.linalg.norm(a) for a in A), "maths: vector lengths are numpy's to the bit")
    check(all((F.cross3(a, b) == np.cross(a, b)).all() for a, b in zip(A, B)), "maths: cross products are numpy's to the bit")
    M = rng.normal(0.0, 2.0, (500, 3, 3))
    check(all((F.cols(m) == np.linalg.norm(m, axis=0)).all() for m in M), "maths: column lengths are numpy's to the bit")
    check(F.vlen([3.0, 4.0]) == 5.0, "maths: a list works too")
    four, small = np.arange(4.0), np.array((1.0, 2.0, 3.0), np.float32)
    check(tuple(L._xyz(A[0])) == tuple(A[0]) and tuple(L._xyz(four)) == (0.0, 1.0, 2.0)
          and tuple(L._xyz(small)) == (1.0, 2.0, 3.0) and tuple(L._xyz((1, 2, 3))) == (1.0, 2.0, 3.0),
          "maths: the first three numbers of an array, a longer one, or a tuple")


def text() -> None:
    from render3d import studio_ui as UI
    pygame.init()

    def draw(col, s="HULK HOGAN 54%"):
        im = pygame.Surface((300, 60), pygame.SRCALPHA)
        UI.text(im, 10, 10, s, 24, col)
        return pygame.image.tobytes(im, "RGBA")
    UI._TEXT.clear()
    first = draw((255, 224, 64))
    check(len(UI._TEXT) == 1 and draw((255, 224, 64)) == first, "text: a remembered label is the same picture")
    check(draw((255, 64, 64)) != first and draw((255, 224, 64), "HULK HOGAN 55%") != first, "text: a new colour or number is drawn anew")
    for i in range(2000):
        draw((255, 255, 255), str(i))
    check(len(UI._TEXT) <= 600, f"text: the store stays small ({len(UI._TEXT)})")
    check(UI.text_w("ABC", 20) == UI.font(20, "Bold").size("ABC")[0] == UI.text_w("ABC", 20), "text: widths agree")


def cleanup() -> None:
    from render3d.fastmath import settle_gc

    class Match:
        pass
    m = Match()
    m.me = m                                       # a loop, as a match's objects have
    ref = weakref.ref(m)
    settle_gc()
    del m
    settle_gc()
    check(ref() is None, "clean-up: the last match's memory is freed when the next one starts")
    check(gc.isenabled() and gc.get_freeze_count() > 0, "clean-up: the collector stays on, and skips what was loaded")
    gc.unfreeze()
    src = (ROOT / "src" / "exhibition3d.py").read_text(encoding="utf-8")
    check("settle_gc()" in src, "clean-up: the game does it for each match")


def textures() -> None:
    import threading
    import time
    from render3d import live_rig as L
    calls, orig = [], L._attire_texture

    def slow(legend):
        calls.append(legend)
        time.sleep(0.2)
        return pygame.Surface((4, 4), pygame.SRCALPHA)
    L._attire_texture = slow
    try:
        t = L.prefetch_textures(["referee"])
        time.sleep(0.05)
        key, val = L._decode_texture("referee")                 # the first frame that shows him
        t.join()
        check(calls == ["referee"] and val is not None, "textures: one under way is waited for, not started again")
        L._TEX_READY.pop(key, None)
        ts = [threading.Thread(target=L._decode_texture, args=("referee", True)) for _ in range(4)]
        [x.start() for x in ts]
        [x.join() for x in ts]
        check(len(calls) == 2 and not L._TEX_BUSY, "textures: four loads ahead at once make one")

        def broken(legend):
            raise OSError("no file")
        L._TEX_READY.pop(key, None)
        L._attire_texture = broken
        L.prefetch_textures(["referee"]).join()
        L._attire_texture = slow
        check(L._decode_texture("referee")[1] is not None and not L._TEX_BUSY, "textures: a failed load does not block the next")
    finally:
        L._attire_texture = orig
        L._TEX_READY.clear()


def speed() -> None:
    import cpu_speed
    ok = cpu_speed.full_speed()
    check(ok or sys.platform != "win32", "speed: Windows accepts the request to run at full speed")
    for p in ("src/exhibition3d.py", "tools/frame_budget.py"):
        check("cpu_speed.full_speed()" in (ROOT / p).read_text(encoding="utf-8"), f"speed: {p} asks for it")


def main() -> int:
    speed()
    maths()
    textures()
    text()
    cleanup()
    print(f"WRC40 GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
