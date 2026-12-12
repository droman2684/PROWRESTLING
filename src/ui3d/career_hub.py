"""Broadcast Studio 5-Tab Career Mode UI (`CM-5`):
  - 3-Slot Save Selector
  - Rookie CAW Creator & 36-Legend Career Onboarding
  - 5-Tab Broadcast Studio Career Hub (Next Show, Gym & Loadout, Rankings & Titles, Calendar & Wire, Hall of Fame)
  - Backstage Branching Dilemma Modal
  - Post-Match Career Recap Screen

Every interactive element registers cleanly into `menu.hits` (`HitRegistry`) for full
Mouse + Keyboard + Gamepad navigation with zero overlap at 1280x720.
"""
from __future__ import annotations

import career3d as C3
import federation3d as FED
from ui_mouse import draw_pill_button

CAREER_TABS: tuple[tuple[str, str], ...] = (
    ("NEXT SHOW", "Match Card, Live Objectives & Weekly Backstage Action"),
    ("GYM & LOADOUT", "Upgrade Attributes (SP/$), Perks, Managers & 36 Finishers"),
    ("RANKINGS", "World / IC / Tag Championships & Top-10 Contender Ladders"),
    ("CALENDAR", "12-Month PPV Calendar Grid, Rivalries & Career News Wire"),
    ("HALL OF FAME", "10 Career Milestones, Trophy Case & Hall of Fame Plaques"),
    ("STORY", "Storyline, Injuries, Contract & the Road to the World Title"),   # WRC12.3
)

DIFF_OPTIONS: tuple[str, ...] = ("EASY", "NORMAL", "HARD")


def _hero_id_for(st: C3.CareerState) -> str:
    return st.base_legend if st.is_caw else st.player_id


