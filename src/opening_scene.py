"""WWF WrestleFest (1991)-Inspired Arcade Opening & Attract Scene.

Faithful 32-bit HD homage to the iconic Technos Japan arcade boot sequence:
  Act 1 (0.00s - 1.95s): Classic dark arcade studio emblem splash fading smoothly out.
  Act 2 (1.95s - 7.75s): Twinkling deep-space starfield with faint navy nebula wisps as a 4x3 wall
                         of 12 marquee legends materializes center-outward (starting with Hulk Hogan)
                         as 3D extruded royal-blue arcade pedestal blocks that flash electric blue
                         before snapping into crisp HD portraits with bold yellow nameplates.
  Act 3 (7.75s+):        Giant metallic beveled 3D chrome title logo ("FRONT PAGE SPORTS /
                         PRO WRESTLING") slams onto the upper portrait wall with flashbulb burst,
                         WrestleFest slam/crowd/bell impact audio, animated vertical rainbow-chrome
                         horizon reflection cycling (Emerald -> Cyan -> Blue -> Crimson -> Magenta ->
                         Gold), and a blinking classic arcade "PRESS START OR ENTER" prompt.
  Attract Loop (21.0s+): Smoothly cycles to Wave 2 (the remaining 12 legends of the 24-wrestler
                         roster) so every legend gets spotlighted in idle attract mode.

Controls:
  - Any keyboard key (except global audio hotkeys handled by AppShell) or any gamepad button
    immediately skips straight to the Home screen.
  - Respects `reduced_motion` (suppresses camera shake, bright flashbulb strobe & rapid strobing).
"""

from __future__ import annotations

import math
import random
from typing import Any
import pygame

from roster import ROSTER, ROSTER_BY_ID

WINDOW_W, WINDOW_H = 1280, 720

# Two 12-legend marquee waves covering the entire 24-wrestler roster.
# Order maps directly to WrestleFest's center-outward reveal sequence!
WAVE_1_IDS: tuple[str, ...] = (
    "hogan",      # 0: (row 1, col 1) Center-left hero — pops in FIRST like WrestleFest!
    "warrior",    # 1: (row 1, col 2) Center-right
    "macho",      # 2: (row 1, col 0) Middle-left
    "bret",       # 3: (row 1, col 3) Middle-right
    "flair",      # 4: (row 0, col 1) Top center-left
    "rock",       # 5: (row 2, col 2) Bottom center-right
    "austin",     # 6: (row 0, col 2) Top center-right
    "hbk",        # 7: (row 2, col 1) Bottom center-left
    "earthquake", # 8: (row 0, col 3) Top-right (Earthquake's classic WrestleFest corner!)
    "perfect",    # 9: (row 0, col 0) Top-left (Mr. Perfect's classic WrestleFest corner!)
    "sting",      # 10: (row 2, col 0) Bottom-left
    "jake",       # 11: (row 2, col 3) Bottom-right
)

WAVE_2_IDS: tuple[str, ...] = (
    "dibiase",
    "hall",
    "nash",
    "piper",
    "owen",
    "ddp",
    "booker",
    "yokozuna",
    "luger",
    "sid",
    "cena",
    "rude",
)

# Wave 3 spotlights newest roster additions (Isabel Roman center-stage!) alongside marquee icons
WAVE_3_IDS: tuple[str, ...] = (
    "isabel",
    "hogan",
    "bret",
    "macho",
    "austin",
    "rock",
    "hbk",
    "sting",
    "flair",
    "warrior",
    "perfect",
    "cena",
)

# Exact WrestleFest center-outward (row, col) reveal order on the 4x3 pedestal wall
REVEAL_SLOTS: tuple[tuple[int, int], ...] = (
    (1, 1),  # Center-left (Hogan!)
    (1, 2),  # Center-right (Warrior!)
    (1, 0),  # Mid-left
    (1, 3),  # Mid-right
    (0, 1),  # Top inner-left
    (2, 2),  # Bottom inner-right
    (0, 2),  # Top inner-right
    (2, 1),  # Bottom inner-left
    (0, 3),  # Top-right
    (0, 0),  # Top-left
    (2, 0),  # Bottom-left
    (2, 3),  # Bottom-right
)

# Iconic WrestleFest rainbow-chrome metallic tint stops (observed directly in attract2_f0700..f1900)
CHROME_CYCLE_COLORS: tuple[tuple[int, int, int], ...] = (
    (44, 242, 92),   # Electric Emerald Green
    (36, 224, 246),  # Arcade Cyan
    (66, 134, 255),  # Cobalt Chrome Blue
    (255, 48, 66),   # Blazing WrestleFest Crimson
    (232, 62, 228),  # Hot Royal Magenta
    (255, 212, 46),  # Championship Gold
)

