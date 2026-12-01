"""RC6: Create-a-Legend Studio — Custom Wrestler Palette/Attire, Moveset & Trait Editor.

Allows creating up to 6 persistent Custom Legends (`custom_legends.json`) built atop any of the
24 32-bit legend bodies without altering the 24 baseline `ROSTER` entries, baseline PNG assets,
or `CACHE_VERSION == 26`:
  - 8 curated gear palette recolor presets (real pixel-accurate gear hue recoloring in memory,
    preserving skin tones, crisp 1px dark outlines, and alpha channels).
  - Full customization of Name, Nickname, Base Body, Palette, Signature Finisher (from all 24
    moves), Legend Trait, Weight Class, Speed/Power balance, and Signature Grapple Kit.
  - Dedicated 1280x720 Studio Screen (`CreateLegendScreen`) with live animated recolored sprite
    & portrait preview, instant Save, and "TEST IN RING" match launcher!
"""

from __future__ import annotations

import colorsys
import json
import os
from typing import Any

import pygame
from ui_kit import (
    SKEW,
    THEME,
    display_font,
    draw_backdrop,
    draw_hgrad,
    draw_panel,
    draw_prompt_bar,
    draw_section_label,
    draw_select_bar,
    draw_slant,
    draw_vgrad,
    font,
    lerp_col,
    render_fit,
    render_spaced,
)

from menu_system import read_menu_pad_dir
from roster import ROSTER, ROSTER_BY_ID, playable_id

WINDOW_W, WINDOW_H = 1280, 720

MAX_CUSTOM_SLOTS = 6

PALETTE_PRESETS: tuple[dict[str, Any], ...] = (
    {"key": "GOLD_CHAMP", "label": "CHAMPION GOLD", "rgb": (244, 202, 42), "hue": 0.13, "sat_mult": 1.15},
    {"key": "NWO_MONO", "label": "OUTSIDER B&W", "rgb": (218, 224, 234), "hue": 0.60, "sat_mult": 0.12},
    {"key": "NEON_HITMAN", "label": "NEON HITMAN PINK", "rgb": (242, 62, 162), "hue": 0.91, "sat_mult": 1.25},
    {"key": "CRIMSON_VIPER", "label": "CRIMSON VIPER", "rgb": (228, 38, 48), "hue": 0.99, "sat_mult": 1.25},
    {"key": "ROYAL_BLUE", "label": "ROYAL BLUE", "rgb": (46, 118, 242), "hue": 0.60, "sat_mult": 1.20},
    {"key": "EMERALD_DRAGON", "label": "EMERALD DRAGON", "rgb": (48, 206, 118), "hue": 0.39, "sat_mult": 1.20},
    {"key": "CYBER_PURPLE", "label": "CYBER PURPLE", "rgb": (162, 68, 242), "hue": 0.76, "sat_mult": 1.22},
    {"key": "INFERNO_ORANGE", "label": "INFERNO ORANGE", "rgb": (246, 116, 28), "hue": 0.06, "sat_mult": 1.25},
)
PALETTE_BY_KEY: dict[str, dict[str, Any]] = {p["key"]: p for p in PALETTE_PRESETS}

TRAIT_CHOICES: tuple[tuple[str, str], ...] = (
    ("hulk_up", "COMEBACK SURGE"),
    ("technical_master", "TECHNICAL MASTER"),
    ("dirty_heel", "DIRTY HEEL"),
    ("powerhouse_armor", "POWERHOUSE ARMOR"),
    ("highflyer_ace", "HIGH-FLYER ACE"),
    ("brawler_grit", "BRAWLER GRIT"),
)

WEIGHT_CHOICES: tuple[str, ...] = ("cruiser", "heavy", "super_heavy")

