"""WRC10.4 (and WRC11): the Settings screen, reached from the title screen.

Rows are sliders (0-100 % in steps of 10) or choices. UP/DOWN pick a row, LEFT/RIGHT change it,
ENTER on BACK (or ESC / B) leaves. The mouse clicks a row's - / + or its bar, or a choice.
Every change is saved at once and handed to the live sound bank.
"""
from __future__ import annotations


class SettingsScreen:
    def __init__(self, sfx=None):
        self.sfx = sfx
        self.cursor = 0
        self._hits = []            # (rect, row index, action)

    # --- the rows ---------------------------------------------------------------------------------
    def rows(self) -> list[dict]:
        import audio3d
        import audio_mix as AM
        vol, muted = audio3d.load()
        mix = AM.load()
        rows = [
            {"key": "master", "label": "MASTER VOLUME", "kind": "slider", "value": vol,
             "note": "MUTED (F9)" if muted else ""},
            {"key": "music_volume", "label": "MUSIC", "kind": "slider", "value": mix["music_volume"]},
            {"key": "effects_volume", "label": "EFFECTS", "kind": "slider", "value": mix["effects_volume"]},
            {"key": "crowd_volume", "label": "CROWD", "kind": "slider", "value": mix["crowd_volume"]},
            {"key": "commentary_volume", "label": "COMMENTARY", "kind": "slider", "value": mix["commentary_volume"]},
            {"key": "music_style", "label": "MENU MUSIC", "kind": "choice", "value": mix["music_style"],
             "choices": AM.STYLES},
            {"key": "match_music", "label": "MATCH MUSIC", "kind": "choice", "value": audio3d.match_style(),
             "choices": AM.MATCH_STYLES},
        ]
        rows += self.extra_rows()
        rows.append({"key": "back", "label": "BACK", "kind": "action"})
        return rows

    def extra_rows(self) -> list[dict]:
        """Rows added by later RCs (controls, accessibility, graphics)."""
        out = []
        try:
            import prototype as PR                # WRC18.1: Classic Mash / Fire Pro Timing lock-up
            out.append({"key": "lockup_mode", "label": "LOCK-UP", "kind": "choice",
                        "value": PR.load_lockup_mode(), "choices": list(PR.LOCKUP_MODES)})
        except Exception:
            pass
        try:
            import graphics_preset as GP          # WRC14.3
            cur = GP.saved() or GP.started_with()
            out.append({"key": "graphics_preset", "label": "GRAPHICS", "kind": "choice", "value": cur,
                        "choices": list(GP.PRESETS), "show": {k: v["label"] + ("" if k == GP.started_with()
                                                                                 else "  (RESTART)")
                                                              for k, v in GP.PRESETS.items()}})
        except Exception:
            pass
        try:
            import accessibility as ACC
            out += ACC.settings_rows()
        except Exception:
            pass
        return out

    # --- changing them ----------------------------------------------------------------------------
    def change(self, row: dict, d: int) -> None:
        import audio3d
        import audio_mix as AM
        key = row["key"]
        if row["kind"] == "slider":
            v = round(max(0.0, min(1.0, float(row["value"]) + 0.10 * d)), 2)
            if key == "master":
                _vol, muted = audio3d.load()
                audio3d.save(v, False if d > 0 else muted)
                if self.sfx is not None and hasattr(self.sfx, "master_volume"):
                    self.sfx.master_volume = v
                    if d > 0:
                        self.sfx.muted = False
            elif key in AM.LEVELS:
                AM.save({key: v})
            else:
                self._extra_set(row, v)
        elif row["kind"] == "choice":
            ch = list(row["choices"])
            i = (ch.index(row["value"]) + d) % len(ch) if row["value"] in ch else 0
            if key == "music_style":
                AM.save({"music_style": ch[i]})
                audio3d.restart_music()
            elif key == "match_music":
                AM.save({"match_music": ch[i]})
            else:
                self._extra_set(row, ch[i])
        AM.apply(self.sfx)
        try:
            audio3d.apply(self.sfx)
        except Exception:
            pass

    def _extra_set(self, row: dict, value) -> None:
        if row["key"] == "lockup_mode":
            import prototype as PR
            PR.save_lockup_mode(str(value))
            return
        if row["key"] == "graphics_preset":
            import graphics_preset as GP
            GP.save(value)
            return
        try:
            import accessibility as ACC
            ACC.set_value(row["key"], value)
        except Exception:
            pass

    def handle(self, kind: str):
        """kind: up / down / left / right / ok / back. Returns "back" to leave the screen."""
        rows = self.rows()
        self.cursor %= len(rows)
        row = rows[self.cursor]
        if kind in ("up", "down"):
            self.cursor = (self.cursor + (-1 if kind == "up" else 1)) % len(rows)
        elif kind in ("left", "right"):
            if row["kind"] != "action":
                self.change(row, -1 if kind == "left" else 1)
        elif kind == "ok":
            if row["kind"] == "action":
                return "back" if row["key"] == "back" else row["key"]     # e.g. "controls"
            self.change(row, 1)
        elif kind == "back":
            return "back"
        return None

    def click(self, pos):
        for rect, idx, act in self._hits:
            if rect.collidepoint(pos):
                self.cursor = idx
                rows = self.rows()
                row = rows[idx]
                if act == "back":
                    return "back" if row["key"] == "back" else row["key"]
                if act in ("minus", "plus"):
                    self.change(row, -1 if act == "minus" else 1)
                elif act == "bar" and row["kind"] == "slider":
                    frac = (pos[0] - rect.left) / max(1, rect.w)
                    target = round(max(0.0, min(1.0, frac)) * 10) / 10.0
                    steps = int(round((target - float(row["value"])) * 10))
                    if steps:
                        row["value"] = target - 0.10 * (1 if steps > 0 else -1)
                        self.change(row, 1 if steps > 0 else -1)
                return None
        return None

    # --- drawing ----------------------------------------------------------------------------------
    def draw(self, surf, t: float, mouse_pos=(-1, -1)) -> None:
        import pygame
        from render3d import studio_ui as UI
        self._hits = []
        W, H = surf.get_size()
        rows = self.rows()
        self.cursor %= len(rows)
        rh = 52 if len(rows) <= 8 else max(36, (H - 190) // len(rows))
        box = pygame.Rect(0, 0, 760, 100 + rh * len(rows))
        box.center = (W // 2, H // 2 - 4)
        UI.panel(surf, box, alpha=240, radius=14, edge=UI.GOLD, top_rule=UI.GOLD)
        UI.text(surf, box.centerx, box.top + 34, "SETTINGS", 30, UI.GOLD, "ExtraBold", anchor="center")
        for i, row in enumerate(rows):
            rr = pygame.Rect(box.left + 24, box.top + 70 + rh * i, box.w - 48, rh - 6)
            sel = i == self.cursor or rr.collidepoint(mouse_pos)
            pygame.draw.rect(surf, (52, 30, 40) if sel else (22, 28, 46), rr, border_radius=8)
            if sel:
                pygame.draw.rect(surf, UI.CRIMSON, rr, 2, border_radius=8)
            UI.text(surf, rr.left + 16, rr.centery, row["label"], 17, UI.WHITE if sel else UI.INK, "ExtraBold",
                    anchor="midleft", shadow=False)
            if row["kind"] == "action":
                self._hits.append((rr, i, "back"))
                continue
            right = rr.right - 16
            if row["kind"] == "slider":
                v = float(row["value"])
                bs = min(26, rr.h - 6)
                minus = pygame.Rect(rr.left + 300, rr.centery - bs // 2, bs, bs)
                plus = pygame.Rect(right - 96, rr.centery - bs // 2, bs, bs)
                bar = pygame.Rect(minus.right + 12, rr.centery - 7, plus.left - minus.right - 24, 14)
                for b, s in ((minus, "-"), (plus, "+")):
                    pygame.draw.rect(surf, (60, 70, 96), b, border_radius=6)
                    UI.text(surf, b.centerx, b.centery, s, 18, UI.WHITE, "ExtraBold", anchor="center", shadow=False)
                UI.pill_bar(surf, bar, v, UI.GOLD if sel else (90, 170, 230), segments=10)
                txt = f"{int(round(v * 100))}%" + (f"  {row['note']}" if row.get("note") else "")
                UI.text(surf, right, rr.centery, txt, 15, UI.GOLD if sel else UI.INK, "ExtraBold",
                        anchor="midright", shadow=False)
                self._hits += [(minus, i, "minus"), (plus, i, "plus"), (bar, i, "bar")]
            else:
                lab = f"<  {row.get('show', {}).get(row['value'], row['value'])}  >"
                UI.text(surf, right, rr.centery, lab, 16, UI.GOLD if sel else UI.INK, "ExtraBold",
                        anchor="midright", shadow=False)
                self._hits += [(pygame.Rect(rr.left + 300, rr.top, rr.w - 300, rr.h), i, "plus")]
        UI.hint_bar(surf, [("UP/DOWN", "Choose"), ("LEFT/RIGHT", "Change"), ("ESC / B", "Back")])
