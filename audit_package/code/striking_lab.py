"""Dedicated 3D Striking Mechanics & Biomechanical Animation Test Environment.

Interactive & headless inspection lab for all 18 strikes in `render3d.strike_library`.

Interactive Controls:
  Left / Right       : Previous / Next strike (all 18 moves)
  Space              : Pause / Resume
  , / .  (or [ / ])  : Step -1 / +1 frame at 60 FPS reference
  - / =              : Slower / Faster playback (0.10x, 0.25x, 0.50x, 1.00x, 1.50x)
  R                  : Toggle auto-repeat (or replay immediately when paused)
  1 / 2 / 3 / 4      : Camera perspectives — Front / Side / Rear / 3/4 Broadcast
  B                  : Toggle skeletal bone overlay
  A                  : Toggle joint local coordinate axes (RGB = XYZ)
  H                  : Toggle active strike hitbox & opponent hurtbox overlay
  F                  : Toggle root position & foot contact markers
  M                  : Cycle opponent mode (Stationary / Moving / Blocking / Grounded)
  W / E              : Cycle Attacker / Defender wrestler body build
  Up / Down          : Adjust fighter spacing (-/+ 2 in)
  Backspace          : Reset characters to starting positions
  Esc                : Quit

Headless CLI Capture:
  .venv\\Scripts\\python.exe src\\striking_lab.py --capture all --out screenshots/striking_lab
  .venv\\Scripts\\python.exe src\\striking_lab.py --capture foundational --overlays --out screenshots/striking_lab
"""
from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import numpy as np

from render3d import arena, footwork as FW, poses as P
from render3d.live_rig import LiveRig
from render3d.renderer import Camera, WrestlingRenderer, camera_matrices
from render3d.strike_combat import (
    StrikeStateMachine,
    build_opponent_hurtbox,
    evaluate_strike_contact,
)
from render3d.strike_library import (
    FOUNDATIONAL_ORDER,
    FULL_LIBRARY_ORDER,
    STRIKE_LIBRARY,
    StrikeDef,
    evaluate_hit_reaction,
    evaluate_strike,
)

LEGENDS = ("hogan", "bret", "owen", "warrior", "perfect", "dibiase", "hbk", "macho")
SPEEDS = (0.10, 0.25, 0.50, 1.00, 1.50)
OPP_MODES = ("stationary", "moving", "blocking", "grounded")
CAMERAS = {
    "front": ("Front", -15.0, 14.0, 48.0),
    "side": ("Side", -90.0, 10.0, 48.0),
    "rear": ("Rear", 165.0, 14.0, 48.0),
    "three_quarter": ("3/4 Broadcast", -56.0, 24.0, 50.0),
}
KEY_AXIS_BONES = (
    "Hips", "Spine2", "LeftArm", "LeftForeArm", "RightArm", "RightForeArm",
    "LeftUpLeg", "LeftLeg", "RightUpLeg", "RightLeg",
)


def _model_mat(foot, facing: float) -> np.ndarray:
    a = facing - math.pi * 0.5
    c, s = math.cos(a), math.sin(a)
    M = np.eye(4, dtype=np.float64)
    M[0, 0], M[0, 1], M[1, 0], M[1, 1] = c, -s, s, c
    M[:3, 3] = foot
    return M


def _project_pt(vp: np.ndarray, size: tuple[int, int], pt) -> tuple[int, int]:
    c = vp @ np.array((pt[0], pt[1], pt[2], 1.0), dtype=np.float64)
    w = c[3] if abs(c[3]) > 1e-6 else 1.0
    sx = (c[0] / w * 0.5 + 0.5) * size[0]
    sy = (1.0 - (c[1] / w * 0.5 + 0.5)) * size[1]
    return int(round(sx)), int(round(sy))


def _bone_world_pos(rig: LiveRig, skin: np.ndarray, M: np.ndarray, bone_idx: int) -> np.ndarray:
    p_rest = (rig.A @ rig.rest[bone_idx])[:3, 3]
    return (M @ skin[bone_idx] @ np.append(p_rest, 1.0))[:3]


