"""WRC36 gate: a run is a run, the whole body (render3d.run_gait).

  strides   across the ring: a man's step length and rate, both boots off the mat between steps, the knee that
            drives and the leg that pushes, the planted boot stays put, hips rise and fall
  body      arms swing against the legs, shoulders against the hips, he leans into it, his head stays level
  joins     setting off, into the ropes, off them, steering and stopping: nothing is thrown about
  ropes     he turns, and leans his back into them
  through   a clothesline or a spear is thrown in stride, not on a pair of skates
  held      a runner who cannot move stands on both boots
  match     CPU matches: running frames are smooth and no boot goes through the mat
"""
from __future__ import annotations

import math
import random
import sys

import numpy as np

import test_wrc35_gate as W
import joint_audit as JA
from test_wrc35_gate import CAM, CENTER_X, CENTER_Y, FW, PX_PER_IN, SB, bones, get_live_rig, pair, play3d, step

FAILS: list[str] = []
LEG = tuple(s + n for s in ("Left", "Right") for n in ("UpLeg", "Leg", "Foot", "ToeBase"))
ALL = LEG + ("Hips", "Head", "LeftArm", "RightArm", "LeftHand", "RightHand")
JOLT = ("Hips", "Head", "LeftLeg", "RightLeg", "LeftFoot", "RightFoot", "LeftHand", "RightHand")


