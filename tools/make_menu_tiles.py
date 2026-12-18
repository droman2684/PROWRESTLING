"""Menu tile art rendered with the game's own engine (after 2.0): 640x360 PNGs in assets/ui3d.

  roster                        the wrestlers' cut-outs (build/live/cache/hero_*.png) lined up on a lit stage
  chamber, triple, fatal4,      a CPU match of that mode, shot at a set moment from a low perspective camera
  survivor, wargames            (MODE_TILES), with a vignette to sit beside the photographic tiles

Usage:
    python tools/make_menu_tiles.py                        # every tile (each match tile in its own process)
    python tools/make_menu_tiles.py --only fatal4
    python tools/make_menu_tiles.py --only fatal4 --probe C:/tmp/probe     # camera probe shots
"""
from __future__ import annotations

import argparse
import os
import subprocess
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

# mode -> (file, cast, tick, camera); camera = (azimuth, elevation, fov, target height over the mat, zoom)
MODE_TILES = {
    "chamber": ("tile_elimination_chamber.png", ("hogan", "undertaker", "vader", "macho", "warrior", "bret"),
                5400, (-36.0, 7.0, 32.0, 56.0, 0.74)),       # ~90 s in: most of the pods have opened
    "triple": ("tile_triple_threat.png", ("hogan", "undertaker", "macho"), 2100, (-36.0, 7.0, 32.0, 40.0, 0.527)),
    "fatal4": ("tile_fatal_4way.png", ("bret", "hbk", "vader", "warrior"), 2100, (-50.0, 7.0, 32.0, 40.0, 0.527)),
    "survivor": ("tile_survivor_series.png", ("hogan", "macho", "warrior", "bret", "undertaker", "vader", "hbk", "dibiase"),
                 1500, (-36.0, 7.0, 32.0, 40.0, 0.70)),
    "wargames": ("tile_wargames.png", ("hogan", "macho", "warrior", "undertaker", "vader", "dibiase"),
                 2400, (-36.0, 7.0, 32.0, 56.0, 0.765)),
}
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


