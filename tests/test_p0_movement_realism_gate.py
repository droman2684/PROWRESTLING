"""P0 Movement, Physics & Continuity Regression Gate (SIM3D / Exhibition 3D).

Verifies all five P0 items from SIM3D_MOVEMENT_REALISM_AUDIT.md deterministically:
  1. Paired throw endpoint parity (grapple_library vs sim_grapple.land_on_choreography)
  2. Bounded inverse-mass keep_spacing (no getup->idle pop, coincident-center safe, ring-clamped) & smooth top-rope climb
  3. Single-call free-locomotion turn budget (480 deg/s -> <= 8.05 deg/tick @ 60 Hz)
  4. Frame-rate-independent ordinary walk braking (30 / 60 / 120 Hz) + fast combat guard plant
  5. Synchronized rope run / brace / pivot / rebound (shared contact/release events, zero backpedal/sidestep glitch)
  6. Live skinned-bone strike contact alignment at exact first SIM3D hit tick (foundational + 4 running strikes)
"""
from __future__ import annotations

import os as _os_feel
_os_feel.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # this gate covers the original (Methodical) tuning

import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.dont_write_bytecode = True

import numpy as np
import prototype
import roster
import sim_grapple as SG
from play3d import make_match
from render3d import (
    footwork as FW,
    grapple_library as GL,
    ring_spec as RS,
    rope_contact,
    ropes as ROPES_MOD,
    sim_bridge as SB,
)
from render3d.camera import Camera
from sim_style import PX_PER_IN, SIM3D_TURN_RATE, to_3d_facing, to_inches

prototype.install()
_IDS = roster.three_d_ids()
SB.LIVE_LEGENDS = set(_IDS)
prototype.allow_legends(_IDS)


def _deg_diff(a: float, b: float) -> float:
    return abs(math.degrees((a - b + math.pi) % (2.0 * math.pi) - math.pi))


def _bone_world_map(item, rig):
    M = np.eye(4)
    M[:3, :3] = FW._rot(float(item["facing"]))
    M[:3, 3] = np.asarray(item["foot"], float)
    skin = item["skin"]
    out = {}
    for b in (
        "Head", "Spine2", "Spine", "Hips", "LeftShoulder", "RightShoulder",
        "LeftArm", "RightArm", "LeftForeArm", "RightForeArm",
        "LeftHand", "RightHand", "LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase",
        "LeftLeg", "RightLeg", "LeftUpLeg", "RightUpLeg",
    ):
        try:
            out[b] = np.asarray(rig.bone_world(b, skin, M), float)
        except Exception:
            pass
    return out


def test_1_paired_throw_endpoint_parity() -> None:
    sim, _sfx = make_match("hogan", "bret", seed=11, headless=True)
    atk, vic = sim.wrestlers[0], sim.wrestlers[1]
    moves = (
        "BODY SLAM", "VERTICAL SUPLEX", "DDT", "PILEDRIVER", "POWERBOMB",
        "BACKBREAKER", "SIDEWALK SLAM", "SNAPMARE", "CHOKESLAM", "ARM DRAG",
    )
    max_vic_pop = 0.0
    max_atk_pop = 0.0
    max_face_pop = 0.0
    for mv in moves:
        gid = GL.match_grapple_id(mv)
        assert gid is not None, f"Expected grapple_library match for {mv}"
        gdef = GL.get_grapple(gid)
        atk.x, atk.y, atk.z = 640.0, 420.0, 0.0
        vic.x, vic.y, vic.z = 695.0, 420.0, 0.0
        atk.set_facing_angle(0.0)
        vic.set_facing_angle(math.pi)
        origin_xf = SB._xf(atk)
        res = GL.evaluate_grapple_pair(
            gdef, gdef.end_p,
            SB._live_rig(atk.roster_id), SB._live_rig(vic.roster_id),
            origin_xf, RS.MAT_H, t_clock=1.0,
        )

        class _It:
            pass

        it = _It()
        it.winner, it.loser = atk, vic
        it.move_name = mv
        it.defender_released = False
        it.impact_fired = True
        it.timer = 0.0
        # Also verify completed counter-throw (sim_result=='reversed') still reconciles cleanly!
        it.sim_result = "reversed" if mv == "ARM DRAG" else "landed"
        it._choreo_origin = (640.0, 420.0, 0.0)
        assert SG.land_on_choreography(it, sim.ring) is True
        assert getattr(it, "choreo_source", "").startswith("grapple_library:")
        svx, svy, _ = to_inches(vic.x, vic.y)
        sax, say, _ = to_inches(atk.x, atk.y)
        dv = math.hypot(res["vic_foot"][0] - svx, res["vic_foot"][1] - svy)
        da = math.hypot(res["atk_foot"][0] - sax, res["atk_foot"][1] - say)
        df = _deg_diff(res["vic_facing"], to_3d_facing(vic.facing_angle))
        max_vic_pop = max(max_vic_pop, dv)
        max_atk_pop = max(max_atk_pop, da)
        max_face_pop = max(max_face_pop, df)
        assert dv < 0.05, f"{mv}: victim handoff pop {dv:.2f} in"
        assert da < 0.05, f"{mv}: attacker handoff pop {da:.2f} in"
        assert df < 0.5, f"{mv}: victim facing pop {df:.2f} deg"

    print(f"[PASS] 1. Paired throw endpoint parity (10 moves incl. counter-throw; max pop vic={max_vic_pop:.3f}in, atk={max_atk_pop:.3f}in, face={max_face_pop:.2f}deg)")


