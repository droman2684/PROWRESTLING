"""WRC33 gate: the cage escape, the climb, and three moves with their own animation.

  escape   over the rail and down the outside to the floor wins; off when the rule is off; nobody can
           pull him back once he is over; Y climbs with a man down beside him when the stick says so
  climb    every hand is on a bar while it holds, fingers closed
  moves    Superplex, Full Nelson Slam and Hair-Pull Mat Slam are their own, reachable and in contact
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["FPSPW_FEEL"] = "CLASSIC"
ROOT = Path(__file__).resolve().parents[1]
for p in ("src", "tools"):
    sys.path.insert(0, str(ROOT / p))

import numpy as np  # noqa: E402

FAILS: list = []


def check(ok, msg) -> None:
    print(f"  {'PASS' if ok else 'FAIL'} {msg}")
    if not ok:
        FAILS.append(msg)


def _match(mode="cage", p1="bret", p2="hbk", seed=5):
    import play3d
    sim, sfx = play3d.make_match(p1, p2, seed, headless=True, mode=mode)
    a, b = sim.wrestlers[:2]
    a.control, b.control = "P1", "P2"
    return sim, sfx, a, b


def _tick(sim, sfx, m=(0.0, 0.0)):
    sim.step_fixed_tick(sim.clock.tick + 1, (m[0], m[1], False), (0.0, 0.0, False), sfx)
    sim.clock.tick += 1


def _keep_down(b, x=640, y=360):
    b.x, b.y = x, y
    if b.state != "down":
        b.start_state("down")
    b.down_duration, b.state_time = 60.0, 0.5


def _climb(wall, rule=True, near=False, stop_out=False, each=None):
    sim, sfx, a, b = _match()
    sim.rules.win_cage_escape = rule
    push = {"left": (-1, 0), "right": (1, 0), "back": (0, -1), "front": (0, 1)}[wall]
    a.x, a.y = 640 + push[0] * 312, 360 + push[1] * 312
    spot = (a.x - push[0] * 40, a.y - push[1] * 40) if near else (640, 360)
    seen_out = 0
    for f in range(60 * 14):
        if not sim.match.is_victory:
            _keep_down(b, *spot)
        if f % 9 == 0:
            sim.push_edge("P1", "Y", *push)
        _tick(sim, sfx)
        seen_out += getattr(a, "cage_out_t", 0.0) > 0.0
        if each is not None:
            each(sim, a, f)
        if sim.match.is_victory or (stop_out and seen_out > 10):
            break
    return sim, sfx, a, b, seen_out


def escape() -> None:
    from cage_escape import OUT_S
    for wall in ("left", "right", "back", "front"):
        sim, _, a, _, out = _climb(wall)
        far = max(abs(a.x - 640), abs(a.y - 360)) / 2.75
        check(sim.match.is_victory and sim.telemetry.finish_reason == "cage_escape" and sim.match.winner is a,
              f"{wall} wall: over the top wins")
        check(a.outside_ring and far > 140.0 and abs(out / 60.0 - OUT_S) < 0.15,
              f"   ... on the floor outside ({far:.0f} in from the middle), {out / 60.0:.1f} s down")
    sim, _, a, _, _ = _climb("left", rule=False)
    check(not sim.match.is_victory, "with CAGE ESCAPE off, nobody wins by climbing")
    sim, _, a, _, _ = _climb("left", near=True)
    check(sim.telemetry.finish_reason == "cage_escape", "Y toward the wall climbs with a man down beside him")
    sim, sfx, a, b, _ = _climb("left", stop_out=True)
    b.x, b.y = a.x + 50, a.y
    b.start_state("idle")
    for _ in range(4):
        sim.push_edge("P2", "X", -1, 0)
        _tick(sim, sfx)
    check(a.state == "cage_top" and a.cage_out_t > 0.0, "once he is over the rail he cannot be pulled back")


def climb() -> None:
    from render3d import cage_climb as CC, sim_bridge as SB
    from render3d.camera import CameraDirector
    from render3d.live_rig import get_live_rig
    SB._LIVE_FW.clear()
    d = CameraDirector(aspect=16 / 9)
    st = {"off": [], "fist": [], "last": None, "hip": [], "in": 0, "n": 0}
    rig = get_live_rig("bret")

    def each(sim, a, f):
        if f == 0:
            d.snap(SB.focus_points(sim))
        cam = d.update(1 / 60, SB.focus_points(sim), sim)
        SB.scene(sim, cam)
        it = {i["legend"]: i for i in SB.take_live()}.get("bret")
        if it is None or str(a.state) not in CC.STATES:
            st["last"] = None
            return
        from render3d import footwork as FW
        M = np.eye(4)
        M[:3, :3] = FW._rot(float(it["facing"]))
        M[:3, 3] = it["foot"]
        hip = np.asarray(rig.bone_world("Hips", it["skin"], M), float)
        if st["last"] is not None:
            st["hip"].append(float(np.linalg.norm(hip - st["last"])))
        st["last"] = hip
        # is he in the picture?
        az, el = math.radians(cam.azimuth_deg), math.radians(cam.elevation_deg)
        v = hip - np.asarray(cam.target, float)
        up = (-v[0] * math.cos(az) - v[1] * math.sin(az)) * math.sin(el) + v[2] * math.cos(el)
        st["n"] += 1
        st["in"] += abs(up) < cam.half_height * 0.92
        if a.state == "cage_climb" and a.state_time > 0.35:
            hs = [np.asarray(rig.bone_world(b, it["skin"], M), float) for b in ("LeftHand", "RightHand")]
            st["off"].append(min(abs(abs(h[0]) - CC.WALL) for h in hs))
            st["fist"].append(min(it["fist"]))

    _climb("left", each=each)
    check(len(st["off"]) > 15 and max(st["off"]) <= 4.5, f"a hand is on the bars all the way up (worst {max(st['off']):.1f} in off)")
    check(min(st["fist"]) >= 0.6, f"fingers closed on them ({min(st['fist']):.2f})")
    check(max(st["hip"]) <= 9.0, f"no jump on the way up, over and down (hips {max(st['hip']):.1f} in a frame at most)")
    check(st["in"] >= 0.97 * st["n"], f"the camera keeps him in the picture ({st['in']}/{st['n']} frames)")


def moves() -> None:
    import prototype as PR
    from render3d import grapple_library as GL
    from render3d.live_rig import get_live_rig
    want = {"SUPERPLEX": ("superplex", ("facelock",)), "FULL NELSON SLAM": ("full_nelson_slam", ("full_nelson",)),
            "HAIR-PULL MAT SLAM": ("hair_pull_mat_slam", ("hair",))}
    ra, rv = get_live_rig("bret"), get_live_rig("hbk")
    for name, (gid, grips) in want.items():
        check(GL.match_grapple_id(name) == gid and name in PR.ALLOWED, f"{name}: its own animation, and in play")
        g, memo, errs = GL.get_grapple(gid), {}, []
        for i in range(0, 101):
            q = GL.evaluate_grapple_pair(g, i / 100.0, ra, rv, (0.0, 0.0, 44.0, 0.0), 44.0, grip_state=memo)
            if q["grip_name"] in grips and q["grip_w"] > 0.97 and q["debug_hands"]:
                errs.append(max(h["ik_err_in"] for h in q["debug_hands"].values()))
        check(len(errs) >= 10 and float(np.percentile(errs, 90)) <= 3.0,
              f"   hands on him while he holds ({float(np.percentile(errs, 90)):.1f} in off, {len(errs)} steps)")
    tables = [m for t in PR.ARCHETYPE_GRAPPLE_TABLE.values() for row in t.values() for m in row]
    check("FULL NELSON SLAM" in tables and "HAIR-PULL MAT SLAM" in tables, "both are in the lock-up tables")
    for ax, ay in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        sim, sfx, a, b = _match("singles")
        b.x, b.y = 640 + ax * 306, 360 + ay * 306
        a.x, a.y = b.x - ax * 70, b.y - ay * 70
        b.damage = 60.0
        b.start_state("corner_stun")
        b.corner_stun_timer = 2.4
        name, dmg = "", b.damage
        for f in range(300):
            if f == 6:
                sim.push_edge("P1", "X", 0, 0)
            _tick(sim, sfx)
            it = next((i for i in sim.match.interactions if not i.done), None)
            name = name or str(getattr(it, "move_name", "") or "")
        inside = abs(b.x - 640) < 330 and abs(b.y - 360) < 330 and not b.outside_ring
        check(name == "SUPERPLEX" and b.damage > dmg and inside, f"corner ({ax}, {ay}): X on a worn man is the Superplex; he lands in the ring")

    done = 0
    for seed in range(4):
        sim, sfx, a, b = _match("singles", seed=seed)
        a.control = "CPU"
        b.x, b.y, a.x, a.y = 946.0, 666.0, 800.0, 520.0
        b.damage = 60.0
        b.start_state("corner_stun")
        b.corner_stun_timer = 2.4
        for _ in range(200):
            _tick(sim, sfx)
            if any(str(i.move_name) == "SUPERPLEX" for i in sim.match.interactions):
                done += 1
                break
    check(done >= 3, f"the CPU goes for it too ({done}/4)")
    check("FULL NELSON SLAM" in PR.GROGGY_MOVES["powerhouse"], "a powerhouse throws a dazed man with the Full Nelson Slam")


def main() -> int:
    import match_harness
    match_harness.setup()
    print("[gate] escape")
    escape()
    print("[gate] climb")
    climb()
    print("[gate] moves")
    moves()
    print(f"\nWRC33 GATE: {'ALL PASSED' if not FAILS else f'{len(FAILS)} FAILED'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
