"""Saturday Night's Main Event Tag Match ruleset (2v2 with apron partners & corner tags)."""
from __future__ import annotations

import random

from .combat import InputState, MatchState, TICKS_PER_SEC, WrestlerState, step_match
from .reference import ROSTER_BY_KEY, resolve_wrestler


def create_tag_match(
    team_a: list[str] | None = None,
    team_b: list[str] | None = None,
    human_slots: int = 1,
    seed: int = 1991,
) -> MatchState:
    rng = random.Random(seed)
    a_specs = [resolve_wrestler(k) for k in (team_a or ["slaughter", "hogan"])][:2]
    if len(a_specs) < 2:
        a_specs.append(ROSTER_BY_KEY["hogan"])
    b_specs = [resolve_wrestler(k) for k in (team_b or ["smash", "crush"])][:2]
    if len(b_specs) < 2:
        b_specs.append(ROSTER_BY_KEY["crush"])

    m = MatchState(
        mode="tag",
        rng_seed=seed,
        rng=rng,
        time_remaining_ticks=5 * 60 * TICKS_PER_SEC,
    )
    # Team 0 (left corner apron at x=28, y=110)
    m.wrestlers.append(
        WrestlerState(
            uid=1, spec=a_specs[0], team=0, is_human=human_slots >= 1, slot_idx=0,
            x=112.0, y=132.0, facing=1, hp=a_specs[0].stamina, max_hp=a_specs[0].stamina, legal=True,
        )
    )
    m.wrestlers.append(
        WrestlerState(
            uid=2, spec=a_specs[1], team=0, is_human=human_slots >= 2, slot_idx=1 if human_slots >= 2 else -1,
            x=26.0, y=110.0, facing=1, hp=a_specs[1].stamina, max_hp=a_specs[1].stamina, legal=False,
        )
    )
    # Team 1 (right corner apron at x=294, y=110)
    m.wrestlers.append(
        WrestlerState(
            uid=3, spec=b_specs[0], team=1, is_human=False, slot_idx=-1,
            x=208.0, y=132.0, facing=-1, hp=b_specs[0].stamina, max_hp=b_specs[0].stamina, legal=True,
        )
    )
    m.wrestlers.append(
        WrestlerState(
            uid=4, spec=b_specs[1], team=1, is_human=False, slot_idx=-1,
            x=294.0, y=110.0, facing=-1, hp=b_specs[1].stamina, max_hp=b_specs[1].stamina, legal=False,
        )
    )
    m.emit("bell", 0)
    return m


def step_tag(match: MatchState, inputs: dict[int, InputState]) -> None:
    # Check corner tag-in before physics step
    for team_id, corner_x in ((0, 48.0), (1, 272.0)):
        team = [w for w in match.wrestlers if w.team == team_id]
        legal = next((w for w in team if w.legal), None)
        apron = next((w for w in team if not w.legal), None)
        if legal and apron and legal.action in ("idle", "walk"):
            inp = inputs.get(legal.uid, InputState())
            near_corner = abs(legal.x - corner_x) < 18.0 and abs(legal.y - 110.0) < 24.0
            if near_corner and inp.btn2_pressed:
                legal.legal = False
                legal.x = 26.0 if team_id == 0 else 294.0
                legal.y = 110.0
                legal.action = "idle"
                apron.legal = True
                apron.x = 76.0 if team_id == 0 else 244.0
                apron.y = 126.0
                apron.invuln_ticks = 30
                match.banner_text = f"TAG IN: {apron.spec.short_name}!"
                match.banner_ticks = 90
                match.emit("crowd_pop", apron.uid)

    step_match(match, inputs)
    if match.match_over:
        return

    if match.time_remaining_ticks <= 0:
        match.match_over = True
        match.winner_text = "TIME LIMIT DRAW!"
        match.emit("bell", 0)
