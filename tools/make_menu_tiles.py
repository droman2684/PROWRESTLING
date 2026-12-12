"""Menu tile art rendered with the game's own engine (after 2.0): 640x360 PNGs in assets/ui3d.

  chamber   an Elimination Chamber match, low perspective camera, graded like the photo tiles
  roster    the wrestlers' full-length cut-outs (build/live/cache/hero_*.png) lined up on a lit stage

Usage:
    python tools/make_menu_tiles.py                       # both tiles
    python tools/make_menu_tiles.py --only chamber --probe C:/tmp/probe   # camera probe sheet
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT / "tools"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

OUT_DIR = ROOT / "assets" / "ui3d"
TILE = (640, 360)
RENDER = (1280, 720)            # rendered at 2x, scaled down (smooth edges)

CHAMBER_TICK = 5400            # about 90 s in: most of the pods have opened
CHAMBER_CAM = (-36.0, 7.0, 32.0, 56.0, 0.74)   # azimuth, elevation, fov, target height over the mat, zoom
CHAMBER_CAST = ("hogan", "undertaker", "vader", "macho", "warrior", "bret")
ROSTER_LINEUP = ("bret", "macho", "hogan", "undertaker", "warrior", "hbk", "vader")


def _radial_vignette(size, strength=0.85):
    """An elliptical dark-edge mask (SRCALPHA)."""
    import pygame
    w, h = size
    m = pygame.Surface(size, pygame.SRCALPHA)
    n = 40
    for i in range(n, 0, -1):
        k = i / n                                    # 1 at the edge, 0 at the centre
        a = int(255 * strength * max(0.0, k - 0.45) / 0.55) if k > 0.45 else 0
        rw, rh = int(w * 1.45 * k), int(h * 1.45 * k)
        s = pygame.Surface(size, pygame.SRCALPHA)
        s.fill((0, 0, 0, a))
        pygame.draw.ellipse(s, (0, 0, 0, 0), (w // 2 - rw // 2, h // 2 - rh // 2, rw, rh))
        m.blit(s, (0, 0), special_flags=pygame.BLEND_RGBA_MAX)
    return m


def _finish(surf):
    """Scale the 2x render to the tile, add the vignette."""
    import pygame
    t = pygame.transform.smoothscale(surf, TILE)
    t.blit(_radial_vignette(TILE, 0.8), (0, 0))
    return t


def render_chamber(probe: str | None = None, ticks: int = 1500, cam_spec=None):
    import moderngl
    import pygame
    import match_harness
    match_harness.setup()
    import play3d
    from render3d import sim_bridge as SB
    from render3d.renderer import Camera, WrestlingRenderer

    pygame.init()
    a, b, *extra = CHAMBER_CAST
    sim, sfx = play3d.make_match(a, b, 11, headless=True, mode="chamber", cpu_only=True, extra_ids=list(extra))
    for w in sim.wrestlers:
        if w.control == "P1":
            w.control = "CPU"
    ctx = moderngl.create_standalone_context(require=330)
    r = WrestlingRenderer(ctx, size=RENDER)
    r.set_ring_theme("wwf")
    from render3d.camera import CameraDirector
    director = CameraDirector(aspect=RENDER[0] / RENDER[1])
    director.snap(SB.focus_points(sim))
    shots = {}
    cams = cam_spec or [CHAMBER_CAM]
    want = {ticks}
    for f in range(max(want) + 1):
        sim.step_fixed_tick(sim.clock.tick + 1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        sim.clock.tick += 1
        SB.feed_ropes(r.ropes, sim)
        r.update(play3d.DT)
        bcam = director.update(play3d.DT, SB.focus_points(sim))
        if f not in want:
            SB.scene(sim, bcam)
            SB.take_live()
            continue
        cage, props = SB.scene_props(sim)
        for ci, (az, el, fov, zt, zoom) in enumerate(cams):
            acts, spr = SB.scene(sim, bcam)
            cam = Camera()
            cam.projection = "perspective"
            cam.fov_deg = fov
            cam.azimuth_deg = az
            cam.elevation_deg = el
            cam.target = (bcam.target[0], bcam.target[1], 44.0 + zt)
            cam.half_height = bcam.half_height * zoom
            r.render(cam, acts, cage=cage, props=props, sprites=spr, live=SB.take_live())
            surf = pygame.transform.flip(pygame.image.frombytes(r.read_pixels(), RENDER, "RGB"), False, True)
            shots[(f, ci)] = surf
    return shots


def make_chamber(probe: str | None = None):
    import pygame
    if probe:
        cams = [(az, 7.0, 32.0, zt, zm) for az in (-48.0, -36.0) for (zt, zm) in ((50.0, 0.62), (56.0, 0.74), (62.0, 0.86))]
        shots = render_chamber(probe=probe, ticks=CHAMBER_TICK, cam_spec=cams)
        Path(probe).mkdir(parents=True, exist_ok=True)
        for (f, ci), s in shots.items():
            az, el, _fov, zt, zm = cams[ci]
            pygame.image.save(pygame.transform.smoothscale(s, TILE),
                              str(Path(probe) / f"ec_f{f}_az{int(az)}_el{int(el)}_z{int(zm * 100)}.png"))
        return None
    shots = render_chamber(ticks=CHAMBER_TICK)
    surf = next(iter(shots.values()))
    tile = _finish(surf)
    path = OUT_DIR / "tile_elimination_chamber.png"
    pygame.image.save(tile, str(path))
    return path


def make_roster():
    import pygame
    pygame.init()
    from exhibition3d import _menu_cache_dir
    cdir = _menu_cache_dir()
    W, H = RENDER
    bg = pygame.Surface(RENDER)
    # a dark arena: a deep navy floor-to-ceiling gradient, beams of light, a stage edge
    for y in range(H):
        k = y / H
        c = (int(10 + 14 * k), int(12 + 16 * k), int(26 + 30 * k))
        pygame.draw.line(bg, c, (0, y), (W, y))
    beams = pygame.Surface(RENDER, pygame.SRCALPHA)
    for i, x in enumerate((0.12, 0.3, 0.5, 0.7, 0.88)):
        cx = int(W * x)
        col = (255, 214, 150) if i % 2 == 0 else (130, 170, 255)
        for j in range(14, 0, -1):
            hw = int(18 + j * 12)
            a = int(2 + (14 - j) * 0.9)
            pygame.draw.polygon(beams, (*col, a), [(cx - 6, 0), (cx + 6, 0), (cx + hw, H), (cx - hw, H)])
    bg.blit(beams, (0, 0))
    # crowd glints along the bottom third
    import random
    rnd = random.Random(7)
    for _ in range(900):
        x, y = rnd.randrange(W), int(H * (0.55 + 0.45 * rnd.random() ** 0.7))
        v = rnd.randrange(40, 120)
        bg.set_at((x, y), (v, v, int(v * 1.1)))
    # stage floor
    floor = pygame.Surface((W, int(H * 0.16)), pygame.SRCALPHA)
    for y in range(floor.get_height()):
        a = int(200 * (y / floor.get_height()) ** 0.6)
        pygame.draw.line(floor, (8, 9, 14, a), (0, y), (W, y))
    floor_y = int(H * 0.86)
    bg.blit(floor, (0, floor_y - 8))
    pygame.draw.line(bg, (232, 186, 74), (0, floor_y), (W, floor_y), 3)

    heroes = []
    for lid in ROSTER_LINEUP:
        p = cdir / f"hero_{lid}.png"
        if p.exists():
            heroes.append((lid, pygame.image.load(str(p)).convert_alpha() if pygame.display.get_surface() else pygame.image.load(str(p))))
    if not heroes:
        raise SystemExit("no hero cut-outs in build/live/cache: start the game once to render them")
    n = len(heroes)
    mid = n // 2
    # front row centre, wings set back (smaller, darker): a team photo
    order = sorted(range(n), key=lambda i: -abs(i - mid))       # draw the back row first
    for i in order:
        lid, img = heroes[i]
        depth = abs(i - mid)
        hgt = int(H * (0.86 - 0.075 * depth))
        w_ = max(1, int(img.get_width() * hgt / img.get_height()))
        sc = pygame.transform.smoothscale(img, (w_, hgt))
        if depth:
            dim = sc.copy()
            v = max(120, 255 - 42 * depth)
            dim.fill((v, v, v, 255), special_flags=pygame.BLEND_RGBA_MULT)
            sc = dim
        x = W // 2 + int((i - mid) * W * 0.125)
        # contact shadow
        sh = pygame.Surface((int(w_ * 0.8), 26), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (0, 0, 0, 150), sh.get_rect())
        base = floor_y + 6 - depth * 10
        bg.blit(sh, sh.get_rect(center=(x, base)))
        bg.blit(sc, sc.get_rect(midbottom=(x, base)))
    tile = _finish(bg)
    path = OUT_DIR / "tile_roster.png"
    pygame.image.save(tile, str(path))
    return path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", choices=("chamber", "roster"))
    ap.add_argument("--probe", help="chamber: write a camera probe sheet to this folder instead")
    a = ap.parse_args()
    if a.only in (None, "roster"):
        print("wrote", make_roster())
    if a.only in (None, "chamber"):
        print("wrote", make_chamber(a.probe) or a.probe)
    return 0


if __name__ == "__main__":
    sys.exit(main())
