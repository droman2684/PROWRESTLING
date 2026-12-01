"""Interactive 3/4 wrestling ring with ringside safety mats, corners, and breakable announce table."""
import math
import random
import pygame

SCREEN_W, SCREEN_H = 1280, 720

MAT_TL = (242, 212)
MAT_TR = (1038, 212)
MAT_BL = (118, 506)
MAT_BR = (1162, 506)

APRON_H = 104
POST_H = 146
ROPE_OFFSETS = (114, 76, 38)
ROPE_COLORS = (
    ((204, 34, 40), (108, 14, 18), (252, 134, 138)),
    ((234, 236, 240), (138, 144, 154), (255, 255, 255)),
    ((38, 86, 198), (18, 40, 108), (136, 178, 255)),
)

RING_THEMES = (
    "CLASSIC WWF",
    "WCW NITRO",
    "ECW ARENA",
    "WRESTLEMANIA",
    "ROYAL RUMBLE",
    "SUMMERSLAM",
    "STARRCADE",
    "HALLOWEEN HAVOC",
    "SURVIVOR SERIES",
    "RAW ATTITUDE",
    "IN YOUR HOUSE",
)

RING_THEME_SPECS: dict[str, dict] = {
    "CLASSIC WWF": {
        "desc": "1993 Golden-Era WWF Mat • Braided R/W/B Ropes • World Wrestling Federation Apron",
        "ring_plate": "ring_classic_wwf.png",
        "mat_outer": (146, 150, 174),
        "mat_delta": (22, 22, 20),
        "mat_trim": (22, 54, 156),
        "mat_ring_logo": (236, 166, 22, 220),
        "mat_logo_style": "wwf",
        "mat_grain": True,
        "mat_scuffs": False,
        "mats_col": (22, 36, 86),
        "mats_glow": (44, 72, 146, 85),
        "apron_base": (14, 44, 146),
        "apron_fold_r": (10, 42),
        "apron_fold_g": (30, 74),
        "apron_fold_b": (104, 128),
        "apron_top": (82, 148, 242),
        "apron_top_hi": (182, 220, 248),
        "apron_banner": True,
        "apron_crests": True,
        "apron_style": "wwf",
        "post_style": "blue",
        "blue_posts": True,
        "braided_ropes": True,
        "pad_crest": True,
        "pad_logo": "wwf",
        "guardrail_style": "silver",
        "chair_style": "green",
        "table_wood": False,
        "ropes": (
            ((216, 36, 36), (112, 14, 16), (255, 164, 156)),
            ((234, 238, 244), (132, 140, 154), (255, 255, 255)),
            ((34, 92, 224), (14, 40, 118), (168, 208, 255)),
        ),
        "pads": (
            ((24, 72, 198), (12, 34, 108), (118, 176, 255)),
            ((24, 72, 198), (12, 34, 108), (118, 176, 255)),
            ((24, 72, 198), (12, 34, 108), (118, 176, 255)),
        ),
        "table_stripe": (26, 74, 188),
        "table_gold": (240, 198, 48),
    },
    "WCW NITRO": {
        "desc": "1997 Monday Nitro Steel-Blue Mat • Triple Gold Ropes • Black & Gold WCW Apron",
        "ring_plate": "ring_wcw_nitro.png",
        "mat_outer": (144, 160, 184),
        "mat_delta": (30, 34, 38),
        "mat_trim": (20, 24, 34),
        "mat_ring_logo": (236, 196, 44, 220),
        "mat_logo_style": "wcw",
        "mat_grain": True,
        "mat_scuffs": False,
        "mats_col": (18, 22, 34),
        "mats_glow": (42, 76, 144, 105),
        "apron_base": (14, 16, 22),
        "apron_fold_r": (10, 26),
        "apron_fold_g": (12, 30),
        "apron_fold_b": (18, 40),
        "apron_top": (236, 190, 34),
        "apron_top_hi": (248, 232, 128),
        "apron_banner": False,
        "apron_crests": False,
        "apron_style": "wcw",
        "post_style": "black_gold",
        "blue_posts": False,
        "braided_ropes": True,
        "pad_crest": False,
        "pad_logo": "wcw",
        "guardrail_style": "wcw",
        "chair_style": "black_gold",
        "table_wood": False,
        "ropes": (
            ((238, 192, 34), (132, 92, 12), (255, 242, 148)),
            ((238, 192, 34), (132, 92, 12), (255, 242, 148)),
            ((238, 192, 34), (132, 92, 12), (255, 242, 148)),
        ),
        "pads": (
            ((26, 28, 36), (10, 12, 16), (92, 98, 114)),
            ((26, 28, 36), (10, 12, 16), (92, 98, 114)),
            ((26, 28, 36), (10, 12, 16), (92, 98, 114)),
        ),
        "table_stripe": (236, 188, 34),
        "table_gold": (72, 152, 238),
    },
    "ECW ARENA": {
        "desc": "South Philly Bingo Hall • Scuffed Raw Canvas • Black/Crimson Ropes & Chrome Chair",
        "ring_plate": "ring_ecw_arena.png",
        "mat_outer": (162, 156, 144),
        "mat_delta": (26, 24, 20),
        "mat_trim": (24, 22, 24),
        "mat_ring_logo": (212, 28, 34, 224),
        "mat_logo_style": "ecw",
        "mat_grain": True,
        "mat_scuffs": True,
        "mats_col": (30, 30, 32),
        "mats_glow": (68, 52, 44, 72),
        "apron_base": (14, 14, 16),
        "apron_fold_r": (12, 22),
        "apron_fold_g": (12, 20),
        "apron_fold_b": (14, 22),
        "apron_top": (198, 26, 32),
        "apron_top_hi": (242, 198, 42),
        "apron_banner": False,
        "apron_crests": False,
        "apron_style": "ecw",
        "post_style": "gunmetal_red",
        "blue_posts": False,
        "braided_ropes": True,
        "pad_crest": False,
        "pad_logo": "ecw",
        "guardrail_style": "ecw",
        "chair_style": "chrome",
        "table_wood": True,
        "ropes": (
            ((48, 50, 58), (16, 18, 22), (168, 174, 186)),
            ((208, 28, 34), (108, 12, 16), (255, 134, 134)),
            ((48, 50, 58), (16, 18, 22), (168, 174, 186)),
        ),
        "pads": (
            ((186, 26, 32), (92, 12, 16), (242, 118, 118)),
            ((28, 28, 34), (12, 12, 16), (92, 96, 108)),
            ((186, 26, 32), (92, 12, 16), (242, 118, 118)),
        ),
        "table_stripe": (198, 26, 32),
        "table_gold": (236, 196, 38),
    },
    "WRESTLEMANIA": {
        "desc": "The Grandest Stage • Ivory Gold Star-Crest Mat • Gold/White/Gold Ropes & Royal Apron",
        "ring_plate": "ring_wrestlemania.png",
        "mat_outer": (184, 178, 166),
        "mat_delta": (30, 28, 24),
        "mat_trim": (24, 52, 146),
        "mat_ring_logo": (238, 194, 42, 224),
        "mat_logo_style": "wrestlemania",
        "mat_grain": True,
        "mat_scuffs": False,
        "mats_col": (18, 30, 74),
        "mats_glow": (168, 132, 34, 82),
        "apron_base": (14, 34, 118),
        "apron_fold_r": (10, 32),
        "apron_fold_g": (24, 58),
        "apron_fold_b": (92, 118),
        "apron_top": (238, 192, 38),
        "apron_top_hi": (248, 236, 152),
        "apron_banner": False,
        "apron_crests": False,
        "apron_style": "wrestlemania",
        "apron_title": ("WRESTLEMANIA", (248, 224, 72), (12, 20, 56), (226, 44, 52)),
        "post_style": "gold",
        "blue_posts": False,
        "braided_ropes": True,
        "pad_crest": False,
        "pad_logo": "star_gold",
        "guardrail_style": "gold_vip",
        "chair_style": "royal_gold",
        "aisle_accent": (242, 198, 48),
        "table_wood": False,
        "ropes": (
            ((238, 192, 38), (132, 94, 14), (255, 244, 162)),
            ((236, 238, 244), (138, 142, 156), (255, 255, 255)),
            ((238, 192, 38), (132, 94, 14), (255, 244, 162)),
        ),
        "pads": (
            ((22, 58, 178), (10, 26, 92), (112, 166, 248)),
            ((208, 34, 42), (104, 14, 18), (248, 134, 138)),
            ((22, 58, 178), (10, 26, 92), (112, 166, 248)),
        ),
        "table_stripe": (238, 192, 38),
        "table_gold": (36, 86, 214),
    },
    "ROYAL RUMBLE": {
        "desc": "January Classic • Royal-Blue & Crimson Medallion Mat • R/B/W Ropes & Starburst Apron",
        "ring_plate": "ring_royal_rumble.png",
        "mat_outer": (148, 156, 184),
        "mat_delta": (26, 26, 28),
        "mat_trim": (184, 26, 36),
        "mat_ring_logo": (238, 192, 42, 224),
        "mat_logo_style": "royal_rumble",
        "mat_grain": True,
        "mat_scuffs": False,
        "mats_col": (18, 28, 72),
        "mats_glow": (146, 34, 52, 84),
        "apron_base": (142, 20, 32),
        "apron_fold_r": (106, 72),
        "apron_fold_g": (14, 24),
        "apron_fold_b": (24, 34),
        "apron_top": (32, 92, 218),
        "apron_top_hi": (148, 204, 248),
        "apron_banner": False,
        "apron_crests": False,
        "apron_style": "royal_rumble",
        "apron_title": ("ROYAL RUMBLE", (248, 218, 62), (18, 24, 68), (246, 246, 248)),
        "post_style": "blue_gold",
        "blue_posts": True,
        "braided_ropes": True,
        "pad_crest": False,
        "pad_logo": "crown_gold",
        "guardrail_style": "royal_blue",
        "chair_style": "crimson",
        "aisle_accent": (64, 134, 244),
        "table_wood": False,
        "ropes": (
            ((216, 34, 40), (110, 12, 16), (255, 148, 148)),
            ((34, 88, 224), (14, 38, 114), (164, 204, 255)),
            ((234, 238, 244), (132, 140, 154), (255, 255, 255)),
        ),
        "pads": (
            ((196, 28, 36), (98, 12, 16), (248, 126, 132)),
            ((24, 72, 198), (10, 32, 102), (118, 174, 248)),
            ((196, 28, 36), (98, 12, 16), (248, 126, 132)),
        ),
        "table_stripe": (212, 32, 40),
        "table_gold": (242, 198, 46),
    },
    "SUMMERSLAM": {
        "desc": "1990s Neon Beach Party • Sunburst Canvas • Hot-Pink/Gold/Teal Ropes & Tropical Apron",
        "ring_plate": "ring_summerslam.png",
        "mat_outer": (166, 182, 188),
        "mat_delta": (28, 30, 26),
        "mat_trim": (18, 142, 164),
        "mat_ring_logo": (244, 182, 34, 224),
        "mat_logo_style": "summerslam",
        "mat_grain": True,
        "mat_scuffs": False,
        "mats_col": (16, 56, 74),
        "mats_glow": (46, 176, 196, 92),
        "apron_base": (14, 108, 132),
        "apron_fold_r": (10, 26),
        "apron_fold_g": (82, 62),
        "apron_fold_b": (104, 74),
        "apron_top": (236, 62, 148),
        "apron_top_hi": (248, 214, 72),
        "apron_banner": False,
        "apron_crests": False,
        "apron_style": "summerslam",
        "apron_title": ("SUMMERSLAM", (248, 228, 66), (28, 14, 48), (244, 74, 158)),
        "post_style": "teal_gold",
        "blue_posts": False,
        "braided_ropes": True,
        "pad_crest": False,
        "pad_logo": "sun",
        "guardrail_style": "teal_neon",
        "chair_style": "teal",
        "aisle_accent": (46, 218, 224),
        "table_wood": False,
        "ropes": (
            ((234, 52, 142), (124, 18, 72), (255, 162, 212)),
            ((242, 196, 36), (138, 96, 12), (255, 242, 146)),
            ((24, 186, 206), (10, 92, 112), (154, 242, 250)),
        ),
        "pads": (
            ((224, 48, 136), (114, 16, 66), (248, 148, 202)),
            ((20, 152, 174), (8, 74, 92), (132, 232, 244)),
            ((224, 48, 136), (114, 16, 66), (248, 148, 202)),
        ),
        "table_stripe": (236, 56, 146),
        "table_gold": (244, 204, 44),
    },
    "STARRCADE": {
        "desc": "WCW's Granddaddy • Starburst Steel Canvas • Blue/Silver/Red Ropes & Starry Navy Apron",
        "ring_plate": "ring_starrcade.png",
        "mat_outer": (152, 162, 182),
        "mat_delta": (28, 30, 36),
        "mat_trim": (22, 34, 82),
        "mat_ring_logo": (238, 196, 44, 224),
        "mat_logo_style": "starrcade",
        "mat_grain": True,
        "mat_scuffs": False,
        "mats_col": (14, 18, 38),
        "mats_glow": (62, 86, 166, 95),
        "apron_base": (12, 18, 48),
        "apron_fold_r": (10, 22),
        "apron_fold_g": (14, 34),
        "apron_fold_b": (38, 62),
        "apron_top": (196, 206, 224),
        "apron_top_hi": (242, 204, 58),
        "apron_banner": False,
        "apron_crests": False,
        "apron_style": "starrcade",
        "apron_title": ("STARRCADE", (246, 246, 248), (12, 18, 48), (242, 196, 44)),
        "post_style": "chrome_gold",
        "blue_posts": False,
        "braided_ropes": True,
        "pad_crest": False,
        "pad_logo": "star_gold",
        "guardrail_style": "navy_silver",
        "chair_style": "royal_gold",
        "aisle_accent": (96, 148, 246),
        "table_wood": False,
        "ropes": (
            ((34, 82, 208), (14, 34, 108), (156, 196, 255)),
            ((214, 220, 232), (112, 120, 138), (255, 255, 255)),
            ((208, 32, 42), (104, 12, 18), (255, 138, 146)),
        ),
        "pads": (
            ((18, 32, 92), (8, 14, 46), (112, 142, 224)),
            ((18, 32, 92), (8, 14, 46), (112, 142, 224)),
            ((18, 32, 92), (8, 14, 46), (112, 142, 224)),
        ),
        "table_stripe": (34, 82, 208),
        "table_gold": (238, 196, 44),
    },
    "HALLOWEEN HAVOC": {
        "desc": "WCW Haunted Classic • Smoky Violet Mat • Orange/Black/Purple Ropes & Pumpkin Apron",
        "ring_plate": "ring_halloween_havoc.png",
        "mat_outer": (132, 124, 142),
        "mat_delta": (24, 20, 28),
        "mat_trim": (198, 86, 18),
        "mat_ring_logo": (244, 124, 22, 228),
        "mat_logo_style": "halloween_havoc",
        "mat_grain": True,
        "mat_scuffs": True,
        "mats_col": (22, 14, 30),
        "mats_glow": (186, 76, 18, 92),
        "apron_base": (14, 10, 18),
        "apron_fold_r": (14, 26),
        "apron_fold_g": (10, 16),
        "apron_fold_b": (18, 34),
        "apron_top": (236, 108, 18),
        "apron_top_hi": (162, 56, 224),
        "apron_banner": False,
        "apron_crests": False,
        "apron_style": "halloween_havoc",
        "apron_title": ("HALLOWEEN HAVOC", (246, 132, 22), (16, 8, 22), (156, 232, 54)),
        "post_style": "havoc_orange",
        "blue_posts": False,
        "braided_ropes": True,
        "pad_crest": False,
        "pad_logo": "pumpkin",
        "guardrail_style": "havoc",
        "chair_style": "orange_black",
        "aisle_accent": (238, 108, 22),
        "table_wood": False,
        "ropes": (
            ((238, 108, 18), (128, 48, 8), (255, 192, 108)),
            ((46, 42, 54), (16, 14, 20), (146, 138, 164)),
            ((148, 46, 206), (68, 16, 104), (222, 148, 255)),
        ),
        "pads": (
            ((224, 96, 16), (114, 42, 6), (252, 178, 92)),
            ((124, 36, 178), (54, 14, 86), (198, 124, 244)),
            ((224, 96, 16), (114, 42, 6), (252, 178, 92)),
        ),
        "table_stripe": (236, 108, 18),
        "table_gold": (148, 46, 206),
    },
    "SURVIVOR SERIES": {
        "desc": "Fall Classic Elimination • Charcoal Shield Mat • Crimson/Black/Crimson Ropes & Gold Trim",
        "ring_plate": "ring_survivor_series.png",
        "mat_outer": (152, 150, 156),
        "mat_delta": (24, 22, 24),
        "mat_trim": (146, 18, 26),
        "mat_ring_logo": (206, 26, 34, 224),
        "mat_logo_style": "survivor_series",
        "mat_grain": True,
        "mat_scuffs": False,
        "mats_col": (20, 16, 20),
        "mats_glow": (142, 24, 32, 86),
        "apron_base": (16, 14, 18),
        "apron_fold_r": (16, 30),
        "apron_fold_g": (12, 18),
        "apron_fold_b": (16, 22),
        "apron_top": (188, 22, 30),
        "apron_top_hi": (238, 194, 44),
        "apron_banner": False,
        "apron_crests": False,
        "apron_style": "survivor_series",
        "apron_title": ("SURVIVOR SERIES", (244, 242, 238), (18, 10, 14), (238, 194, 44)),
        "post_style": "black_crimson",
        "blue_posts": False,
        "braided_ropes": True,
        "pad_crest": False,
        "pad_logo": "shield_gold",
        "guardrail_style": "crimson_black",
        "chair_style": "crimson",
        "aisle_accent": (212, 30, 38),
        "table_wood": False,
        "ropes": (
            ((204, 24, 32), (102, 10, 14), (255, 132, 136)),
            ((46, 46, 52), (16, 16, 20), (152, 154, 164)),
            ((204, 24, 32), (102, 10, 14), (255, 132, 136)),
        ),
        "pads": (
            ((176, 20, 28), (84, 8, 12), (242, 114, 120)),
            ((26, 26, 32), (10, 10, 14), (96, 98, 112)),
            ((176, 20, 28), (84, 8, 12), (242, 114, 120)),
        ),
        "table_stripe": (188, 22, 30),
        "table_gold": (238, 194, 44),
    },
    "RAW ATTITUDE": {
        "desc": "WWF Attitude Era • Scratch Logo Mat • Triple Crimson Ropes & RAW IS WAR Apron",
        "ring_plate": "ring_raw_attitude.png",
        "mat_outer": (178, 174, 170),
        "mat_delta": (42, 40, 40),
        "mat_trim": (164, 22, 28),
        "mat_ring_logo": None,
        "mat_logo_style": "none",
        "mat_grain": True,
        "mat_scuffs": False,
        "mats_col": (22, 22, 26),
        "mats_glow": (64, 28, 34, 90),
        "apron_base": (16, 16, 20),
        "apron_fold_r": (14, 30),
        "apron_fold_g": (14, 20),
        "apron_fold_b": (18, 24),
        "apron_top": (204, 28, 34),
        "apron_top_hi": (248, 118, 122),
        "apron_banner": False,
        "apron_crests": False,
        "apron_style": "plain",
        "post_style": "steel",
        "blue_posts": False,
        "braided_ropes": True,
        "pad_crest": False,
        "pad_logo": "",
        "guardrail_style": "wcw",
        "chair_style": "black_gold",
        "table_wood": False,
        "ropes": (
            ((214, 28, 34), (112, 12, 16), (255, 132, 136)),
            ((214, 28, 34), (112, 12, 16), (255, 132, 136)),
            ((214, 28, 34), (112, 12, 16), (255, 132, 136)),
        ),
        "pads": (
            ((32, 32, 38), (14, 14, 18), (96, 98, 110)),
            ((32, 32, 38), (14, 14, 18), (96, 98, 110)),
            ((32, 32, 38), (14, 14, 18), (96, 98, 110)),
        ),
        "table_stripe": (204, 28, 34),
        "table_gold": (226, 226, 232),
    },
    "IN YOUR HOUSE": {
        "desc": "1995 Classic PPV • WWF In Your House Mat • Braided R/W/B Ropes & Blue PPV Apron",
        "ring_plate": "ring_in_your_house.png",
        "mat_outer": (162, 174, 188),
        "mat_delta": (26, 26, 24),
        "mat_trim": (24, 58, 168),
        "mat_ring_logo": (238, 198, 44, 220),
        "mat_logo_style": "wwf",
        "mat_grain": True,
        "mat_scuffs": False,
        "mats_col": (22, 28, 54),
        "mats_glow": (48, 76, 152, 92),
        "apron_base": (18, 46, 148),
        "apron_fold_r": (12, 34),
        "apron_fold_g": (30, 62),
        "apron_fold_b": (102, 128),
        "apron_top": (214, 38, 48),
        "apron_top_hi": (246, 212, 68),
        "apron_banner": False,
        "apron_crests": False,
        "apron_style": "wwf",
        "post_style": "blue_gold",
        "blue_posts": True,
        "braided_ropes": True,
        "pad_crest": True,
        "pad_logo": "wwf",
        "guardrail_style": "royal_blue",
        "chair_style": "royal_gold",
        "table_wood": False,
        "ropes": (
            ((216, 36, 40), (112, 14, 18), (255, 160, 156)),
            ((234, 238, 244), (132, 140, 154), (255, 255, 255)),
            ((34, 92, 224), (14, 40, 118), (168, 208, 255)),
        ),
        "pads": (
            ((208, 34, 44), (104, 14, 20), (248, 134, 138)),
            ((24, 72, 198), (12, 34, 108), (118, 176, 255)),
            ((208, 34, 44), (104, 14, 20), (248, 134, 138)),
        ),
        "table_stripe": (26, 74, 188),
        "table_gold": (242, 202, 48),
    },
    "PPV ARENA": {
        "desc": "Warm Spotlight Canvas • Classic Navy Skirt • Red/White/Blue Ropes",
        "ring_plate": "ring_in_your_house.png",
        "mat_outer": (194, 188, 174),
        "mat_delta": (44, 44, 40),
        "mat_trim": (42, 70, 148),
        "mat_ring_logo": None,
        "mat_logo_style": "none",
        "mat_grain": False,
        "mat_scuffs": False,
        "mats_col": (34, 46, 74),
        "mats_glow": (56, 74, 114, 95),
        "apron_base": (24, 42, 104),
        "apron_fold_r": (16, 34),
        "apron_fold_g": (28, 50),
        "apron_fold_b": (72, 86),
        "apron_top": (48, 80, 168),
        "apron_top_hi": (104, 138, 224),
        "apron_banner": False,
        "apron_crests": False,
        "apron_style": "plain",
        "post_style": "steel",
        "blue_posts": False,
        "braided_ropes": False,
        "pad_crest": False,
        "pad_logo": "",
        "guardrail_style": "silver",
        "chair_style": "green",
        "table_wood": False,
        "ropes": ROPE_COLORS,
        "pads": ROPE_COLORS,
        "table_stripe": (196, 36, 44),
        "table_gold": (238, 198, 56),
    },
}

