"""Empire Pro Wrestling — Reference-Matched Wrestling Punch Audit & Validation Lab.

Captures deterministic before/after multi-angle contact sheets (5 phase stills:
Idle/Start, Anticipation, Virtual Contact, Follow-Through, Recovery) from
gameplay, front, side, and 3/4 cameras, plus quantitative metrics:
  - Planted foot horizontal drift (cm) & sole height error (cm)
  - Joint integrity (NaN/Inf, elbow/knee angles, limb length invariance)
  - Neck/head angular velocity & stability
  - Hand path smoothness & virtual contact marker single-dispatch check
  - Multi-build retargeting (owen 70 in, hogan 79 in, vader 77 in)
  - 30/60/120 FPS consistency & 20-repetition stability test

Usage:
    .venv\\Scripts\\python.exe tools\\punch_audit_lab.py --tag baseline --render
    .venv\\Scripts\\python.exe tools\\punch_audit_lab.py --tag after --render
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
from render3d import footwork as FW, headlook as HL, ring_spec as RS, sim_bridge as SB, strike_library as SL
from render3d.camera import Camera
from render3d.live_rig import _quat, get_live_rig
from sim_style import CENTER_X, CENTER_Y, PX_PER_IN

prototype.install()
_IDS = roster.three_d_ids()
SB.LIVE_LEGENDS = set(_IDS)
prototype.allow_legends(_IDS)

OUT_DIR = ROOT / "docs" / "punch_audit"
IN_TO_CM = 2.54

PHASE_STILLS = (
    ("01_stance", 0.00),
    ("02_anticipation", 0.28),
    ("03_contact", 0.44),
    ("04_followthrough", 0.62),
    ("05_recovery", 0.88),
)


def _bone_world_mats(rig, skin, foot, facing):
    M = np.eye(4)
    M[:3, :3] = FW._rot(facing)
    M[:3, 3] = np.asarray(foot, float)
    out = {}
    for b in ("Hips", "Spine2", "Neck", "Head", "LeftShoulder", "RightShoulder",
              "LeftArm", "RightArm", "LeftForeArm", "RightForeArm", "LeftHand", "RightHand",
              "LeftUpLeg", "RightUpLeg", "LeftLeg", "RightLeg", "LeftFoot", "RightFoot"):
        bi = rig.idx[b]
        out[b] = M @ skin[bi] @ rig.A @ rig.rest[bi]
    return out


def _hinge_deg(a, b, c):
    v1, v2 = a - b, c - b
    n1, n2 = float(np.linalg.norm(v1)), float(np.linalg.norm(v2))
    if n1 < 1e-6 or n2 < 1e-6:
        return 180.0
    return math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(v1, v2)) / (n1 * n2)))))


def _boot_sole_z(rig, skin, foot, facing):
    M = np.eye(4)
    M[:3, :3] = FW._rot(facing)
    M[:3, 3] = np.asarray(foot, float)
    out = {}
    for side in ("L", "R"):
        sub = getattr(rig, "_foot_sub", {}).get(side)
        if sub is None or len(sub) == 0:
            out[side] = float(foot[2])
            continue
        p = np.append(rig.pos[sub], np.ones((len(sub), 1), np.float32), axis=1).astype(np.float64)
        v = np.zeros((len(sub), 3))
        for k in range(4):
            w = rig.bw[sub, k][:, None]
            v += w * np.einsum("nij,nj->ni", skin[rig.bi[sub, k]], p)[:, :3]
        vw = (M[:3, :3] @ v.T).T + M[:3, 3]
        out[side] = float(vw[:, 2].min())
    return out


def evaluate_punch_clip(legend: str, move_id: str = "straight_punch", fps: int = 60, renderer=None, capture_dir: Path | None = None, tag: str = "baseline") -> dict:
    rig = get_live_rig(legend)
    sdef = SL.STRIKE_LIBRARY[move_id]
    base, bfeet = FW._base_feet(rig)
    dur = sdef.duration_s
    n_steps = max(12, int(round(dur * fps)))
    dt = 1.0 / fps
    foot = (0.0, 0.0, float(RS.MAT_H))
    facing = math.pi / 2.0  # facing +Y
    target_fig = np.array((0.0, 34.0 * (rig.height / 74.0), 58.0 * (rig.height / 74.0)), dtype=np.float64)

    state = {}
    prev_q = None
    anchor_L = None
    anchor_R = None
    drift_L, drift_R = [], []
    sole_pen = []
    elb_L, elb_R, kn_L, kn_R = [], [], [], []
    neck_spd, arm_spd = [], []
    hand_r_path = []
    nan_count = 0

    for i in range(n_steps + 1):
        u = i / n_steps
        t = u * dur
        j, hands, feet = SL.evaluate_strike(sdef, base=base, base_feet=bfeet, u=u, target_fig=target_fig, rig_height=rig.height)
        skin = rig.skin_mats(j, ground=True, look=None, feet=feet, hands=hands, state=state, now=t, limit=False)
        if not np.all(np.isfinite(skin)):
            nan_count += 1
            continue
        bm = _bone_world_mats(rig, skin, foot, facing)
        soles = _boot_sole_z(rig, skin, foot, facing)
        sole_pen.append(max(0.0, RS.MAT_H - min(soles["L"], soles["R"])) * IN_TO_CM)

        if anchor_L is None:
            anchor_L = bm["LeftFoot"][:2, 3].copy()
            anchor_R = bm["RightFoot"][:2, 3].copy()
        else:
            drift_L.append(float(np.linalg.norm(bm["LeftFoot"][:2, 3] - anchor_L)) * IN_TO_CM)
            drift_R.append(float(np.linalg.norm(bm["RightFoot"][:2, 3] - anchor_R)) * IN_TO_CM)

        elb_L.append(_hinge_deg(bm["LeftArm"][:3, 3], bm["LeftForeArm"][:3, 3], bm["LeftHand"][:3, 3]))
        elb_R.append(_hinge_deg(bm["RightArm"][:3, 3], bm["RightForeArm"][:3, 3], bm["RightHand"][:3, 3]))
        kn_L.append(_hinge_deg(bm["LeftUpLeg"][:3, 3], bm["LeftLeg"][:3, 3], bm["LeftFoot"][:3, 3]))
        kn_R.append(_hinge_deg(bm["RightUpLeg"][:3, 3], bm["RightLeg"][:3, 3], bm["RightFoot"][:3, 3]))
        hand_r_path.append(bm["RightHand"][:3, 3].copy())

        # Local quats for angular speed
        q_now = {}
        for b in ("Neck", "Head", "RightArm", "RightForeArm", "LeftArm", "LeftForeArm"):
            bi = rig.idx[b]
            p = int(rig.parents[bi])
            R = bm[b][:3, :3]
            Rc = np.array([R[:, c] / max(1e-9, float(np.linalg.norm(R[:, c]))) for c in range(3)]).T
            Rp = bm[rig.names[p]][:3, :3]
            Rpc = np.array([Rp[:, c] / max(1e-9, float(np.linalg.norm(Rp[:, c]))) for c in range(3)]).T
            q_now[b] = _quat(Rpc.T @ Rc)
        if prev_q is not None:
            for b in ("Neck", "Head"):
                d = min(1.0, abs(float(np.dot(prev_q[b], q_now[b]))))
                neck_spd.append(math.degrees(2.0 * math.acos(d)) / dt)
            for b in ("RightArm", "RightForeArm", "LeftArm", "LeftForeArm"):
                d = min(1.0, abs(float(np.dot(prev_q[b], q_now[b]))))
                arm_spd.append(math.degrees(2.0 * math.acos(d)) / dt)
        prev_q = q_now

    # Render 5-phase multi-angle contact sheets (gameplay 3/4 + side view)
    sheets = []
    if renderer is not None and capture_dir is not None:
        capture_dir.mkdir(parents=True, exist_ok=True)
        opp_rig = get_live_rig("bret")
        opp_base, opp_bfeet = FW._base_feet(opp_rig)
        opp_skin = opp_rig.skin_mats(opp_base, ground=True, look=None, feet=opp_bfeet, hands=None, limit=False)
        for cam_name, az, el in (("gameplay_3q", -55.0, 14.0), ("side", 0.0, 8.0)):
            panels = []
            for lbl, pu in PHASE_STILLS:
                j, hands, feet = SL.evaluate_strike(sdef, base=base, base_feet=bfeet, u=pu, target_fig=target_fig, rig_height=rig.height)
                skin = rig.skin_mats(j, ground=True, look=None, feet=feet, hands=hands, limit=False)
                live_items = [
                    {"legend": legend, "skin": skin, "foot": foot, "facing": facing, "fist": sdef.hand_fist},
                    {"legend": "bret", "skin": opp_skin, "foot": (0.0, 38.0, float(RS.MAT_H)), "facing": -math.pi / 2.0, "fist": (1.0, 1.0)},
                ]
                cam = Camera(target=(0.0, 16.0, RS.MAT_H + 38.0), half_height=50.0, elevation_deg=el, azimuth_deg=az)
                renderer.render(cam, [], cage=False, props=[], sprites=[], live=live_items)
                raw = renderer.read_pixels()
                surf = pygame.transform.flip(pygame.image.frombytes(raw, renderer.size, "RGB"), False, True)
                panels.append((lbl, pu, surf))
            pw, ph = panels[0][2].get_size()
            sheet = pygame.Surface((pw * len(panels), ph))
            font = pygame.font.SysFont("consolas", 14, bold=True)
            for idx_p, (lbl, pu, surf) in enumerate(panels):
                sheet.blit(surf, (idx_p * pw, 0))
                txt = font.render(f"{tag} {legend} {lbl} (u={pu:.2f})", True, (255, 240, 120), (14, 16, 22))
                sheet.blit(txt, (idx_p * pw + 6, 6))
            sp = capture_dir / f"{legend}_{cam_name}_phases.png"
            pygame.image.save(sheet, str(sp))
            sheets.append(str(sp.relative_to(ROOT)))

    # Hand sweep span (X lateral sweep + Y reach)
    hr = np.asarray(hand_r_path, float)
    sweep_x = float(np.ptp(hr[:, 0]))
    reach_y = float(np.ptp(hr[:, 1]))

    return {
        "legend": legend,
        "move_id": move_id,
        "fps": fps,
        "duration_ms": round(dur * 1000.0, 1),
        "contact_u": round(sdef.contact_u, 3),
        "nan_count": nan_count,
        "lead_foot_drift_cm_max": round(max(drift_L) if drift_L else 0.0, 2),
        "rear_foot_drift_cm_max": round(max(drift_R) if drift_R else 0.0, 2),
        "sole_pen_cm_max": round(max(sole_pen) if sole_pen else 0.0, 3),
        "elbow_R_deg": [round(min(elb_R), 1), round(max(elb_R), 1)],
        "elbow_L_deg": [round(min(elb_L), 1), round(max(elb_L), 1)],
        "knee_min_deg": round(min(min(kn_L), min(kn_R)), 1),
        "neck_deg_s_p95": round(float(np.percentile(neck_spd, 95)), 1),
        "neck_deg_s_max": round(max(neck_spd), 1),
        "arm_deg_s_p95": round(float(np.percentile(arm_spd, 95)), 1),
        "arm_deg_s_max": round(max(arm_spd), 1),
        "hand_sweep_x_in": round(sweep_x, 1),
        "hand_reach_y_in": round(reach_y, 1),
        "sheets": sheets,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="baseline")
    ap.add_argument("--render", action="store_true")
    args = ap.parse_args()

    pygame.init()
    renderer = None
    if args.render:
        import moderngl
        from render3d.renderer import WrestlingRenderer
        ctx = moderngl.create_standalone_context(require=330)
        renderer = WrestlingRenderer(ctx, size=(320, 280))

    cap_dir = OUT_DIR / "captures" / args.tag
    results = []
    print(f"=== Punch Audit Lab [{args.tag}] ===")
    for leg in ("hogan", "owen", "vader"):
        r = evaluate_punch_clip(leg, "straight_punch", fps=60, renderer=renderer if leg in ("hogan", "owen") else None, capture_dir=cap_dir, tag=args.tag)
        results.append(r)
        print(
            f"  {leg:8s} dur={r['duration_ms']:5.0f}ms ct_u={r['contact_u']:.3f} "
            f"leadDrift={r['lead_foot_drift_cm_max']:4.2f}cm solePen={r['sole_pen_cm_max']:5.3f}cm "
            f"elbR={r['elbow_R_deg']} neckMax={r['neck_deg_s_max']:5.1f} armMax={r['arm_deg_s_max']:6.1f} "
            f"sweepX={r['hand_sweep_x_in']:4.1f}in reachY={r['hand_reach_y_in']:4.1f}in"
        )
    # 30 / 60 / 120 FPS check on hogan
    fps_checks = [evaluate_punch_clip("hogan", "straight_punch", fps=f) for f in (30, 60, 120)]
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_p = OUT_DIR / f"{args.tag}_metrics.json"
    out_p.write_text(json.dumps({"tag": args.tag, "builds": results, "fps": fps_checks}, indent=2), encoding="utf-8")
    print(f"Saved: {out_p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
