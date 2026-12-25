"""Phase 6 for live characters (render3d.live_rig): selling on the mat and getting back up.

  on the mat     mat_motion.lie played continuously: heavy breathing, a knee drawn up, a hand to
                 the head or the lower back, a half roll to the side - busier when fresh, slower
                 and heavier when spent; each wrestler has his own rhythm (seed)
  sitting up     the sim's seated window at the end of a knockdown (sim_positions) eases him up
                 onto his backside
  getting up     fresh (a short get-up): the quick sit-up -> stand; worn (a long one): staged like
                 Fire Pro - sitting -> hands and knees -> one knee -> hands on knees -> standing
  stumble        a worn wrestler who has just got up wobbles for a moment before he settles
"""
from __future__ import annotations

import math
import zlib

from render3d import mat_motion as MM, poses as P

STAGED_FROM = 1.35               # get-ups at least this long (seconds) are staged
STUMBLE_TIME = 0.75
LAND_ROLL_TIME = 0.45            # WRC21.3: momentum-carrying knockdown shoulder-roll settle duration

_CACHE: dict = {}


def _pose(name: str):
    j = _CACHE.get(name)
    if j is None:
        j = _CACHE[name] = {
            "seated": MM.seated,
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


# WRC27.2: captured ways up. (from sitting, quick), (from sitting, worn), (from his front, quick), (..., worn);
# (WRC47: always a captured one; the staged climb, whose legs went through him, is only for a game without the clips)
RISES = {(False, False): ("getup_back", "rise_back", "rise_side_l", "rise_side_r"),
         (False, True): ("getup_back", "rise_knees", "rise_side_l", "rise_side_r"),
         (True, False): ("getup_front", "rise_front", "rise_front_quick"),
         (True, True): ("getup_front", "rise_front_slow", "rise_front")}
TURNED = ("getup_front",)                # this one was captured with his back to where he faces
RISE_IN, RISE_OUT = 0.20, 0.14           # shares of the get-up that ease in from the mat pose and out to standing


def pick_rise(w, dur: float, prone: bool, flat: bool = False) -> str:
    """Which way up this time: each man has his own order and doesn't repeat himself."""
    n = int(w.__dict__.get("_rise_n", _seed(w))) + 1
    w.__dict__["_rise_n"] = n
    opts = RISES[(bool(prone), dur >= STAGED_FROM)]
    if flat:                                 # WRC47: a long one, too quick in what is left after sitting up
        opts = [c for c in opts if c != "rise_knees"]
    from render3d import mocap
    clip = opts[n % len(opts)]
    return clip if clip and mocap.available(clip) else ""


def captured_rise(clip: str, u: float, prone: bool) -> dict:
    from render3d import mocap
    j = mocap.sample(clip, u, loop=False)
    if clip in TURNED:
        j = {n: (-p[0], -p[1], p[2]) for n, p in j.items()}
    if u < RISE_IN:
        return P.lerp_pose(_pose("prone" if prone else "seated"), j, _ease(u / RISE_IN))
    if u > 1.0 - RISE_OUT:
        return P.lerp_pose(j, _pose("standing"), _ease((u - 1.0 + RISE_OUT) / RISE_OUT))
    return j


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


FLAT = (0.0, 0.5, 0)                     # how he lies as he starts to sit up from flat (clock, wear, seed)


def rise_travel(clip: str, u: float, prone: bool, flat: bool) -> tuple[float, float]:
    """WRC47: (right, ahead) in inches a captured way up has carried him at u."""
    return MM.travel((clip, prone, flat), lambda v: getup_pose(v, 1.0, prone=prone, clip=clip, flat=flat), u)


def warm_travel() -> None:
    """Work the ways out before the bell (about 20 ms each)."""
    from render3d import mocap
    for (prone, _), clips in RISES.items():
        for c in clips:
            if mocap.available(c):
                for flat in ((False,) if prone else (False, True)):
                    rise_travel(c, 0.0, prone, flat)


def getup_pose(u: float, dur: float, seated_start: bool = True, prone: bool = False, clip: str = "",
               flat: bool = False) -> dict:
    """u: 0..1 through the get-up (the sim's getup state); dur: its length in seconds.
    prone (WRC6.2): he went down face-first, so he pushes up off his front instead of sitting up.
    clip (WRC27.2): the captured way up from pick_rise, "" for the way he had."""
    u = max(0.0, min(1.0, u))
    if clip and flat and not prone:                      # WRC47: he was still flat on his back
        if u < MM.SIT_SHARE:
            return MM.sit_up(*FLAT, _ease(u / MM.SIT_SHARE))
        return captured_rise(clip, (u - MM.SIT_SHARE) / (1.0 - MM.SIT_SHARE), prone)
    if clip:
        return captured_rise(clip, u, prone)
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
