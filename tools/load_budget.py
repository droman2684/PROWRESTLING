"""WRC14.5 Cold-start and load budgets, measured on the real game loop (playbot drives it).

  cold start   process start -> the title screen's first frame
  match load   START MATCH pressed -> the entrance's first frame (the arena, both rigs, audio)
  to the bell  START MATCH -> the match's first frame (entrances skipped)

    python tools/load_budget.py                 # the dev tree (src/exhibition3d.py)
    python tools/load_budget.py --exe dist/EmpireProWrestling/EmpireProWrestling.exe   # cold start only
    python tools/load_budget.py --json out.json

Budgets (WRC14.5): cold start 8 s with a warm menu cache, match load 4 s.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUDGET = {"cold_start_s": 8.0, "match_load_s": 4.0}
T0 = time.perf_counter()


def _scenario():
    import playbot as PB
    pg = PB._pg()

    def scenario(bot):
        bot.result["cold_start_s"] = round(time.perf_counter() - T0, 2)
        yield from bot.at("main")
        yield from bot.click_action("main_tile", 0)
        yield from bot.at("select")
        yield from bot.click_action("ex_nav", "type")
        yield from bot.at("type")
        yield from bot.click_action("ex_pick_type", 0)
        yield from bot.at("ring")
        t_go = time.perf_counter()
        yield from bot.click_action("ex_pick_ring", 1, after=1)
        yield from bot.at("entrance", "match", seconds=30)
        bot.result["match_load_s"] = round(time.perf_counter() - t_go, 2)
        yield [pg.K_ESCAPE]
        yield from bot.at("match", seconds=20)
        bot.result["to_bell_s"] = round(time.perf_counter() - t_go, 2)
        bot.result["ok"] = True
        yield ["quit"]
    return scenario


def run_dev() -> dict:
    sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "src")]
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    os.environ.setdefault("SDL_VIDEO_WINDOW_POS", "-4000,40")
    os.chdir(str(ROOT))
    import playbot as PB
    PB.SCENARIOS["load_budget"] = _scenario
    res = PB.run_one("load_budget", Path(os.environ.get("TEMP", ".")) / "load_budget")
    return {k: res.get(k) for k in ("ok", "error", "cold_start_s", "match_load_s", "to_bell_s")}


def run_exe(exe: str) -> dict:
    """The packaged game: time to its first title-screen frame (it writes a marker with FPSPW_READY_FILE)."""
    exe = str(Path(exe).resolve())
    marker = Path(os.environ.get("TEMP", ".")) / "fpspw_ready.txt"
    marker.unlink(missing_ok=True)
    env = dict(os.environ, FPSPW_READY_FILE=str(marker), SDL_AUDIODRIVER="dummy", SDL_VIDEO_WINDOW_POS="-4000,40")
    t0 = time.perf_counter()
    p = subprocess.Popen([exe], env=env, cwd=str(Path(exe).parent))
    try:
        while time.perf_counter() - t0 < 120:
            if marker.exists():
                return {"ok": True, "cold_start_s": round(time.perf_counter() - t0, 2)}
            if p.poll() is not None:
                return {"ok": False, "error": f"exited with {p.returncode}"}
            time.sleep(0.05)
        return {"ok": False, "error": "no title screen in 120 s"}
    finally:
        p.kill()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--exe", default=None)
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    res = run_exe(a.exe) if a.exe else run_dev()
    over = [k for k, b in BUDGET.items() if res.get(k) is not None and res[k] > b]
    res["over_budget"] = over
    print(json.dumps(res))
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1), encoding="utf-8")
    return 0 if res.get("ok") and not over else 1


if __name__ == "__main__":
    sys.exit(main())
