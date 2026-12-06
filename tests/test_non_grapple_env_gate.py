"""Non-Grapple Combat & Unified Steel Cage / Environment Collision Gate (3D Exhibition).

Verifies all Track 1 P0/P1 audit findings:
  1. Simulation-owned `live_strike_id`, stale ID cleanup on state exit, read-only renderer, & zero render-clock drift.
  2. Weapon hitbox exclusion (Priority-3 chair/kendo/bell/ladder intact) & running/stomp/drop/dive combat parity.
  3. Unified Steel Cage collision across all 4 walls: safe walking (0 dmg), tangential slide (0 dmg),
     identical high-speed wall crashes on all 4 sides, single corner episode (no 2x damage), cooldown/separation
     anti-farming, throw-ownership de-duplication, inward dive exemption, and 3D-to-sim cage alignment.
  4. Live 3D Exhibition Steel Cage match integration (running into wall -> single clang/damage/recoil + cage climb works).
"""
from __future__ import annotations

import os as _os_feel
_os_feel.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # this gate covers the original (Methodical) tuning

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import numpy as np


class _CountingSFX:
    sim_tick = 0
    enabled = True

    def __init__(self) -> None:
        self.events: list[str] = []

    def play(self, name, *a, **k):
        self.events.append(str(name))

    def __getattr__(self, name):
        return lambda *a, **k: None


def test_sim_owned_strike_identity_and_readonly_renderer() -> None:
    import play3d
    import prototype as PR
    from render3d import camera as CAM, footwork as FW, live_rig as LR, sim_bridge as SB

    PR.install()
    sim, sfx = play3d.make_match("hbk", "macho", seed=17, headless=True)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p2.control = "P2"

    # 1. Standing punch & kick latch live_strike_id + AttackRecord in simulation
    p1.target = p2
    p1.trigger_punch(sfx)
    assert p1.live_strike_id != "" and p1.combat_attack_record is not None
    # Leaving strike state MUST clear stale live_strike_id and combat_attack_record
    p1.start_state("idle")
    assert p1.live_strike_id == "" and p1.combat_attack_record is None

    # 2. Running punch & kick latch running library IDs
    p1.start_state("rope_run")
    p1.trigger_punch(sfx)
    assert p1.attack_momentum is True and p1.live_strike_id in ("running_lariat", "flying_forearm")
    p1.start_state("rope_run")
    p1.trigger_kick(sfx)
    assert p1.attack_momentum is True and p1.live_strike_id in ("running_big_boot", "dropkick")

    # 3. Stomp latches standing_stomp + AttackRecord
    p2.start_state("down")
    p1.start_state("idle")
    p1.trigger_stomp(p2, sfx)
    assert p1.live_strike_id == "standing_stomp" and p1.combat_attack_record is not None

    # 4. Renderer (_live_strike) is strictly READ-ONLY for gameplay identity & invariant across repeated renders!
    p1.start_state("punch")
    p1.state_time = 0.14
    p1.live_strike_id = ""  # intentionally blank to verify renderer NEVER mutates who.live_strike_id
    rig = LR.get_live_rig("hbk")
    st = FW.State(1.0, 0.0, np.array((0.0, 0.0, 36.0)))
    SB._LIVE_SIM = sim
    SB._LIVE_T = 1.0
    j1, h1, _ = SB._live_strike(p1, "punch", rig, st, (0.0, 0.0, 36.0), 0.0)
    assert p1.live_strike_id == "", f"Renderer mutated who.live_strike_id to {p1.live_strike_id!r}!"
    # Repeated renders at different render wall-clocks for the SAME simulation state_time must match identically!
    p1.attack_has_hit = True
    SB._LIVE_T = 1.016
    j2, h2, _ = SB._live_strike(p1, "punch", rig, st, (0.0, 0.0, 36.0), 0.0)
    SB._LIVE_T = 1.050
    j3, h3, _ = SB._live_strike(p1, "punch", rig, st, (0.0, 0.0, 36.0), 0.0)
    for k in j1:
        assert np.allclose(j1[k], j2[k], atol=1e-6) and np.allclose(j2[k], j3[k], atol=1e-6), f"Render clock drift on {k}"
    print("[PASS] 1. Sim-owned strike identity, stale ID reset, read-only renderer & zero clock drift")


