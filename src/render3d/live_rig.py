"""Live (real-time) drawing of a rigged image-to-3D character in the game renderer.

Phase-0 test against the pre-rendered sprites (tools/blender3d/render_sprites_rig.py): the same
model, skin weights, scale and retarget (game figure joints -> the model's Mixamo bones), drawn
with GPU linear-blend skinning, base-colour texture and the sprite renderer's three camera-fixed
lights. Because it is live, poses can be interpolated between key frames and layered (breathing,
head turns) without rendering more frames.

Data: build/live/<legend>.npz + <legend>_tex0.png from tools/blender3d/export_live_rig.py.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import moderngl
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
LIVE_DIR = ROOT / "build" / "live"
SPRITE_DIR = ROOT / "build" / "sprites"

HEAD_AO_KEEP = 0.45
TASSEL_MIN_VERTS = 120          # per arm, before arm-skinned vivid points count as tassels
MAX_JOINT_DEG_PER_S = 3600.0    # 60 deg a frame: real fast motion (a hook ~45) passes, a joint flipping (100-180) is caught


def _quat(R):
    t = R[0, 0] + R[1, 1] + R[2, 2]
    if t > 0:
        k = math.sqrt(t + 1.0) * 2
        q = np.array((0.25 * k, (R[2, 1] - R[1, 2]) / k, (R[0, 2] - R[2, 0]) / k, (R[1, 0] - R[0, 1]) / k))
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        k = math.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2
        q = np.array(((R[2, 1] - R[1, 2]) / k, 0.25 * k, (R[0, 1] + R[1, 0]) / k, (R[0, 2] + R[2, 0]) / k))
    elif R[1, 1] > R[2, 2]:
        k = math.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2
        q = np.array(((R[0, 2] - R[2, 0]) / k, (R[0, 1] + R[1, 0]) / k, 0.25 * k, (R[1, 2] + R[2, 1]) / k))
    else:
        k = math.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2
        q = np.array(((R[1, 0] - R[0, 1]) / k, (R[0, 2] + R[2, 0]) / k, (R[1, 2] + R[2, 1]) / k, 0.25 * k))
    return q / np.linalg.norm(q)


def _mat(q):
    w, x, y, z = q
    return np.array(((1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
                     (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
                     (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y))))


def _limit_rot(prev, cur, max_rad):
    """cur, turned at most max_rad away from prev (slerp)."""
    qa, qb = _quat(prev), _quat(cur)
    d = float(np.dot(qa, qb))
    if d < 0.0:
        qb, d = -qb, -d
    ang = 2.0 * math.acos(min(1.0, d))
    if ang <= max_rad or ang < 1e-6:
        return cur
    k = max_rad / ang
    om = math.acos(min(1.0, d))
    q = (math.sin((1 - k) * om) * qa + math.sin(k * om) * qb) / math.sin(om)
    return _mat(q / np.linalg.norm(q))


CHILD_LIMBS = {"LeftForeArm", "RightForeArm", "LeftHand", "RightHand", "LeftLeg", "RightLeg",
               "LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase"}
# Anatomy: feet, hands and heads are scaled (about the ankle / wrist / neck joint) toward typical adult
# male proportions of the wrestler's height. Image-to-3D models come out with oversized boots, hands
# and heads in varying amounts; this evens them out. (fraction of height, typical; clamp on the scale)
ANATOMY_TARGET = {"foot": 0.152, "foot_w": 0.055 * 1.08, "hand": 0.108, "head": 0.130 * 1.08}
# (feet: boots allowed a little extra width; head: slightly heroic)
ANATOMY_CLAMP = (0.80, 1.20)
AUTO_LEG_IK = True               # every pose places the model's feet through leg IK (not bone angles)
STANCE_UPRIGHT_DEG = 11.0       # live stance: less forward lean than the baked crouch

STANCE_GUARD = 0.85              # live stance: hands in a relaxed fighter's guard (0 = the clip's arms)


def guard_pose(j: dict, k: float = 1.0) -> None:
    """Arms into a relaxed guard: fists up by the chin (the lead / left hand a little further out),
    elbows down and tucked in, not held out straight. In place, figure space."""
    hd = j["head"]
    tg = {"haL": (hd[0] - 3.5, hd[1] + 8.5, hd[2] - 7.0), "haR": (hd[0] + 3.5, hd[1] + 5.0, hd[2] - 8.0)}
    for side, sx in (("L", -1.0), ("R", 1.0)):
        sh = j["sh" + side]
        tg["el" + side] = (sh[0] + sx * 1.0, sh[1] + 5.0, sh[2] - 10.0)
    for n, t in tg.items():
        p = j[n]
        j[n] = [p[i] + (t[i] - p[i]) * k for i in range(3)]


TORSO = {
    "Hips": ("pelvis", "belly", "hipL", "hipR"),
    "Spine": ("pelvis", "chest", "hipL", "hipR"),
    "Spine1": ("belly", "chest", "shL", "shR"),
    "Spine2": ("chest", "neck", "shL", "shR"),
    "Neck": ("neck", "head", "shL", "shR"),
    "Head": ("neck", "head", "shL", "shR"),
}
LIMB = {
    "LeftArm": ("shL", "elL"), "LeftForeArm": ("elL", "haL"), "LeftHand": ("elL", "haL"),
    "RightArm": ("shR", "elR"), "RightForeArm": ("elR", "haR"), "RightHand": ("elR", "haR"),
    "LeftUpLeg": ("hipL", "knL"), "LeftLeg": ("knL", "anL"), "LeftFoot": ("anL", "toL"), "LeftToeBase": ("anL", "toL"),
    "RightUpLeg": ("hipR", "knR"), "RightLeg": ("knR", "anR"), "RightFoot": ("anR", "toR"), "RightToeBase": ("anR", "toR"),
}
SHOULDERS = {"LeftShoulder": "shL", "RightShoulder": "shR"}


def _unit(v):
    x, y, z = float(v[0]), float(v[1]), float(v[2])
    n = math.sqrt(x * x + y * y + z * z)
    return np.array((x / n, y / n, z / n)) if n > 1e-9 else np.array((x, y, z))


# (plain arithmetic for 3-vectors: numpy's per-call overhead on tiny arrays was most of the posing time)
def _frame(up, right):
    ux, uy, uz = float(up[0]), float(up[1]), float(up[2])
    n = math.sqrt(ux * ux + uy * uy + uz * uz) or 1.0
    ux, uy, uz = ux / n, uy / n, uz / n
    rx, ry, rz = float(right[0]), float(right[1]), float(right[2])
    d = rx * ux + ry * uy + rz * uz
    xx, xy, xz = rx - ux * d, ry - uy * d, rz - uz * d
    m = math.sqrt(xx * xx + xy * xy + xz * xz)
    if m > 1e-6:
        xx, xy, xz = xx / m, xy / m, xz / m
    else:
        xx, xy, xz = 1.0, 0.0, 0.0
    zx, zy, zz = xy * uz - xz * uy, xz * ux - xx * uz, xx * uy - xy * ux
    return np.array(((xx, ux, zx), (xy, uy, zy), (xz, uz, zz)))


def _rot_between(a, b):
    """Shortest rotation taking direction a onto b (mathutils rotation_difference)."""
    ax, ay, az = float(a[0]), float(a[1]), float(a[2])
    bx, by, bz = float(b[0]), float(b[1]), float(b[2])
    na = math.sqrt(ax * ax + ay * ay + az * az) or 1.0
    nb = math.sqrt(bx * bx + by * by + bz * bz) or 1.0
    ax, ay, az, bx, by, bz = ax / na, ay / na, az / na, bx / nb, by / nb, bz / nb
    vx, vy, vz = ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx
    c = ax * bx + ay * by + az * bz
    if c < -0.999999:
        axis = _unit(np.cross((ax, ay, az), (1.0, 0.0, 0.0)) if abs(ax) < 0.9 else np.cross((ax, ay, az), (0.0, 1.0, 0.0)))
        return 2.0 * np.outer(axis, axis) - np.eye(3)
    k = 1.0 / (1.0 + c)
    # I + [v]x + [v]x^2 * k
    return np.array(((1.0 - (vy * vy + vz * vz) * k, -vz + vx * vy * k, vy + vx * vz * k),
                     (vz + vx * vy * k, 1.0 - (vx * vx + vz * vz) * k, -vx + vy * vz * k),
                     (-vy + vx * vz * k, vx + vy * vz * k, 1.0 - (vx * vx + vy * vy) * k)))


class LiveRig:
    """One character: skeleton retarget + skinning data (CPU side)."""

    def __init__(self, legend: str):
        d = np.load(LIVE_DIR / f"{legend}.npz")
        self.legend = legend
        self.pos, self.nrm, self.uv = d["pos"], d["nrm"], d["uv"]
        self.bi, self.bw = d["bi"], d["bw"]
        self.ao = d["ao"] if "ao" in d.files else np.ones(len(self.pos), np.float32)
        self.names = [str(n) for n in d["names"]]
        self.parents = d["parents"]
        self.rest = d["rest"]
        self.A = d["arm_world"]
        self.Ainv = np.linalg.inv(self.A)
        self.idx = {n: i for i, n in enumerate(self.names)}
        self.rest_inv = np.linalg.inv(self.rest)
        kids = {i: [] for i in range(len(self.names))}
        for i, p in enumerate(self.parents):
            if p >= 0:
                kids[int(p)].append(i)
        order, stack = [], [self.idx["Hips"]]
        while stack:
            b = stack.pop(0)
            order.append(b)
            stack[0:0] = kids[b]
        self.order = order
        poses = json.loads((SPRITE_DIR / f"{legend}_poses.json").read_text(encoding="utf-8"))
        self.clips = poses["joints"]
        self.noground = set(poses.get("noground", []))
        self.fig_pelvis_z = float(poses["fig_pelvis_z"])
        # Baked occlusion inside thick hair meshes comes out near black (Warrior's hair read much
        # darker than his sprite): on the head and neck keep only 45 % of it.
        hn = [self.idx[n] for n in ("Head", "Neck", "HeadTop_End") if n in self.idx]
        wh = np.zeros(len(self.pos))
        for k in range(4):
            wh += np.where(np.isin(self.bi[:, k], hn), self.bw[:, k], 0.0)
        self.ao = np.where(wh > 0.5, 1.0 - (1.0 - self.ao) * HEAD_AO_KEEP, self.ao).astype(np.float32)
        hair = self._hair_mask()
        tas, tch = self._tassel_mask()
        self.dangle = np.maximum(hair, tas).astype(np.float32)
        self.height = float(np.ptp(self.pos[:, 2]))                      # inches, feet to crown
        self.anatomy = self._anatomy_scales()
        self.dangle_ch = np.where(tas > hair, tch, 0).astype(np.float32)   # 0 hair, 1 left arm, 2 right arm
        # sole sample (every 7th vertex, like the sprite renderer's ground())
        self._sub = np.arange(0, len(self.pos), 47)

    def _hair_mask(self) -> np.ndarray:
        """0..1 per vertex: hair hanging below and behind the skull (skinned to the head / neck).
        It swings on a spring driven by the head's motion (secondary motion; the models have no
        hair bones)."""
        R, A, idx = self.rest, self.A, self.idx
        if "Head" not in idx or "LeftArm" not in idx:
            return np.zeros(len(self.pos), np.float32)
        head = lambda n: (A @ R[idx[n]])[:3, 3]
        right = head("RightArm") - head("LeftArm")
        right[2] = 0.0
        right /= max(1e-6, float(np.linalg.norm(right)))
        fwd = np.cross(np.array((0.0, 0.0, 1.0)), right)
        ids = [idx[n] for n in ("Head", "Neck", "HeadTop_End") if n in idx]
        wh = np.zeros(len(self.pos))
        for k in range(4):
            wh += np.where(np.isin(self.bi[:, k], ids), self.bw[:, k], 0.0)
        rel = self.pos.astype(float) - head("Head")
        back = -(rel @ fwd)
        below = -rel[:, 2]
        m = np.clip(wh, 0, 1) * np.clip((back + 0.5) / 3.0, 0, 1) * np.clip((below + 2.0) / 6.0, 0, 1)
        return m.astype(np.float32)

    def _tassel_mask(self):
        """0..1 per vertex + arm channel: strands hanging off the arms (vivid pink / orange / yellow
        texture, skinned to an arm bone, standing off the bone line further than the arm's own
        surface) - Warrior's tassels. Models without any find nothing."""
        n = len(self.pos)
        m, ch = np.zeros(n, np.float32), np.zeros(n, np.int32)
        try:
            import pygame
            surf = pygame.image.load(str(LIVE_DIR / f"{self.legend}_tex0.png"))
        except Exception:
            return m, ch
        tw, th = surf.get_size()
        arr = pygame.surfarray.pixels3d(surf)
        u = np.clip((self.uv[:, 0] % 1.0) * (tw - 1), 0, tw - 1).astype(int)
        v = np.clip((1.0 - self.uv[:, 1] % 1.0) * (th - 1), 0, th - 1).astype(int)
        col = arr[u, v].astype(float) / 255.0
        del arr
        mx, mn = col.max(1), col.min(1)
        sat = (mx - mn) / np.maximum(1e-3, mx)
        r, g, b = col[:, 0], col[:, 1], col[:, 2]
        hue = np.degrees(np.arctan2(np.sqrt(3.0) * (g - b), 2.0 * r - g - b)) % 360.0
        vivid = (sat > 0.62) & (mx > 0.5) & (((hue > 290) & (hue < 345)) | ((hue > 14) & (hue < 42))
                                             | ((hue > 45) & (hue < 66)))
        R, A, idx = self.rest, self.A, self.idx
        head = lambda nm: (A @ R[idx[nm]])[:3, 3]
        pos = self.pos.astype(float)
        dom = self.bi[np.arange(n), np.argmax(self.bw, 1)]
        for side, a, bn in ((1, "LeftArm", "LeftForeArm"), (1, "LeftForeArm", "LeftHand"),
                            (2, "RightArm", "RightForeArm"), (2, "RightForeArm", "RightHand")):
            if a not in idx or bn not in idx:
                continue
            pa, pb = head(a), head(bn)
            seg = pb - pa
            L = float(np.linalg.norm(seg))
            d = seg / max(1e-6, L)
            tp = np.clip((pos - pa) @ d, 0.0, L)
            radial = np.linalg.norm(pos - (pa + np.outer(tp, d)), axis=1)
            mine = dom == idx[a]
            if mine.sum() < 10:
                continue
            r75 = float(np.percentile(radial[mine], 75))
            sel = mine & vivid & (radial > r75)
            m = np.where(sel, np.clip((radial - r75) / 1.2 + 0.4, 0.4, 1.0), m)
            ch = np.where(sel, side, ch)
        # real tassels are a big bunch on each arm (Warrior: 200+ points); a few stray vivid points near
        # the shoulder (a singlet strap, a wristband) are not
        for side in (1, 2):
            if int((ch == side).sum()) < TASSEL_MIN_VERTS:
                m = np.where(ch == side, 0.0, m)
                ch = np.where(ch == side, 0, ch)
        return m.astype(np.float32), ch

    def _dom(self, names, wmin=0.5):
        ids = [self.idx[n] for n in names if n in self.idx]
        w = np.zeros(len(self.pos))
        for k in range(4):
            w += np.where(np.isin(self.bi[:, k], ids), self.bw[:, k], 0.0)
        return w >= wmin

    def anatomy_measure(self) -> dict:
        """Rest-pose sizes in inches: foot length (heel to toe), hand length (wrist to fingertip),
        head height (chin to crown, approximated from the neck joint), and the height."""
        P = self.pos.astype(float)
        H = float(np.ptp(P[:, 2]))
        z0 = float(P[:, 2].min())
        head = lambda n: (self.A @ self.rest[self.idx[n]])[:3, 3]
        foot, foot_w, hand = [], [], []
        self._foot_axes = {}
        for pre in ("Left", "Right"):
            a = head(pre + "Foot")
            d = head(pre + "ToeBase") - a
            d[2] = 0.0
            d /= max(1e-6, float(np.linalg.norm(d)))
            across = np.array((-d[1], d[0], 0.0))
            self._foot_axes[pre] = (across, d)
            # the whole boot: every vertex below the ankle on this side (heels are often skinned to the shin)
            fp = P[(P[:, 2] < a[2]) & (np.sign(P[:, 0] - (head("Hips")[0])) == np.sign(a[0] - head("Hips")[0]))]
            if len(fp):
                foot.append(float(np.ptp(fp @ d)))
                foot_w.append(float(np.ptp(fp @ across)))
            hp = P[self._dom((pre + "Hand",))]
            hd = head(pre + "Hand") - head(pre + "ForeArm")
            hd /= max(1e-6, float(np.linalg.norm(hd)))
            if len(hp):
                hand.append(float(((hp - head(pre + "Hand")) @ hd).max()))
        return {"height": H, "foot": float(np.mean(foot)) if foot else 0.0,
                "foot_w": float(np.mean(foot_w)) if foot_w else 0.0,
                "hand": float(np.mean(hand)) if hand else 0.0,
                "head": float(P[:, 2].max() - head("Neck")[2]) * 0.86}

    def _anatomy_scales(self) -> list:
        """[(bone indices, pivot (rest world), scale)] for feet, hands and head."""
        if not all(n in self.idx for n in ("LeftFoot", "LeftHand", "Head", "Neck")):
            return []
        m = self.anatomy_measure()
        H = m["height"]
        lo, hi = ANATOMY_CLAMP
        sc = {k: max(lo, min(hi, ANATOMY_TARGET[k] * H / m[k])) if m[k] > 0 else 1.0 for k in ANATOMY_TARGET}
        self.anatomy_scale = sc
        head = lambda n: (self.A @ self.rest[self.idx[n]])[:3, 3]
        out = []
        for pre in ("Left", "Right"):
            across, along = self._foot_axes[pre]
            Rf = np.column_stack((across, along, (0.0, 0.0, 1.0)))
            from render3d import style
            fl, fh = style.get(self.legend, "foot_len"), style.get(self.legend, "foot_h")
            # length and width toward typical; a per-wrestler extra (style: foot_len / foot_h)
            k = Rf @ np.diag((sc["foot_w"] * fl, sc["foot"] * fl, fh)) @ Rf.T
            out.append(([self.idx[n] for n in (pre + "Foot", pre + "ToeBase") if n in self.idx], head(pre + "Foot"), k))
            out.append(([self.idx[pre + "Hand"]], head(pre + "Hand"), sc["hand"]))
        out.append(([self.idx[n] for n in ("Head", "HeadTop_End", "headfront") if n in self.idx], head("Head"), sc["head"]))
        return [(ids, piv, k if np.ndim(k) == 2 else np.eye(3) * k) for ids, piv, k in out
                if np.ndim(k) == 2 or abs(k - 1.0) > 0.01]

    def bone_world(self, name: str, skin: np.ndarray, M: np.ndarray) -> np.ndarray:
        b = self.idx[name]
        return (M @ skin[b] @ (self.A @ self.rest[b])[:, 3])[:3]

    def head_world(self, skin: np.ndarray, M: np.ndarray) -> np.ndarray:
        h = self.idx["Head"]
        return (M @ skin[h] @ (self.A @ self.rest[h])[:, 3])[:3]

    # ---- pose ----------------------------------------------------------------------------------
    def _look_rot(self, J, yaw: float, pitch: float) -> np.ndarray:
        """Armature-space rotation turning the head by (yaw, pitch) radians in figure space:
        pitch about the shoulder line (up positive), then yaw about the vertical."""
        right = np.array(J["shR"], float) - np.array(J["shL"], float)
        right[2] = 0.0
        right = _unit(right) if np.linalg.norm(right) > 1e-6 else np.array((1.0, 0.0, 0.0))
        c, s = math.cos(pitch), math.sin(pitch)
        kx = np.array(((0, -right[2], right[1]), (right[2], 0, -right[0]), (-right[1], right[0], 0)))
        Rp = np.eye(3) + s * kx + (1.0 - c) * (kx @ kx)
        cy, sy = math.cos(yaw), math.sin(yaw)
        Ry = np.array(((cy, -sy, 0.0), (sy, cy, 0.0), (0.0, 0.0, 1.0)))
        Ar = self.A[:3, :3] / np.linalg.norm(self.A[:3, 0])
        return Ar.T @ (Ry @ Rp) @ Ar

    def _prep(self, joint_names):
        """Per-bone constants of the retarget (computed once)."""
        R, idx = self.rest, self.idx
        self._jn = {n: i for i, n in enumerate(joint_names)}
        jn = self._jn
        head_of = lambda n: R[idx[n]][:3, 3]
        plan = []
        for b in self.order:
            n = self.names[b]
            p = int(self.parents[b])
            R0 = R[b][:3, :3].copy()
            local = self.rest_inv[p] @ R[b] if p >= 0 else None
            if n in TORSO:
                uf, ut, rf, rt = (jn[x] for x in TORSO[n])
                if n == "Hips":
                    up0 = head_of("Spine") - head_of("Hips")
                    right0 = head_of("RightUpLeg") - head_of("LeftUpLeg")
                else:
                    up0 = R0[:, 1]
                    right0 = head_of("RightArm") - head_of("LeftArm")
                plan.append(("T", b, p, n, local, _frame(up0, right0).T @ R0, (uf, ut, rf, rt)))
            elif n in LIMB:
                leg = ("Leg" in n) or ("Foot" in n) or ("Toe" in n)
                plan.append(("L", b, p, n, local, R0, (jn[LIMB[n][0]], jn[LIMB[n][1]], leg)))
            elif n in SHOULDERS:
                plan.append(("S", b, p, n, local, R0, (jn[SHOULDERS[n]], jn["shL"], jn["shR"])))
            else:
                plan.append(("F", b, p, n, local, R0, None))
        self._plan = plan
        head = lambda n: R[idx[n]][:3, 3]
        self._legs = {}
        for side, pre in (("L", "Left"), ("R", "Right")):
            self._legs[side] = {
                "names": (pre + "UpLeg", pre + "Leg", pre + "Foot", pre + "ToeBase"),
                "l1": float(np.linalg.norm(head(pre + "Leg") - head(pre + "UpLeg"))),
                "l2": float(np.linalg.norm(head(pre + "Foot") - head(pre + "Leg"))),
                "knee_j": jn["kn" + side], "hip_j": jn["hip" + side],
                "an_j": jn["an" + side], "to_j": jn["to" + side],
                "lf": float(np.linalg.norm(head(pre + "ToeBase") - head(pre + "Foot"))),
            }
        self._up_a = _unit(self.Ainv[:3, :3] @ np.array((0.0, 0.0, 1.0)))   # world up, in armature space
        self._arms = {}
        for side, pre in (("L", "Left"), ("R", "Right")):
            self._arms[side] = {
                "names": (pre + "Arm", pre + "ForeArm", pre + "Hand"),
                "l1": float(np.linalg.norm(head(pre + "ForeArm") - head(pre + "Arm"))),
                "l2": float(np.linalg.norm(head(pre + "Hand") - head(pre + "ForeArm"))),
                "knee_j": jn["el" + side], "hip_j": jn["sh" + side],
            }
        hips = idx["Hips"]
        self._hip_s = (self.A @ np.append(R[hips][:3, 3], 1.0))[2] / max(1e-6, self.fig_pelvis_z)

    def limit_speed(self, posed: np.ndarray, state: dict, now: float, active: bool = True) -> np.ndarray:
        """Joint speed limit across drawn frames: each bone's rotation relative to its parent turns at
        most MAX_JOINT_DEG_PER_S since the last drawn pose (a pose that would snap - an elbow
        straightening in one frame, a knee flipping side - is caught up over a few frames instead).
        Positions follow the limited rotations down the chain. state: per-wrestler dict."""
        prev = state.get("lim_L")
        last_t = state.get("lim_t")
        dt = (now - last_t) if last_t is not None else None
        out = posed.copy()
        L_now = {}
        for b in self.order:
            p = int(self.parents[b])
            if p < 0:
                continue
            L = posed[p][:3, :3].T @ posed[b][:3, :3]
            if active and prev is not None and dt is not None and 0.0 <= dt <= 0.1 and b in prev:
                # (drawn twice in one frame - a move ending - still counts as a frame's worth of motion)
                lim = math.radians(MAX_JOINT_DEG_PER_S) * max(dt, 1.0 / 60.0)
                P0 = prev[b]
                tr = (P0[0, 0] * L[0, 0] + P0[1, 0] * L[1, 0] + P0[2, 0] * L[2, 0] + P0[0, 1] * L[0, 1]
                      + P0[1, 1] * L[1, 1] + P0[2, 1] * L[2, 1] + P0[0, 2] * L[0, 2] + P0[1, 2] * L[1, 2]
                      + P0[2, 2] * L[2, 2])                        # trace(P0^T L) = 1 + 2 cos(angle)
                if tr < 1.0 + 2.0 * math.cos(lim):                 # only a joint over the limit is slerped
                    L = _limit_rot(P0, L, lim)
            L_now[b] = L
            M = out[p] @ (self.rest_inv[p] @ self.rest[b])
            out[b][:3, 3] = M[:3, 3]
            out[b][:3, :3] = out[p][:3, :3] @ L
        state["lim_L"] = L_now
        state["lim_t"] = now
        return out

    def bone_mats(self, joints: dict, look=None, feet=None, hands=None) -> np.ndarray:
        """Armature-space posed matrices (n, 4, 4), port of render_sprites_rig.pose_to.
        look: (yaw, pitch) head turn in radians relative to the chest (the neck takes 35 %).
        feet: {"L"/"R": (ankle, toe)} figure-space targets for the MODEL's own feet (leg IK with the
        model's thigh / shin lengths, knee toward the figure's knee) - planted feet, exact strides."""
        if getattr(self, "_plan", None) is None:
            self._prep(list(joints.keys()))
        jn = self._jn
        Jw = np.array([joints[n] for n in jn], float)            # figure space
        Ja = Jw @ self.Ainv[:3, :3].T                              # directions in armature space
        hip_head = (self.Ainv @ np.append(Jw[jn["pelvis"]] * self._hip_s, 1.0))[:3]
        posed = np.empty_like(self.rest)
        base = {}
        ik = {}
        eye3 = np.eye(3)
        for kind, b, p, n, local, C, ref in self._plan:
            follow = posed[p] @ local if p >= 0 else self.rest[b]
            if kind == "F":
                posed[b] = follow
                continue
            if kind == "T":
                uf, ut, rf, rt = ref
                Rot = _frame(Ja[ut] - Ja[uf], Ja[rt] - Ja[rf])
                Rd = Rot @ C
                base[n] = Rot @ (C @ self.rest[b][:3, :3].T)
                if look is not None and (n == "Neck" or n == "Head"):
                    share = 0.35 if n == "Neck" else 1.0
                    Rd = self._look_rot(joints, look[0] * share, look[1] * share) @ Rd
            elif kind == "L":
                a, t, leg = ref
                if n in CHILD_LIMBS:
                    # forearm / hand / shin / foot / toe: start from the parent bone's posed frame and swing
                    # the shortest way onto the target - the joint bends like a hinge and never gathers
                    # twist (a hand that follows its forearm can't spin round; the elbow can't corkscrew)
                    R1 = follow[:3, :3]
                else:
                    R1 = base.get("Hips" if leg else "Spine2", eye3) @ C
                dirv = Ja[t] - Ja[a]
                if leg and (feet or AUTO_LEG_IK):
                    if n.endswith("UpLeg"):
                        self._leg_ik(n, follow[:3, 3], Ja, feet or {}, ik)
                elif hands and not leg and n in ("LeftArm", "RightArm"):
                    self._chain_ik(self._arms["L" if n.startswith("Left") else "R"], follow[:3, 3], Ja,
                                   hands.get("L" if n.startswith("Left") else "R"), ik)
                if n in ik:
                    dirv = ik[n]
                Rd = _rot_between(R1[:, 1], dirv) @ R1
            else:
                sh, l, r = ref
                R1 = base.get("Spine2", eye3) @ C
                Rd = _rot_between(R1[:, 1], Ja[sh] - (Ja[l] + Ja[r]) * 0.5) @ R1
            M = np.eye(4)
            M[:3, :3] = Rd
            M[:3, 3] = hip_head if n == "Hips" else follow[:3, 3]
            posed[b] = M
        return posed

    def _chain_ik(self, L: dict, root_arm, Ja, tgt, out: dict) -> None:
        """Two-bone IK (armature space) for an arm: root -> elbow -> hand target; the hand keeps
        the forearm's line. tgt: figure-space hand point or None."""
        if tgt is None:
            return
        hand = (self.Ainv @ np.append(np.asarray(tgt, float), 1.0))[:3]
        d_vec = hand - root_arm
        d = float(np.linalg.norm(d_vec))
        l1, l2 = L["l1"], L["l2"]
        reach = (l1 + l2) * 0.995
        if d > reach:
            hand = root_arm + d_vec / d * reach
            d = reach
        d = max(d, abs(l1 - l2) + 1e-3)
        u = (hand - root_arm) / max(1e-9, float(np.linalg.norm(hand - root_arm)))
        pole = Ja[L["knee_j"]] - Ja[L["hip_j"]]
        pole = pole - u * float(np.dot(pole, u))
        pn = float(np.linalg.norm(pole))
        pole = pole / pn if pn > 1e-9 else np.array((0.0, 0.0, -1.0))
        a = (l1 * l1 - l2 * l2 + d * d) / (2.0 * d)
        h = math.sqrt(max(0.0, l1 * l1 - a * a))
        elbow = root_arm + u * a + pole * h
        up, lo, hd = L["names"]
        out[up] = elbow - root_arm
        out[lo] = hand - elbow
        out[hd] = hand - elbow

    def _leg_ik(self, upleg: str, hip_arm, Ja, feet, out: dict) -> None:
        """Two-bone leg IK on the MODEL's own thigh / shin.

        Target: feet[side] = (ankle, toe[, knee direction]) in figure space, or - with no target -
        the game figure's own ankle and toe, measured from its hip and scaled to this model's leg
        length (so feet land where the pose means them, on legs 15-25 % shorter than the figure's).
        Knee direction: the explicit one, else a blend of the figure's knee and the foot's forward
        direction; it never points back past the foot (no knee flipping through a deep bend)."""
        side = "L" if upleg.startswith("Left") else "R"
        L = self._legs[side]
        l1, l2 = L["l1"], L["l2"]
        tgt = feet.get(side)
        pole_hint = None
        if tgt is None:
            fh, fk, fa, ft = Ja[L["hip_j"]], Ja[L["knee_j"]], Ja[L["an_j"]], Ja[L["to_j"]]
            fig_len = float(np.linalg.norm(fk - fh) + np.linalg.norm(fa - fk))
            k = (l1 + l2) / max(1e-6, fig_len)
            ankle = hip_arm + (fa - fh) * k
            fdir = ft - fa
            toe_a = ankle + _unit(fdir) * L["lf"] if np.linalg.norm(fdir) > 1e-6 else None
        else:
            ankle = (self.Ainv @ np.append(np.asarray(tgt[0], float), 1.0))[:3]
            toe_a = (self.Ainv @ np.append(np.asarray(tgt[1], float), 1.0))[:3] if tgt[1] is not None else None
            if len(tgt) > 2 and tgt[2] is not None:
                pole_hint = self.Ainv[:3, :3] @ np.asarray(tgt[2], float)
        d_vec = ankle - hip_arm
        d = float(np.linalg.norm(d_vec))
        reach = (l1 + l2) * 0.999
        if d > reach:
            ankle = hip_arm + d_vec / d * reach
            d = reach
        d = max(d, abs(l1 - l2) + 1e-3)
        u = (ankle - hip_arm) / max(1e-9, float(np.linalg.norm(ankle - hip_arm)))

        def perp(v):
            v = np.asarray(v, float) - u * float(np.dot(v, u))
            n_ = float(np.linalg.norm(v))
            return (v / n_, n_) if n_ > 1e-6 else (None, 0.0)
        if pole_hint is not None:
            pole, _ = perp(pole_hint)
        else:
            kp, km = perp(Ja[L["knee_j"]] - Ja[L["hip_j"]])
            fwd = (toe_a - ankle) if toe_a is not None else (Ja[L["to_j"]] - Ja[L["an_j"]])
            fwd = fwd - self._up_a * float(np.dot(fwd, self._up_a))       # the foot's heading, level
            fp, fm = perp(fwd)
            fig_len = float(np.linalg.norm(Ja[L["knee_j"]] - Ja[L["hip_j"]])) or 1.0
            wk = min(1.0, km / (0.25 * fig_len))                         # a clearly bent figure knee counts
            if kp is not None and fp is not None:
                pole = _unit(kp * (0.35 + 0.65 * wk) + fp * (1.0 - 0.5 * wk))
                if float(np.dot(pole, fp)) < 0.0 and wk < 0.5:
                    pole = fp            # a nearly straight leg: the knee may not point back past the foot
                # (a clearly bent figure knee - kneeling, sitting, getting up with the toes pointing back -
                #  keeps its own direction; forcing it after the foot flipped the knee every frame)
            else:
                pole = kp if kp is not None else fp
            if pole is None:
                pole, _ = perp(self._up_a)
        if pole is None:
            pole = np.array((0.0, 0.0, 1.0))
        a = (l1 * l1 - l2 * l2 + d * d) / (2.0 * d)
        h = math.sqrt(max(0.0, l1 * l1 - a * a))
        knee = hip_arm + u * a + pole * h
        up, lo, foot, toe = L["names"]
        out[up] = knee - hip_arm
        out[lo] = ankle - knee
        if toe_a is not None and float(np.linalg.norm(toe_a - ankle)) > 1e-6:
            out[foot] = toe_a - ankle
            out[toe] = toe_a - ankle

    def leg_info(self, joints: dict, side: str = "R"):
        """(hip, thigh length, shin length) of the MODEL's leg for this pose, in figure space / inches."""
        P = self.bone_mats(joints)
        L = self._legs[side]
        sc = float(np.linalg.norm(self.A[:3, 0]))
        hip = (self.A @ P[self.idx[L["names"][0]]])[:3, 3].copy()
        return hip, L["l1"] * sc, L["l2"] * sc

    def model_feet(self, joints: dict, look=None) -> dict:
        """Where the MODEL's feet are for this pose (figure space, before grounding):
        {"L"/"R": (ankle, toe)} from its LeftFoot / LeftToeBase bone heads."""
        P = self.bone_mats(joints, look)
        out = {}
        for side, (_up, _lo, foot, toe) in ((s_, self._legs[s_]["names"]) for s_ in ("L", "R")):
            out[side] = ((self.A @ P[self.idx[foot]])[:3, 3].copy(), (self.A @ P[self.idx[toe]])[:3, 3].copy())
        return out

    def cycle_in(self, clip: str = "walk", samples: int = 48, sampler=None) -> float:
        """Body travel per cycle of a locomotion clip ON THIS MODEL (its own leg lengths): the
        backward sweep of the supporting (lower) foot, summed over the cycle. Feet don't skate when
        the cycle phase advances by distance travelled / this."""
        cache = self.__dict__.setdefault("_cycle_in", {})
        if clip in cache:
            return cache[clip]
        if sampler is None:
            from render3d import poses as P
            sampler = {"walk": P.walk, "run": P.run}.get(clip)     # what the live gait actually plays
        fl, fr = self.idx["LeftFoot"], self.idx["RightFoot"]
        pts = []
        for i in range(samples):
            P = self.bone_mats(sampler(i / samples) if sampler is not None else self.clip_joints(clip, i / samples, True))
            pts.append(((self.A @ P[fl])[:3, 3], (self.A @ P[fr])[:3, 3]))
        tot = 0.0
        for i in range(samples):
            a0, b0 = pts[i]
            a1, b1 = pts[(i + 1) % samples]
            tot += -((a1[1] - a0[1]) if a0[2] < b0[2] else (b1[1] - b0[1]))
        cache[clip] = max(8.0, tot)
        floors = self.__dict__.setdefault("gait_floor", {})
        floors[clip] = float(min(min(a[2], b[2]) for a, b in pts))     # lowest ankle over the cycle
        return cache[clip]

    def skin_mats(self, joints: dict, ground: bool = True, look=None, feet=None, hands=None,
                  state: dict | None = None, now: float = 0.0, limit: bool = True) -> np.ndarray:
        """World(figure)-space skinning matrices (n, 4, 4): rest world vertex -> posed figure space.
        state / now: per-wrestler memory for the joint speed limit (None: no limit)."""
        posed = self.bone_mats(joints, look, feet, hands)
        if state is not None and MAX_JOINT_DEG_PER_S:
            posed = self.limit_speed(posed, state, now, limit)
        L, Rn = self._legs["L"]["names"], self._legs["R"]["names"]
        self.last_feet = {s_: ((self.A @ posed[self.idx[n[2]]])[:3, 3].copy(), (self.A @ posed[self.idx[n[3]]])[:3, 3].copy())
                          for s_, n in (("L", L), ("R", Rn))}     # figure space, before grounding
        S = self.A @ posed @ self.rest_inv @ self.Ainv
        for ids, piv, k in getattr(self, "anatomy", ()):
            Sc = np.eye(4)
            Sc[:3, :3] = k
            Sc[:3, 3] = piv - k @ piv                                    # scale about the joint
            S[ids] = S[ids] @ Sc
        if ground:
            sub = self._sub
            p = np.append(self.pos[sub], np.ones((len(sub), 1), np.float32), axis=1).astype(np.float64)
            out = np.zeros((len(sub), 3))
            for k in range(4):
                w = self.bw[sub, k][:, None]
                out += w * np.einsum("nij,nj->ni", S[self.bi[sub, k]], p)[:, :3]
            zmin = float(out[:, 2].min())
            S[:, 2, 3] -= zmin
        return S

    def clip_joints(self, clip: str, u: float, loop: bool, smooth: bool = True) -> dict | None:
        j = self._clip_joints(clip, u, loop, smooth)
        if j is not None and clip == "stance" and STANCE_UPRIGHT_DEG:
            # a fighter's stance, more upright than the lock-up-ready crouch the clip was made for,
            # so two men squared up leave room for a punch to travel
            from render3d.alive import UPPER, _pitch_about
            j = {n: list(v) for n, v in j.items()}
            _pitch_about(j, UPPER, list(j["pelvis"]), -math.radians(STANCE_UPRIGHT_DEG))
            if STANCE_GUARD:
                guard_pose(j, STANCE_GUARD)
        return j

    def _clip_joints(self, clip: str, u: float, loop: bool, smooth: bool = True) -> dict | None:
        frames = self.clips.get(clip)
        if not frames:
            return None
        n = len(frames)
        if not smooth:
            i = int(u * n) % n if loop else min(n - 1, max(0, int(round(u * (n - 1)))))
            return frames[i]
        f = (u * n) % n if loop else min(n - 1.0, max(0.0, u * (n - 1)))
        i0 = int(math.floor(f))
        i1 = (i0 + 1) % n if loop else min(n - 1, i0 + 1)
        t = f - i0
        a, b = frames[i0], frames[i1]
        return {k: [a[k][c] * (1.0 - t) + b[k][c] * t for c in range(3)] for k in a}


