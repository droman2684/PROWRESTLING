"""WRC45 gate: in and out of the ring the way a man can do it, and ropes that bodies do not pass through.

  paths    boots clear the strand they step over, planted boots stay put, the drop off the apron is free fall
  play     every side, stepping out, sliding out and climbing in: nobody jumps from place to place, and he ends on his feet
  drawn    as posed: hips, head, knees and boots move smoothly, boots on the mat, the apron and the floor, fists on ropes
  tag      the partner waits on the apron, comes in through the ropes while the tired man goes out through them
  contact  men against the ropes, down by them and running into them bend them; no skin beyond a strand
"""
from __future__ import annotations

import math
import sys

import test_wrc35_gate as T
import numpy as np

import main as M
import play3d
import ring_cross as X
from render3d import rope_contact as RC, ring_spec as RS
from render3d.live_rig import get_live_rig
from render3d.ropes import Ropes

SB, px = T.SB, T.PX_PER_IN
check = T.check
BODY = ("Hips", "Head", "LeftLeg", "RightLeg", "LeftFoot", "RightFoot", "LeftHand", "RightHand")


def paths() -> None:
    low, slide, sink = 99.0, 0.0, 0.0
    for inward, stay, mirror in ((False, False, False), (False, True, False), (True, False, False), (True, False, True), (False, True, True)):
        old = None
        for i in range(int(X.STEP_S * 120) + 1):
            d = X.at("step", i / 120, 40.0, inward, stay, mirror)
            for s in "LR":
                n, _s, z = d[s]
                sink = min(sink, z)
                if abs(n) < 5.0:
                    low = min(low, z)
                if old and z < 0.05 and old[s][2] < 0.05:
                    slide = max(slide, math.dist(d[s], old[s]))
            old = d
    check(low > RS.ROPE_HEIGHTS[0] + 1.0, f"step: boots {low:.0f} in up as they pass the ropes")
    check(slide < 0.05 and sink > -0.1, f"step: planted boots slide {slide:.3f} in a frame, sink {sink:.2f}")
    t = np.linspace(X.HOP_OFF + 0.03, X.HOP_LAND - 0.03, 25)
    z = np.array([X.at("hop", float(q))["z"] for q in t])
    g = np.diff(z, 2) / (t[1] - t[0]) ** 2
    check(abs(g.mean() + X.GRAVITY) < 4.0 and np.ptp(g) < 4.0, f"hop: he falls at {-g.mean():.0f} in/s2")


def follow(lg: str, side: str, way: str, ropes=None):
    """Play one crossing; ([bones per frame], [item], [sim x, y], the wrestler, seconds)."""
    sim, sfx, w, v = T.pair(lg)
    nx, ny = X.NORMALS[side]
    r = 104.0 if way != "climb" else 160.0
    w.x, w.y = T.CENTER_X + (nx * r + (20.0 if ny else 0.0)) * px, T.CENTER_Y - (ny * r + (20.0 if nx else 0.0)) * px
    w.outside_ring = way == "climb"
    w.ring_zone = "ringside" if way == "climb" else "ring"
    v.x, v.y = (T.CENTER_X + nx * 40 * px, T.CENTER_Y - ny * 40 * px) if way == "slide" else (T.CENTER_X - nx * 70 * px, T.CENTER_Y + ny * 70 * px)
    rig = get_live_rig(lg)
    for _ in range(30):
        T.step(sim, sfx, (0, 0, False))
    w.ring_mates = sim.wrestlers
    w.toggle_ring_exit_enter(sim.ring, sfx)
    began, out, took = w.rope_cross["way"], [], 0
    ropes = Ropes()
    for f in range(230):
        if w.state == X.STATE:
            took = f + 1
        at_play = (w.x, w.y)
        c, m = X.active(w), None
        SB.feed_ropes(ropes, sim)
        it = next(q for q in T.step(sim, sfx, (0, 0, False)) if q["legend"] == lg)
        c = X.active(w)
        ropes.update(1 / 60)
        RC.collide(ropes, [it])
        m = X.moment(c) if c is not None and c["t"] > 0.0 else None
        out.append((T.bones(rig, it, BODY), it, (w.x, w.y), at_play, m, c and c["side"], ropes.disp.copy(), ropes.disp_z.copy()))
        if w.state != X.STATE and f > took + 25:
            break
    return began, out, w, took / 60.0, rig, ropes


