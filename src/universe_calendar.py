"""Universe 2.0 Step 6: 48-Week Season Calendar, Sim-to-Date & Advance Card Booking.

Displays a 12-month (JAN–DEC) season calendar (4 weeks per month x 7 days MON–SUN):
  - Shows every weekly TV show and monthly PPV color-coded by host brand / PPV gold.
  - Marks TODAY (live pulse), COMPLETED shows (with star rating), and PRE-BOOKED future cards.
  - Lets the booker:
      * Open TODAY'S show or PRE-BOOK ANY FUTURE SHOW'S CARD in advance.
      * SIM TO DATE: simulate every intervening show up to any selected future event.
      * Clear a pre-booked card or jump straight back to today.
"""

from __future__ import annotations

from typing import Any

import pygame

from roster import ROSTER_BY_ID
from ui_kit import THEME, display_font, draw_panel, draw_select_bar, draw_slant, font, render_fit
from universe_model import (
    MONTHS,
    MONTH_NAMES,
    WEEKDAYS,
    WEEKS_PER_MONTH,
    compare_dates,
    count_events_until,
    event_index_of,
    events_for_month,
    events_for_week,
    month_of_week,
    schedule_key,
    show_def,
    week_label,
)

WINDOW_W, WINDOW_H = 1280, 720


def _wname(wid: str) -> str:
    return str(ROSTER_BY_ID[wid]["name"]) if wid in ROSTER_BY_ID else wid.upper()


