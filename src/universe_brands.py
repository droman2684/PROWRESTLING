"""Universe 2.0 Step 4: Brands, Draft & Trades workspace.

Three sub-modes hosted inside the Universe Booking Desk (or Universe Hub):
  - ROSTERS: side-by-side brand columns with direct reassignment (move) and 1-for-1 trades.
  - MANAGE:  create / edit / recolour / delete brands and switch universe presets
             (Monday Night War / WWF Only / Invasion).
  - DRAFT:   interactive Snake Brand Draft with On-The-Clock header, manual picks,
             AI auto-pick, auto-finish and commit.
"""

from __future__ import annotations

from typing import Any

import pygame

from roster import ROSTER, ROSTER_BY_ID
from ui_kit import THEME, display_font, draw_panel, draw_select_bar, draw_slant, font, render_fit
from universe_model import (
    BRAND_COLOURS,
    EXTRA_BRAND_TEMPLATES,
    PRESETS,
    PRESET_ORDER,
)

WINDOW_W, WINDOW_H = 1280, 720
SUBVIEWS: tuple[str, ...] = ("ROSTERS", "DRAFT", "MANAGE")

_ALIGN_COLORS: dict[str, tuple[int, int, int]] = {
    "face": (92, 214, 255),
    "heel": (244, 92, 82),
    "tweener": (248, 206, 56),
}


def _name(wid: str) -> str:
    return str(ROSTER_BY_ID[wid]["name"]) if wid in ROSTER_BY_ID else wid.upper()


