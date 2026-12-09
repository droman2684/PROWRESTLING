"""Before/After 3D Running, Kick & Irish-Whip Dropkick Audit Lab.

Measures actual final-skinned foot contact/penetration/drift, stride/cadence vs root travel,
arm-leg counter-phase coordination, kick forward-axis deviation & wrap-around on off-axis
targets, and Irish-whip rebound dropkick synchronization, plus renders fixed-camera
contact sheets into docs/running_kick_audit/.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.dont_write_bytecode = True

import numpy as np
import pygame

import prototype
import roster
from play3d import make_match
from render3d import footwork as FW, headlook as HL, mocap as MC, poses as P, ring_spec as RS, sim_bridge as SB, strikes as SK
from render3d.camera import Camera
from render3d.live_rig import get_live_rig
from sim_style import CENTER_X, CENTER_Y, PX_PER_IN

prototype.install()
SB.LIVE_LEGENDS = set(roster.three_d_ids())
prototype.allow_legends(roster.three_d_ids())

OUT_DIR = ROOT / "docs" / "running_kick_audit"


def _bone_world_pos(rig, skin: np.ndarray, bone_name: str, foot: np.ndarray, facing: float) -> np.ndarray:
    bi = rig.idx.get(bone_name)
    if bi is None:
        return np.asarray(foot, dtype=float)
    M = np.eye(4)
    M[:3, :3] = FW._rot(facing)
    M[:3, 3] = np.asarray(foot, dtype=float)
    bm = M @ skin[bi] @ rig.A @ rig.rest[bi]
    return bm[:3, 3].copy()


def _skinned_sole_z(rig, skin: np.ndarray, side: str, foot: np.ndarray, facing: float) -> float:
    bnames = ("LeftFoot", "LeftToeBase") if side == "L" else ("RightFoot", "RightToeBase")
    zs = [float(_bone_world_pos(rig, skin, bn, foot, facing)[2]) for bn in bnames if bn in rig.idx]
    return min(zs) if zs else float(foot[2])


def audit_running(tag: str, render: bool = False) -> dict:
    results = {}
    run_meta = MC._load().get("run", {}).get("meta", {}) if MC.available("run") else {}
    clip_pts_l = [P.run(i / 32.0)["anL"][1] for i in range(32)]
    clip_pts_r = [P.run(i / 32.0)["anR"][1] for i in range(32)]
    clip_span_in = max(max(clip_pts_l) - min(clip_pts_l), max(clip_pts_r) - min(clip_pts_r))
    results["run_clip"] = {
        "source": run_meta.get("source", "proc"),
        "meta_stride_in": float(run_meta.get("stride_in", 0.0)),
        "measured_ankle_span_in": round(float(clip_span_in), 2),
        "approx_full_cycle_in": round(float(clip_span_in * 2.0), 2),
    }

    renderer = None
    if render:
        import moderngl
        from render3d.renderer import WrestlingRenderer
        ctx = moderngl.create_standalone_context(require=330)
        renderer = WrestlingRenderer(ctx, size=(360, 270))

    for legend in ("hbk", "bret", "vader"):
        SB._LIVE_FW.clear()
        HL._HEADS.clear()
        sim, sfx = make_match(legend, "hogan", seed=17, headless=True)
        sim.p2_is_human = True
        w1, w2 = sim.wrestlers[0], sim.wrestlers[1]
        w1.control, w2.control = "P1", "P2"
        w1.x, w1.y = float(CENTER_X) - 90.0, float(CENTER_Y)
        w2.x, w2.y = float(CENTER_X) - 90.0, float(CENTER_Y) - 110.0
        w1.set_facing_angle(0.0)
        w2.set_facing_angle(0.0)
        rig = get_live_rig(legend)

        sim.push_edge("P1", "Y", 1.0, 0.0)
        dt = 1.0 / 60.0
        prev_foot_pos = {"L": None, "R": None}
        prev_contact = {"L": False, "R": False}
        sole_low = {"L": 99.0, "R": 99.0}
        drifts = []
        min_sole_z = 999.0
        max_swing_z = 0.0
        arm_leg_corr = []
        captured_imgs = []
        capture_ticks = {8, 16, 24, 34, 46, 58}

        for f in range(75):
            sim.step_fixed_tick(sim.clock.tick + 1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
            sim.clock.tick += 1
            wx_in = (w1.x - CENTER_X) / PX_PER_IN
            wy_in = -(w1.y - CENTER_Y) / PX_PER_IN
            cam = Camera(target=(wx_in, wy_in, RS.MAT_H + 38.0), half_height=56.0, elevation_deg=14.0, azimuth_deg=-76.0)
            if renderer is not None:
                SB.feed_ropes(renderer.ropes, sim)
                renderer.update(dt)
            acts, spr = SB.scene(sim, cam)
            live = SB.take_live()
            it1 = next(it for it in live if it["legend"] == legend)
            skin = it1["skin"]
            foot = np.asarray(it1["foot"], dtype=float)
            facing = float(it1["facing"])

            for s_ in ("L", "R"):
                an_w = _bone_world_pos(rig, skin, "LeftFoot" if s_ == "L" else "RightFoot", foot, facing)
                sz = _skinned_sole_z(rig, skin, s_, foot, facing)
                min_sole_z = min(min_sole_z, sz)
                max_swing_z = max(max_swing_z, sz - foot[2])
                # WRC6.1: on the mat = within 1 in of where this boot's sole sits when planted (its lowest
                # height this run, about 1.5-2 in for the mesh's sole); the old 4.5 in counted a boot
                # still dropping onto its spot as planted
                low = sole_low[s_] = min(sole_low[s_], sz - foot[2])
                in_c = (sz - foot[2]) <= low + 1.0
                if in_c and prev_contact[s_] and prev_foot_pos[s_] is not None:
                    d_xy = float(np.linalg.norm(an_w[:2] - prev_foot_pos[s_][:2]))
                    drifts.append(d_xy)
                prev_foot_pos[s_] = an_w
                prev_contact[s_] = in_c

            # Check actual skinned arm vs leg counter-phase in figure space
            Rt = FW._rot(facing).T
            anL = Rt @ (_bone_world_pos(rig, skin, "LeftFoot", foot, facing) - foot)
            anR = Rt @ (_bone_world_pos(rig, skin, "RightFoot", foot, facing) - foot)
            haL = Rt @ (_bone_world_pos(rig, skin, "LeftHand", foot, facing) - foot)
            haR = Rt @ (_bone_world_pos(rig, skin, "RightHand", foot, facing) - foot)
            leg_d = float(anL[1] - anR[1])
            arm_d = float(haR[1] - haL[1])
            if abs(leg_d) > 4.0:
                arm_leg_corr.append(1.0 if (leg_d * arm_d) > 0.0 else -1.0)

            if render and legend == "bret" and f in capture_ticks and renderer is not None:
                renderer.render(cam, acts, cage=False, props=[], sprites=spr, live=live)
                surf = pygame.transform.flip(pygame.image.frombytes(renderer.read_pixels(), renderer.size, "RGB"), False, True)
                captured_imgs.append((f, str(w1.state), surf))

        # Blocked running test: zero forward displacement while running=True
        st = FW.State(0.0, 0.0, np.array([0.0, 0.0, RS.MAT_H]))
        st.vel = np.array([0.0, 0.0])
        ph0 = 0.0
        phase_rates_blocked = []
        for f in range(20):
            st.t = (f + 1) * dt
            FW.locomotion(rig, st, 0.0, dt, rig.cycle_in("walk"), run_cycle_in=rig.cycle_in("run"), running=True)
            ph1 = st.__dict__.get("walk_ph", 0.0)
            phase_rates_blocked.append((ph1 - ph0) / dt)
            ph0 = ph1

        results[legend] = {
            "planted_drift_in_p95": round(float(np.percentile(drifts, 95)) if drifts else 0.0, 3),
            "planted_drift_in_max": round(float(max(drifts)) if drifts else 0.0, 3),
            "min_sole_z_above_mat_in": round(float(min_sole_z - RS.MAT_H), 3),
            "max_swing_lift_in": round(float(max_swing_z), 2),
            "arm_leg_counterphase_pct": round(100.0 * sum(1 for c in arm_leg_corr if c > 0) / max(1, len(arm_leg_corr)), 1),
            "blocked_run_phase_cyc_per_s": round(float(np.mean(phase_rates_blocked)), 3),
        }

        if render and captured_imgs:
            OUT_DIR.mkdir(parents=True, exist_ok=True)
            sheet = pygame.Surface((360 * 3, 270 * 2))
            sheet.fill((12, 16, 28))
            font = pygame.font.SysFont("consolas", 14, bold=True)
            for idx, (ff, wst, im) in enumerate(captured_imgs[:6]):
                cx, cy = (idx % 3) * 360, (idx // 3) * 270
                sheet.blit(im, (cx, cy))
                sheet.blit(font.render(f"{tag} f={ff} [{wst}]", True, (255, 224, 72), (12, 14, 18)), (cx + 6, cy + 6))
            pygame.image.save(sheet, str(OUT_DIR / f"running_{tag}.png"))

    return results


def audit_kicks(tag: str, render: bool = False) -> dict:
    rig = get_live_rig("bret")
    base, bfeet = FW._base_feet(rig)
    legs = rig.leg_info(base, "R")
    kick_ids = [
        "low_kick", "front_kick", "side_kick", "roundhouse_kick",
        "big_boot", "superkick", "running_big_boot",
    ]
    scenarios = {
        "front": np.array([0.0, 38.0, 44.0]),
        "off_axis_75deg": np.array([36.0, 10.0, 44.0]),
        "behind_150deg": np.array([18.0, -32.0, 44.0]),
        "left_side_90deg": np.array([-36.0, 0.0, 44.0]),
    }
    report = {}
    for kid in kick_ids:
        if kid not in SK.STRIKE_LIBRARY:
            continue
        sdef = SK.STRIKE_LIBRARY[kid]
        sc_rep = {}
        for sname, tgt in scenarios.items():
            max_abs_x = 0.0
            min_y_contact = 999.0
            wrap_detected = False
            for i in range(21):
                u = i / 20.0
                j, hands, feet, _ = SK.strike_pose(kid, base, bfeet, u, tgt, legs=legs, rig_height=rig.height)
                if feet and "R" in feet:
                    ank = np.asarray(feet["R"][0], dtype=float)
                    if abs(u - sdef.contact_u) <= 0.16:
                        max_abs_x = max(max_abs_x, abs(float(ank[0])))
                        min_y_contact = min(min_y_contact, float(ank[1]))
                        if ank[1] < 4.0 or ank[0] < -10.0 or ank[0] > 18.0:
                            wrap_detected = True
            sc_rep[sname] = {
                "max_abs_x_in": round(max_abs_x, 2),
                "min_y_contact_in": round(min_y_contact, 2),
                "wrap_detected": wrap_detected,
            }
        report[kid] = sc_rep

    if render:
        import moderngl
        from render3d.renderer import WrestlingRenderer
        ctx = moderngl.create_standalone_context(require=330)
        renderer = WrestlingRenderer(ctx, size=(360, 270))
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        sheet = pygame.Surface((360 * 3, 270 * 2))
        sheet.fill((12, 16, 28))
        font = pygame.font.SysFont("consolas", 14, bold=True)
        panels = [
            ("front_kick", "front", scenarios["front"]),
            ("roundhouse_kick", "front", scenarios["front"]),
            ("side_kick", "front", scenarios["front"]),
            ("front_kick", "behind_150deg", scenarios["behind_150deg"]),
            ("roundhouse_kick", "left_side_90deg", scenarios["left_side_90deg"]),
            ("big_boot", "behind_150deg", scenarios["behind_150deg"]),
        ]
        for idx, (kid, sname, tgt) in enumerate(panels):
            sdef = SK.STRIKE_LIBRARY[kid]
            j, hands, feet, _ = SK.strike_pose(kid, base, bfeet, sdef.contact_u, tgt, legs=legs, rig_height=rig.height)
            skin = rig.skin_mats(j, hands=hands, feet=feet, ground=False)
            foot = np.array([0.0, 0.0, RS.MAT_H])
            cam = Camera(target=(0.0, 10.0, RS.MAT_H + 38.0), half_height=52.0, elevation_deg=18.0, azimuth_deg=-52.0)
            renderer.render(cam, [], cage=False, props=[], sprites=[], live=[
                {"legend": "bret", "skin": skin, "foot": foot, "facing": 0.0, "fist": (1.0, 1.0), "joints": j}
            ])
            im = pygame.transform.flip(pygame.image.frombytes(renderer.read_pixels(), renderer.size, "RGB"), False, True)
            cx, cy = (idx % 3) * 360, (idx // 3) * 270
            sheet.blit(im, (cx, cy))
            sheet.blit(font.render(f"{tag} {kid} ({sname})", True, (255, 224, 72), (12, 14, 18)), (cx + 6, cy + 6))
        pygame.image.save(sheet, str(OUT_DIR / f"kicks_{tag}.png"))

    return report


def audit_dropkick(tag: str, render: bool = False) -> dict:
    """Capture & verify the new two-boot Irish-whip rebound dropkick sequence."""
    SB._LIVE_FW.clear()
    HL._HEADS.clear()
    sim, sfx = make_match("hbk", "bret", seed=33, headless=True)
    sim.p2_is_human = True
    w1, w2 = sim.wrestlers[0], sim.wrestlers[1]
    w1.control, w2.control = "P1", "P2"
    w1.x, w1.y = float(CENTER_X) - 30.0, float(CENTER_Y)
    w2.x, w2.y = float(CENTER_X) + 110.0, float(CENTER_Y)
    w1.set_facing_angle(0.0)
    w2.set_facing_angle(math.pi)
    w1.target = w2
    w2.target = w1
    # Simulate opponent rebounding off the right ropes back toward whipper w1
    w2.whipped_run = True
    w2.whipped_by = w1
    w2.whipped_dropkick_used = False
    w2.rope_vec = (-1.0, 0.0)
    w2.rope_dir = -1.0
    w2.start_state("rope_rebound")
    w2.vx, w2.vy = -260.0, 0.0

    rig = get_live_rig("hbk")
    renderer = None
    if render:
        import moderngl
        from render3d.renderer import WrestlingRenderer
        ctx = moderngl.create_standalone_context(require=330)
        renderer = WrestlingRenderer(ctx, size=(360, 270))

    # Press standing B as whipped opponent returns!
    sim.push_edge("P1", "B", 1.0, 0.0)
    dt = 1.0 / 60.0
    captured = []
    capture_frames = {2, 8, 14, 20, 28, 36}
    max_both_boots_z = 0.0
    hit_registered = False
    move_id_seen = ""

    for f in range(44):
        sim.step_fixed_tick(sim.clock.tick + 1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        sim.clock.tick += 1
        if w1.live_strike_id:
            move_id_seen = str(w1.live_strike_id)
        if w1.attack_has_hit:
            hit_registered = True
        wx_in = ((w1.x + w2.x) * 0.5 - CENTER_X) / PX_PER_IN
        wy_in = -((w1.y + w2.y) * 0.5 - CENTER_Y) / PX_PER_IN
        cam = Camera(target=(wx_in, wy_in, RS.MAT_H + 38.0), half_height=58.0, elevation_deg=14.0, azimuth_deg=-72.0)
        if renderer is not None:
            SB.feed_ropes(renderer.ropes, sim)
            renderer.update(dt)
        acts, spr = SB.scene(sim, cam)
        live = SB.take_live()
        it1 = next(it for it in live if it["legend"] == "hbk")
        foot = np.asarray(it1["foot"], dtype=float)
        facing = float(it1["facing"])
        lz = _skinned_sole_z(rig, it1["skin"], "L", foot, facing) - RS.MAT_H
        rz = _skinned_sole_z(rig, it1["skin"], "R", foot, facing) - RS.MAT_H
        max_both_boots_z = max(max_both_boots_z, min(lz, rz))
        if render and f in capture_frames and renderer is not None:
            renderer.render(cam, acts, cage=False, props=[], sprites=spr, live=live)
            im = pygame.transform.flip(pygame.image.frombytes(renderer.read_pixels(), renderer.size, "RGB"), False, True)
            captured.append((f, str(w1.state), str(w2.state), min(lz, rz), im))

    if render and captured:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        sheet = pygame.Surface((360 * 3, 270 * 2))
        sheet.fill((12, 16, 28))
        font = pygame.font.SysFont("consolas", 13, bold=True)
        for idx, (ff, s1, s2, bz, im) in enumerate(captured[:6]):
            cx, cy = (idx % 3) * 360, (idx // 3) * 270
            sheet.blit(im, (cx, cy))
            sheet.blit(font.render(f"f={ff} {s1}/{s2} minBootZ={bz:.1f}in", True, (255, 224, 72), (12, 14, 18)), (cx + 6, cy + 6))
        pygame.image.save(sheet, str(OUT_DIR / f"dropkick_{tag}.png"))

    return {
        "move_id": move_id_seen,
        "hit_registered": hit_registered,
        "max_both_boots_airborne_in": round(float(max_both_boots_z), 2),
        "opp_end_state": str(w2.state),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="baseline")
    ap.add_argument("--render", action="store_true")
    args = ap.parse_args()
    pygame.init()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rep = {
        "tag": args.tag,
        "running": audit_running(args.tag, render=args.render),
        "kicks": audit_kicks(args.tag, render=args.render),
        "dropkick": audit_dropkick(args.tag, render=args.render),
    }
    out_json = OUT_DIR / f"audit_{args.tag}.json"
    out_json.write_text(json.dumps(rep, indent=2), encoding="utf-8")
    print(json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()
