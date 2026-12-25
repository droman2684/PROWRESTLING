"""CPU difficulty for the 3D game: EASY / NORMAL / HARD / LEGEND.

The base AI (ai_brain.AI_PROFILES) already varies its reaction time, guard chance and attack
rhythm by difficulty. On top of that, a level changes, only in matches with a human player and
only for the CPU-vs-human match-ups:

    act_gap      x the 3D CPU's pause between actions (sim_ai.ACT_GAP)
    cpu_damage   x the damage the human takes
    human_damage x the damage the CPU takes
    mash         the CPU's lock-up push against a human, as a share of the 6 / s a human is
                 credited at most (D2: 1.0 = parity)
    cpu_leverage chance the CPU also lands the timed leverage burst in a lock-up
    move_shift   added to the odds that a human's move on the CPU succeeds
    human_zone   x the width of the human's kick-out / hold-break window
    cpu_zone     x the width of the CPU's kick-out window against a human

The CPU's share of the player's tools (D1 - "same tools for both sides"):

    cpu_fin_button  chance the CPU uses the instant finisher button when its meter fills (rolled
                    once per full meter; otherwise its finisher urge is a lock-up, as before)
    cpu_taunt       chance the CPU's taunt over a downed man goes through (builds its meter)
    cpu_throw_rev   chance the CPU reverses a human's throw with a guard counter
    cpu_fin_rev     the same against the human's finisher (HARD / LEGEND only)
    cpu_counter     chance the CPU reads a human punch / kick and counters it (the player's
                    guard counter: the striker is rocked, the CPU gets +16 meter)
    cpu_comeback    > 0 = the CPU's taunts and counters bring its comeback on early, as the player's do
    cpu_beaten      x the beating it must take before its comeback (match_flow.BEATEN); every level has them

    cpu_roll        chance a downed CPU tries to roll out from under a drop, a stomp or a dive (mat_work; less the
                    more beaten it is; between two CPUs too)

A smarter CPU (D3):

    counter_window  seconds the player's guard counter stays open after a CPU strike starts
    guard_whiff     seconds a guard tap with no strike to read locks the counter out (no spamming)
    cpu_adapt       how hard the CPU adapts when its strikes keep getting countered (it goes to
                    the lock-up instead); 0 = never
    cpu_react_block x the CPU's chance of getting its guard up against a strike already coming
    cpu_tier_lift   tiers added to the CPU's lock-up move cap for the match's act (1 = its big
                    moves come out a whole act sooner, the way a player's do from the bell)
    cpu_aggr        added to the CPU's lock-up aggression (it reaches for bigger moves)
    ctr_rest        seconds after any CPU counter (strike, throw, hold or move) before its next one
    cpu_hold_counter  chance a CPU in a hold goes for the reversal on each beat (chain wrestling)
    fin_window      seconds into a finisher that the victim (either side) can still reverse it
                    with the guard: 0 = finishers can't be reversed (EASY / NORMAL)

CUSTOM (D4): three dials, 0-100, each blending its knobs between the four levels (0 = EASY,
33 = NORMAL, 67 = HARD, 100 = LEGEND):

    skill        how well the CPU plays: speed, counters, reversals, lock-up push, adapting
    aggression   how hard it goes: bigger moves sooner, and how hard it hits
    assist       help for the player (100 = EASY's help, 0 = LEGEND's): kick-out and counter
                 windows, move odds, finisher reversals, damage taken by the CPU

The base AI's tables (keyed by level name) use the level nearest the skill dial. Saved in
game_settings.json ("difficulty3d_custom").

CPU-vs-CPU matches are never touched, so tests and simulated cards
play exactly as before. The exhibition's choice is stored in game_settings.json ("difficulty3d").
"""
from __future__ import annotations

import json
from pathlib import Path

