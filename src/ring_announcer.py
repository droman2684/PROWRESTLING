"""WRC9.2: the ring announcer: introductions before the bell and the result after it.

Lines are templates with slots ({name}, {nick}, {a} ...), voiced from the baked bank (voice_bank,
voice "ring") and shown on a lower third. The scripts are original.
"""
from __future__ import annotations

from dataclasses import dataclass, field

MODE_LINES = {
    "SINGLES": "LADIES AND GENTLEMEN, THE FOLLOWING CONTEST IS SCHEDULED FOR ONE FALL!",
    "TAG TEAM": "LADIES AND GENTLEMEN, THE FOLLOWING IS A TAG TEAM CONTEST, SCHEDULED FOR ONE FALL!",
    "STEEL CAGE": "LADIES AND GENTLEMEN, THE FOLLOWING CONTEST IS A STEEL CAGE MATCH!",
    "HELL IN A CELL": "LADIES AND GENTLEMEN, THE FOLLOWING CONTEST IS HELL IN A CELL!",
    "LADDER": "LADIES AND GENTLEMEN, THE FOLLOWING CONTEST IS A LADDER MATCH!",
    "NO DQ": "LADIES AND GENTLEMEN, THE FOLLOWING CONTEST IS A NO DISQUALIFICATION MATCH!",
    "LAST MAN STANDING": "LADIES AND GENTLEMEN, THE FOLLOWING CONTEST IS A LAST MAN STANDING MATCH!",
    "FALLS COUNT ANYWHERE": "LADIES AND GENTLEMEN, THE FOLLOWING CONTEST IS FALLS COUNT ANYWHERE!",
    "TABLES": "LADIES AND GENTLEMEN, THE FOLLOWING CONTEST IS A TABLES MATCH!",
    "TRIPLE THREAT": "LADIES AND GENTLEMEN, THE FOLLOWING IS A TRIPLE THREAT MATCH, SCHEDULED FOR ONE FALL!",
    "FATAL 4-WAY": "LADIES AND GENTLEMEN, THE FOLLOWING IS A FATAL FOUR WAY MATCH, SCHEDULED FOR ONE FALL!",
    "ELIMINATION CHAMBER": "LADIES AND GENTLEMEN, THE FOLLOWING CONTEST IS THE ELIMINATION CHAMBER!",
    "SURVIVOR SERIES": "LADIES AND GENTLEMEN, THE FOLLOWING IS A SURVIVOR SERIES ELIMINATION MATCH!",
    "WARGAMES": "LADIES AND GENTLEMEN, IT IS TIME FOR WAR GAMES!",
    "ROYAL RUMBLE": "LADIES AND GENTLEMEN, IT IS TIME FOR THE ROYAL RUMBLE!",
}
TITLE_LINE = "AND THIS CONTEST IS FOR THE CHAMPIONSHIP!"
INTRO_FIRST = "INTRODUCING FIRST... {nick}... {name}!"
INTRO_FIRST_PLAIN = "INTRODUCING FIRST... {name}!"
INTRO_OPP = "AND HIS OPPONENT... {nick}... {name}!"
INTRO_OPP_PLAIN = "AND HIS OPPONENT... {name}!"
INTRO_TEAM_1 = "INTRODUCING FIRST, THE TEAM OF {a} AND {b}!"
INTRO_TEAM_2 = "AND THEIR OPPONENTS, {a} AND {b}!"
INTRO_MANY = "INTRODUCING THE COMPETITORS!"
INTRO_ONE = "{name}!"
RESULT_WINNER = "HERE IS YOUR WINNER... {name}!"
RESULT_WINNERS = "HERE ARE YOUR WINNERS... {a} AND {b}!"
RESULT_RUMBLE = "THE WINNER OF THE ROYAL RUMBLE... {name}!"
RESULT_HOW = {
    "pin": "BY PINFALL!", "submission": "BY SUBMISSION!", "count_out": "BY COUNT OUT!",
    "dq": "BY DISQUALIFICATION!", "ko": "BY KNOCKOUT!", "escape": "BY ESCAPING THE CAGE!",
    "ladder": "BY RETRIEVING THE PRIZE!", "table": "BY PUTTING HIS OPPONENT THROUGH A TABLE!",
}
RESULT_TITLE = "AND NEW CHAMPION!"


