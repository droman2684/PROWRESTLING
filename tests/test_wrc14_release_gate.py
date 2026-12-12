"""WRC14 release gate: graphics presets, the slim build, the ready marker, the installer.

14.3 HIGH / LOW presets: saved in game_settings.json (a temp copy here, never the player's), offered in
     Settings > GRAPHICS, and the renderer is made from them. LOW: no MSAA, a 1024 shadow map, the 3D
     scene at 720p at most (stretched; the HUD stays sharp), 60 % of the crowd. Integrated graphics
     start on LOW; a renderer the GPU refuses falls back to LOW without closing the game.
14.4 the build: the spec leaves out the archived HD-2D atlas and the player's recoloured attire
     textures and ships JPEG rig textures, which the game loads when there is no PNG; a built app
     (dist/EmpireProWrestling, when present) is under 1 GB.
14.5 the game writes FPSPW_READY_FILE on its first title frame (tools/load_budget.py --exe times it).
14.6 install.ps1: installs, upgrades without touching saves or leaving stale files, uninstalls.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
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


def test_presets():
    import audio3d
    import graphics_preset as GP
    import settings3d
    tmp = Path(tempfile.mkdtemp(prefix="wrc14_gfx_"))
    real = audio3d._settings_path
    audio3d._settings_path = lambda: tmp / "game_settings.json"
    try:
        (tmp / "game_settings.json").write_text(json.dumps({"master_volume": 0.5}), encoding="utf-8")
        assert GP.current() == "high" and GP.saved() is None
        GP.save("low")
        data = json.loads((tmp / "game_settings.json").read_text(encoding="utf-8"))
        assert data["graphics_preset"] == "low" and data["master_volume"] == 0.5, data
        assert GP.current() == "low"
        # Settings > GRAPHICS cycles the preset and saves it
        scr = settings3d.SettingsScreen()
        rows = scr.rows()
        keys = [r["key"] for r in rows]
        assert "graphics_preset" in keys, keys
        scr.cursor = keys.index("graphics_preset")
        scr.handle("right")
        assert GP.current() == "high"
        scr.handle("right")
        assert GP.current() == "low"
        # the renderer follows the preset
        import moderngl
        ctx = moderngl.create_standalone_context(require=330)
        r = GP.make_renderer(ctx, (320, 180))
        assert r.samples == 0 and r.shadow_tex.size == (1024, 1024), (r.samples, r.shadow_tex.size)
        assert GP.started_with() == "low"
        r2 = GP.make_renderer(ctx, (320, 180), "high")
        assert r2.samples == 4 and r2.shadow_tex.size == (2048, 2048)
        # LOW draws the 3D scene at 720p at most and stretches it to the window, with a lighter crowd
        lo = GP.make_renderer(ctx, (1920, 1080), "low")
        hi = GP.make_renderer(ctx, (1920, 1080), "high")
        assert lo.size == (1280, 720) and lo.out_size == (1920, 1080) and hi.size == (1920, 1080), (lo.size, hi.size)
        assert 0.4 * hi.crowd_count < lo.crowd_count < 0.8 * hi.crowd_count, (lo.crowd_count, hi.crowd_count)
        lo.resize((2560, 1440))
        assert lo.size == (1280, 720) and lo.out_size == (2560, 1440)
        tex = ctx.texture((640, 360), 3)
        fbo = ctx.framebuffer([tex])
        from render3d.renderer import Camera
        lo.resize((640, 360))
        lo.set_max_render_height(180)
        assert lo.size == (320, 180)
        lo.render(Camera(target=(0.0, 0.0, 40.0), azimuth_deg=-60.0, elevation_deg=30.0, half_height=200.0), [], target=fbo)
        px = fbo.read(components=3)
        assert len(px) == 640 * 360 * 3 and max(px) > 40, "the scaled scene did not reach the window"
        # never saved: integrated graphics start on LOW, a discrete card on HIGH
        (tmp / "game_settings.json").write_text("{}", encoding="utf-8")
        for name, want in (("Intel(R) UHD Graphics 770", True), ("AMD Radeon(TM) Graphics", True),
                           ("NVIDIA GeForce RTX 5060/PCIe/SSE2", False), ("AMD Radeon RX 6600", False),
                           ("Intel(R) Arc(TM) A770 Graphics", False)):
            assert GP.is_integrated(name) == want, name
        class FakeCtx:
            info = {"GL_RENDERER": "Intel(R) Iris(R) Xe Graphics"}
        assert GP.current(FakeCtx()) == "low" and GP.current() == "high"
        # a renderer the GPU refuses (MSAA, a big shadow map) falls back to LOW; the game keeps running
        from render3d import renderer as RR
        Real = RR.WrestlingRenderer

        class Picky(Real):
            def __init__(self, ctx_, size=(1280, 720), samples=4, shadow_size=2048):
                if samples > 0:
                    raise moderngl.Error("MSAA renderbuffer refused")
                super().__init__(ctx_, size, samples, shadow_size)
        RR.WrestlingRenderer = Picky
        try:
            fb = GP.make_renderer(ctx, (320, 180), "high")
        finally:
            RR.WrestlingRenderer = Real
        assert fb.samples == 0 and fb.graphics_preset == "low" and "FELL BACK" in GP.FALLBACK_NOTE, GP.FALLBACK_NOTE
        GP.FALLBACK_NOTE = ""
        ctx.release()
    finally:
        audio3d._settings_path = real
        shutil.rmtree(tmp, ignore_errors=True)
    src = (ROOT / "src" / "exhibition3d.py").read_text(encoding="utf-8")
    assert "_GP.make_renderer(ctx, SIZE)" in src, "the game does not make its renderer from the preset"
    print("presets OK")


def test_jpeg_textures():
    import pygame
    from render3d import live_rig as LR
    tmp = Path(tempfile.mkdtemp(prefix="wrc14_tex_"))
    real = LR.LIVE_DIR
    try:
        png = real / "hogan_tex0.png"
        surf = pygame.image.load(str(png))
        small = pygame.transform.smoothscale(surf, (256, 256))
        pygame.image.save(small, str(tmp / "hogan_tex0.jpg"))
        LR.LIVE_DIR = tmp
        assert LR.tex_path("hogan").suffix == ".jpg"
        back = pygame.image.load(str(LR.tex_path("hogan")))
        assert back.get_size() == (256, 256)
        LR.LIVE_DIR = real
        assert LR.tex_path("hogan").suffix == ".png"           # the dev tree keeps the PNG
    finally:
        LR.LIVE_DIR = real
        shutil.rmtree(tmp, ignore_errors=True)
    print("JPEG textures OK")


def test_spec_and_build():
    spec = (ROOT / "EmpireProWrestling.spec").read_text(encoding="utf-8")
    assert '"hybrid_hd2d_atlas"' not in spec.split("datas = [", 1)[1].split("]", 1)[0], "the HD-2D atlas is bundled"
    assert "release_tex" in spec and "_derived_" in spec and "attire_" not in spec.replace("recoloured attire", "")
    app = ROOT / "dist" / "EmpireProWrestling"
    if not (app / "EmpireProWrestling.exe").exists():
        print("  (no built app in dist/: build checks skipped; tools/package_release.py builds it)")
        return
    size = sum(f.stat().st_size for f in app.rglob("*") if f.is_file())
    print(f"  built app {size / 1024 ** 2:.0f} MB")
    assert size < 1024 ** 3, f"the installed game is {size / 1024 ** 3:.2f} GB"
    live = app / "_internal" / "build" / "live"
    assert not (app / "_internal" / "build" / "hybrid_hd2d_atlas").exists()
    assert list(live.glob("*_tex0.jpg")) and not list(live.glob("*_tex0.png"))
    assert not list((live / "cache").glob("attire_*"))
    print("spec and build OK")


def test_ready_marker():
    marker = Path(tempfile.mkdtemp(prefix="wrc14_ready_")) / "ready.txt"
    env = dict(os.environ, FPSPW_READY_FILE=str(marker), SDL_VIDEO_WINDOW_POS="-4000,40")
    env.pop("SDL_VIDEODRIVER", None)                 # the game needs a real GL window
    t0 = time.perf_counter()
    p = subprocess.Popen([sys.executable, str(ROOT / "src" / "exhibition3d.py")], cwd=str(ROOT), env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        while time.perf_counter() - t0 < 90 and not marker.exists() and p.poll() is None:
            time.sleep(0.05)
        assert marker.exists(), f"no ready marker (exit code {p.poll()})"
        secs = float(marker.read_text(encoding="utf-8").strip() or 0)
        print(f"  first title frame after {secs:.2f} s in game ({time.perf_counter() - t0:.2f} s from launch)")
    finally:
        p.kill()
        p.wait(timeout=20)
    print("ready marker OK")


def _ps(args):
    return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", *args],
                          capture_output=True, text=True, timeout=120)


def test_installer():
    if os.name != "nt":
        print("  (installer is Windows-only)")
        return
    tmp = Path(tempfile.mkdtemp(prefix="wrc14_inst_"))
    try:
        pkg, dest = tmp / "pkg", tmp / "dest"
        app = pkg / "EmpireProWrestling"
        (app / "_internal").mkdir(parents=True)
        (app / "EmpireProWrestling.exe").write_bytes(b"MZ fake")
        (app / "_internal" / "old.dat").write_text("v1", encoding="utf-8")
        (app / "VERSION.txt").write_text("1.0\n", encoding="utf-8")
        for f in ("install.ps1", "Install.bat"):
            shutil.copy(ROOT / "installer" / f, pkg / f)
        r = _ps([str(pkg / "install.ps1"), "-Dest", str(dest), "-NoShortcuts", "-Quiet"])
        assert r.returncode == 0, r.stdout + r.stderr
        assert (dest / "EmpireProWrestling.exe").exists() and (dest / "_internal" / "old.dat").exists()
        assert (dest / "Uninstall.bat").exists() and (dest / "uninstall.ps1").exists()
        # the player saves and plays; an upgrade keeps that and drops files the new version lacks
        (dest / "game_settings.json").write_text('{"graphics_preset": "low"}', encoding="utf-8")
        (dest / "federation_save.json").write_text('{"week": 9}', encoding="utf-8")
        (app / "_internal" / "old.dat").unlink()
        (app / "_internal" / "new.dat").write_text("v2", encoding="utf-8")
        (app / "VERSION.txt").write_text("2.0\n", encoding="utf-8")
        r = _ps([str(pkg / "install.ps1"), "-Dest", str(dest), "-NoShortcuts", "-Quiet"])
        assert r.returncode == 0, r.stdout + r.stderr
        assert not (dest / "_internal" / "old.dat").exists() and (dest / "_internal" / "new.dat").exists()
        assert (dest / "VERSION.txt").read_text(encoding="utf-8").strip() == "2.0"
        assert "low" in (dest / "game_settings.json").read_text(encoding="utf-8")
        assert "9" in (dest / "federation_save.json").read_text(encoding="utf-8")
        # uninstall: the program goes, the saves stay
        r = _ps([str(dest / "uninstall.ps1"), "-Uninstall", "-Dest", str(dest), "-NoShortcuts", "-Quiet"])
        assert r.returncode == 0, r.stdout + r.stderr
        assert not (dest / "_internal").exists() and not (dest / "EmpireProWrestling.exe").exists()
        assert (dest / "game_settings.json").exists() and (dest / "federation_save.json").exists()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("installer OK")


if __name__ == "__main__":
    test_presets()
    test_jpeg_textures()
    test_spec_and_build()
    test_ready_marker()
    test_installer()
    print("WRC14 release passed")
