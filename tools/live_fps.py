"""WRC14.2 Frame times in the real game window: an entrance and the match after it, at 1920x1080.

    python tools/live_fps.py                 # singles: full entrances, then 20 s of the match
    python tools/live_fps.py --json out.json

The game runs as the player sees it, driven by playbot through the menus. It logs each frame's work
(events, simulation, scene, render, HUD, up to the buffer swap; not the frame cap's sleep or the vsync
wait) to FPSPW_FRAME_LOG, and FPSPW_WINDOW opens the window at 1920x1080. tools/frame_budget.py
measures the match types offscreen; this adds the entrances, which only the game itself plays.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))
BUDGET_MS = 1000.0 / 60.0


def _scenario(match_s: float):
    import playbot as PB
    pg = PB._pg()

    def scenario(bot):
        yield from bot.at("main")
        yield from bot.click_action("main_tile", 0)
        yield from bot.at("select")
        yield from bot.click_action("ex_nav", "type")
        yield from bot.at("type")
        yield from bot.click_action("ex_pick_type", 0)
        yield from bot.at("ring")
        yield from bot.click_action("ex_pick_ring", 1, after=1)
        yield from bot.at("entrance", "match", seconds=30)
        yield from bot.at("match", seconds=240)           # two 30 s entrances play out in full (counted in 60ths; the window runs faster)
        yield from bot.wait_s(match_s)
        bot.result["ok"] = True
        yield ["quit"]
    return scenario


def pct(xs, q):
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, int(q * len(xs)))], 2) if xs else None


def run(match_s: float = 20.0, size: str = "1920x1080") -> dict:
    log = Path(tempfile.mkdtemp(prefix="live_fps_")) / "frames.json"
    os.environ["FPSPW_FRAME_LOG"] = str(log)
    os.environ["FPSPW_WINDOW"] = size
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    os.environ.setdefault("SDL_VIDEO_WINDOW_POS", "-4000,40")
    os.chdir(str(ROOT))
    import playbot as PB
    PB.SCENARIOS["live_fps"] = lambda: _scenario(match_s)
    res = PB.run_one("live_fps", log.parent)
    out = {"ok": bool(res.get("ok")), "error": res.get("error"), "size": size}
    if not log.exists():
        out["ok"] = False
        out["error"] = out["error"] or "no frame log"
        return out
    rows = json.loads(log.read_text(encoding="utf-8"))
    out["window"] = rows.get("window")
    for st in ("entrance", "match"):
        ms = [r[1] for r in rows["frames"] if r[0] == st][30:]        # skip the first frames of each
        out[st] = {"frames": len(ms), "p50": pct(ms, 0.5), "p95": pct(ms, 0.95), "p99": pct(ms, 0.99),
                   "worst": round(max(ms), 2) if ms else None,
                   "over_33ms": sum(1 for x in ms if x > 33.3)}
    allf = rows["frames"]
    out["worst_frames"] = sorted(((round(ms, 1), i, st) for i, (st, ms) in enumerate(allf)), reverse=True)[:5]
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seconds", type=float, default=20.0, help="seconds of the match after the entrances")
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    res = run(a.seconds, a.size)
    print(json.dumps(res))
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1), encoding="utf-8")
    ok = res["ok"] and all(res.get(s, {}).get("p95") is not None and res[s]["p95"] <= BUDGET_MS
                           for s in ("entrance", "match"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
