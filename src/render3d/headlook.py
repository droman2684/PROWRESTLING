"""Phase 2: heads that look at things (live characters, render3d.live_rig).

Each wrestler's head turns (yaw) and tilts (pitch) toward what he cares about, on a damped spring
so it moves like a neck, not a camera:

  standing / walking / striking   the opponent's head; a downed opponent's body
  covering                        the referee (watching the count)
  taunting                        out to the crowd, chin up
  nothing close                   now and then a glance at the referee or the crowd
  struck                          the head snaps away from the blow (a punch rocks it back,
                                  a kick doubles it down), then the spring brings it back
  moves, lock-ups, falls, mat     the head stays with the choreographed pose

The result is (yaw, pitch) in radians relative to the chest, passed to LiveRig.skin_mats(look=).
"""
from __future__ import annotations

import math
import zlib

YAW_LIMIT = math.radians(48.0)
PITCH_UP, PITCH_DOWN = math.radians(18.0), math.radians(-28.0)
OMEGA = 7.5                       # spring frequency (rad/s)
ZETA = 1.05                       # slightly overdamped: smooth settle, zero neck ringing
MAX_VEL = 4.2                     # rad/s (~240 deg/s): prevents glance / close-range neck whips
HEAD_IN = 64.0                    # a standing wrestler's eye height (inches above his feet)
# Hit reactions ("hit", "body_hit") and grapples ("tie") are owned by authored choreography;
# headlook smoothly returns to neutral (0, 0) instead of fighting or snapping.
LOOK_CLIPS = {"stance", "walk", "run", "punch", "kick", "cover", "taunt"}
GLANCE_EVERY = (3.5, 7.0)         # seconds between idle glances when the opponent is far
GLANCE_FAR_IN = 140.0


def _wrap(a: float) -> float:
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def _key(w) -> str:
    """Stable per-wrestler key (id() differed run to run, so glances did too)."""
    return str(getattr(w, "roster_id", "") or getattr(w, "name", "")) + f"/{getattr(w, 'team_id', 0)}"


def _rnd(key, n: int) -> float:
    return (zlib.crc32(f"{key}/{n}".encode()) % 1000) / 1000.0


class Head:
    __slots__ = ("yaw", "pitch", "vy", "vp", "t", "state", "glance_at", "glance_until", "glance_pt", "n")

    def __init__(self, t: float):
        self.yaw = self.pitch = self.vy = self.vp = 0.0
        self.t = t
        self.state = ""
        self.glance_at = t + 2.0
        self.glance_until = -1.0
        self.glance_pt = None
        self.n = 0


_HEADS: dict = {}


def _fig_dir(facing3d: float, dx: float, dy: float):
    """World xy direction -> figure space (figure faces +y)."""
    a = -(facing3d - math.pi / 2.0)
    c, s = math.cos(a), math.sin(a)
    return c * dx - s * dy, s * dx + c * dy


def target_point(w, sim, clip, foot_of, head: Head, t: float):
    """World point (x, y, z) this wrestler looks at, or None (head follows the pose)."""
    if clip not in LOOK_CLIPS or sim is None:
        return None
    others = [o for o in sim.wrestlers if o is not w]
    if not others:
        return None
    me = foot_of(w)
    opp = min(others, key=lambda o: (o.x - w.x) ** 2 + (o.y - w.y) ** 2)
    of = foot_of(opp)
    dist = math.hypot(of[0] - me[0], of[1] - me[1])
    ref = getattr(sim, "ref", None)
    if clip == "cover" and ref is not None:
        rf = foot_of(ref)
        return (rf[0], rf[1], rf[2] + 60.0)
    if clip == "taunt":
        fx, fy = math.cos(getattr(w, "_look_facing", 0.0)), math.sin(getattr(w, "_look_facing", 0.0))
        return (me[0] + fx * 300.0, me[1] + fy * 300.0, me[2] + 200.0)
    # idle glances when nobody is close
    if clip == "stance" and dist > GLANCE_FAR_IN:
        if t >= head.glance_at and head.glance_until < t:
            head.n += 1
            head.glance_until = t + 0.7 + 0.6 * _rnd(_key(w), head.n)
            head.glance_at = head.glance_until + GLANCE_EVERY[0] + (GLANCE_EVERY[1] - GLANCE_EVERY[0]) * _rnd(_key(w), head.n + 50)
            if ref is not None and _rnd(_key(w), head.n + 99) < 0.5:
                rf = foot_of(ref)
                head.glance_pt = (rf[0], rf[1], rf[2] + 62.0)
            else:
                side = 1.0 if _rnd(_key(w), head.n + 7) < 0.5 else -1.0
                fa = getattr(w, "_look_facing", 0.0) + side * 1.1
                head.glance_pt = (me[0] + math.cos(fa) * 400.0, me[1] + math.sin(fa) * 400.0, me[2] + 160.0)
        if t < head.glance_until and head.glance_pt is not None:
            return head.glance_pt
    else:
        head.glance_at = max(head.glance_at, t + 1.5)
    down = str(opp.state) in ("down", "fall", "floor_flat", "down_roll", "pin_vic", "throw_vic", "bumped")
    return (of[0], of[1], of[2] + (10.0 if down else HEAD_IN))


