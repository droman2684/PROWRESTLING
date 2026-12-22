"""WRC20.2: Title Screen rendering, hero/card disk cache, and roster strip helpers.

Extracted cleanly from `src/exhibition3d.py` to keep the entry point modular while preserving
100% API compatibility (re-exported by `exhibition3d`).
"""
from __future__ import annotations

import os
from pathlib import Path

try:
    from app_paths import get_resource_root, is_frozen_bundle
    ROOT = Path(get_resource_root())
except Exception:
    ROOT = Path(__file__).resolve().parents[2]
    is_frozen_bundle = lambda: False

TITLE_TILES = (
    ("EXHIBITION", "Pick wrestlers & match type", "exhibition"),
    ("CAREER MODE", "Rise to the Hall of Fame", "career"),
    ("TITLE LADDER", "Beat all, dethrone Hogan", "title_ladder"),
    ("FEDERATION", "Book weekly shows & 12 PPVs", "federation"),
    ("ROYAL RUMBLE", "1-4 players, over the top", "rumble"),        # WRC22
    ("ROSTER", "Edit, create, import & export", "roster"),          # WRC13.2-13.4
    ("SETTINGS", "Audio mixer, controls, display", "settings"),     # WRC10.4 / WRC11
    ("DOJO", "6-drill combat tutorial", "dojo"),                    # WRC18.2
    ("QUIT", "Back to the desktop", "quit"),
)


