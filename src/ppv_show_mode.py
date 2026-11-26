"""RC4: Book-Your-Own-PPV Show / Card Mode.

Build and play (or simulate!) a complete 4- to 6-match Pay-Per-View Show across any classic arena
(WRESTLEMANIA, SUMMERSLAM, STARRCADE, HALLOWEEN HAVOC, ECW ARENA, ROYAL RUMBLE, SURVIVOR SERIES, etc.):
  - Auto-booker creates a balanced Dream PPV Card (Opener -> Tag Team -> Gimmick -> Co-Main -> Main Event).
  - Full slot-by-slot card booking: customize Match Type, Wrestlers, Title Stakes, and Card Size (4/5/6).
  - Play ANY bout live in the 32-bit arcade engine OR simulate CPU-vs-CPU results cleanly.
  - Each bout earns a 5-Star Classic Match Rating; once the Main Event ends, awards an official
    weighted PPV SHOW RATING (with Co-Main 1.25x & Main Event 1.5x prestige weighting!).
"""

from __future__ import annotations

import json
import os
import random
from typing import Any

import pygame

from career_mode import draw_championship_belt
from event_presentation import EVENT_BRANDING
from match_rating import draw_star_rating, grade_for_stars
from match_rules import MatchRules
from menu_system import read_menu_pad_dir
from ring import RING_THEMES
from roster import ROSTER, ROSTER_BY_ID
from tournament_mode import simulate_cpu_match

WINDOW_W, WINDOW_H = 1280, 720

PPV_BOOKABLE_MODES: tuple[str, ...] = (
    "SINGLES",
    "TAG TEAM",
    "STEEL CAGE",
    "LADDER",
    "NO DQ",
    "TRIPLE THREAT",
    "FATAL 4-WAY",
)

PPV_CARD_SIZES: tuple[int, ...] = (4, 5, 6)


def _render_fit(font: pygame.font.Font, text: str, color: tuple[int, int, int], max_w: int) -> pygame.Surface:
    surf = font.render(text, True, color)
    if surf.get_width() > max_w > 0:
        nh = max(8, int(round(surf.get_height() * (max_w / float(surf.get_width())))))
        surf = pygame.transform.smoothscale(surf, (max_w, nh))
    return surf


def _slot_labels_for_count(n: int) -> list[str]:
    if n <= 4:
        return ["OPENER", "FEATURED GIMMICK MATCH", "CO-MAIN EVENT", "MAIN EVENT"]
    if n == 5:
        return ["SHOW OPENER", "TAG TEAM SHOWDOWN", "SPECIALTY GIMMICK BOUT", "CO-MAIN EVENT", "MAIN EVENT"]
    return ["SHOW OPENER", "UNDERCARD GRUDGE", "TAG TEAM SHOWDOWN", "SPECIALTY GIMMICK BOUT", "CO-MAIN EVENT", "MAIN EVENT"]


def _slot_weight(idx: int, total: int) -> float:
    if idx == total - 1:
        return 1.50  # Main Event prestige!
    if idx == total - 2:
        return 1.25  # Co-Main prestige!
    return 1.00


def _required_fighters(match_mode: str) -> int:
    if match_mode in ("TAG TEAM", "FATAL 4-WAY"):
        return 4
    if match_mode == "TRIPLE THREAT":
        return 3
    return 2


def ppv_show_grade(stars: float) -> str:
    if stars >= 4.50:
        return "PPV OF THE YEAR!!"
    if stars >= 4.00:
        return "ALL-TIME CLASSIC PPV"
    if stars >= 3.50:
        return "RED-HOT PAY-PER-VIEW"
    if stars >= 2.75:
        return "SOLID PPV BROADCAST"
    return "MIXED CROWD SHOW"


