"""Traditional 32-Bit Arcade Table-Driven Match Setup & 24-Legend Roster Selection Screen.

Step-by-step table flow:
  1. MATCH TYPE   (SINGLES, TAG TEAM, STEEL CAGE, NO DQ, TRIPLE THREAT, FATAL 4-WAY, 6-MAN BRAWL, GAUNTLET)
  2. RING STYLE   (CLASSIC WWF, PPV ARENA, WCW NITRO, RAW ATTITUDE — with live miniature ring swatch!)
  3. PLAYERS      (VS CPU / 2P LOCAL, or in Tag Team: 1P+CPU vs 2 CPU / 2P CO-OP / 2P VERSUS)
  4. GRAPPLE      (MASH / TIMING)
  5+. WRESTLERS   (P1 -> Opponent for 2-man/multi-man; P1 -> Partner 1 -> Opp 1 -> Partner 2 for Tag Team!)
"""

from __future__ import annotations

import math
import os
import pygame

from career_mode import CAREER_LADDER_ORDER, CAREER_LADDERS, draw_championship_belt
from match_rules import CustomRulesModal, MatchRules
from ring import RING_THEMES, RING_THEME_SPECS
from roster import SELECT_ROSTER as ROSTER, ROSTER_BY_ID   # the select grid's legends (3D-only when set)
from rumble_manager import RUMBLE_ENTRY_SLOTS, RUMBLE_INTERVALS, RUMBLE_SIZES, available_rumble_sizes, coerce_rumble_size
from ui_kit import (
    THEME,
    display_font,
    draw_backdrop,
    draw_hgrad,
    draw_panel,
    draw_prompt_bar,
    draw_select_bar,
    draw_slant,
    draw_vgrad,
    font,
    lerp_col,
    render_fit,
    render_spaced,
)

WINDOW_W, WINDOW_H = 1280, 720
MATCH_MODES = (
    "SINGLES",
    "CAREER",
    "TRAINING",
    "TAG TEAM",
    "STEEL CAGE",
    "LADDER",
    "ROYAL RUMBLE",
    "NO DQ",
    "TRIPLE THREAT",
    "FATAL 4-WAY",
    "6-MAN BRAWL",
    "GAUNTLET",
)
MATCH_DESCS: dict[str, str] = {
    "SINGLES": "1 vs 1 Classic • Pinfall, Submission, or 10-Count Out",
    "CAREER": "Climb the WWF Intercontinental, World Heavyweight & Tag Team Ladders!",
    "TRAINING": "1 vs 1 Practice Ring • Dummy Mode (F2) • Reset (F3) • Live Telemetry",
    "TAG TEAM": "2 vs 2 • Apron Recovery, Hot Tags, Pin Saves & Double Teams!",
    "STEEL CAGE": "18-Ft Blue Steel Cage • Pinfall or Submission ONLY (No Escape!)",
    "LADDER": "Carry, Bash, Set Up & Climb the Ladder to Unhook the Gold Belt!",
    "ROYAL RUMBLE": "10, 20 or 30 Legends • Max 6 in Ring • Over-the-Top-Rope Eliminations!",
    "NO DQ": "1 vs 1 Anything Goes • Steel Chair & Announce Table Legal!",
    "TRIPLE THREAT": "3-Way Free-For-All • First Pin or Sub Wins, Break Up Covers!",
    "FATAL 4-WAY": "4-Man Chaos • Multi-Grapples & Constant Pin Break-Ups!",
    "6-MAN BRAWL": "6 Legends in the Ring Simultaneously • Total Arcade Mayhem!",
    "GAUNTLET": "Endless Legend Survival • How Long Can You Keep the Belt?",
}
GRAPPLE_MODES = ("MASH", "TIMING")
TAG_PLAYER_MODES = ("1P + CPU vs 2 CPU", "2P CO-OP vs 2 CPU", "2P VERSUS (TAG)")
SOLO_PLAYER_MODES = ("VS CPU", "2P LOCAL")


def _render_fit(font: pygame.font.Font, text: str, color: tuple[int, int, int], max_w: int) -> pygame.Surface:
    surf = font.render(text, True, color)
    if surf.get_width() > max_w:
        nh = max(8, int(round(surf.get_height() * (max_w / float(surf.get_width())))))
        surf = pygame.transform.smoothscale(surf, (max_w, nh))
    return surf