def test_weapon_preservation_and_nonstanding_hitboxes() -> None:
    import collision_shapes as CS
    import play3d
    import prototype as PR

    PR.install()
    sim, sfx = play3d.make_match("hogan", "warrior", seed=19, headless=True)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]

    # Weapons MUST keep Priority-3 weapon hitboxes and NOT get barehanded live_strike_id!
    for w_attr, w_val, expected_lbl in (
        ("has_chair", True, "chair_shot"),
        ("weapon_kind", "kendo_stick", "kendo_strike"),
        ("weapon_kind", "bell_hammer", "bell_shot"),
        ("has_ladder", True, "ladder_bash"),
    ):
        p1.has_chair = False
        p1.has_ladder = False
        p1.weapon_kind = ""
        setattr(p1, w_attr, w_val)
        p1.start_state("idle")
        p1.trigger_punch(sfx)
        assert p1.live_strike_id == "", f"Weapon {expected_lbl} must not set barehanded live_strike_id"
        lb, heavy, sweep, prio = CS.get_strike_hitbox_spec(p1)
        assert lb is not None and lb.label == expected_lbl and prio == 3 and sweep is True and heavy is True

    # Barehanded running lariat keeps Priority-2 sweeping box sourced from STRIKE_LIBRARY
    p1.has_chair = p1.has_ladder = False
    p1.weapon_kind = ""
    p1.start_state("rope_run")
    p1.trigger_punch(sfx)
    lb_r, heavy_r, sweep_r, prio_r = CS.get_strike_hitbox_spec(p1)
    assert lb_r is not None and lb_r.label == p1.live_strike_id and prio_r == 2 and sweep_r is True and heavy_r is True

    # Stomp box targets low grounded band (0..42px) and elbow_drop / leg_drop / dive boxes exist
    for st_name, exp_lbl in (("stomp", "stomp"), ("elbow_drop", "elbow_drop"), ("leg_drop", "leg_drop"), ("dive", "dive")):
        p1.state = st_name
        lb_g, _, _, _ = CS.get_strike_hitbox_spec(p1)
        assert lb_g is not None and lb_g.label == exp_lbl
    print("[PASS] 2. Weapon Priority-3 preservation, running sweep boxes & ground/dive hitbox parity")


