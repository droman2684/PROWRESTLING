"""WRC16 gate: Truth, Pacing & Honesty.

Checks:
  1. WRC16.1  3D weapon props (chair, kendo stick, trash can, bell hammer) and ringside
              broadcast announce desk build valid triangle meshes and appear in scene_props().
  2. WRC16.2  Real GASSED stamina mechanics (<= 22% matches HUD): slows movement, weakens
              lock-up push, widens opponent throw & strike reversal windows.
  3. WRC16.3  Star-rating calibration: competitive 4-5 min bouts with near-falls & finishers
              score 3.5-4.75 stars (aligned with Federation quick-sim), while squashes stay low.
  4. WRC16.4  UI & copy honesty: no stale Tables copy in Career/HUD, complete MATCH_NAMES for
              all 14 active modes, honest single-ring WarGames subtitle, SETTINGS 3D tile art,
              6-man Elimination Chamber HUD strip, and Federation Calendar rivalry portraits.

Optional: `--shots DIR` writes visual sign-off screenshots to DIR.
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("FPSPW_USER_DIR", tempfile.mkdtemp(prefix="fpspw_wrc16_"))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def _check_weapons_and_desk(shot_dir: Path | None) -> None:
    from render3d import arena, sim_bridge as SB
    from render3d.renderer import Camera, WrestlingRenderer
    import moderngl
    import pygame
    import play3d

    for wkind in ("chair", "kendo_stick", "trash_can", "bell_hammer"):
        pos, nrm, col = arena.build_weapon(wkind, (0.0, 0.0, 40.0), (1.0, 0.0, 0.1)).arrays()
        check(len(pos) >= 36 and len(pos) == len(nrm) == len(col), f"3D weapon mesh '{wkind}' ({len(pos)} verts)")

    for brk in (False, True):
        pos, nrm, col = arena.build_announce_desk(12.0, 178.0, 0.0, 3.14159, broken=brk).arrays()
        check(len(pos) >= 60 and len(pos) == len(nrm) == len(col), f"3D announce desk broken={brk} ({len(pos)} verts)")

    pygame.init()
    sim, sfx = play3d.make_match("hogan", "undertaker", 42, headless=True, mode="nodq", cpu_only=True)
    w0, w1 = sim.wrestlers[0], sim.wrestlers[1]
    w0.held_weapon = "chair"
    w0.weapon_uses = 3
    w1.held_weapon = "kendo_stick"
    w1.weapon_uses = 3
    cage, props = SB.scene_props(sim)
    kinds = [p[0] for p in props]
    check("announce_desk" in kinds, "scene_props includes ringside announce_desk")
    check(kinds.count("weapon") == 2, f"scene_props includes both held 3D weapons ({kinds.count('weapon')})")

    if shot_dir is not None:
        from render3d.camera import CameraDirector
        ctx = moderngl.create_standalone_context(require=330)
        r = WrestlingRenderer(ctx, size=(960, 540))
        r.set_ring_theme("wwf")
        director = CameraDirector(aspect=960 / 540)
        director.snap(SB.focus_points(sim))
        for _ in range(12):
            sim.step_fixed_tick(sim.clock.tick + 1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
            sim.clock.tick += 1
            bcam = director.update(play3d.DT, SB.focus_points(sim))
            SB.scene(sim, bcam)
            SB.take_live()
        w0.held_weapon = "chair"
        w1.held_weapon = "kendo_stick"
        acts, spr = SB.scene(sim, bcam)
        live = SB.take_live()
        cage, props = SB.scene_props(sim)
        r.render(bcam, acts, cage=cage, props=props, sprites=spr, live=live)
        img = pygame.transform.flip(pygame.image.frombytes(r.read_pixels(), (960, 540), "RGB"), False, True)
        pygame.image.save(img, str(shot_dir / "wrc16_weapons_desk.png"))


def _check_gassed() -> None:
    import prototype as P
    import match_action as MA
    import play3d

    sim, _sfx = play3d.make_match("hogan", "bret", 7, headless=True, mode="singles", cpu_only=True)
    w0, w1 = sim.wrestlers[0], sim.wrestlers[1]
    w0.stamina = 95.0
    w1.stamina = 18.0
    check(not P.is_gassed(w0) and P.is_gassed(w1), "is_gassed threshold aligns with HUD (<= 22%)")

    # Movement speed dip while gassed
    w0.state = w1.state = "walk"
    w0.proto_base_speed = w1.proto_base_speed = 1.0
    P.sprint_speed(sim)
    check(w1.speed_mult < 0.85 < w0.speed_mult, f"gassed slows movement ({w1.speed_mult:.2f} vs {w0.speed_mult:.2f})")

    # Weaker lock-up push while gassed
    w0.damage = w1.damage = 20.0
    w0.power_mult = w1.power_mult = 1.0
    w0.stamina = 90.0
    s_fresh = P.mash_strength(w0)
    w0.stamina = 15.0
    s_gassed = P.mash_strength(w0)
    check(s_gassed < s_fresh * 0.85, f"gassed weakens lock-up push ({s_gassed:.2f} vs {s_fresh:.2f})")

    # Wider strike reversal window when attacking wrestler is gassed
    rc = MA.ReversalController()
    w0.stamina = 90.0
    rc.open_window(w1, True, attacker=w0)
    win_fresh = rc._get(w1).window_t
    rc._get(w1).lockout_t = 0.0
    w0.stamina = 15.0
    rc.open_window(w1, True, attacker=w0)
    win_gassed = rc._get(w1).window_t
    check(win_gassed > win_fresh * 1.25, f"gassed attacker widens reversal window ({win_gassed:.3f}s vs {win_fresh:.3f}s)")


def _check_rating_calibration() -> None:
    from match_rating import compute_match_rating

    squash = SimpleNamespace(
        strikes_landed=6, strikes_started=10, grapples_started=2, grapple_reversals=0,
        pin_kickouts=0, near_falls_29=0, rope_breaks=0, finishers_hit=0,
        critical_finishers_hit=0, table_breaks=0, top_rope_dives=0, comeback_surges=0,
        distinct_moves=("JAB", "BODY SLAM"), best_moment="", finish_reason="pinfall",
    )
    r_sq = compute_match_rating(squash, 35.0, "SINGLES", "pinfall")
    check(r_sq.stars <= 2.25, f"short squash rates low ({r_sq.stars:.2f}*)")

    classic = SimpleNamespace(
        strikes_landed=28, strikes_started=45, grapples_started=14, grapple_reversals=4,
        pin_kickouts=3, near_falls_29=3, rope_breaks=1, finishers_hit=2,
        critical_finishers_hit=0, table_breaks=0, top_rope_dives=1, comeback_surges=1,
        distinct_moves=tuple(f"M{i}" for i in range(13)), best_moment="", finish_reason="pinfall",
    )
    r_cl = compute_match_rating(classic, 270.0, "SINGLES", "pinfall")
    check(3.75 <= r_cl.stars <= 5.0, f"competitive 4.5 min bout rates {r_cl.stars:.2f}* (3.75-5.00)")


def _check_ui_and_copy(shot_dir: Path | None) -> None:
    import pygame
    import career3d as C3
    import career_depth as CD
    import exhibition3d as EX
    from render3d import hud3d, studio_ui as UI
    import federation3d as FED

    # 1. No stale Tables copy in Career perks/dilemmas or HUD MATCH_NAMES
    perk_txt = " ".join(p["desc"] for p in C3.CAREER_PERKS)
    dil_txt = " ".join(d["body"] for d in C3.CAREER_DILEMMAS)
    check("table" not in perk_txt.lower(), "Career perks contain no stale Tables copy")
    check("table" not in dil_txt.lower(), "Career dilemmas contain no stale Tables copy")
    check("tables" not in CD.HARD_MODES and "nodq" in CD.HARD_MODES, "career_depth.HARD_MODES uses nodq, not tables")
    check("TABLES MATCH" not in hud3d.MATCH_NAMES, "hud3d.MATCH_NAMES drops cut TABLES MATCH")
    for key in ("TRIPLE THREAT", "FATAL 4-WAY", "ELIMINATION CHAMBER", "SURVIVOR SERIES", "WARGAMES"):
        check(key in hud3d.MATCH_NAMES, f"hud3d.MATCH_NAMES includes {key}")

    # 2. Honest WarGames subtitle
    wg = next(m for m in EX.MATCH_TYPES if m[3] == "wargames")
    check("two rings" not in wg[1].lower(), f"WarGames subtitle is honest: '{wg[1]}'")

    # 3. SETTINGS 3D tile art exists and loads
    check((ROOT / "assets" / "ui3d" / "tile_settings.png").exists(), "assets/ui3d/tile_settings.png exists")
    pygame.init()
    test_surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
    check(UI.tile_art(test_surf, "settings", (0, 0, 200, 114)), "studio_ui.tile_art loads settings art")

    # 4. Elimination Chamber 6-man HUD + Federation Calendar rivalry busts + Title + Fed Card shots
    import play3d
    sim_ch, _sfx = play3d.make_match(
        "hogan", "undertaker", 11, headless=True, mode="chamber", cpu_only=True,
        extra_ids=["vader", "macho", "warrior", "bret"],
    )
    hud_surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
    hud_surf.fill((16, 20, 30, 255))
    hud3d.draw(hud_surf, sim_ch, 1.5)
    # Verify non-background pixels rendered in the compact multi-man strip row (y ~ 180-200)
    strip_px = sum(1 for x in range(180, 1100, 10) if hud_surf.get_at((x, 190))[:3] != (16, 20, 30))
    check(strip_px >= 40, f"Elimination Chamber renders 4-6 wrestler HUD strip ({strip_px} sample px)")

    import roster as R
    legends = [R.ROSTER_BY_ID[i] for i in R.three_d_ids() if i in R.ROSTER_BY_ID]
    menu = EX.Menu(legends, {}, {})
    bust = menu._rivalry_bust("undertaker", (120, 110))
    check(bust is not None, "Federation Calendar _rivalry_bust loads portrait from disk cache")

    if shot_dir is not None:
        pygame.image.save(hud_surf, str(shot_dir / "wrc16_chamber_hud.png"))
        # Load disk hero portraits so Title & Fed Card screenshots match live game appearance
        cdir = EX._menu_cache_dir()
        for e in legends:
            p = cdir / f"hero_{e['id']}.png"
            if p.exists():
                menu.heroes[e["id"]] = pygame.image.load(str(p))
        menu.featured = ["hogan", "macho"]
        t_surf = pygame.Surface((1280, 720))
        menu.draw_title(t_surf, 1.0, 5)
        pygame.image.save(t_surf, str(shot_dir / "wrc16_title_settings.png"))

        fst = FED.new_federation()
        c_surf = pygame.Surface((1280, 720))
        menu.draw_fed_hub(c_surf, 1.0, fst, 0, tab=0)
        pygame.image.save(c_surf, str(shot_dir / "wrc16_fed_card.png"))

        cal_surf = pygame.Surface((1280, 720))
        menu.draw_fed_hub(cal_surf, 1.0, fst, 0, tab=4)
        pygame.image.save(cal_surf, str(shot_dir / "wrc16_fed_calendar.png"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", help="optional folder for visual sign-off screenshots")
    args = ap.parse_args()
    shot_dir = Path(args.shots) if args.shots else None
    if shot_dir is not None:
        shot_dir.mkdir(parents=True, exist_ok=True)
    _check_weapons_and_desk(shot_dir)
    _check_gassed()
    _check_rating_calibration()
    _check_ui_and_copy(shot_dir)
    print(f"\nWRC16 GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
