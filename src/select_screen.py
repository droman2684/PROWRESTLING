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
from roster import ROSTER, ROSTER_BY_ID
from rumble_manager import RUMBLE_ENTRY_SLOTS, RUMBLE_INTERVALS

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
    "ROYAL RUMBLE": f"{len(ROSTER)} Legends • Max 6 in Ring • Over-the-Top-Rope Eliminations!",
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
        self.grid_cols = 5 if len(ROSTER) == 25 else 6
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
        self.custom_rules = MatchRules()
        self.rules_modal = CustomRulesModal(self.custom_rules)

        # Fighter pick slots:
        #   Non-Tag: [P1, Opponent]
        #   Tag Team: [Team 1 Lead (P1), Team 1 Partner, Team 2 Lead, Team 2 Partner]
        self.picks: list[int] = [0, 1, 2, 3]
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

        self.head_sz = 64 if self.grid_rows >= 5 else 82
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
            return [(f"YOUR LEGEND ({len(ROSTER)}-MAN RUMBLE)", "P1", (255, 198, 48))]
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
            self.rumble_entry_idx = (self.rumble_entry_idx + delta) % len(RUMBLE_ENTRY_SLOTS)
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
        surf.fill((12, 14, 22))
        # Header Bar
        pygame.draw.rect(surf, (8, 10, 16), (0, 0, WINDOW_W, 58))
        pygame.draw.line(surf, (232, 62, 152), (0, 58), (WINDOW_W, 58), 3)

        title = self.title_font.render("FRONT PAGE SPORTS: PRO WRESTLING — MATCH SETUP TABLE", True, (248, 246, 236))
        surf.blit(title, (22, 6))

        step_names = [
            "STEP 1: CHOOSE MATCH TYPE (←/→ TO CHANGE, A / ENTER TO CONFIRM)",
            "STEP 2: CHOOSE TITLE LADDER (←/→ TO CHANGE, A / ENTER TO CONFIRM)" if self.is_career else "STEP 2: CHOOSE RING STYLE (←/→ TO CHANGE, A / ENTER TO CONFIRM)",
            "STEP 3: CONTINUE OR NEW CAREER (←/→ TO CHANGE, A / ENTER TO CONFIRM)" if self.is_career else "STEP 3: CHOOSE PLAYERS MODE (←/→ TO CHANGE, A / ENTER TO CONFIRM)",
            "STEP 4: CHOOSE GRAPPLE MODE (←/→ TO CHANGE, A / ENTER TO CONFIRM)",
        ]
        s_labels = self.slot_labels()
        for idx, (lbl, _, _) in enumerate(s_labels):
            step_names.append(f"STEP {5 + idx}: PICK {lbl} FROM ROSTER GRID (A / ENTER TO LOCK)")
        prompt = step_names[min(self.active_step, len(step_names) - 1)]
        ptxt = self.sub_font.render(prompt, True, (255, 224, 96))
        surf.blit(ptxt, (22, 36))

        pad_txt = self.nick_font.render(f"GAMEPADS: {pad_count}", True, (148, 172, 194))
        surf.blit(pad_txt, (WINDOW_W - pad_txt.get_width() - 20, 22))

        # ---- LEFT PANEL: STRUCTURED MATCH SETUP TABLE ----
        tbl_rect = pygame.Rect(18, 68, 422, 608)
        pygame.draw.rect(surf, (18, 22, 32), tbl_rect, border_radius=8)
        pygame.draw.rect(surf, (56, 68, 92), tbl_rect, 2, border_radius=8)

        # Table Column Header
        hdr = pygame.Rect(tbl_rect.x + 2, tbl_rect.y + 2, tbl_rect.w - 4, 28)
        pygame.draw.rect(surf, (26, 32, 48), hdr, border_top_left_radius=6, border_top_right_radius=6)
        surf.blit(self.badge_font.render("STEP / SETTING", True, (158, 178, 206)), (tbl_rect.x + 12, tbl_rect.y + 9))
        surf.blit(self.badge_font.render("CURRENT SELECTION", True, (158, 178, 206)), (tbl_rect.x + 152, tbl_rect.y + 9))
        pygame.draw.line(surf, (56, 68, 92), (tbl_rect.x + 144, tbl_rect.y + 2), (tbl_rect.x + 144, tbl_rect.y + 292), 1)

        # Rows 0..3: Match Type, Ring Style / Title Ladder, Players / Career Slot, Grapple / Interval
        if self.is_career:
            cspec = CAREER_LADDERS[self.career_ladder_key]
            row2 = ("2. TITLE LADDER", cspec["short"], cspec["subtitle"], 80)
            if self.has_saved_career and self.career_continue:
                saved_name = ROSTER_BY_ID.get(self.career_state.player_id, ROSTER[0])["name"]
                row3 = ("3. CAREER SLOT", f"CONTINUE ({saved_name[:11]})", f"Record {self.career_state.wins}W-{self.career_state.losses}L • ←/→ for New Career", 52)
            elif self.has_saved_career:
                row3 = ("3. CAREER SLOT", "NEW CAREER", "Starts fresh 6-rung ladders • ←/→ to Continue Save", 52)
            else:
                row3 = ("3. CAREER SLOT", "NEW CAREER", "Pick your Legend below to climb for WWF Gold!", 52)
            row4 = ("4. GRAPPLE", self.grapple_mode, "MASH tug-of-war or 1-button TIMING", 52)
        elif self.is_royal_rumble:
            row2 = ("2. RING STYLE", self.ring_theme, RING_THEME_SPECS[self.ring_theme]["desc"], 80)
            row3 = ("3. ENTRY SLOT", self.rumble_entry, f"Pick your Royal Rumble entry number (out of {len(ROSTER)}!)", 52)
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
            bg_c = (38, 48, 72) if is_cur else ((24, 30, 44) if is_done else (20, 24, 34))
            bd_c = (255, 218, 68) if is_cur else ((64, 176, 102) if is_done else (42, 50, 66))
            pygame.draw.rect(surf, bg_c, rrect, border_radius=6)
            pygame.draw.rect(surf, bd_c, rrect, 2 if is_cur else 1, border_radius=6)

            lcol = (255, 232, 112) if is_cur else ((136, 224, 156) if is_done else (182, 192, 208))
            surf.blit(self.row_font.render(label, True, lcol), (rrect.x + 8, rrect.y + 8))
            if is_done:
                surf.blit(self.badge_font.render("OK", True, (82, 226, 126)), (rrect.x + 8, rrect.y + 28))

            vx = rrect.x + 144
            vw = rrect.w - 152
            val_str = f"<  {val}  >" if is_cur else val
            vtxt = _render_fit(self.sec_font, val_str, (255, 255, 255) if is_cur else (228, 236, 246), vw - (86 if idx == 1 else 4))
            surf.blit(vtxt, (vx, rrect.y + 6))

            if idx == 1:
                pv_rect = pygame.Rect(rrect.right - 84, rrect.y + 6, 76, 42)
                if self.is_career:
                    pygame.draw.rect(surf, (12, 14, 22), pv_rect, border_radius=4)
                    draw_championship_belt(surf, pv_rect.inflate(-4, -6), self.career_ladder_key, unlocked=True)
                    pygame.draw.rect(surf, (238, 194, 44), pv_rect, 1, border_radius=4)
                else:
                    # Live miniature 32-bit ring preview swatch!
                    self._draw_mini_ring_preview(surf, pv_rect, self.ring_theme)
                dtxt = _render_fit(self.nick_font, sub_d, (164, 182, 204), vw)
                surf.blit(dtxt, (vx, rrect.bottom - 18))
            else:
                dtxt = _render_fit(self.nick_font, sub_d, (154, 170, 190), vw)
                surf.blit(dtxt, (vx, rrect.y + 28))
            ry += row_h

        # Divider: FIGHTER LINEUP TABLE
        ry += 4
        pygame.draw.line(surf, (232, 62, 152), (tbl_rect.x + 10, ry), (tbl_rect.right - 10, ry), 2)
        ry += 6
        f_hdr = (
            "CAREER MODE — PICK YOUR SUPERSTAR"
            if self.is_career
            else (
                f"ROYAL RUMBLE — PICK YOUR LEGEND (+{len(ROSTER) - 1} AUTO-QUEUED!)"
                if self.is_royal_rumble
                else ("FIGHTER LINEUP — TAG TEAM (2 vs 2)" if self.is_tag_team else "FIGHTER LINEUP")
            )
        )
        surf.blit(self.sec_font.render(f_hdr, True, (255, 224, 96)), (tbl_rect.x + 12, ry))
        ry += 24

        slot_h = 54 if self.is_tag_team else 74
        for s_idx, (s_lbl, s_tag, s_col) in enumerate(s_labels):
            step_id = 4 + s_idx
            is_cur = (self.active_step == step_id)
            is_done = (self.active_step > step_id)
            entry = ROSTER[self.picks[s_idx]]
            srect = pygame.Rect(tbl_rect.x + 6, ry, tbl_rect.w - 12, slot_h - 4)
            bg_c = (40, 48, 70) if is_cur else (22, 26, 38)
            bd_c = (255, 218, 68) if is_cur else (s_col if is_done else (44, 52, 68))
            pygame.draw.rect(surf, bg_c, srect, border_radius=6)
            pygame.draw.rect(surf, bd_c, srect, 2 if (is_cur or is_done) else 1, border_radius=6)

            # Mini headshot
            hx, hy = srect.x + 6, srect.centery - 20
            pygame.draw.rect(surf, (14, 16, 24), (hx, hy, 40, 40), border_radius=4)
            surf.blit(self._mini_heads[entry["id"]], (hx, hy))
            pygame.draw.rect(surf, entry["color"], (hx, hy, 40, 40), 1, border_radius=4)

            tx = hx + 48
            surf.blit(self.badge_font.render(f"{5 + s_idx}. {s_lbl}", True, (255, 232, 112) if is_cur else s_col), (tx, srect.y + 4))
            ntxt = _render_fit(self.sec_font, entry["name"], (248, 248, 248), srect.w - 134)
            surf.blit(ntxt, (tx, srect.y + 18))
            if slot_h >= 64:
                ftxt = _render_fit(self.nick_font, f"{entry['nickname']}  •  {entry['finisher']}", entry["color"], srect.w - 120)
                surf.blit(ftxt, (tx, srect.y + 40))
            else:
                ftxt = _render_fit(self.nick_font, entry["finisher"], entry["color"], srect.w - 134)
                surf.blit(ftxt, (tx, srect.y + 35))

            # Status pill on right
            pill_lbl = "PICKING" if is_cur else ("LOCKED" if is_done else "NEXT")
            pill_c = (232, 178, 32) if is_cur else ((56, 174, 94) if is_done else (52, 60, 76))
            pill = pygame.Rect(srect.right - 64, srect.centery - 10, 56, 20)
            pygame.draw.rect(surf, pill_c, pill, border_radius=4)
            pt = self.badge_font.render(pill_lbl, True, (14, 16, 22) if is_cur else (248, 248, 248))
            surf.blit(pt, (pill.centerx - pt.get_width() // 2, pill.centery - pt.get_height() // 2))
            ry += slot_h

        # Custom Match Rules badge (when not in Career / Rumble / Training)
        if not self.is_career and not self.is_royal_rumble and self.match_mode != "TRAINING":
            r_tag = self.custom_rules.summary_tag(self.match_mode)
            is_cust = not self.custom_rules.is_default()
            r_pill = pygame.Rect(tbl_rect.x + 10, tbl_rect.bottom - 72, tbl_rect.w - 20, 20)
            pygame.draw.rect(surf, (44, 38, 18) if is_cust else (18, 24, 36), r_pill, border_radius=4)
            pygame.draw.rect(surf, (255, 214, 58) if is_cust else (62, 76, 104), r_pill, 1, border_radius=4)
            rt_s = _render_fit(self.badge_font, f"[U] CUSTOM RULES: {r_tag}", (255, 236, 128) if is_cust else (158, 198, 236), r_pill.w - 14)
            surf.blit(rt_s, (r_pill.centerx - rt_s.get_width() // 2, r_pill.centery - rt_s.get_height() // 2))

        # Sprint 2: Legend Identity Strip (Alignment • Weight Class • Archetype • Signature Trait) + SPD/PWR bars
        cur_entry = ROSTER[self.picks[self.current_pick_slot]]
        id_y = tbl_rect.bottom - 48
        pygame.draw.line(surf, (46, 54, 72), (tbl_rect.x + 10, id_y - 3), (tbl_rect.right - 10, id_y - 3), 1)
        al_key = str(cur_entry.get("alignment", "face"))
        al_lbl = str(cur_entry.get("alignment_label", "BABYFACE"))
        al_col = (92, 224, 248) if al_key == "face" else ((255, 102, 92) if al_key == "heel" else (255, 212, 76))
        wc_lbl = str(cur_entry.get("weight_class", "heavy")).replace("_", " ").upper()
        st_lbl = str(cur_entry.get("ai_style", "allrounder")).replace("_", " ").upper()
        tr_lbl = str(cur_entry.get("trait_label", "ALL-ROUNDER")).upper()
        id_pill = pygame.Rect(tbl_rect.x + 12, id_y, 70, 16)
        pygame.draw.rect(surf, (26, 30, 44), id_pill, border_radius=3)
        pygame.draw.rect(surf, al_col, id_pill, 1, border_radius=3)
        al_s = _render_fit(self.badge_font, al_lbl, al_col, id_pill.w - 6)
        surf.blit(al_s, (id_pill.centerx - al_s.get_width() // 2, id_pill.centery - al_s.get_height() // 2))
        meta_txt = _render_fit(
            self.nick_font,
            f"{wc_lbl}  •  {st_lbl}  •  {tr_lbl}",
            (218, 226, 240),
            tbl_rect.w - 98,
        )
        surf.blit(meta_txt, (id_pill.right + 8, id_y + 1))

        stat_y = tbl_rect.bottom - 26
        for bi, (lbl, val) in enumerate((("SPD", cur_entry["speed"]), ("PWR", cur_entry["power"]))):
            bx = tbl_rect.x + 14 + bi * 200
            surf.blit(self.badge_font.render(lbl, True, (176, 186, 198)), (bx, stat_y + 4))
            pygame.draw.rect(surf, (12, 14, 20), (bx + 36, stat_y + 6, 146, 10), border_radius=3)
            pct = max(0.25, min(1.0, (val - 0.80) / 0.50))
            pygame.draw.rect(surf, cur_entry["color"], (bx + 36, stat_y + 6, int(146 * pct), 10), border_radius=3)

        # ---- RIGHT PANEL: 24-LEGEND 6x4 32-BIT HEADSHOT GRID ----
        grid_x0, grid_y0 = 454, 68
        grid_w, grid_h = WINDOW_W - grid_x0 - 18, 608
        gap_x, gap_y = 8, 8
        card_w = (grid_w - (self.grid_cols - 1) * gap_x) // self.grid_cols
        card_h = (grid_h - (self.grid_rows - 1) * gap_y) // self.grid_rows

        active_slots = self.fighter_slot_count
        slot_meta = self.slot_labels()
        cur_slot = self.current_pick_slot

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

            bg_col = (38, 44, 62) if is_hovered else ((28, 34, 48) if owners else (20, 24, 34))
            pygame.draw.rect(surf, bg_col, rect, border_radius=7)

            hsz = self.head_sz
            pbox = pygame.Rect(cx + (card_w - hsz) // 2, cy + 6, hsz, hsz)
            tint = (accent[0] // 5 + 14, accent[1] // 5 + 16, accent[2] // 5 + 22)
            pygame.draw.rect(surf, tint if is_lit else (14, 17, 24), pbox, border_radius=5)
            pygame.draw.rect(surf, accent if is_lit else (42, 48, 62), pbox, 2, border_radius=5)

            head = self._card_heads[entry["id"]]
            bob = -2 if (is_hovered and int(self.anim_time * 5.5) % 2 == 0) else 0
            surf.blit(head, (pbox.x, pbox.y + bob))

            line_y = pbox.bottom + 5
            pygame.draw.line(surf, accent if (self.in_roster_pick or is_lit) else (58, 66, 82), (cx + 8, line_y), (cx + card_w - 8, line_y), 2)
            ntxt = _render_fit(self.name_font, entry["name"], (248, 248, 248) if (self.in_roster_pick or is_lit) else (176, 184, 198), card_w - 10)
            surf.blit(ntxt, (cx + card_w // 2 - ntxt.get_width() // 2, line_y + 4))
            ftxt = _render_fit(self.nick_font, entry["finisher"], accent, card_w - 10)
            surf.blit(ftxt, (cx + card_w // 2 - ftxt.get_width() // 2, line_y + 20))

            border_col = (44, 52, 66)
            border_w = 1
            if is_hovered:
                border_col, border_w = (255, 224, 72), 3
            elif owners:
                border_col, border_w = slot_meta[owners[-1]][2], 3
            pygame.draw.rect(surf, border_col, rect, border_w, border_radius=7)

            # Crisp team/slot badges on card top corners
            for b_idx, s_i in enumerate(owners):
                _, tag_str, tag_col = slot_meta[s_i]
                pill = pygame.Rect(cx + 4 + b_idx * 34, cy + 4, 30, 16)
                pygame.draw.rect(surf, tag_col, pill, border_radius=3)
                bt = self.badge_font.render(tag_str, True, (255, 255, 255))
                surf.blit(bt, (pill.centerx - bt.get_width() // 2, pill.centery - bt.get_height() // 2))

        # Subtle dim overlay over roster while configuring Steps 1-4 so focus stays razor-clear on the Setup Table!
        if not self.in_roster_pick:
            dim = pygame.Surface((grid_w, grid_h), pygame.SRCALPHA)
            dim.fill((8, 10, 18, 68))
            surf.blit(dim, (grid_x0, grid_y0))

        # Bottom Controls Bar
        hint = (
            "UP/DOWN: Row/Grid  |  LEFT/RIGHT: Option/Grid  |  "
            "A/ENTER: Confirm  |  U / RB: Custom Rules  |  B/ESC: Back  |  F8/F9: Audio"
        )
        htxt = self.nick_font.render(hint, True, (166, 178, 192))
        surf.blit(htxt, (WINDOW_W // 2 - htxt.get_width() // 2, 690))

        if self.rules_modal.active:
            self.rules_modal.draw(surf, self.match_mode)
