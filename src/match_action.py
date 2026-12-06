"""Empire Sports Pro Wrestling — Competitive Action & Match Drama Engine (Phases 1–4).

Simulation-owned, deterministic (60 Hz) systems that elevate match interactivity,
counterplay, wrestling psychology, and broadcast drama without altering core controls:

  Phase 1: Skill-based timed Reversal/Counter window (140ms + 450ms anti-spam lockout)
           & Whip-Rebound Counter Clash detection.
  Phase 2: Active Pin Kick-Out Tension Bar (oscillating needle + damage-scaled gold sweet
           spot + 2.9 near-fall adrenaline surge) & Submission Rope-Crawl + Rope Break.
  Phase 3: 3-Act Match Pacing Director, Archetype Tactical Bias (powerhouse / technician /
           showstopper), Anti-Stalemate Aggression Director, & Fighting Spirit comebacks.
  Phase 4: Momentum Variety Bonus (1.45x fresh variety, 0.55x spam decay), Taunt Risk/Reward,
           and Steel Cage Wall Pull-Down Super-Slam.
"""
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from ratings import (
    fighting_spirit_dur,
    momentum_charisma_mult,
    pin_needle_speed_mult,
    pin_sweet_spot_bonus,
    reversal_window_s,
    stamina_regen_mult,
    submission_crawl_mult,
)


# ---------------------------------------------------------------------------
# Phase 1: Timed Reversal Window & Whip-Rebound Counter Clash
# ---------------------------------------------------------------------------
REVERSAL_WINDOW_S: float = 0.14        # 140 ms skill timing window
REVERSAL_LOCKOUT_S: float = 0.45       # 450 ms anti-spam lockout on mistimed press
REVERSAL_MOMENTUM_GAIN: float = 14.0
REVERSAL_STAMINA_GAIN: float = 10.0
WHIP_CLASH_DIST_PX: float = 78.0


@dataclass
class _ReversalState:
    window_t: float = 0.0
    lockout_t: float = 0.0
    consecutive: int = 0
    last_clash_t: float = -9.0


class ReversalController:
    """Manages skill-timed defensive reversals and Irish-whip rebound counter clashes."""

    def __init__(self) -> None:
        self._st: Dict[int, _ReversalState] = {}
        self.total_reversals: int = 0
        self.total_whip_clashes: int = 0

    def _get(self, w) -> _ReversalState:
        st = self._st.get(id(w))
        if st is None:
            st = self._st[id(w)] = _ReversalState()
        return st

    def step(self, dt: float) -> None:
        for st in self._st.values():
            if st.window_t > 0.0:
                st.window_t = max(0.0, st.window_t - dt)
            if st.lockout_t > 0.0:
                st.lockout_t = max(0.0, st.lockout_t - dt)

    def open_window(self, defender, has_threat: bool) -> bool:
        """Attempt to open the 140 ms reversal window. Returns True if opened, False if locked out."""
        st = self._get(defender)
        if st.lockout_t > 0.0:
            return False
        if has_threat:
            st.window_t = reversal_window_s(defender)
            return True
        # Mistimed press with no incoming threat incurs anti-spam lockout
        st.lockout_t = REVERSAL_LOCKOUT_S
        st.consecutive = 0
        return False

    def is_window_active(self, defender) -> bool:
        return self._get(defender).window_t > 0.0

    def consume_strike_reversal(self, sim, defender, attacker, sfx) -> bool:
        """If defender has an active reversal window against an incoming strike, execute counter!"""
        st = self._get(defender)
        if st.window_t <= 0.0:
            return False
        st.window_t = 0.0
        st.lockout_t = 0.25
        st.consecutive += 1
        self.total_reversals += 1
        # Stun attacker & award momentum + stamina to defender
        try:
            attacker.start_state("dizzy")
            attacker.vx = -math.cos(attacker.facing_angle) * 140.0
            attacker.vy = -math.sin(attacker.facing_angle) * 140.0
        except Exception:
            pass
        if hasattr(defender, "add_momentum"):
            defender.add_momentum(REVERSAL_MOMENTUM_GAIN)
        defender.stamina = min(100.0, float(getattr(defender, "stamina", 100.0)) + REVERSAL_STAMINA_GAIN)
        try:
            sfx.play("parry", x=defender.x)
            sfx.play_crowd_pop(0.65)
        except Exception:
            pass
        sim.match.flash_banner(f"COUNTER REVERSAL!! {defender.name}!", 0.95)
        return True

    def check_whip_rebound_clash(self, sim, dt: float, sfx) -> bool:
        """Detect dramatic head-on clashes when a rope_rebound runner collides with a striking/charging foe."""
        now = float(getattr(sim, "match_elapsed", 0.0))
        active = [w for w in sim.wrestlers if getattr(w, "role", "active") == "active" and not getattr(w, "outside_ring", False)]
        for i in range(len(active)):
            a = active[i]
            if str(getattr(a, "state", "")) != "rope_rebound":
                continue
            sa = self._get(a)
            if now - sa.last_clash_t < 1.2:
                continue
            for j in range(len(active)):
                if i == j:
                    continue
                b = active[j]
                if getattr(a, "team_id", 0) == getattr(b, "team_id", 1):
                    continue
                if str(getattr(b, "state", "")) not in ("punch", "kick", "rope_run", "rope_rebound"):
                    continue
                # Never hijack a deliberate contextual Irish-whip rebound dropkick into a double-clash!
                if getattr(b, "whip_rebound_dropkick", False) or getattr(b, "strike_variant", "") == "dropkick_v2":
                    continue
                if math.hypot(a.x - b.x, a.y - b.y) <= WHIP_CLASH_DIST_PX:
                    sa.last_clash_t = now
                    self._get(b).last_clash_t = now
                    self.total_whip_clashes += 1
                    # High-impact double collision / rebound counter clash!
                    for w, other in ((a, b), (b, a)):
                        dx = w.x - other.x
                        dy = w.y - other.y
                        d = math.hypot(dx, dy) or 1.0
                        w.vx = (dx / d) * 195.0
                        w.vy = (dy / d) * 195.0
                        w.damage = min(100.0, float(w.damage) + float(getattr(w, "sim_dmg_scale", 1.0)) * 5.0)
                        if hasattr(w, "add_momentum"):
                            w.add_momentum(10.0)
                        try:
                            w.start_state("fall")
                            w.vz = 115.0
                        except Exception:
                            pass
                    try:
                        sfx.play("slam_heavy", x=(a.x + b.x) * 0.5)
                        sfx.play_crowd_pop(0.85)
                        sim.ring.trigger_mat_bounce(68.0)
                    except Exception:
                        pass
                    sim.match.flash_banner("DOUBLE COLLISION OFF THE ROPES!!", 1.15)
                    return True
        return False