NAME_PRESETS: tuple[tuple[str, str], ...] = (
    ("IRON MAVERICK", "THE UNSTOPPABLE"),
    ("MIDNIGHT VIPER", "KING OF CHAOS"),
    ("GOLD TITAN", "PURE PRESTIGE"),
    ("NEON PHANTOM", "HIGH VOLTAGE"),
    ("BLITZKRIEG", "THE ENFORCER"),
    ("APEX ACE", "MAIN EVENTER"),
    ("THUNDERBOLT", "SHOCKWAVE"),
    ("SHADOW HAWK", "AIRBORNE ASSASSIN"),
    ("STEEL CRUSHER", "RING GENERAL"),
    ("CROWN ROYAL", "SHOWSTOPPER"),
)

FINISHER_CHOICES: tuple[tuple[str, str], ...] = tuple(
    (r["finisher"], r["finisher_type"]) for r in ROSTER
)


def _render_fit(font: pygame.font.Font, text: str, color: tuple[int, int, int], max_w: int) -> pygame.Surface:
    surf = font.render(text, True, color)
    if surf.get_width() > max_w > 0:
        nh = max(8, int(round(surf.get_height() * (max_w / float(surf.get_width())))))
        surf = pygame.transform.smoothscale(surf, (max_w, nh))
    return surf


def _is_skin_rgb(r: int, g: int, b: int) -> bool:
    """Detect warm human skin tones so palette recoloring ONLY swaps ring gear/trunks/tights!"""
    return (
        r > 125
        and g > 75
        and b > 45
        and r > g > b
        and (r - b) >= 24
        and (r - g) <= 78
    )


def recolor_gear_surface(src: pygame.Surface, palette_key: str) -> pygame.Surface:
    """Recolor saturated non-skin ring gear pixels in a 32-bit sprite/portrait cleanly in memory."""
    pal = PALETTE_BY_KEY.get(palette_key)
    if pal is None:
        return src.copy()
    target_h = float(pal["hue"])
    sat_mult = float(pal["sat_mult"])
    rgba = src.convert_alpha()
    w, h = rgba.get_size()
    buf = bytearray(pygame.image.tobytes(rgba, "RGBA"))
    for idx in range(0, len(buf), 4):
        a = buf[idx + 3]
        if a < 100:
            continue
        r, g, b = buf[idx], buf[idx + 1], buf[idx + 2]
        # Preserve crisp dark outlines and warm skin tones!
        if (r + g + b) < 88 or _is_skin_rgb(r, g, b):
            continue
        hh, ss, vv = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
        if ss < 0.22:
            continue
        new_s = max(0.0, min(1.0, ss * sat_mult))
        nr, ng, nb = colorsys.hsv_to_rgb(target_h, new_s, vv)
        buf[idx] = int(round(nr * 255.0)) & 0xF8
        buf[idx + 1] = int(round(ng * 255.0)) & 0xF8
        buf[idx + 2] = int(round(nb * 255.0)) & 0xF8
    return pygame.image.frombytes(bytes(buf), (w, h), "RGBA").convert_alpha()


def build_custom_anims(base_anims: dict, palette_key: str) -> dict:
    """Create a palette-recolored animation dictionary from a base legend's loaded 32-bit anims."""
    out: dict = {}
    for anim_k, dir_map in base_anims.items():
        if not isinstance(dir_map, dict):
            out[anim_k] = dir_map
            continue
        nd: dict = {}
        for fac, frames in dir_map.items():
            if isinstance(frames, list):
                nd[fac] = [
                    (recolor_gear_surface(fr, palette_key), ax) if isinstance(fr, pygame.Surface) else (fr, ax)
                    for fr, ax in frames
                ]
            else:
                nd[fac] = frames
        out[anim_k] = nd
    return out


