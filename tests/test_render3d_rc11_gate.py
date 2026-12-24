"""RC11 presentation gate: finisher slow-mo, impact zoom, bell intro sweep, crowd surges, victory
close-up + celebration."""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning
os.environ.pop("FPSPW_FULL_ROSTER", None)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import play3d  # noqa: E402
import sim_grapple  # noqa: E402
from render3d import feel  # noqa: E402
from render3d import sim_bridge as SB  # noqa: E402

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


class _W:
    finisher_name = "STONE COLD STUNNER"


class _It:
    done = False
    kind = "grapple"
    phase = "throw"
    winner = _W()
    move_name = "STONE COLD STUNNER"
    timer = 0.0


class _M:
    interactions = []


class _S:
    match = _M()


def main_gate() -> int:
    it = _It()
    s = _S()
    s.match.interactions = [it]
    from moves import MOVE_DEFS
    md = MOVE_DEFS["STONE COLD STUNNER"]
    impact = float(md.get("impact_t", 0.5)) * float(md.get("dur", 1.0))
    from grapple_moves_v2 import PAIRED_MOVE_SPECS
    spec = PAIRED_MOVE_SPECS.get("STONE COLD STUNNER")
    if spec is not None and spec.primary_impact_tick:
        impact = spec.primary_impact_tick / 60.0
    it.timer = impact * 0.3
    check(sim_grapple.presentation_time_scale(s) == 1.0, "normal speed during the set-up")
    it.timer = impact * 0.95
    check(sim_grapple.presentation_time_scale(s) == 1.0, "finishers keep full speed too (WRC39.1: no slow motion)")
    it.move_name = "BODY SLAM"
    check(sim_grapple.presentation_time_scale(s) == 1.0, "regular moves keep full speed")

    sim, sfx = play3d.make_match("hogan", "austin", 21, True)
    for w in sim.wrestlers:
        if w.control == "P1":
            w.control = "CPU"
    SB.actors_for(sim)
    check(feel.zoom_scale() > 1.5, f"bell intro starts wide ({feel.zoom_scale():.2f})")
    intro_pose = SB.pose_for(sim.wrestlers[0], sim)
    check(intro_pose["haL"][2] > intro_pose["head"][2] or intro_pose["haR"][2] > intro_pose["chest"][2],
          "wrestlers play to the crowd at the bell")
    zooms, excites = [], []
    for _ in range(60 * 900):
        sim.clock.tick += 1
        sim.step_fixed_tick(sim.clock.tick, (0, 0, False), (0, 0, False), sfx)
        SB.actors_for(sim)
        if sim.match_elapsed > 3.0:
            zooms.append(feel.zoom_scale())
            excites.append(feel.crowd_excite())
        if sim.match.is_victory:
            for _ in range(30):
                sim.clock.tick += 1
                sim.step_fixed_tick(sim.clock.tick, (0, 0, False), (0, 0, False), sfx)
            break
    check(min(zooms) < 0.92, f"big impacts punch the camera in (min {min(zooms):.2f})")
    check(max(excites) > 0.5, f"the crowd surges on big moments ({max(excites):.2f})")
    check(sim.match.is_victory, "match finished")
    pts = SB.focus_points(sim)
    check(len(pts) == 1, "victory: the camera settles on the winner")
    win = sim.match.winner
    if win is not None:
        wp = SB.pose_for(win, sim)
        check(wp["haL"][2] > wp["head"][2] and wp["haR"][2] > wp["head"][2], "winner celebrates, arms up")
    print()
    if FAILS:
        print(f"RC11 GATE: {len(FAILS)} FAILURE(S)")
        return 1
    print("RC11 GATE: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main_gate())
