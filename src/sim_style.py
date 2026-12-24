"""Match "sim styles": the Classic arcade game and the 3D sim style (METHODICAL_GRAPPLE_3D_PLAN.md).

CLASSIC  - the original game: trapezoid screen-space ring, left/right facing, arcade pace.
SIM3D    - the 3D game: a true square ring on an isotropic ground plane (same px per inch on both
           axes), continuous facing in any direction, slower deliberate pace.

Sim units stay "world px" so every existing rule keeps its tuning. In SIM3D the ring is centred on
(CENTER_X, CENTER_Y) at PX_PER_IN pixels per inch, matching render3d.ring_spec in inches:
    inches_x =  (x - CENTER_X) / PX_PER_IN
    inches_y = -(y - CENTER_Y) / PX_PER_IN     (sim +y points toward the camera = 3D -y)
"""
from __future__ import annotations

import math

from ring import WrestlingRing
from render3d import ring_spec as RS

CLASSIC = "classic"
SIM3D = "sim3d"

CENTER_X = 640.0
CENTER_Y = 360.0
PX_PER_IN = 2.75

ROPE_HALF = RS.RING_HALF * PX_PER_IN                 # 330 px: rope line, centre to side
WALK_MARGIN = 30.0                                   # body clearance inside the ropes
APRON_HALF = RS.APRON_HALF * PX_PER_IN               # outer edge of the apron
FLOOR_HALF = (RS.BARRICADE_DIST - 8.0) * PX_PER_IN   # walkable ringside floor, inside the barricade

# Pace (SIM3D): grounded human walk cadence (~54.5 in/s -> ~1.3 cyc/s), explosive rope runs, crisp 3-5 min bouts.
SIM3D_WALK_SPEED = 150.0          # px/s on both axes (~54.5 in/s = confident human pro-wrestling ring walk)
SIM3D_ROPE_SPEED_MULT = 0.84      # crisp rope run & sprint charge (~173 in/s explosive burst)
SIM3D_TURN_RATE = math.radians(480.0)
SIM3D_ACCEL_RATE = 22.0           # 1/s frame-rate-independent walk acceleration (1 - exp(-dt * rate))
SIM3D_BRAKE_TAU = 0.075           # s: ordinary walk braking exp(-dt/tau) (~0.17s / ~5.2 in stop across 30/60/120Hz)
SIM3D_BLOCK_BRAKE_TAU = 0.032     # s: fast combat guard plant exp(-dt/tau) (~0.07s stop)
SIM3D_STOP_SNAP_VEL = 22.0        # px/s (~8.0 in/s) clean idle settle threshold after braking
SIM3D_TIME_SCALE = 1.15          # SIM 3D pace: the match clock runs 15% faster than real time
SIM3D_RUMBLE_DAMAGE_MULT = 0.95  # Royal Rumble entrants (snappy damage build for eliminations)
SIM3D_DAMAGE_MULT = 0.48          # crisp 3-5 minute match pacing (2x faster than legacy 0.32)

# Selling (Phase 6): knockdowns last longer and get-ups slow down as a wrestler wears out, so
# damage reads from the body and gives real time to climb turnbuckles, set up finishers, or pin.
SIM3D_DOWN_MULT = 1.70        # was 2.85, but only strikes ever got it (Wrestler.is_sim3d)
SIM3D_DOWN_ADD = 0.30         # s on every knockdown: the time to feel the landing (WRC23.3)
SIM3D_ROPE_SINK = 9.0 * PX_PER_IN      # px a runner sinks into the ropes before they throw him back
SIM3D_REBOUND_RAMP = 0.16              # s for a rebound to come up to speed off the ropes
SIM3D_GRAVITY = 386.1 * PX_PER_IN     # px/s^2: real gravity (the 2D game used 920-1180 by move)
SIM3D_HITSTUN_MULT = 1.35      # hit-stun x this in SIM3D (longer, heavier reactions)
SIM3D_GETUP_FRESH = 1.40      # s, fresh
SIM3D_GETUP_SPENT = 3.90      # s, fully worn