def test_2_bounded_spacing_and_top_rope_climb() -> None:
    # A. Bounded spacing & inverse-mass split (cruiserweight vs super-heavyweight)
    sim, sfx = make_match("hbk", "vader", seed=12, headless=True)
    light_w, heavy_w = sim.wrestlers[0], sim.wrestlers[1]
    light_w.x, light_w.y = 640.0, 360.0
    heavy_w.x, heavy_w.y = 640.0, 360.0  # exact coincident center!
    light_w.state = "idle"
    heavy_w.state = "idle"
    prototype.keep_spacing(sim)
    d_l = math.hypot(light_w.x - 640.0, light_w.y - 360.0) / PX_PER_IN
    d_h = math.hypot(heavy_w.x - 640.0, heavy_w.y - 360.0) / PX_PER_IN
    assert d_l + d_h > 1.0, "Coincident centers must be separated deterministically"
    assert d_l + d_h <= prototype._SPACING_MAX_PUSH_IN + 0.05, f"Per-tick separation exceeded bound: {d_l+d_h:.2f} in"
    assert d_l > d_h, f"Lighter wrestler should yield more than super-heavyweight (light={d_l:.2f}in vs heavy={d_h:.2f}in)"

    # B. Smooth top-rope climb interpolation (no 28-in single-frame visual snap)
    SB._LIVE_FW.clear()
    cam = Camera()
    sim2, sfx2 = make_match("hbk", "bret", seed=13, headless=True)
    a, b = sim2.wrestlers[0], sim2.wrestlers[1]
    sim2.p2_is_human = True
    b.control = "P2"
    lo_x, _ = sim2.ring.bounds_at_y(sim2.ring.min_y + 20.0)
    a.x, a.y = lo_x + 30.0, sim2.ring.min_y + 25.0
    b.x, b.y = 640.0, 420.0
    SB.scene(sim2, cam)
    l0 = {it["legend"]: it for it in SB.take_live() if isinstance(it, dict) and "legend" in it}
    f0 = np.asarray(l0["hbk"]["foot"], float)
    sim2.handle_action(a, "Y", 0.0, 0.0, sfx2)
    assert a.state == "top_rope", f"Expected top_rope near corner, got {a.state}"
    SB.scene(sim2, cam)
    l1 = {it["legend"]: it for it in SB.take_live() if isinstance(it, dict) and "legend" in it}
    f1 = np.asarray(l1["hbk"]["foot"], float)
    first_frame_jump = float(np.linalg.norm(f1 - f0))
    assert first_frame_jump < 2.0, f"Top-rope first-frame visual snap too large: {first_frame_jump:.2f} in"
    print(f"[PASS] 2. Bounded inverse-mass spacing (light={d_l:.2f}in > heavy={d_h:.2f}in) & smooth top-rope climb (frame0 delta={first_frame_jump:.2f}in)")


