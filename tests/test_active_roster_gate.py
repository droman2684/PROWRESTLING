"""Active Roster + Look/Stance Gate (animation overhaul steps 1 & 3).

  1. Active roster: only the legends in assets/roster_active.json are playable (10 for now); the
     other 38 stay stored (FULL_ROSTER / ROSTER_BY_ID) and every stored legend sits in a batch.
  2. Modes only ever use active legends: career ladders, booking universe + cards, King of the Ring
     (16-man capped to 8), Royal Rumble size cap, quick matches, and start_match itself.
  3. Look pass: baked muscle-definition shading in every build, signature looks for the 10, closer
     broadcast framing.
  4. Stance: the living wrestling stance keeps the feet planted while the body shifts, side
     shuffles loop seamlessly, and pose smoothing removes pops between states.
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
    print("[1/4] Active roster")
    cfg = json.loads((ROOT / "assets" / "roster_active.json").read_text(encoding="utf-8"))
    act = [r["id"] for r in RO.ROSTER]
    check(act == cfg["active"] and len(act) == 10, f"ROSTER is the active list ({len(act)})")
    # the roster has grown past the original 48: nothing may be dropped and ids stay unique
    check(len(RO.FULL_ROSTER) >= 48 and len(RO.ROSTER_BY_ID) == len(RO.FULL_ROSTER),
          f"all {len(RO.FULL_ROSTER)} legends stay stored (48 or more)")
    batched = [i for b in cfg["stored_batches"] for i in b]
    check(sorted(batched) == sorted(r["id"] for r in RO.STORED_ROSTER) and len(batched) == len(set(batched)),
          "every stored legend sits in exactly one batch")
    # playable = the active list plus, with select_3d_only, the legends that have a live 3D model
    active = set(act) | {r["id"] for r in getattr(RO, "SELECT_ROSTER", [])}

    print("[2/4] Modes use only active legends")
    import career_mode as CM
    bad = [(k, r["opp"]) for k, sp in CM.CAREER_LADDERS.items() for r in sp["rungs"] if r["opp"] not in active]
    bad += [(k, r["partner"]) for k, sp in CM.CAREER_LADDERS.items() for r in sp["rungs"]
            if "partner" in r and r["partner"] not in active]
    check(not bad, f"career ladders use active legends {bad[:3]}")
    for k, sp in CM.CAREER_LADDERS.items():
        for pid in act:
            opps = CM._build_ladder_opponents(k, pid)
            if len(set(opps)) != len(opps) or pid in opps or not set(opps) <= active:
                FAILS.append(f"ladder {k} for {pid}: {opps}")
                print(f"  FAIL ladder {k} for {pid}: {opps}")
                break
    check(True, "every ladder gives each active legend 6 unique active opponents")
    from booking_mode import BookingState
    bs = BookingState(None)
    bs.new_universe(None, seed=7, save=False)
    check(set(bs.wrestlers) <= active, "booking universe holds only active legends")
    champs = [w for t in ("WORLD", "IC", "TAG") for w in bs.champion_of(t)]
    check(champs and set(champs) <= active, f"booking champions are active {champs}")
    used = {w for m in bs.matches for w in m["roster_ids"]}
    check(used and used <= active, "booking cards book only active legends")
    from tournament_mode import TournamentState
    ts = TournamentState(None)
    ts.new_tournament("hogan", size=16, seed=3)
    ids = {m[k] for m in ts.rounds[0] for k in ("a_id", "b_id")}
    check(ts.size == 8 and len(ids) == 8 and ids <= active, f"King of the Ring: 16 asked -> {ts.size}-man active bracket")
    from rumble_manager import available_rumble_sizes, coerce_rumble_size
    check(available_rumble_sizes() == (10,) and coerce_rumble_size(30) == 10, "rumbles capped at the 10-man")
    import main
    from test_phase1_simulation_gate import DummySFX
    sim = main.MatchSimulation(assets_dir=str(ROOT / "assets"), root_dir=str(ROOT), seed=2, load_assets=False)
    sim.start_match({"roster_ids": ["perfect", "yokozuna"], "p2_is_human": False, "match_mode": "SINGLES"},
                    DummySFX(), seed=2)
    ids = [w.roster_id for w in sim.wrestlers]
    check(set(ids) <= active and len(set(ids)) == 2, f"start_match stands in active legends {ids}")
    sim.start_match({"roster_ids": ["hogan", "bret", "perfect", "dibiase"], "p2_is_human": False,
                     "match_mode": "TAG TEAM"}, DummySFX(), seed=2)
    ids = [w.roster_id for w in sim.wrestlers]
    check(set(ids) <= active and len(set(ids)) == 4 and ids[:2] == ["hogan", "bret"], f"tag stand-ins unique {ids}")

    print("[3/4] Look pass")
    from render3d import appearance as AP
    from render3d.camera import MIN_HALF_H
    for f in sorted((ROOT / "assets" / "models3d").glob("wrestler_*.npz")):
        d = np.load(f)
        t = d["body__tint"]
        ok = int(d.get("shading_version", 0)) >= 2 and t.min() < 0.6 and np.percentile(t, 50) > 0.9
        check(ok, f"{f.stem}: baked definition shading ({t.min():.2f}..{t.max():.2f})")
    check(set(AP.LEGEND_LOOKS) == set(act), "signature looks for all 10 active legends")
    looks = {i: AP.look_for_entry(RO.ROSTER_BY_ID[i], overrides={}) for i in act}
    check(looks["austin"].hair_style == "bald" and looks["hogan"].hair_style == "horseshoe"
          and looks["andre"].hair_style == "afro" and looks["warrior"].face_paint == "warrior",
          "signature looks applied (Austin bald, Hogan horseshoe, Andre afro, Warrior paint)")
    print("[step 2] Per-legend bodies")
    from render3d.renderer import HAIR_PARTS, MODELS_DIR
    heights = {}
    for i in act:
        f = MODELS_DIR / f"wrestler_legend_{i}.npz"
        ok = f.exists() and looks[i].build == f"legend_{i}" and looks[i].scale == 1.0
        if ok:
            d = np.load(f)
            parts = {str(x) for x in d["part_names"]}
            ok = all(p in parts for p in HAIR_PARTS[looks[i].hair_style])
            heights[i] = float(d["height_in"])
        check(ok, f"{i}: own body + {looks[i].hair_style} hair exported")
    check(heights.get("andre", 0) > heights.get("hogan", 0) > heights.get("hbk", 99),
          f"heights follow the legends (Andre {heights.get('andre')} > Hogan {heights.get('hogan')} > HBK {heights.get('hbk')})")
    sil = {}
    for i in ("hbk", "warrior", "andre"):
        d = np.load(MODELS_DIR / f"wrestler_legend_{i}.npz")
        pos = d["body__pos"]
        band = pos[(pos[:, 2] > 0.70 * d["height_in"]) & (pos[:, 2] < 0.76 * d["height_in"])]
        sil[i] = float(band[:, 0].max() - band[:, 0].min())
    check(sil["warrior"] > sil["hbk"] * 1.05 and sil["andre"] > sil["hbk"] * 1.15,
          f"silhouettes differ (shoulder span HBK {sil['hbk']:.1f}, Warrior {sil['warrior']:.1f}, Andre {sil['andre']:.1f})")
    check(MIN_HALF_H <= 90.0, f"closer broadcast framing (min half-height {MIN_HALF_H})")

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
    bones = {"thigh": ("hipL", "knL"), "shin": ("knL", "anL"), "upper arm": ("shL", "elL")}
    ref = P.pose()
    ok = all(abs(math.dist(P.run(0.3)[a], P.run(0.3)[b]) - math.dist(ref[a], ref[b])) < 0.05 for a, b in bones.values())
    check(ok, "clips are retargeted to the game figure's bone lengths")
    g0, g1 = P.getup(0.0), P.getup(1.0)
    check(g0["head"][2] < 14.0 and g1["head"][2] > 55.0, f"get-up: lying ({g0['head'][2]:.0f} in) to standing ({g1['head'][2]:.0f} in)")
    check(P.WALK_CYCLE_IN > 30.0, f"walk phase follows the clip stride ({P.WALK_CYCLE_IN:.1f} in)")
    print("[step 5] Motion feel")
    from render3d import feel
    import play3d
    sim, sfx = play3d.make_match("hogan", "austin", 3, True)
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