def render_mode(mode: str, ticks: int, cams):
    """{camera index: 2x surface} of a CPU match of `mode` at tick `ticks`, one shot per camera."""
    import moderngl
    import pygame
    import match_harness
    match_harness.setup()
    import play3d
    from render3d import sim_bridge as SB
    from render3d.renderer import Camera, WrestlingRenderer
    from render3d.camera import CameraDirector

    pygame.init()
    a, b, *extra = MODE_TILES[mode][1]
    sim, sfx = play3d.make_match(a, b, 11, headless=True, mode=mode, cpu_only=True, extra_ids=list(extra))
    for w in sim.wrestlers:
        if w.control == "P1":
            w.control = "CPU"
    ctx = moderngl.create_standalone_context(require=330)
    r = WrestlingRenderer(ctx, size=RENDER)
    r.set_ring_theme("wwf")
    director = CameraDirector(aspect=RENDER[0] / RENDER[1])
    director.snap(SB.focus_points(sim))
    shots = {}
    for f in range(ticks + 1):
        sim.step_fixed_tick(sim.clock.tick + 1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        sim.clock.tick += 1
        SB.feed_ropes(r.ropes, sim)
        r.update(play3d.DT)
        bcam = director.update(play3d.DT, SB.focus_points(sim))
        if f < ticks:
            SB.scene(sim, bcam)          # the live poses keep their per-frame memory (footwork, fades)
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
            shots[ci] = pygame.transform.flip(pygame.image.frombytes(r.read_pixels(), RENDER, "RGB"), False, True)
    return shots


def make_mode_tile(mode: str, probe: str | None = None):
    import pygame
    fname, _cast, tick, cam = MODE_TILES[mode]
    if probe:
        az0, el0, fov, zt0, zm0 = cam
        cams = [(az, el0, fov, zt0, zm) for az in (az0 - 14.0, az0, az0 + 40.0) for zm in (zm0 * 0.85, zm0, zm0 * 1.25)]
        ticks = [tick, tick + 600]
        Path(probe).mkdir(parents=True, exist_ok=True)
        for tk in ticks:
            for ci, s in render_mode(mode, tk, cams).items():
                az, _el, _f, _zt, zm = cams[ci]
                pygame.image.save(pygame.transform.smoothscale(s, TILE),
                                  str(Path(probe) / f"{mode}_t{tk}_az{int(az)}_z{int(zm * 100)}.png"))
        return None
    surf = render_mode(mode, tick, [cam])[0]
    path = OUT_DIR / fname
    pygame.image.save(_finish(surf), str(path))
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


def make_settings():
    """WRC16.4: 3D arena control-room / illuminated broadcast ring tile for main menu SETTINGS."""
    import moderngl
    import pygame
    from render3d.renderer import Camera, WrestlingRenderer
    from render3d import ring_spec as RS

    pygame.init()
    ctx = moderngl.create_standalone_context(require=330)
    r = WrestlingRenderer(ctx, size=RENDER)
    r.set_ring_theme("wwf")
    r.excite = 0.85
    cam = Camera()
    cam.projection = "perspective"
    cam.fov_deg = 34.0
    cam.azimuth_deg = -44.0
    cam.elevation_deg = 18.0
    cam.target = (10.0, 20.0, RS.MAT_H + 26.0)
    cam.half_height = 135.0
    props = [("announce_desk", 178.0, 32.0, 0.0, 1.5707963, False)]
    r.render(cam, [], cage=False, props=props, sprites=[], live=[])
    bg = pygame.transform.flip(pygame.image.frombytes(r.read_pixels(), RENDER, "RGB"), False, True)
    # Sleek broadcast-desk mixer fader & spotlight overlay in the lower third
    W, H = RENDER
    ov = pygame.Surface(RENDER, pygame.SRCALPHA)
    pygame.draw.rect(ov, (8, 10, 16, 150), (0, int(H * 0.62), W, int(H * 0.38)))
    pygame.draw.line(ov, (232, 186, 74, 220), (0, int(H * 0.62)), (W, int(H * 0.62)), 3)
    # 5 broadcast audio/video fader tracks + glowing caps
    levels = (0.78, 0.56, 0.88, 0.44, 0.72)
    cols = ((232, 186, 74), (218, 48, 58), (64, 164, 245), (56, 208, 138), (232, 186, 74))
    fx0 = int(W * 0.24)
    fspan = int(W * 0.52)
    for i, (lv, col) in enumerate(zip(levels, cols)):
        cx = fx0 + int(i * fspan / (len(levels) - 1))
        y_top, y_bot = int(H * 0.68), int(H * 0.92)
        pygame.draw.rect(ov, (34, 38, 52, 235), (cx - 7, y_top, 14, y_bot - y_top), border_radius=5)
        fy = int(y_bot - lv * (y_bot - y_top))
        pygame.draw.rect(ov, (*col, 230), (cx - 5, fy, 10, y_bot - fy), border_radius=4)
        pygame.draw.rect(ov, (242, 244, 248, 255), (cx - 24, fy - 11, 48, 22), border_radius=5)
        pygame.draw.rect(ov, (*col, 255), (cx - 20, fy - 3, 40, 6), border_radius=2)
    bg.blit(ov, (0, 0))
    tile = _finish(bg)
    path = OUT_DIR / "tile_settings.png"
    pygame.image.save(tile, str(path))
    return path


def make_dojo():
    """WRC18.2: 3D sparring ring training tile for main menu DOJO."""
    import moderngl
    import pygame
    import match_harness
    match_harness.setup()
    import play3d
    from render3d import sim_bridge as SB
    from render3d.renderer import Camera, WrestlingRenderer
    from render3d.camera import CameraDirector
    from render3d import ring_spec as RS

    pygame.init()
    sim, sfx = play3d.make_match("bret", "hbk", 18, headless=True, mode="singles", cpu_only=True)
    for w in sim.wrestlers:
        w.control = "CPU"
    ctx = moderngl.create_standalone_context(require=330)
    r = WrestlingRenderer(ctx, size=RENDER)
    r.set_ring_theme("wwf")
    director = CameraDirector(aspect=RENDER[0] / RENDER[1])
    director.snap(SB.focus_points(sim))
    for _ in range(90):
        sim.step_fixed_tick(sim.clock.tick + 1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        sim.clock.tick += 1
        bcam = director.update(play3d.DT, SB.focus_points(sim))
        SB.scene(sim, bcam)
        SB.take_live()
    cam = Camera(projection="perspective", fov_deg=30.0, azimuth_deg=-42.0, elevation_deg=12.0,
                 target=(bcam.target[0], bcam.target[1], RS.MAT_H + 34.0), half_height=bcam.half_height * 0.58)
    acts, spr = SB.scene(sim, bcam)
    cage, props = SB.scene_props(sim)
    r.render(cam, acts, cage=cage, props=props, sprites=spr, live=SB.take_live())
    bg = pygame.transform.flip(pygame.image.frombytes(r.read_pixels(), RENDER, "RGB"), False, True)
    tile = _finish(bg)
    path = OUT_DIR / "tile_dojo.png"
    pygame.image.save(tile, str(path))
    return path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", choices=("roster", "settings", "dojo", *MODE_TILES))
    ap.add_argument("--probe", help="a match tile: write camera probe shots to this folder instead")
    a = ap.parse_args()
    if a.only == "roster":
        print("wrote", make_roster())
    elif a.only == "settings":
        print("wrote", make_settings())
    elif a.only == "dojo":
        print("wrote", make_dojo())
    elif a.only:
        print("wrote", make_mode_tile(a.only, a.probe) or a.probe)
    else:                                   # one process per match (a fresh GL context and sim each time)
        print("wrote", make_roster())
        print("wrote", make_settings())
        print("wrote", make_dojo())
        for m in MODE_TILES:
            subprocess.run([sys.executable, __file__, "--only", m], check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
