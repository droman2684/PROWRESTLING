"""WRC47: what a man does on the mat in the 3D game, the rules side: rolling, turning over to get up, and how far a
get-up carries him. render3d.mat_motion has the poses; both read the same clocks, so the drawing and his place agree.

  roll        he goes across his own body, toward the stick, half round: from his back to his front or back again
  turn over   at the end of about half his knockdowns he rolls onto his front and pushes himself up; else he sits up
  roll away   WRC48: a computer wrestler sees a drop, a stomp or a dive coming and may roll out from under it
  get up      his place moves with his hands and boots (they skated when his hips stayed over one spot)
"""
from __future__ import annotations

import math
import zlib

from render3d.mat_motion import ROLL_IN, ROLL_OVER_S, ROLL_S  # noqa: F401  (main reads them here)
from sim_style import CENTER_X, CENTER_Y, PX_PER_IN, ROPE_HALF, sim_getup_duration, wear_of

ENABLED = True
AWAY_IN = 34.0                           # a roll away covers his shoulders' half turn; turning over to get up, less
BODY_IN = 38.0                           # from his middle to his boots, or to the top of his head
IN_STEP = 1.2                            # inches a tick a roll carries him in from the ropes
SAT_UP_S = 0.25                          # cut short sooner than this (a wake-up mash), he gets up from flat


def on(w) -> bool:
    return ENABLED and bool(getattr(w, "free_facing", False)) and bool(getattr(w, "is_sim3d", False))


def _right(w) -> tuple[float, float]:
    """The unit vector to his right on the sim's plane (y grows toward the camera)."""
    fx, fy = w.forward()
    return -fy, fx


def _seed(w) -> int:
    return zlib.crc32(str(getattr(w, "roster_id", "")).encode())


def side_for(w, sx: float, sy: float) -> float:
    """+1: he rolls to his right, -1: to his left. Along his own body the stick says nothing: toward the middle."""
    rx, ry = _right(w)
    k = sx * rx + sy * ry
    if abs(k) < 0.3:
        k = (CENTER_X - w.x) * rx + (CENTER_Y - w.y) * ry
    return 1.0 if k >= 0.0 else -1.0


def _past_ropes(w) -> tuple[float, float]:
    """(x, y) in sim px that would bring his head and his boots back inside the ropes."""
    fx, fy = w.forward()
    ex, ey, out = abs(fx) * BODY_IN * PX_PER_IN, abs(fy) * BODY_IN * PX_PER_IN, []
    for p, c, e in ((w.x, CENTER_X, ex), (w.y, CENTER_Y, ey)):
        far = abs(p - c) + e - ROPE_HALF
        out.append(0.0 if far <= 0.0 else -math.copysign(far, p - c))
    return out[0], out[1]


def start_roll(w, side: float, dur: float, prone: bool, reach: float = ROLL_IN) -> None:
    w.mat_roll = {"t": 0.0, "dur": dur, "side": side, "prone": prone, "reach": reach, "seen": 0.0, "wear": wear_of(w),
                  "rolled": dict(w.mat_rolled) if w.mat_rolled else None}


def tick(w, dt: float) -> bool:
    """One tick of a roll; True on the tick he is over."""
    r = w.mat_roll
    if w.mat_rolled:
        w.mat_rolled["t"] += dt
    if r is None:
        return False
    from render3d import mat_motion as MM
    r["t"] = min(r["dur"], r["t"] + dt)
    way = MM.roll_way(r["t"] / r["dur"])
    d = (way - r["seen"]) * r["reach"] * PX_PER_IN * r["side"]
    r["seen"] = way
    rx, ry = _right(w)
    w.x += rx * d
    w.y += ry * d
    if not getattr(w, "outside_ring", False):            # his legs would swing through the ropes
        ix, iy = _past_ropes(w)
        far = math.hypot(ix, iy)
        if far > 0.0:
            k = min(1.0, IN_STEP * PX_PER_IN / far)
            w.x += ix * k
            w.y += iy * k
    if r["t"] < r["dur"] - 1e-6:
        return False
    # over: his head is where it was, so he faces the other way
    w.mat_roll = None
    w.mat_rolled = {"t": 0.0, "side": r["side"], "roll": r}
    w.set_facing_angle(w.facing_angle + math.pi)
    w.mat_turns += 1
    w.down_prone = not r["prone"]
    return True


GROUND_ATTACKS = ("stomp", "elbow_drop", "knee_drop", "leg_drop", "fist_drop")
NEAR_IN = 60.0                           # an attack from further off is not meant for him
REACT_S = (0.10, 0.24)                   # what he needs to see it and move: a stomp is often too quick for him
DIVE_LATE_S = 0.40                       # a diver is seen all the way: he moves this long before he would be hit
ROOM_IN = 14.0                           # with less than this to the ropes he has nowhere to go
ROLL_REST = 6.0                          # seconds before he does it again (and once in a knockdown)
WORN_SHARE = 0.55                        # a beaten man does it this much less


def _time_to_hit(a) -> float:
    """Seconds until a's ground attack or dive can touch a man on the mat."""
    if a.state == "dive":
        g, h = max(1.0, float(a._gravity(980.0))), max(0.0, a.z - 64.0)
        return (a.vz + math.sqrt(max(0.0, a.vz * a.vz + 2.0 * g * h))) / g
    from collision_shapes import strike_interval_info
    dur, p, lo, _ = strike_interval_info(a)
    return (lo - p) * dur


