"""Phases 3 and 4 for live characters (render3d.live_rig): smooth transitions and real footwork.

Phase 3
  cross-fade    when a wrestler's animation changes (stance -> punch, a move -> the get-up, walk ->
                side-step ...) the whole skeleton blends in WORLD space from the last pose shown,
                so nothing pops; strikes and hits blend fast to keep impacts sharp
  turning       the body turns toward the sim's facing on a quick spring instead of snapping

Phase 4
  locomotion    walking is chosen by the direction of travel relative to the facing: forward walk,
                backpedal (the walk cycle run backwards) or a side-step shuffle (a new procedural
                cycle); every cycle is driven by the distance actually travelled, so feet don't skate
  planted feet  in the stance the feet stay where they are in the world; when the body turns or is
                nudged (spacing, weight shift) and a foot falls too far behind, it takes a quick
                little step to catch up, one foot at a time (turn-in-place steps fall out of this)
  walk locking  a walk-cycle foot on the ground stays pinned where it landed
  leg IK        foot targets are reached by the MODEL's own legs (LiveRig.bone_mats(feet=)), so the
                model's feet - not the game skeleton's - are what stay planted

Figure space: inches, faces +y, x to the wrestler's right, z up.
"""
from __future__ import annotations

import math

import numpy as np

from render3d.fastmath import cross3, vlen

FADE_DEFAULT = 0.14
FADE = {"punch": 0.07, "kick": 0.07, "hit": 0.07, "body_hit": 0.07, "fall": 0.07, "getup": 0.1,
        "ring:rope_brace": 0.12, "ring:cross": 0.24}   # WRC6.4: strikes 0.05 -> 0.07 (a one-frame snap)
TURN_TAU = 0.065                 # seconds: snappy facing spring
SIDESTEP_IN = 34.0               # body travel per full side-step cycle (calm circling glide)
STEP_DUR = 0.17                  # seconds for a catch-up step
STEP_LIFT = 2.2                  # inches
STEP_TRIGGER_IN = 4.0            # a planted foot this far from where the pose wants it -> step
STEP_TRIGGER_RAD = math.radians(20.0)   # WRC21.1: tighter foot-initiated pivot trigger (was 28 deg)
MOVE_EPS = 6.0                   # inches / second: slower than this counts as standing
DIAG_LOW_RATIO = 0.80            # WRC21.1: diagonal walk -> sidestep cross-blend start (|lat|/|fwd|)
DIAG_HIGH_RATIO = 1.45           # WRC21.1: pure sidestep threshold
FOOT_ROLL_HEEL_MAX_IN = 0.50     # WRC21.1: max additional heel elevation on terminal-stance ball push-off (in)
FOOT_ROLL_TOE_MAX_IN = 0.70      # WRC21.1: max toe elevation on forward heel-strike (in)


def _wrap(a: float) -> float:
    return (a + math.pi) % (2.0 * math.pi) - math.pi


class State:
    """Per-wrestler presentation state."""

    def __init__(self, t: float, facing: float, foot):
        self.t = t
        self.facing = facing
        self.last_foot = np.asarray(foot, float)
        self.vel = np.zeros(2)
        self.s_fwd = 0.0
        self.s_lat = 0.0
        self.mode = ""
        self.last_world = None           # {joint: world xyz} last shown
        self.fade_from = None
        self.fade_t0 = 0.0
        self.fade_dur = 0.0
        self.planted = {}                # side -> (ankle world, toe world)
        self.step = None                 # (side, from ankle, from toe, t0)


_JOINT_EDGES = (
    ("pelvis", "belly"), ("belly", "chest"), ("chest", "neck"), ("neck", "head"),
    ("chest", "shL"), ("shL", "elL"), ("elL", "haL"),
    ("chest", "shR"), ("shR", "elR"), ("elR", "haR"),
    ("pelvis", "hipL"), ("hipL", "knL"), ("knL", "anL"), ("anL", "toL"),
    ("pelvis", "hipR"), ("hipR", "knR"), ("knR", "anR"), ("anR", "toR"),
)


def _slerp_dir(u0: np.ndarray, u1: np.ndarray, w: float, fallback_axis: np.ndarray) -> np.ndarray:
    """Spherical linear interpolation between two unit 3D direction vectors."""
    d = max(-1.0, min(1.0, float(np.dot(u0, u1))))
    if d > 0.9995:
        v = u0 * (1.0 - w) + u1 * w
        n = float(vlen(v))
        return v / n if n > 1e-9 else u1
    if d < -0.999:
        ax = fallback_axis - u0 * float(np.dot(fallback_axis, u0))
        an = float(vlen(ax))
        if an < 1e-6:
            ax = cross3(u0, np.array((0.0, 0.0, 1.0)) if abs(u0[2]) < 0.9 else np.array((1.0, 0.0, 0.0)))
            an = float(vlen(ax))
        ax = ax / max(an, 1e-9)
        th = math.pi * w
        return u0 * math.cos(th) + cross3(ax, u0) * math.sin(th)
    th = math.acos(d)
    s = math.sin(th)
    return (math.sin((1.0 - w) * th) * u0 + math.sin(w * th) * u1) / s


def blend_pose_hierarchy(p0: dict, p1: dict, w: float, subset: set | None = None, as_array: bool = False) -> dict:
    """Segment-length-preserving hierarchical blend between two 19-joint poses.

    Blends pelvis linearly and spherically interpolates every child bone vector (parent -> child)
    while interpolating segment length, preventing forearm/shin length collapse and 180-deg whips.
    """
    w = max(0.0, min(1.0, float(w)))
    if w <= 1e-6:
        return {k: (np.asarray(v, float).copy() if as_array else list(v)) for k, v in p0.items()}
    if w >= 1.0 - 1e-6 and subset is None:
        return {k: (np.asarray(v, float).copy() if as_array else list(v)) for k, v in p1.items()}
    # WRC30.4: plain arithmetic (this runs 2-3 times a wrestler a frame; numpy's per-call cost was most of it)
    f0 = {k: (float(v[0]), float(v[1]), float(v[2])) for k, v in p0.items()}
    f1 = {k: (float(v[0]), float(v[1]), float(v[2])) for k, v in p1.items()}
    out: dict = {}

    def lin(k):
        a0, a1 = f0[k], f1[k]
        q = w if (subset is None or k in subset) else 0.0
        out[k] = (a0[0] + (a1[0] - a0[0]) * q, a0[1] + (a1[1] - a0[1]) * q, a0[2] + (a1[2] - a0[2]) * q)

    if "pelvis" in f0 and "pelvis" in f1:
        lin("pelvis")
    for par, ch in _JOINT_EDGES:
        if par not in f0 or ch not in f0 or par not in f1 or ch not in f1:
            continue
        if par not in out:
            out[par] = f0[par]
        ox, oy, oz = out[par]
        a, b = f0[ch], f0[par]
        ax, ay, az = a[0] - b[0], a[1] - b[1], a[2] - b[2]
        if subset is not None and ch not in subset:
            out[ch] = (ox + ax, oy + ay, oz + az)
            continue
        a, b = f1[ch], f1[par]
        bx, by, bz = a[0] - b[0], a[1] - b[1], a[2] - b[2]
        l0, l1 = math.sqrt(ax * ax + ay * ay + az * az), math.sqrt(bx * bx + by * by + bz * bz)
        if l0 < 1e-6 or l1 < 1e-6:
            q = 1.0 - w
            out[ch] = (ox + ax * q + bx * w, oy + ay * q + by * w, oz + az * q + bz * w)
            continue
        ax, ay, az, bx, by, bz = ax / l0, ay / l0, az / l0, bx / l1, by / l1, bz / l1
        d = max(-1.0, min(1.0, ax * bx + ay * by + az * bz))
        ln = l0 + (l1 - l0) * w
        if -0.999 <= d <= 0.9995:                           # slerp of the bone's direction
            th = math.acos(d)
            sn = math.sin(th)
            k0, k1 = math.sin((1.0 - w) * th) / sn * ln, math.sin(w * th) / sn * ln
            out[ch] = (ox + ax * k0 + bx * k1, oy + ay * k0 + by * k1, oz + az * k0 + bz * k1)
        else:
            fb = np.array((1.0 if ch.endswith("R") else -1.0, 0.2, 0.0))
            u = _slerp_dir(np.array((ax, ay, az)), np.array((bx, by, bz)), w, fb)
            out[ch] = (ox + float(u[0]) * ln, oy + float(u[1]) * ln, oz + float(u[2]) * ln)
    for k in f1:
        if k not in out and k in f0:
            lin(k)
    if as_array:
        return {k: np.array(v) for k, v in out.items()}
    return {k: list(v) for k, v in out.items()}


