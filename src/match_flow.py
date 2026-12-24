"""WRC32 match flow: set a man up, then the big move, then it is his turn.

Real matches run in short passages: a few blows and holds that hurt a man but leave him on his feet, then
one high-impact move, a sell, and the other man fights back. The 3D game went lock-up, throw, get up, repeat,
with a fall every seven seconds.

  set-up     strikes and standing clinch moves (Knee Lift, Clubbing Forearm, European Uppercut, Headbutt, ...)
             add to `flow_setup` on the man taking them. He stays up, dazed for a moment: X on him goes straight
             to the next one, with no new lock-up.
  big move   at SET_UP or more the next grapple move is a big one, a class above what his damage alone allows.
             Before that X only gives another set-up move. A big move spends the set-up.
  his turn   the man who took it is fired up: he starts the next lock-up ahead. Landing anything on a man also
             wipes out what he had built up.
  comeback   (WRC39.2) damage taken without an answer builds `flow_beat`; what he lands himself takes it down.
             At BEATEN he fires up as soon as he is free: for COMEBACK_S his blows set the other man up faster
             and fill his meter faster, he starts every lock-up ahead, and he is harder to set up. A big move
             on him ends it. Both men can have one, as often as the match earns it.
"""
from __future__ import annotations

SET_UP = (2.8, 2.4, 1.8)      # set-up needed for a big move on a fresh / worn / beaten man: matches build
SETUP_MAX = 4.0
SETUP_FADE_S = 12.0            # it is gone this long after the last blow
CPU_TAKEDOWN = 0.4            # the CPU goes through with this share of its light takedowns
TAKEDOWN_REST_S = 24.0         # A gives a takedown only when he has not been down this lately
METER_GAIN = 0.75             # the special meter fills slower: the set-up moves give it more chances to
DAZE_S = 1.45                 # a set-up move leaves him dazed on his feet this long
SHAKE_OFF_S = 0.12            # a player's button press while dazed takes this off it
DAZE_STRIKE_S = 0.95          # a light blow on a dazed man keeps him so at least this long
FIRED_UP_S = 14.0             # how long after getting hit with a big move he can cash it in
FIRED_UP_LEAD = 0.70          # his head start in the next lock-up (of a bar that ends at 1.0)

BEATEN = 16.0                 # damage taken, less damage given, that brings a comeback
BEATEN_FROM = 25.0            # and he must be hurt: nobody makes a comeback while he is fresh
BEATEN_EARLY = 0.6            # a taunt or a counter brings it on from this share
COMEBACK_S = 9.0
COMEBACK_REST_S = 35.0        # from the start of one to the start of his next
COMEBACK_LEAD = 0.75          # head start in each lock-up of the comeback
COMEBACK_SETUP = 1.6          # his blows set the other man up this much faster, and he is set up slower
COMEBACK_DAZE_S = 1.2         # each blow of his rocks the other man this long
COMEBACK_SHRUG = 0.45         # what a blow that he shrugs off still costs him
COMEBACK_METER = 1.5          # his special meter fills faster

# name -> (timing it borrows, damage). They leave both men standing.
NEW_MOVES = {"KNEE LIFT": ("HEADBUTT", 3.0), "CLUBBING FOREARM": ("HEADBUTT", 2.8), "EUROPEAN UPPERCUT": ("HEADBUTT", 3.2)}
STANDING = frozenset(NEW_MOVES) | {"HEADBUTT", "ATOMIC DROP", "EYE RAKE"}
SETUP_KIT = {
    "powerhouse": ("KNEE LIFT", "CLUBBING FOREARM", "HEADBUTT"),
    "technician": ("EUROPEAN UPPERCUT", "KNEE LIFT", "ATOMIC DROP"),
    "showstopper": ("EUROPEAN UPPERCUT", "KNEE LIFT", "CLUBBING FOREARM"),
    "brawler": ("HEADBUTT", "KNEE LIFT", "CLUBBING FOREARM"),
    "dirty_heel": ("CLUBBING FOREARM", "KNEE LIFT", "ATOMIC DROP"),
}


def register() -> None:
    """Give the new moves an entry in every engine table their timing donor is in."""
    import dataclasses
    import combat_rules
    import grapple_moves_v2 as G
    import move_engine as ME
    from moves import MOVE_DEFS
    for name, (base, dmg) in NEW_MOVES.items():
        MOVE_DEFS.setdefault(name, dict(MOVE_DEFS[base], dmg=dmg, kind="headbutt"))
        if name not in G.PAIRED_MOVE_SPECS and base in G.PAIRED_MOVE_SPECS:
            G.PAIRED_MOVE_SPECS[name] = dataclasses.replace(G.PAIRED_MOVE_SPECS[base], move_id=name)
        for mod in (ME, combat_rules, G):
            for table in list(vars(mod).values()):
                if isinstance(table, dict) and base in table and name not in table and table is not G.PAIRED_MOVE_SPECS:
                    table[name] = table[base]


