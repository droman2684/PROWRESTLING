"""3D Overhaul Phase 3 Gate: free facing + slower pace in the SIM3D style; Classic untouched.

Verifies headlessly:
  1. Facing shim: Classic facing is exactly L/R (angle 0 / pi, forward (+-1, 0)); free facing keeps
     its angle when the same side is re-asserted and mirrors it on a side flip.
  2. SIM3D match setup: square isotropic ring, every wrestler free-facing with the slower pace.
  3. Free facing in play: a wrestler locked on an opponent straight down the depth axis turns to
     face it (~90 deg) at a limited turn rate; walk speed settles at the SIM3D pace.
  4. Strikes and grapples work along the depth axis: a punch lands and knocks the target away along
     +y; a grapple started vertically builds its pair frame at ~90 deg and keeps the bodies aligned.
  5. Rope runs rebound off the near (bottom) ropes, not just the side ropes.
  6. A SIM3D match is deterministic (same seed -> identical snapshot, fixed vs. variable frame dt).
  7. Classic matches stay classic: square ring off, no free facing, facing angles only 0 / pi.
  8. 3D bridge: actors for both wrestlers + referee; camera-relative stick maps screen-up away from camera.
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import main  # noqa: E402
from sim_style import SIM3D, SIM3D_WALK_SPEED, SquareRing  # noqa: E402
from test_phase1_simulation_gate import DummySFX  # noqa: E402

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def new_match(style: str = SIM3D, seed: int = 11, p2_human: bool = True):
    sim = main.MatchSimulation(assets_dir=str(ROOT / "assets"), root_dir=str(ROOT), seed=seed, load_assets=False)
    sfx = DummySFX()
    sim.start_match({"roster_ids": ["macho", "bret"], "p2_is_human": p2_human, "match_mode": "SINGLES",
                     "sim_style": style}, sfx, seed=seed)
    return sim, sfx


def step(sim, sfx, n, p1=(0.0, 0.0, False), p2=(0.0, 0.0, False)):
    for _ in range(n):
        sim.clock.tick += 1
        sim.step_fixed_tick(sim.clock.tick, p1, p2, sfx)


def deg(a: float) -> float:
    return math.degrees((a + math.pi) % (2 * math.pi) - math.pi)


def main_gate() -> int:
    print("[1/8] Facing shim")
    sim, sfx = new_match(style="classic")
    w = sim.wrestlers[0]
    w.facing = "L"
    check(w.facing_angle == math.pi and w.forward() == (-1.0, 0.0), "classic L -> angle pi, forward (-1, 0) exactly")
    w.facing = "R"
    check(w.facing_angle == 0.0 and w.forward() == (1.0, 0.0), "classic R -> angle 0, forward (1, 0) exactly")
    w.free_facing = True
    w.set_facing_angle(math.radians(60.0))
    w.facing = "R"
    check(abs(deg(w.facing_angle) - 60.0) < 1e-9, "free facing: re-asserting the same side keeps 60 deg")
    w.facing = "L"
    check(abs(deg(w.facing_angle) - 120.0) < 1e-9, "free facing: flipping the side mirrors 60 -> 120 deg")

    print("[2/8] SIM3D setup")
    sim, sfx = new_match()
    p1, p2 = sim.wrestlers[:2]
    check(isinstance(sim.ring, SquareRing), "SIM3D uses the square ring")
    lo, hi = sim.ring.bounds_at_y(sim.ring.min_y)
    check(abs((hi - lo) - (sim.ring.max_y - sim.ring.min_y)) < 1e-6, "ring is square (width == depth)")
    check(sim.ring.y_depth_scale(300.0) == 1.0, "no perspective depth scaling")
    check(p1.free_facing and p2.free_facing, "both wrestlers have free facing")
    check(p1.walk_speed_x == p1.walk_speed_y == SIM3D_WALK_SPEED, "isotropic SIM3D walk speed")

    print("[3/8] Free facing + pace")
    sim, sfx = new_match()
    p1, p2 = sim.wrestlers[:2]
    p1.x, p1.y = 640.0, 260.0
    p2.x, p2.y = 640.0, 520.0                       # straight down the depth axis
    p1.set_facing_angle(0.0)
    p2.set_facing_angle(math.pi)
    angles = []
    for _ in range(40):
        step(sim, sfx, 1)
        angles.append(deg(p1.facing_angle))
    check(abs(angles[-1] - 90.0) < 3.0, f"P1 turns to face the opponent below (now {angles[-1]:.1f} deg)")
    check(angles[0] < 20.0, f"turn is rate-limited, not instant (first tick {angles[0]:.1f} deg)")
    p1.x, p1.y = 400.0, 360.0
    p2.x, p2.y = 900.0, 360.0
    speeds = []
    for _ in range(40):
        step(sim, sfx, 1, p1=(1.0, 0.0, False))
        speeds.append(math.hypot(p1.vx, p1.vy))
    want = SIM3D_WALK_SPEED * p1.speed_mult
    check(abs(speeds[-1] - want) < want * 0.12, f"walk settles at SIM3D pace ({speeds[-1]:.0f} ~ {want:.0f} px/s)")
    check(want < 0.5 * main.WALK_SPEED_X * p1.speed_mult, "SIM3D walk is under half the classic arcade speed")

    print("[4/8] Depth-axis strike and grapple")
    sim, sfx = new_match()
    p1, p2 = sim.wrestlers[:2]
    p1.x, p1.y = 640.0, 330.0
    p2.x, p2.y = 640.0, 390.0
    p1.set_facing_angle(math.pi / 2)
    p2.set_facing_angle(-math.pi / 2)
    d0 = p2.damage
    sim.push_edge("P1", "A", 0.0, 0.0, tick=sim.clock.tick + 1)
    landed_vy = 0.0
    for _ in range(40):
        step(sim, sfx, 1)
        if p2.damage > d0 and landed_vy == 0.0:
            landed_vy = p2.vy
    check(p2.damage > d0, f"punch straight down the depth axis lands (damage {d0:.1f} -> {p2.damage:.1f})")
    check(landed_vy > 0.0, f"knockback pushes the target away along +y (vy {landed_vy:.0f})")

    sim, sfx = new_match()
    p1, p2 = sim.wrestlers[:2]
    p1.x, p1.y = 640.0, 330.0
    p2.x, p2.y = 640.0, 392.0
    p1.set_facing_angle(math.pi / 2)
    p2.set_facing_angle(-math.pi / 2)
    ok = sim.match.try_grapple(p1, p2, sfx)
    it = sim.match.interaction_for(p1)
    check(ok and it is not None, "grapple starts with the opponent straight below")
    theta = deg(getattr(it, "frame_theta", 0.0)) if it else 0.0
    check(abs(theta - 90.0) < 1.0, f"pair frame follows the depth axis ({theta:.1f} deg)")
    step(sim, sfx, 20)
    check(abs(p1.x - p2.x) < 6.0, f"lock-up stays aligned on the depth axis (|dx| {abs(p1.x - p2.x):.1f})")
    rel = deg(p2.facing_angle - p1.facing_angle)
    check(abs(abs(rel) - 180.0) < 2.0, f"locked wrestlers face each other ({rel:.1f} deg apart)")

    print("[5/8] Rope run off the near ropes")
    sim, sfx = new_match()
    p1, p2 = sim.wrestlers[:2]
    p2.x, p2.y = 900.0, 150.0
    p1.x, p1.y = 640.0, 450.0
    p1.trigger_rope_or_corner(0.0, sim.ring, sfx, stick_y=1.0)
    check(p1.state == "rope_run" and p1.rope_vec[1] > 0.9, "rope run heads toward the camera-side ropes")
    seen = set()
    for _ in range(120):
        step(sim, sfx, 1)
        seen.add(p1.state)
        if p1.state == "rope_rebound":
            break
    check("rope_brace" in seen or p1.state == "rope_rebound", "bounced off the bottom ropes")
    check(p1.rope_vec[1] < -0.9, f"rebound runs back up the ring (rope_vec {p1.rope_vec[0]:.2f},{p1.rope_vec[1]:.2f})")

    print("[6/8] Determinism")

    def run(frame_dts):
        s, f = new_match(seed=21, p2_human=False)
        t = 0
        for dt in frame_dts:
            def held(tick):
                a, b = s.wrestlers[0], s.wrestlers[1]
                dx, dy = b.x - a.x, b.y - a.y
                dd = math.hypot(dx, dy) or 1.0
                return ((dx / dd, dy / dd, False) if dd > 80 else (0.0, 0.0, False)), (0.0, 0.0, False)
            t += s.advance_render_frame(dt, sfx=f, held_provider=held)
        return s.state_snapshot()
    snap_a = run([1 / 60] * 900)
    snap_b = run([1 / 30] * 450)
    check(snap_a == snap_b, "same seed: identical snapshot at 60 Hz and 30 Hz render rates")

    print("[7/8] Classic stays classic")
    sim, sfx = new_match(style="classic", p2_human=False)
    check(not isinstance(sim.ring, SquareRing), "classic uses the trapezoid ring")
    p1, p2 = sim.wrestlers[:2]
    angs = set()
    for _ in range(600):
        dx = p2.x - p1.x
        step(sim, sfx, 1, p1=((1.0 if dx > 0 else -1.0), 0.0, False))
        angs.add(p1.facing_angle)
        angs.add(p2.facing_angle)
    check(not p1.free_facing and angs <= {0.0, math.pi}, f"classic facing angles only 0/pi ({len(angs)} distinct)")

    print("[8/8] 3D bridge")
    from render3d import sim_bridge as SB
    from render3d.renderer import Camera
    sim, sfx = new_match()
    acts = SB.actors_for(sim)
    check(len(acts) == 3, f"bridge produces 2 wrestlers + referee ({len(acts)})")
    cam = Camera()
    ux, uy = SB.stick_to_sim(0.0, -1.0, cam)             # stick up
    az = math.radians(cam.azimuth_deg)
    away3d = (-math.cos(az), -math.sin(az))
    away_sim = (away3d[0], -away3d[1])
    check(ux * away_sim[0] + uy * away_sim[1] > 0.99, "stick up walks away from the camera")

    print()
    if FAILS:
        print(f"PHASE 3 3D GATE: {len(FAILS)} FAILURE(S)")
        return 1
    print("PHASE 3 3D GATE: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main_gate())
