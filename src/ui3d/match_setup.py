"""WRC20.2: Exhibition match setup, Title Ladder screens, Pause & Post-Match overlays.

Extracted cleanly from `src/exhibition3d.py` (re-exported by `exhibition3d`).
"""
from __future__ import annotations

import math
import os
from pathlib import Path

MATCH_TYPES = (
    ("REGULAR MATCH", "Pinfall or submission", "regular", "singles"),
    ("TAG TEAM", "2v2 with hot tags & partner saves", "tag", "tag"),
    ("ROYAL RUMBLE", "20-Man • 5 Max • 30s Intervals", "rumble", "rumble"),
    ("STEEL CAGE", "Pin him, or climb out over the top", "cage", "cage"),
    ("LADDER MATCH", "Climb & unhook belt  •  No DQ", "ladder", "ladder"),
    ("NO DQ / EXTREME", "Weapons legal  •  No count-outs", "nodq", "nodq"),
    ("LAST MAN STANDING", "10-count knockout  •  No DQ", "lms", "lms"),
    ("FALLS COUNT ANYWHERE", "Pin or submit anywhere  •  No DQ", "fca", "fca"),
    ("HELL IN A CELL", "Locked steel cell + roof  •  No DQ", "hiac", "hiac"),
    # WRC5.4: the multi-man modes, on the type screen's second page
    ("TRIPLE THREAT", "3 at once  •  first fall wins  •  No DQ", "triple", "triple"),
    ("FATAL 4-WAY", "4 at once  •  first fall wins  •  No DQ", "fatal4", "fatal4"),
    ("ELIMINATION CHAMBER", "6 men, pods open on a timer", "chamber", "chamber"),
    ("SURVIVOR SERIES", "4-on-4 elimination tag", "survivor", "survivor"),
    ("WARGAMES", "3-on-3 cage war • staggered entry", "wargames", "wargames"),
)
TYPE_PAGE = 9           # cards per page: the 9 classic types, then the multi-man page (Tables cut after 2.0)
TYPE_ROWS = ((0, 5), (5, TYPE_PAGE), (TYPE_PAGE, None))   # [start, end) of each grid row
MATCH_TYPE_LABELS = {m[3]: m[0] for m in MATCH_TYPES}
DIFF_COLOR = {
    "EASY": (60, 214, 120),
    "NORMAL": (64, 140, 255),
    "HARD": (226, 36, 52),
}




