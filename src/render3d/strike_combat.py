"""Synchronized 3D Striking State Machine, Input Buffering & Swept Limb Hit-Detection Engine.

Implements:
  - Explicit combat animation state machine (Section 13):
      idle, fighting_stance, locomotion, strike_anticipation, strike_execution,
      active_contact, follow_through, recovery, blocking, hit_reaction, stagger,
      knockdown, return_to_neutral
  - Input buffering during late follow-through / recovery (no mid-swing pose snaps!)
  - Bone-synchronized hand/forearm and foot/shin swept collision vs. opponent height-banded hurtboxes
  - Facing-direction cone validation, honest effective range validation, duplicate-hit prevention
  - Distinct hit / block / miss outcomes with synchronized hit-stop, stamina, damage & reactions
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Dict, List, Optional, Set, Tuple

import numpy as np

from render3d import strike_library as SL
from render3d.strike_library import STRIKE_LIBRARY, StrikeDef, get_strike

COMBAT_STATES: Tuple[str, ...] = (
    "idle",
    "fighting_stance",
    "locomotion",
    "strike_anticipation",
    "strike_execution",
    "active_contact",
    "follow_through",
    "recovery",
    "blocking",
    "hit_reaction",
    "stagger",
    "knockdown",
    "return_to_neutral",
)

# Valid transition graph (prevents invalid state corruption or illegal snaps)
VALID_TRANSITIONS: Dict[str, Set[str]] = {
    "idle": {"idle", "fighting_stance", "locomotion", "strike_anticipation", "blocking", "hit_reaction", "stagger", "knockdown"},
    "fighting_stance": {"idle", "fighting_stance", "locomotion", "strike_anticipation", "blocking", "hit_reaction", "stagger", "knockdown"},
    "locomotion": {"idle", "fighting_stance", "locomotion", "strike_anticipation", "blocking", "hit_reaction", "stagger", "knockdown"},
    "strike_anticipation": {"strike_execution", "hit_reaction", "stagger", "knockdown"},
    "strike_execution": {"active_contact", "follow_through", "hit_reaction", "stagger", "knockdown"},
    "active_contact": {"follow_through", "recovery", "hit_reaction", "stagger", "knockdown"},
    "follow_through": {"recovery", "strike_anticipation", "hit_reaction", "stagger", "knockdown"},
    "recovery": {"return_to_neutral", "fighting_stance", "locomotion", "strike_anticipation", "blocking", "hit_reaction", "stagger", "knockdown"},
    "return_to_neutral": {"idle", "fighting_stance", "locomotion", "strike_anticipation", "blocking", "hit_reaction", "stagger", "knockdown"},
    "blocking": {"blocking", "fighting_stance", "idle", "locomotion", "strike_anticipation", "hit_reaction", "stagger", "knockdown"},
    "hit_reaction": {"hit_reaction", "stagger", "knockdown", "return_to_neutral", "fighting_stance"},
    "stagger": {"stagger", "hit_reaction", "knockdown", "return_to_neutral", "fighting_stance"},
    "knockdown": {"knockdown", "return_to_neutral", "fighting_stance", "idle"},
}

INPUT_BUFFER_WINDOW_S = 0.16
PARRY_WINDOW_S = 0.16
LOW_STAMINA_THRESHOLD = 25.0
LOW_STAMINA_RECOVERY_BONUS = 0.15   # +15% recovery duration at 0 stamina (smoothly interpolated below 25%)
LOW_STAMINA_DAMAGE_PENALTY = 0.12   # -12% damage at 0 stamina (never hard-locks attacks)


def stamina_penalties(stamina: float) -> Tuple[float, float]:
    """Return `(recovery_mult, damage_mult)` for the current stamina level (0..100).

    Above `LOW_STAMINA_THRESHOLD` (25%), no penalty applies. Below 25%, smoothly
    scales recovery up by at most +15% and damage down by at most -12% without
    ever locking out attacks at 0 stamina.
    """
    st = max(0.0, min(100.0, float(stamina)))
    if st >= LOW_STAMINA_THRESHOLD:
        return (1.0, 1.0)
    k = (LOW_STAMINA_THRESHOLD - st) / LOW_STAMINA_THRESHOLD
    return (1.0 + LOW_STAMINA_RECOVERY_BONUS * k, 1.0 - LOW_STAMINA_DAMAGE_PENALTY * k)


@dataclass
class AttackRecord:
    """Authoritative per-attack tracking record shared by live MatchSimulation & lab."""
    attack_id: int
    move_id: str
    start_tick: int
    elapsed_s: float = 0.0
    u_prev: float = 0.0
    u_now: float = 0.0
    prev_limb_world: Optional[Tuple[float, float, float]] = None
    curr_limb_world: Optional[Tuple[float, float, float]] = None
    outcome: str = "pending"      # "pending" | "hit" | "block" | "parry" | "whiff"
    hit_target_ids: Set[int] = field(default_factory=set)
    recovery_mult: float = 1.0
    damage_mult: float = 1.0


@dataclass
class GuardResolution:
    """Unified guard/parry/break resolution shared by live MatchSimulation & lab."""
    blocked: bool = False
    parried: bool = False
    guard_broken: bool = False
    guard_stamina_drain: float = 0.0
    damage_mult: float = 1.0
    reaction_kind: str = ""
    rear_bypass: bool = False
    height_bypass: bool = False


def resolve_guard_outcome(
    strike: StrikeDef,
    atk_xy: Tuple[float, float],
    def_xy: Tuple[float, float],
    def_facing_rad: float,
    def_blocking: bool,
    def_stamina: float = 100.0,
    def_block_hold_s: float = 1.0,
) -> GuardResolution:
    """Single authoritative guard / parry / guard-break rule set for live matches and lab."""
    if not def_blocking or strike.target_height == "ground":
        return GuardResolution(blocked=False)

    dx = atk_xy[0] - def_xy[0]
    dy = atk_xy[1] - def_xy[1]
    if math.hypot(dx, dy) > 1e-4:
        to_atk = math.atan2(dy, dx)
        def_ang = abs(math.degrees(_wrap_angle(to_atk - def_facing_rad)))
        if def_ang > 75.0:
            return GuardResolution(blocked=False, rear_bypass=True)

    # Standing high guard blocks head/chest reliably; low kicks & body shots break underneath!
    if strike.target_height not in ("head", "chest"):
        return GuardResolution(blocked=False, height_bypass=True)

    # Timed Perfect Parry on fresh front guard (< PARRY_WINDOW_S)
    if 0.0 <= float(def_block_hold_s) <= PARRY_WINDOW_S:
        return GuardResolution(
            blocked=True,
            parried=True,
            guard_broken=False,
            guard_stamina_drain=0.0,
            damage_mult=0.0,
            reaction_kind="block_recoil",
        )

    guard_drain = round(strike.stamina_cost * (1.85 if strike.heavy else 0.95), 2)
    guard_broken = bool(strike.heavy and float(def_stamina) <= guard_drain)
    return GuardResolution(
        blocked=True,
        parried=False,
        guard_broken=guard_broken,
        guard_stamina_drain=guard_drain,
        damage_mult=0.40 if guard_broken else 0.20,
        reaction_kind="head_heavy" if guard_broken else strike.block_reaction,
    )


def format_combat_debug_lines(actor) -> List[str]:
    """Return compact combat debug lines for HUD/lab overlays (state, attack ID, windows, stamina)."""
    rec: Optional[AttackRecord] = getattr(actor, "combat_attack_record", None)
    st = str(getattr(actor, "state", "idle"))
    stam = float(getattr(actor, "stamina", 100.0))
    if rec is None:
        return [f"STATE: {st}  STAM: {stam:.0f}"]
    sdef = STRIKE_LIBRARY.get(rec.move_id)
    act_str = f"{sdef.active_u_window[0]:.2f}-{sdef.active_u_window[1]:.2f}" if sdef else "-"
    can_str = f"{sdef.cancel_window_u:.2f}" if sdef else "-"
    return [
        f"STATE: {st}  ATK#{rec.attack_id}:{rec.move_id}  u={rec.u_now:.2f}  OUT={rec.outcome}",
        f"ACT:[{act_str}]  CAN>={can_str}  STAM:{stam:.0f} (rec x{rec.recovery_mult:.2f})",
    ]


@dataclass
class BufferedInput:
    move_id: str
    expires_at: float


@dataclass
class Hurtbox3D:
    """World-space vertical cylinder/box hurtbox for an opponent (inches, z up from mat)."""
    center_xy: Tuple[float, float]
    radius_in: float
    z_lo: float
    z_hi: float
    grounded: bool = False
    blocking: bool = False
    facing_rad: float = 0.0
    invulnerable: bool = False


@dataclass
class StrikeOutcome:
    """Result of evaluating a single attacker strike against a defender on a tick."""
    outcome: str               # "none" | "hit" | "block" | "miss"
    move_id: str
    damage_applied: float = 0.0
    reaction_kind: str = ""
    reaction_dir: float = 0.0
    hit_stop_s: float = 0.0
    camera_shake_in: float = 0.0
    sfx_event: str = ""
    contact_point: Optional[Tuple[float, float, float]] = None
    knockdown: bool = False
    distance_in: float = 0.0
    counter_hit: bool = False
    guard_broken: bool = False
    guard_stamina_drain: float = 0.0


def _wrap_angle(a: float) -> float:
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def _segment_to_cylinder_dist(p0: np.ndarray, p1: np.ndarray, cx: float, cy: float, z0: float, z1: float) -> Tuple[float, np.ndarray]:
    """Minimum distance from swept 3D segment p0->p1 to vertical cylinder (cx, cy, [z0..z1])."""
    best_d = 1e9
    best_pt = p1
    # Sample 5 points along segment (exact enough for 1/60s limb sweep, fast & branchless)
    for k in (0.0, 0.25, 0.5, 0.75, 1.0):
        pt = p0 + (p1 - p0) * k
        dx = float(pt[0]) - cx
        dy = float(pt[1]) - cy
        dxy = math.hypot(dx, dy)
        dz = 0.0
        if pt[2] < z0:
            dz = z0 - float(pt[2])
        elif pt[2] > z1:
            dz = float(pt[2]) - z1
        d = math.hypot(dxy, dz)
        if d < best_d:
            best_d = d
            best_pt = pt
    return best_d, best_pt


def build_opponent_hurtbox(
    x_in: float,
    y_in: float,
    z_in: float,
    facing_rad: float,
    height_in: float = 74.0,
    grounded: bool = False,
    blocking: bool = False,
    invulnerable: bool = False,
) -> Hurtbox3D:
    if grounded:
        return Hurtbox3D(
            center_xy=(x_in, y_in),
            radius_in=15.0,
            z_lo=z_in,
            z_hi=z_in + 16.0,
            grounded=True,
            blocking=False,
            facing_rad=facing_rad,
            invulnerable=invulnerable,
        )
    return Hurtbox3D(
        center_xy=(x_in, y_in),
        radius_in=11.5 * (height_in / 74.0),
        z_lo=z_in,
        z_hi=z_in + height_in * 0.96,
        grounded=False,
        blocking=blocking,
        facing_rad=facing_rad,
        invulnerable=invulnerable,
    )


def evaluate_strike_contact(
    strike: StrikeDef,
    u_prev: float,
    u_now: float,
    atk_pos: Tuple[float, float, float],
    atk_facing_rad: float,
    def_hurtbox: Hurtbox3D,
    already_hit: bool = False,
    limb_p0_world: Optional[np.ndarray] = None,
    limb_p1_world: Optional[np.ndarray] = None,
    combo_hit_count: int = 0,
    target_is_attacking: bool = False,
    target_stamina: float = 100.0,
    atk_stamina: float = 100.0,
    def_block_hold_s: float = 1.0,
) -> StrikeOutcome:
    """Synchronized collision validation for a strike tick.

    Checks:
      1. Duplicate hit prevention (`already_hit`)
      2. Active hit window strictly matches `strike.active_u_window`
      3. Grounded vs. standing height-band compatibility
      4. Facing-direction cone check (`max_facing_angle_deg`)
      5. Honest effective range check (`min_range_in .. effective_range_in`)
      6. Swept limb hitbox overlap against opponent hurtbox (when 3D limb points supplied)
      7. Distinct hit vs. block outcome (body shots / low kicks partially bypass high guard)
    """
    if already_hit or def_hurtbox.invulnerable:
        return StrikeOutcome("none", strike.move_id)

    act_lo, act_hi = strike.active_u_window
    if u_now < act_lo or u_prev > act_hi:
        return StrikeOutcome("none", strike.move_id)

    # Height / posture compatibility
    is_ground_move = strike.target_height == "ground"
    if is_ground_move and not def_hurtbox.grounded:
        return StrikeOutcome("none", strike.move_id)
    if not is_ground_move and def_hurtbox.grounded:
        return StrikeOutcome("none", strike.move_id)

    # Height band overlap (inches above mat)
    tz_lo, tz_hi = strike.target_height_in
    if (atk_pos[2] + tz_hi) < def_hurtbox.z_lo or (atk_pos[2] + tz_lo) > def_hurtbox.z_hi:
        return StrikeOutcome("none", strike.move_id)

    # Distance & facing validation
    dx = def_hurtbox.center_xy[0] - atk_pos[0]
    dy = def_hurtbox.center_xy[1] - atk_pos[1]
    dist = math.hypot(dx, dy)
    if dist > strike.effective_range_in or dist < max(0.0, strike.min_range_in - 6.0):
        return StrikeOutcome("none", strike.move_id, distance_in=dist)

    if dist > 1e-4:
        to_def = math.atan2(dy, dx)
        ang_err = abs(math.degrees(_wrap_angle(to_def - atk_facing_rad)))
        if ang_err > strike.max_facing_angle_deg:
            return StrikeOutcome("none", strike.move_id, distance_in=dist)

    contact_pt: Optional[Tuple[float, float, float]] = None
    if limb_p0_world is not None and limb_p1_world is not None:
        d_lim, best_pt = _segment_to_cylinder_dist(
            np.asarray(limb_p0_world, float),
            np.asarray(limb_p1_world, float),
            def_hurtbox.center_xy[0],
            def_hurtbox.center_xy[1],
            def_hurtbox.z_lo,
            def_hurtbox.z_hi,
        )
        if d_lim > (def_hurtbox.radius_in + strike.hitbox_radius_in):
            return StrikeOutcome("none", strike.move_id, distance_in=dist)
        contact_pt = (float(best_pt[0]), float(best_pt[1]), float(best_pt[2]))
    else:
        mid_z = 0.5 * (max(atk_pos[2] + tz_lo, def_hurtbox.z_lo) + min(atk_pos[2] + tz_hi, def_hurtbox.z_hi))
        contact_pt = (def_hurtbox.center_xy[0], def_hurtbox.center_xy[1], mid_z)

    # Check unified guard / parry / guard-break resolution
    gres = resolve_guard_outcome(
        strike,
        (atk_pos[0], atk_pos[1]),
        def_hurtbox.center_xy,
        def_hurtbox.facing_rad,
        def_hurtbox.blocking,
        def_stamina=target_stamina,
        def_block_hold_s=def_block_hold_s,
    )
    _rec_mult, dmg_stam_mult = stamina_penalties(atk_stamina)

    if gres.blocked:
        if gres.parried:
            return StrikeOutcome(
                outcome="parry",
                move_id=strike.move_id,
                damage_applied=0.0,
                reaction_kind="block_recoil",
                reaction_dir=-strike.reaction_dir,
                hit_stop_s=max(4 / 60.0, strike.hit_stop_s * 1.1),
                camera_shake_in=strike.camera_shake_in * 0.55,
                sfx_event="guard_block",
                contact_point=contact_pt,
                knockdown=False,
                distance_in=dist,
                guard_broken=False,
                guard_stamina_drain=0.0,
            )
        return StrikeOutcome(
            outcome="block",
            move_id=strike.move_id,
            damage_applied=round(strike.damage * dmg_stam_mult * gres.damage_mult, 2),
            reaction_kind=gres.reaction_kind,
            reaction_dir=strike.reaction_dir,
            hit_stop_s=max(3 / 60.0, strike.hit_stop_s * (1.05 if gres.guard_broken else 0.7)),
            camera_shake_in=strike.camera_shake_in * (0.85 if gres.guard_broken else 0.4),
            sfx_event="guard_block",
            contact_point=contact_pt,
            knockdown=False,
            distance_in=dist,
            guard_broken=gres.guard_broken,
            guard_stamina_drain=gres.guard_stamina_drain,
        )

    counter_hit = bool(target_is_attacking)
    kd = bool(strike.knockdown_on_counter and (counter_hit or combo_hit_count >= 2))
    dmg = round(strike.damage * dmg_stam_mult * (1.25 if counter_hit else 1.0), 2)
    return StrikeOutcome(
        outcome="hit",
        move_id=strike.move_id,
        damage_applied=dmg,
        reaction_kind=strike.hit_reaction,
        reaction_dir=strike.reaction_dir,
        hit_stop_s=strike.hit_stop_s * (1.25 if counter_hit else 1.0),
        camera_shake_in=strike.camera_shake_in * (1.25 if counter_hit else 1.0),
        sfx_event=strike.sfx_event,
        contact_point=contact_pt,
        knockdown=kd,
        distance_in=dist,
        counter_hit=counter_hit,
    )


class StrikeStateMachine:
    """Frame-rate independent combat state machine with input buffering & duplicate-hit guard."""

    def __init__(self, stamina: float = 100.0):
        self.state: str = "fighting_stance"
        self.state_time: float = 0.0
        self.clock: float = 0.0
        self.stamina: float = float(stamina)
        self.active_strike: Optional[StrikeDef] = None
        self.strike_elapsed: float = 0.0
        self.strike_uid: int = 0
        self.hit_targets: Set[int] = set()
        self.strike_landed: bool = False
        self.hit_stop_remaining: float = 0.0
        self.reaction_kind: str = ""
        self.reaction_dir: float = -1.0
        self.reaction_duration: float = 0.40
        self.buffer: Optional[BufferedInput] = None
        self.transition_log: List[Tuple[str, str]] = []

    def _transition(self, target: str) -> None:
        if target == self.state:
            return
        assert target in VALID_TRANSITIONS.get(self.state, set()), (
            f"Illegal combat state transition: {self.state} -> {target}"
        )
        self.transition_log.append((self.state, target))
        if len(self.transition_log) > 256:
            self.transition_log = self.transition_log[-128:]
        self.state = target
        self.state_time = 0.0

    @property
    def is_striking(self) -> bool:
        return self.state in ("strike_anticipation", "strike_execution", "active_contact", "follow_through", "recovery")

    @property
    def strike_u(self) -> float:
        """Normalized strike progress against base duration_s (1.0 at end of normal recovery;
        > 1.0 only during punishable whiff overrun so startup & contact timing NEVER shift)."""
        if self.active_strike is None:
            return 0.0
        return self.strike_elapsed / max(1e-4, self.active_strike.duration_s)

    def _can_cancel_now(self) -> bool:
        """Early cancels are ONLY permitted after confirmed hit/block (never erasing whiff recovery!)."""
        if self.active_strike is None:
            return False
        if not self.strike_landed:
            return False
        return (
            self.state in ("follow_through", "recovery")
            and self.strike_u >= self.active_strike.cancel_window_u
        )

    def request_strike(self, move_id: str) -> bool:
        """Start a strike immediately if allowed, or buffer it cleanly during swing/recovery."""
        sdef = get_strike(move_id)
        can_start = self.state in ("idle", "fighting_stance", "locomotion", "return_to_neutral", "blocking")
        if can_start or self._can_cancel_now():
            self._begin_strike(sdef)
            return True
        if self.is_striking:
            # Buffer without snapping or aborting current strike!
            self.buffer = BufferedInput(move_id=move_id, expires_at=self.clock + INPUT_BUFFER_WINDOW_S * max(1.0, SL.TIME_SCALE))
        return False

    def _begin_strike(self, sdef: StrikeDef) -> None:
        rec_mult, dmg_mult = stamina_penalties(self.stamina)
        self.active_strike = sdef
        self.strike_elapsed = 0.0
        self.strike_uid += 1
        self.hit_targets.clear()
        self.strike_landed = False
        self.buffer = None
        self.active_recovery_mult = rec_mult
        self.active_damage_mult = dmg_mult
        self.stamina = max(0.0, self.stamina - sdef.stamina_cost)
        self._transition("strike_anticipation")

    def set_blocking(self, active: bool) -> None:
        if active and self.state in ("idle", "fighting_stance", "locomotion", "return_to_neutral"):
            self._transition("blocking")
        elif not active and self.state == "blocking":
            self._transition("fighting_stance")

    def set_locomotion(self, moving: bool) -> None:
        if moving and self.state in ("idle", "fighting_stance", "return_to_neutral"):
            self._transition("locomotion")
        elif not moving and self.state == "locomotion":
            self._transition("fighting_stance")

    def apply_hit_reaction(self, reaction_kind: str, reaction_dir: float, duration_s: float = 0.40,
                           knockdown: bool = False, hit_stop_s: float = 0.0) -> None:
        self.active_strike = None
        self.buffer = None
        self.reaction_kind = reaction_kind
        self.reaction_dir = reaction_dir
        self.reaction_duration = max(0.18, float(duration_s))
        self.hit_stop_remaining = max(self.hit_stop_remaining, float(hit_stop_s))
        if knockdown:
            self._transition("knockdown")
        else:
            self._transition("hit_reaction")

    def apply_guard_break(self, stamina_drain: float = 12.0, hit_stop_s: float = 0.08) -> None:
        """Break a low-stamina guard into vulnerable stagger."""
        self.active_strike = None
        self.buffer = None
        self.stamina = max(0.0, self.stamina - float(stamina_drain))
        self.reaction_kind = "head_heavy"
        self.reaction_duration = 0.48
        self.hit_stop_remaining = max(self.hit_stop_remaining, float(hit_stop_s))
        self._transition("stagger")

    def record_strike_hit(self, target_id: int, hit_stop_s: float) -> bool:
        """Register contact with `target_id`. Returns False if already hit by this strike."""
        if target_id in self.hit_targets:
            return False
        self.hit_targets.add(target_id)
        self.strike_landed = True
        self.hit_stop_remaining = max(self.hit_stop_remaining, float(hit_stop_s))
        return True

    def step(self, dt: float) -> None:
        """Advance state machine by arbitrary positive dt (100% frame-rate independent).

        Hit-stop policy: freezes strike progression AND pauses input buffer expiry so
        players buffering follow-up moves during hit-stop do not lose their input.
        """
        dt = max(0.0, float(dt))
        if self.hit_stop_remaining > 0.0:
            self.hit_stop_remaining = max(0.0, self.hit_stop_remaining - dt)
            return

        self.clock += dt
        self.state_time += dt
        if not self.is_striking:
            self.stamina = min(100.0, self.stamina + 8.0 * dt)

        if self.is_striking and self.active_strike is not None:
            s = self.active_strike
            self.strike_elapsed += dt
            rec_mult = float(getattr(self, "active_recovery_mult", 1.0))
            base_dur = s.duration_s if self.strike_landed else s.whiff_duration_s
            # Apply low-stamina soft recovery stretch only to the recovery phase (never slows startup!)
            rec_base_s = s.recovery_frames / 60.0
            dur = base_dur + rec_base_s * max(0.0, rec_mult - 1.0)
            tf = float(s.total_frames)
            u_raw = self.strike_elapsed / max(1e-4, s.duration_s)
            ant_u = s.anticipation_frames / tf
            act_lo, act_hi = s.active_u_window
            fol_u = max((s.anticipation_frames + s.execution_frames + s.followthrough_frames) / tf,
                        act_hi + 1.5 / tf)

            if self.state == "strike_anticipation" and u_raw >= ant_u:
                self._transition("strike_execution")
            if self.state == "strike_execution" and u_raw >= act_lo:
                self._transition("active_contact")
            if self.state == "active_contact" and u_raw > act_hi:
                self._transition("follow_through")
            elif self.state == "follow_through" and u_raw >= fol_u:
                self._transition("recovery")

            # Early cancel ONLY on confirmed hit/block (whiffs must pay full whiff recovery!)
            if (self.buffer is not None and self.clock <= self.buffer.expires_at
                    and self._can_cancel_now()):
                nxt = self.buffer.move_id
                self.buffer = None
                self._begin_strike(get_strike(nxt))
                return

            if self.strike_elapsed >= dur:
                self.active_strike = None
                self.strike_elapsed = 0.0
                # Fire buffered input right as full recovery finishes (if still valid)
                if self.buffer is not None and self.clock <= self.buffer.expires_at:
                    nxt = self.buffer.move_id
                    self.buffer = None
                    self._begin_strike(get_strike(nxt))
                    return
                self.buffer = None
                self._transition("return_to_neutral")
                return

        elif self.state == "return_to_neutral":
            if self.state_time >= 0.05:
                self._transition("fighting_stance")

        elif self.state == "hit_reaction":
            if self.state_time >= self.reaction_duration:
                self._transition("return_to_neutral")

        elif self.state == "stagger":
            if self.state_time >= 0.45:
                self._transition("return_to_neutral")

        elif self.state == "knockdown":
            if self.state_time >= 1.25:
                self._transition("return_to_neutral")
