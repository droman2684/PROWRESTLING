"""RC7 layered animation gate: upper/lower body layering, transition-aware fades, mocap climb +
guard layers."""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning
os.environ.pop("FPSPW_FULL_ROSTER", None)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from render3d import mocap as MC  # noqa: E402
from render3d import poses as P  # noqa: E402
from render3d import sim_bridge as SB  # noqa: E402

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


class W:
    state = "idle"


class Clock:
    tick = 0


class Sim:
    clock = Clock()


def main_gate() -> int:
    lo, up = P.walk(0.3), P.wrestling_punch(0.3)
    L = SB.layer_upper(lo, up)
    check(all(L[k] == lo[k] for k in ("pelvis", "hipL", "knL", "anL", "toR")), "layer: legs and hips from locomotion")
    rel = lambda j, k: tuple(j[k][i] - j["pelvis"][i] for i in range(3))  # noqa: E731
    check(math.dist(rel(L, "haR"), rel(up, "haR")) < 1e-6, "layer: arms / torso from the action, re-rooted")
    half = SB.layer_upper(lo, up, 0.5)
    check(0.1 < math.dist(half["haR"], lo["haR"]) < math.dist(L["haR"], lo["haR"]), "layer weight blends")
    # fades: into a strike is snappier than back to idle
    w, sim = W(), Sim()
    a, b = P.wrestling_stance(0.0, 1), P.wrestling_punch(0.3)
    sim.clock.tick = 100
    SB.smoothed_pose(w, sim, a)
    w.state = "punch"
    sim.clock.tick = 101
    into = SB.smoothed_pose(w, sim, b)
    k_in = math.dist(into["haR"], a["haR"]) / max(1e-6, math.dist(b["haR"], a["haR"]))
    for tk in range(102, 140):
        sim.clock.tick = tk
        SB.smoothed_pose(w, sim, b)
    w.state = "idle"
    sim.clock.tick = 140
    back = SB.smoothed_pose(w, sim, a)
    k_out = math.dist(back["haR"], b["haR"]) / max(1e-6, math.dist(b["haR"], a["haR"]))
    check(k_in > 0.4 and k_out < k_in, f"fades: strikes snap in ({k_in:.2f}/frame), ease out ({k_out:.2f}/frame)")
    check(MC.available("climb") and MC.available("guard"), "mocap climb + guard clips loaded")
    c0, c1 = MC.sample("climb", 0.0), MC.sample("climb", 0.5)
    check(math.dist(c0["haL"], c1["haL"]) > 2.0, "climbing uses the captured cycle")
    # in a live match: strikes thrown while moving keep walking legs
    import play3d
    sim2, sfx = play3d.make_match("rock", "austin", 5, True)
    for ww in sim2.wrestlers:
        if ww.control == "P1":
            ww.control = "CPU"
    bad = 0
    for _ in range(60 * 90):
        sim2.clock.tick += 1
        sim2.step_fixed_tick(sim2.clock.tick, (0, 0, False), (0, 0, False), sfx)
        for act in SB.actors_for(sim2):
            bad += not all(math.isfinite(c) for p in act.joints.values() for c in p)
    check(bad == 0, "live match: all layered poses finite")
    print()
    if FAILS:
        print(f"RC7 GATE: {len(FAILS)} FAILURE(S)")
        return 1
    print("RC7 GATE: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main_gate())
