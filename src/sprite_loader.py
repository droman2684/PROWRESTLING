"""Spotless chroma-keying, auto grid-line removal, and foot-anchored Fire Pro sprite loader."""
import os
import pygame


def _strip_detected_grid_lines(rgba: pygame.Surface) -> None:
    """Detect exact dark horizontal/vertical grid lines on a sheet and paint them chroma-green."""
    w, h = rgba.get_size()
    bg_sample = rgba.get_at((12, 12))

    # Find horizontal lines where >70% of sampled pixels across width are very dark
    dark_rows = []
    for y in range(h):
        dark = 0
        total = 0
        for x in range(16, w - 16, 12):
            r, g, b, _ = rgba.get_at((x, y))
            total += 1
            if r < 38 and g < 48 and b < 38:
                dark += 1
        if total and (dark / total) > 0.65:
            dark_rows.append(y)

    # Find vertical lines where >70% of sampled pixels down height are very dark
    dark_cols = []
    for x in range(w):
        dark = 0
        total = 0
        for y in range(16, h - 16, 12):
            r, g, b, _ = rgba.get_at((x, y))
            total += 1
            if r < 38 and g < 48 and b < 38:
                dark += 1
        if total and (dark / total) > 0.65:
            dark_cols.append(x)

    for y in dark_rows:
        pygame.draw.rect(rgba, bg_sample, (0, max(0, y - 3), w, 7))
    for x in dark_cols:
        pygame.draw.rect(rgba, bg_sample, (max(0, x - 3), 0, 7, h))
    # Also wipe outer 4px border frame if present
    pygame.draw.rect(rgba, bg_sample, (0, 0, w, 5))
    pygame.draw.rect(rgba, bg_sample, (0, h - 5, w, 5))
    pygame.draw.rect(rgba, bg_sample, (0, 0, 5, h))
    pygame.draw.rect(rgba, bg_sample, (w - 5, 0, 5, h))


def _key_out_chroma_green_global(
    sheet: pygame.Surface,
    strip_grid: bool = False,
    preserve_bright_green: bool = False,
) -> tuple[pygame.Surface, int, int]:
    """Globally remove ALL chroma-green background (including enclosed gaps between limbs/boots)."""
    w, h = sheet.get_size()
    rgba = sheet.convert_alpha()
    if strip_grid:
        _strip_detected_grid_lines(rgba)

    buf = bytearray(pygame.image.tobytes(rgba, "RGBA"))
    corners = [(12, 12), (w - 13, 12), (12, h - 13), (w - 13, h - 13)]
    bg_r = sum(buf[(y * w + x) * 4] for x, y in corners) // 4
    bg_g = sum(buf[(y * w + x) * 4 + 1] for x, y in corners) // 4
    bg_b = sum(buf[(y * w + x) * 4 + 2] for x, y in corners) // 4

    # Pass 1: Global chroma-green removal (strict distance check when wrestler wears bright green gear like John Cena!)
    total_px = w * h
    for idx in range(total_px):
        o = idx * 4
        r, g, b = buf[o], buf[o + 1], buf[o + 2]
        dr, dg, db = r - bg_r, g - bg_g, b - bg_b
        dist2 = dr * dr + dg * dg + db * db
        if preserve_bright_green:
            if dist2 <= 46 * 46 and (g - r) >= 18:
                buf[o + 3] = 0
        else:
            if (dist2 <= 46 * 46 and (g - r) >= 18) or ((g - r) >= 28 and (g - b) >= 16 and g >= 70):
                buf[o + 3] = 0

    # Pass 2: 2-pass edge fringe cleanup & green de-spill on pixels adjacent to transparency
    for _ in range(2):
        to_clear = []
        for y in range(1, h - 1):
            row_off = y * w
            for x in range(1, w - 1):
                idx = row_off + x
                o = idx * 4
                if buf[o + 3] == 0:
                    continue
                if (
                    buf[(idx - 1) * 4 + 3] == 0
                    or buf[(idx + 1) * 4 + 3] == 0
                    or buf[(idx - w) * 4 + 3] == 0
                    or buf[(idx + w) * 4 + 3] == 0
                ):
                    r, g, b = buf[o], buf[o + 1], buf[o + 2]
                    dr, dg, db = r - bg_r, g - bg_g, b - bg_b
                    if preserve_bright_green:
                        if (dr * dr + dg * dg + db * db) <= 68 * 68 and (g - r) >= 14 and (g - b) >= 8:
                            to_clear.append(o)
                    elif (g - r) >= 14 and (g - b) >= 8:
                        to_clear.append(o)
                    elif g > max(r, b) + 4:
                        # Neutralize any subtle green spill along dark outlines
                        buf[o + 1] = max(r, b)
        for o in to_clear:
            buf[o + 3] = 0

    return pygame.image.frombytes(bytes(buf), (w, h), "RGBA"), w, h


