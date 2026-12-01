"""RC4: King of the Ring (KOTR) 8-Man & 16-Man Single-Elimination Bracket Tournament Mode.

Features:
  - 8-Legend (Quarterfinals -> Semifinals -> KOTR Final) or 16-Legend (Round of 16 -> QF -> SF -> Final)
    single-elimination brackets drawn from the full 24-Legend roster (zero duplicates).
  - Configurable Arena/PPV Theme, CPU Difficulty, Grapple Mode, and optional Damage Carryover
    (0% Fresh / 25% Endurance / 50% Iron Gauntlet) between consecutive tournament rounds!
  - Deterministic seeded CPU bracket simulation producing realistic winners, finish methods,
    and 5-Star Classic Match Ratings across the opposite bracket.
  - Dedicated 1280x720 32-Bit Arcade Tournament Hub (`TournamentHubScreen`) featuring both
    Tournament Setup and a live Visual Bracket Tree + King of the Ring Crown Ceremony!
"""

from __future__ import annotations

import json
import math
import os
import random
from typing import Any

import pygame

from match_rating import draw_star_rating, grade_for_stars
from menu_system import read_menu_pad_dir
from ui_kit import (
    THEME,
    display_font,
    draw_backdrop,
    draw_panel,
    draw_prompt_bar,
    draw_section_label,
    draw_select_bar,
    draw_slant,
    render_spaced,
)
from ui_kit import font as ui_font
from ring import RING_THEMES
from roster import ROSTER, ROSTER_BY_ID

WINDOW_W, WINDOW_H = 1280, 720

KOTR_SIZES: tuple[int, ...] = (8, 16)
KOTR_CARRYOVER_OPTS: tuple[int, ...] = (0, 25, 50)
KOTR_DIFF_OPTS: tuple[str, ...] = ("EASY", "NORMAL", "HARD")
KOTR_GRAPPLE_OPTS: tuple[str, ...] = ("MASH", "TIMING")



def _glyph_safe(text: str) -> str:
    """Modern UI faces lack ★/►: render star ratings as '4.00 STARS' and drop arrow glyphs."""
    import re as _re
    s = _re.sub(r"(\d)\s*★", lambda m: m.group(1) + " STARS", str(text))
    return s.replace("★", "").replace("►", "").replace("▶", "")


def _render_fit(font: pygame.font.Font, text: str, color: tuple[int, int, int], max_w: int) -> pygame.Surface:
    surf = font.render(text, True, color)
    if surf.get_width() > max_w > 0:
        nh = max(8, int(round(surf.get_height() * (max_w / float(surf.get_width())))))
        surf = pygame.transform.smoothscale(surf, (max_w, nh))
    return surf


def _round_label(round_idx: int, total_rounds: int) -> str:
    rem = total_rounds - round_idx
    if rem == 1:
        return "KING OF THE RING FINAL"
    if rem == 2:
        return "SEMIFINALS"
    if rem == 3:
        return "QUARTERFINALS"
    return "ROUND OF 16"


def simulate_cpu_match(
    a_id: str,
    b_id: str,
    rng: random.Random,
    *,
    is_final: bool = False,
    match_mode: str = "SINGLES",
) -> dict[str, Any]:
    """Deterministically simulate a CPU-vs-CPU tournament or PPV match with realistic finish & star rating."""
    ea = ROSTER_BY_ID.get(a_id, ROSTER[0])
    eb = ROSTER_BY_ID.get(b_id, ROSTER[1])
    score_a = float(ea.get("power", 1.0)) * 0.55 + float(ea.get("speed", 1.0)) * 0.45 + rng.uniform(-0.18, 0.18)
    score_b = float(eb.get("power", 1.0)) * 0.55 + float(eb.get("speed", 1.0)) * 0.45 + rng.uniform(-0.18, 0.18)
    win_e, lose_e = (ea, eb) if score_a >= score_b else (eb, ea)

    if match_mode == "LADDER":
        finish = "ladder"
        finish_txt = "BELT UNHOOKED"
    elif win_e.get("finisher_type") == "submission" and rng.random() < 0.58:
        finish = "submission"
        finish_txt = f"SUB ({win_e['finisher']})"
    else:
        finish = "pinfall"
        finish_txt = f"PIN ({win_e['finisher']})"

    # Closer matchups & finals yield higher classic ratings!
    closeness = max(0.0, 1.0 - abs(score_a - score_b) * 3.0)
    raw_stars = 2.50 + closeness * 1.35 + (0.45 if is_final else 0.0) + rng.uniform(-0.25, 0.55)
    stars = round(max(1.50, min(5.00, raw_stars)) * 4.0) / 4.0
    return {
        "winner_id": win_e["id"],
        "winner_name": win_e["name"],
        "loser_id": lose_e["id"],
        "finish_reason": finish,
        "finish_text": finish_txt,
        "stars": stars,
        "grade": grade_for_stars(stars),
        "moment": f"{win_e['name']} HITS {win_e['finisher']} FOR THE WIN!",
    }


