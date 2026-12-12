"""WRC11 gate, part 2: a pad bot and a keyboard-and-mouse bot each play a match from the title screen
to the result (tools/playbot.py scenarios pad_match and kbm_match, each in its own game process).

pad_match: a virtual controller only: D-pad and A through the menus, the stick and face buttons in the
match (it walks P1 at the opponent and fights), B off the result. kbm_match: the menus by mouse clicks,
the match on the keyboard (held WASD, the move keys from controls.json), the result screen's button by
mouse. Each must reach a decided match with P1 landing offence, and leave the result to a menu.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable

RUNNER = r'''
import json, os, sys
sys.path[:0] = [sys.argv[3] + "/tools", sys.argv[3] + "/src"]
os.environ["SDL_AUDIODRIVER"] = "dummy"
import playbot as PB
from pathlib import Path
r = PB.run_one(sys.argv[1], Path(sys.argv[2]))
r.pop("seen", None)
print("RESULT " + json.dumps(r, default=str))
'''


def _run(name: str, out: Path) -> dict:
    env = dict(os.environ, SDL_AUDIODRIVER="dummy")
    env.pop("SDL_VIDEODRIVER", None)       # the game needs a real (off-screen) OpenGL window, like playbot
    p = subprocess.run([PY, "-c", RUNNER, name, str(out), str(ROOT)], cwd=str(ROOT), env=env,
                       capture_output=True, text=True, timeout=800)
    line = next((ln for ln in p.stdout.splitlines() if ln.startswith("RESULT ")), None)
    if line is None:
        raise AssertionError(f"{name}: no result (exit {p.returncode})\n{p.stdout[-2000:]}\n{p.stderr[-3000:]}")
    return json.loads(line[7:])


def test_bots_play_a_match():
    out = Path(tempfile.mkdtemp(prefix="wrc11_bots_"))
    with ThreadPoolExecutor(2) as ex:
        res = dict(zip(("pad_match", "kbm_match"), ex.map(lambda n: _run(n, out), ("pad_match", "kbm_match"))))
    for name, r in res.items():
        print(name, {k: r.get(k) for k in ("ok", "winner", "p1_won", "foe_damage", "left_to", "wall_s",
                                            "axis_polls", "rumbles", "result_buttons")})
        assert r.get("ok"), f"{name}: {r.get('error')}\n" + "\n".join(r.get("log", []))
        assert r.get("winner"), f"{name}: no winner"
        assert float(r.get("foe_damage") or 0.0) > 0.0, f"{name}: P1 never landed anything (inputs not reaching the match)"
        assert r.get("left_to") in ("select", "main"), f"{name}: left the result to {r.get('left_to')}"
    pad = res["pad_match"]
    assert int(pad.get("axis_polls") or 0) > 1000, "the match never read the controller's stick"
    assert int(pad.get("rumbles") or 0) > 0, "no rumble on a whole match of impacts"
    assert res["kbm_match"].get("result_buttons") == ["after_ok", "after_back"]


if __name__ == "__main__":
    test_bots_play_a_match()
    print("WRC11 part 2 passed")
