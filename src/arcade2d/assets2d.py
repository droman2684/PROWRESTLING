"""Fast Single-Atlas Fighter & 3D-Lit Stadium Plate Asset Manager for Pure 2D HD Arcade Engine."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pygame

from sim_style import CENTER_X, CENTER_Y, PX_PER_IN


def _arcade2d_root() -> Path:
    try:
        from app_paths import get_resource_root
        return Path(get_resource_root()) / "build" / "arcade2d"
    except Exception:
        return Path(__file__).resolve().parents[2] / "build" / "arcade2d"


# Promotion rope colors (top, mid, bot) matching each baked 3D stadium theme
THEME_ROPE_COLORS: Dict[str, Tuple[Tuple[int, int, int], ...]] = {
    "wwf": ((214, 42, 50), (242, 246, 252), (42, 102, 214)),
    "wcw": ((228, 192, 48), (228, 192, 48), (228, 192, 48)),
    "nwo": ((236, 238, 244), (36, 38, 46), (236, 238, 244)),
    "ecw": ((32, 34, 42), (214, 42, 50), (32, 34, 42)),
    "tna": ((222, 52, 48), (242, 244, 248), (222, 52, 48)),
    "aew": ((28, 30, 38), (28, 30, 38), (28, 30, 38)),
}


class ArenaAssets2D:
    """Loads pre-rendered 3D-lit 1280x720 stadium plates (3 crowd cheer frames) + exact `arena_spec.json`."""

    def __init__(self) -> None:
        self.root = _arcade2d_root() / "arenas"
        self.spec: dict = json.loads((self.root / "arena_spec.json").read_text(encoding="utf-8"))
        self._plates: Dict[str, List[pygame.Surface]] = {}
        self._ent_plates: Dict[str, List[pygame.Surface]] = {}

        # Precompute exact bilinear mat projection corners from arena_spec.json
        cm = self.spec["corners_mat"]
        self.tl = cm["TL"]
        self.tr = cm["TR"]
        self.br = cm["BR"]
        self.bl = cm["BL"]
        self.ring_half_in = float(self.spec["ring_half_in"])
        self.mat_h_in = float(self.spec["mat_h_in"])
        self.px_per_in_z = float(self.spec["wrestler_72in_px"]) / 72.0
        # Exact 1:1 match to 3D EmpireProWrestling.exe wrestler-to-ring scale:
        # wrestler_72in_px (326.61) / baked_fighter_h (257.38) = 1.27
        self.sprite_scale = 1.27
        self.azimuth_deg = float(self.spec.get("camera", {}).get("azimuth_deg", -90.0))

    def get_plates(self, theme: str) -> List[pygame.Surface]:
        tk = (theme or "wwf").lower()
        if tk not in THEME_ROPE_COLORS:
            tk = "wwf"
        if tk in self._plates:
            return self._plates[tk]
        frames = []
        for i in range(3):
            p = self.root / f"{tk}_{i}.png"
            if p.exists():
                frames.append(pygame.image.load(str(p)).convert())
        if not frames:
            s = pygame.Surface((1280, 720)).convert()
            s.fill((14, 18, 32))
            frames = [s]
        self._plates[tk] = frames
        return frames

    def get_entrance_plates(self, theme: str) -> List[pygame.Surface]:
        tk = (theme or "wwf").lower()
        if tk not in THEME_ROPE_COLORS:
            tk = "wwf"
        if tk in self._ent_plates:
            return self._ent_plates[tk]
        frames = []
        for i in range(2):
            p = self.root / f"{tk}_entrance_{i}.png"
            if p.exists():
                frames.append(pygame.image.load(str(p)).convert())
        if not frames:
            frames = self.get_plates(tk)
        self._ent_plates[tk] = frames
        return frames

    def sim_to_screen(self, x_px: float, y_px: float, z_px: float = 0.0, outside: bool = False) -> Tuple[float, float, float]:
        """Exact 1:1 projection of `SquareRing` sim coordinates into the baked 1280x720 3D stadium plate.

        Returns `(sx, sy, depth_scale)`.
        """
        # Convert sim pixels -> 3D ring inches (x: -H..+H left-to-right, y: -H..+H front-to-back)
        x_in = (float(x_px) - CENTER_X) / PX_PER_IN
        y_in = -(float(y_px) - CENTER_Y) / PX_PER_IN
        z_in = float(z_px) / PX_PER_IN

        u = (x_in + self.ring_half_in) / (2.0 * self.ring_half_in)  # 0 = left rope, 1 = right rope
        v = (self.ring_half_in - y_in) / (2.0 * self.ring_half_in)  # 0 = far rope (TL-TR), 1 = near rope (BL-BR)

        # Bilinear interpolation across exact projected mat corners (works outside 0..1 for ringside too!)
        tx = self.tl[0] + (self.tr[0] - self.tl[0]) * u
        ty = self.tl[1] + (self.tr[1] - self.tl[1]) * u
        bx = self.bl[0] + (self.br[0] - self.bl[0]) * u
        by = self.bl[1] + (self.br[1] - self.bl[1]) * u
        sx = tx + (bx - tx) * v
        sy = ty + (by - ty) * v

        # Ringside floor sits MAT_H (44 in) below the ring canvas
        if outside:
            sy += self.mat_h_in * self.px_per_in_z
        sy -= z_in * self.px_per_in_z

        # Subtle authentic WrestleFest perspective scale (0.92 at back ropes -> 1.10 at front ropes)
        depth_sc = max(0.86, min(1.16, 0.92 + 0.18 * v))
        return sx, sy, depth_sc


class FighterBank2D:
    """Instant single-atlas loader (<0.12s per wrestler) with clean Left/Right mirroring."""

    def __init__(self) -> None:
        self.root = _arcade2d_root() / "fighters"
        self._cache: Dict[str, Optional[dict]] = {}

    def has_fighter(self, cid: str) -> bool:
        return (self.root / f"{cid}_meta.json").exists()

    def ensure_loaded(self, cid: str) -> Optional[dict]:
        if cid in self._cache:
            return self._cache[cid]
        mp = self.root / f"{cid}_meta.json"
        if not mp.exists():
            self._cache[cid] = None
            return None
        meta = json.loads(mp.read_text(encoding="utf-8"))
        atlas = pygame.image.load(str(self.root / meta["atlas"])).convert_alpha()
        clips_r: Dict[str, List[Tuple[pygame.Surface, float, float]]] = {}
        clips_l: Dict[str, List[Tuple[pygame.Surface, float, float]]] = {}
        for ck, flist in meta["clips"].items():
            rl, ll = [], []
            for f in flist:
                sub = atlas.subsurface(pygame.Rect(f["r"]))
                ax, ay = float(f["ax"]), float(f["ay"])
                w = sub.get_width()
                rl.append((sub, ax, ay))
                ll.append((pygame.transform.flip(sub, True, False), float(w) - ax, ay))
            clips_r[ck] = rl
            clips_l[ck] = ll
        entry = {"R": clips_r, "L": clips_l, "_atlas": atlas}
        self._cache[cid] = entry
        return entry

    def get_frame(self, cid: str, clip: str, phase: float, facing_right: bool) -> Optional[Tuple[pygame.Surface, float, float]]:
        entry = self.ensure_loaded(cid)
        if entry is None:
            return None
        side = entry["R"] if facing_right else entry["L"]
        frames = side.get(clip) or side["idle"]
        idx = int(max(0.0, min(0.9999, phase)) * len(frames))
        return frames[idx]