def draw_kotr_crown(surf: pygame.Surface, rect: pygame.Rect, lit: bool = True) -> None:
    """Draw a gleaming 32-bit arcade King of the Ring Gold Crown emblem."""
    cx, cy = rect.centerx, rect.centery
    w, h = rect.w, rect.h
    g_main = (248, 206, 46) if lit else (96, 92, 82)
    g_hi = (255, 244, 158) if lit else (132, 128, 118)
    g_out = (128, 76, 14) if lit else (36, 38, 46)
    gem_r = (224, 38, 52) if lit else (64, 54, 58)
    gem_b = (42, 132, 236) if lit else (52, 62, 74)

    base_y = rect.bottom - max(4, h // 6)
    top_y = rect.y + max(4, h // 7)
    mid_y = cy + h // 10
    pts = [
        (rect.x + w // 8, base_y),
        (rect.x + w // 10, top_y + h // 6),
        (rect.x + w * 3 // 10, mid_y),
        (cx, top_y),
        (rect.right - w * 3 // 10, mid_y),
        (rect.right - w // 10, top_y + h // 6),
        (rect.right - w // 8, base_y),
    ]
    pygame.draw.polygon(surf, (12, 12, 18), [(px, py + 2) for px, py in pts])
    pygame.draw.polygon(surf, g_main, pts)
    pygame.draw.polygon(surf, g_out, pts, 2)
    band = pygame.Rect(rect.x + w // 8, base_y - max(6, h // 5), w - w // 4, max(6, h // 5))
    pygame.draw.rect(surf, g_hi, band, border_radius=2)
    pygame.draw.rect(surf, g_out, band, 1, border_radius=2)
    # Crown tips & royal gems
    for tx, ty in ((rect.x + w // 10, top_y + h // 6), (cx, top_y), (rect.right - w // 10, top_y + h // 6)):
        pygame.draw.circle(surf, g_hi, (tx, ty), max(2, h // 11))
        pygame.draw.circle(surf, g_out, (tx, ty), max(2, h // 11), 1)
    pygame.draw.circle(surf, gem_r, (cx, band.centery), max(2, band.h // 3))
    pygame.draw.circle(surf, gem_b, (cx - w // 5, band.centery), max(2, band.h // 4))
    pygame.draw.circle(surf, gem_b, (cx + w // 5, band.centery), max(2, band.h // 4))


class TournamentState:
    """Authoritative King of the Ring 8-Man / 16-Man Bracket State with JSON persistence."""

    def __init__(self, save_path: str | None = None) -> None:
        self.save_path = save_path
        self.active: bool = False
        self.size: int = 8
        self.player_id: str = "bret"
        self.ring_theme: str = "WRESTLEMANIA"
        self.grapple_mode: str = "MASH"
        self.ai_difficulty: str = "NORMAL"
        self.carryover_pct: int = 25
        self.seed: int = 1993
        self.rounds: list[list[dict[str, Any]]] = []
        self.current_round: int = 0
        self.player_eliminated: bool = False
        self.player_damage_carryover: float = 0.0
        self.champion_id: str = ""
        self.completed: bool = False
        self.last_banner: str = ""
        self.last_save_error: str = ""

    @property
    def total_rounds(self) -> int:
        return len(self.rounds)

    def new_tournament(
        self,
        player_id: str,
        size: int = 8,
        ring_theme: str = "WRESTLEMANIA",
        grapple_mode: str = "MASH",
        ai_difficulty: str = "NORMAL",
        carryover_pct: int = 25,
        seed: int | None = None,
    ) -> None:
        pid = player_id if player_id in ROSTER_BY_ID else "bret"
        sz = 16 if (int(size) >= 16 and len(ROSTER) >= 16) else 8   # 16-man needs a 16-legend active roster
        self.active = True
        self.size = sz
        self.player_id = pid
        self.ring_theme = ring_theme if ring_theme in RING_THEMES else "WRESTLEMANIA"
        self.grapple_mode = grapple_mode if grapple_mode in KOTR_GRAPPLE_OPTS else "MASH"
        self.ai_difficulty = ai_difficulty if ai_difficulty in KOTR_DIFF_OPTS else "NORMAL"
        self.carryover_pct = int(carryover_pct) if int(carryover_pct) in KOTR_CARRYOVER_OPTS else 0
        self.seed = int(seed) if seed is not None else random.SystemRandom().randrange(1, 2**30)
        rng = random.Random(self.seed)

        others = [r["id"] for r in ROSTER if r["id"] != pid]
        rng.shuffle(others)
        field_ids = [pid] + others[: sz - 1]
        # Place player at seed 0 so their path climbs from Top-Left straight to the KOTR Crown!
        num_rounds = int(round(math.log2(sz)))
        self.rounds = []
        r0: list[dict[str, Any]] = []
        for m_i in range(sz // 2):
            a_id = field_ids[m_i * 2]
            b_id = field_ids[m_i * 2 + 1]
            r0.append({
                "round_idx": 0,
                "match_idx": m_i,
                "a_id": a_id,
                "b_id": b_id,
                "winner_id": "",
                "finish_text": "",
                "stars": 0.0,
                "is_player": (pid in (a_id, b_id)),
            })
        self.rounds.append(r0)
        for r_i in range(1, num_rounds):
            cnt = sz // (2 ** (r_i + 1))
            self.rounds.append([
                {
                    "round_idx": r_i,
                    "match_idx": m_i,
                    "a_id": "",
                    "b_id": "",
                    "winner_id": "",
                    "finish_text": "",
                    "stars": 0.0,
                    "is_player": False,
                }
                for m_i in range(cnt)
            ])

        self.current_round = 0
        self.player_eliminated = False
        self.player_damage_carryover = 0.0
        self.champion_id = ""
        self.completed = False
        self.last_banner = f"{sz}-LEGEND KING OF THE RING BRACKET SET!  ROUND 1 READY!"
        self.save()

    def player_next_match(self) -> dict[str, Any] | None:
        if not self.active or self.completed or self.player_eliminated:
            return None
        if self.current_round >= len(self.rounds):
            return None
        for m in self.rounds[self.current_round]:
            if not m["winner_id"] and self.player_id in (m["a_id"], m["b_id"]):
                return m
        return None

    def build_player_match_cfg(self) -> dict[str, Any] | None:
        m = self.player_next_match()
        if m is None:
            return None
        opp_id = m["b_id"] if m["a_id"] == self.player_id else m["a_id"]
        is_final = (self.current_round == self.total_rounds - 1)
        r_lbl = _round_label(self.current_round, self.total_rounds)
        # Escalate CPU difficulty slightly in Finals if on EASY/NORMAL
        diff = "HARD" if (is_final and self.ai_difficulty == "NORMAL") else self.ai_difficulty
        cfg: dict[str, Any] = {
            "roster_ids": [self.player_id, opp_id],
            "p2_is_human": False,
            "tag_control_mode": "1P_CPU",
            "match_mode": "SINGLES",
            "ring_theme": self.ring_theme,
            "grapple_mode": self.grapple_mode,
            "ai_difficulty": diff,
            "tournament_meta": {
                "round_idx": self.current_round,
                "match_idx": m["match_idx"],
                "total_rounds": self.total_rounds,
                "round_label": r_lbl,
                "is_final": is_final,
                "opp_id": opp_id,
                "size": self.size,
                "banner": f"KOTR {r_lbl}!",
            },
        }
        if self.player_damage_carryover > 0.5:
            cfg["starting_damage"] = {self.player_id: round(self.player_damage_carryover, 1)}
        return cfg

    def _populate_next_round(self, finished_round: int) -> None:
        nxt = finished_round + 1
        if nxt >= len(self.rounds):
            final_m = self.rounds[finished_round][0]
            self.champion_id = str(final_m.get("winner_id", ""))
            self.completed = True
            return
        cur_ms = self.rounds[finished_round]
        nxt_ms = self.rounds[nxt]
        for i, nm in enumerate(nxt_ms):
            a_id = cur_ms[i * 2]["winner_id"]
            b_id = cur_ms[i * 2 + 1]["winner_id"]
            nm["a_id"] = a_id
            nm["b_id"] = b_id
            nm["is_player"] = (self.player_id in (a_id, b_id)) and (not self.player_eliminated)
        self.current_round = nxt

    def _sim_remaining_in_round(self, r_idx: int) -> None:
        if r_idx >= len(self.rounds):
            return
        is_final = (r_idx == self.total_rounds - 1)
        for m in self.rounds[r_idx]:
            if m["winner_id"]:
                continue
            rng = random.Random(self.seed + r_idx * 97 + m["match_idx"] * 13 + 7)
            res = simulate_cpu_match(m["a_id"], m["b_id"], rng, is_final=is_final)
            m["winner_id"] = res["winner_id"]
            m["finish_text"] = res["finish_text"]
            m["stars"] = res["stars"]

    def record_player_match_result(
        self,
        player_won: bool,
        *,
        finish_reason: str = "pinfall",
        stars: float = 3.5,
        player_end_damage: float = 0.0,
    ) -> dict[str, Any]:
        """Commit player's KOTR bout, simulate opposite-bracket CPU bouts, and advance round!"""
        m = self.player_next_match()
        if m is None:
            return {"won": bool(player_won), "crowned": False, "eliminated": self.player_eliminated, "message": ""}

        opp_id = m["b_id"] if m["a_id"] == self.player_id else m["a_id"]
        opp_name = ROSTER_BY_ID.get(opp_id, ROSTER[0])["name"]
        p_name = ROSTER_BY_ID.get(self.player_id, ROSTER[0])["name"]
        m["winner_id"] = self.player_id if player_won else opp_id
        m["finish_text"] = (finish_reason or "pinfall").upper()
        m["stars"] = round(float(stars), 2)

        if player_won:
            # Optional damage carryover for endurance stakes (capped cleanly at 55% so next bout stays winnable!)
            self.player_damage_carryover = min(55.0, max(0.0, float(player_end_damage) * (self.carryover_pct / 100.0)))
        else:
            self.player_eliminated = True
            self.player_damage_carryover = 0.0

        # Simulate every other match in the current round so bracket fills cleanly!
        r_done = self.current_round
        self._sim_remaining_in_round(r_done)
        self._populate_next_round(r_done)

        crowned = bool(self.completed and self.champion_id == self.player_id)
        if crowned:
            msg = f"ALL HAIL THE KING!!  {p_name} WINS THE {self.size}-MAN KING OF THE RING!!"
        elif player_won:
            nxt_lbl = _round_label(self.current_round, self.total_rounds)
            carry_s = f" (CARRYOVER: {self.player_damage_carryover:.0f}% DMG)" if self.player_damage_carryover > 0.5 else ""
            msg = f"{p_name} DEFEATS {opp_name} ({stars:.2f}★)! ADVANCED TO {nxt_lbl}!{carry_s}"
        else:
            msg = f"ELIMINATED BY {opp_name} IN {_round_label(r_done, self.total_rounds)}! SIM REST OR START NEW BRACKET."

        self.last_banner = msg
        self.save()
        return {
            "won": bool(player_won),
            "crowned": crowned,
            "eliminated": self.player_eliminated,
            "champion_id": self.champion_id,
            "message": msg,
        }

    def sim_to_completion(self) -> str:
        """Simulate all remaining rounds to crown a tournament champion."""
        while self.active and not self.completed and self.current_round < len(self.rounds):
            r_cur = self.current_round
            self._sim_remaining_in_round(r_cur)
            self._populate_next_round(r_cur)
        if self.champion_id:
            cname = ROSTER_BY_ID.get(self.champion_id, ROSTER[0])["name"]
            self.last_banner = f"KING OF THE RING CHAMPION:  {cname}!!"
            self.save()
        return self.champion_id

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": 1,
            "active": self.active,
            "size": self.size,
            "player_id": self.player_id,
            "ring_theme": self.ring_theme,
            "grapple_mode": self.grapple_mode,
            "ai_difficulty": self.ai_difficulty,
            "carryover_pct": self.carryover_pct,
            "seed": self.seed,
            "rounds": self.rounds,
            "current_round": self.current_round,
            "player_eliminated": self.player_eliminated,
            "player_damage_carryover": self.player_damage_carryover,
            "champion_id": self.champion_id,
            "completed": self.completed,
            "last_banner": self.last_banner,
        }

    def save(self, path: str | None = None) -> bool:
        target = path or self.save_path
        if not target:
            return False
        tmp = f"{target}.tmp"
        try:
            parent = os.path.dirname(os.path.abspath(target))
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.to_dict(), fh, indent=2)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, target)
            self.last_save_error = ""
            return True
        except OSError as exc:
            self.last_save_error = f"KOTR save error: {exc.strerror or type(exc).__name__}"
            return False

    def load(self, path: str | None = None) -> bool:
        target = path or self.save_path
        if not target or not os.path.exists(target):
            return False
        try:
            with open(target, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if not isinstance(data, dict) or not data.get("rounds"):
                return False
            self.active = bool(data.get("active", False))
            self.size = 16 if int(data.get("size", 8)) >= 16 else 8
            pid = str(data.get("player_id", "bret"))
            self.player_id = pid if pid in ROSTER_BY_ID else "bret"
            self.ring_theme = str(data.get("ring_theme", "WRESTLEMANIA"))
            self.grapple_mode = str(data.get("grapple_mode", "MASH"))
            self.ai_difficulty = str(data.get("ai_difficulty", "NORMAL"))
            self.carryover_pct = int(data.get("carryover_pct", 25))
            self.seed = int(data.get("seed", 1993))
            self.rounds = list(data.get("rounds", []))
            self.current_round = int(data.get("current_round", 0))
            self.player_eliminated = bool(data.get("player_eliminated", False))
            self.player_damage_carryover = float(data.get("player_damage_carryover", 0.0))
            self.champion_id = str(data.get("champion_id", ""))
            self.completed = bool(data.get("completed", False))
            self.last_banner = str(data.get("last_banner", ""))
            self.last_save_error = ""
            return True
        except Exception as exc:
            self.last_save_error = f"KOTR load error: {type(exc).__name__}"
            return False


class TournamentHubScreen:
    """1280x720 32-Bit Arcade King of the Ring Setup & Interactive Visual Bracket Tree Screen."""

    SETUP_ROWS: tuple[str, ...] = ("size", "player", "arena", "carryover", "difficulty", "grapple", "start", "back")

    def __init__(self, portraits: dict[str, pygame.Surface], state: TournamentState) -> None:
        self.state = state
        self.portraits = portraits
        self.subview: str = "bracket" if state.active else "setup"
        self.setup_cursor: int = 0
        self.bracket_cursor: int = 0
        self.axis_cooldown: float = 0.0
        self.anim_time: float = 0.0

        self.sel_size_idx: int = 0  # 8-Man
        self.sel_player_idx: int = 2  # Bret Hart default!
        self.sel_arena_idx: int = RING_THEMES.index("WRESTLEMANIA") if "WRESTLEMANIA" in RING_THEMES else 0
        self.sel_carry_idx: int = 1  # 25%
        self.sel_diff_idx: int = 1   # NORMAL
        self.sel_grap_idx: int = 0   # MASH

        self.hero_font = pygame.font.SysFont("impact", 32)
        self.title_font = pygame.font.SysFont("segoeui", 22, bold=True)
        self.sec_font = pygame.font.SysFont("segoeui", 15, bold=True)
        self.row_font = pygame.font.SysFont("segoeui", 13, bold=True)
        self.small_font = pygame.font.SysFont("segoeui", 11, bold=True)
        self.badge_font = pygame.font.SysFont("segoeui", 10, bold=True)

        self._heads: dict[str, pygame.Surface] = {}
        self._mini: dict[str, pygame.Surface] = {}
        for wid, raw in portraits.items():
            src = raw if isinstance(raw, pygame.Surface) else raw["lift"]["R"][0][0]
            self._heads[wid] = pygame.transform.scale(src, (96, 96))
            self._mini[wid] = pygame.transform.scale(src, (28, 28))

    def open(self) -> None:
        self.subview = "bracket" if self.state.active else "setup"
        self.setup_cursor = 0
        self.bracket_cursor = 0

    def _bracket_actions(self) -> list[tuple[str, str]]:
        acts: list[tuple[str, str]] = []
        nxt = self.state.player_next_match()
        if nxt is not None:
            opp_id = nxt["b_id"] if nxt["a_id"] == self.state.player_id else nxt["a_id"]
            opp_n = ROSTER_BY_ID.get(opp_id, ROSTER[0])["name"]
            acts.append(("play_next", f"PLAY {_round_label(self.state.current_round, self.state.total_rounds)} vs {opp_n}"))
        elif not self.state.completed:
            acts.append(("sim_rest", "SIMULATE REMAINING ROUNDS"))
        acts.append(("new_bracket", "NEW TOURNAMENT BRACKET"))
        acts.append(("back", "RETURN TO HOME"))
        return acts

    def _adjust_setup(self, delta: int) -> str:
        rk = self.SETUP_ROWS[self.setup_cursor]
        if rk == "size":
            n_sizes = sum(1 for z in KOTR_SIZES if z <= max(8, len(ROSTER)))   # sizes the active roster fills
            self.sel_size_idx = (self.sel_size_idx + delta) % n_sizes
            return "move"
        if rk == "player":
            self.sel_player_idx = (self.sel_player_idx + delta) % len(ROSTER)
            return "move"
        if rk == "arena":
            self.sel_arena_idx = (self.sel_arena_idx + delta) % len(RING_THEMES)
            return "move"
        if rk == "carryover":
            self.sel_carry_idx = (self.sel_carry_idx + delta) % len(KOTR_CARRYOVER_OPTS)
            return "move"
        if rk == "difficulty":
            self.sel_diff_idx = (self.sel_diff_idx + delta) % len(KOTR_DIFF_OPTS)
            return "move"
        if rk == "grapple":
            self.sel_grap_idx = (self.sel_grap_idx + delta) % len(KOTR_GRAPPLE_OPTS)
            return "move"
        return ""

    def handle_key(self, key: int) -> tuple[str, dict[str, Any] | None]:
        """Returns (action, match_cfg_or_None): 'move', 'launch', 'back', 'stay', ''."""
        if self.subview == "setup":
            if key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                if self.state.active:
                    self.subview = "bracket"
                    return "stay", None
                return "back", None
            if key in (pygame.K_UP, pygame.K_w):
                self.setup_cursor = (self.setup_cursor - 1) % len(self.SETUP_ROWS)
                return "move", None
            if key in (pygame.K_DOWN, pygame.K_s):
                self.setup_cursor = (self.setup_cursor + 1) % len(self.SETUP_ROWS)
                return "move", None
            if key in (pygame.K_LEFT, pygame.K_a):
                return self._adjust_setup(-1), None
            if key in (pygame.K_RIGHT, pygame.K_d):
                return self._adjust_setup(+1), None
            if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
                rk = self.SETUP_ROWS[self.setup_cursor]
                if rk == "start":
                    self.state.new_tournament(
                        player_id=ROSTER[self.sel_player_idx]["id"],
                        size=KOTR_SIZES[self.sel_size_idx],
                        ring_theme=RING_THEMES[self.sel_arena_idx],
                        grapple_mode=KOTR_GRAPPLE_OPTS[self.sel_grap_idx],
                        ai_difficulty=KOTR_DIFF_OPTS[self.sel_diff_idx],
                        carryover_pct=KOTR_CARRYOVER_OPTS[self.sel_carry_idx],
                    )
                    self.subview = "bracket"
                    self.bracket_cursor = 0
                    return "stay", None
                if rk == "back":
                    return "back", None
                return self._adjust_setup(+1), None
            return "", None

        # Bracket View
        acts = self._bracket_actions()
        self.bracket_cursor = max(0, min(len(acts) - 1, self.bracket_cursor))
        if key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            return "back", None
        if key in (pygame.K_LEFT, pygame.K_a, pygame.K_UP, pygame.K_w):
            self.bracket_cursor = (self.bracket_cursor - 1) % len(acts)
            return "move", None
        if key in (pygame.K_RIGHT, pygame.K_d, pygame.K_DOWN, pygame.K_s, pygame.K_TAB):
            self.bracket_cursor = (self.bracket_cursor + 1) % len(acts)
            return "move", None
        if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
            aid = acts[self.bracket_cursor][0]
            if aid == "play_next":
                cfg = self.state.build_player_match_cfg()
                if cfg is not None:
                    return "launch", cfg
            elif aid == "sim_rest":
                self.state.sim_to_completion()
                self.bracket_cursor = 0
                return "stay", None
            elif aid == "new_bracket":
                self.subview = "setup"
                self.setup_cursor = 0
                return "stay", None
            elif aid == "back":
                return "back", None
        return "", None

    def handle_pad_button(self, act_pad: str) -> tuple[str, dict[str, Any] | None]:
        if act_pad in ("B", "BACK"):
            return self.handle_key(pygame.K_ESCAPE)
        if act_pad in ("A", "START"):
            return self.handle_key(pygame.K_RETURN)
        return "", None

    def update(self, dt: float, pad1, sfx=None) -> None:
        self.anim_time += dt
        if self.axis_cooldown > 0.0:
            self.axis_cooldown = max(0.0, self.axis_cooldown - dt)
        if pad1 is not None and self.axis_cooldown <= 0.0:
            dx, dy = read_menu_pad_dir(pad1)
            if self.subview == "setup":
                if abs(dy) >= abs(dx) and dy != 0:
                    self.setup_cursor = (self.setup_cursor + dy) % len(self.SETUP_ROWS)
                    if sfx:
                        sfx.play("ui_move")
                    self.axis_cooldown = 0.20
                elif dx != 0:
                    if self._adjust_setup(dx) and sfx:
                        sfx.play("ui_move")
                    self.axis_cooldown = 0.20
            else:
                step = dx if abs(dx) >= abs(dy) else dy
                if step != 0:
                    acts = self._bracket_actions()
                    self.bracket_cursor = (self.bracket_cursor + step) % len(acts)
                    if sfx:
                        sfx.play("ui_move")
                    self.axis_cooldown = 0.20

    def draw(self, surf: pygame.Surface) -> None:
        gold = THEME["gold"]
        draw_backdrop(surf, gold, self.anim_time)
        band = pygame.Surface((WINDOW_W, 66), pygame.SRCALPHA)
        band.fill((0, 0, 0, 160))
        surf.blit(band, (0, 0))
        pygame.draw.rect(surf, gold, (0, 65, WINDOW_W, 2))
        draw_kotr_crown(surf, pygame.Rect(18, 10, 56, 44), lit=True)
        surf.blit(render_spaced(ui_font(10), "SINGLE-ELIMINATION 8 OR 16-MAN BRACKET  /  OPTIONAL DAMAGE CARRYOVER", THEME["dim"], 2), (90, 8))
        ht = _render_fit(display_font(32), "KING OF THE RING", THEME["text"], 600)
        surf.blit(ht, (88, 20))
        surf.blit(render_spaced(ui_font(12), "CHAMPIONSHIP TOURNAMENT", gold, 3), (98 + ht.get_width(), 36))

        if self.subview == "setup":
            self._draw_setup(surf)
        else:
            self._draw_bracket(surf)

    def _draw_setup(self, surf: pygame.Surface) -> None:
        gold = THEME["gold"]
        ent = ROSTER[self.sel_player_idx]
        lp = pygame.Rect(42, 84, 690, 580)
        rp = pygame.Rect(754, 84, 484, 580)
        draw_panel(surf, lp, accent=gold)
        draw_panel(surf, rp, accent=ent["color"])

        draw_section_label(surf, lp.x + 20, lp.y + 16, "TOURNAMENT CONFIGURATION", gold)
        rows = [
            ("size", "BRACKET SIZE", f"{KOTR_SIZES[self.sel_size_idx]}-LEGEND SINGLE ELIMINATION", "3 rounds (8-Man) or 4 rounds (16-Man)"),
            ("player", "YOUR SUPERSTAR", ent["name"], f"{ent['nickname']} • {ent['finisher']}"),
            ("arena", "TOURNAMENT ARENA", RING_THEMES[self.sel_arena_idx], "PPV venue hosting every tournament round"),
            ("carryover", "DAMAGE CARRYOVER", f"{KOTR_CARRYOVER_OPTS[self.sel_carry_idx]}% BETWEEN ROUNDS", "0% Fresh • 25% Endurance • 50% Iron Gauntlet"),
            ("difficulty", "CPU DIFFICULTY", KOTR_DIFF_OPTS[self.sel_diff_idx], "Finalist steps up the challenge automatically"),
            ("grapple", "GRAPPLE MODE", KOTR_GRAPPLE_OPTS[self.sel_grap_idx], "Classic MASH tug-of-war or 1-button TIMING"),
            ("start", "GENERATE BRACKET & BEGIN!", "ENTER THE TOURNAMENT", "Seed the bracket and begin Round 1"),
            ("back", "RETURN TO HOME", "", "Go back to main title hub"),
        ]
        y0 = lp.y + 44
        for idx, (rk, lbl, val, desc) in enumerate(rows):
            sel = (idx == self.setup_cursor)
            rr = pygame.Rect(lp.x + 18, y0 + idx * 65, lp.w - 36, 57)
            is_go = (rk == "start")
            if sel:
                draw_select_bar(surf, rr, gold, self.anim_time)
            else:
                draw_slant(surf, rr, (0, 0, 0), 12, alpha=120)
                if is_go:
                    draw_slant(surf, pygame.Rect(rr.x, rr.y, 18, rr.h), gold, 12)
            tcol = THEME["select_text"] if sel else THEME["text"]
            tx = rr.x + 30
            surf.blit(ui_font(16).render(lbl, True, tcol), (tx, rr.y + 7))
            if val:
                vd = f"<  {val}  >" if (sel and rk not in ("start", "back")) else val
                vt = _render_fit(ui_font(15), vd.upper(), (150, 20, 34) if sel else gold, 300)
                surf.blit(vt, (rr.right - vt.get_width() - 22, rr.y + 8))
            surf.blit(_render_fit(self.small_font, desc.upper(), (70, 72, 84) if sel else THEME["dim"], rr.w - 50), (tx, rr.y + 33))

        # Right preview card: Superstar + KOTR Crown
        draw_kotr_crown(surf, pygame.Rect(rp.centerx - 64, rp.y + 24, 128, 92), lit=True)
        tt = display_font(26).render("THE KING'S THRONE", True, gold)
        surf.blit(tt, (rp.centerx - tt.get_width() // 2, rp.y + 120))
        hbox = pygame.Rect(rp.centerx - 52, rp.y + 170, 104, 104)
        draw_slant(surf, hbox.inflate(24, 0), ent["color"], 14, alpha=80)
        if ent["id"] in self._heads:
            surf.blit(self._heads[ent["id"]], (hbox.x + 4, hbox.y + 4))
        pygame.draw.rect(surf, ent["color"], (hbox.x - 12, hbox.bottom - 3, hbox.w + 24, 3))

        nt = _render_fit(display_font(28), ent["name"].upper(), THEME["text"], rp.w - 36)
        surf.blit(nt, (rp.centerx - nt.get_width() // 2, hbox.bottom + 10))
        st = _render_fit(self.row_font, f"{ent['nickname']}  •  {ent['finisher']}".upper(), ent["color"], rp.w - 36)
        surf.blit(st, (rp.centerx - st.get_width() // 2, hbox.bottom + 48))
        tr = _render_fit(self.small_font, f"TRAIT: {ent.get('trait_label', 'LEGEND')}".upper(), THEME["live"], rp.w - 36)
        surf.blit(tr, (rp.centerx - tr.get_width() // 2, hbox.bottom + 74))

        info_lines = [
            ("FORMAT", f"{KOTR_SIZES[self.sel_size_idx]}-Man Single-Elimination Bracket"),
            ("ROUNDS TO CROWN", f"{3 if KOTR_SIZES[self.sel_size_idx] == 8 else 4} Consecutive Victories"),
            ("DAMAGE CARRYOVER", f"{KOTR_CARRYOVER_OPTS[self.sel_carry_idx]}% of ending damage"),
            ("OPPOSITE BRACKET", "Seeded CPU results + 5-Star Ratings"),
        ]
        iy = hbox.bottom + 110
        for k, v in info_lines:
            surf.blit(render_spaced(ui_font(10), k, THEME["dim"], 2), (rp.x + 24, iy))
            surf.blit(_render_fit(self.row_font, v.upper(), THEME["text"], rp.w - 210), (rp.x + 190, iy - 1))
            pygame.draw.line(surf, (44, 46, 58), (rp.x + 24, iy + 22), (rp.right - 24, iy + 22), 1)
            iy += 30

        draw_prompt_bar(
            surf,
            [("move", "Option"), ("confirm", "Confirm"), ("back", "Home")],
            right_text="LEFT / RIGHT  CHANGE VALUE",
        )

    def _draw_bracket(self, surf: pygame.Surface) -> None:
        gold = THEME["gold"]
        st = self.state
        # Top status ticker
        sb = pygame.Rect(24, 76, WINDOW_W - 48, 32)
        tick = pygame.Surface(sb.size, pygame.SRCALPHA)
        tick.fill((0, 0, 0, 170))
        surf.blit(tick, sb.topleft)
        lab = pygame.Rect(sb.x, sb.y, 120, sb.h)
        draw_slant(surf, lab, gold if st.completed else THEME["accent"], 10)
        lt = self.badge_font.render("CROWNED" if st.completed else "BRACKET", True, THEME["select_text"] if st.completed else THEME["text"])
        surf.blit(lt, lt.get_rect(center=lab.center))
        bt = _render_fit(self.row_font, _glyph_safe(st.last_banner or "KING OF THE RING BRACKET").upper(), THEME["text"], sb.w - 150)
        surf.blit(bt, (lab.right + 12, sb.centery - bt.get_height() // 2))

        n_rounds = max(1, st.total_rounds)
        area = pygame.Rect(24, 118, WINDOW_W - 48, 500)
        champ_w = 216
        cols_w = area.w - champ_w - 16
        col_w = cols_w // n_rounds

        for r_i, matches in enumerate(st.rounds):
            cx = area.x + r_i * col_w
            cw = col_w - 14
            rlbl = _round_label(r_i, n_rounds).replace("KING OF THE RING ", "KOTR ")
            is_cur_r = (r_i == st.current_round)
            rt = _render_fit(ui_font(11), rlbl.upper(), gold if is_cur_r else THEME["dim"], cw - 10)
            surf.blit(rt, (cx + 4, area.y))
            pygame.draw.rect(surf, gold if is_cur_r else (52, 54, 66), (cx, area.y + 16, cw, 2))

            m_cnt = len(matches)
            slot_h = (area.h - 24) / float(max(1, m_cnt))
            box_h = min(84, max(44, int(slot_h - 8)))
            for m_i, m in enumerate(matches):
                cy = int(area.y + 22 + m_i * slot_h + (slot_h - box_h) * 0.5)
                mr = pygame.Rect(cx, cy, cw, box_h)
                is_p_cur = (r_i == st.current_round and not m["winner_id"] and st.player_id in (m["a_id"], m["b_id"]))
                is_done = bool(m["winner_id"])
                mb = pygame.Surface(mr.size, pygame.SRCALPHA)
                mb.fill((255, 255, 255, 26) if is_p_cur else (0, 0, 0, 150))
                surf.blit(mb, mr.topleft)
                edge = gold if is_p_cur else (THEME["live"] if is_done else (60, 62, 76))
                pygame.draw.rect(surf, edge, (mr.x, mr.y, 3, mr.h))
                if is_p_cur:
                    pygame.draw.rect(surf, gold, mr, 2)

                half_h = box_h // 2
                for side_i, wid in enumerate((m["a_id"], m["b_id"])):
                    sy = mr.y + side_i * half_h
                    if wid and wid in ROSTER_BY_ID:
                        nm = ROSTER_BY_ID[wid]["name"]
                        is_w = (m["winner_id"] == wid)
                        is_pl = (wid == st.player_id)
                        if is_w:
                            hl = pygame.Surface((mr.w - 3, half_h), pygame.SRCALPHA)
                            hl.fill((*gold, 34))
                            surf.blit(hl, (mr.x + 3, sy))
                        col = gold if (is_w or is_pl) else (THEME["faint"] if is_done else THEME["text"])
                        if box_h >= 56 and wid in self._mini:
                            surf.blit(self._mini[wid], (mr.x + 6, sy + max(1, (half_h - 28) // 2)))
                            tx = mr.x + 38
                        else:
                            tx = mr.x + 10
                        mcy = sy + half_h // 2
                        if is_w:
                            draw_slant(surf, pygame.Rect(tx, mcy - 5, 9, 10), gold, 4)
                            tx += 14
                        elif is_pl:
                            pygame.draw.polygon(surf, THEME["accent"], [(tx, mcy - 5), (tx + 8, mcy), (tx, mcy + 5)])
                            tx += 13
                        nt = _render_fit(self.small_font if box_h < 60 else self.row_font, nm.upper(), col, mr.right - tx - 6)
                        surf.blit(nt, (tx, sy + max(2, (half_h - nt.get_height()) // 2)))
                    else:
                        surf.blit(self.badge_font.render("TBD", True, THEME["faint"]), (mr.x + 10, sy + half_h // 2 - 6))
                pygame.draw.line(surf, (46, 48, 60), (mr.x + 6, mr.y + half_h), (mr.right - 6, mr.y + half_h), 1)

                if is_done and m.get("stars", 0.0) > 0.0 and box_h >= 54:
                    st_lbl = self.badge_font.render(f"{m['stars']:.2f} STARS", True, gold)
                    surf.blit(st_lbl, (mr.right - st_lbl.get_width() - 6, mr.y + 3))

                if r_i < n_rounds - 1:
                    pygame.draw.line(surf, (80, 82, 98), (mr.right, mr.centery), (mr.right + 14, mr.centery), 2)

        # Champion throne card
        throne = pygame.Rect(area.right - champ_w, area.y + 22, champ_w, area.h - 28)
        draw_panel(surf, throne, accent=gold)
        if st.completed:
            pygame.draw.rect(surf, gold, throne, 2)
        draw_kotr_crown(surf, pygame.Rect(throne.centerx - 52, throne.y + 22, 104, 76), lit=bool(st.champion_id))
        cl = render_spaced(ui_font(12), "KING OF THE RING", gold, 2)
        surf.blit(cl, (throne.centerx - cl.get_width() // 2, throne.y + 108))

        if st.champion_id and st.champion_id in ROSTER_BY_ID:
            ce = ROSTER_BY_ID[st.champion_id]
            hb = pygame.Rect(throne.centerx - 50, throne.y + 146, 100, 100)
            draw_slant(surf, hb.inflate(20, 0), gold, 12, alpha=70)
            if st.champion_id in self._heads:
                surf.blit(self._heads[st.champion_id], (hb.x + 2, hb.y + 2))
            pygame.draw.rect(surf, gold, (hb.x - 10, hb.bottom - 3, hb.w + 20, 3))
            cn = _render_fit(display_font(24), ce["name"].upper(), THEME["text"], throne.w - 20)
            surf.blit(cn, (throne.centerx - cn.get_width() // 2, hb.bottom + 12))
            sub_c = "NEW KING CROWNED!!" if st.champion_id == st.player_id else "TOURNAMENT WINNER"
            sc = self.small_font.render(sub_c, True, THEME["live"] if st.champion_id == st.player_id else THEME["dim"])
            surf.blit(sc, (throne.centerx - sc.get_width() // 2, hb.bottom + 46))
        else:
            tbd = display_font(20).render("CROWN AWAITS...", True, THEME["dim"])
            surf.blit(tbd, (throne.centerx - tbd.get_width() // 2, throne.y + 170))
            rows = [("CARRYOVER", f"{st.carryover_pct}%", THEME["text"])]
            if st.player_damage_carryover > 0.5:
                rows.append(("P1 START DMG", f"{st.player_damage_carryover:.0f}%", (255, 164, 96)))
            rows.append(("ARENA", str(st.ring_theme), THEME["text"]))
            ry = throne.y + 218
            for k, v, c in rows:
                surf.blit(render_spaced(ui_font(9), k, THEME["dim"], 2), (throne.x + 18, ry))
                surf.blit(_render_fit(self.small_font, v.upper(), c, throne.w - 36), (throne.x + 18, ry + 14))
                ry += 40

        # Action buttons
        acts = self._bracket_actions()
        btn_y = WINDOW_H - 94
        gap = 14
        btn_w = (WINDOW_W - 48 - (len(acts) - 1) * gap) // max(1, len(acts))
        for idx, (aid, label) in enumerate(acts):
            sel = (idx == self.bracket_cursor)
            br = pygame.Rect(24 + idx * (btn_w + gap), btn_y, btn_w, 44)
            if sel:
                draw_select_bar(surf, br, gold, self.anim_time)
            else:
                draw_slant(surf, br, (0, 0, 0), 12, alpha=150)
                draw_slant(surf, br, (62, 64, 78), 12, width=1)
            bt = _render_fit(ui_font(15), label.upper(), THEME["select_text"] if sel else THEME["text"], btn_w - 40)
            surf.blit(bt, (br.centerx - bt.get_width() // 2 + 6, br.centery - bt.get_height() // 2))

        draw_prompt_bar(surf, [("move", "Choose Action"), ("confirm", "Confirm"), ("back", "Home")])
