"""Import Dan's 16 studio A-pose legend renders into rigged build/live/<id>.npz + _tex0.png
and studio menu portraits (hero_<id>.png, card_<id>.png) — ZERO Meshy tokens needed!

Orthographically projects each high-res A-pose image onto a matched-build 24-bone Mixamo
wrestler mesh, with clean background removal, edge-color bleed, and solid-hair back-of-head
UV mapping so all 82 clips / 466 frames bake sharply through `bake_arcade2d_fighters.py`.
"""
from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import pygame

ROOT = Path(__file__).resolve().parents[1]
LIVE_DIR = ROOT / "build" / "live"
SPR_DIR = ROOT / "build" / "sprites"
CACHE_DIR = ROOT / "assets" / "ui3d" / "menu_cache"
UPLOAD_DIR = Path(
    r"C:\Users\droma\.gemini\antigravity-cli\brain\f2ef4968-e866-4378-881b-b7ee7a57c723\.user_uploaded"
)

# (legend_id, uploaded_index, donor_build_id, height_scale)
LEGENDS_16 = [
    ("yokozuna",        0,  "bundy",      1.04),
    ("nash",            1,  "undertaker", 1.04),
    ("hall",            2,  "razor",      1.00),
    ("sting",           3,  "bret",       1.01),
    ("flair",           4,  "perfect",    0.99),
    ("luger",           5,  "warrior",    1.01),
    ("goldust",         6,  "undertaker", 1.00),
    ("sid",             7,  "warrior",    1.05),
    ("tatanka",         8,  "tito",       1.00),
    ("hollywood_hogan", 9,  "hogan",      1.00),
    ("diesel",          10, "undertaker", 1.04),
    ("earthquake",      11, "bundy",      1.03),
    ("bulldog",         12, "warrior",    0.98),
    ("slaughter",       13, "bossman",    1.02),
    ("jake",            14, "rude",       1.02),
    ("andre",           15, "bundy",      1.12),
]


