"""Life layer for live characters (render3d.live_rig): breathing, weight shift and fatigue, laid
over the key poses before the retarget, so nobody ever stands perfectly still.

Figure space: inches, faces +y, z up (render3d.poses). Feet stay planted: the layer moves the
upper body, pelvis and knees, never the ankles or toes.

  breathing      chest and shoulders rise and open, the head follows a beat later
  weight shift   the pelvis rocks from foot to foot, the knees give with it, the torso rides along
  out of sync    each wrestler has his own breathing rate and phase
  fatigue        worn down (sim_style.wear_of): faster, deeper breaths and a forward hunch with the
                 arms hanging; badly hurt and standing alone: bent over, hands on the knees (winded)
"""
from __future__ import annotations

import math
import zlib

UPPER = ("chest", "neck", "head", "shL", "shR", "elL", "elR", "haL", "haR")
ARMS = ("shL", "shR", "elL", "elR", "haL", "haR")
HIPS = ("pelvis", "belly", "hipL", "hipR")

# clip -> how much of the layer it gets (breathing, weight shift, hunch)
STRENGTH = {
    "stance": (1.0, 1.0, 1.0), "walk": (0.6, 0.0, 0.7), "run": (0.3, 0.0, 0.3), "tie": (1.3, 0.4, 0.4),
    "taunt": (0.8, 0.5, 0.0), "down": (1.4, 0.0, 0.0), "cover": (1.0, 0.0, 0.0), "getup": (0.7, 0.0, 0.0),
    "hit": (0.4, 0.0, 0.3), "body_hit": (0.4, 0.0, 0.0),
}
WINDED_AT = 0.72                 # wear above which a wrestler standing alone bends over to rest


def _seed(key) -> float:
    return (zlib.crc32(str(key).encode()) % 997) / 997.0


def _add(j, name, dx=0.0, dy=0.0, dz=0.0):
    p = j[name]
    j[name] = [p[0] + dx, p[1] + dy, p[2] + dz]


def _pitch_about(j, names, pivot, ang):
    """Rotate joints about the pivot's x axis (positive = lean forward, toward +y)."""
    c, s = math.cos(ang), math.sin(ang)
    for n in names:
        x, y, z = j[n]
        dy, dz = y - pivot[1], z - pivot[2]
        j[n] = [x, pivot[1] + dy * c + dz * s, pivot[2] - dy * s + dz * c]


FIDGETS = ("shake_arms", "neck_roll", "point", "wipe_face")
FIDGET_LEN = 1.7                 # seconds
FIDGET_EVERY = (7.0, 10.0)


