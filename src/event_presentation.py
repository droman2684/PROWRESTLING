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
    "ROYAL RUMBLE": f"{len(ROSTER)} LEGENDS  •  MAX 6 IN RING  •  OVER-THE-TOP-ROPE ELIMINATION  •  LAST LEGEND WINS",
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
    elif mode == "LADDER":
        stakes_title = "LADDER MATCH FOR CHAMPIONSHIP GOLD!"
        belt_kind = "IC"
        is_title = True
    elif mode == "ROYAL RUMBLE":
        stakes_title = f"{len(ROSTER)}-LEGEND ROYAL RUMBLE MAIN EVENT"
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
        self.hero_font = pygame.font.SysFont("impact", 40)
        self.title_font = pygame.font.SysFont("segoeui", 22, bold=True)
        self.name_font = pygame.font.SysFont("segoeui", 20, bold=True)
        self.sub_font = pygame.font.SysFont("segoeui", 14, bold=True)
        self.small_font = pygame.font.SysFont("segoeui", 12, bold=True)
        self.badge_font = pygame.font.SysFont("segoeui", 11, bold=True)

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
        surf.fill((9, 12, 20))

        # Dramatic PPV arena spotlight cones behind match card
        beam = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
        sway = 0.0 if self.reduced_motion else math.sin(self.total_timer * 2.2) * 32.0
        for cx0, c in ((260, (*ctx.secondary, 30)), (640, (*ctx.accent, 34)), (1020, (*ctx.spotlight, 28))):
            pygame.draw.polygon(beam, c, [(int(cx0 + sway), 0), (int(cx0 - 220), WINDOW_H), (int(cx0 + 220), WINDOW_H)])
        surf.blit(beam, (0, 0))

        # Top PPV Show Branding Header
        pygame.draw.rect(surf, (8, 10, 18), (0, 0, WINDOW_W, 114))
        pygame.draw.line(surf, ctx.accent, (0, 114), (WINDOW_W, 114), 4)
        pygame.draw.line(surf, ctx.secondary, (0, 119), (WINDOW_W, 119), 2)

        b_sh = self.hero_font.render(ctx.brand, True, (14, 12, 8))
        b_fg = self.hero_font.render(ctx.brand, True, ctx.accent)
        surf.blit(b_sh, (WINDOW_W // 2 - b_fg.get_width() // 2 + 3, 14 + 3))
        surf.blit(b_fg, (WINDOW_W // 2 - b_fg.get_width() // 2, 14))
        tag_s = self.sub_font.render(f"{ctx.tagline}   •   ARENA: {ctx.ring_theme}", True, (212, 226, 244))
        surf.blit(tag_s, (WINDOW_W // 2 - tag_s.get_width() // 2, 68))

        # Championship Stakes / Stipulation Banner (with custom Winged Eagle / IC Belt art!)
        st_bar = pygame.Rect(140, 134, WINDOW_W - 280, 62 if ctx.belt_kind else 44)
        pygame.draw.rect(surf, (16, 20, 34), st_bar, border_radius=8)
        pygame.draw.rect(surf, ctx.accent, st_bar, 2, border_radius=8)
        if ctx.belt_kind:
            draw_championship_belt(surf, pygame.Rect(st_bar.x + 18, st_bar.y + 7, 116, 48), ctx.belt_kind, unlocked=True)
            draw_championship_belt(surf, pygame.Rect(st_bar.right - 134, st_bar.y + 7, 116, 48), ctx.belt_kind, unlocked=True)
        st_lbl = _render_fit(self.title_font, ctx.stakes_title, (255, 240, 128), st_bar.w - (290 if ctx.belt_kind else 40))
        surf.blit(st_lbl, (st_bar.centerx - st_lbl.get_width() // 2, st_bar.centery - st_lbl.get_height() // 2))

        # Matchup Portrait Showcase
        parts = ctx.participants
        card_y = st_bar.bottom + 24
        if ctx.match_mode == "TAG TEAM" and len(parts) >= 4:
            self._draw_tag_matchup_cards(surf, portraits, parts, card_y)
        elif len(parts) <= 2:
            self._draw_1v1_matchup_cards(surf, portraits, parts, card_y, is_rumble=(ctx.match_mode == "ROYAL RUMBLE"))
        else:
            self._draw_multiman_matchup_cards(surf, portraits, parts, card_y)

        # Official Rules Strip + Skip Prompt
        rules_r = pygame.Rect(110, WINDOW_H - 96, WINDOW_W - 220, 38)
        pygame.draw.rect(surf, (14, 18, 30), rules_r, border_radius=6)
        pygame.draw.rect(surf, (68, 82, 114), rules_r, 1, border_radius=6)
        rt = _render_fit(self.sub_font, ctx.rules_summary, (226, 236, 248), rules_r.w - 24)
        surf.blit(rt, (rules_r.centerx - rt.get_width() // 2, rules_r.centery - rt.get_height() // 2))

        sk = self.small_font.render("A / ENTER: ADVANCE   |   START / ESC: SKIP DIRECTLY TO BELL", True, (255, 232, 98))
        surf.blit(sk, (WINDOW_W // 2 - sk.get_width() // 2, WINDOW_H - 38))

    def _draw_1v1_matchup_cards(self, surf, portraits, parts, y0: int, is_rumble: bool = False) -> None:
        cw, ch = 410, 338
        left_x, right_x = 128, WINDOW_W - 128 - cw
        for idx, (p, bx) in enumerate(zip(parts[:2], (left_x, right_x))):
            rect = pygame.Rect(bx, y0, cw, ch)
            pygame.draw.rect(surf, (18, 22, 36), rect, border_radius=10)
            pygame.draw.rect(surf, p["color"], rect, 3, border_radius=10)
            p_raw = portraits.get(p["roster_id"])
            if p_raw is not None:
                ps = pygame.transform.scale(p_raw, (186, 186))
                pbox = pygame.Rect(rect.centerx - 93, rect.y + 22, 186, 186)
                pygame.draw.rect(surf, (10, 12, 20), pbox.inflate(6, 6), border_radius=8)
                surf.blit(ps, pbox.topleft)
                pygame.draw.rect(surf, p["color"], pbox.inflate(6, 6), 2, border_radius=8)

            role_s = (
                f"ENTRANT #{p['entry_no'] or (idx + 1)}" if is_rumble
                else ("CHAMPION" if p["is_champion"] else ("PLAYER 1" if p["control"] == "P1" else ("PLAYER 2" if p["control"] == "P2" else "CHALLENGER")))
            )
            rb = self.badge_font.render(role_s, True, (14, 14, 20))
            rp = pygame.Rect(rect.centerx - rb.get_width() // 2 - 10, rect.y + 218, rb.get_width() + 20, 20)
            pygame.draw.rect(surf, (252, 214, 58) if (p["is_champion"] or p["control"] == "P1") else p["color"], rp, border_radius=4)
            surf.blit(rb, (rp.x + 10, rp.y + 2))

            nt = _render_fit(self.title_font, p["name"], (252, 252, 255), cw - 28)
            surf.blit(nt, (rect.centerx - nt.get_width() // 2, rect.y + 246))
            st = _render_fit(self.sub_font, p["nickname"], p["color"], cw - 28)
            surf.blit(st, (rect.centerx - st.get_width() // 2, rect.y + 278))
            ft = _render_fit(self.small_font, f"FINISHER: {p['finisher']}", (202, 216, 236), cw - 28)
            surf.blit(ft, (rect.centerx - ft.get_width() // 2, rect.y + 304))

        # Bold VS emblem dead-center
        vs_r = pygame.Rect(WINDOW_W // 2 - 48, y0 + ch // 2 - 42, 96, 84)
        pygame.draw.ellipse(surf, (14, 16, 28), vs_r)
        pygame.draw.ellipse(surf, self.ctx.accent if self.ctx else (255, 214, 58), vs_r, 3)
        vt = self.hero_font.render("VS", True, (255, 236, 108))
        surf.blit(vt, (vs_r.centerx - vt.get_width() // 2, vs_r.centery - vt.get_height() // 2 - 2))
        if is_rumble:
            rt = self.badge_font.render(f"+ {max(0, len(ROSTER) - 2)} MORE LEGENDS!", True, (255, 224, 96))
            surf.blit(rt, (WINDOW_W // 2 - rt.get_width() // 2, vs_r.bottom + 14))

    def _draw_tag_matchup_cards(self, surf, portraits, parts, y0: int) -> None:
        teams = ([p for p in parts if p["team_id"] == 0], [p for p in parts if p["team_id"] == 1])
        tw, th = 490, 344
        for ti, (members, bx) in enumerate(zip(teams, (72, WINDOW_W - 72 - tw))):
            box = pygame.Rect(bx, y0, tw, th)
            tcol = (244, 198, 48) if ti == 0 else (72, 168, 246)
            pygame.draw.rect(surf, (18, 22, 36), box, border_radius=10)
            pygame.draw.rect(surf, tcol, box, 3, border_radius=10)
            hdr = self.title_font.render("TEAM 1 (CORNER A)" if ti == 0 else "TEAM 2 (CORNER B)", True, tcol)
            surf.blit(hdr, (box.centerx - hdr.get_width() // 2, box.y + 12))
            for mi, p in enumerate(members[:2]):
                mx = box.x + 22 + mi * 230
                my = box.y + 52
                p_raw = portraits.get(p["roster_id"])
                if p_raw is not None:
                    ps = pygame.transform.scale(p_raw, (156, 156))
                    pbox = pygame.Rect(mx + 30, my, 156, 156)
                    pygame.draw.rect(surf, (10, 12, 20), pbox.inflate(4, 4), border_radius=6)
                    surf.blit(ps, pbox.topleft)
                    pygame.draw.rect(surf, p["color"], pbox.inflate(4, 4), 2, border_radius=6)
                role_s = "LEGAL START" if mi == 0 else "APRON PARTNER"
                surf.blit(self.badge_font.render(role_s, True, (118, 238, 162) if mi == 0 else (164, 182, 208)), (mx + 56, my + 166))
                nt = _render_fit(self.name_font, p["name"], (252, 252, 255), 216)
                surf.blit(nt, (mx + 108 - nt.get_width() // 2, my + 186))
                ft = _render_fit(self.small_font, p["finisher"], p["color"], 216)
                surf.blit(ft, (mx + 108 - ft.get_width() // 2, my + 216))
        vs_r = pygame.Rect(WINDOW_W // 2 - 42, y0 + th // 2 - 38, 84, 76)
        pygame.draw.ellipse(surf, (14, 16, 28), vs_r)
        pygame.draw.ellipse(surf, self.ctx.accent if self.ctx else (255, 214, 58), vs_r, 3)
        vt = self.hero_font.render("VS", True, (255, 236, 108))
        surf.blit(vt, (vs_r.centerx - vt.get_width() // 2, vs_r.centery - vt.get_height() // 2 - 2))

    def _draw_multiman_matchup_cards(self, surf, portraits, parts, y0: int) -> None:
        n = len(parts)
        cols = min(3, n)
        rows = math.ceil(n / cols)
        cw = 310 if cols <= 3 else 240
        ch = 158 if rows >= 2 else 310
        gap_x, gap_y = 22, 18
        total_w = cols * cw + (cols - 1) * gap_x
        x0 = WINDOW_W // 2 - total_w // 2
        for idx, p in enumerate(parts):
            r, c = divmod(idx, cols)
            bx = x0 + c * (cw + gap_x)
            by = y0 + r * (ch + gap_y)
            rect = pygame.Rect(bx, by, cw, ch)
            pygame.draw.rect(surf, (18, 22, 36), rect, border_radius=8)
            pygame.draw.rect(surf, (255, 218, 68) if p["control"] == "P1" else p["color"], rect, 2, border_radius=8)
            h_sz = 112 if rows >= 2 else 168
            p_raw = portraits.get(p["roster_id"])
            if p_raw is not None:
                ps = pygame.transform.scale(p_raw, (h_sz, h_sz))
                if rows >= 2:
                    surf.blit(ps, (rect.x + 12, rect.centery - h_sz // 2))
                    tx = rect.x + h_sz + 24
                    surf.blit(self.badge_font.render(p["control"], True, (255, 224, 68) if p["control"] != "CPU" else (164, 182, 206)), (tx, rect.y + 24))
                    surf.blit(_render_fit(self.name_font, p["name"], (252, 252, 255), rect.right - tx - 10), (tx, rect.y + 46))
                    surf.blit(_render_fit(self.small_font, p["nickname"], p["color"], rect.right - tx - 10), (tx, rect.y + 78))
                    surf.blit(_render_fit(self.small_font, p["finisher"], (198, 214, 234), rect.right - tx - 10), (tx, rect.y + 102))
                else:
                    surf.blit(ps, (rect.centerx - h_sz // 2, rect.y + 16))
                    nt = _render_fit(self.name_font, p["name"], (252, 252, 255), cw - 20)
                    surf.blit(nt, (rect.centerx - nt.get_width() // 2, rect.y + 196))
                    ft = _render_fit(self.small_font, p["finisher"], p["color"], cw - 20)
                    surf.blit(ft, (rect.centerx - ft.get_width() // 2, rect.y + 228))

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

        # Top-Left Broadcast Bug
        bug = pygame.Rect(20, 16, 360, 44)
        bg_b = pygame.Surface((bug.w, bug.h), pygame.SRCALPHA)
        pygame.draw.rect(bg_b, (10, 14, 24, 224), (0, 0, bug.w, bug.h), border_radius=6)
        surf.blit(bg_b, bug.topleft)
        pygame.draw.rect(surf, ctx.accent, bug, 2, border_radius=6)
        surf.blit(_render_fit(self.sub_font, ctx.brand, ctx.accent, bug.w - 20), (bug.x + 12, bug.y + 4))
        surf.blit(_render_fit(self.small_font, ctx.stakes_title, (232, 240, 250), bug.w - 20), (bug.x + 12, bug.y + 23))

        # Lower-Third PPV Wrestler Nameplate Graphic (Walkout) OR "RING THE BELL!" Sting
        if self.phase == "walkout" and wave is not None:
            np_w, np_h = 680, 96
            nx = WINDOW_W // 2 - np_w // 2
            ny = WINDOW_H - 134
            plate = pygame.Surface((np_w, np_h), pygame.SRCALPHA)
            pygame.draw.rect(plate, (10, 14, 24, 232), (0, 0, np_w, np_h), border_radius=9)
            surf.blit(plate, (nx, ny))
            wcol = wave["color"]
            pygame.draw.rect(surf, wcol, (nx, ny, np_w, np_h), 3, border_radius=9)
            pygame.draw.rect(surf, wcol, (nx + 5, ny + 6, 8, np_h - 12), border_radius=4)

            lead_id = wave["entries"][0]["roster_id"] if wave["entries"] else ""
            p_raw = portraits.get(lead_id)
            tx = nx + 24
            if p_raw is not None:
                ps = pygame.transform.scale(p_raw, (76, 76))
                surf.blit(ps, (nx + 22, ny + 10))
                pygame.draw.rect(surf, wcol, (nx + 22, ny + 10, 76, 76), 2, border_radius=5)
                tx = nx + 112

            badge = wave.get("badge", ctx.brand)
            surf.blit(self.badge_font.render(badge, True, ctx.accent), (tx, ny + 10))
            surf.blit(_render_fit(self.title_font, wave["title"], (252, 252, 255), np_w - (tx - nx) - 20), (tx, ny + 26))
            surf.blit(_render_fit(self.sub_font, wave["subtitle"], (208, 224, 244), np_w - (tx - nx) - 20), (tx, ny + 58))
        elif self.phase == "bell_ready":
            box = pygame.Rect(WINDOW_W // 2 - 220, WINDOW_H // 2 - 46, 440, 92)
            pygame.draw.rect(surf, (12, 16, 28), box, border_radius=12)
            pygame.draw.rect(surf, ctx.accent, box, 3, border_radius=12)
            bt = self.hero_font.render("RING THE BELL!!", True, (255, 238, 108))
            surf.blit(bt, (box.centerx - bt.get_width() // 2, box.centery - bt.get_height() // 2))

        sk = self.small_font.render("A / ENTER: NEXT ENTRANCE   |   START / ESC: SKIP TO BELL", True, (255, 232, 98))
        surf.blit(sk, (WINDOW_W // 2 - sk.get_width() // 2, WINDOW_H - 26))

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
        self.hero_font = pygame.font.SysFont("impact", 34)
        self.title_font = pygame.font.SysFont("segoeui", 20, bold=True)
        self.row_font = pygame.font.SysFont("segoeui", 15, bold=True)
        self.small_font = pygame.font.SysFont("segoeui", 12, bold=True)
        self.badge_font = pygame.font.SysFont("segoeui", 11, bold=True)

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
            for pref in ("tournament", "ppv_show", "career"):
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
            for pref in ("tournament", "ppv_show", "career"):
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

        # Keep celebrating wrestler partially visible behind a sleek dark translucent vignette!
        dim = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
        dim.fill((6, 9, 18, 152))
        surf.blit(dim, (0, 0))

        pw, ph = 840, 504
        panel = pygame.Rect(WINDOW_W // 2 - pw // 2, WINDOW_H // 2 - ph // 2 + 8, pw, ph)
        pygame.draw.rect(surf, (14, 18, 30), panel, border_radius=12)
        pygame.draw.rect(surf, ctx.accent, panel, 3, border_radius=12)

        # Header Ribbon
        hdr_r = pygame.Rect(panel.x + 2, panel.y + 2, pw - 4, 62)
        pygame.draw.rect(surf, (20, 26, 42), hdr_r, border_top_left_radius=10, border_top_right_radius=10)
        pygame.draw.line(surf, ctx.accent, (panel.x, hdr_r.bottom), (panel.right, hdr_r.bottom), 2)

        headline = f"{ctx.brand}  —  OFFICIAL MATCH RESULT"
        if career_outcome is not None:
            if career_outcome.get("triple_crown"):
                headline = "TRIPLE CROWN WWF CHAMPION!!"
            elif career_outcome.get("double_champion"):
                headline = "DOUBLE CHAMPION CROWNED!!"
            elif career_outcome.get("crowned_champion"):
                headline = "NEW WWF CHAMPION CROWNED!!"
            elif career_outcome.get("defense_won"):
                headline = "CHAMPIONSHIP SUCCESSFULLY RETAINED!!"
            elif career_outcome.get("title_lost"):
                headline = "CHAMPIONSHIP CHANGED HANDS!"
        elif winner is None and "draw" in (sim.telemetry.finish_reason or "").lower():
            headline = "BROADWAY TIME-LIMIT DRAW!!"
        elif sim.match_mode == "ROYAL RUMBLE":
            headline = "ROYAL RUMBLE WINNER!!"
        elif sim.match_mode == "LADDER":
            headline = "LADDER MATCH CHAMPION!!"

        ht = _render_fit(self.hero_font, headline, ctx.accent, pw - 44)
        surf.blit(ht, (panel.centerx - ht.get_width() // 2, panel.y + 10))

        # Winner Card (Left) + Match Stats Card (Right)
        body_y = hdr_r.bottom + 14
        w_card = pygame.Rect(panel.x + 22, body_y, 366, 224)
        s_card = pygame.Rect(w_card.right + 18, body_y, pw - w_card.w - 62, 224)
        pygame.draw.rect(surf, (20, 25, 40), w_card, border_radius=8)
        pygame.draw.rect(surf, winner.color if winner else ctx.accent, w_card, 2, border_radius=8)
        pygame.draw.rect(surf, (20, 25, 40), s_card, border_radius=8)
        pygame.draw.rect(surf, (64, 78, 108), s_card, 1, border_radius=8)

        # Winner portrait & identity
        if winner is not None:
            ent = ROSTER_BY_ID.get(winner.roster_id, ROSTER[0])
            p_raw = portraits.get(winner.roster_id)
            if p_raw is not None:
                ps = pygame.transform.scale(p_raw, (112, 112))
                pb = pygame.Rect(w_card.x + 14, w_card.y + 16, 112, 112)
                pygame.draw.rect(surf, (10, 12, 20), pb.inflate(4, 4), border_radius=6)
                surf.blit(ps, pb.topleft)
                pygame.draw.rect(surf, winner.color, pb.inflate(4, 4), 2, border_radius=6)
            tx = w_card.x + 140
            surf.blit(self.badge_font.render("OFFICIAL WINNER", True, ctx.accent), (tx, w_card.y + 18))
            w_label = winner.name
            if sim.match_mode == "TAG TEAM":
                mates = [w.name for w in sim.wrestlers if w.team_id == winner.team_id]
                w_label = " & ".join(mates)
            surf.blit(_render_fit(self.title_font, w_label, (252, 252, 255), w_card.right - tx - 12), (tx, w_card.y + 36))
            surf.blit(_render_fit(self.small_font, ent["nickname"], winner.color, w_card.right - tx - 12), (tx, w_card.y + 68))
            finish_s = _format_finish_method(sim.telemetry.finish_reason, sim.match_mode)
            surf.blit(self.badge_font.render("FINISH:", True, (162, 178, 204)), (tx, w_card.y + 92))
            surf.blit(_render_fit(self.small_font, finish_s, (124, 242, 168), w_card.right - tx - 12), (tx, w_card.y + 108))
        else:
            finish_s = _format_finish_method(sim.telemetry.finish_reason, sim.match_mode)
            surf.blit(self.title_font.render("OFFICIAL DRAW", True, (255, 224, 96)), (w_card.x + 24, w_card.y + 38))
            surf.blit(_render_fit(self.small_font, finish_s, (196, 214, 238), w_card.w - 48), (w_card.x + 24, w_card.y + 74))

        # Championship belt ceremony visual inside winner card when title/ladder is on the line
        if ctx.belt_kind:
            belt_ok = True
            if career_outcome is not None and not career_outcome.get("won", True):
                belt_ok = False
            draw_championship_belt(surf, pygame.Rect(w_card.centerx - 88, w_card.bottom - 72, 176, 56), ctx.belt_kind, unlocked=belt_ok)
        else:
            st_l = _render_fit(self.small_font, f"{sim.match_mode}  •  {sim.ring_theme}", (192, 208, 232), w_card.w - 28)
            surf.blit(st_l, (w_card.centerx - st_l.get_width() // 2, w_card.bottom - 42))

        # Authoritative Match Statistics Panel
        surf.blit(self.row_font.render("OFFICIAL MATCH TELEMETRY", True, ctx.accent), (s_card.x + 16, s_card.y + 12))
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
                ("TOTAL ELIMINATED", f"{sim.rumble.eliminations_total} / 23"),
            ])
        else:
            hit_pct = int(round(telem["hit_rate"] * 100.0))
            stat_rows.extend([
                ("STRIKES LANDED", f"{telem['strikes_landed']} / {telem['strikes_started']}  ({hit_pct}%)"),
                ("GRAPPLES / REVERSALS", f"{telem['grapples_started']}  •  {telem['grapple_reversals']} REV"),
                ("PINS / KICK-OUTS", f"{telem['pins_started']}  •  {telem['pin_kickouts']} KICK-OUTS"),
                ("ROPE BREAKS", f"{telem['rope_breaks']}"),
            ])

        sy = s_card.y + 42
        for k_s, v_s in stat_rows:
            surf.blit(self.small_font.render(k_s, True, (158, 174, 200)), (s_card.x + 16, sy))
            vt = _render_fit(self.small_font, v_s, (244, 248, 255), s_card.w - 178)
            surf.blit(vt, (s_card.x + 168, sy))
            sy += 28

        # RC3 5-Star Classic Match Rating & Moment of the Match Ribbon
        rating = self.rating or compute_match_rating(
            sim.telemetry,
            sim.match_elapsed,
            match_mode=sim.match_mode,
            finish_reason=sim.telemetry.finish_reason,
            is_title_match=ctx.is_title_match,
            participants=max(2, len(getattr(sim, "wrestlers", []))),
        )
        rate_r = pygame.Rect(panel.x + 22, w_card.bottom + 12, pw - 44, 58)
        pygame.draw.rect(surf, (24, 26, 42), rate_r, border_radius=8)
        is_classic = rating.stars >= 4.0
        pygame.draw.rect(surf, (255, 214, 58) if is_classic else (92, 114, 152), rate_r, 2, border_radius=8)

        star_w = draw_star_rating(surf, rate_r.x + 14, rate_r.y + 9, rating.stars, star_sz=18, gap=4)
        grade_s = f"{rating.stars_text} / 5.00   —   {rating.grade}  ({rating.score_pct}%)"
        gt = _render_fit(self.row_font, grade_s, (255, 236, 118) if is_classic else (232, 240, 252), rate_r.w - star_w - 36)
        surf.blit(gt, (rate_r.x + 24 + star_w, rate_r.y + 8))

        mom_s = f"MOMENT OF THE MATCH:  {rating.moment_of_match}"
        mom_t = _render_fit(self.small_font, mom_s, (148, 224, 252), rate_r.w - 28)
        surf.blit(mom_t, (rate_r.x + 14, rate_r.y + 34))

        # Career Progression / Save Error Strip cleanly above action buttons
        strip_y = rate_r.bottom + 10
        strip_r = pygame.Rect(panel.x + 22, strip_y, pw - 44, 32)
        save_err = getattr(career_state, "last_save_error", "") if career_state is not None else ""
        if save_err and sim.career_meta is not None:
            pygame.draw.rect(surf, (62, 18, 22), strip_r, border_radius=6)
            pygame.draw.rect(surf, (244, 88, 76), strip_r, 2, border_radius=6)
            msg = f"CAREER SAVE ERROR: {save_err}"
            mc = (255, 212, 198)
        elif career_outcome is not None and career_state is not None:
            pygame.draw.rect(surf, (22, 30, 46), strip_r, border_radius=6)
            pygame.draw.rect(surf, ctx.accent, strip_r, 1, border_radius=6)
            msg = f"{career_outcome.get('message', '')}   |   RECORD: {career_state.wins}W-{career_state.losses}L"
            mc = (255, 236, 118)
        else:
            pygame.draw.rect(surf, (18, 24, 36), strip_r, border_radius=6)
            pygame.draw.rect(surf, (56, 68, 96), strip_r, 1, border_radius=6)
            msg = f"{ctx.stakes_title}  •  THANK YOU FOR WATCHING {ctx.brand}!"
            mc = (206, 220, 240)
        mt = _render_fit(self.small_font, msg, mc, strip_r.w - 24)
        surf.blit(mt, (strip_r.centerx - mt.get_width() // 2, strip_r.centery - mt.get_height() // 2))

        # Horizontal Next-Action Buttons
        n_act = len(self.actions)
        btn_y = strip_r.bottom + 16
        gap = 14
        btn_w = (pw - 44 - (n_act - 1) * gap) // max(1, n_act)
        for idx, (aid, label) in enumerate(self.actions):
            sel = (idx == self.cursor)
            br = pygame.Rect(panel.x + 22 + idx * (btn_w + gap), btn_y, btn_w, 44)
            bg = (52, 46, 22) if (sel and idx == 0) else ((36, 50, 82) if sel else (22, 26, 40))
            bd = (255, 224, 68) if sel else (56, 68, 96)
            pygame.draw.rect(surf, bg, br, border_radius=7)
            pygame.draw.rect(surf, bd, br, 3 if sel else 1, border_radius=7)
            prefix = "> " if sel else ""
            bt = _render_fit(self.row_font, prefix + label, (255, 242, 138) if sel else (220, 230, 244), btn_w - 18)
            surf.blit(bt, (br.centerx - bt.get_width() // 2, br.centery - bt.get_height() // 2))

        foot = self.small_font.render("LEFT/RIGHT: Choose Next Action   |   A / ENTER: Confirm   |   R: Rematch", True, (162, 178, 202))
        surf.blit(foot, (panel.centerx - foot.get_width() // 2, panel.bottom - 22))
