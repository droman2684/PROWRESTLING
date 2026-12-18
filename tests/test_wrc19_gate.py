"""WRC19 Gate — Arena Spectacle & Living Career:
  - WRC19.1: Authentic Elimination Chamber circular chain-link dome + 4 translucent corner plexiglass pods
             with waiting entrants visibly idling inside until their pod timer opens.
  - WRC19.2: Backlit Titantron stage header, overhead lighting truss + volumetric spot beams,
             muted realistic crowd shirt palettes, and animated crowd fan signs.
  - WRC19.3: 3D ringside Career managers (all 5) reacting to pins/spots (+ megaphone/urn props),
             15+ varied CAREER_DILEMMAS, and choice-driven storyline beats in career_depth.
  - Exit Gate: 60 fps p95 frame budget held on HIGH preset + visual sign-off screenshots.

Run:
    .venv\\Scripts\\python.exe tests/test_wrc19_gate.py
    .venv\\Scripts\\python.exe tests/test_wrc19_gate.py --shots screenshots/wrc19
"""
from __future__ import annotations

import argparse
import os
import random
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


def _save_png(r, size, path: Path) -> None:
    import pygame
    path.parent.mkdir(parents=True, exist_ok=True)
    surf = pygame.transform.flip(pygame.image.frombytes(r.read_pixels(), size, "RGB"), False, True)
    pygame.image.save(surf, str(path))


