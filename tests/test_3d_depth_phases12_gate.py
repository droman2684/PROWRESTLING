"""Verification gate for 3D Depth & Volume Phases 1 + 2 (Shadows, Spotlight/Rim, Parallax, Ropes, Turns, Perf)."""

from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import pygame

pygame.init()
pygame.display.set_mode((1, 1))

from depth_3d_fx import (
    MatRipple,
    clear_3d_caches,
    compute_arena_light_params,
    compute_shadow_shear_bucket,
    get_lit_sprite_32,
    get_pose_shadow_32,
)
import main
from sfx import SoundBank
from sim_core import FIXED_DT


def test_1_pose_shadows_and_zero_bleed_rim_lighting() -> None:
    clear_3d_caches()
    # Synthetic crisp 32-bit sprite (32x64 torso/head silhouette)
    spr = pygame.Surface((32, 64), pygame.SRCALPHA)
    pygame.draw.circle(spr, (216, 160, 120, 255), (16, 12), 8)
    pygame.draw.rect(spr, (220, 48, 56, 255), (8, 20, 16, 26))
    pygame.draw.rect(spr, (216, 160, 120, 255), (9, 46, 5, 16))
    pygame.draw.rect(spr, (216, 160, 120, 255), (18, 46, 5, 16))

    # Pose silhouette shadow directional shear & caching
    assert compute_shadow_shear_bucket(320.0, 360.0) == -2
    assert compute_shadow_shear_bucket(640.0, 360.0) == 0
    assert compute_shadow_shear_bucket(960.0, 360.0) == 2
    sh_c, pad_c = get_pose_shadow_32(spr, 1.0, 0, air_scale=1.0)
    sh_l, pad_l = get_pose_shadow_32(spr, 1.0, -2, air_scale=1.0)
    sh_l2, _ = get_pose_shadow_32(spr, 1.0, -2, air_scale=1.0)
    assert sh_l is sh_l2, "Pose shadow cache miss on identical call!"
    assert sh_l.get_width() > sh_c.get_width() and pad_l > pad_c
    assert sh_c.get_bounding_rect(min_alpha=16).width > 4

    # Arena spotlight brightness & occlusion separation
    lb_center, rd_center = compute_arena_light_params(640.0, 380.0, 0.0, outside_ring=False, occlusion_dim=0.0)
    lb_corner, rd_corner = compute_arena_light_params(260.0, 255.0, 0.0, outside_ring=False, occlusion_dim=0.0)
    lb_occ, _ = compute_arena_light_params(640.0, 380.0, 0.0, outside_ring=False, occlusion_dim=0.09)
    assert lb_center > lb_corner, f"Center spotlight ({lb_center}) should be brighter than back corner ({lb_corner})"
    assert lb_center > lb_occ, f"Occluded wrestler ({lb_occ}) should dim below unoccluded ({lb_center})"
    assert rd_center == 0 and rd_corner == -1

    # Rim lighting MUST NOT bleed even 1 pixel outside original opaque silhouette!
    lit = get_lit_sprite_32(spr, 32, 64, lb_corner, rd_corner, (248, 212, 62))
    lit2 = get_lit_sprite_32(spr, 32, 64, lb_corner, rd_corner, (248, 212, 62))
    assert lit is lit2, "Lit sprite cache miss on identical call!"
    bleed = 0
    for y in range(64):
        for x in range(32):
            if spr.get_at((x, y)).a == 0 and lit.get_at((x, y)).a > 0:
                bleed += 1
    assert bleed == 0, f"Rim lighting bled {bleed} pixels outside sprite silhouette!"
    print("PASS [1/4] Pose silhouette shadows, arena spotlight/occlusion buckets & zero-bleed 1px rim light")


