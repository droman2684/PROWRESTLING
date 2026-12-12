"""WRC15.2 Long runs: 20 full CPU-vs-CPU matches in the real game window, then a 10-year Federation soak.

    python tools/long_runs.py                         # writes docs/qa/wrc15_long_runs.json
    python tools/long_runs.py --jobs 2 --json out.json

The matches are playbot runs through the menus with presentation on (entrances watched briefly then
skipped, commentary, replays, the result screen): the 10 exhibition match types, the 5 multi-man
modes and 5 rule variants. Each runs in its own process with its saves in a temp folder
(FPSPW_USER_DIR), so the player's match records are untouched.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

MATCHES = ([f"exhibition:{m}" for m in ("singles", "tag", "rumble", "cage", "ladder", "nodq", "lms", "fca",
                                         "tables", "hiac")]
           + [f"multi:{m}" for m in ("triple", "fatal4", "chamber", "survivor", "wargames")]
           + [f"rules:{r}" for r in ("ko_only", "sub_only", "two_of_three", "iron_man", "finisher_start")])


def run_match(name: str, out: Path) -> dict:
    env = dict(os.environ, FPSPW_USER_DIR=tempfile.mkdtemp(prefix="longrun_user_"),
               FPSPW_ROSTER_DIR=tempfile.mkdtemp(prefix="longrun_roster_"), SDL_AUDIODRIVER="dummy",
               SDL_VIDEO_WINDOW_POS="-4000,40")
    env.pop("SDL_VIDEODRIVER", None)
    t0 = time.perf_counter()
    try:
        p = subprocess.run([sys.executable, str(ROOT / "tools" / "playbot.py"), "--one", name, "--out", str(out)],
                           capture_output=True, text=True, cwd=str(ROOT), env=env, timeout=1500)
        line = next((l for l in p.stdout.splitlines() if l.startswith("PLAYBOT_RESULT ")), None)
        res = json.loads(line[len("PLAYBOT_RESULT "):]) if line else {
            "ok": False, "error": f"exit {p.returncode}: {(p.stderr or p.stdout)[-1200:]}"}
    except subprocess.TimeoutExpired:
        res = {"ok": False, "error": "timed out (25 min)"}
    keep = ("ok", "error", "winner", "game_minutes", "reason", "rating", "victory_reason", "left_to")
    out_r = {k: res.get(k) for k in keep if k in res}
    out_r["match"] = name
    out_r["wall_s"] = round(time.perf_counter() - t0, 1)
    out_r["decided"] = bool(res.get("winner") or res.get("reason") or res.get("victory_reason"))
    return out_r


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--json", default=str(ROOT / "docs" / "qa" / "wrc15_long_runs.json"))
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--no-soak", action="store_true")
    a = ap.parse_args()
    from version import __version__
    out = Path(tempfile.mkdtemp(prefix="longrun_shots_"))
    names = [m for m in MATCHES if not a.only or any(w in m for w in a.only)]
    results = []
    with ThreadPoolExecutor(max(1, a.jobs)) as ex:
        for r in ex.map(lambda n: run_match(n, out), names):
            results.append(r)
            print(f"{'ok  ' if r.get('ok') and r['decided'] else 'FAIL'} {r['match']:24s} {r.get('winner')!s:22s} "
                  f"{r.get('game_minutes')!s:>6} min  {r.get('reason') or r.get('victory_reason')!s:12s} "
                  f"{r['wall_s']:6.1f}s  {r.get('error') or ''}", flush=True)
    soak = None
    if not a.no_soak:
        import fed_soak
        t0 = time.perf_counter()
        rep = fed_soak.soak(10)
        soak = {"shows": rep["shows"], "problems": rep["problems"][:20], "years": rep["years"],
                "secs": round(time.perf_counter() - t0, 1)}
        print(f"soak: {rep['shows']} shows, {len(rep['problems'])} problems, {soak['secs']} s")
    report = {"version": __version__, "date": time.strftime("%Y-%m-%d"), "matches": results, "soak": soak,
              "all_ok": all(r.get("ok") and r["decided"] for r in results) and (soak is None or not soak["problems"])}
    Path(a.json).parent.mkdir(parents=True, exist_ok=True)
    Path(a.json).write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    print(f"{sum(1 for r in results if r.get('ok') and r['decided'])}/{len(results)} matches decided; report {a.json}")
    return 0 if report["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