def check(ok: bool, msg: str) -> None:
    print(("  PASS " if ok else "  FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


def off(w, a: float) -> None:
    w.rope_vec, w.rope_dir = (math.cos(a), math.sin(a)), 1.0 if math.cos(a) >= 0 else -1.0
    w.set_facing_angle(a)
    w.start_state("rope_run")


def frames(lg: str, a: float, n: int, stick=(0.0, 0.0)):
    """n drawn frames of a man set off running from a stand, the other man behind him, out of the way."""
    rig = get_live_rig(lg)
    sim, sfx, w, v = pair(lg)
    c, s = math.cos(a), math.sin(a)
    w.x, w.y = CENTER_X - 50 * PX_PER_IN * c, CENTER_Y - 40 * PX_PER_IN * s
    w.set_facing_angle(a)

    def park():
        v.x, v.y = CENTER_X + (-85 * c + 55 * s) * PX_PER_IN, CENTER_Y - 45 * PX_PER_IN * (s if abs(s) > 0.5 else 1.0)
    for _ in range(20):
        park()
        step(sim, sfx, (0, 0, False))
    off(w, a)
    for f in range(n):
        park()
        it = next((i for i in step(sim, sfx, (*(stick(f) if callable(stick) else stick), False)) if i["legend"] == lg), None)
        if it is not None:
            yield f, w, SB._LIVE_FW[id(w)], it, bones(rig, it, ALL), sim


def strides(lg: str) -> None:
    rows, hold, prev = [], [], None
    for f, w, st, it, P, _sim in frames(lg, 0.0, 130):
        if w.state not in ("rope_run", "rope_rebound") or math.hypot(*st.vel) < 130.0 or st.mode != "run" \
                or w.state_time < 0.25:                               # (the joins are judged below)
            prev = None
            continue
        Rt, z = FW._rot(it["facing"]).T, it["foot"][2]
        L = {n: Rt @ (P[n] - it["foot"]) for n in P}
        th, kn = [], []
        for s in ("Left", "Right"):
            t, sh = L[s + "Leg"] - L[s + "UpLeg"], L[s + "Foot"] - L[s + "Leg"]
            th.append(math.degrees(math.atan2(t[1], -t[2])))
            kn.append(math.degrees(math.acos(np.clip(t @ sh / np.linalg.norm(t) / np.linalg.norm(sh), -1, 1))))
            pin = st.r_leg[s[0]]["pin"] is not None
            if prev is not None and pin and prev[1][s]:
                hold.append(float(np.hypot(*(P[s + "ToeBase"] - prev[0][s + "ToeBase"])[:2])))
        pins = {s: st.r_leg[s[0]]["pin"] is not None for s in ("Left", "Right")}
        prev = (P, pins)
        hips, sho = L["RightUpLeg"] - L["LeftUpLeg"], L["RightArm"] - L["LeftArm"]
        rows.append(dict(th=th, kn=kn, z=L["Hips"][2], air=not any(pins.values()), spd=math.hypot(*st.vel), f=f,
                         low=min(L["LeftToeBase"][2], L["RightToeBase"][2]), foot=L["LeftFoot"][1] - L["RightFoot"][1],
                         hand=L["LeftHand"][1] - L["RightHand"][1], hip=math.degrees(math.atan2(hips[1], hips[0])),
                         sho=math.degrees(math.atan2(sho[1], sho[0])), head=L["Head"], lean=L["Head"][1] - L["Hips"][1],
                         plant=[s for s in pins if pins[s]]))
    n = len(rows)
    check(n > 60, f"{lg}: {n} running frames")
    if n <= 60:
        return
    # one unbroken stretch at a time: steps are counted landing to landing
    lands = [r["f"] for q, r in zip(rows, rows[1:]) if r["f"] == q["f"] + 1 and set(r["plant"]) - set(q["plant"])]
    gaps = [b - a for a, b in zip(lands, lands[1:]) if b - a < 40]
    rate = 60.0 / float(np.mean(gaps))
    long = float(np.median([r["spd"] for r in rows])) / rate
    leg = get_live_rig(lg)._run_body["full"]
    check(2.2 <= rate <= 3.4 and 1.35 <= long / leg <= 1.95, f"{lg}: {rate:.1f} steps/s of {long:.0f} in, {long / leg:.2f} of his leg (2.2-3.4, 1.35-1.95; the old run 4.0 of 40 in)")
    air = 100.0 * sum(r["air"] for r in rows) / n
    check(25.0 <= air <= 55.0, f"{lg}: off the mat {air:.0f} % of the time (25-55)")
    T, K = np.array([r["th"] for r in rows]), np.array([r["kn"] for r in rows])
    check(T.max(0).min() >= 36.0 and T.min(0).max() <= -12.0, f"{lg}: thigh drives {T.max(0).min():.0f} deg forward and pushes {-T.min(0).max():.0f} back (>= 36, >= 12)")
    check(K.min() <= 22.0 and 78.0 <= K.max() <= 118.0, f"{lg}: knee {K.min():.0f}-{K.max():.0f} deg (opens to <= 22, folds to 78-118)")
    bob = float(np.ptp([r["z"] for r in rows]))
    check(1.2 <= bob <= 4.5, f"{lg}: hips rise and fall {bob:.1f} in (1.2-4.5)")
    check(np.percentile(hold, 95) <= 0.5, f"{lg}: planted boot moves {np.percentile(hold, 95):.2f} in a frame (p95 <= 0.5)")
    low = min(r["low"] for r in rows)
    check(low >= 1.0, f"{lg}: the ball of the foot never under the mat ({low:.1f} in up, >= 1.0)")
    a, b, c, d = (np.array([r[k] for r in rows]) for k in ("foot", "hand", "hip", "sho"))
    ca, cs = float(np.corrcoef(a, b)[0, 1]), float(np.corrcoef(c, d)[0, 1])
    check(ca <= -0.8 and np.ptp(b) >= 24.0, f"{lg}: hands go against the feet ({ca:.2f} <= -0.8) over {np.ptp(b):.0f} in (>= 24)")
    check(cs <= -0.5 and np.ptp(d) >= 12.0, f"{lg}: shoulders turn against the hips ({cs:.2f} <= -0.5) by {np.ptp(d):.0f} deg (>= 12)")
    lean, H = float(np.mean([r["lean"] for r in rows])), np.array([r["head"] for r in rows])
    check(5.0 <= lean <= 18.0 and np.ptp(H[:, 0]) <= 5.0, f"{lg}: head {lean:.0f} in ahead of the hips (5-18), sways {np.ptp(H[:, 0]):.1f} in (<= 5)")


def shocks(track) -> dict:
    """{bone: in/frame^2 of every running or joining frame}"""
    prev = vel = None
    acc = {b: [] for b in JOLT}
    for P in track:
        if P is None:
            prev = vel = None
            continue
        if prev is not None:
            now = {b: P[b] - prev[b] for b in JOLT}
            if vel is not None:
                for b in JOLT:
                    acc[b].append(float(np.linalg.norm(now[b] - vel[b])))
            vel = now
        prev = P
    return acc


def joins(lg: str) -> None:
    rng, acc = random.Random(5), {b: [] for b in JOLT}
    for k in range(6):
        a, turn, stop = rng.uniform(0, 2 * math.pi), rng.uniform(-1.6, 1.6), rng.choice((None, 25, 60, 130))
        track = []
        for f, w, st, it, P, _sim in frames(lg, a, 180, (lambda f: (math.cos(a + turn), math.sin(a + turn))) if k % 2 else (0.0, 0.0)):
            if f == stop and w.state in ("rope_run", "rope_rebound"):
                w.start_state("idle")
            track.append(P)
        for b, v in shocks(track).items():
            acc[b] += v
    p = {b: float(np.percentile(v, 99)) for b, v in acc.items()}
    big = {b: max(v) for b, v in acc.items()}
    print("       p99 " + ", ".join(f"{b} {p[b]:.1f}" for b in JOLT) + " | most " + ", ".join(f"{b} {big[b]:.0f}" for b in JOLT))
    check(p["Hips"] <= 3.6 and p["Head"] <= 4.2, f"{lg}: hips {p['Hips']:.1f}, head {p['Head']:.1f} in/frame^2 (p99 <= 3.6, 4.2: the game starts and stops him at once, 2.7-3.4; the old run 3.3, 4.3)")
    legs = max(p[b] for b in JOLT[2:6])
    check(legs <= 6.5, f"{lg}: knees and boots {legs:.1f} in/frame^2 (p99 <= 6.5; the old run 7.0-8.1)")


def ropes(lg: str) -> None:
    lean, turned = 0.0, 0.0
    for f, w, st, it, P, _sim in frames(lg, 0.0, 130):
        if w.state == "rope_brace":                               # running to the right: the ropes are at +x
            back = abs(math.degrees(FW._wrap(it["facing"] - math.pi)))
            if back < 40.0:
                lean, turned = max(lean, float(P["Head"][0] - P["Hips"][0])), 1.0
        elif w.state == "rope_rebound":
            break
    check(turned and lean >= 5.0, f"{lg}: his back goes into the ropes, head {lean:.0f} in past the hips (>= 5)")


class _Quiet:
    def __getattr__(self, _n):
        return lambda *a, **k: None


def through(lg: str, btn: str, name: str) -> None:
    prev, skate, alt, twist, ref = None, [], set(), 0.0, JA.Ref(get_live_rig(lg))
    for f, w, st, it, P, sim in frames(lg, 0.0, 44):
        if f == 14:
            sim.handle_action(w, btn, 1.0, 0.0, _Quiet())
        if w.state == "punch" and prev is not None and math.hypot(*st.vel) > 100.0:
            now = {s for s in ("Left", "Right") if st.r_leg[s[0]]["pin"] is not None}
            alt |= now
            twist = max(twist, max(v for k, v in JA.measure(it["skin"], ref).items() if "spine_twist" in k))
            skate += [float(np.hypot(*(P[s + "ToeBase"] - prev[0][s + "ToeBase"])[:2])) for s in now & prev[1]]
            prev = (P, now)
        else:
            prev = (P, set())
    med = float(np.median(skate)) if skate else 99.0
    check(len(alt) == 2 and med <= 0.5, f"{lg}: {name} in stride, a boot on the mat moves {med:.2f} in a frame (<= 0.5; it slid 2.5)")
    check(twist <= JA.LIMITS["spine_twist"], f"{lg}: {name}, the waist twists {twist:.0f} deg (<= {JA.LIMITS['spine_twist']:.0f})")


def held(lg: str) -> None:
    rig = get_live_rig(lg)
    sim, sfx, w, v = pair(lg)
    w.x, w.y, v.x, v.y = CENTER_X, CENTER_Y, CENTER_X - 85 * PX_PER_IN, CENTER_Y - 45 * PX_PER_IN
    step(sim, sfx, (0, 0, False))
    off(w, 0.0)
    for _ in range(60):
        w.x, w.y, w.state = CENTER_X, CENTER_Y, "rope_run"
        it = next(i for i in step(sim, sfx, (0, 0, False)) if i["legend"] == lg)
        w.x, w.y = CENTER_X, CENTER_Y
    P = bones(rig, it, LEG)
    gap = abs(float(P["LeftToeBase"][2] - P["RightToeBase"][2]))
    check(gap <= 1.0, f"{lg}: a runner held where he is has both boots down ({gap:.1f} in apart, <= 1.0; pace {math.hypot(*SB._LIVE_FW[id(w)].vel):.0f})")


def _match(a: str, b: str, seed: int) -> tuple:
    sim, sfx = play3d.make_match(a, b, seed, headless=True, mode="singles", cpu_only=True)
    prev: dict = {}
    n = big = under = 0
    for _ in range(60 * 60):
        for it in step(sim, sfx, (0, 0, False)):
            w = next((w for w in sim.wrestlers if w.roster_id == it["legend"]), None)
            st = SB._LIVE_FW.get(id(w)) if w is not None else None
            if st is None:
                continue
            P, p, vel = bones(get_live_rig(it["legend"]), it, JOLT), prev.get(it["legend"]), None
            if p:
                vel = {k: P[k] - p[0][k] for k in P}
                if st.mode == "run" and p[1]:
                    n += 1
                    big += sum(float(np.linalg.norm(vel[k] - p[1][k])) > 8.0 for k in JOLT)
                    under += min(P["LeftFoot"][2], P["RightFoot"][2]) - it["foot"][2] < 4.0
            prev[it["legend"]] = (P, vel)
    return n, big, under


def match(a: str, b: str, seed: int) -> None:
    """Matches from this seed on until there is enough running to judge (WRC47: one may hold hardly any)."""
    n = big = under = 0
    for sd in range(seed, seed + 16):
        more = _match(a, b, sd)
        n, big, under = n + more[0], big + more[1], under + more[2]
        if n > 300:                                    # (one bad frame in 11 decided it at 60)
            break
    check(n > 60, f"{a} v {b}: {n} running frames")
    check(100.0 * big / max(1, n) <= 6.0 and not under, f"{a} v {b}: {100.0 * big / max(1, n):.1f} jolts over 8 in per 100 running frames (<= 6), {under} with a boot under the mat")


def main() -> int:
    if "old" in sys.argv:                          # the captured run, for comparison
        FW.HUMAN_GAIT = False
        for lg in ("hogan", "hbk"):
            joins(lg)
        match("hogan", "bret", 3)
        return 0
    for lg in ("hogan", "hbk", "undertaker"):
        strides(lg)
        held(lg)
        ropes(lg)
    through("hogan", "A", "clothesline")
    through("hogan", "X", "spear")
    through("undertaker", "A", "clothesline")
    for lg in ("hogan", "hbk"):
        joins(lg)
    match("hogan", "bret", 3)
    print(f"\nWRC36 GATE: {'ALL CHECKS PASSED' if not FAILS else str(len(FAILS)) + ' FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    raise SystemExit(main())
