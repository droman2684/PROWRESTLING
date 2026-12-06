"""Empire Pro Wrestling — Human Movement & Animation Diagnostic Laboratory (Phase B & E).

Developer-only, read-only diagnostic harness that executes deterministic scenarios B01–B18
plus Phase C3 layer-isolation experiments through the real MatchSimulation -> sim_bridge ->
LiveRig -> LiveDrawer pipeline, records per-frame biomechanical telemetry (JSONL + summary
JSON), and renders fixed-camera 3D contact sheets for visual inspection.

Usage:
    .venv\\Scripts\\python.exe tools\\anim_audit_lab.py --tag baseline --render
    .venv\\Scripts\\python.exe tools\\anim_audit_lab.py --tag after --render
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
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
from render3d import footwork as FW, headlook as HL, ring_spec as RS, sim_bridge as SB
from render3d.camera import Camera
from render3d.live_rig import _quat, get_live_rig
from sim_style import CENTER_X, CENTER_Y, PX_PER_IN

prototype.install()
_IDS = roster.three_d_ids()
SB.LIVE_LEGENDS = set(_IDS)
prototype.allow_legends(_IDS)

IN_TO_CM = 2.54
AUDIT_DIR = ROOT / "docs" / "animation_audit"

TRACKED_BONES = (
    "Hips", "Spine", "Spine1", "Spine2", "Neck", "Head",
    "LeftShoulder", "RightShoulder",
    "LeftArm", "RightArm", "LeftForeArm", "RightForeArm", "LeftHand", "RightHand",
    "LeftUpLeg", "RightUpLeg", "LeftLeg", "RightLeg", "LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase",
)

LIMB_SEGMENTS = (
    ("LeftUpArm", "LeftArm", "LeftForeArm"),
    ("LeftForeArmSeg", "LeftForeArm", "LeftHand"),
    ("RightUpArm", "RightArm", "RightForeArm"),
    ("RightForeArmSeg", "RightForeArm", "RightHand"),
    ("LeftThigh", "LeftUpLeg", "LeftLeg"),
    ("LeftShin", "LeftLeg", "LeftFoot"),
    ("RightThigh", "RightUpLeg", "RightLeg"),
    ("RightShin", "RightLeg", "RightFoot"),
    ("NeckSeg", "Neck", "Head"),
)


def _reset_live_caches() -> None:
    SB._LIVE_FW.clear()
    SB._WINDED.clear()
    HL._HEADS.clear()
    from render3d import feel as _feel
    _feel._STATE.clear()
    _feel._LAST = None


def _item_model_mat(item: dict) -> np.ndarray:
    M = np.eye(4)
    M[:3, :3] = FW._rot(float(item["facing"]))
    M[:3, 3] = np.asarray(item["foot"], float)
    return M


def _bone_world_mats(rig, item: dict) -> dict[str, np.ndarray]:
    """World-space 4x4 bone transforms for tracked bones."""
    M = _item_model_mat(item)
    skin = item["skin"]
    out = {}
    for b in TRACKED_BONES:
        bi = rig.idx.get(b)
        if bi is None:
            continue
        out[b] = M @ skin[bi] @ rig.A @ rig.rest[bi]
    return out


def _bone_local_quats(rig, bmats: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Normalized parent-relative quaternions (w, x, y, z) from posed bone matrices."""
    out = {}
    for b, W in bmats.items():
        bi = rig.idx[b]
        p = int(rig.parents[bi])
        R = W[:3, :3]
        # Strip uniform scale (e.g. head/hand/foot anatomy scale) before extracting rotation
        cols = np.array([R[:, c] / max(1e-9, float(np.linalg.norm(R[:, c]))) for c in range(3)]).T
        if p >= 0 and rig.names[p] in bmats:
            Rp = bmats[rig.names[p]][:3, :3]
            pcols = np.array([Rp[:, c] / max(1e-9, float(np.linalg.norm(Rp[:, c]))) for c in range(3)]).T
            Rrel = pcols.T @ cols
        else:
            Rrel = cols
        out[b] = _quat(Rrel)
    return out