LEVELS = ("EASY", "NORMAL", "HARD", "LEGEND")
CUSTOM = "CUSTOM"
CHOICES = LEVELS + (CUSTOM,)
DEFAULT = "NORMAL"
SETTINGS_KEY = "difficulty3d"
CUSTOM_KEY = "difficulty3d_custom"
DIALS = ("skill", "aggression", "assist")
DIAL_LABELS = {"skill": "CPU SKILL", "aggression": "CPU AGGRESSION", "assist": "PLAYER ASSIST"}
DIAL_DEFAULT = {"skill": 67, "aggression": 50, "assist": 33}     # about HARD
DIAL_STEP = 10
SKILL_KNOBS = ("act_gap", "mash", "cpu_leverage", "cpu_rev_prob", "cpu_fin_button", "cpu_taunt", "cpu_throw_rev",
               "cpu_fin_rev", "cpu_counter", "cpu_comeback", "cpu_adapt", "cpu_react_block", "cpu_hold_counter", "ctr_rest",
               "cpu_zone", "cpu_beaten", "cpu_roll")
AGGRESSION_KNOBS = ("cpu_aggr", "cpu_tier_lift", "cpu_damage")
ASSIST_KNOBS = ("human_damage", "move_shift", "human_zone", "counter_window", "guard_whiff", "fin_window")
def _settings_path() -> Path:
    try:
        from app_paths import get_user_data_path
        return Path(get_user_data_path("game_settings.json"))
    except Exception:
        return Path(__file__).resolve().parents[1] / "game_settings.json"


_NEUTRAL: dict[str, float] = {
    "act_gap": 1.00, "cpu_damage": 1.00, "human_damage": 1.00, "mash": 1.00, "cpu_leverage": 0.0,
    "move_shift": 0.00, "human_zone": 1.00, "cpu_zone": 1.00, "cpu_rev_prob": 0.14,
    "cpu_fin_button": 0.0, "cpu_taunt": 0.0, "cpu_throw_rev": 0.0, "cpu_fin_rev": 0.0,
    "cpu_counter": 0.0, "cpu_comeback": 0.0, "cpu_beaten": 1.0, "cpu_roll": 0.35,
    "counter_window": 0.30, "guard_whiff": 0.0, "cpu_adapt": 0.0, "cpu_react_block": 1.0,
    "cpu_tier_lift": 0, "cpu_aggr": 0.0, "fin_window": 0.24, "cpu_hold_counter": 0.30, "ctr_rest": 0.0,
}

