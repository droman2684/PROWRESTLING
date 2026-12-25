"""Phase 6 for live characters (render3d.live_rig): selling on the mat and getting back up.

  on the mat     mat_motion.lie played continuously: heavy breathing, a knee drawn up, a hand to
                 the head or the lower back, a half roll to the side - busier when fresh, slower
                 and heavier when spent; each wrestler has his own rhythm (seed)
  sitting up     the sim's seated window at the end of a knockdown (sim_positions) eases him up
                 onto his backside
  getting up     getup_moves: over his hands, knees and boots, which stay where they are on the mat
  stumble        a worn wrestler who has just got up wobbles for a moment before he settles
"""
from __future__ import annotations

import math
import zlib

from render3d import getup_moves as GM, mat_motion as MM, poses as P

STAGED_FROM = 1.35               # get-ups at least this long (seconds) are staged
STUMBLE_TIME = 0.75
LAND_ROLL_TIME = 0.45            # WRC21.3: momentum-carrying knockdown shoulder-roll settle duration

_CACHE: dict = {}


def _pose(name: str):
    j = _CACHE.get(name)
    if j is None:
        j = _CACHE[name] = {
            "seated": MM.seated,
            "seated_r": lambda: MM.seated(True),
            "prone": lambda: MM.lie(0.0, 0.5, 0, True),
            "all_fours": lambda: P.pose(lean=82, legs=((4, 100), (4, 100)), arms=((6, 12, 6), (6, 12, 6)),
                                        stance_w=3.0, head_pitch=-25.0, ground=True),
            "one_knee": lambda: P.pose(lean=26, legs=((90, 90), (0, 90)), arms=((52, 10, 58), (28, 16, 22)),
                                       stance_w=4.0, ground=True),
            "hands_knees": lambda: P.pose(lean=48, legs=((48, 64), (38, 56)), arms=((34, 12, 16), (34, 12, 16)),
                                          stance_w=6.0, head_pitch=-10.0, ground=True),
            "standing": lambda: P.getup(1.0),
        }[name]()
    return j


def _seed(w) -> int:
    return zlib.crc32(str(getattr(w, "roster_id", id(w))).encode()) % 1000


def _ease(k: float) -> float:
    k = max(0.0, min(1.0, k))
    return k * k * (3.0 - 2.0 * k)


SIT_RISE_PER_FRAME = 0.08
SIT_DROP_PER_FRAME = 0.14   # of the way from sitting to flat, each 60 fps frame
DOWN_CATCHUP = 2.5          # WRC6.4: a jumped clock is caught up at this many times real speed


def _rolled(w, wear: float) -> tuple | None:
    """(seconds since he rolled over, side, the arm he went over was past his head)"""
    r = getattr(w, "mat_rolled", None)
    if not r or r["t"] >= MM.SETTLE_S:
        return None
    return r["t"], r["side"], bool(r["roll"].get("over", False))


def down_pose(w, wear: float, t: float | None = None) -> dict:
    """Lying and selling; the last stretch of the knockdown sits him up, or rolls him onto his front (WRC47).
    t: the render's smoothed down clock (the sim's jumps forward on every wake-up mash tap)."""
    if t is None:
        t = float(getattr(w, "state_time", 0.0))
    wear, seed = max(0.0, min(1.0, wear)), _seed(w)
    roll = getattr(w, "mat_roll", None)
    if roll is not None:
        if "clock" not in roll:
            old = roll.get("rolled")
            roll["clock"], roll["wear"] = t, wear
            roll["from"] = (old["t"], old["side"], bool(old["roll"].get("over", False))) if old and old["t"] < MM.SETTLE_S else None
            roll["over"] = MM.goes_over(t, wear, seed, roll["prone"], roll["side"])
        w.__dict__["_sit_k"] = 0.0
        return MM.roll(roll["clock"], roll["wear"], seed, roll["t"] / roll["dur"], roll["side"], roll["prone"], roll["from"])
    prone = bool(getattr(w, "down_prone", False))
    k = 0.0
    if getattr(w, "sim_seated", False):
        from sim_positions import sim_seated_window
        dd = float(getattr(w, "down_duration", 1.0))
        win = max(1e-3, sim_seated_window(dd))
        k = _ease((t - (dd - win)) / win)
    # WRC23.3: hit while sitting up, he is driven back down over about 0.12 s, and a man a stomp bounced
    # off the mat sits up from flat once he lands (both snapped 16 in in one frame)
    last = float(w.__dict__.get("_sit_k", 0.0))          # sim_bridge clears it once he is off the mat
    k = min(max(k, last - SIT_DROP_PER_FRAME), last + SIT_RISE_PER_FRAME)
    w.__dict__["_sit_k"] = k
    if k > 0.0 and not prone:
        return MM.sit_up(t, wear, seed, k, _rolled(w, wear))
    return MM.lie(t, wear, seed, prone, _rolled(w, wear))


