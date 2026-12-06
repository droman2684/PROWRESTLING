"""Hogan vs Warrior prototype: a complete SIM 3D match drawn entirely with the pre-rendered 3D
characters (build/sprites/<legend>_rig, tools/blender3d/render_sprites_rig.py).

The move set (classic controls):
    A  punch            B  kick            X  grapple (lock-up)       Y  run the ropes (stick: direction)
    running:  A clothesline   B dropkick   X catch a runner          (Y again: stop)
    in the lock-up: MASH any button to win the tug-of-war; the winner's last button is the move -
        A / B / X throw a move that grows with the opponent's damage (GRAPPLE_TABLE), stick toward the
        opponent + A / B / X the TOWARD_TABLE move, Y the Irish whip; X with a full SPECIAL meter is
        the wrestler's finisher
    at a corner: Y climbs the turnbuckle - then A diving body attack, B crossbody, Y climb down
    a man slumped in the corner: run at him + A / B corner splash, X up on the ropes for 10 punches
    a dive that misses crashes to the mat
    opponent down:   A stomp   B elbow drop   Y leg drop   X cover
    Irish whip: the stick picks the direction (whip him into a corner: he slumps against the turnbuckle)
No running, Irish whips, drops, stomps, holds, top rope or finishers, for the player or the CPU.

    .venv\\Scripts\\python src\\play3d.py --proto            (or launch_proto_hogan_warrior.bat)

Drawn as live skinned models (render3d.live_rig) with the render3d.alive breathing layer;
--sprites draws the pre-rendered frames instead.
"""
from __future__ import annotations

SLAM = "BODY SLAM"
SUPLEX = "VERTICAL SUPLEX"
# Lock-up moves by button and the opponent's damage (Fire Pro style: takedowns first, then the big
# throws, then the damage moves). Each column carries its success tier: the fresh moves nearly
# always land; the worn / beaten ones need the opponent that worn down (sim_grapple.TIER_NEED) and
# are blocked or reversed otherwise.
GRAPPLE_TABLE = {
    #     fresh (< 25 %)  worn (25-50 %)       beaten (50 %+)
    "A": ("BODY SLAM",   "BODY SLAM",       "BACKBREAKER"),
    "B": ("SNAPMARE",    "VERTICAL SUPLEX", "GERMAN SUPLEX"),
    "X": ("ARM DRAG",    "HIP TOSS",        "PILEDRIVER"),
}
# stick toward the opponent + A / B / X (the old Y column)
TOWARD_TABLE = ("HEADBUTT", "DDT", "POWERBOMB")
WHIP = "IRISH WHIP"
# a runner caught or countered (match_manager.try_running_catch_grapple / try_counter_running)
RUNNING_MOVES = {"SCOOP POWERSLAM", "BELLY-TO-BELLY SUPLEX", "BACK DROP", "RUNNING BULLDOG", "DIAMOND CUTTER",
                 "HIP TOSS", "ARM DRAG"}
RUNNING_SUBSTITUTE = {"LOU THESZ PRESS": "SCOOP POWERSLAM"}
DAMAGE_PHASES = (25.0, 50.0)
PHASE_TIER = ("weak", "medium", "strong")
CORNER_MOVES = {"splash": "STINGER SPLASH", "grapple": "CORNER 10-PUNCH"}
ALLOWED = ({m for row in GRAPPLE_TABLE.values() for m in row} | set(TOWARD_TABLE) | {WHIP} | RUNNING_MOVES
           | set(CORNER_MOVES.values()))
FINISHER_TIER = "medium"              # finisher on a fresh opponent: needs him a little worn
FINISHER_SURE_DMG = 35.0              # from this damage on, a full meter's finisher lands
# the CPU's lock-up buttons (T = stick toward the opponent)
CPU_GRAPPLE_WEIGHTS = (("A", 0.24), ("B", 0.22), ("X", 0.18), ("TA", 0.16), ("Y", 0.20))
GRAPPLE_BUTTONS = ("A", "B", "X", "Y")

# ---- the mash lock-up (classic tug-of-war) ----
MASH_PER_PRESS = 0.24                 # meter per button press (a full meter is 1.0 either way)
MASH_CPU_RATE = 5.2                   # CPU presses per second, before strength and wear (CPU vs CPU)
MASH_CPU_VS_HUMAN = 3.2               # ... against a human: steady mashing (~5/s) wins in about 2 s
MASH_CPU_VS_HUMAN_VAR = 0.12          # +- per lock-up (the CPU vs CPU lean is 25-60 %: unbeatable by hand)
MASH_TIMEOUT = 4.0                    # seconds of tug-of-war before the referee breaks it up
MASH_GRACE = 0.25                     # seconds after the tie-up before pushing counts


def damage_phase(defender) -> int:
    """0 fresh, 1 worn, 2 beaten (the opponent's damage)."""
    d = float(getattr(defender, "damage", 0.0))
    return 0 if d < DAMAGE_PHASES[0] else (1 if d < DAMAGE_PHASES[1] else 2)


def grapple_move(btn: str, defender, attacker=None) -> tuple[str, str]:
    """(move, success tier) for a lock-up button against this opponent. btn: A / B / X, "T"+button
    (stick toward the opponent) or Y (the Irish whip). X with a full special meter: the finisher."""
    ph = damage_phase(defender)
    if btn == "Y":
        return WHIP, "weak"
    if btn == "X" and attacker is not None and float(getattr(attacker, "momentum", 0.0)) >= 100.0:
        # a full meter's finisher lands on a worn opponent; on a fresh one it can still be fought off
        return "__FINISHER__", ("weak" if float(getattr(defender, "damage", 0.0)) >= FINISHER_SURE_DMG else FINISHER_TIER)
    if btn.startswith("T") and len(btn) == 2:
        return TOWARD_TABLE[ph], PHASE_TIER[ph]
    return GRAPPLE_TABLE.get(btn, GRAPPLE_TABLE["A"])[ph], PHASE_TIER[ph]


def lockup_hint(defender, attacker=None) -> list[tuple[str, str]]:
    """What each lock-up input does right now (for the HUD)."""
    out = []
    for b in ("A", "B", "X"):
        out.append((b, grapple_move(b, defender, attacker)[0]))
    out.append(("->+A/B/X", grapple_move("TA", defender)[0]))
    out.append(("Y", WHIP))
    return [(b, attacker.finisher_name if m == "__FINISHER__" and attacker is not None else m) for b, m in out]
LEGENDS = ("hogan", "warrior")
PASS_BUTTONS = {"TARGET", "GUARD", "BACK", "START"}       # non-move inputs pass straight through
_installed = False


def allow_legends(ids) -> None:
    """Make these legends playable in the prototype even when they are stored (not in
    assets/roster_active.json): every legend with a live model can be picked with --p1 / --p2.
    The game's own active roster is not changed."""
    import roster
    roster._ACTIVE_SET = frozenset(roster._ACTIVE_SET) | frozenset(ids)


def substitute(move: str, attacker=None, btn: str = "A", defender=None) -> str:
    """Every throw in the prototype comes from the tables (a reversal is the A move for the reverser
    against this opponent); finishers and the running counters stay as they are."""
    if move in RUNNING_SUBSTITUTE:
        return RUNNING_SUBSTITUTE[move]
    if move in ALLOWED or move == str(getattr(attacker, "finisher_name", "")):
        return move
    if defender is not None:
        return grapple_move(btn, defender)[0]
    return GRAPPLE_TABLE.get(btn, GRAPPLE_TABLE["A"])[0]


CLIPS = ("stance", "walk", "run", "punch", "kick", "hit", "body_hit", "fall", "down", "getup", "tie", "cover",
         "taunt", "mv-body-slam-atk", "mv-body-slam-vic", "mv-vertical-suplex-atk", "mv-vertical-suplex-vic")
