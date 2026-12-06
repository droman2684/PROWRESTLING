"""M1 Complete Controller-First Menu System: Home, Pause, Options, Controls/Help & Safe Confirm Dialogs.

Features:
  - Consistent keyboard + gamepad navigation across every screen (D-pad / Left Stick / Arrows / WASD,
    A/Enter/Space confirm, B/Back/Esc cancel, Start/P pause).
  - Reusable `ConfirmDialog` with default-safe CANCEL focus for Restart Match, Exit Match, and
    Overwrite Existing Career Save.
  - `HomeScreen` mode-select hub: five game-mode tiles (Exhibition, Career, Universe booking,
    King of the Ring, Supercard) with live status chips, a utility row (Training, Create-a-Legend,
    Hall of Fame, Options, Controls, Quit), a detail panel with current champions, and full
    mouse (hover + click), keyboard and gamepad navigation.
  - `OptionsScreen` exposing Presentation (Entrances, Camera, HUD, Hints, FX, Reduced Motion),
    Gameplay (CPU Difficulty), and Audio (Master/SFX/Crowd volumes, Music toggle, Mute) — usable
    both from Home AND live inside the in-match Pause Menu!
  - `ControlsScreen` displaying live keyboard + controller mappings and mode rules.
  - `PauseMenuOverlay` with Resume, Controls, Settings, Restart (confirmed), and Exit (confirmed),
    plus explicit focus-loss and controller-disconnect banners.
"""

from __future__ import annotations

import math
import os
from typing import Any
import pygame

from career_mode import CAREER_LADDERS, draw_championship_belt
from roster import ROSTER, ROSTER_BY_ID, active_only
from ui_kit import (
    THEME,
    draw_backdrop,
    draw_hgrad,
    draw_vgrad,
    draw_section_label,
    draw_select_bar,
    draw_slant,
    render_spaced,
    Carousel,
    TabBar,
    Transition,
    display_font,
    draw_panel,
    draw_prompt_bar,
    font,
    render_fit,
    round_portrait,
    SKEW,
    draw_page_header,
    wrap_text,
)
from settings_store import (
    AI_DIFF_OPTIONS,
    CAMERA_MODES,
    DISPLAY_MODES,
    ENTRANCE_MODES,
    GRAPPLE_LOADOUT_MODES,
    MATCH_VIEWS,
    HUD_MODES,
    SettingsStore,
)

WINDOW_W, WINDOW_H = 1280, 720


def _render_fit(font: pygame.font.Font, text: str, color: tuple[int, int, int], max_w: int) -> pygame.Surface:
    surf = font.render(text, True, color)
    if surf.get_width() > max_w > 0:
        nh = max(8, int(round(surf.get_height() * (max_w / float(surf.get_width())))))
        surf = pygame.transform.smoothscale(surf, (max_w, nh))
    return surf


def _key_label(kc: int) -> str:
    try:
        nm = pygame.key.name(kc).upper()
    except Exception:
        return str(kc)
    aliases = {
        "LEFT SHIFT": "L-SHIFT",
        "RIGHT SHIFT": "R-SHIFT",
        "RIGHT CTRL": "R-CTRL",
        "LEFT CTRL": "L-CTRL",
        "RETURN": "ENTER",
        "BACKSPACE": "BKSP",
        "SPACE": "SPACE",
    }
    return aliases.get(nm, nm)


def read_menu_pad_dir(pad) -> tuple[int, int]:
    """Read quantized (-1/0/+1, -1/0/+1) menu navigation direction from a gamepad."""
    if pad is None:
        return 0, 0
    try:
        ax = pad.get_axis(0) if pad.get_numaxes() >= 1 else 0.0
        ay = pad.get_axis(1) if pad.get_numaxes() >= 2 else 0.0
        hx, hy = pad.get_hat(0) if pad.get_numhats() >= 1 else (0, 0)
    except Exception:
        return 0, 0
    dx = hx if hx != 0 else (1 if ax > 0.55 else -1 if ax < -0.55 else 0)
    dy = -hy if hy != 0 else (1 if ay > 0.55 else -1 if ay < -0.55 else 0)
    return dx, dy


# =============================================================================
#  1. SAFE MODAL CONFIRMATION DIALOG (DEFAULT-SAFE FOCUS ON CANCEL!)
# =============================================================================

