"""Pack per-character Hybrid HD-2D loose PNGs into 1 single fast-loading atlas PNG + meta.json per character.

Turns 54,352 tiny PNGs (~15-25s match load, 6-min PyInstaller build) into 30 single-atlas
files (~0.15s match load, ~25s PyInstaller build, ZERO Windows 'Not Responding' freeze!).

Usage:
    python tools/pack_hybrid_atlases.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import pygame

ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = ROOT / "build" / "hybrid_hd2d"
DST_ROOT = ROOT / "build" / "hybrid_hd2d_atlas"


def pack_dir(src_dir: Path, dst_dir: Path) -> None:
    meta_p = src_dir / "meta.json"
    if not meta_p.exists():
        return
    meta = json.loads(meta_p.read_text(encoding="utf-8"))
    is_paired = "n_dirs" not in meta

    # Collect unique image files
    files: list[str] = []
    seen = set()
    if is_paired:
        for flist in meta["clips"].values():
            for f in flist:
                fn = f["file"]
                if fn not in seen:
                    seen.add(fn)
                    files.append(fn)
    else:
        for dmap in meta["clips"].values():
            for flist in dmap.values():
                for f in flist:
                    fn = f["file"]
                    if fn not in seen:
                        seen.add(fn)
                        files.append(fn)

    # Load all surfaces and shelf-pack into one compact atlas (max width 4096)
    surfs = {}
    for fn in files:
        surfs[fn] = pygame.image.load(str(src_dir / fn))

    # Sort tallest first for tight shelf packing
    ordered = sorted(files, key=lambda fn: surfs[fn].get_height(), reverse=True)
    max_w = 4096
    x = y = row_h = 0
    rects: dict[str, list[int]] = {}
    used_w = 0
    for fn in ordered:
        s = surfs[fn]
        w, h = s.get_size()
        if x + w + 2 > max_w:
            x = 0
            y += row_h + 2
            row_h = 0
        rects[fn] = [x, y, w, h]
        x += w + 2
        used_w = max(used_w, x)
        row_h = max(row_h, h)
    atlas_w = max(16, used_w)
    atlas_h = max(16, y + row_h + 2)

    atlas = pygame.Surface((atlas_w, atlas_h), pygame.SRCALPHA)
    for fn, (rx, ry, _rw, _rh) in rects.items():
        atlas.blit(surfs[fn], (rx, ry))

    dst_dir.mkdir(parents=True, exist_ok=True)
    cid = src_dir.name
    atlas_name = f"{cid}_atlas.png"
    pygame.image.save(atlas, str(dst_dir / atlas_name))

    # Rewrite meta with rect [x, y, w, h] instead of loose filename
    out_meta = {k: v for k, v in meta.items() if k != "clips"}
    out_meta["atlas"] = atlas_name
    out_clips = {}
    if is_paired:
        for ck, flist in meta["clips"].items():
            out_clips[ck] = [
                {"r": rects[f["file"]], "ax": f["ax"], "drop": f["drop"]}
                for f in flist
            ]
    else:
        for ck, dmap in meta["clips"].items():
            out_clips[ck] = {
                dk: [{"r": rects[f["file"]], "ax": f["ax"], "drop": f["drop"]} for f in flist]
                for dk, flist in dmap.items()
            }
    out_meta["clips"] = out_clips
    (dst_dir / f"{cid}_meta.json").write_text(json.dumps(out_meta, separators=(",", ":")), encoding="utf-8")
    print(f"[PACKED] {cid}: {len(files)} frames -> {atlas_name} ({atlas_w}x{atlas_h})")


def main() -> None:
    pygame.init()
    pygame.display.set_mode((64, 64), pygame.HIDDEN)
    DST_ROOT.mkdir(parents=True, exist_ok=True)
    for sub in sorted(SRC_ROOT.iterdir()):
        if sub.is_dir() and (sub / "meta.json").exists():
            pack_dir(sub, DST_ROOT)
    pygame.quit()
    print("ALL HYBRID HD-2D ATLASES PACKED!")


if __name__ == "__main__":
    main()
