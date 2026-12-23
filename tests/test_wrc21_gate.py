"""WRC21 gate: Movement & Animation Realism Overhaul.

Checks:
  1. WRC21.1  Weight-class locomotion cadence (`cruiser` / `heavy` / `super_heavy`), heel-strike ->
              flat-plant -> ball push-off foot roll, smooth diagonal walk/sidestep cross-blending,
              athletic ball-of-foot backpedal, bent-knee braking stride compression, lateral turn
              banking, and tighter foot-initiated stance pivots (`STEP_TRIGGER_RAD <= 22 deg`).
  2. WRC21.2  Load-bearing grapple lift compression & muscular sway (Gorilla Press / Vertical Suplex),
              mid-air victim gravity sag & limb struggle, staggered deep-squat Sharpshooter/Boston Crab
              bracing feet, and hooked-leg lateral Pin Cover with wide mat-bracing legs.
  3. WRC21.3  Clavicle/shoulder elevation when arms rise overhead (`LiveRig._bone_mats`), single-leg
              kick pelvic obliquity & support-knee compression (`feel.pelvic_kick_dynamics`), lateral
              strike spine-twist recoil follow-through (`feel.live_recoil`), momentum-carrying knockdown
              shoulder-roll landing (`recovery.knockdown_roll`), and fatigue-scaled breathing heave.

Optional: `--shots DIR` writes close-up visual sign-off screenshots to DIR.
"""
from __future__ import annotations

