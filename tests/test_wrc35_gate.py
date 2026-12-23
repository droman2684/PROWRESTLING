"""WRC35 gate: walking comes from the hips (render3d.gait), in every direction.

  strides   straight across the ring with the opponent ahead, at 45, 90, 135 and 180 degrees: the thighs swing,
            the knee both opens and bends, steps are a man's length and rate, the planted boot stays put
  ropes     walking against them he stands on both boots
  jolts     30 s of changing stick: hips, head, knees and boots are not thrown about from frame to frame
  match     a CPU match: hardly any jolts in walking frames, setting off and stopping included
"""
from __future__ import annotations

import math
import os
import random
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]

import numpy as np

import match_harness as MH
import play3d

MH.setup()
from render3d import footwork as FW, sim_bridge as SB
from render3d.live_rig import get_live_rig
from render3d.renderer import Camera
from sim_style import CENTER_X, CENTER_Y, PX_PER_IN

CAM = Camera(target=(0, 0, 82), half_height=90.0)
BODY = ("Hips", "Head", "LeftLeg", "RightLeg", "LeftFoot", "RightFoot")
FAILS: list[str] = []


def check(ok: bool, msg: str) -> None:
    print(("  PASS " if ok else "  FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


def bones(rig, it, names):
    M = np.eye(4)
    M[:3, :3], M[:3, 3] = FW._rot(it["facing"]), it["foot"]
    return {n: rig.bone_world(n, it["skin"], M) for n in names}


def pair(lg: str):
    sim, sfx = play3d.make_match(lg, "bret", 5, headless=True, mode="singles")
    sim.p2_is_human = True
    w, v = sim.wrestlers[:2]
    w.control, v.control = "P1", "P2"
    return sim, sfx, w, v


def step(sim, sfx, stick):
    sim.step_fixed_tick(sim.clock.tick + 1, stick, (0, 0, False), sfx)
    sim.clock.tick += 1
    SB.scene(sim, CAM)
    return SB.take_live()


def strides(lg: str) -> None:
    rig = get_live_rig(lg)
    names = tuple(s + n for s in ("Left", "Right") for n in ("UpLeg", "Leg", "Foot", "ToeBase"))
    for deg in (0, 45, 90, 135, 180):
        sim, sfx, w, v = pair(lg)
        w.x, w.y, th = CENTER_X - 95 * PX_PER_IN, CENTER_Y, math.radians(deg)
        w.set_facing_angle(th)
        thigh, knee, side, held, spd = [], [], [], [], []
        prev = None
        for f in range(170):
            v.x, v.y = w.x + 60 * PX_PER_IN * math.cos(th), w.y + 60 * PX_PER_IN * math.sin(th)
            it = next(i for i in step(sim, sfx, (1.0, 0.0, False)) if i["legend"] == lg)
            st = SB._LIVE_FW[id(w)]
            if f < 60 or (w.x - CENTER_X) / PX_PER_IN > 64 or st.mode not in FW.LOCO_MODES:
                prev = None
                continue
            P = bones(rig, it, names)
            row, bend = [], []
            for s in ("Left", "Right"):
                t, sh = P[s + "Leg"] - P[s + "UpLeg"], P[s + "Foot"] - P[s + "Leg"]
                row.append(math.degrees(math.atan2(t[0], -t[2])))                # along the way he goes
                bend.append(math.degrees(math.acos(np.clip(t @ sh / np.linalg.norm(t) / np.linalg.norm(sh), -1, 1))))
                if prev is not None and s[0] in st.g_pins and s[0] in prev[1]:
                    held.append(float(np.hypot(*(P[s + "ToeBase"] - prev[0][s + "ToeBase"])[:2])))
            thigh.append(row), knee.append(bend), spd.append(math.hypot(*st.vel))
            side.append(P["LeftFoot"][0] > P["RightFoot"][0])
            prev = (P, set(st.g_pins))
        n = len(thigh)
        check(n > 50, f"{lg} {deg}: {n} walking frames")
        if n <= 50:
            continue
        T, K = np.ptp(np.array(thigh), 0).min(), np.array(knee)
        # over whole strides: steps counted in a window this short are off by up to 0.8 a second, and a
        # left step need not last as long as a right one
        at = [i for i, (a, b) in enumerate(zip(side, side[1:])) if a != b]
        k = (len(at) - 1) // 2 * 2
        cad = k * 60.0 / (at[k] - at[0]) if k > 0 else 0.0
        length = float(np.median(spd)) / max(cad, 0.1)
        check(T >= 36.0, f"{lg} {deg}: each thigh swings {T:.0f} deg along the way he goes (>= 36)")
        check(K.min() <= 24.0 and 48.0 <= K.max() <= 85.0, f"{lg} {deg}: knee {K.min():.0f}-{K.max():.0f} deg (opens to <= 24, bends to 48-85)")
        check(1.0 <= cad <= 2.7 and length >= 22.0, f"{lg} {deg}: {cad:.1f} steps/s of {length:.0f} in (1.0-2.7, >= 22)")
        check(np.percentile(held, 95) <= 0.5, f"{lg} {deg}: planted boot moves {np.percentile(held, 95):.2f} in a frame (p95 <= 0.5)")


def held_up(lg: str) -> None:
    rig = get_live_rig(lg)
    sim, sfx, w, v = pair(lg)
    w.x, w.y = CENTER_X + 20 * PX_PER_IN, CENTER_Y
    w.set_facing_angle(0.0)
    for f in range(150):
        v.x, v.y = w.x - 60 * PX_PER_IN, w.y
        it = next(i for i in step(sim, sfx, (1.0, 0.0, False)) if i["legend"] == lg)
    P = bones(rig, it, ("LeftToeBase", "RightToeBase"))
    gap = abs(float(P["LeftToeBase"][2] - P["RightToeBase"][2]))
    check(math.hypot(*SB._LIVE_FW[id(w)].vel) < 3.0 and gap <= 0.7, f"{lg}: walking against the ropes, both boots are down ({gap:.1f} in apart, <= 0.7)")


def no_leak(lg: str) -> None:
    from render3d import poses as P
    rig, j = get_live_rig(lg), P.walk(0.0)
    rig.__dict__.pop("_bm_memo", None)
    plain = rig.bone_mats(j)
    rig.__dict__.pop("_bm_memo", None)
    rig._step_mem = ({"poleL": np.array((1.0, 0.0, 0.0)), "poleR": np.array((1.0, 0.0, 0.0))}, 1.0 / 60.0)
    rig.bone_mats(j)
    rig._step_mem = None
    check(np.array_equal(rig.bone_mats(j), plain), f"{lg}: one man's eased knees never reach another pose through the cache")


def jolts(lg: str) -> None:
    rig, rng = get_live_rig(lg), random.Random(4)
    sim, sfx, w, v = pair(lg)
    prev = vel = None
    acc = {b: [] for b in BODY}
    stick, left = (0.0, 0.0), 0
    for f in range(60 * 30):
        if left <= 0:
            a, on = rng.uniform(0, 2 * math.pi), rng.random() < 0.8
            stick, left = ((math.cos(a), math.sin(a)) if on else (0.0, 0.0)), rng.randint(12, 60)
        left -= 1
        it = next(i for i in step(sim, sfx, (*stick, False)) if i["legend"] == lg)
        P, st = bones(rig, it, BODY), SB._LIVE_FW[id(w)]
        if prev is not None and st.mode in ("walk", "backpedal", "stance"):
            now = {b: P[b] - prev[b] for b in BODY}
            if vel is not None:
                for b in BODY:
                    acc[b].append(float(np.linalg.norm(now[b] - vel[b])))
            vel = now
        else:
            vel = None
        prev = P
    p = {b: float(np.percentile(a, 99)) for b, a in acc.items()}
    check(len(acc["Hips"]) > 1200, f"{lg}: {len(acc['Hips'])} frames of changing stick")
    check(p["Hips"] <= 1.8 and p["Head"] <= 2.3, f"{lg}: hips {p['Hips']:.1f}, head {p['Head']:.1f} in/frame^2 (p99 <= 1.8, 2.3)")
    legs = max(p[b] for b in BODY[2:])
    check(legs <= 4.2, f"{lg}: knees and boots {legs:.1f} in/frame^2 (p99 <= 4.2)")


def match(a: str, b: str, seed: int) -> None:
    sim, sfx = play3d.make_match(a, b, seed, headless=True, mode="singles", cpu_only=True)
    prev: dict = {}
    n = big = 0
    for _ in range(60 * 40):
        for it in step(sim, sfx, (0, 0, False)):
            w = next((w for w in sim.wrestlers if w.roster_id == it["legend"]), None)
            st = SB._LIVE_FW.get(id(w)) if w is not None else None
            if st is None:
                continue
            P, p, vel = bones(get_live_rig(it["legend"]), it, BODY), prev.get(it["legend"]), None
            loco = st.mode in ("walk", "backpedal", "sidestep")
            if p:
                vel = {k: P[k] - p[0][k] for k in P}
                if loco and p[2] and p[1]:
                    n += 1
                    big += sum(float(np.linalg.norm(vel[k] - p[1][k])) > 3.0 for k in BODY if k != "Head")
            prev[it["legend"]] = (P, vel, loco)
    check(n > 300, f"{a} v {b}: {n} walking frames")
    check(100.0 * big / max(1, n) <= 6.0, f"{a} v {b}: {100.0 * big / max(1, n):.1f} jolts over 3 in per 100 walking frames (<= 6; the old walk 4-11)")


def main() -> int:
    for lg in ("hogan", "hbk"):
        strides(lg)
        held_up(lg)
    no_leak("hogan")
    jolts("hogan")
    match("hogan", "bret", 3)
    print(f"\nWRC35 GATE: {'ALL CHECKS PASSED' if not FAILS else str(len(FAILS)) + ' FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    raise SystemExit(main())