# ---- GPU side ------------------------------------------------------------------------------------
VS = """
#version 330
uniform mat4 u_vp;
uniform mat4 u_model;
uniform mat4 u_bones[32];
uniform mat4 u_light_vp;
uniform vec3 u_dangle[3];
in vec3 in_pos; in vec3 in_norm; in vec2 in_uv; in vec4 in_bi; in vec4 in_bw; in float in_ao; in float in_dangle;
in float in_dch;
out vec3 v_n; out vec2 v_uv; out float v_ao; out vec4 v_shadow;
void main() {
    mat4 S = u_bones[int(in_bi.x)] * in_bw.x + u_bones[int(in_bi.y)] * in_bw.y
           + u_bones[int(in_bi.z)] * in_bw.z + u_bones[int(in_bi.w)] * in_bw.w;
    vec4 p = u_model * S * vec4(in_pos, 1.0);
    p.xyz += u_dangle[int(in_dch + 0.5)] * in_dangle;
    v_n = normalize(mat3(u_model) * mat3(S) * in_norm);
    v_uv = in_uv;
    v_ao = in_ao;
    v_shadow = u_light_vp * p;
    gl_Position = u_vp * p;
}
"""
FS = """
#version 330
uniform sampler2D u_tex;
uniform vec3 u_l0; uniform vec3 u_l1; uniform vec3 u_l2;
uniform vec3 u_view;
uniform vec4 u_tint;
uniform sampler2DShadow u_shadow_map;
uniform vec3 u_arena_key;    // the arena key light (the one that casts the ring's shadows)
uniform float u_shadow_on;
in vec3 v_n; in vec2 v_uv; in float v_ao; in vec4 v_shadow;
out vec4 f_col;
float shadow_at(vec4 sc, float ndl) {
    vec3 pr = sc.xyz / sc.w * 0.5 + 0.5;
    if (pr.x < 0.0 || pr.x > 1.0 || pr.y < 0.0 || pr.y > 1.0 || pr.z > 1.0) return 1.0;
    float bias = max(0.0025 * (1.0 - ndl), 0.0009);
    vec2 tx = 1.0 / vec2(textureSize(u_shadow_map, 0));
    float s = 0.0;
    for (int dx = -1; dx <= 1; dx++)
        for (int dy = -1; dy <= 1; dy++)
            s += texture(u_shadow_map, vec3(pr.xy + vec2(dx, dy) * tx * 1.5, pr.z - bias));
    return s / 9.0;
}
void main() {
    vec3 alb = pow(texture(u_tex, v_uv).rgb, vec3(2.2));
    vec3 n = normalize(v_n);
    if (dot(n, u_view) < 0.0) n = -n;
    float ao = mix(0.38, 1.0, smoothstep(0.0, 0.9, v_ao));
    // body-on-body shadows from the arena key light (an arm across the chest, a man carried)
    float sh = (u_shadow_on > 0.5) ? shadow_at(v_shadow, max(dot(n, u_arena_key), 0.0)) : 1.0;
    float occl = mix(0.55, 1.0, sh);
    // the sprite renders' lights: key, fill, rim (sun, camera-fixed) + grey-blue ambient
    vec3 lit = vec3(0.32, 0.34, 0.40) * 0.55 * ao
             + vec3(1.0, 0.97, 0.92) * 4.2 / 3.14159 * max(dot(n, u_l0), 0.0) * mix(0.7, 1.0, ao) * occl
             + vec3(0.85, 0.90, 1.0) * 1.0 / 3.14159 * max(dot(n, u_l1), 0.0) * ao
             + vec3(0.90, 0.95, 1.0) * 3.0 / 3.14159 * max(dot(n, u_l2), 0.0) * mix(0.8, 1.0, ao);
    vec3 c = alb * lit;
    c = c / (1.0 + c * 0.35);                         // soft shoulder, like the Standard + contrast look
    c = pow(c, vec3(1.0 / 2.2));
    c = clamp((c - 0.5) * 1.12 + 0.5, 0.0, 1.0);      // "Medium High Contrast"
    f_col = vec4(c * u_tint.rgb, 1.0);
}
"""

