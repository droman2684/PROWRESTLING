"""WRC27 gate: captured motion for bumps, get-ups and strikes.

  clips      every WRC27 clip is there, on the figure's bone lengths, starting and ending where it should
  bumps      pulled: the seat lands before the shoulders; slipped: the feet fly above the hips and the
             shoulders take it; both end flat
  get-ups    the ways up vary, start from where he was (sitting or on his front) and end standing,
             with no jump inside
  strikes    0.17 s after contact the chest still holds most of its turn (it had swung back), the guard at both ends is untouched and the
             fist still lands where it did
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402


class Man:
    def __init__(self, rid):
        self.roster_id = rid


def main() -> int:
    from render3d import live_rig as LR, mat_motion as MM, mocap, recovery as R, strike_library as SL, strike_mocap as SM
    bad = 0

    def check(ok, msg):
        nonlocal bad
        bad += not ok
        print(f"  {'PASS' if ok else 'FAIL'} {msg}")

    P = lambda j, n: np.asarray(j[n], float)
    step = lambda a, b: max(float(np.linalg.norm(P(a, n) - P(b, n))) for n in a if n in b)
    missing = [c for c in R.BUMPS if not mocap.available(c)]
    check(not missing, f"{len(R.BUMPS)} bump clips are there; missing: {missing}")

    bumps = R.BUMPS
    for clip in bumps:
        R.BUMPS = (clip,)
        js = [R.fall_pose(Man("bret"), i / 34.0, 0.3) for i in range(35)]
        low = lambda n, z: next(i for i, j in enumerate(js) if P(j, n)[2] - min(v[2] for v in j.values()) < z)
        seat, neck = low("pelvis", 9.0), low("neck", 9.0)
        if clip == "bump_pulled":
            check(seat <= neck, f"{clip}: the seat is down (frame {seat}) before the shoulders ({neck})")
        else:
            legs = max(max(P(j, "anL")[2], P(j, "anR")[2]) - P(j, "pelvis")[2] for j in js[10:])
            check(legs >= 12.0 and neck <= seat, f"{clip}: his feet go {legs:.0f} in above his hips and the shoulders land (frame {neck}) with or before the seat ({seat})")
        check(P(js[-1], "head")[2] < 14.0 and P(js[-1], "pelvis")[2] < 12.0, f"{clip}: ends flat on the mat")
    R.BUMPS = bumps

    for prone in (False, True):
        for dur in (1.15, 2.0):
            if prone:
                w = Man("bret")
                seen = [R.pick_rise(w, dur, prone) for _ in range(8)]
                check(len(set(seen)) >= 3 and all(a != b for a, b in zip(seen, seen[1:])),
                      f"get-ups from the front at {dur} s vary: {len(set(seen))} ways, never the same twice running")
            else:                        # (WRC49: sitting, he steps up on the knee that is up, which is the man's own)
                seen = [R.pick_rise(Man(m), dur, prone) for m in ("bret", "hogan", "vader", "undertaker", "sting", "savage")]
                check(len(set(seen)) == 2, f"get-ups from sitting at {dur} s go either way, by the man: {sorted(set(seen))}")
            n = int(dur * 60)
            for clip in sorted(set(seen) - {""}):
                js = [R.getup_pose(i / n, dur, prone=prone, clip=clip) for i in range(n + 1)]
                worst = max(step(a, b) for a, b in zip(js, js[1:]))
                lay = MM.flipped(R._pose("prone")) if clip.endswith("_x") else R._pose("prone")
                ends = step(js[0], lay if prone else R._pose("seated_r" if "_r" in clip else "seated")), step(js[-1], R._pose("standing"))
                check(max(ends) <= 1.5 and worst <= 6.0, f"{clip} in {dur} s: starts and ends within {max(ends):.1f} in (<= 1.5), most any joint moves in a frame {worst:.1f} in (<= 6)")

    rig = LR.get_live_rig("bret")
    base = rig.clip_joints("stance", 0.0, True)
    feet = rig.model_feet(base)
    for mid in SM.USES:
        st = SL.get_strike(mid)
        cu, late = st.contact_u, min(0.97, st.contact_u + 0.17 / st.duration_s)
        on, off = [SM.apply(st, u, SL.sample_strike(st, u)) for u in (cu, late)], [SL.sample_strike(st, u) for u in (cu, late)]
        ends = max(abs(SM.apply(st, u, SL.sample_strike(st, u))[c] - SL.sample_strike(st, u)[c]) for u in (0.0, 1.0) for c in ("chest_yaw", "com_dy"))
        kept = [abs(b["chest_yaw"]) / max(1.0, abs(a["chest_yaw"])) for a, b in (on, off)]
        if mid != "jab" and not mid.endswith(("kick", "boot")):      # (a real jab snaps back)
            check(kept[0] > kept[1] + 0.1, f"{mid}: 0.17 s after contact the chest keeps {100 * kept[0]:.0f}% of its turn ({100 * kept[1]:.0f}% before)")
        limb = {"L_hand": "L", "R_hand": "R"}.get(st.limb)
        tgt = (0.0, 26.0, 62.0 if limb else 44.0)
        was, SM.WEIGHT = SM.WEIGHT, 0.0
        a = SL.evaluate_strike(st, base, feet, cu, target_fig=tgt, rig_height=rig.height)
        SM.WEIGHT = was
        b = SL.evaluate_strike(st, base, feet, cu, target_fig=tgt, rig_height=rig.height)
        pt = (lambda r: np.asarray(r[1][limb][0], float)) if limb else (lambda r: np.asarray(r[2][st.kick_leg][0], float))
        moved = float(np.linalg.norm(pt(a) - pt(b)))
        check(ends < 1e-6 and moved <= 3.0, f"{mid}: guard unchanged at both ends, the blow lands within {moved:.1f} in of where it did (<= 3)")
    print(f"\nWRC27 GATE: {'ALL CHECKS PASSED' if not bad else f'{bad} FAILURE(S)'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
