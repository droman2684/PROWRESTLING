"""Innovative Ring Psychology & Tactical Arcade Combat System.

Augments the core wrestling simulation cleanly with:
  1. Sweet-Spot Lock-Up Timing Pulse (skill timing beats mindless mashing)
  2. Readable Counter / Reversal Windows (timed Guard reverses heavy strikes & throws)
  3. Heartbeat "2.99" Pin Kickout Timing Bar (Green clean kickout / Gold 2.99 dramatic near-fall)
  4. Targeted Limb Damage (Head / Torso / Legs) with real gameplay & submission payoffs
  5. Once-Per-Match Archetype "Fighting Spirit" Comebacks (Hulk-Up / Juggernaut / Chain Mastery / Dirty Turnaround)
  6. Submission Rope-Break Crawl (crawl toward the nearest rope to force a Referee Rope Break!)
"""
from __future__ import annotations

import math
from typing import Dict, Optional, Tuple

import pygame

from render3d import studio_ui as UI


_HEAD_MOVES = (
    "DDT", "PILEDRIVER", "TOMBSTONE", "SUPERKICK", "SWEET CHIN", "STUNNER", "CUTTER",
    "RKO", "NECKBREAKER", "BULLDOG", "SLEEPER", "COBRA", "MILLION", "HEADBUTT",
    "PUNCH", "JAB", "HOOK", "LARIAT", "CLOTHESLINE", "BIG BOOT", "EYE",
)
_LEG_MOVES = (
    "SHARPSHOOTER", "FIGURE", "SCORPION DEATHLOCK", "BOSTON CRAB", "ANKLE",
    "DRAGON SCREW", "CHOP BLOCK", "LOW KICK", "SWEEP", "KNEE", "LEG",
)

_SHOWMAN_IDS = {"hogan", "hollywood_hogan", "warrior", "sting", "macho", "hbk", "brutus", "duggan", "tatanka", "goldust"}
_GIANT_IDS = {"vader", "andre", "yokozuna", "earthquake", "bundy", "bambam", "sid", "nash", "diesel", "undertaker", "bossman", "luger", "hawk", "animal", "ax", "smash"}
_TECH_IDS = {"bret", "owen", "perfect", "flair", "bulldog", "tito", "jannetty", "anvil"}


def archetype_comeback_name(roster_id: str) -> Tuple[str, str]:
    rid = (roster_id or "").lower()
    if rid in _SHOWMAN_IDS:
        return "showman", "HULK-UP!! NO-SELL SURGE!"
    if rid in _GIANT_IDS:
        return "giant", "JUGGERNAUT ARMOR!!"
    if rid in _TECH_IDS:
        return "tech", "CHAIN MASTERY SURGE!!"
    return "dirty", "DIRTY TURNAROUND!!"


def _classify_limb(move_name: str, state_name: str = "") -> str:
    txt = f"{move_name} {state_name}".upper()
    if any(k in txt for k in _LEG_MOVES):
        return "legs"
    if any(k in txt for k in _HEAD_MOVES):
        return "head"
    return "body"


