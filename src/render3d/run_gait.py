"""WRC36: how he runs, the whole body.

The run used to be a captured clip played on 40 in steps, four a second, with the standing knee always bent
45 degrees: a man of this size at this pace covers nearly 60 in a step, and is off the mat between steps.
Here each boot lands under him, stays pinned by its ball while he passes over it, and drives him off the toes;
the heel folds up behind, the knee drives through, and he flies to the other boot. His hips and shoulders turn
against each other, the arms pump against the legs, and he leans into his start and his turns.

g: where a leg is in its stride. 0 = his boot lands, 0..duty on the mat, then it swings through to 1.
Lengths are shares of his own leg, so every man runs on his own legs.
"""
from __future__ import annotations

import math

import numpy as np

from render3d.fastmath import vlen

FULL_PACE = 160.0                  # in/s: a rope run
STRIDE = 3.10                      # a full stride (two steps) at that pace, in leg lengths
STRIDE_POW = 0.55                  # ... and how it grows with the pace; the rest is quicker steps
DUTY, DUTY_SLOW = 0.275, 0.50       # share of the stride a boot is on the mat, at that pace and at a jog
SLOW_PACE = 45.0
LAND_AHEAD = 0.37                  # the ball of the foot lands this far ahead of the hips
HIP_LOW = 0.905                    # hips over the ankle as he passes over the boot (1 = a straight leg)
BOB = 0.036                        # ... and how far they rise and fall about their middle
REACH = 0.990                      # of the leg: the drive nearly straightens the knee
PUSH_TILT, LAND_TILT = -58.0, 7.0  # the boot against the mat, toes up +: leaving it, meeting it
# the leg in the air: share of the swing, thigh forward, knee bend (degrees), the boot's tilt
_SWING = ((0.20, -13.0, 66.0, -84.0), (0.40, 14.0, 101.0, -84.0), (0.58, 39.0, 100.0, -56.0),
          (0.74, 52.0, 74.0, -20.0), (0.88, 45.0, 36.0, 4.0))
TRACK_IN = 2.6                     # each boot lands this far off the middle line
SETTLE = 17.0                      # 1/s: a boot joins its stride from wherever it was
LEAN, LEAN_PUSH, LEAN_MOST = 16.0, 0.034, 28.0     # degrees; more while he picks up speed
HIP_YAW, CHEST_YAW, HIP_DROP = 9.0, 15.0, 4.0      # degrees either way
ARM_MID, ARM_SWING = -14.0, 40.0   # the upper arm's swing about this, forward +
ELBOW, ELBOW_SWING = 92.0, 16.0    # closes as the hand comes up, opens as it goes back
TURN_LOCK = math.radians(20.0)
TILT_RATE = 800.0                  # degrees a second a boot tips at most

# by weight class: stride, knee lift, bounce, lean, arms out from the body, arm swing
KIND = {"cruiser": (1.03, 1.06, 1.15, 1.10, 15.0, 1.08), "heavy": (1.0, 1.0, 1.0, 1.0, 20.0, 1.0),
        "super_heavy": (1.0, 0.84, 0.80, 0.85, 27.0, 0.88)}


