"""WRC12.4 Federation hub tab 7, OFFICE: show ratings, money, roster morale and contracts, free agency,
and the full lineage of each title (fed_depth does the work; this draws it)."""
from __future__ import annotations

import fed_depth
import federation3d as FED

BELTS = (("world", "WORLD"), ("ic", "INTERCONTINENTAL"), ("tag", "WORLD TAG TEAM"))


def _bar(pg, surf, r, frac, col, back=(24, 30, 44)):
    pg.draw.rect(surf, back, r, border_radius=3)
    if frac > 0:
        pg.draw.rect(surf, col, pg.Rect(r.left, r.top, max(2, int(r.w * min(1.0, frac))), r.h), border_radius=3)


def draw_office(menu, surf, st, mouse_pos, belt_idx: int = 0, page: int = 0) -> None:
    from ui_mouse import draw_pill_button
    pg, UI = menu.pg, menu.UI
    fed_depth.ensure(st)

    # ---- left: ratings and money --------------------------------------------------------------
    lr = UI.panel(surf, pg.Rect(30, 102, 452, 300), alpha=214, radius=10, edge=UI.GOLD, top_rule=UI.GOLD)
    UI.text(surf, lr.left + 14, lr.top + 16, "TV RATINGS  (LAST 24 SHOWS)", 14, UI.GOLD, "ExtraBold", anchor="midleft")
    hist = st.ratings_history[-24:]
    ch = pg.Rect(lr.left + 14, lr.top + 34, lr.w - 28, 150)
    pg.draw.rect(surf, (16, 20, 32), ch, border_radius=6)
    for v in (2, 4, 6, 8):
        y = ch.bottom - int(ch.h * v / 10.0)
        pg.draw.line(surf, (40, 48, 66), (ch.left + 4, y), (ch.right - 4, y))
        UI.text(surf, ch.left + 6, y - 1, str(v), 9, UI.MUTED, "SemiBold", anchor="bottomleft", shadow=False)
    if hist:
        bw = max(4, (ch.w - 30) // 24)
        for i, rec in enumerate(hist):
            x = ch.left + 24 + i * bw
            h = int(ch.h * float(rec["tv"]) / 10.0)
            won = rec["tv"] >= rec["rival"]
            col = UI.GOLD if rec["kind"] == "ppv" else (UI.GREEN if won else UI.RED)
            pg.draw.rect(surf, col, pg.Rect(x, ch.bottom - h, bw - 3, h), border_radius=2)
            ry = ch.bottom - int(ch.h * float(rec["rival"]) / 10.0)
            pg.draw.line(surf, (220, 224, 236), (x - 1, ry), (x + bw - 3, ry), 2)
    else:
        UI.text(surf, ch.centerx, ch.centery, "NO SHOWS RATED YET: ADVANCE A SHOW", 12, UI.MUTED, "Bold", anchor="center")
    UI.text(surf, ch.left, ch.bottom + 12, "BAR = OUR SHOW (GOLD = PPV, GREEN WON / RED LOST THE NIGHT)   LINE = RIVAL",
            9, UI.MUTED, "SemiBold", anchor="midleft", shadow=False)
    last = hist[-1] if hist else None
    y = ch.bottom + 34
    rows = [
        ("BUDGET", f"${st.budget:,}", UI.GOLD),
        ("PAYROLL / SHOW", f"${fed_depth.payroll(st):,}", UI.WHITE),
        ("LAST SHOW", (f"{last['tv']:.2f} vs {last['rival']:.2f}  •  {'+' if last['profit'] >= 0 else '-'}${abs(last['profit']):,}"
                       if last else "—"), UI.WHITE),
        ("UNDER CONTRACT", f"{len(st.contracts)}  (MIN {fed_depth.ROSTER_MIN})", UI.WHITE),
    ]
    for lbl, val, col in rows:
        UI.text(surf, lr.left + 16, y, lbl, 11, UI.MUTED, "Bold", anchor="midleft", shadow=False)
        UI.text(surf, lr.right - 16, y, val, 13, col, "ExtraBold", anchor="midright", shadow=False)
        y += 20

    # ---- left bottom: title lineage --------------------------------------------------------------
    tr = UI.panel(surf, pg.Rect(30, 412, 452, 250), alpha=214, radius=10, edge=(92, 168, 255), top_rule=(92, 168, 255))
    bid, blabel = BELTS[belt_idx % len(BELTS)]
    UI.text(surf, tr.left + 14, tr.top + 16, f"{blabel} LINEAGE", 14, (92, 168, 255), "ExtraBold", anchor="midleft")
    for i, (b2, l2) in enumerate(BELTS):
        br = pg.Rect(tr.right - 14 - (3 - i) * 62, tr.top + 5, 58, 22)
        draw_pill_button(surf, pg, UI, br, ("WORLD", "IC", "TAG")[i], hovered=br.collidepoint(mouse_pos), active=(i == belt_idx % 3),
                         accent=(48, 96, 184) if i == belt_idx % 3 else (56, 62, 78), text_size=9, radius=4)
        menu.hits.add(br, "fed_office_belt", i, priority=4, tooltip=f"{l2} title history")
    reigns = fed_depth.reigns(st, bid)
    belt = st.titles.get(bid)
    if not reigns and belt is not None:
        UI.text(surf, tr.left + 16, tr.top + 46, f"INAUGURAL CHAMPION: {belt.holder_label()}", 12, UI.WHITE, "Bold", shadow=False)
    for i, rg in enumerate(reigns[:9]):
        ry = tr.top + 40 + i * 22
        col = UI.GOLD if rg["current"] else UI.WHITE
        UI.text(surf, tr.left + 16, ry, UI.fit(rg["holder"], 12, "ExtraBold", 190), 12, col, "ExtraBold", shadow=False)
        UI.text(surf, tr.left + 214, ry, UI.fit(f"{rg['date']}  {rg['event']}", 10, "SemiBold", 150), 10, UI.INK, "SemiBold", shadow=False)
        UI.text(surf, tr.right - 16, ry, f"{rg['defenses']} DEF" + ("  (NOW)" if rg["current"] else ""), 10, col, "Bold",
                anchor="topright", shadow=False)
    if len(reigns) > 9:
        UI.text(surf, tr.left + 16, tr.bottom - 14, f"+ {len(reigns) - 9} EARLIER REIGNS", 10, UI.MUTED, "Bold", anchor="midleft", shadow=False)

    # ---- right: roster (contracts and morale) and free agents ------------------------------------
    rr = UI.panel(surf, pg.Rect(494, 102, 756, 560), alpha=214, radius=10, edge=UI.CRIMSON, top_rule=UI.CRIMSON)
    UI.text(surf, rr.left + 14, rr.top + 16, "ROSTER  •  MORALE  •  CONTRACTS", 14, UI.WHITE, "ExtraBold", anchor="midleft")
    UI.text(surf, rr.right - 14, rr.top + 16, "LOW MORALE COSTS MATCH QUALITY; UNHAPPY WORKERS WALK WHEN THEIR DEAL ENDS",
            9, UI.MUTED, "SemiBold", anchor="midright", shadow=False)
    signed = sorted(st.contracts, key=lambda l: int(st.contracts[l]["shows"]))
    per_page = 18
    pages = max(1, (len(signed) + per_page - 1) // per_page)
    page %= pages
    show = signed[page * per_page:(page + 1) * per_page]
    hy = rr.top + 38
    for lbl, x in (("WRESTLER", 16), ("MORALE", 230), ("FATIGUE", 352), ("DEAL LEFT", 468), ("$/SHOW", 560)):
        UI.text(surf, rr.left + x, hy, lbl, 9, UI.MUTED, "ExtraBold", shadow=False)
    champs = {st.title_holder(t) for t in ("world", "ic")} | set(fed_depth._tag_holders(st))
    for i, lid in enumerate(show):
        y = hy + 16 + i * 22
        c = st.contracts[lid]
        mor = int(st.morale.get(lid, 75))
        fat = int(st.fatigue.get(lid, 0))
        UI.text(surf, rr.left + 16, y, UI.fit(FED._legend_name(lid), 12, "Bold", 200), 12,
                UI.GOLD if lid in champs else UI.WHITE, "Bold", shadow=False)
        _bar(pg, surf, pg.Rect(rr.left + 230, y + 4, 100, 8), mor / 100.0,
             UI.GREEN if mor >= 60 else (UI.AMBER if mor >= 40 else UI.RED))
        _bar(pg, surf, pg.Rect(rr.left + 352, y + 4, 90, 8), fat / 100.0, UI.ORANGE if fat >= 70 else (120, 150, 200))
        weeks = int(c["shows"])
        UI.text(surf, rr.left + 468, y, f"{weeks} SHOWS", 11, UI.RED if weeks <= 5 else UI.INK, "Bold", shadow=False)
        UI.text(surf, rr.left + 560, y, f"${int(c['salary']):,}", 11, UI.INK, "Bold", shadow=False)
        if lid not in champs:
            xr = pg.Rect(rr.right - 92, y - 2, 78, 19)
            draw_pill_button(surf, pg, UI, xr, "RELEASE", hovered=xr.collidepoint(mouse_pos), accent=(120, 40, 48), text_size=9, radius=4)
            menu.hits.add(xr, "fed_office_release", lid, priority=4, tooltip=f"Release {FED._legend_name(lid)} to free agency")
    if pages > 1:
        pr = pg.Rect(rr.left + 16, rr.top + 450, 120, 22)
        draw_pill_button(surf, pg, UI, pr, f"PAGE {page + 1}/{pages} >", hovered=pr.collidepoint(mouse_pos), accent=(56, 62, 78),
                         text_size=10, radius=4)
        menu.hits.add(pr, "fed_office_page", (page + 1) % pages, priority=4, tooltip="Next page of the roster")

    fy = rr.top + 482
    pg.draw.line(surf, (60, 70, 96), (rr.left + 12, fy - 8), (rr.right - 12, fy - 8))
    UI.text(surf, rr.left + 16, fy + 4, f"FREE AGENTS ({len(st.free_agents)})", 12, UI.GOLD, "ExtraBold", anchor="midleft", shadow=False)
    fx = rr.left + 16
    for lid in st.free_agents[:6]:
        sal = fed_depth.salary(lid)
        bonus = sal * fed_depth.SIGNING_BONUS_SHOWS
        r = pg.Rect(fx, fy + 18, 118, 46)
        afford = st.budget >= bonus
        draw_pill_button(surf, pg, UI, r, "", hovered=r.collidepoint(mouse_pos) and afford, accent=(38, 110, 64) if afford else (50, 54, 66),
                         disabled=not afford, radius=6)
        UI.text(surf, r.centerx, r.top + 14, UI.fit(FED._legend_name(lid), 11, "ExtraBold", 110), 11, UI.WHITE, "ExtraBold",
                anchor="center", shadow=False)
        UI.text(surf, r.centerx, r.top + 32, f"SIGN ${bonus:,}", 10, UI.GOLD if afford else UI.MUTED, "Bold", anchor="center", shadow=False)
        if afford:
            menu.hits.add(r, "fed_office_sign", lid, priority=4, tooltip=f"Sign: ${bonus:,} now, ${sal:,} a show")
        fx += 122