class MatchSetupMixin:
    """Exhibition Setup (Fighter Select, Match Type, Tag Partners, Ring Select), Ladder & Pause/After UI."""

    def _draw_exhibition_toolbar(self, surf, active_step: int, mouse_pos=(-1, -1)):
        """Desktop-app top navigation bar for Exhibition Setup (clickable steps, difficulty & quick launch)."""
        import difficulty3d as D3
        from ui_mouse import draw_pill_button
        pg, UI = self.pg, self.UI
        y_bar, h_bar = 54, 26
        # Left: Main Menu + 3 clickable setup tabs
        nav_btns = [
            ("< MENU", "ex_back_main", None, 86, (56, 62, 78), False, "Return to Main Menu (ESC)"),
            ("1. WRESTLERS", "ex_nav", "select", 122, (56, 62, 78), active_step == 1, "Pick Player 1 & CPU Opponent"),
            ("2. MATCH TYPE", "ex_nav", "type", 128, (56, 62, 78), active_step == 2, "Choose Singles, Cage, Hell in a Cell, Tag, Ladder..."),
            ("3. ARENA / RING", "ex_nav", "ring", 132, (56, 62, 78), active_step == 3, "Preview & select Promotion Ring"),
        ]
        bx = 28
        for lbl, act, pay, bw, col, is_act, tip in nav_btns:
            br = pg.Rect(bx, y_bar, bw, h_bar)
            draw_pill_button(surf, pg, UI, br, lbl, hovered=br.collidepoint(mouse_pos), active=is_act,
                             accent=UI.CRIMSON if is_act else col, text_size=10, radius=4)
            self.hits.add(br, act, pay, priority=5, tooltip=tip)
            bx += bw + 6
        # Right: Clickable Difficulty selector + Quick Start Match button
        go_r = pg.Rect(1252 - 134, y_bar, 134, h_bar)
        draw_pill_button(surf, pg, UI, go_r, "START MATCH >", hovered=go_r.collidepoint(mouse_pos),
                         active=True, accent=UI.CRIMSON, text_size=11, radius=4)
        self.hits.add(go_r, "ex_quick_start", None, priority=5, tooltip="Launch match immediately with current selections")
        dif_r = pg.Rect(go_r.left - 168, y_bar, 160, h_bar)
        draw_pill_button(surf, pg, UI, dif_r, f"AI: {D3.saved()}  v", hovered=dif_r.collidepoint(mouse_pos),
                         accent=(62, 68, 84), text_size=10, radius=4)
        self.hits.add(dif_r, "ex_cycle_diff", None, priority=5, tooltip="Click or press F5 to cycle AI Difficulty")
        # WRC3: who controls whom (2P versus / co-op) and the Rumble size were only on F8 / F10
        ctl_r = pg.Rect(dif_r.left - 186, y_bar, 178, h_bar)
        draw_pill_button(surf, pg, UI, ctl_r, f"{getattr(self, 'control_label', '1P vs CPU')}  v",
                         hovered=ctl_r.collidepoint(mouse_pos), accent=(62, 68, 84), text_size=10, radius=4)
        self.hits.add(ctl_r, "ex_cycle_ctrl", None, priority=5,
                      tooltip="Click or press F8: 1P vs CPU, 1P vs 2P, 2P co-op tag, CPU vs CPU")
        if active_step == 2:
            rs_r = pg.Rect(ctl_r.left - 134, y_bar, 126, h_bar)
            draw_pill_button(surf, pg, UI, rs_r, f"RUMBLE: {getattr(self, 'rumble_size', 20)}-MAN  v",
                             hovered=rs_r.collidepoint(mouse_pos), accent=(62, 68, 84), text_size=10, radius=4)
            self.hits.add(rs_r, "ex_cycle_rumble", None, priority=5, tooltip="Click or press F10: Royal Rumble size")

    # ---- fighter select (exhibition) --------------------------------------------------------
    def draw_select(self, surf, t, cursor, p1_pick, step, mouse_pos=(-1, -1)):
        from ui_mouse import draw_tooltip
        pg, UI = self.pg, self.UI
        self.hits.clear()
        self.mouse_pos = mouse_pos
        UI.veil(surf, 150)
        UI.header(surf, "EXHIBITION SETUP", "STEP 1 OF 3  \u2022  SELECT WRESTLERS")
        self._draw_exhibition_toolbar(surf, 1, mouse_pos=mouse_pos)
        # Face-off cycler: only the two picks are on screen. Each side steps through the roster in
        # place (< >); no roster strip. step = the side being changed (0 = Player 1, 1 = CPU).
        from ui_mouse import draw_pill_button
        from ratings import get_ratings
        ids = [e["id"] for e in self.legends]
        n = max(1, len(ids))
        p1_id, cpu_id = ids[p1_pick % n], ids[cursor % n]
        for side, lid, idx, cx, label, col in ((0, p1_id, p1_pick % n, 250, "PLAYER 1", UI.BLUE),
                                               (1, cpu_id, cursor % n, 1030, "CPU OPPONENT", UI.RED)):
            active = step == side
            box = pg.Rect(0, 0, 380, 380)
            box.midtop = (cx, 96)
            hov_b = box.collidepoint(mouse_pos)
            UI.panel(surf, box, alpha=158 if active else 112, radius=12,
                     edge=UI.GOLD if active else (UI.WHITE if hov_b else UI.CARD_EDGE), top_rule=col)
            if active:
                pg.draw.rect(surf, UI.GOLD, box.inflate(6, 6), 2, border_radius=15)
            UI.tag(surf, box.left + 14, box.top + 20, label, col, 14)
            rat = get_ratings(lid)
            UI.tag(surf, box.right - 12, box.top + 20, f"OVR {rat.ovr}", UI.GOLD, 14, anchor="midright")
            hero = self._hero(lid, 344)
            if hero is not None:
                if not active:
                    hero = hero.copy()
                    hero.set_alpha(150)
                surf.blit(hero, hero.get_rect(midbottom=(box.centerx, box.bottom - 4)))
            self.hits.add(box, "ex_pick_slot", side, priority=2,
                          tooltip=f"Click to change {label.title()}  (Up / Down switches side)")
            # < NAME > cycler under the model
            cy = box.bottom + 36
            prev_r = pg.Rect(box.left, cy - 24, 48, 48)
            next_r = pg.Rect(box.right - 48, cy - 24, 48, 48)
            acc = (48, 86, 168) if active else (56, 68, 102)
            draw_pill_button(surf, pg, UI, prev_r, "<", hovered=prev_r.collidepoint(mouse_pos), accent=acc, text_size=22, radius=8)
            draw_pill_button(surf, pg, UI, next_r, ">", hovered=next_r.collidepoint(mouse_pos), accent=acc, text_size=22, radius=8)
            self.hits.add(prev_r, "ex_cycle_wrestler", (side, -1), priority=3, tooltip="Previous wrestler (Left)")
            self.hits.add(next_r, "ex_cycle_wrestler", (side, 1), priority=3, tooltip="Next wrestler (Right)")
            nm, nick = self._name(lid)
            px = 30
            while px > 16 and UI.text_w(nm, px, "ExtraBold") > box.w - 120:
                px -= 1
            UI.text(surf, box.centerx, cy - 6, nm, px, UI.GOLD if active else UI.WHITE, "ExtraBold", anchor="center")
            if nick:
                UI.text(surf, box.centerx, cy + 20, nick, 14, UI.INK if active else UI.MUTED, "SemiBold", anchor="center", shadow=False)
            UI.text(surf, box.centerx, cy + 44, f"{idx + 1} / {len(ids)}", 12, UI.MUTED, "ExtraBold", anchor="center", shadow=False)
        # Centre: VS, overall, mirrored ratings for the two picks only
        prompt = "CHOOSE YOUR WRESTLER" if step == 0 else "CHOOSE YOUR OPPONENT"
        UI.text(surf, 640, 104, prompt, 15, UI.INK, "SemiBold", anchor="center", shadow=False)
        UI.text(surf, 640, 168, "VS", 80, UI.GOLD, "ExtraBold", anchor="center")
        self._draw_ratings_mirror(surf, p1_id, cpu_id)
        UI.hint_bar(surf, [("LEFT / RIGHT", "Change Wrestler"), ("UP / DOWN", "Switch Side"), ("R", "Random"),
                           ("ENTER", "Confirm"), ("F5", "Difficulty"), ("ESC", "Back")])
        hz = self.hits.hit(mouse_pos[0], mouse_pos[1])
        if hz and hz.tooltip:
            draw_tooltip(surf, pg, UI, mouse_pos[0], mouse_pos[1], hz.tooltip)

    def _draw_ratings_compare(self, surf, p1_id, cpu_id=None):
        """Compact 7-attribute 0–99 ratings readout between the P1/CPU cards and the roster strip."""
        from ratings import get_ratings
        pg, UI = self.pg, self.UI
        r1 = get_ratings(p1_id)
        r2 = get_ratings(cpu_id) if cpu_id is not None else None
        panel = pg.Rect(418, 340, 444, 102)
        UI.panel(surf, panel, alpha=165, radius=8, edge=UI.CARD_EDGE)
        rows = r1.as_rows()
        rows2 = r2.as_rows() if r2 is not None else None
        col_w = (panel.w - 20) // len(rows)
        for idx, (lbl, v1) in enumerate(rows):
            cx = panel.left + 10 + idx * col_w + col_w // 2
            UI.text(surf, cx, panel.top + 8, lbl, 11, UI.MUTED, "ExtraBold", anchor="midtop", shadow=False)
            c1 = UI.GOLD if v1 >= 92 else (UI.BLUE if v1 >= 84 else UI.WHITE)
            UI.text(surf, cx, panel.top + 24, str(v1), 17, c1, "ExtraBold", anchor="midtop", shadow=False)
            # Mini P1 bar
            bw = col_w - 14
            bx = cx - bw // 2
            pg.draw.rect(surf, (28, 36, 62), (bx, panel.top + 48, bw, 5), border_radius=2)
            pg.draw.rect(surf, UI.BLUE, (bx, panel.top + 48, max(2, int(bw * (v1 / 99.0))), 5), border_radius=2)
            if rows2 is not None:
                v2 = rows2[idx][1]
                c2 = UI.GOLD if v2 >= 92 else (UI.RED if v2 >= 84 else UI.INK)
                pg.draw.rect(surf, (28, 36, 62), (bx, panel.top + 58, bw, 5), border_radius=2)
                pg.draw.rect(surf, UI.RED, (bx, panel.top + 58, max(2, int(bw * (v2 / 99.0))), 5), border_radius=2)
                UI.text(surf, cx, panel.top + 68, str(v2), 16, c2, "ExtraBold", anchor="midtop", shadow=False)
            else:
                UI.text(surf, cx, panel.top + 68, f"OVR {r1.ovr}" if idx == 3 else "", 13, UI.GOLD, "ExtraBold", anchor="midtop", shadow=False)

    def _draw_ratings_mirror(self, surf, p1_id, cpu_id):
        """Face-off ratings: overall on top, then each attribute as mirrored bars (P1 left, CPU right)."""
        from ratings import get_ratings
        pg, UI = self.pg, self.UI
        r1, r2 = get_ratings(p1_id), get_ratings(cpu_id)
        UI.text(surf, 470, 232, str(r1.ovr), 30, UI.BLUE, "ExtraBold", anchor="midleft")
        UI.text(surf, 640, 232, "OVERALL", 12, UI.MUTED, "ExtraBold", anchor="center", shadow=False)
        UI.text(surf, 810, 232, str(r2.ovr), 30, UI.RED, "ExtraBold", anchor="midright")
        panel = pg.Rect(456, 258, 368, 236)
        UI.panel(surf, panel, alpha=170, radius=10, edge=UI.CARD_EDGE)
        rows1, rows2 = r1.as_rows(), r2.as_rows()
        bar_w, mid = 104, panel.centerx
        for i, ((lbl, v1), (_, v2)) in enumerate(zip(rows1, rows2)):
            y = panel.top + 22 + i * 31
            UI.text(surf, mid, y, lbl, 11, UI.MUTED, "ExtraBold", anchor="center", shadow=False)
            for val, sign, col in ((v1, -1, UI.BLUE), (v2, 1, UI.RED)):
                x_in = mid + sign * 26
                track = pg.Rect(0, y - 4, bar_w, 8)
                if sign < 0:
                    track.right = x_in
                else:
                    track.left = x_in
                pg.draw.rect(surf, (28, 36, 62), track, border_radius=3)
                fw = max(2, int(bar_w * val / 99.0))
                fill = pg.Rect(track.right - fw if sign < 0 else track.left, track.top, fw, 8)
                pg.draw.rect(surf, col, fill, border_radius=3)
                better = (val > (v2 if sign < 0 else v1))
                tx = track.left - 8 if sign < 0 else track.right + 8
                UI.text(surf, tx, y, str(val), 14, UI.GOLD if better else UI.WHITE, "ExtraBold",
                        anchor="midright" if sign < 0 else "midleft", shadow=False)
        e1 = next((e for e in self.legends if e["id"] == p1_id), {})
        e2 = next((e for e in self.legends if e["id"] == cpu_id), {})
        f1, f2 = str(e1.get("finisher", "")).upper(), str(e2.get("finisher", "")).upper()
        if f1 or f2:
            UI.text(surf, 640, 512, "FINISHERS", 11, UI.MUTED, "ExtraBold", anchor="center", shadow=False)
            for k, (fn, col) in enumerate(((f1, UI.BLUE), (f2, UI.RED))):
                px = 14
                while px > 9 and UI.text_w(fn, px, "ExtraBold") > 360:
                    px -= 1
                UI.text(surf, 640, 534 + k * 22, fn, px, col, "ExtraBold", anchor="center", shadow=False)

    # ---- challenger select (WWF Title Ladder) -----------------------------------------------
    def draw_ladder_select(self, surf, t, cursor, store, mouse_pos=(-1, -1)):
        import title_ladder3d as TL
        from ui_mouse import draw_pill_button, draw_tooltip
        pg, UI = self.pg, self.UI
        self.hits.clear()
        self.mouse_pos = mouse_pos
        UI.veil(surf, 158)
        UI.header(surf, TL.CHAMPIONSHIP_NAME, "CHOOSE YOUR CHALLENGER  \u2022  BEAT EVERY WRESTLER ON THE ROSTER")
        bk_r = pg.Rect(28, 54, 96, 26)
        draw_pill_button(surf, pg, UI, bk_r, "< MENU", hovered=bk_r.collidepoint(mouse_pos), accent=(56, 68, 102), text_size=10)
        self.hits.add(bk_r, "ex_back_main", None, priority=5, tooltip="Return to Main Menu")
        st_r = pg.Rect(1252 - 168, 54, 168, 26)
        draw_pill_button(surf, pg, UI, st_r, "START LADDER >", hovered=st_r.collidepoint(mouse_pos), accent=(42, 146, 78), text_size=11)
        self.hits.add(st_r, "ladder_start", None, priority=5, tooltip="Begin the Title Ladder with the selected Legend")
        if store.active_run is not None and not store.active_run.reign_ended:
            res_r = pg.Rect(st_r.left - 148, 54, 140, 26)
            draw_pill_button(surf, pg, UI, res_r, "RESUME RUN", hovered=res_r.collidepoint(mouse_pos), accent=(184, 132, 20), text_size=10)
            self.hits.add(res_r, "ladder_resume", None, priority=5, tooltip="Resume your saved Title Ladder run (R)")
        ids = [e["id"] for e in self.legends]
        p1_id = ids[cursor]
        opps = TL.ordered_opponents(p1_id, ids)
        champ_id = opps[-1] if opps else "hogan"

        # Left panel: selected challenger
        for side, lid, x, label, col in (
            (0, p1_id, 228, "CHALLENGER (P1)", UI.BLUE),
            (1, champ_id, 1052, f"WWF CHAMPION (MATCH {len(opps)})", (192, 138, 22)),
        ):
            box = pg.Rect(0, 0, 340, 290)
            box.midtop = (x, 84)
            UI.panel(surf, box, alpha=158, radius=12, edge=UI.GOLD if side == 0 else (188, 144, 40), top_rule=col)
            UI.tag(surf, box.left + 14, box.top + 20, label, col, 13)
            from ratings import get_ratings
            UI.tag(surf, box.right - 12, box.top + 20, f"OVR {get_ratings(lid).ovr}", UI.GOLD, 13, anchor="midright")
            hero = self._hero(lid, 260)
            if hero is not None:
                surf.blit(hero, hero.get_rect(midbottom=(box.centerx, box.bottom - 4)))
            nm, nick = self._name(lid)
            UI.text(surf, box.centerx, box.bottom + 6, nm, 27, UI.WHITE, "ExtraBold", anchor="midtop")
            UI.text(surf, box.centerx, box.bottom + 37, nick, 15, UI.GOLD, "SemiBold", anchor="midtop")

        # Center: Winged Eagle belt + ladder overview
        UI.winged_eagle_belt(surf, (640, 194), 300, t=t, glow=True)
        UI.text(surf, 640, 276, "THE WINGED EAGLE", 24, UI.GOLD, "ExtraBold", anchor="center")
        UI.text(surf, 640, 304, f"{len(opps)} MATCHES, 1-ON-1, TO WIN THE BELT", 15, UI.INK, "SemiBold", anchor="center")
        UI.text(surf, 640, 326, "ROTATING RINGS & STEEL CAGE  •  THE CHAMPION WAITS AT WRESTLEMANIA", 13,
                UI.MUTED, "SemiBold", anchor="center", shadow=False)
        titles = store.champion_titles_for(p1_id)
        if titles > 0:
            best_def = store.best_defenses_for(p1_id)
            UI.tag(surf, 640, 358, f"FORMER WWF CHAMPION ({titles}x  •  BEST {best_def} DEF)",
                   (184, 132, 20), 13, anchor="center")

        self._draw_roster_strip(surf, t, cursor, step=0, store=store)
        hints = [("ENTER", "Start Title Ladder"), ("ARROWS", "Choose Legend")]
        if store.active_run is not None and not store.active_run.reign_ended:
            hints.append(("R", "Resume Saved Run"))
        hints.append(("ESC", "Back"))
        UI.hint_bar(surf, hints)

    # ---- WWF Title Ladder Hub (the climb, LADDER_ROWS rungs at a time) ----------------------
    LADDER_ROWS = 7

    def scroll_ladder(self, d: int) -> None:
        """Up (+) / down (-) the ladder list; it follows the current rung again once a bout is over."""
        self._ladder_scroll = getattr(self, "_ladder_scroll", 0) + int(d)

    def _ladder_window(self, run) -> tuple[int, int]:
        """[first, last) rung index on screen: the next bout second from the bottom, plus the scroll."""
        n = len(run.rungs)
        key = (run.reign_id, run.current_idx)
        if getattr(self, "_ladder_key", None) != key:
            self._ladder_key, self._ladder_scroll = key, 0
        top = max(0, n - self.LADDER_ROWS)
        base = max(0, min(top, run.current_idx - 1))
        lo = max(0, min(top, base + self._ladder_scroll))
        self._ladder_scroll = lo - base
        return lo, min(n, lo + self.LADDER_ROWS)

    def draw_ladder_hub(self, surf, t, run, btn_cursor, mouse_pos=(-1, -1)):
        import title_ladder3d as TL
        from ui_mouse import draw_pill_button
        pg, UI = self.pg, self.UI
        self.hits.clear()
        self.mouse_pos = mouse_pos
        UI.veil(surf, 162)
        UI.header(surf, TL.CHAMPIONSHIP_NAME, TL.CHAMPIONSHIP_SUBTITLE, title_x=134)
        bk_r = pg.Rect(28, 22, 92, 28)
        draw_pill_button(surf, pg, UI, bk_r, "< MENU", hovered=bk_r.collidepoint(mouse_pos), accent=(56, 68, 102), text_size=10)
        self.hits.add(bk_r, "ex_back_main", None, tooltip="Return to Main Menu")

        # Left column: the championship ladder (top = the champion at WrestleMania, bottom = match 1)
        lx, lw = 34, 588
        lo, hi = self._ladder_window(run)
        rungs = list(run.rungs)[lo:hi]
        rh = 68
        gap = 8
        if len(run.rungs) > self.LADDER_ROWS:
            UI.text(surf, lx + lw - 76, 66, f"{lo + 1}-{hi} OF {len(run.rungs)}", 12, UI.MUTED, "ExtraBold",
                    anchor="topright", shadow=False)
            for k, (lbl, d, on) in enumerate((("^", 1, hi < len(run.rungs)), ("v", -1, lo > 0))):
                sr = pg.Rect(lx + lw - 66 + k * 34, 60, 30, 22)
                draw_pill_button(surf, pg, UI, sr, lbl, hovered=on and sr.collidepoint(mouse_pos),
                                 accent=(62, 68, 84) if on else (36, 38, 46), text_size=11, radius=4)
                if on:
                    self.hits.add(sr, "ladder_scroll", d * (self.LADDER_ROWS - 1), priority=3,
                                  tooltip="Scroll the ladder (Up / Down, mouse wheel)")
        y_start = 86
        UI.text(surf, lx + 4, 66, "CHAMPIONSHIP LADDER  (CLIMB BOTTOM TO TOP)", 13, UI.MUTED, "SemiBold", shadow=False)

        for draw_row, rung in enumerate(reversed(rungs)):
            idx = rung["index"]
            y = y_start + draw_row * (rh + gap)
            is_curr = (not run.is_champion) and (idx == run.current_idx)
            is_done = bool(rung.get("completed", False))
            is_title = bool(rung.get("is_title", False))

            rect = pg.Rect(lx, y, lw, rh)
            edge = UI.GOLD if is_curr else ((60, 180, 110) if is_done else ((176, 136, 44) if is_title else UI.CARD_EDGE))
            top_rule = UI.GOLD if (is_curr or is_title) else (UI.GREEN if is_done else None)
            fill = (22, 34, 72) if is_curr else ((12, 28, 44) if is_done else UI.CARD_BG)
            UI.panel(surf, rect, alpha=232 if is_curr else (206 if is_done else 176), radius=9,
                     edge=edge, fill=fill, top_rule=top_rule)
            if is_curr:
                pulse = 0.5 + 0.5 * math.sin(t * 6.0)
                c = tuple(min(255, int(v * (0.75 + 0.25 * pulse))) for v in UI.GOLD)
                pg.draw.rect(surf, c, rect.inflate(4, 4), 2, border_radius=11)

            # Mini opponent portrait thumbnail
            thumb = pg.Rect(rect.left + 8, rect.top + 8, 44, rh - 16)
            shot = self._card_scaled(rung["opp_id"], thumb.size)
            if shot is not None:
                if not is_curr and not is_done:
                    dim = shot.copy()
                    dim.set_alpha(150)
                    surf.blit(dim, thumb)
                else:
                    surf.blit(shot, thumb)
            pg.draw.rect(surf, UI.GOLD if is_title else (32, 46, 84), thumb, 1)

            # Rank + Opponent name + Event
            tx = thumb.right + 12
            rank_col = UI.GOLD if is_title else (UI.GREEN if is_done else (UI.WHITE if is_curr else UI.MUTED))
            UI.text(surf, tx, rect.top + 8, f"MATCH {idx + 1}  •  {rung['rank']}", 13, rank_col, "ExtraBold", shadow=False)
            opp_name = self._name(rung["opp_id"])[0]
            UI.text(surf, tx, rect.top + 24, opp_name, 24, UI.WHITE if (is_curr or is_done or is_title) else UI.INK, "ExtraBold")
            mode_txt = "STEEL CAGE" if rung["mode"] == "cage" else "SINGLES"
            ev_txt = f"{rung['event']}  •  {mode_txt}"
            UI.text(surf, tx, rect.bottom - 18, ev_txt, 12,
                    UI.GOLD if (is_title and is_curr) else (UI.ORANGE if rung["mode"] == "cage" else UI.MUTED),
                    "SemiBold", shadow=False)

            # Right side: Difficulty & Status badge
            diff = str(rung.get("diff", "NORMAL"))
            UI.tag(surf, rect.right - 12, rect.top + 19, diff, DIFF_COLOR.get(diff, UI.BLUE), 11, anchor="midright")
            if is_done:
                st = float(rung.get("stars", 0.0))
                lbl = f"WIN  {st:.1f}/5" if st > 0 else "CLEARED"
                UI.tag(surf, rect.right - 12, rect.bottom - 18, lbl, (34, 148, 84), 12, anchor="midright")
            elif is_curr:
                UI.tag(surf, rect.right - 12, rect.bottom - 18, "NEXT BOUT", UI.RED, 12, anchor="midright")
            else:
                UI.text(surf, rect.right - 14, rect.bottom - 18, "UPCOMING", 12, (98, 114, 152),
                        "SemiBold", anchor="midright", shadow=False)

        # Right column: Winged Eagle Belt + Next Match Spotlight + Action Buttons
        rx, rw = 644, 602
        # Top stats & belt panel
        top_box = pg.Rect(rx, 86, rw, 126)
        UI.panel(surf, top_box, alpha=216, radius=11, edge=UI.GOLD, top_rule=UI.GOLD)
        UI.winged_eagle_belt(surf, (top_box.left + 148, top_box.centery + 2), 232, t=t, glow=True)
        sx = top_box.left + 292
        p_name = self._name(run.player_id)[0]
        UI.text(surf, sx, top_box.top + 14, p_name, 26, UI.WHITE, "ExtraBold")
        UI.text(surf, sx, top_box.top + 46, f"LADDER PROGRESS:  RUNG {min(run.current_idx + 1, run.total_rungs)} OF {run.total_rungs}",
                14, UI.GOLD, "Bold", shadow=False)
        UI.text(surf, sx, top_box.top + 68, f"RECORD:  {run.wins}W - {run.losses}L", 14, UI.INK, "SemiBold", shadow=False)
        avg_txt = f"{run.avg_stars:.2f} / 5.00" if run.avg_stars > 0 else "—"
        UI.text(surf, sx, top_box.top + 90, f"AVG MATCH RATING:  {avg_txt}", 14, UI.MUTED, "SemiBold", shadow=False)

        # Middle: Next Match Spotlight
        bout = run.current_bout()
        mid_box = pg.Rect(rx, 224, rw, 326)
        is_title_bout = bool(bout and bout.get("is_title"))
        UI.panel(surf, mid_box, alpha=214, radius=11,
                 edge=UI.GOLD if is_title_bout else UI.CARD_EDGE,
                 top_rule=UI.GOLD if is_title_bout else UI.RED)
        if bout is not None:
            head_lbl = "WWF WORLD HEAVYWEIGHT CHAMPIONSHIP" if is_title_bout else f"NEXT MATCH  •  {bout['rank']}"
            UI.text(surf, mid_box.centerx, mid_box.top + 12, head_lbl, 16,
                    UI.GOLD if is_title_bout else UI.INK, "ExtraBold", anchor="midtop")
            UI.text(surf, mid_box.centerx, mid_box.top + 34, bout["event"], 28, UI.WHITE, "ExtraBold", anchor="midtop")

            p_hero = self._hero(run.player_id, 232)
            o_hero = self._hero(bout["opp_id"], 232)
            if p_hero is not None:
                surf.blit(p_hero, p_hero.get_rect(midbottom=(mid_box.left + 122, mid_box.bottom - 42)))
            if o_hero is not None:
                surf.blit(o_hero, o_hero.get_rect(midbottom=(mid_box.right - 122, mid_box.bottom - 42)))

            UI.text(surf, mid_box.centerx, mid_box.centery + 4, "VS", 52, UI.GOLD, "ExtraBold", anchor="center")
            stip = "STEEL CAGE MATCH" if bout["mode"] == "cage" else ("TITLE MATCH" if is_title_bout else "SINGLES MATCH")
            UI.tag(surf, mid_box.centerx, mid_box.centery + 48, stip,
                   UI.RED if (bout["mode"] == "cage" or is_title_bout) else (44, 64, 122), 14, anchor="center")
            UI.text(surf, mid_box.left + 122, mid_box.bottom - 24, p_name, 19, UI.WHITE, "ExtraBold", anchor="center")
            UI.text(surf, mid_box.right - 122, mid_box.bottom - 24, self._name(bout["opp_id"])[0], 19,
                    UI.GOLD if is_title_bout else UI.WHITE, "ExtraBold", anchor="center")

        # Bottom right: 2 crisp action buttons
        btns = (("FIGHT NEXT MATCH", "Enter the ring now"), ("NEW LADDER RUN", "Pick a different legend"))
        bw, bh, bgap = 292, 68, 18
        for i, (bt, bs) in enumerate(btns):
            raw_r = pg.Rect(rx + i * (bw + bgap), 564, bw, bh)
            sel = (i == btn_cursor) or raw_r.collidepoint(mouse_pos)
            brect = UI.card(surf, raw_r, selected=sel, t=t,
                            sel_col=UI.GOLD if i == 0 else UI.BLUE)
            self.hits.add(brect, "ladder_hub_btn", i, tooltip=bs)
            UI.text(surf, brect.centerx, brect.top + 22, bt, 21, UI.GOLD if sel else UI.WHITE, "ExtraBold", anchor="center")
            UI.text(surf, brect.centerx, brect.bottom - 17, bs, 13, UI.MUTED, "SemiBold", anchor="center", shadow=False)

        UI.hint_bar(surf, [("CLICK / ENTER", "Confirm"), ("LEFT/RIGHT", "Choose Action"),
                           ("UP/DOWN", "Scroll Ladder"), ("ESC", "Main Menu")])

    # ---- WWF Heavyweight Champion Coronation & Defense Hub ----------------------------------
    def draw_ladder_champion(self, surf, t, run, store, btn_cursor, mouse_pos=(-1, -1)):
        import title_ladder3d as TL
        from ui_mouse import draw_pill_button
        pg, UI = self.pg, self.UI
        self.hits.clear()
        self.mouse_pos = mouse_pos
        UI.veil(surf, 152)
        if run.reign_ended:
            UI.header(surf, "CHAMPIONSHIP REIGN COMPLETE", f"{self._name(run.player_id)[0]}  •  {run.defenses} TITLE DEFENSES", title_x=134)
        else:
            sub_tag = f"AND STILL CHAMPION ({run.defenses} DEF)" if run.defenses > 0 else "NEW WWF CHAMPION"
            UI.header(surf, "WWF WORLD HEAVYWEIGHT CHAMPION", f"{sub_tag}  •  {self._name(run.player_id)[0]}", title_x=134)
        bk_r = pg.Rect(28, 22, 92, 28)
        draw_pill_button(surf, pg, UI, bk_r, "< MENU", hovered=bk_r.collidepoint(mouse_pos), accent=(56, 68, 102), text_size=10)
        self.hits.add(bk_r, "ex_back_main", None, tooltip="Return to Main Menu")

        # Left spotlight: Champion 3D hero cut-out standing cleanly above the gold nameplate
        hero = self._hero(run.player_id, 468)
        if hero is not None:
            surf.blit(hero, hero.get_rect(midbottom=(248, 562)))
        nm, nick = self._name(run.player_id)
        UI.panel(surf, (44, 564, 408, 92), alpha=224, radius=10, edge=UI.GOLD, top_rule=UI.GOLD)
        UI.text(surf, 248, 578, "WWF HEAVYWEIGHT CHAMPION" if not run.reign_ended else "FORMER WWF CHAMPION",
                14, UI.GOLD, "ExtraBold", anchor="midtop")
        UI.text(surf, 248, 600, nm, 32, UI.WHITE, "ExtraBold", anchor="midtop")
        UI.text(surf, 248, 636, nick, 14, UI.MUTED, "SemiBold", anchor="midtop", shadow=False)

        # Right side: Big Winged Eagle Belt + Reign Stats + Next Challenger + Buttons
        rx, rw = 486, 756
        belt_box = pg.Rect(rx, 86, rw, 214)
        UI.panel(surf, belt_box, alpha=216, radius=12, edge=UI.GOLD, top_rule=UI.GOLD)
        UI.winged_eagle_belt(surf, (belt_box.centerx, belt_box.top + 96), 372, t=t, glow=True)
        UI.text(surf, belt_box.centerx, belt_box.bottom - 38, TL.CHAMPIONSHIP_NAME, 24, UI.GOLD, "ExtraBold", anchor="center")
        stats_line = (
            f"RECORD: {run.wins}W - {run.losses}L    •    TITLE DEFENSES: {run.defenses}    •    "
            f"AVG RATING: {run.avg_stars:.2f} / 5"
        )
        UI.text(surf, belt_box.centerx, belt_box.bottom - 14, stats_line, 14, UI.INK, "SemiBold", anchor="center", shadow=False)

        # Middle right: Next #1 Contender OR Hall of Champions summary
        mid_box = pg.Rect(rx, 314, rw, 232)
        UI.panel(surf, mid_box, alpha=212, radius=12, edge=UI.CARD_EDGE, top_rule=UI.RED)
        bout = run.current_bout()
        if bout is not None and not run.reign_ended:
            UI.text(surf, mid_box.left + 20, mid_box.top + 14, f"NEXT TITLE DEFENSE  •  {bout['rank']}", 15, UI.GOLD, "ExtraBold")
            UI.text(surf, mid_box.left + 20, mid_box.top + 38, bout["event"], 30, UI.WHITE, "ExtraBold")
            opp_nm, opp_nick = self._name(bout["opp_id"])
            UI.text(surf, mid_box.left + 20, mid_box.top + 82, f"CHALLENGER:  {opp_nm}", 24, UI.WHITE, "ExtraBold")
            UI.text(surf, mid_box.left + 20, mid_box.top + 114, opp_nick, 15, UI.MUTED, "SemiBold")
            stip = "STEEL CAGE TITLE MATCH" if bout["mode"] == "cage" else "WWF CHAMPIONSHIP SINGLES"
            UI.tag(surf, mid_box.left + 20, mid_box.top + 154, stip,
                   UI.RED if bout["mode"] == "cage" else (44, 68, 130), 14)
            UI.tag(surf, mid_box.left + 240, mid_box.top + 154, "HARD", DIFF_COLOR["HARD"], 14)
            UI.text(surf, mid_box.left + 20, mid_box.bottom - 22,
                    "WIN TO EXTEND YOUR TITLE REIGN  •  LOSE AND THE BELT CHANGES HANDS!",
                    13, UI.INK, "SemiBold", shadow=False)
            c_hero = self._hero(bout["opp_id"], 214)
            if c_hero is not None:
                surf.blit(c_hero, c_hero.get_rect(midbottom=(mid_box.right - 128, mid_box.bottom - 6)))
        else:
            UI.text(surf, mid_box.left + 22, mid_box.top + 16, "HALL OF WWF CHAMPIONS", 22, UI.GOLD, "ExtraBold")
            recent = list(reversed(store.hall_of_champions[-5:]))
            for row_i, ent in enumerate(recent):
                ry = mid_box.top + 56 + row_i * 32
                enm = self._name(ent.get("legend_id", ""))[0]
                UI.text(surf, mid_box.left + 26, ry, f"{row_i + 1}.  {enm}", 18, UI.WHITE, "ExtraBold")
                UI.text(surf, mid_box.left + 320, ry + 2,
                        f"{ent.get('wins', 0)}W-{ent.get('losses', 0)}L  •  {ent.get('defenses', 0)} DEF  •  {float(ent.get('avg_stars', 0)):.2f}/5",
                        15, UI.INK, "SemiBold", shadow=False)
                UI.text(surf, mid_box.right - 22, ry + 2, str(ent.get("won_at", "")), 14, UI.MUTED,
                        "SemiBold", anchor="topright", shadow=False)

        # Bottom right action buttons
        if run.reign_ended:
            btns = (("START NEW LADDER", "Climb again for the Winged Eagle"), ("MAIN MENU", "Return to title screen"))
        else:
            btns = (("DEFEND THE TITLE", "Put the Winged Eagle on the line"), ("NEW LADDER RUN", "Start fresh with any legend"))
        bw, bh, bgap = 368, 72, 20
        for i, (bt, bs) in enumerate(btns):
            raw_r = pg.Rect(rx + i * (bw + bgap), 564, bw, bh)
            sel = (i == btn_cursor) or raw_r.collidepoint(mouse_pos)
            brect = UI.card(surf, raw_r, selected=sel, t=t,
                            sel_col=UI.GOLD if i == 0 else UI.BLUE)
            self.hits.add(brect, "ladder_champ_btn", i, tooltip=bs)
            UI.text(surf, brect.centerx, brect.top + 24, bt, 22, UI.GOLD if sel else UI.WHITE, "ExtraBold", anchor="center")
            UI.text(surf, brect.centerx, brect.bottom - 18, bs, 14, UI.MUTED, "SemiBold", anchor="center", shadow=False)

        UI.hint_bar(surf, [("CLICK / ENTER", "Confirm"), ("LEFT/RIGHT", "Choose Action"), ("ESC", "Main Menu")])

    # ---- match type (exhibition) ------------------------------------------------------------
    def draw_type(self, surf, t, cursor, p1_id, cpu_id, mouse_pos=(-1, -1), custom_rules=None):
        from ui_mouse import draw_pill_button, draw_tooltip
        pg, UI = self.pg, self.UI
        self.hits.clear()
        self.mouse_pos = mouse_pos
        UI.veil(surf, 134)
        UI.header(surf, "EXHIBITION SETUP", "STEP 2 OF 3  \u2022  MATCH TYPE & RULES")
        self._draw_exhibition_toolbar(surf, 2, mouse_pos=mouse_pos)
        for lid, x, anchor in ((p1_id, 24, "bottomleft"), (cpu_id, 1256, "bottomright")):
            hero = self._hero(lid, 390)
            if hero is not None:
                surf.blit(hero, hero.get_rect(**{anchor: (x, 684)}))
        a, b = self._name(p1_id)[0], self._name(cpu_id)[0]
        UI.text(surf, 640, 92, f"{a}   VS   {b}", 24, UI.WHITE, "ExtraBold", anchor="center")

        # Balanced 5-top + 5-bottom Studio UI grid for all 10 3D Exhibition match types
        tw, th, gap_x, gap_y = 186, 196, 12, 8
        badge_map = {
            "tag": ("2v2 TAG", (64, 140, 255), "2v2"),
            "rumble": ("20-MAN", (224, 168, 32), "RR"),
            "ladder": ("BELT HANG", (228, 178, 36), "LDR"),
            "nodq": ("EXTREME", (212, 54, 48), "XTR"),
            "lms": ("10-COUNT", (206, 44, 52), "10"),
            "fca": ("NO DQ", (42, 132, 220), "FCA"),
            "tables": ("3D PROP", (184, 118, 36), "TBL"),
            "hiac": ("CELL+ROOF", (176, 26, 36), "HIAC"),
        }
        page = 0 if cursor < TYPE_PAGE else 1
        types = MATCH_TYPES[:TYPE_PAGE] if page == 0 else MATCH_TYPES[TYPE_PAGE:]
        base_i = 0 if page == 0 else TYPE_PAGE
        badge_map.update({"triple": ("3-WAY", (156, 82, 232), "3"), "fatal4": ("4-WAY", (156, 82, 232), "4"),
                          "chamber": ("6-MAN CAGE", (176, 26, 36), "EC"), "survivor": ("4 v 4", (64, 140, 255), "SS"),
                          "wargames": ("3 v 3 CAGE", (212, 54, 48), "WG")})
        # page tabs (WRC5.4): the multi-man modes live on a second page of the grid
        for ti, (tlbl, tpage) in enumerate((("SINGLES, TAG & SPECIALTY", 0), ("MULTI-MAN", 1))):
            trr = pg.Rect(0, 0, 210, 24)
            trr.center = (640 - 112 + ti * 224, 122)
            draw_pill_button(surf, pg, UI, trr, tlbl, hovered=trr.collidepoint(mouse_pos), active=page == tpage,
                             accent=UI.CRIMSON if page == tpage else (54, 60, 76), text_size=10, radius=5)
            self.hits.add(trr, "ex_type_page", tpage, priority=3, tooltip=f"Show {tlbl.lower()} matches")
        top_n = 5
        bot_n = max(1, len(types) - top_n)
        for i_local, (title, sub, ic, _mode) in enumerate(types):
            i = base_i + i_local
            if _mode == "rumble":                  # the size set on the toolbar / F10 (WRC3)
                sub = sub.replace("20-Man", f"{getattr(self, 'rumble_size', 20)}-Man")
            sel = i == cursor
            row = 0 if i_local < top_n else 1
            col = i_local if row == 0 else (i_local - top_n)
            row_n = min(top_n, len(types)) if row == 0 else bot_n
            y = (140 if page == 0 else 236) + row * (th + gap_y)
            x0 = 640 - (row_n * tw + (row_n - 1) * gap_x) // 2
            raw_r = pg.Rect(x0 + col * (tw + gap_x), y, tw, th)
            rect = UI.card(surf, raw_r, selected=sel or raw_r.collidepoint(mouse_pos), t=t)
            self.hits.add(rect, "ex_pick_type", i, priority=2, tooltip=f"Click to choose {title}")
            well = pg.Rect(rect.left + 8, rect.top + 8, rect.w - 16, 112)
            if not UI.tile_art(surf, ic, well, selected=sel, radius=8):
                btag, bcol, glyph = badge_map.get(ic, ("3D", UI.BLUE, "3D"))
                pg.draw.rect(surf, (32, 46, 94) if sel else (20, 30, 64), well, border_radius=8)
                pg.draw.rect(surf, (*bcol, 220), (well.left, well.top, well.w, 6), border_top_left_radius=8, border_top_right_radius=8)
                UI.text(surf, well.centerx, well.centery + 4, glyph, 40, UI.GOLD if sel else UI.WHITE, "ExtraBold", anchor="center")
                UI.tag(surf, well.right - 8, well.top + 16, btag, bcol, 10, anchor="midright")
            UI.text(surf, rect.left + 8, well.bottom + 8, title, 14 if len(title) > 15 else 16,
                    UI.GOLD if sel else UI.WHITE, "ExtraBold")
            UI.text(surf, rect.left + 8, well.bottom + 30, sub, 11, UI.MUTED, "SemiBold", shadow=False)

        # Custom Match Rules strip (clickable pills beneath match type grid)
        cr = custom_rules
        rule_y = 556
        rule_pills = [
            ("NO DQ", "nodq", bool(cr is not None and not cr.dq_enabled)),
            ("KO ONLY", "ko_only", bool(cr is not None and cr.win_ko and not cr.win_pin and not cr.win_sub)),
            ("SUB ONLY", "sub_only", bool(cr is not None and cr.win_sub and not cr.win_pin and not cr.win_ko)),
            ("2/3 FALLS", "two_of_three", bool(cr is not None and cr.falls_to_win >= 2)),
            ("5M IRON MAN", "iron_man", bool(cr is not None and cr.iron_man_mins > 0)),
            ("FINISHER START", "finisher_start", bool(cr is not None and cr.starting_momentum >= 100.0)),
            ("CAGE ESCAPE", "cage_escape", bool(cr is None or cr.win_cage_escape)),
            ("STANDARD", "reset", bool(cr is None or cr.is_default())),
        ]
        rp_w, rp_g = 116, 8
        rp_x0 = 640 - (len(rule_pills) * rp_w + (len(rule_pills) - 1) * rp_g) // 2
        UI.text(surf, 640, rule_y - 12, "CUSTOM MATCH RULES (OPTIONAL)", 11, UI.MUTED, "ExtraBold", anchor="center", shadow=False)
        for ri, (rlbl, rkey, ractive) in enumerate(rule_pills):
            pr = pg.Rect(rp_x0 + ri * (rp_w + rp_g), rule_y, rp_w, 28)
            draw_pill_button(
                surf, pg, UI, pr, rlbl,
                hovered=pr.collidepoint(mouse_pos), active=ractive,
                accent=UI.CRIMSON if (ractive and rkey not in ("reset", "cage_escape")) else ((46, 138, 76) if ractive else (54, 60, 76)),
                text_size=10, radius=5,
            )
            self.hits.add(pr, "ex_rule_toggle", rkey, priority=3, tooltip="Steel Cage: climbing out over the top wins (on / off)" if rkey == "cage_escape" else f"Toggle rule: {rlbl}")

        UI.controller_footer(surf, [("A", "Choose Ring"), ("LEFT/RIGHT", "Select Type"), ("B", "Back")])
        hz = self.hits.hit(mouse_pos[0], mouse_pos[1])
        if hz and hz.tooltip:
            draw_tooltip(surf, pg, UI, mouse_pos[0], mouse_pos[1], hz.tooltip)

    # ---- tag team partner picker (2v2 exhibition) -------------------------------------------
    def draw_tag_partners(self, surf, t, cursor, p1_pick, cpu_pick, p1_partner_pick, tag_step, mouse_pos=(-1, -1)):
        pg, UI = self.pg, self.UI
        self.hits.clear()
        self.mouse_pos = mouse_pos
        UI.veil(surf, 152)
        UI.header(surf, "TAG TEAM SETUP", "CHOOSE TAG TEAM PARTNERS  \u2022  2v2")
        self._draw_exhibition_toolbar(surf, 2, mouse_pos=mouse_pos)
        ids = [e["id"] for e in self.legends]
        t1a = ids[p1_pick]
        t1b = ids[p1_partner_pick] if tag_step == 1 else ids[cursor]
        t2a = ids[cpu_pick]
        t2b = ids[cursor] if tag_step == 1 else None

        for side, members, x, label, col in (
            (0, (t1a, t1b), 255, "TEAM 1  (P1)", UI.BLUE),
            (1, (t2a, t2b), 1025, "TEAM 2  (CPU)", UI.RED),
        ):
            box = pg.Rect(0, 0, 420, 290)
            box.midtop = (x, 84)
            active = (tag_step == 0 and side == 0) or (tag_step == 1 and side == 1)
            UI.panel(surf, box, alpha=156, radius=12, edge=UI.GOLD if active else UI.CARD_EDGE, top_rule=col)
            UI.tag(surf, box.left + 14, box.top + 20, label, col, 14)
            for m_i, lid in enumerate(members):
                mx = box.left + (112 if m_i == 0 else 308)
                if lid is not None:
                    hero = self._hero(lid, 246)
                    if hero is not None:
                        surf.blit(hero, hero.get_rect(midbottom=(mx, box.bottom - 4)))
                else:
                    UI.text(surf, mx, box.centery, "?", 108, (60, 76, 130), "ExtraBold", anchor="center")
            nm_a = self._name(members[0])[0]
            nm_b = self._name(members[1])[0] if members[1] is not None else "PICK PARTNER"
            UI.text(surf, box.centerx, box.bottom + 8, f"{nm_a}  &  {nm_b}", 20,
                    UI.WHITE if members[1] is not None else UI.GOLD, "ExtraBold", anchor="midtop")
            UI.text(surf, box.centerx, box.bottom + 36, "PRESS E NEAR OWN CORNER TO TAG", 13,
                    UI.MUTED, "SemiBold", anchor="midtop", shadow=False)

        UI.text(surf, 640, 210, "VS", 74, UI.GOLD, "ExtraBold", anchor="center")
        prompt = "PICK YOUR TAG PARTNER" if tag_step == 0 else "PICK CPU TAG PARTNER"
        UI.text(surf, 640, 276, prompt, 18, UI.INK, "ExtraBold", anchor="center")
        taken = {p1_pick, cpu_pick} | ({p1_partner_pick} if tag_step == 1 else set())
        self._draw_roster_strip(surf, t, cursor, p1_pick=p1_pick, step=tag_step, taken=taken)
        UI.hint_bar(surf, [("ENTER", "Confirm Partner"), ("ARROWS", "Choose"), ("ESC", "Back")])

    # ---- ring select (pre-match: WWF / WCW / nWo / ECW / TNA / AEW with live 3D preview) ----
    def draw_ring(self, surf, t, ring_cursor, p1_id, cpu_id, mode_label="REGULAR MATCH",
                  header_title="SELECT RING", header_sub="STEP 3 OF 3  \u2022  CHOOSE PROMOTION RING",
                  mouse_pos=(-1, -1), matchup: str | None = None):
        from render3d.ring_themes import RING_THEMES
        from ui_mouse import draw_tooltip
        pg, UI = self.pg, self.UI
        self.hits.clear()
        self.mouse_pos = mouse_pos
        # Light veil so the live 3D rotating ring behind the menu stays crisp and clearly visible!
        UI.veil(surf, 68)
        UI.header(surf, header_title, header_sub)
        if header_title == "EXHIBITION SETUP":
            self._draw_exhibition_toolbar(surf, 3, mouse_pos=mouse_pos)

        active = RING_THEMES[ring_cursor % len(RING_THEMES)]
        # Top compact matchup + active ring chip (sits cleanly below toolbar)
        top_bar = pg.Rect(240, 88, 800, 48)
        UI.panel(surf, top_bar, alpha=224, radius=8, edge=active["accent"], top_rule=active["accent"])
        a, b = self._name(p1_id)[0], self._name(cpu_id)[0]
        vs = matchup or f"{a}  VS  {b}"
        vpx = 22
        while vpx > 11 and UI.text_w(vs, vpx, "ExtraBold") > (480 if matchup is None else 440):
            vpx -= 1
        UI.text(surf, top_bar.left + 18, top_bar.centery, vs, vpx, UI.WHITE, "ExtraBold", anchor="midleft")
        UI.tag(surf, top_bar.right - 14, top_bar.centery, f"{active['name']}  •  {mode_label}",
               active["secondary"] if sum(active["secondary"]) > 180 else UI.CRIMSON, 13, anchor="midright")

        # Bottom row: 6 crisp promotion ring cards (WWF, WCW, nWo, ECW, TNA, AEW)
        n = len(RING_THEMES)
        gap = 12
        cw = (1216 - (n - 1) * gap) // n
        ch = 168
        x0 = 640 - (n * cw + (n - 1) * gap) // 2
        y0 = 492
        for i, theme in enumerate(RING_THEMES):
            sel = (i == ring_cursor) or pg.Rect(x0 + i * (cw + gap), y0, cw, ch).collidepoint(mouse_pos)
            acc = theme["accent"]
            rect = UI.card(surf, pg.Rect(x0 + i * (cw + gap), y0, cw, ch), selected=sel, t=t,
                           alpha=236 if sel else 212, sel_col=acc)
            self.hits.add(rect, "ex_pick_ring", i, priority=2, tooltip=f"Click to launch in {theme['name']} Ring")
            well = pg.Rect(rect.left + 8, rect.top + 8, rect.w - 16, 102)
            bg_col = theme["apron_bg"]
            pg.draw.rect(surf, bg_col, well, border_radius=7)
            # Subtle bottom canvas color swatch bar inside the well
            pg.draw.rect(surf, theme["mat_color"],
                         pg.Rect(well.left, well.bottom - 7, well.w, 7),
                         border_bottom_left_radius=7, border_bottom_right_radius=7)
            pg.draw.rect(surf, acc if sel else (68, 86, 130), well, 1, border_radius=7)
            logo = self._ring_logo(theme["id"], (well.w - 16, well.h - 20))
            if logo is not None:
                surf.blit(logo, logo.get_rect(center=(well.centerx, well.centery - 3)))
            UI.text(surf, rect.centerx, well.bottom + 18, theme["name"], 19,
                    acc if sel else UI.WHITE, "ExtraBold", anchor="center")
            UI.text(surf, rect.centerx, well.bottom + 40, theme["subtitle"], 12,
                    UI.INK if sel else UI.MUTED, "SemiBold", anchor="center", shadow=False)

        UI.controller_footer(surf, [("A", "Start Match"), ("LEFT/RIGHT", "Preview Ring"), ("B", "Back")])
        hz = self.hits.hit(mouse_pos[0], mouse_pos[1])
        if hz and hz.tooltip:
            draw_tooltip(surf, pg, UI, mouse_pos[0], mouse_pos[1], hz.tooltip)


    def draw_pause(self, surf, cursor: int, difficulty: str, zoom: str, free_play: bool = True,
                   show_movelist: bool = False, p1_id: str = "hogan", p1_name: str = "", mouse_pos=(-1, -1),
                   angle: str = "CLASSIC"):
        """The in-match pause menu (with integrated Direction + A/B/X Move List viewer)."""
        import difficulty3d as D3
        import feel_profile as FP
        from ui_mouse import draw_pill_button
        pg, UI = self.pg, self.UI
        self.hits.clear()
        self.mouse_pos = mouse_pos
        UI.veil(surf, 150)
        W, H = surf.get_size()
        if show_movelist:
            from movesets import pause_movelist_rows
            from ratings import get_ratings
            arch_lbl, mrows = pause_movelist_rows(p1_id)
            ovr = get_ratings(p1_id).ovr
            box = pg.Rect(0, 0, 980, 500)
            box.center = (W // 2, H // 2)
            UI.panel(surf, box, alpha=242, radius=14, edge=UI.GOLD, top_rule=UI.GOLD)
            hdr = f"{(p1_name or p1_id).upper()}  •  {arch_lbl}  •  OVR {ovr}"
            UI.text(surf, box.centerx, box.top + 32, hdr, 22, UI.GOLD, "ExtraBold", anchor="center")
            cls_r = pg.Rect(box.right - 110, box.top + 16, 92, 28)
            draw_pill_button(surf, pg, UI, cls_r, "< BACK", hovered=cls_r.collidepoint(mouse_pos), accent=(96, 52, 68), text_size=11)
            self.hits.add(cls_r, "pause_movelist_close", None)
            cols = [
                ("INPUT", box.left + 26, 130),
                ("NEUTRAL", box.left + 168, 190),
                ("TOWARD (DIR)", box.left + 368, 190),
                ("AWAY (DIR)", box.left + 568, 190),
                ("SIDE (UP/DN)", box.left + 768, 190),
            ]
            for clbl, cx, _cw in cols:
                UI.text(surf, cx, box.top + 72, clbl, 12, UI.MUTED, "ExtraBold", shadow=False)
            pg.draw.line(surf, UI.CARD_EDGE, (box.left + 22, box.top + 90), (box.right - 22, box.top + 90), 1)
            for ri, row in enumerate(mrows):
                ry = box.top + 100 + ri * 42
                if ri % 2 == 0:
                    pg.draw.rect(surf, (22, 30, 52), (box.left + 18, ry - 4, box.w - 36, 36), border_radius=6)
                for ci, val in enumerate(row):
                    col_c = UI.GOLD if ci == 0 else (UI.WHITE if ci == 1 else UI.INK)
                    UI.text(surf, cols[ci][1], ry + 13, str(val)[:22], 13 if ci > 0 else 14, col_c,
                            "ExtraBold" if ci == 0 else "SemiBold", anchor="midleft", shadow=False)
            UI.text(surf, box.centerx, box.bottom - 52,
                    "PAD:  [A] PUNCH   [B] KICK   [X] GRAPPLE/PIN   [Y] RUN/CLIMB/WHIP   [LB] EXIT/ENTER RING (NEAR ROPES) / TAG / TABLE",
                    11, UI.GOLD, "ExtraBold", anchor="center", shadow=False)
            UI.text(surf, box.centerx, box.bottom - 30,
                    "[RB] FINISHER   [LT/RT] GUARD & COUNTER/REVERSE   [BACK/R3] TAUNT/COMEBACK   [L3] TARGET   [START] PAUSE",
                    11, UI.BLUE, "SemiBold", anchor="center", shadow=False)
            UI.hint_bar(surf, [("ESC / ENTER / B", "Back to Pause Menu")])
            return
        rows = [("RESUME", ""), ("MOVE LIST", "DIR + A / B / X"), ("REPLAY", "LAST 8 S  •  CAMERAS  •  SLOW-MO"),
                ("DIFFICULTY", str(difficulty) + ("" if free_play else "  (SET BY THIS MODE)"))]
        if str(difficulty) == D3.CUSTOM:
            dials = D3.load_dials()
            rows += [("   " + D3.DIAL_LABELS[d], f"{dials[d]}") for d in D3.DIALS]
        rows += [("GAME FEEL", FP.saved() + "  (NEXT MATCH)"), ("CAMERA ZOOM", str(zoom)), ("CAMERA ANGLE", str(angle))]
        if free_play:
            rows.append(("RESTART MATCH", ""))
        rows.append(("QUIT MATCH", ""))
        box = pg.Rect(0, 0, 520, 118 + 46 * len(rows))
        box.center = (W // 2, H // 2)
        UI.panel(surf, box, alpha=236, radius=14, edge=UI.GOLD, top_rule=UI.GOLD)
        UI.text(surf, box.centerx, box.top + 34, "PAUSED", 34, UI.GOLD, "ExtraBold", anchor="center")
        cursor %= len(rows)
        for i, (label, value) in enumerate(rows):
            rr = pg.Rect(box.left + 22, box.top + 70 + 46 * i, box.width - 44, 38)
            sel = (i == cursor) or rr.collidepoint(mouse_pos)
            self.hits.add(rr, "pause_row", i)
            if sel:
                UI.panel(surf, rr, alpha=235, radius=8, edge=UI.GOLD, fill=(34, 52, 104), shadow=False)
            UI.text(surf, rr.left + 16, rr.centery, label, 18, UI.WHITE if sel else UI.INK, "ExtraBold", anchor="midleft")
            if value:
                UI.text(surf, rr.right - 16, rr.centery, ("<  " + value + "  >") if sel else value, 16,
                        UI.GOLD if sel else UI.MUTED, "SemiBold", anchor="midright")
        UI.text(surf, box.centerx, box.bottom - 24, D3.BLURB.get(D3.choice(difficulty), ""), 13, UI.MUTED,
                "SemiBold", anchor="center")
        UI.hint_bar(surf, [("UP/DOWN", "Choose"), ("LEFT/RIGHT", "Change"), ("ENTER", "Select"), ("ESC", "Resume")])

    def draw_after(self, surf, ladder_outcome=None, in_fed: bool = False, in_career: bool = False,
                   mouse_pos=(-1, -1)):
        """The results screen's prompt: the keys, which (WRC11.2) are also buttons to click."""
        items = self._after_items(ladder_outcome, in_fed, in_career)
        self.hits.clear()
        self.UI.hint_bar(surf, items)
        pg, UI = self.pg, self.UI
        for i, rect in enumerate(list(UI.HINT_RECTS)[:2]):
            act = "after_ok" if (i == 0 or len(items) == 1) else "after_back"
            if rect.collidepoint(mouse_pos):
                pg.draw.rect(surf, UI.GOLD, rect, 2, border_radius=6)
            self.hits.add(rect, act, None, priority=5, tooltip=items[i][1])

    @staticmethod
    def _after_items(ladder_outcome, in_fed, in_career):
        if in_career:                            # WRC3: it offered "Rematch / New match", which Career has not
            return [("ENTER / ESC", "Career Recap")]
        if in_fed:
            return [("ENTER / ESC", "Return to Federation Hub")]
        if isinstance(ladder_outcome, dict):
            code = str(ladder_outcome.get("outcome", ""))
            table = {
                "NEW_CHAMPION": [("ENTER", "Claim the Winged Eagle!")],
                "TITLE_RETAINED": [("ENTER", "Champion Hub"), ("ESC", "Main Menu")],
                "ADVANCE": [("ENTER", "Next Rung (Ladder Hub)"), ("ESC", "Ladder Hub")],
                "LOSS_RETRY": [("ENTER", "Rematch"), ("ESC", "Ladder Hub")],
                "TITLE_LOST": [("ENTER", "Champion Summary"), ("ESC", "Main Menu")],
            }
            if code in table:
                return table[code]
        return [("ENTER", "Rematch"), ("ESC", "New match")]



