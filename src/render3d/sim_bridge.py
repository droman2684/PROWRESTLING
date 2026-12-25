"""Bridge: draw the real MatchSimulation (SIM3D style) with the 3D renderer.

- `actors_for(sim)`: one render3d Actor per active wrestler plus the referee, posed from sim state.
- `pose_for(w)`: a representative pose per sim state (the full paired-move library is Phase 8).
- `look_for(w)`: body build from weight class, attire from the roster colour.
- `stick_to_sim(sx, sy, cam)`: camera-relative stick -> sim ground direction.
- `feed_ropes(ropes, sim)`: bodies running into / bracing on the ropes deflect the 3D ropes.
"""
from __future__ import annotations

import math

import numpy as np

import ring_cross as X
from render3d.fastmath import vlen

from render3d import poses
from render3d import ring_spec as RS
from render3d.renderer import SKIN_TONES, Actor, Camera, Look
from sim_style import PX_PER_IN, to_3d_facing, to_inches, wear_of

REF_LOOK = Look(build="referee", skin=SKIN_TONES[2], shirt=(0.95, 0.95, 0.95), trunks=(0.06, 0.06, 0.07),
                boots=(0.04, 0.04, 0.04), sole=(0.04, 0.04, 0.04), hair=(0.05, 0.04, 0.03))

# WRC19.3: 3D Ringside Manager looks for all 5 hireable Career Mode managers
MANAGER_LOOKS: dict[str, Look] = {
    "ELIZABETH": Look(
        build="referee", skin=SKIN_TONES[1], shirt=(0.86, 0.66, 0.16), trunks=(0.76, 0.14, 0.22),
        boots=(0.86, 0.70, 0.24), sole=(0.25, 0.20, 0.16), hair=(0.14, 0.08, 0.05),
        stripes=False, scale=0.89, tape=False,
    ),
    "JIMMY_HART": Look(
        build="referee", skin=SKIN_TONES[2], shirt=(0.88, 0.14, 0.18), trunks=(0.12, 0.12, 0.16),
        boots=(0.92, 0.92, 0.94), sole=(0.16, 0.16, 0.18), hair=(0.08, 0.07, 0.06),
        stripes=False, scale=0.91, tape=False,
    ),
    "HEENAN": Look(
        build="referee", skin=SKIN_TONES[1], shirt=(0.56, 0.60, 0.68), trunks=(0.14, 0.16, 0.24),
        boots=(0.06, 0.06, 0.07), sole=(0.05, 0.05, 0.05), hair=(0.78, 0.66, 0.34),
        stripes=False, scale=0.96, tape=False,
    ),
    "MR_FUJI": Look(
        build="referee", skin=SKIN_TONES[3], shirt=(0.09, 0.09, 0.11), trunks=(0.07, 0.07, 0.09),
        boots=(0.05, 0.05, 0.06), sole=(0.04, 0.04, 0.04), hair=(0.05, 0.05, 0.06),
        stripes=False, scale=0.93, tape=False,
    ),
    "PAUL_BEARER": Look(
        build="referee", skin=(0.95, 0.90, 0.88), shirt=(0.24, 0.13, 0.28), trunks=(0.08, 0.08, 0.10),
        boots=(0.04, 0.04, 0.05), sole=(0.04, 0.04, 0.04), hair=(0.04, 0.04, 0.05),
        stripes=False, scale=0.95, tape=False,
    ),
}

_LOOK_CACHE: dict[str, Look] = {}


def look_for(w) -> Look:
    """Appearance for a sim wrestler: roster defaults plus Create-a-Legend 3D overrides."""
    key = w.roster_id
    if key in _LOOK_CACHE:
        return _LOOK_CACHE[key]
    from render3d.appearance import look_for_entry
    try:
        from roster import ROSTER_BY_ID
        entry = dict(ROSTER_BY_ID.get(key, {}))
    except Exception:
        entry = {}
    entry.setdefault("id", key)
    entry.setdefault("color", getattr(w, "color", (200, 40, 40)))
    entry.setdefault("weight_class", getattr(w, "weight_class", "heavy"))
    look = look_for_entry(entry)
    _LOOK_CACHE[key] = look
    return look


def _opponent_dist_in(w, sim) -> float:
    for o in sim.wrestlers:
        if o is not w and o.role == "active":
            return math.hypot(o.x - w.x, o.y - w.y) / PX_PER_IN
    return 29.0


def pose_for(w, sim=None):
    """Representative pose for the wrestler's current sim state."""
    st, t = w.state, w.state_time
    po = (w.pose_override or "") if hasattr(w, "pose_override") else ""
    walk_phase = (w.anim_dist / PX_PER_IN / poses.WALK_CYCLE_IN) % 1.0
    if st in ("grapple", "paired"):
        d = _opponent_dist_in(w, sim) if sim is not None else 29.0
        role = 1.0
        for it in (getattr(sim.match, "interactions", ()) if sim is not None else ()):
            if not it.done and w in (getattr(it, "p1", None), getattr(it, "p2", None)):
                role = 1.0 if w is it.p1 else -1.0
                break
        clock_t = getattr(sim, "match_elapsed", t) if sim is not None else t
        return poses.tie_struggle(clock_t, max(22.0, min(40.0, d)), _seed_of(w), role)
    if st in ("throw_vic",):
        if any(k in po for k in ("flat", "down", "mat", "bounce", "floor")):
            return poses.down_face_up()
        if w.z > 18.0 or any(k in po for k in ("lift", "overhead", "carry", "hoist", "air", "flip")):
            return poses.tilt(poses.stance(), -90.0)          # held horizontal / in the air
        if "hit" in po or "gut" in po or "choke" in po:
            return poses.hit_recoil(0.6)
        return poses.tie_up(1.0)
    if st in ("throw_atk",):
        if any(k in po for k in ("lift", "overhead", "press", "hoist")):
            return poses.pose(lean=-6, legs=((10, 20), (-6, 14)), arms=((170, 18, 10), (170, 18, 10)), stance_w=8)
        if any(k in po for k in ("kneel", "crouch", "down", "mat")):
            return poses.getup(0.55)
        return poses.tie_up(1.0)
    if st in ("down", "floor_flat", "kneel"):
        if getattr(w, "sim_seated", False):
            return poses.getup(0.33)                         # sitting up
        clock_t = getattr(sim, "match_elapsed", t) if sim is not None else t
        zone = getattr(w, "sell_zone", None)
        if zone and getattr(w, "sell_since", 99.0) < 6.0:
            return poses.sell_zone_pose(zone, clock_t, wear_of(w), _seed_of(w), prone=bool(getattr(w, "down_prone", False)))
        return poses.sell_down(clock_t, wear_of(w), _seed_of(w), prone=bool(getattr(w, "down_prone", False)))
    if st == "getup":
        start = 0.33 if getattr(w, "free_facing", False) else 0.0   # SIM3D sat up already
        dur = max(0.3, getattr(w, "getup_dur", 0.55))
        if getattr(w, "down_prone", False):
            return poses.getup_prone(min(1.0, t / dur))
        return poses.getup(min(1.0, start + (1.0 - start) * t / dur))
    if st in ("fall", "bumped", "tipping"):
        return poses.down_face_up() if w.z < 12.0 else poses.tilt(poses.stance(), -70.0)
    if st in ("cage_climb", "ladder_climb"):
        from render3d import mocap as _mc
        if _mc.available("climb"):
            return _mc.sample("climb", t / max(0.1, _mc.duration("climb")))      # RC7: mocap climb cycle
        return poses.pose(lean=6, legs=((60 + 25 * math.sin(t * 6), 80), (10, 20)),
                          arms=((150, 10, 30), (120 + 20 * math.sin(t * 6), 14, 40)), stance_w=3.0)
    if st in ("cage_top", "ladder_top", "top_rope"):
        reach = st == "ladder_top"
        return poses.pose(lean=-4 if reach else 18, legs=((10, 20), (-6, 16)) if reach else ((40, 70), (30, 60)),
                          arms=((170, 16, 14), (165, 20, 18)) if reach else ((60, 30, 40), (60, 30, 40)), stance_w=6.0)
    if st in ("rope_run", "rope_rebound", "run"):
        return poses.run_hard((w.anim_dist / PX_PER_IN / poses.RUN_CYCLE_IN) % 1.0)
    if st == "rope_brace":
        return poses.hit_recoil(0.5)
    if st == "punch":
        from combat_rules import strike_total_duration
        dur = strike_total_duration("punch", w.combo_step, w.attack_momentum,
                                    landed=bool(w.attack_has_hit or w.attack_hit_ids))
        p = min(1.0, t / max(0.05, dur))
        kind = strike_kind(w)
        act = STRIKE_POSES.get(kind, STRIKE_POSES["punch"])(p, w)
        lo = _LOCO.get(id(w))
        if kind in LAYER_STRIKES and lo is not None and math.hypot(lo["vx"], lo["vy"]) > 10.0:
            # RC7: throwing hands on the move: legs keep walking, the upper body strikes
            ph = (lo["dist"] / poses.WALK_CYCLE_IN) % 1.0
            return layer_upper(poses.stalk(ph, getattr(sim, "match_elapsed", t) if sim else t, _seed_of(w)), act)
        return act
    if st == "kick":
        from combat_rules import strike_total_duration
        dur = strike_total_duration("kick", 0, w.attack_momentum, landed=bool(w.attack_has_hit or w.attack_hit_ids))
        p = min(1.0, t / max(0.05, dur))
        return STRIKE_POSES.get(strike_kind(w), STRIKE_POSES["kick"])(p, w)
    if st == "corner_stun":
        clock_t = getattr(sim, "match_elapsed", t) if sim is not None else t
        j = poses.corner_slump(clock_t, wear_of(w))
        if t < 0.4:          # the blow that put him there still rocks him
            j = poses.lerp_pose(poses.chop_sell(min(1.0, t / 0.4)), j, min(1.0, t / 0.4))
        return j
    if st == "hit":
        side = 1.0
        att = getattr(w, "last_attacker", None)
        kind = strike_kind(att) if att is not None else "punch"
        if att is not None:
            # turn away from the side the blow came from
            f3 = to_3d_facing(w.facing_angle)
            ax, ay, _ = to_inches(att.x, att.y)
            wx, wy, _ = to_inches(w.x, w.y)
            side = 1.0 if (ax - wx) * math.sin(f3) - (ay - wy) * math.cos(f3) < 0 else -1.0
        p = min(1.0, t / 0.40)
        if kind == "chop":
            return poses.chop_sell(p, side)
        if kind in ("kick", "shoulder_tackle"):
            return poses.body_hit(p, side, 1.0)
        power = 1.0 if kind in ("big_boot", "superkick", "haymaker", "lariat", "forearm", "axe_handle") else 0.75
        return poses.hit_react(p, side, power)
    if st == "dizzy":
        return poses.dizzy(t * 0.5)
    if st in ("taunt", "celebrate", "victory"):
        clip_t = poses.taunt_clip(getattr(w, "roster_id", ""), _seed_of(w))
        arms_up = poses.pose(lean=-4, legs=((4, 8), (-4, 6)), arms=((165, 30, 20), (160, 34, 24)), stance_w=7, head_pitch=-14)
        if st != "taunt":
            return poses.celebrate(clip_t, t, arms_up)     # WRC6.3: arms up, the captured taunt in the body
        j = poses.taunt(clip_t, t)
        return j if j is not None else arms_up
    if st == "stomp":
        return poses.kick(min(1.0, t / 0.4))
    if st in ("elbow_drop", "leg_drop", "knee_drop", "fist_drop"):
        from render3d import move_poses as MP
        return MP.drop_pose(st, w.z / PX_PER_IN)
    k = wear_of(w)
    clock = getattr(sim, "match_elapsed", t) if sim is not None else t
    seed = _seed_of(w)
    if getattr(w, "role", "") == "apron" and st in ("idle", "walk", "block", ""):
        reach = 0.0
        if sim is not None:
            for o in sim.wrestlers:
                if o.role == "active" and getattr(o, "team_id", -1) == getattr(w, "team_id", -2) and                         math.hypot(o.x - w.x, o.y - w.y) < 120.0:
                    reach = 1.0
        return poses.apron_hold(clock, reach)
    stand = poses.hurt_stance(k, clock, seed)
    if sim is not None and st in ("idle", "walk") and clock < 2.4:
        # RC11 bell intro: play to the crowd, then square up
        from render3d.feel import INTRO_SECONDS
        stand = poses.post_move_pose("finisher" if seed % 2 else "strong", 2.4 - clock, 2.4, seed)
    m = getattr(sim, "match", None) if sim is not None else None
    if m is not None and getattr(m, "is_victory", False) and getattr(m, "winner", None) is w:
        return poses.post_move_pose("finisher", 1.0 + 0.2 * math.sin(clock * 2.0), 2.2, seed)
    from render3d import mocap as _mc
    if k < 0.5 and _mc.available("guard"):
        # RC7: a touch of captured guard motion in the arms / head keeps the idle organic
        g = _mc.sample("guard", (clock + seed % 7) / max(0.1, _mc.duration("guard")))
        stand = layer_upper(stand, poses.lerp_pose(stand, layer_upper(stand, g), 1.0), 0.22 * (1.0 - 2.0 * k))
    beat = getattr(w, "post_move_beat", 0.0)
    if beat > 0.0 and st in ("idle", "walk"):
        from sim_grapple import BEAT_SECONDS
        kind = getattr(w, "post_move_kind", "medium")
        stand = poses.post_move_pose(kind, beat, BEAT_SECONDS.get(kind, 1.0), seed)
    if st not in ("walk", "idle", "block"):
        return stand
    # Locomotion from the body's REAL travel (collisions can stop a wrestler who is still being
    # driven), blended with the stance by actual speed: no moonwalking, no pops on start / stop.
    lo = _LOCO.get(id(w))
    if lo is None:
        return stand
    speed = math.hypot(lo["vx"], lo["vy"])
    weight = max(0.0, min(1.0, (speed - 3.0) / 16.0))
    turning = max(0.0, min(1.0, (abs(lo.get("turn", 0.0)) - 0.5) / 1.5))
    if weight <= 0.0 and turning > 0.0:
        # Turning on the spot: step around instead of spinning on planted feet.
        ph = (lo["turn_dist"] / 9.0) % 2.0
        j = dict(stand)
        for side, start in (("L", 0.0), ("R", 1.0)):
            u = ph - start
            if 0.0 <= u < 0.8:
                kk = math.sin(math.pi * u / 0.8) * turning
                j = poses._move_joints(j, ("an" + side, "to" + side), dz=1.8 * kk)
                j = poses._move_joints(j, ("kn" + side,), dy=1.0 * kk, dz=1.0 * kk)
        return poses._upper_shift(j, dz=-0.5 * turning)
    if weight <= 0.0:
        return stand
    weight = weight * weight * (3.0 - 2.0 * weight)
    f3 = to_3d_facing(w.facing_angle)
    along = lo["vx"] * math.cos(f3) + lo["vy"] * math.sin(f3)
    side = lo["vx"] * math.sin(f3) - lo["vy"] * math.cos(f3)
    dist_in = lo["dist"]
    if k < 0.6 and abs(side) > abs(along) * 1.1:
        moving = poses.side_shuffle(dist_in / poses.SHUFFLE_STRIDE_IN, 1 if side > 0 else -1, clock, seed)
        if k > 0.05:
            moving = poses.lerp_pose(moving, stand, k * 0.8)
    else:
        ph = (dist_in / poses.WALK_CYCLE_IN) % 1.0
        if along < 0.0:
            ph = 1.0 - ph
        guard = max(0.0, min(1.0, (90.0 - _opponent_dist_in(w, sim)) / 40.0)) if sim is not None else 1.0
        if k < 0.35:
            moving = poses.lerp_pose(poses.stalk(ph, clock, seed, guard=guard),
                                     poses.hurt_walk(ph, k, clock, getattr(w, "sell_zone", None), seed), k / 0.35)
        else:
            moving = poses.hurt_walk(ph, k, clock, getattr(w, "sell_zone", None), seed)
    j = poses.lerp_pose(stand, moving, weight)
    # lean into the travel
    lean = min(1.0, speed / 45.0) * weight
    if lean > 0.0 and abs(along) > 1e-3:
        sgn = 1.0 if along > 0 else -0.5
        j = poses._move_joints(j, ("chest", "neck", "head", "shL", "shR"), dy=2.2 * lean * sgn)
    return j


# Real displacement per wrestler (inches, 3D frame), updated once per sim tick.
_LOCO: dict = {}
_LOCO_TICK = [-1]


def _update_loco(sim) -> None:
    tick = int(getattr(getattr(sim, "clock", None), "tick", 0))
    if tick == _LOCO_TICK[0]:
        return
    steps = tick - _LOCO_TICK[0] if _LOCO_TICK[0] >= 0 else 1
    _LOCO_TICK[0] = tick
    dt = max(1, min(steps, 6)) / 60.0
    for w in sim.wrestlers:
        x, y, _ = to_inches(w.x, w.y)
        lo = _LOCO.get(id(w))
        f3 = to_3d_facing(w.facing_angle)
        if lo is None or steps <= 0 or steps > 30:
            _LOCO[id(w)] = {"x": x, "y": y, "vx": 0.0, "vy": 0.0, "dist": 0.0, "f": f3, "turn": 0.0, "turn_dist": 0.0}
            continue
        df = (f3 - lo.get("f", f3) + math.pi) % (2.0 * math.pi) - math.pi
        lo["f"] = f3
        a_t = 1.0 - math.exp(-dt / 0.10)
        lo["turn"] += (df / dt - lo["turn"]) * a_t
        lo["turn_dist"] += abs(df) * 11.0          # feet travel ~11 in from the pivot
        dx, dy = x - lo["x"], y - lo["y"]
        if math.hypot(dx, dy) > 40.0:          # teleport (spawn, tag, reset): no stride
            dx = dy = 0.0
        a = 1.0 - math.exp(-dt / 0.08)
        lo["vx"] += (dx / dt - lo["vx"]) * a
        lo["vy"] += (dy / dt - lo["vy"]) * a
        lo["dist"] += math.hypot(dx, dy)
        lo["x"], lo["y"] = x, y


# ---------------------------------------------------------------------------------------------
# RC2 foot grounding: feet pinned to the mat in world space; a foot that drifts too far from where
# the pose wants it takes a quick lifted step instead of sliding. One foot steps at a time.
# ---------------------------------------------------------------------------------------------
PLANT_STATES = ("idle", "block", "grapple", "hit", "punch", "taunt", "corner_stun", "walk", "throw_atk", "paired")
STEP_TRIGGER_IN = 5.0
STEP_TICKS = 10
STEP_LIFT_IN = 2.4
_FEET: dict = {}


def plant_feet(sim, actors_by_w: dict) -> None:
    from render3d import move_poses as MP
    tick = int(getattr(getattr(sim, "clock", None), "tick", 0))
    for w, a in actors_by_w.items():
        lo = _LOCO.get(id(w))
        speed = math.hypot(lo["vx"], lo["vy"]) if lo else 0.0
        st = str(getattr(w, "state", ""))
        standing = a.joints["pelvis"][2] > 24.0
        if (st not in PLANT_STATES and a.extra.get("role") != "atk") or not standing                 or (w.outside_ring and st != "idle") or (st == "walk" and speed > 8.0):
            _FEET.pop(id(w), None)
            continue
        fs = _FEET.setdefault(id(w), {})
        base_z = a.z + RS.MAT_H
        wj = MP.world_joints(a.joints, a.x, a.y, base_z, a.facing, a.look.scale)
        j = dict(a.joints)
        stepping = [s for s in ("L", "R") if fs.get(s, {}).get("t0") is not None]
        for side in ("L", "R"):
            an, to, kn = "an" + side, "to" + side, "kn" + side
            want = wj[an]
            pose_lifted = want[2] - base_z > 4.0          # the pose itself is stepping / kicking
            f = fs.get(side)
            if f is None or pose_lifted or abs(f.get("tick", tick) - tick) > 20:
                fs[side] = {"pin": (want[0], want[1]), "t0": None, "tick": tick}
                continue
            f["tick"] = tick
            if f["t0"] is not None:
                k = min(1.0, (tick - f["t0"]) / STEP_TICKS)
                x0, y0 = f["from"]
                cur = (x0 + (want[0] - x0) * k, y0 + (want[1] - y0) * k)
                lift = STEP_LIFT_IN * math.sin(math.pi * k)
                if k >= 1.0:
                    f["pin"], f["t0"] = (want[0], want[1]), None
            else:
                drift = math.hypot(want[0] - f["pin"][0], want[1] - f["pin"][1])
                if drift > STEP_TRIGGER_IN and not [s for s in stepping if s != side]:
                    f["from"], f["t0"] = f["pin"], tick
                    stepping.append(side)
                cur, lift = f["pin"], 0.0
            tgt = MP.to_figure((cur[0], cur[1], want[2]), a.x, a.y, base_z, a.facing, a.look.scale)
            old = j[an]
            d = (tgt[0] - old[0], tgt[1] - old[1], lift)
            j[an] = (old[0] + d[0], old[1] + d[1], old[2] + d[2])
            q = j[to]
            j[to] = (q[0] + d[0], q[1] + d[1], q[2] + d[2])
            q = j[kn]
            j[kn] = (q[0] + d[0] * 0.55, q[1] + d[1] * 0.55, q[2] + d[2] * 0.6)
        a.joints = j


# ---------------------------------------------------------------------------------------------
# RC1 body collision: capsules per body; limbs and heads pushed out of the other bodies.
# ---------------------------------------------------------------------------------------------
_CAPS = (("pelvis", "neck", 7.2), ("head", "head", 4.6), ("hipL", "knL", 3.6), ("hipR", "knR", 3.6),
         ("knL", "anL", 2.6), ("knR", "anR", 2.6), ("shL", "elL", 2.7), ("shR", "elR", 2.7))
# joint -> (radius, parent to drag along, parent share)
_PROBES = {"head": (4.4, "neck", 0.5), "elL": (2.4, None, 0.0), "elR": (2.4, None, 0.0),
           "haL": (1.8, "elL", 0.5), "haR": (1.8, "elR", 0.5), "knL": (2.6, None, 0.0), "knR": (2.6, None, 0.0),
           "anL": (2.4, "knL", 0.5), "anR": (2.4, "knR", 0.5), "toL": (1.4, "anL", 0.6), "toR": (1.4, "anR", 0.6)}
_GRIP_STATES = ("grapple", "paired", "throw_atk", "throw_vic", "pin", "pinned", "sub", "submission")
CONTACT_MAX_PASSES = 2


def _seg_closest(p, a, b):
    ab = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    L2 = ab[0] * ab[0] + ab[1] * ab[1] + ab[2] * ab[2]
    if L2 < 1e-9:
        return a
    t = ((p[0] - a[0]) * ab[0] + (p[1] - a[1]) * ab[1] + (p[2] - a[2]) * ab[2]) / L2
    t = max(0.0, min(1.0, t))
    return (a[0] + ab[0] * t, a[1] + ab[1] * t, a[2] + ab[2] * t)


def separate_bodies(sim, actors_by_w: dict, stats: dict | None = None) -> None:
    """Push knees, feet, elbows, heads (and free hands) of every body out of the other bodies'
    capsules. Hands that are gripping (tie-ups, moves, pins, hand-fighting) keep their contact.
    Two passes, so a limb pushed out of one capsule into a neighbour is settled too."""
    for _ in range(CONTACT_MAX_PASSES):
        _separate_once(sim, actors_by_w, stats)


def _separate_once(sim, actors_by_w: dict, stats: dict | None = None) -> None:
    from render3d import move_poses as MP
    items = [(w, a) for w, a in actors_by_w.items() if a is not None]
    if len(items) < 2:
        return
    worlds = {id(a): MP.world_joints(a.joints, a.x, a.y, a.z + RS.MAT_H, a.facing, a.look.scale) for _, a in items}
    for w, a in items:
        grip = str(getattr(w, "state", "")) in _GRIP_STATES or str(getattr(w, "state", "")) in ("idle", "walk", "block")
        wa = worlds[id(a)]
        changed = {}
        for v, b in items:
            if b is a or math.hypot(a.x - b.x, a.y - b.y) > 80.0:
                continue
            wb = worlds[id(b)]
            sc = b.look.scale
            for name, (rad, parent, share) in _PROBES.items():
                if name.startswith("ha") and grip:
                    continue
                p = changed.get(name, wa[name])
                for j0, j1, cr in _CAPS:
                    c = _seg_closest(p, wb[j0], wb[j1])
                    d = (p[0] - c[0], p[1] - c[1], p[2] - c[2])
                    dist = math.sqrt(d[0] * d[0] + d[1] * d[1] + d[2] * d[2])
                    need = rad + cr * sc
                    if dist >= need:
                        continue
                    if dist < 1e-4:
                        d, dist = (0.0, 0.0, 1.0), 1.0
                    push = need - dist
                    p = (p[0] + d[0] / dist * push, p[1] + d[1] / dist * push, p[2] + d[2] / dist * push)
                    if stats is not None:
                        stats["pushes"] = stats.get("pushes", 0) + 1
                        stats["depth"] = max(stats.get("depth", 0.0), push)
                if p != wa[name]:
                    changed[name] = p
        if not changed:
            continue
        j = dict(a.joints)
        for name, p in changed.items():
            rad, parent, share = _PROBES[name]
            fig = MP.to_figure(p, a.x, a.y, a.z + RS.MAT_H, a.facing, a.look.scale)
            old = j[name]
            delta = (fig[0] - old[0], fig[1] - old[1], max(fig[2], 0.6) - old[2])
            j[name] = (old[0] + delta[0], old[1] + delta[1], old[2] + delta[2])
            if parent and parent not in changed:
                q = j[parent]
                j[parent] = (q[0] + delta[0] * share, q[1] + delta[1] * share, q[2] + delta[2] * share)
        a.joints = j


def _aim_strikes(sim, actors_by_w: dict) -> None:
    """Guide the punching fist onto the opponent's jaw around contact (IK blend, peaks at p 0.28)."""
    from render3d import move_poses as MP
    from combat_rules import strike_total_duration
    for w, a in actors_by_w.items():
        if str(w.state) != "punch" or getattr(w, "attack_momentum", False) \
                or strike_kind(w) not in ("punch", "punch_l", "haymaker"):
            continue
        dur = strike_total_duration("punch", w.combo_step, w.attack_momentum, landed=bool(w.attack_has_hit or w.attack_hit_ids))
        p = w.state_time / max(0.05, dur)
        k = max(0.0, 1.0 - abs(p - 0.28) / 0.14)
        if k <= 0.0:
            continue
        best, bd = None, 1e9
        for o, b in actors_by_w.items():
            if o is w:
                continue
            d = math.hypot(a.x - b.x, a.y - b.y)
            if d < bd:
                best, bd = b, d
        if best is None or bd > 48.0:
            continue
        ow = MP.world_joints(best.joints, best.x, best.y, best.z + RS.MAT_H, best.facing, best.look.scale)
        jaw = tuple(ow["head"][i] * 0.7 + ow["neck"][i] * 0.3 for i in range(3))
        tgt = MP.to_figure(jaw, a.x, a.y, a.z + RS.MAT_H, a.facing, a.look.scale)
        side = "L" if strike_kind(w) == "punch_l" else "R"
        j = dict(a.joints)
        sh = j["sh" + side]
        dd = math.dist(sh, tgt)
        if dd > 24.5:
            tgt = tuple(sh[i] + (tgt[i] - sh[i]) * 24.5 / dd for i in range(3))
        kk = k * k * (3.0 - 2.0 * k)
        hand = tuple(j["ha" + side][i] + (tgt[i] - j["ha" + side][i]) * kk for i in range(3))
        sg = -1.0 if side == "L" else 1.0
        elbow_t = ((sh[0] + hand[0]) / 2 + sg * 2.0, (sh[1] + hand[1]) / 2 - 1.0, (sh[2] + hand[2]) / 2 - 1.5)
        j["ha" + side] = hand
        j["el" + side] = tuple(j["el" + side][i] + (elbow_t[i] - j["el" + side][i]) * kk for i in range(3))
        a.joints = j


