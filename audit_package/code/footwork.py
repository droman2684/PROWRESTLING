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

FADE_DEFAULT = 0.14
FADE = {"punch": 0.05, "kick": 0.05, "hit": 0.05, "body_hit": 0.05, "fall": 0.07, "getup": 0.1}
TURN_TAU = 0.075                 # seconds: facing spring time constant
SIDESTEP_IN = 22.0               # body travel per full side-step cycle (both feet)
STEP_DUR = 0.17                  # seconds for a catch-up step
STEP_LIFT = 2.2                  # inches
STEP_TRIGGER_IN = 4.0            # a planted foot this far from where the pose wants it -> step
STEP_TRIGGER_RAD = math.radians(28.0)
MOVE_EPS = 6.0                   # inches / second: slower than this counts as standing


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
        if np.linalg.norm(v) > 600.0:            # teleport (move end, ring entry): ignore
            v = np.zeros(2)
        st.vel += (v - st.vel) * min(1.0, dt / 0.08)
    st.last_foot = f


WALK_SPEED_IN = 47.0             # sim_style.SIM3D_WALK_SPEED in inches / second
LEG_JOINTS = ("hipL", "hipR", "knL", "knR", "anL", "anR", "toL", "toR")
GUARD_JOINTS = ("shL", "shR", "elL", "elR", "haL", "haR", "head")


RUN_FROM_IN, RUN_FULL_IN = 62.0, 88.0     # inches / second: walk -> run blend


def locomotion(rig, st: State, facing: float, dt: float, walk_cycle_in: float, guard: float = 0.0,
               wear: float = 0.0, run_cycle_in: float = 0.0):
    """(mode, joints, feet) while walking: forward walk, backpedal or side-step, distance driven.

    The walk is the motion-capture cycle sampled continuously (not key frames), with:
      stride by speed   slow steps are short steps (blended toward the stance), cadence follows
      guard             near the opponent the hands stay up in the fighting stance (stalking him)
                        instead of swinging like a stroll
      hurt              worn down: the motion-capture hurt walk, heavier the more worn
      lean              tips into a speed-up, sits back into a stop
    feet: model foot targets (side-step, foot-locked walk)."""
    from render3d import poses as P
    from render3d.alive import UPPER, _pitch_about
    a = -(facing - math.pi / 2.0)
    c, s_ = math.cos(a), math.sin(a)
    vx, vy = st.vel
    lat, fwd = c * vx - s_ * vy, s_ * vx + c * vy           # figure frame: x right, y forward
    st.s_fwd += fwd * dt
    st.s_lat += lat * dt
    if abs(lat) > 1.25 * abs(fwd) and abs(lat) > MOVE_EPS:
        joints, feet = sidestep(rig, (st.s_lat / SIDESTEP_IN) % 1.0)
        return "sidestep", joints, feet
    speed = math.hypot(vx, vy)
    from render3d import style
    # stride: a shorter-striding wrestler takes smaller, quicker steps at the same speed (step length
    # and cycle length scale together, so the planted foot still doesn't skate)
    amp = max(0.45, min(1.05, speed / WALK_SPEED_IN))
    stride = style.get(rig.legend, "stride") if run_cycle_in is not None else 1.0
    run_k = max(0.0, min(1.0, (speed - RUN_FROM_IN) / (RUN_FULL_IN - RUN_FROM_IN)))
    walk_cyc = walk_cycle_in * amp * stride
    cyc = walk_cyc + (run_cycle_in - walk_cyc) * run_k if run_cycle_in else walk_cyc
    ph = st.__dict__.get("walk_ph", 0.0) + fwd * dt / cyc
    st.walk_ph = ph
    u = ph % 1.0
    walkj = P.walk(u)
    if wear > 0.45:
        walkj = P.hurt_walk(u, (wear - 0.45) / 0.55, st.t)
    base = _base_feet(rig)[0]
    j = {n: [base[n][i] + (walkj[n][i] - base[n][i]) * amp for i in range(3)] for n in walkj}
    if run_k > 0.0:
        # running: the motion-capture run (arms pumping) takes over with speed
        runj = P.run(u)
        j = {n: [j[n][i] + (runj[n][i] - j[n][i]) * run_k for i in range(3)] for n in j}
        guard = guard * (1.0 - run_k)
    if guard > 0.0:
        # hands up: arms (relative to the chest) and head held as in the fighting stance
        ch_w, ch_b = j["chest"], base["chest"]
        g = 0.8 * guard
        for n in GUARD_JOINTS:
            want = [ch_w[i] + (base[n][i] - ch_b[i]) for i in range(3)]
            j[n] = [j[n][i] + (want[i] - j[n][i]) * g for i in range(3)]
    # lean with the change of speed
    prev = st.__dict__.get("prev_fwd", fwd)
    acc = (fwd - prev) / max(1e-3, dt) if dt > 0 else 0.0
    st.prev_fwd = fwd
    sm = st.__dict__.get("acc_s", 0.0)
    sm += (acc - sm) * min(1.0, dt / 0.12)
    st.acc_s = sm
    lean = max(-10.0, min(12.0, sm * 0.05)) + 9.0 * run_k        # runners lean into it
    if abs(lean) > 0.2:
        _pitch_about(j, UPPER, j["pelvis"], math.radians(lean))
    mode = "backpedal" if fwd < -MOVE_EPS else ("run" if run_k > 0.5 else "walk")
    from render3d import style
    return mode, j, lock_feet(st, rig, j, facing, "run" if run_k > 0.5 else "walk",
                              style.get(rig.legend, "walk_w") * rig.height * (1.0 - 0.3 * run_k),
                              stride + (1.0 - stride) * run_k)


