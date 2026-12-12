"""WRC15.4 Playtest every mode on a controller and on keyboard and mouse, in the real game window.

    python tools/playtest.py                  # all 8 runs, each in its own process
    python tools/playtest.py career:pad       # one
    python tools/playtest.py --json out.json

Modes: exhibition, career, ladder (Title Ladder), federation. Inputs:
  pad  the whole run on the (virtual) controller: D-pad and A / B / LB / RB through the menus, the
       stick and face buttons in the match. No mouse, no keyboard.
  kbm  the menus by mouse (keys where a screen has no button), the match on the keyboard.
Each run goes from the title screen into the mode, plays one match as the player to a result, and
gets back to the mode's menus. Saves go to a temp folder (FPSPW_USER_DIR): the player's are untouched.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

MODES = ("exhibition", "career", "ladder", "federation")
INPUTS = ("pad", "kbm")
TILE = {"exhibition": 0, "career": 1, "ladder": 2, "federation": 3}
HUBS = {"exhibition": ("select", "type", "ring", "main"), "career": ("career_hub", "career_recap", "career_dilemma"),
        "ladder": ("ladder_hub", "ladder_champ", "ladder_select"), "federation": ("fed_hub",)}


def _pad_nav(bot, var, target, hat, tries=24):
    for _ in range(tries):
        if int(bot.L.get(var, -999)) == target:
            return
        yield [("hat", *hat)]
        yield from bot.wait(5)
        yield [("hat", 0, 0)]
        yield from bot.wait(2)


def _pad_actor(bot, pad):
    import playbot as PB
    moves = []

    def act(i, live):
        if i == "skip":
            yield [("joy", 1)]
            return
        if not moves:
            moves.extend(bot.sim.bindings.gamepad[a] for a in ("A", "X", "B", "Y"))
        sx, sy, dist = PB._toward_opponent(bot)
        pad.axes[0], pad.axes[1] = (sx, sy) if dist > 34 else (0.0, 0.0)
        yield [("joy", moves[(i // 6) % len(moves)])] if dist < 150 and i % 6 == 0 else []
    return act


def _kbd_actor(bot):
    import playbot as PB
    pg = PB._pg()
    moves = []

    def act(i, live):
        if i == "skip":
            yield [pg.K_ESCAPE]
            return
        if not moves:
            moves.extend(bot.sim.bindings.p1_keys[a][0] for a in ("A", "X", "B", "Y"))
        sx, sy, dist = PB._toward_opponent(bot)
        held = set()
        if dist > 34:
            if sx > 0.38: held.add(pg.K_d)
            if sx < -0.38: held.add(pg.K_a)
            if sy > 0.38: held.add(pg.K_s)
            if sy < -0.38: held.add(pg.K_w)
        out = [("hold", held)]
        if dist < 150 and i % 6 == 0:
            out.append(moves[(i // 6) % len(moves)])
        yield out
    return act


def playtest(mode: str, inp: str):
    import playbot as PB

    def scenario(bot):
        pg = PB._pg()
        pad = None
        if inp == "pad":
            pad = PB.VirtualPad()
            yield [("pad", pad)]
        yield from bot.wait(30)
        yield from bot.at("main", seconds=20)
        tile = TILE[mode]
        mouse_used = []

        def ok():
            return bot.press(("joy", 0), after=12) if inp == "pad" else bot.press(pg.K_RETURN, after=12)

        # --- into the mode -------------------------------------------------------------------------
        if inp == "pad":
            yield from _pad_nav(bot, "main_cursor", tile, (0, -1))
            yield from ok()
        else:
            yield from bot.click_action("main_tile", tile, after=15)
        if mode == "exhibition":
            yield from bot.at("select")
            if inp == "pad":
                yield from ok()
                yield from ok()
                yield from bot.at("type")
                yield from ok()
                yield from bot.at("ring")
                yield from ok()
            else:
                yield from bot.click_action("ex_nav", "type")
                yield from bot.at("type")
                yield from bot.click_action("ex_pick_type", 0)
                yield from bot.at("ring")
                yield from bot.click_action("ex_pick_ring", 1)
        elif mode == "career":
            yield from bot.at("career_slots")
            if inp == "pad":
                yield from ok()                                   # slot 1 is empty: create a wrestler
                yield from bot.at("career_new_caw", "career_hub", "career_dilemma")
                if bot.state == "career_new_caw":
                    yield from ok()
            else:
                yield from bot.click_action("career_new_legend", 1)
                yield from bot.click_action("career_legend_pick", 0)
                yield from bot.click_action("career_legend_confirm")
            yield from bot.at("career_hub", "career_dilemma")
            if bot.state == "career_dilemma":
                yield from (ok() if inp == "pad" else bot.click_action("career_dilemma_choice", 0))
            yield from bot.at("career_hub")
            if inp == "pad":
                yield from ok()                                   # the hub's first tab: play the match
            else:
                yield from bot.click_action("career_tab", 0)
                yield from bot.click_action("career_play_match", after=20)
        elif mode == "ladder":
            yield from bot.at("ladder_select", "ladder_hub", "ladder_champ")
            if bot.state != "ladder_select":
                if inp == "pad":
                    yield from _pad_nav(bot, "hub_cursor", 1, (1, 0))
                yield from ok()
            yield from bot.at("ladder_select")
            yield from ok()                                       # (kbm: the keyboard picks the wrestler)
            yield from bot.at("ladder_hub", "ladder_champ")
            if inp == "pad":
                yield from _pad_nav(bot, "hub_cursor", 0, (1, 0))
            else:
                yield from bot.cursor_to("hub_cursor", 0, pg.K_RIGHT)
            yield from ok()
            yield from bot.at("ring")
            yield from (ok() if inp == "pad" else bot.click_action("ex_pick_ring", 1))
        elif mode == "federation":
            yield from bot.at("fed_hub")
            st = bot.L["fed_store"].ensure_active()
            if not st.card or all(m.played for m in st.card):
                if inp == "pad":
                    yield from bot.press(("joy", 5), after=12)    # RB: auto-book
                else:
                    yield from bot.click_action("fed_autobook", after=12)
            st = bot.L["fed_store"].ensure_active()
            slot = next(i for i, m in enumerate(st.card) if not m.played and m.mode in ("singles", "regular", ""))\
                if any(not m.played and m.mode in ("singles", "regular", "") for m in st.card) else\
                next(i for i, m in enumerate(st.card) if not m.played)
            if inp == "pad":
                yield from _pad_nav(bot, "fed_slot_cursor", slot, (0, -1), tries=40)
                yield from ok()
            else:
                yield from bot.click_action("fed_select_slot", slot, after=8)
                yield from bot.click_action("fed_play1", after=15)
        bot.note(f"{mode}/{inp}: into the match from '{bot.state}'")

        # --- the match, as the player --------------------------------------------------------------
        act = _pad_actor(bot, pad) if inp == "pad" else _kbd_actor(bot)
        yield from PB._play_to_result(bot, act, cap_s=480)
        if pad is not None:
            pad.axes[0] = pad.axes[1] = 0.0
        else:
            yield [("hold", ())]

        # --- back to the mode's menus --------------------------------------------------------------
        for _ in range(12):
            if bot.state not in ("match", "entrance", "career_angle", "career_recap", "victory"):
                break
            if inp == "pad":
                # B leaves a result screen for the menus (A there is a rematch); A moves recaps on
                yield from bot.press(("joy", 1 if bot.state == "match" else 0), after=40)
            else:
                acts = bot.actions()
                btn = next((a.split("=")[0] for a in acts if a.startswith("after_back")), None) or \
                    next((a.split("=")[0] for a in acts if a.startswith("after_ok")), None)
                if btn:
                    yield from bot.click_action(btn, after=40)
                else:
                    yield from bot.press(pg.K_RETURN, after=40)
                    mouse_used.append("enter on " + bot.state)
        yield from bot.until(lambda: bot.state in HUBS[mode] + ("main",), 30, f"the {mode} menus after the match")
        bot.result["back_to"] = bot.state
        bot.result["mode"], bot.result["input"] = mode, inp
        if pad is not None:
            bot.result["axis_polls"] = pad.polls
        bot.result["ok"] = True
        yield from bot.snap("after")
    return scenario


def register():
    import playbot as PB
    for m in MODES:
        for i in INPUTS:
            PB.SCENARIOS[f"playtest:{m}:{i}"] = (lambda m=m, i=i: playtest(m, i))


def run_child(name: str, out: Path) -> dict:
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    os.environ.setdefault("SDL_VIDEO_WINDOW_POS", "-4000,40")
    os.environ["PLAYBOT_SCRATCH"] = "1"          # saves go to FPSPW_USER_DIR (set by the parent)
    os.chdir(str(ROOT))
    import playbot as PB
    register()
    res = PB.run_one(name, out)
    res.pop("seen", None)
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="*", help="mode:input, e.g. career:pad (default: all)")
    ap.add_argument("--json", default=str(ROOT / "docs" / "qa" / "wrc15_playtest.json"))
    ap.add_argument("--out", default=str(Path(tempfile.gettempdir()) / "fpspw_playtest"))
    ap.add_argument("--child", default=None, help=argparse.SUPPRESS)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.child:
        res = run_child(a.child, out)
        print("PLAYTEST_RESULT " + json.dumps(res, default=str))
        return 0 if res.get("ok") else 1
    runs = a.runs or [f"{m}:{i}" for m in MODES for i in INPUTS]
    results = []
    for r in runs:
        env = dict(os.environ, FPSPW_USER_DIR=tempfile.mkdtemp(prefix="playtest_user_"),
                   FPSPW_ROSTER_DIR=tempfile.mkdtemp(prefix="playtest_roster_"))
        p = subprocess.run([sys.executable, __file__, "--child", f"playtest:{r}", "--out", str(out)],
                           capture_output=True, text=True, cwd=str(ROOT), env=env, timeout=900)
        line = next((l for l in p.stdout.splitlines() if l.startswith("PLAYTEST_RESULT ")), None)
        res = json.loads(line[len("PLAYTEST_RESULT "):]) if line else {
            "scenario": r, "ok": False, "error": f"exit {p.returncode}: {(p.stderr or p.stdout)[-1200:]}"}
        res["run"] = r
        results.append(res)
        print(f"{'ok  ' if res.get('ok') else 'FAIL'} {r:22s} winner={res.get('winner')} p1_won={res.get('p1_won')} "
              f"back_to={res.get('back_to')} {res.get('error') or ''}", flush=True)
    if a.json and not a.runs:                  # the full set: the report the WRC15 gate reads
        import time
        from version import __version__
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(json.dumps({"version": __version__, "date": time.strftime("%Y-%m-%d"),
                                            "runs": results}, indent=1, default=str), encoding="utf-8")
    return 0 if all(r.get("ok") for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
