"""Chain wrestling for the 3D game (C1-C4): holds, hold-to-hold transitions, counters of counters.

C1  A HOLD. A lock-up decided at the bell (a close one) doesn't go straight to a move: the man who
    edged it takes a hold, picked by the button he was pressing (A side headlock, B wristlock,
    X front facelock, Y rear waistlock). A control bar (+ = the holder) shifts with both men's
    presses, credited at the lock-up's 6 / s cap, and the hold wears the man in it down.

C2  TRANSITIONS. The holder:  mash A = keep control;  Y = change to the hold's follow-up hold;
    B / X = finish with that hold's move (it lands if he's in control - bar at or above zero - or
    else the man in the hold slips it and hits his own counter move). Left too long, the hold ends
    in its A move (in control) or is broken up.
    The man in the hold:  mash A / B / X to fight the bar down (all the way = he fights out);
    GUARD on the beat (the flash, every second) = reverse into his own hold. Near the ropes, the
    referee breaks it.

C3  COUNTERS OF COUNTERS. Each reversal in a chain narrows the next beat's window (x 0.75), and
    the third reversal ends it: the man with more momentum takes the decisive counter move. A
    guard tapped off the beat locks reversals out for a moment (no spamming).

C4  THE CPU uses the same rules: as the holder it changes holds or finishes after a pause that
    shrinks with difficulty; in the hold it pushes at its lock-up rate and goes for the reversal
    on the beat at its level's odds (difficulty3d "cpu_hold_counter"; CPU vs CPU: 0.30).

Holds use the lock-up animation (the lean shows who has control) until their own two-man poses
(C5). Everything here runs inside the grapple interaction's "tie" phase, so the rest of the
game sees a long lock-up.
"""
from __future__ import annotations

HOLDS: dict[str, dict] = {
    # name:            finish moves by button,                               follow-up hold,   the man in it reverses into, his counter move
    "SIDE HEADLOCK":   {"exits": {"A": "HEADLOCK TAKEDOWN", "B": "HIP TOSS", "X": "DDT"},
                        "next": "FRONT FACELOCK", "counter": "REAR WAISTLOCK", "counter_move": "BACK DROP"},
    "FRONT FACELOCK":  {"exits": {"A": "SNAPMARE", "B": "VERTICAL SUPLEX", "X": "DDT"},
                        "next": "SIDE HEADLOCK", "counter": "REAR WAISTLOCK", "counter_move": "BACK DROP"},
    "WRISTLOCK":       {"exits": {"A": "ARM DRAG", "B": "HIP TOSS", "X": "BODY SLAM"},
                        "next": "HAMMERLOCK", "counter": "WRISTLOCK", "counter_move": "ARM DRAG"},
    "HAMMERLOCK":      {"exits": {"A": "ARM DRAG", "B": "BACKBREAKER", "X": "GERMAN SUPLEX"},
                        "next": "REAR WAISTLOCK", "counter": "WRISTLOCK", "counter_move": "ARM DRAG"},
    "REAR WAISTLOCK":  {"exits": {"A": "BACKBREAKER", "B": "BACK DROP", "X": "GERMAN SUPLEX"},
                        "next": "HAMMERLOCK", "counter": "REAR WAISTLOCK", "counter_move": "HIP TOSS"},
}
HOLD_FOR_BUTTON = {"A": "SIDE HEADLOCK", "TA": "SIDE HEADLOCK", "B": "WRISTLOCK", "TB": "WRISTLOCK",
                   "X": "FRONT FACELOCK", "TX": "FRONT FACELOCK", "Y": "REAR WAISTLOCK"}
HOLD_POSES: dict[str, str] = {
    "SIDE HEADLOCK": "hold_headlock",
    "FRONT FACELOCK": "hold_facelock",
    "WRISTLOCK": "hold_wristlock",
    "HAMMERLOCK": "hold_hammerlock",
    "REAR WAISTLOCK": "hold_waistlock",
}
SIPHON_STAMINA = 2.4       # stamina/s recovered by dominant holder while wearing down victim

