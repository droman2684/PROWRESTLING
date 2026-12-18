"""Live 3D Ring Entrances for Exhibition & WWF Title Ladder (10.0 seconds per wrestler).

Choreographs each wrestler from the backstage entrance archway down the carpeted aisle,
up the steel ring steps, through the ropes into the ring, into a legend-specific signature
pose, and finally to their starting corner—driven by real stride-matched LiveRig animation,
dynamic broadcast camera work, alignment-matched crowd audio, and an optional theme_hook slot.
"""
from __future__ import annotations

import math
import os
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np

from render3d import alive, arena, camera as CAM, poses as P, ring_spec as RS
from render3d.live_rig import get_live_rig


ENTRANCE_DURATION_S: float = 10.0
RING_CUT_TIME_S: float = 5.60
HANDOFF_DURATION_S: float = 0.65


@dataclass(frozen=True)
class EntranceProfile:
    legend_id: str
    walk_style: str          # "walk" | "sprint" | "strut"
    alignment: str           # "face" | "heel"
    pose_style: str          # signature in-ring entrance pose
    accent_rgb: Tuple[int, int, int]
    billed_weight: str
    billed_from: str
    rope_entry_style: str = "between_top_mid"   # "between_top_mid" | "between_mid_bot" | "under_bot"


ENTRANCE_PROFILES: Dict[str, EntranceProfile] = {
    "hogan": EntranceProfile(
        "hogan", "walk", "face", "cup_ear_flex", (245, 198, 36), "302 LBS", "VENICE BEACH, CA",
    ),
    "bret": EntranceProfile(
        "bret", "walk", "face", "arms_wide", (234, 72, 162), "235 LBS", "CALGARY, ALBERTA",
    ),
    "owen": EntranceProfile(
        "owen", "strut", "heel", "hands_hips_sneer", (224, 62, 148), "227 LBS", "CALGARY, ALBERTA",
    ),
    "perfect": EntranceProfile(
        "perfect", "strut", "heel", "arms_wide", (244, 212, 42), "257 LBS", "MINNEAPOLIS, MN",
    ),
    "warrior": EntranceProfile(
        "warrior", "sprint", "face", "arms_sky_roar", (244, 92, 54), "280 LBS", "PARTS UNKNOWN",
    ),
    "dibiase": EntranceProfile(
        "dibiase", "strut", "heel", "arms_out_cocky", (228, 184, 48), "260 LBS", "PALM BEACH, FL",
    ),
    "hbk": EntranceProfile(
        "hbk", "strut", "face", "showstopper_flex", (228, 44, 62), "225 LBS", "SAN ANTONIO, TX",
    ),
    "jannetty": EntranceProfile(
        "jannetty", "sprint", "face", "showstopper_flex", (56, 214, 244), "222 LBS", "COLUMBUS, GA",
    ),
    "macho": EntranceProfile(
        "macho", "walk", "face", "finger_sky", (246, 178, 38), "237 LBS", "SARASOTA, FL",
    ),
    "undertaker": EntranceProfile(
        "undertaker", "walk", "face", "deadman_raise", (158, 92, 232), "309 LBS", "DEATH VALLEY",
    ),
    "bossman": EntranceProfile(
        "bossman", "strut", "face", "arms_out_cocky", (72, 148, 232), "330 LBS", "COBB COUNTY, GA",
    ),
    "vader": EntranceProfile(
        "vader", "walk", "heel", "vader_time", (228, 38, 44), "450 LBS", "ROCKY MOUNTAINS",
    ),
    "bundy": EntranceProfile(
        "bundy", "walk", "heel", "five_count", (184, 192, 210), "458 LBS", "ATLANTIC CITY, NJ",
    ),
    "honky": EntranceProfile(
        "honky", "strut", "heel", "honky_strum", (236, 68, 128), "247 LBS", "MEMPHIS, TN",
    ),
    "bambam": EntranceProfile(
        "bambam", "walk", "heel", "arms_sky_roar", (244, 108, 32), "390 LBS", "ASBURY PARK, NJ",
    ),
    "duggan": EntranceProfile(
        "duggan", "walk", "face", "usa_salute", (42, 108, 224), "280 LBS", "GLENS FALLS, NY",
    ),
    "tito": EntranceProfile(
        "tito", "strut", "face", "arriba_cheer", (214, 38, 52), "243 LBS", "TOCULA, MEXICO",
    ),
    "hawk": EntranceProfile(
        "hawk", "run", "face", "lod_rush", (224, 34, 48), "275 LBS", "CHICAGO, IL",
    ),
    "animal": EntranceProfile(
        "animal", "run", "face", "lod_rush", (206, 28, 38), "285 LBS", "CHICAGO, IL",
    ),
    "ax": EntranceProfile(
        "ax", "walk", "heel", "lod_rush", (196, 198, 210), "295 LBS", "PARTS UNKNOWN",
    ),
    "smash": EntranceProfile(
        "smash", "walk", "heel", "lod_rush", (176, 180, 194), "285 LBS", "PARTS UNKNOWN",
    ),
    "brutus": EntranceProfile(
        "brutus", "strut", "face", "barber_snip", (244, 72, 168), "257 LBS", "SAN FRANCISCO, CA",
    ),
    "rude": EntranceProfile(
        "rude", "strut", "heel", "showstopper_flex", (218, 66, 212), "252 LBS", "ROBBINSDALE, MN",
    ),
    "mountie": EntranceProfile(
        "mountie", "strut", "heel", "hands_hips_sneer", (214, 34, 40), "242 LBS", "QUEBEC, CANADA",
    ),
    "razor": EntranceProfile(
        "razor", "strut", "heel", "hands_hips_sneer", (162, 76, 232), "287 LBS", "MIAMI, FL",
    ),
    "danroman": EntranceProfile(
        "danroman", "walk", "face", "cup_ear_flex", (200, 200, 210), "265 LBS", "PARTS UNKNOWN",
    ),
    "anvil": EntranceProfile(
        "anvil", "walk", "face", "warrior_shake", (232, 62, 152), "281 LBS", "CALGARY, ALBERTA",
    ),
    "irs": EntranceProfile(
        "irs", "strut", "heel", "arms_out_cocky", (220, 224, 232), "244 LBS", "WASHINGTON, D.C.",
    ),
    "yokozuna": EntranceProfile(
        "yokozuna", "walk", "heel", "five_count", (214, 34, 46), "589 LBS", "LAND OF THE RISING SUN",
    ),
    "nash": EntranceProfile(
        "nash", "strut", "heel", "arms_out_cocky", (228, 232, 240), "328 LBS", "DETROIT, MI",
    ),
    "hall": EntranceProfile(
        "hall", "strut", "heel", "hands_hips_sneer", (228, 232, 240), "287 LBS", "MIAMI, FL",
    ),
    "sting": EntranceProfile(
        "sting", "walk", "face", "deadman_raise", (236, 238, 244), "250 LBS", "VENICE BEACH, CA",
    ),
    "flair": EntranceProfile(
        "flair", "strut", "heel", "arms_wide", (218, 44, 54), "243 LBS", "CHARLOTTE, NC",
    ),
    "luger": EntranceProfile(
        "luger", "strut", "face", "showstopper_flex", (52, 128, 232), "270 LBS", "ATLANTA, GA",
    ),
    "goldust": EntranceProfile(
        "goldust", "strut", "heel", "arms_wide", (226, 188, 52), "254 LBS", "HOLLYWOOD, CA",
    ),
    "sid": EntranceProfile(
        "sid", "walk", "heel", "vader_time", (210, 42, 48), "317 LBS", "WEST MEMPHIS, AR",
    ),
    "tatanka": EntranceProfile(
        "tatanka", "sprint", "face", "arriba_cheer", (196, 46, 62), "251 LBS", "PEMBROKE, NC",
    ),
    "hollywood_hogan": EntranceProfile(
        "hollywood_hogan", "strut", "heel", "cup_ear_flex", (232, 236, 244), "302 LBS", "HOLLYWOOD, CA",
    ),
    "diesel": EntranceProfile(
        "diesel", "walk", "face", "arms_out_cocky", (214, 42, 54), "328 LBS", "DETROIT, MI",
    ),
    "earthquake": EntranceProfile(
        "earthquake", "walk", "heel", "five_count", (48, 114, 224), "468 LBS", "VANCOUVER, BC",
    ),
    "bulldog": EntranceProfile(
        "bulldog", "walk", "face", "arms_sky_roar", (46, 98, 214), "260 LBS", "MANCHESTER, ENGLAND",
    ),
    "slaughter": EntranceProfile(
        "slaughter", "walk", "face", "usa_salute", (78, 128, 62), "310 LBS", "PARRIS ISLAND, SC",
    ),
    "jake": EntranceProfile(
        "jake", "walk", "heel", "arms_wide", (152, 74, 206), "249 LBS", "STONE MOUNTAIN, GA",
    ),
    "andre": EntranceProfile(
        "andre", "walk", "face", "arms_sky_roar", (182, 192, 212), "520 LBS", "GRENOBLE, FRANCE",
    ),
}


