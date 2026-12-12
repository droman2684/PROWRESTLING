"""WRC12.4 Federation depth: show ratings, roster morale, title histories, contracts and free agency.

State lives on FederationState fields the save already round-trips (morale, fatigue, tv_rating,
budget) plus three new ones: contracts, free_agents and ratings_history (federation3d saves them).

The economy, per show: revenue = gate + TV (both rise with the show's rating) minus production and
the payroll of everyone under contract. tools/fed_soak.py and the WRC12 gate check over ten years
that it neither runs away nor goes broke for a promotion booked by the rules.
"""
from __future__ import annotations

import random
import zlib
from typing import Any

FREE_AGENTS_AT_START = 6
ROSTER_MIN = 14                         # the booker needs at least this many under contract
CONTRACT_SHOWS = (40, 160)              # 5 shows a month: 8 months to 2.7 years
SIGNING_BONUS_SHOWS = 6                 # signing a free agent costs this many shows' pay up front

# revenue model (dollars per show)
GATE = {"weekly": (6500, 3600), "ppv": (20000, 11000)}      # base + per TV rating point
PRODUCTION = {"weekly": 14500, "ppv": 54000}


def salary(lid: str) -> int:
    from ratings import fed_sim_rating
    r = float(fed_sim_rating(lid))                            # about 1.0 .. 4.0
    return int(max(120, min(900, 60 + r * 150)))


def ensure(st) -> None:
    """Give an older or new save its contracts and free-agent pool (deterministic)."""
    import federation3d as FED
    if getattr(st, "contracts", None):
        return
    pool = list(FED._available_3d_roster())
    from ratings import fed_sim_rating
    champs = {st.title_holder(t) for t in ("world", "ic")} | set(_tag_holders(st))
    by_r = sorted(pool, key=lambda lid: (fed_sim_rating(lid), lid))
    fa = [lid for lid in by_r if lid not in champs][:FREE_AGENTS_AT_START]
    rng = random.Random(st.year * 97 + 13)
    st.contracts = {lid: {"shows": rng.randint(*CONTRACT_SHOWS), "salary": salary(lid)}
                    for lid in pool if lid not in fa}
    st.free_agents = fa


def _tag_holders(st) -> list[str]:
    b = st.titles.get("tag") if hasattr(st, "titles") else None
    return [x for x in (getattr(b, "holder", None), getattr(b, "holder_partner", None)) if x]


def roster_ids(st, everyone: list[str]) -> list[str]:
    """The wrestlers the promotion can book: signed ones, in roster order."""
    con = getattr(st, "contracts", None)
    if not con:
        return everyone
    out = [lid for lid in everyone if lid in con]
    return out if len(out) >= 4 else everyone


def payroll(st) -> int:
    return sum(int(c.get("salary", 0)) for c in (getattr(st, "contracts", None) or {}).values())


# --- morale ---------------------------------------------------------------------------------------
def morale_star_mod(st, lids) -> float:
    """Match quality from the workers' morale: unhappy workers phone it in, happy ones go the extra mile."""
    vals = [int(st.morale.get(l, 75)) for l in lids if l]
    if not vals:
        return 0.0
    m = sum(vals) / len(vals)
    if m < 40:
        return -0.35 * (40 - m) / 20.0
    if m > 80:
        return 0.15 * (m - 80) / 20.0
    return 0.0


def _morale_after_card(st) -> None:
    for m in st.card:
        if not m.played:
            continue
        side0 = [x for x in (m.p1, m.p1_partner) if x]
        side1 = [x for x in (m.p2, m.p2_partner) if x]
        win = side0 if m.winner_side == 0 or (m.winner_side is None and m.winner_id in side0) else side1
        lose = side1 if win is side0 else side0
        for l in win:
            st.morale[l] = min(100, int(st.morale.get(l, 75)) + (5 if m.title_id else 3))
        for l in lose:
            st.morale[l] = max(0, int(st.morale.get(l, 75)) - (2 if m.title_id else 1))


# --- ratings and money ----------------------------------------------------------------------------
def rate_show(st) -> dict[str, Any]:
    """TV rating, rival's rating, revenue and payroll for the show just finished."""
    avg_s = float(st.show_avg_stars()) or 2.5
    hot = 0.25 * sum(1 for m in st.card if m.rivalry_id)
    gold = 0.20 * sum(1 for m in st.card if m.title_id)
    tv = round(max(1.0, min(9.9, 1.0 + avg_s * 0.78 + hot + gold)), 2)
    rng = random.Random(st.year * 541 + st.month * 37 + st.week * 11 + (7 if st.is_ppv else 0))
    recent = [r["tv"] for r in st.ratings_history[-8:]] or [3.6]
    rival = round(max(1.2, min(9.5, sum(recent) / len(recent) + rng.uniform(-0.9, 0.7))), 2)  # the rival keeps pace
    kind = "ppv" if st.is_ppv else "weekly"
    base, per = GATE[kind]
    revenue = int(base + per * tv)
    pay = payroll(st)
    profit = revenue - PRODUCTION[kind] - pay
    st.tv_rating, st.rival_rating = tv, rival
    st.budget = max(0, int(st.budget) + profit)
    return {"date": st.short_date(), "kind": kind, "tv": tv, "rival": rival, "stars": round(avg_s, 2),
            "revenue": revenue, "payroll": pay, "profit": profit, "budget": st.budget}


def _fatigue_and_rest(st) -> None:
    booked = {x for m in st.card for x in (m.p1, m.p2, m.p1_partner, m.p2_partner) if x}
    for lid in (getattr(st, "contracts", None) or {}):
        f = int(st.fatigue.get(lid, 0))
        if lid in booked:
            st.fatigue[lid] = min(100, f + (18 if st.is_ppv else 12))
        else:
            st.fatigue[lid] = max(0, f - 15)
            if st.week == 1 and not st.is_ppv:                         # a month at home costs morale
                st.morale[lid] = max(10, int(st.morale.get(lid, 75)) - (4 if f == 0 else 1))