def _bone_world_rot(rig: LiveRig, skin: np.ndarray, M: np.ndarray, bone_idx: int) -> np.ndarray:
    R_rest = (rig.A @ rig.rest[bone_idx])[:3, :3]
    sc = float(np.linalg.norm(R_rest[:, 0])) or 1.0
    return (M[:3, :3] @ skin[bone_idx][:3, :3] @ (R_rest / sc))


def _target_in_fig(strike: StrikeDef, atk_foot, atk_facing: float, def_foot, opp_height: float, opp_grounded: bool) -> np.ndarray:
    sc = opp_height / 74.0
    if opp_grounded or strike.target_height == "ground":
        world_tgt = np.array((def_foot[0], def_foot[1], def_foot[2] + 6.5 * sc), dtype=np.float64)
    elif strike.target_height == "head":
        world_tgt = np.array((def_foot[0], def_foot[1], def_foot[2] + 61.5 * sc), dtype=np.float64)
    elif strike.target_height == "chest":
        world_tgt = np.array((def_foot[0], def_foot[1], def_foot[2] + 51.0 * sc), dtype=np.float64)
    elif strike.target_height == "low":
        world_tgt = np.array((def_foot[0], def_foot[1], def_foot[2] + 22.0 * sc), dtype=np.float64)
    else:
        world_tgt = np.array((def_foot[0], def_foot[1], def_foot[2] + 43.0 * sc), dtype=np.float64)
    # Pull target slightly toward attacker so contact lands on front surface, not deep inside torso
    d_xy = np.array((atk_foot[0] - def_foot[0], atk_foot[1] - def_foot[1], 0.0), dtype=np.float64)
    n_xy = float(np.linalg.norm(d_xy))
    if n_xy > 1e-4 and strike.target_height != "ground":
        world_tgt = world_tgt + (d_xy / n_xy) * (4.2 * sc)
    Rt = FW._rot(atk_facing).T
    return Rt @ (world_tgt - np.asarray(atk_foot, dtype=np.float64))


