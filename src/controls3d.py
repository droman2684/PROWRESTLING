"""WRC11.1: the controls remap screen (Settings > CONTROLS), keyboard and gamepad.

Uses the game's own InputBindings (sim_core) and its controls.json, so a match reads the new
bindings as soon as it starts. Conflict checks:
  - a key or button already on another action moves: the other action keeps its second key, or
    takes the old key (a swap), and the screen says which;
  - movement keys (WASD and the arrows), pause (P / Esc), Enter and the F-keys can't be bound;
  - every action must keep at least one key: a bind that would leave one with none is a swap.
"""
from __future__ import annotations

ACTIONS = (                        # (action, label, keyboard?, pad?)
    ("A", "PUNCH  (A)", True, True),
    ("B", "KICK  (B)", True, True),
    ("X", "GRAPPLE / PIN  (X)", True, True),
    ("Y", "RUN / CLIMB / WHIP  (Y)", True, True),
    ("RING", "EXIT RING / TAG / TABLE  (LB)", True, True),
    ("FIN", "FINISHER  (RB)", True, True),
    ("GUARD", "GUARD / REVERSE  (LT/RT)", True, False),
    ("TAUNT", "TAUNT / COMEBACK", True, True),
    ("TARGET", "SWITCH TARGET", True, True),
    ("BACK", "BACK  (pad)", False, True),
    ("START", "PAUSE  (pad)", False, True),
)
TABS = ("KEYBOARD", "GAMEPAD")


def _reserved_keys() -> set[int]:
    import pygame
    return {pygame.K_w, pygame.K_a, pygame.K_s, pygame.K_d, pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT,
            pygame.K_RIGHT, pygame.K_p, pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_BACKSPACE,
            pygame.K_MINUS, pygame.K_EQUALS, pygame.K_TAB} | {getattr(pygame, f"K_F{i}") for i in range(1, 13)}


def key_name(k: int) -> str:
    import pygame
    try:
        n = pygame.key.name(int(k))
    except Exception:
        n = ""
    return (n or f"KEY {k}").upper()


def controls_path() -> str:
    """The controls.json a match's InputBindings reads (play3d.make_match passes root_dir=ROOT)."""
    import os
    try:
        from app_paths import resolve_save_path       # WRC15: the user data folder, as multiplayer3d saves it
        return resolve_save_path("controls.json")
    except Exception:
        return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "controls.json")