TABLE_RECT = pygame.Rect(928, 608, 286, 78)


class DebrisParticle:
    def __init__(self, x: float, y: float, col: tuple[int, int, int]) -> None:
        self.x = x
        self.y = y
        self.vx = random.uniform(-240.0, 240.0)
        self.vy = random.uniform(-320.0, -110.0)
        self.w = random.randint(8, 22)
        self.h = random.randint(4, 9)
        self.col = col
        self.timer = random.uniform(0.55, 0.95)

    def update(self, dt: float) -> bool:
        self.vy += 860.0 * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.timer -= dt
        return self.timer > 0.0

    def draw(self, surf: pygame.Surface) -> None:
        pygame.draw.rect(surf, (16, 18, 22), (int(self.x) - 1, int(self.y) - 1, self.w + 2, self.h + 2))
        pygame.draw.rect(surf, self.col, (int(self.x), int(self.y), self.w, self.h))


class WrestlingRing:
    """2.5D wrestling ring with animated PPV arena crowd, ringside safety mats, corners, and breakable announce table."""

    def __init__(self, assets_dir: str | None = None, theme: str = "CLASSIC WWF") -> None:
        self.assets_dir: str | None = assets_dir
        self.has_custom_plate: bool = False
        self.crowd_bg: pygame.Surface | None = None
        if assets_dir:
            import os
            crowd_path = os.path.join(assets_dir, "arena_crowd_bg.png")
            if os.path.exists(crowd_path):
                raw_bg = pygame.image.load(crowd_path).convert()
                self.crowd_bg = pygame.transform.smoothscale(raw_bg, (SCREEN_W, SCREEN_H))
        self.crowd_bg_32 = self._quantize_bg(pygame.transform.smoothscale(self.crowd_bg, (640, 360))) if self.crowd_bg is not None else None
        # Authentic 1993 WWF Royal Rumble Close-Up 3-Frame Animated Crowd + Per-Arena Guardrails + 4-State Commentators!
        self.crowd_rr_frames_32: list[pygame.Surface] = self._bake_rr_crowd_frames_32(assets_dir)
        self.commentators_rr_32: dict[str, pygame.Surface] = self._bake_rr_commentators_32(assets_dir)
        self.guardrails_rr_32: dict[str, pygame.Surface] = {"silver": self._bake_rr_guardrail_32("silver")}
        self.guardrail_rr_32: pygame.Surface = self.guardrails_rr_32["silver"]
        self._theme_cache: dict[str, tuple] = {}
        self.theme: str = "CLASSIC WWF"
        self.theme_spec: dict = RING_THEME_SPECS["CLASSIC WWF"]
        self.rope_colors = self.theme_spec["ropes"]
        self.pad_colors = self.theme_spec["pads"]
        self.set_theme(theme)

        self.table_broken = False
        self.chair_available = True
        self.chair_pos = (242.0, 678.0)  # Folded ringside chair by the steel steps, keeping all 11 real apron logos unobstructed!
        # RC5 Expanded Ringside Weapons & Props: Kendo Stick, Ring Bell Hammer & Solid Steel Ring Steps!
        self.kendo_available = True
        self.kendo_pos = (460.0, 674.0)
        self.bell_hammer_available = True
        self.bell_hammer_pos = (868.0, 674.0)
        self.steps_pos = (126.0, 650.0)
        self.steps_rect = pygame.Rect(74, 616, 108, 62)
        self.debris: list[DebrisParticle] = []
        self.rope_flex = {"left": 0.0, "right": 0.0, "top": 0.0, "bottom": 0.0}
        self.rope_vel = {"left": 0.0, "right": 0.0, "top": 0.0, "bottom": 0.0}
        self.rope_contact_t = {"left": 0.5, "right": 0.5, "top": 0.5, "bottom": 0.5}
        self.mat_bounce = 0.0
        self.mat_bounce_vel = 0.0
        # Classic 1980s/90s WWF Big Blue Steel Cage & Tag Team flags!
        self.steel_cage = False
        self.tag_team = False
        self.cage_door_open = False
        self.cage_shake = 0.0
        self.cage_shake_vel = 0.0
        # Sprint 3: Optional magenta-key realistic weapon prop sprites auto-loaded from assets/props/
        self.weapon_props_32: dict[str, pygame.Surface] = self._load_custom_weapon_props()

    @staticmethod
    def _key_magenta_prop(raw: pygame.Surface, target_size: tuple[int, int]) -> pygame.Surface:
        """Cleanly remove #FF00FF magenta background & fringe from generated prop art and scale crisp."""
        has_disp = bool(pygame.display.get_init() and pygame.display.get_surface() is not None)
        src = raw.convert_alpha() if has_disp else raw.convert_alpha()
        sw, sh = src.get_size()
        buf = bytearray(pygame.image.tobytes(src, "RGBA"))
        for i in range(0, len(buf), 4):
            r, g, b = buf[i], buf[i + 1], buf[i + 2]
            if r >= 180 and b >= 180 and g <= 105 and (r - g) >= 85 and (b - g) >= 85:
                buf[i + 3] = 0
            elif r >= 150 and b >= 150 and g <= 120 and (r - g) >= 55 and (b - g) >= 55:
                # Suppress magenta anti-alias edge fringe cleanly
                buf[i + 3] = 0
        keyed = pygame.image.frombytes(bytes(buf), (sw, sh), "RGBA")
        bbox = keyed.get_bounding_rect(min_alpha=128)
        if bbox.width > 0 and bbox.height > 0:
            keyed = keyed.subsurface(bbox).copy()
        scaled = pygame.transform.smoothscale(keyed, target_size)
        return WrestlingRing._quantize_bg(scaled)

    def _load_custom_weapon_props(self) -> dict[str, pygame.Surface]:
        """Auto-discover optional realistic weapon sprites under assets/props/ (zero impact if folder absent)."""
        out: dict[str, pygame.Surface] = {}
        if not self.assets_dir:
            return out
        import os
        pdir = os.path.join(self.assets_dir, "props")
        if not os.path.isdir(pdir):
            return out
        specs = (
            ("chair_green", "chair_ringside_green.png", (26, 36)),
            ("chair_chrome", "chair_ringside_chrome.png", (26, 36)),
            ("chair_black_gold", "chair_ringside_black_gold.png", (26, 36)),
            ("chair_held", "chair_held.png", (24, 30)),
            ("kendo_stick", "kendo_ringside.png", (42, 16)),
            ("kendo_held", "kendo_held.png", (44, 16)),
            ("ring_bell", "bell_ringside.png", (30, 18)),
            ("bell_hammer_held", "bell_hammer_held.png", (24, 24)),
        )
        for key, fname, sz in specs:
            fp = os.path.join(pdir, fname)
            if os.path.exists(fp):
                try:
                    raw = pygame.image.load(fp)
                    out[key] = self._key_magenta_prop(raw, sz)
                except Exception:
                    pass
        return out

    def _load_custom_ring_plate(self, spec: dict) -> pygame.Surface | None:
        """Load bespoke 16:9 realistic ring plate (assets/ring_<slug>.png) when available."""
        if not self.assets_dir:
            return None
        plate_name = spec.get("ring_plate")
        if not plate_name:
            return None
        import os
        plate_path = os.path.join(self.assets_dir, str(plate_name))
        if not os.path.exists(plate_path):
            return None
        try:
            raw = pygame.image.load(plate_path)
            has_disp = bool(pygame.display.get_init() and pygame.display.get_surface() is not None)
            surf = raw.convert() if has_disp else raw
            if surf.get_size() != (SCREEN_W, SCREEN_H):
                surf = pygame.transform.smoothscale(surf, (SCREEN_W, SCREEN_H))
            return surf
        except Exception:
            return None

    def set_theme(self, theme: str) -> None:
        """Switch ring visual theme across all 11 classic wrestling arenas with instant caching!"""
        tname = theme if theme in RING_THEME_SPECS else "CLASSIC WWF"
        self.theme = tname
        self.theme_spec = RING_THEME_SPECS[tname]
        self.rope_colors = self.theme_spec["ropes"]
        self.pad_colors = self.theme_spec["pads"]
        gr_st = str(self.theme_spec.get("guardrail_style", "silver"))
        if gr_st not in self.guardrails_rr_32:
            self.guardrails_rr_32[gr_st] = self._bake_rr_guardrail_32(gr_st)
        self.guardrail_rr_32 = self.guardrails_rr_32[gr_st]
        if tname not in self._theme_cache:
            custom_plate = self._load_custom_ring_plate(self.theme_spec)
            has_custom = custom_plate is not None
            tb_ok = self._bake_announce_table(broken=False, spec=self.theme_spec)
            tb_br = self._bake_announce_table(broken=True, spec=self.theme_spec)
            if has_custom:
                bg = custom_plate
                # Preserve smooth rich gradients, spotlights & printed apron logos on custom realistic ring plates
                bg32 = pygame.transform.smoothscale(bg, (640, 360))
                if pygame.display.get_init() and pygame.display.get_surface() is not None:
                    bg32 = bg32.convert()
            else:
                bg = self._bake_arena_and_ring(self.theme_spec)
                bg32 = self._quantize_bg(pygame.transform.smoothscale(bg, (640, 360)))
                apron_title = self.theme_spec.get("apron_title")
                if apron_title is not None:
                    # Crisp native-res 32-bit arcade marquee lettering centered cleanly inside the PPV apron marquee!
                    t_text, t_fg, t_out, t_acc = apron_title
                    try:
                        if not pygame.font.get_init():
                            pygame.font.init()
                        f_sz = 17 if len(t_text) >= 14 else 19
                        af32 = pygame.font.SysFont("impact", f_sz)
                        lbl_fg = af32.render(t_text, False, t_fg)
                        lbl_out = af32.render(t_text, False, t_out)
                        cx32 = (MAT_BL[0] + MAT_BR[0]) // 4
                        by32 = MAT_BL[1] // 2 + 25 - lbl_fg.get_height() // 2
                        tx32 = cx32 - lbl_fg.get_width() // 2
                        for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (2, 2)):
                            bg32.blit(lbl_out, (tx32 + ox, by32 + oy))
                        bg32.blit(lbl_fg, (tx32, by32))
                        # Crisp colored underline accent right beneath marquee title
                        pygame.draw.line(bg32, t_out, (tx32 - 5, by32 + lbl_fg.get_height() + 1), (tx32 + lbl_fg.get_width() + 5, by32 + lbl_fg.get_height() + 1), 3)
                        pygame.draw.line(bg32, t_acc, (tx32 - 4, by32 + lbl_fg.get_height() + 1), (tx32 + lbl_fg.get_width() + 4, by32 + lbl_fg.get_height() + 1), 1)
                    except Exception:
                        pass
                elif self.theme_spec.get("apron_banner") and not self.theme_spec.get("apron_crests"):
                    af32 = pygame.font.SysFont("segoeui", 16, bold=True)
                    lbl_sh = af32.render("PRO WRESTLING", False, (10, 14, 34))
                    lbl_fg = af32.render("PRO WRESTLING", False, (255, 224, 64))
                    cx32 = (MAT_BL[0] + MAT_BR[0]) // 4
                    by32 = MAT_BL[1] // 2 + 19
                    bg32.blit(lbl_sh, (cx32 - lbl_fg.get_width() // 2 + 1, by32 + 1))
                    bg32.blit(lbl_fg, (cx32 - lbl_fg.get_width() // 2, by32))
            tb_ok32 = self._quantize_bg(pygame.transform.smoothscale(tb_ok, (640, 360)))
            tb_br32 = self._quantize_bg(pygame.transform.smoothscale(tb_br, (640, 360)))
            self._theme_cache[tname] = (bg, tb_ok, tb_br, bg32, tb_ok32, tb_br32, has_custom)
        (
            self.bg_surface,
            self.fg_announce_intact,
            self.fg_announce_broken,
            self.bg_surface_32,
            self.fg_announce_intact_32,
            self.fg_announce_broken_32,
            self.has_custom_plate,
        ) = self._theme_cache[tname]

    def reset(self, steel_cage: bool = False, tag_team: bool = False, theme: str | None = None) -> None:
        if theme is not None:
            self.set_theme(theme)
        self.table_broken = False
        self.chair_available = not steel_cage
        self.kendo_available = not steel_cage
        self.bell_hammer_available = not steel_cage
        self.debris.clear()
        self.mat_bounce = 0.0
        self.mat_bounce_vel = 0.0
        self.steel_cage = steel_cage
        self.tag_team = tag_team
        self.cage_door_open = False
        self.cage_shake = 0.0
        self.cage_shake_vel = 0.0
        for k in self.rope_flex:
            self.rope_flex[k] = 0.0
            self.rope_vel[k] = 0.0
            self.rope_contact_t[k] = 0.5

    def bounds_at_y(self, y: float) -> tuple[float, float]:
        t = max(0.0, min(1.0, (y - MAT_TL[1]) / (MAT_BL[1] - MAT_TL[1])))
        left_edge = MAT_TL[0] + (MAT_BL[0] - MAT_TL[0]) * t
        right_edge = MAT_TR[0] + (MAT_BR[0] - MAT_TR[0]) * t
        margin = 40.0 + 14.0 * t
        return left_edge + margin, right_edge - margin

    def apron_x_at_y(self, side: str, y: float) -> float:
        """Exact physical wood Ring Apron X outside the left/right ropes at depth Y (WWF Royal Rumble Zones 2/4!)."""
        t = max(0.0, min(1.0, (y - MAT_TL[1]) / (MAT_BL[1] - MAT_TL[1])))
        if side == "apron_l":
            left_edge = MAT_TL[0] + (MAT_BL[0] - MAT_TL[0]) * t
            return left_edge - 14.0
        right_edge = MAT_TR[0] + (MAT_BR[0] - MAT_TR[0]) * t
        return right_edge + 14.0

    def near_side_rope(self, x: float, y: float) -> str:
        """Returns 'apron_l' or 'apron_r' if close enough to step through ropes onto the physical Apron!"""
        min_x, max_x = self.bounds_at_y(y)
        if x - min_x <= 46.0:
            return "apron_l"
        if max_x - x <= 46.0:
            return "apron_r"
        return ""

    def y_depth_scale(self, y: float, outside_ring: bool = False) -> float:
        """Matched 3/4 Perspective Ring Depth Scale (0.85x back ropes -> 1.11x front ropes, matching mat's 1.31x taper!)."""
        if outside_ring:
            t = max(0.0, min(1.0, (y - 260.0) / 410.0))
            raw = 0.86 + 0.26 * t
        else:
            t = max(0.0, min(1.0, (y - self.min_y) / max(1.0, self.max_y - self.min_y)))
            raw = 0.85 + 0.26 * t
        return round(raw * 50.0) / 50.0

    def clamp_ringside(self, x: float, y: float) -> tuple[float, float]:
        """Full 4-Sided Walkable Ringside Floor (Left Side by Steps, Front by Table/Chair, Right Side!)."""
        y = max(274.0, min(678.0, y))
        x = max(44.0, min(1236.0, x))
        if y < 614.0:
            # Keep outside-ring fighters cleanly outside the ring apron walls on Left or Right side!
            t = max(0.0, min(1.0, (y - MAT_TL[1]) / (MAT_BL[1] - MAT_TL[1])))
            l_wall = MAT_TL[0] + (MAT_BL[0] - MAT_TL[0]) * t - 36.0
            r_wall = MAT_TR[0] + (MAT_BR[0] - MAT_TR[0]) * t + 36.0
            if l_wall < x < r_wall:
                if x < 640.0:
                    x = max(44.0, l_wall)
                else:
                    x = min(1236.0, r_wall)
        return x, y

    def ringside_bounds(self) -> tuple[float, float, float, float]:
        """Usable front ringside floor mat bounds (min_x, max_x, min_y, max_y)."""
        return 44.0, 1236.0, 616.0, 678.0

    def is_near_ropes(self, x: float, y: float, margin: float = 28.0) -> bool:
        min_x, max_x = self.bounds_at_y(y)
        y_m = 20.0 if margin == 28.0 else max(20.0, margin * 0.75)
        return (x - min_x < margin) or (max_x - x < margin) or (y - self.min_y < y_m) or (self.max_y - y < y_m)

    def nearest_corner(self, x: float, y: float) -> tuple[str, float, float] | None:
        corners = (
            ("TL", MAT_TL[0] + 24.0, MAT_TL[1] + 24.0),
            ("TR", MAT_TR[0] - 24.0, MAT_TR[1] + 24.0),
            ("BL", MAT_BL[0] + 34.0, MAT_BL[1] - 20.0),
            ("BR", MAT_BR[0] - 34.0, MAT_BR[1] - 20.0),
        )
        for cid, cx, cy in corners:
            if math.hypot(x - cx, y - cy) <= 78.0:
                return cid, cx, cy
        return None

    def is_near_team_corner(self, x: float, y: float, team_id: int, radius: float = 115.0) -> bool:
        """True if (x, y) is inside Tag Team corner double-team activation zone (Team 0 = TL, Team 1 = TR)."""
        cx, cy = (294.0, 290.0) if int(team_id) == 0 else (986.0, 290.0)
        return math.hypot(float(x) - cx, float(y) - cy) <= float(radius)

    def try_pickup_ringside_weapon(self, x: float, y: float, radius: float = 96.0) -> str:
        """Pick up the closest available ringside weapon ('chair', 'kendo_stick', or 'bell_hammer')."""
        cands: list[tuple[float, str]] = []
        if self.chair_available:
            cands.append((math.hypot(x - self.chair_pos[0], y - self.chair_pos[1]), "chair"))
        if self.kendo_available:
            cands.append((math.hypot(x - self.kendo_pos[0], y - self.kendo_pos[1]), "kendo_stick"))
        if self.bell_hammer_available:
            cands.append((math.hypot(x - self.bell_hammer_pos[0], y - self.bell_hammer_pos[1]), "bell_hammer"))
        if not cands:
            return ""
        cands.sort(key=lambda item: item[0])
        dist, wkind = cands[0]
        if dist > radius:
            return ""
        if wkind == "chair":
            self.chair_available = False
        elif wkind == "kendo_stick":
            self.kendo_available = False
        elif wkind == "bell_hammer":
            self.bell_hammer_available = False
        return wkind

    def near_steel_steps(self, x: float, y: float) -> bool:
        """Return True if an outside-ring impact occurs on or directly against the solid steel ring steps."""
        return (not self.steel_cage) and self.steps_rect.inflate(42, 34).collidepoint(int(x), int(y))

    def try_break_table(self, x: float, y: float) -> bool:
        """If an impact lands near the intact announce table, smash it into splinters!"""
        if self.table_broken:
            return False
        if TABLE_RECT.inflate(70, 50).collidepoint(int(x), int(y)):
            self.table_broken = True
            cols = ((92, 96, 108), (196, 36, 44), (238, 198, 56), (48, 52, 60), (220, 214, 198))
            for _ in range(28):
                self.debris.append(DebrisParticle(TABLE_RECT.centerx + random.uniform(-90, 90), TABLE_RECT.top + 10, random.choice(cols)))
            return True
        return False

    @property
    def min_y(self) -> float:
        return MAT_TL[1] + 34.0

    @property
    def max_y(self) -> float:
        return MAT_BL[1] - 24.0

    def trigger_rope_bounce(
        self,
        side: str,
        strength: float = 28.0,
        world_y: float | None = None,
        world_x: float | None = None,
    ) -> None:
        self.rope_vel[side] += strength
        if side in ("left", "right") and world_y is not None:
            t = (float(world_y) - MAT_TL[1]) / max(1.0, float(MAT_BL[1] - MAT_TL[1]))
            self.rope_contact_t[side] = max(0.18, min(0.82, t))
        elif side in ("top", "bottom") and world_x is not None:
            x0, x1 = (MAT_TL[0], MAT_TR[0]) if side == "top" else (MAT_BL[0], MAT_BR[0])
            t = (float(world_x) - x0) / max(1.0, float(x1 - x0))
            self.rope_contact_t[side] = max(0.18, min(0.82, t))

    def trigger_mat_bounce(self, strength: float = 95.0) -> None:
        """Spring-loaded ring canvas bounce on heavy body slams, suplexes, piledrivers & falls!"""
        self.mat_bounce_vel = max(self.mat_bounce_vel, strength)

    def trigger_cage_shake(self, strength: float = 28.0) -> None:
        """Metallic wall shudder when a wrestler slams into the Big Blue Steel Cage!"""
        self.cage_shake_vel = max(self.cage_shake_vel, strength)

    def cage_door_rect_world(self) -> tuple[float, float, float]:
        """Return (door_min_x, door_max_x, door_y) in world coordinates (bottom-right hinged blue door!)."""
        return 920.0, 1085.0, self.max_y

    def nearest_cage_wall(self, x: float, y: float) -> tuple[str, float, float] | None:
        """Check if wrestler is close enough to back/left/right blue steel wall to latch on & climb!"""
        if not self.steel_cage:
            return None
        if y <= self.min_y + 24.0:
            return ("back", max(MAT_TL[0] + 64.0, min(MAT_TR[0] - 64.0, x)), self.min_y + 2.0)
        min_x, max_x = self.bounds_at_y(y)
        if x <= min_x + 28.0:
            return ("left", min_x + 4.0, max(self.min_y + 28.0, min(self.max_y - 28.0, y)))
        if x >= max_x - 28.0:
            return ("right", max_x - 4.0, max(self.min_y + 28.0, min(self.max_y - 28.0, y)))
        return None

    def near_cage_door(self, x: float, y: float) -> bool:
        if not self.steel_cage:
            return False
        d0, d1, dy = self.cage_door_rect_world()
        return (d0 - 36.0 <= x <= d1 + 36.0) and (y >= dy - 42.0)

    def update(self, dt: float) -> None:
        k = 290.0
        damping = 9.5
        for side in self.rope_flex:
            x = self.rope_flex[side]
            v = self.rope_vel[side]
            a = -k * x - damping * v
            v += a * dt
            x += v * dt
            if abs(x) < 0.08 and abs(v) < 0.15:
                x = 0.0
                v = 0.0
            self.rope_flex[side] = x
            self.rope_vel[side] = v
        # Ring canvas vertical flex spring
        ma = -520.0 * self.mat_bounce - 18.0 * self.mat_bounce_vel
        self.mat_bounce_vel += ma * dt
        self.mat_bounce += self.mat_bounce_vel * dt
        if abs(self.mat_bounce) < 0.05 and abs(self.mat_bounce_vel) < 0.1:
            self.mat_bounce = 0.0
            self.mat_bounce_vel = 0.0
        # Steel cage metallic rattle spring
        if self.steel_cage:
            ca = -640.0 * self.cage_shake - 15.0 * self.cage_shake_vel
            self.cage_shake_vel += ca * dt
            self.cage_shake += self.cage_shake_vel * dt
            if abs(self.cage_shake) < 0.04 and abs(self.cage_shake_vel) < 0.1:
                self.cage_shake = 0.0
                self.cage_shake_vel = 0.0
        self.debris = [d for d in self.debris if d.update(dt)]

    def _bake_arena_and_ring(self, spec: dict) -> pygame.Surface:
        surf = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        if self.crowd_bg is None:
            surf.fill((20, 24, 26))
            outer_floor = [(92, 168), (1188, 168), (1280, 720), (0, 720)]
            pygame.draw.polygon(surf, (30, 34, 38), outer_floor)

        mats_poly = [(140, 184), (1140, 184), (1272, 686), (8, 686)]
        pygame.draw.polygon(surf, spec["mats_col"], mats_poly)

        mat_glow = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        pygame.draw.ellipse(mat_glow, spec["mats_glow"], (90, 240, 1100, 420))
        mask_mats = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        pygame.draw.polygon(mask_mats, (255, 255, 255, 255), mats_poly)
        mat_glow.blit(mask_mats, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        surf.blit(mat_glow, (0, 0))

        seam_layer = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        for frac in (0.12, 0.25, 0.38, 0.50, 0.62, 0.75, 0.88):
            tx = int(140 + (1140 - 140) * frac)
            bx = int(8 + (1272 - 8) * frac)
            pygame.draw.line(seam_layer, (18, 24, 42, 140), (tx, 184), (bx, 686), 2)
            pygame.draw.line(seam_layer, (70, 88, 130, 65), (tx + 2, 184), (bx + 2, 686), 1)
        for ry in (240, 316, 404, 504, 616, 654):
            pygame.draw.line(seam_layer, (18, 24, 42, 135), (0, ry), (SCREEN_W, ry), 2)
            pygame.draw.line(seam_layer, (70, 88, 130, 60), (0, ry + 2), (SCREEN_W, ry + 2), 1)
        seam_layer.blit(mask_mats, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        surf.blit(seam_layer, (0, 0))
        pygame.draw.polygon(surf, (16, 20, 30), mats_poly, 3)

        shadow = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        pygame.draw.ellipse(
            shadow,
            (8, 10, 14, 195),
            (MAT_BL[0] - 26, MAT_BL[1] + APRON_H - 14, (MAT_BR[0] - MAT_BL[0]) + 52, 34),
        )
        surf.blit(shadow, (0, 0))

        apron_rect = pygame.Rect(MAT_BL[0], MAT_BL[1], MAT_BR[0] - MAT_BL[0], APRON_H)
        pygame.draw.rect(surf, spec["apron_base"], apron_rect)
        apron_w = apron_rect.w
        fr0, fr1 = spec["apron_fold_r"]
        fg0, fg1 = spec["apron_fold_g"]
        fb0, fb1 = spec["apron_fold_b"]
        for dx in range(apron_w):
            w1 = 0.5 + 0.5 * math.sin(dx * 2.0 * math.pi / 44.0)
            w2 = 0.5 + 0.5 * math.sin(dx * 2.0 * math.pi / 22.0 + 0.8)
            fold = 0.72 * w1 + 0.28 * w2
            r = min(255, int(fr0 + fr1 * (fold ** 1.3)))
            g = min(255, int(fg0 + fg1 * (fold ** 1.3)))
            b = min(255, int(fb0 + fb1 * (fold ** 1.2)))
            x = apron_rect.left + dx
            pygame.draw.line(surf, (r, g, b), (x, apron_rect.top + 10), (x, apron_rect.bottom - 2), 1)

        fade = pygame.Surface((apron_w, APRON_H), pygame.SRCALPHA)
        for dy in range(APRON_H):
            t = dy / APRON_H
            alpha = int(110 * (t ** 1.5))
            pygame.draw.line(fade, (6, 10, 24, alpha), (0, dy), (apron_w, dy))
        surf.blit(fade, apron_rect.topleft)

        pygame.draw.rect(surf, spec["apron_top"], (apron_rect.left, apron_rect.top, apron_w, 12))
        pygame.draw.line(surf, spec["apron_top_hi"], (apron_rect.left, apron_rect.top + 2), (apron_rect.right, apron_rect.top + 2), 3)
        pygame.draw.line(surf, (16, 24, 52), (apron_rect.left, apron_rect.top + 12), (apron_rect.right, apron_rect.top + 12), 2)

        # Promotion-Specific Iconic Front Apron Artwork (WWF Royal Blue Crests / WCW Nitro Black & Gold / ECW Hardcore!)
        apr_st = spec.get("apron_style", "wwf" if spec.get("apron_crests") else "plain")
        if apr_st == "wwf":
            # Crisp icy-blue vertical drape highlights dangling down from top lip
            for gx in range(apron_rect.left + 12, apron_rect.right - 12, 28):
                drop_h = 18 + (gx * 7) % 18
                pygame.draw.line(surf, spec["apron_top_hi"], (gx, apron_rect.top + 6), (gx, apron_rect.top + drop_h), 3)
                pygame.draw.line(surf, (24, 72, 186), (gx + 3, apron_rect.top + 10), (gx + 3, apron_rect.top + drop_h + 14), 2)
            # Three bold angled golden double-lined retro federation crests across the pleated front skirt!
            for cr_x in (apron_rect.left + 110, apron_rect.centerx, apron_rect.right - 110):
                self._draw_retro_crest(surf, cr_x, apron_rect.top + 58, scale_x=1.08, scale_y=0.92, tilt=0.28)
        elif apr_st == "wcw":
            # Iconic 1997 WCW Monday Nitro Black Skirt: Electric Gold + Cobalt Blue Racing Stripes & 3 Chrome/Gold WCW Badges!
            pygame.draw.rect(surf, (32, 92, 206), (apron_rect.left + 2, apron_rect.top + 12, apron_w - 4, 6))
            pygame.draw.line(surf, (124, 188, 248), (apron_rect.left + 2, apron_rect.top + 13), (apron_rect.right - 2, apron_rect.top + 13), 2)
            pygame.draw.line(surf, (236, 190, 34), (apron_rect.left + 6, apron_rect.bottom - 9), (apron_rect.right - 6, apron_rect.bottom - 9), 4)
            pygame.draw.line(surf, (32, 92, 206), (apron_rect.left + 6, apron_rect.bottom - 4), (apron_rect.right - 6, apron_rect.bottom - 4), 2)
            for cr_x in (apron_rect.left + 144, apron_rect.centerx, apron_rect.right - 144):
                self._draw_wcw_logo(surf, cr_x, apron_rect.top + 56, scale_x=0.90, scale_y=0.84, tilt=0.14)
        elif apr_st == "ecw":
            # Iconic South Philly ECW Arena Black Canvas Skirt: Industrial Hazard Top Trim & 3 Jagged Crimson/White ECW Stencils!
            haz_y = apron_rect.top + 10
            pygame.draw.rect(surf, (22, 22, 24), (apron_rect.left + 2, haz_y, apron_w - 4, 9))
            for hx in range(apron_rect.left + 4, apron_rect.right - 16, 26):
                pygame.draw.polygon(surf, (238, 194, 34), [(hx, haz_y + 8), (hx + 10, haz_y), (hx + 20, haz_y), (hx + 10, haz_y + 8)])
            pygame.draw.line(surf, (198, 26, 32), (apron_rect.left + 4, apron_rect.bottom - 8), (apron_rect.right - 4, apron_rect.bottom - 8), 4)
            for cr_x in (apron_rect.left + 142, apron_rect.centerx, apron_rect.right - 142):
                self._draw_ecw_logo(surf, cr_x, apron_rect.top + 58, scale_x=0.94, scale_y=0.84, tilt=0.10)
        elif apr_st == "wrestlemania":
            # Grandest Stage Royal-Blue & Championship Gold Apron with flanking Gold Stars + Crimson/Gold Marquee!
            pygame.draw.line(surf, (206, 32, 40), (apron_rect.left + 2, apron_rect.top + 14), (apron_rect.right - 2, apron_rect.top + 14), 5)
            pygame.draw.line(surf, (238, 192, 38), (apron_rect.left + 4, apron_rect.bottom - 10), (apron_rect.right - 4, apron_rect.bottom - 10), 5)
            pygame.draw.line(surf, (248, 236, 152), (apron_rect.left + 4, apron_rect.bottom - 12), (apron_rect.right - 4, apron_rect.bottom - 12), 2)
            # Center gold-framed royal marquee plate (clean backing for native 32-bit "WRESTLEMANIA" text!)
            mb = pygame.Rect(apron_rect.centerx - 224, apron_rect.top + 22, 448, 60)
            pygame.draw.rect(surf, (10, 18, 52), mb.inflate(8, 8), border_radius=6)
            pygame.draw.rect(surf, (238, 192, 38), mb.inflate(4, 4), 3, border_radius=5)
            pygame.draw.rect(surf, (18, 42, 128), mb, border_radius=4)
            # Flanking championship gold starbursts left & right
            for sx_star in (apron_rect.left + 148, apron_rect.right - 148):
                self._draw_star_poly(surf, sx_star, apron_rect.top + 54, 34, 15, (238, 192, 38), (12, 20, 56))
                self._draw_star_poly(surf, sx_star, apron_rect.top + 54, 20, 9, (248, 234, 132), None)
        elif apr_st == "royal_rumble":
            # Vibrant Royal-Blue, Scarlet-Red & Gold Starburst Apron with flanking Royal Rumble Medallions!
            pygame.draw.rect(surf, (238, 192, 38), (apron_rect.left + 2, apron_rect.top + 12, apron_w - 4, 5))
            pygame.draw.rect(surf, (24, 68, 192), (apron_rect.left + 2, apron_rect.bottom - 12, apron_w - 4, 9))
            pygame.draw.line(surf, (238, 192, 38), (apron_rect.left + 2, apron_rect.bottom - 13), (apron_rect.right - 2, apron_rect.bottom - 13), 3)
            mb = pygame.Rect(apron_rect.centerx - 216, apron_rect.top + 22, 432, 60)
            pygame.draw.rect(surf, (14, 20, 58), mb.inflate(8, 8), border_radius=6)
            pygame.draw.rect(surf, (238, 192, 38), mb.inflate(4, 4), 3, border_radius=5)
            pygame.draw.rect(surf, (22, 54, 156), mb, border_radius=4)
            for sx_m in (apron_rect.left + 150, apron_rect.right - 150):
                pygame.draw.circle(surf, (14, 20, 56), (sx_m, apron_rect.top + 54), 34)
                pygame.draw.circle(surf, (24, 72, 196), (sx_m, apron_rect.top + 54), 30)
                pygame.draw.circle(surf, (238, 192, 38), (sx_m, apron_rect.top + 54), 30, 4)
                self._draw_star_poly(surf, sx_m, apron_rect.top + 54, 22, 10, (246, 214, 66), (14, 20, 56))
        elif apr_st == "summerslam":
            # Iconic 1990s Neon Teal, Hot-Pink & Sunshine-Gold Retro Wave SummerSlam Skirt!
            wy = apron_rect.top + 12
            pygame.draw.rect(surf, (244, 198, 38), (apron_rect.left + 2, wy, apron_w - 4, 6))
            # Neon hot-pink retro zig-zag surf wave band along bottom
            zpts = []
            for zx in range(apron_rect.left + 4, apron_rect.right - 4, 26):
                zpts.append((zx, apron_rect.bottom - 14))
                zpts.append((zx + 13, apron_rect.bottom - 6))
            if len(zpts) >= 2:
                pygame.draw.lines(surf, (238, 56, 146), False, zpts, 5)
                pygame.draw.lines(surf, (248, 224, 78), False, [(x, y - 3) for x, y in zpts], 2)
            mb = pygame.Rect(apron_rect.centerx - 210, apron_rect.top + 23, 420, 56)
            pygame.draw.rect(surf, (24, 12, 42), mb.inflate(8, 8), border_radius=8)
            pygame.draw.rect(surf, (238, 56, 146), mb.inflate(4, 4), 3, border_radius=7)
            pygame.draw.rect(surf, (38, 18, 72), mb, border_radius=6)
            for sx_s in (apron_rect.left + 150, apron_rect.right - 150):
                self._draw_summerslam_sun(surf, sx_s, apron_rect.top + 52, 30)
        elif apr_st == "starrcade":
            # WCW Starrcade Midnight-Navy Starfield Skirt with Chrome & Gold Marquee + Twin 5-Point Starbursts!
            rng_st = random.Random(199712)
            for _ in range(90):
                stx = rng_st.randint(apron_rect.left + 10, apron_rect.right - 10)
                sty = rng_st.randint(apron_rect.top + 16, apron_rect.bottom - 12)
                pygame.draw.rect(surf, (226, 232, 246) if rng_st.random() < 0.65 else (242, 204, 58), (stx, sty, 3, 3))
            pygame.draw.line(surf, (238, 194, 42), (apron_rect.left + 2, apron_rect.top + 14), (apron_rect.right - 2, apron_rect.top + 14), 4)
            pygame.draw.line(surf, (196, 206, 226), (apron_rect.left + 4, apron_rect.bottom - 9), (apron_rect.right - 4, apron_rect.bottom - 9), 4)
            mb = pygame.Rect(apron_rect.centerx - 208, apron_rect.top + 22, 416, 60)
            pygame.draw.rect(surf, (8, 12, 32), mb.inflate(8, 8), border_radius=6)
            pygame.draw.rect(surf, (206, 214, 232), mb.inflate(4, 4), 3, border_radius=5)
            pygame.draw.rect(surf, (16, 26, 74), mb, border_radius=4)
            for sx_s in (apron_rect.left + 150, apron_rect.right - 150):
                self._draw_star_poly(surf, sx_s, apron_rect.top + 54, 34, 14, (238, 196, 44), (8, 12, 32))
                self._draw_star_poly(surf, sx_s, apron_rect.top + 54, 21, 8, (234, 240, 248), None)
        elif apr_st == "halloween_havoc":
            # Iconic WCW Halloween Havoc Jet-Black Skirt with Slime-Purple Jagged Drips & Twin Glowing Jack-o'-Lanterns!
            # Dripping neon-purple slime teeth hanging from the glowing orange top lip
            for dx_dr in range(apron_rect.left + 6, apron_rect.right - 10, 24):
                dh = 12 + (dx_dr * 13) % 18
                pygame.draw.polygon(surf, (132, 38, 194), [(dx_dr, apron_rect.top + 12), (dx_dr + 18, apron_rect.top + 12), (dx_dr + 9, apron_rect.top + 12 + dh)])
                pygame.draw.circle(surf, (168, 72, 232), (dx_dr + 9, apron_rect.top + 11 + dh), 3)
            pygame.draw.line(surf, (236, 108, 18), (apron_rect.left + 4, apron_rect.bottom - 8), (apron_rect.right - 4, apron_rect.bottom - 8), 4)
            mb = pygame.Rect(apron_rect.centerx - 236, apron_rect.top + 24, 472, 56)
            pygame.draw.rect(surf, (10, 6, 14), mb.inflate(8, 8), border_radius=6)
            pygame.draw.rect(surf, (236, 108, 18), mb.inflate(4, 4), 3, border_radius=5)
            pygame.draw.rect(surf, (26, 12, 38), mb, border_radius=4)
            for sx_p in (apron_rect.left + 152, apron_rect.right - 152):
                self._draw_pumpkin_icon(surf, sx_p, apron_rect.top + 54, 30)
        elif apr_st == "survivor_series":
            # Classic WWF Survivor Series Black & Deep-Crimson Diagonal Sash Skirt + Metallic Gold Shields!
            for sx_d in range(apron_rect.left - 40, apron_rect.right + 40, 72):
                pygame.draw.polygon(
                    surf, (96, 14, 20),
                    [(sx_d, apron_rect.bottom - 2), (sx_d + 28, apron_rect.bottom - 2), (sx_d + 54, apron_rect.top + 14), (sx_d + 26, apron_rect.top + 14)],
                )
            pygame.draw.line(surf, (238, 194, 44), (apron_rect.left + 2, apron_rect.top + 13), (apron_rect.right - 2, apron_rect.top + 13), 4)
            pygame.draw.line(surf, (196, 24, 32), (apron_rect.left + 4, apron_rect.bottom - 9), (apron_rect.right - 4, apron_rect.bottom - 9), 5)
            pygame.draw.line(surf, (238, 194, 44), (apron_rect.left + 4, apron_rect.bottom - 12), (apron_rect.right - 4, apron_rect.bottom - 12), 2)
            mb = pygame.Rect(apron_rect.centerx - 232, apron_rect.top + 22, 464, 58)
            pygame.draw.rect(surf, (12, 8, 10), mb.inflate(8, 8), border_radius=5)
            pygame.draw.rect(surf, (238, 194, 44), mb.inflate(4, 4), 3, border_radius=4)
            pygame.draw.rect(surf, (126, 16, 22), mb, border_radius=3)
            for sx_sh in (apron_rect.left + 150, apron_rect.right - 150):
                self._draw_survivor_shield(surf, sx_sh, apron_rect.top + 54, 0.92)
        elif spec.get("apron_banner"):
            bx, by, bw, bh = apron_rect.centerx - 246, apron_rect.top + 22, 492, 64
            pygame.draw.rect(surf, (12, 24, 72), (bx - 4, by - 4, bw + 8, bh + 8), border_radius=4)
            pygame.draw.rect(surf, (238, 196, 44), (bx - 2, by - 2, bw + 4, bh + 4), 3, border_radius=4)
            pygame.draw.rect(surf, (18, 46, 138), (bx, by, bw, bh))
            for side_x in (bx + 12, bx + bw - 92):
                pygame.draw.rect(surf, (216, 32, 40), (side_x, by + 12, 80, 10))
                pygame.draw.rect(surf, (242, 244, 248), (side_x, by + 27, 80, 10))
                pygame.draw.rect(surf, (38, 108, 232), (side_x, by + 42, 80, 10))
            pygame.draw.line(surf, (238, 196, 44), (apron_rect.left + 8, apron_rect.bottom - 8), (apron_rect.right - 8, apron_rect.bottom - 8), 3)

        pygame.draw.rect(surf, (14, 18, 28), apron_rect, 2)

        mat_layer = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        mat_poly = [MAT_TL, MAT_TR, MAT_BR, MAT_BL]
        m0_r, m0_g, m0_b = spec["mat_outer"]
        md_r, md_g, md_b = spec["mat_delta"]
        pygame.draw.polygon(mat_layer, (m0_r, m0_g, m0_b), mat_poly)

        cx, cy = 640, 352
        steps = 36
        for i in range(steps):
            t = i / (steps - 1)
            rx = int(510 * (1.0 - 0.76 * t))
            ry = int(162 * (1.0 - 0.76 * t))
            c_r = min(255, int(m0_r + md_r * t))
            c_g = min(255, int(m0_g + md_g * t))
            c_b = min(255, int(m0_b + md_b * t))
            pygame.draw.ellipse(mat_layer, (c_r, c_g, c_b), (cx - rx, cy - ry, rx * 2, ry * 2))

        weave = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        for y in range(MAT_TL[1], MAT_BL[1], 4):
            pygame.draw.line(weave, (84, 96, 118, 14), (MAT_BL[0], y), (MAT_BR[0], y), 1)
        for frac in (0.28, 0.50, 0.72):
            tx = int(MAT_TL[0] + (MAT_TR[0] - MAT_TL[0]) * frac)
            bx = int(MAT_BL[0] + (MAT_BR[0] - MAT_BL[0]) * frac)
            pygame.draw.line(weave, (108, 120, 142, 34), (tx, MAT_TL[1] + 6), (bx, MAT_BL[1] - 6), 1)
        inset = [
            (MAT_TL[0] + 24, MAT_TL[1] + 14),
            (MAT_TR[0] - 24, MAT_TR[1] + 14),
            (MAT_BR[0] - 34, MAT_BR[1] - 18),
            (MAT_BL[0] + 34, MAT_BL[1] - 18),
        ]
        pygame.draw.polygon(weave, (92, 108, 136, 56), inset, 2)
        if spec.get("mat_grain"):
            # Authentic 16/32-bit subtle speckled canvas grain (matches 1993 WWF Royal Rumble matte mat!)
            rng_g = random.Random(1993)
            for _ in range(900):
                gx = rng_g.randint(MAT_BL[0] + 12, MAT_BR[0] - 12)
                gy = rng_g.randint(MAT_TL[1] + 6, MAT_BL[1] - 6)
                c_dot = (128, 132, 152, 44) if rng_g.random() < 0.55 else (196, 200, 218, 38)
                pygame.draw.rect(weave, c_dot, (gx, gy, 3, 2))
        if spec.get("mat_scuffs"):
            # Gritty South Philly ECW Arena scuffed boot marks & dark weathered canvas wear patches!
            rng_sc = random.Random(199823)
            for _ in range(65):
                sx = rng_sc.randint(MAT_TL[0] + 30, MAT_TR[0] - 30)
                sy = rng_sc.randint(MAT_TL[1] + 20, MAT_BL[1] - 24)
                sw = rng_sc.randint(14, 46)
                sh = rng_sc.randint(4, 14)
                pygame.draw.ellipse(weave, (96, 88, 78, 52), (sx, sy, sw, sh))
            for _ in range(32):
                sx = rng_sc.randint(MAT_TL[0] + 50, MAT_TR[0] - 50)
                sy = rng_sc.randint(MAT_TL[1] + 30, MAT_BL[1] - 30)
                pygame.draw.line(weave, (74, 68, 62, 68), (sx, sy), (sx + rng_sc.randint(-26, 26), sy + rng_sc.randint(-8, 8)), 2)
        # Theatrical Overhead PPV Arena Spotlight + Corner/Edge Depth Shading (drawn BEFORE center logo!)
        pygame.draw.ellipse(weave, (255, 252, 238, 22), (cx - 290, cy - 86, 580, 172))
        pygame.draw.ellipse(weave, (255, 254, 246, 16), (cx - 168, cy - 50, 336, 100))
        # Subtle dark corner post cast shadows & back-rope drop shadow on canvas!
        for cpx, cpy, sr in ((MAT_TL[0] + 18, MAT_TL[1] + 10, 44), (MAT_TR[0] - 18, MAT_TR[1] + 10, 44), (MAT_BL[0] + 22, MAT_BL[1] - 12, 54), (MAT_BR[0] - 22, MAT_BR[1] - 12, 54)):
            pygame.draw.ellipse(weave, (12, 18, 34, 62), (cpx - sr, cpy - sr // 3, sr * 2, int(sr * 0.66)))
        pygame.draw.line(weave, (14, 20, 36, 68), (MAT_TL[0] + 10, MAT_TL[1] + 5), (MAT_TR[0] - 10, MAT_TR[1] + 5), 10)
        mat_layer.blit(weave, (0, 0))
        logo_st = spec.get("mat_logo_style", "wwf" if spec.get("apron_crests") else "none")
        if logo_st == "wwf":
            # Bold Iconic Perspective-Projected Gold Center Federation Crest on the Ring Mat!
            logo_layer = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            self._draw_retro_crest(logo_layer, cx, cy + 12, scale_x=2.45, scale_y=1.30, tilt=0.0, alpha=214)
            mat_layer.blit(logo_layer, (0, 0))
        elif logo_st == "wcw":
            # Iconic 1997 WCW MONDAY NITRO Perspective Chrome & Gold Center Mat Emblem!
            logo_layer = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            self._draw_wcw_logo(logo_layer, cx, cy + 10, scale_x=2.30, scale_y=1.32, tilt=0.0, alpha=224)
            mat_layer.blit(logo_layer, (0, 0))
        elif logo_st == "ecw":
            # Iconic South Philly ECW Hardcore Distressed Crimson/White Center Mat Stencil!
            logo_layer = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            self._draw_ecw_logo(logo_layer, cx, cy + 12, scale_x=2.32, scale_y=1.30, tilt=0.0, alpha=222)
            mat_layer.blit(logo_layer, (0, 0))
        elif logo_st == "wrestlemania":
            logo_layer = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            self._draw_wrestlemania_logo(logo_layer, cx, cy + 10, alpha=222)
            mat_layer.blit(logo_layer, (0, 0))
        elif logo_st == "royal_rumble":
            logo_layer = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            self._draw_royal_rumble_logo(logo_layer, cx, cy + 10, alpha=222)
            mat_layer.blit(logo_layer, (0, 0))
        elif logo_st == "summerslam":
            logo_layer = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            self._draw_summerslam_logo(logo_layer, cx, cy + 10, alpha=222)
            mat_layer.blit(logo_layer, (0, 0))
        elif logo_st == "starrcade":
            logo_layer = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            self._draw_starrcade_logo(logo_layer, cx, cy + 10, alpha=224)
            mat_layer.blit(logo_layer, (0, 0))
        elif logo_st == "halloween_havoc":
            logo_layer = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            self._draw_halloween_havoc_logo(logo_layer, cx, cy + 10, alpha=226)
            mat_layer.blit(logo_layer, (0, 0))
        elif logo_st == "survivor_series":
            logo_layer = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            self._draw_survivor_series_logo(logo_layer, cx, cy + 10, alpha=224)
            mat_layer.blit(logo_layer, (0, 0))
        elif spec.get("mat_ring_logo") is not None:
            lcol = spec["mat_ring_logo"]
            logo_layer = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            pygame.draw.ellipse(logo_layer, lcol, (cx - 118, cy - 38, 236, 76), 4)
            pygame.draw.ellipse(logo_layer, lcol, (cx - 96, cy - 30, 192, 60), 2)
            mat_layer.blit(logo_layer, (0, 0))

        mask = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        pygame.draw.polygon(mask, (255, 255, 255, 255), mat_poly)
        mat_layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        surf.blit(mat_layer, (0, 0))

        outer_trim = [
            (MAT_TL[0] - 8, MAT_TL[1] - 4),
            (MAT_TR[0] + 8, MAT_TR[1] - 4),
            (MAT_BR[0] + 10, MAT_BR[1] + 2),
            (MAT_BL[0] - 10, MAT_BL[1] + 2),
        ]
        pygame.draw.polygon(surf, spec["mat_trim"], outer_trim, 10)
        pygame.draw.polygon(surf, (18, 22, 32), mat_poly, 2)

        steps_x, steps_y = 66, 560
        for tier, (w_s, h_s, dy) in enumerate(((46, 18, 0), (54, 18, 16), (62, 18, 32))):
            rx = steps_x - tier * 8
            ry = steps_y + dy
            pygame.draw.rect(surf, (18, 22, 26), (rx - 2, ry - 2, w_s + 4, h_s + 4), border_radius=2)
            pygame.draw.rect(surf, (144, 152, 164), (rx, ry, w_s, h_s))
            pygame.draw.rect(surf, (198, 206, 218), (rx + 2, ry + 2, w_s - 4, 5))
            pygame.draw.rect(surf, (92, 98, 110), (rx, ry + h_s - 5, w_s, 5))

        return surf

    def _bake_announce_table(self, broken: bool, spec: dict) -> pygame.Surface:
        surf = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        tx, ty, tw, th = TABLE_RECT.x, TABLE_RECT.y, TABLE_RECT.w, TABLE_RECT.h
        stripe_c = spec["table_stripe"]
        gold_c = spec["table_gold"]
        pygame.draw.ellipse(surf, (8, 10, 14, 175), (tx - 16, ty + th - 10, tw + 32, 24))

        if broken:
            left_half = [(tx + 6, ty + 34), (tx + tw // 2 - 4, ty + 52), (tx + tw // 2 - 14, ty + 74), (tx, ty + 62)]
            right_half = [(tx + tw // 2 + 4, ty + 52), (tx + tw - 6, ty + 34), (tx + tw, ty + 62), (tx + tw // 2 + 14, ty + 74)]
            col_br = (138, 96, 54) if spec.get("table_wood") else (44, 48, 54)
            pygame.draw.polygon(surf, col_br, left_half)
            pygame.draw.polygon(surf, col_br, right_half)
            pygame.draw.polygon(surf, (14, 16, 20), left_half, 2)
            pygame.draw.polygon(surf, (14, 16, 20), right_half, 2)
            pygame.draw.line(surf, stripe_c, (tx + 8, ty + 56), (tx + tw // 2 - 10, ty + 68), 4)
            pygame.draw.line(surf, stripe_c, (tx + tw // 2 + 10, ty + 68), (tx + tw - 8, ty + 56), 4)
            pygame.draw.rect(surf, (38, 42, 48), (tx + 24, ty + 58, 36, 18), border_radius=2)
            return surf

        top_poly = [(tx + 12, ty), (tx + tw - 12, ty), (tx + tw, ty + 24), (tx, ty + 24)]
        if spec.get("table_wood"):
            # Iconic ECW Raw Plywood Folding Table (warm weathered pine planks + steel folding legs + crimson tape!)
            pygame.draw.polygon(surf, (164, 118, 68), top_poly)
            pygame.draw.line(surf, (124, 84, 42), (tx + 6, ty + 11), (tx + tw - 6, ty + 11), 2)
            pygame.draw.line(surf, (206, 164, 108), (tx + 14, ty + 3), (tx + tw - 14, ty + 3), 2)
            pygame.draw.polygon(surf, (46, 32, 18), top_poly, 2)
            skirt = pygame.Rect(tx, ty + 24, tw, th - 24)
            pygame.draw.rect(surf, (18, 18, 22), skirt)
            # Exposed steel folding legs & cross-frame beneath wooden tabletop
            for lx in (tx + 22, tx + tw - 30):
                pygame.draw.rect(surf, (112, 118, 128), (lx, skirt.top + 4, 8, skirt.h - 6))
                pygame.draw.line(surf, (192, 198, 210), (lx + 1, skirt.top + 4), (lx + 1, skirt.bottom - 2), 2)
            pygame.draw.rect(surf, stripe_c, (skirt.left + 2, skirt.top + 2, skirt.w - 4, 6))
            pygame.draw.rect(surf, gold_c, (skirt.left + 2, skirt.top + 8, skirt.w - 4, 3))
            pygame.draw.rect(surf, (12, 14, 18), skirt, 2)
        else:
            pygame.draw.polygon(surf, (62, 66, 74), top_poly)
            pygame.draw.polygon(surf, (96, 102, 114), top_poly, 2)
            pygame.draw.line(surf, (132, 138, 150), (tx + 14, ty + 2), (tx + tw - 14, ty + 2), 2)

            skirt = pygame.Rect(tx, ty + 24, tw, th - 24)
            pygame.draw.rect(surf, (20, 22, 28), skirt)
            for dx in range(0, tw, 18):
                pygame.draw.line(surf, (34, 38, 46), (tx + dx + 4, skirt.top + 2), (tx + dx + 4, skirt.bottom - 2), 4)
                pygame.draw.line(surf, (12, 14, 18), (tx + dx, skirt.top + 2), (tx + dx, skirt.bottom - 2), 2)
            pygame.draw.rect(surf, stripe_c, (skirt.left + 2, skirt.top + 3, skirt.w - 4, 5))
            pygame.draw.rect(surf, gold_c, (skirt.left + 2, skirt.top + 8, skirt.w - 4, 2))
            pygame.draw.rect(surf, (12, 14, 18), skirt, 2)

        for mx in (tx + 46, tx + 178):
            pygame.draw.rect(surf, (16, 18, 22), (mx - 2, ty - 14, 48, 26), border_radius=3)
            pygame.draw.rect(surf, (44, 48, 56), (mx, ty - 12, 44, 22), border_radius=2)
            pygame.draw.rect(surf, (38, 86, 118), (mx + 4, ty - 9, 36, 15))
            pygame.draw.line(surf, (112, 184, 222), (mx + 6, ty - 7), (mx + 22, ty - 7), 2)
            mic_x = mx + 56
            pygame.draw.line(surf, (20, 22, 26), (mic_x, ty + 14), (mic_x + 4, ty - 4), 3)
            pygame.draw.circle(surf, (196, 204, 214), (mic_x + 4, ty - 6), 4)
            pygame.draw.circle(surf, (18, 20, 24), (mic_x + 4, ty - 6), 4, 1)

        pygame.draw.polygon(
            surf,
            (226, 222, 210),
            [(tx + 124, ty + 6), (tx + 158, ty + 6), (tx + 162, ty + 18), (tx + 120, ty + 18)],
        )
        return surf

    @staticmethod
    def _draw_retro_crest(
        surf: pygame.Surface,
        cx: int,
        cy: int,
        scale_x: float = 1.0,
        scale_y: float = 1.0,
        tilt: float = 0.0,
        alpha: int = 255,
    ) -> None:
        """Draw a bold 1990s Golden-Era angular interlocking double-ribbon federation crest (W-F style)."""
        # Classic bold angular double-stroke chevron ribbon geometry in local coords [-64..64, -36..36]
        def xform(pts):
            out = []
            for x, y in pts:
                tx = x + y * tilt
                out.append((int(round(cx + tx * scale_x)), int(round(cy + y * scale_y))))
            return out

        outer_w = [
            (-64, -34), (-38, 34), (-16, 34), (0, -4), (16, 34), (38, 34),
            (64, -34), (46, -34), (27, 14), (10, -26), (-10, -26), (-27, 14), (-46, -34),
        ]
        inner_rib = [
            (-52, -34), (-29, 24), (-21, 24), (-3, -16), (3, -16), (21, 24), (29, 24), (52, -34),
        ]
        f_bar_1 = [(14, -34), (66, -34), (60, -20), (20, -20)]
        f_bar_2 = [(24, -10), (54, -10), (49, 4), (29, 4)]

        lw_out = max(2, int(round(5.5 * min(scale_x, scale_y))))
        lw_mid = max(2, int(round(3.5 * min(scale_x, scale_y))))
        c_edge = (182, 92, 14, alpha) if alpha < 255 else (182, 92, 14)
        c_gold = (242, 178, 28, alpha) if alpha < 255 else (242, 178, 28)
        c_hi = (255, 224, 86, alpha) if alpha < 255 else (255, 224, 86)

        pts_w = xform(outer_w)
        pts_in = xform(inner_rib)
        pts_f1 = xform(f_bar_1)
        pts_f2 = xform(f_bar_2)
        pygame.draw.polygon(surf, c_edge, pts_w, lw_out + 2)
        pygame.draw.polygon(surf, c_gold, pts_w, lw_out)
        pygame.draw.lines(surf, c_hi, False, pts_in, max(1, lw_mid - 1))
        pygame.draw.polygon(surf, c_edge, pts_f1, lw_mid + 2)
        pygame.draw.polygon(surf, c_gold, pts_f1, lw_mid)
        pygame.draw.polygon(surf, c_edge, pts_f2, lw_mid + 2)
        pygame.draw.polygon(surf, c_gold, pts_f2, lw_mid)

    @staticmethod
    def _draw_wcw_logo(
        surf: pygame.Surface,
        cx: int,
        cy: int,
        scale_x: float = 1.0,
        scale_y: float = 1.0,
        tilt: float = 0.0,
        alpha: int = 255,
    ) -> None:
        """Draw bold 1997 WCW MONDAY NITRO beveled chrome-silver & gold wing emblem (readable at 640x360!)."""
        def xform(pts):
            out = []
            for x, y in pts:
                tx = x + y * tilt
                out.append((int(round(cx + tx * scale_x)), int(round(cy + y * scale_y))))
            return out

        def col(rgb):
            return (*rgb, alpha) if alpha < 255 else rgb

        # Dark cobalt-steel beveled shield & twin electric-gold Nitro side lightning wings!
        shield = [(-82, -24), (-66, -34), (66, -34), (82, -24), (86, 6), (62, 32), (-62, 32), (-86, 6)]
        wing_l = [(-84, -14), (-106, -18), (-92, -4), (-102, 8), (-82, 4)]
        wing_r = [(84, -14), (106, -18), (92, -4), (102, 8), (82, 4)]
        nitro_bar = [(-56, 17), (56, 17), (48, 29), (-48, 29)]

        pygame.draw.polygon(surf, col((12, 16, 26)), xform(shield))
        pygame.draw.polygon(surf, col((22, 44, 96)), xform([(x * 0.92, y * 0.88) for x, y in shield]))
        pygame.draw.polygon(surf, col((236, 190, 34)), xform(wing_l))
        pygame.draw.polygon(surf, col((236, 190, 34)), xform(wing_r))
        pygame.draw.polygon(surf, col((14, 16, 24)), xform(wing_l), max(2, int(2.2 * scale_y)))
        pygame.draw.polygon(surf, col((14, 16, 24)), xform(wing_r), max(2, int(2.2 * scale_y)))
        pygame.draw.polygon(surf, col((236, 190, 34)), xform(shield), max(2, int(3.8 * min(scale_x, scale_y))))
        # Nitro gold/amber underline bar
        pygame.draw.polygon(surf, col((228, 176, 28)), xform(nitro_bar))
        pygame.draw.polygon(surf, col((14, 16, 24)), xform(nitro_bar), max(1, int(2.0 * scale_y)))

        # Crisp bold angular metallic chrome-silver "W C W" block strokes!
        lw = max(3, int(round(7.5 * min(scale_x, scale_y))))
        lw_sh = lw + max(3, int(round(4.0 * min(scale_x, scale_y))))
        lw_hi = max(1, lw // 3)
        w1 = [(-68, -22), (-58, 8), (-46, -10), (-34, 8), (-24, -22)]
        c_pts = [(16, -22), (-12, -22), (-16, -8), (-12, 8), (16, 8)]
        w2 = [(24, -22), (34, 8), (46, -10), (58, 8), (68, -22)]
        for glyph in (w1, c_pts, w2):
            pts = xform(glyph)
            pts_sh = [(px + 2, py + 3) for px, py in pts]
            pygame.draw.lines(surf, col((10, 12, 20)), False, pts_sh, lw_sh)
            pygame.draw.lines(surf, col((196, 208, 226)), False, pts, lw)
            pygame.draw.lines(surf, col((244, 246, 248)), False, [(px, py - 1) for px, py in pts], lw_hi)

    @staticmethod
    def _draw_ecw_logo(
        surf: pygame.Surface,
        cx: int,
        cy: int,
        scale_x: float = 1.0,
        scale_y: float = 1.0,
        tilt: float = 0.0,
        alpha: int = 255,
    ) -> None:
        """Draw bold South Philly ECW hardcore jagged crimson & chalk-white stencil logo!"""
        def xform(pts):
            out = []
            for x, y in pts:
                tx = x + y * tilt
                out.append((int(round(cx + tx * scale_x)), int(round(cy + y * scale_y))))
            return out

        def col(rgb):
            return (*rgb, alpha) if alpha < 255 else rgb

        # Gritty distressed black stencil backing + jagged red-yellow hardcore slash bars
        back_tag = [(-86, -26), (82, -32), (88, 24), (-82, 30)]
        slash_top = [(-78, -32), (86, -28), (78, -22), (-84, -26)]
        slash_bot = [(-84, 24), (82, 18), (76, 26), (-88, 32)]
        pygame.draw.polygon(surf, col((14, 14, 16)), xform(back_tag))
        pygame.draw.polygon(surf, col((236, 194, 34)), xform(slash_top))
        pygame.draw.polygon(surf, col((236, 194, 34)), xform(slash_bot))

        # Jagged high-contrast chalk-white outline + blood-crimson inner fill "E C W"!
        lw_out = max(4, int(round(12.5 * min(scale_x, scale_y))))
        lw_in = max(3, int(round(7.0 * min(scale_x, scale_y))))
        # E: sharp slanted industrial stencil strokes
        e_spine = [(-32, -20), (-64, -20), (-70, 16), (-36, 16)]
        e_mid = [(-66, -2), (-40, -2)]
        # C: aggressive angular bracket
        c_pts = [(12, -20), (-16, -20), (-22, 16), (10, 16)]
        # W: sharp jagged spikes
        w_pts = [(22, -20), (30, 16), (46, -6), (56, 16), (72, -20)]

        for stroke in (e_spine, e_mid, c_pts, w_pts):
            pts = xform(stroke)
            pts_sh = [(px + 3, py + 3) for px, py in pts]
            pygame.draw.lines(surf, col((10, 10, 12)), False, pts_sh, lw_out + 4)
            pygame.draw.lines(surf, col((240, 240, 236)), False, pts, lw_out)
        for stroke in (e_spine, e_mid, c_pts, w_pts):
            pts = xform(stroke)
            pygame.draw.lines(surf, col((214, 24, 30)), False, pts, lw_in)

    @staticmethod
    def _draw_star_poly(
        surf: pygame.Surface,
        cx: int,
        cy: int,
        r_out: float,
        r_in: float,
        fill_col: tuple,
        edge_col: tuple | None = None,
        scale_y: float = 1.0,
    ) -> None:
        pts = []
        for i in range(10):
            ang = -math.pi * 0.5 + i * math.pi / 5.0
            r = r_out if i % 2 == 0 else r_in
            pts.append((int(round(cx + math.cos(ang) * r)), int(round(cy + math.sin(ang) * r * scale_y))))
        pygame.draw.polygon(surf, fill_col, pts)
        if edge_col is not None:
            pygame.draw.polygon(surf, edge_col, pts, 3)

    @staticmethod
    def _draw_summerslam_sun(surf: pygame.Surface, cx: int, cy: int, r: int) -> None:
        # 1990s retro neon striped sunset disc + hot-pink rim + cyan surf lines!
        pygame.draw.circle(surf, (24, 12, 42), (cx, cy), r + 3)
        pygame.draw.circle(surf, (238, 56, 146), (cx, cy), r + 1)
        pygame.draw.circle(surf, (246, 204, 42), (cx, cy), r - 2)
        for dy, col_s in ((4, (244, 126, 34)), (10, (236, 56, 146)), (16, (28, 178, 202))):
            half_w = int(math.sqrt(max(0, (r - 2) ** 2 - dy * dy)))
            if half_w > 3:
                pygame.draw.line(surf, col_s, (cx - half_w, cy + dy), (cx + half_w, cy + dy), 3)

    @staticmethod
    def _draw_pumpkin_icon(surf: pygame.Surface, cx: int, cy: int, r: int) -> None:
        # Classic WCW Halloween Havoc glowing carved jack-o'-lantern!
        pygame.draw.rect(surf, (46, 128, 34), (cx - 4, cy - r - 4, 8, 9), border_radius=2)
        pygame.draw.ellipse(surf, (14, 8, 18), (cx - r - 4, cy - r + 2, (r + 4) * 2, int(r * 1.72)))
        pygame.draw.ellipse(surf, (196, 76, 12), (cx - r - 1, cy - r + 4, (r + 1) * 2, int(r * 1.60)))
        pygame.draw.ellipse(surf, (242, 118, 18), (cx - int(r * 0.72), cy - r + 4, int(r * 1.44), int(r * 1.56)))
        # Glowing yellow carved triangular eyes & jagged grin!
        pygame.draw.polygon(surf, (248, 232, 72), [(cx - 13, cy - 3), (cx - 5, cy - 11), (cx - 2, cy - 3)])
        pygame.draw.polygon(surf, (248, 232, 72), [(cx + 13, cy - 3), (cx + 5, cy - 11), (cx + 2, cy - 3)])
        mouth = [(cx - 15, cy + 5), (cx - 9, cy + 12), (cx - 4, cy + 7), (cx, cy + 13), (cx + 4, cy + 7), (cx + 9, cy + 12), (cx + 15, cy + 5), (cx + 11, cy + 16), (cx - 11, cy + 16)]
        pygame.draw.polygon(surf, (248, 224, 62), mouth)

    @staticmethod
    def _draw_survivor_shield(surf: pygame.Surface, cx: int, cy: int, sc: float = 1.0) -> None:
        pts = [
            (cx - int(28 * sc), cy - int(26 * sc)),
            (cx + int(28 * sc), cy - int(26 * sc)),
            (cx + int(24 * sc), cy + int(6 * sc)),
            (cx, cy + int(28 * sc)),
            (cx - int(24 * sc), cy + int(6 * sc)),
        ]
        pygame.draw.polygon(surf, (12, 8, 10), pts)
        inner = [(int(cx + (x - cx) * 0.84), int(cy + (y - cy) * 0.84)) for x, y in pts]
        pygame.draw.polygon(surf, (186, 22, 30), inner)
        pygame.draw.polygon(surf, (238, 194, 44), pts, max(2, int(4 * sc)))
        # Crossed gold chevron bar inside shield
        pygame.draw.line(surf, (244, 242, 238), (cx - int(14 * sc), cy - int(10 * sc)), (cx + int(14 * sc), cy + int(10 * sc)), max(2, int(4 * sc)))
        pygame.draw.line(surf, (244, 242, 238), (cx + int(14 * sc), cy - int(10 * sc)), (cx - int(14 * sc), cy + int(10 * sc)), max(2, int(4 * sc)))

    @classmethod
    def _draw_wrestlemania_logo(cls, surf: pygame.Surface, cx: int, cy: int, alpha: int = 224) -> None:
        """Perspective-projected WrestleMania Championship Gold & Royal-Blue Star-Crest center mat emblem!"""
        c = lambda rgb: (*rgb, alpha)
        # Grand royal-blue championship oval + gleaming double gold border + flanking stars
        pygame.draw.ellipse(surf, c((12, 20, 56)), (cx - 216, cy - 68, 432, 136))
        pygame.draw.ellipse(surf, c((22, 54, 158)), (cx - 204, cy - 62, 408, 124))
        pygame.draw.ellipse(surf, c((238, 192, 38)), (cx - 208, cy - 64, 416, 128), 7)
        pygame.draw.ellipse(surf, c((248, 234, 138)), (cx - 196, cy - 58, 392, 116), 2)
        # Bold Crimson ribbon sash behind huge golden "WM" monogram
        pygame.draw.polygon(surf, c((196, 28, 38)), [(cx - 246, cy - 18), (cx + 246, cy - 18), (cx + 228, cy + 20), (cx - 228, cy + 20)])
        pygame.draw.polygon(surf, c((238, 192, 38)), [(cx - 246, cy - 18), (cx + 246, cy - 18), (cx + 228, cy + 20), (cx - 228, cy + 20)], 3)
        # Huge angular gold "W M" centerpiece strokes
        w_pts = [(cx - 134, cy - 36), (cx - 102, cy + 34), (cx - 66, cy - 10), (cx - 30, cy + 34), (cx + 2, cy - 36)]
        m_pts = [(cx + 16, cy + 34), (cx + 34, cy - 36), (cx + 72, cy + 8), (cx + 110, cy - 36), (cx + 132, cy + 34)]
        for g in (w_pts, m_pts):
            pygame.draw.lines(surf, c((12, 18, 44)), False, [(x + 4, y + 4) for x, y in g], 22)
            pygame.draw.lines(surf, c((238, 190, 34)), False, g, 15)
            pygame.draw.lines(surf, c((248, 238, 148)), False, [(x, y - 2) for x, y in g], 5)
        for sx in (cx - 178, cx + 178):
            cls._draw_star_poly(surf, sx, cy, 26, 11, c((246, 212, 54)), c((12, 20, 56)), scale_y=0.62)

    @classmethod
    def _draw_royal_rumble_logo(cls, surf: pygame.Surface, cx: int, cy: int, alpha: int = 224) -> None:
        """Perspective-projected Royal Rumble Scarlet, Royal-Blue & Gold 30-Man Medallion!"""
        c = lambda rgb: (*rgb, alpha)
        pygame.draw.ellipse(surf, c((14, 18, 52)), (cx - 208, cy - 66, 416, 132))
        pygame.draw.ellipse(surf, c((182, 24, 34)), (cx - 196, cy - 60, 392, 120))
        pygame.draw.ellipse(surf, c((22, 64, 186)), (cx - 168, cy - 48, 336, 96))
        pygame.draw.ellipse(surf, c((238, 192, 38)), (cx - 200, cy - 62, 400, 124), 6)
        # Bold white-outlined golden twin "R R" monogram + top gold crown peaks!
        crown = [(cx - 72, cy - 44), (cx - 56, cy - 62), (cx - 24, cy - 46), (cx, cy - 66), (cx + 24, cy - 46), (cx + 56, cy - 62), (cx + 72, cy - 44)]
        pygame.draw.polygon(surf, c((244, 198, 40)), crown)
        pygame.draw.polygon(surf, c((14, 18, 52)), crown, 3)
        for ox in (-66, 42):
            r_spine = [(cx + ox - 28, cy + 32), (cx + ox - 28, cy - 30), (cx + ox + 20, cy - 30), (cx + ox + 28, cy - 12), (cx + ox + 16, cy + 2), (cx + ox - 24, cy + 2)]
            r_leg = [(cx + ox + 2, cy + 2), (cx + ox + 34, cy + 32)]
            for st in (r_spine, r_leg):
                pygame.draw.lines(surf, c((12, 16, 46)), False, [(x + 3, y + 3) for x, y in st], 20)
                pygame.draw.lines(surf, c((246, 246, 248)), False, st, 15)
                pygame.draw.lines(surf, c((238, 192, 38)), False, st, 9)
        for sx in (cx - 166, cx + 166):
            cls._draw_star_poly(surf, sx, cy, 24, 10, c((246, 214, 62)), c((14, 18, 52)), scale_y=0.62)

    @classmethod
    def _draw_summerslam_logo(cls, surf: pygame.Surface, cx: int, cy: int, alpha: int = 224) -> None:
        """Perspective-projected 1990s Retro Neon Teal, Hot-Pink & Sunset-Gold SummerSlam Sunburst Emblem!"""
        c = lambda rgb: (*rgb, alpha)
        # Radiant golden/pink 12-point sunburst rays squashed in perspective
        rays = []
        for i in range(24):
            ang = i * math.pi / 12.0
            rx = 228 if i % 2 == 0 else 156
            ry = 72 if i % 2 == 0 else 48
            rays.append((int(cx + math.cos(ang) * rx), int(cy + math.sin(ang) * ry)))
        pygame.draw.polygon(surf, c((238, 56, 146)), rays)
        pygame.draw.polygon(surf, c((24, 12, 42)), rays, 3)
        pygame.draw.ellipse(surf, c((244, 196, 36)), (cx - 166, cy - 50, 332, 100))
        pygame.draw.ellipse(surf, c((20, 156, 178)), (cx - 148, cy - 42, 296, 84))
        # Retro neon striped sunset horizon bars + bold "SS" wave lightning strokes!
        for dy, col_b in ((14, (244, 126, 34)), (24, (238, 56, 146)), (32, (244, 204, 46))):
            pygame.draw.line(surf, c(col_b), (cx - 126, cy + dy), (cx + 126, cy + dy), 5)
        for ox in (-54, 48):
            s_pts = [(cx + ox + 36, cy - 26), (cx + ox - 22, cy - 26), (cx + ox - 34, cy - 6), (cx + ox + 28, cy + 4), (cx + ox + 18, cy + 26), (cx + ox - 38, cy + 26)]
            pygame.draw.lines(surf, c((24, 12, 42)), False, [(x + 3, y + 3) for x, y in s_pts], 18)
            pygame.draw.lines(surf, c((248, 232, 72)), False, s_pts, 11)

    @classmethod
    def _draw_starrcade_logo(cls, surf: pygame.Surface, cx: int, cy: int, alpha: int = 224) -> None:
        """Perspective-projected WCW STARRCADE Midnight-Navy, Chrome & Gold 5-Point Starburst Medallion!"""
        c = lambda rgb: (*rgb, alpha)
        pygame.draw.ellipse(surf, c((10, 14, 38)), (cx - 216, cy - 68, 432, 136))
        pygame.draw.ellipse(surf, c((22, 40, 114)), (cx - 202, cy - 60, 404, 120))
        pygame.draw.ellipse(surf, c((204, 214, 232)), (cx - 208, cy - 64, 416, 128), 6)
        pygame.draw.ellipse(surf, c((238, 194, 42)), (cx - 190, cy - 54, 380, 108), 3)
        # Huge iconic central 5-point Starrcade Starburst in Gold & Chrome!
        cls._draw_star_poly(surf, cx, cy, 132, 54, c((238, 192, 38)), c((10, 14, 38)), scale_y=0.48)
        cls._draw_star_poly(surf, cx, cy, 88, 36, c((232, 238, 248)), c((22, 40, 114)), scale_y=0.48)
        cls._draw_star_poly(surf, cx, cy, 42, 18, c((208, 32, 42)), None, scale_y=0.48)
        for sx in (cx - 166, cx + 166):
            cls._draw_star_poly(surf, sx, cy, 24, 10, c((236, 240, 248)), c((10, 14, 38)), scale_y=0.58)

    @classmethod
    def _draw_halloween_havoc_logo(cls, surf: pygame.Surface, cx: int, cy: int, alpha: int = 226) -> None:
        """Perspective-projected WCW HALLOWEEN HAVOC Cobweb & Glowing Giant Jack-o'-Lantern Center Mat Logo!"""
        c = lambda rgb: (*rgb, alpha)
        # Spooky spider-web spokes radiating beneath the giant glowing pumpkin!
        pygame.draw.ellipse(surf, c((18, 10, 28)), (cx - 216, cy - 68, 432, 136))
        for i in range(12):
            ang = i * math.pi / 6.0
            pygame.draw.line(surf, c((146, 56, 208)), (cx, cy), (int(cx + math.cos(ang) * 208), int(cy + math.sin(ang) * 64)), 3)
        for rx, ry in ((204, 62), (144, 44)):
            pygame.draw.ellipse(surf, c((164, 68, 226)), (cx - rx, cy - ry, rx * 2, ry * 2), 3)
        # Giant glowing perspective-squashed Jack-o'-Lantern centerpiece!
        pygame.draw.ellipse(surf, c((12, 6, 16)), (cx - 114, cy - 48, 228, 98))
        pygame.draw.ellipse(surf, c((198, 76, 12)), (cx - 106, cy - 44, 212, 90))
        pygame.draw.ellipse(surf, c((244, 120, 18)), (cx - 76, cy - 44, 152, 88))
        # Slime-green pumpkin stem
        pygame.draw.polygon(surf, c((76, 186, 46)), [(cx - 16, cy - 42), (cx - 8, cy - 62), (cx + 14, cy - 58), (cx + 12, cy - 42)])
        # Glowing jagged jack-o'-lantern eyes & wicked grin!
        pygame.draw.polygon(surf, c((248, 232, 68)), [(cx - 62, cy - 6), (cx - 28, cy - 28), (cx - 12, cy - 4)])
        pygame.draw.polygon(surf, c((248, 232, 68)), [(cx + 62, cy - 6), (cx + 28, cy - 28), (cx + 12, cy - 4)])
        grin = [
            (cx - 70, cy + 8), (cx - 42, cy + 22), (cx - 20, cy + 12), (cx, cy + 26),
            (cx + 20, cy + 12), (cx + 42, cy + 22), (cx + 70, cy + 8), (cx + 50, cy + 34), (cx - 50, cy + 34),
        ]
        pygame.draw.polygon(surf, c((248, 226, 58)), grin)

    @classmethod
    def _draw_survivor_series_logo(cls, surf: pygame.Surface, cx: int, cy: int, alpha: int = 224) -> None:
        """Perspective-projected WWF SURVIVOR SERIES Crimson, Black & Gold Elimination Shield Emblem!"""
        c = lambda rgb: (*rgb, alpha)
        shield_out = [(cx - 188, cy - 58), (cx + 188, cy - 58), (cx + 158, cy + 24), (cx, cy + 68), (cx - 158, cy + 24)]
        shield_in = [(cx - 166, cy - 48), (cx + 166, cy - 48), (cx + 138, cy + 18), (cx, cy + 56), (cx - 138, cy + 18)]
        pygame.draw.polygon(surf, c((12, 8, 10)), shield_out)
        pygame.draw.polygon(surf, c((178, 20, 28)), shield_in)
        pygame.draw.polygon(surf, c((238, 194, 44)), shield_out, 7)
        # Bold Black & Gold central diagonal chevron slash + twin "S S" strokes
        pygame.draw.polygon(surf, c((18, 14, 18)), [(cx - 164, cy - 16), (cx + 164, cy - 16), (cx + 148, cy + 18), (cx - 148, cy + 18)])
        pygame.draw.line(surf, c((238, 194, 44)), (cx - 164, cy - 16), (cx + 164, cy - 16), 3)
        pygame.draw.line(surf, c((238, 194, 44)), (cx - 148, cy + 18), (cx + 148, cy + 18), 3)
        for ox in (-58, 52):
            s_pts = [(cx + ox + 34, cy - 32), (cx + ox - 24, cy - 32), (cx + ox - 32, cy - 8), (cx + ox + 28, cy + 4), (cx + ox + 18, cy + 30), (cx + ox - 36, cy + 30)]
            pygame.draw.lines(surf, c((10, 8, 10)), False, [(x + 3, y + 3) for x, y in s_pts], 18)
            pygame.draw.lines(surf, c((244, 242, 238)), False, s_pts, 11)

    def _bake_rr_crowd_frames_32(self, assets_dir: str | None) -> list[pygame.Surface]:
        """Build 3 crisp 32-bit close-up animated crowd frames (y=0..112 of 640x360 fb32) with dark center aisle!
        Auto-loads assets/crowd_rr_stands.png if present; otherwise crafts authentic close-up 90s pixel-art fans!"""
        cw, ch = 640, 114
        if assets_dir:
            import os
            custom_p = os.path.join(assets_dir, "crowd_rr_stands.png")
            if os.path.exists(custom_p):
                raw = pygame.image.load(custom_p).convert()
                rw, rh = raw.get_size()
                half = rh // 2
                f0 = self._quantize_bg(pygame.transform.smoothscale(raw.subsurface((0, 0, rw, half)), (cw, ch)))
                f1 = self._quantize_bg(pygame.transform.smoothscale(raw.subsurface((0, half, rw, rh - half)), (cw, ch)))
                return [f0, f1, f1]

        # Deterministic vibrant 1993 Royal Rumble close-up 16/32-bit shaded arena crowd!
        rng = random.Random(199301)
        shirts = (
            (196, 38, 42), (34, 78, 206), (224, 226, 234), (218, 174, 38),
            (204, 92, 42), (40, 138, 92), (126, 48, 162), (62, 66, 82),
            (178, 52, 68), (48, 126, 218), (196, 124, 74), (168, 34, 34),
        )
        skins = ((232, 174, 138), (210, 146, 110), (182, 118, 82), (138, 86, 56), (240, 192, 158))
        hairs = ((36, 24, 18), (98, 58, 28), (214, 182, 72), (154, 68, 30), (24, 24, 32), (166, 164, 170))

        # Pre-generate 3 close-up depth tiers leaving dark center entrance aisle x=[250..390] open!
        # Positioned so Back Row (y=2), Mid Row (y=24), Front Row (y=42) show full shaded faces & arms cleanly above guardrail!
        fan_rows: list[list[dict]] = []
        row_specs = (
            (1, 0.78, 24),    # Upper back row (heads visible even at 1.14x zoom!)
            (21, 0.90, 26),   # Mid row
            (40, 1.04, 28),   # Front close-up row standing right behind silver guardrail!
        )
        for ry, sc, step_x in row_specs:
            row_list = []
            for x in range(10, cw - 10, step_x):
                if 246 <= x <= 394:
                    continue  # Dark arena aisle stairwell right behind center tug-of-war meter!
                row_list.append({
                    "x": x + rng.randint(-2, 2),
                    "y": ry + rng.randint(-1, 2),
                    "sc": sc,
                    "shirt": rng.choice(shirts),
                    "skin": rng.choice(skins),
                    "hair": rng.choice(hairs),
                    "shades": rng.random() < 0.24,
                    "cap": rng.random() < 0.16,
                    "long_hair": rng.random() < 0.26,
                    "phase": rng.randint(0, 2),
                    "enth": rng.random(),
                })
            fan_rows.append(row_list)

        frames: list[pygame.Surface] = []
        for fi in range(3):
            s = pygame.Surface((cw, ch))
            s.fill((10, 10, 14))
            # Dark stepped arena entrance aisle (matches Reference 1 & Reference 2 right behind the steel capsule!)
            aisle = pygame.Rect(252, 0, 136, ch)
            pygame.draw.rect(s, (8, 8, 12), aisle)
            pygame.draw.line(s, (28, 30, 40), (aisle.left, 0), (aisle.left, ch), 2)
            pygame.draw.line(s, (28, 30, 40), (aisle.right - 2, 0), (aisle.right - 2, ch), 2)
            for sy in range(6, ch - 6, 13):
                # Subtle stepped stadium treads with faint metallic safety strips
                pygame.draw.rect(s, (22, 24, 32), (264, sy, 112, 6))
                pygame.draw.line(s, (56, 60, 74), (268, sy), (372, sy), 1)
                pygame.draw.line(s, (92, 96, 112), (298, sy), (342, sy), 1)
            # Subtle stadium tier step shadows behind fan rows
            for by_row in (16, 36, 58):
                pygame.draw.line(s, (18, 20, 28), (0, by_row), (250, by_row), 4)
                pygame.draw.line(s, (18, 20, 28), (390, by_row), (cw, by_row), 4)

            for r_idx, rlist in enumerate(fan_rows):
                # Subtle stadium spotlight falloff so the bright ring & wrestlers pop off the stands (matches Reference 1!)
                dim = 0.62 if r_idx == 0 else (0.76 if r_idx == 1 else 0.88)
                for f in rlist:
                    sc = f["sc"]
                    fx = f["x"]
                    cheering = (fi == 2) or (fi == 1 and ((f["phase"] + r_idx) % 2 == 0 or f["enth"] > 0.45))
                    jump = (-3 if fi == 2 else (-1 if cheering else 0))
                    fy = f["y"] + jump

                    sh_c = tuple(max(8, min(240, int(c * dim))) for c in f["shirt"])
                    sh_dk = tuple(max(6, int(c * 0.50)) for c in sh_c)
                    sh_hi = tuple(min(240, int(c * 1.22)) for c in sh_c)
                    sk_c = tuple(max(12, min(240, int(c * dim))) for c in f["skin"])
                    sk_dk = tuple(max(8, int(c * 0.58)) for c in sk_c)
                    sk_hi = tuple(min(240, int(c * 1.14)) for c in sk_c)
                    hr_c = tuple(max(8, min(240, int(c * dim))) for c in f["hair"])
                    hr_hi = tuple(min(240, int(c * 1.28)) for c in hr_c)

                    bw = int(21 * sc)
                    bh = int(24 * sc)
                    hr = max(5, int(6.2 * sc))
                    # 3-Tone Cel-Shaded Shoulders & Shirt with V-neck collar & fold shading
                    ty0 = fy + hr * 2 - 1
                    torso_pts = [
                        (fx - bw // 2 + 2, ty0), (fx + bw // 2 - 2, ty0),
                        (fx + bw // 2 + 1, ty0 + 5), (fx + bw // 2, ty0 + bh),
                        (fx - bw // 2, ty0 + bh), (fx - bw // 2 - 1, ty0 + 5),
                    ]
                    pygame.draw.polygon(s, (10, 10, 16), [(px + ox, py + oy) for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)) for px, py in torso_pts[:1]] if False else torso_pts)
                    pygame.draw.rect(s, (10, 10, 16), (fx - bw // 2 - 1, ty0 - 1, bw + 2, bh + 2), border_radius=5)
                    pygame.draw.rect(s, sh_dk, (fx - bw // 2, ty0, bw, bh), border_radius=4)
                    pygame.draw.rect(s, sh_c, (fx - bw // 2 + 1, ty0 + 1, bw - 3, max(4, bh - 3)), border_radius=3)
                    # Top shoulder light catch + center crease
                    pygame.draw.line(s, sh_hi, (fx - bw // 2 + 3, ty0 + 1), (fx + bw // 2 - 4, ty0 + 1), 2)
                    pygame.draw.line(s, sh_dk, (fx - bw // 4, ty0 + 6), (fx - bw // 4, ty0 + bh - 3), 1)
                    pygame.draw.line(s, sh_dk, (fx + bw // 4, ty0 + 6), (fx + bw // 4, ty0 + bh - 3), 1)
                    # Shaded neck & collarbone
                    pygame.draw.polygon(s, sk_dk, [(fx - 4, ty0), (fx + 4, ty0), (fx, ty0 + 6)])
                    pygame.draw.polygon(s, sk_c, [(fx - 3, ty0), (fx + 3, ty0), (fx, ty0 + 4)])

                    # Animated Shaded Forearms & Fists (resting -> pumping -> arms raised high!)
                    aw = max(3, int(4.2 * sc))
                    if cheering:
                        arm_h = int((13 if fi == 2 else 8) * sc)
                        for side in (-1, 1):
                            ax0 = fx + side * (bw // 2)
                            ay0 = ty0 + 4
                            ax1 = ax0 + side * 3
                            ay1 = max(2, ay0 - arm_h)
                            pygame.draw.line(s, (10, 10, 16), (ax0, ay0), (ax1, ay1), aw + 2)
                            pygame.draw.line(s, sk_dk, (ax0, ay0), (ax1, ay1), aw)
                            pygame.draw.line(s, sk_c, (ax0 - side, ay0), (ax1 - side, ay1), max(1, aw - 2))
                            pygame.draw.circle(s, (10, 10, 16), (ax1, ay1), max(2, aw // 2 + 1))
                            pygame.draw.circle(s, sk_hi, (ax1, ay1), max(1, aw // 2))
                    else:
                        for side in (-1, 1):
                            ax0 = fx + side * (bw // 2)
                            pygame.draw.line(s, (10, 10, 16), (ax0, ty0 + 3), (ax0 + side * 1, ty0 + bh - 4), aw + 2)
                            pygame.draw.line(s, sk_dk, (ax0, ty0 + 3), (ax0 + side * 1, ty0 + bh - 4), aw)
                            pygame.draw.line(s, sk_c, (ax0, ty0 + 3), (ax0, ty0 + bh - 6), max(1, aw - 2))

                    # Sculpted 3-Tone Arcade Head, Hair & Expressive Face!
                    hx, hy = fx, fy + hr + 1
                    # Long hair back drape if applicable
                    if f["long_hair"]:
                        pygame.draw.rect(s, (10, 10, 16), (hx - hr - 2, hy - hr, hr * 2 + 4, hr * 2 + 5), border_radius=3)
                        pygame.draw.rect(s, hr_c, (hx - hr - 1, hy - hr + 1, hr * 2 + 2, hr * 2 + 3), border_radius=2)
                    # Head silhouette + jaw shadow + lit cheek/forehead
                    pygame.draw.ellipse(s, (10, 10, 16), (hx - hr - 1, hy - hr - 1, hr * 2 + 2, hr * 2 + 3))
                    pygame.draw.ellipse(s, sk_dk, (hx - hr, hy - hr, hr * 2, hr * 2 + 1))
                    pygame.draw.ellipse(s, sk_c, (hx - hr + 1, hy - hr, hr * 2 - 2, hr * 2 - 1))
                    # Forehead & nose specular highlight
                    pygame.draw.rect(s, sk_hi, (hx - 2, hy - hr + 2, 4, 2))
                    pygame.draw.rect(s, sk_hi, (hx - 1, hy - 1, 2, 3))
                    # Hair crown + top highlight
                    pygame.draw.rect(s, (10, 10, 16), (hx - hr - 1, hy - hr - 2, hr * 2 + 2, max(3, int(3.8 * sc))), border_radius=2)
                    pygame.draw.rect(s, hr_c, (hx - hr, hy - hr - 1, hr * 2, max(2, int(3.2 * sc))), border_radius=2)
                    pygame.draw.line(s, hr_hi, (hx - hr + 2, hy - hr), (hx + hr - 2, hy - hr), 1)
                    if f["cap"]:
                        pygame.draw.rect(s, (10, 10, 16), (hx - hr - 1, hy - hr - 3, hr * 2 + 2, max(4, int(4.2 * sc))), border_radius=2)
                        pygame.draw.rect(s, sh_c, (hx - hr, hy - hr - 2, hr * 2, max(3, int(3.6 * sc))), border_radius=2)
                        pygame.draw.line(s, sh_hi, (hx - hr + 1, hy - hr + 1), (hx + hr - 1, hy - hr + 1), 1)
                    # Eyes / Sunglasses + brows
                    if f["shades"]:
                        pygame.draw.rect(s, (12, 14, 20), (hx - hr + 2, hy - 2, hr * 2 - 4, 3))
                        pygame.draw.line(s, (112, 128, 152), (hx - hr + 3, hy - 2), (hx - 1, hy - 2), 1)
                    else:
                        pygame.draw.rect(s, (16, 14, 18), (hx - 3, hy - 2, 2, 2))
                        pygame.draw.rect(s, (16, 14, 18), (hx + 1, hy - 2, 2, 2))
                    # Expressive open cheering mouth vs calm mouth
                    if cheering:
                        pygame.draw.rect(s, (42, 14, 16), (hx - 2, hy + 1, 4, 3))
                        pygame.draw.line(s, (224, 218, 210), (hx - 1, hy + 1), (hx + 1, hy + 1), 1)
                    else:
                        pygame.draw.line(s, (82, 44, 36), (hx - 2, hy + 2), (hx + 2, hy + 2), 1)
            frames.append(self._quantize_bg(s))
        return frames

    def _bake_rr_guardrail_32(self, style: str = "silver") -> pygame.Surface:
        """Chunky vertical tubular guardrails right behind the back ring edge (silver WWF / black WCW / hazard ECW!)."""
        cw, ch = 640, 114
        s = pygame.Surface((cw, ch), pygame.SRCALPHA)
        y_top, y_bot = 62, 108
        if style == "wcw":
            top_c, top_hi = (52, 58, 74), (236, 192, 42)
            bar_c, bar_hi, post_c, post_hi = (42, 46, 58), (118, 128, 150), (62, 68, 84), (168, 178, 198)
        elif style == "ecw":
            top_c, top_hi = (54, 56, 60), (236, 194, 38)
            bar_c, bar_hi, post_c, post_hi = (52, 52, 56), (112, 114, 120), (66, 66, 70), (144, 146, 152)
        elif style == "gold_vip":
            top_c, top_hi = (196, 156, 36), (248, 234, 144)
            bar_c, bar_hi, post_c, post_hi = (152, 158, 172), (236, 240, 248), (212, 172, 42), (248, 238, 162)
        elif style == "royal_blue":
            top_c, top_hi = (32, 82, 204), (142, 196, 248)
            bar_c, bar_hi, post_c, post_hi = (144, 152, 168), (228, 234, 244), (42, 92, 214), (168, 212, 248)
        elif style == "teal_neon":
            top_c, top_hi = (22, 154, 178), (246, 118, 186)
            bar_c, bar_hi, post_c, post_hi = (136, 152, 164), (218, 236, 242), (32, 168, 192), (148, 240, 248)
        elif style == "navy_silver":
            top_c, top_hi = (30, 48, 116), (238, 196, 48)
            bar_c, bar_hi, post_c, post_hi = (118, 126, 148), (214, 222, 242), (146, 156, 178), (236, 242, 248)
        elif style == "havoc":
            top_c, top_hi = (212, 92, 18), (176, 72, 236)
            bar_c, bar_hi, post_c, post_hi = (40, 32, 48), (124, 86, 148), (64, 44, 76), (238, 126, 36)
        elif style == "crimson_black":
            top_c, top_hi = (166, 24, 32), (238, 194, 44)
            bar_c, bar_hi, post_c, post_hi = (48, 46, 52), (118, 114, 126), (72, 42, 48), (206, 62, 68)
        else:
            top_c, top_hi = (156, 164, 178), (236, 242, 248)
            bar_c, bar_hi, post_c, post_hi = (142, 148, 162), (226, 232, 242), (176, 184, 198), (240, 244, 248)
        sections = ((24, 152), (156, 286), (290, 418), (422, 552), (556, 626))
        for x0, x1 in sections:
            pygame.draw.rect(s, (14, 16, 22), (x0 - 2, y_top - 2, (x1 - x0) + 4, 7), border_radius=3)
            pygame.draw.rect(s, top_c, (x0, y_top, x1 - x0, 4), border_radius=2)
            if style == "ecw":
                # Rugged black & yellow industrial hazard tape bands along the ECW barricade top pipe!
                for hx in range(x0 + 4, x1 - 8, 16):
                    pygame.draw.rect(s, (236, 194, 38), (hx, y_top, 7, 3))
            else:
                pygame.draw.line(s, top_hi, (x0 + 2, y_top), (x1 - 2, y_top), 1)
            pygame.draw.rect(s, (14, 16, 22), (x0 - 2, y_bot - 5, (x1 - x0) + 4, 6))
            pygame.draw.rect(s, bar_c, (x0, y_bot - 4, x1 - x0, 3))
            for bx in range(x0 + 4, x1 - 2, 13):
                pygame.draw.rect(s, (14, 16, 22), (bx - 1, y_top + 3, 5, y_bot - y_top - 6))
                pygame.draw.rect(s, bar_c, (bx, y_top + 3, 3, y_bot - y_top - 6))
                pygame.draw.line(s, bar_hi, (bx, y_top + 4), (bx, y_bot - 5), 1)
            for ex in (x0, x1 - 4):
                pygame.draw.rect(s, (14, 16, 22), (ex - 1, y_top, 6, y_bot - y_top))
                pygame.draw.rect(s, post_c, (ex, y_top + 1, 4, y_bot - y_top - 2))
                pygame.draw.line(s, post_hi, (ex, y_top + 1), (ex, y_bot - 2), 1)
        return s

    def _bake_rr_commentators_32(self, assets_dir: str | None) -> dict[str, pygame.Surface]:
        """Build 4 richly cel-shaded reactive pixel-art sprites for the TWO iconic ringside commentators!
        States: 'call', 'point', 'shock' (iconic hands-on-head OMG!), 'cheer'. Auto-loads assets/commentators_rr.png."""
        w, h = 116, 46
        states = ("call", "point", "shock", "cheer")
        if assets_dir:
            import os
            cp = os.path.join(assets_dir, "commentators_rr.png")
            if os.path.exists(cp):
                from sprite_loader import _key_out_chroma_green_global
                raw = pygame.image.load(cp)
                keyed, kw, kh = _key_out_chroma_green_global(raw, strip_grid=False)
                out_c = {}
                cw2, ch2 = kw // 2, kh // 2
                for idx, st in enumerate(states):
                    rx, ry = (idx % 2) * cw2, (idx // 2) * ch2
                    sub = keyed.subsurface((rx, ry, cw2, ch2))
                    out_c[st] = self._quantize_bg(pygame.transform.smoothscale(sub, (w, h)))
                return out_c

        out: dict[str, pygame.Surface] = {}
        for st in states:
            s = pygame.Surface((w, h), pygame.SRCALPHA)
            # Two iconic 1993 WWF broadcast commentators in tailored grey suits (Left: silver-templed announcer; Right: color man!)
            specs = (
                (30, (124, 128, 142), (76, 80, 94), (168, 174, 188), (226, 170, 136), (170, 114, 86), (112, 92, 74), (186, 36, 44)),
                (82, (112, 116, 132), (66, 70, 86), (156, 162, 178), (218, 154, 122), (162, 102, 76), (134, 66, 34), (44, 58, 112)),
            )
            for idx_c, (cx, suit, suit_dk, suit_hi, skin, skin_dk, hair, tie) in enumerate(specs):
                cy = 18 - (2 if st == "cheer" else 0)
                # Tailored grey broadcast suit shoulders with curved lapel shading
                body_poly = [
                    (cx - 17, cy + 12), (cx - 12, cy + 7), (cx + 12, cy + 7), (cx + 17, cy + 12),
                    (cx + 19, cy + 28), (cx - 19, cy + 28),
                ]
                pygame.draw.polygon(s, (12, 14, 20), [(px + ox, py + oy) for px, py in body_poly for ox, oy in ((0, 0),)], 0)
                pygame.draw.rect(s, (12, 14, 20), (cx - 18, cy + 7, 36, 22), border_radius=6)
                pygame.draw.rect(s, suit_dk, (cx - 17, cy + 8, 34, 20), border_radius=5)
                pygame.draw.rect(s, suit, (cx - 16, cy + 8, 31, 18), border_radius=4)
                # Shoulder specular rim & lapel seams
                pygame.draw.line(s, suit_hi, (cx - 14, cy + 9), (cx - 6, cy + 9), 2)
                pygame.draw.line(s, suit_hi, (cx + 6, cy + 9), (cx + 14, cy + 9), 2)
                pygame.draw.polygon(s, suit_dk, [(cx - 8, cy + 8), (cx - 3, cy + 20), (cx - 6, cy + 20)])
                pygame.draw.polygon(s, suit_dk, [(cx + 8, cy + 8), (cx + 3, cy + 20), (cx + 6, cy + 20)])
                # Crisp dress shirt V & knotted broadcast tie
                pygame.draw.polygon(s, (232, 236, 242), [(cx - 6, cy + 8), (cx + 6, cy + 8), (cx, cy + 21)])
                pygame.draw.polygon(s, (176, 182, 194), [(cx - 6, cy + 8), (cx - 3, cy + 16), (cx - 1, cy + 14)])
                pygame.draw.polygon(s, tie, [(cx - 2, cy + 9), (cx + 2, cy + 9), (cx + 1, cy + 21), (cx - 1, cy + 21)])

                # Sculpted 3-Tone Face, Jaw Shadow, Ears & Side-Parted Broadcast Hair
                pygame.draw.circle(s, (12, 14, 20), (cx - 8, cy), 3)
                pygame.draw.circle(s, (12, 14, 20), (cx + 8, cy), 3)
                pygame.draw.circle(s, skin_dk, (cx - 8, cy), 2)
                pygame.draw.circle(s, skin_dk, (cx + 8, cy), 2)
                pygame.draw.ellipse(s, (12, 14, 20), (cx - 8, cy - 9, 16, 18))
                pygame.draw.ellipse(s, skin_dk, (cx - 7, cy - 8, 14, 16))
                pygame.draw.ellipse(s, skin, (cx - 6, cy - 8, 12, 14))
                # Forehead & nose bridge highlight
                pygame.draw.rect(s, (244, 204, 174), (cx - 3, cy - 5, 6, 2))
                pygame.draw.rect(s, (244, 204, 174), (cx - 1, cy - 2, 2, 3))
                # Sculpted Hair + side-part highlight
                pygame.draw.rect(s, (12, 14, 20), (cx - 8, cy - 10, 16, 6), border_radius=3)
                pygame.draw.rect(s, hair, (cx - 7, cy - 9, 14, 5), border_radius=2)
                pygame.draw.line(s, tuple(min(244, c + 46) for c in hair), (cx - 5, cy - 8), (cx + 3, cy - 8), 1)
                if idx_c == 0:
                    pygame.draw.rect(s, (186, 190, 198), (cx - 7, cy - 5, 2, 5))
                    pygame.draw.rect(s, (186, 190, 198), (cx + 5, cy - 5, 2, 5))
                # Broadcast headset earcup & thin black boom mic
                pygame.draw.rect(s, (26, 28, 36), (cx + 6, cy - 3, 3, 5))
                pygame.draw.line(s, (20, 22, 28), (cx + 7, cy + 1), (cx + 2, cy + 4), 1)

                # Authentic 16/32-bit deep-socketed arcade eyes & expressive yelling mouth (zero googly sclera!)
                brow_y = cy - 4 - (1 if st == "shock" else 0)
                pygame.draw.line(s, skin_dk, (cx - 5, brow_y + 1), (cx + 5, brow_y + 1), 2)
                pygame.draw.line(s, (34, 22, 18), (cx - 5, brow_y), (cx - 2, brow_y), 1)
                pygame.draw.line(s, (34, 22, 18), (cx + 2, brow_y), (cx + 5, brow_y), 1)
                pygame.draw.rect(s, (16, 14, 18), (cx - 4, cy - 2, 2, 2))
                pygame.draw.rect(s, (16, 14, 18), (cx + 2, cy - 2, 2, 2))
                if st == "shock":
                    pygame.draw.ellipse(s, (38, 12, 16), (cx - 3, cy + 1, 6, 5))
                    pygame.draw.line(s, (212, 206, 200), (cx - 2, cy + 2), (cx + 2, cy + 2), 1)
                elif st in ("cheer", "point") and idx_c == 1:
                    pygame.draw.ellipse(s, (46, 14, 18), (cx - 3, cy + 2, 6, 4))
                else:
                    pygame.draw.rect(s, (78, 32, 30), (cx - 2, cy + 3, 4, 2))

                # Iconic Pose-Specific Arm Choreography!
                if st == "shock" and idx_c == 1:
                    # ICONIC HANDS-ON-HEAD OMG POSE (matches Reference 1 right commentator!)
                    for side in (-1, 1):
                        pts = [(cx + side * 15, cy + 14), (cx + side * 18, cy + 1), (cx + side * 8, cy - 8)]
                        pygame.draw.lines(s, (12, 14, 20), False, pts, 7)
                        pygame.draw.lines(s, suit, False, pts[:2], 5)
                        pygame.draw.lines(s, suit_hi, False, [(pts[0][0], pts[0][1] - 1), (pts[1][0], pts[1][1] - 1)], 1)
                        pygame.draw.lines(s, skin, False, pts[1:], 4)
                        pygame.draw.circle(s, (12, 14, 20), (cx + side * 7, cy - 8), 3)
                        pygame.draw.circle(s, skin, (cx + side * 7, cy - 8), 2)
                elif st == "shock" and idx_c == 0:
                    for side in (-1, 1):
                        pts = [(cx + side * 14, cy + 16), (cx + side * 17, cy + 3)]
                        pygame.draw.lines(s, (12, 14, 20), False, pts, 6)
                        pygame.draw.lines(s, suit, False, pts, 4)
                        pygame.draw.circle(s, (12, 14, 20), (cx + side * 17, cy + 1), 3)
                        pygame.draw.circle(s, skin, (cx + side * 17, cy + 1), 2)
                elif st == "point" and idx_c == 0:
                    # Left announcer leaning forward pointing intently at the action!
                    pygame.draw.line(s, (12, 14, 20), (cx + 11, cy + 15), (cx + 19, cy + 22), 6)
                    pygame.draw.line(s, suit, (cx + 11, cy + 15), (cx + 16, cy + 19), 4)
                    pygame.draw.circle(s, (12, 14, 20), (cx + 19, cy + 22), 3)
                    pygame.draw.circle(s, skin, (cx + 19, cy + 22), 2)
                elif st == "cheer":
                    for side in (-1, 1):
                        pygame.draw.line(s, (12, 14, 20), (cx + side * 14, cy + 12), (cx + side * 17, cy - 7), 6)
                        pygame.draw.line(s, suit, (cx + side * 14, cy + 12), (cx + side * 16, cy - 2), 4)
                        pygame.draw.circle(s, (12, 14, 20), (cx + side * 17, cy - 7), 3)
                        pygame.draw.circle(s, skin, (cx + side * 17, cy - 7), 2)
            # Subtle dark broadcast counter edge along the bottom so commentators sit grounded behind the back mat!
            pygame.draw.rect(s, (16, 18, 26), (4, h - 6, w - 8, 6))
            pygame.draw.line(s, (72, 78, 94), (6, h - 6), (w - 6, h - 6), 1)
            out[st] = s
        return out

    def _draw_post(self, surf: pygame.Surface, base_xy: tuple[int, int], scale: float, flip_pad: int, is_front: bool) -> None:
        bx, by = base_xy
        pw = max(12, int(round(18 * scale)))
        ph = int(round((POST_H + (APRON_H if is_front else 10)) * scale))
        top_y = by - int(round(POST_H * scale))
        post_st = str(self.theme_spec.get("post_style", "blue" if self.theme_spec.get("blue_posts") else "steel"))

        if is_front:
            foot_y = by + int(round((APRON_H - 4) * scale))
            pygame.draw.ellipse(surf, (16, 18, 22), (bx - pw - 2, foot_y - max(3, int(7 * scale)), pw * 2 + 4, max(6, int(14 * scale))))
            pygame.draw.ellipse(surf, (148, 158, 170), (bx - pw, foot_y - max(2, int(5 * scale)), pw * 2, max(4, int(10 * scale))))
            pygame.draw.ellipse(surf, (224, 232, 242), (bx - pw + max(2, int(4 * scale)), foot_y - max(2, int(4 * scale)), pw, max(2, int(4 * scale))))

        pygame.draw.rect(surf, (14, 16, 24), (bx - pw // 2 - 2, top_y - 2, pw + 4, ph + 4), border_radius=4)
        for dx in range(pw):
            t = dx / max(1, pw - 1)
            lum = 0.36 + 0.62 * math.exp(-((t - 0.30) / 0.21) ** 2) - 0.14 * (t ** 2)
            if post_st in ("blue", "blue_gold"):
                c_col = (
                    max(12, min(170, int(lum * 86))),
                    max(28, min(215, int(lum * 142))),
                    max(84, min(248, int(lum * 246))),
                )
            elif post_st == "gold":
                c_col = (
                    max(82, min(248, int(lum * 244))),
                    max(62, min(226, int(lum * 204))),
                    max(12, min(132, int(lum * 72))),
                )
            elif post_st == "teal_gold":
                c_col = (
                    max(10, min(126, int(lum * 74))),
                    max(62, min(226, int(lum * 198))),
                    max(76, min(242, int(lum * 222))),
                )
            elif post_st in ("black_gold", "black_crimson", "havoc_orange"):
                v = max(18, min(124, int(lum * 116)))
                c_col = (v, v + 2, min(140, v + 10))
            elif post_st == "gunmetal_red":
                v = max(28, min(142, int(lum * 134)))
                c_col = (v + 4, v, v)
            else:
                v = max(40, min(248, int(lum * 244)))
                c_col = (v - 6, v, min(248, v + 8))
            pygame.draw.line(surf, c_col, (bx - pw // 2 + dx, top_y), (bx - pw // 2 + dx, top_y + ph))

        cap_map = {
            "blue": (72, 134, 244),
            "blue_gold": (242, 198, 44),
            "gold": (248, 232, 128),
            "teal_gold": (244, 198, 44),
            "chrome_gold": (242, 196, 44),
            "black_gold": (238, 192, 34),
            "gunmetal_red": (206, 32, 38),
            "black_crimson": (204, 28, 36),
            "havoc_orange": (244, 118, 22),
        }
        cap_c = cap_map.get(post_st, (228, 236, 246))
        pygame.draw.ellipse(surf, cap_c, (bx - pw // 2, top_y - 5, pw, 10))
        pygame.draw.ellipse(surf, (14, 16, 24), (bx - pw // 2, top_y - 5, pw, 10), 2)

        pad_logo = str(self.theme_spec.get("pad_logo", "wwf" if self.theme_spec.get("pad_crest") else ""))
        for offset, (col, dark, spec) in zip(ROPE_OFFSETS, self.pad_colors):
            py = by - int(round(offset * scale))
            pad_w = int(round(28 * scale))
            pad_h = int(round(20 * scale))
            px = bx + (10 if flip_pad > 0 else -10 - pad_w)
            hook_x0 = bx + (pw // 2 if flip_pad > 0 else -pw // 2)
            hook_x1 = px if flip_pad > 0 else px + pad_w
            pygame.draw.line(surf, (18, 20, 24), (hook_x0, py), (hook_x1, py), 5)
            pygame.draw.line(surf, (204, 214, 224), (hook_x0, py), (hook_x1, py), 2)

            pygame.draw.rect(surf, (16, 18, 22), (px - 2, py - pad_h // 2 - 2, pad_w + 4, pad_h + 4), border_radius=7)
            pygame.draw.rect(surf, dark, (px, py - pad_h // 2, pad_w, pad_h), border_radius=6)
            pygame.draw.rect(surf, col, (px, py - pad_h // 2, pad_w, pad_h - 4), border_radius=6)
            pygame.draw.rect(surf, spec, (px + 4, py - pad_h // 2 + 2, max(4, pad_w - 8), 3), border_radius=2)
            if pad_logo and pad_w >= 10:
                mcx, mcy = px + pad_w // 2, py
                if pad_logo == "wwf":
                    pygame.draw.lines(surf, (248, 204, 48), False, [(mcx - 4, mcy - 2), (mcx - 2, mcy + 2), (mcx, mcy - 1), (mcx + 2, mcy + 2), (mcx + 4, mcy - 2)], 2)
                elif pad_logo == "wcw":
                    pygame.draw.line(surf, (242, 196, 38), (mcx - 4, mcy - 1), (mcx + 4, mcy - 1), 2)
                    pygame.draw.line(surf, (76, 156, 242), (mcx - 3, mcy + 1), (mcx + 3, mcy + 1), 1)
                elif pad_logo == "ecw":
                    pygame.draw.line(surf, (244, 244, 238), (mcx - 3, mcy - 2), (mcx + 3, mcy + 2), 2)
                    pygame.draw.line(surf, (244, 244, 238), (mcx + 3, mcy - 2), (mcx - 3, mcy + 2), 2)
                elif pad_logo == "star_gold":
                    self._draw_star_poly(surf, mcx, mcy, 4.5, 2.0, (248, 214, 58), None)
                elif pad_logo == "crown_gold":
                    pygame.draw.polygon(surf, (248, 214, 58), [(mcx - 4, mcy + 2), (mcx - 4, mcy - 2), (mcx - 1, mcy), (mcx, mcy - 3), (mcx + 1, mcy), (mcx + 4, mcy - 2), (mcx + 4, mcy + 2)])
                elif pad_logo == "sun":
                    pygame.draw.circle(surf, (248, 224, 62), (mcx, mcy), 3)
                elif pad_logo == "pumpkin":
                    pygame.draw.rect(surf, (248, 232, 68), (mcx - 3, mcy - 2, 2, 2))
                    pygame.draw.rect(surf, (248, 232, 68), (mcx + 1, mcy - 2, 2, 2))
                    pygame.draw.line(surf, (248, 224, 58), (mcx - 3, mcy + 2), (mcx + 3, mcy + 2), 1)
                elif pad_logo == "shield_gold":
                    pygame.draw.polygon(surf, (244, 204, 48), [(mcx - 3, mcy - 3), (mcx + 3, mcy - 3), (mcx + 3, mcy + 1), (mcx, mcy + 3), (mcx - 3, mcy + 1)], 1)

    @staticmethod
    def _rope_bend(t: float, peak_t: float = 0.5) -> float:
        """Smooth localized elastic rope deflection peaking at `peak_t` and pinned to 0 at turnbuckles."""
        if t <= 0.0 or t >= 1.0:
            return 0.0
        pt = max(0.15, min(0.85, peak_t))
        if abs(pt - 0.5) < 0.01:
            return math.sin(t * math.pi)
        if t <= pt:
            return math.sin((t / pt) * (math.pi * 0.5))
        return math.sin(((1.0 - t) / (1.0 - pt)) * (math.pi * 0.5))

    def _draw_rope(
        self,
        surf: pygame.Surface,
        p0: tuple[int, int],
        p1: tuple[int, int],
        colors: tuple,
        bow_dx: float = 0.0,
        bow_dy: float = 0.0,
        thickness: int = 7,
        peak_t: float = 0.5,
        t_range: tuple[float, float] = (0.0, 1.0),
    ) -> None:
        main_col, dark_col, spec_col = colors
        t0, t1 = max(0.0, float(t_range[0])), min(1.0, float(t_range[1]))
        if t1 <= t0 + 1e-4:
            return
        span = t1 - t0
        steps = max(4, int(round(24 * span)))
        pts = []
        for i in range(steps + 1):
            t = t0 + span * (i / float(steps))
            bend = self._rope_bend(t, peak_t)
            x = p0[0] + (p1[0] - p0[0]) * t + bow_dx * bend
            y = p0[1] + (p1[1] - p0[1]) * t + bow_dy * bend
            pts.append((int(round(x)), int(round(y))))

        pygame.draw.lines(surf, (16, 18, 22), False, pts, thickness + 3)
        pygame.draw.lines(surf, dark_col, False, [(x, y + 1) for x, y in pts], thickness)
        pygame.draw.lines(surf, main_col, False, pts, max(1, thickness - 1))
        pygame.draw.lines(surf, spec_col, False, [(x, y - 1) for x, y in pts], max(1, thickness // 3))
        if self.theme_spec.get("braided_ropes"):
            # Authentic 1993 WWF Royal Rumble diagonal twisted/braided rope wrap notches!
            dist = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
            n_twists = max(8, int(dist / (9 if thickness <= 4 else 16)))
            for k in range(1, n_twists):
                t = k / float(n_twists)
                if t < t0 or t > t1:
                    continue
                bend = self._rope_bend(t, peak_t)
                rx = int(round(p0[0] + (p1[0] - p0[0]) * t + bow_dx * bend))
                ry = int(round(p0[1] + (p1[1] - p0[1]) * t + bow_dy * bend))
                d = max(1, thickness // 2)
                pygame.draw.line(surf, dark_col, (rx - 1, ry - d), (rx + 2, ry + d), 1)
                pygame.draw.line(surf, spec_col, (rx + 1, ry - d), (rx + 3, ry + d - 1), 1)

    def draw_side_rope_slice_32(
        self,
        surf: pygame.Surface,
        side: str,
        t0: float,
        t1: float,
    ) -> None:
        """Draw one depth-ordered segment [t0..t1] of the left or right sloped ropes for true 3D occlusion."""
        my = int(round(self.mat_bounce * 0.5))
        tl = (MAT_TL[0] // 2, MAT_TL[1] // 2 + my)
        tr = (MAT_TR[0] // 2, MAT_TR[1] // 2 + my)
        bl = (MAT_BL[0] // 2, MAT_BL[1] // 2 + my)
        br = (MAT_BR[0] // 2, MAT_BR[1] // 2 + my)
        if side == "left":
            bow = -self.rope_flex["left"] * 0.5
            pk = self.rope_contact_t.get("left", 0.5)
            for offset, colors in zip(ROPE_OFFSETS, self.rope_colors):
                y_b = tl[1] - int(round(offset * 0.42))
                y_f = bl[1] - int(round(offset * 0.50))
                self._draw_rope(surf, (tl[0] + 5, y_b), (bl[0] + 6, y_f), colors, bow, 0.0, 3, peak_t=pk, t_range=(t0, t1))
        else:
            bow = self.rope_flex["right"] * 0.5
            pk = self.rope_contact_t.get("right", 0.5)
            for offset, colors in zip(ROPE_OFFSETS, self.rope_colors):
                y_b = tr[1] - int(round(offset * 0.42))
                y_f = br[1] - int(round(offset * 0.50))
                self._draw_rope(surf, (tr[0] - 5, y_b), (br[0] - 6, y_f), colors, bow, 0.0, 3, peak_t=pk, t_range=(t0, t1))

    def draw_back(self, surf: pygame.Surface, crowd_fx=None) -> None:
        my = int(round(self.mat_bounce))
        if self.has_custom_plate:
            bob = crowd_fx.crowd_bob_y if crowd_fx is not None else 0
            surf.fill((12, 14, 18))
            surf.blit(self.bg_surface, (0, 0))
            if bob != 0:
                surf.blit(self.bg_surface, (0, bob), area=pygame.Rect(0, 0, SCREEN_W, 204))
            if crowd_fx is not None:
                crowd_fx.draw_flashes(surf)
            if my != 0:
                surf.blit(self.bg_surface, (0, 200 + my), area=pygame.Rect(0, 200, SCREEN_W, SCREEN_H - 200))
        else:
            if self.crowd_bg is not None:
                bob = crowd_fx.crowd_bob_y if crowd_fx is not None else 0
                surf.fill((12, 14, 18))
                surf.blit(self.crowd_bg, (0, bob))
                if crowd_fx is not None:
                    crowd_fx.draw_flashes(surf)
            surf.blit(self.bg_surface, (0, my))
        self._draw_post(surf, (MAT_TL[0], MAT_TL[1] + my), 0.84, +1, is_front=False)
        self._draw_post(surf, (MAT_TR[0], MAT_TR[1] + my), 0.84, -1, is_front=False)

        top_bow = -self.rope_flex["top"] + my
        for offset, colors in zip(ROPE_OFFSETS, self.rope_colors):
            y_back = MAT_TL[1] + my - int(round(offset * 0.84))
            self._draw_rope(surf, (MAT_TL[0] + 24, y_back), (MAT_TR[0] - 24, y_back), colors, 0.0, top_bow, 6)

        left_bow = -self.rope_flex["left"]
        right_bow = self.rope_flex["right"]
        for offset, colors in zip(ROPE_OFFSETS, self.rope_colors):
            y_b = MAT_TL[1] + my - int(round(offset * 0.84))
            y_f = MAT_BL[1] + my - int(round(offset * 1.0))
            self._draw_rope(surf, (MAT_TL[0] + 10, y_b), (MAT_BL[0] + 12, y_f), colors, left_bow, 0.0, 6)
            self._draw_rope(surf, (MAT_TR[0] - 10, y_b), (MAT_BR[0] - 12, y_f), colors, right_bow, 0.0, 6)

    def draw_front_ropes(self, surf: pygame.Surface) -> None:
        my = int(round(self.mat_bounce))
        bot_bow = self.rope_flex["bottom"] + my
        for offset, colors in zip(ROPE_OFFSETS, self.rope_colors):
            y_f = MAT_BL[1] + my - int(round(offset * 1.0))
            self._draw_rope(surf, (MAT_BL[0] + 24, y_f), (MAT_BR[0] - 24, y_f), colors, 0.0, bot_bow, 8)
        self._draw_post(surf, (MAT_BL[0], MAT_BL[1] + my), 1.0, +1, is_front=True)
        self._draw_post(surf, (MAT_BR[0], MAT_BR[1] + my), 1.0, -1, is_front=True)

    @staticmethod
    def _quantize_bg(surf: pygame.Surface) -> pygame.Surface:
        """Apply crisp 32-bit PS1/Saturn 5-bit/channel high-color quantization to arena surfaces."""
        has_alpha = bool(surf.get_flags() & pygame.SRCALPHA)
        w, h = surf.get_size()
        fmt = "RGBA" if has_alpha else "RGB"
        has_disp = bool(pygame.display.get_init() and pygame.display.get_surface() is not None)
        conv = (surf.convert_alpha() if has_alpha else surf.convert()) if has_disp else surf
        buf = bytearray(pygame.image.tobytes(conv, fmt))
        step = 4 if has_alpha else 3
        for i in range(0, len(buf), step):
            buf[i] = min(255, buf[i] + 4) & 0xF8
            buf[i + 1] = min(255, buf[i + 1] + 4) & 0xF8
            buf[i + 2] = min(255, buf[i + 2] + 4) & 0xF8
            if has_alpha:
                buf[i + 3] = 0 if buf[i + 3] < 96 else 255
        out = pygame.image.frombytes(bytes(buf), (w, h), fmt)
        if has_disp:
            return out.convert_alpha() if has_alpha else out.convert()
        return out

    def draw_back_32(
        self,
        surf: pygame.Surface,
        crowd_fx=None,
        cam_dx: float = 0.0,
        cam_dy: float = 0.0,
        draw_side_ropes: bool = True,
    ) -> None:
        """Render multi-plane parallax arena crowd, ring plate, dynamic back posts & flexing ropes onto 640x360."""
        my = int(round(self.mat_bounce * 0.5))
        surf.fill((12, 14, 18))
        bob = (crowd_fx.crowd_bob_y // 3) if crowd_fx is not None else 0
        # Multi-plane 2.5D parallax: far stands lag slightly behind camera pan (edge-clamped, zero black gaps!)
        bg_px = max(-8, min(8, int(round(-cam_dx * 0.032))))
        bg_py = max(-3, min(3, int(round(-cam_dy * 0.018))))
        if self.has_custom_plate:
            # Realistic 16:9 arena plate: top stands shift with parallax + crowd pop + PPV bokeh flashbulbs!
            surf.blit(self.bg_surface_32, (0, 0))
            if bg_px != 0 or bob != 0 or bg_py != 0:
                surf.blit(self.bg_surface_32, (bg_px, bob + bg_py), area=pygame.Rect(0, 0, 640, 102))
                if bg_px > 0:
                    surf.blit(self.bg_surface_32, (0, bob + bg_py), area=pygame.Rect(0, 0, bg_px, 102))
                elif bg_px < 0:
                    surf.blit(self.bg_surface_32, (640 + bg_px, bob + bg_py), area=pygame.Rect(640 + bg_px, 0, -bg_px, 102))
            if crowd_fx is not None:
                for f in crowd_fx.flashes:
                    p = 1.0 - (f.timer / f.max_timer)
                    r = max(1, int(4.0 * math.sin(p * math.pi)) + 1)
                    fx, fy = f.x // 2 + bg_px, min(96, f.y // 2 + bg_py)
                    pygame.draw.circle(surf, (236, 232, 188), (fx, fy), r + 1, 1)
                    pygame.draw.circle(surf, (255, 255, 240), (fx, fy), max(1, r - 1))
                    pygame.draw.line(surf, (255, 255, 255), (fx - r - 3, fy), (fx + r + 3, fy), 1)
                    pygame.draw.line(surf, (255, 255, 255), (fx, fy - r - 3), (fx, fy + r + 3), 1)
            if my != 0:
                surf.blit(self.bg_surface_32, (0, 100 + my), area=pygame.Rect(0, 100, 640, 260))
            # Sprint 3: Layer 4-state reactive ringside commentators ON TOP of custom arena plates!
            comm_st = getattr(crowd_fx, "commentator_state", "call") if crowd_fx is not None else "call"
            comm_surf = self.commentators_rr_32.get(comm_st) or self.commentators_rr_32.get("call")
            if comm_surf is not None:
                surf.blit(comm_surf, (194 + bg_px // 2, 62 + my // 2), area=pygame.Rect(0, 0, comm_surf.get_width(), 44))
        else:
            if self.crowd_bg_32 is not None:
                surf.blit(self.crowd_bg_32, (0, 0))
            # Close-up 3-frame animated Royal Rumble stands (y=0..114) with far-plane parallax!
            c_idx = getattr(crowd_fx, "crowd_anim_frame", 0) if crowd_fx is not None else 0
            if self.crowd_rr_frames_32:
                cf = self.crowd_rr_frames_32[max(0, min(len(self.crowd_rr_frames_32) - 1, c_idx))]
                surf.blit(cf, (bg_px, bob + bg_py))
                if bg_px > 0:
                    surf.blit(cf, (0, bob + bg_py), area=pygame.Rect(0, 0, bg_px, cf.get_height()))
                elif bg_px < 0:
                    surf.blit(cf, (640 + bg_px, bob + bg_py), area=pygame.Rect(640 + bg_px, 0, -bg_px, cf.get_height()))
            aisle_acc = self.theme_spec.get("aisle_accent")
            if aisle_acc is not None:
                # Subtle themed PPV broadcast aisle light strips framing the dark center entrance stairwell!
                pygame.draw.line(surf, aisle_acc, (253 + bg_px, 0), (253 + bg_px, 61), 2)
                pygame.draw.line(surf, aisle_acc, (386 + bg_px, 0), (386 + bg_px, 61), 2)
                for sy_a in (12, 26, 40, 54):
                    pygame.draw.line(surf, aisle_acc, (296 + bg_px, sy_a), (344 + bg_px, sy_a), 1)
            surf.blit(self.guardrail_rr_32, (bg_px // 2, 0))
            if crowd_fx is not None:
                for f in crowd_fx.flashes:
                    p = 1.0 - (f.timer / f.max_timer)
                    r = max(1, int(3.5 * math.sin(p * math.pi)) + 1)
                    fx, fy = f.x // 2 + bg_px, min(104, f.y // 2 + bg_py)
                    pygame.draw.circle(surf, (248, 248, 224), (fx, fy), max(1, r - 1))
                    pygame.draw.line(surf, (255, 255, 255), (fx - r - 2, fy), (fx + r + 2, fy), 1)
                    pygame.draw.line(surf, (255, 255, 255), (fx, fy - r - 2), (fx, fy + r + 2), 1)
            surf.blit(self.bg_surface_32, (0, my))
            # Iconic Reactive Commentators seated left-of-center behind the back ropes
            comm_st = getattr(crowd_fx, "commentator_state", "call") if crowd_fx is not None else "call"
            comm_surf = self.commentators_rr_32.get(comm_st) or self.commentators_rr_32.get("call")
            if comm_surf is not None:
                surf.blit(comm_surf, (194 + bg_px // 2, 62 + my // 2), area=pygame.Rect(0, 0, comm_surf.get_width(), 44))
        tl = (MAT_TL[0] // 2, MAT_TL[1] // 2 + my)
        tr = (MAT_TR[0] // 2, MAT_TR[1] // 2 + my)
        bl = (MAT_BL[0] // 2, MAT_BL[1] // 2 + my)
        br = (MAT_BR[0] // 2, MAT_BR[1] // 2 + my)
        self._draw_post(surf, tl, 0.42, +1, is_front=False)
        self._draw_post(surf, tr, 0.42, -1, is_front=False)

        top_bow = -self.rope_flex["top"] * 0.5 + my
        top_pk = self.rope_contact_t.get("top", 0.5)
        for offset, colors in zip(ROPE_OFFSETS, self.rope_colors):
            y_back = tl[1] - int(round(offset * 0.42))
            self._draw_rope(surf, (tl[0] + 12, y_back), (tr[0] - 12, y_back), colors, 0.0, top_bow, 3, peak_t=top_pk)

        if draw_side_ropes:
            self.draw_side_rope_slice_32(surf, "left", 0.0, 1.0)
            self.draw_side_rope_slice_32(surf, "right", 0.0, 1.0)

        # Classic white braided TAG ROPES hanging from top-left (Team 1) & top-right (Team 2) corners!
        if self.tag_team:
            for (px, py, sgn) in ((tl[0], tl[1] - int(114 * 0.42), -1), (tr[0], tr[1] - int(114 * 0.42), +1)):
                pts = [(px, py), (px + sgn * 8, py + 12), (px + sgn * 16, py + 16), (px + sgn * 22, py + 10)]
                pygame.draw.lines(surf, (16, 18, 24), False, pts, 4)
                pygame.draw.lines(surf, (242, 242, 236), False, pts, 2)

    def draw_front_ropes_32(self, surf: pygame.Surface) -> None:
        my = int(round(self.mat_bounce * 0.5))
        bl = (MAT_BL[0] // 2, MAT_BL[1] // 2 + my)
        br = (MAT_BR[0] // 2, MAT_BR[1] // 2 + my)
        bot_bow = self.rope_flex["bottom"] * 0.5 + my
        bot_pk = self.rope_contact_t.get("bottom", 0.5)
        for offset, colors in zip(ROPE_OFFSETS, self.rope_colors):
            y_f = bl[1] - int(round(offset * 0.50))
            self._draw_rope(surf, (bl[0] + 12, y_f), (br[0] - 12, y_f), colors, 0.0, bot_bow, 4, peak_t=bot_pk)
        self._draw_post(surf, bl, 0.50, +1, is_front=True)
        self._draw_post(surf, br, 0.50, -1, is_front=True)

    @staticmethod
    def _draw_blue_bar_32(
        surf: pygame.Surface,
        p0: tuple[int, int],
        p1: tuple[int, int],
        thickness: int = 3,
        alpha: int = 255,
    ) -> None:
        """Draw an iconic 1980s/90s WWF chunky royal-blue welded steel cage bar with dark outline & highlight."""
        if alpha >= 250:
            pygame.draw.line(surf, (12, 18, 38), p0, p1, thickness + 2)
            pygame.draw.line(surf, (28, 80, 186), p0, p1, thickness)
            pygame.draw.line(surf, (56, 132, 242), (p0[0], p0[1] - 1), (p1[0], p1[1] - 1), max(1, thickness - 1))
            pygame.draw.line(surf, (138, 198, 255), (p0[0] - 1, p0[1] - 1), (p1[0] - 1, p1[1] - 1), 1)
        else:
            pygame.draw.line(surf, (18, 36, 78, alpha), p0, p1, thickness + 2)
            pygame.draw.line(surf, (46, 122, 236, alpha), p0, p1, thickness)
            pygame.draw.line(surf, (148, 204, 255, min(255, alpha + 28)), (p0[0], p0[1] - 1), (p1[0], p1[1] - 1), 1)

    def _get_cage_back_cache(self, size: tuple[int, int]) -> pygame.Surface:
        cache = getattr(self, "_cage_back_cache", None)
        if cache is not None and cache.get_size() == size:
            return cache
        surf = pygame.Surface(size, pygame.SRCALPHA)
        h_back = 101
        h_front = 154

        tl_b = (MAT_TL[0] // 2, MAT_TL[1] // 2)
        tr_b = (MAT_TR[0] // 2, MAT_TR[1] // 2)
        bl_b = (MAT_BL[0] // 2, MAT_BL[1] // 2)
        br_b = (MAT_BR[0] // 2, MAT_BR[1] // 2)

        tl_t = (tl_b[0], tl_b[1] - h_back)
        tr_t = (tr_b[0], tr_b[1] - h_back)
        bl_t = (bl_b[0], bl_b[1] - h_front)
        br_t = (br_b[0], br_b[1] - h_front)

        # Back wall: 14 welded vertical steel bars + 6 horizontal steel crossbars
        v_cols = 14
        for i in range(1, v_cols):
            t = i / float(v_cols)
            x = int(round(tl_b[0] + (tr_b[0] - tl_b[0]) * t))
            self._draw_blue_bar_32(surf, (x, tl_t[1]), (x, tl_b[1]), thickness=2)
        h_rows = 6
        for j in range(1, h_rows):
            t = j / float(h_rows)
            y = int(round(tl_t[1] + (tl_b[1] - tl_t[1]) * t))
            self._draw_blue_bar_32(surf, (tl_b[0], y), (tr_b[0], y), thickness=2)
        self._draw_blue_bar_32(surf, tl_t, tr_t, thickness=4)
        self._draw_blue_bar_32(surf, tl_b, tr_b, thickness=3)

        # Left & Right 2.5D perspective side steel walls
        side_cols = 6
        for i in range(1, side_cols):
            t = i / float(side_cols)
            lx = int(round(tl_b[0] + (bl_b[0] - tl_b[0]) * t))
            ly_b = int(round(tl_b[1] + (bl_b[1] - tl_b[1]) * t))
            ly_t = int(round(tl_t[1] + (bl_t[1] - tl_t[1]) * t))
            self._draw_blue_bar_32(surf, (lx, ly_t), (lx, ly_b), thickness=2)

            rx = int(round(tr_b[0] + (br_b[0] - tr_b[0]) * t))
            ry_b = int(round(tr_b[1] + (br_b[1] - tr_b[1]) * t))
            ry_t = int(round(tr_t[1] + (br_t[1] - tr_t[1]) * t))
            self._draw_blue_bar_32(surf, (rx, ry_t), (rx, ry_b), thickness=2)

        for j in range(1, h_rows):
            t = j / float(h_rows)
            ly0 = int(round(tl_t[1] + (tl_b[1] - tl_t[1]) * t))
            ly1 = int(round(bl_t[1] + (bl_b[1] - bl_t[1]) * t))
            self._draw_blue_bar_32(surf, (tl_b[0], ly0), (bl_b[0], ly1), thickness=2)
            self._draw_blue_bar_32(surf, (tr_b[0], ly0), (br_b[0], ly1), thickness=2)

        self._draw_blue_bar_32(surf, tl_t, bl_t, thickness=4)
        self._draw_blue_bar_32(surf, tr_t, br_t, thickness=4)
        self._draw_blue_bar_32(surf, tl_t, tl_b, thickness=4)
        self._draw_blue_bar_32(surf, tr_t, tr_b, thickness=4)
        self._cage_back_cache = surf
        return surf

    def draw_cage_back_32(self, surf: pygame.Surface) -> None:
        """Draw the towering 18-foot back, left & right walls of the Classic 80s WWF Big Blue Steel Cage!"""
        if not self.steel_cage:
            return
        my = int(round(self.mat_bounce * 0.5))
        sh = int(round(self.cage_shake * 0.5))
        surf.blit(self._get_cage_back_cache(surf.get_size()), (sh, my))

    def _get_cage_front_cache(self, size: tuple[int, int]) -> pygame.Surface:
        cache = getattr(self, "_cage_front_cache", None)
        if cache is not None and cache.get_size() == size:
            return cache
        # Single pre-rendered translucent + solid foreground cage surface (zero per-frame SRCALPHA allocs!)
        out = pygame.Surface(size, pygame.SRCALPHA)
        h_front = 154
        bl_b = (MAT_BL[0] // 2, MAT_BL[1] // 2)
        br_b = (MAT_BR[0] // 2, MAT_BR[1] // 2)
        bl_t = (bl_b[0], bl_b[1] - h_front)
        br_t = (br_b[0], br_b[1] - h_front)

        door_x0 = 468
        door_x1 = 532
        door_y_top = bl_b[1] - 104
        door_y_bot = bl_b[1]

        v_cols = 14
        for i in range(1, v_cols):
            t = i / float(v_cols)
            x = int(round(bl_b[0] + (br_b[0] - bl_b[0]) * t))
            if door_x0 <= x <= door_x1:
                self._draw_blue_bar_32(out, (x, bl_t[1]), (x, door_y_top), thickness=2, alpha=52)
                continue
            self._draw_blue_bar_32(out, (x, bl_t[1]), (x, bl_b[1]), thickness=2, alpha=52)
        for j in range(1, 6):
            t = j / 6.0
            y = int(round(bl_t[1] + (bl_b[1] - bl_t[1]) * t))
            if y < door_y_top:
                self._draw_blue_bar_32(out, (bl_b[0], y), (br_b[0], y), thickness=2, alpha=52)
            else:
                self._draw_blue_bar_32(out, (bl_b[0], y), (door_x0, y), thickness=2, alpha=52)
                self._draw_blue_bar_32(out, (door_x1, y), (br_b[0], y), thickness=2, alpha=52)
        self._draw_blue_bar_32(out, bl_t, br_t, thickness=3, alpha=135)

        for mx in (door_x0 + 21, door_x0 + 42):
            self._draw_blue_bar_32(out, (mx, door_y_top), (mx, door_y_bot), thickness=2, alpha=95)
        for j in range(1, 4):
            fy = door_y_top + int((door_y_bot - door_y_top) * (j / 4.0))
            self._draw_blue_bar_32(out, (door_x0, fy), (door_x1, fy), thickness=2, alpha=95)

        # Solid front corner stanchions + Padlocked Blue Cage Door frame (Pin/Sub ONLY — NO ESCAPE!)
        self._draw_blue_bar_32(out, bl_t, bl_b, thickness=4)
        self._draw_blue_bar_32(out, br_t, br_b, thickness=4)
        self._draw_blue_bar_32(out, (door_x0, door_y_top), (door_x0, door_y_bot), thickness=3)
        self._draw_blue_bar_32(out, (door_x1, door_y_top), (door_x1, door_y_bot), thickness=3)
        self._draw_blue_bar_32(out, (door_x0, door_y_top), (door_x1, door_y_top), thickness=3)

        # Heavy chained steel bar + chunky brass padlock sealing the door shut!
        ly = (door_y_top + door_y_bot) // 2
        pygame.draw.line(out, (24, 28, 36, 255), (door_x0 - 6, ly - 2), (door_x0 + 16, ly + 2), 4)
        pygame.draw.line(out, (176, 186, 202, 255), (door_x0 - 5, ly - 2), (door_x0 + 15, ly + 2), 2)
        pygame.draw.arc(out, (214, 224, 238, 255), (door_x0 - 2, ly - 10, 8, 8), 0.0, math.pi, 2)
        pygame.draw.rect(out, (16, 18, 26, 255), (door_x0 - 4, ly - 4, 12, 11))
        pygame.draw.rect(out, (238, 198, 52, 255), (door_x0 - 3, ly - 3, 10, 9))
        pygame.draw.rect(out, (255, 244, 164, 255), (door_x0 - 2, ly - 2, 4, 3))
        pygame.draw.rect(out, (38, 28, 12, 255), (door_x0 + 1, ly + 1, 2, 3))

        self._cage_front_cache = out
        return out

    def draw_cage_front_32(self, surf: pygame.Surface) -> None:
        """Draw cached translucent cutaway foreground 18-foot Big Blue Steel Cage wall + Padlocked Door."""
        if not self.steel_cage:
            return
        my = int(round(self.mat_bounce * 0.5))
        sh = int(round(self.cage_shake * 0.5))
        surf.blit(self._get_cage_front_cache(surf.get_size()), (sh, my))

    def draw_announce_table_32(self, surf: pygame.Surface, cam_dx: float = 0.0) -> None:
        fg_px = max(-10, min(10, int(round(cam_dx * 0.042))))
        if self.chair_available:
            # Theme-authentic folded tubular steel chair leaning against left front apron (auto-uses assets/props/ if present!)
            cx, cy = int(self.chair_pos[0] * 0.5) + fg_px, int(self.chair_pos[1] * 0.5)
            ch_st = str(self.theme_spec.get("chair_style", "green"))
            prop_chair = self.weapon_props_32.get(f"chair_{ch_st}") or self.weapon_props_32.get("chair_green") or self.weapon_props_32.get("chair_chrome")
            if prop_chair is not None:
                pygame.draw.ellipse(surf, (8, 12, 22), (cx - 14, cy - 2, 28, 7))
                surf.blit(prop_chair, (cx - prop_chair.get_width() // 2, cy - prop_chair.get_height() + 3))
            else:
                if ch_st == "chrome":
                    c_frame, c_back, c_seat, c_hi, c_leg_hi, c_leg_dk = (118, 124, 136), (168, 176, 190), (144, 152, 166), (242, 246, 252), (222, 230, 240), (72, 76, 86)
                elif ch_st == "black_gold":
                    c_frame, c_back, c_seat, c_hi, c_leg_hi, c_leg_dk = (28, 30, 38), (44, 48, 58), (36, 40, 50), (236, 192, 42), (96, 102, 118), (14, 16, 22)
                elif ch_st == "royal_gold":
                    c_frame, c_back, c_seat, c_hi, c_leg_hi, c_leg_dk = (18, 44, 128), (28, 72, 188), (22, 56, 154), (242, 198, 44), (112, 162, 244), (10, 22, 72)
                elif ch_st == "crimson":
                    c_frame, c_back, c_seat, c_hi, c_leg_hi, c_leg_dk = (114, 18, 24), (176, 28, 36), (144, 22, 30), (242, 198, 48), (232, 102, 108), (64, 10, 14)
                elif ch_st == "teal":
                    c_frame, c_back, c_seat, c_hi, c_leg_hi, c_leg_dk = (14, 96, 114), (24, 152, 174), (18, 124, 144), (244, 206, 52), (118, 228, 242), (8, 52, 66)
                elif ch_st == "orange_black":
                    c_frame, c_back, c_seat, c_hi, c_leg_hi, c_leg_dk = (142, 56, 12), (224, 98, 18), (186, 78, 14), (248, 212, 68), (246, 156, 72), (76, 28, 6)
                else:
                    c_frame, c_back, c_seat, c_hi, c_leg_hi, c_leg_dk = (18, 72, 42), (28, 112, 62), (22, 92, 52), (92, 196, 128), (72, 162, 102), (14, 48, 28)
                pygame.draw.ellipse(surf, (8, 12, 22), (cx - 14, cy - 2, 28, 7))
                pygame.draw.rect(surf, (10, 12, 16), (cx - 12, cy - 32, 24, 34), border_radius=5)
                pygame.draw.rect(surf, c_frame, (cx - 10, cy - 30, 20, 30), border_radius=4)
                pygame.draw.rect(surf, c_back, (cx - 9, cy - 29, 18, 11), border_radius=3)
                pygame.draw.line(surf, c_hi, (cx - 7, cy - 28), (cx + 7, cy - 28), 1)
                pygame.draw.rect(surf, (12, 16, 24), (cx - 7, cy - 17, 14, 5))
                pygame.draw.rect(surf, c_seat, (cx - 9, cy - 11, 18, 8), border_radius=2)
                pygame.draw.line(surf, c_hi, (cx - 8, cy - 11), (cx + 8, cy - 11), 1)
                pygame.draw.line(surf, c_leg_dk, (cx - 7, cy - 7), (cx + 7, cy - 7), 1)
                pygame.draw.rect(surf, (12, 16, 24), (cx - 6, cy - 3, 12, 5))
                pygame.draw.line(surf, c_leg_hi, (cx - 9, cy - 27), (cx - 9, cy - 1), 1)
                pygame.draw.line(surf, c_leg_dk, (cx + 9, cy - 27), (cx + 9, cy - 1), 1)
                # Hinge rivets & cross-brace bar for realistic tubular steel read
                pygame.draw.circle(surf, c_hi, (cx - 9, cy - 12), 1)
                pygame.draw.circle(surf, c_hi, (cx + 9, cy - 12), 1)
        # RC5 Solid Steel Ring Steps (bottom-left ringside hazard!)
        if not self.steel_cage:
            stx, sty = int(self.steps_pos[0] * 0.5) + fg_px, int(self.steps_pos[1] * 0.5)
            pygame.draw.rect(surf, (10, 12, 18), (stx - 26, sty - 14, 52, 24), border_radius=2)
            pygame.draw.rect(surf, (118, 128, 144), (stx - 24, sty - 12, 48, 8))
            pygame.draw.rect(surf, (158, 168, 184), (stx - 24, sty - 12, 48, 3))
            pygame.draw.rect(surf, (94, 102, 118), (stx - 24, sty - 4, 48, 12))
            pygame.draw.line(surf, (214, 224, 238), (stx - 23, sty - 4), (stx + 23, sty - 4), 1)
            for gx in range(stx - 20, stx + 21, 8):
                pygame.draw.line(surf, (62, 68, 82), (gx, sty - 2), (gx, sty + 6), 1)
        # RC5 Bamboo Kendo Stick leaning at front-left ringside (segmented bamboo + black cord tsuka wrap!)
        if self.kendo_available:
            kx, ky = int(self.kendo_pos[0] * 0.5) + fg_px, int(self.kendo_pos[1] * 0.5)
            prop_k = self.weapon_props_32.get("kendo_stick")
            if prop_k is not None:
                surf.blit(prop_k, (kx - prop_k.get_width() // 2, ky - prop_k.get_height() // 2))
            else:
                pygame.draw.line(surf, (14, 12, 10), (kx - 17, ky + 4), (kx + 19, ky - 5), 5)
                pygame.draw.line(surf, (214, 174, 96), (kx - 16, ky + 4), (kx + 18, ky - 5), 3)
                pygame.draw.line(surf, (248, 226, 154), (kx - 15, ky + 3), (kx + 17, ky - 6), 1)
                # Segmented bamboo binding bands + dark leather tsuka grip handle
                pygame.draw.line(surf, (32, 34, 42), (kx - 16, ky + 4), (kx - 6, ky + 1), 3)
                pygame.draw.line(surf, (132, 92, 42), (kx + 2, ky - 1), (kx + 3, ky - 2), 2)
                pygame.draw.line(surf, (218, 62, 48), (kx + 15, ky - 4), (kx + 17, ky - 5), 2)
        # RC5 Brass Ring Bell & Mallet beside the announce desk (wooden base + gleaming brass dome!)
        if self.bell_hammer_available:
            bx, by = int(self.bell_hammer_pos[0] * 0.5) + fg_px, int(self.bell_hammer_pos[1] * 0.5)
            prop_b = self.weapon_props_32.get("ring_bell")
            if prop_b is not None:
                surf.blit(prop_b, (bx - prop_b.get_width() // 2, by - prop_b.get_height() // 2))
            else:
                pygame.draw.rect(surf, (62, 38, 18), (bx - 11, by - 1, 22, 6), border_radius=2)
                pygame.draw.ellipse(surf, (14, 12, 10), (bx - 9, by - 6, 18, 10))
                pygame.draw.ellipse(surf, (232, 184, 38), (bx - 8, by - 5, 16, 8))
                pygame.draw.ellipse(surf, (255, 244, 158), (bx - 5, by - 4, 8, 4))
                pygame.draw.circle(surf, (148, 104, 18), (bx, by - 2), 2)
                pygame.draw.line(surf, (118, 74, 34), (bx + 6, by + 2), (bx + 17, by - 5), 3)
                pygame.draw.rect(surf, (224, 182, 46), (bx + 15, by - 8, 5, 6))
        surf.blit(self.fg_announce_broken_32 if self.table_broken else self.fg_announce_intact_32, (fg_px, 0))
        for d in self.debris:
            pygame.draw.rect(surf, (16, 16, 22), (int(d.x * 0.5) - 1, int(d.y * 0.5) - 1, max(2, d.w // 2 + 2), max(2, d.h // 2 + 2)))
            pygame.draw.rect(surf, d.col, (int(d.x * 0.5), int(d.y * 0.5), max(1, d.w // 2), max(1, d.h // 2)))

    def draw_announce_table(self, surf: pygame.Surface) -> None:
        if self.chair_available:
            cx, cy = int(self.chair_pos[0]), int(self.chair_pos[1])
            # Folded steel wrestling chair leaning against front apron
            pygame.draw.rect(surf, (16, 18, 22), (cx - 20, cy - 52, 40, 56), border_radius=4)
            pygame.draw.rect(surf, (112, 122, 138), (cx - 17, cy - 49, 34, 50), border_radius=3)
            pygame.draw.rect(surf, (58, 66, 78), (cx - 12, cy - 38, 24, 18), border_radius=2)
            pygame.draw.line(surf, (196, 206, 218), (cx - 15, cy - 47), (cx + 15, cy - 47), 2)
        surf.blit(self.fg_announce_broken if self.table_broken else self.fg_announce_intact, (0, 0))
        for d in self.debris:
            d.draw(surf)
