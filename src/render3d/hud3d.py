"""Match HUD for the 3D game, in the broadcast-studio style (render3d.studio_ui), drawn on the 2D
overlay (1280x720 design size, scales with the overlay).

    nameplates   top corners: name, P1 / CPU tag, HEALTH (a bar that drains as he takes punishment,
                 coloured by how worn he is - the lock-up moves change at 25 % and 50 %) and the
                 SPECIAL meter (four segments, fills from his offence; full = the finisher is on X
                 in the lock-up)
    match chip   top centre: the match type and the clock
    lock-up      a tug-of-war meter between the two names, MASH; for a human, what each lock-up
                 button throws right now, as keycaps
    submission   who has whom in what; the man in the hold mashes to escape
    cage         a man on the steel: climbing / on top, his escape meter, and what the human can do
    result       draw_result: the winner card at the end
"""
from __future__ import annotations

import math
import os

import pygame

from render3d import studio_ui as UI

PHASES = ((25.0, "FRESH", UI.GREEN), (50.0, "WORN", UI.AMBER), (75.0, "BEATEN", UI.ORANGE),
          (101.0, "IN DANGER", UI.DANGER))
SIDE_COL = {"P1": UI.BLUE, "P2": (60, 200, 220), "P3": (72, 200, 104), "P4": (186, 104, 236), "CPU": UI.RED}
HUMANS = ("P1", "P2", "P3", "P4")            # P3 / P4 play in the Royal Rumble (WRC22)


RESULT_CARD = [None]                           # this frame's result card (pygame.Rect), if one is up


def rebuild_palette() -> None:
    """WRC11.4: take the status colours from studio_ui again (Settings > COLOUR MODE changed them)."""
    global PHASES
    PHASES = ((25.0, "FRESH", UI.GREEN), (50.0, "WORN", UI.AMBER), (75.0, "BEATEN", UI.ORANGE),
              (101.0, "IN DANGER", UI.DANGER))
    SIDE_COL.update({"P1": UI.BLUE, "CPU": UI.RED})
MATCH_NAMES = {
    "SINGLES": "SINGLES MATCH",
    "TAG TEAM": "TAG TEAM MATCH",
    "ROYAL RUMBLE": "20-MAN ROYAL RUMBLE",
    "STEEL CAGE": "STEEL CAGE MATCH",
    "LAST MAN STANDING": "LAST MAN STANDING",
    "FALLS COUNT ANYWHERE": "FALLS COUNT ANYWHERE",
    "LADDER": "LADDER MATCH",
    "NO DQ": "NO DQ / EXTREME",
    "HELL IN A CELL": "HELL IN A CELL",
    "TRIPLE THREAT": "TRIPLE THREAT",
    "FATAL 4-WAY": "FATAL 4-WAY",
    "ELIMINATION CHAMBER": "ELIMINATION CHAMBER",
    "SURVIVOR SERIES": "SURVIVOR SERIES",
    "WARGAMES": "WARGAMES",
}


def _phase(dmg):
    for lim, name, col in PHASES:
        if dmg < lim:
            return name, col
    return PHASES[-1][1], PHASES[-1][2]


def _side(w):
    return w.control if w.control in HUMANS else "CPU"


def _stamina_tier(stam: float, t: float):
    s = max(0.0, min(100.0, float(stam)))
    if s <= 22.0:
        pulse = 0.86 + 0.14 * math.sin(t * 10.0)
        col = tuple(min(255, int(c * pulse)) for c in (255, 92, 96))
        return f"GASSED! {int(s)}%", col, True
    if s <= 50.0:
        return f"TIRED {int(s)}%", UI.AMBER, False
    return f"{int(s)}%", (56, 214, 158), False


def _momentum_tier(mom: float, t: float):
    if mom >= 100.0:
        pulse = 0.5 + 0.5 * math.sin(t * 9.0)
        col = tuple(min(255, int(c * (0.82 + 0.28 * pulse))) for c in UI.GOLD)
        return "FINISHER READY!", col, True
    if mom >= 70.0:
        return f"ON FIRE! {int(mom)}%", UI.ORANGE, False
    if mom >= 35.0:
        return f"HOT {int(mom)}%", (60, 210, 240), False
    return f"MOMENTUM {int(mom)}%", (88, 134, 210), False


_MUGSHOT_CACHE: dict = {}
_DMG_GHOST: dict[int, float] = {}   # AAA-4: trailing white damage-ghost value per wrestler id


