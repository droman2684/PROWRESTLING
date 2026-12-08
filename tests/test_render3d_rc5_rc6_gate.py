"""RC5 strike suite + RC6 signature finishers gate (SIM 3D)."""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning
os.environ.pop("FPSPW_FULL_ROSTER", None)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from render3d import choreo  # noqa: E402
from render3d import move_poses as MP  # noqa: E402
from render3d import poses as P  # noqa: E402
from render3d import sim_bridge as SB  # noqa: E402
from render3d.renderer import Look  # noqa: E402
from roster import ROSTER, ROSTER_BY_ID  # noqa: E402

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


class W:
    def __init__(self, rid, state, **kw):
        self.state = state
        self.strike_flavor = dict(ROSTER_BY_ID[rid].get("strike_flavor", {}))
        self.strike_variant = ""
        self.attack_momentum = False
        self.combo_step = 0
        self.__dict__.update(kw)


def _live_finisher(name: str) -> bool:
    """True if the live 3D path draws this finisher: a grapple-library move (finisher batches 1-12), or a
    submission sim_bridge._live_submission maps to a 3-beat hold (DREAM / SLEEPER / CLUTCH -> sleeper_hold)."""
    from render3d import grapple_library as GL
    up = name.upper()
    return GL.match_grapple_id(up) is not None or any(k in up for k in ("DREAM", "SLEEPER", "CLUTCH"))


def main_gate() -> int:
    print("[RC5] strike suite")
    cases = {("flair", "punch", 2): "chop", ("bret", "punch", 2): "forearm", ("austin", "punch", 2): "haymaker",
             ("hogan", "kick", 0): "big_boot", ("hbk", "kick", 0): "superkick", ("andre", "punch", 2): "chop",
             ("rock", "punch", 0): "punch_l", ("rock", "punch", 1): "punch"}
    for (rid, st, step), want in cases.items():
        got = SB.strike_kind(W(rid, st, combo_step=step))
        check(got == want, f"{rid} {st} combo {step} -> {got}")
    runs = {"hbk": "forearm", "macho": "axe_handle", "cena": "shoulder_tackle", "hogan": "lariat", "andre": "big_boot"}
    for rid, want in runs.items():
        got = SB.strike_kind(W(rid, "punch", attack_momentum=True))
        check(got == want, f"{rid} running strike -> {got}")
    kinds = {SB.strike_kind(W(r["id"], s, combo_step=c)) for r in ROSTER for s in ("punch", "kick") for c in (0, 1, 2)}
    check(len(kinds) >= 7, f"{len(kinds)} distinct strikes across the ten")
    bb = P.big_boot(0.30)
    check(max(bb["anL"][2], bb["anR"][2]) > bb["pelvis"][2] + 10.0, "big boot: sole above the waist at contact")
    sk = P.superkick(0.30)
    check(max(sk["anL"][2], sk["anR"][2]) > sk["chest"][2] - 6.0, "superkick: foot up at chin height")
    bh = P.body_hit(0.14)
    check(bh["head"][2] < P.hit_react(0.12)["head"][2] - 4.0, "body blows double over, head shots snap back")
    cs = P.corner_slump(1.0)
    check(cs["haL"][2] > cs["chest"][2] - 6.0 and abs(cs["haL"][0] - cs["haR"][0]) > 40.0, "corner: arms draped on the ropes")
    print("[RC6] signature finishers")
    A = Look()
    for r in ROSTER:
        fin = r["finisher"]
        if r["finisher_type"] == "submission":
            vk = MP.HOLD_GRIPS.get(fin.upper(), (None,))[0]
            # WRC2.2: 3-beat holds (Million Dollar Dream, ...) now live in grapple_library.evaluate_submission_pair
            check(vk in ("fig4", "sharp") or _live_finisher(fin), f"{r['id']}: {fin} has its own hold")
            continue
        keys = choreo.keys_for(fin)
        # WRC2.2: the finisher batches moved signature finishers to the live grapple library, which the
        # game resolves first; a finisher is choreographed if either path has it
        check(bool(keys) or _live_finisher(fin), f"{r['id']}: {fin} choreographed")
        if not keys:
            continue
        land = choreo.actors(fin, keys[-1].p, (0, 0, 0, math.pi / 2), (0, 30, 0, -math.pi / 2), A, A)[1]
        low = min(p[2] for p in land.joints.values())
        check(low < 6.0, f"{r['id']}: {fin} ends with the opponent on the mat ({low:.1f} in)")
    ld = choreo.actors("ATOMIC LEG DROP", 0.82, (0, 0, 0, math.pi / 2), (0, 30, 0, -math.pi / 2), A, A)[0]
    check(ld.joints["pelvis"][2] > 20.0, f"leg drop: airborne before the drop ({ld.joints['pelvis'][2]:.0f} in)")
    ed = choreo.actors("MACHO ELBOW DROP", 0.85, (0, 0, 0, math.pi / 2), (0, 30, 0, -math.pi / 2), A, A)[0]
    check(abs(ed.joints["head"][2] - ed.joints["anL"][2]) < 18.0, "elbow drop: flying horizontal")
    for mv in ("FIGURE-FOUR", "SHARPSHOOTER"):
        vj, aj, pts, off = MP.hold_poses(mv, 1.0)
        check(all(k in vj for k in pts), f"{mv}: hold grips the legs {pts}")
    print()
    if FAILS:
        print(f"RC5/RC6 GATE: {len(FAILS)} FAILURE(S)")
        return 1
    print("RC5/RC6 GATE: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main_gate())
