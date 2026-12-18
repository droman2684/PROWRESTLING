"""3D visual regression: render fixed, deterministic scenes and compare with stored references.

    python tools/visual_regression.py            # compare (exit 1 on a regression)
    python tools/visual_regression.py --update   # accept the current renders as the references

Scenes are built from poses / choreography directly (no live simulation), so they are fully
deterministic: the ten legends' lineup, strikes at contact, finisher key frames, a submission hold,
a pin with the referee counting and the broadcast view of the ring. WRC8.4 adds the broadcast view
in each of the six ring themes (arena_*) and one frame of every match type (match_*): a seeded CPU
match stepped headless to tick MATCH_TICK under the game's camera director, live rigs, crowd, cage
and props included (the simulation is deterministic for a seed). A scene regresses when its mean
absolute pixel difference exceeds TOLERANCE (GPU / driver differences stay far below it).
References live in tests/visual_refs/.
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.pop("FPSPW_FULL_ROSTER", None)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
REFS = ROOT / "tests" / "visual_refs"
OUT = ROOT / "screenshots" / "3d" / "regression"
TOLERANCE = 3.0          # mean |diff| per channel (0..255)
SIZE = (480, 360)
MATCH_TICK = 300


def _scenes(r):
    from render3d import choreo, move_poses as MP, poses as P
    from render3d import ring_spec as RS
    from render3d.appearance import look_for_entry
    from render3d.renderer import Actor, Camera
    from render3d.sim_bridge import REF_LOOK
    from roster import ROSTER, ROSTER_BY_ID
    L = lambda rid: look_for_entry(ROSTER_BY_ID[rid], overrides={})  # noqa: E731
    out = {}

    def shot(name, actors, cam, world=True):
        r.render(cam, actors, draw_world=world, clear=None if world else (0.55, 0.6, 0.65, 1.0))
        out[name] = r.read_pixels()

    acts = [Actor(L(e["id"]), P.wrestling_stance(0.5, i), (i - 4.5) * 24.0, 0.0, 0.0, math.radians(-62))
            for i, e in enumerate(ROSTER)]
    shot("lineup", acts, Camera(target=(0.0, 0.0, RS.MAT_H + 36.0), half_height=60.0, elevation_deg=22.0))
    for nm in ("chop", "big_boot", "superkick", "haymaker"):
        shot(f"strike_{nm}", [Actor(L("hogan"), getattr(P, nm)(0.30), 0, 0, 0, math.radians(90))],
             Camera(target=(0.0, 0.0, RS.MAT_H + 38.0), half_height=46.0, elevation_deg=12.0, azimuth_deg=0.0),
             world=False)
    for mv, p in (("BODY SLAM", 0.6), ("VERTICAL SUPLEX", 0.6), ("ATOMIC LEG DROP", 0.82), ("STONE COLD STUNNER", 1.0),
                  ("ROCK BOTTOM", 0.7), ("GORILLA PRESS", 0.6)):
        a, v = choreo.actors(mv, p, (0, 0, 0, math.pi / 2), (0, 26, 0, -math.pi / 2), L("warrior"), L("rock"))
        shot("move_" + mv.lower().replace(" ", "_"), [a, v],
             Camera(target=(0.0, 12.0, RS.MAT_H + 34.0), half_height=56.0, elevation_deg=24.0, azimuth_deg=-62.0))
    vj, aj, pts, off = MP.hold_poses("SHARPSHOOTER", 1.0)
    vw_sh = MP.world_joints(vj, 0, 0, 0, 0.0)
    aj_g = MP.apply_grip(aj, (-12, 0, 0, 0.0, 1.0), vw_sh, "waist")
    # Clamp both hands directly onto victim's crossed ankles in world space
    for side, jkey in (("L", "anL"), ("R", "anR")):
        if jkey in vw_sh:
            tgt = MP.to_figure(vw_sh[jkey], -12, 0, 0, 0.0, 1.0)
            sh = aj_g["sh" + side]
            sgn = -1.0 if side == "L" else 1.0
            aj_g["ha" + side] = tgt
            aj_g["el" + side] = ((sh[0] + tgt[0]) * 0.5 + sgn * 3.5, (sh[1] + tgt[1]) * 0.5 - 1.5, (sh[2] + tgt[2]) * 0.5 - 3.0)
    shot("hold_sharpshooter", [Actor(L("rock"), vj, 0, 0, 0, 0.0), Actor(L("bret"), aj_g, -12, 0, 0, 0.0)],
         Camera(target=(-6.0, 0.0, RS.MAT_H + 20.0), half_height=40.0, elevation_deg=30.0))
    vj, aj, _ = MP.cover_poses()
    # WRC18.3: Lateral press across chest (perpendicular to supine victim) with hands hooked on chest & near leg
    vw_pin = MP.world_joints(vj, 0, 0, 0, 0.0)
    aj_pin = MP.apply_grip(aj, (4, -18, 0, math.pi / 2.0, 1.0), vw_pin, "cradle")
    shot("pin_count", [Actor(L("austin"), vj, 0, 0, 0, 0.0), Actor(L("rock"), aj_pin, 4, -18, 0, math.pi / 2.0),
                       Actor(REF_LOOK, P.ref_count(0.05), 22, 20, 0, math.radians(-120))],
         Camera(target=(6.0, 4.0, RS.MAT_H + 20.0), half_height=46.0, elevation_deg=30.0))
    shot("broadcast", [Actor(L("hogan"), P.wrestling_stance(0.2, 1), -30, 0, 0, 0.0),
                       Actor(L("macho"), P.wrestling_stance(0.2, 2), 30, 0, 0, math.pi)],
         Camera(half_height=120.0))
    # WRC8.4: every arena (ring theme)
    from render3d.ring_themes import RING_THEMES
    for th in RING_THEMES:
        r.set_ring_theme(th["id"])
        shot(f"arena_{th['id']}", [Actor(L("hogan"), P.wrestling_stance(0.2, 1), -30, 0, 0, 0.0),
                                   Actor(L("macho"), P.wrestling_stance(0.2, 2), 30, 0, 0, math.pi)],
             Camera(half_height=150.0))
    r.set_ring_theme("wwf")
    return out


def _match_scenes(r) -> dict:
    """WRC8.4: one frame of every match type, as the game draws it."""
    sys.path.insert(0, str(ROOT / "tools"))
    import match_harness
    import play3d
    from render3d.camera import CameraDirector
    from render3d import sim_bridge as SB
    match_harness.setup()
    out = {}
    import random
    import numpy as np
    # the game's default feel, whatever FPSPW_FEEL or game_settings.json says (make_match applies it)
    prev_feel = os.environ.get("FPSPW_FEEL")
    os.environ["FPSPW_FEEL"] = "CLASSIC"
    try:
        return _match_frames(r, match_harness, play3d, CameraDirector, SB, random, np)
    finally:
        if prev_feel is None:
            os.environ.pop("FPSPW_FEEL", None)
        else:
            os.environ["FPSPW_FEEL"] = prev_feel


def _match_frames(r, match_harness, play3d, CameraDirector, SB, random, np) -> dict:
    out = {}
    for mode in match_harness.EXHIBITION_MODES + match_harness.MULTI_MAN_MODES:
        r.reset_world()
        random.seed(11)                 # some sim and effects code draws from the global generators
        np.random.seed(11)
        sim, sfx = play3d.make_match("hogan", "undertaker", 11, headless=True, mode=mode, cpu_only=True)
        for w in sim.wrestlers:
            w.control = "CPU"
        director = CameraDirector(aspect=SIZE[0] / SIZE[1])
        director.snap(SB.focus_points(sim))
        cam = director.cam
        for _ in range(MATCH_TICK):
            sim.step_fixed_tick(sim.clock.tick + 1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
            sim.clock.tick += 1
            SB.feed_ropes(r.ropes, sim)
            r.update(play3d.DT)
            cam = director.update(play3d.DT, SB.focus_points(sim))
        cage, props = SB.scene_props(sim)
        acts, spr = SB.scene(sim, cam)
        r.excite, r.pop = 0.4, (0.0, 0.0, 0.0)
        r.render(SB.kicked_camera(cam), acts, cage=cage, props=props, sprites=spr, live=SB.take_live())
        out[f"match_{mode}"] = r.read_pixels()
    return out


def run(update: bool = False) -> dict:
    import moderngl
    import numpy as np
    import pygame
    pygame.init()
    from render3d.renderer import WrestlingRenderer
    ctx = moderngl.create_standalone_context(require=330)
    r = WrestlingRenderer(ctx, size=SIZE)
    shots = _scenes(r)
    if "--no-matches" not in sys.argv:
        shots.update(_match_scenes(r))
    REFS.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    results = {}
    for name, data in shots.items():
        img = pygame.transform.flip(pygame.image.frombytes(data, SIZE, "RGB"), False, True)
        pygame.image.save(img, str(OUT / f"{name}.png"))
        ref = REFS / f"{name}.png"
        if update or not ref.exists():
            pygame.image.save(img, str(ref))
            results[name] = 0.0
            continue
        a = pygame.surfarray.array3d(img).astype(np.int32)
        b = pygame.surfarray.array3d(pygame.image.load(str(ref))).astype(np.int32)
        results[name] = float(np.abs(a - b).mean()) if a.shape == b.shape else 255.0
    return results


def main(argv) -> int:
    res = run(update="--update" in argv)
    bad = {k: v for k, v in res.items() if v > TOLERANCE}
    for k, v in sorted(res.items()):
        print(f"  {'FAIL' if v > TOLERANCE else 'ok  '} {k:28s} {v:6.2f}")
    print(f"{len(res)} scenes, {len(bad)} regressed (tolerance {TOLERANCE})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