def _now(w) -> float:
    return float(getattr(w, "proto_clock", 0.0))


def setup_of(w) -> float:
    if _now(w) - float(w.__dict__.get("flow_t", -99.0)) > SETUP_FADE_S:
        return 0.0
    return float(w.__dict__.get("flow_setup", 0.0))


def is_set_up(w) -> bool:
    import prototype as PR
    return setup_of(w) >= SET_UP[PR.damage_phase(w)]


def announce(w, manager) -> None:
    """Tell the player when a CPU opponent has been set up for the big move."""
    ready = is_set_up(w)
    if ready and not w.__dict__.get("flow_ready") and getattr(w, "control", "") == "CPU" \
            and w.__dict__.get("flow_by_human"):
        manager.flash_banner(f"{w.name} IS SET UP: GO FOR THE BIG MOVE!", 1.0)
    w.__dict__["flow_ready"] = ready


def surging(w) -> bool:
    """He is making his comeback."""
    return float(getattr(w, "comeback_surge_timer", 0.0)) > 0.0


def took(victim, attacker, dmg: float) -> None:
    """Damage: it builds the victim's comeback and uses up the attacker's."""
    victim.__dict__["flow_beat"] = float(victim.__dict__.get("flow_beat", 0.0)) + dmg
    if attacker is not None:
        attacker.__dict__["flow_beat"] = max(0.0, float(attacker.__dict__.get("flow_beat", 0.0)) - dmg)


def comeback_due(w, share: float = 1.0) -> bool:
    return (float(w.__dict__.get("flow_beat", 0.0)) >= BEATEN * share * float(getattr(w, "diff_beaten", 1.0)) and not surging(w)
            and float(w.damage) >= BEATEN_FROM and _now(w) - float(w.__dict__.get("flow_comeback", -99.0)) >= COMEBACK_REST_S)


def start_comeback(w, opp=None) -> None:
    w.__dict__["flow_comeback"] = w.__dict__["flow_fired"] = _now(w)
    w.__dict__["flow_beat"] = w.__dict__["flow_setup"] = 0.0
    w.comeback_surge_timer = COMEBACK_S
    w.stamina = min(100.0, float(getattr(w, "stamina", 100.0)) + 25.0)
    if opp is not None:
        opp.__dict__["flow_fired"] = -99.0            # not his turn any more
        if getattr(opp, "control", "") == "CPU":      # he is taken aback
            opp.ai_attack_cooldown = max(float(getattr(opp, "ai_attack_cooldown", 0.0)), 1.1)


def add(attacker, victim, amount: float) -> None:
    amount *= (COMEBACK_SETUP if surging(attacker) else 1.0) / (COMEBACK_SETUP if surging(victim) else 1.0)
    victim.__dict__["flow_setup"] = min(SETUP_MAX, setup_of(victim) + amount)
    victim.__dict__["flow_t"] = _now(victim)
    victim.__dict__["flow_by_human"] = getattr(attacker, "control", "") != "CPU"
    attacker.__dict__["flow_setup"] = 0.5 * setup_of(attacker)      # half of what the other man had built is gone


def spend(attacker, victim) -> None:
    """A big move landed."""
    attacker.__dict__["flow_setup"] = victim.__dict__["flow_setup"] = 0.0
    victim.__dict__["flow_fired"] = _now(victim)
    if surging(victim):
        victim.comeback_surge_timer = 0.0            # cut off


def cpu_urgency(w) -> None:
    """A fired-up CPU does not wait for its next chance."""
    if fired_up(w) or surging(w):
        w.ai_attack_cooldown = min(float(getattr(w, "ai_attack_cooldown", 0.0)), 0.22)
        w.proto_next_lockup = 0.0


def lockup_lead(it, manager=None) -> float:
    """Where the lock-up's bar starts (+ : p1 ahead): the man who took the last big move fights back."""
    lead = 0.0
    for w, sign in ((it.p1, 1.0), (it.p2, -1.0)):
        if _now(w) - float(w.__dict__.get("flow_fired", -99.0)) <= FIRED_UP_S:
            lead += sign * FIRED_UP_LEAD
            w.__dict__["flow_fired"] = -99.0
            if manager is not None and not surging(w):
                manager.flash_banner(f"{w.name} FIGHTS BACK!", 0.9)
        elif surging(w):
            lead += sign * COMEBACK_LEAD
    return lead


