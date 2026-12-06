"""Native 1280x720 HD WrestleFest Arena & Ring Renderer.

Draws the entire arena, animated cheering crowd, flashbulbs, volumetric spotlights,
ringside floor, barricades, steel steps, announce table, pleated apron, canvas mat,
corner posts, turnbuckle pads, and spring-deflecting 3-tier ropes directly at native
1280x720 HD — aligned 1:1 with `sim.ring`'s exact physics boundaries so wrestlers
NEVER extend beyond the ropes.
"""
from __future__ import annotations

import math
import random
from typing import Dict, Tuple

import pygame

WINDOW_W, WINDOW_H = 1280, 720

# Promotion palettes: (apron_col, apron_trim, mat_col, logo_txt, logo_col, rope_top, rope_mid, rope_bot, pad_l, pad_r, beam_col)
THEME_STYLES: Dict[str, dict] = {
    "CLASSIC WWF": {
        "apron": (24, 52, 134), "trim": (238, 198, 56), "mat": (214, 224, 238),
        "logo": "WWF", "logo_col": (232, 186, 42), "apron_txt": "WORLD WRESTLING FEDERATION",
        "ropes": ((214, 44, 52), (242, 246, 252), (42, 102, 214)),
        "pad_l": (214, 44, 52), "pad_r": (42, 102, 214), "beam": (150, 190, 255),
    },
    "WCW NITRO": {
        "apron": (22, 28, 46), "trim": (210, 218, 232), "mat": (204, 214, 228),
        "logo": "WCW", "logo_col": (220, 48, 54), "apron_txt": "WCW MONDAY NITRO",
        "ropes": ((228, 190, 48), (228, 190, 48), (228, 190, 48)),
        "pad_l": (30, 34, 48), "pad_r": (30, 34, 48), "beam": (255, 196, 110),
    },
    "NWO SOULED OUT": {
        "apron": (14, 15, 20), "trim": (238, 240, 246), "mat": (184, 188, 196),
        "logo": "nWo", "logo_col": (24, 26, 32), "apron_txt": "NEW WORLD ORDER",
        "ropes": ((236, 238, 244), (36, 38, 46), (236, 238, 244)),
        "pad_l": (20, 22, 28), "pad_r": (20, 22, 28), "beam": (210, 220, 235),
    },
    "ECW ARENA": {
        "apron": (28, 22, 28), "trim": (214, 44, 52), "mat": (196, 200, 206),
        "logo": "ECW", "logo_col": (196, 38, 46), "apron_txt": "EXTREME CHAMPIONSHIP WRESTLING",
        "ropes": ((32, 34, 40), (214, 44, 52), (32, 34, 40)),
        "pad_l": (196, 38, 46), "pad_r": (32, 34, 40), "beam": (255, 130, 120),
    },
    "TNA IMPACT": {
        "apron": (16, 24, 44), "trim": (232, 62, 54), "mat": (208, 214, 224),
        "logo": "TNA", "logo_col": (222, 52, 48), "apron_txt": "TOTAL NONSTOP ACTION",
        "ropes": ((222, 52, 48), (242, 244, 248), (222, 52, 48)),
        "pad_l": (222, 52, 48), "pad_r": (24, 30, 48), "beam": (255, 145, 130),
    },
    "AEW DYNAMITE": {
        "apron": (18, 20, 26), "trim": (224, 184, 58), "mat": (210, 214, 220),
        "logo": "AEW", "logo_col": (224, 184, 58), "apron_txt": "ALL ELITE WRESTLING",
        "ropes": ((30, 32, 38), (30, 32, 38), (30, 32, 38)),
        "pad_l": (224, 184, 58), "pad_r": (28, 30, 38), "beam": (255, 222, 135),
    },
}