def get_profile(legend_id: str) -> EntranceProfile:
    lid = str(legend_id or "hogan").lower()
    base = ENTRANCE_PROFILES.get(lid)
    try:
        import roster
        ent = roster.ROSTER_BY_ID.get(lid) or {}
    except Exception:
        ent = {}
    if base is None:
        base_id = str(ent.get("base_legend", "")).lower()
        base = ENTRANCE_PROFILES.get(base_id) or EntranceProfile(
            lid, "walk", "face", "arms_wide", (245, 198, 36), "245 LBS", "THE ARENA"
        )
    # WRC20.1: Honor custom CAW / edited-legend entrance pose, walk style, alignment & accent color
    pose_ov = str(ent.get("entrance_pose") or "").strip()
    walk_ov = str(ent.get("walk_style") or "").strip()
    align_ov = str(ent.get("alignment") or "").strip().lower()
    accent_ov = ent.get("attire_rgb") or ent.get("accent")
    if pose_ov or walk_ov or (align_ov in ("face", "heel") and align_ov != base.alignment) or ent.get("is_caw"):
        rgb = tuple(int(c) for c in accent_ov[:3]) if isinstance(accent_ov, (list, tuple)) and len(accent_ov) >= 3 else base.accent_rgb
        return EntranceProfile(
            lid,
            walk_ov or base.walk_style,
            align_ov if align_ov in ("face", "heel") else base.alignment,
            pose_ov or base.pose_style,
            rgb,
            base.billed_weight,
            base.billed_from,
            base.rope_entry_style,
        )
    return base


def _smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, float(t)))
    return t * t * (3.0 - 2.0 * t)


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _wrap_rad(a: float) -> float:
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def _lerp_angle(a: float, b: float, t: float) -> float:
    return a + _wrap_rad(b - a) * t


