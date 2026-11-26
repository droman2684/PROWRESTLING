"""Supersampled HD Painterly Fire Pro Body-Part Baker & Textured Skeletal Renderer.

Combines each Legend's REAL high-res painted Fire Pro head (`assets/heads/`) with
2x-supersampled, organic comic-inked painterly muscular body parts (seamless deltoids,
sculpted clenched fists, curved pecs & 6-pack abs, anatomical trunks/singlets/kilt/emblems,
contoured kneepads/knee braces, laced leather wrestling boots) driven at 60 FPS!
"""

from __future__ import annotations

import json
import math
import os
import pygame

from wrestler_profiles import PROFILES

INK = (20, 17, 22)
SS = 2  # 2x supersampling -> smoothscale down to crisp native 1:1 HD anti-aliased artwork!


def _blend_rgb(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _warm_lift(rgb: tuple[int, int, int], boost: float = 1.12) -> tuple[int, int, int]:
    return (
        min(252, int(rgb[0] * boost + 6)),
        min(242, int(rgb[1] * boost + 4)),
        min(230, int(rgb[2] * (boost - 0.02) + 2)),
    )


def _darken_tones(tones: tuple, factor: float = 0.80) -> tuple:
    return tuple(
        (max(10, int(c[0] * factor)), max(10, int(c[1] * factor)), max(12, int(c[2] * (factor + 0.02))))
        for c in tones
    )


def _draw_painterly_capsule(
    surf: pygame.Surface,
    p0: tuple[float, float],
    p1: tuple[float, float],
    r0: float,
    r1: float,
    tones: tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]],
    belly: float = 1.08,
    belly_pos: float = 0.42,
    outline_w: float = 2.8,
    light_side: float = 1.0,
) -> None:
    """Draw a smooth multi-stop painterly shaded muscular limb segment with crisp comic ink contour."""
    base, hi, sh = tones
    deep = _blend_rgb(sh, (22, 16, 20), 0.34)
    mid_hi = _blend_rgb(base, hi, 0.55)

    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = max(1.0, math.hypot(dx, dy))
    nx, ny = -dy / length, dx / length

    def build_contour(pad: float, shift_n: float = 0.0, width_mult: float = 1.0) -> list[tuple[float, float]]:
        steps = 12
        left_pts = []
        right_pts = []
        for i in range(steps + 1):
            t = i / steps
            bulge = (
                math.sin(min(1.0, t / max(0.15, belly_pos)) * math.pi * 0.5)
                if t <= belly_pos
                else math.cos(((t - belly_pos) / max(0.15, 1.0 - belly_pos)) * math.pi * 0.5)
            )
            r = (r0 * (1.0 - t) + r1 * t) * (1.0 + (belly - 1.0) * (bulge ** 1.15)) * width_mult + pad
            cx = p0[0] + dx * t + nx * shift_n
            cy = p0[1] + dy * t + ny * shift_n
            left_pts.append((cx + nx * r, cy + ny * r))
            right_pts.append((cx - nx * r, cy - ny * r))
        cap1, cap0 = [], []
        ang_d = math.atan2(dy, dx)
        for k in range(1, 6):
            a = ang_d - math.pi * 0.5 + (k / 6.0) * math.pi
            rc1 = r1 * width_mult + pad
            cap1.append((p1[0] + nx * shift_n + math.cos(a) * rc1, p1[1] + ny * shift_n + math.sin(a) * rc1))
        for k in range(1, 6):
            a = ang_d + math.pi * 0.5 + (k / 6.0) * math.pi
            rc0 = r0 * width_mult + pad
            cap0.append((p0[0] + nx * shift_n + math.cos(a) * rc0, p0[1] + ny * shift_n + math.sin(a) * rc0))
        return left_pts + cap1 + list(reversed(right_pts)) + cap0

    if outline_w > 0:
        pygame.draw.polygon(surf, INK, build_contour(outline_w))
    pygame.draw.polygon(surf, deep, build_contour(0.0))
    ls = light_side
    pygame.draw.polygon(surf, sh, build_contour(-0.5, shift_n=ls * (r0 * 0.08), width_mult=0.94))
    pygame.draw.polygon(surf, base, build_contour(-1.0, shift_n=ls * (r0 * 0.22), width_mult=0.78))
    pygame.draw.polygon(surf, mid_hi, build_contour(-1.8, shift_n=ls * (r0 * 0.36), width_mult=0.52))
    pygame.draw.polygon(surf, hi, build_contour(-2.4, shift_n=ls * (r0 * 0.46), width_mult=0.26))


def _bake_supersampled(w_hd: int, h_hd: int, draw_fn) -> pygame.Surface:
    hi_surf = pygame.Surface((w_hd * SS, h_hd * SS), pygame.SRCALPHA)
    draw_fn(hi_surf, SS)
    return pygame.transform.smoothscale(hi_surf, (w_hd, h_hd))