STAGES = (("seated", 0.0), ("all_fours", 0.24), ("one_knee", 0.5), ("hands_knees", 0.76), ("standing", 1.0))


PRONE_STAGES = (("prone", 0.0), ("all_fours", 0.3), ("one_knee", 0.62), ("hands_knees", 0.84), ("standing", 1.0))


# WRC49: the ways up (render3d.getup_moves). A man on his front may drive up off both hands when he is quick.


def lies(w) -> str:
    """"_x" if he lies on his front with his left hand by his head (mat_motion._lying)."""
    return "_x" if _seed(w) % 2 else ""


def pick_rise(w, dur: float, prone: bool, flat: bool = False) -> str:
    """Which way up this time: each man has his own order. A long get-up rests on the way."""
    n = int(w.__dict__.get("_rise_n", _seed(w))) + 1
    w.__dict__["_rise_n"] = n
    slow = "_slow" if dur >= STAGED_FROM else ""
    if not prone:                            # he pushes up over the side he sits on
        return f"back_{'r' if MM.sits_right(_seed(w)) else 'l'}{slow}"
    way = "bear" if n % (4 if slow else 2) == 0 else "front"
    return f"{way}_{'lr'[(n if slow else n // 2) % 2]}{slow}{lies(w)}"


BUMPS = ("bump_pulled", "bump_slip")
BUMP_OUT = 0.32                          # the last share of the fall eases into how he will lie


def fall_pose(w, u: float, wear: float) -> dict | None:
    """WRC27.1: a captured back bump over the sim's own fall time: pulled (the seat lands, then the
    shoulders) or slipped (the feet fly up and he lands on his upper back). None: no clip."""
    from render3d import mocap
    n = _seed(w) + int(w.__dict__.get("_rise_n", 0))
    clip = BUMPS[n % len(BUMPS)]
    if not mocap.available(clip):
        return None
    u = max(0.0, min(1.0, u))
    j = mocap.sample(clip, u, loop=False)
    if u > 1.0 - BUMP_OUT:
        flat = MM.lie(0.0, max(0.0, min(1.0, wear)), _seed(w))
        j = P.lerp_pose(j, flat, _ease((u - 1.0 + BUMP_OUT) / BUMP_OUT))
    return j


FLAT = (0.0, 0.5)                        # how he lies as he starts to sit up from flat (clock, wear)


def _rise_u(u: float, flat: bool) -> float:
    return (u - MM.SIT_SHARE) / (1.0 - MM.SIT_SHARE) if flat else u


def rise_travel(clip: str, u: float, prone: bool, flat: bool) -> tuple[float, float]:
    """(right, ahead) in inches a way up has carried him at u."""
    return GM.pose(clip, max(0.0, _rise_u(u, flat and not prone)))[2]


def arms_of(j: dict) -> tuple:
    """Where his arms are as he lies (getup_moves.LAY), his head ahead of him."""
    k = 1.0 if j["head"][1] > j["pelvis"][1] else -1.0            # (turned over, until he counts as facing the other way)
    return tuple((k * float(j[n][0]), k * float(j[n][1]), float(j[n][2])) for n in GM.LAY)


def holds(clip: str, u: float, prone: bool, flat: bool, lay: tuple | None = None) -> dict:
    """What carries him on the way up (getup_moves.pose), and how he starts: sitting or on his front."""
    v = _rise_u(u, flat and not prone)
    if v < 0.0:
        return sitting(_ease(u / MM.SIT_SHARE), "_r" in clip)
    return {**GM.pose(clip, v, lay)[1], "from": "prone" if prone else "sit", "k": 1.0}


def sitting(k: float, right: bool) -> dict:
    """What carries him as he sits up, k 0..1: his seat, and from late on a hand."""
    w, s = _ease((k - 0.7) / 0.3), "R" if right else "L"
    return {"palms": seated_palm(k, right), "rests": {s: (w, s, "knee")} if w > 0.0 else {}, "from": "sit", "k": k}


