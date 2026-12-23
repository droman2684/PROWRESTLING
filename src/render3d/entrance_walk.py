"""WRC34: a 30 second walk to the ring, step by step.

Through the curtain, a pose under the big screen, down the ramp, a stop to play to the crowd, up the ring
steps, over the middle rope and under the top one, two poses in the ring and off to his corner. In a cage
(no way through the bars) television cuts from ringside to the ring instead.

plan() lays out one man's walk as timed pieces; at() says where he is and what he is doing at a moment;
Body turns that into a posed rig, with every boot planted where it lands.
"""
from __future__ import annotations

import math

import numpy as np

from render3d import arena, poses as P, ring_spec as RS

DURATION = 30.0
CURTAIN_X = -476.0               # out of sight behind the curtain
STAGE_X = -414.0                 # his pose under the screen
PLAY_X = -316.0                  # half way down: he plays to the crowd
RINGSIDE_X = -196.0              # at the foot of the ring steps
APRON_X = -138.0                # on the apron, an arm from the ropes
INSIDE_X = -99.0                 # both boots on the canvas
CENTRE_X = -18.0
WALK = {"walk": 45.0, "strut": 41.0, "sprint": 46.0}        # inches a second
RUN = 118.0
RAMP_S = 0.45                    # seconds to get going, and to stop
STEP_S = 0.50                    # one boot, one ring step
CLIMB_S = 5 * STEP_S + 0.35
CROSS_S = 2.10
HIDE_S = 1.2
SETTLE_S = 0.9
# ring steps (arena.build_entrance_set) then the apron: (boot, ankle x, height)
FALLS = (("R", -174.0, 13.75), ("L", -162.0, 27.5), ("R", -150.0, 41.25), ("L", -140.0, RS.MAT_H), ("R", -139.0, RS.MAT_H))