class CalendarView:
    """Interactive 48-week season calendar embedded in BookingScreen."""

    def __init__(self, state) -> None:
        self.state = state
        self.month: int = 1
        self.selected_idx: int = 0  # index into events_for_month(show_defs, self.month)
        self.sim_armed_key: str = ""
        self._hits: list[tuple[pygame.Rect, str, Any]] = []
        self.hover_pos: tuple[int, int] = (-1, -1)

    def jump_to_today(self) -> None:
        st = self.state
        self.month = month_of_week(st.season_week)
        evs = events_for_month(st.show_defs, self.month)
        cur_sid = str(st.show.get("show_id", ""))
        self.selected_idx = 0
        for i, ev in enumerate(evs):
            if ev["week"] == st.season_week and ev["show_id"] == cur_sid:
                self.selected_idx = i
                break
        self.sim_armed_key = ""

    def month_events(self) -> list[dict[str, Any]]:
        return events_for_month(self.state.show_defs, self.month)

    def selected_event(self) -> dict[str, Any] | None:
        evs = self.month_events()
        if not evs:
            return None
        self.selected_idx = max(0, min(len(evs) - 1, self.selected_idx))
        return evs[self.selected_idx]

    def _event_status(self, ev: dict[str, Any]) -> tuple[str, dict[str, Any] | None]:
        """Return (status, history_entry_or_None): 'TODAY' / 'PAST' / 'PREBOOKED' / 'FUTURE'."""
        st = self.state
        wk = int(ev["week"])
        sid = str(ev["show_id"])
        idx = event_index_of(st.show_defs, wk, sid)
        cmp = compare_dates(st.season_year, wk, idx, st.season_year, st.season_week, st.week_event_idx)
        if cmp == 0:
            return "TODAY", None
        if cmp < 0:
            hist = next(
                (h for h in reversed(st.history)
                 if int(h.get("year", 0)) == st.season_year and int(h.get("week", 0)) == wk
                 and (not h.get("show_id") or h.get("show_id") == sid)),
                None,
            )
            return "PAST", hist
        if st.has_scheduled_card(st.season_year, wk, sid):
            return "PREBOOKED", None
        return "FUTURE", None

    # ------------------------------------------------------------------ input

    def handle_key(self, key: int) -> tuple[str, dict[str, Any] | None]:
        st = self.state
        if key != pygame.K_s:
            self.sim_armed_key = ""
        if key == pygame.K_q:
            self.month = ((self.month - 2) % 12) + 1
            self.selected_idx = 0
            return "move", None
        if key == pygame.K_e:
            self.month = (self.month % 12) + 1
            self.selected_idx = 0
            return "move", None
        if key == pygame.K_t:
            self.jump_to_today()
            return "move", None
        evs = self.month_events()
        if not evs:
            return "", None
        self.selected_idx = max(0, min(len(evs) - 1, self.selected_idx))
        if key in (pygame.K_LEFT, pygame.K_a):
            self.selected_idx = (self.selected_idx - 1) % len(evs)
            return "move", None
        if key in (pygame.K_RIGHT, pygame.K_d):
            self.selected_idx = (self.selected_idx + 1) % len(evs)
            return "move", None
        if key in (pygame.K_UP, pygame.K_w):
            # Step back one week in this month
            cur_wk = evs[self.selected_idx]["week"]
            prev = [i for i, e in enumerate(evs) if e["week"] == cur_wk - 1]
            self.selected_idx = prev[0] if prev else max(0, self.selected_idx - 1)
            return "move", None
        if key == pygame.K_DOWN:
            cur_wk = evs[self.selected_idx]["week"]
            nxt = [i for i, e in enumerate(evs) if e["week"] == cur_wk + 1]
            self.selected_idx = nxt[0] if nxt else min(len(evs) - 1, self.selected_idx + 1)
            return "move", None
        ev = evs[self.selected_idx]
        if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
            return self._open_selected_card(ev)
        if key == pygame.K_s:
            return self._sim_to_selected(ev)
        if key == pygame.K_x:
            if st.clear_scheduled_card(st.season_year, int(ev["week"]), str(ev["show_id"])):
                return "stay", None
            return "move", None
        return "", None

    def _open_selected_card(self, ev: dict[str, Any]) -> tuple[str, dict[str, Any] | None]:
        st = self.state
        status, _ = self._event_status(ev)
        if status == "PAST":
            st.last_banner = "SHOW ALREADY COMPLETED — VIEW FULL RESULTS ON THE HISTORY TAB"
            return "move", None
        if status == "TODAY":
            st.close_prebooking(save=False)
            return "open_card", None
        card = st.open_prebooking(st.season_year, int(ev["week"]), str(ev["show_id"]))
        if card is not None:
            return "open_card", None
        return "move", None

    def _sim_to_selected(self, ev: dict[str, Any]) -> tuple[str, dict[str, Any] | None]:
        st = self.state
        status, _ = self._event_status(ev)
        if status in ("PAST", "TODAY"):
            st.last_banner = "SELECT A FUTURE SHOW TO SIMULATE TO THAT DATE"
            return "move", None
        wk, sid = int(ev["week"]), str(ev["show_id"])
        key = schedule_key(st.season_year, wk, sid)
        steps = count_events_until(
            st.show_defs, st.season_year, st.season_week, st.week_event_idx,
            st.season_year, wk, sid, season_weeks=st.season_weeks,
        )
        if steps > 4 and self.sim_armed_key != key:
            self.sim_armed_key = key
            sd = show_def(st.show_defs, sid)
            nm = sd["name"] if sd else sid
            st.last_banner = f"PRESS [S] / CLICK AGAIN TO SIM {steps} SHOWS TO {week_label(wk)} • {nm}"
            return "move", None
        self.sim_armed_key = ""
        st.sim_to_date(st.season_year, wk, sid)
        self.jump_to_today()
        return "stay", None

    def handle_mouse(self, etype: int, pos: tuple[int, int], button: int = 0, wheel: int = 0) -> tuple[str, dict[str, Any] | None]:
        self.hover_pos = (int(pos[0]), int(pos[1]))
        if etype == pygame.MOUSEWHEEL and wheel:
            return self.handle_key(pygame.K_q if wheel > 0 else pygame.K_e)
        if etype != pygame.MOUSEBUTTONDOWN or button != 1:
            return "", None
        for rect, kind, data in reversed(self._hits):
            if rect.collidepoint(pos):
                return self._activate_hit(kind, data)
        return "", None

    def _activate_hit(self, kind: str, data: Any) -> tuple[str, dict[str, Any] | None]:
        if kind == "month":
            self.month = int(data)
            self.selected_idx = 0
            self.sim_armed_key = ""
            return "move", None
        if kind == "ev":
            self.selected_idx = int(data)
            self.sim_armed_key = ""
            return "move", None
        if kind == "key":
            return self.handle_key(int(data))
        return "", None

    # ------------------------------------------------------------------ drawing

    def _hit(self, rect: pygame.Rect, kind: str, data: Any = None) -> None:
        self._hits.append((pygame.Rect(rect), kind, data))

    def _hovered(self, rect: pygame.Rect) -> bool:
        return rect.collidepoint(self.hover_pos)

    def draw(self, surf: pygame.Surface, accent) -> None:
        st = self.state
        self._hits = []
        cur_month = month_of_week(st.season_week)

        # 12-month bar
        mw = (WINDOW_W - 48 - 11 * 6) // 12
        for m in range(1, 13):
            r = pygame.Rect(24 + (m - 1) * (mw + 6), 110, mw, 28)
            on = m == self.month
            hov = self._hovered(r)
            if on:
                draw_slant(surf, r, THEME["select"], 8)
                pygame.draw.rect(surf, accent, (r.x + 6, r.bottom - 3, r.w - 12, 3))
            else:
                draw_slant(surf, r, (46, 48, 60) if hov else (0, 0, 0), 8, alpha=230 if hov else 150)
                draw_slant(surf, r, THEME["live"] if m == cur_month else THEME["border"], 8, width=1)
            lbl = MONTHS[m - 1]
            t = font(12).render(lbl, True, (20, 20, 26) if on else (THEME["live"] if m == cur_month else THEME["text"]))
            surf.blit(t, t.get_rect(center=r.center))
            if m == cur_month and not on:
                pygame.draw.circle(surf, THEME["live"], (r.right - 9, r.y + 7), 3)
            self._hit(r, "month", m)

        # Left panel: 4-week x 7-day grid
        gp = pygame.Rect(24, 146, 804, 510)
        draw_panel(surf, gp, radius=10)
        surf.blit(display_font(22).render(f"YEAR {st.season_year}  —  {MONTH_NAMES[self.month - 1]}".upper(), True, THEME["text"]), (gp.x + 14, gp.y + 8))
        # Legend on right of header
        leg_x = gp.right - 360
        for col, ltxt in ((THEME["live"], "TODAY"), (THEME["gold"], "PPV"), ((92, 214, 255), "PRE-BOOKED"), ((100, 140, 110), "DONE")):
            pygame.draw.circle(surf, col, (leg_x, gp.y + 20), 4)
            lt = font(10).render(ltxt, True, THEME["dim"])
            surf.blit(lt, (leg_x + 8, gp.y + 13))
            leg_x += lt.get_width() + 26

        # Weekday headers
        wk_margin = 52
        col_w = (gp.w - wk_margin - 20 - 6 * 5) // 7
        hdr_y = gp.y + 40
        for d in range(7):
            cx = gp.x + wk_margin + 10 + d * (col_w + 5)
            ht = font(11).render(WEEKDAYS[d], True, THEME["gold"] if d == 6 else THEME["dim"])
            surf.blit(ht, (cx + col_w // 2 - ht.get_width() // 2, hdr_y))

        # Build event index lookup so every pill maps directly to month_events()
        evs = self.month_events()
        ev_idx_map = {(e["week"], e["show_id"]): i for i, e in enumerate(evs)}
        start_wk = (self.month - 1) * WEEKS_PER_MONTH + 1
        row_h = 104
        for wr in range(WEEKS_PER_MONTH):
            wk = start_wk + wr
            ry = gp.y + 60 + wr * (row_h + 6)
            is_cur_wk = wk == st.season_week
            wlbl = font(11).render(f"WK {wk}", True, THEME["live"] if is_cur_wk else THEME["dim"])
            surf.blit(wlbl, (gp.x + 10, ry + 12))
            surf.blit(font(9).render(f"M{self.month}W{wr + 1}", True, THEME["faint"]), (gp.x + 12, ry + 28))
            wk_evs = events_for_week(st.show_defs, wk)
            for d in range(7):
                cx = gp.x + wk_margin + 10 + d * (col_w + 5)
                cell = pygame.Rect(cx, ry, col_w, row_h)
                pygame.draw.rect(surf, (26, 27, 34) if is_cur_wk else (13, 16, 26), cell)
                pygame.draw.rect(surf, (72, 74, 90) if is_cur_wk else (38, 40, 50), cell, 1)
                day_evs = [e for e in wk_evs if int(e["weekday"]) == d]
                if not day_evs:
                    continue
                pill_h = min(44, (cell.h - 8 - 4 * (len(day_evs) - 1)) // len(day_evs))
                for di, ev in enumerate(day_evs):
                    ei = ev_idx_map.get((wk, ev["show_id"]), 0)
                    pr = pygame.Rect(cell.x + 4, cell.y + 4 + di * (pill_h + 4), cell.w - 8, pill_h)
                    sd = show_def(st.show_defs, ev["show_id"]) or {"name": ev["show_id"], "brands": []}
                    status, hist = self._event_status(ev)
                    sel = ei == self.selected_idx
                    hov = self._hovered(pr)
                    is_ppv = bool(ev["is_ppv"])
                    bcol = THEME["gold"] if is_ppv else st.brand_colour(sd["brands"][0] if sd.get("brands") else "WWF")
                    if status == "PAST":
                        bg = (18, 26, 24) if not sel else (30, 44, 38)
                    elif status == "TODAY":
                        bg = (28, 52, 42)
                    elif status == "PREBOOKED":
                        bg = (24, 42, 62)
                    else:
                        bg = tuple(min(255, int(c * (0.34 if (sel or hov) else 0.18)) + 12) for c in bcol)
                    bd = THEME["select"] if sel else (THEME["live"] if status == "TODAY" else ((92, 214, 255) if status == "PREBOOKED" else bcol))
                    pygame.draw.rect(surf, bg, pr)
                    pygame.draw.rect(surf, bd, pr, 2 if (sel or status in ("TODAY", "PREBOOKED")) else 1)
                    short_nm = str(sd["name"]).replace("MONDAY NIGHT ", "").replace("MONDAY ", "").replace("THURSDAY ", "").replace("WWF ", "")
                    surf.blit(render_fit(font(10), short_nm, THEME["text"] if status != "PAST" else THEME["dim"], pr.w - 8), (pr.x + 4, pr.y + 3))
                    if pill_h >= 30:
                        if status == "TODAY":
                            sub, scol = "• TONIGHT", THEME["live"]
                        elif status == "PAST":
                            sub, scol = (f"DONE {float(hist.get('rating', 0)):.1f}/5" if hist else "DONE"), (120, 200, 148)
                        elif status == "PREBOOKED":
                            sub, scol = "PRE-BOOKED", (92, 214, 255)
                        else:
                            sub, scol = ("PPV" if is_ppv else "/".join(st.brand_short(b) for b in sd.get("brands", []))), bcol
                        surf.blit(render_fit(font(9), sub, scol, pr.w - 8), (pr.x + 4, pr.y + 18))
                    self._hit(pr, "ev", ei)

        # Right panel: Selected event inspector
        ip = pygame.Rect(gp.right + 14, 146, WINDOW_W - 48 - gp.w - 14, 510)
        draw_panel(surf, ip, radius=10)
        ev = self.selected_event()
        if ev is not None:
            sd = show_def(st.show_defs, ev["show_id"]) or {"name": ev["show_id"], "brands": [], "arena": "CLASSIC WWF", "match_slots": 5}
            status, hist = self._event_status(ev)
            wk, sid = int(ev["week"]), str(ev["show_id"])
            is_ppv = bool(ev["is_ppv"])
            bcol = THEME["gold"] if is_ppv else st.brand_colour(sd["brands"][0] if sd.get("brands") else "WWF")
            pygame.draw.rect(surf, bcol, (ip.x + 1, ip.y + 1, ip.w - 2, 6))
            surf.blit(render_fit(display_font(24), str(sd["name"]).upper(), THEME["text"], ip.w - 28), (ip.x + 14, ip.y + 14))
            dline = f"YEAR {st.season_year}  •  {week_label(wk)}  •  {WEEKDAYS[int(ev['weekday'])]}  •  {'PPV' if is_ppv else 'WEEKLY TV'}"
            surf.blit(render_fit(font(11), dline, THEME["dim"], ip.w - 28), (ip.x + 14, ip.y + 46))
            bline = f"BRAND: {' + '.join(st.brand_short(b) for b in sd.get('brands', []))}   •   ARENA: {sd.get('arena', '')}"
            surf.blit(render_fit(font(11), bline, THEME["text"], ip.w - 28), (ip.x + 14, ip.y + 64))

            # Status chip
            steps = count_events_until(
                st.show_defs, st.season_year, st.season_week, st.week_event_idx,
                st.season_year, wk, sid, season_weeks=st.season_weeks,
            )
            if status == "TODAY":
                st_txt, st_col = "TONIGHT'S SHOW — READY TO BOOK / PLAY", THEME["live"]
            elif status == "PAST":
                st_txt = f"COMPLETED • {float(hist.get('rating', 0)):.2f}/5 • {hist.get('audience', '')}" if hist else "COMPLETED"
                st_col = (130, 210, 155)
            elif status == "PREBOOKED":
                st_txt, st_col = f"PRE-BOOKED CARD ({steps} SHOWS AWAY)", (92, 214, 255)
            else:
                st_txt, st_col = f"UPCOMING SHOW ({steps} SHOWS AWAY)", THEME["gold"]
            sr_r = pygame.Rect(ip.x + 14, ip.y + 88, ip.w - 28, 28)
            pygame.draw.rect(surf, (18, 24, 38), sr_r)
            pygame.draw.rect(surf, st_col, sr_r, 1)
            surf.blit(render_fit(font(11), st_txt, st_col, sr_r.w - 14), (sr_r.x + 8, sr_r.y + 7))

            # Card preview box
            py = ip.y + 128
            if status == "TODAY":
                surf.blit(font(12).render(f"TONIGHT'S CARD ({len(st.show.get('matches', []))} BOUTS)", True, accent), (ip.x + 14, py))
                py += 22
                for i, m in enumerate(st.show.get("matches", [])[:7]):
                    line = f"#{i + 1} {m['match_mode']}: " + " vs ".join(_wname(w) for w in m["roster_ids"][:2])
                    if m.get("title"):
                        line += f" [{m['title']}]"
                    surf.blit(render_fit(font(11), line, THEME["live"] if m.get("completed") else THEME["text"], ip.w - 28), (ip.x + 14, py))
                    py += 22
            elif status == "PREBOOKED":
                card = st.scheduled_cards.get(schedule_key(st.season_year, wk, sid), {})
                surf.blit(font(12).render(f"YOUR PRE-BOOKED CARD ({len(card.get('matches', []))} BOUTS)", True, (92, 214, 255)), (ip.x + 14, py))
                py += 22
                for i, m in enumerate(card.get("matches", [])[:7]):
                    line = f"#{i + 1} {m['match_mode']}: " + " vs ".join(_wname(w) for w in m["roster_ids"][:2])
                    if m.get("title"):
                        line += f" [{m['title']}]"
                    surf.blit(render_fit(font(11), line, THEME["text"], ip.w - 28), (ip.x + 14, py))
                    py += 22
            elif status == "PAST":
                surf.blit(font(12).render("RECORDED RESULTS", True, (130, 210, 155)), (ip.x + 14, py))
                py += 22
                results = hist.get("results", []) if hist else []
                if not results:
                    surf.blit(font(11).render("Archived earlier in the season.", True, THEME["dim"]), (ip.x + 14, py))
                for res in results[:8]:
                    surf.blit(render_fit(font(11), f"• {res}", THEME["text"], ip.w - 28), (ip.x + 14, py))
                    py += 20
            else:
                surf.blit(font(12).render("UPCOMING BROADCAST", True, THEME["gold"]), (ip.x + 14, py))
                py += 24
                surf.blit(render_fit(font(11), f"Scheduled for {sd.get('match_slots', 5)} bouts featuring {' & '.join(st.brand_short(b) for b in sd.get('brands', []))}.", THEME["text"], ip.w - 28), (ip.x + 14, py))
                py += 24
                surf.blit(render_fit(font(11), "Press [ENTER] to pre-book this card in advance,", THEME["dim"], ip.w - 28), (ip.x + 14, py))
                py += 18
                surf.blit(render_fit(font(11), "or press [S] to simulate straight to this show!", THEME["dim"], ip.w - 28), (ip.x + 14, py))
                rw = st.active_rumble_ticket(for_year=st.season_year)
                if rw is not None and (str(sid).upper() == "MANIA" or "WRESTLEMANIA" in str(sd.get("name", "")).upper()):
                    py += 30
                    belt_k = str(rw.get("target_belt", "WORLD"))
                    champ_s = " & ".join(_wname(w) for w in st.champion_of(belt_k)) or "CHAMPION"
                    surf.blit(font(11).render("LOCKED WRESTLEMANIA MAIN EVENT:", True, THEME["gold"]), (ip.x + 14, py))
                    py += 18
                    surf.blit(render_fit(font(12), f"{champ_s} vs {rw.get('winner_name', '')} ({belt_k} TITLE)", THEME["live"], ip.w - 28), (ip.x + 14, py))

            # Inspector action buttons at bottom of right panel
            by = ip.bottom - 120
            if status != "PAST":
                b_lbl = "OPEN TONIGHT'S CARD [ENTER]" if status == "TODAY" else ("EDIT PRE-BOOKED CARD [ENTER]" if status == "PREBOOKED" else "PRE-BOOK FUTURE CARD [ENTER]")
                br = pygame.Rect(ip.x + 14, by, ip.w - 28, 34)
                b_hov = self._hovered(br)
                draw_slant(surf, br, THEME["select"] if b_hov else bcol, 10)
                if b_hov:
                    draw_slant(surf, pygame.Rect(br.x, br.y, 18, br.h), bcol, 10)
                bt = font(12).render(b_lbl, True, THEME["select_text"] if (b_hov or sum(bcol) > 520) else (255, 255, 255))
                surf.blit(bt, bt.get_rect(center=br.center))
                self._hit(br, "key", pygame.K_RETURN)
                by += 40
            if status in ("FUTURE", "PREBOOKED"):
                armed = self.sim_armed_key == schedule_key(st.season_year, wk, sid)
                sr_b = pygame.Rect(ip.x + 14, by, ip.w - 28, 34)
                draw_slant(surf, sr_b, (100, 62, 20) if armed else ((46, 48, 60) if self._hovered(sr_b) else (26, 27, 34)), 10)
                draw_slant(surf, sr_b, THEME["gold"] if armed else THEME["border"], 10, width=1)
                st_b = font(12).render(f"CONFIRM SIM {steps} SHOWS [S]" if armed else f"SIM TO THIS DATE ({steps} SHOWS) [S]", True, THEME["gold"] if armed else THEME["text"])
                surf.blit(st_b, st_b.get_rect(center=sr_b.center))
                self._hit(sr_b, "key", pygame.K_s)
                by += 40
            if status == "PREBOOKED":
                cr_b = pygame.Rect(ip.x + 14, by, ip.w - 28, 28)
                draw_slant(surf, cr_b, (60, 18, 24) if self._hovered(cr_b) else (28, 14, 18), 10)
                draw_slant(surf, cr_b, THEME["danger"], 10, width=1)
                ct = font(11).render("CLEAR PRE-BOOKED CARD [X]", True, THEME["text"])
                surf.blit(ct, ct.get_rect(center=cr_b.center))
                self._hit(cr_b, "key", pygame.K_x)

        self._draw_bottom_buttons(surf, [
            ("PREV MONTH", "Q", pygame.K_q, False),
            ("NEXT MONTH", "E", pygame.K_e, False),
            ("JUMP TO TODAY", "T", pygame.K_t, False),
            ("BOOK / EDIT CARD", "ENTER", pygame.K_RETURN, True),
            ("SIM TO DATE", "S", pygame.K_s, True),
            ("CLEAR PRE-BOOK", "X", pygame.K_x, False),
        ], accent)

    def _draw_bottom_buttons(self, surf: pygame.Surface, buttons: list[tuple[str, str, int, bool]], accent) -> None:
        y = WINDOW_H - 48
        gap = 8
        n = max(1, len(buttons))
        w = (WINDOW_W - 48 - gap * (n - 1)) // n
        for i, (label, hint, keycode, primary) in enumerate(buttons):
            r = pygame.Rect(24 + i * (w + gap), y, w, 40)
            hov = self._hovered(r)
            if hov:
                draw_slant(surf, r, THEME["select"], 8)
                draw_slant(surf, pygame.Rect(r.x, r.y, 14, r.h), accent, 8)
                lc, hc = THEME["select_text"], (70, 72, 84)
            elif primary:
                draw_slant(surf, r, tuple(int(c * 0.55) for c in accent), 8)
                draw_slant(surf, r, accent, 8, width=1)
                lc, hc = (255, 255, 255), (232, 232, 240)
            else:
                draw_slant(surf, r, (24, 25, 32), 8, alpha=235)
                draw_slant(surf, r, (62, 64, 78), 8, width=1)
                lc, hc = THEME["text"], THEME["dim"]
            lt = render_fit(font(12), label.upper(), lc, r.w - 18)
            surf.blit(lt, (r.centerx - lt.get_width() // 2, r.y + 5))
            ht = render_fit(font(10), hint, hc, r.w - 18)
            surf.blit(ht, (r.centerx - ht.get_width() // 2, r.y + 22))
            self._hit(r, "key", keycode)