class WrestlerSelectScreen:
    """Table-driven arcade match configuration + live 6x4 32-Bit Legend Grid."""

    def __init__(
        self,
        portraits: dict[str, pygame.Surface],
        p2_is_human: bool = False,
        career_state=None,
        assets_dir: str | None = None,
    ) -> None:
        self.portraits = portraits
        self.career_state = career_state
        self.assets_dir = (
            assets_dir
            if assets_dir is not None
            else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
        )
        self._ring_thumbs: dict[str, pygame.Surface] = {}
        self._load_ring_thumbnails()
        self.grid_cols = 5 if len(ROSTER) == 25 else (6 if len(ROSTER) <= 36 else 8)
        self.grid_rows = max(1, math.ceil(len(ROSTER) / self.grid_cols))

        # Match Setup Table State (Step 0 = Match Type -> Ring/Ladder -> Players/Slot -> Grapple -> Wrestler Picks!)
        self.match_mode_idx = 0
        self.ring_theme_idx = 0  # Default: CLASSIC WWF!
        self.career_ladder_idx = 0  # 0 = IC, 1 = WORLD
        self.career_continue = bool(career_state is not None and career_state.active)
        self.grapple_mode_idx = 0
        self.p2_is_human = p2_is_human
        self.tag_player_idx = 1 if p2_is_human else 0
        self.rumble_entry_idx = 0
        self.rumble_interval_idx = 0
        self.rumble_size_idx = len(available_rumble_sizes()) - 1     # largest the active roster fills
        self.custom_rules = MatchRules()
        self.rules_modal = CustomRulesModal(self.custom_rules)

        # Fighter pick slots:
        #   Non-Tag: [P1, Opponent]
        #   Tag Team: [Team 1 Lead (P1), Team 1 Partner, Team 2 Lead, Team 2 Partner]
        self.picks: list[int] = [i % len(ROSTER) for i in range(4)]   # 4 slots (tag team), wraps when fewer legends
        self.active_step = 0  # 0=Match, 1=Ring, 2=Players, 3=Grapple, 4..N=Fighter Picks!
        self.anim_time = 0.0
        self.axis_cooldown_p1 = 0.0
        self.axis_cooldown_p2 = 0.0

        self.title_font = pygame.font.SysFont("segoeui", 24, bold=True)
        self.sec_font = pygame.font.SysFont("segoeui", 15, bold=True)
        self.row_font = pygame.font.SysFont("segoeui", 14, bold=True)
        self.sub_font = pygame.font.SysFont("segoeui", 13, bold=True)
        self.name_font = pygame.font.SysFont("segoeui", 12, bold=True)
        self.nick_font = pygame.font.SysFont("segoeui", 10, bold=True)
        self.badge_font = pygame.font.SysFont("segoeui", 10, bold=True)

        self.head_sz = 52 if self.grid_rows >= 6 else (64 if self.grid_rows >= 5 else 82)
        self._card_heads: dict[str, pygame.Surface] = {}
        self._mini_heads: dict[str, pygame.Surface] = {}
        for wid, raw_p in portraits.items():
            src = raw_p if isinstance(raw_p, pygame.Surface) else raw_p["lift"]["R"][0][0]
            self._card_heads[wid] = pygame.transform.scale(src, (self.head_sz, self.head_sz))
            self._mini_heads[wid] = pygame.transform.scale(src, (40, 40))

    @property
    def match_mode(self) -> str:
        return MATCH_MODES[self.match_mode_idx]

    @property
    def ring_theme(self) -> str:
        return RING_THEMES[self.ring_theme_idx]

    @property
    def grapple_mode(self) -> str:
        return GRAPPLE_MODES[self.grapple_mode_idx]

    @property
    def is_tag_team(self) -> bool:
        return self.match_mode == "TAG TEAM"

    @property
    def is_royal_rumble(self) -> bool:
        return self.match_mode == "ROYAL RUMBLE"

    @property
    def is_career(self) -> bool:
        return self.match_mode == "CAREER"

    @property
    def career_ladder_key(self) -> str:
        return CAREER_LADDER_ORDER[self.career_ladder_idx]

    @property
    def has_saved_career(self) -> bool:
        return bool(self.career_state is not None and self.career_state.active)

    @property
    def fighter_slot_count(self) -> int:
        if self.is_royal_rumble or self.is_career:
            return 1
        return 4 if self.is_tag_team else 2

    @property
    def rumble_entry(self) -> str:
        return RUMBLE_ENTRY_SLOTS[self.rumble_entry_idx]

    @property
    def rumble_size(self) -> int:
        sizes = available_rumble_sizes()
        return sizes[min(self.rumble_size_idx, len(sizes) - 1)]

    @property
    def rumble_interval(self) -> str:
        return RUMBLE_INTERVALS[self.rumble_interval_idx]

    @property
    def total_steps(self) -> int:
        if self.is_career and self.has_saved_career and self.career_continue:
            return 4  # Confirming Step 4 (Grapple) launches saved Career Hub directly!
        return 4 + self.fighter_slot_count

    @property
    def in_roster_pick(self) -> bool:
        return self.active_step >= 4

    @property
    def current_pick_slot(self) -> int:
        return max(0, min(self.fighter_slot_count - 1, self.active_step - 4))

    @property
    def tag_control_mode(self) -> str:
        if not self.is_tag_team:
            return "2P_LOCAL" if self.p2_is_human else "1P_CPU"
        return ("1P_CPU", "2P_COOP", "2P_VS")[self.tag_player_idx]

    @property
    def player_mode_label(self) -> str:
        if self.is_tag_team:
            return TAG_PLAYER_MODES[self.tag_player_idx]
        return SOLO_PLAYER_MODES[1 if self.p2_is_human else 0]

    def slot_labels(self) -> list[tuple[str, str, tuple[int, int, int]]]:
        if self.is_career:
            return [("YOUR CAREER SUPERSTAR", "P1", (248, 214, 58))]
        if self.is_royal_rumble:
            return [(f"YOUR LEGEND ({self.rumble_size}-MAN RUMBLE)", "P1", (255, 198, 48))]
        if self.is_tag_team:
            p2_tag = "P2" if self.tag_player_idx == 1 else "CPU"
            o1_tag = "P2" if self.tag_player_idx == 2 else "CPU"
            return [
                ("TEAM 1 LEAD (P1)", "P1", (232, 62, 72)),
                (f"TEAM 1 PARTNER ({p2_tag})", "T1B", (52, 188, 108)),
                (f"TEAM 2 LEAD ({o1_tag})", "T2A", (46, 128, 232)),
                ("TEAM 2 PARTNER (CPU)", "T2B", (156, 92, 232)),
            ]
        if self.match_mode == "TRAINING":
            opp = "WRESTLER 2 (P2)" if self.p2_is_human else "TRAINING DUMMY (CPU)"
        else:
            opp = "WRESTLER 2 (P2)" if self.p2_is_human else "OPPONENT (CPU)"
        return [
            ("WRESTLER 1 (P1)", "P1", (232, 62, 72)),
            (opp, "P2" if self.p2_is_human else "CPU", (46, 128, 232)),
        ]

    def reset_to_setup(self, jump_to_fighters: bool = False) -> None:
        self.career_continue = bool(self.has_saved_career)
        self.active_step = 4 if jump_to_fighters else 0

    def configure_for_mode(self, mode_name: str, jump_to_fighters: bool = False) -> None:
        """Select a specific match mode (e.g. from Home -> Training or Career) cleanly."""
        if mode_name in MATCH_MODES:
            self.match_mode_idx = MATCH_MODES.index(mode_name)
        if self.is_career:
            self.career_continue = bool(self.has_saved_career)
        self.active_step = 4 if (jump_to_fighters and self.total_steps > 4) else 0
        if self.in_roster_pick:
            self._ensure_unique_slot(self.current_pick_slot)

    def cycle_match_mode(self, delta: int = 1) -> None:
        self.match_mode_idx = (self.match_mode_idx + delta) % len(MATCH_MODES)
        if self.is_career:
            self.career_continue = bool(self.has_saved_career)
        if self.active_step >= self.total_steps:
            self.active_step = self.total_steps - 1

    def cycle_ring_theme(self, delta: int = 1) -> None:
        if self.is_career:
            self.career_ladder_idx = (self.career_ladder_idx + delta) % len(CAREER_LADDER_ORDER)
        else:
            self.ring_theme_idx = (self.ring_theme_idx + delta) % len(RING_THEMES)

    def cycle_player_mode(self, delta: int = 1) -> None:
        if self.is_career:
            if self.has_saved_career:
                self.career_continue = not self.career_continue
                if self.active_step >= self.total_steps:
                    self.active_step = self.total_steps - 1
        elif self.is_royal_rumble:
            # One row cycles size x entry slot: 10 / 20 / 30-man, each with every entry slot.
            n_e = len(RUMBLE_ENTRY_SLOTS)
            combo = (self.rumble_size_idx * n_e + self.rumble_entry_idx + delta) % (n_e * len(available_rumble_sizes()))
            self.rumble_size_idx, self.rumble_entry_idx = divmod(combo, n_e)
        elif self.is_tag_team:
            self.tag_player_idx = (self.tag_player_idx + delta) % len(TAG_PLAYER_MODES)
            self.p2_is_human = self.tag_player_idx != 0
        else:
            self.p2_is_human = not self.p2_is_human

    def cycle_grapple_mode(self, delta: int = 1) -> None:
        if self.is_royal_rumble:
            self.rumble_interval_idx = (self.rumble_interval_idx + delta) % len(RUMBLE_INTERVALS)
        else:
            self.grapple_mode_idx = (self.grapple_mode_idx + delta) % len(GRAPPLE_MODES)

    def _ensure_unique_slot(self, slot: int) -> None:
        used = set(self.picks[:slot])
        n = len(ROSTER)
        if len(used) >= n:
            return                       # more slots than legends on offer (tag team with 3): repeats allowed
        while self.picks[slot] in used:
            self.picks[slot] = (self.picks[slot] + 1) % n

    def navigate(self, dx: int, dy: int) -> bool:
        """Handle directional navigation across both the Setup Table (steps 0..3) and Roster Grid (steps 4+)."""
        if not self.in_roster_pick:
            if dy != 0:
                self.active_step = max(0, min(self.total_steps - 1, self.active_step + dy))
                if self.in_roster_pick:
                    self._ensure_unique_slot(self.current_pick_slot)
                return True
            if dx != 0:
                if self.active_step == 0:
                    self.cycle_match_mode(dx)
                elif self.active_step == 1:
                    self.cycle_ring_theme(dx)
                elif self.active_step == 2:
                    self.cycle_player_mode(dx)
                elif self.active_step == 3:
                    self.cycle_grapple_mode(dx)
                return True
            return False

        # In 6x4 Legend Roster Grid for the active fighter pick slot!
        slot = self.current_pick_slot
        n = len(ROSTER)
        delta = dx if dx != 0 else (dy * self.grid_cols if dy != 0 else 0)
        if delta != 0:
            self.picks[slot] = (self.picks[slot] + delta) % n
            return True
        return False

    def confirm(self) -> dict | None:
        """Confirm active table row or wrestler slot; returns full match config dict when final slot is confirmed!"""
        if self.active_step < self.total_steps - 1:
            self.active_step += 1
            if self.in_roster_pick:
                self._ensure_unique_slot(self.current_pick_slot)
            return None

        # Final step confirmed -> launch career hub or match!
        if self.is_career:
            chosen_id = (
                self.career_state.player_id
                if (self.has_saved_career and self.career_continue)
                else ROSTER[self.picks[0]]["id"]
            )
            return {
                "match_mode": "CAREER",
                "roster_ids": [chosen_id],
                "career_ladder": self.career_ladder_key,
                "career_continue": bool(self.has_saved_career and self.career_continue),
                "grapple_mode": self.grapple_mode,
            }

        n_pick = self.fighter_slot_count
        chosen_ids = [ROSTER[self.picks[i]]["id"] for i in range(n_pick)]
        out = {
            "roster_ids": chosen_ids,
            "p2_is_human": False if self.is_royal_rumble else self.p2_is_human,
            "tag_control_mode": self.tag_control_mode,
            "match_mode": self.match_mode,
            "ring_theme": self.ring_theme,
            "grapple_mode": self.grapple_mode,
            "rumble_entry": self.rumble_entry,
            "rumble_interval": self.rumble_interval,
            "rumble_size": self.rumble_size,
        }
        if not self.custom_rules.is_default():
            out["match_rules"] = self.custom_rules.to_dict()
        return out

    def toggle_custom_rules(self) -> bool:
        if self.rules_modal.active:
            self.rules_modal.close()
            return False
        self.rules_modal.open(self.custom_rules)
        return True

    def cancel(self) -> bool:
        """Step backward one row in the Setup Table. Returns True if handled, False if already at row 0."""
        if self.active_step > 0:
            self.active_step -= 1
            return True
        return False

    def update(self, dt: float, pad1, pad2, sfx=None) -> None:
        self.anim_time += dt
        if self.axis_cooldown_p1 > 0.0:
            self.axis_cooldown_p1 = max(0.0, self.axis_cooldown_p1 - dt)
        if self.axis_cooldown_p2 > 0.0:
            self.axis_cooldown_p2 = max(0.0, self.axis_cooldown_p2 - dt)

        for pad, cd_attr in ((pad1, "axis_cooldown_p1"), (pad2, "axis_cooldown_p2")):
            if pad is None or getattr(self, cd_attr) > 0.0:
                continue
            ax = pad.get_axis(0) if pad.get_numaxes() >= 1 else 0.0
            ay = pad.get_axis(1) if pad.get_numaxes() >= 2 else 0.0
            hx, hy = pad.get_hat(0) if pad.get_numhats() >= 1 else (0, 0)
            dx = hx if hx != 0 else (1 if ax > 0.55 else -1 if ax < -0.55 else 0)
            dy = -hy if hy != 0 else (1 if ay > 0.55 else -1 if ay < -0.55 else 0)
            if dx != 0 or dy != 0:
                moved = False
                if abs(dx) >= abs(dy) and dx != 0:
                    moved = self.navigate(dx, 0)
                elif dy != 0:
                    moved = self.navigate(0, dy)
                if moved and sfx is not None:
                    sfx.play("ui_move")
                setattr(self, cd_attr, 0.20)

    def _load_ring_thumbnails(self) -> None:
        """Load miniature previews of custom realistic ring plates for Step 2 Ring Style selector."""
        if not self.assets_dir or not os.path.isdir(self.assets_dir):
            return
        has_disp = bool(pygame.display.get_init() and pygame.display.get_surface() is not None)
        for tname, spec in RING_THEME_SPECS.items():
            pname = spec.get("ring_plate")
            if not pname:
                continue
            full_p = os.path.join(self.assets_dir, str(pname))
            if not os.path.exists(full_p):
                continue
            try:
                raw = pygame.image.load(full_p)
                if has_disp:
                    raw = raw.convert()
                # Focus thumbnail crop slightly on the ring & apron (y=110..660) so logos pop cleanly at 76x42!
                rw, rh = raw.get_size()
                crop = raw.subsurface((int(rw * 0.04), int(rh * 0.16), int(rw * 0.92), int(rh * 0.76)))
                self._ring_thumbs[tname] = pygame.transform.smoothscale(crop, (74, 40))
            except Exception:
                continue

    def _draw_mini_ring_preview(self, surf: pygame.Surface, rect: pygame.Rect, theme_name: str) -> None:
        spec = RING_THEME_SPECS[theme_name]
        thumb = self._ring_thumbs.get(theme_name)
        if thumb is not None:
            pygame.draw.rect(surf, (12, 14, 20), rect, border_radius=4)
            surf.blit(thumb, (rect.x + 1, rect.y + 1))
            pygame.draw.rect(surf, spec.get("apron_top", (112, 128, 156)), rect, 1, border_radius=4)
            return
        pygame.draw.rect(surf, (12, 14, 20), rect, border_radius=4)
        # Mini ringside mats
        pygame.draw.rect(surf, spec["mats_col"], rect.inflate(-4, -4), border_radius=3)
        # Mini canvas mat top + promotion apron bottom
        mat_r = pygame.Rect(rect.x + 12, rect.y + 7, rect.w - 24, rect.h // 2 - 4)
        apr_r = pygame.Rect(rect.x + 12, mat_r.bottom, rect.w - 24, rect.h - mat_r.h - 10)
        pygame.draw.rect(surf, spec["mat_outer"], mat_r)
        # Miniature center mat promotion / PPV show logo hint
        logo_st = spec.get("mat_logo_style", "none")
        if logo_st == "wwf":
            pygame.draw.lines(surf, (238, 186, 36), False, [(mat_r.centerx - 7, mat_r.centery - 2), (mat_r.centerx - 3, mat_r.centery + 3), (mat_r.centerx, mat_r.centery - 1), (mat_r.centerx + 3, mat_r.centery + 3), (mat_r.centerx + 7, mat_r.centery - 2)], 2)
        elif logo_st == "wcw":
            pygame.draw.ellipse(surf, (38, 92, 186), (mat_r.centerx - 10, mat_r.centery - 4, 20, 8))
            pygame.draw.ellipse(surf, (238, 194, 38), (mat_r.centerx - 10, mat_r.centery - 4, 20, 8), 1)
            pygame.draw.line(surf, (236, 240, 248), (mat_r.centerx - 6, mat_r.centery), (mat_r.centerx + 6, mat_r.centery), 2)
        elif logo_st == "ecw":
            pygame.draw.rect(surf, (220, 32, 38), (mat_r.centerx - 9, mat_r.centery - 3, 18, 6))
            pygame.draw.rect(surf, (238, 238, 234), (mat_r.centerx - 9, mat_r.centery - 3, 18, 6), 1)
        elif logo_st in ("wrestlemania", "royal_rumble", "starrcade"):
            pygame.draw.ellipse(surf, (22, 54, 158), (mat_r.centerx - 10, mat_r.centery - 4, 20, 8))
            pygame.draw.ellipse(surf, (242, 198, 44), (mat_r.centerx - 10, mat_r.centery - 4, 20, 8), 1)
        elif logo_st == "summerslam":
            pygame.draw.ellipse(surf, (238, 56, 146), (mat_r.centerx - 9, mat_r.centery - 4, 18, 8))
            pygame.draw.circle(surf, (248, 214, 52), mat_r.center, 3)
        elif logo_st == "halloween_havoc":
            pygame.draw.ellipse(surf, (238, 112, 18), (mat_r.centerx - 7, mat_r.centery - 4, 14, 8))
            pygame.draw.rect(surf, (248, 232, 68), (mat_r.centerx - 3, mat_r.centery - 1, 6, 2))
        elif logo_st == "survivor_series":
            pygame.draw.polygon(surf, (186, 22, 30), [(mat_r.centerx - 8, mat_r.centery - 4), (mat_r.centerx + 8, mat_r.centery - 4), (mat_r.centerx, mat_r.centery + 5)])
            pygame.draw.polygon(surf, (238, 194, 44), [(mat_r.centerx - 8, mat_r.centery - 4), (mat_r.centerx + 8, mat_r.centery - 4), (mat_r.centerx, mat_r.centery + 5)], 1)
        pygame.draw.rect(surf, spec["mat_trim"], mat_r, 2)
        pygame.draw.rect(surf, spec["apron_base"], apr_r)
        pygame.draw.rect(surf, spec["apron_top"], (apr_r.x, apr_r.y, apr_r.w, 4))
        apr_st = spec.get("apron_style", "plain")
        if apr_st == "wwf":
            for ax in (apr_r.x + 8, apr_r.centerx, apr_r.right - 8):
                pygame.draw.lines(surf, (238, 196, 44), False, [(ax - 4, apr_r.y + 6), (ax - 2, apr_r.bottom - 3), (ax, apr_r.y + 8), (ax + 2, apr_r.bottom - 3), (ax + 4, apr_r.y + 6)], 1)
        elif apr_st == "wcw":
            pygame.draw.line(surf, (44, 126, 232), (apr_r.x, apr_r.y + 4), (apr_r.right, apr_r.y + 4), 1)
            pygame.draw.rect(surf, (238, 194, 38), (apr_r.centerx - 14, apr_r.y + 7, 28, max(4, apr_r.h - 10)), 1)
        elif apr_st == "ecw":
            for hx in range(apr_r.x + 2, apr_r.right - 4, 8):
                pygame.draw.line(surf, (236, 196, 38), (hx, apr_r.y), (hx + 3, apr_r.y + 3), 2)
            pygame.draw.rect(surf, (218, 32, 38), (apr_r.centerx - 13, apr_r.y + 7, 26, max(4, apr_r.h - 10)))
            pygame.draw.rect(surf, (236, 236, 232), (apr_r.centerx - 13, apr_r.y + 7, 26, max(4, apr_r.h - 10)), 1)
        elif spec.get("apron_title") is not None:
            _, t_fg, _, t_acc = spec["apron_title"]
            pygame.draw.rect(surf, t_acc, (apr_r.centerx - 18, apr_r.y + 6, 36, max(4, apr_r.h - 9)), 1)
            pygame.draw.line(surf, t_fg, (apr_r.centerx - 13, apr_r.centery + 2), (apr_r.centerx + 13, apr_r.centery + 2), 2)
        # 3 mini colored ring ropes
        for idx, rope_c in enumerate(spec["ropes"]):
            ry = mat_r.y + 3 + idx * 4
            pygame.draw.line(surf, rope_c[0], (mat_r.x + 2, ry), (mat_r.right - 2, ry), 2)
        pygame.draw.rect(surf, (68, 78, 96), rect, 1, border_radius=4)

    def draw(self, surf: pygame.Surface, pad_count: int) -> None:
        acc = THEME["accent"]
        draw_backdrop(surf, acc, self.anim_time, False)
        # Header band
        band = pygame.Surface((WINDOW_W, 62), pygame.SRCALPHA)
        band.fill((0, 0, 0, 160))
        surf.blit(band, (0, 0))
        draw_hgrad(surf, pygame.Rect(0, 61, WINDOW_W, 2), acc, (30, 30, 36), 255, 0)
        draw_slant(surf, pygame.Rect(16, 10, 12, 44), acc, 6)
        title = render_fit(display_font(30), "MATCH SETUP", THEME["text"], 400)
        surf.blit(title, (36, 0))

        step_names = [
            "STEP 1: CHOOSE MATCH TYPE (LEFT/RIGHT TO CHANGE, A / ENTER TO CONFIRM)",
            "STEP 2: CHOOSE TITLE LADDER (LEFT/RIGHT TO CHANGE, A / ENTER TO CONFIRM)" if self.is_career else "STEP 2: CHOOSE RING STYLE (LEFT/RIGHT TO CHANGE, A / ENTER TO CONFIRM)",
            "STEP 3: CONTINUE OR NEW CAREER (LEFT/RIGHT TO CHANGE, A / ENTER TO CONFIRM)" if self.is_career else "STEP 3: CHOOSE PLAYERS MODE (LEFT/RIGHT TO CHANGE, A / ENTER TO CONFIRM)",
            "STEP 4: CHOOSE GRAPPLE MODE (LEFT/RIGHT TO CHANGE, A / ENTER TO CONFIRM)",
        ]
        s_labels = self.slot_labels()
        for idx, (lbl, _, _) in enumerate(s_labels):
            step_names.append(f"STEP {5 + idx}: PICK {lbl} FROM ROSTER GRID (A / ENTER TO LOCK)")
        prompt = step_names[min(self.active_step, len(step_names) - 1)]
        ptxt = render_fit(font(12), prompt, THEME["gold"], 760)
        surf.blit(ptxt, (38, 40))

        pad_txt = font(11).render(f"GAMEPADS: {pad_count}", True, THEME["live"] if pad_count else THEME["dim"])
        chip = pygame.Rect(WINDOW_W - pad_txt.get_width() - 50, 18, pad_txt.get_width() + 30, 26)
        draw_slant(surf, chip, (10, 10, 14), 8, alpha=230)
        draw_slant(surf, chip, THEME["live"] if pad_count else THEME["border"], 8, width=1)
        surf.blit(pad_txt, pad_txt.get_rect(center=chip.center))

        # ---- LEFT PANEL: STRUCTURED MATCH SETUP TABLE ----
        tbl_rect = pygame.Rect(18, 68, 422, 608)
        draw_panel(surf, tbl_rect, accent=acc)

        # Table Column Header
        surf.blit(render_spaced(font(10), "STEP / SETTING", THEME["dim"], 2), (tbl_rect.x + 12, tbl_rect.y + 12))
        surf.blit(render_spaced(font(10), "CURRENT SELECTION", THEME["dim"], 2), (tbl_rect.x + 152, tbl_rect.y + 12))

        # Rows 0..3: Match Type, Ring Style / Title Ladder, Players / Career Slot, Grapple / Interval
        if self.is_career:
            cspec = CAREER_LADDERS[self.career_ladder_key]
            row2 = ("2. TITLE LADDER", cspec["short"], cspec["subtitle"], 80)
            if self.has_saved_career and self.career_continue:
                saved_name = ROSTER_BY_ID.get(self.career_state.player_id, ROSTER[0])["name"]
                row3 = ("3. CAREER SLOT", f"CONTINUE ({saved_name[:11]})", f"Record {self.career_state.wins}W-{self.career_state.losses}L • LEFT/RIGHT for New Career", 52)
            elif self.has_saved_career:
                row3 = ("3. CAREER SLOT", "NEW CAREER", "Starts fresh 6-rung ladders • LEFT/RIGHT to Continue Save", 52)
            else:
                row3 = ("3. CAREER SLOT", "NEW CAREER", "Pick your Legend below to climb for WWF Gold!", 52)
            row4 = ("4. GRAPPLE", self.grapple_mode, "MASH tug-of-war or 1-button TIMING", 52)
        elif self.is_royal_rumble:
            row2 = ("2. RING STYLE", self.ring_theme, RING_THEME_SPECS[self.ring_theme]["desc"], 80)
            row3 = ("3. SIZE / ENTRY", f"{self.rumble_size}-MAN  •  {self.rumble_entry}",
                    "10, 20 or 30 legends • LEFT/RIGHT cycles size and your entry number", 52)
            row4 = ("4. INTERVAL", self.rumble_interval, "Countdown speed between entrants (Max 6 in ring!)", 52)
        else:
            row2 = ("2. RING STYLE", self.ring_theme, RING_THEME_SPECS[self.ring_theme]["desc"], 80)
            row3 = ("3. PLAYERS", self.player_mode_label, "Controls who plays each corner", 52)
            row4 = ("4. GRAPPLE", self.grapple_mode, "MASH tug-of-war or 1-button TIMING", 52)
        config_rows = [
            ("1. MATCH TYPE", self.match_mode, MATCH_DESCS.get(self.match_mode, ""), 68),
            row2,
            row3,
            row4,
        ]
        ry = tbl_rect.y + 34
        for idx, (label, val, sub_d, row_h) in enumerate(config_rows):
            rrect = pygame.Rect(tbl_rect.x + 6, ry, tbl_rect.w - 12, row_h - 4)
            is_cur = (self.active_step == idx)
            is_done = (self.active_step > idx)
            if is_cur:
                draw_select_bar(surf, rrect, acc, self.anim_time, skew=8)
            else:
                draw_slant(surf, rrect, (0, 0, 0), 8, alpha=120)
                if is_done:
                    pygame.draw.rect(surf, THEME["live"], (rrect.x + 4, rrect.y + 4, 3, rrect.h - 8))

            lx = rrect.x + (22 if is_cur else 14)
            lcol = THEME["select_text"] if is_cur else (THEME["live"] if is_done else THEME["dim"])
            surf.blit(render_fit(font(12), label, lcol, 120), (lx, rrect.y + 8))
            if is_done:
                surf.blit(font(10).render("SET", True, THEME["live"]), (lx, rrect.y + 28))

            vx = rrect.x + 144
            vw = rrect.w - 152
            val_str = f"‹  {val}  ›" if is_cur else str(val)
            vcol = THEME["select_text"] if is_cur else THEME["text"]
            vtxt = render_fit(font(15), val_str.upper(), vcol, vw - (86 if idx == 1 else 4))
            surf.blit(vtxt, (vx, rrect.y + 6))

            dcol = (70, 72, 86) if is_cur else THEME["dim"]
            if idx == 1:
                pv_rect = pygame.Rect(rrect.right - 84, rrect.y + 6, 76, 42)
                if self.is_career:
                    pygame.draw.rect(surf, (12, 12, 16), pv_rect)
                    draw_championship_belt(surf, pv_rect.inflate(-4, -6), self.career_ladder_key, unlocked=True)
                    pygame.draw.rect(surf, THEME["gold"], pv_rect, 1)
                else:
                    self._draw_mini_ring_preview(surf, pv_rect, self.ring_theme)
                dtxt = render_fit(font(10, bold=False), sub_d, dcol, vw)
                surf.blit(dtxt, (vx, rrect.bottom - 18))
            else:
                dtxt = render_fit(font(10, bold=False), sub_d, dcol, vw)
                surf.blit(dtxt, (vx, rrect.y + 30))
            ry += row_h

        # Divider: FIGHTER LINEUP TABLE
        ry += 4
        draw_hgrad(surf, pygame.Rect(tbl_rect.x + 10, ry, tbl_rect.w - 20, 2), acc, (40, 40, 48), 255, 40)
        ry += 8
        f_hdr = (
            "CAREER MODE — PICK YOUR SUPERSTAR"
            if self.is_career
            else (
                f"ROYAL RUMBLE — PICK YOUR LEGEND (+{self.rumble_size - 1} AUTO-QUEUED!)"
                if self.is_royal_rumble
                else ("FIGHTER LINEUP — TAG TEAM (2 vs 2)" if self.is_tag_team else "FIGHTER LINEUP")
            )
        )
        draw_slant(surf, pygame.Rect(tbl_rect.x + 12, ry + 3, 8, 12), acc, 4)
        surf.blit(render_fit(font(12), f_hdr.upper(), THEME["text"], tbl_rect.w - 44), (tbl_rect.x + 26, ry))
        ry += 22

        slot_h = 54 if self.is_tag_team else 74
        for s_idx, (s_lbl, s_tag, s_col) in enumerate(s_labels):
            step_id = 4 + s_idx
            is_cur = (self.active_step == step_id)
            is_done = (self.active_step > step_id)
            entry = ROSTER[self.picks[s_idx]]
            srect = pygame.Rect(tbl_rect.x + 6, ry, tbl_rect.w - 12, slot_h - 4)
            if is_cur:
                draw_select_bar(surf, srect, s_col, self.anim_time, skew=8)
            else:
                draw_slant(surf, srect, (0, 0, 0), 8, alpha=120)
                pygame.draw.rect(surf, s_col if is_done else (52, 54, 66), (srect.x + 4, srect.y + 4, 3, srect.h - 8))

            # Mini headshot
            hx, hy = srect.x + 18, srect.centery - 20
            pygame.draw.rect(surf, (12, 12, 16), (hx, hy, 40, 40))
            surf.blit(self._mini_heads[entry["id"]], (hx, hy))
            pygame.draw.rect(surf, entry["color"], (hx, hy, 40, 40), 1)

            tx = hx + 48
            txt_main = THEME["select_text"] if is_cur else THEME["text"]
            surf.blit(render_fit(font(10), f"{5 + s_idx}. {s_lbl}", (70, 72, 86) if is_cur else s_col, srect.w - 150), (tx, srect.y + 3))
            ntxt = render_fit(display_font(18), entry["name"].upper(), txt_main, srect.w - 150)
            surf.blit(ntxt, (tx, srect.y + 14))
            fin_col = lerp_col(entry["color"], (0, 0, 0), 0.35) if is_cur else entry["color"]
            if slot_h >= 64:
                ftxt = render_fit(font(10), f"{entry['nickname']}  •  {entry['finisher']}", fin_col, srect.w - 140)
                surf.blit(ftxt, (tx, srect.y + 44))
            else:
                ftxt = render_fit(font(10), entry["finisher"], fin_col, srect.w - 150)
                surf.blit(ftxt, (tx, srect.y + 36))

            # Status tag on right
            pill_lbl = "PICKING" if is_cur else ("LOCKED" if is_done else "NEXT")
            pill_c = acc if is_cur else (THEME["live"] if is_done else (52, 54, 66))
            pill = pygame.Rect(srect.right - 76, srect.centery - 10, 64, 20)
            draw_slant(surf, pill, pill_c, 6)
            pt = font(10).render(pill_lbl, True, (10, 20, 14) if is_done else (255, 255, 255))
            surf.blit(pt, pt.get_rect(center=pill.center))
            ry += slot_h

        # Custom Match Rules badge (when not in Career / Rumble / Training)
        if not self.is_career and not self.is_royal_rumble and self.match_mode != "TRAINING":
            r_tag = self.custom_rules.summary_tag(self.match_mode)
            is_cust = not self.custom_rules.is_default()
            r_pill = pygame.Rect(tbl_rect.x + 10, tbl_rect.bottom - 72, tbl_rect.w - 20, 20)
            draw_slant(surf, r_pill, (44, 36, 10) if is_cust else (0, 0, 0), 6, alpha=200)
            draw_slant(surf, r_pill, THEME["gold"] if is_cust else THEME["border"], 6, width=1)
            rt_s = render_fit(font(10), f"[U] CUSTOM RULES: {r_tag}", THEME["gold"] if is_cust else THEME["dim"], r_pill.w - 20)
            surf.blit(rt_s, rt_s.get_rect(center=r_pill.center))

        # Sprint 2: Legend Identity Strip (Alignment • Weight Class • Archetype • Signature Trait) + SPD/PWR bars
        cur_entry = ROSTER[self.picks[self.current_pick_slot]]
        id_y = tbl_rect.bottom - 48
        pygame.draw.line(surf, (52, 54, 66), (tbl_rect.x + 10, id_y - 3), (tbl_rect.right - 10, id_y - 3), 1)
        al_key = str(cur_entry.get("alignment", "face"))
        al_lbl = str(cur_entry.get("alignment_label", "BABYFACE"))
        al_col = (92, 224, 248) if al_key == "face" else ((255, 102, 92) if al_key == "heel" else (255, 212, 76))
        wc_lbl = str(cur_entry.get("weight_class", "heavy")).replace("_", " ").upper()
        st_lbl = str(cur_entry.get("ai_style", "allrounder")).replace("_", " ").upper()
        tr_lbl = str(cur_entry.get("trait_label", "ALL-ROUNDER")).upper()
        id_pill = pygame.Rect(tbl_rect.x + 12, id_y, 78, 17)
        draw_slant(surf, id_pill, al_col, 5)
        al_s = render_fit(font(10), al_lbl, (12, 12, 16), id_pill.w - 12)
        surf.blit(al_s, al_s.get_rect(center=id_pill.center))
        meta_txt = render_fit(font(10), f"{wc_lbl}  •  {st_lbl}  •  {tr_lbl}", THEME["text"], tbl_rect.w - 106)
        surf.blit(meta_txt, (id_pill.right + 8, id_y + 2))

        stat_y = tbl_rect.bottom - 26
        for bi, (lbl, val) in enumerate((("SPD", cur_entry["speed"]), ("PWR", cur_entry["power"]))):
            bx = tbl_rect.x + 14 + bi * 200
            surf.blit(font(10).render(lbl, True, THEME["dim"]), (bx, stat_y + 4))
            pct = max(0.25, min(1.0, (val - 0.80) / 0.50))
            segs = 12
            sw = 146 // segs
            for k in range(segs):
                on = (k + 0.5) / segs <= pct
                draw_slant(surf, pygame.Rect(bx + 36 + k * sw, stat_y + 6, sw - 2, 10), cur_entry["color"] if on else (36, 38, 48), 3)

        # ---- RIGHT PANEL: 32-BIT LEGEND HEADSHOT GRID (5x5 / 6x6 / 8x6) ----
        grid_x0, grid_y0 = 454, 68
        grid_w, grid_h = WINDOW_W - grid_x0 - 18, 608
        compact_grid = self.grid_cols >= 8 or self.grid_rows >= 6
        gap_x, gap_y = (6, 6) if compact_grid else (8, 8)
        card_w = (grid_w - (self.grid_cols - 1) * gap_x) // self.grid_cols
        card_h = (grid_h - (self.grid_rows - 1) * gap_y) // self.grid_rows

        active_slots = self.fighter_slot_count
        slot_meta = self.slot_labels()
        cur_slot = self.current_pick_slot
        hover_rect: pygame.Rect | None = None

        for i, entry in enumerate(ROSTER):
            col = i % self.grid_cols
            row = i // self.grid_cols
            cx = grid_x0 + col * (card_w + gap_x)
            cy = grid_y0 + row * (card_h + gap_y)
            rect = pygame.Rect(cx, cy, card_w, card_h)
            accent = entry["color"]

            # Which active lineup slots currently point at this wrestler?
            owners = [s for s in range(active_slots) if self.picks[s] == i and (self.active_step >= 4 + s)]
            is_hovered = self.in_roster_pick and (self.picks[cur_slot] == i)
            is_lit = is_hovered or bool(owners)

            surf.blit(self._tile_bg(accent, card_w, card_h, is_lit), rect.topleft)

            hsz = self.head_sz
            pbox = pygame.Rect(cx + (card_w - hsz) // 2, cy + (4 if compact_grid else 6), hsz, hsz)
            head = self._card_heads[entry["id"]]
            bob = -2 if (is_hovered and int(self.anim_time * 5.5) % 2 == 0) else 0
            surf.blit(head, (pbox.x, pbox.y + bob))

            line_y = pbox.bottom + (3 if compact_grid else 5)
            pygame.draw.rect(surf, accent if (self.in_roster_pick or is_lit) else (58, 60, 72), (cx, line_y, card_w, 2))
            ntxt = render_fit(font(12), entry["name"].upper(), THEME["text"] if (self.in_roster_pick or is_lit) else THEME["dim"], card_w - 8)
            surf.blit(ntxt, (cx + card_w // 2 - ntxt.get_width() // 2, line_y + (2 if compact_grid else 4)))
            ftxt = render_fit(font(9), entry["finisher"].upper(), accent, card_w - 8)
            surf.blit(ftxt, (cx + card_w // 2 - ftxt.get_width() // 2, line_y + (17 if compact_grid else 20)))

            if is_hovered:
                hover_rect = rect
            elif owners:
                pygame.draw.rect(surf, slot_meta[owners[-1]][2], rect, 3)
            else:
                pygame.draw.rect(surf, (44, 46, 58), rect, 1)

            # Slot badges on card top corners
            for b_idx, s_i in enumerate(owners):
                _, tag_str, tag_col = slot_meta[s_i]
                pw, ph = (28, 14) if compact_grid else (32, 16)
                pill = pygame.Rect(cx + 3 + b_idx * (pw + 2), cy + 3, pw, ph)
                draw_slant(surf, pill, tag_col, 5)
                bt = font(9).render(tag_str, True, (255, 255, 255))
                surf.blit(bt, bt.get_rect(center=pill.center))

        if hover_rect is not None:
            pygame.draw.rect(surf, acc, hover_rect.inflate(6, 6), 2)
            pygame.draw.rect(surf, THEME["select"], hover_rect, 3)

        # Dim overlay over roster while configuring Steps 1-4 so focus stays on the Setup Table
        if not self.in_roster_pick:
            dim = pygame.Surface((grid_w, grid_h), pygame.SRCALPHA)
            dim.fill((6, 6, 9, 110))
            surf.blit(dim, (grid_x0, grid_y0))

        # Bottom Controls Bar
        draw_prompt_bar(
            surf,
            [("move", "ROW / GRID"), ("confirm", "CONFIRM"), ("back", "BACK")],
            y=WINDOW_H - 34,
            right_text="LEFT/RIGHT: OPTION   U / RB: CUSTOM RULES   F8/F9: AUDIO",
        )

        if self.rules_modal.active:
            self.rules_modal.draw(surf, self.match_mode)

    def _tile_bg(self, accent, w: int, h: int, lit: bool) -> pygame.Surface:
        """Cached roster tile background (accent-tinted gradient + stripe texture)."""
        key = (tuple(accent[:3]), w, h, lit)
        cache = self.__dict__.setdefault("_tile_cache", {})
        s = cache.get(key)
        if s is None:
            s = pygame.Surface((w, h), pygame.SRCALPHA)
            top = tuple(min(255, int(v * (0.45 if lit else 0.18)) + 10) for v in accent[:3])
            draw_vgrad(s, s.get_rect(), top, (10, 10, 14), 235, 245)
            for x in range(-h, w, 9):
                pygame.draw.line(s, (255, 255, 255, 9 if lit else 5), (x, h), (x + h, 0), 1)
            pygame.draw.polygon(s, (*accent[:3], 36 if lit else 16), [(w * 0.6, 0), (w, 0), (w, h * 0.4)])
            cache[key] = s
        return s