# ---------------------------------------------------------------------------
# Phase 2: Active Pin Kick-Out Tension Bar & Submission Rope-Crawl
# ---------------------------------------------------------------------------
PIN_NEEDLE_HZ: float = 1.35            # crisp readable oscillation speed
SUB_ROPE_BREAK_PX: float = 20.0        # distance to ring rope that triggers authentic Rope Break


class PinKickoutMeter:
    """Oscillating tension needle + damage-scaled gold sweet spot during active pinfall covers."""

    def __init__(self) -> None:
        self.active: bool = False
        self.phase: float = 0.0
        self.needle: float = 0.5
        self.zone_lo: float = 0.34
        self.zone_hi: float = 0.66
        self.victim_id: int = 0
        self.near_falls: int = 0
        self._miss_penalty_t: float = 0.0

    def step(self, sim, dt: float) -> None:
        act = sim.match.active_pin_or_sub() if hasattr(sim.match, "active_pin_or_sub") else None
        if act is None or getattr(act, "kind", "") != "pin" or getattr(act, "victim", None) is None:
            self.active = False
            self._miss_penalty_t = 0.0
            return
        vic = act.victim
        if not self.active or self.victim_id != id(vic):
            self.active = True
            self.victim_id = id(vic)
            self.phase = 0.0
            self._miss_penalty_t = 0.0
        if self._miss_penalty_t > 0.0:
            self._miss_penalty_t = max(0.0, self._miss_penalty_t - dt)
        dmg = max(0.0, min(100.0, float(getattr(vic, "damage", 0.0))))
        # Sweet spot shrinks smoothly with damage and scales with TOU rating
        half_w = max(0.06, min(0.24, 0.18 - 0.11 * (dmg / 100.0) + pin_sweet_spot_bonus(vic)))
        self.zone_lo = 0.50 - half_w
        self.zone_hi = 0.50 + half_w
        # Speed accelerates slightly at high damage and steadies for high-TOU legends
        hz = PIN_NEEDLE_HZ * (1.0 + 0.35 * (dmg / 100.0)) * pin_needle_speed_mult(vic)
        self.phase += dt * hz * 2.0 * math.pi
        self.needle = 0.5 - 0.5 * math.cos(self.phase)

    def in_sweet_spot(self) -> bool:
        return self.active and self._miss_penalty_t <= 0.0 and (self.zone_lo <= self.needle <= self.zone_hi)

    def try_timed_kickout(self, sim, victim, sfx) -> bool:
        """Called when victim presses A/X during a pin. Returns True if timed kick-out succeeded!"""
        if not self.active or id(victim) != self.victim_id:
            return False
        if not self.in_sweet_spot():
            self._miss_penalty_t = 0.22
            return False
        act = sim.match.active_pin_or_sub() if hasattr(sim.match, "active_pin_or_sub") else None
        if act is None or getattr(act, "kind", "") != "pin":
            return False
        is_near_fall = int(getattr(act, "pin_count", 0)) >= 2
        if is_near_fall:
            self.near_falls += 1
        try:
            act._kickout(sfx, sim.match, was_sub=False, perfect=True)
        except Exception:
            return False
        if is_near_fall:
            if hasattr(victim, "add_momentum"):
                victim.add_momentum(22.0)
            sim.match.flash_banner(f"2.9!! {victim.name} KICKS OUT AT THE LAST SECOND!!", 1.35)
            try:
                sfx.play_crowd_pop(1.0)
            except Exception:
                pass
        self.active = False
        return True


