"""Hogan vs Warrior prototype: a complete SIM 3D match drawn entirely with the pre-rendered 3D
characters (build/sprites/<legend>_rig, tools/blender3d/render_sprites_rig.py).

The move set:
    A  punch            B  kick            X  grapple (lock-up)       Y  sprint
    in the lock-up: A / B / X / Y throw a move that grows with the opponent's damage
                    (GRAPPLE_TABLE: fresh < 25 %, worn 25-50 %, beaten 50 %+)
    opponent down:   X  cover       (A / B still punch and kick)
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
    "Y": ("HEADBUTT",    "DDT",             "POWERBOMB"),
}
DAMAGE_PHASES = (25.0, 50.0)
PHASE_TIER = ("weak", "medium", "strong")
ALLOWED = {m for row in GRAPPLE_TABLE.values() for m in row}
CPU_GRAPPLE_WEIGHTS = (("A", 0.30), ("B", 0.27), ("X", 0.23), ("Y", 0.20))   # the CPU's lock-up buttons


def damage_phase(defender) -> int:
    """0 fresh, 1 worn, 2 beaten (the opponent's damage)."""
    d = float(getattr(defender, "damage", 0.0))
    return 0 if d < DAMAGE_PHASES[0] else (1 if d < DAMAGE_PHASES[1] else 2)


def grapple_move(btn: str, defender) -> tuple[str, str]:
    """(move, success tier) for a lock-up button against this opponent."""
    ph = damage_phase(defender)
    return GRAPPLE_TABLE.get(btn, GRAPPLE_TABLE["A"])[ph], PHASE_TIER[ph]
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
    """Every throw in the prototype comes from GRAPPLE_TABLE (a reversal is the A move for the
    reverser against this opponent)."""
    if move in ALLOWED:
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
            return ("pass", btn) if btn in GRAPPLE_TABLE else (None, btn)
        if it is not None and it.kind == "grapple":
            return None, btn                          # mid-move: nothing to press
        return "pass", btn                            # pins: kick-out presses
    if btn == "Y" and actor.control != "CPU":
        return "sprint", btn                          # Y: sprint (no rope runs, no running attacks)
    if btn not in ("A", "B", "X"):
        return None, btn                              # FIN, the CPU's Y (whips / drops / rope runs): gone
    if _downed_near(sim, actor) is not None:
        return {"A": "punch", "B": "kick", "X": "pin"}[btn], btn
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
        it.sim_cpu_plan = {k: (p[0], _cpu_button(it.rng), 0.0, 0.0) for k, p in it.sim_cpu_plan.items()}
        it.sim_cpu_move = {}

    def press(it, who, btn, sx, sy):
        if btn in GRAPPLE_TABLE:
            orig_press(it, who, btn, sx, sy)

    def pick_move(it, winner, loser, btn, sx, manager):
        return grapple_move(btn, loser)
    sim_grapple.begin_tie, sim_grapple.press, sim_grapple.pick_move = begin_tie, press, pick_move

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
        if kind == "sprint":
            actor.proto_sprint_until = float(getattr(self, "match_elapsed", 0.0)) + SPRINT_TIME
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
        try:
            return orig_update(self, *a, **k)
        finally:
            _upd["w"] = None
    AM.strike_window_from_manifest = strike_window_from_manifest
    main.strike_total_duration = strike_total_duration
    W.update = update

    # --- CPU defence and offence around the guard -----------------------------------------------
    orig_decide = main.decide_ai

    def decide_ai(w, *args, **kwargs):
        dec = orig_decide(w, *args, **kwargs)
        return cpu_guard_tactics(w, dec, kwargs.get("rng"))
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
        from render3d import choreo as _ch
        throwing = [it for it in self.match.interactions
                    if not it.done and it.kind == "grapple" and it.phase == "throw"
                    and (_ch.keys_for(it.move_name) or [None])[-1] is not None
                    and _ch.keys_for(it.move_name)[-1].aground]
        out = orig_step(self, *args, **kwargs)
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
    for name in ("trigger_rope_or_corner", "trigger_dive", "trigger_stomp", "trigger_elbow_drop",
                 "trigger_knee_drop", "trigger_leg_drop", "trigger_fist_drop"):
        setattr(W, name, _no)
    from match_manager import MatchManager
    for name in ("try_finisher", "try_midmatch_submission", "try_hair_pullup", "try_corner_interaction",
                 "try_running_catch_grapple", "try_counter_running", "try_tag_double_team"):
        if hasattr(MatchManager, name):
            setattr(MatchManager, name, _no)