SPACING_IN = 40.0                     # centre to centre: room for a punch to travel (stances lean in)
STRIKE_REACH_PLUS = {"punch": 24.0, "kick": 26.0}   # px added to the sim's strike reach to match
CPU_LOCKUP_GAP = (7.0, 12.0)          # seconds between CPU lock-up attempts
HIT_KNOCKBACK = {"punch": 1.4, "kick": 3.2}   # x the sim's hit push (about 4 in): punch ~6 in, kick ~13 in
CIRCLE_PERIOD, CIRCLE_TICKS = 480, 230   # later in the match: circle ~4 s of every 8 s (when in range)
FREE_STATES = {"idle", "walk", "run", "block", "punch", "kick", "hit", "taunt"}


SUPLEX_SLOW = ((0.0, 0.42, 0.55), (0.42, 0.8, 0.22))   # (from, to, speed) over the choreography progress


def suplex_time_scale(it) -> float:
    """On-screen speed through the delayed suplex: a deliberate lift, a long hang upside down,
    then the fall at full speed (about 1.7 s from the lift to the landing)."""
    from render3d.sim_bridge import move_progress
    p = move_progress(it)
    for a, b, s in SUPLEX_SLOW:
        if a <= p < b:
            return s
    return 1.0


SPRINT_TIME = 1.4                     # seconds a Y press sprints for
SPRINT_MULT = 1.95                    # x walking speed
CPU_SPRINT_FROM_IN = 100.0            # the CPU sprints to close a gap at least this wide


def sprint_speed(sim) -> None:
    """Sprinting: walking speed scaled up while the sprint lasts (Y for a player; the CPU runs at a
    far-off opponent). Only plain movement - no rope runs, no running attacks."""
    from sim_style import PX_PER_IN
    now = float(getattr(sim, "match_elapsed", 0.0))
    ws = [w for w in sim.wrestlers if getattr(w, "role", "active") == "active"]
    for w in ws:
        base = getattr(w, "proto_base_speed", None)
        if base is None:
            base = w.proto_base_speed = float(getattr(w, "speed_mult", 1.0))
        sprint = now < float(getattr(w, "proto_sprint_until", -1.0))
        if w.control == "CPU" and str(w.state) == "walk":
            opp = min((o for o in ws if o is not w), key=lambda o: (o.x - w.x) ** 2 + (o.y - w.y) ** 2, default=None)
            if opp is not None and ((opp.x - w.x) ** 2 + (opp.y - w.y) ** 2) ** 0.5 / PX_PER_IN > CPU_SPRINT_FROM_IN:
                sprint = True
        w.speed_mult = base * (SPRINT_MULT if (sprint and str(w.state) == "walk") else 1.0)


# CPU fighting style overrides for the prototype. Mr. Perfect's "technical" style makes the CPU lock
# up almost every exchange; with the basics move set that meant long chains of low-damage takedowns
# and 13-minute matches (others ~8). As an all-rounder he still wins plenty, in ~9.5.
CPU_STYLE = {"perfect": "allrounder"}
HEAL_KEEP = 0.8                       # resting can heal at most 20 % of the damage taken
CPU_DROPPED_BUTTONS = {"TAUNT", "RING"}   # CPU decisions with no move in the prototype (FIN becomes a lock-up)
SPIN_KICKERS: set = set()             # (Owen's spinning heel kick: removed - it never read right)
CPU_GUARD_UP_PER_S = 0.55             # chance per second of covering up with the opponent close
CPU_GUARD_HOLD = (0.5, 1.0)           # seconds the guard stays up
CPU_REACT_BLOCK = 0.08                # chance of throwing the guard up at a strike already coming (a parry)
CPU_ATTACK_BLOCKER = 0.35             # chance per decision of punching a covered-up opponent (to the body)
BODY_SHOT_BEATS_GUARD = 0.6           # share of body shots that get in under a high guard
GUARD_RANGE_IN = 54.0


def cpu_guard_tactics(w, dec, rng=None):
    """The CPU and the guard: it covers up now and then when the opponent is in range (a held guard
    blocks; a guard thrown up as a strike arrives is a parry - kept rare), and when the opponent is
    covered up it goes to the body, which gets in under the guard."""
    import random as _random
    from sim_style import PX_PER_IN
    r = rng or _random
    opp = getattr(w, "target", None)
    if opp is None or str(w.state) not in ("idle", "walk", "block"):
        return dec
    now = float(getattr(w, "proto_clock", 0.0))
    dist = ((opp.x - w.x) ** 2 + (opp.y - w.y) ** 2) ** 0.5 / PX_PER_IN
    ost = str(opp.state)
    # covered-up opponent in range: punch (trigger_punch turns it into a body shot)
    if ost == "block" and dist <= GUARD_RANGE_IN and getattr(w, "ai_attack_cooldown", 0.0) <= 0.0 \
            and str(w.state) != "block" and r.random() < CPU_ATTACK_BLOCKER:
        w.ai_attack_cooldown = 0.45
        dec.btn = "A"
        dec.blocking = False
        return dec
    if now < float(getattr(w, "proto_block_until", -1.0)):
        dec.blocking, dec.btn = True, ""
        dec.move_x = dec.move_y = 0.0
        return dec
    if dist > GUARD_RANGE_IN or dec.btn:
        return dec
    # a strike already on its way: rarely reacts in time (a late guard is a parry)
    if ost in ("punch", "kick"):
        n = (id(opp), int(getattr(opp, "proto_strike_n", 0)))
        if getattr(w, "proto_seen_strike", None) != n:
            w.proto_seen_strike = n
            if r.random() < CPU_REACT_BLOCK:
                w.proto_block_until = now + 0.45
                dec.blocking, dec.btn = True, ""
        return dec
    # squared up: cover up for a moment now and then
    if ost in ("idle", "walk") and r.random() < CPU_GUARD_UP_PER_S / 60.0:
        w.proto_block_until = now + CPU_GUARD_HOLD[0] + (CPU_GUARD_HOLD[1] - CPU_GUARD_HOLD[0]) * r.random()
        dec.blocking, dec.btn = True, ""
        dec.move_x = dec.move_y = 0.0
    return dec


CPU_COVER_FROM_DMG = 50.0             # the CPU covers a downed opponent this beaten ...
CPU_COVER_PER_S = 1.2                 # ... about this often per second once standing over him


def cpu_cover(w, dec, rng=None):
    """Go for the pin on a downed, beaten opponent (the game's own ground logic waits for the last act
    of the match and prefers drops / holds the prototype doesn't have, so matches dragged)."""
    import random as _random
    r = rng or _random
    t = getattr(w, "target", None)
    if (t is None or dec.btn or str(w.state) not in ("idle", "walk") or str(t.state) != "down"
            or float(getattr(t, "damage", 0.0)) < CPU_COVER_FROM_DMG or not w.near_downed(t)):
        return dec
    if r.random() < CPU_COVER_PER_S / 60.0:
        dec.btn = "X"
        dec.move_x = dec.move_y = 0.0
    return dec


def mash_strength(w) -> float:
    """How hard a wrestler pushes in the tug-of-war: power, less as he wears down and tires."""
    from sim_grapple import wear
    return float(getattr(w, "power_mult", 1.0)) * (1.0 - 0.45 * wear(w)) * (0.75 + 0.25 * float(getattr(w, "stamina", 100.0)) / 100.0)


def _toward(it, who, sx, sy) -> bool:
    other = it.p2 if who is it.p1 else it.p1
    dx, dy = other.x - who.x, other.y - who.y
    d = (dx * dx + dy * dy) ** 0.5 or 1.0
    return (sx * dx + sy * dy) / d > 0.5


