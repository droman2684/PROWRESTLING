"""AAA-4 Gate: Broadcast Audio, Full Entrances (Pyro/Belt/Ropes), 3D Instant Replay & Unified HUD."""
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

import pygame


def test_aaa4_broadcast_replay_hud() -> None:
    pygame.init()
    import audio3d
    import crowd3d
    import play3d
    import prototype as PR
    import sim_rating
    from render3d import hud3d
    from render3d.broadcast3d import draw_broadcast_overlay
    from render3d.entrance3d import EntranceDirector
    from render3d.impact_vfx import global_vfx
    from render3d.renderer import Camera
    from render3d.replay3d import InstantReplay3D
    from render3d.ropes import Ropes
    from render3d import rope_contact

    PR.install()

    # 1. 3D Instant Replay ring buffer, auto-trigger on a Superplex banner (not a finisher), 0.35x slow-mo alt camera & overlay
    rep = InstantReplay3D(enabled=True)
    cam = Camera()
    for i in range(30):
        rep.record(cam, [], [{"legend": "hogan"}], [], False)
    assert len(rep.buf) == 30
    sim, sfx = play3d.make_match("hogan", "macho", 41, headless=True, mode="singles")
    sim.match.flash_banner("HULK HOGAN — ATOMIC LEG DROP FINISHER!!", 1.5)
    assert rep.maybe_trigger_from_sim(sim, 1.0 / 60.0) is False      # WRC39.1: no slow-motion replay of a finisher
    sim.match.flash_banner("SUPERPLEX!!", 1.5)
    assert rep.maybe_trigger_from_sim(sim, 1.0 / 60.0) is True
    assert rep.active is True
    step_out = rep.step(1.0 / 60.0)
    assert step_out is not None
    alt_cam, fr = step_out
    assert alt_cam.projection == "perspective" and alt_cam.azimuth_deg > cam.azimuth_deg + 45.0
    ov = pygame.Surface((1280, 720), pygame.SRCALPHA)
    draw_broadcast_overlay(ov, sim, 1.0, replay=rep)
    rep.skip()
    assert rep.active is False

    # 2. Full EntranceDirector: Stage Pyro, physical rope parting, Champion Belt prop
    vfx = global_vfx()
    vfx.clear()
    ropes = Ropes()
    ent = EntranceDirector(sim, is_title_match=True, champ_id="hogan")
    for _ in range(45):                       # he comes through the curtain at 1.2 s (WRC34)
        ent.update(1.0 / 30.0, sfx=sfx, ropes=ropes)
    assert len(vfx.particles) > 0, "Entrance stage reveal should spawn pyro particles"
    # Advance to rope-parting window on Challenger (slot 0), then check Champion's belt prop (slot 1, Champion enters last!)
    while not ent.done and ent.active_idx == 0 and ent.t < ent.piece_time("ropes") + 0.8:
        ent.update(1.0 / 30.0, sfx=sfx, ropes=ropes)
        rope_contact.collide(ropes, ent.build_live_items(ropes=ropes))      # WRC45: as the renderer does
    assert ropes.energy() > 0.1, "Entrance approach should physically part ring ropes"
    ent.skip_current(sfx)
    ent.update(1.0 / 30.0, sfx=sfx, ropes=ropes)
    belts = ent.belt_props()
    assert len(belts) == 1 and belts[0][0] == "belt", "Reigning champion should carry belt prop during entrance"

    # 3. Camera-aligned stereo panning + persistent broadcast prefs + UI SFX
    p_right = audio3d.screen_pan_for(80.0, 0.0, Camera(azimuth_deg=-90.0))
    p_left = audio3d.screen_pan_for(-80.0, 0.0, Camera(azimuth_deg=-90.0))
    assert p_right > 0.2 and p_left < -0.2
    prefs = audio3d.load_broadcast_prefs()
    assert "commentary" in prefs and "replay" in prefs

    # 4. Calibrated 3D Match Rating (4-min classic with build, variety & near-falls earns >= 4.0 stars!)
    log = [
        {"kind": "move", "t": 10.0, "tier": "weak", "result": "landed", "move": "HIP TOSS"},
        {"kind": "move", "t": 35.0, "tier": "weak", "result": "landed", "move": "ARM DRAG"},
        {"kind": "move", "t": 70.0, "tier": "medium", "result": "landed", "move": "BODY SLAM"},
        {"kind": "move", "t": 105.0, "tier": "medium", "result": "landed", "move": "VERTICAL SUPLEX"},
        {"kind": "move", "t": 135.0, "tier": "medium", "result": "reversed", "move": "DDT"},
        {"kind": "move", "t": 165.0, "tier": "strong", "result": "landed", "move": "POWERBOMB"},
        {"kind": "move", "t": 195.0, "tier": "strong", "result": "landed", "move": "PILEDRIVER"},
        {"kind": "kickout", "t": 205.0, "count": 2, "sub": False},
        {"kind": "move", "t": 225.0, "tier": "finisher", "result": "landed", "move": "ATOMIC LEG DROP"},
        {"kind": "kickout", "t": 235.0, "count": 2, "sub": False},
        {"kind": "sample", "t": 40.0, "dmg": (25.0, 10.0)},
        {"kind": "sample", "t": 100.0, "dmg": (35.0, 52.0)},
        {"kind": "sample", "t": 170.0, "dmg": (74.0, 58.0)},
        {"kind": "sample", "t": 220.0, "dmg": (74.0, 92.0)},
    ]
    rt = sim_rating.rate(log, duration_s=240.0)
    assert rt.components["pace"] == 1.0, f"4-min 3D bout should earn 1.0 pace, got {rt.components['pace']}"
    assert rt.stars >= 4.0, f"Expected >= 4.0 stars for great 4-min classic, got {rt.stars}"

    # 5. Unified HUD with mugshots, trailing damage ghost, and 5-bar Star Rating breakdown on draw_result
    sim.wrestlers[0].damage = 45.0
    ov2 = pygame.Surface((1280, 720), pygame.SRCALPHA)
    draw_broadcast_overlay(ov2, sim, 1.0, commentary_enabled=True)
    sim.match.finalize_victory(sim.wrestlers[0], sim.wrestlers[1], "PINFALL!", sim.wrestlers, sfx)
    sim.match.sim_rating = rt
    assert hud3d.draw_result(ov2, sim, 2.0) is True

    print(f"AAA-4 BROADCAST AUDIO, ENTRANCES, INSTANT REPLAY & HUD GATE PASSED! (4-min classic={rt.stars:.2f}*)")


if __name__ == "__main__":
    test_aaa4_broadcast_replay_hud()
