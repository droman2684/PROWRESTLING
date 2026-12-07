"""Batch 1 Signature Finisher Verification Gate:
  1. Hulk Hogan — ATOMIC LEG DROP (4-beat Big Boot -> Rope Rebound -> High Leap & Leg Drop -> Fist-Pump; downed trigger)
  2. The Undertaker — TOMBSTONE PILEDRIVER (Throat-Slash -> Scoop -> Belly-to-Belly Inverted Hang -> Kneeling Drop -> Rest In Peace Pin + commentary)
  3. Bret "The Hitman" Hart — SHARPSHOOTER (3-beat Step-Through -> 180-deg Turnover -> Deep Sit-Down Crank + rope-crawl reach; downed trigger)
"""
from __future__ import annotations

import math
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import numpy as np

from render3d import arena, grapple_library as GL, sim_bridge as SB
from render3d.live_rig import LiveRig


def test_1_pattern_resolution_and_library_integrity() -> None:
    assert len(GL.GRAPPLE_ORDER) == 12
    assert GL.match_grapple_id("ATOMIC LEG DROP") == "atomic_leg_drop"
    assert GL.match_grapple_id("HOLLYWOOD LEG DROP") == "atomic_leg_drop"
    assert GL.match_grapple_id("TOMBSTONE PILEDRIVER") == "tombstone_piledriver"
    assert GL.match_grapple_id("PILEDRIVER") == "piledriver"
    print("[PASS] 1. Batch 1 pattern resolution (atomic_leg_drop, tombstone_piledriver, generic piledriver intact)")


def test_2_hogan_atomic_leg_drop_biomechanics() -> None:
    F = float(arena.MAT_H)
    hogan = LiveRig("hogan")
    bret = LiveRig("bret")
    g = GL.get_grapple("atomic_leg_drop")
    peak_z = -1e9
    for i in range(25):
        p = g.end_p * (i / 24.0)
        res = GL.evaluate_grapple_pair(g, p, hogan, bret, (0.0, 0.0, 0.0, 0.0), F, t_clock=p)
        assert np.all(np.isfinite(res["atk_skin"])), f"NaN Hogan skin at p={p}"
        assert np.all(np.isfinite(res["vic_skin"])), f"NaN victim skin at p={p}"
        min_az = GL._mesh_min_z_world(hogan, res["atk_skin"], res["atk_foot"], res["atk_facing"])
        min_vz = GL._mesh_min_z_world(bret, res["vic_skin"], res["vic_foot"], res["vic_facing"])
        assert min_az >= F - 2.0, f"Hogan sank below mat at p={p}: {min_az} < {F}"
        assert min_vz >= F - 2.0, f"Victim sank below mat at p={p}: {min_vz} < {F}"
        hips_z = GL._bone_world_pos(hogan, res["atk_skin"], res["atk_foot"], res["atk_facing"], "Hips")[2]
        peak_z = max(peak_z, float(hips_z))
    # Verify Hogan actually leaps high during Beat 3 (hips well above standing ~40 in + MAT_H)
    assert peak_z >= F + 48.0, f"Hogan leg drop leap too low: {peak_z - F:.1f} in"
    assert not GL.attacker_ends_down(g), "Hogan should finish popped up in fist-pump stance, not lying down!"
    print(f"[PASS] 2. Hogan Atomic Leg Drop biomechanics (4-beat Big Boot -> Rebound -> Leap {peak_z - F:.1f}\" -> Fist-Pump)")


