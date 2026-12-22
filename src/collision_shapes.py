"""Phase 2: World-Space Geometry, Pose-Anchored Hit/Hurt/Push/Interaction Shapes,
Continuous 3D Swept Overlap (CCD), Collision Layer Rules & Live 32-Bit Debug Overlay."""

from __future__ import annotations

from dataclasses import dataclass
import math
import pygame

from combat_rules import (
    KICK_RUNNING_DUR,
    KICK_STAND_DUR,
    PUNCH_DUR_BY_STEP,
    PUNCH_RUNNING_DUR,
    STOMP_DUR,
)

# =============================================================================
#  1. WORLD-SPACE <-> 32-BIT FRAMEBUFFER (640x360) PROJECTION CONTRACT
# =============================================================================

WORLD_W: float = 1280.0
WORLD_H: float = 720.0
FB32_SCALE: float = 0.5


def world_to_fb32(x: float, y: float, z: float = 0.0, mat_oy: float = 0.0) -> tuple[int, int]:
    """Convert authoritative world-space (x, depth y, elevation z) to 640x360 framebuffer pixels."""
    return int(round(x * FB32_SCALE)), int(round((y + mat_oy - z) * FB32_SCALE))


# =============================================================================
#  2. COLLISION LAYERS & EXPLICIT INTERACTION RULES
# =============================================================================

BUSY_STATES: frozenset[str] = frozenset({
    "grapple",
    "paired",
    "throw_atk",
    "throw_vic",
    "pull_atk",
    "pull_vic",
    "pin_atk",
    "pin_vic",
    "sub_atk",
    "sub_vic",
})

CLIMBING_STATES: frozenset[str] = frozenset({
    "cage_climb",
    "cage_top",
    "ladder_climb",
    "ladder_top",
    "top_rope",
})

BREAKABLE_BUSY_STATES: frozenset[str] = frozenset({
    "pin_atk",
    "sub_atk",
    "grapple",
    "pull_atk",
})


def get_collision_layer(actor, match=None) -> str:
    """Classify an actor into a single explicit collision layer."""
    if getattr(actor, "role", "active") != "active":
        return "inactive"
    if match is not None and match.is_busy(actor):
        return "busy_interaction"
    st = getattr(actor, "state", "idle")
    if st in BUSY_STATES:
        return "busy_interaction"
    if st in CLIMBING_STATES:
        return "climbing"
    if getattr(actor, "ring_zone", "ring") in ("apron_l", "apron_r"):
        return "apron"
    if st in ("fall", "dive"):
        return "airborne"
    if st in ("down", "down_roll", "getup"):
        return "downed"
    if st in ("rope_run", "rope_rebound"):
        return "running"
    return "free_standing"


def can_push_collide(layer_a: str, layer_b: str) -> bool:
    """Explicit pushbox layer matrix: standing actors push standing actors, never busy/airborne/climbing."""
    return layer_a == "free_standing" and layer_b == "free_standing"


def can_interrupt_busy(attacker_layer: str, defender_state: str, allow_busy_breakup: bool) -> bool:
    """Third-party breakup is intentional via active strike/stomp/dive against breakable busy actors."""
    if not allow_busy_breakup:
        return False
    if attacker_layer not in ("free_standing", "running", "airborne"):
        return False
    return defender_state in BREAKABLE_BUSY_STATES


# =============================================================================
#  3. AUTHORED LOCAL / WORLD 3D BOXES & EXACT CONTINUOUS SWEPT CCD
# =============================================================================

@dataclass(frozen=True)
class Box3D:
    """Axis-aligned 3D world-space bounding box (X horizontal, Y depth lane, Z height)."""
    x0: float
    x1: float
    y0: float
    y1: float
    z0: float
    z1: float
    kind: str = "box"
    label: str = ""
    invulnerable: bool = False

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) * 0.5

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) * 0.5

    @property
    def cz(self) -> float:
        return (self.z0 + self.z1) * 0.5


def _free_fwd(actor) -> tuple[float, float] | None:
    """Facing vector for free-facing (3D sim style) actors; None keeps the classic L/R mirror."""
    if getattr(actor, "free_facing", False):
        return actor.forward()
    return None