def mash_press(it, who, btn, sx, sy) -> None:
    """A player's button press in the lock-up: pushes the meter his way; the last button (and whether
    the stick was toward the opponent) is the move he goes for when he wins."""
    if it.sim_tie_t < MASH_GRACE:
        return
    sign = 1.0 if who is it.p1 else -1.0
    it.proto_mash = max(-1.0, min(1.0, it.proto_mash + sign * MASH_PER_PRESS * mash_strength(who)))
    it.proto_last[id(who)] = ("T" + btn) if (btn in ("A", "B", "X") and _toward(it, who, sx, sy)) else btn
    it.__dict__.setdefault("proto_stick", {})[id(who)] = (sx, sy)
    if it.p1.control != "CPU" and it.p2.control != "CPU":
        pass


def _mash_won(it, sfx, manager, callouts, sg) -> bool:
    if abs(it.proto_mash) < 1.0:
        return False
    win = it.p1 if it.proto_mash > 0 else it.p2
    lose = it.p2 if win is it.p1 else it.p1
    sg.execute(it, win, lose, it.proto_last.get(id(win), "A"), 0.0, sfx, manager, callouts)
    return True


def mash_update(it, dt, sfx, manager, callouts, sg) -> None:
    it.sim_tie_t += dt
    for w in (it.p1, it.p2):
        w.pose_override = "grapple_lock"
    # a press that filled the meter wins before the CPU's push this frame (checking only after it
    # meant a human could never quite reach the end - every lock-up went to the CPU or timed out)
    if _mash_won(it, sfx, manager, callouts, sg):
        return
    if it.sim_tie_t >= MASH_GRACE:
        for w, sign in ((it.p1, 1.0), (it.p2, -1.0)):
            if w.control == "CPU":
                other = it.p2 if w is it.p1 else it.p1
                if other.control != "CPU":
                    diff = str(getattr(manager, "ai_difficulty", "NORMAL")).upper()
                    diff_mult = {"EASY": 0.78, "NORMAL": 1.0, "HARD": 1.18}.get(diff, 1.0)
                    rate = MASH_CPU_VS_HUMAN * diff_mult * (
                        1.0 + MASH_CPU_VS_HUMAN_VAR * (1.0 if it.proto_noise > 0 else -1.0)
                        * min(1.0, abs(it.proto_noise) / 0.6)
                    )
                else:
                    rate = MASH_CPU_RATE * (1.0 + (it.proto_noise if sign > 0 else -it.proto_noise))
                it.proto_mash += sign * rate * dt * MASH_PER_PRESS * mash_strength(w)
                plan = it.sim_cpu_plan.get(id(w))
                if plan is not None:
                    it.proto_last.setdefault(id(w), plan[1])
        it.proto_mash = max(-1.0, min(1.0, it.proto_mash))
    if _mash_won(it, sfx, manager, callouts, sg):
        return
    if it.sim_tie_t >= MASH_TIMEOUT:
        it.sim_result = "stalemate"
        it._break_stalemate(sfx, manager, callouts=callouts)


BRIDGE_PIN_MOVES = {"PERFECT-PLEX"}


def bridge_pin(sim, att, vic, sfx) -> bool:
    """Roll straight into a bridging pin: the attacker ends beside the man's shoulders (in reach of
    the cover) and the pin starts at once."""
    import math as _m
    if str(att.state) in ("getup", "down", "fall"):
        att.start_state("idle")
    hx, hy = vic.forward() if getattr(vic, "down_prone", False) else (-vic.forward()[0], -vic.forward()[1])
    from sim_style import PX_PER_IN
    att.x, att.y = vic.x + hx * 14.0 * PX_PER_IN, vic.y + hy * 14.0 * PX_PER_IN
    att.set_facing_angle(_m.atan2(vic.y - att.y, vic.x - att.x))
    att.proto_bridge_pin = True
    ok = bool(sim.match.try_pin(att, vic, sfx))
    if not ok:
        att.proto_bridge_pin = False
    return ok
CPU_WHIP_CORNER = 0.35                # how often the CPU whips the man into a corner


def whip_direction(sim) -> None:
    """The Irish whip sends the man where the stick points (a neutral stick: straight away from the
    attacker; the CPU now and then picks a corner). The engine's free-facing release kept a stale
    running direction."""
    import math as _m
    for it in sim.match.interactions:
        if (it.done or it.kind != "grapple" or str(it.move_name) != WHIP or not getattr(it, "defender_released", False)
                or getattr(it, "proto_whip_set", False) or it.loser is None or it.winner is None):
            continue
        it.proto_whip_set = True
        att, vic = it.winner, it.loser
        sx, sy = getattr(it, "proto_stick", {}).get(id(att), (0.0, 0.0))
        if att.control == "CPU" and it.rng.random() < CPU_WHIP_CORNER:
            cs = [(cx, cy) for _, cx, cy in getattr(sim.ring, "corner_points", lambda: [])()] if hasattr(sim.ring, "corner_points") else []
            if not cs:
                from sim_style import CENTER_X, CENTER_Y, ROPE_HALF
                cs = [(CENTER_X + ax * ROPE_HALF, CENTER_Y + ay * ROPE_HALF) for ax in (-1, 1) for ay in (-1, 1)]
            cx, cy = min(cs, key=lambda c: (c[0] - vic.x) ** 2 + (c[1] - vic.y) ** 2)
            sx, sy = cx - vic.x, cy - vic.y
        m = _m.hypot(sx, sy)
        if m > 0.35 or (m > 1e-6 and att.control == "CPU"):
            dx, dy = sx / m, sy / m
        else:
            dx, dy = vic.x - att.x, vic.y - att.y
            d = _m.hypot(dx, dy) or 1.0
            dx, dy = dx / d, dy / d
        vic.rope_vec = (dx, dy)
        vic.rope_dir = 1.0 if dx >= 0.0 else -1.0
        vic.set_facing_angle(_m.atan2(dy, dx))


DIVE_MISS_DAMAGE = 7.0                # a dive onto nothing: crashes and sells
DIVE_MISS_DOWN = 1.8
CPU_CLIMB_CHANCE = 0.4                # per knockdown, when the CPU is near enough to a corner
CPU_CLIMB_FROM_IN = 170.0
CPU_DIVE_REACH_IN = 110.0             # the dive's homing can't cover more than this (its speed is capped)
CPU_SPLASH_PER_S = 1.5                # chance per second of charging a man slumped in the corner
CPU_PERCH_WAIT = 2.0                  # seconds on top before he gives up and climbs down


def corner_move(manager, attacker, victim, sfx, kind="grapple", callouts=None) -> bool:
    """On a man slumped in the corner: a running corner splash, or up on the ropes for 10 punches."""
    from match_manager import Interaction
    from sim_style import PX_PER_IN
    if manager.is_busy(attacker) or manager.is_busy(victim) or str(getattr(victim, "state", "")) != "corner_stun":
        return False
    d = ((attacker.x - victim.x) ** 2 + (attacker.y - victim.y) ** 2) ** 0.5 / PX_PER_IN
    if d > (64.0 if kind == "splash" else 46.0):
        return False
    mv = CORNER_MOVES.get(kind)
    if not mv:
        return False
    it = Interaction("grapple", manager.paired_anims, manager.grapple_mode, rng=manager.rng)
    it.winner = it.p1 = attacker
    it.loser = it.p2 = victim
    attacker.stamina = max(0.0, float(getattr(attacker, "stamina", 100.0)) - 6.0)
    it.start_throw(mv, sfx, manager, callouts=callouts, allow_reverse=False)
    manager.interactions.append(it)
    return True


def dive_landing(w, hit: bool) -> None:
    """A dive that found nobody: he crashes face first and stays down selling it."""
    if hit:
        return
    w.damage = min(100.0, float(w.damage) + DIVE_MISS_DAMAGE * float(getattr(w, "sim_dmg_scale", 1.0)))
    w.since_hit_timer = 0.0
    w.start_state("down")
    w.down_prone = True                       # face first (after start_state, which resets it)
    w.down_duration = DIVE_MISS_DOWN
    w.proto_dive_crash = float(getattr(w, "proto_clock", 0.0))


