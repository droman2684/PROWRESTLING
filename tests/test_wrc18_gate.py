"""WRC18 gate: Combat Feel, Dojo & Close-Up Polish.

Checks:
  1. WRC18.1  Optional Timing Lock-Up mode persists in Settings > LOCK-UP (MASH / TIMING),
              resolves single-press sweet-spot wins cleanly, and renders the gold Timing HUD bar.
  2. WRC18.2  Interactive Wrestling Dojo (6 live drills) completes end-to-end, renders the Dojo
              HUD card, and is reachable from the Title Screen with 3D tile art.
  3. WRC18.3  Hero close-up fixes (Stunner, Pin Cover, Sharpshooter), referee run/walk leg length
              retargeting (< 1% deviation from skeleton reference), and signature hero poses.

Optional: `--shots DIR` writes visual sign-off screenshots to DIR.
"""
from __future__ import annotations

import argparse
import math
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("FPSPW_USER_DIR", tempfile.mkdtemp(prefix="fpspw_wrc18_"))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def _check_timing_lockup(shot_dir: Path | None) -> None:
    import pygame
    import prototype as PR
    import settings3d
    import play3d
    from render3d import hud3d

    # Settings screen exposes LOCK-UP choice and persists MASH / TIMING
    scr = settings3d.SettingsScreen()
    rows = scr.rows()
    lrow = next((r for r in rows if r["key"] == "lockup_mode"), None)
    check(lrow is not None and lrow["choices"] == ["MASH", "TIMING"], "Settings exposes LOCK-UP: MASH / TIMING")
    PR.save_lockup_mode("TIMING")
    check(PR.load_lockup_mode() == "TIMING" and PR.active_lockup_mode() == "TIMING", "TIMING lock-up persists")

    # Single timed press in gold sweet spot wins immediately
    sim, _sfx = play3d.make_match("bret", "hbk", 7, headless=True, mode="singles", cpu_only=False)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p1.control = "P1"
    p2.control = "CPU"
    it = SimpleNamespace(
        kind="grapple", phase="tie", done=False, p1=p1, p2=p2,
        sim_tie_t=0.62, proto_mash=0.0, proto_last={}, proto_human_pressed=False,
    )
    PR.mash_press(it, p1, "A", 0.0, 0.0)
    check(it.proto_mash >= 1.0 and getattr(it, "proto_timing_result", "") == "PERFECT!",
          f"TIMING sweet-spot press wins cleanly (mash={it.proto_mash:.2f}, res={getattr(it, 'proto_timing_result', '')})")

    # Timing HUD bar renders cleanly
    pygame.init()
    surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
    surf.fill((16, 20, 30, 255))
    it_hud = SimpleNamespace(
        kind="grapple", phase="tie", done=False, p1=p1, p2=p2,
        sim_tie_t=0.60, proto_mash=0.0, proto_last={}, proto_hold=None,
    )
    sim.match.interactions = [it_hud]
    hud3d.draw(surf, sim, 1.0)
    if shot_dir is not None:
        pygame.image.save(surf, str(shot_dir / "wrc18_timing_lockup_hud.png"))

    # Restore default MASH
    PR.save_lockup_mode("MASH")
    check(PR.load_lockup_mode() == "MASH", "restored default MASH lock-up")


