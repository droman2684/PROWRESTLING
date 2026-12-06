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

    # Check if defender is facing attacker and blocking effectively
    blocked = False
    if def_hurtbox.blocking and not is_ground_move:
        to_atk = math.atan2(atk_pos[1] - def_hurtbox.center_xy[1], atk_pos[0] - def_hurtbox.center_xy[0])
        def_ang = abs(math.degrees(_wrap_angle(to_atk - def_hurtbox.facing_rad)))
        if def_ang <= 75.0:
            # High guard blocks head/chest reliably; low kicks & body punches deal chip/breakthrough
            if strike.target_height in ("head", "chest"):
                blocked = True

    if blocked:
        guard_drain = round(strike.stamina_cost * (1.85 if strike.heavy else 0.95), 2)
        guard_broken = bool(strike.heavy and target_stamina <= guard_drain)
        return StrikeOutcome(
            outcome="block",
            move_id=strike.move_id,
            damage_applied=round(strike.damage * (0.40 if guard_broken else 0.20), 2),
            reaction_kind="head_heavy" if guard_broken else strike.block_reaction,
            reaction_dir=strike.reaction_dir,
            hit_stop_s=max(3 / 60.0, strike.hit_stop_s * (1.05 if guard_broken else 0.7)),
            camera_shake_in=strike.camera_shake_in * (0.85 if guard_broken else 0.4),
            sfx_event="guard_block",
            contact_point=contact_pt,
            knockdown=False,
            distance_in=dist,
            guard_broken=guard_broken,
            guard_stamina_drain=guard_drain,
        )

    counter_hit = bool(target_is_attacking)
    kd = bool(strike.knockdown_on_counter and (counter_hit or combo_hit_count >= 2))
    dmg = round(strike.damage * (1.25 if counter_hit else 1.0), 2)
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

    def request_strike(self, move_id: str) -> bool:
        """Start a strike immediately if allowed, or buffer it cleanly during late swing/recovery."""
        sdef = get_strike(move_id)
        can_start = self.state in ("idle", "fighting_stance", "locomotion", "return_to_neutral", "blocking")
        can_cancel = (
            self.active_strike is not None
            and self.state in ("follow_through", "recovery")
            and self.strike_u >= self.active_strike.cancel_window_u
        )
        if can_start or can_cancel:
            self._begin_strike(sdef)
            return True
        if self.is_striking:
            # Buffer without snapping or aborting current strike!
            self.buffer = BufferedInput(move_id=move_id, expires_at=self.clock + INPUT_BUFFER_WINDOW_S)
        return False

    def _begin_strike(self, sdef: StrikeDef) -> None:
        self.active_strike = sdef
        self.strike_elapsed = 0.0
        self.strike_uid += 1
        self.hit_targets.clear()
        self.strike_landed = False
        self.buffer = None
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
        """Advance state machine by arbitrary positive dt (100% frame-rate independent)."""
        dt = max(0.0, float(dt))
        self.clock += dt
        if self.hit_stop_remaining > 0.0:
            self.hit_stop_remaining = max(0.0, self.hit_stop_remaining - dt)
            return

        self.state_time += dt
        if not self.is_striking:
            self.stamina = min(100.0, self.stamina + 8.0 * dt)

        if self.is_striking and self.active_strike is not None:
            s = self.active_strike
            self.strike_elapsed += dt
            dur = s.duration_s if self.strike_landed else s.whiff_duration_s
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

            # Consume buffered strike cleanly once cancel window opens
            if (self.buffer is not None and self.clock <= self.buffer.expires_at
                    and self.state in ("follow_through", "recovery")
                    and self.strike_u >= s.cancel_window_u):
                nxt = self.buffer.move_id
                self.buffer = None
                self._begin_strike(get_strike(nxt))
                return

            if self.strike_elapsed >= dur:
                self.active_strike = None
                self.strike_elapsed = 0.0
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