def crossings() -> None:
    for lg, side, way in (("hogan", "left", "step"), ("undertaker", "bottom", "step"), ("vader", "right", "slide"),
                          ("bret", "top", "slide"), ("hogan", "bottom", "climb"), ("vader", "left", "climb"), ("undertaker", "top", "climb")):
        began, fr, w, took, rig, ropes = follow(lg, side, way)
        tag = f"{lg} {side} {way}"
        jump = max(math.dist(f[2], f[3]) for f in fr) / px
        check(began == way and jump < 5.0, f"{tag}: goes that way, {jump:.1f} in a frame at most in play")
        check(w.state != X.STATE and 1.4 < took < 3.8 and w.outside_ring == (way != "climb"), f"{tag}: through in {took:.2f} s, on the right side")
        worst = {n: max(float(np.linalg.norm(b[0][n] - a[0][n])) for a, b in zip(fr, fr[1:])) for n in BODY}
        body = max(worst[n] for n in ("Hips", "Head"))
        limb = max(worst.values())
        check(body < 5.5 and limb < 13.0, f"{tag}: hips and head at most {body:.1f} in a frame, limbs {limb:.1f} " + str({k: round(v, 1) for k, v in worst.items()}))
        off, both, set_off = [], [], next(i for i, f in enumerate(fr) if f[4] is not None)
        for i, (_b, it, _p, _q, m, sd, dy, dz) in enumerate(fr):
            if m is None:
                continue
            V, part = RC.skin(rig, it), RC.points(rig)[3]
            if i < set_off + 16:                       # he steps into it from his own stance: one boot in the air, not both
                both.append(min(abs(float(V[part == k][:, 2].min()) - RS.MAT_H - m[s][2]) for k, s in ((1, "L"), (2, "R"))))
                continue
            for k, s in ((1, "L"), (2, "R")):
                n, _s, z = m[s]
                if (abs(z) < 0.05 or abs(z + 44.0) < 0.05) and abs(m[s + "toe"]) < 1.0:
                    off.append(float(V[part == k][:, 2].min()) - RS.MAT_H - z)
        off = np.array(off)
        check(len(off) > 20 and np.percentile(np.abs(off), 95) < 2.5, f"{tag}: planted soles {off.min():.1f} to {off.max():.1f} in off the ground")
        check(max(both) < 3.0, f"{tag}: setting off, the boot he stands on is at most {max(both):.1f} in off the ground")


def grips() -> None:
    _w, fr, w, _t, rig, ropes = follow("hogan", "left", "step")
    near = []
    for _b, it, _p, _q, m, sd, dy, dz in fr:
        if m is None or "L" not in m["hands"] or m["hands"]["L"][0] < 1.0:
            continue
        ropes.disp[:], ropes.disp_z[:] = dy, dz
        k = {"bottom": 0, "right": 1, "top": 2, "left": 3}[sd]
        P = ropes.strand_points(k, 2)
        Mx, f = RC._place(it)
        p = lambda n: Mx @ (it["skin"][rig.idx[n]] @ (rig.A @ rig.rest[rig.idx[n]])[:, 3])[:3] + f
        h, e = p("LeftHand"), p("LeftForeArm")
        fist = h + (h - e) / np.linalg.norm(h - e) * 3.4
        t = np.linspace(0, 1, 1500)
        Q = np.stack([np.interp(t, np.linspace(0, 1, len(P)), P[:, a]) for a in range(3)], 1)
        near.append(float(np.linalg.norm(Q - fist, axis=1).min()))
    check(len(near) > 40 and np.median(near) < 2.5, f"his left fist is {np.median(near):.1f} in from the top rope (median of {len(near)} frames)")