def _compute_foot_anchor_x(surf: pygame.Surface) -> int:
    """Compute horizontal center-of-mass of the bottom 18% of opaque pixels to stop foot jitter."""
    w, h = surf.get_size()
    if w <= 2 or h <= 2:
        return w // 2
    y_start = max(0, int(h * 0.82))
    xs = 0
    cnt = 0
    for y in range(y_start, h):
        for x in range(w):
            if surf.get_at((x, y))[3] > 128:
                xs += x
                cnt += 1
    return (xs // cnt) if cnt > 0 else (w // 2)


def _trim_and_scale(keyed: pygame.Surface, rc: pygame.Rect, scale: float) -> tuple[pygame.Surface, int]:
    """Crop a figure, strip tiny stray specks, scale smoothly, and compute its foot anchor X."""
    sub = pygame.Surface((rc.w, rc.h), pygame.SRCALPHA)
    sub.blit(keyed, (0, 0), rc)

    # Remove tiny isolated stray dots (< 12x12) so zero noise floats around sprites
    mask = pygame.mask.from_surface(sub, threshold=128)
    comps = mask.get_bounding_rects()
    if len(comps) > 1:
        main_rects = [c for c in comps if c.w * c.h >= 240]
        if main_rects:
            union = main_rects[0].copy()
            for c in main_rects[1:]:
                union.union_ip(c)
            cleaned = pygame.Surface((union.w, union.h), pygame.SRCALPHA)
            cleaned.blit(sub, (0, 0), union)
            sub = cleaned

    nw = max(1, int(round(sub.get_width() * scale)))
    nh = max(1, int(round(sub.get_height() * scale)))
    scaled = pygame.transform.smoothscale(sub, (nw, nh))
    foot_x = _compute_foot_anchor_x(scaled)
    return scaled, foot_x


def _extract_grid_15(
    sheet_path: str,
    scale: float | None = None,
    target_height: int = 186,
    strip_grid: bool = False,
    fixed_cells: bool = False,
) -> tuple[list[list[tuple[pygame.Surface, int]]], float]:
    """Slice a 3x5 Fire Pro sheet into cleanly cropped (Surface, foot_x) pairs."""
    if not os.path.exists(sheet_path):
        raise FileNotFoundError(f"Sprite sheet not found: {sheet_path}")

    raw = pygame.image.load(sheet_path)
    keyed, w, h = _key_out_chroma_green_global(raw, strip_grid=strip_grid)

    if fixed_cells:
        cw = w / 5.0
        ch = h / 3.0
        rows: list[list[pygame.Rect]] = []
        for ridx in range(3):
            row_rects: list[pygame.Rect] = []
            y0 = int(round(ridx * ch))
            y1 = int(round((ridx + 1) * ch))
            for cidx in range(5):
                x0 = int(round(cidx * cw))
                x1 = int(round((cidx + 1) * cw))
                # Inset 4px when grid lines were stripped so zero border artifacts remain
                pad = 6 if strip_grid else 2
                cell_rect = pygame.Rect(x0 + pad, y0 + pad, max(1, x1 - x0 - pad * 2), max(1, y1 - y0 - pad * 2))
                cell = keyed.subsurface(cell_rect)
                bbox = cell.get_bounding_rect(min_alpha=128)
                if bbox.w > 0 and bbox.h > 0:
                    row_rects.append(pygame.Rect(cell_rect.x + bbox.x, cell_rect.y + bbox.y, bbox.w, bbox.h))
                else:
                    row_rects.append(pygame.Rect(x0, y0, 16, 16))
            rows.append(row_rects)
    else:
        row_bands = [(0, 276), (276, 526), (526, h)]
        rows = []
        for y0, y1 in row_bands:
            band = keyed.subsurface(pygame.Rect(0, y0, w, y1 - y0))
            mask = pygame.mask.from_surface(band, threshold=128)
            rects = [pygame.Rect(r.x, r.y + y0, r.w, r.h) for r in mask.get_bounding_rects() if r.w >= 26 and r.h >= 26]
            merged: list[pygame.Rect] = []
            for r in sorted(rects, key=lambda rc: rc.w * rc.h, reverse=True):
                expanded = r.inflate(6, 6)
                hit_idx = None
                for i, m in enumerate(merged):
                    if m.colliderect(expanded):
                        hit_idx = i
                        break
                if hit_idx is not None:
                    merged[hit_idx] = merged[hit_idx].union(r)
                else:
                    merged.append(r.copy())
            merged = sorted(merged, key=lambda rc: rc.w * rc.h, reverse=True)[:5]
            merged.sort(key=lambda rc: rc.centerx)
            rows.append(merged)

    if scale is None:
        idle_h = rows[0][0].h if rows and rows[0] else 230
        scale = target_height / float(idle_h)

    grid: list[list[tuple[pygame.Surface, int]]] = []
    for ridx in range(3):
        grid.append([_trim_and_scale(keyed, rc, scale) for rc in rows[ridx]])
    return grid, scale


def _pair_flips(items: list[tuple[pygame.Surface, int]]) -> dict:
    """Store (Surface, anchor_x) for both R and horizontally flipped L facings."""
    r_list = items
    l_list = [(pygame.transform.flip(s, True, False), s.get_width() - fx) for s, fx in items]
    return {"R": r_list, "L": l_list}


def load_all_animations(assets_dir: str, target_height: int = 186) -> tuple[dict, dict]:
    """Load spotless foot-anchored solo & paired Fire Pro animations for the entire roster."""
    from roster import ROSTER

    solo_anims: dict = {}
    scales: dict[str, float] = {}

    for entry in ROSTER:
        wid = entry["id"]
        base_path = os.path.join(assets_dir, entry["sheet"])
        base_grid, scale = _extract_grid_15(base_path, target_height=entry["height"])
        scales[wid] = scale
        b0, b1, b2 = base_grid[0], base_grid[1], base_grid[2]

        if entry["fluid_sheet"]:
            fluid_grid, _ = _extract_grid_15(
                os.path.join(assets_dir, entry["fluid_sheet"]),
                scale=scale,
                strip_grid=entry["fluid_strip_grid"],
                fixed_cells=True,
            )
            f0, f1, f2 = fluid_grid[0], fluid_grid[1], fluid_grid[2]
            solo_anims[wid] = {
                "idle": _pair_flips([b0[0], f0[4]]),
                "walk": _pair_flips([f0[0], f0[1], f0[2], f0[3], f0[2], f0[1]]),
                "run": _pair_flips([f1[0], f1[1], f1[2], f1[3]]),
                "punch": _pair_flips([f2[1], f2[2], f2[3], f2[1]]),
                "kick": _pair_flips([f2[4], b1[3], b1[3], f2[4]]),
                "stomp": _pair_flips([f1[4], f1[4], f2[0], f2[0]]),
                "grapple": _pair_flips([b2[4] if entry["grapple_r2c4"] else b1[4]]),
                "lift": _pair_flips([b2[0]]),
                "hit": _pair_flips([b2[1]]),
                "fall": _pair_flips([b2[2]]),
                "down": _pair_flips([b2[3]]),
                "getup": _pair_flips([b2[4]]),
            }
        else:
            # 15-pose Fire Pro sheet (Hogan / Warrior)
            solo_anims[wid] = {
                "idle": _pair_flips([b0[0]]),
                "walk": _pair_flips([b0[1], b0[2], b0[3], b0[2]]),
                "run": _pair_flips([b0[4], b1[0]]),
                "punch": _pair_flips([b1[1], b1[2], b1[2], b1[1]]),
                "kick": _pair_flips([b0[0], b1[3], b1[3], b0[0]]),
                "stomp": _pair_flips([b1[3], b1[3], b0[1], b0[1]]),
                "grapple": _pair_flips([b1[4]]),
                "lift": _pair_flips([b2[0]]),
                "hit": _pair_flips([b2[1]]),
                "fall": _pair_flips([b2[2]]),
                "down": _pair_flips([b2[3]]),
                "getup": _pair_flips([b2[4]]),
            }

    # Dedicated paired move sheets keyed by (attacker_id, victim_id)
    avg_scale = (scales["bret"] + scales["owen"]) * 0.5 * 1.04
    bo_grid, _ = _extract_grid_15(
        os.path.join(assets_dir, "moves_bret_to_owen.png"),
        scale=avg_scale,
        fixed_cells=True,
    )
    ob_grid, _ = _extract_grid_15(
        os.path.join(assets_dir, "moves_owen_to_bret.png"),
        scale=avg_scale,
        fixed_cells=True,
    )

    def map_paired(grid) -> dict:
        r0, r1, r2 = grid[0], grid[1], grid[2]
        return {
            "LOCKUP": _pair_flips([r1[0], r0[0]]),
            "BODY SLAM": _pair_flips([r0[0], r0[1], r0[2], r0[3], r0[4]]),
            "SUPLEX": _pair_flips([r1[0], r1[1], r1[2], r1[3], r1[4]]),
            "BACK DROP": _pair_flips([r2[0], r2[1], r2[2]]),
            "PIN": _pair_flips([r2[3]]),
            "HAIR PULL": _pair_flips([r2[4]]),
        }

    paired_anims = {
        ("bret", "owen"): map_paired(bo_grid),
        ("owen", "bret"): map_paired(ob_grid),
    }
    return solo_anims, paired_anims


def load_referee_animations(assets_dir: str, target_height: int = 166) -> dict:
    """Load the 15-frame Fire Pro Referee sprite sheet."""
    ref_path = os.path.join(assets_dir, "referee_firepro.png")
    grid, _ = _extract_grid_15(ref_path, target_height=target_height)
    r0, r1, r2 = grid[0], grid[1], grid[2]
    return {
        "idle": _pair_flips([r0[0]]),
        "walk": _pair_flips([r0[1], r0[2], r0[3], r0[2]]),
        "run": _pair_flips([r0[4], r1[0]]),
        "kneel": _pair_flips([r1[1]]),
        "slap_up": _pair_flips([r1[2]]),
        "slap_down": _pair_flips([r1[3]]),
        "bell": _pair_flips([r1[4]]),
        "rope_break": _pair_flips([r2[0]]),
        "sub_check": _pair_flips([r2[1]]),
        "count_out": _pair_flips([r2[2]]),
        "victory": _pair_flips([r2[3]]),
        "hit": _pair_flips([r2[4]]),
    }
