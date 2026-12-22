"""WRC26 gate: moves.

  animated   Eye Rake and Chokehold have a 3D animation, both men on their feet, hands where they belong
  kits       every wrestler with a 3D model has a kit of his own; every move in it is animated and has a counter
  groggy     X on a groggy man throws him at once, by archetype and stick
  whipped    X on a man coming back off the whip catches him with the archetype's move
"""
from __future__ import annotations

import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

NOT_WRESTLERS = {"crossharness", "ringharness", "referee"}


def _match(p1, p2, gap):
    import play3d
    import prototype
    prototype.install()
    from sim_style import CENTER_X, CENTER_Y
    sim, sfx = play3d.make_match(p1, p2, 31, headless=True, mode="singles", ai_difficulty="NORMAL", cpu_only=False)
    for _ in range(240):
        sim.step_fixed_tick(sim.clock.tick + 1, (0, 0, False), (0, 0, False), sfx)
        sim.clock.tick += 1
    a, b = sim.wrestlers
    a.control, b.control = "P1", "P2"
    a.x, a.y, b.x, b.y = CENTER_X - gap / 2, CENTER_Y, CENTER_X + gap / 2, CENTER_Y
    a.start_state("idle")
    b.start_state("idle")
    a.set_facing_angle(0.0)
    b.set_facing_angle(math.pi)
    return sim, sfx, a, b


def _moves(sim):
    return [str(i.move_name) for i in sim.match.interactions if i.kind == "grapple" and not i.done]


def _thrown():
    """The moves asked for from now on (a caught runner may still reverse one)."""
    from match_manager import Interaction
    asked, orig = [], Interaction.start_throw

    def start_throw(self, move, *a, **k):
        asked.append(str(move))
        return orig(self, move, *a, **k)
    Interaction.start_throw = start_throw
    return asked


def groggy(args):
    legend, stick, want = args
    sim, sfx, a, b = _match(legend, "hogan", 90.0)
    b.start_state("dizzy")
    b.dizzy_timer = 3.0
    b.flow_setup, b.flow_t = 3.0, b.proto_clock      # WRC32: the big move needs him set up
    a.momentum = 20.0
    sim.handle_action(a, "X", stick, 0.0, sfx)
    got, it = _moves(sim), sim.match.interactions[-1]
    for _ in range(240):
        if it not in sim.match.interactions:
            break
        sim.step_fixed_tick(sim.clock.tick + 1, (0, 0, False), (0, 0, False), sfx)
        sim.clock.tick += 1
    return f"groggy {legend} stick {stick:+.0f}", want, got, it not in sim.match.interactions


def whipped(args):
    legend, stick, want = args
    sim, sfx, a, b = _match(legend, "bret", 110.0)
    b.start_state("rope_rebound")
    b.whipped_run, b.whipped_by = True, a
    a.momentum = 20.0
    asked = _thrown()
    sim.handle_action(a, "X", stick, 0.0, sfx)
    return f"whipped {legend} stick {stick:+.0f}", want, asked[:1], True


def held(gid):
    """Worst distances (in) while the move is on: his hands from the throat or eyes, and the lower pelvis."""
    import numpy as np
    from render3d import grapple_library as GL, live_rig as LR
    gd, a, v = GL.GRAPPLE_LIBRARY[gid], LR.get_live_rig("flair"), LR.get_live_rig("bret")
    gs, near, low = {}, 0.0, 99.0
    end = gd.phases[-1].p
    for i in range(int(end * 60) + 1):
        p = i / 60.0
        r = GL.evaluate_grapple_pair(gd, p, a, v, (0.0, 0.0, 0.0, math.pi / 2), 0.0, t_clock=p, grip_state=gs)
        w = lambda s, rig, b: np.asarray(GL._bone_world_pos(rig, r[s + "_skin"], r[s + "_foot"], r[s + "_facing"], b))
        low = min(low, w("atk", a, "Hips")[2], w("vic", v, "Hips")[2])
        on = 0.6 <= p <= 1.0 if gid == "eye_rake" else 0.25 <= p <= 1.0
        if on:
            tgt = w("vic", v, "Head" if gid == "eye_rake" else "Neck")
            near = max(near, min(float(np.linalg.norm(w("atk", a, h) - tgt)) for h in ("LeftHand", "RightHand")))
    return gid, near, low


def main() -> int:
    import prototype as P
    from moves import MOVE_DEFS
    from render3d import choreo, grapple_library as GL
    bad = 0

    def check(ok, msg):
        nonlocal bad
        bad += not ok
        print(f"  {'PASS' if ok else 'FAIL'} {msg}")

    drawn = lambda m: m in ("IRISH WHIP", "STINGER SPLASH", "CORNER 10-PUNCH") or GL.match_grapple_id(m) or choreo.keys_for(m)
    legends = {f.stem for f in (ROOT / "build" / "live").glob("*.npz")} - NOT_WRESTLERS
    check(not (legends - set(P.LEGEND_GRAPPLE_OVERRIDES)), f"kits for all {len(legends)} wrestlers; without: {sorted(legends - set(P.LEGEND_GRAPPLE_OVERRIDES))}")
    kit = {m for k in P.LEGEND_GRAPPLE_OVERRIDES.values() for m in k.values()}
    sit = {m for t in (P.GROGGY_MOVES, P.WHIP_CATCHES) for row in t.values() for m in row}
    for label, ms in (("kit", kit), ("groggy and whip", sit)):
        check(all(drawn(m) for m in ms), f"all {len(ms)} {label} moves are animated; not: {sorted(m for m in ms if not drawn(m))}")
        check(ms <= set(P.ALLOWED), f"{label} moves are allowed; not: {sorted(ms - set(P.ALLOWED))}")
        no = sorted(m for m in ms if m not in P.PAIRED_REVERSAL_MAP and m not in P.ROLL_AWAY_FINISHERS)
        check(not no, f"{label} moves have a counter; without: {no}")
    check(not [m for m in sit if MOVE_DEFS.get(m, {}).get("is_foul")], "no fouls among the groggy and whip moves")

    who = {"powerhouse": "sid", "technician": "bret", "showstopper": "hbk", "brawler": "tatanka", "dirty_heel": "flair"}
    jobs = [(who[k], s, row[i]) for k, row in P.GROGGY_MOVES.items() for i, s in ((0, 0.0), (1, 1.0), (2, -1.0))]
    catches = [(who[k], s, row[i]) for k, row in P.WHIP_CATCHES.items() for i, s in ((0, 0.0), (1, 1.0), (2, -1.0))]
    with ProcessPoolExecutor(5) as ex:
        h, g, w = ex.map(held, ("eye_rake", "chokehold")), ex.map(groggy, jobs), ex.map(whipped, catches)
        for gid, near, low in h:
            check(near <= 11.0, f"{gid}: hand within {near:.1f} in of the {'head' if gid == 'eye_rake' else 'throat'} (<= 11)")
            check(low >= 26.0, f"{gid}: both men stay on their feet (lowest pelvis {low:.1f} in)")
        for name, want, got, done in [*g, *w]:
            check(got == [want] and done, f"{name}: {want}" + ("" if got == [want] else f", got {got}") + ("" if done else ", never finished"))
    print(f"\nWRC26 GATE: {'ALL CHECKS PASSED' if not bad else f'{bad} FAILURE(S)'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