class TitleScreenMixin:
    """Title screen, portrait cache accessors, and roster strip rendering for `Menu`."""

    def _hero(self, lid, h):
        key = (lid, int(h))
        img = self._scaled.get(key)
        if img is None:
            src = self.heroes.get(lid)
            if src is None:
                return None
            w = max(1, int(src.get_width() * h / src.get_height()))
            img = self._scaled[key] = self.pg.transform.smoothscale(src, (w, int(h)))
        return img

    def _card_scaled(self, lid, size):
        key = ("card", lid, size)
        img = self._scaled.get(key)
        if img is None:
            src = self.cards.get(lid)
            if src is None:
                return None
            img = self._scaled[key] = self.pg.transform.smoothscale(src, size)
        return img

    def _ring_logo(self, theme_id, max_size):
        key = ("ring_logo", theme_id, max_size)
        img = self._scaled.get(key)
        if img is None:
            from render3d.ring_themes import ring_logo_path
            p = ring_logo_path(theme_id)
            if not p.exists():
                return None
            raw = self.pg.image.load(str(p))
            sw, sh = raw.get_size()
            sc = min(max_size[0] / max(1, sw), max_size[1] / max(1, sh))
            tw, th = max(1, int(round(sw * sc))), max(1, int(round(sh * sc)))
            out = self.pg.Surface((tw, th), self.pg.SRCALPHA)
            out.blit(self.pg.transform.smoothscale(raw, (tw, th)), (0, 0))
            img = self._scaled[key] = out
        return img

    def _belt_img(self, title_id: str | None, max_size=(180, 92)):
        if not title_id:
            return None
        key = ("belt_img", str(title_id), max_size)
        img = self._scaled.get(key)
        if img is None:
            try:
                from app_paths import get_resource_root
                root = Path(get_resource_root())
            except Exception:
                root = Path(__file__).resolve().parents[1]
            fname_map = {
                "world": ("assets/belts/belt_wwf_heavyweight.png", "assets/ui3d/winged_eagle_belt.png"),
                "ic": ("assets/belts/belt_wwf_intercontinental.png", "assets/ui3d/winged_eagle_belt.png"),
                "tag": ("assets/belts/belt_wwf_tag_team.png", "assets/ui3d/winged_eagle_belt.png"),
            }
            raw = None
            for rel in fname_map.get(str(title_id), ("assets/ui3d/winged_eagle_belt.png",)):
                p = root / rel
                if p.exists():
                    try:
                        raw = self.pg.image.load(str(p))
                        break
                    except Exception:
                        pass
            if raw is None:
                return None
            # Strip #FF00FF chroma-key background from belt art cleanly (display-mode safe)!
            rgba = self.pg.Surface(raw.get_size(), self.pg.SRCALPHA)
            rgba.blit(raw, (0, 0))
            try:
                import numpy as _np
                arr_rgb = self.pg.surfarray.pixels3d(rgba)
                arr_a = self.pg.surfarray.pixels_alpha(rgba)
                mag = (arr_rgb[:, :, 0] > 210) & (arr_rgb[:, :, 1] < 75) & (arr_rgb[:, :, 2] > 210)
                arr_a[mag] = 0
                del arr_rgb, arr_a
            except Exception:
                rgba.set_colorkey((255, 0, 255))
            sw, sh = rgba.get_size()
            sc = min(max_size[0] / max(1, sw), max_size[1] / max(1, sh))
            tw, th = max(1, int(round(sw * sc))), max(1, int(round(sh * sc)))
            out = self.pg.Surface((tw, th), self.pg.SRCALPHA)
            out.blit(self.pg.transform.smoothscale(rgba, (tw, th)), (0, 0))
            img = self._scaled[key] = out
        return img

    def _rivalry_bust(self, lid: str, size: tuple[int, int]):
        """Aspect-preserving head-and-shoulders studio crop for 2K17 Calendar rivalry cards."""
        key = ("riv_bust", lid, size)
        img = self._scaled.get(key)
        if img is None:
            tw, th = max(4, int(size[0])), max(4, int(size[1]))
            src = self.heroes.get(lid) or self.cards.get(lid)
            from_hero = lid in self.heroes
            # WRC16.4: Fall back to disk portrait cache so Calendar rivalry tiles always show wrestler art
            if src is None:
                from pathlib import Path
                try:
                    cdirs = [_menu_cache_dir(), Path(__file__).resolve().parents[1] / "assets" / "ui3d" / "menu_cache",
                             Path(__file__).resolve().parents[1] / "build" / "menu_cache"]
                except Exception:
                    cdirs = []
                for cdir in cdirs:
                    for fn, is_h in ((f"hero_{lid}.png", True), (f"card_{lid}.png", False)):
                        p = cdir / fn
                        if p.exists():
                            try:
                                loaded = self.pg.image.load(str(p))
                                src = loaded.convert_alpha() if self.pg.display.get_surface() else loaded
                                from_hero = is_h
                                break
                            except Exception:
                                pass
                    if src is not None:
                        break
            if src is None:
                return None
            sw, sh = src.get_size()
            # Crop the upper 44% (head & shoulders) centered horizontally, preserving aspect ratio!
            crop_h = max(1, int(sh * (0.44 if from_hero else 0.65)))
            crop_w = max(1, int(round(crop_h * (tw / max(1, th)))))
            if crop_w > sw:
                crop_w = sw
                crop_h = max(1, int(round(crop_w * (th / max(1, tw)))))
            cx = sw // 2
            top = int(sh * 0.02) if from_hero else int(sh * 0.04)
            crect = self.pg.Rect(max(0, cx - crop_w // 2), min(max(0, sh - crop_h), top), crop_w, min(sh, crop_h))
            out = self.pg.Surface((tw, th), self.pg.SRCALPHA)
            # Moody dark charcoal portrait backdrop behind transparent hero bust
            for y in range(th):
                k = y / max(1, th - 1)
                cv = int(46 - 24 * k)
                self.pg.draw.line(out, (cv, cv + 2, cv + 6, 255), (0, y), (tw, y))
            out.blit(self.pg.transform.smoothscale(src.subsurface(crect), (tw, th)), (0, 0))
            img = self._scaled[key] = out
        return img

    def _name(self, lid):
        e = next((e for e in self.legends if e["id"] == lid), {})
        return str(e.get("name", lid)).upper(), str(e.get("nickname", "")).upper()

    def _draw_roster_strip(self, surf, t, cursor, p1_pick=None, step=0, store=None, taken=None):
        """Render all live 3D legends cleanly inside 1280px (single strip for <=12; crisp 2-row
        broadcast grid for 13+ legends with portrait thumbnails & stacked names)."""
        pg, UI = self.pg, self.UI
        n = len(self.legends)
        taken_set = set(taken or ())
        if step == 1 and p1_pick is not None:
            taken_set.add(p1_pick)
        if os.environ.get("FPSPW_PURE_2D") == "1" and n > 0:
            # Clean, clutter-free Arcade Name Cycler instead of showing all 28 portraits at once!
            from ratings import get_ratings as _gr
            from ui_mouse import draw_pill_button
            e = self.legends[cursor % n]
            prev_e = self.legends[(cursor - 1) % n]
            next_e = self.legends[(cursor + 1) % n]
            sel_col = UI.GOLD if step == 0 else UI.RED
            bar = pg.Rect(150, 488, 980, 146)
            UI.panel(surf, bar, alpha=216, radius=12, edge=sel_col, top_rule=sel_col)
            # Clickable < PREV and NEXT > buttons
            btn_prev = pg.Rect(bar.left + 18, bar.centery - 28, 128, 56)
            btn_next = pg.Rect(bar.right - 146, bar.centery - 28, 128, 56)
            draw_pill_button(surf, pg, UI, btn_prev, "<  PREV", hovered=btn_prev.collidepoint(self.mouse_pos),
                             accent=(48, 86, 168), text_size=16, radius=8)
            draw_pill_button(surf, pg, UI, btn_next, "NEXT  >", hovered=btn_next.collidepoint(self.mouse_pos),
                             accent=(48, 86, 168), text_size=16, radius=8)
            self.hits.add(btn_prev, "ex_cycle_wrestler", -1, priority=3, tooltip=f"Previous: {prev_e['name']} (Left Arrow)")
            self.hits.add(btn_next, "ex_cycle_wrestler", 1, priority=3, tooltip=f"Next: {next_e['name']} (Right Arrow)")
            # Subtle neighbor name hints
            UI.text(surf, btn_prev.centerx, btn_prev.bottom + 8, str(prev_e["name"]).upper()[:16],
                    11, UI.MUTED, "SemiBold", anchor="midtop", shadow=False)
            UI.text(surf, btn_next.centerx, btn_next.bottom + 8, str(next_e["name"]).upper()[:16],
                    11, UI.MUTED, "SemiBold", anchor="midtop", shadow=False)
            # Center active wrestler name + counter + OVR + confirm button
            rat = _gr(e["id"])
            nm = str(e["name"]).upper()
            nick = str(e.get("nickname", "")).upper()
            fin = str(e.get("finisher", "")).upper()
            UI.text(surf, bar.centerx, bar.top + 14, f"ROSTER  {cursor + 1} / {n}   •   OVR {rat.ovr}",
                    13, UI.GOLD, "ExtraBold", anchor="midtop", shadow=False)
            UI.text(surf, bar.centerx, bar.top + 36, nm, 34, UI.WHITE, "ExtraBold", anchor="midtop")
            sub_line = f"{nick}   •   FINISHER: {fin}" if (nick and fin) else (nick or fin)
            if sub_line:
                UI.text(surf, bar.centerx, bar.top + 78, sub_line, 13, UI.MUTED, "SemiBold", anchor="midtop", shadow=False)
            btn_ok = pg.Rect(bar.centerx - 124, bar.bottom - 38, 248, 30)
            ok_lbl = "LOCK IN PLAYER 1  [ENTER]" if step == 0 else "CONFIRM SELECTION  [ENTER]"
            draw_pill_button(surf, pg, UI, btn_ok, ok_lbl, hovered=btn_ok.collidepoint(self.mouse_pos),
                             accent=(42, 146, 78), text_size=12, radius=6)
            self.hits.add(btn_ok, "ex_pick_wrestler", cursor, priority=3, tooltip=f"Select {e['name']}")
            return
        if n >= 13:
            cols = (n + 1) // 2
            gap_x, gap_y = (5 if cols >= 10 else (6 if cols >= 9 else 8)), 8
            cw = min(172, (1248 - (cols - 1) * gap_x) // max(1, cols))
            ch = 104
            y_top = 442
            for row in range(2):
                row_items = list(range(row * cols, min(n, (row + 1) * cols)))
                rc = len(row_items)
                x0 = 640 - (rc * cw + (rc - 1) * gap_x) // 2
                ry = y_top + row * (ch + gap_y)
                for col_i, i in enumerate(row_items):
                    e = self.legends[i]
                    sel = i == cursor
                    sel_col = UI.GOLD if step == 0 else UI.RED
                    rect = UI.card(surf, pg.Rect(x0 + col_i * (cw + gap_x), ry, cw, ch),
                                   selected=sel, t=t, sel_col=sel_col)
                    pic_h = rect.h - 12
                    pic_w = min(74, int(pic_h * 0.80), int(cw * 0.41))
                    pic = pg.Rect(rect.left + 5, rect.top + 6, pic_w, pic_h)
                    shot = self._card_scaled(e["id"], pic.size)
                    if shot is not None:
                        if i in taken_set:
                            dim = shot.copy()
                            dim.set_alpha(110)
                            surf.blit(dim, pic)
                        else:
                            surf.blit(shot, pic)
                    pg.draw.rect(surf, (6, 10, 24), pic, 1)
                    # Stacked crisp 2-line name on the right half of the card
                    tx = pic.right + 5
                    max_tw = rect.right - tx - 4
                    words = str(e["name"]).upper().split()
                    if len(words) >= 2:
                        mid = max(1, len(words) // 2)
                        lines = [" ".join(words[:mid]), " ".join(words[mid:])]
                    else:
                        lines = [words[0]]
                    name_px = 14 if cols <= 8 else 12
                    while name_px > 8 and any(UI.text_w(ln, name_px, "ExtraBold") > max_tw for ln in lines):
                        name_px -= 1
                    col_txt = UI.GOLD if sel else (UI.MUTED if i in taken_set else UI.WHITE)
                    if len(lines) == 1:
                        UI.text(surf, tx, rect.centery, lines[0], name_px, col_txt, "ExtraBold", anchor="midleft")
                    else:
                        UI.text(surf, tx, rect.centery - int(name_px * 0.58), lines[0], name_px,
                                col_txt, "ExtraBold", anchor="midleft")
                        UI.text(surf, tx, rect.centery + int(name_px * 0.58), lines[1], name_px,
                                col_txt, "ExtraBold", anchor="midleft")
                    if i in taken_set:
                        t_lbl = "P1" if i == p1_pick else "PICKED"
                        UI.tag(surf, pic.left + 4, pic.top + 12, t_lbl, UI.BLUE if i == p1_pick else (70, 86, 128), 10)
                    elif store is not None:
                        titles = store.champion_titles_for(e["id"])
                        if titles > 0:
                            UI.tag(surf, rect.right - 4, rect.top + 12, f"{titles}x", (184, 132, 20), 10, anchor="midright")
                    from ratings import get_ratings as _gr
                    self.hits.add(rect, "ex_pick_wrestler", i, priority=2,
                                  tooltip=f"Click to select {e['name']}  (OVR {_gr(e['id']).ovr})")
            return

        gap = 6 if n >= 12 else (8 if n >= 10 else (12 if n >= 7 else 16))
        cw = min(150, (1232 - (n - 1) * gap) // max(1, n))
        ch = 192
        x0 = 640 - (n * cw + (n - 1) * gap) // 2
        base_px = 14 if cw < 126 else (15 if cw < 145 else 17)
        for i, e in enumerate(self.legends):
            sel = i == cursor
            sel_col = UI.GOLD if step == 0 else UI.RED
            rect = UI.card(surf, pg.Rect(x0 + i * (cw + gap), 454, cw, ch), selected=sel, t=t, sel_col=sel_col)
            pic = pg.Rect(rect.left + 6, rect.top + 6, rect.w - 12, rect.h - 42)
            shot = self._card_scaled(e["id"], pic.size)
            if shot is not None:
                if step == 1 and p1_pick is not None and i == p1_pick:
                    dim = shot.copy()
                    dim.set_alpha(110)
                    surf.blit(dim, pic)
                else:
                    surf.blit(shot, pic)
            pg.draw.rect(surf, (6, 10, 24), pic, 1)
            lbl = str(e["name"]).upper()
            name_px = base_px
            while name_px > 10 and UI.text_w(lbl, name_px, "ExtraBold") > cw - 8:
                name_px -= 1
            UI.text(surf, rect.centerx, rect.bottom - 18, lbl, name_px,
                    UI.GOLD if sel else UI.WHITE, "ExtraBold", anchor="center")
            if step == 1 and p1_pick is not None and i == p1_pick:
                UI.tag(surf, pic.left + 6, pic.top + 14, "P1", UI.BLUE, 13)
            elif store is not None:
                titles = store.champion_titles_for(e["id"])
                if titles > 0:
                    UI.tag(surf, pic.right - 4, pic.top + 13, f"{titles}x WWF", (184, 132, 20), 11, anchor="midright")
            from ratings import get_ratings as _gr
            self.hits.add(rect, "ex_pick_wrestler", i, priority=2,
                          tooltip=f"Click to select {e['name']}  (OVR {_gr(e['id']).ovr})")

    # ---- title ------------------------------------------------------------------------------
    def draw_title(self, surf, t, cursor, store=None, fed_store=None, career_store=None, mouse_pos=(-1, -1)):
        pg, UI = self.pg, self.UI
        self.hits.clear()
        self.mouse_pos = mouse_pos
        if os.environ.get("FPSPW_PURE_2D") == "1":
            # Clean, fast 2D HD Arcade Title Screen WITH the full broadcast clipart tiles!
            UI.header(surf, "EMPIRE SPORTS PRO WRESTLING", "2D HD ARCADE EDITION")
            UI.logo(surf, (640, 212), 450)
            a, b = (self._name(x)[0] for x in self.featured)
            UI.text(surf, 640, 366, f"FEATURED MATCHUP:  {a}  VS  {b}", 16, UI.GOLD, "ExtraBold", anchor="center")
            pg.draw.line(surf, (44, 68, 118), (180, 392), (1100, 392), 1)
            tw, th, gap = 220, 196, 14
            total_w = len(TITLE_TILES) * tw + (len(TITLE_TILES) - 1) * gap
            x0, y0 = 640 - total_w // 2, 418
            for i, (title, sub, ic) in enumerate(TITLE_TILES):
                card_r = pg.Rect(x0 + i * (tw + gap), y0, tw, th)
                hov = card_r.collidepoint(mouse_pos)
                sel = (i == cursor) or hov
                rect = UI.card(surf, card_r, selected=sel, t=t)
                self.hits.add(rect, "main_tile", i, priority=1)
                well = pg.Rect(rect.left + 10, rect.top + 10, rect.w - 20, 116)
                if not UI.tile_art(surf, ic, well, selected=sel, radius=8):
                    pg.draw.rect(surf, (30, 44, 96) if sel else (20, 30, 66), well, border_radius=8)
                    UI.icon(surf, ic, well.center, 58, UI.GOLD if sel else UI.WHITE)
                if ic == "career" and career_store is not None and career_store.state is not None:
                    cst = career_store.state
                    UI.tag(surf, well.right - 6, well.top + 14, f"Y{cst.year} M{cst.month} OVR{cst.ovr}", (184, 132, 20), 10, anchor="midright")
                elif ic == "title_ladder" and store is not None and store.active_run is not None and not store.active_run.reign_ended:
                    run = store.active_run
                    badge = "CHAMPION" if run.is_champion else f"RUNG {run.current_idx + 1}/{run.total_rungs}"
                    UI.tag(surf, well.right - 6, well.top + 14, badge,
                           (184, 132, 20) if run.is_champion else UI.RED, 11, anchor="midright")
                elif ic == "federation" and fed_store is not None and fed_store.state is not None:
                    fst = fed_store.state
                    badge = f"PPV: {fst.show_name()[:11]}" if fst.is_ppv else f"Y{fst.year} M{fst.month} W{fst.week}"
                    UI.tag(surf, well.right - 6, well.top + 14, badge,
                           (184, 132, 20) if fst.is_ppv else UI.BLUE, 11, anchor="midright")
                UI.text(surf, rect.left + 12, well.bottom + 8, title, 23, UI.GOLD if sel else UI.WHITE, "ExtraBold")
                UI.text(surf, rect.left + 12, well.bottom + 38, sub, 13, UI.MUTED, "SemiBold", shadow=False)
            UI.hint_bar(surf, [("CLICK / ENTER", "Select"), ("ARROWS", "Navigate"), ("ESC", "Quit")])
            return
        UI.stage_backdrop(surf, "", brand_logo=None, accent=UI.CRIMSON, is_ppv=False)
        UI.header(surf, "EMPIRE SPORTS PRO WRESTLING", "3D CHAMPIONSHIP EDITION")
        a, b = (self._name(x)[0] for x in self.featured)
        # Dual featured heroes flanking the backlit Titantron logo (2K25/2K26 showcase framing)
        hero_l = self._hero(self.featured[0], 540)
        hero_r = self._hero(self.featured[1], 540)
        if hero_l is not None:
            surf.blit(hero_l, hero_l.get_rect(midbottom=(235, 650)))
        if hero_r is not None:
            surf.blit(hero_r, hero_r.get_rect(midbottom=(1045, 650)))
        UI.logo(surf, (640, 212), 450)
        UI.text(surf, 640, 356, f"FEATURED MATCHUP   •   {a}   VS   {b}", 17, UI.INK, "ExtraBold", anchor="center")
        gap, th = 14, 194
        tw = min(220, (1240 - (len(TITLE_TILES) - 1) * gap) // len(TITLE_TILES))
        total_w = len(TITLE_TILES) * tw + (len(TITLE_TILES) - 1) * gap
        x0, y0 = (1280 - total_w) // 2, 424
        for i, (title, sub, ic) in enumerate(TITLE_TILES):
            card_r = pg.Rect(x0 + i * (tw + gap), y0, tw, th)
            hov = card_r.collidepoint(mouse_pos)
            sel = (i == cursor) or hov
            rect = UI.card(surf, card_r, selected=sel, t=t, sel_col=UI.CRIMSON)
            self.hits.add(rect, "main_tile", i, priority=1)
            well = pg.Rect(rect.left + 10, rect.top + 10, rect.w - 20, 114)
            if not UI.tile_art(surf, ic, well, selected=sel, radius=6):
                pg.draw.rect(surf, (46, 22, 28) if sel else (24, 26, 34), well, border_radius=6)
                UI.icon(surf, ic, well.center, 62, UI.WHITE)
            if ic == "career" and career_store is not None and career_store.state is not None:
                cst = career_store.state
                UI.tag(surf, well.right - 6, well.top + 14, f"Y{cst.year} M{cst.month} OVR{cst.ovr}", (184, 132, 20), 10, anchor="midright")
            elif ic == "title_ladder" and store is not None and store.active_run is not None and not store.active_run.reign_ended:
                run = store.active_run
                badge = "CHAMPION" if run.is_champion else f"RUNG {run.current_idx + 1}/{run.total_rungs}"
                UI.tag(surf, well.right - 6, well.top + 14, badge,
                       (184, 132, 20) if run.is_champion else UI.CRIMSON, 11, anchor="midright")
            elif ic == "federation" and fed_store is not None and fed_store.state is not None:
                fst = fed_store.state
                badge = f"PPV: {fst.show_name()[:11]}" if fst.is_ppv else f"Y{fst.year} M{fst.month} W{fst.week}"
                UI.tag(surf, well.right - 6, well.top + 14, badge,
                       (184, 132, 20) if fst.is_ppv else UI.CRIMSON, 11, anchor="midright")
            tpx = 22
            while tpx > 12 and UI.text_w(title, tpx, "ExtraBold") > rect.w - 18:
                tpx -= 1
            UI.text(surf, rect.left + 10, well.bottom + 8, title, tpx, UI.WHITE, "ExtraBold")
            UI.text(surf, rect.left + 12, well.bottom + 36, UI.fit(sub, 12, "SemiBold", rect.w - 20), 12,
                    (242, 226, 226) if sel else UI.MUTED, "SemiBold", shadow=False)
        UI.controller_footer(surf, [("A", "Select"), ("LEFT/RIGHT", "Navigate"), ("B", "Quit")])



_MENU_CACHE_VER = 1


def _menu_cache_dir() -> Path:
    return ROOT / "build" / "live" / "cache"


def _hd2d_available() -> bool:
    """The archived HYBRID HD-2D view (F6) needs its atlas, which the release build leaves out (WRC14.4)."""
    from render3d import hybrid_hd2d as _H2D
    try:
        return _H2D._atlas_root().exists()
    except Exception:
        return False


def _legend_source_sig(lid: str, size: tuple[int, int]) -> list:
    from render3d import attire, live_rig
    live_dir = ROOT / "build" / "live"
    base = live_rig.ALIASES.get(lid, lid)                  # WRC13.3: created wrestlers wear a legend's rig
    npz = live_dir / f"{base}.npz"
    tex = live_rig.tex_path(base)
    rgb, trim = attire.attire_pair_of(lid)
    try:
        from render3d import entrance3d as _E3s
        epose = _E3s.get_profile(lid).pose_style
    except Exception:
        epose = ""
    if rgb is not None or trim is not None:
        return [_MENU_CACHE_VER, int(size[0]), int(size[1]), base,
                list(rgb) if rgb is not None else None,
                list(trim) if trim is not None else None,
                epose,
                int(tex.stat().st_mtime_ns) if tex.exists() else 0]
    ns = npz.stat() if npz.exists() else None
    ts = tex.stat() if tex.exists() else None
    if is_frozen_bundle():
        return [_MENU_CACHE_VER, int(size[0]), int(size[1])]
    return [
        _MENU_CACHE_VER,
        int(size[0]),
        int(size[1]),
        int(ns.st_mtime_ns) if ns else 0,
        int(ns.st_size) if ns else 0,
        int(ts.st_mtime_ns) if ts else 0,
        int(ts.st_size) if ts else 0,
    ]


def _load_menu_cache_meta() -> dict:
    import json
    p = _menu_cache_dir() / "menu_cache_meta.json"
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_menu_cache_meta(meta: dict) -> None:
    import json
    cdir = _menu_cache_dir()
    try:
        cdir.mkdir(parents=True, exist_ok=True)
        (cdir / "menu_cache_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    except Exception:
        pass


def render_cards(ctx, legends, size=(300, 400), renderer=None, on_progress=None, use_cache: bool = True):
    """In-ring screenshots for the fighter select: each wrestler alone in the ring, in his fighting
    stance, turned a little toward a low broadcast camera. Cached on disk per .npz/_tex0 fingerprint."""
    import math
    import pygame
    from render3d import arena, footwork as FW
    from render3d.live_rig import get_live_rig
    from render3d.renderer import Camera, WrestlingRenderer

    cdir = _menu_cache_dir()
    meta = _load_menu_cache_meta() if use_cache else {}
    cards_meta = meta.setdefault("cards", {}) if use_cache else {}
    out = {}
    missing = []
    for e in legends:
        lid = e["id"]
        sig = _legend_source_sig(lid, size)
        cpath = cdir / f"card_{lid}.png"
        if use_cache and cpath.exists() and (is_frozen_bundle() or cards_meta.get(lid) == sig):
            try:
                out[lid] = pygame.image.load(str(cpath))
                continue
            except Exception:
                pass
        missing.append((e, sig, cpath))

    if not missing:
        return out

    prev_size = tuple(getattr(renderer, "out_size", renderer.size)) if renderer is not None else None
    rr = renderer if renderer is not None else WrestlingRenderer(ctx, size=size)
    if renderer is not None:
        rr.resize(size)
    F = arena.MAT_H
    az = -62.0
    cdir.mkdir(parents=True, exist_ok=True)
    for idx, (e, sig, cpath) in enumerate(missing):
        lid = e["id"]
        if on_progress is not None:
            on_progress(idx / max(1, len(missing)), f"Rendering card: {e.get('name', lid)}")
        rig = get_live_rig(lid)
        base, bfeet = FW._base_feet(rig)
        skin = rig.skin_mats(base, feet=bfeet)
        item = {"legend": lid, "skin": skin, "foot": (0.0, 0.0, F), "facing": math.radians(az) + 0.45}
        # high enough that the ringside rows fall below the frame (they would block his legs)
        cam = Camera(target=(0.0, 0.0, F + 37.0), azimuth_deg=az, elevation_deg=24.0, half_height=46.0)
        rr.render(cam, [], live=[item], sprites=[{"shadow_only": True, "foot": (0.0, 0.0, F), "floor_z": F}])
        img = pygame.transform.flip(pygame.image.frombytes(rr.read_pixels(), size, "RGB"), False, True)
        out[lid] = img
        if use_cache:
            try:
                pygame.image.save(img, str(cpath))
                cards_meta[lid] = sig
            except Exception:
                pass
    if renderer is not None and prev_size is not None:
        rr.resize(prev_size)
    if use_cache:
        _save_menu_cache_meta(meta)
    return out


def render_heroes(ctx, legends, size=(380, 560), renderer=None, on_progress=None, use_cache: bool = True):
    """Full-length cut-outs (transparent background) of each wrestler in his stance, for the title
    and the fighter select. Cached on disk per .npz/_tex0 fingerprint."""
    import math
    import pygame
    from render3d import arena, footwork as FW
    from render3d.live_rig import get_live_rig
    from render3d.renderer import Camera, WrestlingRenderer

    cdir = _menu_cache_dir()
    meta = _load_menu_cache_meta() if use_cache else {}
    heroes_meta = meta.setdefault("heroes", {}) if use_cache else {}
    out = {}
    missing = []
    for e in legends:
        lid = e["id"]
        sig = list(_legend_source_sig(lid, size)) + ["sigpose_v2"]
        hpath = cdir / f"hero_{lid}.png"
        if use_cache and hpath.exists() and (is_frozen_bundle() or heroes_meta.get(lid) == sig):
            try:
                out[lid] = pygame.image.load(str(hpath))
                continue
            except Exception:
                pass
        missing.append((e, sig, hpath))

    if not missing:
        return out

    prev_size = tuple(getattr(renderer, "out_size", renderer.size)) if renderer is not None else None
    rr = renderer if renderer is not None else WrestlingRenderer(ctx, size=size)
    if renderer is not None:
        rr.resize(size)
    F = arena.MAT_H
    az = -72.0
    cdir.mkdir(parents=True, exist_ok=True)
    for idx, (e, sig, hpath) in enumerate(missing):
        lid = e["id"]
        if on_progress is not None:
            on_progress(idx / max(1, len(missing)), f"Rendering portrait: {e.get('name', lid)}")
        rig = get_live_rig(lid)
        # WRC18.3: Pose each legend in their signature entrance pose instead of uniform boxing stance
        try:
            from render3d import entrance3d as _E3
            prof = _E3.get_profile(lid)
            p_joints = _E3._signature_pose_joints(prof.pose_style, 0.35)
            skin = rig.skin_mats(p_joints, ground=True)
            fist_pair = (0.25, 0.25) if prof.pose_style in ("cup_ear_flex", "arms_wide", "deadman_raise", "arms_out_cocky") else (0.85, 0.85)
        except Exception:
            base, bfeet = FW._base_feet(rig)
            skin = rig.skin_mats(base, feet=bfeet)
            fist_pair = (1.0, 1.0)
        item = {"legend": lid, "skin": skin, "foot": (0.0, 0.0, F), "facing": math.radians(az) + 0.45,
                "fist": fist_pair}
        cam = Camera(target=(0.0, 0.0, F + rig.height * 0.5), azimuth_deg=az, elevation_deg=6.0,
                     half_height=rig.height * 0.56)
        rr.render(cam, [], live=[item], draw_world=False, clear=(0.0, 0.0, 0.0, 0.0))
        img = pygame.transform.flip(pygame.image.frombytes(rr.read_pixels(4), size, "RGBA"), False, True)
        out[lid] = img
        if use_cache:
            try:
                pygame.image.save(img, str(hpath))
                heroes_meta[lid] = sig
            except Exception:
                pass
    if renderer is not None and prev_size is not None:
        rr.resize(prev_size)
    if use_cache:
        _save_menu_cache_meta(meta)
    return out




def _load_pure2d_cards_and_heroes(legends, r2d, on_progress=None):
    """Instant zero-OpenGL card & hero portrait loader for Pure 2D Arcade mode."""
    import pygame
    cdir = _menu_cache_dir()
    cards = {}
    heroes = {}
    total = max(1, len(legends))
    for i, e in enumerate(legends):
        lid = e["id"]
        if on_progress is not None:
            on_progress(i / total, f"Loading legend: {e.get('name', lid)}")
        cpath = cdir / f"card_{lid}.png"
        hpath = cdir / f"hero_{lid}.png"
        if cpath.exists():
            try:
                cards[lid] = pygame.image.load(str(cpath)).convert()
            except Exception:
                cards[lid] = None
        if hpath.exists():
            try:
                heroes[lid] = pygame.image.load(str(hpath)).convert_alpha()
            except Exception:
                heroes[lid] = None
        if cards.get(lid) is None or heroes.get(lid) is None:
            got = r2d.fighters.get_frame(lid, "idle", 0.0, True)
            if got is not None:
                f_img = got[0]
                if heroes.get(lid) is None:
                    h_surf = pygame.Surface((380, 560), pygame.SRCALPHA)
                    sc = min(340.0 / max(1, f_img.get_width()), 510.0 / max(1, f_img.get_height()))
                    sw, sh = max(1, int(f_img.get_width() * sc)), max(1, int(f_img.get_height() * sc))
                    scaled = pygame.transform.smoothscale(f_img, (sw, sh))
                    h_surf.blit(scaled, ((380 - sw) // 2, 540 - sh))
                    heroes[lid] = h_surf
                if cards.get(lid) is None:
                    c_surf = pygame.Surface((260, 260)).convert()
                    c_surf.fill((16, 26, 48))
                    sc = min(220.0 / max(1, f_img.get_width()), 230.0 / max(1, f_img.get_height()))
                    sw, sh = max(1, int(f_img.get_width() * sc)), max(1, int(f_img.get_height() * sc))
                    scaled = pygame.transform.smoothscale(f_img, (sw, sh))
                    c_surf.blit(scaled, ((260 - sw) // 2, 248 - sh))
                    cards[lid] = c_surf
    return cards, heroes



