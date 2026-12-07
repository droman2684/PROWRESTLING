"""Phase 3: 5-Layer 1280x720 HD Pure 2D WrestleFest Arcade Renderer (60 FPS Locked).

Layers:
  0. Pre-rendered 3D-lit Stadium Plate (3 animated 3D crowd-cheer frames + live camera flashbulbs)
  1. Dynamic 2D Spring-Physics Ropes (Back & Side) anchored to exact `arena_spec.json` posts
  2. Depth-Sorted HD 2D Wrestlers (10-14 frame smooth clips), Referee (10-frame mat slap),
     Tables, Contact Shadows & Socket-Locked Paired Moves (all 75 throws, 8 submissions, perp pins)
  3. Foreground Ropes, Front Turnbuckle Posts & Translucent Steel Cage / Hell in a Cell Mesh
  4. Arcade Hit Sparks, Shockwaves, Mat Dust, Dizzy Stars, Dynamic Zoom/Shake & Broadcast HUD
"""
from __future__ import annotations

import math
import random
from typing import Dict, List, Optional, Tuple

import pygame

from arcade2d.assets2d import ArenaAssets2D, FighterBank2D, THEME_ROPE_COLORS
from move_engine import evaluate_move_frame
from moves import MOVE_DEFS
from render3d import move_poses as MP, strike_library as SL
from sim_style import CENTER_X, CENTER_Y, PX_PER_IN

WIN_W, WIN_H = 1280, 720
ALL_STRIKE_SET = set(SL.STRIKE_LIBRARY.keys())


def _resolve_sub_clips(move_name: str) -> Tuple[str, str]:
    n = (move_name or "").upper()
    if "SHARP" in n:
        return "sub_sharp_atk", "sub_sharp_vic"
    if "FIGURE" in n:
        return "sub_fig4_atk", "sub_fig4_vic"
    if any(k in n for k in ("SLEEPER", "MILLION", "COBRA", "CHOKE", "MANDIBLE")):
        return "sub_sleeper_atk", "sub_sleeper_vic"
    return "sub_crab_atk", "sub_crab_vic"


def _resolve_throw_clips(move_name: str, progress: float, vic_z_in: float = 0.0) -> Tuple[str, str, float]:
    n = (move_name or "BODY SLAM").upper()
    p = max(0.0, min(1.0, float(progress)))
    # Use our dedicated silky 12-frame clips for core bodyslam & vertical suplex!
    if "BODY SLAM" in n or "POWERSLAM" in n:
        return "bodyslam_atk", "bodyslam_vic", p
    if "VERTICAL SUPLEX" in n or "SNAP SUPLEX" in n or "SUPLEX" in n:
        return "suplex_atk", "suplex_vic", p

    eval_name = move_name if move_name in MOVE_DEFS else "BODY SLAM"
    mf = evaluate_move_frame(eval_name, p)
    ac = MP.classify(mf.atk_pose, "atk")
    vc = MP.classify(mf.vic_pose, "vic")
    if ac.endswith("_fallback") or ac == "atk_stance":
        ac = "idle"
    elif ac == "atk_run":
        ac = "run"
    elif ac == "atk_lift" and vic_z_in > 22.0:
        ac = "atk_lift_hi"
    if vc.endswith("_fallback"):
        vc = "vic_upright"
    if vc == "vic_perch":
        vc = "vic_seated"
    if vc == "vic_arc":
        fam = MP.move_family(eval_name)
        vc = "vic_arc_over" if fam == "over" else ("vic_arc_face" if fam == "facefirst" else "vic_arc_slam")
    return ac, vc, p


def _resolve_solo_clip(w, is_ref: bool = False) -> Tuple[str, float]:
    st = str(getattr(w, "state", "idle"))
    st_t = float(getattr(w, "state_time", 0.0))
    anim_t = float(getattr(w, "anim_time", 0.0))
    anim_d = float(getattr(w, "anim_dist", 0.0))

    if is_ref:
        if st == "walk":
            return "walk", (anim_d / 92.0) % 1.0
        if st == "run":
            return "run", (anim_d / 128.0) % 1.0
        if st == "slap_down":
            return "slap_down", max(0.0, min(0.999, 1.0 - float(getattr(w, "slap_timer", 0.0)) / 0.42))
        if st in ("kneel", "slap_up", "sub_check", "count_out", "rope_break", "bell", "victory", "hit"):
            return st, (anim_t * 1.4) % 1.0
        return "idle", (anim_t * 1.2) % 1.0

    if st in ("walk", "walk_toward", "walk_away", "walk_back"):
        return "walk", (anim_d / 92.0) % 1.0
    if st in ("run", "rope_run", "rope_rebound"):
        return "run", (anim_d / 136.0) % 1.0
    if st == "idle":
        return "idle", (anim_t * 1.25) % 1.0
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
        dur_b = max(0.05, float(getattr(w, "rope_brace_dur", 0.22)))
        u_b = max(0.0, min(0.999, 1.0 - float(getattr(w, "rope_brace_timer", 0.0)) / dur_b))
        return "rope_brace", u_b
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
    if st in ("taunt", "celebrate", "finisher", "signature"):
        return "taunt", (anim_t * 1.3) % 1.0
    if st in ("irish_whip", "whip_send"):
        return "bodyslam_atk", max(0.0, min(0.999, 0.22 + st_t * 1.6))
    if st in ("climb_ring", "exit_ring"):
        return "cage_climb", (anim_t * 2.0) % 1.0
    if st == "grapple":
        return "tie", (anim_t * 1.8) % 1.0
    return "idle", (anim_t * 1.25) % 1.0


def _facing_right(w) -> bool:
    st = str(getattr(w, "state", ""))
    # Crisp WrestleFest rope bounce-off: face outward into the ropes on brace, snap inward on rebound!
    if st == "rope_brace":
        side = str(getattr(w, "rope_contact_side", ""))
        if side == "left":
            return False
        if side == "right":
            return True
    elif st == "rope_rebound":
        vx = float(getattr(w, "vx", 0.0))
        if abs(vx) > 5.0:
            return vx > 0.0
    if getattr(w, "free_facing", False):
        return math.cos(float(getattr(w, "facing_angle", 0.0))) >= 0.0
    return str(getattr(w, "facing", "R")) == "R"


