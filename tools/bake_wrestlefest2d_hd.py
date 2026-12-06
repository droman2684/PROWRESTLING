"""Bake smooth, high-frame-count native 720p HD 2D WrestleFest sprite sheets from live 3D legends.

Uses ALL real 3D clips on the LiveRig (`mv-body-slam-atk/vic`, `mv-vertical-suplex-atk/vic`,
`elbow_drop`, `cover`, `fall`, `down`, `getup`, `hit`, `body_hit`, `tie`, `walk`, `run`,
`stance`, `taunt`) PLUS the full biomechanical `strike_library` (`jab`, `straight_punch`,
`right_hook`, `backhand_chop`, `forearm_smash`, `uppercut`, `front_kick`, `low_kick`,
`big_boot`, `running_lariat`, `dropkick`, `running_spear`, `standing_stomp`).

Usage:
    python tools/bake_wrestlefest2d_hd.py hogan vader referee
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

from render3d import poses as P3D, ring_spec as RS
from render3d.camera import Camera
from render3d.renderer import WrestlingRenderer, camera_matrices
from render3d.sim_bridge import _live_item, _live_rig, take_live
from render3d import strike_library as SL

OUT_ROOT = ROOT / "build" / "wrestlefest2d_hd"
IMG_SIZE = (420, 420)

# Classic WWF WrestleFest arcade broadcast angle
CAM = Camera(
    target=(0.0, 0.0, RS.MAT_H + 34.0),
    azimuth_deg=-90.0,
    elevation_deg=16.0,
    half_height=56.0,
)
FACING_RIGHT = -0.22

# Slightly tighter native 720p HD heights so fighters sit cleanly inside the trapezoid ropes
TARGET_HEIGHT = {
    "hogan": 204,
    "vader": 216,
    "referee": 172,
}


def _lin(n: int, lo: float = 0.0, hi: float = 1.0, endpoint: bool = False) -> tuple[float, ...]:
    vals = np.linspace(lo, hi, n, endpoint=endpoint)
    return tuple(round(float(v), 4) for v in vals)


WRESTLER_CLIPS = [
    # Smooth looping locomotion & idle (10-12 frames each!)
    ("idle",        "clip",   "stance",                  _lin(10, 0.0, 1.0, endpoint=False)),
    ("walk",        "clip",   "walk",                    _lin(12, 0.0, 1.0, endpoint=False)),
    ("run",         "clip",   "run",                     _lin(12, 0.0, 1.0, endpoint=False)),
    # Crisp 8-frame biomechanical strikes
    ("punch",       "strike", "jab",                     _lin(8, 0.04, 0.96, endpoint=True)),
    ("punch2",      "strike", "straight_punch",          _lin(8, 0.04, 0.96, endpoint=True)),
    ("punch3",      "strike", "right_hook",              _lin(8, 0.04, 0.96, endpoint=True)),
    ("chop",        "strike", "backhand_chop",           _lin(8, 0.04, 0.96, endpoint=True)),
    ("forearm",     "strike", "forearm_smash",           _lin(8, 0.04, 0.96, endpoint=True)),
    ("uppercut",    "strike", "uppercut",                _lin(8, 0.04, 0.96, endpoint=True)),
    ("front_kick",  "strike", "front_kick",              _lin(8, 0.04, 0.96, endpoint=True)),
    ("low_kick",    "strike", "low_kick",                _lin(8, 0.04, 0.96, endpoint=True)),
    ("kick",        "strike", "big_boot",                _lin(8, 0.04, 0.96, endpoint=True)),
    ("clothesline", "strike", "running_lariat",          _lin(10, 0.04, 0.96, endpoint=True)),
    ("dropkick",    "strike", "dropkick",                _lin(10, 0.04, 0.96, endpoint=True)),
    ("spear",       "strike", "running_spear",           _lin(10, 0.04, 0.96, endpoint=True)),
    ("stomp",       "strike", "standing_stomp",          _lin(8, 0.04, 0.96, endpoint=True)),
    # Real 3D wrestling moves, slams, throws, ground & reactions (8-12 frames each!)
    ("elbow_drop",  "clip",   "elbow_drop",              _lin(10, 0.0, 0.96, endpoint=True)),
    ("bodyslam_atk","clip",   "mv-body-slam-atk",        _lin(12, 0.0, 0.98, endpoint=True)),
    ("bodyslam_vic","clip",   "mv-body-slam-vic",        _lin(12, 0.0, 0.98, endpoint=True)),
    ("suplex_atk",  "clip",   "mv-vertical-suplex-atk",  _lin(12, 0.0, 0.98, endpoint=True)),
    ("suplex_vic",  "clip",   "mv-vertical-suplex-vic",  _lin(12, 0.0, 0.98, endpoint=True)),
    ("grapple",     "clip",   "tie",                     _lin(8, 0.0, 1.0, endpoint=False)),
    ("block",       "pose",   "block",                   _lin(4, 0.0, 1.0, endpoint=True)),
    ("hit",         "clip",   "hit",                     _lin(8, 0.0, 0.95, endpoint=True)),
    ("body_hit",    "clip",   "body_hit",                _lin(8, 0.0, 0.95, endpoint=True)),
    ("dizzy",       "pose",   "dizzy",                   _lin(8, 0.0, 1.0, endpoint=False)),
    ("fall",        "clip",   "fall",                    _lin(10, 0.0, 0.96, endpoint=True)),
    ("down",        "clip",   "down",                    _lin(6, 0.0, 0.95, endpoint=True)),
    ("getup",       "clip",   "getup",                   _lin(10, 0.0, 0.98, endpoint=True)),
    ("pin_atk",     "clip",   "cover",                   _lin(6, 0.0, 0.95, endpoint=True)),
    ("sub_atk",     "clip",   "tie",                     _lin(6, 0.15, 0.85, endpoint=True)),
    ("taunt",       "clip",   "taunt",                   _lin(10, 0.0, 0.96, endpoint=True)),
    ("celebrate",   "clip",   "taunt",                   _lin(10, 0.0, 0.96, endpoint=True)),
]

REF_CLIPS = [
    ("idle",       "ref", "idle",       _lin(6, 0.0, 1.0, endpoint=False)),
    ("walk",       "ref", "walk",       _lin(10, 0.0, 1.0, endpoint=False)),
    ("run",        "ref", "run",        _lin(10, 0.0, 1.0, endpoint=False)),
    ("kneel",      "ref", "kneel",      _lin(4, 0.0, 1.0, endpoint=True)),
    ("slap_down",  "ref", "slap_down",  _lin(8, 0.0, 1.0, endpoint=True)),
    ("slap_up",    "ref", "slap_up",    _lin(4, 0.0, 1.0, endpoint=True)),
    ("sub_check",  "ref", "sub_check",  _lin(4, 0.0, 1.0, endpoint=True)),
    ("count_out",  "ref", "count_out",  _lin(6, 0.0, 1.0, endpoint=True)),
    ("rope_break", "ref", "rope_break", _lin(6, 0.0, 1.0, endpoint=True)),
    ("bell",       "ref", "bell",       _lin(6, 0.0, 1.0, endpoint=True)),
    ("victory",    "ref", "victory",    _lin(6, 0.0, 1.0, endpoint=True)),
    ("hit",        "ref", "hit",        _lin(6, 0.0, 1.0, endpoint=True)),
]


def _project_px(cam: Camera, size: tuple[int, int], x: float, y: float, z: float) -> tuple[float, float]:
    vp, _ = camera_matrices(cam, size[0] / size[1])
    c = vp @ np.array((x, y, z, 1.0), dtype=np.float64)
    return (c[0] / c[3] * 0.5 + 0.5) * size[0], (1.0 - (c[1] / c[3] * 0.5 + 0.5)) * size[1]


def _arcade_postprocess(rgba: np.ndarray) -> np.ndarray:
    """Smooth HD arcade illustration look: vibrant colors + clean anti-aliased 2px ink outline."""
    a = rgba[:, :, 3].astype(np.float32) / 255.0
    mask = a > 0.25
    if not np.any(mask):
        return rgba
    out = rgba.copy()
    rgb = out[:, :, :3].astype(np.float32) / 255.0
    lum = rgb[:, :, 0:1] * 0.299 + rgb[:, :, 1:2] * 0.587 + rgb[:, :, 2:3] * 0.114
    rgb = np.clip(lum + (rgb - lum) * 1.18, 0.0, 1.0)
    rgb = np.clip((rgb - 0.5) * 1.08 + 0.515, 0.0, 1.0)
    out[:, :, :3] = (rgb * 255.0).astype(np.uint8)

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
    out[outline, 3] = 235
    return out


def _ref_pose_for(state: str, ph: float):
    if state == "walk":
        return P3D.walk(ph)
    if state == "run":
        return P3D.run_hard(ph)
    if state == "slap_down":
        return P3D.ref_count(ph * 0.48, slapping=True)
    if state in ("kneel", "slap_up", "sub_check"):
        return P3D.ref_count(0.42, slapping=False)
    if state in ("count_out", "rope_break", "victory", "bell"):
        fn = getattr(P3D, "celebrate", None) or P3D.stance
        return fn(ph)
    if state == "hit":
        fn = getattr(P3D, "hit_react", None) or P3D.stance
        return fn(ph)
    return P3D.stance(ph)


def _wrestler_pose_for(state: str, ph: float):
    if state == "block":
        fn = getattr(P3D, "block", None) or P3D.stance
        return fn(ph)
    if state == "dizzy":
        fn = getattr(P3D, "dizzy", None) or P3D.stance
        return fn(ph)
    return P3D.stance(ph)


def bake_character(renderer: WrestlingRenderer, char_id: str) -> None:
    out_dir = OUT_ROOT / char_id
    out_dir.mkdir(parents=True, exist_ok=True)
    # Clean old PNGs in out_dir so no stale frame indices remain
    for old_png in out_dir.glob("*.png"):
        old_png.unlink()

    rig = _live_rig(char_id)
    if rig is None:
        raise RuntimeError(f"Live 3D rig not found for {char_id}")

    is_ref = (char_id == "referee")
    clips = REF_CLIPS if is_ref else WRESTLER_CLIPS
    target_h = TARGET_HEIGHT.get(char_id, 204)
    anchor_xy = _project_px(CAM, IMG_SIZE, 0.0, 0.0, RS.MAT_H)
    foot = (0.0, 0.0, RS.MAT_H)
    floor = float(RS.MAT_H)
    scale_ratio: float | None = None
    meta = {"id": char_id, "target_h": target_h, "clips": {}}

    for clip_key, mode, src_name, phases in clips:
        frames_meta = []
        for fi, ph in enumerate(phases):
            take_live()
            override = None
            clip_use = src_name
            phase_use = float(ph)
            if mode == "strike":
                sdef = SL.get_strike(src_name)
                base_j = P3D.stance(0.0)
                base_feet = {"L": (base_j["anL"], base_j["toL"]), "R": (base_j["anR"], base_j["toR"])}
                j, hands, feet = SL.evaluate_strike(sdef, base=base_j, base_feet=base_feet, u=float(ph))
                is_air = (src_name == "dropkick" and 0.14 <= ph <= 0.65)
                override = {"joints": j, "hands": hands, "feet": feet, "ground": not is_air}
                clip_use, phase_use = "stance", 0.0
            elif mode == "ref":
                rj = _ref_pose_for(src_name, float(ph))
                override = {"joints": rj, "fist": (0.0, 0.0), "ground": True}
                clip_use, phase_use = "stance", 0.0
            elif mode == "pose":
                wj = _wrestler_pose_for(src_name, float(ph))
                override = {"joints": wj, "ground": True}
                clip_use, phase_use = "stance", 0.0
            else:
                if src_name not in rig.clips:
                    clip_use = "stance"

            _live_item(
                char_id, clip_use, phase_use, False, FACING_RIGHT, foot, floor,
                who=None, override=override,
            )
            items = take_live()
            renderer.render(CAM, [], draw_world=False, live=items, clear=(0.0, 0.0, 0.0, 0.0))
            raw = renderer.resolve_fbo.read(components=4)
            rgba = np.frombuffer(raw, dtype=np.uint8).reshape((IMG_SIZE[1], IMG_SIZE[0], 4))
            rgba = np.flipud(rgba).copy()

            ys, xs = np.where(rgba[:, :, 3] > 64)
            if len(xs) == 0:
                surf_out = pygame.Surface((8, 8), pygame.SRCALPHA)
                fx = 4
            else:
                x0, x1 = max(0, int(xs.min()) - 2), min(IMG_SIZE[0], int(xs.max()) + 3)
                y0, y1 = max(0, int(ys.min()) - 2), min(IMG_SIZE[1], int(ys.max()) + 3)
                crop = rgba[y0:y1, x0:x1]
                if scale_ratio is None:
                    scale_ratio = float(target_h) / max(1.0, float(crop.shape[0]))
                raw_surf = pygame.image.frombuffer(crop.tobytes(), (crop.shape[1], crop.shape[0]), "RGBA")
                nw = max(4, int(round(crop.shape[1] * scale_ratio)))
                nh = max(4, int(round(crop.shape[0] * scale_ratio)))
                scaled = pygame.transform.smoothscale(raw_surf, (nw, nh))
                arr = pygame.image.tobytes(scaled, "RGBA")
                np_s = np.frombuffer(arr, dtype=np.uint8).reshape((nh, nw, 4)).copy()
                styled = _arcade_postprocess(np_s)
                surf_out = pygame.image.frombuffer(styled.tobytes(), (nw, nh), "RGBA")
                fx = int(round((anchor_xy[0] - x0) * scale_ratio))
                fx = max(2, min(nw - 2, fx))

            fn = out_dir / f"{clip_key}_{fi:02d}.png"
            pygame.image.save(surf_out, str(fn))
            frames_meta.append({"file": fn.name, "w": surf_out.get_width(), "h": surf_out.get_height(), "foot_x": fx})
        meta["clips"][clip_key] = frames_meta

    (out_dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    total_f = sum(len(v) for v in meta["clips"].values())
    print(f"[BAKED WF2D-HD] {char_id}: {len(clips)} clips, {total_f} smooth HD sprites (h~{target_h}px) -> {out_dir}")


def main() -> None:
    pygame.init()
    ids = sys.argv[1:] or ["hogan", "vader", "referee"]
    ctx = moderngl.create_standalone_context()
    renderer = WrestlingRenderer(ctx, size=IMG_SIZE)
    for cid in ids:
        bake_character(renderer, cid)
    pygame.quit()


if __name__ == "__main__":
    main()