class SubmissionCrawlController:
    """Allows a trapped submission victim inside the ring to actively crawl toward the ropes for a Rope Break."""

    def __init__(self) -> None:
        self.rope_breaks: int = 0
        self.active: bool = False
        self.rope_dist_px: float = 999.0

    def step(self, sim, dt: float, stick_p1: Tuple[float, float], stick_p2: Tuple[float, float], sfx) -> bool:
        act = sim.match.active_pin_or_sub() if hasattr(sim.match, "active_pin_or_sub") else None
        if act is None or getattr(act, "kind", "") != "submission":
            self.active = False
            self.rope_dist_px = 999.0
            return False
        vic = getattr(act, "victim", None)
        att = getattr(act, "actor", None)
        if vic is None or att is None or getattr(vic, "outside_ring", False):
            self.active = False
            return False
        # No rope breaks in Falls Count Anywhere or Hell in a Cell outside-ring
        if str(getattr(sim, "match_mode", "")) in ("FALLS COUNT ANYWHERE",):
            self.active = False
            return False
        self.active = True
        ring = sim.ring
        min_x, max_x = ring.bounds_at_y(vic.y)
        # Choose stick input for victim (or AI smartly crawls toward nearest rope!)
        if getattr(vic, "control", "") == "P1":
            sx, sy = stick_p1
        elif getattr(vic, "control", "") == "P2":
            sx, sy = stick_p2
        else:
            # CPU victim fights toward nearest rope!
            dl, dr = abs(vic.x - min_x), abs(max_x - vic.x)
            du, dd = abs(vic.y - ring.min_y), abs(ring.max_y - vic.y)
            m = min(dl, dr, du, dd)
            sx, sy = (-1.0, 0.0) if m == dl else ((1.0, 0.0) if m == dr else ((0.0, -1.0) if m == du else (0.0, 1.0)))

        mag = math.hypot(sx, sy)
        if mag > 0.25:
            dmg = max(0.0, min(100.0, float(getattr(vic, "damage", 0.0))))
            crawl_spd = (52.0 - 24.0 * (dmg / 100.0)) * submission_crawl_mult(vic, att) * dt
            dx = (sx / mag) * crawl_spd
            dy = (sy / mag) * crawl_spd
            vic.x = max(min_x, min(max_x, vic.x + dx))
            vic.y = max(ring.min_y, min(ring.max_y, vic.y + dy))
            att.x = max(min_x, min(max_x, att.x + dx))
            att.y = max(ring.min_y, min(ring.max_y, att.y + dy))
            if hasattr(act, "anchor_x"):
                act.anchor_x += dx
                act.anchor_y += dy

        min_x2, max_x2 = ring.bounds_at_y(vic.y)
        dist = min(abs(vic.x - min_x2), abs(max_x2 - vic.x), abs(vic.y - ring.min_y), abs(ring.max_y - vic.y))
        self.rope_dist_px = dist
        if dist <= SUB_ROPE_BREAK_PX:
            self.rope_breaks += 1
            try:
                act._kickout(sfx, sim.match, was_sub=True, perfect=True)
            except Exception:
                return False
            sim.match.flash_banner(f"ROPE BREAK!! {vic.name} REACHES THE ROPES!!", 1.25)
            try:
                sfx.play("ref_count", x=vic.x)
                sfx.play_crowd_pop(0.75)
            except Exception:
                pass
            self.active = False
            return True
        return False


