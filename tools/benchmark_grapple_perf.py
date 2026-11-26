"""Performance & First-Execution Latency Benchmark for 3-Tier Grapple System (2W & 6W).

Measures:
  1. Cached load latency for all 24 wrestlers (Low + Medium + High sidecar caches)
  2. First-execution latency (no runtime sprite synthesis stutter on first Powerbomb/Spinebuster/Neckbreaker)
  3. 60 Hz sim + 640x360 render frame pacing (p50, p95, p99, max ms) in 2-wrestler and 6-wrestler matches
     during active High-Damage grapple execution.
"""

from __future__ import annotations

import json
import os
import sys
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
ASSETS = os.path.join(ROOT, "assets")
OUT_PATH = os.path.join(ROOT, "research", "high_damage_grapple_v2", "perf_benchmark.json")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import pygame

pygame.init()
pygame.display.set_mode((1280, 720))

import main as gm
from roster import ROSTER
from sfx import SoundBank
from sprite_32bit import load_referee_32bit, load_single_wrestler_32bit


def _pct(vals: list[float], p: float) -> float:
    s = sorted(vals)
    idx = min(len(s) - 1, max(0, int(round((len(s) - 1) * p))))
    return round(s[idx], 3)


def _bench_match(sim: gm.MatchSimulation, sfx: SoundBank, fb32: pygame.Surface, roster_ids: list[str], mode: str) -> dict:
    sim.start_match({"roster_ids": roster_ids, "p2_is_human": True, "match_mode": mode}, sfx, seed=108)
    w1, w2 = sim.wrestlers[0], sim.wrestlers[1]
    w1.x, w1.y, w1.facing = 614.0, 386.0, "R"
    w2.x, w2.y, w2.facing = 666.0, 386.0, "L"
    w2.damage = 80.0

    # Measure first-execution latency across all 3 High-Damage moves
    first_exec_ms = {}
    all_step_ms: list[float] = []
    all_render_ms: list[float] = []
    all_total_ms: list[float] = []

    for btn, label in (("A", "POWERBOMB"), ("B", "SPINEBUSTER"), ("X", "SWINGING NECKBREAKER")):
        w1.x, w1.y, w1.z, w1.state, w1.pose_override = 614.0, 386.0, 0.0, "idle", None
        w2.x, w2.y, w2.z, w2.state, w2.pose_override = 666.0, 386.0, 0.0, "idle", None
        w2.damage = 80.0
        sim.match.interactions.clear()
        assert sim.match.try_grapple(w1, w2, sfx)
        it = sim.match.interactions[0]
        it._enter_choose(w1, w2)
        it.choose_guard = 0.0

        t0 = time.perf_counter()
        it.on_button(w1, btn, 0.0, 0.0, sfx, sim.match, callouts=sim.callouts)
        sim.step_fixed_tick(1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        sim.render_frame_32(fb32, interp_alpha=1.0)
        first_exec_ms[label] = round((time.perf_counter() - t0) * 1000.0, 3)

        for tk in range(2, 82):
            sim.hit_stop = 0.0
            ts = time.perf_counter()
            sim.step_fixed_tick(tk, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
            tr = time.perf_counter()
            sim.render_frame_32(fb32, interp_alpha=1.0)
            te = time.perf_counter()
            all_step_ms.append((tr - ts) * 1000.0)
            all_render_ms.append((te - tr) * 1000.0)
            all_total_ms.append((te - ts) * 1000.0)
            if it.done:
                break

    return {
        "wrestler_count": len(roster_ids),
        "frames_sampled": len(all_total_ms),
        "first_exec_ms": first_exec_ms,
        "sim_p50_ms": _pct(all_step_ms, 0.50),
        "sim_p95_ms": _pct(all_step_ms, 0.95),
        "sim_p99_ms": _pct(all_step_ms, 0.99),
        "render_p50_ms": _pct(all_render_ms, 0.50),
        "render_p95_ms": _pct(all_render_ms, 0.95),
        "render_p99_ms": _pct(all_render_ms, 0.99),
        "total_p50_ms": _pct(all_total_ms, 0.50),
        "total_p95_ms": _pct(all_total_ms, 0.95),
        "total_p99_ms": _pct(all_total_ms, 0.99),
        "total_max_ms": round(max(all_total_ms), 3),
        "budget_60hz_ms": 16.667,
        "within_60hz_budget": _pct(all_total_ms, 0.99) < 16.667,
    }


def main() -> None:
    t0 = time.perf_counter()
    ref_anims = load_referee_32bit(ASSETS)
    all_anims = {e["id"]: load_single_wrestler_32bit(ASSETS, e["id"]) for e in ROSTER}
    load_all_24_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    sfx = SoundBank()
    fb32 = pygame.Surface((640, 360))
    sim = gm.MatchSimulation(ASSETS, root_dir=ROOT, seed=108, solo_anims=all_anims, ref_anims=ref_anims, load_assets=True, fixed_seed=108)

    b2 = _bench_match(sim, sfx, fb32, ["bret", "hbk"], "SINGLES")
    b6 = _bench_match(sim, sfx, fb32, ["bret", "hbk", "hogan", "nash", "yokozuna", "perfect"], "ROYAL_RUMBLE")

    out = {
        "cached_load_all_24_ms": load_all_24_ms,
        "singles_2w": b2,
        "rumble_6w": b6,
    }
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
