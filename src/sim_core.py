"""Phase 1 Core: Deterministic 60 Hz Fixed-Timestep Clock, Tick-Stamped Edge Input Queue,
Seeded Gameplay vs. Cosmetic RNG Separation, Centralized State Context Rules & Unified Target Policy."""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
import os
import random
import pygame

FIXED_DT: float = 1.0 / 60.0
MAX_FRAME_DT: float = 0.10        # Clamp OS stalls before accumulation (100 ms max)
MAX_SUBSTEPS: int = 4             # Max 4 fixed ticks (66.7 ms) simulated per render frame
INPUT_BUFFER_TICKS: int = 10      # 166.7 ms deterministic tick buffer
POST_INTERACTION_GRACE_TICKS: int = 8  # 133.3 ms post-throw/pin anti-bleed window


# =============================================================================
#  1. FIXED 60 HZ SIMULATION CLOCK & BOUNDED CATCH-UP ACCUMULATOR
# =============================================================================

class FixedStepClock:
    """Fixed 60 Hz timestep accumulator with bounded catch-up and pause/focus safety."""

    def __init__(self, fixed_dt: float = FIXED_DT, max_frame_dt: float = MAX_FRAME_DT, max_substeps: int = MAX_SUBSTEPS) -> None:
        self.fixed_dt = fixed_dt
        self.max_frame_dt = max_frame_dt
        self.max_substeps = max_substeps
        self.accumulator: float = 0.0
        self.tick: int = 0
        self.paused: bool = False
        self.focus_lost: bool = False
        self.dropped_time: float = 0.0

    @property
    def is_paused(self) -> bool:
        return self.paused or self.focus_lost

    @property
    def alpha(self) -> float:
        """Normalized visual-only interpolation fraction in [0.0, 1.0)."""
        if self.fixed_dt <= 0.0:
            return 0.0
        return max(0.0, min(1.0, self.accumulator / self.fixed_dt))

    def reset(self) -> None:
        self.accumulator = 0.0
        self.tick = 0
        self.paused = False
        self.focus_lost = False
        self.dropped_time = 0.0

    def set_focus(self, has_focus: bool) -> None:
        if not has_focus:
            self.focus_lost = True
            self.accumulator = 0.0
        else:
            self.focus_lost = False
            self.accumulator = 0.0

    def toggle_pause(self) -> bool:
        self.paused = not self.paused
        self.accumulator = 0.0
        return self.paused

    def consume_steps(self, raw_dt: float) -> int:
        """Accumulate clamped render dt and return exact count of 60 Hz ticks to run this frame."""
        if self.is_paused:
            self.accumulator = 0.0
            return 0
        clamped = max(0.0, min(self.max_frame_dt, float(raw_dt)))
        self.accumulator += clamped
        steps = 0
        while self.accumulator + 1e-9 >= self.fixed_dt and steps < self.max_substeps:
            self.accumulator = max(0.0, self.accumulator - self.fixed_dt)
            steps += 1
            self.tick += 1
        # Bounded catch-up policy: discard leftover excess past cap so no spiral of death occurs!
        if steps >= self.max_substeps and self.accumulator > self.fixed_dt:
            self.dropped_time += self.accumulator - self.fixed_dt
            self.accumulator = 0.0
        return steps


# =============================================================================
#  2. SEEDED GAMEPLAY RNG vs. COSMETIC FX RNG SEPARATION
# =============================================================================

class SimRNGHub:
    """Separates deterministic gameplay randomness from visual/audio cosmetic randomness."""

    def __init__(self, seed: int = 42) -> None:
        self.seed = int(seed)
        self.sim = random.Random(self.seed)
        self.fx = random.Random(self.seed ^ 0x5A5A5A5A)

    def reseed(self, seed: int) -> None:
        self.seed = int(seed)
        self.sim = random.Random(self.seed)


# =============================================================================
#  3. TICK-STAMPED EDGE INPUT QUEUE & CONFIGURABLE KEYBOARD/GAMEPAD MAPPING
# =============================================================================

