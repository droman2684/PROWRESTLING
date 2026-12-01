"""Classic match HUD for the 3D game (drawn on the 2D overlay, 1280x720 design size).

    top corners    each wrestler: name, DAMAGE bar (grows as he takes punishment, coloured by how
                   worn he is - the lock-up moves change at 25 % and 50 %) and SPECIAL meter (fills
                   from his offence; full = his finisher is on X in the lock-up)
    lock-up        a tug-of-war MASH meter between the two names; for a human wrestler, what each
                   lock-up input throws right now
    submission     who is locked in what, and that the man in the hold mashes to escape
"""
from __future__ import annotations

import math

PHASES = ((25.0, "FRESH", (90, 200, 110)), (50.0, "WORN", (235, 200, 60)), (75.0, "BEATEN", (240, 130, 40)),
          (101.0, "IN DANGER", (225, 50, 50)))
NAVY = (22, 28, 58)
EDGE = (110, 124, 180)
GOLD = (255, 210, 60)

_FONTS = {}


def _font(size, display=False):
    key = (size, display)
    f = _FONTS.get(key)
    if f is None:
        import ui_kit as UI
        f = _FONTS[key] = UI.display_font(size) if display else UI.font(size)
    return f


def _text(surf, size, text, col, display=False, **pos):
    import pygame
    img = _font(size, display).render(text, True, col)
    sh = _font(size, display).render(text, True, (0, 0, 0))
    r = img.get_rect(**pos)
    surf.blit(sh, r.move(2, 2))
    surf.blit(img, r)
    return r


def _bar(surf, rect, frac, col, back=(14, 16, 30), right_to_left=False):
    import pygame
    pygame.draw.rect(surf, back, rect)
    w = int(rect.w * max(0.0, min(1.0, frac)))
    if w > 0:
        fill = pygame.Rect(rect.right - w if right_to_left else rect.left, rect.top, w, rect.h)
        pygame.draw.rect(surf, col, fill)
    pygame.draw.rect(surf, EDGE, rect, 2)


def _phase(dmg):
    for lim, name, col in PHASES:
        if dmg < lim:
            return name, col
    return PHASES[-1][1], PHASES[-1][2]


def _panel(surf, w, left: bool, t: float):
    import pygame
    x = 24 if left else 1280 - 24 - 420
    panel = pygame.Rect(x, 18, 420, 92)
    s = pygame.Surface(panel.size, pygame.SRCALPHA)
    s.fill((*NAVY, 200))
    surf.blit(s, panel)
    pygame.draw.rect(surf, EDGE, panel, 2)
    tag = "P1" if w.control == "P1" else ("P2" if w.control == "P2" else "CPU")
    al = "topleft" if left else "topright"
    nx = panel.left + 12 if left else panel.right - 12
    _text(surf, 22, f"{w.name}", (255, 255, 255), display=True, **{al: (nx, panel.top + 6)})
    _text(surf, 14, tag, (190, 200, 235), **({"topright": (panel.right - 12, panel.top + 10)} if left
                                             else {"topleft": (panel.left + 12, panel.top + 10)}))
    dmg = float(getattr(w, "damage", 0.0))
    pname, pcol = _phase(dmg)
    r1 = pygame.Rect(panel.left + 12, panel.top + 40, 300, 16)
    if not left:
        r1.right = panel.right - 12
    _bar(surf, r1, dmg / 100.0, pcol, right_to_left=not left)
    lx = r1.right + 8 if left else r1.left - 8
    _text(surf, 14, f"DAMAGE  {pname}", pcol, **({"midleft": (lx, r1.centery)} if left else {"midright": (lx, r1.centery)}))
    mom = float(getattr(w, "momentum", 0.0))
    r2 = pygame.Rect(r1.left, panel.top + 64, 300, 12)
    full = mom >= 100.0
    col = GOLD if not full else ((255, 255, 255) if int(t * 6) % 2 == 0 else GOLD)
    _bar(surf, r2, mom / 100.0, col, right_to_left=not left)
    lx = r2.right + 8 if left else r2.left - 8
    _text(surf, 14, "SPECIAL!" if full else "SPECIAL", col,
          **({"midleft": (lx, r2.centery)} if left else {"midright": (lx, r2.centery)}))