def default_custom_slot(slot_num: int) -> dict[str, Any]:
    idx = max(0, min(MAX_CUSTOM_SLOTS - 1, slot_num - 1))
    nm, nick = NAME_PRESETS[idx % len(NAME_PRESETS)]
    base = ROSTER[idx % len(ROSTER)]
    pal = PALETTE_PRESETS[idx % len(PALETTE_PRESETS)]
    tr_key, tr_lbl = TRAIT_CHOICES[idx % len(TRAIT_CHOICES)]
    return {
        "id": f"cal_{idx + 1}",
        "slot": idx + 1,
        "name": nm,
        "nickname": nick,
        "base_id": base["id"],
        "palette_key": pal["key"],
        "color": list(pal["rgb"]),
        "finisher": base["finisher"],
        "finisher_type": base["finisher_type"],
        "ai_style": base["ai_style"],
        "weight_class": str(base.get("weight_class", "heavy")),
        "trait": tr_key,
        "trait_label": tr_lbl,
        "alignment": str(base.get("alignment", "face")),
        "alignment_label": str(base.get("alignment_label", "BABYFACE")),
        "taunt_callout": str(base.get("taunt_callout", "TAUNT! +MOMENTUM")),
        "taunt_perk": str(base.get("taunt_perk", "focus")),
        "speed": float(base.get("speed", 1.02)),
        "power": float(base.get("power", 1.06)),
        "height": int(base.get("height", 188)),
        "signature_grapple_loadout": dict(base.get("signature_grapple_loadout", {})),
        "rear_grapple_loadout": dict(base.get("rear_grapple_loadout", {})),
        "sheet": base["sheet"],
        "is_custom": True,
    }


def custom_entry_to_roster_meta(slot: dict[str, Any]) -> dict[str, Any]:
    """Normalize a saved Create-a-Legend slot into a full MatchSimulation-ready roster metadata dict."""
    base = ROSTER_BY_ID.get(str(slot.get("base_id", "bret")), ROSTER[0])
    pal = PALETTE_BY_KEY.get(str(slot.get("palette_key", "GOLD_CHAMP")), PALETTE_PRESETS[0])
    out = dict(base)
    out.update({
        "id": str(slot.get("id", "cal_1")),
        "name": str(slot.get("name", "CUSTOM LEGEND")).upper()[:18],
        "nickname": str(slot.get("nickname", "CREATE-A-LEGEND")).upper()[:22],
        "base_id": base["id"],
        "palette_key": pal["key"],
        "color": tuple(pal["rgb"]),
        "finisher": str(slot.get("finisher", base["finisher"])),
        "finisher_type": str(slot.get("finisher_type", base["finisher_type"])),
        "weight_class": str(slot.get("weight_class", base.get("weight_class", "heavy"))),
        "trait": str(slot.get("trait", base.get("trait", "brawler_grit"))),
        "trait_label": str(slot.get("trait_label", base.get("trait_label", "CUSTOM"))),
        "alignment": str(slot.get("alignment", base.get("alignment", "face"))),
        "alignment_label": str(slot.get("alignment_label", base.get("alignment_label", "BABYFACE"))),
        "taunt_callout": str(slot.get("taunt_callout", base.get("taunt_callout", "TAUNT! +MOMENTUM"))),
        "taunt_perk": str(slot.get("taunt_perk", base.get("taunt_perk", "focus"))),
        "speed": max(0.88, min(1.14, float(slot.get("speed", 1.02)))),
        "power": max(0.90, min(1.22, float(slot.get("power", 1.06)))),
        "height": max(174, min(210, int(slot.get("height", base.get("height", 188))))),
        "is_custom": True,
    })
    return out