class PPVShowState:
    """Authoritative 4-to-6 Match Pay-Per-View Card & Show Rating State."""

    def __init__(self, save_path: str | None = None) -> None:
        self.save_path = save_path
        self.ring_theme: str = "WRESTLEMANIA"
        self.grapple_mode: str = "MASH"
        self.ai_difficulty: str = "NORMAL"
        self.card_size: int = 5
        self.seed: int = 1994
        self.matches: list[dict[str, Any]] = []
        self.last_banner: str = ""
        self.last_save_error: str = ""
        self.auto_book_dream_card("WRESTLEMANIA", num_matches=5, seed=1994, save=False)

    @property
    def brand_name(self) -> str:
        return str(EVENT_BRANDING.get(self.ring_theme, EVENT_BRANDING["WRESTLEMANIA"])["brand"])

    @property
    def all_completed(self) -> bool:
        return bool(self.matches) and all(bool(m.get("completed")) for m in self.matches)

    @property
    def completed_count(self) -> int:
        return sum(1 for m in self.matches if m.get("completed"))

    def next_unplayed_idx(self) -> int | None:
        for i, m in enumerate(self.matches):
            if not m.get("completed"):
                return i
        return None

    def show_rating_stars(self) -> float:
        """Weighted average Star Rating of completed bouts (Main Event 1.5x, Co-Main 1.25x)."""
        total_w = 0.0
        total_s = 0.0
        n = len(self.matches)
        for i, m in enumerate(self.matches):
            if m.get("completed"):
                w = _slot_weight(i, n)
                total_w += w
                total_s += float(m.get("stars", 0.0)) * w
        if total_w <= 0.0:
            return 0.0
        return round((total_s / total_w) * 4.0) / 4.0

    def auto_book_dream_card(
        self,
        ring_theme: str = "WRESTLEMANIA",
        num_matches: int = 5,
        seed: int | None = None,
        save: bool = True,
    ) -> None:
        """Auto-book a balanced, clone-free 4-6 bout Dream PPV Card."""
        self.ring_theme = ring_theme if ring_theme in RING_THEMES else "WRESTLEMANIA"
        n = int(num_matches) if int(num_matches) in PPV_CARD_SIZES else 5
        self.card_size = n
        self.seed = int(seed) if seed is not None else random.SystemRandom().randrange(1, 2**30)
        rng = random.Random(self.seed)

        pool = [r["id"] for r in ROSTER]
        rng.shuffle(pool)

        def _take(k: int) -> list[str]:
            out: list[str] = []
            while len(out) < k:
                if not pool:
                    pool.extend([r["id"] for r in ROSTER if r["id"] not in out])
                    rng.shuffle(pool)
                cand = pool.pop(0)
                if cand not in out:
                    out.append(cand)
            return out

        labels = _slot_labels_for_count(n)
        templates: list[tuple[str, bool, str]] = []
        if n == 4:
            templates = [
                ("SINGLES", False, ""),
                ("STEEL CAGE", False, ""),
                ("LADDER", True, "IC"),
                ("SINGLES", True, "WORLD"),
            ]
        elif n == 5:
            templates = [
                ("SINGLES", False, ""),
                ("TAG TEAM", True, "TAG"),
                ("STEEL CAGE", False, ""),
                ("LADDER", True, "IC"),
                ("SINGLES", True, "WORLD"),
            ]
        else:
            templates = [
                ("SINGLES", False, ""),
                ("NO DQ", False, ""),
                ("TAG TEAM", True, "TAG"),
                ("TRIPLE THREAT", False, ""),
                ("LADDER", True, "IC"),
                ("STEEL CAGE", True, "WORLD"),
            ]

        self.matches = []
        for idx, (lbl, (mode, is_t, belt_k)) in enumerate(zip(labels, templates)):
            rids = _take(_required_fighters(mode))
            self.matches.append({
                "slot_idx": idx,
                "slot_label": lbl,
                "match_mode": mode,
                "roster_ids": rids,
                "is_title": is_t,
                "belt_kind": belt_k,
                "match_rules": MatchRules().to_dict(),
                "completed": False,
                "winner_id": "",
                "winner_name": "",
                "finish_reason": "",
                "stars": 0.0,
                "moment": "",
            })
        self.last_banner = f"{self.brand_name} ({n}-MATCH CARD) BOOKED & READY!"
        if save:
            self.save()

    def cycle_slot_mode(self, slot_idx: int, delta: int = 1) -> None:
        if not (0 <= slot_idx < len(self.matches)) or self.matches[slot_idx].get("completed"):
            return
        m = self.matches[slot_idx]
        cur = PPV_BOOKABLE_MODES.index(m["match_mode"]) if m["match_mode"] in PPV_BOOKABLE_MODES else 0
        nxt_mode = PPV_BOOKABLE_MODES[(cur + delta) % len(PPV_BOOKABLE_MODES)]
        m["match_mode"] = nxt_mode
        req = _required_fighters(nxt_mode)
        ids = list(m["roster_ids"])
        if len(ids) > req:
            ids = ids[:req]
        while len(ids) < req:
            for r in ROSTER:
                if r["id"] not in ids:
                    ids.append(r["id"])
                    break
        m["roster_ids"] = ids
        if nxt_mode == "TAG TEAM" and m["is_title"]:
            m["belt_kind"] = "TAG"
        self.save()

    def cycle_slot_fighter(self, slot_idx: int, fighter_pos: int, delta: int = 1) -> None:
        if not (0 <= slot_idx < len(self.matches)) or self.matches[slot_idx].get("completed"):
            return
        m = self.matches[slot_idx]
        ids = list(m["roster_ids"])
        if not (0 <= fighter_pos < len(ids)):
            return
        all_ids = [r["id"] for r in ROSTER]
        cur_i = all_ids.index(ids[fighter_pos]) if ids[fighter_pos] in all_ids else 0
        for step in range(1, len(all_ids) + 1):
            cand = all_ids[(cur_i + delta * step) % len(all_ids)]
            if cand not in ids:
                ids[fighter_pos] = cand
                break
        m["roster_ids"] = ids
        self.save()

    def toggle_slot_title(self, slot_idx: int) -> None:
        if not (0 <= slot_idx < len(self.matches)) or self.matches[slot_idx].get("completed"):
            return
        m = self.matches[slot_idx]
        order = ("", "IC", "TAG", "WORLD")
        cur_b = str(m.get("belt_kind", "")) if m.get("is_title") else ""
        nxt_b = order[(order.index(cur_b) + 1) % len(order)] if cur_b in order else "WORLD"
        m["is_title"] = bool(nxt_b)
        m["belt_kind"] = nxt_b
        self.save()

    def build_match_cfg(self, slot_idx: int) -> dict[str, Any] | None:
        if not (0 <= slot_idx < len(self.matches)):
            return None
        m = self.matches[slot_idx]
        cfg: dict[str, Any] = {
            "roster_ids": list(m["roster_ids"]),
            "p2_is_human": False,
            "tag_control_mode": "1P_CPU",
            "match_mode": m["match_mode"],
            "ring_theme": self.ring_theme,
            "grapple_mode": self.grapple_mode,
            "ai_difficulty": self.ai_difficulty,
            "ppv_meta": {
                "slot_idx": slot_idx,
                "slot_label": m["slot_label"],
                "is_title": bool(m.get("is_title", False)),
                "belt_kind": str(m.get("belt_kind", "")),
                "brand": self.brand_name,
            },
        }
        if isinstance(m.get("match_rules"), dict):
            cfg["match_rules"] = dict(m["match_rules"])
        return cfg

    def record_slot_result(
        self,
        slot_idx: int,
        winner_id: str,
        winner_name: str,
        finish_reason: str,
        stars: float,
        moment: str = "",
    ) -> dict[str, Any]:
        if not (0 <= slot_idx < len(self.matches)):
            return {}
        m = self.matches[slot_idx]
        m["completed"] = True
        m["winner_id"] = winner_id
        m["winner_name"] = winner_name or "DRAW"
        m["finish_reason"] = finish_reason
        m["stars"] = round(float(stars), 2)
        m["moment"] = moment
        if self.all_completed:
            sr = self.show_rating_stars()
            self.last_banner = f"{self.brand_name} COMPLETE!!  SHOW RATING: {sr:.2f} ★  —  {ppv_show_grade(sr)}"
        else:
            self.last_banner = f"{m['slot_label']}: {m['winner_name']} WINS ({m['stars']:.2f} ★)!"
        self.save()
        return m

    def sim_slot(self, slot_idx: int) -> dict[str, Any]:
        if not (0 <= slot_idx < len(self.matches)):
            return {}
        m = self.matches[slot_idx]
        ids = list(m["roster_ids"])
        rng = random.Random(self.seed + slot_idx * 41 + 19)
        is_main = (slot_idx == len(self.matches) - 1)
        if m["match_mode"] == "TAG TEAM" and len(ids) >= 4:
            res = simulate_cpu_match(ids[0], ids[2], rng, is_final=is_main, match_mode="TAG TEAM")
            w_pair = f"{ROSTER_BY_ID[ids[0]]['name']} & {ROSTER_BY_ID[ids[1]]['name']}" if res["winner_id"] == ids[0] else f"{ROSTER_BY_ID[ids[2]]['name']} & {ROSTER_BY_ID[ids[3]]['name']}"
            return self.record_slot_result(slot_idx, res["winner_id"], w_pair, res["finish_reason"], res["stars"], res["moment"])
        # Multi-man or 1v1: pick finalist pair cleanly
        a_id = ids[0]
        b_id = rng.choice(ids[1:]) if len(ids) >= 2 else ids[0]
        res = simulate_cpu_match(a_id, b_id, rng, is_final=is_main, match_mode=m["match_mode"])
        return self.record_slot_result(slot_idx, res["winner_id"], res["winner_name"], res["finish_reason"], res["stars"], res["moment"])

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": 1,
            "ring_theme": self.ring_theme,
            "grapple_mode": self.grapple_mode,
            "ai_difficulty": self.ai_difficulty,
            "card_size": self.card_size,
            "seed": self.seed,
            "matches": self.matches,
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
            self.last_save_error = f"PPV save error: {exc.strerror or type(exc).__name__}"
            return False

    def load(self, path: str | None = None) -> bool:
        target = path or self.save_path
        if not target or not os.path.exists(target):
            return False
        try:
            with open(target, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if not isinstance(data, dict) or not data.get("matches"):
                return False
            self.ring_theme = str(data.get("ring_theme", "WRESTLEMANIA"))
            self.grapple_mode = str(data.get("grapple_mode", "MASH"))
            self.ai_difficulty = str(data.get("ai_difficulty", "NORMAL"))
            self.card_size = int(data.get("card_size", len(data["matches"])))
            self.seed = int(data.get("seed", 1994))
            self.matches = list(data.get("matches", []))
            self.last_banner = str(data.get("last_banner", ""))
            self.last_save_error = ""
            return True
        except Exception as exc:
            self.last_save_error = f"PPV load error: {type(exc).__name__}"
            return False


class PPVShowScreen:
    """1280x720 Interactive Book-Your-Own-PPV Show / Card Builder & Show Rating Broadcast Screen."""

    def __init__(self, portraits: dict[str, pygame.Surface], state: PPVShowState) -> None:
        self.state = state
        self.portraits = portraits
        self.cursor: int = 0
        self.axis_cooldown: float = 0.0
        self.anim_time: float = 0.0

        self.hero_font = pygame.font.SysFont("impact", 32)
        self.title_font = pygame.font.SysFont("segoeui", 20, bold=True)
        self.sec_font = pygame.font.SysFont("segoeui", 15, bold=True)
        self.row_font = pygame.font.SysFont("segoeui", 13, bold=True)
        self.small_font = pygame.font.SysFont("segoeui", 11, bold=True)
        self.badge_font = pygame.font.SysFont("segoeui", 10, bold=True)

        self._mini: dict[str, pygame.Surface] = {}
        for wid, raw in portraits.items():
            src = raw if isinstance(raw, pygame.Surface) else raw["lift"]["R"][0][0]
            self._mini[wid] = pygame.transform.scale(src, (40, 40))

    def open(self) -> None:
        nxt = self.state.next_unplayed_idx()
        self.cursor = nxt if nxt is not None else 0

    def handle_key(self, key: int) -> tuple[str, dict[str, Any] | None]:
        """Returns (action, match_cfg_or_None)."""
        n = max(1, len(self.state.matches))
        self.cursor = max(0, min(n - 1, self.cursor))

        if key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            return "back", None
        if key in (pygame.K_UP, pygame.K_w):
            self.cursor = (self.cursor - 1) % n
            return "move", None
        if key in (pygame.K_DOWN, pygame.K_s):
            self.cursor = (self.cursor + 1) % n
            return "move", None
        if key in (pygame.K_LEFT, pygame.K_a):
            self.state.cycle_slot_mode(self.cursor, -1)
            return "move", None
        if key in (pygame.K_RIGHT, pygame.K_d):
            self.state.cycle_slot_mode(self.cursor, +1)
            return "move", None
        if key == pygame.K_1:
            self.state.cycle_slot_fighter(self.cursor, 0, +1)
            return "move", None
        if key == pygame.K_2:
            self.state.cycle_slot_fighter(self.cursor, 1, +1)
            return "move", None
        if key == pygame.K_t:
            self.state.toggle_slot_title(self.cursor)
            return "move", None
        if key == pygame.K_r:
            cur_a = RING_THEMES.index(self.state.ring_theme) if self.state.ring_theme in RING_THEMES else 0
            self.state.ring_theme = RING_THEMES[(cur_a + 1) % len(RING_THEMES)]
            self.state.save()
            return "move", None
        if key == pygame.K_n:
            cur_s = PPV_CARD_SIZES.index(self.state.card_size) if self.state.card_size in PPV_CARD_SIZES else 1
            nxt_sz = PPV_CARD_SIZES[(cur_s + 1) % len(PPV_CARD_SIZES)]
            self.state.auto_book_dream_card(self.state.ring_theme, num_matches=nxt_sz)
            self.cursor = 0
            return "stay", None
        if key == pygame.K_b:
            self.state.auto_book_dream_card(self.state.ring_theme, num_matches=self.state.card_size)
            self.cursor = 0
            return "stay", None
        if key == pygame.K_x:
            if not self.state.matches[self.cursor].get("completed"):
                self.state.sim_slot(self.cursor)
                nxt = self.state.next_unplayed_idx()
                if nxt is not None:
                    self.cursor = nxt
                return "stay", None
        if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_j):
            cfg = self.state.build_match_cfg(self.cursor)
            if cfg is not None:
                return "launch", cfg
        return "", None

    def handle_pad_button(self, act_pad: str) -> tuple[str, dict[str, Any] | None]:
        if act_pad in ("B", "BACK"):
            return "back", None
        if act_pad in ("A", "START"):
            return self.handle_key(pygame.K_RETURN)
        if act_pad == "X":
            return self.handle_key(pygame.K_x)
        if act_pad == "Y":
            return self.handle_key(pygame.K_r)
        if act_pad == "RING":
            return self.handle_key(pygame.K_b)
        return "", None

    def update(self, dt: float, pad1, sfx=None) -> None:
        self.anim_time += dt
        if self.axis_cooldown > 0.0:
            self.axis_cooldown = max(0.0, self.axis_cooldown - dt)
        if pad1 is not None and self.axis_cooldown <= 0.0:
            dx, dy = read_menu_pad_dir(pad1)
            if abs(dy) >= abs(dx) and dy != 0:
                n = max(1, len(self.state.matches))
                self.cursor = (self.cursor + dy) % n
                if sfx:
                    sfx.play("ui_move")
                self.axis_cooldown = 0.20
            elif dx != 0:
                self.state.cycle_slot_mode(self.cursor, dx)
                if sfx:
                    sfx.play("ui_move")
                self.axis_cooldown = 0.20

    def draw(self, surf: pygame.Surface) -> None:
        st = self.state
        spec = EVENT_BRANDING.get(st.ring_theme, EVENT_BRANDING["WRESTLEMANIA"])
        accent = spec["accent"]

        surf.fill((10, 12, 22))
        pygame.draw.rect(surf, (8, 10, 18), (0, 0, WINDOW_W, 64))
        pygame.draw.line(surf, accent, (0, 64), (WINDOW_W, 64), 3)

        ht = self.hero_font.render(f"PPV SHOW BOOKER  —  {st.brand_name}", True, accent)
        surf.blit(ht, (24, 8))
        sub = self.small_font.render(
            f"ARENA: {st.ring_theme}  •  {st.card_size}-MATCH CARD  •  COMPLETED: {st.completed_count}/{len(st.matches)}",
            True, (206, 222, 244),
        )
        surf.blit(sub, (26, 44))

        # Top-Right Live Show Rating Pill
        sr = st.show_rating_stars()
        sr_box = pygame.Rect(WINDOW_W - 324, 10, 300, 44)
        pygame.draw.rect(surf, (18, 22, 36), sr_box, border_radius=7)
        pygame.draw.rect(surf, (255, 214, 58) if sr >= 4.0 else (76, 92, 122), sr_box, 2, border_radius=7)
        draw_star_rating(surf, sr_box.x + 12, sr_box.y + 13, sr, star_sz=16, gap=3)
        r_txt = f"{sr:.2f} ★  {ppv_show_grade(sr)}" if sr > 0.0 else "AWAITING FIRST BOUT"
        rt = _render_fit(self.small_font, r_txt, (255, 236, 128) if sr > 0.0 else (158, 174, 198), 182)
        surf.blit(rt, (sr_box.x + 114, sr_box.y + 14))

        # Status / Show Wrap-Up Banner
        sb = pygame.Rect(24, 74, WINDOW_W - 48, 32)
        pygame.draw.rect(surf, (38, 32, 18) if st.all_completed else (18, 24, 38), sb, border_radius=6)
        pygame.draw.rect(surf, (255, 218, 64) if st.all_completed else (66, 82, 114), sb, 2 if st.all_completed else 1, border_radius=6)
        bt = _render_fit(self.row_font, st.last_banner or "SELECT ANY BOUT TO PLAY LIVE OR SIMULATE!", (255, 238, 124), sb.w - 24)
        surf.blit(bt, (sb.centerx - bt.get_width() // 2, sb.centery - bt.get_height() // 2))

        # Match Card Rows (4 to 6 sleek PPV Match Slots)
        n = max(1, len(st.matches))
        card_top = 116
        avail_h = 528
        row_h = min(108, (avail_h - (n - 1) * 8) // n)
        for idx, m in enumerate(st.matches):
            ry = card_top + idx * (row_h + 8)
            sel = (idx == self.cursor)
            done = bool(m.get("completed"))
            is_main = (idx == n - 1)
            rr = pygame.Rect(24, ry, WINDOW_W - 48, row_h)
            bg = (44, 38, 22) if (sel and is_main) else ((32, 44, 70) if sel else ((18, 28, 34) if done else (18, 22, 34)))
            bd = (255, 224, 68) if sel else ((68, 188, 116) if done else ((168, 134, 42) if is_main else (52, 62, 86)))
            pygame.draw.rect(surf, bg, rr, border_radius=8)
            pygame.draw.rect(surf, bd, rr, 3 if sel else 1, border_radius=8)

            # Slot Badge + Match Mode
            left_x = rr.x + 14
            slot_col = (255, 224, 72) if is_main else ((118, 238, 162) if done else (142, 204, 248))
            surf.blit(self.badge_font.render(f"MATCH #{idx + 1}  •  {m['slot_label']}", True, slot_col), (left_x, rr.y + 8))
            mode_disp = f"< {m['match_mode']} >" if (sel and not done) else m["match_mode"]
            surf.blit(self.sec_font.render(mode_disp, True, (255, 255, 255)), (left_x, rr.y + 24))
            if m.get("is_title") and m.get("belt_kind"):
                draw_championship_belt(surf, pygame.Rect(left_x, rr.bottom - 34, 74, 28), str(m["belt_kind"]), unlocked=True)
                surf.blit(self.badge_font.render(f"{m['belt_kind']} TITLE", True, (255, 224, 72)), (left_x + 80, rr.bottom - 26))

            # Fighter Lineup + Portraits
            rids = list(m["roster_ids"])
            fx = rr.x + 252
            for fi, wid in enumerate(rids[:4]):
                if wid in self._mini:
                    surf.blit(self._mini[wid], (fx + fi * 46, rr.centery - 20))
                    pygame.draw.rect(surf, ROSTER_BY_ID.get(wid, ROSTER[0])["color"], (fx + fi * 46, rr.centery - 20, 40, 40), 1, border_radius=3)

            nx = fx + min(4, len(rids)) * 46 + 14
            names = [ROSTER_BY_ID.get(w, ROSTER[0])["name"] for w in rids]
            if m["match_mode"] == "TAG TEAM" and len(names) >= 4:
                matchup_s = f"{names[0]} & {names[1]}  vs  {names[2]} & {names[3]}"
            else:
                matchup_s = "  vs  ".join(names)
            mt = _render_fit(self.title_font if row_h >= 82 else self.sec_font, matchup_s, (250, 250, 255), 500)
            surf.blit(mt, (nx, rr.y + 16))
            if done:
                res_s = f"WINNER: {m['winner_name']}  •  {str(m.get('finish_reason', '')).upper()}"
                surf.blit(_render_fit(self.small_font, res_s, (124, 244, 168), 500), (nx, rr.y + 46))
            else:
                tip_s = "ENTER/A: PLAY LIVE  •  [X]: SIM CPU  •  [1]/[2]: SWAP FIGHTER  •  [T]: TITLE"
                surf.blit(_render_fit(self.small_font, tip_s, (164, 182, 208), 500), (nx, rr.y + 46))

            # Right Result / Star Rating Pill
            rx = rr.right - 190
            if done:
                draw_star_rating(surf, rx, rr.y + 14, float(m.get("stars", 0.0)), star_sz=16, gap=3)
                st_s = f"{float(m.get('stars', 0.0)):.2f} ★  {grade_for_stars(float(m.get('stars', 0.0)))}"
                surf.blit(_render_fit(self.small_font, st_s, (255, 232, 108), 178), (rx, rr.y + 38))
            else:
                pr = pygame.Rect(rx + 18, rr.centery - 16, 152, 32)
                pygame.draw.rect(surf, (52, 46, 20) if sel else (26, 32, 48), pr, border_radius=6)
                pygame.draw.rect(surf, (255, 224, 68) if sel else (68, 82, 110), pr, 2 if sel else 1, border_radius=6)
                pl = self.row_font.render("PLAY / BOOK" if sel else "SCHEDULED", True, (255, 240, 128) if sel else (182, 196, 218))
                surf.blit(pl, (pr.centerx - pl.get_width() // 2, pr.centery - pl.get_height() // 2))

        # Bottom Controls Bar
        foot = (
            "UP/DOWN: Bout  |  LEFT/RIGHT: Match Type  |  A/ENTER: Play  |  X: Sim  |  "
            "1/2: Swap Legend  |  T: Title  |  R: Arena  |  N: Card Size (4-6)  |  B: Re-Book  |  ESC: Home"
        )
        ft = _render_fit(self.small_font, foot, (176, 192, 216), WINDOW_W - 36)
        surf.blit(ft, (WINDOW_W // 2 - ft.get_width() // 2, WINDOW_H - 26))
