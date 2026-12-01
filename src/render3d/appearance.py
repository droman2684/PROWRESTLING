"""3D wrestler appearance: defaults from roster data, plus editable per-legend overrides.

Defaults are derived from each roster entry (weight class, height, power, speed, colour) with
deterministic variety for hair, facial hair and attire. They are generic looks, not likenesses.
The Create-a-Legend 3D editor (src/create3d.py) writes overrides to appearance3d.json at the
project root; every 3D match reads them.
"""
from __future__ import annotations

import json
import zlib
from dataclasses import fields, replace
from pathlib import Path

from render3d.renderer import ATTIRES, BUILDS, FACIAL_HAIR, HAIR_STYLES, Look

def _user_dir() -> Path:
    """Writable folder for appearance3d.json (project root in a checkout, user data when frozen)."""
    try:
        from app_paths import get_user_data_dir, is_frozen_bundle
        if is_frozen_bundle():
            return Path(get_user_data_dir())
    except Exception:
        pass
    return Path(__file__).resolve().parents[2]


OVERRIDES_PATH = _user_dir() / "appearance3d.json"

BUILD_HEIGHT_IN = {"cruiser": 70.0, "cruiser_tall": 73.0, "heavy": 75.5, "heavy_round": 74.5,
                   "heavy_muscle": 76.0, "super": 80.0, "giant": 84.0, "referee": 69.0}
WRESTLER_BUILDS = tuple(b for b in BUILDS if b != "referee")
BUILD_HEIGHT_IN_LEGEND = 76.0

SKIN_TONES = ((0.95, 0.80, 0.67), (0.93, 0.76, 0.62), (0.82, 0.62, 0.47), (0.70, 0.50, 0.36),
              (0.55, 0.37, 0.25), (0.38, 0.25, 0.17))
HAIR_COLOURS = ((0.06, 0.05, 0.04), (0.18, 0.11, 0.06), (0.32, 0.20, 0.10), (0.55, 0.40, 0.20),
                (0.80, 0.66, 0.38), (0.62, 0.22, 0.10), (0.55, 0.55, 0.56), (0.88, 0.87, 0.84))
GEAR_COLOURS = ((0.06, 0.06, 0.07), (0.94, 0.94, 0.95), (0.70, 0.08, 0.10), (0.10, 0.20, 0.62),
                (0.95, 0.78, 0.12), (0.10, 0.48, 0.22), (0.50, 0.14, 0.58), (0.92, 0.38, 0.62),
                (0.96, 0.48, 0.10), (0.30, 0.65, 0.88), (0.55, 0.56, 0.60), (0.72, 0.58, 0.20),
                (0.40, 0.08, 0.10), (0.05, 0.10, 0.30), (0.20, 0.82, 0.70), (0.98, 0.96, 0.60))


def pick_build(entry: dict) -> str:
    wc = entry.get("weight_class", "heavy")
    h_in = float(entry.get("height", 186)) / 2.54
    power = float(entry.get("power", 1.0))
    speed = float(entry.get("speed", 1.0))
    if wc == "cruiser":
        return "cruiser_tall" if h_in >= 72.0 else "cruiser"
    if wc == "super_heavy":
        return "giant" if h_in >= 80.5 else "super"
    if power >= 1.12:
        return "heavy_muscle"
    if speed <= 0.95 and power < 1.10:
        return "heavy_round"
    return "heavy"


def _nearest(palette, rgb):
    return min(palette, key=lambda c: sum((a - b) ** 2 for a, b in zip(c, rgb)))


def default_look(entry: dict) -> Look:
    rid = str(entry.get("id", "x"))
    h = zlib.crc32(rid.encode("utf-8"))
    build = pick_build(entry)
    h_in = float(entry.get("height", 186)) / 2.54
    scale = max(0.93, min(1.07, h_in / BUILD_HEIGHT_IN.get(build, BUILD_HEIGHT_IN_LEGEND)))
    col = tuple(max(0.0, min(1.0, c / 255.0)) for c in entry.get("color", (200, 40, 40))[:3])
    dark = (0.06, 0.06, 0.07)
    boots = (col, dark, (0.94, 0.94, 0.95))[(h >> 3) % 3]
    return Look(
        build=build, scale=scale,
        skin=SKIN_TONES[h % len(SKIN_TONES)],
        trunks=col, boots=boots,
        kneepads=boots if (h >> 5) % 2 else dark,
        trim=(0.94, 0.94, 0.95) if sum(col) < 1.6 else dark,
        tape=bool((h >> 6) % 4),
        hair=HAIR_COLOURS[(h >> 8) % len(HAIR_COLOURS)],
        hair_style=("short", "short", "long", "bald")[(h >> 11) % 4],
        facial_hair=FACIAL_HAIR[(h >> 13) % len(FACIAL_HAIR)],
        attire=("trunks", "trunks", "tights", "singlet")[(h >> 16) % 4] if build != "giant" else "singlet",
    )


