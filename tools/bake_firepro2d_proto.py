"""Bake Fire Pro-style 2D HD arcade sprite sheets directly from existing live 3D legends.

Renders each legend from an elevated 3/4 Fire Pro orthographic camera using the existing
ModernGL LiveDrawer pipeline, applies a crisp 2D arcade ink outline + subtle shading pop,
and exports tightly cropped RGBA PNG frames + exact foot-anchor metadata (`meta.json`).

Usage:
    python tools/bake_firepro2d_proto.py hogan vader
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import moderngl
import numpy as np
import pygame

from render3d import arena, poses as P3D, ring_spec as RS
from render3d.camera import Camera
from render3d.renderer import WrestlingRenderer, camera_matrices
from render3d.sim_bridge import _live_item, _live_rig, take_live
from render3d import strike_library as SL

OUT_ROOT = ROOT / "build" / "sprites2d_proto"
IMG_SIZE = (320, 320)

# Classic Fire Pro elevated 3/4 orthographic view: +X is screen-right, -Y is toward camera
CAM = Camera(
    target=(0.0, 0.0, RS.MAT_H + 34.0),
    azimuth_deg=-90.0,
    elevation_deg=24.0,
    half_height=56.0,
)
# Slight 3/4 turn toward camera so chest, face, and profile all read cleanly (Fire Pro signature!)
FACING_RIGHT = -0.26

# Animation clips to bake: (clip_key, mode, source_name, n_frames, phases)
CLIPS = [
    ("idle",         "clip",   "stance",         4, (0.00, 0.25, 0.50, 0.75)),
    ("walk",         "clip",   "walk",           6, (0.00, 0.16, 0.33, 0.50, 0.66, 0.83)),
    ("run",          "clip",   "run",            6, (0.00, 0.16, 0.33, 0.50, 0.66, 0.83)),
    ("punch",        "strike", "straight_punch", 4, (0.12, 0.34, 0.48, 0.78)),
    ("kick",         "strike", "big_boot",       4, (0.14, 0.36, 0.50, 0.80)),
    ("lariat",       "strike", "running_lariat", 4, (0.12, 0.36, 0.52, 0.80)),
    ("grapple_tie",  "clip",   "tie",            3, (0.05, 0.50, 0.88)),
    ("grapple_lift", "clip",   "whip",           3, (0.15, 0.50, 0.85)),
    ("slam",         "clip",   "slam",           3, (0.15, 0.55, 0.90)),
    ("hit",          "clip",   "hit",            3, (0.10, 0.45, 0.85)),
    ("down",         "clip",   "down",           2, (0.25, 0.80)),
    ("getup",        "clip",   "getup",          3, (0.15, 0.55, 0.90)),
    ("pin",          "clip",   "pin",            2, (0.25, 0.75)),
    ("taunt",        "clip",   "taunt",          3, (0.15, 0.50, 0.85)),
]


def _project_px(cam: Camera, size: tuple[int, int], x: float, y: float, z: float) -> tuple[float, float]:
    vp, _ = camera_matrices(cam, size[0] / size[1])
    c = vp @ np.array((x, y, z, 1.0), dtype=np.float64)
    return (c[0] / c[3] * 0.5 + 0.5) * size[0], (1.0 - (c[1] / c[3] * 0.5 + 0.5)) * size[1]


def _firepro_postprocess(rgba: np.ndarray) -> np.ndarray:
    """Apply crisp 2px dark arcade ink outline + Fire Pro color pop to a rendered RGBA sprite."""
    h, w, _ = rgba.shape
    a = rgba[:, :, 3]
    mask = a > 96
    if not np.any(mask):
        return rgba

    out = rgba.copy()
    # Slight arcade saturation & contrast pop on opaque pixels
    rgb = out[:, :, :3].astype(np.float32) / 255.0
    lum = rgb[:, :, 0:1] * 0.299 + rgb[:, :, 1:2] * 0.587 + rgb[:, :, 2:3] * 0.114
    rgb = np.clip(lum + (rgb - lum) * 1.18, 0.0, 1.0)
    rgb = np.clip((rgb - 0.5) * 1.08 + 0.52, 0.0, 1.0)
    # Subtle 2D arcade shading quantization (clean cel/sprite look without looking noisy)
    rgb = np.round(rgb * 22.0) / 22.0
    out[:, :, :3] = (rgb * 255.0).astype(np.uint8)
    out[:, :, 3] = np.where(mask, 255, 0).astype(np.uint8)

    # Dilate mask by 2px for crisp dark ink outline
    dil = mask.copy()
    for _ in range(2):
        up = np.pad(dil[1:, :], ((0, 1), (0, 0)), constant_values=False)
        dn = np.pad(dil[:-1, :], ((1, 0), (0, 0)), constant_values=False)
        lt = np.pad(dil[:, 1:], ((0, 0), (0, 1)), constant_values=False)
        rt = np.pad(dil[:, :-1], ((0, 0), (1, 0)), constant_values=False)
        dil = dil | up | dn | lt | rt

    outline = dil & (~mask)
    out[outline, 0] = 16
    out[outline, 1] = 14
    out[outline, 2] = 22
    out[outline, 3] = 255
    return out


def _save_cropped(rgba: np.ndarray, anchor_xy: tuple[float, float], out_path: Path) -> dict:
    ys, xs = np.where(rgba[:, :, 3] > 16)
    if len(xs) == 0:
        crop = np.zeros((4, 4, 4), dtype=np.uint8)
        ax, ay = 2.0, 2.0
    else:
        x0 = max(0, int(xs.min()) - 2)
        x1 = min(rgba.shape[1], int(xs.max()) + 3)
        y0 = max(0, int(ys.min()) - 2)
        y1 = min(rgba.shape[0], int(ys.max()) + 3)
        crop = rgba[y0:y1, x0:x1].copy()
        ax = float(anchor_xy[0] - x0)
        ay = float(anchor_xy[1] - y0)

    surf = pygame.image.frombuffer(crop.tobytes(), (crop.shape[1], crop.shape[0]), "RGBA")
    pygame.image.save(surf, str(out_path))
    return {"file": out_path.name, "w": int(crop.shape[1]), "h": int(crop.shape[0]), "ax": round(ax, 1), "ay": round(ay, 1)}


def bake_legend(renderer: WrestlingRenderer, legend_id: str) -> None:
    out_dir = OUT_ROOT / legend_id
    out_dir.mkdir(parents=True, exist_ok=True)
    rig = _live_rig(legend_id)
    if rig is None:
        raise RuntimeError(f"Live 3D rig not found for {legend_id}")

    anchor_xy = _project_px(CAM, IMG_SIZE, 0.0, 0.0, RS.MAT_H)
    foot = (0.0, 0.0, RS.MAT_H)
    floor = float(RS.MAT_H)
    meta = {"legend": legend_id, "img_size": list(IMG_SIZE), "clips": {}}

    for clip_key, mode, src_name, _n, phases in CLIPS:
        frames_meta = []
        for fi, ph in enumerate(phases):
            take_live()  # clear any stale queue
            override = None
            clip_use = src_name
            phase_use = float(ph)
            if mode == "strike":
                sdef = SL.get_strike(src_name)
                base_j = P3D.stance(0.0)
                base_feet = {
                    "L": (base_j["anL"], base_j["toL"]),
                    "R": (base_j["anR"], base_j["toR"]),
                }
                j, hands, feet = SL.evaluate_strike(
                    sdef, base=base_j, base_feet=base_feet, u=float(ph),
                )
                override = {"joints": j, "hands": hands, "feet": feet, "ground": True}
                clip_use = "stance"
                phase_use = 0.0
            else:
                if src_name not in rig.clips:
                    clip_use = "stance"

            _live_item(
                legend_id, clip_use, phase_use, False, FACING_RIGHT, foot, floor,
                who=None, override=override,
            )
            items = take_live()
            renderer.render(CAM, [], draw_world=False, live=items, clear=(0.0, 0.0, 0.0, 0.0))
            raw = renderer.resolve_fbo.read(components=4)
            rgba = np.frombuffer(raw, dtype=np.uint8).reshape((IMG_SIZE[1], IMG_SIZE[0], 4))
            rgba = np.flipud(rgba).copy()
            styled = _firepro_postprocess(rgba)
            fn = out_dir / f"{clip_key}_{fi:02d}.png"
            frames_meta.append(_save_cropped(styled, anchor_xy, fn))
        meta["clips"][clip_key] = frames_meta

    (out_dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    total_f = sum(len(v) for v in meta["clips"].values())
    print(f"[BAKED] {legend_id}: {len(CLIPS)} clips, {total_f} Fire Pro 2D sprites -> {out_dir}")


def main() -> None:
    pygame.init()
    legends = sys.argv[1:] or ["hogan", "vader"]
    ctx = moderngl.create_standalone_context()
    renderer = WrestlingRenderer(ctx, size=IMG_SIZE)
    for lid in legends:
        bake_legend(renderer, lid)
    pygame.quit()


if __name__ == "__main__":
    main()
