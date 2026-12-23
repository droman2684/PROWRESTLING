"""WRC13 One roster source, the roster editor's store, created wrestlers, import/export.

The game's roster is game_ids(): every legend with a live 3D rig (build/live, roster.three_d_ids) and
every created wrestler (custom_wrestlers.json, caw3d), who wears a legend's rig with their own attire.
Exhibition, Career, Federation, the Title Ladder and the booker all draw from it.

Edits to legends (name, nickname, alignment, finisher, attire colour, the seven ratings) are kept apart
from the shipped data in roster_overrides.json in the player's save folder, and applied on start-up.

Export writes one wrestler to <save folder>/exports/<id>.wrestler.json; import reads such a file back
(a created wrestler becomes a new created wrestler; a legend's file becomes that legend's edits).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Optional

RATING_KEYS = ("pwr", "spd", "tec", "tou", "sub", "stm", "cha")
RATING_LABELS = ("POWER", "SPEED", "TECHNIQUE", "TOUGHNESS", "SUBMISSION", "STAMINA", "CHARISMA")
EDIT_FIELDS = (
    "name", "nickname", "alignment", "finisher", "finisher_type", "attire_rgb", "trim_rgb",
    "moveset_style", "finisher_anim", "entrance_pose", "entrance_theme", "ratings",
)
MOVESET_STYLES: tuple[str, ...] = ("powerhouse", "technician", "showstopper", "brawler", "dirty_heel")
ENTRANCE_POSES: tuple[tuple[str, str], ...] = (
    ("cup_ear_flex", "ICON FLEX"),
    ("arms_wide", "ARMS WIDE"),
    ("arms_sky_roar", "WARRIOR ROAR"),
    ("finger_sky", "MACHO POINT"),
    ("deadman_raise", "DEADMAN RAISE"),
    ("showstopper_flex", "SHOWSTOPPER"),
    ("vader_time", "VADER TIME"),
    ("hands_hips_sneer", "COCKY SNEER"),
    ("arms_out_cocky", "MILLION DOLLAR"),
    ("five_count", "FIVE COUNT"),
    ("usa_salute", "HERO SALUTE"),
    ("lod_rush", "POWER RUSH"),
)
EXPORT_FORMAT = "empire-wrestler"
EXPORT_VERSION = 1


def finisher_library() -> list[tuple[str, str]]:
    """WRC20.1: Deduplicated [(FINISHER_NAME, finisher_type), ...] across all 36 live legends."""
    import roster
    seen: set[str] = set()
    out: list[tuple[str, str]] = []
    for rid in roster.three_d_ids():
        ent = roster.ROSTER_BY_ID.get(rid) or {}
        fn = str(ent.get("finisher", "")).upper().strip()
        if fn and fn not in seen:
            seen.add(fn)
            out.append((fn, str(ent.get("finisher_type", "impact"))))
    return out


def entrance_theme_choices() -> list[tuple[str, str]]:
    """WRC20.1: the 14 baked entrance themes as [(stem, display_label), ...], then (WRC34) the
    player's own songs in music/wrestlers."""
    import audio3d
    import my_media
    return ([(stem, stem.replace("theme_", "").replace("_", " ").upper()) for stem in audio3d.THEME_CLUSTERS]
            + [(my_media.FILE + p.name, p.stem.upper()) for p in my_media.songs()])
_ROOT = Path(__file__).resolve().parents[1]
_PATHS: dict[str, Path] = {}            # tests point these at a temp folder


def _env_dir():
    import os
    d = os.environ.get("FPSPW_ROSTER_DIR")      # gates and bots: keep the player's roster files untouched
    if d:
        Path(d).mkdir(parents=True, exist_ok=True)
        return Path(d)
    return None


def _save_path(name: str) -> Path:
    if name in _PATHS:
        return _PATHS[name]
    if _env_dir() is not None:
        return _env_dir() / name
    try:
        from app_paths import resolve_save_path
        return Path(resolve_save_path(name))
    except Exception:
        return _ROOT / name


def overrides_path() -> Path:
    return _save_path("roster_overrides.json")


def export_dir() -> Path:
    d = _save_path("exports")
    d.mkdir(parents=True, exist_ok=True)
    return d


# --- created wrestlers ----------------------------------------------------------------------------
_STORE = [None]


def store():
    from caw3d import CreationSuiteStore
    if _STORE[0] is None:
        root = _PATHS.get("caw_root") or _env_dir()
        _STORE[0] = CreationSuiteStore(root) if root else CreationSuiteStore()
    return _STORE[0]