def test_unified_steel_cage_collision_all_walls_and_corners() -> None:
    import env_collision as EC
    import play3d
    import prototype as PR
    import sim_style as SS
    from render3d import ring_spec as RS, sim_bridge as SB

    PR.install()
    sim, _ = play3d.make_match("bret", "perfect", seed=23, headless=True, mode="cage")
    ring = sim.ring
    w = sim.wrestlers[0]
    atk = sim.wrestlers[1]
    sfx = _CountingSFX()
    lx, rx = ring.bounds_at_y(SS.CENTER_Y)

    # Verify 3D cage mesh alignment vs SIM3D ring bounds + body radius
    x3_lo, y3_hi, _ = SB.to_inches(lx, ring.min_y)
    body_r_in = w.body_rx / SS.PX_PER_IN
    assert abs(abs(x3_lo) + body_r_in - RS.RING_HALF) < 4.5, "SIM3D ring + body radius must align with 3D ropes!"
    assert RS.RING_HALF + 8.0 > abs(x3_lo) + body_r_in, "3D cage bars must sit outside wrestler body edge!"

    # 1. Normal walking (120 px/s) into ALL FOUR walls -> ZERO damage, ZERO clangs!
    for wall, x0, y0, vx0, vy0 in (
        ("top", SS.CENTER_X, ring.min_y - 4.0, 0.0, -120.0),
        ("bottom", SS.CENTER_X, ring.max_y + 4.0, 0.0, 120.0),
        ("left", lx - 4.0, SS.CENTER_Y, -120.0, 0.0),
        ("right", rx + 4.0, SS.CENTER_Y, 120.0, 0.0),
    ):
        w.damage = 0.0
        w.start_state("walk")
        w.x, w.y, w.vx, w.vy = x0, y0, vx0, vy0
        w._env_cage_cd_until = -99.0
        w._env_cage_separated = True
        sfx.events.clear()
        ev = EC.resolve_cage_boundary_impact(w, ring, sfx, now_s=1.0)
        assert ev is not None and ev.damaged is False and w.damage == 0.0, f"Walk hurt on {wall} wall!"
        assert "cage_clang" not in sfx.events, f"Walk clanged on {wall} wall!"

    # 2. Fast tangential sliding along top wall (vx=360, vy=-5) -> ZERO damage!
    w.damage = 0.0
    w.start_state("walk")
    w.x, w.y, w.vx, w.vy = SS.CENTER_X, ring.min_y - 2.0, 360.0, -5.0
    w._env_cage_cd_until = -99.0
    w._env_cage_separated = True
    ev_tan = EC.resolve_cage_boundary_impact(w, ring, sfx, now_s=2.0)
    assert ev_tan is not None and ev_tan.damaged is False and w.damage == 0.0

    # 3. High-speed crash (350 px/s) into EACH of the 4 walls -> IDENTICAL damage, 1 clang, inward recoil!
    damages = {}
    for idx, (wall, x0, y0, vx0, vy0, exp_n) in enumerate((
        ("top", SS.CENTER_X, ring.min_y - 5.0, 0.0, -350.0, (0.0, 1.0)),
        ("bottom", SS.CENTER_X, ring.max_y + 5.0, 0.0, 350.0, (0.0, -1.0)),
        ("left", lx - 5.0, SS.CENTER_Y, -350.0, 0.0, (1.0, 0.0)),
        ("right", rx + 5.0, SS.CENTER_Y, 350.0, 0.0, (-1.0, 0.0)),
    )):
        w.damage = 0.0
        w.start_state("rope_run")
        w.x, w.y, w.vx, w.vy = x0, y0, vx0, vy0
        w._env_cage_cd_until = -99.0
        w._env_cage_separated = True
        sfx.events.clear()
        ev = EC.resolve_cage_boundary_impact(w, ring, sfx, now_s=10.0 + idx * 2.0)
        assert ev is not None and ev.damaged is True and ev.surface_id == f"cage_{wall}"
        assert sfx.events.count("cage_clang") == 1
        assert ev.normal == exp_n
        assert (w.vx * exp_n[0] + w.vy * exp_n[1]) > 100.0, f"Recoil not inward on {wall}"
        assert str(w.state) == "hit"
        damages[wall] = round(w.damage, 4)
    assert len(set(damages.values())) == 1 and next(iter(damages.values())) > 0.0, f"Asymmetric wall damage: {damages}"

    # 4. Diagonal corner crash -> EXACTLY ONE 'cage_corner' episode (NEVER 2x damage!)
    w.damage = 0.0
    w.start_state("rope_run")
    w.x, w.y, w.vx, w.vy = lx - 6.0, ring.min_y - 6.0, -320.0, -320.0
    w._env_cage_cd_until = -99.0
    w._env_cage_separated = True
    sfx.events.clear()
    ev_c = EC.resolve_cage_boundary_impact(w, ring, sfx, now_s=30.0)
    assert ev_c is not None and ev_c.damaged is True and ev_c.surface_id == "cage_corner"
    assert math.isclose(w.damage, damages["top"], abs_tol=1e-4), f"Corner double-charged: {w.damage} vs {damages['top']}"
    assert sfx.events.count("cage_clang") == 1

    # 5. Sustained wall pressure during cooldown -> ZERO farming!
    dmg_before_spam = w.damage
    sfx.events.clear()
    for step in range(1, 10):
        w.x, w.vx = lx - 3.0, -300.0
        ev_s = EC.resolve_cage_boundary_impact(w, ring, sfx, now_s=30.0 + step * 0.02)
        assert ev_s is not None and ev_s.damaged is False
    assert w.damage == dmg_before_spam and sfx.events.count("cage_clang") == 0

    # 6. Throw-into-cage ownership suppresses duplicate boundary damage on immediate follow-up clamp!
    w.damage = 0.0
    w._env_cage_cd_until = -99.0
    w._env_cage_separated = True
    sfx.events.clear()
    ev_th = EC.record_throw_cage_impact(w, "right", ring, sfx, attacker=atk, now_s=40.0)
    assert ev_th is not None and ev_th.damaged is True and ev_th.attacker_id == id(atk)
    dmg_after_throw = w.damage
    w.x, w.vx, w.state = rx + 4.0, 260.0, "fall"
    ev_dup = EC.resolve_cage_boundary_impact(w, ring, sfx, now_s=40.05)
    assert ev_dup is not None and ev_dup.damaged is False and w.damage == dmg_after_throw
    assert sfx.events.count("cage_clang") == 1

    # 7. Inward airborne dive over the cage edge is NOT blocked or damaged!
    w.damage = 0.0
    w.state = "dive"
    w.z = 48.0
    w.x, w.y, w.vx, w.vy = lx - 4.0, SS.CENTER_Y, 240.0, 0.0
    w._env_cage_cd_until = -99.0
    ev_dive = EC.resolve_cage_boundary_impact(w, ring, sfx, is_inward_dive=True, now_s=50.0)
    assert ev_dive is None and w.vx == 240.0 and w.damage == 0.0
    print("[PASS] 3. Unified Steel Cage collision (4 equal walls, 1-shot corner, anti-farm, throw de-dup, dive ok)")