# Timing constants (seconds within a single wave cycle)
SPLASH_END_T = 1.95
STARFIELD_LEAD_END_T = 2.65
SLOT_INTERVAL = 0.40
SLOT_COUNT = 12
GRID_DONE_T = STARFIELD_LEAD_END_T + SLOT_COUNT * SLOT_INTERVAL  # 7.45s
LOGO_SLAM_START_T = 7.75
LOGO_SLAM_IMPACT_T = 8.06
WAVE_CYCLE_END_T = 21.50
WAVE_FADE_DUR = 0.85


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _lerp_rgb(c0: tuple[int, int, int], c1: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return (
        int(round(_lerp(c0[0], c1[0], t))),
        int(round(_lerp(c0[1], c1[1], t))),
        int(round(_lerp(c0[2], c1[2], t))),
    )


def _render_fit(font: pygame.font.Font, text: str, color: tuple[int, int, int], max_w: int) -> pygame.Surface:
    surf = font.render(text, True, color)
    if surf.get_width() > max_w > 0:
        nh = max(8, int(round(surf.get_height() * (max_w / float(surf.get_width())))))
        surf = pygame.transform.smoothscale(surf, (max_w, nh))
    return surf


class OpeningScene:
    """Self-contained, deterministic WrestleFest-style arcade opening / attract sequence."""

    def __init__(
        self,
        portraits: dict[str, Any],
        reduced_motion: bool = False,
    ) -> None:
        self.portraits = portraits
        self.reduced_motion = bool(reduced_motion)

        self.elapsed: float = 0.0
        self.wave_time: float = 0.0
        self.wave_index: int = 0
        self.finished: bool = False
        self.skip_reason: str = ""

        self._revealed_count: int = 0
        self._logo_impact_fired: bool = False
        self._intro_music_armed: bool = False
        self._shake_timer: float = 0.0
        self._flash_timer: float = 0.0

        # Grid geometry calibrated for 1280x720 with clean cosmic channels & 3D pedestal depth
        self.card_w = 166
        self.portrait_h = 144
        self.plate_h = 34
        self.card_h = self.portrait_h + self.plate_h  # 178
        self.col_gap = 52
        self.row_ys = (18, 236, 480)
        total_grid_w = 4 * self.card_w + 3 * self.col_gap
        self.grid_x0 = (WINDOW_W - total_grid_w) // 2

        # Fonts
        self.splash_brand_font = pygame.font.SysFont("impact", 58)
        self.splash_sub_font = pygame.font.SysFont("segoeui", 22, bold=True)
        self.splash_red_font = pygame.font.SysFont("impact", 34)
        self.plate_font = pygame.font.SysFont("impact", 21)
        self.crest_font = pygame.font.SysFont("impact", 28)
        self.logo_font = pygame.font.SysFont("impact", 112)
        self.prompt_font = pygame.font.SysFont("impact", 26)
        self.hud_font = pygame.font.SysFont("consolas", 16, bold=True)
        self.foot_font = pygame.font.SysFont("segoeui", 14, bold=True)

        # Deterministic starfield & faint WrestleFest navy cosmic cloud bands
        rng = random.Random(19910515)
        self._stars: list[tuple[float, float, int, tuple[int, int, int], float, float]] = []
        star_palette = (
            (255, 255, 255),
            (196, 224, 255),
            (142, 184, 255),
            (255, 242, 184),
            (116, 138, 232),
        )
        for _ in range(195):
            sx = rng.uniform(0.0, WINDOW_W)
            sy = rng.uniform(0.0, WINDOW_H)
            kind = 2 if rng.random() < 0.14 else (1 if rng.random() < 0.45 else 0)
            col = rng.choice(star_palette)
            phase = rng.uniform(0.0, math.tau)
            speed = rng.uniform(1.6, 4.8)
            self._stars.append((sx, sy, kind, col, phase, speed))

        self._nebula_surf = self._build_nebula_backdrop()

        # Pre-rendered portrait cards (all 24 legends) so per-frame draw is ultra-fast!
        self._card_surfaces: dict[str, pygame.Surface] = {}
        self._build_legend_cards()

        # Pre-rendered metallic chrome title masks & extruded 3D shadow base
        self._logo_pad_x = 34
        self._logo_pad_y = 26
        self._logo_white_mask: pygame.Surface
        self._logo_shadow_base: pygame.Surface
        self._crest_surf: pygame.Surface
        self._logo_w: int = 0
        self._logo_h: int = 0
        self._build_chrome_logo_assets()

    def reset(self, reduced_motion: bool | None = None) -> None:
        if reduced_motion is not None:
            self.reduced_motion = bool(reduced_motion)
        self.elapsed = 0.0
        self.wave_time = 0.0
        self.wave_index = 0
        self.finished = False
        self.skip_reason = ""
        self._revealed_count = 0
        self._logo_impact_fired = False
        self._intro_music_armed = False
        self._shake_timer = 0.0
        self._flash_timer = 0.0

    def active_wave_ids(self) -> tuple[str, ...]:
        waves = (WAVE_1_IDS, WAVE_2_IDS, WAVE_3_IDS)
        return waves[self.wave_index % len(waves)]

    def current_phase(self) -> str:
        """Human/test-readable phase tag: 'splash', 'starfield', 'grid', 'logo'."""
        if self.wave_index == 0 and self.wave_time < SPLASH_END_T:
            return "splash"
        if self.wave_time < STARFIELD_LEAD_END_T:
            return "starfield"
        if self.wave_time < LOGO_SLAM_START_T:
            return "grid"
        return "logo"

    def skip(self, reason: str = "input", sfx=None) -> bool:
        """Exit opening scene immediately into the Home screen."""
        if self.finished:
            return False
        self.finished = True
        self.skip_reason = reason
        if sfx is not None:
            cue = "ui_start_match" if self.current_phase() == "logo" else "ui_confirm"
            sfx.play(cue)
        return True

    def handle_key(self, key: int, sfx=None) -> bool:
        """Any gameplay/navigation key immediately skips the opening scene cleanly."""
        # Ignore modifier-only keys so Alt-Tab / Shift doesn't accidentally dismiss
        if key in (
            pygame.K_LSHIFT, pygame.K_RSHIFT, pygame.K_LCTRL, pygame.K_RCTRL,
            pygame.K_LALT, pygame.K_RALT, pygame.K_CAPSLOCK, pygame.K_NUMLOCK,
        ):
            return False
        return self.skip(reason=f"key:{key}", sfx=sfx)

    def handle_pad_button(self, act_pad: str, sfx=None) -> bool:
        """Any controller face or start/back button skips the opening scene cleanly."""
        return self.skip(reason=f"pad:{act_pad or 'btn'}", sfx=sfx)

    # -------------------------------------------------------------------------
    #  PRE-RENDERED ARCADE GRAPHIC ASSETS
    # -------------------------------------------------------------------------

    def _build_nebula_backdrop(self) -> pygame.Surface:
        """Subtle dark cosmic indigo background with horizontal arcade space-cloud bands."""
        surf = pygame.Surface((WINDOW_W, WINDOW_H))
        surf.fill((2, 3, 11))
        # Subtle deep-navy nebula ribbons mirroring WrestleFest attract_f0680
        rng = random.Random(19910202)
        for _ in range(28):
            rx = rng.randint(-120, WINDOW_W - 80)
            ry = rng.randint(10, WINDOW_H - 30)
            rw = rng.randint(180, 420)
            rh = rng.randint(10, 26)
            col = rng.choice(((8, 14, 38), (10, 18, 48), (12, 16, 42), (7, 12, 32)))
            pygame.draw.ellipse(surf, col, (rx, ry, rw, rh))
        return surf

    def _build_legend_cards(self) -> None:
        """Pre-render crisp portrait + WrestleFest electric-yellow nameplate cards for all 24 legends."""
        for entry in ROSTER:
            wid = entry["id"]
            card = pygame.Surface((self.card_w, self.card_h), pygame.SRCALPHA)
            accent = entry.get("color", (96, 138, 240))

            # Portrait backdrop box (deep midnight blue tinted slightly by wrestler accent)
            p_rect = pygame.Rect(0, 0, self.card_w, self.portrait_h)
            bg_c = (
                min(255, 16 + accent[0] // 7),
                min(255, 20 + accent[1] // 7),
                min(255, 44 + accent[2] // 6),
            )
            pygame.draw.rect(card, bg_c, p_rect)
            # Subtle inner vertical arena light gradient behind head
            for gy in range(0, self.portrait_h, 4):
                frac = 1.0 - (gy / float(self.portrait_h))
                rc = (
                    min(255, bg_c[0] + int(28 * frac)),
                    min(255, bg_c[1] + int(32 * frac)),
                    min(255, bg_c[2] + int(56 * frac)),
                )
                pygame.draw.rect(card, rc, (3, gy, self.card_w - 6, 4))

            # Blit high-res legend portrait tightly cropped edge-to-edge inside portrait window
            raw_p = self.portraits.get(wid)
            if raw_p is not None:
                src = raw_p if isinstance(raw_p, pygame.Surface) else raw_p["lift"]["R"][0][0]
                pw, ph = src.get_size()
                inner_w = self.card_w - 6
                inner_h = self.portrait_h - 6
                # Cover-scale slightly (1.10x) so faces pop bold & clean with zero inner margin gap
                scale = max(inner_w / max(1, pw), inner_h / max(1, ph)) * 1.08
                nw = max(16, int(round(pw * scale)))
                nh = max(16, int(round(ph * scale)))
                scaled = pygame.transform.smoothscale(src, (nw, nh))
                clip_s = pygame.Surface((inner_w, inner_h), pygame.SRCALPHA)
                clip_s.blit(scaled, ((inner_w - nw) // 2, (inner_h - nh) // 2 + 2))
                card.blit(clip_s, (3, 3))

            # Crisp white arcade frame around portrait (classic WrestleFest framing!)
            pygame.draw.rect(card, (244, 248, 255), p_rect, 3)

            # Iconic WrestleFest electric-yellow nameplate bar underneath
            n_rect = pygame.Rect(0, self.portrait_h, self.card_w, self.plate_h)
            pygame.draw.rect(card, (255, 242, 24), n_rect)
            pygame.draw.rect(card, (255, 252, 148), (2, self.portrait_h + 2, self.card_w - 4, 3))
            pygame.draw.rect(card, (186, 152, 8), (0, self.card_h - 3, self.card_w, 3))
            pygame.draw.line(card, (14, 14, 20), (0, self.portrait_h), (self.card_w, self.portrait_h), 2)
            pygame.draw.rect(card, (18, 20, 32), n_rect, 2)

            label = entry["name"].upper()
            txt = _render_fit(self.plate_font, label, (12, 12, 16), self.card_w - 14)
            card.blit(txt, ((self.card_w - txt.get_width()) // 2, self.portrait_h + (self.plate_h - txt.get_height()) // 2 + 1))

            self._card_surfaces[wid] = card

    def _build_chrome_logo_assets(self) -> None:
        """Pre-render dynamic slanted white mask & deep 3D extruded bevel base for the chrome title."""
        raw_txt = self.logo_font.render("PRO WRESTLING", True, (255, 255, 255))
        # Slight arcade stretch for big marquees (wide & punchy like WRESTLEFEST)
        tw = int(round(raw_txt.get_width() * 1.12))
        th = int(round(raw_txt.get_height() * 1.08))
        unslanted = pygame.transform.smoothscale(raw_txt, (tw, th))

        # Apply dynamic 1991 arcade forward italic shear (~10 deg) row-by-row ONCE at init!
        shear_px = int(round(th * 0.16))
        stretched = pygame.Surface((tw + shear_px, th), pygame.SRCALPHA)
        for ry in range(th):
            sx = int(round((th - 1 - ry) * (shear_px / max(1.0, float(th - 1)))))
            stretched.blit(unslanted, (sx, ry), area=pygame.Rect(0, ry, tw, 1))
        tw = stretched.get_width()

        w = tw + self._logo_pad_x * 2
        h = th + self._logo_pad_y * 2
        self._logo_w, self._logo_h = w, h

        # Pure white-alpha mask used every frame with BLEND_RGBA_MULT chrome gradient!
        mask = pygame.Surface((w, h), pygame.SRCALPHA)
        mask.blit(stretched, (self._logo_pad_x, self._logo_pad_y))
        self._logo_white_mask = mask

        # Pre-render thick jet-black outline + 3D metallic steel drop-extrusion behind letters
        base = pygame.Surface((w, h), pygame.SRCALPHA)

        def _tinted_copy(col: tuple[int, int, int, int]) -> pygame.Surface:
            c = stretched.copy()
            c.fill(col, special_flags=pygame.BLEND_RGBA_MULT)
            return c

        # 1) Deep dark drop shadow / 3D metallic block extrusion (14 layers down-right)
        extrude_dark = _tinted_copy((14, 18, 36, 255))
        extrude_mid = _tinted_copy((56, 72, 126, 255))
        extrude_hi = _tinted_copy((142, 166, 224, 255))
        for depth in range(14, 0, -1):
            layer = extrude_dark if depth > 8 else (extrude_mid if depth > 3 else extrude_hi)
            base.blit(layer, (self._logo_pad_x + int(depth * 0.72), self._logo_pad_y + depth))

        # 2) Heavy crisp black arcade stroke around front face so chrome pops over portraits!
        black_face = _tinted_copy((8, 10, 16, 255))
        for ox in (-5, -3, 0, 3, 5):
            for oy in (-5, -3, 0, 3, 5):
                if ox == 0 and oy == 0:
                    continue
                if ox * ox + oy * oy <= 28:
                    base.blit(black_face, (self._logo_pad_x + ox, self._logo_pad_y + oy))

        # 3) Razor-sharp bright silver upper rim outline
        silver_rim = _tinted_copy((238, 246, 255, 255))
        base.blit(silver_rim, (self._logo_pad_x - 1, self._logo_pad_y - 2))
        base.blit(silver_rim, (self._logo_pad_x + 1, self._logo_pad_y - 2))

        self._logo_shadow_base = base

        # Sleek metallic gold/crimson crest ribbon: "FRONT PAGE SPORTS" (WWF crest placement!)
        crest_txt = self.crest_font.render("FRONT PAGE SPORTS", True, (255, 238, 122))
        cw = crest_txt.get_width() + 44
        ch = crest_txt.get_height() + 12
        crest = pygame.Surface((cw, ch), pygame.SRCALPHA)
        pygame.draw.rect(crest, (10, 14, 28, 238), (3, 3, cw - 6, ch - 6), border_radius=6)
        pygame.draw.rect(crest, (218, 34, 48, 255), (2, 2, cw - 4, ch - 4), 3, border_radius=7)
        pygame.draw.rect(crest, (255, 222, 68, 255), (0, 0, cw, ch), 2, border_radius=8)
        pygame.draw.line(crest, (255, 250, 196), (10, 4), (cw - 10, 4), 2)
        sh = self.crest_font.render("FRONT PAGE SPORTS", True, (14, 8, 4))
        crest.blit(sh, (22 + 2, 6 + 2))
        crest.blit(crest_txt, (22, 6))
        self._crest_surf = crest

    def _build_chrome_frame(self, phase_t: float) -> pygame.Surface:
        """Render the current frame of the rainbow-cycling metallic chrome PRO WRESTLING logo."""
        n_cols = len(CHROME_CYCLE_COLORS)
        if self.reduced_motion:
            # Dignified static gold/silver championship chrome when Reduced Motion is ON
            tint = (255, 214, 62)
            shimmer_y = 0.48
        else:
            cyc = (phase_t * 1.15) % n_cols
            i0 = int(cyc) % n_cols
            i1 = (i0 + 1) % n_cols
            tint = _lerp_rgb(CHROME_CYCLE_COLORS[i0], CHROME_CYCLE_COLORS[i1], cyc - int(cyc))
            shimmer_y = 0.48 + 0.04 * math.sin(phase_t * 5.2)

        # Build 1px-wide vertical arcade chrome gradient strip & scale across mask (ultra fast!)
        h = self._logo_h
        strip = pygame.Surface((1, h), pygame.SRCALPHA)
        y_top = self._logo_pad_y
        y_bot = max(y_top + 1, self._logo_h - self._logo_pad_y)
        span = float(y_bot - y_top)

        hi_col = _lerp_rgb(tint, (255, 255, 255), 0.72)
        dark_col = (max(8, tint[0] // 5), max(10, tint[1] // 5), max(22, tint[2] // 4))
        bounce_col = _lerp_rgb(tint, (236, 246, 255), 0.48)

        for y in range(h):
            u = max(0.0, min(1.0, (y - y_top) / span))
            if u < 0.16:
                c = _lerp_rgb(hi_col, tint, u / 0.16)
            elif u < shimmer_y - 0.06:
                f = (u - 0.16) / max(0.01, (shimmer_y - 0.06) - 0.16)
                c = _lerp_rgb(tint, _lerp_rgb(tint, (255, 255, 255), 0.85), f * 0.45)
            elif u < shimmer_y + 0.04:
                # Blazing pure-white chrome horizon band!
                c = (255, 255, 255)
            elif u < 0.68:
                f = (u - (shimmer_y + 0.04)) / max(0.01, 0.68 - (shimmer_y + 0.04))
                c = _lerp_rgb(dark_col, _lerp_rgb(dark_col, tint, 0.45), f)
            else:
                f = (u - 0.68) / 0.32
                c = _lerp_rgb(_lerp_rgb(dark_col, tint, 0.65), bounce_col, f)
            strip.set_at((0, y), (c[0], c[1], c[2], 255))

        grad_full = pygame.transform.scale(strip, (self._logo_w, h))
        chrome_face = self._logo_white_mask.copy()
        chrome_face.blit(grad_full, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

        # Animated diagonal metallic glint sweeping across chrome letters
        if not self.reduced_motion:
            sweep_u = (phase_t * 0.55) % 1.8
            if sweep_u < 1.0:
                gx = int(_lerp(-80, self._logo_w + 80, sweep_u))
                glint = pygame.Surface((self._logo_w, h), pygame.SRCALPHA)
                pts = [(gx - 28, h), (gx + 18, h), (gx + 68, 0), (gx + 22, 0)]
                pygame.draw.polygon(glint, (255, 255, 255, 92), pts)
                glint.blit(self._logo_white_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
                chrome_face.blit(glint, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)

        out = self._logo_shadow_base.copy()
        out.blit(chrome_face, (0, 0))
        return out

    # -------------------------------------------------------------------------
    #  TICK / AUDIO CHOREOGRAPHY
    # -------------------------------------------------------------------------

    def update(self, dt: float, sfx=None) -> None:
        if self.finished:
            return
        dt = max(0.0, min(0.05, dt))
        self.elapsed += dt
        self.wave_time += dt

        if self._shake_timer > 0.0:
            self._shake_timer = max(0.0, self._shake_timer - dt)
        if self._flash_timer > 0.0:
            self._flash_timer = max(0.0, self._flash_timer - dt)

        # Arm authentic WrestleFest 0x02 opening theme right at launch
        if not self._intro_music_armed and sfx is not None:
            self._intro_music_armed = True
            sfx.set_mode("intro")

        # Fire crisp arcade thud as each 3D portrait pedestal materializes
        if self.wave_time >= STARFIELD_LEAD_END_T:
            target_rev = min(SLOT_COUNT, int((self.wave_time - STARFIELD_LEAD_END_T) / SLOT_INTERVAL) + 1)
            if target_rev > self._revealed_count:
                self._revealed_count = target_rev
                if sfx is not None:
                    sfx.play("step_run", volume=0.52)

        # Fire big arcade slam + crowd roar + ring bell right when the giant chrome title lands!
        if (not self._logo_impact_fired) and self.wave_time >= LOGO_SLAM_IMPACT_T:
            self._logo_impact_fired = True
            if not self.reduced_motion:
                self._shake_timer = 0.28
                self._flash_timer = 0.24
            if sfx is not None:
                sfx.play("slam_heavy", volume=0.88)
                sfx.play("crowd_pop_big", volume=0.78)
                sfx.play("bell", volume=0.66, use_bell_bus=True)

        # Seamless attract-mode cycle to Wave 2 (the remaining 12 roster legends!)
        if self.wave_time >= WAVE_CYCLE_END_T:
            self.wave_index += 1
            # Wave 2+ skips the studio splash and starts directly on the twinkling starfield!
            self.wave_time = SPLASH_END_T + 0.05
            self._revealed_count = 0
            self._logo_impact_fired = False
            self._shake_timer = 0.0
            self._flash_timer = 0.0

    # -------------------------------------------------------------------------
    #  RENDERING
    # -------------------------------------------------------------------------

    def _slot_rect(self, row: int, col: int) -> pygame.Rect:
        x = self.grid_x0 + col * (self.card_w + self.col_gap)
        y = self.row_ys[row]
        return pygame.Rect(x, y, self.card_w, self.card_h)

    def _draw_starfield(self, surf: pygame.Surface) -> None:
        surf.blit(self._nebula_surf, (0, 0))
        t = self.elapsed
        drift_x = 0.0 if self.reduced_motion else (t * 8.0)
        for sx, sy, kind, col, phase, speed in self._stars:
            x = int((sx - drift_x * (0.4 + 0.3 * kind)) % WINDOW_W)
            y = int(sy)
            tw = 1.0 if self.reduced_motion else (0.55 + 0.45 * math.sin(t * speed + phase))
            c = (
                max(24, int(col[0] * tw)),
                max(28, int(col[1] * tw)),
                max(46, int(col[2] * tw)),
            )
            if kind == 0:
                surf.fill(c, (x, y, 2, 2))
            elif kind == 1:
                surf.fill(c, (x, y, 3, 3))
            else:
                # 4-point arcade star glint
                surf.fill(c, (x - 3, y, 7, 1))
                surf.fill(c, (x, y - 3, 1, 7))
                surf.fill((255, 255, 255), (x, y, 2, 2))

    def _draw_studio_splash(self, surf: pygame.Surface) -> None:
        """Act 1: Clean black screen -> metallic retro arcade studio emblem fading into starfield."""
        surf.fill((0, 0, 0))
        t = self.wave_time
        if t < 0.42:
            alpha = int(255 * (t / 0.42))
        elif t < 1.48:
            alpha = 255
        else:
            alpha = max(0, int(255 * (1.0 - (t - 1.48) / max(0.01, SPLASH_END_T - 1.48))))

        if alpha <= 2:
            return

        layer = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
        cx, cy = WINDOW_W // 2, WINDOW_H // 2 - 34

        # Rotating 5-blade arcade star-gear emblem (loving nod to Technos Japan's blue pinwheel!)
        emblem_cx, emblem_cy = cx - 295, cy - 18
        rot = 0.0 if self.reduced_motion else (t * 1.4)
        for blade in range(5):
            ang = rot + blade * (math.tau / 5.0)
            a1 = ang + 0.44
            r_in = 14.0
            r_out = 52.0
            pts = [
                (emblem_cx + math.cos(ang) * r_in, emblem_cy + math.sin(ang) * r_in),
                (emblem_cx + math.cos(ang + 0.16) * r_out, emblem_cy + math.sin(ang + 0.16) * r_out),
                (emblem_cx + math.cos(a1) * (r_out * 0.72), emblem_cy + math.sin(a1) * (r_out * 0.72)),
                (emblem_cx + math.cos(a1 + 0.18) * r_in, emblem_cy + math.sin(a1 + 0.18) * r_in),
            ]
            pygame.draw.polygon(layer, (34, 134, 255, alpha), pts)
            pygame.draw.polygon(layer, (148, 214, 255, alpha), pts, 2)
        pygame.draw.circle(layer, (0, 0, 0, alpha), (emblem_cx, emblem_cy), 11)
        pygame.draw.circle(layer, (124, 202, 255, alpha), (emblem_cx, emblem_cy), 11, 2)

        # Crisp white studio headline + cyan subtitle
        brand = self.splash_brand_font.render("FRONT PAGE SPORTS", True, (242, 248, 255))
        brand.set_alpha(alpha)
        layer.blit(brand, (emblem_cx + 76, emblem_cy - 36))

        sub = self.splash_sub_font.render("ARCADE WRESTLING DIVISION  •  PRESENTS", True, (112, 198, 255))
        sub.set_alpha(alpha)
        layer.blit(sub, (emblem_cx + 78, emblem_cy + 30))

        # Lower red & cyan arcade edition mark (matching the classic Technos + Tecmo two-tier layout!)
        red_mark = self.splash_red_font.render("32-BIT SUPER ARCADE EDITION", True, (238, 46, 46))
        red_mark.set_alpha(alpha)
        layer.blit(red_mark, (cx - red_mark.get_width() // 2, cy + 92))

        sub2 = self.foot_font.render("ORIGINAL SOUND CHIP ARCHITECTURE  •  24 PLAYABLE LEGENDS", True, (82, 196, 248))
        sub2.set_alpha(alpha)
        layer.blit(sub2, (cx - sub2.get_width() // 2, cy + 136))

        surf.blit(layer, (0, 0))

    def _draw_pedestal_block(
        self,
        surf: pygame.Surface,
        rect: pygame.Rect,
        row: int,
        col: int,
        wid: str,
        age: float,
        shake_x: int,
        shake_y: int,
    ) -> None:
        """Draw a single WrestleFest 3D extruded royal-blue pedestal portrait card."""
        # Pop-in zoom from deep space (0.00s..0.16s = solid glowing blue 3D block -> snap to portrait!)
        if self.reduced_motion:
            scale = min(1.0, 0.72 + 0.28 * min(1.0, age / 0.14))
        elif age < 0.12:
            u = age / 0.12
            scale = 0.22 + 0.85 * (1.0 - (1.0 - u) ** 2)  # Overshoot to 1.07
        elif age < 0.18:
            u = (age - 0.12) / 0.06
            scale = 1.07 - 0.07 * u
        else:
            scale = 1.0

        cx = rect.centerx + shake_x
        cy = rect.centery + shake_y
        dw = max(12, int(round(rect.w * scale)))
        dh = max(12, int(round(rect.h * scale)))
        draw_r = pygame.Rect(cx - dw // 2, cy - dh // 2, dw, dh)

        # 3D Royal-Blue Perspective Pedestal Extrusion (WrestleFest's unmistakable trademark!)
        # Extrudes downward + slightly toward horizontal center (640)
        ped_depth_y = int(round(18 * scale))
        side_dx = int(round((11 if col <= 1 else -11) * scale))

        # Bottom 3D face (bright periwinkle-royal-blue trapezoid)
        bot_poly = [
            (draw_r.left, draw_r.bottom),
            (draw_r.right, draw_r.bottom),
            (draw_r.right + side_dx, draw_r.bottom + ped_depth_y),
            (draw_r.left + side_dx, draw_r.bottom + ped_depth_y),
        ]
        pygame.draw.polygon(surf, (92, 102, 224), bot_poly)
        # Lighter inner ridge along top of bottom pedestal
        pygame.draw.line(surf, (136, 146, 252), (draw_r.left + 1, draw_r.bottom + 1), (draw_r.right - 1, draw_r.bottom + 1), 2)
        pygame.draw.polygon(surf, (40, 48, 138), bot_poly, 2)

        # Inward-facing 3D side wing
        if col <= 1:
            side_poly = [
                (draw_r.right, draw_r.top),
                (draw_r.right + side_dx, draw_r.top + int(round(12 * scale))),
                (draw_r.right + side_dx, draw_r.bottom + ped_depth_y),
                (draw_r.right, draw_r.bottom),
            ]
        else:
            side_poly = [
                (draw_r.left, draw_r.top),
                (draw_r.left + side_dx, draw_r.top + int(round(12 * scale))),
                (draw_r.left + side_dx, draw_r.bottom + ped_depth_y),
                (draw_r.left, draw_r.bottom),
            ]
        pygame.draw.polygon(surf, (66, 76, 192), side_poly)
        pygame.draw.polygon(surf, (34, 42, 124), side_poly, 2)

        # Phase A (0.00s..0.15s): Solid glowing WrestleFest periwinkle-blue materialize block!
        if age < 0.15:
            pygame.draw.rect(surf, (124, 132, 248), draw_r)
            pygame.draw.rect(surf, (192, 200, 255), draw_r, 3)
            return

        # Phase B (0.15s+): Crisp HD Legend Portrait + Bold Yellow Nameplate!
        card_src = self._card_surfaces.get(wid)
        if card_src is not None:
            if abs(scale - 1.0) > 0.01:
                blit_card = pygame.transform.smoothscale(card_src, (dw, dh))
            else:
                blit_card = card_src
            surf.blit(blit_card, draw_r.topleft)

        # Crisp white unlock flash (0.15s..0.22s, gentle under reduced_motion)
        if age < 0.22 and not self.reduced_motion:
            fa = int(175 * (1.0 - (age - 0.15) / 0.07))
            fl = pygame.Surface((dw, dh), pygame.SRCALPHA)
            fl.fill((255, 255, 255, max(0, min(255, fa))))
            surf.blit(fl, draw_r.topleft)

    def _draw_logo_and_prompts(self, surf: pygame.Surface, shake_x: int, shake_y: int) -> None:
        """Act 3: Giant rainbow-cycling chrome title slamming across upper portrait wall."""
        t = self.wave_time
        if t < LOGO_SLAM_START_T:
            return

        phase_t = t - LOGO_SLAM_START_T
        slam_dur = LOGO_SLAM_IMPACT_T - LOGO_SLAM_START_T
        if phase_t < slam_dur:
            u = phase_t / max(0.01, slam_dur)
            if self.reduced_motion:
                scale = 1.0
                alpha = int(255 * u)
            else:
                # High-impact arcade zoom-slam from 2.25x -> 1.00x
                scale = 2.25 - 1.25 * (u ** 1.8)
                alpha = min(255, int(255 * min(1.0, u * 1.4)))
        else:
            bounce_t = phase_t - slam_dur
            if (not self.reduced_motion) and bounce_t < 0.14:
                scale = 1.0 - 0.05 * math.sin((bounce_t / 0.14) * math.pi)
            else:
                scale = 1.0
            alpha = 255

        # Build current rainbow-chrome PRO WRESTLING surface
        chrome = self._build_chrome_frame(max(0.0, phase_t - slam_dur))
        logo_cx = WINDOW_W // 2 + shake_x
        logo_cy = 178 + shake_y  # Straddles lower Row 0 + upper channel just like WrestleFest!

        if abs(scale - 1.0) > 0.008:
            nw = max(32, int(round(chrome.get_width() * scale)))
            nh = max(16, int(round(chrome.get_height() * scale)))
            chrome_draw = pygame.transform.smoothscale(chrome, (nw, nh))
        else:
            chrome_draw = chrome

        if alpha < 255:
            chrome_draw = chrome_draw.copy()
            chrome_draw.set_alpha(alpha)

        surf.blit(chrome_draw, (logo_cx - chrome_draw.get_width() // 2, logo_cy - chrome_draw.get_height() // 2))

        # Golden/crimson FRONT PAGE SPORTS crest perched cleanly above center
        crest_draw = self._crest_surf
        if abs(scale - 1.0) > 0.008:
            cw = max(24, int(round(crest_draw.get_width() * scale)))
            ch = max(12, int(round(crest_draw.get_height() * scale)))
            crest_draw = pygame.transform.smoothscale(crest_draw, (cw, ch))
        if alpha < 255:
            crest_draw = crest_draw.copy()
            crest_draw.set_alpha(alpha)
        crest_y = logo_cy - int(round(82 * scale))
        surf.blit(crest_draw, (logo_cx - crest_draw.get_width() // 2, crest_y - crest_draw.get_height() // 2))

        # Blinking classic arcade "PRESS START OR ENTER" prompt centered cleanly in Row 1->2 cosmic channel
        if t >= LOGO_SLAM_IMPACT_T + 0.35:
            blink_on = True if self.reduced_motion else (int((t - LOGO_SLAM_IMPACT_T) * 2.1) % 2 == 0)
            if blink_on:
                pill_w, pill_h = 410, 34
                pill_r = pygame.Rect(WINDOW_W // 2 - pill_w // 2, 439, pill_w, pill_h)
                pill = pygame.Surface((pill_w, pill_h), pygame.SRCALPHA)
                pygame.draw.rect(pill, (6, 10, 26, 228), (0, 0, pill_w, pill_h), border_radius=8)
                pygame.draw.rect(pill, (255, 228, 72, 245), (0, 0, pill_w, pill_h), 2, border_radius=8)
                surf.blit(pill, pill_r.topleft)
                sh = self.prompt_font.render("PRESS START OR ENTER", True, (12, 10, 4))
                fg = self.prompt_font.render("PRESS START OR ENTER", True, (255, 246, 146))
                surf.blit(sh, (pill_r.centerx - fg.get_width() // 2 + 2, pill_r.centery - fg.get_height() // 2 + 2))
                surf.blit(fg, (pill_r.centerx - fg.get_width() // 2, pill_r.centery - fg.get_height() // 2))

    def draw(self, surf: pygame.Surface, pad_count: int = 0) -> None:
        # Act 1 (Wave 0 only): Retro Arcade Studio Splash
        if self.wave_index == 0 and self.wave_time < SPLASH_END_T:
            self._draw_studio_splash(surf)
            # Subtle bottom-right skip hint even during splash
            hint = self.hud_font.render("PRESS ANY KEY TO SKIP", True, (112, 126, 152))
            surf.blit(hint, (WINDOW_W - hint.get_width() - 20, WINDOW_H - 26))
            return

        # Micro-shake offset during title logo slam (zero when reduced_motion=True)
        shake_x = 0
        shake_y = 0
        if self._shake_timer > 0.0 and not self.reduced_motion:
            amp = int(round(10.0 * (self._shake_timer / 0.28)))
            shake_x = int(round(math.sin(self.elapsed * 95.0) * amp))
            shake_y = int(round(math.cos(self.elapsed * 112.0) * amp * 0.8))

        # 1. Deep cosmic twinkling starfield
        self._draw_starfield(surf)

        # 2. 4x3 Legend Portrait Pedestal Grid (drawn in top-to-bottom row order for clean 3D depth)
        wave_ids = self.active_wave_ids()
        if self.wave_time >= STARFIELD_LEAD_END_T:
            active_cards: list[tuple[int, int, str, float]] = []
            for idx, (row, col) in enumerate(REVEAL_SLOTS):
                spawn_t = STARFIELD_LEAD_END_T + idx * SLOT_INTERVAL
                if self.wave_time >= spawn_t:
                    active_cards.append((row, col, wave_ids[idx], self.wave_time - spawn_t))
            active_cards.sort(key=lambda item: (item[0], item[1]))
            for row, col, wid, age in active_cards:
                self._draw_pedestal_block(surf, self._slot_rect(row, col), row, col, wid, age, shake_x, shake_y)

        # 3. Giant Metallic Rainbow-Cycling Chrome Title Logo & Blinking Start Prompt
        self._draw_logo_and_prompts(surf, shake_x, shake_y)

        # 4. Impact flashbulb bloom right on logo slam (suppressed when reduced_motion=True)
        if self._flash_timer > 0.0 and not self.reduced_motion:
            fa = int(170 * (self._flash_timer / 0.24))
            fl = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
            fl.fill((255, 252, 236, max(0, min(255, fa))))
            surf.blit(fl, (0, 0))

        # 5. Classic Arcade Corner Readout & Clean Bottom Copyright / Skip Strip
        credit_txt = f"FREE PLAY  •  {pad_count} PAD{'S' if pad_count != 1 else ''}" if pad_count > 0 else "FREE PLAY  •  CREDIT 9"
        cr = self.hud_font.render(credit_txt, True, (226, 236, 255))
        surf.blit(cr, (WINDOW_W - cr.get_width() - 20, 10))

        wave_lbl = "LEGENDS WAVE 1/2" if (self.wave_index % 2 == 0) else "LEGENDS WAVE 2/2"
        wl = self.hud_font.render(wave_lbl, True, (132, 168, 236))
        surf.blit(wl, (20, 10))

        # Clean thin bottom bar below Row 2 pedestals
        bar = pygame.Surface((WINDOW_W, 26), pygame.SRCALPHA)
        bar.fill((4, 6, 16, 198))
        surf.blit(bar, (0, WINDOW_H - 26))
        copy_s = self.foot_font.render("© 1991–2026 FRONT PAGE SPORTS  •  PRO WRESTLING 32-BIT ARCADE", True, (202, 214, 236))
        skip_s = self.foot_font.render("ANY KEY OR BUTTON TO PLAY", True, (255, 232, 92))
        surf.blit(copy_s, (20, WINDOW_H - 22))
        surf.blit(skip_s, (WINDOW_W - skip_s.get_width() - 20, WINDOW_H - 22))

        # 6. Smooth fade-out at end of each 21.5s attract wave (and fade-in on wave 2+)
        fade_alpha = 0
        if self.wave_time > WAVE_CYCLE_END_T - WAVE_FADE_DUR:
            fade_alpha = int(255 * ((self.wave_time - (WAVE_CYCLE_END_T - WAVE_FADE_DUR)) / WAVE_FADE_DUR))
        elif self.wave_index > 0 and self.wave_time < SPLASH_END_T + 0.55:
            fade_alpha = int(255 * (1.0 - (self.wave_time - SPLASH_END_T) / 0.55))
        if fade_alpha > 2:
            veil = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
            veil.fill((0, 0, 0, max(0, min(255, fade_alpha))))
            surf.blit(veil, (0, 0))