@dataclass(frozen=True)
class LocalBox:
    """Facing-mirrored local box authored relative to actor root (foot origin)."""
    front_lo: float
    front_hi: float
    depth_half: float
    z_lo: float
    z_hi: float
    kind: str
    label: str = ""

    def to_world(self, ox: float, oy: float, oz: float, facing: str, invulnerable: bool = False,
                 fwd: tuple[float, float] | None = None) -> Box3D:
        """Mirror symmetrically across facing 'R' (+1) and 'L' (-1).

        fwd (free-facing 3D sim style): the box is authored along the unit facing vector instead;
        the result is the axis-aligned bounds of that rotated box (exact for axis-aligned facing)."""
        if fwd is not None:
            fx, fy = fwd
            lo, hi, dh = self.front_lo, self.front_hi, self.depth_half
            cx = ox + fx * (lo + hi) * 0.5
            cy = oy + fy * (lo + hi) * 0.5
            hl = (hi - lo) * 0.5
            ex = abs(fx) * hl + abs(fy) * dh
            ey = abs(fy) * hl + abs(fx) * dh
            return Box3D(x0=cx - ex, x1=cx + ex, y0=cy - ey, y1=cy + ey,
                         z0=max(0.0, oz + self.z_lo), z1=max(0.0, oz + self.z_hi),
                         kind=self.kind, label=self.label, invulnerable=invulnerable)
        if facing == "R":
            x0 = ox + self.front_lo
            x1 = ox + self.front_hi
        else:
            x0 = ox - self.front_hi
            x1 = ox - self.front_lo
        return Box3D(
            x0=min(x0, x1),
            x1=max(x0, x1),
            y0=oy - self.depth_half,
            y1=oy + self.depth_half,
            z0=max(0.0, oz + self.z_lo),
            z1=max(0.0, oz + self.z_hi),
            kind=self.kind,
            label=self.label,
            invulnerable=invulnerable,
        )


def box3d_overlaps(a: Box3D, b: Box3D) -> bool:
    """Exact static closed-interval 3D overlap test."""
    return (
        a.x0 <= b.x1 and b.x0 <= a.x1
        and a.y0 <= b.y1 and b.y0 <= a.y1
        and a.z0 <= b.z1 and b.z0 <= a.z1
    )


def swept_box3d_overlap(a0: Box3D, a1: Box3D, b0: Box3D, b1: Box3D) -> tuple[bool, float]:
    """Exact continuous 3D swept overlap test for linearly moving Box3Ds over t in [0.0, 1.0].

    Solves the 6 linear separation inequalities `p + q * t <= 0` across X, Y, Z.
    Symmetric under swapping A <-> B, handles fast crossing through narrow depth/height bands
    with ZERO tunneling, and returns (collided, earliest_toi in [0.0, 1.0]).
    """
    t_enter = 0.0
    t_exit = 1.0
    eps = 1e-9

    ineqs = (
        (a0.x0 - b0.x1, (a1.x0 - a0.x0) - (b1.x1 - b0.x1)),
        (b0.x0 - a0.x1, (b1.x0 - b0.x0) - (a1.x1 - a0.x1)),
        (a0.y0 - b0.y1, (a1.y0 - a0.y0) - (b1.y1 - b0.y1)),
        (b0.y0 - a0.y1, (b1.y0 - b0.y0) - (a1.y1 - a0.y1)),
        (a0.z0 - b0.z1, (a1.z0 - a0.z0) - (b1.z1 - b0.z1)),
        (b0.z0 - a0.z1, (b1.z0 - b0.z0) - (a1.z1 - a0.z1)),
    )
    for p, q in ineqs:
        if abs(q) <= eps:
            if p > eps:
                return False, 1.0
        elif q > 0.0:
            # p + q*t <= 0  =>  t <= -p / q
            t_exit = min(t_exit, -p / q)
        else:
            # q < 0: p + q*t <= 0  =>  t >= -p / q
            t_enter = max(t_enter, -p / q)
        if t_enter > t_exit + eps:
            return False, 1.0

    t_hit = max(0.0, min(1.0, t_enter))
    return True, t_hit


# =============================================================================
#  4. POSE-TIED PUSHBOX, HURTBOX, STRIKE HITBOX & INTERACTION ZONES
# =============================================================================

