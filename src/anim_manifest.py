"""Phase 4: Unified Authoritative Per-Action Animation Manifest, Timeline Event Bus & Art Coverage Auditor.

Single source of truth driving:
  - Frame durations, anticipation / active / impact-hold / recovery markers & cancel windows
  - Planted-foot vs. center-pivot anchor modes and stride-locked locomotion cadence
  - Root-motion step-in lunge curves & crisp boot-stop damping
  - One-shot timeline events (SFX cues, cancel windows) that fire AT MOST ONCE even across slow frames
  - Tunable synchronized impact feedback presets (hit-stop, shake, crowd pop, mat bounce)
  - Explicit missing-art fallback resolution and per-wrestler / action / direction coverage reporting
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import pygame

from combat_rules import (
    DOWN_ROLL_DUR,
    ELBOW_DROP_DUR,
    FIST_DROP_DUR,
    HIT_STUN_LIGHT,
    KICK_RUNNING_DUR,
    KICK_STAND_DUR,
    KNEE_DROP_DUR,
    LEG_DROP_DUR,
    PUNCH_DUR_BY_STEP,
    PUNCH_RUNNING_DUR,
    STOMP_DUR,
    WHIFF_PENALTY_GROUND_DROP,
    WHIFF_PENALTY_KICK,
    WHIFF_PENALTY_PUNCH,
    WHIFF_PENALTY_STOMP,
)


@dataclass(frozen=True)
class TimelineEvent:
    """One-shot event anchored to normalized action progress [0.0 .. 1.0]."""

    progress: float
    kind: str      # "sfx", "cancel_open", "cue"
    payload: str


@dataclass(frozen=True)
class ImpactPreset:
    """Synchronized tunable impact feedback applied at the authoritative contact tick."""

    hit_stop: float
    shake_timer: float
    shake_mag: float
    crowd_pop: float = 0.0
    mat_bounce: float = 0.0


IMPACT_PRESETS: dict[str, ImpactPreset] = {
    "light_strike": ImpactPreset(hit_stop=0.032, shake_timer=0.06, shake_mag=3.5, crowd_pop=0.0, mat_bounce=0.0),
    "heavy_strike": ImpactPreset(hit_stop=0.050, shake_timer=0.11, shake_mag=7.5, crowd_pop=0.35, mat_bounce=0.0),
    "knockdown": ImpactPreset(hit_stop=0.064, shake_timer=0.13, shake_mag=8.5, crowd_pop=0.55, mat_bounce=0.0),
    "guard": ImpactPreset(hit_stop=0.030, shake_timer=0.05, shake_mag=3.0, crowd_pop=0.0, mat_bounce=0.0),
    "parry": ImpactPreset(hit_stop=0.052, shake_timer=0.07, shake_mag=4.5, crowd_pop=0.45, mat_bounce=0.0),
    "stomp": ImpactPreset(hit_stop=0.036, shake_timer=0.09, shake_mag=4.5, crowd_pop=0.0, mat_bounce=55.0),
    "ground_drop": ImpactPreset(hit_stop=0.050, shake_timer=0.14, shake_mag=7.5, crowd_pop=0.35, mat_bounce=95.0),
    "breakup": ImpactPreset(hit_stop=0.055, shake_timer=0.14, shake_mag=7.5, crowd_pop=0.75, mat_bounce=0.0),
    "midair_catch": ImpactPreset(hit_stop=0.060, shake_timer=0.14, shake_mag=7.0, crowd_pop=0.85, mat_bounce=0.0),
    "throw_med": ImpactPreset(hit_stop=0.055, shake_timer=0.20, shake_mag=10.5, crowd_pop=0.65, mat_bounce=115.0),
    "throw_heavy": ImpactPreset(hit_stop=0.068, shake_timer=0.22, shake_mag=11.5, crowd_pop=0.80, mat_bounce=125.0),
    "throw_finisher": ImpactPreset(hit_stop=0.082, shake_timer=0.26, shake_mag=13.0, crowd_pop=1.00, mat_bounce=145.0),
    "table_break": ImpactPreset(hit_stop=0.095, shake_timer=0.30, shake_mag=15.0, crowd_pop=1.00, mat_bounce=0.0),
    "mat_fall": ImpactPreset(hit_stop=0.0, shake_timer=0.16, shake_mag=7.5, crowd_pop=0.35, mat_bounce=100.0),
    "cage_hit": ImpactPreset(hit_stop=0.032, shake_timer=0.18, shake_mag=9.5, crowd_pop=0.65, mat_bounce=0.0),
}


@dataclass(frozen=True)
class ActionManifest:
    """Authoritative animation, hitbox-window, root-motion & event specification for one action."""

    action_id: str
    anim_key: str
    fallback_keys: tuple[str, ...] = ("idle",)
    duration: float = 0.30
    whiff_extra: float = 0.0
    loop: bool = False
    stride_px: float = 0.0
    anchor_mode: str = "foot"   # "foot" (planted boot) or "center" (airborne rotation pivot)
    startup_end: float = 0.0
    active_lo: float = 1.0      # active_lo > active_hi means non-hitbox action
    active_hi: float = 0.0
    impact_hold_s: float = 0.0
    cancel_lo: float = 1.0
    lunge_lo: float = 1.0
    lunge_hi: float = 0.0
    lunge_speed: float = 0.0
    stop_damp: float = 0.56
    hitbox_label: str = ""
    events: tuple[TimelineEvent, ...] = ()

    @property
    def has_active_window(self) -> bool:
        return self.active_lo <= self.active_hi


ACTION_MANIFESTS: dict[str, ActionManifest] = {
    "idle": ActionManifest(
        action_id="idle", anim_key="idle", duration=0.72, loop=True, anchor_mode="foot",
    ),
    "walk": ActionManifest(
        action_id="walk", anim_key="walk", fallback_keys=("idle",), duration=0.50, loop=True,
        stride_px=124.0, anchor_mode="foot",
    ),
    "walk_toward": ActionManifest(
        action_id="walk_toward", anim_key="walk_toward", fallback_keys=("walk", "idle"), duration=0.50, loop=True,
        stride_px=124.0, anchor_mode="foot",
    ),
    "walk_away": ActionManifest(
        action_id="walk_away", anim_key="walk_away", fallback_keys=("walk", "idle"), duration=0.50, loop=True,
        stride_px=124.0, anchor_mode="foot",
    ),
    "walk_back": ActionManifest(
        action_id="walk_back", anim_key="walk_back", fallback_keys=("walk", "idle"), duration=0.50, loop=True,
        stride_px=112.0, anchor_mode="foot",
    ),
    "turn_pivot": ActionManifest(
        action_id="turn_pivot", anim_key="turn_pivot", fallback_keys=("idle",), duration=0.052, loop=False,
        anchor_mode="foot",
    ),
    "run": ActionManifest(
        action_id="run", anim_key="run", fallback_keys=("walk", "idle"), duration=0.34, loop=True,
        stride_px=148.0, anchor_mode="foot",
    ),
    "rope_run": ActionManifest(
        action_id="rope_run", anim_key="run", fallback_keys=("walk", "idle"), duration=0.34, loop=True,
        stride_px=148.0, anchor_mode="foot",
    ),
    "rope_rebound": ActionManifest(
        action_id="rope_rebound", anim_key="run", fallback_keys=("walk", "idle"), duration=0.92, loop=True,
        stride_px=148.0, anchor_mode="foot",
    ),
    "rope_brace": ActionManifest(
        action_id="rope_brace", anim_key="rope_brace", fallback_keys=("hit", "idle"), duration=0.18, anchor_mode="foot",
    ),
    "block": ActionManifest(
        action_id="block", anim_key="block", fallback_keys=("idle",), duration=0.65, loop=True, anchor_mode="foot",
    ),
    "punch_jab": ActionManifest(
        action_id="punch_jab", anim_key="punch", fallback_keys=("idle",),
        duration=PUNCH_DUR_BY_STEP[0], whiff_extra=WHIFF_PENALTY_PUNCH, anchor_mode="foot",
        startup_end=0.24, active_lo=0.24, active_hi=0.72, impact_hold_s=0.055, cancel_lo=0.74,
        lunge_lo=0.12, lunge_hi=0.52, lunge_speed=145.0, stop_damp=0.54, hitbox_label="jab",
        events=(TimelineEvent(0.04, "sfx", "whiff"),),
    ),
    "punch_cross": ActionManifest(
        action_id="punch_cross", anim_key="punch_cross", fallback_keys=("punch", "idle"),
        duration=PUNCH_DUR_BY_STEP[1], whiff_extra=WHIFF_PENALTY_PUNCH, anchor_mode="foot",
        startup_end=0.24, active_lo=0.24, active_hi=0.72, impact_hold_s=0.060, cancel_lo=0.74,
        lunge_lo=0.11, lunge_hi=0.48, lunge_speed=175.0, stop_damp=0.54, hitbox_label="cross",
        events=(TimelineEvent(0.04, "sfx", "whiff"),),
    ),
    "punch_haymaker": ActionManifest(
        action_id="punch_haymaker", anim_key="haymaker", fallback_keys=("punch_cross", "punch", "idle"),
        duration=PUNCH_DUR_BY_STEP[2], whiff_extra=WHIFF_PENALTY_PUNCH, anchor_mode="foot",
        startup_end=0.24, active_lo=0.24, active_hi=0.72, impact_hold_s=0.075, cancel_lo=0.80,
        lunge_lo=0.09, lunge_hi=0.40, lunge_speed=215.0, stop_damp=0.54, hitbox_label="haymaker",
        events=(TimelineEvent(0.04, "sfx", "whiff"),),
    ),
    "punch_clothesline": ActionManifest(
        action_id="punch_clothesline", anim_key="clothesline", fallback_keys=("haymaker", "punch", "idle"),
        duration=PUNCH_RUNNING_DUR, whiff_extra=0.0, anchor_mode="foot",
        startup_end=0.12, active_lo=0.12, active_hi=0.82, impact_hold_s=0.070, cancel_lo=0.82,
        lunge_lo=1.0, lunge_hi=0.0, lunge_speed=0.0, stop_damp=0.88, hitbox_label="clothesline",
        events=(TimelineEvent(0.04, "sfx", "whiff"),),
    ),
    "kick_boot": ActionManifest(
        action_id="kick_boot", anim_key="kick", fallback_keys=("kick_ext", "idle"),
        duration=KICK_STAND_DUR, whiff_extra=WHIFF_PENALTY_KICK, anchor_mode="foot",
        startup_end=0.22, active_lo=0.22, active_hi=0.68, impact_hold_s=0.070, cancel_lo=0.76,
        lunge_lo=0.10, lunge_hi=0.42, lunge_speed=195.0, stop_damp=0.56, hitbox_label="big_boot",
        events=(TimelineEvent(0.04, "sfx", "whiff"),),
    ),
    "kick_dropkick": ActionManifest(
        action_id="kick_dropkick", anim_key="dropkick", fallback_keys=("kick", "kick_ext", "idle"),
        duration=KICK_RUNNING_DUR, whiff_extra=0.0, anchor_mode="foot",
        startup_end=0.12, active_lo=0.12, active_hi=0.78, impact_hold_s=0.075, cancel_lo=0.84,
        lunge_lo=1.0, lunge_hi=0.0, lunge_speed=0.0, stop_damp=0.91, hitbox_label="dropkick",
        events=(TimelineEvent(0.04, "sfx", "whiff"),),
    ),
    "stomp": ActionManifest(
        action_id="stomp", anim_key="stomp", fallback_keys=("stomp_down", "kick", "idle"),
        duration=STOMP_DUR, whiff_extra=WHIFF_PENALTY_STOMP, anchor_mode="foot",
        startup_end=0.40, active_lo=0.40, active_hi=0.80, impact_hold_s=0.065, cancel_lo=0.82,
        hitbox_label="stomp",
        events=(TimelineEvent(0.04, "sfx", "whiff"),),
    ),
    "elbow_drop": ActionManifest(
        action_id="elbow_drop", anim_key="dive_drop", fallback_keys=("dive", "down", "idle"),
        duration=ELBOW_DROP_DUR, whiff_extra=WHIFF_PENALTY_GROUND_DROP, anchor_mode="center",
        startup_end=0.50, active_lo=0.50, active_hi=0.72, impact_hold_s=0.075, cancel_lo=0.88,
        hitbox_label="elbow_drop",
        events=(TimelineEvent(0.06, "sfx", "lift"), TimelineEvent(0.46, "sfx", "whiff")),
    ),
    "knee_drop": ActionManifest(
        action_id="knee_drop", anim_key="stomp_down", fallback_keys=("piledriver_sit", "stomp", "idle"),
        duration=KNEE_DROP_DUR, whiff_extra=WHIFF_PENALTY_GROUND_DROP, anchor_mode="foot",
        startup_end=0.40, active_lo=0.40, active_hi=0.66, impact_hold_s=0.070, cancel_lo=0.84,
        hitbox_label="knee_drop",
        events=(TimelineEvent(0.06, "sfx", "lift"),),
    ),
    "leg_drop": ActionManifest(
        action_id="leg_drop", anim_key="legdrop_apex", fallback_keys=("dive_drop", "fall", "down", "idle"),
        duration=LEG_DROP_DUR, whiff_extra=WHIFF_PENALTY_GROUND_DROP, anchor_mode="center",
        startup_end=22.0 / 44.0, active_lo=21.0 / 44.0, active_hi=28.0 / 44.0, impact_hold_s=0.072, cancel_lo=0.88,
        hitbox_label="leg_drop",
        events=(TimelineEvent(1.0 / 44.0, "sfx", "step_run"), TimelineEvent(10.0 / 44.0, "sfx", "whiff")),
    ),
    "fist_drop": ActionManifest(
        action_id="fist_drop", anim_key="fdrop_impact", fallback_keys=("getup_knee", "taunt", "idle"),
        duration=FIST_DROP_DUR, whiff_extra=WHIFF_PENALTY_GROUND_DROP, anchor_mode="foot",
        startup_end=25.0 / 46.0, active_lo=24.0 / 46.0, active_hi=31.0 / 46.0, impact_hold_s=0.072, cancel_lo=0.88,
        hitbox_label="fist_drop",
        events=(TimelineEvent(4.0 / 46.0, "sfx", "crowd_pop_035"), TimelineEvent(15.0 / 46.0, "sfx", "whiff")),
    ),
    "down_roll": ActionManifest(
        action_id="down_roll", anim_key="down", fallback_keys=("fall", "idle"),
        duration=DOWN_ROLL_DUR, anchor_mode="center",
    ),
    "hit": ActionManifest(
        action_id="hit", anim_key="hit", fallback_keys=("idle",), duration=HIT_STUN_LIGHT, anchor_mode="foot",
    ),
    "gut_hit": ActionManifest(
        action_id="gut_hit", anim_key="gut_hit", fallback_keys=("hit", "idle"), duration=HIT_STUN_LIGHT, anchor_mode="foot",
    ),
    "dizzy": ActionManifest(
        action_id="dizzy", anim_key="dizzy", fallback_keys=("hit", "idle"), duration=0.60, loop=True, anchor_mode="foot",
    ),
    "corner_stun": ActionManifest(
        action_id="corner_stun", anim_key="corner_stun", fallback_keys=("hit", "idle"), duration=2.40, anchor_mode="foot",
    ),
    "fall": ActionManifest(
        action_id="fall", anim_key="hit", fallback_keys=("fall", "down", "idle"), duration=0.55, anchor_mode="center",
    ),
    "dive": ActionManifest(
        action_id="dive", anim_key="hit", fallback_keys=("dive", "fall", "idle"), duration=0.60, anchor_mode="center",
        hitbox_label="dive",
    ),
    "down": ActionManifest(
        action_id="down", anim_key="down", fallback_keys=("fall", "idle"), duration=1.50, anchor_mode="foot",
    ),
    "getup": ActionManifest(
        action_id="getup", anim_key="getup", fallback_keys=("down", "idle"), duration=0.46, anchor_mode="foot",
    ),
    "grapple": ActionManifest(
        action_id="grapple", anim_key="grapple", fallback_keys=("idle",), duration=0.50, anchor_mode="foot",
    ),
    "pin_atk": ActionManifest(
        action_id="pin_atk", anim_key="pin_cover", fallback_keys=("getup", "idle"), duration=1.0, anchor_mode="foot",
    ),
    "pin_vic": ActionManifest(
        action_id="pin_vic", anim_key="down", fallback_keys=("idle",), duration=1.0, anchor_mode="foot",
    ),
    "taunt": ActionManifest(
        action_id="taunt", anim_key="taunt", fallback_keys=("lift", "idle"), duration=0.62, anchor_mode="foot",
        events=(TimelineEvent(0.05, "sfx", "crowd_pop"),),
    ),
    "celebrate": ActionManifest(
        action_id="celebrate", anim_key="celebrate", fallback_keys=("lift", "taunt", "idle"), duration=0.88, loop=True, anchor_mode="foot",
    ),
    "top_rope": ActionManifest(
        action_id="top_rope", anim_key="top_rope_ready", fallback_keys=("lift", "idle"), duration=0.50, anchor_mode="foot",
    ),
    "throw_atk": ActionManifest(
        action_id="throw_atk", anim_key="lift", fallback_keys=("grapple", "idle"), duration=0.80, anchor_mode="foot",
    ),
    "throw_vic": ActionManifest(
        action_id="throw_vic", anim_key="fall", fallback_keys=("hit", "down", "idle"), duration=0.80, anchor_mode="center",
    ),
}

# High-frequency core pose bank audited across all 24 Legends in Delivery Gate #5
CORE_POSE_KEYS: tuple[str, ...] = (
    "idle",
    "walk",
    "walk_toward",
    "walk_away",
    "run",
    "block",
    "punch",
    "punch_cross",
    "haymaker",
    "clothesline",
    "kick",
    "stomp",
    "hit",
    "gut_hit",
    "dizzy",
    "rope_brace",
    "fall",
    "down",
    "getup",
    "grapple",
    "grapple_tug",
    "pin_cover",
    "taunt",
)

# Dedicated paired-throw & grapple helper pose keys expected on every Legend
PAIRED_POSE_KEYS: tuple[str, ...] = (
    "scoop_crouch",
    "cradle_lift",
    "overhead_hold",
    "slam_drive",
    "whip_hurl",
    "facelock",
    "suplex_hold",
    "suplex_bridge",
    "backdrop_duck",
    "whip_pull",
    "vic_cradled",
    "vic_overhead_flat",
    "vic_facelocked",
    "vic_suplex_vert",
    "vic_mat_bounce",
    "piledriver_sit",
    "kick_ext",
    "stomp_down",
)


def resolve_action_manifest(actor) -> ActionManifest:
    """Resolve the authoritative ActionManifest for a wrestler's current state & modifiers."""
    st = actor.state
    if st == "walk":
        d_dir = getattr(actor, "walk_depth_dir", 0)
        if d_dir < 0:
            return ACTION_MANIFESTS["walk_away"]
        if d_dir > 0:
            return ACTION_MANIFESTS["walk_toward"]
        if getattr(actor, "walking_backward", False) and "walk_back" in getattr(actor, "anims", {}):
            return ACTION_MANIFESTS["walk_back"]
        return ACTION_MANIFESTS["walk"]
    if st == "punch":
        if getattr(actor, "attack_momentum", False):
            return ACTION_MANIFESTS["punch_clothesline"]
        cs = getattr(actor, "combo_step", 0)
        if cs >= 2:
            return ACTION_MANIFESTS["punch_haymaker"]
        if cs == 1:
            return ACTION_MANIFESTS["punch_cross"]
        return ACTION_MANIFESTS["punch_jab"]
    if st == "kick":
        if getattr(actor, "attack_momentum", False):
            return ACTION_MANIFESTS["kick_dropkick"]
        return ACTION_MANIFESTS["kick_boot"]
    if st == "hit" and getattr(actor, "gut_hit", False):
        return ACTION_MANIFESTS["gut_hit"]
    if st in ("pull_atk", "sub_atk"):
        return ACTION_MANIFESTS["grapple"]
    if st == "pull_vic":
        return ACTION_MANIFESTS["getup"]
    if st == "sub_vic":
        return ACTION_MANIFESTS["pin_vic"]
    return ACTION_MANIFESTS.get(st, ACTION_MANIFESTS["idle"])


