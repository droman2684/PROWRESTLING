"""WRC47: what a man does on the mat in the 3D game, the rules side: rolling, turning over to get up, and how far a
get-up carries him. render3d.mat_motion has the poses; both read the same clocks, so the drawing and his place agree.

  roll        he goes across his own body, toward the stick, half round: from his back to his front or back again
  turn over   at the end of about half his knockdowns he rolls onto his front and pushes himself up; else he sits up
  get up      his place moves with his hands and boots (they skated when his hips stayed over one spot)
"""
from __future__ import annotations

import math
import zlib

from render3d.mat_motion import ROLL_OVER_S, ROLL_S  # noqa: F401  (main reads them here)
from sim_style import CENTER_X, CENTER_Y, PX_PER_IN, ROPE_HALF, sim_getup_duration, wear_of

ENABLED = True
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


def start_roll(w, side: float, dur: float, prone: bool) -> None:
    w.mat_roll = {"t": 0.0, "dur": dur, "side": side, "prone": prone, "seen": 0.0, "wear": wear_of(w),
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
    d = (way - r["seen"]) * MM.ROLL_IN * PX_PER_IN * r["side"]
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


def turns_over(w) -> bool:
    """Does he roll onto his front to get up this time? About half the time, each man in his own order; not with a part
    of him under the ropes."""
    w.mat_downs += 1
    if not getattr(w, "outside_ring", False) and any(_past_ropes(w)):
        return False
    return bool(zlib.crc32(b"%d/%d" % (_seed(w), w.mat_downs)) & 4)


def rise(w, dt: float) -> None:
    """The get-up: which way up (once, at its start), then his place moves as his hands and boots push him."""
    from render3d import recovery
    if w.mat_rise is None:
        dur = sim_getup_duration(w)
        flat = bool(w.rise_flat and not w.getup_prone)
        w.mat_rise = (recovery.pick_rise(w, dur, w.getup_prone, flat), flat)
        w.mat_rise_way = (0.0, 0.0)
    clip, flat = w.mat_rise
    if not clip:
        return
    u = min(1.0, w.state_time / max(1e-3, w.getup_dur))
    way = recovery.rise_travel(clip, u, bool(w.getup_prone), flat)
    right, ahead = way[0] - w.mat_rise_way[0], way[1] - w.mat_rise_way[1]
    w.mat_rise_way = way
    fx, fy = w.forward()
    w.x += (fx * ahead - fy * right) * PX_PER_IN
    w.y += (fy * ahead + fx * right) * PX_PER_IN