@dataclass(frozen=True)
class ActionEdge:
    """Single discrete button press edge stamped with held direction and simulation tick."""
    player: str    # "P1" or "P2"
    btn: str       # "A", "B", "X", "Y", "RING", "FIN", "TAUNT", "TARGET"
    sx: float
    sy: float
    tick: int


class EdgeInputQueue:
    """Holds discrete button edges between render frames so 120 Hz never drops an edge
    and 30 Hz multi-tick catch-up never duplicates an edge!"""

    def __init__(self) -> None:
        self._edges: list[ActionEdge] = []

    def clear(self) -> None:
        self._edges.clear()

    def push(self, player: str, btn: str, sx: float, sy: float, tick: int) -> None:
        self._edges.append(ActionEdge(player=player, btn=btn, sx=float(sx), sy=float(sy), tick=int(tick)))

    def drain_all(self) -> list[ActionEdge]:
        if not self._edges:
            return []
        out = list(self._edges)
        self._edges.clear()
        return out

    def drain_up_to(self, tick: int) -> list[ActionEdge]:
        """Drain edges stamped for `tick` or earlier, preserving future-tick edges intact."""
        if not self._edges:
            return []
        due: list[ActionEdge] = []
        keep: list[ActionEdge] = []
        for e in self._edges:
            if e.tick <= tick:
                due.append(e)
            else:
                keep.append(e)
        self._edges = keep
        return due

    def __len__(self) -> int:
        return len(self._edges)


DEFAULT_INPUT_CONFIG: dict = {
    "deadzone": 0.22,
    "reduced_motion": False,
    "effects_enabled": True,
    "ai_difficulty": "NORMAL",
    "gamepad": {
        "A": 0,
        "B": 1,
        "X": 2,
        "Y": 3,
        "RING": 4,
        "FIN": 5,
        "BACK": 6,
        "START": 7,
        "TARGET": 8,
        "TAUNT": 9,
    },
    "p1_keys": {
        "A": [pygame.K_z, pygame.K_j],
        "B": [pygame.K_x, pygame.K_k],
        "Y": [pygame.K_y, pygame.K_SPACE],
        "X": [pygame.K_c, pygame.K_g],
        "RING": [pygame.K_e],
        "FIN": [pygame.K_f],
        "TAUNT": [pygame.K_t],
        "TARGET": [pygame.K_v],
        "GUARD": [pygame.K_LSHIFT, pygame.K_q],
    },
    "p2_keys": {
        "A": [pygame.K_KP1, pygame.K_COMMA],
        "B": [pygame.K_KP2, pygame.K_PERIOD],
        "Y": [pygame.K_KP3, pygame.K_SLASH],
        "X": [pygame.K_KP0, pygame.K_SEMICOLON],
        "RING": [pygame.K_RCTRL],
        "FIN": [pygame.K_KP_ENTER, pygame.K_QUOTE],
        "TAUNT": [pygame.K_KP_PLUS],
        "GUARD": [pygame.K_RSHIFT],
    },
}


REBINDABLE_KEY_ACTIONS: tuple[str, ...] = ("A", "B", "X", "Y", "GUARD", "RING", "FIN", "TARGET", "TAUNT")
REBINDABLE_PAD_ACTIONS: tuple[str, ...] = ("A", "B", "X", "Y", "RING", "FIN", "TARGET", "TAUNT", "START", "BACK")


def _key_const_name(kc: int) -> str:
    """Return stable pygame constant name (e.g. 'K_z') or key name string for JSON serialization."""
    for attr in dir(pygame):
        if attr.startswith("K_") and getattr(pygame, attr, None) == kc:
            return attr
    try:
        return pygame.key.name(kc)
    except Exception:
        return str(int(kc))