# ---- frames ------------------------------------------------------------------------------------------
def _rot(facing: float):
    a = facing - math.pi / 2.0
    c, s = math.cos(a), math.sin(a)
    return np.array(((c, -s, 0.0), (s, c, 0.0), (0.0, 0.0, 1.0)))


def to_world(joints: dict, foot, facing: float) -> dict:
    R = _rot(facing)
    f = np.asarray(foot, float)
    return {k: R @ np.asarray(v, float) + f for k, v in joints.items()}


def to_figure(world: dict, foot, facing: float) -> dict:
    Rt = _rot(facing).T
    f = np.asarray(foot, float)
    return {k: list(Rt @ (np.asarray(v, float) - f)) for k, v in world.items()}


# ---- Phase 3: turning ----------------------------------------------------------------------------------
def smooth_facing(st: State, target: float, dt: float, tau: float = TURN_TAU) -> float:
    err = _wrap(target - st.facing)
    if abs(err) > math.radians(150.0) and dt > 0.0:
        st.facing += err * min(1.0, dt / (tau * 1.6))
    else:
        st.facing += err * (1.0 - math.exp(-dt / tau)) if dt > 0.0 else 0.0
    st.facing = _wrap(st.facing)
    return st.facing


# ---- Phase 4: locomotion -------------------------------------------------------------------------------
def track_velocity(st: State, foot, dt: float) -> None:
    f = np.asarray(foot, float)
    if dt > 1e-4:
        v = (f[:2] - st.last_foot[:2]) / dt
        if vlen(v) > 600.0:            # teleport (move end, ring entry): ignore
            v = np.zeros(2)
        st.vel += (v - st.vel) * min(1.0, dt / 0.08)
    st.hop_in = float(vlen(f[:2] - np.asarray(st.last_foot, float)[:2]))
    st.last_foot = f


HUMAN_GAIT = True                # WRC35: render3d.gait
HUMAN_KEEP_IN = 150.0            # a man already walking keeps his stride up to this (in/s)
WALK_SPEED_IN = 54.5             # sim_style.SIM3D_WALK_SPEED in inches / second (150 px/s)
LEG_JOINTS = ("hipL", "hipR", "knL", "knR", "anL", "anR", "toL", "toR")
GUARD_JOINTS = ("shL", "shR", "elL", "elR", "haL", "haR", "head")


STRIDE_TAU = 0.12                # WRC25.3: seconds for a walker's stride length to follow his speed
STRIDE_RUN_S = 0.6               # ... and for this long after a run it follows at once
STRIDE_RAMP = 0.75               # WRC25.3: share of walking pace by which the short stride has grown to a full one
RUN_FROM_IN, RUN_FULL_IN = 86.0, 128.0   # inches / second: walk -> run blend


def _roll_about(j: dict, names, pivot, ang: float) -> None:
    """WRC21.1: Rotate joints laterally around the pelvis +Y forward axis (negative = bank left, positive = bank right)."""
    c, s = math.cos(ang), math.sin(ang)
    px, pz = float(pivot[0]), float(pivot[2])
    for n in names:
        x, y, z = j[n]
        dx, dz = x - px, z - pz
        j[n] = [px + dx * c + dz * s, y, pz - dx * s + dz * c]


def cycles(rig) -> tuple:
    """(walk, run) body travel per captured cycle. WRC42.2: render3d.gait and run_gait measure their own strides,
    so the old measurement (45 ms a man, on the frame of his first step) is left out while they are on."""
    if HUMAN_GAIT:
        return 0.0, 72.0 if rig.clips.get("run") else 0.0
    return rig.cycle_in("walk"), rig.cycle_in("run") if rig.clips.get("run") else 0.0


