"""Interactive 3D Grappling Lab — Visual Inspection & Debug Environment for Paired Grapples.

Companion tool to `src/striking_lab.py` covering all 12 paired grapple throws, 4 live 3D
submission holds, and the upgraded collar-and-elbow lock-up (17 paired animations total).

Controls:
    Left / Right      : Previous / Next grapple or submission (17 total)
    Space             : Pause / Resume playback
    , / .             : Step 1 frame backward / forward (pauses automatically)
    - / =             : Playback speed (0.10x, 0.25x, 0.50x, 1.00x, 1.50x)
    R                 : Replay / toggle auto-repeat
    1 / 2 / 3 / 4     : Camera presets (Front, Side, Rear, 3/4 Broadcast)
    B                 : Toggle dual skeletal bone hierarchy overlay
    G                 : Toggle hand-to-victim surface-socket grip lines & distance telemetry
    F                 : Toggle mat-contact & root markers
    W / E             : Cycle Attacker / Victim 3D wrestler build (test height mismatches!)
    Backspace         : Reset current grapple
    Esc               : Quit

Headless capture:
    .venv\\Scripts\\python src\\grappling_lab.py --capture all --overlays
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import moderngl
import numpy as np

from render3d import arena, footwork as FW
from render3d.grapple_library import (
    GRAPPLE_LIBRARY,
    GRAPPLE_ORDER,
    SUBMISSION_ORDER,
    evaluate_grapple_pair,
    evaluate_lockup_pair,
    evaluate_submission_pair,
    get_grapple,
)
from render3d.impact_vfx import ImpactVFXManager
from render3d.live_rig import LiveRig
from render3d.renderer import Camera, WrestlingRenderer, camera_matrices

LEGENDS = ("hogan", "bret", "owen", "warrior", "perfect", "dibiase", "hbk", "macho")
SPEEDS = (0.10, 0.25, 0.50, 1.00, 1.50)
CAMERAS = {
    "front": ("Front", -20.0, 18.0, 56.0),
    "side": ("Side", -90.0, 12.0, 56.0),
    "rear": ("Rear", 110.0, 20.0, 56.0),
    "three_quarter": ("3/4 Broadcast", -56.0, 22.0, 58.0),
}

ALL_MODES = [("throw", gid) for gid in GRAPPLE_ORDER] + [("sub", sid) for sid in SUBMISSION_ORDER] + [("lockup", "lockup")]


def _model_mat(foot, facing: float) -> np.ndarray:
    a = facing - math.pi / 2.0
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


def _bone_w(rig: LiveRig, skin: np.ndarray, M: np.ndarray, idx: int) -> np.ndarray:
    p_rest = (rig.A @ rig.rest[idx])[:3, 3]
    return (M @ skin[idx] @ np.append(p_rest, 1.0))[:3]


class GrapplingLabSession:
    def __init__(self, start_id: str = "body_slam", atk_legend: str = "hogan", vic_legend: str = "bret"):
        self.mode_idx = next((i for i, (_, m) in enumerate(ALL_MODES) if m == start_id), 0)
        self.atk_idx = LEGENDS.index(atk_legend) if atk_legend in LEGENDS else 0
        self.vic_idx = LEGENDS.index(vic_legend) if vic_legend in LEGENDS else 1
        self.speed_idx = SPEEDS.index(1.00)
        self.cam_key = "three_quarter"
        self.paused = False
        self.auto_repeat = True
        self.show_bones = True
        self.show_grips = True
        self.show_feet = True
        self.rigs: dict[str, LiveRig] = {}
        self.vfx = ImpactVFXManager()
        self.reset()

    def rig(self, legend: str) -> LiveRig:
        r = self.rigs.get(legend)
        if r is None:
            r = self.rigs[legend] = LiveRig(legend)
        return r

    @property
    def atk_rig(self) -> LiveRig:
        return self.rig(LEGENDS[self.atk_idx])

    @property
    def vic_rig(self) -> LiveRig:
        return self.rig(LEGENDS[self.vic_idx])

    @property
    def kind_and_id(self) -> tuple[str, str]:
        return ALL_MODES[self.mode_idx]

    def reset(self) -> None:
        self.elapsed = 0.0
        self.pause_between = 0.0
        self.impact_fired = False
        self.vfx.clear()

    def step(self, dt: float) -> None:
        dt = max(0.0, float(dt))
        self.vfx.update(dt)
        kind, mid = self.kind_and_id
        if kind == "throw":
            gdef = get_grapple(mid)
            self.elapsed += dt
            p = (self.elapsed / max(0.2, gdef.duration_s)) * gdef.end_p
            if p >= 1.0 and not self.impact_fired:
                self.impact_fired = True
                res = self.evaluate()
                vf = res["vic_foot"]
                self.vfx.spawn_slam_dust((vf[0], vf[1], float(arena.MAT_H)), heavy=gdef.heavy)
            if p >= gdef.end_p:
                if self.auto_repeat:
                    self.pause_between += dt
                    if self.pause_between >= 0.45:
                        self.reset()
        else:
            self.elapsed += dt

    def current_p(self) -> float:
        kind, mid = self.kind_and_id
        if kind != "throw":
            return (self.elapsed % 2.5) / 2.5
        gdef = get_grapple(mid)
        return min(gdef.end_p, (self.elapsed / max(0.2, gdef.duration_s)) * gdef.end_p)

    def evaluate(self) -> dict:
        F = float(arena.MAT_H)
        kind, mid = self.kind_and_id
        if kind == "throw":
            gdef = get_grapple(mid)
            return evaluate_grapple_pair(
                gdef, self.current_p(), self.atk_rig, self.vic_rig,
                (-10.0, 0.0, 0.0, 0.0), F, t_clock=self.elapsed,
            )
        if kind == "sub":
            return evaluate_submission_pair(
                mid, self.atk_rig, self.vic_rig, (0.0, 0.0), 0.0, F, self.elapsed, hold_elapsed=self.elapsed,
            )
        push = 0.6 * math.sin(self.elapsed * 2.2)
        lk = evaluate_lockup_pair(self.atk_rig, self.vic_rig, (0.0, 0.0), 0.0, F, self.elapsed, push=push)
        return {
            "atk_foot": lk["p1"]["foot"], "atk_facing": lk["p1"]["facing"], "atk_skin": lk["p1"]["skin"],
            "atk_hands": lk["p1"]["hands"],
            "vic_foot": lk["p2"]["foot"], "vic_facing": lk["p2"]["facing"], "vic_skin": lk["p2"]["skin"],
            "grip_name": "collar", "grip_w": 1.0,
        }

    def camera(self) -> Camera:
        _, az, el, hh = CAMERAS[self.cam_key]
        return Camera(target=(0.0, 0.0, float(arena.MAT_H) + 38.0), azimuth_deg=az, elevation_deg=el, half_height=hh)

    def draw_overlays(self, surf, cam: Camera, res: dict) -> None:
        import pygame
        size = surf.get_size()
        vp, _ = camera_matrices(cam, size[0] / max(1, size[1]))
        M_a = _model_mat(res["atk_foot"], res["atk_facing"])
        M_v = _model_mat(res["vic_foot"], res["vic_facing"])

        if self.show_bones:
            for rig, skin, M, col in ((self.atk_rig, res["atk_skin"], M_a, (70, 235, 255)),
                                      (self.vic_rig, res["vic_skin"], M_v, (255, 165, 95))):
                for b in range(len(rig.names)):
                    p = int(rig.parents[b])
                    if p < 0:
                        continue
                    p0 = _project_pt(vp, size, _bone_w(rig, skin, M, p))
                    p1 = _project_pt(vp, size, _bone_w(rig, skin, M, b))
                    pygame.draw.line(surf, col, p0, p1, 2)
                    pygame.draw.circle(surf, (255, 255, 255), p1, 2)

        if self.show_grips and res.get("atk_hands"):
            R_a = FW._rot(res["atk_facing"])
            af = np.asarray(res["atk_foot"], dtype=np.float64)
            for side, bn in (("L", "LeftHand"), ("R", "RightHand")):
                tgt = res["atk_hands"].get(side)
                if tgt is None:
                    continue
                tgt_pt = tgt[0] if isinstance(tgt, tuple) else tgt
                tgt_w = R_a @ np.asarray(tgt_pt, dtype=np.float64) + af
                hand_w = _bone_w(self.atk_rig, res["atk_skin"], M_a, self.atk_rig.idx[bn])
                p0 = _project_pt(vp, size, hand_w)
                p1 = _project_pt(vp, size, tgt_w)
                pygame.draw.line(surf, (80, 255, 140), p0, p1, 2)
                pygame.draw.circle(surf, (255, 240, 80), p1, 5, 2)

        if self.show_feet:
            for foot, col in ((res["atk_foot"], (255, 224, 80)), (res["vic_foot"], (255, 120, 210))):
                cx, cy = _project_pt(vp, size, (foot[0], foot[1], float(arena.MAT_H)))
                pygame.draw.line(surf, col, (cx - 6, cy), (cx + 6, cy), 2)
                pygame.draw.line(surf, col, (cx, cy - 6), (cx, cy + 6), 2)

        self.vfx.draw(surf, cam)

        # Telemetry HUD
        font = pygame.font.Font(None, 24)
        font_sm = pygame.font.Font(None, 20)
        panel = pygame.Surface((470, 174), pygame.SRCALPHA)
        panel.fill((10, 14, 24, 210))
        surf.blit(panel, (14, 14))

        kind, mid = self.kind_and_id
        title = get_grapple(mid).display_name if kind == "throw" else mid.replace("_", " ").title()
        tier = get_grapple(mid).tier.upper() if kind == "throw" else kind.upper()
        p = self.current_p()
        grip_s = f"{res.get('grip_name') or 'none'} (w={res.get('grip_w', 0.0):.2f})"
        cam_label = CAMERAS[self.cam_key][0]
        lines = [
            (f"GRAPPLE [{self.mode_idx + 1}/{len(ALL_MODES)}]: {title} ({tier})", (255, 224, 92)),
            (f"Progress p={p:.2f}   Speed: {SPEEDS[self.speed_idx]:.2f}x   {'IMPACT!' if abs(p - 1.0) < 0.04 else ''}", (255, 96, 96) if abs(p - 1.0) < 0.04 else (235, 240, 250)),
            (f"Surface-Socket Grip IK: {grip_s}", (135, 240, 165)),
            (f"Builds: {LEGENDS[self.atk_idx].upper()} ({self.atk_rig.height:.0f}in) vs {LEGENDS[self.vic_idx].upper()} ({self.vic_rig.height:.0f}in)", (200, 215, 240)),
            (f"Cam: {cam_label} [1-4]   Bones[B]:{int(self.show_bones)} Grips[G]:{int(self.show_grips)} Feet[F]:{int(self.show_feet)}", (175, 195, 225)),
            ("Keys: L/R Move | Space Pause | ,/. Step | -/= Speed | R Repeat | W/E Rig", (145, 165, 195)),
        ]
        y = 22
        for i, (txt, col) in enumerate(lines):
            surf.blit((font if i == 0 else font_sm).render(txt, True, col), (24, y))
            y += 26 if i == 0 else 24


def run_headless_capture(out_dir: Path, overlays: bool = True, size=(1280, 720)) -> None:
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    import pygame
    pygame.init()
    ctx = moderngl.create_standalone_context(require=330)
    rr = WrestlingRenderer(ctx, size=size)
    out_dir.mkdir(parents=True, exist_ok=True)
    F = float(arena.MAT_H)

    for idx, (kind, mid) in enumerate(ALL_MODES):
        if kind != "throw" and mid not in ("sharpshooter", "boston_crab", "lockup"):
            continue
        lab = GrapplingLabSession(start_id=mid)
        lab.show_bones = overlays
        lab.show_grips = overlays
        lab.show_feet = overlays
        if kind == "throw":
            gdef = get_grapple(mid)
            # Capture apex (p=0.58) and impact (p=1.00)
            for tag, p_tgt in (("apex", 0.58), ("impact", 1.00)):
                lab.reset()
                lab.elapsed = (p_tgt / gdef.end_p) * gdef.duration_s
                if tag == "impact":
                    res0 = lab.evaluate()
                    lab.vfx.spawn_slam_dust((res0["vic_foot"][0], res0["vic_foot"][1], F), heavy=gdef.heavy)
                    lab.vfx.update(0.03)
                res = lab.evaluate()
                cam = lab.camera()
                items = [
                    {"legend": LEGENDS[lab.atk_idx], "skin": res["atk_skin"], "foot": res["atk_foot"], "facing": res["atk_facing"], "fist": (0.0, 0.0)},
                    {"legend": LEGENDS[lab.vic_idx], "skin": res["vic_skin"], "foot": res["vic_foot"], "facing": res["vic_facing"], "fist": (0.0, 0.0)},
                ]
                rr.render(cam, [], live=items, sprites=[
                    {"shadow_only": True, "foot": (res["atk_foot"][0], res["atk_foot"][1], F), "floor_z": F},
                    {"shadow_only": True, "foot": (res["vic_foot"][0], res["vic_foot"][1], F), "floor_z": F},
                ])
                surf = pygame.transform.flip(pygame.image.frombytes(rr.read_pixels(), size, "RGB"), False, True)
                if overlays:
                    lab.draw_overlays(surf, cam, res)
                p_out = out_dir / f"glab_{mid}_{tag}.png"
                pygame.image.save(surf, str(p_out))
                print(f"Saved {p_out.name}")
        else:
            lab.elapsed = 0.8
            res = lab.evaluate()
            cam = lab.camera()
            items = [
                {"legend": LEGENDS[lab.atk_idx], "skin": res["atk_skin"], "foot": res["atk_foot"], "facing": res["atk_facing"], "fist": (0.0, 0.0)},
                {"legend": LEGENDS[lab.vic_idx], "skin": res["vic_skin"], "foot": res["vic_foot"], "facing": res["vic_facing"], "fist": (0.0, 0.0)},
            ]
            rr.render(cam, [], live=items, sprites=[
                {"shadow_only": True, "foot": (res["atk_foot"][0], res["atk_foot"][1], F), "floor_z": F},
                {"shadow_only": True, "foot": (res["vic_foot"][0], res["vic_foot"][1], F), "floor_z": F},
            ])
            surf = pygame.transform.flip(pygame.image.frombytes(rr.read_pixels(), size, "RGB"), False, True)
            if overlays:
                lab.draw_overlays(surf, cam, res)
            p_out = out_dir / f"glab_{mid}.png"
            pygame.image.save(surf, str(p_out))
            print(f"Saved {p_out.name}")


def run_interactive() -> None:
    import pygame
    pygame.init()
    size = (1280, 720)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE)
    pygame.display.set_mode(size, pygame.OPENGL | pygame.DOUBLEBUF)
    pygame.display.set_caption("Front Page Sports: Pro Wrestling — 3D Grappling Lab")
    ctx = moderngl.create_context()
    rr = WrestlingRenderer(ctx, size=size)
    lab = GrapplingLabSession()
    clock = pygame.time.Clock()
    F = float(arena.MAT_H)
    running = True

    while running:
        raw_dt = min(0.05, clock.tick(60) / 1000.0)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT or (ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE):
                running = False
            elif ev.type == pygame.KEYDOWN:
                k = ev.key
                if k == pygame.K_RIGHT:
                    lab.mode_idx = (lab.mode_idx + 1) % len(ALL_MODES)
                    lab.reset()
                elif k == pygame.K_LEFT:
                    lab.mode_idx = (lab.mode_idx - 1) % len(ALL_MODES)
                    lab.reset()
                elif k == pygame.K_SPACE:
                    lab.paused = not lab.paused
                elif k in (pygame.K_PERIOD, pygame.K_RIGHTBRACKET):
                    lab.paused = True
                    lab.step(1.0 / 60.0)
                elif k in (pygame.K_COMMA, pygame.K_LEFTBRACKET):
                    lab.paused = True
                    lab.elapsed = max(0.0, lab.elapsed - 1.0 / 60.0)
                elif k in (pygame.K_MINUS, pygame.K_KP_MINUS):
                    lab.speed_idx = max(0, lab.speed_idx - 1)
                elif k in (pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS):
                    lab.speed_idx = min(len(SPEEDS) - 1, lab.speed_idx + 1)
                elif k == pygame.K_r:
                    if lab.paused:
                        lab.reset()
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
                elif k == pygame.K_g:
                    lab.show_grips = not lab.show_grips
                elif k == pygame.K_f:
                    lab.show_feet = not lab.show_feet
                elif k == pygame.K_w:
                    lab.atk_idx = (lab.atk_idx + 1) % len(LEGENDS)
                    lab.reset()
                elif k == pygame.K_e:
                    lab.vic_idx = (lab.vic_idx + 1) % len(LEGENDS)
                    lab.reset()
                elif k == pygame.K_BACKSPACE:
                    lab.reset()

        if not lab.paused:
            lab.step(raw_dt * SPEEDS[lab.speed_idx])

        res = lab.evaluate()
        cam = lab.camera()
        items = [
            {"legend": LEGENDS[lab.atk_idx], "skin": res["atk_skin"], "foot": res["atk_foot"], "facing": res["atk_facing"], "fist": (0.0, 0.0)},
            {"legend": LEGENDS[lab.vic_idx], "skin": res["vic_skin"], "foot": res["vic_foot"], "facing": res["vic_facing"], "fist": (0.0, 0.0)},
        ]
        rr.render(cam, [], live=items, sprites=[
            {"shadow_only": True, "foot": (res["atk_foot"][0], res["atk_foot"][1], F), "floor_z": F},
            {"shadow_only": True, "foot": (res["vic_foot"][0], res["vic_foot"][1], F), "floor_z": F},
        ])
        ov = pygame.Surface(size, pygame.SRCALPHA)
        lab.draw_overlays(ov, cam, res)
        rr.present(overlay=ov)
        pygame.display.flip()

    pygame.quit()


def main() -> None:
    if "--capture" in sys.argv:
        out_dir = ROOT / "screenshots" / "grappling_lab"
        run_headless_capture(out_dir, overlays=("--overlays" in sys.argv))
    else:
        run_interactive()


if __name__ == "__main__":
    main()