class InputBindings:
    """Configurable keyboard + gamepad mapping with atomic JSON persistence (`controls.json`)."""

    def __init__(self, config_path: str | None = None) -> None:
        self.config_path: str | None = config_path
        self.last_error: str = ""
        self.deadzone: float = float(DEFAULT_INPUT_CONFIG["deadzone"])
        self.reduced_motion: bool = bool(DEFAULT_INPUT_CONFIG["reduced_motion"])
        self.effects_enabled: bool = bool(DEFAULT_INPUT_CONFIG["effects_enabled"])
        self.ai_difficulty: str = str(DEFAULT_INPUT_CONFIG["ai_difficulty"])
        self.gamepad: dict[str, int] = dict(DEFAULT_INPUT_CONFIG["gamepad"])
        self.p1_keys: dict[str, list[int]] = {k: list(v) for k, v in DEFAULT_INPUT_CONFIG["p1_keys"].items()}
        self.p2_keys: dict[str, list[int]] = {k: list(v) for k, v in DEFAULT_INPUT_CONFIG["p2_keys"].items()}
        overridden_pad: set[str] = set()
        overridden_p1: set[str] = set()
        overridden_p2: set[str] = set()
        if config_path and os.path.exists(config_path):
            try:
                with open(config_path, encoding="utf-8") as fh:
                    data = json.load(fh)
                if "deadzone" in data:
                    self.deadzone = max(0.05, min(0.60, float(data["deadzone"])))
                if "reduced_motion" in data:
                    self.reduced_motion = bool(data["reduced_motion"])
                if "effects_enabled" in data:
                    self.effects_enabled = bool(data["effects_enabled"])
                if "ai_difficulty" in data:
                    cand_d = str(data["ai_difficulty"]).strip().upper()
                    if cand_d in ("EASY", "NORMAL", "HARD"):
                        self.ai_difficulty = cand_d
                if isinstance(data.get("gamepad"), dict):
                    for k, v in data["gamepad"].items():
                        if k in self.gamepad:
                            self.gamepad[k] = int(v)
                            overridden_pad.add(k)
                for sec_name, target_map, ov_set in (
                    ("p1_keys", self.p1_keys, overridden_p1),
                    ("p2_keys", self.p2_keys, overridden_p2),
                ):
                    if isinstance(data.get(sec_name), dict):
                        for act, key_names in data[sec_name].items():
                            if act in target_map and isinstance(key_names, list):
                                parsed = []
                                for kn in key_names:
                                    if isinstance(kn, int):
                                        parsed.append(kn)
                                    elif isinstance(kn, str):
                                        kc = getattr(pygame, kn, None)
                                        if kc is None:
                                            try:
                                                kc = pygame.key.key_code(kn)
                                            except Exception:
                                                kc = None
                                        if kc is not None:
                                            parsed.append(int(kc))
                                if parsed:
                                    target_map[act] = parsed
                                    ov_set.add(act)
            except Exception as exc:
                self.last_error = f"Could not load controls.json ({type(exc).__name__})"
        self._rebuild_lookups(overridden_p1, overridden_p2, overridden_pad)

    def _rebuild_lookups(
        self,
        overridden_p1: set[str] | None = None,
        overridden_p2: set[str] | None = None,
        overridden_pad: set[str] | None = None,
    ) -> None:
        ov1 = overridden_p1 or set()
        ov2 = overridden_p2 or set()
        ovp = overridden_pad or set()

        self._p1_lookup: dict[int, str] = {}
        for act, kcs in self.p1_keys.items():
            if act != "GUARD" and act not in ov1:
                for kc in kcs:
                    self._p1_lookup[kc] = act
        for act in ov1:
            if act != "GUARD":
                for kc in self.p1_keys.get(act, ()):
                    self._p1_lookup[kc] = act

        self._p2_lookup: dict[int, str] = {}
        for act, kcs in self.p2_keys.items():
            if act != "GUARD" and act not in ov2:
                for kc in kcs:
                    self._p2_lookup[kc] = act
        for act in ov2:
            if act != "GUARD":
                for kc in self.p2_keys.get(act, ()):
                    self._p2_lookup[kc] = act

        self._pad_lookup: dict[int, str] = {}
        for act, btn_i in self.gamepad.items():
            if act not in ovp:
                self._pad_lookup[btn_i] = act
        for act in ovp:
            if act in self.gamepad:
                self._pad_lookup[self.gamepad[act]] = act

    def rebind_key(self, player: str, action: str, key_code: int) -> bool:
        """Bind `key_code` as primary key for `player` ('P1'/'P2') `action`, swapping cleanly on collision."""
        kmap = self.p1_keys if player == "P1" else self.p2_keys
        if action not in kmap:
            return False
        # Prevent binding movement or OS escape/function keys to combat actions
        reserved = {
            pygame.K_ESCAPE, pygame.K_F1, pygame.K_F2, pygame.K_F3, pygame.K_F4,
            pygame.K_F5, pygame.K_F6, pygame.K_F7, pygame.K_F8, pygame.K_F9,
            pygame.K_F10, pygame.K_F11, pygame.K_F12,
        }
        if key_code in reserved:
            return False
        old_list = list(kmap.get(action, []))
        old_primary = old_list[0] if old_list else None
        # Remove or swap out key_code from any other action of this player
        for other_act, kcs in kmap.items():
            if other_act == action:
                continue
            if key_code in kcs:
                updated = [k for k in kcs if k != key_code]
                if not updated and old_primary is not None and old_primary != key_code:
                    updated = [old_primary]
                kmap[other_act] = updated
        rest = [k for k in old_list[1:] if k != key_code]
        kmap[action] = [int(key_code)] + rest[:1]
        self._rebuild_lookups(
            overridden_p1={action} if player == "P1" else None,
            overridden_p2={action} if player == "P2" else None,
        )
        return True

    def rebind_gamepad(self, action: str, button_idx: int) -> bool:
        """Bind gamepad `button_idx` to `action`, swapping cleanly if another action already uses it."""
        if action not in self.gamepad or button_idx < 0:
            return False
        old_btn = self.gamepad[action]
        if old_btn == button_idx:
            return True
        for other_act, cur_btn in list(self.gamepad.items()):
            if other_act != action and cur_btn == button_idx:
                self.gamepad[other_act] = old_btn
                break
        self.gamepad[action] = int(button_idx)
        self._rebuild_lookups(overridden_pad={action})
        return True

    def set_deadzone(self, dz: float) -> float:
        self.deadzone = max(0.05, min(0.55, round(float(dz), 2)))
        return self.deadzone

    def reset_defaults(self) -> None:
        self.deadzone = float(DEFAULT_INPUT_CONFIG["deadzone"])
        self.gamepad = dict(DEFAULT_INPUT_CONFIG["gamepad"])
        self.p1_keys = {k: list(v) for k, v in DEFAULT_INPUT_CONFIG["p1_keys"].items()}
        self.p2_keys = {k: list(v) for k, v in DEFAULT_INPUT_CONFIG["p2_keys"].items()}
        self._rebuild_lookups()

    def to_dict(self) -> dict:
        return {
            "deadzone": round(float(self.deadzone), 2),
            "reduced_motion": bool(self.reduced_motion),
            "effects_enabled": bool(self.effects_enabled),
            "ai_difficulty": str(self.ai_difficulty),
            "gamepad": {k: int(v) for k, v in self.gamepad.items()},
            "p1_keys": {act: [_key_const_name(k) for k in kcs] for act, kcs in self.p1_keys.items()},
            "p2_keys": {act: [_key_const_name(k) for k in kcs] for act, kcs in self.p2_keys.items()},
        }

    def save(self, path: str | None = None) -> bool:
        target = path or self.config_path
        if not target:
            self.last_error = "No controls.json path configured"
            return False
        tmp_path = f"{target}.tmp"
        try:
            parent = os.path.dirname(os.path.abspath(target))
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(tmp_path, "w", encoding="utf-8") as fh:
                json.dump(self.to_dict(), fh, indent=2)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_path, target)
            self.last_error = ""
            return True
        except OSError as exc:
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except OSError:
                pass
            self.last_error = f"Could not save controls: {exc.strerror or type(exc).__name__}"
            return False

    def action_for_p1_key(self, key: int) -> str:
        return self._p1_lookup.get(key, "")

    def action_for_p2_key(self, key: int) -> str:
        return self._p2_lookup.get(key, "")

    def action_for_pad_button(self, button: int) -> str:
        return self._pad_lookup.get(button, "")

    def is_guard_held(self, keys, player: str) -> bool:
        klist = self.p1_keys["GUARD"] if player == "P1" else self.p2_keys["GUARD"]
        return any(bool(keys[k]) for k in klist)


