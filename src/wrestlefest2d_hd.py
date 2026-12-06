"""Native 1280x720 HD 2D WrestleFest Sprite Loader, Collision Enforcer & Phase-Synced Renderer.

Features:
  - 33 smooth 8-12 frame HD clips per wrestler + 12 smooth clips for the Referee.
  - Distance-locked walk/run stride cycles (ZERO foot-sliding!).
  - Phase-synced strikes (`u = state_t / dur`) & lockstep paired throws (`suplex`, `bodyslam`).
  - Strict in-ring rope containment + solid HD body-to-body separation so wrestlers NEVER
    extend past the ropes or walk through each other.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List, Tuple

import pygame

ROOT = Path(__file__).resolve().parents[1]
HD_ROOT = ROOT / "build" / "wrestlefest2d_hd"

_CACHE: Dict[str, Dict[str, Dict[str, List[Tuple[pygame.Surface, int]]]]] = {}
_ROT_CACHE: Dict[Tuple[int, int], pygame.Surface] = {}


def load_hd_sheet(char_id: str) -> Dict[str, Dict[str, List[Tuple[pygame.Surface, int]]]] | None:
    if char_id in _CACHE:
        return _CACHE[char_id]
    d = HD_ROOT / char_id
    meta_p = d / "meta.json"
    if not meta_p.exists():
        return None
    meta = json.loads(meta_p.read_text(encoding="utf-8"))
    out: Dict[str, Dict[str, List[Tuple[pygame.Surface, int]]]] = {}
    for clip_name, frames in meta["clips"].items():
        r_list: List[Tuple[pygame.Surface, int]] = []
        l_list: List[Tuple[pygame.Surface, int]] = []
        for f in frames:
            surf = pygame.image.load(str(d / f["file"])).convert_alpha()
            fx = int(f["foot_x"])
            w = surf.get_width()
            r_list.append((surf, fx))
            l_list.append((pygame.transform.flip(surf, True, False), max(2, w - fx)))
        out[clip_name] = {"R": r_list, "L": l_list}
    _CACHE[char_id] = out
    return out


def disable_pixel_paired_anims(sim) -> None:
    """Disable legacy 2D pixel-art `paired_anims` & tune HD body radii for clean contact."""
    if hasattr(sim, "paired_anims") and isinstance(sim.paired_anims, dict):
        sim.paired_anims.clear()
    if hasattr(sim, "match") and sim.match is not None:
        if hasattr(sim.match, "paired_anims") and isinstance(sim.match.paired_anims, dict):
            sim.match.paired_anims.clear()
        for it in getattr(sim.match, "interactions", ()):
            if hasattr(it, "paired_anims"):
                it.paired_anims = {}
    for w in getattr(sim, "wrestlers", ()):
        # Match solid collision footprint to our HD 2D fighter proportions
        w.body_rx = max(float(getattr(w, "body_rx", 26.0)), 34.0)
        w.body_ry = max(float(getattr(w, "body_ry", 14.0)), 18.0)


def enforce_hd_ring_bounds(sim) -> None:
    """Keep in-ring wrestlers & referee strictly inside the visual ring ropes & separated cleanly."""
    ring = sim.ring
    ws = [w for w in getattr(sim, "wrestlers", ()) if getattr(w, "role", "active") == "active"]
    # 1. Strict in-ring rope containment (prevents boots/torsos extending beyond side/top/bottom ropes!)
    for w in ws:
        if not getattr(w, "outside_ring", False) and str(getattr(w, "state", "")) not in ("cage_climb", "cage_top", "top_rope"):
            w.y = max(ring.min_y + 10.0, min(ring.max_y - 10.0, float(w.y)))
            lx, rx = ring.bounds_at_y(w.y)
            margin_x = 26.0
            if w.x < lx + margin_x:
                w.x = lx + margin_x
                if getattr(w, "vx", 0.0) < 0.0:
                    w.vx = 0.0
            elif w.x > rx - margin_x:
                w.x = rx - margin_x
                if getattr(w, "vx", 0.0) > 0.0:
                    w.vx = 0.0

    # 2. Solid body-to-body separation when standing (prevents overlapping through each other!)
    if len(ws) >= 2:
        a, b = ws[0], ws[1]
        if (
            not a.outside_ring and not b.outside_ring
            and str(a.state) in ("idle", "walk", "run", "block", "punch", "kick")
            and str(b.state) in ("idle", "walk", "run", "block", "punch", "kick")
            and not sim.match.is_busy(a) and not sim.match.is_busy(b)
        ):
            dx = b.x - a.x
            dy = b.y - a.y
            min_dx = 52.0
            if abs(dy) < 24.0 and abs(dx) < min_dx:
                push = (min_dx - abs(dx)) * 0.5
                sgn = 1.0 if dx >= 0.0 else -1.0
                a.x -= sgn * push
                b.x += sgn * push
                for w in (a, b):
                    lx, rx = ring.bounds_at_y(w.y)
                    w.x = max(lx + 26.0, min(rx - 26.0, w.x))

    # 3. Keep referee inside ropes too
    ref = getattr(sim, "ref", None)
    if ref is not None:
        ref.y = max(ring.min_y + 12.0, min(ring.max_y - 14.0, float(ref.y)))
        lx, rx = ring.bounds_at_y(ref.y)
        ref.x = max(lx + 28.0, min(rx - 28.0, float(ref.x)))


def _resolve_clip_and_phase(actor, sim, is_ref: bool) -> Tuple[str, float, bool]:
    """Return `(clip_key, phase_0_to_1, suppress_rotation)` synced to true move/stride progress."""
    if is_ref:
        st = str(getattr(actor, "state", "idle"))
        if st == "walk":
            return "walk", (float(getattr(actor, "anim_dist", 0.0)) / 92.0) % 1.0, True
        if st == "run":
            return "run", (float(getattr(actor, "anim_dist", 0.0)) / 128.0) % 1.0, True
        if st == "slap_down":
            p = max(0.0, min(0.999, 1.0 - float(getattr(actor, "slap_timer", 0.0)) / 0.42))
            return "slap_down", p, True
        return st, (float(getattr(actor, "anim_time", 0.0)) * 1.4) % 1.0, True

    st = str(getattr(actor, "state", "idle"))
    st_t = float(getattr(actor, "state_time", 0.0))
    anim_t = float(getattr(actor, "anim_time", 0.0))
    anim_d = float(getattr(actor, "anim_dist", 0.0))

    # 1. Check active paired throw/grapple interaction for lockstep 12-frame suplex / bodyslam!
    it = sim.match.interaction_for(actor) if getattr(sim, "match", None) is not None else None
    if it is not None and not it.done:
        if it.kind == "grapple" and getattr(it, "phase", "") == "tie":
            return "grapple", (anim_t * 1.8) % 1.0, True
        if it.kind == "grapple" and getattr(it, "phase", "") == "throw":
            mv = str(getattr(it, "move_name", "")).upper()
            dur = max(0.35, float(getattr(it, "dur", 0.85)))
            u = max(0.0, min(0.999, float(getattr(it, "timer", 0.0)) / dur))
            is_suplex = any(k in mv for k in ("SUPLEX", "DDT", "PILEDRIVER", "TOMBSTONE", "BACKDROP", "BRAINBUSTER"))
            is_atk = (getattr(it, "winner", None) is actor)
            if is_suplex:
                return ("suplex_atk" if is_atk else "suplex_vic"), u, True
            return ("bodyslam_atk" if is_atk else "bodyslam_vic"), u, True
        if it.kind == "pin":
            is_atk = (getattr(it, "actor", None) is actor)
            return ("pin_atk" if is_atk else "down"), (0.45 if is_atk else 0.85), True
        if it.kind == "submission":
            is_atk = (getattr(it, "actor", None) is actor)
            return ("sub_atk" if is_atk else "down"), (anim_t * 1.5) % 1.0, True

    # 2. Distance-locked locomotion (ZERO foot-sliding!)
    if st in ("walk", "walk_toward", "walk_away", "walk_back"):
        return "walk", (anim_d / 96.0) % 1.0, True
    if st in ("run", "rope_run", "rope_rebound"):
        return "run", (anim_d / 138.0) % 1.0, True
    if st == "idle":
        return "idle", (anim_t * 1.15) % 1.0, True

    # 3. Strikes — synced to exact strike duration & live_strike_id!
    if st in ("punch", "kick", "clothesline", "dropkick", "stomp", "elbow_drop", "leg_drop", "knee_drop", "fist_drop"):
        lid = str(getattr(actor, "live_strike_id", "") or "")
        clip_map = {
            "jab": "punch", "straight_punch": "punch2", "right_hook": "punch3", "left_hook": "punch3",
            "backhand_chop": "chop", "forearm_smash": "forearm", "uppercut": "uppercut",
            "overhead_club": "forearm", "open_hand_slap": "chop",
            "front_kick": "front_kick", "low_kick": "low_kick", "side_kick": "front_kick",
            "big_boot": "kick", "superkick": "kick", "roundhouse_kick": "kick",
            "running_lariat": "clothesline", "running_big_boot": "kick",
            "flying_forearm": "clothesline", "dropkick": "dropkick", "running_spear": "spear",
            "standing_stomp": "stomp",
        }
        clip = clip_map.get(lid)
        if clip is None:
            if st == "punch":
                combo = int(getattr(actor, "combo_step", 0))
                clip = ("punch", "punch2", "punch3")[combo % 3]
            elif st == "elbow_drop":
                clip = "elbow_drop"
            elif st in ("leg_drop", "dropkick"):
                clip = "dropkick"
            elif st in ("stomp", "knee_drop"):
                clip = "stomp"
            elif st == "fist_drop":
                clip = "punch3"
            else:
                clip = st
        dur = max(0.22, float(getattr(actor, "attack_dur", 0.36)))
        return clip, max(0.0, min(0.999, st_t / dur)), True

    # 4. Reactions, falls, ground, get-up, block, taunt
    if st == "block":
        return "block", 0.6, True
    if st == "hit":
        dur = max(0.18, float(getattr(actor, "hit_stun_dur", 0.28)))
        return ("body_hit" if int(anim_t * 10) % 2 == 0 else "hit"), max(0.0, min(0.999, st_t / dur)), True
    if st in ("dizzy", "corner_stun"):
        return "dizzy", (anim_t * 1.4) % 1.0, True
    if st == "fall":
        return "fall", max(0.0, min(0.999, st_t / 0.55)), True
    if st in ("down", "floor_flat"):
        return "down", max(0.0, min(0.999, st_t / 0.45)), True
    if st == "getup":
        dur = max(0.45, float(getattr(actor, "getup_dur", 0.72)))
        return "getup", max(0.0, min(0.999, st_t / dur)), True
    if st in ("dive", "top_rope"):
        return "dropkick", max(0.0, min(0.999, st_t / 0.55)), False
    if st in ("taunt", "celebrate"):
        return st, (anim_t * 1.2) % 1.0, True
    return "idle", (anim_t * 1.15) % 1.0, True


def _get_rotated(surf: pygame.Surface, deg: int) -> pygame.Surface:
    q = (int(round(deg / 5.0)) * 5) % 360
    if q == 0:
        return surf
    key = (id(surf), q)
    cached = _ROT_CACHE.get(key)
    if cached is not None:
        return cached
    if len(_ROT_CACHE) > 256:
        _ROT_CACHE.clear()
    rot = pygame.transform.rotozoom(surf, -q, 1.0)
    _ROT_CACHE[key] = rot
    return rot


def draw_hd_actors(screen: pygame.Surface, sim, ox: int = 0, oy: int = 0) -> None:
    """Draw smooth phase-synced native 1280x720 HD Hogan, Vader, and Referee."""
    cam = sim.camera
    ring = sim.ring

    drawables = []
    for w in getattr(sim, "wrestlers", ()):
        if getattr(w, "role", "active") == "eliminated" and str(w.state) == "walk_off":
            continue
        drawables.append((float(w.y), False, w))
    ref = getattr(sim, "ref", None)
    if ref is not None:
        drawables.append((float(ref.y), True, ref))
    drawables.sort(key=lambda item: item[0])

    for _wy, is_ref, actor in drawables:
        cid = "referee" if is_ref else str(getattr(actor, "roster_id", "hogan"))
        sheet = load_hd_sheet(cid)
        if sheet is None:
            continue

        clip_k, phase, no_rot = _resolve_clip_and_phase(actor, sim, is_ref)
        fac = "R" if str(getattr(actor, "facing", "R")) == "R" else "L"
        frames = sheet.get(clip_k, sheet["idle"])[fac]
        idx = int(max(0.0, min(0.9999, phase)) * len(frames))
        base_surf, foot_x = frames[idx]

        ax = float(getattr(actor, "x", 640.0))
        ay = float(getattr(actor, "y", 360.0))
        az = float(getattr(actor, "z", 0.0))
        out_ring = bool(getattr(actor, "outside_ring", False))
        mat_oy = 0.0 if (out_ring or getattr(sim, "reduced_motion", False)) else float(getattr(ring, "mat_bounce", 0.0))
        sx, sy = cam.world_to_screen(ax, ay + mat_oy)
        sx = int(round(sx)) + ox
        sy = int(round(sy)) + oy
        z_px = int(round(az * cam.zoom))

        depth_sc = float(ring.y_depth_scale(ay, outside_ring=out_ring)) * float(cam.zoom) * 0.96

        # Grounded elliptical shadow
        sh_w = max(28, int(round((112 if not is_ref else 84) * depth_sc * max(0.55, 1.0 - az / 280.0))))
        sh_h = max(10, int(round(28 * depth_sc * max(0.55, 1.0 - az / 280.0))))
        sh_surf = pygame.Surface((sh_w, sh_h), pygame.SRCALPHA)
        pygame.draw.ellipse(sh_surf, (8, 12, 24, 125), (0, 0, sh_w, sh_h))
        screen.blit(sh_surf, (sx - sh_w // 2, sy - sh_h // 2 + 2))

        if not is_ref and getattr(actor, "control", "") == "P1":
            pygame.draw.ellipse(screen, (255, 214, 68), (sx - sh_w // 2 - 4, sy - sh_h // 2, sh_w + 8, sh_h + 4), 2)

        nw = max(8, int(round(base_surf.get_width() * depth_sc)))
        nh = max(8, int(round(base_surf.get_height() * depth_sc)))
        frame = pygame.transform.smoothscale(base_surf, (nw, nh)) if abs(depth_sc - 1.0) > 0.015 else base_surf
        fx_s = int(round(foot_x * depth_sc))

        ang = 0 if no_rot else (int(round(float(getattr(actor, "pose_angle", 0.0)))) % 360)
        if ang != 0:
            frame = _get_rotated(frame, ang)

        if float(getattr(actor, "hit_flash", 0.0)) > 0.0:
            fl = frame.copy()
            fl.fill((120, 108, 78, 0), special_flags=pygame.BLEND_RGB_ADD)
            frame = fl

        if ang != 0:
            dx = sx - frame.get_width() // 2
            dy = sy - frame.get_height() // 2 - int(round(88 * depth_sc)) - z_px
        else:
            dx = sx - fx_s
            dy = sy - frame.get_height() + 6 - z_px

        screen.blit(frame, (dx, dy))

        if not is_ref and str(getattr(actor, "state", "")) in ("dizzy", "corner_stun"):
            anim_t = float(getattr(actor, "anim_time", 0.0))
            for k in range(3):
                a_st = anim_t * 5.0 + k * (2.0 * math.pi / 3.0)
                stx = sx + int(math.cos(a_st) * 32 * depth_sc)
                sty = dy + 14 + int(math.sin(a_st) * 8 * depth_sc)
                pygame.draw.circle(screen, (255, 224, 72), (stx, sty), 5)
                pygame.draw.circle(screen, (255, 255, 255), (stx, sty), 2)
