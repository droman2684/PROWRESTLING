"""RC10 ring interaction gate: referee kneels and slaps the count, checks holds, walks with the
action; apron partners hold the ropes and reach for the tag; ropes react to bodies."""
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

import play3d  # noqa: E402
from render3d import poses as P  # noqa: E402
from render3d import sim_bridge as SB  # noqa: E402

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def main_gate() -> int:
    stand = P.ref_idle(0.0)
    kneel = P.ref_count(0.4)
    check(kneel["pelvis"][2] < stand["pelvis"][2] - 10.0, "ref kneels to count")
    slap, up = P.ref_count(0.0), P.ref_count(0.5)
    check(slap["haR"][2] < up["haR"][2] - 12.0, f"ref's hand slaps the mat ({slap['haR'][2]:.0f} vs {up['haR'][2]:.0f} in)")
    pin_ref_low, pin_frames, walk_frames, energy = 0, 0, 0, 0.0
    from render3d.ropes import Ropes
    ropes = Ropes()
    # the check is the ref's posture on pins, not the finish: a match that ends on a submission
    # (WRC7 AI pacing changed seed 21's) goes on to the next seed until a pin has been seen
    for seed in (21, 22, 23, 24):
        if pin_frames > 30:
            break
        sim, sfx = play3d.make_match("hogan", "austin", seed, True)
        for w in sim.wrestlers:
            if w.control == "P1":
                w.control = "CPU"
        for _ in range(60 * 600):
            sim.clock.tick += 1
            sim.step_fixed_tick(sim.clock.tick, (0, 0, False), (0, 0, False), sfx)
            SB.feed_ropes(ropes, sim)
            ropes.update(1 / 60)
            energy = max(energy, ropes.energy())
            acts = SB.actors_for(sim)
            ref = next((a for a in acts if a.look.build == "referee"), None)
            act = sim.match.active_pin_or_sub()
            if act is not None and act.kind == "pin" and ref is not None:
                pin_frames += 1
                pin_ref_low += ref.joints["pelvis"][2] < stand["pelvis"][2] - 10.0
            if SB._REF["v"] > 8.0:
                walk_frames += 1
            if sim.match.is_victory:
                break
    check(pin_frames > 30 and pin_ref_low / max(1, pin_frames) > 0.9,
          f"live pins: ref down counting ({pin_ref_low}/{pin_frames} frames)")
    check(walk_frames > 60, f"ref walks with the action ({walk_frames} frames)")
    check(energy > 0.01, f"ropes react to bodies (energy {energy:.3f})")
    a0, a1 = P.apron_hold(1.0, 0.0), P.apron_hold(1.0, 1.0)
    check(a1["haR"][2] > a0["haR"][2] + 6.0, "apron partner reaches for the tag")
    tag, sfx2 = play3d.make_match("hogan", "austin", 3, True, mode="tag")
    for _ in range(30):
        tag.clock.tick += 1
        tag.step_fixed_tick(tag.clock.tick, (0, 0, False), (0, 0, False), sfx2)
    aprons = [w for w in tag.wrestlers if w.role == "apron"]
    poses_ = [SB.pose_for(w, tag) for w in aprons]
    check(aprons and all(p["haL"][2] > p["chest"][2] - 8.0 for p in poses_), "apron partners hold the top rope")
    print()
    if FAILS:
        print(f"RC10 GATE: {len(FAILS)} FAILURE(S)")
        return 1
    print("RC10 GATE: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main_gate())