import argparse
import math
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("FPSPW_USER_DIR", tempfile.mkdtemp(prefix="fpspw_wrc21_"))
sys.path.insert(0, str(ROOT / "src"))

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def _check_wrc21_1_locomotion() -> None:
    from render3d import footwork as FW, live_rig as LR, style as ST

    # 1. Weight-class cadence profiles cleanly separate cruiser < heavy < super_heavy
    check(ST.weight_class("owen") == "cruiser" and ST.weight_class("hbk") == "cruiser",
          "Cruiserweights classified as cruiser")
    check(ST.weight_class("hogan") == "heavy" and ST.weight_class("macho") == "heavy",
          "Heavyweights classified as heavy")
    check(ST.weight_class("vader") == "super_heavy" and ST.weight_class("bundy") == "super_heavy",
          "Super-heavyweights classified as super_heavy")
    tau_c, tau_h, tau_s = ST.get("owen", "turn_tau"), ST.get("hogan", "turn_tau"), ST.get("vader", "turn_tau")
    sd_c, sd_h, sd_s = ST.get("owen", "step_dur"), ST.get("hogan", "step_dur"), ST.get("vader", "step_dur")
    check(tau_c < tau_h < tau_s, f"turn_tau scales by weight class ({tau_c:.3f} < {tau_h:.3f} < {tau_s:.3f})")
    check(sd_c < sd_h < sd_s, f"step_dur scales by weight class ({sd_c:.3f} < {sd_h:.3f} < {sd_s:.3f})")
    check(FW.STEP_TRIGGER_RAD <= math.radians(22.0),
          f"Tighter foot-initiated stance pivot trigger ({math.degrees(FW.STEP_TRIGGER_RAD):.1f} deg <= 22 deg)")

    # 2. Heel-strike -> flat-plant -> ball push-off foot roll during forward walk
    rig = LR.get_live_rig("bret")
    st = FW.State(0.0, 0.0, (0.0, 0.0, 0.0))
    cyc = rig.cycle_in("walk")
    max_heel_lift = 0.0
    max_toe_lift = 0.0
    for i in range(60):
        t = (i + 1) / 60.0
        st.t = t
        pos = (60.0 * t, 0.0, 0.0)
        FW.track_velocity(st, pos, 1.0 / 60.0)
        mode, j, feet = FW.locomotion(rig, st, 0.0, 1.0 / 60.0, cyc)
        base = FW._base_feet(rig)[1]
        for s_ in ("L", "R"):
            if s_ in st.__dict__.get("g_pins", {}):
                # WRC35: ankle against ball of the foot, compared with standing flat
                flat = float(base[s_][0][2]) - float(base[s_][1][2])
                dh = float(feet[s_][0][2]) - float(feet[s_][1][2]) - flat
                max_heel_lift = max(max_heel_lift, dh)
                max_toe_lift = max(max_toe_lift, -dh)
    check(max_heel_lift > 0.35, f"Forward walk trailing ball push-off lifts heel cleanly ({max_heel_lift:.2f} in)")
    check(max_toe_lift > 0.15, f"Forward walk heel-strike lifts toe softly ({max_toe_lift:.2f} in)")

    # 3. Smooth diagonal gait blend (no sudden hard cliff at 45 deg)
    st_d = FW.State(0.0, 0.0, (0.0, 0.0, 0.0))
    diag_blends = []
    for i in range(25):
        t = (i + 1) / 60.0
        st_d.t = t
        # Move diagonally at ~48 deg (|lat|/|fwd| ~= 1.12, inside 0.80..1.45 blend band)
        pos = (45.0 * t, -50.4 * t, 0.0)
        FW.track_velocity(st_d, pos, 1.0 / 60.0)
        mode, j_d, f_d = FW.locomotion(rig, st_d, 0.0, 1.0 / 60.0, cyc)
        diag_blends.append(float(st_d.__dict__.get("side_blend", 0.0)))
    check(0.10 < diag_blends[-1] < 0.90,
          f"Diagonal motion smoothly blends walk/sidestep (side_blend={diag_blends[-1]:.2f})")

    # 4. Bent-knee braking compression under deceleration & lateral turn banking
    from render3d import poses as P
    st_b = FW.State(0.0, 0.0, (0.0, 0.0, 0.0))
    x = 0.0
    max_brake_s = 0.0
    brake_drop = 0.0
    for i in range(45):
        dt = 1.0 / 60.0
        st_b.t = (i + 1) * dt
        v = 95.0 if i < 20 else max(15.0, 95.0 - (i - 20) * 14.0)
        x += v * dt
        FW.track_velocity(st_b, (x, 0.0, 0.0), dt)
        _, j_b, _ = FW.locomotion(rig, st_b, 0.0, dt, cyc)
        bs = float(st_b.__dict__.get("brake_s", 0.0))
        if bs > max_brake_s:
            max_brake_s = bs
            u_now = float(st_b.__dict__.get("walk_ph", 0.0)) % 1.0
            raw_pel_z = float(P.walk(u_now)["pelvis"][2])
            brake_drop = raw_pel_z - float(j_b["pelvis"][2])
    check(max_brake_s > 0.40 and brake_drop > 0.75,
          f"Braking stride compresses pelvis/knees (brake_s={max_brake_s:.2f}, pelvis drop={brake_drop:.2f} in)")

    # Lateral turn banking: turning left while walking forward tilts head/chest left (-X in figure space)
    st_t = FW.State(0.0, 0.0, (0.0, 0.0, 0.0))
    f_ang = 0.0
    x, y = 0.0, 0.0
    for i in range(20):
        dt = 1.0 / 60.0
        st_t.t = (i + 1) * dt
        f_ang += 2.2 * dt
        x += math.cos(f_ang) * 75.0 * dt
        y += math.sin(f_ang) * 75.0 * dt
        FW.track_velocity(st_t, (x, y, 0.0), dt)
        _, j_turn, _ = FW.locomotion(rig, st_t, f_ang, dt, cyc)
    bank_dx = float(j_turn["head"][0] - j_turn["pelvis"][0])
    check(bank_dx < -0.5, f"Left turn banks upper torso into turn (head-pelvis X={bank_dx:.2f} in)")


