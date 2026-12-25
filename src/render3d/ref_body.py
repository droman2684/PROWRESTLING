"""WRC38: the referee, drawn like the men he works with.

The sim moves him at once from standing to 60 or 150 in/s and back, in dribs and drabs, and says what he is
doing (Referee.state). Here he has a body of his own: he sets off and pulls up, stands still for small changes,
walks and runs on the wrestlers' strides (render3d.gait, render3d.run_gait), and plays what the sim reports:

  count      down on his knees beside the cover, the hand on the mat on each count
  check      crouched at a hold, asking
  break      arms thrown apart at the ropes          warning   a finger at the offender
  count out  the arm up on every count               down      knocked over, lies there, gets up
  winner     beside him, his near hand held up

update() -> the arguments for sim_bridge._live_item, or None while he is not on show.
"""
from __future__ import annotations

import math

import numpy as np

from render3d.fastmath import vlen

from render3d import footwork as FW
from render3d import poses as P

START_IN = 8.0              # he stays where he stands until he is this far off
ARRIVE_IN = 1.5
ACCEL = 420.0               # in/s^2, setting off and pulling up
BRAKE = 620.0
TOP = 175.0                 # in/s
WALK_TOP = 88.0             # in/s; further off than RUN_FROM (in) he runs, and drops to a walk near RUN_TO
RUN_FROM, RUN_TO = 40.0, 14.0
KNEEL_IN = 13.0             # near enough to go down and count
FALL_S, RISE_S = 0.74, 1.45
WARN_S = 1.15
RAISE_IN_S = 0.55
BESIDE_IN = 21.0            # from the winner's middle
RING_IN = 104.0
HEAD_IN = 36.0              # from the held man's head, asking him
TV = math.radians(-62.0)     # where the broadcast camera stands: he shows the winner to it

FW.FADE.update({"ref:stand": 0.26, "ref:count": 0.24, "ref:check": 0.34, "ref:break": 0.16, "ref:warn": 0.18,
                "ref:out": 0.24, "ref:winner": 0.36})
# WRC42.1: he goes over backwards a little softer than a wrestler
FADE_OWN = {"fall": 0.13}


