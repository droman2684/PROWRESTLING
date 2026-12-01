"""Universe 2.0 Step 7: Universe Hub (left list + live preview).

Modern 2K-style Universe command center built on `ui_kit`:
  - `draw_page_header` with breadcrumbs ("HOME › UNIVERSE") and live status chips
  - `VerticalList` on the left wiring every Universe section:
      1. Tonight's Show (Card)
      2. 48-Week Calendar
      3. Brands, Draft & Trades
      4. Show Editor
      5. Rankings & Titles
      6. History & Ledger
      7. Universe Presets
  - Live Preview panel on the right reflecting the highlighted section in real time
  - `draw_prompt_bar` at the bottom following the active input device
"""

from __future__ import annotations

from typing import Any

import pygame

from career_mode import draw_championship_belt
from roster import ROSTER, ROSTER_BY_ID
from ui_kit import (
    MARGIN_X,
    THEME,
    Transition,
    VerticalList,
    display_font,
    draw_backdrop,
    draw_page_header,
    draw_select_bar,
    draw_slant,
    draw_panel,
    draw_prompt_bar,
    font,
    render_fit,
    wrap_text,
)
from universe_model import (
    MONTHS,
    PRESETS,
    PRESET_ORDER,
    WEEKDAYS,
    build_season_calendar,
    count_events_until,
    month_of_week,
    show_def,
    week_label,
)

WINDOW_W, WINDOW_H = 1280, 720


def _wname(wid: str) -> str:
    return str(ROSTER_BY_ID[wid]["name"]) if wid in ROSTER_BY_ID else wid.upper()