def test_3_undertaker_tombstone_and_rip_pin() -> None:
    F = float(arena.MAT_H)
    taker = LiveRig("undertaker")
    bret = LiveRig("bret")
    g = GL.get_grapple("tombstone_piledriver")
    kneel_res = None
    for i in range(25):
        p = g.end_p * (i / 24.0)
        res = GL.evaluate_grapple_pair(g, p, taker, bret, (0.0, 0.0, 0.0, 0.0), F, t_clock=p)
        assert np.all(np.isfinite(res["atk_skin"])), f"NaN Taker skin at p={p}"
        assert np.all(np.isfinite(res["vic_skin"])), f"NaN victim skin at p={p}"
        min_az = GL._mesh_min_z_world(taker, res["atk_skin"], res["atk_foot"], res["atk_facing"])
        min_vz = GL._mesh_min_z_world(bret, res["vic_skin"], res["vic_foot"], res["vic_facing"])
        assert min_az >= F - 2.0, f"Taker sank below mat at p={p}: {min_az} < {F}"
        assert min_vz >= F - 2.0, f"Victim sank below mat at p={p}: {min_vz} < {F}"
        if abs(p - 1.0) <= 0.06:
            kneel_res = res
    assert kneel_res is not None
    # Verify inverted victim at kneeling impact: victim's head is BELOW victim's hips!
    v_head_z = GL._bone_world_pos(bret, kneel_res["vic_skin"], kneel_res["vic_foot"], kneel_res["vic_facing"], "Head")[2]
    v_hips_z = GL._bone_world_pos(bret, kneel_res["vic_skin"], kneel_res["vic_foot"], kneel_res["vic_facing"], "Hips")[2]
    assert v_head_z < v_hips_z - 10.0, f"Victim not inverted at Tombstone impact: head={v_head_z:.1f} hips={v_hips_z:.1f}"

    # Verify Undertaker commentary line exists
    from commentary import LEGEND_FINISHER_LINES
    assert "undertaker" in LEGEND_FINISHER_LINES and "TOMBSTONE" in LEGEND_FINISHER_LINES["undertaker"][0]

    # Verify Rest In Peace live pin pose evaluates cleanly without NaN
    class _DummyW:
        def __init__(self, rid, x, y, ang):
            self.roster_id = rid
            self.x, self.y, self.z = x, y, 0.0
            self.outside_ring = False
            self.facing_angle = ang
            self.proto_rip_pin = (rid == "undertaker")
            self.state = "pin_atk" if rid == "undertaker" else "pin_vic"
            self.damage = 75.0
            self.stamina = 60.0

    class _DummyIt:
        def __init__(self, a, v):
            self.kind = "pin"
            self.actor = a
            self.victim = v
            self.timer = 0.8

    it_rip = _DummyIt(_DummyW("undertaker", 640.0, 360.0, 0.0), _DummyW("bret", 660.0, 360.0, 0.0))
    items = SB._live_rip_pin(it_rip)
    assert len(items) == 2, f"Expected 2 live items from _live_rip_pin, got {len(items)}"
    print("[PASS] 3. Undertaker Tombstone Piledriver (belly-to-belly kneeling drop) + Rest In Peace Pin + commentary")


def test_4_bret_sharpshooter_3beat_transition() -> None:
    F = float(arena.MAT_H)
    bret = LiveRig("bret")
    hogan = LiveRig("hogan")
    facings = []
    for t_sub in (0.0, 0.25, 0.55, 0.80, 1.05, 1.40, 2.20):
        res = GL.evaluate_submission_pair("sharpshooter", bret, hogan, (0.0, 0.0), 0.0, F, t_clock=t_sub,
                                          hold_elapsed=t_sub, near_rope=(t_sub > 1.5))
        assert np.all(np.isfinite(res["atk_skin"])), f"NaN Bret skin at t={t_sub}"
        assert np.all(np.isfinite(res["vic_skin"])), f"NaN Hogan skin at t={t_sub}"
        min_az = GL._mesh_min_z_world(bret, res["atk_skin"], res["atk_foot"], res["atk_facing"])
        min_vz = GL._mesh_min_z_world(hogan, res["vic_skin"], res["vic_foot"], res["vic_facing"])
        assert min_az >= F - 2.0, f"Bret sank at t={t_sub}: {min_az}"
        assert min_vz >= F - 2.0, f"Victim sank at t={t_sub}: {min_vz}"
        facings.append(float(res["atk_facing"]))
    # Verify Bret performs the full 180-degree counterclockwise pivot between Beat 1 (t=0.0) and Beat 3 (t>=1.05)!
    delta_deg = abs(math.degrees(facings[-1] - facings[0]))
    assert 170.0 <= delta_deg <= 190.0, f"Expected ~180 deg Sharpshooter turnover, got {delta_deg:.1f} deg"
    print(f"[PASS] 4. Bret Sharpshooter 3-beat transition (Step-Through -> {delta_deg:.0f}-deg Flip -> Deep Crank + Rope Crawl)")


