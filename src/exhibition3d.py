r"""FPS:PW 3D - Exhibition & WWF Heavyweight Championship Title Ladder.

The 3D-only version of Front Page Sports: Pro Wrestling, with menus in the broadcast-studio look
of Front Page Sports Baseball Pro (render3d.studio_ui):
    title (EXHIBITION / TITLE LADDER / QUIT)
      - EXHIBITION   -> pick your wrestler & CPU opponent -> match type (REGULAR / STEEL CAGE) -> match
      - TITLE LADDER -> pick your challenger -> climb 7 clone-free rungs from WWF Superstars through
                        Survivor Series (Steel Cage) & Royal Rumble to WrestleMania for the Winged
                        Eagle WWF World Heavyweight Championship, then defend the belt!

The fighter select shows real in-ring screenshots of each wrestler, and full-length cut-outs of the
picks, rendered live from the 3D models at startup (render_cards / render_heroes).

Only legends with a live 3D model (build/live/<id>.npz, tools/blender3d/export_live_rig.py) are on
offer; the match uses the prototype's rules and animation (src/prototype.py, render3d.live_rig):
    A punch   B kick   Y run the ropes (running: A clothesline, B dropkick)   X lock-up (mash; A / B / X,
    stick toward + A / B / X, Y Irish whip; a full SPECIAL meter puts the finisher on X)
    X on a downed opponent: cover      Steel cage: Y at the wall climbs, mash Y on top to escape
    Classic feel (default; F4 switches to Methodical from the next match) adds the 2D game's buttons:
    finisher and taunt buttons, and over a downed man A pull-up, B stomp / knee drop (stick) / elbow
    (stick down), Y elbow / fist drop (stick up) / leg drop (stick), X pin, X + stick up a hold
    Esc in a match: back to fighter select / ladder hub

    .venv\Scripts\python src\exhibition3d.py             (or launch_exhibition_3d.bat)
    .venv\Scripts\python src\exhibition3d.py --ladder    (or launch_title_ladder_3d.bat)
"""
from __future__ import annotations

import math
import os
import random
import sys
import time
from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parent
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))
try:
    from app_paths import get_resource_root, is_frozen_bundle, install_crash_handler
    ROOT = Path(get_resource_root())
except Exception:
    ROOT = Path(__file__).resolve().parents[1]
    is_frozen_bundle = lambda: False
    install_crash_handler = lambda: None
from version import GAME_TITLE, __version__

SIZE = (1280, 720)
DT = 1.0 / 60.0

TITLE_TILES = (
    ("EXHIBITION", "Pick wrestlers & match type", "exhibition"),
    ("CAREER MODE", "Rise to the Hall of Fame", "career"),
    ("TITLE LADDER", "WWF Heavyweight Championship", "title_ladder"),
    ("FEDERATION", "Book weekly shows & 12 PPVs", "federation"),
    ("ROSTER", "Edit, create, import & export", "roster"),          # WRC13.2-13.4
    ("SETTINGS", "Audio mixer, controls, display", "settings"),     # WRC10.4 / WRC11
    ("DOJO", "6-drill combat tutorial", "dojo"),                    # WRC18.2
    ("QUIT", "Back to the desktop", "quit"),
)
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


