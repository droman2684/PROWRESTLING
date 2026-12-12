"""WRC13.2-13.4 Main menu > ROSTER: the roster editor, create-a-wrestler and import / export.

Left: the game's roster (roster_store.game_ids: legends with a live rig, then created wrestlers) with
CREATE WRESTLER and IMPORT at the top. Right: the chosen wrestler's fields. Up/down picks a field,
left/right changes it, Enter types into a text field or presses a button, Tab / Esc goes back to the list.
"""
from __future__ import annotations

import roster_store as RS

ATTIRE = ((200, 32, 44), (232, 112, 24), (226, 190, 30), (40, 160, 70), (24, 170, 170), (40, 110, 230),
          (110, 60, 210), (210, 50, 160), (236, 236, 236), (120, 124, 136), (30, 30, 34), (150, 90, 40))
TEXT_FIELDS = ("name", "nickname", "finisher")
LIST_ROWS = 15


class RosterEditorScreen:
    def __init__(self, hero_fn=None):
        self.hero_fn = hero_fn              # (legend id, height) -> portrait Surface or None
        self.focus = "list"                 # "list" | "fields" | "create" | "import"
        self.list_cur = 2
        self.page = 0
        self.field_cur = 0
        self.typing = None                  # field being typed into
        self.buf = ""
        self.message = ""
        self.create = {"name": "", "base": 0}
        self.import_cur = 0
        self._hits = []
        self._heroes = {}

    # --- data ---------------------------------------------------------------------------------
    def ids(self) -> list[str]:
        return RS.game_ids()

    def list_items(self) -> list[tuple[str, str]]:
        return [("_create", "+ CREATE WRESTLER"), ("_import", "IMPORT A WRESTLER")] + [(i, i) for i in self.ids()]

    def selected(self):
        items = self.list_items()
        self.list_cur %= len(items)
        k = items[self.list_cur][0]
        return None if k.startswith("_") else k

    def fields(self, wid: str) -> list[tuple[str, str]]:
        cur = RS.current(wid)
        out = [("name", "NAME"), ("nickname", "NICKNAME"), ("alignment", "ALIGNMENT"), ("finisher", "FINISHER"),
               ("finisher_type", "FINISHER TYPE"), ("attire_rgb", "ATTIRE")]
        out += [(f"r{i}", RS.RATING_LABELS[i]) for i in range(7)]
        out += [("_export", "EXPORT"), ("_delete", "DELETE WRESTLER") if cur["created"] else ("_reset", "RESET TO ORIGINAL")]
        return out

    # --- actions ------------------------------------------------------------------------------
    def change(self, wid: str, key: str, step: int) -> None:
        cur = RS.current(wid)
        if key == "alignment":
            RS.edit(wid, "alignment", "heel" if cur["alignment"] == "face" else "face")
        elif key == "finisher_type":
            RS.edit(wid, "finisher_type", "submission" if cur["finisher_type"] == "impact" else "impact")
        elif key == "attire_rgb":
            idx = min(range(len(ATTIRE)), key=lambda i: sum((a - b) ** 2 for a, b in zip(ATTIRE[i], cur["attire_rgb"])))
            RS.edit(wid, "attire_rgb", list(ATTIRE[(idx + step) % len(ATTIRE)]))
            self._heroes.pop(wid, None)
        elif key.startswith("r"):
            vals = list(cur["ratings"])
            i = int(key[1:])
            vals[i] = max(40, min(99, vals[i] + step))
            RS.edit(wid, "ratings", vals)

    def press(self, wid: str, key: str):
        if key in TEXT_FIELDS:
            self.typing, self.buf = key, RS.current(wid)[key]
        elif key == "_export":
            path = RS.export_wrestler(wid)
            self.message = f"EXPORTED TO {path.parent.name}\\{path.name}".upper()
        elif key == "_reset":
            RS.reset_legend(wid)
            self._heroes.pop(wid, None)
            self.message = "BACK TO THE ORIGINAL"
        elif key == "_delete":
            RS.delete_wrestler(wid)
            self.focus, self.message = "list", "WRESTLER DELETED"
        elif key in ("alignment", "finisher_type", "attire_rgb"):
            self.change(wid, key, 1)

    def do_create(self) -> None:
        import roster
        name = self.create["name"].strip()
        if not name:
            self.message = "TYPE A NAME FIRST"
            return
        bases = roster.three_d_ids()
        base = bases[self.create["base"] % len(bases)]
        cid = RS.create_wrestler(name, base, attire_rgb=ATTIRE[len(RS.created_ids()) % len(ATTIRE)])
        items = self.list_items()
        self.list_cur = next(i for i, (k, _) in enumerate(items) if k == cid)
        self.page = self.list_cur // LIST_ROWS
        self.focus, self.field_cur, self.create = "fields", 0, {"name": "", "base": 0}
        self.message = f"{name.upper()} CREATED ON THE {roster.ROSTER_BY_ID[base]['name']} RIG"

    def do_import(self) -> None:
        files = RS.exported_files()
        if not files:
            self.message = "NOTHING TO IMPORT: PUT .wrestler.json FILES IN THE EXPORTS FOLDER"
            return
        try:
            wid = RS.import_wrestler(files[self.import_cur % len(files)])
        except ValueError as e:
            self.message = str(e).upper()
            return
        items = self.list_items()
        self.list_cur = next(i for i, (k, _) in enumerate(items) if k == wid)
        self.page = self.list_cur // LIST_ROWS
        self.focus, self.message = "fields", f"IMPORTED {RS.current(wid)['name']}"

    # --- input --------------------------------------------------------------------------------
    def handle_event(self, ev):
        import pygame
        if self.typing is not None or (self.focus == "create" and ev.type == pygame.KEYDOWN):
            if ev.type == pygame.KEYDOWN:
                return self._type(ev)
            return None
        kind = None
        if ev.type == pygame.KEYDOWN:
            kind = {pygame.K_UP: "up", pygame.K_DOWN: "down", pygame.K_LEFT: "left", pygame.K_RIGHT: "right",
                    pygame.K_RETURN: "ok", pygame.K_KP_ENTER: "ok", pygame.K_SPACE: "ok", pygame.K_TAB: "tab",
                    pygame.K_ESCAPE: "back", pygame.K_BACKSPACE: "back", pygame.K_PAGEUP: "pgup",
                    pygame.K_PAGEDOWN: "pgdn"}.get(ev.key)
        elif ev.type == pygame.JOYBUTTONDOWN:
            kind = {0: "ok", 1: "back", 7: "back"}.get(ev.button)
        elif ev.type == pygame.JOYHATMOTION:
            hx, hy = ev.value
            kind = "up" if hy > 0 else ("down" if hy < 0 else ("left" if hx < 0 else ("right" if hx > 0 else None)))
        return self.handle(kind) if kind else None

    def _type(self, ev):
        import pygame
        target_create = self.typing is None
        text = self.create["name"] if target_create else self.buf
        if ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            if target_create:
                self.do_create()
            else:
                wid = self.selected()
                if wid and text.strip():
                    RS.edit(wid, self.typing, text.strip()[:24])
                self.typing = None
            return None
        if ev.key == pygame.K_ESCAPE:
            if target_create:
                self.focus = "list"
            self.typing = None
            return None
        if target_create and ev.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN):
            self.create["base"] += -1 if ev.key in (pygame.K_LEFT, pygame.K_UP) else 1
            return None
        if ev.key == pygame.K_BACKSPACE:
            text = text[:-1]
        elif ev.unicode and ev.unicode.isprintable() and len(text) < 24:
            text += ev.unicode.upper()
        if target_create:
            self.create["name"] = text
        else:
            self.buf = text
        return None

    def handle(self, kind: str):
        items = self.list_items()
        if self.focus == "import":
            files = RS.exported_files()
            if kind in ("up", "down") and files:
                self.import_cur = (self.import_cur + (-1 if kind == "up" else 1)) % len(files)
            elif kind == "ok":
                self.do_import()
            elif kind in ("back", "tab"):
                self.focus = "list"
            return None
        if self.focus == "list":
            if kind in ("up", "down"):
                self.list_cur = (self.list_cur + (-1 if kind == "up" else 1)) % len(items)
                self.page = self.list_cur // LIST_ROWS
            elif kind in ("pgup", "pgdn", "left", "right"):
                pages = (len(items) + LIST_ROWS - 1) // LIST_ROWS
                self.page = (self.page + (-1 if kind in ("pgup", "left") else 1)) % pages
                self.list_cur = min(len(items) - 1, self.page * LIST_ROWS)
            elif kind in ("ok", "tab"):
                k = items[self.list_cur][0]
                self.message = ""
                if k == "_create":
                    self.focus = "create"
                elif k == "_import":
                    self.focus, self.import_cur = "import", 0
                else:
                    self.focus, self.field_cur = "fields", 0
            elif kind == "back":
                return "back"
            return None
        wid = self.selected()
        if wid is None:
            self.focus = "list"
            return None
        flds = self.fields(wid)
        self.field_cur %= len(flds)
        key = flds[self.field_cur][0]
        if kind in ("up", "down"):
            self.field_cur = (self.field_cur + (-1 if kind == "up" else 1)) % len(flds)
        elif kind in ("left", "right") and not key.startswith("_") and key not in TEXT_FIELDS:
            self.change(wid, key, -1 if kind == "left" else 1)
        elif kind == "ok":
            self.press(wid, key)
        elif kind in ("back", "tab"):
            self.focus = "list"
        return None

    def click(self, pos):
        for rect, kind, val in reversed(self._hits):
            if not rect.collidepoint(pos):
                continue
            if kind == "list":
                self.list_cur, self.typing = val, None
                return self.handle("ok") if self.focus == "list" or True else None
            if kind == "page":
                self.focus = "list"
                return self.handle("right" if val > 0 else "left")
            if kind == "field":
                self.focus, self.field_cur = "fields", val
                return self.handle("ok")
            if kind == "adj":
                idx, step = val
                self.focus, self.field_cur = "fields", idx
                return self.handle("right" if step > 0 else "left")
            if kind == "base":
                self.create["base"] += val
                return None
            if kind == "create_ok":
                self.do_create()
                return None
            if kind == "import_file":
                self.import_cur = val
                self.do_import()
                return None
            if kind == "back":
                return "back"
        return None

    # --- drawing ------------------------------------------------------------------------------
    def _portrait(self, wid: str, base: str, h: int):
        key = (wid, base, h, tuple(RS.current(wid)["attire_rgb"]) if wid else None)
        if key in self._heroes:
            return self._heroes[key]
        img = self.hero_fn(base, h) if self.hero_fn else None
        if img is not None and wid and (RS.profile(wid) is not None or RS.load_overrides().get(wid, {}).get("attire_rgb")):
            from render3d import attire
            img = attire.recolor_surface(img.convert_alpha(), RS.current(wid)["attire_rgb"])
        self._heroes[key] = img
        return img

    def draw(self, surf, t: float, mouse_pos=(-1, -1)) -> None:
        import pygame as pg
        import roster
        from render3d import studio_ui as UI
        self._hits = []
        UI.header(surf, "ROSTER", "EDIT LEGENDS  •  CREATE A WRESTLER  •  IMPORT / EXPORT")
        items = self.list_items()
        self.list_cur %= len(items)
        n_leg = len(roster.three_d_ids())
        n_cr = len(items) - 2 - n_leg
        # --- the list
        lr = UI.panel(surf, pg.Rect(30, 96, 360, 560), alpha=220, radius=10, edge=UI.GOLD, top_rule=UI.GOLD)
        UI.text(surf, lr.left + 14, lr.top + 16, f"{n_leg} LEGENDS  +  {n_cr} CREATED", 14, UI.GOLD, "ExtraBold", anchor="midleft")
        pages = (len(items) + LIST_ROWS - 1) // LIST_ROWS
        self.page %= pages
        for row, i in enumerate(range(self.page * LIST_ROWS, min(len(items), (self.page + 1) * LIST_ROWS))):
            k, _ = items[i]
            rr = pg.Rect(lr.left + 12, lr.top + 34 + row * 32, lr.w - 24, 28)
            sel = i == self.list_cur
            hov = rr.collidepoint(mouse_pos)
            pg.draw.rect(surf, (60, 30, 40) if sel else ((36, 40, 58) if hov else (22, 28, 46)), rr, border_radius=6)
            if sel:
                pg.draw.rect(surf, UI.CRIMSON if self.focus == "list" else UI.GOLD, rr, 2, border_radius=6)
            if k.startswith("_"):
                UI.text(surf, rr.left + 10, rr.centery, items[i][1], 13, UI.GOLD, "ExtraBold", anchor="midleft", shadow=False)
            else:
                cur = RS.current(k)
                pg.draw.rect(surf, tuple(cur["attire_rgb"]), pg.Rect(rr.left + 8, rr.top + 7, 14, 14), border_radius=3)
                UI.text(surf, rr.left + 30, rr.centery, UI.fit(cur["name"], 13, "ExtraBold", 200), 13,
                        UI.WHITE, "ExtraBold", anchor="midleft", shadow=False)
                UI.tag(surf, rr.right - 8, rr.centery, "CREATED" if cur["created"] else "LEGEND",
                       UI.CRIMSON if cur["created"] else (60, 80, 120), 9, anchor="midright")
            self._hits.append((rr, "list", i))
        for d, lbl, x in ((-1, "< PREV", lr.left + 60), (1, "NEXT >", lr.right - 60)):
            br = pg.Rect(0, 0, 90, 24)
            br.center = (x, lr.bottom - 20)
            pg.draw.rect(surf, (40, 48, 70), br, border_radius=6)
            UI.text(surf, br.centerx, br.centery, lbl, 11, UI.WHITE, "ExtraBold", anchor="center", shadow=False)
            self._hits.append((br, "page", d))
        UI.text(surf, lr.centerx, lr.bottom - 20, f"{self.page + 1} / {pages}", 11, UI.MUTED, "Bold", anchor="center", shadow=False)

        rp = UI.panel(surf, pg.Rect(404, 96, 846, 560), alpha=220, radius=10, edge=UI.GOLD, top_rule=UI.GOLD)
        if self.focus == "create":
            self._draw_create(surf, rp, UI, pg, mouse_pos)
        elif self.focus == "import":
            self._draw_import(surf, rp, UI, pg, mouse_pos)
        elif self.selected() is None:
            UI.text(surf, rp.centerx, rp.centery, "PICK A WRESTLER, OR CREATE ONE", 18, UI.MUTED, "ExtraBold", anchor="center")
        else:
            self._draw_fields(surf, rp, UI, pg, mouse_pos, self.selected())
        if self.message:
            UI.text(surf, 640, 670, self.message, 13, UI.GOLD, "ExtraBold", anchor="center", shadow=False)
        UI.hint_bar(surf, [("UP/DOWN", "Choose"), ("LEFT/RIGHT", "Change"), ("ENTER", "Edit / Open"),
                           ("ESC", "Back")])

    def _draw_fields(self, surf, rp, UI, pg, mouse_pos, wid):
        cur = RS.current(wid)
        flds = self.fields(wid)
        self.field_cur %= len(flds)
        well = pg.Rect(rp.left + 14, rp.top + 14, 300, rp.h - 28)
        pg.draw.rect(surf, (14, 18, 30), well, border_radius=8)
        img = self._portrait(wid, cur["base_legend"], well.h - 60)
        if img is not None:
            surf.blit(img, img.get_rect(midbottom=(well.centerx, well.bottom - 44)))
        UI.text(surf, well.centerx, well.bottom - 30, UI.fit(cur["name"], 18, "ExtraBold", well.w - 20), 18, UI.GOLD,
                "ExtraBold", anchor="center")
        if cur["created"]:
            import roster
            UI.text(surf, well.centerx, well.bottom - 12, f"ON THE {roster.ROSTER_BY_ID.get(cur['base_legend'], {}).get('name', '?')} RIG",
                    10, UI.MUTED, "Bold", anchor="center", shadow=False)
        x0, y0, rh = well.right + 16, rp.top + 16, 34
        fw = rp.right - 14 - x0
        for i, (key, label) in enumerate(flds):
            rr = pg.Rect(x0, y0 + i * rh, fw, rh - 5)
            sel = self.focus == "fields" and i == self.field_cur
            pg.draw.rect(surf, (60, 30, 40) if sel else (22, 28, 46), rr, border_radius=6)
            if sel:
                pg.draw.rect(surf, UI.CRIMSON, rr, 2, border_radius=6)
            if key.startswith("_"):
                UI.text(surf, rr.centerx, rr.centery, label, 13, UI.RED if key == "_delete" else UI.GOLD, "ExtraBold",
                        anchor="center", shadow=False)
                self._hits.append((rr, "field", i))
                continue
            UI.text(surf, rr.left + 12, rr.centery, label, 12, UI.MUTED, "ExtraBold", anchor="midleft", shadow=False)
            vx = rr.left + 170
            if key in TEXT_FIELDS:
                val = (self.buf + ("_" if int(pg.time.get_ticks() / 400) % 2 else "")) if self.typing == key and sel else cur[key]
                UI.text(surf, vx, rr.centery, val or "-", 14, UI.WHITE, "ExtraBold", anchor="midleft", shadow=False)
            elif key == "attire_rgb":
                for j, c in enumerate(ATTIRE):
                    sw = pg.Rect(vx + j * 21, rr.top + 5, 18, rr.h - 10)
                    pg.draw.rect(surf, c, sw, border_radius=4)
                    if tuple(c) == tuple(cur["attire_rgb"]):
                        pg.draw.rect(surf, UI.WHITE, sw, 2, border_radius=4)
            elif key.startswith("r"):
                v = cur["ratings"][int(key[1:])]
                UI.pill_bar(surf, pg.Rect(vx, rr.centery - 6, 200, 12), (v - 40) / 59.0,
                            UI.GOLD if v >= 90 else (UI.GREEN if v >= 75 else UI.RED))
                UI.text(surf, vx + 212, rr.centery, str(v), 14, UI.WHITE, "ExtraBold", anchor="midleft", shadow=False)
            else:
                UI.text(surf, vx, rr.centery, str(cur[key]).upper(), 14, UI.WHITE, "ExtraBold", anchor="midleft", shadow=False)
            if key not in TEXT_FIELDS:
                for step, sym, dx in ((-1, "-", rr.right - 66), (1, "+", rr.right - 32)):
                    b = pg.Rect(dx, rr.top + 3, 28, rr.h - 6)
                    pg.draw.rect(surf, (44, 52, 76), b, border_radius=5)
                    UI.text(surf, b.centerx, b.centery, sym, 15, UI.WHITE, "ExtraBold", anchor="center", shadow=False)
                    self._hits.append((b, "adj", (i, step)))
            self._hits.insert(0, (rr, "field", i))

    def _draw_create(self, surf, rp, UI, pg, mouse_pos):
        import roster
        bases = roster.three_d_ids()
        base = bases[self.create["base"] % len(bases)]
        UI.text(surf, rp.left + 20, rp.top + 22, "CREATE A WRESTLER", 20, UI.GOLD, "ExtraBold", anchor="midleft")
        UI.text(surf, rp.left + 20, rp.top + 58, "NAME", 12, UI.MUTED, "ExtraBold", anchor="midleft", shadow=False)
        nr = pg.Rect(rp.left + 20, rp.top + 72, 420, 40)
        pg.draw.rect(surf, (22, 28, 46), nr, border_radius=6)
        pg.draw.rect(surf, UI.CRIMSON, nr, 2, border_radius=6)
        cursor = "_" if int(pg.time.get_ticks() / 400) % 2 else ""
        UI.text(surf, nr.left + 12, nr.centery, (self.create["name"] + cursor) or cursor, 18, UI.WHITE, "ExtraBold",
                anchor="midleft", shadow=False)
        UI.text(surf, rp.left + 20, rp.top + 140, "BODY  (THE LIVE RIG THEY WEAR)", 12, UI.MUTED, "ExtraBold",
                anchor="midleft", shadow=False)
        br = pg.Rect(rp.left + 20, rp.top + 154, 420, 40)
        pg.draw.rect(surf, (22, 28, 46), br, border_radius=6)
        UI.text(surf, br.centerx, br.centery, roster.ROSTER_BY_ID[base]["name"], 17, UI.WHITE, "ExtraBold", anchor="center",
                shadow=False)
        for d, sym, x in ((-1, "<", br.left + 22), (1, ">", br.right - 22)):
            b = pg.Rect(0, 0, 32, 32)
            b.center = (x, br.centery)
            pg.draw.rect(surf, (44, 52, 76), b, border_radius=5)
            UI.text(surf, b.centerx, b.centery, sym, 16, UI.WHITE, "ExtraBold", anchor="center", shadow=False)
            self._hits.append((b, "base", d))
        w = roster.ROSTER_BY_ID[base]
        UI.text(surf, rp.left + 20, rp.top + 214, f"{str(w.get('weight_class', '')).upper()}  •  {str(w.get('ai_style', '')).upper()}"
                f"  •  FINISHER {w.get('finisher', '')}", 12, UI.INK, "Bold", anchor="midleft", shadow=False)
        UI.text(surf, rp.left + 20, rp.top + 246, "TYPE A NAME, LEFT/RIGHT FOR THE BODY, ENTER TO CREATE.", 12, UI.MUTED,
                "Bold", anchor="midleft", shadow=False)
        UI.text(surf, rp.left + 20, rp.top + 266, "EVERYTHING ELSE (ATTIRE, FINISHER, RATINGS) IS EDITED AFTERWARDS.", 12,
                UI.MUTED, "Bold", anchor="midleft", shadow=False)
        ok = pg.Rect(rp.left + 20, rp.top + 300, 200, 40)
        pg.draw.rect(surf, UI.CRIMSON, ok, border_radius=8)
        UI.text(surf, ok.centerx, ok.centery, "CREATE", 16, UI.WHITE, "ExtraBold", anchor="center", shadow=False)
        self._hits.append((ok, "create_ok", 0))
        well = pg.Rect(rp.right - 330, rp.top + 14, 316, rp.h - 28)
        pg.draw.rect(surf, (14, 18, 30), well, border_radius=8)
        img = self._portrait("", base, well.h - 30)
        if img is not None:
            surf.blit(img, img.get_rect(midbottom=(well.centerx, well.bottom - 10)))

    def _draw_import(self, surf, rp, UI, pg, mouse_pos):
        files = RS.exported_files()
        UI.text(surf, rp.left + 20, rp.top + 22, "IMPORT A WRESTLER", 20, UI.GOLD, "ExtraBold", anchor="midleft")
        UI.text(surf, rp.left + 20, rp.top + 50, f"FILES IN {RS.export_dir()}".upper(), 11, UI.MUTED, "Bold",
                anchor="midleft", shadow=False)
        if not files:
            UI.text(surf, rp.centerx, rp.centery, "NO .wrestler.json FILES YET: EXPORT ONE, OR COPY ONE IN", 15,
                    UI.MUTED, "ExtraBold", anchor="center")
        for i, f in enumerate(files[:14]):
            rr = pg.Rect(rp.left + 20, rp.top + 72 + i * 32, rp.w - 40, 28)
            sel = i == self.import_cur % max(1, len(files))
            pg.draw.rect(surf, (60, 30, 40) if sel else (22, 28, 46), rr, border_radius=6)
            if sel:
                pg.draw.rect(surf, UI.CRIMSON, rr, 2, border_radius=6)
            UI.text(surf, rr.left + 12, rr.centery, f.name, 13, UI.WHITE, "ExtraBold", anchor="midleft", shadow=False)
            self._hits.append((rr, "import_file", i))
