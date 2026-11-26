"""Unified generator for all 5 remaining 16-frame animation packs across the 24-Legend roster:
  1. assets/<id>_combat16.png      (6 Punch + 6 Kick + 4 Stomp)
  2. assets/<id>_loco16.png        (8 Walk + 8 Run, 0px vertical jitter)
  3. assets/<id>_throws16.png      (Headbutt, Eye Rake, Chokehold, Atomic Drop, Hip Toss, Back Drop)
  4. assets/<id>_sell_taunt16.png  (Hit/Gut/Dizzy/Corner/Rope/4-Stage Get-Up/Taunts/Gold Belt Victory)
  5. assets/<id>_finisher16.png    (Bespoke 16-frame Signature Finisher for each Legend!)
"""

from __future__ import annotations

import argparse
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
ASSETS = os.path.join(ROOT, "assets")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import pygame

from combat_loco16_synth import synthesize_wrestler_combat16, synthesize_wrestler_loco16
from finisher16_synth import synthesize_wrestler_finisher16
from roster import ROSTER
from throws_sell16_synth import synthesize_wrestler_sell_taunt16, synthesize_wrestler_throws16

PILOT_IDS = ("hbk", "austin", "bret", "perfect")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--ids", nargs="+")
    args = parser.parse_args()

    pygame.init()
    pygame.display.set_mode((1, 1))

    targets = [e["id"] for e in ROSTER] if args.all else (list(args.ids) if args.ids else list(PILOT_IDS))
    for wid in targets:
        synthesize_wrestler_combat16(wid, ASSETS)
        synthesize_wrestler_loco16(wid, ASSETS)
        synthesize_wrestler_throws16(wid, ASSETS)
        synthesize_wrestler_sell_taunt16(wid, ASSETS)
        synthesize_wrestler_finisher16(wid, ASSETS)
        print(f"  [OK] {wid:10s} -> combat16 + loco16 + throws16 + sell_taunt16 + finisher16", flush=True)
    print(f"Completed all 5 packs ({len(targets) * 5} sheets) cleanly!")


if __name__ == "__main__":
    main()
