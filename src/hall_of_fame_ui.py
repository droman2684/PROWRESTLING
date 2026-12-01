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
from ui_kit import (
    THEME,
    display_font,
    draw_backdrop,
    draw_hgrad,
    draw_panel,
    draw_prompt_bar,
    draw_section_label,
    draw_slant,
    draw_vgrad,
    font,
    lerp_col,
    render_fit,
    render_spaced,
)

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

    def _row(self, surf: pygame.Surface, rr: pygame.Rect, edge, hi: bool = False) -> None:
        """Broadcast list row: translucent black slab with a coloured edge marker."""
        tile = pygame.Surface(rr.size, pygame.SRCALPHA)
        if hi:
            draw_vgrad(tile, tile.get_rect(), lerp_col(edge, (0, 0, 0), 0.6), (14, 14, 18), 220, 230)
        else:
            tile.fill((0, 0, 0, 120))
        surf.blit(tile, rr.topleft)
        pygame.draw.rect(surf, edge, (rr.x, rr.y, 4, rr.h))
        if hi:
            pygame.draw.rect(surf, edge, rr, 1)

    def draw(self, surf: pygame.Surface) -> None:
        gold = THEME["gold"]
        t_now = pygame.time.get_ticks() / 1000.0
        draw_backdrop(surf, gold, t_now, False)
        band = pygame.Surface((WINDOW_W, 70), pygame.SRCALPHA)
        band.fill((0, 0, 0, 160))
        surf.blit(band, (0, 0))
        draw_hgrad(surf, pygame.Rect(0, 69, WINDOW_W, 2), gold, (30, 30, 36), 255, 0)
        draw_slant(surf, pygame.Rect(18, 12, 12, 46), gold, 6)
        surf.blit(render_fit(display_font(34), "HALL OF FAME", THEME["text"], 500), (38, 2))
        surf.blit(render_spaced(font(10), "CAREER DOSSIER  \u2022  5-STAR CLASSICS  \u2022  SETTLED RIVALRIES  \u2022  KING OF THE RING ARCHIVES", THEME["dim"], 2), (40, 50))

        # 3-Tab Strip
        tab_y = 84
        tab_w = 396
        gap = 18
        x0 = (WINDOW_W - (tab_w * 3 + gap * 2)) // 2
        for ti, label in enumerate(HOF_TABS):
            tr = pygame.Rect(x0 + ti * (tab_w + gap), tab_y, tab_w, 38)
            sel = (ti == self.tab_idx)
            if sel:
                draw_slant(surf, tr, THEME["select"], 12)
                pygame.draw.polygon(surf, gold, [(tr.x + 8, tr.bottom - 4), (tr.right - 6, tr.bottom - 4), (tr.right - 7, tr.bottom - 1), (tr.x + 7, tr.bottom - 1)])
            else:
                draw_slant(surf, tr, (0, 0, 0), 12, alpha=150)
            lt = font(16).render(label, True, THEME["select_text"] if sel else THEME["dim"])
            surf.blit(lt, lt.get_rect(center=tr.center))

        body = pygame.Rect(28, 134, WINDOW_W - 56, 534)
        draw_panel(surf, body, accent=gold)

        if self.tab_idx == 0:
            self._draw_career_legacy_tab(surf, body)
        elif self.tab_idx == 1:
            self._draw_global_classics_tab(surf, body)
        else:
            self._draw_leaderboard_tab(surf, body)

        draw_prompt_bar(
            surf,
            [("move", "SWITCH ARCHIVE"), ("back", "RETURN")],
            y=WINDOW_H - 34,
            right_text="LEFT / RIGHT / TAB: SWITCH TAB   ESC / BACKSPACE / H / B: RETURN",
        )

    def _draw_career_legacy_tab(self, surf: pygame.Surface, body: pygame.Rect) -> None:
        cs = self.career_state
        if cs is None or not cs.active:
            msg = render_fit(display_font(24), "NO ACTIVE CAREER SAVE YET \u2014 START A CAREER TO BUILD YOUR LEGACY!", THEME["text"], body.w - 60)
            surf.blit(msg, (body.centerx - msg.get_width() // 2, body.centery - 16))
            return

        pe = cs.player_entry
        # Left Summary Card
        left = pygame.Rect(body.x + 18, body.y + 18, 430, body.h - 36)
        tile = pygame.Surface(left.size, pygame.SRCALPHA)
        draw_vgrad(tile, tile.get_rect(), lerp_col(pe["color"], (0, 0, 0), 0.7), (10, 10, 14), 220, 230)
        surf.blit(tile, left.topleft)
        pygame.draw.rect(surf, pe["color"], (left.x, left.y, left.w, 3))

        if cs.is_triple_crown_champion:
            cer_r = pygame.Rect(left.x + 14, left.y + 12, left.w - 28, 30)
            draw_slant(surf, cer_r, THEME["gold"], 10)
            ct = render_fit(font(14), "HALL OF FAME INDUCTEE \u2014 TRIPLE CROWN!", (14, 14, 18), cer_r.w - 30)
            surf.blit(ct, ct.get_rect(center=cer_r.center))
            y_cur = cer_r.bottom + 10
        else:
            y_cur = left.y + 14

        surf.blit(render_fit(display_font(24), f"{pe['name']}".upper(), THEME["text"], left.w - 120), (left.x + 14, y_cur - 4))
        slot_t = font(11).render(f"SLOT {getattr(cs, 'slot_idx', 0) + 1}/3", True, THEME["dim"])
        surf.blit(slot_t, (left.right - 14 - slot_t.get_width(), y_cur + 6))
        y_cur += 30
        surf.blit(render_fit(font(13), f"RECORD {cs.wins}W - {cs.losses}L   \u2022   BEST STREAK {cs.best_streak}", THEME["gold"], left.w - 28), (left.x + 14, y_cur))
        y_cur += 22
        ov = int(getattr(cs, "overness", 20))
        purse = int(getattr(cs, "purse", 0))
        yr = int(getattr(cs, "season_year", 1))
        wk = int(getattr(cs, "season_week", 1))
        mgr = str(getattr(cs, "manager_label", "SOLO"))
        surf.blit(render_fit(font(13), f"SEASON {yr} \u2022 WEEK {wk}/12   \u2022   OVERNESS {ov}/100", (132, 226, 255), left.w - 28), (left.x + 14, y_cur))
        y_cur += 22
        surf.blit(render_fit(font(13), f"PURSE ${purse:,}   \u2022   MANAGER: {mgr}".upper(), THEME["live"], left.w - 28), (left.x + 14, y_cur))
        y_cur += 30

        # 3 Championship Belts
        for bk, lbl in (("WORLD", "WWF WORLD HEAVYWEIGHT"), ("IC", "WWF INTERCONTINENTAL"), ("TAG", "WWF TAG TEAM TITLES")):
            bl = cs.ladders[bk]
            won = bool(bl["champion"])
            br = pygame.Rect(left.x + 14, y_cur, left.w - 28, 56)
            self._row(surf, br, THEME["gold"] if won else (60, 62, 74), hi=won)
            draw_championship_belt(surf, pygame.Rect(br.x + 10, br.y + 7, 102, 42), bk, unlocked=won)
            surf.blit(render_fit(font(13), lbl, THEME["text"] if won else THEME["dim"], br.w - 130), (br.x + 122, br.y + 10))
            st_s = f"CHAMPION ({bl['defenses']} DEFENSES)" if won else f"RUNG {bl['rung'] + 1}/6"
            surf.blit(font(11).render(st_s, True, THEME["gold"] if won else THEME["faint"]), (br.x + 122, br.y + 32))
            y_cur += 62

        # Settled Feuds summary
        settled = list(getattr(cs, "settled_feuds", []))
        y_cur += 8
        draw_section_label(surf, left.x + 14, y_cur, f"SETTLED NEMESIS FEUDS ({len(settled)})", (255, 120, 82))
        y_cur += 22
        if not settled:
            surf.blit(render_fit(font(11, bold=False), "Escalate rival heat to Act 3 (Heat 5+) and win the Blow-Off!", THEME["dim"], left.w - 28), (left.x + 14, y_cur))
        else:
            for fd in settled[-4:]:
                line = f"\u2022 Defeated {fd.get('opp_name', 'RIVAL')} @ {fd.get('arena', 'PPV')} ({fd.get('stars', 0.0):.2f} STARS)"
                surf.blit(render_fit(font(11), line, (242, 222, 188), left.w - 28), (left.x + 14, y_cur))
                y_cur += 19

        # Right Pane: Career Hall of Fame Timeline (Title Wins, Settled Feuds, 4+ star Classics)
        right = pygame.Rect(left.right + 18, body.y + 18, body.right - left.right - 36, body.h - 36)
        draw_section_label(surf, right.x + 4, right.y + 6, f"CAREER HALL OF FAME MOMENTS ({len(cs.hall_of_fame)})", THEME["gold"])

        entries = list(reversed(cs.hall_of_fame[-9:]))
        if not entries:
            surf.blit(render_fit(font(13, bold=False), "Win championships, settle Nemesis feuds, or score 4.00+ star classics to fill your Hall of Fame!", THEME["dim"], right.w - 20), (right.x + 4, right.y + 46))
            return
        ry = right.y + 30
        for ent in entries:
            row_r = pygame.Rect(right.x, ry, right.w, 48)
            kind = str(ent.get("kind", "CLASSIC"))
            bd = THEME["gold"] if kind == "TITLE" else ((248, 112, 82) if kind == "FEUD" else (92, 188, 248))
            self._row(surf, row_r, bd)
            kt = font(10).render(kind, True, bd)
            surf.blit(kt, (row_r.x + 14, row_r.y + 7))
            title_s = str(ent.get('title', '')).replace("★", " STARS")  # saves may hold a star glyph the UI font lacks
            hdr_s = f"{title_s}  vs {ent.get('opp', '')}  @ {ent.get('arena', 'WWF')}"
            surf.blit(render_fit(font(13), hdr_s, THEME["text"], row_r.w - 190), (row_r.x + 72, row_r.y + 5))
            surf.blit(render_fit(font(11, bold=False), str(ent.get("moment", "")), THEME["dim"], row_r.w - 190), (row_r.x + 72, row_r.y + 27))
            st_val = float(ent.get("stars", 0.0))
            if st_val > 0.0:
                draw_star_rating(surf, row_r.right - 116, row_r.y + 14, st_val, star_sz=16, gap=3)
            ry += 52

    def _draw_global_classics_tab(self, surf: pygame.Surface, body: pygame.Rect) -> None:
        rs = self.records_store
        best_ppv = float(getattr(rs, "ppv_best_stars", 0.0)) if rs is not None else 0.0
        hdr = f"ALL-TIME GREATEST MATCHES  \u2022  BEST BOOK-YOUR-OWN-PPV SHOW: {best_ppv:.2f} STARS"
        draw_section_label(surf, body.x + 22, body.y + 18, hdr, THEME["gold"])
        hof = list(getattr(rs, "hall_of_fame", [])) if rs is not None else []
        if not hof:
            surf.blit(render_fit(font(13, bold=False), "Complete matches across Singles, Career, KOTR, or PPV Show to record all-time classics!", THEME["dim"], body.w - 44), (body.x + 22, body.y + 68))
            return
        ry = body.y + 46
        for idx, ent in enumerate(hof[:9]):
            rr = pygame.Rect(body.x + 20, ry, body.w - 40, 48)
            self._row(surf, rr, THEME["gold"] if idx < 3 else (60, 62, 74), hi=(idx == 0))
            rank_t = display_font(26).render(f"#{idx + 1}", True, THEME["gold"] if idx < 3 else THEME["dim"])
            surf.blit(rank_t, (rr.x + 14, rr.centery - rank_t.get_height() // 2))
            lbl = str(ent.get("label", f"{ent.get('winner', '')} ({ent.get('mode', '')})"))
            surf.blit(render_fit(font(15), lbl.upper(), THEME["text"], rr.w - 270), (rr.x + 70, rr.y + 5))
            mom = f"{ent.get('moment', '')}  \u2022  {ent.get('grade', '')}"
            surf.blit(render_fit(font(11, bold=False), mom, THEME["dim"], rr.w - 270), (rr.x + 70, rr.y + 28))
            st_val = float(ent.get("stars", 0.0))
            draw_star_rating(surf, rr.right - 186, rr.y + 15, st_val, star_sz=16, gap=3)
            st_t = font(15).render(f"{st_val:.2f}", True, THEME["gold"])
            surf.blit(st_t, (rr.right - 68, rr.y + 13))
            ry += 52

    def _draw_leaderboard_tab(self, surf: pygame.Surface, body: pygame.Rect) -> None:
        rs = self.records_store
        best_map = dict(getattr(rs, "legend_best_stars", {})) if rs is not None else {}
        crowns = dict(getattr(rs, "kotr_crowns", {})) if rs is not None else {}
        draw_section_label(surf, body.x + 22, body.y + 18, f"{len(ROSTER)}-LEGEND CAREER BEST RATINGS & KING OF THE RING CROWNS", THEME["gold"])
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
            ry = body.y + 44 + row * 53
            rr = pygame.Rect(rx, ry, col_w, 47)
            self._row(surf, rr, ent["color"])
            if ent["id"] in self._mini_heads:
                surf.blit(self._mini_heads[ent["id"]], (rr.x + 10, rr.y + 3))
            surf.blit(render_fit(font(14), f"{idx + 1}. {ent['name']}".upper(), THEME["text"], col_w - 240), (rr.x + 58, rr.y + 6))
            c_cnt = int(crowns.get(ent["id"], 0))
            crown_s = f"KOTR CROWNS: {c_cnt}" if c_cnt > 0 else ent.get("alignment_label", "LEGEND")
            surf.blit(font(10).render(crown_s, True, THEME["gold"] if c_cnt > 0 else THEME["dim"]), (rr.x + 58, rr.y + 27))
            st_val = float(best_map.get(ent["id"], 0.0))
            if st_val > 0.0:
                draw_star_rating(surf, rr.right - 166, rr.y + 14, st_val, star_sz=14, gap=3)
                surf.blit(font(13).render(f"{st_val:.2f}", True, THEME["gold"]), (rr.right - 56, rr.y + 13))
            else:
                surf.blit(font(10).render("UNRATED", True, THEME["faint"]), (rr.right - 74, rr.y + 16))
