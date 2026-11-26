"""Sprint 3: In-Game Hall of Fame, Career Legacy & Global Records Viewer (1280x720).

Provides a controller-first 3-tab broadcast showcase accessible from Home ([H]) and
Career Hub ([H]):
  - Tab 0: CAREER LEGACY & HALL OF FAME (Belts, Overness, Purse, Season, Settled Feuds & Classics)
  - Tab 1: ALL-TIME 5-STAR CLASSICS (Global MatchRecordsStore Hall of Fame + Best PPV Rating)
  - Tab 2: LEGEND LEADERBOARD & KOTR CROWNS (Top Stars by Best Rating + King of the Ring Crowns)
"""

from __future__ import annotations

import pygame

from career_mode import draw_championship_belt
from match_rating import draw_star_rating
from roster import ROSTER, ROSTER_BY_ID

WINDOW_W, WINDOW_H = 1280, 720
HOF_TABS: tuple[str, ...] = (
    "CAREER LEGACY & HOF",
    "ALL-TIME CLASSICS",
    "LEGEND LEADERBOARD",
)


def _render_fit(font: pygame.font.Font, text: str, color: tuple[int, int, int], max_w: int) -> pygame.Surface:
    surf = font.render(text, True, color)
    if surf.get_width() > max_w > 0:
        nh = max(8, int(round(surf.get_height() * (max_w / float(surf.get_width())))))
        surf = pygame.transform.smoothscale(surf, (max_w, nh))
    return surf