CONTACT_IN = 1.0                 # a walk-cycle foot within this of the lower foot is on the ground
AIRBORNE_IN = 1.4                # the lower foot this far above the gait's floor: both feet are off the mat
RELEASE_DUR = 0.07


def lock_feet(st: State, rig, joints: dict, facing: float, gait: str = "walk", width: float | None = None,
              stride: float = 1.0):
    """Foot locking for the walk cycle: a foot on the ground stays pinned where it landed (leg IK
    absorbs the cycle's uneven sweep); when it lifts it eases back onto the cycle's path."""
    foot = st.last_foot
    t = st.t
    R, f = _rot(facing), np.asarray(foot, float)
    Rt = R.T
    mf = rig.model_feet(joints)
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
    airborne = zmin > floor_z + AIRBORNE_IN
    locks = st.__dict__.setdefault("locks", {})
    rel = st.__dict__.setdefault("release", {})
    feet = {}
    for s_ in ("L", "R"):
        wa, wt = R @ mf[s_][0] + f, R @ mf[s_][1] + f
        contact = (mf[s_][0][2] <= zmin + CONTACT_IN) and not airborne
        if contact:
            if s_ not in locks:
                locks[s_] = (wa.copy(), wt.copy())
                rel.pop(s_, None)
            la, lt = locks[s_]
            # keep the cycle's height (heel-toe roll), pin the ground position
            an = np.array((la[0], la[1], wa[2]))
            to = np.array((lt[0], lt[1], wt[2]))
        else:
            if s_ in locks:
                rel[s_] = (locks.pop(s_), t)
            an, to = wa, wt
            if s_ in rel:
                (la, lt), t0 = rel[s_]
                k = (t - t0) / RELEASE_DUR
                if k >= 1.0:
                    rel.pop(s_)
                else:
                    sm = k * k * (3.0 - 2.0 * k)
                    an = np.array((la[0], la[1], wa[2])) + (wa - np.array((la[0], la[1], wa[2]))) * sm
                    to = np.array((lt[0], lt[1], wt[2])) + (wt - np.array((lt[0], lt[1], wt[2]))) * sm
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


def sidestep(rig, ph: float):
    """Side-step shuffle built from the stance: the body glides along x at a steady speed; each of
    the MODEL's feet is planted half the cycle (sliding back relative to the body at exactly the
    body's speed) and swings, lifted, the other half. Returns (joints, feet targets)."""
    base, bfeet = _base_feet(rig)
    q = SIDESTEP_IN / 4.0
    feet = {}
    for side, off in (("R", 0.0), ("L", 0.5)):
        p = (ph + off) % 1.0
        if p < 0.5:                                         # swing: -q -> +q, lifted
            sw = p / 0.5
            sm = sw * sw * (3.0 - 2.0 * sw)
            dx, dz = -q + 2.0 * q * sm, STEP_LIFT * math.sin(math.pi * sw)
        else:                                               # planted: +q -> -q with the body
            pl = (p - 0.5) / 0.5
            dx, dz = q - 2.0 * q * pl, 0.0
        an, to = bfeet[side]
        feet[side] = (an + (dx, 0.0, dz), to + (dx, 0.0, dz))
    j = {k: list(v) for k, v in base.items()}
    bob = 0.6 * abs(math.sin(2.0 * math.pi * ph))
    for n in ("pelvis", "belly", "hipL", "hipR", "chest", "neck", "head", "shL", "shR", "elL", "elR", "haL", "haR"):
        j[n][2] -= bob
    return j, feet


# ---- Phase 4: planted feet in the stance ---------------------------------------------------------------
def _foot_dir(an, to):
    d = np.asarray(to, float)[:2] - np.asarray(an, float)[:2]
    return math.atan2(d[1], d[0])