def reset_cache() -> None:
    _STORE[0] = None
    _REGISTERED[0] = False


def created_ids() -> list[str]:
    return [w.caw_id for w in store().wrestlers]


_REGISTERED = [False]


def game_ids() -> list[str]:
    """THE roster: legends with a live rig, then created wrestlers (registered on first use)."""
    import roster
    if not _REGISTERED[0]:
        _REGISTERED[0] = True
        for p in store().wrestlers:
            register_created(p)
        apply_overrides()
    legends = roster.three_d_ids()
    have = set(legends)
    return legends + [i for i in created_ids() if i not in have]


def _ratings_from_profile(p) -> tuple[int, ...]:
    if len(getattr(p, "ratings", ()) or ()) == 7:
        return tuple(int(v) for v in p.ratings)
    return (int(p.strength), int(p.speed), int(p.grappling), int(p.toughness),
            int(round((p.grappling + p.striking) / 2)), int(round((p.speed + p.toughness) / 2)), int(p.charisma))


def _profile_set_ratings(p, vals) -> None:
    vals = tuple(max(40, min(99, int(v))) for v in vals)
    pwr, spd, tec, tou, sub, stm, cha = vals
    p.ratings = vals                                   # exact; the 7 CAW attributes follow for Career / sim
    p.strength, p.speed, p.grappling, p.toughness, p.charisma = pwr, spd, tec, tou, cha
    p.striking = max(55, min(99, 2 * sub - tec))


def register_created(p) -> None:
    """Put a created wrestler in the roster, the ratings and the live-rig table."""
    import ratings
    store().register_in_roster(p)
    ratings._PRESETS[p.caw_id] = _ratings_from_profile(p)
    ratings._CACHE.pop(p.caw_id, None)
    try:
        from render3d import sim_bridge as SB
        SB.register_live_alias(p.caw_id, p.base_legend)
    except Exception:
        pass
    try:
        import prototype
        prototype.allow_legends([p.caw_id])
    except Exception:
        pass


def register_all() -> list[str]:
    """Start-up: created wrestlers into the roster, then every edit on top."""
    for p in store().wrestlers:
        register_created(p)
    apply_overrides()
    return game_ids()


def _unique_id(name: str) -> str:
    import roster
    base = "caw_" + (re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:18] or "superstar")
    taken = set(roster.ROSTER_BY_ID) | set(created_ids())
    cid, n = base, 2
    while cid in taken:
        cid, n = f"{base}_{n}", n + 1
    return cid


def create_wrestler(name: str, base_legend: str, **fields) -> str:
    """A new created wrestler on base_legend's rig; returns the id."""
    import roster
    from caw3d import CAWProfile
    base = roster.ROSTER_BY_ID.get(base_legend, {})
    p = CAWProfile(caw_id=_unique_id(name), name=str(name).upper()[:24], base_legend=base_legend,
                   weight_class=str(base.get("weight_class", "heavy")),
                   archetype=str(base.get("ai_style", "powerhouse")),
                   finisher=str(base.get("finisher", "EMPIRE SLAM")).upper()[:24],
                   finisher_type=str(base.get("finisher_type", "impact")))
    for k, v in fields.items():
        if k == "ratings":
            _profile_set_ratings(p, v)
        elif hasattr(p, k):
            setattr(p, k, tuple(v) if k.endswith("_rgb") else v)
    store().add_wrestler(p)
    register_created(p)
    return p.caw_id


def delete_wrestler(cid: str) -> bool:
    import roster
    s = store()
    if cid not in created_ids():
        return False
    s.wrestlers = [w for w in s.wrestlers if w.caw_id != cid]
    s.save()
    roster.ROSTER_BY_ID.pop(cid, None)
    roster.ROSTER[:] = [r for r in roster.ROSTER if r.get("id") != cid]
    return True


def profile(cid: str):
    return next((w for w in store().wrestlers if w.caw_id == cid), None)


# --- legend edits (overrides) ---------------------------------------------------------------------
_ORIGINAL: dict[str, dict] = {}      # shipped values, so an edit can be undone without a restart


def load_overrides() -> dict[str, dict]:
    try:
        raw = json.loads(overrides_path().read_text(encoding="utf-8"))
        return {str(k): dict(v) for k, v in raw.items() if isinstance(v, dict)} if isinstance(raw, dict) else {}
    except Exception:
        return {}


