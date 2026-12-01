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

from render3d import poses
from render3d import ring_spec as RS
from render3d.renderer import SKIN_TONES, Actor, Camera, Look
from sim_style import PX_PER_IN, to_3d_facing, to_inches, wear_of

REF_LOOK = Look(build="referee", skin=SKIN_TONES[2], shirt=(0.95, 0.95, 0.95), trunks=(0.06, 0.06, 0.07),
                boots=(0.04, 0.04, 0.04), sole=(0.04, 0.04, 0.04), hair=(0.05, 0.04, 0.03))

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
        return poses.pose(lean=-4, legs=((4, 8), (-4, 6)), arms=((165, 30, 20), (160, 34, 24)), stance_w=7, head_pitch=-14)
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
            moving = poses.lerp_pose(poses.stalk(ph, clock, seed, guard=guard), poses.hurt_walk(ph, k, clock), k / 0.35)
        else:
            moving = poses.hurt_walk(ph, k, clock)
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


def move_progress(it) -> float:
    """0 at the throw's start, 1 at its primary impact."""
    from grapple_moves_v2 import PAIRED_MOVE_SPECS
    from moves import MOVE_DEFS
    spec = PAIRED_MOVE_SPECS.get(it.move_name)
    if spec is not None and spec.primary_impact_tick:
        impact = spec.primary_impact_tick / 60.0
    else:
        md = MOVE_DEFS.get(it.move_name, {})
        impact = float(md.get("impact_t", 0.5)) * float(md.get("dur", 1.0))
    return it.timer / max(0.05, impact)


def _xf(w):
    x, y, z = to_inches(w.x, w.y, w.z)
    if w.outside_ring:
        z -= RS.MAT_H
    return x, y, z, to_3d_facing(w.facing_angle)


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
        from render3d import choreo
        if choreo.keys_for(it.move_name) and not getattr(it, "defender_released", False):
            pair = choreo.actors(it.move_name, prog, _xf(atk), _xf(vic), look_for(atk), look_for(vic),
                                 sweat=(min(0.85, 0.12 + atk.damage / 120.0), min(0.85, 0.12 + vic.damage / 120.0)),
                                 live_atk=poses.hurt_stance(wear_of(atk), t, _seed_of(atk)),
                                 live_vic=poses.sell_down(t, wear_of(vic), _seed_of(vic)), t=t)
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
    return out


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
        n = int(getattr(act, "pin_count", 0))
        slaps = (PIN_COUNT_1_TIME, PIN_COUNT_2_TIME, PIN_COUNT_3_TIME)
        last = max([s for s in slaps if act.timer >= s], default=None)
        if last is None:
            nxt = slaps[0]
            return poses.ref_count(max(0.0, 0.55 - (nxt - act.timer)), slapping=True)
        return poses.ref_count(act.timer - last)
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


def feed_ropes(ropes, sim) -> None:
    """Bodies bracing on / running into the ropes push the 3D strands."""
    for w in sim.wrestlers:
        if w.role != "active" or w.outside_ring or w.ring_zone != "ring":
            continue
        x, y, _ = to_inches(w.x, w.y)
        _side, _along, dist = ropes.side_of(x, y)
        if w.state == "rope_brace":
            ropes.press(x, y, depth=12.0, z=34.0)
        elif w.state in ("rope_run", "fall", "hit", "corner_stun", "bumped", "rope_rebound") and dist < 16.0:
            ropes.press(x, y, depth=16.0 - dist, z=30.0)
        elif w.state in ("idle", "walk", "grapple") and dist < 7.0:
            ropes.press(x, y, depth=(7.0 - dist) * 0.6, z=36.0)       # leaning on / backed into the ropes


def project(cam: Camera, size, x: float, y: float, z: float):
    """3D point (inches) -> overlay pixel (top-left origin)."""
    import numpy as np
    from render3d.renderer import camera_matrices
    vp, _ = camera_matrices(cam, size[0] / size[1])
    c = vp @ np.array((x, y, z, 1.0))
    return (c[0] / c[3] * 0.5 + 0.5) * size[0], (1.0 - (c[1] / c[3] * 0.5 + 0.5)) * size[1]


