"""WRC14.4 / 14.6 Build the release: the PyInstaller app, then the installer zip.

    python tools/package_release.py            # build (PyInstaller) + stage + zip
    python tools/package_release.py --no-build # zip an existing dist/EmpireProWrestling

Before PyInstaller runs, the rig textures are converted to JPEG (build/release_tex/, they have no
alpha; a quarter of the size, no visible change) and the spec bundles those (build/live PNGs stay the
source). Output: dist/EmpireProWrestling-<version>-win64.zip holding EmpireProWrestling/, Install.bat
and install.ps1. Fails if the installed size is 1 GB or more (WRC14.4).
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
LIMIT_BYTES = 1024 ** 3
RELEASE_TEX = ROOT / "build" / "release_tex"


def jpeg_textures() -> int:
    """build/live/*_tex0.png -> build/release_tex/*_tex0.jpg (only when the PNG is newer)."""
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    import pygame
    RELEASE_TEX.mkdir(parents=True, exist_ok=True)
    n = 0
    for png in sorted((ROOT / "build" / "live").glob("*_tex0.png")):
        jpg = RELEASE_TEX / (png.stem + ".jpg")
        if jpg.exists() and jpg.stat().st_mtime_ns >= png.stat().st_mtime_ns:
            continue
        pygame.image.save(pygame.image.load(str(png)), str(jpg))
        n += 1
    return n


def dir_size(p: Path) -> int:
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-build", action="store_true")
    a = ap.parse_args()
    from version import __version__ as ver
    app = ROOT / "dist" / "EmpireProWrestling"
    if not a.no_build:
        print(f"textures: {jpeg_textures()} converted to JPEG")
        subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "EmpireProWrestling.spec"],
                       cwd=str(ROOT), check=True)
    size = dir_size(app)
    print(f"app: {size / 1024 ** 2:.0f} MB")
    if size >= LIMIT_BYTES:
        print("FAIL: the installed game is 1 GB or more")
        return 1
    (app / "VERSION.txt").write_text(ver + "\n", encoding="utf-8")
    out = ROOT / "dist" / f"EmpireProWrestling-{ver}-win64.zip"
    out.unlink(missing_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in sorted(app.rglob("*")):
            if f.is_file():
                z.write(f, Path("EmpireProWrestling") / f.relative_to(app))
        for f in ("install.ps1", "Install.bat"):
            z.write(ROOT / "installer" / f, f)
    print(f"installer: {out.name} {out.stat().st_size / 1024 ** 2:.0f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
