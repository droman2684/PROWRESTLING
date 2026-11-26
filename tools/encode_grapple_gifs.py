"""Encode real-time (30 fps) and 0.25x slow-motion (15 fps = 0.25x of 60 Hz) animated GIF clips
from captured 60 Hz in-engine PNG frame sequences using Pillow (`PIL`).

Run with the Pillow-equipped Python interpreter:
  D:\\FrontPageSportsProWrestling\\research\\wrestlefest_audio\\.venv\\Scripts\\python.exe tools/encode_grapple_gifs.py
"""

from __future__ import annotations

import glob
import os
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEQ_ROOT = os.path.join(ROOT, "research", "high_damage_grapple_v2", "visual_qa", "clip_frames")
MED_CLIP_DIR = os.path.join(ROOT, "research", "medium_grapple_v2", "visual_qa", "clips")
HIGH_CLIP_DIR = os.path.join(ROOT, "research", "high_damage_grapple_v2", "visual_qa", "clips")

CLIPS = [
    ("vertical_suplex_similar_R", MED_CLIP_DIR, "vertical_suplex"),
    ("piledriver_similar_R",      MED_CLIP_DIR, "piledriver"),
    ("headbutt_similar_R",        MED_CLIP_DIR, "headbutt"),
    ("powerbomb_similar_R",       HIGH_CLIP_DIR, "powerbomb"),
    ("spinebuster_similar_R",     HIGH_CLIP_DIR, "spinebuster"),
    ("swinging_neckbreaker_similar_R", HIGH_CLIP_DIR, "swinging_neckbreaker"),
]


def _encode_gif(png_paths: list[str], out_path: str, step: int, frame_ms: int, end_hold_ms: int) -> tuple[int, int]:
    selected = png_paths[::step]
    if selected[-1] != png_paths[-1]:
        selected.append(png_paths[-1])
    frames = []
    for p in selected:
        im = Image.open(p).convert("RGB")
        # Crisp arcade pixel art: adaptive 256-color palette without muddy dithering
        pal = im.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        frames.append(pal)
    durations = [frame_ms] * len(frames)
    durations[-1] = end_hold_ms
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    frames[0].save(
        out_path,
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )
    return len(frames), os.path.getsize(out_path)


def main() -> None:
    for folder, out_dir, slug in CLIPS:
        src_dir = os.path.join(SEQ_ROOT, folder)
        pngs = sorted(glob.glob(os.path.join(src_dir, "f_*.png")))
        if not pngs:
            raise FileNotFoundError(f"Missing frame sequence in {src_dir}")
        rt_out = os.path.join(out_dir, f"{slug}_realtime.gif")
        sm_out = os.path.join(out_dir, f"{slug}_slowmo_025x.gif")
        n_rt, b_rt = _encode_gif(pngs, rt_out, step=2, frame_ms=33, end_hold_ms=500)
        n_sm, b_sm = _encode_gif(pngs, sm_out, step=1, frame_ms=67, end_hold_ms=650)
        print(f"{slug:22s} | src={len(pngs):2d}f | realtime={n_rt:2d}f ({b_rt//1024:4d} KB) | 0.25x={n_sm:2d}f ({b_sm//1024:4d} KB)")


if __name__ == "__main__":
    main()
