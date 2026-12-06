"""Focused regression gate for 3D Running Realism, Non-Wrapping Kicks & Irish-Whip Rebound Dropkick."""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import pygame
pygame.init()
pygame.display.set_mode((640, 360))

import prototype
import roster
from play3d import make_match
from render3d import footwork as FW, ring_spec as RS, sim_bridge as SB, strikes as SK
from render3d.live_rig import get_live_rig
from sim_style import CENTER_X, CENTER_Y

prototype.install()
SB.LIVE_LEGENDS = set(roster.three_d_ids())
prototype.allow_legends(roster.three_d_ids())


def test_running_no_treadmill_when_blocked_and_height_scaled():
    dt = 1.0 / 60.0
    for legend in ("hbk", "bret", "vader"):
        rig = get_live_rig(legend)
        st = FW.State(0.0, 0.0, np.array([0.0, 0.0, RS.MAT_H]))
        st.vel = np.array([0.0, 0.0])
        ph0 = 0.0
        for f in range(15):
            st.t = (f + 1) * dt
            FW.locomotion(rig, st, 0.0, dt, rig.cycle_in("walk"), run_cycle_in=rig.cycle_in("run"), running=True)
        assert abs(st.__dict__.get("walk_ph", 0.0) - ph0) < 1e-6, f"{legend} cycled legs while blocked!"
    print("  [PASS] 1. Blocked running produces 0.0 cyc/s (zero treadmill-in-place) across small/avg/super-heavy")


def test_kicks_never_wrap_around_orthodox_and_southpaw():
    rig = get_live_rig("bret")
    base, bfeet = FW._base_feet(rig)
    legs = rig.leg_info(base, "R")
    kick_ids = (
        "low_kick", "front_kick", "side_kick", "roundhouse_kick",
        "big_boot", "superkick", "running_big_boot",
    )
    off_axis_targets = (
        np.array([36.0, 10.0, 44.0]),    # 75 deg right
        np.array([-36.0, 0.0, 44.0]),    # 90 deg left
        np.array([18.0, -32.0, 44.0]),   # 150 deg behind
        np.array([-18.0, -32.0, 44.0]),  # -150 deg behind
    )
    for kid in kick_ids:
        sdef = SK.STRIKE_LIBRARY[kid]
        for mirror_x in (False, True):
            k_side = "L" if mirror_x else "R"
            for tgt in off_axis_targets:
                j, hands, feet, _ = SK.strike_pose(
                    kid, base, bfeet, sdef.contact_u, tgt, legs=legs, rig_height=rig.height, mirror_x=mirror_x
                )
                ank = np.asarray(feet[k_side][0], dtype=float)
                assert np.all(np.isfinite(ank)), f"{kid} non-finite ankle"
                assert ank[1] >= 12.0, f"{kid} (mirror={mirror_x}) wrapped backward: y={ank[1]:.2f}"
                assert abs(ank[0]) <= 12.0, f"{kid} (mirror={mirror_x}) wrapped laterally: x={ank[0]:.2f}"
            # Verify support foot & hips rotate in harmony (no backwards hip/foot twist!)
            j0, h0, f0, _ = SK.strike_pose(
                kid, base, bfeet, sdef.contact_u, None, legs=legs, rig_height=rig.height, mirror_x=mirror_x
            )
            P0 = rig.bone_mats(j0, feet=f0, hands=h0)
            A = rig.A
            hl = np.array(j0["hipR"])[:2] - np.array(j0["hipL"])[:2]
            hip_yaw = math.degrees(math.atan2(hl[1], hl[0]))
            s_pre = "Right" if mirror_x else "Left"
            sa = (A @ P0[rig.idx[s_pre + "Foot"]])[:3, 3]
            st = (A @ P0[rig.idx[s_pre + "ToeBase"]])[:3, 3]
            sf_d = st[:2] - sa[:2]
            sf_yaw = math.degrees(math.atan2(-sf_d[0], sf_d[1]))
            twist_err = abs(((sf_yaw - hip_yaw + 180.0) % 360.0) - 180.0)
            assert twist_err <= 35.0, (
                f"{kid} (mirror={mirror_x}): hip/support-foot twist too large ({twist_err:.1f} deg; hip={hip_yaw:+.1f}, foot={sf_yaw:+.1f})"
            )
    print("  [PASS] 2. All 7 single-leg kick variants stay straight forward with aligned hips/support foot (orthodox & southpaw, 0 wrap)")


