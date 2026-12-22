"""Phase 6: 24-Legend Royal Rumble Manager — Hard 6-Man Active Ring Cap & Over-the-Top-Rope Eliminations!

Features:
  - All 24 Legends queued with customizable Player Entry Slot (#1, #10, #18, Random) & Interval (20s / 25s / 12s)
  - Live 10..9..8..3..2..1..BUZZER! countdown & hard 6-man active ring cap (pauses at RING FULL 6/6)
  - Fast-Forward / Skip-To-My-Entry shortcut when choosing a late slot (#10 / #18 / Random)
  - Over-the-Top-Rope Elimination Struggle (damage-weighted mash tug-of-war on the top rope!)
  - Heavy Running Clothesline / Big Boot / Dropkick / Finisher rope-blast eliminations!
  - Player Early-Elimination Menu (Take Over Next Entrant / Spectate Finish / Restart Rumble)
  - Full End-of-Rumble Stats Board (Winner, Entry #, Eliminations, Time Survived, Most Eliminations!)
"""

from __future__ import annotations

import math
import random
import pygame

from broadcast_ui import modal_box, modal_title, option_row, slant_meter, text_plate, tracked
from ui_kit import THEME, display_font, draw_slant, render_fit

from animator import FloatingCallout
from ai_brain import get_ai_profile
from combat_rules import MASH_MIN_TAP_INTERVAL
from roster import ROSTER, ROSTER_BY_ID

WINDOW_W, WINDOW_H = 1280, 720
RUMBLE_ENTRY_SLOTS = ("#1 IRONMAN", "#10 MID", "#18 LATE", "RANDOM")
RUMBLE_INTERVALS = ("30s OFFICIAL", "20s FAST", "25s CLASSIC", "12s TURBO")
RUMBLE_SIZES = (10, 20, 30)            # the only Royal Rumble sizes offered
DEFAULT_RUMBLE_SIZE = 20


def coerce_rumble_size(value, pool_len: int | None = None) -> int:
    """Snap any requested size to an allowed one (10, 20 or 30), capped by the roster size."""
    try:
        v = int(value)
    except (TypeError, ValueError):
        v = DEFAULT_RUMBLE_SIZE
    cap = len(ROSTER) if pool_len is None else max(2, int(pool_len))
    size = min(RUMBLE_SIZES, key=lambda s: (abs(s - v), s))
    while size > cap and size > RUMBLE_SIZES[0]:
        size = RUMBLE_SIZES[RUMBLE_SIZES.index(size) - 1]
    return min(size, cap)


def available_rumble_sizes() -> tuple[int, ...]:
    """Sizes the active roster can fill (10 / 20 / 30); always at least the 10-man."""
    return tuple(s for s in RUMBLE_SIZES if s <= len(ROSTER)) or RUMBLE_SIZES[:1]


def parse_rumble_interval(label: str) -> float:
    s = str(label or "")
    if s.startswith("30"):
        return 30.0
    if s.startswith("12"):
        return 12.0
    if s.startswith("25"):
        return 25.0
    return 20.0