class Menu:
    """Broadcast-studio 3D menus (Title, Select, Match Type, WWF Title Ladder Hub & Champion Hub)."""

    def __init__(self, legends, cards, heroes):
        import pygame
        from render3d import studio_ui as UI
        self.pg, self.UI = pygame, UI
        self.legends = legends                    # roster entries
        self.cards = cards                        # id -> in-ring screenshot (render_cards)
        self.heroes = heroes                      # id -> full-length cut-out, RGBA (render_heroes)
        ids = [e["id"] for e in legends]
        self.featured = random.sample(ids, 2) if len(ids) >= 2 else ids * 2
        self._scaled = {}
        from ui_mouse import UiHitMap
        self.hits = UiHitMap()
        self.mouse_pos = (-1, -1)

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
            UI.text(surf, rect.left + 12, well.bottom + 8, title, 22, UI.WHITE, "ExtraBold")
            UI.text(surf, rect.left + 12, well.bottom + 36, UI.fit(sub, 12, "SemiBold", rect.w - 20), 12,
                    (242, 226, 226) if sel else UI.MUTED, "SemiBold", shadow=False)
        UI.controller_footer(surf, [("A", "Select"), ("LEFT/RIGHT", "Navigate"), ("B", "Quit")])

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
        UI.header(surf, TL.CHAMPIONSHIP_NAME, "CHOOSE YOUR CHALLENGER  \u2022  7-RUNG LADDER")
        bk_r = pg.Rect(28, 54, 96, 26)
        draw_pill_button(surf, pg, UI, bk_r, "< MENU", hovered=bk_r.collidepoint(mouse_pos), accent=(56, 68, 102), text_size=10)
        self.hits.add(bk_r, "ex_back_main", None, priority=5, tooltip="Return to Main Menu")
        st_r = pg.Rect(1252 - 168, 54, 168, 26)
        draw_pill_button(surf, pg, UI, st_r, "START LADDER >", hovered=st_r.collidepoint(mouse_pos), accent=(42, 146, 78), text_size=11)
        self.hits.add(st_r, "ladder_start", None, priority=5, tooltip="Begin 7-Rung Title Ladder with selected Legend")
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
            (1, champ_id, 1052, "WWF CHAMPION (RUNG 7)", (192, 138, 22)),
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
        UI.text(surf, 640, 304, f"DEFEAT ALL {len(opps)} LEGENDS TO WIN THE BELT", 15, UI.INK, "SemiBold", anchor="center")
        UI.text(surf, 640, 326, "INCLUDES SURVIVOR SERIES STEEL CAGE & WRESTLEMANIA MAIN EVENT", 13,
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

    # ---- WWF Title Ladder Hub (7-rung climb) ------------------------------------------------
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

        # Left column: 7-rung championship ladder (top = Rung 7 WrestleMania, bottom = Rung 1)
        lx, lw = 34, 588
        rungs = list(run.rungs)
        n = max(1, len(rungs))
        rh = 68 if n <= 7 else max(52, 520 // n)
        gap = 8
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
            UI.text(surf, tx, rect.top + 8, rung["rank"], 13, rank_col, "ExtraBold", shadow=False)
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

        UI.hint_bar(surf, [("CLICK / ENTER", "Confirm"), ("LEFT/RIGHT", "Choose Action"), ("ESC", "Main Menu")])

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
            ("STANDARD", "reset", bool(cr is None or cr.is_default())),
        ]
        rp_w, rp_g = 118, 8
        rp_x0 = 640 - (len(rule_pills) * rp_w + (len(rule_pills) - 1) * rp_g) // 2
        UI.text(surf, 640, rule_y - 12, "CUSTOM MATCH RULES (OPTIONAL)", 11, UI.MUTED, "ExtraBold", anchor="center", shadow=False)
        for ri, (rlbl, rkey, ractive) in enumerate(rule_pills):
            pr = pg.Rect(rp_x0 + ri * (rp_w + rp_g), rule_y, rp_w, 28)
            draw_pill_button(
                surf, pg, UI, pr, rlbl,
                hovered=pr.collidepoint(mouse_pos), active=ractive,
                accent=UI.CRIMSON if (ractive and rkey != "reset") else ((46, 138, 76) if ractive else (54, 60, 76)),
                text_size=10, radius=5,
            )
            self.hits.add(pr, "ex_rule_toggle", rkey, priority=3, tooltip=f"Toggle rule: {rlbl}")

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
                  mouse_pos=(-1, -1)):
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
        UI.text(surf, top_bar.left + 18, top_bar.centery, f"{a}  VS  {b}", 22, UI.WHITE, "ExtraBold", anchor="midleft")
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

    # ---- federation mode: booker command center & match slot editor -------------------------
    def _short_card_label(self, lid: str, full_name: str) -> str:
        custom = {
            "hogan": "HOGAN", "undertaker": "TAKER", "vader": "VADER", "bambam": "BAM BAM",
            "bundy": "BUNDY", "bret": "BRET HART", "owen": "OWEN HART", "perfect": "PERFECT",
            "rude": "RICK RUDE", "warrior": "WARRIOR", "bossman": "BOSS MAN", "mountie": "MOUNTIE",
            "hawk": "HAWK", "animal": "ANIMAL", "ax": "DEM. AX", "smash": "DEM. SMASH",
            "brutus": "BRUTUS", "duggan": "DUGGAN", "tito": "TITO", "dibiase": "DIBIASE",
            "honky": "HONKY TONK", "hbk": "HBK", "jannetty": "JANNETTY", "macho": "MACHO MAN",
            "razor": "RAZOR", "danroman": "DAN ROMAN", "anvil": "NEIDHART", "irs": "I.R.S.",
        }
        if lid in custom:
            return custom[lid]
        parts = str(full_name).upper().split()
        return (parts[-1] if parts else lid.upper())[:10]

    def _draw_fed_portrait_picker(
        self,
        surf,
        pg,
        UI,
        box,
        assigned: dict[str, str],
        action_name: str,
        mouse_pos: tuple[int, int],
        priority: int = 12,
    ) -> None:
        """Render a clickable 2-row 24-legend portrait grid inside a Booker modal."""
        n = len(self.legends)
        cols = max(8, (n + 1) // 2)
        gap_x, gap_y = 6, 8
        cw = min(92, (box.w - (cols - 1) * gap_x) // max(1, cols))
        ch = min(118, (box.h - gap_y) // 2)
        total_w = cols * cw + (cols - 1) * gap_x
        x0 = box.centerx - total_w // 2
        y0 = box.top
        for i, ent in enumerate(self.legends):
            row = i // cols
            col = i % cols
            lid = ent["id"]
            cr = pg.Rect(x0 + col * (cw + gap_x), y0 + row * (ch + gap_y), cw, ch)
            hov = cr.collidepoint(mouse_pos)
            badge = assigned.get(lid)
            bg = (36, 54, 114, 240) if hov else ((28, 44, 86, 224) if badge else (16, 24, 52, 210))
            ec = UI.GOLD if (hov or badge) else (62, 78, 126)
            pg.draw.rect(surf, bg, cr, border_radius=7)
            pg.draw.rect(surf, ec, cr, 2 if (hov or badge) else 1, border_radius=7)
            pic = pg.Rect(cr.left + 4, cr.top + 4, cr.w - 8, cr.h - 26)
            sh = self._card_scaled(lid, pic.size)
            if sh is not None:
                surf.blit(sh, pic)
            if badge:
                UI.tag(surf, cr.right - 3, cr.top + 11, badge, (196, 140, 22), 10, anchor="midright")
            from ratings import get_ratings as _gr
            ovr_v = _gr(lid).ovr
            UI.tag(surf, cr.left + 3, cr.top + 11, str(ovr_v), (34, 52, 92), 9)
            short_nm = self._short_card_label(lid, ent["name"])
            UI.text(surf, cr.centerx, cr.bottom - 11, short_nm, 10,
                    UI.GOLD if (hov or badge) else UI.WHITE, "ExtraBold", anchor="center", shadow=False)
            self.hits.add(cr, action_name, lid, priority=priority, tooltip=f"Click to assign {ent['name']}  (OVR {ovr_v})")

    def draw_fed_hub(
        self,
        surf,
        t,
        fed_state,
        slot_cursor: int,
        toast: str = "",
        tab: int = 0,
        mouse_pos: tuple[int, int] = (-1, -1),
        roster_subtab: int = 0,
        sel_lid: str = "hogan",
        almanac_month: int = 1,
        fed_store=None,
        settings_focus: str = "",
        wizard_draft: dict | None = None,
    ):
        import federation3d as FED
        from ui_mouse import draw_pill_button, draw_tooltip
        pg, UI = self.pg, self.UI
        self.hits.clear()
        self.mouse_pos = mouse_pos

        is_ppv = fed_state.is_ppv
        ppv_info = fed_state.current_ppv()
        show_nm = fed_state.show_name()
        ring_id = getattr(fed_state, "ring_theme", getattr(fed_state, "default_ring", "wwf"))
        _BRAND_ACCENT = {
            "wwf": UI.CRIMSON,
            "wcw": (34, 114, 218),
            "nwo": (182, 188, 198),
            "ecw": (212, 68, 28),
            "tna": (212, 152, 32),
            "aew": (214, 168, 42),
        }
        stage_acc = (212, 156, 32) if is_ppv else _BRAND_ACCENT.get(str(ring_id).lower(), UI.CRIMSON)

        if tab == 0:
            # WWE 2K25/2K26 full-bleed broadcast stage behind the Match Card!
            UI.stage_backdrop(surf, show_nm, brand_logo=None, accent=stage_acc, is_ppv=is_ppv)
        elif tab == 4:
            # WWE 2K17 moody charcoal studio backdrop with overhead stadium spotlights!
            UI.calendar_backdrop(surf)
        else:
            UI.calendar_backdrop(surf)

        # ---- Compact Top Broadcast Bar (6 Clickable Tabs + Booker Actions) ----
        pg.draw.rect(surf, (10, 11, 16, 255), (0, 0, 1280, 44))
        pg.draw.rect(surf, stage_acc, (0, 44, 1280, 2))
        nav_y, nav_h = 7, 30
        n_riv = len(fed_state.active_rivalries())
        tabs = [
            (0, "1. CARD", 82),
            (1, f"2. FEUDS ({n_riv})", 108),
            (2, "3. ROSTER", 92),
            (3, "4. TITLES", 88),
            (4, "5. CALENDAR", 106),
            (5, "6. SETTINGS", 102),
            (6, "7. OFFICE", 84),               # WRC12.4: ratings, money, contracts, free agency, lineages
        ]
        tx = 22
        for tidx, tlbl, tw in tabs:
            tr = pg.Rect(tx, nav_y, tw, nav_h)
            hov = tr.collidepoint(mouse_pos)
            draw_pill_button(
                surf, pg, UI, tr, tlbl, hovered=hov, active=(tab == tidx),
                accent=stage_acc if tab == tidx else (56, 62, 78), text_size=11, radius=5,
            )
            self.hits.add(tr, "fed_tab", tidx, priority=3, tooltip=f"Switch to {tlbl}")
            tx += tw + 5

        short_date = f"Y{fed_state.year} • {FED.MONTH_NAMES[(fed_state.month - 1) % 12][:3].upper()} " + (
            "PPV" if is_ppv else f"WK {fed_state.week}"
        )
        UI.text(surf, tx + 14, 22, short_date, 12, UI.GOLD if is_ppv else UI.INK,
                "ExtraBold", anchor="midleft", shadow=False)

        # Right-side global actions (including Claude CLI AI Booker!)
        any_played = any(m.played for m in fed_state.card)
        all_done = fed_state.card_complete()
        toolbar = [
            ("CLAUDE AI", "fed_claude", 94, (134, 58, 198), False, "Open Claude CLI AI Head Booker (C)"),
            ("AUTO-BOOK", "fed_autobook", 88, (54, 72, 116), any_played, "Re-roll unplayed card with Rivalries"),
            ("SIM ALL", "fed_sim_all", 74, (164, 92, 34), all_done, "Quick-sim all remaining matches on tonight's show"),
            ("NEW FED", "fed_new", 74, (148, 36, 44), False, "Start a brand-new Year 1 Federation"),
            ("MENU", "fed_back", 66, (56, 62, 78), False, "Save & return to Main Title Menu"),
        ]
        bx = 1258
        for lbl, act, bw, col, dis, tip in reversed(toolbar):
            bx -= bw
            br = pg.Rect(bx, nav_y, bw, nav_h)
            hov = br.collidepoint(mouse_pos) and not dis
            draw_pill_button(surf, pg, UI, br, lbl, hovered=hov, accent=col, disabled=dis, text_size=10, radius=5)
            if not dis:
                self.hits.add(br, act, None, priority=3, tooltip=tip)
            bx -= 5

        if tab == 1:
            self._draw_fed_rivalries_tab(surf, t, fed_state, mouse_pos, toast)
            hz = self.hits.hit(mouse_pos[0], mouse_pos[1])
            if hz and hz.tooltip:
                draw_tooltip(surf, pg, UI, mouse_pos[0], mouse_pos[1], hz.tooltip)
            return
        if tab == 2:
            self._draw_fed_roster_tab(surf, t, fed_state, mouse_pos, roster_subtab, sel_lid, toast)
            hz = self.hits.hit(mouse_pos[0], mouse_pos[1])
            if hz and hz.tooltip:
                draw_tooltip(surf, pg, UI, mouse_pos[0], mouse_pos[1], hz.tooltip)
            return
        if tab == 3:
            self._draw_fed_titles_tab(surf, t, fed_state, mouse_pos, toast)
            hz = self.hits.hit(mouse_pos[0], mouse_pos[1])
            if hz and hz.tooltip:
                draw_tooltip(surf, pg, UI, mouse_pos[0], mouse_pos[1], hz.tooltip)
            return
        if tab == 4:
            self._draw_fed_almanac_tab(surf, t, fed_state, mouse_pos, almanac_month, toast)
            hz = self.hits.hit(mouse_pos[0], mouse_pos[1])
            if hz and hz.tooltip:
                draw_tooltip(surf, pg, UI, mouse_pos[0], mouse_pos[1], hz.tooltip)
            return
        if tab == 5:
            self._draw_fed_settings_tab(surf, t, fed_state, mouse_pos, fed_store, settings_focus, wizard_draft, toast)
            hz = self.hits.hit(mouse_pos[0], mouse_pos[1])
            if hz and hz.tooltip:
                draw_tooltip(surf, pg, UI, mouse_pos[0], mouse_pos[1], hz.tooltip)
            return
        if tab == 6:
            from ui3d.fed_office import draw_office
            draw_office(self, surf, fed_state, mouse_pos, getattr(self, "office_belt", 0), getattr(self, "office_page", 0))
            if toast:
                UI.text(surf, 640, 690, toast, 13, UI.GOLD, "ExtraBold", anchor="center")
            hz = self.hits.hit(mouse_pos[0], mouse_pos[1])
            if hz and hz.tooltip:
                draw_tooltip(surf, pg, UI, mouse_pos[0], mouse_pos[1], hz.tooltip)
            return

        # =================================================================================
        # TAB 0: WWE 2K25 / 2K26 UNIVERSE MATCH CARD  (Hero Stage Top + Horizontal Deck)
        # =================================================================================
        card_n = len(fed_state.card)
        played_n = sum(1 for m in fed_state.card if m.played)
        bm = fed_state.card[slot_cursor] if 0 <= slot_cursor < card_n else None
        riv_sel = fed_state.find_rivalry_for_match(bm) if bm is not None else None

        # Subtle top-left show sub-badge below nav bar
        UI.text(surf, 28, 56,
                ("MARQUEE PAY-PER-VIEW" if is_ppv else "WEEKLY BROADCAST") + f"  •  {played_n}/{card_n} COMPLETE",
                11, UI.GOLD if is_ppv else UI.INK, "ExtraBold", shadow=True)

        # ---- Upper Stage: Large Waist-Up 3D Hero Renders Flanking the Show Logo ----
        hero_clip = pg.Rect(0, 46, 1280, 330)
        old_clip = surf.get_clip()
        surf.set_clip(hero_clip)

        def _blit_stage_hero(lid: str, cx: int, h_px: int, y_bot: int, field: str | None = None, can_click: bool = False):
            img = self._hero(lid, h_px)
            if img is not None:
                hr = img.get_rect(midbottom=(cx, y_bot))
                surf.blit(img, hr)
                hit_r = pg.Rect(hr.left + hr.w // 6, max(54, hr.top + 10), hr.w * 2 // 3, min(320, hr.h))
            else:
                # Fallback clean studio portrait card when headless/no hero PNG
                hit_r = pg.Rect(cx - 88, 96, 176, 230)
                sh = self._card_scaled(lid, hit_r.size)
                if sh is not None:
                    surf.blit(sh, hit_r)
                else:
                    pg.draw.rect(surf, (28, 30, 38, 210), hit_r, border_radius=8)
                    UI.text(surf, hit_r.centerx, hit_r.centery, self._name(lid)[0], 20, UI.WHITE, "ExtraBold", anchor="center")
                pg.draw.rect(surf, stage_acc, hit_r, 2, border_radius=8)
            if can_click and field:
                self.hits.add(hit_r, "fed_change_wrestler", field, priority=1,
                              tooltip=f"Click to change {self._name(lid)[0]}")

        if bm is None:
            # Show complete celebration centerpiece
            UI.text(surf, 640, 250, "TONIGHT'S SHOW IS COMPLETE", 34, UI.GOLD, "ExtraBold", anchor="center")
            UI.text(surf, 640, 292, f"SHOW RATING  •  {fed_state.show_avg_stars():.2f} / 5 STARS", 18,
                    UI.WHITE, "ExtraBold", anchor="center")
            adv_btn = pg.Rect(468, 326, 344, 42)
            draw_pill_button(surf, pg, UI, adv_btn, "FINISH SHOW  ->  ADVANCE CALENDAR",
                             hovered=adv_btn.collidepoint(mouse_pos), active=True, accent=(186, 134, 24), text_size=14, radius=6)
            self.hits.add(adv_btn, "fed_advance", None, priority=3, tooltip="Archive show & advance calendar")
        else:
            can_edit = not bm.played
            if bm.mode == "rumble":
                _blit_stage_hero(bm.p1, 410, 560, 588, "p1", can_edit)
                UI.text(surf, 840, 224, "20-MAN ROYAL RUMBLE", 32, UI.GOLD, "ExtraBold", anchor="center")
                UI.text(surf, 840, 260, "WINNER HEADLINES WRESTLEMANIA", 14, UI.INK, "SemiBold", anchor="center")
            elif bm.mode == "tag":
                # WWE 2K26 2v2 Tag Team Showcase: pairs flanking the center Titantron logo!
                _blit_stage_hero(bm.p1_partner or bm.p1, 242, 445, 560, "p1_partner", can_edit)
                _blit_stage_hero(bm.p1, 418, 490, 582, "p1", can_edit)
                _blit_stage_hero(bm.p2_partner or bm.p2, 1038, 445, 560, "p2_partner", can_edit)
                _blit_stage_hero(bm.p2, 862, 490, 582, "p2", can_edit)
            else:
                # WWE 2K25 1v1 Showcase: large waist-up renders cleanly below upper Titantron header!
                _blit_stage_hero(bm.p1, 392, 505, 594, "p1", can_edit)
                _blit_stage_hero(bm.p2, 888, 505, 594, "p2", can_edit)

            # Championship Belt centerpiece if a title is on the line
            if bm.title_id in FED.TITLE_DEFS:
                belt_s = self._belt_img(bm.title_id, (210, 106))
                if belt_s is not None:
                    surf.blit(belt_s, belt_s.get_rect(center=(640, 294)))
                UI.tag(surf, 640, 356, FED.TITLE_DEFS[bm.title_id]["short"], (188, 136, 22), 11, anchor="center")
            elif riv_sel is not None:
                rcol = (198, 28, 38) if riv_sel.heat >= 70 else ((204, 114, 24) if riv_sel.heat >= 35 else (42, 112, 186))
                UI.tag(surf, 640, 344, f"{riv_sel.intensity_label()}  •  FEUD HEAT {riv_sel.heat}", rcol, 11, anchor="center")

            # If already played, show sleek result overlay in the center
            if bm.played:
                res_r = pg.Rect(420, 272, 440, 74)
                UI.panel(surf, res_r, alpha=232, radius=6, edge=UI.GOLD if bm.title_changed else UI.GREEN,
                         top_rule=UI.GOLD if bm.title_changed else UI.GREEN)
                summ = (bm.summary or "MATCH COMPLETE").upper()
                spx = 16
                while spx > 10 and UI.text_w(summ, spx, "ExtraBold") > res_r.w - 24:
                    spx -= 1
                UI.text(surf, res_r.centerx, res_r.top + 24, summ, spx, UI.WHITE, "ExtraBold", anchor="center")
                UI.text(surf, res_r.centerx, res_r.top + 52,
                        f"{bm.stars:.2f} / 5 STARS" + ("   •   NEW CHAMPION!" if bm.title_changed else ""),
                        13, UI.GOLD if bm.title_changed else UI.GREEN, "ExtraBold", anchor="center")
        surf.set_clip(old_clip)

        # ---- Sleek Selected-Match Action & Quick-Edit Bar (right above the horizontal deck) ----
        if bm is not None and not bm.played:
            bar_r = pg.Rect(28, 376, 1224, 38)
            UI.alpha_rect(surf, bar_r, (14, 15, 20, 232), border_col=(62, 66, 80), border_w=1, radius=5)

            # Left: Quick Stip & Title cyclers (preserving instant edit_mode / edit_title clickability)
            bx_l = bar_r.left + 8
            short_mode = {"singles": "SINGLES", "tag": "TAG TEAM", "cage": "CAGE", "hiac": "HIAC",
                          "lms": "LMS", "fca": "FCA", "tables": "TABLES", "rumble": "RUMBLE"}
            next_modes = list(FED.BOOKABLE_MODES)
            cur_mi = next_modes.index(bm.mode) if bm.mode in next_modes else 0
            nxt_mode = next_modes[(cur_mi + 1) % len(next_modes)]
            m_lbl = f"TYPE: {short_mode.get(bm.mode, bm.mode.upper())} >"
            mr = pg.Rect(bx_l, bar_r.top + 5, UI.text_w(m_lbl, 10, "ExtraBold") + 22, 28)
            draw_pill_button(surf, pg, UI, mr, m_lbl, hovered=mr.collidepoint(mouse_pos),
                             accent=(62, 68, 86), text_size=10, radius=4)
            self.hits.add(mr, "edit_mode", nxt_mode, priority=3, tooltip="Click to cycle Match Stipulation")
            bx_l = mr.right + 6

            if bm.mode == "tag":
                t_cycle = [None, "tag"]
                can_title = True
            else:
                t_cycle = [None, "world", "ic"]
                can_title = bm.mode in FED.SINGLES_TITLE_MODES
            cur_ti = t_cycle.index(bm.title_id) if bm.title_id in t_cycle else 0
            nxt_title = t_cycle[(cur_ti + 1) % len(t_cycle)]
            t_name = "NONE" if bm.title_id is None else ("TAG TITLES" if bm.title_id == "tag" else ("WORLD" if bm.title_id == "world" else "IC"))
            tlbl = f"TITLE: {t_name} >"
            tr_b = pg.Rect(bx_l, bar_r.top + 5, UI.text_w(tlbl, 10, "ExtraBold") + 22, 28)
            draw_pill_button(surf, pg, UI, tr_b, tlbl, hovered=tr_b.collidepoint(mouse_pos) and can_title,
                             active=bool(bm.title_id and can_title), accent=(184, 132, 20) if bm.title_id else (62, 68, 86),
                             disabled=not can_title, text_size=10, radius=4)
            if can_title:
                self.hits.add(tr_b, "edit_title", nxt_title, priority=3, tooltip="Click to cycle Championship on the line")
            bx_l = tr_b.right + 6

            # Entrances ON/OFF toggle pill (mirrors WWE 2K25 LB ENTRANCE: ON)
            ent_on = bool(fed_state.entrances_enabled)
            elbl = f"ENTRANCES: {'ON' if ent_on else 'OFF'}"
            er_b = pg.Rect(bx_l, bar_r.top + 5, UI.text_w(elbl, 10, "ExtraBold") + 22, 28)
            draw_pill_button(surf, pg, UI, er_b, elbl, hovered=er_b.collidepoint(mouse_pos),
                             active=ent_on, accent=(44, 128, 72) if ent_on else (62, 68, 86), text_size=10, radius=4)
            self.hits.add(er_b, "fed_set_entrances", not ent_on, priority=3, tooltip="Toggle 3D Ring Entrances (LB)")
            bx_l = er_b.right + 6

            if bm.mode != "rumble":
                sw_r = pg.Rect(bx_l, bar_r.top + 5, 62, 28)
                draw_pill_button(surf, pg, UI, sw_r, "SWAP", hovered=sw_r.collidepoint(mouse_pos),
                                 accent=(62, 68, 86), text_size=10, radius=4)
                self.hits.add(sw_r, "edit_swap", None, priority=3, tooltip="Swap Side 1 <-> Side 2")

            # Right: Primary Match Launch & Edit buttons
            acts = [
                ("PLAY MATCH >", "fed_play1", 122, stage_acc, "Play as Side 1  (A / Enter)"),
                ("SIDE 2", "fed_play2", 72, (46, 98, 186), "Play as Side 2  (P)"),
                ("WATCH", "fed_watch", 68, (36, 122, 132), "Watch CPU vs CPU  (W)"),
                ("EDIT", "fed_edit", 66, (72, 78, 96), "Open Full Match Builder  (Y / E)"),
                ("QUICK SIM", "fed_sim", 86, (164, 92, 34), "Instant simulation  (X / S)"),
            ]
            ax_r = bar_r.right - 8
            for albl, aact, aw, acol, atip in acts:
                if bm.mode == "rumble" and aact == "fed_play2":
                    continue
                ar = pg.Rect(ax_r - aw, bar_r.top + 5, aw, 28)
                draw_pill_button(surf, pg, UI, ar, albl, hovered=ar.collidepoint(mouse_pos),
                                 active=(aact == "fed_play1"), accent=acol, text_size=10, radius=4)
                self.hits.add(ar, aact, slot_cursor, priority=3, tooltip=atip)
                ax_r -= aw + 6

        # ---- Lower 36%: WWE 2K25/2K26 Horizontal Match Card Carousel ----
        total_slots = card_n + (1 if all_done else 0)
        deck_y, deck_h = 434, 224
        deck_gap = 12
        max_w = 1224
        card_w = min(296, max(190, (max_w - deck_gap * max(0, total_slots - 1)) // max(1, total_slots)))
        row_w = total_slots * card_w + deck_gap * max(0, total_slots - 1)
        x_start = (1280 - row_w) // 2

        for idx, m_item in enumerate(fed_state.card):
            cr = pg.Rect(x_start + idx * (card_w + deck_gap), deck_y, card_w, deck_h)
            sel = (idx == slot_cursor)
            hov = cr.collidepoint(mouse_pos)
            riv = fed_state.find_rivalry_for_match(m_item)

            slot_lbl = "MAIN EVENT" if idx == card_n - 1 else f"MATCH {idx + 1}"
            if m_item.mode == "rumble":
                fmt_lbl = "20-MAN"
                stip_lbl = "ROYAL RUMBLE"
                s1 = [self._name(m_item.p1)[0], "+ 19 LEGENDS"]
                s2 = []
            elif m_item.mode == "tag":
                fmt_lbl = "TWO ON TWO"
                stip_lbl = "TAG TEAM"
                s1 = [self._name(m_item.p1)[0], self._name(m_item.p1_partner or m_item.p1)[0]]
                s2 = [self._name(m_item.p2)[0], self._name(m_item.p2_partner or m_item.p2)[0]]
            else:
                fmt_lbl = "ONE ON ONE"
                stip_lbl = "NORMAL" if m_item.mode == "singles" else FED.MODE_LABELS.get(m_item.mode, m_item.mode.upper())
                s1 = [self._name(m_item.p1)[0]]
                s2 = [self._name(m_item.p2)[0]]

            top_t = ""
            foot_b = ""
            foot_c = UI.INK
            if m_item.played:
                foot_b = f"DONE  •  {m_item.stars:.2f} / 5" + ("  •  NEW CHAMP!" if m_item.title_changed else "")
                foot_c = UI.GOLD if m_item.title_changed else UI.GREEN
                top_t = "COMPLETED"
            else:
                if m_item.title_id in FED.TITLE_DEFS:
                    top_t = "CHAMPIONSHIP"
                    foot_b = FED.TITLE_DEFS[m_item.title_id]["short"]
                    foot_c = UI.GOLD
                if riv is not None:
                    foot_b = "RIVALRY ACTION" if not foot_b else f"RIVALRY  •  {foot_b}"
                    foot_c = (248, 128, 136) if not m_item.title_id else UI.GOLD
                    if not top_t and riv.heat >= 70:
                        top_t = f"BLOOD FEUD {riv.heat}"

            card_acc = stage_acc
            drawn_r = UI.match_card_tile(
                surf, cr, slot_lbl, fmt_lbl, stip_lbl, s1, s2,
                selected=sel, hovered=hov, accent=card_acc,
                footer_badge=foot_b, footer_col=foot_c, completed=m_item.played,
                top_tag=top_t, t=t,
            )
            self.hits.add(drawn_r, "fed_select_slot", idx, priority=2,
                          tooltip="Select match  (click active card or Enter to play; right-click swaps sides)")

        if all_done:
            adv_r = pg.Rect(x_start + card_n * (card_w + deck_gap), deck_y, card_w, deck_h)
            adv_sel = (slot_cursor == card_n)
            adv_hov = adv_r.collidepoint(mouse_pos)
            drawn_adv = UI.match_card_tile(
                surf, adv_r, "END SHOW", "FINISH SHOW", "ADVANCE CALENDAR",
                ["ARCHIVE RESULTS", f"{fed_state.show_avg_stars():.2f} / 5 AVG"], [],
                selected=adv_sel, hovered=adv_hov, accent=(196, 142, 24),
                footer_badge="PRESS A / ENTER", footer_col=UI.GOLD, t=t,
            )
            self.hits.add(drawn_adv, "fed_advance", None, priority=3, tooltip="Archive show & advance calendar")

        if toast:
            tr = pg.Rect(340, 62, 600, 30)
            UI.panel(surf, tr, alpha=238, radius=6, edge=UI.GOLD, top_rule=UI.GOLD)
            UI.text(surf, tr.centerx, tr.centery, toast.upper(), 12, UI.GOLD, "ExtraBold", anchor="center")

        UI.controller_footer(surf, [
            ("A", "Play Match"),
            ("Y", "Edit Match"),
            ("X", "Quick Sim"),
            ("LB", f"Entrances: {'ON' if fed_state.entrances_enabled else 'OFF'}"),
            ("RB", "Auto-Book"),
            ("C", "Claude AI"),
            ("B", "Back"),
        ])
        hz = self.hits.hit(mouse_pos[0], mouse_pos[1])
        if hz and hz.tooltip:
            draw_tooltip(surf, pg, UI, mouse_pos[0], mouse_pos[1], hz.tooltip)

    def _draw_fed_rivalries_tab(self, surf, t, fed_state, mouse_pos: tuple[int, int], toast: str = "") -> None:
        import federation3d as FED
        from ui_mouse import draw_pill_button
        pg, UI = self.pg, self.UI
        rivs = fed_state.active_rivalries()

        # Header strip for Rivalries Desk
        top_r = pg.Rect(30, 102, 1220, 40)
        UI.panel(surf, top_r, alpha=210, radius=8, edge=UI.RED, top_rule=UI.RED)
        UI.text(surf, top_r.left + 14, top_r.centery,
                f"ACTIVE RIVALRIES ({len(rivs)} / {FED.MAX_ACTIVE_RIVALRIES})   •   HIGH HEAT BOOSTS MATCH STARS, CROWD ROAR & PPV GIMMICKS",
                13, UI.WHITE, "ExtraBold", anchor="midleft", shadow=False)
        new_r = pg.Rect(top_r.right - 166, top_r.top + 6, 154, 28)
        can_add = len(rivs) < FED.MAX_ACTIVE_RIVALRIES
        draw_pill_button(surf, pg, UI, new_r, "+ NEW RIVALRY", hovered=new_r.collidepoint(mouse_pos) and can_add,
                         accent=(196, 44, 52), disabled=not can_add, text_size=12, radius=6)
        if can_add:
            self.hits.add(new_r, "fed_new_rivalry", None, priority=3, tooltip="Create a Singles or Tag Team feud")

        # 2-column x 3-row Active Rivalry Cards
        if not rivs:
            empty_r = pg.Rect(30, 154, 1220, 396)
            UI.panel(surf, empty_r, alpha=190, radius=10, edge=UI.CARD_EDGE)
            UI.text(surf, empty_r.centerx, empty_r.centery - 14, "NO ACTIVE RIVALRIES BOOKED", 24, UI.MUTED, "ExtraBold", anchor="center")
            UI.text(surf, empty_r.centerx, empty_r.centery + 18, "Click '+ NEW RIVALRY' above to ignite a Singles or Tag Team feud!", 15, UI.INK, "SemiBold", anchor="center")
        else:
            cw, ch, gx, gy = 602, 130, 16, 10
            for ri, riv in enumerate(rivs[:6]):
                row, col = ri // 2, ri % 2
                cr = pg.Rect(30 + col * (cw + gx), 150 + row * (ch + gy), cw, ch)
                hov = cr.collidepoint(mouse_pos)
                rcol = (204, 38, 48) if riv.heat >= 70 else ((210, 124, 26) if riv.heat >= 35 else (44, 118, 198))
                UI.panel(surf, cr, alpha=224 if hov else 206, radius=10, edge=UI.GOLD if hov else rcol, top_rule=rcol)

                # Portraits (1 each for singles, 2 mini portraits each for tag!)
                def _draw_side_pics(lids: list[str], x_start: int, y_top: int):
                    if len(lids) >= 2:
                        for si, lid in enumerate(lids[:2]):
                            pr = pg.Rect(x_start + si * 34, y_top, 32, 46)
                            sh = self._card_scaled(lid, pr.size)
                            if sh is not None:
                                surf.blit(sh, pr)
                            pg.draw.rect(surf, (12, 18, 36), pr, 1)
                    elif lids:
                        pr = pg.Rect(x_start, y_top, 44, 56)
                        sh = self._card_scaled(lids[0], pr.size)
                        if sh is not None:
                            surf.blit(sh, pr)
                        pg.draw.rect(surf, (12, 18, 36), pr, 1)

                _draw_side_pics(riv.side_a, cr.left + 12, cr.top + 30)
                _draw_side_pics(riv.side_b, cr.right - (80 if len(riv.side_b) >= 2 else 56), cr.top + 30)

                # Top metadata row
                UI.tag(surf, cr.left + 12, cr.top + 15, f"{riv.intensity_label()}  •  HEAT {riv.heat}", rcol, 10)
                ppv_tgt = FED.PPV_CALENDAR[(riv.target_ppv_month - 1) % 12]["name"]
                UI.tag(surf, cr.right - 12, cr.top + 15, f"BLOWOFF: M{riv.target_ppv_month:02d} {ppv_tgt[:14]}",
                       (42, 56, 98), 10, anchor="midright")
                if riv.title_id in FED.TITLE_DEFS:
                    UI.tag(surf, cr.centerx, cr.top + 15, FED.TITLE_DEFS[riv.title_id]["short"], (184, 132, 20), 10, anchor="center")

                # Names + Heat bar + Latest Beat
                if riv.kind == "tag":
                    sa_lbl = " & ".join(self._short_card_label(x, self._name(x)[0]) for x in riv.side_a)
                    sb_lbl = " & ".join(self._short_card_label(x, self._name(x)[0]) for x in riv.side_b)
                    riv_title = f"{sa_lbl}  VS  {sb_lbl}"
                else:
                    riv_title = riv.label()
                UI.text(surf, cr.centerx, cr.top + 42, riv_title, 15 if riv.kind == "singles" else 14,
                        UI.WHITE, "ExtraBold", anchor="center")
                hbar = pg.Rect(cr.centerx - 126, cr.top + 56, 252, 10)
                UI.pill_bar(surf, hbar, max(0.05, riv.heat / 100.0), rcol, glow=(riv.heat >= 70))
                beat = riv.beats[-1] if riv.beats else "FEUD ACTIVE"
                if len(beat) > 64:
                    beat = beat[:61] + "..."
                UI.text(surf, cr.centerx, cr.top + 79, beat, 10, UI.INK, "SemiBold", anchor="center", shadow=False)

                # Bottom Action Pills
                ay = cr.bottom - 30
                b1 = pg.Rect(cr.left + 14, ay, 148, 24)
                b2 = pg.Rect(b1.right + 8, ay, 138, 24)
                b3 = pg.Rect(cr.right - 118, ay, 104, 24)
                has_open = any(not m.played for m in fed_state.card)
                draw_pill_button(surf, pg, UI, b1, "BOOK ON TONIGHT'S CARD", hovered=b1.collidepoint(mouse_pos) and has_open,
                                 accent=(46, 138, 76), disabled=not has_open, text_size=10, radius=5)
                draw_pill_button(surf, pg, UI, b2, "+10 PROMO HEAT", hovered=b2.collidepoint(mouse_pos) and riv.heat < 100,
                                 accent=(196, 118, 24), disabled=(riv.heat >= 100), text_size=10, radius=5)
                draw_pill_button(surf, pg, UI, b3, "END FEUD", hovered=b3.collidepoint(mouse_pos),
                                 accent=(146, 42, 48), text_size=10, radius=5)
                if has_open:
                    self.hits.add(b1, "fed_book_rivalry", riv.rivalry_id, priority=3, tooltip="Book this feud into next open match slot")
                if riv.heat < 100:
                    self.hits.add(b2, "fed_promo_rivalry", riv.rivalry_id, priority=3, tooltip="Cut a heated promo (+10 Heat)")
                self.hits.add(b3, "fed_end_rivalry", riv.rivalry_id, priority=3, tooltip="Conclude & archive this rivalry")

        # Bottom News Wire Strip
        wire_r = pg.Rect(30, 574, 1220, 92)
        UI.panel(surf, wire_r, alpha=208, radius=10, edge=UI.GOLD, top_rule=UI.GOLD)
        UI.text(surf, wire_r.left + 14, wire_r.top + 8, "FEDERATION WIRE  •  RECENT STORYLINE & TITLE HEADLINES", 12, UI.GOLD, "ExtraBold", shadow=False)
        for ni, line in enumerate(fed_state.news_feed[:3]):
            UI.text(surf, wire_r.left + 14, wire_r.top + 28 + ni * 20, line[:120], 12, UI.INK, "SemiBold", shadow=False)

        if toast:
            tr = pg.Rect(360, 536, 560, 32)
            UI.panel(surf, tr, alpha=238, radius=8, edge=UI.GOLD, top_rule=UI.GOLD)
            UI.text(surf, tr.centerx, tr.centery, toast.upper(), 13, UI.GOLD, "ExtraBold", anchor="center")

        UI.hint_bar(surf, [
            ("MOUSE CLICK", "Book Feuds / Boost Heat / Create Rivalry"), ("1 - 4", "Switch Tabs"),
            ("R", "New Rivalry"), ("ESC", "Main Menu"),
        ])

    def _draw_fed_roster_tab(
        self,
        surf,
        t,
        fed_state,
        mouse_pos: tuple[int, int],
        roster_subtab: int = 0,
        sel_lid: str = "hogan",
        toast: str = "",
    ) -> None:
        from ui_mouse import draw_pill_button
        pg, UI = self.pg, self.UI
        teams = fed_state.active_teams()

        # Sub-header strip (Superstars vs Tag Teams toggle + Create Tag Team button)
        top_r = pg.Rect(30, 102, 1220, 40)
        UI.panel(surf, top_r, alpha=210, radius=8, edge=UI.BLUE, top_rule=UI.BLUE)
        s0_r = pg.Rect(top_r.left + 12, top_r.top + 6, 174, 28)
        s1_r = pg.Rect(s0_r.right + 8, top_r.top + 6, 168, 28)
        draw_pill_button(surf, pg, UI, s0_r, f"SUPERSTARS ({len(self.legends)})",
                         hovered=s0_r.collidepoint(mouse_pos), active=(roster_subtab == 0),
                         accent=(184, 132, 20) if roster_subtab == 0 else (48, 86, 168), text_size=11, radius=6)
        draw_pill_button(surf, pg, UI, s1_r, f"TAG TEAMS ({len(teams)})",
                         hovered=s1_r.collidepoint(mouse_pos), active=(roster_subtab == 1),
                         accent=(184, 132, 20) if roster_subtab == 1 else (48, 86, 168), text_size=11, radius=6)
        self.hits.add(s0_r, "fed_roster_sub", 0, priority=3, tooltip="Inspect all 24 Legends, records & alignments")
        self.hits.add(s1_r, "fed_roster_sub", 1, priority=3, tooltip="Manage iconic & custom Tag Teams")

        UI.text(surf, s1_r.right + 16, top_r.centery,
                "CLICK ANY SUPERSTAR OR TEAM TO TURN FACE/HEEL, CROWN CHAMPS OR BUILD CUSTOM 3D DUOS",
                11, UI.INK, "SemiBold", anchor="midleft", shadow=False)

        new_t_r = pg.Rect(top_r.right - 182, top_r.top + 6, 170, 28)
        draw_pill_button(surf, pg, UI, new_t_r, "+ CREATE TAG TEAM",
                         hovered=new_t_r.collidepoint(mouse_pos), accent=(46, 142, 76), text_size=11, radius=6)
        self.hits.add(new_t_r, "fed_new_team", None, priority=3, tooltip="Pair any 2 Legends with a custom 3D duo entrance name")

        if roster_subtab == 0:
            # ---- SUPERSTARS SUBTAB: Dynamic Clickable Portrait Grid (all Legends visible!) + Right Inspector ----
            w_champ = fed_state.title_holder("world")
            ic_champ = fed_state.title_holder("ic")
            tag_pair = fed_state.titles["tag"].holder_pair() if "tag" in fed_state.titles else set()
            valid_ids = {e["id"] for e in self.legends}
            if sel_lid not in valid_ids and self.legends:
                sel_lid = self.legends[0]["id"]

            n_leg = len(self.legends)
            cols = 7 if n_leg > 24 else 6
            rows_n = max(4, (n_leg + cols - 1) // cols)
            gx, gy = 6, 6
            cw = (808 - (cols - 1) * gx) // cols
            ch = min(122, (512 - (rows_n - 1) * gy) // rows_n)
            x0, y0 = 30, 150
            for i, ent in enumerate(self.legends):
                row, col = i // cols, i % cols
                lid = ent["id"]
                cr = pg.Rect(x0 + col * (cw + gx), y0 + row * (ch + gy), cw, ch)
                hov = cr.collidepoint(mouse_pos)
                is_sel = (lid == sel_lid)
                al = fed_state.alignment_for(lid)
                bg = (36, 54, 114, 240) if is_sel else ((26, 40, 86, 224) if hov else (16, 24, 52, 206))
                ec = UI.GOLD if is_sel else (UI.WHITE if hov else (58, 74, 122))
                pg.draw.rect(surf, bg, cr, border_radius=8)
                pg.draw.rect(surf, ec, cr, 2 if is_sel else 1, border_radius=8)
                pic_h = max(44, ch - 34)
                pic_w = min(cw // 2 - 4, int(pic_h * 0.78))
                pic = pg.Rect(cr.left + 5, cr.top + 5, pic_w, pic_h)
                sh = self._card_scaled(lid, pic.size)
                if sh is not None:
                    surf.blit(sh, pic)
                # Right-side mini metadata inside each portrait card
                al_col = (34, 134, 198) if al == "FACE" else (186, 42, 52)
                UI.tag(surf, cr.right - 4, cr.top + 13, al[:1] if cols >= 7 else al, al_col, 9, anchor="midright")
                w_r, l_r = fed_state.record_for(lid)
                UI.text(surf, cr.right - 5, cr.top + 33, f"{w_r}-{l_r}", 11, UI.WHITE, "ExtraBold", anchor="midright", shadow=False)
                # Mini title badge if champion
                t_badge = "WORLD" if lid == w_champ else ("IC" if lid == ic_champ else ("TAG" if lid in tag_pair else ""))
                if t_badge:
                    UI.tag(surf, cr.right - 4, cr.top + 54, t_badge, (196, 140, 22), 8, anchor="midright")
                short_nm = self._short_card_label(lid, ent["name"])
                UI.text(surf, cr.centerx, cr.bottom - 12, short_nm[:13], 10 if cols >= 7 else 11,
                        UI.GOLD if is_sel else UI.WHITE, "ExtraBold", anchor="center", shadow=False)
                self.hits.add(cr, "fed_roster_pick", lid, priority=3, tooltip=f"Inspect {ent['name']}")

            # Right-hand Superstar Inspector
            insp = pg.Rect(850, 150, 400, 512)
            sel_al = fed_state.alignment_for(sel_lid)
            al_edge = (52, 168, 232) if sel_al == "FACE" else (216, 56, 66)
            UI.panel(surf, insp, alpha=224, radius=10, edge=UI.GOLD, top_rule=al_edge)

            ent_s = next((e for e in self.legends if e["id"] == sel_lid), self.legends[0])
            pic_i = pg.Rect(insp.left + 16, insp.top + 16, 108, 136)
            pg.draw.rect(surf, (12, 18, 38), pic_i, border_radius=8)
            sh_i = self._card_scaled(sel_lid, pic_i.size)
            if sh_i is not None:
                surf.blit(sh_i, pic_i)
            pg.draw.rect(surf, UI.GOLD, pic_i, 2, border_radius=8)

            ix = pic_i.right + 14
            UI.tag(surf, ix, insp.top + 26, sel_al, (34, 134, 198) if sel_al == "FACE" else (186, 42, 52), 10)
            w_s, l_s = fed_state.record_for(sel_lid)
            UI.tag(surf, insp.right - 14, insp.top + 26, f"RECORD {w_s}-{l_s}", (42, 58, 104), 10, anchor="midright")
            UI.text(surf, ix, insp.top + 44, ent_s["name"].upper(), 20, UI.WHITE, "ExtraBold")
            nick_s = str(ent_s.get("nickname", "") or ent_s.get("ai_style", "")).upper()
            UI.text(surf, ix, insp.top + 70, nick_s[:26], 11, UI.GOLD, "SemiBold", shadow=False)
            fin_s = str(ent_s.get("finisher", "FINISHER")).upper()
            UI.text(surf, ix, insp.top + 92, f"FINISHER: {fin_s[:22]}", 11, UI.INK, "Bold", shadow=False)
            pwr = int(round(float(ent_s.get("power", 1.0)) * 82))
            spd = int(round(float(ent_s.get("speed", 1.0)) * 82))
            UI.text(surf, ix, insp.top + 114, f"PWR {pwr}   •   SPD {spd}", 12, UI.WHITE, "ExtraBold", shadow=False)

            # Status Summary Box (Titles / Team / Rivalry)
            stat_r = pg.Rect(insp.left + 14, pic_i.bottom + 14, insp.w - 28, 124)
            pg.draw.rect(surf, (14, 22, 46, 210), stat_r, border_radius=8)
            pg.draw.rect(surf, (62, 80, 128), stat_r, 1, border_radius=8)
            belts_held = []
            if sel_lid == w_champ:
                belts_held.append("WORLD HEAVYWEIGHT CHAMP")
            if sel_lid == ic_champ:
                belts_held.append("INTERCONTINENTAL CHAMP")
            if sel_lid in tag_pair:
                belts_held.append("WORLD TAG TEAM CHAMP")
            belt_line = "  &  ".join(belts_held) if belts_held else "NO CURRENT CHAMPIONSHIP"
            tm_s = fed_state.find_team_for_member(sel_lid)
            team_line = f"{tm_s.name} ({tm_s.wins}-{tm_s.losses})" if tm_s else "NONE  (CLICK + CREATE TAG TEAM)"
            riv_s = next((r for r in fed_state.active_rivalries() if sel_lid in r.side_a or sel_lid in r.side_b), None)
            riv_line = f"{riv_s.intensity_label()} ({riv_s.heat}) — {riv_s.label()}" if riv_s else "NO ACTIVE RIVALRY"
            info_rows = [
                ("CHAMPIONSHIPS", belt_line, UI.GOLD if belts_held else UI.MUTED),
                ("TAG TEAM", team_line, UI.WHITE if tm_s else UI.MUTED),
                ("ACTIVE FEUD", riv_line, (242, 122, 122) if riv_s else UI.MUTED),
            ]
            for ri, (kl, vl, vc) in enumerate(info_rows):
                ry = stat_r.top + 10 + ri * 38
                UI.text(surf, stat_r.left + 10, ry, kl, 9, UI.MUTED, "ExtraBold", shadow=False)
                UI.text(surf, stat_r.left + 10, ry + 13, UI.fit(vl, 12, "Bold", stat_r.w - 20), 12, vc, "Bold", shadow=False)

            # Booker Direct Actions
            UI.text(surf, insp.left + 16, stat_r.bottom + 12, "BOOKER CONTROLS", 11, UI.GOLD, "ExtraBold", shadow=False)
            ay = stat_r.bottom + 32
            bw_full = insp.w - 32
            bw_half = (bw_full - 10) // 2

            # Row 1: Turn Face / Heel
            turn_lbl = "TURN HEEL  (FLIP ALIGNMENT)" if sel_al == "FACE" else "TURN FACE  (FLIP ALIGNMENT)"
            turn_col = (186, 42, 52) if sel_al == "FACE" else (34, 134, 198)
            r_turn = pg.Rect(insp.left + 16, ay, bw_full, 34)
            draw_pill_button(surf, pg, UI, r_turn, turn_lbl, hovered=r_turn.collidepoint(mouse_pos), accent=turn_col, text_size=12, radius=6)
            self.hits.add(r_turn, "fed_toggle_align", sel_lid, priority=3, tooltip="Flip Superstar between FACE and HEEL")

            # Row 2: Set #1 Contender (World / IC)
            ay += 44
            r_w1 = pg.Rect(insp.left + 16, ay, bw_half, 34)
            r_ic1 = pg.Rect(r_w1.right + 10, ay, bw_half, 34)
            dis_w1 = (sel_lid == w_champ)
            dis_ic1 = (sel_lid == ic_champ)
            draw_pill_button(surf, pg, UI, r_w1, "SET WORLD #1", hovered=r_w1.collidepoint(mouse_pos) and not dis_w1,
                             accent=(184, 132, 20), disabled=dis_w1, text_size=11, radius=6)
            draw_pill_button(surf, pg, UI, r_ic1, "SET IC #1", hovered=r_ic1.collidepoint(mouse_pos) and not dis_ic1,
                             accent=(48, 96, 184), disabled=dis_ic1, text_size=11, radius=6)
            if not dis_w1:
                self.hits.add(r_w1, "fed_set_contender", ("world", sel_lid), priority=3, tooltip="Promote to #1 World Heavyweight Contender")
            if not dis_ic1:
                self.hits.add(r_ic1, "fed_set_contender", ("ic", sel_lid), priority=3, tooltip="Promote to #1 Intercontinental Contender")

            # Row 3: Crown Champion (World / IC)
            ay += 44
            r_cw = pg.Rect(insp.left + 16, ay, bw_half, 34)
            r_cic = pg.Rect(r_cw.right + 10, ay, bw_half, 34)
            draw_pill_button(surf, pg, UI, r_cw, "CROWN WORLD CHAMP", hovered=r_cw.collidepoint(mouse_pos) and not dis_w1,
                             accent=(168, 118, 18), disabled=dis_w1, text_size=10, radius=6)
            draw_pill_button(surf, pg, UI, r_cic, "CROWN IC CHAMP", hovered=r_cic.collidepoint(mouse_pos) and not dis_ic1,
                             accent=(42, 128, 138), disabled=dis_ic1, text_size=10, radius=6)
            if not dis_w1:
                self.hits.add(r_cw, "fed_crown_single", ("world", sel_lid), priority=3, tooltip="Award World Heavyweight Championship by Booker Decree")
            if not dis_ic1:
                self.hits.add(r_cic, "fed_crown_single", ("ic", sel_lid), priority=3, tooltip="Award Intercontinental Championship by Booker Decree")

            # Row 4: Start Rivalry
            ay += 44
            r_riv = pg.Rect(insp.left + 16, ay, bw_full, 34)
            can_riv = len(fed_state.active_rivalries()) < 6
            draw_pill_button(surf, pg, UI, r_riv, "START NEW RIVALRY WITH SUPERSTAR",
                             hovered=r_riv.collidepoint(mouse_pos) and can_riv,
                             accent=(186, 48, 56), disabled=not can_riv, text_size=11, radius=6)
            if can_riv:
                self.hits.add(r_riv, "fed_rival_from_roster", sel_lid, priority=3, tooltip="Open New Rivalry modal with this Superstar pre-selected")
        else:
            # ---- TAG TEAMS SUBTAB: 2-Column Active Teams Grid ----
            tag_belt = fed_state.titles.get("tag")
            champ_pair = tag_belt.holder_pair() if tag_belt is not None else set()
            manual_tag = fed_state.manual_contenders.get("tag")
            has_open = any(not m.played for m in fed_state.card)
            if not teams:
                er = pg.Rect(30, 154, 1220, 460)
                UI.panel(surf, er, alpha=196, radius=10, edge=UI.CARD_EDGE)
                UI.text(surf, er.centerx, er.centery - 12, "NO ACTIVE TAG TEAMS", 24, UI.MUTED, "ExtraBold", anchor="center")
                UI.text(surf, er.centerx, er.centery + 18, "Click '+ CREATE TAG TEAM' above to build custom 3D duos!", 14, UI.INK, "SemiBold", anchor="center")
            else:
                cw, ch, gx, gy = 602, 120, 16, 10
                for ti, tm in enumerate(teams[:8]):
                    row, col = ti // 2, ti % 2
                    cr = pg.Rect(30 + col * (cw + gx), 150 + row * (ch + gy), cw, ch)
                    hov = cr.collidepoint(mouse_pos)
                    is_champ = (set(tm.members) == champ_pair)
                    is_n1 = (tm.team_id == manual_tag)
                    edge_c = UI.GOLD if (is_champ or hov) else (UI.BLUE if tm.alignment == "FACE" else UI.RED)
                    UI.panel(surf, cr, alpha=224 if hov else 206, radius=10, edge=edge_c,
                             top_rule=UI.GOLD if is_champ else (UI.BLUE if tm.alignment == "FACE" else UI.RED))

                    p1r = pg.Rect(cr.left + 12, cr.top + 14, 46, 58)
                    p2r = pg.Rect(p1r.right + 4, cr.top + 14, 46, 58)
                    sh1 = self._card_scaled(tm.members[0], p1r.size)
                    sh2 = self._card_scaled(tm.members[1], p2r.size)
                    if sh1 is not None:
                        surf.blit(sh1, p1r)
                    if sh2 is not None:
                        surf.blit(sh2, p2r)
                    pg.draw.rect(surf, UI.GOLD if is_champ else (48, 64, 108), p1r, 1)
                    pg.draw.rect(surf, UI.GOLD if is_champ else (48, 64, 108), p2r, 1)

                    tx = p2r.right + 14
                    UI.text(surf, tx, cr.top + 12, tm.name[:26], 18, UI.GOLD if is_champ else UI.WHITE, "ExtraBold")
                    m_lbl = f"{self._name(tm.members[0])[0]} & {self._name(tm.members[1])[0]}"
                    UI.text(surf, tx, cr.top + 36, m_lbl[:46], 11, UI.INK, "Bold", shadow=False)
                    UI.text(surf, tx, cr.top + 54, tm.tagline[:56], 10, UI.MUTED, "SemiBold", shadow=False)

                    # Top-right badges (Champ / #1 / Alignment / Record)
                    rx_b = cr.right - 12
                    UI.tag(surf, rx_b, cr.top + 20, f"{tm.wins}-{tm.losses}", (42, 58, 104), 10, anchor="midright")
                    al_c = (34, 134, 198) if tm.alignment == "FACE" else (186, 42, 52)
                    UI.tag(surf, rx_b - 52, cr.top + 20, tm.alignment, al_c, 9, anchor="midright")
                    if is_champ:
                        UI.tag(surf, rx_b, cr.top + 44, "TAG CHAMPS", (196, 140, 22), 10, anchor="midright")
                    elif is_n1:
                        UI.tag(surf, rx_b, cr.top + 44, "#1 CONTENDERS", (46, 138, 76), 10, anchor="midright")

                    # Bottom Action Bar
                    ay = cr.bottom - 30
                    b1 = pg.Rect(cr.left + 12, ay, 132, 24)
                    b2 = pg.Rect(b1.right + 8, ay, 134, 24)
                    b3 = pg.Rect(b2.right + 8, ay, 138, 24)
                    b4 = pg.Rect(cr.right - 96, ay, 84, 24)
                    draw_pill_button(surf, pg, UI, b1, "BOOK TAG MATCH", hovered=b1.collidepoint(mouse_pos) and has_open,
                                     accent=(46, 138, 76), disabled=not has_open, text_size=10, radius=5)
                    draw_pill_button(surf, pg, UI, b2, "SET TAG #1", hovered=b2.collidepoint(mouse_pos) and not is_champ,
                                     accent=(48, 96, 184), disabled=is_champ, text_size=10, radius=5)
                    draw_pill_button(surf, pg, UI, b3, "CROWN CHAMPS", hovered=b3.collidepoint(mouse_pos) and not is_champ,
                                     accent=(184, 132, 20), disabled=is_champ, text_size=10, radius=5)
                    draw_pill_button(surf, pg, UI, b4, "DISBAND", hovered=b4.collidepoint(mouse_pos) and not is_champ,
                                     accent=(146, 42, 48), disabled=is_champ, text_size=10, radius=5)
                    if has_open:
                        self.hits.add(b1, "fed_book_team", tm.team_id, priority=3, tooltip=f"Book {tm.name} into next open slot")
                    if not is_champ:
                        self.hits.add(b2, "fed_set_contender", ("tag", tm.team_id), priority=3, tooltip="Promote to #1 World Tag Team Contenders")
                        self.hits.add(b3, "fed_crown_tag", tm.team_id, priority=3, tooltip="Award World Tag Team Titles by Booker Decree")
                        self.hits.add(b4, "fed_disband_team", tm.team_id, priority=3, tooltip="Disband this Tag Team")

        if toast:
            tr = pg.Rect(340, 628, 600, 32)
            UI.panel(surf, tr, alpha=238, radius=8, edge=UI.GOLD, top_rule=UI.GOLD)
            UI.text(surf, tr.centerx, tr.centery, toast.upper(), 13, UI.GOLD, "ExtraBold", anchor="center")

        UI.hint_bar(surf, [
            ("MOUSE CLICK", "Inspect Roster / Turn Face-Heel / Manage Teams"), ("1 - 4", "Switch Tabs"),
            ("T", "Create Tag Team"), ("ESC", "Main Menu"),
        ])

    def _draw_fed_titles_tab(self, surf, t, fed_state, mouse_pos: tuple[int, int], toast: str = "") -> None:
        from ui_mouse import draw_pill_button
        pg, UI = self.pg, self.UI
        has_open = any(not m.played for m in fed_state.card)
        cols_cfg = [
            ("world", "WORLD HEAVYWEIGHT", UI.GOLD, (184, 132, 20)),
            ("ic", "INTERCONTINENTAL", (92, 168, 255), (48, 96, 184)),
            ("tag", "WORLD TAG TEAM", (236, 98, 98), (186, 48, 56)),
        ]
        col_w, gap_x = 396, 16
        for ci, (bid, title_hdr, accent_txt, btn_col) in enumerate(cols_cfg):
            cx = 30 + ci * (col_w + gap_x)
            col_r = pg.Rect(cx, 102, col_w, 560)
            UI.panel(surf, col_r, alpha=214, radius=10, edge=accent_txt, top_rule=accent_txt)
            UI.text(surf, col_r.centerx, col_r.top + 16, title_hdr, 16, accent_txt, "ExtraBold", anchor="center")

            belt = fed_state.titles.get(bid)
            if belt is None:
                continue

            # Champion Showcase Card
            ch_r = pg.Rect(col_r.left + 12, col_r.top + 34, col_r.w - 24, 108)
            pg.draw.rect(surf, (18, 28, 60, 224), ch_r, border_radius=8)
            pg.draw.rect(surf, accent_txt, ch_r, 2, border_radius=8)
            if bid == "tag" and belt.holder_partner:
                p1r = pg.Rect(ch_r.left + 8, ch_r.top + 10, 48, 64)
                p2r = pg.Rect(p1r.right + 4, ch_r.top + 10, 48, 64)
                s1 = self._card_scaled(belt.holder, p1r.size)
                s2 = self._card_scaled(belt.holder_partner, p2r.size)
                if s1 is not None:
                    surf.blit(s1, p1r)
                if s2 is not None:
                    surf.blit(s2, p2r)
                tx = p2r.right + 10
                tm_c = fed_state.find_team_for_pair(belt.holder, belt.holder_partner)
                sub_rec = f"TEAM RECORD: {tm_c.wins}-{tm_c.losses}" if tm_c else f"{self._short_card_label(belt.holder, belt.holder)} & {self._short_card_label(belt.holder_partner, belt.holder_partner)}"
            else:
                pr = pg.Rect(ch_r.left + 10, ch_r.top + 10, 68, 88)
                sh = self._card_scaled(belt.holder, pr.size)
                if sh is not None:
                    surf.blit(sh, pr)
                tx = pr.right + 12
                w_c, l_c = fed_state.record_for(belt.holder)
                sub_rec = f"RECORD: {w_c}-{l_c}  •  {fed_state.alignment_for(belt.holder)}"
            UI.tag(surf, tx, ch_r.top + 16, "REIGNING CHAMPION" if bid != "tag" else "REIGNING CHAMPS", btn_col, 9)
            UI.text(surf, tx, ch_r.top + 30, belt.holder_label()[:21], 16, UI.WHITE, "ExtraBold")
            UI.text(surf, tx, ch_r.top + 54, f"DEFENSES: {belt.defenses}", 12, UI.GOLD, "ExtraBold", shadow=False)
            UI.text(surf, tx, ch_r.top + 71, sub_rec[:28], 10, UI.INK, "SemiBold", shadow=False)
            UI.text(surf, tx, ch_r.bottom - 7, f"WON: {belt.won_at[:30]}", 9, UI.MUTED, "SemiBold", anchor="bottomleft", shadow=False)

            # 1-Click Book Title Defense Tonight
            book_r = pg.Rect(col_r.left + 12, ch_r.bottom + 10, col_r.w - 24, 30)
            draw_pill_button(surf, pg, UI, book_r, "BOOK TITLE DEFENSE TONIGHT",
                             hovered=book_r.collidepoint(mouse_pos) and has_open,
                             accent=(46, 142, 76), disabled=not has_open, text_size=11, radius=6)
            if has_open:
                self.hits.add(book_r, "fed_book_title", bid, priority=3, tooltip="Book Champion vs. #1 Contender into next open slot")

            # Top-5 Contender Rankings (Click any row to promote to #1!)
            rk_top = book_r.bottom + 12
            UI.text(surf, col_r.left + 14, rk_top, "TOP-5 CONTENDERS  (CLICK TO SET #1)", 10, UI.GOLD, "ExtraBold", shadow=False)
            ranks = fed_state.contender_rankings(bid, limit=5)
            for ri, rk in enumerate(ranks):
                ry = rk_top + 18 + ri * 40
                rr = pg.Rect(col_r.left + 12, ry, col_r.w - 24, 36)
                hov_rk = rr.collidepoint(mouse_pos)
                is_top1 = (rk["rank"] == 1)
                bg = (42, 54, 96, 232) if hov_rk else ((34, 42, 78, 220) if is_top1 else (16, 24, 52, 198))
                ec = UI.GOLD if (is_top1 or hov_rk) else (56, 72, 116)
                pg.draw.rect(surf, bg, rr, border_radius=6)
                pg.draw.rect(surf, ec, rr, 2 if is_top1 else 1, border_radius=6)
                UI.tag(surf, rr.left + 6, rr.centery, f"#{rk['rank']}", (196, 140, 22) if is_top1 else (44, 60, 108), 10)
                if bid == "tag":
                    m0, m1 = rk["members"]
                    p1 = pg.Rect(rr.left + 40, rr.top + 4, 22, 28)
                    p2 = pg.Rect(p1.right + 2, rr.top + 4, 22, 28)
                    s1, s2 = self._card_scaled(m0, p1.size), self._card_scaled(m1, p2.size)
                    if s1 is not None:
                        surf.blit(s1, p1)
                    if s2 is not None:
                        surf.blit(s2, p2)
                    nx = p2.right + 8
                else:
                    p1 = pg.Rect(rr.left + 40, rr.top + 3, 24, 30)
                    s1 = self._card_scaled(rk["id"], p1.size)
                    if s1 is not None:
                        surf.blit(s1, p1)
                    nx = p1.right + 8
                UI.text(surf, nx, rr.centery - 6, str(rk["name"])[:24], 12, UI.GOLD if is_top1 else UI.WHITE, "ExtraBold", anchor="midleft", shadow=False)
                tag_note = "BOOKER #1" if rk["is_manual"] else rk["alignment"]
                UI.text(surf, nx, rr.centery + 9, tag_note, 9, UI.GOLD if rk["is_manual"] else UI.MUTED, "Bold", anchor="midleft", shadow=False)
                UI.tag(surf, rr.right - 8, rr.centery, f"{rk['wins']}-{rk['losses']}", (38, 54, 98), 10, anchor="midright")
                if not is_top1:
                    self.hits.add(rr, "fed_set_contender", (bid, rk["id"]), priority=3, tooltip=f"Promote {rk['name']} to #1 Contender")

            # Recent Reign History
            hist_top = rk_top + 18 + 5 * 40 + 8
            hist_r = pg.Rect(col_r.left + 12, hist_top, col_r.w - 24, col_r.bottom - hist_top - 10)
            pg.draw.rect(surf, (12, 18, 40, 200), hist_r, border_radius=7)
            pg.draw.rect(surf, (52, 68, 112), hist_r, 1, border_radius=7)
            UI.text(surf, hist_r.left + 10, hist_r.top + 6, "RECENT TITLE HISTORY", 10, UI.MUTED, "ExtraBold", shadow=False)
            if not belt.history:
                UI.text(surf, hist_r.left + 10, hist_r.top + 28, f"INAUGURAL: {belt.holder_label()[:24]}", 11, UI.INK, "SemiBold", shadow=False)
                UI.text(surf, hist_r.left + 10, hist_r.top + 48, "DEFEND ON WEEKLY SHOWS & PPVS!", 10, UI.MUTED, "SemiBold", shadow=False)
            else:
                for hi, hrec in enumerate(list(reversed(belt.history))[:3]):
                    w_nm = str(hrec.get("team_name") or self._name(str(hrec.get("winner", "")))[0])[:18]
                    ev_nm = str(hrec.get("event", ""))[:16]
                    dt_nm = str(hrec.get("date", ""))
                    UI.text(surf, hist_r.left + 10, hist_r.top + 24 + hi * 26,
                            f"{w_nm}  @ {ev_nm}", 11, UI.WHITE, "Bold", shadow=False)
                    UI.text(surf, hist_r.right - 8, hist_r.top + 24 + hi * 26,
                            dt_nm, 9, UI.MUTED, "SemiBold", anchor="topright", shadow=False)

        if toast:
            tr = pg.Rect(340, 628, 600, 32)
            UI.panel(surf, tr, alpha=238, radius=8, edge=UI.GOLD, top_rule=UI.GOLD)
            UI.text(surf, tr.centerx, tr.centery, toast.upper(), 13, UI.GOLD, "ExtraBold", anchor="center")

        UI.hint_bar(surf, [
            ("CLICK CONTENDER", "Promote to #1 Contender"), ("CLICK BOOK DEFENSE", "Add Title Match Tonight"),
            ("1 - 6", "Switch Tabs"), ("ESC", "Main Menu"),
        ])

    def _draw_fed_almanac_tab(
        self,
        surf,
        t,
        fed_state,
        mouse_pos: tuple[int, int],
        almanac_month: int = 1,
        toast: str = "",
    ) -> None:
        """WWE 2K17-inspired 7-Column Universe Calendar (MON-SUN x 4 Weeks) with Show Logos,
        Bottom Rivalries Portrait Cards, Unread News Counter, and 1-Click PPV Pre-Booking."""
        import federation3d as FED
        from ui_mouse import draw_pill_button
        pg, UI = self.pg, self.UI
        sel_m = max(1, min(12, int(almanac_month)))
        prev_m = 12 if sel_m == 1 else sel_m - 1
        next_m = 1 if sel_m == 12 else sel_m + 1
        ppv_info = FED.PPV_CALENDAR[(sel_m - 1) % 12]
        shows_sel_m = fed_state.shows_for_month(sel_m)
        can_prebook = (sel_m > fed_state.month) or (sel_m == fed_state.month and not fed_state.is_ppv)

        # ---- Top Header: LB PREV  |  CENTERED MONTH TITLE  |  NEXT RB ----
        UI.text(surf, 640, 56, f"YEAR {fed_state.year}  •  {fed_state.fed_name.upper()}", 11, UI.MUTED,
                "SemiBold", anchor="center", shadow=False)
        UI.text(surf, 640, 78, FED.MONTH_NAMES[sel_m - 1].upper(), 30, UI.WHITE, "ExtraBold", anchor="center")

        # Left LB Prev Month button & Right RB Next Month button
        lb_r = pg.Rect(42, 60, 140, 26)
        rb_r = pg.Rect(1098, 60, 140, 26)
        draw_pill_button(surf, pg, UI, lb_r, f"<  LB  {FED.MONTH_NAMES[prev_m - 1][:3].upper()}",
                         hovered=lb_r.collidepoint(mouse_pos), accent=(56, 62, 78), text_size=11, radius=4)
        draw_pill_button(surf, pg, UI, rb_r, f"{FED.MONTH_NAMES[next_m - 1][:3].upper()}  RB  >",
                         hovered=rb_r.collidepoint(mouse_pos), accent=(56, 62, 78), text_size=11, radius=4)
        self.hits.add(lb_r, "fed_almanac_step", -1, priority=3, tooltip=f"Previous month ({FED.MONTH_NAMES[prev_m - 1]})")
        self.hits.add(rb_r, "fed_almanac_step", 1, priority=3, tooltip=f"Next month ({FED.MONTH_NAMES[next_m - 1]})")

        # Sleek single-row 12-Month Quick-Jump Strip (exact 12 `fed_almanac_month` buttons!)
        mw_p, mh_p, mgx = 94, 22, 6
        strip_w = 12 * mw_p + 11 * mgx
        sx0 = (1280 - strip_w) // 2
        for pi, ppv in enumerate(FED.PPV_CALENDAR):
            m_no = int(ppv["month"])
            mrect = pg.Rect(sx0 + pi * (mw_p + mgx), 100, mw_p, mh_p)
            hov_m = mrect.collidepoint(mouse_pos)
            is_sel = (m_no == sel_m)
            is_cur = (m_no == fed_state.month)
            is_done = (m_no < fed_state.month)
            pre_n = len(fed_state.prebooked_matches_for(m_no))
            acc_m = UI.CRIMSON if is_sel else ((42, 136, 78) if is_done else ((184, 132, 20) if pre_n > 0 else (56, 62, 78)))
            lbl_m = f"{FED.MONTH_NAMES[m_no - 1][:3].upper()}" + (" *" if is_cur else (f" ({pre_n})" if pre_n > 0 else ""))
            draw_pill_button(surf, pg, UI, mrect, lbl_m, hovered=hov_m, active=is_sel, accent=acc_m, text_size=10, radius=4)
            self.hits.add(mrect, "fed_almanac_month", m_no, priority=3, tooltip=f"{FED.MONTH_NAMES[m_no - 1]} — {ppv['name']}")

        # ---- 7-Column x 4-Row WWE 2K17 Calendar Grid (MON - SUN) ----
        days = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
        col_w, row_h, gx, gy = 166, 78, 6, 6
        grid_w = 7 * col_w + 6 * gx
        gx0 = (1280 - grid_w) // 2
        hdr_y = 132
        grid_y0 = 152

        for ci, dname in enumerate(days):
            cx = gx0 + ci * (col_w + gx) + col_w // 2
            UI.text(surf, cx, hdr_y, dname, 12, UI.WHITE if ci in (0, 6) else UI.MUTED,
                    "ExtraBold", anchor="center", shadow=False)

        weekly_logo = self._ring_logo(getattr(fed_state, "default_ring", "wwf"), (116, 48))
        ppv_ring_id = fed_state.ppv_ring_for(sel_m)
        ppv_logo = self._ring_logo(ppv_ring_id, (112, 42))

        for wk in range(1, 5):
            ry = grid_y0 + (wk - 1) * (row_h + gy)
            for ci in range(7):
                cell = pg.Rect(gx0 + ci * (col_w + gx), ry, col_w, row_h)
                is_mon = (ci == 0)
                is_ppv_cell = (wk == 4 and ci == 6)  # Week 4 Sunday Marquee PPV slot (2K17 layout)

                is_today_mon = is_mon and (sel_m == fed_state.month and wk == fed_state.week and not fed_state.is_ppv)
                is_past_mon = is_mon and ((sel_m < fed_state.month) or (sel_m == fed_state.month and (wk < fed_state.week or (wk == fed_state.week and fed_state.is_ppv))))
                is_today_ppv = is_ppv_cell and (sel_m == fed_state.month and fed_state.is_ppv)
                is_past_ppv = is_ppv_cell and (sel_m < fed_state.month)

                active_cell = is_today_mon or is_today_ppv
                hov_c = cell.collidepoint(mouse_pos)
                bg_c = (46, 20, 24, 220) if active_cell else ((24, 26, 32, 200) if (is_mon or is_ppv_cell) else (18, 20, 25, 165))
                edge_c = UI.CRIMSON if active_cell else ((UI.GOLD if is_ppv_cell else (112, 118, 134)) if hov_c else (62, 66, 78))
                UI.alpha_rect(surf, cell, bg_c, border_col=edge_c, border_w=2 if (active_cell or hov_c) else 1)

                if is_mon:
                    mon_arch = next((s for s in shows_sel_m if s.get("show_kind") != "ppv" and int(s.get("week", 0)) == wk), None)
                    if weekly_logo is not None:
                        surf.blit(weekly_logo, weekly_logo.get_rect(center=(cell.centerx, cell.centery - 7)))
                    else:
                        sh_short = fed_state.weekly_show_name[:14].upper()
                        UI.text(surf, cell.centerx, cell.centery - 8, sh_short, 14, UI.CRIMSON if active_cell else UI.WHITE,
                                "ExtraBold", anchor="center", shadow=False)
                    if is_today_mon:
                        UI.text(surf, cell.centerx, cell.bottom - 12, "TONIGHT  •  OPEN CARD", 9, UI.GOLD, "ExtraBold", anchor="center", shadow=False)
                        self.hits.add(cell, "fed_tab", 0, priority=3, tooltip="Jump to Tonight's Match Card")
                    elif mon_arch is not None:
                        UI.text(surf, cell.centerx, cell.bottom - 12, f"DONE  •  {float(mon_arch.get('avg_stars', 0.0)):.2f} / 5",
                                9, UI.GREEN, "ExtraBold", anchor="center", shadow=False)
                    elif is_past_mon:
                        UI.text(surf, cell.centerx, cell.bottom - 12, "COMPLETED", 9, UI.GREEN, "ExtraBold", anchor="center", shadow=False)
                    else:
                        UI.text(surf, cell.centerx, cell.bottom - 12, f"WK {wk} WEEKLY TV", 9, UI.MUTED, "SemiBold", anchor="center", shadow=False)

                elif is_ppv_cell:
                    ppv_arch = next((s for s in reversed(shows_sel_m) if s.get("show_kind") == "ppv"), None)
                    pre_c = len(fed_state.prebooked_matches_for(sel_m))
                    if ppv_logo is not None:
                        surf.blit(ppv_logo, ppv_logo.get_rect(center=(cell.centerx, cell.top + 26)))
                    p_nm = str(ppv_info["name"])[:18].upper()
                    UI.text(surf, cell.centerx, cell.bottom - 26, p_nm, 11, UI.GOLD, "ExtraBold", anchor="center", shadow=False)
                    if is_today_ppv:
                        UI.text(surf, cell.centerx, cell.bottom - 11, "PPV LIVE!  OPEN CARD", 9, UI.WHITE, "ExtraBold", anchor="center", shadow=False)
                        self.hits.add(cell, "fed_tab", 0, priority=3, tooltip="Jump to Tonight's Live PPV Card")
                    elif ppv_arch is not None:
                        UI.text(surf, cell.centerx, cell.bottom - 11, f"DONE • {float(ppv_arch.get('avg_stars', 0.0)):.2f} / 5",
                                9, UI.GREEN, "ExtraBold", anchor="center", shadow=False)
                    elif pre_c > 0:
                        UI.text(surf, cell.centerx, cell.bottom - 11, f"PRE-BOOKED ({pre_c}/4)", 9, UI.BLUE, "ExtraBold", anchor="center", shadow=False)
                    else:
                        UI.text(surf, cell.centerx, cell.bottom - 11, f"PPV • {ppv_ring_id.upper()}", 9, UI.MUTED, "SemiBold", anchor="center", shadow=False)

                elif wk == 4 and ci == 3:
                    # Subtle Go-Home hype indicator mid-week before PPV
                    UI.text(surf, cell.centerx, cell.centery, "GO-HOME HYPE", 10, (124, 130, 148), "SemiBold", anchor="center", shadow=False)

        # ---- Bottom Broadcast Dock (WWE 2K17 Layout: Left = Rivalries Portraits | Right = Unread News + PPV Desk) ----
        dock_y = 496
        UI.text(surf, gx0, dock_y, f"RIVALRIES ON {fed_state.weekly_show_name[:22].upper()}", 13, UI.INK,
                "SemiBold", shadow=False)

        rivs = fed_state.active_rivalries()[:3]
        rc_w, rc_h, rc_g = 242, 136, 10
        for ri in range(3):
            rr = pg.Rect(gx0 + ri * (rc_w + rc_g), dock_y + 20, rc_w, rc_h)
            hov_r = rr.collidepoint(mouse_pos)
            UI.alpha_rect(surf, rr, (22, 24, 30, 228), border_col=UI.WHITE if hov_r else (94, 98, 112), border_w=2 if hov_r else 1)
            if ri < len(rivs):
                riv = rivs[ri]
                self.hits.add(rr, "fed_tab", 1, priority=2, tooltip="Open Rivalries & Feud Manager")
                sa = list(getattr(riv, "side_a", ()) or ())
                sb = list(getattr(riv, "side_b", ()) or ())
                lids = (sa[:2] + sb[:2]) if (riv.kind == "tag" and len(sa) >= 2 and len(sb) >= 2) else (sa[:1] + sb[:1])
                slot_w = (rc_w - 2) // max(1, len(lids))
                for li, lid in enumerate(lids):
                    pr = pg.Rect(rr.left + 1 + li * slot_w, rr.top + 1, slot_w, rc_h - 25)
                    pic = self._rivalry_bust(lid, pr.size)
                    if pic is not None:
                        surf.blit(pic, pr)
                    else:
                        pg.draw.rect(surf, (34, 38, 48), pr.inflate(-2, -2))
                        lbl = UI.fit(self._short_card_label(lid, self._name(lid)[0]), 11, "ExtraBold", pr.w - 8)
                        UI.text(surf, pr.centerx, pr.centery, lbl, 11, UI.WHITE, "ExtraBold", anchor="center", shadow=False)
                # Sleek bottom rivalry strip
                strip = pg.Rect(rr.left + 1, rr.bottom - 24, rr.w - 2, 23)
                UI.alpha_rect(surf, strip, (10, 11, 15, 240))
                rcol = UI.CRIMSON if riv.heat >= 70 else (UI.GOLD if riv.heat >= 35 else UI.BLUE)
                pg.draw.rect(surf, rcol, (strip.left, strip.top, strip.w, 2))
                a_nm = self._short_card_label(sa[0], self._name(sa[0])[0]) if sa else "SIDE A"
                b_nm = self._short_card_label(sb[0], self._name(sb[0])[0]) if sb else "SIDE B"
                nm_pair = f"{a_nm} VS {b_nm}"
                npx_r = 10
                while npx_r > 8 and UI.text_w(nm_pair, npx_r, "ExtraBold") > strip.w - 64:
                    npx_r -= 1
                UI.text(surf, strip.left + 8, strip.centery + 1, nm_pair, npx_r, UI.WHITE, "ExtraBold", anchor="midleft", shadow=False)
                UI.text(surf, strip.right - 8, strip.centery + 1, f"HEAT {riv.heat}", 10, rcol, "ExtraBold", anchor="midright", shadow=False)
            else:
                self.hits.add(rr, "fed_new_rivalry", None, priority=2, tooltip="Start a new Federation Rivalry")
                UI.text(surf, rr.centerx, rr.centery - 8, "+ OPEN RIVALRY SLOT", 12, UI.MUTED, "ExtraBold", anchor="center", shadow=False)
                UI.text(surf, rr.centerx, rr.centery + 12, "CLICK TO BOOK NEW FEUD", 10, (112, 118, 134), "SemiBold", anchor="center", shadow=False)

        # Right Bottom: WWE 2K17 "UNREAD NEWS   N" + Compact PPV Ring & Pre-Book Strip
        rn_x = gx0 + 3 * (rc_w + rc_g) + 14
        rn_w = (gx0 + grid_w) - rn_x
        news_n = len(fed_state.news_feed)
        UI.text(surf, rn_x, dock_y + 34, "UNREAD NEWS", 20, UI.INK, "SemiBold", shadow=False)
        UI.text(surf, gx0 + grid_w - 8, dock_y + 24, str(news_n), 36, UI.WHITE, "ExtraBold", anchor="topright")
        if fed_state.news_feed:
            hl = UI.fit(str(fed_state.news_feed[0]), 11, "SemiBold", rn_w)   # whole words, with … (WRC3)
            UI.text(surf, rn_x, dock_y + 70, hl, 11, UI.MUTED, "SemiBold", shadow=False)
        else:
            UI.text(surf, rn_x, dock_y + 70, f"NEXT PPV: {ppv_info['name']}  •  {ppv_ring_id.upper()} RING",
                    11, UI.MUTED, "SemiBold", shadow=False)

        # Compact PPV Controls Row (preserves `fed_ppv_ring_cycle` + `fed_prebook_*` hitzones!)
        ppv_y1 = dock_y + 98
        ring_r = pg.Rect(rn_x, ppv_y1, 136, 26)
        draw_pill_button(surf, pg, UI, ring_r, f"RING: {ppv_ring_id.upper()} >", hovered=ring_r.collidepoint(mouse_pos),
                         accent=(56, 68, 96), text_size=10, radius=4)
        self.hits.add(ring_r, "fed_ppv_ring_cycle", sel_m, priority=3, tooltip=f"Change Ring Theme for {ppv_info['name']}")

        pre_list = fed_state.prebooked_matches_for(sel_m)
        if can_prebook:
            b1 = pg.Rect(ring_r.right + 6, ppv_y1, 96, 26)
            b2 = pg.Rect(b1.right + 6, ppv_y1, 88, 26)
            b3 = pg.Rect(b2.right + 6, ppv_y1, 86, 26)
            draw_pill_button(surf, pg, UI, b1, "+ WORLD", hovered=b1.collidepoint(mouse_pos), accent=(184, 132, 20), text_size=10, radius=4)
            draw_pill_button(surf, pg, UI, b2, "+ FEUD", hovered=b2.collidepoint(mouse_pos), accent=UI.CRIMSON, text_size=10, radius=4)
            draw_pill_button(surf, pg, UI, b3, "+ TAG", hovered=b3.collidepoint(mouse_pos), accent=(44, 136, 76), text_size=10, radius=4)
            self.hits.add(b1, "fed_prebook_world", sel_m, priority=3, tooltip="Pre-book World Title match for this PPV")
            self.hits.add(b2, "fed_prebook_feud", sel_m, priority=3, tooltip="Pre-book hottest Rivalry blowoff for this PPV")
            self.hits.add(b3, "fed_prebook_tag", sel_m, priority=3, tooltip="Pre-book World Tag Title match for this PPV")

            ppv_y2 = dock_y + 130
            if pre_list:
                UI.text(surf, rn_x, ppv_y2 + 6, UI.fit(f"PRE-BOOKED ({len(pre_list)}/4): {self._name(pre_list[0].p1)[0]} VS {self._name(pre_list[0].p2)[0]}", 10, "ExtraBold", rn_w),
                        10, UI.GOLD, "ExtraBold", shadow=False)
                b4 = pg.Rect(gx0 + grid_w - 72, ppv_y2, 72, 22)
                draw_pill_button(surf, pg, UI, b4, "CLEAR", hovered=b4.collidepoint(mouse_pos), accent=(116, 42, 48), text_size=9, radius=4)
                self.hits.add(b4, "fed_prebook_clear", sel_m, priority=3, tooltip="Clear pre-booked matches for this month")
            else:
                UI.text(surf, rn_x, ppv_y2 + 6, UI.fit(f"{ppv_info['name']}: {ppv_info['tagline']}", 10, "SemiBold", rn_w), 10, UI.MUTED, "SemiBold", shadow=False)
        else:
            latest = next((s for s in reversed(shows_sel_m) if s.get("show_kind") == "ppv"), shows_sel_m[-1] if shows_sel_m else None)
            if latest:
                UI.text(surf, ring_r.right + 10, ppv_y1 + 6,
                        f"ARCHIVED: {latest['show_name'][:20]} • {float(latest.get('avg_stars', 0.0)):.2f}/5",
                        11, UI.GREEN, "ExtraBold", shadow=False)

        # Year-End Awards readout (surfaces fed_state.year_awards / best_match_year!)
        awards = getattr(fed_state, "year_awards", None) or []
        best_m = getattr(fed_state, "best_match_year", None)
        if awards:
            la = awards[-1]
            mvp = self._name(str(la.get("wrestler_of_year", "")))[0] if la.get("wrestler_of_year") else "TBD"
            UI.text(surf, rn_x, dock_y + 150, f"Y{la.get('year', fed_state.year)} AWARDS • WOTY: {mvp[:18]}",
                    10, UI.GOLD, "ExtraBold", shadow=False)
        elif isinstance(best_m, dict) and best_m.get("stars"):
            UI.text(surf, rn_x, dock_y + 150, f"MOTY LEADER: {str(best_m.get('label', ''))[:24]} ({float(best_m['stars']):.2f}/5)",
                    10, UI.GOLD, "SemiBold", shadow=False)

        if toast:
            tr = pg.Rect(340, 628, 600, 30)
            UI.panel(surf, tr, alpha=238, radius=6, edge=UI.GOLD, top_rule=UI.GOLD)
            UI.text(surf, tr.centerx, tr.centery, toast.upper(), 12, UI.GOLD, "ExtraBold", anchor="center")

        UI.controller_footer(surf, [
            ("A", "Open Show"),
            ("LB", f"{FED.MONTH_NAMES[prev_m - 1]}"),
            ("RB", f"{FED.MONTH_NAMES[next_m - 1]}"),
            ("Y", "Edit / Pre-Book"),
            ("B", "Back"),
        ])

    def _draw_fed_settings_tab(
        self,
        surf,
        t,
        fed_state,
        mouse_pos: tuple[int, int],
        fed_store=None,
        settings_focus: str = "",
        wizard_draft: dict | None = None,
        toast: str = "",
    ) -> None:
        import federation3d as FED
        from ui_mouse import draw_pill_button
        pg, UI = self.pg, self.UI

        # Top Row: 3 Independent Federation Save Slots
        active_slot = int(getattr(fed_store, "active_slot", 1)) if fed_store is not None else 1
        sw, gap_s = 396, 16
        for si in range(1, 4):
            sx = 30 + (si - 1) * (sw + gap_s)
            sr = pg.Rect(sx, 102, sw, 146)
            is_act = (si == active_slot)
            hov = sr.collidepoint(mouse_pos)
            UI.panel(surf, sr, alpha=224 if is_act else 204, radius=10,
                     edge=UI.GOLD if is_act else (UI.WHITE if hov else UI.CARD_EDGE),
                     top_rule=UI.GOLD if is_act else UI.BLUE)
            info = fed_store.slot_summary(si) if fed_store is not None else {
                "slot": si, "exists": is_act, "fed_name": fed_state.fed_name if is_act else "EMPTY SAVE SLOT",
                "date": fed_state.short_date() if is_act else "—",
                "world_champ": self._name(fed_state.title_holder("world"))[0] if is_act else "—",
                "ring": fed_state.default_ring.upper() if is_act else "—",
                "shows": len(fed_state.show_history) if is_act else 0,
            }
            UI.tag(surf, sr.left + 12, sr.top + 18, f"SAVE SLOT {si}", (184, 132, 20) if is_act else (48, 86, 168), 10)
            if is_act:
                UI.tag(surf, sr.right - 12, sr.top + 18, "ACTIVE", (46, 142, 76), 10, anchor="midright")
            else:
                UI.tag(surf, sr.right - 12, sr.top + 18, "SAVED" if info["exists"] else "EMPTY",
                       (44, 68, 118) if info["exists"] else (58, 62, 82), 10, anchor="midright")

            UI.text(surf, sr.left + 12, sr.top + 36, str(info["fed_name"])[:28], 15,
                    UI.GOLD if is_act else UI.WHITE, "ExtraBold")
            UI.text(surf, sr.left + 12, sr.top + 60, f"DATE: {info['date']}   •   RING: {info['ring']}",
                    11, UI.INK, "SemiBold", shadow=False)
            UI.text(surf, sr.left + 12, sr.top + 79, f"WORLD CHAMP: {str(info['world_champ'])[:22]}   •   SHOWS: {info['shows']}",
                    10, UI.MUTED, "SemiBold", shadow=False)

            btn_r = pg.Rect(sr.left + 12, sr.bottom - 38, sr.w - 24, 28)
            if is_act:
                draw_pill_button(surf, pg, UI, btn_r, "SAVE ACTIVE SLOT NOW", hovered=btn_r.collidepoint(mouse_pos),
                                 accent=(46, 142, 76), text_size=11, radius=6)
                self.hits.add(btn_r, "fed_save_now", si, priority=3, tooltip="Force-save this Federation slot to disk")
            else:
                lbl = "LOAD THIS FEDERATION SLOT" if info["exists"] else "SWITCH TO EMPTY SLOT"
                draw_pill_button(surf, pg, UI, btn_r, lbl, hovered=btn_r.collidepoint(mouse_pos),
                                 accent=(48, 96, 184), text_size=11, radius=6)
                self.hits.add(btn_r, "fed_switch_slot", si, priority=3, tooltip=f"Save current slot & switch to Save Slot {si}")

        # Bottom Left: Active Federation Identity & Match Rules
        bl = pg.Rect(30, 260, 600, 402)
        UI.panel(surf, bl, alpha=214, radius=10, edge=UI.BLUE, top_rule=UI.BLUE)
        UI.text(surf, bl.left + 14, bl.top + 12, "FEDERATION IDENTITY & MATCH SETTINGS  (CLICK FIELDS TO TYPE)",
                12, UI.GOLD, "ExtraBold", shadow=False)

        blink = "_" if int(t * 2.4) % 2 == 0 else ""
        # Editable Federation Name
        UI.text(surf, bl.left + 16, bl.top + 42, "FEDERATION NAME", 10, UI.MUTED, "ExtraBold", shadow=False)
        fn_r = pg.Rect(bl.left + 16, bl.top + 58, bl.w - 32, 34)
        fn_act = (settings_focus == "fed_name")
        pg.draw.rect(surf, (24, 38, 84, 236) if fn_act else (16, 24, 52, 214), fn_r, border_radius=7)
        pg.draw.rect(surf, UI.GOLD if fn_act else (62, 82, 132), fn_r, 2 if fn_act else 1, border_radius=7)
        UI.text(surf, fn_r.left + 12, fn_r.centery, fed_state.fed_name + (blink if fn_act else ""), 15, UI.WHITE, "ExtraBold", anchor="midleft", shadow=False)
        if fn_act:
            UI.tag(surf, fn_r.right - 8, fn_r.centery, "TYPING", (196, 140, 22), 9, anchor="midright")
        self.hits.add(fn_r, "fed_focus_input", "fed_name", priority=3, tooltip="Click & type to rename your Federation")

        # Editable Weekly Show Name
        UI.text(surf, bl.left + 16, bl.top + 104, "MONDAY WEEKLY SHOW NAME", 10, UI.MUTED, "ExtraBold", shadow=False)
        ws_r = pg.Rect(bl.left + 16, bl.top + 120, bl.w - 32, 34)
        ws_act = (settings_focus == "weekly_show")
        pg.draw.rect(surf, (24, 38, 84, 236) if ws_act else (16, 24, 52, 214), ws_r, border_radius=7)
        pg.draw.rect(surf, UI.GOLD if ws_act else (62, 82, 132), ws_r, 2 if ws_act else 1, border_radius=7)
        UI.text(surf, ws_r.left + 12, ws_r.centery, fed_state.weekly_show_name + (blink if ws_act else ""), 15, UI.WHITE, "ExtraBold", anchor="midleft", shadow=False)
        if ws_act:
            UI.tag(surf, ws_r.right - 8, ws_r.centery, "TYPING", (196, 140, 22), 9, anchor="midright")
        self.hits.add(ws_r, "fed_focus_input", "weekly_show", priority=3, tooltip="Click & type to rename your Weekly TV Show")

        # Default Promotion Ring Selector
        UI.text(surf, bl.left + 16, bl.top + 170, "DEFAULT WEEKLY PROMOTION RING", 10, UI.MUTED, "ExtraBold", shadow=False)
        rx = bl.left + 16
        for rid in FED.VALID_RING_IDS:
            rr = pg.Rect(rx, bl.top + 188, 88, 30)
            draw_pill_button(surf, pg, UI, rr, rid.upper(), hovered=rr.collidepoint(mouse_pos),
                             active=(fed_state.default_ring == rid), accent=(184, 132, 20), text_size=11, radius=6)
            self.hits.add(rr, "fed_set_ring", rid, priority=3, tooltip=f"Set default weekly ring to {rid.upper()}")
            rx += 95

        # AI Difficulty Selector
        UI.text(surf, bl.left + 16, bl.top + 234, "LIVE 3D AI MATCH DIFFICULTY", 10, UI.MUTED, "ExtraBold", shadow=False)
        dx = bl.left + 16
        for diff in FED.VALID_DIFFICULTIES:
            dr = pg.Rect(dx, bl.top + 252, 134, 30)
            draw_pill_button(surf, pg, UI, dr, diff, hovered=dr.collidepoint(mouse_pos),
                             active=(fed_state.ai_difficulty == diff), accent=(48, 96, 184), text_size=11, radius=6)
            self.hits.add(dr, "fed_set_diff", diff, priority=3, tooltip=f"Set live 3D AI difficulty to {diff}")
            dx += 142

        # 3D Ring Entrances Toggle
        UI.text(surf, bl.left + 16, bl.top + 298, "3D RING ENTRANCES & RIVALRY CHYRONS", 10, UI.MUTED, "ExtraBold", shadow=False)
        for ei, (ev_val, ev_lbl, ev_col) in enumerate(((True, "ENTRANCES ON", (46, 142, 76)), (False, "FAST START (OFF)", (146, 56, 62)))):
            er = pg.Rect(bl.left + 16 + ei * 186, bl.top + 316, 176, 30)
            draw_pill_button(surf, pg, UI, er, ev_lbl, hovered=er.collidepoint(mouse_pos),
                             active=(bool(fed_state.entrances_enabled) == ev_val), accent=ev_col, text_size=11, radius=6)
            self.hits.add(er, "fed_set_entrances", ev_val, priority=3)

        UI.text(surf, bl.left + 16, bl.bottom - 20, "FATIGUE: OFF (PURE SANDBOX BOOKING)   •   CARD: 3 WEEKLY / 4 PPV",
                10, UI.MUTED, "SemiBold", shadow=False)

        # Bottom Right: New Federation Quick Setup Wizard
        br = pg.Rect(646, 260, 604, 402)
        UI.panel(surf, br, alpha=214, radius=10, edge=UI.GOLD, top_rule=UI.GOLD)
        UI.text(surf, br.left + 14, br.top + 12, f"NEW FEDERATION SETUP WIZARD  (OVERWRITES SLOT {active_slot})",
                12, UI.GOLD, "ExtraBold", shadow=False)

        wd = wizard_draft or {"wc": "hogan", "ic": "perfect", "ring": "wwf", "fed_name": "EMPIRE SPORTS PRO WRESTLING", "weekly": "MONDAY NIGHT WRESTLING"}
        # Brand Presets
        UI.text(surf, br.left + 16, br.top + 42, "1-CLICK ERA PRESETS", 10, UI.MUTED, "ExtraBold", shadow=False)
        presets = [
            ("wwf", "WWF GOLDEN ERA", "EMPIRE SPORTS PRO WRESTLING", "MONDAY NIGHT WRESTLING"),
            ("wcw", "WCW NITRO ERA", "WCW CHAMPIONSHIP WRESTLING", "MONDAY NITRO"),
            ("nwo", "nWo TAKEOVER", "NEW WORLD ORDER", "nWo MONDAY SOULED OUT"),
        ]
        for pi, (pring, plbl, pfn, pwk) in enumerate(presets):
            pr_r = pg.Rect(br.left + 16 + pi * 192, br.top + 58, 184, 30)
            draw_pill_button(surf, pg, UI, pr_r, plbl, hovered=pr_r.collidepoint(mouse_pos),
                             active=(wd.get("ring") == pring and wd.get("fed_name") == pfn),
                             accent=(184, 132, 20), text_size=10, radius=6)
            self.hits.add(pr_r, "fed_wiz_preset", (pring, pfn, pwk), priority=3, tooltip=f"Load {plbl} brand preset")

        # Starting World & IC Champion Pickers
        for ci, (ckey, clbl, step_act) in enumerate((("wc", "STARTING WORLD HEAVYWEIGHT CHAMP", "fed_wiz_wc"), ("ic", "STARTING INTERCONTINENTAL CHAMP", "fed_wiz_ic"))):
            cy = br.top + 104 + ci * 92
            cr = pg.Rect(br.left + 16, cy, br.w - 32, 80)
            pg.draw.rect(surf, (16, 24, 52, 214), cr, border_radius=8)
            pg.draw.rect(surf, UI.GOLD if ci == 0 else (64, 96, 168), cr, 1, border_radius=8)
            lid = str(wd.get(ckey, "hogan" if ci == 0 else "perfect"))
            pic = pg.Rect(cr.left + 8, cr.top + 7, 52, 66)
            sh = self._card_scaled(lid, pic.size)
            if sh is not None:
                surf.blit(sh, pic)
            UI.text(surf, pic.right + 12, cr.top + 10, clbl, 10, UI.GOLD if ci == 0 else UI.INK, "ExtraBold", shadow=False)
            UI.text(surf, pic.right + 12, cr.bottom - 14, self._name(lid)[0], 20, UI.WHITE, "ExtraBold", anchor="bottomleft", shadow=False)
            btn_r = pg.Rect(cr.right - 42, cr.centery - 16, 32, 32)
            btn_l = pg.Rect(btn_r.left - 40, cr.centery - 16, 32, 32)
            draw_pill_button(surf, pg, UI, btn_l, "<", hovered=btn_l.collidepoint(mouse_pos), accent=(52, 74, 128), text_size=13)
            draw_pill_button(surf, pg, UI, btn_r, ">", hovered=btn_r.collidepoint(mouse_pos), accent=(52, 74, 128), text_size=13)
            self.hits.add(btn_l, step_act, -1, priority=3)
            self.hits.add(btn_r, step_act, 1, priority=3)

        UI.text(surf, br.left + 16, br.top + 298,
                f"BRAND: {str(wd.get('fed_name', ''))[:28]}  •  TV: {str(wd.get('weekly', ''))[:24]}  •  RING: {str(wd.get('ring', 'wwf')).upper()}",
                10, UI.INK, "SemiBold", shadow=False)

        launch_r = pg.Rect(br.left + 16, br.bottom - 54, br.w - 32, 38)
        draw_pill_button(surf, pg, UI, launch_r, f"LAUNCH NEW FEDERATION IN SAVE SLOT {active_slot}",
                         hovered=launch_r.collidepoint(mouse_pos), accent=(46, 142, 76), text_size=13, radius=8)
        self.hits.add(launch_r, "fed_wiz_launch", None, priority=3, tooltip="Start a fresh Year 1 Federation with these settings")

        if toast:
            tr = pg.Rect(340, 628, 600, 32)
            UI.panel(surf, tr, alpha=238, radius=8, edge=UI.GOLD, top_rule=UI.GOLD)
            UI.text(surf, tr.centerx, tr.centery, toast.upper(), 13, UI.GOLD, "ExtraBold", anchor="center")

        UI.hint_bar(surf, [
            ("CLICK SLOT", "Switch Between 3 Independent Saves"), ("CLICK TEXT BOX", "Type Brand / Show Name"),
            ("1 - 6", "Switch Tabs"), ("ESC", "Main Menu"),
        ])

    def draw_fed_edit(
        self,
        surf,
        t,
        fed_state,
        slot_idx: int,
        field_cursor: int,
        mouse_pos: tuple[int, int] = (-1, -1),
        pick_field: str = "p1",
    ):
        import federation3d as FED
        from ui_mouse import draw_pill_button, draw_tooltip
        pg, UI = self.pg, self.UI
        self.draw_fed_hub(surf, t, fed_state, slot_idx, tab=0, mouse_pos=(-1, -1))
        self.hits.clear()
        self.mouse_pos = mouse_pos
        UI.veil(surf, 178)
        bm = fed_state.card[slot_idx]
        riv = fed_state.find_rivalry_for_match(bm)
        box = pg.Rect(50, 40, 1180, 626)
        UI.panel(surf, box, alpha=248, radius=14, edge=UI.GOLD, top_rule=UI.GOLD)

        # Header + Swap + Save buttons
        UI.text(surf, box.left + 22, box.top + 16, f"BOOKER MATCH BUILDER  •  MATCH {slot_idx + 1} ({bm.label})",
                21, UI.GOLD, "ExtraBold")
        if riv is not None:
            rcol = (196, 36, 46) if riv.heat >= 70 else (204, 114, 24)
            UI.tag(surf, box.centerx + 40, box.top + 28, f"LINKED FEUD: {riv.intensity_label()} (HEAT {riv.heat})", rcol, 11, anchor="center")
        save_r = pg.Rect(box.right - 138, box.top + 14, 120, 30)
        play_r = pg.Rect(save_r.left - 116, box.top + 14, 108, 30)
        sim_r = pg.Rect(play_r.left - 96, box.top + 14, 88, 30)
        swap_r = pg.Rect(sim_r.left - 108, box.top + 14, 100, 30)
        draw_pill_button(surf, pg, UI, save_r, "SAVE & CLOSE", hovered=save_r.collidepoint(mouse_pos), accent=(46, 142, 76), text_size=11)
        self.hits.add(save_r, "edit_close", None, priority=12, tooltip="Save match & return to Booker Desk")
        draw_pill_button(surf, pg, UI, play_r, "PLAY MATCH >", hovered=play_r.collidepoint(mouse_pos), accent=(36, 118, 206), text_size=11)
        self.hits.add(play_r, "edit_play", None, priority=12, tooltip="Save & play this match immediately as Side 1")
        draw_pill_button(surf, pg, UI, sim_r, "SIM NOW", hovered=sim_r.collidepoint(mouse_pos), accent=(184, 102, 28), text_size=11)
        self.hits.add(sim_r, "edit_sim", None, priority=12, tooltip="Save & quick-sim this match now")
        if bm.mode != "rumble":
            draw_pill_button(surf, pg, UI, swap_r, "SWAP SIDES", hovered=swap_r.collidepoint(mouse_pos), accent=(56, 86, 152), text_size=10)
            self.hits.add(swap_r, "edit_swap", None, priority=12, tooltip="Swap Side 1 <-> Side 2")

        # Row 1: Match Type Clickable Pills
        y1 = box.top + 58
        UI.text(surf, box.left + 22, y1 + 14, "MATCH TYPE", 12, UI.MUTED, "ExtraBold", anchor="midleft", shadow=False)
        mx_b = box.left + 132
        for mkey in FED.BOOKABLE_MODES:
            mlbl = "RUMBLE" if mkey == "rumble" else FED.MODE_LABELS[mkey]
            mw = max(78, UI.text_w(mlbl, 11, "ExtraBold") + 22)
            mr = pg.Rect(mx_b, y1, mw, 28)
            draw_pill_button(surf, pg, UI, mr, mlbl, hovered=mr.collidepoint(mouse_pos), active=(bm.mode == mkey),
                             accent=(184, 132, 20) if bm.mode == mkey else (48, 86, 168), text_size=11)
            self.hits.add(mr, "edit_mode", mkey, priority=12, tooltip=f"Set match type: {FED.MODE_LABELS[mkey]}")
            mx_b += mw + 6

        # Row 2: Championship & Pre-Match Hook Pills (supports Singles Titles AND World Tag Team Titles!)
        y2 = y1 + 36
        UI.text(surf, box.left + 22, y2 + 14, "TITLE STAKES", 12, UI.MUTED, "ExtraBold", anchor="midleft", shadow=False)
        tx_b = box.left + 132
        if bm.mode == "tag":
            title_opts = ((None, "NON-TITLE", 104), ("tag", "WORLD TAG TITLES", 168))
            can_title = True
        else:
            title_opts = ((None, "NON-TITLE", 104), ("world", "WORLD TITLE", 108), ("ic", "IC TITLE", 96))
            can_title = bm.mode in FED.SINGLES_TITLE_MODES
        for tkey, tlbl, tw in title_opts:
            tr = pg.Rect(tx_b, y2, tw, 28)
            draw_pill_button(surf, pg, UI, tr, tlbl, hovered=tr.collidepoint(mouse_pos) and can_title,
                             active=(bm.title_id == tkey and can_title),
                             accent=(184, 132, 20), disabled=not can_title, text_size=11)
            if can_title:
                self.hits.add(tr, "edit_title", tkey, priority=12, tooltip=f"Put {tlbl} on the line")
            tx_b += tw + 6

        UI.text(surf, box.left + 492, y2 + 14, "PRE-MATCH HOOK", 12, UI.MUTED, "ExtraBold", anchor="midleft", shadow=False)
        px_b = box.left + 622
        for akey in FED.PRE_ANGLES:
            albl = FED.PRE_ANGLE_LABELS[akey]
            aw = max(78, UI.text_w(albl, 10, "ExtraBold") + 20)
            ar = pg.Rect(px_b, y2, aw, 28)
            draw_pill_button(surf, pg, UI, ar, albl, hovered=ar.collidepoint(mouse_pos), active=(bm.pre_angle == akey),
                             accent=(196, 104, 24), text_size=10)
            self.hits.add(ar, "edit_pre_angle", akey, priority=12, tooltip=f"Pre-match hook (+{FED.PRE_ANGLE_HEAT[akey]} Heat)")
            px_b += aw + 6

        # Row 3: Post-Match Hook Pills
        y3 = y2 + 36
        UI.text(surf, box.left + 22, y3 + 14, "POST-MATCH HOOK", 12, UI.MUTED, "ExtraBold", anchor="midleft", shadow=False)
        qx_b = box.left + 162
        for akey in FED.POST_ANGLES:
            albl = FED.POST_ANGLE_LABELS[akey]
            aw = max(86, UI.text_w(albl, 10, "ExtraBold") + 22)
            ar = pg.Rect(qx_b, y3, aw, 28)
            draw_pill_button(surf, pg, UI, ar, albl, hovered=ar.collidepoint(mouse_pos), active=(bm.post_angle == akey),
                             accent=(196, 44, 52) if akey in ("beatdown", "run_in") else (48, 128, 96), text_size=10)
            self.hits.add(ar, "edit_post_angle", akey, priority=12, tooltip=f"Post-match hook ({FED.POST_ANGLE_HEAT[akey]:+d} Heat)")
            qx_b += aw + 8

        # Row 4: Clickable Participant Slots
        y4 = y3 + 38
        slots = [("p1", "SIDE 1" if bm.mode != "rumble" else "YOUR RUMBLE ENTRY", bm.p1)]
        if bm.mode != "rumble":
            slots.append(("p2", "SIDE 2 OPPONENT", bm.p2))
        if bm.mode == "tag":
            slots.append(("p1_partner", "SIDE 1 PARTNER", bm.p1_partner or bm.p1))
            slots.append(("p2_partner", "SIDE 2 PARTNER", bm.p2_partner or bm.p2))
        if pick_field not in {s[0] for s in slots}:
            pick_field = slots[0][0]
        sw_s = (box.w - 44 - (len(slots) - 1) * 10) // len(slots)
        assigned: dict[str, str] = {}
        tag_map = {"p1": "S1", "p2": "S2", "p1_partner": "P1", "p2_partner": "P2"}
        for si, (fn, slbl, lid) in enumerate(slots):
            if lid:
                assigned[lid] = tag_map[fn]
            sr = pg.Rect(box.left + 22 + si * (sw_s + 10), y4, sw_s, 68)
            is_act = (fn == pick_field)
            hov_s = sr.collidepoint(mouse_pos)
            pg.draw.rect(surf, (38, 56, 118, 240) if is_act else ((26, 40, 86, 224) if hov_s else (16, 24, 52, 210)), sr, border_radius=8)
            pg.draw.rect(surf, UI.GOLD if is_act else (UI.WHITE if hov_s else (68, 86, 136)), sr, 2 if is_act else 1, border_radius=8)
            pic = pg.Rect(sr.left + 6, sr.top + 6, 44, 56)
            sh = self._card_scaled(lid, pic.size)
            if sh is not None:
                surf.blit(sh, pic)
            UI.text(surf, pic.right + 10, sr.top + 10, slbl, 10, UI.GOLD if is_act else UI.MUTED, "ExtraBold", shadow=False)
            UI.text(surf, pic.right + 10, sr.bottom - 12, self._name(lid)[0], 16, UI.WHITE, "ExtraBold", anchor="bottomleft", shadow=False)
            if is_act:
                UI.tag(surf, sr.right - 8, sr.top + 16, "PICKING", (196, 140, 22), 9, anchor="midright")
            self.hits.add(sr, "edit_focus_field", fn, priority=12, tooltip=f"Click to pick {slbl} from portraits below")

        # Row 5: Visual 24-Legend Portrait Grid
        grid_top = y4 + 78
        UI.text(surf, box.left + 22, grid_top,
                f"CLICK ANY LEGEND PORTRAIT BELOW TO ASSIGN -> {dict((s[0], s[1]) for s in slots).get(pick_field, 'SIDE 1')}",
                12, UI.GOLD, "ExtraBold", shadow=False)
        grid_box = pg.Rect(box.left + 22, grid_top + 20, box.w - 44, box.bottom - (grid_top + 32))
        self._draw_fed_portrait_picker(surf, pg, UI, grid_box, assigned, "edit_pick_legend", mouse_pos, priority=12)

        UI.hint_bar(surf, [
            ("CLICK PORTRAIT", "Assign Wrestler Instantly"), ("CLICK PILLS", "Mode / Title / Pre & Post Hooks"),
            ("ARROWS", "Keyboard Edit"), ("ENTER / ESC", "Save Match"),
        ])
        hz = self.hits.hit(mouse_pos[0], mouse_pos[1])
        if hz and hz.tooltip:
            draw_tooltip(surf, pg, UI, mouse_pos[0], mouse_pos[1], hz.tooltip)

    def draw_fed_rivalry_new(
        self,
        surf,
        t,
        fed_state,
        draft: dict,
        mouse_pos: tuple[int, int] = (-1, -1),
    ):
        import federation3d as FED
        from ui_mouse import draw_pill_button, draw_tooltip
        pg, UI = self.pg, self.UI
        self.draw_fed_hub(surf, t, fed_state, 0, tab=1, mouse_pos=(-1, -1))
        self.hits.clear()
        self.mouse_pos = mouse_pos
        UI.veil(surf, 178)
        box = pg.Rect(50, 48, 1180, 610)
        UI.panel(surf, box, alpha=248, radius=14, edge=UI.RED, top_rule=UI.RED)
        UI.text(surf, box.left + 22, box.top + 16, "CREATE NEW RIVALRY  •  VISUAL BOOKER", 21, UI.GOLD, "ExtraBold")

        create_r = pg.Rect(box.right - 178, box.top + 14, 158, 30)
        cancel_r = pg.Rect(create_r.left - 104, box.top + 14, 94, 30)
        draw_pill_button(surf, pg, UI, create_r, "CREATE RIVALRY", hovered=create_r.collidepoint(mouse_pos), accent=(46, 142, 76), text_size=12)
        draw_pill_button(surf, pg, UI, cancel_r, "CANCEL", hovered=cancel_r.collidepoint(mouse_pos), accent=(120, 48, 56), text_size=11)
        self.hits.add(create_r, "riv_confirm", None, priority=12, tooltip="Start this rivalry immediately")
        self.hits.add(cancel_r, "riv_cancel", None, priority=12, tooltip="Cancel & return to Rivalries")

        # Row 1: Kind, Title Stakes, Initial Heat, Target PPV
        y1 = box.top + 60
        UI.text(surf, box.left + 22, y1 + 14, "FEUD TYPE", 11, UI.MUTED, "ExtraBold", anchor="midleft", shadow=False)
        for ki, (kval, klbl) in enumerate((("singles", "SINGLES FEUD"), ("tag", "TAG TEAM FEUD"))):
            kr = pg.Rect(box.left + 106 + ki * 124, y1, 118, 28)
            draw_pill_button(surf, pg, UI, kr, klbl, hovered=kr.collidepoint(mouse_pos), active=(draft["kind"] == kval),
                             accent=(184, 132, 20), text_size=10)
            self.hits.add(kr, "riv_kind", kval, priority=12)

        UI.text(surf, box.left + 372, y1 + 14, "STAKES", 11, UI.MUTED, "ExtraBold", anchor="midleft", shadow=False)
        if draft["kind"] == "tag":
            riv_t_opts = ((None, "NON-TITLE", 96), ("tag", "TAG TITLES", 118))
        else:
            riv_t_opts = ((None, "NON-TITLE", 86), ("world", "WORLD", 78), ("ic", "IC", 72))
        rx_st = box.left + 432
        for tval, tlbl, tw in riv_t_opts:
            tr = pg.Rect(rx_st, y1, tw, 28)
            draw_pill_button(surf, pg, UI, tr, tlbl, hovered=tr.collidepoint(mouse_pos),
                             active=(draft["title_id"] == tval), accent=(184, 132, 20), text_size=10)
            self.hits.add(tr, "riv_title", tval, priority=12)
            rx_st += tw + 6

        UI.text(surf, box.left + 706, y1 + 14, "START HEAT", 11, UI.MUTED, "ExtraBold", anchor="midleft", shadow=False)
        for hi, (hval, hlbl, hcol) in enumerate(((30, "BREWING 30", (44, 118, 198)), (55, "HEATED 55", (204, 114, 24)), (80, "BLOOD 80", (196, 36, 46)))):
            hr = pg.Rect(box.left + 796 + hi * 96, y1, 90, 28)
            draw_pill_button(surf, pg, UI, hr, hlbl, hovered=hr.collidepoint(mouse_pos), active=(draft["heat"] == hval),
                             accent=hcol, text_size=10)
            self.hits.add(hr, "riv_heat", hval, priority=12)

        # Row 2: Target Blowoff PPV selector
        y2 = y1 + 36
        UI.text(surf, box.left + 22, y2 + 14, "TARGET BLOWOFF PPV", 11, UI.MUTED, "ExtraBold", anchor="midleft", shadow=False)
        pm = int(draft["target_ppv_month"])
        ppv_nm = FED.PPV_CALENDAR[(pm - 1) % 12]["name"]
        pl = pg.Rect(box.left + 178, y2, 32, 26)
        pr = pg.Rect(box.left + 434, y2, 32, 26)
        draw_pill_button(surf, pg, UI, pl, "<", hovered=pl.collidepoint(mouse_pos), accent=(52, 74, 128), text_size=12)
        draw_pill_button(surf, pg, UI, pr, ">", hovered=pr.collidepoint(mouse_pos), accent=(52, 74, 128), text_size=12)
        self.hits.add(pl, "riv_ppv_step", -1, priority=12)
        self.hits.add(pr, "riv_ppv_step", 1, priority=12)
        UI.text(surf, (pl.right + pr.left) // 2, y2 + 13, f"M{pm:02d}  •  {ppv_nm}", 14, UI.WHITE, "ExtraBold", anchor="center", shadow=False)

        # Row 3: Participant Slots
        y3 = y2 + 38
        is_tag = (draft["kind"] == "tag")
        slots = [("a1", "SIDE A", draft["a1"]), ("b1", "SIDE B", draft["b1"])]
        if is_tag:
            slots.extend([("a2", "SIDE A PARTNER", draft["a2"]), ("b2", "SIDE B PARTNER", draft["b2"])])
        focus = draft.get("focus", "a1")
        if focus not in {s[0] for s in slots}:
            focus = "a1"
        sw_s = (box.w - 44 - (len(slots) - 1) * 10) // len(slots)
        assigned = {lid: fn.upper() for fn, _, lid in slots if lid}
        for si, (fn, slbl, lid) in enumerate(slots):
            sr = pg.Rect(box.left + 22 + si * (sw_s + 10), y3, sw_s, 68)
            is_act = (fn == focus)
            pg.draw.rect(surf, (38, 56, 118, 240) if is_act else (16, 24, 52, 210), sr, border_radius=8)
            pg.draw.rect(surf, UI.GOLD if is_act else (68, 86, 136), sr, 2 if is_act else 1, border_radius=8)
            pic = pg.Rect(sr.left + 6, sr.top + 6, 44, 56)
            sh = self._card_scaled(lid, pic.size)
            if sh is not None:
                surf.blit(sh, pic)
            UI.text(surf, pic.right + 10, sr.top + 10, slbl, 10, UI.GOLD if is_act else UI.MUTED, "ExtraBold", shadow=False)
            UI.text(surf, pic.right + 10, sr.bottom - 12, self._name(lid)[0], 16, UI.WHITE, "ExtraBold", anchor="bottomleft", shadow=False)
            self.hits.add(sr, "riv_focus", fn, priority=12)

        # Row 4: 24-Legend Portrait Grid
        grid_top = y3 + 78
        UI.text(surf, box.left + 22, grid_top, f"CLICK ANY PORTRAIT TO ASSIGN -> {focus.upper()}", 12, UI.GOLD, "ExtraBold", shadow=False)
        grid_box = pg.Rect(box.left + 22, grid_top + 20, box.w - 44, box.bottom - (grid_top + 32))
        self._draw_fed_portrait_picker(surf, pg, UI, grid_box, assigned, "riv_pick_legend", mouse_pos, priority=12)

        UI.hint_bar(surf, [("CLICK PORTRAIT", "Pick Rivals"), ("ENTER", "Create Rivalry"), ("ESC", "Cancel")])
        hz = self.hits.hit(mouse_pos[0], mouse_pos[1])
        if hz and hz.tooltip:
            draw_tooltip(surf, pg, UI, mouse_pos[0], mouse_pos[1], hz.tooltip)

    def draw_fed_team_new(
        self,
        surf,
        t,
        fed_state,
        draft: dict,
        mouse_pos: tuple[int, int] = (-1, -1),
    ):
        from ui_mouse import draw_pill_button, draw_tooltip
        pg, UI = self.pg, self.UI
        self.draw_fed_hub(surf, t, fed_state, 0, tab=2, mouse_pos=(-1, -1), roster_subtab=1)
        self.hits.clear()
        self.mouse_pos = mouse_pos
        UI.veil(surf, 178)
        box = pg.Rect(50, 48, 1180, 610)
        UI.panel(surf, box, alpha=248, radius=14, edge=UI.GOLD, top_rule=UI.GOLD)
        UI.text(surf, box.left + 22, box.top + 16, "CREATE CUSTOM TAG TEAM  •  LIVE 3D DUO ENTRANCE READY", 20, UI.GOLD, "ExtraBold")

        create_r = pg.Rect(box.right - 168, box.top + 14, 148, 30)
        cancel_r = pg.Rect(create_r.left - 104, box.top + 14, 94, 30)
        draw_pill_button(surf, pg, UI, create_r, "CREATE TEAM", hovered=create_r.collidepoint(mouse_pos), accent=(46, 142, 76), text_size=12)
        draw_pill_button(surf, pg, UI, cancel_r, "CANCEL", hovered=cancel_r.collidepoint(mouse_pos), accent=(120, 48, 56), text_size=11)
        self.hits.add(create_r, "team_confirm", None, priority=12, tooltip="Save custom Tag Team")
        self.hits.add(cancel_r, "team_cancel", None, priority=12, tooltip="Cancel & return to Tag Teams")

        # Row 1: Team Name keyboard input box + Preset cycler + Alignment toggle
        y1 = box.top + 62
        UI.text(surf, box.left + 22, y1 + 16, "TEAM NAME (TYPE):", 11, UI.MUTED, "ExtraBold", anchor="midleft", shadow=False)
        inp_r = pg.Rect(box.left + 158, y1, 412, 34)
        pg.draw.rect(surf, (20, 32, 72, 240), inp_r, border_radius=7)
        pg.draw.rect(surf, UI.GOLD, inp_r, 2, border_radius=7)
        cur_name = str(draft.get("name", ""))
        blink = "_" if int(t * 2.4) % 2 == 0 else ""
        disp = (cur_name.upper() + blink) if cur_name else ("TYPE CUSTOM TEAM NAME..." + blink)
        UI.text(surf, inp_r.left + 12, inp_r.centery, disp, 15, UI.WHITE if cur_name else UI.MUTED, "ExtraBold", anchor="midleft", shadow=False)
        self.hits.add(inp_r, "team_clear_name", None, priority=12, tooltip="Type on keyboard (or click to clear name)")

        rand_r = pg.Rect(inp_r.right + 10, y1 + 2, 134, 30)
        draw_pill_button(surf, pg, UI, rand_r, "PRESET NAME", hovered=rand_r.collidepoint(mouse_pos), accent=(52, 74, 128), text_size=11)
        self.hits.add(rand_r, "team_preset_name", None, priority=12, tooltip="Cycle iconic custom team name presets")

        UI.text(surf, rand_r.right + 28, y1 + 16, "ALIGNMENT", 11, UI.MUTED, "ExtraBold", anchor="midleft", shadow=False)
        ax = rand_r.right + 114
        for al_val, al_col in (("FACE", (34, 134, 198)), ("HEEL", (186, 42, 52))):
            ar = pg.Rect(ax, y1 + 2, 92, 30)
            draw_pill_button(surf, pg, UI, ar, al_val, hovered=ar.collidepoint(mouse_pos),
                             active=(draft.get("alignment", "FACE") == al_val), accent=al_col, text_size=11)
            self.hits.add(ar, "team_align", al_val, priority=12)
            ax += 100

        # Row 2: Member 1 & Member 2 Clickable Slots
        y2 = y1 + 48
        slots = [("m1", "PARTNER 1", draft["m1"]), ("m2", "PARTNER 2", draft["m2"])]
        focus = draft.get("focus", "m1")
        if focus not in ("m1", "m2"):
            focus = "m1"
        sw_s = (box.w - 44 - 16) // 2
        assigned = {draft["m1"]: "P1", draft["m2"]: "P2"}
        for si, (fn, slbl, lid) in enumerate(slots):
            sr = pg.Rect(box.left + 22 + si * (sw_s + 16), y2, sw_s, 74)
            is_act = (fn == focus)
            pg.draw.rect(surf, (38, 56, 118, 240) if is_act else (16, 24, 52, 210), sr, border_radius=8)
            pg.draw.rect(surf, UI.GOLD if is_act else (68, 86, 136), sr, 2 if is_act else 1, border_radius=8)
            pic = pg.Rect(sr.left + 8, sr.top + 7, 46, 60)
            sh = self._card_scaled(lid, pic.size)
            if sh is not None:
                surf.blit(sh, pic)
            UI.text(surf, pic.right + 12, sr.top + 12, slbl, 10, UI.GOLD if is_act else UI.MUTED, "ExtraBold", shadow=False)
            UI.text(surf, pic.right + 12, sr.bottom - 14, self._name(lid)[0], 18, UI.WHITE, "ExtraBold", anchor="bottomleft", shadow=False)
            if is_act:
                UI.tag(surf, sr.right - 10, sr.top + 18, "PICKING", (196, 140, 22), 10, anchor="midright")
            self.hits.add(sr, "team_focus", fn, priority=12)

        # Row 3: 24-Legend Portrait Grid
        grid_top = y2 + 86
        UI.text(surf, box.left + 22, grid_top, f"CLICK ANY PORTRAIT TO ASSIGN -> {'PARTNER 1' if focus == 'm1' else 'PARTNER 2'}",
                12, UI.GOLD, "ExtraBold", shadow=False)
        grid_box = pg.Rect(box.left + 22, grid_top + 20, box.w - 44, box.bottom - (grid_top + 32))
        self._draw_fed_portrait_picker(surf, pg, UI, grid_box, assigned, "team_pick_legend", mouse_pos, priority=12)

        UI.hint_bar(surf, [("TYPE NAME", "Custom Duo Chyron"), ("CLICK PORTRAITS", "Pick 2 Partners"), ("ENTER", "Create Team"), ("ESC", "Cancel")])
        hz = self.hits.hit(mouse_pos[0], mouse_pos[1])
        if hz and hz.tooltip:
            draw_tooltip(surf, pg, UI, mouse_pos[0], mouse_pos[1], hz.tooltip)

    def draw_fed_claude(
        self,
        surf,
        t,
        fed_state,
        session,
        prompt_text: str,
        mouse_pos: tuple[int, int] = (-1, -1),
    ):
        import time as _time
        import claude_booker as CB
        from ui_mouse import draw_pill_button, draw_tooltip
        pg, UI = self.pg, self.UI
        self.draw_fed_hub(surf, t, fed_state, 0, tab=0, mouse_pos=(-1, -1))
        self.hits.clear()
        self.mouse_pos = mouse_pos
        UI.veil(surf, 184)

        box = pg.Rect(64, 46, 1152, 618)
        accent_p = (156, 82, 232)
        UI.panel(surf, box, alpha=248, radius=14, edge=accent_p, top_rule=accent_p)
        UI.text(surf, box.left + 22, box.top + 16, "CLAUDE CLI  •  AI HEAD BOOKER", 22, UI.GOLD, "ExtraBold")

        # Connection Status Pill
        is_avail = bool(getattr(session, "available", False))
        cli_lbl = "CLAUDE CLI READY" if is_avail else "CLAUDE CLI NOT FOUND"
        UI.tag(surf, box.left + 356, box.top + 28, cli_lbl, (42, 138, 76) if is_avail else (186, 44, 52), 10)

        close_r = pg.Rect(box.right - 122, box.top + 14, 102, 30)
        card_r = pg.Rect(close_r.left - 142, box.top + 14, 132, 30)
        draw_pill_button(surf, pg, UI, close_r, "CLOSE", hovered=close_r.collidepoint(mouse_pos), accent=(96, 52, 68), text_size=11)
        draw_pill_button(surf, pg, UI, card_r, "VIEW CARD", hovered=card_r.collidepoint(mouse_pos), accent=(48, 86, 168), text_size=11)
        self.hits.add(close_r, "claude_close", None, priority=12, tooltip="Close AI Head Booker (ESC)")
        self.hits.add(card_r, "claude_view_card", None, priority=12, tooltip="Jump straight to Tonight's Card")

        # Prompt Input Area (word-wrapped up to 3 lines)
        py = box.top + 58
        UI.text(surf, box.left + 22, py,
                f"TELL CLAUDE HOW TO BOOK {fed_state.show_name()}  (TYPE, CTRL+V PASTE, OR CLICK A PRESET BELOW):",
                11, UI.INK, "ExtraBold", shadow=False)
        inp_r = pg.Rect(box.left + 22, py + 20, box.w - 44, 88)
        busy = (getattr(session, "status", "idle") == "running")
        pg.draw.rect(surf, (20, 26, 58, 240), inp_r, border_radius=8)
        pg.draw.rect(surf, UI.GOLD if not busy else accent_p, inp_r, 2, border_radius=8)

        # Wrap prompt text neatly across up to 3 lines
        raw_p = str(prompt_text or "")
        blink = "_" if (not busy and int(t * 2.4) % 2 == 0) else ""
        disp_str = (raw_p + blink) if raw_p else ("Example: Book Hogan vs Rick Rude in a Steel Cage for the World Title with a post-match beatdown!" + blink)
        col_p = UI.WHITE if raw_p else UI.MUTED
        words = disp_str.split(" ")
        lines: list[str] = []
        cur_line = ""
        max_w = inp_r.w - 28
        for w in words:
            cand = (cur_line + " " + w).strip() if cur_line else w
            if UI.text_w(cand, 14, "SemiBold") <= max_w:
                cur_line = cand
            else:
                if cur_line:
                    lines.append(cur_line)
                cur_line = w
        if cur_line:
            lines.append(cur_line)
        for li, ln in enumerate(lines[-3:]):
            UI.text(surf, inp_r.left + 14, inp_r.top + 12 + li * 24, ln, 14, col_p, "SemiBold", shadow=False)

        # Prompt Action Bar (Send / Paste / Clear)
        act_y = inp_r.bottom + 10
        send_r = pg.Rect(box.left + 22, act_y, 248, 34)
        paste_r = pg.Rect(send_r.right + 10, act_y, 126, 34)
        clr_r = pg.Rect(paste_r.right + 10, act_y, 104, 34)
        can_send = bool(raw_p.strip()) and not busy and is_avail
        if busy:
            el = max(0.0, _time.perf_counter() - float(getattr(session, "started_at", 0.0)))
            send_lbl = f"CLAUDE BOOKING... ({el:.1f}s)"
        else:
            send_lbl = "SEND TO CLAUDE  (ENTER)"
        draw_pill_button(surf, pg, UI, send_r, send_lbl, hovered=send_r.collidepoint(mouse_pos) and can_send,
                         accent=(134, 58, 198) if not busy else (184, 132, 20), disabled=not can_send, text_size=12, radius=7)
        draw_pill_button(surf, pg, UI, paste_r, "PASTE CLIPBOARD", hovered=paste_r.collidepoint(mouse_pos) and not busy,
                         accent=(48, 86, 168), disabled=busy, text_size=11, radius=7)
        draw_pill_button(surf, pg, UI, clr_r, "CLEAR", hovered=clr_r.collidepoint(mouse_pos) and bool(raw_p) and not busy,
                         accent=(116, 46, 54), disabled=(not raw_p or busy), text_size=11, radius=7)
        if can_send:
            self.hits.add(send_r, "claude_send", None, priority=12, tooltip="Send prompt to Claude CLI & apply booking plan")
        if not busy:
            self.hits.add(paste_r, "claude_paste", None, priority=12, tooltip="Paste prompt text from Windows clipboard (Ctrl+V)")
            if raw_p:
                self.hits.add(clr_r, "claude_clear", None, priority=12, tooltip="Clear prompt box")
        UI.text(surf, clr_r.right + 16, act_y + 17, f"{len(raw_p)} / 280 CHARS", 11, UI.MUTED, "SemiBold", anchor="midleft", shadow=False)

        # 6 1-Click Prompt Presets (2 rows x 3 cols)
        pre_y = act_y + 46
        UI.text(surf, box.left + 22, pre_y, "1-CLICK BOOKING PROMPT PRESETS (CLICK TO LOAD):", 10, UI.GOLD, "ExtraBold", shadow=False)
        pw_c = (box.w - 44 - 20) // 3
        for pi, (plbl, ptxt) in enumerate(CB.PROMPT_PRESETS[:6]):
            pr, pc = pi // 3, pi % 3
            btn = pg.Rect(box.left + 22 + pc * (pw_c + 10), pre_y + 18 + pr * 38, pw_c, 32)
            draw_pill_button(surf, pg, UI, btn, plbl, hovered=btn.collidepoint(mouse_pos) and not busy,
                             accent=(42, 68, 128), disabled=busy, text_size=11, radius=6)
            if not busy:
                self.hits.add(btn, "claude_preset", ptxt, priority=12, tooltip=ptxt[:84])

        # Bottom Panel: Live Claude Response & Applied Changes Log
        log_top = pre_y + 102
        log_r = pg.Rect(box.left + 22, log_top, box.w - 44, box.bottom - log_top - 16)
        pg.draw.rect(surf, (14, 20, 46, 224), log_r, border_radius=10)
        pg.draw.rect(surf, accent_p if busy else (64, 82, 134), log_r, 2 if busy else 1, border_radius=10)
        UI.text(surf, log_r.left + 14, log_r.top + 10, "HEAD BOOKER RESPONSE & APPLIED CHANGES", 11, UI.GOLD, "ExtraBold", shadow=False)

        st_str = getattr(session, "status", "idle")
        if st_str == "running":
            el = max(0.0, _time.perf_counter() - float(getattr(session, "started_at", 0.0)))
            pbar = pg.Rect(log_r.left + 24, log_r.centery - 6, log_r.w - 48, 14)
            frac = 0.15 + 0.75 * (0.5 + 0.5 * math.sin(t * 3.0))
            UI.pill_bar(surf, pbar, frac, accent_p, glow=True)
            UI.text(surf, log_r.centerx, log_r.centery - 28,
                    f"CLAUDE CLI IS BOOKING YOUR FEDERATION... ({el:.1f}s)", 16, UI.WHITE, "ExtraBold", anchor="center")
            UI.text(surf, log_r.centerx, log_r.centery + 24,
                    "Applying matches, rivalries, turns & pre-bookings automatically — 3D arena stays live!",
                    12, UI.INK, "SemiBold", anchor="center", shadow=False)
        elif st_str == "error" and getattr(session, "error_msg", ""):
            UI.text(surf, log_r.left + 16, log_r.top + 38, "CLAUDE CLI ERROR:", 13, UI.RED, "ExtraBold", shadow=False)
            UI.text(surf, log_r.left + 16, log_r.top + 60, str(session.error_msg)[:112], 12, UI.WHITE, "SemiBold", shadow=False)
        elif getattr(session, "last_note", ""):
            note_words = f"CLAUDE: {session.last_note}".split(" ")
            n_lines: list[str] = []
            cur_n = ""
            n_max_w = log_r.w - 32
            for nw in note_words:
                cand_n = (cur_n + " " + nw).strip() if cur_n else nw
                if UI.text_w(cand_n, 13, "Bold") <= n_max_w:
                    cur_n = cand_n
                else:
                    if cur_n:
                        n_lines.append(cur_n)
                    cur_n = nw
            if cur_n:
                n_lines.append(cur_n)
            for ni, nln in enumerate(n_lines[:2]):
                UI.text(surf, log_r.left + 16, log_r.top + 30 + ni * 19, nln, 13, UI.WHITE, "Bold", shadow=False)
            ch_y0 = log_r.top + 34 + min(2, len(n_lines)) * 20
            chgs = list(getattr(session, "last_changes", []) or [])
            if chgs:
                for ci, ch in enumerate(chgs[:6]):
                    UI.text(surf, log_r.left + 22, ch_y0 + ci * 22, f"+  {str(ch)[:104]}", 12, (112, 234, 156), "SemiBold", shadow=False)
            else:
                UI.text(surf, log_r.left + 22, ch_y0, "No card slots changed (all targeted slots may already be played).", 12, UI.MUTED, "SemiBold", shadow=False)
        else:
            UI.text(surf, log_r.left + 16, log_r.top + 42,
                    "Claude sees your live 24-legend roster, W-L records, 3 championships, active rivalries, tag teams, and tonight's card.",
                    13, UI.INK, "SemiBold", shadow=False)
            UI.text(surf, log_r.left + 16, log_r.top + 70,
                    "Try asking:  'Book Hogan vs Rick Rude in a Steel Cage Main Event with a beatdown, turn Undertaker heel, and start a Tag Title feud!'",
                    12, UI.GOLD, "Bold", shadow=False)
            UI.text(surf, log_r.left + 16, log_r.top + 100,
                    "Changes apply immediately to your active Save Slot and never overwrite already-played matches.",
                    12, UI.MUTED, "SemiBold", shadow=False)

        UI.hint_bar(surf, [("TYPE / CTRL+V", "Write Prompt"), ("ENTER", "Send to Claude CLI"), ("CLICK PRESET", "Quick Prompt"), ("ESC", "Close")])
        hz = self.hits.hit(mouse_pos[0], mouse_pos[1])
        if hz and hz.tooltip:
            draw_tooltip(surf, pg, UI, mouse_pos[0], mouse_pos[1], hz.tooltip)

    def draw_pause(self, surf, cursor: int, difficulty: str, zoom: str, free_play: bool = True,
                   show_movelist: bool = False, p1_id: str = "hogan", p1_name: str = "", mouse_pos=(-1, -1)):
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
        rows += [("GAME FEEL", FP.saved() + "  (NEXT MATCH)"), ("CAMERA", str(zoom))]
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
    rgb = attire.attire_of(lid)
    if rgb is not None:
        return [_MENU_CACHE_VER, int(size[0]), int(size[1]), base, list(rgb),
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


def _entrance_theme_hook(sim):
    """WRC9.3: the entrance director calls this as each man starts his walk: cue his theme."""
    def hook(legend_id: str) -> None:
        import audio3d as _A3
        w = next((w for w in getattr(sim, "wrestlers", ()) if str(getattr(w, "roster_id", "")) == str(legend_id)), None)
        _A3.set_entrance_theme(legend_id, str(getattr(w, "ai_style", "") if w is not None else ""))
    import audio3d as _A3
    _A3.set_entrance_theme(None)
    return hook


def _setup():
    """Prototype rules, live models for every legend; returns the roster entries on offer."""
    import prototype
    import roster
    from render3d import sim_bridge as SB
    prototype.install()
    if os.environ.get("FPSPW_PURE_2D") == "1":
        fdir = ROOT / "build" / "arcade2d" / "fighters"
        ids = [lid for lid in roster.ROSTER_BY_ID if (fdir / f"{lid}_meta.json").exists()]
        if len(ids) < 2:
            raise SystemExit(
                f"Pure 2D Arcade mode needs at least two baked fighter atlases in {fdir} "
                "(tools/bake_arcade2d_fighters.py)."
            )
    else:
        import roster_store
        roster_store.register_all()          # WRC13: created wrestlers and roster edits
        ids = roster.game_ids()
        if len(ids) < 2:
            raise SystemExit("Exhibition 3D needs at least two legends with a live model in build/live "
                             "(tools/blender3d/export_live_rig.py).")
    SB.LIVE_LEGENDS = set(ids)
    prototype.allow_legends(ids)
    return [roster.ROSTER_BY_ID[i] for i in ids]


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


class _HeldKeys:
    """pygame.key.get_pressed() plus the keys a test bot holds."""

    def __init__(self, real, held):
        self.real, self.held = real, held

    def __getitem__(self, k):
        return bool(self.real[k]) or k in self.held


def run(max_frames: int = 0, script=None, start_in_ladder: bool = False,
        smoke_check: bool = False, smoke_frame: str | None = None, bot=None) -> None:
    """bot (WRC3, tools/playbot.py): called once a frame as bot(frame, state, sim, run_locals); returns
    a list of pygame key codes to press, ("click", x, y) in window pixels, ("shot", path) to save
    this frame, or "quit". WRC11: ("pad", obj) plugs in a virtual controller; ("joy", button) and
    ("hat", x, y) press its buttons / D-pad."""
    """The Exhibition, Title Ladder & Federation app (supports both 3D/Hybrid and Pure 2D HD Arcade)."""
    import pygame
    import play3d
    import title_ladder3d as TL
    from render3d.camera import CameraDirector
    from render3d import sim_bridge as SB, arena
    from sim_core import read_gamepad_axes_clean
    import sim_style as SSTY
    import sim_grapple as SG

    # The Pure 2D arcade edition (FPSPW_PURE_2D) was archived on 2026-12-07 (see archive/README.md);
    # the 3D version is the official game, so its 2D branches below are now inert.
    pure_2d = False
    install_crash_handler()
    pygame.init()
    icon_p = ROOT / "assets" / "ui3d" / "epw_icon.png"
    if icon_p.exists():
        try:
            pygame.display.set_icon(pygame.image.load(str(icon_p)))
        except Exception:
            pass

    ctx = None
    r = None
    r2d = None
    screen = None
    Camera = None
    if pure_2d:
        screen = pygame.display.set_mode(SIZE, pygame.RESIZABLE)
        pygame.display.set_caption("Empire Sports Pro Wrestling — 2D HD Arcade")
        screen.fill((8, 13, 28))
        pygame.display.flip()
        pygame.event.pump()
    else:
        import moderngl
        from render3d.renderer import Camera as _CamCls, WrestlingRenderer
        Camera = _CamCls
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 3)
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE)
        _win0 = SIZE                              # WRC14.2: FPSPW_WINDOW=1920x1080 opens bigger (tools/live_fps.py)
        if os.environ.get("FPSPW_WINDOW"):
            try:
                _win0 = tuple(int(v) for v in os.environ["FPSPW_WINDOW"].lower().split("x"))[:2]
            except ValueError:
                _win0 = SIZE
        pygame.display.set_mode(_win0, pygame.OPENGL | pygame.DOUBLEBUF | pygame.RESIZABLE)
        pygame.display.set_caption(f"{GAME_TITLE} {__version__}")
        ctx = moderngl.create_context()
        # Immediate dark studio clear so the window is live right away (never white/frozen during cold load)
        ctx.screen.use()
        ctx.screen.clear(0.03, 0.05, 0.11, 1.0)
        pygame.display.flip()
        pygame.event.pump()

    import federation3d as FED
    legends = _setup()
    legend_ids = [e["id"] for e in legends]
    store = TL.TitleLadderStore()
    fed_store = FED.FederationStore()
    # Validate any saved active_run against currently available legends
    if store.active_run is not None:
        if store.active_run.player_id not in legend_ids or any(
            r.get("opp_id") not in legend_ids for r in store.active_run.rungs
        ):
            store.active_run = None

    overlay = pygame.Surface(SIZE, pygame.SRCALPHA)

    if pure_2d:
        from arcade2d.renderer2d import WrestleFest2DRenderer
        r2d = WrestleFest2DRenderer()

        def _splash(frac: float, label: str) -> None:
            from render3d import studio_ui as UI
            pygame.event.pump()
            screen.fill((8, 13, 28))
            overlay.fill((0, 0, 0, 0))
            UI.logo(overlay, (SIZE[0] // 2, 240), 470)
            bar = pygame.Rect(SIZE[0] // 2 - 240, 440, 480, 18)
            UI.pill_bar(overlay, bar, max(0.03, min(1.0, frac)), UI.GOLD, glow=True)
            UI.text(overlay, SIZE[0] // 2, 476, label.upper(), 16, UI.INK, "SemiBold", anchor="midtop")
            screen.blit(overlay, (0, 0))
            pygame.display.flip()

        cards, heroes = _load_pure2d_cards_and_heroes(
            legends, r2d, on_progress=lambda f, msg: _splash(0.08 + 0.88 * f, msg)
        )
    else:
        # Single shared WrestlingRenderer reused for any uncached cards/heroes AND live gameplay!
        import graphics_preset as _GP              # WRC14.3: HIGH / LOW from Settings > GRAPHICS
        r = _GP.make_renderer(ctx, SIZE)           # (LOW on integrated graphics; falls back on a GPU fault)
        if _GP.FALLBACK_NOTE:
            print(_GP.FALLBACK_NOTE)
        if tuple(_win0) != tuple(SIZE):
            r.resize(pygame.display.get_window_size())

        def _splash(frac: float, label: str) -> None:
            from render3d import studio_ui as UI
            pygame.event.pump()
            old_sz, old_out = r.size, r.out_size
            r.size = r.out_size = SIZE
            ctx.screen.use()
            ctx.screen.clear(0.03, 0.05, 0.11, 1.0)
            overlay.fill((0, 0, 0, 0))
            UI.logo(overlay, (SIZE[0] // 2, 240), 470)
            bar = pygame.Rect(SIZE[0] // 2 - 240, 440, 480, 18)
            UI.pill_bar(overlay, bar, max(0.03, min(1.0, frac)), UI.GOLD, glow=True)
            UI.text(overlay, SIZE[0] // 2, 476, label.upper(), 16, UI.INK, "SemiBold", anchor="midtop")
            r.draw_overlay(overlay, target=ctx.screen)
            r.size, r.out_size = old_sz, old_out
            pygame.display.flip()

        cards = render_cards(
            ctx, legends, renderer=r,
            on_progress=lambda f, msg: _splash(0.05 + 0.45 * f, msg),
        )
        heroes = render_heroes(
            ctx, legends, renderer=r,
            on_progress=lambda f, msg: _splash(0.50 + 0.48 * f, msg),
        )
    menu = Menu(legends, cards, heroes)

    def _roster_changed() -> None:
        """WRC13: the roster editor added, removed or restyled wrestlers: refresh the select roster
        and render portraits for anyone new or recoloured (cached like the rest)."""
        import roster as _RO
        from render3d import sim_bridge as _SB
        ids = _RO.game_ids()
        _SB.LIVE_LEGENDS.update(ids)
        legends[:] = [_RO.ROSTER_BY_ID[i] for i in ids if i in _RO.ROSTER_BY_ID]
        if os.environ.get("FPSPW_PURE_2D") != "1":
            cards.update(render_cards(ctx, legends, renderer=r))
            heroes.update(render_heroes(ctx, legends, renderer=r))   # both put the renderer's size back
        menu._scaled.clear()

    pad = None
    bot_held = frozenset()
    if pygame.joystick.get_count() > 0:
        pad = pygame.joystick.Joystick(0)
        pad.init()
    clock = pygame.time.Clock()

    state = "main"
    _ready_file = os.environ.get("FPSPW_READY_FILE")      # WRC14.5: cold-start marker
    cursor, p1_pick, step = 0, 0, 0
    tag_cursor, p1_partner_pick, cpu_partner_pick, tag_step = 0, 2, 3, 0
    main_cursor = 0
    type_cursor = 0
    hub_cursor = 0
    ring_cursor = 0
    ring_return_state = "type"
    match_mode = "singles"
    from match_rules import MatchRules as _MatchRules
    ex_custom_rules = _MatchRules()
    in_ladder_match = False
    in_fed_match = False
    in_career_match = False
    import career3d as _C3
    from ui3d import career_hub as _CHUB
    career_store = _C3.CareerStore()
    career_slot_cursor = 0
    career_target_slot = 1
    career_tab = 0
    career_sub_cursor = 0
    career_legend_cursor = 0
    career_legend_diff_idx = 1
    career_caw_row = 0
    career_finishers_36 = _C3.all_36_finisher_choices()
    career_caw_draft = {
        "slot": 1, "name": "TITAN", "archetype": "powerhouse", "alignment": "FACE",
        "base_legend": legend_ids[0] if legend_ids else "hogan",
        "finisher": career_finishers_36[0][0] if career_finishers_36 else "ATOMIC LEG DROP",
        "finisher_type": career_finishers_36[0][1] if career_finishers_36 else "impact",
        "difficulty": "NORMAL",
    }
    career_recap = None
    career_angle = None
    career_angle_next = "career_hub"
    fed_slot_cursor = 0
    fed_edit_cursor = 0
    fed_active_slot = 0
    fed_tab = 0
    fed_roster_sub = 0
    fed_sel_lid = legend_ids[0] if legend_ids else "hogan"
    fed_almanac_month = 1
    fed_settings_focus = ""
    fed_wiz_draft = {
        "wc": "hogan" if "hogan" in legend_ids else (legend_ids[0] if legend_ids else "hogan"),
        "ic": "perfect" if "perfect" in legend_ids else (legend_ids[1] if len(legend_ids) > 1 else "perfect"),
        "ring": "wwf",
        "fed_name": "EMPIRE SPORTS PRO WRESTLING",
        "weekly": "MONDAY NIGHT WRESTLING",
    }
    fed_pick_field = "p1"
    fed_riv_draft = {
        "kind": "singles",
        "title_id": None,
        "heat": 55,
        "target_ppv_month": 3,
        "a1": legend_ids[0] if legend_ids else "hogan",
        "b1": legend_ids[1] if len(legend_ids) > 1 else "macho",
        "a2": legend_ids[2] if len(legend_ids) > 2 else "bret",
        "b2": legend_ids[3] if len(legend_ids) > 3 else "perfect",
        "focus": "a1",
    }
    fed_team_draft = {
        "name": "",
        "alignment": "FACE",
        "m1": legend_ids[0] if legend_ids else "hogan",
        "m2": legend_ids[1] if len(legend_ids) > 1 else "macho",
        "focus": "m1",
        "preset_i": 0,
    }
    _TEAM_NAME_PRESETS = (
        "THE GOLDEN ALLIANCE", "POWER & GLORY", "THE MILLION DOLLAR CREW",
        "THE TITANIC FORCE", "THE NEW FOUNDATION", "THE HEARTBREAK EXPRESS",
        "MIDNIGHT WRECKING CREW", "THE EMPIRE SYNDICATE",
    )
    from claude_booker import ClaudeBookerSession
    claude_session = ClaudeBookerSession()
    fed_claude_prompt = ""
    mouse_pos = (-1, -1)

    def _read_clipboard_text() -> str:
        # Use native Win32 ctypes clipboard (zero tkinter / tcl-tk dependency in frozen EXE!)
        try:
            import ctypes
            CF_UNICODETEXT = 13
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            if not user32.OpenClipboard(0):
                return ""
            try:
                h_data = user32.GetClipboardData(CF_UNICODETEXT)
                if not h_data:
                    return ""
                kernel32.GlobalLock.restype = ctypes.c_void_p
                ptr = kernel32.GlobalLock(h_data)
                if not ptr:
                    return ""
                try:
                    return str(ctypes.wstring_at(ptr) or "")
                finally:
                    kernel32.GlobalUnlock(h_data)
            finally:
                user32.CloseClipboard()
        except Exception:
            return ""
    fed_outcome = None
    fed_toast = ""
    fed_toast_until = 0.0
    ladder_banner = None
    ladder_outcome = None
    from render3d import camera as _CAM
    from render3d.replay3d import InstantReplay3D as _Replay3D
    from multiplayer3d import (
        LocalMultiplayerHub as _MPHub,
        MenuStickRepeater as _StickRep,
        CONTROL_MODE_LABELS as _CTRL_LABELS,
        cycle_control_mode as _cycle_ctrl,
        RUMBLE_SIZES as _RUMBLE_SIZES,
    )
    import audio3d as _A3_init
    _bprefs = _A3_init.load_broadcast_prefs()
    replay3d = _Replay3D(enabled=_bprefs["replay"])
    commentary_enabled = _bprefs["commentary"]
    mp_hub = _MPHub()
    stick_rep = _StickRep()
    ex_control_mode = "1P_CPU"
    ex_rumble_size_idx = 1    # default 20-Man Royal Rumble (cycles 10 / 20 / 30)
    zoom_preset = _CAM.saved_zoom()           # CLOSE by default; F2 cycles and the choice is remembered
    use_hybrid_hd2d = False                   # LIVE 3D full-model wrestlers default (F6 toggles HYBRID HD-2D <-> LIVE 3D)
    import graphics_preset as _GPN              # WRC14.3: say so when the renderer fell back on a GPU fault
    toast_txt = _GPN.FALLBACK_NOTE
    toast_until = 6.0 if toast_txt else 0.0
    paused = False                             # the in-match pause menu (Esc / P / Start)
    import settings3d as _SET3
    import controls3d as _CTL3
    import accessibility as _ACC3
    settings_screen = _SET3.SettingsScreen()   # WRC10.4: title > SETTINGS
    controls_screen = _CTL3.ControlsScreen()   # WRC11.1: SETTINGS > CONTROLS
    from ui3d.roster_editor import RosterEditorScreen
    roster_screen = RosterEditorScreen()          # WRC13.2: main menu > ROSTER
    import rumble as _RMB
    _rumbler = _RMB.Rumbler()                  # WRC11.3
    _ACC3.apply()                              # WRC11.4: colour mode, text size, HUD scale
    pause_cursor = 0
    pause_movelist = False
    sim = sfx = director = entrance = None

    def _crash_match_text() -> str:
        """WRC2.5: what a crash report says about the match in progress."""
        if sim is None:
            return "none"
        m = getattr(sim, "match", None)
        who = ", ".join(f"{getattr(w, 'roster_id', '?')}[{getattr(w, 'control', '?')}] {getattr(w, 'state', '?')} "
                        f"dmg {float(getattr(w, 'damage', 0.0)):.0f}" for w in getattr(sim, "wrestlers", [])[:8])
        return (f"{getattr(sim, 'match_mode', '?')} tick {getattr(getattr(sim, 'clock', None), 'tick', '?')} "
                f"elapsed {float(getattr(sim, 'match_elapsed', 0.0)):.1f}s mode {getattr(m, 'mode', '?')} | {who}")

    try:
        from app_paths import set_crash_context
        set_crash_context("Screen", lambda: state)
        set_crash_context("Match", _crash_match_text)
        if ctx is not None:
            _gpu = f"{ctx.info.get('GL_RENDERER', '?')} | {ctx.info.get('GL_VENDOR', '?')} | GL {ctx.info.get('GL_VERSION', '?')}"
            set_crash_context("GPU", lambda: _gpu)
        else:
            set_crash_context("GPU", lambda: "none (2D path)")
    except Exception:
        pass
    t0 = time.perf_counter()
    acc = 0.0
    frame = 0
    over_t = None
    script = list(script or [])

    if start_in_ladder:
        if store.active_run is not None and not store.active_run.reign_ended:
            state = "ladder_champ" if store.active_run.is_champion else "ladder_hub"
        else:
            state = "ladder_select"

    def _prefetch_upcoming(sim_) -> None:
        """WRC14.2: decode the textures of everyone on screen and the next two waiting (Rumble) in the
        background, so nobody's first frame stalls. Called at match start and every second after."""
        from render3d import live_rig as _LRp, attire as _ATp
        done = sim_.__dict__.setdefault("_tex_prefetched", set())
        have = set(getattr(getattr(r, "_live", None), "models", {}) or {})
        ws = list(getattr(sim_, "wrestlers", ()))
        on = [w for w in ws if getattr(w, "role", "active") in ("active", "apron", "entering")]
        waiting = [w for w in ws if getattr(w, "role", "active") not in ("active", "apron", "entering", "eliminated")]
        nxt = [str(wid) for _n, wid in list(getattr(getattr(sim_, "rumble", None), "queue", None) or [])[:2]]
        ids = [str(getattr(w, "roster_id", "")) for w in on + waiting[:2]] + nxt + ["referee"]
        todo = [i for i in dict.fromkeys(ids) if i not in done and (i, _ATp.attire_of(i)) not in have]
        if todo:
            done.update(todo)
            _LRp.prefetch_textures(todo)

    def new_match(p1, p2, mode=None, ai_difficulty="NORMAL", is_ladder=False, is_fed=False, is_career=False, banner=None, ring_id=None,
                  with_entrance: bool = True, p1_partner=None, p2_partner=None, cpu_only: bool = False,
                  champ_override: str | None = None, custom_teams: dict | None = None,
                  rivalry_banner: tuple[str, int] | None = None, title_ribbon: str | None = None,
                  custom_rules=None):
        nonlocal sim, sfx, director, entrance, acc, over_t, in_ladder_match, in_fed_match, in_career_match, ladder_banner, ladder_outcome, fed_outcome, career_recap
        nonlocal paused
        paused = False
        if not is_ladder and not is_fed and not is_career:
            import difficulty3d as _D3           # exhibition: the saved difficulty (F5 / pause menu)
            ai_difficulty = _D3.saved()
        from render3d.entrance3d import EntranceDirector
        from render3d.ring_themes import RING_THEMES
        use_mode = mode if mode is not None else match_mode
        use_ring = ring_id if ring_id is not None else RING_THEMES[ring_cursor % len(RING_THEMES)]["id"]
        if pure_2d:
            r2d.set_theme(use_ring)
        else:
            r.set_ring_theme(use_ring)
        use_rules = custom_rules if custom_rules is not None else (
            None if (is_ladder or is_fed or is_career or ex_custom_rules.is_default()) else ex_custom_rules
        )
        use_p2_human = (not is_ladder and not is_fed and not is_career and ex_control_mode in ("1P_2P", "2P_COOP_TAG") and not cpu_only)
        use_cpu_only = bool(cpu_only or (not is_ladder and not is_fed and not is_career and ex_control_mode == "CPU_CPU"))
        use_tag_ctrl = "2P_COOP" if (use_p2_human and ex_control_mode == "2P_COOP_TAG") else "1P_CPU"
        use_rsize = _RUMBLE_SIZES[ex_rumble_size_idx % len(_RUMBLE_SIZES)]
        sim, sfx = play3d.make_match(p1, p2, random.randrange(1 << 30), headless=False,
                                     mode=use_mode, ai_difficulty=ai_difficulty,
                                     p1_partner=p1_partner, p2_partner=p2_partner,
                                     rumble_size=use_rsize, rumble_max_active=5,
                                     rumble_interval="30s OFFICIAL", cpu_only=use_cpu_only,
                                     custom_rules=use_rules,
                                     p2_is_human=use_p2_human, tag_control_mode=use_tag_ctrl)
        import audio3d as _A3
        _A3.apply(sfx)                        # S1: the player's saved volume / mute
        import crowd3d as _C3
        sim._crowd3d = _C3.CrowdMood(sfx)     # S3 / S4: a crowd that reacts
        if not pure_2d and r is not None:     # WRC14.2: decode their textures now, not on their first frame
            _prefetch_upcoming(sim)
        if pure_2d:
            r2d.preload_match(sim)
        for w in sim.wrestlers:
            if use_cpu_only:
                w.control = "CPU"
            elif w.control not in ("P1", "P2"):
                w.control = "CPU"
            elif w.control == "P2" and not use_p2_human:
                w.control = "CPU"
        director = CameraDirector(aspect=SIZE[0] / SIZE[1], zoom_preset=zoom_preset)
        director.snap(SB.focus_points(sim))
        champ_id = champ_override or (
            store.active_run.player_id
            if (is_ladder and store.active_run is not None and store.active_run.is_champion)
            else None
        )
        entrance = (
            EntranceDirector(
                sim,
                is_title_match=bool(banner and banner[2]),
                champ_id=champ_id,
                zoom_preset=zoom_preset,
                custom_teams=custom_teams,
                rivalry_banner=rivalry_banner,
                title_ribbon=title_ribbon,
                theme_hook=_entrance_theme_hook(sim),      # WRC9.3: his own music as he walks out
            )
            if with_entrance else None
        )
        acc, over_t = 0.0, None
        replay3d.clear()
        in_ladder_match = bool(is_ladder)
        in_fed_match = bool(is_fed)
        in_career_match = bool(is_career)
        ladder_banner = banner
        ladder_outcome = None
        fed_outcome = None
        career_recap = None
        import prototype as _PR
        if with_entrance:
            _PR.LIVE_CROWD_AUDIO = False
        else:
            _PR.LIVE_CROWD_AUDIO = True
            _PR.set_live_crowd_bed(sfx, True)

    def start_fed_match(slot_idx: int, play_side: int | None = 0, with_entrance: bool = True):
        nonlocal state, fed_active_slot
        fst = fed_store.ensure_active()
        bm = fst.card[slot_idx]
        if bm.played:
            return
        fed_active_slot = slot_idx
        cpu_only = (play_side is None)
        if bm.mode == "rumble":
            p1_id, p2_id = bm.p1, bm.p2
            p1p, p2p = None, None
        elif play_side == 1:
            # Compete as Side 2 (swap into P1 slot while preserving Federation mapping on result!)
            p1_id, p2_id = bm.p2, bm.p1
            p1p, p2p = bm.p2_partner, bm.p1_partner
        else:
            p1_id, p2_id = bm.p1, bm.p2
            p1p, p2p = bm.p1_partner, bm.p2_partner
        champ_ov = fst.title_holder(bm.title_id) if bm.title_id else None
        title_rib = (
            "WORLD HEAVYWEIGHT CHAMPION" if bm.title_id == "world"
            else ("INTERCONTINENTAL CHAMPION" if bm.title_id == "ic"
                  else ("WORLD TAG TEAM CHAMPIONS" if bm.title_id == "tag" else None))
        )
        riv = fst.find_rivalry_for_match(bm)
        riv_ban = (riv.intensity_label(), int(riv.heat)) if riv is not None else None
        top_txt = fst.show_name()
        if bm.title_id in FED.TITLE_DEFS and riv is not None:
            sub_txt = f"{FED.TITLE_DEFS[bm.title_id]['short']}  •  {riv.intensity_label()} ({riv.heat})"
        elif bm.title_id in FED.TITLE_DEFS:
            sub_txt = FED.TITLE_DEFS[bm.title_id]["short"]
        elif riv is not None:
            sub_txt = f"{bm.label}  •  {riv.intensity_label()} (HEAT {riv.heat})"
        else:
            sub_txt = bm.label
        use_ent = bool(with_entrance and fst.entrances_enabled)
        new_match(
            p1_id, p2_id, mode=bm.mode, ai_difficulty=fst.ai_difficulty,
            is_ladder=False, is_fed=True,
            banner=(top_txt, sub_txt, bool(bm.title_id or bm.mode == "rumble" or (riv is not None and riv.heat >= 70))),
            ring_id=fst.ring_theme, with_entrance=use_ent,
            p1_partner=p1p, p2_partner=p2p, cpu_only=cpu_only, champ_override=champ_ov,
            custom_teams=fst.custom_teams_map(),
            rivalry_banner=riv_ban, title_ribbon=title_rib,
        )
        # Phase 5: Feed Rivalry Heat, Hot-Streak Momentum, Pre-Match Angles & Commentary into the live 3D arena!
        if sim is not None:
            comm = getattr(sim, "commentary", None)
            if riv is not None and getattr(sim.match, "atmosphere", None) is not None:
                sim.match.atmosphere.add_heat(min(55.0, float(riv.heat) * 0.55))
            # Hot-streak momentum carry-over (2+ consecutive wins enters hotter!)
            hot_w = None
            for w in sim.wrestlers[:4]:
                st_n = fst.win_streak(str(getattr(w, "roster_id", "")))
                if st_n >= 2:
                    w.add_momentum(min(24.0, float(st_n) * 6.0))
                    if hot_w is None:
                        hot_w = w
            if comm is not None:
                a_nm = str(sim.wrestlers[0].name) if sim.wrestlers else ""
                b_nm = str(sim.wrestlers[1].name) if len(sim.wrestlers) > 1 else ""
                if riv is not None and riv.heat >= 60:
                    comm.trigger("fed_blood_feud", a=a_nm, b=b_nm, arena=fst.show_name(), priority=92)
                elif bm.title_id in FED.TITLE_DEFS:
                    comm.trigger("fed_title_defense", a=a_nm, b=b_nm, move=FED.TITLE_DEFS[bm.title_id]["name"], arena=fst.show_name(), priority=90)
                elif hot_w is not None:
                    comm.trigger("fed_hot_streak", a=str(hot_w.name), arena=fst.show_name(), priority=85)
            if bm.pre_angle == "ambush":
                if sim.wrestlers:
                    sim.wrestlers[0].add_momentum(18.0)
                sim.match.flash_banner("PRE-BELL AMBUSH!!", 2.0)
            elif bm.pre_angle == "callout":
                sim.match.flash_banner("HEATED MIC CALLOUT!!", 1.8)
            elif bm.pre_angle == "staredown" and riv is not None:
                sim.match.flash_banner(f"{riv.intensity_label()} STAREDOWN!", 1.8)
        state = "entrance" if (use_ent and entrance is not None and not entrance.done) else "match"

    def start_ladder_bout(with_entrance: bool = True):
        nonlocal state
        from render3d.ring_themes import RING_THEMES
        run_obj = store.active_run
        if run_obj is None:
            state = "ladder_select"
            return
        bout = run_obj.current_bout()
        if bout is None:
            state = "ladder_champ"
            return
        top_txt, sub_txt = run_obj.match_banner()
        new_match(
            run_obj.player_id,
            bout["opp_id"],
            mode=bout["mode"],
            ai_difficulty=bout.get("diff", "NORMAL"),
            is_ladder=True,
            banner=(top_txt, sub_txt, bool(bout.get("is_title", False))),
            ring_id=RING_THEMES[ring_cursor % len(RING_THEMES)]["id"],
            with_entrance=with_entrance,
        )
        state = "entrance" if (with_entrance and entrance is not None and not entrance.done) else "match"

    def start_career_match(with_entrance: bool = True):
        nonlocal state
        cst = career_store.state
        if cst is None:
            return
        _C3.ensure_career_superstar_registered(cst)
        card = cst.next_match or _C3.generate_next_match(cst)
        champ_ov = None
        title_rib = None
        if card.title_id in ("world", "ic"):
            champ_ov = str(cst.champions.get(card.title_id, ""))
            title_rib = "WORLD HEAVYWEIGHT CHAMPION" if card.title_id == "world" else "INTERCONTINENTAL CHAMPION"
        elif card.title_id == "tag":
            title_rib = "WORLD TAG TEAM CHAMPIONS"
        riv_ban = (cst.rivalry.intensity(), int(cst.rivalry.heat)) if cst.rivalry is not None else None
        new_match(
            cst.player_id, card.opponent_id, mode=card.mode, ai_difficulty=card.difficulty,
            is_ladder=False, is_fed=False, is_career=True,
            banner=(card.show_name, card.label, bool(card.is_title_shot or card.is_ppv)),
            ring_id=card.ring_theme, with_entrance=with_entrance,
            p1_partner=card.partner_id, p2_partner=card.opp_partner_id,
            champ_override=champ_ov, rivalry_banner=riv_ban, title_ribbon=title_rib,
        )
        if sim is not None and sim.wrestlers:
            p1_w = sim.wrestlers[0]
            opp_w = sim.wrestlers[2] if (card.mode == "tag" and len(sim.wrestlers) >= 3) else (sim.wrestlers[1] if len(sim.wrestlers) > 1 else None)
            _C3.apply_career_modifiers_to_sim(cst, sim, p1_w, opp_w)
        state = "entrance" if (with_entrance and entrance is not None and not entrance.done) else "match"

    def menu_press(kind):
        nonlocal state, cursor, p1_pick, step, main_cursor, type_cursor, hub_cursor, ring_cursor, ring_return_state, match_mode
        nonlocal tag_cursor, p1_partner_pick, cpu_partner_pick, tag_step
        nonlocal fed_slot_cursor, fed_edit_cursor, fed_tab, fed_roster_sub, fed_sel_lid, fed_almanac_month, fed_settings_focus, fed_pick_field, fed_claude_prompt, fed_toast, fed_toast_until
        nonlocal career_slot_cursor, career_target_slot, career_tab, career_sub_cursor, career_legend_cursor, career_legend_diff_idx, career_caw_row, career_recap, career_angle, career_angle_next, toast_txt, toast_until
        from render3d.ring_themes import RING_THEMES
        n = len(legends)
        if state == "main":
            if kind in ("up", "down", "left", "right"):
                main_cursor = (main_cursor + (-1 if kind in ("up", "left") else 1)) % len(TITLE_TILES)
            elif kind == "ok":
                picked = TITLE_TILES[main_cursor][0]
                if picked == "EXHIBITION":
                    state, step = "select", 0
                    if n >= 2:
                        p1_pick %= n
                        cursor %= n
                        if cursor == p1_pick:
                            cursor = (p1_pick + 1) % n
                elif picked == "CAREER MODE":
                    career_slot_cursor = max(0, min(_C3.MAX_CAREER_SLOTS - 1, career_store.active_slot - 1))
                    state = "career_slots"
                elif picked == "TITLE LADDER":
                    hub_cursor = 0
                    if store.active_run is not None and not store.active_run.reign_ended:
                        state = "ladder_champ" if store.active_run.is_champion else "ladder_hub"
                    else:
                        state, cursor = "ladder_select", 0
                elif picked == "FEDERATION":
                    fed_store.ensure_active()
                    fed_slot_cursor = 0
                    state = "fed_hub"
                elif picked == "ROSTER":
                    roster_screen.__init__(hero_fn=menu._hero)
                    state = "roster"
                elif picked == "SETTINGS":
                    settings_screen.sfx = sfx
                    settings_screen.cursor = 0
                    state = "settings"
                elif picked == "DOJO":
                    import dojo3d as _DJ
                    new_match("bret", "hbk", mode="singles", ai_difficulty="EASY",
                              with_entrance=False, ring_id="wwf")
                    if sim is not None:
                        sim.dojo = _DJ.DojoSession(sim)
                    state = "match"
                else:
                    return "quit"
            elif kind == "back":
                return "quit"
        elif state == "select":
            # Face-off cycler: p1_pick = Player 1, cursor = CPU; step = side being changed.
            if n >= 2 and cursor % n == p1_pick % n:
                cursor = (p1_pick + 1) % n
            if kind in ("left", "right"):
                d = -1 if kind == "left" else 1
                if step == 0:
                    p1_pick = (p1_pick + d) % n
                    if n >= 2 and p1_pick == cursor:
                        p1_pick = (p1_pick + d) % n
                else:
                    cursor = (cursor + d) % n
                    if n >= 2 and cursor == p1_pick:
                        cursor = (cursor + d) % n
            elif kind in ("up", "down"):
                step = 1 - step
            elif kind == "resume" and n >= 2:
                other = cursor if step == 0 else p1_pick
                pick = random.choice([i for i in range(n) if i != other])
                if step == 0:
                    p1_pick = pick
                else:
                    cursor = pick
            elif kind == "ok":
                if step == 0:
                    step = 1
                else:
                    state = "type"
            elif kind == "back":
                if step == 1:
                    step, cursor = 0, p1_pick
                else:
                    state = "main"
        elif state == "type":
            if kind in ("left", "right", "up", "down"):
                if kind in ("left", "right"):
                    type_cursor = (type_cursor + (-1 if kind == "left" else 1)) % len(MATCH_TYPES)
                else:
                    # rows: 0-4, 5-8 (page 1), 9-13 (page 2, the multi-man modes; WRC5.4)
                    rows_t = [(a, len(MATCH_TYPES) if b is None else b) for a, b in TYPE_ROWS]
                    ri = next(k for k, (a, b) in enumerate(rows_t) if a <= type_cursor < b)
                    col = type_cursor - rows_t[ri][0]
                    a2, b2 = rows_t[(ri + (1 if kind == "down" else -1)) % len(rows_t)]
                    type_cursor = a2 + min(col, b2 - a2 - 1)
            elif kind == "ok":
                match_mode = MATCH_TYPES[type_cursor][3]
                if match_mode == "tag" and n >= 4:
                    tag_step = 0
                    taken = {p1_pick, cursor}
                    tag_cursor = next((i for i in range(n) if i not in taken), 0)
                    state = "tag_partners"
                else:
                    ring_return_state = "type"
                    state = "ring"
            elif kind == "back":
                state = "select"
        elif state == "tag_partners":
            taken = {p1_pick, cursor} | ({p1_partner_pick} if tag_step == 1 else set())
            if kind in ("left", "right", "up", "down"):
                cols = (n + 1) // 2 if n >= 13 else n
                if kind in ("left", "right"):
                    d = -1 if kind == "left" else 1
                    tag_cursor = (tag_cursor + d) % n
                else:
                    d = cols if kind == "down" else -cols
                    cand = tag_cursor + d
                    tag_cursor = min(n - 1, cand) if 0 <= cand < n else (tag_cursor - d if 0 <= tag_cursor - d < n else tag_cursor)
                    d = 1
                for _ in range(n):
                    if tag_cursor not in taken:
                        break
                    tag_cursor = (tag_cursor + d) % n
            elif kind == "ok":
                if tag_step == 0:
                    p1_partner_pick = tag_cursor
                    tag_step = 1
                    taken2 = {p1_pick, cursor, p1_partner_pick}
                    tag_cursor = next((i for i in range(n) if i not in taken2), (tag_cursor + 1) % n)
                else:
                    cpu_partner_pick = tag_cursor
                    ring_return_state = "tag_partners"
                    state = "ring"
            elif kind == "back":
                if tag_step == 1:
                    tag_step, tag_cursor = 0, p1_partner_pick
                else:
                    state = "type"
        elif state == "ring":
            if kind in ("left", "right", "up", "down"):
                ring_cursor = (ring_cursor + (-1 if kind in ("left", "up") else 1)) % len(RING_THEMES)
            elif kind == "ok":
                if ring_return_state in ("ladder_hub", "ladder_champ"):
                    start_ladder_bout(with_entrance=True)
                else:
                    p1p = legends[p1_partner_pick]["id"] if match_mode == "tag" else None
                    p2p = legends[cpu_partner_pick]["id"] if match_mode == "tag" else None
                    new_match(legends[p1_pick]["id"], legends[cursor]["id"], mode=match_mode,
                              is_ladder=False, with_entrance=True, p1_partner=p1p, p2_partner=p2p)
                    state = "entrance" if (entrance is not None and not entrance.done) else "match"
            elif kind == "back":
                state = ring_return_state
        elif state == "ladder_select":
            if kind in ("left", "right", "up", "down"):
                cols = (n + 1) // 2 if n >= 13 else n
                if kind in ("left", "right"):
                    cursor = (cursor + (-1 if kind == "left" else 1)) % n
                else:
                    d = cols if kind == "down" else -cols
                    cand = cursor + d
                    if 0 <= cand < n:
                        cursor = cand
                    elif 0 <= cursor - d < n:
                        cursor = cursor - d
            elif kind == "ok":
                store.start_new_run(legends[cursor]["id"], legend_ids)
                hub_cursor = 0
                state = "ladder_hub"
            elif kind == "resume" and store.active_run is not None and not store.active_run.reign_ended:
                hub_cursor = 0
                state = "ladder_champ" if store.active_run.is_champion else "ladder_hub"
            elif kind == "back":
                state = "main"
        elif state == "ladder_hub":
            if kind in ("left", "right", "up", "down"):
                hub_cursor = (hub_cursor + 1) % 2
            elif kind == "ok":
                if hub_cursor == 0:
                    ring_cursor = 0
                    ring_return_state = "ladder_hub"
                    state = "ring"
                else:
                    state, cursor = "ladder_select", 0
            elif kind == "back":
                state = "main"
        elif state == "ladder_champ":
            if kind in ("left", "right", "up", "down"):
                hub_cursor = (hub_cursor + 1) % 2
            elif kind == "ok":
                run_obj = store.active_run
                if run_obj is not None and not run_obj.reign_ended:
                    if hub_cursor == 0:
                        ring_cursor = 0
                        ring_return_state = "ladder_champ"
                        state = "ring"
                    else:
                        state, cursor = "ladder_select", 0
                else:
                    if hub_cursor == 0:
                        state, cursor = "ladder_select", 0
                    else:
                        state = "main"
            elif kind == "back":
                state = "main"
        elif state == "fed_hub":
            fst = fed_store.ensure_active()
            card_n = len(fst.card)
            max_idx = card_n if fst.card_complete() else max(0, card_n - 1)
            if fed_tab == 4 and kind in ("left", "right", "menu_lb", "menu_rb"):
                step_m = -1 if kind in ("left", "menu_lb") else 1
                fed_almanac_month = ((fed_almanac_month - 1 + step_m) % 12) + 1
            elif fed_tab == 4 and kind == "ok":
                fed_tab = 0
            elif fed_tab == 4 and kind == "menu_y":
                fst.cycle_ppv_ring(fed_almanac_month)
                fed_store.save()
                fed_toast = f"PPV RING: {fst.ppv_ring_for(fed_almanac_month).upper()}"
                fed_toast_until = time.perf_counter() - t0 + 2.0
            elif kind in ("left", "right", "up", "down") and fed_tab == 0:
                delta = -1 if kind in ("left", "up") else 1
                fed_slot_cursor = (fed_slot_cursor + delta) % (max_idx + 1)
            elif kind == "menu_lb" and fed_tab == 0:
                fst.entrances_enabled = not bool(fst.entrances_enabled)
                fed_store.save()
                fed_toast = f"3D RING ENTRANCES: {'ON' if fst.entrances_enabled else 'OFF (FAST START)'}"
                fed_toast_until = time.perf_counter() - t0 + 2.0
            elif kind == "menu_rb" and fed_tab == 0:
                if not any(m.played for m in fst.card):
                    fst.auto_book_card(force=True)
                    fed_store.save()
                    fed_toast = "CARD AUTO-BOOKED!"
                    fed_toast_until = time.perf_counter() - t0 + 2.2
            elif kind in ("menu_y", "fed_edit"):
                if 0 <= fed_slot_cursor < card_n and not fst.card[fed_slot_cursor].played:
                    fed_edit_cursor = 0
                    fed_pick_field = "p1"
                    state = "fed_edit"
            elif kind in ("menu_x", "fed_sim"):
                if 0 <= fed_slot_cursor < card_n and not fst.card[fed_slot_cursor].played:
                    out = fst.quick_sim_match(fed_slot_cursor)
                    fed_store.save()
                    fed_toast = out.get("headline", "MATCH SIMULATED!")
                    fed_toast_until = time.perf_counter() - t0 + 2.8
                    if fst.card_complete():
                        fed_slot_cursor = card_n
            elif kind == "ok":
                if fed_slot_cursor == card_n and fst.card_complete():
                    prev_show = fst.show_name()
                    fst.advance_calendar()
                    fed_store.save()
                    fed_slot_cursor = 0
                    fed_toast = f"{prev_show} COMPLETE!  NOW BOOKING: {fst.show_name()}"
                    fed_toast_until = time.perf_counter() - t0 + 3.0
                elif 0 <= fed_slot_cursor < card_n and not fst.card[fed_slot_cursor].played:
                    start_fed_match(fed_slot_cursor, play_side=0, with_entrance=True)
            elif kind == "fed_play2":
                if 0 <= fed_slot_cursor < card_n and not fst.card[fed_slot_cursor].played:
                    start_fed_match(fed_slot_cursor, play_side=1, with_entrance=True)
            elif kind == "fed_watch":
                if 0 <= fed_slot_cursor < card_n and not fst.card[fed_slot_cursor].played:
                    start_fed_match(fed_slot_cursor, play_side=None, with_entrance=True)
            elif kind == "fed_tab_0":
                fed_tab = 0
                fed_settings_focus = ""
            elif kind == "fed_tab_1":
                fed_tab = 1
                fed_settings_focus = ""
            elif kind == "fed_tab_2":
                fed_tab = 2
                fed_settings_focus = ""
            elif kind == "fed_tab_3":
                fed_tab = 3
                fed_settings_focus = ""
            elif kind == "fed_tab_4":
                fed_tab = 4
                fed_almanac_month = fst.month
                fed_settings_focus = ""
            elif kind == "fed_tab_5":
                fed_tab = 5
                fed_settings_focus = ""
            elif kind == "fed_tab_6":
                fed_tab = 6
                fed_settings_focus = ""
            elif kind == "fed_new_rivalry":
                if len(fst.active_rivalries()) < FED.MAX_ACTIVE_RIVALRIES:
                    fed_riv_draft["target_ppv_month"] = ((fst.month) % 12) + 1
                    fed_riv_draft["focus"] = "a1"
                    state = "fed_rivalry_new"
            elif kind == "fed_new_team":
                fed_team_draft["name"] = ""
                fed_team_draft["focus"] = "m1"
                state = "fed_team_new"
            elif kind == "fed_claude":
                claude_session.refresh_cli()
                fed_settings_focus = ""
                state = "fed_claude"
            elif kind == "fed_autobook":
                if not any(m.played for m in fst.card):
                    fst.auto_book_card(force=True)
                    fed_store.save()
                    fed_toast = "CARD AUTO-BOOKED!"
                    fed_toast_until = time.perf_counter() - t0 + 2.2
            elif kind == "fed_new":
                fed_store.start_new()
                fed_slot_cursor = 0
                fed_tab = 0
                fed_toast = "NEW FEDERATION STARTED  •  YEAR 1 JANUARY!"
                fed_toast_until = time.perf_counter() - t0 + 2.8
            elif kind == "back":
                fed_store.save()
                state = "main"
        elif state == "fed_edit":
            fst = fed_store.ensure_active()
            bm = fst.card[fed_slot_cursor]
            n_rows = 6 if bm.mode == "tag" else 4
            if kind in ("up", "down"):
                fed_edit_cursor = (fed_edit_cursor + (-1 if kind == "up" else 1)) % n_rows
            elif kind in ("left", "right"):
                step_d = -1 if kind == "left" else 1
                if fed_edit_cursor == 0:
                    fst.cycle_match_mode(fed_slot_cursor, step_d)
                    fed_edit_cursor = min(fed_edit_cursor, (5 if bm.mode == "tag" else 3))
                elif fed_edit_cursor == 1:
                    fst.cycle_match_title(fed_slot_cursor)
                elif fed_edit_cursor == 2:
                    fst.cycle_wrestler(fed_slot_cursor, "p1", step_d)
                elif fed_edit_cursor == 3 and bm.mode != "rumble":
                    fst.cycle_wrestler(fed_slot_cursor, "p2", step_d)
                elif fed_edit_cursor == 4 and bm.mode == "tag":
                    fst.cycle_wrestler(fed_slot_cursor, "p1_partner", step_d)
                elif fed_edit_cursor == 5 and bm.mode == "tag":
                    fst.cycle_wrestler(fed_slot_cursor, "p2_partner", step_d)
                fed_store.save()
            elif kind in ("ok", "back"):
                fed_store.save()
                state = "fed_hub"
        elif state == "fed_rivalry_new":
            fst = fed_store.ensure_active()
            if kind == "ok":
                is_tag = fed_riv_draft["kind"] == "tag"
                sa = [fed_riv_draft["a1"], fed_riv_draft["a2"]] if is_tag else [fed_riv_draft["a1"]]
                sb = [fed_riv_draft["b1"], fed_riv_draft["b2"]] if is_tag else [fed_riv_draft["b1"]]
                use_tid = fed_riv_draft["title_id"] if ((is_tag and fed_riv_draft["title_id"] == "tag") or (not is_tag and fed_riv_draft["title_id"] in ("world", "ic"))) else None
                riv = fst.create_rivalry(
                    sa, sb, kind=fed_riv_draft["kind"], heat=int(fed_riv_draft["heat"]),
                    title_id=use_tid,
                    target_ppv_month=int(fed_riv_draft["target_ppv_month"]),
                )
                if riv is not None:
                    fed_store.save()
                    fed_toast = f"RIVALRY CREATED: {riv.label()} (HEAT {riv.heat})"
                    fed_toast_until = time.perf_counter() - t0 + 2.8
                    fed_tab = 1
                    state = "fed_hub"
            elif kind == "back":
                state = "fed_hub"
        elif state == "fed_team_new":
            fst = fed_store.ensure_active()
            if kind == "ok":
                tm = fst.create_team(
                    fed_team_draft["m1"], fed_team_draft["m2"],
                    name=fed_team_draft.get("name", ""),
                    alignment=fed_team_draft.get("alignment", "FACE"),
                )
                if tm is not None:
                    fed_store.save()
                    fed_toast = f"TAG TEAM FORMED: {tm.name}!"
                    fed_toast_until = time.perf_counter() - t0 + 2.8
                    fed_tab = 2
                    fed_roster_sub = 1
                    state = "fed_hub"
            elif kind == "back":
                state = "fed_hub"
        elif state == "fed_claude":
            fst = fed_store.ensure_active()
            if kind == "ok":
                if fed_claude_prompt.strip() and claude_session.available:
                    claude_session.submit(fst, fed_claude_prompt)
            elif kind == "back":
                state = "fed_hub"
        elif state == "career_slots":
            if kind in ("left", "right", "up", "down"):
                career_slot_cursor = (career_slot_cursor + (-1 if kind in ("left", "up") else 1)) % _C3.MAX_CAREER_SLOTS
            elif kind == "ok":
                sl = career_slot_cursor + 1
                if career_store.load_slot(sl) is not None:
                    career_tab = 0
                    state = "career_dilemma" if career_store.state.pending_dilemma else "career_hub"
                else:
                    career_target_slot = sl
                    career_caw_draft["slot"] = sl
                    career_caw_row = 0
                    state = "career_new_caw"
            elif kind == "back":
                state = "main"
        elif state == "career_new_caw":
            caw_keys = ("name", "archetype", "alignment", "base_legend", "finisher", "difficulty")
            if kind in ("up", "down"):
                career_caw_row = (career_caw_row + (-1 if kind == "up" else 1)) % len(caw_keys)
            elif kind in ("left", "right"):
                d_step = -1 if kind == "left" else 1
                fk = caw_keys[career_caw_row]
                if fk == "archetype":
                    archs = list(_C3.ARCHETYPE_TEMPLATES.keys())
                    career_caw_draft["archetype"] = archs[(archs.index(career_caw_draft["archetype"]) + d_step) % len(archs)]
                elif fk == "alignment":
                    career_caw_draft["alignment"] = "HEEL" if career_caw_draft["alignment"] == "FACE" else "FACE"
                elif fk == "base_legend" and legend_ids:
                    bi = legend_ids.index(career_caw_draft["base_legend"]) if career_caw_draft["base_legend"] in legend_ids else 0
                    career_caw_draft["base_legend"] = legend_ids[(bi + d_step) % len(legend_ids)]
                elif fk == "finisher" and career_finishers_36:
                    fnames = [x[0] for x in career_finishers_36]
                    fi = fnames.index(career_caw_draft["finisher"]) if career_caw_draft["finisher"] in fnames else 0
                    nxt = career_finishers_36[(fi + d_step) % len(career_finishers_36)]
                    career_caw_draft["finisher"], career_caw_draft["finisher_type"] = nxt[0], nxt[1]
                elif fk == "difficulty":
                    di = _CHUB.DIFF_OPTIONS.index(career_caw_draft["difficulty"]) if career_caw_draft["difficulty"] in _CHUB.DIFF_OPTIONS else 1
                    career_caw_draft["difficulty"] = _CHUB.DIFF_OPTIONS[(di + d_step) % len(_CHUB.DIFF_OPTIONS)]
            elif kind == "ok":
                st_new = _C3.create_caw_career(
                    career_caw_draft["slot"], career_caw_draft["name"] or "TITAN",
                    archetype=career_caw_draft["archetype"], alignment=career_caw_draft["alignment"],
                    base_legend=career_caw_draft["base_legend"],
                    finisher=career_caw_draft["finisher"], finisher_type=career_caw_draft["finisher_type"],
                    difficulty=career_caw_draft["difficulty"],
                )
                career_store.save(st_new)
                career_tab = 0
                state = "career_hub"
            elif kind == "back":
                state = "career_slots"
        elif state == "career_new_legend":
            if kind in ("left", "right"):
                career_legend_cursor = (career_legend_cursor + (-1 if kind == "left" else 1)) % max(1, n)
            elif kind in ("up", "down"):
                career_legend_cursor = (career_legend_cursor + (-6 if kind == "up" else 6)) % max(1, n)
            elif kind == "ok":
                lid = legends[career_legend_cursor % max(1, n)]["id"]
                st_new = _C3.create_legend_career(career_target_slot, lid, difficulty=_CHUB.DIFF_OPTIONS[career_legend_diff_idx % len(_CHUB.DIFF_OPTIONS)])
                career_store.save(st_new)
                career_tab = 0
                state = "career_hub"
            elif kind == "back":
                state = "career_slots"
        elif state == "career_hub":
            if kind in ("menu_lb", "left"):
                career_tab = (career_tab - 1) % len(_CHUB.CAREER_TABS)
            elif kind in ("menu_rb", "right"):
                career_tab = (career_tab + 1) % len(_CHUB.CAREER_TABS)
            elif kind == "ok":
                if career_tab == 0 and career_store.state is not None:
                    start_career_match(with_entrance=True)
            elif kind == "back":
                state = "career_slots"
        elif state == "career_dilemma":
            if kind == "ok" and career_store.state is not None and career_store.state.pending_dilemma:
                hl = _C3.resolve_dilemma(career_store.state, 0)
                career_store.save()
                toast_txt, toast_until = hl[:44], time.perf_counter() - t0 + 3.2
                state = "career_hub"
            elif kind == "back":
                state = "career_hub"
        elif state == "career_recap":
            if kind in ("ok", "back"):
                career_recap = None
                state = "career_dilemma" if (career_store.state is not None and career_store.state.pending_dilemma) else "career_hub"
        elif state == "settings":
            res = settings_screen.handle(kind)
            if res == "back":
                state = "main"
            elif res == "controls":
                controls_screen.__init__()        # read controls.json afresh
                state = "controls"
        return None

    def handle_mouse_click(lx: int, ly: int, button: int):
        nonlocal ex_control_mode, ex_rumble_size_idx
        nonlocal state, main_cursor, cursor, p1_pick, step, type_cursor, ring_cursor, match_mode, tag_cursor, tag_step, p1_partner_pick, cpu_partner_pick, fed_slot_cursor, fed_edit_cursor, fed_tab, fed_roster_sub, fed_sel_lid, fed_almanac_month, fed_settings_focus, fed_pick_field, fed_claude_prompt, fed_toast, fed_toast_until
        nonlocal career_slot_cursor, career_target_slot, career_tab, career_sub_cursor, career_legend_cursor, career_legend_diff_idx, career_caw_row, career_recap, career_angle, career_angle_next, toast_txt, toast_until
        hz = menu.hits.hit(lx, ly)
        if button == 3:
            # Right-click context action: swap sides in Match Builder / close modals cleanly
            if state == "fed_edit":
                fst = fed_store.ensure_active()
                if fst.swap_match_sides(fed_slot_cursor):
                    fed_store.save()
                return None
            if state in ("fed_rivalry_new", "fed_team_new", "fed_claude"):
                state = "fed_hub"
                return None
            if state == "fed_hub" and hz is not None and hz.action == "fed_select_slot":
                fst = fed_store.ensure_active()
                if fst.swap_match_sides(int(hz.payload)):
                    fed_store.save()
                    fed_toast = "SIDES SWAPPED!"
                    fed_toast_until = time.perf_counter() - t0 + 1.8
                return None
            return None
        if button == 1 and state == "settings":       # the settings screen keeps its own hit map
            res = settings_screen.click((lx, ly))
            if res == "back":
                state = "main"
            elif res == "controls":
                controls_screen.__init__()
                state = "controls"
            return None
        if button == 1 and state == "controls":
            if controls_screen.click((lx, ly)) == "back":
                state = "settings"
            return None
        if button == 1 and state == "roster":
            if roster_screen.click((lx, ly)) == "back":
                state = "main"
                _roster_changed()
            return None
        if button != 1 or hz is None:
            return None
        act, pay = hz.action, hz.payload
        if state == "main" and act == "main_tile":
            main_cursor = int(pay)
            return menu_press("ok")
        if act == "ex_back_main":
            state = "main"
            return None
        if act == "ex_cycle_ctrl":
            ex_control_mode = _cycle_ctrl(ex_control_mode, 1)
            menu.control_label = _CTRL_LABELS[ex_control_mode]
            return None
        if act == "ex_cycle_rumble":
            ex_rumble_size_idx = (ex_rumble_size_idx + 1) % len(_RUMBLE_SIZES)
            menu.rumble_size = _RUMBLE_SIZES[ex_rumble_size_idx]
            return None
        if act == "ex_cycle_diff":
            import difficulty3d as _D3
            _D3.save(_D3.cycle(_D3.saved()))
            return None
        if act == "ex_nav":
            target_st = str(pay)
            if target_st in ("select", "type", "ring"):
                if target_st in ("type", "ring"):
                    step = 1
                state = target_st
            return None
        if act == "ex_quick_start":
            step = 1
            match_mode = MATCH_TYPES[type_cursor][3]
            if match_mode == "tag":
                state = "tag_partners"
                return None
            new_match(legends[p1_pick]["id"], legends[cursor]["id"], mode=match_mode)
            state = "entrance" if (entrance is not None and not entrance.done) else "match"
            return None
        if act == "ex_rule_toggle":
            rkey = str(pay)
            if rkey == "reset":
                ex_custom_rules.reset_defaults()
            elif rkey == "nodq":
                ex_custom_rules.dq_enabled = not ex_custom_rules.dq_enabled
                ex_custom_rules.countout_enabled = ex_custom_rules.dq_enabled
            elif rkey == "ko_only":
                if ex_custom_rules.win_ko and not ex_custom_rules.win_pin and not ex_custom_rules.win_sub:
                    ex_custom_rules.win_pin = True
                    ex_custom_rules.win_sub = True
                    ex_custom_rules.win_ko = False
                else:
                    ex_custom_rules.win_pin = False
                    ex_custom_rules.win_sub = False
                    ex_custom_rules.win_ko = True
            elif rkey == "sub_only":
                if ex_custom_rules.win_sub and not ex_custom_rules.win_pin and not ex_custom_rules.win_ko:
                    ex_custom_rules.win_pin = True
                else:
                    ex_custom_rules.win_pin = False
                    ex_custom_rules.win_sub = True
                    ex_custom_rules.win_ko = False
            elif rkey == "two_of_three":
                ex_custom_rules.falls_to_win = 1 if ex_custom_rules.falls_to_win >= 2 else 2
                if ex_custom_rules.falls_to_win >= 2:
                    ex_custom_rules.iron_man_mins = 0
            elif rkey == "iron_man":
                ex_custom_rules.iron_man_mins = 0 if ex_custom_rules.iron_man_mins > 0 else 5
                if ex_custom_rules.iron_man_mins > 0:
                    ex_custom_rules.falls_to_win = 1
            elif rkey == "finisher_start":
                ex_custom_rules.starting_momentum = 0.0 if ex_custom_rules.starting_momentum >= 100.0 else 100.0
            ex_custom_rules.ensure_valid_win_condition()
            return None
        if state == "select":
            if act == "ex_pick_slot":
                step = int(pay)
                return None
            if act == "ex_cycle_wrestler":
                side_c, d_c = pay if isinstance(pay, tuple) else (step, int(pay))
                step = int(side_c)
                return menu_press("left" if int(d_c) < 0 else "right")
        if state == "type" and act == "ex_type_page":
            type_cursor = 0 if int(pay) == 0 else TYPE_PAGE
            return None
        if state == "type" and act == "ex_pick_type":
            type_cursor = int(pay)
            return menu_press("ok")
        if state == "ring" and act == "ex_pick_ring":
            ring_cursor = int(pay)
            return menu_press("ok")
        if state == "tag_partners" and act == "ex_cycle_wrestler":
            return menu_press("left" if int(pay) < 0 else "right")
        if state == "tag_partners" and act == "ex_pick_wrestler":
            tag_cursor = int(pay)
            return menu_press("ok")
        if state == "ladder_select":
            if act == "ex_cycle_wrestler":
                return menu_press("left" if int(pay) < 0 else "right")
            if act == "ex_pick_wrestler":
                cursor = int(pay)
                return None
            if act == "ladder_start":
                return menu_press("ok")
            if act == "ladder_resume":
                return menu_press("resume")
        if state == "ladder_hub" and act == "ladder_hub_btn":
            hub_cursor = int(pay)
            return menu_press("ok")
        if state == "ladder_champ" and act == "ladder_champ_btn":
            hub_cursor = int(pay)
            return menu_press("ok")
        if state == "fed_hub":
            fst = fed_store.ensure_active()
            if act == "fed_tab":
                fed_tab = int(pay)
                fed_settings_focus = ""
                if fed_tab == 4:
                    fed_almanac_month = fst.month
            elif act == "fed_back":
                fed_store.save()
                state = "main"
            elif act == "fed_autobook":
                menu_press("fed_autobook")
            elif act == "fed_claude":
                menu_press("fed_claude")
            elif act == "fed_sim_all":
                outs = fst.sim_all_remaining()
                fed_store.save()
                if outs:
                    fed_toast = f"SIMULATED {len(outs)} MATCH(ES)  •  SHOW AVG {fst.show_avg_stars():.2f}/5"
                    fed_toast_until = time.perf_counter() - t0 + 2.8
                    if fst.card_complete():
                        fed_slot_cursor = len(fst.card)
            elif act == "fed_new":
                menu_press("fed_new")
            elif act == "fed_select_slot":
                fed_slot_cursor = int(pay)
            elif act in ("edit_mode", "edit_title", "edit_pre_angle", "edit_post_angle", "edit_swap", "fed_change_wrestler"):
                # Card tab editor acts on the selected (unplayed) match directly.
                if 0 <= fed_slot_cursor < len(fst.card) and not fst.card[fed_slot_cursor].played:
                    if act == "edit_mode":
                        fst.set_match_mode(fed_slot_cursor, str(pay))
                    elif act == "edit_title":
                        fst.set_match_title(fed_slot_cursor, pay)
                    elif act == "edit_pre_angle":
                        fst.set_match_angles(fed_slot_cursor, pre_angle=str(pay))
                    elif act == "edit_post_angle":
                        fst.set_match_angles(fed_slot_cursor, post_angle=str(pay))
                    elif act == "edit_swap":
                        fst.swap_match_sides(fed_slot_cursor)
                    elif act == "fed_change_wrestler":
                        fed_edit_cursor = 0
                        fed_pick_field = str(pay)
                        state = "fed_edit"
                    fed_store.save()
            elif act == "fed_move_slot":
                ia, ib = pay
                if fst.swap_match_slots(int(ia), int(ib)):
                    fed_slot_cursor = int(ib)
                    fed_store.save()
                    fed_toast = f"MOVED MATCH TO SLOT {int(ib) + 1}!"
                    fed_toast_until = time.perf_counter() - t0 + 1.8
            elif act == "fed_play1":
                fed_slot_cursor = int(pay)
                start_fed_match(fed_slot_cursor, play_side=0, with_entrance=True)
            elif act == "fed_play2":
                fed_slot_cursor = int(pay)
                start_fed_match(fed_slot_cursor, play_side=1, with_entrance=True)
            elif act == "fed_watch":
                fed_slot_cursor = int(pay)
                start_fed_match(fed_slot_cursor, play_side=None, with_entrance=True)
            elif act == "fed_sim":
                fed_slot_cursor = int(pay)
                menu_press("fed_sim")
            elif act == "fed_edit":
                fed_slot_cursor = int(pay)
                menu_press("fed_edit")
            elif act == "fed_swap":
                if fst.swap_match_sides(int(pay)):
                    fed_store.save()
                    fed_toast = "SWAPPED SIDE 1 <-> SIDE 2!"
                    fed_toast_until = time.perf_counter() - t0 + 1.6
            elif act == "fed_advance":
                fed_slot_cursor = len(fst.card)
                menu_press("ok")
            elif act == "fed_new_rivalry":
                menu_press("fed_new_rivalry")
            elif act == "fed_book_rivalry":
                open_slot = next((i for i, m in enumerate(fst.card) if not m.played), None)
                if open_slot is not None and fst.book_rivalry_on_card(str(pay), open_slot):
                    fed_store.save()
                    fed_slot_cursor = open_slot
                    fed_tab = 0
                    fed_toast = f"BOOKED RIVALRY INTO MATCH {open_slot + 1}!"
                    fed_toast_until = time.perf_counter() - t0 + 2.6
            elif act == "fed_promo_rivalry":
                r_obj = fst.escalate_rivalry(str(pay), 10, "HEATED PROMO SEGMENT")
                if r_obj is not None:
                    fed_store.save()
                    fed_toast = f"PROMO CUT!  {r_obj.intensity_label()}  •  HEAT {r_obj.heat}/100"
                    fed_toast_until = time.perf_counter() - t0 + 2.4
            elif act == "fed_end_rivalry":
                if fst.end_rivalry(str(pay), "BOOKER CONCLUDED FEUD"):
                    fed_store.save()
                    fed_toast = "RIVALRY CONCLUDED & ARCHIVED!"
                    fed_toast_until = time.perf_counter() - t0 + 2.2
            elif act == "fed_office_belt":           # WRC12.4: OFFICE tab
                menu.office_belt = int(pay)
            elif act == "fed_office_page":
                menu.office_page = int(pay)
            elif act in ("fed_office_sign", "fed_office_release"):
                import fed_depth as _FDP
                ok_o, msg_o = (_FDP.sign if act == "fed_office_sign" else _FDP.release)(fst, str(pay))
                if ok_o:
                    fed_store.save()
                fed_toast = msg_o
                fed_toast_until = time.perf_counter() - t0 + 2.4
            elif act == "fed_roster_sub":
                fed_roster_sub = int(pay)
            elif act == "fed_roster_pick":
                fed_sel_lid = str(pay)
            elif act == "fed_toggle_align":
                nxt_al = fst.toggle_alignment(str(pay))
                fed_store.save()
                fed_toast = f"{menu._name(str(pay))[0]} TURNED {nxt_al}!"
                fed_toast_until = time.perf_counter() - t0 + 2.2
            elif act == "fed_set_contender":
                bid, tgt = pay
                if fst.set_number_one_contender(str(bid), str(tgt)):
                    fed_store.save()
                    fed_toast = f"PROMOTED NEW #1 {FED.TITLE_DEFS[str(bid)]['short']} CONTENDER!"
                    fed_toast_until = time.perf_counter() - t0 + 2.4
            elif act == "fed_crown_single":
                bid, lid = pay
                if fst.assign_title_holder(str(bid), str(lid)):
                    fed_store.save()
                    fed_toast = f"CROWNED {menu._name(str(lid))[0]} AS {FED.TITLE_DEFS[str(bid)]['short']}!"
                    fed_toast_until = time.perf_counter() - t0 + 2.6
            elif act == "fed_crown_tag":
                tm = fst.get_team(str(pay))
                if tm is not None and fst.assign_title_holder("tag", tm.members[0], partner_id=tm.members[1], team_name=tm.name):
                    fed_store.save()
                    fed_toast = f"CROWNED {tm.name} AS WORLD TAG TEAM CHAMPS!"
                    fed_toast_until = time.perf_counter() - t0 + 2.6
            elif act == "fed_disband_team":
                if fst.delete_team(str(pay)):
                    fed_store.save()
                    fed_toast = "TAG TEAM DISBANDED!"
                    fed_toast_until = time.perf_counter() - t0 + 2.2
            elif act == "fed_book_team":
                open_slot = next((i for i, m in enumerate(fst.card) if not m.played), None)
                if open_slot is not None and fst.book_team_match_on_card(str(pay), open_slot):
                    fed_store.save()
                    fed_slot_cursor = open_slot
                    fed_tab = 0
                    fed_toast = f"BOOKED TAG TEAM MATCH INTO SLOT {open_slot + 1}!"
                    fed_toast_until = time.perf_counter() - t0 + 2.5
            elif act == "fed_book_title":
                open_slot = next((i for i, m in enumerate(fst.card) if not m.played), None)
                if open_slot is not None and fst.book_title_defense_on_card(str(pay), open_slot):
                    fed_store.save()
                    fed_slot_cursor = open_slot
                    fed_tab = 0
                    fed_toast = f"BOOKED {FED.TITLE_DEFS[str(pay)]['short']} DEFENSE IN MATCH {open_slot + 1}!"
                    fed_toast_until = time.perf_counter() - t0 + 2.6
            elif act == "fed_rival_from_roster":
                if len(fst.active_rivalries()) < FED.MAX_ACTIVE_RIVALRIES:
                    fed_riv_draft["kind"] = "singles"
                    fed_riv_draft["a1"] = str(pay)
                    if fed_riv_draft["b1"] == str(pay):
                        fed_riv_draft["b1"] = next((x for x in legend_ids if x != str(pay)), "macho")
                    fed_riv_draft["target_ppv_month"] = ((fst.month) % 12) + 1
                    fed_riv_draft["focus"] = "b1"
                    state = "fed_rivalry_new"
            elif act == "fed_new_team":
                menu_press("fed_new_team")
            elif act == "fed_open_almanac_month":
                fed_almanac_month = int(pay)
                fed_tab = 4
            elif act == "fed_almanac_month":
                fed_almanac_month = int(pay)
            elif act == "fed_almanac_step":
                fed_almanac_month = ((fed_almanac_month - 1 + int(pay)) % 12) + 1
            elif act == "fed_ppv_ring_cycle":
                m_no = int(pay)
                cur_r = fst.ppv_ring_for(m_no)
                nxt_r = FED.VALID_RING_IDS[(FED.VALID_RING_IDS.index(cur_r) + 1) % len(FED.VALID_RING_IDS)]
                fst.set_ppv_ring(m_no, nxt_r)
                fed_store.save()
                fed_toast = f"{FED.PPV_CALENDAR[m_no - 1]['name']} RING SET TO {nxt_r.upper()}!"
                fed_toast_until = time.perf_counter() - t0 + 2.2
            elif act == "fed_prebook_world":
                m_no = int(pay)
                wc = fst.title_holder("world")
                ranks = fst.contender_rankings("world", limit=3)
                chal = ranks[0]["id"] if ranks else next((x for x in legend_ids if x != wc), "macho")
                if fst.prebook_ppv_match(m_no, "singles", wc, chal, title_id="world", label="PRE-BOOKED WORLD TITLE", pre_angle="staredown"):
                    fed_store.save()
                    fed_toast = f"PRE-BOOKED WORLD TITLE FOR {FED.PPV_CALENDAR[m_no - 1]['name']}!"
                    fed_toast_until = time.perf_counter() - t0 + 2.4
            elif act == "fed_prebook_feud":
                m_no = int(pay)
                rivs_a = sorted(fst.active_rivalries(), key=lambda rv: rv.heat, reverse=True)
                if rivs_a:
                    rv = rivs_a[0]
                    if rv.kind == "tag" and len(rv.side_a) >= 2 and len(rv.side_b) >= 2:
                        ok = fst.prebook_ppv_match(m_no, "tag", rv.side_a[0], rv.side_b[0],
                                                   p1_partner=rv.side_a[1], p2_partner=rv.side_b[1],
                                                   title_id=rv.title_id, label="PRE-BOOKED FEUD BLOWOFF", pre_angle="staredown")
                    else:
                        ok = fst.prebook_ppv_match(m_no, rv.suggested_ppv_mode(), rv.side_a[0], rv.side_b[0],
                                                   title_id=rv.title_id, label="PRE-BOOKED FEUD BLOWOFF", pre_angle="ambush")
                    if ok:
                        fed_store.save()
                        fed_toast = f"PRE-BOOKED FEUD BLOWOFF FOR {FED.PPV_CALENDAR[m_no - 1]['name']}!"
                        fed_toast_until = time.perf_counter() - t0 + 2.4
            elif act == "fed_prebook_tag":
                m_no = int(pay)
                c1, c2 = fst.title_holders("tag")
                tranks = fst.contender_rankings("tag", limit=4)
                opp = next((r["members"] for r in tranks if not (set(r["members"]) & {c1, c2})), None)
                if opp is None:
                    pool_t = [x for x in legend_ids if x not in (c1, c2)]
                    opp = (pool_t[0], pool_t[1])
                if fst.prebook_ppv_match(m_no, "tag", c1, opp[0], p1_partner=c2, p2_partner=opp[1], title_id="tag", label="PRE-BOOKED TAG TITLES"):
                    fed_store.save()
                    fed_toast = f"PRE-BOOKED TAG TITLES FOR {FED.PPV_CALENDAR[m_no - 1]['name']}!"
                    fed_toast_until = time.perf_counter() - t0 + 2.4
            elif act == "fed_prebook_clear":
                fst.clear_prebooked_ppv(int(pay))
                fed_store.save()
                fed_toast = "CLEARED PRE-BOOKED PPV MATCHES!"
                fed_toast_until = time.perf_counter() - t0 + 2.0
            elif act == "fed_switch_slot":
                s_idx = int(pay)
                fed_store.switch_slot(s_idx)
                fst_new = fed_store.ensure_active()
                fed_slot_cursor = 0
                fed_settings_focus = ""
                fed_almanac_month = fst_new.month
                fed_toast = f"LOADED SAVE SLOT {s_idx}: {fst_new.fed_name}!"
                fed_toast_until = time.perf_counter() - t0 + 2.6
            elif act == "fed_save_now":
                fed_store.save()
                fed_toast = f"SAVED SLOT {fed_store.active_slot} ({fst.fed_name})!"
                fed_toast_until = time.perf_counter() - t0 + 2.0
            elif act == "fed_focus_input":
                fed_settings_focus = str(pay)
            elif act == "fed_set_ring":
                rid = str(pay)
                if rid in FED.VALID_RING_IDS:
                    fst.default_ring = rid
                    if not fst.is_ppv:
                        fst.ring_theme = rid
                    fed_store.save()
                    fed_toast = f"DEFAULT WEEKLY RING SET TO {rid.upper()}!"
                    fed_toast_until = time.perf_counter() - t0 + 2.0
            elif act == "fed_set_diff":
                df = str(pay)
                if df in FED.VALID_DIFFICULTIES:
                    fst.ai_difficulty = df
                    fed_store.save()
                    fed_toast = f"AI MATCH DIFFICULTY SET TO {df}!"
                    fed_toast_until = time.perf_counter() - t0 + 2.0
            elif act == "fed_set_entrances":
                fst.entrances_enabled = bool(pay)
                fed_store.save()
                fed_toast = f"3D RING ENTRANCES: {'ON' if fst.entrances_enabled else 'OFF (FAST START)'}!"
                fed_toast_until = time.perf_counter() - t0 + 2.0
            elif act == "fed_wiz_preset":
                pring, pfn, pwk = pay
                fed_wiz_draft["ring"] = str(pring)
                fed_wiz_draft["fed_name"] = str(pfn)
                fed_wiz_draft["weekly"] = str(pwk)
            elif act == "fed_wiz_wc":
                idx = legend_ids.index(fed_wiz_draft["wc"]) if fed_wiz_draft["wc"] in legend_ids else 0
                nxt = legend_ids[(idx + int(pay)) % len(legend_ids)]
                if nxt == fed_wiz_draft["ic"]:
                    nxt = legend_ids[(idx + 2 * int(pay)) % len(legend_ids)]
                fed_wiz_draft["wc"] = nxt
            elif act == "fed_wiz_ic":
                idx = legend_ids.index(fed_wiz_draft["ic"]) if fed_wiz_draft["ic"] in legend_ids else 0
                nxt = legend_ids[(idx + int(pay)) % len(legend_ids)]
                if nxt == fed_wiz_draft["wc"]:
                    nxt = legend_ids[(idx + 2 * int(pay)) % len(legend_ids)]
                fed_wiz_draft["ic"] = nxt
            elif act == "fed_wiz_launch":
                fst_new = fed_store.start_new(
                    world_champ=fed_wiz_draft["wc"],
                    ic_champ=fed_wiz_draft["ic"],
                    fed_name=fed_wiz_draft["fed_name"],
                    weekly_show_name=fed_wiz_draft["weekly"],
                    default_ring=fed_wiz_draft["ring"],
                    ai_difficulty=fst.ai_difficulty,
                    entrances_enabled=fst.entrances_enabled,
                )
                fed_slot_cursor = 0
                fed_tab = 0
                fed_settings_focus = ""
                fed_toast = f"LAUNCHED {fst_new.fed_name} IN SLOT {fed_store.active_slot}!"
                fed_toast_until = time.perf_counter() - t0 + 3.0
        elif state == "fed_edit":
            fst = fed_store.ensure_active()
            if act == "edit_close":
                fed_store.save()
                state = "fed_hub"
            elif act == "edit_play":
                fed_store.save()
                state = "fed_hub"
                start_fed_match(fed_slot_cursor, play_side=0, with_entrance=True)
            elif act == "edit_sim":
                fed_store.save()
                state = "fed_hub"
                menu_press("fed_sim")
            elif act == "edit_swap":
                if fst.swap_match_sides(fed_slot_cursor):
                    fed_store.save()
            elif act == "edit_mode":
                fst.set_match_mode(fed_slot_cursor, str(pay))
                fed_store.save()
            elif act == "edit_title":
                fst.set_match_title(fed_slot_cursor, pay)
                fed_store.save()
            elif act == "edit_pre_angle":
                fst.set_match_angles(fed_slot_cursor, pre_angle=str(pay))
                fed_store.save()
            elif act == "edit_post_angle":
                fst.set_match_angles(fed_slot_cursor, post_angle=str(pay))
                fed_store.save()
            elif act == "edit_focus_field":
                fed_pick_field = str(pay)
            elif act == "edit_pick_legend":
                if fst.set_wrestler(fed_slot_cursor, fed_pick_field, str(pay)):
                    fed_store.save()
                    # Smooth workflow: auto-advance pick slot p1 -> p2 -> p1_partner -> p2_partner
                    bm = fst.card[fed_slot_cursor]
                    order = ["p1", "p2", "p1_partner", "p2_partner"] if bm.mode == "tag" else (["p1"] if bm.mode == "rumble" else ["p1", "p2"])
                    if fed_pick_field in order:
                        fed_pick_field = order[(order.index(fed_pick_field) + 1) % len(order)]
        elif state == "fed_rivalry_new":
            if act == "riv_cancel":
                state = "fed_hub"
            elif act == "riv_confirm":
                menu_press("ok")
            elif act == "riv_kind":
                fed_riv_draft["kind"] = str(pay)
                if pay == "tag" and fed_riv_draft["title_id"] not in (None, "tag"):
                    fed_riv_draft["title_id"] = None
                elif pay == "singles" and fed_riv_draft["title_id"] == "tag":
                    fed_riv_draft["title_id"] = None
            elif act == "riv_title":
                fed_riv_draft["title_id"] = pay
            elif act == "riv_heat":
                fed_riv_draft["heat"] = int(pay)
            elif act == "riv_ppv_step":
                fed_riv_draft["target_ppv_month"] = ((int(fed_riv_draft["target_ppv_month"]) - 1 + int(pay)) % 12) + 1
            elif act == "riv_focus":
                fed_riv_draft["focus"] = str(pay)
            elif act == "riv_pick_legend":
                lid = str(pay)
                f_cur = fed_riv_draft.get("focus", "a1")
                is_tag = fed_riv_draft["kind"] == "tag"
                order = ["a1", "b1", "a2", "b2"] if is_tag else ["a1", "b1"]
                # Swap if already placed in another active slot so rivals never clone
                for fn in order:
                    if fn != f_cur and fed_riv_draft.get(fn) == lid:
                        fed_riv_draft[fn] = fed_riv_draft.get(f_cur)
                        break
                fed_riv_draft[f_cur] = lid
                if f_cur in order:
                    fed_riv_draft["focus"] = order[(order.index(f_cur) + 1) % len(order)]
        elif state == "fed_team_new":
            if act == "team_cancel":
                state = "fed_hub"
            elif act == "team_confirm":
                menu_press("ok")
            elif act == "team_clear_name":
                fed_team_draft["name"] = ""
            elif act == "team_preset_name":
                pi = int(fed_team_draft.get("preset_i", 0)) % len(_TEAM_NAME_PRESETS)
                fed_team_draft["name"] = _TEAM_NAME_PRESETS[pi]
                fed_team_draft["preset_i"] = (pi + 1) % len(_TEAM_NAME_PRESETS)
            elif act == "team_align":
                fed_team_draft["alignment"] = str(pay)
            elif act == "team_focus":
                fed_team_draft["focus"] = str(pay)
            elif act == "team_pick_legend":
                lid = str(pay)
                f_cur = fed_team_draft.get("focus", "m1")
                other = "m2" if f_cur == "m1" else "m1"
                if fed_team_draft.get(other) == lid:
                    fed_team_draft[other] = fed_team_draft.get(f_cur)
                fed_team_draft[f_cur] = lid
                fed_team_draft["focus"] = other
        elif state == "fed_claude":
            fst = fed_store.ensure_active()
            if act == "claude_close":
                state = "fed_hub"
            elif act == "claude_view_card":
                fed_tab = 0
                state = "fed_hub"
            elif act == "claude_clear":
                fed_claude_prompt = ""
            elif act == "claude_paste":
                clip = " ".join(_read_clipboard_text().split())
                if clip:
                    fed_claude_prompt = (fed_claude_prompt + (" " if fed_claude_prompt else "") + clip)[:280]
            elif act == "claude_preset":
                fed_claude_prompt = str(pay)[:280]
            elif act == "claude_send":
                if fed_claude_prompt.strip() and claude_session.available:
                    claude_session.submit(fst, fed_claude_prompt)
        # Career Mode Mouse Dispatch
        if act == "career_back_title":
            state = "main"
        elif act == "career_to_slots":
            state = "career_slots"
        elif act == "career_slot_focus":
            career_slot_cursor = int(pay)
        elif act == "career_slot_resume":
            if career_store.load_slot(int(pay)) is not None:
                career_tab = 0
                state = "career_dilemma" if career_store.state.pending_dilemma else "career_hub"
        elif act == "career_slot_delete":
            career_store.delete_slot(int(pay))
            toast_txt, toast_until = f"SAVE SLOT {int(pay)} DELETED", time.perf_counter() - t0 + 2.0
        elif act == "career_new_caw":
            career_target_slot = int(pay)
            career_caw_draft["slot"] = int(pay)
            career_caw_row = 0
            state = "career_new_caw"
        elif act == "career_new_legend":
            career_target_slot = int(pay)
            career_legend_cursor = 0
            state = "career_new_legend"
        elif act == "caw_row_focus":
            career_caw_row = int(pay)
        elif act == "caw_field_step":
            fk, d_step = pay
            if fk == "archetype":
                archs = list(_C3.ARCHETYPE_TEMPLATES.keys())
                career_caw_draft["archetype"] = archs[(archs.index(career_caw_draft["archetype"]) + d_step) % len(archs)]
            elif fk == "alignment":
                career_caw_draft["alignment"] = "HEEL" if career_caw_draft["alignment"] == "FACE" else "FACE"
            elif fk == "base_legend" and legend_ids:
                bi = legend_ids.index(career_caw_draft["base_legend"]) if career_caw_draft["base_legend"] in legend_ids else 0
                career_caw_draft["base_legend"] = legend_ids[(bi + d_step) % len(legend_ids)]
            elif fk == "finisher" and career_finishers_36:
                fnames = [x[0] for x in career_finishers_36]
                fi = fnames.index(career_caw_draft["finisher"]) if career_caw_draft["finisher"] in fnames else 0
                nxt = career_finishers_36[(fi + d_step) % len(career_finishers_36)]
                career_caw_draft["finisher"], career_caw_draft["finisher_type"] = nxt[0], nxt[1]
            elif fk == "difficulty":
                di = _CHUB.DIFF_OPTIONS.index(career_caw_draft["difficulty"]) if career_caw_draft["difficulty"] in _CHUB.DIFF_OPTIONS else 1
                career_caw_draft["difficulty"] = _CHUB.DIFF_OPTIONS[(di + d_step) % len(_CHUB.DIFF_OPTIONS)]
        elif act == "caw_confirm_start":
            menu_press("ok")
        elif act == "career_legend_pick":
            career_legend_cursor = int(pay)
        elif act == "career_legend_diff":
            career_legend_diff_idx = (career_legend_diff_idx + 1) % len(_CHUB.DIFF_OPTIONS)
        elif act == "career_legend_confirm":
            menu_press("ok")
        elif act == "career_tab":
            career_tab = int(pay) % len(_CHUB.CAREER_TABS)
        elif act == "career_play_match" and career_store.state is not None:
            start_career_match(with_entrance=True)
        elif act == "career_quick_sim" and career_store.state is not None:
            ok_s, res_s = _C3.quick_sim_tv_match(career_store.state)
            if ok_s:
                career_recap = res_s
                career_store.save()
                state = "career_recap"
            else:
                toast_txt, toast_until = str(res_s)[:44], time.perf_counter() - t0 + 2.4
        elif act == "career_mitb_cashin" and career_store.state is not None:
            ok_c, msg_c = _C3.trigger_mitb_cash_in(career_store.state)
            toast_txt, toast_until = msg_c[:44], time.perf_counter() - t0 + 2.6
            if ok_c:
                career_store.save()
                start_career_match(with_entrance=True)
        elif act == "career_weekly_action" and career_store.state is not None:
            ok_w, msg_w, ang_w = _C3.perform_weekly_action(career_store.state, str(pay))
            toast_txt, toast_until = msg_w[:44], time.perf_counter() - t0 + 2.8
            if ok_w:
                career_store.save()
                if ang_w is not None and not pure_2d:
                    career_angle = ang_w
                    career_angle_next = "career_hub"
                    state = "career_angle"
        elif act == "career_upgrade_attr" and career_store.state is not None:
            _, msg_u = _C3.upgrade_attribute(career_store.state, str(pay))
            career_store.save()
            toast_txt, toast_until = msg_u[:44], time.perf_counter() - t0 + 2.2
        elif act == "career_toggle_perk" and career_store.state is not None:
            _, msg_p = _C3.toggle_or_buy_perk(career_store.state, str(pay))
            career_store.save()
            toast_txt, toast_until = msg_p[:44], time.perf_counter() - t0 + 2.2
        elif act == "career_hire_manager" and career_store.state is not None:
            _, msg_m = _C3.hire_or_select_manager(career_store.state, str(pay))
            career_store.save()
            toast_txt, toast_until = msg_m[:44], time.perf_counter() - t0 + 2.2
        elif act == "career_cycle_finisher" and career_store.state is not None and career_finishers_36:
            fnames = [x[0] for x in career_finishers_36]
            fi = fnames.index(career_store.state.finisher) if career_store.state.finisher in fnames else 0
            nxt = career_finishers_36[(fi + int(pay)) % len(career_finishers_36)]
            _, msg_f = _C3.set_career_finisher(career_store.state, nxt[0], nxt[1])
            career_store.save()
            toast_txt, toast_until = msg_f[:44], time.perf_counter() - t0 + 2.2
        elif act == "career_challenge_title" and career_store.state is not None:
            ok_ch, msg_ch = _C3.challenge_for_title(career_store.state, str(pay))
            toast_txt, toast_until = msg_ch[:44], time.perf_counter() - t0 + 2.6
            if ok_ch:
                career_store.save()
                career_tab = 0
        elif act == "career_induct_hof" and career_store.state is not None:
            ok_h, msg_h = _C3.induct_into_hall_of_fame(career_store.state)
            toast_txt, toast_until = msg_h[:44], time.perf_counter() - t0 + 3.2
            if ok_h:
                career_store.save()
        elif act == "career_dilemma_choice" and career_store.state is not None:
            hl = _C3.resolve_dilemma(career_store.state, int(pay))
            career_store.save()
            toast_txt, toast_until = hl[:44], time.perf_counter() - t0 + 3.0
            state = "career_hub"
        elif act == "career_recap_continue":
            career_recap = None
            state = "career_dilemma" if (career_store.state is not None and career_store.state.pending_dilemma) else "career_hub"
        return None

    def _finish_ladder_post_match(rematch: bool):
        nonlocal state, hub_cursor
        run_obj = store.active_run
        if run_obj is None:
            state = "main"
            return
        code = str((ladder_outcome or {}).get("outcome", ""))
        if rematch and code == "LOSS_RETRY":
            start_ladder_bout(with_entrance=False)
            return
        hub_cursor = 0
        if code in ("NEW_CHAMPION", "TITLE_RETAINED", "TITLE_LOST") or run_obj.is_champion or run_obj.reign_ended:
            state = "ladder_champ"
        else:
            state = "ladder_hub"

    KEYMAP = {
        pygame.K_LEFT: "left", pygame.K_a: "left", pygame.K_RIGHT: "right", pygame.K_d: "right",
        pygame.K_UP: "up", pygame.K_w: "up", pygame.K_DOWN: "down", pygame.K_s: "down",
        pygame.K_RETURN: "ok", pygame.K_KP_ENTER: "ok", pygame.K_SPACE: "ok",
        pygame.K_ESCAPE: "back", pygame.K_r: "resume",
    }
    running = True
    orbit = 0.0
    smoke_ticks = 0
    smoke_rendered = False
    import audio3d as _A3m
    _flog = os.environ.get("FPSPW_FRAME_LOG")      # WRC14.2: each frame's work in ms (tools/live_fps.py)
    _flog_rows, _fw0, _fstate = [], None, None
    while running:
        dt = clock.tick(60 if pure_2d else 144) / 1000.0
        _fw0, _fstate = time.perf_counter(), state
        now = time.perf_counter() - t0
        _is_vic = bool(state == "match" and sim is not None and getattr(getattr(sim, "match", None), "is_victory", False))
        _A3m.music(_A3m.music_scene_for(state, is_victory=_is_vic))  # S4: menu / entrance / victory music
        events = pygame.event.get()
        while script and script[0][0] <= frame:
            _, key = script.pop(0)
            events.append(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode="", scancode=0))
        bot_shot = None
        if bot is not None:
            for act in (bot(frame, state, sim, locals()) or ()):
                if act == "quit":
                    running = False
                elif isinstance(act, tuple) and act and act[0] == "shot":
                    bot_shot = act[1]
                elif isinstance(act, tuple) and act and act[0] == "state":
                    state = act[1]        # tests only: e.g. after the bot calls new_match for a mode no menu offers
                elif isinstance(act, tuple) and act and act[0] == "hold":
                    bot_held = frozenset(act[1])   # WRC11 gate: keys the bot holds down (movement)
                elif isinstance(act, tuple) and act and act[0] == "pad":
                    pad = act[1]          # WRC11 gate: a virtual controller (polled like a real one)
                elif isinstance(act, tuple) and act and act[0] == "joy":
                    events.append(pygame.event.Event(pygame.JOYBUTTONDOWN, button=int(act[1]), joy=0, instance_id=0))
                elif isinstance(act, tuple) and act and act[0] == "hat":
                    events.append(pygame.event.Event(pygame.JOYHATMOTION, value=(int(act[1]), int(act[2])), hat=0,
                                                     joy=0, instance_id=0))
                elif isinstance(act, tuple) and act and act[0] == "text":     # WRC13: type a name
                    for ch in str(act[1]):
                        events.append(pygame.event.Event(pygame.KEYDOWN, key=ord(ch.lower()) if ch.isalnum() else pygame.K_SPACE,
                                                         mod=0, unicode=ch, scancode=0))
                elif isinstance(act, tuple) and act and act[0] == "click":
                    events.append(pygame.event.Event(pygame.MOUSEMOTION, pos=(act[1], act[2]), rel=(0, 0), buttons=(0, 0, 0)))
                    events.append(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(act[1], act[2]), button=1))
                else:
                    events.append(pygame.event.Event(pygame.KEYDOWN, key=act, mod=0, unicode="", scancode=0))
        presses = []
        mouse_clicks = []
        in_live_scene = state in ("match", "entrance", "career_angle")
        try:                                     # WRC11.2: the pointer shows on the pause menu and the results
            pygame.mouse.set_visible(not in_live_scene or paused
                                     or (state == "match" and over_t is not None))
        except Exception:
            pass
        win_sz = pygame.display.get_surface().get_size() if pygame.display.get_surface() is not None else SIZE
        from ui_mouse import screen_to_logical
        if pad is None and frame % 60 == 0 and pygame.joystick.get_count() > 0:
            pad = pygame.joystick.Joystick(0)
            if not pad.get_init():
                pad.init()
            toast_txt, toast_until = f"CONTROLLER CONNECTED: {pad.get_name()[:24]}", now + 2.5
        if state == "roster":                     # WRC13.2: the roster editor types names, so raw events
            rest = []
            for ev in events:
                if ev.type in (pygame.KEYDOWN, pygame.JOYBUTTONDOWN, pygame.JOYHATMOTION):
                    if roster_screen.handle_event(ev) == "back":
                        state = "main"
                        _roster_changed()
                        break
                else:
                    rest.append(ev)
            events = rest
        if state == "controls":                   # WRC11.1: the remap screen needs the raw key / button
            rest = []
            for ev in events:
                if ev.type in (pygame.KEYDOWN, pygame.JOYBUTTONDOWN, pygame.JOYHATMOTION):
                    if controls_screen.handle_event(ev) == "back":
                        state = "settings"
                        break
                else:
                    rest.append(ev)
            events = rest
        for ev in events:
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.VIDEORESIZE:
                nw, nh = max(640, int(ev.w)), max(360, int(ev.h))
                if pure_2d:
                    screen = pygame.display.set_mode((nw, nh), pygame.RESIZABLE)
                else:
                    pygame.display.set_mode((nw, nh), pygame.OPENGL | pygame.DOUBLEBUF | pygame.RESIZABLE)
                    try:
                        nw, nh = pygame.display.get_window_size()     # the OS may clamp it (WRC14)
                    except Exception:
                        pass
                    if r is not None:
                        r.resize((nw, nh))
                win_sz = (nw, nh)
            elif ev.type == pygame.JOYDEVICEADDED:
                j = pygame.joystick.Joystick(ev.device_index)
                if not j.get_init():
                    j.init()
                if pad is None:
                    pad = j
                    toast_txt, toast_until = f"CONTROLLER CONNECTED: {j.get_name()[:24]}", now + 2.5
            elif ev.type == pygame.JOYDEVICEREMOVED:
                if pad is not None and pad.get_instance_id() == ev.instance_id:
                    pad = None
                    if pygame.joystick.get_count() > 0:
                        pad = pygame.joystick.Joystick(0)
                        if not pad.get_init():
                            pad.init()
                    toast_txt, toast_until = (
                        f"CONTROLLER SWITCHED: {pad.get_name()[:24]}" if pad is not None else "CONTROLLER DISCONNECTED"
                    ), now + 2.5
            elif ev.type == pygame.KEYDOWN and (ev.key == pygame.K_F9 or (
                    ev.key in (pygame.K_MINUS, pygame.K_KP_MINUS, pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS)
                    and state not in ("fed_claude", "fed_team_new")
                    and not (state == "fed_hub" and fed_tab == 5 and fed_settings_focus in ("fed_name", "weekly_show")))):
                import audio3d as _A3              # S1: volume / mute, saved with the 2D game's
                _msg = _A3.handle_key(ev.key, sfx)
                if _msg:
                    toast_txt, toast_until = _msg, now + 1.6
            elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_F5 and not in_live_scene \
                    and not str(state).startswith(("fed", "ladder")):
                import difficulty3d as _D3        # menus: F5 cycles the exhibition difficulty
                _D3.save(_D3.cycle(_D3.saved()))
            elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_F8 and not in_live_scene \
                    and not str(state).startswith(("fed", "ladder")):
                ex_control_mode = _cycle_ctrl(ex_control_mode, 1)
                menu.control_label = _CTRL_LABELS[ex_control_mode]
                toast_txt, toast_until = f"CONTROL MODE: {_CTRL_LABELS[ex_control_mode]}", now + 2.4
            elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_F10 and not in_live_scene \
                    and state == "type":
                ex_rumble_size_idx = (ex_rumble_size_idx + 1) % len(_RUMBLE_SIZES)
                menu.rumble_size = _RUMBLE_SIZES[ex_rumble_size_idx]
                toast_txt, toast_until = f"ROYAL RUMBLE SIZE: {_RUMBLE_SIZES[ex_rumble_size_idx]}-MAN", now + 2.4
            elif ev.type == pygame.MOUSEMOTION and (not in_live_scene or paused):
                mouse_pos = screen_to_logical(ev.pos[0], ev.pos[1], win_sz, SIZE)
            elif ev.type == pygame.MOUSEBUTTONDOWN and not in_live_scene:
                mouse_pos = screen_to_logical(ev.pos[0], ev.pos[1], win_sz, SIZE)
                mouse_clicks.append((mouse_pos[0], mouse_pos[1], ev.button))
            elif ev.type == pygame.TEXTINPUT and state == "career_new_caw" and career_caw_row == 0:
                txt = "".join(ch for ch in str(getattr(ev, "text", "")) if 32 <= ord(ch) <= 126).upper()
                if txt:
                    career_caw_draft["name"] = (str(career_caw_draft.get("name", "")) + txt)[:18]
            elif ev.type == pygame.TEXTINPUT and state == "fed_claude":
                if claude_session.status != "running":
                    txt = "".join(ch for ch in str(getattr(ev, "text", "")) if 32 <= ord(ch) <= 126)
                    if txt:
                        fed_claude_prompt = (fed_claude_prompt + txt)[:280]
            elif ev.type == pygame.TEXTINPUT and state == "fed_team_new":
                txt = "".join(ch for ch in str(getattr(ev, "text", "")) if 32 <= ord(ch) <= 126)
                if txt:
                    fed_team_draft["name"] = (str(fed_team_draft.get("name", "")) + txt)[:24]
            elif ev.type == pygame.TEXTINPUT and state == "fed_hub" and fed_tab == 5 and fed_settings_focus in ("fed_name", "weekly_show"):
                txt = "".join(ch for ch in str(getattr(ev, "text", "")) if 32 <= ord(ch) <= 126).upper()
                if txt:
                    fst_t = fed_store.ensure_active()
                    if fed_settings_focus == "fed_name":
                        fst_t.fed_name = (fst_t.fed_name + txt)[:28]
                    else:
                        fst_t.weekly_show_name = (fst_t.weekly_show_name + txt)[:28]
                    fed_store.save()
            elif ev.type == pygame.KEYDOWN and not in_live_scene:
                if state == "career_new_caw" and career_caw_row == 0:
                    if ev.key == pygame.K_BACKSPACE:
                        career_caw_draft["name"] = str(career_caw_draft.get("name", ""))[:-1]
                    elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        presses.append("ok")
                    elif ev.key == pygame.K_ESCAPE:
                        presses.append("back")
                    elif ev.key in (pygame.K_UP, pygame.K_DOWN):
                        presses.append("up" if ev.key == pygame.K_UP else "down")
                elif state == "career_hub" and ev.key == pygame.K_TAB:
                    career_tab = (career_tab + 1) % len(_CHUB.CAREER_TABS)
                elif state == "career_new_legend" and ev.key == pygame.K_d:
                    career_legend_diff_idx = (career_legend_diff_idx + 1) % len(_CHUB.DIFF_OPTIONS)
                elif state == "fed_claude":
                    if ev.key == pygame.K_v and (ev.mod & pygame.KMOD_CTRL) and claude_session.status != "running":
                        clip = " ".join(_read_clipboard_text().split())
                        if clip:
                            fed_claude_prompt = (fed_claude_prompt + (" " if fed_claude_prompt else "") + clip)[:280]
                    elif ev.key == pygame.K_BACKSPACE and claude_session.status != "running":
                        fed_claude_prompt = fed_claude_prompt[:-1]
                    elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        presses.append("ok")
                    elif ev.key == pygame.K_ESCAPE:
                        presses.append("back")
                elif state == "fed_team_new":
                    if ev.key == pygame.K_BACKSPACE:
                        fed_team_draft["name"] = str(fed_team_draft.get("name", ""))[:-1]
                    elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        presses.append("ok")
                    elif ev.key == pygame.K_ESCAPE:
                        presses.append("back")
                elif state == "fed_hub" and fed_tab == 5 and fed_settings_focus in ("fed_name", "weekly_show"):
                    fst_t = fed_store.ensure_active()
                    if ev.key == pygame.K_BACKSPACE:
                        if fed_settings_focus == "fed_name":
                            fst_t.fed_name = fst_t.fed_name[:-1]
                        else:
                            fst_t.weekly_show_name = fst_t.weekly_show_name[:-1]
                        fed_store.save()
                    elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_ESCAPE):
                        if not fst_t.fed_name.strip():
                            fst_t.fed_name = "EMPIRE SPORTS PRO WRESTLING"
                        if not fst_t.weekly_show_name.strip():
                            fst_t.weekly_show_name = FED.WEEKLY_SHOW_NAME
                        fed_store.save()
                        fed_settings_focus = ""
                elif state == "fed_hub" and ev.key in (
                    pygame.K_e, pygame.K_s, pygame.K_p, pygame.K_w, pygame.K_a, pygame.K_n,
                    pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5, pygame.K_6, pygame.K_7,
                    pygame.K_r, pygame.K_t, pygame.K_c,
                ):
                    fed_key_map = {
                        pygame.K_e: "fed_edit",
                        pygame.K_s: "fed_sim",
                        pygame.K_p: "fed_play2",
                        pygame.K_w: "fed_watch",
                        pygame.K_a: "fed_autobook",
                        pygame.K_n: "fed_new",
                        pygame.K_1: "fed_tab_0",
                        pygame.K_2: "fed_tab_1",
                        pygame.K_3: "fed_tab_2",
                        pygame.K_4: "fed_tab_3",
                        pygame.K_5: "fed_tab_4",
                        pygame.K_6: "fed_tab_5",
                        pygame.K_7: "fed_tab_6",
                        pygame.K_r: "fed_new_rivalry",
                        pygame.K_t: "fed_new_team",
                        pygame.K_c: "fed_claude",
                    }
                    presses.append(fed_key_map[ev.key])
                elif ev.key in KEYMAP:
                    presses.append(KEYMAP[ev.key])
            elif ev.type == pygame.JOYBUTTONDOWN and not in_live_scene:
                presses.append({
                    0: "ok",
                    1: "back",
                    2: "menu_x",
                    3: "menu_y",
                    4: "menu_lb",
                    5: "menu_rb",
                    6: "back",
                    7: "ok",
                }.get(ev.button, ""))
            elif ev.type == pygame.JOYHATMOTION and not in_live_scene and ev.value[0]:
                presses.append("left" if ev.value[0] < 0 else "right")
            elif ev.type == pygame.JOYHATMOTION and not in_live_scene and ev.value[1]:
                presses.append("up" if ev.value[1] > 0 else "down")
        was_live = in_live_scene
        # AAA-5: Left-stick menu navigation with repeat debounce + LT/RT Federation tab switching
        if not in_live_scene and pad is not None:
            for sp_k in stick_rep.poll(pad, dt):
                if sp_k == "tab_prev" and state == "fed_hub":
                    fed_tab = (fed_tab - 1) % 7
                elif sp_k == "tab_next" and state == "fed_hub":
                    fed_tab = (fed_tab + 1) % 7
                elif sp_k == "tab_prev" and state == "career_hub":
                    career_tab = (career_tab - 1) % len(_CHUB.CAREER_TABS)
                elif sp_k == "tab_next" and state == "career_hub":
                    career_tab = (career_tab + 1) % len(_CHUB.CAREER_TABS)
                elif sp_k in ("left", "right", "up", "down"):
                    presses.append(sp_k)
        for kind in presses:
            if kind in ("left", "right", "up", "down"):
                _A3m.play_ui("move")
            elif kind == "ok":
                _A3m.play_ui("confirm")
            elif kind == "back":
                _A3m.play_ui("cancel")
            if menu_press(kind) == "quit":
                running = False
        for lx, ly, btn in mouse_clicks:
            if handle_mouse_click(lx, ly, btn) == "quit":
                running = False
        if state in ("match", "entrance") and not was_live:
            events = []                      # the press that started the bout does not skip entrance or fire a move

        if state in ("fed_hub", "fed_edit", "fed_rivalry_new", "fed_team_new", "fed_claude") and fed_store.state is not None:
            cb_res = claude_session.poll_apply(fed_store.state)
            if cb_res is not None:
                fed_store.save()
                n_ch = len(cb_res.get("changes") or [])
                fed_toast = f"CLAUDE AI BOOKED {n_ch} CHANGE(S)!  {cb_res.get('booker_note', '')[:56]}"
                fed_toast_until = now + 4.5

        overlay.fill((0, 0, 0, 0))
        if state in ("main", "select", "type", "tag_partners", "ring", "ladder_select", "ladder_hub", "ladder_champ",
                     "fed_hub", "fed_edit", "fed_rivalry_new", "fed_team_new", "fed_claude",
                     "career_slots", "career_new_caw", "career_new_legend", "career_hub", "career_dilemma", "career_recap",
                     "settings", "controls", "roster"):
            from render3d.ring_themes import RING_THEMES
            orbit += dt * 6.0
            active_ring_id = None
            if state == "ring":
                active_ring_id = RING_THEMES[ring_cursor % len(RING_THEMES)]["id"]
            elif state in ("fed_hub", "fed_edit", "fed_rivalry_new", "fed_team_new", "fed_claude") and fed_store.state is not None:
                active_ring_id = fed_store.state.ring_theme
            is_ladder_ring = state == "ring" and ring_return_state in ("ladder_hub", "ladder_champ")
            ladder_bout = store.active_run.current_bout() if (store.active_run is not None) else None
            show_cage = (
                (state == "type" and MATCH_TYPES[type_cursor][3] in ("cage", "hiac"))
                or (state == "ring" and not is_ladder_ring and match_mode in ("cage", "hiac"))
                or (is_ladder_ring and (ladder_bout or {}).get("mode") in ("cage", "hiac"))
                or (
                    state in ("ladder_hub", "ladder_champ")
                    and (ladder_bout or {}).get("mode") in ("cage", "hiac")
                )
            )
            show_hiac = (
                (state == "type" and MATCH_TYPES[type_cursor][3] == "hiac")
                or (state == "ring" and not is_ladder_ring and match_mode == "hiac")
            )
            show_table = (
                (state == "type" and MATCH_TYPES[type_cursor][3] == "tables")
                or (state == "ring" and not is_ladder_ring and match_mode == "tables")
            )
            if pure_2d:
                if state == "ring":
                    if active_ring_id is not None:
                        r2d.set_theme(active_ring_id)
                    cage_bg = "hiac" if show_hiac else ("cage" if show_cage else "")
                    r2d.render_menu_bg(screen, dt, cage_mode=cage_bg, show_table=show_table)
                else:
                    r2d.render_menu_bg_lite(screen)
            else:
                if active_ring_id is not None:
                    r.set_ring_theme(active_ring_id)
                if state == "ring":
                    cam = Camera(target=(0.0, 0.0, arena.MAT_H + 6.0), azimuth_deg=-48.0 + orbit * 0.6,
                                 elevation_deg=28.0, half_height=136.0)
                else:
                    cam = Camera(target=(0.0, 0.0, arena.MAT_H + 30.0), azimuth_deg=-62.0 + orbit, half_height=170.0)
                r.update(dt)
                preview_props = [("table", 34.0, 28.0, arena.MAT_H, 0.25, False)] if show_table else []
                r.render(cam, [], target=ctx.screen, cage=show_cage, props=preview_props)
            if state == "main":
                menu.draw_title(overlay, now, main_cursor, store=store, fed_store=fed_store, career_store=career_store, mouse_pos=mouse_pos)
            elif state == "settings":
                settings_screen.draw(overlay, now, mouse_pos=mouse_pos)
            elif state == "controls":
                controls_screen.draw(overlay, now, mouse_pos=mouse_pos)
            elif state == "roster":
                roster_screen.draw(overlay, now, mouse_pos=mouse_pos)
            elif state == "select":
                menu.draw_select(overlay, now, cursor, p1_pick, step, mouse_pos=mouse_pos)
            elif state == "type":
                menu.draw_type(overlay, now, type_cursor, legends[p1_pick]["id"], legends[cursor]["id"],
                               mouse_pos=mouse_pos, custom_rules=ex_custom_rules)
            elif state == "tag_partners":
                menu.draw_tag_partners(overlay, now, tag_cursor, p1_pick, cursor, p1_partner_pick, tag_step, mouse_pos=mouse_pos)
            elif state == "ring":
                if is_ladder_ring and store.active_run is not None and ladder_bout is not None:
                    mlbl = "STEEL CAGE" if ladder_bout["mode"] == "cage" else ("WWF TITLE MATCH" if ladder_bout.get("is_title") else "SINGLES")
                    menu.draw_ring(
                        overlay, now, ring_cursor, store.active_run.player_id, ladder_bout["opp_id"],
                        mode_label=mlbl,
                        header_title="SELECT RING",
                        header_sub=f"{ladder_bout['event']}  \u2022  CHOOSE PROMOTION RING",
                        mouse_pos=mouse_pos,
                    )
                else:
                    mlbl = MATCH_TYPE_LABELS.get(match_mode, "REGULAR MATCH")
                    menu.draw_ring(
                        overlay, now, ring_cursor, legends[p1_pick]["id"], legends[cursor]["id"],
                        mode_label=mlbl,
                        header_title="EXHIBITION SETUP",
                        header_sub="STEP 3 OF 3  \u2022  SELECT RING",
                        mouse_pos=mouse_pos,
                    )
            elif state == "ladder_select":
                menu.draw_ladder_select(overlay, now, cursor, store, mouse_pos=mouse_pos)
            elif state == "ladder_hub":
                menu.draw_ladder_hub(overlay, now, store.active_run, hub_cursor, mouse_pos=mouse_pos)
            elif state == "ladder_champ":
                menu.draw_ladder_champion(overlay, now, store.active_run, store, hub_cursor, mouse_pos=mouse_pos)
            elif state == "fed_hub":
                menu.draw_fed_hub(overlay, now, fed_store.ensure_active(), fed_slot_cursor,
                                  toast=fed_toast if now < fed_toast_until else "",
                                  tab=fed_tab, mouse_pos=mouse_pos,
                                  roster_subtab=fed_roster_sub, sel_lid=fed_sel_lid,
                                  almanac_month=fed_almanac_month, fed_store=fed_store,
                                  settings_focus=fed_settings_focus, wizard_draft=fed_wiz_draft)
            elif state == "fed_edit":
                menu.draw_fed_edit(overlay, now, fed_store.ensure_active(), fed_slot_cursor, fed_edit_cursor,
                                   mouse_pos=mouse_pos, pick_field=fed_pick_field)
            elif state == "fed_rivalry_new":
                menu.draw_fed_rivalry_new(overlay, now, fed_store.ensure_active(), fed_riv_draft, mouse_pos=mouse_pos)
            elif state == "fed_team_new":
                menu.draw_fed_team_new(overlay, now, fed_store.ensure_active(), fed_team_draft, mouse_pos=mouse_pos)
            elif state == "fed_claude":
                menu.draw_fed_claude(overlay, now, fed_store.ensure_active(), claude_session, fed_claude_prompt, mouse_pos=mouse_pos)
            elif state == "career_slots":
                _CHUB.draw_career_slots(menu, overlay, now, career_store, career_slot_cursor, mouse_pos=mouse_pos)
            elif state == "career_new_caw":
                _CHUB.draw_career_new_caw(menu, overlay, now, career_caw_draft, career_caw_row, mouse_pos=mouse_pos)
            elif state == "career_new_legend":
                _CHUB.draw_career_new_legend(menu, overlay, now, career_target_slot, career_legend_cursor, career_legend_diff_idx, mouse_pos=mouse_pos)
            elif state == "career_hub" and career_store.state is not None:
                _CHUB.draw_career_hub(menu, overlay, now, career_store.state, career_tab, career_sub_cursor, mouse_pos=mouse_pos)
            elif state == "career_dilemma" and career_store.state is not None:
                _CHUB.draw_career_dilemma(menu, overlay, now, career_store.state, mouse_pos=mouse_pos)
            elif state == "career_recap" and career_store.state is not None and career_recap is not None:
                _CHUB.draw_career_recap(menu, overlay, now, career_store.state, career_recap, mouse_pos=mouse_pos)
            if toast_txt and now < toast_until and str(state).startswith("career"):
                from render3d import studio_ui as _UIc
                tr_c = pygame.Rect(SIZE[0] // 2 - 210, 12, 420, 32)   # in the header band, clear of the tabs (WRC3)
                _UIc.panel(overlay, tr_c, alpha=232, radius=8, edge=_UIc.GOLD, top_rule=_UIc.GOLD)
                _UIc.text(overlay, tr_c.centerx, tr_c.centery, toast_txt[:52], 14, _UIc.GOLD, "ExtraBold", anchor="center")
        elif state == "career_angle" and career_angle is not None:
            for ev in events:
                if (ev.type == pygame.KEYDOWN and ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_ESCAPE)) or (
                    ev.type == pygame.JOYBUTTONDOWN and ev.button in (0, 1, 7)
                ):
                    career_angle.skip()
            step_dt = min(dt, 0.05)
            career_angle.update(step_dt)
            if not pure_2d:
                r.update(step_dt)
                r.house_light = 0.56
                live_ang = career_angle.build_live_items()
                r.render(career_angle.cam, [], target=ctx.screen, cage=False, props=[], live=live_ang)
            career_angle.draw_overlay(overlay)
            if career_angle.done:
                career_angle = None
                state = career_angle_next
        elif state == "entrance" and entrance is not None and sim is not None:
            from render3d import hud3d, studio_ui as UI
            for ev in events:
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_F2:
                    zoom_preset = _CAM.save_zoom(director.cycle_zoom())
                    entrance.target_half_h = float(director.cam.half_height)
                    toast_txt, toast_until = f"CAMERA ZOOM: {zoom_preset}", now + 2.2
                elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_F3:
                    if pure_2d:
                        toast_txt, toast_until = "VISUAL STYLE: WRESTLEFEST 2D HD", now + 2.2
                    else:
                        r.cycle_visual_style()
                        toast_txt, toast_until = f"VISUAL STYLE: {r.visual_style_label}", now + 2.2
                elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_F6:
                    if pure_2d:
                        toast_txt, toast_until = "RENDER MODE: PURE 2D HD ARCADE", now + 2.2
                    elif not _hd2d_available():
                        toast_txt, toast_until = "HYBRID HD-2D IS NOT IN THIS BUILD", now + 2.2
                    elif os.environ.get("FPSPW_HYBRID_HD2D_ONLY") != "1":
                        use_hybrid_hd2d = not use_hybrid_hd2d
                        toast_txt, toast_until = f"RENDER MODE: {'HYBRID HD-2D' if use_hybrid_hd2d else 'LIVE 3D'}", now + 2.2
                elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_F4:
                    import feel_profile as _FP       # CLASSIC (2D pace) <-> METHODICAL; used from the next match
                    _feel = _FP.save(_FP.METHODICAL if _FP.saved() == _FP.CLASSIC else _FP.CLASSIC)
                    toast_txt, toast_until = f"GAME FEEL: {_feel} (FROM THE NEXT MATCH)", now + 3.0
                elif ev.type == pygame.KEYDOWN and ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                    entrance.skip_current(sfx)
                elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                    entrance.skip_all(sfx)
                elif ev.type == pygame.JOYBUTTONDOWN and ev.button in (0, 7):
                    entrance.skip_current(sfx)
                elif ev.type == pygame.JOYBUTTONDOWN and ev.button in (1, 6):
                    entrance.skip_all(sfx)
            step_dt = min(dt, 0.05)
            if pure_2d:
                entrance.update(step_dt, sfx=sfx, ropes=None)
                cage_mode_2d = (
                    "hiac" if str(getattr(sim, "match_mode", "")) == "HELL IN A CELL"
                    else ("cage" if getattr(sim, "cage_enabled", False) else "")
                )
                r2d.render_entrance(screen, entrance, sim, step_dt, cage_mode=cage_mode_2d)
            else:
                entrance.update(step_dt, sfx=sfx, ropes=r.ropes)
                r.update(step_dt)
                r.excite = entrance.excite
                r.house_light = 0.50
                cage, props = SB.scene_props(sim)
                ent_belts = entrance.belt_props() if hasattr(entrance, "belt_props") else []
                if ent_belts:
                    props = list(props or ()) + ent_belts
                is_rumble = str(getattr(sim, "match_mode", "")) == "ROYAL RUMBLE"
                live_ent = entrance.build_live_items(ropes=r.ropes, include_referee=(not is_rumble))
                has_live_ref = any(it.get("legend") == "referee" for it in live_ent)
                acts = [] if (has_live_ref or is_rumble) else ([SB.ref_actor(sim)] if SB.ref_actor(sim) is not None else [])
                r.render(entrance.cam, acts, target=ctx.screen, cage=cage, props=props, live=live_ent)
            hud3d.draw_entrance(overlay, entrance, now, ladder_banner=ladder_banner if (in_ladder_match or in_fed_match) else None)
            import present_voice as _PV          # WRC9.2: the ring announcer introduces them
            _PV.tick(sim, sfx, step_dt, commentary=commentary_enabled, title=bool(ladder_banner and ladder_banner[2]),
                     in_match=False)
            _PV.draw(overlay, sim)
            if toast_txt and now < toast_until:
                tr = pygame.Rect(SIZE[0] // 2 - 170, 76, 340, 34)
                UI.panel(overlay, tr, alpha=220, radius=8, edge=UI.GOLD, top_rule=UI.GOLD)
                UI.text(overlay, tr.centerx, tr.centery, toast_txt, 16, UI.GOLD, "ExtraBold", anchor="center")
            if entrance.done:
                import prototype as _PR
                _PR.LIVE_CROWD_AUDIO = True
                _PR.set_live_crowd_bed(sfx, True)
                director.snap(SB.focus_points(sim))
                acc = 0.0
                state = "match"
        else:
            binds = sim.bindings
            keys = pygame.key.get_pressed()
            if bot_held:
                keys = _HeldKeys(keys, bot_held)
            kx = (1.0 if (keys[pygame.K_d] or keys[pygame.K_RIGHT]) else 0.0) - (1.0 if (keys[pygame.K_a] or keys[pygame.K_LEFT]) else 0.0)
            ky = (1.0 if (keys[pygame.K_s] or keys[pygame.K_DOWN]) else 0.0) - (1.0 if (keys[pygame.K_w] or keys[pygame.K_UP]) else 0.0)
            pad_guard = False
            if pad is not None:
                px, py, pad_guard = read_gamepad_axes_clean(pad, binds.deadzone)
                if abs(px) + abs(py) > abs(kx) + abs(ky):
                    kx, ky = px, py
            if pure_2d:
                # Rotate stick subtly to align with the heroic diagonal broadcast camera angle
                _ang = math.radians(r2d.arena.azimuth_deg + 90.0)
                _ca, _sa = math.cos(_ang), math.sin(_ang)
                mx = kx * _ca + ky * _sa
                my = -kx * _sa + ky * _ca
            else:
                mx, my = SB.stick_to_sim(kx, ky, director.cam)
            guard = binds.is_guard_held(keys, "P1") or pad_guard
            leave_now = False
            prev_paused = paused
            if paused:
                # ---- pause menu: the match is frozen; nothing reaches the wrestlers ----
                import difficulty3d as _D3
                import feel_profile as _FP
                free_play = not (in_ladder_match or in_fed_match)
                items = ["resume", "movelist", "replay", "difficulty"] + (
                    ["dial:" + d for d in _D3.DIALS] if _D3.label(sim) == _D3.CUSTOM else []) + [
                    "feel", "camera"] + (["restart"] if free_play else []) + ["quit"]
                pause_cursor %= len(items)
                p_events, events = events, []
                for ev in p_events:
                    if pause_movelist:
                        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                            mp = screen_to_logical(ev.pos[0], ev.pos[1], win_sz, SIZE)
                            hz_p = menu.hits.hit(mp[0], mp[1])
                            if hz_p is not None and hz_p.action == "pause_movelist_close":
                                pause_movelist = False
                            continue
                        if (ev.type == pygame.KEYDOWN and ev.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_BACKSPACE, pygame.K_p)) or (
                            ev.type == pygame.JOYBUTTONDOWN and ev.button in (0, 1, 7)
                        ):
                            pause_movelist = False
                        continue
                    nav = adj = 0
                    go = False
                    if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                        mp = screen_to_logical(ev.pos[0], ev.pos[1], win_sz, SIZE)
                        hz_p = menu.hits.hit(mp[0], mp[1])
                        if hz_p is not None and hz_p.action == "pause_row":
                            pause_cursor = int(hz_p.payload)
                            go = True
                    elif ev.type == pygame.KEYDOWN:
                        if ev.key in (pygame.K_ESCAPE, pygame.K_p):
                            paused = False
                        elif ev.key in (pygame.K_UP, pygame.K_w):
                            nav = -1
                        elif ev.key in (pygame.K_DOWN, pygame.K_s):
                            nav = 1
                        elif ev.key in (pygame.K_LEFT, pygame.K_a):
                            adj = -1
                        elif ev.key in (pygame.K_RIGHT, pygame.K_d):
                            adj = 1
                        elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                            go = True
                    elif ev.type == pygame.JOYBUTTONDOWN:
                        if ev.button in (1, 7):
                            paused = False
                        elif ev.button == 0:
                            go = True
                    elif ev.type == pygame.JOYHATMOTION:
                        nav, adj = -int(ev.value[1]), int(ev.value[0])
                    if nav:
                        pause_cursor = (pause_cursor + nav) % len(items)
                    it_p = items[pause_cursor]
                    if go and (it_p in ("difficulty", "feel", "camera") or it_p.startswith("dial:")):
                        adj = 1
                    if adj and it_p == "difficulty":
                        if free_play:
                            _D3.apply(sim, _D3.save(_D3.cycle(_D3.label(sim), adj)))
                    elif adj and it_p.startswith("dial:"):
                        if free_play:
                            _D3.adjust_dial(it_p[5:], adj)
                            _D3.apply(sim, _D3.CUSTOM)
                    elif adj and it_p == "feel":
                        _FP.save(_FP.METHODICAL if _FP.saved() == _FP.CLASSIC else _FP.CLASSIC)
                    elif adj and it_p == "camera":
                        zoom_preset = _CAM.save_zoom(director.cycle_zoom())
                    elif go and it_p == "resume":
                        paused = False
                        pause_movelist = False
                    elif go and it_p == "movelist":
                        pause_movelist = True
                    elif go and it_p == "replay" and not pure_2d:
                        if replay3d.open_menu():          # WRC9.4: back to the match when it closes
                            paused = False
                    elif go and it_p == "restart":
                        paused = False
                        if match_mode == "tag" and len(sim.wrestlers) >= 4:
                            new_match(sim.wrestlers[0].roster_id, sim.wrestlers[2].roster_id, mode="tag",
                                      with_entrance=False,
                                      p1_partner=sim.wrestlers[1].roster_id, p2_partner=sim.wrestlers[3].roster_id)
                        else:
                            new_match(sim.wrestlers[0].roster_id, sim.wrestlers[1].roster_id, mode=match_mode,
                                      with_entrance=False)
                        break
                    elif go and it_p == "quit":
                        paused = False
                        leave_now = True
                        break
            if over_t is not None and now - over_t > 1.5:
                # WRC11.2: the results screen's buttons: a click is its key (OK = Enter, BACK = Esc)
                conv = []
                for ev in events:
                    if ev.type == pygame.MOUSEBUTTONDOWN and getattr(ev, "button", 0) == 1:
                        lp = screen_to_logical(ev.pos[0], ev.pos[1], win_sz, SIZE)
                        hz_a = menu.hits.hit(lp[0], lp[1])
                        if hz_a is not None and hz_a.action in ("after_ok", "after_back"):
                            k_a = pygame.K_RETURN if hz_a.action == "after_ok" else pygame.K_ESCAPE
                            conv.append(pygame.event.Event(pygame.KEYDOWN, key=k_a, mod=0, unicode="", scancode=0))
                            continue
                    elif ev.type == pygame.MOUSEMOTION:
                        mouse_pos = screen_to_logical(ev.pos[0], ev.pos[1], win_sz, SIZE)
                    conv.append(ev)
                events = conv
            for ev in events:
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_F2:
                    zoom_preset = _CAM.save_zoom(director.cycle_zoom())
                    toast_txt, toast_until = f"CAMERA ZOOM: {zoom_preset}", now + 2.2
                elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_F7 and not pure_2d and director is not None:
                    proj_nm = director.toggle_projection().upper()
                    toast_txt, toast_until = f"CAMERA LENS: {proj_nm}", now + 2.2
                elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_F5 and not (in_ladder_match or in_fed_match):
                    import difficulty3d as _D3
                    _lvl = _D3.apply(sim, _D3.save(_D3.cycle(_D3.label(sim))))
                    toast_txt, toast_until = f"DIFFICULTY: {_lvl}", now + 2.2
                elif ev.type == pygame.KEYDOWN and over_t is None and (
                        ev.key == pygame.K_ESCAPE
                        # P is P2's grapple key on the keyboard, so it only pauses when nobody plays P2 (WRC3)
                        or (ev.key == pygame.K_p and not any(getattr(w, "control", "") == "P2" for w in sim.wrestlers))) \
                        and not (sim.match_mode == "ROYAL RUMBLE" and sim.rumble.p1_eliminated_menu):
                    paused, pause_cursor = True, 0
                elif ev.type == pygame.JOYBUTTONDOWN and ev.button == 7 and over_t is None:
                    paused, pause_cursor = True, 0
                elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_F3:
                    if pure_2d:
                        toast_txt, toast_until = "VISUAL STYLE: WRESTLEFEST 2D HD", now + 2.2
                    else:
                        r.cycle_visual_style()
                        toast_txt, toast_until = f"VISUAL STYLE: {r.visual_style_label}", now + 2.2
                elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_F6:
                    if pure_2d:
                        toast_txt, toast_until = "RENDER MODE: PURE 2D HD ARCADE", now + 2.2
                    elif not _hd2d_available():
                        toast_txt, toast_until = "HYBRID HD-2D IS NOT IN THIS BUILD", now + 2.2
                    elif os.environ.get("FPSPW_HYBRID_HD2D_ONLY") != "1":
                        use_hybrid_hd2d = not use_hybrid_hd2d
                        toast_txt, toast_until = f"RENDER MODE: {'HYBRID HD-2D' if use_hybrid_hd2d else 'LIVE 3D'}", now + 2.2
                elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_F4:
                    import feel_profile as _FP       # CLASSIC (2D pace) <-> METHODICAL; used from the next match
                    _feel = _FP.save(_FP.METHODICAL if _FP.saved() == _FP.CLASSIC else _FP.CLASSIC)
                    toast_txt, toast_until = f"GAME FEEL: {_feel} (FROM THE NEXT MATCH)", now + 3.0
                elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                    leave_now = True
                elif ev.type == pygame.KEYDOWN and over_t is not None and now - over_t > 1.5 \
                        and ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                    if in_career_match:
                        if career_recap is not None and career_recap.post_angle and not pure_2d and career_store.state is not None:
                            from render3d.angle_director import AngleDirector3D as _AD3
                            _me_r = career_store.state.base_legend if career_store.state.is_caw else career_store.state.player_id
                            career_angle = _AD3(career_recap.post_angle, career_recap.post_angle_actor or _me_r, _me_r,
                                                actor_a_name=career_recap.opponent_name, actor_b_name=career_store.state.player_name,
                                                show_name=career_recap.show_name)
                            career_angle_next = "career_recap"
                            state = "career_angle"
                        else:
                            state = "career_recap" if career_recap is not None else "career_hub"
                    elif in_fed_match:
                        if fed_store.state is not None and fed_store.state.card_complete():
                            fed_slot_cursor = len(fed_store.state.card)
                        state = "fed_hub"
                    elif in_ladder_match:
                        _finish_ladder_post_match(rematch=True)
                    else:
                        if match_mode == "tag" and len(sim.wrestlers) >= 4:
                            new_match(sim.wrestlers[0].roster_id, sim.wrestlers[2].roster_id, mode="tag",
                                      with_entrance=False,
                                      p1_partner=sim.wrestlers[1].roster_id, p2_partner=sim.wrestlers[3].roster_id)
                        else:
                            new_match(sim.wrestlers[0].roster_id, sim.wrestlers[1].roster_id, mode=match_mode,
                                      with_entrance=False)
                elif ev.type == pygame.KEYDOWN and sim.match_mode == "ROYAL RUMBLE" and sim.rumble.p1_eliminated_menu:
                    if ev.key in (pygame.K_UP, pygame.K_w):
                        sim.rumble.menu_cursor = (sim.rumble.menu_cursor - 1) % 3
                    elif ev.key in (pygame.K_DOWN, pygame.K_s):
                        sim.rumble.menu_cursor = (sim.rumble.menu_cursor + 1) % 3
                    elif ev.key == pygame.K_1:
                        sim.handle_rumble_elim_menu(0, sfx)
                    elif ev.key == pygame.K_2:
                        sim.handle_rumble_elim_menu(1, sfx)
                    elif ev.key == pygame.K_3:
                        sim.handle_rumble_elim_menu(2, sfx)
                    elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        sim.handle_rumble_elim_menu(sim.rumble.menu_cursor, sfx)
                elif ev.type == pygame.KEYDOWN and sim.match_mode == "ROYAL RUMBLE" and ev.key == pygame.K_f \
                        and not sim.rumble.player_entered and not sim.rumble.spectating:
                    sim.fast_forward_to_player_entry(sfx)
                elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_TAB:
                    _dj_tab = getattr(sim, "dojo", None)
                    if _dj_tab is not None:
                        _dj_tab.skip_drill(sim)
                    else:
                        sim.push_edge("P1", "TARGET", mx, my)
                elif ev.type == pygame.KEYDOWN:
                    p2_act = mp_hub.p2_action_for_key(ev.key) if any(getattr(w, "control", "") == "P2" for w in sim.wrestlers) else None
                    if p2_act:
                        p2_h = mp_hub.read_p2_held(keys, cam=None if pure_2d else director.cam, deadzone=binds.deadzone)
                        sim.push_edge("P2", p2_act, p2_h[0], p2_h[1])
                        continue
                    act = binds.action_for_p1_key(ev.key)
                    if act and act != "GUARD":
                        from combat_tactics import ensure_tactics as _etac
                        if not _etac(sim).on_p1_action(sim, act, sfx):
                            sim.push_edge("P1", act, mx, my)
                elif ev.type == pygame.JOYHATMOTION and sim.match_mode == "ROYAL RUMBLE" and sim.rumble.p1_eliminated_menu:
                    if ev.value[1] > 0:
                        sim.rumble.menu_cursor = (sim.rumble.menu_cursor - 1) % 3
                    elif ev.value[1] < 0:
                        sim.rumble.menu_cursor = (sim.rumble.menu_cursor + 1) % 3
                elif ev.type == pygame.JOYBUTTONDOWN:
                    if over_t is not None and now - over_t > 1.5 and ev.button in (0, 7):
                        if in_career_match:
                            state = "career_recap" if career_recap is not None else "career_hub"
                        elif in_fed_match:
                            if fed_store.state is not None and fed_store.state.card_complete():
                                fed_slot_cursor = len(fed_store.state.card)
                            state = "fed_hub"
                        elif in_ladder_match:
                            _finish_ladder_post_match(rematch=True)
                        else:
                            if match_mode == "tag" and len(sim.wrestlers) >= 4:
                                new_match(sim.wrestlers[0].roster_id, sim.wrestlers[2].roster_id, mode="tag",
                                          with_entrance=False,
                                          p1_partner=sim.wrestlers[1].roster_id, p2_partner=sim.wrestlers[3].roster_id)
                            else:
                                new_match(sim.wrestlers[0].roster_id, sim.wrestlers[1].roster_id, mode=match_mode,
                                          with_entrance=False)
                    elif over_t is not None and now - over_t > 1.5 and ev.button in (1, 6):
                        if in_career_match:
                            state = "career_recap" if career_recap is not None else "career_hub"
                        elif in_fed_match:
                            if fed_store.state is not None and fed_store.state.card_complete():
                                fed_slot_cursor = len(fed_store.state.card)
                            state = "fed_hub"
                        elif in_ladder_match:
                            _finish_ladder_post_match(rematch=False)
                        else:
                            state, step = "select", 0
                    elif sim.match_mode == "ROYAL RUMBLE" and sim.rumble.p1_eliminated_menu and ev.button == 0:
                        sim.handle_rumble_elim_menu(sim.rumble.menu_cursor, sfx)
                    elif sim.match_mode == "ROYAL RUMBLE" and not sim.rumble.player_entered and not sim.rumble.spectating and ev.button == 5:
                        sim.fast_forward_to_player_entry(sfx)
                    else:
                        act = binds.action_for_pad_button(ev.button)
                        if act == "BACK":
                            act = "TAUNT"  # BACK/View triggers Taunt & Fighting Spirit Comeback (alongside R3)
                        if act and act != "START":
                            from combat_tactics import ensure_tactics as _etac
                            if not _etac(sim).on_p1_action(sim, act, sfx):
                                sim.push_edge("P1", act, mx, my)
            if leave_now:
                import prototype as _PR
                _PR.LIVE_CROWD_AUDIO = False
                _PR.set_live_crowd_bed(sfx, False)
                if in_career_match:
                    state = "career_recap" if (over_t is not None and career_recap is not None) else "career_hub"
                elif in_fed_match:
                    if fed_store.state is not None and fed_store.state.card_complete():
                        fed_slot_cursor = len(fed_store.state.card)
                    state = "fed_hub"
                elif in_ladder_match:
                    if over_t is not None:
                        _finish_ladder_post_match(rematch=False)
                    else:
                        hub_cursor = 0
                        state = "ladder_champ" if (store.active_run and store.active_run.is_champion) else "ladder_hub"
                else:
                    state, step = "select", 0
            if paused != prev_paused and sfx is not None and hasattr(sfx, "set_paused"):
                try:
                    sfx.set_paused(paused)
                except Exception:
                    pass
            if state == "match":
                if not pure_2d and replay3d.active:
                    for ev_r in events:
                        replay3d.handle_event(ev_r)               # WRC9.4: skip, or drive the replay menu
                    rep_step = replay3d.step(dt)
                    if rep_step is not None:
                        alt_cam, rep_fr = rep_step
                        r.render(alt_cam, rep_fr.actors, target=ctx.screen, cage=rep_fr.cage,
                                 props=rep_fr.props, live=rep_fr.live)
                        replay3d.draw_overlay(overlay, now)
                        r.draw_overlay(overlay, target=ctx.screen)
                        pygame.display.flip()
                        frame += 1
                        if max_frames and frame >= max_frames:
                            running = False
                        continue
                if not paused:
                    _pace = 1.12 if pure_2d else 1.0
                    acc += min(dt, 0.1) * SSTY.SIM3D_TIME_SCALE * _pace * SG.presentation_time_scale(sim)
                p2_held = mp_hub.read_p2_held(keys, cam=None if pure_2d else director.cam, deadzone=binds.deadzone) if any(
                    getattr(w, "control", "") == "P2" for w in sim.wrestlers
                ) else (0.0, 0.0, False)
                while acc >= DT:
                    sim.step_fixed_tick(sim.clock.tick + 1, (mx, my, guard), p2_held, sfx)
                    sim.clock.tick += 1
                    if smoke_check:
                        smoke_ticks += 1
                    from combat_tactics import ensure_tactics as _etac
                    _etac(sim).step(sim, DT, (mx, my), guard, sfx)
                    if not pure_2d:
                        SB.feed_ropes(r.ropes, sim)
                        r.update(DT)
                        director.update(DT, SB.focus_points(sim), sim=sim)
                    acc -= DT
                from render3d import feel
                if not pure_2d:
                    sx_k, sy_k, _sz_k = feel.shake_offset()
                    if abs(sx_k) + abs(sy_k) > 1.6:
                        r.trigger_mat_impact(director.cam.target[0], director.cam.target[1], strength=min(4.0, (abs(sx_k) + abs(sy_k)) * 0.9))
                active_w = [w for w in sim.wrestlers if getattr(w, "role", "active") == "active"][:2]
                dmg_heat = sum(float(getattr(w, "damage", 0.0)) for w in active_w) / 180.0
                mom_heat = max((float(getattr(w, "momentum", 0.0)) for w in active_w), default=0.0) / 100.0 * 0.25
                drama_bonus = 0.24 if (
                    sim.match.active_pin_or_sub() is not None
                    or any(str(getattr(w, "state", "")) == "dizzy" for w in active_w)
                    or getattr(sim.match, "is_victory", False)
                ) else 0.0
                excite_val = max(0.18, min(1.0, 0.18 + dmg_heat + mom_heat + 0.45 * feel.crowd_excite() + drama_bonus))
                _cm = getattr(sim, "_crowd3d", None)
                if _cm is not None and state == "match":
                    excite_val = _cm.update(sim, sfx, dt, excite_val + _cm.heat_baseline(sim))
                if not pure_2d:
                    # Batch 1 bespoke finisher lighting & flashbulb presentation:
                    # - Undertaker Tombstone / RIP pin: eerie arena house-light dip (u_house -> 0.42)
                    # - Hogan Atomic Leg Drop: peak 90s camera flashbulb surge
                    tomb_dark = False
                    legdrop_flash = False
                    for _it_fx in getattr(sim.match, "interactions", ()):
                        if getattr(_it_fx, "done", False):
                            continue
                        _mv_fx = str(getattr(_it_fx, "move_name", "")).upper()
                        if _it_fx.kind == "grapple" and _mv_fx == "TOMBSTONE PILEDRIVER":
                            tomb_dark = True
                        elif _it_fx.kind == "pin" and getattr(getattr(_it_fx, "actor", None), "proto_rip_pin", False):
                            tomb_dark = True
                        elif _it_fx.kind == "grapple" and _mv_fx == str(getattr(getattr(_it_fx, "winner", None), "finisher_name", "")).upper():
                            legdrop_flash = True
                    if legdrop_flash:
                        excite_val = max(excite_val, 0.96)
                    r.excite = excite_val
                    r.pop = feel.crowd_pop()
                    r.house_light = 0.42 if tomb_dark else (0.80 - 0.16 * max(0.0, excite_val - 0.35))
                sfx.update(dt, crowd_excitement=excite_val)
                if pure_2d:
                    cage_mode_2d = (
                        "hiac" if str(getattr(sim, "match_mode", "")) == "HELL IN A CELL"
                        else ("cage" if getattr(sim, "cage_enabled", False) else "")
                    )
                    r2d.render(screen, sim, dt, cage_mode=cage_mode_2d)
                    r2d.draw_count_overlay(overlay, sim)
                else:
                    cage, props = SB.scene_props(sim)
                    if use_hybrid_hd2d:
                        from render3d import hybrid_hd2d as _H2D
                        bbs = _H2D.billboards_for(sim, director.cam)
                        if bbs:
                            r.render(SB.kicked_camera(director.cam), [], target=ctx.screen, cage=cage, props=props,
                                     sprites=bbs, live=None)
                        else:
                            acts, spr = SB.scene(sim, director.cam)
                            r.render(SB.kicked_camera(director.cam), acts, target=ctx.screen, cage=cage, props=props,
                                     sprites=spr, live=SB.take_live())
                    else:
                        acts, spr = SB.scene(sim, director.cam)
                        live_now = SB.take_live()
                        if not paused:                   # WRC9.4: a frozen pause must not fill the 8 s buffer
                            replay3d.record(director.cam, acts, live_now, props, cage)
                            replay3d.maybe_trigger_from_sim(sim, dt)
                        r.render(SB.kicked_camera(director.cam), acts, target=ctx.screen, cage=cage, props=props,
                                 sprites=spr, live=live_now)
                    SB.draw_count_overlay(overlay, sim, director.cam)
                from render3d import hud3d, studio_ui as UI
                from render3d.broadcast3d import draw_broadcast_overlay as _draw_bcast
                active_banner = ladder_banner if (in_ladder_match or in_fed_match or in_career_match) else None
                _draw_bcast(overlay, sim, now, ladder_banner=active_banner,
                            commentary_enabled=commentary_enabled, replay=replay3d)
                import present_voice as _PV              # WRC9.1/9.2: commentary voices, ring announcer
                if not paused:
                    _PV.tick(sim, sfx, dt, commentary=commentary_enabled,
                             title=bool(active_banner and active_banner[2]))
                    _rumbler.pad = pad                 # WRC11.3: impacts, reversals, kick-outs, finishers
                    _rumbler.update(sim)
                    _dj = getattr(sim, "dojo", None)
                    if _dj is not None:
                        _dj.step(sim, dt, sfx)
                _PV.draw(overlay, sim)
                _dj_draw = getattr(sim, "dojo", None)
                if _dj_draw is not None:
                    _dj_draw.draw(overlay, now)
                if toast_txt and now < toast_until:
                    tr = pygame.Rect(SIZE[0] // 2 - 170, 76, 340, 34)
                    UI.panel(overlay, tr, alpha=220, radius=8, edge=UI.GOLD, top_rule=UI.GOLD)
                    UI.text(overlay, tr.centerx, tr.centery, toast_txt, 16, UI.GOLD, "ExtraBold", anchor="center")
                if sim.match.is_victory:
                    if over_t is None:
                        over_t = now
                        if getattr(sim.match, "sim_rating", None) is None:
                            # the win can land after the tick's rating step: rate it now, so Career and the
                            # Federation record the rating the result screen shows (WRC3: Career saved its
                            # 3.2 default while the screen said 2.50)
                            import sim_rating as _SR
                            sim.match.sim_rating = _SR.rate(sim.match.sim_log, getattr(sim, "match_elapsed", 0.0))
                        if in_career_match and career_recap is None and career_store.state is not None:
                            winner = getattr(sim.match, "winner", None)
                            p1_w = sim.wrestlers[0] if sim.wrestlers else None
                            p1_won = bool(winner is p1_w or getattr(winner, "control", "") == "P1")
                            rating = getattr(sim.match, "sim_rating", None)
                            stars = float(getattr(rating, "stars", 3.2)) if rating is not None else 3.2
                            _bt = str(getattr(sim.match, "victory_banner", "") or getattr(sim.match, "banner_text", "") or "").upper()
                            method = next((m for k, m in (("1 - 2 - 3", "PINFALL"), ("SUBMI", "SUBMISSION"), ("TAP", "SUBMISSION"),
                                                          ("DISQUAL", "DISQUALIFICATION"), ("COUNT", "COUNT-OUT"),
                                                          ("RUMBLE", "ROYAL RUMBLE"), ("LADDER", "LADDER"), ("CAGE", "CAGE ESCAPE"),
                                                          ("TABLE", "TABLES"), ("KNOCKOUT", "KNOCKOUT"), ("10!", "KNOCKOUT"))
                                           if k in _bt), "PINFALL")   # WRC3: was the banner cut at 24 characters
                            fin_hits = int(getattr(getattr(sim.match, "telemetry", None), "finishers_hit", 0))
                            p1_dmg = float(getattr(p1_w, "damage", 40.0)) if p1_w is not None else 40.0
                            p1_fills = int(getattr(p1_w, "proto_fin_fills", 1)) if p1_w is not None else 1
                            career_recap = _C3.record_career_match_result(
                                career_store.state,
                                won=p1_won, stars=stars, method=method,
                                finishers_hit=fin_hits, player_damage_taken=p1_dmg, momentum_fills=p1_fills,
                                simmed=False,
                            )
                            career_store.save()
                        elif in_fed_match and fed_outcome is None and fed_store.state is not None:
                            winner = getattr(sim.match, "winner", None)
                            win_id = str(getattr(winner, "roster_id", "")) if winner is not None else None
                            rating = getattr(sim.match, "sim_rating", None)
                            stars = float(getattr(rating, "stars", 3.5)) if rating is not None else 3.5
                            fed_outcome = fed_store.state.record_match_result(fed_active_slot, win_id, stars=stars)
                            # Phase 5: Live 3D Post-Match Angle Payoff (banner, commentary & crowd roar!)
                            p_code = str(fed_outcome.get("post_angle_code", "") or "")
                            if p_code:
                                sim.match.flash_banner(str(fed_outcome.get("post_angle_text", "")), 3.2)
                                if getattr(sim.match, "atmosphere", None) is not None:
                                    sim.match.atmosphere.add_heat(35.0)
                                comm = getattr(sim, "commentary", None)
                                if comm is not None:
                                    ev_map = {
                                        "beatdown": "fed_post_beatdown",
                                        "run_in": "fed_post_run_in",
                                        "handshake": "fed_post_handshake",
                                    }
                                    if p_code in ev_map:
                                        comm.trigger(ev_map[p_code], a=str(getattr(winner, "name", "")), arena=fed_store.state.show_name(), priority=99)
                            if fed_outcome.get("rivalry_note"):
                                fed_toast = f"{fed_outcome.get('headline', '')}  •  {fed_outcome['rivalry_note']}"
                                fed_toast_until = now + 4.5
                            fed_store.save()
                        elif in_ladder_match and ladder_outcome is None and store.active_run is not None:
                            winner = getattr(sim.match, "winner", None)
                            p1_won = (winner is sim.wrestlers[0]) or (
                                getattr(winner, "control", "") == "P1"
                            )
                            rating = getattr(sim.match, "sim_rating", None)
                            stars = float(getattr(rating, "stars", 0.0)) if rating is not None else 0.0
                            method = str(getattr(sim.match, "banner_text", "") or "")
                            dur = float(getattr(sim, "match_elapsed", 0.0))
                            ladder_outcome = store.record_match_outcome(
                                p1_won, legend_ids, stars=stars, method=method, duration_s=dur,
                            )
                    post_out = fed_outcome if in_fed_match else (ladder_outcome if in_ladder_match else None)
                    hud3d.draw_result(overlay, sim, now, ladder_outcome=post_out)
                    if now - over_t > 1.5:
                        menu.draw_after(overlay, ladder_outcome=post_out, in_fed=in_fed_match, in_career=in_career_match,
                                        mouse_pos=mouse_pos)
                if paused:
                    import difficulty3d as _D3m
                    p1_cur = sim.wrestlers[0] if sim.wrestlers else None
                    menu.draw_pause(overlay, pause_cursor, _D3m.label(sim), zoom_preset,
                                    free_play=not (in_ladder_match or in_fed_match),
                                    show_movelist=pause_movelist,
                                    p1_id=getattr(p1_cur, "roster_id", "hogan"),
                                    p1_name=getattr(p1_cur, "name", ""),
                                    mouse_pos=mouse_pos)
            else:
                if pure_2d:
                    r2d.render_menu_bg_lite(screen)
                else:
                    cam = Camera(target=(0.0, 0.0, arena.MAT_H + 30.0), azimuth_deg=-62.0 + orbit, half_height=170.0)
                    r.render(cam, [], target=ctx.screen)
                if state == "fed_hub" and fed_store.state is not None:
                    menu.draw_fed_hub(overlay, now, fed_store.state, fed_slot_cursor,
                                      toast=fed_toast if now < fed_toast_until else "",
                                      tab=fed_tab, mouse_pos=mouse_pos)
                elif state == "ladder_hub" and store.active_run is not None:
                    menu.draw_ladder_hub(overlay, now, store.active_run, hub_cursor)
                elif state == "ladder_champ" and store.active_run is not None:
                    menu.draw_ladder_champion(overlay, now, store.active_run, store, hub_cursor)
                else:
                    menu.draw_select(overlay, now, cursor, p1_pick, step)
        if pure_2d:
            screen.blit(overlay, (0, 0))
        else:
            r.draw_overlay(overlay, target=ctx.screen)
        if smoke_check and state == "match" and smoke_ticks:
            smoke_rendered = True
            if smoke_frame:
                if screen is not None:
                    shot = screen
                else:  # GL path: read the default framebuffer back (rows come bottom-up)
                    vw, vh = ctx.screen.viewport[2], ctx.screen.viewport[3]
                    shot = pygame.transform.flip(
                        pygame.image.frombuffer(ctx.screen.read(viewport=(0, 0, vw, vh), components=3), (vw, vh), "RGB"), False, True)
                pygame.image.save(shot, smoke_frame)
                smoke_frame = None
        if bot_shot:
            if screen is not None:
                pygame.image.save(screen, bot_shot)
            else:
                vw, vh = ctx.screen.viewport[2], ctx.screen.viewport[3]
                pygame.image.save(pygame.transform.flip(
                    pygame.image.frombuffer(ctx.screen.read(viewport=(0, 0, vw, vh), components=3), (vw, vh), "RGB"), False, True), bot_shot)
        if sim is not None and not pure_2d and frame % 60 == 0 and getattr(sim, "rumble", None) is not None:
            _prefetch_upcoming(sim)
        if _flog:
            _flog_rows.append((_fstate, round((time.perf_counter() - _fw0) * 1000.0, 3)))
        pygame.display.flip()
        if _ready_file and state == "main":
            try:
                Path(_ready_file).write_text(f"{time.perf_counter() - t0:.3f}\n", encoding="utf-8")
            except OSError:
                pass
            _ready_file = None
        frame += 1
        if max_frames and frame >= max_frames:
            running = False
    if _flog:
        try:
            import json as _json
            Path(_flog).write_text(_json.dumps({"window": list(win_sz), "frames": _flog_rows}), encoding="utf-8")
        except Exception:
            pass
    pygame.quit()
    if smoke_check:
        if not smoke_rendered or smoke_ticks == 0:
            raise RuntimeError(f"Smoke match did not render a running match (state={state}, ticks={smoke_ticks})")
        print(f"Smoke match passed: {smoke_ticks} fixed ticks and a live match frame rendered.")


if __name__ == "__main__":
    mf = 0
    if "--feel" in sys.argv:          # --feel classic | methodical (this run only)
        os.environ["FPSPW_FEEL"] = sys.argv[sys.argv.index("--feel") + 1]
    if "--frames" in sys.argv:
        mf = int(sys.argv[sys.argv.index("--frames") + 1])
    smoke_script = None
    if "--smoke-match" in sys.argv:
        import pygame as _pg
        smoke_script = [
            (5, _pg.K_RETURN),    # Main -> Exhibition Select
            (10, _pg.K_RETURN),   # Pick P1
            (15, _pg.K_RETURN),   # Pick CPU -> Match Type
            (20, _pg.K_RETURN),   # Regular Match -> Ring Select
            (25, _pg.K_RETURN),   # WWF Ring -> Start Entrance!
            (45, _pg.K_ESCAPE),   # Skip All Entrances -> Live 3D Match!
        ]
        mf = max(mf, 120)
    smoke_frame = sys.argv[sys.argv.index("--smoke-frame") + 1] if "--smoke-frame" in sys.argv else None
    run(mf, script=smoke_script, start_in_ladder="--ladder" in sys.argv,
        smoke_check=smoke_script is not None, smoke_frame=smoke_frame)
