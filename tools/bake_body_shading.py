"""Bake muscle-definition / cavity shading into the wrestler meshes (per-vertex `tint`).

The MakeHuman bodies carry their muscle forms in the geometry, but under smooth game lighting
those forms barely read. This pass measures, per vertex, how far the surface sits below a
smoothed copy of itself at two scales:

    small scale (~1-2 in): grooves between muscles (pec line, abs, deltoid / bicep split, knees)
    large scale (~4-6 in): broad cavities (armpits, under the chest, spine valley, crotch, neck)

Concave spots get darker, convex muscle bellies a touch brighter. The result multiplies the
vertex `tint` (the renderer applies tint to lighting), so attire painted over skin keeps the
same folds. Pure numpy: runs on the exported .npz files directly, and from Blender's Python.

    python tools/bake_body_shading.py            # bakes every assets/models3d/wrestler_*.npz
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "assets" / "models3d"

# (smoothing iterations, strength) per scale; strength is per inch of depth below the smooth surface.
SMALL = (6, 1.7)
LARGE = (40, 0.42)
LO, HI = 0.32, 1.12
VERSION = 3


def _weld(pos: np.ndarray):
    key = np.round(pos.astype(np.float64) * 2000.0).astype(np.int64)
    uniq, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    n = len(uniq)
    P = np.zeros((n, 3))
    np.add.at(P, inv, pos)
    cnt = np.bincount(inv, minlength=n).astype(np.float64)
    return P / cnt[:, None], inv


def _edges(inv: np.ndarray) -> np.ndarray:
    t = inv.reshape(-1, 3)
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    e = np.sort(e, axis=1)
    e = e[e[:, 0] != e[:, 1]]
    return np.unique(e, axis=0)


def _normals(P: np.ndarray, inv: np.ndarray) -> np.ndarray:
    t = inv.reshape(-1, 3)
    fn = np.cross(P[t[:, 1]] - P[t[:, 0]], P[t[:, 2]] - P[t[:, 0]])
    N = np.zeros_like(P)
    for k in range(3):
        np.add.at(N, t[:, k], fn)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)


def _smooth(P: np.ndarray, E: np.ndarray, iters: int) -> np.ndarray:
    n = len(P)
    deg = np.bincount(E[:, 0], minlength=n) + np.bincount(E[:, 1], minlength=n)
    deg = np.maximum(deg, 1).astype(np.float64)[:, None]
    Q = P.copy()
    for _ in range(iters):
        S = np.zeros_like(Q)
        np.add.at(S, E[:, 0], Q[E[:, 1]])
        np.add.at(S, E[:, 1], Q[E[:, 0]])
        Q = 0.5 * Q + 0.5 * S / deg
    return Q


def _blur(v: np.ndarray, E: np.ndarray, iters: int) -> np.ndarray:
    n = len(v)
    deg = np.bincount(E[:, 0], minlength=n) + np.bincount(E[:, 1], minlength=n)
    deg = np.maximum(deg, 1).astype(np.float64)
    for _ in range(iters):
        S = np.zeros(n)
        np.add.at(S, E[:, 0], v[E[:, 1]])
        np.add.at(S, E[:, 1], v[E[:, 0]])
        v = 0.5 * v + 0.5 * S / deg
    return v


def shading_for(pos: np.ndarray, small=SMALL, large=LARGE) -> np.ndarray:
    """Per-(flattened) vertex shading factor in [LO, HI] for a triangle-soup mesh."""
    P, inv = _weld(pos)
    E = _edges(inv)
    N = _normals(P, inv)
    occ = np.ones(len(P))
    for iters, k in (small, large):
        d = np.einsum("ij,ij->i", P - _smooth(P, E, iters), N)   # <0: below the smooth surface
        d = _blur(d, E, 1)
        occ += k * np.where(d < 0.0, d, 0.35 * d)
    occ = np.clip(occ, LO, HI)
    return occ[inv].astype(np.float32)


PARTS = {"body": (SMALL, LARGE), "boots": ((4, 0.40), (16, 0.10))}
NORMAL_SHARPEN = 1.35        # body normals pushed away from a smoothed copy (muscle definition)
NORMAL_SMOOTH_ITERS = 10


def sharpened_normals(pos: np.ndarray, norm: np.ndarray, amount: float = NORMAL_SHARPEN,
                      iters: int = NORMAL_SMOOTH_ITERS) -> np.ndarray:
    """Unsharp-mask the vertex normals: n + amount * (n - smooth(n)). Muscle forms that are only
    gentle bumps in the mesh then turn with the light like real definition."""
    P, inv = _weld(pos)
    E = _edges(inv)
    n = len(P)
    N = np.zeros((n, 3))
    np.add.at(N, inv, norm.astype(np.float64))
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    S = N.copy()
    deg = np.bincount(E[:, 0], minlength=n) + np.bincount(E[:, 1], minlength=n)
    deg = np.maximum(deg, 1).astype(np.float64)[:, None]
    for _ in range(iters):
        acc = np.zeros_like(S)
        np.add.at(acc, E[:, 0], S[E[:, 1]])
        np.add.at(acc, E[:, 1], S[E[:, 0]])
        S = 0.5 * S + 0.5 * acc / deg
        S /= np.maximum(np.linalg.norm(S, axis=1, keepdims=True), 1e-9)
    O = N + amount * (N - S)
    O /= np.maximum(np.linalg.norm(O, axis=1, keepdims=True), 1e-9)
    # keep seams / per-corner normals: apply the welded correction to each corner normal
    corr = O[inv] - N[inv]
    out = norm.astype(np.float64) + corr
    out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)
    return out.astype(np.float32)


def bake_file(path: Path, force: bool = False) -> bool:
    d = dict(np.load(path, allow_pickle=False))
    if not force and int(d.get("shading_version", 0)) >= VERSION:
        return False
    for part, (sm, lg) in PARTS.items():
        key = f"{part}__pos"
        if key not in d:
            continue
        base = d.get(f"{part}__tint_base", d[f"{part}__tint"]).astype(np.float32)
        d[f"{part}__tint_base"] = base
        d[f"{part}__tint"] = (base * shading_for(d[key], sm, lg)).astype(np.float32)
        if part == "body":
            nb = d.get("body__norm_base", d["body__norm"]).astype(np.float32)
            d["body__norm_base"] = nb
            d["body__norm"] = sharpened_normals(d[key], nb)
    d["shading_version"] = np.int32(VERSION)
    np.savez_compressed(path, **d)
    return True


def main(argv) -> int:
    force = "--force" in argv
    files = [Path(a) for a in argv[1:] if not a.startswith("--")] or sorted(MODELS.glob("wrestler_*.npz"))
    for f in files:
        print(f.name, "baked" if bake_file(f, force) else "already baked")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
