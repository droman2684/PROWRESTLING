"""Crisp 640x480 (2x 320x240 logical) arcade renderer for WWF WrestleFest."""
from __future__ import annotations

import math
import pygame

from .combat import MatchState, TICKS_PER_SEC
from .reference import (
    FRONT_ROPE_BOT_Y,
    FRONT_ROPE_MID_Y,
    FRONT_ROPE_TOP_Y,
    LOGICAL_H,
    LOGICAL_W,
    PLAYABLE_ROSTER,
    RING_LEFT,
    RING_RIGHT,
)
from .rom_assets import AssetBank

RENDER_W = LOGICAL_W * 2  # 640
RENDER_H = LOGICAL_H * 2  # 480


class ArcadeRenderer:
    def __init__(self, assets: AssetBank) -> None:
        self.assets = assets
        self.canvas = pygame.Surface((RENDER_W, RENDER_H))
        self.ring_bg_2x = pygame.transform.scale(assets.ring_bg, (RENDER_W, RENDER_H))
        pygame.font.init()
        self.font_sm = pygame.font.SysFont("consolas", 16, bold=True)
        self.font_md = pygame.font.SysFont("consolas", 22, bold=True)
        self.font_lg = pygame.font.SysFont("consolas", 34, bold=True)

    def _text(
        self,
        surf: pygame.Surface,
        msg: str,
        x: int,
        y: int,
        color: tuple[int, int, int] = (255, 255, 255),
        font: pygame.font.Font | None = None,
        shadow: bool = True,
        center: bool = False,
    ) -> None:
        f = font or self.font_sm
        if shadow:
            sh = f.render(msg, True, (12, 12, 18))
            r = sh.get_rect(center=(x + 2, y + 2)) if center else sh.get_rect(topleft=(x + 2, y + 2))
            surf.blit(sh, r)
        img = f.render(msg, True, color)
        r = img.get_rect(center=(x, y)) if center else img.get_rect(topleft=(x, y))
        surf.blit(img, r)

    def render_title(self, tick: int, credits: int) -> pygame.Surface:
        s = self.canvas
        s.fill((10, 14, 38))
        pygame.draw.polygon(s, (22, 30, 74), [(0, 480), (180, 0), (260, 0), (120, 480)])
        pygame.draw.polygon(s, (22, 30, 74), [(640, 480), (460, 0), (380, 0), (520, 480)])

        hogan_spr = self.assets.sprites["hogan"]["celebrate"]
        warrior_spr = pygame.transform.flip(self.assets.sprites["warrior"]["celebrate"], True, False)
        s.blit(hogan_spr, (36, 250))
        s.blit(warrior_spr, (640 - 36 - warrior_spr.get_width(), 250))

        pygame.draw.rect(s, (24, 62, 168), (56, 60, 528, 144))
        pygame.draw.rect(s, (244, 212, 32), (56, 60, 528, 144), 4)
        self._text(s, "WWF", 320, 96, (255, 232, 48), self.font_lg, center=True)
        self._text(s, "WRESTLEFEST", 320, 152, (255, 255, 255), self.font_lg, center=True)
        self._text(s, "TECHNOS 1991 ARCADE REPRODUCTION", 320, 230, (160, 200, 255), self.font_sm, center=True)

        if (tick // 28) % 2 == 0:
            self._text(s, "PRESS ENTER OR BUTTON 1 TO START", 320, 316, (255, 232, 48), self.font_md, center=True)

        self._text(s, f"CREDIT: {credits}", 510, 448, (240, 240, 240), self.font_sm)
        self._text(s, self.assets.status_note[:40], 16, 448, (140, 220, 160), self.font_sm)
        self._text(s, "ESC: EXIT   F11: FULLSCREEN", 16, 12, (180, 180, 200), self.font_sm)
        return s

    def render_game_select(self, cursor: int, tick: int, credits: int) -> pygame.Surface:
        s = self.canvas
        s.fill((12, 18, 44))
        self._text(s, "GAME SELECT", 320, 40, (255, 232, 48), self.font_lg, center=True)

        cards = [
            ("ROYAL RUMBLE", "BATTLE ROYAL", "1 WRESTLER PICK", "OVER-THE-TOP ROPE", (190, 42, 42)),
            ("MAIN EVENT", "TAG TEAM MATCH", "2 WRESTLERS PICK", "2V2 PINFALL RULES", (36, 92, 196)),
        ]
        for idx, (title, sub, l1, l2, col) in enumerate(cards):
            rx = 36 + idx * 296
            ry = 96
            rw, rh = 272, 292
            pygame.draw.rect(s, col, (rx, ry, rw, rh))
            pygame.draw.rect(s, (16, 16, 28), (rx + 12, ry + 76, rw - 24, rh - 92))
            if idx == cursor and (tick // 10) % 2 == 0:
                pygame.draw.rect(s, (255, 240, 48), (rx - 4, ry - 4, rw + 8, rh + 8), 4)
            else:
                pygame.draw.rect(s, (190, 190, 210), (rx, ry, rw, rh), 2)
            self._text(s, title, rx + rw // 2, ry + 28, (255, 255, 255), self.font_md, center=True)
            self._text(s, sub, rx + rw // 2, ry + 56, (255, 232, 80), self.font_sm, center=True)
            self._text(s, l1, rx + rw // 2, ry + 144, (235, 235, 245), self.font_sm, center=True)
            self._text(s, l2, rx + rw // 2, ry + 184, (180, 220, 255), self.font_sm, center=True)
            if idx == cursor:
                self._text(s, "1P SELECT", rx + rw // 2, ry + 248, (110, 255, 110), self.font_sm, center=True)

        self._text(s, "LEFT/RIGHT: CHOOSE   ENTER/Z: CONFIRM", 320, 418, (220, 220, 230), self.font_sm, center=True)
        self._text(s, f"CREDIT: {credits}", 510, 452, (240, 240, 240), self.font_sm)
        return s

    def render_player_select(self, mode: str, cursor: int, picks: list[str], tick: int) -> pygame.Surface:
        s = self.canvas
        s.fill((14, 16, 36))
        need = 2 if mode == "tag" else 1
        self._text(s, f"SELECT PLAYERS ({len(picks)}/{need})", 320, 26, (255, 232, 48), self.font_md, center=True)

        for i, spec in enumerate(PLAYABLE_ROSTER):
            col = i % 5
            row = i // 5
            px = 40 + col * 116
            py = 62 + row * 98
            pygame.draw.rect(s, (30, 36, 72), (px, py, 100, 86))
            port = self.assets.portraits.get(spec.key)
            if port:
                if port.get_size() != (48, 48):
                    port = pygame.transform.scale(port, (48, 48))
                s.blit(port, (px + 26, py + 6))
            self._text(s, spec.short_name[:8], px + 50, py + 68, (240, 240, 240), self.font_sm, center=True)
            if spec.key in picks:
                pygame.draw.rect(s, (80, 255, 100), (px, py, 100, 86), 3)
            if i == cursor and (tick // 8) % 2 == 0:
                pygame.draw.rect(s, (255, 232, 48), (px - 3, py - 3, 106, 92), 3)

        cur_spec = PLAYABLE_ROSTER[cursor % len(PLAYABLE_ROSTER)]
        pygame.draw.rect(s, (22, 28, 58), (36, 268, 568, 160))
        pygame.draw.rect(s, (120, 150, 220), (36, 268, 568, 160), 2)
        spr = self.assets.sprites[cur_spec.key]["idle"]
        s.blit(spr, (56, 268 + (160 - spr.get_height()) // 2))
        self._text(s, cur_spec.display_name, 180, 284, (255, 232, 48), self.font_md)
        self._text(s, f"POWER: {cur_spec.power}   SPEED: {cur_spec.speed:.2f}", 180, 326, (220, 235, 255), self.font_sm)
        self._text(s, f"FINISHER: {cur_spec.finisher_name}", 180, 360, (120, 255, 140), self.font_sm)
        self._text(s, "ARROWS: MOVE   Z/ENTER: PICK   X: BACK", 320, 452, (210, 210, 220), self.font_sm, center=True)
        return s

    def render_entrance(self, picks: list[str], tick: int) -> pygame.Surface:
        s = self.canvas
        s.fill((20, 10, 32))
        pygame.draw.rect(s, (88, 22, 86), (0, 0, 144, 400))
        pygame.draw.rect(s, (88, 22, 86), (496, 0, 144, 400))
        pygame.draw.polygon(s, (56, 62, 92), [(184, 40), (456, 40), (544, 480), (96, 480)])
        pygame.draw.rect(s, (24, 72, 176), (236, 24, 168, 48))
        self._text(s, "WWF", 320, 48, (255, 232, 48), self.font_md, center=True)

        progress = min(1.0, tick / 135.0)
        wy = int(96 + progress * 220)
        pose = "walk_a" if (tick // 10) % 2 == 0 else "walk_b"
        for idx, key in enumerate(picks[:2]):
            spr = self.assets.sprites[key][pose]
            wx = 260 + (idx * 80 - (40 if len(picks) > 1 else 0))
            s.blit(spr, (wx, wy))

        names = " & ".join(p.upper() for p in picks[:2])
        self._text(s, names, 320, 436, (255, 232, 48), self.font_md, center=True)
        return s

    def render_match(self, match: MatchState) -> pygame.Surface:
        s = self.canvas
        s.blit(self.ring_bg_2x, (0, 0))

        for ry, rcol in ((92, (215, 42, 42)), (112, (238, 238, 245)), (132, (44, 92, 218))):
            pygame.draw.line(s, rcol, (RING_LEFT * 2, ry), (RING_RIGHT * 2, ry), 3)

        drawables: list[tuple[float, str, object]] = [(match.referee.y, "ref", match.referee)]
        for w in match.wrestlers:
            if not w.eliminated:
                drawables.append((w.y, "w", w))
        drawables.sort(key=lambda item: item[0])

        for _, kind, obj in drawables:
            if kind == "ref":
                ref = obj
                spr = self.assets.ref_sprites.get(ref.pose_name(), self.assets.ref_sprites["idle"])
                if ref.facing < 0:
                    spr = pygame.transform.flip(spr, True, False)
                rx, ry = int(ref.x * 2), int(ref.y * 2)
                pygame.draw.ellipse(s, (16, 24, 48), (rx - 26, ry - 8, 52, 14))
                s.blit(spr, (rx - spr.get_width() // 2, ry - spr.get_height()))
            else:
                w = obj
                if w.invuln_ticks > 0 and (w.invuln_ticks // 3) % 2 == 1:
                    continue
                spr = self.assets.sprites[w.spec.key].get(w.pose_name(), self.assets.sprites[w.spec.key]["idle"])
                if w.facing < 0:
                    spr = pygame.transform.flip(spr, True, False)
                wx = int(w.x * 2)
                wy_ground = int(w.y * 2)
                wy_air = int((w.y - w.z) * 2)
                pygame.draw.ellipse(s, (16, 24, 48), (wx - 30, wy_ground - 9, 60, 16))
                s.blit(spr, (wx - spr.get_width() // 2, wy_air - spr.get_height()))
                if w.is_human:
                    self._text(s, f"{w.slot_idx + 1}P", wx, wy_air - spr.get_height() - 12, (80, 255, 80), self.font_sm, center=True)

        for ry, rcol in (
            (FRONT_ROPE_TOP_Y * 2, (220, 42, 42)),
            (FRONT_ROPE_MID_Y * 2, (240, 240, 248)),
            (FRONT_ROPE_BOT_Y * 2, (44, 96, 224)),
        ):
            pygame.draw.line(s, rcol, (0, ry), (RENDER_W, ry), 4)
            pygame.draw.line(s, (24, 24, 36), (0, ry + 4), (RENDER_W, ry + 4), 2)

        self._render_top_hud(s, match)

        secs = max(0, match.time_remaining_ticks // TICKS_PER_SEC)
        mm, ss = divmod(secs, 60)
        self._text(s, "TIME", 12, 452, (80, 255, 80), self.font_md)
        self._text(s, f"{mm:02d}:{ss:02d}", 76, 452, (255, 220, 40), self.font_md)
        self._text(s, f"CREDIT: {match.credits}", 510, 452, (245, 245, 245), self.font_sm)

        human_down = next((w for w in match.wrestlers if w.is_human and w.action == "downed" and w.getup_needed > 0), None)
        if human_down is not None:
            self._render_getup_overlay(s, match.tick)

        if match.active_pin is not None and match.pin_count > 0:
            self._text(s, str(match.pin_count), 320, 144, (255, 48, 48), self.font_lg, center=True)
        if match.banner_ticks > 0 and match.banner_text:
            pygame.draw.rect(s, (16, 20, 48), (88, 52, 464, 32))
            pygame.draw.rect(s, (255, 232, 48), (88, 52, 464, 32), 2)
            self._text(s, match.banner_text, 320, 68, (255, 232, 48), self.font_sm, center=True)

        if match.match_over and match.winner_text:
            pygame.draw.rect(s, (12, 18, 44), (48, 196, 544, 88))
            pygame.draw.rect(s, (255, 232, 48), (48, 196, 544, 88), 3)
            self._text(s, match.winner_text, 320, 226, (255, 232, 48), self.font_sm, center=True)
            self._text(s, "PRESS ENTER TO CONTINUE", 320, 260, (240, 240, 240), self.font_sm, center=True)

        return s

    def _render_top_hud(self, s: pygame.Surface, match: MatchState) -> None:
        humans = {w.slot_idx: w for w in match.wrestlers if w.is_human and w.slot_idx >= 0}
        for slot in range(4):
            sx = slot * 160
            w = humans.get(slot)
            if w is not None and not w.eliminated:
                pygame.draw.rect(s, (20, 24, 64), (sx, 0, 156, 48))
                port = self.assets.portraits.get(w.spec.key)
                if port:
                    if port.get_size() != (48, 48):
                        port = pygame.transform.scale(port, (48, 48))
                    s.blit(port, (sx, 0))
                self._text(s, f"{slot + 1}P", sx + 54, 4, (80, 255, 80), self.font_sm)
                ratio = max(0.0, min(1.0, w.hp / max(1, w.max_hp)))
                bar_col = (240, 224, 32) if ratio > 0.3 else (232, 44, 44)
                pygame.draw.rect(s, (40, 16, 16), (sx + 54, 26, 98, 16))
                pygame.draw.rect(s, bar_col, (sx + 54, 26, int(98 * ratio), 16))
            else:
                self._text(s, f"PUSH {slot + 1}", sx + 22, 4, (255, 232, 48), self.font_sm)
                self._text(s, "BUY-IN", sx + 30, 24, (255, 255, 255), self.font_sm)

    def _render_getup_overlay(self, s: pygame.Surface, tick: int) -> None:
        cx, cy = 84, 336
        pts = []
        for i in range(12):
            ang = i * math.pi / 6.0
            r = 56 if i % 2 == 0 else 30
            pts.append((cx + int(math.cos(ang) * r), cy + int(math.sin(ang) * r)))
        pygame.draw.polygon(s, (40, 235, 235), pts)
        self._text(s, "GET UP!", cx, cy - 76, (64, 240, 240), self.font_md, center=True)
        pygame.draw.circle(s, (220, 220, 230), (cx, cy + 24), 22)
        pygame.draw.circle(s, (24, 24, 32), (cx, cy + 24), 22, 3)
        dy = 8 if (tick // 5) % 2 == 0 else -4
        pygame.draw.rect(s, (220, 160, 40), (cx - 20, cy - 36 + dy, 40, 36))
        pygame.draw.rect(s, (24, 24, 32), (cx - 20, cy - 36 + dy, 40, 36), 3)
        pygame.draw.rect(s, (220, 160, 40), (cx - 8, cy - 4 + dy, 14, 28))
        pygame.draw.rect(s, (24, 24, 32), (cx - 8, cy - 4 + dy, 14, 28), 2)


def present_integer_scaled(logical: pygame.Surface, target: pygame.Surface) -> None:
    """Blit logical surface onto target using aspect-preserving integer or clean fit."""
    lw, lh = logical.get_size()
    tw, th = target.get_size()
    int_scale = min(tw // lw, th // lh)
    if int_scale >= 1 and (tw % lw == 0 or th % lh == 0 or lw == LOGICAL_W):
        dw, dh = lw * int_scale, lh * int_scale
    else:
        scale = min(tw / lw, th / lh)
        dw, dh = max(1, int(lw * scale)), max(1, int(lh * scale))
    ox = (tw - dw) // 2
    oy = (th - dh) // 2
    target.fill((0, 0, 0))
    if (dw, dh) == (lw, lh):
        target.blit(logical, (ox, oy))
    else:
        scaled = pygame.transform.scale(logical, (dw, dh))
        target.blit(scaled, (ox, oy))