def _big_number(surface, text: str, center, height_frac: float, col, alpha: int = 255) -> None:
    import pygame
    h = surface.get_height()
    big = pygame.font.Font(None, int(h * height_frac))
    big.set_bold(True)
    img = big.render(text, True, col)
    sh = big.render(text, True, (20, 16, 10))
    layer = pygame.Surface((img.get_width() + 12, img.get_height() + 12), pygame.SRCALPHA)
    for dx, dy in ((7, 7), (3, 8), (8, 3)):
        layer.blit(sh, (dx, dy))
    layer.blit(img, (4, 4))
    if alpha < 255:
        layer.set_alpha(alpha)
    surface.blit(layer, layer.get_rect(center=(int(center[0]), int(center[1]))))


# Name tags: who's who at the bell, and for anyone who just entered (tag-ins, Rumble entrants).
NAME_TAG_SECONDS = 5.0
_ENTERED: dict = {}


def draw_name_tags(surface, sim, cam: Camera) -> bool:
    import pygame
    t = float(getattr(sim, "match_elapsed", 0.0))
    if t < 0.05:
        _ENTERED.clear()
    w, h = surface.get_size()
    drew = False
    font = pygame.font.Font(None, max(18, int(h * 0.034)))
    font.set_bold(True)
    for wr in sim.wrestlers:
        if wr.role != "active":
            continue
        key = id(wr)
        if key not in _ENTERED:
            _ENTERED[key] = 0.0 if t < NAME_TAG_SECONDS else t      # on at the bell = from the bell
        age = t - _ENTERED[key]
        if age > NAME_TAG_SECONDS:
            continue
        alpha = int(255 * min(1.0, (NAME_TAG_SECONDS - age) / 0.8))
        x, y, z = to_inches(wr.x, wr.y, wr.z)
        if wr.outside_ring:
            z -= RS.MAT_H
        px, py = project(cam, (w, h), x, y, RS.MAT_H + z + 80.0)
        name = str(getattr(wr, "name", "")).upper()
        col = getattr(wr, "color", (230, 200, 60))
        img = font.render(name, True, (255, 255, 255))
        pad_x, pad_y = 10, 4
        box = pygame.Surface((img.get_width() + pad_x * 2, img.get_height() + pad_y * 2 + 3), pygame.SRCALPHA)
        box.fill((10, 12, 20, 200))
        pygame.draw.rect(box, (*col[:3], 255), (0, box.get_height() - 3, box.get_width(), 3))
        box.blit(img, (pad_x, pad_y))
        box.set_alpha(alpha)
        surface.blit(box, (int(px - box.get_width() / 2), int(py - box.get_height())))
        drew = True
    return drew


def draw_count_overlay(surface, sim, cam: Camera | None = None) -> bool:
    """Broadcast count numbers on a transparent pygame surface: pin counts pop over the referee
    as his hand comes down, ring-out counts sit at the top. True when something was drawn."""
    import pygame
    from combat_rules import PIN_COUNT_1_TIME, PIN_COUNT_2_TIME, PIN_COUNT_3_TIME
    m = sim.match
    w, h = surface.get_size()
    drew = draw_name_tags(surface, sim, cam) if cam is not None else False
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
                pos = project(cam, (w, h), rx, ry, RS.MAT_H + 88.0)
            else:
                pos = (w * 0.5, h * 0.22)
            _big_number(surface, str(n), pos, 0.13, (255, 226, 92), alpha)
            drew = True
    n = int(getattr(m, "ringout_count", 0))
    if n > 0 and not m.is_victory:
        limit = int(getattr(m, "ringout_limit", 10))
        col = (255, 214, 64) if n < limit - 3 else (255, 96, 64)
        cx, cy = int(w * 0.5), int(h * 0.16)
        _big_number(surface, str(n), (cx, cy), 0.16, col)
        small = pygame.font.Font(None, int(h * 0.045))
        small.set_bold(True)
        lab = small.render("RING-OUT", True, (240, 240, 244))
        surface.blit(lab, lab.get_rect(center=(cx, cy + int(h * 0.085))))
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


def scene_props(sim) -> tuple[bool, list]:
    """(cage, props) for the renderer: the steel cage in cage matches, the ladder and belt in
    ladder matches. Positions come straight from the sim's props."""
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


def scene(sim, cam: Camera):
    """(3D actors, sprites) for the current presentation mode."""
    global _LIVE_T, _LIVE_SIM
    _LIVE_T = sim.clock.tick / 60.0
    _LIVE_SIM = sim
    if PRESENTATION == "sprites" and getattr(sim, "ref_anims", None) is not None:
        spr = sprites_for(sim, cam)
        if LIVE_LEGENDS and LIVE_REF_3D:
            ra = ref_actor(sim)                     # live wrestlers: the referee in 3D as well
            return ([ra] if ra is not None else []), spr
        return [], spr
    return actors_for(sim), []


