"""Mode-aware broadcast match HUD (Singles, Tag, Ladder, Cage, Royal Rumble & 3-6 Man Brawls).

Modern "2K broadcast" presentation:
  - Top-left / top-right angled nameplates: team-colour portrait slab, role tag (P1 / P2 / CPU,
    LEGAL, TGT / LOCK — shape + text, never colour-only), heavy italic name, slim health bar with a
    trailing white "damage ghost", segmented momentum meter, Spirit token and limb-wear pips.
    The right plate is mirrored (bars drain toward the centre like a fighting-game broadcast).
  - FINISHER token + ribbon when momentum is full.
  - Top-centre TV scorebug: red mode slab, match clock, arena, objective / title-stakes strip.
  - Royal Rumble ALWAYS uses the multi-man layout (CLASSIC: P1 + Target plates + bottom micro-roster;
    ALL / F11: compact strip of every fighter).
  - Mode objectives: Ladder unhook %, Tag corner readiness / Hot Tag, Cage rules, Ring-Out count,
    Iron Man / 2-out-of-3 falls, Career title-stakes ribbon.
Pure presentation: never mutates wrestler / sim state (the damage ghost is HUD-local).
"""

from __future__ import annotations

import math
import pygame

from ring import RING_THEME_SPECS
from ui_kit import THEME, display_font, font as ui_font, render_spaced

WINDOW_W, WINDOW_H = 1280, 720

ACCENT = THEME["accent"]
GOLD = (255, 204, 46)
INK = (8, 8, 11)
WHITE = (246, 246, 250)
DIM = (160, 162, 176)
P1_COL = (255, 204, 46)
P2_COL = (64, 196, 255)
CPU_COL = (150, 156, 172)


def _short_wrestler_name(name: str) -> str:
    """Return a clean recognizable short tag for micro-roster pills (avoids 'THE' or 'MR.')."""
    up = name.strip().upper()
    overrides = {
        "THE ROCK": "ROCK",
        "MR. PERFECT": "PERFECT",
        "MILLION DOLLAR MAN": "DIBIASE",
        "ULTIMATE WARRIOR": "WARRIOR",
        "SYCHO SID": "SID",
        "MACHO MAN": "MACHO",
        "STONE COLD": "AUSTIN",
        "RODDY PIPER": "PIPER",
        "JAKE ROBERTS": "JAKE",
        "RICK RUDE": "RUDE",
        "BOOKER T": "BOOKER",
        "LEX LUGER": "LUGER",
        "JOHN CENA": "CENA",
        "ISABEL ROMAN": "ISABEL",
    }
    if up in overrides:
        return overrides[up]
    parts = [p for p in up.split() if p not in ("THE", "MR.", "MR")]
    return parts[0] if parts else up[:8]


def _render_fit(font: pygame.font.Font, text: str, color: tuple[int, int, int], max_w: int) -> pygame.Surface:
    surf = font.render(text, True, color)
    if surf.get_width() > max_w > 0:
        nh = max(8, int(round(surf.get_height() * (max_w / float(surf.get_width())))))
        surf = pygame.transform.smoothscale(surf, (max_w, nh))
    return surf


def draw_outlined_text(
    surf: pygame.Surface,
    font: pygame.font.Font,
    text: str,
    x: int,
    y: int,
    color: tuple[int, int, int] = (248, 248, 252),
) -> int:
    sh = font.render(text, True, (10, 12, 18))
    fg = font.render(text, True, color)
    for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1), (2, 2)):
        surf.blit(sh, (x + ox, y + oy))
    surf.blit(fg, (x, y))
    return fg.get_width()


# =============================================================================
#  Shape helpers (cached translucent plates keep the per-frame cost tiny)
# =============================================================================

def _pts(r: pygame.Rect, skew: int, mirror: bool = False) -> list[tuple[int, int]]:
    """Parallelogram. Normal leans right (/ edges); mirror leans left (\\ edges)."""
    if mirror:
        return [(r.x, r.y), (r.right - skew, r.y), (r.right - 1, r.bottom - 1), (r.x + skew, r.bottom - 1)]
    return [(r.x + skew, r.y), (r.right - 1, r.y), (r.right - 1 - skew, r.bottom - 1), (r.x, r.bottom - 1)]


_PLATE_CACHE: dict[tuple, pygame.Surface] = {}