class NativeHDArena:
    """Crisp native 1280x720 HD WrestleFest arena with cached crowd backdrop & dynamic ring geometry."""

    def __init__(self) -> None:
        self._rng = random.Random(1991)
        self._crowd_surf = self._build_crowd_backdrop()
        self._flashes: list[tuple[int, int, float]] = []
        self._font_logo = pygame.font.SysFont("impact", 92)
        self._font_apron = pygame.font.SysFont("segoeui", 26, bold=True)
        self._font_sign = pygame.font.SysFont("segoeui", 11, bold=True)

    def _build_crowd_backdrop(self) -> pygame.Surface:
        surf = pygame.Surface((WINDOW_W, WINDOW_H)).convert()
        # Deep arena bowl gradient
        for y in range(WINDOW_H):
            k = y / float(WINDOW_H)
            r = int(8 + 14 * k)
            g = int(12 + 18 * k)
            b = int(24 + 26 * k)
            pygame.draw.line(surf, (r, g, b), (0, y), (WINDOW_W, y))

        # Tiered stadium seating & colorful cheering crowd silhouettes (upper arena)
        shirt_cols = (
            (180, 48, 52), (46, 98, 192), (218, 178, 54), (210, 214, 226),
            (62, 146, 86), (132, 64, 168), (54, 62, 82), (210, 114, 48),
        )
        skin_cols = ((214, 168, 134), (176, 128, 96), (118, 82, 58), (232, 192, 160))
        for tier, row_y in enumerate(range(54, 265, 22)):
            dim = 0.42 + 0.48 * (tier / 10.0)
            pygame.draw.rect(surf, (int(14 * dim), int(18 * dim), int(34 * dim)), (0, row_y + 10, WINDOW_W, 12))
            x = self._rng.randint(-8, 12)
            while x < WINDOW_W + 16:
                sc = shirt_cols[self._rng.randrange(len(shirt_cols))]
                sk = skin_cols[self._rng.randrange(len(skin_cols))]
                sc_d = (int(sc[0] * dim), int(sc[1] * dim), int(sc[2] * dim))
                sk_d = (int(sk[0] * dim), int(sk[1] * dim), int(sk[2] * dim))
                # Shoulders + head
                pygame.draw.ellipse(surf, sc_d, (x - 10, row_y + 3, 20, 18))
                pygame.draw.circle(surf, sk_d, (x, row_y), 6)
                # Occasional raised cheering arms
                if self._rng.random() < 0.16:
                    pygame.draw.line(surf, sk_d, (x - 7, row_y + 6), (x - 11, row_y - 7), 3)
                    pygame.draw.line(surf, sk_d, (x + 7, row_y + 6), (x + 11, row_y - 7), 3)
                x += self._rng.randint(15, 23)

        # Ringside dark blue concrete floor below barricade
        pygame.draw.rect(surf, (18, 24, 42), (0, 275, WINDOW_W, WINDOW_H - 275))
        # Guardrail barricade bar
        pygame.draw.rect(surf, (38, 46, 66), (0, 266, WINDOW_W, 14))
        pygame.draw.line(surf, (118, 132, 162), (0, 266), (WINDOW_W, 266), 2)
        for gx in range(20, WINDOW_W, 56):
            pygame.draw.line(surf, (22, 28, 44), (gx, 268), (gx, 280), 3)

        return surf

    def _ring_quad(self, sim, ox: int, oy: int) -> Tuple[Tuple[int, int], ...]:
        """Project `sim.ring`'s EXACT 4 mat corners into native 1280x720 screen space."""
        ring = sim.ring
        cam = sim.camera
        mat_oy = 0.0 if sim.reduced_motion else float(getattr(ring, "mat_bounce", 0.0))
        lx_t, rx_t = ring.bounds_at_y(ring.min_y)
        lx_b, rx_b = ring.bounds_at_y(ring.max_y)
        # Visual rope posts sit slightly outside the walkable bounds so fighters stay cleanly inside
        pad_x = 18.0
        pad_yt = 12.0
        pad_yb = 14.0
        pts_w = (
            (lx_t - pad_x, ring.min_y - pad_yt + mat_oy),
            (rx_t + pad_x, ring.min_y - pad_yt + mat_oy),
            (rx_b + pad_x, ring.max_y + pad_yb + mat_oy),
            (lx_b - pad_x, ring.max_y + pad_yb + mat_oy),
        )
        return tuple(
            (int(round(cam.world_to_screen(wx, wy)[0])) + ox, int(round(cam.world_to_screen(wx, wy)[1])) + oy)
            for wx, wy in pts_w
        )

    def draw_back(self, screen: pygame.Surface, sim, ox: int = 0, oy: int = 0, dt: float = 0.016) -> None:
        """Draw native 1280x720 HD crowd, flashbulbs, spotlights, mat, apron, back & side ropes."""
        st = THEME_STYLES.get(getattr(sim, "ring_theme", "CLASSIC WWF"), THEME_STYLES["CLASSIC WWF"])
        cam = sim.camera
        ring = sim.ring

        # 1. Crowd backdrop + camera flashbulbs
        screen.blit(self._crowd_surf, (ox // 3, oy // 3))
        if self._rng.random() < 0.18:
            self._flashes.append((self._rng.randint(30, WINDOW_W - 30), self._rng.randint(46, 255), 0.14))
        next_f = []
        for fx, fy, ft in self._flashes:
            nt = ft - dt
            if nt > 0.0:
                next_f.append((fx, fy, nt))
                pygame.draw.circle(screen, (255, 252, 232), (fx, fy), 6)
                pygame.draw.circle(screen, (255, 255, 255), (fx, fy), 2)
        self._flashes = next_f

        # 2. Volumetric overhead arena spotlight beams
        beam_s = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
        bc = st["beam"]
        pygame.draw.polygon(beam_s, (*bc, 18), [(260, 0), (460, 0), (760, 580), (420, 580)])
        pygame.draw.polygon(beam_s, (*bc, 18), [(820, 0), (1020, 0), (860, 580), (520, 580)])
        screen.blit(beam_s, (0, 0))

        tl, tr, br, bl = self._ring_quad(sim, ox, oy)
        z_sc = float(cam.zoom)

        # 3. Ringside Steel Steps (bottom-left) & Broadcast Announce Table (bottom-right)
        step_x, step_y = bl[0] - int(72 * z_sc), bl[1] + int(32 * z_sc)
        pygame.draw.rect(screen, (118, 126, 142), (step_x, step_y, int(68 * z_sc), int(48 * z_sc)), border_radius=4)
        pygame.draw.rect(screen, (164, 174, 192), (step_x + 4, step_y + 4, int(60 * z_sc), int(14 * z_sc)), border_radius=2)
        pygame.draw.rect(screen, (42, 48, 60), (step_x, step_y, int(68 * z_sc), int(48 * z_sc)), 2, border_radius=4)

        tbl_r = pygame.Rect(br[0] - int(170 * z_sc), br[1] + int(82 * z_sc), int(210 * z_sc), int(52 * z_sc))
        pygame.draw.rect(screen, (24, 30, 48), tbl_r, border_radius=6)
        pygame.draw.rect(screen, (72, 86, 124), tbl_r, 2, border_radius=6)
        pygame.draw.rect(screen, (42, 54, 82), (tbl_r.left + 18, tbl_r.top + 8, 44, 20), border_radius=3)
        pygame.draw.rect(screen, (42, 54, 82), (tbl_r.right - 62, tbl_r.top + 8, 44, 20), border_radius=3)

        # 4. Ring Apron / Pleated Skirt (under front edge)
        apron_h = int(96 * z_sc)
        apron_poly = (
            (bl[0] - 8, bl[1]),
            (br[0] + 8, br[1]),
            (br[0] + 16, br[1] + apron_h),
            (bl[0] - 16, bl[1] + apron_h),
        )
        pygame.draw.polygon(screen, st["apron"], apron_poly)
        # Subtle vertical pleats on ring skirt
        for k in range(1, 16):
            u = k / 16.0
            px_t = int(bl[0] + (br[0] - bl[0]) * u)
            px_b = int((bl[0] - 16) + ((br[0] + 16) - (bl[0] - 16)) * u)
            pygame.draw.line(screen, (max(0, st["apron"][0] - 10), max(0, st["apron"][1] - 10), max(0, st["apron"][2] - 10)),
                             (px_t, bl[1] + 6), (px_b, bl[1] + apron_h - 4), 2)
        pygame.draw.line(screen, st["trim"], (bl[0] - 8, bl[1] + 2), (br[0] + 8, br[1] + 2), 5)
        pygame.draw.polygon(screen, (10, 14, 24), apron_poly, 3)

        ap_txt = self._font_apron.render(st["apron_txt"], True, st["trim"])
        ap_cx = (bl[0] + br[0]) // 2
        ap_cy = bl[1] + apron_h // 2 + 2
        screen.blit(ap_txt, ap_txt.get_rect(center=(ap_cx, ap_cy)))

        # 5. Crisp HD Ring Canvas Mat
        pygame.draw.polygon(screen, st["mat"], (tl, tr, br, bl))
        # Subtle mat spotlight glow in center
        mcx = (tl[0] + tr[0] + br[0] + bl[0]) // 4
        mcy = (tl[1] + tr[1] + br[1] + bl[1]) // 4
        glow = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
        pygame.draw.ellipse(glow, (255, 255, 255, 42), (mcx - int(260 * z_sc), mcy - int(115 * z_sc), int(520 * z_sc), int(230 * z_sc)))
        screen.blit(glow, (0, 0))

        # Subtle mat canvas seams
        for frac in (0.25, 0.5, 0.75):
            lx_s = int(tl[0] + (bl[0] - tl[0]) * frac)
            rx_s = int(tr[0] + (br[0] - tr[0]) * frac)
            y_s = int(tl[1] + (bl[1] - tl[1]) * frac)
            pygame.draw.line(screen, (186, 198, 214), (lx_s + 8, y_s), (rx_s - 8, y_s), 1)

        # Center mat promotion logo
        lg_s = self._font_logo.render(st["logo"], True, st["logo_col"])
        lg_s.set_alpha(150)
        screen.blit(lg_s, lg_s.get_rect(center=(mcx, mcy)))

        # Outer mat border trim
        pygame.draw.polygon(screen, (118, 134, 162), (tl, tr, br, bl), 4)

        # 6. Back Corner Posts, Turnbuckles & Back/Side Ropes (drawn BEHIND fighters!)
        post_h = int(116 * z_sc)
        for idx, (px, py) in enumerate((tl, tr)):
            pygame.draw.rect(screen, (34, 42, 62), (px - 8, py - post_h, 16, post_h + 6), border_radius=4)
            pygame.draw.rect(screen, (124, 138, 168), (px - 4, py - post_h + 2, 4, post_h), border_radius=2)
            pad_c = st["pad_l"] if idx == 0 else st["pad_r"]
            for rz in (28, 60, 92):
                ry = py - int(rz * z_sc)
                pygame.draw.rect(screen, pad_c, (px - 10, ry - 9, 20, 18), border_radius=5)
                pygame.draw.rect(screen, (14, 18, 28), (px - 10, ry - 9, 20, 18), 2, border_radius=5)

        # Rope bounce deflection from ring physics
        rb_l = float(getattr(ring, "rope_bounce", {}).get("left", 0.0)) if isinstance(getattr(ring, "rope_bounce", None), dict) else 0.0
        rb_r = float(getattr(ring, "rope_bounce", {}).get("right", 0.0)) if isinstance(getattr(ring, "rope_bounce", None), dict) else 0.0

        for rz, col in zip((92, 60, 28), st["ropes"]):
            dz = int(rz * z_sc)
            # Back rope
            pygame.draw.line(screen, (16, 20, 32), (tl[0], tl[1] - dz + 2), (tr[0], tr[1] - dz + 2), 7)
            pygame.draw.line(screen, col, (tl[0], tl[1] - dz), (tr[0], tr[1] - dz), 5)
            # Left side rope (with deflection)
            ml = ((tl[0] + bl[0]) // 2 - int(rb_l * 0.45), (tl[1] + bl[1]) // 2 - dz)
            pygame.draw.lines(screen, (16, 20, 32), False, [(tl[0], tl[1] - dz + 2), (ml[0], ml[1] + 2), (bl[0], bl[1] - dz + 2)], 7)
            pygame.draw.lines(screen, col, False, [(tl[0], tl[1] - dz), ml, (bl[0], bl[1] - dz)], 5)
            # Right side rope (with deflection)
            mr = ((tr[0] + br[0]) // 2 + int(rb_r * 0.45), (tr[1] + br[1]) // 2 - dz)
            pygame.draw.lines(screen, (16, 20, 32), False, [(tr[0], tr[1] - dz + 2), (mr[0], mr[1] + 2), (br[0], br[1] - dz + 2)], 7)
            pygame.draw.lines(screen, col, False, [(tr[0], tr[1] - dz), mr, (br[0], br[1] - dz)], 5)

    def draw_front(self, screen: pygame.Surface, sim, ox: int = 0, oy: int = 0) -> None:
        """Draw native 1280x720 HD front corner posts, turnbuckles, foreground ropes & optional Steel Cage."""
        st = THEME_STYLES.get(getattr(sim, "ring_theme", "CLASSIC WWF"), THEME_STYLES["CLASSIC WWF"])
        cam = sim.camera
        ring = sim.ring
        tl, tr, br, bl = self._ring_quad(sim, ox, oy)
        z_sc = float(cam.zoom)
        post_h = int(124 * z_sc)

        # Foreground ropes (RED top, WHITE mid, BLUE bottom — matching back ropes!)
        for rz, col in zip((92, 60, 28), st["ropes"]):
            dz = int(rz * z_sc)
            pygame.draw.line(screen, (14, 18, 28), (bl[0], bl[1] - dz + 2), (br[0], br[1] - dz + 2), 7)
            pygame.draw.line(screen, col, (bl[0], bl[1] - dz), (br[0], br[1] - dz), 5)

        # Front corner posts & turnbuckles
        for idx, (px, py) in enumerate((bl, br)):
            pygame.draw.rect(screen, (34, 42, 62), (px - 9, py - post_h, 18, post_h + 44), border_radius=4)
            pygame.draw.rect(screen, (132, 148, 180), (px - 5, py - post_h + 2, 4, post_h + 38), border_radius=2)
            pad_c = st["pad_l"] if idx == 0 else st["pad_r"]
            for rz in (28, 60, 92):
                ry = py - int(rz * z_sc)
                pygame.draw.rect(screen, pad_c, (px - 11, ry - 9, 22, 18), border_radius=5)
                pygame.draw.rect(screen, (14, 18, 28), (px - 11, ry - 9, 22, 18), 2, border_radius=5)

        # Steel Cage overlay (clean anti-aliased steel mesh aligned to the exact 4 ring posts!)
        if getattr(ring, "steel_cage", False):
            cage_h = int(215 * z_sc)
            cage_s = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
            # Back wall
            pygame.draw.rect(cage_s, (160, 174, 196, 65), (tl[0], tl[1] - cage_h, tr[0] - tl[0], cage_h), 3)
            for gx in range(tl[0], tr[0], 32):
                pygame.draw.line(cage_s, (175, 190, 212, 85), (gx, tl[1] - cage_h), (gx, tl[1]), 2)
            for gy in range(tl[1] - cage_h, tl[1], 32):
                pygame.draw.line(cage_s, (175, 190, 212, 85), (tl[0], gy), (tr[0], gy), 2)
            # Front wall (translucent so wrestlers stay crystal clear!)
            for gx in range(bl[0], br[0], 44):
                pygame.draw.line(cage_s, (186, 200, 222, 48), (gx, bl[1] - cage_h), (gx, bl[1]), 2)
            for gy in range(bl[1] - cage_h, bl[1], 44):
                pygame.draw.line(cage_s, (186, 200, 222, 48), (bl[0], gy), (br[0], gy), 2)
            # Heavy steel corner pillars & top rails
            for px, py in (tl, tr, bl, br):
                pygame.draw.line(cage_s, (182, 196, 216, 220), (px, py - cage_h), (px, py), 5)
            pygame.draw.polygon(cage_s, (182, 196, 216, 220),
                                [(tl[0], tl[1] - cage_h), (tr[0], tr[1] - cage_h), (br[0], br[1] - cage_h), (bl[0], bl[1] - cage_h)], 4)
            screen.blit(cage_s, (0, 0))