class ControlsScreen:
    def __init__(self, path: str | None = None):
        from sim_core import InputBindings
        self.path = path or controls_path()
        self.binds = InputBindings(self.path)
        self.tab = 0
        self.cursor = 0
        self.listening = False
        self.message = ""
        self._hits = []

    # --- rows -------------------------------------------------------------------------------------
    def rows(self) -> list[tuple]:
        pad = self.tab == 1
        out = [(a, lbl) for a, lbl, kb, pd in ACTIONS if (pd if pad else kb)]
        return out + [("_reset", "RESET TO DEFAULTS"), ("_back", "BACK")]

    def binding_text(self, action: str) -> str:
        if self.tab == 1:
            b = self.binds.gamepad.get(action)
            return f"BUTTON {b}" if b is not None else "-"
        return "  /  ".join(key_name(k) for k in self.binds.p1_keys.get(action, ())) or "-"

    # --- binding ----------------------------------------------------------------------------------
    def bind_key(self, action: str, key: int) -> bool:
        if key in _reserved_keys():
            self.message = f"{key_name(key)} IS RESERVED (MOVE / MENU / PAUSE)"
            return False
        before = {a: list(v) for a, v in self.binds.p1_keys.items()}
        owner = next((a for a, ks in before.items() if a != action and key in ks), None)
        if not self.binds.rebind_key("P1", action, key):
            self.message = f"{key_name(key)} CAN'T BE BOUND"
            return False
        if owner is not None:
            left = self.binds.p1_keys.get(owner, [])
            self.message = (f"{key_name(key)} MOVED FROM {owner}; {owner} NOW ON {key_name(left[0])}" if left
                            else f"{key_name(key)} MOVED FROM {owner}")
        else:
            self.message = f"{action} ON {key_name(key)}"
        self.binds.save(self.path)
        return True

    def bind_button(self, action: str, button: int) -> bool:
        owner = next((a for a, b in self.binds.gamepad.items() if a != action and b == button), None)
        old = self.binds.gamepad.get(action)
        if not self.binds.rebind_gamepad(action, int(button)):
            self.message = f"BUTTON {button} CAN'T BE BOUND"
            return False
        self.message = (f"BUTTON {button} SWAPPED: {owner} NOW ON BUTTON {old}" if owner is not None
                        else f"{action} ON BUTTON {button}")
        self.binds.save(self.path)
        return True

    def conflicts(self) -> list[str]:
        """Any key or button on two actions (should never happen), or an action with none."""
        out = []
        seen = {}
        for a, ks in self.binds.p1_keys.items():
            if not ks:
                out.append(f"{a} has no key")
            for k in ks:
                if k in seen and seen[k] != a:
                    out.append(f"{key_name(k)} on {seen[k]} and {a}")
                seen[k] = a
        pb = {}
        for a, b in self.binds.gamepad.items():
            if b in pb:
                out.append(f"button {b} on {pb[b]} and {a}")
            pb[b] = a
        return out

    # --- input ------------------------------------------------------------------------------------
    def handle_event(self, ev):
        """Raw events (a key or button to bind needs the event itself). Returns "back" to leave."""
        import pygame
        rows = self.rows()
        self.cursor %= len(rows)
        if self.listening:
            act = rows[self.cursor][0]
            if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                self.listening, self.message = False, "CANCELLED"
            elif ev.type == pygame.KEYDOWN and self.tab == 0:
                self.bind_key(act, ev.key)          # the message says what happened
                self.listening = False
            elif ev.type == pygame.JOYBUTTONDOWN and self.tab == 1:
                self.bind_button(act, ev.button)
                self.listening = False
            return None
        kind = None
        if ev.type == pygame.KEYDOWN:
            kind = {pygame.K_UP: "up", pygame.K_w: "up", pygame.K_DOWN: "down", pygame.K_s: "down",
                    pygame.K_LEFT: "left", pygame.K_a: "left", pygame.K_RIGHT: "right", pygame.K_d: "right",
                    pygame.K_RETURN: "ok", pygame.K_KP_ENTER: "ok", pygame.K_SPACE: "ok",
                    pygame.K_ESCAPE: "back", pygame.K_BACKSPACE: "back"}.get(ev.key)
        elif ev.type == pygame.JOYBUTTONDOWN:
            kind = {0: "ok", 1: "back", 7: "back"}.get(ev.button)
        elif ev.type == pygame.JOYHATMOTION:
            hx, hy = ev.value
            kind = "up" if hy > 0 else ("down" if hy < 0 else ("left" if hx < 0 else ("right" if hx > 0 else None)))
        elif ev.type == pygame.MOUSEBUTTONDOWN and getattr(ev, "button", 0) == 1:
            return None                          # the caller hands clicks to click() in logical coords
        return self.handle(kind) if kind else None

    def handle(self, kind: str):
        rows = self.rows()
        self.cursor %= len(rows)
        if kind in ("up", "down"):
            self.cursor = (self.cursor + (-1 if kind == "up" else 1)) % len(rows)
        elif kind in ("left", "right"):
            self.tab = (self.tab + (1 if kind == "right" else -1)) % len(TABS)
            self.cursor, self.message = 0, ""
        elif kind == "ok":
            act = rows[self.cursor][0]
            if act == "_back":
                return "back"
            if act == "_reset":
                self.binds.reset_defaults()
                self.binds.save(self.path)
                self.message = "DEFAULTS RESTORED"
            else:
                self.listening = True
                self.message = "PRESS A KEY  (ESC CANCELS)" if self.tab == 0 else "PRESS A PAD BUTTON  (ESC CANCELS)"
        elif kind == "back":
            return "back"
        return None

    def click(self, pos):
        for rect, kind, idx in self._hits:
            if rect.collidepoint(pos):
                if kind == "tab":
                    self.tab, self.cursor, self.message = idx, 0, ""
                    return None
                self.cursor = idx
                return self.handle("ok")
        return None

    # --- drawing ----------------------------------------------------------------------------------
    def draw(self, surf, t: float, mouse_pos=(-1, -1)) -> None:
        import pygame
        from render3d import studio_ui as UI
        self._hits = []
        W, H = surf.get_size()
        rows = self.rows()
        self.cursor %= len(rows)
        rh = 40
        box = pygame.Rect(0, 0, 820, 150 + rh * len(rows))
        box.center = (W // 2, H // 2 + 6)
        UI.panel(surf, box, alpha=242, radius=14, edge=UI.GOLD, top_rule=UI.GOLD)
        UI.text(surf, box.centerx, box.top + 30, "CONTROLS", 30, UI.GOLD, "ExtraBold", anchor="center")
        for i, name in enumerate(TABS):
            tr = pygame.Rect(box.centerx - 210 + i * 220, box.top + 54, 200, 30)
            on = i == self.tab
            pygame.draw.rect(surf, UI.CRIMSON if on else (40, 48, 70), tr, border_radius=6)
            UI.text(surf, tr.centerx, tr.centery, name, 14, UI.WHITE, "ExtraBold", anchor="center", shadow=False)
            self._hits.append((tr, "tab", i))
        for i, (act, label) in enumerate(rows):
            rr = pygame.Rect(box.left + 24, box.top + 96 + rh * i, box.w - 48, rh - 6)
            sel = i == self.cursor or rr.collidepoint(mouse_pos)
            pygame.draw.rect(surf, (52, 30, 40) if sel else (22, 28, 46), rr, border_radius=7)
            if sel:
                pygame.draw.rect(surf, UI.CRIMSON, rr, 2, border_radius=7)
            UI.text(surf, rr.left + 14, rr.centery, label, 15, UI.WHITE if sel else UI.INK, "ExtraBold",
                    anchor="midleft", shadow=False)
            if not act.startswith("_"):
                val = "PRESS..." if (self.listening and i == self.cursor) else self.binding_text(act)
                UI.text(surf, rr.right - 14, rr.centery, val, 15,
                        UI.GOLD if (sel or self.listening) else (150, 196, 240), "ExtraBold",
                        anchor="midright", shadow=False)
            self._hits.append((rr, "row", i))
        if self.message:
            UI.text(surf, box.centerx, box.bottom - 26, self.message, 14, UI.GOLD, "ExtraBold", anchor="center",
                    shadow=False)
        UI.hint_bar(surf, [("UP/DOWN", "Choose"), ("ENTER / A", "Rebind"), ("LEFT/RIGHT", "Keyboard / Pad"),
                           ("ESC / B", "Back")])