def cpu_top_rope(w, dec, ring, rng=None):
    """The CPU goes up top: when the opponent is knocked down near a corner it heads there and
    climbs; from the top it dives at him (a body attack onto a downed man, a crossbody at a
    standing one), or climbs back down if he's up and out of range."""
    import math as _m
    import random as _random
    from sim_style import PX_PER_IN
    r = rng or _random
    t = getattr(w, "target", None)
    now = float(getattr(w, "proto_clock", 0.0))
    if t is None or ring is None:
        return dec
    st, tst = str(w.state), str(t.state)
    if st == "top_rope":
        if getattr(w, "corner_climb_t", 0.0) > 0.0:
            dec.btn = ""
            return dec
        w.proto_perch_t = getattr(w, "proto_perch_t", None) or now
        dist = _m.hypot(t.x - w.x, t.y - w.y) / PX_PER_IN
        if tst in ("down", "floor_flat") and dist < CPU_DIVE_REACH_IN:
            dec.btn = "A"
        elif tst in ("idle", "walk", "hit", "block", "getup") and 40.0 < dist < CPU_DIVE_REACH_IN and r.random() < 0.08:
            dec.btn = "B"
        elif now - w.proto_perch_t > CPU_PERCH_WAIT:
            dec.btn = "Y"
        else:
            dec.btn = ""
        dec.move_x = dec.move_y = 0.0
        return dec
    w.proto_perch_t = None
    # a man slumped in the corner: run at him and splash him (A on arrival)
    if tst == "corner_stun":
        dist = _m.hypot(t.x - w.x, t.y - w.y) / PX_PER_IN
        if st in ("rope_run", "rope_rebound") and dist < 60.0:
            dec.btn, dec.move_x, dec.move_y = "A", 0.0, 0.0
            return dec
        if st in ("idle", "walk") and 70.0 < dist < 220.0 and not dec.btn and r.random() < CPU_SPLASH_PER_S / 60.0:
            dec.btn = "Y"
            w.proto_run_at = (t.x - w.x, t.y - w.y)
            return dec
    plan = getattr(w, "proto_tr_plan", None)
    if plan is not None:
        cx, cy, until = plan
        if tst not in ("down", "floor_flat") or now > until or st not in ("idle", "walk", "run"):
            w.proto_tr_plan = None
            return dec
        if ring.nearest_corner(w.x, w.y) is not None:
            w.proto_tr_plan = None
            dec.btn, dec.move_x, dec.move_y = "Y", 0.0, 0.0     # climb
            w.proto_climb_now = True
            return dec
        dx, dy = cx - w.x, cy - w.y
        m = _m.hypot(dx, dy) or 1.0
        dec.btn, dec.move_x, dec.move_y = "", dx / m, dy / m
        return dec
    # a fresh knockdown, the opponent's down long enough, a corner near: maybe go up
    if tst in ("down", "floor_flat") and st in ("idle", "walk") and not dec.btn:
        key = (id(t), round(float(getattr(t, "down_duration", 0.0)), 2), int(getattr(t, "proto_kd_n", 0)))
        if getattr(w, "proto_tr_key", None) != key:
            w.proto_tr_key = key
            left = float(getattr(t, "down_duration", 0.0)) - float(getattr(t, "state_time", 0.0))
            from sim_style import CENTER_X, CENTER_Y, ROPE_HALF
            cs = [(CENTER_X + ax * ROPE_HALF * 0.97, CENTER_Y + ay * ROPE_HALF * 0.97) for ax in (-1, 1) for ay in (-1, 1)]
            cx, cy = min(cs, key=lambda c: (c[0] - w.x) ** 2 + (c[1] - w.y) ** 2)
            d = _m.hypot(cx - w.x, cy - w.y) / PX_PER_IN
            if left > 2.2 and d < CPU_CLIMB_FROM_IN and r.random() < CPU_CLIMB_CHANCE:
                w.proto_tr_plan = (cx, cy, now + left - 0.6)
    return dec


_ENGINE_ROPE_OR_CORNER: dict = {}
CPU_CAGE_CLIMB_DMG = 38.0             # the opponent at least this hurt (and down) before the CPU climbs
CPU_CAGE_CLIMB_CHANCE = 0.55          # per knockdown that qualifies
CPU_CAGE_DIVE_CHANCE = 0.2            # on top with the man down below: sometimes dive instead of escaping
CPU_ESCAPE_PRESS_PER_S = 2.2          # escape presses per second on top (a human mashes to beat it)
ESCAPE_PER_PRESS = 0.06               # escape progress per press on top (plus 0.34/s holding up)
CPU_CLIMB_PRESS_PER_S = 3.0


def _cage_wall_point(ring, x: float, y: float):
    """The nearest point at the foot of a cage wall (inside the ring)."""
    lo_x, hi_x = ring.bounds_at_y(y)
    cs = [(x, ring.min_y + 12.0), (x, ring.max_y - 12.0), (lo_x + 12.0, y), (hi_x - 12.0, y)]
    return min(cs, key=lambda c: (c[0] - x) ** 2 + (c[1] - y) ** 2)


def cpu_cage(w, dec, ring, rng=None):
    """The CPU in a cage match: climbs out when it has the opponent down and hurt, mashes its way
    over the top, now and then dives on him instead; pulls a climbing opponent back down (the
    engine's X yank). Returns a decision, or None to carry on with the normal CPU."""
    import math as _m
    import random as _random
    r = rng or _random
    t = getattr(w, "target", None)
    st = str(w.state)
    now = float(getattr(w, "proto_clock", 0.0))
    if st == "cage_climb":
        dec.btn, dec.move_x, dec.move_y = ("Y" if r.random() < CPU_CLIMB_PRESS_PER_S / 60.0 else ""), 0.0, -1.0
        return dec
    if st == "cage_top":
        if getattr(w, "proto_cage_dive", None) is None:
            down_below = t is not None and str(t.state) in ("down", "floor_flat")
            w.proto_cage_dive = bool(down_below and r.random() < CPU_CAGE_DIVE_CHANCE)
        if w.proto_cage_dive and t is not None and str(t.state) in ("down", "floor_flat") and w.state_time > 0.5:
            dec.btn, dec.move_x, dec.move_y = "A", 0.0, 0.0
        else:
            dec.btn = "Y" if r.random() < CPU_ESCAPE_PRESS_PER_S / 60.0 else ""
            dec.move_x, dec.move_y = 0.0, -1.0
        return dec
    w.proto_cage_dive = None
    if t is None:
        return None
    # the opponent's climbing: get over there and pull him down (X when close)
    if str(t.state) in ("cage_climb", "cage_top"):
        dx, dy = t.x - w.x, t.y - w.y
        d = _m.hypot(dx, dy) or 1.0
        if abs(dx) <= 90.0 and abs(dy) <= 60.0 and w.can_act():
            dec.btn, dec.move_x, dec.move_y = ("X" if r.random() < 0.18 else ""), 0.0, 0.0
        else:
            dec.btn, dec.move_x, dec.move_y = "", dx / d, dy / d
        return dec
    plan = getattr(w, "proto_cage_plan", None)
    if plan is not None:
        px, py, until = plan
        if str(t.state) not in ("down", "floor_flat") or now > until or st not in ("idle", "walk", "run"):
            w.proto_cage_plan = None
            return None
        if ring.nearest_cage_wall(w.x, w.y) is not None and ring.nearest_corner(w.x, w.y) is None:
            w.proto_cage_plan = None
            w.proto_climb_now = True
            dec.btn, dec.move_x, dec.move_y = "Y", 0.0, 0.0
            return dec
        dx, dy = px - w.x, py - w.y
        d = _m.hypot(dx, dy) or 1.0
        dec.btn, dec.move_x, dec.move_y = "", dx / d, dy / d
        return dec
    if str(t.state) in ("down", "floor_flat") and st in ("idle", "walk") and not dec.btn \
            and float(getattr(t, "damage", 0.0)) >= CPU_CAGE_CLIMB_DMG:
        key = (round(float(getattr(t, "down_duration", 0.0)), 2), int(getattr(t, "proto_kd_n", 0)))
        if getattr(w, "proto_cage_key", None) != key:
            w.proto_cage_key = key
            left = float(getattr(t, "down_duration", 0.0)) - float(getattr(t, "state_time", 0.0))
            if left > 1.6 and r.random() < CPU_CAGE_CLIMB_CHANCE:
                px, py = _cage_wall_point(ring, w.x, w.y)
                w.proto_cage_plan = (px, py, now + left + 1.0)
    return None