def locomotion(rig, st: State, facing: float, dt: float, walk_cycle_in: float, guard: float = 0.0,
               wear: float = 0.0, run_cycle_in: float = 0.0, running: bool = False,
               sell_zone: str | None = None, seed: int = 0):
    """(mode, joints, feet) while walking: forward walk, backpedal, circling side-step, or smooth
    diagonal blend, distance driven with weight-class turn banking and bent-knee braking.

    Every cycle advances at true travel distance / cycle_in so feet never skate, while arm swing
    and upper-body weight remain alive across forward walking, backpedaling, and lateral circling.
    """
    from render3d import poses as P, style
    from render3d.alive import UPPER, _pitch_about
    a = -(facing - math.pi / 2.0)
    c, s_ = math.cos(a), math.sin(a)
    vx, vy = st.vel
    lat, fwd = c * vx - s_ * vy, s_ * vx + c * vy           # figure frame: x right, y forward
    st.s_fwd += fwd * dt
    st.s_lat += lat * dt
    speed = math.hypot(vx, vy)

    # Reset locomotion derivatives cleanly whenever entering locomotion after a pause or non-loco state
    fresh_loco = (st.t - float(st.__dict__.get("loco_t", -99.0))) > 0.08
    st.loco_t = st.t

    # WRC21.1: Smooth diagonal gait blend between walk/backpedal and sidestep (no hard 1.20x cliff)
    if not running and abs(lat) > MOVE_EPS:
        lat_ratio = abs(lat) / max(abs(fwd), 1.0)
        side_tgt = max(0.0, min(1.0, (lat_ratio - DIAG_LOW_RATIO) / (DIAG_HIGH_RATIO - DIAG_LOW_RATIO)))
    else:
        side_tgt = 0.0
    sb = side_tgt if fresh_loco else float(st.__dict__.get("side_blend", side_tgt))
    if dt > 0.0 and not fresh_loco:
        sb += (side_tgt - sb) * min(1.0, dt / 0.09)
    st.side_blend = sb
    st.loco_fwd = fwd

    # Track smoothed angular turn velocity for weight-class lateral banking (clamped against state jumps)
    if fresh_loco:
        st.loco_prev_facing = facing
        yr_s = 0.0
    else:
        prev_f = st.__dict__.get("loco_prev_facing", facing)
        yaw_rate = max(-4.5, min(4.5, (_wrap(facing - prev_f) / max(1e-3, dt)) if dt > 1e-4 else 0.0))
        st.loco_prev_facing = facing
        yr_s = float(st.__dict__.get("yaw_rate_s", 0.0))
        if dt > 0.0:
            yr_s += (yaw_rate - yr_s) * min(1.0, dt / 0.14)
    st.yaw_rate_s = yr_s

    # WRC35: a walk in any direction is a stride from the hips (render3d.gait); a run is render3d.run_gait's
    # (a shove or a lunge may move him faster for a moment: he stays in his stride)
    was = st.t - float(st.__dict__.get("g_t", -99.0)) <= 0.08
    human = HUMAN_GAIT and not running and speed < (HUMAN_KEEP_IN if was else RUN_FROM_IN)
    if HUMAN_GAIT and not human:
        # WRC36: ... and so is a run, from the push off the mat to the arms (render3d.run_gait)
        from render3d import run_gait as RG
        bank = max(-11.0, min(11.0, -yr_s * 4.2 * min(1.0, speed / 90.0) * style.get(rig.legend, "bank_gain")))
        joints, feet = RG.run(rig, st, facing, dt, speed, max(0.0, (wear - 0.45) / 0.55), bank)
        st.ran_s, st.prev_fwd, st.acc_s, st.brake_s = 0.0, fwd, 0.0, 0.0
        return "run", joints, feet
    if not human and not running and sb >= 0.96 and abs(lat) > MOVE_EPS:
        _seed_start(st)
        ph_s = (st.s_lat / SIDESTEP_IN) % 1.0
        joints, feet = sidestep(rig, ph_s, guard=guard, t=st.t, dir_sign=(1.0 if lat >= 0.0 else -1.0))
        bank_deg = max(-7.5, min(7.5, -yr_s * 2.4 * min(1.0, speed / 70.0) * style.get(rig.legend, "bank_gain")))
        if abs(bank_deg) > 0.2:
            _roll_about(joints, UPPER, joints["pelvis"], math.radians(bank_deg))
        feet = lock_feet(st, rig, joints, facing, mf=feet,
                         contact={"R": ph_s >= 0.5, "L": (ph_s + 0.5) % 1.0 >= 0.5},
                         is_back=False)
        return "sidestep", joints, feet

    import sim_style as _SS
    # Calibrate reference walk speed to active feel profile (CLASSIC 74.5 in/s vs METHODICAL 54.5 in/s)
    # so walking in CLASSIC doesn't peg stride at max cap and buzz-step!
    ref_walk_spd = max(WALK_SPEED_IN, float(_SS.SIM3D_WALK_SPEED) / float(_SS.PX_PER_IN))
    s_k = speed / ref_walk_spd
    amp = max(0.32, min(1.08, s_k)) if s_k < 0.55 else max(min(0.85, 0.55 + 0.30 * (s_k - 0.55) / max(1e-6, STRIDE_RAMP - 0.55)), min(1.08, s_k))
    # WRC25.3: the stride grows with the speed (it switched from 0.55 to 0.85 of its length at one speed, and
    # moved both boots up to 14 in in one frame), over a step for a walker. A runner's follows at once:
    # the lag made a braking sprinter's boots slide
    st.ran_s = 0.0 if running or speed > RUN_FROM_IN else float(st.__dict__.get("ran_s", 9.0)) + max(0.0, dt)
    if not fresh_loco and st.ran_s > STRIDE_RUN_S:
        amp_s = float(st.__dict__.get("amp_s", amp))
        amp = amp_s + (amp - amp_s) * min(1.0, max(0.0, dt) / STRIDE_TAU)
    st.amp_s = amp
    stride = style.get(rig.legend, "stride") if run_cycle_in is not None else 1.0
    run_k = max(0.0, min(1.0, (speed - RUN_FROM_IN) / (RUN_FULL_IN - RUN_FROM_IN)))
    # Calibrate run cycle to actual clip stride & sprinting speed (~86 in on 74 in wrestler), scaled by rig height
    base_run_cyc = float(run_cycle_in or 72.0)
    eff_run_cyc = max(80.0, min(102.0, base_run_cyc * 1.20 * (rig.height / 74.0)))
    if running:
        # Ramp run blend smoothly with actual speed (never snap to full sprint while stationary/blocked!)
        run_k = max(run_k, max(0.0, min(1.0, (speed - 22.0) / 68.0)))
        guard = guard * (1.0 - run_k)
    walk_cyc = walk_cycle_in * amp * stride
    cyc = walk_cyc + (eff_run_cyc - walk_cyc) * run_k if run_cycle_in else walk_cyc
    # Advance phase strictly from actual travel speed (zero forced treadmill cycling when blocked!)
    if running:
        step_fwd = max(0.0, fwd) if fwd > 2.0 else (min(speed, 18.0) if speed > 6.0 else 0.0)
    else:
        step_fwd = fwd
    if _seed_start(st) and not human:
        # setting off: pick up the cycle where its feet best match where his feet are, front foot down
        lfw = st.__dict__.get("last_feet_world")
        if lfw is not None:
            fwd_axis = _rot(facing)[:, 1]
            d = float((np.asarray(lfw["L"][0], float) - np.asarray(lfw["R"][0], float)) @ fwd_axis)
            best = min(_gait_table(rig), key=lambda r: abs(r[1] - d) + (0.0 if ((r[2] <= r[3] + 0.5) if d >= 0.0 else (r[3] <= r[2] + 0.5)) else 6.0))
            st.walk_ph = best[0]
    ph = st.__dict__.get("walk_ph", 0.0) + step_fwd * dt / max(24.0, cyc)
    st.walk_ph = ph
    u = ph % 1.0
    is_back = (not running) and (fwd < -MOVE_EPS)
    hurt = max(0.0, (wear - 0.45) / 0.55)
    if human:
        from render3d import gait as G
        g_fresh = st.t - float(st.__dict__.get("g_t", -99.0)) > 0.08
        st.g_t = st.t
        g_path, g_turn, is_back = G.steer(st, lat, fwd, dt, g_fresh)
        g_amp = G.amp_for(speed) * (0.35 + 0.65 * stride) * (G.BACK_AMP if is_back else 1.0) * (1.0 - 0.18 * hurt)
        if not g_fresh:
            g_amp = st.g_amp + (g_amp - st.g_amp) * min(1.0, max(0.0, dt) / 0.20)
        else:
            st.g_u = G.seed_phase(rig, st, facing, g_path, is_back)
        st.g_amp = g_amp
        st.g_u = (st.g_u + (-1.0 if is_back else 1.0) * speed * dt / (G.stride_in(rig) * g_amp)) % 1.0
        u = (st.g_u + G.CLIP_PHASE) % 1.0                 # the captured arms and shoulders keep time with the legs
        st.walk_ph = u
    walk_spd = amp * (0.72 if is_back else 1.0)
    walkj = P.walk(u, speed=walk_spd)
    if wear > 0.45 and not running:
        walkj = P.hurt_walk(u, (wear - 0.45) / 0.55, st.t, zone=sell_zone, seed=seed)
    else:
        # WRC6.3: the archetype's captured carriage (fades out as he tires and starts to sell)
        wstyle = rig.__dict__.get("_walk_style")
        if wstyle is None:
            wstyle = rig._walk_style = P.walk_style_for(rig.legend)
        walkj = P.styled_walk(walkj, u, wstyle, P.WALK_STYLE_WEIGHT * (1.0 - min(1.0, wear / 0.45)) * (1.0 - guard * 0.5))
    base = _base_feet(rig)[0]
    j = {n: list(walkj[n]) for n in walkj}
    if run_k > 0.0:
        # running: full counter-phase pumping arms take over cleanly via segment-length-preserving blend
        runj = P.run(u)
        if wear > 0.45:
            runj = P.tired_run(runj, u, (wear - 0.45) / 0.55)       # WRC6.3: a worn man's run sags to a jog
        j = blend_pose_hierarchy(j, runj, run_k)
        guard = guard * ((1.0 - run_k) ** 2)
    if is_back:
        # WRC21.1: Athletic ball-of-foot backpedal — lowered center of gravity, coiled knees,
        # soft ball-of-foot reach back (never rewound heel-strike)
        py_bp = j["pelvis"][1]
        fl_bp = min(j["anL"][2], j["anR"][2])
        for side in () if human else ("L", "R"):        # (WRC35: a stride poses its own legs)
            an = j["an" + side]
            rel_y = an[1] - py_bp
            lift = max(0.0, an[2] - fl_bp)
            if rel_y < -3.0 and lift > 0.5:
                pitch = -20.0
            elif rel_y > 4.5 and lift > 0.8:
                pitch = -11.5
            else:
                pitch = -14.5
            P._set_fig_foot_pitch(j, side, pitch, toe_out_deg=9.0)
        for kn_k in ("knL", "knR"):
            j[kn_k][1] += 1.45
            j[kn_k][2] -= 0.80
        for hip_k in ("pelvis", "belly", "hipL", "hipR", "chest", "neck", "head", "shL", "shR"):
            j[hip_k][2] -= 1.25
        g_back = 0.58 if guard <= 0.1 else max(0.58, min(0.72, 0.62 * guard))
        j = blend_pose_hierarchy(j, base, g_back, subset=set(GUARD_JOINTS))
        # Subtle counter-balance shoulder/elbow sway synced to backpedal steps (length-preserving!)
        s_leg = max(-1.0, min(1.0, (j["anL"][1] - j["anR"][1]) / 24.0))
        for side, drv in (("L", -s_leg), ("R", s_leg)):
            sh, el, ha = j["sh" + side], j["el" + side], j["ha" + side]
            l1 = math.dist(sh, el) or 1.0
            l2 = math.dist(el, ha) or 1.0
            el_n = [el[0], el[1] + 1.2 * drv, el[2]]
            d1 = math.dist(sh, el_n) or 1.0
            el_n = [sh[i] + (el_n[i] - sh[i]) * l1 / d1 for i in range(3)]
            ha_n = [ha[0], ha[1] + 1.6 * drv, ha[2] + 0.7 * drv]
            d2 = math.dist(el_n, ha_n) or 1.0
            j["el" + side] = el_n
            j["ha" + side] = [el_n[i] + (ha_n[i] - el_n[i]) * l2 / d2 for i in range(3)]
    elif guard > 0.0:
        # Pro-wrestling stalking posture (WWF Attitude style): blend arms into ready stance hierarchically
        # AND add subtle athletic crouch + forward fighting carriage so wrestlers don't pop bolt-upright
        # into a casual stroll the moment they take a step!
        g = 0.44 * guard
        if human:                                     # circling his man: hands up, as in his stance
            g = min(0.86, g + 0.75 * guard * max(0.0, abs(math.sin(g_path)) - 0.25))
        j = blend_pose_hierarchy(j, base, g, subset=set(GUARD_JOINTS))
        crouch_k = guard * (1.0 - run_k)
        if crouch_k > 0.02:
            for n in ("pelvis", "belly", "hipL", "hipR", "chest", "neck", "head", "shL", "shR", "elL", "elR", "haL", "haR"):
                j[n][2] -= 1.05 * crouch_k
            for kn_k in ("knL", "knR"):
                j[kn_k][1] += 0.95 * crouch_k
                j[kn_k][2] -= 0.45 * crouch_k
    # lean with the change of speed (+ athletic wrestling lean when stalking close)
    prev = fwd if fresh_loco else st.__dict__.get("prev_fwd", fwd)
    acc = max(-350.0, min(350.0, (fwd - prev) / max(1e-3, dt) if dt > 0 else 0.0))
    st.prev_fwd = fwd
    sm = 0.0 if fresh_loco else st.__dict__.get("acc_s", 0.0)
    sm += (acc - sm) * min(1.0, dt / 0.12)
    st.acc_s = sm
    # WRC21.1: Bent-knee braking stride compression under deceleration (smoothly faded by speed)
    spd_brake_k = max(0.0, min(1.0, (speed - 6.0) / 14.0))
    brake_tgt = (min(1.0, (-sm - 22.0) / 140.0) * style.get(rig.legend, "brake_gain") * spd_brake_k
                 if (not is_back and sm < -22.0) else 0.0)
    brake = 0.0 if fresh_loco else float(st.__dict__.get("brake_s", 0.0))
    brake += (brake_tgt - brake) * min(1.0, dt / 0.09) if dt > 0.0 else (brake_tgt - brake)
    st.brake_s = brake
    if brake > 0.03:
        for n in ("pelvis", "belly", "hipL", "hipR") + UPPER:
            j[n][2] -= 1.85 * brake
        for kn_k in ("knL", "knR"):
            j[kn_k][1] += 1.40 * brake
            j[kn_k][2] -= 0.85 * brake
    stalk_lean = 3.5 * guard * (1.0 - run_k) if (not is_back and guard > 0.0) else 0.0
    lean = max(-10.0, min(12.0, sm * 0.05)) + 9.0 * run_k + stalk_lean + (-4.0 if is_back else 0.0) - 4.2 * brake
    if abs(lean) > 0.2:
        _pitch_about(j, UPPER, j["pelvis"], math.radians(lean))
    # WRC21.1: Weight-class lateral torso banking into turns at speed (smooth speed ramp)
    spd_bank_k = max(0.0, min(1.0, (speed - 14.0) / 60.0))
    bank_deg = max(-8.0, min(8.0, -yr_s * 2.8 * spd_bank_k * style.get(rig.legend, "bank_gain")))
    if abs(bank_deg) > 0.2:
        _roll_about(j, UPPER, j["pelvis"], math.radians(bank_deg))
    if human:
        limp = (0.72, 1.0) if hurt > 0.0 and sell_zone in ("leg", "legs") else (1.0, 1.0)
        w_h = style.get(rig.legend, "walk_w") * rig.height * 0.92
        j, g_feet = G.walk(rig, st, j, facing, st.g_u, g_amp, 5.0 * guard + 6.0 * hurt, g_path, g_turn, w_h,
                           _base_feet(rig)[1], g_fresh, limp)
        return ("backpedal" if is_back else "walk"), j, g_feet
    # WRC21.1: Smooth diagonal blend with sidestep in the transitional 0.80..1.45 lateral band
    base_w = style.get(rig.legend, "walk_w")
    eff_w = (base_w + 0.042 * guard * (1.0 - run_k)) * rig.height * (1.0 - 0.3 * run_k)
    diag_mf = None
    if not running and 0.03 < sb < 0.96 and run_k < 0.25:
        ph_s = (st.s_lat / SIDESTEP_IN) % 1.0
        j_side, f_side = sidestep(rig, ph_s, guard=guard, t=st.t, dir_sign=(1.0 if lat >= 0.0 else -1.0))
        bw = sb * (1.0 - run_k * 4.0)
        j = blend_pose_hierarchy(j, j_side, bw)
        mf_w = set_width(rig.model_feet(j), eff_w)
        diag_mf = {
            s__: (
                np.asarray(mf_w[s__][0], float) * (1.0 - bw) + np.asarray(f_side[s__][0], float) * bw,
                np.asarray(mf_w[s__][1], float) * (1.0 - bw) + np.asarray(f_side[s__][1], float) * bw,
            )
            for s__ in ("L", "R")
        }
    mode = "backpedal" if is_back else ("run" if run_k > 0.5 else "walk")
    stride_lock = (amp * stride) + (1.0 - amp * stride) * run_k
    return mode, j, lock_feet(st, rig, j, facing, "run" if run_k > 0.5 else "walk",
                              None if diag_mf is not None else eff_w,
                              stride_lock, mf=diag_mf, is_back=is_back,
                              foot_roll=(not running and run_k < 0.25 and diag_mf is None))


