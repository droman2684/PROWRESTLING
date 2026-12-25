"""Play the 3D sim style: the real match simulation (SIM3D) drawn by the real-time 3D renderer.

    .venv\\Scripts\\python src\\play3d.py                     P1 (keyboard / pad) vs CPU singles
    .venv\\Scripts\\python src\\play3d.py --p1 macho --p2 bret
    .venv\\Scripts\\python src\\play3d.py --shots 300,900 --out screenshots/3d/play   headless, scripted P1
    .venv\\Scripts\\python src\\play3d.py --bench 600

Controls are camera-relative: up on the stick walks away from the camera. Buttons use the game's
normal bindings (Z/J punch, X/K kick, C/G grapple, Space/Y run the ropes, E ring exit, F finisher,
V target, Shift guard). F1 toggles the optional HUD bars. Esc quits.

Phase 3 scope: free facing, slower pace, the classic rule set on a square ring. Poses are one
representative pose per state; the timing lock-up (Phase 4) and full move library (Phase 8) come later.
"""
from __future__ import annotations

import math
import os
import sys
import time
from pathlib import Path

try:
    from app_paths import get_resource_root
    ROOT = Path(get_resource_root())
except Exception:
    ROOT = Path(__file__).resolve().parents[1]
_SRC_P = str(ROOT / "src")
if _SRC_P not in sys.path and (ROOT / "src").is_dir():
    sys.path.insert(0, _SRC_P)

DT = 1.0 / 60.0


def _parse(flag, default=None):
    if flag in sys.argv:
        i = sys.argv.index(flag)
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    return default


class _QuietSFX:
    sim_tick = 0
    enabled = False

    def play(self, *a, **k):
        pass

    def __getattr__(self, name):
        return lambda *a, **k: None


MODES = {
    "singles": "SINGLES",
    "tag": "TAG TEAM",
    "cage": "STEEL CAGE",
    "ladder": "LADDER",
    "rumble": "ROYAL RUMBLE",
    "nodq": "NO DQ",
    "lms": "LAST MAN STANDING",
    "fca": "FALLS COUNT ANYWHERE",
    "tables": "TABLES MATCH",
    "hiac": "HELL IN A CELL",
    "triple": "TRIPLE THREAT",
    "fatal4": "FATAL 4-WAY",
    "chamber": "ELIMINATION CHAMBER",
    "survivor": "SURVIVOR SERIES",
    "wargames": "WARGAMES",
}


def match_cfg(mode: str, p1: str, p2: str, rumble_size: int = 20,
              p1_partner: str | None = None, p2_partner: str | None = None,
              rumble_entry: str = "#1 IRONMAN", rumble_interval: str = "30s OFFICIAL",
              rumble_max_active: int = 5, cpu_only: bool = False,
              p2_is_human: bool = False, tag_control_mode: str = "1P_CPU",
              extra_ids: list[str] | None = None, rumble_humans: list[str] | None = None) -> dict:
    from roster import ROSTER, game_ids
    mm = MODES.get(mode, "SINGLES")
    pool = game_ids() or [r["id"] for r in ROSTER]
    ids = [p1, p2]
    if mm == "TAG TEAM":
        used = {p1, p2}
        t1b = p1_partner if (p1_partner and p1_partner not in used) else next((i for i in pool if i not in used), p1)
        used.add(t1b)
        t2b = p2_partner if (p2_partner and p2_partner not in used) else next((i for i in pool if i not in used), p2)
        ids = [p1, t1b, p2, t2b]
    elif mm == "ROYAL RUMBLE":
        ids = [p1]
    elif mm in ("TRIPLE THREAT", "FATAL 4-WAY", "ELIMINATION CHAMBER", "SURVIVOR SERIES", "WARGAMES"):
        want = {"TRIPLE THREAT": 3, "FATAL 4-WAY": 4, "ELIMINATION CHAMBER": 6, "SURVIVOR SERIES": 8, "WARGAMES": 6}[mm]
        ids = [p1, p2]
        for eid in (extra_ids or ()):
            if eid and eid not in ids and len(ids) < want:
                ids.append(eid)
        for cand in pool:
            if cand not in ids and len(ids) < want:
                ids.append(cand)
    return {"roster_ids": ids, "p2_is_human": bool(p2_is_human and not cpu_only), "match_mode": mm, "sim_style": "sim3d",
            # (in an all-CPU match a tag must not hand the partner to a player who is not there)
            "tag_control_mode": "CPU" if cpu_only else str(tag_control_mode or "1P_CPU"), "cpu_only": bool(cpu_only),
            "rumble_size": rumble_size, "rumble_entry": rumble_entry,
            "rumble_interval": rumble_interval, "rumble_max_active": rumble_max_active,
            "rumble_pool": list(pool), "rumble_humans": list(rumble_humans or ())}


