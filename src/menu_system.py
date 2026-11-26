"""M1 Complete Controller-First Menu System: Home, Pause, Options, Controls/Help & Safe Confirm Dialogs.

Features:
  - Consistent keyboard + gamepad navigation across every screen (D-pad / Left Stick / Arrows / WASD,
    A/Enter/Space confirm, B/Back/Esc cancel, Start/P pause).
  - Reusable `ConfirmDialog` with default-safe CANCEL focus for Restart Match, Exit Match, and
    Overwrite Existing Career Save.
  - `HomeScreen` featuring live 32-bit Legend spotlight portraits, Championship Belts, Career status
    card, save-error surfacing, and 5 primary actions (Play, Career, Training, Options, Quit).
  - `OptionsScreen` exposing Presentation (Entrances, Camera, HUD, Hints, FX, Reduced Motion),
    Gameplay (CPU Difficulty), and Audio (Master/SFX/Crowd volumes, Music toggle, Mute) — usable
    both from Home AND live inside the in-match Pause Menu!
  - `ControlsScreen` displaying live keyboard + controller mappings and mode rules.
  - `PauseMenuOverlay` with Resume, Controls, Settings, Restart (confirmed), and Exit (confirmed),
    plus explicit focus-loss and controller-disconnect banners.
"""

from __future__ import annotations

import math
from typing import Any
import pygame

from career_mode import CAREER_LADDERS, draw_championship_belt
from roster import ROSTER, ROSTER_BY_ID
from settings_store import (
    AI_DIFF_OPTIONS,
    CAMERA_MODES,
    DISPLAY_MODES,
    ENTRANCE_MODES,
    GRAPPLE_LOADOUT_MODES,
    HUD_MODES,
    SettingsStore,
)

WINDOW_W, WINDOW_H = 1280, 720


def _render_fit(font: pygame.font.Font, text: str, color: tuple[int, int, int], max_w: int) -> pygame.Surface:
    surf = font.render(text, True, color)
    if surf.get_width() > max_w > 0:
        nh = max(8, int(round(surf.get_height() * (max_w / float(surf.get_width())))))
        surf = pygame.transform.smoothscale(surf, (max_w, nh))
    return surf


def _key_label(kc: int) -> str:
    try:
        nm = pygame.key.name(kc).upper()
    except Exception:
        return str(kc)
    aliases = {
        "LEFT SHIFT": "L-SHIFT",
        "RIGHT SHIFT": "R-SHIFT",
        "RIGHT CTRL": "R-CTRL",
        "LEFT CTRL": "L-CTRL",
        "RETURN": "ENTER",
        "BACKSPACE": "BKSP",
        "SPACE": "SPACE",
    }
    return aliases.get(nm, nm)


def read_menu_pad_dir(pad) -> tuple[int, int]:
    """Read quantized (-1/0/+1, -1/0/+1) menu navigation direction from a gamepad."""
    if pad is None:
        return 0, 0
    try:
        ax = pad.get_axis(0) if pad.get_numaxes() >= 1 else 0.0
        ay = pad.get_axis(1) if pad.get_numaxes() >= 2 else 0.0
        hx, hy = pad.get_hat(0) if pad.get_numhats() >= 1 else (0, 0)
    except Exception:
        return 0, 0
    dx = hx if hx != 0 else (1 if ax > 0.55 else -1 if ax < -0.55 else 0)
    dy = -hy if hy != 0 else (1 if ay > 0.55 else -1 if ay < -0.55 else 0)
    return dx, dy


# =============================================================================
#  1. SAFE MODAL CONFIRMATION DIALOG (DEFAULT-SAFE FOCUS ON CANCEL!)
# =============================================================================