# NORMAL: an even fight for a casual player. WRC30.3 made it so by raising every CPU counter, and a player had a
# third of his attacks turned round; WRC31.2 has the CPU win with its own lock-ups and moves instead, and counter
# rarely (about one attack in twelve, never twice within ctr_rest). WRC32: retuned for the set-up / big-move flow. Measured by tools/difficulty_bench.py.
TUNING: dict[str, dict[str, float]] = {
    "EASY":   {"act_gap": 1.55, "cpu_damage": 0.70, "human_damage": 1.26, "mash": 0.40, "cpu_leverage": 0.0,
               "move_shift": 0.08, "human_zone": 1.25, "cpu_zone": 0.80, "cpu_rev_prob": 0.04,
               "cpu_fin_button": 0.0, "cpu_taunt": 0.0, "cpu_throw_rev": 0.0, "cpu_fin_rev": 0.0,
               "cpu_counter": 0.0, "cpu_comeback": 0.0, "cpu_beaten": 1.0, "counter_window": 0.36, "guard_whiff": 0.0,
               "cpu_adapt": 0.0, "cpu_react_block": 0.4, "cpu_tier_lift": 0, "cpu_aggr": 0.0, "fin_window": 0.0, "cpu_hold_counter": 0.04, "cpu_roll": 0.12, "ctr_rest": 20.0},
    "NORMAL":  {"act_gap": 0.52, "cpu_damage": 1.32, "human_damage": 0.80, "mash": 1.0, "cpu_leverage": 0.72,
               "move_shift": -0.02, "human_zone": 0.8, "cpu_zone": 1.43, "cpu_rev_prob": 0.1,
               "cpu_fin_button": 0.9, "cpu_taunt": 0.89, "cpu_throw_rev": 0.1, "cpu_fin_rev": 0.0,
               "cpu_counter": 0.12, "cpu_comeback": 0.87, "cpu_beaten": 1.0, "counter_window": 0.24, "guard_whiff": 0.3,
               "cpu_adapt": 0.3, "cpu_react_block": 1.2, "cpu_tier_lift": 1, "cpu_aggr": 0.34, "fin_window": 0.0, "cpu_hold_counter": 0.18, "cpu_roll": 0.30, "ctr_rest": 12.0},
    "HARD":    {"act_gap": 0.4, "cpu_damage": 1.72, "human_damage": 0.60, "mash": 1.09, "cpu_leverage": 0.89,
               "move_shift": -0.28, "human_zone": 0.55, "cpu_zone": 2.45, "cpu_rev_prob": 0.63,
               "cpu_fin_button": 1.0, "cpu_taunt": 1.0, "cpu_throw_rev": 0.47, "cpu_fin_rev": 0.68,
               "cpu_counter": 0.53, "cpu_comeback": 1.0, "cpu_beaten": 1.8, "counter_window": 0.088, "guard_whiff": 0.68,
               "cpu_adapt": 1.0, "cpu_react_block": 3.7, "cpu_tier_lift": 1, "cpu_aggr": 0.43, "fin_window": 0.18, "cpu_hold_counter": 0.57, "cpu_roll": 0.50, "ctr_rest": 7.0},
    "LEGEND": {"act_gap": 0.35, "cpu_damage": 1.90, "human_damage": 0.58, "mash": 1.13, "cpu_leverage": 0.93,
               "move_shift": -0.36, "human_zone": 0.43, "cpu_zone": 2.9, "cpu_rev_prob": 0.74,
               "cpu_fin_button": 1.0, "cpu_taunt": 1.0, "cpu_throw_rev": 0.59, "cpu_fin_rev": 0.78,
               "cpu_counter": 0.60, "cpu_comeback": 1.0, "cpu_beaten": 2.2, "counter_window": 0.08, "guard_whiff": 0.78,
               "cpu_adapt": 1.0, "cpu_react_block": 4.4, "cpu_tier_lift": 1, "cpu_aggr": 0.50, "fin_window": 0.14, "cpu_hold_counter": 0.70, "cpu_roll": 0.65, "ctr_rest": 4.0},
}

BLURB = {
    "EASY": "Slower CPU, lighter hits, easy kick-outs",
    "NORMAL": "An even fight: the CPU hits back and goes for the pin",
    "HARD": "Quicker CPU, harder hits, tougher lock-ups",
    "LEGEND": "Relentless CPU, small kick-out windows",
}


BLURB[CUSTOM] = "Your own mix: skill / aggression / assist"


def choice(name) -> str:
    """A menu choice: one of the four levels or CUSTOM."""
    n = str(name or "").strip().upper()
    return n if n in CHOICES else DEFAULT


def normalize(name) -> str:
    """The named level for tables keyed by level (CUSTOM: the level nearest its skill dial)."""
    n = choice(name)
    if n == CUSTOM:
        return LEVELS[max(0, min(3, int(round(load_dials()["skill"] / 100.0 * 3))))]
    return n


def _blend(knob: str, pos: float) -> float:
    """A knob's value `pos` (0-1) of the way from EASY to LEGEND, through NORMAL and HARD."""
    x = max(0.0, min(1.0, pos)) * 3.0
    i = min(2, int(x))
    a, b = TUNING[LEVELS[i]][knob], TUNING[LEVELS[i + 1]][knob]
    return a + (b - a) * (x - i)