def all_templates() -> list[str]:
    """Every template the announcer can say (for the voice bake)."""
    return (list(MODE_LINES.values()) + [TITLE_LINE, INTRO_FIRST, INTRO_FIRST_PLAIN, INTRO_OPP, INTRO_OPP_PLAIN,
            INTRO_TEAM_1, INTRO_TEAM_2, INTRO_MANY, INTRO_ONE, RESULT_WINNER, RESULT_WINNERS, RESULT_RUMBLE,
            RESULT_TITLE] + list(RESULT_HOW.values()))


@dataclass
class Call:
    text: str
    parts: list = field(default_factory=list)
    duration: float = 3.0
    speaker: str = "ANNOUNCER"


def _call(tmpl: str, **fmt) -> Call:
    from voice_bank import pieces
    fmt = {k: str(v or "").upper() for k, v in fmt.items()}
    txt = tmpl.format(**fmt)
    words = len(txt.split())
    return Call(txt, pieces(tmpl, fmt), max(1.8, 0.42 * words + 0.6))


def _nick(w) -> str:
    try:
        from roster import ROSTER_BY_ID
        return str(ROSTER_BY_ID.get(str(getattr(w, "roster_id", "")), {}).get("nickname", "") or "")
    except Exception:
        return ""


def intro_calls(sim, title: bool = False) -> list[Call]:
    mode = str(getattr(sim, "match_mode", "SINGLES") or "SINGLES").upper()
    ws = [w for w in getattr(sim, "wrestlers", ()) if getattr(w, "role", "active") in ("active", "apron")]
    out = [_call(MODE_LINES.get(mode, MODE_LINES["SINGLES"]))]
    if title:
        out.append(_call(TITLE_LINE))
    if mode == "ROYAL RUMBLE":
        return out
    if mode == "TAG TEAM" and len(ws) >= 4:
        t0 = [w for w in ws if getattr(w, "team_id", 0) == 0][:2]
        t1 = [w for w in ws if getattr(w, "team_id", 0) == 1][:2]
        if len(t0) == 2 and len(t1) == 2:
            out.append(_call(INTRO_TEAM_1, a=t0[0].name, b=t0[1].name))
            out.append(_call(INTRO_TEAM_2, a=t1[0].name, b=t1[1].name))
            return out
    if len(ws) == 2:
        a, b = ws
        out.append(_call(INTRO_FIRST if _nick(a) else INTRO_FIRST_PLAIN, nick=_nick(a), name=a.name))
        out.append(_call(INTRO_OPP if _nick(b) else INTRO_OPP_PLAIN, nick=_nick(b), name=b.name))
        return out
    out.append(_call(INTRO_MANY))
    for w in ws[:8]:
        out.append(_call(INTRO_ONE, name=w.name))
    return out


def entrance_call(sim, slot) -> Call:
    """WRC34: the introduction of the man (or team) walking out: first out, or the opponent."""
    ws = {str(getattr(w, "roster_id", "")): w for w in getattr(sim, "wrestlers", ())}
    a = ws.get(slot.legend_id, slot)
    first = getattr(slot, "first_out", True)
    if slot.partner is not None:
        b = ws.get(slot.partner.legend_id, slot.partner)
        return _call(INTRO_TEAM_1 if first else INTRO_TEAM_2, a=a.name, b=b.name)
    nick = _nick(a)
    return _call((INTRO_FIRST if nick else INTRO_FIRST_PLAIN) if first else (INTRO_OPP if nick else INTRO_OPP_PLAIN),
                 nick=nick, name=a.name)