def seated_palm(k: float, right: bool) -> dict:
    w = _ease((k - 0.7) / 0.3)
    s = "L" if right else "R"
    return {s: (w, _pose("seated_r" if right else "seated")["ha" + s], (-0.75 if right else 0.75, 0.65, 0.0))} if w > 0.0 else {}


def getup_pose(u: float, dur: float, seated_start: bool = True, prone: bool = False, clip: str = "",
               flat: bool = False, lay: tuple | None = None) -> dict:
    """u: 0..1 through the get-up (the sim's getup state); dur: its length in seconds.
    prone (WRC6.2): he went down face-first, so he pushes up off his front instead of sitting up.
    clip (WRC49): the way up from pick_rise, "" for the way he had; lay: arms_of the pose he lay in."""
    u = max(0.0, min(1.0, u))
    if clip and flat and not prone:                      # WRC47: he was still flat on his back
        if u < MM.SIT_SHARE:
            return MM.sit_up(*FLAT, 0 if "_r" in clip else 1, _ease(u / MM.SIT_SHARE))
    if clip:
        return GM.pose(clip, _rise_u(u, flat and not prone), lay)[0]
    if prone:
        if dur < STAGED_FROM:
            return P.getup_prone(u)
        for (a, ua), (b, ub) in zip(PRONE_STAGES, PRONE_STAGES[1:]):
            if u <= ub:
                return P.lerp_pose(_pose(a), _pose(b), _ease((u - ua) / (ub - ua)))
        return _pose("standing")
    if dur < STAGED_FROM:
        start = P.GETUP_SEATED if seated_start else 0.0
        return P.getup(start + (1.0 - start) * u)
    for (a, ua), (b, ub) in zip(STAGES, STAGES[1:]):
        if u <= ub:
            return P.lerp_pose(_pose(a), _pose(b), _ease((u - ua) / (ub - ua)))
    return _pose("standing")


def knockdown_roll(j: dict, since: float, speed_in_s: float, dir_sign: float = 1.0) -> dict:
    """WRC21.3: Momentum-carrying knockdown skid / shoulder-roll over the first 0.45 s on the mat.
    Rolls the torso/shoulders smoothly along the impact velocity direction and tucks the trailing
    knee before settling naturally into ground selling."""
    if since < 0.0 or since >= LAND_ROLL_TIME or speed_in_s < 24.0 or "pelvis" not in j:
        return j
    u = since / LAND_ROLL_TIME
    env = math.sin(math.pi * u) * (1.0 - u)
    mag = min(1.0, (speed_in_s - 24.0) / 110.0)
    ang = math.radians(34.0) * mag * env * (1.0 if dir_sign >= 0.0 else -1.0)
    c, s = math.cos(ang), math.sin(ang)
    px, pz = float(j["pelvis"][0]), float(j["pelvis"][2])
    out = {n: list(v) for n, v in j.items()}
    # Roll torso, shoulders, arms & head around the long spine axis (figure Y)
    for n in ("belly", "chest", "neck", "head", "shL", "shR", "elL", "elR", "haL", "haR"):
        if n in out:
            x, y, z = out[n]
            dx, dz = x - px, z - pz
            out[n] = [px + dx * c + dz * s, y, pz - dx * s + dz * c]
    # Subtle trailing knee tuck as momentum arrests on the canvas
    tuck = 2.6 * mag * env
    t_side = "L" if dir_sign >= 0.0 else "R"
    if "kn" + t_side in out:
        out["kn" + t_side][2] += tuck
    return out


def stumble(j: dict, since: float, wear: float) -> dict:
    """Just up and still unsteady: the upper body wobbles forward and back, arms out for balance."""
    if since >= STUMBLE_TIME or wear < 0.35:
        return j
    k = (1.0 - since / STUMBLE_TIME) ** 2 * min(1.0, (wear - 0.35) / 0.4)
    ang = math.radians(14.0) * k * math.sin(since * 13.0)
    from render3d.alive import UPPER, _pitch_about
    out = {n: list(v) for n, v in j.items()}
    _pitch_about(out, UPPER, out["pelvis"], ang)
    for n, dx in (("haL", -4.0), ("haR", 4.0), ("elL", -2.0), ("elR", 2.0)):
        out[n][0] += dx * k
        out[n][2] += 3.0 * k
    return out