def update(w, sim, clip: str, t: float, facing3d: float, foot, joints, foot_of) -> tuple | None:
    """(yaw, pitch) head turn for this frame, relative to the chest; None when at rest."""
    key = id(w)
    head = _HEADS.get(key)
    if head is None:
        head = _HEADS[key] = Head(t)
    dt = t - head.t
    if dt < 0.0 or dt > 0.25:
        head.vy = head.vp = 0.0
        dt = 0.0
    dt = max(0.0, min(0.1, dt))
    head.t = t
    w._look_facing = facing3d
    # ---- target -------------------------------------------------------------------------------------
    ty = tp = 0.0
    pt = target_point(w, sim, clip, foot_of, head, t)
    if pt is not None:
        hx, hy, hz = joints["head"]
        a = facing3d - math.pi / 2.0
        c, s = math.cos(a), math.sin(a)
        wx, wy, wz = foot[0] + c * hx - s * hy, foot[1] + s * hx + c * hy, foot[2] + hz
        horiz = math.hypot(pt[0] - wx, pt[1] - wy)
        # Fade target smoothly at very close range so opponent pass-bys never flip atan2 by 180 deg
        close_k = max(0.0, min(1.0, (horiz - 6.0) / 14.0))
        if close_k > 1e-4:
            fx, fy = _fig_dir(facing3d, pt[0] - wx, pt[1] - wy)
            want = math.atan2(-fx, fy)
            shl, shr = joints["shL"], joints["shR"]
            rx, ry = shr[0] - shl[0], shr[1] - shl[1]
            chest = math.atan2(ry, rx)                     # right axis; forward = right turned +90 deg
            ty = max(-YAW_LIMIT, min(YAW_LIMIT, _wrap(want - chest))) * close_k
            tp = max(PITCH_DOWN, min(PITCH_UP, math.atan2(pt[2] - wz, max(6.0, horiz)))) * close_k
    head.state = str(w.state)
    # ---- critically/slightly overdamped spring with velocity cap ------------------------------------
    if dt > 1e-6:
        for _ in range(2):
            h = dt * 0.5
            head.vy += (OMEGA * OMEGA * (ty - head.yaw) - 2.0 * ZETA * OMEGA * head.vy) * h
            head.vp += (OMEGA * OMEGA * (tp - head.pitch) - 2.0 * ZETA * OMEGA * head.vp) * h
            head.vy = max(-MAX_VEL, min(MAX_VEL, head.vy))
            head.vp = max(-MAX_VEL, min(MAX_VEL, head.vp))
            head.yaw += head.vy * h
            head.pitch += head.vp * h
    head.yaw = max(-YAW_LIMIT, min(YAW_LIMIT, head.yaw))
    head.pitch = max(PITCH_DOWN, min(PITCH_UP, head.pitch))
    if abs(head.yaw) < 1e-4 and abs(head.pitch) < 1e-4 and pt is None:
        return None
    return head.yaw, head.pitch