def _segment_and_crop(img_path: Path) -> tuple[np.ndarray, np.ndarray]:
    """Segment wrestler from uniform studio gray background, crop tightly, and return (rgba_cutout, rgb_bled)."""
    surf = pygame.image.load(str(img_path)).convert_alpha()
    w, h = surf.get_size()
    rgb = np.transpose(pygame.surfarray.array3d(surf), (1, 0, 2)).copy()  # (H, W, 3)

    # Sample uniform studio background from the 4 corners
    corners = np.concatenate([
        rgb[:16, :16].reshape(-1, 3),
        rgb[:16, -16:].reshape(-1, 3),
        rgb[-16:, :16].reshape(-1, 3),
        rgb[-16:, -16:].reshape(-1, 3),
    ], axis=0).astype(np.float32)
    bg = np.median(corners, axis=0)

    diff = np.linalg.norm(rgb.astype(np.float32) - bg[None, None, :], axis=2)
    # Flood-fill background from image border (threshold 30 removes studio shadow halo while keeping interior white attire!)
    is_bg_cand = diff < 30.0
    bg_mask = np.zeros((h, w), dtype=bool)
    from collections import deque
    q = deque()
    for x in range(w):
        if is_bg_cand[0, x]:
            bg_mask[0, x] = True
            q.append((0, x))
        if is_bg_cand[h - 1, x]:
            bg_mask[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if is_bg_cand[y, 0] and not bg_mask[y, 0]:
            bg_mask[y, 0] = True
            q.append((y, 0))
        if is_bg_cand[y, w - 1] and not bg_mask[y, w - 1]:
            bg_mask[y, w - 1] = True
            q.append((y, w - 1))
    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not bg_mask[ny, nx] and is_bg_cand[ny, nx]:
                bg_mask[ny, nx] = True
                q.append((ny, nx))

    fg = ~bg_mask
    # Erode fg by 2px for texture bleed so NO anti-aliased gray rim pixel is ever bled outward!
    fg_inner = fg.copy()
    for _ in range(2):
        up = np.pad(fg_inner[1:, :], ((0, 1), (0, 0)), constant_values=False)
        dn = np.pad(fg_inner[:-1, :], ((1, 0), (0, 0)), constant_values=False)
        lt = np.pad(fg_inner[:, 1:], ((0, 0), (0, 1)), constant_values=False)
        rt = np.pad(fg_inner[:, :-1], ((0, 0), (1, 0)), constant_values=False)
        fg_inner = fg_inner & up & dn & lt & rt
    ys, xs = np.where(fg)
    y0, y1 = max(0, int(ys.min()) - 2), min(h, int(ys.max()) + 3)
    x0, x1 = max(0, int(xs.min()) - 2), min(w, int(xs.max()) + 3)
    rgb_c = rgb[y0:y1, x0:x1]
    fg_c = fg[y0:y1, x0:x1]
    fgi_c = fg_inner[y0:y1, x0:x1]

    # Cutout RGBA for studio menu hero/card portraits
    rgba = np.zeros((rgb_c.shape[0], rgb_c.shape[1], 4), dtype=np.uint8)
    rgba[:, :, :3] = rgb_c
    rgba[:, :, 3] = np.where(fg_c, 255, 0).astype(np.uint8)

    # Full 100% nearest-foreground bleed (downsampled to 512x512 first for blazing speed -> ZERO gray pixels anywhere!)
    th, tw = 512, 512
    idx_y = np.linspace(0, rgb_c.shape[0] - 1, th).astype(np.int32)
    idx_x = np.linspace(0, rgb_c.shape[1] - 1, tw).astype(np.int32)
    bled = rgb_c[idx_y][:, idx_x].copy()
    filled = fgi_c[idx_y][:, idx_x].copy()
    while not filled.all():
        src_b = bled.copy()
        src_f = filled.copy()
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            sy0, sy1 = max(0, -dy), th - max(0, dy)
            sx0, sx1 = max(0, -dx), tw - max(0, dx)
            ty0, ty1 = max(0, dy), th - max(0, -dy)
            tx0, tx1 = max(0, dx), tw - max(0, -dx)
            take = (~filled[ty0:ty1, tx0:tx1]) & src_f[sy0:sy1, sx0:sx1]
            bled[ty0:ty1, tx0:tx1][take] = src_b[sy0:sy1, sx0:sx1][take]
            filled[ty0:ty1, tx0:tx1][take] = True
    return rgba, bled


def _save_np_rgba(arr: np.ndarray, out_p: Path) -> None:
    h, w, _ = arr.shape
    surf = pygame.image.frombuffer(arr.tobytes(), (w, h), "RGBA")
    pygame.image.save(surf, str(out_p))


def _save_np_rgb(arr: np.ndarray, out_p: Path) -> None:
    h, w, _ = arr.shape
    surf = pygame.image.frombuffer(arr.tobytes(), (w, h), "RGB")
    pygame.image.save(surf, str(out_p))


def import_one(lid: str, up_idx: int, donor: str, h_scale: float) -> None:
    src_img = UPLOAD_DIR / f"uploaded_media_{up_idx}_1796448305307.jpg"
    assert src_img.exists(), f"Missing uploaded image: {src_img}"

    rgba_cut, rgb_bled = _segment_and_crop(src_img)

    # 1. Save edge-bled studio texture (resized to crisp 1024x1024 for fast GPU mipmapping)
    bh, bw, _ = rgb_bled.shape
    tex_s = pygame.transform.smoothscale(pygame.image.frombuffer(rgb_bled.tobytes(), (bw, bh), "RGB"), (1024, 1024))
    pygame.image.save(tex_s, str(LIVE_DIR / f"{lid}_tex0.png"))

    # 2. Save crisp studio menu portraits (hero_<lid>.png & card_<lid>.png)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    ch, cw, _ = rgba_cut.shape
    cut_s = pygame.image.frombuffer(rgba_cut.tobytes(), (cw, ch), "RGBA")
    hero_s = pygame.Surface((380, 560), pygame.SRCALPHA)
    sc_h = min(356.0 / max(1, cw), 532.0 / max(1, ch))
    sw_h, sh_h = max(1, int(cw * sc_h)), max(1, int(ch * sc_h))
    hero_s.blit(pygame.transform.smoothscale(cut_s, (sw_h, sh_h)), ((380 - sw_h) // 2, 548 - sh_h))
    pygame.image.save(hero_s, str(CACHE_DIR / f"hero_{lid}.png"))

    card_s = pygame.Surface((260, 260))
    card_s.fill((16, 26, 48))
    sc_c = min(236.0 / max(1, cw), 246.0 / max(1, ch))
    sw_c, sh_c = max(1, int(cw * sc_c)), max(1, int(ch * sc_c))
    card_s.blit(pygame.transform.smoothscale(cut_s, (sw_c, sh_c)), ((260 - sw_c) // 2, 254 - sh_c))
    pygame.image.save(card_s, str(CACHE_DIR / f"card_{lid}.png"))

    # 3. Orthographically project donor rigged .npz vertices onto our tightly-cropped A-pose texture!
    donor_npz = np.load(str(LIVE_DIR / f"{donor}.npz"), allow_pickle=True)
    data = {k: donor_npz[k].copy() for k in donor_npz.files}
    pos = data["pos"].astype(np.float32)
    nrm = data["nrm"].astype(np.float32)

    xmin, xmax = float(pos[:, 0].min()), float(pos[:, 0].max())
    zmin, zmax = float(pos[:, 2].min()), float(pos[:, 2].max())
    u = np.clip((pos[:, 0] - xmin) / max(1e-4, xmax - xmin), 0.005, 0.995)
    v = np.clip((pos[:, 2] - zmin) / max(1e-4, zmax - zmin), 0.005, 0.995)

    # Back-of-head vertices sample top-center hair instead of showing a face on the back of the head!
    back_head = (nrm[:, 1] > 0.25) & (v > 0.855)
    u[back_head] = 0.50 + (u[back_head] - 0.50) * 0.25
    v[back_head] = 0.965

    data["uv"] = np.stack([u, v], axis=1).astype(np.float32)
    if abs(h_scale - 1.0) > 1e-3:
        data["pos"] = (pos * np.float32(h_scale)).astype(np.float32)
        rest = data["rest"].copy()
        rest[:, :3, 3] *= float(h_scale)
        data["rest"] = rest

    np.savez_compressed(str(LIVE_DIR / f"{lid}.npz"), **data)

    # 4. Copy donor poses JSON
    d_pose = SPR_DIR / f"{donor}_poses.json"
    if d_pose.exists():
        shutil.copy2(d_pose, SPR_DIR / f"{lid}_poses.json")

    print(f"[IMPORTED LEGEND] {lid:16s} <- image_{up_idx:02d} (donor={donor:10s}, crop={cw}x{ch})")


def main() -> None:
    pygame.init()
    pygame.display.set_mode((64, 64), pygame.HIDDEN)
    for lid, idx, donor, hsc in LEGENDS_16:
        import_one(lid, idx, donor, hsc)
    pygame.quit()
    print("=== ALL 16 UPLOADED LEGENDS IMPORTED SUCCESSFULLY ===")


if __name__ == "__main__":
    main()
