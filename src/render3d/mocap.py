"""Runtime access to the retargeted CMU motion-capture clips (tools/mocap_import.py).

Clips are stored in figure space (the same joint dict poses.pose() produces: x right, y forward,
z up, inches, pelvis over the origin, grounded), so a sampled frame drops straight into the rig
solver for any body build. Loops are sampled by phase, one-shot clips by normalised time.
If the clip file is missing, available() is False and render3d.poses keeps its procedural poses.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

_DATA: dict | None = None


def _path() -> Path:
    try:
        from render3d.renderer import ROOT
        return ROOT / "assets" / "anim3d" / "mocap_clips.npz"
    except Exception:
        return Path(__file__).resolve().parents[2] / "assets" / "anim3d" / "mocap_clips.npz"


def _load() -> dict:
    global _DATA
    if _DATA is None:
        _DATA = {}
        p = _path()
        if p.exists():
            d = np.load(p, allow_pickle=False)
            joints = [str(x) for x in d["_joints"]]
            meta = json.loads(str(d["_meta"]))
            for name, m in meta.items():
                _DATA[name] = {"frames": d[name].astype(np.float64), "meta": m}
            _DATA["_joints"] = joints
    return _DATA


def available(name: str | None = None) -> bool:
    d = _load()
    return bool(d) and (name is None or name in d)


def stride_in(name: str, default: float) -> float:
    d = _load()
    s = float(d[name]["meta"].get("stride_in", 0.0)) if name in d else 0.0
    return s if s > 1.0 else default


def frames(name: str) -> int:
    return len(_load()[name]["frames"])


def duration(name: str) -> float:
    c = _load()[name]
    return len(c["frames"]) / float(c["meta"].get("fps", 30))


def _to_joints(f: np.ndarray) -> dict:
    names = _load()["_joints"]
    return {k: (float(f[i, 0]), float(f[i, 1]), float(f[i, 2])) for i, k in enumerate(names)}


def sample(name: str, x: float, loop: bool | None = None) -> dict:
    """Phase (loops, wraps) or normalised time 0..1 (one-shots, clamped) -> joint dict."""
    c = _load()[name]
    F = c["frames"]
    n = len(F)
    is_loop = c["meta"].get("loop", False) if loop is None else loop
    if is_loop:
        u = (x % 1.0) * n
        i0 = int(u) % n
        i1 = (i0 + 1) % n
    else:
        u = max(0.0, min(1.0, x)) * (n - 1)
        i0 = int(u)
        i1 = min(n - 1, i0 + 1)
    w = u - int(u)
    return _to_joints(F[i0] * (1.0 - w) + F[i1] * w)
