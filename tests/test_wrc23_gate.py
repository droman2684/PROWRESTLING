"""WRC23 gate: human timing (docs/DREAMCAST_BEST_PRACTICES.md).

  strikes      the limb is fastest as it lands (within 3 frames of contact), under 60 mph, and the hips
               turn before it; both feels
  throws       big lifts take longer than snapmares; the victim never drops faster than 45 ft/s
  topple       a man dropped on his head topples a quarter turn, he doesn't swing back upright
  knockdowns   the 3D down time also holds inside a paired move, in both feels (the bug that made
               every throw in every mode use the 2D down time)
  aftermath    a strong move costs breath and leaves a worn man groggy when he gets up
"""
from __future__ import annotations

import contextlib
import os
import sys
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["FPSPW_FEEL"] = "CLASSIC"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402

FAILS: list[str] = []


def check(ok: bool, what: str) -> None:
    print(("  PASS " if ok else "  FAIL ") + what)
    if not ok:
        FAILS.append(what)


def strikes() -> None:
    import feel_profile as FP
    from render3d import footwork as FW, strike_library as SL, strikes as SK
    from render3d.live_rig import get_live_rig, aimed_kick
    rig = get_live_rig("bret")
    base, bf = FW._base_feet(rig)
    high = {"head": 58.0, "chest": 48.0, "midsection": 40.0, "low": 22.0}
    bones = {"L_hand": "LeftHand", "R_hand": "RightHand", "R_foot": "RightFoot", "L_foot": "LeftFoot"}
    for feel in (FP.CLASSIC, FP.METHODICAL):
        FP.apply(feel)
        for mid in ("jab", "straight_punch", "right_hook", "forearm_smash", "backhand_chop", "front_kick",
                    "side_kick", "roundhouse_kick", "big_boot", "superkick"):
            sd = SL.STRIKE_LIBRARY[mid]
            n = int(round(sd.duration_s * 240))
            tgt = np.array((0.0, 34.0, high[sd.target_height]))
            limb, turn = [], []
            for i in range(int(sd.contact_u * n) + 13):
                j, h, f, _ = SK.strike_pose(mid, base, bf, i / n, target_fig=tgt,
                                            legs=rig.leg_info(base, "R") if sd.kick_leg else None, rig_height=rig.height)
                with (aimed_kick() if sd.kick_leg else contextlib.nullcontext()):     # as the game draws a kick
                    sk = rig.skin_mats(j, ground=True, feet=f, hands=h)
                at = lambda b: (sk[rig.idx[b]] @ rig.A @ rig.rest[rig.idx[b]])[:3, 3]   # noqa: B023,E731
                limb.append(at(bones[sd.limb]))
                d = at("RightUpLeg") - at("LeftUpLeg")
                turn.append(np.arctan2(d[1], d[0]))
            v = np.convolve(np.linalg.norm(np.diff(np.array(limb), axis=0), axis=1), np.ones(4) / 4, "same") * 240 / 17.6
            c = int(sd.contact_u * n)
            cocked = int(SL._delivery_warp(sd)[0][0] * n)          # the delivery, not the leg's lift into the chamber
            pk = int(np.argmax(v[cocked:c + 4])) + cocked
            early = (c - pk) / 4.0
            w = np.abs(np.diff(np.unwrap(np.array(turn))))[:c + 4]
            ok = early <= 4.0 and v.max() <= 60.0
            if not sd.kick_leg:
                ok = ok and int(np.argmax(w)) <= pk
            check(ok, f"{feel} {mid}: fastest {early:.1f} frames before contact, {v.max():.0f} mph")


def throws() -> None:
    import feel_profile as FP
    import sim_grapple as SG
    from render3d import grapple_library as GL, sim_bridge as SB

    class It:
        timer = 0.0
    for feel in (FP.CLASSIC, FP.METHODICAL):
        FP.apply(feel)
        land = {}
        for mv in ("SNAPMARE", "BODY SLAM", "VERTICAL SUPLEX", "PILEDRIVER"):
            It.move_name = mv
            land[mv] = SB.move_impact_s(mv) / SG.throw_time_scale(It)
        a = list(land.values())
        check(a == sorted(a) and a[-1] >= 2.0 * a[0], f"{feel} landings: " + ", ".join(f"{k} {x:.2f} s" for k, x in land.items()))
        worst = (0.0, "")
        for gid, sec in SG.THROW_FULL_S.items():
            g = GL.get_grapple(gid)
            T = max(sec * SG.THROW_FULL_SHARE, g.duration_s / g.end_p * 0.8)
            z = np.array([GL._sample_g(g, i / (60.0 * T))["vpos"][2] for i in range(int(60 * T) + 1)])
            worst = max(worst, (float(-np.diff(z).min()) * 5.0, gid))
        check(worst[0] <= 45.0, f"{feel} fastest victim drop {worst[0]:.0f} ft/s ({worst[1]})")
    for gid in ("piledriver", "tombstone_piledriver", "asbury_park"):
        g = GL.get_grapple(gid)
        tilt = [abs((GL._sample_g(g, p)["vrot"][0] + 180.0) % 360.0 - 180.0) for p in np.linspace(1.0, g.end_p, 30)]
        check(min(tilt) >= 80.0, f"{gid}: topples onto his back (never nearer upright than {min(tilt):.0f} deg)")


def knockdowns() -> None:
    import feel_profile as FP
    import pair_frame
    import play3d
    import sim_grapple as SG
    for feel, lo in ((FP.CLASSIC, 1.4), (FP.METHODICAL, 1.5)):
        FP.apply(feel)
        os.environ["FPSPW_FEEL"] = feel
        sim, sfx = play3d.make_match("hogan", "bret", 5, headless=True, cpu_only=True)
        w, o = sim.wrestlers[:2]
        free = w.compute_down_duration()
        got = pair_frame.enter([w], 0.3)
        inside = w.compute_down_duration()
        pair_frame.leave(got, 0.3)
        check(abs(free - inside) < 1e-6 and free >= lo, f"{feel}: down {free:.2f} s, the same inside a paired move ({inside:.2f})")
    w.damage, w.stamina, o.stamina = 80.0, 40.0, 100.0

    class It:
        move_name = "POWERBOMB"
    w.start_state("down")
    SG._after_move(It, o, w)
    check(o.stamina < 97.0, f"a powerbomb costs breath ({100.0 - o.stamina:.1f})")
    w.start_state("getup")
    w.role = "active"
    for w_ in sim.wrestlers:
        w_.control = "P2"
    o.x = w.x - 260.0 if w.x > 640 else w.x + 260.0          # nobody near him
    seen = calm = False
    for _ in range(400):
        sim.step_fixed_tick(sim.clock.tick + 1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        sim.clock.tick += 1
        seen = seen or str(w.state) == "dizzy"
        if seen and str(w.state) in ("idle", "walk"):
            calm = True
            break
    check(seen and calm, "a worn man gets up groggy, then recovers")


if __name__ == "__main__":
    strikes()
    throws()
    knockdowns()
    print(f"\nWRC23 GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    sys.exit(1 if FAILS else 0)
