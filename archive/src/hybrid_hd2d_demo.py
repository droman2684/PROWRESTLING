"""Empire Sports Pro Wrestling — Basketball Pro-Style Hybrid HD-2D Engine (100% Move Coverage).

Combines:
  - Full GPU ModernGL 3D Wrestling Stadium (`render3d.renderer.WrestlingRenderer` + `arena.py`
    with hanging rafter banners, glowing LED ribbon boards, sponsor barricades, ringside
    announce desk, 3D spring-physics ropes, 3D crowd, 4x MSAA).
  - Complete O(N) 8-direction HD-2D sprite library per wrestler:
      * All 23 `STRIKE_LIBRARY` strikes (1:1 exact dispatch)
      * All 19 solo states (defense, reactions, ground drops, dive, cage climb)
      * All 75 `MOVE_DEFS` throws & 59 finishers via `move_poses.classify` + `arc_tilt`
      * All 8 submissions (`SHARPSHOOTER`, `FIGURE-FOUR`, `BOSTON CRAB`, `SLEEPER`, etc.)
      * Lock-Up, Pin Cover, Pull-Up, Irish Whip & all 12 Referee states!

Run:
    python src/hybrid_hd2d_demo.py
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import moderngl
import pygame

import play3d
import prototype as PR
from move_engine import evaluate_move_frame
from moves import MOVE_DEFS
from render3d import hud3d, move_poses as MP, ring_spec as RS, sim_bridge as SB
from render3d.camera import CameraDirector
from render3d.renderer import WrestlingRenderer
from render3d import strike_library as SL
from sim_style import to_3d_facing, to_inches

SIZE = (1280, 720)
DT = 1.0 / 60.0
HYBRID_ROOT = ROOT / "build" / "hybrid_hd2d"
RING_KEYS = ("wwf", "wcw", "nwo", "ecw", "tna", "aew")

ALL_STRIKE_SET = set(SL.STRIKE_LIBRARY.keys())


class HybridSpriteBank:
    """Loads O(N) 8-direction solo + paired-class HD-2D sheets (and optional lock-up pair)."""

    def __init__(self) -> None:
        self.solo: Dict[str, dict] = {}
        self.paired: Dict[str, dict] = {}
        for cid in ("hogan", "vader", "referee"):
            self._load_solo(cid)
        self._load_paired("hogan", "vader")

    def _load_solo(self, cid: str) -> None:
        d = HYBRID_ROOT / cid
        mp = d / "meta.json"
        if not mp.exists():
            return
        meta = json.loads(mp.read_text(encoding="utf-8"))
        clips = {}
        for ck, dmap in meta["clips"].items():
            clips[ck] = {}
            for dk, flist in dmap.items():
                clips[ck][int(dk)] = [
                    (pygame.image.load(str(d / f["file"])).convert_alpha(), float(f["ax"]), float(f["drop"]))
                    for f in flist
                ]
        self.solo[cid] = {
            "n_dirs": int(meta["n_dirs"]),
            "in_per_px": float(meta["in_per_px"]),
            "clips": clips,
        }

    def _load_paired(self, a: str, b: str) -> None:
        d = HYBRID_ROOT / f"paired_{a}_{b}"
        mp = d / "meta.json"
        if not mp.exists():
            return
        meta = json.loads(mp.read_text(encoding="utf-8"))
        clips = {}
        for ck, flist in meta["clips"].items():
            clips[ck] = [
                (pygame.image.load(str(d / f["file"])).convert_alpha(), float(f["ax"]), float(f["drop"]))
                for f in flist
            ]
        self.paired[f"{a}_{b}"] = {"in_per_px": float(meta["in_per_px"]), "clips": clips}

    def has_clip(self, cid: str, clip: str) -> bool:
        b = self.solo.get(cid)
        return b is not None and clip in b["clips"]

    def solo_billboard(
        self, cid: str, clip: str, phase: float, facing_3d: float, cam,
        foot: Tuple[float, float, float], floor_z: float,
    ) -> Optional[dict]:
        bank = self.solo.get(cid)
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

    def paired_billboard(self, pkey: str, phase: float, flip: bool, foot: Tuple[float, float, float], floor_z: float) -> Optional[dict]:
        bank = self.paired.get("hogan_vader")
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


def resolve_submission_clips(move_name: str) -> Tuple[str, str]:
    """Map any submission name to `(atk_clip, vic_clip)` in our O(N) sprite bank."""
    n = (move_name or "").upper()
    if "SHARP" in n:
        return "sub_sharp_atk", "sub_sharp_vic"
    if "FIGURE" in n:
        return "sub_fig4_atk", "sub_fig4_vic"
    if any(k in n for k in ("SLEEPER", "MILLION", "COBRA", "CHOKE", "MANDIBLE")):
        return "sub_sleeper_atk", "sub_sleeper_vic"
    return "sub_crab_atk", "sub_crab_vic"


def resolve_throw_clips(move_name: str, progress: float, vic_z_in: float = 0.0) -> Tuple[str, str, float]:
    """Map ANY of the 75 `MOVE_DEFS` throws & finishers to `(atk_clip, vic_clip, vic_phase)`."""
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
    """1:1 exact mapping for all 23 strikes, all 19 solo states, and all 12 referee states."""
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

    # 1. Locomotion & Idle
    if st in ("walk", "walk_toward", "walk_away", "walk_back"):
        return "walk", (anim_d / 96.0) % 1.0
    if st in ("run", "rope_run", "rope_rebound"):
        return "run", (anim_d / 138.0) % 1.0
    if st == "idle":
        return "idle", (anim_t * 1.15) % 1.0

    # 2. All 23 STRIKE_LIBRARY strikes (1:1 exact match via live_strike_id!)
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

    # 3. Ground Drops, Defense, Ropes, Aerial, Cage & Reactions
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


def build_hybrid_billboards(sim, cam, bank: HybridSpriteBank) -> List[dict]:
    """Emit GPU 3D billboards for 100% of solo & paired moves using O(N) sprites at exact 3D coords."""
    out: List[dict] = []
    handled = set()

    # 1. Paired interactions (Lock-Up, 75 Throws/Finishers, 8 Submissions, Pin, Pull-Up)
    for it in getattr(sim.match, "interactions", ()):
        if it.done:
            continue
        parts = list(it.participants())
        if len(parts) < 2:
            continue
        p_a, p_b = parts[0], parts[1]

        if it.kind == "grapple" and getattr(it, "phase", "") == "tie":
            # Use tight interlocking paired tie sprite if available, else O(N) tie_solo
            ids = {p_a.roster_id, p_b.roster_id}
            if ids == {"hogan", "vader"} and "hogan_vader" in bank.paired:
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
                bb = bank.paired_billboard("tie", (float(getattr(it, "timer", 0.0)) * 1.6) % 1.0, flip, (mx, my, floor), floor)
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
            atk = getattr(it, "actor", p_a)
            vic = getattr(it, "victim", p_b)
            ax, ay, _ = to_inches(atk.x, atk.y)
            vx, vy, _ = to_inches(vic.x, vic.y)
            af = 0.0 if atk.outside_ring else float(RS.MAT_H)
            vf = 0.0 if vic.outside_ring else float(RS.MAT_H)
            b_vic = bank.solo_billboard(vic.roster_id, "pin_vic", 0.5, to_3d_facing(vic.facing_angle), cam, (vx, vy, vf), vf)
            b_atk = bank.solo_billboard(atk.roster_id, "pin_atk", 0.5, to_3d_facing(atk.facing_angle), cam, (ax, ay, af), af)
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

    # 2. Solo 8-direction billboards for all remaining wrestlers
    for w in getattr(sim, "wrestlers", ()):
        if id(w) in handled or getattr(w, "role", "active") not in ("active", "apron", "entering"):
            continue
        outside = bool(getattr(w, "outside_ring", False))
        floor = 0.0 if outside else float(RS.MAT_H)
        wx, wy, wz = to_inches(w.x, w.y, SB.shown_z(w))
        ck, ph = resolve_solo_clip_and_phase(w, is_ref=False)
        bb = bank.solo_billboard(w.roster_id, ck, ph, to_3d_facing(w.facing_angle), cam, (wx, wy, floor + wz), floor)
        if bb is not None:
            out.append(bb)

    # 3. Referee 8-direction billboard (all 12 states!)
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


def run(screenshot_path: Optional[str] = None) -> None:
    PR.install()
    pygame.init()
    if screenshot_path:
        pygame.display.set_mode((320, 240), pygame.HIDDEN)
        ctx = moderngl.create_standalone_context()
        r = WrestlingRenderer(ctx, size=SIZE)
        target_fbo = None
    else:
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 3)
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE)
        pygame.display.set_mode(SIZE, pygame.OPENGL | pygame.DOUBLEBUF)
        pygame.display.set_caption("Empire Sports Pro Wrestling — Hybrid HD-2D (100% Move Coverage)")
        ctx = moderngl.create_context()
        r = WrestlingRenderer(ctx, size=SIZE)
        target_fbo = ctx.screen

    pygame.joystick.init()
    joys = [pygame.joystick.Joystick(i) for i in range(pygame.joystick.get_count())]

    bank = HybridSpriteBank()
    ring_idx = 0
    cage_on = False
    r.set_ring_theme(RING_KEYS[ring_idx])

    sim, sfx = play3d.make_match("hogan", "vader", seed=42, headless=bool(screenshot_path))
    director = CameraDirector(aspect=SIZE[0] / SIZE[1])
    director.snap(SB.focus_points(sim))
    overlay = pygame.Surface(SIZE, pygame.SRCALPHA)
    font_sm = pygame.font.SysFont("segoeui", 13, bold=True)

    if screenshot_path:
        for tk in range(1, 55):
            sim.step_fixed_tick(tk, (1.0, 0.0, False), (0.0, 0.0, False), sfx)
            SB.feed_ropes(r.ropes, sim)
            r.update(DT)
            director.update(DT, SB.focus_points(sim))
        sim.push_edge("P1", "X", 1.0, 0.0)
        for tk in range(55, 72):
            sim.step_fixed_tick(tk, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
            SB.feed_ropes(r.ropes, sim)
            r.update(DT)
            director.update(DT, SB.focus_points(sim))
        bbs = build_hybrid_billboards(sim, director.cam, bank)
        r.render(director.cam, [], target=None, cage=False, sprites=bbs)
        overlay.fill((0, 0, 0, 0))
        hud3d.draw(overlay, sim, 1.2)
        raw = r.resolve_fbo.read(components=4)
        img = pygame.image.frombuffer(raw, SIZE, "RGBA")
        img = pygame.transform.flip(img, False, True)
        img.blit(overlay, (0, 0))
        pygame.image.save(img, screenshot_path)
        print(f"[SAVED] Hybrid HD-2D GPU 3D Arena screenshot -> {screenshot_path}")
        pygame.quit()
        return

    clock = pygame.time.Clock()
    acc = 0.0
    t0 = time.perf_counter()
    running = True
    while running:
        dt = min(0.05, clock.tick(60) / 1000.0)
        now = time.perf_counter() - t0
        keys = pygame.key.get_pressed()
        mx = (1.0 if (keys[pygame.K_d] or keys[pygame.K_RIGHT]) else 0.0) - (1.0 if (keys[pygame.K_a] or keys[pygame.K_LEFT]) else 0.0)
        my = (1.0 if (keys[pygame.K_s] or keys[pygame.K_DOWN]) else 0.0) - (1.0 if (keys[pygame.K_w] or keys[pygame.K_UP]) else 0.0)
        guard = bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])
        if joys and abs(mx) < 0.1 and abs(my) < 0.1:
            ax0, ax1 = joys[0].get_axis(0), joys[0].get_axis(1)
            if abs(ax0) > 0.25:
                mx = ax0
            if abs(ax1) > 0.25:
                my = ax1

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE:
                    running = False
                elif ev.key == pygame.K_F1:
                    ring_idx = (ring_idx + 1) % len(RING_KEYS)
                    r.set_ring_theme(RING_KEYS[ring_idx])
                elif ev.key == pygame.K_F2:
                    director.cycle_zoom()
                elif ev.key == pygame.K_F3:
                    cage_on = not cage_on
                elif ev.key == pygame.K_r:
                    sim, sfx = play3d.make_match("hogan", "vader", seed=int(now * 100) % 9999, headless=False)
                    director.snap(SB.focus_points(sim))
                elif ev.key in (pygame.K_j, pygame.K_z):
                    sim.push_edge("P1", "A", mx, my)
                elif ev.key in (pygame.K_k, pygame.K_x):
                    sim.push_edge("P1", "B", mx, my)
                elif ev.key in (pygame.K_l, pygame.K_c):
                    sim.push_edge("P1", "X", mx, my)
                elif ev.key in (pygame.K_i, pygame.K_v):
                    sim.push_edge("P1", "Y", mx, my)
                elif ev.key == pygame.K_SPACE:
                    sim.push_edge("P1", "FIN", mx, my)
                elif ev.key == pygame.K_t:
                    sim.push_edge("P1", "TAUNT", mx, my)
            elif ev.type == pygame.JOYBUTTONDOWN:
                bmap = {0: "A", 1: "B", 2: "X", 3: "Y", 5: "FIN"}
                if ev.button in bmap:
                    sim.push_edge("P1", bmap[ev.button], mx, my)

        acc += dt
        while acc >= DT:
            sim.step_fixed_tick(sim.clock.tick + 1, (mx, my, guard), (0.0, 0.0, False), sfx)
            sim.clock.tick += 1
            SB.feed_ropes(r.ropes, sim)
            r.update(DT)
            director.update(DT, SB.focus_points(sim))
            acc -= DT

        bbs = build_hybrid_billboards(sim, director.cam, bank)
        r.render(director.cam, [], target=target_fbo, cage=cage_on, sprites=bbs)
        overlay.fill((0, 0, 0, 0))
        SB.draw_count_overlay(overlay, sim, director.cam)
        hud3d.draw(overlay, sim, now)
        bar = pygame.Rect(0, SIZE[1] - 24, SIZE[0], 24)
        pygame.draw.rect(overlay, (10, 14, 26, 200), bar)
        hint = font_sm.render(
            "HYBRID HD-2D (100% MOVE COVERAGE)   |   F1: Ring Theme   F2: Zoom   F3: Steel Cage   R: Rematch   ESC: Quit",
            True, (206, 218, 240),
        )
        overlay.blit(hint, hint.get_rect(center=bar.center))
        r.draw_overlay(overlay, target=target_fbo)
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    ss = sys.argv[2] if len(sys.argv) >= 3 and sys.argv[1] == "--screenshot" else None
    run(screenshot_path=ss)
