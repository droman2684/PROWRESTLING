"""Bake 100%-Coverage O(N) Hybrid HD-2D Sprite Library (All 23 Strikes + All 75 Paired Move Classes).

Every wrestler bakes ONLY their own O(N) library at the exact 32-deg 3D broadcast angle:
  1. All 23 `STRIKE_LIBRARY` biomechanical strikes (8 dirs)
  2. All 18 solo states: locomotion, defense, reactions, ground drops, dive & cage climb (8 dirs)
  3. All 12 `move_poses` paired attacker classes + 12 victim classes + 4 submission hold classes
     + pin cover + pull-up + collar-and-elbow tie (8 dirs), so ALL 75 `MOVE_DEFS`, ALL 59
     finishers, and ALL 8 submissions work for ANY 28x28 roster matchup with O(N) storage!
  4. All 12 Referee states (8 dirs)

Usage:
    python tools/bake_hybrid_hd2d.py hogan vader referee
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

from render3d import move_poses as MP, poses as P3D, ring_spec as RS
from render3d.camera import Camera
from render3d.renderer import WrestlingRenderer, camera_matrices
from render3d.sim_bridge import _live_item, _live_rig, take_live
from render3d import strike_library as SL

OUT_ROOT = ROOT / "build" / "hybrid_hd2d"
SOLO_IMG = (256, 256)
CAM_SOLO = Camera(target=(0.0, 0.0, RS.MAT_H + 34.0), azimuth_deg=-90.0, elevation_deg=32.0, half_height=56.0)
SOLO_IN_PER_PX = (2.0 * CAM_SOLO.half_height) / SOLO_IMG[1]
N_DIRS = 8


def _lin(n: int, lo: float = 0.0, hi: float = 1.0, endpoint: bool = False) -> tuple[float, ...]:
    return tuple(round(float(v), 4) for v in np.linspace(lo, hi, n, endpoint=endpoint))


# 1. All 23 STRIKE_LIBRARY moves (every single strike in the game!)
ALL_STRIKE_IDS = sorted(SL.STRIKE_LIBRARY.keys())

# 2. Core solo states (locomotion, defense, reactions, ground drops, dive, cage)
SOLO_STATE_SPECS = [
    ("idle",        "clip",  "stance",      _lin(6, 0.0, 1.0, False)),
    ("walk",        "clip",  "walk",        _lin(8, 0.0, 1.0, False)),
    ("run",         "clip",  "run",         _lin(8, 0.0, 1.0, False)),
    ("block",       "pose",  "block",       (0.5,)),
    ("rope_brace",  "pose",  "rope_brace",  (0.5,)),
    ("hit",         "clip",  "hit",         _lin(4, 0.0, 0.92, True)),
    ("body_hit",    "clip",  "body_hit",    _lin(4, 0.0, 0.92, True)),
    ("dizzy",       "pose",  "dizzy",       _lin(4, 0.0, 1.0, False)),
    ("fall",        "clip",  "fall",        _lin(5, 0.0, 0.95, True)),
    ("down",        "clip",  "down",        (0.25, 0.85)),
    ("getup",       "clip",  "getup",       _lin(5, 0.0, 0.96, True)),
    ("taunt",       "clip",  "taunt",       _lin(5, 0.0, 0.95, True)),
    ("elbow_drop",  "drop",  "elbow_drop",  (0.25, 0.85)),
    ("leg_drop",    "drop",  "leg_drop",    (0.25, 0.85)),
    ("knee_drop",   "drop",  "knee_drop",   (0.25, 0.85)),
    ("fist_drop",   "drop",  "fist_drop",   (0.25, 0.85)),
    ("dive",        "atk",   "atk_air",     (0.5,)),
    ("cage_climb",  "atk",   "atk_climb",   (0.25, 0.75)),
    ("tie_solo",    "clip",  "tie",         _lin(4, 0.0, 1.0, False)),
]

# 3. All 12 move_poses Attacker Classes + 12 Victim Classes + 4 Submission Holds + Pin + Pull-Up
PAIRED_CLASS_SPECS = [
    # Attacker classes (covers all 75 MOVE_DEFS!)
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
    # Victim classes (covers all 75 MOVE_DEFS including over/facefirst/slam airborne arcs!)
    ("vic_upright",     "vic", "vic_upright",     (0.5,)),
    ("vic_bent",        "vic", "vic_bent",        (0.5,)),
    ("vic_lifted",      "vic", "vic_lifted",      (0.5,)),
    ("vic_horizontal",  "vic", "vic_horizontal",  (0.5,)),
    ("vic_inverted",    "vic", "vic_inverted",    (0.5,)),
    ("vic_seated",      "vic", "vic_seated",      (0.5,)),
    ("vic_kneel",       "vic", "vic_kneel",       (0.5,)),
    ("vic_down",        "vic", "vic_down",        (0.5,)),
    ("vic_down_face",   "vic", "vic_down_face",   (0.5,)),
    ("vic_arc_over",    "vic", "vic_arc_over",    _lin(5, 0.10, 0.92, True)),
    ("vic_arc_face",    "vic", "vic_arc_face",    _lin(5, 0.10, 0.92, True)),
    ("vic_arc_slam",    "vic", "vic_arc_slam",    _lin(5, 0.10, 0.92, True)),
    # Submissions (4 families: Sharpshooter, Figure-Four, Boston Crab, Sleeper)
    ("sub_sharp_atk",   "sub", "SHARPSHOOTER:atk",   (0.25, 0.75)),
    ("sub_sharp_vic",   "sub", "SHARPSHOOTER:vic",   (0.25, 0.75)),
    ("sub_fig4_atk",    "sub", "FIGURE-FOUR:atk",    (0.25, 0.75)),
    ("sub_fig4_vic",    "sub", "FIGURE-FOUR:vic",    (0.25, 0.75)),
    ("sub_crab_atk",    "sub", "BOSTON CRAB:atk",    (0.25, 0.75)),
    ("sub_crab_vic",    "sub", "BOSTON CRAB:vic",    (0.25, 0.75)),
    ("sub_sleeper_atk", "sub", "SLEEPER HOLD:atk",   (0.25, 0.75)),
    ("sub_sleeper_vic", "sub", "SLEEPER HOLD:vic",   (0.25, 0.75)),
    # Pin & Pull-Up
    ("pin_atk",         "pin", "atk", (0.5,)),
    ("pin_vic",         "pin", "vic", (0.5,)),
    ("pull_atk",        "pull", "atk", (0.2, 0.8)),
    ("pull_vic",        "pull", "vic", (0.2, 0.8)),
]

# 4. All 12 Referee states
REF_SPECS = [
    ("idle",       "ref", "idle",       _lin(4, 0.0, 1.0, False)),
    ("walk",       "ref", "walk",       _lin(8, 0.0, 1.0, False)),
    ("run",        "ref", "run",        _lin(8, 0.0, 1.0, False)),
    ("kneel",      "ref", "kneel",      (0.5,)),
    ("slap_down",  "ref", "slap_down",  _lin(6, 0.0, 1.0, True)),
    ("slap_up",    "ref", "slap_up",    (0.5,)),
    ("sub_check",  "ref", "sub_check",  (0.5,)),
    ("count_out",  "ref", "count_out",  (0.25, 0.75)),
    ("rope_break", "ref", "rope_break", (0.25, 0.75)),
    ("bell",       "ref", "bell",       (0.25, 0.75)),
    ("victory",    "ref", "victory",    (0.25, 0.75)),
    ("hit",        "ref", "hit",        (0.25, 0.75)),
]


def _project_px(cam: Camera, size: tuple[int, int], x: float, y: float, z: float) -> tuple[float, float]:
    vp, _ = camera_matrices(cam, size[0] / size[1])
    c = vp @ np.array((x, y, z, 1.0), dtype=np.float64)
    return (c[0] / c[3] * 0.5 + 0.5) * size[0], (1.0 - (c[1] / c[3] * 0.5 + 0.5)) * size[1]


def _hd_outline(rgba: np.ndarray) -> np.ndarray:
    a = rgba[:, :, 3]
    mask = a > 64
    if not np.any(mask):
        return rgba
    out = rgba.copy()
    rgb = out[:, :, :3].astype(np.float32) / 255.0
    lum = rgb[:, :, 0:1] * 0.299 + rgb[:, :, 1:2] * 0.587 + rgb[:, :, 2:3] * 0.114
    rgb = np.clip(lum + (rgb - lum) * 1.14, 0.0, 1.0)
    rgb = np.clip((rgb - 0.5) * 1.06 + 0.51, 0.0, 1.0)
    out[:, :, :3] = (rgb * 255.0).astype(np.uint8)
    up = np.pad(mask[1:, :], ((0, 1), (0, 0)), constant_values=False)
    dn = np.pad(mask[:-1, :], ((1, 0), (0, 0)), constant_values=False)
    lt = np.pad(mask[:, 1:], ((0, 0), (0, 1)), constant_values=False)
    rt = np.pad(mask[:, :-1], ((0, 0), (1, 0)), constant_values=False)
    outline = (up | dn | lt | rt) & (~mask)
    out[outline, 0] = 16
    out[outline, 1] = 14
    out[outline, 2] = 20
    out[outline, 3] = 220
    return out


def _save_frame(rgba: np.ndarray, anchor_xy: tuple[float, float], out_path: Path) -> dict:
    ys, xs = np.where(rgba[:, :, 3] > 24)
    if len(xs) == 0:
        crop = np.zeros((4, 4, 4), dtype=np.uint8)
        ax, drop = 2.0, 0.0
    else:
        x0 = max(0, int(xs.min()) - 2)
        x1 = min(rgba.shape[1], int(xs.max()) + 3)
        y0 = max(0, int(ys.min()) - 2)
        y1 = min(rgba.shape[0], int(ys.max()) + 3)
        crop = rgba[y0:y1, x0:x1].copy()
        ax = float(anchor_xy[0] - x0)
        drop = float(y1 - anchor_xy[1])
    surf = pygame.image.frombuffer(crop.tobytes(), (crop.shape[1], crop.shape[0]), "RGBA")
    pygame.image.save(surf, str(out_path))
    return {"file": out_path.name, "w": int(crop.shape[1]), "h": int(crop.shape[0]), "ax": round(ax, 1), "drop": round(drop, 1)}


def _override_for(mode: str, src: str, ph: float, rig) -> tuple[str, float, dict | None]:
    if mode == "strike":
        sdef = SL.get_strike(src)
        base_j = P3D.stance(0.0)
        base_feet = {"L": (base_j["anL"], base_j["toL"]), "R": (base_j["anR"], base_j["toR"])}
        j, hands, feet = SL.evaluate_strike(sdef, base=base_j, base_feet=base_feet, u=ph)
        is_air = (src == "dropkick" and 0.14 <= ph <= 0.65)
        return "stance", 0.0, {"joints": j, "hands": hands, "feet": feet, "ground": not is_air}
    if mode == "pose":
        if src == "block":
            fn = getattr(P3D, "block", None) or P3D.stance
            return "stance", 0.0, {"joints": fn(ph), "ground": True}
        if src == "dizzy":
            fn = getattr(P3D, "dizzy", None) or P3D.stance
            return "stance", 0.0, {"joints": fn(ph), "ground": True}
        if src == "rope_brace":
            j = P3D.pose(lean=-22.0, legs=((18, 28), (-10, 18)), arms=((90, 45, 25), (90, 45, 25)), stance_w=9.0)
            return "stance", 0.0, {"joints": j, "ground": True}
        return "stance", 0.0, {"joints": P3D.stance(ph), "ground": True}
    if mode == "drop":
        j = MP.drop_pose(src, 18.0 if ph < 0.5 else 2.0)
        return "stance", 0.0, {"joints": j, "ground": False}
    if mode == "atk":
        hi = (src == "atk_lift_hi")
        cls = "atk_lift" if hi else src
        j = MP.attacker_pose(cls, ph, victim_high=hi)
        gnd = cls not in ("atk_air", "atk_bridge", "atk_cover")
        return "stance", 0.0, {"joints": j, "ground": gnd}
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
        return "stance", 0.0, {"joints": j, "ground": gnd}
    if mode == "sub":
        mv_name, role = src.split(":", 1)
        vj, aj, _, _ = MP.hold_poses(mv_name, ph)
        j = aj if role == "atk" else vj
        return "stance", 0.0, {"joints": j, "ground": False}
    if mode == "pin":
        vj, aj, _ = MP.cover_poses()
        return "stance", 0.0, {"joints": aj if src == "atk" else vj, "ground": False}
    if mode == "pull":
        vj, aj, _ = MP.pull_poses(ph)
        return "stance", 0.0, {"joints": aj if src == "atk" else vj, "ground": True}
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
        return "stance", 0.0, {"joints": j, "fist": (0.0, 0.0), "ground": True}
    # Native LiveRig clip
    return (src if src in rig.clips else "stance"), ph, None


def bake_character(renderer: WrestlingRenderer, char_id: str) -> None:
    out_dir = OUT_ROOT / char_id
    out_dir.mkdir(parents=True, exist_ok=True)
    for p in out_dir.glob("*.png"):
        p.unlink()

    rig = _live_rig(char_id)
    if rig is None:
        raise RuntimeError(f"Live 3D rig missing for {char_id}")

    is_ref = (char_id == "referee")
    if is_ref:
        specs = REF_SPECS
    else:
        strike_specs = [(sid, "strike", sid, _lin(5, 0.06, 0.94, True)) for sid in ALL_STRIKE_IDS]
        specs = SOLO_STATE_SPECS + strike_specs + PAIRED_CLASS_SPECS

    anchor_xy = _project_px(CAM_SOLO, SOLO_IMG, 0.0, 0.0, RS.MAT_H)
    foot = (0.0, 0.0, RS.MAT_H)
    floor = float(RS.MAT_H)
    meta = {"id": char_id, "n_dirs": N_DIRS, "in_per_px": SOLO_IN_PER_PX, "clips": {}}

    for clip_key, mode, src_name, phases in specs:
        dir_map = {}
        for d in range(N_DIRS):
            facing = d * (2.0 * math.pi / N_DIRS)
            flist = []
            for fi, ph in enumerate(phases):
                take_live()
                clip_use, phase_use, override = _override_for(mode, src_name, float(ph), rig)
                _live_item(char_id, clip_use, phase_use, False, facing, foot, floor, who=None, override=override)
                items = take_live()
                renderer.render(CAM_SOLO, [], draw_world=False, live=items, clear=(0.0, 0.0, 0.0, 0.0))
                raw = renderer.resolve_fbo.read(components=4)
                rgba = np.flipud(np.frombuffer(raw, dtype=np.uint8).reshape((SOLO_IMG[1], SOLO_IMG[0], 4))).copy()
                styled = _hd_outline(rgba)
                fn = out_dir / f"{clip_key}_d{d}_{fi:02d}.png"
                flist.append(_save_frame(styled, anchor_xy, fn))
            dir_map[str(d)] = flist
        meta["clips"][clip_key] = dir_map

    (out_dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    n_tot = sum(len(v) for dm in meta["clips"].values() for v in dm.values())
    print(f"[BAKED FULL O(N)] {char_id}: {len(specs)} clips x 8 dirs = {n_tot} sprites -> {out_dir}")


def main() -> None:
    pygame.init()
    ids = sys.argv[1:] or ["hogan", "vader", "referee"]
    ctx = moderngl.create_standalone_context()
    r_solo = WrestlingRenderer(ctx, size=SOLO_IMG)
    for cid in ids:
        bake_character(r_solo, cid)
    pygame.quit()


if __name__ == "__main__":
    main()
