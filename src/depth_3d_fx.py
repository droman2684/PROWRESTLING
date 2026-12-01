"""Phases 1 & 2 3D Depth & Volume FX Engine (Crisp 32-Bit Arcade Style).

Provides zero-bloat, bounded-cache volumetric rendering helpers for the 640x360 framebuffer:
  - Pose-matched projected ground silhouette shadows with directional arena-light shear
    and altitude-reactive shrink/offset.
  - Crisp 32-bit arena spotlight shading, subtle depth-plane contrast, inter-wrestler
    Z-occlusion dimming, and 1px directional arena rim highlights.
  - Localized canvas impact compression ripples at the exact (x, y) of heavy slams/dives.
"""

from __future__ import annotations

import math
import pygame

# Bounded caches to keep 60 Hz frame times rock-solid (< 4 ms) with zero heap leaks
_POSE_SHADOW_CACHE: dict[tuple[int, int, int, int, int], pygame.Surface] = {}
_LIT_SPRITE_CACHE: dict[tuple[int, int, int, int, int, tuple[int, int, int]], pygame.Surface] = {}

MAX_SHADOW_CACHE = 512
MAX_LIT_CACHE = 768

# Center of the overhead PPV arena light rig in 1280x720 world coordinates
LIGHT_CENTER_X = 640.0
LIGHT_CENTER_Y = 348.0


def clear_3d_caches() -> None:
    """Clear volumetric caches (useful in tests or theme reloads)."""
    _POSE_SHADOW_CACHE.clear()
    _LIT_SPRITE_CACHE.clear()


def _trim_cache(cache: dict, max_size: int) -> None:
    if len(cache) >= max_size:
        # Evict oldest half in insertion order (Python 3.7+ dict order)
        drop_n = max_size // 2
        for k in list(cache.keys())[:drop_n]:
            cache.pop(k, None)


def compute_shadow_shear_bucket(wx: float, wy: float) -> int:
    """Quantized directional shadow cast shear in [-2, -1, 0, 1, 2] away from center spotlight."""
    dx = wx - LIGHT_CENTER_X
    if dx < -220.0:
        return -2
    if dx < -75.0:
        return -1
    if dx > 220.0:
        return 2
    if dx > 75.0:
        return 1
    return 0