class HallOfFameScreen:
    """Interactive 3-tab In-Game Hall of Fame & Career Dossier Viewer."""

    def __init__(self, portraits: dict[str, pygame.Surface], career_state=None, records_store=None) -> None:
        self.portraits = portraits
        self.career_state = career_state
        self.records_store = records_store
        self.tab_idx: int = 0
        self.axis_cooldown: float = 0.0

        self.title_font = pygame.font.SysFont("impact", 32)
        self.hdr_font = pygame.font.SysFont("segoeui", 18, bold=True)
        self.sec_font = pygame.font.SysFont("segoeui", 15, bold=True)
        self.row_font = pygame.font.SysFont("segoeui", 13, bold=True)
        self.small_font = pygame.font.SysFont("segoeui", 11, bold=True)

        self._mini_heads: dict[str, pygame.Surface] = {}
        for wid, raw_p in portraits.items():
            src = raw_p if isinstance(raw_p, pygame.Surface) else raw_p["lift"]["R"][0][0]
            self._mini_heads[wid] = pygame.transform.scale(src, (40, 40))

    def open(self, default_tab: int = 0) -> None:
        self.tab_idx = int(default_tab) % len(HOF_TABS)

    def switch_tab(self, delta: int) -> bool:
        if delta == 0:
            return False
        self.tab_idx = (self.tab_idx + delta) % len(HOF_TABS)
        return True

    def handle_key(self, key: int) -> str:
        if key in (pygame.K_ESCAPE, pygame.K_BACKSPACE, pygame.K_h):
            return "back"
        if key in (pygame.K_LEFT, pygame.K_a):
            self.switch_tab(-1)
            return "move"
        if key in (pygame.K_RIGHT, pygame.K_d, pygame.K_TAB):
            self.switch_tab(+1)
            return "move"
        return ""

    def handle_pad_button(self, act_pad: str) -> str:
        if act_pad in ("B", "BACK"):
            return "back"
        if act_pad in ("RING", "X"):
            self.switch_tab(-1)
            return "move"
        if act_pad in ("FIN", "Y", "A"):
            self.switch_tab(+1)
            return "move"
        return ""

    def update(self, dt: float, pad1=None, sfx=None) -> None:
        if self.axis_cooldown > 0.0:
            self.axis_cooldown = max(0.0, self.axis_cooldown - dt)
        if pad1 is not None and self.axis_cooldown <= 0.0:
            ax = pad1.get_axis(0) if pad1.get_numaxes() >= 1 else 0.0
            hx, _ = pad1.get_hat(0) if pad1.get_numhats() >= 1 else (0, 0)
            dx = hx if hx != 0 else (1 if ax > 0.55 else -1 if ax < -0.55 else 0)
            if dx != 0:
                self.switch_tab(dx)
                if sfx is not None:
                    sfx.play("ui_move")
                self.axis_cooldown = 0.22

    def draw(self, surf: pygame.Surface) -> None:
        surf.fill((10, 12, 20))
        # Top Gold Hall of Fame Header
        pygame.draw.rect(surf, (14, 16, 26), (0, 0, WINDOW_W, 68))
        pygame.draw.line(surf, (248, 212, 52), (0, 68), (WINDOW_W, 68), 3)
        t_fg = self.title_font.render("WWF HALL OF FAME & CHAMPIONSHIP ARCHIVES", True, (255, 236, 118))
        surf.blit(t_fg, (28, 12))
        sub = self.row_font.render("CAREER DOSSIER  •  5-STAR CLASSICS  •  SETTLED RIVALRIES  •  KING OF THE RING ARCHIVES", True, (186, 206, 236))
        surf.blit(sub, (30, 48))

        # 3-Tab Strip
        tab_y = 82
        tab_w = 396
        gap = 18
        x0 = (WINDOW_W - (tab_w * 3 + gap * 2)) // 2
        for ti, label in enumerate(HOF_TABS):
            tr = pygame.Rect(x0 + ti * (tab_w + gap), tab_y, tab_w, 38)
            sel = (ti == self.tab_idx)
            pygame.draw.rect(surf, (52, 44, 20) if sel else (20, 24, 36), tr, border_radius=7)
            pygame.draw.rect(surf, (255, 222, 68) if sel else (58, 70, 96), tr, 2 if sel else 1, border_radius=7)
            lt = self.sec_font.render(label, True, (255, 240, 128) if sel else (178, 192, 214))
            surf.blit(lt, (tr.centerx - lt.get_width() // 2, tr.centery - lt.get_height() // 2))

        body = pygame.Rect(28, 134, WINDOW_W - 56, 540)
        pygame.draw.rect(surf, (16, 20, 32), body, border_radius=10)
        pygame.draw.rect(surf, (66, 82, 116), body, 2, border_radius=10)

        if self.tab_idx == 0:
            self._draw_career_legacy_tab(surf, body)
        elif self.tab_idx == 1:
            self._draw_global_classics_tab(surf, body)
        else:
            self._draw_leaderboard_tab(surf, body)

        foot = self.row_font.render("LEFT / RIGHT / TAB: Switch Archive Tab   |   ESC / BACKSPACE / H / B: Return", True, (176, 192, 214))
        surf.blit(foot, (WINDOW_W // 2 - foot.get_width() // 2, WINDOW_H - 30))

    def _draw_career_legacy_tab(self, surf: pygame.Surface, body: pygame.Rect) -> None:
        cs = self.career_state
        if cs is None or not cs.active:
            msg = self.hdr_font.render("NO ACTIVE CAREER SAVE YET — START CHAMPIONSHIP CAREER TO BUILD YOUR LEGACY!", True, (226, 232, 244))
            surf.blit(msg, (body.centerx - msg.get_width() // 2, body.centery - 16))
            return

        pe = cs.player_entry
        # Left Summary Card
        left = pygame.Rect(body.x + 18, body.y + 18, 430, body.h - 36)
        pygame.draw.rect(surf, (22, 26, 40), left, border_radius=8)
        pygame.draw.rect(surf, pe["color"], left, 2, border_radius=8)

        if cs.is_triple_crown_champion:
            cer_r = pygame.Rect(left.x + 14, left.y + 12, left.w - 28, 30)
            pygame.draw.rect(surf, (248, 212, 48), cer_r, border_radius=5)
            ct = self.sec_font.render("HALL OF FAME INDUCTEE — TRIPLE CROWN!", True, (14, 14, 20))
            surf.blit(ct, (cer_r.centerx - ct.get_width() // 2, cer_r.centery - ct.get_height() // 2))
            y_cur = cer_r.bottom + 10
        else:
            y_cur = left.y + 14

        surf.blit(_render_fit(self.hdr_font, f"{pe['name']}  •  SLOT {getattr(cs, 'slot_idx', 0) + 1}/3", (252, 246, 220), left.w - 28), (left.x + 14, y_cur))
        y_cur += 28
        surf.blit(_render_fit(self.row_font, f"Record: {cs.wins}W - {cs.losses}L  |  Best Streak: {cs.best_streak}", (248, 224, 96), left.w - 28), (left.x + 14, y_cur))
        y_cur += 22
        ov = int(getattr(cs, "overness", 20))
        purse = int(getattr(cs, "purse", 0))
        yr = int(getattr(cs, "season_year", 1))
        wk = int(getattr(cs, "season_week", 1))
        mgr = str(getattr(cs, "manager_label", "SOLO"))
        surf.blit(_render_fit(self.row_font, f"Season {yr} • Week {wk}/12  |  Overness: {ov}/100", (132, 226, 255), left.w - 28), (left.x + 14, y_cur))
        y_cur += 22
        surf.blit(_render_fit(self.row_font, f"Purse: ${purse:,}  |  Manager: {mgr}", (122, 242, 166), left.w - 28), (left.x + 14, y_cur))
        y_cur += 30

        # 3 Championship Belts
        for bk, lbl in (("WORLD", "WWF WORLD HEAVYWEIGHT"), ("IC", "WWF INTERCONTINENTAL"), ("TAG", "WWF TAG TEAM TITLES")):
            bl = cs.ladders[bk]
            won = bool(bl["champion"])
            br = pygame.Rect(left.x + 14, y_cur, left.w - 28, 56)
            pygame.draw.rect(surf, (28, 34, 52) if won else (18, 22, 34), br, border_radius=6)
            pygame.draw.rect(surf, (248, 212, 52) if won else (52, 62, 84), br, 2 if won else 1, border_radius=6)
            draw_championship_belt(surf, pygame.Rect(br.x + 8, br.y + 7, 102, 42), bk, unlocked=won)
            surf.blit(_render_fit(self.row_font, lbl, (252, 244, 206) if won else (178, 188, 208), br.w - 130), (br.x + 120, br.y + 10))
            st_s = f"CHAMPION ({bl['defenses']} DEFENSES)" if won else f"Rung {bl['rung'] + 1}/6"
            surf.blit(self.small_font.render(st_s, True, (248, 222, 82) if won else (142, 156, 182)), (br.x + 120, br.y + 32))
            y_cur += 62

        # Settled Feuds summary
        settled = list(getattr(cs, "settled_feuds", []))
        y_cur += 8
        surf.blit(self.sec_font.render(f"SETTLED NEMESIS FEUDS ({len(settled)})", True, (255, 164, 118)), (left.x + 14, y_cur))
        y_cur += 22
        if not settled:
            surf.blit(self.small_font.render("Escalate rival heat to Act 3 (Heat 5+) and win the Blow-Off!", True, (146, 160, 184)), (left.x + 14, y_cur))
        else:
            for fd in settled[-4:]:
                line = f"• Defeated {fd.get('opp_name', 'RIVAL')} @ {fd.get('arena', 'PPV')} ({fd.get('stars', 0.0):.2f}★)"
                surf.blit(_render_fit(self.small_font, line, (242, 222, 188), left.w - 28), (left.x + 14, y_cur))
                y_cur += 19

        # Right Pane: Career Hall of Fame Timeline (Title Wins, Settled Feuds, 4★+ Classics)
        right = pygame.Rect(left.right + 18, body.y + 18, body.right - left.right - 36, body.h - 36)
        pygame.draw.rect(surf, (20, 24, 38), right, border_radius=8)
        pygame.draw.rect(surf, (66, 82, 116), right, 1, border_radius=8)
        surf.blit(self.hdr_font.render(f"CAREER HALL OF FAME MOMENTS ({len(cs.hall_of_fame)})", True, (255, 226, 88)), (right.x + 16, right.y + 12))

        entries = list(reversed(cs.hall_of_fame[-9:]))
        if not entries:
            surf.blit(self.row_font.render("Win championships, settle Nemesis feuds, or score 4.00★+ classics to fill your Hall of Fame!", True, (164, 178, 202)), (right.x + 16, right.y + 58))
            return
        ry = right.y + 46
        for ent in entries:
            row_r = pygame.Rect(right.x + 14, ry, right.w - 28, 48)
            kind = str(ent.get("kind", "CLASSIC"))
            bd = (248, 214, 58) if kind == "TITLE" else ((248, 112, 82) if kind == "FEUD" else (92, 188, 248))
            pygame.draw.rect(surf, (26, 30, 46), row_r, border_radius=6)
            pygame.draw.rect(surf, bd, row_r, 1, border_radius=6)
            surf.blit(self.small_font.render(kind, True, bd), (row_r.x + 10, row_r.y + 6))
            hdr_s = f"{ent.get('title', '')}  vs {ent.get('opp', '')}  @ {ent.get('arena', 'WWF')}"
            surf.blit(_render_fit(self.row_font, hdr_s, (248, 248, 252), row_r.w - 170), (row_r.x + 68, row_r.y + 5))
            surf.blit(_render_fit(self.small_font, str(ent.get("moment", "")), (186, 204, 228), row_r.w - 170), (row_r.x + 68, row_r.y + 26))
            st_val = float(ent.get("stars", 0.0))
            if st_val > 0.0:
                draw_star_rating(surf, row_r.right - 116, row_r.y + 14, st_val, star_sz=16, gap=3)
            ry += 52

    def _draw_global_classics_tab(self, surf: pygame.Surface, body: pygame.Rect) -> None:
        rs = self.records_store
        best_ppv = float(getattr(rs, "ppv_best_stars", 0.0)) if rs is not None else 0.0
        hdr = f"ALL-TIME GREATEST MATCHES  •  BEST BOOK-YOUR-OWN-PPV SHOW: {best_ppv:.2f}★"
        surf.blit(self.hdr_font.render(hdr, True, (255, 226, 88)), (body.x + 22, body.y + 16))
        hof = list(getattr(rs, "hall_of_fame", [])) if rs is not None else []
        if not hof:
            surf.blit(self.row_font.render("Complete matches across Singles, Career, KOTR, or PPV Show to record all-time classics!", True, (164, 178, 202)), (body.x + 22, body.y + 68))
            return
        ry = body.y + 54
        for idx, ent in enumerate(hof[:9]):
            rr = pygame.Rect(body.x + 20, ry, body.w - 40, 48)
            pygame.draw.rect(surf, (24, 28, 44) if idx == 0 else (20, 24, 36), rr, border_radius=6)
            pygame.draw.rect(surf, (255, 214, 58) if idx == 0 else (58, 72, 102), rr, 2 if idx == 0 else 1, border_radius=6)
            rank_t = self.hdr_font.render(f"#{idx + 1}", True, (255, 224, 82) if idx < 3 else (164, 178, 202))
            surf.blit(rank_t, (rr.x + 14, rr.y + 11))
            lbl = str(ent.get("label", f"{ent.get('winner', '')} ({ent.get('mode', '')})"))
            surf.blit(_render_fit(self.sec_font, lbl, (248, 250, 255), rr.w - 270), (rr.x + 62, rr.y + 5))
            mom = f"{ent.get('moment', '')}  •  {ent.get('grade', '')}"
            surf.blit(_render_fit(self.small_font, mom, (176, 198, 226), rr.w - 270), (rr.x + 62, rr.y + 27))
            st_val = float(ent.get("stars", 0.0))
            draw_star_rating(surf, rr.right - 186, rr.y + 15, st_val, star_sz=16, gap=3)
            st_t = self.sec_font.render(f"{st_val:.2f}★", True, (255, 232, 112))
            surf.blit(st_t, (rr.right - 68, rr.y + 13))
            ry += 52

    def _draw_leaderboard_tab(self, surf: pygame.Surface, body: pygame.Rect) -> None:
        rs = self.records_store
        best_map = dict(getattr(rs, "legend_best_stars", {})) if rs is not None else {}
        crowns = dict(getattr(rs, "kotr_crowns", {})) if rs is not None else {}
        surf.blit(self.hdr_font.render("25-LEGEND CAREER BEST RATINGS & KING OF THE RING CROWNS", True, (255, 226, 88)), (body.x + 22, body.y + 16))
        ranked = sorted(
            ROSTER,
            key=lambda e: (float(best_map.get(e["id"], 0.0)), int(crowns.get(e["id"], 0)), e["name"]),
            reverse=True,
        )
        cols = 2
        col_w = (body.w - 60) // cols
        for idx, ent in enumerate(ranked[:18]):
            col = idx // 9
            row = idx % 9
            rx = body.x + 20 + col * (col_w + 20)
            ry = body.y + 54 + row * 52
            rr = pygame.Rect(rx, ry, col_w, 46)
            pygame.draw.rect(surf, (22, 26, 40), rr, border_radius=6)
            pygame.draw.rect(surf, ent["color"], rr, 1, border_radius=6)
            if ent["id"] in self._mini_heads:
                surf.blit(self._mini_heads[ent["id"]], (rr.x + 6, rr.y + 3))
            surf.blit(_render_fit(self.row_font, f"{idx + 1}. {ent['name']}", (248, 250, 255), col_w - 230), (rr.x + 54, rr.y + 6))
            c_cnt = int(crowns.get(ent["id"], 0))
            crown_s = f"KOTR CROWNS: {c_cnt}" if c_cnt > 0 else ent.get("alignment_label", "LEGEND")
            surf.blit(self.small_font.render(crown_s, True, (255, 214, 68) if c_cnt > 0 else (152, 168, 194)), (rr.x + 54, rr.y + 25))
            st_val = float(best_map.get(ent["id"], 0.0))
            if st_val > 0.0:
                draw_star_rating(surf, rr.right - 166, rr.y + 14, st_val, star_sz=14, gap=3)
                surf.blit(self.row_font.render(f"{st_val:.2f}★", True, (255, 232, 112)), (rr.right - 56, rr.y + 12))
            else:
                surf.blit(self.small_font.render("UNRATED", True, (112, 124, 148)), (rr.right - 74, rr.y + 15))