def test_2_matched_perspective_scale_and_localized_rope_bend() -> None:
    ring = main.WrestlingRing(assets_dir=None, theme="CLASSIC WWF")
    s_back = ring.y_depth_scale(ring.min_y, outside_ring=False)
    s_front = ring.y_depth_scale(ring.max_y, outside_ring=False)
    assert abs(s_back - 0.85) < 0.025, f"Expected ~0.85 at back ropes, got {s_back}"
    assert abs(s_front - 1.11) < 0.025, f"Expected ~1.11 at front ropes, got {s_front}"
    assert (s_front / s_back) >= 1.28, f"Depth taper ratio {s_front / s_back:.3f} should match mat 1.31x perspective"

    # Localized rope bend peaks cleanly at impact point and stays pinned at 0 at turnbuckles
    ring.trigger_rope_bounce("left", 42.0, world_y=ring.min_y + 20.0)
    pt = ring.rope_contact_t["left"]
    assert 0.18 <= pt <= 0.40, f"Expected upper-side contact t, got {pt}"
    assert abs(ring._rope_bend(0.0, pt)) < 1e-6
    assert abs(ring._rope_bend(1.0, pt)) < 1e-6
    assert abs(ring._rope_bend(pt, pt) - 1.0) < 1e-6
    print("PASS [2/4] Matched 0.85-1.11x perspective depth scale & localized asymmetric rope sag")