def _kit(attacker):
    import prototype as PR
    return SETUP_KIT.get(PR.archetype_of(attacker), SETUP_KIT["brawler"])


def setup_move(attacker) -> str:
    """His next standing move, in turn."""
    kit = _kit(attacker)
    return kit[int(attacker.__dict__.get("flow_n", 0)) % len(kit)]


def choose(btn: str, defender, attacker) -> tuple[str, str]:
    """(move, success tier) for a lock-up button.

    set up:      every button gives a big move, X the biggest.
    not set up:  B / X hurt him on his feet; A is a quick takedown. The stick changes neither (a player
                 walking into the lock-up is holding it toward his man)."""
    import prototype as PR
    if btn == "Y" or attacker is None or defender is None or (btn == "X" and float(getattr(attacker, "momentum", 0.0)) >= 100.0):
        return PR.grapple_move(btn, defender, attacker)
    ph = PR.damage_phase(defender)
    if is_set_up(defender):
        return PR.grapple_move(btn, defender, attacker, phase=min(2, ph + (1 if btn in ("X", "TX", "TB") else 0)))[0], "weak"
    if btn in ("A", "TA") and _now(defender) - float(defender.__dict__.get("flow_down", -99.0)) > TAKEDOWN_REST_S:
        light = (PR.grapple_move(b, defender, attacker, phase=0)[0] for b in (btn, "A", "TB", "B"))
        return next((m for m in light if m not in STANDING and m != "CHOKEHOLD"), "SNAPMARE"), "weak"
    # (a man who has just been down is worked over on his feet, not taken straight down again)
    return (_kit(attacker)[1] if btn in ("B", "TB") else setup_move(attacker)), "weak"


def before_move(victim, name: str) -> None:
    """A grapple move starts: is it the big one?"""
    if victim is not None:
        victim.__dict__["flow_big"] = name not in STANDING and name != "IRISH WHIP" and is_set_up(victim)


def after_move(attacker, victim, name: str) -> None:
    """A grapple move ended (sim_grapple._after_move)."""
    if name == "IRISH WHIP":
        return
    if name in STANDING:
        add(attacker, victim, 1.0)
        attacker.__dict__["flow_n"] = int(attacker.__dict__.get("flow_n", 0)) + 1
        if surging(victim):
            return                                 # WRC39: he shakes it off and keeps coming
        if str(victim.state) in ("hit", "idle", "dizzy") and not victim.outside_ring:
            victim.dizzy_timer = max(float(getattr(victim, "dizzy_timer", 0.0)) if victim.state == "dizzy" else 0.0, DAZE_S)
            if victim.state != "dizzy":
                victim.start_state("dizzy")
        return
    victim.__dict__["flow_down"] = _now(victim)
    if victim.__dict__.get("flow_big"):
        spend(attacker, victim)
    else:
        add(attacker, victim, 0.5)                 # a quick takedown
    victim.__dict__["flow_big"] = False


def shake_off(w) -> None:
    """A player mashes out of the daze: each press takes a little off it."""
    if str(w.state) == "dizzy" and getattr(w, "control", "") != "CPU":
        w.dizzy_timer = float(w.dizzy_timer) - SHAKE_OFF_S


def strike_floors(victim, heavy: bool) -> bool:
    """A blow puts a man down only when it finishes a passage: heavy, and he was well set up."""
    return heavy and setup_of(victim) >= SETUP_MAX - (0.7 if float(victim.damage) >= 42.0 else 0.0)


def fired_up(w) -> bool:
    return _now(w) - float(w.__dict__.get("flow_fired", -99.0)) <= FIRED_UP_S


def after_strike(attacker, victim, heavy: bool, was_dazed: bool) -> None:
    """A blow landed on a standing man."""
    if str(victim.state) == "fall":
        victim.__dict__["flow_down"] = _now(victim)
        spend(attacker, victim)
        return
    add(attacker, victim, 0.7 if heavy else 0.4)
    if (was_dazed or surging(attacker)) and str(victim.state) == "hit":       # WRC39: a comeback punch rocks him
        victim.dizzy_timer = COMEBACK_DAZE_S if surging(attacker) else DAZE_STRIKE_S
        victim.start_state("dizzy")


def after_hold(holder, victim) -> None:
    add(holder, victim, 0.8)
