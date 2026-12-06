"""Production Hybrid HD-2D Billboard Renderer for Empire Sports Pro Wrestling.

Renders ALL 28 legends, the Referee, and ALL 8 match modes (Regular, Steel Cage,
Hell in a Cell, Tag Team, Last Man Standing, Tables, Falls Count Anywhere, 20-Man
Royal Rumble) as crisp 8-direction HD-2D billboards inside the GPU ModernGL 3D Arena:
  - Lazy per-wrestler sprite loading (fast match startup, works in frozen PyInstaller `.exe`)
  - 100% Move Coverage: all 23 STRIKE_LIBRARY strikes, all 75 MOVE_DEFS throws & 59 finishers,
    all 8 submissions, perpendicular lateral-press pins, pull-ups, ground drops, dive & cage climb
  - Full Tag Team apron partners + Royal Rumble over-the-top-rope falling-out arcs!
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pygame

from move_engine import evaluate_move_frame
from moves import MOVE_DEFS
from render3d import move_poses as MP, ring_spec as RS, sim_bridge as SB, strike_library as SL
from sim_style import to_3d_facing, to_inches

ALL_STRIKE_SET = set(SL.STRIKE_LIBRARY.keys())


def _hybrid_root() -> Path:
    try:
        from app_paths import get_resource_root
        return Path(get_resource_root()) / "build" / "hybrid_hd2d"
    except Exception:
        return Path(__file__).resolve().parents[2] / "build" / "hybrid_hd2d"


def _atlas_root() -> Path:
    try:
        from app_paths import get_resource_root
        return Path(get_resource_root()) / "build" / "hybrid_hd2d_atlas"
    except Exception:
        return Path(__file__).resolve().parents[2] / "build" / "hybrid_hd2d_atlas"


class HybridSpriteBank:
    """Instant single-atlas lazy-loading O(N) 8-direction HD-2D sprite bank for all 28 legends + Referee."""

    def __init__(self) -> None:
        self.root = _hybrid_root()
        self.atlas_root = _atlas_root()
        self.solo: Dict[str, Optional[dict]] = {}
        self.paired: Dict[str, Optional[dict]] = {}

    def ensure_loaded(self, cid: str) -> Optional[dict]:
        if cid in self.solo:
            return self.solo[cid]
        # Fast path: single packed PNG atlas (<0.15s per legend, zero Windows 'Not Responding' freeze!)
        ameta = self.atlas_root / f"{cid}_meta.json"
        if ameta.exists():
            meta = json.loads(ameta.read_text(encoding="utf-8"))
            atlas = pygame.image.load(str(self.atlas_root / meta["atlas"])).convert_alpha()
            clips = {}
            for ck, dmap in meta["clips"].items():
                clips[ck] = {}
                for dk, flist in dmap.items():
                    clips[ck][int(dk)] = [
                        (atlas.subsurface(pygame.Rect(f["r"])), float(f["ax"]), float(f["drop"]))
                        for f in flist
                    ]
            entry = {
                "n_dirs": int(meta["n_dirs"]),
                "in_per_px": float(meta["in_per_px"]),
                "clips": clips,
                "_atlas": atlas,
            }
            self.solo[cid] = entry
            return entry

        # Fallback: loose PNG directory
        d = self.root / cid
        mp = d / "meta.json"
        if not mp.exists():
            self.solo[cid] = None
            return None
        meta = json.loads(mp.read_text(encoding="utf-8"))
        clips = {}
        for ck, dmap in meta["clips"].items():
            clips[ck] = {}
            for dk, flist in dmap.items():
                clips[ck][int(dk)] = [
                    (pygame.image.load(str(d / f["file"])).convert_alpha(), float(f["ax"]), float(f["drop"]))
                    for f in flist
                ]
        entry = {
            "n_dirs": int(meta["n_dirs"]),
            "in_per_px": float(meta["in_per_px"]),
            "clips": clips,
        }
        self.solo[cid] = entry
        return entry

    def ensure_paired(self, a: str, b: str) -> Optional[dict]:
        key = f"{a}_{b}"
        if key in self.paired:
            return self.paired[key]
        ameta = self.atlas_root / f"paired_{a}_{b}_meta.json"
        if ameta.exists():
            meta = json.loads(ameta.read_text(encoding="utf-8"))
            atlas = pygame.image.load(str(self.atlas_root / meta["atlas"])).convert_alpha()
            clips = {}
            for ck, flist in meta["clips"].items():
                clips[ck] = [
                    (atlas.subsurface(pygame.Rect(f["r"])), float(f["ax"]), float(f["drop"]))
                    for f in flist
                ]
            entry = {"in_per_px": float(meta["in_per_px"]), "clips": clips, "_atlas": atlas}
            self.paired[key] = entry
            return entry

        d = self.root / f"paired_{a}_{b}"
        mp = d / "meta.json"
        if not mp.exists():
            self.paired[key] = None
            return None
        meta = json.loads(mp.read_text(encoding="utf-8"))
        clips = {}
        for ck, flist in meta["clips"].items():
            clips[ck] = [
                (pygame.image.load(str(d / f["file"])).convert_alpha(), float(f["ax"]), float(f["drop"]))
                for f in flist
            ]
        entry = {"in_per_px": float(meta["in_per_px"]), "clips": clips}
        self.paired[key] = entry
        return entry

    def has_legend(self, cid: str) -> bool:
        return (self.atlas_root / f"{cid}_meta.json").exists() or (self.root / cid / "meta.json").exists()

    def solo_billboard(
        self, cid: str, clip: str, phase: float, facing_3d: float, cam,
        foot: Tuple[float, float, float], floor_z: float,
    ) -> Optional[dict]:
        bank = self.ensure_loaded(cid)
        if bank is None:
            return None
        cam_right_ang = math.radians(cam.azimuth_deg + 90.0)
        rel = (facing_3d - cam_right_ang) % (2.0 * math.pi)
        n_dirs = bank["n_dirs"]
        d_idx = int(round(rel / (2.0 * math.pi) * n_dirs)) % n_dirs
        cdict = bank["clips"].get(clip) or bank["clips"]["idle"]
        frames = cdict[d_idx]
        idx = int(max(0.0, min(0.9999, phase)) * len(frames))
        surf, ax, drop = frames[idx]
        return {
            "surf": surf,
            "foot": foot,
            "floor_z": floor_z,
            "anchor_px": ax,
            "anchor_drop_px": drop,
            "in_per_px": bank["in_per_px"],
            "flip": False,
            "shadow": (17.0, 9.5) if cid != "referee" else (12.0, 7.0),
        }

    def paired_billboard(
        self, a: str, b: str, pkey: str, phase: float, flip: bool,
        foot: Tuple[float, float, float], floor_z: float,
    ) -> Optional[dict]:
        bank = self.ensure_paired(a, b)
        if bank is None or pkey not in bank["clips"]:
            return None
        frames = bank["clips"][pkey]
        idx = int(max(0.0, min(0.9999, phase)) * len(frames))
        surf, ax, drop = frames[idx]
        return {
            "surf": surf,
            "foot": foot,
            "floor_z": floor_z,
            "anchor_px": ax,
            "anchor_drop_px": drop,
            "in_per_px": bank["in_per_px"],
            "flip": flip,
            "shadow": (28.0, 12.0),
        }


_GLOBAL_BANK: Optional[HybridSpriteBank] = None


def get_bank() -> HybridSpriteBank:
    global _GLOBAL_BANK
    if _GLOBAL_BANK is None:
        _GLOBAL_BANK = HybridSpriteBank()
    return _GLOBAL_BANK


def resolve_submission_clips(move_name: str) -> Tuple[str, str]:
    n = (move_name or "").upper()
    if "SHARP" in n:
        return "sub_sharp_atk", "sub_sharp_vic"
    if "FIGURE" in n:
        return "sub_fig4_atk", "sub_fig4_vic"
    if any(k in n for k in ("SLEEPER", "MILLION", "COBRA", "CHOKE", "MANDIBLE")):
        return "sub_sleeper_atk", "sub_sleeper_vic"
    return "sub_crab_atk", "sub_crab_vic"


def resolve_throw_clips(move_name: str, progress: float, vic_z_in: float = 0.0) -> Tuple[str, str, float]:
    eval_name = move_name if move_name in MOVE_DEFS else "BODY SLAM"
    p = max(0.0, min(1.0, float(progress)))
    mf = evaluate_move_frame(eval_name, p)
    ac = MP.classify(mf.atk_pose, "atk")
    vc = MP.classify(mf.vic_pose, "vic")
    if ac.endswith("_fallback") or ac == "atk_stance":
        ac = "idle"
    elif ac == "atk_run":
        ac = "run"
    elif ac == "atk_lift" and vic_z_in > 24.0:
        ac = "atk_lift_hi"
    if vc.endswith("_fallback"):
        vc = "vic_upright"
    if vc == "vic_perch":
        vc = "vic_seated"
    if vc == "vic_arc":
        fam = MP.move_family(eval_name)
        vc = "vic_arc_over" if fam == "over" else ("vic_arc_face" if fam == "facefirst" else "vic_arc_slam")
    return ac, vc, p


def resolve_solo_clip_and_phase(w, is_ref: bool = False) -> Tuple[str, float]:
    st = str(getattr(w, "state", "idle"))
    st_t = float(getattr(w, "state_time", 0.0))
    anim_t = float(getattr(w, "anim_time", 0.0))
    anim_d = float(getattr(w, "anim_dist", 0.0))

    if is_ref:
        if st == "walk":
            return "walk", (anim_d / 96.0) % 1.0
        if st == "run":
            return "run", (anim_d / 132.0) % 1.0
        if st == "slap_down":
            return "slap_down", max(0.0, min(0.999, 1.0 - float(getattr(w, "slap_timer", 0.0)) / 0.42))
        if st in ("kneel", "slap_up", "sub_check", "count_out", "rope_break", "bell", "victory", "hit"):
            return st, (anim_t * 1.4) % 1.0
        return "idle", (anim_t * 1.2) % 1.0

    if st in ("walk", "walk_toward", "walk_away", "walk_back"):
        return "walk", (anim_d / 96.0) % 1.0
    if st in ("run", "rope_run", "rope_rebound"):
        return "run", (anim_d / 138.0) % 1.0
    if st == "idle":
        return "idle", (anim_t * 1.15) % 1.0
    if st in ("punch", "kick", "clothesline", "dropkick", "stomp"):
        lid = str(getattr(w, "live_strike_id", "") or "")
        if lid in ALL_STRIKE_SET:
            ck = lid
        elif st == "punch":
            ck = ("jab", "straight_punch", "right_hook")[int(getattr(w, "combo_step", 0)) % 3]
        elif st == "kick":
            ck = "big_boot"
        elif st == "clothesline":
            ck = "running_lariat"
        elif st == "dropkick":
            ck = "dropkick"
        else:
            ck = "standing_stomp"
        dur = max(0.20, float(getattr(w, "attack_dur", 0.36)))
        return ck, max(0.0, min(0.999, st_t / dur))

    if st in ("elbow_drop", "leg_drop", "knee_drop", "fist_drop"):
        return st, max(0.0, min(0.999, st_t / 0.45))
    if st == "block":
        return "block", 0.5
    if st == "rope_brace":
        return "rope_brace", 0.5
    if st in ("dizzy", "corner_stun"):
        return "dizzy", (anim_t * 1.5) % 1.0
    if st == "hit":
        ck = "body_hit" if str(getattr(w, "hit_zone", "")) == "body" else "hit"
        dur = max(0.18, float(getattr(w, "hit_stun_dur", 0.28)))
        return ck, max(0.0, min(0.999, st_t / dur))
    if st == "fall":
        return "fall", max(0.0, min(0.999, st_t / 0.52))
    if st in ("down", "floor_flat"):
        return "down", max(0.0, min(0.999, st_t / 0.40))
    if st == "getup":
        dur = max(0.45, float(getattr(w, "getup_dur", 0.68)))
        return "getup", max(0.0, min(0.999, st_t / dur))
    if st in ("dive", "top_rope"):
        return "dive", 0.5
    if st in ("cage_climb", "cage_top"):
        return "cage_climb", (anim_t * 2.2) % 1.0
    if st in ("taunt", "celebrate"):
        return "taunt", (anim_t * 1.3) % 1.0
    if st in ("grapple", "pull_atk", "pull_vic", "pin_atk", "pin_vic", "sub_atk", "sub_vic"):
        return "tie_solo", (anim_t * 1.4) % 1.0
    return "idle", (anim_t * 1.15) % 1.0


def billboards_for(sim, cam, bank: Optional[HybridSpriteBank] = None) -> List[dict]:
    """Build GPU 3D billboard list for all active wrestlers, paired moves & referee."""
    if bank is None:
        bank = get_bank()
    out: List[dict] = []
    handled = set()

    # 1. Paired interactions (Lock-Up, 75 Throws/Finishers, 8 Submissions, Perpendicular Pin, Pull-Up)
    for it in getattr(sim.match, "interactions", ()):
        if it.done:
            continue
        parts = list(it.participants())
        if len(parts) < 2:
            continue
        p_a, p_b = parts[0], parts[1]

        if it.kind == "grapple" and getattr(it, "phase", "") == "tie":
            ids = {p_a.roster_id, p_b.roster_id}
            if ids == {"hogan", "vader"}:
                outside = bool(p_a.outside_ring and p_b.outside_ring)
                floor = 0.0 if outside else float(RS.MAT_H)
                mx, my, _ = to_inches((p_a.x + p_b.x) * 0.5, (p_a.y + p_b.y) * 0.5)
                az = math.radians(cam.azimuth_deg)
                rx, ry = -math.sin(az), math.cos(az)
                h_w = p_a if p_a.roster_id == "hogan" else p_b
                v_w = p_b if h_w is p_a else p_a
                hx, hy, _ = to_inches(h_w.x, h_w.y)
                vx, vy, _ = to_inches(v_w.x, v_w.y)
                flip = ((vx - hx) * rx + (vy - hy) * ry) < 0.0
                bb = bank.paired_billboard("hogan", "vader", "tie", (float(getattr(it, "timer", 0.0)) * 1.6) % 1.0, flip, (mx, my, floor), floor)
                if bb is not None:
                    out.append(bb)
                    handled.add(id(p_a))
                    handled.add(id(p_b))
                    continue
            # Clean chest-to-chest O(N) tie-up for any of the 28x28 matchups!
            ph = (float(getattr(it, "timer", 0.0)) * 1.6) % 1.0
            for w_t, o_t in ((p_a, p_b), (p_b, p_a)):
                wf = 0.0 if w_t.outside_ring else float(RS.MAT_H)
                wx, wy, _ = to_inches(w_t.x, w_t.y)
                ang = to_3d_facing(math.atan2(o_t.y - w_t.y, o_t.x - w_t.x))
                bb = bank.solo_billboard(w_t.roster_id, "tie_solo", ph, ang, cam, (wx, wy, wf), wf)
                if bb is not None:
                    out.append(bb)
            handled.add(id(p_a))
            handled.add(id(p_b))
            continue

        if it.kind == "grapple" and getattr(it, "phase", "") == "throw":
            win = getattr(it, "winner", p_a)
            los = getattr(it, "loser", p_b)
            mv = str(getattr(it, "move_name", "BODY SLAM"))
            mdef = MOVE_DEFS.get(mv, MOVE_DEFS["BODY SLAM"])
            p = max(0.0, min(1.0, float(getattr(it, "timer", 0.0)) / max(0.25, float(mdef["dur"]))))
            wx, wy, wz = to_inches(win.x, win.y, float(getattr(win, "z", 0.0)))
            lx, ly, lz = to_inches(los.x, los.y, float(getattr(los, "z", 0.0)))
            ac, vc, vp = resolve_throw_clips(mv, p, vic_z_in=lz)
            wf = 0.0 if win.outside_ring else float(RS.MAT_H)
            lf = 0.0 if los.outside_ring else float(RS.MAT_H)
            b_atk = bank.solo_billboard(win.roster_id, ac, vp, to_3d_facing(win.facing_angle), cam, (wx, wy, wf + wz), wf)
            b_vic = bank.solo_billboard(los.roster_id, vc, vp, to_3d_facing(los.facing_angle), cam, (lx, ly, lf + lz), lf)
            if b_atk:
                out.append(b_atk)
            if b_vic:
                out.append(b_vic)
            handled.add(id(win))
            handled.add(id(los))
            continue

        if it.kind == "submission":
            atk = getattr(it, "actor", p_a)
            vic = getattr(it, "victim", p_b)
            mv = str(getattr(it, "move_name", "BOSTON CRAB"))
            ac, vc = resolve_submission_clips(mv)
            ph = (float(getattr(it, "timer", 0.0)) * 1.4) % 1.0
            ax, ay, _ = to_inches(atk.x, atk.y)
            vx, vy, _ = to_inches(vic.x, vic.y)
            af = 0.0 if atk.outside_ring else float(RS.MAT_H)
            vf = 0.0 if vic.outside_ring else float(RS.MAT_H)
            b_atk = bank.solo_billboard(atk.roster_id, ac, ph, to_3d_facing(atk.facing_angle), cam, (ax, ay, af), af)
            b_vic = bank.solo_billboard(vic.roster_id, vc, ph, to_3d_facing(vic.facing_angle), cam, (vx, vy, vf), vf)
            if b_atk:
                out.append(b_atk)
            if b_vic:
                out.append(b_vic)
            handled.add(id(atk))
            handled.add(id(vic))
            continue

        if it.kind == "pin":
            # Classic TV perpendicular lateral-press pin: pinner crosses 90 deg perpendicular over victim's chest!
            atk = getattr(it, "actor", p_a)
            vic = getattr(it, "victim", p_b)
            vx, vy, _ = to_inches(vic.x, vic.y)
            vf = 0.0 if vic.outside_ring else float(RS.MAT_H)
            vic_f3d = to_3d_facing(vic.facing_angle)
            perp_f3d = vic_f3d + math.pi * 0.5
            # Slight lateral offset along the perpendicular normal so pinner drapes across chest cleanly
            px_off = -math.cos(perp_f3d) * 7.0
            py_off = -math.sin(perp_f3d) * 7.0
            b_vic = bank.solo_billboard(vic.roster_id, "pin_vic", 0.5, vic_f3d, cam, (vx, vy, vf), vf)
            b_atk = bank.solo_billboard(atk.roster_id, "pin_atk", 0.5, perp_f3d, cam, (vx + px_off, vy + py_off, vf + 3.0), vf)
            if b_vic:
                out.append(b_vic)
            if b_atk:
                out.append(b_atk)
            handled.add(id(atk))
            handled.add(id(vic))
            continue

        if it.kind == "pull_up":
            atk = getattr(it, "actor", p_a)
            vic = getattr(it, "victim", p_b)
            ph = max(0.0, min(0.999, float(getattr(it, "timer", 0.0)) / 0.45))
            ax, ay, _ = to_inches(atk.x, atk.y)
            vx, vy, _ = to_inches(vic.x, vic.y)
            af = 0.0 if atk.outside_ring else float(RS.MAT_H)
            vf = 0.0 if vic.outside_ring else float(RS.MAT_H)
            b_atk = bank.solo_billboard(atk.roster_id, "pull_atk", ph, to_3d_facing(atk.facing_angle), cam, (ax, ay, af), af)
            b_vic = bank.solo_billboard(vic.roster_id, "pull_vic", ph, to_3d_facing(vic.facing_angle), cam, (vx, vy, vf), vf)
            if b_atk:
                out.append(b_atk)
            if b_vic:
                out.append(b_vic)
            handled.add(id(atk))
            handled.add(id(vic))
            continue

    # 2. Solo 8-direction billboards (including Tag Team apron partners & Royal Rumble falling-out arcs!)
    for w in getattr(sim, "wrestlers", ()):
        if id(w) in handled:
            continue
        role = getattr(w, "role", "active")
        falling_out = (role == "eliminated" and str(getattr(w, "state", "")) in ("fall", "down", "getup") and w.outside_ring)
        if role not in ("active", "apron", "entering") and not falling_out:
            continue
        outside = bool(getattr(w, "outside_ring", False))
        floor = 0.0 if outside else float(RS.MAT_H)
        wx, wy, wz = to_inches(w.x, w.y, SB.shown_z(w))
        ck, ph = resolve_solo_clip_and_phase(w, is_ref=False)
        bb = bank.solo_billboard(w.roster_id, ck, ph, to_3d_facing(w.facing_angle), cam, (wx, wy, floor + wz), floor)
        if bb is not None:
            out.append(bb)

    # 3. Referee 8-direction billboard (omitted in Royal Rumble where there are no pinfalls!)
    if str(getattr(sim, "match_mode", "")) != "ROYAL RUMBLE":
        ref = getattr(sim, "ref", None)
        if ref is not None:
            rx, ry, _ = to_inches(ref.x, ref.y)
            act = [w for w in sim.wrestlers if w.role == "active"]
            fa = math.atan2(act[0].y - ref.y, act[0].x - ref.x) if act else 0.0
            ck, ph = resolve_solo_clip_and_phase(ref, is_ref=True)
            bb = bank.solo_billboard("referee", ck, ph, to_3d_facing(fa), cam, (rx, ry, float(RS.MAT_H)), float(RS.MAT_H))
            if bb is not None:
                out.append(bb)

    return out