# --- contracts and free agency --------------------------------------------------------------------
def _expire(st, news: list[str]) -> None:
    import federation3d as FED
    champs = {st.title_holder(t) for t in ("world", "ic")} | set(_tag_holders(st))
    for lid in list(st.contracts):
        c = st.contracts[lid]
        c["shows"] = int(c["shows"]) - 1
        if c["shows"] > 0:
            continue
        mor = int(st.morale.get(lid, 75))
        stays = lid in champs or len(st.contracts) <= ROSTER_MIN or (mor >= 45 and st.budget >= c["salary"] * 10)
        if stays:
            c["shows"] = random.Random(zlib.crc32(f"{lid}:{st.year}:{st.month}".encode())).randint(*CONTRACT_SHOWS)
            raise_k = max(0, mor - 60) / 200.0 if st.budget >= 200000 else 0.0     # raises only when flush
            c["salary"] = int(salary(lid) * (1.0 + raise_k))
            news.append(f"CONTRACT: {FED._legend_name(lid)} RE-SIGNS (${c['salary']:,}/SHOW)")
        else:
            del st.contracts[lid]
            st.free_agents.append(lid)
            _left(st, lid)
            news.append(f"CONTRACT: {FED._legend_name(lid)} WALKS OUT AS A FREE AGENT! (MORALE {mor})")


def _left(st, lid: str) -> None:
    """Someone left the promotion: their feuds end."""
    for r in st.active_rivalries():
        if lid in r.side_a or lid in r.side_b:
            st.end_rivalry(r.rivalry_id, "LEFT THE PROMOTION")


def sign(st, lid: str) -> tuple[bool, str]:
    import federation3d as FED
    ensure(st)
    if lid not in st.free_agents:
        return False, "NOT A FREE AGENT"
    sal = salary(lid)
    bonus = sal * SIGNING_BONUS_SHOWS
    if st.budget < bonus:
        return False, f"NEED ${bonus:,} TO SIGN {FED._legend_name(lid)}"
    st.budget -= bonus
    st.free_agents.remove(lid)
    st.contracts[lid] = {"shows": CONTRACT_SHOWS[1] // 2, "salary": sal}
    st.morale[lid] = 85
    st._push_news(f"SIGNED! {FED._legend_name(lid)} JOINS THE ROSTER (${bonus:,} BONUS)")
    return True, f"SIGNED {FED._legend_name(lid)}"


def release(st, lid: str) -> tuple[bool, str]:
    import federation3d as FED
    ensure(st)
    if lid not in st.contracts:
        return False, "NOT UNDER CONTRACT"
    champs = {st.title_holder(t) for t in ("world", "ic")} | set(_tag_holders(st))
    if lid in champs:
        return False, "CHAMPIONS CANNOT BE RELEASED"
    if len(st.contracts) <= ROSTER_MIN:
        return False, f"THE ROSTER CANNOT DROP BELOW {ROSTER_MIN}"
    del st.contracts[lid]
    st.free_agents.append(lid)
    _left(st, lid)
    st._push_news(f"RELEASED: {FED._legend_name(lid)} IS NOW A FREE AGENT")
    return True, f"RELEASED {FED._legend_name(lid)}"


def _ai_free_agency(st, news: list[str]) -> None:
    """Once a month the office signs the best free agent it can afford if the roster is thin."""
    if st.week != 1 or st.is_ppv or not st.free_agents:
        return
    from ratings import fed_sim_rating
    if len(st.contracts) >= 30:
        return
    best = max(st.free_agents, key=fed_sim_rating)
    if st.budget >= 150000 + salary(best) * SIGNING_BONUS_SHOWS:
        ok, msg = sign(st, best)
        if ok:
            news.append(msg)


# --- title histories ------------------------------------------------------------------------------
def reigns(st, belt_id: str) -> list[dict]:
    """Every reign of a belt, newest first: holder, date won, where, and defences (the current reign's
    from the belt, past ones as recorded when they lost it)."""
    import federation3d as FED
    b = st.titles.get(belt_id)
    if b is None:
        return []
    hist = [h for h in b.history if isinstance(h, dict)]
    out = []
    for i, h in enumerate(hist):
        cur = i == len(hist) - 1 and h.get("winner") == b.holder
        name = h.get("team_name") or FED._legend_name(h.get("winner", "?"))
        out.append({"holder": str(name).upper(), "date": h.get("date", ""), "event": h.get("event", ""),
                    "defenses": int(b.defenses if cur else h.get("defenses", 0)), "current": cur})
    return list(reversed(out))


# --- the hook -------------------------------------------------------------------------------------
def after_show(st) -> dict[str, Any]:
    """Called by advance_calendar with the finished card still in place."""
    ensure(st)
    news: list[str] = []
    _morale_after_card(st)
    rec = rate_show(st)
    _fatigue_and_rest(st)
    _expire(st, news)
    _ai_free_agency(st, news)
    st.ratings_history.append(rec)
    st.ratings_history = st.ratings_history[-600:]
    won = rec["tv"] >= rec["rival"]
    st._push_news(f"RATINGS: {rec['tv']:.2f} vs RIVAL {rec['rival']:.2f} ({'WON THE NIGHT' if won else 'LOST THE NIGHT'})"
                  f" • {'+' if rec['profit'] >= 0 else '-'}${abs(rec['profit']):,}")
    for n in news:
        st._push_news(n)
    rec["news"] = news
    return rec