VS_SHADOW = """
#version 330
uniform mat4 u_light_vp;
uniform mat4 u_model;
uniform mat4 u_bones[32];
uniform vec3 u_dangle[3];
in vec3 in_pos; in vec4 in_bi; in vec4 in_bw; in float in_dangle; in float in_dch;
void main() {
    mat4 S = u_bones[int(in_bi.x)] * in_bw.x + u_bones[int(in_bi.y)] * in_bw.y
           + u_bones[int(in_bi.z)] * in_bw.z + u_bones[int(in_bi.w)] * in_bw.w;
    vec4 p = u_model * S * vec4(in_pos, 1.0);
    p.xyz += u_dangle[int(in_dch + 0.5)] * in_dangle;
    gl_Position = u_light_vp * p;
}
"""

# sprite renderer lights (Blender sun rotations, camera at azimuth -90)
_BLENDER_SUNS = ((50.0, 0.0, -35.0), (70.0, 0.0, 60.0), (-60.0, 0.0, 15.0))


def _sun_dir(rx, ry, rz):
    """Direction TOWARD a Blender sun with XYZ euler rotation (degrees)."""
    rx, ry, rz = (math.radians(a) for a in (rx, ry, rz))
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    Rx = np.array(((1, 0, 0), (0, cx, -sx), (0, sx, cx)))
    Ry = np.array(((cy, 0, sy), (0, 1, 0), (-sy, 0, cy)))
    Rz = np.array(((cz, -sz, 0), (sz, cz, 0), (0, 0, 1)))
    return (Rz @ Ry @ Rx) @ np.array((0.0, 0.0, 1.0))


