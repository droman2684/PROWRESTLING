"""WRC14 performance gate (serial: run alone, timings would suffer under the parallel batch).

14.1 / 14.2: the full frame (simulation, scene, render, broadcast HUD, composite) at 1920x1080 on the
HIGH preset holds 60 fps: the 95th-percentile frame is under 16.7 ms in a singles match, a tag match,
a Fatal 4-Way and a Survivor Series (8 live bodies, 6 on the aprons).
14.2 in the game window at 1920x1080 (tools/live_fps.py): the entrances and the match after them hold
     the budget too (p95 work per frame), and no frame of either stalls 100 ms (wrestlers' textures are
     decoded ahead, not on their first frame).
14.5: cold start (to the first title frame), match load and the time to the bell are within budget.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT / "tools"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

BUDGET_MS = 1000.0 / 60.0
MODES = ("singles", "tag", "fatal4", "survivor")


def test_frame_budget():
    import frame_budget as FB
    bad = []
    for mode in MODES:
        res = FB.measure(mode, (1920, 1080), frames=480, preset="high")
        print(f"  {mode:9s} p50 {res['p50']:6.2f}  p95 {res['p95']:6.2f}  p99 {res['p99']:6.2f}  "
              f"avg {res['avg_fps']:6.1f} fps")
        if res["p95"] > BUDGET_MS:
            bad.append((mode, res["p95"]))
    assert not bad, f"over the 60 fps budget at 1080p (p95 ms): {bad}"
    print("frame budget OK")


def test_load_budget():
    import json
    import subprocess
    import load_budget as LB
    env = dict(os.environ)
    env.pop("SDL_VIDEODRIVER", None)              # the game needs a real GL window (the runner sets dummy)
    p = subprocess.run([sys.executable, str(ROOT / "tools" / "load_budget.py")], cwd=str(ROOT), env=env,
                       capture_output=True, text=True, timeout=300)
    line = next((l for l in p.stdout.splitlines() if l.startswith("{")), None)
    assert line, p.stdout[-1500:] + p.stderr[-1500:]
    res = json.loads(line)
    print("  ", res)
    assert res.get("ok"), res
    for k, b in LB.BUDGET.items():
        assert res.get(k) is not None and res[k] <= b, f"{k} {res.get(k)} s over its {b} s budget"
    print("load budget OK")


def test_live_window():
    import json
    import subprocess
    env = dict(os.environ)
    env.pop("SDL_VIDEODRIVER", None)
    p = subprocess.run([sys.executable, str(ROOT / "tools" / "live_fps.py"), "--seconds", "15"], cwd=str(ROOT),
                       env=env, capture_output=True, text=True, timeout=400)
    line = next((l for l in p.stdout.splitlines() if l.startswith("{")), None)
    assert line, p.stdout[-1500:] + p.stderr[-1500:]
    res = json.loads(line)
    print("  ", {k: res.get(k) for k in ("window", "entrance", "match")})
    assert res["ok"], res.get("error")
    for st in ("entrance", "match"):
        r = res[st]
        assert r["frames"] > 300, (st, r)
        assert r["p95"] <= BUDGET_MS, f"{st}: p95 {r['p95']} ms over budget"
        assert r["worst"] < 100.0, f"{st}: a {r['worst']} ms stall"
    print("live window OK")


if __name__ == "__main__":
    test_load_budget()            # first: it runs the game itself (playbot), before this process sets up GL
    test_live_window()
    test_frame_budget()
    print("WRC14 perf passed")