class ConfirmDialog:
    """Reusable modal confirmation dialog for destructive actions (Restart, Exit, New Career)."""

    def __init__(
        self,
        title: str,
        lines: list[str],
        confirm_label: str = "CONFIRM",
        cancel_label: str = "CANCEL",
        action_id: str = "",
        payload: Any = None,
        danger: bool = True,
        default_confirm: bool = False,
    ) -> None:
        self.title = title
        self.lines = list(lines)
        self.confirm_label = confirm_label
        self.cancel_label = cancel_label
        self.action_id = action_id
        self.payload = payload
        self.danger = danger
        # 0 = CANCEL (safe default!), 1 = CONFIRM
        self.cursor: int = 1 if default_confirm else 0
        self.axis_cooldown: float = 0.0

        self.hdr_font = font(22)
        self.body_font = font(15)
        self.btn_font = font(15)
        self.sub_font = font(12)

    def navigate(self, dx: int, dy: int = 0) -> bool:
        if dx != 0 or dy != 0:
            self.cursor = 1 - self.cursor
            return True
        return False

    def handle_key(self, key: int) -> str:
        """Returns 'confirm', 'cancel', 'move', or ''."""
        if key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            return "cancel"
        if key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d, pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s, pygame.K_TAB):
            self.navigate(1)
            return "move"
        if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
            return "confirm" if self.cursor == 1 else "cancel"
        return ""

    def handle_pad_button(self, act_pad: str) -> str:
        if act_pad in ("B", "BACK"):
            return "cancel"
        if act_pad in ("A", "START"):
            return "confirm" if self.cursor == 1 else "cancel"
        return ""

    def update(self, dt: float, pad1, sfx=None) -> None:
        if self.axis_cooldown > 0.0:
            self.axis_cooldown = max(0.0, self.axis_cooldown - dt)
        if pad1 is not None and self.axis_cooldown <= 0.0:
            dx, dy = read_menu_pad_dir(pad1)
            if dx != 0 or dy != 0:
                self.navigate(dx, dy)
                if sfx is not None:
                    sfx.play("ui_move")
                self.axis_cooldown = 0.22

    def draw(self, surf: pygame.Surface) -> None:
        dim = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 188))
        surf.blit(dim, (0, 0))

        accent = THEME["danger"] if self.danger else THEME["gold"]
        bh = 176 + len(self.lines) * 26
        band = pygame.Rect(0, WINDOW_H // 2 - bh // 2, WINDOW_W, bh)
        draw_vgrad(surf, band, (26, 26, 34), (10, 10, 14), 248, 248)
        draw_hgrad(surf, pygame.Rect(0, band.y, WINDOW_W, 3), accent, accent, 0, 255)
        draw_hgrad(surf, pygame.Rect(0, band.bottom - 1, WINDOW_W, 1), (60, 60, 72), (60, 60, 72), 0, 200)
        cx = WINDOW_W // 2
        draw_slant(surf, pygame.Rect(cx - 330, band.y + 22, 14, 34), accent, 8)
        surf.blit(render_spaced(font(11), "WARNING" if self.danger else "CONFIRM", accent, 3), (cx - 306, band.y + 18))
        hdr = render_fit(display_font(30), self.title.upper(), THEME["text"], 640)
        surf.blit(hdr, (cx - 308, band.y + 32))

        ly = band.y + 78
        for line in self.lines:
            lt = render_fit(self.body_font, line, (214, 216, 228), 640)
            surf.blit(lt, (cx - 306, ly))
            ly += 26

        # Buttons: [ CANCEL ] (0)  [ CONFIRM ] (1)
        btn_w, btn_h = 240, 42
        gap = 24
        bx0 = cx - btn_w - gap // 2
        bx1 = cx + gap // 2
        by = band.bottom - 62
        for idx, (bx, lbl, is_conf) in enumerate(((bx0, self.cancel_label, False), (bx1, self.confirm_label, True))):
            sel = (self.cursor == idx)
            r = pygame.Rect(bx, by, btn_w, btn_h)
            if sel:
                draw_select_bar(surf, r, accent if is_conf else THEME["accent"], 0.0, reduced=True)
                tc = THEME["select_text"]
            else:
                draw_slant(surf, r, (0, 0, 0), SKEW, alpha=150)
                draw_slant(surf, r, (70, 72, 86), SKEW, width=1)
                tc = (226, 150, 150) if (is_conf and self.danger) else THEME["text"]
            bt = render_fit(self.btn_font, lbl.upper(), tc, btn_w - 40)
            surf.blit(bt, (r.centerx - bt.get_width() // 2 + 6, r.centery - bt.get_height() // 2))

        draw_prompt_bar(surf, [("move", "CHOOSE"), ("confirm", "SELECT"), ("back", "CANCEL")])


# =============================================================================
#  2. HOME SCREEN (MAIN PPV TITLE HUB)
# =============================================================================

MAIN_TABS: tuple[tuple[str, str], ...] = (
    ("PLAY", "PLAY"),
    ("UNIVERSE", "UNIVERSE"),
    ("CAREER", "CAREER"),
    ("EVENTS", "EVENTS"),
    ("CREATE", "CREATE"),
    ("OPTIONS", "OPTIONS"),
)
TAB_ACCENTS: dict[str, tuple[int, int, int]] = {
    "PLAY": (232, 62, 152),
    "UNIVERSE": (92, 214, 255),
    "CAREER": (248, 206, 56),
    "EVENTS": (255, 168, 64),
    "CREATE": (112, 238, 156),
    "OPTIONS": (150, 170, 200),
}
# Long descriptions shown in the detail panel under the carousel.
CARD_INFO: dict[str, str] = {
    "continue": "Pick up exactly where you left off.",
    "play": "Pick 2 to 4 legends, an arena and any of the 12 match types: Singles, Tag, Triple Threat, Fatal 4-Way, Steel Cage, Ladder, No DQ, Royal Rumble and more.",
    "quick_match": "Two random legends, a random arena, straight to the opening bell.",
    "training": "A 1 vs 1 practice ring with a dummy opponent, collision boxes and a finisher drill.",
    "booking": "You are the booker. Build TV and PPV cards, choose every competitor, put titles on the line, then simulate bouts or play them yourself.",
    "universe_hub": "Your Universe Mode command center: Tonight's Show, 48-Week Calendar, Brands & Snake Draft, Show Editor, Rankings and History.",
    "new_universe": "Start a fresh universe. Rankings, champions and rivalries are seeded from your career save.",
    "career": "Take one legend up the Intercontinental, World and Tag Team ladders across a TV and PPV season.",
    "new_career": "Pick a new superstar and start a career from the bottom of the ladders. You'll be asked before an existing save is replaced.",
    "tournament": "A single-elimination bracket where damage carries over between rounds. Survive every round to be crowned King of the Ring.",
    "ppv_show": "Book a 4 to 6 match pay-per-view, play it from the opener to the main event, and get a star rating for the whole show.",
    "create_legend": "Design your own legend: name, look, stats and finisher. Custom legends can be picked in Exhibition.",
    "hall_of_fame": "Every recorded match, top-rated classics and career milestones.",
    "export_records": "Write your match records, Hall of Fame and championship history to CSV / Markdown files in the exports folder.",
    "options": "Entrances, camera, HUD, effects, CPU difficulty, display mode and volume.",
    "controls": "See every keyboard and controller mapping, and rebind them.",
    "intro": "Watch the arcade opening scene again.",
    "quit": "Close Front Page Sports: Pro Wrestling. Your saves are already on disk.",
}
# Keyboard shortcuts that work from any tab.
HOME_HOTKEYS: dict[int, str] = {
    pygame.K_c: "controls", pygame.K_F1: "controls", pygame.K_k: "tournament", pygame.K_v: "ppv_show",
    pygame.K_b: "booking", pygame.K_l: "create_legend", pygame.K_h: "hall_of_fame", pygame.K_i: "intro",
}


def _draw_icon(kind: str, size: int, col) -> pygame.Surface:
    """Simple vector icons for cards without a portrait."""
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    c = size // 2
    pygame.draw.circle(s, (10, 12, 20), (c, c), c)
    pygame.draw.circle(s, col, (c, c), c, 2)
    if kind == "gear":
        for k in range(8):
            a = k * math.pi / 4
            pygame.draw.line(s, col, (c + math.cos(a) * 22, c + math.sin(a) * 22), (c + math.cos(a) * 36, c + math.sin(a) * 36), 10)
        pygame.draw.circle(s, col, (c, c), 26)
        pygame.draw.circle(s, (10, 12, 20), (c, c), 12)
    elif kind == "pad":
        body = pygame.Rect(c - 40, c - 20, 80, 42)
        pygame.draw.rect(s, col, body, border_radius=18)
        pygame.draw.rect(s, (10, 12, 20), (c - 28, c - 3, 18, 6))
        pygame.draw.rect(s, (10, 12, 20), (c - 22, c - 9, 6, 18))
        for dx, dy in ((18, -6), (26, 2), (18, 10), (10, 2)):
            pygame.draw.circle(s, (10, 12, 20), (c + dx, c + dy), 4)
    elif kind == "play":
        pygame.draw.polygon(s, col, [(c - 16, c - 26), (c + 26, c), (c - 16, c + 26)])
    elif kind == "power":
        pygame.draw.arc(s, col, pygame.Rect(c - 28, c - 26, 56, 56), math.radians(120), math.radians(420), 7)
        pygame.draw.line(s, col, (c, c - 34), (c, c - 4), 7)
    elif kind == "doc":
        pygame.draw.rect(s, col, (c - 24, c - 32, 48, 62), border_radius=6)
        for k in range(4):
            pygame.draw.line(s, (10, 12, 20), (c - 14, c - 18 + k * 12), (c + 14, c - 18 + k * 12), 4)
    elif kind == "dice":
        pygame.draw.rect(s, col, (c - 30, c - 30, 60, 60), border_radius=12)
        for dx, dy in ((-14, -14), (14, -14), (0, 0), (-14, 14), (14, 14)):
            pygame.draw.circle(s, (10, 12, 20), (c + dx, c + dy), 6)
    elif kind == "plus":
        pygame.draw.line(s, col, (c - 26, c), (c + 26, c), 10)
        pygame.draw.line(s, col, (c, c - 26), (c, c + 26), 10)
    return s


class HomeScreen:
    """Tabbed main menu: PLAY / UNIVERSE / CAREER / EVENTS / CREATE / OPTIONS, each a carousel of cards.

    Mouse (hover, click, wheel, click tabs), keyboard (LEFT/RIGHT cards, Q/E or TAB tabs, ENTER, letter
    shortcuts) and gamepad (D-pad cards, LB/RB tabs, A select). The first PLAY card is CONTINUE when there's
    something to resume (most recently saved Universe / Career / Tournament / Supercard).
    """

    def __init__(self, portraits: dict[str, pygame.Surface], career_state=None, settings_store: SettingsStore | None = None) -> None:
        self.portraits = portraits
        self.career_state = career_state
        self.settings_store = settings_store
        # Optional live mode states (wired by AppShell) for card status chips and CONTINUE.
        self.booking_state = None
        self.tournament_state = None
        self.ppv_state = None
        self.anim_time: float = 0.0
        self.axis_cooldown: float = 0.0
        self.quit_armed: bool = False
        self.hover_pos: tuple[int, int] = (-1, -1)
        self._prompt_hits: list[tuple[pygame.Rect, str]] = []
        self._continue_cache: tuple[float, dict[str, str] | None] = (-99.0, None)

        self.tabs = TabBar(list(MAIN_TABS))
        self.carousel = Carousel()
        self.fade = Transition()

        self._showcase_ids = active_only(["isabel", "hogan", "bret", "macho", "hbk", "austin", "rock", "sting", "flair"])
        self._heads: dict[str, pygame.Surface] = {}
        for wid, raw_p in portraits.items():
            try:
                src = raw_p if isinstance(raw_p, pygame.Surface) else raw_p["lift"]["R"][0][0]
            except (KeyError, IndexError, TypeError):
                continue
            self._heads[wid] = round_portrait(src, 124)
        self._icons: dict[str, pygame.Surface] = {}
        self._belts: dict[str, pygame.Surface] = {}
        self._rebuild_cards()

    # ------------------------------------------------------------ cards per tab

    def _career_active(self) -> bool:
        return bool(self.career_state is not None and getattr(self.career_state, "active", False))

    def _universe_active(self) -> bool:
        return bool(self.booking_state is not None and getattr(self.booking_state, "active", False))

    def _reduced(self) -> bool:
        return bool(self.settings_store and self.settings_store.settings.reduced_motion)

    def _head(self, wid: str) -> pygame.Surface | None:
        return self._heads.get(wid)

    def _icon(self, kind: str, col) -> pygame.Surface:
        key = f"{kind}:{col}"
        if key not in self._icons:
            self._icons[key] = _draw_icon(kind, 124, col)
        return self._icons[key]

    def _belt(self, kind: str) -> pygame.Surface:
        if kind not in self._belts:
            s = pygame.Surface((200, 124), pygame.SRCALPHA)
            draw_championship_belt(s, pygame.Rect(0, 20, 200, 84), kind, unlocked=True)
            self._belts[kind] = s
        return self._belts[kind]

    def refresh(self, reset_focus: bool = False) -> None:
        """Forget cached status (call after wiring mode states or returning to the menu)."""
        self._continue_cache = (-99.0, None)
        self._rebuild_cards()
        if reset_focus:  # land on PLAY's first card (CONTINUE when there's something to resume)
            self.tabs.index = 0
            self.carousel.focus = 0
            self.carousel.set_cards(self._cards_for(self.tabs.current))

    def continue_target(self) -> dict[str, str] | None:
        """Most recently saved thing to resume: {'action', 'title', 'status', 'hero'} or None."""
        now = self.anim_time
        if now - self._continue_cache[0] < 1.0:
            return self._continue_cache[1]
        cands: list[tuple[float, dict[str, str]]] = []

        def mtime(state) -> float:
            p = getattr(state, "save_path", None)
            try:
                return os.path.getmtime(p) if p and os.path.exists(p) else 0.0
            except OSError:
                return 0.0

        bs = self.booking_state
        if self._universe_active():
            cands.append((mtime(bs), {"action": "booking", "title": "UNIVERSE",
                                      "status": f"Y{bs.season_year} W{bs.season_week}  •  {bs.show.get('name', '')}",
                                      "hero": (bs.champion_of("WORLD") or ["hogan"])[0]}))
        if self._career_active():
            cs = self.career_state
            cands.append((mtime(cs), {"action": "career", "title": "CAREER",
                                      "status": f"{cs.player_entry['name']}  •  {cs.wins}W-{cs.losses}L", "hero": cs.player_id}))
        ts = self.tournament_state
        if ts is not None and getattr(ts, "active", False) and not getattr(ts, "completed", False):
            cands.append((mtime(ts), {"action": "tournament", "title": "KING OF THE RING",
                                      "status": f"ROUND {ts.current_round + 1} OF {max(1, ts.total_rounds)}", "hero": ts.player_id}))
        ps = self.ppv_state
        if ps is not None and ps.matches and 0 < ps.completed_count < len(ps.matches):
            cands.append((mtime(ps), {"action": "ppv_show", "title": "SUPERCARD",
                                      "status": f"{ps.brand_name}  •  {ps.completed_count}/{len(ps.matches)} PLAYED", "hero": "macho"}))
        best = max(cands, key=lambda c: c[0])[1] if cands else None
        self._continue_cache = (now, best)
        return best

    def _cards_for(self, tab: str) -> list[dict[str, Any]]:
        acc = TAB_ACCENTS[tab]
        reduced = self._reduced()
        cards: list[dict[str, Any]] = []
        if tab == "PLAY":
            ct = self.continue_target()
            if ct is not None:
                cards.append({"id": "continue", "title": "CONTINUE", "subtitle": ct["title"], "status": ct["status"],
                              "live": True, "accent": (112, 238, 156), "art": self._head(ct["hero"])})
            spot = self._showcase_ids[0 if reduced else int(self.anim_time / 2.4) % len(self._showcase_ids)]
            cards += [
                {"id": "play", "title": "EXHIBITION", "subtitle": "Quick match, your rules", "status": f"{len(ROSTER)} LEGENDS  •  12 MATCH TYPES",
                 "accent": acc, "art": self._head(spot)},
                {"id": "wrestlefest", "title": "WRESTLEFEST", "subtitle": "1991 320x240 Arcade Mode", "status": "ROYAL RUMBLE  •  TAG MATCH",
                 "accent": (244, 212, 32), "art": self._head("hogan")},
                {"id": "quick_match", "title": "QUICK MATCH", "subtitle": "Random legends, instant bell", "status": "ONE CLICK TO THE RING",
                 "accent": acc, "art": self._icon("dice", acc)},
                {"id": "training", "title": "TRAINING", "subtitle": "Practice ring & drills", "status": "1 VS 1 DUMMY AI",
                 "accent": acc, "art": self._head("bret")},
            ]
        elif tab == "UNIVERSE":
            bs = self.booking_state
            if self._universe_active():
                cards.append({"id": "booking", "title": "CONTINUE UNIVERSE", "subtitle": bs.show.get("name", ""),
                              "status": f"YEAR {bs.season_year}  •  WEEK {bs.season_week}", "live": True, "accent": acc,
                              "art": self._head((bs.champion_of("WORLD") or ["hogan"])[0]), "badge": "B"})
                cards.append({"id": "universe_hub", "title": "UNIVERSE HUB", "subtitle": "Brands, Calendar, Shows & Draft",
                              "status": f"{len(bs.brands)} BRANDS  •  {len(bs.show_defs)} SHOWS", "accent": acc,
                              "art": self._belt("WORLD")})
                cards.append({"id": "new_universe", "title": "NEW UNIVERSE", "subtitle": "Start over from your career",
                              "status": "REPLACES CURRENT UNIVERSE", "accent": acc, "art": self._belt("WCW")})
            else:
                cards.append({"id": "booking", "title": "START UNIVERSE", "subtitle": "Book the whole promotion",
                              "status": "SEEDED FROM YOUR CAREER", "accent": acc, "art": self._belt("WORLD"), "badge": "B"})
                cards.append({"id": "universe_hub", "title": "UNIVERSE HUB", "subtitle": "Brands, Calendar, Shows & Draft",
                              "status": "MONDAY NIGHT WAR READY", "accent": acc, "art": self._belt("WCW")})
        elif tab == "CAREER":
            if self._career_active():
                cs = self.career_state
                cards.append({"id": "career", "title": "CONTINUE CAREER", "subtitle": cs.player_entry["name"],
                              "status": f"{cs.wins}W-{cs.losses}L  •  YEAR {cs.season_year} WEEK {cs.season_week}", "live": True,
                              "accent": acc, "art": self._head(cs.player_id)})
                cards.append({"id": "new_career", "title": "NEW CAREER", "subtitle": "Pick a new superstar",
                              "status": "ASKS BEFORE REPLACING", "accent": acc, "art": self._icon("plus", acc)})
            else:
                cards.append({"id": "career", "title": "NEW CAREER", "subtitle": "Climb the title ladders",
                              "status": "START FROM THE BOTTOM", "accent": acc, "art": self._head("bret")})
            cards.append({"id": "hall_of_fame", "title": "TROPHY CASE", "subtitle": "Hall of Fame & records",
                          "status": "MILESTONES & CLASSICS", "accent": acc, "art": self._belt("IC"), "badge": "H"})
        elif tab == "EVENTS":
            ts = self.tournament_state
            t_status, t_live, t_hero = "START A NEW BRACKET", False, "owen"
            if ts is not None and getattr(ts, "active", False):
                if ts.completed and ts.champion_id:
                    t_status, t_hero = f"KING: {ROSTER_BY_ID.get(ts.champion_id, ROSTER[0])['name']}", ts.champion_id
                else:
                    t_status, t_live = f"ROUND {ts.current_round + 1} OF {max(1, ts.total_rounds)}", True
            ps = self.ppv_state
            p_status, p_live = "BOOK A DREAM CARD", False
            if ps is not None and ps.matches:
                p_status = f"{ps.brand_name}  •  {ps.completed_count}/{len(ps.matches)} PLAYED"
                p_live = 0 < ps.completed_count < len(ps.matches)
            cards += [
                {"id": "tournament", "title": "KING OF THE RING", "subtitle": "8 or 16-man bracket", "status": t_status,
                 "live": t_live, "accent": acc, "art": self._head(t_hero), "badge": "K"},
                {"id": "ppv_show", "title": "SUPERCARD", "subtitle": "One night, one PPV card", "status": p_status,
                 "live": p_live, "accent": acc, "art": self._head("macho"), "badge": "V"},
            ]
        elif tab == "CREATE":
            cards += [
                {"id": "create_legend", "title": "CREATE-A-LEGEND", "subtitle": "Build a wrestler", "status": "NAME • LOOK • STATS • FINISHER",
                 "accent": acc, "art": self._head("isabel"), "badge": "L"},
                {"id": "hall_of_fame", "title": "HALL OF FAME", "subtitle": "Records & classics", "status": "EVERY RECORDED MATCH",
                 "accent": acc, "art": self._belt("WORLD"), "badge": "H"},
                {"id": "export_records", "title": "EXPORT RECORDS", "subtitle": "CSV & Markdown", "status": "WRITES TO EXPORTS FOLDER",
                 "accent": acc, "art": self._icon("doc", acc)},
            ]
        else:  # OPTIONS
            danger = THEME["danger"]
            cards += [
                {"id": "options", "title": "SETTINGS", "subtitle": "Video, audio, gameplay", "status": "SAVED AUTOMATICALLY",
                 "accent": acc, "art": self._icon("gear", acc)},
                {"id": "controls", "title": "CONTROLS", "subtitle": "Moves & key remap", "status": "KEYBOARD & GAMEPAD",
                 "accent": acc, "art": self._icon("pad", acc), "badge": "C"},
                {"id": "intro", "title": "OPENING SCENE", "subtitle": "Watch the intro", "status": "SKIP ANY TIME",
                 "accent": acc, "art": self._icon("play", acc), "badge": "I"},
                {"id": "quit", "title": "QUIT", "subtitle": "Exit to desktop",
                 "status": "PRESS AGAIN TO QUIT" if self.quit_armed else "SAVES ARE ON DISK", "live": self.quit_armed,
                 "accent": danger, "art": self._icon("power", danger)},
            ]
        return cards

    def _rebuild_cards(self) -> None:
        cur = self.carousel.current()
        cards = self._cards_for(self.tabs.current)
        keep = cur["id"] if cur else None
        self.carousel.cards = cards
        idx = next((i for i, c in enumerate(cards) if c["id"] == keep), None)
        if idx is not None:
            self.carousel.focus = idx
        self.carousel.focus = max(0, min(len(cards) - 1, self.carousel.focus))

    def _switch_tab(self, delta: int = 0, index: int | None = None) -> None:
        old = self.tabs.index
        if index is not None:
            self.tabs.index = index
        else:
            self.tabs.step(delta)
        if self.tabs.index != old:
            self.quit_armed = False
            self.carousel.focus = 0
            self.carousel.set_cards(self._cards_for(self.tabs.current))
            self.fade.start()

    # ------------------------------------------------------------ cursor API (used by AppShell + tests)

    def select_action(self, act_id: str) -> bool:
        for ti, (tid, _) in enumerate(MAIN_TABS):
            cards = self._cards_for(tid)
            for ci, c in enumerate(cards):
                if c["id"] == act_id:
                    if self.tabs.index != ti:
                        self.tabs.index = ti
                    self.carousel.set_cards(cards)
                    self.carousel.focus = ci
                    self.carousel.scroll = self.carousel._target_scroll()
                    return True
        return False

    def action_rect(self, act_id: str) -> pygame.Rect | None:
        """Screen rect of a card (switching to its tab without changing focus). For mouse tests."""
        for ti, (tid, _) in enumerate(MAIN_TABS):
            cards = self._cards_for(tid)
            idx = next((i for i, c in enumerate(cards) if c["id"] == act_id), -1)
            if idx >= 0:
                if self.tabs.index != ti:
                    self.tabs.index = ti
                    self.carousel.focus = 0
                    self.carousel.set_cards(cards)
                return self.carousel.card_rect(idx)
        return None

    def current_action(self) -> str:
        c = self.carousel.current()
        return str(c["id"]) if c else ""

    def move_cursor(self, dy: int, dx: int = 0) -> bool:
        if dx:
            self.quit_armed = False
            return self.carousel.move(dx)
        if dy:
            self._switch_tab(dy)
            return True
        return False

    # ------------------------------------------------------------ input

    def handle_key(self, key: int) -> str:
        """Return 'move', an action id ('play', 'booking', 'continue', ...), or ''."""
        mods = pygame.key.get_mods() if pygame.get_init() else 0
        if key in (pygame.K_LEFT, pygame.K_a):
            self.quit_armed = False
            return "move" if self.carousel.move(-1) else ""
        if key in (pygame.K_RIGHT, pygame.K_d):
            self.quit_armed = False
            return "move" if self.carousel.move(+1) else ""
        if key == pygame.K_q or (key == pygame.K_TAB and mods & pygame.KMOD_SHIFT):
            self._switch_tab(-1)
            return "move"
        if key in (pygame.K_e, pygame.K_TAB):
            self._switch_tab(+1)
            return "move"
        if key in (pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s):
            return ""
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_z, pygame.K_j):
            return self.current_action()
        if key == pygame.K_ESCAPE:
            # First ESC jumps to QUIT; a second ESC (or ENTER on it) quits.
            if self.current_action() == "quit" and self.quit_armed:
                return "quit"
            self.select_action("quit")
            self.quit_armed = True
            self._rebuild_cards()
            return "move"
        return HOME_HOTKEYS.get(key, "")

    def handle_pad_button(self, act_pad: str) -> str:
        if act_pad in ("A", "START"):
            return self.current_action()
        if act_pad == "RING":
            self._switch_tab(-1)
            return "move"
        if act_pad == "FIN":
            self._switch_tab(+1)
            return "move"
        if act_pad == "Y":
            return "controls"
        if act_pad in ("B", "BACK"):
            return self.handle_key(pygame.K_ESCAPE)
        return ""

    def handle_mouse(self, etype: int, pos: tuple[int, int], button: int = 0, wheel: int = 0) -> str:
        """Hover focuses a card; click a card to open it, a tab to switch; the wheel scrolls cards."""
        self.hover_pos = (int(pos[0]), int(pos[1]))
        if etype == pygame.MOUSEWHEEL and wheel:
            return "move" if self.carousel.move(-1 if wheel > 0 else 1) else ""
        card_i = self.carousel.hit(pos)
        if etype == pygame.MOUSEMOTION:
            if card_i is not None and card_i != self.carousel.focus:
                self.carousel.focus = card_i
                self.quit_armed = False
                return "move"
            return ""
        if etype != pygame.MOUSEBUTTONDOWN or button != 1:
            return ""
        ti = self.tabs.hit(pos)
        if ti is not None:
            self._switch_tab(index=ti)
            return "move"
        if card_i is not None:
            self.carousel.focus = card_i
            if self.current_action() == "quit" and not self.quit_armed:
                self.quit_armed = True
                self._rebuild_cards()
                return "move"
            return self.current_action()
        for rect, action in self._prompt_hits:
            if rect.collidepoint(pos):
                if action == "confirm":
                    return self.current_action()
                if action == "tabs":
                    self._switch_tab(+1)
                    return "move"
        return ""

    def update(self, dt: float, pad1, pad2=None, sfx=None) -> None:
        self.anim_time += dt
        self.fade.update(dt)
        self.carousel.update(dt, self._reduced())
        if self.axis_cooldown > 0.0:
            self.axis_cooldown = max(0.0, self.axis_cooldown - dt)
        for pad in (pad1, pad2):
            if pad is None or self.axis_cooldown > 0.0:
                continue
            dx, dy = read_menu_pad_dir(pad)
            if dx != 0 and abs(dx) >= abs(dy):
                self.carousel.move(dx)
                self.quit_armed = False
                if sfx is not None:
                    sfx.play("ui_move")
                self.axis_cooldown = 0.20
                break

    # ------------------------------------------------------------ drawing

    def _champions(self) -> list[tuple[str, str, str]]:
        out: list[tuple[str, str, str]] = []
        bs = self.booking_state
        belts = list(bs.active_belts) if self._universe_active() else ["WORLD", "IC", "TAG"]
        for bk in belts[:5]:
            if self._universe_active():
                ids = bs.champion_of(bk)
                holder = " & ".join(ROSTER_BY_ID.get(w, {"name": w})["name"] for w in ids) if ids else "VACANT"
            elif self._career_active() and self.career_state.ladders.get(bk, {}).get("champion"):
                holder = self.career_state.player_entry["name"]
            else:
                rungs = CAREER_LADDERS.get(bk, {}).get("rungs", ())
                boss = rungs[-1] if rungs else {}
                ids = [i for i in (boss.get("opp"), boss.get("partner")) if i]
                holder = " & ".join(ROSTER_BY_ID.get(i, {"name": i})["name"] for i in ids) or "VACANT"
            out.append((bk, {"WORLD": "WORLD", "IC": "INTERCONTINENTAL", "TAG": "TAG TEAM", "WCW": "WCW", "NWO": "nWo"}.get(bk, bk), holder))
        return out

    def draw(self, surf: pygame.Surface, pad_count: int = 0) -> None:
        self._rebuild_cards()
        tab = self.tabs.current
        accent = TAB_ACCENTS[tab]
        card = self.carousel.current()
        card_acc = card.get("accent", accent) if card else accent
        reduced = self._reduced()
        draw_backdrop(surf, card_acc, self.anim_time, reduced)

        # Spotlight beam behind the focused tile
        if card:
            wash = pygame.Surface((WINDOW_W, 470), pygame.SRCALPHA)
            cx = self.carousel.card_rect(self.carousel.focus).centerx
            sway = 0.0 if reduced else math.sin(self.anim_time * 0.8) * 24.0
            for k, a in ((0, 16), (60, 10), (120, 6)):
                pygame.draw.polygon(wash, (*card_acc, a), [(int(cx + sway - 40 - k // 3), 0), (int(cx + sway + 40 + k // 3), 0), (int(cx + 200 + k), 470), (int(cx - 200 - k), 470)])
            surf.blit(wash, (0, 0))

        # Header: game logotype with angled accent slab
        band = pygame.Surface((WINDOW_W, 84), pygame.SRCALPHA)
        band.fill((0, 0, 0, 150))
        surf.blit(band, (0, 0))
        draw_slant(surf, pygame.Rect(26, 14, 20, 56), THEME["accent"], 10)
        draw_slant(surf, pygame.Rect(50, 14, 8, 56), (255, 255, 255), 10)
        logo = display_font(40).render("FRONT PAGE SPORTS", True, THEME["text"])
        surf.blit(logo, (68, 6))
        surf.blit(render_spaced(font(13), "PRO WRESTLING", THEME["accent"], 5), (72, 52))
        surf.blit(render_spaced(font(10), "32-BIT ARCADE CHAMPIONSHIP EDITION", THEME["faint"], 2), (72 + render_spaced(font(13), "PRO WRESTLING", THEME["accent"], 5).get_width() + 16, 55))
        chips: list[tuple[str, tuple[int, int, int]]] = [
            (f"{pad_count} CONTROLLER{'S' if pad_count != 1 else ''}" if pad_count > 0 else "KEYBOARD & MOUSE",
             THEME["live"] if pad_count > 0 else (188, 190, 204)),
        ]
        if self.settings_store is not None:
            chips.append((f"CPU {self.settings_store.settings.ai_difficulty}", THEME["gold"]))
        x = WINDOW_W - 40
        for txt, col in chips:
            t = font(11).render(txt, True, col)
            r = pygame.Rect(x - t.get_width() - 30, 28, t.get_width() + 30, 26)
            draw_slant(surf, r, (10, 10, 14), 8, alpha=230)
            draw_slant(surf, r, col, 8, width=1)
            surf.blit(t, t.get_rect(center=r.center))
            x = r.x - 8
        draw_hgrad(surf, pygame.Rect(0, 84, WINDOW_W, 1), THEME["accent"], (30, 30, 36), 200, 0)

        self.tabs.draw(surf, accent, self.hover_pos)
        self.carousel.draw(surf, self.anim_time, reduced)
        if self.fade.active and not reduced:
            veil = pygame.Surface((WINDOW_W, self.carousel.card_h + 40), pygame.SRCALPHA)
            veil.fill((*THEME["bg"], int(255 * (1.0 - self.fade.t / self.fade.DURATION))))
            surf.blit(veil, (0, self.carousel.y - 20))

        self._draw_detail(surf, card, card_acc)

        save_err = ""
        if self.career_state is not None and getattr(self.career_state, "last_save_error", ""):
            save_err = f"CAREER SAVE WARNING: {self.career_state.last_save_error}"
        elif self.settings_store is not None and self.settings_store.last_error:
            save_err = f"SETTINGS WARNING: {self.settings_store.last_error}"
        if save_err:
            et = render_fit(font(12), save_err, (255, 138, 122), 700)
            surf.blit(et, (40, 652))
        quit_lbl = "QUIT" if self.current_action() == "quit" else "BACK"
        self._prompt_hits = draw_prompt_bar(
            surf,
            [("confirm", "SELECT"), ("tabs", "SWITCH TAB"), ("move", "BROWSE"), ("back", quit_lbl)],
            right_text="B UNIVERSE   K KING OF THE RING   V SUPERCARD   L CREATE   H HALL OF FAME   C CONTROLS",
        )

    def _draw_detail(self, surf: pygame.Surface, card: dict[str, Any] | None, acc) -> None:
        pr = pygame.Rect(40, 484, WINDOW_W - 80, 156)
        draw_panel(surf, pr, accent=acc)
        if card is None:
            return
        lw = 700
        draw_section_label(surf, pr.x + 22, pr.y + 14, str(card.get("subtitle") or "SELECTED MODE"), acc)
        surf.blit(render_fit(display_font(32), str(card["title"]).upper(), THEME["text"], lw - 30), (pr.x + 20, pr.y + 32))
        desc = CARD_INFO.get(str(card["id"]), "")
        if card["id"] == "continue":
            ct = self.continue_target()
            if ct:
                desc = f"Resume your {ct['title'].title()}: {ct['status']}."
        if card["id"] == "quit" and self.quit_armed:
            desc = "Press again to quit."
        for i, line in enumerate(wrap_text(font(15, bold=False), desc, lw - 40, 3)):
            surf.blit(font(15, bold=False).render(line, True, (206, 208, 220)), (pr.x + 22, pr.y + 80 + i * 21))

        cx0 = pr.x + lw + 10
        pygame.draw.line(surf, (52, 54, 66), (cx0 - 14, pr.y + 16), (cx0 - 14, pr.bottom - 16), 1)
        lbl = "UNIVERSE CHAMPIONS" if self._universe_active() else "CURRENT CHAMPIONS"
        draw_section_label(surf, cx0, pr.y + 14, lbl, THEME["gold"])
        champs = self._champions()
        n = max(1, len(champs))
        cw = (pr.right - 16 - cx0 - 8 * (n - 1)) // n
        for i, (bk, name, holder) in enumerate(champs):
            br = pygame.Rect(cx0 + i * (cw + 8), pr.y + 36, cw, pr.h - 50)
            tile = pygame.Surface(br.size, pygame.SRCALPHA)
            draw_vgrad(tile, tile.get_rect(), (40, 34, 18), (10, 10, 14), 200, 220)
            surf.blit(tile, br.topleft)
            pygame.draw.rect(surf, THEME["gold"], (br.x, br.bottom - 3, br.w, 3))
            draw_championship_belt(surf, pygame.Rect(br.x + 4, br.y + 6, br.w - 8, 40), bk, unlocked=True)
            nt = render_fit(font(10), name.upper(), THEME["gold"], br.w - 8)
            surf.blit(nt, (br.centerx - nt.get_width() // 2, br.y + 50))
            for j, line in enumerate(wrap_text(font(12), holder, br.w - 8, 2)):
                ht = render_fit(font(12), line.upper(), THEME["text"], br.w - 8)
                surf.blit(ht, (br.centerx - ht.get_width() // 2, br.y + 66 + j * 15))


# =============================================================================
#  3. UNIFIED OPTIONS SCREEN (WORKS FROM BOTH HOME AND LIVE IN-MATCH PAUSE!)
# =============================================================================

OPTIONS_ROWS: tuple[tuple[str, str, str], ...] = (
    ("entrances_mode", "RING ENTRANCES", "Full PPV walkout, Short card + intro, or Off for instant bell"),
    ("camera_mode", "CAMERA FRAMING (F10)", "ARCADE dynamic zoom vs WIDE classic full-ring fixed camera"),
    ("hud_mode", "MULTI-MAN HUD (F11)", "CLASSIC P1 + Target vs ALL fighters compact top strip"),
    ("show_hints", "CONTROL HINTS (H)", "Show contextual ground, ladder, tag & cage button tips"),
    ("effects_enabled", "IMPACT FX (F7)", "Hit sparks, shockwaves, smears & motion trails"),
    ("reduced_motion", "REDUCED MOTION (F6)", "Locks camera zoom, suppresses shake, flashes & mat bounce"),
    ("ai_difficulty", "CPU DIFFICULTY (F5)", "AI reaction delay, grapple pace & aggressiveness"),
    ("master_volume", "MASTER VOLUME (-/=)", "Overall game audio level"),
    ("bgm_enabled", "BACKGROUND MUSIC (F8)", "Toggle looping arena background music (Rockhouse)"),
    ("muted", "MUTE ALL AUDIO (F9)", "Silence all sound effects, crowd beds & music"),
    ("sfx_volume", "IMPACT SFX VOLUME", "Strikes, mat slams, rope snaps, ring bell & props"),
    ("crowd_volume", "ARENA CROWD VOLUME", "Living arena crowd bed, pops, near-fall oohs & boos"),
    ("open_controls", "CONTROLS & KEY REMAP", "View rules & interactively rebind Keyboard / Gamepad controls"),
    ("display_mode", "DISPLAY MODE (ALT+ENTER)", "Windowed (Resizable), Borderless Fullscreen, or Exclusive Fullscreen"),
    ("integer_scale", "INTEGER PIXEL SCALING", "Crisp whole-number pixel scaling with black matte borders"),
    ("match_view", "MATCH VIEW", "CLASSIC 2D arcade sprites, or SIM 3D: methodical 3D grappling in the broadcast arena"),
    ("grapple_loadout_mode", "GRAPPLE LOADOUTS", "CLASSIC 4-Tier universal vs SIGNATURE per-legend grapple kits"),
    ("instant_replay", "INSTANT REPLAY", "Slow-motion highlight replay on finishers & table crashes"),
    ("reset_defaults", "RESET DEFAULT SETTINGS", "Restore recommended arcade presentation & audio settings"),
    ("back", "SAVE & RETURN", "Save preferences and return to the previous screen"),
)


class OptionsScreen:
    """Discoverable, persistent Options flow usable from Home AND live inside Pause Menu."""

    def __init__(self, store: SettingsStore, from_pause: bool = False, presenter=None) -> None:
        self.store = store
        self.from_pause = from_pause
        self.presenter = presenter
        self.cursor: int = 0
        self.axis_cooldown: float = 0.0
        self.status_msg: str = ""
        self.status_timer: float = 0.0

        self.title_font = font(24)
        self.row_font = font(14)
        self.val_font = font(14)
        self.desc_font = font(12)
        self.small_font = font(12)

    def _value_text(self, key: str) -> str:
        s = self.store.settings
        if key == "entrances_mode":
            return s.entrances_mode
        if key == "camera_mode":
            return "ARCADE ZOOM" if s.camera_mode == "ARCADE" else "WIDE CLASSIC"
        if key == "hud_mode":
            return "CLASSIC RUMBLE" if s.hud_mode == "CLASSIC" else "ALL FIGHTERS"
        if key == "show_hints":
            return "ON" if s.show_hints else "OFF"
        if key == "effects_enabled":
            return "ON" if s.effects_enabled else "OFF"
        if key == "reduced_motion":
            return "ON" if s.reduced_motion else "OFF"
        if key == "ai_difficulty":
            return s.ai_difficulty
        if key == "master_volume":
            return f"{int(round(s.master_volume * 100))}%"
        if key == "bgm_enabled":
            return "ON" if s.bgm_enabled else "OFF"
        if key == "muted":
            return "MUTED" if s.muted else "UNMUTED"
        if key == "sfx_volume":
            return f"{int(round(s.sfx_volume * 100))}%"
        if key == "crowd_volume":
            return f"{int(round(s.crowd_volume * 100))}%"
        if key == "display_mode":
            return s.display_mode
        if key == "integer_scale":
            return "ON (CRISP)" if s.integer_scale else "OFF (FIT)"
        if key == "match_view":
            return s.match_view
        if key == "grapple_loadout_mode":
            return "CLASSIC 4-TIER" if s.grapple_loadout_mode == "CLASSIC" else "LEGEND SIGNATURES"
        if key == "instant_replay":
            return "ON (SLOW-MO)" if s.instant_replay else "OFF"
        return ""

    def adjust_current(self, delta: int, sim=None, sfx=None) -> str:
        """Adjust setting by delta (-1/+1) or execute button row. Returns 'changed'/'controls'/'back'/''."""
        key = OPTIONS_ROWS[self.cursor][0]
        s = self.store.settings
        changed = False

        if key == "entrances_mode":
            i = ENTRANCE_MODES.index(s.entrances_mode) if s.entrances_mode in ENTRANCE_MODES else 0
            s.entrances_mode = ENTRANCE_MODES[(i + delta) % len(ENTRANCE_MODES)]
            changed = True
        elif key == "camera_mode":
            i = CAMERA_MODES.index(s.camera_mode) if s.camera_mode in CAMERA_MODES else 0
            s.camera_mode = CAMERA_MODES[(i + delta) % len(CAMERA_MODES)]
            changed = True
        elif key == "hud_mode":
            i = HUD_MODES.index(s.hud_mode) if s.hud_mode in HUD_MODES else 0
            s.hud_mode = HUD_MODES[(i + delta) % len(HUD_MODES)]
            changed = True
        elif key == "show_hints":
            s.show_hints = not s.show_hints
            changed = True
        elif key == "effects_enabled":
            s.effects_enabled = not s.effects_enabled
            changed = True
        elif key == "reduced_motion":
            s.reduced_motion = not s.reduced_motion
            changed = True
        elif key == "ai_difficulty":
            i = AI_DIFF_OPTIONS.index(s.ai_difficulty) if s.ai_difficulty in AI_DIFF_OPTIONS else 1
            s.ai_difficulty = AI_DIFF_OPTIONS[(i + delta) % len(AI_DIFF_OPTIONS)]
            changed = True
        elif key == "master_volume":
            s.muted = False
            s.master_volume = max(0.0, min(1.0, round(s.master_volume + delta * 0.10, 2)))
            changed = True
        elif key == "bgm_enabled":
            s.bgm_enabled = not s.bgm_enabled
            changed = True
        elif key == "muted":
            s.muted = not s.muted
            changed = True
        elif key == "sfx_volume":
            s.sfx_volume = max(0.0, min(1.0, round(s.sfx_volume + delta * 0.10, 2)))
            changed = True
        elif key == "crowd_volume":
            s.crowd_volume = max(0.0, min(1.0, round(s.crowd_volume + delta * 0.10, 2)))
            changed = True
        elif key == "display_mode":
            i = DISPLAY_MODES.index(s.display_mode) if s.display_mode in DISPLAY_MODES else 0
            s.display_mode = DISPLAY_MODES[(i + delta) % len(DISPLAY_MODES)]
            changed = True
        elif key == "integer_scale":
            s.integer_scale = not s.integer_scale
            changed = True
        elif key == "match_view":
            i = MATCH_VIEWS.index(s.match_view) if s.match_view in MATCH_VIEWS else 0
            s.match_view = MATCH_VIEWS[(i + delta) % len(MATCH_VIEWS)]
            changed = True
        elif key == "grapple_loadout_mode":
            i = GRAPPLE_LOADOUT_MODES.index(s.grapple_loadout_mode) if s.grapple_loadout_mode in GRAPPLE_LOADOUT_MODES else 0
            s.grapple_loadout_mode = GRAPPLE_LOADOUT_MODES[(i + delta) % len(GRAPPLE_LOADOUT_MODES)]
            changed = True
        elif key == "instant_replay":
            s.instant_replay = not s.instant_replay
            changed = True
        elif key == "open_controls" and delta == 0:
            return "controls"
        elif key == "reset_defaults" and delta == 0:
            s.reset_defaults()
            self.status_msg = "RESTORED DEFAULT SETTINGS"
            self.status_timer = 1.8
            changed = True
        elif key == "back" and delta == 0:
            self.store.save()
            return "back"

        if changed:
            self.store.apply_to_runtime(sim=sim, sfx=sfx, presenter=self.presenter)
            ok = self.store.save()
            if not ok and self.store.last_error:
                self.status_msg = self.store.last_error
                self.status_timer = 3.0
            return "changed"
        return ""

    def handle_key(self, key: int, sim=None, sfx=None) -> str:
        if key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            self.store.save()
            return "back"
        if key in (pygame.K_UP, pygame.K_w):
            self.cursor = (self.cursor - 1) % len(OPTIONS_ROWS)
            return "move"
        if key in (pygame.K_DOWN, pygame.K_s):
            self.cursor = (self.cursor + 1) % len(OPTIONS_ROWS)
            return "move"
        if key in (pygame.K_LEFT, pygame.K_a):
            return self.adjust_current(-1, sim=sim, sfx=sfx)
        if key in (pygame.K_RIGHT, pygame.K_d):
            return self.adjust_current(+1, sim=sim, sfx=sfx)
        if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
            row_key = OPTIONS_ROWS[self.cursor][0]
            if row_key in ("open_controls", "reset_defaults", "back"):
                return self.adjust_current(0, sim=sim, sfx=sfx)
            return self.adjust_current(+1, sim=sim, sfx=sfx)
        return ""

    def handle_pad_button(self, act_pad: str, sim=None, sfx=None) -> str:
        if act_pad in ("B", "BACK"):
            self.store.save()
            return "back"
        if act_pad in ("A", "START"):
            row_key = OPTIONS_ROWS[self.cursor][0]
            if row_key in ("open_controls", "reset_defaults", "back"):
                return self.adjust_current(0, sim=sim, sfx=sfx)
            return self.adjust_current(+1, sim=sim, sfx=sfx)
        return ""

    def update(self, dt: float, pad1, sim=None, sfx=None) -> None:
        if self.status_timer > 0.0:
            self.status_timer = max(0.0, self.status_timer - dt)
        if self.axis_cooldown > 0.0:
            self.axis_cooldown = max(0.0, self.axis_cooldown - dt)
        if pad1 is not None and self.axis_cooldown <= 0.0:
            dx, dy = read_menu_pad_dir(pad1)
            if abs(dy) >= abs(dx) and dy != 0:
                self.cursor = (self.cursor + dy) % len(OPTIONS_ROWS)
                if sfx is not None:
                    sfx.play("ui_move")
                self.axis_cooldown = 0.18
            elif dx != 0:
                res = self.adjust_current(dx, sim=sim, sfx=sfx)
                if res == "changed" and sfx is not None:
                    sfx.play("ui_move")
                self.axis_cooldown = 0.20

    def draw(self, surf: pygame.Surface, as_overlay: bool = False) -> None:
        if as_overlay:
            dim = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
            dim.fill((0, 0, 0, 205))
            surf.blit(dim, (0, 0))
        else:
            draw_backdrop(surf, THEME["accent"], 0.0, True)

        hdr_title = "LIVE MATCH SETTINGS" if self.from_pause else "OPTIONS"
        crumbs = ["PAUSE", "SETTINGS"] if self.from_pause else ["MAIN MENU", "OPTIONS"]
        draw_page_header(surf, hdr_title, crumbs, THEME["accent"], [("AUTO-SAVE ON", THEME["live"])])

        row_h = 28
        y0 = 94
        lx = 56
        vx = 420
        dx = 680
        right = WINDOW_W - 56
        surf.blit(render_spaced(font(10), "SETTING", THEME["faint"], 2), (lx + 24, y0 - 2))
        surf.blit(render_spaced(font(10), "VALUE", THEME["faint"], 2), (vx, y0 - 2))
        surf.blit(render_spaced(font(10), "DESCRIPTION", THEME["faint"], 2), (dx, y0 - 2))
        y0 += 14
        for idx, (rkey, label, desc) in enumerate(OPTIONS_ROWS):
            is_sel = (idx == self.cursor)
            rr = pygame.Rect(lx, y0 + idx * row_h, right - lx, row_h - 3)
            is_action = rkey in ("open_controls", "reset_defaults", "back")
            if is_sel:
                draw_select_bar(surf, rr, THEME["accent"], 0.0, skew=8, reduced=True)
            else:
                draw_slant(surf, rr, (0, 0, 0), 8, alpha=110 if idx % 2 == 0 else 70)
            tx = rr.x + 26
            lcol = THEME["select_text"] if is_sel else (THEME["gold"] if is_action else THEME["text"])
            surf.blit(_render_fit(self.row_font, label.upper(), lcol, vx - tx - 16), (tx, rr.centery - self.row_font.get_height() // 2))

            val_s = self._value_text(rkey)
            if val_s:
                vcol = THEME["select_text"] if is_sel else (196, 200, 214)
                vt = _render_fit(self.val_font, val_s.upper(), vcol, 196)
                vcx = vx + 110
                surf.blit(vt, (vcx - vt.get_width() // 2, rr.centery - vt.get_height() // 2))
                if is_sel:
                    acc = THEME["accent"]
                    cy = rr.centery
                    pygame.draw.polygon(surf, acc, [(vx + 2, cy), (vx + 10, cy - 6), (vx + 10, cy + 6)])
                    pygame.draw.polygon(surf, acc, [(vx + 218, cy), (vx + 210, cy - 6), (vx + 210, cy + 6)])

            dcol = (70, 72, 86) if is_sel else (124, 126, 140)
            dt = _render_fit(self.desc_font, desc, dcol, right - dx - 20)
            surf.blit(dt, (dx, rr.centery - dt.get_height() // 2))

        msg = self.status_msg if self.status_timer > 0.0 else self.store.last_error
        if msg:
            is_err = ("error" in msg.lower()) or ("could not" in msg.lower()) or ("invalid" in msg.lower())
            col = THEME["danger"] if is_err else THEME["live"]
            mt = _render_fit(self.small_font, msg.upper(), col, WINDOW_W - 200)
            surf.blit(mt, (WINDOW_W // 2 - mt.get_width() // 2, WINDOW_H - 62))

        draw_prompt_bar(
            surf,
            [("move", "SELECT"), ("confirm", "CHANGE"), ("back", "SAVE & BACK")],
            right_text="LEFT / RIGHT ALSO CHANGES VALUES  •  SAVED TO GAME_SETTINGS.JSON",
        )


# =============================================================================
#  4. CONTROLS & MATCH RULES GUIDE (LIVE BINDINGS)
# =============================================================================

REMAP_COLS: tuple[str, ...] = ("P1", "P2", "GAMEPAD")
REMAP_ROWS: tuple[tuple[str, str], ...] = (
    ("A", "Punch / Combo / Pick Up"),
    ("B", "Kick / Stomp / Dropkick"),
    ("X", "Grapple / Pin / Chair / Rope"),
    ("Y", "Run / Climb / Elbow Drop"),
    ("GUARD", "Guard / Parry / Clinch Knee"),
    ("RING", "Apron / Ring In-Out / Tag"),
    ("FIN", "Signature Finisher (100%)"),
    ("TARGET", "Switch Target Lock"),
    ("TAUNT", "Taunt / Crowd Pop"),
    ("DEADZONE", "Analog Stick Deadzone"),
    ("RESET", "Reset Default Controls"),
)


class ControlsScreen:
    """Interactive controller + keyboard remapper & match rules guide accessible from Home, Options & Pause."""

    def __init__(self, bindings) -> None:
        self.bindings = bindings
        self.cursor: int = 0
        self.col_idx: int = 0  # 0=P1, 1=P2, 2=GAMEPAD
        self.capturing: bool = False
        self.status_msg: str = ""
        self.status_timer: float = 0.0
        self.axis_cooldown: float = 0.0
        self.title_font = font(24)
        self.sec_font = font(15)
        self.row_font = font(13)
        self.small_font = font(12)

    @property
    def active_col(self) -> str:
        return REMAP_COLS[self.col_idx]

    def _set_status(self, msg: str, dur: float = 2.0) -> None:
        self.status_msg = msg
        self.status_timer = dur

    def _save_bindings(self, ok_msg: str) -> None:
        if hasattr(self.bindings, "save"):
            ok = self.bindings.save()
            if not ok and getattr(self.bindings, "last_error", ""):
                self._set_status(self.bindings.last_error, 3.0)
                return
        self._set_status(ok_msg, 2.0)

    def handle_key(self, key: int) -> str:
        if self.capturing:
            if key == pygame.K_ESCAPE:
                self.capturing = False
                self._set_status("REBIND CANCELLED", 1.4)
                return "move"
            if self.active_col in ("P1", "P2"):
                act_id = REMAP_ROWS[self.cursor][0]
                if hasattr(self.bindings, "rebind_key") and self.bindings.rebind_key(self.active_col, act_id, key):
                    self.capturing = False
                    self._save_bindings(f"BOUND {self.active_col} {act_id} -> {_key_label(key)}")
                    return "changed"
                self._set_status("KEY RESERVED — CHOOSE ANOTHER KEY (ESC CANCEL)", 1.8)
                return "move"
            self._set_status("PRESS A GAMEPAD BUTTON (OR ESC TO CANCEL)", 1.6)
            return "move"

        if key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            return "back"
        if key in (pygame.K_UP, pygame.K_w):
            self.cursor = (self.cursor - 1) % len(REMAP_ROWS)
            return "move"
        if key in (pygame.K_DOWN, pygame.K_s):
            self.cursor = (self.cursor + 1) % len(REMAP_ROWS)
            return "move"
        if key in (pygame.K_LEFT, pygame.K_a):
            row_id = REMAP_ROWS[self.cursor][0]
            if row_id == "DEADZONE" and hasattr(self.bindings, "set_deadzone"):
                dz = self.bindings.set_deadzone(self.bindings.deadzone - 0.02)
                self._save_bindings(f"ANALOG DEADZONE: {int(round(dz * 100))}%")
                return "changed"
            self.col_idx = (self.col_idx - 1) % len(REMAP_COLS)
            return "move"
        if key in (pygame.K_RIGHT, pygame.K_d):
            row_id = REMAP_ROWS[self.cursor][0]
            if row_id == "DEADZONE" and hasattr(self.bindings, "set_deadzone"):
                dz = self.bindings.set_deadzone(self.bindings.deadzone + 0.02)
                self._save_bindings(f"ANALOG DEADZONE: {int(round(dz * 100))}%")
                return "changed"
            self.col_idx = (self.col_idx + 1) % len(REMAP_COLS)
            return "move"
        if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
            row_id = REMAP_ROWS[self.cursor][0]
            if row_id == "RESET":
                if hasattr(self.bindings, "reset_defaults"):
                    self.bindings.reset_defaults()
                    self._save_bindings("RESTORED DEFAULT CONTROLS!")
                return "changed"
            if row_id == "DEADZONE":
                if hasattr(self.bindings, "set_deadzone"):
                    nxt = 0.12 if self.bindings.deadzone >= 0.40 else (self.bindings.deadzone + 0.04)
                    dz = self.bindings.set_deadzone(nxt)
                    self._save_bindings(f"ANALOG DEADZONE: {int(round(dz * 100))}%")
                return "changed"
            if self.active_col == "GAMEPAD" and row_id == "GUARD":
                self._set_status("GAMEPAD GUARD USES LT / RT TRIGGERS", 1.8)
                return "move"
            self.capturing = True
            self._set_status(f"PRESS NEW {'BUTTON' if self.active_col == 'GAMEPAD' else 'KEY'} FOR {self.active_col} {row_id} (ESC CANCEL)", 4.0)
            return "move"
        return ""

    def handle_raw_pad_button(self, raw_button: int) -> str:
        """Capture a raw gamepad button index during interactive remapping."""
        if not self.capturing:
            return ""
        if self.active_col != "GAMEPAD":
            self.capturing = False
            self._set_status("SWITCH TO GAMEPAD COLUMN TO REBIND PAD BUTTONS", 1.8)
            return "move"
        row_id = REMAP_ROWS[self.cursor][0]
        if hasattr(self.bindings, "rebind_gamepad") and self.bindings.rebind_gamepad(row_id, int(raw_button)):
            self.capturing = False
            self._save_bindings(f"BOUND GAMEPAD {row_id} -> BTN {int(raw_button)}")
            return "changed"
        self.capturing = False
        return "move"

    def handle_pad_button(self, act_pad: str, raw_button: int | None = None) -> str:
        if self.capturing:
            if raw_button is not None:
                return self.handle_raw_pad_button(raw_button)
            self.capturing = False
            return "move"
        if act_pad in ("B", "BACK"):
            return "back"
        if act_pad in ("A", "START"):
            return self.handle_key(pygame.K_RETURN)
        if act_pad == "X":
            self.col_idx = (self.col_idx + 1) % len(REMAP_COLS)
            return "move"
        return ""

    def update(self, dt: float, pad1=None, sfx=None) -> None:
        if self.status_timer > 0.0:
            self.status_timer = max(0.0, self.status_timer - dt)
        if self.axis_cooldown > 0.0:
            self.axis_cooldown = max(0.0, self.axis_cooldown - dt)
        if self.capturing or pad1 is None or self.axis_cooldown > 0.0:
            return
        dx, dy = read_menu_pad_dir(pad1)
        if abs(dy) >= abs(dx) and dy != 0:
            self.cursor = (self.cursor + dy) % len(REMAP_ROWS)
            if sfx is not None:
                sfx.play("ui_move")
            self.axis_cooldown = 0.18
        elif dx != 0:
            res = self.handle_key(pygame.K_RIGHT if dx > 0 else pygame.K_LEFT)
            if res and sfx is not None:
                sfx.play("ui_move")
            self.axis_cooldown = 0.20

    def draw(self, surf: pygame.Surface, as_overlay: bool = False) -> None:
        if as_overlay:
            dim = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
            dim.fill((0, 0, 0, 215))
            surf.blit(dim, (0, 0))
        else:
            draw_backdrop(surf, THEME["accent"], 0.0, True)
        panel = pygame.Rect(52, 20, WINDOW_W - 104, WINDOW_H - 40)

        draw_slant(surf, pygame.Rect(panel.x - 6, panel.y + 18, 14, 34), THEME["accent"], 8)
        surf.blit(render_spaced(font(11), "CONTROLS  /  LIVE REMAP  /  MATCH RULES", THEME["dim"], 2), (panel.x + 18, panel.y + 4))
        ht = display_font(32).render("CONTROLS", True, THEME["text"])
        surf.blit(ht, (panel.x + 16, panel.y + 16))
        sub = self.small_font.render(
            "LEFT/RIGHT: SWITCH COLUMN (P1 / P2 / GAMEPAD)  •  ENTER / A: REBIND ACTION  •  AUTO-SAVES TO CONTROLS.JSON",
            True, THEME["dim"],
        )
        surf.blit(sub, (panel.x + 24 + ht.get_width() + 20, panel.y + 34))
        draw_hgrad(surf, pygame.Rect(panel.x, panel.y + 62, panel.w, 1), THEME["accent"], (40, 40, 48), 220, 0)

        p1k = self.bindings.p1_keys
        p2k = self.bindings.p2_keys
        gpad = self.bindings.gamepad

        def fmt_keys(kmap: dict, act: str) -> str:
            ks = kmap.get(act, [])
            return " / ".join(_key_label(k) for k in ks[:2]) if ks else "-"

        col1 = pygame.Rect(panel.x + 20, panel.y + 72, int((panel.w - 56) * 0.54), 392)
        col2 = pygame.Rect(col1.right + 16, panel.y + 72, panel.right - 20 - (col1.right + 16), 392)
        for box, hdr, bcol in (
            (col1, "INTERACTIVE REMAP TABLE (WASD / ARROWS / STICK MOVE)", (248, 214, 58)),
            (col2, "MATCH MODES & 4-TIER / REAR GRAPPLE RULES", (112, 232, 174)),
        ):
            draw_panel(surf, box, accent=bcol)
            surf.blit(_render_fit(self.sec_font, hdr, bcol, box.w - 24), (box.x + 12, box.y + 8))

        # Column headers inside remap table
        c_p1_x = col1.x + 230
        c_p2_x = col1.x + 362
        c_gp_x = col1.x + 482
        for ci, (cx, cname) in enumerate(((c_p1_x, "P1 KEYS"), (c_p2_x, "P2 KEYS"), (c_gp_x, "GAMEPAD"))):
            is_c = (ci == self.col_idx)
            pill = pygame.Rect(cx - 6, col1.y + 32, 114 if ci < 2 else (col1.right - cx - 6), 20)
            if is_c:
                draw_slant(surf, pill, THEME["select"], 6)
            else:
                draw_slant(surf, pill, (0, 0, 0), 6, alpha=150)
            ct = self.small_font.render(cname, True, THEME["select_text"] if is_c else THEME["dim"])
            surf.blit(ct, (pill.centerx - ct.get_width() // 2, pill.y + 2))

        ry = col1.y + 58
        for ridx, (act_id, desc_s) in enumerate(REMAP_ROWS):
            sel = (ridx == self.cursor)
            rr = pygame.Rect(col1.x + 8, ry, col1.w - 16, 28)
            if sel and self.capturing:
                draw_slant(surf, rr, (90, 16, 24), 8)
                draw_slant(surf, rr, THEME["danger"], 8, width=2)
            elif sel:
                draw_slant(surf, rr, (56, 58, 74), 8)
                draw_slant(surf, pygame.Rect(rr.x, rr.y, 12, rr.h), THEME["accent"], 8)
            else:
                draw_slant(surf, rr, (0, 0, 0), 8, alpha=110)

            lbl_s = f"> {act_id}: {desc_s}" if sel else f"  {act_id}: {desc_s}"
            if act_id in ("DEADZONE", "RESET"):
                lbl_s = f"> {desc_s}" if sel else f"  {desc_s}"
            surf.blit(_render_fit(self.row_font, lbl_s.replace("> ", "  "), THEME["text"] if sel else (214, 216, 228), 200), (rr.x + 14, rr.y + 5))

            if act_id == "DEADZONE":
                dz_s = f"<  {int(round(self.bindings.deadzone * 100))}%  >" if sel else f"{int(round(self.bindings.deadzone * 100))}%"
                surf.blit(self.row_font.render(dz_s, True, (118, 242, 178)), (c_p1_x, rr.y + 5))
            elif act_id == "RESET":
                rs = "PRESS ENTER / A TO RESTORE DEFAULTS" if sel else "Restore controls.json defaults"
                surf.blit(_render_fit(self.small_font, rs, (255, 196, 128) if sel else (146, 162, 186), col1.right - c_p1_x - 12), (c_p1_x, rr.y + 6))
            else:
                p1_s = "[PRESS KEY]" if (sel and self.capturing and self.active_col == "P1") else fmt_keys(p1k, act_id)
                p2_s = "[PRESS KEY]" if (sel and self.capturing and self.active_col == "P2") else fmt_keys(p2k, act_id)
                gp_s = (
                    "LT / RT" if act_id == "GUARD" else (
                        "[PRESS BTN]" if (sel and self.capturing and self.active_col == "GAMEPAD") else f"BTN {gpad.get(act_id, '-')}"
                    )
                )
                for ci, (cx, txt_s) in enumerate(((c_p1_x, p1_s), (c_p2_x, p2_s), (c_gp_x, gp_s))):
                    hi = sel and (ci == self.col_idx)
                    tc = (255, 132, 112) if (hi and self.capturing) else ((255, 244, 152) if hi else (178, 212, 244))
                    surf.blit(_render_fit(self.small_font, txt_s, tc, 112), (cx, rr.y + 6))
            ry += 30

        rules_rows = [
            ("4-TIER FRONT GRAPPLE", "Defender DMG unlocks tiers: LOW(0-32%), MED(33-65%), HIGH(66-84%), CRIT(85%+): Razor's Edge, Spear, F5!"),
            ("REAR WAISTLOCK GRAPPLE", "Grab opponent from behind for Rear Moves: A: Suplex/Back Drop  B: Atomic Drop  X: Heel/Sig  Y: Whip!"),
            ("LEGEND TRAITS & WEIGHT", "Hogan/Warrior/Cena Hulk Up! Cruisers strain lifting fresh Super-Heavies when fatigued. Enable Signature Loadouts in Options!"),
            ("PINFALL & SUBMISSION", "Downed foe + X to Pin. Hit green zone on A/B/X/Y to kick out! Foot near ropes = Rope Break."),
            ("TAG / CAGE / LADDER", "Tag: Top Corner + LB/E (Hot Tag >=70%). Cage: Pin/Sub only + Y Climb Dive. Ladder: X Pick Up, Y Setup/Climb."),
            ("ROYAL RUMBLE (10 / 20 / 30 LEGENDS)", "Max 6 in ring. X near ropes = Over-the-Top struggle, or blast weakened foes over with running/finisher hits."),
        ]
        ry2 = col2.y + 38
        for hdr_s, body_s in rules_rows:
            draw_slant(surf, pygame.Rect(col2.x + 12, ry2 + 3, 6, 12), THEME["accent"], 3)
            surf.blit(self.row_font.render(hdr_s, True, THEME["text"]), (col2.x + 24, ry2))
            surf.blit(_render_fit(self.small_font, body_s, (206, 218, 234), col2.w - 24), (col2.x + 12, ry2 + 18))
            ry2 += 56

        # Bottom quick-shortcuts + live status bar
        sh_r = pygame.Rect(panel.x + 20, col1.bottom + 12, panel.w - 40, 126)
        sh_r.h = 104
        draw_panel(surf, sh_r, accent=THEME["gold"])
        surf.blit(self.sec_font.render("QUICK SHORTCUTS (ALSO IN OPTIONS / PAUSE)", True, THEME["gold"]), (sh_r.x + 14, sh_r.y + 8))
        shortcuts = [
            "START / P / ESC: Pause    •    ALT+ENTER: Windowed / Borderless Fullscreen    •    F5: CPU Diff    •    F6: Reduced Motion    •    F7: FX",
            "F8: Music On/Off    •    F9: Mute    •    - / =: Volume    •    F10: Camera (Arcade/Wide)    •    F11: Multi-Man HUD    •    H: Hints",
            "TRAINING RING: F1 Boxes  •  F2 Dummy  •  F3 Reset  •  F4 100% Finisher  •  1/2/3/4: Dummy Tier (0/45/75/90%)  •  5: Pin Kick-Out Drill",
        ]
        for si, line in enumerate(shortcuts):
            surf.blit(_render_fit(self.small_font, line, (198, 200, 214), sh_r.w - 28), (sh_r.x + 14, sh_r.y + 32 + si * 22))

        if self.status_timer > 0.0 and self.status_msg:
            st_c = (255, 138, 118) if ("ERROR" in self.status_msg.upper() or "RESERVED" in self.status_msg.upper()) else (118, 244, 168)
            st_t = _render_fit(self.row_font, self.status_msg, st_c, panel.w - 48)
            surf.blit(st_t, (panel.centerx - st_t.get_width() // 2, WINDOW_H - 66))

        draw_prompt_bar(surf, [("move", "ACTION / COLUMN"), ("confirm", "REBIND"), ("back", "SAVE & RETURN")])


# =============================================================================
#  5. IN-MATCH PAUSE MENU OVERLAY
# =============================================================================

PAUSE_ITEMS: tuple[tuple[str, str], ...] = (
    ("resume", "RESUME MATCH"),
    ("controls", "CONTROLS & REMAP"),
    ("settings", "SETTINGS"),
    ("restart", "RESTART MATCH"),
    ("exit", "EXIT MATCH"),
)


class PauseMenuOverlay:
    """Controller + Keyboard Pause Menu with sub-screens (Controls, Settings) and Safe Confirmations."""

    def __init__(self, settings_store: SettingsStore, bindings, presenter=None) -> None:
        self.store = settings_store
        self.bindings = bindings
        self.active: bool = False
        self.cursor: int = 0
        self.subview: str = "menu"  # "menu", "controls", "settings", "confirm"
        self.reason_banner: str = ""  # e.g., "CONTROLLER DISCONNECTED" or "WINDOW UNFOCUSED"
        self.axis_cooldown: float = 0.0
        self.options_ui = OptionsScreen(settings_store, from_pause=True, presenter=presenter)
        self.controls_ui = ControlsScreen(bindings)
        self.confirm_ui: ConfirmDialog | None = None

        self.title_font = font(26)
        self.item_font = font(18)
        self.sub_font = font(13)
        self.small_font = font(12)

    def open(self, reason: str = "") -> None:
        self.active = True
        self.cursor = 0
        self.subview = "menu"
        self.confirm_ui = None
        self.reason_banner = reason
        self.axis_cooldown = 0.16

    def close(self) -> None:
        self.active = False
        self.subview = "menu"
        self.confirm_ui = None
        self.reason_banner = ""

    def _activate_menu_row(self, exit_target_label: str = "Match Setup") -> str:
        act = PAUSE_ITEMS[self.cursor][0]
        if act == "resume":
            self.close()
            return "resume"
        if act == "controls":
            self.subview = "controls"
            return "subview"
        if act == "settings":
            self.options_ui.cursor = 0
            self.subview = "settings"
            return "subview"
        if act == "restart":
            self.confirm_ui = ConfirmDialog(
                title="RESTART ACTIVE MATCH?",
                lines=[
                    "Restart this bout from the opening bell?",
                    "Current unfinished match progress will be reset.",
                ],
                confirm_label="RESTART MATCH",
                cancel_label="KEEP PLAYING",
                action_id="restart",
                danger=True,
                default_confirm=False,
            )
            self.subview = "confirm"
            return "subview"
        if act == "exit":
            self.confirm_ui = ConfirmDialog(
                title="LEAVE ACTIVE MATCH?",
                lines=[
                    f"Return to {exit_target_label}?",
                    "Unfinished match progress will not be recorded.",
                ],
                confirm_label="LEAVE MATCH",
                cancel_label="STAY IN MATCH",
                action_id="exit",
                danger=True,
                default_confirm=False,
            )
            self.subview = "confirm"
            return "subview"
        return ""

    def handle_key(self, key: int, sim=None, sfx=None, exit_target_label: str = "Match Setup") -> str:
        """Returns: 'resume', 'restart', 'exit', 'move', 'subview', 'changed', or ''."""
        if not self.active:
            return ""
        if self.subview == "controls":
            res_c = self.controls_ui.handle_key(key)
            if res_c == "back":
                self.subview = "menu"
                return "subview"
            return res_c
        if self.subview == "settings":
            res = self.options_ui.handle_key(key, sim=sim, sfx=sfx)
            if res == "back":
                self.subview = "menu"
                return "subview"
            if res == "controls":
                self.subview = "controls"
                return "subview"
            return res
        if self.subview == "confirm" and self.confirm_ui is not None:
            res = self.confirm_ui.handle_key(key)
            if res == "confirm":
                aid = self.confirm_ui.action_id
                self.close()
                return aid
            if res == "cancel":
                self.confirm_ui = None
                self.subview = "menu"
                return "subview"
            return res

        # Main Pause menu
        if key in (pygame.K_ESCAPE, pygame.K_p, pygame.K_PAUSE):
            self.close()
            return "resume"
        if key in (pygame.K_UP, pygame.K_w):
            self.cursor = (self.cursor - 1) % len(PAUSE_ITEMS)
            return "move"
        if key in (pygame.K_DOWN, pygame.K_s):
            self.cursor = (self.cursor + 1) % len(PAUSE_ITEMS)
            return "move"
        if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
            return self._activate_menu_row(exit_target_label=exit_target_label)
        return ""

    def handle_pad_button(self, act_pad: str, sim=None, sfx=None, exit_target_label: str = "Match Setup", raw_button: int | None = None) -> str:
        if not self.active:
            return ""
        if self.subview == "controls":
            res_c = self.controls_ui.handle_pad_button(act_pad, raw_button=raw_button)
            if res_c == "back":
                self.subview = "menu"
                return "subview"
            return res_c
        if self.subview == "settings":
            res = self.options_ui.handle_pad_button(act_pad, sim=sim, sfx=sfx)
            if res == "back":
                self.subview = "menu"
                return "subview"
            if res == "controls":
                self.subview = "controls"
                return "subview"
            return res
        if self.subview == "confirm" and self.confirm_ui is not None:
            res = self.confirm_ui.handle_pad_button(act_pad)
            if res == "confirm":
                aid = self.confirm_ui.action_id
                self.close()
                return aid
            if res == "cancel":
                self.confirm_ui = None
                self.subview = "menu"
                return "subview"
            return res

        if act_pad in ("B", "BACK", "START"):
            if act_pad == "START" or act_pad in ("B", "BACK"):
                self.close()
                return "resume"
        if act_pad == "A":
            return self._activate_menu_row(exit_target_label=exit_target_label)
        return ""

    def update(self, dt: float, pad1, pad2=None, sim=None, sfx=None) -> None:
        if not self.active:
            return
        if self.subview == "controls":
            self.controls_ui.update(dt, pad1, sfx=sfx)
            return
        if self.subview == "settings":
            self.options_ui.update(dt, pad1, sim=sim, sfx=sfx)
            return
        if self.subview == "confirm" and self.confirm_ui is not None:
            self.confirm_ui.update(dt, pad1, sfx=sfx)
            return
        if self.subview != "menu":
            return
        if self.axis_cooldown > 0.0:
            self.axis_cooldown = max(0.0, self.axis_cooldown - dt)
        for pad in (pad1, pad2):
            if pad is None or self.axis_cooldown > 0.0:
                continue
            _, dy = read_menu_pad_dir(pad)
            if dy != 0:
                self.cursor = (self.cursor + dy) % len(PAUSE_ITEMS)
                if sfx is not None:
                    sfx.play("ui_move")
                self.axis_cooldown = 0.20
                break

    def draw(self, surf: pygame.Surface, match_label: str = "", arena_label: str = "") -> None:
        if not self.active:
            return
        if self.subview == "controls":
            self.controls_ui.draw(surf, as_overlay=True)
            return
        if self.subview == "settings":
            self.options_ui.draw(surf, as_overlay=True)
            return

        # Darken the frozen match and dock a broadcast-style menu column on the left
        dim = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 120))
        surf.blit(dim, (0, 0))
        col_w = 500
        side = pygame.Surface((col_w + 220, WINDOW_H), pygame.SRCALPHA)
        side.fill((8, 8, 12, 238), pygame.Rect(0, 0, col_w - 40, WINDOW_H))
        draw_hgrad(side, pygame.Rect(col_w - 40, 0, 260, WINDOW_H), (8, 8, 12), (8, 8, 12), 238, 0)
        surf.blit(side, (0, 0))
        draw_slant(surf, pygame.Rect(col_w - 44, 0, 5, WINDOW_H), THEME["accent"], 120, alpha=170)

        x0 = 64
        draw_slant(surf, pygame.Rect(x0 - 22, 98, 14, 54), THEME["accent"], 8)
        surf.blit(render_spaced(font(11), "MATCH SUSPENDED", THEME["accent"], 3), (x0, 80))
        surf.blit(display_font(56).render("PAUSED", True, THEME["text"]), (x0, 92))
        sub_s = f"{match_label}  •  {arena_label}" if (match_label and arena_label) else (match_label or "ACTION SUSPENDED")
        st = _render_fit(self.sub_font, sub_s.upper(), THEME["dim"], col_w - 100)
        surf.blit(st, (x0 + 2, 162))

        y0 = 204
        if self.reason_banner:
            rb = pygame.Rect(x0, 194, col_w - 110, 26)
            draw_slant(surf, rb, (70, 14, 20), 8, alpha=230)
            draw_slant(surf, pygame.Rect(rb.x, rb.y, 12, rb.h), THEME["danger"], 8)
            rt = _render_fit(self.small_font, self.reason_banner.upper(), (255, 214, 190), rb.w - 30)
            surf.blit(rt, (rb.x + 20, rb.centery - rt.get_height() // 2))
            y0 = 238

        for idx, (aid, label) in enumerate(PAUSE_ITEMS):
            sel = (idx == self.cursor)
            ir = pygame.Rect(x0, y0 + idx * 54, col_w - 110, 44)
            is_danger = aid in ("restart", "exit")
            if sel:
                draw_select_bar(surf, ir, THEME["danger"] if is_danger else THEME["accent"], pygame.time.get_ticks() / 1000.0)
                tc = THEME["select_text"]
            else:
                draw_slant(surf, ir, (255, 255, 255), SKEW, alpha=14)
                tc = (236, 160, 160) if is_danger else THEME["text"]
            it = self.item_font.render(label.upper(), True, tc)
            surf.blit(it, (ir.x + SKEW + 26, ir.centery - it.get_height() // 2))

        draw_prompt_bar(surf, [("move", "SELECT"), ("confirm", "CONFIRM"), ("back", "RESUME")], right_text="START / P ALSO RESUMES")

        if self.subview == "confirm" and self.confirm_ui is not None:
            self.confirm_ui.draw(surf)