LOCO_MODES = ("walk", "backpedal", "run", "sidestep")


def _seed_start(st) -> bool:
    """True on the first frame of moving off from a standing pose: the feet on the mat are then
    pinned where they actually are, not where the gait cycle would have put them (that difference,
    up to 20 in, was cross-faded in as a slide of the planted foot)."""
    if st.mode in LOCO_MODES:
        return False
    if st.__dict__.get("seed_t") == st.t:
        return True
    st.seed_t = st.t
    st.__dict__.pop("locks", None)
    st.__dict__.pop("release", None)
    st.lock_seed = True
    return True


def _gait_table(rig):
    tab = rig.__dict__.get("_gait_tab")
    if tab is None:
        from render3d import poses as P
        tab = []
        for i in range(32):
            mf = rig.model_feet(P.walk(i / 32.0))
            tab.append((i / 32.0, float(mf["L"][0][1] - mf["R"][0][1]), float(mf["L"][0][2]), float(mf["R"][0][2])))
        rig.__dict__["_gait_tab"] = tab
    return tab


CONTACT_IN = 0.85                # a walk-cycle foot within this of the lower foot is on the ground
CONTACT_IN_RUN = 2.6             # WRC6.1: the run's foot is pinned from touchdown (it then drops onto the
                                 # mat vertically); 0.85 pinned only mid-stance, so it skidded in
AIRBORNE_IN = 1.4                # the lower foot this far above the gait's floor: both feet are off the mat
AIRBORNE_IN_RUN = 3.4            # WRC6.1: the run's landing foot is pinned from 3.4 in up and drops onto its spot
RELEASE_DUR = 0.08
LOCK_TURN_RELEASE_RAD = math.radians(40.0)


REMEMBER_GROUND_MAX_IN = 3.0   # WRC6.4: a lying body's big grounding offset is not carried into fades
RELOCK_FREE_IN = 2.0        # WRC6.4: a released boot this far off the cycle's spot steps over first
STEP_LIFT_IN = 3.5          # WRC6.4: and lifts this high (in) at mid-step



def _release_dur(gap_in: float) -> float:
    """WRC6.4: a short catch-up keeps the quick 0.08 s release; a long one takes a real step's time."""
    return RELEASE_DUR if gap_in <= 4.0 else min(0.2, RELEASE_DUR + 0.006 * gap_in)


