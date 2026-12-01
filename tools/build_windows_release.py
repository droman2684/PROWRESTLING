"""RC6: Clean Windows Standalone Release Builder & Launcher Packager.

Builds a distributable Windows one-directory standalone package (`dist/FrontPageSportsProWrestling/`)
using PyInstaller (when installed), verifies required assets and entry points, copies a crisp
`launch_game.bat`, and optionally generates a release `.zip` archive or Desktop shortcut.

Usage:
  python tools/build_windows_release.py --dry-run      # Validate manifest & build plan (CI-safe!)
  python tools/build_windows_release.py --zip          # Full PyInstaller --onedir build + ZIP
  python tools/build_windows_release.py --shortcut     # Also create a Windows Desktop shortcut
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

APP_NAME = "FrontPageSportsProWrestling"
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
ASSETS = ROOT / "assets"
DIST_DIR = ROOT / "dist"

REQUIRED_MODULES: tuple[str, ...] = (
    "main.py",
    "app_shell.py",
    "app_paths.py",
    "display_presenter.py",
    "settings_store.py",
    "match_manager.py",
    "match_rating.py",
    "match_rules.py",
    "replay_buffer.py",
    "tournament_mode.py",
    "career_mode.py",
    "hall_of_fame_ui.py",
    "ppv_show_mode.py",
    "commentary.py",
    "arena_atmosphere.py",
    "custom_legends.py",
    "records_exporter.py",
    "select_screen.py",
    "menu_system.py",
    "event_presentation.py",
    "hud_renderer.py",
    "ring.py",
    "roster.py",
    "sfx.py",
)

HIDDEN_IMPORTS: tuple[str, ...] = (
    "pygame",
    "PIL",
    "numpy",
    "app_shell",
    "app_paths",
    "display_presenter",
    "match_rating",
    "match_rules",
    "replay_buffer",
    "tournament_mode",
    "hall_of_fame_ui",
    "ppv_show_mode",
    "commentary",
    "arena_atmosphere",
    "custom_legends",
    "records_exporter",
    # 3D sim style (METHODICAL_GRAPPLE_3D_PLAN.md)
    "moderngl",
    "glcontext",
    "sim_style",
    "sim_grapple",
    "sim_positions",
    "sim_ai",
    "sim_rating",
    "pair_frame",
    "present3d",
    "sim_bodies",
    "play3d",
    "create3d",
    "render3d",
    "render3d.renderer",
    "render3d.rig_solver",
    "render3d.poses",
    "render3d.move_poses",
    "render3d.arena",
    "render3d.crowd",
    "render3d.ropes",
    "render3d.camera",
    "render3d.ring_spec",
    "render3d.appearance",
    "render3d.sim_bridge",
    "render3d.mocap",
    "render3d.feel",
    "render3d.choreo",
)


def validate_release_inputs(root: Path = ROOT) -> dict:
    """Validate that entry point, all required RC1-RC6 modules, and assets/ are present."""
    src_dir = root / "src"
    assets_dir = root / "assets"
    missing_src = [m for m in REQUIRED_MODULES if not (src_dir / m).is_file()]
    asset_files = list(assets_dir.rglob("*")) if assets_dir.is_dir() else []
    png_count = sum(1 for p in asset_files if p.is_file() and p.suffix.lower() == ".png")
    wav_count = sum(1 for p in asset_files if p.is_file() and p.suffix.lower() in (".wav", ".ogg", ".mp3"))
    return {
        "ok": (len(missing_src) == 0 and assets_dir.is_dir() and png_count >= 192),
        "entry": str(src_dir / "main.py"),
        "missing_modules": missing_src,
        "module_count": len(REQUIRED_MODULES) - len(missing_src),
        "assets_png_count": png_count,
        "assets_audio_count": wav_count,
    }


def build_pyinstaller_cmd(root: Path = ROOT, out_dist: Path = DIST_DIR) -> list[str]:
    sep = ";" if os.name == "nt" else ":"
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--name",
        APP_NAME,
        "--paths",
        str(root / "src"),
        "--distpath",
        str(out_dist),
        "--workpath",
        str(root / "build" / "pyinstaller_work"),
        "--specpath",
        str(root / "build"),
        "--add-data",
        f"{root / 'assets'}{sep}assets",
    ]
    ico_p = root / "assets" / "fps_pro_wrestling_2k26.ico"
    if ico_p.is_file():
        cmd.extend(["--icon", str(ico_p)])
    for hi in HIDDEN_IMPORTS:
        cmd.extend(["--hidden-import", hi])
    cmd.append(str(root / "src" / "main.py"))
    return cmd


def create_windows_shortcut(target_exe: Path, shortcut_path: Path, icon_path: Path | None = None) -> bool:
    """Create a standard Windows .lnk Desktop shortcut via PowerShell WScript.Shell."""
    if os.name != "nt" or not target_exe.exists():
        return False
    icon_line = f"$sc.IconLocation = '{str(icon_path)},0'; " if (icon_path is not None and icon_path.exists()) else ""
    ps_script = (
        "$ws = New-Object -ComObject WScript.Shell; "
        f"$sc = $ws.CreateShortcut('{str(shortcut_path)}'); "
        f"$sc.TargetPath = '{str(target_exe)}'; "
        f"$sc.WorkingDirectory = '{str(target_exe.parent)}'; "
        f"{icon_line}"
        "$sc.Description = 'FPS Pro Wrestling 2K26 - 32-Bit Arcade'; "
        "$sc.Save()"
    )
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], capture_output=True, text=True)
    return res.returncode == 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build standalone Windows release of Front Page Sports: Pro Wrestling.")
    parser.add_argument("--dry-run", action="store_true", help="Validate inputs and print the build plan without invoking PyInstaller.")
    parser.add_argument("--zip", action="store_true", help="Archive dist/FrontPageSportsProWrestling into a release ZIP.")
    parser.add_argument("--shortcut", action="store_true", help="Create a Windows Desktop shortcut to the built executable.")
    args = parser.parse_args(argv)

    report = validate_release_inputs(ROOT)
    cmd = build_pyinstaller_cmd(ROOT, DIST_DIR)
    report["pyinstaller_cmd"] = cmd

    if not report["ok"]:
        print(json.dumps(report, indent=2))
        print("ERROR: Missing required modules or assets!", file=sys.stderr)
        return 1

    if args.dry_run:
        print(json.dumps(report, indent=2))
        print("[RELEASE DRY-RUN] All required RC1-RC6 modules and assets verified cleanly!")
        return 0

    res = subprocess.run(cmd, cwd=str(ROOT))
    if res.returncode != 0:
        print("PyInstaller failed. Install it via: .venv\\Scripts\\pip install pyinstaller", file=sys.stderr)
        return res.returncode

    bundle_dir = DIST_DIR / APP_NAME
    bat_src = ROOT / "launch_game.bat"
    if bat_src.is_file() and bundle_dir.is_dir():
        shutil.copy2(bat_src, bundle_dir / "launch_game.bat")

    if args.zip and bundle_dir.is_dir():
        zip_base = DIST_DIR / f"{APP_NAME}_Windows_x64"
        shutil.make_archive(str(zip_base), "zip", str(DIST_DIR), APP_NAME)
        print(f"Created release ZIP: {zip_base}.zip")

    if args.shortcut:
        exe_p = bundle_dir / f"{APP_NAME}.exe"
        ico_p = ROOT / "assets" / "fps_pro_wrestling_2k26.ico"
        desk = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop" / "FPS Pro Wrestling 2K26.lnk"
        if create_windows_shortcut(exe_p, desk, icon_path=ico_p):
            print(f"Created Desktop shortcut: {desk}")

    print(f"Standalone build complete: {bundle_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
