"""M3 + M4 Shared PPV Event Context, Match Cards, Ring Entrances & Post-Match Results Screen.

Connects the full Pay-Per-View broadcast arc using existing procedural/32-bit assets:
  1. `EventContext`: Single authoritative source of truth for event branding, arena lighting accents,
     rules summary, championship stakes, and participant metadata.
  2. `EntranceSequence` (M3): Skippable, mode-aware state machine (`match_card` -> `walkout` -> `bell_ready`)
     supporting Full, Short & Off modes across Singles, Tag, Multi-Man, Career Title & Royal Rumble
     openers — without advancing match simulation or ever double-ringing the opening bell.
  3. `MatchResultsOverlay` (M4): Post-celebration PPV results panel displaying winner portrait,
     authoritative finish method, real telemetry / Rumble stats, championship belt ceremony,
     once-only career outcome, save error alerts, and controller/keyboard next actions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Any
import pygame

from career_mode import CAREER_LADDERS, draw_championship_belt
from match_rating import MatchRatingResult, compute_match_rating, draw_star_rating
from match_rules import MatchRules
from menu_system import read_menu_pad_dir
from ring import RING_THEME_SPECS
from roster import ROSTER, ROSTER_BY_ID
from broadcast_ui import headline_plate, modal_box, option_row, text_plate, tracked
from ui_kit import INPUT, THEME, display_font, draw_backdrop, draw_prompt_bar, draw_slant, draw_vgrad, font as ui_font

WINDOW_W, WINDOW_H = 1280, 720


EVENT_BRANDING: dict[str, dict[str, Any]] = {
    "CLASSIC WWF": {
        "brand": "WWF SUPERSTARS",
        "tagline": "GOLDEN ERA CHAMPIONSHIP WRESTLING",
        "accent": (244, 198, 44),
        "secondary": (32, 92, 224),
        "spotlight": (96, 158, 255),
    },
    "WCW NITRO": {
        "brand": "WCW MONDAY NITRO",
        "tagline": "WHERE THE BIG BOYS PLAY • LIVE BROADCAST",
        "accent": (244, 196, 42),
        "secondary": (46, 122, 224),
        "spotlight": (244, 202, 72),
    },
    "ECW ARENA": {
        "brand": "ECW HARDCORE NIGHT",
        "tagline": "EXTREME CHAMPIONSHIP WRESTLING • SOUTH PHILLY",
        "accent": (228, 44, 52),
        "secondary": (244, 202, 46),
        "spotlight": (236, 72, 68),
    },
    "WRESTLEMANIA": {
        "brand": "WRESTLEMANIA",
        "tagline": "THE GRANDEST STAGE OF THEM ALL",
        "accent": (252, 214, 58),
        "secondary": (34, 86, 214),
        "spotlight": (255, 224, 96),
    },
    "ROYAL RUMBLE": {
        "brand": "ROYAL RUMBLE",
        "tagline": "THE ROAD TO WRESTLEMANIA BEGINS TONIGHT",
        "accent": (248, 210, 52),
        "secondary": (212, 34, 48),
        "spotlight": (108, 168, 255),
    },
    "SUMMERSLAM": {
        "brand": "SUMMERSLAM",
        "tagline": "THE BIGGEST PARTY OF THE SUMMER",
        "accent": (244, 72, 158),
        "secondary": (32, 196, 214),
        "spotlight": (72, 224, 236),
    },
    "STARRCADE": {
        "brand": "WCW STARRCADE",
        "tagline": "THE GRANDDADDY OF THEM ALL",
        "accent": (238, 198, 52),
        "secondary": (44, 88, 214),
        "spotlight": (128, 178, 255),
    },
    "HALLOWEEN HAVOC": {
        "brand": "WCW HALLOWEEN HAVOC",
        "tagline": "SPIN THE WHEEL, MAKE THE DEAL • HAUNTED PPV",
        "accent": (246, 124, 24),
        "secondary": (152, 54, 218),
        "spotlight": (248, 146, 54),
    },
    "SURVIVOR SERIES": {
        "brand": "SURVIVOR SERIES",
        "tagline": "THE TRADITIONAL FALL CLASSIC",
        "accent": (224, 36, 46),
        "secondary": (242, 196, 48),
        "spotlight": (244, 88, 86),
    },
    "RAW ATTITUDE": {
        "brand": "RAW IS WAR",
        "tagline": "MONDAY NIGHT ATTITUDE BROADCAST",
        "accent": (232, 40, 48),
        "secondary": (218, 224, 236),
        "spotlight": (242, 74, 78),
    },
    "IN YOUR HOUSE": {
        "brand": "WWF IN YOUR HOUSE",
        "tagline": "CLASSIC PAY-PER-VIEW BROADCAST",
        "accent": (244, 206, 48),
        "secondary": (32, 86, 212),
        "spotlight": (124, 178, 255),
    },
    "PPV ARENA": {
        "brand": "CHAMPIONSHIP PPV",
        "tagline": "MAIN EVENT PAY-PER-VIEW BROADCAST",
        "accent": (242, 198, 56),
        "secondary": (52, 92, 196),
        "spotlight": (146, 188, 255),
    },
}

MODE_RULES_LINE: dict[str, str] = {
    "SINGLES": "1 VS 1  •  WIN BY PINFALL, SUBMISSION, OR 10-COUNT OUT",
    "NO DQ": "ANYTHING GOES  •  NO DISQUALIFICATIONS  •  STEEL CHAIR & ANNOUNCE TABLE LEGAL",
    "TAG TEAM": "2 VS 2 TAG TEAM  •  TAG IN YOUR CORNER  •  PIN OR SUBMIT THE LEGAL COMPETITOR",
    "STEEL CAGE": "18-FT BLUE STEEL CAGE  •  PINFALL OR SUBMISSION ONLY (DOOR PADLOCKED)",
    "LADDER": "LADDER MATCH  •  CLIMB THE LADDER & UNHOOK THE SUSPENDED CHAMPIONSHIP GOLD",
    "ROYAL RUMBLE": "10, 20 OR 30 LEGENDS  •  MAX 6 IN RING  •  OVER-THE-TOP-ROPE ELIMINATION  •  LAST LEGEND WINS",
    "TRIPLE THREAT": "3-WAY FREE-FOR-ALL  •  NO DQ  •  FIRST PINFALL OR SUBMISSION WINS",
    "FATAL 4-WAY": "4-WAY FREE-FOR-ALL  •  NO DQ  •  FIRST PINFALL OR SUBMISSION WINS",
    "6-MAN BRAWL": "6-LEGEND ARENA CHAOS  •  FIRST PINFALL OR SUBMISSION WINS",
    "GAUNTLET": "ENDLESS SURVIVAL GAUNTLET  •  DEFEAT CONSECUTIVE CHALLENGERS TO BUILD YOUR STREAK",
    "TRAINING": "PRACTICE RING  •  LIVE TELEMETRY & DUMMY CONTROLS",
}


def _render_fit(font: pygame.font.Font, text: str, color: tuple[int, int, int], max_w: int) -> pygame.Surface:
    surf = font.render(text, True, color)
    if surf.get_width() > max_w > 0:
        nh = max(8, int(round(surf.get_height() * (max_w / float(surf.get_width())))))
        surf = pygame.transform.smoothscale(surf, (max_w, nh))
    return surf


def _format_finish_method(reason: str, match_mode: str) -> str:
    r = (reason or "").strip().lower()
    if "iron" in r:
        return "IRON MAN MATCH VICTORY"
    if "falls_2_of_3" in r or "2-out-of-3" in r:
        return "2-OUT-OF-3 FALLS VICTORY"
    if "cage_escape" in r:
        return "STEEL CAGE ESCAPE OVER THE TOP"
    if r == "ko" or "knockout" in r:
        return "KNOCKOUT (REFEREE STOPPAGE)"
    if "draw" in r:
        return "TIME-LIMIT DRAW (BROADWAY)"
    if r == "dq" or "disqual" in r:
        return "DISQUALIFICATION"
    if "pin" in r or "1 - 2 - 3" in r or "1-2-3" in r:
        return "PINFALL (1 - 2 - 3)"
    if "sub" in r or "tap" in r:
        return "SUBMISSION (TAP OUT)"
    if "ladder" in r or "belt" in r or "unhook" in r or match_mode == "LADDER":
        return "CHAMPIONSHIP BELT UNHOOKED"
    if "rumble" in r or "over the top" in r or match_mode == "ROYAL RUMBLE":
        return "LAST LEGEND STANDING (ROYAL RUMBLE)"
    if "count" in r or "ring" in r:
        return "10-COUNT RING-OUT"
    return (reason or "DECISIVE VICTORY").upper()


@dataclass
class EventContext:
    """Shared PPV Event Presentation Context linking Card, Entrances, HUD & Post-Match Results."""

    brand: str
    tagline: str
    ring_theme: str
    match_mode: str
    rules_summary: str
    accent: tuple[int, int, int]
    secondary: tuple[int, int, int]
    spotlight: tuple[int, int, int]
    stakes_title: str = ""
    short_tag: str = ""
    belt_kind: str | None = None  # "WORLD", "IC", or None
    is_title_match: bool = False
    is_defense: bool = False
    is_career: bool = False
    participants: list[dict[str, Any]] = field(default_factory=list)



def _prompt_pairs(pairs: list[tuple[str, str, str]]) -> list[tuple[str, str]]:
    """(pad_glyph, kb_glyph, label) -> device-aware (glyph, label) for ui_kit.draw_prompt_bar."""
    pad = INPUT.device == "pad"
    return [((pg if pad else kg), lbl) for pg, kg, lbl in pairs]


def _portrait_tile(surf: pygame.Surface, rect: pygame.Rect, color, portrait: pygame.Surface | None, p_size: int, top_pad: int = 18) -> None:
    """Tall broadcast tile: colour-tinted gradient, stripe texture, portrait, dark footer plate, colour base bar."""
    r = pygame.Rect(rect)
    top = tuple(min(255, int(c * 0.45) + 12) for c in color[:3])
    draw_vgrad(surf, r, top, (10, 10, 14))
    tex = pygame.Surface(r.size, pygame.SRCALPHA)
    for x in range(-r.h, r.w, 12):
        pygame.draw.line(tex, (255, 255, 255, 8), (x, r.h), (x + r.h, 0), 2)
    pygame.draw.polygon(tex, (*color[:3], 40), [(r.w * 0.5, 0), (r.w, 0), (r.w, r.h * 0.5)])
    surf.blit(tex, r.topleft)
    if portrait is not None:
        ps = pygame.transform.scale(portrait, (p_size, p_size))
        surf.blit(ps, (r.centerx - p_size // 2, r.y + top_pad))
    foot_h = max(60, r.h // 2)
    foot = pygame.Surface((r.w, foot_h), pygame.SRCALPHA)
    draw_vgrad(foot, foot.get_rect(), (0, 0, 0), (0, 0, 0), 0, 240)
    surf.blit(foot, (r.x, r.bottom - foot_h))
    pygame.draw.rect(surf, color, (r.x, r.bottom - 6, r.w, 6))
    pygame.draw.rect(surf, (60, 62, 76), r, 1)


def _role_tag(surf: pygame.Surface, text: str, x: int, y: int, bg, centered: bool = False) -> pygame.Rect:
    fg = (12, 12, 16) if sum(bg[:3]) > 420 else (255, 255, 255)
    t = tracked(text.upper(), 10, fg, 2)
    r = pygame.Rect(x, y, t.get_width() + 26, 20)
    if centered:
        r.centerx = x
    draw_slant(surf, r, bg, 8)
    surf.blit(t, t.get_rect(center=r.center))
    return r


def _vs_emblem(surf: pygame.Surface, cx: int, cy: int, accent) -> None:
    draw_slant(surf, pygame.Rect(cx - 30, cy - 70, 60, 140), accent, 40, alpha=230)
    vt = display_font(72).render("VS", True, (0, 0, 0))
    surf.blit(vt, vt.get_rect(center=(cx + 4, cy + 4)))
    vt = display_font(72).render("VS", True, (255, 255, 255))
    surf.blit(vt, vt.get_rect(center=(cx, cy)))


def build_event_context(
    sim,
    cfg: dict[str, Any],
    career_state=None,
) -> EventContext:
    """Build deterministic PPV EventContext from active simulation, config, and career metadata."""
    theme = str(cfg.get("ring_theme", getattr(sim, "ring_theme", "CLASSIC WWF")))
    mode = str(cfg.get("match_mode", getattr(sim, "match_mode", "SINGLES")))
    brand_spec = EVENT_BRANDING.get(theme, EVENT_BRANDING["CLASSIC WWF"])
    c_meta = cfg.get("career_meta") if isinstance(cfg.get("career_meta"), dict) else getattr(sim, "career_meta", None)
    t_meta = cfg.get("tournament_meta") if isinstance(cfg.get("tournament_meta"), dict) else getattr(sim, "tournament_meta", None)
    p_meta = cfg.get("ppv_meta") if isinstance(cfg.get("ppv_meta"), dict) else getattr(sim, "ppv_meta", None)
    b_meta = cfg.get("booking_meta") if isinstance(cfg.get("booking_meta"), dict) else getattr(sim, "booking_meta", None)
    rules = MatchRules.from_dict(cfg.get("match_rules", getattr(sim, "rules", None)))

    stakes_title = ""
    belt_kind: str | None = None
    is_title = False
    is_def = False
    is_career = c_meta is not None
    short_tag = brand_spec["brand"]

    if c_meta is not None:
        lk = str(c_meta.get("ladder_key", "IC"))
        spec_l = CAREER_LADDERS.get(lk, CAREER_LADDERS["IC"])
        belt_kind = lk
        is_title = bool(c_meta.get("is_title_match", False))
        is_def = bool(c_meta.get("is_defense", False))
        if is_def:
            stakes_title = f"{spec_l['title']}  •  {c_meta.get('rung_label', 'TITLE DEFENSE')}"
            short_tag = str(c_meta.get("banner", spec_l["short"]))
        elif is_title:
            stakes_title = f"FOR THE {spec_l['title']}!!"
            short_tag = str(c_meta.get("banner", f"{spec_l['short']} TITLE MATCH"))
        else:
            stakes_title = f"{spec_l['short']} LADDER  •  {c_meta.get('rung_label', 'CONTENDER BOUT')}"
            short_tag = str(c_meta.get("banner", spec_l["badge"]))
        if c_meta.get("nemesis_grudge"):
            stakes_title = f"NEMESIS GRUDGE!  •  {stakes_title}"
    elif t_meta is not None:
        r_lbl = str(t_meta.get("round_label", "TOURNAMENT BOUT"))
        stakes_title = f"KING OF THE RING  •  {r_lbl}"
        short_tag = f"KOTR • {r_lbl}"
        is_title = bool(t_meta.get("is_final", False))
    elif p_meta is not None:
        slot_lbl = str(p_meta.get("slot_label", "PPV FEATURED BOUT"))
        stakes_title = f"{brand_spec['brand']}  •  {slot_lbl}"
        short_tag = f"{slot_lbl}"
        is_title = bool(p_meta.get("is_title", False))
        if is_title:
            belt_kind = str(p_meta.get("belt_kind", "WORLD"))
    elif b_meta is not None:
        slot_lbl = str(b_meta.get("slot_label", "FEATURED BOUT"))
        show_nm = str(b_meta.get("show_name", brand_spec["brand"]))
        is_title = bool(b_meta.get("is_title", False))
        if b_meta.get("is_rumble") or mode == "ROYAL RUMBLE":
            stakes_title = f"{show_nm}  •  30-LEGEND ROYAL RUMBLE (WRESTLEMANIA TITLE SHOT!)"
        elif is_title and b_meta.get("is_rumble_payoff"):
            belt_kind = str(b_meta.get("belt_kind", "WORLD"))
            stakes_title = f"{show_nm}  •  WRESTLEMANIA MAIN EVENT  •  {belt_kind} CHAMPIONSHIP!"
        elif is_title:
            belt_kind = str(b_meta.get("belt_kind", "WORLD"))
            stakes_title = f"{show_nm}  •  {slot_lbl}  •  {belt_kind} CHAMPIONSHIP!"
        else:
            stakes_title = f"{show_nm}  •  {slot_lbl}"
        short_tag = slot_lbl
    elif mode == "LADDER":
        stakes_title = "LADDER MATCH FOR CHAMPIONSHIP GOLD!"
        belt_kind = "IC"
        is_title = True
    elif mode == "ROYAL RUMBLE":
        stakes_title = "ROYAL RUMBLE MAIN EVENT"
    elif mode == "STEEL CAGE":
        stakes_title = "BLUE STEEL CAGE ESCAPE MATCH" if rules.win_cage_escape else "BLUE STEEL CAGE GRUDGE MATCH"
    elif mode == "TAG TEAM":
        stakes_title = "TAG TEAM CHAMPIONSHIP SHOWDOWN"
    elif mode == "GAUNTLET":
        st_n = getattr(sim, "gauntlet_streak", 0)
        stakes_title = f"SURVIVAL GAUNTLET  •  BOUT #{st_n + 1}"
    else:
        stakes_title = f"{brand_spec['brand']} FEATURED BOUT"

    base_rules = MODE_RULES_LINE.get(mode, "PINFALL OR SUBMISSION TO WIN")
    if not rules.is_default():
        base_rules = f"{rules.summary_tag(mode)}  •  {base_rules}"

    parts: list[dict[str, Any]] = []
    lookup_fn = getattr(sim, "_lookup_wrestler_meta", None)
    for idx, w in enumerate(getattr(sim, "wrestlers", [])):
        ent = lookup_fn(w.roster_id) if callable(lookup_fn) else ROSTER_BY_ID.get(w.roster_id, ROSTER[0])
        is_champ = False
        if is_def and (w.control == "P1" or (mode == "TAG TEAM" and w.team_id == 0)):
            is_champ = True
        elif is_title and (not is_def) and is_career and (w.team_id != 0 if mode == "TAG TEAM" else w.control != "P1"):
            is_champ = True
        parts.append({
            "roster_id": w.roster_id,
            "name": w.name,
            "nickname": ent.get("nickname", ""),
            "finisher": ent.get("finisher", ""),
            "alignment": ent.get("alignment", "face"),
            "alignment_label": ent.get("alignment_label", "BABYFACE"),
            "trait_label": ent.get("trait_label", ""),
            "color": ent.get("color", (242, 198, 48)),
            "team_id": w.team_id,
            "control": w.control,
            "role": w.role,
            "entry_no": getattr(w, "rumble_entry_no", 0),
            "is_champion": is_champ,
            "wrestler_idx": idx,
        })

    return EventContext(
        brand=brand_spec["brand"],
        tagline=brand_spec["tagline"],
        ring_theme=theme,
        match_mode=mode,
        rules_summary=base_rules,
        accent=brand_spec["accent"],
        secondary=brand_spec["secondary"],
        spotlight=brand_spec["spotlight"],
        stakes_title=stakes_title,
        short_tag=short_tag,
        belt_kind=belt_kind,
        is_title_match=is_title,
        is_defense=is_def,
        is_career=is_career,
        participants=parts,
    )


# =============================================================================
#  M3: SKY-CLEAR, SKIPPABLE, MODE-AWARE MATCH CARD & RING ENTRANCE SEQUENCE
# =============================================================================

class EntranceSequence:
    """Lightweight pre-match PPV presentation state machine (match_card -> walkout -> bell_ready)."""

    def __init__(self) -> None:
        self.reset()
        self.hero_font = display_font(44)
        self.title_font = display_font(30)
        self.name_font = display_font(24)
        self.sub_font = ui_font(14)
        self.small_font = ui_font(12)
        self.badge_font = ui_font(11)

    def reset(self) -> None:
        self.active: bool = False
        self.finished: bool = False
        self.mode: str = "FULL"  # "FULL" or "SHORT"
        self.phase: str = "idle"  # "match_card", "walkout", "bell_ready", "done"
        self.phase_timer: float = 0.0
        self.total_timer: float = 0.0
        self.ctx: EventContext | None = None
        self.reduced_motion: bool = False
        self.waves: list[dict[str, Any]] = []
        self.wave_idx: int = 0
        self._wave_cue_fired: bool = False
        self._bell_fired: bool = False
        self.crowd_excitement: float = 0.0
        self._saved_ring_state: list[tuple[float, float, float, str, str]] = []

    def begin(
        self,
        sim,
        cfg: dict[str, Any],
        mode: str = "FULL",
        career_state=None,
        sfx=None,
        reduced_motion: bool = False,
    ) -> EventContext:
        """Start a clean pre-match sequence WITHOUT mutating authoritative match simulation state."""
        self.reset()
        self.active = True
        self.mode = "SHORT" if str(mode).upper() == "SHORT" else "FULL"
        self.reduced_motion = bool(reduced_motion)
        self.ctx = build_event_context(sim, cfg, career_state=career_state)
        self.phase = "match_card"
        self.phase_timer = 0.0
        self.crowd_excitement = 0.42
        self._build_walkout_waves()
        if sfx is not None:
            sfx.set_mode("match")
            sfx.play("ui_start_match")
            sfx.play_crowd_pop(0.55)
            if self.ctx.match_mode in ("SINGLES", "TAG TEAM", "NO DQ", "STEEL CAGE", "TRIPLE THREAT", "FATAL 4-WAY"):
                sfx.play("announcer_one_fall")
        return self.ctx

    def _build_walkout_waves(self) -> None:
        self.waves = []
        if self.ctx is None:
            return
        parts = self.ctx.participants
        m = self.ctx.match_mode

        if self.mode == "SHORT":
            # Single fast combined arena spotlight roll-call wave!
            self.waves.append({
                "kind": "group",
                "title": self.ctx.stakes_title or self.ctx.brand,
                "subtitle": "  VS  ".join(p["name"] for p in parts[:4]) + (" + MORE" if len(parts) > 4 else ""),
                "color": self.ctx.accent,
                "entries": parts,
                "dur": 1.15,
            })
            return

        if m == "TAG TEAM" and len(parts) >= 4:
            team2 = [p for p in parts if p["team_id"] == 1]
            team1 = [p for p in parts if p["team_id"] == 0]
            self.waves.append({
                "kind": "team",
                "side": "R",
                "badge": "TEAM 2 CHALLENGERS",
                "title": " & ".join(p["name"] for p in team2),
                "subtitle": "  •  ".join(p["finisher"] for p in team2),
                "color": team2[0]["color"],
                "entries": team2,
                "dur": 2.0,
            })
            self.waves.append({
                "kind": "team",
                "side": "L",
                "badge": "TEAM 1 (PLAYER)",
                "title": " & ".join(p["name"] for p in team1),
                "subtitle": "  •  ".join(p["finisher"] for p in team1),
                "color": team1[0]["color"],
                "entries": team1,
                "dur": 2.1,
            })
        elif m == "ROYAL RUMBLE":
            for p in parts[:2]:
                eno = p["entry_no"] or (1 if p is parts[0] else 2)
                self.waves.append({
                    "kind": "solo",
                    "side": "L" if eno == 1 else "R",
                    "badge": f"ROYAL RUMBLE ENTRANT #{eno}" + ("  •  PLAYER" if p["control"] == "P1" else ""),
                    "title": p["name"],
                    "subtitle": f"{p['nickname']}  •  {p['finisher']}  •  {p.get('alignment_label', '')}".rstrip(" •"),
                    "color": p["color"],
                    "entries": [p],
                    "dur": 1.85,
                })
        elif len(parts) >= 3:
            # 3-6 Man Brawl / Triple Threat / Fatal 4-Way: crisp spotlight group showcase!
            self.waves.append({
                "kind": "group",
                "title": f"{len(parts)}-LEGEND {m} SHOWDOWN!",
                "subtitle": "  •  ".join(p["name"] for p in parts),
                "color": self.ctx.accent,
                "entries": parts,
                "dur": 2.35,
            })
        else:
            # Singles / Ladder / Cage / No DQ / Career Title:
            # Authentic wrestling order: Challenger/CPU enters first, Player (or Champion in defense) enters last!
            ordered = list(parts)
            if len(ordered) == 2:
                # Put P2/CPU first, P1 second (unless CPU is defending Champion on final ladder rung -> Champ enters last!)
                if ordered[1]["is_champion"] and not ordered[0]["is_champion"]:
                    ordered = [ordered[0], ordered[1]]
                else:
                    ordered = [ordered[1], ordered[0]]
            for p in ordered:
                side = "L" if p["wrestler_idx"] == 0 else "R"
                if p["is_champion"]:
                    badge = "DEFENDING CHAMPION"
                elif self.ctx.is_title_match:
                    badge = "CHALLENGER" + ("  •  P1" if p["control"] == "P1" else "")
                else:
                    badge = "PLAYER 1" if p["control"] == "P1" else ("PLAYER 2" if p["control"] == "P2" else "OPPONENT")
                self.waves.append({
                    "kind": "solo",
                    "side": side,
                    "badge": badge,
                    "title": p["name"],
                    "subtitle": f"{p['nickname']}  •  {p['finisher']}  •  {p.get('alignment_label', '')}".rstrip(" •"),
                    "color": p["color"],
                    "entries": [p],
                    "dur": 2.05,
                })

    @property
    def match_card_duration(self) -> float:
        return 1.45 if self.mode == "SHORT" else 2.55

    @property
    def bell_ready_duration(self) -> float:
        return 0.35 if self.mode == "SHORT" else 0.55

    def _fire_wave_cue(self, sfx) -> None:
        if self._wave_cue_fired or sfx is None:
            return
        self._wave_cue_fired = True
        wave = self.waves[self.wave_idx] if self.wave_idx < len(self.waves) else None
        is_big = bool(wave and (self.wave_idx == len(self.waves) - 1 or (self.ctx and self.ctx.is_title_match)))
        sfx.play("finisher_ready" if is_big else "ui_confirm")
        wave_align = ""
        if wave and wave.get("kind") == "solo" and wave.get("entries"):
            wave_align = str(wave["entries"][0].get("alignment", "face"))
        if wave_align == "heel":
            sfx.play("crowd_boo")
            sfx.play_crowd_pop(0.55 if is_big else 0.35)
        else:
            sfx.play_crowd_pop(0.88 if is_big else 0.62)
        if wave and wave.get("kind") == "solo" and wave.get("entries") and hasattr(sfx, "play_wrestler_intro"):
            sfx.play_wrestler_intro(str(wave["entries"][0].get("roster_id", "")))
        self.crowd_excitement = 0.88 if is_big else 0.65

    def update(self, dt: float, sfx=None) -> None:
        if not self.active or self.finished:
            return
        self.total_timer += dt
        self.phase_timer += dt
        self.crowd_excitement = max(0.28, self.crowd_excitement - 0.18 * dt)

        if self.phase == "match_card":
            if self.phase_timer >= self.match_card_duration:
                self.phase = "walkout" if self.waves else "bell_ready"
                self.phase_timer = 0.0
                self.wave_idx = 0
                self._wave_cue_fired = False
                if self.phase == "walkout":
                    self._fire_wave_cue(sfx)
        elif self.phase == "walkout":
            if not self._wave_cue_fired:
                self._fire_wave_cue(sfx)
            cur_dur = float(self.waves[self.wave_idx]["dur"]) if self.wave_idx < len(self.waves) else 1.0
            if self.phase_timer >= cur_dur:
                self.wave_idx += 1
                self.phase_timer = 0.0
                self._wave_cue_fired = False
                if self.wave_idx >= len(self.waves):
                    self.phase = "bell_ready"
                    self.crowd_excitement = 0.92
                else:
                    self._fire_wave_cue(sfx)
        elif self.phase == "bell_ready":
            if self.phase_timer >= self.bell_ready_duration:
                self.finished = True
                self.phase = "done"

    def advance_or_skip(self, full_skip: bool = False, sfx=None) -> None:
        """Advance one presentation phase or skip directly to the opening bell cleanly."""
        if not self.active or self.finished:
            return
        if full_skip:
            self.finished = True
            self.phase = "done"
            return
        if self.phase == "match_card":
            if self.waves:
                self.phase = "walkout"
                self.phase_timer = 0.0
                self.wave_idx = 0
                self._wave_cue_fired = False
                self._fire_wave_cue(sfx)
            else:
                self.finished = True
                self.phase = "done"
        elif self.phase == "walkout":
            self.wave_idx += 1
            self.phase_timer = 0.0
            self._wave_cue_fired = False
            if self.wave_idx >= len(self.waves):
                self.finished = True
                self.phase = "done"
            else:
                self._fire_wave_cue(sfx)
        else:
            self.finished = True
            self.phase = "done"

    def complete_to_bell(self, sfx) -> None:
        """Finalize entrance into active match and fire EXACTLY ONE opening bell."""
        self.active = False
        self.finished = True
        self.phase = "done"
        if not self._bell_fired and sfx is not None:
            self._bell_fired = True
            sfx.set_mode("match")
            sfx.play_bell_start()
            sfx.play_crowd_pop(0.75)

    def abort(self, sfx=None) -> None:
        """Cancel entrance cleanly if player exits before bell."""
        self.active = False
        self.finished = False
        self.phase = "idle"
        self._bell_fired = False
        self.crowd_excitement = 0.0

    # -------------------------------------------------------------------------
    #  RENDERING: MATCH CARD + ARENA SPOTLIGHT WALKOUT + BELL READY
    # -------------------------------------------------------------------------

    def _draw_match_card(self, surf: pygame.Surface, portraits: dict[str, pygame.Surface]) -> None:
        assert self.ctx is not None
        ctx = self.ctx
        draw_backdrop(surf, ctx.accent, self.total_timer, self.reduced_motion)

        # Arena spotlight cones behind the card
        beam = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
        sway = 0.0 if self.reduced_motion else math.sin(self.total_timer * 2.2) * 32.0
        for cx0, c in ((260, (*ctx.secondary, 16)), (640, (*ctx.accent, 20)), (1020, (*ctx.spotlight, 16))):
            pygame.draw.polygon(beam, c, [(int(cx0 + sway), 0), (int(cx0 - 220), WINDOW_H), (int(cx0 + 220), WINDOW_H)])
        surf.blit(beam, (0, 0))

        # Show branding header: tracked tagline over a big italic brand
        tg = tracked(f"{ctx.tagline}   /   ARENA: {ctx.ring_theme}".upper(), 11, (200, 202, 214), 3)
        surf.blit(tg, (WINDOW_W // 2 - tg.get_width() // 2, 14))
        bt = _render_fit(display_font(56), ctx.brand.upper(), (255, 255, 255), WINDOW_W - 200)
        surf.blit(bt, (WINDOW_W // 2 - bt.get_width() // 2, 30))
        ul = pygame.Rect(WINDOW_W // 2 - min(bt.get_width(), 600) // 2, 30 + bt.get_height() + 2, min(bt.get_width(), 600), 5)
        draw_slant(surf, ul, ctx.accent, 3)

        # Championship stakes / stipulation bar with belts
        st_bar = pygame.Rect(140, 120, WINDOW_W - 280, 62 if ctx.belt_kind else 46)
        draw_slant(surf, st_bar, (8, 8, 12), 18, alpha=225)
        draw_slant(surf, pygame.Rect(st_bar.x, st_bar.bottom - 4, st_bar.w - 4, 4), THEME["gold"] if ctx.belt_kind else ctx.accent, 2)
        if ctx.belt_kind:
            draw_championship_belt(surf, pygame.Rect(st_bar.x + 26, st_bar.y + 6, 116, 48), ctx.belt_kind, unlocked=True)
            draw_championship_belt(surf, pygame.Rect(st_bar.right - 142, st_bar.y + 6, 116, 48), ctx.belt_kind, unlocked=True)
        st_lbl = _render_fit(self.title_font, ctx.stakes_title.upper(), THEME["gold"] if ctx.belt_kind else (255, 255, 255), st_bar.w - (310 if ctx.belt_kind else 60))
        surf.blit(st_lbl, (st_bar.centerx - st_lbl.get_width() // 2, st_bar.centery - st_lbl.get_height() // 2 - 1))

        # Matchup showcase
        parts = ctx.participants
        card_y = st_bar.bottom + 22
        if ctx.match_mode == "TAG TEAM" and len(parts) >= 4:
            self._draw_tag_matchup_cards(surf, portraits, parts, card_y)
        elif len(parts) <= 2:
            self._draw_1v1_matchup_cards(surf, portraits, parts, card_y, is_rumble=(ctx.match_mode == "ROYAL RUMBLE"))
        else:
            self._draw_multiman_matchup_cards(surf, portraits, parts, card_y)

        # Official rules strip
        text_plate(surf, ctx.rules_summary.upper(), self.small_font, WINDOW_W // 2, WINDOW_H - 92, (236, 236, 242), ctx.accent, tag="RULES", height=30)
        draw_prompt_bar(surf, _prompt_pairs([("A", "ENTER", "ADVANCE"), ("START", "ESC", "SKIP TO BELL")]))

    def _draw_1v1_matchup_cards(self, surf, portraits, parts, y0: int, is_rumble: bool = False) -> None:
        cw, ch = 400, 360
        left_x, right_x = 140, WINDOW_W - 140 - cw
        for idx, (p, bx) in enumerate(zip(parts[:2], (left_x, right_x))):
            rect = pygame.Rect(bx, y0, cw, ch)
            _portrait_tile(surf, rect, p["color"], portraits.get(p["roster_id"]), 196, 14)
            role_s = (
                f"ENTRANT #{p['entry_no'] or (idx + 1)}" if is_rumble
                else ("CHAMPION" if p["is_champion"] else ("PLAYER 1" if p["control"] == "P1" else ("PLAYER 2" if p["control"] == "P2" else "CHALLENGER")))
            )
            tag_bg = THEME["gold"] if p["is_champion"] else (THEME["accent"] if p["control"] in ("P1", "P2") else (70, 72, 86))
            _role_tag(surf, role_s, rect.x + 18, rect.y + 226, tag_bg)
            nt = _render_fit(self.hero_font, p["name"].upper(), (255, 255, 255), cw - 36)
            surf.blit(nt, (rect.x + 18, rect.y + 248))
            st = _render_fit(self.sub_font, p["nickname"].upper(), p["color"], cw - 36)
            surf.blit(st, (rect.x + 20, rect.y + 300))
            ft = _render_fit(self.small_font, f"FINISHER  /  {p['finisher']}".upper(), (196, 198, 210), cw - 36)
            surf.blit(ft, (rect.x + 20, rect.y + 324))

        _vs_emblem(surf, WINDOW_W // 2, y0 + ch // 2 - 10, self.ctx.accent if self.ctx else THEME["accent"])
        if is_rumble:
            rt = tracked("+ THE REST OF THE FIELD", 12, THEME["gold"], 2)
            surf.blit(rt, (WINDOW_W // 2 - rt.get_width() // 2, y0 + ch // 2 + 70))

    def _draw_tag_matchup_cards(self, surf, portraits, parts, y0: int) -> None:
        teams = ([p for p in parts if p["team_id"] == 0], [p for p in parts if p["team_id"] == 1])
        tw, th = 490, 360
        for ti, (members, bx) in enumerate(zip(teams, (72, WINDOW_W - 72 - tw))):
            tcol = (244, 198, 48) if ti == 0 else (72, 168, 246)
            box = pygame.Rect(bx, y0, tw, th)
            _role_tag(surf, "TEAM 1  /  CORNER A" if ti == 0 else "TEAM 2  /  CORNER B", box.x, box.y, tcol)
            for mi, p in enumerate(members[:2]):
                tr = pygame.Rect(box.x + mi * (tw // 2 + 4), box.y + 28, tw // 2 - 4, th - 28)
                _portrait_tile(surf, tr, p["color"], portraits.get(p["roster_id"]), 150, 12)
                _role_tag(surf, "LEGAL START" if mi == 0 else "APRON", tr.x + 12, tr.y + 172, THEME["live"] if mi == 0 else (70, 72, 86))
                nt = _render_fit(self.name_font, p["name"].upper(), (255, 255, 255), tr.w - 24)
                surf.blit(nt, (tr.x + 12, tr.y + 198))
                ft = _render_fit(self.small_font, p["finisher"].upper(), p["color"], tr.w - 24)
                surf.blit(ft, (tr.x + 14, tr.y + 236))
        _vs_emblem(surf, WINDOW_W // 2, y0 + th // 2, self.ctx.accent if self.ctx else THEME["accent"])

    def _draw_multiman_matchup_cards(self, surf, portraits, parts, y0: int) -> None:
        n = len(parts)
        cols = min(3, n)
        rows = math.ceil(n / cols)
        cw = 310 if cols <= 3 else 240
        ch = 160 if rows >= 2 else 320
        gap_x, gap_y = 22, 16
        total_w = cols * cw + (cols - 1) * gap_x
        x0 = WINDOW_W // 2 - total_w // 2
        for idx, p in enumerate(parts):
            r, c = divmod(idx, cols)
            rect = pygame.Rect(x0 + c * (cw + gap_x), y0 + r * (ch + gap_y), cw, ch)
            h_sz = 112 if rows >= 2 else 168
            p_raw = portraits.get(p["roster_id"])
            if rows >= 2:
                draw_vgrad(surf, rect, tuple(min(255, int(v * 0.4) + 12) for v in p["color"][:3]), (10, 10, 14))
                pygame.draw.rect(surf, p["color"], (rect.x, rect.bottom - 5, rect.w, 5))
                pygame.draw.rect(surf, (60, 62, 76), rect, 1)
                if p_raw is not None:
                    surf.blit(pygame.transform.scale(p_raw, (h_sz, h_sz)), (rect.x + 10, rect.centery - h_sz // 2 - 2))
                tx = rect.x + h_sz + 22
                _role_tag(surf, p["control"], tx, rect.y + 20, THEME["accent"] if p["control"] != "CPU" else (70, 72, 86))
                surf.blit(_render_fit(self.name_font, p["name"].upper(), (255, 255, 255), rect.right - tx - 10), (tx, rect.y + 46))
                surf.blit(_render_fit(self.small_font, p["nickname"].upper(), p["color"], rect.right - tx - 10), (tx, rect.y + 82))
                surf.blit(_render_fit(self.small_font, p["finisher"].upper(), (196, 198, 210), rect.right - tx - 10), (tx, rect.y + 104))
            else:
                _portrait_tile(surf, rect, p["color"], p_raw, h_sz, 16)
                nt = _render_fit(self.name_font, p["name"].upper(), (255, 255, 255), cw - 28)
                surf.blit(nt, (rect.x + 14, rect.y + 220))
                ft = _render_fit(self.small_font, p["finisher"].upper(), p["color"], cw - 28)
                surf.blit(ft, (rect.x + 15, rect.y + 260))
            if p["control"] == "P1":
                pygame.draw.rect(surf, (255, 255, 255), rect, 2)

    def _draw_walkout_stage(self, surf: pygame.Surface, fb32: pygame.Surface, sim, portraits: dict[str, pygame.Surface]) -> None:
        """Render live 32-bit arena + sweeping PPV spotlights + animated wrestler walkout/taunt + nameplate."""
        assert self.ctx is not None
        ctx = self.ctx

        # Render live arena background (ropes, cage, crowd) onto 640x360 framebuffer
        sim.ring.draw_back_32(fb32, crowd_fx=sim.crowd_fx)
        sim.ring.draw_cage_back_32(fb32)

        wave = self.waves[min(self.wave_idx, len(self.waves) - 1)] if self.waves else None
        if wave is not None and self.phase == "walkout":
            dur = max(0.3, float(wave["dur"]))
            prog = max(0.0, min(1.0, self.phase_timer / dur))
            entries = wave["entries"]
            for ei, p in enumerate(entries):
                anims = sim.solo_anims.get(p["roster_id"])
                if not anims:
                    continue
                if wave["kind"] == "group":
                    # Show all entrants flexing/taunting across the ring in unison!
                    w_obj = sim.wrestlers[p["wrestler_idx"]] if p["wrestler_idx"] < len(sim.wrestlers) else None
                    wx = w_obj.x if w_obj is not None else (380.0 + ei * 105.0)
                    wy = w_obj.y if w_obj is not None else 380.0
                    fac = w_obj.facing if w_obj is not None else ("R" if wx < 640.0 else "L")
                    pose_k = "celebrate" if (p["is_champion"] and "celebrate" in anims) else ("taunt" if "taunt" in anims else "idle")
                else:
                    side = wave.get("side", "L")
                    start_x = 270.0 if side == "L" else 1010.0
                    end_x = (540.0 - ei * 86.0) if side == "L" else (740.0 + ei * 86.0)
                    wy = 374.0 + ei * 18.0
                    fac = "R" if side == "L" else "L"
                    walk_p = min(1.0, prog / 0.56)
                    wx = start_x + (end_x - start_x) * walk_p
                    if walk_p < 1.0:
                        pose_k = "walk" if "walk" in anims else "idle"
                    elif p["is_champion"] and "celebrate" in anims:
                        pose_k = "celebrate"
                    else:
                        pose_k = "taunt" if "taunt" in anims else ("lift" if "lift" in anims else "idle")

                fl = anims.get(pose_k, anims.get("idle", {})).get(fac, [])
                if not fl:
                    continue
                fi = int(self.total_timer * (9.0 if pose_k == "walk" else 4.5)) % len(fl)
                frame, foot_x = fl[fi]
                sx, sy = int(wx * 0.5), int(wy * 0.5)
                # Grounded contact shadow
                sh = pygame.Surface((46, 10), pygame.SRCALPHA)
                pygame.draw.ellipse(sh, (8, 10, 18, 128), (0, 0, 46, 10))
                fb32.blit(sh, (sx - 23, sy - 5))
                fb32.blit(frame, (sx - foot_x, sy - frame.get_height() + 4))
        else:
            # bell_ready: show everyone in their exact ready opening positions!
            for ent in sorted([sim.ref, *sim.wrestlers], key=lambda e: e.y):
                ent.draw_32(fb32, mat_oy=0.0)

        if sim.match_mode == "LADDER":
            sim.belt.draw_32(fb32)
        sim.ring.draw_front_ropes_32(fb32)
        sim.ring.draw_cage_front_32(fb32)
        sim.ring.draw_announce_table_32(fb32)

        pygame.transform.scale(fb32, (WINDOW_W, WINDOW_H), surf)

        # Sweeping translucent PPV arena spotlights (respects reduced_motion!)
        spot = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
        sway = 0.0 if self.reduced_motion else math.sin(self.total_timer * 3.1) * 90.0
        sp_c = (*ctx.spotlight, 42)
        pygame.draw.polygon(spot, sp_c, [(int(640 + sway * 0.4), 0), (int(440 + sway), WINDOW_H), (int(840 + sway), WINDOW_H)])
        surf.blit(spot, (0, 0))

        # Top-left broadcast bug: accent slab + tracked brand over stakes
        bug = pygame.Rect(22, 16, 380, 46)
        draw_slant(surf, bug, (8, 8, 12), 14, alpha=226)
        draw_slant(surf, pygame.Rect(bug.x, bug.y, 24, bug.h), ctx.accent, 14)
        surf.blit(tracked(ctx.brand.upper()[:40], 11, ctx.accent if sum(ctx.accent) > 200 else (230, 230, 236), 2), (bug.x + 34, bug.y + 6))
        surf.blit(_render_fit(self.sub_font, ctx.stakes_title.upper(), (244, 244, 248), bug.w - 52), (bug.x + 32, bug.y + 22))

        # Lower-third wrestler nameplate (walkout) or RING THE BELL sting
        if self.phase == "walkout" and wave is not None:
            np_w, np_h = 700, 100
            nx = WINDOW_W // 2 - np_w // 2
            ny = WINDOW_H - 160
            wcol = wave["color"]
            draw_slant(surf, pygame.Rect(nx + 6, ny + 6, np_w, np_h), (0, 0, 0), 22, alpha=110)
            draw_slant(surf, pygame.Rect(nx, ny, np_w, np_h), (8, 8, 12), 22, alpha=232)
            draw_slant(surf, pygame.Rect(nx, ny, 36, np_h), wcol, 22)
            draw_slant(surf, pygame.Rect(nx + 26, ny + np_h - 5, np_w - 30, 5), ctx.accent, 2)

            lead_id = wave["entries"][0]["roster_id"] if wave["entries"] else ""
            p_raw = portraits.get(lead_id)
            tx = nx + 50
            if p_raw is not None:
                ps = pygame.transform.scale(p_raw, (82, 82))
                surf.blit(ps, (nx + 40, ny + 9))
                tx = nx + 136

            badge = str(wave.get("badge", ctx.brand)).upper()
            surf.blit(tracked(badge, 11, wcol if sum(wcol[:3]) > 200 else (230, 230, 236), 3), (tx, ny + 10))
            surf.blit(_render_fit(self.hero_font, str(wave["title"]).upper(), (255, 255, 255), np_w - (tx - nx) - 30), (tx, ny + 24))
            surf.blit(_render_fit(self.sub_font, str(wave["subtitle"]).upper(), (196, 198, 210), np_w - (tx - nx) - 30), (tx, ny + 72))
        elif self.phase == "bell_ready":
            headline_plate(surf, "RING THE BELL!", WINDOW_W // 2, WINDOW_H // 2 - 36, 52, ctx.accent)

        draw_prompt_bar(surf, _prompt_pairs([("A", "ENTER", "NEXT ENTRANCE"), ("START", "ESC", "SKIP TO BELL")]))

    def draw(self, surf: pygame.Surface, fb32: pygame.Surface, sim, portraits, font, small_font, big_font) -> None:
        if self.ctx is None:
            return
        if self.phase == "match_card":
            self._draw_match_card(surf, portraits)
        else:
            self._draw_walkout_stage(surf, fb32, sim, portraits)


# =============================================================================
#  M4: COHESIVE PPV POST-MATCH VICTORY & RESULTS OVERLAY
# =============================================================================

class MatchResultsOverlay:
    """Post-match PPV results & celebration panel preserving authoritative outcomes and once-only career saves."""

    def __init__(self) -> None:
        self.reset()
        self.hero_font = display_font(36)
        self.title_font = display_font(28)
        self.row_font = ui_font(15)
        self.small_font = ui_font(12)
        self.badge_font = ui_font(11)

    def reset(self) -> None:
        self.armed: bool = False
        self.visible: bool = False
        self.celebration_timer: float = 0.0
        self.input_guard: float = 0.0
        self.cursor: int = 0
        self.axis_cooldown: float = 0.0
        self.actions: list[tuple[str, str]] = []
        self.ctx: EventContext | None = None
        self.rating: MatchRatingResult | None = None

    def arm_victory(self, sim, ctx: EventContext | None = None) -> None:
        """Arm the post-match celebration hold (~1.55s) before opening the interactive results panel."""
        if self.armed:
            return
        self.armed = True
        self.visible = False
        self.celebration_timer = 0.0
        self.cursor = 0
        self.ctx = ctx
        self.rating = getattr(sim, "last_match_rating", None)
        if self.rating is None:
            self.rating = compute_match_rating(
                sim.telemetry,
                sim.match_elapsed,
                match_mode=sim.match_mode,
                finish_reason=sim.telemetry.finish_reason,
                is_title_match=bool(ctx.is_title_match if ctx is not None else False),
                participants=max(2, len(getattr(sim, "wrestlers", []))),
            )

        _, p1, _, _ = sim.resolve_players()
        if getattr(sim, "tournament_meta", None) is not None:
            self.actions = [
                ("tournament", "CONTINUE TO KOTR BRACKET"),
                ("home", "RETURN TO HOME"),
            ]
        elif getattr(sim, "booking_meta", None) is not None:
            self.actions = [
                ("booking", "CONTINUE TO BOOKING DESK"),
                ("rematch", "REMATCH (EXHIBITION)"),
                ("home", "RETURN TO HOME"),
            ]
        elif getattr(sim, "ppv_meta", None) is not None:
            self.actions = [
                ("ppv_show", "CONTINUE TO PPV CARD"),
                ("rematch", "REMATCH THIS BOUT"),
                ("home", "RETURN TO HOME"),
            ]
        elif sim.career_meta is not None:
            self.actions = [
                ("career", "CONTINUE TO CAREER LADDER"),
                ("rematch", "REMATCH THIS BOUT"),
                ("home", "RETURN TO HOME"),
            ]
        elif sim.match_mode == "GAUNTLET" and sim.match.winner is p1:
            self.actions = [
                ("next_gauntlet", f"NEXT CHALLENGER (STREAK #{sim.gauntlet_streak + 1})"),
                ("rematch", "RESTART GAUNTLET"),
                ("setup", "MATCH SETUP"),
                ("home", "RETURN TO HOME"),
            ]
        else:
            self.actions = [
                ("rematch", "REMATCH"),
                ("setup", "CHANGE MATCH / ROSTER"),
                ("home", "RETURN TO HOME"),
            ]

    def force_show(self) -> None:
        if not self.armed:
            return
        if not self.visible:
            self.visible = True
            self.input_guard = 0.18

    def update(self, dt: float, pad1=None, sfx=None) -> None:
        if not self.armed:
            return
        if not self.visible:
            self.celebration_timer += dt
            if self.celebration_timer >= 2.05:
                self.visible = True
                self.input_guard = 0.45
            return
        if self.input_guard > 0.0:
            self.input_guard = max(0.0, self.input_guard - dt)
        if self.axis_cooldown > 0.0:
            self.axis_cooldown = max(0.0, self.axis_cooldown - dt)
        if pad1 is not None and self.axis_cooldown <= 0.0 and self.actions:
            dx, dy = read_menu_pad_dir(pad1)
            step = dx if abs(dx) >= abs(dy) else dy
            if step != 0:
                self.cursor = (self.cursor + step) % len(self.actions)
                if sfx is not None:
                    sfx.play("ui_move")
                self.axis_cooldown = 0.20

    def handle_key(self, key: int) -> str:
        if not self.visible or self.input_guard > 0.0 or not self.actions:
            return ""
        if key in (pygame.K_LEFT, pygame.K_a, pygame.K_UP, pygame.K_w):
            self.cursor = (self.cursor - 1) % len(self.actions)
            return "move"
        if key in (pygame.K_RIGHT, pygame.K_d, pygame.K_DOWN, pygame.K_s, pygame.K_TAB):
            self.cursor = (self.cursor + 1) % len(self.actions)
            return "move"
        if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
            return self.actions[self.cursor][0]
        if key == pygame.K_r:
            return "rematch"
        if key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            for pref in ("tournament", "booking", "ppv_show", "career"):
                if any(a[0] == pref for a in self.actions):
                    return pref
            return "setup"
        return ""

    def handle_pad_button(self, act_pad: str) -> str:
        if not self.visible or self.input_guard > 0.0 or not self.actions:
            return ""
        if act_pad in ("A", "START"):
            return self.actions[self.cursor][0]
        if act_pad in ("B", "BACK"):
            for pref in ("tournament", "booking", "ppv_show", "career"):
                if any(a[0] == pref for a in self.actions):
                    return pref
            return "setup"
        return ""

    def draw(
        self,
        surf: pygame.Surface,
        portraits: dict[str, pygame.Surface],
        sim,
        career_state=None,
        career_outcome: dict[str, Any] | None = None,
    ) -> None:
        if not self.visible or not sim.match.is_victory:
            return

        winner = sim.match.winner
        ctx = self.ctx or build_event_context(sim, {"match_mode": sim.match_mode, "ring_theme": sim.ring_theme}, career_state=career_state)

        # Keep the celebrating wrestler visible behind a dark broadcast vignette
        dim = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 150))
        surf.blit(dim, (0, 0))

        pw, ph = 900, 520
        panel = pygame.Rect(WINDOW_W // 2 - pw // 2, WINDOW_H // 2 - ph // 2 - 6, pw, ph)
        modal_box(surf, panel, ctx.accent, alpha=238)

        headline = "MATCH RESULT"
        if career_outcome is not None:
            if career_outcome.get("triple_crown"):
                headline = "TRIPLE CROWN WWF CHAMPION!"
            elif career_outcome.get("double_champion"):
                headline = "DOUBLE CHAMPION CROWNED!"
            elif career_outcome.get("crowned_champion"):
                headline = "AND NEW WWF CHAMPION!"
            elif career_outcome.get("defense_won"):
                headline = "AND STILL CHAMPION!"
            elif career_outcome.get("title_lost"):
                headline = "THE TITLE HAS CHANGED HANDS!"
        elif winner is None and "draw" in (sim.telemetry.finish_reason or "").lower():
            headline = "TIME-LIMIT DRAW"
        elif sim.match_mode == "ROYAL RUMBLE":
            headline = "ROYAL RUMBLE WINNER"
        elif sim.match_mode == "LADDER":
            headline = "LADDER MATCH WINNER"

        surf.blit(tracked(f"{ctx.brand}  /  OFFICIAL RESULT".upper(), 11, (190, 192, 204), 3), (panel.x + 26, panel.y + 16))
        ht = _render_fit(self.hero_font, headline, (255, 255, 255), pw - 52)
        surf.blit(ht, (panel.x + 24, panel.y + 30))

        # Winner plate (left): tall portrait tile with WINNER tag
        body_y = panel.y + 84
        w_card = pygame.Rect(panel.x + 24, body_y, 380, 236)
        s_card = pygame.Rect(w_card.right + 20, body_y, pw - w_card.w - 68, 236)
        wcol = winner.color if winner else ctx.accent
        _portrait_tile(surf, pygame.Rect(w_card.x, w_card.y, 150, w_card.h), wcol, portraits.get(winner.roster_id) if winner else None, 136, 12)
        tx = w_card.x + 166
        finish_s = _format_finish_method(sim.telemetry.finish_reason, sim.match_mode)
        if winner is not None:
            ent = ROSTER_BY_ID.get(winner.roster_id, ROSTER[0])
            _role_tag(surf, "WINNER", tx, w_card.y + 4, THEME["gold"])
            w_label = winner.name
            if sim.match_mode == "TAG TEAM":
                mates = [w.name for w in sim.wrestlers if w.team_id == winner.team_id]
                w_label = " & ".join(mates)
            surf.blit(_render_fit(self.title_font, w_label.upper(), (255, 255, 255), w_card.right - tx), (tx, w_card.y + 30))
            surf.blit(_render_fit(self.small_font, ent["nickname"].upper(), wcol, w_card.right - tx), (tx, w_card.y + 68))
            surf.blit(tracked("METHOD", 10, (150, 152, 166), 2), (tx, w_card.y + 96))
            surf.blit(_render_fit(self.row_font, finish_s.upper(), THEME["live"], w_card.right - tx), (tx, w_card.y + 110))
        else:
            _role_tag(surf, "NO CONTEST", tx, w_card.y + 4, (70, 72, 86))
            surf.blit(self.title_font.render("DRAW", True, (255, 255, 255)), (tx, w_card.y + 30))
            surf.blit(_render_fit(self.small_font, finish_s.upper(), (196, 198, 210), w_card.right - tx), (tx, w_card.y + 72))

        if ctx.belt_kind:
            belt_ok = True
            if career_outcome is not None and not career_outcome.get("won", True):
                belt_ok = False
            draw_championship_belt(surf, pygame.Rect(tx - 6, w_card.bottom - 76, 210, 60), ctx.belt_kind, unlocked=belt_ok)
        else:
            st_l = _render_fit(self.small_font, f"{sim.match_mode}  /  {sim.ring_theme}".upper(), (176, 178, 192), w_card.right - tx)
            surf.blit(st_l, (tx, w_card.bottom - 30))

        # Match statistics (right): tracked header + zebra rows
        surf.blit(tracked("MATCH STATS", 11, ctx.accent if sum(ctx.accent) > 200 else (230, 230, 236), 3), (s_card.x, s_card.y + 4))
        telem = sim.telemetry.summary()
        mins = int(sim.match_elapsed // 60)
        secs = int(sim.match_elapsed % 60)
        stat_rows: list[tuple[str, str]] = [
            ("MATCH TIME", f"{mins:02d}:{secs:02d}"),
            ("ARENA / MODE", f"{sim.ring_theme}  •  {sim.match_mode}"),
        ]
        if sim.match_mode == "ROYAL RUMBLE" and winner is not None:
            rst = sim.rumble.stats.get(winner.roster_id, {})
            top_n, top_k = sim.rumble.top_eliminator()
            surv = int(max(0.0, sim.match_elapsed - (rst.get("enter_time") or 0.0)))
            stat_rows.extend([
                ("WINNER ENTRY #", f"#{rst.get('entry_no', 1)}   (SURVIVED {surv // 60:02d}:{surv % 60:02d})"),
                ("WINNER ELIMINATIONS", f"{rst.get('eliminations', 0)}"),
                ("MOST ELIMINATIONS", f"{top_n} ({top_k})"),
                ("TOTAL ELIMINATED", f"{sim.rumble.eliminations_total} / {max(1, sim.rumble.size - 1)}"),
            ])
        else:
            hit_pct = int(round(telem["hit_rate"] * 100.0))
            stat_rows.extend([
                ("STRIKES LANDED", f"{telem['strikes_landed']} / {telem['strikes_started']}  ({hit_pct}%)"),
                ("GRAPPLES / REVERSALS", f"{telem['grapples_started']}  •  {telem['grapple_reversals']} REV"),
                ("PINS / KICK-OUTS", f"{telem['pins_started']}  •  {telem['pin_kickouts']} KICK-OUTS"),
                ("ROPE BREAKS", f"{telem['rope_breaks']}"),
            ])

        sy = s_card.y + 26
        row_h = 34
        for ri, (k_s, v_s) in enumerate(stat_rows):
            rr = pygame.Rect(s_card.x, sy, s_card.w, row_h - 4)
            zebra = pygame.Surface(rr.size, pygame.SRCALPHA)
            zebra.fill((255, 255, 255, 12 if ri % 2 == 0 else 5))
            surf.blit(zebra, rr.topleft)
            kt = self.small_font.render(k_s, True, (150, 152, 166))
            surf.blit(kt, (rr.x + 10, rr.centery - kt.get_height() // 2))
            vt = _render_fit(self.row_font, v_s.upper(), (246, 246, 250), rr.w - 190)
            surf.blit(vt, (rr.right - 10 - vt.get_width(), rr.centery - vt.get_height() // 2))
            sy += row_h

        # Star rating & moment of the match
        rating = self.rating or compute_match_rating(
            sim.telemetry,
            sim.match_elapsed,
            match_mode=sim.match_mode,
            finish_reason=sim.telemetry.finish_reason,
            is_title_match=ctx.is_title_match,
            participants=max(2, len(getattr(sim, "wrestlers", []))),
        )
        rate_r = pygame.Rect(panel.x + 24, w_card.bottom + 14, pw - 48, 60)
        is_classic = rating.stars >= 4.0
        draw_slant(surf, rate_r, (0, 0, 0), 14, alpha=150)
        draw_slant(surf, pygame.Rect(rate_r.x, rate_r.bottom - 3, rate_r.w - 2, 3), THEME["gold"] if is_classic else (70, 72, 86), 1)
        surf.blit(tracked("MATCH RATING", 10, (150, 152, 166), 2), (rate_r.x + 24, rate_r.y + 6))
        star_w = draw_star_rating(surf, rate_r.x + 24, rate_r.y + 24, rating.stars, star_sz=24, gap=5)
        grade_s = f"{rating.stars_text}   {rating.grade}  ({rating.score_pct}%)".upper()
        gt = _render_fit(self.title_font, grade_s, THEME["gold"] if is_classic else (246, 246, 250), 330)
        surf.blit(gt, (rate_r.x + 40 + star_w, rate_r.y + 14))
        mx = rate_r.x + 40 + star_w + gt.get_width() + 24
        surf.blit(tracked("MOMENT OF THE MATCH", 10, (150, 152, 166), 2), (mx, rate_r.y + 8))
        mom_t = _render_fit(self.small_font, str(rating.moment_of_match).upper(), (236, 236, 242), max(40, rate_r.right - mx - 20))
        surf.blit(mom_t, (mx, rate_r.y + 28))

        # Career progression / save-error strip
        strip_r = pygame.Rect(panel.x + 24, rate_r.bottom + 10, pw - 48, 30)
        save_err = getattr(career_state, "last_save_error", "") if career_state is not None else ""
        if save_err and sim.career_meta is not None:
            sc, msg, mc = THEME["danger"], f"CAREER SAVE ERROR: {save_err}", (255, 212, 198)
        elif career_outcome is not None and career_state is not None:
            sc, msg, mc = THEME["gold"], f"{career_outcome.get('message', '')}   |   RECORD: {career_state.wins}W-{career_state.losses}L", (255, 255, 255)
        else:
            sc, msg, mc = ctx.accent, f"{ctx.stakes_title}  •  THANK YOU FOR WATCHING {ctx.brand}!", (206, 208, 220)
        draw_slant(surf, pygame.Rect(strip_r.x, strip_r.y, 10, strip_r.h), sc, 6)
        mt = _render_fit(self.small_font, msg.upper(), mc, strip_r.w - 30)
        surf.blit(mt, (strip_r.x + 22, strip_r.centery - mt.get_height() // 2))

        # Next-action buttons
        n_act = len(self.actions)
        btn_y = strip_r.bottom + 12
        gap = 14
        btn_w = (pw - 48 - (n_act - 1) * gap) // max(1, n_act)
        for idx, (aid, label) in enumerate(self.actions):
            br = pygame.Rect(panel.x + 24 + idx * (btn_w + gap), btn_y, btn_w, 42)
            option_row(surf, br, label, idx == self.cursor, ctx.accent, self.row_font)

        if INPUT.device == "pad":
            draw_prompt_bar(surf, [("D-PAD", "CHOOSE"), ("A", "CONFIRM"), ("B", "BACK")])
        else:
            draw_prompt_bar(surf, [("LEFT / RIGHT", "CHOOSE"), ("ENTER", "CONFIRM"), ("R", "REMATCH")])