def get_pushbox(actor, pos_xyz: tuple[float, float, float] | None = None) -> Box3D:
    """Footprint pushbox used for solid body-to-body separation (separate from hurtbox & strike reach)."""
    ox, oy, oz = pos_xyz if pos_xyz is not None else (actor.x, actor.y, actor.z)
    if actor.state in ("down", "down_roll", "getup", "pin_vic", "sub_vic"):
        lb = LocalBox(-34.0, 34.0, 14.0, 0.0, 34.0, kind="push", label="down_push")
    else:
        lb = LocalBox(-actor.body_rx, actor.body_rx, actor.body_ry, 0.0, 110.0 * actor.standing_h, kind="push", label="stand_push")
    return lb.to_world(ox, oy, oz, actor.facing, fwd=_free_fwd(actor))


def get_hurtbox(actor, pos_xyz: tuple[float, float, float] | None = None) -> Box3D:
    """State-specific 3D hurtbox tied to wrestler pose, build, facing, and elevation."""
    ox, oy, oz = pos_xyz if pos_xyz is not None else (actor.x, actor.y, actor.z)
    st = actor.state
    invuln = bool(getattr(actor, "wakeup_guard", 0.0) > (0.40 if getattr(actor, "free_facing", False) else 0.0))
    if st in ("down", "down_roll", "pin_vic", "sub_vic"):
        # RR 0x050/0x052 Downed Roll Dodge grants brief mid-roll evasion frames!
        if st == "down_roll" and 0.04 <= getattr(actor, "state_time", 0.0) <= 0.24:
            invuln = True
        lb = LocalBox(-40.0, 40.0, 18.0, 0.0, 36.0, kind="hurt", label="down_hurt")
    elif st in ("fall", "dive"):
        lb = LocalBox(-32.0, 32.0, 16.0, 0.0, 68.0, kind="hurt", label="air_hurt")
    elif st in ("punch", "kick", "stomp", "elbow_drop", "knee_drop", "leg_drop", "fist_drop"):
        # Slightly extended forward vulnerability during active swings (whiff-punishable!)
        lb = LocalBox(-actor.body_rx, actor.body_rx + 5.0, actor.body_ry + 4.0, 0.0, 164.0 * actor.standing_h, kind="hurt", label="atk_hurt")
    else:
        lb = LocalBox(-actor.body_rx, actor.body_rx, actor.body_ry + 4.0, 0.0, 164.0 * actor.standing_h, kind="hurt", label="stand_hurt")
    return lb.to_world(ox, oy, oz, actor.facing, invulnerable=invuln, fwd=_free_fwd(actor))


def strike_interval_info(actor) -> tuple[float, float, float, float]:
    """Return (base_duration, p_now, p_lo, p_hi) directly from the unified Phase 4 ActionManifest."""
    from anim_manifest import strike_window_from_manifest

    return strike_window_from_manifest(actor)


def strike_active_in_interval(actor, prev_state_time: float | None = None) -> bool:
    """True if the strike's active window [p_lo, p_hi] overlaps the current tick interval."""
    if actor.state == "dive":
        prev_z = getattr(actor, "prev_z", actor.z)
        return min(actor.z, prev_z) <= 64.0
    dur, p_now, p_lo, p_hi = strike_interval_info(actor)
    if p_lo > p_hi:
        return False
    if prev_state_time is None or prev_state_time > actor.state_time:
        return p_lo <= p_now <= p_hi
    p_prev = prev_state_time / dur
    return p_prev <= p_hi and p_now >= p_lo