class RopeElimination:
    """Over-the-Top-Rope Elimination Struggle between an attacker and a defender clinging to the ropes!"""

    def __init__(self, attacker, victim, side: str, rng: random.Random | None = None) -> None:
        self.attacker = attacker
        self.victim = victim
        self.side = side  # "left", "right", "top"
        self.rng: random.Random = rng if rng is not None else random.Random(42)
        dmg_f = max(0.0, min(1.0, victim.damage / 100.0))
        self.meter = 0.34 + 0.28 * dmg_f  # 0.0 = victim fights back in, 1.0 = OVER THE TOP ROPE!
        self.anchor_x = victim.x
        self.anchor_y = victim.y
        self.timer = 0.0
        self.ai_atk_cd = 0.16
        self.ai_vic_cd = 0.16
        self.atk_last_tap_t = -1.0
        self.vic_last_tap_t = -1.0
        self.done = False
        self.result = ""  # "eliminated" or "escaped"

        attacker.start_state("grapple")
        victim.start_state("hit")
        victim.z = 36.0
        victim.vx = victim.vy = victim.vz = 0.0
        attacker.vx = attacker.vy = 0.0
        attacker.facing = "L" if side == "left" else ("R" if side == "right" else attacker.facing)
        victim.facing = "R" if attacker.facing == "L" else "L"

    def involves(self, w) -> bool:
        return (not self.done) and (w is self.attacker or w is self.victim)

    def on_button(self, who, btn: str, sfx) -> None:
        if self.done or btn not in ("A", "B", "X", "Y"):
            return
        if who is self.attacker:
            if self.atk_last_tap_t >= 0.0 and (self.timer - self.atk_last_tap_t) < MASH_MIN_TAP_INTERVAL:
                return
            self.atk_last_tap_t = self.timer
            dmg_bonus = 0.03 + 0.055 * (self.victim.damage / 100.0)
            self.meter = min(1.0, self.meter + dmg_bonus)
            sfx.play("mash", x=self.anchor_x, variant=min(3, int(self.meter * 4.0)))
        elif who is self.victim:
            if self.vic_last_tap_t >= 0.0 and (self.timer - self.vic_last_tap_t) < MASH_MIN_TAP_INTERVAL:
                return
            self.vic_last_tap_t = self.timer
            fresh_bonus = max(0.032, 0.085 - 0.050 * (self.victim.damage / 100.0))
            self.meter = max(0.0, self.meter - fresh_bonus)
            sfx.play("mash", x=self.anchor_x, variant=min(3, int((1.0 - self.meter) * 4.0)))

    def assist_push(self, delta: float) -> None:
        if not self.done:
            self.meter = max(0.0, min(1.0, self.meter + delta))

    def interrupt(self, ring, sfx) -> None:
        """Cleanly abort an in-progress rope elimination when interfered with or externally resolved."""
        if self.done:
            return
        self.done = True
        self.result = "interrupted"
        push = 1.0 if self.side == "left" else (-1.0 if self.side == "right" else 0.0)
        if self.victim.role == "active":
            self.victim.z = 0.0
            self.victim.x += push * 36.0
            self.victim.y = max(ring.min_y + (60.0 if self.side == "top" else 24.0), self.victim.y)
            self.victim.start_state("idle")
            self.victim.wakeup_guard = 0.45
        if self.attacker.role == "active":
            self.attacker.z = 0.0
            self.attacker.start_state("hit")
            if self.side == "top":
                self.attacker.y = max(ring.min_y + 72.0, self.attacker.y + 36.0)
                self.attacker.vy = 120.0
            else:
                self.attacker.vx = push * 160.0
        sfx.play("parry", x=self.anchor_x)

    def update(self, dt: float, ring, sfx, ai_difficulty: str = "NORMAL") -> str:
        if self.done:
            return self.result
        self.timer += dt
        prof = get_ai_profile(ai_difficulty)
        # Hold victim dramatically draped over the top rope while attacker hoists them!
        min_x, max_x = ring.bounds_at_y(self.anchor_y)
        if self.side == "left":
            self.victim.x = min_x + 4.0
            self.attacker.x = min_x + 56.0
        elif self.side == "right":
            self.victim.x = max_x - 4.0
            self.attacker.x = max_x - 56.0
        elif self.side == "bottom":
            self.victim.y = ring.max_y - 2.0
            self.attacker.y = ring.max_y - 28.0
        else:
            self.victim.y = ring.min_y + 2.0
            self.attacker.y = ring.min_y + 28.0
        wobble = math.sin(self.timer * 24.0) * 4.0
        self.victim.z = 34.0 + self.meter * 24.0 + wobble
        if self.side == "bottom":
            self.attacker.y = ring.max_y - 28.0
        else:
            self.attacker.y = self.victim.y + 4.0 if self.side != "top" else ring.min_y + 28.0

        # CPU mashing calibrated to active AIDifficultyProfile
        if self.attacker.control == "CPU":
            self.ai_atk_cd -= dt
            if self.ai_atk_cd <= 0.0:
                self.ai_atk_cd = self.rng.uniform(prof.mash_min_s, prof.mash_max_s)
                dmg_bonus = 0.035 + 0.055 * (self.victim.damage / 100.0)
                self.meter = min(1.0, self.meter + dmg_bonus)
        if self.victim.control == "CPU":
            self.ai_vic_cd -= dt
            if self.ai_vic_cd <= 0.0:
                dmg_slow = 1.0 + 0.55 * (self.victim.damage / 100.0)
                self.ai_vic_cd = self.rng.uniform(prof.mash_min_s, prof.mash_max_s) * dmg_slow
                fresh_bonus = max(0.014, 0.082 - 0.068 * (self.victim.damage / 100.0))
                self.meter = max(0.0, self.meter - fresh_bonus)

        # Natural gravity drift favors attacker strongly once victim is weakened (>50% dmg)
        drift = ((self.victim.damage - 38.0) / 100.0) * 0.28 * dt
        self.meter = max(0.0, min(1.0, self.meter + drift))

        if self.meter >= 1.0:
            self.done = True
            self.result = "eliminated"
            self.attacker.start_state("idle")
            return "eliminated"
        if self.meter <= 0.0 or self.timer >= 5.5:
            self.done = True
            self.result = "escaped"
            push = 1.0 if self.side == "left" else (-1.0 if self.side == "right" else 0.0)
            self.victim.z = 0.0
            self.victim.x += push * 44.0
            self.victim.y = max(ring.min_y + (64.0 if self.side == "top" else 24.0), self.victim.y)
            if self.side == "bottom":
                self.victim.y = min(ring.max_y - 64.0, self.victim.y)
            self.victim.damage = min(100.0, self.victim.damage + 2.0)
            self.victim.start_state("idle")
            self.victim.wakeup_guard = 0.55
            self.attacker.start_state("hit")
            if self.side == "top":
                self.attacker.y = max(ring.min_y + 78.0, self.attacker.y + 44.0)
                self.attacker.vy = 140.0
            else:
                self.attacker.vx = push * 180.0
            sfx.play("parry", x=self.anchor_x)
            return "escaped"
        return ""

    def draw_ui(self, screen: pygame.Surface, font: pygame.font.Font, camera=None) -> None:
        if self.done:
            return
        sx, sy = camera.world_to_screen(self.anchor_x, self.anchor_y - 165.0) if camera is not None else (self.anchor_x, self.anchor_y - 165.0)
        cx = max(175, min(WINDOW_W - 175, int(sx)))
        by = max(104, int(sy))
        text_plate(screen, "OVER THE TOP ROPE!!  MASH A / X!", font, cx, by - 28, (255, 255, 255), tag="ELIM")
        bw, bh = 196, 14
        bx = cx - bw // 2
        slant_meter(screen, pygame.Rect(bx, by, bw, bh), self.meter, THEME["danger"], back=(48, 178, 96))
        danger_w = int(bw * self.meter)
        pygame.draw.line(screen, (255, 255, 255), (bx + danger_w, by - 3), (bx + danger_w, by + bh + 2), 3)


