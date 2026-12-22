"""WRC22: the Royal Rumble as its own mode: 1-4 players each pick a wrestler, then all start in the ring.

Follows the arcade app's Rumble select (D:/RomanWrestleFest): a 1P-4P switch, a strip of player slots
and one shared roster grid the players pick from in turn. Exhibition keeps its one-player Rumble.
"""
from __future__ import annotations

import random

import multiplayer3d as MP

RUMBLE_SIZES = MP.RUMBLE_SIZES


class RumbleSelect:
    def __init__(self) -> None:
        self.players = 1
        self.size_idx = 1                     # 20-man
        self.picking = 0                      # whose turn it is
        self.cursor = 0
        self.picks: list[int | None] = [None]
        self.note = ""

    @property
    def size(self) -> int:
        return RUMBLE_SIZES[self.size_idx % len(RUMBLE_SIZES)]

    def open(self) -> None:
        self.set_players(self.players)

    def set_players(self, n: int) -> None:
        self.players = max(1, min(4, int(n)))
        self.picks = [None] * self.players
        self.picking = 0
        self.note = ""

    def cycle_size(self) -> None:
        self.size_idx = (self.size_idx + 1) % len(RUMBLE_SIZES)

    def taken(self) -> set[int]:
        return {p for i, p in enumerate(self.picks) if p is not None and i != self.picking}

    def _step(self, n: int, d: int) -> None:
        """Move the cursor by d, on past wrestlers another player has."""
        for _ in range(n):
            self.cursor = (self.cursor + d) % n
            if self.cursor not in self.taken():
                return

    def _settle(self, n: int) -> None:
        if self.cursor % n in self.taken():
            self._step(n, 1)

    def missing_pads(self, pad_count: int) -> list[int]:
        """The players (0-based) with neither a keyboard side nor a controller."""
        seats = MP.seat_pads(self.players, pad_count)
        return [i for i in range(self.players) if i >= 2 and seats[i] is None]

    def press(self, kind: str, n: int, pad_count: int) -> str | None:
        """One menu press. Returns "back" (leave the screen), "start" (every player has picked) or None."""
        self.note = ""
        cols = (n + 1) // 2 if n >= 13 else n
        if kind in ("left", "right"):
            self._step(n, -1 if kind == "left" else 1)
        elif kind in ("up", "down"):
            cand = self.cursor + (cols if kind == "down" else -cols)
            if not 0 <= cand < n:
                cand = self.cursor + (-cols if kind == "down" else cols)
            if 0 <= cand < n:
                self.cursor = cand
                self._settle(n)
        elif kind == "resume":                # R: random
            self.cursor = random.choice([i for i in range(n) if i not in self.taken()])
        elif kind in ("menu_lb", "menu_rb"):
            self.set_players((self.players - 1 + (1 if kind == "menu_rb" else -1)) % 4 + 1)
        elif kind.startswith("players_"):
            self.set_players(int(kind[8:]))
        elif kind == "ok":
            self.picks[self.picking] = self.cursor
            if None in self.picks:
                self.picking = self.picks.index(None)
                self._settle(n)
                return None
            return self._start(pad_count)
        elif kind == "start":                 # the button: whoever has not picked gets a random wrestler
            if self.picks[self.picking] is None:
                self.picks[self.picking] = self.cursor
            for i, p in enumerate(self.picks):
                if p is None:
                    self.picks[i] = random.choice([k for k in range(n) if k not in self.picks])
            return self._start(pad_count)
        elif kind == "back":
            if self.picking == 0:
                return "back"
            self.picking -= 1
            self.cursor = self.picks[self.picking]
            self.picks[self.picking] = None
        return None

    def _start(self, pad_count: int) -> str | None:
        gone = self.missing_pads(pad_count)
        if gone:
            self.note = " & ".join(f"P{i + 1}" for i in gone) + (" NEEDS" if len(gone) == 1 else " NEED") + " A CONTROLLER"
            return None
        return "start"

    def click(self, act: str, pay, n: int, pad_count: int) -> str | None:
        if act == "rr_players":
            self.set_players(int(pay))
        elif act == "rr_size":
            self.cycle_size()
        elif act == "rr_start":
            return self.press("start", n, pad_count)
        elif act == "ex_cycle_wrestler":
            return self.press("left" if int(pay) < 0 else "right", n, pad_count)
        elif act == "ex_pick_wrestler" and int(pay) not in self.taken():
            again = int(pay) == self.cursor or self.players > 1     # one player: click to look, again to pick
            self.cursor = int(pay)
            if again:
                return self.press("ok", n, pad_count)
        return None

    def draw(self, menu, surf, t: float, pad_count: int, mouse_pos=(-1, -1)) -> None:
        from render3d.hud3d import SIDE_COL
        from ui_mouse import draw_pill_button, draw_tooltip
        pg, UI = menu.pg, menu.UI
        menu.hits.clear()
        menu.mouse_pos = mouse_pos
        UI.veil(surf, 158)
        UI.header(surf, "ROYAL RUMBLE", f"{self.size}-MAN  \u2022  OVER THE TOP ROPE  \u2022  LAST ONE STANDING WINS")

        def pill(rect, label, act, pay, accent, tip, active=False, px=11):
            r = pg.Rect(rect)
            draw_pill_button(surf, pg, UI, r, label, hovered=r.collidepoint(mouse_pos), active=active,
                             accent=accent, text_size=px, radius=5)
            menu.hits.add(r, act, pay, priority=5, tooltip=tip)

        pill((28, 54, 96, 26), "< MENU", "ex_back_main", None, (56, 62, 78), "Return to Main Menu", px=10)
        for k in range(1, 5):
            act_k = k == self.players
            pill((468 + (k - 1) * 88, 54, 80, 26), f"{k} PLAYER{'S' if k > 1 else ''}", "rr_players", k,
                 UI.CRIMSON if act_k else (56, 62, 78), f"{k}-player Rumble (key {k})", active=act_k, px=10)
        pill((1252 - 168 - 134, 54, 126, 26), f"SIZE: {self.size}-MAN  v", "rr_size", None, (62, 68, 84),
             "Click or press F10: 10, 20 or 30 wrestlers", px=10)
        pill((1252 - 168, 54, 168, 26), "START RUMBLE >", "rr_start", None, (42, 146, 78),
             "Choose the ring; unpicked players get a random wrestler")

        # Player slots
        ids = [e["id"] for e in menu.legends]
        n = len(ids)
        seats = MP.seat_pads(self.players, pad_count)
        w, gap, h = 292, 16, 334
        x0 = 640 - (self.players * w + (self.players - 1) * gap) // 2
        for i in range(self.players):
            col = SIDE_COL[f"P{i + 1}"]
            turn = i == self.picking
            box = pg.Rect(x0 + i * (w + gap), 94, w, h)
            UI.panel(surf, box, alpha=172 if turn else 122, radius=12, edge=UI.GOLD if turn else UI.CARD_EDGE, top_rule=col)
            if turn:
                pg.draw.rect(surf, UI.GOLD, box.inflate(6, 6), 2, border_radius=15)
            UI.tag(surf, box.left + 14, box.top + 20, f"PLAYER {i + 1}", col, 13)
            idx = self.cursor % n if turn else self.picks[i]
            if idx is None:
                UI.text(surf, box.centerx, box.centery - 16, "?", 104, (74, 84, 116), "ExtraBold", anchor="center")
                UI.text(surf, box.centerx, box.bottom - 52, "WAITING TO PICK", 15, UI.MUTED, "ExtraBold", anchor="center")
            else:
                UI.tag(surf, box.right - 12, box.top + 20, "CHOOSING" if turn else "READY",
                       UI.GOLD if turn else (34, 148, 84), 11, anchor="midright")
                hero = menu._hero(ids[idx], 226)
                if hero is not None:
                    surf.blit(hero, hero.get_rect(midbottom=(box.centerx, box.bottom - 66)))
                nm = menu._name(ids[idx])[0]
                px = 22
                while px > 12 and UI.text_w(nm, px, "ExtraBold") > box.w - 20:
                    px -= 1
                UI.text(surf, box.centerx, box.bottom - 48, nm, px, UI.WHITE, "ExtraBold", anchor="center")
            missing = i >= 2 and seats[i] is None
            UI.text(surf, box.centerx, box.bottom - 20, MP.seat_label(i, seats[i]), 11,
                    UI.ORANGE if missing else UI.MUTED, "SemiBold", anchor="center", shadow=False)

        menu._draw_roster_strip(surf, t, self.cursor, step=0, taken=self.taken())
        if self.note:
            UI.tag(surf, 640, 434, self.note, UI.RED, 15, anchor="center")
        UI.hint_bar(surf, [("ENTER", "Pick Wrestler"), ("ARROWS", "Choose"), ("1-4", "Players"), ("F10", "Size"),
                           ("R", "Random"), ("ESC", "Back")])
        hz = menu.hits.hit(*mouse_pos)
        if hz and hz.tooltip:
            draw_tooltip(surf, pg, UI, mouse_pos[0], mouse_pos[1], hz.tooltip)
