"""Rope-Run, Rope-Brace & Rope-Rebound Animation Audit Lab.

Runs a deterministic rope-run -> rope-brace -> rope-rebound -> sprint sequence through
MatchSimulation -> sim_bridge -> LiveRig -> WrestlingRenderer, records per-frame torso pitch,
arm/neck angular velocity, elbow/knee angles, and rope-to-back alignment, and renders a
6-panel 3D contact sheet for before/after visual verification.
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
from render3d import footwork as FW, headlook as HL, ring_spec as RS, sim_bridge as SB
from render3d.camera import Camera
from render3d.live_rig import _quat, get_live_rig
from sim_style import CENTER_X, CENTER_Y, PX_PER_IN

prototype.install()
SB.LIVE_LEGENDS = set(roster.three_d_ids())
prototype.allow_legends(roster.three_d_ids())

OUT_DIR = ROOT / "docs" / "rope_audit"


def run_rope_audit(tag: str = "baseline", render: bool = False) -> dict:
    SB._LIVE_FW.clear()
    HL._HEADS.clear()
    pygame.init()
    sim, sfx = make_match("hogan", "bret", seed=21, headless=True)
    sim.p2_is_human = True
    w1, w2 = sim.wrestlers[0], sim.wrestlers[1]
    w1.control, w2.control = "P1", "P2"
    w1.x, w1.y = float(CENTER_X) + 40.0, float(CENTER_Y)
    w2.x, w2.y = float(CENTER_X) - 120.0, float(CENTER_Y) - 60.0
    w1.set_facing_angle(0.0)
    w2.set_facing_angle(0.0)
    rig = get_live_rig("hogan")

    renderer = None
    if render:
        import moderngl
        from render3d.renderer import WrestlingRenderer
        ctx = moderngl.create_standalone_context(require=330)
        renderer = WrestlingRenderer(ctx, size=(384, 300))

    # Trigger rope run toward right ropes (+X)
    sim.push_edge("P1", "Y", 1.0, 0.0)
    prev_q = None
    dt = 1.0 / 60.0
    frames_log = []
    captured = []
    state_transitions = []
    last_st = ""
    brace_frames = []
    rebound_frames = []

    for f in range(95):
        sim.step_fixed_tick(sim.clock.tick + 1, (1.0 if f < 20 else 0.0, 0.0, True if f < 20 else False), (0.0, 0.0, False), sfx)
        sim.clock.tick += 1
        st_name = str(w1.state)
        if st_name != last_st:
            state_transitions.append((f, st_name))
            last_st = st_name

        wx_in = (w1.x - CENTER_X) / PX_PER_IN
        wy_in = -(w1.y - CENTER_Y) / PX_PER_IN
        cam = Camera(target=(max(-40.0, min(85.0, wx_in)), wy_in, RS.MAT_H + 38.0), half_height=58.0, elevation_deg=15.0, azimuth_deg=-72.0)
        if renderer is not None:
            SB.feed_ropes(renderer.ropes, sim)
            renderer.update(dt)
        acts, spr = SB.scene(sim, cam)
        live = SB.take_live()
        item = next(it for it in live if it["legend"] == "hogan")

        M = np.eye(4)
        M[:3, :3] = FW._rot(item["facing"])
        M[:3, 3] = item["foot"]
        skin = item["skin"]

        def bmat(name):
            bi = rig.idx[name]
            return M @ skin[bi] @ rig.A @ rig.rest[bi]

        bm = {b: bmat(b) for b in ("Hips", "Spine2", "Neck", "Head", "LeftShoulder", "RightShoulder",
                                    "LeftArm", "RightArm", "LeftForeArm", "RightForeArm", "LeftHand", "RightHand")}
        # Torso forward lean in figure space (positive = leaning forward along facing, negative = leaning back into ropes)
        sp_w = bm["Spine2"][:3, 3] - bm["Hips"][:3, 3]
        fwd_w = FW._rot(item["facing"])[:, 1]
        lean_deg = math.degrees(math.atan2(float(np.dot(sp_w, fwd_w)), max(1e-5, float(sp_w[2]))))

        # Local angular speeds
        q_now = {}
        for b in ("Neck", "Head", "LeftArm", "RightArm", "LeftForeArm", "RightForeArm"):
            bi = rig.idx[b]
            p = int(rig.parents[bi])
            R = bm[b][:3, :3]
            Rc = np.array([R[:, c] / max(1e-9, float(np.linalg.norm(R[:, c]))) for c in range(3)]).T
            Rp = bm[rig.names[p]][:3, :3]
            Rpc = np.array([Rp[:, c] / max(1e-9, float(np.linalg.norm(Rp[:, c]))) for c in range(3)]).T
            q_now[b] = _quat(Rpc.T @ Rc)

        neck_spd = arm_spd = 0.0
        if prev_q is not None:
            neck_spd = max(math.degrees(2.0 * math.acos(min(1.0, abs(float(np.dot(prev_q[b], q_now[b])))))) / dt for b in ("Neck", "Head"))
            arm_spd = max(math.degrees(2.0 * math.acos(min(1.0, abs(float(np.dot(prev_q[b], q_now[b])))))) / dt for b in ("LeftArm", "RightArm", "LeftForeArm", "RightForeArm"))
        prev_q = q_now

        # Right hand Y relative to shoulder in figure space (+ = forward in front, - = back toward ropes)
        Rt = FW._rot(item["facing"]).T
        ha_rel_y = float((Rt @ (bm["RightHand"][:3, 3] - bm["RightArm"][:3, 3]))[1])

        rec = {
            "f": f, "state": st_name, "lean_deg": round(lean_deg, 1),
            "neck_deg_s": round(neck_spd, 1), "arm_deg_s": round(arm_spd, 1),
            "haR_rel_y": round(ha_rel_y, 2),
        }
        frames_log.append(rec)
        if st_name == "rope_brace":
            brace_frames.append(rec)
        elif st_name == "rope_rebound":
            rebound_frames.append(rec)

        if renderer is not None:
            want_shot = (
                (st_name == "rope_run" and f == 12)
                or (st_name == "rope_brace" and len(brace_frames) in (2, 7, 12))
                or (st_name == "rope_rebound" and len(rebound_frames) in (3, 10))
            )
            if want_shot and len(captured) < 6:
                renderer.render(cam, acts, cage=False, props=[], sprites=spr, live=live)
                surf = pygame.transform.flip(pygame.image.frombytes(renderer.read_pixels(), renderer.size, "RGB"), False, True)
                captured.append((f, st_name, lean_deg, ha_rel_y, surf))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sheet_path = None
    if captured:
        pw, ph = captured[0][4].get_size()
        cols = 3
        rows = (len(captured) + cols - 1) // cols
        sheet = pygame.Surface((pw * cols, ph * rows))
        sheet.fill((16, 18, 24))
        font = pygame.font.SysFont("consolas", 14, bold=True)
        for i, (fr, stn, ld, hy, surf) in enumerate(captured):
            cx, cy = (i % cols) * pw, (i // cols) * ph
            sheet.blit(surf, (cx, cy))
            lbl = font.render(f"{tag} f={fr} [{stn}] lean={ld:+.0f} haY={hy:+.1f}", True, (255, 240, 120), (12, 14, 18))
            sheet.blit(lbl, (cx + 6, cy + 6))
        sheet_path = OUT_DIR / f"rope_{tag}_sheet.png"
        pygame.image.save(sheet, str(sheet_path))

    arm_spds = [r["arm_deg_s"] for r in frames_log]
    neck_spds = [r["neck_deg_s"] for r in frames_log]
    reb_min_lean = min((r["lean_deg"] for r in rebound_frames), default=0.0)
    brace_min_ha_y = min((r["haR_rel_y"] for r in brace_frames), default=0.0)
    summary = {
        "tag": tag,
        "transitions": state_transitions,
        "brace_frame_count": len(brace_frames),
        "rebound_frame_count": len(rebound_frames),
        "arm_deg_s_p95": round(float(np.percentile(arm_spds, 95)), 1),
        "arm_deg_s_max": round(max(arm_spds), 1),
        "neck_deg_s_p95": round(float(np.percentile(neck_spds, 95)), 1),
        "neck_deg_s_max": round(max(neck_spds), 1),
        "brace_min_haR_rel_y": round(brace_min_ha_y, 2),
        "rebound_min_lean_deg": round(reb_min_lean, 1),
        "sheet": str(sheet_path.relative_to(ROOT)) if sheet_path else None,
    }
    (OUT_DIR / f"rope_{tag}_metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"=== Rope Audit [{tag}] ===")
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="baseline")
    ap.add_argument("--render", action="store_true")
    a = ap.parse_args()
    run_rope_audit(a.tag, a.render)