MAX_RUMBLE_HUMANS = 4


class RumbleManager:
    """Orchestrates a 24-Legend Royal Rumble with hard 6-man active ring cap, buzzer entrances & stats."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self.max_active = 6
        self.rng: random.Random = rng if rng is not None else random.Random(42)
        self.reset()

    def reset(self) -> None:
        self.size = getattr(self, "size", DEFAULT_RUMBLE_SIZE)
        self.active = False
        self.queue: list[tuple[int, str]] = []
        self.stats: dict[str, dict] = {}
        self.interval = 20.0
        self.countdown = 20.0
        self.last_beep_sec = 99
        self.ring_full_paused = False
        self.entrants_entered = 0
        self.eliminations_total = 0
        self.active_elims: list[RopeElimination] = []
        self.player_id = "bret"
        self.humans: dict[str, str] = {}      # WRC22: roster id -> "P1".."P4", the players in this Rumble
        self.last_human_out = "P1"            # whose controls the takeover menu hands a wrestler to
        self.player_entry_no = 1
        self.player_entered = False
        self.p1_eliminated_menu = False
        self.menu_cursor = 0
        self.spectating = False
        self.banner_entrant = ""
        self.banner_entrant_wid = ""
        self.banner_entrant_no = 0
        self.banner_entrant_timer = 0.0
        self.elim_banner = ""
        self.elim_banner_timer = 0.0

    def setup(
        self,
        player_id: str,
        entry_slot_label: str,
        interval_label: str,
        size: int = DEFAULT_RUMBLE_SIZE,
        max_active: int | None = None,
        roster_pool: list[str] | tuple[str, ...] | None = None,
        spectate_all: bool = False,
        human_ids: list[str] | tuple[str, ...] | None = None,
    ) -> list[tuple[int, str, str]]:
        """Build a 10 / 20 / 30-man shuffled queue & return the opening entrants [(entry_no, wid, ctrl), ...].

        `human_ids` (WRC22) seats 1-4 players, P1 first: they draw #1, #2, ... and all start in the ring."""
        self.reset()
        humans = [] if spectate_all else list(dict.fromkeys(str(h) for h in (human_ids or ()) if h))[:MAX_RUMBLE_HUMANS]
        if humans:
            player_id = humans[0]
        pool = [str(w) for w in roster_pool if str(w) in ROSTER_BY_ID] if roster_pool else [r["id"] for r in ROSTER]
        if player_id and player_id in ROSTER_BY_ID and player_id not in pool:
            pool.insert(0, player_id)
        for h in humans[1:]:
            if h in ROSTER_BY_ID and h not in pool:
                pool.insert(0, h)
        humans = [h for h in humans if h in pool]
        if max_active is not None:
            self.max_active = max(2, int(max_active))
        else:
            self.max_active = 5 if roster_pool else 6
        self.max_active = max(self.max_active, len(humans))
        self.size = coerce_rumble_size(size, pool_len=len(pool))
        self.active = True
        self.spectating = bool(spectate_all)
        self.player_id = "" if spectate_all else (player_id or (pool[0] if pool else "hogan"))
        self.humans = {h: f"P{i + 1}" for i, h in enumerate(humans)} or (
            {self.player_id: "P1"} if self.player_id else {})
        self.interval = parse_rumble_interval(interval_label)
        self.countdown = self.interval

        if len(humans) > 1 or entry_slot_label.startswith("#1 "):
            p_slot = 1
        elif entry_slot_label.startswith("#10"):
            p_slot = min(10, self.size)
        elif entry_slot_label.startswith("#18"):
            p_slot = min(18, self.size)
        else:
            p_slot = self.rng.randint(1, self.size)
        self.player_entry_no = p_slot

        if len(humans) > 1:
            others = [w for w in pool if w not in humans]
            self.rng.shuffle(others)
            order = (humans + others)[: self.size]
        elif self.player_id:
            others = [w for w in pool if w != self.player_id]
            self.rng.shuffle(others)
            others = others[: max(0, self.size - 1)]
            order: list[str] = []
            idx_o = 0
            for slot in range(1, self.size + 1):
                if slot == p_slot:
                    order.append(self.player_id)
                else:
                    order.append(others[idx_o])
                    idx_o += 1
        else:
            order = list(pool)
            self.rng.shuffle(order)
            order = order[: self.size]

        self.queue = [(i + 1, wid) for i, wid in enumerate(order)]
        for eno, wid in self.queue:
            self.stats[wid] = {
                "entry_no": eno,
                "name": ROSTER_BY_ID[wid]["name"],
                "eliminations": 0,
                "enter_time": None,
                "elim_time": None,
                "eliminated_by": "",
                "eliminated": False,
            }

        # Pop the opening Legends (#1 and #2, and every player when 3-4 play)
        openers: list[tuple[int, str, str]] = []
        for _ in range(min(max(2, len(humans)), len(self.queue))):
            eno, wid = self.queue.pop(0)
            ctrl = self.control_for(wid)
            if ctrl == "P1":
                self.player_entered = True
            self.stats[wid]["enter_time"] = 0.0
            self.entrants_entered += 1
            openers.append((eno, wid, ctrl))
        return openers

    def control_for(self, wid: str) -> str:
        return "CPU" if self.spectating else self.humans.get(wid, "CPU")

    def active_fighters(self, wrestlers: list) -> list:
        return [w for w in wrestlers if w.role == "active"]

    def remaining_total(self, wrestlers: list) -> int:
        return len(self.queue) + len(self.active_fighters(wrestlers))

    def is_in_elim(self, w) -> bool:
        return any(el.involves(w) for el in self.active_elims)

    def elim_for(self, w) -> RopeElimination | None:
        for el in self.active_elims:
            if el.involves(w):
                return el
        return None

    def rope_side_for(self, w, ring) -> str | None:
        if w.outside_ring or w.role != "active":
            return None
        min_x, max_x = ring.bounds_at_y(w.y)
        if w.x <= min_x + 74.0:
            return "left"
        if w.x >= max_x - 74.0:
            return "right"
        if w.y <= ring.min_y + 42.0:
            return "top"
        if getattr(ring, "sim_style", "") == "sim3d" and w.y >= ring.max_y - 42.0:
            return "bottom"           # the camera-side ropes exist in the 3D ring
        return None

    def try_start_rope_elim(self, attacker, victim, ring, sfx, match=None) -> bool:
        if not self.active or self.is_in_elim(attacker) or self.is_in_elim(victim):
            return False
        if match is not None and (match.is_busy(attacker) or match.is_busy(victim)):
            return False
        if attacker.role != "active" or victim.role != "active" or victim.outside_ring:
            return False
        side = self.rope_side_for(victim, ring)
        if side is None:
            return False
        if abs(victim.x - attacker.x) > 136.0 or abs(victim.y - attacker.y) > 56.0:
            return False
        self.active_elims.append(RopeElimination(attacker, victim, side, rng=self.rng))
        sfx.play("lockup", x=victim.x)
        sfx.play("crowd_ooh")
        return True

    def check_knockback_elim(self, victim, attacker, ring, heavy: bool, is_finisher: bool = False) -> str | None:
        """Check if a heavy running strike / finisher near the ropes blasts victim OVER THE TOP ROPE!"""
        if not self.active or victim.role != "active" or not heavy:
            return None
        side = self.rope_side_for(victim, ring)
        if side is None:
            return None
        thresh = 40.0 if is_finisher else 52.0
        if victim.damage >= thresh:
            return side
        return None

    def execute_elimination(
        self,
        victim,
        attacker,
        side: str,
        wrestlers: list,
        ring,
        sfx,
        crowd_fx,
        callouts: list[FloatingCallout],
        elapsed: float,
        match=None,
    ) -> None:
        if victim.role == "eliminated":
            return
        # Clean up any active RopeElimination or MatchManager interaction involving the eliminated wrestler!
        for el in list(self.active_elims):
            if el.involves(victim):
                el.done = True
                if el.attacker is not victim and el.attacker.role == "active":
                    el.attacker.z = 0.0
                    el.attacker.start_state("idle")
        self.active_elims = [el for el in self.active_elims if not el.done]
        if match is not None:
            it_v = match.interaction_for(victim)
            if it_v is not None:
                it_v.done = True
                for p in it_v.participants():
                    if p is not victim and p.role == "active":
                        p.z = 0.0
                        p.vz = 0.0
                        p.start_state("idle")
                match.interactions = [it for it in match.interactions if not it.done]
        victim.role = "eliminated"
        victim.outside_ring = True
        victim.start_state("fall")
        victim.rumble_toss_side = side
        lo_x, hi_x = ring.bounds_at_y(victim.y)
        # Launch OVER the top rope (arena floor = 0, mat = 44 in, top rope = 98 in; ~2.75 px/in)
        if side == "left":
            victim.x = min(victim.x, lo_x + 12.0)
            victim.vx, victim.vy = -370.0, self.rng.uniform(-45.0, 45.0)
            ring.trigger_rope_bounce("left", 68.0)
        elif side == "right":
            victim.x = max(victim.x, hi_x - 12.0)
            victim.vx, victim.vy = 370.0, self.rng.uniform(-45.0, 45.0)
            ring.trigger_rope_bounce("right", 68.0)
        elif side == "bottom":
            victim.y = max(victim.y, ring.max_y - 12.0)
            victim.vx, victim.vy = self.rng.uniform(-80.0, 80.0), 330.0
            ring.trigger_rope_bounce("bottom", 68.0)
        else:
            victim.y = min(victim.y, ring.min_y + 12.0)
            victim.vx, victim.vy = self.rng.uniform(-80.0, 80.0), -330.0
            ring.trigger_rope_bounce("top", 68.0)
        victim.z = 215.0
        victim.vz = 290.0

        self.eliminations_total += 1
        vst = self.stats.get(victim.roster_id)
        if vst is not None:
            vst["eliminated"] = True
            vst["elim_time"] = elapsed
            vst["eliminated_by"] = attacker.name if attacker is not None else "RING OUT"
        if attacker is not None and attacker.roster_id in self.stats:
            self.stats[attacker.roster_id]["eliminations"] += 1
            attacker.add_momentum(14.0)

        rem = self.remaining_total(wrestlers)
        by_s = f" BY {attacker.name}" if attacker is not None else ""
        self.elim_banner = f"{victim.name} ELIMINATED{by_s}!  ({rem} LEFT)"
        self.elim_banner_timer = 2.6
        callouts.append(FloatingCallout("ELIMINATED!!", victim.x, victim.y - 125.0, (255, 88, 72)))
        sfx.play("rope", x=victim.x)
        sfx.play("crowd_ooh")
        sfx.play_crowd_pop(1.0)
        crowd_fx.trigger_pop(1.0)

        # If Ring was FULL (6/6), trigger a dramatic 3..2..1..BUZZER! countdown for the next entrant!
        if self.ring_full_paused and self.queue:
            self.ring_full_paused = False
            self.countdown = 3.0
            self.last_beep_sec = 4

        # Player Early-Elimination Menu once the last player was tossed while the match continues!
        if victim.control != "CPU" and rem >= 2 and not self.spectating:
            self.last_human_out = victim.control
            victim.control = "CPU"
            if not any(w.control != "CPU" for w in self.active_fighters(wrestlers)):
                self.p1_eliminated_menu = True
                self.menu_cursor = 0

    def pop_next_entrant(self, elapsed: float) -> tuple[int, str, str] | None:
        if not self.queue:
            return None
        eno, wid = self.queue.pop(0)
        ctrl = self.control_for(wid)
        if ctrl == "P1":
            self.player_entered = True
        self.stats[wid]["enter_time"] = elapsed
        self.entrants_entered += 1
        self.banner_entrant = f"ENTRANT #{eno}:  {ROSTER_BY_ID[wid]['name']}!!"
        self.banner_entrant_wid = wid
        self.banner_entrant_no = eno
        self.banner_entrant_timer = 3.2
        self.countdown = self.interval
        self.last_beep_sec = 99
        return eno, wid, ctrl

    def update(
        self,
        dt: float,
        wrestlers: list,
        ring,
        sfx,
        crowd_fx,
        callouts: list[FloatingCallout],
        elapsed: float,
        ai_difficulty: str = "NORMAL",
        match=None,
    ) -> tuple[int, str, str] | None:
        """Advance countdown, Rope Eliminations & check for next Rumble entrant (respecting hard 6-man cap!)."""
        if not self.active:
            return None
        if self.banner_entrant_timer > 0.0:
            self.banner_entrant_timer = max(0.0, self.banner_entrant_timer - dt)
        if self.elim_banner_timer > 0.0:
            self.elim_banner_timer = max(0.0, self.elim_banner_timer - dt)

        # Update ongoing Over-the-Top-Rope struggles!
        for el in list(self.active_elims):
            res = el.update(dt, ring, sfx, ai_difficulty=ai_difficulty)
            if res == "eliminated":
                self.execute_elimination(el.victim, el.attacker, el.side, wrestlers, ring, sfx, crowd_fx, callouts, elapsed, match=match)
            elif res == "escaped":
                callouts.append(FloatingCallout("SKIN THE CAT!!", el.victim.x, el.victim.y - 118.0, (112, 244, 152)))
        self.active_elims = [el for el in self.active_elims if not el.done]

        # Countdown & Hard 6-Man Ring Cap!
        if not self.queue:
            self.ring_full_paused = False
            return None

        active_n = len(self.active_fighters(wrestlers))
        if active_n >= self.max_active:
            self.ring_full_paused = True
            return None

        self.ring_full_paused = False
        # Avoid dead-air wait when ring is down to 1 lone survivor while more entrants are queued!
        if active_n <= 1 and self.countdown > 3.0:
            self.countdown = 3.0
            self.last_beep_sec = 4
        self.countdown -= dt
        sec = int(math.ceil(self.countdown))
        if 1 <= sec <= 10 and sec < self.last_beep_sec:
            self.last_beep_sec = sec
            sfx.play("rumble_tick_final" if sec <= 3 else "rumble_tick")
        if self.countdown <= 0.0:
            sfx.play("buzzer")
            sfx.play_crowd_pop(0.85)
            crowd_fx.trigger_pop(0.85)
            return self.pop_next_entrant(elapsed)
        return None

    def top_eliminator(self) -> tuple[str, int]:
        best_n, best_c = "NONE", 0
        for st in self.stats.values():
            if st["eliminations"] > best_c:
                best_n, best_c = st["name"], st["eliminations"]
        return best_n, best_c

    def draw_overlay_ui(
        self,
        screen: pygame.Surface,
        wrestlers: list,
        elapsed: float,
        font: pygame.font.Font,
        small_font: pygame.font.Font,
        big_font: pygame.font.Font,
        winner=None,
        camera=None,
        suppress_winner_box: bool = False,
    ) -> None:
        if not self.active:
            return

        for el in self.active_elims:
            el.draw_ui(screen, font, camera=camera)

        # Top-Center Royal Rumble Status Bar (Remaining / Active / Countdown!)
        rem = self.remaining_total(wrestlers)
        act_n = len(self.active_fighters(wrestlers))
        if self.ring_full_paused and self.queue:
            cd_str = "RING FULL (6/6) — NEXT ON DECK"
            cd_col = (255, 178, 68)
        elif self.queue:
            sec = max(0, int(math.ceil(self.countdown)))
            cd_str = f"NEXT ENTRANT #{self.queue[0][0]} IN:  {sec:02d}s"
            cd_col = (255, 88, 72) if sec <= 5 else (255, 228, 86)
        else:
            cd_str = f"ALL {self.size} LEGENDS ENTERED!"
            cd_col = (112, 236, 152)

        info_s = f"ROYAL RUMBLE   |   IN RING: {act_n}/6   |   REMAINING: {rem}/{self.size}   |   {cd_str}"
        info_s = info_s.replace("ROYAL RUMBLE   |   ", "")
        text_plate(screen, info_s, small_font, WINDOW_W // 2, 58, cd_col, tag="ROYAL RUMBLE", height=22)

        # Big Dramatic 10..9..8..3..2..1 Countdown Box (cleanly below status bar!)
        if self.queue and not self.ring_full_paused and 0.0 < self.countdown <= 10.0:
            sec = max(1, int(math.ceil(self.countdown)))
            cbox = pygame.Rect(WINDOW_W // 2 - 42, 86, 84, 40)
            draw_slant(screen, cbox, (8, 8, 12), 12, alpha=230)
            draw_slant(screen, pygame.Rect(cbox.x, cbox.bottom - 4, cbox.w - 2, 4), THEME["danger"] if sec <= 3 else THEME["gold"], 2)
            ct = display_font(30).render(str(sec), True, (255, 255, 255))
            screen.blit(ct, (cbox.centerx - ct.get_width() // 2, cbox.centery - ct.get_height() // 2))

        # Compact Non-Blocking PPV Entrant Nameplate Lower-Third (does NOT cover live ring action!)
        if self.banner_entrant_timer > 0.0 and self.banner_entrant:
            ent_info = ROSTER_BY_ID.get(self.banner_entrant_wid)
            e_col = ent_info["color"] if ent_info else (255, 214, 64)
            e_nick = f"{ent_info['nickname']}  •  {ent_info['finisher']}" if ent_info else "ENTERING THE ROYAL RUMBLE!"
            plate_w, plate_h = 420, 48
            px = WINDOW_W // 2 - plate_w // 2
            py = WINDOW_H - 108
            draw_slant(screen, pygame.Rect(px, py, plate_w, plate_h), (8, 8, 12), 14, alpha=228)
            draw_slant(screen, pygame.Rect(px, py, 26, plate_h), e_col, 14)
            draw_slant(screen, pygame.Rect(px + 20, py + plate_h - 3, plate_w - 22, 3), THEME["accent"], 1)
            bt = render_fit(display_font(22), self.banner_entrant.upper(), (255, 255, 255), plate_w - 60)
            st_e = render_fit(small_font, e_nick.upper(), (200, 202, 214), plate_w - 60)
            screen.blit(bt, (px + 38, py + 3))
            screen.blit(st_e, (px + 38, py + 28))

        # Elimination Banner (sits cleanly below status bar / countdown without overlap!)
        if self.elim_banner_timer > 0.0 and self.elim_banner:
            ey = 132 if (self.queue and not self.ring_full_paused and 0.0 < self.countdown <= 10.0) else 86
            text_plate(screen, self.elim_banner, font, WINDOW_W // 2, ey, (255, 255, 255), tag="ELIMINATED", height=24)

        # Skip-to-my-entry hint if player picked a late slot (#10 / #18 / Random)
        if not self.player_entered and not self.spectating and not self.p1_eliminated_menu:
            text_plate(
                screen, f"YOUR ENTRY IS #{self.player_entry_no} ({ROSTER_BY_ID[self.player_id]['name']}) — PRESS F / RB TO FAST-FORWARD",
                font, WINDOW_W // 2, WINDOW_H - 56, (255, 255, 255), accent=THEME["gold"], tag="ON DECK", height=24,
            )

        # Player Early-Elimination Arcade Choice Menu!
        if self.p1_eliminated_menu:
            box = pygame.Rect(WINDOW_W // 2 - 220, WINDOW_H // 2 - 104, 440, 208)
            modal_box(screen, box, THEME["danger"], dim_screen=True)
            modal_title(screen, box, "YOU WERE ELIMINATED!", 28)
            opts = ("TAKE OVER NEXT / ACTIVE LEGEND", "SPECTATE THE FINISH", "RESTART ROYAL RUMBLE")
            for idx, opt in enumerate(opts):
                orct = pygame.Rect(box.x + 28, box.y + 64 + idx * 42, box.w - 56, 34)
                option_row(screen, orct, opt, idx == self.menu_cursor, THEME["danger"], font)

        # End-of-Rumble Winner & Stats Scoreboard (suppressed once unified M4 PPV Results Panel is visible!)
        if winner is not None and not suppress_winner_box:
            st = self.stats.get(winner.roster_id, {})
            top_name, top_elims = self.top_eliminator()
            surv = int(max(0.0, elapsed - (st.get("enter_time") or 0.0)))
            box = pygame.Rect(WINDOW_W // 2 - 280, 148, 560, 172)
            modal_box(screen, box, THEME["gold"])
            screen.blit(tracked("ROYAL RUMBLE WINNER", 11, THEME["gold"], 3), (box.x + 24, box.y + 12))
            t1 = render_fit(display_font(30), winner.name.upper(), (255, 255, 255), box.w - 48)
            screen.blit(t1, (box.x + 24, box.y + 24))
            lines = [
                f"ENTRY NUMBER: #{st.get('entry_no', 1)}   |   ELIMINATIONS: {st.get('eliminations', 0)}   |   SURVIVED: {surv // 60:02d}:{surv % 60:02d}",
                f"MOST ELIMINATIONS: {top_name} ({top_elims})   |   TOTAL ELIMINATED: {self.eliminations_total} / {max(1, self.size - 1)}",
                "PRESS START / R: NEW ROYAL RUMBLE   |   BACK / ESC: MATCH SETUP",
            ]
            for li, line in enumerate(lines):
                col = (232, 240, 248) if li < 2 else (178, 224, 184)
                lt = render_fit(font, line, col, box.w - 32)
                screen.blit(lt, (box.centerx - lt.get_width() // 2, box.y + 72 + li * 30))
