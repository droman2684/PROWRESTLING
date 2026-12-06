"""3D Overhaul Phases 6+7 Gate: no-HUD selling + count numbers; appearance + Create-a-Legend 3D.

Phase 6:
  1. SIM3D get-ups slow down with wear (fresh ~0.7 s, spent > 2.5 s); knockdowns last longer (SIM3D_DOWN_MULT).
     Classic timings are unchanged.
  2. HUD-free kick-outs: pressing just before the referee's hand comes down kicks out; pressing in
     the dead time between counts misses; the window narrows as damage rises.
  3. Pin count numbers are drawn over the referee; the optional HUD draws bars when asked.
  4. Body language: the hurt stance hunches (head lower) and breathes harder than the fresh stance.
Phase 7:
  5. All 8 body builds load with face / short-hair / long-hair parts and attire paint parameters.
  6. Default looks follow roster data (weight class -> build, height -> scale) deterministically.
  7. Overrides round-trip through appearance3d-style JSON; editor stepping and labels work.
  8. Attire and hair choices change the rendered wrestler; Create-a-Legend 3D renders headless.
"""
from __future__ import annotations

import math
import os
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import numpy as np  # noqa: E402

import main  # noqa: E402
import sim_grapple as SG  # noqa: E402
from combat_rules import PIN_COUNT_1_TIME, PIN_COUNT_2_TIME  # noqa: E402
from test_phase1_simulation_gate import DummySFX  # noqa: E402

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def new_match(style="sim3d", seed=5):
    sim = main.MatchSimulation(assets_dir=str(ROOT / "assets"), root_dir=str(ROOT), seed=seed, load_assets=False)
    sfx = DummySFX()
    sim.start_match({"roster_ids": ["macho", "bret"], "p2_is_human": True, "match_mode": "SINGLES",
                     "sim_style": style}, sfx, seed=seed)
    return sim, sfx


def step(sim, sfx, n=1):
    for _ in range(n):
        sim.clock.tick += 1
        sim.step_fixed_tick(sim.clock.tick, (0.0, 0.0, False), (0.0, 0.0, False), sfx)


def getup_time(style, damage, stamina=100.0):
    sim, sfx = new_match(style)
    w = sim.wrestlers[1]
    w.damage, w.stamina = damage, stamina
    w.start_state("getup")
    for k in range(600):
        step(sim, sfx)
        if w.state != "getup":
            return (k + 1) / 60.0
    return 99.0


def pin_setup(damage=10.0):
    sim, sfx = new_match()
    p1, p2 = sim.wrestlers[:2]
    p2.x, p2.y = 640.0, 360.0
    p2.start_state("down")
    p2.down_duration = 30.0
    p2.damage = damage
    p2.set_facing_angle(0.0)
    p1.x, p1.y = 640.0, 404.0
    p1.face_toward(p2.x, p2.y)
    p1.start_state("idle")
    sim.ref.x, sim.ref.y = 640.0, 300.0
    assert sim.match.try_pin(p1, p2, sfx)
    return sim, sfx, sim.match.interaction_for(p2)