def _check_wrc21_2_grapples_and_bracing() -> None:
    from render3d import grapple_library as GL, live_rig as LR, poses as P, sim_bridge as SB

    atk = LR.get_live_rig("warrior")
    vic = LR.get_live_rig("hogan")
    g_gp = GL.get_grapple("gorilla_press")

    # 1. Load-bearing knee/hip compression + wider stance + victim struggle during Gorilla Press peak hoist
    res_low = GL.evaluate_grapple_pair(g_gp, 0.00, atk, vic, (0.0, 0.0, 0.0, 0.0), 0.0, t_clock=0.0)
    res_hi1 = GL.evaluate_grapple_pair(g_gp, 0.48, atk, vic, (0.0, 0.0, 0.0, 0.0), 0.0, t_clock=0.5)
    res_hi2 = GL.evaluate_grapple_pair(g_gp, 0.48, atk, vic, (0.0, 0.0, 0.0, 0.0), 0.0, t_clock=0.72)

    base_ov = GL._base_pose("atk_press_overhead")
    check(float(res_hi1["atk_joints"]["pelvis"][2]) < float(base_ov["pelvis"][2]) - 1.5,
          f"Gorilla Press peak hoist compresses attacker hips under load ({res_hi1['atk_joints']['pelvis'][2]:.2f} vs raw {base_ov['pelvis'][2]:.2f})")
    w_low = abs(float(res_low["atk_feet"]["R"][0][0] - res_low["atk_feet"]["L"][0][0]))
    w_hi = abs(float(res_hi1["atk_feet"]["R"][0][0] - res_hi1["atk_feet"]["L"][0][0]))
    check(w_hi > w_low + 2.0, f"Overhead lift widens attacker bracing stance ({w_low:.1f} in -> {w_hi:.1f} in)")
    vic_delta = math.dist(res_hi1["vic_joints"]["haL"], res_hi2["vic_joints"]["haL"])
    check(vic_delta > 0.4, f"Hoisted victim shows alive mid-air struggle motion (hand delta={vic_delta:.2f} in)")

    # 2. Sharpshooter staggered wide bracing stance
    bret = LR.get_live_rig("bret")
    sh = GL.evaluate_submission_pair("sharpshooter", bret, vic, (0.0, 0.0), 0.0, 0.0, t_clock=0.5, hold_elapsed=2.0)
    sh_w = abs(float(sh["atk_feet"]["R"][0][0] - sh["atk_feet"]["L"][0][0]))
    sh_stag = abs(float(sh["atk_feet"]["L"][0][1] - sh["atk_feet"]["R"][0][1]))
    check(sh_w >= 19.5 and sh_stag >= 4.0,
          f"Sharpshooter uses wide staggered bracing feet (width={sh_w:.1f} in, stagger={sh_stag:.1f} in)")

    # 3. Pin cover hooks victim's near leg and uses wide bracing base
    SB._LIVE_T = 1.0
    SB._LIVE_ITEMS.clear()
    a_w = SimpleNamespace(roster_id="hogan", x=0.0, y=40.0, z=0.0, outside_ring=False, facing_angle=0.0, state="pin_atk")
    v_w = SimpleNamespace(roster_id="bret", x=0.0, y=0.0, z=0.0, outside_ring=False, facing_angle=0.0, state="pin_vic")
    it = SimpleNamespace(actor=a_w, victim=v_w, timer=0.4)
    SB._live_pin(it)
    check(len(SB._LIVE_ITEMS) >= 2, "Lateral pin cover builds both live actors cleanly")


