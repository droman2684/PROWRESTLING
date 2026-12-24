"""WRC44.1: work out every wrestler's rounder, closing hands ahead of time (render3d.hands), so that neither a
match nor the installed game has to. Run it before a release build; it skips what is up to date.

    .venv\\Scripts\\python tools\\bake_hands.py
"""
from __future__ import annotations

import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def one(name: str) -> str:
    from render3d.live_rig import LiveRig
    t = time.time()
    v, i = LiveRig(name).drawn_mesh()
    return f"{name:12s} {len(v):6d} points {len(i) // 3:6d} triangles  {time.time() - t:.1f} s"


def main() -> int:
    names = [p.stem for p in sorted((ROOT / "build" / "live").glob("*.npz"))]
    with ProcessPoolExecutor(max(2, min(6, (os.cpu_count() or 4) // 2))) as ex:
        for line in ex.map(one, names):
            print(line, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
