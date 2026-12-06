"""Unified simulation-side environmental contact & Steel Cage collision resolver.

Replaces asymmetric top/bottom vs. left/right cage checks and eliminates:
  - walking-speed damage on depth walls (isotropic 1:1 normal-speed policy in 3D Exhibition)
  - double damage / double clangs when hitting a steel cage corner diagonally
  - damage farming when holding directional input into the bars
  - double-charging when paired grapple throws (match_manager.py) and boundary clamps overlap
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Optional, Tuple


# --- Unified Steel Cage Thresholds (isotropic SIM3D px/s; PX_PER_IN = 2.75) ---
CAGE_DAMAGE_SPEED_PX_S: float = 275.0        # ~100 in/s: safely above SIM3D walk (~225 px/s), below sprint/whip/knockback
CAGE_FORCED_STATE_SPEED_PX_S: float = 145.0  # rope_run / rope_rebound / fall moving into bars
CAGE_BASE_DAMAGE: float = 4.2                # baseline wall-crash damage (scaled by sim_dmg_scale)
CAGE_THROW_DAMAGE: float = 4.5               # baseline paired-throw-into-cage damage
CAGE_RECOIL_SPEED_PX_S: float = 175.0        # uniform inward bounce speed along impact normal
CAGE_EPISODE_COOLDOWN_S: float = 0.38        # minimum separation time between damaging cage episodes
CAGE_THROW_OWNERSHIP_COOLDOWN_S: float = 0.48
CAGE_SEPARATION_PX: float = 12.0             # distance away from wall that cleanly re-arms next episode
CLASSIC_Y_SPEED_SCALE: float = 1.70          # perspective normalization when free_facing == False


@dataclass(frozen=True)
class EnvironmentImpact:
    """Single authoritative simulation-owned environmental impact event."""
    episode_id: int
    actor_id: int
    surface_id: str
    surface_type: str
    pos: Tuple[float, float, float]
    normal: Tuple[float, float]
    normal_speed: float
    cause: str
    attacker_id: Optional[int]
    damage: float
    damaged: bool
    recoil_vx: float
    recoil_vy: float


# Explicit surface contact policy matrix (used for verification & debug inspection)
SURFACE_MATRIX: Dict[str, Dict[str, object]] = {
    "steel_cage": {
        "blocks": True,
        "damages": True,
        "min_normal_speed_px_s": CAGE_DAMAGE_SPEED_PX_S,
        "forced_state_speed_px_s": CAGE_FORCED_STATE_SPEED_PX_S,
        "base_damage": CAGE_BASE_DAMAGE,
        "throw_damage": CAGE_THROW_DAMAGE,
        "corner_policy": "single_combined_episode",
        "rearm_policy": "cooldown_or_separation",
        "sfx": "cage_clang",
        "exempt_states": ("cage_climb", "cage_top"),
    },
    "rope": {
        "blocks": True,
        "damages": False,
        "min_normal_speed_px_s": 90.0,
        "corner_policy": "turnbuckle_stun_on_run",
        "sfx": "rope",
    },
    "turnbuckle": {
        "blocks": True,
        "damages": True,
        "base_damage": 4.0,
        "triggers_state": "corner_stun",
        "sfx": "corner_crash",
    },
    "ladder": {
        "blocks": True,
        "damages": False,
        "tip_on_fast_contact": True,
        "sfx": "chair_pickup",
    },
    "mat": {
        "blocks": True,
        "damages": False,
        "sfx": "mat",
    },
}


_EPISODE_SEQ: int = 0


def _next_episode_id() -> int:
    global _EPISODE_SEQ
    _EPISODE_SEQ += 1
    return _EPISODE_SEQ


def _actor_clock(actor) -> float:
    return float(getattr(actor, "proto_clock", 0.0) or getattr(actor, "anim_time", 0.0) or 0.0)


def update_cage_rearm(actor, ring) -> None:
    """Re-arm cage contact once the actor has physically separated from all four cage walls."""
    if not getattr(ring, "steel_cage", False):
        return
    min_x, max_x = ring.bounds_at_y(actor.y)
    d_left = float(actor.x) - float(min_x)
    d_right = float(max_x) - float(actor.x)
    d_top = float(actor.y) - float(ring.min_y)
    d_bot = float(ring.max_y) - float(actor.y)
    if min(d_left, d_right, d_top, d_bot) >= CAGE_SEPARATION_PX:
        actor._env_cage_separated = True


def record_throw_cage_impact(
    victim,
    wall: str,
    ring,
    sfx,
    attacker=None,
    now_s: Optional[float] = None,
) -> Optional[EnvironmentImpact]:
    """Authoritative throw-owned cage wall crash.

    Sets the victim's unified cage episode cooldown so `resolve_cage_boundary_impact`
    will NOT double-charge damage, sound, or shake when the throw clamps or ends near the bars.
    """
    t = _actor_clock(victim) if now_s is None else float(now_s)
    cd_until = float(getattr(victim, "_env_cage_cd_until", -99.0))
    if t < cd_until and not getattr(victim, "_env_cage_separated", True):
        return None

    normals = {
        "left": (1.0, 0.0),
        "right": (-1.0, 0.0),
        "top": (0.0, 1.0),
        "bottom": (0.0, -1.0),
    }
    nx, ny = normals.get(str(wall), (0.0, 0.0))
    dmg_scale = float(getattr(victim, "sim_dmg_scale", 1.0))
    dmg = dmg_scale * CAGE_THROW_DAMAGE
    victim.damage = min(100.0, float(victim.damage) + dmg)
    victim.since_hit_timer = 0.0
    victim.cage_hit_event = True
    victim._env_cage_cd_until = t + CAGE_THROW_OWNERSHIP_COOLDOWN_S
    victim._env_cage_separated = False
    ring.trigger_cage_shake(38.0)
    try:
        sfx.play("cage_clang", x=victim.x)
    except Exception:
        pass
    ev = EnvironmentImpact(
        episode_id=_next_episode_id(),
        actor_id=id(victim),
        surface_id=f"cage_{wall}",
        surface_type="steel_cage",
        pos=(float(victim.x), float(victim.y), float(getattr(victim, "z", 0.0))),
        normal=(nx, ny),
        normal_speed=CAGE_DAMAGE_SPEED_PX_S,
        cause="throw",
        attacker_id=id(attacker) if attacker is not None else None,
        damage=dmg,
        damaged=True,
        recoil_vx=nx * 140.0,
        recoil_vy=ny * 140.0,
    )
    victim.last_env_impact = ev
    return ev


def resolve_cage_boundary_impact(
    actor,
    ring,
    sfx,
    *,
    is_inward_dive: bool = False,
    now_s: Optional[float] = None,
) -> Optional[EnvironmentImpact]:
    """Evaluate all four Steel Cage walls together and emit at most ONE impact episode per tick.

    Returns an `EnvironmentImpact` whenever at least one wall is contacted (with `damaged=True`
    only when normal impact speed qualifies and the actor is not inside an active cooldown episode),
    or `None` if no wall was crossed.
    """
    if not getattr(ring, "steel_cage", False):
        return None
    if str(getattr(actor, "state", "")) in ("cage_climb", "cage_top"):
        return None

    t = _actor_clock(actor) if now_s is None else float(now_s)
    vx = float(getattr(actor, "vx", 0.0))
    vy = float(getattr(actor, "vy", 0.0))
    free = bool(getattr(actor, "free_facing", False))
    y_scale = 1.0 if free else CLASSIC_Y_SPEED_SCALE

    hit_walls = []
    nx_sum, ny_sum = 0.0, 0.0

    # Check Y walls (top / bottom)
    if actor.y < ring.min_y and not (is_inward_dive and vy > 0.0):
        actor.y = ring.min_y
        hit_walls.append("top")
        ny_sum += 1.0
    elif actor.y > ring.max_y and not (is_inward_dive and vy < 0.0):
        actor.y = ring.max_y
        hit_walls.append("bottom")
        ny_sum -= 1.0

    # Check X walls (left / right) using post-Y-clamp ring bounds
    min_x, max_x = ring.bounds_at_y(actor.y)
    if actor.x < min_x and not (is_inward_dive and vx > 0.0):
        actor.x = min_x
        hit_walls.append("left")
        nx_sum += 1.0
    elif actor.x > max_x and not (is_inward_dive and vx < 0.0):
        actor.x = max_x
        hit_walls.append("right")
        nx_sum -= 1.0

    if not hit_walls:
        update_cage_rearm(actor, ring)
        return None

    # Combine simultaneous corner contacts into ONE unit inward normal!
    nmag = math.hypot(nx_sum, ny_sum) or 1.0
    nx, ny = nx_sum / nmag, ny_sum / nmag
    surface_id = "cage_corner" if len(hit_walls) >= 2 else f"cage_{hit_walls[0]}"

    # Project velocity onto inward normal (strictly positive when moving INTO the cage; 0 when sliding tangentially!)
    eff_vy = vy * y_scale
    v_normal = -(vx * nx + eff_vy * ny)

    st = str(getattr(actor, "state", ""))
    is_forced = st in ("rope_run", "rope_rebound", "fall")
    if st in ("rope_run", "rope_rebound"):
        cause = "whip" if getattr(actor, "whip_from", None) is not None else "run"
    elif st == "fall":
        cause = "fall"
    elif st == "hit":
        cause = "knockback"
    else:
        cause = "walk"

    threshold = CAGE_FORCED_STATE_SPEED_PX_S if is_forced else CAGE_DAMAGE_SPEED_PX_S
    cd_until = float(getattr(actor, "_env_cage_cd_until", -99.0))
    separated = bool(getattr(actor, "_env_cage_separated", True))
    can_damage = (v_normal >= threshold) and (t >= cd_until or (separated and v_normal >= CAGE_DAMAGE_SPEED_PX_S))

    if can_damage:
        dmg_scale = float(getattr(actor, "sim_dmg_scale", 1.0))
        dmg = dmg_scale * CAGE_BASE_DAMAGE
        actor.damage = min(100.0, float(actor.damage) + dmg)
        actor.since_hit_timer = 0.0
        actor.cage_hit_event = True
        actor._env_cage_cd_until = t + CAGE_EPISODE_COOLDOWN_S
        actor._env_cage_separated = False
        ring.trigger_cage_shake(34.0)
        try:
            sfx.play("cage_clang", x=actor.x)
        except Exception:
            pass

        # Uniform directional bounce along combined inward normal, damping tangential slide cleanly
        tx, ty = -ny, nx
        v_tan = vx * tx + vy * ty
        recoil_vx = nx * CAGE_RECOIL_SPEED_PX_S + tx * (v_tan * 0.35)
        recoil_vy = (ny * (CAGE_RECOIL_SPEED_PX_S / y_scale)) + ty * (v_tan * 0.35)
        actor.vx = recoil_vx
        actor.vy = recoil_vy
        if st in ("rope_run", "rope_rebound") or (actor.is_standing() and st != "fall"):
            actor.start_state("hit")
        ev = EnvironmentImpact(
            episode_id=_next_episode_id(),
            actor_id=id(actor),
            surface_id=surface_id,
            surface_type="steel_cage",
            pos=(float(actor.x), float(actor.y), float(getattr(actor, "z", 0.0))),
            normal=(nx, ny),
            normal_speed=v_normal,
            cause=cause,
            attacker_id=id(getattr(actor, "struck_by", None)) if getattr(actor, "struck_by", None) is not None else None,
            damage=dmg,
            damaged=True,
            recoil_vx=recoil_vx,
            recoil_vy=recoil_vy,
        )
        actor.last_env_impact = ev
        return ev

    # Safe low-speed / tangential / cooldown contact: stop outward component without damage or spam!
    if "left" in hit_walls and actor.vx < 0.0:
        actor.vx = 0.0
    if "right" in hit_walls and actor.vx > 0.0:
        actor.vx = 0.0
    if "top" in hit_walls and actor.vy < 0.0:
        actor.vy = 0.0
    if "bottom" in hit_walls and actor.vy > 0.0:
        actor.vy = 0.0
    ev = EnvironmentImpact(
        episode_id=_next_episode_id(),
        actor_id=id(actor),
        surface_id=surface_id,
        surface_type="steel_cage",
        pos=(float(actor.x), float(actor.y), float(getattr(actor, "z", 0.0))),
        normal=(nx, ny),
        normal_speed=max(0.0, v_normal),
        cause=cause,
        attacker_id=None,
        damage=0.0,
        damaged=False,
        recoil_vx=float(actor.vx),
        recoil_vy=float(actor.vy),
    )
    actor.last_env_impact = ev
    return ev


def format_env_debug_lines(actor, ring) -> list[str]:
    """Read-only debug lines for environmental bounds, normal speed & last episode."""
    min_x, max_x = ring.bounds_at_y(actor.y)
    d_wall = min(actor.x - min_x, max_x - actor.x, actor.y - ring.min_y, ring.max_y - actor.y)
    ev: Optional[EnvironmentImpact] = getattr(actor, "last_env_impact", None)
    ev_str = f"#{ev.episode_id} {ev.surface_id} vn={ev.normal_speed:.0f} dmg={ev.damage:.1f}" if ev else "none"
    return [
        f"ENV: cage={bool(getattr(ring, 'steel_cage', False))} d_wall={d_wall:.1f}px v=({actor.vx:.0f},{actor.vy:.0f})",
        f"LAST_IMPACT: {ev_str}",
    ]