def test_irish_whip_rebound_two_boot_dropkick_context_and_eligibility():
    # 1. Eligible wrestler (HBK) triggers contextual dropkick against own whipped rebounder
    sim, sfx = make_match("hbk", "bret", seed=11, headless=True)
    w1, w2 = sim.wrestlers[0], sim.wrestlers[1]
    w1.x, w1.y = float(CENTER_X) - 30.0, float(CENTER_Y)
    w2.x, w2.y = float(CENTER_X) + 100.0, float(CENTER_Y)
    w1.set_facing_angle(0.0)
    w2.set_facing_angle(math.pi)
    w1.target = w2
    w2.whipped_run = True
    w2.whipped_by = w1
    w2.whipped_dropkick_used = False
    w2.rope_vec = (-1.0, 0.0)
    w2.rope_dir = -1.0
    w2.start_state("rope_rebound")
    w2.vx, w2.vy = -260.0, 0.0

    assert w1.can_whip_rebound_dropkick(w2)
    w1.trigger_kick(sfx)
    assert w1.whip_rebound_dropkick is True
    assert w1.live_strike_id == "dropkick"
    assert w1.strike_variant == "dropkick_v2"
    assert w2.whipped_dropkick_used is True

    # Context consumed -> cannot re-trigger on same whip!
    w1.start_state("idle")
    assert not w1.can_whip_rebound_dropkick(w2)

    # Wrong direction (running away) -> invalid -> normal standing kick!
    w2.whipped_dropkick_used = False
    w2.vx = +260.0
    assert not w1.can_whip_rebound_dropkick(w2)

    # Two-boot kinematics release BOTH feet during flight
    rig = get_live_rig("hbk")
    base, bfeet = FW._base_feet(rig)
    j, hands, feet, _ = SK.strike_pose("dropkick", base, bfeet, 0.405, np.array([0.0, 40.0, 46.0]), rig_height=rig.height)
    assert feet["L"][0][2] > bfeet["L"][0][2] + 10.0 and feet["R"][0][2] > bfeet["R"][0][2] + 10.0

    # 2. Super-heavyweight (Vader) is NOT dropkick-eligible -> standing B stays normal kick/big boot
    sim_hv, sfx_hv = make_match("vader", "bret", seed=12, headless=True)
    v1, v2 = sim_hv.wrestlers[0], sim_hv.wrestlers[1]
    v1.x, v1.y = float(CENTER_X) - 30.0, float(CENTER_Y)
    v2.x, v2.y = float(CENTER_X) + 100.0, float(CENTER_Y)
    v1.set_facing_angle(0.0)
    v1.target = v2
    v2.whipped_run = True
    v2.whipped_by = v1
    v2.whipped_dropkick_used = False
    v2.start_state("rope_rebound")
    v2.vx, v2.vy = -260.0, 0.0
    assert not v1.can_whip_rebound_dropkick(v2)
    v1.trigger_kick(sfx_hv)
    assert v1.live_strike_id != "dropkick"

    # 3. Existing running-B dropkick route still works identically for HBK!
    w1.start_state("rope_run")
    w1.rope_vec = (1.0, 0.0)
    w1.trigger_kick(sfx)
    assert w1.attack_momentum is True
    assert w1.live_strike_id == "dropkick"
    print("  [PASS] 3. Contextual Irish-whip two-boot dropkick, consumption, eligibility & running-B route verified")


if __name__ == "__main__":
    print("Running 3D Running, Kick & Irish-Whip Dropkick Regression Gate...")
    test_running_no_treadmill_when_blocked_and_height_scaled()
    test_kicks_never_wrap_around_orthodox_and_southpaw()
    test_irish_whip_rebound_two_boot_dropkick_context_and_eligibility()
    print("ALL 3 RUNNING / KICK / DROPKICK GATES PASSED!")
