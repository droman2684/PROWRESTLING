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
ALLOWED = ({m for row in GRAPPLE_TABLE.values() for m in row} | set(TOWARD_TABLE) | {WHIP} | RUNNING_MOVES)
FINISHER_TIER = "medium"              # finisher on a fresh opponent: needs him a little worn
FINISHER_SURE_DMG = 35.0              # from this damage on, a full meter's finisher lands
# the CPU's lock-up buttons (T = stick toward the opponent)
CPU_GRAPPLE_WEIGHTS = (("A", 0.24), ("B", 0.22), ("X", 0.18), ("TA", 0.16), ("Y", 0.20))
GRAPPLE_BUTTONS = ("A", "B", "X", "Y")

# ---- the mash lock-up (classic tug-of-war) ----
MASH_PER_PRESS = 0.24                 # meter per button press (a full meter is 1.0 either way)
MASH_CPU_RATE = 5.2                   # CPU presses per second, before strength and wear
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
SPIN_KICKERS = {"owen"}               # B is a spinning heel kick for these legends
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


def mash_update(it, dt, sfx, manager, callouts, sg) -> None:
    it.sim_tie_t += dt
    for w in (it.p1, it.p2):
        w.pose_override = "grapple_lock"
    if it.sim_tie_t >= MASH_GRACE:
        for w, sign in ((it.p1, 1.0), (it.p2, -1.0)):
            if w.control == "CPU":
                rate = MASH_CPU_RATE * (1.0 + (it.proto_noise if sign > 0 else -it.proto_noise))
                it.proto_mash += sign * rate * dt * MASH_PER_PRESS * mash_strength(w)
                plan = it.sim_cpu_plan.get(id(w))
                if plan is not None:
                    it.proto_last.setdefault(id(w), plan[1])
        it.proto_mash = max(-1.0, min(1.0, it.proto_mash))
    if abs(it.proto_mash) >= 1.0:
        win = it.p1 if it.proto_mash > 0 else it.p2
        lose = it.p2 if win is it.p1 else it.p1
        btn = it.proto_last.get(id(win), "A")
        sg.execute(it, win, lose, btn, 0.0, sfx, manager, callouts)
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
    downed = _downed_near(sim, actor)
    if str(actor.state) == "top_rope":
        return {"A": "dive", "B": "crossbody", "Y": "ropes"}.get(btn, None), btn
    if btn == "Y":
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