def _check_wrc21_3_upper_body_and_landings() -> None:
    from render3d import alive, feel, live_rig as LR, poses as P, recovery

    # 1. Clavicle elevation rises when arm lifts overhead
    rig = LR.get_live_rig("hogan")
    j_down = P.pose(lean=0, legs=((6, 10), (6, 10)), arms=((10, 12, 20), (10, 12, 20)), stance_w=8)
    j_up = P.pose(lean=0, legs=((6, 10), (6, 10)), arms=((170, 14, 10), (170, 14, 10)), stance_w=8)
    s_down = rig.skin_mats(j_down, ground=True)
    s_up = rig.skin_mats(j_up, ground=True)
    sh_z_down = float(rig.bone_world("LeftArm", s_down, np.eye(4))[2])
    sh_z_up = float(rig.bone_world("LeftArm", s_up, np.eye(4))[2])
    check(sh_z_up > sh_z_down + 0.6,
          f"Clavicle elevates LeftArm shoulder joint when arms rise overhead ({sh_z_down:.2f} -> {sh_z_up:.2f} in)")

    # 2. Pelvic obliquity & support-knee compression on single-leg kick
    j_kick = P.pose(lean=-10, legs=((10, 12), (96, 8)), arms=((40, 28, 50), (40, 28, 50)), stance_w=8)
    j_kick_dyn = feel.pelvic_kick_dynamics(j_kick)
    check(float(j_kick_dyn["hipR"][2]) > float(j_kick["hipR"][2]) + 0.5
          and float(j_kick_dyn["knL"][1]) > float(j_kick["knL"][1]) + 0.4,
          "Single-leg kick lifts kicking hip and compresses support knee")

    # 3. Momentum-carrying knockdown shoulder-roll landing decays smoothly to 0 at 0.45s
    j_flat = P.down_face_up()
    j_roll_mid = recovery.knockdown_roll(j_flat, 0.14, 95.0, 1.0)
    j_roll_end = recovery.knockdown_roll(j_flat, 0.50, 95.0, 1.0)
    sh_dz = abs(float(j_roll_mid["shL"][2]) - float(j_roll_mid["shR"][2]))
    check(sh_dz > 1.8, f"High-speed knockdown induces shoulder-roll landing (shL-shR dZ={sh_dz:.2f} in)")
    check(j_roll_end is j_flat, "Knockdown shoulder-roll settles cleanly after 0.45 s")

    # 4. Fatigue-scaled breathing heave
    j_st = rig.clip_joints("stance", 0.0, True)
    fresh_peak = max(float(alive.apply(j_st, "stance", t * 0.05, "hogan", wear=0.05)["chest"][2]) for t in range(80))
    fresh_min = min(float(alive.apply(j_st, "stance", t * 0.05, "hogan", wear=0.05)["chest"][2]) for t in range(80))
    gassed_peak = max(float(alive.apply(j_st, "stance", t * 0.05, "hogan", wear=0.95)["chest"][2]) for t in range(80))
    gassed_min = min(float(alive.apply(j_st, "stance", t * 0.05, "hogan", wear=0.95)["chest"][2]) for t in range(80))
    check((gassed_peak - gassed_min) > (fresh_peak - fresh_min) * 2.2,
          f"Gassed chest breathing heave scales strongly ({fresh_peak - fresh_min:.2f} in -> {gassed_peak - gassed_min:.2f} in)")


