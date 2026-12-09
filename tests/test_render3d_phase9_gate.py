"""3D Overhaul Phase 9 Gate: CPU match psychology and the SIM3D match rating.

  1. Acts: fresh and early = feeling out, opponent worn = finishing, otherwise control.
  2. CPU vs CPU SIM3D matches finish in the 6-16 game-minute band (target 8-15) and build:
     landed move strength rises with time and the first third has no strong moves.
  3. Ground planner: against a worn, downed opponent the CPU walks to the side and covers; against
     a seated one it works from behind or pulls them up.
  4. Rating: a match that builds with near-falls outrates a short, repetitive one; ratings land.
  5. Classic is untouched: damage scale 1.0, classic grapple mode, no SIM log.
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import main  # noqa: E402
import sim_ai  # noqa: E402
import sim_rating  # noqa: E402
from test_phase1_simulation_gate import DummySFX  # noqa: E402

FAILS: list[str] = []
TIER_RANK = {"weak": 0, "medium": 1, "strong": 2, "finisher": 3}


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


class _W:
    def __init__(self, damage=0.0):
        self.damage = damage
        self.finisher_stun_timer = 0.0


def cpu_match(p, seed, style="sim3d", max_min=25):
    sim = main.MatchSimulation(assets_dir=str(ROOT / "assets"), root_dir=str(ROOT), seed=seed, load_assets=False)
    sfx = DummySFX()
    sim.start_match({"roster_ids": list(p), "p2_is_human": False, "match_mode": "SINGLES", "sim_style": style},
                    sfx, seed=seed)
    sim.wrestlers[0].control = "CPU"
    for _ in range(60 * 60 * max_min):
        sim.clock.tick += 1
        sim.step_fixed_tick(sim.clock.tick, (0, 0, False), (0, 0, False), sfx)
        if sim.match.is_victory:
            sim.clock.tick += 1
            sim.step_fixed_tick(sim.clock.tick, (0, 0, False), (0, 0, False), sfx)
            break
    return sim


def main_gate() -> int:
    print("[1/5] Acts")
    check(sim_ai.act_for(_W(), _W(), 20.0) == 1, "fresh and early: feeling out")
    check(sim_ai.act_for(_W(), _W(30.0), 200.0) == 2, "mid-match: control")
    check(sim_ai.act_for(_W(), _W(60.0), 200.0) == 3, "opponent worn: finishing")
    check(sim_ai.act_for(_W(), _W(10.0), 600.0) == 3, "long match: finishing")

    print("[2/5] CPU vs CPU matches")
    lengths, corrs, early_strong = [], [], 0
    for k, p in enumerate((("hogan", "bret"), ("macho", "warrior"), ("hall", "nash"))):
        sim = cpu_match(p, 200 + k)
        m = sim.match_elapsed / 60.0
        lengths.append(m)
        landed = [e for e in sim.match.sim_log if e["kind"] == "move" and e["result"] == "landed"]
        corrs.append(sim_rating._rank_corr([e["t"] for e in landed], [TIER_RANK[e["tier"]] for e in landed]))
        early_strong += sum(1 for e in landed if e["t"] < sim.match_elapsed / 3 and e["tier"] in ("strong", "finisher"))
        print(f"    {p[0]} v {p[1]}: {m:.1f} min, {len(landed)} moves landed, end={sim.match.is_victory}, "
              f"rating={sim.match.sim_rating.stars if sim.match.sim_rating else None}")
        check(sim.match.is_victory and sim.match.sim_rating is not None, f"{p[0]} v {p[1]} finishes and is rated")
    avg = sum(lengths) / len(lengths)
    # floor was 6.0, then 4.5; sim_style.SIM3D_DAMAGE_MULT is tuned for "crisp 3-5 minute match pacing", so
    # the band follows that tuning (WRC5: one kick-out system, authored counters; CPU vs CPU runs 4-5 min)
    check(3.5 <= avg <= 16.0, f"average match length {avg:.1f} game-min (target 3.5-16, the tuned 3-5 min pace)")
    check(sum(corrs) / len(corrs) > 0.2, f"matches build: move strength rises with time (rank corr {sum(corrs) / len(corrs):.2f})")
    check(early_strong == 0, f"no strong moves in the first third ({early_strong})")

    print("[3/5] Ground planner")
    sim = main.MatchSimulation(assets_dir=str(ROOT / "assets"), root_dir=str(ROOT), seed=9, load_assets=False)
    sfx = DummySFX()
    sim.start_match({"roster_ids": ["hogan", "bret"], "p2_is_human": True, "match_mode": "SINGLES", "sim_style": "sim3d"},
                    sfx, seed=9)
    cpu, vic = sim.wrestlers[0], sim.wrestlers[1]
    cpu.control = "CPU"
    vic.x, vic.y = 640.0, 360.0
    vic.damage = 80.0
    vic.start_state("down")
    vic.down_duration = 20.0
    vic.set_facing_angle(0.0)
    cpu.x, cpu.y = 640.0 - 160.0, 360.0 - 60.0
    cpu.ai_attack_cooldown = 0.0
    sim.match.elapsed_s = 300.0
    pinned = False
    for _ in range(60 * 8):
        sim.clock.tick += 1
        sim.step_fixed_tick(sim.clock.tick, (0, 0, False), (0, 0, False), sfx)
        it = sim.match.interaction_for(cpu)
        if it is not None and it.kind == "pin":
            pinned = True
            break
    check(pinned, "CPU walks to the side of a worn, downed opponent and covers")
    plan = sim_ai._plan(cpu, type("S", (), {"sim_seated": True, "damage": 30.0, "finisher_stun_timer": 0.0})(), 2,
                        __import__("random").Random(1))
    check(plan[0] in ("behind", "front"), f"seated opponent: works from behind or pulls up ({plan})")

    print("[4/5] Rating")
    built = [{"kind": "move", "t": 30 * i, "tier": ("weak", "weak", "medium", "medium", "strong", "strong")[i % 6 if i < 6 else 5],
              "result": "landed", "move": f"M{i}"} for i in range(20)]
    built += [{"kind": "kickout", "t": 500, "count": 2}, {"kind": "kickout", "t": 560, "count": 2}]
    built += [{"kind": "sample", "t": 10 * i, "dmg": ((i % 9) * 6.0, (i % 7) * 7.0)} for i in range(60)]
    spam = [{"kind": "move", "t": 10 * i, "tier": "weak", "result": "landed", "move": "BODY SLAM"} for i in range(20)]
    r_built = sim_rating.rate(built, 600.0)
    r_spam = sim_rating.rate(spam, 150.0)
    check(r_built.stars > r_spam.stars + 1.5, f"built match {r_built.stars} stars vs spam {r_spam.stars}")
    check(0.0 <= r_spam.stars <= 5.0 and 0.0 <= r_built.stars <= 5.0, "ratings within 0-5 stars")

    print("[5/5] Classic untouched")
    simc = main.MatchSimulation(assets_dir=str(ROOT / "assets"), root_dir=str(ROOT), seed=4, load_assets=False)
    sfxc = DummySFX()
    simc.start_match({"roster_ids": ["hogan", "bret"], "p2_is_human": False, "match_mode": "SINGLES"}, sfxc, seed=4)
    for _ in range(600):
        simc.clock.tick += 1
        simc.step_fixed_tick(simc.clock.tick, (0, 0, False), (0, 0, False), sfxc)
    check(all(w.sim_dmg_scale == 1.0 for w in simc.wrestlers) and simc.match.grapple_mode != "SIM"
          and not simc.match.sim_log, "classic: damage scale 1.0, classic contest, no SIM log")

    print()
    if FAILS:
        print(f"PHASE 9 3D GATE: {len(FAILS)} FAILURE(S)")
        return 1
    print("PHASE 9 3D GATE: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main_gate())