def _save_overrides(ov: dict) -> None:
    overrides_path().write_text(json.dumps(ov, indent=1), encoding="utf-8")


def _apply_one(lid: str, ov: dict) -> None:
    import roster
    import ratings
    ent = roster.ROSTER_BY_ID.get(lid)
    if ent is None:
        return
    if lid not in _ORIGINAL:
        _ORIGINAL[lid] = {
            "entry": {k: ent.get(k) for k in (
                "name", "nickname", "alignment", "finisher", "finisher_type", "color", "ai_style",
                "moveset_style", "finisher_anim", "entrance_pose", "entrance_theme",
            )},
            "ratings": ratings._PRESETS.get(lid),
        }
    for k in ("name", "nickname", "finisher"):
        if ov.get(k):
            ent[k] = str(ov[k]).upper()
    if ov.get("alignment") in ("face", "heel"):
        ent["alignment"] = ov["alignment"]
    if ov.get("finisher_type") in ("impact", "submission"):
        ent["finisher_type"] = ov["finisher_type"]
    if isinstance(ov.get("attire_rgb"), (list, tuple)) and len(ov["attire_rgb"]) >= 3:
        ent["attire_rgb"] = [int(c) for c in ov["attire_rgb"][:3]]
    if isinstance(ov.get("trim_rgb"), (list, tuple)) and len(ov["trim_rgb"]) >= 3:
        ent["trim_rgb"] = [int(c) for c in ov["trim_rgb"][:3]]
    if ov.get("moveset_style") in MOVESET_STYLES:
        ent["moveset_style"] = str(ov["moveset_style"])
        ent["ai_style"] = str(ov["moveset_style"])
    if ov.get("finisher_anim"):
        ent["finisher_anim"] = str(ov["finisher_anim"]).upper()
        ent["finisher"] = str(ov["finisher_anim"]).upper()
    if ov.get("entrance_pose"):
        ent["entrance_pose"] = str(ov["entrance_pose"])
    if ov.get("entrance_theme"):
        ent["entrance_theme"] = str(ov["entrance_theme"])
    if isinstance(ov.get("ratings"), (list, tuple)) and len(ov["ratings"]) == 7:
        ratings._PRESETS[lid] = tuple(max(40, min(99, int(v))) for v in ov["ratings"])
        ratings._CACHE.pop(lid, None)


def apply_overrides() -> None:
    for lid, ov in load_overrides().items():
        _apply_one(lid, ov)


def current(lid: str) -> dict[str, Any]:
    """What the editor shows for a wrestler: the fields it can change."""
    import roster
    import ratings
    import audio3d
    from render3d import entrance3d
    ent = roster.ROSTER_BY_ID.get(lid, {})
    r = ratings.get_ratings(lid)
    p = profile(lid)
    rgb = list(p.attire_rgb) if p is not None else list(ent.get("attire_rgb") or ent.get("color") or (200, 40, 48))
    trm = list(p.trim_rgb) if p is not None else list(ent.get("trim_rgb") or ent.get("accent") or (226, 190, 30))
    from movesets import wrestler_archetype
    m_style = (p.moveset_style if p is not None and p.moveset_style else
               str(ent.get("moveset_style") or wrestler_archetype(lid, str(ent.get("ai_style", "")))))
    f_anim = (p.finisher_anim if p is not None and p.finisher_anim else
              str(ent.get("finisher_anim") or ent.get("finisher", "")).upper())
    e_pose = (p.entrance_pose if p is not None and p.entrance_pose else
              str(ent.get("entrance_pose") or entrance3d.get_profile(p.base_legend if p is not None else lid).pose_style))
    e_theme = audio3d.theme_for(lid, m_style)         # what really plays, his own song included (WRC34)
    return {
        "id": lid,
        "name": str(ent.get("name", lid)).upper(),
        "nickname": str(ent.get("nickname", "")).upper(),
        "alignment": str(ent.get("alignment", "face")).lower(),
        "finisher": str(ent.get("finisher", "")).upper(),
        "finisher_type": str(ent.get("finisher_type", "impact")),
        "attire_rgb": [int(c) for c in rgb[:3]],
        "trim_rgb": [int(c) for c in trm[:3]],
        "moveset_style": m_style,
        "finisher_anim": f_anim,
        "entrance_pose": e_pose,
        "entrance_theme": e_theme,
        "ratings": [int(getattr(r, k)) for k in RATING_KEYS],
        "created": p is not None,
        "base_legend": p.base_legend if p is not None else lid,
    }


