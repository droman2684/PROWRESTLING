"""WRC6.5: contact audit for the paired moves (render3d.grapple_library).

For every grapple, on several attacker / victim body pairs, at every keyframe where the attacker
holds the victim with a full grip (grip_w ~ 1), measures on the skinned models:

  hand contact   distance from each attacker hand bone to the victim's skin, less the palm's
                 thickness (grapple_library.HAND_SURFACE_IN)
  mat contact    at a keyframe that lays the victim on the mat (vground), his lowest skinned point's
                 height above the mat (at a bounce keyframe, only sinking into it counts)

    python tools/contact_audit.py [--pairs hogan:hbk,vader:bret] [--json out.json]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

CM = 2.54
PAIRS = (("hogan", "hbk"), ("bret", "vader"), ("hbk", "hogan"), ("vader", "bret"), ("flair", "razor"))
ORIGIN = (0.0, 0.0, 44.0, 1.5707963)
FLOOR = 44.0


def audit(pairs=PAIRS, verbose: bool = True) -> dict:
    from render3d import grapple_library as GL
    from render3d.live_rig import get_live_rig
    rows = []
    for gid, gdef in GL.GRAPPLE_LIBRARY.items():
        for a, v in pairs:
            ar, vr = get_live_rig(a), get_live_rig(v)
            # stepped at 60 fps with the move's grip memory, as the game plays it (WRC6.6 review)
            n = max(8, int(round(gdef.duration_s * 60.0 * gdef.end_p)))
            steps = sorted(set([gdef.end_p * i / n for i in range(n + 1)] + [min(kf.p, gdef.end_p) for kf in gdef.phases]))
            keyed = {round(min(kf.p, gdef.end_p), 6): kf for kf in gdef.phases}
            gs: dict = {}
            for p in steps:
                res = GL.evaluate_grapple_pair(gdef, p, ar, vr, ORIGIN, FLOOR, t_clock=p * gdef.duration_s, grip_state=gs)
                kf = keyed.get(round(p, 6))
                if kf is None:
                    continue
                if kf.grip is not None and kf.grip_w >= 0.99 and res.get("debug_hands"):
                    pts, nrm = GL.surface_world(vr, res["vic_skin"], res["vic_foot"], res["vic_facing"], step=1)
                    for side, d in res["debug_hands"].items():
                        # contact: the hand bone's distance from the victim's skin, less the palm's thickness
                        gap = float(np.min(np.linalg.norm(pts - d["hand_w"], axis=1))) - GL.HAND_SURFACE_IN
                        rows.append({"gid": gid, "pair": f"{a}:{v}", "p": round(p, 3), "kind": "hand", "side": side,
                                     "grip": kf.grip, "err_cm": round(abs(gap) * CM, 2),
                                     "socket_cm": round(d["socket_err_in"] * CM, 2),
                                     "ik_err_cm": round(d["ik_err_in"] * CM, 2)})
                if kf.vground:
                    zmin = GL._mesh_min_z_world(vr, res["vic_skin"], res["vic_foot"], res["vic_facing"])
                    rows.append({"gid": gid, "pair": f"{a}:{v}", "p": round(p, 3), "kind": "mat", "side": "-",
                                 "grip": kf.grip, "ik_err_cm": 0.0,
                                 # a bounce keyframe leaves the mat on purpose: only sinking counts there
                                 "err_cm": round((max(0.0, FLOOR - zmin) if kf.bounce > 0 else abs(zmin - FLOOR)) * CM, 2)})
    hands = [r for r in rows if r["kind"] == "hand"]
    mats = [r for r in rows if r["kind"] == "mat"]

    def p95(xs):
        xs = sorted(xs)
        return xs[int(0.95 * (len(xs) - 1))] if xs else 0.0
    res = {"hand_n": len(hands), "hand_within_3cm": sum(r["err_cm"] <= 3.0 for r in hands),
           "hand_p95_cm": p95([r["err_cm"] for r in hands]), "hand_max_cm": max((r["err_cm"] for r in hands), default=0.0),
           "mat_n": len(mats), "mat_within_3cm": sum(r["err_cm"] <= 3.0 for r in mats),
           "mat_max_cm": max((r["err_cm"] for r in mats), default=0.0),
           "worst": sorted(rows, key=lambda r: -r["err_cm"])[:25], "rows": rows}
    if verbose:
        print(f"hands: {res['hand_within_3cm']}/{res['hand_n']} within 3 cm, p95 {res['hand_p95_cm']:.1f} cm, max {res['hand_max_cm']:.1f} cm")
        print(f"mat:   {res['mat_within_3cm']}/{res['mat_n']} within 3 cm, max {res['mat_max_cm']:.1f} cm")
        from collections import Counter
        bad = Counter(r["gid"] for r in rows if r["err_cm"] > 3.0)
        print("moves with misses:", bad.most_common(15))
        for r in res["worst"]:
            print(f"  {r['err_cm']:6.1f} cm {r['kind']:4s} {r['gid']:24s} {r['pair']:12s} p={r['p']:<5} {r['side']} grip={r['grip']} ik={r['ik_err_cm']}")
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", default="")
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    pairs = tuple(tuple(x.split(":")) for x in a.pairs.split(",")) if a.pairs else PAIRS
    res = audit(pairs)
    if a.json:
        Path(a.json).write_text(json.dumps({k: v for k, v in res.items() if k != "rows"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
