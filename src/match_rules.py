"""RC3: Custom Match Rules Engine & Interactive Match Setup Rules Modal.

Supports classic pro wrestling stipulations on top of any compatible match mode:
  - 2-out-of-3 Falls (`falls_to_win = 2`)
  - Iron Man Match (`iron_man_mins = 3 / 5 / 10` with Sudden-Death Overtime on tie)
  - Win Condition toggles: Pinfall, Submission, Knockout (KO at 100% damage), Steel Cage Escape
  - DQ & 10-Count Ring-Out toggles
  - Match Time Limit (`0 / 5 / 10 / 15` mins -> Time-Limit Draw)
  - Starting Momentum (`0% / 50% / 100%` Finisher Start)
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import pygame

WINDOW_W, WINDOW_H = 1280, 720

FALLS_CHOICES: tuple[int, ...] = (1, 2)
IRON_MAN_CHOICES: tuple[int, ...] = (0, 3, 5, 10)
TIME_LIMIT_CHOICES: tuple[int, ...] = (0, 5, 10, 15)
START_MOMENTUM_CHOICES: tuple[float, ...] = (0.0, 50.0, 100.0)


@dataclass
class MatchRules:
    """Serializable per-match custom rule overrides (defaults preserve classic arcade rules 100%)."""

    falls_to_win: int = 1             # 1 = One Fall, 2 = 2-out-of-3 Falls
    iron_man_mins: int = 0            # 0 = Off, 3/5/10 = Iron Man countdown + most falls wins
    win_pin: bool = True              # Allow Pinfall victory
    win_sub: bool = True              # Allow Submission victory
    win_ko: bool = False              # Allow KO stoppage on heavy impact at 100% damage
    win_cage_escape: bool = False     # Steel Cage: allow climbing over top wall to win
    dq_enabled: bool = True           # Referee DQ on weapons / fouls in Singles & Tag
    countout_enabled: bool = True     # 10-count ring-out in Singles & Gauntlet
    time_limit_mins: int = 0          # 0 = No Limit, 5/10/15 = Time-Limit Draw
    starting_momentum: float = 0.0    # 0% / 50% / 100% Finisher Start

    def is_default(self) -> bool:
        return self == MatchRules()

    def ensure_valid_win_condition(self) -> None:
        if not (self.win_pin or self.win_sub or self.win_ko):
            self.win_pin = True

    def reset_defaults(self) -> None:
        fresh = MatchRules()
        for k, v in asdict(fresh).items():
            setattr(self, k, v)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Any) -> "MatchRules":
        if isinstance(data, cls):
            out = cls(**asdict(data))
            out.ensure_valid_win_condition()
            return out
        if not isinstance(data, dict):
            return cls()
        falls = int(data.get("falls_to_win", 1))
        if falls not in FALLS_CHOICES:
            falls = 1
        iron = int(data.get("iron_man_mins", 0))
        if iron not in IRON_MAN_CHOICES:
            iron = 0
        tlim = int(data.get("time_limit_mins", 0))
        if tlim not in TIME_LIMIT_CHOICES:
            tlim = 0
        smom = float(data.get("starting_momentum", 0.0))
        if smom not in START_MOMENTUM_CHOICES:
            smom = 0.0
        out = cls(
            falls_to_win=falls,
            iron_man_mins=iron,
            win_pin=bool(data.get("win_pin", True)),
            win_sub=bool(data.get("win_sub", True)),
            win_ko=bool(data.get("win_ko", False)),
            win_cage_escape=bool(data.get("win_cage_escape", False)),
            dq_enabled=bool(data.get("dq_enabled", True)),
            countout_enabled=bool(data.get("countout_enabled", True)),
            time_limit_mins=tlim,
            starting_momentum=smom,
        )
        out.ensure_valid_win_condition()
        return out

    def summary_tag(self, match_mode: str = "SINGLES") -> str:
        """Compact broadcast badge string describing active non-default custom rules."""
        tags: list[str] = []
        if self.iron_man_mins > 0:
            tags.append(f"{self.iron_man_mins}M IRON MAN")
        elif self.falls_to_win >= 2:
            tags.append("2/3 FALLS")
        if not self.win_pin and self.win_sub and not self.win_ko:
            tags.append("SUB ONLY")
        elif not self.win_pin and not self.win_sub and self.win_ko:
            tags.append("KO ONLY")
        else:
            if not self.win_pin:
                tags.append("NO PIN")
            if not self.win_sub:
                tags.append("NO SUB")
            if self.win_ko:
                tags.append("KO ON")
        if self.win_cage_escape and match_mode == "STEEL CAGE":
            tags.append("CAGE ESCAPE")
        if not self.dq_enabled and match_mode in ("SINGLES", "TAG TEAM"):
            tags.append("NO DQ")
        if not self.countout_enabled and match_mode in ("SINGLES", "GAUNTLET"):
            tags.append("NO COUNTOUT")
        if self.time_limit_mins > 0 and self.iron_man_mins == 0:
            tags.append(f"{self.time_limit_mins}M LIMIT")
        if self.starting_momentum >= 100.0:
            tags.append("FINISHER START")
        elif self.starting_momentum >= 50.0:
            tags.append("50% MOM")
        return " • ".join(tags) if tags else "STANDARD RULES"


RULES_MODAL_ROWS: tuple[tuple[str, str, str], ...] = (
    ("falls_to_win", "FALL FORMAT", "1 Fall (Standard) or 2-out-of-3 Falls Classic"),
    ("iron_man_mins", "IRON MAN MATCH", "Timed match — most falls before 00:00 wins (OT on tie!)"),
    ("win_pin", "PINFALL VICTORY", "Allow winning by 1-2-3 Pinfall"),
    ("win_sub", "SUBMISSION VICTORY", "Allow winning by Submission Tap-Out"),
    ("win_ko", "KNOCKOUT (KO) FINISH", "Heavy strike/throw/finisher at 100% damage stops match"),
    ("win_cage_escape", "STEEL CAGE ESCAPE", "Climb over the top of the Blue Steel Cage to win"),
    ("dq_enabled", "DISQUALIFICATIONS", "Referee warnings & DQ on steel chair / dirty chokes"),
    ("countout_enabled", "10-COUNT RING-OUT", "10-second ringside count-out in Singles & Gauntlet"),
    ("time_limit_mins", "MATCH TIME LIMIT", "No Limit, or 5 / 10 / 15-min Broadway Time-Limit Draw"),
    ("starting_momentum", "STARTING MOMENTUM", "Start at 0%, 50%, or 100% Instant Finisher Ready!"),
    ("reset", "RESET STANDARD RULES", "Restore classic default arcade rules"),
    ("close", "DONE — RETURN TO SETUP", "Keep these custom rules for this match"),
)


class CustomRulesModal:
    """Interactive controller-first Custom Match Rules drawer for Match Setup & PPV Booker."""

    def __init__(self, rules: MatchRules | None = None) -> None:
        self.rules: MatchRules = rules if rules is not None else MatchRules()
        self.active: bool = False
        self.cursor: int = 0
        self.title_font = pygame.font.SysFont("segoeui", 22, bold=True)
        self.row_font = pygame.font.SysFont("segoeui", 14, bold=True)
        self.small_font = pygame.font.SysFont("segoeui", 12, bold=True)

    def open(self, rules: MatchRules | None = None) -> None:
        if rules is not None:
            self.rules = rules
        self.active = True
        self.cursor = 0

    def close(self) -> None:
        self.rules.ensure_valid_win_condition()
        self.active = False

    def _value_str(self, key: str) -> str:
        r = self.rules
        if key == "falls_to_win":
            return "2-OUT-OF-3 FALLS" if r.falls_to_win >= 2 else "ONE FALL"
        if key == "iron_man_mins":
            return f"{r.iron_man_mins} MIN IRON MAN" if r.iron_man_mins > 0 else "OFF"
        if key == "win_pin":
            return "ON" if r.win_pin else "OFF"
        if key == "win_sub":
            return "ON" if r.win_sub else "OFF"
        if key == "win_ko":
            return "ON (100% DMG)" if r.win_ko else "OFF"
        if key == "win_cage_escape":
            return "ON (CLIMB OVER)" if r.win_cage_escape else "OFF (PIN/SUB)"
        if key == "dq_enabled":
            return "ON" if r.dq_enabled else "OFF (NO DQ)"
        if key == "countout_enabled":
            return "ON (10-COUNT)" if r.countout_enabled else "OFF"
        if key == "time_limit_mins":
            return f"{r.time_limit_mins} MIN DRAW" if r.time_limit_mins > 0 else "NO LIMIT"
        if key == "starting_momentum":
            return f"{int(r.starting_momentum)}%"
        return ""

    def adjust(self, delta: int) -> str:
        key = RULES_MODAL_ROWS[self.cursor][0]
        r = self.rules
        if key == "falls_to_win":
            i = FALLS_CHOICES.index(r.falls_to_win) if r.falls_to_win in FALLS_CHOICES else 0
            r.falls_to_win = FALLS_CHOICES[(i + delta) % len(FALLS_CHOICES)]
            if r.falls_to_win >= 2:
                r.iron_man_mins = 0
            return "changed"
        if key == "iron_man_mins":
            i = IRON_MAN_CHOICES.index(r.iron_man_mins) if r.iron_man_mins in IRON_MAN_CHOICES else 0
            r.iron_man_mins = IRON_MAN_CHOICES[(i + delta) % len(IRON_MAN_CHOICES)]
            if r.iron_man_mins > 0:
                r.falls_to_win = 1
                r.time_limit_mins = 0
            return "changed"
        if key == "win_pin":
            r.win_pin = not r.win_pin
            r.ensure_valid_win_condition()
            return "changed"
        if key == "win_sub":
            r.win_sub = not r.win_sub
            r.ensure_valid_win_condition()
            return "changed"
        if key == "win_ko":
            r.win_ko = not r.win_ko
            r.ensure_valid_win_condition()
            return "changed"
        if key == "win_cage_escape":
            r.win_cage_escape = not r.win_cage_escape
            return "changed"
        if key == "dq_enabled":
            r.dq_enabled = not r.dq_enabled
            return "changed"
        if key == "countout_enabled":
            r.countout_enabled = not r.countout_enabled
            return "changed"
        if key == "time_limit_mins":
            i = TIME_LIMIT_CHOICES.index(r.time_limit_mins) if r.time_limit_mins in TIME_LIMIT_CHOICES else 0
            r.time_limit_mins = TIME_LIMIT_CHOICES[(i + delta) % len(TIME_LIMIT_CHOICES)]
            if r.time_limit_mins > 0:
                r.iron_man_mins = 0
            return "changed"
        if key == "starting_momentum":
            i = START_MOMENTUM_CHOICES.index(r.starting_momentum) if r.starting_momentum in START_MOMENTUM_CHOICES else 0
            r.starting_momentum = START_MOMENTUM_CHOICES[(i + delta) % len(START_MOMENTUM_CHOICES)]
            return "changed"
        if key == "reset" and delta == 0:
            r.reset_defaults()
            return "changed"
        if key == "close" and delta == 0:
            self.close()
            return "close"
        return ""

    def handle_key(self, key: int) -> str:
        if not self.active:
            return ""
        if key in (pygame.K_ESCAPE, pygame.K_BACKSPACE, pygame.K_u):
            self.close()
            return "close"
        if key in (pygame.K_UP, pygame.K_w):
            self.cursor = (self.cursor - 1) % len(RULES_MODAL_ROWS)
            return "move"
        if key in (pygame.K_DOWN, pygame.K_s):
            self.cursor = (self.cursor + 1) % len(RULES_MODAL_ROWS)
            return "move"
        if key in (pygame.K_LEFT, pygame.K_a):
            return self.adjust(-1)
        if key in (pygame.K_RIGHT, pygame.K_d):
            return self.adjust(+1)
        if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
            rk = RULES_MODAL_ROWS[self.cursor][0]
            if rk in ("reset", "close"):
                return self.adjust(0)
            return self.adjust(+1)
        return ""

    def handle_pad_button(self, act_pad: str) -> str:
        if not self.active:
            return ""
        if act_pad in ("B", "BACK"):
            self.close()
            return "close"
        if act_pad in ("A", "START"):
            rk = RULES_MODAL_ROWS[self.cursor][0]
            if rk in ("reset", "close"):
                return self.adjust(0)
            return self.adjust(+1)
        return ""

    def draw(self, surf: pygame.Surface, match_mode: str = "SINGLES") -> None:
        if not self.active:
            return
        dim = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
        dim.fill((6, 9, 18, 192))
        surf.blit(dim, (0, 0))

        pw, ph = 820, 540
        panel = pygame.Rect(WINDOW_W // 2 - pw // 2, WINDOW_H // 2 - ph // 2, pw, ph)
        pygame.draw.rect(surf, (15, 19, 32), panel, border_radius=12)
        pygame.draw.rect(surf, (248, 214, 58), panel, 3, border_radius=12)

        ht = self.title_font.render(f"CUSTOM MATCH RULES  —  {match_mode}", True, (255, 236, 128))
        surf.blit(ht, (panel.x + 22, panel.y + 14))
        tag_s = self.rules.summary_tag(match_mode)
        st = self.small_font.render(f"ACTIVE: {tag_s}", True, (118, 242, 168))
        surf.blit(st, (panel.x + 22, panel.y + 44))
        pygame.draw.line(surf, (56, 70, 102), (panel.x + 18, panel.y + 66), (panel.right - 18, panel.y + 66), 1)

        row_h = 34
        y0 = panel.y + 76
        for idx, (rk, label, desc) in enumerate(RULES_MODAL_ROWS):
            sel = (idx == self.cursor)
            rr = pygame.Rect(panel.x + 20, y0 + idx * row_h, pw - 40, row_h - 4)
            is_act = rk in ("reset", "close")
            bg = (42, 52, 78) if sel else ((24, 34, 50) if is_act else (20, 24, 38))
            bd = (255, 224, 68) if sel else (48, 58, 80)
            pygame.draw.rect(surf, bg, rr, border_radius=6)
            pygame.draw.rect(surf, bd, rr, 2 if sel else 1, border_radius=6)

            pref = "> " if sel else "  "
            lcol = (255, 240, 128) if sel else ((144, 214, 252) if is_act else (232, 238, 248))
            surf.blit(self.row_font.render(pref + label, True, lcol), (rr.x + 10, rr.y + 6))

            val = self._value_str(rk)
            if val:
                vd = f"< {val} >" if sel else val
                vcol = (255, 255, 255) if sel else (188, 224, 246)
                surf.blit(self.row_font.render(vd, True, vcol), (rr.x + 245, rr.y + 6))

            d_surf = self.small_font.render(desc, True, (186, 198, 218) if sel else (132, 146, 168))
            max_dw = rr.right - (rr.x + 435) - 8
            if d_surf.get_width() > max_dw > 0:
                nh = max(8, int(round(d_surf.get_height() * (max_dw / float(d_surf.get_width())))))
                d_surf = pygame.transform.smoothscale(d_surf, (max_dw, nh))
            surf.blit(d_surf, (rr.x + 435, rr.y + 8))

        foot = self.small_font.render("UP/DOWN: Select Rule  |  LEFT/RIGHT or A/ENTER: Toggle  |  U / B / ESC: Done", True, (166, 182, 206))
        surf.blit(foot, (panel.centerx - foot.get_width() // 2, panel.bottom - 24))