class StrikingLabSession:
    """State holder for interactive or headless striking inspection."""

    def __init__(self, move_id: str = "jab", atk_legend: str = "hogan", def_legend: str = "bret"):
        self.move_idx = FULL_LIBRARY_ORDER.index(move_id) if move_id in FULL_LIBRARY_ORDER else 0
        self.atk_idx = LEGENDS.index(atk_legend) if atk_legend in LEGENDS else 0
        self.def_idx = LEGENDS.index(def_legend) if def_legend in LEGENDS else 1
        self.speed_idx = SPEEDS.index(1.00)
        self.opp_mode_idx = 0
        self.cam_key = "three_quarter"
        self.paused = False
        self.auto_repeat = True
        self.show_bones = True
        self.show_axes = False
        self.show_boxes = True
        self.show_feet = True
        self.mirror_x = False
        self.spacing_in = 40.0
        self.rigs: dict[str, LiveRig] = {}
        from render3d.impact_vfx import ImpactVFXManager
        self.vfx = ImpactVFXManager()
        self.reset()

    def rig(self, legend: str) -> LiveRig:
        r = self.rigs.get(legend)
        if r is None:
            r = self.rigs[legend] = LiveRig(legend)
        return r

    @property
    def strike(self) -> StrikeDef:
        return STRIKE_LIBRARY[FULL_LIBRARY_ORDER[self.move_idx]]

    @property
    def atk_rig(self) -> LiveRig:
        return self.rig(LEGENDS[self.atk_idx])

    @property
    def def_rig(self) -> LiveRig:
        return self.rig(LEGENDS[self.def_idx])

    @property
    def opp_mode(self) -> str:
        return OPP_MODES[self.opp_mode_idx]

    def reset(self) -> None:
        self.sm = StrikeStateMachine()
        self.def_sm = StrikeStateMachine()
        self.atk_pos = np.array((-self.spacing_in * 0.5, 0.0, arena.MAT_H), dtype=np.float64)
        self.def_pos = np.array((self.spacing_in * 0.5, 0.0, arena.MAT_H), dtype=np.float64)
        self.atk_facing = 0.0
        self.def_facing = math.pi
        self.elapsed_lab = 0.0
        self.pause_between = 0.0
        self.prev_limb_world: np.ndarray | None = None
        self.prev_u = 0.0
        self.last_outcome = "ready"
        self.last_contact_pt = None
        self.def_damage = 0.0
        self.def_push_x = 0.0
        self.trigger_current()

    def trigger_current(self) -> None:
        sdef = self.strike
        self.sm = StrikeStateMachine()
        self.def_sm = StrikeStateMachine()
        self.def_push_x = 0.0
        self.prev_limb_world = None
        self.prev_u = 0.0
        self.last_outcome = "active"
        self.last_contact_pt = None
        if sdef.target_height == "ground":
            self.atk_pos[0] = -10.0
            self.def_pos[0] = 10.0
        else:
            self.atk_pos[0] = -self.spacing_in * 0.5
            self.def_pos[0] = self.spacing_in * 0.5
        self.def_pos[1] = 0.0
        self.sm.request_strike(sdef.move_id)

    def step(self, dt: float) -> None:
        self.elapsed_lab += dt
        if self.opp_mode == "moving" and self.strike.target_height != "ground":
            # Smooth lateral/depth oscillation so moving-target tracking & miss recovery can be tested
            self.def_pos[1] = 14.0 * math.sin(self.elapsed_lab * 1.4)
            self.def_pos[0] = self.spacing_in * 0.5 + 6.0 * math.sin(self.elapsed_lab * 0.9)
        else:
            self.def_pos[1] = 0.0

        dx = self.def_pos[0] - self.atk_pos[0]
        dy = self.def_pos[1] - self.atk_pos[1]
        self.atk_facing = math.atan2(dy, dx) if math.hypot(dx, dy) > 1e-4 else 0.0
        self.def_facing = self.atk_facing + math.pi

        if self.opp_mode == "blocking":
            self.def_sm.set_blocking(True)
        else:
            self.def_sm.set_blocking(False)

        u_before = self.sm.strike_u
        self.sm.step(dt)
        self.def_sm.step(dt)
        self.vfx.update(dt)

        if self.sm.is_striking and self.sm.active_strike is not None:
            sdef = self.sm.active_strike
            u_now = self.sm.strike_u
            atk_skin, _ = self._eval_attacker(u_now)
            M_atk = _model_mat(self.atk_pos, self.atk_facing)
            limb_bone = sdef.active_limb_bones()[0]
            limb_world = _bone_world_pos(self.atk_rig, atk_skin, M_atk, self.atk_rig.idx[limb_bone])
            p0 = self.prev_limb_world if self.prev_limb_world is not None else limb_world
            self.prev_limb_world = limb_world

            grounded = (self.opp_mode == "grounded" or sdef.target_height == "ground")
            hb = build_opponent_hurtbox(
                float(self.def_pos[0] + self.def_push_x), float(self.def_pos[1]), float(self.def_pos[2]),
                self.def_facing, height_in=self.def_rig.height,
                grounded=grounded, blocking=(self.opp_mode == "blocking"),
            )
            res = evaluate_strike_contact(
                sdef, u_before, u_now,
                (float(self.atk_pos[0]), float(self.atk_pos[1]), float(self.atk_pos[2])),
                self.atk_facing, hb,
                already_hit=(1 in self.sm.hit_targets),
                limb_p0_world=p0, limb_p1_world=limb_world,
            )
            if res.outcome in ("hit", "block"):
                if self.sm.record_strike_hit(1, res.hit_stop_s):
                    self.def_damage = min(100.0, self.def_damage + res.damage_applied)
                    self.last_outcome = f"{res.outcome.upper()} ({res.damage_applied:.1f} dmg)"
                    self.last_contact_pt = res.contact_point
                    if res.contact_point is not None:
                        if sdef.target_height == "ground":
                            self.vfx.spawn_slam_dust((res.contact_point[0], res.contact_point[1], float(arena.MAT_H)), heavy=False)
                        else:
                            self.vfx.spawn_strike_impact(
                                res.contact_point,
                                dir_xy=(math.cos(self.atk_facing), math.sin(self.atk_facing)),
                                heavy=sdef.heavy, counter=res.counter_hit, blocked=(res.outcome == "block"),
                            )
                    self.def_sm.apply_hit_reaction(
                        res.reaction_kind, res.reaction_dir,
                        duration_s=0.45 if sdef.heavy else 0.36,
                        knockdown=res.knockdown, hit_stop_s=res.hit_stop_s,
                    )
            self.prev_u = u_now
        else:
            if not self.sm.strike_landed and self.last_outcome == "active":
                self.last_outcome = "MISS (whiff)"
            if self.auto_repeat:
                self.pause_between += dt
                if self.pause_between >= 0.35:
                    self.pause_between = 0.0
                    self.trigger_current()

        # Subtle defender pushback on hit reaction
        if self.def_sm.state == "hit_reaction":
            ru = min(1.0, self.def_sm.state_time / max(0.1, self.def_sm.reaction_duration))
            amp = 5.5 if self.strike.heavy else 2.6
            self.def_push_x = amp * math.sin(min(1.0, ru * 1.4) * math.pi * 0.5)
        else:
            self.def_push_x *= max(0.0, 1.0 - dt * 6.0)

    def _eval_attacker(self, u: float):
        atk = self.atk_rig
        base, bfeet = FW._base_feet(atk)
        sdef = self.strike
        if self.sm.is_striking:
            legs = atk.leg_info(base, sdef.kick_leg or "R")
            grounded = (self.opp_mode == "grounded" or sdef.target_height == "ground")
            def_foot = (self.def_pos[0] + self.def_push_x, self.def_pos[1], self.def_pos[2])
            tgt = _target_in_fig(sdef, self.atk_pos, self.atk_facing, def_foot, self.def_rig.height, grounded)
            whiff = 1.0 if (u > sdef.contact_u + 0.08 and not self.sm.strike_landed) else 0.0
            j, hands, feet = evaluate_strike(sdef, base, bfeet, u, tgt, legs=legs, rig_height=atk.height,
                                             whiff=whiff, mirror_x=self.mirror_x)
            skin = atk.skin_mats(j, ground=True, feet=feet, hands=hands)
            fist_out = (sdef.hand_fist[1], sdef.hand_fist[0]) if self.mirror_x else sdef.hand_fist
            return skin, fist_out
        skin = atk.skin_mats(base, ground=True, feet=bfeet)
        return skin, (1.0, 1.0)

    def _eval_defender(self):
        dfn = self.def_rig
        base, bfeet = FW._base_feet(dfn)
        grounded = (self.opp_mode == "grounded" or self.strike.target_height == "ground")
        if grounded:
            dj = P.down_face_up()
            return dfn.skin_mats(dj, ground=True), (0.0, 0.0)
        if self.def_sm.state == "hit_reaction":
            ru = min(1.0, self.def_sm.state_time / max(0.1, self.def_sm.reaction_duration))
            dj, dh, df = evaluate_hit_reaction(
                self.def_sm.reaction_kind or "head_medium", ru, base, bfeet,
                hit_side=self.def_sm.reaction_dir,
                intensity=1.15 if self.strike.heavy else 0.9,
                rig_height=dfn.height,
            )
            return dfn.skin_mats(dj, ground=True, feet=df, hands=dh), (1.0, 1.0)
        if self.def_sm.state == "blocking":
            dj, dh, df = evaluate_hit_reaction("guard_light", 0.0, base, bfeet, rig_height=dfn.height)
            return dfn.skin_mats(dj, ground=True, feet=df, hands=dh), (1.0, 1.0)
        return dfn.skin_mats(base, ground=True, feet=bfeet), (1.0, 1.0)

    def draw_overlays(self, surf, cam: Camera, atk_skin: np.ndarray, def_skin: np.ndarray) -> None:
        import pygame
        size = surf.get_size()
        vp, _ = camera_matrices(cam, size[0] / size[1])
        M_atk = _model_mat(self.atk_pos, self.atk_facing)
        def_foot = np.array((self.def_pos[0] + self.def_push_x, self.def_pos[1], self.def_pos[2]), dtype=np.float64)
        M_def = _model_mat(def_foot, self.def_facing)

        # 1. Skeletal bones
        if self.show_bones:
            for rig, skin, M, col in (
                (self.atk_rig, atk_skin, M_atk, (80, 235, 255)),
                (self.def_rig, def_skin, M_def, (255, 165, 95)),
            ):
                pts = [_project_pt(vp, size, _bone_world_pos(rig, skin, M, i)) for i in range(len(rig.names))]
                for i, p_idx in enumerate(rig.parents):
                    if p_idx >= 0:
                        pygame.draw.line(surf, col, pts[int(p_idx)], pts[i], 2)
                for pt in pts:
                    pygame.draw.circle(surf, (255, 255, 255), pt, 3)

        # 2. Joint local axes (RGB = X/Y/Z)
        if self.show_axes:
            ax_len = 5.5
            for bname in KEY_AXIS_BONES:
                if bname not in self.atk_rig.idx:
                    continue
                bi = self.atk_rig.idx[bname]
                o = _bone_world_pos(self.atk_rig, atk_skin, M_atk, bi)
                R = _bone_world_rot(self.atk_rig, atk_skin, M_atk, bi)
                po = _project_pt(vp, size, o)
                for c_i, col in ((0, (255, 70, 70)), (1, (70, 255, 70)), (2, (80, 150, 255))):
                    pe = _project_pt(vp, size, o + R[:, c_i] * ax_len)
                    pygame.draw.line(surf, col, po, pe, 2)

        # 3. Root position & foot contact points
        if self.show_feet:
            for foot_pos, col in ((self.atk_pos, (255, 230, 80)), (def_foot, (220, 160, 255))):
                rx, ry = _project_pt(vp, size, foot_pos)
                pygame.draw.line(surf, col, (rx - 7, ry), (rx + 7, ry), 2)
                pygame.draw.line(surf, col, (rx, ry - 7), (rx, ry + 7), 2)
            for fname in ("LeftFoot", "RightFoot"):
                bi = self.atk_rig.idx[fname]
                fp = _bone_world_pos(self.atk_rig, atk_skin, M_atk, bi)
                grounded_f = (fp[2] - arena.MAT_H) < 5.5
                fcol = (70, 240, 120) if grounded_f else (255, 190, 50)
                px, py = _project_pt(vp, size, (fp[0], fp[1], arena.MAT_H + 0.5))
                pygame.draw.circle(surf, fcol, (px, py), 8, 2)

        # 4. Active hitbox & opponent hurtbox
        if self.show_boxes:
            sdef = self.strike
            u_now = self.sm.strike_u
            act_lo, act_hi = sdef.active_u_window
            is_active = self.sm.is_striking and (act_lo <= u_now <= act_hi)
            # Limb hitbox circle
            limb_name = sdef.active_limb_bones()[0]
            lp = _bone_world_pos(self.atk_rig, atk_skin, M_atk, self.atk_rig.idx[limb_name])
            lx, ly = _project_pt(vp, size, lp)
            hcol = (255, 55, 55) if is_active else (220, 200, 80)
            pygame.draw.circle(surf, hcol, (lx, ly), 18 if is_active else 11, 3 if is_active else 1)

            # Opponent hurtbox wireframe rectangle (top & bottom rings projected)
            grounded = (self.opp_mode == "grounded" or sdef.target_height == "ground")
            hb = build_opponent_hurtbox(
                float(def_foot[0]), float(def_foot[1]), float(def_foot[2]),
                self.def_facing, height_in=self.def_rig.height,
                grounded=grounded, blocking=(self.opp_mode == "blocking"),
            )
            bcol = (90, 220, 255) if hb.blocking else ((255, 165, 60) if hb.grounded else (80, 240, 130))
            pts_lo, pts_hi = [], []
            for a_i in range(8):
                ang = a_i * math.pi * 0.25
                wx = hb.center_xy[0] + math.cos(ang) * hb.radius_in
                wy = hb.center_xy[1] + math.sin(ang) * hb.radius_in
                pts_lo.append(_project_pt(vp, size, (wx, wy, hb.z_lo)))
                pts_hi.append(_project_pt(vp, size, (wx, wy, hb.z_hi)))
            pygame.draw.polygon(surf, bcol, pts_lo, 1)
            pygame.draw.polygon(surf, bcol, pts_hi, 1)
            for i in (0, 2, 4, 6):
                pygame.draw.line(surf, bcol, pts_lo[i], pts_hi[i], 1)

            if self.last_contact_pt is not None:
                cx, cy = _project_pt(vp, size, self.last_contact_pt)
                pygame.draw.circle(surf, (255, 255, 90), (cx, cy), 10, 2)

        self.vfx.draw(surf, cam)

        # 5. Telemetry HUD panel
        font = pygame.font.Font(None, 24)
        font_sm = pygame.font.Font(None, 20)
        panel = pygame.Surface((460, 198), pygame.SRCALPHA)
        panel.fill((10, 14, 24, 210))
        surf.blit(panel, (14, 14))

        sdef = self.strike
        cur_frame = int(round(self.sm.strike_u * sdef.total_frames)) if self.sm.is_striking else 0
        act_lo_f, act_hi_f = sdef.active_window_frames
        active_now = self.sm.is_striking and (act_lo_f <= cur_frame <= act_hi_f)
        cam_label = CAMERAS[self.cam_key][0]
        dist_in = math.hypot(def_foot[0] - self.atk_pos[0], def_foot[1] - self.atk_pos[1])

        lines = [
            (f"STRIKE [{self.move_idx + 1}/{len(FULL_LIBRARY_ORDER)}]: {sdef.display_name} ({sdef.classification.upper()})", (255, 224, 92)),
            (f"State: {self.sm.state}   Frame: {cur_frame:02d}/{sdef.total_frames:02d} (u={self.sm.strike_u:.2f})   Speed: {SPEEDS[self.speed_idx]:.2f}x", (235, 240, 250)),
            (f"Active Window: [{act_lo_f}..{act_hi_f}]   {'*** ACTIVE HIT ***' if active_now else 'inactive'}", (255, 80, 80) if active_now else (160, 180, 205)),
            (f"Range: {dist_in:.1f} in / max {sdef.effective_range_in:.0f} in   Target: {sdef.target_height}   Outcome: {self.last_outcome}", (140, 235, 160)),
            (f"Builds: {LEGENDS[self.atk_idx].upper()} ({self.atk_rig.height:.0f}in) vs {LEGENDS[self.def_idx].upper()} ({self.def_rig.height:.0f}in)   Opp: {self.opp_mode}", (200, 215, 240)),
            (f"Cam: {cam_label} [1-4]   Bones[B]:{int(self.show_bones)} Axes[A]:{int(self.show_axes)} Boxes[H]:{int(self.show_boxes)} Feet[F]:{int(self.show_feet)}", (175, 195, 225)),
            ("Keys: L/R Move | Space Pause | ,/. Step | -/= Speed | R Repeat | M Opp | W/E Rig", (145, 165, 195)),
        ]
        y = 22
        for idx_l, (txt, col) in enumerate(lines):
            fnt = font if idx_l == 0 else font_sm
            surf.blit(fnt.render(txt, True, col), (24, y))
            y += 26 if idx_l == 0 else 25


