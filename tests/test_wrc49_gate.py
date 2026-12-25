"""WRC49 gate: getting up off the mat the way a body can.

  contacts   on four builds, every way up: a hand or boot that carries him is on the mat and stays there, and nothing
             goes into it
  arms       no upper arm swings up behind his back, getting up or lying on his front
  balance    his weight is over what holds him up, but for a moment as he shifts it
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools"), str(ROOT / "tests")]

import numpy as np  # noqa: E402

# what: (limit, what it says)
LIMITS = {"under": (3.0, "in into the mat"), "foot_gap": (2.0, "in under a planted boot"), "hand_gap": (4.2, "in under a planted hand"),
          "foot_slide": (12.0, "in of planted boots sliding"), "hand_slide": (8.0, "in of planted hands sliding"),
          "elbow_back": (0.72, "of straight back, an upper arm"), "off": (0.32, "of the time off balance")}
# each build does half the ways up, so all are seen on two
BUILDS = (("hogan", 0), ("undertaker", 1), ("bret", 1), ("vader", 0))


def main() -> int:
    import match_harness
    match_harness.setup()
    import getup_audit as GA
    from render3d import mat_motion as MM
    from render3d.live_rig import get_live_rig
    bad = 0

    def check(ok, msg):
        nonlocal bad
        bad += not ok
        print(f"  {'PASS' if ok else 'FAIL'} {msg}", flush=True)

    for legend, odd in BUILDS:
        got = GA.summary(legend, GA.CASES[odd::2] if odd else [c for i, c in enumerate(GA.CASES) if i % 2 == 0])
        for k, (lim, what) in LIMITS.items():
            (clip, flat), v = max(((c, r.get(k, 0.0)) for c, r in got.items()), key=lambda x: x[1])
            check(v <= lim, f"{legend}: at most {v:.2f} {what} ({clip}{' flat' if flat else ''}; <= {lim})")

    for legend, _ in BUILDS:
        rig, worst = get_live_rig(legend), (-99.0, "")
        for seed in range(4):
            for t in np.arange(0.0, 10.0, 0.5):
                S = rig.mat_skin(MM.lie(float(t), 0.5, seed, True), {"k": 0.0, "palms": {}, "from": "prone"}, {}, 1.0)
                for side in ("Left", "Right"):
                    el, sh = (rig.bone_world(side + b, S, np.eye(4)) for b in ("ForeArm", "Arm"))
                    worst = max(worst, (float(el[2] - sh[2]), f"{side.lower()}, man {seed} at {t:.1f} s"))
        check(worst[0] <= 1.0, f"{legend} on his front: his elbows stay down, {worst[0]:+.1f} in from the shoulder at most ({worst[1]}; <= 1)")
    print(f"\nWRC49 GATE: {'ALL CHECKS PASSED' if not bad else f'{bad} FAILURE(S)'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