class TacticalCombatState:
    """Per-match tactical combat state attached to `sim._tactics`."""

    def __init__(self, sim) -> None:
        self.limbs: Dict[int, Dict[str, float]] = {}
        self.prev_dmg: Dict[int, float] = {}
        self.comeback_used: Dict[int, bool] = {}
        self.comeback_timer: Dict[int, float] = {}
        self.comeback_kind: Dict[int, str] = {}

        # Timing mini-games
        self.tie_phase: float = 0.0
        self.pin_needle: float = 0.0
        self.pin_dir: float = 1.0
        self.pin_lockout: float = 0.0
        self.pin_zone_half: float = 0.14

        # Readable counter window
        self.counter_timer: float = 0.0
        self.counter_attacker = None
        self.counter_cooldown: float = 0.0
        self.prev_guard: bool = False

        # The CPU's counter (difficulty-scaled mirror of the player's): per CPU wrestler
        self.cpu_counter_due: Dict[int, float] = {}
        self.cpu_counter_cd: Dict[int, float] = {}
        self.p1_prev_state: str = ""

        # Flash callout
        self.callout_text: str = ""
        self.callout_col: Tuple[int, int, int] = (255, 224, 68)
        self.callout_timer: float = 0.0

        self._init_wrestlers(sim)

    def _init_wrestlers(self, sim) -> None:
        for w in getattr(sim, "wrestlers", ()):
            wid = id(w)
            self.limbs.setdefault(wid, {"head": 0.0, "body": 0.0, "legs": 0.0})
            self.prev_dmg.setdefault(wid, float(getattr(w, "damage", 0.0)))
            self.comeback_used.setdefault(wid, False)
            self.comeback_timer.setdefault(wid, 0.0)
            self.comeback_kind.setdefault(wid, "")

    def get_limbs(self, w) -> Dict[str, float]:
        return self.limbs.setdefault(id(w), {"head": 0.0, "body": 0.0, "legs": 0.0})

    def _flash(self, text: str, col: Tuple[int, int, int] = (255, 224, 68), dur: float = 1.35) -> None:
        self.callout_text = text
        self.callout_col = col
        self.callout_timer = dur

    def _trigger_comeback(self, w, sim, sfx) -> bool:
        wid = id(w)
        if self.comeback_used.get(wid, False):
            return False
        if float(getattr(w, "damage", 0.0)) < 65.0:
            return False
        kind, banner = archetype_comeback_name(str(getattr(w, "roster_id", "")))
        self.comeback_used[wid] = True
        self.comeback_timer[wid] = 6.5
        self.comeback_kind[wid] = kind
        w.add_momentum(26.0)
        if hasattr(sim.match, "flash_banner"):
            sim.match.flash_banner(banner, 2.2)
        self._flash(banner, (255, 214, 64), 2.0)
        if sfx is not None and hasattr(sfx, "play"):
            try:
                sfx.play("crowd_pop_big")
            except Exception:
                pass
        # Dirty turnaround immediately staggers the nearest opponent!
        if kind == "dirty":
            opp = self._nearest_opp(w, sim)
            if opp is not None and math.hypot(opp.x - w.x, opp.y - w.y) < 110.0:
                opp.state = "dizzy"
                opp.state_time = 0.0
                opp.damage = min(100.0, float(opp.damage) + 7.0)
        return True

    def _nearest_opp(self, w, sim):
        best, bd = None, 1e9
        for o in getattr(sim, "wrestlers", ()):
            if o is w or getattr(o, "role", "active") != "active":
                continue
            if getattr(o, "team", -1) == getattr(w, "team", -2) and getattr(sim, "match_mode", "") == "TAG TEAM":
                continue
            d = math.hypot(o.x - w.x, o.y - w.y)
            if d < bd:
                best, bd = o, d
        return best

    def on_p1_action(self, sim, action: str, sfx) -> bool:
        """Called on P1 button edge. Returns True if consumed by a tactical mechanic (e.g. 2.99 kickout)."""
        p1 = next((w for w in getattr(sim, "wrestlers", ()) if getattr(w, "control", "") == "P1"), None)
        if p1 is None:
            return False

        # 1. Heartbeat 2.99 Pin Kickout Timing (authoritative fallback only when sim_grapple.NEEDLE_ESCAPE is off)
        import sim_grapple as _sg
        pin = sim.match.active_pin_or_sub() if hasattr(sim, "match") else None
        pin_vic = getattr(pin, "victim", getattr(pin, "defender", None)) if pin is not None else None
        if not getattr(_sg, "NEEDLE_ESCAPE", True) and pin is not None and pin.kind == "pin" and pin_vic is p1:
            if action in ("A", "B", "X", "Y", "FIN", "PUNCH", "KICK", "GRAPPLE", "RUN", "FINISHER") and self.pin_lockout <= 0.0:
                dist = abs(self.pin_needle - 0.50)
                if dist <= 0.038:
                    # RAZOR-THIN GOLD 2.99 NEAR-FALL KICKOUT!!
                    pin.done = True
                    p1.state = "getup"
                    p1.state_time = 0.0
                    p1.add_momentum(24.0)
                    sim.match.flash_banner("2.99!! WHAT A KICKOUT!!", 2.0)
                    self._flash("2.99!! DRAMATIC KICKOUT!!", (255, 224, 68), 1.8)
                    self._trigger_comeback(p1, sim, sfx)
                    if sfx is not None and hasattr(sfx, "play"):
                        try:
                            sfx.play("crowd_pop_big")
                        except Exception:
                            pass
                    return True
                elif dist <= self.pin_zone_half:
                    # Clean green-zone kickout!
                    pin.done = True
                    p1.state = "getup"
                    p1.state_time = 0.0
                    p1.add_momentum(10.0)
                    sim.match.flash_banner("KICKOUT!", 1.2)
                    self._flash("CLEAN KICKOUT!", (82, 232, 138), 1.2)
                    return True
                else:
                    self.pin_lockout = 0.24
                    self._flash("MISSED TIMING!", (236, 72, 82), 0.5)
                    return False

        # 2. (Lock-up timing removed — pure mash contest!)
        # 3. Taunt in Danger triggers Archetype Fighting Spirit Comeback!
        if action == "TAUNT":
            self._trigger_comeback(p1, sim, sfx)
        return False

    def step(self, sim, dt: float, p1_stick: Tuple[float, float], p1_guard: bool, sfx) -> None:
        """Advance limb tracking, counter windows, heartbeat kickout, comebacks & rope-break crawl."""
        self._init_wrestlers(sim)
        self.callout_timer = max(0.0, self.callout_timer - dt)
        self.counter_cooldown = max(0.0, self.counter_cooldown - dt)
        self.pin_lockout = max(0.0, self.pin_lockout - dt)

        p1 = next((w for w in getattr(sim, "wrestlers", ()) if getattr(w, "control", "") == "P1"), None)

        # 1. Update Limb Damage & Active Comeback Effects
        for w in getattr(sim, "wrestlers", ()):
            wid = id(w)
            cur_d = float(getattr(w, "damage", 0.0))
            prev_d = self.prev_dmg.get(wid, cur_d)
            if cur_d > prev_d + 0.2:
                delta = cur_d - prev_d
                # Showman/Giant active comeback reduces stun & shrugs off light strikes!
                if self.comeback_timer.get(wid, 0.0) > 0.0:
                    ck = self.comeback_kind.get(wid, "")
                    if ck in ("showman", "giant") and str(getattr(w, "state", "")) == "hit":
                        w.state = "idle"
                        w.damage = prev_d + delta * (0.25 if ck == "showman" else 0.35)
                        self._flash("JUGGERNAUT ARMOR!!" if ck == "giant" else "NO-SELL!!", (255, 224, 68), 0.65)
                opp = self._nearest_opp(w, sim)
                mv_nm = str(getattr(opp, "live_strike_id", "") or getattr(opp, "state", "")) if opp else ""
                for it in getattr(sim.match, "interactions", ()):
                    if not it.done and w in it.participants():
                        mv_nm = str(getattr(it, "move_name", mv_nm))
                zone = _classify_limb(mv_nm, str(getattr(w, "hit_zone", "")))
                lb = self.get_limbs(w)
                lb[zone] = min(100.0, lb[zone] + delta * 1.45)
            # Sync with authoritative Wrestler limb_head / limb_torso / limb_legs so HUD never diverges!
            lb_sync = self.get_limbs(w)
            if hasattr(w, "limb_head"):
                lb_sync["head"] = max(lb_sync["head"], float(getattr(w, "limb_head", 0.0)))
                lb_sync["body"] = max(lb_sync["body"], float(getattr(w, "limb_torso", 0.0)))
                lb_sync["legs"] = max(lb_sync["legs"], float(getattr(w, "limb_legs", 0.0)))
            self.prev_dmg[wid] = float(getattr(w, "damage", 0.0))

            if self.comeback_timer.get(wid, 0.0) > 0.0:
                self.comeback_timer[wid] = max(0.0, self.comeback_timer[wid] - dt)

        # 2. Sweet-Spot Lock-Up Needle
        in_tie = any(not it.done and it.kind == "grapple" and getattr(it, "phase", "") == "tie"
                     for it in getattr(sim.match, "interactions", ()))
        if in_tie:
            self.tie_phase = (self.tie_phase + dt * 1.65) % 1.0

        # 3. Heartbeat 2.99 Pin Kickout Needle (only active when sim_grapple.NEEDLE_ESCAPE is off)
        import sim_grapple as _sg
        pin = sim.match.active_pin_or_sub() if hasattr(sim, "match") else None
        pin_vic = getattr(pin, "victim", getattr(pin, "defender", None)) if pin is not None else None
        if not getattr(_sg, "NEEDLE_ESCAPE", True) and pin is not None and pin.kind == "pin" and p1 is not None and pin_vic is p1:
            dmg = float(getattr(p1, "damage", 0.0))
            body_w = self.get_limbs(p1)["body"]
            self.pin_zone_half = max(0.065, 0.20 - (dmg / 100.0) * 0.095 - (body_w / 100.0) * 0.035)
            speed = 1.45 + (dmg / 100.0) * 0.85
            self.pin_needle += self.pin_dir * speed * dt
            if self.pin_needle >= 1.0:
                self.pin_needle, self.pin_dir = 1.0, -1.0
            elif self.pin_needle <= 0.0:
                self.pin_needle, self.pin_dir = 0.0, 1.0
        else:
            self.pin_needle, self.pin_dir = 0.0, 1.0

        # 4. Submission Leg-Wear Pressure Bonus + Rope-Break Crawl!
        if pin is not None and pin.kind == "submission":
            vic = getattr(pin, "victim", None)
            atk = getattr(pin, "actor", None)
            if vic is not None and atk is not None:
                zone = _classify_limb(str(getattr(pin, "move_name", "")))
                wear = self.get_limbs(vic).get(zone, 0.0)
                if wear >= 45.0 and hasattr(pin, "progress"):
                    # Targeted limb wear accelerates submission pressure!
                    pin.progress = min(1.0, float(pin.progress) + dt * 0.035 * (wear / 100.0))
                # Rope-Break Crawl for P1!
                if vic is p1 and not getattr(vic, "outside_ring", False):
                    sx, sy = p1_stick
                    if math.hypot(sx, sy) > 0.25:
                        step_x, step_y = sx * 26.0 * dt, sy * 26.0 * dt
                        vic.x += step_x
                        vic.y += step_y
                        atk.x += step_x
                        atk.y += step_y
                        ring = getattr(sim, "ring", None)
                        if ring is not None:
                            # (was ring.left/right/top/bottom: no ring class has them, so the crawl
                            # crashed the match the moment it moved anyone)
                            x_lo, x_hi = ring.bounds_at_y(vic.y)
                            near_rope = (
                                vic.x <= x_lo + 26.0 or vic.x >= x_hi - 26.0
                                or vic.y <= ring.min_y + 26.0 or vic.y >= ring.max_y - 26.0
                            )
                            if near_rope:
                                pin.done = True
                                vic.state = "getup"
                                vic.state_time = 0.0
                                atk.state = "idle"
                                atk.state_time = 0.0
                                sim.match.flash_banner("ROPE BREAK!!", 1.6)
                                self._flash("ROPE BREAK!!", (86, 188, 255), 1.6)

        # 5. Readable Counter / Reversal Window for P1
        if p1 is not None and getattr(p1, "role", "active") == "active":
            self.counter_timer = max(0.0, self.counter_timer - dt)
            if self.counter_timer <= 0.0 and self.counter_cooldown <= 0.0:
                opp = self._nearest_opp(p1, sim)
                if opp is not None and math.hypot(opp.x - p1.x, opp.y - p1.y) < 118.0:
                    ost = str(getattr(opp, "state", ""))
                    if ost in ("punch", "kick", "clothesline", "dropkick") and float(getattr(opp, "state_time", 0.0)) < 0.16:
                        # Technician comeback widens reversal window!
                        # difficulty (D3): the window narrows on the harder levels
                        base = float(getattr(p1, "diff_ctr_window", 0.30))
                        win_len = base * 1.4 if (self.comeback_timer.get(id(p1), 0.0) > 0.0 and self.comeback_kind.get(id(p1)) == "tech") else base
                        self.counter_timer = win_len
                        self.counter_attacker = opp

            guard_edge = p1_guard and not self.prev_guard
            whiff = float(getattr(p1, "diff_guard_whiff", 0.0))
            if guard_edge and self.counter_timer <= 0.0 and whiff > 0.0:
                # D3: a guard tap with nothing to read locks the counter out a moment (no spamming)
                opp = self._nearest_opp(p1, sim)
                if opp is not None and math.hypot(opp.x - p1.x, opp.y - p1.y) < 160.0:
                    self.counter_cooldown = max(self.counter_cooldown, whiff)
            if guard_edge and self.counter_timer > 0.0 and self.counter_attacker is not None:
                opp = self.counter_attacker
                self.counter_timer = 0.0
                self.counter_cooldown = 1.15
                opp.state = "hit"
                opp.state_time = 0.0
                opp.damage = min(100.0, float(opp.damage) + 6.5)
                opp.__dict__.setdefault("proto_countered_at", []).append(float(getattr(sim, "match_elapsed", 0.0)))
                p1.state = "idle"
                p1.add_momentum(16.0)
                self._flash("REVERSAL!! +16 MOM", (92, 232, 168), 1.35)
                sim.match.flash_banner("COUNTER REVERSAL!!", 1.2)
                self._trigger_comeback(p1, sim, sfx)
                if sfx is not None and hasattr(sfx, "play"):
                    try:
                        sfx.play("punch_3")
                    except Exception:
                        pass
        self.prev_guard = p1_guard

        # 6. The CPU reads the player's strikes too (difficulty: w.diff_counter; 0 = never)
        if p1 is not None and getattr(p1, "role", "active") == "active":
            self._cpu_counters(sim, p1, dt, sfx)

    CPU_COUNTER_REACT = (0.10, 0.20)   # seconds from the strike starting to the CPU's counter
    CPU_COUNTER_COOLDOWN = 1.15
    CPU_COUNTER_FROM = ("idle", "walk", "block", "hit", "punch", "kick")

    def _cpu_counters(self, sim, p1, dt: float, sfx) -> None:
        pst = str(getattr(p1, "state", ""))
        started = pst in ("punch", "kick") and pst != self.p1_prev_state
        self.p1_prev_state = pst
        rng = getattr(getattr(sim, "match", None), "rng", None)
        ad_rev = getattr(getattr(sim, "action_director", None), "reversals", None)
        for w in getattr(sim, "wrestlers", ()):
            if getattr(w, "control", "") != "CPU" or getattr(w, "role", "active") != "active":
                continue
            if ad_rev is not None and hasattr(ad_rev, "is_window_active") and ad_rev.is_window_active(w):
                continue
            p = float(getattr(w, "diff_counter", 0.0))
            if p <= 0.0:
                continue
            wid = id(w)
            self.cpu_counter_cd[wid] = max(0.0, self.cpu_counter_cd.get(wid, 0.0) - dt)
            close = math.hypot(p1.x - w.x, p1.y - w.y) < 118.0
            # same terms as the player's counter: a strike starting in range opens it, and a press
            # inside the 0.30 s window lands it even if the strike has connected by then
            if started and close and self.cpu_counter_cd[wid] <= 0.0 and wid not in self.cpu_counter_due                     and str(getattr(w, "state", "")) in self.CPU_COUNTER_FROM and rng is not None                     and rng.random() < p:
                lo, hi = self.CPU_COUNTER_REACT
                self.cpu_counter_due[wid] = lo + (hi - lo) * rng.random()
            if wid not in self.cpu_counter_due:
                continue
            self.cpu_counter_due[wid] -= dt
            if self.cpu_counter_due[wid] > 0.0:
                continue
            del self.cpu_counter_due[wid]
            if str(getattr(w, "state", "")) not in self.CPU_COUNTER_FROM or sim.match.is_busy(w) or sim.match.is_busy(p1):
                continue                       # knocked down or tied up in the meantime: no counter
            self.cpu_counter_cd[wid] = self.CPU_COUNTER_COOLDOWN
            p1.state = "hit"
            p1.state_time = 0.0
            p1.damage = min(100.0, float(p1.damage) + 6.5)
            w.state = "idle"
            w.add_momentum(16.0)
            self._flash("COUNTERED!", (236, 92, 82), 1.1)
            if hasattr(sim.match, "flash_banner"):
                sim.match.flash_banner(f"{getattr(w, 'name', 'CPU')} COUNTERS!", 1.1)
            if float(getattr(w, "diff_comeback", 0.0)) > 0.0:
                self._trigger_comeback(w, sim, sfx)
            if sfx is not None and hasattr(sfx, "play"):
                try:
                    sfx.play("punch_3")
                except Exception:
                    pass