ENABLED = True
HOLD_CHANCE = 0.5          # share of bell-settled lock-ups that become a hold (the rest: the move)
START_CTRL = 0.30          # the holder's edge when the hold goes on
PER_PRESS = 0.16           # bar per credited press (either man)
PRESS_CAP_HZ = 6.0         # the lock-up's cap
BEAT = 1.0                 # a reversal window opens every second ...
WINDOW = 0.30              # ... for this long (x 0.75 per reversal already in the chain)
WINDOW_SHRINK = 0.75
CHAIN_MAX = 3              # the third reversal ends the chain on momentum
WHIFF_LOCK = 0.45          # a guard off the beat locks reversals out this long
HOLD_MAX = 4.5             # then the holder finishes (in control) or the hold is broken
WEAR_DMG = 0.7             # per second on the man in the hold
WEAR_STAMINA = 5.0
ROPE_BREAK_PX = 34.0
CPU_ACT = (1.3, 3.0)       # seconds before a CPU holder changes hold or finishes (x its pause scale)
CPU_VS_CPU_COUNTER = 0.30


def _other(h, w):
    return h["victim"] if w is h["holder"] else h["holder"]


def _is_cpu(w) -> bool:
    return getattr(w, "control", "CPU") == "CPU"


def _set_bar(it) -> None:
    """Mirror the bar into proto_mash (+ = p1 ahead) so the lock-up lean and HUD show control."""
    h = it.proto_hold
    it.proto_mash = h["ctrl"] if h["holder"] is it.p1 else -h["ctrl"]


def wants_hold(it, winner, btn: str, at_bell: bool, manager=None) -> bool:
    """A close lock-up (settled at the bell) turns into a hold. On EASY/NORMAL against a human,
    keep holds occasional and let decisive leads execute their throw cleanly."""
    if not (ENABLED and at_bell and btn in HOLD_FOR_BUTTON):
        return False
    p = HOLD_CHANCE
    has_human = (not _is_cpu(it.p1)) or (not _is_cpu(it.p2))
    if has_human and manager is not None:
        diff = str(getattr(manager, "ai_difficulty", "NORMAL")).upper()
        if diff in ("EASY", "NORMAL"):
            if abs(float(getattr(it, "proto_mash", 0.0))) >= 0.70:
                return False
            p = 0.05 if diff == "EASY" else 0.14
    return it.rng.random() < p


def start_hold(it, holder, victim, name: str, sfx, manager, chain: int = 0, ctrl: float = START_CTRL) -> None:
    rng = it.rng
    it.proto_hold = {
        "name": name, "holder": holder, "victim": victim, "ctrl": ctrl, "t": 0.0, "chain": chain,
        "beat_t": 0.0, "lock": {}, "last_press": {}, "tried": set(),
        "cpu_act_at": (CPU_ACT[0] + (CPU_ACT[1] - CPU_ACT[0]) * rng.random()) * float(getattr(holder, "diff_gap", 1.0)),
        "cpu_moved": False,
    }
    pose_tag = HOLD_POSES.get(name, "grapple_lock")
    for w in (holder, victim):
        w.pose_override = pose_tag
    import match_flow
    match_flow.after_hold(holder, victim)          # WRC32: a hold is set-up work
    _set_bar(it)
    try:
        sfx.play("grab", x=it.anchor_x)
    except Exception:
        pass
    manager.flash_banner(f"{holder.name}: {name}!" if chain == 0 else f"REVERSED! {holder.name}: {name}!", 0.9)
    log = getattr(manager, "sim_log", None)
    if log is not None:
        log.append({"kind": "hold", "t": getattr(manager, "elapsed_s", 0.0), "atk": holder.roster_id,
                    "hold": name, "chain": chain})


def window_len(h) -> float:
    base = WINDOW * (WINDOW_SHRINK ** h["chain"])
    v = h["victim"]
    if not _is_cpu(v):            # a human in the hold: his level's counter window sets the base
        base *= float(getattr(v, "diff_ctr_window", 0.30)) / 0.30
    return max(0.08, base)


def window_open(h) -> bool:
    return (h["t"] % BEAT) >= BEAT - window_len(h) - 1e-9 and h["t"] >= BEAT * 0.5


