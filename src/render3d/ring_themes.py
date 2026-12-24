"""Selectable 3D promotion ring themes (WWF, WCW, nWo, ECW, TNA, AEW)."""
from __future__ import annotations

from pathlib import Path

try:
    from app_paths import get_resource_root
    ROOT = Path(get_resource_root())
except Exception:
    ROOT = Path(__file__).resolve().parents[2]
RING_LOGOS_DIR = ROOT / "assets" / "ui3d" / "rings"
MODELS_DIR = ROOT / "assets" / "models3d"

# Strictly these 6 rings — ordered classic to modern
RING_THEMES: tuple[dict, ...] = (
    {
        "id": "wwf",
        "name": "CLASSIC WWF",
        "subtitle": "Golden Era Canvas & Tricolor Ropes",
        "logo": "logo_wwf.png",
        "accent": (244, 196, 48),
        "secondary": (30, 82, 198),
        "mat_color": (152, 178, 198),
        "mat_edge": (132, 158, 178),
        "apron_top": (224, 222, 216),
        "apron_top_text_col": (18, 38, 96),
        "apron_top_text": "WORLD WRESTLING FEDERATION",
        "apron_bg": (16, 34, 88),
        "apron_stripe": (196, 28, 36),
        "apron_stripe2": (232, 184, 46),
        "apron_text_l": "WORLD WRESTLING",
        "apron_text_r": "FEDERATION",
        "apron_text_col": (242, 242, 244),
        "banner_bg": (18, 38, 102),
        "banner_accent": (236, 188, 46),
        "banner_letters": "WWF",
        "corner_stars": True,
        "mat_logo_w_in": 88.0,
        "post_color": (0.15, 0.19, 0.5),
        "pad_colors": ((0.12, 0.3, 0.72), (0.86, 0.86, 0.85), (0.78, 0.11, 0.14)),
        "rope_colors": ((0.14, 0.34, 0.76), (0.90, 0.90, 0.88), (0.80, 0.14, 0.16)),
    },
    {
        "id": "wcw",
        "name": "WCW NITRO",
        "subtitle": "Monday Night Chrome & Steel",
        "logo": "logo_wcw.png",
        "accent": (232, 184, 48),
        "secondary": (72, 118, 182),
        "mat_color": (184, 192, 202),
        "mat_edge": (156, 166, 178),
        "apron_top": (34, 40, 56),
        "apron_top_text_col": (232, 184, 52),
        "apron_top_text": "WORLD CHAMPIONSHIP WRESTLING",
        "apron_bg": (14, 20, 36),
        "apron_stripe": (224, 176, 44),
        "apron_stripe2": (68, 118, 188),
        "apron_text_l": "WORLD CHAMPIONSHIP",
        "apron_text_r": "WRESTLING",
        "apron_text_col": (226, 232, 242),
        "banner_bg": (16, 24, 48),
        "banner_accent": (232, 184, 48),
        "banner_letters": "WCW",
        "corner_stars": False,
        "mat_logo_w_in": 96.0,
        "post_color": (0.4, 0.42, 0.46),
        "pad_colors": ((0.075, 0.078, 0.088), (0.075, 0.078, 0.088), (0.075, 0.078, 0.088)),
        "rope_colors": ((0.14, 0.15, 0.18), (0.86, 0.70, 0.18), (0.76, 0.16, 0.18)),
    },
    {
        "id": "nwo",
        "name": "nWo TAKEOVER",
        "subtitle": "Black & White Rebel Ring",
        "logo": "logo_nwo.png",
        "accent": (238, 240, 244),
        "secondary": (66, 70, 76),
        "mat_color": (164, 166, 170),
        "mat_edge": (132, 134, 138),
        "apron_top": (18, 18, 20),
        "apron_top_text_col": (238, 240, 242),
        "apron_top_text": "NEW WORLD ORDER  •  4 LIFE",
        "apron_bg": (12, 12, 14),
        "apron_stripe": (232, 234, 238),
        "apron_stripe2": (76, 80, 86),
        "apron_text_l": "NEW WORLD",
        "apron_text_r": "ORDER",
        "apron_text_col": (240, 242, 244),
        "banner_bg": (14, 14, 16),
        "banner_accent": (238, 240, 244),
        "banner_letters": "nWo",
        "corner_stars": False,
        "mat_logo_w_in": 84.0,
        "post_color": (0.075, 0.078, 0.088),
        "pad_colors": ((0.075, 0.078, 0.088), (0.86, 0.86, 0.85), (0.075, 0.078, 0.088)),
        "rope_colors": ((0.12, 0.12, 0.14), (0.88, 0.89, 0.90), (0.12, 0.12, 0.14)),
    },
    {
        "id": "ecw",
        "name": "ECW ARENA",
        "subtitle": "Extreme Hardcore Canvas",
        "logo": "logo_ecw.png",
        "accent": (214, 36, 44),
        "secondary": (148, 24, 30),
        "mat_color": (190, 186, 178),
        "mat_edge": (158, 152, 144),
        "apron_top": (18, 16, 18),
        "apron_top_text_col": (220, 38, 46),
        "apron_top_text": "EXTREME CHAMPIONSHIP WRESTLING",
        "apron_bg": (14, 12, 14),
        "apron_stripe": (200, 28, 36),
        "apron_stripe2": (232, 230, 228),
        "apron_text_l": "EXTREME",
        "apron_text_r": "WRESTLING",
        "apron_text_col": (240, 238, 236),
        "banner_bg": (18, 12, 14),
        "banner_accent": (208, 32, 40),
        "banner_letters": "ECW",
        "corner_stars": False,
        "mat_logo_w_in": 92.0,
        "post_color": (0.075, 0.078, 0.088),
        "pad_colors": ((0.075, 0.078, 0.088), (0.075, 0.078, 0.088), (0.075, 0.078, 0.088)),
        "rope_colors": ((0.12, 0.12, 0.13), (0.76, 0.13, 0.15), (0.12, 0.12, 0.13)),
    },
    {
        "id": "tna",
        "name": "TNA IMPACT",
        "subtitle": "Chrome & Crimson Impact Zone",
        "logo": "logo_tna.png",
        "accent": (222, 38, 48),
        "secondary": (182, 188, 200),
        "mat_color": (196, 200, 208),
        "mat_edge": (166, 172, 182),
        "apron_top": (26, 28, 36),
        "apron_top_text_col": (232, 236, 244),
        "apron_top_text": "TOTAL NONSTOP ACTION WRESTLING",
        "apron_bg": (16, 16, 22),
        "apron_stripe": (214, 32, 42),
        "apron_stripe2": (184, 190, 202),
        "apron_text_l": "TOTAL NONSTOP",
        "apron_text_r": "ACTION",
        "apron_text_col": (238, 240, 246),
        "banner_bg": (22, 14, 18),
        "banner_accent": (222, 38, 48),
        "banner_letters": "TNA",
        "corner_stars": False,
        "mat_logo_w_in": 92.0,
        "post_color": (0.4, 0.42, 0.46),
        "pad_colors": ((0.075, 0.078, 0.088), (0.7, 0.1, 0.14), (0.075, 0.078, 0.088)),
        "rope_colors": ((0.14, 0.14, 0.18), (0.78, 0.14, 0.18), (0.84, 0.85, 0.88)),
    },
    {
        "id": "aew",
        "name": "AEW DYNAMITE",
        "subtitle": "All Elite Black & Gold Ring",
        "logo": "logo_aew.png",
        "accent": (232, 186, 66),
        "secondary": (42, 42, 46),
        "mat_color": (208, 208, 210),
        "mat_edge": (178, 178, 182),
        "apron_top": (16, 16, 18),
        "apron_top_text_col": (230, 184, 64),
        "apron_top_text": "ALL ELITE WRESTLING",
        "apron_bg": (12, 12, 14),
        "apron_stripe": (224, 180, 60),
        "apron_stripe2": (146, 110, 30),
        "apron_text_l": "ALL ELITE",
        "apron_text_r": "WRESTLING",
        "apron_text_col": (234, 194, 84),
        "banner_bg": (14, 14, 16),
        "banner_accent": (230, 184, 64),
        "banner_letters": "AEW",
        "corner_stars": False,
        "mat_logo_w_in": 90.0,
        "post_color": (0.075, 0.078, 0.088),
        "pad_colors": ((0.075, 0.078, 0.088), (0.075, 0.078, 0.088), (0.075, 0.078, 0.088)),
        "rope_colors": ((0.13, 0.13, 0.15), (0.86, 0.68, 0.20), (0.90, 0.90, 0.91)),
    },
)

RING_THEMES_BY_ID: dict[str, dict] = {t["id"]: t for t in RING_THEMES}
RING_THEME_IDS: tuple[str, ...] = tuple(t["id"] for t in RING_THEMES)
DEFAULT_RING_ID: str = "wwf"


def get_ring_theme(theme_id: str | None) -> dict:
    key = str(theme_id or DEFAULT_RING_ID).strip().lower()
    return RING_THEMES_BY_ID.get(key, RING_THEMES_BY_ID[DEFAULT_RING_ID])


def ring_logo_path(theme_id: str) -> Path:
    t = get_ring_theme(theme_id)
    return RING_LOGOS_DIR / str(t["logo"])


def ring_texture_names(theme_id: str | None) -> tuple[str, str, str]:
    tid = get_ring_theme(theme_id)["id"]
    return (f"tex_mat_{tid}.png", f"tex_apron_{tid}.png", f"tex_banner_{tid}.png")