def _lockup(surf, sim, it, t):
    import pygame
    import prototype as PR
    m = float(getattr(it, "proto_mash", 0.0))
    left_w = [w for w in sim.wrestlers if getattr(w, "role", "active") == "active"][0]
    if it.p1 is not left_w:
        m = -m                                     # + = the left-hand (top-left panel) wrestler winning
    lw, rw = (it.p1, it.p2) if it.p1 is left_w else (it.p2, it.p1)
    box = pygame.Rect(340, 600, 600, 70)
    s = pygame.Surface(box.size, pygame.SRCALPHA)
    s.fill((*NAVY, 210))
    surf.blit(s, box)
    pygame.draw.rect(surf, EDGE, box, 2)
    bar = pygame.Rect(box.left + 20, box.top + 34, box.w - 40, 18)
    pygame.draw.rect(surf, (14, 16, 30), bar)
    mid = bar.centerx
    pos = int(mid + m * bar.w / 2)
    left_col, right_col = (70, 140, 240), (230, 70, 70)
    if pos > mid:
        pygame.draw.rect(surf, left_col, pygame.Rect(mid, bar.top, pos - mid, bar.h))
    elif pos < mid:
        pygame.draw.rect(surf, right_col, pygame.Rect(pos, bar.top, mid - pos, bar.h))
    pygame.draw.line(surf, (255, 255, 255), (mid, bar.top - 3), (mid, bar.bottom + 3), 2)
    pygame.draw.rect(surf, EDGE, bar, 2)
    # each name sits on its own side (as the top panels); his colour fills toward the other end as he wins
    _text(surf, 14, lw.name, left_col, topleft=(box.left + 12, box.top + 8))
    _text(surf, 14, rw.name, right_col, topright=(box.right - 12, box.top + 8))
    if int(t * 5) % 2 == 0:
        _text(surf, 22, "MASH!", (255, 255, 255), display=True, midtop=(box.centerx, box.top + 2))
    human = [w for w in (it.p1, it.p2) if w.control in ("P1", "P2")]
    if human:
        w = human[0]
        other = it.p2 if w is it.p1 else it.p1
        hints = PR.lockup_hint(other, w)
        txt = "   ".join(f"{b}: {m_}" for b, m_ in hints)
        _text(surf, 14, txt, (235, 238, 250), midbottom=(640, box.top - 6))


def _submission(surf, it, t):
    import pygame
    box = pygame.Rect(390, 610, 500, 56)
    s = pygame.Surface(box.size, pygame.SRCALPHA)
    s.fill((*NAVY, 210))
    surf.blit(s, box)
    pygame.draw.rect(surf, EDGE, box, 2)
    att, vic = it.actor, it.victim
    _text(surf, 20, f"{att.name}: {str(getattr(it, 'move_name', 'SUBMISSION'))}", GOLD, display=True,
          midtop=(box.centerx, box.top + 4))
    if int(t * 4) % 2 == 0:
        _text(surf, 14, f"{vic.name}: MASH TO ESCAPE!", (255, 255, 255), midtop=(box.centerx, box.top + 32))


def draw(surface, sim, t: float) -> None:
    """The whole HUD for a 1280x720 overlay."""
    ws = [w for w in sim.wrestlers if getattr(w, "role", "active") == "active"][:2]
    if len(ws) < 2:
        return
    _panel(surface, ws[0], True, t)
    _panel(surface, ws[1], False, t)
    for it in getattr(sim.match, "interactions", ()):
        if it.done:
            continue
        if it.kind == "grapple" and getattr(it, "phase", "") == "tie" and hasattr(it, "proto_mash"):
            _lockup(surface, sim, it, t)
        elif it.kind == "submission" and getattr(it, "actor", None) is not None:
            _submission(surface, it, t)