class LiveDrawer:
    """GL resources for live characters; draw() is called inside WrestlingRenderer.render."""

    def __init__(self, ctx: moderngl.Context):
        self.ctx = ctx
        self.prog = ctx.program(vertex_shader=VS, fragment_shader=FS)
        self.prog_sh = ctx.program(vertex_shader=VS_SHADOW, fragment_shader="#version 330\nvoid main() {}")
        self.models: dict[str, tuple] = {}

    def model(self, legend: str):
        m = self.models.get(legend)
        if m is None:
            import pygame
            rig = LiveRig(legend)
            data = np.hstack((rig.pos, rig.nrm, rig.uv, rig.bi.astype(np.float32), rig.bw,
                              rig.ao[:, None], rig.dangle[:, None], rig.dangle_ch[:, None])).astype("f4")
            vbo = self.ctx.buffer(data.tobytes())
            vao = self.ctx.vertex_array(self.prog, [(vbo, "3f 3f 2f 4f 4f 1f 1f 1f", "in_pos", "in_norm", "in_uv",
                                                     "in_bi", "in_bw", "in_ao", "in_dangle", "in_dch")])
            vao_sh = self.ctx.vertex_array(self.prog_sh, [(vbo, "3f 12x 8x 4f 4f 4x 1f 1f", "in_pos", "in_bi", "in_bw",
                                                           "in_dangle", "in_dch")])
            surf = pygame.image.load(str(LIVE_DIR / f"{legend}_tex0.png"))
            surf = pygame.transform.flip(surf, False, True)
            tex = self.ctx.texture(surf.get_size(), 4, pygame.image.tobytes(surf, "RGBA"))
            tex.build_mipmaps()
            tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
            m = self.models[legend] = (rig, vao, tex, len(rig.pos), vao_sh)
        return m

    @staticmethod
    def _bones_model(it):
        bones = np.zeros((32, 4, 4), np.float32)
        bones[:len(it["skin"])] = it["skin"]
        a = it["facing"] - math.pi / 2.0
        ca, sa = math.cos(a), math.sin(a)
        M = np.eye(4)
        M[0, 0], M[0, 1], M[1, 0], M[1, 1] = ca, -sa, sa, ca
        M[:3, 3] = it["foot"]
        return np.ascontiguousarray(bones.transpose(0, 2, 1), dtype="f4").tobytes(), M

    def draw_shadow(self, light_vp: np.ndarray, items: list[dict]) -> None:
        """Depth into the renderer's shadow map (bound by the caller): live bodies cast shadows."""
        from render3d.renderer import _gl
        ps = self.prog_sh
        ps["u_light_vp"].write(_gl(light_vp))
        for it in items:
            _rig, _vao, _tex, n, vao_sh = self.model(it["legend"])
            bones, M = self._bones_model(it)
            ps["u_bones"].write(bones)
            ps["u_model"].write(_gl(M))
            ps["u_dangle"].write(np.asarray(it.get("dangle", np.zeros((3, 3))), dtype="f4").reshape(3, 3).tobytes())
            vao_sh.render(moderngl.TRIANGLES, vertices=n)

    def draw(self, vp: np.ndarray, cam, items: list[dict], light_vp=None, shadow_tex=None, key_dir=None) -> None:
        """items: {legend, skin (n,4,4) figure-space skinning mats, foot (x,y,z), facing, tint?}"""
        if not items:
            return
        from render3d.renderer import _gl
        ctx, pr = self.ctx, self.prog
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.CULL_FACE)
        pr["u_vp"].write(_gl(vp))
        if light_vp is not None and shadow_tex is not None:
            pr["u_light_vp"].write(_gl(light_vp))
            shadow_tex.use(location=7)
            pr["u_shadow_map"].value = 7
            pr["u_shadow_on"].value = 1.0
            pr["u_arena_key"].value = tuple(float(x) for x in key_dir)
        else:
            pr["u_light_vp"].write(_gl(np.eye(4)))
            pr["u_shadow_on"].value = 0.0
        turn = math.radians(cam.azimuth_deg + 90.0)       # Blender camera sat at azimuth -90
        c, s = math.cos(turn), math.sin(turn)
        Rz = np.array(((c, -s, 0), (s, c, 0), (0, 0, 1)))
        for name, sun in zip(("u_l0", "u_l1", "u_l2"), _BLENDER_SUNS):
            pr[name].value = tuple(float(x) for x in Rz @ _sun_dir(*sun))
        az, el = math.radians(cam.azimuth_deg), math.radians(cam.elevation_deg)
        pr["u_view"].value = (math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el))
        for it in items:
            rig, vao, tex, n, _vsh = self.model(it["legend"])
            bones, M = self._bones_model(it)
            pr["u_bones"].write(bones)
            pr["u_model"].write(_gl(M))
            pr["u_dangle"].write(np.asarray(it.get("dangle", np.zeros((3, 3))), dtype="f4").reshape(3, 3).tobytes())
            pr["u_tint"].value = tuple(float(x) for x in it.get("tint", (1.0, 1.0, 1.0, 1.0)))
            tex.use(location=6)
            pr["u_tex"].value = 6
            vao.render(moderngl.TRIANGLES, vertices=n)