def plant_feet(st: State, rig, joints: dict, foot, facing: float, t: float, step_dur: float = STEP_DUR,
               trigger_in: float = STEP_TRIGGER_IN, width: float | None = None) -> dict:
    """Model foot targets that keep the stance feet planted in the world; a foot that falls too far
    behind where the pose wants it takes a quick lifted step to catch up (one foot at a time)."""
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
            e = float(np.linalg.norm(pa[:2] - wa[:2]))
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
            lift = np.array((0.0, 0.0, STEP_LIFT * math.sin(math.pi * k)))
            an, to = a0 + (wa - a0) * sm + lift, t0_ + (wt - t0_) * sm + lift
        else:
            an, to = st.planted[s_]
        feet[s_] = (Rt @ (an - f), Rt @ (to - f))
    return feet


# ---- Phase 3: cross-fade ------------------------------------------------------------------------------
def crossfade(st: State, mode: str, joints: dict, foot, facing: float, t: float) -> dict:
    world = to_world(joints, foot, facing)
    if st.mode and mode != st.mode and st.last_world is not None:
        st.fade_from = st.last_world
        st.fade_t0 = t
        st.fade_dur = FADE.get(mode, FADE_DEFAULT)
    st.mode = mode
    out = world
    if st.fade_from is not None:
        k = (t - st.fade_t0) / max(1e-3, st.fade_dur)
        if k >= 1.0:
            st.fade_from = None
        else:
            sm = k * k * (3.0 - 2.0 * k)
            out = {n: st.fade_from[n] + (world[n] - st.fade_from[n]) * sm for n in world if n in st.fade_from}
    st.last_world = out
    return to_figure(out, foot, facing) if out is not world else joints


def fade_feet(st: State, rig, joints: dict, feet, foot, facing: float, t: float):
    """During a cross-fade the feet blend too: from where the model's feet were when the change
    started to wherever the new animation (or its foot targets) puts them."""
    R, f = _rot(facing), np.asarray(foot, float)
    if st.__dict__.get("feet_fade_t0") != st.fade_t0 and st.fade_from is not None:
        st.feet_fade_t0 = st.fade_t0
        st.feet_from = st.__dict__.get("last_feet_world")
    out = feet
    if st.fade_from is not None and st.__dict__.get("feet_from") is not None:
        k = (t - st.fade_t0) / max(1e-3, st.fade_dur)
        if k < 1.0:
            sm = k * k * (3.0 - 2.0 * k)
            new = feet if feet is not None else rig.model_feet(joints)
            Rt = R.T
            out = {}
            for s_ in ("L", "R"):
                fa, ft = st.feet_from[s_]
                na, nt = R @ np.asarray(new[s_][0], float) + f, R @ np.asarray(new[s_][1], float) + f
                out[s_] = (Rt @ (fa + (na - fa) * sm - f), Rt @ (ft + (nt - ft) * sm - f))
    return out


def remember_feet(st: State, rig, foot, facing: float) -> None:
    lf = getattr(rig, "last_feet", None)
    if lf is not None:
        R, f = _rot(facing), np.asarray(foot, float)
        st.last_feet_world = {s_: (R @ a + f, R @ b + f) for s_, (a, b) in lf.items()}
    lh = getattr(rig, "last_hands", None)
    if lh is not None:
        R, f = _rot(facing), np.asarray(foot, float)
        st.last_hands_world = {s_: R @ p + f for s_, p in lh.items()}


def fade_hands(st: State, rig, joints: dict, hands, foot, facing: float, t: float):
    """During a cross-fade, blend hand IK targets smoothly in world space so arms never pop when
    entering or exiting a strike, block, or grapple."""
    R, f = _rot(facing), np.asarray(foot, float)
    if st.__dict__.get("hands_fade_t0") != st.fade_t0 and st.fade_from is not None:
        st.hands_fade_t0 = st.fade_t0
        st.hands_from = st.__dict__.get("last_hands_world")
    if st.fade_from is None or st.__dict__.get("hands_from") is None:
        return hands
    k = (t - st.fade_t0) / max(1e-3, st.fade_dur)
    if k >= 1.0:
        return hands
    sm = k * k * (3.0 - 2.0 * k)
    Rt = R.T
    model_h = None
    out = {}
    for s_ in ("L", "R"):
        prev_w = st.hands_from.get(s_)
        if prev_w is None:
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
        tgt_w = R @ tgt_fig + f
        blended_fig = Rt @ (prev_w + (tgt_w - prev_w) * sm - f)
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
    if float(np.linalg.norm(hv)) > 900.0:          # teleport
        hv = sp["hv"]
    acc = (hv - sp["hv"]) / dt
    sp["hp"], sp["hv"] = h, hv
    o, v = sp["o"], sp["v"]
    for _ in range(2):
        hdt = dt * 0.5
        a = -om * om * o - 2.0 * ze * om * v - acc * gain
        v = v + a * hdt
        o = o + v * hdt
    n = float(np.linalg.norm(o))
    if n > mx:
        o = o * (mx / n)
        v = v * 0.5
    sp["o"], sp["v"] = o, v
    return o