def read_gamepad_axes_clean(joy: pygame.joystick.Joystick, deadzone: float = 0.22) -> tuple[float, float, bool]:
    """Radial deadzone analog stick + D-pad + trigger guard reader (smooth diagonal movement!)."""
    mx, my = 0.0, 0.0
    blocking = False
    if joy.get_numaxes() >= 2:
        ax = float(joy.get_axis(0))
        ay = float(joy.get_axis(1))
        mag = math.hypot(ax, ay)
        if mag > deadzone:
            # Rescale cleanly from [deadzone..1.0] -> [0.0..1.0] preserving diagonal angle!
            scaled = min(1.0, (mag - deadzone) / max(1e-4, 1.0 - deadzone))
            mx = (ax / mag) * scaled
            my = (ay / mag) * scaled
    if joy.get_numaxes() >= 5 and (joy.get_axis(4) > 0.35 or (joy.get_numaxes() >= 6 and joy.get_axis(5) > 0.35)):
        blocking = True
    if joy.get_numhats() >= 1:
        hx, hy = joy.get_hat(0)
        if hx != 0 or hy != 0:
            mx = float(hx)
            my = float(-hy)
    return mx, my, blocking


# =============================================================================
#  4. CENTRALIZED WRESTLER STATE CONTEXTS & BUFFER INVALIDATION RULES
# =============================================================================