def lock_feet(st: State, rig, joints: dict, facing: float, gait: str = "walk", width: float | None = None,
              stride: float = 1.0, mf: dict | None = None, contact: dict | None = None,
              is_back: bool = False, foot_roll: bool = True):
    """Foot locking for the walk cycle: a foot on the ground stays pinned where it landed (leg IK
    absorbs the cycle's uneven sweep); when it lifts, turns sharply, or nears model leg reach it
    eases cleanly back onto the cycle's path without dragging."""
    foot = st.last_foot
    t = st.t
    R, f = _rot(facing), np.asarray(foot, float)
    Rt = R.T
    given = contact
    if mf is None:
        mf = rig.model_feet(joints)
    else:
        mf = {s_: (np.asarray(v[0], float), np.asarray(v[1], float)) for s_, v in mf.items()}
    seed = st.__dict__.pop("lock_seed", False) and st.__dict__.get("last_feet_world")
    if width is not None:
        mf = set_width(mf, width)                 # each foot under its own hip, not on a tightrope
    if abs(stride - 1.0) > 1e-3:
        # shorter steps: each foot's reach ahead of / behind the hips scales (the cycle length scales
        # the same way in locomotion, so the foot on the mat stays put)
        py = float(joints["pelvis"][1]) * rig._hip_s
        mf = {s_: (np.array((v[0][0], py + (v[0][1] - py) * stride, v[0][2])),
                   np.array((v[1][0], py + (v[0][1] - py) * stride + (v[1][1] - v[0][1]), v[1][2])))
              for s_, v in mf.items()}
    # a run has moments with both feet in the air: then nothing is planted
    zmin = min(mf["L"][0][2], mf["R"][0][2])
    floor_z = getattr(rig, "gait_floor", {}).get(gait, zmin)
    airborne = zmin > floor_z + (AIRBORNE_IN_RUN if gait == "run" else AIRBORNE_IN) and given is None
    locks = st.__dict__.setdefault("locks", {})
    lock_meta = st.__dict__.setdefault("lock_meta", {})
    rel = st.__dict__.setdefault("release", {})
    # Clear stale locks smoothly when locomotion gait switches (e.g. backpedal <-> sidestep <-> walk)
    lock_tag = f"{gait}:{'given' if given is not None else 'auto'}"
    if st.__dict__.get("lock_tag") != lock_tag:
        st.lock_tag = lock_tag
        for s_ in list(locks):
            rel[s_] = (locks.pop(s_), t)
            lock_meta.pop(s_, None)
    # Model-scaled horizontal reach budget so short-legged rigs (e.g. owen) release cleanly right before IK saturates
    leg_info = getattr(rig, "_legs", None)
    arm_sc = getattr(rig, "_arm_scale", 1.0)
    max_hip_xy = (0.64 * (leg_info["L"]["l1"] + leg_info["L"]["l2"]) * arm_sc) if leg_info else (0.28 * rig.height)
    max_cycle_err = 0.25 * rig.height
    pelvis_w = R @ (np.asarray(joints["pelvis"], float) * getattr(rig, "_hip_s", 1.0)) + f
    fwd_xy = R[:2, 1]
    feet = {}
    for s_ in ("L", "R"):
        wa, wt = R @ mf[s_][0] + f, R @ mf[s_][1] + f
        c_in = CONTACT_IN_RUN if gait == "run" else CONTACT_IN
        in_contact = ((mf[s_][0][2] <= zmin + c_in) and not airborne) if given is None else bool(given[s_])
        if in_contact and s_ in locks:
            la, _lt = locks[s_]
            hip_dist = float(vlen(la[:2] - pelvis_w[:2]))
            cyc_err = float(vlen(la[:2] - wa[:2]))
            turn_err = abs(_wrap(facing - lock_meta.get(s_, facing)))
            if s_ in st.__dict__.get("fade_pinned", ()):
                cyc_err = 0.0                 # WRC6.1: planted mid-fade where it was, off the cycle's spot,
                                              # it stays until it lifts (releasing it popped it onto the cycle)
            if hip_dist > max_hip_xy or cyc_err > max_cycle_err or turn_err > LOCK_TURN_RELEASE_RAD:
                in_contact = False
        if in_contact and s_ not in locks and s_ in rel:
            (la0, _lt0), t0 = rel[s_]
            g0 = float(vlen(la0[:2] - wa[:2]))
            if (t - t0) < _release_dur(g0) and g0 > RELOCK_FREE_IN:
                in_contact = False            # WRC6.4: finish the catch-up step before it plants again
                                              # (re-locking at once on the cycle's spot popped the boot)
        if in_contact:
            if s_ not in locks:
                locks[s_] = (wa.copy(), wt.copy())
                lock_meta[s_] = facing
                if seed:
                    sa, sto = np.asarray(seed[s_][0], float), np.asarray(seed[s_][1], float)
                    if float(vlen(sa[:2] - wa[:2])) < 14.0:
                        locks[s_] = (np.array((sa[0], sa[1], wa[2])), np.array((sto[0], sto[1], wt[2])))
                rel.pop(s_, None)
            la, lt = locks[s_]
            # WRC21.1: Biomechanical heel-strike -> flat-plant -> ball push-off foot roll
            # Keeps XY pinned to the mat while rolling ankle/toe Z smoothly through stance.
            heel_lift = 0.0
            toe_lift = 0.0
            if foot_roll and given is None and gait == "walk":
                rel_y = float((la[:2] - pelvis_w[:2]) @ fwd_xy)
                if not is_back:
                    if rel_y < -5.5:
                        # Terminal-stance push-off (heel peels smoothly off mat once opposite foot takes load;
                        # full mid-stance -5.5..+5.5 in stays 100% flat & grounded!)
                        heel_lift = min(FOOT_ROLL_HEEL_MAX_IN, (-rel_y - 5.5) * 0.16)
                        toe_lift = 0.45 * heel_lift
                    elif rel_y > 5.5:
                        # Forward heel-strike touchdown (toe lowers smoothly onto canvas)
                        toe_lift = min(FOOT_ROLL_TOE_MAX_IN, (rel_y - 5.5) * 0.13)
                elif rel_y > 4.5:
                    # Backpedal ball-of-foot push-off off front foot
                    heel_lift = min(0.75, (rel_y - 4.5) * 0.14)
                    toe_lift = 0.45 * heel_lift
            an = np.array((la[0], la[1], wa[2] + heel_lift))
            to = np.array((lt[0], lt[1], wt[2] + toe_lift))
        else:
            if s_ in locks:
                rel[s_] = (locks.pop(s_), t)
                lock_meta.pop(s_, None)
            st.__dict__.get("fade_pinned", set()).discard(s_)
            an, to = wa, wt
            if s_ in rel:
                (la, lt), t0 = rel[s_]
                k = (t - t0) / _release_dur(float(vlen(la[:2] - wa[:2])))
                if k >= 1.0:
                    rel.pop(s_)
                else:
                    sm = k * k * (3.0 - 2.0 * k)
                    an = np.array((la[0], la[1], wa[2])) + (wa - np.array((la[0], la[1], wa[2]))) * sm
                    to = np.array((lt[0], lt[1], wt[2])) + (wt - np.array((lt[0], lt[1], wt[2]))) * sm
                    # WRC6.4: a boot carried a real distance steps there (lifted), it doesn't skid
                    gap = float(vlen(la[:2] - wa[:2]))
                    if gap > RELOCK_FREE_IN:
                        lift = STEP_LIFT_IN * min(1.0, gap / 8.0) * math.sin(math.pi * k)
                        an = an + np.array((0.0, 0.0, lift))
                        to = to + np.array((0.0, 0.0, lift))
        feet[s_] = (Rt @ (an - f), Rt @ (to - f))
    return feet


def set_width(feet: dict, width: float, toe_out_deg: float | None = None) -> dict:
    """Feet {"L"/"R": (ankle, toe, ...)} moved apart / together to `width` (ankle to ankle, inches),
    keeping their centre, stagger and height; with toe_out_deg the feet point that far outward."""
    aL, tL = np.array(feet["L"][0], float), np.array(feet["L"][1], float)
    aR, tR = np.array(feet["R"][0], float), np.array(feet["R"][1], float)
    d = (width - (aR[0] - aL[0])) * 0.5
    aL[0] -= d
    tL[0] -= d
    aR[0] += d
    tR[0] += d
    if toe_out_deg is not None:
        a = math.radians(toe_out_deg)
        for an, to, sg in ((aL, tL, -1.0), (aR, tR, 1.0)):
            v = to - an
            ln = math.hypot(v[0], v[1])
            to[0], to[1] = an[0] + sg * math.sin(a) * ln, an[1] + math.cos(a) * ln
    out = dict(feet)
    out["L"] = (aL, tL) + tuple(feet["L"][2:])
    out["R"] = (aR, tR) + tuple(feet["R"][2:])
    return out