def _wrap(a: float) -> float:
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def _sm(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


class Body:
    """What sim_bridge asks of a man it draws."""
    is_referee = True
    roster_id = "referee"
    name = "referee"
    role = "referee"
    damage, stamina = 12.0, 100.0
    held_weapon = ""

    def __init__(self):
        self.p = self.v = self.q = None
        self.t = -9.0
        self.state, self.state_time, self.since = "ref", 0.0, 0.0
        self.x = self.y = self.z = 0.0
        self.outside_ring = False
        self.floor = None
        self.moving = self.running = False
        self.bump_t0 = self.bump_len = None
        self.warned, self.warn_t0 = 0, -9.0
        self.out_n, self.out_t0 = 0, -9.0
        self.lean = 0.0
        self.win_t0 = None
        self.win_side = None
        self.sub_q = self.sub_head = None
        self.win_q = None
        self.win_hand = "R"
        self.hold = None


# ---- poses ------------------------------------------------------------------------------------------
def watch(lean: float, t: float) -> dict:
    """Standing: 0 upright, hands ready ... 1 bent over his knees for a look at the mat."""
    a = P.pose(lean=7, legs=((9, 14), (-3, 9)), arms=((16, 13, 42, 0.2), (12, 13, 36, 0.2)), stance_w=6.5, head_pitch=5.0)
    b = P.pose(lean=40, legs=((44, 60), (34, 52)), arms=((36, 14, 20), (33, 14, 22)), stance_w=9.0, head_pitch=-14.0)
    j = P.lerp_pose(a, b, lean)
    # his weight goes from one leg to the other
    return P._upper_shift(j, dx=1.1 * math.sin(t * 0.9), dy=0.4 * math.sin(t * 0.63 + 1.0), dz=-0.25 * (1.0 - math.cos(t * 1.8)) * 0.5)


def break_up(u: float) -> dict:
    """'Break!': hands together in front, thrown wide, and again."""
    w = (u * 2.0) % 1.0 if u < 1.0 else 1.0
    k = _sm(w / 0.42) if w < 0.7 or u > 0.5 else 1.0 - _sm((w - 0.7) / 0.3)
    arm = (58.0 + 24.0 * k, 4.0 + 66.0 * k, 62.0 - 54.0 * k, 0.45 * (1.0 - k))
    return P.pose(lean=17.0 - 7.0 * k, legs=((18, 24), (-4, 14)), arms=(arm, arm), stance_w=8.5, head_pitch=4.0)


def warn(u: float) -> dict:
    """A straight arm and a finger, shaken three times."""
    k = _sm(u / 0.2) * (1.0 - _sm((u - 0.86) / 0.14))
    shake = math.sin(u * 3.0 * 2.0 * math.pi) * k
    return P.pose(lean=7 + 9 * k, legs=((16, 20), (-8, 12)),
                  arms=((14, 16, 46), (12 + 72 * k + 9 * shake, 13 - 7 * k, 38 - 24 * k)),
                  stance_w=7.0, twist=10.0 * k, head_pitch=3.0)


def count_out(since: float, n: int) -> dict:
    """The arm swings up on the count and comes half way down before the next."""
    up = _sm(since / 0.16) * (1.0 - 0.42 * _sm((since - 0.42) / 0.4))
    return P.pose(lean=10 - 5 * up, legs=((10, 14), (-5, 10)),
                  arms=((20, 30, 74, 0.5), (34 + 128 * up, 14, 44 - 36 * up)), stance_w=7.0, head_pitch=2.0 - 6.0 * up)


def beside_winner(side: str, k: float) -> dict:
    """Upright next to him, the near arm going up."""
    hi, lo = (20 + 146 * k, 12 + 8 * k, 30 - 22 * k), (10, 11, 22)
    return P.pose(lean=3, legs=((5, 8), (-3, 7)), arms=(hi, lo) if side == "L" else (lo, hi), stance_w=5.5, head_pitch=0.0)


# ---- where he is --------------------------------------------------------------------------------------
def _move(b: Body, q: np.ndarray, dt: float, hold: float, floor: float) -> None:
    """Follow the sim's spot like a man: set off, keep up, pull up. hold: how far off he may stay standing."""
    if vlen(q - b.p) > 90.0:
        b.p, b.v, b.q, b.moving, b.floor = q.copy(), np.zeros(2), q.copy(), False, floor
        return
    if dt <= 0.0:
        return
    qv = (q - b.q) / dt
    if vlen(qv) > 260.0:
        qv = np.zeros(2)
    b.q = q.copy()
    d = q - b.p
    n = float(vlen(d))
    if not b.moving and n > hold:
        b.moving = True
    if b.moving:
        want = qv * min(1.0, n / 6.0) + d * min(6.0, math.sqrt(2.0 * 0.7 * BRAKE * n) / max(n, 1e-6))
        s = float(vlen(want))
        b.running = n > RUN_FROM or float(vlen(qv)) > 1.15 * WALK_TOP or b.running and (n > RUN_TO or s > WALK_TOP)
        want = want * min(1.0, (TOP if b.running else WALK_TOP) / max(s, 1e-6))
        if n < ARRIVE_IN and float(vlen(b.v)) < 20.0 and float(vlen(qv)) < 12.0:
            b.moving = False
    if not b.moving:
        want, b.running = np.zeros(2), False
    dv = want - b.v
    m, most = float(vlen(dv)), (ACCEL if want @ want > b.v @ b.v else BRAKE) * dt
    b.v = b.v + dv * min(1.0, most / max(m, 1e-9))
    b.p = b.p + b.v * dt
    b.floor += max(-90.0 * dt, min(90.0 * dt, floor - b.floor))


def update(b: Body, sim, ref, t: float, spot, mat: float, to_facing, count_pose, check_pose, inches) -> dict:
    """spot: the sim's place for him in inches; to_facing(sim angle) -> 3D; count_pose()/check_pose() -> joints."""
    dt = max(0.0, min(0.1, t - b.t)) if b.t > -1.0 else 0.0
    if t < b.t or t - b.t > 0.5:
        b.__init__()
        dt = 0.0
    b.t = t
    m = sim.match
    act = m.active_pin_or_sub() if hasattr(m, "active_pin_or_sub") else None
    kind = act.kind if act is not None else ""
    q = np.array(spot, dtype=float)
    lo, hi = sim.ring.bounds_at_y(max(sim.ring.min_y, min(sim.ring.max_y, ref.y)))
    b.outside_ring = not (lo - 14 <= ref.x <= hi + 14 and sim.ring.min_y - 14 <= ref.y <= sim.ring.max_y + 14)
    b.x, b.y = ref.x, ref.y
    if b.p is None:                                      # first seen: he is where the sim has him
        b.p, b.v, b.q, b.floor = q.copy(), np.zeros(2), q.copy(), 0.0 if b.outside_ring else mat

    men = [w for w in sim.wrestlers if w.role == "active"] or list(sim.wrestlers)
    if kind and hasattr(act, "ref_xy"):
        ax, ay = act.ref_xy()
    else:
        ax, ay = sum(w.x for w in men) / max(1, len(men)), sum(w.y for w in men) / max(1, len(men))
    face = to_facing(math.atan2(ay - ref.y, ax - ref.x))

    # ---- knocked down
    if ref.bump_timer > 0.0:
        if b.bump_t0 is None or ref.bump_timer > b.bump_len - (t - b.bump_t0) + 0.3:       # (a second one while he is down)
            fell = b.bump_t0 is not None
            b.bump_t0, b.bump_len = t - (FALL_S if fell else 0.0), ref.bump_timer + (FALL_S if fell else 0.0)
            b.bump_face = to_facing(math.pi if ref.bump_vx > 0.0 else 0.0)                 # over backwards
        since, left = t - b.bump_t0, ref.bump_timer
        rise = min(RISE_S, 0.45 * b.bump_len)
        b.p = b.p + (q - b.p) * min(1.0, dt * 12.0)
        b.v, b.q, b.moving, b.running = np.zeros(2), q.copy(), False, False
        if since < FALL_S:
            clip, u, at = "fall", since / FALL_S, 0.0
        elif left > rise:
            clip, u, at = "down", 0.0, FALL_S
        else:
            clip, u, at = "getup", 1.0 - left / rise, b.bump_len - rise
        b.getup_dur, b.state, b.state_time = rise, clip, since - at
        return _out(b, clip, u, b.bump_face)
    b.bump_t0 = None

    # ---- on his feet: how far off may he stay, and is he on the way
    state = str(ref.state)
    if state in ("victory", "walk") and getattr(m, "is_victory", False) and getattr(m, "winner", None) is not None:
        q, state = _beside(b, m, sim, inches, q), "victory"
    else:
        b.win_side = None
    if kind == "submission" and getattr(act, "victim", None) is not None:
        q = _by_the_head(b, act, inches, q)
        face = math.atan2(*(b.sub_head - b.p)[::-1])
        state = "sub_check"
    else:
        b.sub_q = b.sub_head = None
    hold = 3.0 if state == "victory" else START_IN
    there = bool(kind) and state not in ("run", "walk")      # the sim has got him to the men (his spot is on the way before)
    if there and vlen(b.v) < 5.0 and not b.moving:
        hold = KNEEL_IN                                  # down beside them already: he doesn't shuffle on his knee
    warned = sum(int(v) for v in ref.dq_warnings.values())
    if warned > b.warned:
        b.warn_t0 = t
    b.warned = warned
    breaking = ref.rope_break_timer > 0.0
    if (breaking or t - b.warn_t0 < WARN_S) and not kind and state != "victory" and vlen(q - b.p) < 60.0:
        hold, b.moving = 60.0, False                     # he stops to say it
    _move(b, q, dt, hold, 0.0 if b.outside_ring else mat)
    gap, speed = float(vlen(q - b.p)), float(vlen(b.v))

    n = int(getattr(m, "ringout_count", 0))
    if n != b.out_n:
        b.out_n, b.out_t0 = n, t

    if kind == "pin":
        near = _count_near(act)
        if there and gap < KNEEL_IN and (speed < 40.0 or near) or near and gap < 30.0:
            b.moving = b.moving and gap > KNEEL_IN
            return _pose(b, "ref:count", "pin", count_pose(), face)
    elif kind == "submission" and there and gap < KNEEL_IN and speed < 30.0:
        b.moving, b.v = False, np.zeros(2)               # down: he stays put until they have dragged away from him
        return _pose(b, "ref:check", "sub", check_pose(), face)
    if speed > 7.0 or b.moving:
        b.state, b.state_time = ("run" if b.running and speed > 60.0 else "walk"), b.state_time + dt
        # he runs where he is going; walking he keeps his eyes on them
        return _out(b, b.state, 0.0, math.atan2(b.v[1], b.v[0]) if b.state == "run" else face)
    if state == "victory" and getattr(m, "winner", None) is not None:
        return _winner(b, m.winner, t, face, inches)
    b.win_t0 = None
    if breaking and not kind:
        return _pose(b, "ref:break", "stance", break_up(1.0 - ref.rope_break_timer / 0.95), face)
    if t - b.warn_t0 < WARN_S:
        return _pose(b, "ref:warn", "stance", warn((t - b.warn_t0) / WARN_S), face)
    if n > 0:
        return _pose(b, "ref:out", "stance", count_out(t - b.out_t0, n), face)
    low = any(str(w.state) in ("down", "seated", "getup") for w in men) or bool(kind)
    b.lean += ((0.75 if low else 0.0) - b.lean) * min(1.0, dt * 2.2)
    return _pose(b, "ref:stand", "stance", watch(_sm(b.lean), t), face)


def _count_near(act) -> bool:
    from combat_rules import PIN_COUNT_1_TIME, PIN_COUNT_2_TIME, PIN_COUNT_3_TIME
    n = int(getattr(act, "pin_count", 0))
    return n > 0 or act.timer > PIN_COUNT_1_TIME - 0.30


def _out(b: Body, clip: str, u: float, facing: float, override=None) -> dict:
    return {"clip": clip, "u": u, "facing": facing, "foot": (float(b.p[0]), float(b.p[1]), float(b.floor)), "override": override}


def _pose(b: Body, mode: str, clip: str, joints: dict, facing: float, hands=None) -> dict:
    if b.state != mode:
        b.state, b.since = mode, b.t
    b.state_time = b.t - b.since
    ov = {"joints": joints, "mode": mode, "fist": (0.0, 0.0)}
    if hands:
        ov["hands"] = hands
    return _out(b, clip, 0.0, facing, ov)


def _by_the_head(b: Body, act, inches, q: np.ndarray) -> np.ndarray:
    """His place in a hold: an arm's length from the held man's head, clear of the other man. He keeps it
    until they have dragged well away from it."""
    from render3d import footwork as FW, sim_bridge as SB
    v = act.victim
    it = next((i for i in SB._LIVE_ITEMS if i["legend"] == getattr(v, "roster_id", None)), None)
    if it is not None:
        M = np.eye(4)
        M[:3, :3], M[:3, 3] = FW._rot(it["facing"]), it["foot"]
        b.sub_head = np.array(SB._live_rig(it["legend"]).bone_world("Head", it["skin"], M)[:2], dtype=float)
    elif b.sub_head is None:
        b.sub_head = np.array(inches(v.x, v.y)[:2], dtype=float)
    head = b.sub_head
    o = act.actor
    other = np.array(inches(o.x, o.y)[:2], dtype=float) if o is not None else head
    if b.sub_q is not None and HEAD_IN - 14.0 < vlen(b.sub_q - head) < HEAD_IN + 24.0 \
            and (o is None or vlen(b.sub_q - other) < 54.0):      # WRC48: he was left up to 74 in behind by a long drag
        return b.sub_q.copy()
    def cost(at):
        return (0.4 * float(vlen(at - b.p)) + 3.0 * max(0.0, 44.0 - float(vlen(at - other))) + 3.0 * max(0.0, float(vlen(at - other)) - 50.0)
                + 8.0 * max(0.0, float(np.abs(at).max()) - RING_IN))
    ring = [head + HEAD_IN * np.array((math.cos(a), math.sin(a))) for a in np.arange(16) * math.pi / 8.0]
    b.sub_q = min(ring, key=cost)
    return b.sub_q.copy()


def _beside(b: Body, m, sim, inches, q: np.ndarray) -> np.ndarray:
    """His place next to the winner as the camera sees them, away from the beaten man. The sim's spot is any side."""
    from render3d import sim_bridge as SB
    w = m.winner
    st = SB._LIVE_FW.get(id(w))
    if st is None or w.outside_ring:
        return q
    c = np.array(inches(w.x, w.y)[:2], dtype=float)
    right = np.array((-math.sin(TV), math.cos(TV)))                 # to the right in the picture
    if b.win_side is None or vlen(b.win_q - c) > 40.0:
        def bad(sign):
            at = c + right * sign * BESIDE_IN
            men = [np.array(inches(o.x, o.y)[:2]) for o in sim.wrestlers if o is not w and not o.outside_ring]
            out = max(0.0, float(np.abs(at).max()) - RING_IN) * 5.0
            return out - min([60.0] + [float(vlen(at - o)) for o in men]) + 0.1 * float(vlen(at - b.p))
        b.win_side = min(("R", "L"), key=lambda k: bad(1.0 if k == "R" else -1.0))
        b.win_q = None
    at = c + right * (BESIDE_IN if b.win_side == "R" else -BESIDE_IN)
    if b.win_q is None or vlen(at - b.win_q) > 11.0:
        b.win_q = at
    return b.win_q.copy()


def _winner(b: Body, w, t: float, face: float, inches) -> dict:
    """He stands beside the winner, facing the way he faces, and holds up the near hand by the wrist."""
    from render3d import sim_bridge as SB
    st, me = SB._LIVE_FW.get(id(w)), SB._LIVE_FW.get(id(b))
    wx, wy, _ = inches(w.x, w.y)
    lh = st.__dict__.get("last_hands_world") if st is not None else None
    out = _wrap(TV - face)
    show = face + max(-1.9, min(1.9, out))                          # to the camera, by way of the winner
    if lh is None or me is None or math.hypot(wx - b.p[0], wy - b.p[1]) > 46.0 or str(w.state) in ("down", "getup", "fall", "pinning"):
        b.win_t0 = None
        return _pose(b, "ref:stand", "stance", watch(0.0, t), face)
    if b.win_t0 is None:
        b.win_t0 = t
        b.win_hand = min(("L", "R"), key=lambda k: float(vlen(np.asarray(lh[k], float) - np.array((*b.p, b.floor + 60.0)))))
        b.hold = None
    since = t - b.win_t0
    near = "R" if b.win_side == "R" else "L"       # (facing the camera his right is its left)
    k = _sm(since / RAISE_IN_S)
    wrist = np.asarray(lh[b.win_hand], float) - np.array((0.0, 0.0, 3.0))
    hands = None
    if since > 0.36 and wrist[2] - b.floor > 58.0:                # a hand held up: he takes the wrist
        own = me.__dict__.get("last_hands_world", {}).get(near)
        if b.hold is None:
            b.hold = np.asarray(own, float) if own is not None else wrist
        b.hold = b.hold + (wrist - b.hold) * min(1.0, 0.16 + 0.5 * _sm((since - 0.5) / 0.6))
        hands = {near: FW._rot(me.facing).T @ (b.hold - np.array((*b.p, b.floor)))}
    else:
        b.hold = None
    return _pose(b, "ref:winner", "stance", beside_winner(near, k), show, hands)