def get_strike_hitbox_spec(actor) -> tuple[LocalBox | None, bool, bool, int]:
    """Return (LocalBox, heavy, is_sweep, priority_tier) for the attacker's current strike state.

    Priority tiers (used by symmetric simultaneous exchange rules):
      3 = Weapon (chair/ladder) or Airborne Dive
      2 = Running Momentum Strike (Clothesline / Dropkick)
      1 = Heavy Standing Strike (Kick / Combo Finisher Haymaker)
      0 = Light Standing Strike (Jab / Cross / Stomp)
    """
    st = actor.state
    sh = actor.standing_h
    if st == "dive":
        lb = LocalBox(-46.0 * sh, 64.0 * sh, 28.0, -22.0, 85.0, kind="hit", label="dive")
        return lb, True, True, 3
    if st == "stomp":
        lb = LocalBox(-10.0, 62.0 * sh, 22.0, 0.0, 42.0, kind="hit", label="stomp")
        return lb, False, False, 0
    if st == "elbow_drop":
        lb = LocalBox(-22.0, 74.0 * sh, 26.0, -10.0, 52.0, kind="hit", label="elbow_drop")
        return lb, True, False, 1
    if st == "knee_drop":
        lb = LocalBox(-14.0, 66.0 * sh, 24.0, -6.0, 46.0, kind="hit", label="knee_drop")
        return lb, False, False, 1
    if st == "leg_drop":
        lb = LocalBox(-20.0, 74.0 * sh, 26.0, -10.0, 50.0, kind="hit", label="leg_drop")
        return lb, True, False, 1
    if st == "fist_drop":
        lb = LocalBox(-16.0, 68.0 * sh, 24.0, -6.0, 46.0, kind="hit", label="fist_drop")
        return lb, False, False, 1
    if st == "punch":
        if actor.has_ladder:
            return LocalBox(-14.0, 122.0 * sh, 24.0, 52.0 * sh, 114.0 * sh, kind="hit", label="ladder_bash"), True, True, 3
        if actor.has_chair or getattr(actor, "weapon_kind", ""):
            wk = getattr(actor, "weapon_kind", "") or "chair"
            reach_w = 104.0 * sh if wk == "kendo_stick" else 98.0 * sh
            lbl_w = "kendo_strike" if wk == "kendo_stick" else ("bell_shot" if wk == "bell_hammer" else "chair_shot")
            return LocalBox(-12.0, reach_w, 19.0, 52.0 * sh, 114.0 * sh, kind="hit", label=lbl_w), True, True, 3
        if actor.attack_momentum:
            return LocalBox(-12.0, 112.0 * sh, 19.0, 54.0 * sh, 114.0 * sh, kind="hit", label="clothesline"), True, True, 2
        heavy = (actor.combo_step == 2)
        reach = 96.0 * sh if heavy else 88.0 * sh
        lbl = "haymaker" if heavy else ("cross" if actor.combo_step == 1 else "jab")
        return LocalBox(-8.0, reach, 15.0, 58.0 * sh, 114.0 * sh, kind="hit", label=lbl), heavy, False, (1 if heavy else 0)
    if st == "kick":
        if actor.attack_momentum:
            return LocalBox(-10.0, 118.0 * sh, 19.0, 16.0 * sh, 114.0 * sh, kind="hit", label="dropkick"), True, True, 2
        return LocalBox(-6.0, 102.0 * sh, 16.0, 36.0 * sh, 114.0 * sh, kind="hit", label="big_boot"), True, False, 1
    return None, False, False, 0


def get_active_strike_hitbox(
    actor,
    pos_xyz: tuple[float, float, float] | None = None,
    prev_state_time: float | None = None,
) -> tuple[Box3D | None, bool, bool, int]:
    """Return world-space Box3D only if the strike is active during the current interval."""
    if not strike_active_in_interval(actor, prev_state_time=prev_state_time):
        return None, False, False, 0
    lb, heavy, is_sweep, prio = get_strike_hitbox_spec(actor)
    if lb is None:
        return None, False, False, 0
    ox, oy, oz = pos_xyz if pos_xyz is not None else (actor.x, actor.y, actor.z)
    return lb.to_world(ox, oy, oz, actor.facing, fwd=_free_fwd(actor)), heavy, is_sweep, prio


def get_grapple_zones(actor) -> tuple[Box3D, Box3D]:
    """Return separate (direct_grab_box, bounded_approach_box) in world coordinates.

    Calibrated to Genesis lane discipline (~12-14% ring depth = ~30-34px center-to-center
    with standing hurtbox) while distinguishing direct chest grab from bounded step-in approach.
    """
    sh = actor.standing_h
    grab_lb = LocalBox(-14.0, 84.0 * sh, 15.0, 10.0, 104.0 * sh, kind="grapple_grab", label="grab")
    approach_lb = LocalBox(-14.0, 114.0 * sh, 18.0, 10.0, 104.0 * sh, kind="grapple_approach", label="approach")
    return (
        grab_lb.to_world(actor.x, actor.y, actor.z, actor.facing, fwd=_free_fwd(actor)),
        approach_lb.to_world(actor.x, actor.y, actor.z, actor.facing, fwd=_free_fwd(actor)),
    )


