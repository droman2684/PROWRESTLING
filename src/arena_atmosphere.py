"""RC5: Per-Arena Lighting Beams, Crowd Heat Meter & Arena-Specific Crowd Chant Atmosphere.

Enhances all 11 classic wrestling venues with cached zero-allocation atmospheric lighting
overlays and reactive crowd chants (e.g. 'E-C-W!!', 'THIS IS AWESOME!!', 'WRESTLEMANIA!!',
'WOO!!', 'FIGHT FOREVER!!') while strictly respecting reduced_motion & effects_enabled.
"""

from __future__ import annotations

import random
from typing import Any

import pygame

WINDOW_W, WINDOW_H = 1280, 720


ARENA_ATMOSPHERE_PROFILES: dict[str, dict[str, Any]] = {
    "CLASSIC WWF": {
        "beams": ((54, 118, 244, 18), (248, 212, 62, 16)),
        "vignette": (8, 14, 34, 28),
        "chants": ("THIS IS AWESOME!!", "ONE MORE TIME!!", "FIGHT FOREVER!!"),
        "chant_color": (255, 232, 96),
    },
    "WCW NITRO": {
        "beams": ((244, 196, 44, 20), (54, 134, 242, 18)),
        "vignette": (10, 14, 26, 30),
        "chants": ("WOO!! WOO!!", "THIS IS AWESOME!!", "TOO SWEET!!"),
        "chant_color": (255, 218, 68),
    },
    "ECW ARENA": {
        "beams": ((228, 34, 44, 24), (242, 194, 44, 14)),
        "vignette": (28, 8, 10, 44),
        "chants": ("E-C-W!! E-C-W!!", "WE WANT TABLES!!", "HOLY COW!!"),
        "chant_color": (255, 96, 86),
    },
    "WRESTLEMANIA": {
        "beams": ((255, 224, 72, 24), (96, 164, 255, 18)),
        "vignette": (14, 14, 36, 26),
        "chants": ("WRESTLEMANIA MOMENT!!", "THIS IS AWESOME!!", "FIGHT FOREVER!!"),
        "chant_color": (255, 238, 118),
    },
    "ROYAL RUMBLE": {
        "beams": ((226, 42, 54, 20), (48, 112, 242, 20)),
        "vignette": (14, 10, 28, 30),
        "chants": ("OVER THE TOP!!", "THIS IS AWESOME!!", "RUMBLE FEVER!!"),
        "chant_color": (132, 214, 255),
    },
    "SUMMERSLAM": {
        "beams": ((244, 62, 152, 22), (34, 212, 226, 20)),
        "vignette": (18, 10, 32, 26),
        "chants": ("SUMMERSLAM!!", "THIS IS AWESOME!!", "ONE MORE TIME!!"),
        "chant_color": (92, 242, 248),
    },
    "STARRCADE": {
        "beams": ((62, 118, 242, 20), (242, 204, 58, 18)),
        "vignette": (8, 12, 34, 34),
        "chants": ("WOO!! WOO!!", "STARRCADE CLASSIC!!", "FIGHT FOREVER!!"),
        "chant_color": (162, 206, 255),
    },
    "HALLOWEEN HAVOC": {
        "beams": ((246, 118, 24, 24), (156, 52, 224, 22)),
        "vignette": (22, 8, 30, 42),
        "chants": ("HAVOC!! HAVOC!!", "SPIN THE WHEEL!!", "THIS IS AWESOME!!"),
        "chant_color": (255, 162, 62),
    },
    "SURVIVOR SERIES": {
        "beams": ((214, 34, 44, 22), (242, 198, 48, 16)),
        "vignette": (20, 8, 14, 34),
        "chants": ("SURVIVOR SERIES!!", "THIS IS AWESOME!!", "FIGHT FOREVER!!"),
        "chant_color": (255, 192, 92),
    },
    "RAW ATTITUDE": {
        "beams": ((236, 36, 46, 24), (226, 232, 244, 14)),
        "vignette": (22, 8, 12, 38),
        "chants": ("RAW IS WAR!!", "HELL YEAH!!", "THIS IS AWESOME!!"),
        "chant_color": (255, 112, 102),
    },
    "IN YOUR HOUSE": {
        "beams": ((44, 108, 236, 20), (248, 210, 56, 18)),
        "vignette": (10, 14, 32, 30),
        "chants": ("IN YOUR HOUSE!!", "THIS IS AWESOME!!", "ONE MORE TIME!!"),
        "chant_color": (255, 228, 92),
    },
}