def draw_career_slots(menu, surf, t: float, store: C3.CareerStore, cursor: int, mouse_pos=(-1, -1)) -> None:
    pg, UI = menu.pg, menu.UI
    menu.hits.clear()
    menu.mouse_pos = mouse_pos
    UI.stage_backdrop(surf, "", brand_logo=None, accent=UI.CRIMSON, is_ppv=False)
    UI.header(surf, "SUPERSTAR CAREER MODE", "ROAD TO THE HALL OF FAME  •  CHOOSE A SAVE SLOT", title_x=146)

    back_r = pg.Rect(24, 18, 108, 28)
    draw_pill_button(surf, pg, UI, back_r, "< MAIN MENU", hovered=back_r.collidepoint(mouse_pos), accent=(62, 68, 86), text_size=11)
    menu.hits.add(back_r, "career_back_title", None, priority=6)

    cw, ch, gap = 372, 470, 26
    x0 = (1280 - (3 * cw + 2 * gap)) // 2
    y0 = 114
    for idx in range(C3.MAX_CAREER_SLOTS):
        slot = idx + 1
        card_r = pg.Rect(x0 + idx * (cw + gap), y0, cw, ch)
        hov = card_r.collidepoint(mouse_pos)
        sel = (idx == cursor) or hov
        rect = UI.card(surf, card_r, selected=sel, t=t, sel_col=UI.CRIMSON)
        menu.hits.add(rect, "career_slot_focus", idx, priority=1)
        UI.text(surf, rect.left + 16, rect.top + 14, f"SAVE SLOT {slot}", 13, UI.GOLD if sel else UI.MUTED, "ExtraBold")

        summ = store.slot_summary(slot)
        if summ is not None:
            hero = menu._hero(summ["base_legend"], 210)
            if hero is not None:
                surf.blit(hero, hero.get_rect(midbottom=(rect.centerx, rect.top + 242)))
            UI.tag(surf, rect.right - 12, rect.top + 22, f"OVR {summ['ovr']}", UI.CRIMSON, 12, anchor="midright")
            if summ.get("hof"):
                UI.tag(surf, rect.left + 16, rect.top + 42, "HALL OF FAMER", (184, 132, 20), 11, anchor="midleft")
            elif summ.get("is_caw"):
                UI.tag(surf, rect.left + 16, rect.top + 42, "ROOKIE CAW", UI.BLUE, 11, anchor="midleft")
            UI.text(surf, rect.centerx, rect.top + 258, summ["player_name"][:20], 20, UI.WHITE, "ExtraBold", anchor="center")
            UI.text(surf, rect.centerx, rect.top + 286,
                    f"YEAR {summ['year']}  •  {FED.MONTH_NAMES[(summ['month'] - 1) % 12][:3]} WK {summ['week']}  •  {summ['record']}",
                    12, UI.GOLD, "Bold", anchor="center", shadow=False)
            t_lbl = ", ".join(t_id.upper() for t_id in summ.get("titles", [])) or "NO TITLES YET"
            UI.text(surf, rect.centerx, rect.top + 308, f"TITLES: {t_lbl}", 11, UI.MUTED, "SemiBold", anchor="center", shadow=False)

            res_r = pg.Rect(rect.left + 18, rect.bottom - 126, rect.w - 36, 36)
            draw_pill_button(surf, pg, UI, res_r, "RESUME CAREER  >", hovered=res_r.collidepoint(mouse_pos), accent=(36, 146, 76), text_size=13)
            menu.hits.add(res_r, "career_slot_resume", slot, priority=5)

            n1_r = pg.Rect(rect.left + 18, rect.bottom - 80, (rect.w - 44) // 2, 30)
            n2_r = pg.Rect(n1_r.right + 8, rect.bottom - 80, (rect.w - 44) // 2, 30)
            draw_pill_button(surf, pg, UI, n1_r, "NEW CAW", hovered=n1_r.collidepoint(mouse_pos), accent=(44, 96, 178), text_size=11)
            draw_pill_button(surf, pg, UI, n2_r, "NEW LEGEND", hovered=n2_r.collidepoint(mouse_pos), accent=(148, 86, 26), text_size=11)
            menu.hits.add(n1_r, "career_new_caw", slot, priority=5)
            menu.hits.add(n2_r, "career_new_legend", slot, priority=5)

            del_r = pg.Rect(rect.left + 18, rect.bottom - 40, rect.w - 36, 26)
            draw_pill_button(surf, pg, UI, del_r, "DELETE SAVE", hovered=del_r.collidepoint(mouse_pos), accent=(118, 30, 38), text_size=10)
            menu.hits.add(del_r, "career_slot_delete", slot, priority=5)
        else:
            well = pg.Rect(rect.left + 16, rect.top + 46, rect.w - 32, 168)
            UI.tile_art(surf, "career", well, selected=sel, radius=8)
            UI.text(surf, rect.centerx, well.bottom + 24, "EMPTY CAREER SLOT", 18, UI.GOLD if sel else UI.WHITE, "ExtraBold", anchor="center")
            UI.text(surf, rect.centerx, well.bottom + 52, "Start from scratch at 68 OVR as a custom", 12, UI.MUTED, "SemiBold", anchor="center", shadow=False)
            UI.text(surf, rect.centerx, well.bottom + 70, "Rookie CAW, or rewrite history with any Legend!", 12, UI.MUTED, "SemiBold", anchor="center", shadow=False)

            caw_r = pg.Rect(rect.left + 20, rect.bottom - 122, rect.w - 40, 40)
            leg_r = pg.Rect(rect.left + 20, rect.bottom - 70, rect.w - 40, 40)
            draw_pill_button(surf, pg, UI, caw_r, "START ROOKIE CAW (68 OVR)", hovered=caw_r.collidepoint(mouse_pos), accent=(44, 108, 198), text_size=12)
            draw_pill_button(surf, pg, UI, leg_r, "START WITH ANY 36 LEGEND", hovered=leg_r.collidepoint(mouse_pos), accent=(178, 122, 24), text_size=12)
            menu.hits.add(caw_r, "career_new_caw", slot, priority=5)
            menu.hits.add(leg_r, "career_new_legend", slot, priority=5)

    UI.controller_footer(surf, [("A / CLICK", "Resume or Start New"), ("LEFT / RIGHT", "Switch Slot"), ("B / ESC", "Main Menu")])


def draw_career_new_caw(menu, surf, t: float, draft: dict, row_cursor: int, mouse_pos=(-1, -1)) -> None:
    """Rookie CAW Onboarding Creator (Name, Archetype, Alignment, Body Rig, 36 Finishers, Difficulty)."""
    pg, UI = menu.pg, menu.UI
    menu.hits.clear()
    menu.mouse_pos = mouse_pos
    UI.stage_backdrop(surf, "", brand_logo=None, accent=UI.BLUE, is_ppv=False)
    UI.header(surf, f"CREATE ROOKIE SUPERSTAR  •  SLOT {draft['slot']}", "START AT 68 OVR  •  CLIMB TO 99 & THE HALL OF FAME", title_x=134)

    back_r = pg.Rect(24, 18, 96, 28)
    draw_pill_button(surf, pg, UI, back_r, "< SLOTS", hovered=back_r.collidepoint(mouse_pos), accent=(62, 68, 86), text_size=11)
    menu.hits.add(back_r, "career_to_slots", None, priority=6)

    # Left Preview Panel (Live 3D Hero Portrait + Starting Stats)
    left_r = UI.panel(surf, pg.Rect(34, 86, 370, 560), alpha=215, radius=10, edge=UI.GOLD)
    hero = menu._hero(draft["base_legend"], 300)
    if hero is not None:
        surf.blit(hero, hero.get_rect(midbottom=(left_r.centerx, left_r.top + 318)))
    UI.text(surf, left_r.centerx, left_r.top + 332, (draft["name"] or "ROOKIE STAR").upper()[:20], 22, UI.WHITE, "ExtraBold", anchor="center")
    tpl = C3.ARCHETYPE_TEMPLATES[draft["archetype"]]
    UI.text(surf, left_r.centerx, left_r.top + 358, f"{tpl['label']}  •  {draft['alignment']}  •  68 OVR", 12, UI.GOLD, "Bold", anchor="center", shadow=False)
    UI.text(surf, left_r.centerx, left_r.top + 382, f"FINISHER: {draft['finisher'][:24]}", 12, (164, 218, 255), "Bold", anchor="center", shadow=False)

    sy = left_r.top + 412
    for k in C3.ATTR_NAMES:
        val = tpl["stats"][k]
        UI.text(surf, left_r.left + 20, sy, C3.ATTR_LABELS[k], 11, UI.MUTED, "Bold", shadow=False)
        bar = pg.Rect(left_r.left + 120, sy + 3, 194, 10)
        pg.draw.rect(surf, (24, 30, 44), bar, border_radius=4)
        pg.draw.rect(surf, UI.GOLD if val >= 74 else UI.BLUE, pg.Rect(bar.left, bar.top, int(bar.w * val / 99.0), bar.h), border_radius=4)
        UI.text(surf, bar.right + 10, sy - 1, str(val), 11, UI.WHITE, "ExtraBold", shadow=False)
        sy += 19

    # Right Builder Rows
    right_r = UI.panel(surf, pg.Rect(426, 86, 820, 560), alpha=215, radius=10, edge=(84, 96, 128))
    rows = [
        ("name",       "SUPERSTAR NAME (TYPE)",     f"{draft['name']}_"),
        ("archetype",  "FIGHTING ARCHETYPE",        tpl["label"]),
        ("alignment",  "STARTING ALIGNMENT",        draft["alignment"]),
        ("base_legend","3D BODY RIG TEMPLATE",      draft["base_legend"].upper()),
        ("finisher",   "SIGNATURE FINISHER (36)",   f"{draft['finisher']} ({draft['finisher_type'].upper()})"),
        ("difficulty", "CAREER DIFFICULTY",         draft["difficulty"]),
    ]
    ry = right_r.top + 26
    for idx, (key, lbl, val) in enumerate(rows):
        rr = pg.Rect(right_r.left + 24, ry, right_r.w - 48, 62)
        hov = rr.collidepoint(mouse_pos)
        sel = (idx == row_cursor) or hov
        UI.panel(surf, rr, alpha=220 if sel else 160, radius=8, edge=UI.GOLD if sel else (54, 62, 82))
        menu.hits.add(rr, "caw_row_focus", idx, priority=2)
        UI.text(surf, rr.left + 16, rr.top + 10, lbl, 11, UI.GOLD if sel else UI.MUTED, "ExtraBold", shadow=False)
        UI.text(surf, rr.left + 16, rr.top + 30, val, 17, UI.WHITE, "ExtraBold")
        if key != "name":
            prev_r = pg.Rect(rr.right - 112, rr.top + 16, 44, 30)
            next_r = pg.Rect(rr.right - 58, rr.top + 16, 44, 30)
            draw_pill_button(surf, pg, UI, prev_r, "<", hovered=prev_r.collidepoint(mouse_pos), accent=(62, 72, 98), text_size=14)
            draw_pill_button(surf, pg, UI, next_r, ">", hovered=next_r.collidepoint(mouse_pos), accent=(62, 72, 98), text_size=14)
            menu.hits.add(prev_r, "caw_field_step", (key, -1), priority=5)
            menu.hits.add(next_r, "caw_field_step", (key, +1), priority=5)
        ry += 74

    go_r = pg.Rect(right_r.left + 24, right_r.bottom - 66, right_r.w - 48, 46)
    draw_pill_button(surf, pg, UI, go_r, "SIGN CONTRACT & START ROOKIE CAREER  >", hovered=go_r.collidepoint(mouse_pos), accent=(36, 146, 76), text_size=15)
    menu.hits.add(go_r, "caw_confirm_start", None, priority=6)
    UI.controller_footer(surf, [("TYPE", "Edit Name"), ("LEFT / RIGHT", "Cycle Option"), ("ENTER / A", "Start Career"), ("ESC / B", "Back")])


def draw_career_new_legend(menu, surf, t: float, slot: int, legend_cursor: int, diff_idx: int, mouse_pos=(-1, -1)) -> None:
    """Pick any of the 36 Live 3D Legends to launch a Legend Career."""
    pg, UI = menu.pg, menu.UI
    menu.hits.clear()
    menu.mouse_pos = mouse_pos
    UI.stage_backdrop(surf, "", brand_logo=None, accent=UI.CRIMSON, is_ppv=False)
    UI.header(surf, f"CHOOSE YOUR LEGEND  •  SLOT {slot}", "REWRITE HISTORY WITH ANY OF THE 36 LIVE 3D LEGENDS", title_x=134)

    back_r = pg.Rect(24, 18, 96, 28)
    draw_pill_button(surf, pg, UI, back_r, "< SLOTS", hovered=back_r.collidepoint(mouse_pos), accent=(62, 68, 86), text_size=11)
    menu.hits.add(back_r, "career_to_slots", None, priority=6)

    sel_id = menu.legends[legend_cursor % len(menu.legends)]["id"]
    sel_ent = menu.legends[legend_cursor % len(menu.legends)]
    diff_lbl = DIFF_OPTIONS[diff_idx % len(DIFF_OPTIONS)]

    # Left: 36-legend compact grid (6x6)
    grid_r = UI.panel(surf, pg.Rect(28, 86, 800, 560), alpha=205, radius=10, edge=(72, 82, 110))
    cols = 6
    cw, ch, gx, gy = 122, 84, 8, 8
    x0, y0 = grid_r.left + 14, grid_r.top + 14
    for i, ent in enumerate(menu.legends[:36]):
        r_i, c_i = divmod(i, cols)
        rr = pg.Rect(x0 + c_i * (cw + gx), y0 + r_i * (ch + gy), cw, ch)
        hov = rr.collidepoint(mouse_pos)
        sel = (i == legend_cursor) or hov
        UI.panel(surf, rr, alpha=230 if sel else 165, radius=6, edge=UI.GOLD if sel else (50, 56, 72))
        menu.hits.add(rr, "career_legend_pick", i, priority=3)
        thumb = menu._card_scaled(ent["id"], (cw - 8, ch - 24))
        if thumb is not None:
            surf.blit(thumb, thumb.get_rect(midtop=(rr.centerx, rr.top + 3)))
        nm_up, npx = str(ent["name"]).upper(), 10           # whole name, smaller if it must (WRC3)
        while npx > 7 and UI.text_w(nm_up, npx, "ExtraBold") > rr.w - 10:
            npx -= 1
        UI.text(surf, rr.centerx, rr.bottom - 11, UI.fit(nm_up, npx, "ExtraBold", rr.w - 8), npx,
                UI.GOLD if sel else UI.WHITE, "ExtraBold", anchor="center", shadow=False)

    # Right: Selected Legend Showcase & Start Button
    side_r = UI.panel(surf, pg.Rect(846, 86, 406, 560), alpha=215, radius=10, edge=UI.GOLD)
    hero = menu._hero(sel_id, 310)
    if hero is not None:
        surf.blit(hero, hero.get_rect(midbottom=(side_r.centerx, side_r.top + 332)))
    UI.text(surf, side_r.centerx, side_r.top + 346, str(sel_ent["name"]).upper(), 22, UI.WHITE, "ExtraBold", anchor="center")
    UI.text(surf, side_r.centerx, side_r.top + 374, f"FINISHER: {str(sel_ent['finisher']).upper()}", 12, UI.GOLD, "Bold", anchor="center", shadow=False)
    UI.text(surf, side_r.centerx, side_r.top + 396, f"STYLE: {str(sel_ent.get('ai_style', 'powerhouse')).upper()}  •  TYPE: {str(sel_ent.get('finisher_type', 'impact')).upper()}", 11, UI.MUTED, "SemiBold", anchor="center", shadow=False)

    dr = pg.Rect(side_r.left + 24, side_r.bottom - 126, side_r.w - 48, 36)
    draw_pill_button(surf, pg, UI, dr, f"DIFFICULTY:  {diff_lbl}  (CLICK / D)", hovered=dr.collidepoint(mouse_pos), accent=(58, 76, 118), text_size=12)
    menu.hits.add(dr, "career_legend_diff", None, priority=5)

    go_r = pg.Rect(side_r.left + 24, side_r.bottom - 74, side_r.w - 48, 48)
    draw_pill_button(surf, pg, UI, go_r, "START LEGEND CAREER  >", hovered=go_r.collidepoint(mouse_pos), accent=(36, 146, 76), text_size=14)
    menu.hits.add(go_r, "career_legend_confirm", None, priority=6)
    UI.controller_footer(surf, [("ARROWS", "Browse 36 Legends"), ("D", "Difficulty"), ("ENTER / A", "Start Career"), ("ESC / B", "Back")])


def draw_career_hub(menu, surf, t: float, st: C3.CareerState, tab_idx: int, sub_cursor: int, mouse_pos=(-1, -1)) -> None:
    """5-Tab Broadcast Studio Career Hub."""
    pg, UI = menu.pg, menu.UI
    menu.hits.clear()
    menu.mouse_pos = mouse_pos
    sinfo = st.show_info()
    UI.stage_backdrop(surf, "", brand_logo=None, accent=UI.GOLD if sinfo["is_ppv"] else UI.CRIMSON, is_ppv=sinfo["is_ppv"])

    # Top Header Strip
    m_nm = FED.MONTH_NAMES[(st.month - 1) % 12]
    # The band only: the name sat under the < SLOTS button and the calendar line under the resource
    # badges (WRC3). Name and calendar now stack to the right of the button.
    UI.header(surf, "", "")
    UI.text(surf, 128, 20, f"{st.player_name}  •  OVR {st.ovr}".upper(), 22, UI.WHITE, "ExtraBold", anchor="midleft")
    UI.text(surf, 128, 43, f"YEAR {st.year}  •  {m_nm} WEEK {st.week}  •  {sinfo['name']}".upper(), 12, UI.GOLD,
            "SemiBold", anchor="midleft", shadow=False)

    back_r = pg.Rect(20, 16, 94, 28)
    draw_pill_button(surf, pg, UI, back_r, "< SLOTS", hovered=back_r.collidepoint(mouse_pos), accent=(62, 68, 86), text_size=11)
    menu.hits.add(back_r, "career_to_slots", None, priority=7)

    # Top-right Resource Badges (Cash, SP, Overness, Record)
    rx = 1260
    for txt, col in (
        (f"REC {st.wins}-{st.losses}", (58, 68, 92)),
        (f"OV {st.overness}", (142, 46, 62)),
        (f"{st.sp} SP", (38, 128, 84)),
        (f"${st.cash:,}", (178, 128, 22)),
    ):
        UI.tag(surf, rx, 29, txt, col, 11, anchor="midright")
        rx -= 98 if "$" not in txt else 112

    # 5 Navigation Tabs (LT / RT or Click)
    tx, ty = 28, 68
    tw = (1224 - 11 * (len(CAREER_TABS) - 1)) // len(CAREER_TABS)
    for i, (t_lbl, t_tip) in enumerate(CAREER_TABS):
        tr = pg.Rect(tx + i * (tw + 11), ty, tw, 34)
        hov = tr.collidepoint(mouse_pos)
        active = (i == tab_idx)
        draw_pill_button(surf, pg, UI, tr, t_lbl, hovered=(active or hov),
                         accent=UI.CRIMSON if active else (40, 48, 66), text_size=12)
        menu.hits.add(tr, "career_tab", i, priority=6, tooltip=t_tip)

    body_y = 112
    if tab_idx == 0:
        _draw_tab_next_show(menu, surf, t, st, sub_cursor, body_y, mouse_pos)
    elif tab_idx == 1:
        _draw_tab_gym(menu, surf, t, st, sub_cursor, body_y, mouse_pos)
    elif tab_idx == 2:
        _draw_tab_rankings(menu, surf, t, st, body_y, mouse_pos)
    elif tab_idx == 3:
        _draw_tab_calendar(menu, surf, t, st, body_y, mouse_pos)
    elif tab_idx == 4:
        _draw_tab_hof(menu, surf, t, st, body_y, mouse_pos)
    else:
        _draw_tab_story(menu, surf, t, st, body_y, mouse_pos)

    UI.controller_footer(surf, [("LT / RT / TAB", "Switch Hub Tab"), ("ENTER / A", "Play / Select"), ("ESC / B", "Save Slots")])


def _draw_tab_next_show(menu, surf, t: float, st: C3.CareerState, sub_cursor: int, y0: int, mouse_pos) -> None:
    pg, UI = menu.pg, menu.UI
    card = st.next_match or C3.generate_next_match(st)

    # LEFT COLUMN: Superstar Card + Alignment + Fatigue/Wear + Belts
    lr = UI.panel(surf, pg.Rect(28, y0, 310, 548), alpha=215, radius=10, edge=UI.GOLD if st.titles_held() else (74, 84, 108))
    hero = menu._hero(_hero_id_for(st), 268)
    if hero is not None:
        surf.blit(hero, hero.get_rect(midbottom=(lr.centerx, lr.top + 278)))
    tier_n, tier_lbl = st.division_tier
    UI.tag(surf, lr.centerx, lr.top + 18, f"TIER {tier_n}: {tier_lbl}", UI.CRIMSON, 10, anchor="center")
    UI.text(surf, lr.centerx, lr.top + 292, st.player_name[:20], 18, UI.WHITE, "ExtraBold", anchor="center")
    UI.text(surf, lr.centerx, lr.top + 314, f"{st.alignment_label} ({st.alignment:+d})", 11, (112, 206, 255) if st.alignment >= 0 else (255, 118, 118), "Bold", anchor="center", shadow=False)

    titles = st.titles_held()
    t_str = "  •  ".join(FED.TITLE_DEFS[x]["short"] for x in titles) if titles else "NO CHAMPIONSHIP HELD"
    UI.text(surf, lr.centerx, lr.top + 338, t_str[:34], 11, UI.GOLD if titles else UI.MUTED, "ExtraBold", anchor="center", shadow=False)
    if st.mitb_holder:
        UI.tag(surf, lr.centerx, lr.top + 362, "MR. MONEY IN THE BANK", (184, 140, 22), 11, anchor="center")
    elif st.royal_rumble_winner_year == st.year:
        UI.tag(surf, lr.centerx, lr.top + 362, "ROYAL RUMBLE WINNER", (184, 140, 22), 11, anchor="center")

    # Health / Fatigue & Manager summary
    by = lr.top + 392
    for lbl, val, col in (
        ("FATIGUE", st.fatigue, (230, 82, 72) if st.fatigue >= 50 else (84, 198, 128)),
        ("HEAD WEAR", st.wear_head, (230, 168, 62)),
        ("TORSO WEAR", st.wear_torso, (230, 168, 62)),
        ("LEGS WEAR", st.wear_legs, (230, 168, 62)),
    ):
        UI.text(surf, lr.left + 16, by, lbl, 10, UI.MUTED, "Bold", shadow=False)
        br = pg.Rect(lr.left + 106, by + 3, 152, 9)
        pg.draw.rect(surf, (24, 30, 44), br, border_radius=4)
        pg.draw.rect(surf, col, pg.Rect(br.left, br.top, int(br.w * min(100.0, val) / 100.0), br.h), border_radius=4)
        UI.text(surf, br.right + 8, by - 1, f"{int(val)}%", 10, UI.WHITE, "Bold", shadow=False)
        by += 21

    mgr_nm = C3.MANAGERS_BY_ID.get(st.manager_id, {}).get("name", "SOLO")
    UI.text(surf, lr.left + 16, lr.bottom - 52, f"MANAGER: {mgr_nm}", 11, UI.GOLD, "Bold", shadow=False)
    UI.text(surf, lr.left + 16, lr.bottom - 32, f"FINISHER: {st.finisher[:24]}", 11, (170, 218, 255), "Bold", shadow=False)

    # CENTER COLUMN: Next Match Card + Objectives + Enter Ring / Quick Sim / Cash-In
    cr = UI.panel(surf, pg.Rect(354, y0, 524, 548), alpha=215, radius=10, edge=UI.GOLD if card.is_ppv else UI.CRIMSON)
    UI.tag(surf, cr.left + 18, cr.top + 22, "PAY-PER-VIEW MAIN EVENT" if card.is_ppv else "WEEKLY TELEVISION BOUT",
           (184, 132, 20) if card.is_ppv else UI.CRIMSON, 11, anchor="midleft")
    UI.tag(surf, cr.right - 18, cr.top + 22, FED.MODE_LABELS.get(card.mode, card.mode.upper()), (52, 94, 174), 11, anchor="midright")
    lbl_px = 16                                  # whole label, smaller if it must (WRC3: was cut at 42)
    while lbl_px > 12 and UI.text_w(card.label, lbl_px, "ExtraBold") > cr.w - 36:
        lbl_px -= 1
    UI.text(surf, cr.centerx, cr.top + 54, UI.fit(card.label, lbl_px, "ExtraBold", cr.w - 36), lbl_px, UI.GOLD, "ExtraBold", anchor="center")

    # Opponent Hero Preview
    opp_hero = menu._hero(card.opponent_id, 185)
    if opp_hero is not None:
        surf.blit(opp_hero, opp_hero.get_rect(midbottom=(cr.centerx, cr.top + 256)))
    opp_nm = menu._name(card.opponent_id)[0]
    vs_txt = f"{st.player_name}  VS  {opp_nm}"
    if card.mode == "tag" and card.partner_id and card.opp_partner_id:
        vs_txt = f"TAG: {st.player_name[:12]} & {menu._name(card.partner_id)[0][:10]} VS {opp_nm[:10]}"
    elif card.mode == "rumble":
        vs_txt = "20-MAN ROYAL RUMBLE  •  EVERY MAN FOR HIMSELF!"
    UI.text(surf, cr.centerx, cr.top + 270, vs_txt[:46], 15, UI.WHITE, "ExtraBold", anchor="center")
    if card.rivalry_heat > 0:
        UI.text(surf, cr.centerx, cr.top + 294, f"RIVALRY HEAT: {card.rivalry_heat}/100  •  STAKES HIGH!", 12, (255, 126, 98), "Bold", anchor="center", shadow=False)

    # Live Match Objectives Box
    ob_r = UI.panel(surf, pg.Rect(cr.left + 18, cr.top + 318, cr.w - 36, 114), alpha=180, radius=8, edge=(64, 76, 102))
    UI.text(surf, ob_r.left + 12, ob_r.top + 8, "LIVE MATCH OBJECTIVES (BONUS SP & PURSE)", 11, UI.GOLD, "ExtraBold", shadow=False)
    oy = ob_r.top + 32
    for o in card.objectives[:3]:
        tag_c = (42, 138, 82) if o.primary else (52, 82, 138)
        UI.tag(surf, ob_r.left + 14, oy + 7, "MAIN" if o.primary else "BONUS", tag_c, 9, anchor="midleft")
        UI.text(surf, ob_r.left + 72, oy, o.label[:30], 12, UI.WHITE, "Bold", shadow=False)
        UI.text(surf, ob_r.right - 12, oy, f"+{o.reward_sp} SP  +${o.reward_cash}", 11, UI.GOLD, "ExtraBold", anchor="topright", shadow=False)
        oy += 26

    # Action Buttons
    play_r = pg.Rect(cr.left + 18, cr.bottom - 102, cr.w - 36, 46)
    draw_pill_button(surf, pg, UI, play_r, "ENTER RING  •  PLAY MATCH LIVE  >", hovered=play_r.collidepoint(mouse_pos), accent=(36, 152, 78), text_size=15)
    menu.hits.add(play_r, "career_play_match", None, priority=6)

    if not card.is_ppv:
        sim_r = pg.Rect(cr.left + 18, cr.bottom - 46, (cr.w - 46) // 2 if st.mitb_holder else (cr.w - 36), 34)
        draw_pill_button(surf, pg, UI, sim_r, "QUICK-SIM TV MATCH", hovered=sim_r.collidepoint(mouse_pos), accent=(62, 76, 112), text_size=12)
        menu.hits.add(sim_r, "career_quick_sim", None, priority=5)
        if st.mitb_holder:
            ci_r = pg.Rect(sim_r.right + 10, cr.bottom - 46, (cr.w - 46) // 2, 34)
            draw_pill_button(surf, pg, UI, ci_r, "CASH IN MITB BRIEFCASE!", hovered=ci_r.collidepoint(mouse_pos), accent=(184, 132, 20), text_size=11)
            menu.hits.add(ci_r, "career_mitb_cashin", None, priority=5)
    elif st.mitb_holder and not card.is_cash_in and not st.holds_title("world"):
        ci_r = pg.Rect(cr.left + 18, cr.bottom - 46, cr.w - 36, 34)
        draw_pill_button(surf, pg, UI, ci_r, "CASH IN MONEY IN THE BANK FOR WORLD TITLE!", hovered=ci_r.collidepoint(mouse_pos), accent=(184, 132, 20), text_size=12)
        menu.hits.add(ci_r, "career_mitb_cashin", None, priority=5)
    else:
        UI.text(surf, cr.centerx, cr.bottom - 30, "PPV MAIN EVENT — STEP INTO THE RING LIVE!", 12, UI.GOLD, "Bold", anchor="center", shadow=False)

    # RIGHT COLUMN: Weekly Backstage & 3D Promo Actions (1 per week)
    rr = UI.panel(surf, pg.Rect(894, y0, 358, 548), alpha=215, radius=10, edge=(74, 84, 108))
    status_txt = "USED THIS WEEK" if st.weekly_action_used else "CHOOSE 1 BEFORE SHOW"
    UI.text(surf, rr.left + 16, rr.top + 14, "WEEKLY BACKSTAGE ACTION", 14, UI.GOLD, "ExtraBold")
    UI.tag(surf, rr.right - 14, rr.top + 22, status_txt, (88, 92, 104) if st.weekly_action_used else (42, 138, 82), 10, anchor="midright")

    ay = rr.top + 48
    for idx, act in enumerate(C3.WEEKLY_ACTIONS):
        ar = pg.Rect(rr.left + 14, ay, rr.w - 28, 56)
        hov = ar.collidepoint(mouse_pos) and not st.weekly_action_used
        used_this = (st.weekly_action_used and st.weekly_action_id == act["id"])
        edge_c = UI.GOLD if (hov or used_this) else (48, 56, 74)
        UI.panel(surf, ar, alpha=210 if (hov or used_this) else (120 if st.weekly_action_used else 175), radius=7, edge=edge_c)
        if not st.weekly_action_used:
            menu.hits.add(ar, "career_weekly_action", act["id"], priority=5)
        cost_s = f"  (${act['cost']:,})" if act["cost"] > 0 else ""
        UI.text(surf, ar.left + 12, ar.top + 8, f"{act['label']}{cost_s}", 12, UI.GOLD if used_this else (UI.WHITE if not st.weekly_action_used else UI.MUTED), "ExtraBold", shadow=False)
        UI.text(surf, ar.left + 12, ar.top + 30, UI.fit(act["desc"], 10, "SemiBold", ar.w - 24), 10, UI.MUTED, "SemiBold", shadow=False)
        ay += 61


def _draw_tab_gym(menu, surf, t: float, st: C3.CareerState, sub_cursor: int, y0: int, mouse_pos) -> None:
    pg, UI = menu.pg, menu.UI

    # LEFT: 7-Attribute Training Gym
    lr = UI.panel(surf, pg.Rect(28, y0, 412, 548), alpha=215, radius=10, edge=UI.GOLD)
    UI.text(surf, lr.left + 16, lr.top + 14, f"TRAINING GYM  •  OVR {st.ovr}", 16, UI.GOLD, "ExtraBold")
    UI.text(surf, lr.left + 16, lr.top + 38, f"AVAILABLE:  {st.sp} SP   •   ${st.cash:,}", 12, (112, 232, 152), "Bold", shadow=False)

    ay = lr.top + 68
    for k in C3.ATTR_NAMES:
        val = int(st.attrs[k])
        sp_c, cash_c = st.upgrade_cost(k)
        can = (val < 99 and st.sp >= sp_c and st.cash >= cash_c)
        row = pg.Rect(lr.left + 14, ay, lr.w - 28, 58)
        UI.panel(surf, row, alpha=175, radius=7, edge=(58, 68, 90))
        UI.text(surf, row.left + 12, row.top + 8, f"{C3.ATTR_LABELS[k]}:  {val}", 13, UI.WHITE, "ExtraBold", shadow=False)
        br = pg.Rect(row.left + 12, row.top + 34, 212, 11)
        pg.draw.rect(surf, (24, 30, 44), br, border_radius=4)
        pg.draw.rect(surf, UI.GOLD if val >= 88 else UI.BLUE, pg.Rect(br.left, br.top, int(br.w * val / 99.0), br.h), border_radius=4)
        ub = pg.Rect(row.right - 144, row.top + 12, 132, 34)
        lbl = "MAXED (99)" if val >= 99 else f"+2 ({sp_c}SP ${cash_c})"
        draw_pill_button(surf, pg, UI, ub, lbl, hovered=(can and ub.collidepoint(mouse_pos)),
                         accent=(36, 146, 76) if can else (54, 58, 70), text_size=10)
        if can:
            menu.hits.add(ub, "career_upgrade_attr", k, priority=5)
        ay += 66

    # CENTER: 8 Career Perks (3 Equip Slots)
    cr = UI.panel(surf, pg.Rect(456, y0, 412, 548), alpha=215, radius=10, edge=(74, 84, 108))
    UI.text(surf, cr.left + 16, cr.top + 14, f"CAREER PERKS ({len(st.equipped_perks)}/{C3.MAX_EQUIPPED_PERKS} EQUIPPED)", 14, UI.GOLD, "ExtraBold")
    py = cr.top + 46
    for p in C3.CAREER_PERKS:
        pid = p["id"]
        eq = pid in st.equipped_perks
        un = pid in st.unlocked_perks
        pr = pg.Rect(cr.left + 12, py, cr.w - 24, 58)
        hov = pr.collidepoint(mouse_pos)
        UI.panel(surf, pr, alpha=215 if (eq or hov) else 160, radius=7, edge=UI.GOLD if eq else ((56, 146, 86) if un else (52, 58, 76)))
        menu.hits.add(pr, "career_toggle_perk", pid, priority=5)
        st_lbl = "EQUIPPED" if eq else ("EQUIP" if un else f"${p['cost']:,} • OV{p['ov_req']}")
        UI.text(surf, pr.left + 10, pr.top + 7, p["name"], 12, UI.GOLD if eq else UI.WHITE, "ExtraBold", shadow=False)
        UI.tag(surf, pr.right - 8, pr.top + 14, st_lbl, (36, 146, 76) if eq else ((52, 86, 146) if un else (74, 62, 52)), 9, anchor="midright")
        UI.text(surf, pr.left + 10, pr.top + 30, UI.fit(p["desc"], 10, "SemiBold", pr.w - 20), 10, UI.MUTED, "SemiBold", shadow=False)
        py += 61

    # RIGHT: Ringside Managers + 36-Finisher Selector
    rr = UI.panel(surf, pg.Rect(884, y0, 368, 548), alpha=215, radius=10, edge=(74, 84, 108))
    UI.text(surf, rr.left + 16, rr.top + 14, "RINGSIDE MANAGERS", 14, UI.GOLD, "ExtraBold")
    my = rr.top + 44
    for m in C3.CAREER_MANAGERS:
        mid = m["id"]
        active = (st.manager_id == mid)
        un = mid in st.unlocked_managers
        mr = pg.Rect(rr.left + 12, my, rr.w - 24, 56)
        hov = mr.collidepoint(mouse_pos)
        UI.panel(surf, mr, alpha=215 if (active or hov) else 155, radius=7, edge=UI.GOLD if active else (52, 58, 76))
        menu.hits.add(mr, "career_hire_manager", mid, priority=5)
        mlbl = "ACTIVE" if active else ("SELECT" if un else f"${m['cost']:,} • OV{m['ov_req']}")
        UI.text(surf, mr.left + 10, mr.top + 7, m["name"], 11, UI.GOLD if active else UI.WHITE, "ExtraBold", shadow=False)
        UI.tag(surf, mr.right - 8, mr.top + 14, mlbl, (36, 146, 76) if active else (62, 72, 98), 9, anchor="midright")
        UI.text(surf, mr.left + 10, mr.top + 29, UI.fit(m["perk"], 10, "SemiBold", mr.w - 20), 10, UI.MUTED, "SemiBold", shadow=False)
        my += 60

    # Finisher Mastery Box at bottom-right
    fb = UI.panel(surf, pg.Rect(rr.left + 12, rr.bottom - 122, rr.w - 24, 108), alpha=190, radius=8, edge=UI.CRIMSON)
    UI.text(surf, fb.left + 12, fb.top + 10, "SIGNATURE FINISHER (ALL 36 AVAILABLE)", 11, UI.GOLD, "ExtraBold", shadow=False)
    UI.text(surf, fb.centerx, fb.top + 42, st.finisher[:26], 16, UI.WHITE, "ExtraBold", anchor="center")
    p_btn = pg.Rect(fb.left + 14, fb.bottom - 40, 148, 30)
    n_btn = pg.Rect(fb.right - 162, fb.bottom - 40, 148, 30)
    draw_pill_button(surf, pg, UI, p_btn, "< PREV FINISHER", hovered=p_btn.collidepoint(mouse_pos), accent=(62, 72, 98), text_size=10)
    draw_pill_button(surf, pg, UI, n_btn, "NEXT FINISHER >", hovered=n_btn.collidepoint(mouse_pos), accent=(62, 72, 98), text_size=10)
    menu.hits.add(p_btn, "career_cycle_finisher", -1, priority=5)
    menu.hits.add(n_btn, "career_cycle_finisher", +1, priority=5)


def _draw_tab_rankings(menu, surf, t: float, st: C3.CareerState, y0: int, mouse_pos) -> None:
    pg, UI = menu.pg, menu.UI
    divs = (
        ("world", "WORLD HEAVYWEIGHT TITLE", UI.GOLD),
        ("ic",    "INTERCONTINENTAL TITLE",  (112, 194, 255)),
        ("tag",   "WORLD TAG TEAM TITLES",   (112, 232, 152)),
    )
    cw, gap = 398, 15
    x0 = 28
    for idx, (div, title_lbl, acc) in enumerate(divs):
        dr = UI.panel(surf, pg.Rect(x0 + idx * (cw + gap), y0, cw, 548), alpha=215, radius=10, edge=acc)
        UI.text(surf, dr.centerx, dr.top + 18, title_lbl, 14, acc, "ExtraBold", anchor="center")

        ch = st.champions.get(div)
        if div == "tag" and isinstance(ch, list):
            ch_txt = " & ".join(menu._name(x)[0][:12] for x in ch[:2])
        else:
            ch_txt = menu._name(str(ch))[0] if str(ch) != st.player_id else st.player_name
        UI.panel(surf, pg.Rect(dr.left + 14, dr.top + 42, dr.w - 28, 52), alpha=220, radius=7, edge=UI.GOLD)
        UI.text(surf, dr.centerx, dr.top + 54, "CURRENT CHAMPION", 10, UI.GOLD, "ExtraBold", anchor="center", shadow=False)
        UI.text(surf, dr.centerx, dr.top + 74, ch_txt[:28], 14, UI.WHITE, "ExtraBold", anchor="center")

        # Top 10 list
        ry = dr.top + 106
        rlist = st.rankings.get(div, [])[:10]
        for rk, rid in enumerate(rlist, 1):
            is_me = (rid == st.player_id)
            nm = st.player_name if is_me else menu._name(rid)[0]
            rr = pg.Rect(dr.left + 14, ry, dr.w - 28, 34)
            UI.panel(surf, rr, alpha=225 if is_me else 150, radius=5, edge=UI.GOLD if is_me else (48, 54, 70))
            UI.text(surf, rr.left + 12, rr.top + 8, f"#{rk:2d}  {nm[:22]}", 12, UI.GOLD if is_me else UI.WHITE, "ExtraBold" if is_me else "Bold", shadow=False)
            if is_me:
                UI.tag(surf, rr.right - 8, rr.centery, "YOU", UI.CRIMSON, 9, anchor="midright")
            ry += 38

        # Challenge / Defend Button
        my_rk = st.rank_in(div)
        can_ch = st.holds_title(div) or (div == "tag") or (my_rk <= 3)
        btn_r = pg.Rect(dr.left + 14, dr.bottom - 48, dr.w - 28, 36)
        blbl = "BOOK TITLE DEFENSE" if st.holds_title(div) else ("CHALLENGE CHAMPION!" if can_ch else f"REACH TOP 3 TO CHALLENGE (#{my_rk})")
        draw_pill_button(surf, pg, UI, btn_r, blbl, hovered=(can_ch and btn_r.collidepoint(mouse_pos)),
                         accent=(36, 146, 76) if can_ch else (54, 58, 70), text_size=11)
        if can_ch:
            menu.hits.add(btn_r, "career_challenge_title", div, priority=5)


def _draw_tab_calendar(menu, surf, t: float, st: C3.CareerState, y0: int, mouse_pos) -> None:
    pg, UI = menu.pg, menu.UI

    # Left: WWE-2K17-style 12-Month PPV Calendar Grid (3 rows x 4 cols)
    lr = UI.panel(surf, pg.Rect(28, y0, 796, 548), alpha=215, radius=10, edge=UI.GOLD)
    UI.text(surf, lr.left + 18, lr.top + 14, f"YEAR {st.year}  •  12-MONTH PAY-PER-VIEW CALENDAR", 15, UI.GOLD, "ExtraBold")
    cw, ch, gx, gy = 182, 152, 10, 12
    x0, cy0 = lr.left + 16, lr.top + 48
    for i, ppv in enumerate(FED.PPV_CALENDAR):
        r_i, c_i = divmod(i, 4)
        mr = pg.Rect(x0 + c_i * (cw + gx), cy0 + r_i * (ch + gy), cw, ch)
        cur = (ppv["month"] == st.month)
        past = (ppv["month"] < st.month)
        UI.panel(surf, mr, alpha=235 if cur else (130 if past else 175), radius=7, edge=UI.GOLD if cur else (54, 64, 86))
        UI.text(surf, mr.left + 10, mr.top + 8, FED.MONTH_NAMES[i], 11, UI.GOLD if cur else UI.MUTED, "ExtraBold", shadow=False)
        if cur:
            UI.tag(surf, mr.right - 8, mr.top + 14, f"WK {st.week}/4", UI.CRIMSON, 9, anchor="midright")
        UI.text(surf, mr.left + 10, mr.top + 36, UI.fit(ppv["name"], 13, "ExtraBold", mr.w - 20), 13, UI.WHITE, "ExtraBold")
        UI.text(surf, mr.left + 10, mr.top + 60, f"ARENA: {ppv['ring'].upper()}", 10, (158, 206, 255), "Bold", shadow=False)
        # 4 mini week dots (W1 W2 W3 PPV)
        for wk in range(1, 5):
            wx = mr.left + 10 + (wk - 1) * 41
            wr = pg.Rect(wx, mr.bottom - 34, 36, 22)
            done = past or (cur and wk < st.week)
            now_w = (cur and wk == st.week)
            col = UI.CRIMSON if now_w else ((38, 128, 76) if done else ((148, 102, 22) if wk == 4 else (36, 42, 58)))
            pg.draw.rect(surf, col, wr, border_radius=4)
            UI.text(surf, wr.centerx, wr.centery, "PPV" if wk == 4 else f"W{wk}", 9, UI.WHITE, "ExtraBold", anchor="center", shadow=False)

    # Right: Active Rivalry + Federation News Wire
    rr = UI.panel(surf, pg.Rect(840, y0, 412, 548), alpha=215, radius=10, edge=UI.CRIMSON)
    UI.text(surf, rr.left + 16, rr.top + 14, "ACTIVE RIVALRY", 14, UI.GOLD, "ExtraBold")
    riv_box = UI.panel(surf, pg.Rect(rr.left + 14, rr.top + 42, rr.w - 28, 118), alpha=185, radius=8, edge=(84, 52, 60))
    if st.rivalry is not None:
        rnm = menu._name(st.rivalry.rival_id)[0]
        UI.text(surf, riv_box.left + 14, riv_box.top + 12, f"RIVAL: {rnm}", 15, UI.WHITE, "ExtraBold")
        UI.text(surf, riv_box.left + 14, riv_box.top + 38, f"{st.rivalry.intensity()}  •  {st.rivalry.reason}", 11, UI.GOLD, "Bold", shadow=False)
        hb = pg.Rect(riv_box.left + 14, riv_box.top + 68, riv_box.w - 28, 14)
        pg.draw.rect(surf, (24, 28, 42), hb, border_radius=5)
        pg.draw.rect(surf, UI.CRIMSON, pg.Rect(hb.left, hb.top, int(hb.w * st.rivalry.heat / 100.0), hb.h), border_radius=5)
        UI.text(surf, riv_box.left + 14, riv_box.top + 90, f"HEAT: {st.rivalry.heat}/100  •  WEEK {st.rivalry.weeks_active} OF FEUD", 11, UI.MUTED, "SemiBold", shadow=False)
    else:
        UI.text(surf, riv_box.centerx, riv_box.centery - 10, "NO ACTIVE FEUD", 14, UI.MUTED, "ExtraBold", anchor="center", shadow=False)
        UI.text(surf, riv_box.centerx, riv_box.centery + 14, "Cut a Call-Out Promo or Ambush to spark one!", 11, UI.MUTED, "SemiBold", anchor="center", shadow=False)

    UI.text(surf, rr.left + 16, rr.top + 176, "CAREER NEWS WIRE", 14, UI.GOLD, "ExtraBold")
    ny = rr.top + 206
    for item in st.news_wire[:12]:
        UI.text(surf, rr.left + 16, ny, UI.fit(item, 10, "SemiBold", rr.w - 32), 10, UI.WHITE, "SemiBold", shadow=False)
        ny += 27


def _draw_tab_hof(menu, surf, t: float, st: C3.CareerState, y0: int, mouse_pos) -> None:
    pg, UI = menu.pg, menu.UI

    # Left: 10 Permanent Career Milestones
    lr = UI.panel(surf, pg.Rect(28, y0, 740, 548), alpha=215, radius=10, edge=UI.GOLD)
    UI.text(surf, lr.left + 18, lr.top + 14, f"HALL OF FAME MILESTONES ({len(st.milestones)}/10  •  NEED {C3.HOF_REQUIRED_COUNT} TO INDUCT)", 14, UI.GOLD, "ExtraBold")
    my = lr.top + 48
    for idx, m in enumerate(C3.HOF_MILESTONES):
        done = m["id"] in st.milestones
        col_i = idx % 2
        row_i = idx // 2
        mr = pg.Rect(lr.left + 16 + col_i * 358, my + row_i * 84, 346, 74)
        UI.panel(surf, mr, alpha=220 if done else 145, radius=7, edge=UI.GOLD if done else (52, 58, 76))
        UI.tag(surf, mr.right - 10, mr.top + 16, "DONE" if done else "LOCKED", (36, 146, 76) if done else (66, 70, 84), 9, anchor="midright")
        UI.text(surf, mr.left + 12, mr.top + 10, m["label"], 12, UI.GOLD if done else UI.WHITE, "ExtraBold", shadow=False)
        UI.text(surf, mr.left + 12, mr.top + 36, UI.fit(m["desc"], 10, "SemiBold", mr.w - 24), 10, UI.MUTED, "SemiBold", shadow=False)

    ind_r = pg.Rect(lr.left + 16, lr.bottom - 56, lr.w - 32, 42)
    can_ind = st.can_induct_hof()
    lbl = "HALL OF FAME IMMORTAL!" if st.hof_inducted else ("INDUCT INTO EMPIRE HALL OF FAME!!" if can_ind else f"UNLOCK {C3.HOF_REQUIRED_COUNT - len(st.milestones)} MORE MILESTONES TO INDUCT")
    draw_pill_button(surf, pg, UI, ind_r, lbl, hovered=(can_ind and ind_r.collidepoint(mouse_pos)),
                     accent=(184, 132, 20) if (can_ind or st.hof_inducted) else (54, 58, 70), text_size=13)
    if can_ind:
        menu.hits.add(ind_r, "career_induct_hof", None, priority=6)

    # Right: Career Stats + Permanent Hall of Fame Plaques
    rr = UI.panel(surf, pg.Rect(784, y0, 468, 548), alpha=215, radius=10, edge=(74, 84, 108))
    avg_s = (st.stars_sum / max(1, st.matches_played))
    UI.text(surf, rr.left + 16, rr.top + 14, "CAREER LEGACY STATS", 14, UI.GOLD, "ExtraBold")
    stats = (
        f"RECORD: {st.wins}W - {st.losses}L   •   BEST STREAK: {st.best_streak}",
        f"AVG RATING: {avg_s:.2f} / 5   •   BEST MATCH: {st.best_stars:.2f} / 5",
        f"TITLE DEFENSES: {st.title_defenses_total}   •   FINISHERS HIT: {st.finishers_hit_total}",
        f"CAREER LENGTH: YEAR {st.year}, MONTH {st.month} ({st.matches_played} BOUTS)",
    )
    sy = rr.top + 44
    for sline in stats:
        UI.text(surf, rr.left + 16, sy, sline, 11, UI.WHITE, "Bold", shadow=False)
        sy += 24

    UI.text(surf, rr.left + 16, rr.top + 158, "PERMANENT HALL OF FAME PLAQUES", 14, UI.GOLD, "ExtraBold")
    plaques = C3.load_hall_of_fame()
    py = rr.top + 190
    if not plaques:
        UI.text(surf, rr.left + 16, py, "No Hall of Famers inducted yet — make history!", 11, UI.MUTED, "SemiBold", shadow=False)
    for pl in plaques[:5]:
        pr = pg.Rect(rr.left + 14, py, rr.w - 28, 60)
        UI.panel(surf, pr, alpha=190, radius=7, edge=UI.GOLD)
        UI.text(surf, pr.left + 12, pr.top + 8, f"{pl.get('player_name', 'LEGEND')}  (OVR {pl.get('ovr', 90)})", 13, UI.GOLD, "ExtraBold", shadow=False)
        UI.text(surf, pr.left + 12, pr.top + 32, f"REC {pl.get('record', '0-0')}  •  BEST {pl.get('best_stars', 0)} STARS  •  {pl.get('title_defenses', 0)} DEFENSES", 10, UI.WHITE, "SemiBold", shadow=False)
        py += 68


def draw_career_dilemma(menu, surf, t: float, st: C3.CareerState, mouse_pos=(-1, -1)) -> None:
    """Dramatic Backstage Branching Dilemma Modal."""
    pg, UI = menu.pg, menu.UI
    menu.hits.clear()
    menu.mouse_pos = mouse_pos
    dil = st.pending_dilemma or {}
    UI.stage_backdrop(surf, "", brand_logo=None, accent=UI.CRIMSON, is_ppv=False)
    box = UI.panel(surf, pg.Rect(220, 140, 840, 440), alpha=238, radius=12, edge=UI.GOLD, top_rule=UI.CRIMSON)
    UI.tag(surf, box.centerx, box.top + 28, "BACKSTAGE STORYLINE DECISION", UI.CRIMSON, 12, anchor="center")
    UI.text(surf, box.centerx, box.top + 72, str(dil.get("title", "BACKSTAGE EVENT")), 20, UI.GOLD, "ExtraBold", anchor="center")

    # Word-wrap body text neatly
    body = str(dil.get("body", ""))
    words, lines, cur = body.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > 68:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    by = box.top + 118
    for ln in lines[:4]:
        UI.text(surf, box.centerx, by, ln, 14, UI.WHITE, "SemiBold", anchor="center", shadow=False)
        by += 26

    cy = box.top + 244
    for idx, ch in enumerate(dil.get("choices") or []):
        cr = pg.Rect(box.left + 36, cy, box.w - 72, 62)
        hov = cr.collidepoint(mouse_pos)
        draw_pill_button(surf, pg, UI, cr, f"{idx + 1}.  {ch['label']}", hovered=hov,
                         accent=(168, 44, 52) if idx == 0 else (42, 102, 168), text_size=13)
        menu.hits.add(cr, "career_dilemma_choice", idx, priority=6)
        cy += 82


def draw_career_recap(menu, surf, t: float, st: C3.CareerState, recap: C3.CareerRecap, mouse_pos=(-1, -1)) -> None:
    """Post-Match Career Recap Screen (Star Rating, Objectives, SP/Cash/Overness, Title & HOF updates)."""
    pg, UI = menu.pg, menu.UI
    menu.hits.clear()
    menu.mouse_pos = mouse_pos
    UI.stage_backdrop(surf, "", brand_logo=None, accent=UI.GOLD if recap.won else UI.CRIMSON, is_ppv=False)
    box = UI.panel(surf, pg.Rect(210, 68, 860, 584), alpha=238, radius=12, edge=UI.GOLD if recap.won else UI.CRIMSON)

    banner_txt = f"VICTORY AT {recap.show_name}!" if recap.won else f"DEFEAT AT {recap.show_name}"
    UI.text(surf, box.centerx, box.top + 32, banner_txt[:46], 24, UI.GOLD if recap.won else (255, 110, 110), "ExtraBold", anchor="center")
    UI.text(surf, box.centerx, box.top + 66,
            f"VS {recap.opponent_name}  •  {recap.method}  •  MATCH RATING: {recap.stars:.2f} / 5{'  (SIMMED)' if recap.simmed else ''}",
            14, UI.WHITE, "Bold", anchor="center", shadow=False)

    if recap.title_event:
        UI.tag(surf, box.centerx, box.top + 104, recap.title_event[:54], (184, 132, 20), 13, anchor="center")
    elif recap.rank_change:
        UI.tag(surf, box.centerx, box.top + 104, recap.rank_change[:54], (46, 112, 184), 12, anchor="center")

    # Reward Tiles
    rw = 186
    rx0 = box.centerx - (4 * rw + 3 * 12) // 2
    for i, (lbl, val, col) in enumerate((
        ("SKILL POINTS", f"+{recap.sp_earned} SP", (38, 148, 86)),
        ("PURSE EARNED", f"+${recap.cash_earned:,}", (184, 132, 20)),
        ("OVERNESS", f"{recap.overness_delta:+d} (NOW {st.overness})", (156, 46, 72)),
        ("ALIGNMENT", f"{recap.align_delta:+d} ({st.alignment_label})", (52, 108, 186)),
    )):
        rr = UI.panel(surf, pg.Rect(rx0 + i * (rw + 12), box.top + 132, rw, 74), alpha=205, radius=8, edge=col)
        UI.text(surf, rr.centerx, rr.top + 18, lbl, 10, UI.MUTED, "ExtraBold", anchor="center", shadow=False)
        UI.text(surf, rr.centerx, rr.top + 46, val, 15, UI.WHITE, "ExtraBold", anchor="center")

    # Objectives Breakdown
    ob = UI.panel(surf, pg.Rect(box.left + 32, box.top + 224, box.w - 64, 154), alpha=185, radius=8, edge=(68, 78, 102))
    UI.text(surf, ob.left + 16, ob.top + 10, "MATCH OBJECTIVES RESULTS", 12, UI.GOLD, "ExtraBold", shadow=False)
    oy = ob.top + 40
    for o in recap.objectives[:3]:
        mark = "COMPLETED" if o.completed else "MISSED"
        UI.tag(surf, ob.left + 16, oy + 8, mark, (36, 146, 76) if o.completed else (118, 36, 44), 10, anchor="midleft")
        UI.text(surf, ob.left + 122, oy, o.label[:38], 13, UI.WHITE if o.completed else UI.MUTED, "Bold", shadow=False)
        UI.text(surf, ob.right - 16, oy, f"+{o.reward_sp} SP  +${o.reward_cash}" if o.completed else "--", 12, UI.GOLD if o.completed else UI.MUTED, "ExtraBold", anchor="topright", shadow=False)
        oy += 36

    # Milestones unlocked
    if recap.new_milestones:
        m_names = ", ".join(next((x["label"] for x in C3.HOF_MILESTONES if x["id"] == m), m) for m in recap.new_milestones)
        UI.panel(surf, pg.Rect(box.left + 32, box.top + 394, box.w - 64, 52), alpha=215, radius=8, edge=UI.GOLD)
        UI.text(surf, box.centerx, box.top + 420, f"NEW HALL OF FAME MILESTONE: {m_names[:54]}!!", 13, UI.GOLD, "ExtraBold", anchor="center")

    cont_r = pg.Rect(box.left + 32, box.bottom - 72, box.w - 64, 48)
    draw_pill_button(surf, pg, UI, cont_r, "CONTINUE TO CAREER HUB  >", hovered=cont_r.collidepoint(mouse_pos), accent=(36, 146, 76), text_size=15)
    menu.hits.add(cont_r, "career_recap_continue", None, priority=6)
    UI.controller_footer(surf, [("ENTER / A / CLICK", "Return to Career Hub")])


def _draw_tab_story(menu, surf, t: float, st: C3.CareerState, y0: int, mouse_pos) -> None:
    """WRC12.3: the storyline in progress, the body (injury and wear), the contract, and the title path."""
    import career_depth as CD
    pg, UI = menu.pg, menu.UI
    d = CD.depth(st)

    # storyline
    sr = UI.panel(surf, pg.Rect(28, y0, 600, 300), alpha=215, radius=10, edge=UI.GOLD, top_rule=UI.GOLD)
    sv = CD.story_view(st)
    UI.text(surf, sr.left + 18, sr.top + 20, "STORYLINE", 12, UI.MUTED, "ExtraBold", anchor="midleft", shadow=False)
    if sv is None:
        UI.text(surf, sr.left + 18, sr.top + 56, "NO STORYLINE RIGHT NOW", 22, UI.WHITE, "ExtraBold", anchor="midleft")
        UI.text(surf, sr.left + 18, sr.top + 86, "A NEW ONE STARTS WITHIN A COUPLE OF WEEKS.", 13, UI.INK, "SemiBold",
                anchor="midleft", shadow=False)
    else:
        UI.text(surf, sr.left + 18, sr.top + 56, sv["title"], 26, UI.GOLD, "ExtraBold", anchor="midleft")
        y = sr.top + 98
        for i, b in enumerate(sv["beats"]):
            col = UI.GREEN if b["done"] else (UI.GOLD if b["current"] else UI.MUTED)
            pg.draw.circle(surf, col, (sr.left + 32, y + 9), 9, 0 if b["done"] else 2)
            UI.text(surf, sr.left + 52, y, f"CHAPTER {i + 1}:  {b['label']}", 16, UI.WHITE if b["current"] else col,
                    "ExtraBold" if b["current"] else "Bold", shadow=False)
            if b["current"]:
                UI.text(surf, sr.left + 52, y + 22, f"{sv['patience'] - sv['open']} MATCHES LEFT TO GET IT DONE"
                        + (f"  •  {sv['count']} WIN(S) SO FAR" if "WIN " in b["label"] else ""),
                        11, UI.INK, "SemiBold", shadow=False)
            y += 52
    done = d.get("stories_done") or []
    if done:
        UI.text(surf, sr.left + 18, sr.bottom - 18, "PAST: " + "  •  ".join(CD.STORY_BY_ID[x]["title"] for x in done[-3:]
                if x in CD.STORY_BY_ID), 10, UI.MUTED, "Bold", anchor="midleft", shadow=False)

    # body
    br = UI.panel(surf, pg.Rect(28, y0 + 312, 296, 236), alpha=215, radius=10, edge=(230, 82, 72), top_rule=(230, 82, 72))
    UI.text(surf, br.left + 16, br.top + 20, "MEDICAL", 12, UI.MUTED, "ExtraBold", anchor="midleft", shadow=False)
    inj = d.get("injury")
    if inj:
        UI.text(surf, br.left + 16, br.top + 50, inj["name"], 20, (255, 118, 118), "ExtraBold", anchor="midleft")
        UI.text(surf, br.left + 16, br.top + 76, f"WORKING HURT: {inj['weeks']} WEEK(S) LEFT", 12, UI.WHITE, "Bold",
                anchor="midleft", shadow=False)
        hits = ", ".join(f"{k.upper()} {v:+d}" for k, v in (inj.get("mods") or {}).items())
        UI.text(surf, br.left + 16, br.top + 98, hits, 11, UI.INK, "SemiBold", anchor="midleft", shadow=False)
        UI.text(surf, br.left + 16, br.top + 120, "REST & REHAB (NEXT SHOW) HALVES IT", 10, UI.GOLD, "Bold", anchor="midleft", shadow=False)
    else:
        UI.text(surf, br.left + 16, br.top + 50, "CLEARED TO WRESTLE", 20, UI.GREEN, "ExtraBold", anchor="midleft")
    by = br.top + 148
    for lbl, val in (("HEAD", st.wear_head), ("TORSO", st.wear_torso), ("LEGS", st.wear_legs)):
        UI.text(surf, br.left + 16, by, lbl, 10, UI.MUTED, "Bold", shadow=False)
        bar = pg.Rect(br.left + 70, by + 3, 170, 9)
        pg.draw.rect(surf, (24, 30, 44), bar, border_radius=4)
        col = (230, 82, 72) if val >= 60 else (230, 168, 62)
        pg.draw.rect(surf, col, pg.Rect(bar.left, bar.top, int(bar.w * min(100.0, val) / 100.0), bar.h), border_radius=4)
        UI.text(surf, bar.right + 8, by - 1, f"{int(val)}%", 10, UI.WHITE, "Bold", shadow=False)
        by += 22
    UI.text(surf, br.left + 16, br.bottom - 14, "WEAR OVER 60% RISKS INJURY", 9, UI.MUTED, "SemiBold", anchor="midleft", shadow=False)

    # contract
    cr = UI.panel(surf, pg.Rect(336, y0 + 312, 292, 236), alpha=215, radius=10, edge=(178, 128, 22), top_rule=(178, 128, 22))
    c = CD.ensure_contract(st)
    UI.text(surf, cr.left + 16, cr.top + 20, "CONTRACT", 12, UI.MUTED, "ExtraBold", anchor="midleft", shadow=False)
    UI.text(surf, cr.left + 16, cr.top + 54, f"${int(c['pay']):,} A SHOW", 22, UI.GOLD, "ExtraBold", anchor="midleft")
    UI.text(surf, cr.left + 16, cr.top + 84, f"{int(c['weeks'])} WEEKS LEFT", 16, UI.WHITE if c["weeks"] > 4 else (255, 118, 118),
            "Bold", anchor="midleft", shadow=False)
    UI.text(surf, cr.left + 16, cr.top + 112, f"TALKS OPEN AT {CD.OFFER_WEEKS_LEFT} WEEKS LEFT:", 11, UI.INK, "SemiBold",
            anchor="midleft", shadow=False)
    UI.text(surf, cr.left + 16, cr.top + 130, "RE-SIGN, A SHORT RICH DEAL OR A BONUS", 11, UI.INK, "SemiBold", anchor="midleft", shadow=False)
    UI.text(surf, cr.left + 16, cr.bottom - 18, f"MARKET VALUE NOW: ${CD.pay_per_show(st):,} A SHOW", 10, UI.MUTED, "Bold",
            anchor="midleft", shadow=False)

    # title path
    pr = UI.panel(surf, pg.Rect(640, y0, 612, 548), alpha=215, radius=10, edge=UI.CRIMSON, top_rule=UI.CRIMSON)
    UI.text(surf, pr.left + 18, pr.top + 20, "THE ROAD TO THE WORLD TITLE", 12, UI.MUTED, "ExtraBold", anchor="midleft", shadow=False)
    steps = CD.title_path(st)
    nxt = next((i for i, s_ in enumerate(steps) if not s_["done"]), None)
    y = pr.top + 56
    for i, s_ in enumerate(steps):
        cur = i == nxt
        col = UI.GREEN if s_["done"] else (UI.GOLD if cur else UI.MUTED)
        box = pg.Rect(pr.left + 18, y, pr.w - 36, 62)
        pg.draw.rect(surf, (30, 40, 70) if cur else (20, 26, 40), box, border_radius=8)
        pg.draw.rect(surf, col, box, 2, border_radius=8)
        UI.text(surf, box.left + 18, box.centery, "DONE" if s_["done"] else ("NEXT" if cur else f"STEP {i + 1}"), 11, col,
                "ExtraBold", anchor="midleft", shadow=False)
        UI.text(surf, box.left + 88, box.centery, UI.fit(s_["label"], 15, "ExtraBold", box.w - 106), 15,
                UI.WHITE if (cur or s_["done"]) else UI.INK, "ExtraBold", anchor="midleft", shadow=False)
        if i < len(steps) - 1:
            pg.draw.line(surf, (60, 70, 96), (box.left + 38, box.bottom), (box.left + 38, box.bottom + 14), 2)
        y += 76
    def _rank(div: str) -> str:
        if st.holds_title(div):
            return "CHAMPION"
        r = st.rank_in(div)
        return f"#{r}" if 0 < r < 99 else "UNRANKED"
    UI.text(surf, pr.left + 18, pr.bottom - 18, f"WORLD: {_rank('world')}   •   IC: {_rank('ic')}   •   {st.wins}-{st.losses}",
            12, UI.GOLD, "Bold", anchor="midleft", shadow=False)