class BrandsView:
    """Interactive Brands, Draft & Trades view embedded in BookingScreen."""

    def __init__(self, state, mini_portraits: dict[str, pygame.Surface]) -> None:
        self.state = state
        self._mini = mini_portraits
        self.subview: str = "ROSTERS"
        # ROSTERS state
        self.brand_col: int = 0
        self.row_cursor: int = 0
        self.trade_pick: str = ""  # superstar armed for 1-for-1 trade
        # MANAGE state
        self.manage_cursor: int = 0
        self.delete_armed: str = ""
        self.preset_armed: str = ""
        # DRAFT state
        self.draft_cursor: int = 0
        self._hits: list[tuple[pygame.Rect, str, Any]] = []
        self.hover_pos: tuple[int, int] = (-1, -1)

    def reset(self) -> None:
        self.trade_pick = ""
        self.delete_armed = ""
        self.preset_armed = ""
        self.brand_col = 0
        self.row_cursor = 0
        self.draft_cursor = 0
        if self.state.active_draft is not None:
            self.subview = "DRAFT"
        else:
            self.subview = "ROSTERS"

    # ------------------------------------------------------------------ data helpers

    def _brand_list(self, brand_id: str) -> list[str]:
        st = self.state
        wids = st.brand_roster(brand_id)
        return sorted(
            wids,
            key=lambda w: (0 if st.belts_held_by(w) else 1, -int(st.wrestlers.get(w, {}).get("pop", 0)), _name(w)),
        )

    def selected_brand_id(self) -> str:
        ids = self.state.brand_ids()
        if not ids:
            return "WWF"
        self.brand_col = max(0, min(len(ids) - 1, self.brand_col))
        return ids[self.brand_col]

    def selected_wrestler_id(self) -> str:
        lst = self._brand_list(self.selected_brand_id())
        if not lst:
            return ""
        self.row_cursor = max(0, min(len(lst) - 1, self.row_cursor))
        return lst[self.row_cursor]

    # ------------------------------------------------------------------ input

    def handle_key(self, key: int) -> tuple[str, dict[str, Any] | None]:
        if key == pygame.K_1:
            self.subview = "ROSTERS"
            self.delete_armed = self.preset_armed = ""
            return "move", None
        if key == pygame.K_2:
            self.subview = "DRAFT"
            if self.state.active_draft is None:
                self.state.start_draft()
            self.draft_cursor = 0
            return "move", None
        if key == pygame.K_3:
            self.subview = "MANAGE"
            self.trade_pick = ""
            return "move", None
        if self.subview == "ROSTERS":
            return self._handle_rosters_key(key)
        if self.subview == "DRAFT":
            return self._handle_draft_key(key)
        return self._handle_manage_key(key)

    def _handle_rosters_key(self, key: int) -> tuple[str, dict[str, Any] | None]:
        st = self.state
        ids = st.brand_ids()
        if not ids:
            return "", None
        self.brand_col = max(0, min(len(ids) - 1, self.brand_col))
        lst = self._brand_list(ids[self.brand_col])
        if key in (pygame.K_LEFT, pygame.K_a):
            self.brand_col = (self.brand_col - 1) % len(ids)
            self.row_cursor = 0
            return "move", None
        if key in (pygame.K_RIGHT, pygame.K_d):
            self.brand_col = (self.brand_col + 1) % len(ids)
            self.row_cursor = 0
            return "move", None
        if key in (pygame.K_UP, pygame.K_w):
            if lst:
                self.row_cursor = (self.row_cursor - 1) % len(lst)
            return "move", None
        if key in (pygame.K_DOWN, pygame.K_s):
            if lst:
                self.row_cursor = (self.row_cursor + 1) % len(lst)
            return "move", None
        wid = self.selected_wrestler_id()
        if key == pygame.K_m and wid and len(ids) >= 2:
            nxt = ids[(self.brand_col + 1) % len(ids)]
            st.assign_brand(wid, nxt)
            self.trade_pick = ""
            return "stay", None
        if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_t, pygame.K_z, pygame.K_j) and wid:
            return self._trade_click(wid)
        if key == pygame.K_f:
            if st.start_draft() is not None:
                self.subview = "DRAFT"
                self.draft_cursor = 0
                self.trade_pick = ""
                return "stay", None
            return "move", None
        if key == pygame.K_x and self.trade_pick:
            self.trade_pick = ""
            st.last_banner = "TRADE SELECTION CLEARED"
            return "move", None
        return "", None

    def _trade_click(self, wid: str) -> tuple[str, dict[str, Any] | None]:
        st = self.state
        if len(st.brands) < 2:
            st.last_banner = "ADD A SECOND BRAND IN [3] MANAGE TO TRADE SUPERSTARS"
            return "move", None
        if not self.trade_pick:
            self.trade_pick = wid
            st.last_banner = f"TRADE ARMED: {_name(wid)} ({st.brand_short(st.brand_of(wid))}) — PICK A STAR ON ANOTHER BRAND TO SWAP"
            return "move", None
        if self.trade_pick == wid:
            self.trade_pick = ""
            st.last_banner = "TRADE SELECTION CLEARED"
            return "move", None
        if st.brand_of(self.trade_pick) == st.brand_of(wid):
            self.trade_pick = wid
            st.last_banner = f"TRADE ARMED: {_name(wid)} ({st.brand_short(st.brand_of(wid))}) — PICK A STAR ON ANOTHER BRAND TO SWAP"
            return "move", None
        ok, _ = st.trade_superstars(self.trade_pick, wid)
        self.trade_pick = ""
        return ("stay" if ok else "move"), None

    def _handle_draft_key(self, key: int) -> tuple[str, dict[str, Any] | None]:
        st = self.state
        draft = st.active_draft
        if draft is None:
            if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_f):
                if st.start_draft() is not None:
                    self.draft_cursor = 0
                    return "stay", None
            return "", None
        pool = draft.pool
        if key in (pygame.K_UP, pygame.K_w) and pool:
            self.draft_cursor = max(0, self.draft_cursor - 2)
            return "move", None
        if key in (pygame.K_DOWN, pygame.K_s) and pool:
            self.draft_cursor = min(len(pool) - 1, self.draft_cursor + 2)
            return "move", None
        if key in (pygame.K_LEFT, pygame.K_a) and pool:
            self.draft_cursor = max(0, self.draft_cursor - 1)
            return "move", None
        if key in (pygame.K_RIGHT, pygame.K_d) and pool:
            self.draft_cursor = min(len(pool) - 1, self.draft_cursor + 1)
            return "move", None
        if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
            if draft.finished:
                st.commit_draft()
                self.subview = "ROSTERS"
                return "stay", None
            if pool:
                self.draft_cursor = max(0, min(len(pool) - 1, self.draft_cursor))
                wid = pool[self.draft_cursor]
                ok, bid = draft.pick(wid)
                if ok:
                    self.draft_cursor = max(0, min(len(draft.pool) - 1, self.draft_cursor))
                    if draft.finished:
                        st.last_banner = "ALL PICKS COMPLETE! PRESS [C] OR ENTER TO COMMIT THE NEW ROSTERS!"
                    else:
                        st.last_banner = f"{st.brand_short(bid)} DRAFTED {_name(wid)}! NEXT: {st.brand_short(draft.current_brand())}"
                    return "stay", None
            return "", None
        if key == pygame.K_p and not draft.finished:
            wid = draft.auto_pick(score_fn=st.draft_score)
            if wid:
                self.draft_cursor = max(0, min(max(0, len(draft.pool) - 1), self.draft_cursor))
                if draft.finished:
                    st.last_banner = "ALL PICKS COMPLETE! PRESS [C] OR ENTER TO COMMIT THE NEW ROSTERS!"
                else:
                    st.last_banner = f"AUTO-PICKED {_name(wid)}! ON THE CLOCK: {st.brand_short(draft.current_brand())}"
                return "stay", None
        if key == pygame.K_f and not draft.finished:
            n = draft.auto_finish(score_fn=st.draft_score)
            st.last_banner = f"AUTO-DRAFTED {n} REMAINING SUPERSTARS! PRESS [C] OR ENTER TO COMMIT."
            return "stay", None
        if key == pygame.K_c and draft.finished:
            st.commit_draft()
            self.subview = "ROSTERS"
            return "stay", None
        if key == pygame.K_x:
            st.active_draft = None
            st.last_banner = "BRAND DRAFT CANCELLED — EXISTING ROSTERS UNCHANGED"
            self.subview = "ROSTERS"
            return "move", None
        return "", None

    def _handle_manage_key(self, key: int) -> tuple[str, dict[str, Any] | None]:
        st = self.state
        n = len(st.brands)
        if n == 0:
            return "", None
        self.manage_cursor = max(0, min(n - 1, self.manage_cursor))
        cur = st.brands[self.manage_cursor]
        if key != pygame.K_DELETE and key != pygame.K_l:
            self.delete_armed = ""
        if key in (pygame.K_UP, pygame.K_w):
            self.manage_cursor = (self.manage_cursor - 1) % n
            return "move", None
        if key in (pygame.K_DOWN, pygame.K_s):
            self.manage_cursor = (self.manage_cursor + 1) % n
            return "move", None
        if key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d):
            delta = -1 if key in (pygame.K_LEFT, pygame.K_a) else 1
            cols = [list(c) for _, c in BRAND_COLOURS]
            ci = cols.index(list(cur.get("colour", cols[0]))) if list(cur.get("colour", cols[0])) in cols else 0
            nxt_name, nxt_col = BRAND_COLOURS[(ci + delta) % len(BRAND_COLOURS)]
            st.edit_brand(cur["id"], colour=nxt_col)
            st.last_banner = f"{cur['short']} BRAND COLOUR: {nxt_name}"
            return "move", None
        if key in (pygame.K_o, pygame.K_INSERT):
            return self._add_next_brand()
        if key in (pygame.K_DELETE, pygame.K_l):
            return self._delete_brand_step(cur["id"])
        return "", None

    def _add_next_brand(self) -> tuple[str, dict[str, Any] | None]:
        st = self.state
        existing = set(st.brand_ids())
        tpl = next((t for t in EXTRA_BRAND_TEMPLATES if t["id"] not in existing), None)
        if tpl is None:
            idx = len(st.brands) + 1
            ok, _ = st.add_brand(f"BRAND {idx}", f"BR{idx}", BRAND_COLOURS[idx % len(BRAND_COLOURS)][1])
        else:
            ok, _ = st.add_brand(tpl["name"], tpl["short"], tpl["colour"], brand_id=tpl["id"])
        if ok:
            self.manage_cursor = len(st.brands) - 1
            return "stay", None
        return "move", None

    def _delete_brand_step(self, brand_id: str) -> tuple[str, dict[str, Any] | None]:
        st = self.state
        if len(st.brands) <= 1:
            st.last_banner = "CANNOT DELETE THE LAST REMAINING BRAND"
            return "move", None
        if self.delete_armed != brand_id:
            self.delete_armed = brand_id
            st.last_banner = f"PRESS DELETE AGAIN TO FOLD {st.brand_short(brand_id)} INTO {st.brand_short(st.brands[0]['id'])}"
            return "move", None
        self.delete_armed = ""
        ok, _ = st.delete_brand(brand_id)
        self.manage_cursor = max(0, min(len(st.brands) - 1, self.manage_cursor))
        return ("stay" if ok else "move"), None

    def _apply_preset_step(self, preset_key: str) -> tuple[str, dict[str, Any] | None]:
        st = self.state
        if self.preset_armed != preset_key:
            self.preset_armed = preset_key
            st.last_banner = f"CLICK {PRESETS[preset_key]['label']} AGAIN TO APPLY PRESET (RESEEDS BRANDS & SHOW SCHEDULE)"
            return "move", None
        self.preset_armed = ""
        st.apply_brand_preset(preset_key, reseed_rosters=True)
        self.brand_col = self.row_cursor = self.manage_cursor = 0
        return "stay", None

    def handle_mouse(self, etype: int, pos: tuple[int, int], button: int = 0, wheel: int = 0) -> tuple[str, dict[str, Any] | None]:
        self.hover_pos = (int(pos[0]), int(pos[1]))
        if etype == pygame.MOUSEWHEEL and wheel:
            return self.handle_key(pygame.K_UP if wheel > 0 else pygame.K_DOWN)
        if etype != pygame.MOUSEBUTTONDOWN or button != 1:
            return "", None
        for rect, kind, data in reversed(self._hits):
            if rect.collidepoint(pos):
                return self._activate_hit(kind, data)
        return "", None

    def _activate_hit(self, kind: str, data: Any) -> tuple[str, dict[str, Any] | None]:
        if kind == "sub":
            self.subview = str(data)
            if self.subview == "DRAFT" and self.state.active_draft is None:
                self.state.start_draft()
            self.delete_armed = self.preset_armed = ""
            return "move", None
        if kind == "key":
            return self.handle_key(int(data))
        if kind == "b_row":
            ci, ri, wid = data
            self.brand_col, self.row_cursor = int(ci), int(ri)
            return self._trade_click(str(wid))
        if kind == "b_move":
            wid, target = data
            self.state.assign_brand(str(wid), str(target))
            self.trade_pick = ""
            return "stay", None
        if kind == "d_pick":
            idx, wid = data
            self.draft_cursor = int(idx)
            return self.handle_key(pygame.K_RETURN)
        if kind == "m_brand":
            self.manage_cursor = int(data)
            self.delete_armed = ""
            return "move", None
        if kind == "m_col":
            bid, col = data
            self.state.edit_brand(str(bid), colour=col)
            return "move", None
        if kind == "m_add":
            return self._add_next_brand()
        if kind == "m_del":
            return self._delete_brand_step(str(data))
        if kind == "m_preset":
            return self._apply_preset_step(str(data))
        return "", None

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
        self._hits = []
        # Sub-tab bar at y=110
        labels = [("ROSTERS", "1  ROSTERS & TRADES"), ("DRAFT", "2  SNAKE DRAFT"), ("MANAGE", "3  BRANDS & PRESETS")]
        sx = 24
        for sid, lbl in labels:
            on = sid == self.subview
            t = font(13).render(lbl, True, THEME["select_text"] if on else THEME["text"])
            r = pygame.Rect(sx, 110, t.get_width() + 26, 28)
            if on:
                draw_slant(surf, r, THEME["select"], 8)
                pygame.draw.rect(surf, accent, (r.x + 6, r.bottom - 3, r.w - 12, 3))
            else:
                draw_slant(surf, r, (46, 48, 60) if self._hovered(r) else (0, 0, 0), 8, alpha=235 if self._hovered(r) else 150)
                draw_slant(surf, r, THEME["border"], 8, width=1)
            surf.blit(t, t.get_rect(center=r.center))
            self._hit(r, "sub", sid)
            sx = r.right + 10
        preset_lbl = PRESETS.get(self.state.preset, {}).get("label", self.state.preset)
        pt = font(12).render(f"PRESET: {preset_lbl}  •  {len(self.state.brands)} BRAND(S)  •  {len(self.state.wrestlers)} SUPERSTARS", True, THEME["dim"])
        surf.blit(pt, (WINDOW_W - 24 - pt.get_width(), 116))

        if self.subview == "ROSTERS":
            self._draw_rosters(surf, accent)
        elif self.subview == "DRAFT":
            self._draw_draft(surf, accent)
        else:
            self._draw_manage(surf, accent)

    def _draw_rosters(self, surf: pygame.Surface, accent) -> None:
        st = self.state
        ids = st.brand_ids()
        n = max(1, len(ids))
        col_w = (WINDOW_W - 48 - 12 * (n - 1)) // n
        top, col_h = 148, 444
        max_rows = 10
        for ci, bid in enumerate(ids):
            b = st.brand(bid) or {"name": bid, "short": bid}
            bcol = st.brand_colour(bid)
            active = ci == self.brand_col
            cr = pygame.Rect(24 + ci * (col_w + 12), top, col_w, col_h)
            draw_panel(surf, cr, accent=bcol if active else THEME["border"], radius=10)
            pygame.draw.rect(surf, bcol, (cr.x + 1, cr.y + 1, cr.w - 2, 5))

            wids = self._brand_list(bid)
            shows = [sd["name"] for sd in st.brand_shows(bid) if sd.get("type") != "ppv"]
            show_s = ", ".join(shows[:2]) if shows else "NO WEEKLY SHOW"
            surf.blit(render_fit(display_font(22), f"{b.get('short', bid)}  —  {b.get('name', bid)}".upper(), bcol, cr.w - 92), (cr.x + 12, cr.y + 12))
            cnt_t = font(12).render(f"{len(wids)} STARS", True, THEME["text"])
            surf.blit(cnt_t, (cr.right - cnt_t.get_width() - 12, cr.y + 16))
            surf.blit(render_fit(font(11), f"TV: {show_s}", THEME["dim"], cr.w - 24), (cr.x + 12, cr.y + 40))
            pygame.draw.line(surf, THEME["border"], (cr.x + 10, cr.y + 58), (cr.right - 10, cr.y + 58), 1)

            start = max(0, self.row_cursor - max_rows + 1) if active else 0
            for ri, wid in enumerate(wids[start:start + max_rows]):
                gi = start + ri
                ry = cr.y + 66 + ri * 36
                rr = pygame.Rect(cr.x + 8, ry, cr.w - 16, 32)
                sel = active and gi == self.row_cursor
                is_trade = wid == self.trade_pick
                hov = self._hovered(rr)
                bg = (54, 46, 20) if is_trade else ((46, 48, 60) if sel else ((30, 31, 40) if hov else (22, 23, 30)))
                bd = THEME["gold"] if is_trade else (THEME["select"] if sel else THEME["border"])
                pygame.draw.rect(surf, bg, rr)
                pygame.draw.rect(surf, bd, rr, 2 if (is_trade or sel) else 1)

                # Mini portrait scaled cleanly to 26x26
                if wid in self._mini:
                    surf.blit(pygame.transform.scale(self._mini[wid], (26, 26)), (rr.x + 4, rr.y + 3))
                tx = rr.x + 36
                name_s = f"[SWAP] {_name(wid)}" if is_trade else _name(wid)
                surf.blit(render_fit(font(13), name_s, THEME["gold"] if is_trade else THEME["text"], rr.w - 178), (tx, rr.y + 2))
                surf.blit(render_fit(font(10), st.rank_label(wid), THEME["dim"], rr.w - 178), (tx, rr.y + 17))
                # Alignment & POP
                al = str(st.wrestlers.get(wid, {}).get("alignment", "face"))
                ac = _ALIGN_COLORS.get(al, THEME["dim"])
                at = font(10).render(al.upper()[:4], True, ac)
                surf.blit(at, (rr.right - 130, rr.y + 9))
                pt = font(11).render(f"POP {st.wrestlers.get(wid, {}).get('pop', 0)}", True, (150, 208, 255))
                surf.blit(pt, (rr.right - 88, rr.y + 8))
                self._hit(rr, "b_row", (ci, gi, wid))
                # Quick move arrow pill on hover/select when >=2 brands
                if len(ids) >= 2 and (sel or hov):
                    nxt_b = ids[(ci + 1) % len(ids)]
                    mr = pygame.Rect(rr.right - 36, rr.y + 5, 32, 22)
                    pygame.draw.rect(surf, st.brand_colour(nxt_b), mr)
                    mt = font(10).render("->", True, (16, 18, 24))
                    surf.blit(mt, mt.get_rect(center=mr.center))
                    self._hit(mr, "b_move", (wid, nxt_b))
            if len(wids) > max_rows:
                surf.blit(font(10).render(f"SHOWING {start + 1}-{min(len(wids), start + max_rows)} OF {len(wids)}  •  WHEEL / ARROWS", True, THEME["dim"]), (cr.x + 12, cr.bottom - 16))

        # Trade log / status strip
        lr = pygame.Rect(24, 600, WINDOW_W - 48, 56)
        draw_panel(surf, lr, radius=8)
        if self.trade_pick:
            msg = f"TRADE IN PROGRESS: {_name(self.trade_pick)} ({st.brand_short(st.brand_of(self.trade_pick))})  —  CLICK ANY SUPERSTAR ON ANOTHER BRAND TO COMPLETE THE SWAP, OR [X] TO CANCEL"
            surf.blit(render_fit(font(13), msg, THEME["gold"], lr.w - 24), (lr.x + 12, lr.y + 8))
        elif st.trade_log:
            last = st.trade_log[-1]
            surf.blit(render_fit(font(12), f"LATEST TRANSACTION (Y{last.get('year')} W{last.get('week')}):  {last.get('text', '')}", THEME["live"], lr.w - 24), (lr.x + 12, lr.y + 8))
        else:
            surf.blit(font(12).render("CLICK TWO SUPERSTARS ON DIFFERENT BRANDS TO TRADE  •  PRESS [M] OR -> TO MOVE DIRECTLY  •  [F] SNAKE BRAND DRAFT", True, THEME["dim"]), (lr.x + 12, lr.y + 8))
        surf.blit(font(11).render("LEFT/RIGHT: Switch Brand  •  UP/DOWN: Select Star  •  ENTER / CLICK: Trade  •  M: Move Brand  •  F: Start Draft  •  3: Manage Brands", True, THEME["faint"]), (lr.x + 12, lr.y + 32))

        self._draw_bottom_buttons(surf, [
            ("TRADE / SWAP", "ENTER / CLICK", pygame.K_RETURN, bool(self.trade_pick)),
            ("MOVE BRAND", "M", pygame.K_m, False),
            ("START SNAKE DRAFT", "F", pygame.K_f, True),
            ("BRAND MANAGER", "3", pygame.K_3, False),
        ], accent)

    def _draw_draft(self, surf: pygame.Surface, accent) -> None:
        st = self.state
        draft = st.active_draft
        if draft is None:
            pr = pygame.Rect(24, 154, WINDOW_W - 48, 490)
            draw_panel(surf, pr, accent=accent, radius=12)
            surf.blit(display_font(30).render("SNAKE BRAND DRAFT", True, THEME["text"]), (pr.x + 30, pr.y + 40))
            msg = "Split the entire roster across your active brands in a snake draft (1-2-2-1)."
            surf.blit(font(15).render(msg, True, THEME["text"]), (pr.x + 30, pr.y + 92))
            if len(st.brands) < 2:
                surf.blit(font(14).render("You currently have 1 brand. Open [3] BRANDS & PRESETS to add a brand or pick Monday Night War.", True, THEME["gold"]), (pr.x + 30, pr.y + 132))
            self._draw_bottom_buttons(surf, [
                ("START DRAFT", "F / ENTER", pygame.K_f, True),
                ("BRANDS & PRESETS", "3", pygame.K_3, False),
                ("BACK TO ROSTERS", "1", pygame.K_1, False),
            ], accent)
            return

        # On-the-clock banner
        clock_r = pygame.Rect(24, 146, WINDOW_W - 48, 56)
        cur_bid = draft.current_brand()
        cur_col = THEME["live"] if draft.finished else st.brand_colour(cur_bid)
        draw_panel(surf, clock_r, accent=cur_col, radius=10)
        pygame.draw.rect(surf, cur_col, (clock_r.x + 1, clock_r.y + 1, 8, clock_r.h - 2))
        if draft.finished:
            title = "SNAKE DRAFT COMPLETE!  REVIEW THE NEW ROSTERS AND COMMIT"
            sub = f"ALL {draft.total_picks} SUPERSTARS ASSIGNED ACROSS {len(draft.brand_ids)} BRANDS"
        else:
            b = st.brand(cur_bid) or {"name": cur_bid, "short": cur_bid}
            title = f"ROUND {draft.current_round()}  •  PICK #{draft.pick_num + 1}/{draft.total_picks}  •  ON THE CLOCK: {b.get('short', cur_bid)} ({b.get('name', cur_bid)})"
            sub = "CLICK ANY AVAILABLE SUPERSTAR TO DRAFT THEM, OR USE AUTO-PICK [P] / AUTO-FINISH [F]"
        surf.blit(render_fit(display_font(22), title.upper(), cur_col, clock_r.w - 36), (clock_r.x + 20, clock_r.y + 6))
        surf.blit(render_fit(font(12), sub, THEME["text"], clock_r.w - 36), (clock_r.x + 20, clock_r.y + 34))

        # Left: Available pool (2 columns)
        lp = pygame.Rect(24, 212, 740, 444)
        draw_panel(surf, lp, radius=10)
        surf.blit(font(14).render(f"AVAILABLE DRAFT POOL ({len(draft.pool)} REMAINING)", True, accent), (lp.x + 14, lp.y + 10))
        pool = draft.pool
        if not pool:
            surf.blit(font(16).render("ALL SUPERSTARS HAVE BEEN DRAFTED!  PRESS [C] OR CLICK COMMIT.", True, THEME["live"]), (lp.x + 24, lp.y + 180))
        else:
            self.draft_cursor = max(0, min(len(pool) - 1, self.draft_cursor))
            cols, vis_rows = 2, 8
            cur_row = self.draft_cursor // cols
            start_row = max(0, cur_row - vis_rows + 1)
            cw = (lp.w - 36) // cols
            ch = 44
            for i, wid in enumerate(pool[start_row * cols:(start_row + vis_rows) * cols]):
                gi = start_row * cols + i
                r = pygame.Rect(lp.x + 12 + (i % cols) * (cw + 12), lp.y + 38 + (i // cols) * (ch + 6), cw, ch)
                sel = gi == self.draft_cursor
                hov = self._hovered(r)
                pygame.draw.rect(surf, THEME["panel_hi"] if (sel or hov) else (22, 23, 30), r)
                pygame.draw.rect(surf, THEME["select"] if sel else THEME["border"], r, 2 if sel else 1)
                if sel:
                    pygame.draw.rect(surf, cur_col, (r.x, r.bottom - 3, r.w, 3))
                self._portrait(surf, wid, r.x + 5, r.y + 5)
                surf.blit(render_fit(font(13), _name(wid), THEME["text"], r.w - 110), (r.x + 46, r.y + 5))
                surf.blit(render_fit(font(10), f"{st.rank_label(wid)}  •  {st.wrestlers.get(wid, {}).get('alignment', 'face').upper()}", THEME["dim"], r.w - 110), (r.x + 46, r.y + 24))
                pop_t = font(12).render(f"POP {st.wrestlers.get(wid, {}).get('pop', 0)}", True, (150, 208, 255))
                surf.blit(pop_t, (r.right - pop_t.get_width() - 8, r.y + 14))
                self._hit(r, "d_pick", (gi, wid))

        # Right: Drafted boards per brand
        rp = pygame.Rect(lp.right + 14, 212, WINDOW_W - 48 - lp.w - 14, 444)
        draw_panel(surf, rp, radius=10)
        surf.blit(font(14).render("DRAFT BOARDS", True, THEME["gold"]), (rp.x + 14, rp.y + 10))
        nb = max(1, len(draft.brand_ids))
        bh = (rp.h - 46 - 8 * (nb - 1)) // nb
        for bi, bid in enumerate(draft.brand_ids):
            br = pygame.Rect(rp.x + 10, rp.y + 36 + bi * (bh + 8), rp.w - 20, bh)
            bc = st.brand_colour(bid)
            on_clk = (not draft.finished) and bid == cur_bid
            pygame.draw.rect(surf, (26, 27, 34) if on_clk else (16, 16, 21), br)
            pygame.draw.rect(surf, bc if on_clk else THEME["border"], br, 2 if on_clk else 1)
            picks = draft.picks.get(bid, [])
            surf.blit(font(13).render(f"{st.brand_short(bid)} ({len(picks)})" + ("  < ON THE CLOCK" if on_clk else ""), True, bc), (br.x + 10, br.y + 6))
            names = ", ".join(_name(w) for w in picks) or "No picks yet"
            # Wrap across up to 4 lines
            words = names.split(", ")
            lines: list[str] = []
            cur_l = ""
            for w_s in words:
                trial = f"{cur_l}, {w_s}".strip(", ")
                if font(11).size(trial)[0] <= br.w - 20:
                    cur_l = trial
                else:
                    if cur_l:
                        lines.append(cur_l)
                    cur_l = w_s
            if cur_l:
                lines.append(cur_l)
            for li, ln in enumerate(lines[: max(1, (bh - 30) // 16)]):
                surf.blit(render_fit(font(11), ln, THEME["text"], br.w - 20), (br.x + 10, br.y + 26 + li * 16))

        self._draw_bottom_buttons(surf, [
            ("DRAFT PICK" if not draft.finished else "COMMIT DRAFT", "ENTER", pygame.K_RETURN, True),
            ("AUTO-PICK NEXT", "P", pygame.K_p, False),
            ("AUTO-FINISH DRAFT", "F", pygame.K_f, False),
            ("COMMIT ROSTERS", "C", pygame.K_c, draft.finished),
            ("CANCEL DRAFT", "X", pygame.K_x, False),
        ], cur_col)

    def _draw_manage(self, surf: pygame.Surface, accent) -> None:
        st = self.state
        lp = pygame.Rect(24, 148, 430, 508)
        draw_panel(surf, lp, radius=10)
        surf.blit(font(14).render(f"ACTIVE BRANDS ({len(st.brands)}/4)", True, accent), (lp.x + 14, lp.y + 12))
        y = lp.y + 42
        self.manage_cursor = max(0, min(max(0, len(st.brands) - 1), self.manage_cursor))
        for i, b in enumerate(st.brands):
            r = pygame.Rect(lp.x + 12, y, lp.w - 24, 68)
            sel = i == self.manage_cursor
            bcol = st.brand_colour(b["id"])
            pygame.draw.rect(surf, THEME["panel_hi"] if sel else (22, 23, 30), r)
            pygame.draw.rect(surf, THEME["select"] if sel else THEME["border"], r, 2 if sel else 1)
            pygame.draw.rect(surf, bcol, (r.x + 4, r.y + 8, 6, r.h - 16))
            surf.blit(render_fit(display_font(20), f"{b['short']}  •  {b['name']}".upper(), THEME["text"], r.w - 30), (r.x + 18, r.y + 8))
            sub = f"{len(st.brand_roster(b['id']))} Superstars  •  {len(st.brand_shows(b['id']))} Shows  •  {len(st.brand_titles(b['id']))} Titles"
            surf.blit(render_fit(font(11), sub, THEME["dim"], r.w - 30), (r.x + 18, r.y + 38))
            self._hit(r, "m_brand", i)
            y += 76
        if len(st.brands) < 4:
            ar = pygame.Rect(lp.x + 12, y + 6, lp.w - 24, 42)
            pygame.draw.rect(surf, (26, 44, 34) if self._hovered(ar) else (18, 30, 26), ar)
            pygame.draw.rect(surf, THEME["live"], ar, 1)
            at = font(13).render("+ ADD BRAND (ECW / SMACKDOWN / NWA)", True, THEME["live"])
            surf.blit(at, at.get_rect(center=ar.center))
            self._hit(ar, "m_add")

        # Right panel: Selected brand inspector + colour swatches + Universe Presets
        rp = pygame.Rect(lp.right + 16, 148, WINDOW_W - 48 - lp.w - 16, 508)
        draw_panel(surf, rp, radius=10)
        if st.brands:
            cur = st.brands[self.manage_cursor]
            bcol = st.brand_colour(cur["id"])
            surf.blit(render_fit(display_font(28), cur["name"].upper(), THEME["text"], rp.w - 40), (rp.x + 20, rp.y + 14))
            surf.blit(font(12).render(f"SHORT CODE: {cur['short']}   •   ROSTER: {len(st.brand_roster(cur['id']))} SUPERSTARS", True, THEME["dim"]), (rp.x + 20, rp.y + 52))
            surf.blit(font(12).render("BRAND COLOUR (CLICK OR LEFT/RIGHT):", True, THEME["text"]), (rp.x + 20, rp.y + 84))
            sx = rp.x + 20
            for cname, col in BRAND_COLOURS:
                sr = pygame.Rect(sx, rp.y + 106, 42, 30)
                on = list(cur.get("colour", [])) == list(col)
                pygame.draw.rect(surf, col, sr)
                pygame.draw.rect(surf, THEME["gold"] if on else (12, 14, 22), sr, 3 if on else 1)
                self._hit(sr, "m_col", (cur["id"], col))
                sx += 50
            shows_s = ", ".join(sd["name"] for sd in st.brand_shows(cur["id"])) or "NONE"
            titles_s = ", ".join(st.title_meta(b)["name"] for b in st.brand_titles(cur["id"])) or "NONE"
            surf.blit(render_fit(font(12), f"SHOWS:  {shows_s}", THEME["text"], rp.w - 40), (rp.x + 20, rp.y + 150))
            surf.blit(render_fit(font(12), f"TITLES:  {titles_s}", THEME["gold"], rp.w - 40), (rp.x + 20, rp.y + 174))
            if len(st.brands) > 1:
                dr = pygame.Rect(rp.x + 20, rp.y + 206, 230, 34)
                armed = self.delete_armed == cur["id"]
                pygame.draw.rect(surf, (130, 32, 32) if armed else ((52, 24, 28) if self._hovered(dr) else (34, 20, 24)), dr)
                pygame.draw.rect(surf, THEME["danger"], dr, 2 if armed else 1)
                dt = font(12).render("CONFIRM FOLD BRAND" if armed else f"FOLD / DELETE {cur['short']} [DEL]", True, THEME["text"])
                surf.blit(dt, dt.get_rect(center=dr.center))
                self._hit(dr, "m_del", cur["id"])

        # Universe Presets section
        pygame.draw.line(surf, THEME["border"], (rp.x + 16, rp.y + 260), (rp.right - 16, rp.y + 260), 1)
        surf.blit(font(14).render("UNIVERSE BRAND PRESETS (CLICK TWICE TO APPLY)", True, THEME["gold"]), (rp.x + 20, rp.y + 274))
        pw = (rp.w - 40 - 20) // 3
        for pi, pkey in enumerate(PRESET_ORDER):
            p = PRESETS[pkey]
            pr = pygame.Rect(rp.x + 20 + pi * (pw + 10), rp.y + 306, pw, 180)
            active_p = st.preset == pkey
            armed_p = self.preset_armed == pkey
            bd = THEME["gold"] if armed_p else (THEME["live"] if active_p else THEME["border"])
            pygame.draw.rect(surf, (44, 38, 20) if armed_p else (THEME["panel_hi"] if self._hovered(pr) else (16, 16, 21)), pr)
            pygame.draw.rect(surf, bd, pr, 2 if (active_p or armed_p) else 1)
            surf.blit(render_fit(display_font(20), p["label"].upper(), THEME["gold"] if armed_p else THEME["text"], pr.w - 20), (pr.x + 10, pr.y + 12))
            surf.blit(font(11).render(" • ".join(p["brands"]) + f"  ({len(p['show_defs'])} shows)", True, accent), (pr.x + 10, pr.y + 42))
            # Description wrapped
            words = p["description"].split()
            lines, cur_l = [], ""
            for w_s in words:
                trial = f"{cur_l} {w_s}".strip()
                if font(11).size(trial)[0] <= pr.w - 20:
                    cur_l = trial
                else:
                    lines.append(cur_l)
                    cur_l = w_s
            if cur_l:
                lines.append(cur_l)
            for li, ln in enumerate(lines[:4]):
                surf.blit(font(11).render(ln, True, THEME["dim"]), (pr.x + 10, pr.y + 66 + li * 16))
            chip_txt = "CLICK AGAIN TO APPLY" if armed_p else ("ACTIVE PRESET" if active_p else "APPLY PRESET")
            cr = pygame.Rect(pr.x + 10, pr.bottom - 34, pr.w - 20, 24)
            pygame.draw.rect(surf, (30, 31, 40), cr)
            pygame.draw.rect(surf, bd, cr, 1)
            ct = font(10).render(chip_txt, True, THEME["gold"] if armed_p else (THEME["live"] if active_p else THEME["text"]))
            surf.blit(ct, ct.get_rect(center=cr.center))
            self._hit(pr, "m_preset", pkey)

        self._draw_bottom_buttons(surf, [
            ("CYCLE COLOUR", "LEFT / RIGHT", pygame.K_RIGHT, False),
            ("ADD BRAND", "O / INS", pygame.K_o, True),
            ("FOLD BRAND", "DEL", pygame.K_DELETE, False),
            ("ROSTERS & TRADES", "1", pygame.K_1, False),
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