def custom_tuning(dials: dict | None = None) -> dict[str, float]:
    d = dict(DIAL_DEFAULT, **(dials or load_dials()))
    t = dict(_NEUTRAL)
    for knob in SKILL_KNOBS:
        t[knob] = _blend(knob, d["skill"] / 100.0)
    for knob in AGGRESSION_KNOBS:
        t[knob] = _blend(knob, d["aggression"] / 100.0)
    for knob in ASSIST_KNOBS:
        t[knob] = _blend(knob, 1.0 - d["assist"] / 100.0)
    t["cpu_tier_lift"] = int(round(t["cpu_tier_lift"]))
    return t


def tuning(name) -> dict[str, float]:
    n = choice(name)
    return custom_tuning() if n == CUSTOM else TUNING[n]


def _read_settings() -> dict:
    try:
        sp = _settings_path()
        return json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else {}
    except Exception:
        return {}


def _write_settings(key: str, value) -> None:
    try:
        sp = _settings_path()
        data = _read_settings()
        data[key] = value
        sp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass


def saved() -> str:
    return choice(_read_settings().get(SETTINGS_KEY))


def save(name: str) -> str:
    name = choice(name)
    _write_settings(SETTINGS_KEY, name)
    return name


def load_dials() -> dict[str, int]:
    raw = _read_settings().get(CUSTOM_KEY) or {}
    out = {}
    for k in DIALS:
        try:
            out[k] = max(0, min(100, int(raw.get(k, DIAL_DEFAULT[k]))))
        except Exception:
            out[k] = DIAL_DEFAULT[k]
    return out


def save_dials(dials: dict) -> dict[str, int]:
    d = {k: max(0, min(100, int(dials.get(k, DIAL_DEFAULT[k])))) for k in DIALS}
    _write_settings(CUSTOM_KEY, d)
    return d


def adjust_dial(dial: str, step: int) -> dict[str, int]:
    d = load_dials()
    d[dial] = max(0, min(100, d[dial] + int(step) * DIAL_STEP))
    return save_dials(d)


def label(sim) -> str:
    """What the menus show for a match's difficulty (CUSTOM stays CUSTOM)."""
    return str(getattr(sim, "diff_choice", None) or getattr(sim, "ai_difficulty", DEFAULT))


def cycle(name: str, step: int = 1) -> str:
    return CHOICES[(CHOICES.index(choice(name)) + step) % len(CHOICES)]


def _is_human(w) -> bool:
    return str(getattr(w, "control", "CPU")) != "CPU"


TAG_DAMAGE = 1.25     # WRC39: x the damage everyone takes in a tag match: there are two fresh men a side to beat


def apply(sim, name) -> str:
    """Set a match's difficulty (at the start, or mid-match from the pause menu)."""
    picked = choice(name)
    name = normalize(picked)                  # the base AI's tables only know the four levels
    sim.ai_difficulty = name
    sim.diff_choice = picked
    if getattr(sim, "match", None) is not None:
        sim.match.ai_difficulty = name
    ws = list(getattr(sim, "wrestlers", ()))
    t = tuning(picked) if any(_is_human(w) for w in ws) else _NEUTRAL
    for w in ws:
        base = w.__dict__.get("diff_base_dmg_scale")
        if base is None:
            base = float(getattr(w, "sim_dmg_scale", 1.0)) * (TAG_DAMAGE if getattr(getattr(sim, "ring", None), "tag_team", False) else 1.0)
            w.__dict__["diff_base_dmg_scale"] = base
        human = _is_human(w)
        w.sim_dmg_scale = base * (t["cpu_damage"] if human else t["human_damage"])
        w.diff_gap = 1.0 if human else t["act_gap"]
        w.diff_move_shift = 0.0 if human else t["move_shift"]
        w.diff_zone = t["human_zone"] if human else t["cpu_zone"]
        w.diff_rev_prob = 0.0 if human else t["cpu_rev_prob"]
        for knob in ("cpu_fin_button", "cpu_taunt", "cpu_throw_rev", "cpu_fin_rev", "cpu_counter", "cpu_comeback",
                     "cpu_adapt", "cpu_roll"):
            setattr(w, "diff_" + knob[4:], 0.0 if human else float(t[knob]))
        w.diff_react_block = 1.0 if human else float(t["cpu_react_block"])
        w.diff_tier_lift = 0 if human else int(t["cpu_tier_lift"])
        w.diff_aggr = 0.0 if human else float(t["cpu_aggr"])
        w.diff_fin_window = float(t["fin_window"])
        w.diff_hold_counter = None if human else float(t["cpu_hold_counter"])
        w.diff_ctr_rest = 0.0 if human else float(t["ctr_rest"])
        w.diff_ctr_window = float(t["counter_window"]) if human else _NEUTRAL["counter_window"]
        w.diff_guard_whiff = float(t["guard_whiff"]) if human else 0.0
        w.diff_beaten = 1.0 if human else float(t["cpu_beaten"])
        w.diff_mash = 1.0 if human else float(t["mash"])
        w.diff_leverage = 0.0 if human else float(t["cpu_leverage"])
    return picked


