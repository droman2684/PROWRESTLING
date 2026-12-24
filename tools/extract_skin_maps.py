"""WRC43.3: the surface detail of the wrestlers' own models, for the game's live figures.

Every source GLB holds three pictures: colour (already in the game as <id>_tex0.png), a normal map (muscle relief,
veins, folds, laces) and a roughness/metal map (which parts are matte skin, shiny vinyl or a metal buckle). This packs
the last two into one 2048x2048 picture per wrestler, build/live/<id>_surf.png:
    R, G = normal x, y     B = roughness     A = 255 - metal
The source of each wrestler is found by comparing the colour pictures, not by file name: a map is only any use on the
exact model (and texture layout) that it was painted for.

Usage: .venv\\Scripts\\python tools\\extract_skin_maps.py [--dry] [id ...]
"""
from __future__ import annotations

import io
import json
import os
import struct
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import numpy as np
import pygame

ROOT = Path(__file__).resolve().parents[1]
LIVE = ROOT / "build" / "live"
SOURCES = [ROOT / "refs" / "models", Path.home() / "Downloads" / "Wrestler Models" / "3D"]
SIZE = 2048
MAX_DIFF = 9.0          # mean colour difference (0..255) of the 64x64 thumbnails that still counts as the same picture


def glb_images(path: Path) -> dict[str, bytes]:
    with open(path, "rb") as f:
        f.read(12)
        n, _ = struct.unpack("<II", f.read(8))
        j = json.loads(f.read(n))
        n2, _ = struct.unpack("<II", f.read(8))
        blob = f.read(n2)
    out = {}
    m = (j.get("materials") or [{}])[0]
    pbr = m.get("pbrMetallicRoughness", {})
    for name, t in (("color", pbr.get("baseColorTexture")), ("normal", m.get("normalTexture")),
                    ("mr", pbr.get("metallicRoughnessTexture"))):
        if t is not None:
            bv = j["bufferViews"][j["images"][j["textures"][t["index"]]["source"]]["bufferView"]]
            o = bv.get("byteOffset", 0)
            out[name] = blob[o:o + bv["byteLength"]]
    return out


def surf(data) -> pygame.Surface:
    return pygame.image.load(io.BytesIO(data) if isinstance(data, bytes) else str(data))


def thumb(s: pygame.Surface) -> np.ndarray:
    s = pygame.transform.smoothscale(s.convert_alpha() if s.get_bitsize() == 32 else s.convert(24), (64, 64))
    return pygame.surfarray.array3d(s).astype(np.float32)


def shrink(a: np.ndarray, size: int) -> np.ndarray:
    k = a.shape[0] // size
    if k <= 1:
        return a
    return a[:size * k, :size * k].reshape(size, k, size, k, -1).mean(axis=(1, 3))


def pack(imgs: dict[str, bytes]) -> pygame.Surface:
    n = pygame.surfarray.array3d(surf(imgs["normal"])).astype(np.float32) / 127.5 - 1.0
    n = shrink(n, SIZE)
    n /= np.maximum(1e-6, np.linalg.norm(n, axis=2, keepdims=True))
    mr = shrink(pygame.surfarray.array3d(surf(imgs["mr"])).astype(np.float32), SIZE)
    if mr.shape[0] != n.shape[0]:
        k = n.shape[0] // mr.shape[0]
        mr = mr.repeat(k, 0).repeat(k, 1)
    out = pygame.Surface(n.shape[:2], pygame.SRCALPHA, 32)
    px = pygame.surfarray.pixels3d(out)
    px[..., :2] = np.clip(np.rint((n[..., :2] + 1.0) * 127.5), 0, 255)
    px[..., 2] = np.clip(np.rint(mr[..., 1]), 0, 255)
    del px
    al = pygame.surfarray.pixels_alpha(out)
    al[...] = np.clip(np.rint(255.0 - mr[..., 2]), 0, 255)
    del al
    return out


def _source(p: Path):
    im = glb_images(p)
    return (p, thumb(surf(im["color"]))) if {"color", "normal", "mr"} <= set(im) else None


def _one(job) -> str:
    tex, src, dry = job
    lid = tex.name.split("_tex0")[0]
    t = thumb(surf(tex))
    d, p = min(((float(np.abs(t - s).mean()), q) for q, s in src), key=lambda x: x[0])
    if d > MAX_DIFF:
        return f"{lid:14s} NO SOURCE (nearest {p.name}, difference {d:.1f})"
    line = f"{lid:14s} <- {p.name} (difference {d:.1f})"
    if not dry:
        out = LIVE / f"{lid}_surf.png"
        pygame.image.save(pack(glb_images(p)), str(out))
        line += f"  {out.stat().st_size / 1e6:.1f} MB"
    return line


def main() -> int:
    dry = "--dry" in sys.argv
    want = [a for a in sys.argv[1:] if not a.startswith("--")]
    texs = [t for t in sorted(LIVE.glob("*_tex0.*")) if not want or t.name.split("_tex0")[0] in want]
    with ProcessPoolExecutor(5, initializer=_window) as ex:
        src = [s for s in ex.map(_source, [p for d in SOURCES for p in sorted(d.glob("*.glb"))]) if s]
        for line in ex.map(_one, [(t, src, dry) for t in texs]):
            print(line, flush=True)
    return 0


def _window() -> None:
    pygame.display.set_mode((1, 1))


if __name__ == "__main__":
    sys.exit(main())