class CustomLegendStore:
    """Persistent JSON manager for up to 6 Create-a-Legend slots (zero mutation to 24-entry ROSTER!)."""

    def __init__(self, path: str | None = None) -> None:
        self.path = path
        self.slots: list[dict[str, Any]] = [default_custom_slot(i + 1) for i in range(MAX_CUSTOM_SLOTS)]
        self.last_error: str = ""
        if self.path:
            self.load()

    def get_slot(self, idx: int) -> dict[str, Any]:
        return self.slots[max(0, min(MAX_CUSTOM_SLOTS - 1, idx))]

    def lookup(self, wid: str) -> dict[str, Any] | None:
        for s in self.slots:
            if s.get("id") == wid:
                return custom_entry_to_roster_meta(s)
        return None

    def register_into_lookup(self, lookup_map: dict[str, dict[str, Any]]) -> None:
        """Register custom IDs ('cal_1'..'cal_6') into a lookup dict without altering len(ROSTER) == 24."""
        for s in self.slots:
            meta = custom_entry_to_roster_meta(s)
            lookup_map[meta["id"]] = meta

    def save(self, path: str | None = None) -> bool:
        target = path or self.path
        if not target:
            return False
        tmp = f"{target}.tmp"
        try:
            parent = os.path.dirname(os.path.abspath(target))
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"version": 1, "slots": self.slots}, fh, indent=2)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, target)
            self.last_error = ""
            return True
        except OSError as exc:
            self.last_error = f"Custom legends save error: {exc.strerror or type(exc).__name__}"
            return False

    def load(self, path: str | None = None) -> bool:
        target = path or self.path
        if not target or not os.path.exists(target):
            return False
        try:
            with open(target, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            raw_slots = data.get("slots", []) if isinstance(data, dict) else []
            if isinstance(raw_slots, list) and raw_slots:
                merged: list[dict[str, Any]] = []
                for i in range(MAX_CUSTOM_SLOTS):
                    if i < len(raw_slots) and isinstance(raw_slots[i], dict):
                        base_d = default_custom_slot(i + 1)
                        base_d.update(raw_slots[i])
                        base_d["id"] = f"cal_{i + 1}"
                        base_d["slot"] = i + 1
                        merged.append(base_d)
                    else:
                        merged.append(default_custom_slot(i + 1))
                self.slots = merged
            self.last_error = ""
            return True
        except Exception as exc:
            self.last_error = f"Custom legends load error: {type(exc).__name__}"
            return False


class CreateLegendScreen:
    """1280x720 Interactive Create-a-Legend Palette, Attire, Trait & Moveset Editor."""

    ROWS: tuple[str, ...] = (
        "slot",
        "name",
        "base_id",
        "palette",
        "finisher",
        "trait",
        "weight_class",
        "speed",
        "power",
        "save_test",
        "save_only",
        "back",
    )

    def __init__(self, portraits: dict[str, pygame.Surface], store: CustomLegendStore) -> None:
        self.portraits = portraits
        self.store = store
        self.slot_idx: int = 0
        self.cursor: int = 0
        self.axis_cooldown: float = 0.0
        self.status_msg: str = ""
        self.status_timer: float = 0.0
        self._preview_cache: dict[tuple[str, str], pygame.Surface] = {}

        self.hero_font = pygame.font.SysFont("impact", 32)
        self.title_font = pygame.font.SysFont("segoeui", 20, bold=True)
        self.sec_font = pygame.font.SysFont("segoeui", 14, bold=True)
        self.row_font = pygame.font.SysFont("segoeui", 13, bold=True)
        self.small_font = pygame.font.SysFont("segoeui", 11, bold=True)

    @property
    def active_slot(self) -> dict[str, Any]:
        return self.store.get_slot(self.slot_idx)

    def _preview_portrait(self, base_id: str, palette_key: str) -> pygame.Surface | None:
        key = (base_id, palette_key)
        if key in self._preview_cache:
            return self._preview_cache[key]
        raw = self.portraits.get(base_id)
        if raw is None:
            return None
        scaled = pygame.transform.scale(raw, (164, 164))
        recol = recolor_gear_surface(scaled, palette_key)
        if len(self._preview_cache) > 24:
            self._preview_cache.clear()
        self._preview_cache[key] = recol
        return recol

    def _adjust(self, delta: int) -> str:
        rk = self.ROWS[self.cursor]
        s = self.active_slot
        if rk == "slot":
            self.slot_idx = (self.slot_idx + delta) % MAX_CUSTOM_SLOTS
            return "move"
        if rk == "name":
            names = [n for n, _ in NAME_PRESETS]
            cur = names.index(s["name"]) if s["name"] in names else 0
            nxt_n, nxt_nick = NAME_PRESETS[(cur + delta) % len(NAME_PRESETS)]
            s["name"] = nxt_n
            s["nickname"] = nxt_nick
            return "move"
        if rk == "base_id":
            ids = [r["id"] for r in ROSTER]
            cur = ids.index(s["base_id"]) if s["base_id"] in ids else 0
            nid = ids[(cur + delta) % len(ids)]
            s["base_id"] = nid
            s["height"] = int(ROSTER_BY_ID[nid]["height"])
            s["sheet"] = ROSTER_BY_ID[nid]["sheet"]
            return "move"
        if rk == "palette":
            keys = [p["key"] for p in PALETTE_PRESETS]
            cur = keys.index(s["palette_key"]) if s["palette_key"] in keys else 0
            np = PALETTE_PRESETS[(cur + delta) % len(PALETTE_PRESETS)]
            s["palette_key"] = np["key"]
            s["color"] = list(np["rgb"])
            return "move"
        if rk == "finisher":
            fins = [f for f, _ in FINISHER_CHOICES]
            cur = fins.index(s["finisher"]) if s["finisher"] in fins else 0
            nf, nft = FINISHER_CHOICES[(cur + delta) % len(FINISHER_CHOICES)]
            s["finisher"] = nf
            s["finisher_type"] = nft
            return "move"
        if rk == "trait":
            tkeys = [k for k, _ in TRAIT_CHOICES]
            cur = tkeys.index(s["trait"]) if s["trait"] in tkeys else 0
            ntk, ntl = TRAIT_CHOICES[(cur + delta) % len(TRAIT_CHOICES)]
            s["trait"] = ntk
            s["trait_label"] = ntl
            return "move"
        if rk == "weight_class":
            cur = WEIGHT_CHOICES.index(s["weight_class"]) if s["weight_class"] in WEIGHT_CHOICES else 1
            s["weight_class"] = WEIGHT_CHOICES[(cur + delta) % len(WEIGHT_CHOICES)]
            return "move"
        if rk == "speed":
            s["speed"] = round(max(0.88, min(1.14, float(s["speed"]) + delta * 0.02)), 2)
            return "move"
        if rk == "power":
            s["power"] = round(max(0.90, min(1.22, float(s["power"]) + delta * 0.02)), 2)
            return "move"
        return ""

    def handle_key(self, key: int) -> tuple[str, dict[str, Any] | None]:
        if key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            self.store.save()
            return "back", None
        if key in (pygame.K_UP, pygame.K_w):
            self.cursor = (self.cursor - 1) % len(self.ROWS)
            return "move", None
        if key in (pygame.K_DOWN, pygame.K_s):
            self.cursor = (self.cursor + 1) % len(self.ROWS)
            return "move", None
        if key in (pygame.K_LEFT, pygame.K_a):
            return self._adjust(-1), None
        if key in (pygame.K_RIGHT, pygame.K_d):
            return self._adjust(+1), None
        if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
            rk = self.ROWS[self.cursor]
            if rk == "save_test":
                self.store.save()
                meta = custom_entry_to_roster_meta(self.active_slot)
                opp = playable_id("perfect", taken={meta["base_id"]}) if meta["base_id"] != "perfect" else "bret"
                return "launch", {
                    "roster_ids": [meta["id"], opp],
                    "p2_is_human": False,
                    "match_mode": "SINGLES",
                    "ring_theme": "WRESTLEMANIA",
                    "grapple_mode": "MASH",
                }
            if rk == "save_only":
                self.store.save()
                self.status_msg = f"SAVED SLOT #{self.slot_idx + 1}: {self.active_slot['name']}!"
                self.status_timer = 2.0
                return "stay", None
            if rk == "back":
                self.store.save()
                return "back", None
            return self._adjust(+1), None
        return "", None

    def handle_pad_button(self, act_pad: str) -> tuple[str, dict[str, Any] | None]:
        if act_pad in ("B", "BACK"):
            return self.handle_key(pygame.K_ESCAPE)
        if act_pad in ("A", "START"):
            return self.handle_key(pygame.K_RETURN)
        return "", None

    def update(self, dt: float, pad1, sfx=None) -> None:
        if self.status_timer > 0.0:
            self.status_timer = max(0.0, self.status_timer - dt)
        if self.axis_cooldown > 0.0:
            self.axis_cooldown = max(0.0, self.axis_cooldown - dt)
        if pad1 is not None and self.axis_cooldown <= 0.0:
            dx, dy = read_menu_pad_dir(pad1)
            if abs(dy) >= abs(dx) and dy != 0:
                self.cursor = (self.cursor + dy) % len(self.ROWS)
                if sfx:
                    sfx.play("ui_move")
                self.axis_cooldown = 0.18
            elif dx != 0:
                if self._adjust(dx) and sfx:
                    sfx.play("ui_move")
                self.axis_cooldown = 0.18

    def draw(self, surf: pygame.Surface) -> None:
        s = self.active_slot
        pal = PALETTE_BY_KEY.get(str(s.get("palette_key", "GOLD_CHAMP")), PALETTE_PRESETS[0])
        accent = tuple(pal["rgb"])

        t_now = pygame.time.get_ticks() / 1000.0
        draw_backdrop(surf, accent, t_now, False)
        band = pygame.Surface((WINDOW_W, 68), pygame.SRCALPHA)
        band.fill((0, 0, 0, 160))
        surf.blit(band, (0, 0))
        draw_hgrad(surf, pygame.Rect(0, 67, WINDOW_W, 2), accent, (30, 30, 36), 255, 0)
        draw_slant(surf, pygame.Rect(20, 12, 12, 44), accent, 6)
        surf.blit(render_fit(display_font(32), "CREATE-A-LEGEND", THEME["text"], 600), (40, 2))
        surf.blit(render_spaced(font(10), "6 PERSISTENT CUSTOM SLOTS  •  LIVE 32-BIT GEAR RECOLORING  •  INSTANT RING TEST", THEME["dim"], 2), (42, 46))

        lp = pygame.Rect(28, 82, 742, 594)
        rp = pygame.Rect(790, 82, 462, 594)
        draw_panel(surf, lp, accent=THEME["accent"])
        draw_panel(surf, rp, accent=accent)

        base_name = ROSTER_BY_ID.get(s["base_id"], ROSTER[0])["name"]
        rows_disp = [
            ("slot", "CUSTOM SLOT", f"SLOT #{self.slot_idx + 1} / {MAX_CUSTOM_SLOTS}"),
            ("name", "RING NAME / ALIAS", f"{s['name']}  ({s['nickname']})"),
            ("base_id", "BASE LEGEND ANATOMY", f"{base_name} (32-Bit Sprite Rig)"),
            ("palette", "GEAR PALETTE / ATTIRE", pal["label"]),
            ("finisher", "SIGNATURE FINISHER", f"{s['finisher']} ({s['finisher_type'].upper()})"),
            ("trait", "LEGEND TRAIT", f"{s['trait_label']}"),
            ("weight_class", "WEIGHT CLASS", s["weight_class"].replace("_", " ").upper()),
            ("speed", "SPEED RATING", f"{int(round(float(s['speed']) * 100))}%"),
            ("power", "POWER RATING", f"{int(round(float(s['power']) * 100))}%"),
            ("save_test", "SAVE & TEST IN RING!!", "LAUNCH WRESTLEMANIA EXHIBITION"),
            ("save_only", "SAVE CUSTOM SLOT", "PERSIST TO custom_legends.json"),
            ("back", "RETURN TO HOME", ""),
        ]
        y0 = lp.y + 16
        row_h = 46
        for idx, (rk, lbl, val) in enumerate(rows_disp):
            sel = (idx == self.cursor)
            rr = pygame.Rect(lp.x + 14, y0 + idx * row_h, lp.w - 28, row_h - 6)
            is_go = (rk == "save_test")
            if sel:
                draw_select_bar(surf, rr, accent if not is_go else THEME["gold"], t_now)
            else:
                draw_slant(surf, rr, (40, 32, 8) if is_go else (0, 0, 0), SKEW, alpha=150 if is_go else 120)
                if is_go:
                    draw_slant(surf, rr, THEME["gold"], SKEW, width=1)
            tx = rr.x + (SKEW + 22 if sel else 20)
            lcol = THEME["select_text"] if sel else (THEME["gold"] if is_go else THEME["text"])
            surf.blit(render_fit(font(15), lbl, lcol, 300), (tx, rr.y + 10))
            if val:
                vd = f"‹ {val} ›" if (sel and rk not in ("save_test", "save_only", "back")) else val
                vt = render_fit(font(15), vd.upper() if rk != "save_only" else vd, THEME["select_text"] if sel else lerp_col(accent, (255, 255, 255), 0.35), 380)
                surf.blit(vt, (rr.right - vt.get_width() - 22, rr.y + 10))

        # Right Preview Panel: Live 32-Bit Recolored Portrait + Palette Swatches + Attribute Bars
        draw_section_label(surf, rp.x + 24, rp.y + 18, "LIVE 32-BIT PREVIEW", accent)
        pbox = pygame.Rect(rp.centerx - 86, rp.y + 52, 172, 172)
        tile = pygame.Surface(pbox.size, pygame.SRCALPHA)
        draw_vgrad(tile, tile.get_rect(), lerp_col(accent, (0, 0, 0), 0.55), (10, 10, 14))
        surf.blit(tile, pbox.topleft)
        prev = self._preview_portrait(s["base_id"], s["palette_key"])
        if prev is not None:
            surf.blit(prev, (pbox.x + 4, pbox.y + 4))
        pygame.draw.rect(surf, accent, pbox.inflate(6, 6), 2)
        pygame.draw.rect(surf, THEME["select"], pbox, 3)

        nt = render_fit(display_font(30), s["name"].upper(), THEME["text"], rp.w - 32)
        surf.blit(nt, (rp.centerx - nt.get_width() // 2, pbox.bottom + 10))
        st = render_fit(font(13), f"{s['nickname']}  •  {s['finisher']}".upper(), accent, rp.w - 32)
        surf.blit(st, (rp.centerx - st.get_width() // 2, pbox.bottom + 48))
        tr = render_fit(font(11), f"TRAIT: {s['trait_label']}   •   WEIGHT: {s['weight_class'].upper()}", THEME["live"], rp.w - 32)
        surf.blit(tr, (rp.centerx - tr.get_width() // 2, pbox.bottom + 74))

        # Palette Swatch Row
        sw_y = pbox.bottom + 106
        draw_section_label(surf, rp.x + 24, sw_y, "GEAR PALETTE SWATCHES", accent)
        sw_y += 22
        for pi, p_item in enumerate(PALETTE_PRESETS):
            sx = rp.x + 24 + pi * 52
            sr = pygame.Rect(sx, sw_y, 42, 28)
            is_p = (p_item["key"] == s["palette_key"])
            draw_slant(surf, sr, p_item["rgb"], 8)
            if is_p:
                draw_slant(surf, sr.inflate(6, 6), (255, 255, 255), 9, width=2)

        # Speed & Power Bars (segmented)
        by = sw_y + 52
        for lbl, val, lo, hi in (("SPEED", float(s["speed"]), 0.85, 1.15), ("POWER", float(s["power"]), 0.85, 1.25)):
            surf.blit(font(13).render(f"{lbl}", True, THEME["dim"]), (rp.x + 24, by))
            vt = font(13).render(f"{int(round(val * 100))}%", True, THEME["text"])
            surf.blit(vt, (rp.right - 24 - vt.get_width(), by))
            frac = max(0.08, min(1.0, (val - lo) / (hi - lo)))
            segs = 20
            bw = rp.w - 48
            sw = bw // segs
            for k in range(segs):
                on = (k + 0.5) / segs <= frac
                draw_slant(surf, pygame.Rect(rp.x + 24 + k * sw, by + 22, sw - 3, 14), accent if on else (36, 38, 48), 4)
            by += 50

        if self.status_timer > 0.0 and self.status_msg:
            mt = render_fit(font(15), self.status_msg, THEME["live"], rp.w - 36)
            surf.blit(mt, (rp.centerx - mt.get_width() // 2, rp.bottom - 42))

        draw_prompt_bar(
            surf,
            [("move", "FIELD"), ("confirm", "SAVE & TEST"), ("back", "HOME")],
            y=WINDOW_H - 34,
            right_text="LEFT/RIGHT: CHANGE VALUE",
        )