def test_5_prototype_live_triggers_and_rip_chain() -> None:
    import play3d
    import prototype
    from sim_style import CENTER_X, CENTER_Y, PX_PER_IN
    prototype.install()

    # 5a. Undertaker Tombstone Piledriver -> automatic Rest In Peace pin chain in 3D mode
    sim, sfx = play3d.make_match("undertaker", "bret", seed=71, headless=True)
    taker, bret = sim.wrestlers[0], sim.wrestlers[1]
    bret.control = "P2"
    taker.x, taker.y = CENTER_X - 12.0 * PX_PER_IN, CENTER_Y
    bret.x, bret.y = CENTER_X + 12.0 * PX_PER_IN, CENTER_Y
    taker.set_facing_angle(0.0)
    bret.set_facing_angle(math.pi)
    taker.momentum = 100.0
    bret.damage = 85.0
    sim.handle_action(taker, "FIN", 0.0, 0.0, sfx)
    assert any(it.kind == "grapple" and it.move_name == "TOMBSTONE PILEDRIVER" for it in sim.match.interactions)
    saw_rip_pin = False
    for _ in range(220):
        sim.step_fixed_tick(1.0 / 60.0, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        if getattr(taker, "proto_rip_pin", False) and any(it.kind == "pin" and not it.done for it in sim.match.interactions):
            saw_rip_pin = True
            break
    assert saw_rip_pin, "Expected Undertaker Tombstone Piledriver in 3D prototype mode to chain into Rest In Peace pin!"

    # 5b. Hogan downed finisher targeting & Beat 2 skip-to-rebound
    sim_h, sfx_h = play3d.make_match("hogan", "bret", seed=72, headless=True)
    hogan_w, bret_w = sim_h.wrestlers[0], sim_h.wrestlers[1]
    bret_w.control = "P2"
    hogan_w.x, hogan_w.y = CENTER_X - 10.0 * PX_PER_IN, CENTER_Y
    bret_w.x, bret_w.y = CENTER_X + 10.0 * PX_PER_IN, CENTER_Y
    hogan_w.momentum = 100.0
    bret_w.start_state("down")
    bret_w.down_duration = 3.0
    assert prototype.finisher_target(sim_h, hogan_w) is bret_w, "Hogan should be able to trigger Atomic Leg Drop on downed foe!"
    sim_h.handle_action(hogan_w, "FIN", 0.0, 0.0, sfx_h)
    it_ald = next((it for it in sim_h.match.interactions if it.move_name == "ATOMIC LEG DROP"), None)
    assert it_ald is not None and it_ald.timer >= 0.50, "Downed Atomic Leg Drop should jump straight to Rope Rebound!"

    # 5c. Bret downed Sharpshooter via FIN
    sim_b, sfx_b = play3d.make_match("bret", "hogan", seed=73, headless=True)
    bret_b, hogan_b = sim_b.wrestlers[0], sim_b.wrestlers[1]
    hogan_b.control = "P2"
    bret_b.x, bret_b.y = CENTER_X - 10.0 * PX_PER_IN, CENTER_Y
    hogan_b.x, hogan_b.y = CENTER_X + 10.0 * PX_PER_IN, CENTER_Y
    bret_b.momentum = 100.0
    hogan_b.start_state("down")
    hogan_b.down_duration = 3.0
    assert prototype.finisher_target(sim_b, bret_b) is hogan_b, "Bret should be able to trigger Sharpshooter on downed foe!"
    sim_b.handle_action(bret_b, "FIN", 0.0, 0.0, sfx_b)
    assert any(it.kind == "submission" and it.move_name == "SHARPSHOOTER" for it in sim_b.match.interactions)
    print("[PASS] 5. Prototype 3D live triggers (Undertaker RIP Pin chain, Hogan downed Leg Drop, Bret downed Sharpshooter)")


if __name__ == "__main__":
    test_1_pattern_resolution_and_library_integrity()
    test_2_hogan_atomic_leg_drop_biomechanics()
    test_3_undertaker_tombstone_and_rip_pin()
    test_4_bret_sharpshooter_3beat_transition()
    test_5_prototype_live_triggers_and_rip_chain()
    print("\nALL 5 BATCH 1 SIGNATURE FINISHER CHECKS PASSED!")
