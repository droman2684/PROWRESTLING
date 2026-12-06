"""Phase 1: Bake 6 3D-Lit Native 1280x720 HD WrestleFest Stadium Plates + Exact Geometry Contract.

Renders our full GPU ModernGL 3D Wrestling Stadium (`render3d.renderer.WrestlingRenderer` + `arena.py`)
from a classic straight-on WWF WrestleFest elevated broadcast camera (azimuth=-90, elevation=24) for all
6 promotion themes (`wwf`, `wcw`, `nwo`, `ecw`, `tna`, `aew`), with 3 animated 3D crowd-cheer frames each
and zero duplicate static ropes (live 2D spring-physics ropes render cleanly in Layers 1 & 3).

Also exports `build/arcade2d/arenas/arena_spec.json` containing exact projected pixel coordinates of
the 4 ring corners, turnbuckle posts, 3 rope tiers, apron, and ringside floor so 2D physics and
visuals match with 0.0 px error.

Usage:
    python tools/bake_arcade2d_arenas.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import moderngl
import numpy as np
import pygame

from render3d import ring_spec as RS
from render3d.camera import Camera
from render3d.renderer import WrestlingRenderer, camera_matrices

OUT_DIR = ROOT / "build" / "arcade2d" / "arenas"
RING_SIZE = (2048, 1152)   # Oversized panoramic HD ring canvas (larger than 1280x720 viewport for smooth scrolling!)
SIZE = (1280, 720)         # Backstage entrance ramp plates (1280x720 broadcast frame)
THEMES = ("wwf", "wcw", "nwo", "ecw", "tna", "aew")

# Oversized Scrolling WWF WrestleFest 2D Arcade Camera:
#   azimuth=-90 -> pure straight-on 2D arcade alignment
#   elevation=24 -> classic elevated arcade perspective, ZERO front-row fans blocking the apron
#   half_height=74 -> huge ~1,540px wide ring on a 2048x1152 panoramic canvas that pans smoothly with the action!
CAM = Camera(
    target=(0.0, 18.0, RS.MAT_H + 14.0),
    azimuth_deg=-90.0,
    elevation_deg=24.0,
    half_height=116.0,
)

# Dedicated 3D Backstage Entrance Ramp & Aisle Camera (outside the ring, matching 3D TV entrances!)
ENTRANCE_CAM = Camera(
    target=(-255.0, 4.0, RS.MAT_H + 16.0),
    azimuth_deg=-70.0,
    elevation_deg=22.0,
    half_height=108.0,
)


def _proj(x: float, y: float, z: float, cam: Camera = CAM, sz: tuple[int, int] = RING_SIZE) -> list[float]:
    vp, _ = camera_matrices(cam, sz[0] / sz[1])
    c = vp @ np.array((x, y, z, 1.0), dtype=np.float64)
    sx = (c[0] / c[3] * 0.5 + 0.5) * sz[0]
    sy = (1.0 - (c[1] / c[3] * 0.5 + 0.5)) * sz[1]
    return [round(float(sx), 2), round(float(sy), 2)]


_FAN_SIGNS = {
    "wwf": [("HULKAMANIA", (248, 212, 42), (186, 24, 32)), ("HITMAN!", (242, 86, 168), (18, 18, 24)),
            ("OH YEAH!", (252, 164, 36), (24, 18, 42)), ("R.I.P.", (210, 214, 228), (24, 18, 42)),
            ("VADER TIME", (236, 44, 50), (14, 14, 20)), ("WWF", (246, 248, 255), (22, 54, 152))],
    "wcw": [("WOO!!", (248, 216, 52), (176, 24, 38)), ("STING!", (244, 246, 252), (14, 14, 18)),
            ("nWo 4 LIFE", (248, 250, 255), (12, 12, 16)), ("WCW NITRO", (248, 212, 44), (18, 48, 126)),
            ("TOO SWEET", (240, 242, 248), (14, 14, 18)), ("GOLDBERG!", (244, 206, 44), (18, 18, 24))],
    "nwo": [("nWo 4 LIFE", (248, 250, 255), (12, 12, 16)), ("TOO SWEET", (242, 244, 248), (16, 16, 20)),
            ("HOLLYWOOD", (248, 250, 255), (14, 14, 18)), ("OUTSIDERS", (238, 240, 246), (18, 18, 24)),
            ("4-LIFE", (248, 250, 255), (12, 12, 16)), ("nWo", (248, 250, 255), (10, 10, 14))],
    "ecw": [("E-C-W!!", (246, 248, 252), (178, 22, 32)), ("TABLES!", (246, 210, 48), (24, 18, 16)),
            ("EXTREME!", (236, 44, 52), (14, 14, 18)), ("HARDCORE", (242, 244, 248), (22, 22, 28)),
            ("E-C-DUB!", (246, 248, 252), (168, 22, 30)), ("NO DQ!", (248, 212, 44), (16, 16, 20))],
    "tna": [("TNA!!", (246, 248, 252), (186, 28, 36)), ("IMPACT!", (248, 214, 48), (18, 24, 48)),
            ("STING!", (244, 246, 252), (14, 14, 18)), ("WOO!!", (248, 216, 52), (176, 24, 38)),
            ("CROSS THE LINE", (246, 248, 252), (168, 28, 36)), ("TNA", (248, 214, 48), (18, 18, 24))],
    "aew": [("A-E-W!!", (248, 216, 54), (14, 14, 18)), ("DYNAMITE!", (248, 208, 44), (24, 18, 20)),
            ("ALL ELITE", (246, 248, 252), (16, 16, 22)), ("THIS IS AWESOME", (248, 216, 54), (18, 18, 24)),
            ("FIGHT FOREVER", (246, 248, 252), (20, 20, 26)), ("AEW", (248, 216, 54), (14, 14, 18))],
}


def _polish_arena_crowd(img: pygame.Surface, theme: str, frame_i: int, crowd_bottom_y: int) -> pygame.Surface:
    """Apply authentic WWF WrestleFest arcade grading: warm lively crowd, vivid saturated ring canvas, & fan signs."""
    w, h = img.get_size()
    # 1. Vivid 16-bit/HD arcade saturation & contrast punch across the entire stadium plate!
    arr = pygame.surfarray.pixels3d(img)
    rgb = arr.astype(np.float32) / 255.0
    lum = rgb[:, :, 0:1] * 0.299 + rgb[:, :, 1:2] * 0.587 + rgb[:, :, 2:3] * 0.114
    rgb = np.clip(lum + (rgb - lum) * 1.24, 0.0, 1.0)
    rgb = np.clip((rgb - 0.5) * 1.08 + 0.505, 0.0, 1.0)
    # Warm golden-amber arcade tint on the upper crowd zone (like WrestleFest's warm dense arena!)
    cy = max(40, min(h, crowd_bottom_y + 12))
    rgb[:, :cy, 0] = np.clip(rgb[:, :cy, 0] * 1.12, 0.0, 1.0)
    rgb[:, :cy, 1] = np.clip(rgb[:, :cy, 1] * 0.96, 0.0, 1.0)
    rgb[:, :cy, 2] = np.clip(rgb[:, :cy, 2] * 0.78, 0.0, 1.0)
    # Subtle gradient depth darkening only at the very top rafters
    grad = np.linspace(0.62, 0.92, cy, dtype=np.float32)[None, :, None]
    rgb[:, :cy, :] = np.clip(rgb[:, :cy, :] * grad, 0.0, 1.0)
    arr[:] = (rgb * 255.0).astype(np.uint8)
    del arr

    # 2. Reactive hand-held 90s wrestling fan signs (calm frame_0 = none; frame_1 = 2 signs; frame_2 = 6 raised signs!)
    if frame_i > 0:
        signs = _FAN_SIGNS.get(theme, _FAN_SIGNS["wwf"])
        count = 2 if frame_i == 1 else len(signs)
        font = pygame.font.SysFont("impact,arialblack,arial", 22, bold=True)
        slots = [
            (290, crowd_bottom_y - 115, -5),
            (610, crowd_bottom_y - 145, 4),
            (940, crowd_bottom_y - 125, -3),
            (1260, crowd_bottom_y - 148, 6),
            (1540, crowd_bottom_y - 118, -4),
            (1780, crowd_bottom_y - 135, 3),
        ]
        for idx in range(min(count, len(slots))):
            txt, bg_c, fg_c = signs[idx % len(signs)]
            sx, sy, ang = slots[idx]
            if frame_i == 2:
                sy -= 26
            ts = font.render(txt, True, fg_c)
            pad_x, pad_y = 12, 6
            card = pygame.Surface((ts.get_width() + pad_x * 2, ts.get_height() + pad_y * 2), pygame.SRCALPHA)
            pygame.draw.rect(card, bg_c, card.get_rect(), border_radius=4)
            pygame.draw.rect(card, (16, 18, 26), card.get_rect(), 3, border_radius=4)
            card.blit(ts, (pad_x, pad_y))
            rot = pygame.transform.rotate(card, ang)
            img.blit(rot, rot.get_rect(center=(sx, max(36, sy))))
    return img


def main() -> None:
    pygame.init()
    pygame.display.set_mode((160, 120), pygame.HIDDEN)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    ctx = moderngl.create_standalone_context()
    r = WrestlingRenderer(ctx, size=RING_SIZE)
    r_ent = WrestlingRenderer(ctx, size=SIZE)

    # Suppress 3D static ropes during arena plate bake so live 2D spring ropes render cleanly in Layers 1 & 3!
    class _NoopVAO:
        def render(self, *a, **k):
            pass

    r._ropes = (_NoopVAO(), _NoopVAO(), r._ropes[2])
    r_ent._ropes = (_NoopVAO(), _NoopVAO(), r_ent._ropes[2])

    tl_mat = _proj(-float(RS.RING_HALF), +float(RS.RING_HALF), float(RS.MAT_H))
    crowd_bot_y = int(tl_mat[1])

    for theme in THEMES:
        r.set_ring_theme(theme)
        r_ent.set_ring_theme(theme)
        # Frame 0 = calm seated crowd; Frame 1 = engaged clapping; Frame 2 = full arena eruption with raised signs!
        for frame_i, (excite, step_s) in enumerate(((0.0, 0.0), (0.48, 0.45), (1.0, 0.72))):
            r.excite = excite
            r.update(step_s)
            r.render(CAM, [], target=None, cage=False)
            raw = r.resolve_fbo.read(components=4)
            img = pygame.transform.flip(pygame.image.frombuffer(raw, RING_SIZE, "RGBA"), False, True).copy()
            img = _polish_arena_crowd(img, theme, frame_i, crowd_bot_y)
            out_p = OUT_DIR / f"{theme}_{frame_i}.png"
            pygame.image.save(img, str(out_p))
        # Bake 2 animated Backstage Entrance Ramp plates (outside the ring!)
        for e_i, (excite, step_s) in enumerate(((0.55, 0.35), (0.98, 0.55))):
            r_ent.excite = excite
            r_ent.update(step_s)
            r_ent.render(ENTRANCE_CAM, [], target=None, cage=False)
            raw = r_ent.resolve_fbo.read(components=4)
            img = pygame.transform.flip(pygame.image.frombuffer(raw, SIZE, "RGBA"), False, True)
            pygame.image.save(img, str(OUT_DIR / f"{theme}_entrance_{e_i}.png"))
        print(f"[BAKED PANORAMIC ARENA] {theme}: 3x {RING_SIZE[0]}x{RING_SIZE[1]} ring + 2 entrance plates -> {OUT_DIR}")

    # Export exact 1:1 projected geometry contract (`arena_spec.json`)
    H = float(RS.RING_HALF)          # 120 in
    A = float(RS.APRON_HALF)         # 136 in
    B = float(RS.BARRICADE_DIST)     # 248 in
    MH = float(RS.MAT_H)             # 44 in
    # Exact 4 rope corners on mat plane: TL (-H, +H), TR (+H, +H), BR (+H, -H), BL (-H, -H)
    corners_mat = {
        "TL": _proj(-H, +H, MH),
        "TR": _proj(+H, +H, MH),
        "BR": _proj(+H, -H, MH),
        "BL": _proj(-H, -H, MH),
    }
    rope_tiers = {}
    for tier_name, dz in (("bot", 20.0), ("mid", 37.0), ("top", 54.0)):
        rope_tiers[tier_name] = {
            "TL": _proj(-H, +H, MH + dz),
            "TR": _proj(+H, +H, MH + dz),
            "BR": _proj(+H, -H, MH + dz),
            "BL": _proj(-H, -H, MH + dz),
        }
    floor_bounds = {
        "TL": _proj(-B + 14.0, +B - 14.0, 0.0),
        "TR": _proj(+B - 14.0, +B - 14.0, 0.0),
        "BR": _proj(+B - 14.0, -B + 14.0, 0.0),
        "BL": _proj(-B + 14.0, -B + 14.0, 0.0),
    }
    c0 = _proj(0.0, 0.0, MH)
    cx1 = _proj(10.0, 0.0, MH)
    cz1 = _proj(0.0, 0.0, MH + 72.0)
    # Exact projected backstage entrance ramp start/end points on the entrance plate
    from render3d import arena as _AR
    ent_x0, ent_x1 = -390.0, -162.0
    ent_p0 = _proj(ent_x0, 0.0, _AR.entrance_ramp_z(ent_x0), ENTRANCE_CAM, SIZE)
    ent_p1 = _proj(ent_x1, 0.0, _AR.entrance_ramp_z(ent_x1), ENTRANCE_CAM, SIZE)
    ent_c0 = _proj(-255.0, 0.0, _AR.entrance_ramp_z(-255.0), ENTRANCE_CAM, SIZE)
    ent_cz = _proj(-255.0, 0.0, _AR.entrance_ramp_z(-255.0) + 72.0, ENTRANCE_CAM, SIZE)
    spec = {
        "size": list(RING_SIZE),
        "viewport": list(SIZE),
        "camera": {"azimuth_deg": CAM.azimuth_deg, "elevation_deg": CAM.elevation_deg, "half_height": CAM.half_height},
        "mat_h_in": MH,
        "ring_half_in": H,
        "apron_half_in": A,
        "barricade_in": B,
        "px_per_in_x": round((cx1[0] - c0[0]) / 10.0, 4),
        "wrestler_72in_px": round(c0[1] - cz1[1], 2),
        "center_mat_px": c0,
        "corners_mat": corners_mat,
        "rope_tiers": rope_tiers,
        "floor_bounds": floor_bounds,
        "entrance_ramp": {
            "start_px": ent_p0,
            "end_px": ent_p1,
            "wrestler_72in_px": round(ent_c0[1] - ent_cz[1], 2),
        },
        "themes": list(THEMES),
    }
    (OUT_DIR / "arena_spec.json").write_text(json.dumps(spec, indent=2), encoding="utf-8")
    print(f"[SAVED] Exact geometry contract -> {OUT_DIR / 'arena_spec.json'} (72in wrestler = {spec['wrestler_72in_px']}px)")
    pygame.quit()


if __name__ == "__main__":
    main()
