"""AAA-6: Unified 3D Creation Suite — Create-a-Wrestler (CAW), Create-a-Belt & Create-an-Arena.

Persists player-crafted 3D superstars (`custom_wrestlers.json`), championships
(`custom_titles.json`), and arenas (`custom_arenas.json`) and dynamically registers
custom wrestlers into the live roster, ratings, and Claude Booker alias table.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict, field
import json
from pathlib import Path
import re
from typing import Any


def _save_path(filename: str) -> Path:
    try:
        from app_paths import resolve_save_path
        return Path(resolve_save_path(filename))
    except Exception:
        return Path(__file__).resolve().parents[1] / filename


def _slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", str(name or "").strip().lower()).strip("_")
    return f"caw_{s[:20]}" if s else "caw_superstar"


@dataclass
class CAWProfile:
    """Player-created 3D superstar backed by any live 3D body rig with custom attire tint & moveset."""
    caw_id: str
    name: str
    nickname: str = "THE CUSTOM LEGEND"
    base_legend: str = "hogan"          # live 3D rig template (inherits skeleton/mesh, recolored via tint)
    alignment: str = "FACE"             # "FACE" | "HEEL"
    weight_class: str = "heavy"         # "cruiser" | "heavy" | "super_heavy"
    archetype: str = "powerhouse"       # powerhouse | technician | showstopper | brawler | giant | dirty_heel
    finisher: str = "EMPIRE SLAM"
    finisher_type: str = "impact"       # "impact" | "submission"
    attire_rgb: tuple[int, int, int] = (210, 40, 48)
    trim_rgb: tuple[int, int, int] = (226, 190, 30)     # WRC20.1: two-tone secondary trim/boots colour
    pyro_rgb: tuple[int, int, int] = (255, 204, 52)
    walk_style: str = "walk"            # "walk" | "strut" | "sprint"
    moveset_style: str = ""             # WRC20.1: custom archetype moveset override
    finisher_anim: str = ""             # WRC20.1: picked finisher animation from the 36-move library
    entrance_pose: str = ""             # WRC20.1: picked signature entrance pose
    entrance_theme: str = ""            # WRC20.1: picked entrance theme cluster stem
    # 7 attributes (55..99)
    strength: int = 86
    grappling: int = 84
    striking: int = 84
    speed: int = 82
    toughness: int = 86
    aerial: int = 76
    charisma: int = 88
    ratings: tuple = ()                 # WRC13.2: the editor's exact seven ratings (pwr spd tec tou sub stm cha)

    @property
    def ovr(self) -> int:
        vals = (self.strength, self.grappling, self.striking, self.speed, self.toughness, self.aerial, self.charisma)
        return max(60, min(99, int(round(sum(vals) / len(vals)))))

    def to_roster_entry(self) -> dict[str, Any]:
        base: dict[str, Any] = {}
        try:
            import roster as R
            src = R.ROSTER_BY_ID.get(self.base_legend) or R.ROSTER_BY_ID.get("hogan") or {}
            base = dict(src)
        except Exception:
            base = {}
        eff_style = self.moveset_style or self.archetype
        eff_fin = (self.finisher_anim or self.finisher).upper()
        base.update({
            "id": self.caw_id,
            "name": self.name.upper(),
            "nickname": self.nickname.upper(),
            "alignment": self.alignment.lower(),
            "weight_class": self.weight_class,
            "ai_style": eff_style,
            "moveset_style": self.moveset_style,
            "finisher": eff_fin,
            "finisher_anim": self.finisher_anim,
            "finisher_type": self.finisher_type,
            "power": round(0.85 + (self.strength - 70) / 100.0, 2),
            "speed": round(0.85 + (self.speed - 70) / 100.0, 2),
            "color": tuple(int(c) for c in self.attire_rgb[:3]),
            "accent": tuple(int(c) for c in self.trim_rgb[:3]),
            "is_caw": True,
            "base_legend": self.base_legend,
            "attire_rgb": list(self.attire_rgb),
            "trim_rgb": list(self.trim_rgb),
            "pyro_rgb": list(self.pyro_rgb),
            "walk_style": self.walk_style,
            "entrance_pose": self.entrance_pose,
            "entrance_theme": self.entrance_theme,
        })
        return base

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["attire_rgb"] = list(self.attire_rgb)
        d["trim_rgb"] = list(self.trim_rgb)
        d["pyro_rgb"] = list(self.pyro_rgb)
        d["ratings"] = list(self.ratings)
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "CAWProfile":
        att = tuple(int(x) for x in (d.get("attire_rgb") or (210, 40, 48))[:3])
        trm = tuple(int(x) for x in (d.get("trim_rgb") or (226, 190, 30))[:3])
        pyr = tuple(int(x) for x in (d.get("pyro_rgb") or (255, 204, 52))[:3])
        return cls(
            caw_id=str(d.get("caw_id") or _slugify(d.get("name", "caw"))),
            name=str(d.get("name", "CUSTOM STAR"))[:24],
            nickname=str(d.get("nickname", "THE CUSTOM LEGEND"))[:32],
            base_legend=str(d.get("base_legend", "hogan")),
            alignment=str(d.get("alignment", "FACE")).upper(),
            weight_class=str(d.get("weight_class", "heavy")),
            archetype=str(d.get("archetype", "powerhouse")),
            finisher=str(d.get("finisher", "EMPIRE SLAM"))[:24],
            finisher_type=str(d.get("finisher_type", "impact")),
            attire_rgb=att,
            trim_rgb=trm,
            pyro_rgb=pyr,
            walk_style=str(d.get("walk_style", "walk")),
            moveset_style=str(d.get("moveset_style", "")),
            finisher_anim=str(d.get("finisher_anim", "")),
            entrance_pose=str(d.get("entrance_pose", "")),
            entrance_theme=str(d.get("entrance_theme", "")),
            strength=int(d.get("strength", 86)),
            grappling=int(d.get("grappling", 84)),
            striking=int(d.get("striking", 84)),
            speed=int(d.get("speed", 82)),
            toughness=int(d.get("toughness", 86)),
            aerial=int(d.get("aerial", 76)),
            charisma=int(d.get("charisma", 88)),
            ratings=tuple(int(v) for v in (d.get("ratings") or ())[:7]),
        )


@dataclass
class CustomBelt:
    belt_id: str
    name: str
    division: str = "singles"     # "singles" | "tag"
    strap_rgb: tuple[int, int, int] = (20, 20, 24)
    plate_style: str = "gold"     # "gold" | "silver" | "platinum"

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["strap_rgb"] = list(self.strap_rgb)
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "CustomBelt":
        return cls(
            belt_id=str(d.get("belt_id", "custom_belt_1")),
            name=str(d.get("name", "CUSTOM CHAMPIONSHIP")).upper()[:32],
            division=str(d.get("division", "singles")),
            strap_rgb=tuple(int(x) for x in (d.get("strap_rgb") or (20, 20, 24))[:3]),
            plate_style=str(d.get("plate_style", "gold")),
        )


@dataclass
class CustomArena:
    arena_id: str
    name: str
    canvas_rgb: tuple[int, int, int] = (210, 220, 232)
    apron_rgb: tuple[int, int, int] = (24, 48, 128)
    rope_top_rgb: tuple[int, int, int] = (210, 32, 42)
    rope_mid_rgb: tuple[int, int, int] = (238, 240, 244)
    rope_bot_rgb: tuple[int, int, int] = (32, 86, 210)
    lighting_mood: str = "bright"   # "bright" | "attitude" | "ppv_gold" | "ecw_gritty"

    def to_dict(self) -> dict[str, Any]:
        return {
            "arena_id": self.arena_id,
            "name": self.name,
            "canvas_rgb": list(self.canvas_rgb),
            "apron_rgb": list(self.apron_rgb),
            "rope_top_rgb": list(self.rope_top_rgb),
            "rope_mid_rgb": list(self.rope_mid_rgb),
            "rope_bot_rgb": list(self.rope_bot_rgb),
            "lighting_mood": self.lighting_mood,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "CustomArena":
        return cls(
            arena_id=str(d.get("arena_id", "custom_arena_1")),
            name=str(d.get("name", "CUSTOM ARENA")).upper()[:28],
            canvas_rgb=tuple(int(x) for x in (d.get("canvas_rgb") or (210, 220, 232))[:3]),
            apron_rgb=tuple(int(x) for x in (d.get("apron_rgb") or (24, 48, 128))[:3]),
            rope_top_rgb=tuple(int(x) for x in (d.get("rope_top_rgb") or (210, 32, 42))[:3]),
            rope_mid_rgb=tuple(int(x) for x in (d.get("rope_mid_rgb") or (238, 240, 244))[:3]),
            rope_bot_rgb=tuple(int(x) for x in (d.get("rope_bot_rgb") or (32, 86, 210))[:3]),
            lighting_mood=str(d.get("lighting_mood", "bright")),
        )


class CreationSuiteStore:
    """Manages persistent CAWs, Custom Belts & Custom Arenas + live roster registration."""

    def __init__(self, root_dir: Path | None = None) -> None:
        self.wrestlers_path = (root_dir / "custom_wrestlers.json") if root_dir else _save_path("custom_wrestlers.json")
        self.belts_path = (root_dir / "custom_titles.json") if root_dir else _save_path("custom_titles.json")
        self.arenas_path = (root_dir / "custom_arenas.json") if root_dir else _save_path("custom_arenas.json")
        self.wrestlers: list[CAWProfile] = []
        self.belts: list[CustomBelt] = []
        self.arenas: list[CustomArena] = []
        self.load()

    def load(self) -> None:
        self.wrestlers = self._load_list(self.wrestlers_path, CAWProfile.from_dict)
        self.belts = self._load_list(self.belts_path, CustomBelt.from_dict)
        self.arenas = self._load_list(self.arenas_path, CustomArena.from_dict)

    @staticmethod
    def _load_list(path: Path, fn) -> list:
        try:
            if path.exists():
                raw = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    return [fn(x) for x in raw if isinstance(x, dict)]
        except Exception:
            pass
        return []

    def save(self) -> None:
        for path, items in (
            (self.wrestlers_path, self.wrestlers),
            (self.belts_path, self.belts),
            (self.arenas_path, self.arenas),
        ):
            try:
                path.write_text(json.dumps([x.to_dict() for x in items], indent=2), encoding="utf-8")
            except Exception:
                pass

    def add_wrestler(self, profile: CAWProfile) -> CAWProfile:
        self.wrestlers = [w for w in self.wrestlers if w.caw_id != profile.caw_id]
        self.wrestlers.append(profile)
        self.save()
        self.register_in_roster(profile)
        return profile

    def add_belt(self, belt: CustomBelt) -> CustomBelt:
        self.belts = [b for b in self.belts if b.belt_id != belt.belt_id]
        self.belts.append(belt)
        self.save()
        return belt

    def add_arena(self, arena_cfg: CustomArena) -> CustomArena:
        self.arenas = [a for a in self.arenas if a.arena_id != arena_cfg.arena_id]
        self.arenas.append(arena_cfg)
        self.save()
        return arena_cfg

    @staticmethod
    def register_in_roster(profile: CAWProfile) -> None:
        """Dynamically register a CAW into roster.ROSTER & ROSTER_BY_ID for live selection."""
        try:
            import roster as R
            ent = profile.to_roster_entry()
            if profile.caw_id not in R.ROSTER_BY_ID:
                R.ROSTER.append(ent)
            R.ROSTER_BY_ID[profile.caw_id] = ent
        except Exception:
            pass
