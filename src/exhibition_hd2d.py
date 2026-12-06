"""Dedicated Pure Hybrid HD-2D Launcher for Empire Sports Pro Wrestling.

Launches the full game (all 28 legends, all 8 match types, Title Ladder, Federation Mode,
Ratings, Movesets, Perpendicular Pins, Improved Rope Bounce-Offs) locked to instant-loading
single-atlas Hybrid HD-2D rendering inside the GPU ModernGL 3D Wrestling Stadium.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

os.environ["FPSPW_HYBRID_HD2D_ONLY"] = "1"

import exhibition3d

if __name__ == "__main__":
    exhibition3d.run()