def strike_window_from_manifest(actor) -> tuple[float, float, float, float]:
    """Return (base_duration, p_now, active_lo, active_hi) straight from ACTION_MANIFESTS."""
    m = resolve_action_manifest(actor)
    if not m.has_active_window:
        return 1.0, 0.0, 1.0, 0.0
    dur = max(1e-4, m.duration)
    return dur, actor.state_time / dur, m.active_lo, m.active_hi


def drain_timeline_events(
    events: tuple[TimelineEvent, ...] | list[TimelineEvent],
    prev_p: float,
    cur_p: float,
    fired_indices: set[int],
) -> list[TimelineEvent]:
    """Drain every one-shot TimelineEvent crossed up to `cur_p`, guaranteeing <= 1 fire even on slow frames."""
    if not events:
        return []
    out: list[TimelineEvent] = []
    p_hi = max(prev_p, cur_p)
    for idx, ev in enumerate(events):
        if idx in fired_indices:
            continue
        if ev.progress <= p_hi:
            fired_indices.add(idx)
            out.append(ev)
    return out


def eval_action_frame_index(
    manifest: ActionManifest,
    state_time: float,
    n_frames: int,
    anim_time: float = 0.0,
    anim_dist: float = 0.0,
    duration_override: float | None = None,
    tug_idx: int = 7,
    impact_hold_active: bool = False,
) -> int:
    """Compute exact pose frame index from the unified ActionManifest timeline.

    For strikes with an active window, explicitly shapes Anticipation (startup) ->
    Peak Extension Hold (active contact frames + impact freeze) -> Crisp Recovery!
    """
    if n_frames <= 1:
        return 0
    if manifest.action_id == "grapple_tug":
        return max(0, min(n_frames - 1, int(tug_idx)))
    if manifest.stride_px > 0.0:
        return math.floor(anim_dist / (manifest.stride_px / float(n_frames))) % n_frames
    dur = max(1e-4, duration_override if (duration_override is not None and duration_override > 0.0) else manifest.duration)
    if manifest.loop:
        return int((anim_time / dur) * n_frames) % n_frames

    p = max(0.0, min(0.999, state_time / dur))

    # Synchronized Anticipation -> Active Extension Hold -> Recovery for strikes!
    if manifest.has_active_window and n_frames >= 3:
        # Peak contact frame sits near the middle of the sprite strip (full extension!)
        peak_idx = max(1, min(n_frames - 2, n_frames // 2))
        if impact_hold_active:
            return peak_idx
        if p < manifest.active_lo:
            # Anticipation / wind-up frames strictly before peak contact!
            u = p / max(1e-4, manifest.active_lo)
            return min(peak_idx - 1, int(u * peak_idx))
        if p <= manifest.active_hi:
            # Hold full extension across the exact active hitbox window!
            return peak_idx
        # Follow-through & recovery frames after active window closes
        rem = n_frames - 1 - peak_idx
        if rem <= 0:
            return n_frames - 1
        u = (p - manifest.active_hi) / max(1e-4, 1.0 - manifest.active_hi)
        return min(n_frames - 1, peak_idx + 1 + int(min(0.999, u) * rem))

    return min(n_frames - 1, int(p * n_frames))


def eval_action_root_motion(
    manifest: ActionManifest,
    state_time: float,
    facing: str,
    attack_momentum: bool,
    vx: float,
    vy: float,
) -> tuple[float, float]:
    """Apply authoritative root-motion step-in lunge during [lunge_lo..lunge_hi], then crisp damping."""
    dur = max(1e-4, manifest.duration)
    p = state_time / dur
    if not attack_momentum and manifest.lunge_speed > 0.0 and manifest.lunge_lo <= p <= manifest.lunge_hi:
        fdir = 1.0 if facing == "R" else -1.0
        new_vx = fdir * manifest.lunge_speed
    else:
        new_vx = vx * manifest.stop_damp
    return new_vx, vy * 0.72


_FALLBACK_PLACEHOLDER_CACHE: dict[tuple[int, int], pygame.Surface] = {}


def _missing_art_placeholder(w: int = 44, h: int = 92) -> pygame.Surface:
    """Explicit visible non-crashing placeholder silhouette if a wrestler atlas is completely missing."""
    key = (w, h)
    surf = _FALLBACK_PLACEHOLDER_CACHE.get(key)
    if surf is None:
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(surf, (24, 28, 38, 220), (8, 22, w - 16, h - 24), border_radius=4)
        pygame.draw.circle(surf, (238, 198, 72, 235), (w // 2, 14), 9)
        pygame.draw.rect(surf, (255, 92, 92, 235), (8, 22, w - 16, h - 24), 2, border_radius=4)
        _FALLBACK_PLACEHOLDER_CACHE[key] = surf
    return surf


def resolve_frame_with_fallback(
    anims: dict,
    anim_key: str,
    facing: str,
    frame_idx: int = 0,
    dyn_angle: int = 0,
    fallback_keys: tuple[str, ...] = ("idle",),
) -> tuple[pygame.Surface, int, str, bool]:
    """Safely resolve (surface, foot_x, resolved_key, used_fallback) with explicit missing-art fallback.

    Never raises KeyError/IndexError even if an optional pose, rotation step, or facing key is absent.
    """
    fac = "R" if facing == "R" else "L"
    alt_fac = "L" if fac == "R" else "R"

    def _pick_from(key: str, idx: int) -> tuple[pygame.Surface, int] | None:
        entry = anims.get(key)
        if not entry:
            return None
        fl = entry.get(fac) or entry.get(alt_fac)
        if not fl:
            return None
        return fl[max(0, min(len(fl) - 1, idx))]

    if dyn_angle % 360 != 0:
        ang = dyn_angle % 360
        for step in (5, 10, 15):
            a_s = (int(round(ang / float(step))) * step) % 360
            if a_s != 0:
                rk = f"{anim_key}:{a_s}"
                got = _pick_from(rk, 0)
                if got is not None:
                    return got[0], got[1], rk, (step != 5)

    got = _pick_from(anim_key, frame_idx)
    if got is not None:
        return got[0], got[1], anim_key, False

    for fb in fallback_keys:
        got = _pick_from(fb, frame_idx)
        if got is not None:
            return got[0], got[1], fb, True

    got = _pick_from("idle", 0)
    if got is not None:
        return got[0], got[1], "idle", True

    ph = _missing_art_placeholder()
    return ph, ph.get_width() // 2, "__missing_placeholder__", True


def audit_wrestler_animation_coverage(solo_anims: dict[str, dict], roster_entries: list[dict] | None = None) -> dict:
    """Audit pose coverage by wrestler, action & direction (R/L), planted-foot stability & fallback usage."""
    wrestler_reports: dict[str, dict] = {}
    missing_core: list[tuple[str, str, str]] = []
    missing_paired: list[tuple[str, str, str]] = []
    max_loco_jitter = 0
    max_pivot_delta = 0

    ids = [e["id"] for e in roster_entries] if roster_entries else sorted(solo_anims.keys())
    for wid in ids:
        ad = solo_anims.get(wid, {})
        action_counts: dict[str, dict[str, int]] = {}
        w_missing_core = []
        w_missing_paired = []
        for key in CORE_POSE_KEYS:
            entry = ad.get(key)
            r_n = len(entry.get("R", [])) if entry else 0
            l_n = len(entry.get("L", [])) if entry else 0
            action_counts[key] = {"R": r_n, "L": l_n}
            if r_n == 0:
                missing_core.append((wid, key, "R"))
                w_missing_core.append(f"{key}:R")
            if l_n == 0:
                missing_core.append((wid, key, "L"))
                w_missing_core.append(f"{key}:L")
        for key in PAIRED_POSE_KEYS:
            entry = ad.get(key)
            r_n = len(entry.get("R", [])) if entry else 0
            l_n = len(entry.get("L", [])) if entry else 0
            if r_n == 0:
                missing_paired.append((wid, key, "R"))
                w_missing_paired.append(f"{key}:R")
            if l_n == 0:
                missing_paired.append((wid, key, "L"))
                w_missing_paired.append(f"{key}:L")

        # Measure locomotion planted-foot height stability (idle / walk / run across both facings)
        loco_hs = [
            fr.get_height()
            for k in ("idle", "walk", "run")
            if k in ad
            for d in ("R", "L")
            for fr, _ in ad[k].get(d, ())
        ]
        loco_jitter = (max(loco_hs) - min(loco_hs)) if loco_hs else 999
        max_loco_jitter = max(max_loco_jitter, loco_jitter)

        # Measure foot-anchor vs center-pivot continuity on idle frame 0
        pivot_delta = 999
        if "idle" in ad and ad["idle"].get("R"):
            fr0, _ = ad["idle"]["R"][0]
            h0 = fr0.get_height()
            half_h = h0 * 0.5
            dy_foot = -h0 + 4
            dy_center = -(h0 // 2) - int(round(half_h)) + 4
            pivot_delta = abs(dy_foot - dy_center)
            max_pivot_delta = max(max_pivot_delta, pivot_delta)

        rotated_keys = sum(1 for k in ad if ":" in k)
        wrestler_reports[wid] = {
            "total_keys": len(ad),
            "dedicated_base_keys": len(ad) - rotated_keys,
            "rotated_angle_keys": rotated_keys,
            "core_covered": len(CORE_POSE_KEYS) - len({x.split(":")[0] for x in w_missing_core}),
            "core_total": len(CORE_POSE_KEYS),
            "paired_covered": len(PAIRED_POSE_KEYS) - len({x.split(":")[0] for x in w_missing_paired}),
            "paired_total": len(PAIRED_POSE_KEYS),
            "missing_core": w_missing_core,
            "missing_paired": w_missing_paired,
            "loco_height_jitter_px": loco_jitter,
            "pivot_delta_px": pivot_delta,
            "action_counts": action_counts,
        }

    return {
        "wrestler_count": len(ids),
        "missing_core_total": len(missing_core),
        "missing_paired_total": len(missing_paired),
        "missing_core": missing_core,
        "missing_paired": missing_paired,
        "max_loco_height_jitter_px": max_loco_jitter,
        "max_pivot_delta_px": max_pivot_delta,
        "by_wrestler": wrestler_reports,
    }
