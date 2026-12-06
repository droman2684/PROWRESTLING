"""Canonical hardware, ROM, video, and roster reference constants for WWF WrestleFest."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
import sys


def resource_root() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parents[2]


ROOT_DIR = resource_root()
CACHE_DIR = ROOT_DIR / "build" / "wfest_cache"
BUNDLED_CACHE_DIR = ROOT_DIR / "wfest_cache"
MAME_DUMP_DIR = ROOT_DIR / "research" / "wfest_repro" / "mame_out" / "wwfwfest"

DEFAULT_ROM_PATH = Path(r"C:\Users\droma\Desktop\MAME OFFICIAL\roms\wwfwfest.zip")
ROM_SHA256 = "8EF2C4535703CF7D6DFBF8D6B0205BD8F902634DA2D77AB96CB7F2CAF834FC30"

DEFAULT_VIDEO_PATH = Path(
    r"C:\Users\droma\Videos\Screen Recordings\Screen Recording 2026-12-05 112033.mp4"
)
VIDEO_SHA256 = "38868DE20296D0E3CDAA711928188B47B9955FA5CE371B96762D141C13C3F897"

# Exact Technos wwfwfest MAME raster timing
LOGICAL_W = 320
LOGICAL_H = 240
REF_FPS = Fraction(15625, 272)  # 57.44485294117647 Hz
TICK_SECONDS = float(Fraction(272, 15625))

# Ring geometry in 320x240 logical space (calibrated against MAME 0004.png)
RING_LEFT = 40
RING_RIGHT = 282
RING_TOP_Y = 74
RING_BOTTOM_Y = 212
RING_APRONS_Y = 218
TOP_ROPE_Y = 64
FRONT_ROPE_TOP_Y = 152
FRONT_ROPE_MID_Y = 172
FRONT_ROPE_BOT_Y = 192
RING_CENTER_X = (RING_LEFT + RING_RIGHT) // 2
RING_CENTER_Y = (RING_TOP_Y + RING_BOTTOM_Y) // 2


@dataclass(frozen=True)
class WrestlerSpec:
    key: str
    display_name: str
    short_name: str
    pal_bank: int
    speed: float
    power: int
    stamina: int
    finisher_name: str
    primary_rgb: tuple[int, int, int]
    trim_rgb: tuple[int, int, int]
    skin_rgb: tuple[int, int, int]
    hair_rgb: tuple[int, int, int]
    # Base gfx2 sprite tile code for standing idle (used when ROM is present)
    gfx2_base: int
    playable: bool = True


# Original 10 playable WrestleFest superstars + Demolition bosses + Referee
ROSTER: tuple[WrestlerSpec, ...] = (
    WrestlerSpec(
        "hogan", "HULK HOGAN", "HOGAN", 1, 1.05, 92, 100, "ATOMIC LEG DROP",
        (238, 204, 0), (221, 34, 34), (238, 168, 118), (238, 204, 85), 0xB9D0,
    ),
    WrestlerSpec(
        "warrior", "ULTIMATE WARRIOR", "WARRIOR", 5, 1.12, 95, 96, "GORILLA PRESS SLAM",
        (34, 204, 68), (238, 51, 187), (238, 168, 118), (221, 187, 85), 0xB9D0,
    ),
    WrestlerSpec(
        "slaughter", "SGT. SLAUGHTER", "SLAUGHTER", 2, 0.96, 86, 94, "COBRA CLUTCH",
        (68, 102, 51), (34, 34, 34), (238, 168, 118), (68, 51, 34), 0xBA20,
    ),
    WrestlerSpec(
        "perfect", "MR. PERFECT", "PERFECT", 4, 1.10, 82, 92, "PERFECT PLEX",
        (204, 238, 51), (34, 34, 34), (238, 175, 130), (221, 187, 68), 0xBA70,
    ),
    WrestlerSpec(
        "roberts", "JAKE ROBERTS", "ROBERTS", 3, 1.00, 84, 92, "DDT",
        (51, 136, 68), (221, 221, 221), (225, 160, 115), (68, 44, 34), 0xBAC0,
    ),
    WrestlerSpec(
        "dibiase", "TED DIBIASE", "DIBIASE", 6, 1.02, 85, 90, "MILLION DOLLAR DREAM",
        (34, 34, 34), (238, 204, 0), (238, 168, 118), (68, 44, 34), 0xBB10,
    ),
    WrestlerSpec(
        "bossman", "BIG BOSS MAN", "BOSS MAN", 7, 0.95, 90, 96, "BOSS MAN SLAM",
        (85, 153, 221), (34, 34, 51), (225, 160, 115), (85, 51, 34), 0xBB60,
    ),
    WrestlerSpec(
        "earthquake", "EARTHQUAKE", "QUAKE", 10, 0.85, 98, 105, "EARTHQUAKE SPLASH",
        (17, 85, 221), (221, 221, 221), (238, 168, 118), (85, 51, 34), 0xBBB0,
    ),
    WrestlerSpec(
        "hawk", "LOD HAWK", "HAWK", 8, 1.04, 91, 95, "FLYING CLOTHESLINE",
        (221, 34, 34), (34, 34, 34), (238, 168, 118), (68, 44, 34), 0xBC00,
    ),
    WrestlerSpec(
        "animal", "LOD ANIMAL", "ANIMAL", 9, 1.00, 93, 96, "POWERSLAM",
        (221, 34, 34), (204, 204, 204), (238, 168, 118), (68, 44, 34), 0xBC50,
    ),
    WrestlerSpec(
        "smash", "DEMOLITION SMASH", "SMASH", 11, 0.96, 89, 95, "DECAPITATION",
        (34, 34, 34), (204, 204, 204), (238, 168, 118), (51, 34, 34), 0xBCA0,
        playable=False,
    ),
    WrestlerSpec(
        "crush", "DEMOLITION CRUSH", "CRUSH", 12, 0.94, 92, 98, "TILT-A-WHIRL SLAM",
        (34, 34, 34), (170, 51, 187), (238, 168, 118), (51, 34, 34), 0xBCF0,
        playable=False,
    ),
)

PLAYABLE_ROSTER: tuple[WrestlerSpec, ...] = tuple(w for w in ROSTER if w.playable)
ROSTER_BY_KEY: dict[str, WrestlerSpec] = {w.key: w for w in ROSTER}

# Fallback mapping for extended / custom / legacy roster names
EXTENDED_ARCHETYPE_MAP: dict[str, str] = {
    "yokozuna": "earthquake",
    "bam bam": "earthquake",
    "bret": "perfect",
    "shawn": "perfect",
    "razor": "roberts",
    "undertaker": "roberts",
    "diesel": "bossman",
    "lex": "warrior",
    "macho": "hogan",
    "flair": "dibiase",
}


def resolve_wrestler(name_or_key: str) -> WrestlerSpec:
    """Resolve a WrestleFest key or legacy roster name to a WrestlerSpec."""
    low = (name_or_key or "").strip().lower()
    if low in ROSTER_BY_KEY:
        return ROSTER_BY_KEY[low]
    for k, spec in ROSTER_BY_KEY.items():
        if k in low or spec.short_name.lower() in low:
            return spec
    for token, target in EXTENDED_ARCHETYPE_MAP.items():
        if token in low:
            return ROSTER_BY_KEY[target]
    return ROSTER_BY_KEY["hogan"]