STATE_CONTEXT: dict[str, str] = {
    "idle": "standing",
    "walk": "standing",
    "run": "standing",
    "block": "standing",
    "rope_run": "running",
    "rope_rebound": "running",
    "rope_brace": "running",
    "punch": "attacking",
    "kick": "attacking",
    "stomp": "attacking",
    "dive": "attacking",
    "taunt": "attacking",
    "hit": "vulnerable",
    "dizzy": "vulnerable",
    "corner_stun": "vulnerable",
    "fall": "vulnerable",
    "down": "vulnerable",
    "getup": "vulnerable",
    "grapple": "interaction",
    "paired": "interaction",
    "throw_atk": "interaction",
    "throw_vic": "interaction",
    "pull_atk": "interaction",
    "pull_vic": "interaction",
    "pin_atk": "interaction",
    "pin_vic": "interaction",
    "sub_atk": "interaction",
    "sub_vic": "interaction",
    "top_rope": "aerial_prop",
    "cage_climb": "aerial_prop",
    "cage_top": "aerial_prop",
    "cage_door": "aerial_prop",
    "ladder_climb": "aerial_prop",
    "ladder_top": "aerial_prop",
    "celebrate": "locked",
}


def state_context(state: str) -> str:
    return STATE_CONTEXT.get(state, "standing")


def transition_clears_buffer(old_state: str, new_state: str) -> bool:
    """Single source of truth for context-safe input buffer invalidation:
    - Entering any vulnerable state (hit/fall/down/dizzy) or interaction clears stale attack buffers.
    - Exiting an interaction (grapple/throw/pin/sub) clears leftover mash inputs so they NEVER bleed
      into accidental Hair Pull-Ups or Rope Runs 1-2 ticks after a slam!"""
    old_c = state_context(old_state)
    new_c = state_context(new_state)
    if new_c in ("vulnerable", "interaction", "locked"):
        return True
    if old_c in ("interaction", "aerial_prop") and new_c in ("standing", "running"):
        return True
    if old_state in ("down", "fall") and new_state == "getup":
        return True
    return False


def needs_post_interaction_grace(old_state: str, new_state: str) -> bool:
    """Grant a brief anti-bleed grace window right after finishing a grapple/throw/pin/sub."""
    return state_context(old_state) == "interaction" and new_state in ("idle", "getup")