# ---------------------------------------------------------------------------
# Phase 3: 3-Act Match Pacing, Archetypes, Anti-Stalemate & Fighting Spirit
# ---------------------------------------------------------------------------
ARCHETYPES: Dict[str, str] = {
    "hogan": "powerhouse", "warrior": "powerhouse", "undertaker": "powerhouse",
    "vader": "powerhouse", "bundy": "powerhouse", "bossman": "powerhouse",
    "bambam": "powerhouse", "duggan": "powerhouse", "hawk": "powerhouse",
    "animal": "powerhouse", "ax": "powerhouse", "smash": "powerhouse", "anvil": "powerhouse",
    "bret": "technician", "owen": "technician", "perfect": "technician",
    "dibiase": "technician", "tito": "technician", "rude": "technician",
    "mountie": "technician", "razor": "technician", "danroman": "technician", "irs": "technician",
    "hbk": "showstopper", "macho": "showstopper", "jannetty": "showstopper",
    "honky": "showstopper", "brutus": "showstopper",
}


def archetype_of(w) -> str:
    return ARCHETYPES.get(str(getattr(w, "roster_id", "")).lower(), "technician")


class MatchPacingDirector:
    """Tracks 3-Act psychology, anti-stalemate pressure, and Fighting Spirit comeback surges."""

    def __init__(self) -> None:
        self.act: int = 1
        self.idle_combat_s: float = 0.0
        self._last_dmg_sum: float = 0.0
        self.spirit_t: Dict[int, float] = {}     # id(w) -> remaining Fighting Spirit seconds

    def trigger_fighting_spirit(self, sim, w, dur: Optional[float] = None) -> None:
        eff_dur = fighting_spirit_dur(w) if dur is None else float(dur)
        self.spirit_t[id(w)] = max(self.spirit_t.get(id(w), 0.0), eff_dur)
        sim.match.flash_banner(f"FIGHTING SPIRIT!! {w.name} SURGES BACK!", 1.05)

    def has_fighting_spirit(self, w) -> bool:
        return self.spirit_t.get(id(w), 0.0) > 0.0

    def step(self, sim, dt: float, near_falls: int = 0) -> None:
        active = [w for w in sim.wrestlers if getattr(w, "role", "active") == "active"]
        dmg_sum = sum(float(getattr(w, "damage", 0.0)) for w in active)
        avg_dmg = dmg_sum / max(1, len(active))
        if avg_dmg >= 70.0 or near_falls >= 1:
            self.act = 3
        elif avg_dmg >= 32.0:
            self.act = 2
        else:
            self.act = 1

        if dmg_sum > self._last_dmg_sum + 0.1:
            self.idle_combat_s = 0.0
        else:
            self.idle_combat_s += dt
        self._last_dmg_sum = dmg_sum

        for wid in list(self.spirit_t):
            self.spirit_t[wid] = max(0.0, self.spirit_t[wid] - dt)
            if self.spirit_t[wid] <= 0.0:
                del self.spirit_t[wid]
        # Apply Fighting Spirit stamina regen boost (scaled by STM rating)
        for w in active:
            if self.has_fighting_spirit(w):
                w.stamina = min(100.0, float(getattr(w, "stamina", 100.0)) + 9.0 * stamina_regen_mult(w) * dt)

    @property
    def stalemate_pressure(self) -> float:
        """0.0 .. 1.0 urgency boost when no offense has landed for >= 3.5 s."""
        if self.idle_combat_s < 3.5:
            return 0.0
        return min(1.0, (self.idle_combat_s - 3.5) / 2.5)


# ---------------------------------------------------------------------------
# Phase 4: Momentum Variety Bonus & Steel Cage Wall Pull-Down Super-Slam
# ---------------------------------------------------------------------------
class MomentumVarietyTracker:
    """Rewards mixing strikes, kicks, grapples, whips, aerials & reversals (1.45x vs 0.55x spam)."""

    def __init__(self) -> None:
        self._hist: Dict[int, deque] = {}

    def record_and_multiplier(self, w, category: str) -> float:
        q = self._hist.setdefault(id(w), deque(maxlen=4))
        same_tail = 0
        for prev in reversed(q):
            if prev == category:
                same_tail += 1
            else:
                break
        fresh = category not in q
        q.append(category)
        if same_tail >= 2:
            return 0.55
        if fresh:
            return 1.45 * momentum_charisma_mult(w)
        return 1.0


