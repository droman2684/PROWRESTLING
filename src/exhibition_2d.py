"""Empire Sports Pro Wrestling — Pure 2D HD WrestleFest Arcade Edition.

Launches the full game (all 28 legends, all 8 match modes, Title Ladder, Federation Mode,
6 pre-rendered 3D-lit stadiums with live cheering fans & spring-physics 2D ropes) in
Pure 2D Pygame mode — zero OpenGL dependency, <0.5s match load, locked 60 FPS!
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ["FPSPW_PURE_2D"] = "1"

_SRC_DIR = Path(__file__).resolve().parent
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))


def main() -> None:
    import exhibition3d

    mf = 0
    if "--feel" in sys.argv:
        os.environ["FPSPW_FEEL"] = sys.argv[sys.argv.index("--feel") + 1]
    if "--frames" in sys.argv:
        mf = int(sys.argv[sys.argv.index("--frames") + 1])

    smoke_script = None
    if "--smoke-match" in sys.argv:
        import pygame as _pg
        smoke_script = [
            (5, _pg.K_RETURN),    # Main -> Exhibition Select
            (10, _pg.K_RETURN),   # Pick P1
            (15, _pg.K_RETURN),   # Pick CPU -> Match Type
            (20, _pg.K_RETURN),   # Regular Match -> Ring Select
            (25, _pg.K_RETURN),   # WWF Ring -> Start Animated 2D Ring Entrance!
            (45, _pg.K_ESCAPE),   # Skip Entrances -> Live Pure 2D Match!
        ]
        mf = max(mf, 90)

    exhibition3d.run(
        max_frames=mf,
        script=smoke_script,
        start_in_ladder="--ladder" in sys.argv,
        smoke_check=smoke_script is not None,
        smoke_frame=(sys.argv[sys.argv.index("--smoke-frame") + 1]
                     if "--smoke-frame" in sys.argv else None),
    )


if __name__ == "__main__":
    main()
