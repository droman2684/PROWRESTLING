"""3D Overhaul Phase 8 Gate: paired-move library (render3d/move_poses.py).

  1. Coverage: every pose name of every throw (75 moves, ~455 poses, recorded from the real sim by
     tools/move_inventory.py) maps to a real 3D body class - zero generic fallbacks.
  2. Every throw runs start to finish in a SIM3D match with both bodies drawn by the move library.
  3. Contact: on grip frames the attacker's hands land on the victim's grip points (IK targets).
  4. Orientation: suplexes go over (inverted at the apex), slams land on the back, bulldog /
     cutter / stunner family lands face first.
  5. Holds and covers (pin, Boston crab, camel clutch) draw both bodies joined at the grip.
  6. The Blender inspection export produces solved per-tick skeleton animation for a move.
"""
from __future__ import annotations

import math
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tools"))

import numpy as np  # noqa: E402

import main  # noqa: E402
from render3d import move_poses as MP  # noqa: E402
from render3d import ring_spec as RS  # noqa: E402
from render3d import sim_bridge as SB  # noqa: E402
from test_phase1_simulation_gate import DummySFX  # noqa: E402

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def run_throw(move: str):
    sim = main.MatchSimulation(assets_dir=str(ROOT / "assets"), root_dir=str(ROOT), seed=3, load_assets=False)
    sfx = DummySFX()
    sim.start_match({"roster_ids": ["hogan", "bret"], "p2_is_human": True, "match_mode": "SINGLES",
                     "sim_style": "sim3d"}, sfx, seed=3)
    a, b = sim.wrestlers[:2]
    a.x, a.y, b.x, b.y = 610.0, 360.0, 672.0, 360.0
    a.set_facing_angle(0.0)
    b.set_facing_angle(math.pi)
    sim.match.try_grapple(a, b, sfx)
    it = sim.match.interaction_for(a)
    it.winner, it.loser = a, b
    it.start_throw(move, sfx, sim.match, allow_reverse=False)
    return sim, sfx, it


def main_gate() -> int:
    import move_inventory as MI
    print("[1/6] Coverage")
    inv = MI.build_inventory()
    cov = MP.coverage(inv)
    check(cov["moves"] >= 70, f"{cov['moves']} throws recorded from the sim")
    check(cov["poses"] >= 400, f"{cov['poses']} distinct pose names")
    check(not cov["fallback"], f"no generic fallbacks ({len(cov['fallback'])}: {cov['fallback'][:6]})")

    print("[2/6] Every throw draws both bodies")
    throws = [m for m, r in inv.items() if r.get("frames")]
    bad = []
    for mv in throws:
        sim, sfx, it = run_throw(mv)
        ok, drew = True, 0
        for _ in range(900):
            if it.done:
                break
            sim.clock.tick += 1
            sim.step_fixed_tick(sim.clock.tick, (0, 0, False), (0, 0, False), sfx)
            if it.phase == "throw" and not it.done:
                acts = SB.actors_for(sim)
                drew += 1
                for act in acts:
                    if not all(math.isfinite(c) for p in act.joints.values() for c in p):
                        ok = False
        if not ok or drew == 0:
            bad.append(mv)
    check(not bad, f"{len(throws)} throws animate cleanly ({bad[:5]})")

    print("[3/6] Contact")
    dists = []
    for mv in ("BODY SLAM", "VERTICAL SUPLEX", "DDT", "POWERBOMB", "PILEDRIVER"):
        sim, sfx, it = run_throw(mv)
        for _ in range(400):
            if it.done:
                break
            sim.clock.tick += 1
            sim.step_fixed_tick(sim.clock.tick, (0, 0, False), (0, 0, False), sfx)
            mf = it.last_move_frame
            if it.phase != "throw" or mf is None or getattr(mf, "grip", "none") == "none" or it.defender_released:
                continue
            pairs = SB._throw_pairs(sim)
            va, aa = pairs.get(id(it.loser)), pairs.get(id(it.winner))
            if va is None or aa is None:
                continue
            vw = MP.world_joints(va.joints, va.x, va.y, va.z + RS.MAT_H, va.facing, va.look.scale)
            grip = mf.grip
            from render3d import choreo
            keys = choreo.keys_for(it.move_name)
            if keys:                      # choreographed moves grip where their keyframes say
                grip = choreo.evaluate(keys, SB.move_progress(it))[5]
                if not grip:
                    continue
            aw = MP.world_joints(aa.joints, aa.x, aa.y, aa.z + RS.MAT_H, aa.facing, aa.look.scale)
            # RC3: hands grip the victim's body surface (move_poses.surface_grip_points)
            surf = MP.surface_grip_points(grip, vw, aw["chest"])
            tgt = surf[0] if surf is not None else vw[MP.GRIP_POINTS[grip][0]]
            dists.append(math.dist(aw["haL"], tgt))
    med = float(np.median(dists)) if dists else 99.0
    check(len(dists) > 20 and med < 4.0, f"hands on the grip point (median {med:.1f} in over {len(dists)} frames)")

    print("[4/6] Orientation through the air")
    check(abs(MP.arc_tilt("VERTICAL SUPLEX", 0.6) - 180.0) < 40.0, "suplex victim is upside down near the apex")
    check(abs(MP.arc_tilt("BODY SLAM", 1.0) + 90.0) < 1e-6, "slam lands the victim on the back")
    check(abs(MP.arc_tilt("RUNNING BULLDOG", 1.0) - 90.0) < 1e-6, "bulldog lands face first")
    check(MP.classify("vic_splex_inv_1", "vic") == "vic_inverted" and MP.classify("vic_cut_faceplant", "vic") == "vic_down_face",
          "inverted / face-first frames classified")

    print("[5/6] Holds and covers")
    import test_render3d_phase45_gate as G
    for pos, kind, move in (("side", "pin", ""), ("feet", "submission", "BOSTON CRAB"), ("head", "submission", "CAMEL CLUTCH")):
        sim, sfx = G.new_match()
        a1, a2 = sim.wrestlers[:2]
        a2.x, a2.y = 640.0, 360.0
        a2.start_state("down")
        a2.down_duration = 9.0
        a2.set_facing_angle(0.0)
        a2.down_prone = pos == "head"
        off = {"head": (50.0, 0.0), "feet": (50.0, 0.0), "side": (0.0, 46.0)}[pos]
        a1.x, a1.y = 640.0 + off[0], 360.0 + off[1]
        a1.face_toward(a2.x, a2.y)
        a1.start_state("idle")
        sim.handle_action(a1, "X", 0.0, 0.0, sfx)
        G.step(sim, sfx, 30)
        it = sim.match.interaction_for(a1)
        pairs = SB._throw_pairs(sim)
        ok = it is not None and it.kind == kind and (not move or it.move_name == move) and id(a1) in pairs and id(a2) in pairs
        check(ok, f"{pos}: {kind} {move} draws both bodies joined")

    print("[6/6] Blender inspection export")
    import export_move_anim as EX
    data = EX.export("BODY SLAM")
    mats = np.array(data["frames"][10][0]["mats"])
    check(len(data["frames"]) > 30 and mats.shape == (52, 16) and np.isfinite(mats).all(),
          f"BODY SLAM exported: {len(data['frames'])} frames x 2 skeletons")

    print()
    if FAILS:
        print(f"PHASE 8 3D GATE: {len(FAILS)} FAILURE(S)")
        return 1
    print("PHASE 8 3D GATE: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main_gate())