def _check_wrc19_1_chamber(ctx, shots_dir: Path | None) -> None:
    import numpy as np
    import match_harness
    match_harness.setup()
    import play3d
    from render3d import arena, sim_bridge as SB
    from render3d.renderer import Camera, WrestlingRenderer

    # 1. Geometry & 4 corner pod positions
    ch = arena.build_elimination_chamber().arrays()
    gl = arena.build_elimination_chamber_glass().arrays()
    assert len(ch[0]) > 1500, f"Chamber dome geometry too small: {len(ch[0])}"
    assert len(gl[0]) >= 4 * 3 * 6, f"Chamber glass should have 3 panes per 4 pods: {len(gl[0])}"
    assert len(arena.CHAMBER_POD_POSITIONS) == 4

    # 2. Live 6-man Elimination Chamber simulation
    sim, sfx = play3d.make_match(
        "hogan", "undertaker", 19, headless=True, mode="chamber", cpu_only=True,
        extra_ids=["macho", "vader", "bret", "warrior"],
    )
    for w in sim.wrestlers:
        if w.control == "P1":
            w.control = "CPU"
    cage, props = SB.scene_props(sim)
    assert cage == "chamber", f"Expected cage=='chamber', got {cage!r}"
    active = [w for w in sim.wrestlers if w.role == "active"]
    pods = [w for w in sim.wrestlers if w.role == "pod"]
    assert len(active) == 2 and len(pods) == 4, f"Expected 2 active + 4 pods, got {len(active)}/{len(pods)}"
    assert sorted(int(getattr(w, "pod_index", -1)) for w in pods) == [0, 1, 2, 3]

    # Step 1s so active wrestlers engage while all 4 entrants visibly wait inside their pods
    for _ in range(60):
        sim.step_fixed_tick(sim.clock.tick + 1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        sim.clock.tick += 1

    size = (1280, 720)
    r = WrestlingRenderer(ctx, size=size)
    r.set_ring_theme("wwf")
    cam = Camera(target=(0.0, 0.0, 82.0), azimuth_deg=-48.0, elevation_deg=26.0, half_height=190.0,
                 projection="perspective", fov_deg=34.0)
    acts, spr = SB.scene(sim, cam)
    live = SB.take_live()
    # Expect all 6 legends (2 active + 4 waiting in pods) plus live 3D referee = 7 live bodies
    assert len(live) >= 6, f"Waiting pod entrants should be rendered live inside pods, got {len(live)} live items"

    cage, props = SB.scene_props(sim)
    r.render(cam, acts, cage=cage, props=props, sprites=spr, live=live)
    px_chamber = np.frombuffer(r.read_pixels(), dtype=np.uint8).astype(np.float32)
    if shots_dir is not None:
        _save_png(r, size, shots_dir / "wrc19_chamber_pods.png")

    # Verify visual distinction from regular Steel Cage and HIAC
    r.render(cam, acts, cage=True, props=props, sprites=spr, live=live)
    px_cage = np.frombuffer(r.read_pixels(), dtype=np.uint8).astype(np.float32)
    diff_cage = float(np.mean(np.abs(px_chamber - px_cage)))
    assert diff_cage > 3.0, f"Chamber render too close to Steel Cage (diff={diff_cage:.2f})"

    # Advance past the 25s pod timer and confirm Pod 0 opens cleanly!
    for _ in range(25 * 60 + 15):
        sim.step_fixed_tick(sim.clock.tick + 1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        sim.clock.tick += 1
    assert sum(1 for w in sim.wrestlers if w.role == "active") >= 3, "Pod 0 should have opened after 25s"
    assert sum(1 for w in sim.wrestlers if w.role == "pod") <= 3
    print(f"  [PASS] WRC19.1 Elimination Chamber: dome={len(ch[0])}v, glass={len(gl[0])}v, "
          f"live_with_pods={len(live)}, diff_vs_cage={diff_cage:.2f}")


def _check_wrc19_2_atmosphere(ctx, shots_dir: Path | None) -> None:
    import numpy as np
    from render3d import arena, crowd
    from render3d.renderer import Camera, WrestlingRenderer

    # 1. Entrance set includes backlit wide-screen Titantron (tex_id == 2.0)
    pos, nrm, col, uv, tex = arena.build_entrance_set().arrays_tex()
    assert np.any(np.abs(tex - 2.0) < 0.1), "Entrance set missing backlit Titantron (tex=2.0)"

    # 2. Overhead lighting truss & volumetric spotlight beams
    truss = arena.build_lighting_truss().arrays()
    beams = arena.build_volumetric_beams().arrays_tex()
    assert len(truss[0]) > 400, f"Lighting truss geometry too small: {len(truss[0])}"
    assert len(beams[0]) >= 6 * 10 * 6, f"Volumetric beams geometry too small: {len(beams[0])}"

    # 3. Muted realistic crowd shirt palette & animated fan signs
    sats = [(max(c) - min(c)) / max(max(c), 1e-5) for c in crowd.SHIRTS]
    mean_sat = sum(sats) / len(sats)
    assert mean_sat < 0.56, f"Crowd SHIRTS still overly saturated: mean_sat={mean_sat:.3f}"
    signs = crowd.sign_instances()
    assert len(signs) >= 35, f"Expected >=35 crowd fan signs, got {len(signs)}"

    # 4. Render wide entrance/arena view capturing Titantron, truss, beams, muted crowd & waving fan signs
    size = (1280, 720)
    r = WrestlingRenderer(ctx, size=size)
    r.set_ring_theme("wwf")
    assert r.sign_count >= 35, f"Renderer did not initialize fan signs (sign_count={r.sign_count})"
    cam = Camera(target=(-140.0, 0.0, 128.0), azimuth_deg=-26.0, elevation_deg=14.0, half_height=185.0,
                 projection="perspective", fov_deg=40.0)
    r.time = 0.0
    r.excite = 0.85
    r.render(cam, [], cage=False, props=[], sprites=[], live=[])
    px0 = np.frombuffer(r.read_pixels(), dtype=np.uint8).astype(np.float32)
    if shots_dir is not None:
        _save_png(r, size, shots_dir / "wrc19_titantron_crowd.png")

    # Step time and verify crowd & animated fan signs animate cleanly
    r.time = 1.35
    r.render(cam, [], cage=False, props=[], sprites=[], live=[])
    px1 = np.frombuffer(r.read_pixels(), dtype=np.uint8).astype(np.float32)
    anim_diff = float(np.mean(np.abs(px1 - px0)))
    assert anim_diff > 0.15, f"Expected animated crowd & fan signs motion, diff={anim_diff:.4f}"
    print(f"  [PASS] WRC19.2 Arena Atmosphere: truss={len(truss[0])}v, beams={len(beams[0])}v, "
          f"mean_shirt_sat={mean_sat:.2f}, signs={r.sign_count}, anim_diff={anim_diff:.2f}")


def _check_wrc19_3_managers_and_career(ctx, shots_dir: Path | None) -> None:
    import numpy as np
    import match_harness
    match_harness.setup()
    import play3d
    import career3d as C3
    import career_depth as CD
    from render3d import sim_bridge as SB
    from render3d.renderer import Camera, WrestlingRenderer

    # 1. Expanded CAREER_DILEMMAS (>= 15 unique dilemmas, valid formatting)
    assert len(C3.CAREER_DILEMMAS) >= 15, f"Expected >=15 CAREER_DILEMMAS, got {len(C3.CAREER_DILEMMAS)}"
    ids = [d["id"] for d in C3.CAREER_DILEMMAS]
    assert len(set(ids)) == len(ids), "Duplicate dilemma IDs in CAREER_DILEMMAS"
    fmt = {"me": "TEST HERO", "opp": "HULK HOGAN", "partner": "MACHO MAN"}
    for d in C3.CAREER_DILEMMAS:
        assert d["title"].format(**fmt) and d["body"].format(**fmt)
        assert len(d["choices"]) >= 2
        for ch in d["choices"]:
            assert ch["label"].format(**fmt) and ch["headline"].format(**fmt)

    # 2. Choice-driven storyline beats in career_depth
    st = C3.create_legend_career(slot=1, legend_id="undertaker")
    st.manager_id = "PAUL_BEARER"
    d = CD.depth(st)
    d["story"] = {"id": "gold", "beat": 0, "open": 0, "count": 1, "rival": ""}
    rng = random.Random(77)
    # Complete Beat 1 of "gold" (2 wins) -> should queue mid-arc choice-driven storyline dilemma!
    news = CD.after_match(st, won=True, damage_taken=22.0, mode="singles", is_ppv=False, opp_id="hogan", rng=rng)
    assert any("TITLE PICTURE" in ln for ln in news), f"Expected Beat 1 headline, got {news}"
    assert d.get("pending_story_dilemma") == "gold", "Completing Beat 1 should queue choice-driven story dilemma"
    wk_news, story_dil = CD.weekly(st, rng)
    assert story_dil is not None and story_dil.get("kind") == "story", f"Expected story dilemma, got {story_dil}"
    st.pending_dilemma = story_dil
    hl = C3.resolve_dilemma(st, 0)
    assert hl and d["story"].get("branch") == "ladder", f"Story branch not persisted: {d['story']}"

    # 3. All 5 ringside managers render at ringside & react to pins/spots
    sim, sfx = play3d.make_match("undertaker", "hogan", 19, headless=True, mode="singles", cpu_only=True)
    for w in sim.wrestlers:
        if w.control == "P1":
            w.control = "CPU"
    seen_shirts = set()
    for mgr_id in ("ELIZABETH", "JIMMY_HART", "HEENAN", "MR_FUJI", "PAUL_BEARER"):
        st.manager_id = mgr_id
        C3.apply_career_modifiers_to_sim(st, sim, sim.wrestlers[0], sim.wrestlers[1])
        assert sim.career_manager == mgr_id
        act = SB.manager_actor(sim)
        assert act is not None, f"manager_actor returned None for {mgr_id}"
        seen_shirts.add((mgr_id, act.look.shirt, act.look.hair))
        idle_pose = SB.manager_pose(sim, mgr_id)
        # Simulate high-heat big spot and verify pose reacts
        sim.match.atmosphere.heat = 85.0
        hot_pose = SB.manager_pose(sim, mgr_id)
        delta = max(abs(hot_pose["haR"][i] - idle_pose["haR"][i]) for i in range(3))
        assert delta > 1.0, f"Manager {mgr_id} pose did not react to big spot (delta={delta:.2f})"
        sim.match.atmosphere.heat = 10.0

    # Render ringside manager shot (Paul Bearer with Urn + ringside framing) & compare vs no-manager
    size = (1280, 720)
    r = WrestlingRenderer(ctx, size=size)
    r.set_ring_theme("wwf")
    cam = Camera(target=(-62.0, -90.0, 56.0), azimuth_deg=-62.0, elevation_deg=24.0, half_height=135.0,
                 projection="perspective", fov_deg=32.0)

    sim.career_manager = "NONE"
    acts_none, spr_none = SB.scene(sim, cam)
    live_none = SB.take_live()
    cage0, props0 = SB.scene_props(sim)
    r.render(cam, acts_none, cage=cage0, props=props0, sprites=spr_none, live=live_none)
    px_none = np.frombuffer(r.read_pixels(), dtype=np.uint8).astype(np.float32)

    sim.career_manager = "PAUL_BEARER"
    sim.match.atmosphere.heat = 80.0
    acts_mgr, spr_mgr = SB.scene(sim, cam)
    live_mgr = SB.take_live()
    cage1, props1 = SB.scene_props(sim)
    assert any(a.extra.get("role") == "manager" for a in acts_mgr), "Manager actor missing from SB.scene()"
    assert any(p[0] == "weapon" and p[1] == "urn" for p in props1), "Paul Bearer urn prop missing"
    r.render(cam, acts_mgr, cage=cage1, props=props1, sprites=spr_mgr, live=live_mgr)
    px_mgr = np.frombuffer(r.read_pixels(), dtype=np.uint8).astype(np.float32)
    mgr_diff = float(np.mean(np.abs(px_mgr - px_none)))
    assert mgr_diff > 0.25, f"Manager did not visibly render at ringside (diff={mgr_diff:.3f})"
    if shots_dir is not None:
        _save_png(r, size, shots_dir / "wrc19_manager_ringside.png")

    print(f"  [PASS] WRC19.3 Ringside Managers & Career Beats: dilemmas={len(C3.CAREER_DILEMMAS)}, "
          f"managers=5, story_branch={d['story']['branch']}, mgr_visual_diff={mgr_diff:.2f}")


def _check_60fps_budget() -> None:
    import frame_budget as FB

    for mode in ("singles", "chamber"):
        res = FB.measure(mode, (1920, 1080), frames=120, preset="high", warmup=40)
        assert res["p95"] <= 16.67, (
            f"60 fps budget exceeded on 1080p HIGH ({mode}): p95={res['p95']:.2f}ms (p50={res['p50']:.2f}ms)"
        )
        print(f"  [PASS] WRC19 60 FPS Budget 1080p HIGH ({mode}): "
              f"p50={res['p50']:.2f}ms, p95={res['p95']:.2f}ms, avg={res['avg_fps']:.1f} fps")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="", help="Optional output folder for visual sign-off PNGs")
    args = ap.parse_args()
    shots_dir = Path(args.shots) if args.shots else None

    with tempfile.TemporaryDirectory(prefix="fpspw_wrc19_") as tmp:
        os.environ["FPSPW_USER_DIR"] = tmp
        import pygame
        import moderngl
        pygame.init()
        ctx = moderngl.create_standalone_context(require=330)
        print("Running WRC19 Gate (Arena Spectacle & Living Career)...")
        _check_wrc19_1_chamber(ctx, shots_dir)
        _check_wrc19_2_atmosphere(ctx, shots_dir)
        _check_wrc19_3_managers_and_career(ctx, shots_dir)
        ctx.release()
        _check_60fps_budget()
        print("WRC19 GATE PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