def _display_ready() -> bool:
    import pygame
    return bool(pygame.display.get_init() and pygame.display.get_surface() is not None)


def make_match(p1: str, p2: str, seed: int, headless: bool, mode: str = "singles", rumble_size: int = 20,
               ai_difficulty: str = "NORMAL", p1_partner: str | None = None, p2_partner: str | None = None,
               rumble_entry: str = "#1 IRONMAN", rumble_interval: str = "30s OFFICIAL",
               rumble_max_active: int = 5, cpu_only: bool = False, custom_rules=None,
               p2_is_human: bool = False, tag_control_mode: str = "1P_CPU", extra_ids: list[str] | None = None,
               rumble_humans: list[str] | None = None):
    import main
    from ai_brain import normalize_difficulty
    import feel_profile
    feel_profile.apply()                      # CLASSIC (2D pace) or METHODICAL, from game_settings.json
    from render3d import recovery as _RC, sim_bridge as _SB
    _RC.warm_travel()                         # WRC47: once, before the bell
    load_2d = (_SB.PRESENTATION == "sprites" and _display_ready() and not _SB.LIVE_LEGENDS)
    sim = main.MatchSimulation(assets_dir=str(ROOT / "assets"), root_dir=str(ROOT), seed=seed,
                               load_assets=load_2d)
    diff = normalize_difficulty(ai_difficulty)
    sim.ai_difficulty = diff
    sim.match.ai_difficulty = diff
    sfx = _QuietSFX()
    if not headless:
        try:
            sfx = main.SoundBank()
        except Exception:
            sfx = _QuietSFX()
    sim.start_match(
        match_cfg(mode, p1, p2, rumble_size, p1_partner=p1_partner, p2_partner=p2_partner,
                  rumble_entry=rumble_entry, rumble_interval=rumble_interval,
                  rumble_max_active=rumble_max_active, cpu_only=cpu_only,
                  p2_is_human=p2_is_human, tag_control_mode=tag_control_mode, extra_ids=extra_ids,
                  rumble_humans=rumble_humans),
        sfx, seed=seed,
    )
    sim.ai_difficulty = diff
    sim.match.ai_difficulty = diff
    if MODES.get(mode) == "STEEL CAGE":
        sim.rules.win_cage_escape = True          # classic cage: pin him or climb out over the top
    elif MODES.get(mode) == "NO DQ":
        sim.rules.dq_enabled = False
        sim.rules.countout_enabled = False
    if custom_rules is not None:
        from match_rules import MatchRules
        sim.rules = MatchRules.from_dict(custom_rules)
        sim.match.rules = sim.rules
        if sim.rules.starting_momentum > 0.0:
            for _w in sim.wrestlers:
                _w.momentum = max(float(getattr(_w, "momentum", 0.0)), float(sim.rules.starting_momentum))
    import match_modes3d as M3D
    M3D.attach_mode3d(sim)
    import difficulty3d
    difficulty3d.apply(sim, ai_difficulty)        # damage, CPU pace, kick-out windows (human matches only)
    return sim, sfx


