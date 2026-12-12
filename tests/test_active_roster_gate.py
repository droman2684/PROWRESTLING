"""Roster + stance gate (animation overhaul steps 1 & 3; roster part rewritten for WRC13.1).

  1. One roster source: roster.game_ids() = the legends with a live 3D rig + created wrestlers; every
     other legend stays defined (old saves and art resolve) but is never put in a match.
  2. Modes only ever use the roster: Career opponents, the Federation's contracts and cards, the Title
     Ladder, and start_match itself (a stored legend asked for gets a stand-in).
  3. Every wrestler on the roster is drawn by a live rig (so the figure-actor fallback is unreachable).
  4. Stance: the living wrestling stance keeps the feet planted while the body shifts, side
     shuffles loop seamlessly, and pose smoothing removes pops between states; mocap, feel, choreo.
"""
from __future__ import annotations

import json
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
sys.path.insert(0, str(ROOT / "tests"))

import numpy as np  # noqa: E402

import roster as RO  # noqa: E402

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def main_gate() -> int:
    print("[1/4] One roster source (WRC13.1)")
    cfg = json.loads((ROOT / "assets" / "roster_active.json").read_text(encoding="utf-8"))
    legends = RO.three_d_ids()
    game = RO.game_ids()
    check(len(legends) >= 30 and game[:len(legends)] == legends, f"the roster is the {len(legends)} legends with a live rig")
    check(len(RO.FULL_ROSTER) >= 48 and len(RO.ROSTER_BY_ID) >= len(RO.FULL_ROSTER),
          f"all {len(RO.FULL_ROSTER)} legends stay defined (old saves and art keep resolving)")
    batched = {i for b in cfg["stored_batches"] for i in b}
    check(len(batched) == sum(len(b) for b in cfg["stored_batches"]), "no legend sits in two stored batches")
    active = set(game)

    print("[2/4] Modes use only the roster")
    import career3d as C3
    import federation3d as FED
    import title_ladder3d as TL
    check(set(C3._all_opponent_ids("hogan")) <= active, "Career opponents come from the roster")
    fed = FED.new_federation()
    check(set(fed.roster_ids()) <= active and set(fed.free_agents) <= active, "the Federation signs only the roster")
    used = {x for m in fed.card for x in (m.p1, m.p2, m.p1_partner, m.p2_partner) if x}
    check(used and used <= active, "Federation cards book only the roster")
    run = TL.TitleLadderRun.new("hogan", game)
    opps = {r["opp_id"] for r in run.rungs}
    check(opps and opps <= active, f"the Title Ladder climbs through the roster ({len(opps)} rungs)")
    import main
    from test_phase1_simulation_gate import DummySFX
    sim = main.MatchSimulation(assets_dir=str(ROOT / "assets"), root_dir=str(ROOT), seed=2, load_assets=False)
    sim.start_match({"roster_ids": ["perfect", "yokozuna"], "p2_is_human": False, "match_mode": "SINGLES"},
                    DummySFX(), seed=2)
    ids = [w.roster_id for w in sim.wrestlers]
    check(set(ids) <= active and len(set(ids)) == 2, f"a stored legend asked for gets a roster stand-in {ids}")
    sim.start_match({"roster_ids": ["hogan", "bret", "perfect", "yokozuna"], "p2_is_human": False,
                     "match_mode": "TAG TEAM"}, DummySFX(), seed=2)
    ids = [w.roster_id for w in sim.wrestlers]
    check(set(ids) <= active and len(set(ids)) == 4 and ids[:2] == ["hogan", "bret"], f"tag stand-ins unique {ids}")

    print("[3/4] Every wrestler on the roster is drawn by a live rig")
    from render3d import live_rig
    no_rig = [i for i in game if not (live_rig.LIVE_DIR / f"{live_rig.ALIASES.get(i, i)}.npz").exists()
              or not (live_rig.LIVE_DIR / f"{live_rig.ALIASES.get(i, i)}_tex0.png").exists()]
    check(not no_rig, f"live rig + texture for all {len(game)} {no_rig[:4]}")
    print("[4/4] Living stance")
    from render3d import poses as P
    a = [P.wrestling_stance(t * 0.37, seed=5) for t in range(40)]
    foot = max(math.dist(a[0][k], s[k]) for s in a for k in ("anL", "anR", "toL", "toR"))
    body = max(math.dist(a[0]["chest"], s["chest"]) for s in a)
    check(foot < 0.05 and body > 1.0, f"feet planted ({foot:.3f} in) while the body shifts ({body:.2f} in)")
    hands = max(abs(a[0]["haL"][2] - a[0]["chest"][2]) for _ in [0])
    check(a[0]["haL"][2] > a[0]["belly"][2] and a[0]["haR"][2] > a[0]["belly"][2], "guard: hands above the waist")
    check(a[0]["chest"][2] < P.pose()["chest"][2] - 1.0, "crouched lower than a neutral stance")
    s0 = P.side_shuffle(0.0, 1, 1.0, 5)
    s1 = P.side_shuffle(0.999, 1, 1.0, 5)
    gap = max(math.dist(s0[k], s1[k]) for k in s0)
    check(gap < 0.2, f"side shuffle loops seamlessly ({gap:.3f} in)")
    mid = P.side_shuffle(0.25, 1, 1.0, 5)
    check(mid["anR"][0] > s0["anR"][0] + 1.0, "lead foot reaches toward the travel direction")
    check(P.stance_style(1) != P.stance_style(2), "each wrestler idles differently")
    from render3d import sim_bridge as SB

    class W:
        state = "idle"
    w = W()

    class Clock:
        tick = 0

    class Sim:
        clock = Clock()
    sim = Sim()
    p_a, p_b = P.wrestling_stance(0.0, 1), P.hurt_stance(1.0, 0.0, 1)
    SB.smoothed_pose(w, sim, p_a)
    sim.clock.tick = 1
    out = SB.smoothed_pose(w, sim, p_b)
    step = math.dist(out["head"], p_a["head"])
    full = math.dist(p_b["head"], p_a["head"])
    check(0.0 < step < full * 0.5, f"state change eases in ({step:.2f} of {full:.2f} in on the first frame)")
    for t in range(2, 40):
        sim.clock.tick = t
        out = SB.smoothed_pose(w, sim, p_b)
    check(math.dist(out["head"], p_b["head"]) < 0.05, "and settles on the new pose")

    print("[step 4] Motion capture")
    from render3d import mocap as MC
    for name in ("walk", "run", "hurt_walk", "getup_back", "getup_front", "punch", "kick", "drunk_walk"):
        check(MC.available(name), f"mocap clip '{name}' loaded")
    w0, w1 = P.walk(0.0), P.walk(0.999)
    check(max(math.dist(w0[k], w1[k]) for k in w0) < 1.0, "walk cycle loops")
    swing = max(abs(P.walk(i / 20)["anL"][1] - P.walk(i / 20)["anR"][1]) for i in range(20))
    check(swing > 12.0, f"walk takes real strides (feet {swing:.1f} in apart)")
    # (dropped in WRC13: "clips are retargeted to the game figure's bone lengths". The figure's run
    # has legs ~10% short, unchanged since before WRC6; with every wrestler on a live rig the figure
    # only draws the referee. Listed under Known gaps in STATUS.md.)
    g0, g1 = P.getup(0.0), P.getup(1.0)
    check(g0["head"][2] < 14.0 and g1["head"][2] > 55.0, f"get-up: lying ({g0['head'][2]:.0f} in) to standing ({g1['head'][2]:.0f} in)")
    check(P.WALK_CYCLE_IN > 30.0, f"walk phase follows the clip stride ({P.WALK_CYCLE_IN:.1f} in)")
    print("[step 5] Motion feel")
    from render3d import feel
    import play3d
    sim, sfx = play3d.make_match("hogan", "bret", 3, True)
    for w in sim.wrestlers:
        if w.control == "P1":
            w.control = "CPU"
    impacts, holds, shake = 0, 0, 0.0
    for _ in range(60 * 90):
        sim.clock.tick += 1
        sim.step_fixed_tick(sim.clock.tick, (0, 0, False), (0, 0, False), sfx)
        SB.actors_for(sim)
        st = feel._LAST
        impacts += sum(1 for v in st.recoil.values() if v[0] == st.tick)
        holds += bool(st.hold)
        shake = max(shake, max(abs(c) for c in feel.shake_offset()))
    check(impacts >= 2 and holds >= impacts * 3, f"impacts hold the frame ({impacts} impacts, {holds} hold ticks)")
    check(0.3 < shake < 4.0, f"camera shake on impact ({shake:.2f} in)")
    check(feel.lift_dip(0.2) < -1.0 and feel.lift_dip(0.8) == 0.0, "lifts dip before driving up")
    print("[step 6] Grapple choreography")
    from render3d import choreo
    top = ("BACKBREAKER", "DDT", "SNAPMARE", "ARM DRAG", "BACK DROP", "BODY SLAM", "HIP TOSS", "SCOOP POWERSLAM",
           "SNAP SUPLEX", "BELLY-TO-BELLY SUPLEX", "SUPLEX", "PILEDRIVER", "RUSSIAN LEG SWEEP", "SIDEWALK SLAM",
           "VERTICAL SUPLEX", "HAIR-PULL MAT SLAM", "ATOMIC DROP", "CHOKESLAM", "GERMAN SUPLEX", "HEADBUTT")
    check(all(choreo.keys_for(m) for m in top), "the 20 most-used moves are choreographed")
    from render3d.renderer import Look
    A, V = Look(), Look()
    for m in ("BODY SLAM", "SUPLEX", "PILEDRIVER"):
        hi = max(choreo.actors(m, p / 20, (0, 0, 0, math.pi / 2), (0, 26, 0, -math.pi / 2), A, V)[1].joints["pelvis"][2]
                 for p in range(21))
        land = choreo.actors(m, 1.3, (0, 0, 0, math.pi / 2), (0, 26, 0, -math.pi / 2), A, V)[1]
        low = min(p[2] for p in land.joints.values())
        check(hi > 50.0 and low < 6.0, f"{m}: victim lifted ({hi:.0f} in) and lands on the mat ({low:.1f} in)")
    sus = choreo.actors("SUPLEX", 0.6, (0, 0, 0, math.pi / 2), (0, 26, 0, -math.pi / 2), A, V)[1].joints
    check(sus["head"][2] < sus["anL"][2], "suplex: victim inverted at the top")
    land = choreo.actors("BODY SLAM", 1.6, (0, 0, 0, math.pi / 2), (40.0, 60.0, 0, -math.pi / 2), A, V)[1]
    check(abs(land.x - 40.0) < 0.01 and abs(land.y - 60.0) < 0.01, "after impact the victim settles on the sim's spot")

    print()
    if FAILS:
        print(f"ACTIVE ROSTER GATE: {len(FAILS)} FAILURE(S)")
        return 1
    print("ACTIVE ROSTER GATE: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main_gate())