# Hand-fighting at contact range: free hands reach for the opponent's collar and arm, trading
# grips, bodies leaning in. Only for standing wrestlers who are not in a move / tie-up.
CONTACT_FAR, CONTACT_NEAR = 38.0, 24.0
_STANDING = ("idle", "walk", "block")


def _hand_fight(sim, actors_by_w: dict) -> None:
    from render3d import move_poses as MP
    busy = set()
    for it in getattr(sim.match, "interactions", ()):
        if not it.done:
            busy.update((id(it.winner), id(it.loser), id(getattr(it, "attacker", None)), id(getattr(it, "defender", None))))
    ws = [w for w in actors_by_w if w.role == "active" and str(w.state) in _STANDING and id(w) not in busy
          and not w.outside_ring]
    t = float(getattr(sim, "match_elapsed", 0.0))
    for w in ws:
        best, bd = None, 1e9
        for o in ws:
            if o is w:
                continue
            a, b = actors_by_w[w], actors_by_w[o]
            d = math.hypot(a.x - b.x, a.y - b.y)
            if d < bd:
                best, bd = o, d
        if best is None or bd > CONTACT_FAR:
            continue
        a, b = actors_by_w[w], actors_by_w[best]
        to_o = math.atan2(b.y - a.y, b.x - a.x)
        if abs((to_o - a.facing + math.pi) % (2 * math.pi) - math.pi) > 1.0:
            continue                                     # not facing them
        k = (CONTACT_FAR - bd) / (CONTACT_FAR - CONTACT_NEAR)
        k = max(0.0, min(1.0, k))
        k = k * k * (3.0 - 2.0 * k)
        ow = MP.world_joints(b.joints, b.x, b.y, b.z + RS.MAT_H, b.facing, b.look.scale)
        seed = _seed_of(w) % 97
        j = dict(a.joints)
        # lean in
        for n, sh in (("chest", 1.4), ("neck", 2.0), ("head", 2.4), ("shL", 1.6), ("shR", 1.6)):
            x, y, z = j[n]
            j[n] = (x, y + sh * k, z - 0.4 * sh * k)
        for side, sgn, phase in (("L", -1.0, 0.0), ("R", 1.0, 1.7)):
            u = t * (1.25 + 0.15 * (seed % 5)) + phase + seed
            pick = int(u) % 3
            targets = (("neck", "shL" if side == "R" else "shR"), ("elL" if side == "R" else "elR", "shL"),
                       ("shR" if side == "R" else "shL", "chest"))[pick]
            mix = 0.5 + 0.5 * math.sin(u * math.pi)
            p0, p1 = ow[targets[0]], ow[targets[1]]
            tgt_w = tuple(p0[i] + (p1[i] - p0[i]) * mix for i in range(3))
            tgt = MP.to_figure(tgt_w, a.x, a.y, a.z + RS.MAT_H, a.facing, a.look.scale)
            sh = j["sh" + side]
            reach = 22.5
            dd = math.dist(sh, tgt)
            if dd > reach:
                f = reach / dd
                tgt = tuple(sh[i] + (tgt[i] - sh[i]) * f for i in range(3))
            hk = k * (0.55 + 0.45 * math.sin(u * 2.1) ** 2)        # grips come and go
            hand = tuple(j["ha" + side][i] + (tgt[i] - j["ha" + side][i]) * hk for i in range(3))
            elbow_t = ((sh[0] + hand[0]) / 2 + sgn * 4.5, (sh[1] + hand[1]) / 2 - 1.5, (sh[2] + hand[2]) / 2 - 4.0)
            j["ha" + side] = hand
            j["el" + side] = tuple(j["el" + side][i] + (elbow_t[i] - j["el" + side][i]) * hk for i in range(3))
        a.joints = j


# ---------------------------------------------------------------------------------------------
# RC5: which strike a wrestler throws (sim variant first, then the legend's strike flavour)
# ---------------------------------------------------------------------------------------------
def strike_kind(w) -> str:
    if w is None:
        return "punch"
    st = str(getattr(w, "state", ""))
    sv = str(getattr(w, "strike_variant", "") or "")
    fl = {k: str(v).upper() for k, v in (getattr(w, "strike_flavor", None) or {}).items()}
    if st == "kick":
        if sv.startswith("big_boot"):
            return "big_boot"
        if sv == "shblock":
            return "shoulder_tackle"
        if "SUPERKICK" in fl.get("kick", ""):
            return "superkick"
        if "BOOT" in fl.get("kick", ""):
            return "big_boot"
        return "kick"
    if st != "punch":
        return "punch"
    if getattr(w, "attack_momentum", False):
        r = fl.get("running_punch", "")
        if "FOREARM" in r:
            return "forearm"
        if "AXE HANDLE" in r:
            return "axe_handle"
        if "TACKLE" in r or "PRESS" in r:
            return "shoulder_tackle"
        if "BOOT" in r:
            return "big_boot"
        return "lariat"
    if sv in ("chop", "chop_corner"):
        return "chop"
    step = int(getattr(w, "combo_step", 0)) % 3
    if step == 2:
        h = fl.get("haymaker", "")
        if "CHOP" in h:
            return "chop"
        if "UPPERCUT" in h or "FOREARM" in h:
            return "forearm"
        return "haymaker"
    return "punch_l" if step == 0 else "punch"


STRIKE_POSES = {
    "punch": lambda p, w: poses.wrestling_punch(p, "R", 0.8),
    "punch_l": lambda p, w: poses.wrestling_punch(p, "L", 0.6),
    "haymaker": lambda p, w: poses.haymaker(p),
    "chop": lambda p, w: poses.chop(p),
    "forearm": lambda p, w: poses.forearm(p),
    "lariat": lambda p, w: poses.lariat(p),
    "axe_handle": lambda p, w: poses.axe_handle(p),
    "shoulder_tackle": lambda p, w: poses.shoulder_tackle(p),
    "big_boot": lambda p, w: poses.big_boot(p),
    "superkick": lambda p, w: poses.superkick(p),
    "kick": lambda p, w: poses.kick(p),
}


_SEEDS: dict = {}


def _seed_of(w) -> int:
    key = str(getattr(w, "roster_id", "") or getattr(w, "name", "x"))
    s = _SEEDS.get(key)
    if s is None:
        import zlib
        s = _SEEDS[key] = zlib.crc32(key.encode("utf-8"))
    return s


# Pose smoothing: every displayed pose eases toward the newly computed one, so state changes
# (idle -> walk -> shuffle, strike recoveries, landing into a stance) never pop.
_SMOOTH: dict = {}
SMOOTH_TAU_LOCO = 0.10      # seconds: idle / walking / shuffling
SMOOTH_TAU_ACTION = 0.035   # seconds: strikes, moves, falls (keep their snap)
_LOCO_STATES = ("idle", "walk", "block", "")


# RC7 transition fades (seconds of the exponential ease) by (from-group, to-group)
_GROUP = {"idle": "loco", "walk": "loco", "block": "loco", "": "loco",
          "punch": "strike", "kick": "strike", "stomp": "strike", "taunt": "strike",
          "hit": "react", "corner_stun": "react", "dizzy": "react",
          "down": "ground", "floor_flat": "ground", "kneel": "ground", "fall": "ground", "bumped": "ground",
          "getup": "rise", "grapple": "tie", "paired": "tie"}
FADE = {("loco", "strike"): 0.025, ("strike", "loco"): 0.11, ("loco", "react"): 0.02, ("react", "loco"): 0.13,
        ("ground", "rise"): 0.06, ("rise", "loco"): 0.12, ("loco", "tie"): 0.09, ("tie", "loco"): 0.10,
        ("strike", "react"): 0.02, ("loco", "loco"): SMOOTH_TAU_LOCO}
_LAST_GROUP: dict = {}
UPPER_JOINTS = ("belly", "chest", "neck", "head", "shL", "shR", "elL", "elR", "haL", "haR")
LAYER_STRIKES = ("punch", "punch_l", "haymaker", "chop", "forearm", "axe_handle")


def layer_upper(lower: dict, upper: dict, weight: float = 1.0) -> dict:
    """RC7: legs and hips from `lower` (locomotion), torso / arms / head from `upper` (an action),
    the upper body re-rooted on the lower body's pelvis."""
    dx = lower["pelvis"][0] - upper["pelvis"][0]
    dy = lower["pelvis"][1] - upper["pelvis"][1]
    dz = lower["pelvis"][2] - upper["pelvis"][2]
    out = dict(lower)
    for n in UPPER_JOINTS:
        u = upper[n]
        moved = (u[0] + dx, u[1] + dy, u[2] + dz)
        lo = lower[n]
        out[n] = tuple(lo[i] + (moved[i] - lo[i]) * weight for i in range(3))
    return out


def smoothed_pose(w, sim, target):
    tick = int(getattr(getattr(sim, "clock", None), "tick", 0)) if sim is not None else 0
    prev = _SMOOTH.get(id(w))
    st = str(getattr(w, "state", ""))
    grp = _GROUP.get(st, "action")
    last = _LAST_GROUP.get(id(w), grp)
    _LAST_GROUP[id(w)] = grp
    if grp != last:
        _LAST_GROUP[("fade", id(w))] = FADE.get((last, grp), SMOOTH_TAU_ACTION)
        _LAST_GROUP[("since", id(w))] = tick
    if prev is None or prev[1] > tick or tick - prev[1] > 30 or prev[0].keys() != target.keys():
        _SMOOTH[id(w)] = (target, tick)
        return target
    dt = (tick - prev[1]) / 60.0
    if dt <= 0.0:
        return prev[0]
    from render3d import feel
    if feel.holding(sim, w):
        _SMOOTH[id(w)] = (prev[0], tick)          # impact hold: the frame freezes
        return prev[0]
    tau = SMOOTH_TAU_LOCO if st in _LOCO_STATES else SMOOTH_TAU_ACTION
    since = _LAST_GROUP.get(("since", id(w)))
    if since is not None and tick - since < 24:
        tau = _LAST_GROUP.get(("fade", id(w)), tau)        # transition-specific fade
    a = 1.0 - math.exp(-dt / tau)
    out = poses.lerp_pose(prev[0], target, a)
    _SMOOTH[id(w)] = (out, tick)
    return out


def move_impact_s(move_name: str) -> float:
    """Seconds on a throw's own clock from its start to its primary impact."""
    from grapple_moves_v2 import PAIRED_MOVE_SPECS
    from moves import MOVE_DEFS
    spec = PAIRED_MOVE_SPECS.get(move_name)
    if spec is not None and spec.primary_impact_tick:
        return max(0.05, spec.primary_impact_tick / 60.0)
    md = MOVE_DEFS.get(move_name, {})
    return max(0.05, float(md.get("impact_t", 0.5)) * float(md.get("dur", 1.0)))


def move_progress(it) -> float:
    """0 at the throw's start, 1 at its primary impact."""
    return it.timer / move_impact_s(it.move_name)


def _xf(w):
    x, y, z = to_inches(w.x, w.y, w.z)
    if w.outside_ring:
        z -= RS.MAT_H
    return x, y, z, to_3d_facing(w.facing_angle)


def _throw_origin_xf(it):
    """Authoritative throw-start world frame shared with `sim_grapple.land_on_choreography`."""
    orig = getattr(it, "_choreo_origin", None)
    atk = getattr(it, "winner", None)
    if orig is not None and atk is not None:
        ox_px, oy_px, of_sim = orig
        x, y, z = to_inches(ox_px, oy_px, 0.0)
        if atk.outside_ring:
            z -= RS.MAT_H
        return x, y, z, to_3d_facing(of_sim)
    return _xf(atk)


def _throw_pairs(sim) -> dict:
    """{id(wrestler): Actor} for both bodies of every paired move in its throw phase."""
    from render3d import move_poses as MP
    out = {}
    for it in getattr(sim.match, "interactions", ()):
        mf = getattr(it, "last_move_frame", None)
        if it.done or it.kind != "grapple" or it.phase != "throw" or mf is None:
            continue
        atk, vic = it.winner, it.loser
        if atk is None or vic is None:
            continue
        prog = move_progress(it)
        t = getattr(sim, "match_elapsed", 0.0)
        from render3d import choreo, recovery
        if choreo.keys_for(it.move_name) and not getattr(it, "defender_released", False):
            pair = choreo.actors(it.move_name, prog, _xf(atk), _xf(vic), look_for(atk), look_for(vic),
                                 sweat=(min(0.85, 0.12 + atk.damage / 120.0), min(0.85, 0.12 + vic.damage / 120.0)),
                                 live_atk=poses.hurt_stance(wear_of(atk), t, _seed_of(atk)),
                                 live_vic=recovery.MM.lie(0.0, wear_of(vic), recovery._seed(vic)), t=t)
            if pair is not None:
                out[id(atk)], out[id(vic)] = pair
                continue
        v_cls = MP.classify(mf.vic_pose, "vic")
        vj = MP.victim_pose(v_cls, it.move_name, prog, t)
        vx, vy, vz, vf = _xf(vic)
        vlook = look_for(vic)
        if not getattr(it, "defender_released", False):
            out[id(vic)] = Actor(vlook, vj, vx, vy, vz, vf, extra={"sweat": min(0.85, 0.12 + vic.damage / 120.0)})
        a_cls = MP.classify(mf.atk_pose, "atk")
        aj = MP.attacker_pose(a_cls, t, victim_high=vic.z > 30.0)
        if a_cls in ("atk_lift", "atk_grip"):
            from render3d import feel
            dip = feel.lift_dip(prog)
            if dip:
                aj = poses._upper_shift(aj, dz=dip)
        ax, ay, az, af = _xf(atk)
        alook = look_for(atk)
        grip = getattr(mf, "grip", "none")
        if grip == "none" and a_cls in ("atk_lift", "atk_grip"):
            grip = MP.LIFT_GRIP
        if grip != "none" and id(vic) in out:
            vw = MP.world_joints(vj, vx, vy, vz + RS.MAT_H, vf, vlook.scale)
            aj = MP.apply_grip(aj, (ax, ay, az + RS.MAT_H, af, alook.scale), vw, grip)
        out[id(atk)] = Actor(alook, aj, ax, ay, az, af, extra={"sweat": min(0.85, 0.12 + atk.damage / 120.0)})
    t = getattr(sim, "match_elapsed", 0.0)
    for it in getattr(sim.match, "interactions", ()):
        if it.done or it.actor is None or it.victim is None or it.kind not in ("pin", "submission", "pullup"):
            continue
        atk, vic = it.actor, it.victim
        vx, vy, vz, vf = _xf(vic)
        ax, ay, az, af = _xf(atk)
        vlook, alook = look_for(vic), look_for(atk)
        if it.kind == "pin":
            vj, aj, pts = MP.cover_poses()
        elif it.kind == "submission":
            vj, aj, pts, _off = MP.hold_poses(it.move_name, t)
        else:
            vj, aj, pts = MP.pull_poses(it.timer / 0.44)
        vw = MP.world_joints(vj, vx, vy, vz + RS.MAT_H, vf, vlook.scale)
        MP.GRIP_POINTS["_hold"] = pts
        aj = MP.apply_grip(aj, (ax, ay, az + RS.MAT_H, af, alook.scale), vw, "_hold")
        out[id(vic)] = Actor(vlook, vj, vx, vy, vz, vf, extra={"sweat": min(0.85, 0.12 + vic.damage / 120.0)})
        out[id(atk)] = Actor(alook, aj, ax, ay, az, af, extra={"sweat": min(0.85, 0.12 + atk.damage / 120.0)})
    return out


def actors_for(sim) -> list[Actor]:
    from render3d import feel
    feel.update(sim)
    _update_loco(sim)
    out = []
    by_w = {}
    all_w = {}
    paired = _throw_pairs(sim)
    for w in sim.wrestlers:
        falling_out = w.role == "eliminated" and w.state in ("fall", "down", "getup") and w.outside_ring
        in_chamber_pod = (w.role == "pod" and str(getattr(sim, "match_mode", "")) == "ELIMINATION CHAMBER")
        if in_chamber_pod:
            px, py, pz, pf = _chamber_pod_xf(w, sim)
            pj = _chamber_pod_pose(w, sim)
            out.append(Actor(look_for(w), pj, px, py, pz - RS.MAT_H, pf, extra={"sweat": 0.10}))
            continue
        if w.role not in ("active", "apron", "entering") and not falling_out:
            continue
        if id(w) in paired:
            act = paired[id(w)]
            act.joints = feel.post(sim, w, smoothed_pose(w, sim, act.joints), act.facing)
            out.append(act)
            all_w[w] = act
            continue
        x, y, z = to_inches(w.x, w.y, w.z)
        # Ringside: the sim's floor is MAT_H below the mat surface the renderer stands bodies on.
        if w.outside_ring:
            z -= RS.MAT_H
        f3 = to_3d_facing(w.facing_angle)
        act = Actor(look_for(w), feel.post(sim, w, smoothed_pose(w, sim, pose_for(w, sim)), f3), x, y, z, f3,
                    extra={"sweat": min(0.85, 0.12 + w.damage / 120.0)})
        by_w[w] = act
        all_w[w] = act
        out.append(act)
    _hand_fight(sim, by_w)
    _aim_strikes(sim, by_w)
    plant_feet(sim, {w: a for w, a in all_w.items() if a.extra.get("role") != "vic"})
    separate_bodies(sim, all_w)
    ra = ref_actor(sim)
    if ra is not None:
        out.append(ra)
    ma = manager_actor(sim)
    if ma is not None:
        out.append(ma)
    return out


def _chamber_pod_xf(w, sim) -> tuple[float, float, float, float]:
    """WRC19.1: World (x, y, z_floor, facing) for a waiting wrestler inside an Elimination Chamber corner pod."""
    from render3d import arena as _arena
    pidx = int(getattr(w, "pod_index", -1))
    if pidx < 0:
        pods = [q for q in getattr(sim, "wrestlers", ()) if getattr(q, "role", "") == "pod"]
        pidx = pods.index(w) if w in pods else 0
    px, py = _arena.CHAMBER_POD_POSITIONS[pidx % len(_arena.CHAMBER_POD_POSITIONS)]
    t = float(getattr(sim, "match_elapsed", 0.0))
    seed = _seed_of(w)
    # Subtle side-to-side restless sway inside the plexiglass booth
    ang = math.atan2(-py, -px)
    rx, ry = -math.sin(ang), math.cos(ang)
    sway = math.sin(t * 1.45 + seed * 0.37) * 4.5
    return px + rx * sway, py + ry * sway, float(_arena.CHAMBER_FLOOR_Z), ang


def _chamber_pod_pose(w, sim):
    """WRC19.1: Restless waiting / glass-pounding taunt pose for an entrant locked in a Chamber pod."""
    t = float(getattr(sim, "match_elapsed", 0.0))
    seed = _seed_of(w)
    cycle = (t + (seed % 7) * 0.85) % 6.0
    if cycle > 4.2:
        # Pounding / fist-pumping eager to break out of the pod
        pump = math.sin((cycle - 4.2) * 8.5)
        return poses.pose(
            lean=10.0,
            legs=((10.0, 18.0), (-6.0, 14.0)),
            arms=((126.0 + 24.0 * pump, 22.0, 32.0), (118.0 - 20.0 * pump, 26.0, 36.0)),
            stance_w=7.5,
            head_pitch=-8.0,
        )
    # Alert athletic waiting stance looking straight into the ring
    bob = math.sin(t * 2.4 + seed) * 5.0
    return poses.pose(
        lean=6.0,
        legs=((8.0, 16.0), (-5.0, 12.0)),
        arms=((46.0 + bob, 18.0, 62.0), (42.0 - bob, 18.0, 64.0)),
        stance_w=6.5,
        head_pitch=-4.0,
    )


def manager_position(sim) -> tuple[float, float, float, float]:
    """WRC19.3: Unobstructed camera-side ringside position & facing (toward ring action) for P1's Career Manager."""
    t = float(getattr(sim, "match_elapsed", 0.0))
    mode = str(getattr(sim, "match_mode", ""))
    if mode == "ELIMINATION CHAMBER":
        base_x = -124.0 + math.sin(t * 0.65) * 8.0
        base_y = -260.0
    else:
        base_x = -106.0 + math.sin(t * 0.65) * 8.0
        base_y = -176.0
    act = [w for w in getattr(sim, "wrestlers", ()) if getattr(w, "role", "") == "active"]
    if act:
        tx = sum(to_inches(w.x, w.y)[0] for w in act) / len(act)
        ty = sum(to_inches(w.x, w.y)[1] for w in act) / len(act)
    else:
        tx, ty = 0.0, 0.0
    facing = math.atan2(ty - base_y, tx - base_x)
    return base_x, base_y, -float(RS.MAT_H), facing


def manager_pose(sim, mgr_id: str):
    """WRC19.3: Reactive 3D ringside manager pose (pin urgency, finisher shock, victory celebration, idle)."""
    t = float(getattr(sim, "match_elapsed", 0.0))
    m = getattr(sim, "match", None)
    # 1. Match victory celebration
    if m is not None and getattr(m, "is_victory", False):
        pump = math.sin(t * 5.5) * 12.0
        return poses.pose(
            lean=-4.0, legs=((5.0, 10.0), (-4.0, 8.0)),
            arms=((162.0 + pump, 28.0, 18.0), (158.0 - pump, 28.0, 18.0)),
            stance_w=6.5, head_pitch=-12.0,
        )
    # 2. Active pinfall or submission: urgent cheering / apron-slapping reaction!
    pin_or_sub = m.active_pin_or_sub() if (m is not None and hasattr(m, "active_pin_or_sub")) else None
    if pin_or_sub is not None:
        beat = math.sin(t * 11.0)
        return poses.pose(
            lean=18.0, legs=((14.0, 26.0), (-8.0, 18.0)),
            arms=((105.0 + 32.0 * beat, 20.0, 42.0), (105.0 - 32.0 * beat, 20.0, 42.0)),
            stance_w=7.5, head_pitch=-10.0,
        )
    # 3. Big spot / knockdown / high crowd heat reaction
    heat = float(getattr(getattr(m, "atmosphere", None), "heat", 0.0) or 0.0)
    big_spot = heat >= 62.0 or any(
        str(getattr(w, "state", "")) in ("fall", "throw_vic", "down") and float(getattr(w, "state_time", 9.0)) < 1.2
        for w in getattr(sim, "wrestlers", ()) if getattr(w, "role", "") == "active"
    )
    if mgr_id == "PAUL_BEARER":
        # Raises the gleaming golden Urn high during big moments!
        lift = 132.0 if big_spot else 76.0 + math.sin(t * 1.8) * 6.0
        return poses.pose(
            lean=2.0, legs=((4.0, 8.0), (-4.0, 8.0)),
            arms=((lift, 12.0, 40.0), (lift, 12.0, 40.0)),
            stance_w=5.5, head_pitch=-8.0 if big_spot else -2.0,
        )
    if mgr_id == "JIMMY_HART":
        # Shouting through the megaphone toward the ring!
        shout = 116.0 + math.sin(t * 6.0) * (14.0 if big_spot else 6.0)
        return poses.pose(
            lean=10.0 if big_spot else 5.0, legs=((8.0, 14.0), (-5.0, 10.0)),
            arms=((shout, 16.0, 56.0), (54.0 + math.sin(t * 4.0) * 18.0, 24.0, 48.0)),
            stance_w=6.0, head_pitch=-6.0,
        )
    if big_spot:
        wave = math.sin(t * 7.5) * 18.0
        return poses.pose(
            lean=8.0, legs=((8.0, 16.0), (-6.0, 12.0)),
            arms=((142.0 + wave, 26.0, 28.0), (138.0 - wave, 26.0, 28.0)),
            stance_w=6.5, head_pitch=-10.0,
        )
    # 4. Ringside idle: subtle encouragement & coaching gestures
    gest = math.sin(t * 2.8) * 14.0
    return poses.pose(
        lean=4.0, legs=((4.0, 9.0), (-4.0, 8.0)),
        arms=((52.0 + gest, 18.0, 66.0), (46.0 - gest * 0.7, 18.0, 68.0)),
        stance_w=5.5, head_pitch=-4.0,
    )


def manager_actor(sim) -> Actor | None:
    """WRC19.3: 3D ringside manager actor when the Career player has hired a manager."""
    mgr_id = str(getattr(sim, "career_manager", "NONE") or "NONE").upper()
    look = MANAGER_LOOKS.get(mgr_id)
    if look is None:
        return None
    mx, my, mz, facing = manager_position(sim)
    return Actor(look, manager_pose(sim, mgr_id), mx, my, mz, facing, extra={"sweat": 0.04, "role": "manager"})


def ref_actor(sim):
    """The 3D referee (RC10): walks with the action, kneels and slaps the count, checks holds."""
    ref = getattr(sim, "ref", None)
    if ref is None:
        return None
    rx, ry, _ = to_inches(ref.x, ref.y)
    act = [w for w in sim.wrestlers if w.role == "active"]
    if act:
        mx = sum(w.x for w in act) / len(act)
        my = sum(w.y for w in act) / len(act)
        fa = math.atan2(my - ref.y, mx - ref.x)
    else:
        fa = 0.0
    return Actor(REF_LOOK, ref_pose(sim, ref), rx, ry, 0.0, to_3d_facing(fa))


# RC10 referee: walks with the action, kneels and slaps the count, crouches to check holds
_REF = {"x": None, "y": None, "dist": 0.0, "v": 0.0}