class UniverseHubView:
    """Left-list + live-preview hub wiring every Universe 2.0 section."""

    def __init__(self, state, mini_portraits: dict[str, pygame.Surface]) -> None:
        self.state = state
        self._mini = mini_portraits
        self.vlist = VerticalList([], pygame.Rect(MARGIN_X, 98, 354, 560), row_h=74)
        self.fade = Transition()
        self.hover_pos: tuple[int, int] = (-1, -1)
        self._hits: list[tuple[pygame.Rect, str, Any]] = []
        self.preset_armed: str = ""
        self._refresh_items()

    def open(self) -> None:
        self._refresh_items()
        self.preset_armed = ""
        self.fade.start()

    def _next_ppv_summary(self) -> tuple[str, int]:
        st = self.state
        cal = build_season_calendar(st.show_defs, season_weeks=st.season_weeks)
        ppvs = [e for e in cal if e["is_ppv"]]
        for ev in ppvs:
            if int(ev["week"]) >= st.season_week:
                steps = count_events_until(
                    st.show_defs, st.season_year, st.season_week, st.week_event_idx,
                    st.season_year, int(ev["week"]), str(ev["show_id"]), season_weeks=st.season_weeks,
                )
                sd = show_def(st.show_defs, ev["show_id"])
                return (f"{sd['name']} ({week_label(ev['week'])})" if sd else ev["show_id"], steps)
        if ppvs:
            sd = show_def(st.show_defs, ppvs[0]["show_id"])
            return (f"{sd['name']} (NEXT YEAR)" if sd else ppvs[0]["show_id"], 0)
        return ("NO PPV SCHEDULED", 0)

    def _refresh_items(self) -> None:
        st = self.state
        sh = st.show or {}
        wd = WEEKDAYS[int(sh.get("weekday", 0)) % 7]
        next_ppv, steps = self._next_ppv_summary()
        b_counts = "  •  ".join(f"{st.brand_short(b['id'])} {len(st.brand_roster(b['id']))}" for b in st.brands[:3])
        n_w = sum(1 for s in st.show_defs if s.get("type") != "ppv")
        n_p = sum(1 for s in st.show_defs if s.get("type") == "ppv")
        preset_lbl = PRESETS.get(st.preset, {}).get("label", st.preset)
        items = [
            ("CARD", "TONIGHT'S SHOW", f"{sh.get('name', 'SHOW')}  •  {week_label(st.season_week)} {wd}"),
            ("CALENDAR", "48-WEEK CALENDAR", f"NEXT PPV: {next_ppv}" + (f" ({steps})" if steps else "")),
            ("BRANDS", "BRANDS, DRAFT & TRADES", b_counts or "MANAGE ROSTERS"),
            ("SHOWS", "SHOW EDITOR", f"{n_w} WEEKLY TV  •  {n_p} PPVS"),
            ("RANKINGS", "RANKINGS & TITLES", f"{len(st.active_belts)} ACTIVE CHAMPIONSHIPS"),
            ("HISTORY", "HISTORY & LEDGER", f"{len(st.history)} SHOWS  •  {len(st.title_history)} REIGNS"),
            ("PRESETS", "UNIVERSE PRESETS", f"ACTIVE: {preset_lbl}"),
        ]
        keep = self.vlist.cursor
        self.vlist.items = items
        self.vlist.cursor = max(0, min(len(items) - 1, keep))

    def current_section(self) -> str:
        return self.vlist.current()

    # ------------------------------------------------------------------ input

    def handle_key(self, key: int) -> tuple[str, Any]:
        """Returns (action, data): 'open_view' / 'move' / 'stay' / 'back' / ''."""
        self._refresh_items()
        if key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            return "back", None
        if key in (pygame.K_UP, pygame.K_w):
            self.vlist.move(-1)
            self.preset_armed = ""
            return "move", None
        if key in (pygame.K_DOWN, pygame.K_s):
            self.vlist.move(+1)
            self.preset_armed = ""
            return "move", None
        if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
            sec = self.current_section()
            if sec == "PRESETS":
                return "open_view", ("BRANDS", "MANAGE")
            return "open_view", (sec, None)
        return "", None

    def handle_mouse(self, etype: int, pos: tuple[int, int], button: int = 0, wheel: int = 0) -> tuple[str, Any]:
        self.hover_pos = (int(pos[0]), int(pos[1]))
        self._refresh_items()
        if etype == pygame.MOUSEWHEEL and wheel:
            return self.handle_key(pygame.K_UP if wheel > 0 else pygame.K_DOWN)
        if etype == pygame.MOUSEMOTION:
            hit_i = self.vlist.hit(pos)
            if hit_i is not None and hit_i != self.vlist.cursor:
                self.vlist.cursor = hit_i
                self.preset_armed = ""
                return "move", None
            return "", None
        if etype != pygame.MOUSEBUTTONDOWN or button != 1:
            return "", None
        hit_i = self.vlist.hit(pos)
        if hit_i is not None:
            self.vlist.cursor = hit_i
            sec = self.current_section()
            if sec == "PRESETS":
                return "open_view", ("BRANDS", "MANAGE")
            return "open_view", (sec, None)
        for rect, kind, data in reversed(self._hits):
            if rect.collidepoint(pos):
                if kind == "open_view":
                    return "open_view", data
                if kind == "preset":
                    pkey = str(data)
                    if self.preset_armed != pkey:
                        self.preset_armed = pkey
                        self.state.last_banner = f"CLICK {PRESETS[pkey]['label']} AGAIN TO APPLY PRESET"
                        return "move", None
                    self.preset_armed = ""
                    self.state.apply_brand_preset(pkey, reseed_rosters=True)
                    self._refresh_items()
                    return "stay", None
                if kind == "prompt":
                    if data == "back":
                        return "back", None
                    if data == "confirm":
                        return self.handle_key(pygame.K_RETURN)
        return "", None

    def update(self, dt: float) -> None:
        self.fade.update(dt)

    # ------------------------------------------------------------------ drawing

    def _hit(self, rect: pygame.Rect, kind: str, data: Any = None) -> None:
        self._hits.append((pygame.Rect(rect), kind, data))

    def _hovered(self, rect: pygame.Rect) -> bool:
        return rect.collidepoint(self.hover_pos)

    def _portrait(self, surf: pygame.Surface, wid: str, x: int, y: int) -> None:
        if wid in self._mini:
            surf.blit(self._mini[wid], (x, y))
        else:
            pygame.draw.rect(surf, (40, 41, 50), (x, y, 34, 34))
        pygame.draw.rect(surf, ROSTER_BY_ID.get(wid, ROSTER[0])["color"], (x, y, 34, 34), 1)

    def draw(self, surf: pygame.Surface, accent) -> None:
        st = self.state
        self._hits = []
        self._refresh_items()
        draw_backdrop(surf, accent, 0.0, reduced=True)
        preset_lbl = PRESETS.get(st.preset, {}).get("label", st.preset)
        chips = [
            (f"PRESTIGE {st.prestige}", THEME["gold"]),
            (f"YEAR {st.season_year} • {week_label(st.season_week)}", THEME["live"]),
            (preset_lbl, accent),
        ]
        draw_page_header(surf, "UNIVERSE HUB", ["HOME", "UNIVERSE"], accent, chips=chips)
        self.vlist.draw(surf, accent, hover_pos=self.hover_pos)

        # Right live preview panel
        pr = pygame.Rect(416, 98, WINDOW_W - 416 - MARGIN_X, 560)
        draw_panel(surf, pr, accent=THEME["border"], radius=12)
        sec = self.current_section()
        if sec == "CARD":
            self._preview_card(surf, pr, accent)
        elif sec == "CALENDAR":
            self._preview_calendar(surf, pr, accent)
        elif sec == "BRANDS":
            self._preview_brands(surf, pr, accent)
        elif sec == "SHOWS":
            self._preview_shows(surf, pr, accent)
        elif sec == "RANKINGS":
            self._preview_rankings(surf, pr, accent)
        elif sec == "HISTORY":
            self._preview_history(surf, pr, accent)
        else:
            self._preview_presets(surf, pr, accent)

        p_hits = draw_prompt_bar(
            surf,
            [("confirm", "OPEN"), ("move", "BROWSE"), ("back", "HOME")],
            right_text=f"TAB: JUMP TO BOOKING DESK  •  {len(st.scheduled_cards)} PRE-BOOKED CARD(S)",
        )
        for r, act in p_hits:
            self._hit(r, "prompt", act)
        self.fade.draw(surf)

    def _draw_cta(self, surf: pygame.Surface, pr: pygame.Rect, label: str, accent, target: tuple[str, Any]) -> None:
        br = pygame.Rect(pr.x + 24, pr.bottom - 58, pr.w - 48, 40)
        hov = self._hovered(br)
        if hov:
            draw_slant(surf, br, THEME["select"], 12)
            draw_slant(surf, pygame.Rect(br.x, br.y, 20, br.h), accent, 12)
        else:
            draw_slant(surf, br, accent, 12)
        bt = font(14).render(label.upper(), True, THEME["select_text"] if hov else (255, 255, 255))
        surf.blit(bt, bt.get_rect(center=br.center))
        self._hit(br, "open_view", target)

    def _preview_card(self, surf: pygame.Surface, pr: pygame.Rect, accent) -> None:
        st = self.state
        sh = st.show or {}
        brands = sh.get("brands", [])
        bcol = THEME["gold"] if sh.get("is_ppv") else st.brand_colour(brands[0] if brands else "WWF")
        pygame.draw.rect(surf, bcol, (pr.x + 1, pr.y + 1, pr.w - 2, 6))
        surf.blit(render_fit(display_font(32), str(sh.get("name", "TONIGHT'S SHOW")).upper(), THEME["text"], pr.w - 48), (pr.x + 24, pr.y + 18))
        wd = WEEKDAYS[int(sh.get("weekday", 0)) % 7]
        meta = f"YEAR {st.season_year}  •  {week_label(st.season_week)} ({wd})  •  {'PAY-PER-VIEW' if sh.get('is_ppv') else 'WEEKLY TV'}  •  ARENA: {sh.get('arena', '')}"
        surf.blit(render_fit(font(12), meta, THEME["dim"], pr.w - 48), (pr.x + 24, pr.y + 58))
        b_s = " + ".join(st.brand_short(b) for b in brands)
        surf.blit(font(12).render(f"HOST BRAND: {b_s}   •   {len(sh.get('matches', []))} BOUTS BOOKED", True, THEME["text"]), (pr.x + 24, pr.y + 80))

        y = pr.y + 112
        matches = sh.get("matches", [])
        for i, m in enumerate(matches[:6]):
            mr = pygame.Rect(pr.x + 24, y, pr.w - 48, 56)
            done = bool(m.get("completed"))
            pygame.draw.rect(surf, (18, 30, 28) if done else (16, 16, 21), mr)
            pygame.draw.rect(surf, THEME["live"] if done else THEME["border"], mr, 1)
            for fi, wid in enumerate(m.get("roster_ids", [])[:4]):
                self._portrait(surf, wid, mr.x + 8 + fi * 38, mr.y + 11)
            tx = mr.x + 170
            names = " vs ".join(_wname(w) for w in m.get("roster_ids", [])[:2])
            if len(m.get("roster_ids", [])) > 2:
                names += f" (+{len(m['roster_ids']) - 2})"
            surf.blit(render_fit(font(14), names, THEME["text"], mr.w - 280), (tx, mr.y + 8))
            sub = f"{m.get('slot_label', '')}  •  {m.get('match_mode', '')}" + (f"  •  {m['title']} TITLE" if m.get("title") else "")
            surf.blit(render_fit(font(11), sub, THEME["gold"] if m.get("title") else THEME["dim"], mr.w - 280), (tx, mr.y + 30))
            st_lbl = f"{float(m.get('stars', 0)):.2f}/5" if done else str(m.get("control", "SIM"))
            st_t = font(12).render(st_lbl, True, THEME["live"] if done else THEME["dim"])
            surf.blit(st_t, (mr.right - st_t.get_width() - 14, mr.y + 20))
            y += 62
        self._draw_cta(surf, pr, "OPEN TONIGHT'S BOOKING DESK  [ENTER]", bcol, ("CARD", None))

    def _preview_calendar(self, surf: pygame.Surface, pr: pygame.Rect, accent) -> None:
        st = self.state
        cur_m = month_of_week(st.season_week)
        surf.blit(display_font(30).render(f"48-WEEK SEASON CALENDAR — YEAR {st.season_year}", True, THEME["text"]), (pr.x + 24, pr.y + 18))
        next_ppv, steps = self._next_ppv_summary()
        rw = st.active_rumble_ticket()
        sub_cal = f"NEXT PPV: {next_ppv}  ({steps} SHOWS AWAY)   •   PRE-BOOKED: {len(st.scheduled_cards)}"
        if rw is not None:
            sub_cal = f"WRESTLEMANIA TICKET: {rw.get('winner_name', '')} ({rw.get('target_belt', 'WORLD')} TITLE)  •  NEXT PPV: {next_ppv}"
        surf.blit(render_fit(font(13), sub_cal, THEME["gold"], pr.w - 48), (pr.x + 24, pr.y + 60))
        # 12-month PPV roadmap (3x4 grid)
        cal = build_season_calendar(st.show_defs, season_weeks=st.season_weeks)
        ppv_by_month: dict[int, list[dict[str, Any]]] = {m: [] for m in range(1, 13)}
        for ev in cal:
            if ev["is_ppv"]:
                ppv_by_month[month_of_week(ev["week"])].append(ev)
        cw = (pr.w - 48 - 24) // 3
        ch = 84
        for m in range(1, 13):
            col_i, row_i = (m - 1) % 3, (m - 1) // 3
            r = pygame.Rect(pr.x + 24 + col_i * (cw + 12), pr.y + 100 + row_i * (ch + 10), cw, ch)
            is_now = m == cur_m
            pygame.draw.rect(surf, THEME["panel_hi"] if is_now else (16, 16, 21), r)
            pygame.draw.rect(surf, THEME["live"] if is_now else THEME["border"], r, 2 if is_now else 1)
            surf.blit(font(12).render(f"{MONTHS[m - 1]}" + ("  • NOW" if is_now else ""), True, THEME["live"] if is_now else THEME["dim"]), (r.x + 10, r.y + 8))
            evs = ppv_by_month[m]
            if evs:
                sd = show_def(st.show_defs, evs[0]["show_id"])
                nm = sd["name"] if sd else evs[0]["show_id"]
                bs = " / ".join(st.brand_short(b) for b in (sd.get("brands", []) if sd else []))
                surf.blit(render_fit(font(13), nm, THEME["gold"], r.w - 20), (r.x + 10, r.y + 30))
                surf.blit(render_fit(font(10), f"WK {evs[0]['week']} SUN  •  {bs}", THEME["dim"], r.w - 20), (r.x + 10, r.y + 52))
            else:
                surf.blit(font(11).render("No PPV scheduled", True, THEME["faint"]), (r.x + 10, r.y + 36))
        self._draw_cta(surf, pr, "OPEN FULL CALENDAR  (SIM TO DATE & PRE-BOOK CARDS)", accent, ("CALENDAR", None))

    def _preview_brands(self, surf: pygame.Surface, pr: pygame.Rect, accent) -> None:
        st = self.state
        surf.blit(display_font(30).render("BRANDS, DRAFT & TRADES", True, THEME["text"]), (pr.x + 24, pr.y + 18))
        surf.blit(font(12).render("Manage brand rosters, execute 1-for-1 trades, or run a full Snake Brand Draft.", True, THEME["dim"]), (pr.x + 24, pr.y + 58))
        n = max(1, len(st.brands))
        bw = (pr.w - 48 - 12 * (n - 1)) // n
        for bi, b in enumerate(st.brands):
            r = pygame.Rect(pr.x + 24 + bi * (bw + 12), pr.y + 94, bw, 330)
            bcol = st.brand_colour(b["id"])
            pygame.draw.rect(surf, (16, 16, 21), r)
            pygame.draw.rect(surf, bcol, r, 2)
            pygame.draw.rect(surf, bcol, (r.x + 1, r.y + 1, r.w - 2, 6))
            roster = sorted(st.brand_roster(b["id"]), key=lambda w: -int(st.wrestlers.get(w, {}).get("pop", 0)))
            surf.blit(render_fit(display_font(22), b["short"].upper(), bcol, r.w - 20), (r.x + 12, r.y + 14))
            surf.blit(render_fit(font(11), b["name"], THEME["dim"], r.w - 20), (r.x + 12, r.y + 42))
            surf.blit(font(12).render(f"{len(roster)} SUPERSTARS  •  {len(st.brand_shows(b['id']))} SHOWS", True, THEME["text"]), (r.x + 12, r.y + 64))
            for wi, wid in enumerate(roster[:5]):
                wy = r.y + 96 + wi * 44
                self._portrait(surf, wid, r.x + 12, wy)
                surf.blit(render_fit(font(12), _wname(wid), THEME["text"], r.w - 64), (r.x + 54, wy + 2))
                surf.blit(render_fit(font(10), f"{st.rank_label(wid)} • POP {st.wrestlers.get(wid, {}).get('pop', 0)}", THEME["dim"], r.w - 64), (r.x + 54, wy + 18))
        if st.trade_log:
            surf.blit(render_fit(font(12), f"LATEST TRANSACTION: {st.trade_log[-1].get('text', '')}", THEME["live"], pr.w - 48), (pr.x + 24, pr.y + 444))
        self._draw_cta(surf, pr, "OPEN BRANDS, DRAFT & TRADES  [ENTER]", accent, ("BRANDS", "ROSTERS"))

    def _preview_shows(self, surf: pygame.Surface, pr: pygame.Rect, accent) -> None:
        st = self.state
        surf.blit(display_font(30).render("WEEKLY SHOWS & PPV SCHEDULE", True, THEME["text"]), (pr.x + 24, pr.y + 18))
        weekly = sorted([s for s in st.show_defs if s.get("type") != "ppv"], key=lambda s: int(s.get("weekday", 0)))
        ppvs = sorted([s for s in st.show_defs if s.get("type") == "ppv"], key=lambda s: int(s.get("month", 1)))
        surf.blit(font(13).render(f"WEEKLY BROADCAST LINEUP ({len(weekly)})", True, THEME["text"]), (pr.x + 24, pr.y + 66))
        y = pr.y + 92
        for sd in weekly[:5]:
            r = pygame.Rect(pr.x + 24, y, pr.w - 48, 42)
            bcol = st.brand_colour(sd["brands"][0] if sd.get("brands") else "WWF")
            pygame.draw.rect(surf, (16, 16, 21), r)
            pygame.draw.rect(surf, bcol, (r.x + 2, r.y + 6, 5, r.h - 12))
            surf.blit(render_fit(font(14), sd["name"], THEME["text"], 280), (r.x + 16, r.y + 11))
            info = f"{WEEKDAYS[int(sd.get('weekday', 0))]}  •  {'+'.join(st.brand_short(b) for b in sd.get('brands', []))}  •  {sd.get('match_slots', 5)} BOUTS  •  {sd.get('arena', '')}"
            surf.blit(render_fit(font(11), info, THEME["dim"], r.w - 320), (r.x + 306, r.y + 13))
            y += 48
        surf.blit(font(13).render(f"MONTHLY PAY-PER-VIEWS ({len(ppvs)})", True, THEME["gold"]), (pr.x + 24, y + 8))
        py = y + 34
        for i, sd in enumerate(ppvs[:6]):
            col_i, row_i = i % 2, i // 2
            cw = (pr.w - 60) // 2
            r = pygame.Rect(pr.x + 24 + col_i * (cw + 12), py + row_i * 36, cw, 30)
            pygame.draw.rect(surf, (24, 25, 32), r)
            lbl = f"{MONTHS[max(0, min(11, int(sd.get('month', 1)) - 1))]}  •  {sd['name']} ({'+'.join(st.brand_short(b) for b in sd.get('brands', []))})"
            surf.blit(render_fit(font(11), lbl, THEME["gold"], r.w - 16), (r.x + 8, r.y + 7))
        self._draw_cta(surf, pr, "OPEN SHOW EDITOR  [ENTER]", accent, ("SHOWS", None))

    def _preview_rankings(self, surf: pygame.Surface, pr: pygame.Rect, accent) -> None:
        st = self.state
        surf.blit(display_font(30).render("CHAMPIONS & CONTENDERS", True, THEME["text"]), (pr.x + 24, pr.y + 18))
        y = pr.y + 68
        for belt in st.active_belts[:5]:
            r = pygame.Rect(pr.x + 24, y, pr.w - 48, 76)
            pygame.draw.rect(surf, (18, 20, 32), r)
            pygame.draw.rect(surf, (132, 108, 42), r, 1)
            draw_championship_belt(surf, pygame.Rect(r.x + 12, r.y + 16, 92, 42), belt, unlocked=True)
            ch = st.champions.get(belt, {})
            holder = " & ".join(_wname(w) for w in ch.get("holder", [])) or "VACANT"
            meta = st.title_meta(belt)
            surf.blit(render_fit(font(12), f"{meta['name']}  ({st.brand_short(meta.get('brand', 'WWF'))})", THEME["gold"], r.w - 140), (r.x + 118, r.y + 8))
            surf.blit(render_fit(font(17), holder, THEME["text"], r.w - 140), (r.x + 118, r.y + 26))
            cont = (
                " & ".join(_wname(w) for w in st.tag_rankings[0])
                if belt == "TAG" and st.tag_rankings else
                (_wname(st.rankings[belt][0]) if st.rankings.get(belt) else "TBD")
            )
            info = f"SINCE Y{ch.get('since_year', 1)} W{ch.get('since_week', 1)}  •  {ch.get('defenses', 0)} DEFENSES  •  #1 CONTENDER: {cont}"
            surf.blit(render_fit(font(11), info, THEME["dim"], r.w - 140), (r.x + 118, r.y + 52))
            y += 84
        self._draw_cta(surf, pr, "OPEN RANKINGS & CHAMPIONSHIPS DESK  [ENTER]", THEME["gold"], ("RANKINGS", None))

    def _preview_history(self, surf: pygame.Surface, pr: pygame.Rect, accent) -> None:
        st = self.state
        surf.blit(display_font(30).render("UNIVERSE HISTORY & TITLE LEDGER", True, THEME["text"]), (pr.x + 24, pr.y + 18))
        surf.blit(font(13).render("RECENT BROADCASTS", True, THEME["text"]), (pr.x + 24, pr.y + 66))
        y = pr.y + 92
        if not st.history:
            surf.blit(font(13).render("No shows archived yet. Finish tonight's show to start your promotion's history!", True, THEME["dim"]), (pr.x + 24, y))
            y += 40
        for e in list(reversed(st.history))[:4]:
            r = pygame.Rect(pr.x + 24, y, pr.w - 48, 52)
            pygame.draw.rect(surf, (16, 16, 21), r)
            head = f"Y{e.get('year')} {week_label(e.get('week', 1))}  •  {e.get('name')}  •  {float(e.get('rating', 0)):.2f}/5  •  {e.get('audience', '')}"
            surf.blit(render_fit(font(13), head, THEME["gold"] if e.get("is_ppv") else THEME["text"], r.w - 20), (r.x + 10, r.y + 6))
            surf.blit(render_fit(font(11), f"MAIN EVENT: {e.get('main_event', '')}", THEME["dim"], r.w - 20), (r.x + 10, r.y + 28))
            y += 58
        surf.blit(font(13).render("RECENT TITLE CHANGES", True, THEME["gold"]), (pr.x + 24, pr.y + 340))
        ty = pr.y + 366
        for t in list(reversed(st.title_history))[:4]:
            line = f"Y{t.get('year')} W{t.get('week')}  •  {t.get('belt')} TITLE: {t.get('names')} ({t.get('how')})"
            surf.blit(render_fit(font(12), line, THEME["text"], pr.w - 48), (pr.x + 24, ty))
            ty += 24
        self._draw_cta(surf, pr, "OPEN FULL HISTORY LEDGER  [ENTER]", accent, ("HISTORY", None))

    def _preview_presets(self, surf: pygame.Surface, pr: pygame.Rect, accent) -> None:
        st = self.state
        surf.blit(display_font(30).render("UNIVERSE BRAND PRESETS", True, THEME["text"]), (pr.x + 24, pr.y + 18))
        surf.blit(font(12).render("Click any preset twice to apply its brand split, weekly TV shows and 12-PPV calendar.", True, THEME["dim"]), (pr.x + 24, pr.y + 58))
        y = pr.y + 96
        for pkey in PRESET_ORDER:
            p = PRESETS[pkey]
            r = pygame.Rect(pr.x + 24, y, pr.w - 48, 120)
            active_p = st.preset == pkey
            armed_p = self.preset_armed == pkey
            bd = THEME["gold"] if armed_p else (THEME["live"] if active_p else THEME["border"])
            pygame.draw.rect(surf, (44, 38, 20) if armed_p else (THEME["panel_hi"] if self._hovered(r) else (16, 16, 21)), r)
            pygame.draw.rect(surf, bd, r, 2 if (active_p or armed_p) else 1)
            surf.blit(display_font(22).render(p["label"].upper(), True, THEME["gold"] if armed_p else THEME["text"]), (r.x + 16, r.y + 12))
            badge = "CLICK AGAIN TO APPLY" if armed_p else ("ACTIVE" if active_p else "CLICK TO APPLY")
            bt = font(11).render(badge, True, THEME["gold"] if armed_p else (THEME["live"] if active_p else THEME["dim"]))
            surf.blit(bt, (r.right - bt.get_width() - 16, r.y + 18))
            surf.blit(font(12).render("BRANDS: " + "  •  ".join(p["brands"]) + f"    |    {len(p['show_defs'])} SCHEDULED SHOWS", True, accent), (r.x + 16, r.y + 46))
            for li, ln in enumerate(wrap_text(font(12), p["description"], r.w - 32, max_lines=2)):
                surf.blit(font(12).render(ln, True, THEME["dim"]), (r.x + 16, r.y + 72 + li * 18))
            self._hit(r, "preset", pkey)
            y += 132
        self._draw_cta(surf, pr, "MANAGE BRANDS & PRESETS  [ENTER]", accent, ("BRANDS", "MANAGE"))