# --- overrides -----------------------------------------------------------------------------------
_CACHE: dict | None = None


def load_overrides(path: Path = OVERRIDES_PATH) -> dict:
    global _CACHE
    if _CACHE is None:
        try:
            _CACHE = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _CACHE = {}
    return _CACHE


def save_overrides(data: dict, path: Path = OVERRIDES_PATH) -> None:
    global _CACHE
    Path(path).write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
    _CACHE = data


def look_to_dict(look: Look) -> dict:
    out = {}
    for f in fields(Look):
        v = getattr(look, f.name)
        out[f.name] = list(v) if isinstance(v, tuple) else v
    return out


def apply_dict(look: Look, data: dict) -> Look:
    names = {f.name for f in fields(Look)}
    upd = {k: (tuple(v) if isinstance(v, list) else v) for k, v in data.items() if k in names}
    return replace(look, **upd)


# Signature looks for the active roster (classic gear; original designs, no logos). Applied on top
# of the generated default and under any player edits from Create-a-Legend 3D.
_BLACK, _WHITE = (0.05, 0.05, 0.06), (0.94, 0.94, 0.95)
LEGEND_LOOKS: dict[str, dict] = {
    # Gear and tones follow the original 2D art (assets/<legend>_firepro.png).
    "hogan": dict(build="legend_hogan", skin=(0.78, 0.50, 0.33), hair=(0.95, 0.82, 0.48), hair_style="horseshoe",
                  facial_hair="horseshoe", attire="trunks", trunks=(0.98, 0.84, 0.12), trim=(0.98, 0.84, 0.12),
                  boots=(0.98, 0.84, 0.12), kneepads=(0.78, 0.07, 0.07), band=(0.80, 0.07, 0.07),
                  headwear="bandana", head_a=(0.82, 0.08, 0.07), head_b=(0.82, 0.08, 0.07)),
    "austin": dict(build="legend_austin", skin=(0.84, 0.62, 0.50), hair=(0.30, 0.20, 0.12), hair_style="bald",
                   facial_hair="goatee", attire="trunks", trunks=_BLACK, trim=_BLACK, boots=_BLACK,
                   kneepads=_BLACK, band=(0.93, 0.93, 0.91)),
    "rock": dict(build="legend_rock", skin=(0.60, 0.39, 0.27), hair=(0.05, 0.04, 0.04), hair_style="buzz",
                 facial_hair="stubble", attire="trunks", trunks=_BLACK, trim=(0.85, 0.85, 0.85), boots=_BLACK,
                 kneepads=_BLACK, band=_BLACK, elbow_pad=_BLACK, tattoo="tribal_l"),
    "flair": dict(build="legend_flair", skin=(0.86, 0.62, 0.48), hair=(0.95, 0.92, 0.78), hair_style="feathered",
                  facial_hair="none", attire="trunks", trunks=(0.72, 0.06, 0.08), trim=(0.72, 0.06, 0.08),
                  boots=(0.93, 0.93, 0.93), kneepads=(0.93, 0.93, 0.93), band=(0.93, 0.93, 0.91)),
    "hbk": dict(build="legend_hbk", skin=(0.80, 0.56, 0.42), hair=(0.62, 0.46, 0.24), hair_style="mane",
                facial_hair="stubble", attire="tights", trunks=(0.72, 0.07, 0.09), trim=(0.95, 0.95, 0.95),
                boots=(0.93, 0.93, 0.93), kneepads=(0.72, 0.07, 0.09), band=(0.93, 0.93, 0.91)),
    "bret": dict(build="legend_bret", skin=(0.82, 0.60, 0.46), hair=(0.06, 0.04, 0.04), hair_style="mane",
                 facial_hair="none", attire="singlet_tights", trunks=(0.95, 0.30, 0.62), trim=_BLACK,
                 boots=(0.95, 0.30, 0.62), kneepads=_BLACK, band=(0.93, 0.93, 0.91)),
    "macho": dict(build="legend_macho", skin=(0.76, 0.52, 0.36), hair=(0.18, 0.11, 0.06), hair_style="horseshoe",
                  facial_hair="beard", attire="trunks", trunks=(0.55, 0.12, 0.60), trim=(0.98, 0.84, 0.15),
                  boots=(0.98, 0.84, 0.15), kneepads=(0.55, 0.12, 0.60), band=(0.93, 0.93, 0.91),
                  headwear="bandana", head_a=(0.95, 0.30, 0.62), head_b=(0.98, 0.86, 0.15)),
    "warrior": dict(build="legend_warrior", skin=(0.80, 0.55, 0.38), hair=(0.30, 0.18, 0.08), hair_style="mane",
                    facial_hair="none", attire="trunks", trunks=(0.98, 0.86, 0.15), trim=(0.95, 0.30, 0.62),
                    boots=(0.95, 0.30, 0.62), kneepads=(0.98, 0.86, 0.15), band=(0.98, 0.50, 0.12),
                    armbands=(0.98, 0.50, 0.12),
                    face_paint="warrior", paint_a=(0.98, 0.86, 0.15), paint_b=(0.55, 0.12, 0.62)),
    "cena": dict(build="legend_cena", skin=(0.82, 0.60, 0.47), hair=(0.22, 0.15, 0.09), hair_style="buzz",
                 facial_hair="none", attire="trunks", trunks=(0.36, 0.50, 0.72), trim=(0.36, 0.50, 0.72),
                 boots=_WHITE, kneepads=(0.36, 0.50, 0.72), band=(0.30, 0.78, 0.30)),
    "andre": dict(build="legend_andre", skin=(0.80, 0.58, 0.45), hair=(0.08, 0.06, 0.05), hair_style="afro",
                  facial_hair="beard", attire="singlet", trunks=_BLACK, trim=_BLACK, boots=_BLACK,
                  kneepads=_BLACK, band=_BLACK),
}