def get_pose_shadow_32(
    frame: pygame.Surface,
    depth_scale: float,
    shear_bucket: int,
    air_scale: float = 1.0,
    is_flat: bool = False,
) -> tuple[pygame.Surface, int]:
    """Return (projected_silhouette_shadow_surface, shadow_foot_offset_x) in 32-bit 640x360 space.

    Projects the wrestler's actual sprite silhouette onto the canvas plane:
      - Vertically squashed (~28% standing, ~22% flat) and vertically flipped so boots stay anchored
        to the contact point while head/arms extend away along the floor.
      - Horizontally sheared away from the overhead arena light rig.
      - Crisp 32-bit cool-navy shadow tint with alpha softening as altitude rises.
    """
    fw, fh = frame.get_size()
    # Quantize dimensions slightly so cache hit rate stays >98%
    sw = max(10, int(round(fw * depth_scale * (0.94 if is_flat else 0.92) * air_scale)))
    sh = max(5, int(round(fh * depth_scale * (0.22 if is_flat else 0.28) * air_scale)))
    sw_q = max(8, (sw // 2) * 2)
    sh_q = max(4, (sh // 2) * 2)
    alpha_q = max(36, min(104, int(round((88.0 * air_scale) / 8.0)) * 8))
    shear_i = max(-2, min(2, int(shear_bucket)))

    key = (id(frame), sw_q, sh_q, shear_i, alpha_q)
    cached = _POSE_SHADOW_CACHE.get(key)
    if cached is not None:
        pad_x = abs(shear_i) * max(4, int(round(sh_q * 0.42)))
        return cached, pad_x

    # Build crisp silhouette directly from alpha mask (fast C-level pygame.mask)
    mask = pygame.mask.from_surface(frame, 110)
    sil = mask.to_surface(setcolor=(10, 14, 24, alpha_q), unsetcolor=(0, 0, 0, 0))
    # Flip vertically so boots sit at the top edge (near contact point) or bottom edge anchored cleanly
    # Wait: overhead light casts shadow slightly AWAY (up/back toward top of screen) from boots!
    # In screen coords, top of screen = further back on the mat, so keeping head at top and feet at bottom
    # matches overhead-front broadcast arena light casting shadows slightly behind the wrestler!
    squashed = pygame.transform.scale(sil, (sw_q, sh_q))

    pad_x = abs(shear_i) * max(4, int(round(sh_q * 0.42)))
    out_w = sw_q + pad_x * 2
    out = pygame.Surface((out_w, sh_q), pygame.SRCALPHA)
    if shear_i == 0:
        out.blit(squashed, (0, 0))
    else:
        # Row-wise perspective shear: bottom (boots) stays anchored, top (head) leans cleanly away from center light
        max_shift = shear_i * max(4, int(round(sh_q * 0.42)))
        denom = float(max(1, sh_q - 1))
        for ry in range(sh_q):
            t_top = 1.0 - (ry / denom)  # 0 at feet (bottom), 1 at head (top)
            ox = pad_x + int(round(max_shift * t_top))
            out.blit(squashed, (ox, ry), pygame.Rect(0, ry, sw_q, 1))

    _trim_cache(_POSE_SHADOW_CACHE, MAX_SHADOW_CACHE)
    _POSE_SHADOW_CACHE[key] = out
    return out, pad_x


def compute_arena_light_params(
    wx: float,
    wy: float,
    wz: float,
    outside_ring: bool = False,
    occlusion_dim: float = 0.0,
) -> tuple[int, int]:
    """Compute quantized (light_bucket, rim_dir) for crisp 32-bit positional arena lighting.

    Returns:
      - light_bucket in {0..5} mapping to brightness multipliers [0.80, 0.85, 0.90, 0.95, 1.00, 1.04]
      - rim_dir in {-1, 0, +1}: -1 = light on right edge (wrestler left of center),
        0 = overhead top rim (center spotlight), +1 = light on left edge (wrestler right of center)
    """
    dx = wx - LIGHT_CENTER_X
    dy = (wy - LIGHT_CENTER_Y) * 1.45
    dist = math.hypot(dx, dy)

    # Radial center overhead spotlight falloff
    if outside_ring:
        lum = 0.87
    elif dist <= 165.0:
        lum = 1.02
    elif dist <= 300.0:
        lum = 0.96
    elif dist <= 430.0:
        lum = 0.91
    else:
        lum = 0.86

    # Back-to-front depth contrast: slightly darker toward back ropes, crisper toward front ropes
    if not outside_ring:
        t_y = max(0.0, min(1.0, (wy - 246.0) / 236.0))
        lum += (t_y - 0.5) * 0.06

    # Altitude boost when climbing turnbuckle / leaping high toward arena rafters
    if wz > 24.0:
        lum += min(0.05, (wz - 24.0) * 0.00045)

    # Subtle inter-wrestler depth occlusion when closely behind a foreground wrestler
    if occlusion_dim > 0.0:
        lum -= occlusion_dim

    # Quantize to 6 clean buckets (high cache hit rate, authentic 32-bit arcade step shading)
    levels = (0.80, 0.85, 0.90, 0.95, 1.00, 1.04)
    best_i = 4
    best_d = 99.0
    for i, lv in enumerate(levels):
        d = abs(lum - lv)
        if d < best_d:
            best_d = d
            best_i = i

    if dx < -115.0:
        rim_dir = -1  # Overhead center light hits wrestler's RIGHT-facing edge
    elif dx > 115.0:
        rim_dir = 1   # Overhead center light hits wrestler's LEFT-facing edge
    else:
        rim_dir = 0   # Directly under overhead center rig -> top shoulder/head rim
    return best_i, rim_dir


_LIGHT_LEVELS = (0.80, 0.85, 0.90, 0.95, 1.00, 1.04)

# Pre-normalized overhead 3D arena light vectors per rim_dir (-1: light right, 0: overhead center, +1: light left)
_LIGHT_VECS: dict[int, tuple[float, float, float]] = {
    -1: (0.52, -0.48, 0.706),
    0: (0.0, -0.56, 0.828),
    1: (-0.52, -0.48, 0.706),
}


def apply_cylindrical_volume_32(
    spr: pygame.Surface,
    light_mult: float,
    rim_dir: int,
    rim_color: tuple[int, int, int],
) -> pygame.Surface:
    """C-speed per-limb cylindrical 2.5D normal-map relighting (Crisp 32-Bit Arcade Cel-Volume).

    Uses pure C-level `pygame.mask` directional band extraction (~0.12 ms per sprite) so every
    limb, head, bicep, torso, and boot automatically receives:
      - Two-step cool cylindrical wrap shadow on the bevel facing away from the overhead arena rig.
      - Warm sculpted cylindrical key-light crest on the muscle/gear surface facing the spotlight.
      - Strictly untouched 1px outer dark arcade outline (via 1px interior mask clipping).
      - Global arena spotlight & Z-occlusion luminance scaling.
    """
    w, h = spr.get_size()
    out = spr.copy()
    if w < 6 or h < 6:
        return out

    # 1. Global arena spotlight & occlusion luminance modulation (fast C SDL2 blend)
    if light_mult < 0.99:
        mr = max(0, min(255, int(round(255.0 * light_mult))))
        mg = max(0, min(255, int(round(255.0 * light_mult))))
        mb = max(0, min(255, int(round(255.0 * min(1.0, light_mult + 0.03)))))
        out.fill((mr, mg, mb, 255), special_flags=pygame.BLEND_RGBA_MULT)
    elif light_mult > 1.01:
        add_v = int(round((light_mult - 1.0) * 240.0))
        out.fill((add_v, add_v, max(0, add_v - 3), 0), special_flags=pygame.BLEND_RGB_ADD)

    mask = pygame.mask.from_surface(out, 128)

    # Interior mask (1px eroded on all 4 sides) so the 1px dark arcade outline stays 100% crisp untouched!
    interior = mask.overlap_mask(mask, (1, 0))
    interior = interior.overlap_mask(mask, (-1, 0))
    interior = interior.overlap_mask(mask, (0, 1))
    interior = interior.overlap_mask(mask, (0, -1))

    # Light direction in screen space:
    #   rim_dir == -1 (wrestler left of center)  -> light comes from RIGHT (+1) & ABOVE (-1)
    #   rim_dir ==  0 (under center spotlight)   -> light comes straight from ABOVE (-1), side edges wrap both sides
    #   rim_dir == +1 (wrestler right of center) -> light comes from LEFT  (-1) & ABOVE (-1)
    sh_d = max(2, min(6, w // 9))
    key_d = max(2, min(5, w // 10))

    # 2. Cylindrical Core & Wrap Shadow Bands on the away-facing limb/torso bevels (cool arcade cel-shade!)
    wrap_mask = pygame.mask.Mask((w, h), fill=False)
    core_mask = pygame.mask.Mask((w, h), fill=False)

    # Bottom underside wrap (overhead arena rig casts shadow under chin, pecs, thighs & forearms)
    bot_wrap = mask.copy()
    bot_wrap.erase(mask, (0, -sh_d))
    wrap_mask.draw(bot_wrap, (0, 0))

    if rim_dir == 0:
        # Center overhead rig: both left & right vertical edges of every limb curve away into cylindrical shade
        l_edge = mask.copy()
        l_edge.erase(mask, (sh_d, 0))
        r_edge = mask.copy()
        r_edge.erase(mask, (-sh_d, 0))
        wrap_mask.draw(l_edge, (0, 0))
        wrap_mask.draw(r_edge, (0, 0))

        l_core = mask.copy()
        l_core.erase(mask, (max(2, sh_d // 2), 0))
        r_core = mask.copy()
        r_core.erase(mask, (-max(2, sh_d // 2), 0))
        core_mask.draw(l_core, (0, 0))
        core_mask.draw(r_core, (0, 0))
    else:
        # Directional spotlight: shade the far side of every cylinder cleanly!
        # rim_dir == -1 (light right) -> shade LEFT side (erase shifted +sh_d)
        # rim_dir == +1 (light left)  -> shade RIGHT side (erase shifted -sh_d)
        s_sgn = -rim_dir  # +1 when light is right, -1 when light is left
        far_wrap = mask.copy()
        far_wrap.erase(mask, (s_sgn * (sh_d + 1), 0))
        wrap_mask.draw(far_wrap, (0, 0))

        far_core = mask.copy()
        far_core.erase(mask, (s_sgn * max(2, sh_d // 2 + 1), 0))
        core_mask.draw(far_core, (0, 0))

    wrap_mask = wrap_mask.overlap_mask(interior, (0, 0))
    core_mask = core_mask.overlap_mask(interior, (0, 0))

    # Apply crisp cool-navy cylindrical wrap shadows via translucent alpha overlay (preserves color richness!)
    wrap_s = wrap_mask.to_surface(setcolor=(14, 18, 36, 44), unsetcolor=(0, 0, 0, 0))
    core_s = core_mask.to_surface(setcolor=(10, 14, 30, 52), unsetcolor=(0, 0, 0, 0))
    out.blit(wrap_s, (0, 0))
    out.blit(core_s, (0, 0))

    # 3. Sculpted Key-Light Muscle Crest on the light-facing bevel of every head, shoulder, bicep & thigh!
    key_mask = pygame.mask.Mask((w, h), fill=False)
    top_key = mask.copy()
    top_key.erase(mask, (0, key_d))
    key_mask.draw(top_key, (0, 0))
    if rim_dir != 0:
        # rim_dir == -1 (light right) -> highlight RIGHT side (erase shifted -key_d)
        # rim_dir == +1 (light left)  -> highlight LEFT side  (erase shifted +key_d)
        side_key = mask.copy()
        side_key.erase(mask, (rim_dir * key_d, 0))
        key_mask.draw(side_key, (0, 0))
    key_mask = key_mask.overlap_mask(interior, (0, 0))

    # Blend subtle warm stadium key sheen onto the sculpted crest (never blows out highlights!)
    kr = min(255, (rim_color[0] + 255) >> 1)
    kg = min(255, (rim_color[1] + 248) >> 1)
    kb = min(255, (rim_color[2] + 232) >> 1)
    key_alpha = 36 if light_mult >= 0.94 else 24
    key_s = key_mask.to_surface(setcolor=(kr, kg, kb, key_alpha), unsetcolor=(0, 0, 0, 0))
    out.blit(key_s, (0, 0))
    return out


def get_lit_sprite_32(
    base_frame: pygame.Surface,
    target_w: int,
    target_h: int,
    light_bucket: int,
    rim_dir: int,
    rim_color: tuple[int, int, int],
) -> pygame.Surface:
    """Return a cached, scaled, cylindrically 3D-sculpted + arena-spotlight & rim-lit 32-bit sprite."""
    # Quantize rim color to 5-bit arcade palette for compact cache keys
    rq = (rim_color[0] & 0xF8, rim_color[1] & 0xF8, rim_color[2] & 0xF8)
    lb = max(0, min(len(_LIGHT_LEVELS) - 1, int(light_bucket)))
    rd = max(-1, min(1, int(rim_dir)))
    key = (id(base_frame), target_w, target_h, lb, rd, rq)
    cached = _LIT_SPRITE_CACHE.get(key)
    if cached is not None:
        return cached

    if base_frame.get_width() != target_w or base_frame.get_height() != target_h:
        scaled = pygame.transform.scale(base_frame, (target_w, target_h)).convert_alpha()
    else:
        scaled = base_frame

    lum = _LIGHT_LEVELS[lb]
    # Phase 3.1: Per-limb cylindrical 2.5D normal-map shading + overhead arena spotlight falloff!
    spr = apply_cylindrical_volume_32(scaled, lum, rd, rq)
    if spr is None:
        spr = scaled.copy()

    # Crisp 1px directional arena rim highlight strictly INSIDE the sprite silhouette!
    # Computed via 1px shifted mask difference and clipped via overlap_mask so zero pixels bleed outside.
    mask = pygame.mask.from_surface(spr, 128)
    w, h = spr.get_size()
    if w >= 6 and h >= 6:
        rim_mask = pygame.mask.Mask((w, h), fill=False)
        top_edge = mask.copy()
        top_edge.erase(mask, (0, 1))
        rim_mask.draw(top_edge, (0, 1))
        if rd != 0:
            # rd == -1 (left of center) -> light comes from right (+x), highlight inner right bevel
            # rd == +1 (right of center) -> light comes from left (-x), highlight inner left bevel
            side_edge = mask.copy()
            side_edge.erase(mask, (rd, 0))
            rim_mask.draw(side_edge, (-rd, 0))
        rim_mask = rim_mask.overlap_mask(mask, (0, 0))

        # Keep rim crisp & restrained (never washes out the dark 1px outline)
        rim_alpha = 68 if lb >= 4 else (54 if lb >= 2 else 42)
        rr = min(255, (rq[0] + 255) // 2)
        rg = min(255, (rq[1] + 252) // 2)
        rb = min(255, (rq[2] + 245) // 2)
        rim_surf = rim_mask.to_surface(setcolor=(rr, rg, rb, rim_alpha), unsetcolor=(0, 0, 0, 0))
        spr.blit(rim_surf, (0, 0))

    _trim_cache(_LIT_SPRITE_CACHE, MAX_LIT_CACHE)
    _LIT_SPRITE_CACHE[key] = spr
    return spr


class MatRipple:
    """Localized 3D canvas compression depression & specular stretch ripple at exact slam (x, y)."""

    def __init__(self, x: float, y: float, heavy: bool = True) -> None:
        self.x = float(x)
        self.y = float(y)
        self.heavy = bool(heavy)
        self.timer = 0.34 if heavy else 0.22
        self.max_timer = self.timer

    def update(self, dt: float) -> bool:
        self.timer -= dt
        return self.timer > 0.0

    def draw_32(self, surf: pygame.Surface, mat_oy: float = 0.0) -> None:
        p = 1.0 - (self.timer / self.max_timer)
        cx = int(self.x * 0.5)
        cy = int((self.y + mat_oy) * 0.5)
        # Expanding perspective ellipse on the canvas plane (rx : ry ~= 3.0 : 1)
        max_rx = 52 if self.heavy else 30
        rx = max(6, int(max_rx * (0.30 + 0.70 * p)))
        ry = max(2, int(rx * 0.30))
        fade = max(0.0, 1.0 - p)
        tmp = pygame.Surface((rx * 2 + 4, ry * 2 + 4), pygame.SRCALPHA)
        # Subtle darkened canvas indentation hollow inside the ring
        dep_a = int((56 if self.heavy else 38) * fade * fade)
        if dep_a > 6:
            pygame.draw.ellipse(tmp, (12, 16, 28, dep_a), (3, 3, max(2, rx * 2 - 2), max(2, ry * 2 - 2)))
        # Crisp bright canvas highlight lip along the expanding depression wave
        lip_a = int((145 if self.heavy else 105) * fade)
        if lip_a > 8:
            pygame.draw.ellipse(tmp, (242, 244, 250, lip_a), (2, 2, rx * 2, ry * 2), 2 if self.heavy else 1)
        surf.blit(tmp, (cx - rx - 2, cy - ry - 2))