def run_ropes(w, stick_x: float, stick_y: float, sfx, ring=None) -> None:
    """Y: run the ropes off in the stick's direction (or straight ahead), rebound and come back; at a
    corner, climb the turnbuckle instead; on the turnbuckle, climb down. Y while running stops."""
    import math as _m
    st = str(w.state)
    if st == "top_rope":
        w.z = 0.0
        w.start_state("idle")
        return
    if st in ("rope_run", "rope_rebound"):
        w.start_state("idle")
        return
    if st not in ("idle", "walk", "run", "block") or w.outside_ring:
        return
    corner = ring.nearest_corner(w.x, w.y) if ring is not None else None
    if (ring is not None and getattr(ring, "steel_cage", False) and corner is None
            and ring.nearest_cage_wall(w.x, w.y) is not None):
        _ENGINE_ROPE_OR_CORNER["f"](w, stick_x, ring, sfx, stick_y)      # up the cage wall (the engine's climb)
        return
    if corner is not None:
        from main import turnbuckle_perch_z
        _, cx, cy = corner
        perch_z = turnbuckle_perch_z(w.weight_class)
        w.x, w.y, w.z = cx, cy, perch_z
        w.corner_target_z = perch_z
        w.corner_climb_t = 0.24
        # perched facing the middle of the ring
        from sim_style import CENTER_X, CENTER_Y
        w.set_facing_angle(_m.atan2(CENTER_Y - cy, CENTER_X - cx))
        w.start_state("top_rope")
        return
    mag = _m.hypot(stick_x, stick_y)
    vx_, vy_ = (stick_x / mag, stick_y / mag) if mag > 0.25 else w.forward()
    w.rope_vec = (vx_, vy_)
    w.rope_dir = 1.0 if vx_ >= 0.0 else -1.0
    w.set_facing_angle(_m.atan2(vy_, vx_))
    w.start_state("rope_run")


def keep_spacing(sim) -> None:
    """Push two free-standing wrestlers apart to SPACING_IN (strikes land at arm's length instead of
    chest to chest). Lock-ups, throws, pins and downed bodies are left alone."""
    from sim_style import PX_PER_IN
    ws = [w for w in sim.wrestlers if str(w.state) in FREE_STATES and w.z <= 1.0 and not sim.match.is_busy(w)]
    gap = SPACING_IN * PX_PER_IN
    for i in range(len(ws)):
        for j in range(i + 1, len(ws)):
            a, b = ws[i], ws[j]
            if a.outside_ring != b.outside_ring:
                continue
            dx, dy = b.x - a.x, b.y - a.y
            d = (dx * dx + dy * dy) ** 0.5
            if d >= gap or d < 1e-6:
                continue
            push = (gap - d) * 0.5
            ux, uy = dx / d, dy / d
            a.x -= ux * push
            a.y -= uy * push
            b.x += ux * push
            b.y += uy * push


def _interaction_of(match, w):
    for it in getattr(match, "interactions", []):
        if not it.done and w in (getattr(it, "p1", None), getattr(it, "p2", None),
                                 getattr(it, "attacker", None), getattr(it, "victim", None),
                                 getattr(it, "winner", None), getattr(it, "loser", None)):
            return it
    return None


def _downed_near(sim, actor):
    from main import active_enemies
    for e in active_enemies(actor, sim.wrestlers):
        if e.outside_ring == actor.outside_ring and actor.near_downed(e) and not sim.match.is_busy(e):
            return e
    return None


def filter_action(sim, actor, btn: str):
    """What a button press becomes in the prototype: (kind, btn) with kind in
    'pass' (original handler), 'punch', 'kick', 'pin', or None (ignored)."""
    if btn in PASS_BUTTONS:
        return "pass", btn
    if actor.control == "CPU" and btn == "FIN":
        btn = "X"                                     # the CPU's finisher urge becomes a lock-up
    if sim.match.is_busy(actor):
        it = _interaction_of(sim.match, actor)
        if it is not None and it.kind == "grapple" and getattr(it, "phase", "") == "tie":
            return ("pass", btn) if btn in GRAPPLE_BUTTONS else (None, btn)
        if it is not None and it.kind == "grapple":
            return None, btn                          # mid-move: nothing to press
        return "pass", btn                            # pins: kick-out presses
    if str(actor.state) in ("cage_climb", "cage_top"):
        if str(actor.state) == "cage_top" and btn in ("Y", "RING"):
            # each press over the top counts for less than the engine's (0.16): an escape takes a few
            # seconds of mashing, long enough for the other man to get there and pull him down
            from sim_grapple import wear
            gain = ESCAPE_PER_PRESS * (1.0 - 0.4 * wear(actor))
            actor.cage_escape_prog = max(0.0, float(actor.cage_escape_prog) - (0.16 - gain))
        return "pass", btn                            # the cage: Y / A climb and escape, A / B dive, X down
    ring = getattr(sim, "ring", None)
    if ring is not None and getattr(ring, "steel_cage", False):
        if btn == "X" and any(str(e.state) in ("cage_climb", "cage_top") for e in sim.wrestlers
                              if e is not actor and e.team_id != actor.team_id):
            return "pass", btn                        # X: yank the climber off the cage
        if btn == "Y" and ring.nearest_cage_wall(actor.x, actor.y) is not None \
                and ring.nearest_corner(actor.x, actor.y) is None \
                and (getattr(actor, "proto_climb_now", False) or _downed_near(sim, actor) is None):
            actor.proto_climb_now = False
            return "ropes", btn                       # Y at the wall: climb the cage
    downed = _downed_near(sim, actor)
    if str(actor.state) == "top_rope":
        return {"A": "dive", "B": "crossbody", "Y": "ropes"}.get(btn, None), btn
    if btn == "Y":
        if getattr(actor, "proto_climb_now", False):
            actor.proto_climb_now = False
            return "ropes", btn
        if downed is not None:
            return "legdrop", btn
        return "ropes", btn                           # Y: run the ropes / climb at a corner (Y again stops)
    if btn not in ("A", "B", "X"):
        return None, btn                              # FIN: gone
    if downed is not None:
        return {"A": "stomp", "B": "elbow", "X": "pin"}[btn], btn
    if btn == "X" and actor.control == "CPU":
        # pacing: the CPU works the opponent over with strikes between lock-ups
        now = float(getattr(sim, "match_elapsed", 0.0))
        if now < getattr(actor, "proto_next_lockup", 0.0):
            return "pass", ("A" if (int(now * 7) % 3) else "B")
        actor.proto_next_lockup = now + CPU_LOCKUP_GAP[0] + (CPU_LOCKUP_GAP[1] - CPU_LOCKUP_GAP[0]) * ((now * 0.37) % 1.0)
    return "pass", btn


IMPACT_SOUNDS = {"punch_1", "punch_2", "punch_3", "kick", "chop", "slap", "club", "body_hit", "superkick", "stomp",
                 "slam", "slam_heavy", "slam_finisher", "mat", "bounce", "rope", "corner_crash", "shoulder_bump",
                 "guard_block", "parry", "whiff", "miss", "lockup", "grab", "step_run"}