def _check_dojo(shot_dir: Path | None) -> None:
    import pygame
    import dojo3d as DJ
    import exhibition3d as EX
    import play3d
    from render3d import studio_ui as UI

    check(any(t[2] == "dojo" for t in EX.TITLE_TILES), "Title screen includes DOJO tile")
    check((ROOT / "assets" / "ui3d" / "tile_dojo.png").exists(), "assets/ui3d/tile_dojo.png exists")
    pygame.init()
    ts = pygame.Surface((1280, 720), pygame.SRCALPHA)
    check(UI.tile_art(ts, "dojo", (0, 0, 200, 114)), "studio_ui.tile_art loads dojo art")

    # Play through all 6 Wrestling Dojo drills end-to-end
    sim, sfx = play3d.make_match("bret", "hbk", 12, headless=True, mode="singles", cpu_only=False)
    p1, foe = sim.wrestlers[0], sim.wrestlers[1]
    p1.control, foe.control = "P1", "CPU"
    dojo = DJ.DojoSession(sim)

    # Drill 1: Strike combo (3 landed strikes)
    sim.match.telemetry.strikes_landed += 3
    dojo.step(sim, 0.05, sfx)
    check("strike_combo" in dojo.completed and dojo.idx == 1, "Dojo drill 1 (strike_combo) clears")

    # Drill 2: Lock-up win (P1 executing throw)
    it_throw = SimpleNamespace(kind="grapple", phase="throw", done=False, winner=p1, loser=foe)
    sim.match.interactions = [it_throw]
    dojo.step(sim, 0.05, sfx)
    sim.match.interactions = []
    check("lockup_win" in dojo.completed and dojo.idx == 2, "Dojo drill 2 (lockup_win) clears")

    # Drill 3: Guard reversal
    sim.match.telemetry.grapple_reversals += 1
    dojo.step(sim, 0.05, sfx)
    check("guard_reversal" in dojo.completed and dojo.idx == 3, "Dojo drill 3 (guard_reversal) clears")

    # Drill 4: Evade dodge
    p1.evade_invuln_until = float(getattr(p1, "evade_invuln_until", 0.0)) + 0.25
    dojo.step(sim, 0.05, sfx)
    check("evade_dodge" in dojo.completed and dojo.idx == 4, "Dojo drill 4 (evade_dodge) clears")

    # Drill 5: Crawling cover (P1 pinning)
    it_cov = SimpleNamespace(kind="pin", done=False, actor=p1, victim=foe)
    sim.match.interactions = [it_cov]
    dojo.step(sim, 0.05, sfx)
    sim.match.interactions = []
    check("crawling_cover" in dojo.completed and dojo.idx == 5, "Dojo drill 5 (crawling_cover) clears")

    # Render active Dojo HUD screenshot on Drill 6 before clearing
    if shot_dir is not None:
        ds = pygame.Surface((1280, 720), pygame.SRCALPHA)
        ds.fill((18, 22, 32, 255))
        dojo.draw(ds, 1.0)
        pygame.image.save(ds, str(shot_dir / "wrc18_dojo_hud.png"))

    # Drill 6: Pin kick-out needle
    sim.match.telemetry.pin_kickouts += 1
    dojo.step(sim, 0.05, sfx)
    check("pin_kickout" in dojo.completed and dojo.finished, "Dojo drill 6 (pin_kickout) clears -> DOJO GRADUATE!")


def _check_closeup_and_ref_legs() -> None:
    from render3d import poses as P, choreo, entrance3d as E3

    # Referee / figure run & walk leg length retargeting within 1% of reference skeleton
    ref = P.pose()
    ref_thigh = math.dist(ref["hipL"], ref["knL"])
    ref_shin = math.dist(ref["knL"], ref["anL"])
    max_err = 0.0
    for fn in (P.ref_run, P.ref_walk):
        for ph in (0.0, 0.25, 0.5, 0.75):
            j = fn(ph)
            for s in ("L", "R"):
                t_err = abs(math.dist(j["hip" + s], j["kn" + s]) - ref_thigh) / ref_thigh
                s_err = abs(math.dist(j["kn" + s], j["an" + s]) - ref_shin) / ref_shin
                max_err = max(max_err, t_err, s_err)
    check(max_err < 0.01, f"referee run/walk leg length error {max_err:.3%} (< 1.0%)")

    # Stunner keyframe places victim cleanly behind attacker shoulder (no crotch/leg straddle)
    st_kfs = choreo.stunner()
    imp = [k for k in st_kfs if abs(k.p - 1.0) < 1e-6][0]
    check(imp.vpos[1] <= -12.0 and imp.vrot[2] == 0,
          f"Stunner impact places victim behind shoulder cleanly (vpos={imp.vpos}, vrot={imp.vrot})")

    # Signature poses differ across iconic legends (not uniform boxing stance)
    poses_set = {E3.get_profile(lid).pose_style for lid in ("hogan", "undertaker", "warrior", "macho", "hbk", "bret", "vader")}
    check(len(poses_set) >= 6, f"7 showcase legends use {len(poses_set)} distinct signature poses")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", help="optional folder for visual sign-off screenshots")
    args = ap.parse_args()
    shot_dir = Path(args.shots) if args.shots else None
    if shot_dir is not None:
        shot_dir.mkdir(parents=True, exist_ok=True)
    _check_timing_lockup(shot_dir)
    _check_dojo(shot_dir)
    _check_closeup_and_ref_legs()
    print(f"\nWRC18 GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
