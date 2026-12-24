"""3D Overhaul Phase 10 Gate: match types in 3D, 10/20/30-man Royal Rumbles, main-app 3D view, release.

  1. Royal Rumble sizes are 10, 20 or 30 only (any request snaps to one), in both styles; the
     select screen only offers those, and booked rumbles are 30-man.
  2. Match view: the MATCH VIEW setting persists, stamps cfg["sim_style"]; style is never sticky
     between matches; rematches keep their style.
  3. Tag team on the square ring: partners wait on the apron by their corner, tags bring the
     partner in inside the corner.
  4. Steel cage and ladder in 3D: front wall climbable, cage / ladder / belt drawn.
  5. A 10-man 3D Royal Rumble runs to a winner by elimination; entrants spawn inside the ring.
  6. Release build: dry-run validates and the 3D modules + moderngl are bundled.
"""
from __future__ import annotations

import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import numpy as np  # noqa: E402

import main  # noqa: E402
from rumble_manager import RUMBLE_SIZES, coerce_rumble_size  # noqa: E402
from sim_style import SquareRing  # noqa: E402
from test_phase1_simulation_gate import DummySFX  # noqa: E402

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def new(cfg: dict, seed: int = 3):
    sim = main.MatchSimulation(assets_dir=str(ROOT / "assets"), root_dir=str(ROOT), seed=seed, load_assets=False)
    sfx = DummySFX()
    sim.start_match(dict({"p2_is_human": False}, **cfg), sfx, seed=seed)
    return sim, sfx


def step(sim, sfx, n):
    for _ in range(n):
        sim.clock.tick += 1
        sim.step_fixed_tick(sim.clock.tick, (0, 0, False), (0, 0, False), sfx)


