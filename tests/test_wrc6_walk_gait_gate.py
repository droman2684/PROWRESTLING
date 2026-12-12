"""WRC6.3 gate: the captured walk styles and selling walks keep their feet.

Each archetype's carriage (heavy, cool, macho, angry walk layered on the base gait) and each selling
walk (legs, back, head) is walked straight across the ring for 2 s on the skinned model and measured
the same way as the sprint gate (tools/running_kick_audit_lab):

  planted-boot slide       p95 no more than 0.5 in over the same wrestler on the pre-WRC6.3 walk
                           (no style layer, the old hurt clip): the layers add no slide. (Walking slide
                           itself reads about 3 in on this measure, the ankle rolling heel to toe; WRC6.4.)
  no boot under the mat    lowest sole >= 0 in
  the clips are in use     a styled walk moves the upper body off the base walk; a seller picks his zone's clip
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

FAILS: list[str] = []

# (legend, damage, sell zone, label)
CASES = (
    ("hogan", 0.0, None, "powerhouse heavy walk"),
    ("hbk", 0.0, None, "showstopper cool walk"),
    ("flair", 0.0, None, "dirty heel macho walk"),
    ("duggan", 0.0, None, "brawler angry walk"),
    ("bret", 0.0, None, "technician base walk"),
    ("bret", 95.0, "legs", "selling the legs"),
    ("hbk", 95.0, "back", "selling the back"),
    ("vader", 95.0, "head", "selling the head"),
)


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def walk_audit(legend: str, damage: float, zone) -> dict:
    import numpy as np
    import running_kick_audit_lab as LAB
    from play3d import make_match
    from render3d import headlook as HL, ring_spec as RS, sim_bridge as SB
    from render3d.camera import Camera
    from render3d.live_rig import get_live_rig
    from sim_style import CENTER_X, CENTER_Y, PX_PER_IN

    SB._LIVE_FW.clear()
    HL._HEADS.clear()
    other = "hogan" if legend != "hogan" else "bret"
    sim, sfx = make_match(legend, other, seed=17, headless=True)
    sim.p2_is_human = True
    w1, w2 = sim.wrestlers[0], sim.wrestlers[1]
    w1.control, w2.control = "P1", "P2"
    w1.x, w1.y = float(CENTER_X) - 120.0, float(CENTER_Y) + 60.0
    w2.x, w2.y = float(CENTER_X) + 150.0, float(CENTER_Y) - 160.0
    w1.set_facing_angle(0.0)
    rig = get_live_rig(legend)
    prev_pos = {"L": None, "R": None}
    prev_c = {"L": False, "R": False}
    low = {"L": 99.0, "R": 99.0}
    drifts, min_sole = [], 999.0
    for f in range(150):
        w1.damage = damage
        w1.sell_zone = zone
        sim.step_fixed_tick(sim.clock.tick + 1, (1.0, 0.0, False), (0.0, 0.0, False), sfx)
        sim.clock.tick += 1
        wx = (w1.x - CENTER_X) / PX_PER_IN
        wy = -(w1.y - CENTER_Y) / PX_PER_IN
        cam = Camera(target=(wx, wy, RS.MAT_H + 38.0), half_height=56.0, elevation_deg=14.0, azimuth_deg=-76.0)
        SB.scene(sim, cam)
        it = next(i for i in SB.take_live() if i["legend"] == legend)
        if f < 30 or str(w1.state) != "walk":
            continue                                   # setting off; and only the walk itself
        skin, foot, facing = it["skin"], np.asarray(it["foot"], float), float(it["facing"])
        for s_ in ("L", "R"):
            an_w = LAB._bone_world_pos(rig, skin, "LeftFoot" if s_ == "L" else "RightFoot", foot, facing)
            sz = LAB._skinned_sole_z(rig, skin, s_, foot, facing)
            min_sole = min(min_sole, sz)
            lo = low[s_] = min(low[s_], sz - foot[2])
            in_c = (sz - foot[2]) <= lo + 1.0
            if in_c and prev_c[s_] and prev_pos[s_] is not None:
                drifts.append(float(np.linalg.norm(an_w[:2] - prev_pos[s_][:2])))
            prev_pos[s_] = an_w
            prev_c[s_] = in_c
    return {"p95": float(np.percentile(drifts, 95)) if drifts else 99.0, "n": len(drifts),
            "min_sole": float(min_sole - RS.MAT_H)}


def main() -> int:
    import pygame
    pygame.init()
    from render3d import poses as P

    # the clips are wired: styles per archetype, a zone's selling walk
    for legend, style in (("hogan", "heavy_walk"), ("hbk", "cool_walk"), ("flair", "macho_walk"), ("duggan", "angry_walk")):
        check(P.walk_style_for(legend) == style, f"{legend} walks with {style} (got {P.walk_style_for(legend)!r})")
    base = P.walk(0.3)
    moved = max(abs(P.styled_walk(base, 0.3, "heavy_walk")[n][i] - base[n][i]) for n in ("head", "haR") for i in range(3))
    check(moved > 0.5, f"the heavy walk moves the upper body {moved:.2f} in off the base walk (> 0.5)")
    check(P._sell_clip("legs", 1) == "drag_leg_walk", "selling the legs picks a limp")
    check(P.taunt(P.taunt_clip("hogan"), 0.3) is not None, "a powerhouse has a captured taunt")

    for legend, dmg, zone, label in CASES:
        r = walk_audit(legend, dmg, zone)
        # the same walk before WRC6.3: no carriage layer, every seller on the one hurt clip
        w0, s0 = P.WALK_STYLE_WEIGHT, P.SELL_WALKS
        P.WALK_STYLE_WEIGHT, P.SELL_WALKS = 0.0, {}
        old_any, P.SELL_WALKS_ANY = P.SELL_WALKS_ANY, ("hurt_walk",)
        try:
            r0 = walk_audit(legend, dmg, zone)
        finally:
            P.WALK_STYLE_WEIGHT, P.SELL_WALKS, P.SELL_WALKS_ANY = w0, s0, old_any
        check(r["n"] >= 20, f"{legend} ({label}): {r['n']} planted-boot samples (>= 20)")
        check(r["p95"] <= r0["p95"] + 0.5,
              f"{legend} ({label}): planted-boot slide p95 {r['p95']:.2f} in (before WRC6.3 {r0['p95']:.2f}; <= +0.5)")
        check(r["min_sole"] >= 0.0, f"{legend} ({label}): lowest sole {r['min_sole']:.2f} in above the mat (>= 0)")
    print(f"\nWRC6.3 WALK GAIT GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
