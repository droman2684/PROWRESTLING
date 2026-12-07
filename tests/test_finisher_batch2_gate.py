"""Batch 2 Signature Finisher Verification Gate:
  4. Macho Man Randy Savage — MACHO ELBOW DROP (Scoop Slam -> Top-Rope Sky-Point -> Diving Elbow -> Ready Crouch; downed trigger)
  5. Ultimate Warrior — GORILLA PRESS (Snarl -> 2-Pump Towering Overhead Military Press -> Forward Press Drop -> Big Running Splash + commentary)
  6. Shawn Michaels — SWEET CHIN MUSIC (3-Stomp Tuning Up The Band -> Chin-Height Exploding Superkick -> Timber Collapse)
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

from render3d import arena, grapple_library as GL
from render3d.live_rig import LiveRig


def test_1_pattern_resolution() -> None:
    assert len(GL.GRAPPLE_ORDER) == 12
    assert GL.match_grapple_id("MACHO ELBOW DROP") == "macho_elbow_drop"
    assert GL.match_grapple_id("GORILLA PRESS") == "gorilla_press"
    assert GL.match_grapple_id("SWEET CHIN MUSIC") == "sweet_chin_music"
    assert GL.match_grapple_id("BODY SLAM") == "body_slam"
    print("[PASS] 1. Batch 2 pattern resolution (macho_elbow_drop, gorilla_press, sweet_chin_music)")


def test_2_macho_elbow_drop_biomechanics() -> None:
    F = float(arena.MAT_H)
    macho = LiveRig("macho")
    bret = LiveRig("bret")
    g = GL.get_grapple("macho_elbow_drop")
    peak_z = -1e9
    for i in range(25):
        p = g.end_p * (i / 24.0)
        res = GL.evaluate_grapple_pair(g, p, macho, bret, (0.0, 0.0, 0.0, 0.0), F, t_clock=p)
        assert np.all(np.isfinite(res["atk_skin"])) and np.all(np.isfinite(res["vic_skin"]))
        min_az = GL._mesh_min_z_world(macho, res["atk_skin"], res["atk_foot"], res["atk_facing"])
        min_vz = GL._mesh_min_z_world(bret, res["vic_skin"], res["vic_foot"], res["vic_facing"])
        assert min_az >= F - 2.0, f"Macho sank at p={p}: {min_az}"
        assert min_vz >= F - 2.0, f"Victim sank at p={p}: {min_vz}"
        hips_z = GL._bone_world_pos(macho, res["atk_skin"], res["atk_foot"], res["atk_facing"], "Hips")[2]
        peak_z = max(peak_z, float(hips_z))
    assert peak_z >= F + 64.0, f"Macho top-rope sky-point altitude too low: {peak_z - F:.1f}\""
    assert not GL.attacker_ends_down(g), "Macho should finish in ready-to-pin crouch!"
    print(f"[PASS] 2. Macho Elbow Drop biomechanics (Top-Rope Sky-Point peak {peak_z - F:.1f}\" -> Diving Elbow)")


def test_3_warrior_gorilla_press_and_splash() -> None:
    F = float(arena.MAT_H)
    warrior = LiveRig("warrior")
    hogan = LiveRig("hogan")
    g = GL.get_grapple("gorilla_press")
    vic_peak_z = -1e9
    splash_air_z = -1e9
    for i in range(25):
        p = g.end_p * (i / 24.0)
        res = GL.evaluate_grapple_pair(g, p, warrior, hogan, (0.0, 0.0, 0.0, 0.0), F, t_clock=p)
        assert np.all(np.isfinite(res["atk_skin"])) and np.all(np.isfinite(res["vic_skin"]))
        min_az = GL._mesh_min_z_world(warrior, res["atk_skin"], res["atk_foot"], res["atk_facing"])
        min_vz = GL._mesh_min_z_world(hogan, res["vic_skin"], res["vic_foot"], res["vic_facing"])
        assert min_az >= F - 2.0, f"Warrior sank at p={p}: {min_az}"
        assert min_vz >= F - 2.0, f"Victim sank at p={p}: {min_vz}"
        vz = float(GL._bone_world_pos(hogan, res["vic_skin"], res["vic_foot"], res["vic_facing"], "Hips")[2])
        vic_peak_z = max(vic_peak_z, vz)
        if 0.80 <= p <= 0.94:
            az = float(GL._bone_world_pos(warrior, res["atk_skin"], res["atk_foot"], res["atk_facing"], "Hips")[2])
            splash_air_z = max(splash_air_z, az)
    assert vic_peak_z >= F + 68.0, f"Warrior Gorilla Press overhead hoist too low: {vic_peak_z - F:.1f}\""
    assert splash_air_z >= F + 36.0, f"Warrior Running Splash launch too low: {splash_air_z - F:.1f}\""
    from commentary import LEGEND_FINISHER_LINES
    assert "warrior" in LEGEND_FINISHER_LINES and "GORILLA PRESS" in LEGEND_FINISHER_LINES["warrior"][0]
    print(f"[PASS] 3. Ultimate Warrior Gorilla Press (Overhead hoist {vic_peak_z - F:.1f}\" -> Drop -> Splash {splash_air_z - F:.1f}\") + commentary")


def test_4_hbk_sweet_chin_music_biomechanics() -> None:
    F = float(arena.MAT_H)
    hbk = LiveRig("hbk")
    razor = LiveRig("razor")
    g = GL.get_grapple("sweet_chin_music")
    boot_peak_z = -1e9
    for i in range(25):
        p = g.end_p * (i / 24.0)
        res = GL.evaluate_grapple_pair(g, p, hbk, razor, (0.0, 0.0, 0.0, 0.0), F, t_clock=p)
        assert np.all(np.isfinite(res["atk_skin"])) and np.all(np.isfinite(res["vic_skin"]))
        min_az = GL._mesh_min_z_world(hbk, res["atk_skin"], res["atk_foot"], res["atk_facing"])
        min_vz = GL._mesh_min_z_world(razor, res["vic_skin"], res["vic_foot"], res["vic_facing"])
        assert min_az >= F - 2.0, f"HBK sank at p={p}: {min_az}"
        assert min_vz >= F - 2.0, f"Victim sank at p={p}: {min_vz}"
        if 0.94 <= p <= 1.06:
            rz = float(GL._bone_world_pos(hbk, res["atk_skin"], res["atk_foot"], res["atk_facing"], "RightFoot")[2])
            boot_peak_z = max(boot_peak_z, rz)
    assert boot_peak_z >= F + 42.0, f"HBK Sweet Chin Music right boot too low: {boot_peak_z - F:.1f}\""
    assert not GL.attacker_ends_down(g)
    print(f"[PASS] 4. HBK Sweet Chin Music biomechanics (3-Stomp Tune-Up -> High Superkick {boot_peak_z - F:.1f}\" -> Timber Collapse)")


def test_5_prototype_downed_macho_and_triggers() -> None:
    import play3d
    import prototype
    from sim_style import CENTER_X, CENTER_Y, PX_PER_IN
    prototype.install()

    # Macho Man downed trigger skips straight to Top-Rope Ascent & Sky-Point!
    sim, sfx = play3d.make_match("macho", "hbk", seed=81, headless=True)
    macho_w, hbk_w = sim.wrestlers[0], sim.wrestlers[1]
    hbk_w.control = "P2"
    macho_w.x, macho_w.y = CENTER_X - 10.0 * PX_PER_IN, CENTER_Y
    hbk_w.x, hbk_w.y = CENTER_X + 10.0 * PX_PER_IN, CENTER_Y
    macho_w.momentum = 100.0
    hbk_w.start_state("down")
    hbk_w.down_duration = 3.0
    assert prototype.finisher_target(sim, macho_w) is hbk_w, "Macho Man should target downed foe with Macho Elbow Drop!"
    sim.handle_action(macho_w, "FIN", 0.0, 0.0, sfx)
    it_m = next((it for it in sim.match.interactions if it.move_name == "MACHO ELBOW DROP"), None)
    assert it_m is not None and it_m.timer >= 0.50, "Downed Macho Elbow Drop should skip Beat 1 slam straight to ascent!"
    print("[PASS] 5. Prototype 3D live trigger (Macho Man downed Elbow Drop skips Beat 1 slam straight to Sky-Point)")


if __name__ == "__main__":
    test_1_pattern_resolution()
    test_2_macho_elbow_drop_biomechanics()
    test_3_warrior_gorilla_press_and_splash()
    test_4_hbk_sweet_chin_music_biomechanics()
    test_5_prototype_downed_macho_and_triggers()
    print("\nALL 5 BATCH 2 SIGNATURE FINISHER CHECKS PASSED!")
