"""Deterministic arcade AI controller for WWF WrestleFest."""
from __future__ import annotations

from .combat import InputState, MatchState, WrestlerState


def compute_ai_input(match: MatchState, w: WrestlerState) -> InputState:
    if not w.active_in_ring:
        return InputState()

    # Mash out of downed / pin / grapple lock deterministically
    if w.action in ("downed", "being_pinned", "grapple_lock"):
        mash = (match.tick + w.uid * 3) % 7 == 0
        return InputState(btn1_pressed=mash, btn1=mash)

    # Find nearest active opponent
    best: WrestlerState | None = None
    best_d2 = 1e9
    for o in match.wrestlers:
        if o.uid == w.uid or not o.active_in_ring:
            continue
        if match.mode == "tag" and o.team == w.team:
            continue
        dx = o.x - w.x
        dy = o.y - w.y
        d2 = dx * dx + dy * dy
        if d2 < best_d2:
            best_d2 = d2
            best = o

    if best is None:
        return InputState()

    dx = best.x - w.x
    dy = best.y - w.y
    dist2 = dx * dx + dy * dy

    # Tag out if low HP and partner is fresher
    if match.mode == "tag" and w.hp < 30:
        partner = next((p for p in match.wrestlers if p.team == w.team and not p.legal), None)
        if partner and partner.hp > w.hp + 25:
            corner_x = 46.0 if w.team == 0 else 274.0
            cx = corner_x - w.x
            cy = 110.0 - w.y
            if abs(cx) < 12.0 and abs(cy) < 18.0:
                return InputState(btn2_pressed=True, btn2=True)
            return InputState(
                dx=1 if cx > 6 else (-1 if cx < -6 else 0),
                dy=1 if cy > 6 else (-1 if cy < -6 else 0),
            )

    if best.action == "downed" and dist2 < 28 * 28:
        if (match.tick + w.uid * 5) % 24 == 0:
            return InputState(btn2_pressed=True, btn2=True)
        return InputState()

    if dist2 < 23 * 23:
        # Attack cadence
        phase = (match.tick + w.uid * 11) % 34
        if phase == 0:
            return InputState(btn1_pressed=True, btn1=True)
        if phase == 17:
            return InputState(btn2_pressed=True, btn2=True)
        return InputState()

    # Approach opponent
    return InputState(
        dx=1 if dx > 10 else (-1 if dx < -10 else 0),
        dy=1 if dy > 8 else (-1 if dy < -8 else 0),
    )