def evaluate_grapple_contact(initiator, other) -> tuple[bool, bool]:
    """Evaluate grapple eligibility strictly from authored grab/approach boxes vs defender hurtbox.

    Returns (eligible, used_approach_assist).
    """
    if initiator.outside_ring != other.outside_ring:
        return False, False
    if getattr(initiator, "ring_zone", "ring") != getattr(other, "ring_zone", "ring"):
        return False, False
    vic_hurt = get_hurtbox(other)
    # Test using facing toward opponent when trying explicit grapple so neutral standing grab works either side
    face_to_other = "R" if other.x >= initiator.x else "L"
    fwd_other = None
    if getattr(initiator, "free_facing", False):
        ddx, ddy = other.x - initiator.x, other.y - initiator.y
        dd = math.hypot(ddx, ddy)
        fwd_other = (ddx / dd, ddy / dd) if dd > 1e-6 else initiator.forward()
    sh = initiator.standing_h
    grab_box = LocalBox(-14.0, 84.0 * sh, 15.0, 10.0, 104.0 * sh, kind="grapple_grab").to_world(
        initiator.x, initiator.y, initiator.z, face_to_other, fwd=fwd_other
    )
    if box3d_overlaps(grab_box, vic_hurt):
        return True, False
    approach_box = LocalBox(-14.0, 114.0 * sh, 18.0, 10.0, 104.0 * sh, kind="grapple_approach").to_world(
        initiator.x, initiator.y, initiator.z, face_to_other, fwd=fwd_other
    )
    if box3d_overlaps(approach_box, vic_hurt):
        return True, True
    return False, False


def get_ground_interaction_zone(actor) -> Box3D:
    """Authored world-space interaction zone for Hair Pull-Up, Stomp, Pin & Chokehold vs downed foe."""
    lb = LocalBox(-44.0, 68.0, 22.0, 0.0, 42.0, kind="ground_zone", label="ground")
    return lb.to_world(actor.x, actor.y, actor.z, actor.facing, fwd=_free_fwd(actor))


def check_ground_interaction_overlap(actor, other) -> bool:
    """Authoritative shape test for `near_downed` so ground prompts agree 100% with debug zones."""
    if other is None or other.team_id == actor.team_id or other.role != "active":
        return False
    if actor.outside_ring != other.outside_ring or other.state != "down":
        return False
    if actor.state not in ("idle", "walk", "run", "block"):
        return False
    return box3d_overlaps(get_ground_interaction_zone(actor), get_hurtbox(other))


# =============================================================================
#  5. ENVIRONMENTAL TRIGGER GEOMETRY (RING, CORNERS, ROPES, TABLE, CHAIR, LADDER)
# =============================================================================

def get_environmental_triggers(ring, ladder=None) -> dict:
    """Expose explicit world-space ring/corner/table/chair/ladder trigger geometry."""
    tl_x, tr_x = ring.bounds_at_y(ring.min_y)
    bl_x, br_x = ring.bounds_at_y(ring.max_y)
    from ring import MAT_BL, MAT_BR, MAT_TL, MAT_TR, TABLE_RECT
    corners = [
        ("TL", MAT_TL[0] + 24.0, MAT_TL[1] + 24.0, 78.0),
        ("TR", MAT_TR[0] - 24.0, MAT_TR[1] + 24.0, 78.0),
        ("BL", MAT_BL[0] + 34.0, MAT_BL[1] - 20.0, 78.0),
        ("BR", MAT_BR[0] - 34.0, MAT_BR[1] - 20.0, 78.0),
    ]
    out = {
        "ring_poly": [(tl_x, ring.min_y), (tr_x, ring.min_y), (br_x, ring.max_y), (bl_x, ring.max_y)],
        "corners": corners,
        "table_rect": None if ring.table_broken else TABLE_RECT.inflate(70, 50),
        "chair_pos": ring.chair_pos if ring.chair_available else None,
        "ladder_base": (ladder.x, ladder.y, 22.0, 10.0) if (ladder is not None and ladder.state == "standing") else None,
    }
    return out