def stance_width(rig) -> float:
    from render3d import style
    return style.get(rig.legend, "stance_w") * rig.height


def _base_feet(rig):
    bf = rig.__dict__.get("_stance_feet")
    if bf is None:
        from render3d import style
        base = rig.clip_joints("stance", 0.0, True)
        feet = set_width(rig.model_feet(base), stance_width(rig), style.get(rig.legend, "toe_out"))
        bf = rig.__dict__["_stance_feet"] = (base, feet)
    return bf


def sidestep(rig, ph: float, guard: float = 0.0, t: float = 0.0, dir_sign: float = 1.0):
    """Crouched athletic pro-wrestling circling shuffle: lead foot steps out cleanly, trail foot
    closes without crossing, torso stays coiled and squared toward the opponent while hands &
    shoulders actively bob and sway ready to lock up or strike."""
    base, bfeet = _base_feet(rig)
    q = min(6.5, SIDESTEP_IN / 4.0)
    feet = {}
    for side, off in (("R", 0.0), ("L", 0.5)):
        p = (ph + off) % 1.0
        if p < 0.5:                                         # swing: -q -> +q, lifted cleanly
            sw = p / 0.5
            sm = sw * sw * (3.0 - 2.0 * sw)
            dx, dz = -q + 2.0 * q * sm, STEP_LIFT * math.sin(math.pi * sw)
        else:                                               # planted: +q -> -q with the body, roll onto ball near push-off
            pl = (p - 0.5) / 0.5
            dx = q - 2.0 * q * pl
            dz = 0.0
            an, to = bfeet[side]
            heel_up = 0.75 * max(0.0, (pl - 0.60) / 0.40)   # WRC21.1: athletic ball push-off on trailing circle step
            feet[side] = (an + (dx, 0.0, heel_up), to + (dx, 0.0, 0.0))
            continue
        an, to = bfeet[side]
        feet[side] = (an + (dx, 0.0, dz), to + (dx, 0.0, dz))
    j = {k: list(v) for k, v in base.items()}
    s2 = math.sin(2.0 * math.pi * ph)
    c2 = abs(math.cos(2.0 * math.pi * ph))
    bob = 0.85 * abs(s2) + 0.6
    # Shift pelvis & torso smoothly over whichever foot is currently planted (ph < 0.5 -> L planted, >= 0.5 -> R planted)
    weight_x = -0.85 * math.sin(2.0 * math.pi * ph)
    for n in ("pelvis", "belly", "hipL", "hipR"):
        j[n][0] += weight_x
        j[n][2] -= bob
    for n in ("chest", "neck", "head", "shL", "shR", "elL", "elR", "haL", "haR"):
        j[n][0] += weight_x * 0.72
        j[n][2] -= bob
    for kn_k in ("knL", "knR"):
        j[kn_k][0] += weight_x * 0.40
        j[kn_k][1] += 1.4
        j[kn_k][2] -= 0.6
    # Live counter-balanced circling arms (length-preserving!)
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        sh, el, ha = j["sh" + side], j["el" + side], j["ha" + side]
        l1 = math.dist(sh, el) or 1.0
        l2 = math.dist(el, ha) or 1.0
        dy_arm = -sgn * 0.9 * s2
        dz_arm = 0.8 * c2 + (0.7 if guard > 0.2 else 0.0)
        sh[1] += sgn * 0.45 * s2
        el_n = [el[0], el[1] + 0.6 + dy_arm, el[2] + 0.45 * dz_arm]
        d1 = math.dist(sh, el_n) or 1.0
        el_n = [sh[i] + (el_n[i] - sh[i]) * l1 / d1 for i in range(3)]
        ha_n = [ha[0], ha[1] + 0.9 + dy_arm, ha[2] + dz_arm]
        d2 = math.dist(el_n, ha_n) or 1.0
        j["el" + side] = el_n
        j["ha" + side] = [el_n[i] + (ha_n[i] - el_n[i]) * l2 / d2 for i in range(3)]
    return j, feet


# ---- Phase 4: planted feet in the stance ---------------------------------------------------------------
def _foot_dir(an, to):
    d = np.asarray(to, float)[:2] - np.asarray(an, float)[:2]
    return math.atan2(d[1], d[0])


def plant_feet(st: State, rig, joints: dict, foot, facing: float, t: float, step_dur: float | None = None,
               trigger_in: float = STEP_TRIGGER_IN, width: float | None = None, lift: float = STEP_LIFT) -> dict:
    """Model foot targets that keep the stance feet planted in the world; a foot that falls too far
    behind where the pose wants it takes a quick lifted step to catch up (one foot at a time)."""
    if step_dur is None:
        from render3d import style as _style
        step_dur = float(_style.get(rig.legend, "step_dur"))
    R, f = _rot(facing), np.asarray(foot, float)
    Rt = R.T
    mf = rig.model_feet(joints)
    if width is not None:
        from render3d import style
        mf = set_width(mf, width, style.get(rig.legend, "toe_out"))
    want = {s_: (R @ mf[s_][0] + f, R @ mf[s_][1] + f) for s_ in ("L", "R")}
    last = st.__dict__.get("last_feet_world")
    for s_ in ("L", "R"):
        if s_ not in st.planted:
            # coming out of a walk / a move: the feet start where they are and STEP into the stance
            st.planted[s_] = (np.asarray(last[s_][0], float), np.asarray(last[s_][1], float)) if last else want[s_]
    if st.step is not None and (t - st.step[3]) / step_dur >= 1.0:
        st.planted[st.step[0]] = want[st.step[0]]
        st.step = None
    if st.step is None:
        worst, side = 1.0, None
        for s_ in ("L", "R"):
            pa, pt = st.planted[s_]
            wa, wt = want[s_]
            e = float(vlen(pa[:2] - wa[:2]))
            ang = abs(_wrap(_foot_dir(pa, pt) - _foot_dir(wa, wt)))
            score = max(e / trigger_in, ang / STEP_TRIGGER_RAD)
            if score > worst:
                worst, side = score, s_
        if side is not None:
            pa, pt = st.planted[side]
            st.step = (side, pa.copy(), pt.copy(), t)
    feet = {}
    for s_ in ("L", "R"):
        if st.step is not None and st.step[0] == s_:
            _, a0, t0_, s0 = st.step
            k = max(0.0, min(1.0, (t - s0) / step_dur))
            sm = k * k * (3.0 - 2.0 * k)
            wa, wt = want[s_]
            # a long step lifts higher (a 25 in step back to the stance cleared the mat by under an inch)
            reach = float(vlen((wa - a0)[:2]))
            lift_k = max(lift, min(STEP_LIFT_LONG_MAX, STEP_LIFT_PER_IN * reach))
            up = np.array((0.0, 0.0, lift_k * math.sin(math.pi * k)))
            an, to = a0 + (wa - a0) * sm + up, t0_ + (wt - t0_) * sm + up
        else:
            an, to = st.planted[s_]
        feet[s_] = (Rt @ (an - f), Rt @ (to - f))
    return feet