is_human = _is_human

# WRC39.3: a CPU making its comeback on a player goes at him at least this hard, whatever the level (on EASY it
# hardly landed a blow, so there was nothing to come back from). It is back to its level when the comeback ends.
COMEBACK_GAP, COMEBACK_MASH, COMEBACK_LEVERAGE, COMEBACK_DAMAGE = 0.52, 1.05, 0.7, 1.35


def comeback(w, opp, on: bool) -> None:
    held = w.__dict__.pop("diff_held", None)
    for who, key, was, now in held or ():
        if getattr(who, key, None) == now:             # (a level picked from the pause menu stays)
            setattr(who, key, was)
    if not on or opp is None or _is_human(w) or not _is_human(opp):
        return
    floor = float(opp.__dict__.get("diff_base_dmg_scale", opp.sim_dmg_scale)) * COMEBACK_DAMAGE
    want = [(w, "diff_gap", min(float(w.diff_gap), COMEBACK_GAP)), (w, "diff_mash", max(float(w.diff_mash), COMEBACK_MASH)),
            (w, "diff_leverage", max(float(w.diff_leverage), COMEBACK_LEVERAGE)),
            (opp, "sim_dmg_scale", max(float(opp.sim_dmg_scale), floor))]
    w.__dict__["diff_held"] = [(who, key, getattr(who, key), v) for who, key, v in want]
    for who, key, v in want:
        setattr(who, key, v)


def may_counter(w) -> bool:
    """WRC31.2: a CPU counters a player, then has to take some before it can again. The four kinds of counter
    each rolled on their own, so together they stopped a third of a player's attacks on NORMAL."""
    rest = float(getattr(w, "diff_ctr_rest", 0.0))
    return rest <= 0.0 or float(getattr(w, "proto_clock", 0.0)) - float(w.__dict__.get("proto_ctr_at", -99.0)) >= rest


def note_counter(w) -> None:
    w.__dict__["proto_ctr_at"] = float(getattr(w, "proto_clock", 0.0))


def move_shift(attacker, defender) -> float:
    """Added to a human attacker's move odds against a CPU defender."""
    if _is_human(attacker) and not _is_human(defender):
        return float(getattr(defender, "diff_move_shift", 0.0))
    return 0.0


def zone_scale(attacker, victim) -> float:
    """x the kick-out window of `victim`: only human-vs-CPU pins and holds are scaled."""
    if attacker is None or victim is None or _is_human(attacker) == _is_human(victim):
        return 1.0
    return float(getattr(victim, "diff_zone", 1.0))


def mash_mult(name) -> float:
    return tuning(name)["mash"]


def cpu_mash(w, level) -> float:
    """The CPU's lock-up push share for `w` (its own knob once a match has applied a level)."""
    v = getattr(w, "diff_mash", None)
    return float(v) if v is not None else mash_mult(level)


def cpu_leverage_chance(w, level) -> float:
    v = getattr(w, "diff_leverage", None)
    return float(v) if v is not None else tuning(level)["cpu_leverage"]