def scripted_p1(sim, t: int):
    """Headless stand-in for a player: stalk the opponent, grapple or strike when close."""
    p1 = sim.wrestlers[0]
    p2 = sim.wrestlers[1]
    dx, dy = p2.x - p1.x, p2.y - p1.y
    d = math.hypot(dx, dy) or 1.0
    mx, my = (dx / d, dy / d) if d > 75.0 else (0.0, 0.0)
    if p2.state == "down" and d < 110 and t % 120 == 0:
        sim.push_edge("P1", "X", mx, my)
    elif d < 110 and t % 100 == 50:
        sim.push_edge("P1", ("X", "A", "B")[(t // 100) % 3], mx, my)
    elif t % 700 == 350:
        sim.push_edge("P1", "Y", -mx, -my)
    return (mx, my, False)


def run_headless(shots, out_prefix, size, bench, p1, p2, seed, mode="singles", rumble_size=20, cpu_p1=False, ring="wwf",
                 hud=False):
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    import moderngl
    import pygame
    from render3d.camera import CameraDirector
    from render3d.renderer import WrestlingRenderer
    from render3d import sim_bridge as SB

    pygame.init()
    sim, sfx = make_match(p1, p2, seed, headless=True, mode=mode, rumble_size=rumble_size)
    if cpu_p1:
        for w in sim.wrestlers:
            if w.control == "P1":
                w.control = "CPU"
    ctx = moderngl.create_standalone_context(require=330)
    r = WrestlingRenderer(ctx, size=size)
    r.set_ring_theme(ring)
    director = CameraDirector(aspect=size[0] / size[1])
    director.snap(SB.focus_points(sim))
    Path(out_prefix).parent.mkdir(parents=True, exist_ok=True)
    last = max(shots) if shots else bench
    times = []
    for f in range(last + 1):
        held = (0.0, 0.0, False) if cpu_p1 else scripted_p1(sim, f)
        sim.step_fixed_tick(sim.clock.tick + 1, held, (0.0, 0.0, False), sfx)
        sim.clock.tick += 1
        SB.feed_ropes(r.ropes, sim)
        r.update(DT)
        cam = director.update(DT, SB.focus_points(sim))
        t0 = time.perf_counter()
        cage, props = SB.scene_props(sim)
        acts, spr = SB.scene(sim, cam)
        r.render(SB.kicked_camera(cam), acts, cage=cage, props=props, sprites=spr, live=SB.take_live())
        ov = pygame.Surface(size, pygame.SRCALPHA)
        drew_ov = SB.draw_count_overlay(ov, sim, cam)
        drew_ov = SB.draw_result_overlay(ov, sim) or drew_ov
        if hud and f in shots:                     # WRC9.5: the broadcast HUD as the game draws it
            from render3d.broadcast3d import draw_broadcast_overlay
            import present_voice as _PV
            draw_broadcast_overlay(ov, sim, f * DT, commentary_enabled=True)
            _PV.draw(ov, sim)
            drew_ov = True
        if hud:
            import present_voice as _PV
            _PV.tick(sim, None, DT)
        if drew_ov:
            r.draw_overlay(ov)
        if bench:
            ctx.finish()
            times.append(time.perf_counter() - t0)
        if f in shots:
            surf = pygame.transform.flip(pygame.image.frombytes(r.read_pixels(), size, "RGB"), False, True)
            path = f"{out_prefix}_{f:05d}.png"
            pygame.image.save(surf, path)
            w1, w2 = sim.wrestlers[:2]
            print(f"saved {path}  P1 {w1.state} dmg {w1.damage:.0f}  P2 {w2.state} dmg {w2.damage:.0f}")
    if times:
        times = times[30:] or times
        avg = sum(times) / len(times) * 1000.0
        print(f"bench: {len(times)} frames  avg {avg:.2f} ms ({1000.0 / avg:.0f} fps)  worst {max(times) * 1000:.2f} ms")


def run_window(size, p1, p2, seed, max_frames=0, mode="singles", rumble_size=20, cpu_p1=False, ring="wwf",
               ai_difficulty="NORMAL", p1_partner=None, p2_partner=None, result_out=None):
    import moderngl
    import pygame
    from render3d.camera import CameraDirector
    from render3d.renderer import WrestlingRenderer
    from render3d import sim_bridge as SB
    from sim_core import read_gamepad_axes_clean

    pygame.init()
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE)
    pygame.display.set_mode(size, pygame.OPENGL | pygame.DOUBLEBUF)
    pygame.display.set_caption("Empire Sports Pro Wrestling 3D")
    ctx = moderngl.create_context()
    sim, sfx = make_match(p1, p2, seed, headless=False, mode=mode, rumble_size=rumble_size,
                          ai_difficulty=ai_difficulty, p1_partner=p1_partner, p2_partner=p2_partner, cpu_only=cpu_p1)
    import audio3d as _A3
    _A3.apply(sfx)
    import crowd3d as _C3
    sim._crowd3d = _C3.CrowdMood(sfx)
    import prototype as _PR
    _PR.LIVE_CROWD_AUDIO = True
    _PR.set_live_crowd_bed(sfx, True)
    if cpu_p1:
        for w in sim.wrestlers:
            if w.control == "P1":
                w.control = "CPU"
    def _loading(frac, legend):
        pygame.event.pump()                       # keep the window responsive while loading
        ctx.screen.use()
        ctx.clear(0.04, 0.04, 0.06)
        w0, h0 = size[0] // 3, 18
        x0, y0 = (size[0] - w0) // 2, size[1] // 2
        ctx.enable_only(0)
        ctx.scissor = (x0, y0, w0, h0)
        ctx.clear(0.25, 0.25, 0.3)
        ctx.scissor = (x0, y0, max(1, int(w0 * frac)), h0)
        ctx.clear(0.95, 0.8, 0.15)
        ctx.scissor = None
        pygame.display.set_caption(f"Empire Sports Pro Wrestling 3D   loading {legend} ... {int(frac * 100)}%")
        pygame.display.flip()
    _loading(0.0, "wrestlers")
    SB.preload_rigs(sim, _loading)
    r = WrestlingRenderer(ctx, size=size)
    r.set_ring_theme(ring)
    from render3d import camera as _cam
    director = CameraDirector(aspect=size[0] / size[1], zoom_preset=_cam.saved_zoom(), angle=_cam.saved_angle())
    director.snap(SB.focus_points(sim))
    binds = sim.bindings
    pad = None
    if pygame.joystick.get_count() > 0:
        pad = pygame.joystick.Joystick(0)
        pad.init()
    overlay = pygame.Surface(size, pygame.SRCALPHA)
    show_hud = False          # Phase 6: no HUD by default; F1 shows broadcast bars
    clock = pygame.time.Clock()
    acc = 0.0
    fps_t, frames = time.perf_counter(), 0
    running = True
    while running:
        dt = clock.tick(144) / 1000.0
        keys = pygame.key.get_pressed()
        kx = (1.0 if (keys[pygame.K_d] or keys[pygame.K_RIGHT]) else 0.0) - (1.0 if (keys[pygame.K_a] or keys[pygame.K_LEFT]) else 0.0)
        ky = (1.0 if (keys[pygame.K_s] or keys[pygame.K_DOWN]) else 0.0) - (1.0 if (keys[pygame.K_w] or keys[pygame.K_UP]) else 0.0)
        if pad is not None:
            px, py, _active = read_gamepad_axes_clean(pad, binds.deadzone)
            if abs(px) + abs(py) > abs(kx) + abs(ky):
                kx, ky = px, py
        mx, my = SB.stick_to_sim(kx, ky, director.cam)
        guard = binds.is_guard_held(keys, "P1")
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT or (ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE):
                running = False
            elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_F1:
                show_hud = not show_hud
            elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_F2:
                director.cycle_zoom()
            elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_F3:
                r.cycle_visual_style()
            elif ev.type == pygame.KEYDOWN:
                act = binds.action_for_p1_key(ev.key)
                if act and act != "GUARD":
                    sim.push_edge("P1", act, mx, my)
            elif ev.type == pygame.JOYBUTTONDOWN:
                act = binds.action_for_pad_button(ev.button)
                if act and act not in ("BACK", "START"):
                    sim.push_edge("P1", act, mx, my)
        import sim_style as _ssty
        import sim_grapple as _sg
        acc += min(dt, 0.1) * _ssty.SIM3D_TIME_SCALE * _sg.presentation_time_scale(sim)
        while acc >= DT:
            sim.step_fixed_tick(sim.clock.tick + 1, (mx, my, guard), (0.0, 0.0, False), sfx)
            sim.clock.tick += 1
            SB.feed_ropes(r.ropes, sim)
            r.update(DT)
            director.update(DT, SB.focus_points(sim))
            acc -= DT
        from render3d import feel as _feel
        excite_val = min(1.0, 0.3 + sum(w.damage for w in sim.wrestlers[:2]) / 160.0 + 0.5 * _feel.crowd_excite())
        _cm = getattr(sim, "_crowd3d", None)
        if _cm is not None:
            excite_val = _cm.update(sim, sfx, dt, excite_val + _cm.heat_baseline(sim))
        r.excite = excite_val
        r.pop = _feel.crowd_pop()
        sfx.update(dt, crowd_excitement=excite_val)
        cage, props = SB.scene_props(sim)
        acts, spr = SB.scene(sim, director.cam)
        r.render(SB.kicked_camera(director.cam), acts, target=ctx.screen, cage=cage, props=props, sprites=spr,
                 live=SB.take_live())
        overlay.fill((0, 0, 0, 0))
        drew = SB.draw_count_overlay(overlay, sim, director.cam)
        if "prototype" in sys.modules and overlay.get_size() == (1280, 720):
            from render3d import hud3d
            hud3d.draw(overlay, sim, time.perf_counter())
            drew = True
        comm = getattr(sim, "commentary", None)
        if comm is not None and hasattr(comm, "draw_3d"):
            drew = comm.draw_3d(overlay) or drew
        atmo = getattr(sim, "atmosphere", None)
        if atmo is not None and hasattr(atmo, "draw_chant_3d"):
            drew = atmo.draw_chant_3d(overlay) or drew
        drew = SB.draw_result_overlay(overlay, sim) or drew
        if show_hud:
            SB.draw_hud_bars(overlay, sim)
            drew = True
        if drew:
            r.draw_overlay(overlay, target=ctx.screen)
        pygame.display.flip()
        frames += 1
        if max_frames:
            max_frames -= 1
            running = running and max_frames > 0
        now = time.perf_counter()
        if now - fps_t >= 0.5:
            w1, w2 = sim.wrestlers[:2]
            pygame.display.set_caption(
                f"Empire Sports Pro Wrestling 3D   {w1.name} vs {w2.name}   {frames / (now - fps_t):.0f} fps   (F1: HUD)"
                + ("   |  A punch  B kick  Y ropes  X lock-up (mash; A/B/X, stick+A/B/X, Y whip)  X on a downed man: cover"
                   if "prototype" in sys.modules else "")
                + ("   MATCH OVER" if sim.match.is_victory else ""))
            fps_t, frames = now, 0
    if result_out:
        import json as _json
        winner = getattr(sim.match, "winner", None)
        rating = getattr(sim.match, "sim_rating", None)
        out_payload = {
            "completed": bool(getattr(sim.match, "is_victory", False)),
            "winner_id": str(getattr(winner, "roster_id", "")) if winner is not None else "",
            "winner_name": str(getattr(winner, "name", "")) if winner is not None else "",
            "stars": round(float(getattr(rating, "stars", 3.5)), 2) if rating is not None else 3.5,
            "method": str(getattr(sim.match, "banner_text", "") or "Pinfall"),
            "duration_s": round(float(getattr(sim, "match_elapsed", 0.0)), 1),
        }
        try:
            Path(result_out).write_text(_json.dumps(out_payload, indent=2), encoding="utf-8")
        except Exception:
            pass
    pygame.quit()


def main():
    w, h = (int(v) for v in _parse("--size", "1280x720").split("x"))
    p1, p2 = _parse("--p1", "hogan"), _parse("--p2", "warrior")
    seed = int(_parse("--seed", "7"))
    shots, bench = _parse("--shots"), _parse("--bench")
    mode = _parse("--mode", "singles")
    if "--proto" in sys.argv:
        import prototype
        prototype.install()
    if "--proto" in sys.argv and "--sprites" in sys.argv:
        from render3d import choreo
        choreo.BODY_SLAM_STYLE = ""          # the baked sprite frames use the original slam
        choreo._CACHE.clear()
    if "--proto" in sys.argv and "--sprites" not in sys.argv:
        # the prototype draws Hogan and Warrior as live skinned models (--sprites: pre-rendered frames)
        from render3d import sim_bridge as SB
        from render3d.live_rig import LIVE_DIR
        SB.LIVE_LEGENDS = {q.stem for q in LIVE_DIR.glob("*.npz")}
        prototype.allow_legends(SB.LIVE_LEGENDS)
        missing = [lg for lg in (p1, p2) if lg not in SB.LIVE_LEGENDS]
        if missing:
            print(f"no live model for {', '.join(missing)} (have: {', '.join(sorted(SB.LIVE_LEGENDS))})")
            return
    rsize = int(_parse("--rumble-size", "20"))
    ring = _parse("--ring", "wwf")
    diff = _parse("--difficulty", "NORMAL")
    p1p = _parse("--p1-partner", None)
    p2p = _parse("--p2-partner", None)
    res_out = _parse("--result-out", None)
    if shots or bench:
        run_headless([int(s) for s in shots.split(",")] if shots else [], _parse("--out", "screenshots/3d/play"),
                     (w, h), int(bench or 0), p1, p2, seed, mode=mode, rumble_size=rsize, cpu_p1="--cpu" in sys.argv,
                     ring=ring)
    else:
        run_window((w, h), p1, p2, seed, int(_parse("--frames", "0")), mode=mode, rumble_size=rsize,
                   cpu_p1="--cpu" in sys.argv, ring=ring, ai_difficulty=diff,
                   p1_partner=p1p, p2_partner=p2p, result_out=res_out)


if __name__ == "__main__":
    main()