def main_gate() -> int:
    print("[1/8] Selling: get-up and knockdown time")
    fresh, spent = getup_time("sim3d", 0.0), getup_time("sim3d", 95.0, 20.0)
    import sim_style as _ss                      # the gate tracks the tuned value (it was pinned to an older 0.7)
    check(abs(fresh - _ss.SIM3D_GETUP_FRESH) <= 0.12, f"fresh SIM3D get-up ~{_ss.SIM3D_GETUP_FRESH:.2f} s ({fresh:.2f})")
    check(spent > 2.5, f"spent SIM3D get-up is slow ({spent:.2f} s)")
    c_spent = getup_time("classic", 95.0, 20.0)
    check(abs(c_spent - 0.60) < 0.05, f"classic get-up unchanged ({c_spent:.2f} s)")
    sim3, _ = new_match()
    simc, _ = new_match("classic")
    for s in (sim3, simc):
        s.wrestlers[1].damage = 50.0
    ratio = sim3.wrestlers[1].compute_down_duration() / simc.wrestlers[1].compute_down_duration()
    from sim_style import SIM3D_DOWN_MULT
    check(abs(ratio - SIM3D_DOWN_MULT) < 1e-6 and ratio > 1.0,
          f"SIM3D knockdowns last longer ({ratio:.2f}x, room for the ground game)")

    print("[2/8] HUD-free kick-outs")
    sim, sfx, it = pin_setup(damage=10.0)
    check(it is not None and it.grapple_mode == "SIM", "SIM3D pin uses the SIM escape rules")
    w = SG.kickout_window(it)
    for _ in range(400):
        if it.done or it.timer >= PIN_COUNT_2_TIME - w * 0.5:
            break
        step(sim, sfx)
    sim.push_edge("P2", "A", 0.0, 0.0, tick=sim.clock.tick + 1)
    step(sim, sfx, 2)
    check(it.done and it.pin_count < 3, f"press just before the 2 count kicks out (count {it.pin_count})")
    sim, sfx, it = pin_setup(damage=10.0)
    w = SG.kickout_window(it)
    for _ in range(400):
        if it.timer >= PIN_COUNT_1_TIME + 0.05:
            break
        step(sim, sfx)
    gap = PIN_COUNT_2_TIME - it.timer
    sim.push_edge("P2", "A", 0.0, 0.0, tick=sim.clock.tick + 1)
    step(sim, sfx, 2)
    check(gap > w and not it.done and it.pin_lockout > 0.0, "press in the dead time between counts misses")
    _s1, _f1, it_fresh = pin_setup(damage=5.0)
    _s2, _f2, it_beat = pin_setup(damage=92.0)
    check(SG.kickout_window(it_fresh) > SG.kickout_window(it_beat) * 1.8,
          f"window narrows with damage ({SG.kickout_window(it_fresh):.2f}s -> {SG.kickout_window(it_beat):.2f}s)")

    print("[3/8] Count numbers and optional HUD")
    import pygame
    pygame.init()
    from render3d import sim_bridge as SB
    from render3d.renderer import Camera
    sim, sfx, it = pin_setup(damage=95.0)
    for _ in range(int(60 * (PIN_COUNT_1_TIME + 0.2))):
        step(sim, sfx)
    surf = pygame.Surface((640, 360), pygame.SRCALPHA)
    check(it.pin_count >= 1 and SB.draw_count_overlay(surf, sim, Camera()), f"pin count {it.pin_count} drawn")
    hud = pygame.Surface((640, 360), pygame.SRCALPHA)
    SB.draw_hud_bars(hud, sim)
    check(hud.get_bounding_rect().width > 100, "optional HUD bars draw on request")
    src = (ROOT / "src" / "play3d.py").read_text(encoding="utf-8")
    check("show_hud = False" in src and "% " not in src.split("set_caption")[-1].split(")")[0],
          "3D play starts with no HUD and no health numbers in the title")

    print("[4/8] Body language")
    from render3d import poses
    f0 = poses.hurt_stance(0.0, 1.0)
    f1 = poses.hurt_stance(1.0, 1.0)
    check(f1["head"][2] < f0["head"][2] - 3.0, f"hurt stance hunches ({f0['head'][2]:.1f} -> {f1['head'][2]:.1f} in)")
    amp = lambda k: max(poses.hurt_stance(k, t)["chest"][2] for t in np.linspace(0, 4, 80)) - \
        min(poses.hurt_stance(k, t)["chest"][2] for t in np.linspace(0, 4, 80))
    check(amp(1.0) > amp(0.0) * 1.5, f"heavier breathing when hurt ({amp(0.0):.2f} -> {amp(1.0):.2f} in)")

    print("[5/8] Body builds")
    from render3d.renderer import BUILDS, MODELS_DIR
    ok = True
    for b in BUILDS:
        d = np.load(MODELS_DIR / f"wrestler_{b}.npz")
        parts = [str(x) for x in d["part_names"]]
        good = {"body", "boots", "head_details", "hair_long"} <= set(parts) and "paint_boot_top" in d.files
        ok &= good
        if not good:
            print("    missing parts/params:", b, parts)
    check(ok, f"{len(BUILDS)} builds with face / hair / attire paint data")

    print("[6/8] Default looks")
    from render3d import appearance as AP
    from roster import FULL_ROSTER, ROSTER
    by_class = {}
    for e in ROSTER:
        by_class.setdefault(e.get("weight_class", "heavy"), set()).add(AP.pick_build(e))
    check(by_class.get("cruiser", set()) <= {"cruiser", "cruiser_tall"}, f"cruisers -> cruiser builds {by_class.get('cruiser')}")
    check(by_class.get("super_heavy", set()) <= {"super", "giant"}, f"super-heavies -> big builds {by_class.get('super_heavy')}")
    looks = [AP.default_look(e) for e in FULL_ROSTER]       # every stored legend
    check(all(0.93 <= lk.scale <= 1.07 for lk in looks), "height scale within bounds")
    check(AP.default_look(ROSTER[0]) == AP.default_look(ROSTER[0]), "defaults are deterministic")
    check(len({(lk.build, lk.attire, lk.hair_style, lk.facial_hair) for lk in looks}) >= 10, "roster looks vary")

    print("[7/8] Overrides and editor model")
    e0 = ROSTER[0]
    custom = AP.step_field(AP.default_look(e0), "attire", 1)
    custom = replace(custom, hair_style="long", facial_hair="beard")
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "appearance3d.json"
        AP.save_overrides({e0["id"]: AP.look_to_dict(custom)}, p)
        AP._CACHE = None
        back = AP.look_for_entry(e0, AP.load_overrides(p))
        AP._CACHE = None
    check(back == custom, "a saved look loads back identically")
    lk = AP.default_look(e0)
    cyc = lk
    for _ in range(len(AP.ATTIRES)):
        cyc = AP.step_field(cyc, "attire", 1)
    check(cyc.attire == lk.attire, "choice sliders cycle")
    check("'" in AP.describe(lk, "scale"), f"height reads in feet/inches ({AP.describe(lk, 'scale')})")

    print("[8/8] Rendering choices")
    import moderngl
    from render3d import poses as P
    from render3d import ring_spec as RS
    from render3d.renderer import Actor, WrestlingRenderer
    ctx = moderngl.create_standalone_context(require=330)
    r = WrestlingRenderer(ctx, size=(320, 400))
    cam = Camera(target=(0.0, 0.0, RS.MAT_H + 37.0), half_height=46.0, elevation_deg=16.0)

    def shot(look):
        r.render(cam, [Actor(look, P.stance(0.2), 0.0, 0.0, 0.0, math.radians(cam.azimuth_deg))], draw_world=False,
                 clear=(0.0, 0.0, 0.0, 1.0))
        return np.frombuffer(r.read_pixels(), dtype=np.uint8).reshape(400, 320, 3).astype(int)
    base = replace(AP.default_look(e0), attire="trunks", hair_style="short", trunks=(0.1, 0.2, 0.7),
                   skin=AP.SKIN_TONES[1])
    d_attire = np.abs(shot(base) - shot(replace(base, attire="tights"))).mean()
    d_hair = np.abs(shot(base) - shot(replace(base, hair_style="long"))).mean()
    d_bald = np.abs(shot(base) - shot(replace(base, hair_style="bald"))).mean()
    check(d_attire > 0.5, f"tights vs trunks change the render ({d_attire:.2f})")
    check(d_hair > 0.2 and d_bald > 0.05, f"hair styles change the render (long {d_hair:.2f}, bald {d_bald:.2f})")
    out = Path(tempfile.gettempdir()) / "create3d_gate.png"
    import subprocess
    res = subprocess.run([sys.executable, str(ROOT / "src" / "create3d.py"), "--id", e0["id"], "--shot", str(out),
                          "--size", "640x360"], capture_output=True, text=True, timeout=300)
    check(res.returncode == 0 and out.exists(), "Create-a-Legend 3D renders a preview headless")

    print()
    if FAILS:
        print(f"PHASE 6+7 3D GATE: {len(FAILS)} FAILURE(S)")
        return 1
    print("PHASE 6+7 3D GATE: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main_gate())