def _quat_ang_deg(qa: np.ndarray, qb: np.ndarray) -> float:
    d = abs(float(np.dot(qa, qb)))
    d = min(1.0, max(0.0, d))
    return math.degrees(2.0 * math.acos(d))


def _joint_hinge_deg(p_root: np.ndarray, p_mid: np.ndarray, p_end: np.ndarray) -> float:
    """Interior angle (deg) at mid joint: 180 = straight, 90 = right angle."""
    v1 = p_root - p_mid
    v2 = p_end - p_mid
    n1, n2 = float(np.linalg.norm(v1)), float(np.linalg.norm(v2))
    if n1 < 1e-6 or n2 < 1e-6:
        return 180.0
    c = max(-1.0, min(1.0, float(np.dot(v1, v2)) / (n1 * n2)))
    return math.degrees(math.acos(c))


def _boot_sole_z(rig, item: dict) -> dict[str, float]:
    """Lowest skinned Z (world inches) of left and right boot vertices."""
    M = _item_model_mat(item)
    skin = item["skin"]
    out = {}
    for side in ("L", "R"):
        sub = getattr(rig, "_foot_sub", {}).get(side)
        if sub is None or len(sub) == 0:
            out[side] = float(item["foot"][2])
            continue
        p = np.append(rig.pos[sub], np.ones((len(sub), 1), np.float32), axis=1).astype(np.float64)
        v = np.zeros((len(sub), 3))
        for k in range(4):
            w = rig.bw[sub, k][:, None]
            v += w * np.einsum("nij,nj->ni", skin[rig.bi[sub, k]], p)[:, :3]
        vw = (M[:3, :3] @ v.T).T + M[:3, 3]
        out[side] = float(vw[:, 2].min())
    return out


def _rest_segment_lengths(rig) -> dict[str, float]:
    out = {}
    for seg_name, a, b in LIMB_SEGMENTS:
        pa = (rig.A @ rig.rest[rig.idx[a]])[:3, 3]
        pb = (rig.A @ rig.rest[rig.idx[b]])[:3, 3]
        out[seg_name] = float(np.linalg.norm(pb - pa))
    return out


def _pct(vals: list[float], q: float) -> float:
    if not vals:
        return 0.0
    return float(np.percentile(np.asarray(vals, float), q))


def _make_setup(p1: str = "hogan", p2: str = "bret", dist_in: float = 180.0, seed: int = 42):
    _reset_live_caches()
    sim, sfx = make_match(p1, p2, seed=seed, headless=True)
    sim.p2_is_human = True
    w1, w2 = sim.wrestlers[0], sim.wrestlers[1]
    w1.control = "P1"
    w2.control = "P2"
    if hasattr(w2, "is_cpu"):
        w2.is_cpu = False
    cx, cy = float(CENTER_X), float(CENTER_Y)
    half_px = dist_in * 0.5 * PX_PER_IN
    w1.x, w1.y, w1.z = cx - half_px, cy, 0.0
    w2.x, w2.y, w2.z = cx + half_px, cy, 0.0
    w1.set_facing_angle(0.0)
    w2.set_facing_angle(math.pi)
    w1.state = "idle"
    w2.state = "idle"
    w1.state_time = 0.0
    w2.state_time = 0.0
    return sim, sfx, w1, w2


