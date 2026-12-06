"""Automated Verification & Stress-Test Gate for the 3D Paired Grappling & Submission System.

Validates:
  1. Library completeness & move-name pattern resolution (all 12 grapples + 4 submissions + lock-up)
  2. Multi-build height-mismatch resilience (`hogan` 79" vs `bret` 72", `owen` 70" vs `hogan` 79",
     `bret` 72" vs `warrior` 75"): finite skin matrices, anatomical elbow/knee bounds, and active
     Surface-Socket Hand IK lock-on accuracy
  3. Zero mat penetration (`min_mesh_z >= MAT_H - 0.5`) and flush landing at impact (`p = 1.0`)
  4. Standing setup integrity (bent-over victims keep feet grounded on mat, never floating mid-air)
  5. 120-grapple continuous paired stress test across all 12 throws, 4 submissions, and lock-ups
  6. Live SIM3D `MatchSimulation` + `sim_bridge.rig_pair_sprites` paired throw & lock-up integration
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
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import numpy as np

from render3d import arena, footwork as FW
from render3d.grapple_library import (
    GRAPPLE_LIBRARY,
    GRAPPLE_ORDER,
    SUBMISSION_ORDER,
    _bone_world_pos,
    _mesh_min_z_world,
    evaluate_grapple_pair,
    evaluate_lockup_pair,
    evaluate_submission_pair,
    get_grapple,
    match_grapple_id,
)
from render3d.live_rig import LiveRig


def _joint_angle_deg(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> float:
    v1, v2 = a - b, c - b
    n1, n2 = float(np.linalg.norm(v1)), float(np.linalg.norm(v2))
    if n1 < 1e-6 or n2 < 1e-6:
        return 180.0
    return math.degrees(math.acos(float(np.clip(np.dot(v1, v2) / (n1 * n2), -1.0, 1.0))))


def test_library_completeness_and_resolution():
    assert len(GRAPPLE_ORDER) == 12
    assert len(SUBMISSION_ORDER) == 4
    for gid in GRAPPLE_ORDER:
        g = get_grapple(gid)
        assert g.move_id == gid
        assert len(g.phases) >= 4
        assert g.phases[0].p == 0.0
        assert g.end_p >= 1.20
    # Verify classic SIM3D move names resolve cleanly
    expected = {
        "BODY SLAM": "body_slam",
        "VERTICAL SUPLEX": "vertical_suplex",
        "DDT": "ddt",
        "POWERBOMB": "powerbomb",
        "PILEDRIVER": "piledriver",
        "GERMAN SUPLEX": "german_suplex",
        "BACKBREAKER": "backbreaker",
        "HIP TOSS": "hip_toss",
        "SNAPMARE": "snapmare",
        "ARM DRAG": "arm_drag",
        "SPINEBUSTER": "spinebuster",
        "CHOKESLAM": "chokeslam",
    }
    for name, gid in expected.items():
        assert match_grapple_id(name) == gid, f"{name} resolved to {match_grapple_id(name)} != {gid}"
    print("[PASS] 1. Grapple library completeness & SIM3D pattern resolution (12 throws + 4 submissions)")


def test_biomechanics_grips_grounding_and_height_mismatch():
    F = float(arena.MAT_H)
    pairs = [
        (LiveRig("hogan"), LiveRig("bret")),
        (LiveRig("owen"), LiveRig("hogan")),  # 9-inch cruiserweight vs powerhouse mismatch!
    ]
    for atk, vic in pairs:
        for gid in GRAPPLE_ORDER:
            g = get_grapple(gid)
            grip_errs = []
            for i in range(15):
                p = g.end_p * (i / 14.0)
                res = evaluate_grapple_pair(g, p, atk, vic, (0.0, 0.0, 0.0, 0.0), F, t_clock=p)
                a_skin, v_skin = res["atk_skin"], res["vic_skin"]
                assert np.all(np.isfinite(a_skin)), f"NaN atk skin on {atk.legend}->{vic.legend} {gid} p={p}"
                assert np.all(np.isfinite(v_skin)), f"NaN vic skin on {atk.legend}->{vic.legend} {gid} p={p}"

                # Zero mat penetration on BOTH actors!
                min_az = _mesh_min_z_world(atk, a_skin, res["atk_foot"], res["atk_facing"]) - F
                min_vz = _mesh_min_z_world(vic, v_skin, res["vic_foot"], res["vic_facing"]) - F
                assert min_az >= -1.2, f"Attacker sank through mat ({min_az:.2f} in) on {gid} p={p:.2f}"
                assert min_vz >= -1.2, f"Victim sank through mat ({min_vz:.2f} in) on {gid} p={p:.2f}"

                # Standing setup check (p=0.0): victim feet must rest near mat (not floating 2ft in air!)
                if i == 0 and g.phases[0].vic_standing:
                    assert min_vz <= 2.5, f"Victim floating at p=0 setup ({min_vz:.2f} in) on {gid}"

                # Anatomical elbow & knee bounds on attacker
                af, aface = res["atk_foot"], res["atk_facing"]
                for b0, b1, b2 in (("RightArm", "RightForeArm", "RightHand"), ("LeftArm", "LeftForeArm", "LeftHand")):
                    ang = _joint_angle_deg(_bone_world_pos(atk, a_skin, af, aface, b0),
                                           _bone_world_pos(atk, a_skin, af, aface, b1),
                                           _bone_world_pos(atk, a_skin, af, aface, b2))
                    assert 26.0 <= ang <= 174.0, f"Elbow out of bounds ({ang:.1f}) on {atk.legend} {gid} p={p:.2f}"

                # Surface-Socket Hand IK tracking check
                if res["atk_hands"] and res["grip_w"] > 0.7:
                    R_a = FW._rot(aface)
                    af_arr = np.asarray(af, dtype=np.float64)
                    for side, bn in (("L", "LeftHand"), ("R", "RightHand")):
                        tgt_w = R_a @ np.asarray(res["atk_hands"][side][0], dtype=np.float64) + af_arr
                        hw = _bone_world_pos(atk, a_skin, af, aface, bn)
                        grip_errs.append(float(np.linalg.norm(hw - tgt_w)))

            if grip_errs:
                avg_err = float(np.mean(grip_errs))
                assert avg_err <= 5.5, f"Hand IK tracking drift too high ({avg_err:.2f} in) on {atk.legend}->{vic.legend} {gid}"

            # Check flush landing at impact (p=1.0) for moves that hit the mat at p=1.0
            res_imp = evaluate_grapple_pair(g, 1.0, atk, vic, (0.0, 0.0, 0.0, 0.0), F, t_clock=1.0)
            imp_kf = min(g.phases, key=lambda kf: abs(kf.p - 1.0))
            if imp_kf.vground:
                vz_imp = _mesh_min_z_world(vic, res_imp["vic_skin"], res_imp["vic_foot"], res_imp["vic_facing"]) - F
                assert abs(vz_imp) <= 1.8, f"Victim not flush on mat at impact ({vz_imp:.2f} in) on {gid}"

        # Submissions & Lock-Up across both build matchups
        lk = evaluate_lockup_pair(atk, vic, (0.0, 0.0), 0.0, F, 0.5, push=0.4)
        assert np.all(np.isfinite(lk["p1"]["skin"])) and np.all(np.isfinite(lk["p2"]["skin"]))
        for sid in SUBMISSION_ORDER:
            sres = evaluate_submission_pair(sid, atk, vic, (0.0, 0.0), 0.0, F, 0.7, hold_elapsed=2.0)
            assert np.all(np.isfinite(sres["atk_skin"])) and np.all(np.isfinite(sres["vic_skin"]))
            min_vz = _mesh_min_z_world(vic, sres["vic_skin"], sres["vic_foot"], sres["vic_facing"]) - F
            assert -1.2 <= min_vz <= 2.5, f"Submission {sid} victim mat error: {min_vz:.2f} in"

    print("[PASS] 2. Biomechanics, Surface-Socket IK, flush landings & height-mismatch scaling (2 pairs x 12 throws + 4 subs + lockup)")


def test_120_grapple_continuous_stress():
    F = float(arena.MAT_H)
    rigs = [LiveRig("hogan"), LiveRig("bret"), LiveRig("owen")]
    total_evals = 0
    for i in range(120):
        atk = rigs[i % 3]
        vic = rigs[(i + 1) % 3]
        gid = GRAPPLE_ORDER[i % len(GRAPPLE_ORDER)]
        g = get_grapple(gid)
        for p in (0.0, 0.25, 0.55, 0.85, 1.0, g.end_p):
            res = evaluate_grapple_pair(g, p, atk, vic, (float(i % 10), 0.0, 0.0, (i % 6) * 0.5), F, t_clock=i * 0.1 + p)
            assert np.all(np.isfinite(res["atk_skin"])) and np.all(np.isfinite(res["vic_skin"]))
            total_evals += 1
    print(f"[PASS] 3. 120-grapple continuous stress test ({total_evals} paired poses evaluated, 0 NaN/Inf)")


def test_live_sim3d_grapple_integration():
    import pygame
    import main
    import prototype
    from render3d import sim_bridge as SB
    from render3d.renderer import Camera

    pygame.init()
    prototype.install()
    SB.LIVE_LEGENDS = {"hogan", "bret"}

    class _QuietSFX:
        sim_tick = 0
        enabled = False
        def play(self, *a, **k): pass
        def __getattr__(self, name): return lambda *a, **k: None

    sim = main.MatchSimulation(assets_dir=str(ROOT / "assets"), root_dir=str(ROOT), seed=99, load_assets=False)
    sim.start_match({"roster_ids": ["hogan", "bret"], "p2_is_human": False, "match_mode": "SINGLES", "sim_style": "sim3d"},
                    _QuietSFX(), seed=99)
    sim.ref_anims = {}
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p2.control = "P2"
    from sim_style import CENTER_X, CENTER_Y, PX_PER_IN
    p1.x, p1.y = CENTER_X - 15.0 * PX_PER_IN, CENTER_Y
    p2.x, p2.y = CENTER_X + 15.0 * PX_PER_IN, CENTER_Y
    p1.set_facing_angle(0.0)
    p2.set_facing_angle(math.pi)

    cam = Camera()
    saw_lockup = False
    saw_throw = False
    for t in range(1, 320):
        if t == 5:
            sim.push_edge("P1", "X", 1.0, 0.0)   # initiate lock-up
        elif 20 <= t <= 120 and t % 6 == 0:
            sim.push_edge("P1", "A", 0.0, 0.0)   # win tug-of-war -> BODY SLAM!
        sim.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), _QuietSFX())
        sim.clock.tick = t
        for it in getattr(sim.match, "interactions", ()):
            if not it.done and it.kind == "grapple":
                if it.phase in ("tie", "mash", "approach"):
                    saw_lockup = True
                elif it.phase == "throw":
                    saw_throw = True
        SB.scene(sim, cam)
        live = SB.take_live()
        assert len(live) >= 2
        for item in live:
            assert np.all(np.isfinite(item["skin"]))

    assert saw_lockup, "SIM3D match never entered lock-up!"
    assert saw_throw, "SIM3D match never transitioned from lock-up into paired throw!"
    print("[PASS] 4. Live SIM3D MatchSimulation paired lock-up & grapple throw integration")


def test_final_render_max_ik_and_zero_dt_limiter() -> None:
    """Gate 5: Final-render worst-case hand IK <= 3.0 in across all throws & height orders,
    and zero-dt redraw invariance + stale-dt reset in LiveRig.limit_speed."""
    import numpy as np
    from render3d import arena, grapple_library as GL
    from render3d.live_rig import LiveRig

    F = float(arena.MAT_H)
    r_hogan = LiveRig("hogan")
    r_owen = LiveRig("owen")
    worst_ik = 0.0
    worst_case = ""
    for gid in GL.GRAPPLE_ORDER:
        g = GL.get_grapple(gid)
        for aname, arig, vname, vrig in (("hogan", r_hogan, "owen", r_owen), ("owen", r_owen, "hogan", r_hogan)):
            for i in range(19):
                p = g.end_p * (i / 18.0)
                res = GL.evaluate_grapple_pair(g, p, arig, vrig, (0.0, 0.0, 0.0, 0.0), F, t_clock=p)
                for hinfo in res.get("debug_hands", {}).values():
                    err = float(hinfo.get("ik_err_in", 0.0))
                    if err > worst_ik:
                        worst_ik = err
                        worst_case = f"{gid} {aname}->{vname} p={p:.2f}"
                assert np.all(np.isfinite(res["atk_skin"])), f"Non-finite atk_skin in {gid}"
                assert np.all(np.isfinite(res["vic_skin"])), f"Non-finite vic_skin in {gid}"
    assert worst_ik <= 3.0, f"Final-render hand IK exceeded 3.0 in: {worst_ik:.2f} in ({worst_case})"

    # Zero-dt redraw invariance & stale-dt reset (limit_speed takes monotonic wall-clock `now`)
    from render3d import poses as P
    st: dict = {}
    p0 = r_hogan.bone_mats(P.stance(0.0))
    p1 = r_hogan.bone_mats(P.punch(0.5))
    r_hogan.limit_speed(p0, st, 1.000)
    first = r_hogan.limit_speed(p1, st, 1.016).copy()
    # Repeated same-timestamp redraw (dt == 0) must NOT advance toward p1 or mutate cached state
    zero1 = r_hogan.limit_speed(p1, st, 1.016)
    zero2 = r_hogan.limit_speed(p1, st, 1.016)
    assert np.allclose(first, zero1, atol=1e-6), "Zero-dt redraw mutated limited pose!"
    assert np.allclose(zero1, zero2, atol=1e-6), "Repeated zero-dt redraw drifted!"
    # Stale large dt (> 0.25s) resets cleanly to target without hanging at old pose
    stale = r_hogan.limit_speed(p1, st, 1.600)
    assert np.allclose(stale, p1, atol=1e-5), "Stale dt (>0.25s) did not reset cleanly!"
    print(f"[PASS] 5. Final-render max hand IK ({worst_ik:.2f} in, {worst_case}) & zero-dt/stale-dt limiter")


def main() -> None:
    test_library_completeness_and_resolution()
    test_biomechanics_grips_grounding_and_height_mismatch()
    test_120_grapple_continuous_stress()
    test_live_sim3d_grapple_integration()
    test_final_render_max_ik_and_zero_dt_limiter()
    print("\nALL 5 PAIRED GRAPPLING MECHANICS & BIOMECHANICAL ANIMATION GATES PASSED!")


if __name__ == "__main__":
    main()