# =============================================================================
#  5. UNIFIED TARGET SELECTION POLICY (FACING + DEPTH LANE + MANUAL LOCK)
# =============================================================================

def resolve_common_target(actor, wrestlers: list, match, stick_x: float = 0.0, stick_y: float = 0.0):
    """Unified targeting policy for Singles and Multi-Man modes:
      1. Honor active manual lock if target is still active in same zone.
      2. Score enemies in same zone by intentional facing (or held stick), depth-lane alignment,
         and horizontal distance — collision still strictly determines contact!
      3. Fall back to nearest active enemy across zones if none share actor's zone."""
    enemies = [w for w in wrestlers if w is not actor and w.role == "active" and w.team_id != actor.team_id]
    if not enemies:
        actor.target = None
        actor.manual_target_lock = False
        return None

    same_zone = [
        e for e in enemies
        if e.outside_ring == actor.outside_ring and 36.0 <= e.x <= 1244.0 and 230.0 <= e.y <= 686.0
    ]
    if not same_zone:
        same_zone = [e for e in enemies if e.outside_ring == actor.outside_ring]
    if getattr(actor, "manual_target_lock", False) and actor.target in same_zone:
        return actor.target
    if getattr(actor, "manual_target_lock", False) and actor.target not in same_zone:
        actor.manual_target_lock = False

    pool = same_zone if same_zone else enemies
    if len(pool) == 1:
        actor.target = pool[0]
        return pool[0]

    # Desired horizontal facing:
    # When already tracking an active target in the same zone, keep facing intent anchored to
    # current stance so backpedaling away with stick_x doesn't break opponent lock-on!
    has_active_tgt = (actor.target in same_zone)
    if has_active_tgt:
        intent_dir = 1.0 if actor.facing == "R" else -1.0
    else:
        intent_dir = (1.0 if stick_x > 0.25 else (-1.0 if stick_x < -0.25 else (1.0 if actor.facing == "R" else -1.0)))
    has_free = any((match is None or not match.is_busy(e)) for e in pool)
    pin_it = match.active_pin_or_sub() if match is not None else None

    def _score(e) -> float:
        dx = e.x - actor.x
        dy = abs(e.y - actor.y)
        in_front = (dx * intent_dir) >= -20.0
        # Facing penalty (+180px equivalent if enemy is behind you!)
        facing_pen = 0.0 if in_front else 180.0
        # Strong depth-lane weighting (Genesis lane discipline: 2.6x Y weight!)
        lane_cost = dy * 2.6 + (0.0 if dy <= 42.0 else 90.0)
        # Disperse crowds in 4-6 man brawls: mildly deprioritize wrestlers already locked in a throw
        is_pin_actor = (pin_it is not None and pin_it.actor is e)
        busy_pen = 90.0 if (has_free and match is not None and match.is_busy(e) and not is_pin_actor) else 0.0
        # Strong engagement hysteresis so wrestlers stay locked onto their current opponent while backpedaling/circling
        is_busy_e = (match is not None and match.is_busy(e) and not is_pin_actor)
        sticky_bonus = (-110.0 if not is_busy_e else -36.0) if e is actor.target else 0.0
        return abs(dx) + lane_cost + facing_pen + busy_pen + sticky_bonus

    best = min(pool, key=_score)
    actor.target = best
    return best


def cycle_manual_target(actor, wrestlers: list):
    """Explicit manual target lock toggle/cycle (V / Tab / L3)."""
    enemies = [w for w in wrestlers if w is not actor and w.role == "active" and w.team_id != actor.team_id]
    if not enemies:
        actor.target = None
        actor.manual_target_lock = False
        return None
    enemies.sort(key=lambda e: (e.outside_ring != actor.outside_ring, e.x, e.y))
    if actor.target in enemies:
        idx = (enemies.index(actor.target) + 1) % len(enemies)
        actor.target = enemies[idx]
    else:
        actor.target = enemies[0]
    actor.manual_target_lock = True
    return actor.target