def _get_mugshot(roster_id: str, size: int = 54):
    """Crisp square arcade wrestler mugshot for the WrestleFest HUD (guaranteed for all 44 legends)."""
    key = (roster_id, size)
    if key in _MUGSHOT_CACHE:
        return _MUGSHOT_CACHE[key]
    import json
    from pathlib import Path
    try:
        from app_paths import get_resource_root
        root = Path(get_resource_root())
    except Exception:
        root = Path(__file__).resolve().parents[2]
    surf = None
    # 1. Check studio hero/card portraits first (e.g. our 16 new studio legends)
    dirs = [root / "assets" / "ui3d" / "menu_cache", root / "build" / "menu_cache", root / "build" / "live" / "cache"]
    try:                                   # WRC13: created wrestlers / restyled legends: the game's own render first
        from render3d import attire as _AT
        if _AT.attire_of(roster_id) is not None:
            dirs.insert(0, dirs.pop())
    except Exception:
        pass
    for base_d in dirs:
        for fn, crop_top in ((f"hero_{roster_id}.png", True), (f"card_{roster_id}.png", False)):
            p = base_d / fn
            if p.exists():
                try:
                    raw = pygame.image.load(str(p)).convert_alpha()
                    rw, rh = raw.get_size()
                    if crop_top:
                        cw, ch = int(rw * 0.58), int(rh * 0.34)
                        rect = pygame.Rect((rw - cw) // 2, int(rh * 0.02), cw, ch)
                        sub = raw.subsurface(rect.clip(raw.get_rect()))
                    else:
                        sub = raw
                    out = pygame.Surface((size, size))
                    out.fill((24, 38, 78))
                    out.blit(pygame.transform.smoothscale(sub, (size, size)), (0, 0))
                    surf = out
                    break
                except Exception:
                    pass
        if surf is not None:
            break
    # 2. Universal fallback: crop upper torso & head directly from the legend's baked arcade2d atlas!
    if surf is None:
        fdir = root / "build" / "arcade2d" / "fighters"
        mp = fdir / f"{roster_id}_meta.json"
        if mp.exists():
            try:
                meta = json.loads(mp.read_text(encoding="utf-8"))
                atlas = pygame.image.load(str(fdir / meta["atlas"])).convert_alpha()
                r0 = meta["clips"]["idle"][0]["r"]
                f_sub = atlas.subsurface(pygame.Rect(r0))
                fw, fh = f_sub.get_size()
                cw = min(fw, max(24, int(fh * 0.44)))
                ch = min(fh, max(24, int(fh * 0.44)))
                crop_r = pygame.Rect(max(0, (fw - cw) // 2), 0, cw, ch).clip(f_sub.get_rect())
                out = pygame.Surface((size, size))
                out.fill((24, 38, 78))
                out.blit(pygame.transform.smoothscale(f_sub.subsurface(crop_r), (size, size)), (0, 0))
                surf = out
            except Exception:
                pass
    _MUGSHOT_CACHE[key] = surf
    return surf


def _nameplate(surf, w, left: bool, t: float):
    u = UI.scale(surf)
    W = surf.get_width()
    mom = float(getattr(w, "momentum", 0.0))
    m_lbl, m_col, full = _momentum_tier(mom, t)
    if os.environ.get("FPSPW_PURE_2D") == "1":
        # Authentic WWF WrestleFest Arcade Portrait HUD (square mugshot + chunky vivid POWER bar!)
        pw, ph = int(356 * u), int(68 * u)
        x = int(12 * u) if left else W - int(12 * u) - pw
        y = int(8 * u)
        side = _side(w)
        col = (64, 152, 255) if side == "P1" else ((60, 210, 230) if side == "P2" else (232, 46, 56))
        r = UI.panel(
            surf, (x, y, pw, ph), alpha=228, radius=int(6 * u),
            edge=m_col if full else (240, 212, 68),
            top_rule=m_col if full else col,
        )
        ms = int(54 * u)
        mx = (r.left + int(7 * u)) if left else (r.right - int(7 * u) - ms)
        my = r.top + int(7 * u)
        mug = _get_mugshot(str(getattr(w, "roster_id", "")), ms)
        if mug is not None:
            surf.blit(mug, (mx, my))
        pygame.draw.rect(surf, UI.GOLD if full else UI.WHITE, (mx, my, ms, ms), 2)
        # Name & 1P/CPU badge beside portrait
        bx0 = (mx + ms + int(10 * u)) if left else (r.left + int(10 * u))
        bw = pw - ms - int(26 * u)
        nx = bx0 if left else (bx0 + bw)
        nr = UI.text(surf, nx, r.top + int(5 * u), str(w.name).upper(), int(19 * u), UI.WHITE, "ExtraBold",
                     anchor="topleft" if left else "topright")
        tag_lbl = "1P" if side == "P1" else side
        if left:
            UI.tag(surf, nr.right + int(8 * u), nr.centery + int(1 * u), tag_lbl, col, int(11 * u), anchor="midleft")
        else:
            UI.tag(surf, nr.left - int(8 * u), nr.centery + int(1 * u), tag_lbl, col, int(11 * u), anchor="midright")
        # Classic WrestleFest chunky POWER bar (drains GREEN -> YELLOW -> RED!)
        dmg = max(0.0, min(100.0, float(getattr(w, "damage", 0.0))))
        hp_frac = max(0.0, 1.0 - dmg / 100.0)
        hp_col = (46, 224, 86) if hp_frac > 0.55 else ((250, 214, 42) if hp_frac > 0.25 else (238, 42, 48))
        bar = pygame.Rect(bx0, r.top + int(27 * u), bw, int(13 * u))
        pygame.draw.rect(surf, (18, 22, 34), bar)
        fw = int(bar.w * hp_frac)
        if fw > 0:
            fx = bar.left if left else (bar.right - fw)
            pygame.draw.rect(surf, hp_col, (fx, bar.top, fw, bar.h))
            # Glossy arcade top highlight strip
            hi_c = tuple(min(255, c + 65) for c in hp_col)
            pygame.draw.rect(surf, hi_c, (fx, bar.top + 1, fw, max(2, int(3 * u))))
        pygame.draw.rect(surf, (236, 240, 250), bar, 2)
        # Compact STAMINA bar underneath health
        stam = max(0.0, min(100.0, float(getattr(w, "stamina", 100.0))))
        _s_lbl, s_col, _s_low = _stamina_tier(stam, t)
        stb = pygame.Rect(bx0, bar.bottom + int(3 * u), bw, int(7 * u))
        UI.pill_bar(surf, stb, stam / 100.0, s_col, right_to_left=not left)
        # Compact SPECIAL / FINISHER bar underneath
        sb = pygame.Rect(bx0, stb.bottom + int(3 * u), bw, int(9 * u))
        UI.pill_bar(surf, sb, mom / 100.0, m_col, right_to_left=not left, segments=4, glow=(full or mom >= 70.0))
        if full:
            UI.text(surf, sb.centerx, sb.centery, "FINISHER READY!", int(9 * u), (14, 18, 32), "ExtraBold",
                    anchor="center", shadow=False)
        return
    # WRC9.5: read at a glance: a HEALTH bar that drains (green, amber, orange, red), the phase in
    # words beside it, and stamina / momentum under it; labels at 13 px, bars 10-16 px.
    pw, ph = int(418 * u), int(140 * u)
    x = int(18 * u) if left else W - int(18 * u) - pw
    r = UI.panel(
        surf, (x, int(12 * u), pw, ph), alpha=222, radius=int(10 * u),
        edge=m_col if full else UI.CARD_EDGE,
        top_rule=m_col if full else UI.GOLD,
    )
    side = _side(w)
    col = SIDE_COL[side]
    stripe = pygame.Rect(r.left if left else r.right - int(6 * u), r.top + int(8 * u), int(6 * u), r.h - int(16 * u))
    pygame.draw.rect(surf, col, stripe, border_radius=int(3 * u))
    ms = int(58 * u)
    mug = _get_mugshot(str(getattr(w, "roster_id", "")), ms)
    pad = int(16 * u)
    if mug is not None:
        mx = (r.left + int(12 * u)) if left else (r.right - int(12 * u) - ms)
        my = r.top + int(14 * u)
        surf.blit(mug, (mx, my))
        pygame.draw.rect(surf, UI.GOLD if full else col, (mx, my, ms, ms), 2, border_radius=int(4 * u))
        inner_l = (mx + ms + int(10 * u)) if left else (r.left + pad)
        inner_r = (r.right - pad) if left else (mx - int(10 * u))
    else:
        inner_l, inner_r = r.left + pad, r.right - pad
    nx = inner_l if left else inner_r
    nr = UI.text(surf, nx, r.top + int(6 * u), str(w.name).upper(), int(22 * u), UI.WHITE, "ExtraBold",
                 anchor="topleft" if left else "topright")
    if left:
        UI.tag(surf, min(inner_r - int(36 * u), nr.right + int(8 * u)), nr.centery + int(1 * u), side, col, int(12 * u), anchor="midleft")
    else:
        UI.tag(surf, max(inner_l + int(36 * u), nr.left - int(8 * u)), nr.centery + int(1 * u), side, col, int(12 * u), anchor="midright")
    dmg = max(0.0, min(100.0, float(getattr(w, "damage", 0.0))))
    wid = id(w)
    g_prev = _DMG_GHOST.get(wid, dmg)
    g_cur = dmg if dmg > g_prev else max(dmg, g_prev - 0.55)   # (lags behind: the chunk just lost)
    _DMG_GHOST[wid] = g_cur
    if str(getattr(w, "state", "")) == "dizzy":
        pname = "STUNNED!"
        pcol = UI.GOLD if int(t * 7.0) % 2 == 0 else UI.DANGER
    else:
        pname, pcol = _phase(dmg)
    bw = max(80, inner_r - inner_l)
    lab_a, lab_b = ("topleft", "topright") if left else ("topright", "topleft")
    lab_px = int(13 * u)
    y1 = r.top + int(36 * u)
    UI.text(surf, nx, y1, "HEALTH", lab_px, UI.INK, "Bold", anchor=lab_a, shadow=False)
    UI.text(surf, inner_r if left else inner_l, y1, pname, lab_px, pcol, "ExtraBold", anchor=lab_b, shadow=False)
    bar = pygame.Rect(inner_l, y1 + int(16 * u), bw, int(16 * u))
    hp = 1.0 - dmg / 100.0
    UI.pill_bar(surf, bar, hp, pcol, right_to_left=not left, segments=4, glow=(dmg >= 75.0))
    if g_cur > dmg + 0.5:                                 # the health just lost, in white, shrinking
        lost = int(bar.w * (g_cur - dmg) / 100.0)
        keep = int(bar.w * hp)
        if lost > 1:
            gx = (bar.left + keep) if left else (bar.right - keep - lost)
            pygame.draw.rect(surf, (248, 248, 255), (gx, bar.top + 2, lost, bar.h - 4), border_radius=3)
    # stamina and momentum: two rows, label left, value right, bar under
    stam = max(0.0, min(100.0, float(getattr(w, "stamina", 100.0))))
    s_lbl, s_col, s_low = _stamina_tier(stam, t)
    y_st = bar.bottom + int(6 * u)
    UI.text(surf, nx, y_st, "STAMINA", lab_px, s_col if s_low else UI.INK,
            "ExtraBold" if s_low else "Bold", anchor=lab_a, shadow=False)
    UI.text(surf, inner_r if left else inner_l, y_st, s_lbl, lab_px, s_col, "ExtraBold", anchor=lab_b, shadow=False)
    st_bar = pygame.Rect(inner_l, y_st + int(16 * u), bw, int(10 * u))
    UI.pill_bar(surf, st_bar, stam / 100.0, s_col, right_to_left=not left, glow=s_low)
    y2 = st_bar.bottom + int(5 * u)
    UI.text(surf, nx, y2, "MOMENTUM", lab_px, UI.GOLD if full else UI.INK,
            "ExtraBold" if full else "Bold", anchor=lab_a, shadow=False)
    UI.text(surf, inner_r if left else inner_l, y2, m_lbl, lab_px, m_col, "ExtraBold", anchor=lab_b, shadow=False)
    sb = pygame.Rect(inner_l, y2 + int(16 * u), bw, int(11 * u))
    UI.pill_bar(surf, sb, mom / 100.0, m_col, right_to_left=not left, segments=4, glow=(full or mom >= 70.0))


def _match_chip(surf, sim, ladder_banner=None):
    u = UI.scale(surf)
    W = surf.get_width()
    secs = int(float(getattr(sim, "match_elapsed", 0.0)))
    if ladder_banner:
        top_txt, sub_txt, is_title = ladder_banner
        cw, ch = int(288 * u), int(56 * u)
        r = UI.panel(
            surf, (W // 2 - cw // 2, int(12 * u), cw, ch), alpha=220, radius=int(9 * u),
            edge=UI.GOLD if is_title else UI.CARD_EDGE,
            top_rule=UI.GOLD if is_title else UI.RED,
        )
        UI.text(surf, r.centerx, r.top + int(6 * u), str(top_txt).upper(), int(13 * u),
                UI.GOLD if is_title else UI.INK, "ExtraBold", anchor="midtop", shadow=False)
        row_y = r.bottom - int(6 * u)
        if sub_txt:
            UI.text(surf, r.left + int(14 * u), row_y, str(sub_txt).upper(), int(13 * u),
                    UI.MUTED, "SemiBold", anchor="bottomleft", shadow=False)
            UI.text(surf, r.right - int(14 * u), row_y, f"{secs // 60}:{secs % 60:02d}", int(20 * u),
                    UI.WHITE, "ExtraBold", anchor="bottomright", shadow=False)
        else:
            UI.text(surf, r.centerx, row_y, f"{secs // 60}:{secs % 60:02d}", int(21 * u),
                    UI.WHITE, "ExtraBold", anchor="midbottom", shadow=False)
        return
    mode = MATCH_NAMES.get(str(getattr(sim, "match_mode", "SINGLES")), str(getattr(sim, "match_mode", "")))
    if os.environ.get("FPSPW_PURE_2D") == "1":
        # The arcade overlay owns the TIME and CREDIT readouts below this label.
        H = surf.get_height()
        UI.text(surf, W - int(18 * u), H - int(50 * u), mode, int(15 * u),
                (236, 242, 255), "ExtraBold", anchor="midright")
        return
    cw, ch = int(170 * u), int(48 * u)
    r = UI.panel(surf, (W // 2 - cw // 2, int(14 * u), cw, ch), alpha=200, radius=int(8 * u))
    UI.text(surf, r.centerx, r.top + int(5 * u), mode, int(12 * u), UI.MUTED, "SemiBold", anchor="midtop", shadow=False)
    UI.text(surf, r.centerx, r.bottom - int(4 * u), f"{secs // 60}:{secs % 60:02d}", int(22 * u), UI.WHITE,
            "ExtraBold", anchor="midbottom", shadow=False)


def _bottom_panel(surf, w_frac=0.42, h=78):
    u = UI.scale(surf)
    W, H = surf.get_size()
    pw, ph = int(W * w_frac), int(h * u)
    return UI.panel(surf, (W // 2 - pw // 2, H - ph - int(58 * u), pw, ph), alpha=222, radius=int(10 * u),
                    top_rule=UI.GOLD)


def _key_row(surf, items, y):
    """A centred row of keycap + label hints (no band)."""
    u = UI.scale(surf)
    W = surf.get_width()
    k_px, t_px, gap = int(12 * u), int(14 * u), int(18 * u)
    widths = [UI.text_w(k, k_px, "ExtraBold") + int(k_px * 1.1) + int(6 * u) + UI.text_w(str(m).upper(), t_px, "SemiBold")
              for k, m in items]
    total = sum(widths) + gap * max(0, len(items) - 1)
    strip = pygame.Rect(W // 2 - total // 2 - int(14 * u), y - int(15 * u), total + int(28 * u), int(30 * u))
    UI.panel(surf, strip, alpha=190, radius=strip.h // 2, edge=None, shadow=False)
    x = strip.left + int(14 * u)
    for (k, m), w in zip(items, widths):
        kw = UI.keycap(surf, x, y, k, k_px)
        UI.text(surf, x + kw + int(6 * u), y, str(m).upper(), t_px, UI.INK, "SemiBold", anchor="midleft", shadow=False)
        x += w + gap


def _lockup(surf, sim, it, t):
    import prototype as PR
    u = UI.scale(surf)
    m = float(getattr(it, "proto_mash", 0.0))
    left_w = [w for w in sim.wrestlers if getattr(w, "role", "active") == "active"][0]
    if it.p1 is not left_w:
        m = -m                                     # + = the left-hand (top-left plate) wrestler winning
    lw, rw = (it.p1, it.p2) if it.p1 is left_w else (it.p2, it.p1)
    r = _bottom_panel(surf)
    lc, rc = SIDE_COL[_side(lw)], SIDE_COL[_side(rw)]
    if lc == rc:
        rc = UI.RED if lc != UI.RED else UI.BLUE
    pad = int(18 * u)
    UI.text(surf, r.left + pad, r.top + int(10 * u), str(lw.name).upper(), int(16 * u), lc, "ExtraBold")
    UI.text(surf, r.right - pad, r.top + int(10 * u), str(rw.name).upper(), int(16 * u), rc, "ExtraBold", anchor="topright")
    pulse = 0.5 + 0.5 * math.sin(t * 12.0)
    hold = getattr(it, "proto_hold", None)
    if hold is not None:
        # chain wrestling: the hold's name, the beat flash when a reversal can land, and the controls
        import chain_wrestling as CW
        hot = CW.window_open(hold)
        UI.tag(surf, r.centerx, r.top + int(19 * u), str(hold["name"]),
               UI.GOLD if hot else (226, 232, 244), int(16 * u), anchor="center")
        human_in = next((w for w in (hold["holder"], hold["victim"]) if getattr(w, "control", "CPU") != "CPU"), None)
        if human_in is hold["victim"]:
            tip = "LT / SHIFT ON THE FLASH: REVERSE  -  MASH A/B/X: FIGHT OUT"
        elif human_in is hold["holder"]:
            tip = "MASH A: KEEP CONTROL  -  B / X: FINISH  -  Y: CHANGE HOLD"
        else:
            tip = ""
        if tip:
            UI.text(surf, r.centerx, r.bottom - int(8 * u), tip, int(13 * u), UI.WHITE, "Bold", anchor="midbottom", shadow=False)
        if hot:
            ring = pygame.Rect(0, 0, int(40 * u), int(40 * u))
            ring.center = (r.centerx, r.top + int(19 * u))
            pygame.draw.ellipse(surf, UI.GOLD, ring.inflate(int(150 * u), 0), max(2, int(3 * u)))
    else:
        timing_on = (PR.active_lockup_mode() == "TIMING"
                     and any(getattr(w, "control", "CPU") in HUMANS for w in (it.p1, it.p2)))
        if timing_on:
            t_res = str(getattr(it, "proto_timing_result", "") or "")
            lbl = t_res if t_res else "TIMING — PRESS IN GOLD!"
            col = UI.GREEN if t_res == "PERFECT!" else (UI.GOLD if not t_res else UI.AMBER)
            UI.tag(surf, r.centerx, r.top + int(19 * u), lbl, col, int(15 * u), anchor="center")
        else:
            UI.tag(surf, r.centerx, r.top + int(19 * u), "MASH!", tuple(int(c * (0.7 + 0.3 * pulse)) for c in UI.RED),
                   int(16 * u), anchor="center")
    bar = pygame.Rect(r.left + pad, r.top + int(42 * u), r.w - 2 * pad, int(18 * u))
    pygame.draw.rect(surf, (10, 14, 30), bar, border_radius=bar.h // 2)
    timing_bar = (hold is None and PR.active_lockup_mode() == "TIMING"
                  and any(getattr(w, "control", "CPU") in HUMANS for w in (it.p1, it.p2)))
    if timing_bar:
        span = max(1.0, float(getattr(PR, "MASH_TIMEOUT", 1.3)))
        lo, hi = PR.TIMING_SWEET_WINDOW
        gx0 = bar.left + int(bar.w * max(0.0, min(1.0, lo / span)))
        gx1 = bar.left + int(bar.w * max(0.0, min(1.0, hi / span)))
        pygame.draw.rect(surf, UI.GOLD, (gx0, bar.top, max(6, gx1 - gx0), bar.h), border_radius=bar.h // 2)
        cur_f = max(0.0, min(1.0, float(getattr(it, "sim_tie_t", 0.0)) / span))
        cx = bar.left + int(bar.w * cur_f)
        pygame.draw.rect(surf, (70, 92, 150), bar, 1, border_radius=bar.h // 2)
        pygame.draw.line(surf, UI.WHITE, (cx, bar.top - int(5 * u)), (cx, bar.bottom + int(5 * u)), max(3, int(3 * u)))
        pygame.draw.circle(surf, UI.WHITE, (cx, bar.centery), int(bar.h * 0.56))
    else:
        mid = bar.centerx
        pos = int(mid + max(-1.0, min(1.0, m)) * bar.w / 2)
        if pos > mid:
            pygame.draw.rect(surf, lc, (mid, bar.top, pos - mid, bar.h), border_radius=bar.h // 2)
        elif pos < mid:
            pygame.draw.rect(surf, rc, (pos, bar.top, mid - pos, bar.h), border_radius=bar.h // 2)
        pygame.draw.rect(surf, (70, 92, 150), bar, 1, border_radius=bar.h // 2)
        pygame.draw.line(surf, UI.WHITE, (mid, bar.top - int(4 * u)), (mid, bar.bottom + int(3 * u)), max(2, int(2 * u)))
        pygame.draw.circle(surf, UI.GOLD, (pos, bar.centery), int(bar.h * 0.62))
        pygame.draw.circle(surf, (20, 16, 8), (pos, bar.centery), int(bar.h * 0.62), max(1, int(2 * u)))
    human = [w for w in (it.p1, it.p2) if w.control in HUMANS]
    if human:
        w = human[0]
        other = it.p2 if w is it.p1 else it.p1
        if hold is not None:
            import chain_wrestling as CW
            spec = CW.HOLDS.get(hold["name"], {})
            if w is hold["holder"]:
                hints = [("B", spec["exits"]["B"]), ("X", spec["exits"]["X"]), ("Y", spec["next"]), ("A", "KEEP CONTROL")]
            else:
                hints = [("GUARD", "REVERSE: " + spec["counter"]), ("A/B/X", "FIGHT OUT")]
        else:
            hints = [("TOWARD+A/B/X" if str(b).startswith("->") else str(b), mv) for b, mv in PR.lockup_hint(other, w)]
        _key_row(surf, hints, r.top - int(24 * u))


def _submission(surf, it, t):
    u = UI.scale(surf)
    r = _bottom_panel(surf, 0.38, 66)
    att, vic = it.actor, it.victim
    UI.text(surf, r.centerx, r.top + int(8 * u), f"{str(att.name).upper()}  •  {str(getattr(it, 'move_name', 'SUBMISSION'))}",
            int(22 * u), UI.GOLD, "ExtraBold", anchor="midtop")
    if int(t * 4) % 2 == 0:
        UI.text(surf, r.centerx, r.bottom - int(8 * u), f"{str(vic.name).upper()}: MASH TO ESCAPE!", int(15 * u),
                UI.WHITE, "SemiBold", anchor="midbottom")


def _escape_needle(surf, it, t) -> None:
    """The 2D game's kick-out bar (CLASSIC feel): a needle sweeps the bar; press with it in the green
    zone to kick out or break the hold (gold = a perfect escape). Drawn for a human victim only."""
    import pygame
    vic = getattr(it, "victim", None)
    if vic is None or getattr(vic, "control", "CPU") not in HUMANS:
        return
    u = UI.scale(surf)
    W, H = surf.get_size()
    bw, bh = int(300 * u), int(20 * u)
    bx, by = (W - bw) // 2, H - int(150 * u)
    locked = float(getattr(it, "pin_lockout", 0.0)) > 0.0
    pygame.draw.rect(surf, (200, 40, 40) if locked else (0, 0, 0), (bx - 3, by - 3, bw + 6, bh + 6), border_radius=4)
    pygame.draw.rect(surf, (28, 28, 34), (bx, by, bw, bh))
    lo, hi = float(it.pin_zone_lo), float(it.pin_zone_hi)
    pygame.draw.rect(surf, (72, 208, 112), (bx + int(bw * lo), by + 1, max(6, int(bw * (hi - lo))), bh - 2))
    glo, ghi = float(getattr(it, "pin_gold_lo", lo)), float(getattr(it, "pin_gold_hi", lo))
    if ghi > glo:
        pygame.draw.rect(surf, (255, 214, 72), (bx + int(bw * glo), by + 1, max(4, int(bw * (ghi - glo))), bh - 2))
    nx = bx + int(bw * max(0.0, min(1.0, float(it.pin_cursor))))
    pygame.draw.rect(surf, (0, 0, 0), (nx - 4, by - 6, 8, bh + 12))
    pygame.draw.rect(surf, (200, 40, 40) if locked else (255, 255, 255), (nx - 2, by - 5, 4, bh + 10))
    label = "BREAK THE HOLD!" if it.kind == "submission" else "KICK OUT!"
    UI.tag(surf, W // 2, by - int(18 * u), f"{label}  PRESS IN THE GREEN", UI.GOLD, int(15 * u), anchor="center")


def _cage(surf, sim, w, t):
    u = UI.scale(surf)
    r = _bottom_panel(surf, 0.40, 70)
    top = str(w.state) == "cage_top"
    out = float(getattr(w, "cage_out_t", 0.0)) > 0.0
    can_win = bool(getattr(getattr(sim, "rules", None), "win_cage_escape", True))
    UI.text(surf, r.centerx, r.top + int(8 * u),
            f"{str(w.name).upper()} {'IS OVER THE TOP!!' if out else 'IS ON TOP OF THE CAGE!' if top else 'IS CLIMBING THE CAGE!'}",
            int(20 * u), UI.GOLD, "ExtraBold", anchor="midtop")
    bar = pygame.Rect(r.left + int(24 * u), r.top + int(42 * u), r.w - int(48 * u), int(14 * u))
    if top:
        UI.pill_bar(surf, bar, float(getattr(w, "cage_escape_prog", 0.0)), UI.GREEN, glow=True)
    else:
        UI.pill_bar(surf, bar, max(0.0, min(1.0, float(w.z) / 138.0)), UI.BLUE)
    hints = []
    if out:
        pass
    elif w.control in HUMANS:
        hints = ([("Y", "escape and win (mash)")] if can_win else []) + [("A", "dive")] if top else [("Y", "climb (mash)"), ("B", "drop down")]
    else:
        humans = [o for o in sim.wrestlers if o.control in HUMANS and o is not w]
        if humans:
            hints = [("X", "pull him down (get close)")]
    if hints:
        _key_row(surf, hints, r.top - int(24 * u))


def _partner_bar(surf, partner, left: bool) -> None:
    """Compact secondary nameplate below the main card showing the Tag Team apron partner."""
    u = UI.scale(surf)
    W = surf.get_width()
    pw, ph = int(316 * u), int(34 * u)
    x = int(18 * u) if left else W - int(18 * u) - pw
    y = int(174 * u)
    r = UI.panel(surf, (x, y, pw, ph), alpha=196, radius=int(7 * u))
    dmg = float(getattr(partner, "damage", 0.0))
    _pname, pcol = _phase(dmg)
    tag_lbl = "RUN-IN" if getattr(partner, "role", "apron") == "active" else "APRON"
    tag_col = UI.GOLD if tag_lbl == "RUN-IN" else (52, 72, 128)
    pad = int(10 * u)
    if left:
        tr = UI.tag(surf, r.left + pad, r.centery, tag_lbl, tag_col, int(10 * u), anchor="midleft")
        UI.text(surf, tr.right + int(8 * u), r.centery, str(partner.name).upper(), int(13 * u),
                UI.INK, "ExtraBold", anchor="midleft", shadow=False)
        bar = pygame.Rect(r.right - int(84 * u), r.centery - int(4 * u), int(74 * u), int(8 * u))
        UI.pill_bar(surf, bar, dmg / 100.0, pcol, right_to_left=False)
    else:
        tr = UI.tag(surf, r.right - pad, r.centery, tag_lbl, tag_col, int(10 * u), anchor="midright")
        UI.text(surf, tr.left - int(8 * u), r.centery, str(partner.name).upper(), int(13 * u),
                UI.INK, "ExtraBold", anchor="midright", shadow=False)
        bar = pygame.Rect(r.left + int(10 * u), r.centery - int(4 * u), int(74 * u), int(8 * u))
        UI.pill_bar(surf, bar, dmg / 100.0, pcol, right_to_left=True)


def _multiman_strip(surf, extras: list, t: float) -> None:
    """WRC16.4: Compact 4-6 wrestler HUD strip for Elimination Chamber & multi-man matches."""
    if not extras:
        return
    u = UI.scale(surf)
    W = surf.get_width()
    n = min(6, len(extras))
    gap = int(8 * u)
    cw = min(int(210 * u), (W - int(36 * u) - gap * (n - 1)) // max(1, n))
    ch = int(34 * u)
    total = n * cw + (n - 1) * gap
    x0 = (W - total) // 2
    y0 = int(174 * u)
    for i, w in enumerate(extras[:n]):
        r = UI.panel(surf, (x0 + i * (cw + gap), y0, cw, ch), alpha=196, radius=int(6 * u))
        role = str(getattr(w, "role", "active"))
        elim = (role == "eliminated") or bool(getattr(w, "eliminated", False))
        waiting = role not in ("active", "eliminated") and not elim
        dmg = float(getattr(w, "damage", 0.0))
        _pname, pcol = _phase(dmg)
        if elim:
            badge, bcol = "OUT", (110, 114, 126)
        elif waiting:
            badge, bcol = "POD", (86, 120, 188)
        else:
            badge, bcol = _side(w), SIDE_COL.get(_side(w), UI.RED)
        tr = UI.tag(surf, r.left + int(6 * u), r.centery, badge, bcol, int(9 * u), anchor="midleft")
        bar_w = int(52 * u)
        nm_max = max(24, cw - (tr.right - r.left) - bar_w - int(18 * u))
        nm = UI.fit(str(getattr(w, "name", "")).upper(), int(11 * u), "ExtraBold", nm_max)
        UI.text(surf, tr.right + int(6 * u), r.centery, nm, int(11 * u),
                UI.MUTED if elim else UI.INK, "ExtraBold", anchor="midleft", shadow=False)
        bar = pygame.Rect(r.right - bar_w - int(7 * u), r.centery - int(4 * u), bar_w, int(8 * u))
        hp_frac = 0.0 if elim else max(0.0, min(1.0, (100.0 - dmg) / 100.0))
        UI.pill_bar(surf, bar, hp_frac, (72, 76, 86) if elim else pcol, right_to_left=False)


def draw(surface, sim, t: float, ladder_banner=None) -> None:
    """The whole HUD."""
    if str(getattr(sim, "match_mode", "")) == "ROYAL RUMBLE":
        _draw_rumble_hud(surface, sim, t, ladder_banner=ladder_banner)
        _draw_wrestlefest_overlays(surface, sim, t)
        return
    is_tag = str(getattr(sim, "match_mode", "")) == "TAG TEAM" and len(sim.wrestlers) >= 4
    extras = []
    if is_tag:
        t0 = [w for w in sim.wrestlers if getattr(w, "team_id", 0) == 0]
        t1 = [w for w in sim.wrestlers if getattr(w, "team_id", 1) == 1]
        l0 = next((w for w in t0 if getattr(w, "is_legal", False)), t0[0] if t0 else None)
        l1 = next((w for w in t1 if getattr(w, "is_legal", False)), t1[0] if t1 else None)
        if l0 is None or l1 is None:
            return
        ws = [l0, l1]
        p0 = next((w for w in t0 if w is not l0), None)
        p1 = next((w for w in t1 if w is not l1), None)
    else:
        act = [w for w in sim.wrestlers if getattr(w, "role", "active") == "active"]
        ws = act[:2]
        if len(ws) < 2:
            return
        p0 = p1 = None
        if len(sim.wrestlers) > 2:
            shown = {id(ws[0]), id(ws[1])}
            extras = [w for w in sim.wrestlers if id(w) not in shown]
    _nameplate(surface, ws[0], True, t)
    _nameplate(surface, ws[1], False, t)
    if p0 is not None:
        _partner_bar(surface, p0, True)
    if p1 is not None:
        _partner_bar(surface, p1, False)
    if extras:
        _multiman_strip(surface, extras, t)
    _match_chip(surface, sim, ladder_banner=ladder_banner)
    if getattr(sim.match, "is_victory", False):
        return
    _draw_action_hud(surface, sim, ws, t)
    _draw_live_banner(surface, sim, t)
    _draw_wrestlefest_overlays(surface, sim, t)
    for it in getattr(sim.match, "interactions", ()):
        if it.done:
            continue
        if it.kind == "grapple" and getattr(it, "phase", "") == "tie" and hasattr(it, "proto_mash"):
            _lockup(surface, sim, it, t)
            return
        if it.kind == "grapple" and getattr(it, "phase", "") == "throw":
            import prototype as PR
            loser = getattr(it, "loser", None)
            el = float(getattr(it, "timer", 0.0))
            if (
                loser is not None
                and getattr(loser, "control", "CPU") in HUMANS
                and not getattr(it, "proto_is_reversal", False)
                and not getattr(it, "proto_rev_tried", False)
                and 0.02 <= el <= float(getattr(PR, "LIFT_REVERSAL_WINDOW_S", 0.24))
            ):
                u = UI.scale(surface)
                W, H = surface.get_size()
                UI.tag(surface, W // 2, H - int(94 * u), "[LT / SHIFT] REVERSE!", UI.GOLD, int(18 * u), anchor="center")
                return
        if it.kind in ("pin", "submission") and getattr(it, "actor", None) is not None:
            import sim_grapple as _SG
            if it.kind == "submission":
                _submission(surface, it, t)
            if _SG.NEEDLE_ESCAPE:
                _escape_needle(surface, it, t)
            if it.kind == "submission" or _SG.NEEDLE_ESCAPE:
                return
    for w in ws:
        if str(w.state) in ("cage_climb", "cage_top"):
            _cage(surface, sim, w, t)
            return
    p1_w = next((w for w in ws if getattr(w, "control", "") == "P1"), None)
    if p1_w is not None:
        u = UI.scale(surface)
        row_y = surface.get_height() - int(26 * u)
        pst = str(getattr(p1_w, "state", ""))
        if pst in ("rope_run", "rope_rebound"):
            _key_row(surface, [("A", "Clothesline"), ("B", "Boot / Dropkick"), ("X", "Spear / Tackle!"), ("Y", "Stop")], row_y)
            return
        if pst == "top_rope":
            _key_row(surface, [("A", "Flying Splash"), ("B", "Crossbody"), ("Y", "Climb Down")], row_y)
            return
        opp_w = next((w for w in ws if w is not p1_w and getattr(w, "role", "active") == "active"), None)
        if opp_w is not None and opp_w.outside_ring == p1_w.outside_ring:
            d_opp = math.hypot(opp_w.x - p1_w.x, opp_w.y - p1_w.y)
            ost = str(getattr(opp_w, "state", ""))
            # Contextual Irish-whip rebound dropkick prompt
            if (
                ost == "rope_rebound"
                and getattr(opp_w, "whip_owner", None) is p1_w
                and pst in ("idle", "walk", "run")
                and d_opp <= 265.0
            ):
                UI.tag(surface, surface.get_width() // 2, row_y - int(28 * u),
                       "[B] REBOUND DROPKICK!!", UI.GOLD, int(16 * u), anchor="center")
                return
            if ost == "dizzy" and d_opp <= 175.0:
                x_lbl = f"FINISHER!" if float(getattr(p1_w, "momentum", 0.0)) >= 100.0 else "Throw"
                _key_row(surface, [("A", "Power Strike"), ("B", "Big Kick"), ("X", x_lbl), ("Y", "Charge!")], row_y)
                return
            if ost in ("down", "floor_flat") and p1_w.near_downed(opp_w):
                import prototype as _proto
                if getattr(_proto, "GROUND_2D", False):
                    _key_row(surface, [("A", "Pull Up"), ("B", "Stomp / Knee"), ("Y", "Elbow / Fist / Leg"), ("X", "Pin / Hold")], row_y)
                else:
                    _key_row(surface, [("A", "Stomp"), ("B", "Elbow Drop"), ("Y", "Leg Drop"), ("X", "Pin")], row_y)
                return
        # Contextual rope-side Exit Ring / apron-side Enter Ring prompt (LB / E)
        ring_obj = getattr(sim, "ring", None)
        mm_s = str(getattr(sim, "match_mode", ""))
        can_exit_mode = (
            ring_obj is not None
            and not getattr(ring_obj, "steel_cage", False)
            and mm_s not in ("ROYAL RUMBLE", "TAG TEAM", "STEEL CAGE", "HELL IN A CELL")
        )
        if can_exit_mode and pst in ("idle", "walk", "run", "block"):
            if not p1_w.outside_ring and hasattr(ring_obj, "nearest_rope_side_inside") and ring_obj.nearest_rope_side_inside(p1_w.x, p1_w.y) is not None:
                _key_row(surface, [("LB / E", "Exit Ring"), ("Y", "Run Ropes / Corner"), ("LT", "Guard")], row_y)
                return
            if p1_w.outside_ring:
                if hasattr(ring_obj, "nearest_apron_side_outside") and ring_obj.nearest_apron_side_outside(p1_w.x, p1_w.y) is not None:
                    _key_row(surface, [("LB / E", "Enter Ring"), ("Y", "Sprint"), ("A/B/X", "Ringside Brawl")], row_y)
                    return
                _key_row(surface, [("A/B/X", "Ringside Brawl"), ("Y", "Sprint"), ("LB / E", "Near Ring to Enter")], row_y)
                return
    if str(getattr(sim, "match_mode", "")) == "LADDER":
        _draw_ladder_hud(surface, sim, ws, t)
        return
    m3d = getattr(sim, "mode3d", None)
    if m3d is not None:
        if m3d.lms is not None:
            _draw_lms_hud(surface, ws, m3d.lms, t)
        elif m3d.tables is not None:
            _draw_tables_hud(surface, ws, m3d.tables)
        elif m3d.fca is not None:
            u = UI.scale(surface)
            _key_row(surface, [("LB / E", "Exit / Enter Ring"), ("X", "Pin Anywhere")], surface.get_height() - int(26 * u))
    if is_tag:
        from main import near_own_tag_corner
        u = UI.scale(surface)
        W, H = surface.get_size()
        l0 = ws[0]
        if (
            getattr(l0, "control", "") == "P1"
            and p0 is not None
            and getattr(p0, "role", "") == "apron"
            and float(getattr(l0, "tag_cooldown", 0.0)) <= 0.0
            and near_own_tag_corner(l0)
        ):
            hot = float(getattr(l0, "damage", 0.0)) >= 70.0
            col = UI.GOLD if hot else UI.BLUE
            lbl = "[LB / E] HOT TAG!!" if hot else f"[LB / E] TAG {str(p0.name).upper()}!"
            if int(t * 6) % 2 == 0 or not hot:
                UI.tag(surface, W // 2, H - int(58 * u), lbl, col, int(17 * u), anchor="center")
        else:
            _key_row(surface, [("LB / E", "Tag Partner (Own Corner)")], H - int(26 * u))


def _draw_lms_hud(surf, ws, lms, t: float) -> None:
    u = UI.scale(surf)
    W, H = surf.get_size()
    if lms.paused_by_ref:
        UI.tag(surf, W // 2, int(74 * u), "REF DOWN — 10-COUNT PAUSED", UI.AMBER, int(14 * u), anchor="center")
        return
    down_counts = [(w, lms.count_for(w), lms.progress_for(w)) for w in ws if lms.progress_for(w) > 0.05]
    if not down_counts:
        return
    r = _bottom_panel(surf, 0.44, 74)
    if len(down_counts) == 1:
        w, cnt, prog = down_counts[0]
        col = UI.DANGER if cnt >= 8 else (UI.AMBER if cnt >= 5 else UI.GOLD)
        UI.text(surf, r.left + int(22 * u), r.centery, f"{str(w.name).upper()} DOWN", int(18 * u), UI.WHITE, "ExtraBold", anchor="midleft")
        UI.text(surf, r.right - int(22 * u), r.centery, f"COUNT  {cnt} / 10", int(24 * u), col, "ExtraBold", anchor="midright")
        if w.control in HUMANS and int(t * 5) % 2 == 0:
            UI.tag(surf, r.centerx, r.top - int(18 * u), "MASH A/B/X TO RISE!", UI.GOLD, int(15 * u), anchor="center")
    else:
        for idx, (w, cnt, _prog) in enumerate(down_counts[:2]):
            col = UI.DANGER if cnt >= 8 else UI.GOLD
            x = r.left + int(22 * u) if idx == 0 else r.right - int(22 * u)
            anc = "midleft" if idx == 0 else "midright"
            UI.text(surf, x, r.centery, f"{str(w.name).upper()}: {cnt}/10", int(19 * u), col, "ExtraBold", anchor=anc)
        UI.tag(surf, r.centerx, r.top - int(18 * u), "DOUBLE 10-COUNT!", UI.RED, int(15 * u), anchor="center")


def _draw_live_banner(surface: pygame.Surface, sim, t: float) -> None:
    """Render live simulation broadcast banners (finisher impact, rope break, near-fall, hot tag, DQ warning)."""
    m = getattr(sim, "match", None)
    if m is None or getattr(m, "is_victory", False):
        return
    b_timer = float(getattr(m, "banner_timer", 0.0))
    b_txt = str(getattr(m, "banner_text", "") or "").strip()
    if b_timer <= 0.0 or not b_txt:
        return
    u = UI.scale(surface)
    W = surface.get_width()
    fs = max(13, int(17 * u))
    pw = min(int(W * 0.62), max(int(260 * u), UI.text_w(b_txt.upper(), fs, "ExtraBold") + int(44 * u)))
    ph = max(28, int(34 * u))
    alpha = max(0, min(255, int(255 * min(1.0, b_timer / 0.25))))
    box = pygame.Surface((pw, ph), pygame.SRCALPHA)
    pygame.draw.rect(box, (14, 16, 26, 232), (0, 0, pw, ph), border_radius=int(7 * u))
    pygame.draw.rect(box, (*UI.GOLD, 255), (0, 0, pw, max(2, int(3 * u))), border_top_left_radius=int(7 * u), border_top_right_radius=int(7 * u))
    pygame.draw.rect(box, (*UI.GOLD, 210), (0, 0, pw, ph), 1, border_radius=int(7 * u))
    UI.text(box, pw // 2, ph // 2 + int(1 * u), b_txt.upper(), fs, UI.GOLD, "ExtraBold", anchor="center", shadow=False)
    box.set_alpha(alpha)
    surface.blit(box, (W // 2 - pw // 2, int(112 * u)))


def _draw_ladder_hud(surface: pygame.Surface, sim, ws, t: float) -> None:
    """Render suspended Championship Belt unhook progress & ladder control hints in 3D Ladder Match."""
    u = UI.scale(surface)
    W, H = surface.get_size()
    belt = getattr(sim, "belt", None)
    ladder = getattr(sim, "ladder", None)
    prog = float(getattr(belt, "unhook_prog", 0.0)) if belt is not None else 0.0
    if prog > 0.01 or (ladder is not None and getattr(ladder, "has_climbers", lambda: False)()):
        bw, bh = int(320 * u), int(26 * u)
        bx, by = W // 2 - bw // 2, int(152 * u)
        UI.panel(surface, (bx - int(12 * u), by - int(24 * u), bw + int(24 * u), bh + int(34 * u)),
                 alpha=226, radius=int(8 * u), edge=UI.GOLD, top_rule=UI.GOLD)
        UI.text(surface, W // 2, by - int(12 * u), f"UNHOOK CHAMPIONSHIP BELT   {int(prog * 100)}%",
                int(12 * u), UI.GOLD, "ExtraBold", anchor="center", shadow=False)
        UI.pill_bar(surface, pygame.Rect(bx, by, bw, bh), prog, UI.GOLD, segments=5, glow=(prog >= 0.70))
    p1 = next((w for w in ws if getattr(w, "control", "") == "P1"), ws[0] if ws else None)
    lst = str(getattr(ladder, "state", "floor_flat")) if ladder is not None else "floor_flat"
    if p1 is not None and str(getattr(p1, "state", "")) in ("ladder_climb", "ladder_top"):
        _key_row(surface, [("A / X", "Reach & Unhook Belt"), ("B", "Knock Off Foe"), ("Y", "Climb Down")], H - int(26 * u))
    elif ladder is not None and getattr(ladder, "carrier", None) is p1:
        _key_row(surface, [("A", "Ladder Bash"), ("Y / E", "Set Ladder Under Belt")], H - int(26 * u))
    elif lst == "standing":
        _key_row(surface, [("Y", "Climb Ladder"), ("X", "Tip Ladder Over"), ("A / B", "Strike")], H - int(26 * u))
    else:
        _key_row(surface, [("X / E", "Pick Up Ladder"), ("Y", "Run Ropes"), ("A / B", "Strike")], H - int(26 * u))


def _draw_tables_hud(surf, ws, tbl_ctrl) -> None:
    u = UI.scale(surf)
    p1 = next((w for w in ws if getattr(w, "control", "") == "P1"), ws[0])
    if tbl_ctrl.carried_by(p1) is not None:
        _key_row(surf, [("LB / E", "Set Table Down"), ("X", "Put Opponent Through Table")], surf.get_height() - int(26 * u))
    else:
        _key_row(surf, [("LB / E", "Pick Up Table / Exit Ring"), ("X", "Throw Foe Through Table")], surf.get_height() - int(26 * u))


def _draw_rumble_hud(surface, sim, t: float, ladder_banner=None) -> None:
    """Broadcast-studio 3D HUD for 20-Man Royal Rumble (max 5 in ring, 30s intervals)."""
    u = UI.scale(surface)
    W, H = surface.get_size()
    rm = getattr(sim, "rumble", None)
    if rm is None:
        return
    active = rm.active_fighters(sim.wrestlers)
    rem_total = rm.remaining_total(sim.wrestlers)
    max_ring = int(getattr(rm, "max_active", 5))
    size_total = int(getattr(rm, "size", 20))

    # Top-center Royal Rumble scoreboard & countdown clock
    cw, ch = int(336 * u), int(70 * u)
    cr = UI.panel(surface, (W // 2 - cw // 2, int(10 * u), cw, ch), alpha=224, radius=int(10 * u),
                  edge=UI.GOLD, top_rule=UI.GOLD)
    hdr_txt = str(ladder_banner[0]).upper() if ladder_banner else f"{size_total}-MAN ROYAL RUMBLE"
    UI.text(surface, cr.centerx, cr.top + int(7 * u), hdr_txt, int(12 * u), UI.GOLD, "ExtraBold",
            anchor="midtop", shadow=False)
    # Left: IN RING X/5  |  Right: LEFT Y/20
    UI.text(surface, cr.left + int(14 * u), cr.bottom - int(10 * u),
            f"RING {len(active)}/{max_ring}", int(14 * u),
            UI.RED if len(active) >= max_ring else UI.INK, "ExtraBold", anchor="bottomleft", shadow=False)
    UI.text(surface, cr.right - int(14 * u), cr.bottom - int(10 * u),
            f"LEFT {rem_total}/{size_total}", int(14 * u), UI.INK, "ExtraBold", anchor="bottomright", shadow=False)
    # Center: big countdown or RING FULL / FINAL STRETCH
    if not rm.queue:
        UI.text(surface, cr.centerx, cr.bottom - int(8 * u), "FINAL STRETCH", int(18 * u),
                UI.GOLD, "ExtraBold", anchor="midbottom")
    elif rm.ring_full_paused:
        col_f = UI.RED if int(t * 4) % 2 == 0 else UI.AMBER
        UI.text(surface, cr.centerx, cr.bottom - int(8 * u), "RING FULL", int(18 * u),
                col_f, "ExtraBold", anchor="midbottom")
    else:
        sec = max(0, int(math.ceil(float(rm.countdown))))
        urgent = sec <= 5
        col_c = UI.DANGER if (urgent and int(t * 6) % 2 == 0) else (UI.GOLD if sec <= 10 else UI.WHITE)
        UI.text(surface, cr.centerx, cr.bottom - int(6 * u), f"NEXT  0:{sec:02d}", int(22 * u),
                col_c, "ExtraBold", anchor="midbottom")

    # Compact active-in-ring wrestler cards (up to 5: 2 left, 3 right or balanced around center chip)
    left_ws = active[:2]
    right_ws = active[2:5]
    mw, mh = int(206 * u), int(46 * u)
    gap_y = int(6 * u)
    for col_idx, group in enumerate((left_ws, right_ws)):
        for row_i, w in enumerate(group):
            x = int(14 * u) if col_idx == 0 else W - int(14 * u) - mw
            y = int(12 * u) + row_i * (mh + gap_y)
            side = _side(w)
            human = side != "CPU"
            in_elim = rm.is_in_elim(w)
            edge_c = UI.DANGER if in_elim else (UI.GOLD if human else UI.CARD_EDGE)
            rr = UI.panel(surface, (x, y, mw, mh), alpha=208, radius=int(8 * u),
                          edge=edge_c, top_rule=SIDE_COL[side])
            eno = int(getattr(w, "rumble_entry_no", 0))
            lbl = f"#{eno} {str(w.name).upper()}" if eno else str(w.name).upper()
            UI.text(surface, rr.left + int(10 * u), rr.top + int(6 * u), lbl[:19], int(13 * u),
                    UI.GOLD if human else UI.WHITE, "ExtraBold", anchor="topleft", shadow=False)
            if in_elim:
                UI.tag(surface, rr.right - int(6 * u), rr.top + int(13 * u), "ROPE!", UI.DANGER, int(10 * u), anchor="midright")
            elif human:
                UI.tag(surface, rr.right - int(6 * u), rr.top + int(13 * u), side, SIDE_COL[side], int(10 * u), anchor="midright")
            dmg = float(getattr(w, "damage", 0.0))
            _pn, pcol = _phase(dmg)
            bar = pygame.Rect(rr.left + int(10 * u), rr.bottom - int(13 * u), mw - int(20 * u), int(7 * u))
            UI.pill_bar(surface, bar, dmg / 100.0, pcol)

    # Incoming entrant & elimination banners
    by_top = int(90 * u)
    if float(getattr(rm, "banner_entrant_timer", 0.0)) > 0.0 and rm.banner_entrant:
        UI.tag(surface, W // 2, by_top, str(rm.banner_entrant).upper(), UI.GOLD, int(16 * u), anchor="midtop")
        by_top += int(30 * u)
    if float(getattr(rm, "elim_banner_timer", 0.0)) > 0.0 and rm.elim_banner:
        UI.tag(surface, W // 2, by_top, str(rm.elim_banner).upper(), UI.RED, int(15 * u), anchor="midtop")

    if getattr(sim.match, "is_victory", False):
        return

    # Active Over-the-Top-Rope Elimination struggle bar
    if rm.active_elims:
        el = next((e for e in rm.active_elims if _side(e.attacker) != "CPU" or _side(e.victim) != "CPU"), rm.active_elims[0])
        r = _bottom_panel(surface, 0.48, 86)
        UI.text(surface, r.centerx, r.top + int(10 * u),
                f"OVER THE TOP ROPE!   {str(el.attacker.name).upper()} vs {str(el.victim.name).upper()}",
                int(15 * u), UI.GOLD, "ExtraBold", anchor="midtop")
        bar = pygame.Rect(r.left + int(24 * u), r.top + int(38 * u), r.w - int(48 * u), int(14 * u))
        UI.pill_bar(surface, bar, float(el.meter), UI.DANGER)
        UI.text(surface, r.centerx, r.bottom - int(10 * u),
                "MASH A / X TO ELIMINATE OR ESCAPE!", int(13 * u), UI.WHITE, "Bold", anchor="midbottom", shadow=False)
    elif getattr(rm, "p1_eliminated_menu", False):
        pw, ph = int(460 * u), int(194 * u)
        mr = UI.panel(surface, (W // 2 - pw // 2, H // 2 - ph // 2, pw, ph), alpha=238,
                      radius=int(12 * u), edge=UI.GOLD, top_rule=UI.RED)
        UI.text(surface, mr.centerx, mr.top + int(14 * u), "ALL PLAYERS ELIMINATED!" if len(getattr(rm, "humans", ())) > 1 else "YOU WERE ELIMINATED!", int(24 * u),
                UI.RED, "ExtraBold", anchor="midtop")
        opts = ("1 / ENTER  •  TAKE OVER NEXT WRESTLER", "2  •  SPECTATE TO THE FINISH", "3  •  RESTART ROYAL RUMBLE")
        for idx_o, txt in enumerate(opts):
            sel = (idx_o == int(getattr(rm, "menu_cursor", 0)))
            UI.text(surface, mr.centerx, mr.top + int((64 + idx_o * 38) * u), txt, int(16 * u),
                    UI.GOLD if sel else UI.INK, "ExtraBold" if sel else "SemiBold", anchor="midtop", shadow=False)
    else:
        hints = [("X (NEAR ROPES)", "Throw Over Top"), ("TAB", "Switch Target")]
        if not rm.player_entered and not rm.spectating:
            hints.append(("RB / F", "Skip to My Entry"))
        _key_row(surface, hints, H - int(26 * u))


def _draw_wrestlefest_overlays(surface, sim, t: float) -> None:
    """Draw authentic WrestleFest TIME/CREDIT readouts & GET UP! mash prompt in Pure 2D mode."""
    if os.environ.get("FPSPW_PURE_2D") != "1":
        return
    u = UI.scale(surface)
    W, H = surface.get_size()

    # Bottom-left TIME MM:SS & bottom-right CREDIT: 1
    elapsed = int(max(0.0, float(getattr(getattr(sim, "match", None), "elapsed", 0.0))))
    mm, ss = divmod(elapsed, 60)
    UI.text(surface, int(18 * u), H - int(26 * u), "TIME", int(20 * u), (80, 255, 80), "ExtraBold", anchor="midleft")
    UI.text(surface, int(76 * u), H - int(26 * u), f"{mm:02d}:{ss:02d}", int(20 * u), (255, 224, 48), "ExtraBold", anchor="midleft")
    UI.text(surface, W - int(18 * u), H - int(26 * u), "CREDIT: 1", int(16 * u), (242, 242, 248), "ExtraBold", anchor="midright")

    if getattr(getattr(sim, "match", None), "is_victory", False):
        return

    # GET UP! starburst + animated mash button when a human wrestler is downed with wear
    downed_human = next(
        (
            w for w in getattr(sim, "wrestlers", ())
            if getattr(w, "control", "CPU") in HUMANS
            and str(getattr(w, "state", "")) in ("down", "fall")
            and float(getattr(w, "damage", 0.0)) >= 40.0
        ),
        None,
    )
    if downed_human is None:
        return
    cx, cy = int(104 * u), H - int(124 * u)
    r_out, r_in = int(42 * u), int(22 * u)
    pts = []
    for i in range(12):
        ang = i * math.pi / 6.0
        rk = r_out if i % 2 == 0 else r_in
        pts.append((cx + int(math.cos(ang) * rk), cy + int(math.sin(ang) * rk)))
    pygame.draw.polygon(surface, (44, 236, 236), pts)
    pygame.draw.polygon(surface, (14, 18, 28), pts, 2)
    UI.text(surface, cx, cy - int(56 * u), "GET UP!", int(20 * u), (68, 244, 244), "ExtraBold", anchor="center")
    btn_r = int(16 * u)
    pygame.draw.circle(surface, (232, 234, 242), (cx, cy + int(16 * u)), btn_r)
    pygame.draw.circle(surface, (20, 22, 30), (cx, cy + int(16 * u)), btn_r, 3)
    dy = int((6 if int(t * 10.0) % 2 == 0 else -4) * u)
    hw, hh = int(28 * u), int(24 * u)
    pygame.draw.rect(surface, (226, 168, 44), (cx - hw // 2, cy - int(26 * u) + dy, hw, hh), border_radius=4)
    pygame.draw.rect(surface, (20, 22, 30), (cx - hw // 2, cy - int(26 * u) + dy, hw, hh), 2, border_radius=4)
    fw, fh = int(10 * u), int(20 * u)
    pygame.draw.rect(surface, (226, 168, 44), (cx - fw // 2, cy - int(4 * u) + dy, fw, fh), border_radius=3)
    pygame.draw.rect(surface, (20, 22, 30), (cx - fw // 2, cy - int(4 * u) + dy, fw, fh), 2, border_radius=3)


def draw_entrance(surface, entrance, t: float, ladder_banner=None) -> None:
    """Broadcast-style 3D Ring Entrance overlay: lower-third wrestler chyron, top match chip,
    crisp TV cut transition dip, and compact bottom-right skip controls."""
    if entrance is None or getattr(entrance, "done", False):
        return
    u = UI.scale(surface)
    W, H = surface.get_size()

    # Crisp 0.20s broadcast TV camera-cut dip between ramp approach and in-ring pose
    cut_a = float(getattr(entrance, "cut_alpha", 0.0))
    if cut_a > 0.01:
        dip = pygame.Surface((W, H), pygame.SRCALPHA)
        dip.fill((6, 10, 22, int(220 * max(0.0, min(1.0, cut_a)))))
        surface.blit(dip, (0, 0))

    # Optional top-center event/match chip
    sim = getattr(entrance, "sim", None)
    if ladder_banner:
        top_txt, sub_txt, is_title = ladder_banner
        cw, ch = int(310 * u), int(54 * u)
        r = UI.panel(
            surface, (W // 2 - cw // 2, int(14 * u), cw, ch), alpha=216, radius=int(9 * u),
            edge=UI.GOLD if is_title else UI.CARD_EDGE,
            top_rule=UI.GOLD if is_title else UI.RED,
        )
        UI.text(surface, r.centerx, r.top + int(7 * u), str(top_txt).upper(), int(13 * u),
                UI.GOLD if is_title else UI.INK, "ExtraBold", anchor="midtop", shadow=False)
        UI.text(surface, r.centerx, r.bottom - int(8 * u),
                (str(sub_txt).upper() if sub_txt else "RING ENTRANCES"),
                int(14 * u), UI.WHITE, "Bold", anchor="midbottom", shadow=False)
    elif sim is not None:
        mode = MATCH_NAMES.get(str(getattr(sim, "match_mode", "SINGLES")), str(getattr(sim, "match_mode", "SINGLES")))
        cw, ch = int(240 * u), int(40 * u)
        r = UI.panel(surface, (W // 2 - cw // 2, int(14 * u), cw, ch), alpha=198, radius=int(8 * u), top_rule=UI.GOLD)
        UI.text(surface, r.centerx, r.centery + int(1 * u), mode, int(14 * u), UI.WHITE, "ExtraBold", anchor="center", shadow=False)

    # Optional Rivalry Heat broadcast strip below the top event chip
    riv_b = getattr(entrance, "rivalry_banner", None)
    if riv_b:
        rlbl, rheat = str(riv_b[0]).upper(), int(riv_b[1])
        rcol = (196, 36, 46) if rheat >= 70 else ((204, 114, 24) if rheat >= 35 else (44, 118, 198))
        rw, rh = int(280 * u), int(28 * u)
        rr = UI.panel(surface, (W // 2 - rw // 2, int(74 * u), rw, rh), alpha=224, radius=int(7 * u), edge=rcol, top_rule=rcol)
        UI.text(surface, rr.centerx, rr.centery, f"{rlbl}  •  HEAT {rheat}/100", int(12 * u), UI.WHITE, "ExtraBold", anchor="center", shadow=False)

    # Broadcast lower-third chyron (bottom-left, smooth horizontal slide-in)
    slot = getattr(entrance, "active_slot", None)
    alpha = float(getattr(entrance, "chyron_alpha", 0.0))
    if slot is not None and alpha > 0.02:
        k = max(0.0, min(1.0, alpha))
        partner = getattr(slot, "partner", None)
        nick = str(getattr(slot, "nickname", "") or "").upper()
        name_txt = str(slot.name).upper()
        pw = int((590 if partner is not None else 500) * u)
        ph = int((114 if nick else 94) * u)
        slide_off = int((1.0 - k) * 90 * u)
        x0 = int(28 * u) - slide_off
        y0 = H - ph - int(28 * u)
        card_surf = pygame.Surface((pw + 4, ph + 4), pygame.SRCALPHA)
        accent = getattr(slot.profile, "accent_rgb", UI.GOLD)
        is_champ = bool(getattr(slot, "is_champion", False))
        r = UI.panel(
            card_surf, (2, 2, pw, ph), alpha=228, radius=int(10 * u),
            edge=UI.GOLD if is_champ else UI.CARD_EDGE,
            top_rule=UI.GOLD if is_champ else accent,
        )
        # Left vertical accent bar
        stripe = pygame.Rect(r.left, r.top + int(8 * u), int(8 * u), r.h - int(16 * u))
        pygame.draw.rect(card_surf, UI.GOLD if is_champ else accent, stripe, border_radius=int(3 * u))
        tx = r.left + int(22 * u)
        if is_champ:
            ribbon = str(getattr(slot, "title_ribbon", "") or "WWF WORLD HEAVYWEIGHT CHAMPION")
        elif partner is not None:
            ribbon = "TAG TEAM  •  NOW ENTERING THE RING"
        else:
            ribbon = "NOW ENTERING THE RING"
        UI.text(card_surf, tx, r.top + int(10 * u), ribbon, int(12 * u),
                UI.GOLD if is_champ else UI.MUTED, "ExtraBold", anchor="topleft", shadow=False)
        name_fs = int((24 if len(name_txt) > 22 else 32) * u)
        nr = UI.text(card_surf, tx, r.top + int((30 if len(name_txt) > 22 else 26) * u), name_txt, name_fs,
                     UI.WHITE, "ExtraBold", anchor="topleft")
        side_col = SIDE_COL.get(slot.control_tag, UI.RED)
        UI.tag(card_surf, min(r.right - int(48 * u), nr.right + int(12 * u)), nr.centery + int(2 * u),
               slot.control_tag, side_col, int(13 * u), anchor="midleft")
        if nick:
            UI.text(card_surf, tx, r.top + int(65 * u), nick, int(14 * u), accent, "Bold", anchor="topleft", shadow=False)
        if partner is not None:
            w1 = int("".join(ch for ch in str(slot.profile.billed_weight) if ch.isdigit()) or "0")
            w2 = int("".join(ch for ch in str(partner.profile.billed_weight) if ch.isdigit()) or "0")
            meta = f"COMBINED WEIGHT  {w1 + w2} LBS" if (w1 > 0 and w2 > 0) else f"{slot.profile.billed_weight}  &  {partner.profile.billed_weight}"
        else:
            meta = f"FROM {slot.profile.billed_from}   \u2022   {slot.profile.billed_weight}"
        UI.text(card_surf, tx, r.bottom - int(11 * u), meta, int(13 * u), UI.INK, "SemiBold", anchor="bottomleft", shadow=False)
        card_surf.set_alpha(int(255 * k))
        surface.blit(card_surf, (x0 - 2, y0 - 2))

    # Bottom-right subtle skip hint
    hint_w = int(268 * u)
    hint_h = int(34 * u)
    hr = UI.panel(surface, (W - hint_w - int(22 * u), H - hint_h - int(22 * u), hint_w, hint_h),
                  alpha=176, radius=int(8 * u))
    UI.text(surface, hr.centerx, hr.centery, "ENTER  SKIP     \u2022     ESC  SKIP ALL",
            int(12 * u), UI.INK, "SemiBold", anchor="center", shadow=False)


def draw_result(surface, sim, t: float, show_keys: bool = True, ladder_outcome=None) -> bool:
    """The winner card at the end of the match."""
    m = sim.match
    if not getattr(m, "is_victory", False):
        return False
    u = UI.scale(surface)
    W, H = surface.get_size()
    winner = getattr(m, "winner", None)
    name = str(getattr(winner, "name", "") or "").upper()
    has_out = isinstance(ladder_outcome, dict) and bool(ladder_outcome.get("headline"))
    post_angle_txt = str((ladder_outcome or {}).get("post_angle_text", "") or "") if isinstance(ladder_outcome, dict) else ""
    riv_note_txt = str((ladder_outcome or {}).get("rivalry_note", "") or "") if isinstance(ladder_outcome, dict) else ""
    has_payoff = bool(post_angle_txt or riv_note_txt)
    pw = int((650 if has_payoff else (620 if has_out else 560)) * u)
    ph = int((284 if has_payoff else (242 if has_out else 210)) * u)
    top_y = int(H * (0.45 if has_payoff else (0.50 if has_out else 0.56)))
    r = UI.panel(surface, (W // 2 - pw // 2, top_y, pw, ph), alpha=236, radius=int(12 * u),
                 edge=UI.GOLD if has_out and ladder_outcome.get("is_title") else UI.CARD_EDGE, top_rule=UI.GOLD)
    RESULT_CARD[0] = pygame.Rect(r)            # the ring announcer's result call sits above it
    if has_out:
        out_code = str(ladder_outcome.get("outcome", ""))
        hl_col = UI.GOLD if out_code in ("NEW_CHAMPION", "TITLE_RETAINED", "ADVANCE") else UI.RED
        UI.text(surface, r.centerx, r.top + int(12 * u), str(ladder_outcome["headline"]).upper(),
                int(20 * u), hl_col, "ExtraBold", anchor="midtop")
        UI.text(surface, r.centerx, r.top + int(38 * u), name or "MATCH OVER", int(46 * u), UI.WHITE, "ExtraBold", anchor="midtop")
        how = str(getattr(m, "banner_text", "") or "")
        if how:
            UI.text(surface, r.centerx, r.top + int(94 * u), how.upper(), int(16 * u), UI.INK, "SemiBold", anchor="midtop")
        sub = str(ladder_outcome.get("subline", "") or "")
        if sub:
            UI.text(surface, r.centerx, r.top + int(118 * u), sub.upper(), int(15 * u), UI.GOLD, "Bold", anchor="midtop", shadow=False)
        if has_payoff:
            pbox = pygame.Rect(r.left + int(22 * u), r.top + int(144 * u), r.w - int(44 * u), int(46 * u))
            is_hostile = str((ladder_outcome or {}).get("post_angle_code", "")) in ("beatdown", "run_in")
            p_edge = UI.RED if is_hostile else UI.GOLD
            pygame.draw.rect(surface, (42, 18, 24, 232) if is_hostile else (24, 34, 68, 232), pbox, border_radius=int(7 * u))
            pygame.draw.rect(surface, p_edge, pbox, 2, border_radius=int(7 * u))
            top_line = post_angle_txt if post_angle_txt else riv_note_txt
            bot_line = riv_note_txt if (post_angle_txt and riv_note_txt) else ""
            UI.text(surface, pbox.centerx, pbox.top + int((7 if bot_line else 15) * u), top_line.upper(),
                    int(13 * u), UI.WHITE if is_hostile else UI.GOLD, "ExtraBold", anchor="midtop", shadow=False)
            if bot_line:
                UI.text(surface, pbox.centerx, pbox.bottom - int(6 * u), bot_line.upper(),
                        int(11 * u), UI.GOLD, "Bold", anchor="midbottom", shadow=False)
            star_y = r.top + int(214 * u)
            label_y = r.top + int(234 * u)
        else:
            star_y = r.top + int(164 * u)
            label_y = r.top + int(184 * u)
    else:
        hdr = "DRAW" if winner is None else "WINNER"
        UI.text(surface, r.centerx, r.top + int(14 * u), hdr, int(16 * u), UI.MUTED, "SemiBold", anchor="midtop")
        UI.text(surface, r.centerx, r.top + int(34 * u), name or "DOUBLE COUNT-OUT", int((46 if name else 34) * u), UI.GOLD, "ExtraBold", anchor="midtop")
        how = str(getattr(m, "banner_text", "") or "")
        if how:
            UI.text(surface, r.centerx, r.top + int(96 * u), how.upper(), int(17 * u), UI.WHITE, "SemiBold", anchor="midtop")
        star_y = r.top + int(140 * u)
        label_y = r.top + int(158 * u)
    rating = getattr(m, "sim_rating", None)
    if rating is not None:
        stars = float(getattr(rating, "stars", 0.0))
        cx0 = r.centerx - int(5 * 26 * u) // 2
        for i in range(5):
            fill = max(0.0, min(1.0, stars - i))
            c = (cx0 + int(i * 26 * u) + int(13 * u), star_y)
            _star(surface, c, int(11 * u), fill)
        UI.text(surface, r.centerx, label_y, f"MATCH RATING  {stars:.2f} / 5", int(14 * u), UI.MUTED,
                "SemiBold", anchor="midtop", shadow=False)
        comps = getattr(rating, "components", None) or {}
        if comps and (r.bottom - label_y) >= int(28 * u):
            keys = (("BLD", "build"), ("DRM", "drama"), ("VAR", "variety"), ("PAC", "pace"), ("SWG", "swings"))
            cw_c = (r.w - int(48 * u)) // len(keys)
            by_c = label_y + int(18 * u)
            for ci, (lbl_c, ck) in enumerate(keys):
                vx = r.left + int(24 * u) + ci * cw_c
                val_c = max(0.0, min(1.0, float(comps.get(ck, 0.0))))
                UI.text(surface, vx, by_c, lbl_c, int(9 * u), UI.MUTED, "ExtraBold", anchor="topleft", shadow=False)
                UI.pill_bar(surface, pygame.Rect(vx + int(26 * u), by_c + int(2 * u), cw_c - int(34 * u), int(6 * u)),
                            val_c, UI.GOLD if val_c >= 0.75 else UI.BLUE)
    return True


def _star(surf, c, rad, fill):
    pts = []
    for k in range(10):
        a = -math.pi / 2 + k * math.pi / 5
        rr = rad if k % 2 == 0 else rad * 0.45
        pts.append((c[0] + rr * math.cos(a), c[1] + rr * math.sin(a)))
    pygame.draw.polygon(surf, (40, 48, 80), pts)
    if fill > 0.0:
        g = pygame.Surface((rad * 2 + 2, rad * 2 + 2), pygame.SRCALPHA)
        pygame.draw.polygon(g, (*UI.GOLD, 255), [(x - c[0] + rad + 1, y - c[1] + rad + 1) for x, y in pts])
        if fill < 1.0:
            g.fill((0, 0, 0, 0), (int((rad * 2 + 2) * fill), 0, rad * 2 + 2, rad * 2 + 2))
        surf.blit(g, (c[0] - rad - 1, c[1] - rad - 1))
    pygame.draw.polygon(surf, UI.GOLD, pts, 1)


def _draw_action_hud(surface: pygame.Surface, sim, ws, t: float) -> None:
    """Render Phase 1-4 competitive action HUD: Act badge, Fighting Spirit, Finisher Ready, Pin Tension Bar, Rope-Crawl & Cage prompts."""
    ad = getattr(sim, "action_director", None)
    if ad is None:
        return
    u = UI.scale(surface)
    W, H = surface.get_size()

    # 1. Compact Act I / II / III pacing badge below top match chip
    act_num = int(getattr(ad.pacing, "act", 1))
    act_lbl = ("ACT I", "ACT II", "ACT III")[max(0, min(2, act_num - 1))]
    act_col = UI.MUTED if act_num == 1 else (UI.BLUE if act_num == 2 else UI.GOLD)
    UI.tag(surface, W // 2, int(60 * u), act_lbl, act_col, int(11 * u), anchor="center")

    # 2. Fighting Spirit & Finisher Ready indicators for P1 / active wrestlers
    p1_w = next((w for w in ws if getattr(w, "control", "") == "P1"), None)
    if p1_w is not None:
        if ad.pacing.has_fighting_spirit(p1_w) and (int(t * 6) % 2 == 0):
            UI.tag(surface, W // 2, int(86 * u), "FIGHTING SPIRIT!!", UI.GOLD, int(15 * u), anchor="center")
        elif float(getattr(p1_w, "momentum", 0.0)) >= 100.0 and str(getattr(p1_w, "state", "")) in ("idle", "walk", "run"):
            if int(t * 4) % 2 == 0:
                UI.tag(surface, W // 2, H - int(66 * u), "FINISHER READY  [F / RB]", UI.GOLD, int(15 * u), anchor="center")

        # Steel Cage contextual pull-down / climb prompts
        if getattr(sim.ring, "steel_cage", False):
            climber = next(
                (
                    e for e in ws
                    if e is not p1_w
                    and getattr(e, "team_id", 0) != getattr(p1_w, "team_id", 1)
                    and str(getattr(e, "state", "")) in ("cage_climb", "cage_top")
                    and math.hypot(e.x - p1_w.x, e.y - p1_w.y) <= 135.0
                ),
                None,
            )
            if climber is not None:
                UI.tag(surface, W // 2, H - int(94 * u), "[X] PULL OFF STEEL CAGE!!", UI.AMBER, int(16 * u), anchor="center")
            elif str(getattr(p1_w, "state", "")) in ("idle", "walk", "run") and sim.ring.nearest_cage_wall(p1_w.x, p1_w.y) is not None:
                UI.tag(surface, W // 2, H - int(94 * u), "[Y] CLIMB OUT TO WIN" if sim.rules.win_cage_escape else "[Y] CLIMB CAGE WALL", UI.BLUE, int(13 * u), anchor="center")

    # 4. Active Submission Rope-Crawl prompt
    sc = ad.sub_crawl
    if sc.active:
        dist_i = max(0, int(round(sc.rope_dist_px)))
        UI.tag(surface, W // 2, H - int(152 * u), f"CRAWL TO ROPES [MOVE] — {dist_i}px TO ROPE BREAK!", UI.BLUE, int(14 * u), anchor="center")
