"""Motion feel for the 3D presentation (look-and-animation step 5). Visual only: the sim is
never touched, so timing, hit boxes and results are identical with or without it.

  impact hold   both bodies freeze for a few frames when a blow or slam lands (scaled by damage)
  recoil        the victim's upper body snaps away from the blow and springs back (damped)
  mat bounce    a slam / bump drives the body into the mat and it rebounds
  camera shake  a short decaying shake scaled by the impact
  head lag      a spring on the head relative to the chest: follow-through on fast moves
  anticipation  attackers dip into their legs before a lift (see lift_dip)

Impacts are read from the sim as damage jumps between ticks; continuous hold / submission damage
is far below the threshold, so only real blows register.
"""
from __future__ import annotations

import math
import random

IMPACT_MIN_DMG = 0.22        # damage jump in one tick that counts as a blow
HOLD_FRAMES = (3, 8)         # impact hold (ticks @60 Hz), light -> heavy
RECOIL_IN = (1.6, 4.8)       # upper-body recoil amplitude (inches)
RECOIL_DECAY = 0.11          # seconds
RECOIL_HZ = 2.6
SHAKE_IN = (0.5, 3.0)        # camera shake amplitude (inches)
SHAKE_DECAY = 0.13
SHAKE_HZ = 17.0
HEAD_OMEGA = 26.0            # head spring stiffness (rad/s)
HEAD_ZETA = 0.55             # < 1: a little overshoot

_UPPER = {"belly": 0.25, "chest": 0.6, "neck": 0.85, "head": 1.0, "shL": 0.7, "shR": 0.7,
          "elL": 0.5, "elR": 0.5, "haL": 0.35, "haR": 0.35}
_GROUND_STATES = ("fall", "bumped", "down", "floor_flat", "throw_vic", "tipping")


ZOOM_KICK = 0.16            # RC11: big impacts punch the camera in by this fraction
ZOOM_DECAY = 0.45
INTRO_SECONDS = 2.6         # bell intro: camera sweeps in from wide while both pose


class _State:
    def __init__(self):
        self.zoom = None                        # (tick, amount)
        self.excite = 0.0
        self.pop = None                         # WRC8.3: (tick, (x, y) inches, size) of the last big moment
        self.tick = -1
        self.dmg: dict[int, float] = {}
        self.hold: dict[int, int] = {}
        self.recoil: dict[int, tuple] = {}      # id -> (tick, (dx, dy, dz) world, amp)
        self.shake: tuple | None = None         # (tick, (ux, uy), amp)
        self.head: dict[int, list] = {}         # id -> [pos(3), vel(3)] head offset from chest
        self.rng = random.Random(7)


_STATE: dict[int, _State] = {}
_LAST: _State | None = None


def state_for(sim) -> _State:
    global _LAST
    st = _STATE.get(id(sim))
    if st is None:
        _STATE.clear()
        st = _STATE[id(sim)] = _State()
    _LAST = st
    return st


def _lerp(r, k):
    return r[0] + (r[1] - r[0]) * max(0.0, min(1.0, k))


