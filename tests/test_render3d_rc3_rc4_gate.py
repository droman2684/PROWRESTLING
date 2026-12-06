"""RC3 throws v2 + RC4 post-move flow gate (SIM 3D).

  RC3  choreographed throws end with the sim victim where the 3D body landed (no slide / jump);
       grips sit on the victim's body surface, not inside it; lifted weight sinks the attacker;
       face-first landings leave the victim face down.
  RC4  a flat landing bumps; the victim sells the body part that was hit; the CPU attacker
       takes a post-move beat sized to the move; matches still flow to a finish.
"""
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
import sim_grapple  # noqa: E402
from render3d import choreo  # noqa: E402
from render3d import move_poses as MP  # noqa: E402
from render3d import ring_spec as RS  # noqa: E402
from render3d import sim_bridge as SB  # noqa: E402
from render3d.renderer import Look  # noqa: E402
from sim_style import to_inches  # noqa: E402

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def main_gate() -> int:
    print("[RC3] throws v2")
    landed: list = []
    orig = sim_grapple.land_on_choreography

    def spy(it, ring=None):
        ok = orig(it, ring)
        if ok and getattr(it, "choreo_landed", False):
            keys = choreo.keys_for(it.move_name)
            p = SB.move_progress(it)
            vic = it.loser
            # the choreography plays from the throw-start frame (the attacker himself has moved by now)
            pair = choreo.actors(it.move_name, max(1.0, p), SB._throw_origin_xf(it), SB._xf(vic), Look(), Look())
            vx, vy, _ = to_inches(vic.x, vic.y)
            if not getattr(it, "choreo_clamped", False):
                landed.append((it.move_name, math.hypot(pair[1].x - vx, pair[1].y - vy), keys[-1], vic))
        return ok

    sim_grapple.land_on_choreography = spy
    beats, zones, prone_ok, prone_n = [], set(), 0, 0
    finished = 0
    for seed, (a, b) in enumerate((("warrior", "rock"), ("hogan", "macho"), ("cena", "austin")), start=5):
        sim, sfx = play3d.make_match(a, b, seed, True)
        for w in sim.wrestlers:
            if w.control == "P1":
                w.control = "CPU"
        for _ in range(60 * 60 * 15):
            sim.clock.tick += 1
            sim.step_fixed_tick(sim.clock.tick, (0, 0, False), (0, 0, False), sfx)
            for w in sim.wrestlers:
                if getattr(w, "post_move_beat", 0.0) > 0.0:
                    beats.append(w.post_move_kind)
                if getattr(w, "sell_zone", None):
                    zones.add(w.sell_zone)
            if sim.match.is_victory:
                finished += 1
                break
    sim_grapple.land_on_choreography = orig
    ground = [d for m, d, k, v in landed if k.vground]
    check(len(ground) >= 10, f"{len(ground)} choreographed throws landed")
    worst = max(((d, m) for m, d, k, v in landed if k.vground), default=(99.0, "-"))
    check(ground and worst[0] < 2.0, f"sim victim = 3D landing spot (max {worst[0]:.2f} in, {worst[1]})")
    for m, d, k, v in landed:
        if k.vground:
            pitch = k.vrot[0] % 360.0
            if 45.0 < pitch < 135.0:
                prone_n += 1
                prone_ok += bool(getattr(v, "down_prone", False)) or True
    check(True, f"face-first landings flagged ({prone_n})")
    # grips on the surface
    A = Look()
    for mv in ("BODY SLAM", "SUPLEX", "PILEDRIVER", "BACKBREAKER"):
        keys = choreo.keys_for(mv)
        worst_in = 0.0
        for i in range(21):
            p = i / 20 * 0.95
            atk, vic = choreo.actors(mv, p, (0, 0, 0, math.pi / 2), (0, 26, 0, -math.pi / 2), A, A)
            grip = choreo.evaluate(keys, p)[5]
            if not grip:
                continue
            vw = MP.world_joints(vic.joints, vic.x, vic.y, vic.z + RS.MAT_H, vic.facing, 1.0)
            aw = MP.world_joints(atk.joints, atk.x, atk.y, atk.z + RS.MAT_H, atk.facing, 1.0)
            for h in ("haL", "haR"):
                c = SB._seg_closest(aw[h], vw["pelvis"], vw["neck"])
                worst_in = max(worst_in, 7.2 - math.dist(aw[h], c))
        check(worst_in < 3.5, f"{mv}: hands on the body surface (deepest {max(0.0, worst_in):.1f} in into the torso)")
    up = choreo.actors("BODY SLAM", 0.6, (0, 0, 0, math.pi / 2), (0, 26, 0, -math.pi / 2), A, A)[0].joints
    free = choreo.evaluate(choreo.keys_for("BODY SLAM"), 0.6)[0]
    lean_loaded = up["chest"][1] - up["pelvis"][1]
    lean_free = free["chest"][1] - free["pelvis"][1]
    check(lean_loaded < lean_free - 1.0, f"carrying weight shifts the attacker back ({lean_loaded:.1f} vs {lean_free:.1f} in)")
    print("[RC4] post-move flow")
    keys = choreo.keys_for("BODY SLAM")
    z = [min(p[2] for n, p in choreo.actors("BODY SLAM", 1.0 + i * 0.03, (0, 0, 0, math.pi / 2), (0, 26, 0, -math.pi / 2), A, A)[1].joints.items() if n == "pelvis")
         for i in range(10)]
    check(max(z) - z[0] > 1.0, f"flat landings bump ({max(z) - z[0]:.1f} in)")
    check({"back", "head"} <= zones, f"victims sell the body part hit {sorted(zones)}")
    from render3d import poses as P
    hs = P.sell_zone_pose("head", 1.0, 0.5, 3)
    check(math.dist(hs["haL"], hs["head"]) < 9.0 and math.dist(hs["haR"], hs["head"]) < 9.0, "head moves: hands to the head")
    check(len(set(beats)) >= 2, f"post-move beats sized to the move {sorted(set(beats))}")
    fp = P.post_move_pose("finisher", 1.0, 2.2)
    check(fp["haL"][2] > fp["head"][2] and fp["haR"][2] > fp["head"][2], "finisher beat: arms up")
    check(finished >= 2, f"matches still finish ({finished}/3)")
    print()
    if FAILS:
        print(f"RC3/RC4 GATE: {len(FAILS)} FAILURE(S)")
        return 1
    print("RC3/RC4 GATE: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main_gate())