def _plate(w: int, h: int, skew: int, mirror: bool, rgba: tuple[int, int, int, int], grad: bool = True) -> pygame.Surface:
    key = (w, h, skew, mirror, rgba, grad)
    s = _PLATE_CACHE.get(key)
    if s is None:
        if len(_PLATE_CACHE) > 256:
            _PLATE_CACHE.clear()
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.polygon(s, rgba, _pts(pygame.Rect(0, 0, w, h), skew, mirror))
        if grad:
            # subtle top-lit sheen
            sheen = pygame.Surface((w, h), pygame.SRCALPHA)
            for y in range(h // 2):
                a = int(26 * (1.0 - y / max(1, h // 2)))
                pygame.draw.line(sheen, (255, 255, 255, a), (0, y), (w, y))
            mask = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.polygon(mask, (255, 255, 255, 255), _pts(pygame.Rect(0, 0, w, h), skew, mirror))
            sheen.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
            s.blit(sheen, (0, 0))
        _PLATE_CACHE[key] = s
    return s


def _slant(surf: pygame.Surface, r: pygame.Rect, color, skew: int, mirror: bool = False, width: int = 0) -> None:
    if r.w <= 0 or r.h <= 0:
        return
    pygame.draw.polygon(surf, color, _pts(r, skew, mirror), width)


def _ease_col(frac: float) -> tuple[int, int, int]:
    """Flat health colour by level: bright mint -> amber -> red."""
    if frac > 0.55:
        return (88, 232, 150)
    if frac > 0.28:
        return (255, 184, 40)
    return (240, 44, 56)


# HUD-local damage ghost (trails real health so hits read clearly). Keyed by wrestler object id.
_GHOST: dict[int, float] = {}


def _ghost_frac(w, frac: float) -> float:
    k = id(w)
    g = _GHOST.get(k)
    if g is None or frac > g:
        g = frac
    else:
        g = max(frac, g - 0.006)  # ~0.36/s at 60 fps
    _GHOST[k] = g
    if len(_GHOST) > 64:
        _GHOST.clear()
    return g


def draw_energy_bar(surf: pygame.Surface, bx: int, ey: int, ew: int, eh: int, damage: float, *, mirror: bool = False, ghost: float | None = None) -> None:
    """Slim angled broadcast health bar with highlight, tick marks and optional damage ghost."""
    skew = max(3, eh // 2 + 2)
    frac = max(0.0, min(1.0, (100.0 - float(damage)) / 100.0))
    back = pygame.Rect(bx, ey, ew, eh)
    _slant(surf, back.inflate(4, 4), INK, skew, mirror)
    _slant(surf, back, (34, 34, 42), skew, mirror)
    if ghost is not None and ghost > frac:
        gw = int(round(ew * ghost))
        gr = pygame.Rect(bx + (ew - gw if mirror else 0), ey, gw, eh)
        _slant(surf, gr, (250, 250, 255), skew, mirror)
    fw = int(round(ew * frac))
    if fw > skew:
        fr = pygame.Rect(bx + (ew - fw if mirror else 0), ey, fw, eh)
        col = _ease_col(frac)
        _slant(surf, fr, col, skew, mirror)
        hi = pygame.Rect(fr.x, fr.y, fr.w, max(1, eh // 3))
        _slant(surf, hi, tuple(min(255, c + 70) for c in col), max(1, skew // 3), mirror)
    # quarter ticks
    for q in (0.25, 0.5, 0.75):
        tx = bx + int(ew * q)
        pygame.draw.line(surf, INK, (tx + (skew // 2 if not mirror else -skew // 2), ey), (tx - (skew // 2 if not mirror else -skew // 2), ey + eh - 1), 1)


def _draw_momentum(surf: pygame.Surface, x: int, y: int, w: int, h: int, momentum: float, colour, t: float, mirror: bool) -> None:
    """Segmented momentum meter (10 angled cells); all cells go gold + pulse at 100%."""
    segs = 10
    gap = 2
    cw = max(4, (w - gap * (segs - 1)) // segs)
    full = momentum >= 100.0
    filled = max(0.0, min(1.0, momentum / 100.0)) * segs
    pulse = 0.5 + 0.5 * math.sin(t * 9.0)
    for i in range(segs):
        idx = (segs - 1 - i) if mirror else i
        r = pygame.Rect(x + idx * (cw + gap), y, cw, h)
        _slant(surf, r, (26, 26, 32), 3, mirror)
        amt = max(0.0, min(1.0, filled - i))
        if amt <= 0.0:
            continue
        if full:
            c = tuple(int(GOLD[k] + (255 - GOLD[k]) * pulse * 0.6) for k in range(3))
        else:
            c = colour
        fw = max(2, int(cw * amt))
        fr = pygame.Rect(r.right - fw, y, fw, h) if mirror else pygame.Rect(r.x, y, fw, h)
        _slant(surf, fr, c, 3, mirror)


def _draw_identity_badge(
    surf: pygame.Surface,
    x: int,
    y: int,
    tag: str,
    small_font: pygame.font.Font,
    mirror: bool = False,
) -> int:
    """High-contrast shape + text role tag (P1, P2, CPU, LEGAL, TGT, LOCK). Returns width.
    When `mirror`, `x` is the RIGHT edge and the tag grows leftward."""
    styles = {
        "P1": (P1_COL, INK, "star"),
        "P2": (P2_COL, INK, "diamond"),
        "CPU": ((70, 74, 88), (236, 238, 246), "pill"),
        "LEGAL": ((52, 200, 112), INK, "shield"),
        "TGT": ((230, 40, 56), WHITE, "cross"),
        "LOCK": ((246, 104, 40), WHITE, "cross"),
    }
    bg, fg, shape = styles.get(tag, ((72, 76, 92), WHITE, "pill"))
    txt = small_font.render(tag, True, fg)
    icon_w = 10 if shape != "pill" else 0
    pw = txt.get_width() + 14 + icon_w
    ph = 16
    rx = x - pw if mirror else x
    r = pygame.Rect(rx, y, pw, ph)
    _slant(surf, r.inflate(2, 2), INK, 5, mirror)
    _slant(surf, r, bg, 5, mirror)
    cx, cy = r.x + 9, r.centery
    if shape == "star":
        pygame.draw.polygon(surf, fg, [(cx, cy - 4), (cx + 2, cy - 1), (cx + 4, cy), (cx + 2, cy + 1), (cx, cy + 4), (cx - 2, cy + 1), (cx - 4, cy), (cx - 2, cy - 1)])
    elif shape == "diamond":
        pygame.draw.polygon(surf, fg, [(cx, cy - 4), (cx + 4, cy), (cx, cy + 4), (cx - 4, cy)])
    elif shape == "shield":
        pygame.draw.polygon(surf, fg, [(cx - 3, cy - 4), (cx + 3, cy - 4), (cx + 3, cy + 1), (cx, cy + 4), (cx - 3, cy + 1)])
    elif shape == "cross":
        pygame.draw.circle(surf, fg, (cx, cy), 3, 1)
        pygame.draw.line(surf, fg, (cx - 4, cy), (cx + 4, cy), 1)
        pygame.draw.line(surf, fg, (cx, cy - 4), (cx, cy + 4), 1)
    surf.blit(txt, (r.x + 7 + icon_w, r.y + (ph - txt.get_height()) // 2))
    return pw


def _role_colour(w) -> tuple[int, int, int]:
    return P1_COL if w.control == "P1" else (P2_COL if w.control == "P2" else CPU_COL)


def _draw_broadcast_fighter_card(
    surf: pygame.Surface,
    w,
    bx: int,
    by: int,
    card_w: int,
    mini_heads: dict[str, pygame.Surface],
    font: pygame.font.Font,
    small_font: pygame.font.Font,
    right_align: bool = False,
    extra_badge: str = "",
    rumble_meta: str = "",
) -> pygame.Rect:
    """Angled nameplate: portrait slab + role tag + italic name + health (with ghost) + momentum + SP + limbs."""
    t = pygame.time.get_ticks() / 1000.0
    mirror = right_align
    card_h = 58
    rect = pygame.Rect(bx, by, card_w, card_h)
    skew = 14
    is_hot = getattr(w, "hot_tag_timer", 0.0) > 0.0
    is_fin = w.momentum >= 100.0
    tiny = ui_font(10)
    name_f = display_font(20)

    # drop shadow + main plate
    surf.blit(_plate(card_w, card_h, skew, mirror, (0, 0, 0, 90), grad=False), (bx + 4, by + 4))
    surf.blit(_plate(card_w, card_h, skew, mirror, (12, 12, 17, 222)), (bx, by))

    # portrait slab in the wrestler's colour on the outer edge
    h_sz = 46
    slab_w = h_sz + 22
    slab = pygame.Rect(bx + card_w - slab_w, by, slab_w, card_h) if mirror else pygame.Rect(bx, by, slab_w, card_h)
    _slant(surf, slab, tuple(int(c * 0.55) for c in w.color), skew, mirror)
    edge = pygame.Rect(slab.x - 4, by, 10, card_h) if mirror else pygame.Rect(slab.right - 6, by, 10, card_h)
    role_c = (255, 226, 70) if (is_hot or is_fin) else _role_colour(w)
    _slant(surf, edge, role_c, skew, mirror)
    hx = slab.x + (slab_w - h_sz) // 2 + (4 if mirror else -4)
    hy = by + (card_h - h_sz) // 2
    head = mini_heads.get(w.roster_id)
    pygame.draw.rect(surf, INK, (hx - 1, hy - 1, h_sz + 2, h_sz + 2))
    if head is not None:
        surf.blit(pygame.transform.scale(head, (h_sz, h_sz)), (hx, hy))

    # inner region
    pad = 8
    if mirror:
        ix = bx + skew + pad
        iw = slab.x - 6 - ix
    else:
        ix = slab.right + 6
        iw = bx + card_w - skew - pad - ix

    # Row 1: tags + name
    role_tag = w.control if w.control in ("P1", "P2") else "CPU"
    if mirror:
        cur = ix + iw
        cur -= _draw_identity_badge(surf, cur, by + 6, role_tag, tiny, mirror=True) + 4
        if extra_badge:
            cur -= _draw_identity_badge(surf, cur, by + 6, extra_badge, tiny, mirror=True) + 4
        name_max_w = max(40, cur - ix - 2)
    else:
        cur = ix
        cur += _draw_identity_badge(surf, cur, by + 6, role_tag, tiny) + 4
        if extra_badge:
            cur += _draw_identity_badge(surf, cur, by + 6, extra_badge, tiny) + 4
        name_max_w = max(40, ix + iw - cur - 2)
    name_col = (255, 228, 92) if is_hot else WHITE
    name_s = f"{w.name} {rumble_meta}".strip() if rumble_meta else w.name
    ns = _render_fit(name_f, name_s.upper(), name_col, name_max_w)
    nsh = _render_fit(name_f, name_s.upper(), INK, name_max_w)
    nx = (cur - ns.get_width() - 2) if mirror else (cur + 2)
    ny = by + 1
    surf.blit(nsh, (nx + 2, ny + 2))
    surf.blit(ns, (nx, ny))

    # Row 2: health bar
    frac = max(0.0, min(1.0, (100.0 - float(w.damage)) / 100.0))
    draw_energy_bar(surf, ix, by + 28, iw, 10, w.damage, mirror=mirror, ghost=_ghost_frac(w, frac))

    # Row 3: momentum + SP token + limb pips
    my = by + 44
    lh = float(getattr(w, "limb_head", 0.0))
    lt = float(getattr(w, "limb_torso", 0.0))
    ll = float(getattr(w, "limb_legs", 0.0))
    show_limbs = (max(lh, lt, ll) >= 35.0 and iw >= 180)
    limb_reserve = 54 if show_limbs else 0
    sp_reserve = 34 + limb_reserve
    mom_w = max(40, iw - sp_reserve)
    mom_x = (ix + iw - mom_w) if mirror else ix
    _draw_momentum(surf, mom_x, my, mom_w, 7, w.momentum, w.color, t, mirror)

    sp_on = w.fighting_spirit > 0
    sp_col = GOLD if sp_on else (64, 66, 78)
    sp_x = (mom_x - 30) if mirror else (mom_x + mom_w + 8)
    dcx, dcy = sp_x + 6, my + 3
    pygame.draw.polygon(surf, INK, [(dcx, dcy - 6), (dcx + 6, dcy), (dcx, dcy + 6), (dcx - 6, dcy)])
    pygame.draw.polygon(surf, sp_col, [(dcx, dcy - 5), (dcx + 5, dcy), (dcx, dcy + 5), (dcx - 5, dcy)])
    surf.blit(tiny.render("SP", True, sp_col), (dcx + 8, my - 4))

    if show_limbs:
        lx0 = (sp_x - limb_reserve) if mirror else (sp_x + 30)
        for li, (l_tag, l_val) in enumerate((("H", lh), ("T", lt), ("L", ll))):
            px = lx0 + li * 17
            p_bg = (226, 38, 52) if l_val >= 65.0 else ((240, 160, 36) if l_val >= 35.0 else (40, 42, 52))
            p_fg = WHITE if l_val >= 35.0 else (130, 134, 150)
            pr = pygame.Rect(px, my - 3, 15, 12)
            _slant(surf, pr.inflate(2, 2), INK, 3)
            _slant(surf, pr, p_bg, 3)
            lt_s = tiny.render(l_tag, True, p_fg)
            surf.blit(lt_s, (pr.centerx - lt_s.get_width() // 2, pr.centery - lt_s.get_height() // 2))

    # accent rule along the top edge
    top = pygame.Rect(bx + (0 if mirror else skew), by, card_w - skew, 2)
    pygame.draw.rect(surf, role_c, top)

    # FINISHER ribbon tucked beneath the plate
    if is_fin:
        pulse = 0.5 + 0.5 * math.sin(t * 8.0)
        lab = tiny.render("FINISHER", True, INK)
        fin_s = f"{w.finisher_name}  [RB / F]".upper()
        ft = _render_fit(ui_font(11), fin_s, (255, 236, 130), card_w - lab.get_width() - 60)
        fw = lab.get_width() + ft.get_width() + 40
        fx = (bx + card_w - fw - 6) if mirror else (bx + 6)
        fr = pygame.Rect(fx, rect.bottom + 3, fw, 18)
        surf.blit(_plate(fw, 18, 8, mirror, (14, 12, 6, 230), grad=False), fr.topleft)
        chip = pygame.Rect(fr.x + (fw - lab.get_width() - 18 if mirror else 0), fr.y, lab.get_width() + 18, 18)
        gc = tuple(int(GOLD[k] + (255 - GOLD[k]) * pulse * 0.5) for k in range(3))
        _slant(surf, chip, gc, 8, mirror)
        surf.blit(lab, (chip.centerx - lab.get_width() // 2, chip.centery - lab.get_height() // 2))
        tx = (chip.x - ft.get_width() - 8) if mirror else (chip.right + 6)
        surf.blit(ft, (tx, fr.centery - ft.get_height() // 2))
        _slant(surf, fr, GOLD, 8, mirror, width=1)

    return rect


def _draw_top_center_bug(
    surf: pygame.Surface,
    elapsed: float,
    match_mode: str,
    ring_theme: str,
    gauntlet_streak: int,
    career_banner: str,
    objective_line: str,
    font: pygame.font.Font,
    small_font: pygame.font.Font,
    y_top: int = 8,
    clock_override: str = "",
) -> pygame.Rect:
    """TV scorebug: [ MODE ][ CLOCK ][ ARENA ] with an objective / title-stakes strip underneath."""
    mins = int(elapsed // 60)
    secs = int(elapsed % 60)
    clock_s = clock_override if clock_override else f"{mins:02d}:{secs:02d}"
    spec = RING_THEME_SPECS.get(ring_theme, {})
    arena_acc = spec.get("apron_top", (232, 62, 152))
    if sum(arena_acc) < 180:
        arena_acc = GOLD

    mode_s = f"GAUNTLET #{gauntlet_streak + 1}" if match_mode == "GAUNTLET" else match_mode
    sub_s = career_banner or objective_line

    lab_f = ui_font(12)
    clock_f = display_font(22)
    mode_t = lab_f.render(mode_s.upper(), True, WHITE)
    clock_t = clock_f.render(clock_s, True, INK)
    arena_t = render_spaced(ui_font(10), ring_theme.upper(), DIM, 1)
    mode_w = mode_t.get_width() + 30
    clock_w = max(78, clock_t.get_width() + 30)
    arena_w = min(170, arena_t.get_width() + 30)
    top_h = 28
    bw = mode_w + clock_w + arena_w - 16
    sub_w = 0
    if sub_s:
        sub_w = min(460, max(bw, ui_font(11).size(sub_s.upper())[0] + 40))
    total_w = max(bw, sub_w)
    bx = WINDOW_W // 2 - bw // 2
    bh = top_h + (20 if sub_s else 0)
    rect = pygame.Rect(WINDOW_W // 2 - total_w // 2, y_top, total_w, bh)

    surf.blit(_plate(bw, top_h, 10, False, (0, 0, 0, 90), grad=False), (bx + 3, y_top + 3))
    surf.blit(_plate(bw, top_h, 10, False, (12, 12, 17, 230)), (bx, y_top))
    mr = pygame.Rect(bx, y_top, mode_w, top_h)
    _slant(surf, mr, ACCENT, 10)
    surf.blit(mode_t, (mr.centerx - mode_t.get_width() // 2, mr.centery - mode_t.get_height() // 2))
    cr = pygame.Rect(mr.right - 8, y_top, clock_w, top_h)
    _slant(surf, cr, WHITE, 10)
    surf.blit(clock_t, (cr.centerx - clock_t.get_width() // 2, cr.centery - clock_t.get_height() // 2))
    ar = pygame.Rect(cr.right - 8, y_top, arena_w, top_h)
    at = _render_fit(ui_font(10), ring_theme.upper(), DIM, arena_w - 26)
    surf.blit(at, (ar.centerx - at.get_width() // 2, ar.centery - at.get_height() // 2))
    pygame.draw.rect(surf, arena_acc, (ar.x + 10, y_top + top_h - 2, arena_w - 22, 2))

    if sub_s:
        sx = WINDOW_W // 2 - sub_w // 2
        sy = y_top + top_h
        surf.blit(_plate(sub_w, 20, 8, True, (6, 6, 9, 214), grad=False), (sx, sy))
        s_col = GOLD if career_banner else (150, 216, 250)
        if career_banner:
            pygame.draw.rect(surf, GOLD, (sx + 8, sy + 19, sub_w - 16, 1))
        t2 = _render_fit(ui_font(11), sub_s.upper(), s_col, sub_w - 28)
        surf.blit(t2, (WINDOW_W // 2 - t2.get_width() // 2, sy + 10 - t2.get_height() // 2))
    return rect


def _ladder_objective_text(ladder, belt) -> str:
    if belt is None or ladder is None:
        return "SET UP LADDER & UNHOOK GOLD BELT"
    if belt.taken:
        return "BELT UNHOOKED!"
    pct = int(round(max(0.0, min(1.0, belt.unhook_prog)) * 100.0))
    if ladder.state == "standing" and ladder.under_belt():
        return f"BELT UNHOOK: {pct}%  •  CLIMB (Y) & GRAB GOLD!"
    if ladder.state == "carried":
        return f"BELT {pct}%  •  SET LADDER UNDER BELT (Y/E)"
    return f"BELT {pct}%  •  PICK UP LADDER (X/E) & SET UNDER BELT"


def draw_match_hud(
    surf: pygame.Surface,
    wrestlers: list,
    mini_heads: dict[str, pygame.Surface],
    elapsed: float,
    match_mode: str,
    gauntlet_streak: int,
    ringout_count: int,
    font: pygame.font.Font,
    small_font: pygame.font.Font,
    ring_theme: str = "CLASSIC WWF",
    hud_mode: str = "CLASSIC",
    career_banner: str = "",
    *,
    ladder=None,
    belt=None,
    rumble=None,
    near_tag_fn=None,
    event_banner: str = "",
    rules=None,
    falls_score: dict[int, int] | None = None,
    iron_man_overtime: bool = False,
) -> None:
    """Unified, readable, non-overlapping mode-aware HUD across all 12 match modes."""
    if not wrestlers:
        return

    is_rumble = (match_mode == "ROYAL RUMBLE")
    is_tag = (match_mode == "TAG TEAM" and len(wrestlers) == 4)
    is_ladder = (match_mode == "LADDER")
    is_cage = (match_mode == "STEEL CAGE")

    clock_override = ""
    falls_str = ""
    if falls_score is not None:
        t0 = int(falls_score.get(0, 0))
        t1 = int(falls_score.get(1, 0))
        falls_str = f"FALLS {t0}-{t1}"

    objective_line = ""
    if rules is not None and getattr(rules, "iron_man_mins", 0) > 0:
        rem = max(0.0, float(rules.iron_man_mins) * 60.0 - float(elapsed))
        if iron_man_overtime:
            clock_override = "OT!"
            objective_line = f"SUDDEN DEATH OVERTIME!!  •  {falls_str or 'FALLS 0-0'}"
        else:
            rm, rs = int(rem // 60), int(rem % 60)
            clock_override = f"{rm:02d}:{rs:02d}"
            objective_line = f"IRON MAN ({rules.iron_man_mins}M)  •  {falls_str or 'FALLS 0-0'}"
    elif rules is not None and getattr(rules, "falls_to_win", 1) >= 2:
        objective_line = f"2-OUT-OF-3 FALLS  •  {falls_str or 'FALLS 0-0'}"
    elif is_ladder:
        objective_line = _ladder_objective_text(ladder, belt)
    elif is_cage:
        if rules is not None and getattr(rules, "win_cage_escape", False):
            objective_line = "BLUE STEEL CAGE • PIN, SUB OR CLIMB OVER TOP!"
        else:
            objective_line = "PINFALL OR SUBMISSION ONLY (DOOR LOCKED)"
    elif match_mode == "NO DQ":
        objective_line = "ANYTHING GOES • CHAIR & TABLE LEGAL"
    elif match_mode == "TRAINING":
        objective_line = "PRACTICE RING • F1:BOXES  F2:DUMMY  F3:RESET  F4:FIN"
    elif rules is not None and not rules.is_default():
        if getattr(rules, "time_limit_mins", 0) > 0:
            rem = max(0.0, float(rules.time_limit_mins) * 60.0 - float(elapsed))
            rm, rs = int(rem // 60), int(rem % 60)
            clock_override = f"{rm:02d}:{rs:02d}"
        objective_line = rules.summary_tag(match_mode)
    elif event_banner and not career_banner:
        objective_line = event_banner

    # -------------------------------------------------------------------------
    #  1. TAG TEAM (2v2): Legal nameplates + apron partner strips
    # -------------------------------------------------------------------------
    if is_tag:
        card_w = 316
        tiny = ui_font(10)
        for team_i in (0, 1):
            t_members = [w for w in wrestlers if w.team_id == team_i]
            legal = next((w for w in t_members if getattr(w, "is_legal", False)), t_members[0])
            partner = next((w for w in t_members if w is not legal), t_members[-1])
            mirror = team_i == 1
            bx = 16 if team_i == 0 else (WINDOW_W - card_w - 16)
            crect = _draw_broadcast_fighter_card(
                surf, legal, bx, 8, card_w, mini_heads, font, small_font,
                right_align=mirror, extra_badge="LEGAL",
            )
            py = crect.bottom + (24 if legal.momentum >= 100.0 else 5)
            pw_full = card_w - 40
            px0 = (bx + card_w - pw_full) if mirror else bx
            prect = pygame.Rect(px0, py, pw_full, 28)
            tag_ready = bool(
                partner.role == "apron"
                and (near_tag_fn(legal) if near_tag_fn is not None else False)
                and getattr(legal, "tag_cooldown", 0.0) <= 0.0
            )
            hot_ready = tag_ready and legal.damage >= 70.0
            surf.blit(_plate(pw_full, 28, 10, mirror, (10, 10, 14, 214)), prect.topleft)
            bd_c = GOLD if hot_ready else ((92, 236, 146) if tag_ready else (P2_COL if partner.role != "apron" else (70, 72, 86)))
            _slant(surf, prect, bd_c, 10, mirror, width=2 if tag_ready else 1)

            phead = mini_heads.get(partner.roster_id)
            hx = (prect.right - 34) if mirror else (prect.x + 10)
            if phead is not None:
                surf.blit(pygame.transform.scale(phead, (22, 22)), (hx, py + 3))
            tx0 = (prect.x + 16) if mirror else (prect.x + 38)
            tw = pw_full - 56
            if hot_ready:
                status_s, st_col = "HOT TAG READY!! [LB/E]", GOLD
            elif tag_ready:
                status_s, st_col = "TAG READY! [LB/E]", (112, 246, 158)
            elif partner.role != "apron":
                status_s, st_col = "PARTNER SAVE!", (112, 232, 255)
            else:
                status_s, st_col = "APRON +HP", (150, 214, 172)
            lbl = _render_fit(tiny, f"{partner.name.upper()}  •  {status_s}", st_col, tw)
            surf.blit(lbl, ((tx0 + tw - lbl.get_width()) if mirror else tx0, py + 2))
            draw_energy_bar(surf, tx0, py + 17, tw, 6, partner.damage, mirror=mirror)

        bug = _draw_top_center_bug(
            surf, elapsed, match_mode, ring_theme, gauntlet_streak,
            career_banner, objective_line or "CORNER + LB/E: TAG  •  HOT TAG AT 70% DMG",
            font, small_font, y_top=8, clock_override=clock_override,
        )
        if ringout_count > 0:
            _draw_ringout_pill(surf, ringout_count, bug.bottom + 6, font)
        return

    # -------------------------------------------------------------------------
    #  2. SINGLES / LADDER / STEEL CAGE / NO DQ / CAREER / TRAINING (<=2 non-Rumble)
    # -------------------------------------------------------------------------
    if len(wrestlers) <= 2 and not is_rumble:
        card_w = 332
        if len(wrestlers) >= 1:
            _draw_broadcast_fighter_card(
                surf, wrestlers[0], 16, 8, card_w, mini_heads, font, small_font,
                right_align=False,
            )
        if len(wrestlers) >= 2:
            _draw_broadcast_fighter_card(
                surf, wrestlers[1], WINDOW_W - card_w - 16, 8, card_w, mini_heads, font, small_font,
                right_align=True,
            )
        bug = _draw_top_center_bug(
            surf, elapsed, match_mode, ring_theme, gauntlet_streak,
            career_banner, objective_line, font, small_font, y_top=8,
            clock_override=clock_override,
        )
        if ringout_count > 0:
            _draw_ringout_pill(surf, ringout_count, bug.bottom + 6, font)
        return

    # -------------------------------------------------------------------------
    #  3. MULTI-MAN (3-6 FIGHTERS) & ROYAL RUMBLE — CLASSIC vs ALL (F11)
    # -------------------------------------------------------------------------
    p1_w = next((w for w in wrestlers if w.control == "P1"), wrestlers[0])
    tgt_w = (
        p1_w.target
        if (getattr(p1_w, "target", None) in wrestlers and p1_w.target is not p1_w)
        else next((w for w in wrestlers if w is not p1_w), None)
    )

    def _rumble_meta(w) -> str:
        if not is_rumble or rumble is None:
            return ""
        st = rumble.stats.get(w.roster_id)
        if not st:
            return ""
        return f"#{st['entry_no']} ({st['eliminations']}K)"

    if hud_mode == "CLASSIC":
        card_w = 316
        _draw_broadcast_fighter_card(
            surf, p1_w, 16, 8, card_w, mini_heads, font, small_font,
            right_align=False, rumble_meta=_rumble_meta(p1_w),
        )
        if tgt_w is not None:
            tgt_badge = "LOCK" if getattr(p1_w, "manual_target_lock", False) else "TGT"
            _draw_broadcast_fighter_card(
                surf, tgt_w, WINDOW_W - card_w - 16, 8, card_w, mini_heads, font, small_font,
                right_align=True, extra_badge=tgt_badge, rumble_meta=_rumble_meta(tgt_w),
            )
        if not is_rumble:
            bug = _draw_top_center_bug(
                surf, elapsed, f"{match_mode} ({len(wrestlers)})", ring_theme,
                gauntlet_streak, career_banner, "TAB/V: TARGET  •  F11: ALL HUD",
                font, small_font, y_top=8,
            )
            if ringout_count > 0:
                _draw_ringout_pill(surf, ringout_count, bug.bottom + 6, font)

        if len(wrestlers) >= 3:
            _draw_micro_roster_strip(surf, wrestlers, p1_w, tgt_w, small_font, is_rumble=is_rumble)
        return

    # F11: ALL FIGHTERS COMPACT TOP STRIP (3-6 Fighters & Rumble!)
    n = len(wrestlers)
    gap = 4
    card_w = min(214, (WINDOW_W - 24 - (n - 1) * gap) // max(1, n))
    card_h = 48
    total_w = n * card_w + (n - 1) * gap
    start_x = (WINDOW_W - total_w) // 2
    cy = 6
    t = pygame.time.get_ticks() / 1000.0
    tiny = ui_font(10)
    name_f = ui_font(12)
    for w in wrestlers:
        rect = pygame.Rect(start_x, cy, card_w, card_h)
        is_tgt = (w is tgt_w)
        is_locked = is_tgt and getattr(p1_w, "manual_target_lock", False)
        surf.blit(_plate(card_w, card_h, 8, False, (12, 12, 17, 224)), rect.topleft)
        role_c = (
            P1_COL if w.control == "P1"
            else (P2_COL if w.control == "P2" else (ACCENT if is_tgt else (70, 72, 86)))
        )
        # colour slab + portrait
        slab = pygame.Rect(start_x, cy, 44, card_h)
        _slant(surf, slab, tuple(int(c * 0.55) for c in w.color), 8)
        _slant(surf, pygame.Rect(slab.right - 5, cy, 7, card_h), role_c, 8)
        head = mini_heads.get(w.roster_id)
        if head is not None:
            surf.blit(pygame.transform.scale(head, (32, 32)), (start_x + 6, cy + 8))

        tx = start_x + 48
        bar_w = card_w - 60
        tag_pref = "P1 " if w.control == "P1" else ("P2 " if w.control == "P2" else ("* " if is_locked else ("> " if is_tgt else "")))
        eno_s = f"#{getattr(w, 'rumble_entry_no', 0)} " if (is_rumble and getattr(w, "rumble_entry_no", 0) > 0) else ""
        nm_col = (255, 228, 92) if w.control == "P1" else ((255, 150, 140) if is_tgt else WHITE)
        nm = _render_fit(name_f, f"{tag_pref}{eno_s}{w.name}".upper(), nm_col, bar_w - 10)
        surf.blit(nm, (tx, cy + 3))

        if w.fighting_spirit > 0:
            dcx, dcy = start_x + card_w - 12, cy + 10
            pygame.draw.polygon(surf, GOLD, [(dcx, dcy - 4), (dcx + 4, dcy), (dcx, dcy + 4), (dcx - 4, dcy)])

        frac = max(0.0, min(1.0, (100.0 - float(w.damage)) / 100.0))
        draw_energy_bar(surf, tx, cy + 21, bar_w, 8, w.damage, ghost=_ghost_frac(w, frac))
        has_badge_r = (w.momentum >= 100.0) or is_tgt
        mom_w_all = max(24, bar_w - (34 if has_badge_r else 0))
        _draw_momentum(surf, tx, cy + 35, mom_w_all, 5, w.momentum, w.color, t, False)
        if w.momentum >= 100.0:
            ft = tiny.render("FIN!", True, GOLD)
            surf.blit(ft, (start_x + card_w - ft.get_width() - 10, cy + 31))
        elif is_tgt:
            tt = tiny.render("LOCK" if is_locked else "TGT", True, (255, 118, 102))
            surf.blit(tt, (start_x + card_w - tt.get_width() - 10, cy + 31))
        pygame.draw.rect(surf, role_c, (start_x + 8, cy, card_w - 8, 2))

        start_x += card_w + gap

    if not is_rumble:
        mins = int(elapsed // 60)
        secs = int(elapsed % 60)
        ctxt = ui_font(11).render(f"{mins:02d}:{secs:02d}   {match_mode} ({n} MEN)  •  {ring_theme}  •  F11: CLASSIC HUD".upper(), True, WHITE)
        pw = ctxt.get_width() + 36
        pill = pygame.Rect(WINDOW_W // 2 - pw // 2, 58, pw, 20)
        surf.blit(_plate(pw, 20, 8, False, (10, 10, 14, 226), grad=False), pill.topleft)
        _slant(surf, pygame.Rect(pill.x, pill.y, 16, 20), ACCENT, 8)
        surf.blit(ctxt, (pill.x + 22, pill.centery - ctxt.get_height() // 2))
        if ringout_count > 0:
            _draw_ringout_pill(surf, ringout_count, pill.bottom + 4, font)


def _draw_micro_roster_strip(
    surf: pygame.Surface,
    wrestlers: list,
    p1_w,
    tgt_w,
    small_font: pygame.font.Font,
    is_rumble: bool = False,
) -> None:
    """Slim bottom-centre angled status chips in CLASSIC multi-man mode so all 3-6 fighters stay readable."""
    n = len(wrestlers)
    pill_w = min(136, (WINDOW_W - 80) // max(1, n))
    gap = 4
    total_w = n * pill_w + (n - 1) * gap
    x0 = WINDOW_W // 2 - total_w // 2
    y0 = WINDOW_H - 48
    tiny = ui_font(10)
    for i, w in enumerate(wrestlers):
        x = x0 + i * (pill_w + gap)
        r = pygame.Rect(x, y0, pill_w, 20)
        surf.blit(_plate(pill_w, 20, 7, False, (8, 8, 12, 210), grad=False), (x, y0))
        is_p1 = (w is p1_w)
        is_tgt = (w is tgt_w)
        bd = P1_COL if is_p1 else (ACCENT if is_tgt else (60, 62, 76))
        _slant(surf, pygame.Rect(x, y0, 10, 20), bd, 7)
        if is_p1 or is_tgt:
            _slant(surf, r, bd, 7, width=1)
        pref = "P1 " if is_p1 else ("TGT " if is_tgt else (f"#{getattr(w, 'rumble_entry_no', 0)} " if is_rumble else ""))
        lbl = _render_fit(tiny, f"{pref}{_short_wrestler_name(w.name)}", (255, 228, 108) if is_p1 else ((255, 160, 148) if is_tgt else (220, 222, 234)), pill_w - 54)
        surf.blit(lbl, (x + 13, y0 + 10 - lbl.get_height() // 2))
        bx, bw = x + pill_w - 38, 28
        frac = max(0.0, (100.0 - float(w.damage)) / 100.0)
        _slant(surf, pygame.Rect(bx, y0 + 7, bw, 6), (30, 30, 38), 3)
        fw = int(bw * frac)
        if fw > 3:
            _slant(surf, pygame.Rect(bx, y0 + 7, fw, 6), _ease_col(frac), 3)


def _draw_ringout_pill(surf: pygame.Surface, ringout_count: int, y: int, font: pygame.font.Font) -> None:
    lab = ui_font(11).render("RING-OUT", True, WHITE)
    cnt = display_font(20).render(f"{ringout_count} / 10", True, WHITE)
    w = lab.get_width() + cnt.get_width() + 52
    pill = pygame.Rect(WINDOW_W // 2 - w // 2, y, w, 26)
    surf.blit(_plate(w, 26, 10, False, (30, 6, 10, 230), grad=False), pill.topleft)
    chip = pygame.Rect(pill.x, y, lab.get_width() + 24, 26)
    _slant(surf, chip, ACCENT, 10)
    surf.blit(lab, (chip.centerx - lab.get_width() // 2, chip.centery - lab.get_height() // 2))
    surf.blit(cnt, (chip.right + 8, pill.centery - cnt.get_height() // 2))
    # 10-step progress ticks
    for k in range(10):
        c = ACCENT if k < ringout_count else (70, 40, 44)
        pygame.draw.rect(surf, c, (pill.x + 12 + k * ((w - 24) // 10), pill.bottom - 3, (w - 24) // 10 - 2, 2))
