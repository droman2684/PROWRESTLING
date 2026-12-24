"""WRC40: numpy's exact answers for single vectors, without its per-call overhead, and the match's
garbage-collector settings. numpy's norm / cross spend 5-25 us on a 3-vector; a frame made ~200 such calls."""
from __future__ import annotations

import gc
import math

import numpy as np


def vlen(v) -> float:
    """np.linalg.norm of one float vector (the same sum, so the same bits)."""
    try:
        return math.sqrt(v.dot(v))
    except AttributeError:                    # a list or a tuple
        return math.sqrt(sum(float(x) * float(x) for x in v))


def cols(M) -> np.ndarray:
    """np.linalg.norm(M, axis=0) of a real matrix."""
    return np.sqrt(np.add.reduce(M * M, axis=0))


def cross3(a, b) -> np.ndarray:
    """np.cross of two float 3-vectors."""
    a0, a1, a2 = float(a[0]), float(a[1]), float(a[2])
    b0, b1, b2 = float(b[0]), float(b[1]), float(b[2])
    return np.array((a1 * b2 - a2 * b1, a2 * b0 - a0 * b2, a0 * b1 - a1 * b0))


def settle_gc() -> None:
    """Call when a match has been built, before it is played: everything loaded so far is cleaned once and
    then left out of the collector's scans (they stopped the game for up to 10 ms). The last match is
    unfrozen first, so its memory is freed."""
    gc.unfreeze()
    gc.collect()
    gc.freeze()
    gc.set_threshold(10000, 10, 10)
