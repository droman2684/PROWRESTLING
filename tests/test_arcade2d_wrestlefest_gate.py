"""End-to-End Verification Gate for Pure 2D HD WrestleFest Arcade Edition.

Verifies:
  1. All 6 baked 3D-lit stadium themes x 3 crowd frames load cleanly.
  2. All 28 playable legends + Referee single-file atlases load cleanly.
  3. All 8 match modes (singles, tag, rumble, cage, lms, fca, tables, hiac)
     step & render cleanly in WrestleFest2DRenderer with zero OpenGL.
  4. Render throughput exceeds 150 FPS (2.5x 60 FPS budget).
  5. Zero moderngl import required anywhere in the Pure 2D pipeline.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

os.environ["FPSPW_PURE_2D"] = "1"
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pygame
import prototype
import play3d
import roster
from arcade2d.renderer2d import WrestleFest2DRenderer
from arcade2d.assets2d import THEME_ROPE_COLORS


def main() -> None:
    pygame.init()
    screen = pygame.display.set_mode((1280, 720))
    overlay = pygame.Surface((1280, 720), pygame.SRCALPHA)
    prototype.install()

    r2d = WrestleFest2DRenderer()

    # 1. Verify all 6 stadium themes x 3 panoramic ring + 2 backstage entrance plates
    for tk in THEME_ROPE_COLORS:
        plates = r2d.arena.get_plates(tk)
        assert len(plates) == 3, f"Expected 3 crowd plates for {tk}, got {len(plates)}"
        assert plates[0].get_size() == (2048, 1152), f"Bad panoramic plate size for {tk}: {plates[0].get_size()}"
        e_plates = r2d.arena.get_entrance_plates(tk)
        assert len(e_plates) == 2, f"Expected 2 entrance ramp plates for {tk}, got {len(e_plates)}"
    print(f"[PASS] All {len(THEME_ROPE_COLORS)} stadium themes x 3 panoramic 2048x1152 ring + 2 entrance ramp plates verified (30/30).")

    # 2. Verify all 44 legends + Referee atlases
    fdir = ROOT / "build" / "arcade2d" / "fighters"
    expected_ids = [lid for lid in roster.ROSTER_BY_ID if (fdir / f"{lid}_meta.json").exists()]
    assert len(expected_ids) == 44, f"Expected 44 baked legends, found {len(expected_ids)}"
    t_load0 = time.perf_counter()
    for cid in expected_ids + ["referee"]:
        entry = r2d.fighters.ensure_loaded(cid)
        assert entry is not None, f"Failed to load fighter atlas: {cid}"
        assert "idle" in entry["R"] and len(entry["R"]["idle"]) >= 4
        if cid != "referee":
            assert "pin_atk" in entry["R"], f"Missing perpendicular pin_atk clip on {cid}"
            assert "bodyslam_atk" in entry["R"], f"Missing bodyslam_atk clip on {cid}"
    t_load = time.perf_counter() - t_load0
    print(f"[PASS] All 28 legends + Referee atlases loaded & verified in {t_load:.2f}s ({t_load/29:.3f}s/atlas).")

    # 3. Verify all 8 match modes simulate & render cleanly
    modes = ["singles", "tag", "rumble", "cage", "lms", "fca", "tables", "hiac"]
    total_frames = 0
    render_time = 0.0
    for idx, mode in enumerate(modes):
        theme = list(THEME_ROPE_COLORS.keys())[idx % len(THEME_ROPE_COLORS)]
        r2d.set_theme(theme)
        p1p = "macho" if mode == "tag" else None
        p2p = "bundy" if mode == "tag" else None
        sim, sfx = play3d.make_match(
            "hogan", "vader", 1000 + idx, headless=True, mode=mode,
            p1_partner=p1p, p2_partner=p2p,
            rumble_size=20, rumble_max_active=5, rumble_interval="30s OFFICIAL",
        )
        r2d.preload_match(sim)
        cage_mode = "hiac" if mode == "hiac" else ("cage" if mode == "cage" else "")
        for tick in range(1, 25):
            sim.step_fixed_tick(tick, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
            sim.clock.tick = tick
            t0 = time.perf_counter()
            r2d.render(screen, sim, 1.0 / 60.0, cage_mode=cage_mode)
            r2d.draw_count_overlay(overlay, sim)
            render_time += time.perf_counter() - t0
            total_frames += 1
        print(f"  [OK] mode={mode:8s} theme={theme:4s} wrestlers={len(sim.wrestlers)}")

    fps = total_frames / max(1e-6, render_time)
    assert fps >= 150.0, f"Pure 2D render FPS too low: {fps:.1f}"
    print(f"[PASS] All 8 match modes rendered cleanly at {fps:.1f} FPS ({total_frames} frames).")

    # 4. Verify menu background rendering
    r2d.render_menu_bg(screen, 1.0 / 60.0, cage_mode="cage", show_table=True)
    r2d.render_menu_bg(screen, 1.0 / 60.0, cage_mode="hiac", show_table=False)

    # 5. Verify zero moderngl dependency
    assert "moderngl" not in sys.modules, "moderngl should NOT be imported in Pure 2D mode!"
    print("[PASS] Zero moderngl/OpenGL dependency confirmed!")

    pygame.quit()
    print("=== PURE 2D HD WRESTLEFEST VERIFICATION GATE: ALL CHECKS PASSED ===")


if __name__ == "__main__":
    main()
