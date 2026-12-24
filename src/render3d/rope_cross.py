"""WRC45: draws a man going through the ropes (the paths are in ring_cross): every boot on the mat, the apron or the
floor, and his hands on the ropes. The ropes themselves give way to his body in render3d.rope_contact."""
from __future__ import annotations

import math

import numpy as np

import ring_cross as X
from render3d import ring_spec as RS

GRIP, PRESS = 0.85, 0.10
OUT = (4.0, -2.0, -7.0)          # which way his elbow hangs (right arm: out, ahead, up)
HAND_V = 230.0                   # inches a second a hand travels, from his shoulder
PALM = 3.4                       # from the wrist to what the fist has hold of


def hip_height(rig) -> float:
    """The model's hips over the mat as he stands."""
    h = rig.__dict__.get("_stand_hip")
    if h is None:
        from render3d import poses as P
        S = rig.skin_mats(P.pose(lean=4, legs=((3, 5), (-1, 5)), arms=((8, 10, 20), (8, 10, 20)), stance_w=4.0), ground=True)
        h = rig._stand_hip = float(rig.bone_world("Hips", S, np.eye(4))[2])
    return h


def _hip_of(rig, j) -> float:
    """What pelvis height in the figure puts the model's hips where they belong: hips = a + b * pelvis."""
    ab = rig.__dict__.get("_hip_line")
    if ab is None:
        from render3d import poses as P
        q = []
        for z in (0.0, 40.0):
            p = {k: (v[0], v[1], v[2] + z) for k, v in P.pose(lean=0, ground=False).items()}
            q.append(float(rig.bone_world("Hips", rig.skin_mats(p, ground=False, limit=False), np.eye(4))[2]))
        ab = rig._hip_line = (q[0], (q[1] - q[0]) / 40.0)
    return ab


def place(c: dict, rig):
    """((x, y, z) under his hips, facing, the moment's parts)"""
    d = X.moment(c, None, hip_height(rig))
    x, y = X.spot(c, d["n"], d["s"])
    nx, ny = X.NORMALS[c["side"]]
    return (x, y, float(RS.MAT_H)), math.atan2(ny, nx) + math.radians(d["yaw"]), d


def _pitched(yaw: float, toe: float, L: float):
    a, p = math.radians(yaw), math.radians(toe)
    return L * math.cos(a) * math.cos(p), L * math.sin(a) * math.cos(p), L * math.sin(p)


def _arms(c: dict, d: dict) -> tuple:
    """A hand with nothing to hold: by his side; out for balance as he drops to the floor; ahead as he bends."""
    kind, t = X.piece(c)
    bend = max(0.0, min(1.0, abs(d["lean"]) / 70.0))
    up = max(0.0, math.sin(math.pi * min(1.0, t / X.HOP_S))) if kind == "hop" else 0.0
    a = (8.0 + 40.0 * bend + 22.0 * up, 12.0 + 26.0 * up + 6.0 * bend, 24.0 + 16.0 * bend + 10.0 * up)
    return a, (a[0] + 4.0, a[1], a[2])


def _rounded(j: dict, lean: float, d: dict, fig) -> dict:
    """A bent man's back is round: his hips tip half the way from his legs to his back, his shoulders a little past it.
    (With it dead straight all the bend was at the hip joint and his trunks came away from his back.)"""
    hip = np.asarray(j["pelvis"], float)
    legs = [fig(*d[s]) - hip for s in ("L", "R")]
    low = [max(0.05, -v[2]) for v in legs]                               # the leg he stands on says the most
    leg = sum(w * v for w, v in zip(low, legs)) / sum(low)
    phi = math.degrees(math.atan2(-leg[1], max(1.0, -leg[2])))
    flex = max(-40.0, min(80.0, lean - phi))
    a0, a1, a2 = (math.radians(lean + k * flex) for k in (-0.5, -0.12, 0.14))
    turn = a2 - math.radians(lean)
    up = lambda a, L: np.array((0.0, L * math.sin(a), L * math.cos(a)))
    old, belly = np.asarray(j["chest"], float), hip + up(a0, 7.5)
    chest = belly + up(a1, 7.7)
    cs, sn = math.cos(turn), math.sin(turn)
    out = dict(j)
    out["belly"], out["chest"] = belly.tolist(), chest.tolist()
    for k in ("neck", "head", "shL", "shR", "elL", "elR", "haL", "haR"):
        v = np.asarray(j[k], float) - old
        out[k] = [float(chest[0] + v[0]), float(chest[1] + v[1] * cs + v[2] * sn), float(chest[2] - v[1] * sn + v[2] * cs)]
    return out


