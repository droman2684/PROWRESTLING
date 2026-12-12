"""Pair frames: run the classic (x-axis) interaction rules at any angle in the 3D sim style.

Every classic paired interaction (lock-up, clinch, throws, pins, submissions, whips, kickouts)
places its two bodies along the screen x axis. In the free-facing SIM3D style a lock-up can happen
at any angle on a square ring, so each interaction gets a fixed frame angle `theta` (the direction
from the initiator to the other wrestler when it starts). While its rules run, the involved
wrestlers are rotated into a local frame where that direction is +x, with classic "L"/"R" facing;
afterwards they are rotated back, their facing becomes the local facing plus theta, and anything
the move pushed through the ropes is nudged back inside (anchor included).

Classic matches never enter a frame: `active()` is false unless a participant has free facing.
"""
from __future__ import annotations

import math

from sim_style import CENTER_X, CENTER_Y


def active(ws) -> bool:
    return any(getattr(w, "free_facing", False) for w in ws if w is not None)


def _rot(x: float, y: float, c: float, s: float) -> tuple[float, float]:
    return x * c - y * s, x * s + y * c


def enter(ws, theta: float) -> list:
    """Rotate wrestlers into the frame (positions about the ring centre, velocities, facing).
    Skips anyone already inside a frame (nested calls). Returns the list actually entered."""
    c, s = math.cos(-theta), math.sin(-theta)
    entered = []
    for w in ws:
        if w is None or w in entered or getattr(w, "_in_pair_frame", False) or not getattr(w, "free_facing", False):
            continue
        lx, ly = _rot(w.x - CENTER_X, w.y - CENTER_Y, c, s)
        w.x, w.y = CENTER_X + lx, CENTER_Y + ly
        w.vx, w.vy = _rot(w.vx, w.vy, c, s)
        local = w.facing_angle - theta
        w.free_facing = False
        w.facing = "R" if math.cos(local) >= 0.0 else "L"
        w._in_pair_frame = True
        entered.append(w)
    return entered


def leave(entered: list, theta: float, ring=None, it=None) -> None:
    """Rotate back to the world. Facing = local classic facing + theta. In-ring bodies pushed past
    the ropes by an off-axis move are shifted back together (and the interaction anchor with them)."""
    c, s = math.cos(theta), math.sin(theta)
    for w in entered:
        wx, wy = _rot(w.x - CENTER_X, w.y - CENTER_Y, c, s)
        w.x, w.y = CENTER_X + wx, CENTER_Y + wy
        w.vx, w.vy = _rot(w.vx, w.vy, c, s)
        local = 0.0 if w.facing == "R" else math.pi
        w._in_pair_frame = False
        w.free_facing = True
        w.set_facing_angle(local + theta)
        if w.state in ("rope_run", "rope_rebound", "rope_brace"):
            w.rope_vec = _rot(1.0 if w.rope_dir >= 0.0 else -1.0, 0.0, c, s)
    if ring is None or not entered:
        return
    inside = [w for w in entered if not w.outside_ring and getattr(w, "ring_zone", "ring") == "ring"]
    if not inside:
        return
    sx = sy = 0.0
    for w in inside:
        lo_x, hi_x = ring.bounds_at_y(w.y)
        if w.x + sx < lo_x:
            sx = lo_x - w.x
        elif w.x + sx > hi_x:
            sx = hi_x - w.x
        if w.y + sy < ring.min_y:
            sy = ring.min_y - w.y
        elif w.y + sy > ring.max_y:
            sy = ring.max_y - w.y
    if sx or sy:
        for w in inside:
            w.x += sx
            w.y += sy
        if it is not None and hasattr(it, "anchor_x"):
            lx, ly = _rot(sx, sy, math.cos(-theta), math.sin(-theta))
            it.anchor_x += lx
            it.anchor_y += ly


def theta_between(a, b) -> float:
    dx, dy = b.x - a.x, b.y - a.y
    if abs(dx) + abs(dy) < 1e-6:
        return a.facing_angle
    return math.atan2(dy, dx)


