"""Universe 2.0 Step 5: Show Editor workspace.

Lets the booker view, add, edit and delete weekly TV shows and monthly PPVs:
  - Name (cycle curated classic names or type a custom name inline)
  - Type (Weekly TV / Pay-Per-View)
  - Host Brand(s) (single brand or co-branded)
  - Broadcast Day (MON-SUN for weekly) or Month (JAN-DEC for PPV)
  - Match Slots (3 to 8 bouts per card)
  - Arena Theme (all 11 arenas with live accent preview)
"""

from __future__ import annotations

from typing import Any

import pygame

from event_presentation import EVENT_BRANDING
from ring import RING_THEMES
from ui_kit import THEME, display_font, draw_panel, draw_select_bar, draw_slant, font, render_fit
from universe_model import MONTH_NAMES, MONTHS, WEEKDAYS

WINDOW_W, WINDOW_H = 1280, 720

CLASSIC_WEEKLY_NAMES: tuple[str, ...] = (
    "MONDAY NIGHT RAW",
    "MONDAY NITRO",
    "THURSDAY THUNDER",
    "WWF SUPERSTARS",
    "SMACKDOWN!",
    "ECW HARDCORE TV",
    "SATURDAY NIGHT",
    "SUNDAY NIGHT HEAT",
    "PRIME TIME WRESTLING",
    "nWo THUNDER",
    "WRESTLING CHALLENGE",
)

CLASSIC_PPV_NAMES: tuple[str, ...] = (
    "ROYAL RUMBLE",
    "WRESTLEMANIA",
    "SUMMERSLAM",
    "SURVIVOR SERIES",
    "STARRCADE",
    "HALLOWEEN HAVOC",
    "BASH AT THE BEACH",
    "GREAT AMERICAN BASH",
    "KING OF THE RING",
    "IN YOUR HOUSE",
    "SUPERBRAWL",
    "SPRING STAMPEDE",
    "SOULED OUT",
    "FALL BRAWL",
    "NO MERCY",
    "BACKLASH",
    "ARMAGEDDON",
    "UNFORGIVEN",
    "NO WAY OUT",
    "BARELY LEGAL",
)