def sound_allowed(event_id: str) -> bool:
    """The prototype's sound: bodies making contact (strikes, blocks, lock-ups, landings, ropes)."""
    from sfx import SEMANTIC_EVENT_TO_CUE
    return SEMANTIC_EVENT_TO_CUE.get(event_id, event_id) in IMPACT_SOUNDS


def install_audio() -> None:
    import sfx
    SB = sfx.SoundBank
    orig_emit = SB.emit_audio

    def emit_audio(self, event_id, *args, **kwargs):
        if not sound_allowed(str(event_id)):
            return False
        return orig_emit(self, event_id, *args, **kwargs)

    def no_music(self, force=False):
        try:
            self.stop_bgm()
        except Exception:
            pass
    SB.emit_audio = emit_audio
    SB._start_crowd_beds = lambda self: None          # no crowd bed loops
    SB._sync_bgm_for_mode = no_music                  # no match / victory music


def install() -> None:
    """Restrict the match to punch / kick / lock-up / body slam / cover (idempotent)."""
    global _installed
    if _installed:
        return
    _installed = True
    import main
    import sim_grapple
    from match_manager import Interaction

    # --- throws: always the body slam ------------------------------------------------------------
    orig_throw = Interaction.start_throw

    def start_throw(self, move_name, *args, **kwargs):
        new = substitute(move_name, getattr(self, "winner", None), kwargs.get("input_btn", "A"),
                         getattr(self, "loser", None))
        if new != move_name:
            manager = args[1] if len(args) > 1 else kwargs.get("manager")
            log = getattr(manager, "sim_log", None)
            if log and log[-1].get("kind") == "move" and log[-1].get("move") == move_name:
                log[-1]["move"] = new             # the match rating sees what was performed
        return orig_throw(self, new, *args, **kwargs)
    Interaction.start_throw = start_throw

    # --- lock-up: A / B / X / Y from GRAPPLE_TABLE by the opponent's damage -------------------------
    orig_begin, orig_press = sim_grapple.begin_tie, sim_grapple.press

    def _cpu_button(rng):
        r, acc = rng.random(), 0.0
        for b, wgt in CPU_GRAPPLE_WEIGHTS:
            acc += wgt
            if r < acc:
                return b
        return "A"

    def begin_tie(it, manager):
        orig_begin(it, manager)
        plan = {}
        for k, p_ in it.sim_cpu_plan.items():
            w = it.p1 if id(it.p1) == k else it.p2
            other = it.p2 if w is it.p1 else it.p1
            # the CPU saves its finisher for a worn opponent (where it lands); until then, X is only an X move
            ready = (float(getattr(w, "momentum", 0.0)) >= 100.0
                     and float(getattr(other, "damage", 0.0)) >= FINISHER_SURE_DMG)
            b = "X" if ready else _cpu_button(it.rng)
            if b == "X" and not ready and float(getattr(w, "momentum", 0.0)) >= 100.0:
                b = "A"
            plan[k] = (p_[0], b, 0.0, 0.0)
        it.sim_cpu_plan = plan
        it.sim_cpu_move = {}
        it.proto_mash = 0.0                       # + : p1 winning, - : p2 winning
        it.proto_last = {}                        # id -> the last button pressed (with toward)
        it.proto_noise = it.rng.uniform(0.25, 0.6) * (1 if it.rng.random() < 0.5 else -1)   # one CPU leans in harder

    def press(it, who, btn, sx, sy):
        if btn not in GRAPPLE_BUTTONS:
            return
        if getattr(it, "phase", "") == "tie" and it.sim_rear_lead is None and hasattr(it, "proto_mash"):
            mash_press(it, who, btn, sx, sy)
            return
        orig_press(it, who, btn, sx, sy)

    def pick_move(it, winner, loser, btn, sx, manager):
        return grapple_move(btn, loser, winner)

    orig_update_tie = sim_grapple.update_tie

    def update_tie(it, dt, sfx, manager, callouts):
        if it.sim_rear_lead is not None or not hasattr(it, "proto_mash"):
            return orig_update_tie(it, dt, sfx, manager, callouts)
        mash_update(it, dt, sfx, manager, callouts, sim_grapple)
    sim_grapple.update_tie = update_tie
    sim_grapple.begin_tie, sim_grapple.press, sim_grapple.pick_move = begin_tie, press, pick_move
    import match_manager as _MM
    if hasattr(_MM, "sim_grapple"):
        _MM.sim_grapple.update_tie = update_tie

    from render3d import choreo
    choreo.SUPLEX_DELAYED = True              # the held, Fire Pro style delayed suplex the sprites show
    choreo.BODY_SLAM_STYLE = "fp"             # scoop, carry with a step, slam (live models)
    choreo._CACHE.clear()

    # the suplex hang plays slowed on screen (the sim's timing and rules are unchanged)
    orig_scale = sim_grapple.presentation_time_scale

    def presentation_time_scale(sim):
        s = orig_scale(sim)
        for it in getattr(getattr(sim, "match", None), "interactions", ()):
            if not it.done and it.kind == "grapple" and it.phase == "throw" and it.move_name == SUPLEX:
                s = min(s, suplex_time_scale(it))
        return s
    sim_grapple.presentation_time_scale = presentation_time_scale

    # --- every button press ----------------------------------------------------------------------
    orig_handle = main.MatchSimulation.handle_action

    def handle_action(self, actor, btn, stick_x, stick_y, sfx, *args, **kwargs):
        kind, b = filter_action(self, actor, btn)
        if kind == "pass":
            return orig_handle(self, actor, b, stick_x, stick_y, sfx, *args, **kwargs)
        if kind == "ropes":
            ra = getattr(actor, "proto_run_at", None)
            if ra is not None:
                actor.proto_run_at = None
                stick_x, stick_y = ra
            run_ropes(actor, stick_x, stick_y, sfx, self.ring)
        elif kind in ("dive", "crossbody"):
            from main import active_enemies
            tgt = min(active_enemies(actor, self.wrestlers),
                      key=lambda e: (e.x - actor.x) ** 2 + (e.y - actor.y) ** 2, default=None)
            actor.trigger_dive(sfx, target=tgt, dive_variant="crossbody" if kind == "crossbody" else "")
        elif kind in ("stomp", "elbow", "legdrop"):
            tgt = _downed_near(self, actor)
            if tgt is not None:
                {"stomp": actor.trigger_stomp, "elbow": actor.trigger_elbow_drop,
                 "legdrop": actor.trigger_leg_drop}[kind](tgt, sfx)
        elif kind == "punch":
            actor.proto_strike_dir = _strike_direction(actor, stick_x, stick_y)
            actor.trigger_punch(sfx)
        elif kind == "kick":
            actor.proto_strike_dir = _strike_direction(actor, stick_x, stick_y)
            actor.trigger_kick(sfx)
        elif kind == "pin":
            tgt = _downed_near(self, actor)
            if tgt is not None:
                self.match.try_pin(actor, tgt, sfx)
    main.MatchSimulation.handle_action = handle_action

    # --- strikes: B is a plain front kick to the body (not the big boot knockdown) ----------------
    W = main.Wrestler
    orig_kick, orig_take, orig_punch = W.trigger_kick, W.take_hit, W.trigger_punch

    def _strike_direction(actor, sx: float, sy: float) -> str:
        """Map player stick vector relative to target into 'toward', 'away', or 'neutral'."""
        if getattr(actor, "control", "CPU") == "CPU":
            return "neutral"
        mag = (sx * sx + sy * sy) ** 0.5
        if mag < 0.45:
            return "neutral"
        tgt = getattr(actor, "target", None)
        if tgt is None:
            return "neutral"
        dx, dy = tgt.x - actor.x, tgt.y - actor.y
        d = (dx * dx + dy * dy) ** 0.5 or 1.0
        dot = (sx * dx + sy * dy) / (mag * d)
        if dot > 0.50:
            return "toward"
        if dot < -0.50:
            return "away"
        return "neutral"

    def trigger_kick(self, sfx):
        orig_kick(self, sfx)
        if self.state == "kick":
            from render3d import strikes as _SK
            from sim_style import PX_PER_IN
            self.strike_variant = ""
            self.proto_strike_n = int(getattr(self, "proto_strike_n", 0)) + 1
            now = float(getattr(self, "proto_clock", 0.0))
            after_punch = now - float(getattr(self, "proto_last_punch", -99.0)) < _SK.ROUNDHOUSE_AFTER_PUNCH
            self.proto_spin = False
            import math as _m
            tgt = getattr(self, "target", None)
            dist_in = _m.hypot(tgt.x - self.x, tgt.y - self.y) / PX_PER_IN if tgt is not None else 40.0
            sdir = str(getattr(self, "proto_strike_dir", "neutral") or "neutral")
            self.live_strike_id = _SK.select_kick_move(
                roundhouse=after_punch,
                legend=str(getattr(self, "roster_id", "")),
                dist_in=dist_in,
                strike_n=self.proto_strike_n,
                direction=sdir,
                running=bool(self.attack_momentum),
            )
            self.proto_strike_dir = "neutral"

    def trigger_punch(self, sfx):
        orig_punch(self, sfx)
        if self.state == "punch":
            from render3d import strikes as _SK
            self.proto_last_punch = float(getattr(self, "proto_clock", 0.0))
            self.proto_strike_n = int(getattr(self, "proto_strike_n", 0)) + 1
            self.proto_punch_style = ""
            tgt = getattr(self, "target", None)
            if tgt is not None and str(tgt.state) == "block" and not self.attack_momentum:
                # a high guard: go downstairs - a body punch under the forearms
                self.combo_step = max(1, int(self.combo_step))
                self.proto_punch_style = "body"
            sdir = str(getattr(self, "proto_strike_dir", "neutral") or "neutral")
            self.live_strike_id = _SK.select_punch_move(
                int(getattr(self, "combo_step", 0)),
                style=self.proto_punch_style or "head",
                legend=str(getattr(self, "roster_id", "")),
                strike_n=self.proto_strike_n,
                direction=sdir,
                running=bool(self.attack_momentum),
            )
            self.proto_strike_dir = "neutral"

    def take_hit(self, attacker, heavy, sfx, is_kick=False):
        from render3d.strike_library import STRIKE_LIBRARY as _SL
        mid = str(getattr(attacker, "live_strike_id", "") or "")
        sdef = _SL.get(mid)
        was_attacking = str(self.state) in ("punch", "kick") and float(getattr(self, "state_time", 0.0)) < 0.25
        was_blocking = str(self.state) == "block"
        self.struck_kind = "kick" if is_kick else "punch"      # the sell: doubled over vs rocked back
        self.struck_by = attacker                              # live reactions match the blow
        self.struck_step = int(getattr(attacker, "combo_step", 0))
        if (was_blocking and not is_kick and str(attacker.state) == "punch"
                and (getattr(attacker, "proto_punch_style", "") == "body" or mid == "body_punch")
                and (int(getattr(attacker, "proto_strike_n", 0)) * 7) % 10 < int(BODY_SHOT_BEATS_GUARD * 10)):
            # body shot gets in under the high guard
            self.state = "idle"
            self.block_hold_time = 0.0
        elif was_blocking and sdef is not None and sdef.heavy:
            # Heavy strikes pressure a standing guard; low stamina triggers guard-break!
            drain = sdef.stamina_cost * 1.6
            self.stamina = max(0.0, float(getattr(self, "stamina", 100.0)) - drain)
            if self.stamina <= 10.0:
                self.state = "idle"
                self.block_hold_time = 0.0
        out = orig_take(self, attacker, heavy, sfx, is_kick)
        if str(self.state) == "hit":
            if sdef is not None and sdef.sfx_event in ("chop", "slap", "superkick", "club", "body_hit"):
                try:
                    sfx.play(sdef.sfx_event)
                except Exception:
                    pass
            if was_attacking and sdef is not None and sdef.knockdown_on_counter:
                # Counter-hit heavy strike bonus damage & extra pushback
                self.damage = min(100.0, float(getattr(self, "damage", 0.0)) + sdef.damage * 0.22)
                self.vx, self.vy = self.vx * 1.35, self.vy * 1.35
            k = HIT_KNOCKBACK["kick" if is_kick else "punch"]
            self.vx, self.vy = self.vx * k, self.vy * k
        return out
    W.trigger_kick, W.take_hit, W.trigger_punch = trigger_kick, take_hit, trigger_punch

    # --- the spinning heel kick runs longer (its hit window stretches with it) --------------------
    import anim_manifest as AM
    from render3d.strikes import SPIN_DUR_SCALE, PUNCH_DUR_SCALE, KICK_DUR_SCALE, STOMP_DUR_SCALE
    orig_window = AM.strike_window_from_manifest
    orig_total = main.strike_total_duration
    orig_update = W.update
    _upd = {"w": None}

    def strike_window_from_manifest(actor):
        dur, p_now, lo, hi = orig_window(actor)
        st = str(getattr(actor, "state", ""))
        from render3d.strike_library import STRIKE_LIBRARY
        mid = str(getattr(actor, "live_strike_id", "") or "")
        if st == "stomp":
            sdef = STRIKE_LIBRARY["standing_stomp"]
            dur = sdef.duration_s
            p_now = float(actor.state_time) / max(1e-4, dur)
            lo, hi = sdef.active_u_window
        elif st in ("punch", "kick"):
            if mid not in STRIKE_LIBRARY:
                if getattr(actor, "attack_momentum", False):
                    mid = "running_big_boot" if st == "kick" else "running_lariat"
                elif st == "kick":
                    mid = "front_kick"
                else:
                    step = max(0, min(2, int(getattr(actor, "combo_step", 0))))
                    mid = ("jab", "straight_punch", "right_hook")[step]
            sdef = STRIKE_LIBRARY[mid]
            dur = sdef.duration_s
            p_now = float(actor.state_time) / max(1e-4, dur)
            lo, hi = sdef.active_u_window
        return dur, p_now, lo, hi

    def strike_total_duration(state, *a, **k):
        from render3d.strike_library import STRIKE_LIBRARY
        w = _upd["w"]
        running = (a[1] if len(a) > 1 else k.get("attack_momentum", False))
        landed = (a[2] if len(a) > 2 else k.get("landed", True))
        mid = str(getattr(w, "live_strike_id", "") or "") if w is not None else ""
        if state == "stomp":
            sdef = STRIKE_LIBRARY["standing_stomp"]
            return sdef.duration_s if landed else sdef.whiff_duration_s
        if state in ("punch", "kick"):
            if mid not in STRIKE_LIBRARY:
                if running:
                    mid = "running_big_boot" if state == "kick" else "running_lariat"
                elif state == "kick":
                    mid = "front_kick"
                else:
                    step = a[0] if a else k.get("combo_step", getattr(w, "combo_step", 0) if w is not None else 0)
                    mid = ("jab", "straight_punch", "right_hook")[max(0, min(2, int(step or 0)))]
            sdef = STRIKE_LIBRARY[mid]
            return sdef.duration_s if landed else sdef.whiff_duration_s
        return orig_total(state, *a, **k)

    def update(self, *a, **k):
        _upd["w"] = self
        before = float(getattr(self, "damage", 0.0))
        was_dive = str(self.state) == "dive"
        dive_hit = bool(getattr(self, "attack_has_hit", False) or getattr(self, "attack_hit_ids", None))
        try:
            return orig_update(self, *a, **k)
        finally:
            _upd["w"] = None
            if was_dive and str(self.state) == "getup":
                dive_landing(self, dive_hit or bool(getattr(self, "attack_has_hit", False)
                                                    or getattr(self, "attack_hit_ids", None)))
            # resting heals some of a beating, not all of it: damage can't recover below
            # HEAL_KEEP x the most it has been (a good defender can't reset to fresh forever)
            peak = max(float(getattr(self, "proto_peak_damage", 0.0)), before, float(self.damage))
            self.proto_peak_damage = peak
            floor = HEAL_KEEP * peak
            if self.damage < before and self.damage < floor:
                self.damage = min(before, floor)
    AM.strike_window_from_manifest = strike_window_from_manifest
    main.strike_total_duration = strike_total_duration
    W.update = update

    # --- CPU defence and offence around the guard -----------------------------------------------
    orig_decide = main.decide_ai

    def decide_ai(w, *args, **kwargs):
        cd0 = float(getattr(w, "ai_attack_cooldown", 0.0))
        dec = orig_decide(w, *args, **kwargs)
        if dec.btn in CPU_DROPPED_BUTTONS:
            # a taunt / ring exit / rope run the prototype doesn't have: drop it, and give
            # back the cooldown it cost, so the CPU carries on instead of standing around (a heel
            # who "taunts" over a downed man every few seconds would otherwise stall and heal)
            dec.btn = ""
            w.ai_attack_cooldown = min(float(getattr(w, "ai_attack_cooldown", 0.0)), cd0)
            if hasattr(w, "ai_bailout_stall_t"):
                w.ai_bailout_stall_t = 0.0
            w._heel_bailout_pending = False
        ring = args[2] if len(args) > 2 else kwargs.get("ring")
        if ring is not None and getattr(ring, "steel_cage", False):
            cd = cpu_cage(w, dec, ring, kwargs.get("rng"))
            if cd is not None:
                return cd
        dec = cpu_top_rope(w, dec, ring, kwargs.get("rng"))
        return cpu_cover(w, cpu_guard_tactics(w, dec, kwargs.get("rng")), kwargs.get("rng"))
    main.decide_ai = decide_ai

    # --- strike reach: longer, to match the wider fighting distance (not the classic numbers) -------
    import collision_shapes as CS
    orig_spec = CS.get_strike_hitbox_spec

    def get_strike_hitbox_spec(actor):
        lb, heavy, sweep, prio = orig_spec(actor)
        st = str(getattr(actor, "state", ""))
        from render3d.strike_library import STRIKE_LIBRARY
        from sim_style import PX_PER_IN
        mid = str(getattr(actor, "live_strike_id", "") or "")
        if lb is not None and st in ("punch", "kick") and not getattr(actor, "attack_momentum", False) and mid in STRIKE_LIBRARY:
            sdef = STRIKE_LIBRARY[mid]
            # Honest range in sim pixels: effective_range_in minus defender hurtbox radius (~11 in)
            reach_px = max(72.0, (sdef.effective_range_in - 9.0) * PX_PER_IN)
            z_lo_px = max(0.0, sdef.target_height_in[0] * PX_PER_IN * 0.65)
            z_hi_px = max(z_lo_px + 28.0, sdef.target_height_in[1] * PX_PER_IN * 0.85)
            lb = CS.LocalBox(lb.front_lo, reach_px, lb.depth_half + 4.0, z_lo_px, z_hi_px,
                             kind=lb.kind, label=sdef.move_id)
            return lb, bool(sdef.heavy), sweep, (1 if sdef.heavy else 0)
        if lb is not None and st in STRIKE_REACH_PLUS and lb.label in ("jab", "cross", "haymaker", "big_boot"):
            lb = CS.LocalBox(lb.front_lo, lb.front_hi + STRIKE_REACH_PLUS[st], lb.depth_half, lb.z_lo, lb.z_hi,
                             kind=lb.kind, label=lb.label)
        return lb, heavy, sweep, prio
    CS.get_strike_hitbox_spec = get_strike_hitbox_spec

    # --- spacing: free-standing wrestlers keep about an arm's length apart -------------------------
    orig_step = main.MatchSimulation.step_fixed_tick

    def step_fixed_tick(self, *args, **kwargs):
        sprint_speed(self)
        for w in self.wrestlers:
            w.proto_clock = float(getattr(self, "match_elapsed", 0.0))
            cs = CPU_STYLE.get(str(getattr(w, "roster_id", "")))
            if cs and w.control == "CPU" and getattr(w, "ai_style", "") != cs:
                w.ai_style = cs
        from render3d import choreo as _ch
        throwing = [it for it in self.match.interactions
                    if not it.done and it.kind == "grapple" and it.phase == "throw"
                    and (_ch.keys_for(it.move_name) or [None])[-1] is not None
                    and _ch.keys_for(it.move_name)[-1].aground]
        bridging = [it for it in self.match.interactions
                    if not it.done and it.kind == "grapple" and it.phase == "throw"
                    and it.winner is not None and it.move_name in BRIDGE_PIN_MOVES]
        out = orig_step(self, *args, **kwargs)
        whip_direction(self)
        for it in bridging:
            # Perfect-plex: the suplex rolls straight into a bridging pin
            if it.done and it.loser is not None and str(it.loser.state) in ("down", "floor_flat") \
                    and getattr(it, "sim_result", "landed") != "reversed":
                bridge_pin(self, it.winner, it.loser, args[-1])
        for w in self.wrestlers:
            if getattr(w, "proto_bridge_pin", False) and not any(
                    i.kind == "pin" and not i.done and getattr(i, "actor", None) is w for i in self.match.interactions):
                if str(w.state) not in ("throw_atk", "pin_atk"):
                    w.proto_bridge_pin = False
        for it in throwing:
            # moves that take the attacker down with them (suplexes, DDT, piledriver): he gets up off
            # the mat, not out of thin air
            if it.done and it.winner is not None and str(it.winner.state) in FREE_STATES:
                it.winner.start_state("getup")
        keep_spacing(self)
        return out
    main.MatchSimulation.step_fixed_tick = step_fixed_tick

    # --- audio: contact sounds only (no music, crowd, announcer, calls, grunts, bell or UI) --------
    install_audio()

    # --- CPU circling: after the feel-out it still circles now and then between exchanges ---------
    import sim_ai
    orig_feel = sim_ai.feel_out_motion

    def feel_out_motion(w, target, dec, act):
        if act != 1 and not dec.btn:
            n = int(getattr(w, "proto_circle_ticks", 0)) + 1
            w.proto_circle_ticks = n
            if n % CIRCLE_PERIOD < CIRCLE_TICKS:
                return orig_feel(w, target, dec, 1)
        return orig_feel(w, target, dec, act)
    sim_ai.feel_out_motion = feel_out_motion

    # --- only the clips this prototype draws are loaded --------------------------------------------
    from render3d import sim_bridge as SB
    SB.RIG_CLIP_FILTER = set(CLIPS)

    # --- safety net: the other move entry points do nothing --------------------------------------

    def _no(*_a, **_k):
        return False

    _ENGINE_ROPE_OR_CORNER["f"] = W.trigger_rope_or_corner     # kept for the cage climb

    def trigger_rope_or_corner(self, stick_x, ring, sfx, stick_y=0.0):
        run_ropes(self, stick_x, stick_y, sfx, ring)
    W.trigger_rope_or_corner = trigger_rope_or_corner
    for name in ("trigger_knee_drop", "trigger_fist_drop"):
        setattr(W, name, _no)
    from match_manager import MatchManager
    def try_corner_interaction(self, attacker, victim, sfx, kind="grapple", stick_y=0.0, callouts=None, **_k):
        return corner_move(self, attacker, victim, sfx, kind, callouts)
    MatchManager.try_corner_interaction = try_corner_interaction
    for name in ("try_finisher", "try_midmatch_submission", "try_hair_pullup",
                 "try_tag_double_team"):
        if hasattr(MatchManager, name):
            setattr(MatchManager, name, _no)
