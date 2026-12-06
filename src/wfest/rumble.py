"""Royal Rumble ruleset: up to 6 simultaneous wrestlers + staggered entries + over-the-top eliminations."""
from __future__ import annotations

import random

from .combat import InputState, MatchState, TICKS_PER_SEC, WrestlerState, step_match
from .reference import PLAYABLE_ROSTER, ROSTER_BY_KEY, WrestlerSpec, resolve_wrestler

MAX_IN_RING = 6
ENTRY_INTERVAL_TICKS = 9 * TICKS_PER_SEC


def create_rumble_match(
    player_picks: list[str] | None = None,
    seed: int = 1991,
    total_entrants: int = 10,
    initial_in_ring: int = 4,
) -> MatchState:
    rng = random.Random(seed)
    picks = [resolve_wrestler(p) for p in (player_picks or ["hogan"])]
    used = {p.key for p in picks}
    pool = [w for w in PLAYABLE_ROSTER if w.key not in used]
    pool.extend([ROSTER_BY_KEY["smash"], ROSTER_BY_KEY["crush"]])
    rng.shuffle(pool)

    entrants: list[WrestlerSpec] = picks + pool[: max(0, total_entrants - len(picks))]
    m = MatchState(
        mode="rumble",
        rng_seed=seed,
        rng=rng,
        time_remaining_ticks=30 * 60 * TICKS_PER_SEC,
        rumble_entry_timer=ENTRY_INTERVAL_TICKS,
    )

    spawn_pts = [
        (105.0, 128.0, 1),
        (215.0, 128.0, -1),
        (150.0, 96.0, 1),
        (165.0, 168.0, -1),
        (115.0, 165.0, 1),
        (210.0, 102.0, -1),
    ]
    n0 = min(initial_in_ring, len(entrants), MAX_IN_RING)
    for i in range(n0):
        spec = entrants[i]
        is_human = i < len(picks)
        sx, sy, facing = spawn_pts[i % len(spawn_pts)]
        w = WrestlerState(
            uid=i + 1,
            spec=spec,
            team=i + 1,
            is_human=is_human,
            slot_idx=i if is_human else -1,
            x=sx,
            y=sy,
            facing=facing,
            hp=spec.stamina,
            max_hp=spec.stamina,
        )
        m.wrestlers.append(w)

    m.rumble_queue = list(entrants[n0:])
    m.rumble_next_uid = n0 + 1
    m.emit("bell", 0)
    return m


def step_rumble(match: MatchState, inputs: dict[int, InputState]) -> None:
    step_match(match, inputs)
    if match.match_over:
        return

    active = [w for w in match.wrestlers if not w.eliminated]
    if match.rumble_queue and len(active) < MAX_IN_RING:
        match.rumble_entry_timer -= 1
        if match.rumble_entry_timer <= 0:
            spec = match.rumble_queue.pop(0)
            uid = match.rumble_next_uid
            match.rumble_next_uid += 1
            entrant = WrestlerState(
                uid=uid,
                spec=spec,
                team=uid,
                is_human=False,
                x=160.0 + match.rng.randint(-30, 30),
                y=92.0,
                facing=1,
                hp=spec.stamina,
                max_hp=spec.stamina,
                invuln_ticks=25,
            )
            match.wrestlers.append(entrant)
            match.rumble_entry_timer = ENTRY_INTERVAL_TICKS
            match.banner_text = f"{spec.short_name} ENTERS THE RUMBLE!"
            match.banner_ticks = 110
            match.emit("entry", uid)
            match.emit("crowd_pop", uid)

    active = [w for w in match.wrestlers if not w.eliminated]
    if not match.rumble_queue and len(active) <= 1:
        match.match_over = True
        if active:
            winner = active[0]
            winner.action = "celebrate"
            match.winner_text = f"{winner.spec.display_name} WINS THE ROYAL RUMBLE!"
        else:
            match.winner_text = "DRAW!"
        match.emit("bell", 0)