def edit(lid: str, field: str, value) -> None:
    """Change one field of a wrestler and save it (created wrestlers: their profile; legends: an edit)."""
    if field not in EDIT_FIELDS:
        raise KeyError(field)
    p = profile(lid)
    if p is not None:
        if field == "ratings":
            _profile_set_ratings(p, value)
        elif field == "alignment":
            p.alignment = str(value).upper()
        elif field in ("attire_rgb", "trim_rgb"):
            setattr(p, field, tuple(int(c) for c in value[:3]))
        elif field == "moveset_style":
            p.moveset_style = str(value).lower()
            p.archetype = str(value).lower()
        elif field == "finisher_anim":
            fn = str(value).upper()
            p.finisher_anim = fn
            p.finisher = fn
            for name_, ftype_ in finisher_library():
                if name_ == fn:
                    p.finisher_type = ftype_
                    break
        elif field in ("entrance_pose", "entrance_theme", "finisher_type"):
            setattr(p, field, str(value))
        else:
            setattr(p, field, str(value).upper())
        store().save()
        register_created(p)
        return
    ov = load_overrides()
    o = ov.setdefault(lid, {})
    o[field] = list(value) if isinstance(value, (list, tuple)) else value
    if field == "finisher_anim":
        fn = str(value).upper()
        o["finisher_anim"] = fn
        o["finisher"] = fn
        for name_, ftype_ in finisher_library():
            if name_ == fn:
                o["finisher_type"] = ftype_
                break
    _save_overrides(ov)
    _apply_one(lid, o)


def reset_legend(lid: str) -> None:
    import roster
    import ratings
    ov = load_overrides()
    ov.pop(lid, None)
    _save_overrides(ov)
    orig = _ORIGINAL.pop(lid, None)
    ent = roster.ROSTER_BY_ID.get(lid)
    if orig and ent is not None:
        for k, v in orig["entry"].items():
            if v is None:
                ent.pop(k, None)
            else:
                ent[k] = v
        ent.pop("attire_rgb", None)
        ent.pop("trim_rgb", None)
        if orig["ratings"] is None:
            ratings._PRESETS.pop(lid, None)
        else:
            ratings._PRESETS[lid] = orig["ratings"]
        ratings._CACHE.pop(lid, None)


# --- import / export ------------------------------------------------------------------------------
def export_wrestler(lid: str, folder: Optional[Path] = None) -> Path:
    folder = Path(folder) if folder else export_dir()
    folder.mkdir(parents=True, exist_ok=True)
    p = profile(lid)
    if p is not None:
        body = {"kind": "created", "profile": p.to_dict()}
    else:
        body = {"kind": "legend", "id": lid, "edits": load_overrides().get(lid, {}), "shown": current(lid)}
    doc = {"format": EXPORT_FORMAT, "version": EXPORT_VERSION, **body}
    out = folder / f"{lid}.wrestler.json"
    out.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    return out


def import_wrestler(path: Path) -> str:
    """Read an exported wrestler. Returns the id it became; raises ValueError on a bad file."""
    import roster
    from caw3d import CAWProfile
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception as e:
        raise ValueError(f"not a wrestler file: {e}") from e
    if not isinstance(doc, dict) or doc.get("format") != EXPORT_FORMAT:
        raise ValueError("not a wrestler file")
    if int(doc.get("version", 0)) > EXPORT_VERSION:
        raise ValueError("made by a newer game")
    if doc.get("kind") == "created":
        p = CAWProfile.from_dict(doc.get("profile") or {})
        if p.base_legend not in roster.three_d_ids():
            raise ValueError(f"needs the {p.base_legend} rig, which this game does not have")
        p.caw_id = _unique_id(p.name)
        store().add_wrestler(p)
        register_created(p)
        return p.caw_id
    if doc.get("kind") == "legend":
        lid = str(doc.get("id", ""))
        if lid not in roster.ROSTER_BY_ID:
            raise ValueError(f"unknown legend {lid}")
        ov = load_overrides()
        ov[lid] = {k: v for k, v in (doc.get("edits") or {}).items() if k in EDIT_FIELDS}
        _save_overrides(ov)
        _apply_one(lid, ov[lid])
        return lid
    raise ValueError("unknown wrestler kind")


def exported_files() -> list[Path]:
    return sorted(export_dir().glob("*.wrestler.json"))