def wear_of(w) -> float:
    dmg = getattr(w, "damage", 0.0) / 100.0
    stam = 1.0 - getattr(w, "stamina", 100.0) / 100.0
    return max(0.0, min(1.0, dmg * 0.85 + stam * 0.20))


def sim_getup_duration(w) -> float:
    k = wear_of(w)
    return SIM3D_GETUP_FRESH + (SIM3D_GETUP_SPENT - SIM3D_GETUP_FRESH) * k * k


# Ring-out: a 20 count, one number per second (classic: 10 at 1.15 s).
RINGOUT_LIMIT_SIM3D = 20
RINGOUT_STEP_SIM3D = 1.0


# Tag team (SIM3D): partners wait on the apron by their team's corner (team 0 far-left, team 1
# far-right) and tagged-in men come through just inside that corner.
# (WRC45: 11 in out from the ropes, holding the top one: at 5 in his chest was through them)
SQUARE_TAG_APRON_POS = {0: (CENTER_X - (ROPE_HALF + 30.0), CENTER_Y - ROPE_HALF + 40.0, "R"),
                        1: (CENTER_X + (ROPE_HALF + 30.0), CENTER_Y - ROPE_HALF + 40.0, "L")}
SQUARE_TAG_CORNER_IN = {0: (CENTER_X - ROPE_HALF + 54.0, CENTER_Y - ROPE_HALF + 54.0),
                        1: (CENTER_X + ROPE_HALF - 54.0, CENTER_Y - ROPE_HALF + 54.0)}


def to_inches(x: float, y: float, z: float = 0.0) -> tuple[float, float, float]:
    return (x - CENTER_X) / PX_PER_IN, -(y - CENTER_Y) / PX_PER_IN, z / PX_PER_IN


def to_3d_facing(angle: float) -> float:
    """Sim facing angle (0 = +x, pi/2 = +y toward camera) -> render3d facing (y flipped)."""
    return -angle


def apply_sim_style(w, style: str) -> None:
    """Configure a Wrestler for a sim style (CLASSIC leaves it untouched)."""
    if style != SIM3D:
        return
    from ratings import sim3d_speed_mult
    w.free_facing = True
    w.walk_speed_x = SIM3D_WALK_SPEED
    w.walk_speed_y = SIM3D_WALK_SPEED
    # RC1.5: apply authentic per-wrestler SPD + weight-class speed separation (~0.76x Giant .. ~1.24x Showstopper)
    sp = sim3d_speed_mult(w)
    w.speed_mult = sp
    w.proto_base_speed = sp
    w.rope_speed_mult = SIM3D_ROPE_SPEED_MULT
    w.turn_rate = SIM3D_TURN_RATE
    w.sim_dmg_scale = SIM3D_DAMAGE_MULT
    # Isotropic body: the classic depth radius was foreshortened for the trapezoid view.
    w.body_ry = w.body_rx
    w.set_facing_angle(0.0 if w.facing == "R" else math.pi)
    w.rope_vec = w.forward()


def in_reach(a, b, max_dx: float, max_dy: float) -> bool:
    """Range gate between two actors. Classic: separate x / depth limits (the trapezoid view
    compresses depth). Free facing: a true distance check using the x limit as the radius."""
    dx, dy = b.x - a.x, b.y - a.y
    if getattr(a, "free_facing", False):
        return math.hypot(dx, dy) <= max_dx
    return abs(dx) <= max_dx and abs(dy) <= max_dy


