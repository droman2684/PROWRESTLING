"""WRC35: how he walks, from the hips.

The walk used to come from one captured clip that never straightened its knees (35 to 46 degrees bent on the
leg he stood on, a person has 5 to 18), and going sideways was a crab shuffle: the thighs hardly moved. Here
the legs follow the textbook curves of a person's walk (hip, knee, ankle over one stride, Perry / Winter), the
boot on the mat stays pinned by its ball and rolls heel to toe, and his hips turn into the way he is going
while his chest and eyes stay on the other man. Going away from him he walks backwards: the same stride, run
in reverse and shorter.

g: where a leg is in its stride. 0 = his heel lands, 0..STANCE on the mat, then it swings through to 1.
"""
from __future__ import annotations

import functools
import math

import numpy as np

CLEAR_IN = 2.0                      # a swinging boot clears the mat by this at least
STANCE = 0.56                      # (a person's 0.60, less the last push off the toe tip)
REACH = 0.9975                     # of the leg's length: a knee about 8 degrees short of straight
# degrees, every 10 % of the stride: hip (thigh forward +), knee (bend), ankle (toes up +)
_HIP = (35.0, 30.0, 20.0, 7.0, -7.0, -18.0, -13.0, 9.0, 29.0, 38.0)
_KNEE = (5.0, 16.0, 17.0, 10.0, 6.0, 11.0, 36.0, 60.0, 52.0, 22.0)
_ANKLE = (0.0, -4.0, 3.0, 7.0, 10.0, 8.0, -14.0, -8.0, 0.0, 1.0)
HIP_TURN = math.radians(76.0)      # the hips turn this far off his facing at most
CHEST_SHARE = 0.55                 # ... and the chest this much of that; the waist takes the rest
WAIST_MOST = math.radians(40.0)     # shoulders against hips, all told (a person: 50 degrees at most)
BACK_ON, BACK_OFF = math.radians(116.0), math.radians(92.0)      # past this he backs up; inside this he turns and walks
TURN_TAU = 0.13                    # seconds: his hips come round
TURN_RATE = 4.5                    # radians a second, at most
TURN_LOCK = math.radians(24.0)     # a planted boot lets the body turn this far before it pivots on its ball
LET_GO_IN = 15.0                   # a pinned boot this far off its stride lifts early and steps over
FOOT_ACC = 1.15 * 3600.0           # inches / s^2: the most a swinging boot is thrown about
SET_DOWN_AT = 14.0                 # below this pace (in/s) a boot in the air is set down
CLIP_PHASE = 0.22                  # the captured walk's phase when the left heel lands
SINK_IN = 0.25                     # he sits this much into his legs, so no knee locks
BACK_AMP = 1.0                    # a backward stride against a forward one
AMP_AT, AMP_PER = 62.0, 0.0052     # full stride at this pace (in/s); it grows and shrinks with speed


def _series(vals, harmonics=5):
    c = np.fft.rfft(np.asarray(vals, float)) / len(vals)
    return [(float(c[0].real), 0.0)] + [(2.0 * float(c[k].real), -2.0 * float(c[k].imag)) for k in range(1, harmonics)]


def _at(s, g: float) -> float:
    a = 2.0 * math.pi * g
    return s[0][0] + sum(p * math.cos(k * a) + q * math.sin(k * a) for k, (p, q) in enumerate(s) if k)


_H, _K, _A = _series(_HIP), _series(_KNEE), _series(_ANKLE)


