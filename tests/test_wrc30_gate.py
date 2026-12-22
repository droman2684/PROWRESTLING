"""WRC30 gate: the move announced is the move shown.

Every throw a wrestler with a 3D model can be announced doing (kits, archetype tables, groggy and whip
moves, counters, chain-wrestling exits, finishers) resolves to an animation of that name, not to another
move's; every wear-down hold and submission finisher resolves to its own hold.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

# the same move under another man's name for it
SAME_MOVE = {"HOLLYWOOD LEG DROP": "atomic_leg_drop", "OUTSIDER'S EDGE": "razors_edge", "CONVICT CHOKEHOLD": "chokehold",
             "SUPLEX": "vertical_suplex", "GREETINGS FROM ASBURY PARK": "asbury_park", "BELLY-TO-BELLY SUPLEX": "belly_to_belly"}
HOLDS = {"CAMEL CLUTCH": "camel_clutch", "BOSTON CRAB": "boston_crab", "SHARPSHOOTER": "sharpshooter", "FIGURE-FOUR": "figure_four",
         "FIGURE-FOUR LEGLOCK": "figure_four", "SLEEPER HOLD": "sleeper_hold", "MILLION DOLLAR DREAM": "sleeper_hold"}
NOT_THROWS = {"IRISH WHIP"}
NOT_LIVE = {"DIAMOND CUTTER"}            # its owner has no 3D model


def main() -> int:
    import pygame
    pygame.init()
    import chain_wrestling as CW
    import prototype as P
    import roster
    from render3d import grapple_library as GL, sim_bridge as SB
    bad = 0

    def check(ok, msg):
        nonlocal bad
        bad += not ok
        print(f"  {'PASS' if ok else 'FAIL'} {msg}")

    P.install()
    ids = sorted(roster.three_d_ids())
    fins = {i: roster.ROSTER_BY_ID[i] for i in ids if i in roster.ROSTER_BY_ID}
    subs = {str(e["finisher"]).upper() for e in fins.values() if e.get("finisher_type") == "submission"}
    names = set(P.ALLOWED) | set(P.PAIRED_REVERSAL_MAP.values()) | set(P.REVERSAL_MOVES)
    names |= {m for t in (P.GROGGY_MOVES, P.WHIP_CATCHES) for row in t.values() for m in row}
    names |= {m for h in CW.HOLDS.values() for m in h.get("exits", {}).values() if m in P.ALLOWED}
    names |= {str(e["finisher"]).upper() for e in fins.values()} - subs
    names -= NOT_THROWS | NOT_LIVE | set(P.CORNER_STYLES)

    norm = lambda s: "".join(c for c in s.upper() if c.isalnum())
    wrong = []
    for n in sorted(names):
        gid = GL.match_grapple_id(n)
        own = gid is not None and (norm(GL.GRAPPLE_LIBRARY[gid].display_name) == norm(n) or SAME_MOVE.get(n) == gid)
        if not own:
            wrong.append(f"{n} -> {gid}")
    check(len(names) >= 50 and not wrong, f"{len(names)} announced throws of {len(ids)} wrestlers each play their own animation; wrong: {wrong}")

    # no two different names share a set of key poses, unless one is the same move done as a finisher
    asked = []
    orig = GL.evaluate_submission_pair
    holds = subs | {P.ARCHETYPE_MOVES[k]["ground"][2] for k in P.ARCHETYPE_MOVES}
    check(holds <= set(HOLDS), f"all {len(holds)} holds have a known animation; without: {sorted(holds - set(HOLDS))}")

    class W:
        def __init__(self, rid):
            self.roster_id, self.x, self.y, self.z, self.outside_ring, self.facing_angle = rid, 640.0, 420.0, 0.0, False, 0.0
            self.state, self.damage, self.stamina, self.state_time = "sub", 0.0, 100.0, 1.0

    class It:
        actor, victim, timer = W("hogan"), W("bret"), 2.0

    def spy(sub_id, *a, **k):
        asked.append(sub_id)
        return orig(sub_id, *a, **k)
    GL.evaluate_submission_pair = spy
    SB.LIVE_LEGENDS = set(ids)
    for h in sorted(holds & set(HOLDS)):
        asked.clear()
        it = It()
        it.move_name = h
        SB._live_submission(it)
        check(asked == [HOLDS[h]], f"{h} plays {asked}")

    # the Camel Clutch: hands under the chin, chest off the mat, on a big man and a small one
    import numpy as np
    from render3d.live_rig import get_live_rig
    for a, v in (("hogan", "flair"), ("bret", "earthquake")):
        ar, vr = get_live_rig(a), get_live_rig(v)
        q = orig("camel_clutch", ar, vr, (0.0, 0.0), 0.0, 44.0, 1.0, hold_elapsed=1.0)
        at = lambda k, r, b: GL._bone_world_pos(r, q[k + "_skin"], q[k + "_foot"], q[k + "_facing"], b)
        far = max(float(np.linalg.norm(at("atk", ar, h) - at("vic", vr, "Neck"))) for h in ("LeftHand", "RightHand"))
        up = float(at("vic", vr, "Neck")[2] - at("vic", vr, "Hips")[2])
        check(far <= 7.0 and up >= 12.0, f"camel clutch {a} on {v}: hands {far:.1f} in from the neck (<= 7), chest up {up:.0f} in (>= 12)")
    print(f"\nWRC30 GATE: {'ALL CHECKS PASSED' if not bad else f'{bad} FAILURE(S)'}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