def ensure_tactics(sim) -> TacticalCombatState:
    st = getattr(sim, "_tactics", None)
    if st is None:
        st = TacticalCombatState(sim)
        sim._tactics = st
    return st


def draw_tactical_hud(overlay: pygame.Surface, sim, now: float) -> None:
    """Draw sleek Pure 2D tactical overlays: Limb H/B/L micro-bars, Counter Flash, Sweet-Spot Tie Bar & 2.99 Pin Bar."""
    st = getattr(sim, "_tactics", None)
    if st is None:
        return
    u = UI.scale(overlay)
    W, H = overlay.get_size()

    # 1. Compact H / B / L Limb Health micro-bars tucked cleanly beneath the 3-bar P1 & CPU nameplates
    # (Hidden in Royal Rumble where 5 compact side cards occupy the top corners.)
    mm_mode = str(getattr(sim, "match_mode", ""))
    act = [w for w in getattr(sim, "wrestlers", ()) if getattr(w, "role", "active") == "active"]
    if mm_mode != "ROYAL RUMBLE" and len(act) >= 2:
        for idx, (w, left) in enumerate(((act[0], True), (act[1], False))):
            lb = st.get_limbs(w)
            px = int(20 * u) if left else W - int(20 * u) - int(226 * u)
            py = int(146 * u)
            for j, (tag, key) in enumerate((("H", "head"), ("B", "body"), ("L", "legs"))):
                val = lb[key]
                bx = px + j * int(76 * u)
                col = (232, 62, 68) if val >= 65 else ((242, 184, 52) if val >= 35 else (72, 186, 128))
                UI.text(overlay, bx, py, tag, int(10 * u), UI.MUTED, "ExtraBold", anchor="topleft", shadow=False)
                r_bg = pygame.Rect(bx + int(14 * u), py + int(2 * u), int(54 * u), int(7 * u))
                pygame.draw.rect(overlay, (16, 22, 38), r_bg, border_radius=3)
                fill_w = max(0, int(r_bg.w * (1.0 - val / 100.0)))
                if fill_w > 0:
                    pygame.draw.rect(overlay, col, (r_bg.left, r_bg.top, fill_w, r_bg.h), border_radius=3)
            # Active Fighting Spirit Comeback gold badge!
            ct = st.comeback_timer.get(id(w), 0.0)
            if ct > 0.0:
                pulse = 0.7 + 0.3 * math.sin(now * 10.0)
                col_g = (255, int(210 * pulse), 52)
                UI.tag(overlay, px + int(112 * u), py + int(20 * u), f"FIGHTING SPIRIT {ct:.1f}s", col_g, int(11 * u), anchor="center")

    # 2. Readable Counter / Reversal Flash
    if st.counter_timer > 0.0:
        cr = pygame.Rect(W // 2 - int(146 * u), int(104 * u), int(292 * u), int(34 * u))
        UI.panel(overlay, cr, alpha=232, radius=int(8 * u), edge=(92, 232, 168), top_rule=(92, 232, 168))
        UI.text(overlay, cr.centerx, cr.centery, "[LT / SHIFT]  COUNTER!", int(16 * u), (112, 252, 188), "ExtraBold", anchor="center")

    # 3. Lock-Up Timing Bar removed (keep pure MASH tug-of-war in hud3d._lockup!)

    # 4. Heartbeat "2.99" Pin Kickout Timing Bar (when P1 is pinned & needle escape isn't already showing!)
    import sim_grapple as _SG_TAC
    pin = sim.match.active_pin_or_sub() if hasattr(sim, "match") else None
    p1 = next((w for w in getattr(sim, "wrestlers", ()) if getattr(w, "control", "") == "P1"), None)
    pin_vic = getattr(pin, "victim", getattr(pin, "defender", None)) if pin is not None else None
    if (
        pin is not None
        and pin.kind == "pin"
        and p1 is not None
        and pin_vic is p1
        and not getattr(_SG_TAC, "NEEDLE_ESCAPE", False)
    ):
        bw, bh = int(380 * u), int(30 * u)
        bx, by = W // 2 - bw // 2, H - int(118 * u)
        UI.panel(overlay, (bx - 10, by - 26, bw + 20, bh + 38), alpha=232, radius=10, edge=UI.GOLD, top_rule=UI.RED)
        UI.text(overlay, W // 2, by - 13, "PINFALL KICKOUT!  PRESS ATTACK ON GREEN / GOLD 2.99!",
                int(11 * u), UI.WHITE, "ExtraBold", anchor="center", shadow=False)
        pygame.draw.rect(overlay, (24, 28, 46), (bx, by, bw, bh), border_radius=6)
        # Green kickout zone
        gw = max(18, int(bw * st.pin_zone_half * 2.0))
        pygame.draw.rect(overlay, (54, 196, 114), (bx + (bw - gw) // 2, by + 2, gw, bh - 4), border_radius=4)
        # Razor-thin Gold 2.99 near-fall zone
        zw = max(10, int(bw * 0.076))
        pygame.draw.rect(overlay, (252, 212, 48), (bx + (bw - zw) // 2, by + 2, zw, bh - 4), border_radius=3)
        # Moving heartbeat needle
        nx = bx + int(st.pin_needle * bw)
        pygame.draw.rect(overlay, (255, 255, 255), (nx - 4, by - 3, 8, bh + 6), border_radius=2)
    elif pin is not None and pin.kind == "submission" and p1 is not None and getattr(pin, "victim", None) is p1:
        UI.tag(overlay, W // 2, H - int(72 * u), "HOLD STICK TOWARD NEAREST ROPE TO CRAWL FOR ROPE BREAK!",
               (48, 126, 212), int(12 * u), anchor="center")

    # 5. Tactical Callout Pop
    if st.callout_timer > 0.0 and st.callout_text:
        UI.text(overlay, W // 2, int(146 * u), st.callout_text, int(24 * u), st.callout_col, "ExtraBold", anchor="center")