def _sm(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


@functools.lru_cache(maxsize=64)                # (asked twice a frame for the same leg)
def leg_angles(g: float, amp: float = 1.0, soft: float = 0.0) -> tuple[float, float, float]:
    """(thigh forward, knee bend, foot's toes-up against the floor) in degrees. soft: a ready or a hurt man's
    knees, bent this much more on the leg that holds him."""
    hip, knee, ank = _at(_H, g), _at(_K, g), _at(_A, g)
    hip = 9.0 + (hip - 9.0) * amp + soft * 0.5
    knee = max(3.0, 8.0 + (knee - 8.0) * (0.35 + 0.65 * amp) + soft)
    return hip, knee, hip - knee + ank * amp + soft * 0.5


def _yaw(p, c, s, o):
    x, y = p[0] - o[0], p[1] - o[1]
    return [o[0] + c * x + s * y, o[1] - s * x + c * y, p[2]]


def _legs(j: dict, gl: float, gr: float, amp: float, soft: float) -> None:
    """Pose both legs of figure joints j from the curves (hips where they are)."""
    for side, g in (("L", gl), ("R", gr)):
        hip, kn, an, to = (j[n + side] for n in ("hip", "kn", "an", "to"))
        l1, l2, l3 = math.dist(hip, kn), math.dist(kn, an), math.dist(an, to)
        th, kb, ft = leg_angles(g, amp, soft)
        a, b, f = math.radians(th), math.radians(th - kb), math.radians(ft - 12.0)     # the toe joint sits lower than the ankle
        k = [hip[0], hip[1] + l1 * math.sin(a), hip[2] - l1 * math.cos(a)]
        n = [hip[0], k[1] + l2 * math.sin(b), k[2] - l2 * math.cos(b)]
        j["kn" + side], j["an" + side] = k, n
        j["to" + side] = [n[0], n[1] + l3 * math.cos(f), n[2] + l3 * math.sin(f)]


def stride_in(rig) -> float:
    """Inches this man covers in one full stride (two steps) at an ordinary pace."""
    v = rig.__dict__.get("_human_stride")
    if v is None:
        from render3d import poses as P
        j = {n: list(p) for n, p in P.walk(0.0).items()}
        _legs(j, 0.0, 0.5, 1.0, 0.0)
        rig.walk_reach = REACH
        m = rig.model_feet(j)
        rig.walk_reach = 0.0
        v = rig._human_stride = max(30.0, 2.0 * float(m["L"][0][1] - m["R"][0][1]))
    return v


def amp_for(speed: float) -> float:
    return max(0.42, min(1.16, 1.0 + (speed - AMP_AT) * AMP_PER * (1.0 if speed > AMP_AT else 1.9)))


def _wrap(a: float) -> float:
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def steer(st, lat: float, fwd: float, dt: float, fresh: bool) -> tuple[float, float, bool]:
    """(way he goes, way his hips point, backing up?), angles to his right of his facing."""
    way = math.atan2(lat, fwd)
    back = bool(st.__dict__.get("g_back", False)) and not fresh
    back = abs(way) > (BACK_OFF if back else BACK_ON) if not fresh else abs(way) > math.radians(104.0)
    if back != bool(st.__dict__.get("g_back", False)) and not fresh and "g_path" in st.__dict__:
        # from walking to backing up (or back): the same boots, the stride mirrored about the hips
        st.g_u = (STANCE - st.g_u) % 1.0
        st.g_path = _wrap(way + math.pi) if back else way
    st.g_back = back
    path = _wrap(way + math.pi) if back else way               # the line his legs swing along
    turn = max(-HIP_TURN, min(HIP_TURN, path))
    if fresh or "g_turn" not in st.__dict__:
        st.g_turn, st.g_path = turn * 0.4, path
    k = min(1.0, dt / TURN_TAU)
    st.g_turn += max(-TURN_RATE * dt, min(TURN_RATE * dt, (turn - st.g_turn) * k))
    st.g_path = _wrap(st.g_path + max(-9.0 * dt, min(9.0 * dt, _wrap(path - st.g_path) * min(1.0, dt / 0.08))))
    return st.g_path, st.g_turn, back


def walk(rig, st, j: dict, facing: float, u: float, amp: float, soft: float, path: float, turn: float,
         width: float, base_feet: dict, fresh: bool, limp: tuple = (1.0, 1.0)):
    """(joints, feet targets): the legs and hips of a stride onto upper-body joints j; u = the left leg's g."""
    from render3d.footwork import _rot
    j = {n: list(p) for n, p in j.items()}
    gl, gr = u % 1.0, (u + 0.5) % 1.0
    _legs(j, gl, gr, amp, soft)
    # the pelvis goes with the swinging leg and drops a little on that side; hips turn, chest stays on his man
    pel = j["pelvis"]
    swing = 5.0 * math.cos(2.0 * math.pi * gl) * amp                 # degrees: the leading leg's hip is forward
    hips = turn + math.radians(swing)
    c, s = math.cos(hips), math.sin(hips)
    for n in ("hipL", "hipR", "knL", "knR", "anL", "anR", "toL", "toR"):
        j[n] = _yaw(j[n], c, s, pel)
    chest = turn * CHEST_SHARE - math.radians(swing * 0.6)
    for names, a in ((("belly",), 0.5 * (turn + chest)), (("chest", "neck", "head", "shL", "shR", "elL", "elR", "haL", "haR"), chest)):
        c1, s1 = math.cos(a), math.sin(a)
        for n in names:
            j[n] = _yaw(j[n], c1, s1, pel)
    # his own shoulder swing and his guard twist him too: whatever passes the waist's range the chest gives up
    hl, sl = (math.atan2(j[b][1] - j[a][1], j[b][0] - j[a][0]) for a, b in (("hipL", "hipR"), ("shL", "shR")))
    over = _wrap(sl - hl)
    over -= max(-WAIST_MOST, min(WAIST_MOST, over))
    if over:
        c1, s1 = math.cos(over), math.sin(over)                      # _yaw turns clockwise
        for n in ("chest", "neck", "head", "shL", "shR", "elL", "elR", "haL", "haR"):
            j[n] = _yaw(j[n], c1, s1, pel)
    rig.walk_reach = REACH
    mf = rig.model_feet(j)
    legs = rig._leg_mats(j)
    R, f = _rot(facing), np.asarray(st.last_foot, float)
    R2, R2t, Rt = R[:2, :2], R[:2, :2].T, R.T
    hx = np.array((math.sin(turn), math.cos(turn)))                   # where the boots point
    px = np.array((math.sin(path), math.cos(path)))                   # the line they travel along
    rx = np.array((px[1], -px[0]))                                    # to the right of that line
    pc = np.asarray(pel[:2], float) * getattr(rig, "_hip_s", 1.0)
    fk, weight = {}, {}
    dt = 1.0 / 60.0 if fresh else max(1e-3, min(0.05, st.t - float(st.__dict__.get("g_foot_t", st.t - 1.0 / 60.0))))
    st.g_foot_t = st.t
    pins = st.__dict__.setdefault("g_pins", {})
    ease = st.__dict__.setdefault("g_ease", {})                       # tilt, lift, the mat's level: no sudden change
    last = st.__dict__.get("last_feet_world") if fresh else None
    if fresh:
        ease.clear()
        for side in ("L", "R") if last is not None else ():           # boots as they stand: heading and tilt
            v = np.asarray(last[side][1], float) - np.asarray(last[side][0], float)
            if math.hypot(v[0], v[1]) > 1.0:
                b = math.atan2(v[1], v[0])
                ease["yaw" + side] = b
                an, to = base_feet[side][0], base_feet[side][1]
                flat = math.atan2(float(an[2] - to[2]), math.hypot(float(to[0] - an[0]), float(to[1] - an[1])))
                ease["tilt" + side] = max(-60.0, min(40.0, math.degrees(math.atan2(v[2], math.hypot(v[0], v[1])) + flat)))

    def near(key, v, most):
        o = ease.get(key)
        v = v if o is None else o + max(-most * dt, min(most * dt, v - o))
        ease[key] = v
        return v
    za = min(base_feet["L"][0][2], base_feet["R"][0][2])
    zt = min(base_feet["L"][1][2], base_feet["R"][1][2])
    drop = za - zt                                                    # ankle above the ball of the foot, standing flat
    going = _sm(math.hypot(*st.vel) / SET_DOWN_AT)                    # walking against the ropes: both boots come down flat
    for side, g, sg, lk in (("L", gl, -1.0, limp[0]), ("R", gr, 1.0, limp[1])):
        an, to = np.asarray(mf[side][0], float), np.asarray(mf[side][1], float)
        reach = float((an[:2] - pc) @ np.array((s, c))) * lk          # ahead of the hips, along the hips
        ball = math.sqrt(max(1.0, math.dist(an, to) ** 2 - drop * drop))
        tilt = max(-46.0, min(24.0, leg_angles(g, amp, soft)[2]))     # toes up +, up on the ball of the foot -
        if g < STANCE:
            tilt = max(0.0, tilt) * (1.0 - _sm(g / 0.12)) if g < 0.2 else min(0.0, tilt + 3.0)
        t = math.radians(near("tilt" + side, tilt * going, 620.0))
        run, rise = ball * math.cos(t) + drop * math.sin(t), drop * math.cos(t) - ball * math.sin(t)   # ankle to ball
        fk[side] = [g, pc + px * reach + rx * sg * width * 0.5, run, rise, float(an[2])]
        weight[side] = max(1e-3, _sm(g / 0.13) if g < 0.13 else (1.0 - _sm((g - 0.42) / (STANCE - 0.42))) if g < STANCE else 0.0)
    # the mat, from the hips down: the leg he stands on sets it, handed over while both boots are down
    level = sum(weight[k] * (v[4] - max(za, zt + v[3])) for k, v in fk.items()) / sum(weight.values()) + SINK_IN
    level = near("level", level, 26.0)
    toes = st.__dict__.setdefault("g_toes", {})                       # each ball of the foot in the ring: (x, y), speed, last target
    hop = st.__dict__.setdefault("g_hop", set())
    if fresh:
        pins.clear()
        toes.clear()
        hop.clear()
        for side in ("L", "R") if last is not None else ():            # he sets off from where his boots are
            p0 = np.asarray(last[side][1], float)[:2]
            if math.hypot(*(p0 - f[:2])) < 34.0 and float(last[side][1][2]) - f[2] < 12.0:
                toes[side] = [p0.copy(), np.zeros(2), None]
        st.g_far = {side for side in ("L", "R") if side not in toes}  # a boot up in the air: the cross-fade brings it in
    side_ax = np.array((hx[1], -hx[0]))

    def crossed(p, sg):
        q = (R2t @ (p - f[:2])) - pc
        return sg * float(q @ side_ax) < -11.0
    head = facing - turn                                              # world heading of the boots
    # boots further apart than his legs reach bring the hips down; they do not drag the boots in
    hip_w, full = {}, {}
    sit = 0.0
    for side, (g, xy, run, rise, an_z) in fk.items():
        L = rig._legs[side]
        full[side] = (L["l1"] + L["l2"]) * rig._arm_scale
        hip_w[side] = R @ (rig.A @ legs[rig.idx[L["names"][0]]])[:3, 3] + f
        t0 = toes.get(side)
        if t0 is None:
            continue
        on = 1.0 if g < STANCE else 1.0 - _sm((g - STANCE) / 0.16)
        y = ease.get("yaw" + side, head)
        a = t0[0] - np.array((math.cos(y), math.sin(y))) * run
        far = min(0.75 * full[side], math.hypot(*(a - hip_w[side][:2])))
        z = f[2] + level + max(za, zt + rise)
        sit = max(sit, on * (hip_w[side][2] - z - math.sqrt((0.985 * full[side]) ** 2 - far * far)))
    level += near("sit", min(7.0, sit), 40.0)
    out = {}
    for side, (g, xy, run, rise, an_z) in fk.items():
        toe_w = (R2 @ (xy + hx * run)) + f[:2]
        # never further across or behind his own hips than a hip lets a leg go
        sg = -1.0 if side == "L" else 1.0
        rel = (R2t @ (toe_w - f[:2])) - pc
        rx_, fy_ = float(rel @ side_ax), float(rel @ hx)
        cx, cy = sg * max(-7.5, min(18.0, sg * rx_)), max(-23.0, min(28.0, fy_))
        want, t0 = (R2 @ (pc + side_ax * cx + hx * cy)) + f[:2], toes.get(side)
        if t0 is None:
            t0 = toes[side] = [want.copy(), np.zeros(2), want.copy()]
        pin = pins.get(side)
        down = g < STANCE
        if not down:
            hop.discard(side)
        elif side in hop or (pin is not None and (math.hypot(*(pin[0] - want)) > LET_GO_IN or crossed(pin[0], sg))):
            gap, pace = math.hypot(*(t0[0] - want)), math.hypot(*t0[1])
            if side in hop and gap < 3.0 and pace < 80.0:
                hop.discard(side)                                     # it is under him again: it plants
            else:
                hop.add(side)
        elif pin is None and math.hypot(*t0[1]) > 110.0:
            hop.add(side)                                             # still travelling: a stride cut short by a turn
        swinging = not down or side in hop
        if swinging:
            # the boot has weight: it chases its place in the stride, and lands where it has got to
            tv = (want - t0[2]) / dt if t0[2] is not None else np.zeros(2)
            n = math.hypot(*tv)
            if n > 260.0:
                tv = tv * (260.0 / n)
            dv = tv + (want - t0[0]) * 15.0 - t0[1]
            n = math.hypot(*dv)
            if n > FOOT_ACC * dt:
                dv = dv * (FOOT_ACC * dt / n)
            t0[1] = t0[1] + dv
            t0[0] = t0[0] + t0[1] * dt
        toe_w = t0[0]
        t0[2] = want.copy()
        yaw = head
        if not swinging:
            if pin is None:
                pin = pins[side] = [toe_w.copy(), head]
            t0[0], t0[1] = pin[0].copy(), np.zeros(2)
            toe_w = pin[0]
            d = _wrap(head - pin[1])
            if abs(d) > TURN_LOCK:
                pin[1] = _wrap(pin[1] + d - math.copysign(TURN_LOCK, d))
            yaw = pin[1]
            near("lift" + side, 0.0, 75.0)
            an_z = max(za, zt + rise) + ease["lift" + side]           # flat, or up on the ball; the heel lands first
        else:
            pins.pop(side, None)
            k = min(_sm((g - STANCE) / 0.10), _sm((1.0 - g) / 0.10)) if not down else min(1.0, math.hypot(*(toe_w - want)) / 7.0)
            low = an_z - level - max(za, zt + rise)
            an_z = max(za, zt + rise) + near("lift" + side, max(low, CLEAR_IN) * k * going, 75.0)             # clears the mat in the middle, meets it at both ends
        an_z += level
        to_z = an_z - rise
        y0 = ease.get("yaw" + side, yaw)
        yaw = ease["yaw" + side] = _wrap(y0 + max(-9.0 * dt, min(9.0 * dt, _wrap(yaw - y0) * min(1.0, dt * 16.0))))
        hw = np.array((math.cos(yaw), math.sin(yaw)))
        an_w = toe_w - hw * run
        # a leg nears its full length gently (a straight leg let go at once whips its knee)
        d = np.array((an_w[0], an_w[1], f[2] + an_z)) - hip_w[side]
        n, a0, room = math.hypot(*d), 0.972 * full[side], (REACH - 0.972) * full[side]
        if n > a0:
            cut = d * ((a0 + room * (1.0 - math.exp(-(n - a0) / room))) / n - 1.0)
            an_w, toe_w, an_z, to_z = an_w + cut[:2], toe_w + cut[:2], an_z + cut[2], to_z + cut[2]
        out[side] = (Rt @ (np.array((an_w[0], an_w[1], f[2] + an_z)) - f), Rt @ (np.array((toe_w[0], toe_w[1], f[2] + to_z)) - f),
                     Rt @ np.array((hw[0], hw[1], 0.25)))           # the knee bends over the boot
    return j, out


def seed_phase(rig, st, facing: float, path: float, back: bool) -> float:
    """Where in the stride to set off, from where his boots are: the trailing one goes first."""
    last = st.__dict__.get("last_feet_world")
    if last is None:
        return 0.30
    from render3d.footwork import _rot
    R = _rot(facing)
    d = (np.asarray(last["L"][0], float) - np.asarray(last["R"][0], float))
    gap = float((R.T @ d)[:2] @ np.array((math.sin(path), math.cos(path))))
    # left ahead: he stands on it and the right swings (the left at g 0.12); else the other way round
    left_ahead = gap >= 0.0
    if back:
        left_ahead = not left_ahead
        return 0.5 if left_ahead else 0.0
    return 0.12 if left_ahead else 0.62
