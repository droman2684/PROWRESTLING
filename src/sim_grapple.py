"""SIM3D grappling rules: hidden-timing lock-up and the move success / reversal model.

Pure functions (no pygame, deterministic given the rng) so they unit-test cleanly. The match code
in match_manager.py calls these when the match runs in the SIM3D style; Classic never does.

Lock-up (collar-and-elbow tie-up)
---------------------------------
After the chest clash both wrestlers are tied up. A hidden window opens WINDOW_OPEN s later and
closes WINDOW_CLOSE s later. Pressing a move button:
  * before the window opens  -> "early": you lose priority this lock-up;
  * inside the window        -> scored by distance from the sweet spot (window centre);
  * nobody presses in time   -> stalemate at STALEMATE_T: the tie-up breaks.
The closer press wins. Presses within TIE_EPS of each other are settled by power, technique and
stamina, never by who was processed first. No mashing, no meter.

Move success
------------
Moves come in tiers (weak / medium / strong / finisher). Whether the winner's move lands depends
on how worn down the defender is versus what the tier needs, shifted by the size/power matchup.
A strong move on a fresh opponent mostly fails, and a failed move is countered by the defender's
weak move. That is what makes matches build from weak to strong naturally.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

# --- Lock-up timing (seconds after the chest clash) ------------------------------------------
WINDOW_OPEN = 0.16
WINDOW_CLOSE = 0.46
SWEET = (WINDOW_OPEN + WINDOW_CLOSE) * 0.5
TIE_EPS = 0.5 / 60.0                  # presses on the same tick count as equally accurate
STALEMATE_T = 0.85                    # nobody committed: break the tie-up

TIERS = ("weak", "medium", "strong", "finisher")

# Wear each tier needs before it reliably lands (0 = fresh, 1 = exhausted / beaten).
TIER_NEED = {"weak": -1.0, "medium": 0.26, "strong": 0.50, "finisher": 0.70}
TIER_SLOPE = 9.0                      # how sharply success rises once the need is met
FLOOR = {"weak": 0.97, "medium": 0.10, "strong": 0.04, "finisher": 0.02}   # always some chance
CEIL = 0.96


@dataclass(frozen=True)
class Press:
    """One lock-up input: time since the clash, the button, and the stick at the press."""
    t: float
    btn: str
    sx: float = 0.0
    sy: float = 0.0


def classify_press(t: float) -> str:
    if t < WINDOW_OPEN:
        return "early"
    if t <= WINDOW_CLOSE:
        return "in_window"
    return "late"


def press_error(t: float) -> float:
    return abs(t - SWEET)


def tiebreak_score(w) -> float:
    """Who wins two equally timed presses: power, technique (speed), grapple skill and condition."""
    stamina = getattr(w, "stamina", 100.0) / 100.0
    wear = getattr(w, "damage", 0.0) / 100.0
    try:
        from ratings import grapple_advantage_mult
        g_adv = grapple_advantage_mult(w)
    except Exception:
        g_adv = 1.0
    return (getattr(w, "power_mult", 1.0) * 0.6 + getattr(w, "speed_mult", 1.0) * 0.4) * g_adv + stamina * 0.3 - wear * 0.5


def resolve_lockup(p1, p2, press1: Press | None, press2: Press | None, rng) -> tuple[str, object | None]:
    """Decide a lock-up. Returns (outcome, winner): outcome is "win", "stalemate" or "shove";
    for "shove" the winner is the wrestler who shoves the early presser away."""
    k1 = classify_press(press1.t) if press1 else None
    k2 = classify_press(press2.t) if press2 else None
    v1 = k1 == "in_window"
    v2 = k2 == "in_window"
    if v1 and v2:
        e1, e2 = press_error(press1.t), press_error(press2.t)
        if abs(e1 - e2) <= TIE_EPS:
            s1, s2 = tiebreak_score(p1), tiebreak_score(p2)
            if abs(s1 - s2) < 1e-9:
                return "win", (p1 if rng.random() < 0.5 else p2)
            return "win", (p1 if s1 > s2 else p2)
        return "win", (p1 if e1 < e2 else p2)
    if v1:
        return "win", p1
    if v2:
        return "win", p2
    if k1 == "early" and k2 != "early":
        return "shove", p2
    if k2 == "early" and k1 != "early":
        return "shove", p1
    return "stalemate", None


def wear(w) -> float:
    """0 (fresh) .. 1 (spent): damage dominates, low stamina and dizziness add to it."""
    dmg = getattr(w, "damage", 0.0) / 100.0
    stam = 1.0 - getattr(w, "stamina", 100.0) / 100.0
    dizzy = 0.15 if getattr(w, "state", "") == "dizzy" else 0.0
    return max(0.0, min(1.0, dmg * 0.85 + stam * 0.20 + dizzy))


def size_edge(attacker, defender) -> float:
    """Power/mass matchup in wear units: lifting a heavier, stronger man needs more wear.
    RC1.5: Lighter wrestlers trying to hoist a fresh Super-Heavyweight face steeper lift resistance."""
    pa = getattr(attacker, "power_mult", 1.0) * getattr(attacker, "mass", 1.0) ** 0.5
    pd = getattr(defender, "power_mult", 1.0) * getattr(defender, "mass", 1.0) ** 0.5
    edge = (pa - pd) * 0.25
    try:
        from ratings import is_super_heavy
        if is_super_heavy(defender) and not is_super_heavy(attacker):
            wc_a = str(getattr(attacker, "weight_class", "heavy") or "heavy").lower()
            if wc_a in ("cruiser", "cruiserweight", "light") and float(getattr(defender, "damage", 0.0)) < 28.0:
                edge -= 0.14
    except Exception:
        pass
    return max(-0.28, min(0.20, edge))


def success_chance(tier: str, attacker, defender) -> float:
    import difficulty3d
    shift = difficulty3d.move_shift(attacker, defender)      # 0 unless a human attacks a CPU off NORMAL
    if tier == "weak":
        p = FLOOR["weak"]
    else:
        need = TIER_NEED[tier] - size_edge(attacker, defender)
        x = (wear(defender) - need) * TIER_SLOPE
        p = max(FLOOR[tier], min(CEIL, 1.0 / (1.0 + math.exp(-x))))
    return p if not shift else max(0.05, min(0.99, p + shift))


def roll_success(tier: str, attacker, defender, rng) -> bool:
    return rng.random() < success_chance(tier, attacker, defender)


# --- CPU lock-up timing ------------------------------------------------------------------------
# (mean offset from the sweet spot, spread, chance of a nervous early press) by difficulty
CPU_TIMING = {
    "EASY": (0.10, 0.12, 0.22),
    "NORMAL": (0.05, 0.08, 0.12),
    "HARD": (0.02, 0.05, 0.06),
    "LEGEND": (0.00, 0.03, 0.03),
}


def cpu_press_time(difficulty: str, rng) -> float:
    mean, spread, early_p = CPU_TIMING.get(str(difficulty).upper(), CPU_TIMING["NORMAL"])
    if rng.random() < early_p:
        return rng.uniform(0.02, WINDOW_OPEN - 0.02)
    t = SWEET + mean * (1.0 if rng.random() < 0.5 else -1.0) + rng.gauss(0.0, spread)
    return max(0.0, t)


def cpu_pick_tier(attacker, defender, rng, aggression: float = 0.5) -> str:
    """Match psychology lite: pick the strongest tier that is likely to land, with some risk."""
    best = "weak"
    for tier in ("medium", "strong", "finisher"):
        if tier == "finisher" and getattr(attacker, "momentum", 0.0) < 100.0:
            continue
        p = success_chance(tier, attacker, defender)
        if p >= 0.70 - 0.25 * aggression:
            best = tier
    if best == "weak" and rng.random() < 0.08 * aggression:
        best = "medium"   # the occasional overreach that gets reversed
    return best


# =============================================================================================
# Interaction hooks (called from match_manager.Interaction when grapple_mode == "SIM").
# They run inside the pair frame (pair_frame.py), so the two wrestlers lie along local x and have
# classic "L"/"R" facing; the stick passed to on_button is already in that frame.
# =============================================================================================
SIM_MODE = "SIM"
BTN_TIER = {"A": "weak", "B": "medium", "X": "strong", "FIN": "finisher", "Y": "whip"}
TIER_BTN = {"weak": "A", "medium": "B", "strong": "X", "finisher": "FIN"}
TIER_TARGET_DAMAGE = {"weak": 0.0, "medium": 45.0, "strong": 72.0, "finisher": 90.0}
REAR_TIMEOUT = 1.0
SIM_TAP_DAMAGE = 70.0           # holds can only force a submission once the victim is this worn
REVERSAL_CHANCE = 0.65          # failed move: reversed into the defender's weak move (else blocked)
CPU_WHIP_CHANCE = 0.10
CPU_AGGRESSION = {"EASY": 0.25, "NORMAL": 0.5, "HARD": 0.65, "LEGEND": 0.78}


# CPU move pools per tier (front grapple), drawn from the registry so matches don't loop on the
# three kit slots. Context moves (corner, aerial, running, tag, fouls) are left to their contexts.
_CONTEXT_ONLY = {"CORNER 10-PUNCH", "FLYING CROSSBODY", "RUNNING BULLDOG", "LOU THESZ PRESS", "STINGER SPLASH",
                 "SUPERPLEX", "FROG SPLASH", "DOUBLE CLOTHESLINE", "HART ATTACK", "EYE RAKE", "LOW BLOW",
                 "CHOKEHOLD", "IRISH WHIP", "DIAMOND CUTTER"}
_POOLS: dict | None = None
RECENT_MEMORY = 3


def cpu_pools() -> dict:
    global _POOLS
    if _POOLS is None:
        from moves import MOVE_DEFS
        pools = {"weak": [], "medium": [], "strong": []}
        for name, md in MOVE_DEFS.items():
            if name in _CONTEXT_ONLY or md.get("kind") in ("aerial", "corner", "running", "tag"):
                continue
            t = md.get("tier", "neutral")
            if t == "neutral":
                pools["weak" if float(md.get("dmg", 4.0)) < 3.7 else "medium"].append(name)
            elif t == "heavy":
                pools["strong" if float(md.get("dmg", 5.0)) >= 5.0 else "medium"].append(name)
            elif t == "critical":
                pools["strong"].append(name)
        _POOLS = {k: sorted(v) for k, v in pools.items()}
    return _POOLS


def cpu_move(w, tier: str, it, manager, rng) -> str | None:
    """A varied move for a CPU wrestler: its kit slots plus the tier pool, avoiding recent moves."""
    if tier not in ("weak", "medium", "strong"):
        return None
    kit = []
    for slot_sx in (0.0, 1.0, -1.0):
        mv, _t = pick_move(it, w, None, TIER_BTN[tier], slot_sx * _fdir(w), manager)
        kit.append(mv)
    cands = [m for m in dict.fromkeys(kit + cpu_pools()[tier]) if m not in getattr(w, "sim_recent", [])]
    if it.grapple_stance == "rear":
        cands = [m for m in kit if m not in getattr(w, "sim_recent", [])] or kit
    return rng.choice(cands) if cands else None


def _remember(w, mv: str) -> None:
    rec = list(getattr(w, "sim_recent", []))[-(RECENT_MEMORY - 1):]
    rec.append(mv)
    w.sim_recent = rec


def _fdir(w) -> float:
    return 1.0 if w.facing == "R" else -1.0


def stick_variant(w, sx: float) -> str:
    """Direction picks the variant inside a tier: neutral -> A slot, toward -> B slot, away -> X slot."""
    d = sx * _fdir(w)
    if d > 0.4:
        return "B"
    if d < -0.4:
        return "X"
    return "A"


def pick_move(it, winner, loser, btn: str, sx: float, manager) -> tuple[str, str]:
    """(move name, success tier) for a winning press. Button = tier, stick = variant."""
    from moves import resolve_grapple_move
    from roster import ROSTER_BY_ID
    tier = BTN_TIER.get(btn, "weak")
    if tier == "whip":
        return "IRISH WHIP", "weak"
    if tier == "finisher" and getattr(winner, "momentum", 0.0) < 100.0:
        tier = "strong"
    if tier == "finisher":
        return "__FINISHER__", "finisher"
    use_sig = getattr(manager, "grapple_loadout_mode", "CLASSIC") == "SIGNATURE"

    def resolve(slot):
        return resolve_grapple_move(slot, 0.0, 0.0, wrestler_id=winner.roster_id,
                                    target_damage=TIER_TARGET_DAMAGE[tier],
                                    roster_entry=ROSTER_BY_ID.get(winner.roster_id),
                                    stance=it.grapple_stance, use_signature_loadout=use_sig)
    mv = resolve(stick_variant(winner, sx))
    if mv == "IRISH WHIP":       # some kits put the whip in a slot: fall back to the A slot
        mv = resolve("A")
    return mv, tier


def begin_tie(it, manager) -> None:
    """Approach finished: enter the hidden-timing tie-up (or the rear hold)."""
    it.phase = "tie"
    it.sim_tie_t = 0.0
    it.sim_presses = {}
    it.sim_cpu_plan = {}
    it.sim_rear_lead = None
    it.sim_result = ""
    if it.grapple_stance == "rear":
        p1, p2 = it.p1, it.p2
        it.sim_rear_lead = p1 if (p2.x - p1.x) * _fdir(p1) > 0.0 else p2
    diff = str(getattr(manager, "ai_difficulty", "NORMAL")).upper()
    for w in (it.p1, it.p2):
        if getattr(w, "control", "CPU") != "CPU":
            continue
        if it.sim_rear_lead is not None and w is not it.sim_rear_lead:
            continue
        other = it.p2 if w is it.p1 else it.p1
        t = it.rng.uniform(0.25, 0.55) if it.sim_rear_lead is not None else cpu_press_time(diff, it.rng)
        import sim_ai
        act = sim_ai.act_for(w, other, getattr(manager, "elapsed_s", 0.0))
        aggr = 0.5 * CPU_AGGRESSION.get(diff, 0.5) + 0.5 * sim_ai.ACT_AGGRESSION[act]
        aggr = min(1.0, aggr + float(getattr(w, "diff_aggr", 0.0)))          # difficulty (D3)
        tier = cpu_pick_tier(w, other, it.rng, aggr)
        cap = min(len(TIERS) - 1, TIERS.index(sim_ai.TIER_CAP[act]) + int(getattr(w, "diff_tier_lift", 0)))
        if TIERS.index(tier) > cap:
            tier = TIERS[cap]
        if it.rng.random() < CPU_WHIP_CHANCE:
            btn = "Y"
        else:
            btn = TIER_BTN[tier]
        sx = it.rng.choice((0.0, 1.0, -1.0)) * _fdir(w)
        it.sim_cpu_plan[id(w)] = (t, btn, sx, 0.0)
        if btn in ("A", "B", "X"):
            it.sim_cpu_move = getattr(it, "sim_cpu_move", {})
            it.sim_cpu_move[id(w)] = cpu_move(w, BTN_TIER[btn], it, manager, it.rng)
    for w in (it.p1, it.p2):
        w.pose_override = "grapple_lock"


def press(it, who, btn: str, sx: float, sy: float) -> None:
    """A lock-up input. Only the first press per wrestler counts (no mashing)."""
    if btn not in BTN_TIER or id(who) in it.sim_presses:
        return
    if it.sim_rear_lead is not None and who is not it.sim_rear_lead:
        return
    it.sim_presses[id(who)] = Press(it.sim_tie_t, btn, sx, sy)


def update_tie(it, dt: float, sfx, manager, callouts) -> None:
    it.sim_tie_t += dt
    for w in (it.p1, it.p2):
        plan = it.sim_cpu_plan.get(id(w))
        if plan is not None and id(w) not in it.sim_presses and it.sim_tie_t >= plan[0]:
            it.sim_presses[id(w)] = Press(it.sim_tie_t, plan[1], plan[2], plan[3])
        w.pose_override = "grapple_lock"
    t = it.sim_tie_t
    if it.sim_rear_lead is not None:
        lead = it.sim_rear_lead
        other = it.p2 if lead is it.p1 else it.p1
        pr = it.sim_presses.get(id(lead))
        if pr is not None:
            execute(it, lead, other, pr.btn, pr.sx, sfx, manager, callouts)
        elif t >= REAR_TIMEOUT:
            execute(it, lead, other, "A", 0.0, sfx, manager, callouts)
        return
    p1, p2 = it.p1, it.p2
    pr1, pr2 = it.sim_presses.get(id(p1)), it.sim_presses.get(id(p2))
    both = pr1 is not None and pr2 is not None
    if not (both or (t >= WINDOW_CLOSE and (pr1 or pr2)) or t >= STALEMATE_T):
        return
    outcome, w = resolve_lockup(p1, p2, pr1, pr2, it.rng)
    if outcome == "win":
        loser = p2 if w is p1 else p1
        pr = pr1 if w is p1 else pr2
        execute(it, w, loser, pr.btn, pr.sx, sfx, manager, callouts)
    elif outcome == "shove":
        early = p2 if w is p1 else p1
        shove(it, w, early, sfx, manager, callouts)
    else:
        it.sim_result = "stalemate"
        it._break_stalemate(sfx, manager, callouts=callouts)


def execute(it, winner, loser, btn: str, sx: float, sfx, manager, callouts) -> None:
    """The lock-up winner attempts the move: it lands, is reversed, or is blocked."""
    from animator import FloatingCallout
    mv, tier = pick_move(it, winner, loser, btn, sx, manager)
    chosen = getattr(it, "sim_cpu_move", {}).get(id(winner))
    if chosen and mv != "__FINISHER__" and mv != "IRISH WHIP":
        mv = chosen
    if mv not in ("__FINISHER__",):
        _remember(winner, mv)
    it.sim_last = (winner, loser, mv, tier)
    log = getattr(manager, "sim_log", None)
    entry = {"kind": "move", "t": getattr(manager, "elapsed_s", 0.0), "atk": winner.roster_id,
             "move": mv if mv != "__FINISHER__" else winner.finisher_name, "tier": tier}
    import difficulty3d
    against_cpu = difficulty3d.is_human(winner) and not difficulty3d.is_human(loser)
    if roll_success(tier, winner, loser, it.rng) or (against_cpu and not difficulty3d.may_counter(loser)):
        it.winner, it.loser = winner, loser
        if mv == "__FINISHER__":
            _finisher(it, winner, loser, sx, sfx, manager, callouts)
        else:
            it.start_throw(mv, sfx, manager, whip_dir=sx, callouts=callouts, allow_reverse=False, input_btn=btn)
        it.sim_result = "landed"
        if log is not None:
            log.append(dict(entry, result="landed"))
        return
    if against_cpu:
        difficulty3d.note_counter(loser)
    if it.rng.random() < REVERSAL_CHANCE:
        # Countered: the defender turns it into their own weak move.
        it.grapple_stance = "front"
        counter = cpu_move(loser, "weak", it, manager, it.rng) or pick_move(it, loser, winner, "A", 0.0, manager)[0]
        _remember(loser, counter)
        it.winner, it.loser = loser, winner
        manager.flash_banner("REVERSED!", 0.85)
        if callouts is not None:
            callouts.append(FloatingCallout("REVERSAL!", it.anchor_x, it.anchor_y - 118.0, (255, 214, 72)))
        if manager.telemetry is not None:
            manager.telemetry.grapple_reversals += 1
        if hasattr(loser, "add_momentum"):
            loser.add_momentum(6.0)
        it.start_throw(counter, sfx, manager, callouts=callouts, allow_reverse=False, input_btn="A")
        it.sim_result = "reversed"
        if log is not None:
            log.append(dict(entry, result="reversed"))
        return
    # Blocked: the defender holds firm and the attacker staggers back.
    sgn = 1.0 if winner.x >= loser.x else -1.0
    winner.start_state("hit")
    winner.vx, winner.vy = sgn * 170.0, 0.0
    loser.start_state("idle")
    loser.vx = -sgn * 40.0
    sfx.play("parry", x=it.anchor_x)
    manager.flash_banner("BLOCKED!", 0.75)
    if callouts is not None:
        callouts.append(FloatingCallout("BLOCKED!", it.anchor_x, it.anchor_y - 118.0, (218, 228, 240)))
    it.sim_result = "blocked"
    if log is not None:
        log.append(dict(entry, result="blocked"))
    it.done = True


def shove(it, winner, early, sfx, manager, callouts) -> None:
    """An early press loses the tie-up: shoved off and briefly off balance."""
    from animator import FloatingCallout
    sgn = 1.0 if early.x >= winner.x else -1.0
    early.start_state("hit")
    early.vx, early.vy = sgn * 230.0, 0.0
    winner.start_state("idle")
    winner.vx = -sgn * 30.0
    sfx.play("parry", x=it.anchor_x)
    manager.flash_banner("SHOVED OFF!", 0.75)
    if callouts is not None:
        callouts.append(FloatingCallout("SHOVED!", it.anchor_x, it.anchor_y - 118.0, (218, 228, 240)))
    it.sim_result = "shove"
    it.done = True


def _finisher(it, win_w, lose_w, sx, sfx, manager, callouts) -> None:
    """Same finisher entry as the classic timing contest."""
    from combat_rules import finisher_limb_zone, limb_finisher_stun_bonus
    win_w.momentum = 0.0
    f_zone = finisher_limb_zone(win_w.finisher_name)
    lw_val = lose_w.limb_wear_for(f_zone) if hasattr(lose_w, "limb_wear_for") else 0.0
    lose_w.finisher_stun_timer = 8.0 + limb_finisher_stun_bonus(lw_val)
    sfx.play("finisher")
    if getattr(win_w, "alignment", "face") == "heel":
        sfx.play("crowd_boo")
    elif hasattr(sfx, "play_crowd_pop"):
        sfx.play_crowd_pop(0.95)
    if win_w.finisher_type == "submission" and manager.rules.win_sub and manager.match_mode not in ("LADDER", "ROYAL RUMBLE"):
        it._transition_to_submission_finisher(win_w, lose_w, sfx, manager)
    else:
        it.start_throw(win_w.finisher_name if win_w.finisher_type != "submission" else "PILEDRIVER", sfx, manager,
                       whip_dir=sx, callouts=callouts, allow_reverse=False)


# WRC5.1: one kick-out system in every feel, the needle (match_manager.attempt_timed_escape, drawn by
# the 3D HUD). Phase 6's HUD-free escapes (press before the count) were retired with it.
NEEDLE_ESCAPE = True


FINISHER_SLOWMO = 0.45       # RC11: finishers slow down around the impact (presentation)
FINISHER_SLOWMO_WINDOW = (0.72, 1.18)


def presentation_time_scale(sim) -> float:
    """Real-time multiplier for the 3D presentation: < 1 while a finisher lands."""
    for it in getattr(getattr(sim, "match", None), "interactions", ()):
        if it.done or it.kind != "grapple" or it.phase != "throw" or it.winner is None:
            continue
        if str(it.move_name).upper() != str(getattr(it.winner, "finisher_name", "")).upper():
            continue
        try:
            from grapple_moves_v2 import PAIRED_MOVE_SPECS
            from moves import MOVE_DEFS
            spec = PAIRED_MOVE_SPECS.get(it.move_name)
            if spec is not None and spec.primary_impact_tick:
                impact = spec.primary_impact_tick / 60.0
            else:
                md = MOVE_DEFS.get(it.move_name, {})
                impact = float(md.get("impact_t", 0.5)) * float(md.get("dur", 1.0))
        except Exception:
            impact = 1.0
        p = it.timer / max(0.05, impact)
        if FINISHER_SLOWMO_WINDOW[0] <= p <= FINISHER_SLOWMO_WINDOW[1]:
            return FINISHER_SLOWMO
    return 1.0


THROW_TIME_SCALE = 0.55     # SIM 3D: throws after a lock-up play out slower and heavier
# WRC23.2: seconds from taking hold to the landing at full weight. A big lift takes far longer than a
# snapmare (Fire Pro D: snapmare 0.5 s, slam 1.5, suplex 2.4, piledriver 3.1); the 2D timings had them
# nearly equal. A feel plays THROW_FULL_SHARE of these; moves not listed run at THROW_TIME_SCALE.
THROW_FULL_SHARE = 1.0
THROW_FULL_S = {
    "snapmare": 0.80, "arm_drag": 0.85, "hip_toss": 1.00, "ddt": 1.05, "spinebuster": 1.20,
    "backbreaker": 1.30, "body_slam": 1.40, "chokeslam": 1.45, "german_suplex": 1.60, "samoan_drop": 1.70,
    "sweet_chin_music": 1.70, "vertical_suplex": 1.90, "tombstone_piledriver": 2.10, "powerbomb": 2.10,
    "piledriver": 2.10, "jackknife_powerbomb": 2.20, "roman_powerbomb": 2.20, "sycho_powerbomb": 2.20,
    "razors_edge": 2.30, "gorilla_press": 2.70,
    # WRC30: the moves that have their own animation now
    "belly_to_belly": 1.45, "sidewalk_slam": 1.35, "swinging_neckbreaker": 1.30, "atomic_drop": 1.15,
    "russian_leg_sweep": 1.00, "running_bulldog": 1.00, "headlock_takedown": 0.95, "headbutt": 0.70,
}
THROW_FULL_BY_NAME = {"SNAP SUPLEX": 1.00, "SCOOP POWERSLAM": 1.10, "HAIR-PULL MAT SLAM": 0.85,
                      "BACK DROP": 1.10, "SUPERPLEX": 2.60, "FULL NELSON SLAM": 1.40}


def throw_time_scale(it) -> float:
    """How fast a throw's clock runs: by the move's weight up to the landing, then THROW_TIME_SCALE."""
    from render3d import grapple_library as GL, sim_bridge as SB
    name = str(getattr(it, "move_name", "")).upper()
    full = THROW_FULL_BY_NAME.get(name) or THROW_FULL_S.get(GL.match_grapple_id(name) or "")
    timer = float(getattr(it, "timer", 0.0))
    if full is None:
        return THROW_TIME_SCALE
    p1 = SB.move_progress(it)
    if p1 >= 1.0:
        return THROW_TIME_SCALE
    impact = float(SB.move_impact_s(name))
    return min(THROW_TIME_SCALE, impact / (full * THROW_FULL_SHARE))


def _clamp_sim_xy(px: float, py: float, ring, outside_ring: bool) -> tuple[float, float, bool]:
    if ring is not None and hasattr(ring, "bounds_at_y") and not outside_ring:
        qy = max(ring.min_y, min(ring.max_y, py))
        lo, hi = ring.bounds_at_y(qy)
        qx = max(lo, min(hi, px))
        return qx, qy, (qx, qy) != (px, py)
    if ring is not None and hasattr(ring, "clamp_ringside") and outside_ring:
        qx, qy = ring.clamp_ringside(px, py)
        return qx, qy, (qx, qy) != (px, py)
    return px, py, False


def _active_live_grapple(it, atk, vic):
    """Return `(gdef, atk_height, vic_height)` when live 3D `grapple_library` owns this throw."""
    try:
        from render3d import grapple_library as GL, sim_bridge as SB
    except Exception:
        return None
    if getattr(atk, "roster_id", "") not in SB.LIVE_LEGENDS or getattr(vic, "roster_id", "") not in SB.LIVE_LEGENDS:
        return None
    gid = GL.match_grapple_id(str(getattr(it, "move_name", "")))
    if gid is None:
        return None
    try:
        arig = SB._live_rig(atk.roster_id)
        vrig = SB._live_rig(vic.roster_id)
        ah, vh = float(arig.height), float(vrig.height)
    except Exception:
        ah = vh = float(GL.REF_HEIGHT_IN)
    return GL.get_grapple(gid), ah, vh


def land_on_choreography(it, ring=None) -> bool:
    """RC3/P0: when a choreographed throw finishes, put the sim's attacker and victim where the
    ACTIVE 3D choreography (`grapple_library` for live pairs, else `choreo`) landed them, so the
    rendered picture and simulation roots agree with zero handoff pop."""
    atk, vic = getattr(it, "winner", None), getattr(it, "loser", None)
    if atk is None or vic is None or getattr(it, "defender_released", False):
        return False
    if not getattr(atk, "free_facing", False):
        return False
    # Never overwrite aborted / interrupted throw outcomes (completed counter-throws with
    # sim_result=='reversed' DO finish their choreography and impact_fired==True!)
    if str(getattr(atk, "state", "")) == "hit":
        return False
    if not getattr(it, "impact_fired", True) and str(getattr(it, "move_name", "")).upper() != "IRISH WHIP":
        return False
    mv_name = str(getattr(it, "move_name", ""))
    if mv_name.upper() in ("IRISH WHIP", "STINGER SPLASH", "CORNER 10-PUNCH"):
        return False
    import math as _m
    from sim_style import CENTER_X, CENTER_Y, PX_PER_IN, to_3d_facing, to_inches

    orig = getattr(it, "_choreo_origin", None)
    if orig is not None:
        ox_px, oy_px, of_sim = orig
    else:
        ox_px, oy_px, of_sim = float(atk.x), float(atk.y), float(atk.facing_angle)
    ox_in, oy_in, _ = to_inches(ox_px, oy_px)
    of_3d = to_3d_facing(of_sim)

    prog_eval = None
    try:
        from render3d import sim_bridge as _SB
        if getattr(it, "timer", 0.0) > 0.0:
            prog_eval = max(0.0, float(_SB.move_progress(it)))
    except Exception:
        prog_eval = None

    live_info = _active_live_grapple(it, atk, vic)
    if live_info is not None:
        from render3d import grapple_library as GL
        gdef, ah, vh = live_info
        ep = GL.evaluate_grapple_endpoints(gdef, ah, vh, (ox_in, oy_in, 0.0, of_3d), p=prog_eval)
        vpx = CENTER_X + ep["vic_xy"][0] * PX_PER_IN
        vpy = CENTER_Y - ep["vic_xy"][1] * PX_PER_IN
        vpx, vpy, v_clamped = _clamp_sim_xy(vpx, vpy, ring, bool(vic.outside_ring))
        apx = CENTER_X + ep["atk_xy"][0] * PX_PER_IN
        apy = CENTER_Y - ep["atk_xy"][1] * PX_PER_IN
        apx, apy, a_clamped = _clamp_sim_xy(apx, apy, ring, bool(atk.outside_ring))
        it.choreo_clamped = bool(v_clamped or a_clamped)
        vic.x, vic.y = vpx, vpy
        atk.x, atk.y = apx, apy
        if hasattr(atk, "set_facing_angle"):
            atk.set_facing_angle(-ep["atk_facing"])
        if hasattr(vic, "set_facing_angle"):
            vic.set_facing_angle(-ep["vic_facing"])
        if ep["vground"]:
            vic.down_prone = bool(ep["down_prone"])
        atk._last_reloc_reason = "throw_handoff"
        vic._last_reloc_reason = "throw_handoff"
        it.choreo_landed = True
        it.choreo_source = f"grapple_library:{gdef.move_id}"
        if ep["vground"] and str(getattr(vic, "state", "")) == "down":
            vic.state_time = min(vic.state_time, 0.0)
            vic.sim_seated = False
        _after_move(it, atk, vic)
        return True

    try:
        from render3d import choreo
    except Exception:
        return False
    keys = choreo.keys_for(mv_name)
    if not keys:
        return False
    last = keys[-1]
    turn = _m.radians(getattr(last, "turn", 0.0))
    f = of_3d + turn - _m.pi / 2.0
    vx, vy = last.vpos[0], last.vpos[1]
    wx, wy = ox_in + vx * _m.cos(f) - vy * _m.sin(f), oy_in + vx * _m.sin(f) + vy * _m.cos(f)
    px, py = CENTER_X + wx * PX_PER_IN, CENTER_Y - wy * PX_PER_IN
    px, py, v_clamped = _clamp_sim_xy(px, py, ring, bool(vic.outside_ring))
    it.choreo_clamped = v_clamped
    vic.x, vic.y = px, py
    # Attacker endpoint: reconcile apos whenever non-zero (even when turn == 0!) so attacker never snaps back
    apx_in, apy_in = last.apos[0], last.apos[1]
    if apx_in or apy_in or turn:
        wax, way = ox_in + apx_in * _m.cos(f) - apy_in * _m.sin(f), oy_in + apx_in * _m.sin(f) + apy_in * _m.cos(f)
        ax_px, ay_px, a_clamped = _clamp_sim_xy(CENTER_X + wax * PX_PER_IN, CENTER_Y - way * PX_PER_IN, ring, bool(atk.outside_ring))
        atk.x, atk.y = ax_px, ay_px
        it.choreo_clamped = bool(it.choreo_clamped or a_clamped)
    if turn and hasattr(atk, "set_facing_angle"):
        atk.set_facing_angle(-(of_3d + turn))
    # the victim lies along the choreographed body axis: face up/down keeps the sim's facing
    vf = of_3d + turn + _m.radians(last.vrot[2])
    vic.set_facing_angle(-vf) if hasattr(vic, "set_facing_angle") else None
    if last.vground:
        pitch = last.vrot[0] % 360.0
        vic.down_prone = 45.0 < pitch < 135.0           # landed face first
    atk._last_reloc_reason = "throw_handoff"
    vic._last_reloc_reason = "throw_handoff"
    it.choreo_landed = True
    it.choreo_source = "choreo"
    if last.vground and str(getattr(vic, "state", "")) == "down":
        # The knockdown clock started at impact, but the slowed throw finishes later: start the
        # knockdown from the moment the body actually comes to rest (keeps the ground game).
        vic.state_time = min(vic.state_time, 0.0)
        vic.sim_seated = False
    _after_move(it, atk, vic)
    return True


# RC4: where the damage went (drives the victim's sell) and the attacker's post-move beat.
SELL_ZONE = (("legs", r"FIGURE.FOUR|SHARPSHOOTER|ANKLE LOCK|DRAGON SCREW|CHOP BLOCK|KNEE BAR|LEG LOCK|SCORPION|LEG WHIP"),
             ("back", r"SLAM|BACKBREAKER|SUPLEX|BACK DROP|POWERBOMB|SPINEBUSTER|SIDEWALK|CHOKESLAM|FALLAWAY|PRESS|GERMAN|ROCK BOTTOM|AA|F5|LEG SWEEP"),
             ("head", r"DDT|PILEDRIVER|TOMBSTONE|NECKBREAKER|STUNNER|BULLDOG|CUTTER|HEADBUTT|MAT SLAM|FACEBUSTER|SNAPMARE|EYE RAKE|CHOKEHOLD"),
             ("groin", r"ATOMIC|MANHATTAN"))
BEAT_SECONDS = {"weak": 0.6, "medium": 1.0, "strong": 1.5, "finisher": 2.2}


# WRC23.4 (Fire Pro D: each move costs its user breath by its size, and a heavy fall leaves the man who
# took it groggy on his feet for 0.5-0.8 s once he is worn).
MOVE_BREATH = {"weak": 1.5, "medium": 3.0, "strong": 5.5, "finisher": 8.0}
FINISHER_DAMAGE = 1.35         # his own finisher hits harder than its size (Fire Pro D gives it a bonus)
GROGGY_WEAR = 0.35             # wear before a strong move leaves him groggy
GROGGY_S = (0.45, 1.10)        # s, from GROGGY_WEAR to fully worn


def _after_move(it, atk, vic) -> None:
    import re as _re
    name = str(getattr(it, "move_name", "")).upper()
    vic.sell_zone = next((z for z, rx in SELL_ZONE if _re.search(rx, name)), "back")
    vic.sell_since = 0.0
    tier = "medium"
    md = None
    try:
        from moves import MOVE_DEFS
        md = MOVE_DEFS.get(it.move_name)
    except Exception:
        pass
    if md is not None:
        t = md.get("tier", "neutral")
        tier = {"neutral": "weak" if float(md.get("dmg", 4.0)) < 3.7 else "medium", "heavy": "strong",
                "critical": "strong"}.get(t, "medium")
    if name == str(getattr(atk, "finisher_name", "")).upper():
        tier = "finisher"
    atk.post_move_beat = BEAT_SECONDS[tier]
    atk.post_move_kind = tier
    atk.stamina = max(0.0, float(getattr(atk, "stamina", 100.0)) - MOVE_BREATH[tier])
    import match_flow
    match_flow.after_move(atk, vic, name)
    w = wear(vic)
    if tier in ("strong", "finisher") and w >= GROGGY_WEAR and str(getattr(vic, "state", "")) == "down":
        k = (w - GROGGY_WEAR) / (1.0 - GROGGY_WEAR)
        vic.groggy_on_rise = GROGGY_S[0] + (GROGGY_S[1] - GROGGY_S[0]) * k


def install_throw_pacing(Interaction) -> None:
    """Slow the throw phase of SIM-mode grapples (positions, impacts and the 3D choreography all
    follow the interaction timer, so they stay in sync)."""
    if getattr(Interaction, "_sim_throw_paced", False):
        return
    orig = Interaction.update

    def update(self, dt, *args, **kwargs):
        throwing = getattr(self, "grapple_mode", "") == SIM_MODE and getattr(self, "phase", "") == "throw" \
            and not getattr(self, "done", False)
        if throwing and getattr(self, "_choreo_origin", None) is None and getattr(self, "winner", None) is not None:
            atk0 = self.winner
            self._choreo_origin = (float(atk0.x), float(atk0.y), float(getattr(atk0, "facing_angle", 0.0)))
        if throwing:
            dt *= throw_time_scale(self)
        out = orig(self, dt, *args, **kwargs)
        if throwing and (getattr(self, "done", False) or getattr(self, "phase", "") != "throw"):
            land_on_choreography(self, args[0] if args else kwargs.get("ring"))
        return out

    Interaction.update = update
    Interaction._sim_throw_paced = True


def install_logging(Interaction) -> None:
    """Log kick-outs / hold escapes of SIM matches for the match rating (idempotent)."""
    if getattr(Interaction, "_sim_kickout_logged", False):
        return
    Interaction._sim_kickout_logged = True
    orig = Interaction._kickout

    def _kickout(self, sfx, manager, *args, **kwargs):
        if self.grapple_mode == SIM_MODE and getattr(manager, "sim_log", None) is not None:
            was_sub = kwargs.get("was_sub", args[0] if args else False)
            manager.sim_log.append({"kind": "kickout", "t": getattr(manager, "elapsed_s", 0.0),
                                    "count": int(getattr(self, "pin_count", 0)), "sub": bool(was_sub)})
        return orig(self, sfx, manager, *args, **kwargs)

    Interaction._kickout = _kickout
