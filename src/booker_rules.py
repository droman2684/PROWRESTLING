"""WRC12.2 The rules-based booker (the default; the Claude booker is an option when a local `claude`
CLI is found).

federation3d.auto_book_card keeps the card's shape (titles, contenders, Rumble, WrestleMania); this
module decides who fills the open slots, by rules a booker would use:

1. Hot rivalries get booked first, hottest first, both sides together.
2. Face against heel when it can.
3. Nobody works twice on a card; tired wrestlers (fatigue 70+) rest; whoever sat out recent shows
   is preferred, more for each show sat out, so the whole roster rotates.
4. Better and happier workers (rating, record, morale) get the better slots.
5. Only wrestlers under contract (fed_depth) are booked.
"""
from __future__ import annotations

import random
from typing import Optional

TIRED = 70


def _last_show_workers(st) -> set[str]:
    if not st.show_history:
        return set()
    last = st.show_history[-1]
    return set(last.get("workers") or [])


IDLE_BONUS = 0.45        # per show sat out (up to 8): the whole roster rotates, not just the top half


def shows_idle(st, lid: str) -> int:
    n = 0
    for show in reversed(st.show_history[-8:]):
        if lid in set(show.get("workers") or ()):
            break
        n += 1
    return n


def score(st, lid: str, rng: random.Random) -> float:
    from ratings import fed_sim_rating
    w, l = st.record_for(lid)
    s = float(fed_sim_rating(lid)) + (w - l) * 0.04 + (int(st.morale.get(lid, 75)) - 75) / 100.0
    if int(st.fatigue.get(lid, 0)) >= TIRED:
        s -= 3.0
    if lid in _last_show_workers(st):
        s -= 0.6
    s += shows_idle(st, lid) * IDLE_BONUS
    return s + rng.random() * 0.5


def pick(st, pool: list[str], avoid: set[str], rng: random.Random, against: Optional[str] = None) -> str:
    """Best-scoring free worker; against: prefer the other alignment to this wrestler."""
    free = [lid for lid in pool if lid not in avoid]
    if not free:
        free = [lid for lid in pool if lid not in avoid] or list(pool)
    def key(lid):
        k = score(st, lid, rng)
        if against is not None and st.alignment_for(lid) != st.alignment_for(against):
            k += 0.8
        return k
    best = max(free, key=key)
    avoid.add(best)
    return best


HOT = 70                 # a feud this hot takes the weekly opener; cooler ones get the featured slot
BENCHED = 6              # sat out this many shows in a row: they get the weekly opener before any feud


def rivalry_pair(st, avoid: set[str], min_heat: int = 0) -> Optional[tuple[str, str, str]]:
    """The hottest active singles rivalry whose two sides are both free: (a, b, rivalry_id)."""
    for r in sorted(st.active_rivalries(), key=lambda r: -r.heat):
        if r.kind != "singles" or not r.side_a or not r.side_b or r.heat < min_heat:
            continue
        a, b = r.side_a[0], r.side_b[0]
        if a in avoid or b in avoid:
            continue
        con = getattr(st, "contracts", None)
        if con and (a not in con or b not in con):
            continue
        avoid.update({a, b})
        return a, b, r.rivalry_id
    return None


def singles_pair(st, pool: list[str], avoid: set[str], rng: random.Random) -> tuple[str, str]:
    """A filler singles match: a rivalry if one is free, else the best worker against the best of the
    other alignment."""
    rv = rivalry_pair(st, avoid)
    if rv is not None:
        return rv[0], rv[1]
    a = pick(st, pool, avoid, rng)
    b = pick(st, pool, avoid, rng, against=a)
    return a, b
