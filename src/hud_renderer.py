"""M2 Mode-Aware PPV Broadcast HUD Renderer (Singles, Tag, Ladder, Cage, Royal Rumble & 3-6 Man Brawls).

Design priorities (from AUDIT_AND_EXECUTION_PLAN.md M2):
  1. Clear visual hierarchy without obscuring ring canvas, ropes, or foreground announce table:
     - Top-Left & Top-Right Fighter Blocks (portrait + non-color role badge + full fitted name +
       beveled energy bar + momentum + Spirit diamond + Finisher-Ready alert).
     - Top-Center Compact PPV Match Bug (Event/Arena accent, Match Clock, Mode/Objective/Title Stakes).
  2. Non-color identity cues:
     - Distinct shaped badges & text tags: [P1] gold star badge, [P2] cyan diamond badge,
       [CPU] steel pill, [LEGAL] green shield in Tag, [TGT] / [LOCK] crosshair on active target.
  3. Consistent Rumble & Multi-Man layouts:
     - Royal Rumble ALWAYS uses Rumble-consistent top HUD (even when opening with 2 wrestlers!)
       with #Entry & Elimination counts and zero collision with the Rumble countdown/status bar.
     - Both CLASSIC (P1 + Target + slim bottom micro-roster strip) and ALL (F11 compact 3-6 card strip)
       modes keep every fighter legible with fitted names (no awkward mid-word slicing).
  4. Mode-specific objective tracking (Ladder belt unhook %, Tag corner readiness / Hot Tag alert,
     Steel Cage Pin/Sub Only badge, Ring-Out 10-count warning, Career Title Stakes ribbon).
"""

from __future__ import annotations

import math
import pygame

from ring import RING_THEME_SPECS

WINDOW_W, WINDOW_H = 1280, 720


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