def run_headless_capture(moves: list[str], out_dir: Path, overlays: bool, size=(1280, 720)) -> None:
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    import moderngl
    import pygame

    pygame.init()
    out_dir.mkdir(parents=True, exist_ok=True)
    ctx = moderngl.create_standalone_context(require=330)
    rr = WrestlingRenderer(ctx, size=size)
    lab = StrikingLabSession()
    lab.show_bones = overlays
    lab.show_axes = overlays
    lab.show_boxes = overlays
    lab.show_feet = overlays

    for mid in moves:
        lab.move_idx = FULL_LIBRARY_ORDER.index(mid)
        lab.reset()
        sdef = lab.strike
        # Advance to exact contact frame
        dt = 1.0 / 60.0
        for _ in range(sdef.contact_frame):
            lab.step(dt)
        atk_skin, atk_fist = lab._eval_attacker(lab.sm.strike_u)
        def_skin, def_fist = lab._eval_defender()
        def_foot = (lab.def_pos[0] + lab.def_push_x, lab.def_pos[1], lab.def_pos[2])
        items = [
            {"legend": lab.atk_rig.legend, "skin": atk_skin, "foot": tuple(lab.atk_pos), "facing": lab.atk_facing, "fist": atk_fist},
            {"legend": lab.def_rig.legend, "skin": def_skin, "foot": def_foot, "facing": lab.def_facing, "fist": def_fist},
        ]
        _, az, el, hh = CAMERAS["three_quarter"]
        cam = Camera(target=(0.0, 0.0, arena.MAT_H + 37.0), azimuth_deg=az, elevation_deg=el, half_height=hh)
        rr.render(cam, [], live=items, sprites=[
            {"shadow_only": True, "foot": tuple(lab.atk_pos), "floor_z": arena.MAT_H},
            {"shadow_only": True, "foot": def_foot, "floor_z": arena.MAT_H},
        ])
        ov = pygame.Surface(size, pygame.SRCALPHA)
        lab.draw_overlays(ov, cam, atk_skin, def_skin)
        rr.draw_overlay(ov)
        surf = pygame.transform.flip(pygame.image.frombytes(rr.read_pixels(), size, "RGB"), False, True)
        p = out_dir / f"lab_{mid}_contact.png"
        pygame.image.save(surf, str(p))
        print(f"Saved {p.name}  outcome={lab.last_outcome}")


