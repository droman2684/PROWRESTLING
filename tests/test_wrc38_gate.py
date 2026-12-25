"""WRC38 gate: the referee moves like a man (render3d.ref_body).

  match    a CPU match: he doesn't shuffle, nothing is thrown about, his boots don't skate
  scenes   what the sim reports is drawn: the break, the warning, the count-out, knocked down and up again
  count    he is on his knees with his hand on the mat when the count goes up
  winner   he stands beside the winner, clear of the loser, and holds his wrist
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import test_wrc35_gate as W
from test_wrc35_gate import CAM, CENTER_X, CENTER_Y, FW, SB, play3d

BAD = []
NAMES = ("Hips", "Head", "LeftHand", "RightHand", "LeftFoot", "RightFoot")


def check(ok, what):
    print(("  PASS " if ok else "  FAIL ") + what)
    if not ok:
        BAD.append(what)


def draw(sim):
    """-> (joint places, his body) of the drawn referee."""
    SB.scene(sim, CAM)
    it = next((i for i in SB.take_live() if i["legend"] == "referee"), None)
    M = np.eye(4)
    M[:3, :3], M[:3, 3] = FW._rot(it["facing"]), it["foot"]
    rig = SB._live_rig("referee")
    return np.array([rig.bone_world(n, it["skin"], M) for n in NAMES]), SB._REF_BODY


def tick(sim, sfx):
    sim.step_fixed_tick(sim.clock.tick + 1, (0, 0, False), (0, 0, False), sfx)
    sim.clock.tick += 1


def match(seed):
    """One CPU match, 40 s: (jolts, changes between standing and going a minute, boot skate while standing)."""
    sim, sfx = play3d.make_match("hogan", "undertaker", seed, headless=True, mode="singles", cpu_only=True)
    for w in sim.wrestlers:
        w.control = "CPU"
    prev = vel = None
    jolt, skate, sets, was, n = [], [], 0, None, 2400
    for _ in range(n):
        tick(sim, sfx)
        P, b = draw(sim)
        go = b.state in ("walk", "run")
        if prev is not None:
            v = P - prev
            if vel is not None and b.state not in ("fall", "down"):
                jolt.append(float(np.linalg.norm(v - vel, axis=1).max()))
            low = min((4, 5), key=lambda i: P[i][2])
            if b.state == "ref:stand" and b.state_time > 0.5:
                skate.append(float(np.linalg.norm(v[low][:2])))
            vel = v
        sets += was is not None and go and not was
        prev, was = P, go
    return jolt, sets * 3600.0 / n, skate


def pin_and_win(seed):
    """A CPU match to its end: (hand height and state at each count, winner scene readings)."""
    sim, sfx = play3d.make_match("hogan", "bret", seed, headless=True, mode="singles", cpu_only=True)
    for w in sim.wrestlers:
        w.control = "CPU"
    counts, n0, won, end = [], 0, 0, []
    for _ in range(60 * 480):
        tick(sim, sfx)
        a = sim.match.active_pin_or_sub()
        pin = a is not None and a.kind == "pin"
        if not pin and not sim.match.is_victory:
            n0 = 0
            continue
        P, b = draw(sim)
        n = int(a.pin_count) if pin else 0
        if pin and n > n0:
            counts.append((b.state, float(P[3][2] - b.floor)))
        n0 = n
        if sim.match.is_victory:
            won += 1
            if won > 200:
                w = sim.match.winner
                st = SB._LIVE_FW[id(w)]
                hand = P[3 if b.win_side == "R" else 2]
                grip = float(np.linalg.norm(hand - st.last_hands_world[b.win_hand]))
                off = float(np.hypot(*(np.array(SB.to_inches(w.x, w.y)[:2]) - b.p)))
                end.append((b.state, grip, off))
            if won > 260:
                break
    return counts, end


def hold(seed):
    """The first long hold in the matches from this seed on (WRC47: one may have none)."""
    out = []
    for sd in range(seed, seed + 6):
        out = _hold(sd)
        if len(out) > 150:
            break
    return out


def _hold(seed):
    """A CPU match to its first long hold: (his state, how far he is from the nearer man, how far he moved) a tick."""
    sim, sfx = play3d.make_match("bret", "hogan", seed, headless=True, mode="singles", cpu_only=True)
    for w in sim.wrestlers:
        w.control = "CPU"
    out, was = [], None
    for _ in range(60 * 200):
        tick(sim, sfx)
        a = sim.match.active_pin_or_sub()
        if a is None or a.kind != "submission":
            if len(out) > 150:
                break
            out, was = [], None
            continue
        _, b = draw(sim)
        men = min(float(np.hypot(*(np.array(SB.to_inches(w.x, w.y)[:2]) - b.p))) for w in sim.wrestlers)
        out.append((b.state, men, 0.0 if was is None else float(np.linalg.norm(b.p - was))))
        was = b.p.copy()
    return out


def scenes():
    def setup():
        sim, sfx, w, v = W.pair("hogan")
        for _ in range(150):
            w.x, w.y, v.x, v.y = CENTER_X - 60, CENTER_Y + 90, CENTER_X + 60, CENTER_Y + 90
            tick(sim, sfx)
            draw(sim)
        return sim, sfx

    def play(kind, n):
        sim, sfx = setup()
        out = []
        for f in range(n):
            if f == 5:
                {"break": sim.ref.trigger_rope_break, "warn": lambda: sim.ref.dq_warnings.update({1: 1}),
                 "down": lambda: sim.ref.trigger_bump(1.0)}.get(kind, lambda: None)()
            tick(sim, sfx)
            if kind == "out" and f >= 5:
                sim.match.ringout_count = 1 + (f - 5) // 50
            P, b = draw(sim)
            out.append((b.state, P - np.array((0.0, 0.0, b.floor))))
        return out
    a = play("break", 60)
    wide = max(float(np.linalg.norm(P[2][:2] - P[3][:2])) for s, P in a if s == "ref:break")
    check(wide > 48.0, f"rope break: his arms go {wide:.0f} in apart (> 48)")
    a = play("warn", 80)
    reach = max(float(np.linalg.norm(P[3][:2] - P[0][:2])) for s, P in a if s == "ref:warn")
    check(reach > 24.0 and a[-1][0] == "ref:stand", f"warning: a hand {reach:.0f} in out in front (> 24), then he stands again")
    a = play("out", 110)
    top = [max(float(P[3][2]) for s, P in a[5 + 50 * i:55 + 50 * i]) for i in range(2)]
    dip = min(float(P[3][2]) for s, P in a[45:56])
    check(min(top) > 70.0 and dip < min(top) - 8.0, f"count-out: the arm goes up on each count ({top[0]:.0f} and {top[1]:.0f} in, {dip:.0f} between)")
    a = play("down", 230)
    head = [float(P[1][2]) for _, P in a]
    check(min(head[60:110]) < 14.0 and head[-1] > 58.0, f"knocked down: his head at {min(head[60:110]):.0f} in, then up at {head[-1]:.0f}")


def main() -> int:
    with ProcessPoolExecutor(5) as ex:
        m = [ex.submit(match, s) for s in (300, 301)]
        p = [ex.submit(pin_and_win, s) for s in (501, 503)]
        h = ex.submit(hold, 525)                                  # WRC49: a match with a long hold in it (holds are shorter: men get up nearer the ropes)
        scenes()
        m, p, h = [x.result() for x in m], [x.result() for x in p], h.result()
    jolt = np.concatenate([x[0] for x in m])
    check(np.percentile(jolt, 99) < 6.0, f"match: jolts {np.percentile(jolt, 99):.1f} in/frame2, p99 (< 6; it was 18)")
    check(jolt.max() < 16.0, f"match: the worst is {jolt.max():.1f} (< 16; it was 39)")
    sets = max(x[1] for x in m)
    check(sets <= 28, f"match: he sets off {sets:.0f} times a minute (<= 28; it was over 60)")
    skate = np.concatenate([x[2] for x in m])
    check(np.percentile(skate, 99) < 0.6, f"standing: the boot on the mat moves {np.percentile(skate, 99):.2f} in in a frame, p99 (< 0.6)")
    counts = [c for x in p for c in x[0]]
    good = [c for c in counts if c[0] == "ref:count" and c[1] < 9.5]
    check(len(counts) >= 8 and len(good) == len(counts), f"count: on his knees, fingers on the mat (the wrist under 9.5 in; it was 15), on {len(good)} of {len(counts)} counts"
          + ("" if len(good) == len(counts) else f" {[c for c in counts if c not in good][:4]}"))
    down = [(x, y) for x, y in zip(h, h[1:]) if x[0] == y[0] == "ref:check"]
    far, slid = max([y[1] for _, y in down] or [999.0]), max([y[2] for _, y in down] or [999.0])
    check(len(down) > 60 and far < 60.0 and slid < 0.05,
          f"hold: he checks for {len(down)} ticks, never over {far:.0f} in from the men (< 60), and slides {slid:.2f} in a tick (< 0.05)")
    for x in p:
        end = x[1]
        ok = end and all(e[0] == "ref:winner" for e in end)
        check(ok and np.median([e[1] for e in end]) < 7.0 and 15.0 < np.median([e[2] for e in end]) < 40.0,
              f"winner: he stands {np.median([e[2] for e in end]):.0f} in off, his hand {np.median([e[1] for e in end]):.1f} in from the winner's (< 7)"
              if end else "winner: the match has one")
    print(f"WRC38 GATE: {'ALL CHECKS PASSED' if not BAD else f'{len(BAD)} FAILURE(S)'}")
    return 1 if BAD else 0


if __name__ == "__main__":
    sys.exit(main())
