"""SIM3D CPU match psychology: three acts, deliberate pacing, purposeful ground positioning.

Acts
  1 FEELING OUT  - first ~75 s while both are fresh: circling, lock-ups, strikes, weak holds.
  2 CONTROL      - medium moves, working a body part, submissions from the feet / head.
  3 FINISHING    - opponent worn (>= 55% damage) or the match is long: strong moves, covers,
                   the finisher when momentum is full.

Hooks (all no-ops in Classic):
  * `act_for(ai, target, elapsed)`            - used by sim_grapple.begin_tie for the CPU tier pick.
  * `pace_after(w, dec, act, rng)`            - stretches the gap after every CPU action.
  * `feel_out_motion(w, target, dec, act)`    - act 1: circle instead of walking straight in.
  * `ground_decision(ai, target, match, rng)` - walk to the head / feet / side / behind a seated
                                                opponent by plan, then use that position's move.
"""
from __future__ import annotations

import math
import zlib

ACT1_SECONDS = 75.0
ACT3_DAMAGE = 55.0
ACT3_SECONDS = 540.0
ACT_GAP = {1: 1.25, 2: 0.90, 3: 0.65}             # seconds between CPU actions by act (competitive pace)
TIER_CAP = {1: "medium", 2: "strong", 3: "finisher"}
ACT_AGGRESSION = {1: 0.15, 2: 0.45, 3: 0.80}


def act_for(ai, target, elapsed: float) -> int:
    opp = getattr(target, "damage", 0.0)
    if opp >= ACT3_DAMAGE or elapsed >= ACT3_SECONDS or getattr(target, "finisher_stun_timer", 0.0) > 0.0:
        return 3
    if elapsed < ACT1_SECONDS and opp < 20.0 and getattr(ai, "damage", 0.0) < 20.0:
        return 1
    return 2


def pace_after(w, dec, act: int, rng) -> None:
    if getattr(w, "free_facing", False) and dec.btn:
        tgt = getattr(w, "target", None)
        follow_mult = 0.55 if (tgt is not None and str(getattr(tgt, "state", "")) in ("hit", "dizzy", "corner_stun")) else 1.0
        gap = ACT_GAP.get(act, 0.90) * rng.uniform(0.8, 1.20) * getattr(w, "diff_gap", 1.0) * follow_mult
        w.ai_attack_cooldown = max(getattr(w, "ai_attack_cooldown", 0.0), gap)


def feel_out_motion(w, target, dec, act: int):
    """Circle and feint face-to-face at mid range before committing to a lock-up!"""
    if str(getattr(w, "state", "")) not in ("idle", "walk", "run"):
        return dec.move_x, dec.move_y
    if act != 1 or dec.btn or target is None or not getattr(w, "free_facing", False):
        return dec.move_x, dec.move_y
    if str(getattr(target, "state", "")) in ("down", "floor_flat", "kneel", "getup", "fall", "bumped", "punch", "kick", "dizzy"):
        return dec.move_x, dec.move_y               # opponent on the mat or attacking: engage, don't circle!
    dx, dy = target.x - w.x, target.y - w.y
    d = math.hypot(dx, dy)
    # Rhythm: circle & backpedal-reset for ~4.5s, then step in smoothly for ~2.5s to tie up/strike.
    n = int(getattr(w, "sim_fo_ticks", 0)) + 1
    w.sim_fo_ticks = n
    period = 390 + (zlib.crc32(str(getattr(w, "roster_id", "")).encode("utf-8")) % 90)
    if n % period > period - 150:
        return dec.move_x, dec.move_y
    if d < 78.0 or d > 235.0:
        return dec.move_x, dec.move_y
    ux, uy = dx / d, dy / d
    side = getattr(w, "sim_circle_side", None)
    if side is None:
        side = 1.0 if int(getattr(w, "team_id", 0)) % 2 == 0 else -1.0
    sx, sy = -uy * side, ux * side
    # Maintain authentic ~145 px circling pocket: drift inward from far, backpedal smoothly if crowded!
    if d > 165.0:
        k = 0.28
    elif d < 126.0:
        k = -0.35
    else:
        k = 0.04
    # Near the ropes: reverse the circle (remembered, so it never dithers) and drift to the middle.
    from sim_style import CENTER_X, CENTER_Y, ROPE_HALF
    cx, cy = CENTER_X - w.x, CENTER_Y - w.y
    edge = max(abs(cx), abs(cy)) / ROPE_HALF
    if edge > 0.78 and (sx * cx + sy * cy) < 0.0:
        side = -side
        sx, sy = -sx, -sy
    w.sim_circle_side = side
    mx, my = sx * 0.85 + ux * k, sy * 0.85 + uy * k
    if edge > 0.70:
        cn = math.hypot(cx, cy) or 1.0
        mx += cx / cn * (edge - 0.70) * 2.0
        my += cy / cn * (edge - 0.70) * 2.0
    m = math.hypot(mx, my) or 1.0
    return mx / m * 0.78, my / m * 0.78


