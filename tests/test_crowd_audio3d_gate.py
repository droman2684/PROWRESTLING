"""S1/S3/S4 gate: a crowd that reacts, the new cues pass the 3D sound filter, menu / entrance music.

Run muted: SDL_AUDIODRIVER=dummy.
"""
from __future__ import annotations

import ast
import collections
import os
import sys
from types import SimpleNamespace

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "src"), os.path.join(ROOT, "tests")]

FAILS = []


def check(ok, msg):
    print(("  ok    " if ok else "  FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


class Obj(SimpleNamespace):
    __hash__ = object.__hash__          # like the game's interactions: hashed by identity


class Spy:
    sounds: dict = {}
    pack_overrides: dict = {}
    enabled = True

    def __init__(self):
        self.played = collections.Counter()

    def play(self, cue, x=None, volume=1.0):
        self.played[cue] += 1


def _fake_sim(states=("idle", "idle"), interactions=(), heat=0.0):
    ws = [SimpleNamespace(state=s, role="active", x=0.0) for s in states]
    m = SimpleNamespace(interactions=list(interactions), is_victory=False,
                        atmosphere=SimpleNamespace(crowd_heat=heat))
    return SimpleNamespace(wrestlers=ws, match=m)


def main():
    import crowd3d as C
    import prototype as PR
    PR.install()

    print("1. near-fall: a kick-out after the two")
    spy, cm = Spy(), C.CrowdMood(Spy())
    pin = Obj(kind="pin", done=False, pin_count=2, timer=2.7)
    sim = _fake_sim(interactions=[pin])
    cm.update(sim, spy, 1 / 60, 0.3)
    pin.done = True
    for _ in range(60):
        ex = cm.update(sim, spy, 1 / 60, 0.3)
    check(spy.played["crowd_ooh"] == 1 and spy.played["announcer_oh_no"] == 1, f"gasp + 'oh no' ({dict(spy.played)})")
    check(ex > 0.55, f"the crowd swells ({ex:.2f})")
    spy2, cm2 = Spy(), C.CrowdMood(Spy())
    pin2 = Obj(kind="pin", done=False, pin_count=1, timer=1.3)
    sim2 = _fake_sim(interactions=[pin2])
    cm2.update(sim2, spy2, 1 / 60, 0.3)
    pin2.done = True
    cm2.update(sim2, spy2, 1 / 60, 0.3)
    check(spy2.played["crowd_ooh"] == 0, "an early kick-out is no near-fall")

    print("2. top rope")
    spy, cm = Spy(), C.CrowdMood(Spy())
    sim = _fake_sim(states=("top_rope", "down"))
    for _ in range(30):
        cm.update(sim, spy, 1 / 60, 0.3)
    check(spy.played["announcer_top_rope"] == 1, "'top rope!' once per climb")

    print("3. it builds, it sags, it chants")
    spy, cm = Spy(), C.CrowdMood(Spy())
    busy = _fake_sim(states=("punch", "hit"))
    for _ in range(60 * 12):
        ex_busy = cm.update(busy, spy, 1 / 60, 0.5)
    check(ex_busy >= 0.5 + 0.9 * C.EXCHANGE_MAX, f"a long exchange builds ({ex_busy:.2f})")
    check(spy.played["crowd_clap"] >= 6, f"a hot crowd claps along ({spy.played['crowd_clap']})")
    dull = _fake_sim(states=("idle", "idle"))
    for _ in range(60 * 15):
        ex_dull = cm.update(dull, spy, 1 / 60, 0.5)
    check(ex_dull < 0.5, f"a dull stretch sags ({ex_dull:.2f})")
    check(spy.played["crowd_boo"] >= 1, "and gets restless")
    check(abs(cm.heat_baseline(_fake_sim(heat=100.0)) - 0.15) < 1e-6, "rivalry heat raises the baseline")

    print("4. the new cues pass the 3D sound filter (in a live match)")
    PR.LIVE_CROWD_AUDIO = True
    for cue in ("announcer_top_rope", "announcer_oh_no", "crowd_clap", "crowd_ooh", "crowd_boo", "crowd_pop_big"):
        check(PR.sound_allowed(cue), cue)
    PR.LIVE_CROWD_AUDIO = False

    print("5. S1 leftovers")
    src = open(os.path.join(ROOT, "src", "sfx.py"), encoding="utf-8").read()
    dups = []
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, ast.Dict):
            ks = [k.value for k in n.keys if isinstance(k, ast.Constant)]
            dups += [k for k, c in collections.Counter(ks).items() if c > 1]
    check(not dups, f"no duplicate sound-table keys ({dups})")
    tac = open(os.path.join(ROOT, "src", "combat_tactics.py"), encoding="utf-8").read()
    check('"crowd_roar"' not in tac, "no cue without a sound (crowd_roar)")

    print("6. menu / entrance music")
    import audio3d as A
    check(A.music_scene_for("match") == "match" and A.MATCH_GAIN < A.THEME_GAIN,
          "WRC34: the match has its own (quiet) music")
    check(A.music_scene_for("entrance") == "entrance" and A.music_scene_for("main") == "title"
          and A.music_scene_for("fed_hub") == "menu", "title / menu / entrance scenes")
    for scene, fn in A.MUSIC_FOR_SCENE.items():
        check(os.path.exists(os.path.join(ROOT, "assets", "audio_wrestlefest", fn)), f"{scene}: {fn} exists")
    import pygame
    pygame.mixer.init()
    A.music("menu")
    A.music("menu")
    A.music(None)
    check(A._music_scene is None, "music starts and stops without error")

    print("CROWD / AUDIO 3D GATE: " + ("ALL PASSED" if not FAILS else f"{len(FAILS)} FAILED"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
