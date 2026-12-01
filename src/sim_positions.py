"""SIM3D positional grappling: where you stand relative to a downed opponent decides the moves.

A downed wrestler lies along their facing axis. Face up (knocked backwards) the head points away
from the facing direction; face down (`down_prone`) it points along it. The attacker's position
around the body picks the context:

    HEAD  : A pull up into a lock-up   B fist drop    X CAMEL CLUTCH   Y elbow drop
    FEET  : A stomp                    B knee drop    X BOSTON CRAB    Y leg drop
    SIDE  : A stomp                    B elbow drop   X cover (pin)    Y leg drop
    SEATED (the last stretch of a knockdown, sitting up):
            A pull up                  B stomp        X CAMEL CLUTCH from behind / pull up in front
            Y elbow drop

Pure geometry helpers plus one dispatcher called from MatchSimulation.handle_action.
"""
from __future__ import annotations

import math

NO_SUBMISSION_MODES = ("ROYAL RUMBLE", "LADDER")
HEAD_COS = 0.45          # |cos| beyond this from the body axis counts as head / feet
SEATED_MIN = 0.45        # seconds of sitting up at least
SEATED_FRACTION = 0.35   # share of the knockdown spent sitting up


def sim_seated_window(down_duration: float) -> float:
    return min(max(SEATED_MIN, down_duration * SEATED_FRACTION), max(0.0, down_duration - 0.3))


def head_vector(w) -> tuple[float, float]:
    fx, fy = w.forward()
    return (fx, fy) if getattr(w, "down_prone", False) else (-fx, -fy)


def ground_position(actor, victim) -> str:
    """'head', 'feet' or 'side' of a downed victim, or 'seated' when they are sitting up."""
    if getattr(victim, "sim_seated", False):
        return "seated"
    dx, dy = actor.x - victim.x, actor.y - victim.y
    d = math.hypot(dx, dy)
    if d < 1e-6:
        return "side"
    hx, hy = head_vector(victim)
    c = (dx * hx + dy * hy) / d
    if c > HEAD_COS:
        return "head"
    if c < -HEAD_COS:
        return "feet"
    return "side"


def behind_seated(actor, victim) -> bool:
    fx, fy = victim.forward()
    return (actor.x - victim.x) * fx + (actor.y - victim.y) * fy < 0.0


def handle_ground_action(sim, actor, victim, btn: str, sx: float, sy: float, sfx) -> bool:
    """Dispatch a button press against a downed (or seated) opponent. True when handled."""
    if btn not in ("A", "B", "X", "Y"):
        return False
    match = sim.match
    pos = ground_position(actor, victim)
    actor.ground_context = pos
    if btn == "X" and getattr(sim, "match_mode", "") in NO_SUBMISSION_MODES and pos != "seated":
        btn = "B"      # rumbles / ladder matches are won by elimination / the belt, not holds or covers
    if btn == "X" and pos == "seated" and getattr(sim, "match_mode", "") in NO_SUBMISSION_MODES:
        btn = "A"
    from combat_rules import can_use_pack05_ground_attack

    def leg_or_elbow():
        if can_use_pack05_ground_attack(actor, "LEG DROP"):
            actor.trigger_leg_drop(victim, sfx)
        else:
            actor.trigger_elbow_drop(victim, sfx)

    if pos == "seated":
        if btn == "A" or (btn == "X" and not behind_seated(actor, victim)):
            match.try_hair_pullup(actor, victim, sfx)
        elif btn == "X":
            match.try_midmatch_submission(actor, victim, sim.ring, sfx, force_move="CAMEL CLUTCH",
                                          callouts=sim.callouts)
        elif btn == "B":
            actor.trigger_stomp(victim, sfx)
        else:
            actor.trigger_elbow_drop(victim, sfx)
    elif pos == "head":
        if btn == "A":
            match.try_hair_pullup(actor, victim, sfx)
        elif btn == "B":
            actor.trigger_fist_drop(victim, sfx)
        elif btn == "X":
            match.try_midmatch_submission(actor, victim, sim.ring, sfx, force_move="CAMEL CLUTCH",
                                          callouts=sim.callouts)
        else:
            actor.trigger_elbow_drop(victim, sfx)
    elif pos == "feet":
        if btn == "A":
            actor.trigger_stomp(victim, sfx)
        elif btn == "B":
            actor.trigger_knee_drop(victim, sfx)
        elif btn == "X":
            match.try_midmatch_submission(actor, victim, sim.ring, sfx, force_move="BOSTON CRAB",
                                          callouts=sim.callouts)
        else:
            leg_or_elbow()
    else:  # side
        if btn == "A":
            actor.trigger_stomp(victim, sfx)
        elif btn == "B":
            actor.trigger_elbow_drop(victim, sfx)
        elif btn == "X":
            match.try_pin(actor, victim, sfx)
        else:
            leg_or_elbow()
    if btn in ("A", "B", "Y") and hasattr(sim, "telemetry"):
        sim.telemetry.strikes_started += 1
    return True