def test_3_turn_pivot_and_full_width_vertical_walk() -> None:
    sfx = SoundBank()
    sim = main.MatchSimulation(os.path.join(ROOT, "assets"), root_dir=ROOT, seed=55)
    sim.start_match({"roster_ids": ["hogan", "warrior"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=55)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]

    # Circle p1 past p2 -> facing flips R -> L and triggers snappy 3-frame turn pivot + dust!
    p1.x, p1.y, p1.facing = 580.0, 340.0, "R"
    p1._prev_facing = "R"
    p2.x, p2.y, p2.facing = 620.0, 400.0, "L"
    p1.x = 665.0
    p1.update(FIXED_DT, 1.0, 0.0, False, p2, sim.ring, sfx)
    assert p1.facing == "L"
    assert p1.turn_pivot_timer > 0.04, f"Expected snappy turn pivot timer, got {p1.turn_pivot_timer}"
    assert p1._turn_dust_pending is True

    # Vertical walking: synthetic fallback preserves exact full width; native angles16 uses full native rear-3/4 frame!
    p1.turn_pivot_timer = 0.0
    p1.state = "walk"
    p1.walk_depth_dir = 0
    w_horiz = p1.current_frame()[0].get_width()
    p1.walk_depth_dir = -1  # Walking away toward back ropes
    w_away = p1.current_frame()[0].get_width()
    if "walk_back" in p1.anims:
        assert w_away >= 36, f"Native angles16 walk_away sprite unexpectedly thin: {w_away}px"
    else:
        assert w_away == w_horiz, f"Synthetic vertical walk should preserve full width ({w_horiz}), got {w_away}"
    # Also verify synthetic helper directly preserves exact width regardless of angles16 presence
    from sprite_32bit import _make_depth_walk_32bit
    probe = pygame.Surface((48, 84), pygame.SRCALPHA)
    probe.fill((180, 140, 120, 255))
    syn_away, _ = _make_depth_walk_32bit(probe, 84, away=True)
    assert syn_away.get_width() >= 48, f"Synthetic _make_depth_walk_32bit squished width: {syn_away.get_width()}"
    print("PASS [3/4] Snappy 3-frame turn pivot + boot dust & full-width vertical walking")


def test_4_live_render_perf_and_visual_capture() -> None:
    sfx = SoundBank()
    sim = main.MatchSimulation(os.path.join(ROOT, "assets"), root_dir=ROOT, seed=88)
    sim.start_match(
        {"roster_ids": ["hogan", "warrior", "bret", "austin", "rock", "macho"], "p2_is_human": False, "match_mode": "6-MAN BRAWL", "ring_theme": "CLASSIC WWF"},
        sfx,
        seed=88,
    )
    fb32 = pygame.Surface((main.FB_W, main.FB_H))

    # Position wrestlers at varied front/back/side depths + one airborne + mat ripple to test all 3D layers!
    coords = [
        (460.0, 272.0, 0.0, "R"),   # Back-left (0.87x scale + cool corner shade)
        (610.0, 365.0, 0.0, "R"),   # Center spotlight (1.00x + bright key/rim)
        (638.0, 385.0, 0.0, "L"),   # Closely in front of #1 -> triggers inter-wrestler occlusion!
        (820.0, 465.0, 0.0, "L"),   # Front-right (1.09x scale + front depth)
        (330.0, 390.0, 0.0, "R"),   # Near left rope -> triggers depth-sorted rope interleaving!
        (940.0, 340.0, 72.0, "L"),  # Airborne dive -> altitude boost + offset pose shadow!
    ]
    for w, (wx, wy, wz, fac) in zip(sim.wrestlers, coords):
        w.x, w.y, w.z, w.facing = wx, wy, wz, fac
        w.snapshot_prev()
    sim.ring.trigger_rope_bounce("left", 38.0, world_y=390.0)
    sim.mat_ripples.append(MatRipple(625.0, 378.0, heavy=True))

    # Warm up caches
    sim.render_frame_32(fb32, interp_alpha=1.0)

    # Save visual inspection capture if env var set
    out_img = os.environ.get("CAPTURE_3D_PREVIEW_PATH", "")
    if out_img:
        os.makedirs(os.path.dirname(out_img), exist_ok=True)
        upscaled = pygame.transform.scale(fb32, (main.WINDOW_W, main.WINDOW_H))
        pygame.image.save(upscaled, out_img)

    # Benchmark 90 frames of 6-Man Brawl full 3D rendering!
    times_ms: list[float] = []
    for tk in range(1, 91):
        sim.step_fixed_tick(tk, (0.35, -0.15, False), (0.0, 0.0, False), sfx)
        t0 = time.perf_counter()
        sim.render_frame_32(fb32, interp_alpha=1.0)
        times_ms.append((time.perf_counter() - t0) * 1000.0)

    times_ms.sort()
    p50 = times_ms[len(times_ms) // 2]
    p99 = times_ms[int(len(times_ms) * 0.99)]
    assert p99 < 16.667, f"6-Man 3D render p99={p99:.2f}ms exceeded 16.67ms 60Hz budget!"
    print(f"PASS [4/6] 6-Man Brawl Full 3D Render Perf (p50={p50:.2f}ms, p99={p99:.2f}ms < 16.67ms)")


def test_5_cylindrical_25d_normal_volume_shading() -> None:
    """Phase 3.1: Cylindrical per-limb shading brightens light-facing side, darkens far bevel, preserves 1px outline."""
    from depth_3d_fx import apply_cylindrical_volume_32

    spr = pygame.Surface((40, 60), pygame.SRCALPHA)
    # Draw crisp 1px dark outline around a uniform skin-colored muscular torso cylinder (x=8..31)
    pygame.draw.rect(spr, (16, 14, 22, 255), (7, 10, 26, 40))
    pygame.draw.rect(spr, (216, 160, 120, 255), (8, 11, 24, 38))

    # rim_dir = -1 -> light is on the RIGHT (+x), so right side (x=27) MUST be brighter than left edge (x=10)
    lit_r = apply_cylindrical_volume_32(spr, 1.0, -1, (248, 212, 62))
    l_px = lit_r.get_at((10, 25))
    r_px = lit_r.get_at((27, 25))
    out_px = lit_r.get_at((7, 25))
    assert (r_px.r + r_px.g + r_px.b) > (l_px.r + l_px.g + l_px.b) + 25, (
        f"Expected right-lit cylindrical crest brighter than left bevel: L={l_px}, R={r_px}"
    )
    assert out_px[:3] == (16, 14, 22), f"Outer 1px dark outline should stay crisp untouched, got {out_px}"

    # rim_dir = +1 -> light flips to the LEFT (-x), so left side MUST now be brighter than right bevel!
    lit_l = apply_cylindrical_volume_32(spr, 1.0, +1, (248, 212, 62))
    l2 = lit_l.get_at((12, 25))
    r2 = lit_l.get_at((29, 25))
    assert (l2.r + l2.g + l2.b) > (r2.r + r2.g + r2.b) + 25, (
        f"Expected left-lit cylindrical crest brighter than right bevel: L={l2}, R={r2}"
    )
    print("PASS [5/6] Phase 3.1 cylindrical 2.5D normal-map shading (directional crest + crisp outline preservation)")


def test_6_angles16_runtime_and_cache_sig() -> None:
    """Phase 3.2: Optional angles16 sheet wires walk_toward/walk_away/walk_back/turn_pivot/guard_step & invalidates cache."""
    import tempfile
    from sprite_32bit import _discover_angles16_sheet, _wrestler_sig

    # Verify _wrestler_sig detects an added *_angles16.png sheet automatically
    entry = {"id": "hogan", "sheet": "hulk_hogan_firepro.png", "fluid_sheet": None}
    with tempfile.TemporaryDirectory() as td:
        open(os.path.join(td, "hulk_hogan_firepro.png"), "wb").close()
        sig_before = _wrestler_sig(td, entry)
        assert _discover_angles16_sheet(td, entry) is None
        ang_p = os.path.join(td, "hulk_hogan_angles16.png")
        open(ang_p, "wb").close()
        assert _discover_angles16_sheet(td, entry) == ang_p
        sig_after = _wrestler_sig(td, entry)
        assert sig_after != sig_before and "hulk_hogan_angles16.png" in sig_after

    # Verify runtime playback when a wrestler has native angles16 keys
    sfx = SoundBank()
    sim = main.MatchSimulation(os.path.join(ROOT, "assets"), root_dir=ROOT, seed=91)
    sim.start_match({"roster_ids": ["hogan", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=91)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]

    # Inject distinguishable marker frames for native angles16 keys
    def _mk(col):
        s = pygame.Surface((40, 80), pygame.SRCALPHA)
        s.fill((*col, 255))
        return {"R": [(s, 20), (s, 20)], "L": [(s, 20), (s, 20)]}

    p1.anims = dict(p1.anims)
    p1.anims["walk_back"] = _mk((10, 200, 10))
    p1.anims["walk_away"] = _mk((10, 10, 200))
    p1.anims["turn_pivot"] = _mk((200, 200, 10))
    p1.anims["guard_step"] = _mk((200, 10, 200))

    # 1. Backpedaling with native walk_back plays walk_back FORWARD (anim_dist increases!)
    p1.x, p1.y, p1.facing, p1._prev_facing = 500.0, 380.0, "R", "R"
    p2.x, p2.y, p2.facing = 720.0, 380.0, "L"
    p1.anim_dist = 0.0
    p1.update(FIXED_DT, -1.0, 0.0, False, p2, sim.ring, sfx)
    assert p1.walking_backward is True and p1.anim_dist > 0.0
    assert p1.current_frame()[0].get_at((5, 5))[:3] == (10, 200, 10)

    # 2. Walking up uses native walk_away when angles16 is present!
    p1.update(FIXED_DT, 0.0, -1.0, False, p2, sim.ring, sfx)
    assert p1.walk_depth_dir == -1
    assert p1.current_frame()[0].get_at((5, 5))[:3] == (10, 10, 200)

    # 3. Turn pivot uses native turn_pivot frames!
    p1.turn_pivot_timer = 0.04
    assert p1.current_frame()[0].get_at((5, 5))[:3] == (200, 200, 10)

    # 4. Guard stepping uses native guard_step!
    p1.turn_pivot_timer = 0.0
    p1.state = "block"
    p1.vx = 40.0
    assert p1.current_frame()[0].get_at((5, 5))[:3] == (200, 10, 200)
    print("PASS [6/6] Phase 3.2 angles16 auto-discovery, cache invalidation & native pose playback")


if __name__ == "__main__":
    test_1_pose_shadows_and_zero_bleed_rim_lighting()
    test_2_matched_perspective_scale_and_localized_rope_bend()
    test_3_turn_pivot_and_full_width_vertical_walk()
    test_4_live_render_perf_and_visual_capture()
    test_5_cylindrical_25d_normal_volume_shading()
    test_6_angles16_runtime_and_cache_sig()
    print("\nALL 6 3D DEPTH PHASES 1+2+3 GATE CHECKS PASSED!")