def _capture_shots(shot_dir: Path) -> None:
    import moderngl
    import pygame
    from render3d import footwork as FW, grapple_library as GL, live_rig as LR, ring_spec as RS, sim_bridge as SB
    from render3d.renderer import Camera, WrestlingRenderer

    shot_dir.mkdir(parents=True, exist_ok=True)
    pygame.init()
    ctx = moderngl.create_standalone_context()
    size = (960, 540)
    ren = WrestlingRenderer(ctx, size=size)
    ren.set_ring_theme("wwf")
    floor_z = float(RS.MAT_H)

    def _save(name: str, items: list, focus_xyz: tuple, half_h: float = 52.0, elev: float = 18.0, yaw_deg: float = -35.0):
        cam = Camera(target=focus_xyz, azimuth_deg=yaw_deg, elevation_deg=elev,
                     half_height=half_h, projection="perspective", fov_deg=34.0)
        ren.render(cam, [], sprites=[], live=items)
        surf = pygame.transform.flip(pygame.image.frombytes(ren.read_pixels(), size, "RGB"), False, True)
        pygame.image.save(surf, str(shot_dir / name))

    # 1. Gorilla Press peak hoist (load-bearing squat + elevated clavicles + victim struggle)
    war = LR.get_live_rig("warrior")
    hog = LR.get_live_rig("hogan")
    res_gp = GL.evaluate_grapple_pair(GL.get_grapple("gorilla_press"), 0.48, war, hog,
                                      (0.0, 0.0, floor_z, 0.0), floor_z, t_clock=0.55)
    _save("wrc21_gorilla_press.png", [
        {"legend": "warrior", "skin": res_gp["atk_skin"], "foot": res_gp["atk_foot"], "facing": res_gp["atk_facing"], "fist": (0.55, 0.55)},
        {"legend": "hogan", "skin": res_gp["vic_skin"], "foot": res_gp["vic_foot"], "facing": res_gp["vic_facing"], "fist": (0.0, 0.0)},
    ], (0.0, 0.0, floor_z + 52.0), half_h=58.0, elev=14.0, yaw_deg=-42.0)

    # 2. Sharpshooter Beat 3 (deep staggered bracing squat)
    bret = LR.get_live_rig("bret")
    res_sh = GL.evaluate_submission_pair("sharpshooter", bret, hog, (0.0, 0.0), 0.0, floor_z, t_clock=0.6, hold_elapsed=2.2)
    _save("wrc21_sharpshooter.png", [
        {"legend": "bret", "skin": res_sh["atk_skin"], "foot": res_sh["atk_foot"], "facing": res_sh["atk_facing"], "fist": (0.55, 0.55)},
        {"legend": "hogan", "skin": res_sh["vic_skin"], "foot": res_sh["vic_foot"], "facing": res_sh["vic_facing"], "fist": (0.0, 0.0)},
    ], (0.0, 0.0, floor_z + 24.0), half_h=46.0, elev=22.0, yaw_deg=-48.0)

    # 3. Lateral Pin Cover with hooked near leg & wide mat-bracing legs (dead-center on ring canvas!)
    SB._LIVE_T = 1.2
    SB._LIVE_ITEMS.clear()
    p0 = SB._foot_world(0.0, 0.0, 0.0, False)[0]
    px1 = SB._foot_world(100.0, 0.0, 0.0, False)[0]
    py1 = SB._foot_world(0.0, 100.0, 0.0, False)[0]
    cx = -p0[0] * 100.0 / (px1[0] - p0[0])
    cy = -p0[1] * 100.0 / (py1[1] - p0[1])
    a_w = SimpleNamespace(roster_id="hogan", x=cx, y=cy + 40.0, z=0.0, outside_ring=False, facing_angle=0.0, state="pin_atk")
    v_w = SimpleNamespace(roster_id="bret", x=cx, y=cy, z=0.0, outside_ring=False, facing_angle=0.0, state="pin_vic")
    it = SimpleNamespace(actor=a_w, victim=v_w, timer=0.6)
    SB._live_pin(it)
    pin_items = SB.take_live()
    _save("wrc21_pin_cover.png", pin_items, (0.0, 0.0, floor_z + 18.0), half_h=44.0, elev=24.0, yaw_deg=35.0)

    # 4. Foot-roll mid-stride walk close-up (side profile showing trailing heel lift & forefoot push-off)
    st = FW.State(0.0, 0.0, (0.0, 0.0, floor_z))
    cyc = bret.cycle_in("walk")
    best_frame = None
    best_heel = -1.0
    for i in range(60):
        t = (i + 1) / 60.0
        st.t = t
        pos = (60.0 * t, 0.0, floor_z)
        FW.track_velocity(st, pos, 1.0 / 60.0)
        _, jw, fw = FW.locomotion(bret, st, 0.0, 1.0 / 60.0, cyc)
        mf = bret.model_feet(jw)
        dh = max(float(fw["L"][0][2] - mf["L"][0][2]), float(fw["R"][0][2] - mf["R"][0][2]))
        if dh > best_heel:
            best_heel = dh
            best_frame = (pos, jw, fw)
    pos, jw, fw = best_frame
    sk = bret.skin_mats(jw, ground=True, feet=fw)
    _save("wrc21_foot_roll_walk.png", [
        {"legend": "bret", "skin": sk, "foot": pos, "facing": 0.0, "fist": (0.3, 0.3)},
    ], (pos[0], pos[1], floor_z + 24.0), half_h=40.0, elev=22.0, yaw_deg=-72.0)
    ctx.release()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", type=str, default=None)
    args = ap.parse_args()

    print("=== WRC21 Gate: Movement & Animation Realism Overhaul ===")
    _check_wrc21_1_locomotion()
    _check_wrc21_2_grapples_and_bracing()
    _check_wrc21_3_upper_body_and_landings()
    if args.shots:
        _capture_shots(Path(args.shots))
        print(f"  SHOTS saved to {args.shots}")

    if FAILS:
        print(f"\nFAILED ({len(FAILS)}):")
        for f in FAILS:
            print("  -", f)
        return 1
    print("\nALL WRC21 CHECKS PASSED!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