def _sm(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


def _wrap(a: float) -> float:
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def body(rig) -> dict:
    """His measures: leg bones, and where ankle and toe sit over the mat in a flat boot."""
    b = rig.__dict__.get("_run_body")
    if b is None:
        from render3d import style
        from render3d.footwork import _base_feet
        base, bf = _base_feet(rig)
        rig.skin_mats(base, feet=bf)
        dz = float(rig.last_ground_dz)
        an, to = bf["L"]
        L = rig._legs["L"]
        s = rig._arm_scale
        za, zt = float(an[2]) + dz, float(to[2]) + dz
        b = rig._run_body = dict(l1=L["l1"] * s, l2=L["l2"] * s, full=(L["l1"] + L["l2"]) * s, za=za, zt=zt, dz=dz, drop=za - zt,
                                 ball=math.hypot(float(to[0] - an[0]), float(to[1] - an[1])),
                                 kind=KIND[style.weight_class(rig.legend)])
    return b


def stride_in(b: dict, speed: float, wear: float = 0.0) -> float:
    k = max(0.10, speed / FULL_PACE)
    return b["full"] * STRIDE * b["kind"][0] * min(1.35, k ** (STRIDE_POW if k < 1.0 else 0.80)) * (1.0 - 0.14 * wear)


def duty_at(speed: float) -> float:
    d = DUTY_SLOW + (DUTY - DUTY_SLOW) * _sm((speed - SLOW_PACE) / (FULL_PACE - SLOW_PACE))
    return d * min(1.0, FULL_PACE / max(1.0, speed)) ** 0.35       # faster still: longer in the air, not on the mat


def _boot(b: dict, tilt: float) -> tuple[float, float]:
    """(ankle to ball along the floor, ankle over ball) with the boot tilted (radians, toes up +)."""
    c, s = math.cos(tilt), math.sin(tilt)
    return b["ball"] * c + b["drop"] * s, b["drop"] * c - b["ball"] * s


def _stance(b: dict, x: float, duty: float) -> tuple[float, float, float]:
    """x: share of the time on the mat. (tilt in degrees, ankle to ball, ankle over the mat)"""
    if x < 0.22:
        tilt = LAND_TILT * (1.0 - _sm(x / 0.22))
    else:
        tilt = PUSH_TILT * max(0.0, (x - 0.38) / 0.62) ** 1.7
    run, rise = _boot(b, math.radians(tilt))
    return tilt, run, max(b["za"], b["zt"] + rise)


def _angles(b: dict, dx: float, dz: float) -> tuple[float, float]:
    """(thigh forward, knee bend) that puts the ankle dx ahead of and dz under the hip."""
    l1, l2 = b["l1"], b["l2"]
    d = max(abs(l1 - l2) + 0.5, min(REACH * (l1 + l2), math.hypot(dx, dz)))
    knee = math.pi - math.acos(max(-1.0, min(1.0, (l1 * l1 + l2 * l2 - d * d) / (2.0 * l1 * l2))))
    off = math.acos(max(-1.0, min(1.0, (l1 * l1 + d * d - l2 * l2) / (2.0 * l1 * d))))
    return math.degrees(math.atan2(dx, dz) + off), math.degrees(knee)


class Stride:
    """One frame's stride: this pace's step length, hip height and the swing between the push and the landing."""

    def __init__(self, b: dict, speed: float, wear: float):
        self.b, k = b, b["kind"]
        self.go = _sm(speed / 40.0)                               # held where he stands: both boots come down
        self.len = stride_in(b, speed, wear)
        self.duty = duty_at(speed)
        self.on = self.duty * self.len                            # travelled over one planted boot
        self.lift = k[1] * (0.62 + 0.38 * _sm(speed / FULL_PACE)) * (1.0 - 0.22 * wear)
        self.bob = BOB * k[2] * b["full"] * _sm(speed / 120.0) * (1.0 - 0.3 * wear)
        self.mid = b["za"] + b["full"] * (HIP_LOW - 0.02 * wear) + self.bob
        self.ahead = min(LAND_AHEAD * b["full"], 0.5 * self.on)
        e = 0.03
        a0, a1 = self._on_mat(1.0 - e), self._on_mat(1.0)
        b0, b1 = self._on_mat(0.0), self._on_mat(e)
        n = (1.0 - self.duty) / (self.duty * e)                   # to degrees per whole swing
        self.keys = [(0.0,) + a1] + [(s, 6.0 + (th - 6.0) * self.lift, 18.0 + (kn - 18.0) * (0.4 + 0.6 * self.lift), ti)
                                     for s, th, kn, ti in _SWING] + [(1.0,) + b0]
        m = [tuple(max(-420.0, min(420.0, 0.6 * (q - p) * n)) for p, q in zip(a0, a1))]
        for i in range(1, len(self.keys) - 1):
            p, q = self.keys[i - 1], self.keys[i + 1]
            m.append(tuple((q[c] - p[c]) / (q[0] - p[0]) for c in (1, 2, 3)))
        m.append(tuple(max(-420.0, min(420.0, 0.6 * (q - p) * n)) for p, q in zip(b0, b1)))
        self.slopes = m

    def hips(self, g: float) -> float:
        """Hip joints over the mat: lowest as he passes over a boot, highest between them."""
        return self.mid - self.bob * math.cos(4.0 * math.pi * (g - 0.5 * self.duty))

    def _on_mat(self, x: float) -> tuple[float, float, float]:
        tilt, run, up = _stance(self.b, x, self.duty)
        th, kn = _angles(self.b, self.ahead - x * self.on - run, self.hips(x * self.duty) - up)
        return th, kn, tilt

    def swing(self, s: float) -> tuple[float, float, float]:
        """(ankle ahead of the hip, ankle under the hip, tilt) at share s of the swing."""
        s = max(0.0, min(1.0, s))
        i = 0
        while i < len(self.keys) - 2 and s > self.keys[i + 1][0]:
            i += 1
        p, q = self.keys[i], self.keys[i + 1]
        h = q[0] - p[0]
        u = (s - p[0]) / h
        u2, u3 = u * u, u * u * u
        w = (2 * u3 - 3 * u2 + 1, (u3 - 2 * u2 + u) * h, 3 * u2 - 2 * u3, (u3 - u2) * h)
        th, kn, ti = (w[0] * p[c + 1] + w[1] * self.slopes[i][c] + w[2] * q[c + 1] + w[3] * self.slopes[i + 1][c] for c in (0, 1, 2))
        kn = max(8.0, kn)
        a, c = math.radians(th), math.radians(th - kn)
        return (self.b["l1"] * math.sin(a) + self.b["l2"] * math.sin(c),
                self.b["l1"] * math.cos(a) + self.b["l2"] * math.cos(c), ti)


def upper(b: dict, gl: float, speed: float, push: float, wear: float) -> dict:
    """The body above the hips: lean, shoulders against hips, arms against legs."""
    from render3d import poses as P
    _, _, _, k_lean, out, k_arm = b["kind"]
    go = _sm(speed / 110.0)
    w = 2.0 * math.pi
    lead = math.cos(w * (gl - 0.93))                              # +1 as the left knee has driven through
    lean = min(LEAN_MOST, max(-6.0, 4.0 + (LEAN - 4.0) * go * k_lean + push * LEAN_PUSH + 7.0 * wear))
    arms = []
    for f in (-lead, lead):                                       # left arm with the right leg
        f *= (0.35 + 0.65 * go) * k_arm * (1.0 - 0.35 * wear)
        # further back than forward, and the elbow closes in front
        arms.append((ARM_MID + ARM_SWING * f, out + 3.0 * abs(f), ELBOW + ELBOW_SWING * f - 14.0 * wear, 0.16 + 0.16 * f))
    j = {n: list(p) for n, p in P.pose(lean=lean, arms=tuple(arms), legs=((20, 30), (-10, 25)),
                                       head_pitch=-0.75 * lean + 10.0 * wear).items()}
    # the shoulders turn about his own spine, so the head stays on its line
    tw = math.radians(CHEST_YAW) * lead * (0.3 + 0.7 * go) * (1.0 - 0.3 * wear)
    axis, c, s = [0.5 * (p + q) for p, q in zip(j["shL"], j["shR"])], math.cos(tw), math.sin(tw)
    for n in ("shL", "shR", "elL", "elR", "haL", "haR"):
        j[n] = _yaw(j[n], c, s, axis)
    return j


def _yaw(p, c, s, o):
    x, y = p[0] - o[0], p[1] - o[1]
    return [o[0] + c * x - s * y, o[1] + s * x + c * y, p[2]]


def seed(b: dict, sd: Stride, last, R, foot) -> float:
    """The left leg's g to set off with: the boot in front takes his weight, the one behind comes through."""
    if last is None:
        return 0.0
    x = {k: float((R.T @ (np.asarray(last[k][1], float) - foot))[1]) for k in ("L", "R")}
    front = "L" if x["L"] >= x["R"] else "R"
    g = max(0.0, min(0.7, (sd.ahead - x[front]) / max(1.0, sd.on))) * sd.duty
    return g if front == "L" else (g + 0.5) % 1.0


def run(rig, st, facing: float, dt: float, speed: float, wear: float = 0.0, bank: float = 0.0):
    """(joints, feet targets) for a running man; the mat is at figure height 0. bank: degrees into the turn."""
    from render3d.alive import UPPER
    from render3d.footwork import _rot, _roll_about
    b = body(rig)
    fresh = st.t - float(st.__dict__.get("r_t", -99.0)) > 0.08
    dt = 1.0 / 60.0 if dt <= 1e-5 and fresh else dt
    st.r_t = st.t
    if fresh:
        st.r_v, st.r_push = speed, 0.0
    elif dt > 1e-5:
        # the pace changes at once in the game: his push off the mat is felt over a step
        st.r_push += (max(-300.0, min(420.0, (speed - st.r_v) / dt)) - st.r_push) * min(1.0, dt / 0.10)
        st.r_v = speed
    sd = Stride(b, speed, wear)
    R, f = _rot(facing), np.asarray(st.last_foot, float)
    R2, Rt = R[:2, :2], R.T
    last = st.__dict__.get("last_feet_world")
    if fresh:
        st.r_g = seed(b, sd, last, R, f)
        st.r_leg = {}
    g0 = st.r_g
    dg = speed * dt / sd.len
    for side, g in (("L", g0), ("R", (g0 + 0.5) % 1.0)):          # a boot left behind (his first step) goes sooner
        m = st.r_leg.get(side)
        if m is not None and m["pin"] is not None and g < sd.duty:
            late = sd.ahead - g / sd.duty * sd.on - float((R2.T @ (m["pin"] - f[:2]))[1])
            dg += min(1.5 * dg, max(0.0, late - 1.5) * 0.22 / sd.len)
    if not fresh:
        st.r_g = (g0 + dg) % 1.0
    gl, gr = st.r_g, (st.r_g + 0.5) % 1.0
    j = {n: list(p) for n, p in upper(b, gl, speed, st.r_push, wear).items()}
    if abs(bank) > 0.2:
        _roll_about(j, UPPER, j["pelvis"], math.radians(bank))
    # hips: the knee that drives takes its side of the pelvis forward, and that side hangs a little
    pel, w = j["pelvis"], 2.0 * math.pi
    go = _sm(speed / 110.0)
    yaw = -math.radians(HIP_YAW) * math.cos(w * (gl - 0.93)) * go
    drop = math.radians(HIP_DROP) * math.sin(w * (gl - 0.5 * sd.duty + 0.25)) * go       # the held side is the high one
    c, s = math.cos(yaw), math.sin(yaw)
    for n in ("hipL", "hipR", "knL", "knR", "anL", "anR", "toL", "toR"):
        j[n] = _yaw(j[n], c, s, pel)
        j[n][2] += drop * (-1.0 if n.endswith("L") else 1.0) * -4.6
    rig.walk_reach = REACH
    legs = rig._leg_mats(j)
    hip = {k: (rig.A @ legs[rig.idx[rig._legs[k]["names"][0]]])[:3, 3] for k in ("L", "R")}
    up = sd.hips(gl) - 0.5 * float(hip["L"][2] + hip["R"][2])
    for n in j:
        j[n][2] += up / getattr(rig, "_hip_s", 1.0)
    mid = 0.5 * (hip["L"] + hip["R"])
    vel = np.array((st.vel[0], st.vel[1], 0.0))
    out = {}
    for side, sg, g in (("L", -1.0, gl), ("R", 1.0, gr)):
        h = hip[side] + np.array((0.0, 0.0, up))
        m = st.r_leg.get(side)

        def flying(gg):
            """ankle target in the ring while the leg swings, and the boot's tilt"""
            q = max(0.0, (gg - sd.duty) / (1.0 - sd.duty))
            dx, dz, ti = sd.swing(q)
            z = b["za"] + (h[2] - dz - b["za"]) * sd.go
            x = h[0] + (mid[0] + sg * (TRACK_IN + 0.5) - h[0]) * (0.4 + 0.6 * _sm(q))
            return R @ np.array((x, h[1] + dx, max(b["za"] - 0.5, z))) + f, ti * sd.go
        if m is None:
            m = st.r_leg[side] = dict(pin=None, off=np.zeros(3), dv=np.zeros(3), yaw=facing, tilt=0.0, an=None, v=np.zeros(3))
            if last is not None:
                an0, to0 = np.asarray(last[side][0], float), np.asarray(last[side][1], float)
                if vlen(an0[:2] - f[:2]) < 45.0:
                    d = to0 - an0
                    m["an"], m["yaw"] = an0, math.atan2(d[1], d[0])
                    flat = math.atan2(b["drop"], b["ball"])
                    m["tilt"] = max(-80.0, min(30.0, math.degrees(math.atan2(d[2], math.hypot(d[0], d[1])) + flat)))
        down = g < sd.duty
        if down:
            tilt, along, high = _stance(b, g / sd.duty, sd.duty)
            tilt *= sd.go
            along, rise = _boot(b, math.radians(tilt))
            high = max(b["za"], b["zt"] + rise)
            if m["pin"] is None:                                  # it lands where it has got to
                hd = np.array((math.cos(m["yaw"]), math.sin(m["yaw"])))
                if m["an"] is None:
                    tgt = R @ np.array((mid[0] + sg * TRACK_IN, mid[1] + sd.ahead - g / sd.duty * sd.on, 0.0)) + f
                    m["pin"] = tgt[:2]
                else:
                    run0 = _boot(b, math.radians(m["tilt"]))[0]
                    m["pin"] = m["an"][:2] + hd * run0
                m["pyaw"] = m["yaw"]
                m["off"], m["dv"] = np.zeros(3), np.zeros(3)
                if m["an"] is not None:
                    m["off"][2] = m["an"][2] - (f[2] + high)
            turn = _wrap(facing - m["pyaw"])
            if abs(turn) > TURN_LOCK:                             # it pivots on its ball
                m["pyaw"] = _wrap(m["pyaw"] + turn - math.copysign(TURN_LOCK, turn))
            want_yaw = m["pyaw"]
        else:
            tgt, tilt = flying(g)
            if m["pin"] is not None or (m["an"] is not None and fresh):
                # off the mat: from where it is and as fast as it goes, over to the stride
                prev, _ = flying(max(sd.duty, g - dg)) if dg > 1e-6 else (tgt, 0.0)
                m["off"] = m["an"] + m["v"] * (0.0 if fresh else dt) - tgt
                m["dv"] = m["v"] - ((tgt - prev) / dt + vel if dt > 1e-5 and dg > 1e-6 else vel)
                m["pin"] = None
            want_yaw = facing
        if dt > 1e-5 and not (fresh or (not down and m.get("was"))):
            acc = -SETTLE * SETTLE * m["off"] - 2.0 * SETTLE * m["dv"]
            m["dv"] = m["dv"] + acc * dt
            m["off"] = m["off"] + m["dv"] * dt
        m["was"] = down
        m["tilt"] += max(-TILT_RATE * dt, min(TILT_RATE * dt, tilt - m["tilt"])) if m["an"] is not None else tilt - m["tilt"]
        m["yaw"] = _wrap(m["yaw"] + max(-14.0 * dt, min(14.0 * dt, _wrap(want_yaw - m["yaw"]))))
        hd = np.array((math.cos(m["yaw"]), math.sin(m["yaw"])))
        h_w = R @ h + f
        for _ in range(6):
            along, rise = _boot(b, math.radians(m["tilt"]))
            if down:
                high = max(b["za"], b["zt"] + rise)
                an = np.array((*(m["pin"] - hd * along), f[2] + high)) + m["off"]
                # he is past what the leg can reach: up on the toes, further than the stride asks
                if g > 0.4 * sd.duty and vlen(an - h_w) > REACH * b["full"] and m["tilt"] > -76.0:
                    m["tilt"] -= 4.0
                    continue
            else:
                an = tgt + m["off"]
                low = f[2] + max(b["za"] if m["tilt"] > 0.0 else 0.0, b["zt"] + rise) + 0.3
                an = np.array((an[0], an[1], max(an[2], low)))
            break
        d = an - h_w
        n, most = float(vlen(d)), REACH * b["full"]
        if n > most:
            an = h_w + d * (most / n)
        if m["an"] is not None and not fresh and dt > 1e-5:
            m["v"] = (an - m["an"]) / dt
        m["an"] = an
        to = an + np.array((hd[0] * along, hd[1] * along, -rise))
        out[side] = (Rt @ (an - f), Rt @ (to - f), Rt @ np.array((hd[0], hd[1], 0.25)))
    st.run_dz = 0.0                                               # the mat is at height 0: he is held up by his own legs
    return j, out