# ---------------------------------------------------------------------------------------------
# Pre-rendered 3D character sprites (tools/blender3d/render_sprites_rig.py). Legends with a
# rendered set use it for every state, including paired moves; everyone else keeps classic art.
# ---------------------------------------------------------------------------------------------
RIG_SPRITE_DIRS = {"hogan": "build/sprites/hogan_rig", "warrior": "build/sprites/warrior_rig"}
RIG_CLIP_FILTER: set | None = None     # load only these clips (the prototype sets its basics set)
CLIP_FALLBACK = {"kick": "big_boot", "body_hit": "hit", "fall": "down"}
FALL_TIME = 0.42                       # knocked off the feet -> flat on the back (seconds)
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
_LIVE_RIGS: dict = {}


def take_live() -> list:
    """Live characters gathered while building this frame's sprites (pass to renderer.render(live=))."""
    out = list(_LIVE_ITEMS)
    _LIVE_ITEMS.clear()
    return out


# ---- Phase 7: impacts ------------------------------------------------------------------------------
CAMERA_KICK = {"slam": 2.6, "suplex": 3.0, "knockdown": 1.4}   # inches of camera jolt
MOVE_KICK = ((("PILEDRIVER", "POWERBOMB", "GERMAN"), 3.6), (("SUPLEX", "DDT"), 3.0),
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
    tx, ty, tz = cam.target
    return dataclasses.replace(cam, target=(tx + 0.25 * k, ty, tz - k))


def _mat_bounce(j: dict, since: float) -> dict:
    """A body landing flat bounces once off the mat: hips and limbs pop up and settle."""
    u = since / 0.32
    if u >= 1.0 or u < 0.0:
        return j
    b = math.sin(math.pi * min(1.0, u / 0.55)) * (1.0 - u) if u < 0.55 else 0.0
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
    rig = _LIVE_RIGS.get(legend)
    if rig is None:
        from render3d.live_rig import LiveRig
        rig = _LIVE_RIGS[legend] = LiveRig(legend)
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
    """0..1: how much a walking wrestler keeps his hands up (the opponent is close)."""
    if _LIVE_SIM is None:
        return 0.0
    near = min((math.hypot(o.x - w.x, o.y - w.y) / PX_PER_IN for o in _LIVE_SIM.wrestlers if o is not w),
               default=999.0)
    return max(0.0, min(1.0, (220.0 - near) / 80.0))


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
            who.live_kick_variant = "roundhouse" if d["sk_round"] else "front"
    d["sk_last"] = stt
    dt = max(0.0, min(0.1, t - d.get("sk_t", t)))
    d["sk_t"] = t
    if clip in ("punch", "kick"):
        hit = bool(getattr(who, "attack_has_hit", False) or getattr(who, "attack_hit_ids", None))
        if hit and not d["sk_contact"]:
            d["sk_contact"] = True
            d["sk_stop"] = t + HIT_STOP
    if t < d["sk_stop"]:
        d["sk_hold"] += dt
    te = max(0.0, stt - d["sk_hold"])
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
        n = float(np.linalg.norm(dvec))
        return pw + (dvec / n * by if n > 1e-6 else 0.0)
    if clip == "punch" and getattr(who, "attack_momentum", False):
        u = te / 0.42
        mode, j, feet = FW.locomotion(rig, st, facing, 1.0 / 60.0, rig.cycle_in("walk"),
                                      run_cycle_in=rig.cycle_in("run") if rig.clips.get("run") else 0.0)
        who.live_punch_style = "clothesline"
        return j, SK.clothesline_hands(j, u), feet
    if clip == "kick" and getattr(who, "attack_momentum", False):
        who.live_kick_variant = "dropkick"
        return SK.dropkick(te / 0.6), None, None
    if clip == "punch":
        step = 0 if getattr(who, "attack_momentum", False) else int(getattr(who, "combo_step", 0))
        if d.get("sk_style_for") != d["sk_t0"]:
            d["sk_style_for"] = d["sk_t0"]
            d["sk_style"] = _punch_style(who, opp, step, d)
        style = d["sk_style"]
        who.live_punch_style = style
        u = te / SK.PUNCH_DUR[max(0, min(2, step))]
        whiff = 1.0 if (u > 0.45 and not d["sk_contact"]) else 0.0
        tgt = None
        if ow is not None:
            if opp is not None and str(opp.state) == "block":
                tgt = fig(toward_me(np.asarray(ow["head"], float) + (0, 0, -1.0), 6.0))   # into the forearms
            elif style == "body":
                tgt = fig(toward_me(np.asarray(ow["belly"], float) + (0, 0, 2.0), 4.0))
            elif style == "uppercut":
                tgt = fig(toward_me(np.asarray(ow["head"], float) + (0, 0, -4.0), 2.0))
            else:
                tgt = fig(toward_me(np.asarray(ow["head"], float) + (0, 0, -2.5), 3.0))
        if d["sk_contact"] and not d.get("sk_block_done") and opp is not None and str(opp.state) == "block":
            d["sk_block_done"] = True
            ost = _LIVE_FW.get(id(opp))
            if ost is not None:
                ost.block_jolt_t = t                       # the blow drives the guard back
                ost.__dict__["sk_stop_ext"] = t + HIT_STOP
        d["last_punch_t"] = t
        base = rig.clip_joints("stance", (t * 0.6) % 1.0, True)
        j, hands = SK.punch(base, step, u, tgt, whiff, style)
        return j, hands, None
    if clip == "kick" and getattr(who, "proto_spin", False):
        u = te / (SK.KICK_DUR * SK.SPIN_DUR_SCALE)
        whiff = 1.0 if (u > 0.4 and not d["sk_contact"]) else 0.0
        who.live_kick_variant = "spin"
        tgt = fig(toward_me(np.asarray(ow["head"], float) + (0, 0, -8.0), 2.0)) if ow is not None else None
        base, bfeet = FW._base_feet(rig)
        legs = rig.__dict__.get("_kick_legs")
        if legs is None:
            legs = rig.__dict__["_kick_legs"] = rig.leg_info(base, "R")
        sup = d.get("sk_support")
        sup_fig = (fig(sup[0]), fig(sup[1])) if sup is not None else None
        return SK.spin_kick(base, bfeet, u, tgt, legs, sup_fig, whiff)
    if clip == "kick":
        u = te / SK.KICK_DUR
        whiff = 1.0 if (u > 0.45 and not d["sk_contact"]) else 0.0
        rnd = d.get("sk_round", False)
        tgt = None
        if ow is not None:
            from render3d import style
            high = rnd or style.get(rig.legend, "kick_high")
            tgt = fig(toward_me(np.asarray(ow["chest" if high else "belly"], float) + (0, 0, -3.0 if high else 0.0),
                                2.0 if rnd else 3.0))
        base, bfeet = FW._base_feet(rig)
        sup = d.get("sk_support")
        sup_fig = (fig(sup[0]), fig(sup[1])) if sup is not None else None
        from render3d import style
        legs = rig.__dict__.get("_kick_legs")
        if legs is None:
            legs = rig.__dict__["_kick_legs"] = rig.leg_info(base, "R")
        return SK.kick(base, bfeet, u, tgt, rnd, sup_fig, whiff, legs=legs, chamber=style.get(rig.legend, "chamber"))
    # reactions matched to the blow
    by = getattr(who, "struck_by", None)
    kind = getattr(who, "struck_kind", "")
    if kind == "kick" and getattr(by, "live_kick_variant", "") == "spin":
        return SK.reaction(te / 0.55, 2, -1.0, 1.75), None, None     # the heel to the head: snapped round hard
    if kind == "kick" and getattr(by, "live_kick_variant", "") == "roundhouse":
        return SK.reaction(te / 0.45, 2, -1.0), None, None
    if kind == "punch" and clip == "hit":
        step = int(getattr(who, "struck_step", 1))
        style = getattr(by, "live_punch_style", "head")
        if style == "body":
            # a shot to the gut folds him over it - hips back, so he folds away from the puncher
            from render3d.alive import HIPS, UPPER
            j = {n: list(v) for n, v in rig.clip_joints("body_hit", min(1.0, te / 0.4), False).items()}
            for n in HIPS + UPPER:
                j[n][1] -= 5.0 if n in HIPS else 6.0
            for n in ("knL", "knR"):
                j[n][1] -= 2.0
            return j, None, None
        if style == "uppercut":
            return SK.reaction(te / 0.45, 2, 0.25, 1.35), None, None   # the chin snaps up and back
        return SK.reaction(te / 0.42, step, 1.0 if step == 0 else -1.0), None, None
    return None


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


def _live_item(legend, clip, u, loop, facing3d, foot, floor, who=None, override=None):
    """override: {"joints": figure joints (skip the clip), "hands": {"L"/"R": figure point},
    "feet": {...}, "look": (yaw, pitch)} - poses built from both bodies (lock-up, moves)."""
    rig = _live_rig(legend)
    override = override or {}
    if "joints" not in override and not rig.clips.get(clip):
        return None
    # baked paired-move victims carry their lift height in their joints (tools/export_pose_set.py)
    z = floor if (clip.endswith("-vic") and "joints" not in override) else foot[2]
    foot_used = (foot[0], foot[1], z)
    solo = who is not None and not clip.startswith("mv-")
    st = None
    mode = clip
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
            for k in ("locks", "release", "springs", "last_feet_world", "feet_from", "lock_prev_y", "lim_L", "lim_t"):
                st.__dict__.pop(k, None)
            st.facing = facing3d
            st.last_foot = np.asarray(foot_used, float)
            st.vel[:] = 0.0
        dt = max(0.0, min(0.1, gap))
        st.t = _LIVE_T
        FW.track_velocity(st, foot_used, dt)
        if solo:
            from render3d import style
            facing3d = FW.smooth_facing(st, facing3d, dt, style.get(legend, "turn_tau"))
        else:
            st.facing = facing3d                       # moves: the choreography's exact facing
        if clip in ("walk", "run") and joints is None:
            from sim_style import wear_of
            mode, joints, feet = FW.locomotion(rig, st, facing3d, dt, rig.cycle_in("walk"),
                                               guard=_guard_up(who), wear=wear_of(who),
                                               run_cycle_in=rig.cycle_in("run") if rig.clips.get("run") else 0.0)
            if str(getattr(who, "state", "")) == "rope_rebound":
                joints = _rope_bounce(joints, float(getattr(who, "state_time", 0.0)))
    if joints is None and solo:
        rp = _ring_pose(who, rig, u, facing3d, foot_used, st)
        if rp is not None:
            joints, f3 = rp
            feet = f3 if f3 is not None else feet
            mode = "ring:" + str(who.state)
    if joints is None and solo and LIVE_ALIVE:
        # Phase 6: selling on the mat, staged get-ups, a stumble once up
        from render3d import recovery
        from sim_style import wear_of
        wst = str(who.state)
        if clip == "down" and wst in ("down", "floor_flat", "bumped"):
            joints = recovery.down_pose(who, wear_of(who))
        elif clip == "getup":
            joints = recovery.getup_pose(u, float(getattr(who, "getup_dur", 0.7)))
        if st is not None:
            prev = st.__dict__.get("last_clip")
            if prev == "getup" and clip != "getup":
                st.stumble_t0 = _LIVE_T
            if prev == "fall" and clip == "down":
                st.bounce_t0 = _LIVE_T
                camera_kick(CAMERA_KICK["knockdown"])
            if clip == "down" and joints is not None and "bounce_t0" in st.__dict__:
                joints = _mat_bounce(joints, _LIVE_T - st.bounce_t0)
            st.last_clip = clip
            if clip == "stance" and "stumble_t0" in st.__dict__:
                base = joints if joints is not None else rig.clip_joints(clip, u, loop, LIVE_SMOOTH)
                joints = recovery.stumble(base, _LIVE_T - st.stumble_t0, wear_of(who))
    hands = override.get("hands")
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
    if st is not None:
        from render3d import footwork as FW
        joints = FW.crossfade(st, mode, joints, foot_used, facing3d, _LIVE_T)
        if clip in PLANT_CLIPS and feet is None and str(getattr(who, "state", "")) not in NO_PLANT_STATES \
                and not getattr(who, "attack_momentum", False):
            wid = FW.stance_width(rig) if clip in ("stance", "punch", "hit", "body_hit") else None
            if clip == "punch":                 # quick shuffle steps under a punch
                feet = FW.plant_feet(st, rig, joints, foot_used, facing3d, _LIVE_T, step_dur=0.1, trigger_in=2.5,
                                     width=wid)
            else:
                feet = FW.plant_feet(st, rig, joints, foot_used, facing3d, _LIVE_T, width=wid)
        else:
            st.planted.clear()
            st.step = None
        if mode not in ("walk", "backpedal", "run"):
            st.__dict__.pop("locks", None)
            st.__dict__.pop("release", None)
            st.__dict__.pop("lock_prev_y", None)
    look = override.get("look")
    if look is None and solo and LIVE_HEADLOOK and clip != "tie":
        from render3d import headlook
        look = headlook.update(who, _LIVE_SIM, clip, _LIVE_T, facing3d, foot, joints, _foot_of)
    if st is not None:
        feet = FW.fade_feet(st, rig, joints, feet, foot_used, facing3d, _LIVE_T)
    ground = clip not in rig.noground and not clip.startswith("mv-")
    skin = rig.skin_mats(joints, ground=ground, look=look, feet=feet, hands=hands,
                         state=st.__dict__ if st is not None else None, now=_LIVE_T,
                         limit=clip not in UNLIMITED_CLIPS)
    item = {"legend": legend, "skin": skin, "foot": foot_used, "facing": facing3d}
    if st is not None:
        FW.remember_feet(st, rig, foot_used, facing3d)
        M = np.eye(4)
        M[:3, :3] = FW._rot(facing3d)
        M[:3, 3] = foot_used
        hdt = _LIVE_T - st.__dict__.get("hair_t", _LIVE_T)
        st.hair_t = _LIVE_T
        hdt = max(0.0, min(0.1, hdt))
        item["dangle"] = (FW.hair_spring(st, rig.head_world(skin, M), hdt),
                          FW.hair_spring(st, rig.bone_world("LeftForeArm", skin, M), hdt, "armL", FW.TASSEL),
                          FW.hair_spring(st, rig.bone_world("RightForeArm", skin, M), hdt, "armR", FW.TASSEL))
    _LIVE_ITEMS.append(item)
    return {"shadow_only": True, "foot": foot, "floor_z": floor, "shadow": (16.0, 8.0)}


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
        return "fall", min(1.0, t / FALL_TIME), False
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
    foot, floor = _foot_world(w.x, w.y, w.z, w.outside_ring)
    return _rig_sprite(legend, clip, u, loop, to_3d_facing(w.facing_angle), foot, floor, cam, who=w)


WHIP_TIME = 0.45                 # seconds of the whip itself (the sim's throw phase)
ROPE_BOUNCE_TIME = 0.28          # a runner leaning back into the ropes after hitting them


def _ring_pose(who, rig, u, facing, foot, st):
    """(joints, feet) for the turnbuckle, the dive, the corner slump, the stomp and the drops, or None."""
    from render3d import choreo, poses as P, footwork as FW
    from render3d.alive import UPPER, HIPS, _pitch_about
    wst = str(getattr(who, "state", ""))
    t = float(getattr(who, "state_time", 0.0))
    z = float(getattr(who, "z", 0.0))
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
        # off the top: launch, the body levels out arms wide (a flying body attack / crossbody), lands flat
        vz = float(getattr(who, "vz", 0.0))
        k = max(0.0, min(1.0, (265.0 - vz) / 330.0))
        body = P.pose(lean=0, legs=((6, 14), (-4, 18)), arms=((150, 75, 15), (150, 75, 15)), stance_w=3.0,
                      head_pitch=-30.0, ground=False)
        cb = getattr(who, "dive_variant", "") == "crossbody"
        j = P.tilt(body, (70.0 if cb else 85.0) * min(1.0, 0.35 + k), lift=-3.5)
        if cb:                                            # turned side-on for the crossbody
            j = {n: (v[0] * 0.6 + v[2] * 0.0, v[1], v[2]) for n, v in j.items()}
        return j, None
    if wst == "corner_stun":
        # slumped back against the turnbuckle, arms draped along the top ropes, knees sagging
        sway = math.sin(t * 2.2) * 0.5
        j = {n: list(v) for n, v in P.pose(lean=-16, legs=((24, 46), (18, 40)), arms=((60, 85, 25), (60, 85, 25)),
                                            stance_w=6.0, head_pitch=22.0 + 6.0 * sway, ground=True).items()}
        return j, None
    if wst == "stomp":
        # knee up high, the boot driven down onto the man on the mat
        base, bf = FW._base_feet(rig)
        j = {n: list(v) for n, v in base.items()}
        e = math.sin(math.pi * min(1.0, t / 0.42))
        lift = max(0.0, math.sin(math.pi * min(1.0, t / 0.22)))
        a0, t0 = np.asarray(bf["R"][0], float), np.asarray(bf["R"][1], float)
        down = np.array((0.0, 13.0, 0.0))
        up = np.array((0.0, 8.0, 18.0))
        k = min(1.0, t / 0.22)
        off = up * lift if k < 1.0 else down * min(1.0, (t - 0.22) / 0.06) + up * max(0.0, 1.0 - (t - 0.22) / 0.06)
        feet = {"L": bf["L"], "R": (a0 + off, t0 + off, np.array((0.0, 1.0, 0.4)))}
        _pitch_about(j, UPPER, list(j["pelvis"]), math.radians(8.0 * e))
        return j, feet
    if wst in ("elbow_drop", "leg_drop", "knee_drop", "fist_drop"):
        air = z > 6.0
        if wst == "leg_drop":
            j = choreo.base("legdrop_air" if air else "legdrop_sit")
        else:
            # leaping: the body tips forward through the air, the elbow cocked under him; lands across him
            k = max(0.0, min(1.0, (60.0 - z) / 60.0)) if air else 1.0
            j = P.tilt(choreo.base("elbow_air"), 35.0 + 53.0 * k, lift=-3.5)
        return {n: list(v) for n, v in j.items()}, None
    return None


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
    hands = {"R": Rt @ (wrist - np.asarray((af[0], af[1], floor), float))}
    out = []
    for w, j, foot, fl, face, extra in ((att, aj, (af[0], af[1], floor), floor, a_face, {"hands": hands}),
                                        (vic, vj, (vf[0], vf[1], vfloor), vfloor, v_face, {})):
        sp = _live_item(w.roster_id, "whip", u, False, face, foot, fl, who=w,
                        override=dict({"joints": j, "look": (0.0, 0.0)}, **extra))
        if sp is not None:
            out.append(sp)
    return out


def _rope_bounce(joints: dict, since: float) -> dict:
    """Just off the ropes: the body leans back into them, arms swung back, then springs forward."""
    from render3d.alive import UPPER, _pitch_about
    if since < 0.0 or since >= ROPE_BOUNCE_TIME:
        return joints
    k = math.sin(math.pi * since / ROPE_BOUNCE_TIME)
    j = {n: list(v) for n, v in joints.items()}
    _pitch_about(j, UPPER, list(j["pelvis"]), -math.radians(24.0) * k)
    for side in ("L", "R"):
        sh = j["sh" + side]
        for n, back, down in (("el" + side, -8.0, -4.0), ("ha" + side, -14.0, -2.0)):
            p_ = j[n]
            j[n] = [p_[0], p_[1] + (sh[1] + back - p_[1]) * k, p_[2] + (sh[2] + down - p_[2]) * k * 0.6]
    return j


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


def _live_submission(it):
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
    """Collar-and-elbow tie-up built from BOTH live bodies: they lean in with a staggered stance,
    heads together on the shoulder, each with a hand behind the other's neck and one on his elbow;
    the pair shoves back and forth (the pusher leaning harder) and slowly circles."""
    from render3d import alive, footwork as FW
    w1, w2 = parts
    t = _LIVE_T
    f1, floor1 = _foot_world(w1.x, w1.y, w1.z, w1.outside_ring)
    f2, floor2 = _foot_world(w2.x, w2.y, w2.z, w2.outside_ring)
    mx, my = (f1[0] + f2[0]) * 0.5, (f1[1] + f2[1]) * 0.5
    dx, dy = f2[0] - f1[0], f2[1] - f1[1]
    ang = math.atan2(dy, dx) if math.hypot(dx, dy) > 1e-3 else to_3d_facing(w1.facing_angle)
    seed = (id(it) % 97) * 0.13
    ang += math.radians(7.0) * math.sin(2.0 * math.pi * 0.17 * t + seed)          # slow circling
    push = 0.6 * math.sin(2.0 * math.pi * 0.5 * t + seed) + 0.4 * math.sin(2.0 * math.pi * 0.9 * t + 1.3)
    ux, uy = math.cos(ang), math.sin(ang)
    shift = 2.5 * push
    bodies = []
    for w, sign, floor in ((w1, -1.0, floor1), (w2, 1.0, floor2)):
        rig = _live_rig(w.roster_id)
        role = -sign                                   # w1 pushes when push > 0
        foot = (mx + ux * (sign * LOCKUP_GAP_IN * 0.5 + shift), my + uy * (sign * LOCKUP_GAP_IN * 0.5 + shift), floor)
        facing = ang if sign < 0 else ang + math.pi
        base, bfeet = FW._base_feet(rig)
        j = {k: list(v) for k, v in base.items()}
        lean = math.radians(17.0 + 7.0 * push * role)
        alive._pitch_about(j, alive.UPPER, j["pelvis"], lean)
        for n in ("head", "neck"):
            j[n][0] -= 2.5                             # head over to his left: cheek to cheek
        for n in ("pelvis", "belly", "hipL", "hipR"):
            j[n][1] -= 1.5 + 1.0 * push * role         # hips back, driving from the legs
        feet = {"L": (bfeet["L"][0] + (-1.5, 5.0, 0.0), bfeet["L"][1] + (-1.5, 5.0, 0.0)),
                "R": (bfeet["R"][0] + (1.5, -5.0, 0.0), bfeet["R"][1] + (1.5, -5.0, 0.0))}
        bodies.append((w, rig, j, feet, foot, facing, floor))
    worlds = [FW.to_world(b[2], b[4], b[5]) for b in bodies]
    out = []
    for i, (w, rig, j, feet, foot, facing, floor) in enumerate(bodies):
        ow, (_, _, _, _, ofoot, ofacing, _) = worlds[1 - i], bodies[1 - i]
        back = np.array((-math.cos(ofacing), -math.sin(ofacing), 0.0))
        neck = np.asarray(ow["neck"], float) + back * 2.5 + np.array((0.0, 0.0, 1.0))
        elbow = np.asarray(ow["elL"], float)
        R = FW._rot(facing).T
        fo = np.asarray(foot, float)
        hands = {"L": R @ (neck - fo), "R": R @ (elbow - fo)}
        sp = _live_item(w.roster_id, "tie", 0.0, True, facing, foot, floor, who=w,
                        override={"joints": j, "feet": feet, "hands": hands, "look": (math.radians(24.0), -0.12)})
        if sp is not None:
            out.append(sp)
    return out


def rig_pair_sprites(it, cam: Camera):
    """Both bodies of a paired interaction drawn from the rendered sets, or None."""
    parts = it.participants()
    if not parts or not all(has_rig(p) for p in parts):
        return None
    out = []
    if (it.kind == "grapple" and it.phase == "throw" and str(it.move_name) == "IRISH WHIP"
            and it.winner is not None and it.loser is not None
            and all(str(getattr(q, "roster_id", "")) in LIVE_LEGENDS for q in (it.winner, it.loser))):
        return _live_whip(it)
    if it.kind == "grapple" and it.phase == "throw" and it.winner is not None and it.loser is not None:
        from render3d import choreo
        from render3d.renderer import Look
        import re
        slug = "mv-" + re.sub(r"[^a-z0-9]+", "-", str(it.move_name).lower()).strip("-")
        keys = choreo.keys_for(it.move_name)
        rs = _clip_names(it.winner.roster_id)
        live_ok = it.winner.roster_id in LIVE_LEGENDS and it.loser.roster_id in LIVE_LEGENDS
        if keys and rs is not None and (f"{slug}-atk" in rs or live_ok):
            prog = max(0.0, move_progress(it))
            end = keys[-1].p
            a, v = choreo.actors(it.move_name, min(prog, end), _xf(it.winner), _xf(it.loser), Look(), Look())
            u = min(1.0, prog / end)
            live_pair = it.winner.roster_id in LIVE_LEGENDS and it.loser.roster_id in LIVE_LEGENDS
            last_p = _MOVE_P.get(id(it), 0.0)
            _MOVE_P[id(it)] = prog
            if last_p < 1.0 <= prog:
                camera_kick(_move_kick(str(it.move_name)))
            for w, act, role in ((it.winner, a, "atk"), (it.loser, v, "vic")):
                floor = 0.0 if w.outside_ring else RS.MAT_H
                if live_pair:
                    sp = _live_item(w.roster_id, f"{slug}-{role}", u, False, act.facing,
                                    (act.x, act.y, floor + act.z), floor, who=w, override={"joints": act.joints})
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
    if (it.kind == "submission" and getattr(it, "actor", None) is not None and getattr(it, "victim", None) is not None
            and all(str(getattr(q, "roster_id", "")) in LIVE_LEGENDS for q in (it.actor, it.victim))):
        return _live_submission(it)
    if (it.kind == "pin" and getattr(getattr(it, "actor", None), "proto_bridge_pin", False)
            and all(str(getattr(q, "roster_id", "")) in LIVE_LEGENDS for q in parts)):
        return _live_bridge_pin(it)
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