def ref_pose(sim, ref):
    from combat_rules import PIN_COUNT_1_TIME, PIN_COUNT_2_TIME, PIN_COUNT_3_TIME
    t = float(getattr(sim, "match_elapsed", 0.0))
    rx, ry, _ = to_inches(ref.x, ref.y)
    if _REF["x"] is not None:
        d = math.hypot(rx - _REF["x"], ry - _REF["y"])
        if d < 30.0:
            _REF["dist"] += d
            _REF["v"] += (d * 60.0 - _REF["v"]) * 0.2
    _REF["x"], _REF["y"] = rx, ry
    m = sim.match
    act = m.active_pin_or_sub() if hasattr(m, "active_pin_or_sub") else None
    if act is not None and act.kind == "pin":
        # WRC8.2: the slap lands on the tick the count goes up (the HUD badge, the banner and the
        # count call all fire on it): the hand starts down REF_SWING_S before it
        n = int(getattr(act, "pin_count", 0))
        slaps = (PIN_COUNT_1_TIME, PIN_COUNT_2_TIME, PIN_COUNT_3_TIME)
        last = slaps[n - 1] if 1 <= n <= 3 else None
        nxt = slaps[n] if n < 3 else None
        t_since = (act.timer - last) if last is not None else 1.0 + act.timer
        t_to = (nxt - act.timer) if nxt is not None and not getattr(sim.ref, "is_bumped", False) else None
        return poses.ref_count(t_since, slapping=True, t_to_next=t_to)
    if act is not None and act.kind == "submission":
        return poses.ref_check(t)
    if _REF["v"] > 8.0:
        return poses.ref_walk((_REF["dist"] / poses.WALK_CYCLE_IN) % 1.0)
    return poses.ref_idle(t * 0.25)


def focus_points(sim) -> list[tuple[float, float, float]]:
    m = getattr(sim, "match", None)
    win = getattr(m, "winner", None) if m is not None and getattr(m, "is_victory", False) else None
    if win is not None and getattr(win, "role", "") in ("active", "eliminated"):
        # RC11 victory: the camera settles on the winner
        x, y, _ = to_inches(win.x, win.y)
        return [(x, y, 0.0 if win.outside_ring else RS.MAT_H)]
    pts = []
    for w in sim.wrestlers:
        if w.role == "active":
            x, y, z = to_inches(w.x, w.y, 0.0)
            if str(w.state) in CAGE.STATES:
                pts.append(CAGE.focus(w))                    # WRC33: the camera goes up the cage with him
                continue
            if X.active(w) is not None and X.active(w)["hold"]:
                c = X.active(w)
                h = max(-RS.MAT_H, min(0.0, X.moment(c)["z"] - 40.0))
                pts.append((x, y, RS.MAT_H + h))
                continue
            pts.append((x, y, 0.0 if w.outside_ring else RS.MAT_H))
    return pts


def stick_to_sim(sx: float, sy: float, cam: Camera) -> tuple[float, float]:
    """Camera-relative stick (sx right, sy down) -> unit-ish sim ground direction."""
    az = math.radians(cam.azimuth_deg)
    # On-screen right / up as 3D ground directions
    rx, ry = -math.sin(az), math.cos(az)
    ux, uy = -math.cos(az), -math.sin(az)
    gx = sx * rx - sy * ux
    gy = sx * ry - sy * uy
    # 3D -> sim: x same, y flipped
    return gx, -gy


_LAST_ROPES = None


def feed_ropes(ropes, sim) -> None:
    """Bodies bracing on, running into, or crossing through the ropes push & part the 3D strands."""
    global _LAST_ROPES
    _LAST_ROPES = ropes
    for w in sim.wrestlers:
        if w.role == "eliminated" and w.state == "fall":
            x, y, _ = to_inches(w.x, w.y)
            _side, _along, dist = ropes.side_of(x, y)
            if dist < 28.0:
                ropes.part(x, y, style="over_top", amount=max(0.25, 1.0 - dist / 28.0), push_dir=1.0)
            continue
        c = X.active(w)
        if c is not None:                              # WRC45: his hands hold them open; his body does the rest
            gap = X.moment(c)["gap"] if c["t"] > 0.0 else ""
            if gap:
                gx, gy = X.spot(c, 0.0)
                ropes.part(gx, gy, style="straddle" if gap == "between" else "under_bot", amount=0.30, push_dir=0.0, width=0.10)
            continue
        if w.role != "active":
            continue
        x, y, _ = to_inches(w.x, w.y)
        if w.outside_ring or w.ring_zone != "ring":
            continue
        _side, _along, dist = ropes.side_of(x, y)
        if w.state == "rope_brace":
            cpos = getattr(w, "rope_contact_pos", None)
            cx, cy = to_inches(cpos[0], cpos[1])[:2] if cpos is not None else (x, y)
            bdur = max(0.05, float(getattr(w, "rope_brace_dur", 0.22)))
            u_b = max(0.0, min(1.0, 1.0 - float(getattr(w, "rope_brace_timer", 0.0)) / bdur))
            # Shared compression-to-release envelope: peaks mid-brace (~13.5 in), releases as body springs off
            depth_b = 13.5 * math.sin(math.pi * min(1.0, 0.12 + 0.88 * u_b))
            ropes.press(cx, cy, depth=depth_b, z=34.0)
        elif w.state == "rope_rebound":
            # Let the spring snap back cleanly after launch; only brush on the very first release tick if touching
            if float(getattr(w, "state_time", 0.0)) <= 0.02 and dist < 10.0:
                ropes.press(x, y, depth=max(0.0, (10.0 - dist) * 0.5), z=32.0)
        elif w.state in ("rope_run", "fall", "hit", "corner_stun", "bumped") and dist < 16.0:
            ropes.press(x, y, depth=16.0 - dist, z=30.0)


def project(cam: Camera, size, x: float, y: float, z: float):
    """3D point (inches) -> overlay pixel (top-left origin)."""
    import numpy as np
    from render3d.renderer import camera_matrices
    vp, _ = camera_matrices(cam, size[0] / size[1])
    c = vp @ np.array((x, y, z, 1.0))
    return (c[0] / c[3] * 0.5 + 0.5) * size[0], (1.0 - (c[1] / c[3] * 0.5 + 0.5)) * size[1]


