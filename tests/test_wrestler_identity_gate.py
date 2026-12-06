"""RC1.5 Gate: Wrestler Identity, Archetype Movesets, Speed/Tempo, Giant Poise, 3D Stances & CPU Profiles."""
from __future__ import annotations

import os
import sys
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pygame
pygame.init()
pygame.display.set_mode((1280, 720))

import play3d
import prototype as PR
import ratings as RT
import sim_grapple as SG
from render3d import alive, poses, strikes as SK


def _w(lid: str, wc: str = "heavy", damage: float = 0.0, state: str = "idle", combo_step: int = 0):
    return SimpleNamespace(
        roster_id=lid,
        weight_class=wc,
        damage=damage,
        state=state,
        combo_step=combo_step,
        attack_momentum=False,
        power_mult=1.0,
        mass=1.0,
        momentum=0.0,
        ai_style="",
    )


def main() -> None:
    PR.install()

    # 1. Speed, strike tempo & impact weight separation
    hbk = _w("hbk", "cruiser")
    bret = _w("bret", "cruiser")
    hogan = _w("hogan", "heavy")
    vader = _w("vader", "super_heavy")
    bundy = _w("bundy", "super_heavy")

    assert RT.sim3d_speed_mult(hbk) >= RT.sim3d_speed_mult(bundy) + 0.35, (
        RT.sim3d_speed_mult(hbk), RT.sim3d_speed_mult(bundy)
    )
    assert RT.strike_tempo_mult(hbk) < RT.strike_tempo_mult(bret) <= RT.strike_tempo_mult(hogan) < RT.strike_tempo_mult(vader)
    assert RT.strike_impact_mult(vader) > RT.strike_impact_mult(hbk) + 0.18
    print("[PASS] 1. Speed, strike tempo & impact power cleanly separate Cruisers, Technicians, Powerhouses & Giants")

    # 2. Press-#1 neutral strike identity
    assert SK.select_punch_move(0, legend="vader", strike_n=0) == "overhead_club"
    assert SK.select_punch_move(0, legend="flair", strike_n=0) == "backhand_chop"
    assert SK.select_punch_move(0, legend="razor", strike_n=0) == "right_hook"
    assert SK.select_punch_move(0, legend="hogan", strike_n=0) == "straight_punch"
    assert SK.select_punch_move(0, legend="bret", strike_n=0) == "jab"
    print("[PASS] 2. Neutral Press-#1 punch identity is distinct across Giant, Dirty Heel, Brawler, Powerhouse & Tech")

    # 3. Opening-bell lock-up grapple identity
    fresh_def = _w("bret", "cruiser", damage=0.0)
    assert PR.grapple_move("A", fresh_def, _w("hogan", "heavy"))[0] == "BODY SLAM"
    assert PR.grapple_move("A", fresh_def, _w("bret", "cruiser"))[0] == "ARM DRAG"
    assert PR.grapple_move("A", fresh_def, _w("hbk", "cruiser"))[0] == "HIP TOSS"
    assert PR.grapple_move("A", fresh_def, _w("razor", "heavy"))[0] == "HEADBUTT"
    assert PR.grapple_move("A", fresh_def, _w("flair", "heavy"))[0] == "EYE RAKE"
    print("[PASS] 3. Opening-bell 3D lock-up moves match each archetype from 0% damage")

    # 4. Giant / Super-Heavy Poise & Lift Resistance in live MatchSimulation
    sim, sfx = play3d.make_match("jannetty", "vader", seed=42, headless=True)
    jan, vad = sim.wrestlers[0], sim.wrestlers[1]
    assert vad.speed_mult < jan.speed_mult - 0.25, (vad.speed_mult, jan.speed_mult)
    # Fresh Vader shrugs off a light Step-0 punch from Jannetty (no hitstun!)
    vad.damage = 0.0
    vad.state = "idle"
    jan.combo_step = 0
    jan.attack_momentum = False
    jan.live_strike_id = "jab"
    vad.take_hit(jan, heavy=False, sfx=sfx, is_kick=False)
    assert str(vad.state) == "idle", f"Fresh Giant should shrug off Step-0 light jab, got state={vad.state}"
    assert vad.damage > 0.0, "Giant poise should still register reduced chip damage"
    # Kick or heavy strike DOES stagger Vader
    jan.live_strike_id = "superkick"
    vad.take_hit(jan, heavy=False, sfx=sfx, is_kick=True)
    assert str(vad.state) != "idle", "Kick should rock a fresh Giant!"
    # Lift resistance: fresh Vader harder to hoist than worn Vader
    vad.damage = 0.0
    edge_fresh = SG.size_edge(jan, vad)
    vad.damage = 50.0
    edge_worn = SG.size_edge(jan, vad)
    assert edge_fresh < edge_worn, (edge_fresh, edge_worn)
    print("[PASS] 4. Super-Heavyweight Poise & Heavy-Lift Resistance verified in live SIM3D")

    # 5. Five distinct 3D stance silhouettes with zero foot slide
    base = poses.stance(0.0)
    j_giant = alive.apply(base, "stance", 0.5, "vader")
    j_tech = alive.apply(base, "stance", 0.5, "bret")
    j_heel = alive.apply(base, "stance", 0.5, "flair")
    j_brawl = alive.apply(base, "stance", 0.5, "razor")
    # Technician crouches lower than Giant; Brawler holds dukes higher & further forward than Giant; feet stay planted!
    assert j_tech["pelvis"][2] < j_giant["pelvis"][2] - 1.0
    assert j_brawl["haL"][2] > j_giant["haL"][2] + 1.2 and j_brawl["haL"][1] > j_giant["haL"][1] + 3.0
    assert j_heel["haL"][2] > j_heel["haR"][2] + 1.5
    for jj in (j_giant, j_tech, j_heel, j_brawl):
        assert tuple(jj["anL"]) == tuple(base["anL"]) and tuple(jj["toR"]) == tuple(base["toR"])
    print("[PASS] 5. Distinct 3D stance silhouettes verified with 0.00in foot slide")

    # 6. Per-archetype CPU fighting profiles
    p_hbk = PR._cpu_profile(hbk)
    p_hogan = PR._cpu_profile(hogan)
    p_bret = PR._cpu_profile(bret)
    p_vader = PR._cpu_profile(vader)
    p_razor = PR._cpu_profile(_w("razor", "heavy"))
    assert p_hbk["top_rope_mult"] > p_hogan["top_rope_mult"] * 3.0
    assert p_bret["guard_mult"] > p_vader["guard_mult"] * 1.5
    assert p_bret["lockup_gap_mult"] < p_razor["lockup_gap_mult"]
    print("[PASS] 6. Per-archetype CPU fighting profiles verified")

    print("ALL 6 RC1.5 WRESTLER IDENTITY & ARCHETYPE FEEL GATES PASSED!")


if __name__ == "__main__":
    main()