# ---------------------------------------------------------------------------------------------
# Ground plans
# ---------------------------------------------------------------------------------------------
def _plan(ai, target, act: int, rng) -> tuple[str, str]:
    """(position, button) the CPU wants against a downed / seated opponent."""
    style = getattr(ai, "ai_style", "")
    if getattr(target, "sim_seated", False):
        return ("behind", "X") if act >= 2 and rng.random() < 0.6 else ("front", "A")
    can_pin = not ai.outside_ring
    if act == 3 and can_pin and (target.damage >= 66.0 or target.finisher_stun_timer > 0.0):
        return "side", "X"
    if act == 1:
        return ("side", "A") if rng.random() < 0.55 else ("head", "A")
    legs = getattr(target, "limb_legs", 0.0)
    r = rng.random()
    if (style in ("technical", "dirty_tech") or legs >= 40.0) and r < 0.45:
        return "feet", "X"
    if r < 0.30:
        return "head", ("X" if getattr(target, "down_prone", False) else "A")
    if r < 0.65:
        return "side", ("Y" if rng.random() < 0.5 else "B")
    return "feet", "B"


def _spot(ai, target, pos: str) -> tuple[float, float]:
    from sim_positions import head_vector
    fx, fy = target.forward()
    hx, hy = head_vector(target)
    if getattr(ai, "free_facing", False) and getattr(target, "sim_seated", False):
        import sim_bodies
        from sim_style import PX_PER_IN
        if pos == "front":
            k = (sim_bodies.SEATED_LEGS_IN + sim_bodies.SEATED_RADIUS_IN + 3.0) * PX_PER_IN
            return target.x + fx * k, target.y + fy * k
        if pos == "behind":
            k = (sim_bodies.SEATED_RADIUS_IN + 3.0) * PX_PER_IN
            return target.x - fx * k, target.y - fy * k
    if getattr(ai, "free_facing", False) and str(getattr(target, "state", "")) in ("down", "floor_flat", "kneel"):
        # SIM3D: stand just outside the lying body (sim_bodies keeps feet off it)
        import sim_bodies
        from sim_style import PX_PER_IN
        if pos == "head":
            k = (sim_bodies.HEAD_IN + sim_bodies.RADIUS_IN + 3.0) * PX_PER_IN
            return target.x + hx * k, target.y + hy * k
        if pos == "feet":
            k = (sim_bodies.FEET_IN + sim_bodies.RADIUS_IN + 3.0) * PX_PER_IN
            return target.x - hx * k, target.y - hy * k
        if pos not in ("behind", "front"):
            lx, ly = -hy, hx
            s = 1.0 if (ai.x - target.x) * lx + (ai.y - target.y) * ly >= 0.0 else -1.0
            k = (sim_bodies.RADIUS_IN + 3.0) * PX_PER_IN
            return target.x + lx * k * s, target.y + ly * k * s
    if pos == "head":
        return target.x + hx * 48.0, target.y + hy * 48.0
    if pos == "feet":
        return target.x - hx * 48.0, target.y - hy * 48.0
    if pos == "behind":
        return target.x - fx * 44.0, target.y - fy * 44.0
    if pos == "front":
        return target.x + fx * 46.0, target.y + fy * 46.0
    # side: whichever side the CPU is already on
    lx, ly = -hy, hx
    s = 1.0 if (ai.x - target.x) * lx + (ai.y - target.y) * ly >= 0.0 else -1.0
    return target.x + lx * 46.0 * s, target.y + ly * 46.0 * s


def _around_body(ai, target, mx: float, my: float) -> tuple[float, float]:
    """Walking to a spot on the far side of a lying opponent: slide along the body's edge
    instead of pushing into it (sim_bodies keeps standing feet off the body)."""
    import sim_bodies
    from sim_style import PX_PER_IN
    cap = sim_bodies.downed_capsule(target)
    if cap is None:
        return mx, my
    cx, cy = sim_bodies._closest(ai.x, ai.y, *cap)
    nx, ny = ai.x - cx, ai.y - cy
    dist = math.hypot(nx, ny) or 1e-6
    nx, ny = nx / dist, ny / dist
    near = (sim_bodies.radius_for(target) + 7.0) * PX_PER_IN
    into = -(mx * nx + my * ny)
    if dist < near and into > 0.0:
        mx, my = mx + into * nx, my + into * ny          # drop the inward part: walk around
        mx, my = mx + nx * 0.15, my + ny * 0.15
        m = math.hypot(mx, my)
        if m < 0.2:                                     # spot straight across: pick a side
            mx, my = -ny, nx
            m = 1.0
        mx, my = mx / m, my / m
    return mx, my


def ground_decision(ai, target, match, rng):
    from ai_brain import AIDecision
    act = act_for(ai, target, getattr(match, "elapsed_s", 0.0))
    key = (id(target), target.state, getattr(target, "sim_seated", False))
    plan = getattr(ai, "sim_ground_plan", None)
    if plan is None or plan[0] != key:
        plan = (key,) + _plan(ai, target, act, rng)
        ai.sim_ground_plan = plan
    _, pos, btn = plan
    gx, gy = _spot(ai, target, pos)
    dx, dy = gx - ai.x, gy - ai.y
    d = math.hypot(dx, dy)
    if d > 14.0:
        mx, my = dx / d, dy / d
        if getattr(ai, "free_facing", False):
            mx, my = _around_body(ai, target, mx, my)
        return AIDecision(move_x=mx, move_y=my)
    if getattr(ai, "ai_attack_cooldown", 0.0) > 0.0 or not ai.near_downed(target):
        return AIDecision()
    ai.ai_attack_cooldown = ACT_GAP.get(act, 1.15) * getattr(ai, "diff_gap", 1.0)
    ai.sim_ground_plan = None                       # re-plan after acting
    return AIDecision(btn=btn)
