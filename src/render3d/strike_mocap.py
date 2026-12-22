"""WRC27.3: the body of a blow, from captured boxers and kickers.

The strike library authors each blow's body as angles (hip and chest turn, lean, side bend, weight
shift). Its poses at contact are close to a real boxer's (hips 30 degrees to his 37, chest 42 to 50), but
0.17 s later the body had swung back to about 30 % of its turn where his still holds nearly all of it,
the weight went 2-3 in forward (his 5-6), and the shoulder dropped 5 degrees (his 10). `apply` mixes the median captured motion
(assets/anim3d/strike_trunks.npz, tools/mocap_import.py --trunks) into those channels. The hands and the
kicking boot still aim at the man, so a blow lands where it did.
"""
from __future__ import annotations

import numpy as np

WEIGHT = 0.6                 # share of the captured motion
YAW_CAP = 62.0               # degrees: the most a mixed channel turns
# strike -> (captured set, mirrored)
USES = {
    "straight_punch": ("straight", False), "forearm_smash": ("straight", False), "jab": ("jab", False),
    "right_hook": ("hook", False), "left_hook": ("hook", True), "front_kick": ("front_kick", False),
    "big_boot": ("front_kick", False),
}
MIRRORED = ("pelvis_yaw", "chest_yaw", "torso_roll", "com_dx")
SETTLE_U = 0.55              # of the way from contact to the end: from here it eases home to the guard

_DATA: dict | None = None


def _load() -> dict:
    global _DATA
    if _DATA is None:
        _DATA = {}
        from render3d.mocap import _path
        p = _path().with_name("strike_trunks.npz")
        if p.exists():
            d = np.load(p, allow_pickle=False)
            _DATA = {k: d[k].astype(np.float64) for k in d.files if not k.startswith("_")}
            _DATA["_channels"] = [str(c) for c in d["_channels"]]
            _DATA["_t0"], _DATA["_fps"] = float(d["_t0"]), float(d["_fps"])
    return _DATA


def _smooth(k: float) -> float:
    k = max(0.0, min(1.0, k))
    return k * k * (3.0 - 2.0 * k)


def apply(strike, u: float, k: dict) -> dict:
    """`k` (strike_library.sample_strike at u) with the captured body mixed in. The guard at both ends
    is untouched; the wind-up is fitted to this strike's own, the follow-through runs in real time."""
    use = USES.get(strike.move_id)
    d = _load()
    if use is None or not d:
        return k
    name, mirror = use
    cu = float(strike.contact_u)
    if u <= cu:
        t = -0.40 * (1.0 - u / max(1e-3, cu))
        w = _smooth(u / max(1e-3, 0.25 * cu))
    else:
        t = (u - cu) * float(strike.duration_s)
        w = 1.0 - _smooth(((u - cu) / max(1e-3, 1.0 - cu) - SETTLE_U) / (1.0 - SETTLE_U))
    w *= WEIGHT
    if w <= 1e-4:
        return k
    C = d[name]
    x = max(0.0, min(len(C) - 1.001, (t - d["_t0"]) * d["_fps"]))
    i = int(x)
    row = C[i] + (C[i + 1] - C[i]) * (x - i)
    k = dict(k)
    for c, v in zip(d["_channels"], row):
        v = -float(v) if mirror and c in MIRRORED else float(v)
        v = float(k[c]) + (v - float(k[c])) * w
        k[c] = max(-YAW_CAP, min(YAW_CAP, v)) if c.endswith("yaw") else v
    return k