def look_for_entry(entry: dict, overrides: dict | None = None) -> Look:
    look = default_look(entry)
    legend = LEGEND_LOOKS.get(str(entry.get("id")))
    if legend:
        look = apply_dict(look, legend)
        if look.build.startswith("legend_"):
            look = replace(look, scale=1.0)          # their own body is already at their height
        else:
            h_in = float(entry.get("height", 186)) / 2.54
            look = replace(look, scale=max(0.93, min(1.07, h_in / BUILD_HEIGHT_IN[look.build])))
    ov = (overrides if overrides is not None else load_overrides()).get(str(entry.get("id")))
    return apply_dict(look, ov) if ov else look


# --- editor field model -------------------------------------------------------------------------
# (field, label, kind, options) ; kind: "choice" over options, "palette" over colours, "range" (lo, hi, step)
EDITOR_FIELDS = (
    ("build", "BODY", "choice", WRESTLER_BUILDS),
    ("scale", "HEIGHT", "range", (0.90, 1.10, 0.01)),
    ("skin", "SKIN TONE", "palette", SKIN_TONES),
    ("hair_style", "HAIR", "choice", HAIR_STYLES),
    ("hair", "HAIR COLOUR", "palette", HAIR_COLOURS),
    ("facial_hair", "FACIAL HAIR", "choice", FACIAL_HAIR),
    ("attire", "ATTIRE", "choice", ATTIRES),
    ("trunks", "ATTIRE COLOUR", "palette", GEAR_COLOURS),
    ("trim", "TRIM COLOUR", "palette", GEAR_COLOURS),
    ("boots", "BOOTS", "palette", GEAR_COLOURS),
    ("kneepads", "KNEEPADS", "palette", GEAR_COLOURS),
    ("tape", "WRIST TAPE", "choice", (True, False)),
)


def step_field(look: Look, field: str, direction: int) -> Look:
    for name, _label, kind, opts in EDITOR_FIELDS:
        if name != field:
            continue
        cur = getattr(look, name)
        if kind == "range":
            lo, hi, st = opts
            return replace(look, **{name: round(max(lo, min(hi, cur + st * direction)), 3)})
        seq = list(opts)
        if kind == "palette":
            cur = _nearest(seq, cur)
        i = seq.index(cur) if cur in seq else 0
        return replace(look, **{name: seq[(i + direction) % len(seq)]})
    return look


def describe(look: Look, field: str) -> str:
    v = getattr(look, field)
    if field == "scale":
        h_in = BUILD_HEIGHT_IN.get(look.build, 75.0) * v
        return f"{int(h_in // 12)}' {int(round(h_in % 12))}\""
    if isinstance(v, bool):
        return "ON" if v else "OFF"
    if isinstance(v, tuple):
        return ""
    return str(v).upper().replace("_", " ")