# =============================================================================
#  6. LIVE 32-BIT DEBUG SHAPE OVERLAY (TOGGLED VIA F1)
# =============================================================================

def _draw_box3d_32(
    surf: pygame.Surface,
    box: Box3D,
    color: tuple[int, int, int],
    mat_oy: float = 0.0,
    fill_alpha: int = 0,
    width: int = 1,
    ground_only: bool = False,
) -> None:
    """Project a world-space Box3D cleanly onto the 640x360 arcade framebuffer."""
    gx0, gy0 = world_to_fb32(box.x0, box.y0, 0.0, mat_oy)
    gx1, gy1 = world_to_fb32(box.x1, box.y1, 0.0, mat_oy)
    gw = max(2, gx1 - gx0)
    gh = max(2, gy1 - gy0)
    if ground_only:
        pygame.draw.ellipse(surf, color, (gx0, gy0, gw, gh), width)
        return

    # Vertical silhouette rect anchored at mid depth lane `box.cy`, elevated by [z0..z1]
    sx0, sy_top = world_to_fb32(box.x0, box.cy, box.z1, mat_oy)
    sx1, sy_bot = world_to_fb32(box.x1, box.cy, box.z0, mat_oy)
    rw = max(2, sx1 - sx0)
    rh = max(2, sy_bot - sy_top)
    if fill_alpha > 0:
        tmp = pygame.Surface((rw, rh), pygame.SRCALPHA)
        tmp.fill((*color, fill_alpha))
        surf.blit(tmp, (sx0, sy_top))
    pygame.draw.rect(surf, color, (sx0, sy_top, rw, rh), width)
    # Depth-lane footprint bar along floor plane so depth alignment is unmistakable!
    pygame.draw.rect(surf, color, (gx0, gy0, gw, gh), 1)