def _build_scenarios():
    """Return list of (id, title, config) for B01..B18."""
    def idle_fn(sim, w1, w2, f, dt):
        return (0.0, 0.0, False), (0.0, 0.0, False)

    def walk_fwd(sim, w1, w2, f, dt):
        # Walk right (+x) across ring for ~3.2s
        return (1.0, 0.0, False) if f < 190 else (0.0, 0.0, False), (0.0, 0.0, False)

    def walk_back_strafe(sim, w1, w2, f, dt):
        # Close enough to stay facing w2: backpedal, strafe up, strafe down
        if f < 75:
            return (-1.0, 0.0, False), (0.0, 0.0, False)
        if f < 150:
            return (0.0, 1.0, False), (0.0, 0.0, False)
        if f < 225:
            return (0.0, -1.0, False), (0.0, 0.0, False)
        return (0.0, 0.0, False), (0.0, 0.0, False)

    def start_stop(sim, w1, w2, f, dt):
        cyc = f % 60
        return ((1.0, 0.0, False) if cyc < 30 else (0.0, 0.0, False)), (0.0, 0.0, False)

    def turns_45_90_180(sim, w1, w2, f, dt):
        # 45 deg -> 90 deg -> 180 deg -> -90 deg -> 0 deg
        if f < 40:
            return (0.707, 0.707, False), (0.0, 0.0, False)
        if f < 80:
            return (0.0, 1.0, False), (0.0, 0.0, False)
        if f < 130:
            return (-1.0, 0.0, False), (0.0, 0.0, False)
        if f < 180:
            return (0.0, -1.0, False), (0.0, 0.0, False)
        return (1.0, 0.0, False), (0.0, 0.0, False)

    def walk_run_walk(sim, w1, w2, f, dt):
        if f < 60:
            return (1.0, 0.0, False), (0.0, 0.0, False)
        if f < 140:
            return (1.0, 0.0, True), (0.0, 0.0, False)
        if f < 200:
            return (1.0, 0.0, False), (0.0, 0.0, False)
        return (0.0, 0.0, False), (0.0, 0.0, False)

    def single_punch(sim, w1, w2, f, dt):
        if f == 20 or f == 75:
            sim.push_edge("P1", "A", 1.0, 0.0)
        return (0.0, 0.0, False), (0.0, 0.0, False)

    def combo_punches(sim, w1, w2, f, dt):
        if f in (15, 35, 55, 85, 105):
            sim.push_edge("P1", "A", 1.0, 0.0)
        return (0.0, 0.0, False), (0.0, 0.0, False)

    def kicks(sim, w1, w2, f, dt):
        if f in (20, 75):
            sim.push_edge("P1", "B", 1.0, 0.0)
        return (0.0, 0.0, False), (0.0, 0.0, False)

    def receive_hits(sim, w1, w2, f, dt):
        # P2 punches (A) and kicks (B) P1 (we measure P1 as victim!)
        if f == 20:
            sim.push_edge("P2", "A", -1.0, 0.0)
        elif f == 70:
            sim.push_edge("P2", "B", -1.0, 0.0)
        elif f == 120:
            sim.push_edge("P2", "A", -1.0, 0.0)
        return (0.0, 0.0, False), (0.0, 0.0, False)

    def grapple_enter_exit(sim, w1, w2, f, dt):
        if f == 15:
            sim.push_edge("P1", "X", 1.0, 0.0)
        if f == 90:
            sim.push_edge("P1", "A", 1.0, 0.0)
        return (0.0, 0.0, False), (0.0, 0.0, False)

    def throw_and_knockdown(sim, w1, w2, f, dt):
        if f == 10:
            sim.push_edge("P1", "X", 1.0, 0.0)
        elif f == 35:
            sim.push_edge("P1", "X", 1.0, 0.0)
        return (0.0, 0.0, False), (0.0, 0.0, False)

    def getup_from_down(sim, w1, w2, f, dt):
        if f == 1:
            w1.state = "down"
            w1.state_time = 0.0
            w1.down_duration = 0.8
            w1.getup_dur = 1.4
        return (0.0, 0.0, False), (0.0, 0.0, False)

    def ropes_collision(sim, w1, w2, f, dt):
        # Push straight into the left ropes (-x)
        return (-1.0, 0.0, False), (0.0, 0.0, False)

    def rapid_changes(sim, w1, w2, f, dt):
        dirs = ((1, 0), (-1, 0), (0, 1), (0, -1), (0.7, 0.7), (-0.7, -0.7))
        d = dirs[(f // 12) % len(dirs)]
        if f in (25, 65, 110):
            sim.push_edge("P1", "X", d[0], d[1])
        return (d[0], d[1], False), (0.0, 0.0, False)

    return [
        ("B01", "Idle 10s (far opponent)", dict(p1="hogan", p2="bret", dist=180.0, frames=600, fn=idle_fn, who_idx=0, shots=[60, 180, 300, 480])),
        ("B02", "Wrestling stance 10s (guard)", dict(p1="hogan", p2="bret", dist=52.0, frames=600, fn=idle_fn, who_idx=0, shots=[60, 180, 360, 540])),
        ("B03", "Walk forward across ring", dict(p1="hogan", p2="bret", dist=220.0, frames=220, fn=walk_fwd, who_idx=0, shots=[20, 50, 80, 110, 140, 170])),
        ("B04", "Walk backward and strafe L/R", dict(p1="hogan", p2="bret", dist=70.0, frames=240, fn=walk_back_strafe, who_idx=0, shots=[25, 55, 100, 130, 175, 205])),
        ("B05", "Start/stop repeatedly", dict(p1="hogan", p2="bret", dist=220.0, frames=240, fn=start_stop, who_idx=0, shots=[25, 35, 85, 95])),
        ("B06", "Turn 45/90/180 deg", dict(p1="hogan", p2="bret", dist=200.0, frames=220, fn=turns_45_90_180, who_idx=0, shots=[20, 60, 105, 155])),
        ("B07", "Walk to run to walk", dict(p1="hogan", p2="bret", dist=220.0, frames=220, fn=walk_run_walk, who_idx=0, shots=[35, 85, 115, 170])),
        ("B08", "Single punch from guard", dict(p1="hogan", p2="bret", dist=38.0, frames=130, fn=single_punch, who_idx=0, shots=[15, 25, 32, 42, 82, 92])),
        ("B09", "Repeated punches combo", dict(p1="hogan", p2="bret", dist=38.0, frames=150, fn=combo_punches, who_idx=0, shots=[20, 40, 60, 90])),
        ("B10", "Front/roundhouse kick", dict(p1="hogan", p2="bret", dist=42.0, frames=130, fn=kicks, who_idx=0, shots=[26, 33, 44, 88])),
        ("B11", "Receive light/heavy hits", dict(p1="hogan", p2="bret", dist=38.0, frames=170, fn=receive_hits, who_idx=0, shots=[26, 32, 40, 76, 84, 128])),
        ("B12", "Enter/hold/exit grapple", dict(p1="hogan", p2="bret", dist=36.0, frames=150, fn=grapple_enter_exit, who_idx=0, shots=[10, 25, 50, 100])),
        ("B13", "Throw & knockdown", dict(p1="hogan", p2="bret", dist=36.0, frames=180, fn=throw_and_knockdown, who_idx=0, shots=[20, 45, 70, 110])),
        ("B14", "Get up from fall/down", dict(p1="hogan", p2="bret", dist=120.0, frames=180, fn=getup_from_down, who_idx=0, shots=[15, 65, 100, 145])),
        ("B15", "Move against ropes", dict(p1="hogan", p2="bret", dist=140.0, frames=180, fn=ropes_collision, who_idx=0, shots=[40, 90, 140, 175])),
        ("B16", "Rapid direction & action changes", dict(p1="hogan", p2="bret", dist=110.0, frames=180, fn=rapid_changes, who_idx=0, shots=[20, 32, 72, 120])),
        ("B18_owen", "Small wrestler walk (owen)", dict(p1="owen", p2="bret", dist=220.0, frames=180, fn=walk_fwd, who_idx=0, shots=[30, 70, 110, 150])),
        ("B18_vader", "Super-heavy walk (vader)", dict(p1="vader", p2="bret", dist=220.0, frames=180, fn=walk_fwd, who_idx=0, shots=[30, 70, 110, 150])),
    ]


def run_scenario(
    sid: str,
    title: str,
    cfg: dict,
    renderer=None,
    render_dir: Path | None = None,
    jsonl_path: Path | None = None,
    toggles: dict | None = None,
    render_fps: int = 60,
) -> dict:
    # Apply optional layer toggles (Phase C3 isolation)
    saved = (SB.LIVE_HEADLOOK, SB.LIVE_ALIVE, SB.LIVE_FOOTWORK)
    if toggles:
        if "headlook" in toggles:
            SB.LIVE_HEADLOOK = bool(toggles["headlook"])
        if "alive" in toggles:
            SB.LIVE_ALIVE = bool(toggles["alive"])
        if "footwork" in toggles:
            SB.LIVE_FOOTWORK = bool(toggles["footwork"])

    try:
        sim, sfx, w1, w2 = _make_setup(cfg["p1"], cfg["p2"], cfg["dist"])
        who = sim.wrestlers[cfg["who_idx"]]
        rig = get_live_rig(who.roster_id)
        rest_lens = _rest_segment_lengths(rig)
        cam = Camera(target=(0.0, 0.0, RS.MAT_H + 36.0), half_height=65.0, elevation_deg=18.0, azimuth_deg=-90.0)

        prev_quats: dict[str, np.ndarray] | None = None
        prev_foot_pos: dict[str, np.ndarray] = {}
        contact_anchor: dict[str, np.ndarray] = {}

        nan_count = 0
        max_limb_err_pct = 0.0
        ang_speeds: dict[str, list[float]] = {b: [] for b in ("Neck", "Head", "LeftArm", "RightArm", "LeftForeArm", "RightForeArm", "LeftUpLeg", "RightUpLeg", "LeftLeg", "RightLeg", "Spine2")}
        elbow_angles: list[float] = []
        knee_angles: list[float] = []
        neck_tilt_deg: list[float] = []
        head_yaw_deg: list[float] = []
        head_pitch_deg: list[float] = []
        planted_drift_cm: list[float] = []
        sole_pen_cm: list[float] = []
        foot_clear_in: list[float] = []
        pose_times_ms: list[float] = []

        shots_set = set(cfg.get("shots", [])) if renderer is not None else set()
        captured_frames: list[tuple[int, str, pygame.Surface]] = []

        jsonl_f = jsonl_path.open("w", encoding="utf-8") if jsonl_path else None
        sim_dt = 1.0 / 60.0
        # For 30/60/120 FPS test: render every N sim ticks or 2x per tick
        frames = cfg["frames"]
        step_mult = 2 if render_fps == 30 else 1
        sub_renders = 2 if render_fps == 120 else 1

        for f in range(frames):
            h1, h2 = cfg["fn"](sim, w1, w2, f, sim_dt)
            sim.step_fixed_tick(sim.clock.tick + 1, h1, h2, sfx)
            sim.clock.tick += 1

            if f % step_mult != 0:
                continue

            for sr in range(sub_renders):
                t_start = time.perf_counter()
                # Fixed camera centered on target wrestler for consistent visual framing
                wx_in = (who.x - CENTER_X) / PX_PER_IN
                wy_in = -(who.y - CENTER_Y) / PX_PER_IN
                cam_f = Camera(target=(wx_in, wy_in, RS.MAT_H + 38.0), half_height=54.0, elevation_deg=14.0, azimuth_deg=-68.0)
                acts, spr = SB.scene(sim, cam_f)
                live = SB.take_live()
                pose_times_ms.append((time.perf_counter() - t_start) * 1000.0)

                item = None
                for it in live:
                    if it["legend"] == who.roster_id:
                        item = it
                        break
                if item is None:
                    continue

                skin = item["skin"]
                if not np.all(np.isfinite(skin)):
                    nan_count += 1
                    continue

                bmats = _bone_world_mats(rig, item)
                quats = _bone_local_quats(rig, bmats)
                eff_dt = sim_dt * step_mult / sub_renders

                # Limb length invariance
                for seg_name, a, b in LIMB_SEGMENTS:
                    cur_l = float(np.linalg.norm(bmats[b][:3, 3] - bmats[a][:3, 3]))
                    ref_l = rest_lens[seg_name]
                    if ref_l > 1e-4:
                        err = abs(cur_l - ref_l) / ref_l * 100.0
                        if err > max_limb_err_pct:
                            max_limb_err_pct = err

                # Angular speeds
                frame_ang = {}
                if prev_quats is not None and eff_dt > 1e-6:
                    for b in ang_speeds:
                        if b in quats and b in prev_quats:
                            spd = _quat_ang_deg(prev_quats[b], quats[b]) / eff_dt
                            ang_speeds[b].append(spd)
                            frame_ang[b] = spd
                prev_quats = quats

                # Elbow & knee interior angles
                for side in ("Left", "Right"):
                    ea = _joint_hinge_deg(bmats[side + "Arm"][:3, 3], bmats[side + "ForeArm"][:3, 3], bmats[side + "Hand"][:3, 3])
                    ka = _joint_hinge_deg(bmats[side + "UpLeg"][:3, 3], bmats[side + "Leg"][:3, 3], bmats[side + "Foot"][:3, 3])
                    elbow_angles.append(ea)
                    knee_angles.append(ka)

                # Neck/Head tilt relative to Spine2 up axis
                sp2_v = bmats["Neck"][:3, 3] - bmats["Spine2"][:3, 3]
                nk_v = bmats["Head"][:3, 3] - bmats["Neck"][:3, 3]
                n_sp, n_nk = float(np.linalg.norm(sp2_v)), float(np.linalg.norm(nk_v))
                if n_sp > 1e-5 and n_nk > 1e-5:
                    nt = math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(sp2_v, nk_v)) / (n_sp * n_nk)))))
                    neck_tilt_deg.append(nt)

                # Headlook state
                hl_st = HL._HEADS.get(id(who))
                if hl_st is not None:
                    head_yaw_deg.append(math.degrees(hl_st.yaw))
                    head_pitch_deg.append(math.degrees(hl_st.pitch))

                # Sole penetration & planted foot horizontal drift
                soles = _boot_sole_z(rig, item)
                z_floor = RS.MAT_H
                for side, bname in (("L", "LeftFoot"), ("R", "RightFoot")):
                    pen_in = max(0.0, z_floor - soles[side])
                    sole_pen_cm.append(pen_in * IN_TO_CM)
                    clr = soles[side] - z_floor
                    foot_clear_in.append(clr)
                    ank_xy = bmats[bname][:2, 3].copy()
                    # Contact interval: sole within 0.6 in of mat & standing/walking
                    in_contact = (clr <= 0.6) and str(who.state) in ("idle", "walk", "run", "punch", "kick", "hit", "block")
                    if in_contact:
                        if side not in contact_anchor:
                            contact_anchor[side] = ank_xy
                        else:
                            drift = float(np.linalg.norm(ank_xy - contact_anchor[side])) * IN_TO_CM
                            planted_drift_cm.append(drift)
                    else:
                        contact_anchor.pop(side, None)
                    prev_foot_pos[side] = ank_xy

                if jsonl_f is not None and sr == 0:
                    rec = {
                        "scenario_id": sid,
                        "character_id": who.roster_id,
                        "frame": f,
                        "time_s": round(f * sim_dt, 4),
                        "dt_s": round(eff_dt, 5),
                        "state": str(who.state),
                        "root_xyz": [round(float(x), 3) for x in item["foot"]],
                        "pelvis_xyz": [round(float(x), 3) for x in bmats["Hips"][:3, 3]],
                        "head_xyz": [round(float(x), 3) for x in bmats["Head"][:3, 3]],
                        "neck_ang_deg_s": round(frame_ang.get("Neck", 0.0), 1),
                        "head_ang_deg_s": round(frame_ang.get("Head", 0.0), 1),
                        "armL_ang_deg_s": round(frame_ang.get("LeftArm", 0.0), 1),
                        "armR_ang_deg_s": round(frame_ang.get("RightArm", 0.0), 1),
                        "foreL_ang_deg_s": round(frame_ang.get("LeftForeArm", 0.0), 1),
                        "foreR_ang_deg_s": round(frame_ang.get("RightForeArm", 0.0), 1),
                        "sole_L_z": round(soles["L"] - z_floor, 3),
                        "sole_R_z": round(soles["R"] - z_floor, 3),
                    }
                    jsonl_f.write(json.dumps(rec) + "\n")

                if sr == 0 and f in shots_set and renderer is not None:
                    renderer.render(cam_f, acts, cage=False, props=[], sprites=spr, live=live)
                    raw = renderer.read_pixels()
                    surf = pygame.transform.flip(pygame.image.frombytes(raw, renderer.size, "RGB"), False, True)
                    captured_frames.append((f, str(who.state), surf))

        if jsonl_f is not None:
            jsonl_f.close()

        # Save contact sheet if frames captured
        sheet_path = None
        if captured_frames and render_dir is not None:
            render_dir.mkdir(parents=True, exist_ok=True)
            pw, ph = captured_frames[0][2].get_size()
            cols = min(3, len(captured_frames))
            rows = (len(captured_frames) + cols - 1) // cols
            sheet = pygame.Surface((cols * pw, rows * ph))
            sheet.fill((18, 20, 26))
            font = pygame.font.SysFont("consolas", 15, bold=True)
            for idx_c, (fr, st_name, surf) in enumerate(captured_frames):
                cx = (idx_c % cols) * pw
                cy = (idx_c // cols) * ph
                sheet.blit(surf, (cx, cy))
                lbl = font.render(f"{sid} f={fr} ({fr/60:.2f}s) [{st_name}]", True, (255, 240, 120), (12, 14, 18))
                sheet.blit(lbl, (cx + 6, cy + 6))
            sheet_path = render_dir / f"{sid}_sheet.png"
            pygame.image.save(sheet, str(sheet_path))

        arm_all = ang_speeds["LeftArm"] + ang_speeds["RightArm"] + ang_speeds["LeftForeArm"] + ang_speeds["RightForeArm"]
        neck_head_all = ang_speeds["Neck"] + ang_speeds["Head"]
        leg_all = ang_speeds["LeftUpLeg"] + ang_speeds["RightUpLeg"] + ang_speeds["LeftLeg"] + ang_speeds["RightLeg"]

        return {
            "id": sid,
            "title": title,
            "character": cfg["p1"],
            "frames": frames,
            "render_fps": render_fps,
            "nan_count": nan_count,
            "max_limb_length_err_pct": round(max_limb_err_pct, 3),
            "neck_head_ang_deg_s": {
                "p50": round(_pct(neck_head_all, 50), 1),
                "p95": round(_pct(neck_head_all, 95), 1),
                "max": round(max(neck_head_all) if neck_head_all else 0.0, 1),
                "spikes_gt_400": sum(1 for x in neck_head_all if x > 400.0),
            },
            "neck_tilt_deg": {
                "p50": round(_pct(neck_tilt_deg, 50), 1),
                "p95": round(_pct(neck_tilt_deg, 95), 1),
                "max": round(max(neck_tilt_deg) if neck_tilt_deg else 0.0, 1),
            },
            "arm_ang_deg_s": {
                "p50": round(_pct(arm_all, 50), 1),
                "p95": round(_pct(arm_all, 95), 1),
                "max": round(max(arm_all) if arm_all else 0.0, 1),
                "spikes_gt_600": sum(1 for x in arm_all if x > 600.0),
            },
            "elbow_deg": {
                "min": round(min(elbow_angles) if elbow_angles else 0.0, 1),
                "max": round(max(elbow_angles) if elbow_angles else 0.0, 1),
            },
            "leg_ang_deg_s": {
                "p50": round(_pct(leg_all, 50), 1),
                "p95": round(_pct(leg_all, 95), 1),
                "max": round(max(leg_all) if leg_all else 0.0, 1),
            },
            "knee_deg": {
                "min": round(min(knee_angles) if knee_angles else 0.0, 1),
                "max": round(max(knee_angles) if knee_angles else 0.0, 1),
            },
            "planted_foot_drift_cm": {
                "p50": round(_pct(planted_drift_cm, 50), 2),
                "p95": round(_pct(planted_drift_cm, 95), 2),
                "max": round(max(planted_drift_cm) if planted_drift_cm else 0.0, 2),
                "samples": len(planted_drift_cm),
            },
            "sole_penetration_cm": {
                "p95": round(_pct(sole_pen_cm, 95), 3),
                "max": round(max(sole_pen_cm) if sole_pen_cm else 0.0, 3),
            },
            "pose_update_ms": {
                "p50": round(_pct(pose_times_ms, 50), 2),
                "p95": round(_pct(pose_times_ms, 95), 2),
            },
            "capture": str(sheet_path.relative_to(ROOT)) if sheet_path else None,
        }
    finally:
        SB.LIVE_HEADLOOK, SB.LIVE_ALIVE, SB.LIVE_FOOTWORK = saved


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="baseline")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--only", default="", help="Comma-separated scenario IDs to run")
    args = ap.parse_args()

    pygame.init()
    renderer = None
    if args.render:
        import moderngl
        from render3d.renderer import WrestlingRenderer
        ctx = moderngl.create_standalone_context(require=330)
        renderer = WrestlingRenderer(ctx, size=(384, 320))

    metrics_dir = AUDIT_DIR / "metrics" / args.tag
    metrics_dir.mkdir(parents=True, exist_ok=True)
    captures_dir = AUDIT_DIR / "captures" / args.tag

    only_set = {x.strip() for x in args.only.split(",") if x.strip()}
    scenarios = _build_scenarios()
    jsonl_ids = {"B01", "B02", "B03", "B04", "B06", "B08", "B11", "B12", "B16"}

    results = []
    print(f"=== Animation Audit Lab [{args.tag}] ===")
    print(f"{'ID':10s} {'NeckP95':>8s} {'NeckMax':>8s} {'ArmP95':>8s} {'ArmMax':>8s} {'ElbMin':>6s} {'Drift95':>8s} {'DriftMx':>8s} {'PenMax':>7s} {'Limb%':>6s}")
    for sid, title, cfg in scenarios:
        if only_set and sid not in only_set:
            continue
        jp = (metrics_dir / f"{sid}.jsonl") if sid in jsonl_ids else None
        r = run_scenario(sid, title, cfg, renderer=renderer, render_dir=captures_dir if args.render else None, jsonl_path=jp)
        results.append(r)
        print(
            f"{sid:10s} "
            f"{r['neck_head_ang_deg_s']['p95']:8.1f} {r['neck_head_ang_deg_s']['max']:8.1f} "
            f"{r['arm_ang_deg_s']['p95']:8.1f} {r['arm_ang_deg_s']['max']:8.1f} "
            f"{r['elbow_deg']['min']:6.1f} "
            f"{r['planted_foot_drift_cm']['p95']:8.2f} {r['planted_foot_drift_cm']['max']:8.2f} "
            f"{r['sole_penetration_cm']['max']:7.3f} {r['max_limb_length_err_pct']:6.2f}"
        )

    # B17: Frame-rate dependence (30 / 60 / 120 FPS on B03 walk)
    fps_results = []
    if not only_set or "B17" in only_set:
        b03_cfg = dict(next(c for s, _, c in scenarios if s == "B03"))
        for fps in (30, 60, 120):
            r = run_scenario(f"B17_walk_{fps}fps", f"Walk @ {fps} FPS", b03_cfg, render_fps=fps)
            fps_results.append(r)
            print(
                f"{r['id']:10s} "
                f"{r['neck_head_ang_deg_s']['p95']:8.1f} {r['neck_head_ang_deg_s']['max']:8.1f} "
                f"{r['arm_ang_deg_s']['p95']:8.1f} {r['arm_ang_deg_s']['max']:8.1f} "
                f"{r['elbow_deg']['min']:6.1f} "
                f"{r['planted_foot_drift_cm']['p95']:8.2f} {r['planted_foot_drift_cm']['max']:8.2f} "
                f"{r['sole_penetration_cm']['max']:7.3f} {r['max_limb_length_err_pct']:6.2f}"
            )

    # Phase C3: Layer isolation experiments on B01 (idle), B03 (walk), B11 (hit)
    iso_results = []
    if not only_set or "C3" in only_set:
        print("\n--- Phase C3 Layer Isolation ---")
        for base_id in ("B01", "B03", "B11"):
            bcfg = dict(next(c for s, _, c in scenarios if s == base_id))
            for label, tog in (
                ("no_headlook", {"headlook": False}),
                ("no_alive", {"alive": False}),
                ("no_footwork", {"footwork": False}),
            ):
                r = run_scenario(f"C3_{base_id}_{label}", f"{base_id} ({label})", bcfg, toggles=tog)
                iso_results.append(r)
                print(
                    f"{r['id']:20s} "
                    f"NeckP95={r['neck_head_ang_deg_s']['p95']:6.1f} Max={r['neck_head_ang_deg_s']['max']:6.1f} | "
                    f"ArmP95={r['arm_ang_deg_s']['p95']:6.1f} Max={r['arm_ang_deg_s']['max']:6.1f} | "
                    f"Drift95={r['planted_foot_drift_cm']['p95']:6.2f}cm"
                )

    summary = {
        "tag": args.tag,
        "scenarios": results,
        "fps_consistency": fps_results,
        "isolation": iso_results,
    }
    out_json = metrics_dir / "summary.json"
    out_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nSaved summary: {out_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
