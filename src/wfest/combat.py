"""Fixed-tick (15625/272 Hz) deterministic combat simulation for WWF WrestleFest."""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from .reference import (
    RING_BOTTOM_Y,
    RING_CENTER_X,
    RING_CENTER_Y,
    RING_LEFT,
    RING_RIGHT,
    RING_TOP_Y,
    WrestlerSpec,
)

TICKS_PER_SEC = 57  # integer approximation of Fraction(15625, 272) for durations


@dataclass
class InputState:
    dx: int = 0
    dy: int = 0
    btn1: bool = False
    btn2: bool = False
    start: bool = False
    coin: bool = False
    btn1_pressed: bool = False
    btn2_pressed: bool = False
    start_pressed: bool = False


@dataclass(frozen=True)
class SemanticEvent:
    tick: int
    kind: str
    actor_id: int = -1
    target_id: int | None = None
    intensity: float = 1.0


@dataclass
class WrestlerState:
    uid: int
    spec: WrestlerSpec
    team: int = 0
    is_human: bool = False
    slot_idx: int = -1
    x: float = float(RING_CENTER_X)
    y: float = float(RING_CENTER_Y)
    z: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    vz: float = 0.0
    facing: int = 1
    hp: int = 100
    max_hp: int = 100
    action: str = "idle"
    action_ticks: int = 0
    action_dur: int = 0
    stun_ticks: int = 0
    invuln_ticks: int = 0
    grapple_partner: int | None = None
    grapple_score: int = 0
    mash_count: int = 0
    getup_needed: int = 0
    eliminated: bool = False
    legal: bool = True
    walk_phase: int = 0

    @property
    def active_in_ring(self) -> bool:
        return (not self.eliminated) and self.legal

    def pose_name(self) -> str:
        if self.action == "walk":
            return "walk_a" if (self.walk_phase // 8) % 2 == 0 else "walk_b"
        if self.action in (
            "idle",
            "punch",
            "kick",
            "grapple",
            "lift",
            "slam_hit",
            "downed",
            "getup",
            "pin",
            "climb",
            "celebrate",
        ):
            return self.action
        if self.action == "grapple_lock":
            return "grapple"
        if self.action == "being_pinned":
            return "downed"
        return "idle"


@dataclass
class RefereeState:
    x: float = 250.0
    y: float = 84.0
    facing: int = -1
    action: str = "idle"
    count: int = 0
    count_ticks: int = 0
    target_uid: int | None = None
    walk_phase: int = 0

    def pose_name(self) -> str:
        if self.action == "walk":
            return "walk_a" if (self.walk_phase // 10) % 2 == 0 else "walk_b"
        if self.action == "pin":
            return "pin"
        return "idle"


@dataclass
class MatchState:
    mode: str = "rumble"  # "rumble" | "tag"
    tick: int = 0
    time_remaining_ticks: int = 30 * 60 * TICKS_PER_SEC
    credits: int = 1
    rng_seed: int = 1991
    rng: random.Random = field(default_factory=lambda: random.Random(1991))
    wrestlers: list[WrestlerState] = field(default_factory=list)
    referee: RefereeState = field(default_factory=RefereeState)
    events: list[SemanticEvent] = field(default_factory=list)
    active_pin: tuple[int, int] | None = None
    pin_count: int = 0
    pin_timer: int = 0
    winner_text: str | None = None
    match_over: bool = False
    over_ticks: int = 0
    # Rumble queue & timer
    rumble_queue: list[WrestlerSpec] = field(default_factory=list)
    rumble_entry_timer: int = 0
    rumble_next_uid: int = 10
    banner_text: str = ""
    banner_ticks: int = 0

    def emit(self, kind: str, actor_id: int = -1, target_id: int | None = None, intensity: float = 1.0) -> None:
        self.events.append(SemanticEvent(self.tick, kind, actor_id, target_id, intensity))

    def by_uid(self, uid: int | None) -> WrestlerState | None:
        if uid is None:
            return None
        for w in self.wrestlers:
            if w.uid == uid:
                return w
        return None


def _clamp_to_ring(w: WrestlerState) -> None:
    if w.x < RING_LEFT + 10:
        w.x = float(RING_LEFT + 10)
    elif w.x > RING_RIGHT - 10:
        w.x = float(RING_RIGHT - 10)
    if w.y < RING_TOP_Y:
        w.y = float(RING_TOP_Y)
    elif w.y > RING_BOTTOM_Y:
        w.y = float(RING_BOTTOM_Y)


def _find_nearest_opponent(match: MatchState, w: WrestlerState, max_dist: float) -> WrestlerState | None:
    best: WrestlerState | None = None
    best_d2 = max_dist * max_dist
    for other in match.wrestlers:
        if other.uid == w.uid or not other.active_in_ring:
            continue
        if match.mode == "tag" and other.team == w.team:
            continue
        dx = other.x - w.x
        dy = (other.y - w.y) * 1.4
        d2 = dx * dx + dy * dy
        if d2 <= best_d2:
            best_d2 = d2
            best = other
    return best


def _apply_damage(match: MatchState, target: WrestlerState, dmg: int, knock_vx: float, knockdown: bool) -> None:
    if target.invuln_ticks > 0 or target.eliminated:
        return
    target.hp = max(0, target.hp - dmg)
    target.vx = knock_vx
    if knockdown or target.hp == 0:
        target.action = "downed"
        target.action_ticks = 0
        target.action_dur = 48 if target.hp > 25 else 95
        target.getup_needed = 0 if target.hp > 25 else 8
        target.mash_count = 0
        target.grapple_partner = None
        if target.is_human and target.getup_needed > 0:
            match.emit("getup_prompt", target.uid)
    else:
        target.stun_ticks = max(target.stun_ticks, 14)


def step_match(match: MatchState, inputs: dict[int, InputState]) -> None:
    """Advance the match simulation by exactly 1 reference tick."""
    match.events.clear()
    match.tick += 1
    if match.banner_ticks > 0:
        match.banner_ticks -= 1

    if match.match_over:
        match.over_ticks += 1
        for w in match.wrestlers:
            if w.active_in_ring and w.action == "celebrate":
                w.action_ticks += 1
        return

    if match.time_remaining_ticks > 0:
        match.time_remaining_ticks -= 1

    # 1. Update each active wrestler
    for w in match.wrestlers:
        if w.eliminated:
            continue
        if not w.legal:
            # Tag partner waiting on apron
            continue

        inp = inputs.get(w.uid, InputState())
        if w.invuln_ticks > 0:
            w.invuln_ticks -= 1
        if w.stun_ticks > 0:
            w.stun_ticks -= 1

        # Airborne physics (slam / toss / elbow)
        if w.z > 0.0 or w.vz != 0.0:
            w.z += w.vz
            w.vz -= 0.45
            if w.z <= 0.0:
                w.z = 0.0
                w.vz = 0.0
                if w.action == "slam_hit":
                    match.emit("slam", w.uid, intensity=1.0)
                    w.action = "downed"
                    w.action_ticks = 0
                    w.action_dur = 55 if w.hp > 25 else 100
                    w.getup_needed = 0 if w.hp > 25 else 10
                    w.mash_count = 0
                    if w.is_human and w.getup_needed > 0:
                        match.emit("getup_prompt", w.uid)

        # Friction & velocity integration
        w.x += w.vx
        w.y += w.vy
        w.vx *= 0.80
        w.vy *= 0.80
        if abs(w.vx) < 0.08:
            w.vx = 0.0
        if abs(w.vy) < 0.08:
            w.vy = 0.0

        # Check Rumble over-the-top-rope elimination
        if match.mode == "rumble" and w.action in ("slam_hit", "downed") and abs(w.vx) > 1.8:
            if w.x <= RING_LEFT + 6 or w.x >= RING_RIGHT - 6 or w.y <= RING_TOP_Y + 2:
                w.eliminated = True
                w.action = "eliminated"
                match.emit("eliminated", w.uid)
                match.banner_text = f"{w.spec.short_name} ELIMINATED!"
                match.banner_ticks = 110
                continue

        _clamp_to_ring(w)

        # Action state machine
        w.action_ticks += 1

        if w.action == "downed":
            if inp.btn1_pressed or inp.btn2_pressed:
                w.mash_count += 1
            ready_time = w.action_ticks >= w.action_dur
            ready_mash = w.getup_needed == 0 or w.mash_count >= w.getup_needed
            if ready_time and ready_mash:
                w.action = "getup"
                w.action_ticks = 0
                w.action_dur = 18
                w.getup_needed = 0
                w.hp = max(w.hp, 12)
            continue

        if w.action == "being_pinned":
            if inp.btn1_pressed or inp.btn2_pressed:
                w.mash_count += 1
                if w.mash_count >= (4 if w.hp > 20 else 9):
                    # Kick out!
                    pinner = match.by_uid(match.active_pin[0]) if match.active_pin else None
                    if pinner:
                        pinner.action = "idle"
                        pinner.vx = -2.2 * pinner.facing
                    match.active_pin = None
                    match.pin_count = 0
                    match.referee.action = "idle"
                    w.action = "getup"
                    w.action_ticks = 0
                    w.action_dur = 16
                    w.invuln_ticks = 20
                    match.emit("crowd_pop", w.uid)
            continue

        if w.action == "getup":
            if w.action_ticks >= w.action_dur:
                w.action = "idle"
                w.invuln_ticks = 20
            continue

        if w.action == "pin":
            # Break pin if hit or match pin broken
            if match.active_pin is None or match.active_pin[0] != w.uid:
                w.action = "idle"
            continue

        if w.action == "grapple_lock":
            partner = match.by_uid(w.grapple_partner)
            if partner is None or partner.eliminated or partner.action != "grapple_lock":
                w.action = "idle"
                w.grapple_partner = None
                continue
            if inp.btn1_pressed or inp.btn2_pressed:
                w.grapple_score += 2
            if w.action_ticks > 42 or w.grapple_score >= partner.grapple_score + 5:
                # Winner executes slam or Rumble toss!
                if w.grapple_score >= partner.grapple_score:
                    w.action = "lift"
                    w.action_ticks = 0
                    w.action_dur = 22
                    w.grapple_partner = None
                    partner.grapple_partner = None
                    partner.action = "slam_hit"
                    partner.action_ticks = 0
                    partner.action_dur = 30
                    partner.z = 10.0
                    partner.vz = 2.6
                    near_edge = (
                        match.mode == "rumble"
                        and (partner.x < RING_LEFT + 44 or partner.x > RING_RIGHT - 44 or partner.hp < 35)
                    )
                    if near_edge and match.mode == "rumble":
                        dir_x = -1.0 if partner.x < RING_CENTER_X else 1.0
                        partner.vx = dir_x * 4.4
                        partner.hp = max(0, partner.hp - 18)
                    else:
                        partner.vx = w.facing * 2.2
                        partner.hp = max(0, partner.hp - (22 if partner.hp < 40 else 15))
                    match.emit("hit", w.uid, partner.uid, 1.0)
                else:
                    w.action = "idle"
                    w.grapple_partner = None
            continue

        if w.action in ("punch", "kick", "lift"):
            if w.action_ticks == 5 and w.action in ("punch", "kick"):
                opp = _find_nearest_opponent(match, w, 34.0)
                if opp and opp.action not in ("downed", "being_pinned", "slam_hit"):
                    dmg = 8 if w.action == "punch" else 10
                    kd = opp.hp <= 22 or w.action == "kick" and opp.stun_ticks > 0
                    _apply_damage(match, opp, dmg, w.facing * (2.6 if kd else 1.4), kd)
                    match.emit("hit", w.uid, opp.uid, 0.8)
            if w.action_ticks >= w.action_dur:
                w.action = "idle"
            continue

        if w.stun_ticks > 0:
            w.action = "idle"
            continue

        # Free movement & neutral actions
        if inp.dx != 0 or inp.dy != 0:
            spd = 1.75 * w.spec.speed
            w.x += inp.dx * spd
            w.y += inp.dy * (spd * 0.72)
            if inp.dx != 0:
                w.facing = 1 if inp.dx > 0 else -1
            w.action = "walk"
            w.walk_phase += 1
            _clamp_to_ring(w)
        else:
            w.action = "idle"

        # Button 1: Grapple if close to standing opponent, else Punch
        if inp.btn1_pressed:
            opp = _find_nearest_opponent(match, w, 24.0)
            if opp and opp.action in ("idle", "walk") and opp.invuln_ticks == 0:
                w.action = "grapple_lock"
                w.action_ticks = 0
                w.grapple_partner = opp.uid
                w.grapple_score = 1
                opp.action = "grapple_lock"
                opp.action_ticks = 0
                opp.grapple_partner = w.uid
                opp.grapple_score = 0
                w.facing = 1 if opp.x >= w.x else -1
                opp.facing = -w.facing
                opp.x = w.x + w.facing * 18.0
                opp.y = w.y
                match.emit("hit", w.uid, opp.uid, 0.4)
            else:
                w.action = "punch"
                w.action_ticks = 0
                w.action_dur = 14
            continue

        # Button 2: Pin downed opponent (Tag) / Stomp (Rumble) / Kick
        if inp.btn2_pressed:
            opp = _find_nearest_opponent(match, w, 30.0)
            if opp and opp.action == "downed":
                if match.mode == "tag" and match.active_pin is None:
                    w.action = "pin"
                    w.action_ticks = 0
                    w.x = opp.x
                    w.y = opp.y + 1.0
                    opp.action = "being_pinned"
                    opp.mash_count = 0
                    match.active_pin = (w.uid, opp.uid)
                    match.pin_count = 0
                    match.pin_timer = 0
                    match.referee.action = "pin"
                    match.referee.target_uid = opp.uid
                else:
                    # Stomp downed opponent
                    w.action = "kick"
                    w.action_ticks = 0
                    w.action_dur = 15
                    opp.hp = max(0, opp.hp - 7)
                    match.emit("hit", w.uid, opp.uid, 0.7)
            else:
                w.action = "kick"
                w.action_ticks = 0
                w.action_dur = 16

    # 2. Update Referee & Pin Count
    _step_referee(match)


def _step_referee(match: MatchState) -> None:
    ref = match.referee
    if match.active_pin is not None:
        pinner = match.by_uid(match.active_pin[0])
        pinned = match.by_uid(match.active_pin[1])
        if pinner is None or pinned is None or pinner.action != "pin" or pinned.action != "being_pinned":
            match.active_pin = None
            match.pin_count = 0
            ref.action = "idle"
            return
        # Move referee toward pin
        tx = pinned.x + 22.0
        ty = max(RING_TOP_Y, pinned.y - 6.0)
        dx = tx - ref.x
        dy = ty - ref.y
        if abs(dx) > 4.0 or abs(dy) > 4.0:
            ref.x += max(-2.2, min(2.2, dx))
            ref.y += max(-1.6, min(1.6, dy))
            ref.action = "walk"
            ref.walk_phase += 1
        else:
            ref.action = "pin"
            match.pin_timer += 1
            if match.pin_timer % 48 == 24:
                match.pin_count += 1
                match.emit("count", ref.count, intensity=float(match.pin_count))
                if match.pin_count >= 3:
                    match.match_over = True
                    match.winner_text = f"{pinner.spec.display_name} WINS BY PINFALL!"
                    pinner.action = "celebrate"
                    match.emit("pin_win", pinner.uid, pinned.uid)
                    match.emit("bell", pinner.uid)
    else:
        # Patrol upper-right ring area like MAME 0004.png
        tx = 248.0
        ty = 86.0
        if abs(tx - ref.x) > 3.0 or abs(ty - ref.y) > 3.0:
            ref.x += max(-1.2, min(1.2, tx - ref.x))
            ref.y += max(-1.0, min(1.0, ty - ref.y))
            ref.action = "walk"
            ref.walk_phase += 1
        else:
            ref.action = "idle"