def try_cage_wall_pulldown(sim, actor, sfx) -> bool:
    """In a Steel Cage match, pull an opponent climbing/perched on the cage wall into a huge super-slam!"""
    if not getattr(sim.ring, "steel_cage", False):
        return False
    if str(getattr(actor, "state", "")) not in ("idle", "walk", "run"):
        return False
    for e in sim.wrestlers:
        if e is actor or getattr(e, "role", "active") != "active":
            continue
        if getattr(e, "team_id", 0) == getattr(actor, "team_id", 1):
            continue
        if str(getattr(e, "state", "")) in ("cage_climb", "cage_top"):
            if math.hypot(e.x - actor.x, e.y - actor.y) <= 115.0:
                from sim_style import CENTER_X, CENTER_Y
                dx = float(CENTER_X) - e.x
                dy = float(CENTER_Y) - e.y
                d = math.hypot(dx, dy) or 1.0
                e.cage_escape_prog = 0.0
                e.cage_wall = ""
                e.z = min(90.0, max(24.0, float(getattr(e, "z", 40.0))))
                e.vx = (dx / d) * 185.0
                e.vy = (dy / d) * 185.0
                e.vz = 95.0
                e.damage = min(100.0, float(e.damage) + float(getattr(e, "sim_dmg_scale", 1.0)) * 11.0)
                e.since_hit_timer = 0.0
                e.start_state("fall")
                if hasattr(actor, "add_momentum"):
                    actor.add_momentum(16.0)
                try:
                    sim.ring.trigger_cage_shake(22.0)
                    sim.ring.trigger_mat_bounce(85.0)
                    sfx.play("slam_finisher", x=e.x)
                    sfx.play_crowd_pop(0.95)
                except Exception:
                    pass
                sim.match.flash_banner(f"PULLED OFF THE STEEL CAGE!! {actor.name} SLAMS {e.name}!!", 1.35)
                return True
    return False


# ---------------------------------------------------------------------------
# Unified MatchActionDirector attached to sim.action_director
# ---------------------------------------------------------------------------
class MatchActionDirector:
    """Single simulation-owned coordinator for Phases 1–4 competitive action mechanics."""

    def __init__(self) -> None:
        self.reversals = ReversalController()
        self.pin_meter = PinKickoutMeter()
        self.sub_crawl = SubmissionCrawlController()
        self.pacing = MatchPacingDirector()
        self.variety = MomentumVarietyTracker()
        self.cage_pulldowns: int = 0

    def step(self, sim, dt: float, stick_p1: Tuple[float, float], stick_p2: Tuple[float, float], sfx) -> None:
        if getattr(sim.match, "is_victory", False):
            self.pin_meter.active = False
            self.sub_crawl.active = False
            return
        self.reversals.step(dt)
        self.reversals.check_whip_rebound_clash(sim, dt, sfx)
        self.pin_meter.step(sim, dt)
        self.sub_crawl.step(sim, dt, stick_p1, stick_p2, sfx)
        self.pacing.step(sim, dt, near_falls=self.pin_meter.near_falls)

    def on_defensive_press(self, sim, actor, btn: str, sfx) -> bool:
        """Handle active pin kick-out, cage wall pull-down, or timed reversal window on button press."""
        # 1. Active Pin Kick-Out Tension Bar
        if self.pin_meter.active and id(actor) == self.pin_meter.victim_id and btn in ("A", "X"):
            if self.pin_meter.try_timed_kickout(sim, actor, sfx):
                if self.pin_meter.near_falls >= 1:
                    self.pacing.trigger_fighting_spirit(sim, actor)
                return True
        # 2. Steel Cage Wall Pull-Down Slam
        if btn == "X" and try_cage_wall_pulldown(sim, actor, sfx):
            self.cage_pulldowns += 1
            return True
        # 3. Timed Reversal Window when opponent is actively striking nearby
        if btn in ("B", "X") and str(getattr(actor, "state", "")) in ("idle", "walk", "block"):
            threat = any(
                o is not actor
                and getattr(o, "team_id", 0) != getattr(actor, "team_id", 1)
                and str(getattr(o, "state", "")) in ("punch", "kick", "rope_rebound")
                and math.hypot(o.x - actor.x, o.y - actor.y) <= 135.0
                for o in sim.wrestlers
            )
            if threat:
                self.reversals.open_window(actor, has_threat=True)
        return False


def attach_action_director(sim) -> MatchActionDirector:
    ad = MatchActionDirector()
    sim.action_director = ad
    return ad