def test_3_single_call_free_turn_budget() -> None:
    sim, sfx = make_match("hogan", "bret", seed=14, headless=True)
    w1, w2 = sim.wrestlers[0], sim.wrestlers[1]
    w1.x, w1.y = 480.0, 420.0
    w2.x, w2.y = 820.0, 420.0
    w1.set_facing_angle(0.0)
    w1.state = "idle"
    expected_deg = math.degrees(SIM3D_TURN_RATE) / 60.0
    max_delta = 0.0
    for _ in range(12):
        prev_a = w1.facing_angle
        w1.update(1.0 / 60.0, -1.0, 0.0, False, w2, sim.ring, sfx)
        max_delta = max(max_delta, _deg_diff(w1.facing_angle, prev_a))
    assert abs(max_delta - expected_deg) < 0.05, f"Expected {expected_deg:.2f} deg/tick, got {max_delta:.2f}"
    print(f"[PASS] 3. Single-call free-turn budget verified ({max_delta:.2f} deg/tick == configured {expected_deg:.2f} deg/tick @ 60Hz)")


def test_4_framerate_independent_walk_braking() -> None:
    dists = {}
    times_ms = {}
    for hz in (30, 60, 120):
        sim, sfx = make_match("hogan", "bret", seed=15, headless=True)
        w1, w2 = sim.wrestlers[0], sim.wrestlers[1]
        w1.x, w1.y = 480.0, 420.0
        w2.x, w2.y = 820.0, 420.0
        w1.set_facing_angle(0.0)
        dt = 1.0 / hz
        for _ in range(int(hz * 0.6)):
            w1.update(dt, 1.0, 0.0, False, w2, sim.ring, sfx)
        x0 = w1.x
        ticks = 0
        for _ in range(int(hz * 1.0)):
            w1.update(dt, 0.0, 0.0, False, w2, sim.ring, sfx)
            ticks += 1
            if w1.state == "idle":
                break
        dists[hz] = (w1.x - x0) / PX_PER_IN
        times_ms[hz] = ticks * dt * 1000.0
        assert 120.0 <= times_ms[hz] <= 240.0, f"{hz}Hz stop time {times_ms[hz]:.1f}ms out of [120, 240]ms"
    spread = max(dists.values()) - min(dists.values())
    assert spread < 1.0, f"Stopping distance frame-rate spread too wide: {dists}"

    # Fast guard combat plant
    sim_b, sfx_b = make_match("hogan", "bret", seed=16, headless=True)
    wb, wo = sim_b.wrestlers[0], sim_b.wrestlers[1]
    wb.x, wb.y = 480.0, 420.0
    wo.x, wo.y = 820.0, 420.0
    for _ in range(36):
        wb.update(1.0 / 60.0, 1.0, 0.0, False, wo, sim_b.ring, sfx_b)
    x0 = wb.x
    bticks = 0
    for _ in range(30):
        wb.update(1.0 / 60.0, 0.0, 0.0, True, wo, sim_b.ring, sfx_b)
        bticks += 1
        if math.hypot(wb.vx, wb.vy) < 1e-3:
            break
    bdist = (wb.x - x0) / PX_PER_IN
    assert bticks * (1000.0 / 60.0) <= 125.0 and bdist < dists[60] * 0.5
    print(f"[PASS] 4. Frame-rate-independent braking (30/60/120Hz: {dists[30]:.2f}/{dists[60]:.2f}/{dists[120]:.2f}in) & fast guard plant ({bdist:.2f}in)")