def update(sim) -> None:
    """Call once per rendered frame; advances on new sim ticks only."""
    st = state_for(sim)
    tick = int(getattr(getattr(sim, "clock", None), "tick", 0))
    if tick == st.tick:
        return
    steps = tick - st.tick if st.tick >= 0 else 1
    st.tick = tick
    el = float(getattr(sim, "match_elapsed", 99.0))
    st.intro_k = 1.0 + 0.9 * max(0.0, 1.0 - el / INTRO_SECONDS) ** 2       # starts wide, sweeps in
    st.excite = max(0.0, st.excite - 0.12 * max(1, steps) / 60.0)
    try:
        from render3d import impact_vfx as _VFX
        _VFX.global_vfx().update(max(1, steps) / 60.0)
    except Exception:
        _VFX = None
    m = getattr(sim, "match", None)
    act = m.active_pin_or_sub() if m is not None and hasattr(m, "active_pin_or_sub") else None
    if act is not None and act.kind == "pin" and int(getattr(act, "pin_count", 0)) >= 2:
        st.excite = min(1.0, st.excite + 0.02)                               # near fall: the crowd rises
    for k in list(st.hold):
        st.hold[k] -= steps
        if st.hold[k] <= 0:
            del st.hold[k]
    from sim_style import to_inches
    ws = [w for w in getattr(sim, "wrestlers", ()) if w.role in ("active", "apron", "eliminated")]
    for w in ws:
        d0 = st.dmg.get(id(w))
        d1 = float(getattr(w, "damage", 0.0))
        st.dmg[id(w)] = d1
        if d0 is None or d1 - d0 < IMPACT_MIN_DMG:
            continue
        size = max(0.0, min(1.0, (d1 - d0) / 5.0))
        if str(getattr(w, "state", "")) in ("hit", "corner_stun", "dizzy"):
            size = max(size, 0.55)        # strikes read as heavy blows: firm hit-stop and snap
        vx, vy, _ = to_inches(w.x, w.y)
        att, best = None, 1e9
        for o in ws:
            if o is w or o.role != "active":
                continue
            ox, oy, _ = to_inches(o.x, o.y)
            dd = math.hypot(ox - vx, oy - vy)
            if dd < best:
                att, best = o, dd
        frames = int(round(_lerp(HOLD_FRAMES, size)))
        st.hold[id(w)] = max(st.hold.get(id(w), 0), frames)
        if att is not None and best < 70.0:
            st.hold[id(att)] = max(st.hold.get(id(att), 0), frames)
            ox, oy, _ = to_inches(att.x, att.y)
            n = math.hypot(vx - ox, vy - oy) or 1.0
            direction = ((vx - ox) / n, (vy - oy) / n, 0.0)
        else:
            direction = (0.0, 0.0, 0.0)
        if str(getattr(w, "state", "")) in _GROUND_STATES or getattr(w, "z", 0.0) > 6.0:
            direction = (direction[0] * 0.3, direction[1] * 0.3, -1.0)          # slam: into the mat
        st.recoil[id(w)] = (tick, direction, _lerp(RECOIL_IN, size))
        a = st.rng.uniform(0.0, 2.0 * math.pi)
        amp = _lerp(SHAKE_IN, size)
        if st.shake is not None:
            amp = max(amp, shake_amp(st, tick))
        st.shake = (tick, (math.cos(a), math.sin(a)), amp)
        if size > 0.45:
            st.zoom = (tick, ZOOM_KICK * min(1.0, size))
        st.excite = min(1.0, st.excite + 0.25 + 0.5 * size)
        if (d1 - d0) / 5.0 >= 0.50 and str(getattr(w, "state", "")) not in ("hit", "block"):
            st.pop = (tick, (vx, vy), max(0.65, size))  # a slam, a dive, a finisher: not every strike
        if _VFX is not None:
            from render3d import ring_spec as _RS
            floor_z = 0.0 if getattr(w, "outside_ring", False) else _RS.MAT_H
            if str(getattr(w, "state", "")) in _GROUND_STATES or getattr(w, "z", 0.0) > 6.0:
                _VFX.global_vfx().spawn_slam_dust((vx, vy, floor_z), heavy=(size >= 0.45))
            else:
                h_z = floor_z + (42.0 if getattr(w, "struck_kind", "") == "kick" else 56.0)
                _VFX.global_vfx().spawn_strike_impact((vx, vy, h_z), dir_xy=(direction[0], direction[1]),
                                                      heavy=(size >= 0.55), blocked=(str(getattr(w, "state", "")) == "block"))


def shake_amp(st: _State, tick: int) -> float:
    if st.shake is None:
        return 0.0
    t = (tick - st.shake[0]) / 60.0
    return st.shake[2] * math.exp(-t / SHAKE_DECAY)


def zoom_scale() -> float:
    """Camera half-height multiplier (< 1 = closer) for impacts, the bell intro and the finish."""
    st = _LAST
    if st is None:
        return 1.0
    k = 1.0
    if st.zoom is not None:
        t = (st.tick - st.zoom[0]) / 60.0
        k *= 1.0 - st.zoom[1] * math.exp(-t / ZOOM_DECAY) * min(1.0, t / 0.06)
    k *= getattr(st, "intro_k", 1.0)
    return k


def crowd_excite() -> float:
    st = _LAST
    return 0.0 if st is None else st.excite


POP_SECONDS = 2.5