IMPACT_SOUNDS = {"punch_1", "punch_2", "punch_3", "kick", "chop", "superkick", "stomp", "slam", "slam_heavy",
                 "slam_finisher", "mat", "bounce", "rope", "corner_crash", "shoulder_bump", "guard_block",
                 "parry", "whiff", "miss", "lockup", "grab", "step_run"}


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
            actor.trigger_punch(sfx)
        elif kind == "kick":
            actor.trigger_kick(sfx)
        elif kind == "pin":
            tgt = _downed_near(self, actor)
            if tgt is not None:
                self.match.try_pin(actor, tgt, sfx)
    main.MatchSimulation.handle_action = handle_action

    # --- strikes: B is a plain front kick to the body (not the big boot knockdown) ----------------
    W = main.Wrestler
    orig_kick, orig_take, orig_punch = W.trigger_kick, W.take_hit, W.trigger_punch

    def trigger_kick(self, sfx):
        orig_kick(self, sfx)
        if self.state == "kick":
            self.strike_variant = ""
            self.proto_strike_n = int(getattr(self, "proto_strike_n", 0)) + 1
            # Owen's B: the spinning heel kick (a kick straight off a punch stays the roundhouse)
            now = float(getattr(self, "proto_clock", 0.0))
            after_punch = now - float(getattr(self, "proto_last_punch", -99.0)) < 0.8
            self.proto_spin = (str(getattr(self, "roster_id", "")) in SPIN_KICKERS and not after_punch
                               and not self.attack_momentum)

    def trigger_punch(self, sfx):
        orig_punch(self, sfx)
        if self.state == "punch":
            self.proto_last_punch = float(getattr(self, "proto_clock", 0.0))
            self.proto_strike_n = int(getattr(self, "proto_strike_n", 0)) + 1
            self.proto_punch_style = ""
            tgt = getattr(self, "target", None)
            if tgt is not None and str(tgt.state) == "block" and not self.attack_momentum:
                # a high guard: go downstairs - a cross / hook to the body, under the forearms
                self.combo_step = max(1, int(self.combo_step))
                self.proto_punch_style = "body"

    def take_hit(self, attacker, heavy, sfx, is_kick=False):
        self.struck_kind = "kick" if is_kick else "punch"      # the sell: doubled over vs rocked back
        self.struck_by = attacker                              # live reactions match the blow
        self.struck_step = int(getattr(attacker, "combo_step", 0))
        if (str(self.state) == "block" and not is_kick and str(attacker.state) == "punch"
                and getattr(attacker, "proto_punch_style", "") == "body"
                and (int(getattr(attacker, "proto_strike_n", 0)) * 7) % 10 < int(BODY_SHOT_BEATS_GUARD * 10)):
            # the body shot gets in under the high guard: it lands as a hit (otherwise an elbow
            # drops in time and it is blocked)
            self.state = "idle"
            self.block_hold_time = 0.0
        out = orig_take(self, attacker, heavy, sfx, is_kick)
        if str(self.state) == "hit":
            # driven back by the blow (a kick to the gut much more): the bodies separate instead of
            # the doubled-over victim folding into the kicker, and the feet stagger to follow
            k = HIT_KNOCKBACK["kick" if is_kick else "punch"]
            self.vx, self.vy = self.vx * k, self.vy * k
        return out
    W.trigger_kick, W.take_hit, W.trigger_punch = trigger_kick, take_hit, trigger_punch

    # --- the spinning heel kick runs longer (its hit window stretches with it) --------------------
    import anim_manifest as AM
    from render3d.strikes import SPIN_DUR_SCALE
    orig_window = AM.strike_window_from_manifest
    orig_total = main.strike_total_duration
    orig_update = W.update
    _upd = {"w": None}

    def strike_window_from_manifest(actor):
        dur, p_now, lo, hi = orig_window(actor)
        if str(getattr(actor, "state", "")) == "kick" and getattr(actor, "proto_spin", False):
            dur *= SPIN_DUR_SCALE
            p_now = float(actor.state_time) / max(1e-4, dur)
        return dur, p_now, lo, hi

    def strike_total_duration(state, *a, **k):
        d = orig_total(state, *a, **k)
        w = _upd["w"]
        if state == "kick" and w is not None and getattr(w, "proto_spin", False):
            d *= SPIN_DUR_SCALE
        return d

    def update(self, *a, **k):
        _upd["w"] = self
        before = float(getattr(self, "damage", 0.0))
        try:
            return orig_update(self, *a, **k)
        finally:
            _upd["w"] = None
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
        return cpu_cover(w, cpu_guard_tactics(w, dec, kwargs.get("rng")), kwargs.get("rng"))
    main.decide_ai = decide_ai

    # --- strike reach: longer, to match the wider fighting distance (not the classic numbers) -------
    import collision_shapes as CS
    orig_spec = CS.get_strike_hitbox_spec

    def get_strike_hitbox_spec(actor):
        lb, heavy, sweep, prio = orig_spec(actor)
        st = str(getattr(actor, "state", ""))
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

    def trigger_rope_or_corner(self, stick_x, ring, sfx, stick_y=0.0):
        run_ropes(self, stick_x, stick_y, sfx, ring)
    W.trigger_rope_or_corner = trigger_rope_or_corner
    for name in ("trigger_knee_drop", "trigger_fist_drop"):
        setattr(W, name, _no)
    from match_manager import MatchManager
    for name in ("try_finisher", "try_midmatch_submission", "try_hair_pullup", "try_corner_interaction",
                 "try_tag_double_team"):
        if hasattr(MatchManager, name):
            setattr(MatchManager, name, _no)