def run_interactive(size=(1280, 720)) -> None:
    import moderngl
    import pygame

    pygame.init()
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE)
    pygame.display.set_mode(size, pygame.OPENGL | pygame.DOUBLEBUF)
    pygame.display.set_caption("FPS:PW 3D — Striking Mechanics & Biomechanical Test Lab")
    ctx = moderngl.create_context()
    rr = WrestlingRenderer(ctx, size=size)
    lab = StrikingLabSession()
    ov = pygame.Surface(size, pygame.SRCALPHA)
    clock = pygame.time.Clock()
    running = True

    while running:
        raw_dt = min(0.05, clock.tick(60) / 1000.0)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT or (ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE):
                running = False
            elif ev.type == pygame.KEYDOWN:
                k = ev.key
                if k == pygame.K_RIGHT:
                    lab.move_idx = (lab.move_idx + 1) % len(FULL_LIBRARY_ORDER)
                    lab.reset()
                elif k == pygame.K_LEFT:
                    lab.move_idx = (lab.move_idx - 1) % len(FULL_LIBRARY_ORDER)
                    lab.reset()
                elif k == pygame.K_SPACE:
                    lab.paused = not lab.paused
                elif k in (pygame.K_PERIOD, pygame.K_RIGHTBRACKET):
                    lab.paused = True
                    lab.step(1.0 / 60.0)
                elif k in (pygame.K_COMMA, pygame.K_LEFTBRACKET):
                    lab.paused = True
                    # Rewind by 1 frame cleanly
                    cur_f = max(0, int(round(lab.sm.strike_u * lab.strike.total_frames)) - 1)
                    lab.trigger_current()
                    for _ in range(cur_f):
                        lab.step(1.0 / 60.0)
                elif k in (pygame.K_MINUS, pygame.K_KP_MINUS):
                    lab.speed_idx = max(0, lab.speed_idx - 1)
                elif k in (pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS):
                    lab.speed_idx = min(len(SPEEDS) - 1, lab.speed_idx + 1)
                elif k == pygame.K_r:
                    if lab.paused:
                        lab.trigger_current()
                    else:
                        lab.auto_repeat = not lab.auto_repeat
                elif k == pygame.K_1:
                    lab.cam_key = "front"
                elif k == pygame.K_2:
                    lab.cam_key = "side"
                elif k == pygame.K_3:
                    lab.cam_key = "rear"
                elif k == pygame.K_4:
                    lab.cam_key = "three_quarter"
                elif k == pygame.K_b:
                    lab.show_bones = not lab.show_bones
                elif k == pygame.K_a:
                    lab.show_axes = not lab.show_axes
                elif k == pygame.K_h:
                    lab.show_boxes = not lab.show_boxes
                elif k == pygame.K_f:
                    lab.show_feet = not lab.show_feet
                elif k == pygame.K_m:
                    lab.opp_mode_idx = (lab.opp_mode_idx + 1) % len(OPP_MODES)
                    lab.reset()
                elif k == pygame.K_w:
                    lab.atk_idx = (lab.atk_idx + 1) % len(LEGENDS)
                    lab.reset()
                elif k == pygame.K_e:
                    lab.def_idx = (lab.def_idx + 1) % len(LEGENDS)
                    lab.reset()
                elif k == pygame.K_s:
                    lab.mirror_x = not lab.mirror_x
                    lab.reset()
                elif k == pygame.K_UP:
                    lab.spacing_in = min(56.0, lab.spacing_in + 2.0)
                    lab.reset()
                elif k == pygame.K_DOWN:
                    lab.spacing_in = max(22.0, lab.spacing_in - 2.0)
                    lab.reset()
                elif k == pygame.K_BACKSPACE:
                    lab.reset()

        if not lab.paused:
            lab.step(raw_dt * SPEEDS[lab.speed_idx])

        atk_skin, atk_fist = lab._eval_attacker(lab.sm.strike_u)
        def_skin, def_fist = lab._eval_defender()
        def_foot = (lab.def_pos[0] + lab.def_push_x, lab.def_pos[1], lab.def_pos[2])
        items = [
            {"legend": lab.atk_rig.legend, "skin": atk_skin, "foot": tuple(lab.atk_pos), "facing": lab.atk_facing, "fist": atk_fist},
            {"legend": lab.def_rig.legend, "skin": def_skin, "foot": def_foot, "facing": lab.def_facing, "fist": def_fist},
        ]
        _, az, el, hh = CAMERAS[lab.cam_key]
        cam = Camera(target=(0.0, 0.0, arena.MAT_H + 37.0), azimuth_deg=az, elevation_deg=el, half_height=hh)
        rr.render(cam, [], target=ctx.screen, live=items, sprites=[
            {"shadow_only": True, "foot": tuple(lab.atk_pos), "floor_z": arena.MAT_H},
            {"shadow_only": True, "foot": def_foot, "floor_z": arena.MAT_H},
        ])
        ov.fill((0, 0, 0, 0))
        lab.draw_overlays(ov, cam, atk_skin, def_skin)
        rr.draw_overlay(ov, target=ctx.screen)
        pygame.display.flip()


def main() -> None:
    ap = argparse.ArgumentParser(description="3D Striking Mechanics Test Environment")
    ap.add_argument("--capture", default="", help="Headless capture: 'foundational', 'all', or comma-separated move_ids")
    ap.add_argument("--out", default=str(ROOT / "screenshots" / "striking_lab"))
    ap.add_argument("--overlays", action="store_true", help="Include skeletal bones, joint axes, hitboxes & foot markers")
    args = ap.parse_args()
    if args.capture:
        if args.capture == "all":
            moves = list(FULL_LIBRARY_ORDER)
        elif args.capture == "foundational":
            moves = list(FOUNDATIONAL_ORDER)
        else:
            moves = [m.strip() for m in args.capture.split(",") if m.strip() in STRIKE_LIBRARY]
        run_headless_capture(moves, Path(args.out), overlays=args.overlays)
    else:
        run_interactive()


if __name__ == "__main__":
    main()
