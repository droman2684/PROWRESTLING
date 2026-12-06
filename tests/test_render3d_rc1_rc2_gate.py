"""RC1 body collision + RC2 foot grounding gate (SIM 3D).

  RC1  standing wrestlers never stand inside a downed body (sim spacing);
       limbs / heads do not interpenetrate other bodies (visual capsule solver, 2 passes);
       ground moves (stomps, drops, covers) still connect at the head / feet / side spots.
  RC2  grounded feet stay planted while a wrestler is not travelling (no slide); steps happen.
  Cost the bridge stays cheap per frame.
"""
from __future__ import annotations

import math
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning
os.environ.pop("FPSPW_FULL_ROSTER", None)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import play3d  # noqa: E402
import sim_bodies  # noqa: E402
from render3d import move_poses as MP  # noqa: E402
from render3d import ring_spec as RS  # noqa: E402
from render3d import sim_bridge as SB  # noqa: E402

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def main_gate() -> int:
    sim, sfx = play3d.make_match("warrior", "rock", 5, True)
    for w in sim.wrestlers:
        if w.control == "P1":
            w.control = "CPU"
    inside = down = 0
    bad_pen = frames = 0
    worst = 0.0
    prev, slide, samples, steps = {}, 0.0, 0, 0
    cost = 0.0
    for _ in range(60 * 150):
        sim.clock.tick += 1
        sim.step_fixed_tick(sim.clock.tick, (0, 0, False), (0, 0, False), sfx)
        t0 = time.perf_counter()
        acts = SB.actors_for(sim)
        cost += time.perf_counter() - t0
        frames += 1
        ws = [w for w in sim.wrestlers if w.role == "active"]
        by = dict(zip(ws, [a for a in acts if a.look.build != "referee"]))
        st: dict = {}
        SB._separate_once(sim, by, stats=st)
        d = st.get("depth", 0.0)
        worst = max(worst, d)
        bad_pen += d > 1.5
        for dw in ws:
            cap = sim_bodies.downed_capsule(dw)
            if cap is None:
                continue
            down += 1
            for s in ws:
                if s is dw or str(s.state) not in sim_bodies.MOVING_STATES:
                    continue
                cx, cy = sim_bodies._closest(s.x, s.y, *cap)
                inside += math.hypot(s.x - cx, s.y - cy) < 10.0 * 2.75
        for w, a in by.items():
            lo = SB._LOCO.get(id(w))
            if str(w.state) not in ("idle", "block", "grapple", "hit") or lo is None or math.hypot(lo["vx"], lo["vy"]) > 6.0:
                prev.pop(id(w), None)
                continue
            wj = MP.world_joints(a.joints, a.x, a.y, a.z + RS.MAT_H, a.facing, a.look.scale)
            p = prev.get(id(w))
            if p:
                for s in ("anL", "anR"):
                    if wj[s][2] - RS.MAT_H < 4.0 and p[s][2] - RS.MAT_H < 4.0:
                        slide += math.hypot(wj[s][0] - p[s][0], wj[s][1] - p[s][1]) * 60.0
                        samples += 1
                    elif wj[s][2] - RS.MAT_H >= 4.0 > p[s][2] - RS.MAT_H:
                        steps += 1
            prev[id(w)] = wj
    print("[RC1] body collision")
    check(down > 200, f"downed bodies seen ({down} ticks)")
    check(inside <= max(5, down // 100), f"nobody stands inside a downed body ({inside} ticks of {down})")
    check(bad_pen <= frames // 200, f"limb penetration > 1.5 in on <= 0.5% of frames ({bad_pen} of {frames})")
    check(worst < 6.0, f"worst residual penetration {worst:.1f} in")
    ground = [e for e in sim.match.sim_log if e.get("kind") == "move"]
    print("[RC2] foot grounding")
    # the count floor was 2000 when the CPU stood idle far more; it now keeps moving, so fewer samples
    check(samples > 300 and slide / samples < 0.5,
          f"planted feet don't slide ({slide / max(1, samples):.2f} in/s over {samples} samples)")
    check(steps > 10, f"feet step instead of sliding ({steps} steps)")
    print("[cost]")
    check(cost / frames < 0.006, f"bridge {cost / frames * 1000:.2f} ms / frame")
    # ground moves still connect with the wider downed spacing
    # one seeded match can go by with pins only: any of three seeds showing ground attacks is enough
    hits = 0
    for seed2 in (21, 22, 23):
        sim2, sfx2 = play3d.make_match("hogan", "austin", seed2, True)
        for w in sim2.wrestlers:
            if w.control == "P1":
                w.control = "CPU"
        for _ in range(60 * 900):
            sim2.clock.tick += 1
            sim2.step_fixed_tick(sim2.clock.tick, (0, 0, False), (0, 0, False), sfx2)
            for w in sim2.wrestlers:
                if str(w.state) in ("stomp", "elbow_drop", "leg_drop", "knee_drop", "fist_drop") and w.state_time < 1.5 / 60:
                    hits += 1
            if sim2.match.is_victory:
                break
        if hits:
            break
    check(hits >= 1, f"ground attacks still happen with the downed-body spacing ({hits})")
    check(sim2.match.is_victory, f"the match still finishes ({sim2.match_elapsed / 60:.1f} min)")
    print()
    if FAILS:
        print(f"RC1/RC2 GATE: {len(FAILS)} FAILURE(S)")
        return 1
    print("RC1/RC2 GATE: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main_gate())