_REAR_THROW_KEYWORDS = (
    "GERMAN", "FULL NELSON", "BACK DROP", "ATOMIC", "COBRA",
    "SLEEPER", "ELECTRIC", "TIGER", "DRAGON", "BELLY-TO-BACK",
    "OLYMPIC", "BACK SUPLEX", "BULLDOG", "NECKBREAKER",
)


def _is_rear_throw(move_name: str) -> bool:
    up = (move_name or "").upper()
    return any(k in up for k in _REAR_THROW_KEYWORDS)


class WrestleFest2DRenderer:
    """Silky-smooth 60 FPS Pure 2D HD Arcade Renderer with 3D-lit Stadium Plates & Live Spring Ropes."""

    def __init__(self) -> None:
        self.arena = ArenaAssets2D()
        self.fighters = FighterBank2D()
        self._rng = random.Random(1991)
        self._flashes: List[Tuple[int, int, float]] = []
        self._crowd_t = 0.0
        self._crowd_pop_timer = 0.0
        self._rope_spring = {"left": 0.0, "right": 0.0, "top": 0.0, "bottom": 0.0}
        self._rope_vel = {"left": 0.0, "right": 0.0, "top": 0.0, "bottom": 0.0}
        sz = self.arena.spec.get("size", [WIN_W, WIN_H])
        self._arena_w, self._arena_h = int(sz[0]), int(sz[1])
        self._cam_zoom = 0.96
        self._cam_cx = self._arena_w * 0.5
        self._cam_cy = self._arena_h * 0.48
        self._vp_x = max(0, (self._arena_w - WIN_W) // 2)
        self._vp_y = max(0, (self._arena_h - WIN_H) // 2 - 40)
        self._canvas = pygame.Surface((self._arena_w, self._arena_h)).convert()
        self._ent_canvas = pygame.Surface((WIN_W, WIN_H)).convert()
        self._theme = "wwf"
        self._lite_bg: Optional[pygame.Surface] = None

    def set_theme(self, theme_key: str) -> None:
        tk = (theme_key or "wwf").lower()
        self._theme = tk if tk in THEME_ROPE_COLORS else "wwf"

    def preload_match(self, sim) -> None:
        for w in getattr(sim, "wrestlers", ()):
            self.fighters.ensure_loaded(str(getattr(w, "roster_id", "")))
            pygame.event.pump()
        if str(getattr(sim, "match_mode", "")) != "ROYAL RUMBLE":
            self.fighters.ensure_loaded("referee")
            pygame.event.pump()

    def _update_ropes_and_fx(self, sim, dt: float) -> None:
        self._crowd_t += dt
        # Feed spring-damper rope deflection from rope_brace / rope_rebound / rumble elimination!
        for w in getattr(sim, "wrestlers", ()):
            st = str(getattr(w, "state", ""))
            if st == "rope_brace":
                side = str(getattr(w, "rope_contact_side", ""))
                if side in self._rope_spring:
                    self._rope_spring[side] = max(self._rope_spring[side], 18.0)
            elif getattr(w, "role", "") == "eliminated" and st == "fall":
                side = str(getattr(w, "rumble_toss_side", "right"))
                if side in self._rope_spring:
                    self._rope_spring[side] = max(self._rope_spring[side], 24.0)

        for k in self._rope_spring:
            # Crisp damped harmonic oscillator
            acc = -190.0 * self._rope_spring[k] - 11.0 * self._rope_vel[k]
            self._rope_vel[k] += acc * dt
            self._rope_spring[k] += self._rope_vel[k] * dt
            if abs(self._rope_spring[k]) < 0.1 and abs(self._rope_vel[k]) < 0.2:
                self._rope_spring[k] = self._rope_vel[k] = 0.0

        # Calm-by-default -> Reactive Pop crowd timer!
        self._crowd_pop_timer = max(0.0, self._crowd_pop_timer - dt)
        big_moment = (
            getattr(sim, "hit_stop", 0.0) > 0.0
            or getattr(sim, "shake_timer", 0.0) > 0.08
            or sim.match.active_pin_or_sub() is not None
            or getattr(sim.match, "is_victory", False)
            or float(getattr(sim.match, "banner_timer", 0.0)) > 0.5
        )
        if big_moment:
            self._crowd_pop_timer = max(self._crowd_pop_timer, 1.65)

        # Camera flashbulbs ONLY pop when the crowd is excited/erupting!
        flash_prob = 0.34 if self._crowd_pop_timer > 0.4 else 0.03
        if self._rng.random() < flash_prob:
            tl_y = int(self.arena.spec["corners_mat"]["TL"][1])
            self._flashes.append((self._rng.randint(60, self._arena_w - 60), self._rng.randint(24, max(48, tl_y - 24)), 0.14))
        self._flashes = [(x, y, t - dt) for (x, y, t) in self._flashes if t - dt > 0.0]

        # Smooth WrestleFest Panning & Zooming Camera across the oversized panoramic arena!
        dramatic = (
            sim.match.active_pin_or_sub() is not None
            or any(str(getattr(w, "state", "")) in ("throw_atk", "celebrate") for w in sim.wrestlers if w.role == "active")
        )
        tgt_zoom = 1.06 if dramatic else 0.96
        self._cam_zoom += (tgt_zoom - self._cam_zoom) * min(1.0, dt * 4.5)
        act = [w for w in sim.wrestlers if getattr(w, "role", "active") == "active"]
        if act:
            pts = []
            for w in act:
                sx, sy, _ = self.arena.sim_to_screen(w.x, w.y, 0.0, w.outside_ring)
                # Subtle lead-ahead when running the ropes!
                lead_x = float(getattr(w, "vx", 0.0)) * 0.22
                pts.append((sx + lead_x, sy - 72.0))
            tx = sum(p[0] for p in pts) / len(pts)
            ty = sum(p[1] for p in pts) / len(pts)
            self._cam_cx += (tx - self._cam_cx) * min(1.0, dt * 5.2)
            self._cam_cy += (ty - self._cam_cy) * min(1.0, dt * 5.2)

    def _draw_rope_seg(self, surf: pygame.Surface, pts: list, col: Tuple[int, int, int]) -> None:
        """Draw a glossy WWF WrestleFest arcade rope with bold dark ink outline & bright top specular highlight."""
        hi = tuple(min(255, int(c + 78)) for c in col)
        # Bold arcade ink outline + subtle drop shadow
        pygame.draw.lines(surf, (10, 12, 20), False, [(p[0], p[1] + 2) for p in pts], 9)
        # Rich saturated rope core
        pygame.draw.lines(surf, col, False, pts, 6)
        # Crisp glossy arcade highlight along top edge
        pygame.draw.lines(surf, hi, False, [(p[0], p[1] - 1) for p in pts], 2)

    def _draw_ropes(self, surf: pygame.Surface, front: bool) -> None:
        rt = self.arena.spec["rope_tiers"]
        cols = THEME_ROPE_COLORS.get(self._theme, THEME_ROPE_COLORS["wwf"])
        for tier, col in zip(("top", "mid", "bot"), cols):
            tl, tr, br, bl = rt[tier]["TL"], rt[tier]["TR"], rt[tier]["BR"], rt[tier]["BL"]
            if not front:
                b_top = self._rope_spring["top"]
                mt = ((tl[0] + tr[0]) * 0.5, (tl[1] + tr[1]) * 0.5 - b_top * 0.5)
                self._draw_rope_seg(surf, [tl, mt, tr], col)
                b_l = self._rope_spring["left"]
                ml = ((tl[0] + bl[0]) * 0.5 - b_l, (tl[1] + bl[1]) * 0.5)
                self._draw_rope_seg(surf, [tl, ml, bl], col)
                b_r = self._rope_spring["right"]
                mr = ((tr[0] + br[0]) * 0.5 + b_r, (tr[1] + br[1]) * 0.5)
                self._draw_rope_seg(surf, [tr, mr, br], col)
            else:
                b_bot = self._rope_spring["bottom"]
                mb = ((bl[0] + br[0]) * 0.5, (bl[1] + br[1]) * 0.5 + b_bot * 0.5)
                self._draw_rope_seg(surf, [bl, mb, br], col)

    def _draw_cage_overlay(self, surf: pygame.Surface, cage_mode) -> None:
        if not cage_mode:
            return
        cm = self.arena.spec["corners_mat"]
        is_hiac = (cage_mode == "hiac")
        pad = 68.0 if is_hiac else 6.0
        ch = 250.0 if is_hiac else 205.0
        tl = (cm["TL"][0] - pad, cm["TL"][1] - (18.0 if is_hiac else 0.0))
        tr = (cm["TR"][0] + pad, cm["TR"][1] - (18.0 if is_hiac else 0.0))
        br = (cm["BR"][0] + pad, cm["BR"][1] + (32.0 if is_hiac else 0.0))
        bl = (cm["BL"][0] - pad, cm["BL"][1] + (32.0 if is_hiac else 0.0))
        cs = pygame.Surface((self._arena_w, self._arena_h), pygame.SRCALPHA)
        col_b = (150, 160, 178, 92) if is_hiac else (175, 190, 212, 92)
        col_f = (160, 170, 188, 38) if is_hiac else (188, 202, 224, 44)
        # Back diagonal wall (TL -> TR)
        for i in range(17):
            u = i / 16.0
            bx = tl[0] + (tr[0] - tl[0]) * u
            by = tl[1] + (tr[1] - tl[1]) * u
            pygame.draw.line(cs, col_b, (int(bx), int(by - ch)), (int(bx), int(by)), 2)
        for j in range(1, 8):
            dy = ch * (j / 8.0)
            pygame.draw.line(cs, col_b, (int(tl[0]), int(tl[1] - dy)), (int(tr[0]), int(tr[1] - dy)), 2)
        # Front translucent diagonal wall (BL -> BR)
        for i in range(13):
            u = i / 12.0
            fx = bl[0] + (br[0] - bl[0]) * u
            fy = bl[1] + (br[1] - bl[1]) * u
            pygame.draw.line(cs, col_f, (int(fx), int(fy - ch)), (int(fx), int(fy)), 2)
        for j in range(1, 6):
            dy = ch * (j / 6.0)
            pygame.draw.line(cs, col_f, (int(bl[0]), int(bl[1] - dy)), (int(br[0]), int(br[1] - dy)), 2)
        # Structural corner posts & top rail
        rail_c = (196, 56, 62, 210) if is_hiac else (186, 198, 218, 210)
        for px, py in (tl, tr, br, bl):
            pygame.draw.line(cs, (164, 176, 198, 225), (int(px), int(py - ch)), (int(px), int(py)), 5)
        pygame.draw.polygon(
            cs, rail_c,
            [(int(tl[0]), int(tl[1] - ch)), (int(tr[0]), int(tr[1] - ch)),
             (int(br[0]), int(br[1] - ch)), (int(bl[0]), int(bl[1] - ch))],
            4,
        )
        surf.blit(cs, (0, 0))

    def _draw_tables(self, surf: pygame.Surface, sim) -> None:
        m3d = getattr(sim, "mode3d", None)
        if m3d is None or getattr(m3d, "tables", None) is None:
            return
        sp_sc = self.arena.sprite_scale
        for tb in m3d.tables.tables:
            sx, sy, sc = self.arena.sim_to_screen(tb.x, tb.y, 38.0 if tb.state == "carried" else 0.0, tb.outside_ring)
            sc *= sp_sc
            tw, th = int(86 * sc), int(32 * sc)
            if tb.state == "broken":
                pygame.draw.polygon(surf, (132, 90, 48), [(sx - tw // 2, sy), (sx - 4, sy - 8), (sx - 10, sy + 12), (sx - tw // 2, sy + 8)])
                pygame.draw.polygon(surf, (118, 78, 40), [(sx + 4, sy - 8), (sx + tw // 2, sy), (sx + tw // 2, sy + 8), (sx + 10, sy + 12)])
            else:
                pygame.draw.line(surf, (64, 68, 78), (sx - tw // 2 + 8, sy), (sx - tw // 2 + 8, sy + int(22 * sc)), 3)
                pygame.draw.line(surf, (64, 68, 78), (sx + tw // 2 - 8, sy), (sx + tw // 2 - 8, sy + int(22 * sc)), 3)
                r = pygame.Rect(int(sx - tw // 2), int(sy - th // 2), tw, th)
                pygame.draw.rect(surf, (148, 102, 54), r, border_radius=3)
                pygame.draw.rect(surf, (88, 56, 26), r, 2, border_radius=3)

    def render(self, screen: pygame.Surface, sim, dt: float, cage_mode=False) -> None:
        """Render the complete 5-layer 1280x720 Pure 2D HD WrestleFest scene onto `screen`."""
        self._update_ropes_and_fx(sim, dt)
        surf = self._canvas

        # LAYER 0: Panoramic 3D-lit Stadium Plate — Calm seated by default, erupts ONLY on real pops!
        plates = self.arena.get_plates(self._theme)
        act_w = [w for w in sim.wrestlers if getattr(w, "role", "active") == "active"]
        heat = sum(float(getattr(w, "damage", 0.0)) for w in act_w[:2]) / 180.0
        if self._crowd_pop_timer > 0.45:
            c_idx = min(2, len(plates) - 1)
        elif self._crowd_pop_timer > 0.0 or heat >= 0.58:
            c_idx = min(1, len(plates) - 1)
        else:
            c_idx = 0
        surf.blit(plates[c_idx], (0, 0))

        # Live camera flashbulbs in the 3D stadium crowd
        for fx, fy, _ft in self._flashes:
            pygame.draw.circle(surf, (255, 252, 234), (fx, fy), 6)
            pygame.draw.circle(surf, (255, 255, 255), (fx, fy), 2)

        # LAYER 1: Dynamic Back & Side Spring Ropes
        self._draw_ropes(surf, front=False)
        self._draw_tables(surf, sim)

        # LAYER 2: Depth-Sorted HD 2D Wrestlers, Paired Interactions & Referee
        # Tuple: (sort_bias, cid, ck, ph, fr, wx, wy, wz, out_r, is_p1)
        items: List[Tuple[float, str, str, float, bool, float, float, float, bool, bool]] = []
        handled = set()

        for it in getattr(sim.match, "interactions", ()):
            if it.done:
                continue
            parts = list(it.participants())
            if len(parts) < 2:
                continue
            p_a, p_b = parts[0], parts[1]

            if it.kind == "grapple" and getattr(it, "phase", "") == "tie":
                ph = (float(getattr(it, "timer", 0.0)) * 1.8) % 1.0
                left_w, right_w = (p_a, p_b) if p_a.x <= p_b.x else (p_b, p_a)
                mx = (left_w.x + right_w.x) * 0.5
                my = (left_w.y + right_w.y) * 0.5
                sway = math.sin(ph * 2.0 * math.pi) * 6.0
                # Exact chest-to-chest lock-up socket spacing!
                items.append((0.0, left_w.roster_id, "tie", ph, True, mx - 34.0 + sway, my, 0.0, left_w.outside_ring, left_w.control == "P1"))
                items.append((1.0, right_w.roster_id, "tie", ph, False, mx + 34.0 + sway, my, 0.0, right_w.outside_ring, right_w.control == "P1"))
                handled.add(id(p_a))
                handled.add(id(p_b))
                continue

            if it.kind == "grapple" and getattr(it, "phase", "") == "throw":
                win = getattr(it, "winner", p_a)
                los = getattr(it, "loser", p_b)
                mv = str(getattr(it, "move_name", "BODY SLAM"))
                mdef = MOVE_DEFS.get(mv, MOVE_DEFS["BODY SLAM"])
                p = max(0.0, min(1.0, float(getattr(it, "timer", 0.0)) / max(0.25, float(mdef["dur"]))))
                lz = float(getattr(los, "z", 0.0))
                lz_in = lz / PX_PER_IN
                ac, vc, vp = _resolve_throw_clips(mv, p, vic_z_in=lz_in)
                f_win = _facing_right(win)
                f_los = f_win if _is_rear_throw(mv) else (not f_win)
                # Socket-lock victim proximity during lifted/held phases so hands stay connected!
                lx, ly = float(los.x), float(los.y)
                if lz > 8.0 or p < 0.72:
                    dx = lx - float(win.x)
                    dy = ly - float(win.y)
                    dist = math.hypot(dx, dy)
                    max_sep = 54.0
                    if dist > max_sep and dist > 1e-3:
                        lx = float(win.x) + dx * (max_sep / dist)
                        ly = float(win.y) + dy * (max_sep / dist)
                # Deterministic painter's tie-breaker: lifted victim renders cleanly in front of attacker
                los_bias = 5.0 if (lz > 6.0 or p < 0.78) else 1.5
                items.append((0.0, win.roster_id, ac, vp, f_win, win.x, win.y, float(getattr(win, "z", 0.0)), win.outside_ring, win.control == "P1"))
                items.append((los_bias, los.roster_id, vc, vp, f_los, lx, ly, lz, los.outside_ring, los.control == "P1"))
                handled.add(id(win))
                handled.add(id(los))
                continue

            if it.kind == "submission":
                atk, vic = getattr(it, "actor", p_a), getattr(it, "victim", p_b)
                mv_s = str(getattr(it, "move_name", "BOSTON CRAB"))
                ac, vc = _resolve_sub_clips(mv_s)
                ph = (float(getattr(it, "timer", 0.0)) * 1.5) % 1.0
                fa = _facing_right(atk)
                sgn = 1.0 if fa else -1.0
                # Socket-locked submission alignment per hold family!
                if ac == "sub_sleeper_atk":
                    # Attacker wraps arms from right behind victim's shoulders (same facing)
                    ax_s, ay_s, f_v, bias_a = vic.x - sgn * 16.0, vic.y - 2.0, fa, -2.0
                elif ac == "sub_fig4_atk":
                    # Interlocked legs in front of victim
                    ax_s, ay_s, f_v, bias_a = vic.x + sgn * 34.0, vic.y + 2.0, not fa, 4.0
                else:
                    # Sharpshooter / Boston Crab: standing/leaning over victim's legs
                    ax_s, ay_s, f_v, bias_a = vic.x - sgn * 24.0, vic.y + 2.0, fa, 4.0
                items.append((0.0, vic.roster_id, vc, ph, f_v, vic.x, vic.y, 0.0, vic.outside_ring, vic.control == "P1"))
                items.append((bias_a, atk.roster_id, ac, ph, fa, ax_s, ay_s, 0.0, atk.outside_ring, atk.control == "P1"))
                handled.add(id(atk))
                handled.add(id(vic))
                continue

            if it.kind == "pin":
                # Perpendicular lateral press: pinner ALWAYS drapes cleanly on top (+8.0 bias)
                atk, vic = getattr(it, "actor", p_a), getattr(it, "victim", p_b)
                ph = (float(getattr(it, "timer", 0.0)) * 1.2) % 1.0
                fv = _facing_right(vic)
                items.append((0.0, vic.roster_id, "pin_vic", 0.5, fv, vic.x, vic.y, 0.0, vic.outside_ring, vic.control == "P1"))
                items.append((8.0, atk.roster_id, "pin_atk", ph, fv, vic.x, vic.y + 4.0, 4.0, atk.outside_ring, atk.control == "P1"))
                handled.add(id(atk))
                handled.add(id(vic))
                continue

            if it.kind == "pull_up":
                atk, vic = getattr(it, "actor", p_a), getattr(it, "victim", p_b)
                ph = max(0.0, min(0.999, float(getattr(it, "timer", 0.0)) / 0.45))
                fa = _facing_right(atk)
                sgn = 1.0 if fa else -1.0
                items.append((0.0, vic.roster_id, "pull_vic", ph, not fa, atk.x + sgn * 32.0, atk.y, 0.0, vic.outside_ring, vic.control == "P1"))
                items.append((2.0, atk.roster_id, "pull_atk", ph, fa, atk.x, atk.y, 0.0, atk.outside_ring, atk.control == "P1"))
                handled.add(id(atk))
                handled.add(id(vic))
                continue

        # Solo wrestlers (including Tag Team apron partners & Royal Rumble over-the-top-rope arcs!)
        for w in getattr(sim, "wrestlers", ()):
            if id(w) in handled:
                continue
            role = getattr(w, "role", "active")
            falling_out = (role == "eliminated" and str(getattr(w, "state", "")) in ("fall", "down", "getup") and w.outside_ring)
            if role not in ("active", "apron", "entering") and not falling_out:
                continue
            ck, ph = _resolve_solo_clip(w, is_ref=False)
            z_use = float(getattr(w, "z", 0.0))
            if str(getattr(w, "state", "")) == "fall" and role != "eliminated":
                z_use *= 0.45
            items.append((0.0, w.roster_id, ck, ph, _facing_right(w), w.x, w.y, z_use, w.outside_ring, w.control == "P1"))

        # Referee (omitted in Royal Rumble!)
        if str(getattr(sim, "match_mode", "")) != "ROYAL RUMBLE":
            ref = getattr(sim, "ref", None)
            if ref is not None:
                ck, ph = _resolve_solo_clip(ref, is_ref=True)
                fr = (act_w[0].x >= ref.x) if act_w else True
                items.append((-1.0, "referee", ck, ph, fr, ref.x, ref.y, 0.0, False, False))

        # Sort back-to-front by projected screen ground Y + explicit deterministic interaction bias!
        sp_sc = self.arena.sprite_scale
        projected = []
        for sort_bias, cid, ck, ph, fr, wx, wy, wz, out_r, is_p1 in items:
            sx, sy_gnd, sc = self.arena.sim_to_screen(wx, wy, 0.0, out_r)
            _, sy_air, _ = self.arena.sim_to_screen(wx, wy, wz, out_r)
            projected.append((sy_gnd + sort_bias, cid, ck, ph, fr, sx, sy_gnd, sy_air, sc * sp_sc, wz, is_p1))
        projected.sort(key=lambda it: it[0])

        for _sort_y, cid, ck, ph, fr, sx, sy_gnd, sy_air, sc, wz, is_p1 in projected:
            # Soft contact shadow on mat/floor
            sh_w = max(24, int(92 * sc * max(0.55, 1.0 - wz / 340.0)))
            sh_h = max(10, int(24 * sc * max(0.55, 1.0 - wz / 340.0)))
            sh_s = pygame.Surface((sh_w, sh_h), pygame.SRCALPHA)
            pygame.draw.ellipse(sh_s, (8, 12, 22, 118), (0, 0, sh_w, sh_h))
            surf.blit(sh_s, (int(sx - sh_w // 2), int(sy_gnd - sh_h // 2 + 2)))
            if is_p1:
                pygame.draw.ellipse(surf, (255, 214, 68), (int(sx - sh_w // 2 - 3), int(sy_gnd - sh_h // 2), sh_w + 6, sh_h + 4), 2)

            got = self.fighters.get_frame(cid, ck, ph, fr)
            if got is None:
                continue
            f_img, ax, ay = got
            if abs(sc - 1.0) > 0.015:
                nw = max(6, int(round(f_img.get_width() * sc)))
                nh = max(6, int(round(f_img.get_height() * sc)))
                f_img = pygame.transform.smoothscale(f_img, (nw, nh))
                ax *= sc
                ay *= sc
            surf.blit(f_img, (int(round(sx - ax)), int(round(sy_air - ay))))

        # LAYER 3: Foreground Ropes & Optional Steel Cage / Hell in a Cell
        self._draw_ropes(surf, front=True)
        self._draw_cage_overlay(surf, cage_mode)

        # LAYER 4: WrestleFest Arcade Hit Starbursts, Shockwaves & Mat Dust
        for wv in getattr(sim, "waves", ()):
            wx, wy, _ = self.arena.sim_to_screen(getattr(wv, "x", 640.0), getattr(wv, "y", 360.0), 0.0, False)
            frac = max(0.0, min(1.0, getattr(wv, "age", 0.0) / max(0.05, getattr(wv, "dur", 0.35))))
            rad = max(10, int(16 + frac * 64))
            rect = (int(wx - rad), int(wy - rad // 3), rad * 2, max(8, rad * 2 // 3))
            pygame.draw.ellipse(surf, (12, 16, 28), rect, 4)
            pygame.draw.ellipse(surf, (255, 240, 180), rect, 2)
        for sp in getattr(sim, "sparks", ()):
            spx, spy, _ = self.arena.sim_to_screen(getattr(sp, "x", 640.0), getattr(sp, "y", 360.0), 40.0, False)
            life = 1.0 - getattr(sp, "age", 0.0) / max(0.05, getattr(sp, "dur", 0.25))
            r_out = max(8, int(34 * life))
            r_in = max(4, int(r_out * 0.42))
            pts = []
            for k in range(12):
                ang = k * math.pi / 6.0
                rk = r_out if k % 2 == 0 else r_in
                pts.append((int(spx + math.cos(ang) * rk), int(spy + math.sin(ang) * rk)))
            pygame.draw.polygon(surf, (255, 196, 36), pts)
            pygame.draw.polygon(surf, (16, 12, 20), pts, 2)
            pygame.draw.circle(surf, (255, 255, 240), (int(spx), int(spy)), max(3, r_in // 2))

        # Apply Smooth Oversized WrestleFest Panning Camera + Dynamic Zoom + Impact Shake!
        ox = oy = 0
        if getattr(sim, "hit_stop", 0.0) > 0.0:
            ox, oy = self._rng.choice((-3, 3)), self._rng.choice((-3, 3))
        elif getattr(sim, "shake_timer", 0.0) > 0.0:
            mag = float(getattr(sim, "shake_mag", 4.0))
            ox = int(self._rng.uniform(-mag, mag))
            oy = int(self._rng.uniform(-mag, mag))

        # Clamp viewport cleanly inside panoramic arena (keeping bottom edge above front-row fans!)
        src_w = max(640, int(round(WIN_W / max(0.85, self._cam_zoom))))
        src_h = max(360, int(round(WIN_H / max(0.85, self._cam_zoom))))
        max_vx = max(0, self._arena_w - src_w)
        # Keep bottom edge strictly on/above the front apron so ZERO front-row fans ever block the ring!
        max_vy = max(0, self._arena_h - src_h - 118)
        vx = int(max(0, min(max_vx, round(self._cam_cx - src_w * 0.5) + ox)))
        vy = int(max(0, min(max_vy, round(self._cam_cy - src_h * 0.5) + oy)))
        self._vp_x, self._vp_y = vx, vy

        crop = surf.subsurface(pygame.Rect(vx, vy, min(src_w, self._arena_w - vx), min(src_h, self._arena_h - vy)))
        if crop.get_size() != (WIN_W, WIN_H):
            screen.blit(pygame.transform.smoothscale(crop, (WIN_W, WIN_H)), (0, 0))
        else:
            screen.blit(crop, (0, 0))

    def render_entrance(
        self,
        screen: pygame.Surface,
        entrance,
        sim,
        dt: float,
        cage_mode: str = "",
    ) -> None:
        """Render a full 2-shot TV Broadcast Ring Entrance in Pure 2D HD:
        Shot 1 (0..5.6s): Backstage archway & carpeted entrance ramp OUTSIDE the ring!
        Shot 2 (5.6..10s): Crisp TV cut into our giant WrestleFest ring for signature pose & corner settle!
        """
        from render3d.entrance3d import ENTRANCE_DURATION_S, RING_CUT_TIME_S

        self._crowd_t += min(dt, 0.05)
        if self._rng.random() < 0.38:
            self._flashes.append((self._rng.randint(36, WIN_W - 36), self._rng.randint(18, 260), 0.16))
        self._flashes = [(x, y, t - dt) for x, y, t in self._flashes if t - dt > 0.0]

        surf = self._canvas
        slots = getattr(entrance, "slots", ()) or ()
        act_i = int(getattr(entrance, "active_idx", 0))
        et = float(getattr(entrance, "t", 0.0))
        phase = str(getattr(entrance, "phase", "entrance"))

        # SHOT 1: OUTSIDE THE RING — walking/sprinting down the 3D backstage entrance ramp!
        if phase == "entrance" and et < RING_CUT_TIME_S and act_i < len(slots):
            slot = slots[act_i]
            esurf = self._ent_canvas
            e_plates = self.arena.get_entrance_plates(self._theme)
            esurf.blit(e_plates[int(self._crowd_t * 3.5) % len(e_plates)], (0, 0))
            for fx, fy, ft in self._flashes:
                if fx < WIN_W and fy < WIN_H:
                    rad = max(2, int(9 * (ft / 0.16)))
                    pygame.draw.circle(esurf, (255, 252, 232), (fx, fy), rad)
                    pygame.draw.circle(esurf, (255, 255, 255), (fx, fy), max(1, rad // 2))

            ramp = self.arena.spec.get("entrance_ramp") or {
                "start_px": [120.0, 390.0], "end_px": [820.0, 560.0], "wrestler_72in_px": 220.0,
            }
            p0, p1 = ramp["start_px"], ramp["end_px"]
            ramp_sc = float(ramp.get("wrestler_72in_px", 220.0)) / 257.38
            reveal_end = 1.15
            if et < reveal_end:
                u = 0.02
                ck = "taunt"
                ph = (et / reveal_end) % 1.0
            else:
                u = max(0.0, min(1.0, (et - reveal_end) / max(0.1, RING_CUT_TIME_S - reveal_end)))
                is_sprint = (getattr(slot.profile, "walk_style", "walk") in ("sprint", "run"))
                if is_sprint:
                    u = min(1.0, u * 1.14)
                ck = "run" if is_sprint else "walk"
                ph = (et * (2.6 if is_sprint else 1.75)) % 1.0

            members = [slot] + ([slot.partner] if getattr(slot, "partner", None) is not None else [])
            for m_i, mem in enumerate(members):
                mu = max(0.0, u - m_i * 0.10)
                sx = p0[0] + (p1[0] - p0[0]) * mu
                sy = p0[1] + (p1[1] - p0[1]) * mu + (m_i * 18.0)
                sc = ramp_sc * (0.90 + 0.16 * mu)
                sh_w, sh_h = max(24, int(90 * sc)), max(10, int(24 * sc))
                sh_s = pygame.Surface((sh_w, sh_h), pygame.SRCALPHA)
                pygame.draw.ellipse(sh_s, (8, 12, 22, 125), (0, 0, sh_w, sh_h))
                esurf.blit(sh_s, (int(sx - sh_w // 2), int(sy - sh_h // 2 + 2)))
                got = self.fighters.get_frame(str(mem.legend_id), ck, ph, True)
                if got is not None:
                    f_img, ax, ay = got
                    if abs(sc - 1.0) > 0.015:
                        nw = max(6, int(round(f_img.get_width() * sc)))
                        nh = max(6, int(round(f_img.get_height() * sc)))
                        f_img = pygame.transform.smoothscale(f_img, (nw, nh))
                        ax *= sc
                        ay *= sc
                    esurf.blit(f_img, (int(round(sx - ax)), int(round(sy - ay))))
            screen.blit(esurf, (0, 0))
            return

        # SHOT 2: IN-RING SIGNATURE POSE & CORNER SETTLE (giant WrestleFest ring!)
        plates = self.arena.get_plates(self._theme)
        c_idx = (1 + int(self._crowd_t * 4.5) % 2) % len(plates)
        surf.blit(plates[c_idx], (0, 0))

        for fx, fy, ft in self._flashes:
            rad = max(2, int(9 * (ft / 0.16)))
            pygame.draw.circle(surf, (255, 252, 232), (fx, fy), rad)
            pygame.draw.circle(surf, (255, 255, 255), (fx, fy), max(1, rad // 2))

        self._draw_ropes(surf, front=False)

        sp_sc = self.arena.sprite_scale
        draw_list = []

        # Referee waits in the ring during entrances (non-Rumble)
        if str(getattr(sim, "match_mode", "")) != "ROYAL RUMBLE":
            sx, sy_g, sc = self.arena.sim_to_screen(CENTER_X, CENTER_Y - 38.0, 0.0, False)
            draw_list.append((sy_g, "referee", "idle", (self._crowd_t * 1.1) % 1.0, True, sx, sy_g, sc * sp_sc))

        for idx, slot in enumerate(slots):
            lid = str(slot.legend_id)
            cf = getattr(slot, "corner_foot", (0.0, 0.0, 44.0))
            cx_sim = CENTER_X + float(cf[0]) * PX_PER_IN
            cy_sim = CENTER_Y - float(cf[1]) * PX_PER_IN
            corner_fr = (math.cos(float(slot.corner_facing)) >= 0.0)

            if phase == "handoff" or idx < act_i:
                wx, wy, wz, out_r = cx_sim, cy_sim, 0.0, False
                ck, ph, fr = "idle", (self._crowd_t * 1.2 + idx * 0.3) % 1.0, corner_fr
            elif idx == act_i:
                if et < 9.15:
                    wx = CENTER_X + (-30.0 if idx % 2 == 0 else 30.0)
                    wy = CENTER_Y + 6.0
                    wz = 0.0
                    out_r = False
                    ck = "taunt"
                    ph = ((et - RING_CUT_TIME_S) * 0.95) % 1.0
                    fr = (idx % 2 == 0)
                else:
                    u = max(0.0, min(1.0, (et - 9.15) / max(0.1, ENTRANCE_DURATION_S - 9.15)))
                    sx0 = CENTER_X + (-30.0 if idx % 2 == 0 else 30.0)
                    sy0 = CENTER_Y + 6.0
                    wx = sx0 + (cx_sim - sx0) * u
                    wy = sy0 + (cy_sim - sy0) * u
                    wz = 0.0
                    out_r = False
                    ck = "walk" if u < 0.95 else "idle"
                    ph = (et * 1.8) % 1.0
                    fr = (cx_sim >= sx0) if u < 0.85 else corner_fr
            else:
                continue

            sx, sy_g, sc = self.arena.sim_to_screen(wx, wy, wz, out_r)
            draw_list.append((sy_g, lid, ck, ph, fr, sx, sy_g, sc * sp_sc))

        draw_list.sort(key=lambda it: it[0])
        for _sy, cid, ck, ph, fr, sx, sy_g, sc in draw_list:
            sh_w, sh_h = max(24, int(92 * sc)), max(10, int(24 * sc))
            sh_s = pygame.Surface((sh_w, sh_h), pygame.SRCALPHA)
            pygame.draw.ellipse(sh_s, (8, 12, 22, 118), (0, 0, sh_w, sh_h))
            surf.blit(sh_s, (int(sx - sh_w // 2), int(sy_g - sh_h // 2 + 2)))
            got = self.fighters.get_frame(cid, ck, ph, fr)
            if got is None:
                continue
            f_img, ax, ay = got
            if abs(sc - 1.0) > 0.015:
                nw = max(6, int(round(f_img.get_width() * sc)))
                nh = max(6, int(round(f_img.get_height() * sc)))
                f_img = pygame.transform.smoothscale(f_img, (nw, nh))
                ax *= sc
                ay *= sc
            surf.blit(f_img, (int(round(sx - ax)), int(round(sy_g - ay))))

        self._draw_ropes(surf, front=True)
        self._draw_cage_overlay(surf, cage_mode)

        # Center crop of the giant panoramic ring for Shot 2 (in-ring pose!)
        vx = max(0, (self._arena_w - WIN_W) // 2)
        vy = max(0, min(self._arena_h - WIN_H - 118, (self._arena_h - WIN_H) // 2 - 20))
        crop = surf.subsurface(pygame.Rect(vx, vy, WIN_W, WIN_H))
        if phase == "entrance" and RING_CUT_TIME_S <= et < 9.15:
            z = 1.05
            zw, zh = int(round(WIN_W * z)), int(round(WIN_H * z))
            zoomed = pygame.transform.smoothscale(crop, (zw, zh))
            screen.blit(zoomed, ((WIN_W - zw) // 2, (WIN_H - zh) // 2))
        else:
            screen.blit(crop, (0, 0))

    def render_menu_bg_lite(self, screen: pygame.Surface) -> None:
        """Ultra-clean, fast, lightweight broadcast-arcade backdrop for menus (zero visual clutter)."""
        if self._lite_bg is None:
            bg = pygame.Surface((WIN_W, WIN_H)).convert()
            # Sleek vertical navy-to-midnight studio gradient
            for y in range(0, WIN_H, 2):
                t = y / float(WIN_H)
                r = int(10 + 10 * (1.0 - t))
                g = int(16 + 16 * (1.0 - t))
                b = int(34 + 26 * (1.0 - t))
                pygame.draw.rect(bg, (r, g, b), (0, y, WIN_W, 2))
            # Subtle top spotlight glow & arcade gold accent rules
            glow = pygame.Surface((WIN_W, 260), pygame.SRCALPHA)
            pygame.draw.ellipse(glow, (46, 86, 158, 38), (180, -110, WIN_W - 360, 320))
            bg.blit(glow, (0, 0))
            pygame.draw.line(bg, (214, 174, 64), (0, 2), (WIN_W, 2), 2)
            pygame.draw.line(bg, (32, 48, 82), (0, WIN_H - 4), (WIN_W, WIN_H - 4), 2)
            self._lite_bg = bg
        screen.blit(self._lite_bg, (0, 0))

    def render_menu_bg(
        self,
        screen: pygame.Surface,
        dt: float,
        cage_mode: str = "",
        show_table: bool = False,
    ) -> None:
        """Render the live 3D-lit WrestleFest stadium background for Pure 2D menus (zero OpenGL)."""
        self._crowd_t += min(dt, 0.05)
        if self._rng.random() < 0.12:
            y_band = self._rng.choice((self._rng.randint(24, 210), self._rng.randint(580, 695)))
            self._flashes.append((self._rng.randint(40, WIN_W - 40), y_band, 0.16))
        self._flashes = [(x, y, t - dt) for x, y, t in self._flashes if t - dt > 0.0]

        surf = self._canvas
        plates = self.arena.get_plates(self._theme)
        c_idx = int(self._crowd_t * 1.4) % len(plates)
        surf.blit(plates[c_idx], (0, 0))

        for fx, fy, ft in self._flashes:
            rad = max(2, int(8 * (ft / 0.16)))
            pygame.draw.circle(surf, (255, 252, 232), (fx, fy), rad)
            pygame.draw.circle(surf, (255, 255, 255), (fx, fy), max(1, rad // 2))

        self._draw_ropes(surf, front=False)
        if show_table:
            tx, ty, tsc = self.arena.sim_to_screen(CENTER_X + 70.0, CENTER_Y + 35.0, 0.0, False)
            tw, th = int(116 * tsc), int(38 * tsc)
            pygame.draw.rect(surf, (132, 82, 42), (int(tx - tw // 2), int(ty - th // 2 - 14), tw, th), border_radius=3)
            pygame.draw.rect(surf, (78, 46, 20), (int(tx - tw // 2), int(ty - th // 2 - 14), tw, th), 2, border_radius=3)
        self._draw_ropes(surf, front=True)
        if cage_mode:
            self._draw_cage_overlay(surf, cage_mode)
        # Centered viewport preview of the panoramic stadium for Ring Select
        vx = max(0, (self._arena_w - WIN_W) // 2)
        vy = max(0, min(self._arena_h - WIN_H - 118, (self._arena_h - WIN_H) // 2 - 20))
        screen.blit(surf.subsurface(pygame.Rect(vx, vy, WIN_W, WIN_H)), (0, 0))

    def draw_count_overlay(self, overlay: pygame.Surface, sim) -> None:
        """Draw crisp arcade pinfall / LMS / count-out pops over the action in Pure 2D mode."""
        from render3d import studio_ui as UI
        m = getattr(sim, "match", None)
        if m is None:
            return
        # Pinfall 1-2-3 count pop (mapped through panning camera viewport!)
        pin = m.active_pin_or_sub()
        if pin is not None and pin.kind == "pin":
            cnt = int(getattr(pin, "count", 0))
            if cnt > 0:
                ref = getattr(sim, "ref", None)
                px = float(getattr(ref, "x", getattr(pin.defender, "x", CENTER_X)))
                py = float(getattr(ref, "y", getattr(pin.defender, "y", CENTER_Y)))
                sx, sy, _ = self.arena.sim_to_screen(px, py, 96.0, getattr(pin.defender, "outside_ring", False))
                vsx = int(max(80, min(WIN_W - 80, (sx - self._vp_x) * self._cam_zoom)))
                vsy = int(max(90, min(WIN_H - 90, (sy - self._vp_y) * self._cam_zoom - 32)))
                lbl = f"{cnt}!!" if cnt >= 3 else f"{cnt}!"
                col = (255, 224, 68) if cnt >= 3 else (255, 255, 255)
                UI.text(overlay, vsx, vsy, lbl, 58 if cnt >= 3 else 48, col, "ExtraBold", anchor="center")
        # Last Man Standing 10-count pop
        lms_n = int(getattr(m, "lms_count", 0) or 0)
        if lms_n > 0:
            UI.text(overlay, WIN_W // 2, 168, f"COUNT {lms_n}!", 54, (255, 214, 64), "ExtraBold", anchor="center")