def tag() -> None:
    for team in (0, 1):
        sim, sfx = play3d.make_match("hogan", "bret", 5, headless=True, mode="tag")
        sim.p2_is_human = True
        for w in sim.wrestlers:
            w.control = "P2"
        a = next(w for w in sim.wrestlers if w.team_id == team and w.is_legal)
        b = next(w for w in sim.wrestlers if w.team_id == team and not w.is_legal)
        foe = next(w for w in sim.wrestlers if w.team_id != team and w.is_legal)
        foe.x, foe.y = T.CENTER_X, T.CENTER_Y
        a.x, a.y = M.TAG_CORNER_IN[team]
        for _ in range(20):
            T.step(sim, sfx, (0, 0, False))
        out = abs(b.x - T.CENTER_X) / px - X.RING_HALF
        check(out > 8.0, f"team {team}: the partner waits {out:.0f} in outside the ropes with a man by them")
        ok = M.execute_tag(a, b, "1P_CPU", sim.match, sfx, sim.crowd_fx, sim.callouts)
        last, most, near = {}, 0.0, 99.0
        for _ in range(230):
            for it in T.step(sim, sfx, (0, 0, False)):
                if it["legend"] in (a.roster_id, b.roster_id):
                    h = T.bones(get_live_rig(it["legend"]), it, ("Hips",))["Hips"]
                    if it["legend"] in last:
                        most = max(most, float(np.linalg.norm(h - last[it["legend"]])))
                    last[it["legend"]] = h
            near = min(near, float(np.linalg.norm(last[a.roster_id][:2] - last[b.roster_id][:2])))
        ends = [abs(last[w.roster_id][0]) - X.RING_HALF for w in (a, b)]
        check(ok and most < 4.0, f"team {team}: hips move {most:.1f} in a frame at most through the tag")
        check(ends[0] > 4.0 and ends[1] < -8.0 and near > 16.0, f"team {team}: one ends {ends[0]:.0f} in outside, one {-ends[1]:.0f} in inside, never closer than {near:.0f} in")


def contact() -> None:
    def set_walk(w):
        w.x = T.CENTER_X + 90 * px

    def set_down(w):
        w.x = T.CENTER_X + 108 * px
        w.start_state("down")

    def set_run(w):
        w.x = T.CENTER_X + 20 * px
        w.start_state("rope_run")
        w.vx, w.vy = 420.0, 0.0
    for name, setup, stick in (("walks into them", set_walk, (1.0, 0, False)), ("gets up by them", set_down, (0, 0, False)), ("runs into them", set_run, (0, 0, False))):
        for lg in ("vader", "bret"):
            sim, sfx, w, v = T.pair(lg)
            v.x = T.CENTER_X - 80 * px
            for _ in range(10):
                T.step(sim, sfx, (0, 0, False))
            w.y = T.CENTER_Y
            w.set_facing_angle(0.0)
            setup(w)
            rig, ropes, past, bend, late = get_live_rig(lg), Ropes(), 0.0, 0.0, 0
            for f in range(100):
                SB.feed_ropes(ropes, sim)
                it = next(q for q in T.step(sim, sfx, stick) if q["legend"] == lg)
                ropes.update(1 / 60)
                RC.collide(ropes, [it])
                if f < 6:
                    continue
                bend = max(bend, float(np.abs(ropes.disp).max()))
                V = RC.skin(rig, it)
                al, d = RC._along(1, V)
                through = 0.0
                for k in range(3):
                    P = ropes.strand_points(1, k)
                    m = (al > 0.03) & (al < 0.97) & (np.abs(V[:, 2] - np.interp(al, ropes._t, P[:, 2])) < 1.5)
                    if m.any():
                        through = max(through, float((d[m] - np.interp(al[m], ropes._t, ropes.disp[1, k])).max()))
                past, late = max(past, through), late + (through > 1.0)
            # (falling or running into them he can be a little past what they give for a frame or two, till he is held)
            check(late <= 3 and past < 4.0 and 1.0 < bend <= 24.0, f"{lg} {name}: skin {past:.1f} in past a strand, over 1 in for {late} frames, bent {bend:.1f} in")


PARTS = {"paths": paths, "crossings": crossings, "grips": grips, "tag": tag, "contact": contact}
if __name__ == "__main__":
    for n in sys.argv[1:] or PARTS:
        print(n)
        PARTS[n]()
    print("WRC45 GATE: " + (f"{len(T.FAILS)} FAILURE(S)" if T.FAILS else "ALL CHECKS PASSED"))
    sys.exit(1 if T.FAILS else 0)