def main_gate() -> int:
    print("[1/6] Royal Rumble sizes")
    check(RUMBLE_SIZES == (10, 20, 30), "sizes offered: 10, 20, 30")
    from roster import ROSTER
    from rumble_manager import available_rumble_sizes
    want = [min(s, max(available_rumble_sizes())) for s in (10, 10, 10, 20, 30, 30, 20)]
    check([coerce_rumble_size(v) for v in (5, 10, 14, 25, 30, 48, "x")] == want,
          f"other sizes snap to 10 / 20 / 30, capped by the {len(ROSTER)}-legend active roster")
    check(available_rumble_sizes() == tuple(s for s in RUMBLE_SIZES if s <= len(ROSTER)) or available_rumble_sizes() == (10,),
          f"offered sizes {available_rumble_sizes()} fit the active roster")
    for style in ("classic", "sim3d"):
        for size in RUMBLE_SIZES:
            sim, _ = new({"roster_ids": ["hogan"], "match_mode": "ROYAL RUMBLE", "rumble_size": size, "sim_style": style})
            total = len(sim.rumble.queue) + sim.rumble.entrants_entered
            exp = coerce_rumble_size(size)
            check(sim.rumble.size == exp and total == exp, f"{style} {size}-man request -> {total} entrants")
    import select_screen as SS
    import booking_mode as BM
    check(SS.RUMBLE_SIZES == (10, 20, 30) and BM.BOOKING_RUMBLE_SIZE == 30, "select screen and booking use the allowed sizes")
    src = (ROOT / "src" / "select_screen.py").read_text(encoding="utf-8")
    check('"rumble_size": self.rumble_size' in src, "select screen sends the chosen size")

    print("[2/6] Match view")
    import settings_store as ST
    from app_shell import apply_match_view
    s = ST.GameSettings()
    check(s.match_view == "CLASSIC 2D" and ST.MATCH_VIEWS == ("CLASSIC 2D", "SIM 3D"), "MATCH VIEW defaults to Classic 2D")
    s.apply_dict({"match_view": "SIM 3D"})
    check(s.to_dict()["match_view"] == "SIM 3D", "MATCH VIEW persists")
    check(apply_match_view({"match_mode": "SINGLES"}, s)["sim_style"] == "sim3d", "Sim 3D setting stamps sim3d")
    s.apply_dict({"match_view": "CLASSIC 2D"})
    check(apply_match_view({"match_mode": "SINGLES"}, s)["sim_style"] == "classic", "Classic setting stamps classic")
    check(apply_match_view({"match_mode": "SINGLES", "sim_style": "sim3d"}, s)["sim_style"] == "sim3d", "explicit style wins")
    sim, sfx = new({"roster_ids": ["hogan", "bret"], "match_mode": "SINGLES", "sim_style": "sim3d"})
    check(sim.rematch_cfg()["sim_style"] == "sim3d", "rematch keeps the 3D style")
    sim.start_match({"roster_ids": ["hogan", "bret"], "p2_is_human": False, "match_mode": "SINGLES"}, sfx, seed=4)
    check(sim.sim_style == "classic" and not isinstance(sim.ring, SquareRing), "style is not sticky between matches")
    check("match_view" in (ROOT / "src" / "menu_system.py").read_text(encoding="utf-8"), "MATCH VIEW row in Options")

    print("[3/6] Tag team on the square ring")
    sim, sfx = new({"roster_ids": ["hogan", "bret", "macho", "warrior"], "match_mode": "TAG TEAM", "sim_style": "sim3d"})
    ring = sim.ring
    lo, hi = ring.bounds_at_y(360.0)
    aprons = [w for w in sim.wrestlers if w.role == "apron"]
    step(sim, sfx, 30)
    ok = all((w.x < lo or w.x > hi) and abs(w.x - 640.0) <= 400.0 and w.y < 360.0 for w in aprons)
    check(len(aprons) == 2 and ok, "apron partners stand outside the ropes by their corner")
    legal = next(w for w in sim.wrestlers if w.role == "active" and w.team_id == 0)
    partner = next(w for w in aprons if w.team_id == 0)
    legal.x, legal.y = main.TAG_CORNER_IN[0]
    main.execute_tag(legal, partner, sim.tag_control_mode, sim.match, sfx, sim.crowd_fx, sim.callouts)
    step(sim, sfx, 120)      # WRC45: he takes 1.3 s to come through the ropes
    inn = next((w for w in sim.wrestlers if w.team_id == 0 and w.role == "active"), None)
    check(inn is not None and lo - 1 <= inn.x <= hi + 1 and ring.min_y - 1 <= inn.y <= ring.max_y + 1,
          "tagged-in partner enters inside the square ring")
    main.set_tag_geometry(False)
    check(main.TAG_APRON_POS[0][0] == 172.0, "classic tag geometry restored for classic matches")

    print("[4/6] Cage and ladder in 3D")
    sim, sfx = new({"roster_ids": ["hogan", "bret"], "match_mode": "STEEL CAGE", "sim_style": "sim3d"})
    wall = sim.ring.nearest_cage_wall(640.0, sim.ring.max_y - 5.0)
    check(wall is not None and wall[0] == "front", "front cage wall is climbable in 3D")
    import moderngl
    import pygame
    pygame.init()
    from render3d import sim_bridge as SB
    from render3d.camera import CameraDirector
    from render3d.renderer import WrestlingRenderer
    ctx = moderngl.create_standalone_context(require=330)
    r = WrestlingRenderer(ctx, size=(640, 360))
    cam = CameraDirector(aspect=16 / 9).snap(SB.focus_points(sim))

    def shot(sim_, cage, props):
        r.render(cam, SB.actors_for(sim_), cage=cage, props=props)
        return np.frombuffer(r.read_pixels(), dtype=np.uint8).reshape(360, 640, 3).astype(int)
    cage, props = SB.scene_props(sim)
    check(cage, "cage match asks for the cage")
    diff = np.abs(shot(sim, True, []) - shot(sim, False, [])).mean()
    check(diff > 2.0, f"cage drawn ({diff:.1f})")
    sim, sfx = new({"roster_ids": ["hogan", "bret"], "match_mode": "LADDER", "sim_style": "sim3d"})
    cage, props = SB.scene_props(sim)
    kinds = sorted(p[0] for p in props)
    check({"belt", "ladder"} <= set(kinds) and kinds.count("ladder") == 1 and kinds.count("belt") == 1, f"ladder match draws ladder + belt {kinds}")
    diff = np.abs(shot(sim, False, props) - shot(sim, False, [])).mean()
    check(diff > 0.2, f"ladder / belt drawn ({diff:.2f})")

    print("[5/6] 3D Royal Rumble")
    sim, sfx = new({"roster_ids": ["hogan"], "match_mode": "ROYAL RUMBLE", "sim_style": "sim3d", "rumble_size": 10,
                    "rumble_interval": "12s TURBO"}, seed=7)
    for w in sim.wrestlers:
        if w.control == "P1":
            w.control = "CPU"
    lo, hi = sim.ring.bounds_at_y(360.0)
    spawn_ok = True
    seen = set()
    for _ in range(60 * 60 * 20):
        sim.clock.tick += 1
        sim.step_fixed_tick(sim.clock.tick, (0, 0, False), (0, 0, False), sfx)
        for w in sim.wrestlers:
            if id(w) not in seen:
                seen.add(id(w))
                if w.role == "active" and not (lo - 70 <= w.x <= hi + 70):
                    spawn_ok = False
            if w.role == "active" and w.control == "P1":
                w.control = "CPU"
        if sim.match.is_victory:
            break
    check(spawn_ok, "entrants come in inside the square ring")
    check(sim.match.is_victory and sim.rumble.eliminations_total == 9,
          f"10-man rumble won by elimination ({sim.rumble.eliminations_total} eliminated, {sim.match_elapsed / 60:.1f} min)")
    check(sim.rumble.rope_side_for(type("W", (), {"outside_ring": False, "role": "active", "x": 640.0,
                                                  "y": sim.ring.max_y - 10.0})(), sim.ring) == "bottom",
          "the camera-side ropes count for eliminations in 3D")

    print("[6/6] Release build")
    res = subprocess.run([sys.executable, str(ROOT / "tools" / "build_windows_release.py"), "--dry-run"],
                         capture_output=True, text=True, timeout=300, cwd=str(ROOT))
    check(res.returncode == 0, "release dry-run validates")
    import build_windows_release as BR  # type: ignore
    hi_ = set(BR.HIDDEN_IMPORTS)
    check({"moderngl", "glcontext", "render3d.renderer", "present3d" if "present3d" in hi_ else "render3d.sim_bridge",
           "sim_grapple", "sim_ai"} <= hi_, "3D modules and moderngl bundled")

    print()
    if FAILS:
        print(f"PHASE 10 3D GATE: {len(FAILS)} FAILURE(S)")
        return 1
    print("PHASE 10 3D GATE: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "tools"))
    sys.exit(main_gate())