class SquareRing(WrestlingRing):
    """Square isotropic ring for the 3D sim style, with the same interface as WrestlingRing.

    Ringside props (table, chair, steps, kendo stick) are not placed in SIM3D yet, so the prop
    queries report nothing nearby."""

    sim_style = SIM3D

    def __init__(self, theme: str = "CLASSIC WWF") -> None:
        super().__init__(assets_dir=None, theme=theme)
        self.chair_available = True
        self.table_broken = False
        self.steel_steps_pos = (
            (CENTER_X + APRON_HALF + 42.0, CENTER_Y + APRON_HALF - 44.0),
            (CENTER_X - APRON_HALF - 42.0, CENTER_Y - APRON_HALF + 44.0),
        )
        self.announce_table_pos = (CENTER_X, CENTER_Y + APRON_HALF + 108.0)
        self._under_apron_weapons = ["CHAIR", "KENDO STICK", "TRASH CAN"]
        self._weapon_pull_idx = 0

    def reset_ringside_props(self) -> None:
        self.chair_available = True
        self.table_broken = False
        self._weapon_pull_idx = 0

    # --- in-ring bounds -------------------------------------------------------------------
    @property
    def min_y(self) -> float:
        return CENTER_Y - ROPE_HALF + WALK_MARGIN

    @property
    def max_y(self) -> float:
        return CENTER_Y + ROPE_HALF - WALK_MARGIN

    def bounds_at_y(self, y: float) -> tuple[float, float]:
        return CENTER_X - ROPE_HALF + WALK_MARGIN, CENTER_X + ROPE_HALF - WALK_MARGIN

    def y_depth_scale(self, y: float, outside_ring: bool = False) -> float:
        return 1.0

    def apron_x_at_y(self, side: str, y: float) -> float:
        off = ROPE_HALF + 14.0
        return CENTER_X - off if side == "apron_l" else CENTER_X + off

    # --- corners / ropes ------------------------------------------------------------------
    def corner_points(self):
        k = ROPE_HALF - 24.0
        return (("TL", CENTER_X - k, CENTER_Y - k), ("TR", CENTER_X + k, CENTER_Y - k),
                ("BL", CENTER_X - k, CENTER_Y + k), ("BR", CENTER_X + k, CENTER_Y + k))

    def nearest_corner(self, x: float, y: float):
        for cid, cx, cy in self.corner_points():
            if math.hypot(x - cx, y - cy) <= 78.0:
                return cid, cx, cy
        return None

    def is_near_team_corner(self, x: float, y: float, team_id: int, radius: float = 115.0) -> bool:
        cid = "TL" if int(team_id) == 0 else "TR"
        for c, cx, cy in self.corner_points():
            if c == cid:
                return math.hypot(float(x) - cx, float(y) - cy) <= float(radius)
        return False

    def nearest_cage_wall(self, x: float, y: float):
        if not self.steel_cage:
            return None
        lo_x, hi_x = self.bounds_at_y(y)
        if y <= self.min_y + 24.0:
            return ("back", max(lo_x + 34.0, min(hi_x - 34.0, x)), self.min_y + 2.0)
        if x <= lo_x + 28.0:
            return ("left", lo_x + 4.0, max(self.min_y + 28.0, min(self.max_y - 28.0, y)))
        if x >= hi_x - 28.0:
            return ("right", hi_x - 4.0, max(self.min_y + 28.0, min(self.max_y - 28.0, y)))
        if y >= self.max_y - 24.0:
            return ("front", max(lo_x + 34.0, min(hi_x - 34.0, x)), self.max_y - 2.0)
        return None

    # --- ringside floor -------------------------------------------------------------------
    def nearest_rope_side_inside(self, x: float, y: float, margin: float = 64.0) -> str | None:
        """Return the closest rope side ('left'|'right'|'top'|'bottom') when inside the ring
        within `margin` px (~23 in) of the ropes, or None if standing too far in the center."""
        lo_x, hi_x = self.bounds_at_y(y)
        dists = (
            (x - lo_x, "left"),
            (hi_x - x, "right"),
            (y - self.min_y, "top"),
            (self.max_y - y, "bottom"),
        )
        d, side = min(dists, key=lambda item: item[0])
        return side if d <= margin else None

    def nearest_apron_side_outside(self, x: float, y: float, margin: float = 78.0) -> str | None:
        """Return the closest apron side ('left'|'right'|'top'|'bottom') when outside the ring
        close enough to slide back in, or None if standing out by the barricade."""
        wall = APRON_HALF + 30.0
        dx, dy = x - CENTER_X, y - CENTER_Y
        adx, ady = abs(dx), abs(dy)
        # Distance from the outer apron box `[-wall, +wall]^2`
        ex = max(0.0, adx - wall)
        ey = max(0.0, ady - wall)
        if math.hypot(ex, ey) > margin:
            return None
        if adx >= ady:
            return "left" if dx < 0.0 else "right"
        return "top" if dy < 0.0 else "bottom"

    def clamp_ringside(self, x: float, y: float) -> tuple[float, float]:
        """Square ringside floor between the apron walls and the barricade, on all four sides."""
        x = max(CENTER_X - FLOOR_HALF, min(CENTER_X + FLOOR_HALF, x))
        y = max(CENTER_Y - FLOOR_HALF, min(CENTER_Y + FLOOR_HALF, y))
        wall = APRON_HALF + 30.0
        dx, dy = x - CENTER_X, y - CENTER_Y
        if abs(dx) < wall and abs(dy) < wall:
            # push out through the nearest apron wall
            if wall - abs(dx) < wall - abs(dy):
                x = CENTER_X + math.copysign(wall, dx if dx != 0 else 1.0)
            else:
                y = CENTER_Y + math.copysign(wall, dy if dy != 0 else 1.0)
        return x, y

    def ringside_bounds(self) -> tuple[float, float, float, float]:
        return (CENTER_X - FLOOR_HALF, CENTER_X + FLOOR_HALF, CENTER_Y + APRON_HALF + 30.0, CENTER_Y + FLOOR_HALF)

    # --- 3D ringside props (AAA-2: Steel Steps, Announce Table, Barricade & Under-Apron Weapons) ---
    def near_steel_steps(self, x: float, y: float, radius: float = 82.0) -> bool:
        return any(math.hypot(x - sx, y - sy) <= radius for sx, sy in self.steel_steps_pos)

    def near_barricade(self, x: float, y: float, margin: float = 42.0) -> bool:
        return (
            abs(x - CENTER_X) >= FLOOR_HALF - margin
            or abs(y - CENTER_Y) >= FLOOR_HALF - margin
        )

    def try_break_table(self, x: float, y: float, radius: float = 115.0) -> bool:
        if self.table_broken:
            return False
        tx, ty = self.announce_table_pos
        if math.hypot(x - tx, y - ty) <= radius:
            self.table_broken = True
            return True
        return False

    def try_pickup_ringside_weapon(self, x: float, y: float, radius: float = 96.0) -> str:
        """Pull a Steel Chair, Kendo Stick, or Trash Can from under the ring apron when standing outside."""
        if self.nearest_apron_side_outside(x, y, margin=radius) is None:
            return ""
        wpn = self._under_apron_weapons[self._weapon_pull_idx % len(self._under_apron_weapons)]
        self._weapon_pull_idx += 1
        return wpn


RUN_HAND_REACH_PX, RUN_FOOT_REACH_PX = 76.0, 92.0      # body to body, as a running arm / boot lands


def run_to_contact(w, carry: float, dur: float) -> float:
    """A running strike's last steps are timed so he is at arm's (leg's) length as it lands (WRC23.1:
    he got there first and the boot went past the man)."""
    from render3d.strike_library import STRIKE_LIBRARY
    sdef = STRIKE_LIBRARY.get(str(getattr(w, "live_strike_id", "") or ""))
    tgt = getattr(w, "target", None)
    if sdef is None or tgt is None or sdef.move_id == "running_spear":
        return carry
    dx, dy = tgt.x - w.x, tgt.y - w.y
    fx, fy = w.forward()
    ahead = dx * fx + dy * fy
    left = sdef.contact_u * sdef.duration_s - w.state_time
    if ahead <= 0.0 or left <= 1e-3 or abs(dx * fy - dy * fx) > 70.0:
        return carry
    reach = RUN_FOOT_REACH_PX if sdef.kick_leg else RUN_HAND_REACH_PX
    return min(carry, max(0.0, (ahead - reach) / left))