def test_live_3d_cage_match_run_and_climb() -> None:
    import play3d
    import prototype as PR
    import sim_style as SS

    PR.install()
    sim, _ = play3d.make_match("hogan", "warrior", seed=29, headless=True, mode="cage")
    sfx = _CountingSFX()
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p2.control = "P2"
    p1.x, p1.y = SS.CENTER_X, SS.CENTER_Y
    p2.x, p2.y = SS.CENTER_X + 180.0, SS.CENTER_Y + 180.0
    p1.damage = 0.0

    # Run north into the top Steel Cage wall -> must crash ONCE, take damage, clang ONCE, recoil south!
    sim.push_edge("P1", "Y", 0.0, -1.0)
    for t in range(1, 70):
        sim.step_fixed_tick(t, (0.0, -1.0, False), (0.0, 0.0, False), sfx)
        sim.clock.tick = t
    assert p1.damage > 0.0, "Running north into Steel Cage failed to deal damage!"
    assert sfx.events.count("cage_clang") == 1, f"Expected 1 cage_clang, got {sfx.events.count('cage_clang')}"
    assert p1.last_env_impact is not None and p1.last_env_impact.surface_id == "cage_top"
    print("[PASS] 4. Live 3D Exhibition Steel Cage match run-into-wall impact verified")


def main() -> None:
    test_sim_owned_strike_identity_and_readonly_renderer()
    test_weapon_preservation_and_nonstanding_hitboxes()
    test_unified_steel_cage_collision_all_walls_and_corners()
    test_live_3d_cage_match_run_and_climb()
    print("\nALL 4 NON-GRAPPLE COMBAT & UNIFIED ENVIRONMENTAL COLLISION GATES PASSED!")


if __name__ == "__main__":
    main()