def _signature_pose_joints(style: str, t_local: float) -> dict:
    """Return figure-space joint pose for each legend's signature in-ring entrance pose.
    All arm pitches stay comfortably below shoulder level (<= 42 deg) so Image-to-3D
    shoulder and torso vertices never pinch or collapse overhead.
    Note: poses.pose arms tuple is (shoulder_pitch, abduction, elbow_bend[, inward])."""
    sway = math.sin(t_local * 3.8)
    pulse = 0.5 + 0.5 * math.sin(t_local * 6.0)
    if style == "cup_ear_flex":
        # Hogan: intense staredown & compact chest-level fist readiness (no overhead raise)
        return P.pose(
            lean=-3.0, twist=8.0 * sway,
            legs=((10, 14), (10, 14)),
            arms=((24.0 + 4.0 * pulse, 20.0, 44.0, 0.25),
                  (28.0 + 4.0 * pulse, 20.0, 48.0, 0.25)),
            stance_w=10.0, head_pitch=-4.0,
        )
    if style == "arms_sky_roar":
        # Ultimate Warrior: explosive low-stance powerhouse intensity & clenched-fist shake
        shk = 8.0 * math.sin(t_local * 18.0)
        return P.pose(
            lean=6.0, twist=shk * 0.45,
            legs=((18, 24), (18, 24)),
            arms=((32.0 + shk * 0.35, 24.0, 68.0, 0.35),
                  (32.0 - shk * 0.35, 24.0, 68.0, 0.35)),
            stance_w=11.0, head_pitch=-8.0,
        )
    if style == "finger_sky":
        # Macho Man: swagger pivot & intense ring staredown
        return P.pose(
            lean=-3.0, twist=12.0 * sway,
            legs=((10, 14), (12, 16)),
            arms=((26.0, 22.0, 46.0, 0.25), (36.0, 20.0, 56.0, 0.25)),
            stance_w=9.8, head_pitch=-6.0,
        )
    if style == "showstopper_flex":
        # Shawn Michaels: Showstopper hip swagger & chest-level poised guard
        return P.pose(
            lean=-5.0, twist=10.0 * sway,
            legs=((14, 22), (10, 16)),
            arms=((26.0 + 5.0 * pulse, 24.0, 62.0, 0.30),
                  (26.0 + 5.0 * pulse, 24.0, 62.0, 0.30)),
            stance_w=10.0, head_pitch=-6.0,
        )
    if style == "arms_out_cocky":
        # Ted DiBiase: arrogant chest-puff swagger laugh/taunt
        return P.pose(
            lean=-5.0, twist=10.0 * sway,
            legs=((6, 8), (6, 8)),
            arms=((22.0, 26.0, 36.0, 0.15), (22.0, 26.0, 36.0, 0.15)),
            stance_w=9.2, head_pitch=-8.0,
        )
    if style == "hands_hips_sneer":
        # Owen Hart: arrogant hands-on-hips / cocky nod
        return P.pose(
            lean=-3.0, twist=8.0 * sway,
            legs=((6, 8), (6, 8)),
            arms=((14.0, 26.0, 78.0, 0.38), (14.0, 26.0, 78.0, 0.38)),
            stance_w=9.0, head_pitch=-6.0,
        )
    if style == "deadman_raise":
        # The Undertaker: slow ominous chin lift from bowed stare with broad low-coat posture
        rise = _smoothstep(min(1.0, t_local / 1.45))
        return P.pose(
            lean=-3.0 * rise, twist=3.0 * sway,
            legs=((6, 8), (6, 8)),
            arms=((16.0 + 10.0 * rise, 18.0 + 6.0 * rise, 26.0, 0.15),
                  (16.0 + 10.0 * rise, 18.0 + 6.0 * rise, 26.0, 0.15)),
            stance_w=10.0, head_pitch=14.0 * (1.0 - rise) - 10.0 * rise,
        )
    if style == "vader_time":
        # Big Van Vader: menacing heavy clenched-fist glare at chest/waist level
        return P.pose(
            lean=5.0, twist=6.0 * sway,
            legs=((12, 18), (12, 18)),
            arms=((36.0 + 4.0 * pulse, 22.0, 74.0, 0.40),
                  (36.0 + 4.0 * pulse, 22.0, 74.0, 0.40)),
            stance_w=12.5, head_pitch=-6.0,
        )
    if style == "five_count":
        # King Kong Bundy: towering arrogant glare, left near hip & right clenched in front
        return P.pose(
            lean=-3.0, twist=6.0 * sway,
            legs=((6, 8), (6, 8)),
            arms=((16.0, 24.0, 72.0, 0.35), (34.0 + 4.0 * pulse, 18.0, 54.0, 0.30)),
            stance_w=12.0, head_pitch=-6.0,
        )
    if style == "honky_strum":
        # Honky Tonk Man: cocky Memphis Elvis swivel + low waist-level air-guitar strum!
        strum = 14.0 * math.sin(t_local * 9.5)
        return P.pose(
            lean=-4.0, twist=16.0 * sway,
            legs=((14, 22), (8, 12)),
            arms=((28.0, 20.0, 58.0, 0.25),
                  (24.0 + strum * 0.25, 16.0, 78.0 + strum * 0.5, 0.42)),
            stance_w=10.0, head_pitch=-6.0,
        )
    if style == "usa_salute":
        # Hacksaw Jim Duggan: compact fist-pump & battle nod below chest height
        pump = 10.0 * math.sin(t_local * 7.5)
        return P.pose(
            lean=-4.0, twist=9.0 * sway,
            legs=((10, 14), (10, 14)),
            arms=((20.0, 22.0, 44.0, 0.20),
                  (32.0 + pump * 0.35, 20.0, 62.0, 0.30)),
            stance_w=11.0, head_pitch=-6.0,
        )
    if style == "arriba_cheer":
        # Tito Santana: fiery matador chest-level rally nod & fist rhythm
        pump = 10.0 * math.sin(t_local * 8.0)
        return P.pose(
            lean=-3.0, twist=12.0 * sway,
            legs=((10, 14), (8, 12)),
            arms=((30.0 + pump * 0.35, 22.0, 58.0, 0.28),
                  (30.0 - pump * 0.35, 22.0, 58.0, 0.28)),
            stance_w=9.8, head_pitch=-6.0,
        )
    if style == "lod_rush":
        # Legion of Doom: intimidating low powerhouse crouch & clenched growl
        shk = 7.0 * math.sin(t_local * 14.0)
        return P.pose(
            lean=5.0, twist=shk * 0.5,
            legs=((16, 22), (16, 22)),
            arms=((32.0 + 5.0 * pulse, 26.0, 70.0, 0.30),
                  (32.0 + 5.0 * pulse, 26.0, 70.0, 0.30)),
            stance_w=12.0, head_pitch=-8.0,
        )
    if style == "barber_snip":
        # Brutus "The Barber" Beefcake: strutting swagger & chest-level alternating shears
        snip = 12.0 * math.sin(t_local * 11.0)
        return P.pose(
            lean=-3.0, twist=12.0 * sway,
            legs=((12, 18), (8, 12)),
            arms=((30.0 + snip * 0.35, 22.0, 62.0, 0.30),
                  (30.0 - snip * 0.35, 22.0, 62.0, 0.30)),
            stance_w=10.0, head_pitch=-6.0,
        )
    # Default ("arms_wide" — Bret Hart / Mr. Perfect): calm focused champion staredown
    return P.pose(
        lean=-2.0, twist=6.0 * sway,
        legs=((10, 14), (10, 14)),
        arms=((24.0 + 4.0 * pulse, 22.0, 46.0, 0.22),
              (24.0 + 4.0 * pulse, 22.0, 46.0, 0.22)),
        stance_w=9.6, head_pitch=-5.0,
    )


