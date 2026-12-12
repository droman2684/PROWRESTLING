"""WRC2.6: headless 3D screenshots (and a render-time bench) of a match, set up as the game does.

Renders offscreen with a standalone OpenGL context (no window), after the same setup as
exhibition3d._setup (prototype rules, live legends), via play3d.run_headless.

Usage:
    python tools/shot3d.py --mode singles --p1 hogan --p2 undertaker --shots 120,600,1800
    python tools/shot3d.py --mode rumble --bench 900          # render-time stats over 900 frames
    python tools/shot3d.py --mode cage --shots 900 --out screenshots/3d/cage --size 1920x1080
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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mode", default="singles")
    ap.add_argument("--p1", default="hogan")
    ap.add_argument("--p2", default="undertaker")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--shots", default="", help="comma-separated tick numbers to save")
    ap.add_argument("--bench", type=int, default=0, help="frames to time (render only)")
    ap.add_argument("--out", default=str(ROOT / "screenshots" / "3d" / "shot"))
    ap.add_argument("--size", default="1280x720")
    ap.add_argument("--ring", default="wwf")
    ap.add_argument("--hud", action="store_true", help="draw the broadcast HUD on the shots")
    a = ap.parse_args()
    if not a.shots and not a.bench:
        ap.error("give --shots and/or --bench")
    import match_harness
    live = match_harness.setup()
    missing = [x for x in (a.p1, a.p2) if x not in live]
    if missing:
        print(f"no live model for {', '.join(missing)}")
        return 2
    import play3d
    w, h = (int(v) for v in a.size.split("x"))
    shots = [int(s) for s in a.shots.split(",") if s.strip()]
    play3d.run_headless(shots, a.out, (w, h), a.bench, a.p1, a.p2, a.seed, mode=a.mode,
                        cpu_p1=True, ring=a.ring, hud=a.hud)
    return 0


if __name__ == "__main__":
    sys.exit(main())
