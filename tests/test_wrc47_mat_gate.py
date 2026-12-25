"""WRC47 gate: getting up and rolling.

  roll       a roll turns him over (it slid him along flat on his back), he crosses his own body, his head stays where
             it was, and no joint jumps while he rolls or settles
  front      a man on his front is never lifted into a sit; about half of the others turn over to get up
  flat       after a throw or a pin he starts from flat, not from sitting
  skating    his hands, knees and boots stay put on the mat (they slid 26-86 in a get-up)
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["FPSPW_FEEL"] = "CLASSIC"
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[1]
for p in ("src", "tools"):
    sys.path.insert(0, str(ROOT / p))

import numpy as np  # noqa: E402

BONES = ("Hips", "Head", "LeftHand", "RightHand", "LeftFoot", "RightFoot", "LeftLeg", "RightLeg")


def film(ang: float, stick=None, prone=False, over=None, damage=40.0, clip=None, flat=False):
    """One knocked-down man through the live path until he is up: [(state, bones, chest normal z, wrestler x, y, prone, seated)]"""
    import mat_work
    from play3d import make_match
    from render3d import footwork as FW, recovery as R, sim_bridge as SB
    from render3d.camera import CameraDirector
    from render3d.live_rig import get_live_rig
    from render3d import mat_motion as MM
    from sim_style import CENTER_X, CENTER_Y
    was, sits = (mat_work.turns_over, R.pick_rise), MM.sits_right
    if over is not None:
        mat_work.turns_over = lambda w: over
    if clip is not None:
        R.pick_rise = lambda w, *_: clip + (R.lies(w) if prone else "")
        MM.sits_right = lambda _: "_r" in clip                # (WRC49: he gets up on the knee he sits with)
    try:
        SB._LIVE_FW.clear()
        sim, sfx = make_match("hogan", "undertaker", 5, headless=True)
        w, o = sim.wrestlers[:2]
        w.control, o.control = "P1", "P2"
        cam = CameraDirector(aspect=16 / 9)
        cam.snap(SB.focus_points(sim))
        rig, out, rolled = get_live_rig("hogan"), [], False

        def tick(mv=(0, 0, False)):
            o.x, o.y, o.vx, o.vy = CENTER_X + 230, CENTER_Y - 150, 0.0, 0.0
            sim.step_fixed_tick(sim.clock.tick + 1, mv, (0, 0, False), sfx)
            sim.clock.tick += 1
            SB.scene(sim, cam.update(1 / 60, SB.focus_points(sim)))
            return next(i for i in SB.take_live() if i["legend"] == "hogan")
        for _ in range(20):
            tick()
        w.x, w.y, w.damage = CENTER_X - 20, CENTER_Y, damage
        w.set_facing_angle(ang)
        w.start_state("down")
        w.down_prone = prone
        if flat:
            w.down_duration = 5.0                              # he is nowhere near sitting up
        for n_ in range(600):
            if flat and n_ == 40:                              # as after a throw or a pin: straight up, from flat
                w.start_state("getup")
            mv = (0, 0, False)
            if stick is not None and not rolled and w.state == "down" and w.state_time > 0.5:
                mv = (*stick, False)
            it = tick(mv)
            rolled = rolled or w.state == "down_roll"
            M = np.eye(4)
            M[:3, :3], M[:3, 3] = FW._rot(float(it["facing"])), it["foot"]
            b = {n: np.asarray(rig.bone_world(n, it["skin"], M), float) for n in (*BONES, "LeftArm", "RightArm")}
            for s in "LR":                                     # (WRC49: the sole itself, the lowest of the boot as drawn)
                b["sole" + s] = 44.0 + rig._min_z(it["skin"], rig._mat_packs()["foot" + s])
            n = np.cross(b["Head"] - b["Hips"], b["RightArm"] - b["LeftArm"])
            out.append((str(w.state), b, float(n[2] / np.linalg.norm(n)), w.x, w.y, bool(w.down_prone), bool(w.sim_seated)))
            if w.state in ("idle", "dizzy"):
                break
        return out
    finally:
        (mat_work.turns_over, R.pick_rise), MM.sits_right = was, sits


def jumps(F) -> float:
    """The worst one-frame jump that the frames beside it do not share (in)."""
    worst = 0.0
    for a, b, c, d in zip(F, F[1:], F[2:], F[3:]):
        for n in BONES:
            m = [float(np.linalg.norm(q[1][n] - p[1][n])) for p, q in ((a, b), (b, c), (c, d))]
            if m[1] > 2.5 * max(m[0], m[2], 0.4):
                worst = max(worst, m[1])
    return worst


def skate(F) -> float:
    """How far the part of him that stays lowest slides in the get-up (in). (WRC49: a boot is down when its sole
    is within half an inch of the mat. How high its ankle is says less: 5.7-6.7 in for a flat boot, by how his shin leans.)"""
    G, low, s = [f[1] for f in F if f[0] == "getup"], {"LeftHand": 48.2, "RightHand": 48.2, "LeftLeg": 48.5, "RightLeg": 48.5}, 0.0
    for a, b in zip(G, G[1:]):
        on = [float(np.linalg.norm((b[n] - a[n])[:2])) for n, z in low.items() if a[n][2] < z and b[n][2] < z]
        on += [float(np.linalg.norm((b[n] - a[n])[:2])) for n in ("LeftFoot", "RightFoot") if max(a["sole" + n[0]], b["sole" + n[0]]) < 44.5]
        s += min(on) if on else 0.0
    return s


def main() -> int:
    import match_harness
    match_harness.setup()
    from render3d import mat_motion as MM
    bad = 0

    def check(ok, msg):
        nonlocal bad
        bad += not ok
        print(f"  {'PASS' if ok else 'FAIL'} {msg}")

    worst, meet = (0.0, ""), 0.0
    for prone in (False, True):
        for seed in (3, 4, 8):
            for side in (1, -1):
                for t in (0.2, 0.6, 1.5, 2.6, 3.7, 5.0):
                    J = [MM.roll(t, 0.4, seed, i / 37, side, prone) for i in range(38)]
                    ov = MM.goes_over(t, 0.4, seed, prone, side)
                    after = [MM.lie(t + 0.62 + i / 60, 0.4, seed, not prone, (i / 60, side, ov)) for i in range(45)]
                    after = [{n: np.array((-p[0], -p[1], p[2])) for n, p in j.items()} for j in after]
                    A = MM.lie(t, 0.4, seed, prone)
                    meet = max(meet, *(float(np.linalg.norm(J[0][n] - A[n])) for n in A), *(float(np.linalg.norm(J[-1][n] - after[0][n])) for n in A))
                    Q = J + after
                    for i, (a, b) in enumerate(zip(Q, Q[1:])):
                        for n in a:
                            worst = max(worst, (float(np.linalg.norm(b[n] - a[n])), f"{n} at {i}"))
    check(meet <= 1.5, f"a roll starts and ends as he lies, within {meet:.1f} in (<= 1.5)")
    check(worst[0] <= 10.0, f"in 72 rolls no joint moves more than {worst[0]:.1f} in in a frame ({worst[1]}; <= 10)")

    for name, ang, stick, prone in (("up the screen", 0.0, (0, -1), False), ("down the screen", 0.0, (0, 1), False),
                                    ("to the right", math.pi / 2, (1, 0), False), ("from his front", 0.0, (0, 1), True)):
        F = film(ang, stick, prone, over=False)
        i = [k for k, f in enumerate(F) if f[0] == "down_roll"]
        a, b = F[i[0] - 1], F[i[-1] + 1]
        d = np.array((b[3] - a[3], b[4] - a[4])) / 2.75
        along = abs(d[0] * math.cos(ang) + d[1] * math.sin(ang))
        way = float(d @ np.array(stick, float))
        head = (b[1]["Head"] - b[1]["Hips"])[:2] @ (a[1]["Head"] - a[1]["Hips"])[:2]
        check(a[2] * b[2] < -0.5 and way > 20.0 and along < 1.0 and head > 0.0 and b[5] != prone,
              f"roll {name}: chest {a[2]:+.1f} -> {b[2]:+.1f}, {way:.0f} in the way of the stick, his head stays that end")
        j = jumps(F[i[0] - 6:i[-1] + 30])
        check(j <= 5.0, f"roll {name}: worst one-frame jump {j:.1f} in (<= 5)")

    F = film(0.0, prone=True)
    check(not any(f[6] for f in F) and max(f[1]["Head"][2] for f in F[20:] if f[0] == "down") < 62.0,
          "a man on his front stays on it until he pushes himself up (he was lifted into a sit)")
    F = film(0.0, over=True)
    up = next(f for f in F if f[0] == "getup")
    check(up[2] < -0.5 and not any(f[6] for f in F), "turning over: on his front when he starts to get up, never seated")
    import mat_work

    class Man:
        def __init__(self, i):
            self.roster_id, self.mat_downs, self.outside_ring = f"m{i}", 0, True
    share = np.mean([[mat_work.turns_over(m) for _ in range(20)] for m in (Man(i) for i in range(40))])
    check(0.4 <= share <= 0.6, f"{100 * share:.0f} % of the men on their backs turn over to get up (40-60)")

    total, worst = [], (0.0, "")
    from render3d import getup_moves as GM
    for clip in GM.CLIPS:
        prone = not clip.startswith("back")
        for flat in ((False,) if prone else (False, True)):
            F = film(0.0, prone=prone, over=False, clip=clip, flat=flat)
            total.append(skate(F))
            worst = max(worst, (jumps(F), f"{clip}{' from flat' if flat else ''}"))
            if flat:
                g = [f for f in F if f[0] == "getup"]
                rise = max(float(np.linalg.norm(b[1]['Head'] - a[1]['Head'])) for a, b in zip(g, g[1:]))
                check(g[2][1]["Head"][2] < 58.0 and g[2][2] > 0.8 and rise <= 6.0,
                      f"{clip} after a throw starts flat (head {g[2][1]['Head'][2] - 44:.0f} in up), his head at most {rise:.1f} in a frame (<= 6)")
    check(max(total) <= 12.0, f"skating in a get-up: {np.mean(total):.1f} in on average, most {max(total):.1f} (<= 12)")
    check(worst[0] <= 6.0, f"get-ups: worst one-frame jump {worst[0]:.1f} in ({worst[1]}; <= 6)")
    print(f"\nWRC47 GATE: {'ALL CHECKS PASSED' if not bad else f'{bad} FAILURE(S)'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