class HDWrestlerRig:
    """Pre-baked HD Painterly Fire Pro body parts + REAL painted heads for one Legend/Referee."""

    def __init__(self, roster_id: str, assets_dir: str, heads_meta: dict) -> None:
        self.roster_id = roster_id
        self.prof = PROFILES.get(roster_id, PROFILES["bret"])
        self.scale = self.prof["scale"]
        self.bulk = self.prof["bulk"]

        # Warm-lifted sampled Fire Pro skin palette so body matches real painted head seamlessly!
        meta = heads_meta.get(roster_id, {})
        if "skin" in meta and len(meta["skin"]) == 3:
            raw_b, raw_h, raw_s = [tuple(c) for c in meta["skin"]]
            b = _warm_lift(raw_b, 1.14)
            h = _warm_lift(raw_h, 1.06)
            s = _warm_lift(raw_s, 1.08)
            self.skin = (b, h, s)
        else:
            self.skin = self.prof["skin"]

        heads_dir = os.path.join(assets_dir, "heads")
        raw_n = pygame.image.load(os.path.join(heads_dir, f"{roster_id}_normal.png")).convert_alpha()
        raw_p = pygame.image.load(os.path.join(heads_dir, f"{roster_id}_pain.png")).convert_alpha()

        head_scale = 0.75 * self.scale
        self.head_normal = pygame.transform.smoothscale(
            raw_n, (max(8, int(raw_n.get_width() * head_scale)), max(8, int(raw_n.get_height() * head_scale)))
        )
        self.head_pain = pygame.transform.smoothscale(
            raw_p, (max(8, int(raw_p.get_width() * head_scale)), max(8, int(raw_p.get_height() * head_scale)))
        )
        npiv = meta.get("normal_pivot", [raw_n.get_width() // 2, raw_n.get_height() - 6])
        ppiv = meta.get("pain_pivot", [raw_p.get_width() // 2, raw_p.get_height() - 6])
        self.head_norm_piv = (npiv[0] * head_scale, npiv[1] * head_scale)
        self.head_pain_piv = (ppiv[0] * head_scale, ppiv[1] * head_scale)

        self.torso = self._bake_torso()
        self.uarm_f = self._bake_upper_arm(darken=False)
        self.uarm_b = self._bake_upper_arm(darken=True)
        self.farm_f = self._bake_forearm(darken=False, open_hand=False)
        self.farm_f_open = self._bake_forearm(darken=False, open_hand=True)
        self.farm_b = self._bake_forearm(darken=True, open_hand=False)
        self.farm_b_open = self._bake_forearm(darken=True, open_hand=True)
        self.thigh_f = self._bake_thigh(darken=False)
        self.thigh_b = self._bake_thigh(darken=True)
        self.calf_f = self._bake_calf_and_boot(darken=False)
        self.calf_b = self._bake_calf_and_boot(darken=True)
        self.chair = self._bake_steel_chair()

    def _bake_torso(self) -> tuple[pygame.Surface, tuple[float, float]]:
        """Sculpted anatomical Fire Pro torso (broad traps, curved chest, 6-pack abs, curved briefs/singlet/kilt)."""
        w, h = 80, 86
        px, py = w * 0.5, h - 18.0
        s, bk = self.scale, self.bulk
        prof = self.prof
        attire = prof["attire_type"]
        skin = self.skin
        upper = prof["top_col"] if attire in ("singlet_tights", "referee") else skin
        bottom = prof["bottom_col"]

        def draw(surf: pygame.Surface, k: float) -> None:
            cx, cy = px * k, py * k
            torso_h = 47.0 * s * k
            sh_b = 15.5 * bk * s * k
            sh_f = 21.0 * bk * s * k
            ws_b = 11.4 * bk * s * k
            ws_f = 13.0 * bk * s * k
            hp_w = 14.5 * bk * s * k

            chest_y = cy - torso_h
            pec_y = cy - torso_h * 0.70
            waist_y = cy - torso_h * 0.28

            # Broad sloping pro-wrestler trapezius & muscular neck base (no skinny stick neck!)
            trap_poly = [
                (cx - sh_b * 0.72, chest_y + 2.0 * k),
                (cx - 5.5 * s * k, chest_y - 7.5 * s * k),
                (cx + 8.5 * s * k, chest_y - 7.5 * s * k),
                (cx + sh_f * 0.72, chest_y + 2.0 * k),
            ]
            pygame.draw.polygon(surf, INK, [(x, y) for x, y in trap_poly], int(5.4 * k))
            pygame.draw.polygon(surf, skin[2], trap_poly)
            pygame.draw.polygon(surf, skin[0], [
                (cx - sh_b * 0.50, chest_y + 2.0 * k),
                (cx - 3.5 * s * k, chest_y - 6.5 * s * k),
                (cx + 7.5 * s * k, chest_y - 6.5 * s * k),
                (cx + sh_f * 0.65, chest_y + 2.0 * k),
            ])

            ub_b, ub_h, ub_s = upper
            ub_deep = _blend_rgb(ub_s, (22, 16, 20), 0.34)
            ub_mid_h = _blend_rgb(ub_b, ub_h, 0.55)

            # Smooth curved anatomical V-taper silhouette (12 vertices — zero harsh corners!)
            def torso_poly(pad: float = 0.0) -> list[tuple[float, float]]:
                return [
                    (cx - sh_b * 0.66 - pad, chest_y - 1.0 * k - pad),
                    (cx + sh_f * 0.64 + pad, chest_y - 0.5 * k - pad),
                    (cx + sh_f * 0.96 + pad, chest_y + torso_h * 0.14),
                    (cx + sh_f + pad, pec_y),
                    (cx + (sh_f + ws_f) * 0.48 + pad, (pec_y + waist_y) * 0.5),
                    (cx + ws_f + pad, waist_y),
                    (cx + hp_w + pad, cy + 5.0 * k + pad),
                    (cx + 2.0 * k, cy + 10.0 * k + pad),
                    (cx - hp_w - pad, cy + 5.0 * k + pad),
                    (cx - ws_b - pad, waist_y),
                    (cx - (sh_b + ws_b) * 0.50 - pad, (pec_y + waist_y) * 0.5),
                    (cx - sh_b - pad, pec_y),
                ]

            pygame.draw.polygon(surf, INK, torso_poly(3.0))
            pygame.draw.polygon(surf, ub_deep, torso_poly(0.0))

            mid_poly = [
                (cx - sh_b * 0.35, chest_y),
                (cx + sh_f * 0.62, chest_y),
                (cx + sh_f * 0.94, pec_y),
                (cx + ws_f - 1.0 * k, waist_y),
                (cx + hp_w - 1.2 * k, cy + 4.0 * k),
                (cx - hp_w * 0.42, cy + 4.0 * k),
                (cx - ws_b * 0.42, waist_y),
                (cx - sh_b * 0.44, pec_y),
            ]
            pygame.draw.polygon(surf, ub_b, mid_poly)

            # Sculpted Pectorals + sternum contour + warm highlight
            pec_r = pygame.Rect(int(cx + 1.5 * k), int(chest_y + 3.5 * k), int(sh_f * 0.82), int(torso_h * 0.34))
            pec_l = pygame.Rect(int(cx - sh_b * 0.58), int(chest_y + 4.5 * k), int(sh_b * 0.72), int(torso_h * 0.32))
            pygame.draw.ellipse(surf, ub_mid_h, pec_r)
            pygame.draw.ellipse(surf, ub_h, pec_r.inflate(-int(5 * k), -int(5 * k)))
            pygame.draw.ellipse(surf, ub_s, pec_l)
            pygame.draw.arc(surf, ub_deep, pec_r.inflate(int(2 * k), int(2 * k)), math.pi * 1.08, math.pi * 1.92, int(2.4 * k))
            pygame.draw.line(surf, ub_s, (cx + 1.8 * k, chest_y + 6 * k), (cx + 1.8 * k, pec_y + 7 * k), int(1.6 * k))

            if attire not in ("singlet_tights", "referee"):
                for row_i in range(3):
                    ay = pec_y + (9.0 + row_i * 6.2) * s * k
                    ab_r = pygame.Rect(int(cx + 2.5 * k), int(ay), int(7.2 * bk * s * k), int(5.0 * s * k))
                    ab_l = pygame.Rect(int(cx - 5.2 * bk * s * k), int(ay), int(6.2 * bk * s * k), int(5.0 * s * k))
                    pygame.draw.ellipse(surf, ub_mid_h, ab_r)
                    pygame.draw.ellipse(surf, ub_b, ab_l)
                    pygame.draw.arc(surf, ub_s, ab_r, math.pi * 1.15, math.pi * 1.85, int(1.5 * k))
                if prof["tattoo"]:
                    for ti in range(4):
                        ty = chest_y + (4 + ti * 3.4) * k
                        pygame.draw.arc(
                            surf, (38, 34, 42),
                            pygame.Rect(int(cx + 3 * k), int(ty), int(14 * k), int(8 * k)),
                            0.2, 2.5, int(2.1 * k),
                        )

            if prof["rib_tape"]:
                t_poly = [
                    (cx - ws_b - 1.0 * k, pec_y + 8.0 * k),
                    (cx + ws_f + 1.5 * k, pec_y + 8.0 * k),
                    (cx + ws_f + 1.0 * k, waist_y + 3.0 * k),
                    (cx - ws_b - 1.0 * k, waist_y + 3.0 * k),
                ]
                pygame.draw.polygon(surf, (234, 236, 242), t_poly)
                pygame.draw.polygon(surf, (196, 200, 212), [t_poly[0], (cx, t_poly[0][1]), (cx, t_poly[3][1]), t_poly[3]])
                for ry in range(3):
                    ly = pec_y + (11.0 + ry * 4.2) * k
                    pygame.draw.line(surf, (158, 164, 178), (cx - ws_b, ly), (cx + ws_f, ly + 1.5 * k), int(1.3 * k))
                pygame.draw.polygon(surf, INK, t_poly, int(1.8 * k))

            if attire == "singlet_tights":
                scoop = [
                    (cx - 3.0 * k, chest_y - 1.5 * k),
                    (cx + 12.0 * k, chest_y - 1.0 * k),
                    (cx + 5.5 * k, pec_y + 3.5 * k),
                ]
                pygame.draw.polygon(surf, skin[0], scoop)
                pygame.draw.polygon(surf, skin[1], [scoop[0], (cx + 8.0 * k, chest_y), (cx + 5.0 * k, pec_y - 0.5 * k)])
                pygame.draw.lines(surf, INK, False, [scoop[0], scoop[2], scoop[1]], int(2.0 * k))
                em = prof["emblem"]
                ecx, ecy = cx + 4.8 * k, pec_y + 9.5 * k
                if em == "winged_heart":
                    pygame.draw.polygon(surf, (242, 244, 248), [(ecx - 7 * k, ecy), (ecx, ecy - 4 * k), (ecx + 7 * k, ecy), (ecx, ecy + 5 * k)])
                    pygame.draw.circle(surf, (232, 62, 152), (int(ecx), int(ecy)), int(3.2 * k))
                    pygame.draw.circle(surf, INK, (int(ecx), int(ecy)), int(3.2 * k), int(1.3 * k))
                elif em == "scorpion":
                    pygame.draw.line(surf, (238, 242, 248), (ecx - 5 * k, ecy - 4 * k), (ecx + 5 * k, ecy + 4 * k), int(2.2 * k))
                    pygame.draw.line(surf, (238, 242, 248), (ecx - 5 * k, ecy + 4 * k), (ecx + 5 * k, ecy - 4 * k), int(2.2 * k))
                    pygame.draw.circle(surf, (238, 242, 248), (int(ecx), int(ecy)), int(3.0 * k))
                elif em == "nwo_stripe":
                    box = pygame.Rect(int(ecx - 8.5 * k), int(ecy - 4.5 * k), int(17 * k), int(9 * k))
                    pygame.draw.rect(surf, (244, 246, 250), box, border_radius=int(2 * k))
                    pygame.draw.rect(surf, INK, box, int(1.5 * k), border_radius=int(2 * k))
                    pygame.draw.line(surf, (20, 22, 26), (box.left + 3 * k, box.centery), (box.right - 3 * k, box.centery), int(2.4 * k))
                elif em == "danger_v":
                    pygame.draw.lines(surf, prof["trim_col"], False, [(cx - 9 * k, chest_y + 6 * k), (ecx, ecy + 4 * k), (cx + 12 * k, chest_y + 6 * k)], int(2.8 * k))

            if attire == "referee":
                for frac in (-0.64, -0.32, 0.0, 0.34, 0.68):
                    tx = cx + frac * sh_f
                    bx = cx + frac * ws_f
                    pygame.draw.line(surf, (22, 24, 30), (tx, chest_y + 1 * k), (bx, waist_y + 2 * k), int(3.0 * k))
                pygame.draw.line(surf, (22, 24, 30), (cx - 6 * k, chest_y), (cx + 9 * k, chest_y), int(3.2 * k))

            # Anatomical Wrestling Briefs / Tights Waist / Tartan Kilt
            bt_b, bt_h, bt_s = bottom
            if attire == "kilt":
                kilt = [
                    (cx - ws_b - 1.5 * k, waist_y - 1.0 * k),
                    (cx + ws_f + 1.5 * k, waist_y - 1.0 * k),
                    (cx + hp_w + 5.5 * k, cy + 12.5 * k),
                    (cx - hp_w - 5.5 * k, cy + 12.5 * k),
                ]
                pygame.draw.polygon(surf, bt_b, kilt)
                for fx in (-0.6, -0.2, 0.2, 0.6):
                    pygame.draw.line(surf, prof["trim_col"], (cx + fx * ws_f, waist_y), (cx + fx * (hp_w + 4 * k), cy + 12 * k), int(2.4 * k))
                for fy in (0.35, 0.72):
                    ly = waist_y + (cy + 12 * k - waist_y) * fy
                    pygame.draw.line(surf, (22, 34, 72), (cx - hp_w - 2 * k, ly), (cx + hp_w + 2 * k, ly), int(2.0 * k))
                pygame.draw.polygon(surf, INK, kilt, int(2.4 * k))
            else:
                # Curved pro-wrestling trunks V-cut across hips!
                trunks = [
                    (cx - ws_b - 1.0 * k, waist_y - 1.0 * k),
                    (cx + ws_f + 1.0 * k, waist_y - 1.0 * k),
                    (cx + hp_w + 1.0 * k, cy + 3.5 * k),
                    (cx + 5.5 * k, cy + 11.0 * k),
                    (cx - 2.0 * k, cy + 11.0 * k),
                    (cx - hp_w - 1.0 * k, cy + 5.5 * k),
                ]
                pygame.draw.polygon(surf, bt_s, trunks)
                hi_tr = [
                    (cx - ws_b * 0.25, waist_y),
                    (cx + ws_f + 0.5 * k, waist_y),
                    (cx + hp_w + 0.3 * k, cy + 3.2 * k),
                    (cx + 5.0 * k, cy + 10.2 * k),
                    (cx - 1.5 * k, cy + 10.2 * k),
                    (cx - hp_w * 0.32, cy + 5.0 * k),
                ]
                pygame.draw.polygon(surf, bt_b, hi_tr)
                pygame.draw.ellipse(surf, bt_h, pygame.Rect(int(cx + 1.5 * k), int(waist_y + 2 * k), int(ws_f * 0.78), int(6.5 * k)))
                if prof["trim_col"]:
                    pygame.draw.line(surf, prof["trim_col"], (cx - ws_b, waist_y + 1.2 * k), (cx + ws_f, waist_y + 1.2 * k), int(2.8 * k))
                if prof["tattoo"]:
                    pygame.draw.polygon(
                        surf, (244, 214, 96),
                        [(cx + 2 * k, cy + 1 * k), (cx + 9 * k, cy + 1 * k), (cx + 6 * k, cy + 7 * k)],
                    )
                pygame.draw.polygon(surf, INK, trunks, int(2.4 * k))

        return _bake_supersampled(w, h, draw), (px, py)

    def _bake_upper_arm(self, darken: bool) -> tuple[pygame.Surface, tuple[float, float]]:
        """Seamless organic deltoid + peaked bicep + tricep sweep (ZERO action-figure ball-joint ring!)."""
        w, h = 42, 54
        piv = (w * 0.5, 13.0)
        s, bk = self.scale, self.bulk
        prof = self.prof
        tones = prof["top_col"] if prof["attire_type"] == "referee" else self.skin
        if darken:
            tones = _darken_tones(tones, 0.80)
        bone_len = 28.0 * s

        def draw(surf: pygame.Surface, k: float) -> None:
            cx, cy = piv[0] * k, piv[1] * k
            p0 = (cx, cy - 1.0 * k)
            p1 = (cx, cy + bone_len * k)
            # Single seamless sculpted deltoid-into-bicep contour (NO black ring cutting shoulder!)
            _draw_painterly_capsule(surf, p0, p1, 9.6 * bk * s * k, 6.4 * bk * s * k, tones, belly=1.10, belly_pos=0.22, outline_w=2.8)
            base, hi, sh = tones
            # Subtle warm deltoid highlight + soft interior muscle V-crease (realistic Fire Pro anatomy!)
            pygame.draw.ellipse(
                surf, hi,
                pygame.Rect(int(cx + 0.5 * k), int(cy - 6.0 * s * k), int(6.5 * bk * s * k), int(10.5 * s * k)),
            )
            pygame.draw.arc(
                surf, sh,
                pygame.Rect(int(cx - 7.5 * bk * s * k), int(cy + 1.5 * s * k), int(15.0 * bk * s * k), int(11.0 * s * k)),
                math.pi * 1.18, math.pi * 1.82, int(1.6 * k),
            )

            if prof["attire_type"] == "referee":
                for ox in (-4.0, 0.0, 4.0):
                    pygame.draw.line(surf, (22, 24, 30), (cx + ox * k, cy - 5 * k), (cx + ox * k, cy + bone_len * 0.65 * k), int(2.2 * k))
            if prof["tattoo"] and not darken:
                pygame.draw.circle(surf, (38, 34, 42), (int(cx + 1.5 * k), int(cy + bone_len * 0.42 * k)), int(4.4 * s * k))
                pygame.draw.circle(surf, base, (int(cx + 1.5 * k), int(cy + bone_len * 0.42 * k)), int(1.6 * s * k))
            if prof["tassels"]:
                ty = cy + bone_len * 0.52 * k
                pygame.draw.line(surf, prof["tassels"][0], (cx - 7 * s * k, ty), (cx + 7 * s * k, ty), int(3.0 * k))
                for ti, tcol in enumerate(prof["tassels"]):
                    ox = (-5.5 + ti * 3.2) * s * k
                    pygame.draw.line(surf, INK, (cx + ox, ty), (cx + ox - 4 * k, ty + 16 * s * k), int(3.4 * k))
                    pygame.draw.line(surf, tcol, (cx + ox, ty), (cx + ox - 4 * k, ty + 16 * s * k), int(2.0 * k))

        return _bake_supersampled(w, h, draw), piv

    def _bake_forearm(self, darken: bool, open_hand: bool) -> tuple[pygame.Surface, tuple[float, float]]:
        """Sculpted forearm + elbow pad + taped wrist + realistic anatomical clenched boxing fist (NOT a round ball!)."""
        w, h = 42, 58
        piv = (w * 0.5, 11.0)
        s, bk = self.scale, self.bulk
        prof = self.prof
        tones = _darken_tones(self.skin, 0.80) if darken else self.skin
        bone_len = 26.5 * s

        def draw(surf: pygame.Surface, k: float) -> None:
            cx, cy = piv[0] * k, piv[1] * k
            p0 = (cx, cy)
            p1 = (cx, cy + bone_len * k)
            _draw_painterly_capsule(surf, p0, p1, 6.6 * bk * s * k, 4.6 * bk * s * k, tones, belly=1.12, belly_pos=0.30, outline_w=2.8)

            if prof["elbow_pad"] is not None:
                ep = _darken_tones(prof["elbow_pad"], 0.80) if darken else prof["elbow_pad"]
                r_ep = int(7.0 * bk * s * k)
                er = pygame.Rect(int(cx - r_ep), int(cy - r_ep * 0.65), r_ep * 2, int(r_ep * 1.35))
                pygame.draw.ellipse(surf, INK, er.inflate(int(4 * k), int(4 * k)))
                pygame.draw.ellipse(surf, ep[0], er)
                pygame.draw.ellipse(surf, ep[1], pygame.Rect(int(cx - r_ep * 0.3), int(cy - r_ep * 0.45), int(r_ep * 0.8), int(r_ep * 0.65)))

            if prof["wrist_tape"]:
                wt = prof["wrist_tape"]
                if darken:
                    wt = (int(wt[0] * 0.82), int(wt[1] * 0.82), int(wt[2] * 0.84))
                wy0 = cy + bone_len * 0.62 * k
                wh = bone_len * 0.28 * k
                wr = pygame.Rect(int(cx - 5.2 * bk * s * k), int(wy0), int(10.4 * bk * s * k), int(wh))
                pygame.draw.rect(surf, INK, wr.inflate(int(4 * k), int(3 * k)), border_radius=int(2 * k))
                pygame.draw.rect(surf, wt, wr, border_radius=int(2 * k))
                pygame.draw.line(surf, _blend_rgb(wt, (20, 22, 28), 0.22), (wr.left, wr.centery), (wr.right, wr.centery), int(1.3 * k))

            # Realistic anatomical clenched fist or open grappling hand (sculpted polygon — NO round sphere!)
            hx, hy = cx, cy + (bone_len + 1.5 * s) * k
            base, hi, sh = tones
            fw = 6.2 * bk * s * k
            fh = (11.5 if open_hand else 9.2) * s * k
            if open_hand:
                hand_poly = [
                    (hx - fw * 0.75, hy - 1.5 * k),
                    (hx + fw * 0.85, hy - 1.5 * k),
                    (hx + fw * 1.15, hy + fh * 0.48),
                    (hx + fw * 0.80, hy + fh),
                    (hx - fw * 0.65, hy + fh * 0.92),
                    (hx - fw * 0.95, hy + fh * 0.35),
                ]
            else:
                # Squared muscular boxing fist with angled knuckles & tucked thumb!
                hand_poly = [
                    (hx - fw * 0.72, hy - 1.5 * k),
                    (hx + fw * 0.78, hy - 1.5 * k),
                    (hx + fw * 1.05, hy + fh * 0.38),
                    (hx + fw * 0.88, hy + fh * 0.92),
                    (hx - fw * 0.25, hy + fh),
                    (hx - fw * 0.96, hy + fh * 0.72),
                    (hx - fw * 0.92, hy + fh * 0.24),
                ]
            pygame.draw.polygon(surf, INK, hand_poly, int(5.0 * k))
            pygame.draw.polygon(surf, sh, hand_poly)
            inner_h = [(hx + (x - hx) * 0.82 + 0.8 * k, hy + (y - hy) * 0.82) for x, y in hand_poly]
            pygame.draw.polygon(surf, base, inner_h)
            pygame.draw.line(surf, hi, (hx + fw * 0.35, hy + fh * 0.12), (hx + fw * 0.65, hy + fh * 0.72), int(2.2 * k))
            # Subtle curled finger/knuckle ink lines
            pygame.draw.line(surf, sh, (hx - fw * 0.45, hy + fh * 0.48), (hx + fw * 0.60, hy + fh * 0.48), int(1.4 * k))
            pygame.draw.line(surf, sh, (hx - fw * 0.25, hy + fh * 0.72), (hx + fw * 0.55, hy + fh * 0.72), int(1.2 * k))

        return _bake_supersampled(w, h, draw), piv

    def _bake_thigh(self, darken: bool) -> tuple[pygame.Surface, tuple[float, float]]:
        w, h = 48, 64
        piv = (w * 0.5, 13.0)
        s, bk = self.scale, self.bulk
        prof = self.prof
        attire = prof["attire_type"]
        tones = prof["bottom_col"] if attire in ("singlet_tights", "tights", "referee") else self.skin
        if darken:
            tones = _darken_tones(tones, 0.80)
        bone_len = 38.5 * s

        def draw(surf: pygame.Surface, k: float) -> None:
            cx, cy = piv[0] * k, piv[1] * k
            _draw_painterly_capsule(surf, (cx, cy), (cx, cy + bone_len * k), 11.4 * bk * s * k, 8.4 * bk * s * k, tones, belly=1.12, belly_pos=0.38, outline_w=2.8)
            if attire in ("singlet_tights", "tights") and prof["trim_col"]:
                tc = prof["trim_col"]
                if darken:
                    tc = (int(tc[0] * 0.80), int(tc[1] * 0.80), int(tc[2] * 0.82))
                pygame.draw.line(surf, tc, (cx - 2.0 * k, cy + 4 * k), (cx - 1.5 * k, cy + bone_len * k - 3 * k), int(3.2 * k))
                pygame.draw.line(surf, _blend_rgb(tc, (255, 255, 255), 0.35), (cx - 2.0 * k, cy + 4 * k), (cx - 1.5 * k, cy + bone_len * k - 3 * k), int(1.1 * k))
            elif attire not in ("referee",):
                pygame.draw.arc(
                    surf, tones[2],
                    pygame.Rect(int(cx - 3 * k), int(cy + bone_len * 0.45 * k), int(12 * s * k), int(16 * s * k)),
                    math.pi * 1.1, math.pi * 1.85, int(1.6 * k),
                )

        return _bake_supersampled(w, h, draw), piv

    def _bake_calf_and_boot(self, darken: bool) -> tuple[pygame.Surface, tuple[float, float]]:
        w, h = 64, 68
        piv = (26.0, 12.0)
        s, bk = self.scale, self.bulk
        prof = self.prof
        attire = prof["attire_type"]
        shin_tones = prof["bottom_col"] if attire in ("singlet_tights", "tights", "referee") else self.skin
        boot_tones = prof["boots"]
        if darken:
            shin_tones = _darken_tones(shin_tones, 0.80)
            boot_tones = _darken_tones(boot_tones, 0.80)
        shin_len = 37.0 * s

        def draw(surf: pygame.Surface, k: float) -> None:
            cx, cy = piv[0] * k, piv[1] * k
            ankle_y = cy + shin_len * k
            boot_top_y = cy + shin_len * 0.44 * k

            _draw_painterly_capsule(surf, (cx, cy), (cx, ankle_y), 8.0 * bk * s * k, 5.4 * bk * s * k, shin_tones, belly=1.15, belly_pos=0.30, outline_w=2.8)
            _draw_painterly_capsule(surf, (cx, boot_top_y), (cx, ankle_y + 2 * k), 7.4 * s * k, 6.2 * s * k, boot_tones, belly=1.02, outline_w=2.8)

            bb, bh, bs = boot_tones
            foot_poly = [
                (cx - 7.0 * s * k, ankle_y - 3.0 * k),
                (cx + 6.5 * s * k, ankle_y - 2.0 * k),
                (cx + 21.0 * s * k, ankle_y + 3.5 * k),
                (cx + 22.5 * s * k, ankle_y + 7.5 * k),
                (cx + 19.5 * s * k, ankle_y + 10.0 * k),
                (cx - 7.5 * s * k, ankle_y + 10.0 * k),
                (cx - 8.5 * s * k, ankle_y + 4.0 * k),
            ]
            pygame.draw.polygon(surf, INK, foot_poly, int(4.8 * k))
            pygame.draw.polygon(surf, bs, foot_poly)
            pygame.draw.polygon(surf, bb, [(x, y - 1.2 * k) for x, y in foot_poly[:-2]] + [(cx - 6.0 * s * k, ankle_y + 6.5 * k)])
            pygame.draw.line(surf, bh, (cx + 4.0 * s * k, ankle_y + 0.5 * k), (cx + 16.5 * s * k, ankle_y + 4.5 * k), int(2.4 * k))
            pygame.draw.line(surf, (14, 14, 18), (cx - 7.0 * s * k, ankle_y + 9.2 * k), (cx + 20.0 * s * k, ankle_y + 9.2 * k), int(2.8 * k))

            lc = prof["boot_laces"]
            if lc:
                if darken:
                    lc = (int(lc[0] * 0.80), int(lc[1] * 0.80), int(lc[2] * 0.82))
                for li in range(4):
                    ly = boot_top_y + (4.0 + li * 4.5) * s * k
                    pygame.draw.line(surf, lc, (cx + 3.0 * s * k, ly), (cx + 7.2 * s * k, ly + 1.8 * k), int(1.5 * k))
                    pygame.draw.line(surf, lc, (cx + 3.0 * s * k, ly + 1.8 * k), (cx + 7.2 * s * k, ly), int(1.5 * k))

            if prof["tassels"]:
                for ti, tcol in enumerate(prof["tassels"]):
                    ox = (-5.0 + ti * 4.5) * s * k
                    pygame.draw.line(surf, INK, (cx + ox, boot_top_y), (cx + ox - 2 * k, boot_top_y + 13 * s * k), int(3.0 * k))
                    pygame.draw.line(surf, tcol, (cx + ox, boot_top_y), (cx + ox - 2 * k, boot_top_y + 13 * s * k), int(1.7 * k))

            if prof["kneepads"] is not None:
                kp = _darken_tones(prof["kneepads"], 0.80) if darken else prof["kneepads"]
                r_w = int(8.6 * bk * s * k)
                r_h = int(10.0 * s * k)
                kr = pygame.Rect(int(cx - r_w), int(cy - r_h * 0.42), r_w * 2, int(r_h * 1.42))
                pygame.draw.rect(surf, INK, kr.inflate(int(3.2 * k), int(3.2 * k)), border_radius=int(6 * k))
                pygame.draw.rect(surf, kp[2], kr, border_radius=int(5 * k))
                pygame.draw.rect(surf, kp[0], kr.inflate(-int(2 * k), -int(2 * k)), border_radius=int(4 * k))
                pygame.draw.ellipse(surf, kp[1], pygame.Rect(int(cx + 0.5 * k), int(cy - r_h * 0.15), int(r_w * 0.68), int(r_h * 0.62)))
                if prof["knee_braces"]:
                    pygame.draw.line(surf, (32, 34, 40), (cx - r_w, cy - r_h * 0.30), (cx + r_w, cy - r_h * 0.30), int(2.8 * k))
                    pygame.draw.line(surf, (32, 34, 40), (cx - r_w, cy + r_h * 0.82), (cx + r_w, cy + r_h * 0.82), int(2.8 * k))
                    pygame.draw.line(surf, (186, 196, 210), (cx - 1.5 * k, cy - r_h * 0.45), (cx - 1.5 * k, cy + r_h * 1.0), int(2.8 * k))
                    pygame.draw.circle(surf, (226, 232, 242), (int(cx - 1.5 * k), int(cy + 2 * k)), int(3.0 * k))
                    pygame.draw.circle(surf, INK, (int(cx - 1.5 * k), int(cy + 2 * k)), int(3.0 * k), int(1.3 * k))

        return _bake_supersampled(w, h, draw), piv

    def _bake_steel_chair(self) -> tuple[pygame.Surface, tuple[float, float]]:
        w, h = 44, 62
        piv = (w * 0.5, 10.0)

        def draw(surf: pygame.Surface, k: float) -> None:
            r = pygame.Rect(int(5 * k), int(4 * k), int((w - 10) * k), int((h - 8) * k))
            pygame.draw.rect(surf, INK, r.inflate(int(5 * k), int(5 * k)), border_radius=int(5 * k))
            pygame.draw.rect(surf, (118, 128, 146), r, border_radius=int(4 * k))
            pygame.draw.rect(surf, (164, 176, 196), pygame.Rect(r.x + int(3 * k), r.y + int(3 * k), int(r.w * 0.42), r.h - int(6 * k)), border_radius=int(3 * k))
            pygame.draw.rect(surf, (44, 50, 62), pygame.Rect(r.x + int(5 * k), r.y + int(14 * k), r.w - int(10 * k), int(14 * k)), border_radius=int(2 * k))
            pygame.draw.line(surf, (236, 242, 250), (r.left + int(3 * k), r.top + int(3 * k)), (r.right - int(3 * k), r.top + int(3 * k)), int(2.4 * k))

        return _bake_supersampled(w, h, draw), piv


_RIG_CACHE: dict[str, HDWrestlerRig] = {}
_HEADS_META: dict | None = None
_ASSETS_DIR: str = ""


def init_hd_rigs(assets_dir: str) -> None:
    global _HEADS_META, _ASSETS_DIR
    _ASSETS_DIR = assets_dir
    meta_path = os.path.join(assets_dir, "heads", "heads_meta.json")
    if os.path.exists(meta_path):
        with open(meta_path, "r", encoding="utf-8") as f:
            _HEADS_META = json.load(f)
    else:
        _HEADS_META = {}


def get_hd_rig(roster_id: str) -> HDWrestlerRig:
    if roster_id not in _RIG_CACHE:
        if not _ASSETS_DIR:
            root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            init_hd_rigs(os.path.join(root, "assets"))
        _RIG_CACHE[roster_id] = HDWrestlerRig(roster_id, _ASSETS_DIR, _HEADS_META or {})
    return _RIG_CACHE[roster_id]


def blit_rotated_part(
    dest: pygame.Surface,
    part: pygame.Surface,
    pivot_local: tuple[float, float],
    world_xy: tuple[float, float],
    angle_deg: float,
    scale: float = 1.0,
) -> None:
    w, h = part.get_size()
    off_x = pivot_local[0] - w * 0.5
    off_y = pivot_local[1] - h * 0.5
    rad = math.radians(-angle_deg)
    cos_a, sin_a = math.cos(rad), math.sin(rad)
    rot_ox = (off_x * cos_a - off_y * sin_a) * scale
    rot_oy = (off_x * sin_a + off_y * cos_a) * scale

    rot_surf = pygame.transform.rotozoom(part, angle_deg, scale)
    rc = rot_surf.get_rect(center=(int(round(world_xy[0] - rot_ox)), int(round(world_xy[1] - rot_oy))))
    dest.blit(rot_surf, rc)
