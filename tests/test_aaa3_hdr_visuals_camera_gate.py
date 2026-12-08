"""AAA-3 Gate: HDR PBR Rendering, Dual-Quaternion LiveRig Skinning, Telephoto Camera, GPU VFX & Living Arena."""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import moderngl
import numpy as np
import pygame


def test_aaa3_hdr_visuals_camera() -> None:
    pygame.init()
    import play3d
    import prototype as PR
    from render3d import arena, sim_bridge as SB, live_rig as LR
    from render3d.camera import CameraDirector
    from render3d.impact_vfx import global_vfx
    from render3d.renderer import WrestlingRenderer, Camera, camera_matrices
    from render3d.ropes import Ropes

    PR.install()

    # 1. Substepped Ropes stability under extreme dt & velocity kick
    ropes = Ropes()
    ropes.kick(0.0, -118.0, 420.0)
    for _ in range(120):
        ropes.update(1.0 / 30.0)  # 30Hz large step -> substepped internally at <= 1/240s
    assert np.all(np.isfinite(ropes.disp)) and np.all(np.isfinite(ropes.vel))
    assert float(np.max(np.abs(ropes.disp))) <= 16.5

    # 2. Telephoto Perspective & Multi-Angle CameraDirector cuts
    sim, sfx = play3d.make_match("hogan", "macho", 31, headless=True, mode="singles")
    director = CameraDirector(aspect=16.0 / 9.0, zoom_preset="CLOSE")
    director.snap(SB.focus_points(sim))
    assert director.set_projection("perspective", 30.0) == "perspective"
    vp_p, _ = camera_matrices(director.cam, 16.0 / 9.0)
    assert np.all(np.isfinite(vp_p))
    # Simulate top-rope state -> camera lifts elevation smoothly
    el0 = director.cam.elevation_deg
    sim.wrestlers[0].state = "top_rope"
    for _ in range(30):
        director.update(1.0 / 60.0, SB.focus_points(sim), sim=sim)
    assert director.cam.elevation_deg > el0 + 0.5, "CameraDirector should lift elevation for top-rope dives"
    sim.wrestlers[0].state = "idle"

    # 3. GPU Dual-Quaternion LiveRig skinning + HDR FBOs + Bloom + Canvas Spring Bounce + GPU VFX + Flashbulbs
    ctx = moderngl.create_standalone_context(require=330)
    r = WrestlingRenderer(ctx, size=(1280, 720))
    assert r.hdr_bloom is True
    assert hasattr(r, "hdr_active")

    # Trigger canvas spring bounce + GPU pyro + wood splinters + strike sparks
    r.trigger_mat_impact(0.0, 0.0, strength=3.2, radius=42.0)
    vfx = global_vfx()
    vfx.clear()
    vfx.spawn_stage_pyro((-180.0, 0.0, arena.MAT_H + 10.0), count=30)
    vfx.spawn_wood_splinters((30.0, -25.0, arena.MAT_H + 6.0))
    vfx.spawn_strike_impact((0.0, 0.0, arena.MAT_H + 54.0), heavy=True)
    rows = vfx.gpu_particle_rows()
    assert len(rows) > 40 and rows.shape[1] == 8

    # Ensure LiveRig DQ skinning flag, helper & exact anatomy scale preservation work
    assert LR.USE_DQ_SKINNING is True
    assert "grip" in LR.HAND_POSES and "roar" in LR.FACIAL_EXPRESSIONS
    rig_h = LR.get_live_rig("hogan")
    S_h = rig_h.skin_mats(rig_h.clip_joints("stance", 0.0, True))
    sc_h, sc_inv_h, _ = LR._rig_anatomy_mats32(rig_h)
    rq_h, dq_h = LR._skin_mats_to_dq32(S_h, sc_inv=sc_inv_h)
    for bname in ("Head", "LeftHand", "RightHand", "LeftFoot", "RightFoot"):
        bi = rig_h.idx[bname]
        pt = np.array([2.0, -3.0, 62.0])
        p_lbs = (S_h[bi] @ np.append(pt, 1.0))[:3]
        ps = (sc_h[bi] @ np.append(pt, 1.0))[:3]
        br, bd = rq_h[bi], dq_h[bi]
        p_dqs = ps + 2.0 * np.cross(br[:3], np.cross(br[:3], ps) + br[3] * ps) + 2.0 * (br[3] * bd[:3] - bd[3] * br[:3] + np.cross(br[:3], bd[:3]))
        assert float(np.linalg.norm(p_lbs - p_dqs)) < 1e-3, f"DQ-S broke anatomy proportion on {bname}"

    # Step sim slightly & render full HDR perspective frame with live rigs + GPU VFX + flashbulbs
    SB.LIVE_LEGENDS = {"hogan", "macho"}
    for _ in range(15):
        sim.step_fixed_tick(sim.clock.tick + 1, (0.5, 0.0, False), (0.0, 0.0, False), sfx)
        sim.clock.tick += 1
        r.update(1.0 / 60.0)
        vfx.update(1.0 / 60.0)
        director.update(1.0 / 60.0, SB.focus_points(sim), sim=sim)

    r.excite = 0.95  # triggers camera flashbulb storm in crowd
    r.house_light = 0.68
    cage, props = SB.scene_props(sim)
    acts, spr = SB.scene(sim, director.cam)
    live_items = SB.take_live()
    assert len(live_items) >= 2
    for it in live_items:
        it["sweat"] = 0.65
    r.render(director.cam, acts, cage=cage, props=props, sprites=spr, live=live_items)
    raw = r.read_pixels(components=3)
    assert len(raw) == 1280 * 720 * 3
    arr = np.frombuffer(raw, dtype=np.uint8)
    assert float(arr.mean()) > 15.0 and float(arr.std()) > 15.0, "Rendered HDR frame must not be blank or flat"

    # Save visual audit screenshot for direct inspection
    out_dir = ROOT / "screenshots" / "ui_audit"   # WRC2: gate output stays out of tracked docs
    out_dir.mkdir(parents=True, exist_ok=True)
    surf = pygame.transform.flip(pygame.image.frombytes(raw, (1280, 720), "RGB"), False, True)
    pygame.image.save(surf, str(out_dir / "aaa3_hdr_perspective.png"))

    # Also verify classic ortho mode still renders cleanly
    director.set_projection("ortho")
    r.render(director.cam, acts, cage=cage, props=props, sprites=spr, live=live_items)
    raw_o = r.read_pixels(components=3)
    assert len(raw_o) == 1280 * 720 * 3

    ctx.release()
    print(f"AAA-3 HDR PBR, DQ SKINNING, TELEPHOTO CAMERA & GPU VFX GATE PASSED! (hdr_f16={r.hdr_active}, vfx={len(rows)})")


if __name__ == "__main__":
    test_aaa3_hdr_visuals_camera()