class ArenaAtmosphereController:
    """Cached per-arena atmospheric spotlight renderer + dynamic crowd heat & chant banners."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng: random.Random = rng if rng is not None else random.Random(99)
        self.theme: str = "CLASSIC WWF"
        self.crowd_heat: float = 20.0   # 0..100 live arena heat
        self.active_chant: str = ""
        self.chant_timer: float = 0.0
        self.chant_cd: float = 0.0
        self.chants_triggered: int = 0
        self._overlay_cache: dict[str, pygame.Surface] = {}
        self._chant_font: pygame.font.Font | None = None

    def reset(self, theme: str = "CLASSIC WWF") -> None:
        self.theme = theme if theme in ARENA_ATMOSPHERE_PROFILES else "CLASSIC WWF"
        self.crowd_heat = 24.0
        self.active_chant = ""
        self.chant_timer = 0.0
        self.chant_cd = 1.5
        self.chants_triggered = 0

    def profile(self, theme: str | None = None) -> dict[str, Any]:
        t = theme or self.theme
        return ARENA_ATMOSPHERE_PROFILES.get(t, ARENA_ATMOSPHERE_PROFILES["CLASSIC WWF"])

    def add_heat(self, amount: float, *, force_chant: str = "") -> None:
        self.crowd_heat = max(0.0, min(100.0, self.crowd_heat + float(amount)))
        if force_chant and self.chant_cd <= 0.0:
            self.active_chant = force_chant.upper()
            self.chant_timer = 2.1
            self.chant_cd = 5.5
            self.chants_triggered += 1
        elif self.crowd_heat >= 72.0 and self.chant_cd <= 0.0:
            chants = self.profile()["chants"]
            self.active_chant = self.rng.choice(chants)
            self.chant_timer = 2.1
            self.chant_cd = 6.5
            self.chants_triggered += 1

    def update(self, dt: float) -> None:
        # Gently settle heat toward baseline 22% so big sequences feel earned
        if self.crowd_heat > 22.0:
            self.crowd_heat = max(22.0, self.crowd_heat - 2.6 * dt)
        if self.chant_cd > 0.0:
            self.chant_cd = max(0.0, self.chant_cd - dt)
        if self.chant_timer > 0.0:
            self.chant_timer = max(0.0, self.chant_timer - dt)
            if self.chant_timer <= 0.0:
                self.active_chant = ""

    def _get_light_overlay_32(self, theme: str) -> pygame.Surface:
        t = theme if theme in ARENA_ATMOSPHERE_PROFILES else "CLASSIC WWF"
        cached = self._overlay_cache.get(t)
        if cached is not None:
            return cached
        prof = ARENA_ATMOSPHERE_PROFILES[t]
        surf = pygame.Surface((640, 360), pygame.SRCALPHA)
        b1, b2 = prof["beams"]
        # Dual soft angled arena spotlights from upper rafters onto center mat (zero per-frame alloc!)
        pygame.draw.polygon(surf, b1, [(120, 0), (245, 0), (410, 265), (170, 265)])
        pygame.draw.polygon(surf, b2, [(395, 0), (520, 0), (470, 265), (230, 265)])
        # Subtle top/side arena mood vignette
        vr, vg, vb, va = prof["vignette"]
        pygame.draw.rect(surf, (vr, vg, vb, va), (0, 0, 640, 26))
        pygame.draw.rect(surf, (vr, vg, vb, va // 2), (0, 0, 28, 360))
        pygame.draw.rect(surf, (vr, vg, vb, va // 2), (612, 0, 28, 360))
        self._overlay_cache[t] = surf
        return surf

    def draw_lighting_32(self, fb32: pygame.Surface, *, theme: str | None = None, effects_enabled: bool = True, reduced_motion: bool = False) -> None:
        """Blit cached per-arena atmospheric spotlight overlay onto the 640x360 framebuffer."""
        if not effects_enabled or reduced_motion:
            return
        fb32.blit(self._get_light_overlay_32(theme or self.theme), (0, 0))

    def draw_chant_overlay(self, screen: pygame.Surface, *, reduced_motion: bool = False) -> None:
        """Render animated upper-crowd chant wave pill when crowd heat ignites."""
        if not self.active_chant or self.chant_timer <= 0.0:
            return
        from ui_kit import display_font, render_spaced, slant_points, font as ui_font
        if self._chant_font is None:
            self._chant_font = display_font(20)
        prof = self.profile()
        col = prof["chant_color"]
        alpha = max(0, min(255, int(255 * min(1.0, self.chant_timer / 0.35))))
        bob = 0 if reduced_motion else (-3 if int(self.chant_timer * 7.0) % 2 == 0 else 1)
        lab = render_spaced(ui_font(10), "CROWD CHANT", (12, 12, 16), 2)
        txt = self._chant_font.render(str(self.active_chant).upper(), True, (246, 246, 250))
        chip_w = lab.get_width() + 26
        pw = chip_w + txt.get_width() + 34
        ph = 28
        pill = pygame.Surface((pw, ph), pygame.SRCALPHA)
        pygame.draw.polygon(pill, (8, 8, 12, 224), slant_points(pygame.Rect(0, 0, pw, ph), 10))
        pygame.draw.polygon(pill, (*col, 255), slant_points(pygame.Rect(0, 0, chip_w, ph), 10))
        pill.blit(lab, (chip_w // 2 - lab.get_width() // 2 + 1, (ph - lab.get_height()) // 2))
        pill.blit(txt, (chip_w + 10, (ph - txt.get_height()) // 2))
        pygame.draw.rect(pill, (*col, 255), (chip_w, ph - 2, pw - chip_w - 10, 2))
        pill.set_alpha(alpha)
        screen.blit(pill, (WINDOW_W // 2 - pw // 2, 114 + bob))

    def draw_chant_3d(self, surf: pygame.Surface, *, reduced_motion: bool = False) -> bool:
        """Render studio_ui broadcast crowd chant banner for the 3D overlay."""
        if not self.active_chant or self.chant_timer <= 0.0:
            return False
        from render3d import studio_ui as UI
        u = UI.scale(surf)
        W, _H = surf.get_size()
        prof = self.profile()
        col = prof["chant_color"]
        alpha = max(0, min(255, int(255 * min(1.0, self.chant_timer / 0.35))))
        bob = 0 if reduced_motion else int((-2 if int(self.chant_timer * 7.0) % 2 == 0 else 1) * u)
        chant_txt = str(self.active_chant).upper()
        fs = max(12, int(15 * u))
        lab_fs = max(9, int(10 * u))
        chip_w = UI.text_w("CROWD", lab_fs, "ExtraBold") + int(18 * u)
        pw = chip_w + UI.text_w(chant_txt, fs, "ExtraBold") + int(28 * u)
        ph = max(22, int(26 * u))
        pill = pygame.Surface((pw, ph), pygame.SRCALPHA)
        pygame.draw.rect(pill, (10, 12, 18, 224), (0, 0, pw, ph), border_radius=int(6 * u))
        pygame.draw.rect(pill, (*col, 255), (0, 0, chip_w, ph), border_radius=int(6 * u))
        pygame.draw.rect(pill, (*col, 255), (0, 0, pw, ph), 1, border_radius=int(6 * u))
        UI.text(pill, chip_w // 2, ph // 2, "CROWD", lab_fs, (12, 12, 16), "ExtraBold", anchor="center", shadow=False)
        UI.text(pill, chip_w + int(10 * u), ph // 2, chant_txt, fs, UI.WHITE, "ExtraBold", anchor="midleft", shadow=False)
        pill.set_alpha(alpha)
        surf.blit(pill, (W // 2 - pw // 2, int(82 * u) + bob))
        return True