def _count_badge(surface, text: str, center, height_frac: float, col, alpha: int = 255, age: float = 1.0,
                 label: str = "") -> None:
    """A broadcast count: the number in a navy badge with a gold ring (studio style), popping in
    (slightly oversized for a moment) and fading; an optional label pill underneath."""
    import pygame
    from render3d import studio_ui as UI
    h = surface.get_height()
    pop = 1.0 + 0.35 * max(0.0, 1.0 - age / 0.18)
    rad = int(h * height_frac * 0.62 * pop)
    size = rad * 2 + 16
    layer = pygame.Surface((size, size + (int(h * 0.05) if label else 0)), pygame.SRCALPHA)
    c = (size // 2, size // 2)
    pygame.draw.circle(layer, (0, 0, 0, 120), (c[0] + 3, c[1] + 5), rad + 4)
    pygame.draw.circle(layer, (*UI.CARD_BG, 235), c, rad)
    pygame.draw.circle(layer, (*UI.GOLD, 255), c, rad, max(3, rad // 9))
    pygame.draw.circle(layer, (*UI.BLUE, 200), c, int(rad * 0.84), max(1, rad // 30))
    UI.text(layer, c[0], c[1] + int(rad * 0.04), text, int(rad * 1.35), col, "ExtraBold", anchor="center")
    if label:
        UI.tag(layer, c[0], size + int(h * 0.018), label, UI.RED, max(10, int(h * 0.02)), anchor="center")
    if alpha < 255:
        layer.set_alpha(alpha)
    surface.blit(layer, layer.get_rect(center=(int(center[0]), int(center[1]) + (int(h * 0.025) if label else 0))))


def _big_number(surface, text: str, center, height_frac: float, col, alpha: int = 255) -> None:
    _count_badge(surface, text, center, height_frac, col, alpha)


# Name tags: who's who at the bell, and for anyone who just entered (tag-ins, Rumble entrants).
NAME_TAG_SECONDS = 5.0
_ENTERED: dict = {}


def draw_name_tags(surface, sim, cam: Camera) -> bool:
    """Studio-style name tags over the wrestlers at the bell (and for anyone who just entered):
    a navy tag with a gold top rule, the name, a P1 / CPU chip, and a pointer down to him."""
    import pygame
    from render3d import studio_ui as UI
    t = float(getattr(sim, "match_elapsed", 0.0))
    if t < 0.05:
        _ENTERED.clear()
    w, h = surface.get_size()
    u = UI.scale(surface)
    drew = False
    for wr in sim.wrestlers:
        if wr.role != "active":
            continue
        key = id(wr)
        if key not in _ENTERED:
            _ENTERED[key] = 0.0 if t < NAME_TAG_SECONDS else t      # on at the bell = from the bell
        age = t - _ENTERED[key]
        if age > NAME_TAG_SECONDS:
            continue
        alpha = int(255 * min(1.0, (NAME_TAG_SECONDS - age) / 0.8, max(0.0, age) / 0.25 + 0.2))
        x, y, z = to_inches(wr.x, wr.y, wr.z)
        if wr.outside_ring:
            z -= RS.MAT_H
        px, py = project(cam, (w, h), x, y, RS.MAT_H + z + 84.0)
        name = str(getattr(wr, "name", "")).upper()
        from render3d.hud3d import SIDE_COL, _side
        side = _side(wr)
        side_col = SIDE_COL[side]
        n_px, c_px = int(17 * u), int(11 * u)
        tw = UI.text_w(name, n_px, "ExtraBold")
        cw = UI.text_w(side, c_px, "ExtraBold") + int(c_px * 0.9)
        bw, bh = tw + cw + int(28 * u), int(30 * u)
        layer = pygame.Surface((bw + 8, bh + int(10 * u) + 8), pygame.SRCALPHA)
        UI.panel(layer, (0, 0, bw, bh), alpha=228, radius=int(7 * u), top_rule=UI.GOLD)
        UI.tag(layer, int(10 * u), bh // 2 + 1, side, side_col, c_px)
        UI.text(layer, int(10 * u) + cw + int(8 * u), bh // 2 + 1, name, n_px, UI.WHITE, "ExtraBold", anchor="midleft")
        tip = [(bw // 2 - int(7 * u), bh - 1), (bw // 2 + int(7 * u), bh - 1), (bw // 2, bh + int(8 * u))]
        pygame.draw.polygon(layer, (*UI.CARD_BG, 228), tip)
        pygame.draw.lines(layer, (*UI.CARD_EDGE, 200), False, tip[:1] + tip[2:] + tip[1:2], 1)
        layer.set_alpha(alpha)
        surface.blit(layer, (int(px - bw / 2), int(py - bh - int(10 * u))))
        drew = True
    return drew


def draw_count_overlay(surface, sim, cam: Camera | None = None) -> bool:
    """Broadcast counts on a transparent pygame surface: pin counts pop over the referee as his
    hand comes down, ring-out counts sit at the top (studio-style badges). True when drawn."""
    from combat_rules import PIN_COUNT_1_TIME, PIN_COUNT_2_TIME, PIN_COUNT_3_TIME
    m = sim.match
    w, h = surface.get_size()
    drew = draw_name_tags(surface, sim, cam) if cam is not None else False
    if cam is not None:
        from render3d import studio_ui as UI
        u_s = UI.scale(surface)
        t_now = float(getattr(sim, "match_elapsed", 0.0))
        for wr in getattr(sim, "wrestlers", ()):
            if getattr(wr, "role", "active") == "active" and str(getattr(wr, "state", "")) == "dizzy":
                wx, wy, wz = to_inches(wr.x, wr.y, wr.z)
                if wr.outside_ring:
                    wz -= RS.MAT_H
                px, py = project(cam, (w, h), wx, wy, RS.MAT_H + wz + 82.0)
                col_st = UI.GOLD if int(t_now * 6.0) % 2 == 0 else UI.ORANGE
                UI.tag(surface, int(px), int(py - 8 * u_s), "STUNNED!", col_st, int(14 * u_s), anchor="center")
                drew = True
        try:
            from render3d import impact_vfx as _VFX
            if _VFX.global_vfx().draw(surface, cam):
                drew = True
        except Exception:
            pass
    pin = m.active_pin_or_sub() if hasattr(m, "active_pin_or_sub") else None
    if pin is not None and pin.kind == "pin" and getattr(pin, "pin_count", 0) > 0:
        n = int(pin.pin_count)
        t_slap = (PIN_COUNT_1_TIME, PIN_COUNT_2_TIME, PIN_COUNT_3_TIME)[min(n, 3) - 1]
        age = max(0.0, pin.timer - t_slap)
        if age < 1.1:
            alpha = int(255 * min(1.0, (1.1 - age) / 0.4))
            ref = getattr(sim, "ref", None)
            if cam is not None and ref is not None:
                rx, ry, _ = to_inches(ref.x, ref.y)
                pos = project(cam, (w, h), rx, ry, RS.MAT_H + 92.0)
            else:
                pos = (w * 0.5, h * 0.22)
            _count_badge(surface, str(n), pos, 0.11, (255, 226, 92) if n < 3 else (255, 255, 255), alpha, age)
            drew = True
    n = int(getattr(m, "ringout_count", 0))
    if n > 0 and not m.is_victory:
        limit = int(getattr(m, "ringout_limit", 10))
        col = (255, 214, 64) if n < limit - 3 else (255, 96, 64)
        _count_badge(surface, str(n), (int(w * 0.5), int(h * 0.2)), 0.12, col, 255, 1.0, "RING-OUT")
        drew = True
    return drew


def draw_hud_bars(surface, sim) -> None:
    """Optional broadcast HUD (F1): names with energy and momentum bars. Hidden by default."""
    import pygame
    w, h = surface.get_size()
    font = pygame.font.Font(None, int(h * 0.034))
    font.set_bold(True)
    for i, wr in enumerate(sim.wrestlers[:2]):
        x0 = int(w * 0.03) if i == 0 else int(w * 0.62)
        y0 = int(h * 0.03)
        bw, bh = int(w * 0.35), int(h * 0.018)
        surface.blit(font.render(wr.name, True, (240, 240, 244)), (x0, y0))
        energy = max(0.0, 1.0 - wr.damage / 100.0)
        pygame.draw.rect(surface, (20, 20, 24, 200), (x0, y0 + int(h * 0.04), bw, bh))
        pygame.draw.rect(surface, (90, 210, 120), (x0, y0 + int(h * 0.04), int(bw * energy), bh))
        pygame.draw.rect(surface, (20, 20, 24, 200), (x0, y0 + int(h * 0.065), bw, bh // 2))
        pygame.draw.rect(surface, (250, 196, 64), (x0, y0 + int(h * 0.065), int(bw * min(1.0, wr.momentum / 100.0)), bh // 2))


def draw_result_overlay(surface, sim) -> bool:
    """End of a SIM3D match: winner banner, star rating and what earned it."""
    import pygame
    m = sim.match
    r = getattr(m, "sim_rating", None)
    if not m.is_victory or r is None:
        return False
    w, h = surface.get_size()
    panel = pygame.Surface((int(w * 0.46), int(h * 0.30)), pygame.SRCALPHA)
    panel.fill((8, 10, 16, 215))
    surface.blit(panel, panel.get_rect(center=(w // 2, int(h * 0.80))))
    cx, y = w // 2, int(h * 0.69)
    f_big = pygame.font.Font(None, int(h * 0.050))
    f_big.set_bold(True)
    f_sm = pygame.font.Font(None, int(h * 0.032))
    banner = str(getattr(m, "banner_text", "") or "MATCH OVER")
    img = f_big.render(banner, True, (255, 226, 92))
    surface.blit(img, img.get_rect(center=(cx, y)))
    y += int(h * 0.06)
    full, half = int(r.stars), (r.stars - int(r.stars)) >= 0.5
    stars = "*" * full + ("+" if half else "")
    img = f_big.render(f"{stars}   {r.stars:.2f} / 5", True, (240, 240, 244))
    surface.blit(img, img.get_rect(center=(cx, y)))
    y += int(h * 0.05)
    for note in (r.notes or ["solid match"])[:2]:
        img = f_sm.render(note.upper(), True, (170, 200, 230))
        surface.blit(img, img.get_rect(center=(cx, y)))
        y += int(h * 0.035)
    return True


def scene_props(sim) -> tuple[bool | str, list]:
    """(cage, props) for the renderer: steel cage / HIAC / Elimination Chamber, ladder, belt, tables,
    broadcast announce desk, held weapons, and ringside manager props."""
    mode = str(getattr(sim, "match_mode", ""))
    if mode == "ELIMINATION CHAMBER":
        cage = "chamber"
    elif mode == "HELL IN A CELL" or getattr(sim, "hell_in_a_cell", False):
        cage = "hiac"
    else:
        cage = bool(getattr(sim.ring, "steel_cage", False))
    props = []
    if getattr(sim, "match_mode", "") == "LADDER":
        lad = getattr(sim, "ladder", None)
        belt = getattr(sim, "belt", None)
        if lad is not None:
            lx, ly, _ = to_inches(lad.x, lad.y)
            carrier = getattr(lad, "carrier", None)
            yaw = 0.0
            if lad.state == "carried" and carrier is not None:
                cx, cy, cz = to_inches(carrier.x, carrier.y, carrier.z)
                yaw = to_3d_facing(carrier.facing_angle)
                props.append(("ladder", cx, cy, RS.MAT_H + cz + 40.0, yaw, 90.0, 70.0))
            elif lad.state == "standing":
                props.append(("ladder", lx, ly, RS.MAT_H, 0.0, 0.0, 70.0))
            elif lad.state == "tipping":
                props.append(("ladder", lx, ly, RS.MAT_H, 0.0 if lad.tip_dir > 0 else math.pi, abs(lad.tip_angle), 70.0))
            else:
                props.append(("ladder", lx, ly, RS.MAT_H + 1.0, 0.0, 90.0, 70.0))
        if belt is not None and not getattr(belt, "taken", False):
            bx, by, _ = to_inches(belt.x, belt.y)
            props.append(("belt", bx, by, RS.MAT_H + 112.0 + math.sin(getattr(belt, "sway", 0.0)) * 2.0))
    m3d = getattr(sim, "mode3d", None)
    if m3d is not None and getattr(m3d, "tables", None) is not None:
        for tb in m3d.tables.tables:
            tx, ty, _ = to_inches(tb.x, tb.y)
            tz = (0.0 if tb.outside_ring else RS.MAT_H) + (38.0 if tb.state == "carried" else 0.0)
            props.append(("table", tx, ty, tz, to_3d_facing(tb.yaw), tb.state == "broken"))
    # WRC16.1: Ringside Broadcast Announce Desk (shifts cleanly outside the Chamber dome when active)
    ring_obj = getattr(sim, "ring", None)
    desk_x = 268.0 if cage == "chamber" else 178.0
    props.append(("announce_desk", desk_x, 32.0, 0.0, math.pi * 0.5, bool(getattr(ring_obj, "table_broken", False))))
    # WRC19.3: Signature handheld props for ringside Career managers (Jimmy Hart megaphone, Paul Bearer urn)
    mgr_id = str(getattr(sim, "career_manager", "NONE") or "NONE").upper()
    if mgr_id in ("JIMMY_HART", "PAUL_BEARER"):
        mx, my, _mz, mf = manager_position(sim)
        cf, sf = math.cos(mf), math.sin(mf)
        if mgr_id == "JIMMY_HART":
            props.append(("weapon", "megaphone", mx + cf * 11.0 + sf * 5.0, my + sf * 11.0 - cf * 5.0, 52.0,
                          cf, sf, 0.18, 0.0, 0.0, 1.0))
        else:
            m_obj = getattr(sim, "match", None)
            heat = float(getattr(getattr(m_obj, "atmosphere", None), "heat", 0.0) or 0.0)
            urn_z = 64.0 if heat >= 62.0 else 44.0
            props.append(("weapon", "urn", mx + cf * 12.0, my + sf * 12.0, urn_z,
                          cf, sf, 0.0, 0.0, 0.0, 1.0))
    # WRC16.1: 3D Held Weapon Props attached to the wrestler's live right hand bone
    for w in getattr(sim, "wrestlers", ()):
        if getattr(w, "role", "active") != "active":
            continue
        wpn = str(getattr(w, "held_weapon", "") or "")
        if not wpn:
            continue
        pose_rec = _WEAPON_HAND.get(id(w))
        if pose_rec is not None:
            hand_p, arm_dir, f3d = pose_rec
            fx, fy, fz = float(arm_dir[0]), float(arm_dir[1]), float(arm_dir[2])
            if math.hypot(fx, fy) + abs(fz) < 1e-4:
                fx, fy, fz = math.cos(f3d), math.sin(f3d), 0.15
            props.append(("weapon", wpn, float(hand_p[0]), float(hand_p[1]), float(hand_p[2]),
                          fx, fy, fz, 0.0, 0.0, 1.0))
        else:
            wx, wy, wz = to_inches(w.x, w.y, getattr(w, "z", 0.0))
            fl = 0.0 if getattr(w, "outside_ring", False) else RS.MAT_H
            f3d = to_3d_facing(getattr(w, "facing_angle", 0.0))
            cf, sf = math.cos(f3d), math.sin(f3d)
            hx = wx + cf * 15.0 + sf * 9.0
            hy = wy + sf * 15.0 - cf * 9.0
            hz = fl + wz + 39.0
            props.append(("weapon", wpn, hx, hy, hz, cf, sf, 0.25, 0.0, 0.0, 1.0))
    return cage, props


# =============================================================================================
# Sprite presentation: the classic 2D wrestler art standing in the 3D arena as billboards.
# Frames, anchors and paired-move frames come straight from the classic renderer, so every state
# and move the 2D game animates appears here unchanged.
# =============================================================================================
PRESENTATION = "sprites"                 # "sprites" (2D art in the 3D ring) | "models" (3D bodies)
SPRITE_IN_PER_PX = 2.0 / PX_PER_IN       # classic frames are drawn at half sim resolution


def _screen_right(cam: Camera):
    az = math.radians(cam.azimuth_deg)
    return -math.sin(az), math.cos(az)


def _wants_right(angle_sim: float, cam: Camera) -> bool:
    f3 = to_3d_facing(angle_sim)
    rx, ry = _screen_right(cam)
    return math.cos(f3) * rx + math.sin(f3) * ry >= 0.0


def _foot_world(x_px, y_px, z_px, outside: bool):
    x, y, z = to_inches(x_px, y_px, z_px)
    return (x, y, (0.0 if outside else RS.MAT_H) + z), (0.0 if outside else RS.MAT_H)


def _ref_frame(ref):
    anims = getattr(ref, "anims", None)
    if not anims:
        return None
    if ref.state == "bumped" and "hit" in anims:
        return anims["hit"][ref.facing][0]
    frames = anims.get(ref.state, anims["idle"])[ref.facing]
    if len(frames) == 1:
        return frames[0]
    if ref.state == "run":
        return frames[int(ref.anim_dist / (132.0 / float(len(frames)))) % len(frames)]
    if ref.state == "walk":
        return frames[int(ref.anim_dist / (112.0 / float(len(frames)))) % len(frames)]
    if ref.state == "slap_down":
        p = min(0.999, max(0.0, 1.0 - (ref.slap_timer / 0.42)))
        return frames[min(len(frames) - 1, int(p * len(frames)))]
    return frames[int((ref.anim_time / 0.80) * len(frames)) % len(frames)]


def sprites_for(sim, cam: Camera) -> list:
    from render3d import feel
    feel.update(sim)
    out = []
    hidden = set()
    for it in getattr(sim.match, "interactions", ()):
        if it.done:
            continue
        rp = rig_pair_sprites(it, cam)
        if rp is not None:
            out.extend(rp)
            hidden.update(id(p) for p in it.participants())
            continue
        frame, ax, ay = it.active_paired_frame()
        if frame is None:
            continue
        parts = it.participants()
        hidden.update(id(p) for p in parts)
        lead = getattr(it, "winner", None) or (parts[0] if parts else None)
        outside = all(p.outside_ring for p in parts) if parts else False
        foot, floor = _foot_world(ax, ay, 0.0, outside)
        flip = lead is not None and ((lead.facing == "R") != _wants_right(lead.facing_angle, cam))
        out.append({"surf": frame, "foot": foot, "floor_z": floor, "anchor_px": frame.get_width() / 2.0,
                    "anchor_drop_px": 5.0, "in_per_px": SPRITE_IN_PER_PX, "flip": flip, "shadow": (26.0, 9.0)})
    for w in sim.wrestlers:
        if id(w) in hidden:
            continue
        falling_out = w.role == "eliminated" and w.state in ("fall", "down", "getup") and w.outside_ring
        # WRC19.1: Waiting entrants visibly idle inside the 4 Elimination Chamber plexiglass corner pods
        if w.role == "pod" and str(getattr(sim, "match_mode", "")) == "ELIMINATION CHAMBER":
            px, py, pz, pf = _chamber_pod_xf(w, sim)
            pj = _chamber_pod_pose(w, sim)
            if str(getattr(w, "roster_id", "")) in LIVE_LEGENDS:
                sp = _live_item(w.roster_id, "stance", 0.0, True, pf, (px, py, pz), pz,
                                who=None, override={"joints": pj, "ground": True})
                if sp is not None:
                    out.append(sp)
            continue
        if w.role not in ("active", "apron", "entering") and not falling_out:
            continue
        rs = rig_sprite(w, cam)
        if rs is not None:
            out.append(rs)
            continue
        frame, foot_x = w.current_frame()
        foot, floor = _foot_world(w.x, w.y, w.z, w.outside_ring)
        flat = str(w.state) in ("down", "down_roll", "pin_vic", "sub_vic")
        flip = (w.facing == "R") != _wants_right(w.facing_angle, cam)
        out.append({"surf": frame, "foot": foot, "floor_z": floor, "anchor_px": float(foot_x),
                    "anchor_drop_px": 4.0, "in_per_px": SPRITE_IN_PER_PX, "flip": flip,
                    "shadow": (28.0, 9.0) if flat else (15.0, 7.0)})
    ref = getattr(sim, "ref", None)
    if ref is not None and not (LIVE_LEGENDS and LIVE_REF_3D):
        fr = _ref_frame(ref)
        if fr is not None:
            frame, foot_x = fr
            foot, floor = _foot_world(ref.x, ref.y, 0.0, False)
            act = [w for w in sim.wrestlers if w.role == "active"]
            want_r = True
            if act:
                mx = sum(w.x for w in act) / len(act)
                my = sum(w.y for w in act) / len(act)
                want_r = _wants_right(math.atan2(my - ref.y, mx - ref.x), cam)
            out.append({"surf": frame, "foot": foot, "floor_z": floor, "anchor_px": float(foot_x),
                        "anchor_drop_px": 4.0, "in_per_px": SPRITE_IN_PER_PX,
                        "flip": (ref.facing == "R") != want_r, "shadow": (13.0, 6.0)})
    return out


def _live_ref_item(sim):
    """Render the referee using the live 3D rigged character (build/live/referee.npz) if available."""
    if str(getattr(sim, "match_mode", "")) == "ROYAL RUMBLE":
        return None
    ref = getattr(sim, "ref", None)
    if ref is None:
        return None
    try:
        rig = _live_rig("referee")
    except Exception:
        return None
    if rig is None:
        return None
    # WRC38: he has a body of his own, drawn by the same machinery as the wrestlers (render3d.ref_body)
    from render3d import ref_body as RB
    global _REF_BODY
    if _REF_BODY is None:
        _REF_BODY = RB.Body()
    rj = ref_pose(sim, ref)                      # the count and the check keep their timing (WRC8.2)
    d = RB.update(_REF_BODY, sim, ref, _LIVE_T, to_inches(ref.x, ref.y)[:2], float(RS.MAT_H), to_3d_facing,
                  lambda: rj, lambda: rj, to_inches)
    # standing about he only breathes: a new pose every third tick, like the men on the apron
    b, tick = _REF_BODY, int(round(_LIVE_T * 60.0))
    calm = b.state == "ref:stand" and b.state_time > 0.6
    hit = b.__dict__.get("drawn")
    if calm and hit is not None and 0 <= tick - hit[0] < 3:
        _LIVE_ITEMS.append(hit[1])
        return hit[2]
    spr = _live_item("referee", d["clip"], d["u"], False, d["facing"], d["foot"], d["foot"][2], who=b, override=d["override"])
    _LIVE_FW[id(b)].__dict__.setdefault("fade_own", RB.FADE_OWN)
    b.drawn = (tick, _LIVE_ITEMS[-1], spr) if calm and spr is not None else None
    return spr


_REF_BODY = None
_CUR_SIM = None              # weakref to the match the per-wrestler caches belong to
_SEED_SEQ = [0]


def _vis_seed(obj) -> int:
    """A stable per-match number for an interaction's cosmetic sway (id() differed run to run)."""
    v = obj.__dict__.get("_vis_seed")
    if v is None:
        _SEED_SEQ[0] += 1
        v = obj.__dict__["_vis_seed"] = _SEED_SEQ[0] * 37
    return v


def reset_match_caches() -> None:
    """WRC8.4: forget every per-wrestler render cache (keyed by id(wrestler)). A new match's men
    could be given a finished match's addresses and pick up its smoothing, foot plants, blends
    and impact state, so frames differed run to run (and a new match's first frames blended from
    another man's pose)."""
    for d in (_LOCO, _FEET, _SEEDS, _SMOOTH, _LAST_GROUP, _ENTERED, _POP, _MOVE_P, _CALM, _WINDED, _LIVE_FW, _WEAPON_HAND):
        d.clear()
    _REF.update({"x": None, "y": None, "dist": 0.0, "v": 0.0})
    global _REF_BODY
    _REF_BODY = None
    _SEED_SEQ[0] = 0
    _KICK.update({"t0": -99.0, "amp": 0.0})
    try:
        from render3d import impact_vfx as _VFX
        _VFX.reset_global_vfx()
    except Exception:
        pass


def _track_sim(sim) -> None:
    global _CUR_SIM
    import weakref
    cur = _CUR_SIM() if _CUR_SIM is not None else None
    if cur is not sim:
        reset_match_caches()
        try:
            _CUR_SIM = weakref.ref(sim)
        except TypeError:
            _CUR_SIM = None


def scene(sim, cam: Camera):
    """(3D actors, sprites) for the current presentation mode."""
    global _LIVE_T, _LIVE_SIM, _APRON_N
    _track_sim(sim)
    _LIVE_T = sim.clock.tick / 60.0
    _LIVE_SIM = sim
    _APRON_N = sum(1 for w in getattr(sim, "wrestlers", ()) if getattr(w, "role", "") == "apron")
    has_live = bool(LIVE_LEGENDS) and any(
        str(getattr(w, "roster_id", "")) in LIVE_LEGENDS for w in getattr(sim, "wrestlers", ())
    )
    if PRESENTATION == "sprites" and (getattr(sim, "ref_anims", None) is not None or has_live):
        spr = sprites_for(sim, cam)
        extra_actors = []
        ma = manager_actor(sim)
        if ma is not None:
            extra_actors.append(ma)
        if LIVE_LEGENDS and LIVE_REF_3D:
            live_ref = _live_ref_item(sim)
            if live_ref is not None:
                spr.append(live_ref)
                return extra_actors, spr
            ra = ref_actor(sim)                     # fallback: procedural 3D referee
            if ra is not None:
                extra_actors.append(ra)
            return extra_actors, spr
        return extra_actors, spr
    return actors_for(sim), []


# ---------------------------------------------------------------------------------------------
# Pre-rendered 3D character sprites (tools/blender3d/render_sprites_rig.py). Legends with a
# rendered set use it for every state, including paired moves; everyone else keeps classic art.
# ---------------------------------------------------------------------------------------------
RIG_SPRITE_DIRS = {"hogan": "build/sprites/hogan_rig", "warrior": "build/sprites/warrior_rig"}
RIG_CLIP_FILTER: set | None = None     # load only these clips (the prototype sets its basics set)
CLIP_FALLBACK = {"kick": "big_boot", "body_hit": "hit", "fall": "down"}
FALL_TIME = 0.42                       # knocked off the feet -> flat on the back (seconds)
FALL_Z_SHOWN = 0.22                    # a knockdown is a back bump, not a launch: the sim's arc is drawn this tall
DOWN_BOUNCE_SHOWN = 0.40               # ... and the sim's bounce off the mat (it lifted the whole body ~5 in)


def fall_flight_time(w) -> float:
    """Seconds the sim's knockdown arc lasts in all, from where it is now: the fall clip runs over
    exactly that, so the body is flat as it lands (the clip used to finish in mid-air)."""
    t = float(getattr(w, "state_time", 0.0))
    z, vz = max(0.0, float(getattr(w, "z", 0.0))), float(getattr(w, "vz", 0.0))
    import sim_style as _ss
    g = _ss.SIM3D_GRAVITY
    left = (vz + math.sqrt(max(0.0, vz * vz + 2.0 * g * z))) / g
    return max(0.22, t + left)


def shown_z(w) -> float:
    """The height to draw a wrestler at: the sim's, except a knockdown's arc and bounce are drawn low."""
    st = str(getattr(w, "state", ""))
    z = float(getattr(w, "z", 0.0))
    if st == "fall":
        if getattr(w, "role", "") == "eliminated":
            return z
        return z * FALL_Z_SHOWN
    if st == "down":
        return z * DOWN_BOUNCE_SHOWN
    return z
_RIG: dict = {}


def _rig_load_one(path):
    """One frame, cropped to its visible pixels: (surface, left offset px, bottom offset px)."""
    import pygame
    full = pygame.image.load(str(path))
    r = full.get_bounding_rect(1)
    if r.w == 0 or r.h == 0:
        r = pygame.Rect(0, 0, 1, 1)
    return full.subsurface(r).copy(), r.x, full.get_height() - r.bottom


def _rig_set(legend: str, progress=None):
    """Load a legend's rendered set (threaded, cropped). `progress(done, total)` is called while loading."""
    if legend in _RIG:
        return _RIG[legend]
    import json
    from concurrent.futures import ThreadPoolExecutor
    from render3d.renderer import ROOT
    d = RIG_SPRITE_DIRS.get(legend)
    out = None
    if d and (ROOT / d / "meta.json").exists():
        meta = json.loads((ROOT / d / "meta.json").read_text(encoding="utf-8"))
        paths = sorted(q for q in (ROOT / d).glob("*_d*.png")
                       if RIG_CLIP_FILTER is None or q.stem.rsplit("_", 2)[0] in RIG_CLIP_FILTER)
        frames = {}
        with ThreadPoolExecutor(8) as ex:
            for i, (p, fr) in enumerate(zip(paths, ex.map(_rig_load_one, paths))):
                clip, f, dk = p.stem.rsplit("_", 2)
                frames.setdefault(clip, {}).setdefault(int(f), {})[int(dk[1:])] = fr
                if progress is not None and i % 40 == 0:
                    progress(i, len(paths))
        out = {"meta": meta, "clips": {c: [fr[i] for i in sorted(fr)] for c, fr in frames.items()}}
    _RIG[legend] = out
    return out


def preload_rigs(sim, progress=None) -> None:
    """Load every rendered set used in this match up front (so the first frame doesn't stall)."""
    ids = [str(getattr(w, "roster_id", "")) for w in sim.wrestlers]
    for legend in dict.fromkeys(ids):
        if legend in LIVE_LEGENDS:
            _live_rig(legend)                     # live models: no sprite frames to load
    todo = [i for i in dict.fromkeys(ids) if i in RIG_SPRITE_DIRS and i not in _RIG and i not in LIVE_LEGENDS]
    for n, legend in enumerate(todo):
        _rig_set(legend, None if progress is None else
                 (lambda d, t, n=n, legend=legend: progress((n + d / max(1, t)) / len(todo), legend)))


def has_rig(w) -> bool:
    return w is not None and _clip_names(str(getattr(w, "roster_id", ""))) is not None


def _clip_names(legend: str):
    """The clips a legend can show (live model or rendered set), or None."""
    if legend in LIVE_LEGENDS:
        return _live_rig(legend).clips
    rs = _rig_set(legend)
    return None if rs is None else rs["clips"]


LIVE_REF_3D = True            # with live wrestlers, draw the referee as the 3D actor (not the 2D sprite)
LIVE_LEGENDS: set = set()     # legends drawn as live skinned models (render3d.live_rig) instead of sprites
LIVE_SMOOTH = True            # live: blend between key poses instead of stepping frame to frame
_LIVE_ITEMS: list = []
_WEAPON_HAND: dict[int, tuple] = {}
_LIVE_RIGS: dict = {}
_LIVE_ALIASES: dict = {}      # CAW id -> base live 3D legend id (e.g. "caw_s1_titan" -> "hogan")


def register_live_alias(alias_id: str, base_legend: str) -> None:
    """Map a custom Career/CAW wrestler id onto a live 3D skinned legend rig."""
    aid = str(alias_id or "").strip()
    bid = str(base_legend or "hogan").strip()
    if not aid:
        return
    _LIVE_ALIASES[aid] = bid
    LIVE_LEGENDS.add(aid)
    from render3d import live_rig as _LR
    _LR.ALIASES[aid] = bid           # every get_live_rig() caller (menus, entrances, angles) sees it


# ---- pop absorber ---------------------------------------------------------------------------
# Hand-overs re-pose a body in one frame (planted -> lifted in a throw, walking -> the cover, the
# kick-out, the turnbuckle dismount): measured 20-48 in single-tick jumps. The drawn body may only
# change speed by POP_ACCEL_IN per tick; what a jump exceeds that by is carried as an offset from
# the true position and eased out, so the body travels there over a few frames instead.
POP_ABSORB = True
POP_ACCEL_IN = 3.2            # in / tick^2 the drawn hips may gain or lose (~30 g: real moves stay under)
POP_DECAY_S = 0.085           # the offset's time constant
POP_SNAP_IN = 64.0            # further than this is a real relocation (entrances, restarts): no easing
_POP: dict = {}


def _absorb_pop(who, rig, skin, foot, facing3d):
    M = np.eye(4)
    M[:3, :3] = FW_rot(facing3d)
    M[:3, 3] = foot
    raw = np.asarray(rig.bone_world("Hips", skin, M), float)
    st = _POP.get(id(who))
    if st is None or not (0.0 <= _LIVE_T - st["t"] <= 0.06):
        _POP[id(who)] = {"t": _LIVE_T, "raw": raw, "vel": np.zeros(3), "off": np.zeros(3)}
        return foot
    if _LIVE_T > st["t"]:
        ticks = max(1.0, round((_LIVE_T - st["t"]) * 60.0))
        step = (raw - st["raw"]) / ticks
        dv = step - st["vel"]
        n = vlen(dv)
        allowed = st["vel"] + (dv if n <= POP_ACCEL_IN else dv * (POP_ACCEL_IN / n))
        off = (st["off"] - (step - allowed) * ticks) * math.exp(-(_LIVE_T - st["t"]) / POP_DECAY_S)
        if vlen(off) > POP_SNAP_IN:
            off, allowed = np.zeros(3), step
        # the offset easing out is itself motion: fold it into the drawn speed
        st.update(t=_LIVE_T, raw=raw, vel=allowed, off=off)
    off = st["off"]
    return (foot[0] + float(off[0]), foot[1] + float(off[1]), foot[2] + float(off[2]))


def FW_rot(a):
    from render3d import footwork as _fw
    return _fw._rot(a)


def take_live() -> list:
    """Live characters gathered while building this frame's sprites (pass to renderer.render(live=))."""
    from render3d import rope_contact
    out = list(_LIVE_ITEMS)
    _LIVE_ITEMS.clear()
    rope_contact.hold_in(out, _LIVE_T)
    return out


ROPE_STATES = ("rope_run", "rope_brace", "rope_rebound", "run")     # he hits the ropes: they give all they have
OVER_STATES = ("dive", "top_rope", "cage_climb", "cage_top", "ladder_climb", "ladder_top")


def _rope_side(who, cross) -> dict:
    """WRC45: for the ropes: which side of them he belongs to, how far they give for him, and who goes with him."""
    role, st = getattr(who, "role", "active"), str(getattr(who, "state", ""))
    if role == "apron":
        return {"who": id(who), "zone": "" if cross is not None or X.active(who) is not None else "out"}
    if role != "active" or getattr(who, "outside_ring", False) or cross is not None or X.active(who) is not None or st in OVER_STATES \
            or getattr(who, "ring_zone", "ring") != "ring":
        return {"who": id(who), "zone": ""}
    pair = None
    for it in getattr(getattr(_LIVE_SIM, "match", None), "interactions", ()):
        if not it.done and who in it.participants():
            pair = id(it)
    return {"who": id(who), "zone": "in", "give": 24.0 if st in ROPE_STATES else 11.0, "pair": pair}


# ---- Phase 7: impacts ------------------------------------------------------------------------------
CAMERA_KICK = {"slam": 2.6, "suplex": 3.0, "knockdown": 1.4}   # inches of camera jolt
MOVE_KICK = ((("EYE RAKE", "CHOKEHOLD"), 0.4), (("PILEDRIVER", "POWERBOMB", "GERMAN"), 3.6), (("SUPLEX", "DDT"), 3.0),
             (("SLAM", "BACKBREAKER"), 2.6), (("HIP TOSS", "SNAPMARE", "ARM DRAG"), 1.5), (("HEADBUTT",), 1.1))


def _move_kick(name: str) -> float:
    for keys, amp in MOVE_KICK:
        if any(k in name for k in keys):
            return amp
    return CAMERA_KICK["slam"]
_KICK = {"t0": -99.0, "amp": 0.0}
_MOVE_P: dict = {}            # interaction id -> last progress (impact detection)


def camera_kick(amp: float) -> None:
    if amp >= _KICK["amp"] * max(0.0, 1.0 - (_LIVE_T - _KICK["t0"]) / 0.3):
        _KICK["t0"], _KICK["amp"] = _LIVE_T, amp


def kicked_camera(cam):
    """The camera with this frame's impact jolt (a sharp drop that rings out in ~0.3 s)."""
    import dataclasses
    dt = _LIVE_T - _KICK["t0"]
    if dt < 0.0 or dt > 0.35 or _KICK["amp"] <= 0.0:
        return cam
    k = _KICK["amp"] * math.exp(-dt / 0.09) * math.cos(dt * 55.0)
    try:
        import accessibility as _ACC                  # WRC11.4: Settings > CAMERA SHAKE
        k *= _ACC.shake_mult()
    except Exception:
        pass
    if k == 0.0:
        return cam
    tx, ty, tz = cam.target
    return dataclasses.replace(cam, target=(tx + 0.25 * k, ty, tz - k))


def _mat_bounce(j: dict, since: float) -> dict:
    """A body landing flat bounces once off the mat: hips and limbs pop up and settle."""
    u = since / 0.32
    if u >= 1.0 or u < 0.0:
        return j
    b = math.sin(math.pi * min(1.0, u / 0.55)) * (1.0 - u) if u < 0.55 else 0.0
    b *= 0.55                 # with the sim's own bounce (shown_z) this settles ~3 in, not 8
    if b <= 0.0:
        return j
    lift = {"pelvis": 3.4, "belly": 3.0, "hipL": 3.0, "hipR": 3.0, "chest": 2.0, "knL": 2.6, "knR": 2.6,
            "anL": 2.2, "anR": 2.2, "toL": 2.0, "toR": 2.0, "haL": 2.4, "haR": 2.4, "elL": 1.6, "elR": 1.6}
    return {n: [q[0], q[1], q[2] + lift.get(n, 0.8) * b] for n, q in j.items()}


_CALM: dict = {}


def _calm(w) -> float:
    """Smoothed 0..1: standing free with nobody within ~10 ft -> idle fidgets allowed."""
    want = 0.0
    if str(w.state) == "idle" and _LIVE_SIM is not None:
        near = min((math.hypot(o.x - w.x, o.y - w.y) / PX_PER_IN for o in _LIVE_SIM.wrestlers if o is not w),
                   default=999.0)
        busy = _LIVE_SIM.match.is_busy(w) if hasattr(_LIVE_SIM.match, "is_busy") else False
        want = 1.0 if (near > 120.0 and not busy) else 0.0
    v, last = _CALM.get(id(w), (0.0, _LIVE_T))
    dt = max(0.0, min(0.1, _LIVE_T - last))
    v += (want - v) * min(1.0, dt * (1.2 if want > v else 6.0))
    _CALM[id(w)] = (v, _LIVE_T)
    return v


def _live_rig(legend):
    base = _LIVE_ALIASES.get(legend, legend)
    rig = _LIVE_RIGS.get(base)
    if rig is None:
        from render3d.live_rig import get_live_rig
        rig = _LIVE_RIGS[base] = get_live_rig(base)
    return rig


LIVE_ALIVE = True             # live: breathing / weight shift / fatigue layer (render3d.alive)
LIVE_HEADLOOK = True          # live: heads turn toward the opponent / referee / crowd (render3d.headlook)


def _foot_of(o):
    return _foot_world(o.x, o.y, getattr(o, "z", 0.0), bool(getattr(o, "outside_ring", False)))[0]
_LIVE_T = 0.0                 # sim seconds, set each frame by scene()
_LIVE_SIM = None
_WINDED: dict = {}            # wrestler id -> (smoothed 0..1, last t)


def _winded(w) -> float:
    """Smoothed 0..1: badly worn, standing free, nobody close -> bent over resting."""
    from render3d.alive import WINDED_AT
    from sim_style import wear_of
    want = 0.0
    if str(w.state) == "idle" and wear_of(w) >= WINDED_AT and _LIVE_SIM is not None:
        near = min((math.hypot(o.x - w.x, o.y - w.y) / PX_PER_IN for o in _LIVE_SIM.wrestlers
                    if o is not w and not getattr(o, "is_referee", False)), default=999.0)
        busy = _LIVE_SIM.match.is_busy(w) if hasattr(_LIVE_SIM.match, "is_busy") else False
        want = 1.0 if (near > 90.0 and not busy) else 0.0
    v, last = _WINDED.get(id(w), (0.0, _LIVE_T))
    dt = max(0.0, min(0.1, _LIVE_T - last))
    v += (want - v) * min(1.0, dt * (1.5 if want > v else 4.0))
    _WINDED[id(w)] = (v, _LIVE_T)
    return v


STALE_GAP = 0.25              # seconds without being drawn after which a wrestler's motion history resets
LIVE_FOOTWORK = True          # live: cross-fades, smooth turning, side-steps, planted feet (render3d.footwork)
_LIVE_FW: dict = {}           # wrestler id -> footwork.State


PLANT_CLIPS = {"stance", "hit", "body_hit", "punch", "mv-body-slam-atk"}
NO_PLANT_STATES = {"rope_run", "rope_rebound", "top_rope", "dive", "corner_stun", "stomp", "elbow_drop", "leg_drop",
                   "knee_drop", "fist_drop"}   # feet stay planted, steps to catch up
UNLIMITED_CLIPS = {"punch", "kick"}   # authored, continuous strike paths: fast on purpose, not pops
LIVE_STRIKES = True           # live: aimed, weight-shifting punches / kicks and matched reactions (render3d.strikes)
HIT_STOP = 0.055              # seconds both bodies hold at the moment of contact


def _guard_up(w) -> float:
    """0..1: smooth pro-wrestling fighting readiness across ring engagement (< 136 in, full by 72 in),
    never while sprinting/running ropes! Prevents snapping into a stiff pedestrian walk 8 ft away."""
    if _LIVE_SIM is None or getattr(w, "is_referee", False) or str(getattr(w, "state", "")) in ("rope_run", "rope_rebound", "run"):
        return 0.0
    near = min((math.hypot(o.x - w.x, o.y - w.y) / PX_PER_IN for o in _LIVE_SIM.wrestlers if o is not w),
               default=999.0)
    return max(0.0, min(1.0, (136.0 - near) / 64.0))


def _opponent(w):
    if _LIVE_SIM is None:
        return None
    others = [o for o in _LIVE_SIM.wrestlers if o is not w]
    return min(others, key=lambda o: (o.x - w.x) ** 2 + (o.y - w.y) ** 2) if others else None


def _live_strike(who, clip, rig, st, foot, facing):
    """(joints, hands, feet) for a live punch / kick / matched hit reaction, or None."""
    from render3d import footwork as FW, strikes as SK
    t = _LIVE_T
    d = st.__dict__
    stt = float(getattr(who, "state_time", 0.0))
    if d.get("sk_clip") != clip or stt + 1e-6 < d.get("sk_last", 0.0):
        d["sk_clip"], d["sk_hold"], d["sk_stop"], d["sk_contact"] = clip, 0.0, -1.0, False
        d["sk_t0"], d["sk_block_done"] = t, False
        d["sk_n"] = d.get("sk_n", 0) + 1
        if clip in ("hit", "body_hit"):
            d["sk_stop"] = t + HIT_STOP                          # the struck body holds too
        if clip == "kick":
            d["sk_round"] = (t - d.get("last_punch_t", -99.0)) < SK.ROUNDHOUSE_AFTER_PUNCH
            lf = d.get("last_feet_world")
            d["sk_support"] = lf["L"] if lf else None
    d["sk_last"] = stt
    dt = max(0.0, min(0.1, t - d.get("sk_t", t)))
    d["sk_t"] = t
    if clip in ("punch", "kick"):
        hit = bool(getattr(who, "attack_has_hit", False) or getattr(who, "attack_hit_ids", None))
        if hit and not d["sk_contact"]:
            d["sk_contact"] = True
    # Simulation clock (who.state_time) already pauses during MatchSimulation.hit_stop / local_hit_stop;
    # keep visual strike clock strictly locked to simulation state_time so render cadence never diverges!
    te = max(0.0, stt)
    Rt = FW._rot(facing).T
    f = np.asarray(foot, float)
    fig = lambda pw: Rt @ (np.asarray(pw, float) - f)
    opp = _opponent(who)
    ow = None
    if opp is not None:
        ost = _LIVE_FW.get(id(opp))
        if ost is not None and ost.last_world is not None:
            ow = ost.last_world
        else:
            of = np.asarray(_foot_of(opp), float)
            ow = {"head": of + (0, 0, 64.0), "chest": of + (0, 0, 50.0), "belly": of + (0, 0, 42.0)}
    me_head = FW._rot(facing) @ np.asarray(rig.clips["stance"][0]["head"], float) + f

    def toward_me(pw, by):
        pw = np.asarray(pw, float)
        dvec = me_head - pw
        dvec[2] = 0.0
        n = vlen(dvec)
        return pw + (dvec / n * by if n > 1e-6 else 0.0)
    forced_run = str(getattr(who, "live_strike_id", "") or "")
    if clip == "punch" and getattr(who, "attack_momentum", False) and forced_run not in SK.STRIKE_LIBRARY:
        u = te / 0.42
        mode, j, feet = FW.locomotion(rig, st, facing, dt if dt > 1e-6 else (1.0 / 60.0), FW.cycles(rig)[0],
                                      run_cycle_in=FW.cycles(rig)[1])
        return j, SK.clothesline_hands(j, u), feet
    if clip == "kick" and getattr(who, "attack_momentum", False) and forced_run not in SK.STRIKE_LIBRARY:
        return SK.dropkick(te / 0.6), None, None
    if clip == "punch":
        step = 0 if getattr(who, "attack_momentum", False) else int(getattr(who, "combo_step", 0))
        if d.get("sk_style_for") != d["sk_t0"]:
            d["sk_style_for"] = d["sk_t0"]
            d["sk_style"] = _punch_style(who, opp, step, d)
            forced_id = str(getattr(who, "live_strike_id", "") or "")
            d["sk_move_id"] = forced_id if forced_id in SK.STRIKE_LIBRARY else SK.select_punch_move(
                step, d["sk_style"], rig.legend, d.get("sk_n", 0)
            )
        style = d["sk_style"]
        move_id = d["sk_move_id"]
        sdef = SK.STRIKE_LIBRARY[move_id]
        # Renderer is strictly READ-ONLY for gameplay move identity (never mutates who.live_strike_id!)
        who.__dict__["live_strike_fist"] = sdef.hand_fist
        try:
            from ratings import strike_tempo_mult as _st_tempo
            _tp = 1.0 if bool(getattr(who, "attack_momentum", False)) else _st_tempo(who)
            _dur_s = max(0.05, sdef.duration_s * _tp)
        except Exception:
            _dur_s = max(0.05, sdef.duration_s)
        u = te / _dur_s
        whiff = 1.0 if (u > sdef.contact_u + 0.08 and not d["sk_contact"]) else 0.0
        tgt = None
        if ow is not None:
            if opp is not None and str(opp.state) == "block" and sdef.target_height in ("head", "chest"):
                tgt = fig(toward_me(np.asarray(ow["head"], float) + (0, 0, -1.5), 5.5))
            elif sdef.target_height == "midsection":
                tgt = fig(toward_me(np.asarray(ow["belly"], float) + (0, 0, 2.5), 4.0))
            elif sdef.target_height == "chest":
                tgt = fig(toward_me(np.asarray(ow["chest"], float) + (0, 0, 0.5), 3.5))
            elif move_id == "uppercut":
                tgt = fig(toward_me(np.asarray(ow["head"], float) + (0, 0, -4.0), 2.5))
            else:
                tgt = fig(toward_me(np.asarray(ow["head"], float) + (0, 0, -2.2), 3.5))
        if d["sk_contact"] and not d.get("sk_block_done") and opp is not None and str(opp.state) == "block":
            d["sk_block_done"] = True
            ost = _LIVE_FW.get(id(opp))
            if ost is not None:
                ost.block_jolt_t = t                       # the blow drives the guard back
                ost.__dict__["sk_stop_ext"] = t + max(HIT_STOP, sdef.hit_stop_s)
        d["last_punch_t"] = t
        base, bfeet = FW._base_feet(rig)
        j, hands, feet, _ = SK.strike_pose(move_id, base, bfeet, u, tgt, whiff=whiff, rig_height=rig.height)
        if FW.HUMAN_GAIT and move_id in RUN_THROUGH and getattr(who, "attack_momentum", False):
            j, feet = _run_through(rig, st, facing, dt, j)
        return j, hands, feet
    if clip == "kick":
        rnd = d.get("sk_round", False)
        if d.get("sk_kick_for") != d["sk_t0"]:
            d["sk_kick_for"] = d["sk_t0"]
            dist_in = 40.0
            if opp is not None:
                dist_in = math.hypot(opp.x - who.x, opp.y - who.y) / PX_PER_IN
            forced_id = str(getattr(who, "live_strike_id", "") or "")
            d["sk_move_id"] = forced_id if forced_id in SK.STRIKE_LIBRARY else SK.select_kick_move(
                rnd, rig.legend, dist_in, d.get("sk_n", 0)
            )
        move_id = d["sk_move_id"]
        sdef = SK.STRIKE_LIBRARY[move_id]
        # Renderer is strictly READ-ONLY for gameplay move identity (never mutates who.live_strike_id!)
        who.__dict__["live_strike_fist"] = sdef.hand_fist
        try:
            from ratings import strike_tempo_mult as _st_tempo
            _tp = 1.0 if bool(getattr(who, "attack_momentum", False)) else _st_tempo(who)
            _dur_s = max(0.05, sdef.duration_s * _tp)
        except Exception:
            _dur_s = max(0.05, sdef.duration_s)
        u = te / _dur_s
        whiff = 1.0 if (u > sdef.contact_u + 0.08 and not d["sk_contact"]) else 0.0
        tgt = None
        if ow is not None:
            if sdef.target_height == "head":
                tgt = fig(toward_me(np.asarray(ow["head"], float) + (0, 0, -2.5), 3.0))
            elif sdef.target_height == "chest":
                tgt = fig(toward_me(np.asarray(ow["chest"], float) + (0, 0, -1.5), 2.5))
            elif sdef.target_height == "low":
                ow_kn = ow.get("knL", np.asarray(ow["belly"], float) + (0, 0, -18.0))
                tgt = fig(toward_me(np.asarray(ow_kn, float) + (0, 0, 3.0), 2.0))
            else:
                tgt = fig(toward_me(np.asarray(ow["belly"], float) + (0, 0, 2.0), 3.0))
        base, bfeet = FW._base_feet(rig)
        sup_fig = None
        if not bool(getattr(who, "attack_momentum", False)) and move_id != "dropkick":
            sup = d.get("sk_support")
            if sup is not None:
                sf_a, sf_t = fig(sup[0]), fig(sup[1])
                # Only lock support foot if close to natural stance base (prevents Gumby leg stretch during forward lunge!)
                # Keep ankle planted at sf_a, but clamp toe heading to a clean forward stance direction so
                # a mid-turn / mid-walk foot angle can never twist the support leg backward during a kick!
                if float(np.linalg.norm(sf_a[:2] - np.asarray(bfeet["L"][0], float)[:2])) <= 6.5:
                    base_toe_off = np.asarray(bfeet["L"][1], float) - np.asarray(bfeet["L"][0], float)
                    td = sf_t[:2] - sf_a[:2]
                    if float(np.linalg.norm(td)) < 1e-4 or abs(math.atan2(-td[0], td[1])) > math.radians(32.0):
                        sf_t = sf_a + base_toe_off
                    sup_fig = (sf_a, sf_t)
        legs = rig.__dict__.get("_kick_legs")
        if legs is None:
            legs = rig.__dict__["_kick_legs"] = rig.leg_info(base, "R")
        j, hands, feet, _ = SK.strike_pose(
            move_id, base, bfeet, u, tgt, whiff=whiff, legs=legs, support_fig=sup_fig, rig_height=rig.height
        )
        return j, hands, feet
    # Biomechanical hit reactions matched precisely to the incoming strike's zone, direction & power.
    # WRC6.4: chosen once, when the reaction starts: the attacker's strike id clears ~0.2 s in, and
    # re-choosing then switched the reaction mid-way (the head and hands snapped 14 in in a frame)
    base, bfeet = FW._base_feet(rig)
    if d.get("sk_react_n") != d.get("sk_n"):
        by = getattr(who, "struck_by", None)
        kind = getattr(who, "struck_kind", "")
        atk_move_id = str(getattr(by, "live_strike_id", "") or "") if by is not None else ""
        if atk_move_id in SK.STRIKE_LIBRARY:
            sdef = SK.STRIKE_LIBRARY[atk_move_id]
            react = (sdef.hit_reaction, 0.46 if sdef.heavy else 0.36, sdef.reaction_dir, 1.15 if sdef.heavy else 0.85)
        elif clip == "body_hit" or kind == "kick":
            react = ("body_fold", 0.44, 0.0, 1.0)
        else:
            step = int(getattr(who, "struck_step", 1))
            react = ("head_light" if step == 0 else ("head_heavy" if step >= 2 else "head_medium"), 0.42,
                     1.0 if step == 0 else -1.0, 1.0)
        d["sk_react_n"], d["sk_react"] = d.get("sk_n"), react
    rkind, rdur, rdir, pwr = d["sk_react"]
    return SK.hit_reaction_pose(rkind, min(1.0, te / rdur), base, bfeet, hit_side=rdir, intensity=pwr,
                                rig_height=rig.height)


RUN_THROUGH = ("running_lariat", "running_spear")
THROUGH_WAIST = math.radians(38.0)


def _run_through(rig, st, facing: float, dt: float, sj: dict):
    """WRC36: a clothesline or a spear is thrown on the run: the blow above the hips, his stride under it
    (his legs held one lunge while he slid 55 in across the mat)."""
    from render3d import run_gait as RG
    rj, feet = RG.run(rig, st, facing, dt, math.hypot(*st.vel))
    rp, sp = rj["pelvis"], sj["pelvis"]
    dz = min(0.0, sp[2] + RG.body(rig)["dz"] / rig._hip_s - rp[2])            # a spear goes in low
    out = {}
    for n, p in rj.items():
        q = p if n in FW_LEGS or n == "pelvis" else [rp[i] + sj[n][i] - sp[i] for i in range(3)]
        out[n] = [float(q[0]), float(q[1]), float(q[2]) + dz]
    # the arm brings the hips round with it once the waist has turned as far as a waist does
    hl, sl = (math.atan2(out[b][1] - out[a][1], out[b][0] - out[a][0]) for a, b in (("hipL", "hipR"), ("shL", "shR")))
    over = (sl - hl + math.pi) % (2.0 * math.pi) - math.pi
    over -= max(-THROUGH_WAIST, min(THROUGH_WAIST, over))
    if over:
        c, s, o = math.cos(over), math.sin(over), out["pelvis"]
        for n in ("hipL", "hipR", "knL", "knR"):
            x, y = out[n][0] - o[0], out[n][1] - o[1]
            out[n] = [o[0] + c * x - s * y, o[1] + s * x + c * y, out[n][2]]
    return out, feet


FW_LEGS = ("hipL", "hipR", "knL", "knR", "anL", "anR", "toL", "toR")


def _punch_style(who, opp, step: int, d: dict) -> str:
    """Which punch this is: an uppercut for a man doubled over, sometimes a body shot (cross / hook),
    otherwise to the head. Deterministic per punch (no random state in the presentation)."""
    forced = getattr(who, "proto_punch_style", "")
    if forced:
        return forced                      # the sim decided (a body shot under a high guard)
    if opp is None or step == 0:
        return "head"
    hunched = (str(opp.state) in ("hit",) and getattr(opp, "struck_kind", "") == "kick") or _winded(opp) > 0.5
    if hunched and step >= 1:
        return "uppercut"
    n = d.get("sk_n", 0)
    if (n * 7 + step * 3) % 10 < (4 if step == 1 else 3):
        return "body"
    return "head"


FIST_CLOSED = 1.0
FIST_RATE = 7.0                 # per second: a hand opens / closes in ~0.15 s
GRIP_CURL = 0.55                # WRC6.6: a holding hand's curl (live_rig.HAND_POSES["grip"])
PRESS_CURL = 0.15               # a hand pressing flat (a cover's shoulder push)


def _grip_fists(hands, weight: float = 1.0, press: tuple = ()) -> tuple:
    """WRC6.6: hand shapes for a paired pose: a hand placed by IK on the other body holds it (curled
    by the grip's weight); a hand in `press` pushes flat; a free hand stays open."""
    out = []
    for side in ("L", "R"):
        if hands and side in hands and hands[side] is not None:
            out.append(PRESS_CURL if side in press else GRIP_CURL * max(0.0, min(1.0, float(weight))))
        else:
            out.append(0.0)
    return (out[0], out[1])
OPEN_HAND_CLIPS = {"tie", "pin", "sub", "whip", "corner", "down", "getup", "hit", "body_hit", "fall", "cover"}
OPEN_HAND_STATES = {"down", "getup", "fall", "down_roll", "floor_flat", "pin_atk", "pin_vic", "sub_atk", "sub_vic",
                    "top_rope", "corner_stun", "dive", "grapple", "grapple_lock", "thrown", "lifted"}


APRON_HALF_RATE = True        # WRC14.1: wrestlers waiting on the apron are posed at 30 Hz, alternating frames
_APRON_CACHE: dict = {}       # id(wrestler) -> (tick, item, sprite)
_APRON_N = 0                  # wrestlers on the apron this frame (set by scene())


def _live_item(legend, clip, u, loop, facing3d, foot, floor, who=None, override=None):
    """override: {"joints": figure joints (skip the clip), "hands": {"L"/"R": figure point},
    "feet": {...}, "look": (yaw, pitch)} - poses built from both bodies (lock-up, moves)."""
    if APRON_HALF_RATE and who is not None and not override and getattr(who, "role", "") == "apron" and X.active(who) is None \
            and "apron_from" not in who.__dict__:
        tick = int(round(_LIVE_T * 60.0))
        every = 3 if _APRON_N >= 4 else 2        # a full Survivor Series apron: 20 Hz each
        phase = (id(who) // 16) % every           # spread the bodies over the ticks
        hit = _APRON_CACHE.get(id(who))
        if hit is not None and 0 < tick - hit[0] < every and (tick % every) != phase:
            _LIVE_ITEMS.append(hit[1])            # the pose from the last solved tick
            return hit[2]
        n_before = len(_LIVE_ITEMS)
        spr = _live_item_full(legend, clip, u, loop, facing3d, foot, floor, who, override)
        if spr is not None and len(_LIVE_ITEMS) > n_before:
            _APRON_CACHE[id(who)] = (tick, _LIVE_ITEMS[-1], spr)
        return spr
    return _live_item_full(legend, clip, u, loop, facing3d, foot, floor, who, override)


from render3d import cage_climb as CAGE, rope_cross as RX  # noqa: E402

DROP_STATES = ("elbow_drop", "leg_drop", "knee_drop", "fist_drop")


def _live_item_full(legend, clip, u, loop, facing3d, foot, floor, who=None, override=None):
    rig = _live_rig(legend)
    override = override or {}
    if who is not None and "joints" not in override and (str(getattr(who, "state", "")) in CAGE.STATES or "_cage_last" in who.__dict__):
        foot, facing3d = CAGE.spot(who, foot, facing3d, _LIVE_T)       # WRC33
    if "joints" not in override and not rig.clips.get(clip):
        return None
    cross = X.active(who) if who is not None and "joints" not in override else None
    if cross is not None and cross["t"] < 0.0:                         # WRC45: walking to the ropes
        x, y = X.where(cross)
        out_side = cross["inward"] and cross["way"] == "climb"
        foot = (x, y, 0.0 if out_side else float(RS.MAT_H))
        nx, ny = X.NORMALS[cross["side"]]
        facing3d = math.atan2(ny, nx) + (math.pi if cross["inward"] else 0.0)
        clip, cross = "walk", None
    elif cross is not None:                                            # on his way through them
        foot, facing3d, moment = RX.place(cross, rig)
        clip = "stance"
    elif who is not None and "joints" not in override and "apron_from" in who.__dict__:
        off = who.apron_from                                           # along the apron to his place by the post
        left = math.hypot(*off)
        k = max(0.0, left - 42.0 * max(0.0, min(0.1, _LIVE_T - _LIVE_FW[id(who)].t if id(who) in _LIVE_FW else 0.0))) / max(left, 1e-6)
        if left < 0.5 or getattr(who, "role", "") != "apron":
            del who.__dict__["apron_from"]
        else:
            who.apron_from = [off[0] * k, off[1] * k]
            foot, clip = (foot[0] + off[0] * k, foot[1] + off[1] * k, foot[2]), "walk"
    # baked paired-move victims carry their lift height in their joints (tools/export_pose_set.py)
    z = floor if (clip.endswith("-vic") and "joints" not in override) else foot[2]
    foot_used = (foot[0], foot[1], z)
    solo = who is not None and not clip.startswith("mv-")
    st = None
    mode = override.get("mode", clip)
    joints = override.get("joints")
    feet = override.get("feet")
    if who is not None and LIVE_FOOTWORK:
        from render3d import footwork as FW
        st = _LIVE_FW.get(id(who))
        if st is None:
            st = _LIVE_FW[id(who)] = FW.State(_LIVE_T, facing3d, foot_used)
        gap = _LIVE_T - st.t
        if gap > STALE_GAP or gap < 0.0:
            # not drawn for a while (paused, skipped frames, a replay): don't blend from, or plant
            # feet at, a pose that is no longer where he is
            st.last_world = st.fade_from = None
            st.mode = ""
            st.planted.clear()
            st.step = None
            for k in ("locks", "release", "springs", "last_feet_world", "feet_from", "last_hands_world", "hands_from", "lock_prev_y", "lim_L", "lim_t"):
                st.__dict__.pop(k, None)
            st.facing = facing3d
            st.last_foot = np.asarray(foot_used, float)
            st.vel[:] = 0.0
        dt = max(0.0, min(0.1, gap))
        st.t = _LIVE_T
        FW.track_velocity(st, foot_used, dt)
        if solo:
            wst_f = str(getattr(who, "state", ""))
            turns = int(getattr(who, "mat_turns", 0))
            if turns != st.__dict__.get("mat_turns", turns):               # WRC47: over: the same body, faced the other way
                st.facing = FW._wrap(st.facing + math.pi)
            st.mat_turns = turns
            if cross is not None or wst_f == "rope_brace" or (wst_f == "rope_rebound" and float(getattr(who, "state_time", 0.0)) < 0.08):
                # Rope brace already smooth-pivots in sim; lock rendered facing so launch never plays backpedal/sidestep!
                st.facing = facing3d
            else:
                from render3d import style
                facing3d = FW.smooth_facing(st, facing3d, dt, style.get(legend, "turn_tau"))
        else:
            st.facing = facing3d                       # moves: the choreography's exact facing
        if clip in ("walk", "run") and joints is None:
            from sim_style import wear_of
            is_run_st = str(getattr(who, "state", "")) in ("rope_run", "rope_rebound", "run")
            mode, joints, feet = FW.locomotion(rig, st, facing3d, dt, FW.cycles(rig)[0],
                                               guard=0.0 if is_run_st else _guard_up(who), wear=wear_of(who),
                                               run_cycle_in=FW.cycles(rig)[1],
                                               running=is_run_st, sell_zone=getattr(who, "sell_zone", None),
                                               seed=_seed_of(who))
            if str(getattr(who, "state", "")) == "rope_rebound":
                joints = _rope_bounce(joints, float(getattr(who, "state_time", 0.0)))
    if cross is not None:
        joints, feet, h_x = RX.pose(cross, moment, rig, foot_used, facing3d, _LAST_ROPES)
        who.__dict__["live_ring_hands"] = h_x
        mode = "ring:cross"
        override = dict(override, ground=False, fist=RX.fists(moment))
    if joints is None and solo:
        rp = _ring_pose(who, rig, u, facing3d, foot_used, st)
        if rp is not None and len(rp) == 3:
            facing3d = rp[2]
            rp = rp[:2]
        if rp is not None:
            joints, f3 = rp
            feet = f3 if f3 is not None else feet
            mode = "ring:" + str(who.state)
    if joints is None and solo and clip == "taunt":
        # WRC6.3: a captured taunt by archetype (the CPU's taunt; the winner's celebration loops it)
        wst_t = str(getattr(who, "state", ""))
        clip_t = poses.taunt_clip(getattr(who, "roster_id", legend), _seed_of(who))
        t_t = float(getattr(who, "state_time", 0.0))
        if wst_t == "taunt":
            joints = poses.taunt(clip_t, t_t)
        else:
            joints = poses.celebrate(clip_t, t_t, rig.clip_joints("taunt", 0.0, False, LIVE_SMOOTH))
    if joints is None and solo and LIVE_ALIVE:
        # Phase 6: selling on the mat, staged get-ups, a stumble once up
        from render3d import recovery
        from sim_style import wear_of
        wst = str(who.state)
        if clip != "down":
            who.__dict__.pop("_sit_k", None)
        if clip == "down" and wst in ("down", "floor_flat", "bumped", "down_roll"):
            tt = float(getattr(who, "state_time", 0.0))
            if wst == "down_roll":                                         # WRC47: one clock through a roll
                tt, wst = tt + float(getattr(who, "down_roll_saved_t", 0.0)), "down"
            if st is not None:
                # WRC6.4: the sim's down clock jumps on each wake-up mash tap; the pose catches up
                # smoothly instead of skipping ahead (the head swung 20 in in one frame)
                prev_t, prev_at, prev_st = st.__dict__.get("down_clock", (None, None, None))
                if prev_t is not None and prev_st == wst and tt >= prev_t and 0.0 <= _LIVE_T - prev_at < 0.1:
                    tt = min(tt, prev_t + (_LIVE_T - prev_at) * recovery.DOWN_CATCHUP)
                elif prev_t is not None and prev_st == wst and 0.0 <= _LIVE_T - prev_at < 0.1 \
                        and prev_t - tt < DOWN_REWIND_MAX_S:
                    # WRC25.3: a stomp or a drop on him winds that clock back: he sinks back down
                    # (his hands jumped up to 19 in in one frame)
                    tt = max(tt, prev_t - (_LIVE_T - prev_at) * recovery.DOWN_CATCHUP)
                st.down_clock = (tt, _LIVE_T, wst)
            joints = recovery.down_pose(who, wear_of(who), tt)
            if st is not None:
                st.mat_lay = recovery.arms_of(joints)                      # WRC49: he gets up from here
        elif clip == "getup":
            g_dur, g_prone = float(getattr(who, "getup_dur", 0.7)), bool(getattr(who, "getup_prone", False))
            if wst == "getup" and getattr(who, "mat_rise", None) is None:
                import mat_work
                if mat_work.on(who):                                       # WRC49: the same way up from the first frame on
                    mat_work.way_up(who)
            if st is not None and st.__dict__.get("last_clip") not in ("down", "getup"):
                st.__dict__.pop("mat_lay", None)
            if st is not None and st.__dict__.get("last_clip") != "getup":
                st.rise = "" if getattr(who, "mat_rise", None) else recovery.pick_rise(who, g_dur, g_prone)          # WRC27.2
            way = getattr(who, "mat_rise", None) or ((st.__dict__.get("rise", "") if st is not None else ""), False)
            joints = recovery.getup_pose(u, g_dur, prone=g_prone, clip=way[0], flat=way[1],
                                         lay=st.__dict__.get("mat_lay") if st is not None and g_prone else None)
        elif clip == "fall" and wst == "fall" and getattr(who, "role", "") != "eliminated":
            joints = recovery.fall_pose(who, u, wear_of(who))              # WRC27.1
        if st is not None:
            prev = st.__dict__.get("last_clip")
            if prev == "getup" and clip != "getup":
                st.stumble_t0 = _LIVE_T
            if prev == "fall" and clip == "down":
                st.bounce_t0 = _LIVE_T
                camera_kick(CAMERA_KICK["knockdown"])
                # WRC21.3: Capture incoming horizontal velocity for momentum-carrying knockdown shoulder-roll
                spd_land = float(math.hypot(float(st.vel[0]), float(st.vel[1])))
                if spd_land >= 24.0:
                    a_l = -(facing3d - math.pi / 2.0)
                    lat_l = math.cos(a_l) * float(st.vel[0]) - math.sin(a_l) * float(st.vel[1])
                    st.land_roll = (_LIVE_T, spd_land, 1.0 if lat_l >= 0.0 else -1.0)
            if clip == "down" and joints is not None and "bounce_t0" in st.__dict__:
                joints = _mat_bounce(joints, _LIVE_T - st.bounce_t0)
            if clip == "down" and joints is not None and "land_roll" in st.__dict__:
                rt0, rspd, rsgn = st.land_roll
                joints = recovery.knockdown_roll(joints, _LIVE_T - rt0, rspd, rsgn)
            st.last_clip = clip
            if clip == "stance" and "stumble_t0" in st.__dict__:
                base = joints if joints is not None else rig.clip_joints(clip, u, loop, LIVE_SMOOTH)
                joints = recovery.stumble(base, _LIVE_T - st.stumble_t0, wear_of(who))
    hands = override.get("hands")
    mat = _on_the_mat(who, st, clip, u) if solo and st is not None and joints is not None and clip in ("down", "getup") else None
    if hands is None and who is not None:
        hands = who.__dict__.pop("live_ring_hands", None)          # a ring-layer pose's hands (the stomp)
    if joints is None and solo and LIVE_STRIKES and st is not None and str(who.state) == "block":
        from render3d import strikes as SK
        jt = st.__dict__.get("block_jolt_t", -9.0)
        jolt = max(0.0, 1.0 - (_LIVE_T - jt) / 0.22) if _LIVE_T >= jt else 0.0
        joints, hands = SK.block(rig.clip_joints("stance", (_LIVE_T * 0.6) % 1.0, True), jolt * jolt)
        mode = "block"
    if joints is None and solo and LIVE_STRIKES and st is not None and clip in ("punch", "kick", "hit", "body_hit"):
        res = _live_strike(who, clip, rig, st, foot_used, facing3d)
        if res is not None:
            joints, h2, f2 = res
            hands = h2 if h2 is not None else hands
            feet = f2 if f2 is not None else feet
    if joints is None:
        joints = rig.clip_joints(clip, u, loop, LIVE_SMOOTH)
    if who is not None and LIVE_ALIVE and not str(mode).startswith("ring:"):
        from render3d import alive
        from sim_style import wear_of
        joints = alive.apply(joints, clip, _LIVE_T, getattr(who, "roster_id", id(who)), wear_of(who), _winded(who),
                             _calm(who), _guard_up(who) if who.state == "idle" else 0.0)
    if solo and who is not None and clip == "kick" and joints is not None:
        from render3d import feel as _feel
        joints = _feel.pelvic_kick_dynamics(joints)
    if solo and who is not None and str(getattr(who, "state", "")) in ("hit", "block", "dizzy", "corner_stun", "idle", "walk"):
        from render3d import feel as _feel
        joints = _feel.live_recoil(who, joints, facing3d)      # the blow snaps the upper body away
    if st is not None:
        from render3d import footwork as FW
        joints = FW.crossfade(st, mode, joints, foot_used, facing3d, _LIVE_T)
        if clip in PLANT_CLIPS and feet is None and str(getattr(who, "state", "")) not in NO_PLANT_STATES \
                and not getattr(who, "attack_momentum", False):
            wid = FW.stance_width(rig) if clip in ("stance", "punch", "hit", "body_hit") else None
            if clip == "punch":                 # quick shuffle steps under a punch
                feet = FW.plant_feet(st, rig, joints, foot_used, facing3d, _LIVE_T, step_dur=0.1, trigger_in=2.5,
                                     width=wid)
            elif str(getattr(who, "state", "")) == "rope_brace":
                # WRC6.1: the 180-degree turn off the ropes: quick pivot steps, lifted clear of the mat
                # (a slow 2.2 in catch-up step dragged each boot round the turn)
                feet = FW.plant_feet(st, rig, joints, foot_used, facing3d, _LIVE_T, step_dur=0.11, trigger_in=2.5,
                                     width=wid, lift=5.5)
            else:
                feet = FW.plant_feet(st, rig, joints, foot_used, facing3d, _LIVE_T, width=wid)
        else:
            st.planted.clear()
            st.step = None
        if mode not in ("walk", "backpedal", "run", "sidestep"):
            # Smooth 100ms release of planted foot locks across state boundaries (no abrupt pop!)
            if "locks" in st.__dict__:
                if "lock_exit_t" not in st.__dict__:
                    st.lock_exit_t = _LIVE_T
                elif (_LIVE_T - st.lock_exit_t) > 0.10 or mode in ("fall", "down", "dive"):
                    st.__dict__.pop("locks", None)
                    st.__dict__.pop("release", None)
                    st.__dict__.pop("lock_prev_y", None)
                    st.__dict__.pop("lock_exit_t", None)
        else:
            st.__dict__.pop("lock_exit_t", None)
    look = override.get("look")
    if look is None and solo and LIVE_HEADLOOK and cross is None:
        from render3d import headlook
        look = headlook.update(who, _LIVE_SIM, clip, _LIVE_T, facing3d, foot, joints, _foot_of)
    if st is not None:
        feet = FW.fade_feet(st, rig, joints, feet, foot_used, facing3d, _LIVE_T)
        hands = FW.fade_hands(st, rig, joints, hands, foot_used, facing3d, _LIVE_T)
    is_airborne_strike = (who is not None and str(getattr(who, "live_strike_id", "")) == "dropkick" and clip == "kick")
    ground = bool(override["ground"]) if "ground" in override else (
        not is_airborne_strike and clip not in rig.noground and not clip.startswith("mv-")
    )
    if who is not None and mode.startswith("ring:") and str(who.state) in DROP_STATES:
        # leg-realism pass: the drops' hand-set poses are grounded like any pose (the lowest boot at the
        # hop's height in the air, the body on the mat after); ungrounded, the body hung 30 in under
        # the hop and the boots went through the mat
        ground = True
    ground_on = None
    if st is not None:
        if mode == "run" or st.__dict__.get("r_t") == st.t:       # (a running clothesline runs too)
            # WRC6.1: ground the run only while a boot is pinned (both boots, so neither dips under the
            # mat); with both feet up the body holds that height, a real flight phase
            # (WRC36: the run of render3d.run_gait stands on its own legs, the mat at height 0)
            ground_on = ("L", "R") if st.__dict__.get("locks") and st.__dict__.get("r_t") != st.t else ()
        else:
            st.__dict__.pop("run_dz", None)
    from render3d.live_rig import aimed_kick, hip_cap
    import contextlib
    # an aimed kick (render3d.strikes) keeps its authored path to the contact point: the hip range cap
    # would land the boot inches short of the man it hits (its chamber reaches ~170 deg of hip flexion)
    if st is not None:
        if clip == "kick":
            st.kick_t = _LIVE_T
        # WRC25.3: out of a kick the hip's range cap comes on over the blend (at once, it dropped a
        # raised boot 17 in in one frame)
        since = _LIVE_T - st.__dict__.get("kick_t", -9.0)
        cap = max(0.0, min(1.0, since / FW.FADE_DEFAULT)) if since >= 0.0 else 1.0
    else:
        cap = 1.0
    rig.own_knees = solo and joints is not None and (clip == "down" or str(getattr(who, "state", "")) == "getup")
    with (aimed_kick() if clip == "kick" else hip_cap(cap) if cap < 1.0 else contextlib.nullcontext()):
        skin = rig.mat_skin(joints, mat, st.__dict__, _LIVE_T, look) if mat is not None else \
            rig.skin_mats(joints, ground=ground, look=look, feet=feet, hands=hands,
                             state=st.__dict__ if st is not None else None, now=_LIVE_T,
                             limit=clip not in UNLIMITED_CLIPS, ground_on=ground_on)
    item = {"legend": legend, "skin": skin, "foot": foot_used, "facing": facing3d}
    if cross is not None:
        item["gap"] = moment["gap"]
    # closed fists for fighting (stance, footwork, strikes, the guard); open hands for chops, slaps,
    # knee-clinch, grabs, holds, pins, selling and working the ropes. Eased smoothly per hand.
    strike_fist = who.__dict__.pop("live_strike_fist", None) if who is not None else None
    want = override.get("fist")
    if want is not None:
        want_pair = want if isinstance(want, tuple) else (float(want), float(want))
    elif who is not None and str(getattr(who, "state", "")) in CAGE.STATES:
        want_pair = (CAGE.GRIP, CAGE.GRIP)                  # WRC33: fingers closed on the bars
    elif strike_fist is not None:
        want_pair = (float(strike_fist[0]), float(strike_fist[1]))
    elif clip == "walk" and (who is None or _guard_up(who) < 0.65):
        # Relaxed, loosely curled natural hands while walking in the open ring (tightens to fists in close guard)
        want_pair = (0.30, 0.30)
    else:
        wst = str(getattr(who, "state", "")) if who is not None else ""
        open_ = (clip.startswith("mv-") or clip in OPEN_HAND_CLIPS or wst in OPEN_HAND_STATES
                 or mode.startswith("ring:") and wst not in ("stomp", "elbow_drop", "knee_drop", "fist_drop"))
        v = 0.0 if open_ else FIST_CLOSED
        want_pair = (v, v)
    if st is not None:
        dtf = max(0.0, min(0.1, _LIVE_T - st.__dict__.get("fist_t", _LIVE_T)))
        st.fist_t = _LIVE_T
        cur = st.__dict__.get("fist_pair", want_pair)
        step = FIST_RATE * dtf
        cur_l = want_pair[0] if abs(want_pair[0] - cur[0]) <= step else cur[0] + math.copysign(step, want_pair[0] - cur[0])
        cur_r = want_pair[1] if abs(want_pair[1] - cur[1]) <= step else cur[1] + math.copysign(step, want_pair[1] - cur[1])
        st.fist_pair = (cur_l, cur_r)
        want_pair = st.fist_pair
    if who is not None and getattr(who, "held_weapon", ""):
        want_pair = (want_pair[0], max(float(want_pair[1]), 0.85))
    item["fist"] = (float(want_pair[0]), float(want_pair[1]))
    if st is not None:
        FW.remember_feet(st, rig, foot_used, facing3d, skin)
        M = np.eye(4)
        M[:3, :3] = FW._rot(facing3d)
        M[:3, 3] = foot_used
        hdt = _LIVE_T - st.__dict__.get("hair_t", _LIVE_T)
        st.hair_t = _LIVE_T
        hdt = max(0.0, min(0.1, hdt))
        item["dangle"] = (FW.hair_spring(st, rig.head_world(skin, M), hdt),
                          FW.hair_spring(st, rig.bone_world("LeftForeArm", skin, M), hdt, "armL", FW.TASSEL),
                          FW.hair_spring(st, rig.bone_world("RightForeArm", skin, M), hdt, "armR", FW.TASSEL))
        if who is not None:
            if getattr(who, "held_weapon", ""):
                rh = rig.bone_world("RightHand", skin, M)
                rfa = rig.bone_world("RightForeArm", skin, M)
                _WEAPON_HAND[id(who)] = (rh, rh - rfa, float(facing3d))
            else:
                _WEAPON_HAND.pop(id(who), None)
    if who is not None and POP_ABSORB:
        item["foot"] = _absorb_pop(who, rig, skin, foot_used, facing3d)
    if who is not None:
        item.update(_rope_side(who, cross))
    _LIVE_ITEMS.append(item)
    return {"shadow_only": True, "foot": foot, "floor_z": floor, "shadow": (16.0, 8.0)}


def _on_the_mat(who, st, clip: str, u: float) -> dict | None:
    """WRC49: what carries a man who lies, sits up or gets up (live_rig.mat_skin); None for a way up without contacts."""
    from render3d import recovery
    prone = bool(getattr(who, "getup_prone" if clip == "getup" else "down_prone", False))
    if clip == "getup":
        way = getattr(who, "mat_rise", None) or (st.__dict__.get("rise", ""), False)
        return recovery.holds(way[0], u, prone, way[1], st.__dict__.get("mat_lay") if prone else None) if way[0] else None
    return recovery.sitting(0.0 if prone else float(who.__dict__.get("_sit_k", 0.0)), recovery.MM.sits_right(recovery._seed(who)))


def _rig_sprite(legend, clip, u, loop, facing3d, foot, floor, cam, fallback="stance", who=None):
    clips = _clip_names(legend)
    if clips is None:
        return None
    for c in (clip, CLIP_FALLBACK.get(clip, fallback), fallback):
        if clips.get(c):
            clip = c
            break
    if not clips.get(clip):
        return None
    if legend in LIVE_LEGENDS:
        return _live_item(legend, clip, u, loop, facing3d, foot, floor, who)
    rs = _rig_set(legend)
    seq = rs["clips"].get(clip)
    n = len(seq)
    idx = int(u * n) % n if loop else min(n - 1, max(0, int(round(u * (n - 1)))))
    m = rs["meta"]
    rel = math.degrees(facing3d) - cam.azimuth_deg
    k = int(round((rel + m["cam_az"]) / 45.0)) % 8
    surf, x0, bot = seq[idx].get(k) or next(iter(seq[idx].values()))
    ipp = m["ortho_in"] / m["size"]
    drop = m["size"] / 2.0 - m["target_z"] * math.cos(math.radians(m["elevation"])) / ipp - bot
    return {"surf": surf, "foot": foot, "floor_z": floor, "anchor_px": m["size"] / 2.0 - x0, "anchor_drop_px": drop,
            "in_per_px": ipp, "flip": False, "shadow": (16.0, 8.0)}


def _rig_clip(w):
    """(clip, normalised time or phase, loop) for a wrestler's own state."""
    st = str(w.state)
    t = float(getattr(w, "state_time", 0.0))
    if st == "walk":
        return "walk", (w.anim_dist / PX_PER_IN / poses.WALK_CYCLE_IN) % 1.0, True
    if st in ("run", "rope_run", "rope_rebound"):
        return "run", (w.anim_dist / PX_PER_IN / poses.RUN_CYCLE_IN) % 1.0, True
    if st == "punch":
        from combat_rules import strike_total_duration
        dur = strike_total_duration("punch", w.combo_step, w.attack_momentum, landed=bool(w.attack_has_hit or w.attack_hit_ids))
        return "punch", min(1.0, t / max(0.05, dur)), False
    if st == "kick":
        from combat_rules import strike_total_duration
        dur = strike_total_duration("kick", 0, w.attack_momentum, landed=bool(w.attack_has_hit or w.attack_hit_ids))
        return "kick", min(1.0, t / max(0.05, dur)), False
    if st == "stomp":
        return "big_boot", min(1.0, t / 0.5), False
    if st in ("elbow_drop", "leg_drop", "knee_drop", "fist_drop"):
        return "elbow_drop", 0.0 if w.z > 6.0 else 1.0, False
    if st in ("hit", "corner_stun", "dizzy"):
        return ("body_hit" if getattr(w, "struck_kind", "") == "kick" else "hit"), min(1.0, t / 0.4), False
    if st == "fall":
        return "fall", min(1.0, t / fall_flight_time(w)), False
    if st == "getup":
        return "getup", min(1.0, t / max(0.3, getattr(w, "getup_dur", 0.7))), False
    if st in ("down", "floor_flat", "kneel", "bumped", "down_roll", "throw_vic"):
        return "down", 0.0, False
    if st in ("taunt", "celebrate", "victory"):
        return "taunt", 0.0, False
    if st in ("grapple", "paired"):
        return "tie", (t * 0.8) % 1.0, True
    return "stance", (t * 0.6) % 1.0, True


def rig_sprite(w, cam: Camera):
    """Sprite for a legend with a rendered character set (own state), or None."""
    legend = str(getattr(w, "roster_id", ""))
    if _clip_names(legend) is None:
        return None
    clip, u, loop = _rig_clip(w)
    foot, floor = _foot_world(w.x, w.y, shown_z(w), w.outside_ring)
    if str(getattr(w, "state", "")) == "top_rope":
        ct = max(0.0, float(getattr(w, "corner_climb_t", 0.0)))
        start_xyz = getattr(w, "corner_climb_start", None)
        if ct > 0.0 and start_xyz is not None:
            k = max(0.0, min(1.0, ct / 0.24))
            sf, _ = _foot_world(start_xyz[0], start_xyz[1], start_xyz[2], w.outside_ring)
            foot = (foot[0] + (sf[0] - foot[0]) * k, foot[1] + (sf[1] - foot[1]) * k, foot[2] + (sf[2] - foot[2]) * k)
    return _rig_sprite(legend, clip, u, loop, to_3d_facing(w.facing_angle), foot, floor, cam, who=w)


STANDING_MOVES = ("eye_rake", "chokehold", "headbutt", "atomic_drop", "knee_lift", "clubbing_forearm", "european_uppercut")     # WRC26.1, WRC30
DOWN_REWIND_MAX_S = 0.6         # WRC25.3: a hit on the mat rewinds the down clock by up to 0.38 s
WHIP_FOLLOW_S = 0.22             # WRC25.3: the thrower's arm coming back after he lets go
WHIP_TIME = 0.45                 # seconds of the whip itself (the sim's throw phase)
ROPE_BOUNCE_TIME = 0.28          # a runner leaning back into the ropes after hitting them


DROP_EASE_S = 0.13            # s from one phase of a leaping drop into the next


def _drop_phase(who, t: float, z: float) -> float:
    """0 gathered, 1 in the air, 2 landed: eased over DROP_EASE_S (the fall starts turning into the
    landing once he is under half the height he reached)."""
    m = who.__dict__.setdefault("_drop_fx", {"t": -1.0, "v": 0.0, "top": 0.0})
    if t < m["t"] or m["t"] < 0.0:
        m.update(t=t, v=0.0, top=0.0, landing=False)
    m["top"] = max(m["top"], z)
    falling = m["top"] > 6.0 and z < 0.5 * m["top"] and float(getattr(who, "z", 0.0)) <= m.get("z", 0.0)
    m["z"] = float(getattr(who, "z", 0.0))
    m["landing"] = bool(m.get("landing")) or falling
    goal = 2.0 if m["landing"] else (1.0 if z > 1.0 else 0.0)
    step = (t - m["t"]) / DROP_EASE_S
    m["v"] = min(goal, m["v"] + step) if goal >= m["v"] else goal
    m["t"] = t
    v = m["v"]
    f = v - int(v)
    return int(v) + f * f * (3.0 - 2.0 * f)


def _drop_shape(P, choreo, wst: str, air: bool, z: float) -> dict:
    """The leap (air) and landing poses of the four ground drops."""
    if wst == "leg_drop":
        if air:
            return choreo.base("legdrop_air")
        # WRC48: sat on the mat, both legs out along it (one shin hung straight down and held him 30 in up)
        return P.pose(lean=-12, legs=((92, 2), (96, 24)), arms=((-30, 34, 16), (-30, 34, 16)), stance_w=8.0, ground=False)
    if wst == "knee_drop":
        # upright hop, one knee tucked and driven down into him; lands kneeling on it
        return (P.pose(lean=8, legs=((62, 118), (18, 70)), arms=((70, 30, 60), (40, 26, 70)), stance_w=7.0, ground=False)
                if air else
                P.pose(lean=22, legs=((34, 128), (78, 96)), arms=((30, 22, 50), (36, 24, 60)), stance_w=9.0,
                       head_pitch=-16.0))
    if wst == "fist_drop":
        # the theatrical fist drop: fist cocked high on the hop, then down on one knee, fist driven in
        return (P.pose(lean=4, legs=((30, 60), (10, 50)), arms=((165, 14, 40), (30, 30, 50)), stance_w=8.0, ground=False)
                if air else
                P.pose(lean=38, legs=((80, 100), (20, 124)), arms=((58, 6, 12), (20, 34, 60)), stance_w=9.0,
                       head_pitch=-24.0))
    # leaping: the body tips forward through the air, the elbow cocked under him; lands across him
    k = max(0.0, min(1.0, (60.0 - z) / 60.0)) if air else 1.0
    return P.tilt(choreo.base("elbow_air"), 35.0 + 53.0 * k, lift=-3.5)


def _ring_pose(who, rig, u, facing, foot, st):
    """(joints, feet) for the turnbuckle, the dive, the corner slump, the stomp and the drops, or None."""
    from render3d import choreo, poses as P, footwork as FW
    from render3d.alive import UPPER, HIPS, _pitch_about
    wst = str(getattr(who, "state", ""))
    t = float(getattr(who, "state_time", 0.0))
    z = float(getattr(who, "z", 0.0))
    if wst in CAGE.STATES:
        jc, fc, hc = CAGE.pose(who, foot, facing)              # WRC33: every hand and boot on a bar
        if hc is not None:
            who.live_ring_hands = hc
        return jc, fc, facing
    if wst == "top_rope":
        # crouched on the second rope in the corner, hands on the top rope either side, sizing him up
        climb = max(0.0, float(getattr(who, "corner_climb_t", 0.0)) / 0.24)
        j = P.pose(lean=22, legs=((64, 96), (52, 84)), arms=((70, 70, 40), (70, 70, 40)), stance_w=6.0,
                   head_pitch=-8.0, ground=True)
        if climb > 0.0:
            j = P.lerp_pose(j, P.pose(lean=10, legs=((80, 110), (10, 20)), arms=((150, 30, 30), (150, 30, 30)),
                                      ground=True), climb)
        return j, None
    if wst == "dive":
        # Off the top rope: distinct Frog Splash, Flying Crossbody (true 3D side-on), and Diving Elbow Drop
        vz = float(getattr(who, "vz", 0.0))
        dv = str(getattr(who, "dive_variant", "") or "")
        if dv == "frog_splash":
            k = max(0.0, min(1.0, (340.0 - vz) / 420.0))
            tuck = max(0.0, 1.0 - abs(k - 0.35) * 2.2)
            body = P.pose(
                lean=0,
                legs=((8 + 62 * tuck, 18 + 92 * tuck), (8 + 62 * tuck, 18 + 92 * tuck)),
                arms=((140 - 35 * tuck, 75 - 25 * tuck, 25 + 65 * tuck),
                      (140 - 35 * tuck, 75 - 25 * tuck, 25 + 65 * tuck)),
                stance_w=5.0 + 4.0 * tuck,
                head_pitch=-26.0,
                ground=False,
            )
            j = P.tilt(body, 86.0 * min(1.0, 0.35 + k), lift=-3.5)
        elif dv == "crossbody":
            k = max(0.0, min(1.0, (265.0 - vz) / 330.0))
            body = P.pose(
                lean=0,
                twist=46.0,
                legs=((10, 22), (-10, 20)),
                arms=((145, 80, 20), (135, 80, 25)),
                stance_w=4.5,
                head_pitch=-24.0,
                ground=False,
            )
            j = P.tilt(body, 74.0 * min(1.0, 0.40 + k), lift=-3.5)
        elif dv in _DIVE_POSES:
            # WRC5.3: archetype top-rope moves, each with its own shape in the air
            j = _DIVE_POSES[dv](P, vz)
        else:
            k = max(0.0, min(1.0, (265.0 - vz) / 330.0))
            body = P.pose(
                lean=0,
                twist=-18.0,
                legs=((10, 24), (-6, 18)),
                arms=((135, 35, 110), (150, 78, 22)),
                stance_w=4.0,
                head_pitch=-28.0,
                ground=False,
            )
            j = P.tilt(body, 80.0 * min(1.0, 0.38 + k), lift=-3.5)
        return j, None
    if wst == "corner_stun":
        # slumped back against the turnbuckle, arms draped along the top ropes, knees sagging
        sway = math.sin(t * 2.2) * 0.5
        j = {n: list(v) for n, v in P.pose(lean=-16, legs=((24, 46), (18, 40)), arms=((60, 85, 25), (60, 85, 25)),
                                            stance_w=6.0, head_pitch=22.0 + 6.0 * sway, ground=True).items()}
        return j, None
    if wst == "rope_brace":
        # WRC36: he turns as he gets there and puts his back into the ropes, arms out along the top one; they
        # give, and throw him into his first stride. He leans towards the ropes, whichever way he faces yet.
        bdur = max(0.05, float(getattr(who, "rope_brace_dur", 0.22)))
        u_b = max(0.0, min(1.0, 1.0 - float(getattr(who, "rope_brace_timer", 0.0)) / bdur))
        nrm = {"left": (-1.0, 0.0), "right": (1.0, 0.0), "top": (0.0, -1.0), "bottom": (0.0, 1.0)}.get(
            str(getattr(who, "rope_contact_side", "")), None)
        out_w = to_3d_facing(math.atan2(nrm[1], nrm[0])) if nrm is not None else facing + math.pi
        rel = out_w - facing                                        # 0: facing the ropes, pi: his back to them
        ox, oy = -math.sin(rel), math.cos(rel)                      # towards the ropes, in his own frame
        sink = math.sin(math.pi * min(1.0, 0.10 + 0.90 * u_b))
        back = sink * max(0.0, min(1.0, 0.35 - oy))                 # how far his back is into them
        drive = max(0.0, min(1.0, (u_b - 0.62) / 0.38))
        drive = drive * drive * (3.0 - 2.0 * drive)
        arm = (-4.0 - 24.0 * back, 20.0 + 32.0 * back, 70.0 - 22.0 * back, 0.10 * (1.0 - back))
        j = {n: list(v) for n, v in P.pose(
            lean=3.0 + 11.0 * drive,
            legs=((20.0 + 8.0 * sink, 30.0 + 14.0 * sink), (4.0 + 6.0 * sink, 22.0 + 12.0 * sink)),
            arms=((arm[0] + 14.0 * drive,) + arm[1:], (arm[0] - 6.0 * drive,) + arm[1:]),
            stance_w=11.0, head_pitch=-4.0 + 10.0 * back, ground=True).items()}
        tilt, pz = math.radians(30.0) * sink * (1.0 - 0.8 * drive), j["pelvis"][2]
        ct, sn = math.cos(tilt), math.sin(tilt)
        for n in ("belly", "chest", "neck", "head", "shL", "shR", "elL", "elR", "haL", "haR"):
            x, y, z = j[n]
            along, h = x * ox + y * oy, z - pz
            d = along * ct + h * sn - along
            j[n] = [x + d * ox, y + d * oy, pz + h * ct - along * sn]
        for n in ("pelvis", "hipL", "hipR", "belly", "chest", "neck", "head", "shL", "shR", "elL", "elR", "haL", "haR"):
            j[n][0] += 2.5 * sink * ox
            j[n][1] += 2.5 * sink * oy
        return j, None, facing
    if wst == "dizzy":
        # Unmistakable groggy STUN state: knees buckled, shoulders slumped, woozy sway & dangling arms!
        # on the running clock: every new blow restarts state_time, and the sway jumped with it
        td = _LIVE_T + (_seed_of(who) % 97) * 0.13
        sway = math.sin(td * 4.4)
        bob = math.sin(td * 2.9)
        j = {n: list(v) for n, v in P.pose(
            lean=18.0 + 6.0 * bob,
            twist=16.0 * sway,
            legs=((20.0 + 6.0 * sway, 38.0 + 8.0 * abs(sway)), (18.0 - 6.0 * sway, 36.0 + 8.0 * abs(sway))),
            arms=((14.0 + 10.0 * sway, 22.0, 28.0), (14.0 - 10.0 * sway, 22.0, 28.0)),
            stance_w=9.5,
            head_pitch=26.0 + 10.0 * bob,
            ground=True,
        ).items()}
        return j, None
    if getattr(who, "role", "active") == "apron":
        # Tag Team apron partner: stands ready on the apron leaning in & reaching a hand out for the tag!
        reach = 0.0
        if _LIVE_SIM is not None:
            tid = getattr(who, "team_id", 0)
            mate = next((o for o in _LIVE_SIM.wrestlers if o is not who and getattr(o, "team_id", -1) == tid and getattr(o, "is_legal", False)), None)
            if mate is not None:
                d_mate = math.hypot(mate.x - who.x, mate.y - who.y)
                reach = max(0.0, min(1.0, (240.0 - d_mate) / 130.0))
        bob = math.sin(_LIVE_T * 3.6 + float(getattr(who, "team_id", 0)) * 2.1)
        if reach > 0.25:
            # Desperately reaching arm across the top rope for the hot tag!
            j = P.pose(
                lean=14.0 * reach,
                legs=((8, 12), (6, 10)),
                arms=((96.0 + 14.0 * reach, 20.0, 18.0), (54.0, 26.0, 42.0)),
                stance_w=9.5,
                head_pitch=-4.0,
                ground=True,
            )
        else:
            # Encouraging stance on the apron clapping/cheering on legal partner
            j = P.pose(
                lean=4.0,
                legs=((6, 10), (6, 10)),
                arms=((46.0 + 10.0 * bob, 26.0, 58.0), (46.0 - 10.0 * bob, 26.0, 58.0)),
                stance_w=9.0,
                head_pitch=-4.0,
                ground=True,
            )
        face_in = 0.0 if getattr(who, "team_id", 0) == 0 else math.pi
        return j, None, face_in
    if wst == "stomp":
        # the learned stomp: knee driven up high, leaning back, the boot slammed down onto the man
        from render3d import strikes as SK
        base, bf = FW._base_feet(rig)
        tgt = None
        opp = getattr(who, "target", None)
        ost = _LIVE_FW.get(id(opp)) if opp is not None else None
        if ost is not None and ost.last_world is not None:
            body = (np.asarray(ost.last_world["belly"], float) + np.asarray(ost.last_world["chest"], float)) * 0.5
            tgt = FW._rot(facing).T @ (body - np.asarray(foot, float))
            tgt[2] = max(tgt[2], 4.0)
        dur = SK.STRIKE_LIBRARY["standing_stomp"].duration_s
        j, hands, feet = SK.learned_stomp(base, bf, t / max(0.05, dur), tgt, rig_height=rig.height)
        who.live_strike_id = "standing_stomp"
        who.__dict__["live_ring_hands"] = hands
        return j, feet
    if wst in ("elbow_drop", "leg_drop", "knee_drop", "fist_drop"):
        # WRC23.4: gather, leap and landing flow into each other (each used to replace the last in one
        # frame: the body jumped up to 27 in)
        flown = _drop_phase(who, t, z)
        a = _drop_shape(P, choreo, wst, True, z)
        if flown < 1.0:
            gather = P.pose(lean=24, legs=((38, 62), (30, 56)), arms=((30, 26, 70), (30, 26, 70)), stance_w=8.0)
            j = P.lerp_pose(gather, a, flown)
        else:
            j = P.lerp_pose(a, _drop_shape(P, choreo, wst, False, 0.0), flown - 1.0)
        return {n: list(v) for n, v in j.items()}, None
    return None


def _dk(vz: float, top: float = 280.0, span: float = 360.0) -> float:
    """0 at take-off .. 1 at landing, from the dive's vertical speed."""
    return max(0.0, min(1.0, (top - vz) / span))


def _dive_big_splash(P, vz):
    k = _dk(vz)
    body = P.pose(lean=0, legs=((6, 8), (6, 8)), arms=((90, 95, 10), (90, 95, 10)), stance_w=9.0,
                  head_pitch=-20.0, ground=False)
    return P.tilt(body, 70.0 + 20.0 * k, lift=-3.5)


def _dive_headbutt(P, vz):
    k = _dk(vz)
    body = P.pose(lean=0, legs=((-10, 40), (-10, 40)), arms=((-30, 20, 10), (-30, 20, 10)), stance_w=3.0,
                  head_pitch=-40.0, ground=False)
    return P.tilt(body, 60.0 + 35.0 * k, lift=-3.5)


def _dive_shoulder(P, vz):
    k = _dk(vz)
    body = P.pose(lean=30, twist=35.0, legs=((20, 50), (-10, 30)), arms=((40, 20, 100), (70, 60, 90)), stance_w=2.0,
                  head_pitch=10.0, ground=False)
    return P.tilt(body, 55.0 + 20.0 * k, lift=-3.5)


def _dive_missile(P, vz):
    k = _dk(vz)
    body = P.pose(lean=-10, legs=((95, 10 + 60 * (1.0 - k)), (95, 10 + 60 * (1.0 - k))), arms=((40, 70, 30), (40, 70, 30)),
                  stance_w=1.0, head_pitch=20.0, ground=False)
    return P.tilt(body, -70.0, lift=-3.5)


def _dive_moonsault(P, vz):
    k = _dk(vz, 300.0, 420.0)
    body = P.pose(lean=-20, legs=((30, 70), (30, 70)), arms=((150, 40, 20), (150, 40, 20)), stance_w=3.0,
                  head_pitch=-30.0, ground=False)
    return P.tilt(body, -60.0 - 290.0 * k, lift=-3.5)   # a full back flip, landing chest first


def _dive_knee(P, vz):
    k = _dk(vz)
    body = P.pose(lean=10, legs=((80, 120), (10, 20)), arms=((100, 60, 30), (120, 50, 40)), stance_w=2.0,
                  head_pitch=10.0, ground=False)
    return P.tilt(body, 15.0 * k, lift=-3.5)


def _dive_axe(P, vz):
    k = _dk(vz)
    body = P.pose(lean=10 + 30 * k, legs=((40, 70), (30, 60)), arms=((170 - 80 * k, 15, 30), (170 - 80 * k, 15, 30)),
                  stance_w=4.0, head_pitch=0.0, ground=False)
    return P.tilt(body, 10.0 * k, lift=-3.5)


def _dive_senton(P, vz):
    k = _dk(vz)
    body = P.pose(lean=60, legs=((90, 110), (90, 110)), arms=((60, 30, 90), (60, 30, 90)), stance_w=2.0,
                  head_pitch=40.0, ground=False)
    return P.tilt(body, -20.0 - 160.0 * k, lift=-3.5)   # curls forward and lands on his back


_DIVE_POSES = {"big_splash": _dive_big_splash, "headbutt": _dive_headbutt, "shoulder": _dive_shoulder,
               "missile": _dive_missile, "moonsault": _dive_moonsault, "knee": _dive_knee, "axe": _dive_axe,
               "senton": _dive_senton}


CORNER_TIMES = {"STINGER SPLASH": (48 / 60.0, 22 / 60.0), "CORNER 10-PUNCH": (86 / 60.0, None)}


def _corner_style(move: str) -> tuple[str, str]:
    """WRC5.3: (style, variant) of a corner move: charge / stand / mount (prototype.CORNER_STYLES)."""
    try:
        import prototype as _P
        return _P.CORNER_STYLES.get(str(move), ("charge", "splash"))
    except Exception:
        return ("mount", "") if str(move) == "CORNER 10-PUNCH" else ("charge", "splash")


def _corner_moves() -> set:
    try:
        import prototype as _P
        return set(_P.CORNER_STYLES)
    except Exception:
        return {"STINGER SPLASH", "CORNER 10-PUNCH"}


def _corner_times(move: str):
    st = _corner_style(move)[0]
    return CORNER_TIMES["STINGER SPLASH"] if st == "charge" else CORNER_TIMES["CORNER 10-PUNCH"]


def _stand_corner_pose(P, variant: str, beat: float, side_r: bool):
    """A standing corner attack at beat 0..1 of one strike (WRC5.3)."""
    h = math.sin(math.pi * max(0.0, min(1.0, beat)))
    R = side_r
    def arms(strike, idle=(30, 20, 90)):
        return (strike, idle) if not R else (idle, strike)
    if variant == "shoulder":            # ram the shoulder into his gut, alternating sides
        return P.pose(lean=30 + 22 * h, twist=(24 if R else -24) * h, legs=((30, 40), (-10, 20)),
                      arms=((40, 30, 100), (40, 30, 100)), stance_w=6.0, head_pitch=20.0)
    if variant == "uppercut":            # European uppercut: forearm swung up under the chin
        return P.pose(lean=8 - 10 * h, twist=(18 if R else -18) * h, legs=((14, 22), (-6, 14)),
                      arms=arms((30 + 120 * h, 10, 110 - 60 * h)), stance_w=3.0)
    if variant == "chop":                # open-hand chop across the chest
        return P.pose(lean=6, twist=(-30 if R else 30) * (1.0 - 2.0 * h), legs=((14, 22), (-6, 14)),
                      arms=arms((80, 90 - 70 * h, 20)), stance_w=3.0)
    if variant == "stomp":               # boots to the midsection
        return P.pose(lean=-6, legs=((10, 20), (20 + 60 * h, 90 - 70 * h)) if R else ((20 + 60 * h, 90 - 70 * h), (10, 20)),
                      arms=((30, 30, 40), (30, 30, 40)), stance_w=2.0)
    # choke: a boot on his throat, holding the top rope
    return P.pose(lean=-14 - 4 * h, legs=((-4, 10), (100, 20 + 10 * h)), arms=((120, 40, 30), (120, 40, 30)), stance_w=1.0)


CORNER_HAND_IN_S = 480.0         # WRC27: fastest a hand moves in the corner (in/s)


def _paced_hands(it, hands):
    """The corner's hands trade jobs from blow to blow (one holds, one hits): they travel there at an
    arm's speed (they changed places in one frame, up to 30 in)."""
    if not hands:
        it.__dict__.pop("_corner_hands", None)
        return hands
    t0, was = it.__dict__.get("_corner_hands", (-9.0, {}))
    dt = _LIVE_T - t0
    out, now = {}, {}
    for side, h in hands.items():
        pair = isinstance(h, tuple) and len(h) == 2 and not isinstance(h[0], (int, float, np.floating))
        p = np.asarray(h[0] if pair else h, float)
        if side in was and 0.0 <= dt < 0.1:
            d = p - was[side]
            n, most = float(np.linalg.norm(d)), CORNER_HAND_IN_S * dt
            if n > most:
                p = was[side] + d / n * most
        now[side] = p
        out[side] = (p, h[1]) if pair else p
    it._corner_hands = (_LIVE_T, now)
    return out


def _paced_pose(it, P, j: dict) -> dict:
    """The same for a whole pose (a chop to the other side turned him round in one frame)."""
    t0, was = it.__dict__.get("_corner_pose", (-9.0, None))
    dt = _LIVE_T - t0
    if was is not None and 0.0 <= dt < 0.1:
        far = max(math.dist(was[h], j[h]) for h in ("haL", "haR"))
        if far > CORNER_HAND_IN_S * dt:
            j = P.lerp_pose(was, j, CORNER_HAND_IN_S * dt / far)
    it._corner_pose = (_LIVE_T, j)
    return j


def _live_corner(it):
    """Corner moves on a man slumped against the turnbuckle (his back to the corner):
      corner splash   the attacker charges the last steps and drives his chest into him, arms up on
                      the top ropes either side, then peels off as the man sags
      10 punches      the attacker climbs onto the second rope in front of him, straddling, and rains
                      ten alternating punches down on his head, then hops off"""
    from render3d import footwork as FW, poses as P
    from render3d.alive import UPPER, _pitch_about
    att, vic = it.winner, it.loser
    dur, hit_t = _corner_times(str(it.move_name))
    style, variant = _corner_style(str(it.move_name))
    tt = float(getattr(it, "timer", 0.0))
    u = max(0.0, min(1.0, tt / dur))
    vf, floor = _foot_world(vic.x, vic.y, 0.0, vic.outside_ring)
    # he faces out of the corner, toward the middle of the ring (the engine's facing is reset by the move)
    out_dir = math.atan2(-vf[1], -vf[0]) if math.hypot(vf[0], vf[1]) > 1.0 else to_3d_facing(vic.facing_angle)
    ux, uy = math.cos(out_dir), math.sin(out_dir)
    sag = min(1.0, u * 1.4)
    vj = P.pose(lean=-16 + 30 * max(0.0, u - 0.7) / 0.3, legs=((24 + 20 * sag, 46 + 30 * sag), (18 + 20 * sag, 40 + 30 * sag)),
                arms=((60, 85, 25), (60, 85, 25)), stance_w=6.0, head_pitch=22.0, ground=True)
    vrig, arig = _live_rig(vic.roster_id), _live_rig(att.roster_id)
    vhead = FW.to_world(vj, (vf[0], vf[1], floor), out_dir)["head"]
    a_face = out_dir + math.pi
    base = arig.clip_joints("stance", 0.0, True)
    if style == "stand":
        # WRC5.3: standing in front of him, five strikes (the 10-punch beats), then step back
        gap = 15.0 if variant != "choke" else 12.0
        afoot = (vf[0] + ux * gap, vf[1] + uy * gap, floor)
        n5 = 5.0 * max(0.0, min(1.0, (u - 0.15) / 0.6))
        aj = _stand_corner_pose(P, variant, n5 % 1.0 if 0.15 <= u <= 0.75 else 0.0, int(n5) % 2 == 0)
        a_over = {"joints": {k: list(v) for k, v in _paced_pose(it, P, aj).items()}, "look": (0.0, -0.1)}
    elif style == "charge" and variant != "splash":
        hit_u = hit_t / dur
        k = min(1.0, u / hit_u)
        gap = (46.0 * (1.0 - k) ** 1.5 + 9.0) if u < hit_u else 9.0 + 14.0 * max(0.0, (u - hit_u - 0.25) / 0.5)
        lift = 0.0
        if variant == "avalanche":       # a big man's full-body squash, arms spread on the ropes
            aj = P.pose(lean=12 + 14 * k, legs=((10, 20), (-4, 12)), arms=((90, 95, 10), (90, 95, 10)), stance_w=8.0)
        elif variant == "clothesline":   # running, the arm out at head height
            aj = P.pose(lean=14, twist=-20 * k, legs=((40, 50), (-20, 20)), arms=((40, 20, 60), (90, 80, 0)), stance_w=2.0)
        else:                            # knee: a running knee into the chest
            aj = P.pose(lean=-8, legs=((-10, 20), (85, 110)), arms=((60, 40, 60), (40, 40, 80)), stance_w=2.0)
            lift = 10.0 * math.sin(math.pi * k)
        afoot = (vf[0] + ux * gap, vf[1] + uy * gap, floor + lift)
        a_over = {"joints": {kk: list(v) for kk, v in aj.items()}, "look": (0.0, -0.1)}
    elif str(it.move_name) == "STINGER SPLASH" or style == "charge":
        hit_u = hit_t / dur
        if u < hit_u:
            gap = 46.0 * (1.0 - u / hit_u) ** 1.5 + 9.0
            k = u / hit_u
        else:
            gap = 9.0 + 14.0 * max(0.0, (u - hit_u - 0.25) / 0.5)
            k = 1.0
        aj = {n: list(v) for n, v in base.items()}
        _pitch_about(aj, UPPER, list(aj["pelvis"]), math.radians(28.0 * k))
        afoot = (vf[0] + ux * gap, vf[1] + uy * gap, floor)
        # hands up on the top ropes either side of him
        Rt = FW._rot(a_face).T
        fa = np.asarray(afoot, float)
        sx, sy = -uy, ux
        hands = {}
        for side, sgn in (("L", -1.0), ("R", 1.0)):
            hw = np.array((vf[0] + sx * 18.0 * sgn + ux * 2.0, vf[1] + sy * 18.0 * sgn + uy * 2.0, floor + 44.0))
            hands[side] = Rt @ (hw - fa)
        a_over = {"joints": aj, "hands": hands, "look": (0.0, -0.1)}
    else:
        # up on the second rope, straddling him, punching down at his head ten times
        up = min(1.0, u / 0.12) * (1.0 - max(0.0, (u - 0.9) / 0.1))
        afoot = (vf[0] + ux * 11.0, vf[1] + uy * 11.0, floor + 20.0 * up)
        aj = {n: list(v) for n, v in base.items()}
        _pitch_about(aj, UPPER, list(aj["pelvis"]), math.radians(18.0 * up))
        _, bf = FW._base_feet(arig)
        afeet = FW.set_width(bf, 30.0)
        n = 10.0 * max(0.0, min(1.0, (u - 0.12) / 0.76))
        ph = n % 1.0
        side = "R" if int(n) % 2 == 0 else "L"
        punch = math.sin(math.pi * ph) if 0.12 <= u <= 0.88 else 0.0
        Rt = FW._rot(a_face).T
        fa = np.asarray(afoot, float)
        tgt = Rt @ (np.asarray(vhead, float) + np.array((0.0, 0.0, 1.0)) - fa)
        head = np.asarray(aj["head"], float)
        hands = {"L": head + np.array((-3.0, 5.0, -6.0)), "R": head + np.array((3.0, 5.0, -6.0))}
        cock = np.asarray(aj["sh" + side], float) + np.array((3.0 if side == "R" else -3.0, 2.0, 6.0))
        hands[side] = cock + (tgt - cock) * punch
        # WRC6.6: one hand holds the head, the punching hand is a fist
        a_over = {"joints": aj, "hands": hands, "feet": afeet, "look": (0.0, -0.45),
                  "fist": (1.0, GRIP_CURL) if side == "L" else (GRIP_CURL, 1.0)}
    if "hands" in a_over:
        a_over["hands"] = _paced_hands(it, a_over["hands"])
    out = []
    for w, foot, fl, face, over in ((vic, (vf[0], vf[1], floor), floor, out_dir, {"joints": {n: list(v) for n, v in vj.items()}}),
                                    (att, afoot, floor, a_face, a_over)):
        sp = _live_item(w.roster_id, "corner", u, False, face, foot, fl, who=w, override=over)
        if sp is not None:
            out.append(sp)
    return out


def _live_whip(it):
    """Irish whip: the attacker holds the victim's wrist, sits his weight back and swings him round;
    the victim turns away and is sent off, already leaning into his first running stride."""
    from render3d import footwork as FW, poses as P
    from render3d.alive import UPPER, _pitch_about
    att, vic = it.winner, it.loser
    u = max(0.0, min(1.0, float(getattr(it, "timer", 0.0)) / WHIP_TIME))
    e = u * u * (3.0 - 2.0 * u)
    af, floor = _foot_world(att.x, att.y, att.z, att.outside_ring)
    vf, vfloor = _foot_world(vic.x, vic.y, vic.z, vic.outside_ring)
    # the sim moves the whipped man in 12 fps keyframe steps (3-9 in hops, some backwards): draw him
    # on a smoothed path so he swings round and away in one motion
    prev = getattr(it, "_whip_draw", None)
    if prev is not None and 0.0 <= _LIVE_T - prev[2] < 0.2:
        k = 1.0 - math.exp(-(_LIVE_T - prev[2]) / 0.06)
        vf = (prev[0] + (vf[0] - prev[0]) * k, prev[1] + (vf[1] - prev[1]) * k, vf[2])
    it._whip_draw = (vf[0], vf[1], _LIVE_T)
    dx, dy = vf[0] - af[0], vf[1] - af[1]
    away = math.atan2(dy, dx) if math.hypot(dx, dy) > 1e-3 else to_3d_facing(att.facing_angle)
    # attacker: faces the victim, turning a little with the throw, weight sitting back
    arig = _live_rig(att.roster_id)
    aj = {n: list(v) for n, v in arig.clip_joints("stance", 0.0, True).items()}
    _pitch_about(aj, UPPER, list(aj["pelvis"]), -math.radians(10.0 * e))
    a_face = away + math.radians(25.0) * e
    # victim: from facing the attacker to facing away, body pitched forward into the run
    vrig = _live_rig(vic.roster_id)
    stance = vrig.clip_joints("stance", 0.0, True)
    run = P.run(0.15 + 0.35 * u)
    vj = {n: [stance[n][i] + (run[n][i] - stance[n][i]) * e for i in range(3)] for n in stance}
    _pitch_about(vj, UPPER, list(vj["pelvis"]), math.radians(12.0 * e))
    v_face = away + math.pi * (1.0 - e)
    # the grip: the attacker's right hand on the victim's left wrist, the arm stretching as he goes
    vw = FW.to_world(vj, (vf[0], vf[1], vfloor), v_face)
    wrist = np.asarray(vw["haL"], float)
    Rt = FW._rot(a_face).T
    grip = Rt @ (wrist - np.asarray((af[0], af[1], floor), float))
    let_go = bool(getattr(it, "defender_released", False))
    if let_go:
        # WRC25.3: he is off and running on his own (drawn there): the thrower's arm follows through
        # from where it let go (drawing him here too showed two of him for a fifth of a second)
        g0, t0 = it.__dict__.setdefault("_whip_let", (it.__dict__.get("_whip_grip", grip), _LIVE_T))
        x = max(0.0, min(1.0, (_LIVE_T - t0) / WHIP_FOLLOW_S))
        grip = g0 + (np.asarray(aj["haR"], float) - g0) * (x * x * (3.0 - 2.0 * x))
    else:
        it._whip_grip = grip
    hands = {"R": grip}
    out = []
    for w, j, foot, fl, face, extra in ((att, aj, (af[0], af[1], floor), floor, a_face, {"hands": hands, "fist": _grip_fists(hands)}),
                                        (vic, vj, (vf[0], vf[1], vfloor), vfloor, v_face, {})):
        if w is vic and let_go:
            continue
        sp = _live_item(w.roster_id, "whip", u, False, face, foot, fl, who=w,
                        override=dict({"joints": j, "look": (0.0, 0.0)}, **extra))
        if sp is not None:
            out.append(sp)
    return out


def _rope_bounce(joints: dict, since: float) -> dict:
    """Smooth explosive forward launch off the ropes: blends a subtle forward acceleration lean
    into the sprint without double-bouncing backward or yanking arms behind the torso."""
    from render3d.alive import UPPER, _pitch_about
    launch_dur = 0.18
    if since < 0.0 or since >= launch_dur:
        return joints
    k = (1.0 - since / launch_dur) ** 2
    j = {n: list(v) for n, v in joints.items()}
    _pitch_about(j, UPPER, list(j["pelvis"]), math.radians(8.0) * k)
    return j


PIN_PRESS_S = 0.2


def _pressed_down(it, vic, vj: dict) -> dict:
    """WRC23.3: a man covered while sitting up is pressed flat over PIN_PRESS_S (his head snapped 26 in)."""
    from render3d import poses as P
    if "_pin_sit" not in it.__dict__:
        it._pin_sit = float(vic.__dict__.pop("_sit_k", 0.0))
    x = min(1.0, float(getattr(vic, "state_time", 0.0)) / PIN_PRESS_S)      # (the pin's timer starts late)
    k = it._pin_sit * (1.0 - x * x * (3.0 - 2.0 * x))
    j = {n: list(v) for n, v in vj.items()}
    return P.lerp_pose(j, P.getup(P.GETUP_SEATED * k), k) if k > 0.01 else j


def _live_pin(it):
    """Standard pro-wrestling lateral chest-press pin: victim lies flat supine on the mat,
    pinner kneels perpendicular (+/-90 deg) beside the ribs with chest pressed directly over top
    of the victim's sternum and near arm hooking the leg."""
    from render3d import grapple_library as GL, poses as P, footwork as FW
    att, vic = it.actor, it.victim
    vrig = _live_rig(vic.roster_id)
    arig = _live_rig(att.roster_id)
    vf, floor = _foot_world(vic.x, vic.y, 0.0, vic.outside_ring)
    vface = to_3d_facing(vic.facing_angle)

    # 1. Pose victim supine on the mat with exact mesh-floor clamping (no hover/sink)
    t_now = float(getattr(it, "timer", 0.0))
    vj = {n: list(v) for n, v in P.down_face_up(breath=t_now * 0.45).items()}
    # Determine approach side early so victim's hooked near knee visibly lifts into the pinner's leg-hook!
    side = getattr(it, "_pin_side", None)
    if side is None:
        vskin0 = vrig.skin_mats(vj, ground=False, limit=False)
        Mv0 = np.eye(4)
        Mv0[:3, :3] = FW._rot(vface)
        Mv0[:3, 3] = (vf[0], vf[1], floor)
        vh0 = np.asarray(vrig.bone_world("Hips", vskin0, Mv0), float)
        vs0 = np.asarray(vrig.bone_world("Spine2", vskin0, Mv0), float)
        sp0 = vs0[:2] - vh0[:2]
        n0 = float(math.hypot(float(sp0[0]), float(sp0[1])))
        ux0, uy0 = (float(sp0[0]) / n0, float(sp0[1]) / n0) if n0 > 1e-4 else (-math.cos(vface), -math.sin(vface))
        sx0, sy0 = -uy0, ux0
        af0, _ = _foot_world(att.x, att.y, 0.0, att.outside_ring)
        side = 1.0 if ((af0[0] - float(vs0[0])) * sx0 + (af0[1] - float(vs0[1])) * sy0) >= 0.0 else -1.0
        it._pin_side = side
    # WRC21.2: Raise victim's hooked near leg naturally into a tucked hook-the-leg pin!
    hook_leg = "R" if side > 0 else "L"
    vj["kn" + hook_leg][2] += 7.5
    vj["kn" + hook_leg][1] -= 3.0
    vj["an" + hook_leg][2] += 2.2
    vj["an" + hook_leg][1] -= 5.0
    vj["to" + hook_leg][2] += 1.6
    vj["to" + hook_leg][1] -= 5.0
    vskin = vrig.skin_mats(vj, ground=False, limit=False)
    v_min_z = GL._mesh_min_z_world(vrig, vskin, (vf[0], vf[1], floor), vface)
    vfoot = (vf[0], vf[1], floor + (floor - v_min_z))
    vw = FW.to_world(vj, vfoot, vface)
    Mv = np.eye(4)
    Mv[:3, :3] = FW._rot(vface)
    Mv[:3, 3] = vfoot
    v_hips = np.asarray(vrig.bone_world("Hips", vskin, Mv), float)
    v_sp2 = np.asarray(vrig.bone_world("Spine2", vskin, Mv), float)

    # Spine axis from victim's pelvis -> head in world XY
    sp_vec = v_sp2[:2] - v_hips[:2]
    sp_n = float(math.hypot(float(sp_vec[0]), float(sp_vec[1])))
    if sp_n > 1e-4:
        ux, uy = float(sp_vec[0]) / sp_n, float(sp_vec[1]) / sp_n
    else:
        ux, uy = -math.cos(vface), -math.sin(vface)
    sx, sy = -uy, ux  # perpendicular left side of victim spine
    px, py = side * sx, side * sy
    aface = math.atan2(-py, -px)  # facing straight ACROSS victim's chest (exact +/-90 deg!)

    # 2. WRC21.2: Pinner lateral press pose with wide active mat-bracing legs & tight chest weight
    sway = 1.5 * math.sin(t_now * 3.8)
    aj = P.pose(
        lean=84.0,
        legs=((-54.0, 34.0), (-40.0, 62.0)),
        arms=((74.0, 22.0, 54.0, 0.35), (74.0, 22.0, 54.0, 0.35)),
        stance_w=13.5,
        twist=-(6.0 + sway) if side > 0 else (6.0 + sway),
        head_pitch=-18.0,
        ground=False,
    )
    askin = arig.skin_mats(aj, ground=False, limit=False)
    # Place pinner pelvis back beside victim ribs (~15 in) so sprawled chest sits squarely over v_sp2
    chest_local_y = float(aj["chest"][1]) - float(aj["pelvis"][1])
    setback = max(13.0, chest_local_y * 0.78)
    base_xy = (float(v_sp2[0]) + px * setback, float(v_sp2[1]) + py * setback)
    a_min_z = GL._mesh_min_z_world(arig, askin, (base_xy[0], base_xy[1], floor), aface)
    az_floor = floor + (floor - a_min_z)
    Ma = np.eye(4)
    Ma[:3, :3] = FW._rot(aface)
    Ma[:3, 3] = (base_xy[0], base_xy[1], az_floor)
    a_sp2 = np.asarray(arig.bone_world("Spine2", askin, Ma), float)
    # Keep pinner's sprawled chest pressing snugly onto victim's sternum (~+4.5 in over victim Spine2 center)
    min_top_z = float(v_sp2[2]) + 4.5
    top_lift = max(0.0, min_top_z - float(a_sp2[2]))
    afoot = (base_xy[0], base_xy[1], az_floor + top_lift)

    # 3. Hand IK: right_vec == -side * u -> side>0 puts L toward head (+u) & R toward legs (-u)
    Rt_a = FW._rot(aface).T
    af_arr = np.asarray(afoot, float)
    head_hand = "L" if side > 0 else "R"
    leg_hand = "R" if side > 0 else "L"
    far_sh_tgt = np.asarray(vw["shL" if side > 0 else "shR"], float) + np.array([ux * 1.2, uy * 1.2, 1.8])
    near_kn_tgt = np.asarray(vw["kn" + hook_leg], float) + np.array([-px * 0.8, -py * 0.8, -1.0])
    hands = {
        head_hand: Rt_a @ (far_sh_tgt - af_arr),
        leg_hand: Rt_a @ (near_kn_tgt - af_arr),
    }

    out = []
    v_sp = _live_item(
        vic.roster_id, "down", 0.0, False, vface, vfoot, floor, who=vic,
        override={"joints": _pressed_down(it, vic, vj), "look": (0.0, 0.0), "ground": False},
    )
    if v_sp is not None:
        out.append(v_sp)
    a_sp = _live_item(
        att.roster_id, "cover", 0.0, False, aface, afoot, floor, who=att,
        override={"joints": {n: list(v) for n, v in aj.items()}, "hands": hands, "ground": False,
                  "fist": _grip_fists(hands, press=(head_hand,))},
    )
    if a_sp is not None:
        out.append(a_sp)
    return out


def _live_rip_pin(it):
    """The Undertaker's iconic Rest In Peace pin cover: victim flat on back with both forearms
    folded cleanly in an X across their chest; Undertaker kneeling solemnly right beside/over
    the sternum, pressing their crossed arms flat with head bowed / eyes rolled back."""
    from render3d import poses as P, footwork as FW, grapple_library as GL
    att, vic = it.actor, it.victim
    vrig = _live_rig(vic.roster_id)
    arig = _live_rig(att.roster_id)
    vf, floor = _foot_world(vic.x, vic.y, 0.0, vic.outside_ring)
    vface = to_3d_facing(vic.facing_angle)

    # 1. Victim flat supine with forearms folded cleanly in an X across sternum (RIP pose!)
    vj = P.pose(
        lean=0.0,
        legs=((4.0, 6.0), (4.0, 6.0)),
        arms=((36.0, 14.0, 118.0, 0.25), (36.0, 14.0, 118.0, 0.25)),
        stance_w=5.5,
        head_pitch=-8.0,
        ground=False,
    )
    vj = {n: list(v) for n, v in P.tilt(vj, -90.0).items()}
    # Cross wrists neatly over chest center
    ch_v = np.asarray(vj["chest"], float)
    vj["haL"] = [float(ch_v[0] + 3.2), float(ch_v[1] + 0.5), float(ch_v[2] + 3.8)]
    vj["haR"] = [float(ch_v[0] - 3.2), float(ch_v[1] - 0.5), float(ch_v[2] + 4.4)]
    vskin = vrig.skin_mats(vj, ground=False, limit=False)
    v_min_z = GL._mesh_min_z_world(vrig, vskin, (vf[0], vf[1], floor), vface)
    vfoot = (vf[0], vf[1], floor + (floor - v_min_z))
    vw = FW.to_world(vj, vfoot, vface)
    v_chest = np.asarray(vw["chest"], float)
    v_pel = np.asarray(vw["pelvis"], float)

    # Spine direction (pelvis -> chest) and perpendicular side
    sp_xy = v_chest[:2] - v_pel[:2]
    sp_n = math.hypot(float(sp_xy[0]), float(sp_xy[1]))
    if sp_n > 1e-3:
        ux, uy = float(sp_xy[0]) / sp_n, float(sp_xy[1]) / sp_n
    else:
        ux, uy = -math.cos(vface), -math.sin(vface)
    sx, sy = -uy, ux

    side = getattr(it, "_pin_side", None)
    if side is None:
        af0, _ = _foot_world(att.x, att.y, 0.0, att.outside_ring)
        dot_s = (af0[0] - float(v_chest[0])) * sx + (af0[1] - float(v_chest[1])) * sy
        side = 1.0 if dot_s >= 0.0 else -1.0
        it._pin_side = side
    px, py = side * sx, side * sy
    aface = math.atan2(-py, -px)

    # 2. Undertaker kneeling solemnly on both knees right beside victim's chest, leaning forward!
    aj = P.pose(
        lean=34.0,
        legs=((88.0, 96.0), (88.0, 96.0)),
        arms=((64.0, 18.0, 52.0, 0.3), (64.0, 18.0, 52.0, 0.3)),
        stance_w=8.5,
        head_pitch=-22.0,
        ground=True,
    )
    afoot_xy = (float(v_chest[0]) + px * 17.5, float(v_chest[1]) + py * 17.5)
    askin0 = arig.skin_mats(aj, ground=True, limit=False)
    a_min_z = GL._mesh_min_z_world(arig, askin0, (afoot_xy[0], afoot_xy[1], floor), aface)
    afoot = (afoot_xy[0], afoot_xy[1], floor + max(0.0, floor - a_min_z))

    # 3. Hand IK pressing both of victim's crossed wrists flat on their chest!
    Rt_a = FW._rot(aface).T
    af_arr = np.asarray(afoot, float)
    gdz_a = np.array([0.0, 0.0, float(getattr(arig, "last_ground_dz", 0.0))], float)
    w_haL = np.asarray(vw["haL"], float) + np.array([0.0, 0.0, 1.5])
    w_haR = np.asarray(vw["haR"], float) + np.array([0.0, 0.0, 1.5])
    hands = {
        "L": Rt_a @ (w_haL - af_arr) - gdz_a,
        "R": Rt_a @ (w_haR - af_arr) - gdz_a,
    }

    out = []
    v_sp = _live_item(
        vic.roster_id, "down", 0.0, False, vface, vfoot, floor, who=vic,
        override={"joints": vj, "look": (0.0, 0.0), "ground": False},
    )
    if v_sp is not None:
        out.append(v_sp)
    a_sp = _live_item(
        att.roster_id, "cover", 0.0, False, aface, afoot, floor, who=att,
        override={"joints": {n: list(v) for n, v in aj.items()}, "hands": hands, "ground": True, "look": (0.0, 0.35),
                  "fist": _grip_fists(hands, press=("L", "R"))},
    )
    if a_sp is not None:
        out.append(a_sp)
    return out


def _live_bridge_pin(it):
    """Bridging pin (the Perfect-plex): the victim flat on his back, the attacker bridged up beside
    him, holding the leg."""
    from render3d import choreo, poses as P, footwork as FW
    att, vic = it.actor, it.victim
    vf, floor = _foot_world(vic.x, vic.y, 0.0, vic.outside_ring)
    vface = to_3d_facing(vic.facing_angle)
    vj = P.down_face_up()
    vw = FW.to_world(vj, (vf[0], vf[1], floor), vface)
    head = np.asarray(vw["head"], float)
    # attacker: head down by the victim's head, arching his back up beside him, facing the same way
    bj = choreo.base("bridge")
    bj = P.tilt(bj, -90.0)
    ux, uy = math.cos(vface), math.sin(vface)
    sx, sy = -uy, ux
    afoot = (head[0] - ux * 26.0 + sx * 10.0, head[1] - uy * 26.0 + sy * 10.0, floor)
    out = []
    for w, j, foot, face in ((vic, vj, (vf[0], vf[1], floor), vface), (att, bj, afoot, vface + math.pi)):
        sp = _live_item(w.roster_id, "pin", 0.0, False, face, foot, floor, who=w,
                        override={"joints": {n: list(v) for n, v in j.items()}, "look": (0.0, 0.0)})
        if sp is not None:
            out.append(sp)
    return out


def _live_pullup(it):
    """Hair pull-up: the attacker bends over the downed man, takes hold and hauls him to his feet."""
    from render3d import poses as P, recovery, footwork as FW
    import prototype as _proto
    att, vic = it.actor, it.victim
    u = max(0.0, min(1.0, float(getattr(it, "timer", 0.0)) / max(0.05, _proto.PULLUP_TIME)))
    out = []
    vf, floor = _foot_world(vic.x, vic.y, 0.0, vic.outside_ring)
    vface = to_3d_facing(vic.facing_angle)
    lying = recovery.MM.lie(_LIVE_T, wear_of(vic), recovery._seed(vic), prone=bool(getattr(it, "_pull_prone", False)))
    rise = recovery.getup_pose(u, 0.5, seated_start=False)
    k0 = min(1.0, u / 0.18)                               # first the grab, then the haul
    vj = P.lerp_pose(lying, rise, k0 * k0 * (3.0 - 2.0 * k0))
    sp = _live_item(vic.roster_id, "pull", 0.0, False, vface, vf, floor, who=vic,
                    override={"joints": {n: list(v) for n, v in vj.items()}, "look": (0.0, 0.2), "ground": True})
    if sp is not None:
        out.append(sp)
    af, afloor = _foot_world(att.x, att.y, 0.0, att.outside_ring)
    aface = math.atan2(vf[1] - af[1], vf[0] - af[0]) if math.hypot(vf[0] - af[0], vf[1] - af[1]) > 1.0 else to_3d_facing(att.facing_angle)
    bend = math.sin(math.pi * min(1.0, u / 0.55)) if u < 0.55 else max(0.0, 1.0 - (u - 0.55) / 0.45) * 0.0
    low = 1.0 - u if u > 0.25 else u / 0.25                # down to him, then straightening as he comes up
    aj = P.pose(lean=10.0 + 42.0 * low, legs=((18 + 26 * low, 30 + 40 * low), (-14 - 8 * low, 22 + 30 * low)),
                arms=((52 + 30 * (1.0 - low), 8, 30 + 30 * (1.0 - low)), (52 + 30 * (1.0 - low), 8, 30 + 30 * (1.0 - low))),
                stance_w=9.0, head_pitch=-18.0 * low)
    sp = _live_item(att.roster_id, "pull", 0.0, False, aface, af, afloor, who=att,
                    override={"joints": {n: list(v) for n, v in aj.items()}, "look": (0.0, -0.3 * low), "ground": True})
    if sp is not None:
        out.append(sp)
    return out


def _live_submission(it):
    from render3d import grapple_library as GL
    att, vic = it.actor, it.victim
    name = str(getattr(it, "move_name", "")).upper()
    if "CAMEL" in name:
        sub_id = "camel_clutch"                # WRC30: "CLUTCH" used to make this a sleeper
    elif "DREAM" in name or "SLEEPER" in name or "CLUTCH" in name:
        sub_id = "sleeper_hold"
    elif "CRAB" in name or "WALLS" in name:
        sub_id = "boston_crab"
    elif "FIGURE" in name or "LEG" in name:
        sub_id = "figure_four"
    else:
        sub_id = "sharpshooter"
    vf, floor = _foot_world(vic.x, vic.y, 0.0, vic.outside_ring)
    vface = to_3d_facing(vic.facing_angle)
    near_rope = (not bool(vic.outside_ring)) and (
        abs(vf[0]) >= RS.RING_HALF - 44.0 or abs(vf[1]) >= RS.RING_HALF - 44.0
    )
    res = GL.evaluate_submission_pair(
        sub_id,
        _live_rig(att.roster_id),
        _live_rig(vic.roster_id),
        (vf[0], vf[1]),
        vface,
        floor,
        _LIVE_T,
        hold_elapsed=float(getattr(it, "timer", 0.0)),
        near_rope=near_rope,
    )
    out = []
    for w, j, foot, face, hands, feet, gnd in (
        (vic, res["vic_joints"], res["vic_foot"], res["vic_facing"], res["vic_hands"], res["vic_feet"], res["vic_ground"]),
        (att, res["atk_joints"], res["atk_foot"], res["atk_facing"], res["atk_hands"], res["atk_feet"], res["atk_ground"]),
    ):
        sp = _live_item(w.roster_id, "sub", 0.0, False, face, foot, floor, who=w,
                        override={"joints": j, "hands": hands, "feet": feet, "ground": gnd, "look": (0.0, -0.15),
                                  "fist": _grip_fists(hands)})
        if sp is not None:
            out.append(sp)
    return out


def _live_sleeper(it):
    """Million Dollar Dream (a cobra-clutch sleeper): the victim sat on the mat, slumping as he
    fades, an arm pawing at the hold; the attacker down on one knee behind him, one arm round his
    neck and the other hand clamping it in, cranking back."""
    from render3d import footwork as FW, poses as P
    from render3d.alive import UPPER, _pitch_about
    att, vic = it.actor, it.victim
    t = _LIVE_T
    vf, floor = _foot_world(vic.x, vic.y, 0.0, vic.outside_ring)
    face = to_3d_facing(vic.facing_angle)
    crank = 0.5 + 0.5 * math.sin(t * 2.2)
    fade = min(1.0, float(getattr(it, "timer", 0.0)) / 6.0)
    # victim: sitting, legs out in front, slumping forward and sideways as he fades
    vj = {n: list(v) for n, v in P.getup(P.GETUP_SEATED).items()}
    _pitch_about(vj, UPPER, list(vj["pelvis"]), math.radians(-12.0 + 18.0 * fade - 6.0 * crank))
    vj["haR"] = list(np.asarray(vj["neck"], float) + np.array((2.5, 4.0, -1.0)))    # pawing at the arm
    vj["elR"] = list(np.asarray(vj["shR"], float) + np.array((4.0, 5.0, -6.0)))
    vfoot = (vf[0], vf[1], floor)
    vw = FW.to_world(vj, vfoot, face)
    neck = np.asarray(vw["neck"], float)
    # attacker: on one knee right behind him, facing the same way, cranking back
    ux, uy = math.cos(face), math.sin(face)
    pel = np.asarray(vw["pelvis"], float)
    afoot = (pel[0] - ux * 14.0, pel[1] - uy * 14.0, floor)
    aj = {n: list(v) for n, v in P.pose(lean=14 - 8 * crank, legs=((84, 92), (6, 100)),
                                         arms=((60, 40, 30), (60, 40, 30)), stance_w=6.0, ground=True).items()}
    Rt = FW._rot(face).T
    fa = np.asarray(afoot, float)
    throat = neck + np.array((ux, uy, 0.0)) * 3.0 + np.array((0.0, 0.0, -0.5))
    hands = {"R": Rt @ (throat - fa) + np.array((-2.0, 0.0, 0.0)),                      # arm round the neck
             "L": Rt @ (neck + np.array((0.0, 0.0, 3.0)) - fa) + np.array((1.5, -2.0, 0.0))}  # clamping it in
    out = []
    for w, joints, foot, extra in ((vic, vj, vfoot, {}), (att, aj, afoot, {"hands": hands})):
        sp = _live_item(w.roster_id, "sub", 0.0, False, face, foot, floor, who=w,
                        override=dict({"joints": joints, "look": (0.0, -0.1)}, **extra))
        if sp is not None:
            out.append(sp)
    return out


def _live_sharpshooter(it):
    """Sharpshooter: the victim face down, legs crossed and bent up over his own back; the attacker
    stands over him facing his feet, his legs locked round the victim's, sitting back and pulling.
    A struggle sways the hold."""
    from render3d import footwork as FW, poses as P
    from render3d.alive import UPPER, _pitch_about
    att, vic = it.actor, it.victim
    t = _LIVE_T
    vf, floor = _foot_world(vic.x, vic.y, 0.0, vic.outside_ring)
    head_dir = to_3d_facing(vic.facing_angle)                  # the victim's head points this way
    pull = 0.5 + 0.5 * math.sin(t * 2.6)                         # leaning back harder, then easing
    # victim: face down, knees bent up so the shins reach up over his back
    vj = P.pose(lean=0, legs=((-18, 118 + 10 * pull), (-14, 124 + 10 * pull)), arms=((150, 40, 30), (150, 40, 30)),
                stance_w=1.0, head_pitch=-30.0, ground=False)
    vj = {n: list(v) for n, v in P.tilt(vj, 90.0).items()}
    vj["anL"][0], vj["anR"][0] = 1.5, -1.5                       # ankles crossed
    vfoot = (vf[0], vf[1], floor)
    vw = FW.to_world(vj, vfoot, head_dir)
    # attacker: stands over the victim's thighs facing his feet, sitting back toward the victim's head
    feet_dir = head_dir + math.pi
    hip_w = np.asarray(vw["pelvis"], float)
    ux, uy = math.cos(feet_dir), math.sin(feet_dir)
    afoot = (hip_w[0] + ux * 6.0, hip_w[1] + uy * 6.0, floor)
    rig = _live_rig(att.roster_id)
    aj = {n: list(v) for n, v in rig.clip_joints("stance", 0.0, True).items()}
    _pitch_about(aj, UPPER, list(aj["pelvis"]), -math.radians(22.0 + 10.0 * pull))
    for n in ("pelvis", "belly", "hipL", "hipR") + UPPER:
        aj[n][2] -= 6.0 + 3.0 * pull                              # knees bent: sitting into it
        aj[n][1] -= 3.0
    ankles = (np.asarray(vw["anL"], float) + np.asarray(vw["anR"], float)) * 0.5
    Rt = FW._rot(feet_dir).T
    fa = np.asarray(afoot, float)
    hands = {"L": Rt @ (ankles + np.array((0.0, 0.0, 1.0)) - fa) + np.array((-2.5, 0.0, 0.0)),
             "R": Rt @ (ankles + np.array((0.0, 0.0, 1.0)) - fa) + np.array((2.5, 0.0, 0.0))}
    _, bf = FW._base_feet(rig)
    afeet = FW.set_width(bf, 18.0)                               # straddling the victim's legs
    out = []
    for w, joints, foot, facing, extra in ((vic, vj, vfoot, head_dir, {}),
                                           (att, aj, afoot, feet_dir, {"hands": hands, "feet": afeet})):
        sp = _live_item(w.roster_id, "sub", 0.0, False, facing, foot, floor, who=w,
                        override=dict({"joints": joints, "look": (0.0, -0.2)}, **extra))
        if sp is not None:
            out.append(sp)
    return out


LOCKUP_GAP_IN = 25.0          # pelvis to pelvis in the collar-and-elbow tie


def _live_lockup(it, parts):
    """Collar-and-elbow tie-up built from BOTH live bodies with real surface-socket IK & elbow poles."""
    from render3d import grapple_library as GL
    w1, w2 = parts
    t = _LIVE_T
    f1, floor1 = _foot_world(w1.x, w1.y, w1.z, w1.outside_ring)
    f2, floor2 = _foot_world(w2.x, w2.y, w2.z, w2.outside_ring)
    mx, my = (f1[0] + f2[0]) * 0.5, (f1[1] + f2[1]) * 0.5
    dx, dy = f2[0] - f1[0], f2[1] - f1[1]
    ang = math.atan2(dy, dx) if math.hypot(dx, dy) > 1e-3 else to_3d_facing(w1.facing_angle)
    seed = (_vis_seed(it) % 97) * 0.13
    ang += math.radians(7.0) * math.sin(2.0 * math.pi * 0.17 * t + seed)
    push = 0.6 * math.sin(2.0 * math.pi * 0.5 * t + seed) + 0.4 * math.sin(2.0 * math.pi * 0.9 * t + 1.3)
    mash = getattr(it, "proto_mash", None)
    if mash is not None and getattr(it, "phase", "") == "tie":
        # the struggle shows who is winning the mash: he drives forward and leans in, the other is
        # bent back and gives ground, with a quick jostle on top
        lead = float(mash) if w1 is getattr(it, "p1", w1) else -float(mash)
        prev_l, prev_t = getattr(it, "_lock_lead", (lead, t))
        lead = prev_l + (lead - prev_l) * min(1.0, max(0.0, t - prev_t) / 0.09)
        it._lock_lead = (lead, t)
        push = 1.7 * lead + 0.30 * math.sin(2.0 * math.pi * 3.1 * t + seed) + 0.25 * push
    # WRC32: the shove builds: when the struggle began, both men snapped 7 in to the leader's lean
    prev_p, prev_pt = getattr(it, "_lock_push", (push, t))
    push = prev_p + (push - prev_p) * min(1.0, max(0.0, t - prev_pt) / 0.07)
    it._lock_push = (push, t)
    hold = getattr(it, "proto_hold", None)
    if hold is not None and getattr(it, "phase", "") == "tie" and hold.get("holder") in (w1, w2):
        # chain wrestling (C5): the hold's own two-man pose. The victim stays where the pair stands;
        # he faces the way he faced in the tie-up (toward the holder), the holder takes his place
        holder, victim = hold["holder"], hold["victim"]
        v_foot = f1 if victim is w1 else f2
        h_foot = f2 if victim is w1 else f1
        v_face = math.atan2(h_foot[1] - v_foot[1], h_foot[0] - v_foot[0])
        if hold.get("_face") is None or hold.get("_face_name") != hold["name"]:
            hold["_face"], hold["_face_name"] = v_face, hold["name"]      # fixed per hold: no spinning
            hold["_anchor"] = (mx, my)
        res_h = GL.evaluate_hold_pair(hold["name"], _live_rig(holder.roster_id), _live_rig(victim.roster_id),
                                      hold["_anchor"], hold["_face"], floor1, t, ctrl=float(hold.get("ctrl", 0.0)))
        res = {"p1": res_h["holder"] if holder is w1 else res_h["victim"],
               "p2": res_h["victim"] if holder is w1 else res_h["holder"]}
    else:
        res = GL.evaluate_lockup_pair(_live_rig(w1.roster_id), _live_rig(w2.roster_id),
                                      (mx, my), ang, floor1, t, push=push)
    out = []
    # each hold is its own mode, so going from the tie-up into one is blended like any change
    tie_mode = "tie" if hold is None or getattr(it, "phase", "") != "tie" else "tie:" + str(hold.get("name", ""))
    lp = getattr(it, "_lockup_pose", None)
    if lp is None:
        lp = it._lockup_pose = {}
    for w, key, fl in ((w1, "p1", floor1), (w2, "p2", floor2)):
        d = res[key]
        lp[id(w)] = (tuple(float(v) for v in d["foot"]), float(d["facing"]))
        sp = _live_item(w.roster_id, "tie", 0.0, True, d["facing"], d["foot"], fl, who=w,
                        override={"joints": d["joints"], "feet": d["feet"], "hands": d["hands"], "mode": tie_mode,
                                  "ground": True, "look": d["look"], "fist": _grip_fists(d["hands"])})
        if sp is not None:
            out.append(sp)
    return out


def _drawn_spots(men) -> dict:
    """WRC32: where each man was last drawn, for a move that starts without a lock-up (a set-up blow on
    a dazed man): he eases from there into the move's spot, as he does out of a tie-up."""
    out = {}
    for w in men:
        st = _LIVE_FW.get(id(w))
        if st is not None and 0.0 <= _LIVE_T - st.t <= STALE_GAP:
            out[id(w)] = (tuple(float(v) for v in st.last_foot), float(st.facing))
    return out


def rig_pair_sprites(it, cam: Camera):
    """Both bodies of a paired interaction drawn from the rendered sets, or None."""
    parts = it.participants()
    if not parts or not all(has_rig(p) for p in parts):
        return None
    out = []
    if (it.kind == "grapple" and it.phase == "throw" and str(it.move_name) in _corner_moves()
            and it.winner is not None and it.loser is not None
            and all(str(getattr(q, "roster_id", "")) in LIVE_LEGENDS for q in (it.winner, it.loser))):
        return _live_corner(it)
    if (it.kind == "grapple" and it.phase == "throw" and str(it.move_name) == "IRISH WHIP"
            and it.winner is not None and it.loser is not None
            and all(str(getattr(q, "roster_id", "")) in LIVE_LEGENDS for q in (it.winner, it.loser))):
        return _live_whip(it)
    if it.kind == "grapple" and it.phase == "throw" and it.winner is not None and it.loser is not None:
        from render3d import choreo, grapple_library as GL
        from render3d.renderer import Look
        import re
        slug = "mv-" + re.sub(r"[^a-z0-9]+", "-", str(it.move_name).lower()).strip("-")
        keys = choreo.keys_for(it.move_name)
        rs = _clip_names(it.winner.roster_id)
        live_ok = it.winner.roster_id in LIVE_LEGENDS and it.loser.roster_id in LIVE_LEGENDS
        gid_direct = GL.match_grapple_id(str(it.move_name)) if live_ok else None
        if (gid_direct is not None) or (keys and rs is not None and (f"{slug}-atk" in rs or live_ok)):
            prog = max(0.0, move_progress(it))
            live_pair = live_ok
            last_p = _MOVE_P.get(id(it), 0.0)
            _MOVE_P[id(it)] = prog
            if last_p < 1.0 <= prog:
                camera_kick(_move_kick(str(it.move_name)))
            if live_pair:
                gid = gid_direct
                if gid is not None:
                    gdef = GL.get_grapple(gid)
                    floor_a = 0.0 if it.winner.outside_ring else RS.MAT_H
                    floor_v = 0.0 if it.loser.outside_ring else RS.MAT_H
                    res = GL.evaluate_grapple_pair(
                        gdef, min(prog, gdef.end_p),
                        _live_rig(it.winner.roster_id), _live_rig(it.loser.roster_id),
                        _throw_origin_xf(it), floor_a, t_clock=_LIVE_T,
                        grip_state=it.__dict__.setdefault("_grip_state", {}),     # WRC6.6: hands keep their hold
                    )
                    # All 36-Legend bespoke finisher mid-sequence beat feedback
                    if gid == "atomic_leg_drop" and last_p < 0.18 <= prog:
                        camera_kick(1.35)
                        try:
                            from render3d import impact_vfx as _VFX
                            vf_b = res["vic_foot"]
                            _VFX.global_vfx().spawn_strike_impact((vf_b[0], vf_b[1], floor_v + 56.0), heavy=True)
                        except Exception:
                            pass
                    elif gid in ("macho_elbow_drop", "vader_bomb") and last_p < 0.30 <= prog:
                        camera_kick(1.25)
                        try:
                            from render3d import impact_vfx as _VFX
                            vf_b = res["vic_foot"]
                            _VFX.global_vfx().spawn_slam_dust((vf_b[0], vf_b[1], floor_v), heavy=False)
                        except Exception:
                            pass
                    elif gid in ("avalanche_splash", "demolition_decapitation") and last_p < 0.46 <= prog:
                        camera_kick(1.85)
                        try:
                            from render3d import impact_vfx as _VFX
                            vf_b = res["vic_foot"]
                            _VFX.global_vfx().spawn_slam_dust((vf_b[0], vf_b[1], floor_v), heavy=True)
                        except Exception:
                            pass
                    elif gid == "earthquake_splash" and (
                        last_p < 0.32 <= prog or last_p < 0.44 <= prog or last_p < 0.56 <= prog
                    ):
                        camera_kick(0.95)
                    elif gid == "shock_stick_slam" and last_p < 0.66 <= prog:
                        camera_kick(1.05)
                        try:
                            from render3d import impact_vfx as _VFX
                            vf_b = res["vic_foot"]
                            _VFX.global_vfx().spawn_strike_impact((vf_b[0], vf_b[1], floor_v + 62.0), heavy=True)
                        except Exception:
                            pass
                    elif gid == "gorilla_press" and last_p < 0.62 <= prog:
                        camera_kick(2.15)
                        try:
                            from render3d import impact_vfx as _VFX
                            vf_b = res["vic_foot"]
                            _VFX.global_vfx().spawn_slam_dust((vf_b[0], vf_b[1], floor_v), heavy=True)
                        except Exception:
                            pass
                    elif gid == "sweet_chin_music" and (last_p < 0.20 <= prog or last_p < 0.54 <= prog):
                        camera_kick(0.55)
                    if last_p < 1.0 <= prog:
                        if gdef.tier == "finisher":
                            camera_kick(max(2.55, float(gdef.camera_shake_in)))
                        try:
                            from render3d import impact_vfx as _VFX
                            vf = res["vic_foot"]
                            if gid in STANDING_MOVES:
                                pass                    # both men stay on their feet: no mat to raise dust from
                            elif gid in ("sweet_chin_music", "doomsday_device", "the_write_off", "three_point_stance"):
                                _VFX.global_vfx().spawn_strike_impact((vf[0], vf[1], floor_v + 58.0), heavy=True)
                            else:
                                _VFX.global_vfx().spawn_slam_dust((vf[0], vf[1], floor_v), heavy=gdef.heavy)
                        except Exception:
                            pass
                    elif gid in ("sweet_chin_music", "doomsday_device", "the_write_off", "three_point_stance") and last_p < 1.24 <= prog:
                        try:
                            from render3d import impact_vfx as _VFX
                            vf_b = res["vic_foot"]
                            _VFX.global_vfx().spawn_slam_dust((vf_b[0], vf_b[1], floor_v), heavy=True)
                        except Exception:
                            pass
                    u = min(1.0, prog / max(1e-4, gdef.end_p))
                    lp_map = getattr(it, "_lockup_pose", None)
                    if lp_map is None:
                        lp_map = it._lockup_pose = _drawn_spots((it.winner, it.loser))
                    entry_w = max(0.0, min(1.0, prog / 0.16)) if lp_map else 1.0
                    entry_k = entry_w * entry_w * (3.0 - 2.0 * entry_w)
                    for w, role, j, ft, face, h_ik, f_ik, gnd, fl in (
                        (it.winner, "atk", res["atk_joints"], res["atk_foot"], res["atk_facing"],
                         res["atk_hands"], res["atk_feet"], res["atk_ground"], floor_a),
                        (it.loser, "vic", res["vic_joints"], res["vic_foot"], res["vic_facing"],
                         res["vic_hands"], res["vic_feet"], res["vic_ground"], floor_v),
                    ):
                        if entry_k < 1.0 and lp_map and id(w) in lp_map:
                            ft0, fa0 = lp_map[id(w)]
                            ft = (
                                ft0[0] + (ft[0] - ft0[0]) * entry_k,
                                ft0[1] + (ft[1] - ft0[1]) * entry_k,
                                ft0[2] + (ft[2] - ft0[2]) * entry_k,
                            )
                            df = (face - fa0 + math.pi) % (2.0 * math.pi) - math.pi
                            face = fa0 + df * entry_k
                        sp = _live_item(w.roster_id, f"{slug}-{role}", u, False, face, ft, fl, who=w,
                                        override={"joints": j, "hands": h_ik, "feet": f_ik, "ground": gnd,
                                                  "fist": _grip_fists(h_ik, res.get("grip_w", 1.0))})
                        if sp is not None:
                            out.append(sp)
                    return out
            end = keys[-1].p
            a, v = choreo.actors(it.move_name, min(prog, end), _throw_origin_xf(it), _xf(it.loser), Look(), Look())
            u = min(1.0, prog / end)
            for w, act, role in ((it.winner, a, "atk"), (it.loser, v, "vic")):
                floor = 0.0 if w.outside_ring else RS.MAT_H
                if live_pair:
                    sp = _live_item(w.roster_id, f"{slug}-{role}", u, False, act.facing,
                                    (act.x, act.y, floor + act.z), floor, who=w,
                                    # WRC6.6: the thrower holds on until the impact, then lets go
                                    override={"joints": act.joints,
                                              "fist": (GRIP_CURL, GRIP_CURL) if role == "atk" and prog < 0.95 else (0.0, 0.0)})
                    if sp is not None:
                        out.append(sp)
                    continue
                sp = _rig_sprite(w.roster_id, f"{slug}-{role}", u, False, act.facing,
                                 (act.x, act.y, floor + act.z), floor, cam, who=w)
                if sp is not None:
                    out.append(sp)
            return out
    if (it.kind == "grapple" and it.phase in ("approach", "mash", "tie", "choose") and len(parts) == 2
            and all(str(getattr(q, "roster_id", "")) in LIVE_LEGENDS for q in parts)):
        return _live_lockup(it, parts)
    if (it.kind == "pullup" and getattr(it, "actor", None) is not None and getattr(it, "victim", None) is not None
            and all(str(getattr(q, "roster_id", "")) in LIVE_LEGENDS for q in (it.actor, it.victim))):
        return _live_pullup(it)
    if (it.kind == "submission" and getattr(it, "actor", None) is not None and getattr(it, "victim", None) is not None
            and all(str(getattr(q, "roster_id", "")) in LIVE_LEGENDS for q in (it.actor, it.victim))):
        return _live_submission(it)
    if (it.kind == "pin" and getattr(it, "actor", None) is not None and getattr(it, "victim", None) is not None
            and all(str(getattr(q, "roster_id", "")) in LIVE_LEGENDS for q in (it.actor, it.victim))):
        if getattr(it.actor, "proto_rip_pin", False):
            return _live_rip_pin(it)
        if getattr(it.actor, "proto_bridge_pin", False):
            return _live_bridge_pin(it)
        return _live_pin(it)
    for w in parts:
        if it.kind == "pin":
            clip = "cover" if w is getattr(it, "actor", None) else "down"
        elif it.kind == "grapple" and it.phase in ("approach", "mash", "tie", "choose"):
            clip = "tie"
        elif w is getattr(it, "loser", None) or w is getattr(it, "victim", None):
            clip = "hit" if not str(w.state).startswith("down") else "down"
        else:
            clip = "stance"
        foot, floor = _foot_world(w.x, w.y, w.z, w.outside_ring)
        sp = _rig_sprite(w.roster_id, clip, (float(getattr(it, "timer", 0.0)) * 0.8) % 1.0, clip in ("tie", "stance"),
                         to_3d_facing(w.facing_angle), foot, floor, cam, who=w)
        if sp is not None:
            out.append(sp)
    return out