def _threat(w, others):
    """The opponent coming down on him now, or None."""
    best = None
    for a in others:
        if a is w or getattr(a, "role", "") != "active" or a.team_id == w.team_id:
            continue
        if a.state == "dive":
            t = max(0.0, _time_to_hit(a))
            d = math.hypot(a.x + a.vx * t - w.x, a.y + a.vy * t - w.y)
        elif a.state in GROUND_ATTACKS and not a.attack_has_hit:
            d = math.hypot(a.x - w.x, a.y - w.y)
        else:
            continue
        if d <= NEAR_IN * PX_PER_IN and (best is None or d < best[0]):
            best = (d, a)
    return best[1] if best else None


def _way_out(w, a) -> float:
    """The side to roll to, away from the man coming down; 0 when the ropes are there."""
    rx, ry = _right(w)
    side = -1.0 if (a.x - w.x) * rx + (a.y - w.y) * ry > 0.0 else 1.0
    x, y = w.x + rx * side * AWAY_IN * PX_PER_IN, w.y + ry * side * AWAY_IN * PX_PER_IN
    lim = ROPE_HALF - ROOM_IN * PX_PER_IN
    blocked = any(abs(q - c) > lim and abs(q - c) > abs(p - c) + 1.0 for q, p, c in ((x, w.x, CENTER_X), (y, w.y, CENTER_Y)))
    return 0.0 if blocked else side


def cpu_roll(w, others, dt: float, rng) -> tuple[float, float] | None:
    """The stick of a computer wrestler on the mat with an attack coming: the roll a player has, or None."""
    w.mat_roll_rest = max(0.0, w.mat_roll_rest - dt)
    a = _threat(w, others)
    if a is None:
        w.mat_threat = None
        return None
    if w.mat_threat is None or w.mat_threat[0] != (id(a), a.state):       # seen now: will he, and how quick is he?
        can = (w.mat_roll_rest <= 0.0 and not w.mat_dodged and not w.sim_seated and w.finisher_stun_timer <= 0.0
               and not w.outside_ring)
        will = can and rng.random() < float(getattr(w, "diff_roll", 0.0)) * (1.0 - WORN_SHARE * min(1.0, w.damage / 100.0))
        w.mat_threat = [(id(a), a.state), will, rng.uniform(*REACT_S)]
    seen = w.mat_threat
    seen[2] -= dt
    left = _time_to_hit(a)
    if not seen[1] or seen[2] > 0.0 or left <= 0.0 or (a.state == "dive" and left > DIVE_LATE_S):
        return None
    if w.z > 0.0 or w.state_time < 0.22 or w.sim_seated or w.mat_roll is not None or w.down_roll_cd > 0.0:
        return None
    side = _way_out(w, a)
    seen[1] = False
    if side == 0.0:
        return None
    w.mat_dodged, w.mat_roll_rest = True, ROLL_REST
    rx, ry = _right(w)
    return rx * side, ry * side


def pull_up(w, others) -> None:
    """In the air over a man who is rolling out from under him, he reaches no further: he lands where the man was, not on
    him where he went."""
    if w.state in GROUND_ATTACKS and w.state != "stomp" and on(w) and any(
            o.state == "down_roll" and o.team_id != w.team_id and math.hypot(o.x - w.x, o.y - w.y) <= NEAR_IN * PX_PER_IN for o in others):
        w.vx *= 0.86
        w.vy *= 0.86


def rolled_clear(w, was: str, landed: bool, others):
    """The man who rolled out from under w's drop, stomp or dive as it ends (None: it landed, or he was not there)."""
    if landed or w.state == was or not (was == "dive" or was in GROUND_ATTACKS) or not on(w):
        return None
    for o in others:
        if o.team_id != w.team_id and o.role == "active" and o.down_roll_cd > 0.0 and o.state in ("down", "down_roll", "getup") \
                and math.hypot(o.x - w.x, o.y - w.y) <= 1.5 * NEAR_IN * PX_PER_IN:
            return o
    return None


def turns_over(w) -> bool:
    """Does he roll onto his front to get up this time? About half the time, each man in his own order; not with a part
    of him under the ropes."""
    w.mat_downs += 1
    if not getattr(w, "outside_ring", False) and any(_past_ropes(w)):
        return False
    return bool(zlib.crc32(b"%d/%d" % (_seed(w), w.mat_downs)) & 4)


def way_up(w) -> tuple:
    """(clip, does he start flat): chosen once, when he starts to get up."""
    from render3d import recovery
    if w.mat_rise is None:
        dur = sim_getup_duration(w)
        flat = bool(w.rise_flat and not w.getup_prone)
        w.mat_rise = (recovery.pick_rise(w, dur, w.getup_prone, flat), flat)
        w.mat_rise_way = (0.0, 0.0)
    return w.mat_rise


def rise(w, dt: float) -> None:
    """The get-up: which way up, then his place moves as his hands and boots push him."""
    from render3d import recovery
    clip, flat = way_up(w)
    if not clip:
        return
    u = min(1.0, w.state_time / max(1e-3, w.getup_dur))
    way = recovery.rise_travel(clip, u, bool(w.getup_prone), flat)
    right, ahead = way[0] - w.mat_rise_way[0], way[1] - w.mat_rise_way[1]
    w.mat_rise_way = way
    fx, fy = w.forward()
    w.x += (fx * ahead - fy * right) * PX_PER_IN
    w.y += (fy * ahead + fx * right) * PX_PER_IN