def _sm(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


def _travel(t: float, d: float) -> float:
    """0..1 along a walk of d seconds that starts and stops gently and keeps one pace between."""
    r = min(RAMP_S, d * 0.4)
    v = 1.0 / (d - r)
    t = max(0.0, min(d, t))
    if t < r:
        return v * t * t / (2 * r)
    if t > d - r:
        return 1.0 - v * (d - t) ** 2 / (2 * r)
    return v * (t - r / 2)


def ground_z(x: float) -> float:
    """The floor he walks on outside the ring."""
    return arena.entrance_ramp_z(x)


def plan(slot, caged: bool, apron: bool = False, lag: float = 0.0) -> list[dict]:
    """The timed pieces of one man's entrance; they add up to DURATION."""
    ly = float(slot.lane_y)
    cx, cy, _ = slot.corner_foot
    prof = slot.profile
    slow = 0.8 if prof.pose_style == "deadman_raise" else 1.0
    v = WALK.get(prof.walk_style, 45.0) * slow
    sprint = prof.walk_style == "sprint"
    iy = ly * 1.2
    px = CENTRE_X + (8.0 if ly > 0 else (-6.0 if ly < 0 else 0.0))
    side = -1.0 if ly <= 0 else 1.0            # who he turns to on the ramp
    out: list[dict] = []

    def go(x0, x1, name, y0=ly, y1=ly, run=False, inside=False):
        L = math.hypot(x1 - x0, y1 - y0)
        d = L / (RUN if run else v) + RAMP_S
        out.append(dict(kind="run" if run else "walk", name=name, d=d, a=(x0, y0), b=(x1, y1),
                        face=math.atan2(y1 - y0, x1 - x0), inside=inside))

    def stay(name, w, x, y, face, kind="pose", inside=False, d=0.0):
        out.append(dict(kind=kind, name=name, d=d, w=w, a=(x, y), b=(x, y), face=face, inside=inside))
    stay("hidden", 0.0, CURTAIN_X, ly, 0.0, "stand", d=HIDE_S)
    go(CURTAIN_X, STAGE_X, "curtain")
    stay("stage", 3.6 if not sprint else 4.6, STAGE_X, ly, 0.0, "taunt")
    if sprint:
        go(STAGE_X, RINGSIDE_X, "ramp", run=True)
        stay("play", 2.6, RINGSIDE_X, ly, side * 0.9, "taunt")
    else:
        go(STAGE_X, PLAY_X, "ramp")
        stay("play", 2.5, PLAY_X, ly, side * 1.0, "taunt")
        go(PLAY_X, RINGSIDE_X, "ramp2")
    if caged:
        stay("look_up", 2.0, RINGSIDE_X, ly, 0.0, "stand")
    else:
        stay("wait", 0.0, RINGSIDE_X, ly, 0.0, "stand", d=0.25 + lag)
        out.append(dict(kind="climb", name="steps", d=CLIMB_S, a=(RINGSIDE_X, ly), b=(APRON_X, ly), face=0.0, inside=False))
        out.append(dict(kind="cross", name="ropes", d=CROSS_S, a=(APRON_X, ly), b=(INSIDE_X, ly), face=0.0, inside=True))
        go(INSIDE_X, px, "in_ring", ly, iy, inside=True)
    stay("ring_pose", 4.4, px, iy, -0.95, "taunt", inside=True)
    stay("ring_pose2", 3.4, px, iy, 0.05, "taunt", inside=True)
    if apron:                                   # the partner is on the apron when television cuts back
        stay("corner", 0.0, cx, cy, slot.corner_facing, "stand", inside=True, d=1.9 + SETTLE_S)
        out[-1]["apron"] = True
    else:
        go(px, cx, "to_corner", iy, cy, inside=True)
        stay("corner", 0.0, cx, cy, slot.corner_facing, "stand", inside=True, d=SETTLE_S)
    fixed = sum(s["d"] for s in out)
    weight = sum(s.get("w", 0.0) for s in out)
    t = 0.0
    for s in out:
        if s.get("w"):
            s["d"] = (DURATION - fixed) * s["w"] / weight
        s["t0"], t = t, t + s["d"]
        s["t1"] = t
    return out


def at(tl: list[dict], t: float) -> tuple:
    """((x, y, z), facing, piece, seconds into it) at entrance time t. z: the ground, or his boots' height."""
    s = next((s for s in tl if t < s["t1"]), tl[-1])
    u = max(0.0, min(s["d"], t - s["t0"]))
    (x0, y0), (x1, y1) = s["a"], s["b"]
    if s["kind"] in ("walk", "run"):
        k = _travel(u, s["d"])
        x, y = x0 + (x1 - x0) * k, y0 + (y1 - y0) * k
    elif s["kind"] in ("climb", "cross"):
        x, _z, _feet = _stepping(s, u)
        y = y0
        return (x, y, _z), s["face"], s, u
    else:
        x, y = x0, y0
    return (x, y, float(RS.MAT_H) if s["inside"] else ground_z(x)), s["face"], s, u


def _swing(p0, p1, k: float, lift: float, reach: float = 0.86):
    """A boot going from p0 to p1: up first, then across, then down onto it."""
    up, along = _sm(k / 0.62), _sm((k - 0.12) / reach)
    arch = min(1.0, 1.55 * math.sin(math.pi * k))
    return (p0[0] + (p1[0] - p0[0]) * along, p0[1] + (p1[1] - p0[1]) * along,
            p0[2] + (p1[2] - p0[2]) * up + lift * arch)


def _stepping(s: dict, u: float, start: dict | None = None):
    """(hips x, height he stands at, {boot: (x, y, z)}) while he climbs the steps or steps through the ropes.
    start: where his boots really were when this piece began."""
    y = s["a"][1]
    if s["kind"] == "climb":
        falls = [(side, x, z, i * STEP_S, STEP_S, 2.6) for i, (side, x, z) in enumerate(FALLS)]
        feet = {"L": (RINGSIDE_X - 4.0, y + 5.0, ground_z(RINGSIDE_X)), "R": (RINGSIDE_X - 4.0, y - 5.0, ground_z(RINGSIDE_X))}
        x, z = RINGSIDE_X, ground_z(RINGSIDE_X)
    else:
        M = float(RS.MAT_H)
        falls = [("R", -102.0, M, 0.10, 0.92, 29.0), ("L", -101.0, M, 1.12, 0.88, 32.0)]
        feet = {"L": (-140.0, y + 5.0, M), "R": (-139.0, y - 5.0, M)}
        x, z = APRON_X, M
    if start:
        feet.update(start)
    end_x = s["b"][0]
    for i, (side, fx, fz, t0, d, lift) in enumerate(falls):
        if u <= t0:
            break
        k = min(1.0, (u - t0) / d)
        other = feet["R" if side == "L" else "L"]
        tgt = (fx, y + (5.0 if side == "L" else -5.0), fz)
        stand = other[2]                                       # he rises onto the boot that is down
        last = i == len(falls) - 1
        goal = end_x if last else 0.5 * (other[0] + fx) + 3.0
        go = _sm((k - 0.42) / 0.58) if s["kind"] == "cross" and i == 0 else _sm(k)   # the boot goes through first
        x, z = x + (goal - x) * go, z + (stand - z) * _sm(k)
        # through the ropes the boot is well past the middle one before it comes down
        feet[side] = _swing(feet[side], tgt, k, lift, 0.62 if s["kind"] == "cross" else 0.86)
        if last and k >= 1.0:
            z = fz
    return x, z, feet


def _clip_for(legend: str, piece: str, prof, seed: int) -> str:
    """The captured taunt for a stop on his way ("" : his signature pose)."""
    if prof is not None and prof.pose_style == "deadman_raise":
        return ""                                       # he does not play to anybody
    heel = prof is not None and prof.alignment == "heel"
    if piece == "stage":
        return P.taunt_clip(legend, seed)
    if piece == "play":
        return ("taunt_jaw" if heel else "taunt_wave") if seed % 2 == 0 else ("taunt_upset" if heel else "taunt_cheer")
    return "arms_up" if piece == "ring_pose2" else P.taunt_clip(legend, seed + 1)


class Body:
    """One man's drawn body through his entrance: real footwork over the captured walk, captured taunts."""

    def __init__(self, rig, legend: str, seed: int = 0):
        self.rig, self.legend, self.seed = rig, legend, seed
        self.st = None
        self.plan_start = (None, None)
        self.fist = (0.3, 0.3)

    def item(self, foot, facing: float, seg: dict, u: float, now: float, ropes=None, prof=None) -> dict:
        from render3d import alive, footwork as FW, style
        rig = self.rig
        st = self.st
        if st is None or not 0.0 <= now - st.t <= 0.25 or math.dist(foot[:2], st.last_foot[:2]) > 40.0:
            st = self.st = FW.State(now, facing, foot)          # a new start, or television cut to him elsewhere
            self.plan_start = (None, None)
        dt = max(0.0, min(0.1, now - st.t))
        st.t = now
        FW.track_velocity(st, foot, dt)
        facing = FW.smooth_facing(st, facing, dt, max(0.16, style.get(self.legend, "turn_tau")))
        kind, feet, hands, look = seg["kind"], None, None, None
        slope = not seg["inside"] and kind not in ("climb", "cross") and foot[0] < arena.RAMP_FLAT_X + 14.0
        want = (0.3, 0.3)
        if kind in ("walk", "run") and math.hypot(*st.vel) > 3.0:
            mode, j, feet = FW.locomotion(rig, st, facing, dt, rig.cycle_in("walk"),
                                          run_cycle_in=rig.cycle_in("run") if rig.clips.get("run") else 0.0,
                                          running=kind == "run", seed=self.seed)
            if kind == "run":
                want = (0.8, 0.8)
            else:                                               # he looks along the crowd as he comes
                look = (0.38 * math.sin(now * 0.8 + self.seed), 0.0)
        elif kind in ("climb", "cross"):
            mode = kind
            if self.plan_start[0] != seg["name"]:
                lf = st.__dict__.get("last_feet_world")
                self.plan_start = (seg["name"], None if lf is None else
                                   {k: (float(a[0]), float(a[1]), foot[2]) for k, (a, _b) in lf.items()})
            start = self.plan_start[1]
            if start is not None and any(math.dist(p[:2], foot[:2]) > 40.0 for p in start.values()) and u > 0.1:
                start = None
            _x, _z, world = _stepping(seg, u, start)
            if kind == "climb":
                sw = math.sin(math.pi * u / STEP_S)
                j = P.pose(lean=13.0 if u < 5 * STEP_S else 6.0, legs=((24, 34), (24, 34)),
                           arms=((16 + 16 * sw, 14, 34), (16 - 16 * sw, 14, 34)), stance_w=9.0, head_pitch=-6.0)
            else:
                from render3d import rope_clearance as RC
                # the solver paces the duck and the hands by where he is: let it finish as his second boot lands
                if ropes is not None:
                    ropes.part(foot[0], foot[1], style="straddle", amount=_sm(u / 0.45) * _sm((2.05 - u) / 0.4), push_dir=-1.0)
                sx = foot[0] + 5.0 * _sm(u / 0.6) + 3.0 * _sm((u - 1.0) / 1.0)
                j, _hit, _amt, hands = RC.solve_rope_crossing((sx, foot[1], foot[2]), facing, P.stance(0.0), entering=True,
                                                              ropes=ropes, rig_height=rig.height)
                k = _sm((u - 1.25) / 0.65)                       # he lets go and straightens up
                if k > 0.0:
                    j = P.lerp_pose(j, P.walk(0.0), k)
                    hands = None if k > 0.12 else hands
                want = (0.75, 0.75) if hands else want
            feet = self._boots(st, rig, j, world, foot, facing)
        elif kind == "taunt":
            mode = "taunt"
            clip = _clip_for(self.legend, seg["name"], prof, self.seed)
            if seg["name"] == "ring_pose":
                if u < 1.2:                      # his signature pose, then he works the crowd
                    clip, mode = "", "pose"
                else:
                    u -= 1.2
            want = (0.45, 0.45)
            if clip == "arms_up" and rig.clips.get("taunt"):
                j = P.celebrate(P.taunt_clip(self.legend, self.seed), u, rig.clip_joints("taunt", 0.0, False, 0.0))
            else:
                j = P.taunt(clip, u, loop=True) if clip else None
            if j is None:
                j, want = self._signature(prof, u), (0.2, 0.2)
            if mode == "taunt":
                mode = f"taunt-{clip}"              # one taunt into the next is a change of pose: it blends
        elif kind == "pose":
            mode = "pose"
            j, want = self._signature(prof, u), (0.2, 0.2)
        else:
            mode = "stance"
            # waiting at ringside his arms hang; in his corner he is ready to fight
            base = P.apron_hold(now) if seg.get("apron") else P.stance(0.0) if seg["name"] == "corner" else P.ref_idle(math.sin(now * 1.3))
            j = alive.apply(base, "stance", now, f"ent-{self.legend}-{self.seed}", wear=0.0)
        if kind not in ("climb", "cross"):
            j = FW.crossfade(st, mode, j, foot, facing, now)
            if feet is None:
                feet = FW.plant_feet(st, rig, j, foot, facing, now, width=FW.stance_width(rig))
            else:
                st.planted.clear()
                st.step = None
            if mode in ("pose", "stance") or mode.startswith("taunt"):
                st.__dict__.pop("locks", None)
        else:
            j = FW.crossfade(st, mode, j, foot, facing, now)
            st.planted.clear()
            st.step = None
            st.__dict__.pop("locks", None)
        if kind not in ("climb", "cross"):
            feet = FW.fade_feet(st, rig, j, feet, foot, facing, now)
        ground = True
        if slope or kind in ("climb", "cross"):
            # not flat: how far the flat pose sits off the floor, then every boot at its own height
            flat, reach = (feet if slope else None), rig.walk_reach
            rig.skin_mats(j if slope else P.stance(0.0), ground=True, feet=flat)
            rig.walk_reach = reach                              # (the measuring solve used it up)
            # WRC36: a runner stands on his own legs, and between steps on nothing
            dz = 0.0 if st.__dict__.get("r_t") == now else float(getattr(rig, "last_ground_dz", 0.0))
            j = {k: [p[0], p[1], p[2] + dz] for k, p in j.items()}
            if hands is not None:
                hands = {k: (h[0], h[1], h[2]) for k, h in hands.items()}
            if slope:
                R = FW._rot(facing)
                f = np.asarray(foot, float)
                feet = {k: tuple(self._on_ramp(R, f, np.asarray(q, float), dz) for q in v[:2]) for k, v in feet.items()}
            else:
                feet = {k: tuple(np.asarray(q, float) + (0.0, 0.0, dz) for q in v[:2]) for k, v in feet.items()}
            ground = False
        skin = rig.skin_mats(j, ground=ground, look=look, feet=feet, hands=hands, state=st.__dict__, now=now,
                             limit=True, ground_on=() if st.__dict__.get("r_t") == now else None)
        if not ground:
            rig.last_ground_dz = 0.0
        FW.remember_feet(st, rig, foot, facing)
        k = min(1.0, dt * 7.0)
        self.fist = tuple(a + (b - a) * k for a, b in zip(self.fist, want))
        M = np.eye(4)
        M[:3, :3] = FW._rot(facing)
        M[:3, 3] = foot
        item = {"legend": self.legend, "skin": skin, "foot": tuple(float(v) for v in foot), "facing": facing,
                "fist": self.fist, "joints": j}
        try:
            item["dangle"] = (FW.hair_spring(st, rig.head_world(skin, M), dt),
                              FW.hair_spring(st, rig.bone_world("LeftForeArm", skin, M), dt, "armL", FW.TASSEL),
                              FW.hair_spring(st, rig.bone_world("RightForeArm", skin, M), dt, "armR", FW.TASSEL))
        except Exception:
            pass
        return item

    @staticmethod
    def _signature(prof, u):
        from render3d.entrance3d import _signature_pose_joints
        return _signature_pose_joints(prof.pose_style if prof is not None else "arms_wide", u)

    @staticmethod
    def _on_ramp(R, f, q, dz):
        w = R @ q + f
        return R.T @ (w + (0.0, 0.0, ground_z(float(w[0])) - f[2] + dz) - f)

    @staticmethod
    def _boots(st, rig, j, world, foot, facing):
        """Planned boot spots (their soles at the given height) as targets for the model's own feet."""
        from render3d import footwork as FW
        base = rig.model_feet(P.stance(0.0))
        R, f = FW._rot(facing), np.asarray(foot, float)
        out = {}
        for s_, p in world.items():
            an, to = np.asarray(base[s_][0], float), np.asarray(base[s_][1], float)
            low = min(base["L"][0][2], base["R"][0][2])
            a = R.T @ (np.asarray(p, float) - f)
            a[2] += low
            d = to - an
            L = math.hypot(d[0], d[1])
            out[s_] = (a, a + np.array((0.12 * L * (-1 if s_ == "L" else 1), L * 0.99, d[2])))
            j["an" + s_] = [float(v) for v in out[s_][0]]
            j["to" + s_] = [float(v) for v in out[s_][1]]
            up = max(0.0, min(1.0, (float(p[2]) - min(q[2] for q in world.values()) - 4.0) / 12.0))
            if up > 0.0:                    # a lifted leg folds with the knee out in front, not the heel behind
                hip = np.asarray(j["hip" + s_], float)
                kn = 0.5 * (hip + a) + np.array((0.0, 13.0, 3.0))
                j["kn" + s_] = [float(v) for v in np.asarray(j["kn" + s_], float) * (1.0 - up) + kn * up]
        return out


# --- television ----------------------------------------------------------------------------------
# piece -> (shot, azimuth, elevation, fov, half height at the man, aim offset (x, y, z) from his feet)
def shot(seg: dict, u: float, foot, caged: bool) -> tuple:
    """(shot name, target, azimuth, elevation, fov, half height, projection, near stands cleared 0/1)."""
    n = seg["name"]
    fx, fy, fz = foot
    if n == "stage" and u > 0.5 * seg["d"]:
        return "close", (fx, fy, fz + 46.0), 11.0, 3.0, 34.0, 44.0, 1.0
    if n in ("hidden", "curtain", "stage"):
        k = 0.0 if n == "hidden" else (_sm(u / 6.0) * 0.4 if n == "curtain" else 0.4 + 0.6 * _sm(u / seg["d"]))
        return "stage", (-428.0, 0.0, 168.0 - 8.0 * k), -9.0 + 5.0 * k, 3.0, 50.0, 122.0 - 9.0 * k, 1.0
    if n in ("ramp", "play") and foot[0] < -240.0:
        return "aisle", (fx + 6.0, fy, fz + 42.0), 15.0, 5.0, 34.0, 52.0, 1.0
    if n in ("ramp", "ramp2", "play"):
        return "behind", (fx + 34.0, 0.0, fz + 40.0), 170.0, 15.0, 46.0, 50.0, 1.0
    if n in ("wait", "steps", "ropes", "look_up"):
        return "ringside", (max(-190.0, min(-118.0, fx + 8.0)), fy, max(60.0, fz + 38.0)), -104.0, 7.0, 30.0, 56.0, 1.0
    if n in ("in_ring", "ring_pose"):
        o = 10.0 * _sm(u / 5.0) if n == "ring_pose" else 0.0
        return "hero", (fx + 2.0, fy, fz + 42.0), -62.0 + o, 15.0, 50.0 if caged else 30.0, 50.0, 1.0      # in a cage: from inside it
    if caged:
        return "screen", (-18.0, 0.0, RS.MAT_H + 66.0), 5.0, -7.0, 58.0, 76.0, 1.0
    return "screen", (-18.0, 0.0, RS.MAT_H + 74.0), 5.0, -7.0, 40.0, 80.0, 1.0