class ConfirmDialog:
    """Reusable modal confirmation dialog for destructive actions (Restart, Exit, New Career)."""

    def __init__(
        self,
        title: str,
        lines: list[str],
        confirm_label: str = "CONFIRM",
        cancel_label: str = "CANCEL",
        action_id: str = "",
        payload: Any = None,
        danger: bool = True,
        default_confirm: bool = False,
    ) -> None:
        self.title = title
        self.lines = list(lines)
        self.confirm_label = confirm_label
        self.cancel_label = cancel_label
        self.action_id = action_id
        self.payload = payload
        self.danger = danger
        # 0 = CANCEL (safe default!), 1 = CONFIRM
        self.cursor: int = 1 if default_confirm else 0
        self.axis_cooldown: float = 0.0

        self.hdr_font = pygame.font.SysFont("segoeui", 22, bold=True)
        self.body_font = pygame.font.SysFont("segoeui", 15, bold=True)
        self.btn_font = pygame.font.SysFont("segoeui", 15, bold=True)
        self.sub_font = pygame.font.SysFont("segoeui", 12, bold=True)

    def navigate(self, dx: int, dy: int = 0) -> bool:
        if dx != 0 or dy != 0:
            self.cursor = 1 - self.cursor
            return True
        return False

    def handle_key(self, key: int) -> str:
        """Returns 'confirm', 'cancel', 'move', or ''."""
        if key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            return "cancel"
        if key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d, pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s, pygame.K_TAB):
            self.navigate(1)
            return "move"
        if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
            return "confirm" if self.cursor == 1 else "cancel"
        return ""

    def handle_pad_button(self, act_pad: str) -> str:
        if act_pad in ("B", "BACK"):
            return "cancel"
        if act_pad in ("A", "START"):
            return "confirm" if self.cursor == 1 else "cancel"
        return ""

    def update(self, dt: float, pad1, sfx=None) -> None:
        if self.axis_cooldown > 0.0:
            self.axis_cooldown = max(0.0, self.axis_cooldown - dt)
        if pad1 is not None and self.axis_cooldown <= 0.0:
            dx, dy = read_menu_pad_dir(pad1)
            if dx != 0 or dy != 0:
                self.navigate(dx, dy)
                if sfx is not None:
                    sfx.play("ui_move")
                self.axis_cooldown = 0.22

    def draw(self, surf: pygame.Surface) -> None:
        dim = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
        dim.fill((6, 8, 16, 178))
        surf.blit(dim, (0, 0))

        bw = 580
        bh = 166 + len(self.lines) * 26
        box = pygame.Rect(WINDOW_W // 2 - bw // 2, WINDOW_H // 2 - bh // 2, bw, bh)
        accent = (238, 86, 72) if self.danger else (248, 214, 58)
        pygame.draw.rect(surf, (16, 20, 32), box, border_radius=12)
        pygame.draw.rect(surf, accent, box, 3, border_radius=12)

        hdr = _render_fit(self.hdr_font, self.title, (255, 236, 128) if not self.danger else (255, 138, 118), bw - 40)
        surf.blit(hdr, (box.centerx - hdr.get_width() // 2, box.y + 18))
        pygame.draw.line(surf, (54, 66, 92), (box.x + 24, box.y + 52), (box.right - 24, box.y + 52), 1)

        ly = box.y + 66
        for line in self.lines:
            lt = _render_fit(self.body_font, line, (226, 234, 244), bw - 48)
            surf.blit(lt, (box.centerx - lt.get_width() // 2, ly))
            ly += 26

        # Buttons: [ CANCEL ] (0)  [ CONFIRM ] (1)
        btn_w, btn_h = 220, 44
        gap = 28
        bx0 = box.centerx - btn_w - gap // 2
        bx1 = box.centerx + gap // 2
        by = box.bottom - 74

        for idx, (bx, lbl, is_conf) in enumerate(((bx0, self.cancel_label, False), (bx1, self.confirm_label, True))):
            sel = (self.cursor == idx)
            r = pygame.Rect(bx, by, btn_w, btn_h)
            if is_conf:
                bg = (142, 34, 38) if (sel and self.danger) else ((58, 52, 22) if sel else (28, 30, 42))
                bd = (255, 224, 72) if sel else (82, 56, 64)
            else:
                bg = (36, 54, 86) if sel else (24, 28, 40)
                bd = (255, 224, 72) if sel else (58, 70, 92)
            pygame.draw.rect(surf, bg, r, border_radius=7)
            pygame.draw.rect(surf, bd, r, 3 if sel else 1, border_radius=7)
            prefix = "> " if sel else ""
            bt = _render_fit(self.btn_font, prefix + lbl, (255, 246, 178) if sel else (212, 222, 236), btn_w - 18)
            surf.blit(bt, (r.centerx - bt.get_width() // 2, r.centery - bt.get_height() // 2))

        foot = self.sub_font.render("LEFT/RIGHT: Choose  |  A / ENTER: Select  |  B / ESC: Cancel Safely", True, (158, 174, 196))
        surf.blit(foot, (box.centerx - foot.get_width() // 2, box.bottom - 22))


# =============================================================================
#  2. HOME SCREEN (MAIN PPV TITLE HUB)
# =============================================================================

HOME_ITEMS: tuple[tuple[str, str, str], ...] = (
    ("play", "PLAY MATCH", "All 12 Modes: Singles, Tag, Steel Cage, Ladder, Royal Rumble & More"),
    ("career", "CHAMPIONSHIP CAREER", "Climb the WWF Intercontinental, World Heavyweight & Tag Team Ladders"),
    ("training", "TRAINING RING", "1 vs 1 Practice Ring • Dummy AI • Collision Boxes • Finisher Drill"),
    ("options", "OPTIONS & AUDIO", "Entrances, Camera, HUD, Effects, Reduced Motion, Difficulty & Volume"),
    ("quit", "QUIT GAME", "Exit Front Page Sports: Pro Wrestling"),
)


class HomeScreen:
    """Controller-first PPV Title / Home Screen."""

    def __init__(self, portraits: dict[str, pygame.Surface], career_state=None, settings_store: SettingsStore | None = None) -> None:
        self.portraits = portraits
        self.career_state = career_state
        self.settings_store = settings_store
        self.cursor: int = 0
        self.anim_time: float = 0.0
        self.axis_cooldown: float = 0.0

        self.hero_font = pygame.font.SysFont("impact", 46)
        self.sub_hero_font = pygame.font.SysFont("segoeui", 16, bold=True)
        self.item_font = pygame.font.SysFont("segoeui", 20, bold=True)
        self.desc_font = pygame.font.SysFont("segoeui", 13, bold=True)
        self.sec_font = pygame.font.SysFont("segoeui", 15, bold=True)
        self.small_font = pygame.font.SysFont("segoeui", 12, bold=True)
        self.badge_font = pygame.font.SysFont("segoeui", 11, bold=True)

        self._showcase_ids = ["isabel", "hogan", "bret", "macho", "hbk", "austin", "rock", "sting", "flair"]
        self._big_heads: dict[str, pygame.Surface] = {}
        self._mini_heads: dict[str, pygame.Surface] = {}
        for wid, raw_p in portraits.items():
            src = raw_p if isinstance(raw_p, pygame.Surface) else raw_p["lift"]["R"][0][0]
            self._big_heads[wid] = pygame.transform.scale(src, (108, 108))
            self._mini_heads[wid] = pygame.transform.scale(src, (56, 56))

    def move_cursor(self, dy: int) -> bool:
        if dy == 0:
            return False
        self.cursor = (self.cursor + dy) % len(HOME_ITEMS)
        return True

    def current_action(self) -> str:
        return HOME_ITEMS[self.cursor][0]

    def handle_key(self, key: int) -> str:
        """Return 'move', 'controls', action_id ('play'/'career'/'training'/'options'/'quit'), or ''."""
        if key in (pygame.K_UP, pygame.K_w):
            self.move_cursor(-1)
            return "move"
        if key in (pygame.K_DOWN, pygame.K_s):
            self.move_cursor(+1)
            return "move"
        if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
            return self.current_action()
        if key in (pygame.K_c, pygame.K_F1):
            return "controls"
        if key == pygame.K_k:
            return "tournament"
        if key == pygame.K_v:
            return "ppv_show"
        if key == pygame.K_l:
            return "create_legend"
        if key == pygame.K_h:
            return "hall_of_fame"
        if key == pygame.K_e:
            return "export_records"
        if key == pygame.K_i:
            return "intro"
        if key == pygame.K_ESCAPE:
            return "quit"
        return ""

    def handle_pad_button(self, act_pad: str) -> str:
        if act_pad in ("A", "START"):
            return self.current_action()
        if act_pad == "X":
            return "tournament"
        if act_pad == "RING":
            return "ppv_show"
        if act_pad == "Y":
            return "controls"
        return ""

    def update(self, dt: float, pad1, pad2=None, sfx=None) -> None:
        self.anim_time += dt
        if self.axis_cooldown > 0.0:
            self.axis_cooldown = max(0.0, self.axis_cooldown - dt)
        for pad in (pad1, pad2):
            if pad is None or self.axis_cooldown > 0.0:
                continue
            _, dy = read_menu_pad_dir(pad)
            if dy != 0:
                self.move_cursor(dy)
                if sfx is not None:
                    sfx.play("ui_move")
                self.axis_cooldown = 0.20
                break

    def draw(self, surf: pygame.Surface, pad_count: int = 0) -> None:
        surf.fill((10, 13, 22))
        reduced = bool(self.settings_store and self.settings_store.settings.reduced_motion)

        # Subtle PPV arena spotlight beams in upper backdrop
        beam_surf = pygame.Surface((WINDOW_W, 240), pygame.SRCALPHA)
        sway = 0.0 if reduced else math.sin(self.anim_time * 0.9) * 34.0
        for cx0, col in ((220, (54, 118, 244, 24)), (640, (248, 206, 56, 26)), (1060, (232, 62, 132, 24))):
            pts = [(int(cx0 + sway), 0), (int(cx0 - 170 + sway * 0.5), 240), (int(cx0 + 170 + sway * 0.5), 240)]
            pygame.draw.polygon(beam_surf, col, pts)
        surf.blit(beam_surf, (0, 0))

        # Top PPV Header Banner
        pygame.draw.rect(surf, (8, 10, 18), (0, 0, WINDOW_W, 118))
        pygame.draw.line(surf, (248, 206, 54), (0, 118), (WINDOW_W, 118), 3)
        pygame.draw.line(surf, (232, 62, 152), (0, 122), (WINDOW_W, 122), 2)

        t_sh = self.hero_font.render("FRONT PAGE SPORTS: PRO WRESTLING", True, (18, 14, 8))
        t_fg = self.hero_font.render("FRONT PAGE SPORTS: PRO WRESTLING", True, (255, 236, 118))
        surf.blit(t_sh, (36 + 3, 18 + 3))
        surf.blit(t_fg, (36, 18))
        sub = self.sub_hero_font.render(f"32-BIT ARCADE CHAMPIONSHIP EDITION  •  {len(ROSTER)} LEGENDS  •  12 MATCH MODES  •  11 CLASSIC ARENAS", True, (192, 214, 244))
        surf.blit(sub, (38, 76))

        # Top-right hardware & audio status badge
        pad_col = (112, 238, 156) if pad_count > 0 else (188, 198, 214)
        pad_s = f"CONTROLLERS: {pad_count} CONNECTED" if pad_count > 0 else "KEYBOARD READY  •  PLUG IN GAMEPAD ANYTIME"
        pt = self.badge_font.render(pad_s, True, pad_col)
        pr = pygame.Rect(WINDOW_W - pt.get_width() - 38, 22, pt.get_width() + 20, 24)
        pygame.draw.rect(surf, (18, 24, 38), pr, border_radius=5)
        pygame.draw.rect(surf, pad_col, pr, 1, border_radius=5)
        surf.blit(pt, (pr.x + 10, pr.y + 5))

        if self.settings_store is not None:
            st = self.settings_store.settings
            cfg_s = f"ENTRANCES: {st.entrances_mode}  •  CAM: {st.camera_mode}  •  CPU: {st.ai_difficulty}"
            ct = self.badge_font.render(cfg_s, True, (226, 206, 132))
            surf.blit(ct, (WINDOW_W - ct.get_width() - 22, 54))

        # ---- LEFT COLUMN: PRIMARY CONTROLLER-FIRST MENU ----
        menu_x, menu_y, menu_w = 38, 148, 560
        for idx, (act_id, title, desc) in enumerate(HOME_ITEMS):
            is_sel = (idx == self.cursor)
            r = pygame.Rect(menu_x, menu_y + idx * 92, menu_w, 80)
            if is_sel:
                bg = (46, 40, 22) if act_id in ("play", "career") else (32, 44, 70)
                bd = (255, 222, 68)
                bw = 3
            else:
                bg = (18, 22, 34)
                bd = (52, 64, 88)
                bw = 1
            pygame.draw.rect(surf, bg, r, border_radius=9)
            pygame.draw.rect(surf, bd, r, bw, border_radius=9)
            # Left accent bar
            bar_c = (248, 214, 58) if is_sel else ((232, 62, 152) if act_id == "play" else (58, 72, 102))
            pygame.draw.rect(surf, bar_c, (r.x + 4, r.y + 8, 6, r.h - 16), border_radius=3)

            dyn_title = title
            dyn_desc = desc
            if act_id == "career" and self.career_state is not None and self.career_state.active:
                pe = self.career_state.player_entry
                dyn_title = f"CHAMPIONSHIP CAREER  ({pe['name']})"
                dyn_desc = f"Saved: {self.career_state.wins}W-{self.career_state.losses}L • Continue or Start New Career"

            prefix = ">  " if is_sel else "   "
            tt = _render_fit(self.item_font, prefix + dyn_title, (255, 242, 138) if is_sel else (238, 242, 248), menu_w - 36)
            dt = _render_fit(self.desc_font, dyn_desc, (214, 224, 240) if is_sel else (146, 160, 182), menu_w - 44)
            surf.blit(tt, (r.x + 18, r.y + 12))
            surf.blit(dt, (r.x + 28, r.y + 46))

        # Quick Events & Controls pills beneath menu (zero shift to HOME_ITEMS indices 0..4!)
        ev_y = menu_y + len(HOME_ITEMS) * 92 + 4
        half_w = (menu_w - 10) // 2
        kotr_r = pygame.Rect(menu_x, ev_y, half_w, 34)
        ppv_r = pygame.Rect(menu_x + half_w + 10, ev_y, half_w, 34)
        for er, ec, txt_s in (
            (kotr_r, (248, 210, 58), "[K] / [X]: KING OF THE RING"),
            (ppv_r, (232, 82, 168), "[V] / [LB]: BOOK PPV SHOW"),
        ):
            pygame.draw.rect(surf, (22, 24, 38), er, border_radius=6)
            pygame.draw.rect(surf, ec, er, 2, border_radius=6)
            et = _render_fit(self.small_font, txt_s, ec, er.w - 12)
            surf.blit(et, (er.centerx - et.get_width() // 2, er.centery - et.get_height() // 2))

        ctrl_r = pygame.Rect(menu_x, ev_y + 40, menu_w, 26)
        pygame.draw.rect(surf, (16, 22, 34), ctrl_r, border_radius=5)
        pygame.draw.rect(surf, (68, 92, 136), ctrl_r, 1, border_radius=5)
        c_lbl = _render_fit(self.small_font, "[H]: HALL OF FAME • [L]: CREATE-A-LEGEND • [E]: EXPORT • [Y]/[C]: CONTROLS • [I]: INTRO", (152, 212, 252), ctrl_r.w - 16)
        surf.blit(c_lbl, (ctrl_r.centerx - c_lbl.get_width() // 2, ctrl_r.centery - c_lbl.get_height() // 2))

        # ---- RIGHT COLUMN: PPV CHAMPIONSHIP SHOWCASE & CAREER STATUS CARD ----
        rp = pygame.Rect(632, 148, WINDOW_W - 670, 502)
        pygame.draw.rect(surf, (16, 20, 32), rp, border_radius=10)
        pygame.draw.rect(surf, (66, 80, 112), rp, 2, border_radius=10)

        # Championship Gold Showcase Strip (WWF World, Intercontinental & Tag Team!)
        belt_hdr = self.sec_font.render("SANCTIONED WWF CHAMPIONSHIPS (TRIPLE CROWN)", True, (248, 222, 86))
        surf.blit(belt_hdr, (rp.x + 18, rp.y + 14))
        ic_won = bool(self.career_state and self.career_state.active and self.career_state.ladders.get("IC", {}).get("champion"))
        w_won = bool(self.career_state and self.career_state.active and self.career_state.ladders.get("WORLD", {}).get("champion"))
        tag_won = bool(self.career_state and self.career_state.active and self.career_state.ladders.get("TAG", {}).get("champion"))
        b_w = (rp.w - 56) // 3
        for bi, (bk, bname, won) in enumerate((("WORLD", "WWF WORLD", w_won), ("IC", "INTERCONTINENTAL", ic_won), ("TAG", "WWF TAG TEAM", tag_won))):
            bx = rp.x + 16 + bi * (b_w + 12)
            br = pygame.Rect(bx, rp.y + 40, b_w, 108)
            pygame.draw.rect(surf, (24, 28, 44), br, border_radius=7)
            pygame.draw.rect(surf, (244, 202, 54) if won else (58, 70, 96), br, 2 if won else 1, border_radius=7)
            draw_championship_belt(surf, pygame.Rect(br.centerx - 62, br.y + 10, 124, 54), bk, unlocked=True)
            bn = _render_fit(self.small_font, bname, (252, 236, 136), br.w - 10)
            surf.blit(bn, (br.centerx - bn.get_width() // 2, br.y + 70))
            st_s = "CHAMPION!" if won else "CAREER LADDER"
            st_t = self.badge_font.render(st_s, True, (112, 238, 156) if won else (148, 164, 188))
            surf.blit(st_t, (br.centerx - st_t.get_width() // 2, br.y + 88))

        # Featured Legends Lineup Strip
        leg_y = rp.y + 166
        surf.blit(self.sec_font.render(f"FEATURED {len(ROSTER)}-LEGEND ROSTER", True, (216, 228, 246)), (rp.x + 18, leg_y))
        rot_idx = 0 if reduced else int(self.anim_time / 2.2) % len(self._showcase_ids)
        feat_id = self._showcase_ids[rot_idx]
        feat_ent = ROSTER_BY_ID.get(feat_id, ROSTER[0])
        f_card = pygame.Rect(rp.x + 16, leg_y + 24, rp.w - 32, 128)
        pygame.draw.rect(surf, (22, 26, 40), f_card, border_radius=8)
        pygame.draw.rect(surf, feat_ent["color"], f_card, 2, border_radius=8)
        if feat_id in self._big_heads:
            hb = pygame.Rect(f_card.x + 12, f_card.y + 10, 108, 108)
            pygame.draw.rect(surf, (12, 14, 22), hb, border_radius=6)
            surf.blit(self._big_heads[feat_id], hb.topleft)
            pygame.draw.rect(surf, feat_ent["color"], hb, 2, border_radius=6)
        fx = f_card.x + 134
        surf.blit(self.badge_font.render("SPOTLIGHT LEGEND", True, (154, 174, 204)), (fx, f_card.y + 14))
        surf.blit(_render_fit(self.item_font, feat_ent["name"], (252, 252, 255), f_card.w - 150), (fx, f_card.y + 30))
        surf.blit(_render_fit(self.desc_font, f"{feat_ent['nickname']}  •  {feat_ent['finisher']}", feat_ent["color"], f_card.w - 150), (fx, f_card.y + 58))
        surf.blit(self.small_font.render("16-Frame Grapple, Strikes, Aerials, Throws & Signature Finishers", True, (186, 202, 224)), (fx, f_card.y + 86))

        # Mini portrait mosaic strip
        my = f_card.bottom + 14
        for mi, wid in enumerate(self._showcase_ids):
            mx = rp.x + 16 + mi * 72
            if mx + 58 > rp.right - 12:
                break
            mr = pygame.Rect(mx, my, 58, 58)
            ent = ROSTER_BY_ID.get(wid, ROSTER[0])
            pygame.draw.rect(surf, (14, 16, 24), mr, border_radius=5)
            if wid in self._mini_heads:
                surf.blit(self._mini_heads[wid], (mr.x + 1, mr.y + 1))
            pygame.draw.rect(surf, (255, 224, 72) if wid == feat_id else ent["color"], mr, 2 if wid == feat_id else 1, border_radius=5)

        # Career Save & Storage Status Box (surfaces any Career or Settings save error clearly!)
        st_box = pygame.Rect(rp.x + 16, rp.bottom - 94, rp.w - 32, 78)
        save_err = ""
        if self.career_state is not None and getattr(self.career_state, "last_save_error", ""):
            save_err = f"CAREER SAVE WARNING: {self.career_state.last_save_error}"
        elif self.settings_store is not None and self.settings_store.last_error:
            save_err = f"SETTINGS WARNING: {self.settings_store.last_error}"

        pygame.draw.rect(surf, (42, 18, 22) if save_err else (20, 26, 38), st_box, border_radius=7)
        pygame.draw.rect(surf, (244, 92, 82) if save_err else (58, 76, 106), st_box, 2 if save_err else 1, border_radius=7)
        if save_err:
            surf.blit(self.sec_font.render("SAVE / STORAGE ALERT", True, (255, 138, 122)), (st_box.x + 14, st_box.y + 10))
            surf.blit(_render_fit(self.small_font, save_err, (255, 226, 212), st_box.w - 28), (st_box.x + 14, st_box.y + 38))
        elif self.career_state is not None and self.career_state.active:
            pe = self.career_state.player_entry
            ic_r = self.career_state.ladders["IC"]["rung"]
            wr_r = self.career_state.ladders["WORLD"]["rung"]
            tg_r = self.career_state.ladders["TAG"]["rung"]
            tg_won = bool(self.career_state.ladders["TAG"]["champion"])
            surf.blit(self.sec_font.render(f"ACTIVE CAREER SAVE:  {pe['name']}  ({self.career_state.wins}W - {self.career_state.losses}L)", True, (248, 226, 98)), (st_box.x + 14, st_box.y + 10))
            st_line = (
                f"IC: {'CHAMP' if ic_won else f'R{ic_r + 1}/6'}  |  "
                f"World: {'CHAMP' if w_won else f'R{wr_r + 1}/6'}  |  "
                f"Tag: {'CHAMP' if tg_won else f'R{tg_r + 1}/6'}  |  Protected on New Career"
            )
            surf.blit(_render_fit(self.small_font, st_line, (182, 222, 194), st_box.w - 28), (st_box.x + 14, st_box.y + 40))
        else:
            surf.blit(self.sec_font.render("NO ACTIVE CAREER SAVE YET", True, (192, 206, 228)), (st_box.x + 14, st_box.y + 10))
            surf.blit(self.small_font.render("Choose CHAMPIONSHIP CAREER to pick your Superstar and chase WWF Gold!", True, (148, 166, 192)), (st_box.x + 14, st_box.y + 40))

        # Bottom Navigation Bar
        foot = "UP/DOWN / D-PAD: Navigate   |   A / ENTER: Select   |   Y / C: Controls & Rules   |   F8: Music   F9: Mute   -/=: Volume"
        ft = self.small_font.render(foot, True, (172, 186, 206))
        surf.blit(ft, (WINDOW_W // 2 - ft.get_width() // 2, WINDOW_H - 28))


# =============================================================================
#  3. UNIFIED OPTIONS SCREEN (WORKS FROM BOTH HOME AND LIVE IN-MATCH PAUSE!)
# =============================================================================

OPTIONS_ROWS: tuple[tuple[str, str, str], ...] = (
    ("entrances_mode", "RING ENTRANCES", "Full PPV walkout, Short card + intro, or Off for instant bell"),
    ("camera_mode", "CAMERA FRAMING (F10)", "ARCADE dynamic zoom vs WIDE classic full-ring fixed camera"),
    ("hud_mode", "MULTI-MAN HUD (F11)", "CLASSIC P1 + Target vs ALL fighters compact top strip"),
    ("show_hints", "CONTROL HINTS (H)", "Show contextual ground, ladder, tag & cage button tips"),
    ("effects_enabled", "IMPACT FX (F7)", "Hit sparks, shockwaves, smears & motion trails"),
    ("reduced_motion", "REDUCED MOTION (F6)", "Locks camera zoom, suppresses shake, flashes & mat bounce"),
    ("ai_difficulty", "CPU DIFFICULTY (F5)", "AI reaction delay, grapple pace & aggressiveness"),
    ("master_volume", "MASTER VOLUME (-/=)", "Overall game audio level"),
    ("bgm_enabled", "BACKGROUND MUSIC (F8)", "Toggle looping arena background music (Rockhouse)"),
    ("muted", "MUTE ALL AUDIO (F9)", "Silence all sound effects, crowd beds & music"),
    ("sfx_volume", "IMPACT SFX VOLUME", "Strikes, mat slams, rope snaps, ring bell & props"),
    ("crowd_volume", "ARENA CROWD VOLUME", "Living arena crowd bed, pops, near-fall oohs & boos"),
    ("open_controls", "CONTROLS & KEY REMAP", "View rules & interactively rebind Keyboard / Gamepad controls"),
    ("display_mode", "DISPLAY MODE (ALT+ENTER)", "Windowed (Resizable), Borderless Fullscreen, or Exclusive Fullscreen"),
    ("integer_scale", "INTEGER PIXEL SCALING", "Crisp whole-number pixel scaling with black matte borders"),
    ("grapple_loadout_mode", "GRAPPLE LOADOUTS", "CLASSIC 4-Tier universal vs SIGNATURE per-legend grapple kits"),
    ("instant_replay", "INSTANT REPLAY", "Slow-motion highlight replay on finishers & table crashes"),
    ("reset_defaults", "RESET DEFAULT SETTINGS", "Restore recommended arcade presentation & audio settings"),
    ("back", "SAVE & RETURN", "Save preferences and return to the previous screen"),
)


class OptionsScreen:
    """Discoverable, persistent Options flow usable from Home AND live inside Pause Menu."""

    def __init__(self, store: SettingsStore, from_pause: bool = False, presenter=None) -> None:
        self.store = store
        self.from_pause = from_pause
        self.presenter = presenter
        self.cursor: int = 0
        self.axis_cooldown: float = 0.0
        self.status_msg: str = ""
        self.status_timer: float = 0.0

        self.title_font = pygame.font.SysFont("segoeui", 24, bold=True)
        self.row_font = pygame.font.SysFont("segoeui", 14, bold=True)
        self.val_font = pygame.font.SysFont("segoeui", 14, bold=True)
        self.desc_font = pygame.font.SysFont("segoeui", 12, bold=True)
        self.small_font = pygame.font.SysFont("segoeui", 12, bold=True)

    def _value_text(self, key: str) -> str:
        s = self.store.settings
        if key == "entrances_mode":
            return s.entrances_mode
        if key == "camera_mode":
            return "ARCADE ZOOM" if s.camera_mode == "ARCADE" else "WIDE CLASSIC"
        if key == "hud_mode":
            return "CLASSIC RUMBLE" if s.hud_mode == "CLASSIC" else "ALL FIGHTERS"
        if key == "show_hints":
            return "ON" if s.show_hints else "OFF"
        if key == "effects_enabled":
            return "ON" if s.effects_enabled else "OFF"
        if key == "reduced_motion":
            return "ON" if s.reduced_motion else "OFF"
        if key == "ai_difficulty":
            return s.ai_difficulty
        if key == "master_volume":
            return f"{int(round(s.master_volume * 100))}%"
        if key == "bgm_enabled":
            return "ON" if s.bgm_enabled else "OFF"
        if key == "muted":
            return "MUTED" if s.muted else "UNMUTED"
        if key == "sfx_volume":
            return f"{int(round(s.sfx_volume * 100))}%"
        if key == "crowd_volume":
            return f"{int(round(s.crowd_volume * 100))}%"
        if key == "display_mode":
            return s.display_mode
        if key == "integer_scale":
            return "ON (CRISP)" if s.integer_scale else "OFF (FIT)"
        if key == "grapple_loadout_mode":
            return "CLASSIC 4-TIER" if s.grapple_loadout_mode == "CLASSIC" else "LEGEND SIGNATURES"
        if key == "instant_replay":
            return "ON (SLOW-MO)" if s.instant_replay else "OFF"
        return ""

    def adjust_current(self, delta: int, sim=None, sfx=None) -> str:
        """Adjust setting by delta (-1/+1) or execute button row. Returns 'changed'/'controls'/'back'/''."""
        key = OPTIONS_ROWS[self.cursor][0]
        s = self.store.settings
        changed = False

        if key == "entrances_mode":
            i = ENTRANCE_MODES.index(s.entrances_mode) if s.entrances_mode in ENTRANCE_MODES else 0
            s.entrances_mode = ENTRANCE_MODES[(i + delta) % len(ENTRANCE_MODES)]
            changed = True
        elif key == "camera_mode":
            i = CAMERA_MODES.index(s.camera_mode) if s.camera_mode in CAMERA_MODES else 0
            s.camera_mode = CAMERA_MODES[(i + delta) % len(CAMERA_MODES)]
            changed = True
        elif key == "hud_mode":
            i = HUD_MODES.index(s.hud_mode) if s.hud_mode in HUD_MODES else 0
            s.hud_mode = HUD_MODES[(i + delta) % len(HUD_MODES)]
            changed = True
        elif key == "show_hints":
            s.show_hints = not s.show_hints
            changed = True
        elif key == "effects_enabled":
            s.effects_enabled = not s.effects_enabled
            changed = True
        elif key == "reduced_motion":
            s.reduced_motion = not s.reduced_motion
            changed = True
        elif key == "ai_difficulty":
            i = AI_DIFF_OPTIONS.index(s.ai_difficulty) if s.ai_difficulty in AI_DIFF_OPTIONS else 1
            s.ai_difficulty = AI_DIFF_OPTIONS[(i + delta) % len(AI_DIFF_OPTIONS)]
            changed = True
        elif key == "master_volume":
            s.muted = False
            s.master_volume = max(0.0, min(1.0, round(s.master_volume + delta * 0.10, 2)))
            changed = True
        elif key == "bgm_enabled":
            s.bgm_enabled = not s.bgm_enabled
            changed = True
        elif key == "muted":
            s.muted = not s.muted
            changed = True
        elif key == "sfx_volume":
            s.sfx_volume = max(0.0, min(1.0, round(s.sfx_volume + delta * 0.10, 2)))
            changed = True
        elif key == "crowd_volume":
            s.crowd_volume = max(0.0, min(1.0, round(s.crowd_volume + delta * 0.10, 2)))
            changed = True
        elif key == "display_mode":
            i = DISPLAY_MODES.index(s.display_mode) if s.display_mode in DISPLAY_MODES else 0
            s.display_mode = DISPLAY_MODES[(i + delta) % len(DISPLAY_MODES)]
            changed = True
        elif key == "integer_scale":
            s.integer_scale = not s.integer_scale
            changed = True
        elif key == "grapple_loadout_mode":
            i = GRAPPLE_LOADOUT_MODES.index(s.grapple_loadout_mode) if s.grapple_loadout_mode in GRAPPLE_LOADOUT_MODES else 0
            s.grapple_loadout_mode = GRAPPLE_LOADOUT_MODES[(i + delta) % len(GRAPPLE_LOADOUT_MODES)]
            changed = True
        elif key == "instant_replay":
            s.instant_replay = not s.instant_replay
            changed = True
        elif key == "open_controls" and delta == 0:
            return "controls"
        elif key == "reset_defaults" and delta == 0:
            s.reset_defaults()
            self.status_msg = "RESTORED DEFAULT SETTINGS"
            self.status_timer = 1.8
            changed = True
        elif key == "back" and delta == 0:
            self.store.save()
            return "back"

        if changed:
            self.store.apply_to_runtime(sim=sim, sfx=sfx, presenter=self.presenter)
            ok = self.store.save()
            if not ok and self.store.last_error:
                self.status_msg = self.store.last_error
                self.status_timer = 3.0
            return "changed"
        return ""

    def handle_key(self, key: int, sim=None, sfx=None) -> str:
        if key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            self.store.save()
            return "back"
        if key in (pygame.K_UP, pygame.K_w):
            self.cursor = (self.cursor - 1) % len(OPTIONS_ROWS)
            return "move"
        if key in (pygame.K_DOWN, pygame.K_s):
            self.cursor = (self.cursor + 1) % len(OPTIONS_ROWS)
            return "move"
        if key in (pygame.K_LEFT, pygame.K_a):
            return self.adjust_current(-1, sim=sim, sfx=sfx)
        if key in (pygame.K_RIGHT, pygame.K_d):
            return self.adjust_current(+1, sim=sim, sfx=sfx)
        if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
            row_key = OPTIONS_ROWS[self.cursor][0]
            if row_key in ("open_controls", "reset_defaults", "back"):
                return self.adjust_current(0, sim=sim, sfx=sfx)
            return self.adjust_current(+1, sim=sim, sfx=sfx)
        return ""

    def handle_pad_button(self, act_pad: str, sim=None, sfx=None) -> str:
        if act_pad in ("B", "BACK"):
            self.store.save()
            return "back"
        if act_pad in ("A", "START"):
            row_key = OPTIONS_ROWS[self.cursor][0]
            if row_key in ("open_controls", "reset_defaults", "back"):
                return self.adjust_current(0, sim=sim, sfx=sfx)
            return self.adjust_current(+1, sim=sim, sfx=sfx)
        return ""

    def update(self, dt: float, pad1, sim=None, sfx=None) -> None:
        if self.status_timer > 0.0:
            self.status_timer = max(0.0, self.status_timer - dt)
        if self.axis_cooldown > 0.0:
            self.axis_cooldown = max(0.0, self.axis_cooldown - dt)
        if pad1 is not None and self.axis_cooldown <= 0.0:
            dx, dy = read_menu_pad_dir(pad1)
            if abs(dy) >= abs(dx) and dy != 0:
                self.cursor = (self.cursor + dy) % len(OPTIONS_ROWS)
                if sfx is not None:
                    sfx.play("ui_move")
                self.axis_cooldown = 0.18
            elif dx != 0:
                res = self.adjust_current(dx, sim=sim, sfx=sfx)
                if res == "changed" and sfx is not None:
                    sfx.play("ui_move")
                self.axis_cooldown = 0.20

    def draw(self, surf: pygame.Surface, as_overlay: bool = False) -> None:
        if as_overlay:
            dim = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
            dim.fill((6, 9, 16, 198))
            surf.blit(dim, (0, 0))
            panel = pygame.Rect(140, 34, WINDOW_W - 280, WINDOW_H - 68)
        else:
            surf.fill((10, 13, 22))
            panel = pygame.Rect(120, 26, WINDOW_W - 240, WINDOW_H - 52)

        pygame.draw.rect(surf, (16, 20, 32), panel, border_radius=12)
        pygame.draw.rect(surf, (248, 214, 58), panel, 2, border_radius=12)

        hdr_title = "LIVE MATCH SETTINGS" if self.from_pause else "OPTIONS & PRESENTATION SETTINGS"
        ht = self.title_font.render(hdr_title, True, (255, 236, 128))
        surf.blit(ht, (panel.x + 24, panel.y + 14))
        sub = self.desc_font.render("Changes apply immediately and auto-save to game_settings.json", True, (166, 184, 210))
        surf.blit(sub, (panel.x + 24, panel.y + 44))
        pygame.draw.line(surf, (58, 72, 102), (panel.x + 20, panel.y + 66), (panel.right - 20, panel.y + 66), 1)

        row_h = 27
        y0 = panel.y + 70
        for idx, (rkey, label, desc) in enumerate(OPTIONS_ROWS):
            is_sel = (idx == self.cursor)
            rr = pygame.Rect(panel.x + 20, y0 + idx * row_h, panel.w - 40, row_h - 3)
            is_action = rkey in ("open_controls", "reset_defaults", "back")
            bg = (42, 50, 76) if is_sel else ((22, 30, 46) if is_action else (20, 24, 36))
            bd = (255, 222, 68) if is_sel else (46, 56, 78)
            pygame.draw.rect(surf, bg, rr, border_radius=5)
            pygame.draw.rect(surf, bd, rr, 2 if is_sel else 1, border_radius=5)

            prefix = "> " if is_sel else "  "
            lcol = (255, 240, 128) if is_sel else ((146, 214, 252) if is_action else (228, 236, 246))
            surf.blit(_render_fit(self.row_font, prefix + label, lcol, 300), (rr.x + 10, rr.y + 4))

            val_s = self._value_text(rkey)
            if val_s:
                v_disp = f"< {val_s} >" if is_sel else val_s
                v_col = (255, 255, 255) if is_sel else (196, 218, 242)
                vt = _render_fit(self.val_font, v_disp, v_col, 210)
                surf.blit(vt, (rr.x + 318, rr.y + 4))

            dt = _render_fit(self.desc_font, desc, (186, 198, 218) if is_sel else (130, 144, 166), rr.right - (rr.x + 538) - 10)
            surf.blit(dt, (rr.x + 538, rr.y + 5))

        # Status / error banner at bottom of panel
        msg = self.status_msg if self.status_timer > 0.0 else self.store.last_error
        if msg:
            is_err = ("error" in msg.lower()) or ("could not" in msg.lower()) or ("invalid" in msg.lower())
            mt = _render_fit(self.small_font, msg, (255, 132, 118) if is_err else (118, 238, 162), panel.w - 48)
            surf.blit(mt, (panel.centerx - mt.get_width() // 2, panel.bottom - 48))

        foot = "UP/DOWN: Select   |   LEFT/RIGHT or A/ENTER: Change   |   B / ESC: Save & Back"
        ft = self.small_font.render(foot, True, (166, 182, 206))
        surf.blit(ft, (panel.centerx - ft.get_width() // 2, panel.bottom - 26))


# =============================================================================
#  4. CONTROLS & MATCH RULES GUIDE (LIVE BINDINGS)
# =============================================================================

REMAP_COLS: tuple[str, ...] = ("P1", "P2", "GAMEPAD")
REMAP_ROWS: tuple[tuple[str, str], ...] = (
    ("A", "Punch / Combo / Pick Up"),
    ("B", "Kick / Stomp / Dropkick"),
    ("X", "Grapple / Pin / Chair / Rope"),
    ("Y", "Run / Climb / Elbow Drop"),
    ("GUARD", "Guard / Parry / Clinch Knee"),
    ("RING", "Apron / Ring In-Out / Tag"),
    ("FIN", "Signature Finisher (100%)"),
    ("TARGET", "Switch Target Lock"),
    ("TAUNT", "Taunt / Crowd Pop"),
    ("DEADZONE", "Analog Stick Deadzone"),
    ("RESET", "Reset Default Controls"),
)


class ControlsScreen:
    """Interactive controller + keyboard remapper & match rules guide accessible from Home, Options & Pause."""

    def __init__(self, bindings) -> None:
        self.bindings = bindings
        self.cursor: int = 0
        self.col_idx: int = 0  # 0=P1, 1=P2, 2=GAMEPAD
        self.capturing: bool = False
        self.status_msg: str = ""
        self.status_timer: float = 0.0
        self.axis_cooldown: float = 0.0
        self.title_font = pygame.font.SysFont("segoeui", 24, bold=True)
        self.sec_font = pygame.font.SysFont("segoeui", 15, bold=True)
        self.row_font = pygame.font.SysFont("segoeui", 13, bold=True)
        self.small_font = pygame.font.SysFont("segoeui", 12, bold=True)

    @property
    def active_col(self) -> str:
        return REMAP_COLS[self.col_idx]

    def _set_status(self, msg: str, dur: float = 2.0) -> None:
        self.status_msg = msg
        self.status_timer = dur

    def _save_bindings(self, ok_msg: str) -> None:
        if hasattr(self.bindings, "save"):
            ok = self.bindings.save()
            if not ok and getattr(self.bindings, "last_error", ""):
                self._set_status(self.bindings.last_error, 3.0)
                return
        self._set_status(ok_msg, 2.0)

    def handle_key(self, key: int) -> str:
        if self.capturing:
            if key == pygame.K_ESCAPE:
                self.capturing = False
                self._set_status("REBIND CANCELLED", 1.4)
                return "move"
            if self.active_col in ("P1", "P2"):
                act_id = REMAP_ROWS[self.cursor][0]
                if hasattr(self.bindings, "rebind_key") and self.bindings.rebind_key(self.active_col, act_id, key):
                    self.capturing = False
                    self._save_bindings(f"BOUND {self.active_col} {act_id} -> {_key_label(key)}")
                    return "changed"
                self._set_status("KEY RESERVED — CHOOSE ANOTHER KEY (ESC CANCEL)", 1.8)
                return "move"
            self._set_status("PRESS A GAMEPAD BUTTON (OR ESC TO CANCEL)", 1.6)
            return "move"

        if key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            return "back"
        if key in (pygame.K_UP, pygame.K_w):
            self.cursor = (self.cursor - 1) % len(REMAP_ROWS)
            return "move"
        if key in (pygame.K_DOWN, pygame.K_s):
            self.cursor = (self.cursor + 1) % len(REMAP_ROWS)
            return "move"
        if key in (pygame.K_LEFT, pygame.K_a):
            row_id = REMAP_ROWS[self.cursor][0]
            if row_id == "DEADZONE" and hasattr(self.bindings, "set_deadzone"):
                dz = self.bindings.set_deadzone(self.bindings.deadzone - 0.02)
                self._save_bindings(f"ANALOG DEADZONE: {int(round(dz * 100))}%")
                return "changed"
            self.col_idx = (self.col_idx - 1) % len(REMAP_COLS)
            return "move"
        if key in (pygame.K_RIGHT, pygame.K_d):
            row_id = REMAP_ROWS[self.cursor][0]
            if row_id == "DEADZONE" and hasattr(self.bindings, "set_deadzone"):
                dz = self.bindings.set_deadzone(self.bindings.deadzone + 0.02)
                self._save_bindings(f"ANALOG DEADZONE: {int(round(dz * 100))}%")
                return "changed"
            self.col_idx = (self.col_idx + 1) % len(REMAP_COLS)
            return "move"
        if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
            row_id = REMAP_ROWS[self.cursor][0]
            if row_id == "RESET":
                if hasattr(self.bindings, "reset_defaults"):
                    self.bindings.reset_defaults()
                    self._save_bindings("RESTORED DEFAULT CONTROLS!")
                return "changed"
            if row_id == "DEADZONE":
                if hasattr(self.bindings, "set_deadzone"):
                    nxt = 0.12 if self.bindings.deadzone >= 0.40 else (self.bindings.deadzone + 0.04)
                    dz = self.bindings.set_deadzone(nxt)
                    self._save_bindings(f"ANALOG DEADZONE: {int(round(dz * 100))}%")
                return "changed"
            if self.active_col == "GAMEPAD" and row_id == "GUARD":
                self._set_status("GAMEPAD GUARD USES LT / RT TRIGGERS", 1.8)
                return "move"
            self.capturing = True
            self._set_status(f"PRESS NEW {'BUTTON' if self.active_col == 'GAMEPAD' else 'KEY'} FOR {self.active_col} {row_id} (ESC CANCEL)", 4.0)
            return "move"
        return ""

    def handle_raw_pad_button(self, raw_button: int) -> str:
        """Capture a raw gamepad button index during interactive remapping."""
        if not self.capturing:
            return ""
        if self.active_col != "GAMEPAD":
            self.capturing = False
            self._set_status("SWITCH TO GAMEPAD COLUMN TO REBIND PAD BUTTONS", 1.8)
            return "move"
        row_id = REMAP_ROWS[self.cursor][0]
        if hasattr(self.bindings, "rebind_gamepad") and self.bindings.rebind_gamepad(row_id, int(raw_button)):
            self.capturing = False
            self._save_bindings(f"BOUND GAMEPAD {row_id} -> BTN {int(raw_button)}")
            return "changed"
        self.capturing = False
        return "move"

    def handle_pad_button(self, act_pad: str, raw_button: int | None = None) -> str:
        if self.capturing:
            if raw_button is not None:
                return self.handle_raw_pad_button(raw_button)
            self.capturing = False
            return "move"
        if act_pad in ("B", "BACK"):
            return "back"
        if act_pad in ("A", "START"):
            return self.handle_key(pygame.K_RETURN)
        if act_pad == "X":
            self.col_idx = (self.col_idx + 1) % len(REMAP_COLS)
            return "move"
        return ""

    def update(self, dt: float, pad1=None, sfx=None) -> None:
        if self.status_timer > 0.0:
            self.status_timer = max(0.0, self.status_timer - dt)
        if self.axis_cooldown > 0.0:
            self.axis_cooldown = max(0.0, self.axis_cooldown - dt)
        if self.capturing or pad1 is None or self.axis_cooldown > 0.0:
            return
        dx, dy = read_menu_pad_dir(pad1)
        if abs(dy) >= abs(dx) and dy != 0:
            self.cursor = (self.cursor + dy) % len(REMAP_ROWS)
            if sfx is not None:
                sfx.play("ui_move")
            self.axis_cooldown = 0.18
        elif dx != 0:
            res = self.handle_key(pygame.K_RIGHT if dx > 0 else pygame.K_LEFT)
            if res and sfx is not None:
                sfx.play("ui_move")
            self.axis_cooldown = 0.20

    def draw(self, surf: pygame.Surface, as_overlay: bool = False) -> None:
        if as_overlay:
            dim = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
            dim.fill((6, 9, 16, 202))
            surf.blit(dim, (0, 0))
            panel = pygame.Rect(64, 24, WINDOW_W - 128, WINDOW_H - 48)
        else:
            surf.fill((10, 13, 22))
            panel = pygame.Rect(52, 20, WINDOW_W - 104, WINDOW_H - 40)

        pygame.draw.rect(surf, (16, 20, 32), panel, border_radius=12)
        pygame.draw.rect(surf, (112, 184, 248), panel, 2, border_radius=12)

        ht = self.title_font.render("CONTROLS, LIVE REMAP & MATCH RULES", True, (255, 236, 128))
        surf.blit(ht, (panel.x + 24, panel.y + 12))
        sub = self.small_font.render(
            "LEFT/RIGHT: Switch Column (P1 / P2 / GAMEPAD)  •  ENTER / A: Rebind Action  •  Auto-saves to controls.json",
            True, (168, 188, 214),
        )
        surf.blit(sub, (panel.x + 24, panel.y + 42))
        pygame.draw.line(surf, (58, 72, 102), (panel.x + 20, panel.y + 62), (panel.right - 20, panel.y + 62), 1)

        p1k = self.bindings.p1_keys
        p2k = self.bindings.p2_keys
        gpad = self.bindings.gamepad

        def fmt_keys(kmap: dict, act: str) -> str:
            ks = kmap.get(act, [])
            return " / ".join(_key_label(k) for k in ks[:2]) if ks else "-"

        col1 = pygame.Rect(panel.x + 20, panel.y + 72, int((panel.w - 56) * 0.54), 392)
        col2 = pygame.Rect(col1.right + 16, panel.y + 72, panel.right - 20 - (col1.right + 16), 392)
        for box, hdr, bcol in (
            (col1, "INTERACTIVE REMAP TABLE (WASD / ARROWS / STICK MOVE)", (248, 214, 58)),
            (col2, "MATCH MODES & 4-TIER / REAR GRAPPLE RULES", (112, 232, 174)),
        ):
            pygame.draw.rect(surf, (22, 26, 40), box, border_radius=8)
            pygame.draw.rect(surf, (56, 68, 96), box, 1, border_radius=8)
            surf.blit(_render_fit(self.sec_font, hdr, bcol, box.w - 24), (box.x + 12, box.y + 8))

        # Column headers inside remap table
        c_p1_x = col1.x + 230
        c_p2_x = col1.x + 362
        c_gp_x = col1.x + 482
        for ci, (cx, cname) in enumerate(((c_p1_x, "P1 KEYS"), (c_p2_x, "P2 KEYS"), (c_gp_x, "GAMEPAD"))):
            is_c = (ci == self.col_idx)
            pill = pygame.Rect(cx - 6, col1.y + 32, 114 if ci < 2 else (col1.right - cx - 6), 20)
            pygame.draw.rect(surf, (54, 46, 22) if is_c else (18, 22, 34), pill, border_radius=4)
            pygame.draw.rect(surf, (255, 222, 68) if is_c else (48, 58, 82), pill, 1, border_radius=4)
            ct = self.small_font.render(cname, True, (255, 238, 132) if is_c else (158, 174, 198))
            surf.blit(ct, (pill.centerx - ct.get_width() // 2, pill.y + 2))

        ry = col1.y + 58
        for ridx, (act_id, desc_s) in enumerate(REMAP_ROWS):
            sel = (ridx == self.cursor)
            rr = pygame.Rect(col1.x + 8, ry, col1.w - 16, 28)
            bg = (58, 34, 34) if (sel and self.capturing) else ((36, 48, 74) if sel else (20, 24, 36))
            bd = (255, 118, 88) if (sel and self.capturing) else ((255, 222, 68) if sel else (40, 50, 72))
            pygame.draw.rect(surf, bg, rr, border_radius=5)
            pygame.draw.rect(surf, bd, rr, 2 if sel else 1, border_radius=5)

            lbl_s = f"> {act_id}: {desc_s}" if sel else f"  {act_id}: {desc_s}"
            if act_id in ("DEADZONE", "RESET"):
                lbl_s = f"> {desc_s}" if sel else f"  {desc_s}"
            surf.blit(_render_fit(self.row_font, lbl_s, (255, 242, 138) if sel else (232, 238, 248), 214), (rr.x + 6, rr.y + 5))

            if act_id == "DEADZONE":
                dz_s = f"<  {int(round(self.bindings.deadzone * 100))}%  >" if sel else f"{int(round(self.bindings.deadzone * 100))}%"
                surf.blit(self.row_font.render(dz_s, True, (118, 242, 178)), (c_p1_x, rr.y + 5))
            elif act_id == "RESET":
                rs = "PRESS ENTER / A TO RESTORE DEFAULTS" if sel else "Restore controls.json defaults"
                surf.blit(_render_fit(self.small_font, rs, (255, 196, 128) if sel else (146, 162, 186), col1.right - c_p1_x - 12), (c_p1_x, rr.y + 6))
            else:
                p1_s = "[PRESS KEY]" if (sel and self.capturing and self.active_col == "P1") else fmt_keys(p1k, act_id)
                p2_s = "[PRESS KEY]" if (sel and self.capturing and self.active_col == "P2") else fmt_keys(p2k, act_id)
                gp_s = (
                    "LT / RT" if act_id == "GUARD" else (
                        "[PRESS BTN]" if (sel and self.capturing and self.active_col == "GAMEPAD") else f"BTN {gpad.get(act_id, '-')}"
                    )
                )
                for ci, (cx, txt_s) in enumerate(((c_p1_x, p1_s), (c_p2_x, p2_s), (c_gp_x, gp_s))):
                    hi = sel and (ci == self.col_idx)
                    tc = (255, 132, 112) if (hi and self.capturing) else ((255, 244, 152) if hi else (178, 212, 244))
                    surf.blit(_render_fit(self.small_font, txt_s, tc, 112), (cx, rr.y + 6))
            ry += 30

        rules_rows = [
            ("4-TIER FRONT GRAPPLE", "Defender DMG unlocks tiers: LOW(0-32%), MED(33-65%), HIGH(66-84%), CRIT(85%+): Razor's Edge, Spear, F5!"),
            ("REAR WAISTLOCK GRAPPLE", "Grab opponent from behind for Rear Moves: A: Suplex/Back Drop  B: Atomic Drop  X: Heel/Sig  Y: Whip!"),
            ("LEGEND TRAITS & WEIGHT", "Hogan/Warrior/Cena Hulk Up! Cruisers strain lifting fresh Super-Heavies when fatigued. Enable Signature Loadouts in Options!"),
            ("PINFALL & SUBMISSION", "Downed foe + X to Pin. Hit green zone on A/B/X/Y to kick out! Foot near ropes = Rope Break."),
            ("TAG / CAGE / LADDER", "Tag: Top Corner + LB/E (Hot Tag >=70%). Cage: Pin/Sub only + Y Climb Dive. Ladder: X Pick Up, Y Setup/Climb."),
            (f"ROYAL RUMBLE ({len(ROSTER)} LEGENDS)", "Max 6 in ring. X near ropes = Over-the-Top struggle, or blast weakened foes over with running/finisher hits."),
        ]
        ry2 = col2.y + 38
        for hdr_s, body_s in rules_rows:
            surf.blit(self.row_font.render(hdr_s, True, (255, 228, 102)), (col2.x + 12, ry2))
            surf.blit(_render_fit(self.small_font, body_s, (206, 218, 234), col2.w - 24), (col2.x + 12, ry2 + 18))
            ry2 += 56

        # Bottom quick-shortcuts + live status bar
        sh_r = pygame.Rect(panel.x + 20, col1.bottom + 12, panel.w - 40, 126)
        pygame.draw.rect(surf, (20, 24, 36), sh_r, border_radius=8)
        pygame.draw.rect(surf, (56, 68, 96), sh_r, 1, border_radius=8)
        surf.blit(self.sec_font.render("QUICK SHORTCUTS (ALSO IN OPTIONS / PAUSE)", True, (248, 214, 58)), (sh_r.x + 14, sh_r.y + 8))
        shortcuts = [
            "START / P / ESC: Pause    •    ALT+ENTER: Windowed / Borderless Fullscreen    •    F5: CPU Diff    •    F6: Reduced Motion    •    F7: FX",
            "F8: Music On/Off    •    F9: Mute    •    - / =: Volume    •    F10: Camera (Arcade/Wide)    •    F11: Multi-Man HUD    •    H: Hints",
            "TRAINING RING: F1 Boxes  •  F2 Dummy  •  F3 Reset  •  F4 100% Finisher  •  1/2/3/4: Dummy Tier (0/45/75/90%)  •  5: Pin Kick-Out Drill",
        ]
        for si, line in enumerate(shortcuts):
            surf.blit(_render_fit(self.small_font, line, (198, 214, 234), sh_r.w - 28), (sh_r.x + 14, sh_r.y + 34 + si * 24))

        if self.status_timer > 0.0 and self.status_msg:
            st_c = (255, 138, 118) if ("ERROR" in self.status_msg.upper() or "RESERVED" in self.status_msg.upper()) else (118, 244, 168)
            st_t = _render_fit(self.row_font, self.status_msg, st_c, panel.w - 48)
            surf.blit(st_t, (panel.centerx - st_t.get_width() // 2, panel.bottom - 52))

        foot = self.row_font.render("UP/DOWN: Action  |  LEFT/RIGHT: Column  |  ENTER/A: Rebind  |  B / ESC: Save & Return", True, (255, 236, 120))
        surf.blit(foot, (panel.centerx - foot.get_width() // 2, panel.bottom - 28))


# =============================================================================
#  5. IN-MATCH PAUSE MENU OVERLAY
# =============================================================================

PAUSE_ITEMS: tuple[tuple[str, str], ...] = (
    ("resume", "RESUME MATCH"),
    ("controls", "CONTROLS & REMAP"),
    ("settings", "SETTINGS"),
    ("restart", "RESTART MATCH"),
    ("exit", "EXIT MATCH"),
)


class PauseMenuOverlay:
    """Controller + Keyboard Pause Menu with sub-screens (Controls, Settings) and Safe Confirmations."""

    def __init__(self, settings_store: SettingsStore, bindings, presenter=None) -> None:
        self.store = settings_store
        self.bindings = bindings
        self.active: bool = False
        self.cursor: int = 0
        self.subview: str = "menu"  # "menu", "controls", "settings", "confirm"
        self.reason_banner: str = ""  # e.g., "CONTROLLER DISCONNECTED" or "WINDOW UNFOCUSED"
        self.axis_cooldown: float = 0.0
        self.options_ui = OptionsScreen(settings_store, from_pause=True, presenter=presenter)
        self.controls_ui = ControlsScreen(bindings)
        self.confirm_ui: ConfirmDialog | None = None

        self.title_font = pygame.font.SysFont("segoeui", 26, bold=True)
        self.item_font = pygame.font.SysFont("segoeui", 18, bold=True)
        self.sub_font = pygame.font.SysFont("segoeui", 13, bold=True)
        self.small_font = pygame.font.SysFont("segoeui", 12, bold=True)

    def open(self, reason: str = "") -> None:
        self.active = True
        self.cursor = 0
        self.subview = "menu"
        self.confirm_ui = None
        self.reason_banner = reason
        self.axis_cooldown = 0.16

    def close(self) -> None:
        self.active = False
        self.subview = "menu"
        self.confirm_ui = None
        self.reason_banner = ""

    def _activate_menu_row(self, exit_target_label: str = "Match Setup") -> str:
        act = PAUSE_ITEMS[self.cursor][0]
        if act == "resume":
            self.close()
            return "resume"
        if act == "controls":
            self.subview = "controls"
            return "subview"
        if act == "settings":
            self.options_ui.cursor = 0
            self.subview = "settings"
            return "subview"
        if act == "restart":
            self.confirm_ui = ConfirmDialog(
                title="RESTART ACTIVE MATCH?",
                lines=[
                    "Restart this bout from the opening bell?",
                    "Current unfinished match progress will be reset.",
                ],
                confirm_label="RESTART MATCH",
                cancel_label="KEEP PLAYING",
                action_id="restart",
                danger=True,
                default_confirm=False,
            )
            self.subview = "confirm"
            return "subview"
        if act == "exit":
            self.confirm_ui = ConfirmDialog(
                title="LEAVE ACTIVE MATCH?",
                lines=[
                    f"Return to {exit_target_label}?",
                    "Unfinished match progress will not be recorded.",
                ],
                confirm_label="LEAVE MATCH",
                cancel_label="STAY IN MATCH",
                action_id="exit",
                danger=True,
                default_confirm=False,
            )
            self.subview = "confirm"
            return "subview"
        return ""

    def handle_key(self, key: int, sim=None, sfx=None, exit_target_label: str = "Match Setup") -> str:
        """Returns: 'resume', 'restart', 'exit', 'move', 'subview', 'changed', or ''."""
        if not self.active:
            return ""
        if self.subview == "controls":
            res_c = self.controls_ui.handle_key(key)
            if res_c == "back":
                self.subview = "menu"
                return "subview"
            return res_c
        if self.subview == "settings":
            res = self.options_ui.handle_key(key, sim=sim, sfx=sfx)
            if res == "back":
                self.subview = "menu"
                return "subview"
            if res == "controls":
                self.subview = "controls"
                return "subview"
            return res
        if self.subview == "confirm" and self.confirm_ui is not None:
            res = self.confirm_ui.handle_key(key)
            if res == "confirm":
                aid = self.confirm_ui.action_id
                self.close()
                return aid
            if res == "cancel":
                self.confirm_ui = None
                self.subview = "menu"
                return "subview"
            return res

        # Main Pause menu
        if key in (pygame.K_ESCAPE, pygame.K_p, pygame.K_PAUSE):
            self.close()
            return "resume"
        if key in (pygame.K_UP, pygame.K_w):
            self.cursor = (self.cursor - 1) % len(PAUSE_ITEMS)
            return "move"
        if key in (pygame.K_DOWN, pygame.K_s):
            self.cursor = (self.cursor + 1) % len(PAUSE_ITEMS)
            return "move"
        if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
            return self._activate_menu_row(exit_target_label=exit_target_label)
        return ""

    def handle_pad_button(self, act_pad: str, sim=None, sfx=None, exit_target_label: str = "Match Setup", raw_button: int | None = None) -> str:
        if not self.active:
            return ""
        if self.subview == "controls":
            res_c = self.controls_ui.handle_pad_button(act_pad, raw_button=raw_button)
            if res_c == "back":
                self.subview = "menu"
                return "subview"
            return res_c
        if self.subview == "settings":
            res = self.options_ui.handle_pad_button(act_pad, sim=sim, sfx=sfx)
            if res == "back":
                self.subview = "menu"
                return "subview"
            if res == "controls":
                self.subview = "controls"
                return "subview"
            return res
        if self.subview == "confirm" and self.confirm_ui is not None:
            res = self.confirm_ui.handle_pad_button(act_pad)
            if res == "confirm":
                aid = self.confirm_ui.action_id
                self.close()
                return aid
            if res == "cancel":
                self.confirm_ui = None
                self.subview = "menu"
                return "subview"
            return res

        if act_pad in ("B", "BACK", "START"):
            if act_pad == "START" or act_pad in ("B", "BACK"):
                self.close()
                return "resume"
        if act_pad == "A":
            return self._activate_menu_row(exit_target_label=exit_target_label)
        return ""

    def update(self, dt: float, pad1, pad2=None, sim=None, sfx=None) -> None:
        if not self.active:
            return
        if self.subview == "controls":
            self.controls_ui.update(dt, pad1, sfx=sfx)
            return
        if self.subview == "settings":
            self.options_ui.update(dt, pad1, sim=sim, sfx=sfx)
            return
        if self.subview == "confirm" and self.confirm_ui is not None:
            self.confirm_ui.update(dt, pad1, sfx=sfx)
            return
        if self.subview != "menu":
            return
        if self.axis_cooldown > 0.0:
            self.axis_cooldown = max(0.0, self.axis_cooldown - dt)
        for pad in (pad1, pad2):
            if pad is None or self.axis_cooldown > 0.0:
                continue
            _, dy = read_menu_pad_dir(pad)
            if dy != 0:
                self.cursor = (self.cursor + dy) % len(PAUSE_ITEMS)
                if sfx is not None:
                    sfx.play("ui_move")
                self.axis_cooldown = 0.20
                break

    def draw(self, surf: pygame.Surface, match_label: str = "", arena_label: str = "") -> None:
        if not self.active:
            return
        if self.subview == "controls":
            self.controls_ui.draw(surf, as_overlay=True)
            return
        if self.subview == "settings":
            self.options_ui.draw(surf, as_overlay=True)
            return

        dim = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
        dim.fill((6, 8, 16, 162))
        surf.blit(dim, (0, 0))

        bw, bh = 460, 408
        box = pygame.Rect(WINDOW_W // 2 - bw // 2, WINDOW_H // 2 - bh // 2, bw, bh)
        pygame.draw.rect(surf, (14, 18, 30), box, border_radius=12)
        pygame.draw.rect(surf, (248, 214, 58), box, 3, border_radius=12)

        ht = self.title_font.render("MATCH PAUSED", True, (255, 236, 118))
        surf.blit(ht, (box.centerx - ht.get_width() // 2, box.y + 18))
        sub_s = f"{match_label}  •  {arena_label}" if (match_label and arena_label) else (match_label or "ACTION SUSPENDED")
        st = _render_fit(self.sub_font, sub_s, (172, 194, 224), bw - 40)
        surf.blit(st, (box.centerx - st.get_width() // 2, box.y + 54))

        if self.reason_banner:
            rb = pygame.Rect(box.x + 24, box.y + 78, bw - 48, 24)
            pygame.draw.rect(surf, (68, 28, 24), rb, border_radius=5)
            pygame.draw.rect(surf, (244, 118, 86), rb, 1, border_radius=5)
            rt = _render_fit(self.small_font, self.reason_banner, (255, 224, 162), rb.w - 16)
            surf.blit(rt, (rb.centerx - rt.get_width() // 2, rb.centery - rt.get_height() // 2))

        y0 = box.y + (112 if self.reason_banner else 92)
        for idx, (aid, label) in enumerate(PAUSE_ITEMS):
            sel = (idx == self.cursor)
            ir = pygame.Rect(box.x + 34, y0 + idx * 52, bw - 68, 42)
            is_danger = aid in ("restart", "exit")
            bg = (84, 30, 36) if (sel and is_danger) else ((40, 50, 78) if sel else (22, 26, 38))
            bd = (255, 222, 68) if sel else ((92, 52, 58) if is_danger else (50, 62, 86))
            pygame.draw.rect(surf, bg, ir, border_radius=7)
            pygame.draw.rect(surf, bd, ir, 2 if sel else 1, border_radius=7)
            prefix = ">  " if sel else "   "
            tc = (255, 242, 138) if sel else ((238, 178, 172) if is_danger else (228, 236, 246))
            it = self.item_font.render(prefix + label, True, tc)
            surf.blit(it, (ir.x + 18, ir.centery - it.get_height() // 2))

        foot = self.small_font.render("UP/DOWN: Select   |   A / ENTER: Confirm   |   B / START / P / ESC: Resume", True, (162, 178, 202))
        surf.blit(foot, (box.centerx - foot.get_width() // 2, box.bottom - 26))

        if self.subview == "confirm" and self.confirm_ui is not None:
            self.confirm_ui.draw(surf)