def pose(c: dict, d: dict, rig, foot, facing: float, ropes=None):
    """(joints, feet, hands) in the figure's frame."""
    from render3d import footwork as FW, poses as P
    R, f0 = FW._rot(facing), np.asarray(foot, float)

    def fig(n, s, z):
        x, y = X.spot(c, n, s)
        return R.T @ (np.array((x, y, RS.MAT_H + z)) - f0)
    prone = d["lean"] > 60.0 and d["pole"] > 60.0
    j = P.pose(lean=d["lean"], legs=((20, 30), (20, 30)), arms=_arms(c, d), stance_w=4.0,
               head_pitch=d["head"], ground=False)
    a, b = _hip_of(rig, j)
    dz = (d["z"] - a) / b
    j = {k: [v[0], v[1], v[2] + dz] for k, v in j.items()}
    j = _rounded(j, d["lean"], d, fig)
    base = rig.model_feet(P.stance(0.0))
    feet = {}
    tip = math.radians(d["pole"])
    ahead = np.array((0.0, math.cos(tip), -math.sin(tip)))                 # the way the front of his hips looks
    for s_ in ("L", "R"):
        toe0 = np.asarray(base[s_][1], float) - np.asarray(base[s_][0], float)
        L = math.hypot(toe0[0], toe0[1])
        n, s, z = d[s_]
        up = float(rig._rest_ankle_z[s_])                                  # the model's own ankle over its sole
        an = fig(n, s, z + up)
        dn, ds, dzz = _pitched(d[s_ + "yaw"], d[s_ + "toe"], L)
        to = fig(n + dn, s + ds, z + up + toe0[2] * math.cos(math.radians(d[s_ + "toe"])) + dzz)
        feet[s_] = (an, to)
        hip = np.asarray(j["hip" + s_], float)
        half = 0.5 * math.dist(hip, an)
        out = math.sqrt(max(4.0, 17.5 ** 2 - half * half))
        lift = max(0.0, min(1.0, (z - 6.0) / 16.0)) if c["way"] == "step" and not prone else 0.0
        way = ahead + np.array((0.0, 0.0, 0.55 * lift))
        kn = 0.5 * (hip + an) + way / np.linalg.norm(way) * out
        j["an" + s_], j["to" + s_], j["kn" + s_] = [float(v) for v in an], [float(v) for v in to], [float(v) for v in kn]
    return _hold(c, d, rig, j, feet, R, f0, fig, ropes)


def _hold(c, d, rig, j, feet, R, f0, fig, ropes):
    """His hands on the ropes or the canvas. Worked out on the model's own bones: the fist, not the wrist, is on the
    rope, where he can reach it, and a rope out of his reach he leaves alone."""
    A, idx = rig.A, rig.idx
    at = lambda M, n: (A @ M[idx[n]])[:3, 3]
    pre = {"L": "Left", "R": "Right"}
    free = rig.bone_mats(j, None, feet).copy()
    l1, l2 = (rig._arms["L"][k] * rig._arm_scale for k in ("l1", "l2"))
    arm = (l1 + l2 + PALM) * 0.975
    o, e = (np.append(X.spot(c, 0.0, k), 0.0) for k in (0.0, 1.0))
    hands, j = {}, dict(j)
    seen, now = c.setdefault("hands_at", {}), c["t"]                       # an arm takes its time from one hold to the next
    for s_ in ("L", "R"):
        w, strand, s, n = d["hands"].get(s_, (0.0, 2, 0.0, 0.0))
        if w <= 0.0 and s_ not in seen and now < 0.2:
            continue                                                       # his arms are still coming out of what he was doing
        sh, ha = at(free, pre[s_] + "Arm"), at(free, pre[s_] + "Hand")
        if strand >= 0:
            def rope(q):
                if ropes is None:
                    return fig(0.0, q, RS.ROPE_HEIGHTS[strand] - 1.0)
                side, along, _d = ropes.side_of(*X.spot(c, 0.0, q))
                return R.T @ (ropes.point(side, strand, along) - f0)
            s0 = float(np.dot(R @ sh + f0 - o, e - o))                     # his shoulder's place along the rope
            far = math.dist(rope(s0), sh)
            w *= X._sm((arm + 0.4 - far) / 1.6)
            most = math.sqrt(max(0.0, arm * arm - far * far)) * 0.94
            least = math.sqrt(max(0.0, 12.0 ** 2 - far * far))                # nor right against his shoulder
            sg = 1.0 if s >= 0.0 else -1.0
            tgt = rope(s0 + sg * min(most, max(least, sg * (s - s0))))
            palm = PALM
        else:
            tgt, palm = fig(n, s, 1.4), 0.0
        out = np.array(OUT) * ((-1.0, 1.0, 1.0) if s_ == "L" else (1.0, 1.0, 1.0))
        el, wrist = _reach(sh, tgt, l1, l2, palm, out)
        p, bend = ha + (wrist - ha) * w, (at(free, pre[s_] + "ForeArm") - sh) * (1.0 - w) + (el - sh) * w
        last = seen.get(s_)
        if last is not None and 0.0 <= now - last[0] < 0.2:
            q0, b0 = R.T @ last[1], R.T @ last[2]                          # from his shoulder, as he turns
            step, most = (p - sh) - q0, HAND_V * (now - last[0])
            far = float(np.linalg.norm(step))
            if far > most:
                p, bend = sh + q0 + step * (most / far), b0 + (bend - b0) * (most / far)
        seen[s_] = (now, R @ (p - sh), R @ bend)
        hands[s_] = (p, bend)
        j["ha" + s_], j["el" + s_] = p.tolist(), (sh + bend).tolist()
    return j, feet, hands or None


def _reach(sh, tgt, l1: float, l2: float, palm: float, out):
    """(elbow, wrist) of an arm whose fist, palm inches past the wrist, is on tgt; the elbow points out."""
    b = l2 + palm
    v = tgt - sh
    d = min(max(float(np.linalg.norm(v)), 1e-3), (l1 + b) * 0.985)
    u = v / np.linalg.norm(v)
    a = max(-l1, min(l1, (l1 * l1 - b * b + d * d) / (2.0 * d)))
    side = out - u * float(np.dot(out, u))
    el = sh + u * a + side / max(1e-6, float(np.linalg.norm(side))) * math.sqrt(max(0.0, l1 * l1 - a * a))
    end = sh + u * d
    return el, el + (end - el) * (l2 / max(1e-6, float(np.linalg.norm(end - el))))


def fists(d: dict) -> tuple:
    return tuple((GRIP if d["hands"][s][1] >= 0 else PRESS) if s in d["hands"] else 0.35 for s in ("L", "R"))