def draw_collision_debug_32(fb32: pygame.Surface, sim) -> None:
    """Draw all authoritative collision shapes, origins, active hitboxes, triggers & target lines on fb32."""
    mat_oy = sim.ring.mat_bounce
    trig = get_environmental_triggers(sim.ring, sim.ladder if sim.match_mode == "LADDER" else None)

    # 1. Ring boundary & corner triggers (subtle teal)
    poly32 = [world_to_fb32(px, py, 0.0, mat_oy) for px, py in trig["ring_poly"]]
    pygame.draw.polygon(fb32, (48, 178, 178), poly32, 1)
    for _, cx, cy, rad in trig["corners"]:
        scx, scy = world_to_fb32(cx, cy, 0.0, mat_oy)
        pygame.draw.circle(fb32, (48, 162, 178), (scx, scy), int(rad * 0.25), 1)
    if trig["table_rect"] is not None:
        tr = trig["table_rect"]
        pygame.draw.rect(fb32, (238, 164, 62), (int(tr.x * 0.5), int(tr.y * 0.5), int(tr.w * 0.5), int(tr.h * 0.5)), 1)
    if trig["ladder_base"] is not None:
        lx, ly, lrx, lry = trig["ladder_base"]
        lsx, lsy = world_to_fb32(lx, ly, 0.0, mat_oy)
        pygame.draw.ellipse(fb32, (186, 128, 255), (lsx - int(lrx * 0.5), lsy - int(lry * 0.5), int(lrx), int(lry)), 1)

    # 2. Interaction exclusion shells (purple) + shared paired-move root & authored grip attachment (cyan)
    from move_engine import evaluate_move_grip_world

    for it in sim.match.interactions:
        if it.done:
            continue
        srx = 64.0 if it.kind == "grapple" else 54.0
        sry = 24.0
        parts = it.participants()
        is_out = all(w.outside_ring for w in parts) if parts else False
        oy_it = 0.0 if is_out else mat_oy
        ix, iy = world_to_fb32(it.anchor_x, it.anchor_y, 0.0, oy_it)
        pygame.draw.ellipse(fb32, (186, 112, 255), (ix - int(srx * 0.5), iy - int(sry * 0.5), int(srx), int(sry)), 1)
        # Shared paired-move root diamond
        pygame.draw.polygon(fb32, (86, 232, 255), [(ix, iy - 4), (ix + 4, iy), (ix, iy + 4), (ix - 4, iy)], 1)
        # Authored hand/shoulder/hip grip attachment crosshair when active
        last_mf = getattr(it, "last_move_frame", None)
        atk_w = it.winner if it.winner is not None else it.actor
        if last_mf is not None and atk_w is not None and last_mf.grip != "none":
            gw = evaluate_move_grip_world(it.anchor_x, it.anchor_y, atk_w.facing, last_mf)
            if gw is not None:
                gx, gy = world_to_fb32(gw[0], gw[1], gw[2], oy_it)
                pygame.draw.circle(fb32, (72, 244, 255), (gx, gy), 4, 1)
                pygame.draw.line(fb32, (72, 244, 255), (gx - 5, gy), (gx + 5, gy), 1)
                pygame.draw.line(fb32, (72, 244, 255), (gx, gy - 5), (gx, gy + 5), 1)

    # 3. Referee origin & pushbox
    if sim.ref is not None:
        rx, ry = world_to_fb32(sim.ref.x, sim.ref.y, 0.0, mat_oy)
        pygame.draw.ellipse(fb32, (190, 198, 214), (rx - 12, ry - 7, 24, 14), 1)
        pygame.draw.line(fb32, (255, 255, 255), (rx - 3, ry), (rx + 3, ry), 1)
        pygame.draw.line(fb32, (255, 255, 255), (rx, ry - 3), (rx, ry + 3), 1)

    # 4. Wrestlers: Pushbox (Yellow), Hurtbox (Green/Cyan/Orange), Grapple Zone (Magenta), Active Hitbox (Red), Origin (+)
    for w in sim.wrestlers:
        if w.role != "active":
            continue
        oy = 0.0 if w.outside_ring else mat_oy
        push_b = get_pushbox(w)
        _draw_box3d_32(fb32, push_b, (255, 224, 64), mat_oy=oy, ground_only=True, width=1)

        hurt_b = get_hurtbox(w)
        if hurt_b.invulnerable or w.state == "block":
            h_col = (96, 212, 255)
        elif w.state in ("down", "pin_vic", "sub_vic"):
            h_col = (255, 168, 72)
        else:
            h_col = (72, 232, 128)
        _draw_box3d_32(fb32, hurt_b, h_col, mat_oy=oy, fill_alpha=24, width=1)

        # Show P1 direct grab zone in magenta when standing free
        if w.control == "P1" and w.can_act() and not sim.match.is_busy(w):
            grab_b, _ = get_grapple_zones(w)
            _draw_box3d_32(fb32, grab_b, (232, 86, 224), mat_oy=oy, ground_only=True, width=1)

        # Active strike hitbox (bright red, ONLY when in active frame window!)
        prev_st = getattr(w, "prev_state_time", None)
        hit_b, _, _, _ = get_active_strike_hitbox(w, prev_state_time=prev_st)
        if hit_b is not None:
            _draw_box3d_32(fb32, hit_b, (255, 58, 58), mat_oy=oy, fill_alpha=68, width=2)

        # Foot/root origin crosshair (+)
        ox32, oy32 = world_to_fb32(w.x, w.y, 0.0, oy)
        pygame.draw.line(fb32, (255, 255, 255), (ox32 - 4, oy32), (ox32 + 4, oy32), 1)
        pygame.draw.line(fb32, (255, 255, 255), (ox32, oy32 - 4), (ox32, oy32 + 4), 1)

    # 5. Chosen target line from P1 to P1.target
    p1 = next((w for w in sim.wrestlers if w.control == "P1" and w.role == "active"), None)
    if p1 is not None and p1.target is not None and p1.target.role == "active":
        p1_xy = world_to_fb32(p1.x, p1.y, 0.0, 0.0 if p1.outside_ring else mat_oy)
        tg_xy = world_to_fb32(p1.target.x, p1.target.y, 0.0, 0.0 if p1.target.outside_ring else mat_oy)
        t_col = (255, 76, 76) if getattr(p1, "manual_target_lock", False) else (255, 224, 96)
        pygame.draw.line(fb32, t_col, p1_xy, tg_xy, 1)
        pygame.draw.circle(fb32, t_col, tg_xy, 4, 1)