def crowd_pop() -> tuple[float, float, float]:
    """WRC8.3: (strength 0..1, x, y inches) of the latest big moment: the section of the crowd
    nearest it comes to its feet, settling over POP_SECONDS."""
    st = _LAST
    if st is None or st.pop is None:
        return (0.0, 0.0, 0.0)
    t0, (x, y), size = st.pop
    k = 1.0 - (st.tick - t0) / (60.0 * POP_SECONDS)
    if k <= 0.0:
        return (0.0, 0.0, 0.0)
    return (min(1.0, (0.55 + 0.45 * size) * k ** 0.7), float(x), float(y))


def shake_offset() -> tuple[float, float, float]:
    """Camera target offset (inches) for the most recently updated sim."""
    st = _LAST
    if st is None or st.shake is None:
        return (0.0, 0.0, 0.0)
    t = (st.tick - st.shake[0]) / 60.0
    if t > 6 * SHAKE_DECAY:
        return (0.0, 0.0, 0.0)
    a = shake_amp(st, st.tick) * math.sin(2.0 * math.pi * SHAKE_HZ * t)
    b = shake_amp(st, st.tick) * 0.6 * math.cos(2.0 * math.pi * SHAKE_HZ * 0.73 * t)
    ux, uy = st.shake[1]
    try:
        import accessibility as _ACC                  # WRC11.4: Settings > CAMERA SHAKE
        k = _ACC.shake_mult()
    except Exception:
        k = 1.0
    if k <= 0.0:
        return (0.0, 0.0, 0.0)
    return (ux * a * k, uy * a * k, b * k)


def holding(sim, w) -> bool:
    st = _STATE.get(id(sim))
    return st is not None and st.hold.get(id(w), 0) > 0


def _to_figure(v, facing):
    """World (x, y) direction -> figure space (x right, y forward) for a body facing `facing`."""
    rot = facing - math.pi / 2.0
    c, s = math.cos(-rot), math.sin(-rot)
    return (v[0] * c - v[1] * s, v[0] * s + v[1] * c)


def post(sim, w, joints: dict, facing: float) -> dict:
    """Recoil / mat bounce and head lag on top of the displayed pose."""
    st = _STATE.get(id(sim))
    if st is None:
        return joints
    out = joints
    rc = st.recoil.get(id(w))
    if rc is not None:
        t = (st.tick - rc[0]) / 60.0
        if t > 6 * RECOIL_DECAY:
            del st.recoil[id(w)]
        elif not holding(sim, w):
            k = rc[2] * math.exp(-t / RECOIL_DECAY) * math.cos(2.0 * math.pi * RECOIL_HZ * t)
            fx, fy = _to_figure(rc[1], facing)
            dz = rc[1][2]
            out = dict(out)
            for name, share in _UPPER.items():
                if name in out:
                    x, y, z = out[name]
                    zz = dz * k * (0.6 if dz < 0 else share)
                    out[name] = (x + fx * k * share, y + fy * k * share, z + zz)
            if dz < 0:      # whole body thuds into the mat and rebounds
                b = dz * k * 0.45
                out = {n: (p[0], p[1], p[2] + (b if n not in _UPPER else 0.0)) for n, p in out.items()}
    return _head_lag(st, w, out)


LIVE_RECOIL_GAIN = 1.5       # live models are larger on screen than the figures the amplitudes were tuned on


RECOIL_ATTACK = 0.04        # seconds for a live recoil to reach full strength