def _how(reason: str) -> str:
    r = str(reason or "").lower()
    for key, words in (("submission", ("submi", "tap")), ("count_out", ("count", "ring-out", "ringout")),
                       ("dq", ("disq", "dq")), ("ko", ("knock", "ko", "last man", "10 count")),
                       ("escape", ("escap",)), ("ladder", ("ladder", "retriev", "belt")), ("table", ("table",)),
                       ("pin", ("pin", "fall", "3 count", "three"))):
        if any(k in r for k in words):
            return key
    return ""


def result_calls(sim, title_change: bool = False) -> list[Call]:
    m = getattr(sim, "match", None)
    win = getattr(m, "winner", None)
    if win is None:
        return []
    mode = str(getattr(sim, "match_mode", "") or "").upper()
    if mode == "ROYAL RUMBLE":
        out = [_call(RESULT_RUMBLE, name=win.name)]
    else:
        mates = [w for w in getattr(sim, "wrestlers", ()) if w is not win and getattr(w, "team_id", -1) == getattr(win, "team_id", -2)
                 and mode in ("TAG TEAM", "SURVIVOR SERIES", "WARGAMES")]
        out = [_call(RESULT_WINNERS, a=win.name, b=mates[0].name)] if mates else [_call(RESULT_WINNER, name=win.name)]
        tel = getattr(m, "telemetry", None)
        how = _how(getattr(tel, "finish_reason", "") or getattr(m, "_harness_reason", ""))
        if how:
            out.append(_call(RESULT_HOW[how]))
    if title_change:
        out.append(_call(RESULT_TITLE))
    return out


class Announcer:
    """Says queued calls one after another (voice "ring") and holds the one on screen."""

    def __init__(self, player=None):
        self.player = player
        self.queue: list[Call] = []
        self.current: Call | None = None
        self.timer = 0.0
        self.said: list[str] = []

    def announce(self, calls: list[Call]) -> None:
        self.queue.extend(calls)

    def clear(self) -> None:
        self.queue.clear()
        self.current, self.timer = None, 0.0

    def update(self, dt: float) -> None:
        if self.current is not None:
            self.timer -= dt
            if self.timer > 0.0:
                return
            self.current = None
        if self.queue:
            self.current = self.queue.pop(0)
            self.timer = self.current.duration
            self.said.append(self.current.text)
            if self.player is not None:
                self.player.say("ANNOUNCER", self.current.parts, which="comm")   # the booth waits for him

    def draw(self, surf, over: bool = False, beside: bool = False) -> bool:
        """Lower third: RING ANNOUNCER and the call (over: above the result card, clear of its rating;
        beside: right of the nameplate, during an entrance)."""
        if self.current is None:
            return False
        try:
            from render3d import studio_ui as UI
            import pygame
        except Exception:
            return False
        w, h = surf.get_size()
        u = UI.scale(surf)
        rect = pygame.Rect(int(w * 0.18), int(h - 150 * u), int(w * 0.64), int(58 * u))
        if beside:
            rect = pygame.Rect(int(w * 0.49), int(h - 132 * u), int(w * 0.493), int(58 * u))
        if over:
            try:
                from render3d import hud3d
                card = hud3d.RESULT_CARD[0]
            except Exception:
                card = None
            if card is not None:
                rect = pygame.Rect(0, 0, max(card.w, int(w * 0.46)), int(58 * u))
                rect.midbottom = (card.centerx, card.top - int(10 * u))
        UI.panel(surf, rect, alpha=225, radius=int(8 * u), edge=UI.GOLD, top_rule=UI.GOLD)
        UI.text(surf, rect.x + int(16 * u), rect.y + int(14 * u), "RING ANNOUNCER", int(12 * u), UI.GOLD, "ExtraBold")
        UI.text(surf, rect.x + int(16 * u), rect.y + int(36 * u), UI.fit(self.current.text, int(17 * u), "Bold", rect.w - int(32 * u)),
                int(17 * u), (240, 240, 244), "Bold")
        return True