def _lerp_joints(a: dict, b: dict, k: float) -> dict:
    k = max(0.0, min(1.0, float(k)))
    return {n: [a[n][c] * (1.0 - k) + b[n][c] * k for c in range(3)] for n in a if n in b}


@dataclass
class EntranceActorSlot:
    legend_id: str
    name: str
    nickname: str
    control_tag: str              # "P1" | "CPU"
    profile: EntranceProfile
    corner_foot: Tuple[float, float, float]
    corner_facing: float
    is_champion: bool = False
    entered: bool = False
    dist_traveled: float = 0.0
    last_xy: Optional[Tuple[float, float]] = None
    # Optional Tag Team partner who walks down the ramp & poses side-by-side!
    partner: Optional["EntranceActorSlot"] = None
    lane_y: float = 0.0
    title_ribbon: str = ""


class EntranceDirector:
    """Deterministic 60 Hz 3D ring entrance choreographer (10 s per entrant/team + 0.65 s handoff)."""

    def __init__(
        self,
        sim,
        *,
        is_title_match: bool = False,
        champ_id: Optional[str] = None,
        zoom_preset: str = "WIDE",
        theme_hook: Optional[Callable[[str], None]] = None,
        custom_teams: Optional[dict[frozenset[str], tuple[str, str]]] = None,
        rivalry_banner: Optional[Tuple[str, int]] = None,
        title_ribbon: Optional[str] = None,
    ) -> None:
        from render3d import sim_bridge as SB

        self.sim = sim
        self.is_title_match = bool(is_title_match)
        self.rivalry_banner: Optional[Tuple[str, int]] = rivalry_banner
        self.theme_hook = theme_hook
        self.target_half_h = float(dict(CAM.ZOOM_PRESETS).get(str(zoom_preset).upper(), 148.0))
        self.done: bool = False
        self.bell_rung: bool = False
        self.excite: float = 0.68 if (rivalry_banner and rivalry_banner[1] >= 70) else 0.55

        is_tag = str(getattr(sim, "match_mode", "")) == "TAG TEAM" and len(sim.wrestlers) >= 4
        all_ws = list(sim.wrestlers[:4]) if is_tag else [w for w in sim.wrestlers if getattr(w, "role", "active") == "active"][:2]
        if len(all_ws) < 2:
            self.done = True
            self.slots: List[EntranceActorSlot] = []
            return

        # Pre-warm all live rigs immediately in 3D mode (Pure 2D uses baked fighter atlases!)
        if os.environ.get("FPSPW_PURE_2D") != "1":
            for w in all_ws:
                get_live_rig(str(w.roster_id))

        # Order: challenger / CPU enters first, P1 (or defending champion) enters second!
        import roster as _roster

        def _mk_slot(w, idx: int, lane_y: float = 0.0) -> EntranceActorSlot:
            lid = str(w.roster_id)
            prof = get_profile(lid)
            entry = _roster.ROSTER_BY_ID.get(lid, {})
            x3, y3, _ = SB.to_inches(w.x, w.y, 0.0)
            f3 = SB.to_3d_facing(float(getattr(w, "facing_angle", 0.0 if idx == 0 else math.pi)))
            tag = w.control if w.control in ("P1", "P2") else "CPU"
            nick = str(getattr(w, "nickname", "") or entry.get("nickname", "") or entry.get("style", "") or "").upper()
            return EntranceActorSlot(
                legend_id=lid,
                name=str(getattr(w, "name", lid)).upper(),
                nickname=nick,
                control_tag=tag,
                profile=prof,
                corner_foot=(x3, y3, float(RS.MAT_H)),
                corner_facing=f3,
                is_champion=(champ_id is not None and lid == champ_id),
                lane_y=lane_y,
                title_ribbon=str(title_ribbon or "").upper() if (champ_id is not None and lid == champ_id) else "",
            )

        _ICONIC_TEAMS = {
            frozenset(("hawk", "animal")): ("THE LEGION OF DOOM", "OOOOOH WHAT A RUSH!!"),
            frozenset(("ax", "smash")): ("DEMOLITION", "HERE COMES THE AX... AND HERE COMES THE SMASHER!!"),
            frozenset(("hbk", "jannetty")): ("THE ROCKERS", "SHAWN MICHAELS & MARTY JANNETTY"),
            frozenset(("hogan", "macho")): ("THE MEGA POWERS", "HULK HOGAN & MACHO MAN"),
            frozenset(("hogan", "brutus")): ("THE MEGA-MANIACS", "HULK HOGAN & BRUTUS BEEFCAKE"),
            frozenset(("bret", "owen")): ("THE HART FOUNDATION", "BRET HART & OWEN HART"),
        }
        teams_map = dict(_ICONIC_TEAMS)
        if custom_teams:
            for k, v in custom_teams.items():
                teams_map[frozenset(k)] = (str(v[0]).upper(), str(v[1]).upper())

        if is_tag:
            t0 = [w for w in all_ws if getattr(w, "team_id", 0) == 0]
            t1 = [w for w in all_ws if getattr(w, "team_id", 1) == 1]
            t0_a = _mk_slot(t0[0], 0, lane_y=-16.0)
            t0_b = _mk_slot(t0[1], 1, lane_y=16.0) if len(t0) > 1 else None
            t0_a.partner = t0_b
            if t0_b is not None:
                pair0 = frozenset((t0_a.legend_id, t0_b.legend_id))
                if pair0 in teams_map:
                    t0_a.name, t0_a.nickname = teams_map[pair0]
                else:
                    t0_a.name = f"{t0_a.name} & {t0_b.name}"
                    t0_a.nickname = "TAG TEAM CONTENDERS"
            t1_a = _mk_slot(t1[0], 2, lane_y=-16.0)
            t1_b = _mk_slot(t1[1], 3, lane_y=16.0) if len(t1) > 1 else None
            t1_a.partner = t1_b
            if t1_b is not None:
                pair1 = frozenset((t1_a.legend_id, t1_b.legend_id))
                if pair1 in teams_map:
                    t1_a.name, t1_a.nickname = teams_map[pair1]
                else:
                    t1_a.name = f"{t1_a.name} & {t1_b.name}"
                    t1_a.nickname = "TAG TEAM OPPONENTS"
            # CPU team enters first, P1 team enters second!
            self.slots = [t1_a, t0_a]
        else:
            s0, s1 = _mk_slot(all_ws[0], 0), _mk_slot(all_ws[1], 1)
            if s0.is_champion and not s1.is_champion:
                self.slots = [s1, s0]
            elif s1.is_champion and not s0.is_champion:
                self.slots = [s0, s1]
            elif s0.control_tag == "P1" and s1.control_tag == "CPU":
                self.slots = [s1, s0]
            else:
                self.slots = [s0, s1]

        self.active_idx: int = 0
        self.phase: str = "entrance"      # "entrance" | "handoff" | "done"
        self.t: float = 0.0               # elapsed time inside current wrestler's 10s entrance (or handoff)
        self.total_t: float = 0.0
        self._fired_beats: set[tuple[int, str]] = set()
        self._crowd_bed_on: bool = False
        self._ropes = None
        self.audio_log: List[Tuple[float, str]] = []
        self.cam = CAM.Camera(
            target=(-365.0, 0.0, arena.entrance_ramp_z(-400.0) + 40.0),
            azimuth_deg=-62.0,
            elevation_deg=24.0,
            half_height=104.0,
        )

    @property
    def active_slot(self) -> Optional[EntranceActorSlot]:
        if self.phase != "entrance" or not (0 <= self.active_idx < len(self.slots)):
            return None
        return self.slots[self.active_idx]

    @property
    def chyron_alpha(self) -> float:
        """0..1 opacity of the broadcast lower-third nameplate during an entrance."""
        if self.phase != "entrance":
            return 0.0
        if self.t < 0.35 or self.t > 9.10:
            return 0.0
        if self.t < 0.75:
            return (self.t - 0.35) / 0.40
        if self.t > 8.65:
            return (9.10 - self.t) / 0.45
        return 1.0

    @property
    def cut_alpha(self) -> float:
        """0..1 crisp TV broadcast camera-cut transition centered at RING_CUT_TIME_S (0.20 s total)."""
        if self.phase != "entrance":
            return 0.0
        dt_cut = abs(self.t - RING_CUT_TIME_S)
        if dt_cut >= 0.11:
            return 0.0
        return 1.0 - (dt_cut / 0.11)

    def _emit_crowd(self, sfx, alignment: str, peak: float, beat_key: str) -> None:
        key = (self.active_idx, beat_key)
        if key in self._fired_beats:
            return
        self._fired_beats.add(key)
        cue = "crowd_boo" if alignment == "heel" else "crowd_pop"
        self.audio_log.append((round(self.total_t, 3), cue))
        if sfx is None:
            return
        try:
            import prototype as PR
            PR.ENTRANCE_AUDIO_ACTIVE = True
            try:
                if alignment == "heel":
                    sfx.play("crowd_boo")
                    if hasattr(sfx, "play_crowd_pop"):
                        sfx.play_crowd_pop(peak * 0.45)
                else:
                    if hasattr(sfx, "play_crowd_pop"):
                        sfx.play_crowd_pop(peak)
                    else:
                        sfx.play("crowd_pop")
            finally:
                PR.ENTRANCE_AUDIO_ACTIVE = False
        except Exception:
            pass

    def _ring_bell(self, sfx) -> None:
        if self.bell_rung:
            return
        self.bell_rung = True
        self.audio_log.append((round(self.total_t, 3), "bell"))
        if sfx is None:
            return
        try:
            import prototype as PR
            PR.ENTRANCE_AUDIO_ACTIVE = True
            try:
                if hasattr(sfx, "play_bell_start"):
                    sfx.play_bell_start()
                else:
                    sfx.play("bell")
            finally:
                PR.ENTRANCE_AUDIO_ACTIVE = False
        except Exception:
            pass

    def belt_props(self) -> list[tuple]:
        """AAA-4: Return 3D Championship Belt prop carried/worn by reigning Champion during entrances."""
        if self.done or self.phase != "entrance" or not self.slots:
            return []
        slot = self.slots[min(self.active_idx, len(self.slots) - 1)]
        if not getattr(slot, "is_champion", False):
            return []
        fx, fy, fz = self._eval_actor_motion(slot, self.t)[0]
        return [("belt", fx + 2.0, fy, fz + 39.0)]

    def skip_current(self, sfx=None) -> None:
        """Skip the currently entering wrestler to their corner and advance to next wrestler or bell."""
        if self.done:
            return
        if self.phase == "entrance":
            self.slots[self.active_idx].entered = True
            if self.active_idx + 1 < len(self.slots):
                self.active_idx += 1
                self.t = 0.0
            else:
                self.phase = "handoff"
                self.t = 0.0
        elif self.phase == "handoff":
            self.skip_all(sfx)

    def _set_crowd_bed(self, sfx, active: bool) -> None:
        if sfx is None or self._crowd_bed_on == active:
            return
        self._crowd_bed_on = active
        try:
            import prototype as PR
            PR.set_entrance_crowd_bed(sfx, active)
        except Exception:
            pass

    def skip_all(self, sfx=None) -> None:
        """Skip all remaining entrances straight to the opening bell."""
        for s in self.slots:
            s.entered = True
        self._set_crowd_bed(sfx, False)
        self._ring_bell(sfx)
        self.phase = "done"
        self.done = True

    def _eval_actor_motion(self, slot: EntranceActorSlot, t: float) -> Tuple[Tuple[float, float, float], float, str, float]:
        """Return (foot_xyz, facing_rad, mode, pose_t) at entrance time `t` in [0 .. 10.0].

        Broadcast TV entrance structure:
          0.00 .. 1.25 s : Stage arch reveal at top of elevated ramp
          1.25 .. 5.60 s : Approach down ramp & aisle toward ringside (stops cleanly before steps/ropes)
          5.60 s         : Crisp TV camera cut straight into the ring!
          5.60 .. 9.15 s : Signature in-ring taunt pose facing the broadcast camera
          9.15 .. 10.0 s : Walk to exact match-start corner
        """
        F = float(RS.MAT_H)
        stage_x = -402.0
        approach_end_x = -194.0   # ringside approach before steps/ropes (never walks through ropes or cage!)
        pose_x = -18.0
        cx, cy, _cz = slot.corner_foot

        reveal_end = 1.25
        cut_t = RING_CUT_TIME_S
        pose_end = 9.15

        if t < reveal_end:
            return (stage_x, slot.lane_y, arena.entrance_ramp_z(stage_x)), 0.0, "reveal", t
        if t < cut_t:
            u = _smoothstep((t - reveal_end) / max(0.1, cut_t - reveal_end))
            # Warrior sprints rapidly down the ramp and slows slightly only right before the cut
            if slot.profile.walk_style == "sprint":
                u = min(1.0, u * 1.12)
            x = _lerp(stage_x, approach_end_x, u)
            y = slot.lane_y + math.sin(u * math.pi * 2.0) * (3.0 if slot.profile.walk_style == "strut" else 1.2)
            mode = "run" if slot.profile.walk_style == "sprint" else "walk"
            return (x, y, arena.entrance_ramp_z(x)), 0.0, mode, t - reveal_end
        if t < pose_end:
            # TV cut straight inside the ring: signature taunt pose facing the hard camera!
            px_slot = pose_x + (8.0 if slot.lane_y > 0 else (-6.0 if slot.lane_y < 0 else 0.0))
            return (px_slot, slot.lane_y * 1.2, F), -0.78, "pose", t - cut_t
        # Final settle to exact match-start corner (or apron corner for tag partners)
        u = _smoothstep((t - pose_end) / max(0.1, ENTRANCE_DURATION_S - pose_end))
        px_slot = pose_x + (8.0 if slot.lane_y > 0 else (-6.0 if slot.lane_y < 0 else 0.0))
        x = _lerp(px_slot, cx, u)
        y = _lerp(slot.lane_y * 1.2, cy, u)
        walk_dir = math.atan2(cy - slot.lane_y * 1.2, cx - px_slot) if math.hypot(cx - px_slot, cy - slot.lane_y * 1.2) > 2.0 else slot.corner_facing
        face = _lerp_angle(walk_dir, slot.corner_facing, _smoothstep(max(0.0, (u - 0.55) / 0.45)))
        return (x, y, F), face, "walk", t - pose_end

    def update(self, dt: float, sfx=None, ropes=None) -> None:
        if self.done:
            return
        dt = max(0.0, min(0.05, float(dt)))
        self.total_t += dt
        prev_t = self.t
        self.t += dt
        if self.phase == "entrance":
            self._set_crowd_bed(sfx, True)

        if self.phase == "entrance":
            slot = self.slots[self.active_idx]
            if ropes is not None:
                self._ropes = ropes
            # Optional theme hook on entrance start
            if (self.active_idx, "theme") not in self._fired_beats:
                self._fired_beats.add((self.active_idx, "theme"))
                if self.theme_hook is not None:
                    self.theme_hook(slot.legend_id)
            # Beat 1: stage reveal crowd pop / heel heat + Stage Pyro + Howard Finkel ring intro!
            if self.t >= 0.15:
                self._emit_crowd(sfx, slot.profile.alignment, 0.85, "reveal")
                if (self.active_idx, "pyro_reveal") not in self._fired_beats:
                    self._fired_beats.add((self.active_idx, "pyro_reveal"))
                    try:
                        from render3d.impact_vfx import global_vfx
                        global_vfx().spawn_stage_pyro((-388.0, slot.lane_y - 38.0, 26.0), color=slot.profile.accent_rgb, count=24)
                        global_vfx().spawn_stage_pyro((-388.0, slot.lane_y + 38.0, 26.0), color=slot.profile.accent_rgb, count=24)
                    except Exception:
                        pass
                    if sfx is not None and hasattr(sfx, "play"):
                        try:
                            sfx.play(f"intro_{slot.legend_id}")
                        except Exception:
                            pass
            # Beat 1b: physical rope parting as wrestler approaches apron before TV cut
            if ropes is not None and (RING_CUT_TIME_S - 0.45) <= self.t < RING_CUT_TIME_S:
                ropes.part(-RS.RING_HALF, slot.lane_y, style="between_top_mid", amount=0.85, push_dir=-1.0)
            # Beat 2: TV cut to in-ring signature pose crowd pop / heel heat + ring corner pyro
            if self.t >= RING_CUT_TIME_S + 0.10:
                self._emit_crowd(sfx, slot.profile.alignment, 1.0, "pose")
                if (self.active_idx, "pyro_pose") not in self._fired_beats:
                    self._fired_beats.add((self.active_idx, "pyro_pose"))
                    try:
                        from render3d.impact_vfx import global_vfx
                        global_vfx().spawn_stage_pyro((-RS.RING_HALF, -RS.RING_HALF, RS.MAT_H + 56.0), color=slot.profile.accent_rgb, count=18)
                        global_vfx().spawn_stage_pyro((-RS.RING_HALF, RS.RING_HALF, RS.MAT_H + 56.0), color=slot.profile.accent_rgb, count=18)
                    except Exception:
                        pass

            foot, _face, _mode, _pt = self._eval_actor_motion(slot, self.t)

            # Dynamic broadcast camera: track ramp approach, then HARD TV CUT into tight ring hero shot!
            fx, fy, fz = foot
            just_started = (prev_t <= 0.0 and self.t > 0.0)
            just_cut_to_ring = (prev_t < RING_CUT_TIME_S <= self.t)

            if self.t < 1.25:
                tgt = (fx + 32.0, fy, fz + 42.0)
                hh, az = 102.0, -60.0
                self.excite = 0.82
            elif self.t < RING_CUT_TIME_S:
                tgt = (fx + 32.0, fy, fz + 40.0)
                hh, az = 112.0, -62.0
                self.excite = 0.88
            elif self.t < 9.15:
                orbit = math.sin((self.t - RING_CUT_TIME_S) * 0.85) * 8.0
                tgt = (fx + 8.0, fy, float(RS.MAT_H) + 42.0)
                hh, az = 88.0, -56.0 + orbit
                self.excite = 1.00
            else:
                tgt = (0.0, 0.0, float(RS.MAT_H) + 34.0)
                hh, az = 132.0, -62.0
                self.excite = 0.78

            if just_started or just_cut_to_ring:
                # Instant broadcast camera switch (no sliding across ropes or bleachers!)
                self.cam = CAM.Camera(target=tgt, azimuth_deg=az, elevation_deg=24.0, half_height=hh)
                if just_cut_to_ring:
                    slot.last_xy = (fx, fy)
            else:
                k = min(1.0, dt * 4.5)
                ox, oy, oz = self.cam.target
                self.cam = CAM.Camera(
                    target=(_lerp(ox, tgt[0], k), _lerp(oy, tgt[1], k), _lerp(oz, tgt[2], k)),
                    azimuth_deg=_lerp(self.cam.azimuth_deg, az, k),
                    elevation_deg=24.0,
                    half_height=_lerp(self.cam.half_height, hh, k),
                )

            if self.t >= ENTRANCE_DURATION_S:
                slot.entered = True
                if self.active_idx + 1 < len(self.slots):
                    self.active_idx += 1
                    self.t = 0.0
                    # Snap camera immediately back to backstage arch for Wrestler 2's reveal!
                    s2 = self.slots[self.active_idx]
                    f2 = self._eval_actor_motion(s2, 0.0)[0]
                    self.cam = CAM.Camera(
                        target=(f2[0] + 32.0, f2[1], f2[2] + 42.0),
                        azimuth_deg=-60.0,
                        elevation_deg=24.0,
                        half_height=102.0,
                    )
                else:
                    self.phase = "handoff"
                    self.t = 0.0
        elif self.phase == "handoff":
            u = _smoothstep(self.t / max(0.05, HANDOFF_DURATION_S))
            ox, oy, oz = self.cam.target
            self.cam = CAM.Camera(
                target=(_lerp(ox, 0.0, u), _lerp(oy, 0.0, u), _lerp(oz, float(RS.MAT_H) + 32.0, u)),
                azimuth_deg=_lerp(self.cam.azimuth_deg, -62.0, u),
                elevation_deg=24.0,
                half_height=_lerp(self.cam.half_height, self.target_half_h, u),
            )
            self.excite = _lerp(0.85, 0.55, u)
            if self.t >= HANDOFF_DURATION_S * 0.65:
                self._ring_bell(sfx)
            if self.t >= HANDOFF_DURATION_S:
                self._set_crowd_bed(sfx, False)
                self._ring_bell(sfx)
                self.phase = "done"
                self.done = True

        if sfx is not None and hasattr(sfx, "update"):
            try:
                import prototype as PR
                PR.ENTRANCE_AUDIO_ACTIVE = True
                try:
                    sfx.update(dt, crowd_excitement=self.excite)
                finally:
                    PR.ENTRANCE_AUDIO_ACTIVE = False
            except Exception:
                pass

    def build_live_items(self, ropes=None, include_referee: bool = True) -> List[dict]:
        """Build LiveDrawer items for all visible 3D wrestlers and the 3D referee during the entrance."""
        items: List[dict] = []
        active_foot = None
        if self.active_slot is not None:
            active_foot = self._eval_actor_motion(self.active_slot, self.t)[0]

        if include_referee:
            try:
                ref_rig = get_live_rig("referee")
            except Exception:
                ref_rig = None
            if ref_rig is not None:
                ref_foot = (56.0, 52.0, float(RS.MAT_H))
                ref_facing = math.pi * 1.15
                rj = alive.apply(P.stance(0.0), "stance", self.total_t, "ent-referee", wear=0.0)
                ref_look = None
                if active_foot is not None:
                    dx = active_foot[0] - ref_foot[0]
                    dy = active_foot[1] - ref_foot[1]
                    yaw = max(-0.85, min(0.85, _wrap_rad(math.atan2(dy, dx) - ref_facing)))
                    ref_look = (yaw, 0.0)
                items.append({
                    "legend": "referee",
                    "skin": ref_rig.skin_mats(rj, ground=True, look=ref_look),
                    "foot": ref_foot,
                    "facing": ref_facing,
                    "fist": (0.0, 0.0),
                    "joints": rj,
                })

        for idx, slot in enumerate(self.slots):
            is_cur = (self.phase == "entrance" and idx == self.active_idx)
            if not is_cur and not slot.entered:
                continue
            members = [slot] + ([slot.partner] if slot.partner is not None else [])
            for m_i, mem in enumerate(members):
                rig = get_live_rig(mem.legend_id)
                if is_cur:
                    foot, facing, mode, pt = self._eval_actor_motion(mem, self.t)
                    if mem.last_xy is not None:
                        d_step = math.hypot(foot[0] - mem.last_xy[0], foot[1] - mem.last_xy[1])
                        if d_step < 40.0:   # ignore instant TV cut jump from ringside to center ring
                            mem.dist_traveled += d_step
                    mem.last_xy = (foot[0], foot[1])
                    if mode == "run":
                        base_rc = rig.cycle_in("run") if rig.clips.get("run") else 72.0
                        cyc = max(58.0, min(96.0, base_rc * (rig.height / 74.0)))
                        j = P.run((mem.dist_traveled / cyc) % 1.0)
                    elif mode == "walk":
                        cyc = max(44.0, rig.cycle_in("walk") * (rig.height / 74.0))
                        j = P.walk((mem.dist_traveled / cyc) % 1.0)
                    elif mode == "pose":
                        base_st = P.stance(0.0)
                        sig_j = _signature_pose_joints(mem.profile.pose_style, pt)
                        k_in = _smoothstep(min(1.0, pt / 0.25))
                        j = _lerp_joints(base_st, sig_j, k_in)
                    else:
                        base_st = P.stance(0.0)
                        j = alive.apply(base_st, "stance", self.total_t, f"ent-{mem.legend_id}-{m_i}", wear=0.0)

                    skin = rig.skin_mats(j, ground=True)
                    items.append({
                        "legend": mem.legend_id,
                        "skin": skin,
                        "foot": foot,
                        "facing": facing,
                        "fist": (0.2, 0.2) if mode == "pose" else (0.7, 0.7),
                        "joints": j,
                    })
                else:
                    # Already-entered wrestler (and tag partner on apron!) stands ready watching the aisle!
                    j = alive.apply(P.stance(0.0), "stance", self.total_t, f"wait-{mem.legend_id}-{m_i}", wear=0.0)
                    look = None
                    if active_foot is not None:
                        dx = active_foot[0] - mem.corner_foot[0]
                        dy = active_foot[1] - mem.corner_foot[1]
                        yaw = max(-0.75, min(0.75, _wrap_rad(math.atan2(dy, dx) - mem.corner_facing)))
                        look = (yaw, 0.0)
                    skin = rig.skin_mats(j, ground=True, look=look)
                    items.append({
                        "legend": mem.legend_id,
                        "skin": skin,
                        "foot": mem.corner_foot,
                        "facing": mem.corner_facing,
                        "fist": (1.0, 1.0),
                        "joints": j,
                    })
        return items