# ---- Phase 3: cross-fade ------------------------------------------------------------------------------
FADE_CARRY_FREE_IN = 3.0      # root travel during a fade that the old pose does not follow (inches)
def crossfade(st: State, mode: str, joints: dict, foot, facing: float, t: float) -> dict:
    world = to_world(joints, foot, facing)
    if st.mode and mode != st.mode and st.last_world is not None:
        st.fade_from = st.last_world
        hips = st.__dict__.get("last_hips")
        if mode == "ring:cross" and hips is not None:
            # WRC45: this one is not grounded, so it sets off with his hips as high as they were drawn (they fell
            # 5 in in a frame). hips: (their height, and a, b: model hips = a + b * figure pelvis, over his place)
            z, a, b = hips
            base = float(foot[2])
            up = np.array((0.0, 0.0, base + (z - base - a) / b - float(st.last_world["pelvis"][2])))
            st.fade_from = {n: np.asarray(p, float) + up for n, p in st.last_world.items()}
            gdz = st.__dict__.get("last_gdz", 0.0)
            up = np.array((0.0, 0.0, gdz))
            if abs(gdz) >= REMEMBER_GROUND_MAX_IN and st.__dict__.get("last_feet_world"):
                st.last_feet_world = {s_: (a + up, b + up) for s_, (a, b) in st.last_feet_world.items()}
        st.fade_t0 = t
        st.fade_dur = st.__dict__.get("fade_own", FADE).get(mode, FADE.get(mode, FADE_DEFAULT))
        st.fade_root = np.asarray(foot, float).copy()
        st.fade_face = facing
    if st.fade_from is not None and mode == "ring:rope_brace" and facing != st.fade_face:
        # WRC36: he spins half round on the ropes in a few frames: the pose he arrived in turns with him
        # (held as it was, the blend threw a hand round his body)
        d, o = _wrap(facing - st.fade_face), np.asarray(foot, float)
        c, s = math.cos(d), math.sin(d)
        T = np.array(((c, -s, 0.0), (s, c, 0.0), (0.0, 0.0, 1.0)))
        st.fade_from = {n: T @ (np.asarray(p, float) - o) + o for n, p in st.fade_from.items()}
        st.fade_face = facing
    st.mode = mode
    out = world
    # The pose being faded from travels with the body. Held in world space it stayed where the change
    # began, so a man whipped into a run (root moving 6 in a tick) trailed up to 41 in behind himself.
    # A root that is barely moving keeps the world-space blend (planted feet stay put).
    if st.fade_from is not None and st.__dict__.get("fade_root") is not None:
        root = np.asarray(foot, float)
        move = root - st.fade_root
        dist = float(vlen(move))
        if dist > FADE_CARRY_FREE_IN:
            carry = move * ((dist - FADE_CARRY_FREE_IN) / dist)
            st.fade_from = {n: p + carry for n, p in st.fade_from.items()}
            st.fade_root = st.fade_root + carry
    if st.fade_from is not None:
        k = (t - st.fade_t0) / max(1e-3, st.fade_dur)
        if k >= 1.0:
            st.fade_from = None
        else:
            sm = k * k * (3.0 - 2.0 * k)
            out = blend_pose_hierarchy(st.fade_from, world, sm, as_array=True)
    st.last_world = out
    return to_figure(out, foot, facing) if out is not world else joints


STEP_LIFT_PER_IN = 0.18     # a catch-up step lifts this much per inch it travels ...
STEP_LIFT_LONG_MAX = 4.5    # ... up to this (in)
HAND_SPEED_IN = 480.0        # WRC26: fastest a sold hand travels in a blend (in/s); a hit threw it 20 in in a frame
HAND_FADE_MAX_S = 0.16
HAND_HOP_IN = 4.0            # WRC25.3: root moved this far in the frame of a change: hands fade from the world spot
FADE_STEP_FREE_IN = 2.0      # a boot moved less than this in a cross-fade may shuffle on the mat
FADE_STEP_LOW_IN = 6.0       # ankle height (in) under which a boot counts as on the mat


def fade_feet(st: State, rig, joints: dict, feet, foot, facing: float, t: float):
    """During a cross-fade the feet blend too: from where the model's feet were when the change
    started to wherever the new animation (or its foot targets) puts them."""
    R, f = _rot(facing), np.asarray(foot, float)
    if st.__dict__.get("feet_fade_t0") != st.fade_t0 and st.fade_from is not None:
        st.feet_fade_t0 = st.fade_t0
        st.feet_from = st.__dict__.get("last_feet_world")
        st.fade_pinned = set()
    out = feet
    if st.fade_from is not None and st.__dict__.get("feet_from") is not None:
        k = (t - st.fade_t0) / max(1e-3, st.fade_dur)
        if k < 1.0:
            sm = k * k * (3.0 - 2.0 * k)
            new = feet if feet is not None else rig.model_feet(joints)
            Rt = R.T
            out = {}
            if feet is not None and st.__dict__.get("r_t") == t:
                return feet                           # WRC36: a run brings its boots along from where they are
            if feet is not None and st.__dict__.get("g_t") == t:
                # WRC35: a stride sets off from where his boots are by itself; only their height blends
                for s_ in ("L", "R"):
                    fa, ft = st.feet_from[s_]
                    na, nt = R @ np.asarray(feet[s_][0], float) + f, R @ np.asarray(feet[s_][1], float) + f
                    if s_ in st.__dict__.get("g_far", ()):
                        na, nt = fa + (na - fa) * sm, ft + (nt - ft) * sm
                    na[2], nt[2] = fa[2] + (na[2] - fa[2]) * sm, ft[2] + (nt[2] - ft[2]) * sm
                    out[s_] = (Rt @ (na - f), Rt @ (nt - f)) + tuple(feet[s_][2:])
                return out
            gait = st.mode in ("walk", "run", "backpedal", "sidestep")
            locks = st.__dict__.get("locks", {}) if gait else {}
            pinned = st.__dict__.setdefault("fade_pinned", set())
            sm0, first = sm, "L" if st.feet_from["L"][0][2] >= st.feet_from["R"][0][2] else "R"
            for s_ in ("L", "R"):
                if st.mode == "ring:cross":           # WRC45: one boot, then the other (both left the floor together)
                    k_ = max(0.0, min(1.0, 2.0 * k - (0.0 if s_ == first else 1.0)))
                    sm = k_ * k_ * (3.0 - 2.0 * k_)
                else:
                    sm = sm0
                fa, ft = st.feet_from[s_]
                na, nt = R @ np.asarray(new[s_][0], float) + f, R @ np.asarray(new[s_][1], float) + f
                ba, bt = fa + (na - fa) * sm, ft + (nt - ft) * sm
                if s_ in locks:
                    # WRC6.1: a boot that plants during a fade plants where it is, then stays there
                    # (the blend dragged it from the old pose's spot onto the gait's lock spot)
                    la, lt = locks[s_]
                    if s_ not in pinned:
                        pinned.add(s_)
                        locks[s_] = (np.array((ba[0], ba[1], la[2])), np.array((bt[0], bt[1], lt[2])))
                    la, lt = locks[s_]
                    # WRC25.3: it comes down to the mat over the blend (a boot raised in a leg drop fell
                    # 22 in in one frame and hopped the body)
                    ba, bt = np.array((la[0], la[1], ba[2])), np.array((lt[0], lt[1], bt[2]))
                elif gait:
                    pinned.discard(s_)                # it lifted: its next plant re-anchors where it lands
                    # a boot leaving the old pose's spot for the gait's lifts clear of the mat on the way
                    travel = float(vlen((na - fa)[:2]))
                    up = min(4.0, 0.5 * travel) * math.sin(math.pi * sm)
                    ba, bt = ba + np.array((0.0, 0.0, up)), bt + np.array((0.0, 0.0, up))
                else:
                    # leg-realism pass: into a standing pose too, a boot that has to go somewhere steps
                    # there (lifted) instead of skating along the mat (a walk stopping dragged the
                    # trailing boot up to 22 in); one already off the mat just blends
                    travel = float(vlen((na - fa)[:2]))
                    on_mat = fa[2] - f[2] < FADE_STEP_LOW_IN and na[2] - f[2] < FADE_STEP_LOW_IN
                    if on_mat and travel > FADE_STEP_FREE_IN:
                        up = min(4.0, 0.5 * (travel - FADE_STEP_FREE_IN)) * math.sin(math.pi * sm)
                        ba, bt = ba + np.array((0.0, 0.0, up)), bt + np.array((0.0, 0.0, up))
                out[s_] = (Rt @ (ba - f), Rt @ (bt - f))
    return out