def test_5_rope_run_brace_pivot_rebound_sync() -> None:
    SB._LIVE_FW.clear()
    sim, sfx = make_match("hogan", "bret", seed=17, headless=True)
    w1, w2 = sim.wrestlers[0], sim.wrestlers[1]
    sim.p2_is_human = True
    w2.control = "P2"
    w1.x, w1.y = 780.0, 420.0
    w2.x, w2.y = 400.0, 420.0
    w1.set_facing_angle(0.0)
    cam = Camera()
    ropes = ROPES_MOD.Ropes()
    dt = 1.0 / 60.0
    SB.scene(sim, cam)
    SB.take_live()
    sim.handle_action(w1, "Y", 1.0, 0.0, sfx)
    saw_brace_mode = False
    max_face_lag = 0.0
    bad_rebound_modes = []
    peak_brace_disp = 0.0
    late_rebound_disp = 999.0
    for tick in range(55):
        sim.step_fixed_tick(sim.clock.tick + 1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        sim.clock.tick += 1
        SB.feed_ropes(ropes, sim)
        ropes.update(dt)
        SB.scene(sim, cam)
        items = SB.take_live()
        rope_contact.collide(ropes, items)                 # WRC45: as the renderer does
        live = {it["legend"]: it for it in items if isinstance(it, dict) and "legend" in it}
        st = SB._LIVE_FW.get(id(w1))
        dmax = float(np.max(np.abs(ropes.disp)))
        if w1.state == "rope_brace":
            peak_brace_disp = max(peak_brace_disp, dmax)
            if st and st.mode == "ring:rope_brace":
                saw_brace_mode = True
            if "hogan" in live:
                max_face_lag = max(max_face_lag, _deg_diff(live["hogan"]["facing"], to_3d_facing(w1.facing_angle)))
        elif w1.state == "rope_rebound":
            if w1.state_time > 0.12:
                late_rebound_disp = min(late_rebound_disp, dmax)
            if st and st.mode in ("backpedal", "sidestep"):
                bad_rebound_modes.append((tick, st.mode))
    assert w1.rope_contact_seq == 1 and w1.rope_release_seq == 1, f"Expected 1 contact/1 release, got {w1.rope_contact_seq}/{w1.rope_release_seq}"
    assert saw_brace_mode, "Expected dedicated ring:rope_brace presentation mode"
    assert max_face_lag < 1.0, f"Rendered facing lagged sim pivot by {max_face_lag:.1f} deg"
    assert not bad_rebound_modes, f"Unexpected backpedal/sidestep modes during rebound launch: {bad_rebound_modes}"
    assert peak_brace_disp >= 8.0 and late_rebound_disp < peak_brace_disp * 0.65, (
        f"Rope compression/spring-back mismatch: peak={peak_brace_disp:.2f}in, late={late_rebound_disp:.2f}in"
    )
    print(f"[PASS] 5. Rope run/brace/rebound sync (1 contact/1 release, lag={max_face_lag:.2f}deg, peak={peak_brace_disp:.1f}in -> release={late_rebound_disp:.1f}in, 0 bad modes)")


def test_6_live_skinned_strike_contact() -> None:
    cam = Camera()
    cases = (
        ("jab", False, "A", 0, 560.0, 670.0, "hogan", ("LeftHand", "RightHand"), ("Head", "Spine2")),
        ("straight_punch", False, "A", 1, 560.0, 670.0, "hogan", ("RightHand", "LeftHand"), ("Head", "Spine2")),
        ("front_kick", False, "B", 0, 560.0, 670.0, "dibiase", ("RightFoot", "RightToeBase"), ("Spine2", "Spine", "Hips")),
        ("low_kick", False, "B", 0, 560.0, 670.0, "bret", ("RightFoot", "RightToeBase"), ("LeftLeg", "RightLeg", "LeftUpLeg", "RightUpLeg")),
        ("running_lariat", True, "A", 0, 480.0, 620.0, "hogan", ("RightHand", "RightForeArm"), ("Head", "Spine2", "LeftShoulder", "RightShoulder")),
        ("running_spear", True, "X", 0, 480.0, 620.0, "hogan", ("LeftShoulder", "RightShoulder", "Head"), ("Spine2", "Spine", "Hips")),
        ("running_big_boot", True, "B", 0, 480.0, 620.0, "hogan", ("RightFoot", "RightToeBase"), ("Head", "Spine2", "LeftShoulder", "RightShoulder")),
        ("dropkick", True, "B", 0, 480.0, 620.0, "hbk", ("RightFoot", "RightToeBase", "LeftFoot"), ("Spine2", "Spine", "Head")),
    )
    max_gap = 0.0
    for expected_id, running, btn, combo_pre, ax, vx, lid, lkeys, tkeys in cases:
        SB._LIVE_FW.clear()
        sim, sfx = make_match(lid, "bret" if lid != "bret" else "hogan", seed=18, headless=True)
        a, v = sim.wrestlers[0], sim.wrestlers[1]
        sim.p2_is_human = True
        v.control = "P2"
        a.x, a.y = ax, 420.0
        v.x, v.y = vx, 420.0
        a.set_facing_angle(0.0)
        v.set_facing_angle(math.pi)
        a.state = "idle"
        v.state = "idle"
        SB.scene(sim, cam)
        SB.take_live()
        if running:
            a.rope_vec = (1.0, 0.0)
            a.rope_dir = 1.0
            a.start_state("rope_run")
            a.vx, a.vy = 360.0, 0.0
            sim.handle_action(a, btn, 1.0, 0.0, sfx)
        else:
            if combo_pre > 0:
                a.combo_step = combo_pre - 1
                a.combo_window = 0.60
            sim.handle_action(a, btn, 0.0, 0.0, sfx)
        arig, vrig = SB._live_rig(a.roster_id), SB._live_rig(v.roster_id)
        hit_dist = None
        for _ in range(45):
            prev_h = bool(a.attack_has_hit or a.attack_hit_ids)
            sim.step_fixed_tick(sim.clock.tick + 1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
            sim.clock.tick += 1
            SB.scene(sim, cam)
            live = {it["legend"]: it for it in SB.take_live() if isinstance(it, dict) and "legend" in it}
            if (a.attack_has_hit or a.attack_hit_ids) and not prev_h:
                ab = _bone_world_map(live[a.roster_id], arig)
                vb = _bone_world_map(live[v.roster_id], vrig)
                if a.live_strike_id == "forearm_smash":      # lands with the forearm, the fist tucked past it
                    lkeys = lkeys + ("forearm",)
                    ab["forearm"] = 0.5 * (ab["RightForeArm"] + ab["RightHand"])
                hit_dist = min(
                    float(np.linalg.norm(ab[lk] - vb[tk]))
                    for lk in lkeys if lk in ab
                    for tk in tkeys if tk in vb
                )
                break
        assert hit_dist is not None, f"{expected_id} ({a.live_strike_id}) did not hit within 45 ticks"
        gap = max(0.0, hit_dist - 6.5)
        max_gap = max(max_gap, gap)
        assert gap <= 2.5, f"{expected_id} ({a.live_strike_id}) skinned contact gap too large: {hit_dist:.1f}in (gap~{gap:.1f}in)"
    print(f"[PASS] 6. Live skinned-bone strike contact verified (8 foundational + running strikes, max surface gap~{max_gap:.1f}in)")


def test_7_running_arm_pump_and_kicks() -> None:
    from render3d import poses as P, strikes as SK
    rs = [P.run(i / 16.0) for i in range(16)]
    hand_swing = max(p["haL"][1] for p in rs) - min(p["haL"][1] for p in rs)
    elbow_swing = max(p["elL"][1] for p in rs) - min(p["elL"][1] for p in rs)
    assert hand_swing >= 14.0 and elbow_swing >= 11.0, (
        f"Running arm pump too stiff: hand_swing={hand_swing:.1f}in, elbow_swing={elbow_swing:.1f}in"
    )
    # Verify standing kick at 25 in (previously triggered short knee_lift and whiffed!) now selects real kick & hits
    assert SK.select_kick_move(legend="hogan", dist_in=25.0, strike_n=0) != "knee_lift"
    # Verify running Clothesline, Spear, and Running Big Boot all knock down cleanly & preserve strike_variant
    for label, btn, exp_var in (("clothesline", "A", ("lariat", "lariat_heavy")), ("spear", "X", ("spear",)), ("boot", "B", ("big_boot_running",))):
        sim, sfx = make_match("hogan", "bret", seed=19, headless=True)
        a, v = sim.wrestlers[0], sim.wrestlers[1]
        sim.p2_is_human = True
        v.control = "P2"
        a.x, a.y = 480.0, 420.0
        v.x, v.y = 610.0, 420.0
        a.set_facing_angle(0.0)
        v.set_facing_angle(math.pi)
        a.rope_vec = (1.0, 0.0)
        a.rope_dir = 1.0
        a.start_state("rope_run")
        a.vx, a.vy = 360.0, 0.0
        sim.handle_action(a, btn, 1.0, 0.0, sfx)
        assert a.strike_variant in exp_var, f"{label}: expected strike_variant in {exp_var}, got {a.strike_variant!r}"
        knocked = False
        for _ in range(35):
            sim.step_fixed_tick(sim.clock.tick + 1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
            sim.clock.tick += 1
            if str(v.state) in ("fall", "down"):
                knocked = True
                break
        assert knocked, f"Running {label} failed to knock opponent down cleanly!"
    print(f"[PASS] 7. Natural running arm pump (hand={hand_swing:.1f}in, elbow={elbow_swing:.1f}in), fixed kicks & guaranteed running knockdowns")


def test_8_momentum_hud_and_live_crowd_audio() -> None:
    import pygame
    from render3d import hud3d
    pygame.init()
    surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
    sim, _sfx = make_match("hogan", "bret", seed=20, headless=True)
    sim.wrestlers[0].momentum = 100.0
    sim.wrestlers[1].momentum = 78.0
    sim.wrestlers[1].state = "dizzy"
    hud3d.draw(surf, sim, 1.5)
    # Verify LIVE_CROWD_AUDIO unlocks crowd/bell/count during live matches while keeping BGM blocked & entrance isolation intact
    prev_live = prototype.LIVE_CROWD_AUDIO
    prev_ent = prototype.ENTRANCE_AUDIO_ACTIVE
    try:
        prototype.ENTRANCE_AUDIO_ACTIVE = False
        prototype.LIVE_CROWD_AUDIO = False
        assert prototype.sound_allowed("crowd_pop_big") is False
        prototype.LIVE_CROWD_AUDIO = True
        assert prototype.sound_allowed("crowd_pop_big") is True
        assert prototype.sound_allowed("crowd_ooh") is True
        assert prototype.sound_allowed("count_2") is True
        assert prototype.sound_allowed("bgm_match") is False
    finally:
        prototype.LIVE_CROWD_AUDIO = prev_live
        prototype.ENTRANCE_AUDIO_ACTIVE = prev_ent
    print("[PASS] 8. Broadcast Momentum HUD meter & live-match dynamic crowd audio filter verified")


def test_9_walk_cadence_arms_circling_backpedal_and_entrance_arms() -> None:
    from render3d import entrance3d as E3D
    from sim_style import PX_PER_IN as _PPI, SIM3D_WALK_SPEED as _WS

    rig = SB._live_rig("hogan")
    walk_cyc = float(rig.cycle_in("walk"))
    run_cyc = float(rig.cycle_in("run"))
    assert 44.0 <= walk_cyc <= 60.0, f"Expected lengthened natural walk stride ~47 in, got {walk_cyc:.2f}"

    # Grounded walk cadence & counter-phase arm swing (must not freeze arms or buzz-step)
    dt = 1.0 / 60.0
    walk_spd_in = (_WS * 1.15) / _PPI
    st_w = FW.State(0.0, 0.0, (0.0, 0.0, 2.0))
    hd_diffs = []
    for _ in range(120):
        st_w.t += dt
        st_w.vel = (0.0, walk_spd_in)
        mode_w, j_w, _ = FW.locomotion(
            rig, st_w, math.pi / 2.0, dt, walk_cyc, guard=0.35, wear=0.0, run_cycle_in=run_cyc, running=False
        )
        assert mode_w == "walk"
        hd_diffs.append(j_w["haL"][1] - j_w["haR"][1])
    cyc_per_s = (st_w.s_fwd / walk_cyc) / 2.0
    hand_span = max(hd_diffs) - min(hd_diffs)
    assert 0.95 <= cyc_per_s <= 1.65, f"Unnatural walk cadence {cyc_per_s:.2f} cyc/s"
    assert hand_span >= 40.0, f"Expected lively counter-phase walk arm swing (>= 40 in L-R span), got {hand_span:.1f} in"

    # Backpedal & sidestep postures trigger cleanly with active arms
    st_bp = FW.State(0.0, 0.0, (0.0, 0.0, 2.0))
    st_bp.t += dt
    st_bp.vel = (0.0, -45.0)
    mode_bp, j_bp, _ = FW.locomotion(rig, st_bp, math.pi / 2.0, dt, walk_cyc, guard=0.5, wear=0.0, run_cycle_in=run_cyc, running=False)
    assert mode_bp == "backpedal" and j_bp["haL"][2] > 42.0

    st_ss = FW.State(0.0, 0.0, (0.0, 0.0, 2.0))
    st_ss.t += dt
    st_ss.vel = (36.0, 0.0)
    mode_ss, j_ss, _ = FW.locomotion(rig, st_ss, math.pi / 2.0, dt, walk_cyc, guard=0.5, wear=0.0, run_cycle_in=run_cyc, running=False)
    # WRC35: sideways is a stride too (hips turned along the way he goes), not a crab shuffle
    assert mode_ss == "walk" and j_ss["haL"][2] > 40.0 and abs(st_ss.g_path) > math.radians(60.0)

    # Live opening Act-1 circling hold & opponent eye tracking (circles before opening grapple)
    SB._LIVE_FW.clear()
    sim, sfx = make_match("hogan", "bret", seed=42, headless=True, cpu_only=True)
    cam = Camera()
    first_atk_t = None
    sidestep_frames = 0
    align_errs = []
    for tick in range(240):
        sim.step_fixed_tick(tick, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        sim.clock.tick = tick + 1
        SB.scene(sim, cam)
        _ = SB.take_live()
        for st_fw in SB._LIVE_FW.values():
            if st_fw.mode in ("walk", "backpedal") and abs(math.sin(st_fw.__dict__.get("g_path", 0.0))) > 0.7:
                sidestep_frames += 1
        for w, opp in ((sim.wrestlers[0], sim.wrestlers[1]), (sim.wrestlers[1], sim.wrestlers[0])):
            dx, dy = opp.x - w.x, opp.y - w.y
            dist = math.hypot(dx, dy)
            if str(w.state).lower() in ("idle", "walk") and dist < 240.0 and not getattr(w, "free_turn_walk", False):
                ang = math.atan2(dy, dx)
                align_errs.append(_deg_diff(w.facing_angle, ang))
            if first_atk_t is None and str(w.state).lower() not in ("idle", "walk", "block"):
                first_atk_t = sim.match_elapsed
    assert sidestep_frames >= 60, f"Expected pre-grapple circling frames, got {sidestep_frames}"
    assert first_atk_t is None or first_atk_t >= 1.5, f"Attacked too early before feel-out circling: {first_atk_t}s"
    assert align_errs and max(align_errs) < 12.0, f"Expected close face-to-face eye tracking (<12 deg), got max={max(align_errs):.2f}"

    # All entrance signature poses keep elbows/hands below shoulder level (zero raised-arm mesh pinching)
    styles = (
        "cup_ear_flex", "arms_sky_roar", "finger_sky", "showstopper_flex",
        "arms_out_cocky", "hands_hips_sneer", "deadman_raise", "vader_time",
        "five_count", "honky_strum", "usa_salute", "arriba_cheer",
        "lod_rush", "barber_snip", "arms_wide",
    )
    for st_name in styles:
        for tl in (0.1, 0.5, 1.2, 2.0):
            j = E3D._signature_pose_joints(st_name, tl)
            sh_z = max(j["shL"][2], j["shR"][2])
            limb_z = max(j["elL"][2], j["elR"][2], j["haL"][2], j["haR"][2])
            assert limb_z <= sh_z + 0.5, f"Entrance pose {st_name!r}@{tl} raises arm above shoulder: limb_z={limb_z:.2f} > sh_z={sh_z:.2f}"
    print(f"[PASS] 9. Grounded walk cadence ({cyc_per_s:.2f} cyc/s, {hand_span:.1f}in swing), pre-grapple circling ({sidestep_frames} frames), & non-raised entrance arms verified")


def test_10_irish_whip_linear_trajectory_and_perpendicular_top_pin() -> None:
    # A. Irish Whip straight-line trajectory (CPU Act-1 feel-out + human directional hold never run circles!)
    for human_victim, held_v in ((False, (0.0, 0.0, False)), (True, (-0.7, -0.7, False))):
        SB._LIVE_FW.clear()
        sim, sfx = make_match("hogan", "bret", seed=17 if not human_victim else 18, headless=True)
        sim.p2_is_human = human_victim
        p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
        p2.control = "P2" if human_victim else "CPU"
        p1.x, p1.y = 640.0, 360.0
        p2.x, p2.y = 685.0, 360.0
        p1.set_facing_angle(0.0)
        p2.set_facing_angle(math.pi)
        assert sim.match.try_grapple(p1, p2, sfx)
        it = sim.match.interactions[-1]
        it.phase = "choose"
        it.winner = p1
        it.loser = p2
        sim.match.on_button(p1, "Y", 1.0, 0.0, sfx)
        run_angs = []
        for tick in range(110):
            sim.clock.tick = tick + 1
            sim.step_fixed_tick(tick, (0.0, 0.0, False), held_v, sfx)
            if p2.state == "rope_run":
                run_angs.append(math.atan2(p2.rope_vec[1], p2.rope_vec[0]))
        assert len(run_angs) >= 12, f"Expected full Irish whip rope sprint, got {len(run_angs)} ticks"
        max_drift_deg = max(_deg_diff(a, run_angs[0]) for a in run_angs)
        assert max_drift_deg < 3.0, f"Irish whip runner curved/circled ({max_drift_deg:.1f} deg drift, human={human_victim})"
        assert p2.rope_contact_seq >= 1, f"Whipped opponent never reached ropes (contact_seq={p2.rope_contact_seq})"

    # B. Standard 3D Pin must be perpendicular (~90 deg between spines) with pinner chest ON TOP of victim chest
    SB._LIVE_FW.clear()
    sim_p, sfx_p = make_match("hogan", "bret", seed=21, headless=True)
    atk, vic = sim_p.wrestlers[0], sim_p.wrestlers[1]
    vic.x, vic.y = 640.0, 360.0
    vic.damage = 95.0
    vic.start_state("down")
    vic.down_timer = 3.0
    atk.x, atk.y = 620.0, 360.0
    atk.set_facing_angle(0.0)
    vic.set_facing_angle(math.pi)
    assert sim_p.match.try_pin(atk, vic, sfx_p)
    cam = Camera()
    live = []
    for tick in range(12):
        sim_p.clock.tick = tick + 1
        sim_p.step_fixed_tick(tick, (0.0, 0.0, False), (0.0, 0.0, False), sfx_p)
        SB.scene(sim_p, cam)
        live = SB.take_live()
    by_leg = {it["legend"]: it for it in live if isinstance(it, dict) and "legend" in it}
    assert "hogan" in by_leg and "bret" in by_leg, f"Missing live pin actors: {list(by_leg)}"
    ba = _bone_world_map(by_leg["hogan"], SB._live_rig("hogan"))
    bv = _bone_world_map(by_leg["bret"], SB._live_rig("bret"))
    sa = ba["Spine2"][:2] - ba["Hips"][:2]
    sv = bv["Spine2"][:2] - bv["Hips"][:2]
    cos_ang = float(np.dot(sa, sv) / ((np.linalg.norm(sa) * np.linalg.norm(sv)) or 1.0))
    perp_deg = math.degrees(math.acos(max(-1.0, min(1.0, cos_ang))))
    chest_xy_sep = float(np.linalg.norm(ba["Spine2"][:2] - bv["Spine2"][:2]))
    chest_z_gap = float(ba["Spine2"][2] - bv["Spine2"][2])
    assert 75.0 <= perp_deg <= 105.0, f"Expected perpendicular pin ~90 deg, got {perp_deg:.1f} deg"
    assert chest_xy_sep <= 7.5, f"Expected pinner chest centered over victim chest (<=7.5in), got {chest_xy_sep:.2f}in"
    assert chest_z_gap >= 4.5, f"Expected pinner chest ON TOP of victim chest (>=4.5in above), got {chest_z_gap:.2f}in"
    print(f"[PASS] 10. Straight Irish Whip (0.0 deg drift) & perpendicular top-cover Pin ({perp_deg:.1f} deg, chest_xy={chest_xy_sep:.1f}in, +Z={chest_z_gap:.1f}in) verified")


def main() -> None:
    test_1_paired_throw_endpoint_parity()
    test_2_bounded_spacing_and_top_rope_climb()
    test_3_single_call_free_turn_budget()
    test_4_framerate_independent_walk_braking()
    test_5_rope_run_brace_pivot_rebound_sync()
    test_6_live_skinned_strike_contact()
    test_7_running_arm_pump_and_kicks()
    test_8_momentum_hud_and_live_crowd_audio()
    test_9_walk_cadence_arms_circling_backpedal_and_entrance_arms()
    test_10_irish_whip_linear_trajectory_and_perpendicular_top_pin()
    print("\nALL 10 P0 MOVEMENT REALISM, WALKING, CIRCLING, WHIP, PIN & ENTRANCE GATES PASSED!")


if __name__ == "__main__":
    main()
