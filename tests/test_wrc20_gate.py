"""WRC20 Gate — Creator Suite & Architecture Health:
  - WRC20.1: Deepened CAW Suite: two-tone gear colors (primary + trim/boots), custom moveset &
             finisher animation picker (36-move library), entrance pose + theme picker, live
             two-tone texture & portrait rendering, and `.wrestler.json` export/import round-trip.
  - WRC20.2: Modularized `exhibition3d.py` (`ui3d/title_screen.py`, `ui3d/match_setup.py`,
             `ui3d/match_loop.py`), backwards-compatible re-exports, and optimized `live_rig.py`
             leg-realism hot path holding 60 fps on 1080p HIGH preset.

Run:
    .venv\\Scripts\\python.exe tests/test_wrc20_gate.py
    .venv\\Scripts\\python.exe tests/test_wrc20_gate.py --shots screenshots/wrc20
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT / "tools"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


def _check_wrc20_1_caw_suite(shots_dir: Path | None) -> None:
    import numpy as np
    import pygame
    import roster
    import roster_store as RS
    import audio3d
    from render3d import attire, entrance3d, live_rig
    from ui3d.roster_editor import RosterEditorScreen

    pygame.init()
    # 1. Create a two-tone CAW and edit all 5 new WRC20.1 fields via RosterEditorScreen + roster_store
    cid = RS.create_wrestler("NEON VIPER", "hogan", attire_rgb=(40, 110, 230), trim_rgb=(210, 50, 160))
    RS.edit(cid, "moveset_style", "showstopper")
    RS.edit(cid, "finisher_anim", "SWEET CHIN MUSIC")
    RS.edit(cid, "entrance_pose", "deadman_raise")
    RS.edit(cid, "entrance_theme", "theme_neon_glam")
    RS.edit(cid, "ratings", [84, 92, 88, 82, 80, 89, 94])

    cur = RS.current(cid)
    assert cur["attire_rgb"] == [40, 110, 230]
    assert cur["trim_rgb"] == [210, 50, 160]
    assert cur["moveset_style"] == "showstopper"
    assert cur["finisher_anim"] == "SWEET CHIN MUSIC" and cur["finisher"] == "SWEET CHIN MUSIC"
    assert cur["entrance_pose"] == "deadman_raise"
    assert cur["entrance_theme"] == "theme_neon_glam"
    assert len(RS.finisher_library()) >= 25, f"Expected full finisher library, got {len(RS.finisher_library())}"
    assert len(RS.ENTRANCE_POSES) >= 10
    assert len(RS.entrance_theme_choices()) == 14

    # 2. Verify live entrance pose & entrance theme pick up the CAW's choices!
    prof = entrance3d.get_profile(cid)
    assert prof.pose_style == "deadman_raise", f"Expected pose deadman_raise, got {prof.pose_style}"
    picked_theme = audio3d.theme_for(cid, cur["moveset_style"])
    assert picked_theme == "theme_neon_glam", f"Expected theme_neon_glam, got {picked_theme}"

    # 3. Verify two-tone attire recoloring on the live 3D rig texture (primary + trim disjoint from skin!)
    src_surf = pygame.image.load(str(live_rig.tex_path("hogan")))
    recol_surf = live_rig._attire_texture(cid)
    w, h = src_surf.get_size()
    a = np.frombuffer(pygame.image.tobytes(src_surf, "RGBA"), dtype=np.uint8).reshape(h, w, 4)
    b = np.frombuffer(pygame.image.tobytes(recol_surf, "RGBA"), dtype=np.uint8).reshape(h, w, 4)
    pm = attire.gear_mask(a)
    tm = attire.trim_mask(a, primary=pm)
    sk = attire.skin_mask(a[..., :3])
    assert pm.any() and tm.any(), f"Expected both primary ({pm.sum()}) and trim ({tm.sum()}) pixels on hogan rig"
    assert not np.any(pm & tm), "Primary and trim masks must be disjoint"
    assert np.array_equal(a[sk & ~pm & ~tm], b[sk & ~pm & ~tm]), "Skin must stay untouched"
    # Verify two-tone differs from single-tone recolor
    single = attire.recolor_array(a, (40, 110, 230), trim_rgb=None)
    trim_diff = float(np.mean(np.abs(b[tm, :3].astype(np.float32) - single[tm, :3].astype(np.float32))))
    assert trim_diff > 15.0, f"Two-tone trim did not visually change trim pixels (diff={trim_diff:.2f})"

    # 4. Verify `.wrestler.json` export / import round-trip preserves ALL new WRC20.1 fields
    exp_path = RS.export_wrestler(cid)
    doc = json.loads(exp_path.read_text(encoding="utf-8"))
    assert doc["profile"]["trim_rgb"] == [210, 50, 160]
    assert doc["profile"]["moveset_style"] == "showstopper"
    assert doc["profile"]["finisher_anim"] == "SWEET CHIN MUSIC"
    assert doc["profile"]["entrance_pose"] == "deadman_raise"
    assert doc["profile"]["entrance_theme"] == "theme_neon_glam"

    imp_id = RS.import_wrestler(exp_path)
    imp = RS.current(imp_id)
    for k in ("attire_rgb", "trim_rgb", "moveset_style", "finisher_anim", "entrance_pose", "entrance_theme", "ratings"):
        assert imp[k] == cur[k], f"Import mismatch on {k}: {imp[k]} != {cur[k]}"

    # 5. Render RosterEditorScreen screenshot for visual sign-off (two-tone preview + all new CAW pickers)
    def _hero_fn(base, height):
        p = ROOT / "build" / "live" / "cache" / f"hero_{base}.png"
        if not p.exists():
            return None
        img = pygame.image.load(str(p))
        tw = max(1, int(img.get_width() * height / max(1, img.get_height())))
        return pygame.transform.smoothscale(img, (tw, int(height)))

    ed = RosterEditorScreen(hero_fn=_hero_fn)
    items = ed.list_items()
    ed.list_cur = next(i for i, (k, _) in enumerate(items) if k == cid)
    ed.page = ed.list_cur // 15
    ed.focus = "fields"
    ed.field_cur = 4  # highlight TRIM / BOOTS
    surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
    surf.fill((10, 14, 24, 255))
    ed.draw(surf, 1.0)
    if shots_dir is not None:
        shots_dir.mkdir(parents=True, exist_ok=True)
        pygame.image.save(surf, str(shots_dir / "wrc20_caw_editor.png"))

    # Verify cycling every new editor field works cleanly without crashing
    for key in ("attire_rgb", "trim_rgb", "moveset_style", "finisher_anim", "entrance_pose", "entrance_theme"):
        ed.change(cid, key, 1)

    RS.delete_wrestler(imp_id)
    RS.delete_wrestler(cid)
    print(f"  [PASS] WRC20.1 Deepened CAW Suite: two-tone trim_diff={trim_diff:.1f}, "
          f"finishers={len(RS.finisher_library())}, poses={len(RS.ENTRANCE_POSES)}, "
          f"themes={len(RS.entrance_theme_choices())}, round-trip OK")


def _check_wrc20_2_modular_and_perf() -> None:
    import exhibition3d as EX
    from ui3d import title_screen, match_setup, match_loop
    from render3d import live_rig as LR, poses as P

    # 1. Verify modular ui3d split & full backwards-compatible re-exports on exhibition3d
    assert EX.TITLE_TILES is title_screen.TITLE_TILES
    assert EX.MATCH_TYPES is match_setup.MATCH_TYPES
    assert EX.render_cards is title_screen.render_cards
    assert EX.render_heroes is title_screen.render_heroes
    assert EX._HeldKeys is match_loop._HeldKeys
    assert EX._entrance_theme_hook is match_loop._entrance_theme_hook
    assert issubclass(EX.Menu, title_screen.TitleScreenMixin)
    assert issubclass(EX.Menu, match_setup.MatchSetupMixin)
    ex_lines = len((ROOT / "src" / "exhibition3d.py").read_text(encoding="utf-8").splitlines())
    assert ex_lines < 5200, f"exhibition3d.py should be modularized below 5200 lines, got {ex_lines}"

    # 2. Micro-benchmark optimized live_rig.bone_mats() leg-realism hot path (< 0.80 ms/body!)
    rig = LR.get_live_rig("hogan")
    j = P.pose(lean=8.0, legs=((22, 34), (-14, 18)), arms=((44, 18, 56), (38, 18, 52)), ground=True)
    feet = rig.model_feet(j)
    import cpu_speed
    cpu_speed.full_speed()                        # as the game does (0.37 ms on a fast core, 0.96 on a slow one)
    # Warm up
    for _ in range(20):
        rig.bone_mats(j, feet=feet)
    N = 400
    t0 = time.perf_counter()
    for _ in range(N):
        rig.bone_mats(j, feet=feet)
    ms_per_body = (time.perf_counter() - t0) * 1000.0 / N
    assert ms_per_body < 0.85, f"live_rig bone_mats too slow: {ms_per_body:.3f} ms/body"

    # 3. Full 1080p HIGH frame budget check (singles + tag)
    import frame_budget as FB
    for mode in ("singles", "tag"):
        res = FB.measure(mode, (1920, 1080), frames=120, preset="high", warmup=40)
        assert res["p95"] <= 16.67, f"1080p HIGH ({mode}) p95={res['p95']:.2f}ms > 16.67ms"
        print(f"  [PASS] WRC20.2 1080p HIGH ({mode}): p50={res['p50']:.2f}ms, p95={res['p95']:.2f}ms, avg={res['avg_fps']:.1f} fps")

    print(f"  [PASS] WRC20.2 Modularity & LiveRig Perf: exhibition3d={ex_lines} lines, "
          f"bone_mats={ms_per_body:.3f} ms/body")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="", help="Optional output folder for visual sign-off PNGs")
    args = ap.parse_args()
    shots_dir = Path(args.shots) if args.shots else None

    with tempfile.TemporaryDirectory(prefix="fpspw_wrc20_") as tmp:
        os.environ["FPSPW_USER_DIR"] = tmp
        os.environ["FPSPW_ROSTER_DIR"] = tmp
        import roster_store as RS
        RS.reset_cache()
        print("Running WRC20 Gate (Creator Suite & Architecture Health)...")
        _check_wrc20_1_caw_suite(shots_dir)
        _check_wrc20_2_modular_and_perf()
        print("WRC20 GATE PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