def draw_energy_bar(surf: pygame.Surface, bx: int, ey: int, ew: int, eh: int, damage: float) -> None:
    """Crisp beveled arcade continuous gradient health bar (Red -> Gold -> Green)."""
    rad = max(3, eh // 2)
    pygame.draw.rect(surf, (10, 12, 16), (bx - 3, ey - 3, ew + 6, eh + 6), border_radius=rad + 3)
    pygame.draw.rect(surf, (224, 230, 242), (bx - 2, ey - 2, ew + 4, eh + 4), border_radius=rad + 2)
    pygame.draw.rect(surf, (102, 110, 126), (bx - 2, ey + eh // 2, ew + 4, eh // 2 + 2), border_radius=rad + 1)
    pygame.draw.rect(surf, (14, 16, 24), (bx, ey, ew, eh), border_radius=rad)
    energy = max(0.0, 100.0 - float(damage))
    fill_w = int(round(ew * (energy / 100.0)))
    if fill_w > 2:
        bar_surf = pygame.Surface((ew, eh), pygame.SRCALPHA)
        for px in range(fill_w):
            t = px / float(max(1, ew - 1))
            if t < 0.35:
                u = t / 0.35
                c = (232, int(36 + 112 * u), int(34 + 6 * u))
            elif t < 0.68:
                u = (t - 0.35) / 0.33
                c = (int(232 + 12 * u), int(148 + 74 * u), int(40 + 8 * u))
            else:
                u = (t - 0.68) / 0.32
                c = (int(244 - 200 * u), int(222 - 4 * u), int(48 + 14 * u))
            pygame.draw.line(bar_surf, c, (px, 1), (px, eh - 2))
            hi = (min(255, c[0] + 58), min(255, c[1] + 58), min(255, c[2] + 58))
            dk = (max(0, c[0] - 54), max(0, c[1] - 54), max(0, c[2] - 54))
            pygame.draw.line(bar_surf, hi, (px, 1), (px, max(1, eh // 4)))
            pygame.draw.line(bar_surf, dk, (px, eh - max(2, eh // 4)), (px, eh - 2))
        mask = pygame.Surface((ew, eh), pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, ew, eh), border_radius=rad)
        bar_surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        surf.blit(bar_surf, (bx, ey))


def _draw_identity_badge(
    surf: pygame.Surface,
    x: int,
    y: int,
    tag: str,
    small_font: pygame.font.Font,
) -> int:
    """Draw a high-contrast non-color-only shape + text role badge (P1, P2, CPU, LEGAL, TGT, LOCK)."""
    styles = {
        "P1": ((248, 210, 48), (16, 14, 10), "star"),
        "P2": ((68, 198, 252), (10, 16, 24), "diamond"),
        "CPU": ((74, 84, 104), (236, 242, 250), "pill"),
        "LEGAL": ((52, 188, 108), (10, 20, 14), "shield"),
        "TGT": ((228, 62, 66), (255, 248, 248), "cross"),
        "LOCK": ((244, 96, 48), (255, 248, 240), "cross"),
    }
    bg, fg, shape = styles.get(tag, ((72, 82, 102), (242, 246, 252), "pill"))
    txt = small_font.render(tag, True, fg)
    icon_w = 10 if shape != "pill" else 0
    pw = txt.get_width() + 10 + icon_w
    ph = 16
    r = pygame.Rect(x, y, pw, ph)
    pygame.draw.rect(surf, (10, 12, 18), r.inflate(2, 2), border_radius=4)
    pygame.draw.rect(surf, bg, r, border_radius=3)
    if shape == "star":
        cx, cy = r.x + 7, r.centery
        pygame.draw.polygon(surf, fg, [(cx, cy - 4), (cx + 2, cy - 1), (cx + 4, cy), (cx + 2, cy + 1), (cx, cy + 4), (cx - 2, cy + 1), (cx - 4, cy), (cx - 2, cy - 1)])
    elif shape == "diamond":
        cx, cy = r.x + 7, r.centery
        pygame.draw.polygon(surf, fg, [(cx, cy - 4), (cx + 4, cy), (cx, cy + 4), (cx - 4, cy)])
    elif shape == "shield":
        cx, cy = r.x + 7, r.centery
        pygame.draw.polygon(surf, fg, [(cx - 3, cy - 4), (cx + 3, cy - 4), (cx + 3, cy + 1), (cx, cy + 4), (cx - 3, cy + 1)])
    elif shape == "cross":
        cx, cy = r.x + 7, r.centery
        pygame.draw.circle(surf, fg, (cx, cy), 3, 1)
        pygame.draw.line(surf, fg, (cx - 4, cy), (cx + 4, cy), 1)
        pygame.draw.line(surf, fg, (cx, cy - 4), (cx, cy + 4), 1)
    surf.blit(txt, (r.x + 5 + icon_w, r.y + (ph - txt.get_height()) // 2))
    return pw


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
    """Readable semi-opaque broadcast card: Portrait + Role Badge + Fitted Name + Health + Momentum + SP."""
    card_h = 54
    rect = pygame.Rect(bx, by, card_w, card_h)
    panel = pygame.Surface((card_w, card_h), pygame.SRCALPHA)
    pygame.draw.rect(panel, (12, 16, 26, 214), (0, 0, card_w, card_h), border_radius=7)
    surf.blit(panel, (bx, by))

    is_hot = getattr(w, "hot_tag_timer", 0.0) > 0.0
    is_fin = w.momentum >= 100.0
    border_c = (
        (255, 224, 64) if (is_hot or is_fin)
        else ((248, 210, 56) if w.control == "P1" else ((72, 198, 252) if w.control == "P2" else (112, 126, 152)))
    )
    pygame.draw.rect(surf, border_c, rect, 2, border_radius=7)

    # Mini 32-bit portrait on outer edge of card
    h_sz = 42
    hx = (bx + card_w - h_sz - 6) if right_align else (bx + 6)
    hy = by + 6
    pygame.draw.rect(surf, (10, 12, 18), (hx - 1, hy - 1, h_sz + 2, h_sz + 2), border_radius=5)
    head = mini_heads.get(w.roster_id)
    if head is not None:
        surf.blit(pygame.transform.scale(head, (h_sz, h_sz)), (hx, hy))
    pygame.draw.rect(surf, w.color, (hx - 1, hy - 1, h_sz + 2, h_sz + 2), 1, border_radius=5)

    # Inner content region
    ix = (bx + 10) if right_align else (bx + h_sz + 14)
    iw = card_w - h_sz - 24

    # Row 1: Role badge + optional Legal/Target badge + Fitted Name
    role_tag = w.control if w.control in ("P1", "P2") else "CPU"
    badge_x = ix
    bw1 = _draw_identity_badge(surf, badge_x, by + 5, role_tag, small_font)
    badge_x += bw1 + 4
    if extra_badge:
        bw2 = _draw_identity_badge(surf, badge_x, by + 5, extra_badge, small_font)
        badge_x += bw2 + 5
    name_max_w = max(40, (ix + iw) - badge_x)
    name_col = (255, 236, 98) if is_hot else (248, 250, 255)
    name_s = f"{w.name} {rumble_meta}".strip() if rumble_meta else w.name
    ns = _render_fit(font, name_s, name_col, name_max_w)
    surf.blit(ns, (badge_x, by + 4))

    # Row 2: Beveled continuous gradient health bar
    draw_energy_bar(surf, ix, by + 25, iw, 12, w.damage)

    # Row 3: Momentum bar + Spirit Diamond + Compact 3-Zone Limb Wear Pips (H/T/L when worn >=35%)
    my = by + 42
    lh = float(getattr(w, "limb_head", 0.0))
    lt = float(getattr(w, "limb_torso", 0.0))
    ll = float(getattr(w, "limb_legs", 0.0))
    show_limbs = (max(lh, lt, ll) >= 35.0 and iw >= 180)
    limb_reserve = 52 if show_limbs else 0
    sp_reserve = 38 + limb_reserve
    mom_w = max(40, iw - sp_reserve)
    pygame.draw.rect(surf, (10, 12, 18), (ix - 1, my - 1, mom_w + 2, 8), border_radius=3)
    m_col = (255, 226, 68) if is_fin else w.color
    mw = int(mom_w * max(0.0, min(1.0, w.momentum / 100.0)))
    if mw > 0:
        pygame.draw.rect(surf, m_col, (ix, my, mw, 6), border_radius=2)

    dcx = ix + mom_w + 10
    dcy = my + 3
    sp_col = (255, 226, 76) if w.fighting_spirit > 0 else (68, 76, 92)
    pygame.draw.polygon(surf, (10, 12, 18), [(dcx, dcy - 5), (dcx + 5, dcy), (dcx, dcy + 5), (dcx - 5, dcy)])
    pygame.draw.polygon(surf, sp_col, [(dcx, dcy - 4), (dcx + 4, dcy), (dcx, dcy + 4), (dcx - 4, dcy)])
    surf.blit(small_font.render("SP", True, sp_col), (dcx + 7, my - 3))

    if show_limbs:
        lx0 = dcx + 28
        for li, (l_tag, l_val) in enumerate((("H", lh), ("T", lt), ("L", ll))):
            px = lx0 + li * 17
            p_bg = (212, 46, 52) if l_val >= 65.0 else ((224, 154, 42) if l_val >= 35.0 else (42, 48, 62))
            p_fg = (255, 248, 248) if l_val >= 35.0 else (130, 140, 158)
            pr = pygame.Rect(px, my - 2, 15, 11)
            pygame.draw.rect(surf, (10, 12, 18), pr.inflate(2, 2), border_radius=3)
            pygame.draw.rect(surf, p_bg, pr, border_radius=2)
            lt_s = small_font.render(l_tag, True, p_fg)
            surf.blit(lt_s, (pr.centerx - lt_s.get_width() // 2, pr.centery - lt_s.get_height() // 2 - 1))

    # Finisher Ready ribbon cleanly anchored directly beneath the card (never clipping crowd top!)
    if is_fin:
        fin_s = f"FINISHER (RB/F): {w.finisher_name}"
        ft = _render_fit(small_font, fin_s, (255, 236, 96), card_w - 16)
        fp = pygame.Rect(bx + (card_w - ft.get_width() - 14 if right_align else 0), rect.bottom + 2, ft.get_width() + 14, 17)
        pygame.draw.rect(surf, (24, 20, 10), fp, border_radius=4)
        pygame.draw.rect(surf, (255, 214, 56), fp, 1, border_radius=4)
        surf.blit(ft, (fp.x + 7, fp.y + 1))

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
    """Compact PPV broadcast clock, arena brand accent & mode objective bug centered between left/right cards."""
    mins = int(elapsed // 60)
    secs = int(elapsed % 60)
    clock_s = clock_override if clock_override else f"{mins:02d}:{secs:02d}"
    spec = RING_THEME_SPECS.get(ring_theme, {})
    accent = spec.get("apron_top", (232, 62, 152))
    if sum(accent) < 180:
        accent = (242, 198, 48)

    mode_s = f"GAUNTLET #{gauntlet_streak + 1}" if match_mode == "GAUNTLET" else match_mode
    top_s = f"{clock_s}  •  {mode_s}  •  {ring_theme}"
    sub_s = career_banner or objective_line

    tw = max(font.size(top_s)[0], small_font.size(sub_s)[0] if sub_s else 0)
    bw = max(210, min(460, tw + 28))
    bh = 40 if sub_s else 24
    bx = WINDOW_W // 2 - bw // 2
    rect = pygame.Rect(bx, y_top, bw, bh)

    bg = pygame.Surface((bw, bh), pygame.SRCALPHA)
    pygame.draw.rect(bg, (10, 14, 24, 216), (0, 0, bw, bh), border_radius=6)
    surf.blit(bg, (bx, y_top))
    pygame.draw.rect(surf, accent, rect, 2 if career_banner else 1, border_radius=6)
    pygame.draw.rect(surf, accent, (bx + 4, y_top + 2, bw - 8, 2))

    t1 = _render_fit(small_font, top_s, (244, 246, 252), bw - 16)
    surf.blit(t1, (rect.centerx - t1.get_width() // 2, y_top + 5))
    if sub_s:
        s_col = (255, 224, 68) if career_banner else (152, 218, 248)
        t2 = _render_fit(small_font, sub_s, s_col, bw - 16)
        surf.blit(t2, (rect.centerx - t2.get_width() // 2, y_top + 21))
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
    #  1. TAG TEAM (2v2): Legal Fighter Cards Top-Left/Right + Apron Partner Mini-Cards
    # -------------------------------------------------------------------------
    if is_tag:
        card_w = 304
        for team_i in (0, 1):
            t_members = [w for w in wrestlers if w.team_id == team_i]
            legal = next((w for w in t_members if getattr(w, "is_legal", False)), t_members[0])
            partner = next((w for w in t_members if w is not legal), t_members[-1])
            bx = 16 if team_i == 0 else (WINDOW_W - card_w - 16)
            crect = _draw_broadcast_fighter_card(
                surf, legal, bx, 8, card_w, mini_heads, font, small_font,
                right_align=(team_i == 1), extra_badge="LEGAL",
            )
            # Partner Apron Card cleanly below (shifted down slightly if Finisher ribbon is visible)
            py = crect.bottom + (22 if legal.momentum >= 100.0 else 5)
            prect = pygame.Rect(bx, py, card_w, 30)
            tag_ready = bool(
                partner.role == "apron"
                and (near_tag_fn(legal) if near_tag_fn is not None else False)
                and getattr(legal, "tag_cooldown", 0.0) <= 0.0
            )
            hot_ready = tag_ready and legal.damage >= 70.0
            bg_p = pygame.Surface((card_w, 30), pygame.SRCALPHA)
            pygame.draw.rect(bg_p, (14, 18, 28, 212), (0, 0, card_w, 30), border_radius=5)
            surf.blit(bg_p, (bx, py))
            bd_c = (255, 224, 64) if hot_ready else ((92, 236, 146) if tag_ready else ((72, 198, 255) if partner.role != "apron" else (86, 98, 122)))
            pygame.draw.rect(surf, bd_c, prect, 2 if tag_ready else 1, border_radius=5)

            phead = mini_heads.get(partner.roster_id)
            if phead is not None:
                surf.blit(pygame.transform.scale(phead, (24, 24)), (bx + 4, py + 3))
            px, pw = bx + 34, card_w - 42
            if hot_ready:
                status_s, st_col = "HOT TAG READY!! [LB/E]", (255, 232, 78)
            elif tag_ready:
                status_s, st_col = "TAG READY! [LB/E]", (112, 246, 158)
            elif partner.role != "apron":
                status_s, st_col = "PARTNER SAVE!", (112, 232, 255)
            else:
                status_s, st_col = "APRON +HP", (142, 224, 168)
            surf.blit(_render_fit(small_font, f"{partner.name} • {status_s}", st_col, pw), (px, py + 2))
            draw_energy_bar(surf, px, py + 18, pw, 7, partner.damage)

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
        card_w = 324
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
        card_w = 312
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

        # Compact bottom-right/center micro-roster strip for 3+ fighters so EVERY fighter's health is visible!
        if len(wrestlers) >= 3:
            _draw_micro_roster_strip(surf, wrestlers, p1_w, tgt_w, small_font, is_rumble=is_rumble)
        return

    # F11: ALL FIGHTERS COMPACT TOP STRIP (3-6 Fighters & Rumble!)
    n = len(wrestlers)
    gap = 6
    card_w = min(214, (WINDOW_W - 24 - (n - 1) * gap) // max(1, n))
    card_h = 46
    total_w = n * card_w + (n - 1) * gap
    start_x = (WINDOW_W - total_w) // 2
    cy = 6
    for w in wrestlers:
        rect = pygame.Rect(start_x, cy, card_w, card_h)
        is_tgt = (w is tgt_w)
        is_locked = is_tgt and getattr(p1_w, "manual_target_lock", False)
        bg_s = pygame.Surface((card_w, card_h), pygame.SRCALPHA)
        pygame.draw.rect(bg_s, (14, 18, 28, 220), (0, 0, card_w, card_h), border_radius=5)
        surf.blit(bg_s, (start_x, cy))
        border = (
            (255, 214, 64) if w.control == "P1"
            else ((72, 198, 252) if w.control == "P2"
                  else ((244, 86, 72) if is_tgt else (76, 86, 108)))
        )
        pygame.draw.rect(surf, border, rect, 2 if (w.control != "CPU" or is_tgt) else 1, border_radius=5)

        head = mini_heads.get(w.roster_id)
        if head is not None:
            surf.blit(head, (start_x + 4, cy + 7))

        tx = start_x + 40
        bar_w = card_w - 46
        # Non-color prefix tag + fitted name (never brutally truncated mid-word!)
        tag_pref = "P1 " if w.control == "P1" else ("P2 " if w.control == "P2" else ("* " if is_locked else ("> " if is_tgt else "")))
        eno_s = f"#{getattr(w, 'rumble_entry_no', 0)} " if (is_rumble and getattr(w, "rumble_entry_no", 0) > 0) else ""
        nm_col = (255, 236, 98) if w.control == "P1" else ((255, 168, 152) if is_tgt else (246, 248, 252))
        nm = _render_fit(small_font, f"{tag_pref}{eno_s}{w.name}", nm_col, bar_w - 14)
        surf.blit(nm, (tx, cy + 3))

        if w.fighting_spirit > 0:
            dcx, dcy = start_x + card_w - 8, cy + 9
            pygame.draw.polygon(surf, (255, 226, 76), [(dcx, dcy - 4), (dcx + 4, dcy), (dcx, dcy + 4), (dcx - 4, dcy)])

        draw_energy_bar(surf, tx, cy + 20, bar_w, 9, w.damage)
        my = cy + 34
        has_badge_r = (w.momentum >= 100.0) or is_tgt
        mom_w_all = max(24, bar_w - (36 if has_badge_r else 0))
        pygame.draw.rect(surf, (10, 12, 16), (tx, my, mom_w_all, 5), border_radius=2)
        m_col = (255, 224, 64) if w.momentum >= 100.0 else w.color
        pygame.draw.rect(surf, m_col, (tx, my, int(mom_w_all * (w.momentum / 100.0)), 5), border_radius=2)
        if w.momentum >= 100.0:
            ft = small_font.render("FIN!", True, (255, 232, 82))
            surf.blit(ft, (start_x + card_w - ft.get_width() - 4, cy + 30))
        elif is_tgt:
            tt = small_font.render("LOCK" if is_locked else "TGT", True, (255, 118, 102))
            surf.blit(tt, (start_x + card_w - tt.get_width() - 4, cy + 30))

        start_x += card_w + gap

    if not is_rumble:
        mins = int(elapsed // 60)
        secs = int(elapsed % 60)
        ctxt = small_font.render(f"{mins:02d}:{secs:02d}  |  {match_mode} ({n} MEN)  •  {ring_theme}  •  F11: CLASSIC HUD", True, (228, 234, 242))
        pill = pygame.Rect(WINDOW_W // 2 - ctxt.get_width() // 2 - 12, 56, ctxt.get_width() + 24, 20)
        pygame.draw.rect(surf, (12, 16, 24), pill, border_radius=4)
        pygame.draw.rect(surf, (62, 74, 96), pill, 1, border_radius=4)
        surf.blit(ctxt, (pill.x + 12, pill.y + 3))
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
    """Ultra-slim bottom-center status strip in CLASSIC multi-man mode so all 3-6 fighters stay readable."""
    n = len(wrestlers)
    pill_w = min(132, (WINDOW_W - 80) // max(1, n))
    gap = 6
    total_w = n * pill_w + (n - 1) * gap
    x0 = WINDOW_W // 2 - total_w // 2
    y0 = WINDOW_H - 48
    for i, w in enumerate(wrestlers):
        x = x0 + i * (pill_w + gap)
        r = pygame.Rect(x, y0, pill_w, 20)
        bg = pygame.Surface((pill_w, 20), pygame.SRCALPHA)
        pygame.draw.rect(bg, (10, 14, 22, 196), (0, 0, pill_w, 20), border_radius=4)
        surf.blit(bg, (x, y0))
        is_p1 = (w is p1_w)
        is_tgt = (w is tgt_w)
        bd = (255, 214, 64) if is_p1 else ((244, 86, 72) if is_tgt else (64, 74, 96))
        pygame.draw.rect(surf, bd, r, 2 if (is_p1 or is_tgt) else 1, border_radius=4)
        pref = "P1 " if is_p1 else ("TGT " if is_tgt else (f"#{getattr(w, 'rumble_entry_no', 0)} " if is_rumble else ""))
        lbl = _render_fit(small_font, f"{pref}{_short_wrestler_name(w.name)}", (255, 236, 108) if is_p1 else ((255, 168, 152) if is_tgt else (218, 226, 238)), pill_w - 42)
        surf.blit(lbl, (x + 5, y0 + 3))
        # Micro health pip bar on right side of pill
        bx, bw = x + pill_w - 34, 29
        pygame.draw.rect(surf, (18, 20, 28), (bx, y0 + 7, bw, 6), border_radius=2)
        frac = max(0.0, (100.0 - float(w.damage)) / 100.0)
        hp_c = (72, 224, 118) if frac > 0.55 else ((244, 198, 48) if frac > 0.28 else (236, 66, 62))
        if int(bw * frac) > 0:
            pygame.draw.rect(surf, hp_c, (bx, y0 + 7, int(bw * frac), 6), border_radius=2)


def _draw_ringout_pill(surf: pygame.Surface, ringout_count: int, y: int, font: pygame.font.Font) -> None:
    txt = font.render(f"RING-OUT COUNT:  {ringout_count} / 10", True, (255, 138, 108))
    pill = pygame.Rect(WINDOW_W // 2 - txt.get_width() // 2 - 14, y, txt.get_width() + 28, 24)
    pygame.draw.rect(surf, (38, 12, 16), pill, border_radius=5)
    pygame.draw.rect(surf, (244, 88, 72), pill, 2, border_radius=5)
    surf.blit(txt, (pill.x + 14, pill.y + 3))
