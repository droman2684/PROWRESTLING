"""Automated Verification & Stress-Test Gate for the 3D Striking Mechanics & Biomechanical Animation System.

Covers every requirement in Section 17:
  1. Valid animation state transitions & illegal-transition guard
  2. Strike duration & frame-accurate active window synchronization (all 18 moves)
  3. Hitbox activation timing (never hits before limb reaches active window)
  4. Duplicate hit prevention
  5. Damage application & distinct Hit / Block / Miss outcomes
  6. Range, facing-direction & height/posture validation
  7. Recovery & punishable whiff duration without startup-timing drift
  8. Input buffering during late follow-through / recovery
  9. Anatomical bone rotation / joint angle limits (no hyperextension, no 0-deg collapse, no NaN/Inf)
 10. Support-foot stability (XY slide & Z drift bounds)
 11. Different character proportions (cruiserweight Owen 70in, medium Bret 73in, powerhouse Hogan 79in)
 12. Frame-rate independence (30 Hz vs 60 Hz vs 120 Hz)
 13. Automated 400-strike continuous combat stress test (combos, blocks, whiffs, state integrity)
 14. Full playable SIM3D MatchSimulation + prototype + sim_bridge integration test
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

from render3d import footwork as FW, strikes as SK
from render3d.live_rig import LiveRig
from render3d.strike_combat import (
    StrikeStateMachine,
    build_opponent_hurtbox,
    evaluate_strike_contact,
)
from render3d.strike_library import (
    FOUNDATIONAL_ORDER,
    FULL_LIBRARY_ORDER,
    STRIKE_LIBRARY,
    evaluate_hit_reaction,
    evaluate_strike,
)


def _bone_pos(rig: LiveRig, skin: np.ndarray, name: str) -> np.ndarray:
    b = rig.idx[name]
    p_rest = (rig.A @ rig.rest[b])[:3, 3]
    return (skin[b] @ np.append(p_rest, 1.0))[:3]


def _joint_angle_deg(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> float:
    v1, v2 = a - b, c - b
    n1, n2 = float(np.linalg.norm(v1)), float(np.linalg.norm(v2))
    if n1 < 1e-6 or n2 < 1e-6:
        return 180.0
    return math.degrees(math.acos(float(np.clip(np.dot(v1, v2) / (n1 * n2), -1.0, 1.0))))


def test_library_completeness_and_timing():
    assert len(FOUNDATIONAL_ORDER) == 6
    assert len(FULL_LIBRARY_ORDER) == 23
    for mid in FULL_LIBRARY_ORDER:
        assert mid in STRIKE_LIBRARY, f"Missing strike: {mid}"
        s = STRIKE_LIBRARY[mid]
        assert s.total_frames >= 18
        assert s.duration_s > 0.25
        assert s.whiff_duration_s > s.duration_s
        act_lo, act_hi = s.active_window_frames
        assert act_lo >= s.anticipation_frames, f"{mid}: active window starts before anticipation ends"
        assert act_lo <= s.contact_frame <= act_hi, f"{mid}: contact_frame outside active window"
        assert act_hi < s.total_frames, f"{mid}: active window exceeds total_frames"
        assert len(s.phases) >= 5 and s.phases[0].u == 0.0 and s.phases[-1].u == 1.0
    print("[PASS] 1. Library completeness & timing (23/23 strikes incl. 5 running strikes)")


def test_state_machine_and_input_buffering():
    sm = StrikeStateMachine()
    assert sm.state == "fighting_stance"
    assert sm.request_strike("jab") is True
    assert sm.state == "strike_anticipation"

    # Step through full jab and verify state progression
    seen = [sm.state]
    dt = 1.0 / 60.0
    for _ in range(40):
        sm.step(dt)
        if sm.state != seen[-1]:
            seen.append(sm.state)
    for req in ("strike_anticipation", "strike_execution", "active_contact", "follow_through", "recovery", "return_to_neutral", "fighting_stance"):
        assert req in seen, f"Missing state {req} in jab lifecycle: {seen}"

    # 1. Hit-confirm input buffering: jab lands -> buffered straight_punch cancels cleanly at cancel_window_u!
    sm2 = StrikeStateMachine()
    sm2.request_strike("jab")
    for _ in range(7):
        sm2.step(dt)
    assert sm2.active_strike.move_id == "jab"
    assert sm2.record_strike_hit(1, hit_stop_s=2.0 / 60.0) is True
    # Buffer straight_punch during hit-stop -> hit-stop must NOT prematurely expire buffer!
    assert sm2.request_strike("straight_punch") is False
    assert sm2.buffer is not None and sm2.buffer.move_id == "straight_punch"
    assert sm2.active_strike.move_id == "jab", "Buffer must not snap-cancel mid-swing!"
    fired_cross_tick = None
    for step_i in range(28):
        sm2.step(dt)
        if sm2.active_strike is not None and sm2.active_strike.move_id == "straight_punch":
            fired_cross_tick = step_i
            break
    assert fired_cross_tick is not None, "Buffered follow-up failed to trigger at hit-confirm cancel window"

    # 2. Whiff punishment: jab WHIFFS -> buffered straight_punch must NOT cancel early (must pay full whiff_duration_s!)
    sm3 = StrikeStateMachine()
    sm3.request_strike("jab")
    jab_def = STRIKE_LIBRARY["jab"]
    for _ in range(18):
        sm3.step(dt)
    assert sm3.is_striking and not sm3.strike_landed
    sm3.request_strike("straight_punch")
    whiff_elapsed_before_fire = None
    for _ in range(25):
        prev_el = sm3.strike_elapsed
        sm3.step(dt)
        if sm3.active_strike is not None and sm3.active_strike.move_id == "straight_punch":
            whiff_elapsed_before_fire = prev_el + dt
            break
    assert whiff_elapsed_before_fire is not None
    assert whiff_elapsed_before_fire >= jab_def.whiff_duration_s - 1e-4, (
        f"Whiff cancel cheated recovery! fired at {whiff_elapsed_before_fire:.3f}s < {jab_def.whiff_duration_s:.3f}s"
    )

    # 3. Low-stamina soft penalty (no silent lockout at 0 stamina; +15% recovery, -12% dmg)
    from render3d.strike_combat import stamina_penalties
    assert stamina_penalties(100.0) == (1.0, 1.0)
    assert stamina_penalties(25.0) == (1.0, 1.0)
    rec0, dmg0 = stamina_penalties(0.0)
    assert abs(rec0 - 1.15) < 1e-6 and abs(dmg0 - 0.88) < 1e-6
    sm4 = StrikeStateMachine(stamina=0.0)
    assert sm4.request_strike("jab") is True, "0 stamina must not silently hard-lock attacks"
    print("[PASS] 2. State machine lifecycle, hit-confirm cancel, whiff penalty, hit-stop buffer & stamina scaling")


def test_hitbox_timing_range_facing_block_duplicate():
    s = STRIKE_LIBRARY["straight_punch"]
    atk_pos = (0.0, 0.0, 0.0)
    hb_in_range = build_opponent_hurtbox(38.0, 0.0, 0.0, math.pi, height_in=74.0)
    hb_far = build_opponent_hurtbox(72.0, 0.0, 0.0, math.pi, height_in=74.0)
    hb_behind = build_opponent_hurtbox(-32.0, 0.0, 0.0, 0.0, height_in=74.0)
    hb_grounded = build_opponent_hurtbox(30.0, 0.0, 0.0, math.pi, height_in=74.0, grounded=True)
    hb_blocking = build_opponent_hurtbox(38.0, 0.0, 0.0, math.pi, height_in=74.0, blocking=True)

    act_lo, act_hi = s.active_u_window
    # Before active window -> NEVER hits!
    r_early = evaluate_strike_contact(s, 0.0, act_lo - 0.05, atk_pos, 0.0, hb_in_range)
    assert r_early.outcome == "none", f"Hit registered before active window: {r_early}"

    # Inside active window, in range -> clean HIT
    r_hit = evaluate_strike_contact(s, act_lo, s.contact_u, atk_pos, 0.0, hb_in_range)
    assert r_hit.outcome == "hit" and r_hit.damage_applied == s.damage

    # Duplicate hit prevention
    r_dup = evaluate_strike_contact(s, act_lo, s.contact_u, atk_pos, 0.0, hb_in_range, already_hit=True)
    assert r_dup.outcome == "none"

    # Out of effective range -> NEVER hits
    r_far = evaluate_strike_contact(s, act_lo, s.contact_u, atk_pos, 0.0, hb_far)
    assert r_far.outcome == "none"

    # Facing wrong way -> NEVER hits
    r_back = evaluate_strike_contact(s, act_lo, s.contact_u, atk_pos, 0.0, hb_behind)
    assert r_back.outcome == "none"

    # Standing punch vs grounded opponent -> NEVER hits
    r_gnd = evaluate_strike_contact(s, act_lo, s.contact_u, atk_pos, 0.0, hb_grounded)
    assert r_gnd.outcome == "none"

    # Ground stomp vs grounded opponent -> HITS; vs standing -> MISSES
    stomp = STRIKE_LIBRARY["standing_stomp"]
    r_stomp_ok = evaluate_strike_contact(stomp, stomp.active_u_window[0], stomp.contact_u, (0.0, 0.0, 0.0), 0.0,
                                         build_opponent_hurtbox(20.0, 0.0, 0.0, math.pi, grounded=True))
    assert r_stomp_ok.outcome == "hit"
    r_stomp_stand = evaluate_strike_contact(stomp, stomp.active_u_window[0], stomp.contact_u, (0.0, 0.0, 0.0), 0.0, hb_in_range)
    assert r_stomp_stand.outcome == "none"

    # Blocking opponent -> distinct BLOCK outcome with reduced chip damage
    r_blk = evaluate_strike_contact(s, act_lo, s.contact_u, atk_pos, 0.0, hb_blocking)
    assert r_blk.outcome == "block" and 0.0 < r_blk.damage_applied < s.damage

    # Low kick bypasses high guard
    lk = STRIKE_LIBRARY["low_kick"]
    r_low_vs_blk = evaluate_strike_contact(lk, lk.active_u_window[0], lk.contact_u, atk_pos, 0.0, hb_blocking)
    assert r_low_vs_blk.outcome == "hit"
    print("[PASS] 3. Hitbox timing, range, facing, posture, block & duplicate-hit prevention")


def test_framerate_independence():
    def run_at_fps(fps: int):
        sm = StrikeStateMachine()
        sm.request_strike("front_kick")
        dt = 1.0 / float(fps)
        hit_t = None
        end_t = None
        s = STRIKE_LIBRARY["front_kick"]
        hb = build_opponent_hurtbox(40.0, 0.0, 0.0, math.pi)
        for step_i in range(fps * 2):
            u0 = sm.strike_u
            sm.step(dt)
            u1 = sm.strike_u
            if hit_t is None and sm.is_striking:
                res = evaluate_strike_contact(s, u0, u1, (0.0, 0.0, 0.0), 0.0, hb, already_hit=(1 in sm.hit_targets))
                if res.outcome == "hit":
                    sm.record_strike_hit(1, res.hit_stop_s)
                    hit_t = (step_i + 1) * dt
            if not sm.is_striking and end_t is None and step_i > 2:
                end_t = (step_i + 1) * dt
                break
        return hit_t, end_t

    h30, e30 = run_at_fps(30)
    h60, e60 = run_at_fps(60)
    h120, e120 = run_at_fps(120)
    assert h30 is not None and h60 is not None and h120 is not None
    assert abs(h60 - h120) < 0.025 and abs(h30 - h60) < 0.045, f"Hit timing drifted across FPS: {h30}, {h60}, {h120}"
    assert abs(e60 - e120) < 0.03 and abs(e30 - e60) < 0.06, f"Duration drifted across FPS: {e30}, {e60}, {e120}"
    print(f"[PASS] 4. Frame-rate independence (hit @ 30/60/120Hz = {h30:.3f}s / {h60:.3f}s / {h120:.3f}s)")


def test_biomechanics_joint_limits_and_proportions():
    rigs = [LiveRig("owen"), LiveRig("bret"), LiveRig("hogan")]
    for rig in rigs:
        base, bfeet = FW._base_feet(rig)
        legs = rig.leg_info(base, "R")
        for mid in FULL_LIBRARY_ORDER:
            s = STRIKE_LIBRARY[mid]
            tgt = np.array((0.0, 34.0 * (rig.height / 74.0), 42.0 if s.target_height == "midsection" else 60.0))
            if s.target_height == "low":
                tgt = np.array((3.0, 32.0 * (rig.height / 74.0), 21.0))
            elif s.target_height == "ground":
                tgt = np.array((0.0, 18.0, 6.0))
            sup_side = s.support_leg
            sup_pts = []
            for i in range(21):
                u = i / 20.0
                j, hands, feet = evaluate_strike(s, base, bfeet, u, tgt, legs=legs, rig_height=rig.height)
                skin = rig.skin_mats(j, ground=True, feet=feet, hands=hands)
                assert np.all(np.isfinite(skin)), f"NaN/Inf skin matrix on {rig.legend}/{mid} u={u}"
                er = _joint_angle_deg(_bone_pos(rig, skin, "RightArm"), _bone_pos(rig, skin, "RightForeArm"), _bone_pos(rig, skin, "RightHand"))
                el = _joint_angle_deg(_bone_pos(rig, skin, "LeftArm"), _bone_pos(rig, skin, "LeftForeArm"), _bone_pos(rig, skin, "LeftHand"))
                kr = _joint_angle_deg(_bone_pos(rig, skin, "RightUpLeg"), _bone_pos(rig, skin, "RightLeg"), _bone_pos(rig, skin, "RightFoot"))
                kl = _joint_angle_deg(_bone_pos(rig, skin, "LeftUpLeg"), _bone_pos(rig, skin, "LeftLeg"), _bone_pos(rig, skin, "LeftFoot"))
                assert 28.0 <= er <= 173.0, f"{rig.legend}/{mid} elbow_R out of bounds: {er:.1f}"
                assert 28.0 <= el <= 173.0, f"{rig.legend}/{mid} elbow_L out of bounds: {el:.1f}"
                assert 25.0 <= kr <= 175.0, f"{rig.legend}/{mid} knee_R out of bounds: {kr:.1f}"
                assert 25.0 <= kl <= 175.0, f"{rig.legend}/{mid} knee_L out of bounds: {kl:.1f}"
                if sup_side in ("L", "R"):
                    sup_pts.append(_bone_pos(rig, skin, "LeftFoot" if sup_side == "L" else "RightFoot"))
            if sup_pts:
                arr = np.array(sup_pts)
                xy_slide = float(np.max(np.linalg.norm(arr[:, :2] - arr[0, :2], axis=1)))
                z_drift = float(np.max(arr[:, 2]) - np.min(arr[:, 2]))
                assert xy_slide <= 0.35, f"{rig.legend}/{mid} support foot slid {xy_slide:.2f} in!"
                assert z_drift <= 1.85, f"{rig.legend}/{mid} support foot floated {z_drift:.2f} in!"

        # Also validate all 9 hit-reaction profiles
        for rk in ("head_light", "head_medium", "head_heavy", "head_snap_up",
                   "body_fold", "chest_chop", "low_buck", "club_crunch", "guard_heavy"):
            for u in (0.0, 0.18, 0.45, 0.80, 1.0):
                dj, dh, df = evaluate_hit_reaction(rk, u, base, bfeet, hit_side=-1.0, intensity=1.1, rig_height=rig.height)
                dskin = rig.skin_mats(dj, ground=True, feet=df, hands=dh)
                assert np.all(np.isfinite(dskin)), f"NaN/Inf hit reaction {rig.legend}/{rk}"
    print("[PASS] 5. Anatomical joint limits, foot stability & multi-build scaling (3 builds x 18 moves + 9 reactions)")


def test_combat_stress_400_strikes():
    rig_a = LiveRig("hogan")
    rig_b = LiveRig("owen")
    base_a, bf_a = FW._base_feet(rig_a)
    legs_a = rig_a.leg_info(base_a, "R")

    sm_a = StrikeStateMachine()
    sm_b = StrikeStateMachine()
    dt = 1.0 / 60.0
    strikes_launched = 0
    hits_landed = 0
    blocks_landed = 0
    whiffs_completed = 0

    for i in range(420):
        mid = FULL_LIBRARY_ORDER[i % len(FULL_LIBRARY_ORDER)]
        s = STRIKE_LIBRARY[mid]
        mode = i % 4  # 0=hit, 1=block, 2=whiff(out of range), 3=hit combo
        dist = 64.0 if mode == 2 else (20.0 if s.target_height == "ground" else (30.0 if mid == "knee_lift" else 38.0))
        hb = build_opponent_hurtbox(
            dist, 0.0, 0.0, math.pi, height_in=rig_b.height,
            grounded=(s.target_height == "ground"),
            blocking=(mode == 1),
        )
        sm_a.stamina = 100.0
        assert sm_a.request_strike(mid) is True
        strikes_launched += 1
        hit_this_strike = 0
        for tick in range(90):
            u0 = sm_a.strike_u
            sm_a.step(dt)
            sm_b.step(dt)
            u1 = sm_a.strike_u
            if sm_a.is_striking:
                # Sample rig pose every 6 ticks during stress to catch numerical/memory issues
                if tick % 6 == 0:
                    j, h, f = evaluate_strike(s, base_a, bf_a, u1, None, legs=legs_a, rig_height=rig_a.height)
                    sk = rig_a.skin_mats(j, ground=True, feet=f, hands=h)
                    assert np.all(np.isfinite(sk))
                res = evaluate_strike_contact(s, u0, u1, (0.0, 0.0, 0.0), 0.0, hb, already_hit=(1 in sm_a.hit_targets))
                if res.outcome in ("hit", "block"):
                    ok = sm_a.record_strike_hit(1, res.hit_stop_s)
                    assert ok is True
                    hit_this_strike += 1
                    if res.outcome == "hit":
                        hits_landed += 1
                    else:
                        blocks_landed += 1
                    sm_b.apply_hit_reaction(res.reaction_kind, res.reaction_dir, hit_stop_s=res.hit_stop_s)
            else:
                break
        assert hit_this_strike <= 1, f"Duplicate hit on strike {i} ({mid})!"
        if mode == 2:
            assert hit_this_strike == 0, f"Out-of-range strike {mid} should have whiffed!"
            whiffs_completed += 1
        assert sm_a.state in ("return_to_neutral", "fighting_stance"), f"Stuck state after {mid}: {sm_a.state}"
        # Settle to neutral cleanly
        for _ in range(10):
            sm_a.step(dt)
            sm_b.step(dt)

    assert strikes_launched == 420
    assert hits_landed >= 200 and blocks_landed >= 30 and whiffs_completed >= 100
    print(f"[PASS] 6. 420-strike combat stress test (hits={hits_landed}, blocks={blocks_landed}, whiffs={whiffs_completed}, 0 corruptions)")


def test_live_match_integration():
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

    sim = main.MatchSimulation(assets_dir=str(ROOT / "assets"), root_dir=str(ROOT), seed=42, load_assets=False)
    sim.start_match({"roster_ids": ["hogan", "bret"], "p2_is_human": False, "match_mode": "SINGLES", "sim_style": "sim3d"},
                    _QuietSFX(), seed=42)
    sim.ref_anims = {}  # enable live 3D bridge path in headless mode without loading classic 2D sprite sheets
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    sim.p2_is_human = True
    p2.control = "P2"  # keep P2 stationary for deterministic strike exchange
    # Position at authentic fighting spacing (38 in)
    from sim_style import CENTER_X, CENTER_Y, PX_PER_IN
    p1.x, p1.y = CENTER_X - 19.0 * PX_PER_IN, CENTER_Y
    p2.x, p2.y = CENTER_X + 19.0 * PX_PER_IN, CENTER_Y
    p1.set_facing_angle(0.0)
    p2.set_facing_angle(math.pi)

    cam = Camera()
    dmg_start = p2.damage
    seen_strikes = set()
    for t in range(1, 240):
        if t in (10, 45, 85, 135, 185):
            btn = "A" if t in (10, 45, 85) else "B"
            sim.push_edge("P1", btn, 1.0, 0.0)
        sim.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), _QuietSFX())
        sim.clock.tick = t
        SB.scene(sim, cam)
        live = SB.take_live()
        assert len(live) >= 2
        for item in live:
            assert np.all(np.isfinite(item["skin"]))
        if getattr(p1, "live_strike_id", ""):
            seen_strikes.add(p1.live_strike_id)

    assert p2.damage > dmg_start, "Live MatchSimulation strikes failed to register synchronized damage!"
    assert len(seen_strikes) >= 2, f"Expected multiple distinct strike moves, got: {seen_strikes}"
    print(f"[PASS] 7. Live SIM3D MatchSimulation integration (dmg={p2.damage:.1f}, moves={sorted(seen_strikes)})")


def test_southpaw_directional_counter_audio_vfx():
    # 1. Southpaw mirror_x symmetry check
    rig = LiveRig("hogan")
    base, bfeet = FW._base_feet(rig)
    tgt = np.array((0.0, 35.0, 60.0))
    j_o, h_o, f_o = evaluate_strike(STRIKE_LIBRARY["jab"], base, bfeet, 0.45, tgt, rig_height=rig.height, mirror_x=False)
    j_s, h_s, f_s = evaluate_strike(STRIKE_LIBRARY["jab"], base, bfeet, 0.45, tgt, rig_height=rig.height, mirror_x=True)
    # Orthodox jab drives L hand forward; southpaw jab drives R hand forward!
    assert h_o["L"][0][1] > h_o["R"][0][1] + 5.0
    assert h_s["R"][0][1] > h_s["L"][0][1] + 5.0
    skin_s = rig.skin_mats(j_s, ground=True, feet=f_s, hands=h_s)
    assert np.all(np.isfinite(skin_s))

    # 2. Directional & running selection bindings
    assert SK.select_punch_move(0, legend="hogan", direction="toward") == "forearm_smash"
    assert SK.select_punch_move(0, legend="perfect", direction="toward") == "backhand_chop"
    assert SK.select_punch_move(2, legend="hogan", direction="away") == "uppercut"
    assert SK.select_kick_move(legend="hogan", direction="toward") == "big_boot"
    assert SK.select_kick_move(legend="owen", direction="away") == "superkick"
    assert SK.select_punch_move(0, legend="hogan", running=True) == "running_lariat"
    assert SK.select_kick_move(legend="bret", running=True) == "dropkick"

    # 3. Counter-hit knockdown & heavy guard-break
    sup = STRIKE_LIBRARY["superkick"]
    hb = build_opponent_hurtbox(40.0, 0.0, 0.0, math.pi, height_in=74.0)
    r_cnt = evaluate_strike_contact(sup, sup.active_u_window[0], sup.contact_u, (0.0, 0.0, 0.0), 0.0, hb,
                                    target_is_attacking=True)
    assert r_cnt.outcome == "hit" and r_cnt.counter_hit and r_cnt.knockdown and r_cnt.damage_applied > sup.damage
    hb_blk = build_opponent_hurtbox(40.0, 0.0, 0.0, math.pi, height_in=74.0, blocking=True)
    r_gb = evaluate_strike_contact(sup, sup.active_u_window[0], sup.contact_u, (0.0, 0.0, 0.0), 0.0, hb_blk,
                                   target_stamina=5.0)
    assert r_gb.outcome == "block" and r_gb.guard_broken and r_gb.guard_stamina_drain > 10.0

    # 4. New procedural audio DSP cues & 3D ImpactVFX
    import audio_dsp
    manifest = audio_dsp.build_audio_manifest()
    for stem in ("slap_0", "club_0", "body_hit_0"):
        assert stem in manifest, f"Missing audio DSP stem: {stem}"
        fn, args = manifest[stem]
        left, right = fn(*args)
        assert len(left) > 1000 and len(left) == len(right)

    from render3d.impact_vfx import ImpactVFXManager
    vfx = ImpactVFXManager()
    vfx.spawn_strike_impact((0.0, 0.0, 60.0), (1.0, 0.0), heavy=True, counter=True)
    vfx.spawn_slam_dust((0.0, 0.0, 36.0), heavy=True)
    assert len(vfx.rings) >= 3 and len(vfx.particles) >= 20
    vfx.update(0.10)
    assert len(vfx.particles) > 0
    print("[PASS] 8. Southpaw mirror, directional/running bindings, counter-hit, guard-break, SFX & VFX")


def test_live_match_authoritative_parity():
    """Verify live MatchSimulation uses identical guard/parry/bypass/duplicate rules as strike_combat."""
    import play3d
    import prototype
    from render3d.strike_combat import AttackRecord

    prototype.install()
    sim, sfx = play3d.make_match("hbk", "macho", seed=31, headless=True)
    atk, dfn = sim.wrestlers[0], sim.wrestlers[1]
    atk.x, atk.y = 560.0, 420.0
    dfn.x, dfn.y = 630.0, 420.0
    atk.set_facing_angle(0.0)
    dfn.set_facing_angle(math.pi)

    # 1. Duplicate hit prevention per unique AttackRecord (must always return 5-tuple!)
    atk.live_strike_id = "straight_punch"
    atk.combat_attack_record = AttackRecord(attack_id=101, move_id="straight_punch", start_tick=1)
    dfn.state = "idle"
    dmg0 = float(dfn.damage)
    kd, blk, par, sx, sy = dfn.take_hit(atk, False, sfx, is_kick=False)
    dmg1 = float(dfn.damage)
    assert dmg1 > dmg0 and atk.combat_attack_record.outcome == "hit" and not blk and not par
    # Second call with same attack_id must be rejected with zero extra damage AND still unpack as 5-tuple!
    kd2, blk2, par2, sx2, sy2 = dfn.take_hit(atk, False, sfx, is_kick=False)
    assert float(dfn.damage) == dmg1 and not kd2 and not par2

    # 2. Timed Perfect Parry (block_hold_time <= 0.16s, front guard vs head strike) -> 0 dmg, attacker recoils, parried=True!
    atk.live_strike_id = "right_hook"
    atk.combat_attack_record = AttackRecord(attack_id=102, move_id="right_hook", start_tick=10)
    dfn.state = "block"
    dfn.block_hold_time = 0.08
    dfn.stamina = 80.0
    dmg_pre_parry = float(dfn.damage)
    kd_p, blk_p, par_p, _sxp, _syp = dfn.take_hit(atk, True, sfx, is_kick=False)
    assert float(dfn.damage) == dmg_pre_parry, "Timed parry must deal 0 damage"
    assert atk.combat_attack_record.outcome == "parry" and blk_p is True and par_p is True and kd_p is False
    assert str(atk.state) == "hit", "Timed parry must recoil the attacker"

    # 3. Rear attack bypasses standing block cleanly!
    atk.x, atk.y = 700.0, 420.0   # behind dfn who faces Left (pi)
    dfn.set_facing_angle(math.pi)
    atk.state = "punch"
    atk.live_strike_id = "straight_punch"
    atk.combat_attack_record = AttackRecord(attack_id=103, move_id="straight_punch", start_tick=20)
    dfn.state = "block"
    dfn.block_hold_time = 0.50
    dfn.take_hit(atk, False, sfx, is_kick=False)
    assert atk.combat_attack_record.outcome == "hit" and str(dfn.state) == "hit"

    # 4. Low kick bypasses standing high guard cleanly!
    atk.x, atk.y = 560.0, 420.0   # back in front of dfn
    atk.live_strike_id = "low_kick"
    atk.combat_attack_record = AttackRecord(attack_id=104, move_id="low_kick", start_tick=30)
    dfn.state = "block"
    dfn.block_hold_time = 0.50
    dfn.take_hit(atk, False, sfx, is_kick=True)
    assert atk.combat_attack_record.outcome == "hit" and str(dfn.state) in ("hit", "fall", "dizzy")
    print("[PASS] 9. Live MatchSimulation parity (duplicate guard, parry recoil, rear & low bypass)")


def main() -> None:
    test_library_completeness_and_timing()
    test_state_machine_and_input_buffering()
    test_hitbox_timing_range_facing_block_duplicate()
    test_framerate_independence()
    test_biomechanics_joint_limits_and_proportions()
    test_combat_stress_400_strikes()
    test_live_match_integration()
    test_southpaw_directional_counter_audio_vfx()
    test_live_match_authoritative_parity()
    print("\nALL 9 STRIKING MECHANICS & BIOMECHANICAL ANIMATION GATES PASSED!")


if __name__ == "__main__":
    main()
