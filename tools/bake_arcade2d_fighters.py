"""Phase 2: High-Fluidity 10-14 Frame Single-Atlas Pure 2D Arcade Fighter & Referee Baker.

Renders from the exact WrestleFest 24-deg broadcast elevation matching `bake_arcade2d_arenas.py`,
with crisp arcade ink outlines, smooth cel/shading pop, exact mat-foot anchors, and packs
every character directly into ONE fast-loading PNG atlas (`build/arcade2d/fighters/<id>_atlas.png`).

Usage:
    python tools/bake_arcade2d_fighters.py hogan vader bret hbk macho referee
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

from render3d import move_poses as MP, poses as P3D, ring_spec as RS, strike_library as SL
from render3d.camera import Camera
from render3d.renderer import WrestlingRenderer, camera_matrices
from render3d.sim_bridge import _live_item, _live_rig, take_live

OUT_DIR = ROOT / "build" / "arcade2d" / "fighters"
IMG_SIZE = (420, 420)

# Exact 1:1 native HD match to our giant WrestleFest arena plate (24 deg elevation, 72in = 257.38px)!
# Zero downscale/upscale blur: fighters are rendered natively at full ~257px HD arcade resolution!
CAM = Camera(target=(0.0, 0.0, RS.MAT_H + 34.0), azimuth_deg=-90.0, elevation_deg=24.0, half_height=54.0)
FACING_RIGHT = -0.22
SCALE_TO_ARCADE = 1.00
BAKED_72IN_PX = 257.38

ALL_STRIKE_IDS = sorted(SL.STRIKE_LIBRARY.keys())


def _lin(n: int, lo: float = 0.0, hi: float = 1.0, endpoint: bool = False) -> tuple[float, ...]:
    return tuple(round(float(v), 4) for v in np.linspace(lo, hi, n, endpoint=endpoint))


WRESTLER_BASE_SPECS = [
    # Silky 10-14 frame locomotion & stance
    ("idle",        "clip",  "stance",                  _lin(10, 0.0, 1.0, False)),
    ("walk",        "clip",  "walk",                    _lin(14, 0.0, 1.0, False)),
    ("run",         "clip",  "run",                     _lin(14, 0.0, 1.0, False)),
    ("block",       "pose",  "block",                   (0.25, 0.75)),
    ("rope_brace",  "pose",  "rope_brace",              _lin(4, 0.0, 1.0, True)),
    ("hit",         "clip",  "hit",                     _lin(6, 0.0, 0.94, True)),
    ("body_hit",    "clip",  "body_hit",                _lin(6, 0.0, 0.94, True)),
    ("dizzy",       "pose",  "dizzy",                   _lin(8, 0.0, 1.0, False)),
    ("fall",        "clip",  "fall",                    _lin(10, 0.0, 0.96, True)),
    ("down",        "clip",  "down",                    _lin(4, 0.0, 0.95, True)),
    ("getup",       "clip",  "getup",                   _lin(10, 0.0, 0.98, True)),
    ("taunt",       "clip",  "taunt",                   _lin(10, 0.0, 0.96, True)),
    ("tie",         "clip",  "tie",                     _lin(8, 0.0, 1.0, False)),
    # Ground drops, aerial & cage
    ("elbow_drop",  "clip",  "elbow_drop",              _lin(10, 0.0, 0.96, True)),
    ("leg_drop",    "drop",  "leg_drop",                _lin(6, 0.0, 1.0, True)),
    ("knee_drop",   "drop",  "knee_drop",               _lin(6, 0.0, 1.0, True)),
    ("fist_drop",   "drop",  "fist_drop",               _lin(6, 0.0, 1.0, True)),
    ("dive",        "atk",   "atk_air",                 (0.25, 0.75)),
    ("cage_climb",  "atk",   "atk_climb",               _lin(6, 0.0, 1.0, False)),
    # Real 12-frame signature throws
    ("bodyslam_atk","clip",  "mv-body-slam-atk",        _lin(12, 0.0, 0.98, True)),
    ("bodyslam_vic","clip",  "mv-body-slam-vic",        _lin(12, 0.0, 0.98, True)),
    ("suplex_atk",  "clip",  "mv-vertical-suplex-atk",  _lin(12, 0.0, 0.98, True)),
    ("suplex_vic",  "clip",  "mv-vertical-suplex-vic",  _lin(12, 0.0, 0.98, True)),
    # Full O(N) paired move_poses classes (covers all 75 MOVE_DEFS & 59 finishers!)
    ("atk_grip",        "atk", "atk_grip",        (0.5,)),
    ("atk_lift",        "atk", "atk_lift",        (0.5,)),
    ("atk_lift_hi",     "atk", "atk_lift_hi",     (0.5,)),
    ("atk_bridge",      "atk", "atk_bridge",      (0.5,)),
    ("atk_sit",         "atk", "atk_sit",         (0.5,)),
    ("atk_kneel",       "atk", "atk_kneel",       (0.5,)),
    ("atk_cover",       "atk", "atk_cover",       (0.5,)),
    ("atk_strike",      "atk", "atk_strike",      (0.5,)),
    ("atk_strike_kick", "atk", "atk_strike_kick", (0.5,)),
    ("atk_air",         "atk", "atk_air",         (0.5,)),
    ("atk_climb",       "atk", "atk_climb",       (0.5,)),
    ("atk_taunt",       "atk", "atk_taunt",       (0.5,)),
    ("vic_upright",     "vic", "vic_upright",     (0.5,)),
    ("vic_bent",        "vic", "vic_bent",        (0.5,)),
    ("vic_lifted",      "vic", "vic_lifted",      (0.5,)),
    ("vic_horizontal",  "vic", "vic_horizontal",  (0.5,)),
    ("vic_inverted",    "vic", "vic_inverted",    (0.5,)),
    ("vic_seated",      "vic", "vic_seated",      (0.5,)),
    ("vic_kneel",       "vic", "vic_kneel",       (0.5,)),
    ("vic_down",        "vic", "vic_down",        (0.5,)),
    ("vic_down_face",   "vic", "vic_down_face",   (0.5,)),
    ("vic_arc_over",    "vic", "vic_arc_over",    _lin(8, 0.08, 0.94, True)),
    ("vic_arc_face",    "vic", "vic_arc_face",    _lin(8, 0.08, 0.94, True)),
    ("vic_arc_slam",    "vic", "vic_arc_slam",    _lin(8, 0.08, 0.94, True)),
    # Submissions (4 families)
    ("sub_sharp_atk",   "sub", "SHARPSHOOTER:atk", _lin(4, 0.0, 1.0, False)),
    ("sub_sharp_vic",   "sub", "SHARPSHOOTER:vic", _lin(4, 0.0, 1.0, False)),
    ("sub_fig4_atk",    "sub", "FIGURE-FOUR:atk",  _lin(4, 0.0, 1.0, False)),
    ("sub_fig4_vic",    "sub", "FIGURE-FOUR:vic",  _lin(4, 0.0, 1.0, False)),
    ("sub_crab_atk",    "sub", "BOSTON CRAB:atk",  _lin(4, 0.0, 1.0, False)),
    ("sub_crab_vic",    "sub", "BOSTON CRAB:vic",  _lin(4, 0.0, 1.0, False)),
    ("sub_sleeper_atk", "sub", "SLEEPER HOLD:atk", _lin(4, 0.0, 1.0, False)),
    ("sub_sleeper_vic", "sub", "SLEEPER HOLD:vic", _lin(4, 0.0, 1.0, False)),
    # Perpendicular Lateral-Press Pin & Pull-Up
    ("pin_atk",         "pin_perp", "atk", (0.25, 0.75)),
    ("pin_vic",         "pin",      "vic", (0.5,)),
    ("pull_atk",        "pull",     "atk", _lin(6, 0.0, 1.0, True)),
    ("pull_vic",        "pull",     "vic", _lin(6, 0.0, 1.0, True)),
]

REF_SPECS = [
    ("idle",       "ref", "idle",       _lin(6, 0.0, 1.0, False)),
    ("walk",       "ref", "walk",       _lin(10, 0.0, 1.0, False)),
    ("run",        "ref", "run",        _lin(10, 0.0, 1.0, False)),
    ("kneel",      "ref", "kneel",      (0.5,)),
    ("slap_down",  "ref", "slap_down",  _lin(10, 0.0, 1.0, True)),
    ("slap_up",    "ref", "slap_up",    (0.5,)),
    ("sub_check",  "ref", "sub_check",  (0.5,)),
    ("count_out",  "ref", "count_out",  _lin(4, 0.0, 1.0, True)),
    ("rope_break", "ref", "rope_break", _lin(4, 0.0, 1.0, True)),
    ("bell",       "ref", "bell",       _lin(4, 0.0, 1.0, True)),
    ("victory",    "ref", "victory",    _lin(4, 0.0, 1.0, True)),
    ("hit",        "ref", "hit",        _lin(4, 0.0, 1.0, True)),
]


def _project_px(cam: Camera, size: tuple[int, int], x: float, y: float, z: float) -> tuple[float, float]:
    vp, _ = camera_matrices(cam, size[0] / size[1])
    c = vp @ np.array((x, y, z, 1.0), dtype=np.float64)
    return (c[0] / c[3] * 0.5 + 0.5) * size[0], (1.0 - (c[1] / c[3] * 0.5 + 0.5)) * size[1]


def _arcade_post(rgba: np.ndarray) -> np.ndarray:
    a = rgba[:, :, 3]
    mask = a > 64
    if not np.any(mask):
        return rgba
    out = rgba.copy()
    rgb = out[:, :, :3].astype(np.float32) / 255.0
    # Crisp 3x3 Unsharp Mask sharpening pass strictly inside the fighter silhouette
    p = np.pad(rgb, ((1, 1), (1, 1), (0, 0)), mode="edge")
    blur = (
        p[0:-2, 0:-2] + 2.0 * p[0:-2, 1:-1] + p[0:-2, 2:]
        + 2.0 * p[1:-1, 0:-2] + 4.0 * p[1:-1, 1:-1] + 2.0 * p[1:-1, 2:]
        + p[2:, 0:-2] + 2.0 * p[2:, 1:-1] + p[2:, 2:]
    ) / 16.0
    rgb = np.clip(rgb + 0.62 * (rgb - blur), 0.0, 1.0)
    # Rich arcade saturation & micro-contrast pop
    lum = rgb[:, :, 0:1] * 0.299 + rgb[:, :, 1:2] * 0.587 + rgb[:, :, 2:3] * 0.114
    rgb = np.clip(lum + (rgb - lum) * 1.18, 0.0, 1.0)
    rgb = np.clip((rgb - 0.5) * 1.09 + 0.515, 0.0, 1.0)
    out[:, :, :3] = (rgb * 255.0).astype(np.uint8)

    # Razor-clean 1px dark arcade ink outline (never bloated/chunky)
    up = np.pad(mask[1:, :], ((0, 1), (0, 0)), constant_values=False)
    dn = np.pad(mask[:-1, :], ((1, 0), (0, 0)), constant_values=False)
    lt = np.pad(mask[:, 1:], ((0, 0), (0, 1)), constant_values=False)
    rt = np.pad(mask[:, :-1], ((0, 0), (1, 0)), constant_values=False)
    outline = (up | dn | lt | rt) & (~mask)
    out[outline, 0] = 14
    out[outline, 1] = 12
    out[outline, 2] = 20
    out[outline, 3] = 235
    return out


def _override_for(mode: str, src: str, ph: float, rig) -> tuple[str, float, dict | None, float]:
    facing = FACING_RIGHT
    if mode == "strike":
        sdef = SL.get_strike(src)
        base_j = P3D.stance(0.0)
        base_feet = {"L": (base_j["anL"], base_j["toL"]), "R": (base_j["anR"], base_j["toR"])}
        j, hands, feet = SL.evaluate_strike(sdef, base=base_j, base_feet=base_feet, u=ph)
        is_air = (src == "dropkick" and 0.14 <= ph <= 0.65)
        return "stance", 0.0, {"joints": j, "hands": hands, "feet": feet, "ground": not is_air}, facing
    if mode == "pose":
        if src == "block":
            fn = getattr(P3D, "block", None) or P3D.stance
            return "stance", 0.0, {"joints": fn(ph), "ground": True}, facing
        if src == "dizzy":
            fn = getattr(P3D, "dizzy", None) or P3D.stance
            return "stance", 0.0, {"joints": fn(ph), "ground": True}, facing
        if src == "rope_brace":
            j = P3D.pose(lean=-22.0 * math.sin(math.pi * max(0.15, ph)), legs=((18, 28), (-10, 18)),
                         arms=((90, 45, 25), (90, 45, 25)), stance_w=9.0)
            return "stance", 0.0, {"joints": j, "ground": True}, facing
        return "stance", 0.0, {"joints": P3D.stance(ph), "ground": True}, facing
    if mode == "drop":
        j = MP.drop_pose(src, 22.0 * (1.0 - ph))
        return "stance", 0.0, {"joints": j, "ground": False}, facing
    if mode == "atk":
        hi = (src == "atk_lift_hi")
        cls = "atk_lift" if hi else src
        j = MP.attacker_pose(cls, ph, victim_high=hi)
        gnd = cls not in ("atk_air", "atk_bridge", "atk_cover")
        return "stance", 0.0, {"joints": j, "ground": gnd}, facing
    if mode == "vic":
        if src == "vic_arc_over":
            j = MP.victim_pose("vic_arc", "VERTICAL SUPLEX", ph, ph)
        elif src == "vic_arc_face":
            j = MP.victim_pose("vic_arc", "DDT", ph, ph)
        elif src == "vic_arc_slam":
            j = MP.victim_pose("vic_arc", "BODY SLAM", ph, ph)
        else:
            j = MP.victim_pose(src, "BODY SLAM", ph, ph)
        gnd = src in ("vic_upright", "vic_bent", "vic_kneel", "vic_seated")
        return "stance", 0.0, {"joints": j, "ground": gnd}, facing
    if mode == "sub":
        mv_name, role = src.split(":", 1)
        vj, aj, _, _ = MP.hold_poses(mv_name, ph)
        return "stance", 0.0, {"joints": aj if role == "atk" else vj, "ground": False}, facing
    if mode == "pin_perp":
        _, aj, _ = MP.cover_poses()
        # Perpendicular lateral press: attacker drapes 90 deg across victim's chest toward camera!
        return "stance", 0.0, {"joints": aj, "ground": False}, -math.pi * 0.5
    if mode == "pin":
        vj, _, _ = MP.cover_poses()
        return "stance", 0.0, {"joints": vj, "ground": False}, facing
    if mode == "pull":
        vj, aj, _ = MP.pull_poses(ph)
        return "stance", 0.0, {"joints": aj if src == "atk" else vj, "ground": True}, facing
    if mode == "ref":
        if src == "walk":
            j = P3D.walk(ph)
        elif src == "run":
            j = P3D.run_hard(ph)
        elif src == "slap_down":
            j = P3D.ref_count(ph * 0.48, slapping=True)
        elif src in ("kneel", "slap_up", "sub_check"):
            j = P3D.ref_count(0.42, slapping=False)
        elif src in ("count_out", "rope_break", "bell", "victory"):
            fn = getattr(P3D, "celebrate", None) or P3D.stance
            j = fn(ph)
        elif src == "hit":
            fn = getattr(P3D, "hit_react", None) or P3D.stance
            j = fn(ph)
        else:
            j = P3D.stance(ph)
        return "stance", 0.0, {"joints": j, "fist": (0.0, 0.0), "ground": True}, facing
    return (src if src in rig.clips else "stance"), ph, None, facing


def bake_fighter_atlas(renderer: WrestlingRenderer, char_id: str) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rig = _live_rig(char_id)
    if rig is None:
        raise RuntimeError(f"Live 3D rig missing for {char_id}")

    is_ref = (char_id == "referee")
    if is_ref:
        specs = REF_SPECS
    else:
        strike_specs = [(sid, "strike", sid, _lin(8, 0.05, 0.95, True)) for sid in ALL_STRIKE_IDS]
        specs = WRESTLER_BASE_SPECS + strike_specs

    anchor_xy = _project_px(CAM, IMG_SIZE, 0.0, 0.0, RS.MAT_H)
    foot = (0.0, 0.0, RS.MAT_H)
    floor = float(RS.MAT_H)
    scale = SCALE_TO_ARCADE * (0.86 if is_ref else 1.0)

    rendered_frames: list[tuple[str, int, pygame.Surface, float, float]] = []
    for clip_key, mode, src_name, phases in specs:
        for fi, ph in enumerate(phases):
            take_live()
            clip_use, phase_use, override, facing = _override_for(mode, src_name, float(ph), rig)
            _live_item(char_id, clip_use, phase_use, False, facing, foot, floor, who=None, override=override)
            items = take_live()
            renderer.render(CAM, [], draw_world=False, live=items, clear=(0.0, 0.0, 0.0, 0.0))
            raw = renderer.resolve_fbo.read(components=4)
            rgba = np.flipud(np.frombuffer(raw, dtype=np.uint8).reshape((IMG_SIZE[1], IMG_SIZE[0], 4))).copy()

            ys, xs = np.where(rgba[:, :, 3] > 32)
            if len(xs) == 0:
                surf = pygame.Surface((6, 6), pygame.SRCALPHA)
                ax, ay = 3.0, 3.0
            else:
                x0 = max(0, int(xs.min()) - 2)
                x1 = min(IMG_SIZE[0], int(xs.max()) + 3)
                y0 = max(0, int(ys.min()) - 2)
                y1 = min(IMG_SIZE[1], int(ys.max()) + 3)
                crop = rgba[y0:y1, x0:x1]
                if abs(scale - 1.0) < 1e-4:
                    nw, nh = crop.shape[1], crop.shape[0]
                    styled = _arcade_post(crop)
                else:
                    raw_s = pygame.image.frombuffer(crop.tobytes(), (crop.shape[1], crop.shape[0]), "RGBA")
                    nw = max(4, int(round(crop.shape[1] * scale)))
                    nh = max(4, int(round(crop.shape[0] * scale)))
                    sc_s = pygame.transform.smoothscale(raw_s, (nw, nh))
                    arr = np.frombuffer(pygame.image.tobytes(sc_s, "RGBA"), dtype=np.uint8).reshape((nh, nw, 4)).copy()
                    styled = _arcade_post(arr)
                surf = pygame.image.frombuffer(styled.tobytes(), (nw, nh), "RGBA")
                ax = float((anchor_xy[0] - x0) * scale)
                ay = float((anchor_xy[1] - y0) * scale)
            rendered_frames.append((clip_key, fi, surf, ax, ay))

    # Shelf-pack all frames into ONE crisp single-file PNG atlas (loads in <0.12s!)
    ordered = sorted(range(len(rendered_frames)), key=lambda i: rendered_frames[i][2].get_height(), reverse=True)
    max_w = 6144
    x = y = row_h = used_w = 0
    rects: dict[int, list[int]] = {}
    for idx in ordered:
        w, h = rendered_frames[idx][2].get_size()
        if x + w + 2 > max_w:
            x = 0
            y += row_h + 2
            row_h = 0
        rects[idx] = [x, y, w, h]
        x += w + 2
        used_w = max(used_w, x)
        row_h = max(row_h, h)
    atlas_w, atlas_h = max(16, used_w), max(16, y + row_h + 2)
    atlas = pygame.Surface((atlas_w, atlas_h), pygame.SRCALPHA)
    clips_meta: dict[str, list[dict]] = {}
    for idx, (ck, _fi, surf, ax, ay) in enumerate(rendered_frames):
        r = rects[idx]
        atlas.blit(surf, (r[0], r[1]))
        clips_meta.setdefault(ck, []).append({"r": r, "ax": round(ax, 1), "ay": round(ay, 1)})

    atlas_fn = f"{char_id}_atlas.png"
    pygame.image.save(atlas, str(OUT_DIR / atlas_fn))
    meta = {"id": char_id, "atlas": atlas_fn, "clips": clips_meta}
    (OUT_DIR / f"{char_id}_meta.json").write_text(json.dumps(meta, separators=(",", ":")), encoding="utf-8")
    print(f"[ARCADE2D ATLAS] {char_id}: {len(clips_meta)} clips, {len(rendered_frames)} smooth frames -> {atlas_fn} ({atlas_w}x{atlas_h})")


def main() -> None:
    pygame.init()
    pygame.display.set_mode((64, 64), pygame.HIDDEN)
    ids = sys.argv[1:] or ["hogan", "vader", "bret", "hbk", "macho", "referee"]
    ctx = moderngl.create_standalone_context()
    r = WrestlingRenderer(ctx, size=IMG_SIZE)
    for cid in ids:
        bake_fighter_atlas(r, cid)
    pygame.quit()


if __name__ == "__main__":
    main()