class ShowsView:
    """Interactive Show Schedule & Show Editor embedded in BookingScreen."""

    def __init__(self, state) -> None:
        self.state = state
        self.filter: str = "ALL"  # ALL / WEEKLY / PPV
        self.cursor: int = 0
        self.field_idx: int = 0  # 0=name, 1=type, 2=brands, 3=day/month, 4=slots, 5=arena
        self.delete_armed: str = ""
        self.renaming: bool = False
        self.rename_buf: str = ""
        self._hits: list[tuple[pygame.Rect, str, Any]] = []
        self.hover_pos: tuple[int, int] = (-1, -1)

    def reset(self) -> None:
        self.delete_armed = ""
        self.renaming = False
        self.rename_buf = ""
        self.cursor = 0
        self.field_idx = 0

    def visible_shows(self) -> list[dict[str, Any]]:
        weekly = sorted(
            [sd for sd in self.state.show_defs if sd.get("type") != "ppv"],
            key=lambda s: (int(s.get("weekday", 0)), str(s.get("name", ""))),
        )
        ppvs = sorted(
            [sd for sd in self.state.show_defs if sd.get("type") == "ppv"],
            key=lambda s: (int(s.get("month", 1)), str(s.get("name", ""))),
        )
        if self.filter == "WEEKLY":
            return weekly
        if self.filter == "PPV":
            return ppvs
        return weekly + ppvs

    def selected_show(self) -> dict[str, Any] | None:
        shows = self.visible_shows()
        if not shows:
            return None
        self.cursor = max(0, min(len(shows) - 1, self.cursor))
        return shows[self.cursor]

    def _brand_combos(self) -> list[list[str]]:
        ids = self.state.brand_ids()
        combos: list[list[str]] = [[b] for b in ids]
        if len(ids) >= 2:
            combos.append(list(ids))
        if len(ids) >= 3:
            for i in range(len(ids)):
                for j in range(i + 1, len(ids)):
                    combos.append([ids[i], ids[j]])
        return combos

    def _adjust_field(self, field_idx: int, delta: int) -> bool:
        sd = self.selected_show()
        if sd is None:
            return False
        st = self.state
        sid = str(sd["id"])
        is_ppv = sd.get("type") == "ppv"
        if field_idx == 0:  # name cycle
            pool = list(CLASSIC_PPV_NAMES if is_ppv else CLASSIC_WEEKLY_NAMES)
            cur = str(sd.get("name", ""))
            idx = pool.index(cur) if cur in pool else -1
            nxt = pool[(idx + delta) % len(pool)]
            return st.edit_show_def(sid, name=nxt)
        if field_idx == 1:  # type
            return st.edit_show_def(sid, type="weekly" if is_ppv else "ppv", month=max(1, int(sd.get("month", 1))))
        if field_idx == 2:  # brands
            combos = self._brand_combos()
            cur_b = list(sd.get("brands", []))
            idx = combos.index(cur_b) if cur_b in combos else 0
            nxt_b = combos[(idx + delta) % len(combos)]
            return st.edit_show_def(sid, brands=nxt_b)
        if field_idx == 3:  # weekday or month
            if is_ppv:
                m = ((int(sd.get("month", 1)) - 1 + delta) % 12) + 1
                return st.edit_show_def(sid, month=m)
            wd = (int(sd.get("weekday", 0)) + delta) % 7
            return st.edit_show_def(sid, weekday=wd)
        if field_idx == 4:  # match slots
            slots = max(3, min(8, int(sd.get("match_slots", 5)) + delta))
            return st.edit_show_def(sid, match_slots=slots)
        if field_idx == 5:  # arena
            cur_a = str(sd.get("arena", "CLASSIC WWF"))
            ai = RING_THEMES.index(cur_a) if cur_a in RING_THEMES else 0
            nxt_a = RING_THEMES[(ai + delta) % len(RING_THEMES)]
            return st.edit_show_def(sid, arena=nxt_a)
        return False

    # ------------------------------------------------------------------ input

    def handle_key(self, key: int, unicode_ch: str = "") -> tuple[str, dict[str, Any] | None]:
        st = self.state
        if self.renaming:
            if key == pygame.K_ESCAPE:
                self.renaming = False
                return "move", None
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                sd = self.selected_show()
                if sd is not None and self.rename_buf.strip():
                    st.edit_show_def(sd["id"], name=self.rename_buf.strip())
                self.renaming = False
                return "stay", None
            if key == pygame.K_BACKSPACE:
                self.rename_buf = self.rename_buf[:-1]
                return "move", None
            if unicode_ch and unicode_ch.isprintable() and len(self.rename_buf) < 26:
                self.rename_buf += unicode_ch.upper()
                return "move", None
            return "", None

        shows = self.visible_shows()
        if key not in (pygame.K_DELETE, pygame.K_l):
            self.delete_armed = ""
        if key == pygame.K_f:
            order = ("ALL", "WEEKLY", "PPV")
            self.filter = order[(order.index(self.filter) + 1) % len(order)]
            self.cursor = 0
            return "move", None
        if key in (pygame.K_UP, pygame.K_w) and shows:
            self.cursor = (self.cursor - 1) % len(shows)
            return "move", None
        if key in (pygame.K_DOWN, pygame.K_s) and shows:
            self.cursor = (self.cursor + 1) % len(shows)
            return "move", None
        if key == pygame.K_q:
            self.field_idx = (self.field_idx - 1) % 6
            return "move", None
        if key == pygame.K_e:
            self.field_idx = (self.field_idx + 1) % 6
            return "move", None
        if key in (pygame.K_LEFT, pygame.K_a):
            if self._adjust_field(self.field_idx, -1):
                return "stay", None
            return "move", None
        if key in (pygame.K_RIGHT, pygame.K_d):
            if self._adjust_field(self.field_idx, +1):
                return "stay", None
            return "move", None
        if key == pygame.K_r:
            sd = self.selected_show()
            if sd is not None:
                self.renaming = True
                self.rename_buf = str(sd.get("name", ""))
                st.last_banner = "TYPE NEW SHOW NAME AND PRESS ENTER (ESC TO CANCEL)"
                return "move", None
        if key == pygame.K_o:
            return self._add_show("weekly")
        if key == pygame.K_p:
            return self._add_show("ppv")
        if key in (pygame.K_DELETE, pygame.K_l):
            sd = self.selected_show()
            if sd is not None:
                return self._delete_step(str(sd["id"]))
        if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
            if self._adjust_field(self.field_idx, +1):
                return "stay", None
        return "", None

    def _add_show(self, show_type: str) -> tuple[str, dict[str, Any] | None]:
        st = self.state
        existing_names = {str(sd.get("name", "")) for sd in st.show_defs}
        if show_type == "ppv":
            used_months = {int(sd.get("month", 0)) for sd in st.show_defs if sd.get("type") == "ppv"}
            month = next((m for m in range(1, 13) if m not in used_months), 1)
            name = next((n for n in CLASSIC_PPV_NAMES if n not in existing_names), f"PPV SPECIAL {len(st.show_defs) + 1}")
            ok, rec = st.add_show_def(name, "ppv", st.brand_ids(), month=month, match_slots=7, arena="WRESTLEMANIA")
        else:
            used_days = {int(sd.get("weekday", 0)) for sd in st.show_defs if sd.get("type") != "ppv"}
            wd = next((d for d in (4, 2, 1, 5, 3, 0, 6) if d not in used_days), 4)
            name = next((n for n in CLASSIC_WEEKLY_NAMES if n not in existing_names), f"WEEKLY SHOW {len(st.show_defs) + 1}")
            ok, rec = st.add_show_def(name, "weekly", st.brand_ids()[:1], weekday=wd, match_slots=5, arena="CLASSIC WWF")
        if ok and rec is not None:
            shows = self.visible_shows()
            for i, s in enumerate(shows):
                if s["id"] == rec["id"]:
                    self.cursor = i
                    break
            return "stay", None
        return "move", None

    def _delete_step(self, show_id: str) -> tuple[str, dict[str, Any] | None]:
        st = self.state
        if self.delete_armed != show_id:
            self.delete_armed = show_id
            st.last_banner = "PRESS DELETE AGAIN TO REMOVE THIS SHOW FROM THE SCHEDULE"
            return "move", None
        self.delete_armed = ""
        ok, _ = st.delete_show_def(show_id)
        shows = self.visible_shows()
        self.cursor = max(0, min(max(0, len(shows) - 1), self.cursor))
        return ("stay" if ok else "move"), None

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
        if kind == "key":
            return self.handle_key(int(data))
        if kind == "filt":
            self.filter = str(data)
            self.cursor = 0
            return "move", None
        if kind == "s_row":
            self.cursor = int(data)
            self.delete_armed = ""
            self.renaming = False
            return "move", None
        if kind == "f_step":
            fi, delta = data
            self.field_idx = int(fi)
            if self._adjust_field(self.field_idx, int(delta)):
                return "stay", None
            return "move", None
        if kind == "f_sel":
            self.field_idx = int(data)
            return "move", None
        if kind == "add_w":
            return self._add_show("weekly")
        if kind == "add_p":
            return self._add_show("ppv")
        if kind == "del":
            return self._delete_step(str(data))
        if kind == "rename":
            return self.handle_key(pygame.K_r)
        return "", None

    # ------------------------------------------------------------------ drawing

    def _hit(self, rect: pygame.Rect, kind: str, data: Any = None) -> None:
        self._hits.append((pygame.Rect(rect), kind, data))

    def _hovered(self, rect: pygame.Rect) -> bool:
        return rect.collidepoint(self.hover_pos)

    def draw(self, surf: pygame.Surface, accent) -> None:
        st = self.state
        self._hits = []
        # Filter strip
        fx = 24
        for fid, lbl in (("ALL", "ALL SHOWS"), ("WEEKLY", "WEEKLY TV"), ("PPV", "PAY-PER-VIEWS")):
            on = self.filter == fid
            t = font(12).render(lbl, True, THEME["select_text"] if on else THEME["text"])
            r = pygame.Rect(fx, 110, t.get_width() + 24, 26)
            if on:
                draw_slant(surf, r, THEME["select"], 8)
                pygame.draw.rect(surf, accent, (r.x + 6, r.bottom - 3, r.w - 12, 3))
            else:
                draw_slant(surf, r, (46, 48, 60) if self._hovered(r) else (0, 0, 0), 8, alpha=235 if self._hovered(r) else 150)
                draw_slant(surf, r, THEME["border"], 8, width=1)
            surf.blit(t, t.get_rect(center=r.center))
            self._hit(r, "filt", fid)
            fx = r.right + 8
        n_w = sum(1 for s in st.show_defs if s.get("type") != "ppv")
        n_p = sum(1 for s in st.show_defs if s.get("type") == "ppv")
        stat_t = font(12).render(f"{n_w} WEEKLY SHOWS  •  {n_p} PPVS  •  48-WEEK SEASON SCHEDULE", True, THEME["dim"])
        surf.blit(stat_t, (WINDOW_W - 24 - stat_t.get_width(), 115))

        # Left list of shows
        lp = pygame.Rect(24, 146, 510, 510)
        draw_panel(surf, lp, radius=10)
        shows = self.visible_shows()
        vis = 10
        self.cursor = max(0, min(max(0, len(shows) - 1), self.cursor))
        start = max(0, self.cursor - vis + 1)
        for ri, sd in enumerate(shows[start:start + vis]):
            gi = start + ri
            r = pygame.Rect(lp.x + 10, lp.y + 10 + ri * 47, lp.w - 20, 42)
            sel = gi == self.cursor
            hov = self._hovered(r)
            is_ppv = sd.get("type") == "ppv"
            brands = sd.get("brands", [])
            bcol = THEME["gold"] if is_ppv else st.brand_colour(brands[0] if brands else "WWF")
            pygame.draw.rect(surf, THEME["panel_hi"] if sel else ((30, 31, 40) if hov else (22, 23, 30)), r)
            pygame.draw.rect(surf, THEME["select"] if sel else THEME["border"], r, 2 if sel else 1)
            pygame.draw.rect(surf, bcol, (r.x + 3, r.y + 6, 5, r.h - 12))
            surf.blit(render_fit(font(14), str(sd.get("name", "")), THEME["text"], r.w - 175), (r.x + 16, r.y + 4))
            b_str = " + ".join(st.brand_short(b) for b in brands)
            when_s = f"{MONTHS[max(0, min(11, int(sd.get('month', 1)) - 1))]} PPV" if is_ppv else f"{WEEKDAYS[int(sd.get('weekday', 0))]} TV"
            sub = f"{b_str}  •  {sd.get('match_slots', 5)} BOUTS  •  {sd.get('arena', '')}"
            surf.blit(render_fit(font(10), sub, THEME["dim"], r.w - 175), (r.x + 16, r.y + 23))
            # Right badge
            br = pygame.Rect(r.right - 92, r.y + 10, 82, 22)
            pygame.draw.rect(surf, (44, 36, 16) if is_ppv else (28, 29, 38), br)
            pygame.draw.rect(surf, bcol, br, 1)
            bt = font(10).render(when_s, True, bcol)
            surf.blit(bt, bt.get_rect(center=br.center))
            self._hit(r, "s_row", gi)
        if len(shows) > vis:
            surf.blit(font(10).render(f"SHOWING {start + 1}-{min(len(shows), start + vis)} OF {len(shows)}  •  SCROLL WITH WHEEL OR UP/DOWN", True, THEME["dim"]), (lp.x + 14, lp.bottom - 18))

        # Right panel: Show Editor
        rp = pygame.Rect(lp.right + 16, 146, WINDOW_W - 48 - lp.w - 16, 510)
        draw_panel(surf, rp, radius=10)
        sd = self.selected_show()
        if sd is not None:
            is_ppv = sd.get("type") == "ppv"
            brands = sd.get("brands", [])
            arena_spec = EVENT_BRANDING.get(sd.get("arena", "CLASSIC WWF"), EVENT_BRANDING["CLASSIC WWF"])
            s_acc = tuple(arena_spec["accent"])
            pygame.draw.rect(surf, s_acc, (rp.x + 1, rp.y + 1, rp.w - 2, 6))
            surf.blit(render_fit(display_font(28), str(sd.get("name", "")).upper(), THEME["text"], rp.w - 170), (rp.x + 20, rp.y + 16))
            # Inline rename pill
            ren_r = pygame.Rect(rp.right - 144, rp.y + 18, 124, 30)
            pygame.draw.rect(surf, s_acc if self.renaming else ((46, 48, 60) if self._hovered(ren_r) else (26, 27, 34)), ren_r)
            pygame.draw.rect(surf, s_acc, ren_r, 1)
            rt = font(11).render("TYPING..." if self.renaming else "RENAME [R]", True, (20, 20, 26) if self.renaming else THEME["text"])
            surf.blit(rt, rt.get_rect(center=ren_r.center))
            self._hit(ren_r, "rename")

            cadence = (
                f"AIRS ONCE PER SEASON: {MONTH_NAMES[max(0, min(11, int(sd.get('month', 1)) - 1))]} WK 4 (SUNDAY)"
                if is_ppv else
                f"AIRS EVERY WEEK (48x / SEASON) ON {WEEKDAYS[int(sd.get('weekday', 0))]}"
            )
            surf.blit(font(12).render(cadence, True, THEME["dim"]), (rp.x + 20, rp.y + 54))

            name_val = (self.rename_buf + "_") if self.renaming else str(sd.get("name", ""))
            b_val = " + ".join(st.brand_short(b) for b in brands) + ("  (CO-BRANDED)" if len(brands) > 1 else "")
            when_val = MONTH_NAMES[max(0, min(11, int(sd.get("month", 1)) - 1))] if is_ppv else WEEKDAYS[int(sd.get("weekday", 0))]
            fields = [
                ("SHOW NAME", name_val),
                ("BROADCAST TYPE", "PAY-PER-VIEW" if is_ppv else "WEEKLY TV"),
                ("HOST BRAND(S)", b_val),
                ("PPV MONTH" if is_ppv else "AIR DAY", when_val),
                ("MATCH SLOTS", f"{sd.get('match_slots', 5)} BOUTS PER CARD"),
                ("ARENA THEME", str(sd.get("arena", "CLASSIC WWF"))),
            ]
            fy = rp.y + 88
            for fi, (flbl, fval) in enumerate(fields):
                fr = pygame.Rect(rp.x + 20, fy, rp.w - 40, 48)
                on = fi == self.field_idx
                pygame.draw.rect(surf, THEME["panel_hi"] if on else (16, 16, 21), fr)
                pygame.draw.rect(surf, s_acc if on else THEME["border"], fr, 2 if on else 1)
                surf.blit(font(12).render(flbl, True, s_acc if on else THEME["dim"]), (fr.x + 14, fr.y + 15))
                # Left / right stepper buttons
                lb = pygame.Rect(fr.x + 210, fr.y + 9, 34, 30)
                rb = pygame.Rect(fr.right - 44, fr.y + 9, 34, 30)
                for b_r, sym, d in ((lb, "<", -1), (rb, ">", +1)):
                    pygame.draw.rect(surf, (52, 54, 68) if self._hovered(b_r) else (30, 31, 40), b_r)
                    pygame.draw.rect(surf, THEME["border"], b_r, 1)
                    st_s = font(13).render(sym, True, THEME["text"])
                    surf.blit(st_s, st_s.get_rect(center=b_r.center))
                    self._hit(b_r, "f_step", (fi, d))
                val_box = pygame.Rect(lb.right + 8, fr.y + 4, rb.x - lb.right - 16, 40)
                vt = render_fit(font(14), fval, THEME["gold"] if (fi == 0 and self.renaming) else THEME["text"], val_box.w)
                surf.blit(vt, vt.get_rect(center=val_box.center))
                self._hit(val_box, "f_sel", fi)
                fy += 56

            # Host roster count summary + Delete button
            elig = [w for w in st.wrestlers if st.brand_of(w) in brands]
            elig_t = font(12).render(f"ELIGIBLE BRAND ROSTER: {len(elig)} SUPERSTARS  •  BRAND TITLES: {sum(len(st.brand_titles(b)) for b in brands)}", True, THEME["live"])
            surf.blit(elig_t, (rp.x + 20, rp.bottom - 72))

            dr = pygame.Rect(rp.x + 20, rp.bottom - 44, 240, 32)
            armed = self.delete_armed == sd["id"]
            draw_slant(surf, dr, (150, 24, 36) if armed else ((60, 18, 24) if self._hovered(dr) else (28, 14, 18)), 10)
            draw_slant(surf, dr, THEME["danger"], 10, width=1)
            dt = font(12).render("CONFIRM DELETE SHOW" if armed else "DELETE SHOW [DEL]", True, THEME["text"])
            surf.blit(dt, dt.get_rect(center=dr.center))
            self._hit(dr, "del", sd["id"])

            tip = render_fit(font(11), "Q / E: Field  •  LEFT / RIGHT: Change  •  R: Type Name  •  O: New TV  •  P: New PPV", THEME["faint"], rp.w - 40 - dr.w - 24)
            surf.blit(tip, (rp.right - tip.get_width() - 18, rp.bottom - 34))

        self._draw_bottom_buttons(surf, [
            ("EDIT FIELD", "LEFT / RIGHT", pygame.K_RIGHT, False),
            ("NEXT FIELD", "Q / E", pygame.K_e, False),
            ("RENAME SHOW", "R", pygame.K_r, False),
            ("+ NEW WEEKLY TV", "O", pygame.K_o, True),
            ("+ NEW PPV", "P", pygame.K_p, True),
            ("DELETE SHOW", "DEL", pygame.K_DELETE, False),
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