def install(Interaction, MatchManager) -> None:
    """Wrap the manager's interaction entry points (idempotent)."""
    if getattr(MatchManager, "_pair_frames_installed", False):
        return
    MatchManager._pair_frames_installed = True

    # -- starting an interaction: frame from the first wrestler toward the second ------------
    def wrap_try(fn, a_idx: int, b_idx: int, extra_idx: tuple = ()):
        def wrapper(self, *args, **kwargs):
            a, b = args[a_idx], args[b_idx]
            extras = [args[i] for i in extra_idx if i < len(args)]
            if not active((a, b)):
                return fn(self, *args, **kwargs)
            theta = theta_between(a, b)
            before = list(self.interactions)
            entered = enter([a, b] + extras, theta)
            try:
                result = fn(self, *args, **kwargs)
            finally:
                ring = getattr(self, "_frame_ring", None)
                new_its = [it for it in self.interactions if it not in before]
                for it in new_its:
                    it.frame_theta = theta
                leave(entered, theta, ring, new_its[0] if new_its else None)
            return result
        wrapper.__name__ = fn.__name__
        wrapper.__doc__ = fn.__doc__
        return wrapper

    for name, ai, bi, ex in (
        ("try_grapple", 0, 1, ()),
        ("try_pin", 0, 1, ()),
        ("try_hair_pullup", 0, 1, ()),
        ("try_finisher", 0, 1, ()),
        ("try_midmatch_submission", 0, 1, ()),
        ("try_corner_interaction", 0, 1, ()),
        ("try_counter_running", 1, 0, ()),
        ("try_running_catch_grapple", 0, 1, ()),
        ("try_midair_catch", 1, 0, ()),
        ("try_tag_double_team", 0, 2, (1,)),
    ):
        setattr(MatchManager, name, wrap_try(getattr(MatchManager, name), ai, bi, ex))

    # -- running an interaction: its stored frame ---------------------------------------------
    def frame_of(it) -> float:
        return getattr(it, "frame_theta", 0.0)

    orig_update = Interaction.update

    def update(self, dt, ring, *args, **kwargs):
        ws = self.participants()
        if not active(ws):
            self._ref_world_xy = None
            return orig_update(self, dt, ring, *args, **kwargs)
        v = getattr(self, "victim", None)          # WRC8.2: the ref works in world coordinates
        self._ref_world_xy = (float(v.x), float(v.y)) if v is not None else None
        theta = frame_of(self)
        entered = enter(ws, theta)
        try:
            return orig_update(self, dt, ring, *args, **kwargs)
        finally:
            leave(entered, theta, ring, self)

    Interaction.update = update

    orig_on_button = Interaction.on_button

    def on_button(self, who, btn, stick_x, stick_y, *args, **kwargs):
        ws = self.participants()
        if not active(ws):
            return orig_on_button(self, who, btn, stick_x, stick_y, *args, **kwargs)
        theta = frame_of(self)
        # The stick is a world direction: express it in the frame too (Irish whip aim etc.).
        lsx, lsy = _rot(stick_x, stick_y, math.cos(-theta), math.sin(-theta))
        entered = enter(ws, theta)
        try:
            return orig_on_button(self, who, btn, lsx, lsy, *args, **kwargs)
        finally:
            leave(entered, theta, None, self)

    Interaction.on_button = on_button

    orig_interrupt = Interaction.interrupt

    def interrupt(self, breaker, *args, **kwargs):
        ws = list(self.participants()) + [breaker]
        if not active(ws):
            return orig_interrupt(self, breaker, *args, **kwargs)
        theta = frame_of(self)
        entered = enter(ws, theta)
        try:
            return orig_interrupt(self, breaker, *args, **kwargs)
        finally:
            leave(entered, theta, None, self)

    Interaction.interrupt = interrupt

    orig_flush = Interaction.flush_pending_contest_inputs

    def flush(self, *args, **kwargs):
        ws = self.participants()
        if not active(ws):
            return orig_flush(self, *args, **kwargs)
        theta = frame_of(self)
        entered = enter(ws, theta)
        try:
            return orig_flush(self, *args, **kwargs)
        finally:
            leave(entered, theta, None, self)

    Interaction.flush_pending_contest_inputs = flush