def live_recoil(w, joints: dict, facing: float) -> dict:
    """The standing recoil of `post` for a live model (which never went through `post`): the upper
    body snaps away from the blow and springs back. Mat impacts are the bridge's own bounce."""
    st = _LAST
    if st is None or joints is None:
        return joints
    rc = st.recoil.get(id(w))
    if rc is None or rc[1][2] < 0:
        return joints
    t = (st.tick - rc[0]) / 60.0
    if t < 0.0 or t > 6 * RECOIL_DECAY:
        return joints
    k = LIVE_RECOIL_GAIN * rc[2] * math.exp(-t / RECOIL_DECAY) * math.cos(2.0 * math.pi * RECOIL_HZ * t)
    a = min(1.0, t / RECOIL_ATTACK)
    k *= a * a * (3.0 - 2.0 * a)          # WRC6.4: the snap lands over 2-3 frames, not in one (a pop)
    fx, fy = _to_figure(rc[1], facing)
    out = dict(joints)
    for name, share in _UPPER.items():
        if name in out:
            p = out[name]
            out[name] = (p[0] + fx * k * share, p[1] + fy * k * share, p[2] - abs(k) * 0.18 * share)
    # WRC21.3: Lateral strike spine-twist follow-through (whips shoulders/chest around on chops & hooks)
    if abs(fx) > 0.12 and "pelvis" in out:
        tw = max(-0.26, min(0.26, fx * k * 0.045))
        if abs(tw) > 0.005:
            ct, st_ = math.cos(tw), math.sin(tw)
            px, py = out["pelvis"][0], out["pelvis"][1]
            for name in ("chest", "neck", "head", "shL", "shR", "elL", "elR", "haL", "haR"):
                if name in out:
                    x, y, z = out[name]
                    dx, dy = x - px, y - py
                    out[name] = (px + dx * ct - dy * st_, py + dx * st_ + dy * ct, z)
    return out


def pelvic_kick_dynamics(joints: dict) -> dict:
    """WRC21.3: Natural pelvic obliquity & support-knee compression during single-leg kicks.
    When one boot is chambered/extended high while the support boot stays planted, lift the kicking
    hip slightly, compress the support knee, and counter-lean the upper torso for realistic balance."""
    if not joints or "anL" not in joints or "anR" not in joints or "pelvis" not in joints:
        return joints
    zL, zR = float(joints["anL"][2]), float(joints["anR"][2])
    if min(zL, zR) > 9.0:
        return joints                     # airborne (e.g. dropkick): no support foot on mat
    diff = zL - zR
    if abs(diff) < 8.0:
        return joints
    lift_k = max(0.0, min(1.0, (abs(diff) - 8.0) / 28.0))
    kick_side = "L" if diff > 0.0 else "R"
    sup_side = "R" if kick_side == "L" else "L"
    sgn = 1.0 if kick_side == "L" else -1.0   # counter-lean away from kicking leg (+X if L kick, -X if R kick)
    out = {n: list(v) for n, v in joints.items()}
    # Pelvic tilt: lift kicking hip & leg cleanly (preserving segment lengths), seat support hip, compress support knee
    for kj in ("hip", "kn", "an", "to"):
        out[kj + kick_side][2] += 1.05 * lift_k
    out["hip" + sup_side][2] -= 0.55 * lift_k
    out["kn" + sup_side][1] += 1.05 * lift_k
    out["kn" + sup_side][2] -= 0.55 * lift_k
    # Counter-balance torso roll away from the raised leg
    for n, w in (("chest", 0.7), ("neck", 0.9), ("head", 1.0), ("shL", 0.75), ("shR", 0.75)):
        if n in out:
            out[n][0] += sgn * 1.45 * lift_k * w
    return out


def _head_lag(st: _State, w, j: dict) -> dict:
    if "head" not in j or "neck" not in j:
        return j
    nx, ny, nz = j["neck"]
    hx, hy, hz = j["head"]
    target = (hx - nx, hy - ny, hz - nz)
    s = st.head.get(id(w))
    if s is None or s[2] != st.tick - 1 and s[2] != st.tick:
        st.head[id(w)] = [list(target), [0.0, 0.0, 0.0], st.tick]
        return j
    if s[2] != st.tick:
        dt = 1.0 / 60.0
        p, v = s[0], s[1]
        for i in range(3):
            a = HEAD_OMEGA * HEAD_OMEGA * (target[i] - p[i]) - 2.0 * HEAD_ZETA * HEAD_OMEGA * v[i]
            v[i] += a * dt
            p[i] += v[i] * dt
        s[2] = st.tick
    p = s[0]
    # keep the neck length: re-normalise to the target's length
    tl = math.sqrt(sum(c * c for c in target)) or 1.0
    pl = math.sqrt(sum(c * c for c in p)) or 1.0
    out = dict(j)
    out["head"] = (nx + p[0] / pl * tl, ny + p[1] / pl * tl, nz + p[2] / pl * tl)
    return out


def lift_dip(progress: float) -> float:
    """Anticipation for lifts: inches the attacker sinks into the legs before driving up."""
    if progress <= 0.0 or progress >= 0.45:
        return 0.0
    return -3.2 * math.sin(math.pi * progress / 0.45)