def remember_feet(st: State, rig, foot, facing: float, skin=None) -> None:
    if skin is not None:
        from render3d.rope_cross import _hip_of
        st.last_hips = (float(rig.bone_world("Hips", skin, np.eye(4))[2]) + float(foot[2]), *_hip_of(rig, None))
    # WRC6.4: where the boots and hands really were, after grounding (the model's feet are taken before
    # it; a fade starting from them began up to 3.5 in off and the grounding then hopped the body)
    gdz = float(getattr(rig, "last_ground_dz", 0.0))
    st.last_gdz = gdz
    gz = np.array((0.0, 0.0, gdz if abs(gdz) < REMEMBER_GROUND_MAX_IN else 0.0))   # standing offsets only
    lf = getattr(rig, "last_feet", None)
    if lf is not None:
        R, f = _rot(facing), np.asarray(foot, float) + gz
        st.last_feet_world = {s_: (R @ a + f, R @ b + f) for s_, (a, b) in lf.items()}
    lh = getattr(rig, "last_hands", None)
    if lh is not None:
        R, f = _rot(facing), np.asarray(foot, float) + gz
        st.last_hands_world = {s_: R @ p + f for s_, p in lh.items()}
        st.last_hands_fig = {s_: np.asarray(p, float).copy() for s_, p in lh.items()}


def fade_hands(st: State, rig, joints: dict, hands, foot, facing: float, t: float):
    out = _fade_hands(st, rig, joints, hands, foot, facing, t)
    # WRC6.4: remember whether the arms were last solved by IK (a fade's own output counts), so an
    # IK -> FK hand-over is faded too (the model's FK hands sit up to 5 in off the figure's)
    st.had_hand_ik = out is not None
    return out


def _fade_hands(st: State, rig, joints: dict, hands, foot, facing: float, t: float):
    """During a cross-fade involving an IK hand state (strike, block), blend hand targets
    smoothly in figure space along an arc that respects shoulder clearance, so arms never pop,
    collapse through the chest, or reach backward to stale world coordinates.

    For pure FK-to-FK locomotion/idle transitions (neither previous nor current state uses hand IK),
    returns None so hierarchical FK crossfade owns the arms cleanly without IK/FK switching pops.
    """
    poles = {s_: h[1] for s_, h in (hands or {}).items()
             if isinstance(h, tuple) and len(h) == 2 and not isinstance(h[0], (int, float, np.floating)) and h[1] is not None}
    last_poles, st.last_poles = st.__dict__.get("last_poles") or {}, poles
    has_ik = hands is not None
    prev_ik = bool(st.__dict__.get("had_hand_ik", False))
    if st.__dict__.get("hands_fade_t0") != st.fade_t0 and st.fade_from is not None:
        st.hands_fade_t0 = st.fade_t0
        # WRC32: paired moves too: the hands travel to their grip over the blend (they jumped up to 15 in)
        st.hands_fade_active = has_ik or prev_ik
        st.hands_from_fig = st.__dict__.get("last_hands_fig")
        st.poles_from = last_poles
        lhw = st.__dict__.get("last_hands_world")
        if lhw is not None and (str(st.mode).startswith(("tie", "mv-")) or st.mode == "whip" or st.__dict__.get("hop_in", 0.0) > HAND_HOP_IN):
            # (WRC25.3: and wherever a paired hold ends and he is drawn from his own spot again)
            # WRC6.4: the lock-up solver re-places the body (up to 6 in): reach from where the hands
            # really were in the world, not from the old body's figure frame
            Rt, f0 = _rot(facing).T, np.asarray(foot, float)
            st.hands_from_fig = {s_: Rt @ (np.asarray(v, float) - f0) for s_, v in lhw.items()}
    if not st.__dict__.get("hands_fade_active", False):
        return hands
    if st.__dict__.get("hands_from_fig") is None:
        return hands
    dur = st.fade_dur
    if str(st.mode) in ("hit", "body_hit"):
        # the body flinches at once; the hands need the time an arm needs
        if st.__dict__.get("hands_dur_t0") != st.fade_t0:
            tg = hands or {}
            mh = rig.model_hands(joints)
            far = 0.0
            for s_, p0_ in st.hands_from_fig.items():
                h_ = tg.get(s_)
                h_ = h_[0] if isinstance(h_, tuple) and len(h_) == 2 and not isinstance(h_[0], (int, float, np.floating)) else h_
                far = max(far, float(vlen(np.asarray(mh[s_] if h_ is None else h_, float) - np.asarray(p0_, float))))
            st.hands_dur_t0, st.hands_dur = st.fade_t0, min(HAND_FADE_MAX_S, 1.5 * far / HAND_SPEED_IN)
        dur = max(dur, st.hands_dur)
    elif st.fade_from is None:
        return hands
    k = (t - st.fade_t0) / max(1e-3, dur)
    if k >= 1.0:
        st.hands_fade_active = False
        return hands
    sm = k * k * (3.0 - 2.0 * k)
    model_h = None
    out = {}
    for s_ in ("L", "R"):
        prev_f = st.hands_from_fig.get(s_)
        if prev_f is None:
            if hands is not None and s_ in hands:
                out[s_] = hands[s_]
            continue
        pole = None
        if hands is not None and s_ in hands and hands[s_] is not None:
            hval = hands[s_]
            if isinstance(hval, tuple) and len(hval) == 2 and not isinstance(hval[0], (int, float, np.floating)):
                tgt_fig, pole = np.asarray(hval[0], float), hval[1]
            else:
                tgt_fig = np.asarray(hval, float)
        else:
            if model_h is None:
                model_h = rig.model_hands(joints)
            tgt_fig = model_h[s_]
        # Spherically blend shoulder -> wrist direction so the wrist arcs around the torso
        # instead of cutting straight through the shoulder/ribcage (prevents <10 deg elbow collapse)
        sh_k = "sh" + s_
        if sh_k in joints:
            sh = np.asarray(joints[sh_k], float)
            v0, v1 = prev_f - sh, tgt_fig - sh
            l0, l1 = float(vlen(v0)), float(vlen(v1))
            if l0 > 1e-4 and l1 > 1e-4:
                fb = np.array((1.0 if s_ == "R" else -1.0, 0.3, -0.2))
                u = _slerp_dir(v0 / l0, v1 / l1, sm, fb)
                blended_fig = sh + u * (l0 + (l1 - l0) * sm)
            else:
                blended_fig = prev_f + (tgt_fig - prev_f) * sm
        else:
            blended_fig = prev_f + (tgt_fig - prev_f) * sm
        pole0 = (st.__dict__.get("poles_from") or {}).get(s_)
        if pole0 is not None and "el" + s_ in joints and sh_k in joints:
            # WRC24: the elbow's direction eases over with the hand (it switched in one frame)
            p1 = np.asarray(pole if pole is not None else np.asarray(joints["el" + s_], float) - np.asarray(joints[sh_k], float), float)
            p0 = np.asarray(pole0, float)
            n0, n1 = float(vlen(p0)), float(vlen(p1))
            if n0 > 1e-6 and n1 > 1e-6:
                pole = _slerp_dir(p0 / n0, p1 / n1, sm, np.array((1.0 if s_ == "R" else -1.0, 0.0, -0.5)))
        out[s_] = (blended_fig, pole) if pole is not None else blended_fig
    return out


HAIR_OMEGA = 11.0                # rad/s
HAIR_ZETA = 0.4                  # a little bounce
HAIR_MAX_IN = 2.5


TASSEL = (13.0, 0.22, 0.30, 2.2)  # omega, zeta, acceleration gain, max inches: lighter and looser than hair


def hair_spring(st: State, head_world, dt: float, ch: str = "hair", params=None):
    """World offset for hanging hair: a damped spring driven by the head's acceleration, so the
    hair lags when the head snaps, swings through and settles."""
    om, ze, gain, mx = params or (HAIR_OMEGA, HAIR_ZETA, 0.16, HAIR_MAX_IN)
    h = np.asarray(head_world, float)
    d = st.__dict__.setdefault("springs", {})
    sp = d.get(ch)
    if sp is None or dt <= 1e-5:
        d[ch] = {"o": np.zeros(3), "v": np.zeros(3), "hv": np.zeros(3), "hp": h}
        return d[ch]["o"]
    hv = (h - sp["hp"]) / dt
    if float(vlen(hv)) > 900.0:          # teleport
        hv = sp["hv"]
    acc = (hv - sp["hv"]) / dt
    sp["hp"], sp["hv"] = h, hv
    o, v = sp["o"], sp["v"]
    for _ in range(2):
        hdt = dt * 0.5
        a = -om * om * o - 2.0 * ze * om * v - acc * gain
        v = v + a * hdt
        o = o + v * hdt
    n = float(vlen(o))
    if n > mx:
        o = o * (mx / n)
        v = v * 0.5
    sp["o"], sp["v"] = o, v
    return o