def press(it, who, btn: str, sx: float, sy: float, sfx, manager, callouts, sg) -> None:
    h = it.proto_hold
    if h is None:
        return
    t = h["t"]
    if btn == "GUARD":
        if who is not h["victim"]:
            return
        if t < h["lock"].get(id(who), -1.0):
            return
        beat_n = int(t // BEAT)
        if window_open(h) and beat_n not in h["tried"]:
            h["tried"].add(beat_n)
            reverse(it, sfx, manager, callouts, sg)
        else:
            h["lock"][id(who)] = t + WHIFF_LOCK
        return
    if btn not in ("A", "B", "X", "Y"):
        return
    if who is h["holder"]:
        if btn == "Y":
            transition(it, sfx, manager)
            return
        if btn in ("B", "X"):
            finish(it, btn, sfx, manager, callouts, sg)
            return
    # A from the holder / any of A-B-X from the man in the hold: push the bar (token-bucket capped so fast mashing never aliases)
    buckets = h.setdefault("bucket", {})
    wid = id(who)
    if wid not in buckets:
        tokens = 1.0
    else:
        prev_tok, prev_t = buckets[wid]
        tokens = min(1.0, prev_tok + max(0.0, t - prev_t) * PRESS_CAP_HZ)
    if tokens < 0.15:
        return
    credit = min(1.0, tokens)
    buckets[wid] = (tokens - credit, t)
    h["last_press"][wid] = t
    from prototype import mash_strength
    h["ctrl"] += (1.0 if who is h["holder"] else -1.0) * PER_PRESS * credit * mash_strength(who)


def transition(it, sfx, manager) -> None:
    h = it.proto_hold
    nxt = HOLDS[h["name"]]["next"]
    h["name"] = nxt
    pose_tag = HOLD_POSES.get(nxt, "grapple_lock")
    for w in (h["holder"], h["victim"]):
        w.pose_override = pose_tag
    h["ctrl"] = max(-1.0, h["ctrl"] - 0.08)      # shifting position costs a little control
    h["cpu_moved"] = True
    try:
        sfx.play("grab", x=it.anchor_x)
    except Exception:
        pass
    manager.flash_banner(f"{h['holder'].name}: {nxt}!", 0.7)


def reverse(it, sfx, manager, callouts, sg) -> None:
    """The man in the hold reverses on the beat. The third reversal of a chain ends it."""
    h = it.proto_hold
    holder, victim = h["holder"], h["victim"]
    chain = h["chain"] + 1
    if chain >= CHAIN_MAX:
        # chains always end: the man with more momentum takes the decisive counter
        a, b = (victim, holder) if float(getattr(victim, "momentum", 0.0)) >= float(getattr(holder, "momentum", 0.0)) else (holder, victim)
        manager.flash_banner(f"{a.name} WINS THE EXCHANGE!", 0.9)
        _throw(it, a, b, HOLDS[h["name"]]["counter_move"], sfx, manager, callouts)
        return
    try:
        sfx.play("parry", x=it.anchor_x)
    except Exception:
        pass
    start_hold(it, victim, holder, HOLDS[h["name"]]["counter"], sfx, manager, chain=chain, ctrl=START_CTRL * 0.8)


def finish(it, btn: str, sfx, manager, callouts, sg) -> None:
    h = it.proto_hold
    holder, victim = h["holder"], h["victim"]
    spec = HOLDS[h["name"]]
    if h["ctrl"] >= 0.0:
        _throw(it, holder, victim, spec["exits"].get(btn, spec["exits"]["A"]), sfx, manager, callouts)
    else:
        manager.flash_banner(f"{victim.name} SLIPS IT!", 0.8)
        _throw(it, victim, holder, spec["counter_move"], sfx, manager, callouts)


def _throw(it, atk, vic, move: str, sfx, manager, callouts) -> None:
    it.proto_hold = None
    it.proto_mash = 0.0
    it.winner, it.loser = atk, vic
    it.start_throw(move, sfx, manager, whip_dir=0.0, callouts=callouts, allow_reverse=False, input_btn="A")
    it.sim_result = "landed"
    log = getattr(manager, "sim_log", None)
    if log is not None:
        log.append({"kind": "move", "t": getattr(manager, "elapsed_s", 0.0), "atk": atk.roster_id,
                    "move": move, "tier": "weak", "result": "landed", "from_hold": True})


def _break(it, sfx, manager, callouts, why: str) -> None:
    it.proto_hold = None
    it.proto_mash = 0.0
    it.sim_result = "stalemate"
    it._break_stalemate(sfx, manager, callouts=callouts)
    manager.flash_banner(why, 0.8)


def _near_ropes(w, manager) -> bool:
    ring = getattr(manager, "ring", None)
    if ring is None:
        return False
    try:
        x_lo, x_hi = ring.bounds_at_y(w.y)
        return (w.x <= x_lo + ROPE_BREAK_PX or w.x >= x_hi - ROPE_BREAK_PX
                or w.y <= ring.min_y + ROPE_BREAK_PX or w.y >= ring.max_y - ROPE_BREAK_PX)
    except Exception:
        return False


def cpu_hold_counter(w) -> float:
    k = getattr(w, "diff_hold_counter", None)
    return CPU_VS_CPU_COUNTER if k is None else float(k)


def update(it, dt: float, sfx, manager, callouts, sg) -> None:
    h = it.proto_hold
    h["t"] += dt
    t = h["t"]
    holder, victim = h["holder"], h["victim"]
    pose_tag = HOLD_POSES.get(h["name"], "grapple_lock")
    for w in (holder, victim):
        w.pose_override = pose_tag
    # the hold wears him down (and siphons stamina back to a dominant holder!)
    victim.damage = min(100.0, float(victim.damage) + WEAR_DMG * dt * float(getattr(victim, "sim_dmg_scale", 1.0)))
    victim.stamina = max(0.0, float(getattr(victim, "stamina", 100.0)) - WEAR_STAMINA * dt)
    if h["ctrl"] > 0.15:
        holder.stamina = min(100.0, float(getattr(holder, "stamina", 100.0)) + SIPHON_STAMINA * dt)
    from prototype import mash_strength, MASH_HUMAN_MAX_HZ
    # CPU pushes, at its lock-up rate (the same scale as a human's credited presses)
    for w, sign in ((holder, 1.0), (victim, -1.0)):
        if not _is_cpu(w):
            continue
        opp = _other(h, w)
        if not _is_cpu(opp):
            import difficulty3d
            rate = MASH_HUMAN_MAX_HZ * difficulty3d.cpu_mash(w, getattr(manager, "ai_difficulty", "NORMAL"))
        else:
            rate = PRESS_CAP_HZ * (0.75 + 0.25 * it.rng.random())
        h["ctrl"] += sign * rate * dt * PER_PRESS * mash_strength(w)
    h["ctrl"] = max(-1.0, min(1.0, h["ctrl"]))
    _set_bar(it)
    if h["ctrl"] <= -1.0:
        _break(it, sfx, manager, callouts, f"{victim.name} FIGHTS OUT!")
        return
    if t > 0.6 and _near_ropes(victim, manager):
        _break(it, sfx, manager, callouts, "ROPE BREAK!")
        return
    # C4: a CPU in the hold goes for the reversal on the beat
    if _is_cpu(victim):
        beat_n = int(t // BEAT)
        if window_open(h) and beat_n not in h["tried"]:
            h["tried"].add(beat_n)
            import difficulty3d
            if difficulty3d.may_counter(victim) and it.rng.random() < cpu_hold_counter(victim):
                difficulty3d.note_counter(victim)
                reverse(it, sfx, manager, callouts, sg)
                return
    # C4: a CPU holder changes hold or finishes
    if _is_cpu(holder) and t >= h["cpu_act_at"]:
        if not h["cpu_moved"] and it.rng.random() < 0.35:
            transition(it, sfx, manager)
            h["cpu_act_at"] = t + 0.8 + it.rng.random() * 1.0
        else:
            finish(it, it.rng.choice(("B", "X")), sfx, manager, callouts, sg)
        return
    if t >= HOLD_MAX:
        if h["ctrl"] >= 0.0:
            finish(it, "A", sfx, manager, callouts, sg)
        else:
            _break(it, sfx, manager, callouts, "BROKEN UP!")