def fidget(j: dict, t: float, key, amount: float) -> None:
    """Idle business while nobody is close (amount 0..1, smoothed by the caller): shake out the
    arms, roll the neck, point at the opponent, wipe the face. One every 7-10 s per wrestler."""
    if amount <= 0.0:
        return
    sd = _seed(f"{key}/fidget")
    period = FIDGET_EVERY[0] + (FIDGET_EVERY[1] - FIDGET_EVERY[0]) * sd
    off = _seed(f"{key}/fidget-phase") * period
    ph = (t + off) % period
    if ph >= FIDGET_LEN:
        return
    n = int((t + off) // period)
    kind = FIDGETS[(n + int(_seed(f"{key}/fidget-kind") * 4)) % len(FIDGETS)]
    u = ph / FIDGET_LEN
    env = math.sin(math.pi * u) ** 2 * amount
    if kind == "shake_arms":
        for side, sgn in (("L", -1.0), ("R", 1.0)):
            sway = 0.8 * env * math.sin(t * 11.0 + (0.0 if sgn < 0 else 1.7))
            _add(j, "ha" + side, dx=sgn * 1.4 * env, dz=-3.0 * env + sway)
            _add(j, "el" + side, dx=sgn * 0.9 * env, dz=-1.6 * env + 0.4 * sway)
    elif kind == "neck_roll":
        a = 2.0 * math.pi * u * 1.0
        _add(j, "head", dx=0.85 * env * math.cos(a), dy=0.55 * env * math.sin(a), dz=-0.25 * env)
    elif kind == "point":
        sh = j["shR"]
        target = [sh[0] + 2.0, sh[1] + 24.0, sh[2] + 2.0]
        mid = [sh[0] + 1.5, sh[1] + 12.0, sh[2] + 0.5]
        for n_, tg in (("haR", target), ("elR", mid)):
            p = j[n_]
            j[n_] = [p[i] + (tg[i] - p[i]) * env for i in range(3)]
    elif kind == "wipe_face":
        hd = j["head"]
        sweep = math.sin(2.0 * math.pi * u * 2.0) * 2.0
        target = [hd[0] + sweep, hd[1] + 3.5, hd[2] - 2.5]
        mid = [hd[0] + 6.0, hd[1] + 2.0, hd[2] - 12.0]
        for n_, tg in (("haR", target), ("elR", mid)):
            p = j[n_]
            j[n_] = [p[i] + (tg[i] - p[i]) * env for i in range(3)]


def apply(joints: dict, clip: str, t: float, key, wear: float = 0.0, winded: float = 0.0,
          calm: float = 0.0, guard: float = 0.0) -> dict:
    """The key pose with life laid over it. t: seconds (sim clock); key: per-wrestler id."""
    k = STRENGTH.get(clip)
    if k is None:
        return joints
    kb, kw, kh = k
    j = {n: list(v) for n, v in joints.items()}
    if clip == "body_hit":
        # a kick to the gut folds the body around the blow: the hips go back, so the doubled-over
        # head stays clear of the kicker instead of falling into him
        for n in HIPS:
            _add(j, n, dy=-4.5)
        for n in UPPER:
            _add(j, n, dy=-4.0)
        for n in ("knL", "knR"):
            _add(j, n, dy=-1.5)
    sd = _seed(key)
    f = max(0.0, min(1.0, wear))
    # ---- breathing (WRC21.3: deeper, visibly heavier chest & shoulder heave when fatigued/gassed) ---
    gassed_k = max(0.0, (f - 0.58) / 0.42)
    rate = (0.26 + 0.05 * sd) + 0.54 * f                    # breaths per second
    amp = (0.85 + 1.45 * f + 0.65 * gassed_k) * kb          # inches
    ph = 2.0 * math.pi * (rate * t + sd)
    b = 0.5 - 0.5 * math.cos(ph)                            # 0 exhale .. 1 full breath
    lag = 0.5 - 0.5 * math.cos(ph - 0.9)
    if clip == "down" or clip == "cover":
        # lying on the back: the chest rises toward the sky
        for n in ("chest", "belly"):
            _add(j, n, dz=amp * (1.05 if n == "chest" else 0.55) * b)
        _add(j, "head", dz=amp * (0.28 + 0.14 * gassed_k) * lag)
    else:
        _add(j, "chest", dy=(0.40 + 0.15 * gassed_k) * amp * b, dz=(0.50 + 0.22 * gassed_k) * amp * b)
        _add(j, "belly", dy=-0.18 * amp * b)
        for n in ARMS:
            _add(j, n, dz=(0.60 + 0.22 * gassed_k) * amp * b)
        _add(j, "shL", dx=-(0.28 + 0.12 * gassed_k) * amp * b, dz=0.25 * gassed_k * amp * b)
        _add(j, "shR", dx=(0.28 + 0.12 * gassed_k) * amp * b, dz=0.25 * gassed_k * amp * b)
        _add(j, "neck", dz=(0.50 + 0.18 * gassed_k) * amp * b)
        _add(j, "head", dy=0.14 * amp * (lag - b), dz=(0.50 + 0.16 * gassed_k) * amp * b)
    # ---- weight shift (feet planted) ----------------------------------------------------------------
    if kw > 0.0:
        sw2 = _seed(f"{key}/shift")
        sw = 2.0 * math.pi * ((0.30 + 0.08 * sw2) * t + sw2)
        dx = 0.95 * kw * math.sin(sw)
        dip = 0.35 * kw * (1.0 - math.cos(2.0 * sw)) * 0.5
        for n in HIPS:
            _add(j, n, dx=dx, dz=-dip)
        for n in UPPER:
            _add(j, n, dx=0.75 * dx, dz=-dip)
        for n in ("knL", "knR"):
            _add(j, n, dx=0.5 * dx, dz=-0.4 * dip)
    # ---- fatigue: hunch, arms hang ----------------------------------------------------------------
    if kh > 0.0 and f > 0.2:
        h = (f - 0.2) / 0.8 * kh
        _pitch_about(j, UPPER, j["pelvis"], math.radians(14.0) * h)
        for n in ("haL", "haR", "elL", "elR"):
            _add(j, n, dz=-2.2 * h * (1.0 if n.startswith("ha") else 0.5))
    # ---- archetype posture shaping (feet stay 100% planted; gives each style an unmistakable silhouette) ----
    if clip == "stance" and key:
        _k = str(key).lower()
        if not _k.startswith("ent-") and _k != "referee":
            try:
                from movesets import wrestler_archetype
                _arch = wrestler_archetype(_k)
            except Exception:
                _arch = ""
            _is_giant = _k in ("vader", "bundy", "undertaker", "bambam", "bossman", "earthquake", "andre", "yokozuna", "sid", "diesel", "kane")
            _fresh = max(0.0, 1.0 - f * 1.2) * max(0.0, 1.0 - winded)
            if _fresh > 0.05:
                if _is_giant:
                    # Tall, looming monster: upright torso, heavy wide clubbing hands
                    _pitch_about(j, UPPER, j["pelvis"], math.radians(-6.5) * _fresh)
                    _add(j, "haL", dx=-2.0 * _fresh, dz=-3.4 * _fresh)
                    _add(j, "haR", dx=2.0 * _fresh, dz=-3.4 * _fresh)
                    _add(j, "elL", dx=-1.4 * _fresh, dz=-1.4 * _fresh)
                    _add(j, "elR", dx=1.4 * _fresh, dz=-1.4 * _fresh)
                elif _arch == "technician":
                    # Compact amateur shooter crouch: lower hips/knees & tight tucked shooter guard (keeps head over pelvis)
                    _pitch_about(j, UPPER, j["pelvis"], math.radians(2.2) * _fresh)
                    for n in HIPS + UPPER:
                        _add(j, n, dz=-1.3 * _fresh)
                    for n in ("knL", "knR"):
                        _add(j, n, dy=1.2 * _fresh, dz=-0.7 * _fresh)
                    _add(j, "haL", dy=1.6 * _fresh, dz=-1.2 * _fresh)
                    _add(j, "haR", dy=1.6 * _fresh, dz=-1.2 * _fresh)
                elif _arch == "dirty_heel":
                    # Cocky chin-up strut: upright chest, swaggering higher lead hand
                    _pitch_about(j, UPPER, j["pelvis"], math.radians(-4.5) * _fresh)
                    _add(j, "head", dy=-0.6 * _fresh, dz=0.6 * _fresh)
                    _add(j, "haL", dx=-1.2 * _fresh, dy=1.4 * _fresh, dz=1.4 * _fresh)
                    _add(j, "haR", dx=1.4 * _fresh, dz=-1.4 * _fresh)
                elif _arch == "brawler":
                    # Tight forward boxing dukes protecting the chin
                    _pitch_about(j, UPPER, j["pelvis"], math.radians(4.0) * _fresh)
                    _add(j, "haL", dx=1.0 * _fresh, dy=1.4 * _fresh, dz=1.8 * _fresh)
                    _add(j, "haR", dx=-1.0 * _fresh, dy=1.2 * _fresh, dz=1.8 * _fresh)
                elif _arch == "showstopper":
                    # Loose athletic stance: light elevated guard ready to explode
                    _add(j, "haL", dx=-1.4 * _fresh, dy=1.0 * _fresh, dz=0.6 * _fresh)
                    _add(j, "haR", dx=1.4 * _fresh, dy=0.8 * _fresh, dz=0.6 * _fresh)
    # ---- squared up: a light bounce on the balls of the feet (knees give, fists bob) --------------
    if clip == "stance" and guard > 0.0:
        from render3d import style
        g = guard * max(0.0, 1.0 - f * 1.4) * max(0.0, 1.0 - winded) * style.get(key, "bounce")
        hz = style.get(key, "bounce_hz") + 0.3 * sd
        bb = 0.5 - 0.5 * math.cos(2.0 * math.pi * hz * t)
        dz = -0.9 * g * bb
        for n in UPPER + HIPS:
            _add(j, n, dz=dz)
        for n in ("haL", "haR"):
            _add(j, n, dz=0.4 * g * math.sin(2.0 * math.pi * hz * t + 0.8))
        for n in ("knL", "knR"):
            _add(j, n, dy=-0.6 * dz, dz=0.5 * dz)
    # ---- idle business ----------------------------------------------------------------------------
    if clip == "stance" and calm > 0.0:
        fidget(j, t, key, calm * max(0.0, 1.0 - winded))
    # ---- winded: bent over, hands on the knees ------------------------------------------------------
    if winded > 0.0 and clip == "stance":
        wv = max(0.0, min(1.0, winded))
        _pitch_about(j, UPPER + ("belly",), j["pelvis"], math.radians(38.0) * wv)
        for side in ("L", "R"):
            kn = j["kn" + side]
            target = [kn[0] * 0.92, kn[1] + 2.0, kn[2] + 3.0]
            for n, w in (("ha" + side, 1.0), ("el" + side, 0.45)):
                p = j[n]
                j[n] = [p[i] + (target[i] - p[i]) * wv * w for i in range(3)]
        for n in HIPS:
            _add(j, n, dy=-1.5 * wv, dz=-2.0 * wv)
        for n in ("knL", "knR"):
            _add(j, n, dy=1.5 * wv, dz=-0.5 * wv)
    return j
