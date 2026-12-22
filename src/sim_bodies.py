"""SIM3D body spacing around downed wrestlers (RC1).

The classic pushbox solver lets a standing wrestler walk straight through an opponent lying on
the mat (so ground moves can reach). In 3D that reads as feet standing inside a torso. Here a
downed body is a capsule along its lying axis (head to feet); standing wrestlers who are just
moving are pushed out to the capsule's edge. Wrestlers doing a ground action (stomp, drop, pin,
pull-up, hold) keep their position, and the head / feet / side spots for ground moves are all
outside the capsule, so every ground move still works.
"""
from __future__ import annotations

import math

from sim_style import PX_PER_IN

DOWN_STATES = ("down", "floor_flat", "kneel", "fall", "bumped", "getup")
MOVING_STATES = ("idle", "walk", "block", "taunt")
HEAD_IN, FEET_IN = 26.0, 40.0          # lying body from the pelvis: toward the head / the feet (legs splay)
SEATED_LEGS_IN, SEATED_RADIUS_IN = 30.0, 12.0   # sitting up: pelvis + legs out front
STEP_OUT_IN = 1.6                      # WRC25.3: most a man is moved per tick (above walking pace: 1.05), not a hop
RADIUS_IN = 17.0                       # body half-width incl. spread limbs + the standing wrestler's feet


def downed_capsule(w):
    """(head point, feet point) in sim px for a downed wrestler, or None."""
    if w.role != "active" or str(w.state) not in DOWN_STATES:
        return None
    from sim_positions import head_vector
    if getattr(w, "sim_seated", False):
        fx, fy = w.forward()
        n = math.hypot(fx, fy) or 1.0
        fx, fy = fx / n, fy / n
        return ((w.x, w.y), (w.x + fx * SEATED_LEGS_IN * PX_PER_IN, w.y + fy * SEATED_LEGS_IN * PX_PER_IN))
    hx, hy = head_vector(w)                     # sim-plane direction toward the head
    n = math.hypot(hx, hy) or 1.0
    hx, hy = hx / n, hy / n
    return ((w.x + hx * HEAD_IN * PX_PER_IN, w.y + hy * HEAD_IN * PX_PER_IN),
            (w.x - hx * FEET_IN * PX_PER_IN, w.y - hy * FEET_IN * PX_PER_IN))


def radius_for(w) -> float:
    return SEATED_RADIUS_IN if getattr(w, "sim_seated", False) else RADIUS_IN


def _closest(px, py, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy or 1.0
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return ax + dx * t, ay + dy * t


def keep_off_downed(wrestlers, ring=None) -> int:
    """Push moving standing wrestlers out of downed bodies. Returns how many were moved."""
    caps = [(w, downed_capsule(w)) for w in wrestlers]
    caps = [(w, c) for w, c in caps if c is not None]
    if not caps:
        return 0
    moved = 0
    for s in wrestlers:
        if s.role != "active" or str(s.state) not in MOVING_STATES or s.outside_ring:
            continue
        for d, (a, b) in caps:
            if d is s or d.outside_ring != s.outside_ring:
                continue
            r = radius_for(d) * PX_PER_IN
            cx, cy = _closest(s.x, s.y, a, b)
            dx, dy = s.x - cx, s.y - cy
            dist = math.hypot(dx, dy)
            if dist >= r:
                continue
            if dist < 1e-3:                       # dead centre: step out sideways
                ax, ay = b[0] - a[0], b[1] - a[1]
                n = math.hypot(ax, ay) or 1.0
                dx, dy, dist = -ay / n, ax / n, 1.0
            # sitting up or rolling over changes the lying shape in one tick: step out of it over a few
            # ticks (it threw a bystander up to 6 in, boots and all, in one frame)
            push = min(r - dist, STEP_OUT_IN * PX_PER_IN)
            s.x += dx / dist * push
            s.y += dy / dist * push
            moved += 1
        if ring is not None and hasattr(ring, "clamp_ringside") and not s.outside_ring:
            lo, hi = ring.bounds_at_y(s.y)
            s.x = max(lo, min(hi, s.x))
            s.y = max(ring.min_y, min(ring.max_y, s.y))
    return moved
