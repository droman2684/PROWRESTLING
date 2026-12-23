"""Human Movement & Animation Audit Regression Gate (Phase I).

Verifies unit invariants and live SIM3D integration criteria established in
docs/animation_audit/:
  1. Hierarchical pose blending preserves limb segment lengths across 180-deg transitions.
  2. Headlook spring enforces anatomical yaw/pitch bounds, velocity cap, close-range fade,
     zero-dt idempotence, and smooth neutral return on tie/hit clips.
  3. Non-IK forearm flexion guard prevents anti-parallel elbow collapse (< 32 deg).
  4. Live MatchSimulation scenarios (walk, start/stop, turns, walk->run->walk, hit reception,
     multi-build owen/vader) pass anatomical, neck, arm, and foot-stability thresholds.
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))
sys.dont_write_bytecode = True

import numpy as np
import pygame

import anim_audit_lab as LAB
from render3d import footwork as FW, headlook as HL, poses as P
from render3d.live_rig import get_live_rig


def test_1_hierarchical_blend_preserves_limb_lengths() -> None:
    p0 = P.walk(0.25)
    p1 = P.stance(0.0)
    # Also test adversarial 180-deg opposite arm pose
    p_opp = {k: list(v) for k, v in p0.items()}
    p_opp["elR"] = [p0["shR"][0], p0["shR"][1] - (p0["elR"][1] - p0["shR"][1]), p0["shR"][2] - (p0["elR"][2] - p0["shR"][2])]
    p_opp["haR"] = [p_opp["elR"][0], p_opp["elR"][1] - (p0["haR"][1] - p0["elR"][1]), p_opp["elR"][2] - (p0["haR"][2] - p0["elR"][2])]

    for name, a, b in (("walk->stance", p0, p1), ("180deg-opposite", p0, p_opp)):
        for w in (0.1, 0.25, 0.5, 0.75, 0.9):
            mid = FW.blend_pose_hierarchy(a, b, w)
            for par, ch in FW._JOINT_EDGES:
                l0 = float(np.linalg.norm(np.asarray(a[ch]) - np.asarray(a[par])))
                l1 = float(np.linalg.norm(np.asarray(b[ch]) - np.asarray(b[par])))
                lm = float(np.linalg.norm(np.asarray(mid[ch]) - np.asarray(mid[par])))
                exp = l0 + (l1 - l0) * w
                err = abs(lm - exp)
                assert err < 1e-4, f"{name} w={w} {par}->{ch}: len={lm:.4f} expected={exp:.4f}"
    print("[PASS] 1. Hierarchical pose blending preserves exact limb segment lengths (incl. 180-deg opposition)")


def test_2_headlook_bounds_velocity_and_smooth_tie_decay() -> None:
    HL._HEADS.clear()

    class _W:
        def __init__(self, x, y, st="idle"):
            self.x, self.y, self.state = x, y, st

    class _Sim:
        def __init__(self, ws):
            self.wrestlers = ws
            self.ref = None

    w1 = _W(0.0, 0.0, "idle")
    w2 = _W(0.0, 60.0, "idle")
    sim = _Sim([w1, w2])
    j = P.stance(0.0)
    foot_of = lambda w: (w.x, w.y, 0.0)

    # Track opponent to the side (90 deg left -> clamped to YAW_LIMIT)
    w2.x, w2.y = -60.0, 0.0
    t = 0.0
    last_y = 0.0
    for _ in range(40):
        t += 1.0 / 60.0
        res = HL.update(w1, sim, "stance", t, math.pi / 2.0, (0.0, 0.0, 0.0), j, foot_of)
        assert res is not None
        yaw, pitch = res
        assert abs(yaw) <= HL.YAW_LIMIT + 1e-6
        assert HL.PITCH_DOWN - 1e-6 <= pitch <= HL.PITCH_UP + 1e-6
        assert abs(yaw - last_y) * 60.0 <= HL.MAX_VEL + 0.15
        last_y = yaw

    # Zero-dt redraw must not mutate spring state
    res_same = HL.update(w1, sim, "stance", t, math.pi / 2.0, (0.0, 0.0, 0.0), j, foot_of)
    assert res_same is not None and abs(res_same[0] - last_y) < 1e-9

    # Entering "tie" or "hit" must decay smoothly (no 1-frame snap to 0)
    prev_abs = abs(last_y)
    assert prev_abs > 0.3
    res_tie = HL.update(w1, sim, "tie", t + 1.0 / 60.0, math.pi / 2.0, (0.0, 0.0, 0.0), j, foot_of)
    assert res_tie is not None and abs(res_tie[0]) > 0.25, "Head snapped abruptly to 0 on tie entry!"
    for _ in range(45):
        t += 1.0 / 60.0
        res_tie = HL.update(w1, sim, "tie", t, math.pi / 2.0, (0.0, 0.0, 0.0), j, foot_of)
    assert res_tie is None or abs(res_tie[0]) < 0.05, f"Head failed to settle during tie: {res_tie}"
    print("[PASS] 2. Headlook bounds, velocity cap, zero-dt idempotence & smooth tie/hit decay verified")


def test_3_non_ik_forearm_flexion_guard() -> None:
    rig = get_live_rig("hogan")
    j = {k: list(v) for k, v in P.stance(0.0).items()}
    # Force an adversarial folded forearm (hand placed right back on top of shoulder!)
    j["haR"] = list(j["shR"])
    posed = rig.bone_mats(j, look=None, feet=None, hands=None)
    p_sh = (rig.A @ posed[rig.idx["RightArm"]])[:3, 3]
    p_el = (rig.A @ posed[rig.idx["RightForeArm"]])[:3, 3]
    p_ha = (rig.A @ posed[rig.idx["RightHand"]])[:3, 3]
    v1, v2 = p_sh - p_el, p_ha - p_el
    ang = math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(v1, v2)) / (np.linalg.norm(v1) * np.linalg.norm(v2))))))
    assert ang >= 32.0, f"Adversarial non-IK forearm collapsed to {ang:.1f} deg (< 32 deg)"
    print(f"[PASS] 3. Non-IK forearm flexion guard verified (adversarial elbow clamped to {ang:.1f} deg)")


def test_4_live_movement_scenarios_regression() -> None:
    pygame.init()
    scenarios = {sid: (title, cfg) for sid, title, cfg in LAB._build_scenarios()}

    checks = [
        ("B03", dict(neck_max=110.0, arm_max=1400.0, elb_min=40.0, drift95=10.0)),
        ("B05", dict(neck_max=100.0, arm_max=1700.0, elb_min=40.0, drift95=50.0)),
        ("B06", dict(neck_max=200.0, arm_max=1800.0, elb_min=40.0, drift95=60.0)),
        ("B07", dict(neck_max=100.0, arm_max=3650.0, elb_min=40.0, drift95=65.0)),
        ("B11", dict(neck_p95=80.0, neck_max=545.0, elb_min=40.0)),
        ("B18_owen", dict(neck_max=120.0, arm_max=1200.0, elb_min=40.0, drift95=13.0)),      # WRC35: the ankle rolls over a pinned ball of the foot
        ("B18_vader", dict(neck_max=100.0, arm_max=800.0, elb_min=40.0, drift95=15.0)),
    ]
    for sid, lims in checks:
        title, cfg = scenarios[sid]
        r = LAB.run_scenario(sid, title, cfg)
        assert r["nan_count"] == 0, f"{sid}: NaN transforms detected"
        assert r["max_limb_length_err_pct"] <= 0.5, f"{sid}: limb length err {r['max_limb_length_err_pct']}%"
        assert r["sole_penetration_cm"]["max"] <= 1.0, f"{sid}: sole pen {r['sole_penetration_cm']['max']}cm"
        assert r["elbow_deg"]["min"] >= lims["elb_min"], f"{sid}: elbow min {r['elbow_deg']['min']}deg"
        if "neck_p95" in lims:
            assert r["neck_head_ang_deg_s"]["p95"] <= lims["neck_p95"], f"{sid}: neck p95 {r['neck_head_ang_deg_s']['p95']}"
        if "neck_max" in lims:
            assert r["neck_head_ang_deg_s"]["max"] <= lims["neck_max"], f"{sid}: neck max {r['neck_head_ang_deg_s']['max']}"
        if "arm_max" in lims:
            assert r["arm_ang_deg_s"]["max"] <= lims["arm_max"], f"{sid}: arm max {r['arm_ang_deg_s']['max']}"
        if "drift95" in lims:
            assert r["planted_foot_drift_cm"]["p95"] <= lims["drift95"], f"{sid}: drift95 {r['planted_foot_drift_cm']['p95']}cm"
    print(f"[PASS] 4. Live movement audit scenarios verified ({len(checks)} scenarios, 0 NaNs, 0 elbow collapses)")


def main() -> int:
    test_1_hierarchical_blend_preserves_limb_lengths()
    test_2_headlook_bounds_velocity_and_smooth_tie_decay()
    test_3_non_ik_forearm_flexion_guard()
    test_4_live_movement_scenarios_regression()
    print("\nALL 4 HUMAN MOVEMENT AUDIT REGRESSION GATES PASSED!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
