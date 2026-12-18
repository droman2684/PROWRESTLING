"""WRC18.2: Interactive Wrestling Dojo (3-minute guided 6-drill tutorial).

Runs live inside a real 3D singles training match with a cooperative sparring partner:
  1. Strike Combo      — land 3 strikes (Z / J or A)
  2. Lock-Up Win       — tie up (C / G or X) and win a throw
  3. Guard Reversal    — tap Guard (L-SHIFT / Q) as a strike or throw arrives
  4. Evade Dodge       — hold Guard + flick movement to sidestep dodge
  5. Crawling Cover    — initiate a cover beside a downed foe (C / G or X)
  6. Pin Kick-Out      — hit the green zone on the sweeping kick-out needle

TAB skips the current drill; ESC exits back to the Title Screen.
"""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class DojoDrill:
    id: str
    title: str
    prompt: str
    hint: str


DRILLS: tuple[DojoDrill, ...] = (
    DojoDrill("strike_combo",   "1. STRIKE COMBO",   "Land 3 strikes on your sparring partner",
              "PRESS Z / J (PAD A) UP CLOSE"),
    DojoDrill("lockup_win",     "2. LOCK-UP WIN",    "Tie up and win the lock-up to execute a throw",
              "PRESS C / G (PAD X) -> WIN LOCK-UP"),
    DojoDrill("guard_reversal", "3. GUARD REVERSAL", "Reverse an incoming strike or throw with Guard",
              "TAP L-SHIFT / Q ON INCOMING ATTACK"),
    DojoDrill("evade_dodge",    "4. EVADE DODGE",    "Sidestep an attack with Guard + Direction",
              "HOLD L-SHIFT / Q + FLICK MOVEMENT"),
    DojoDrill("crawling_cover", "5. CRAWLING COVER", "Cover your downed opponent to go for the pin",
              "KNOCK FOE DOWN -> PRESS C / G (PAD X)"),
    DojoDrill("pin_kickout",    "6. PIN KICK-OUT",   "Kick out using the sweeping pin needle!",
              "PRESS Z / J (PAD A) IN THE GREEN ZONE"),
)


class DojoSession:
    """Tracks the 6 live tutorial drills, stages partner behavior, and draws the Dojo HUD."""

    def __init__(self, sim=None) -> None:
        self.idx: int = 0
        self.completed: set[str] = set()
        self.finished: bool = False
        self.drill_t: float = 0.0
        self.banner_txt: str = "WELCOME TO THE WRESTLING DOJO!"
        self.banner_t: float = 2.0
        self._strike_base: int = 0
        self._rev_base: int = 0
        self._kickout_base: int = 0
        self._evade_prev: float = 0.0
        self._pin_staged: bool = False
        self._cover_staged: bool = False
        if sim is not None:
            self.bind(sim)

    @property
    def current(self) -> DojoDrill | None:
        return DRILLS[self.idx] if 0 <= self.idx < len(DRILLS) else None

    def bind(self, sim) -> None:
        tel = getattr(getattr(sim, "match", None), "telemetry", None)
        self._strike_base = int(getattr(tel, "strikes_landed", 0) or 0)
        self._rev_base = int(getattr(tel, "grapple_reversals", 0) or 0)
        self._kickout_base = int(getattr(tel, "pin_kickouts", 0) or 0)
        p1 = sim.wrestlers[0] if getattr(sim, "wrestlers", None) else None
        self._evade_prev = float(getattr(p1, "evade_invuln_until", 0.0)) if p1 is not None else 0.0
        self.drill_t = 0.0
        self._pin_staged = False
        self._cover_staged = False

    def _advance(self, sim, reason: str = "DRILL COMPLETE!") -> None:
        cur = self.current
        if cur is not None:
            self.completed.add(cur.id)
        self.idx += 1
        if self.idx >= len(DRILLS):
            self.finished = True
            self.banner_txt = "DOJO GRADUATE! ALL 6 DRILLS CLEARED!"
            self.banner_t = 999.0
        else:
            self.banner_txt = f"{reason}  NEXT: {DRILLS[self.idx].title}"
            self.banner_t = 2.4
            self.bind(sim)

    def skip_drill(self, sim) -> None:
        if not self.finished:
            self._advance(sim, reason="DRILL SKIPPED")

    def step(self, sim, dt: float, sfx=None) -> None:
        if sim is None or not getattr(sim, "wrestlers", None) or len(sim.wrestlers) < 2:
            return
        self.drill_t += float(dt)
        if self.banner_t > 0.0 and not self.finished:
            self.banner_t = max(0.0, self.banner_t - float(dt))

        p1, foe = sim.wrestlers[0], sim.wrestlers[1]
        # Keep both fighters healthy during drills 1-5 so the sparring session never accidentally ends
        if not self.finished:
            p1.damage = min(float(p1.damage), 45.0 if self.idx == 5 else 25.0)
            foe.damage = min(float(foe.damage), 62.0 if self.idx == 4 else 35.0)
            p1.stamina = max(float(p1.stamina), 60.0)
            foe.stamina = max(float(foe.stamina), 60.0)
            if getattr(sim.match, "is_victory", False):
                sim.match.is_victory = False
                sim.match.winner = None

        cur = self.current
        if cur is None:
            return

        tel = getattr(sim.match, "telemetry", None)
        ints = [it for it in getattr(sim.match, "interactions", ()) if not it.done]

        if cur.id == "strike_combo":
            landed = int(getattr(tel, "strikes_landed", 0) or 0) - self._strike_base
            if landed >= 3:
                self._advance(sim)
        elif cur.id == "lockup_win":
            for it in ints:
                if it.kind == "grapple" and getattr(it, "phase", "") == "throw" and getattr(it, "winner", None) is p1:
                    self._advance(sim)
                    return
        elif cur.id == "guard_reversal":
            # Sparring partner steps close and throws clean strikes so P1 can time a Guard Reversal
            dist = math.hypot(foe.x - p1.x, foe.y - p1.y)
            if dist <= 135.0 and str(foe.state) in ("idle", "walk") and not ints and self.drill_t > 0.8:
                foe.facing_angle = math.atan2(p1.y - foe.y, p1.x - foe.x)
                if int(self.drill_t * 2) % 3 == 0:
                    try:
                        foe.trigger_punch(sfx)
                    except Exception:
                        pass
            revs = int(getattr(tel, "grapple_reversals", 0) or 0) - self._rev_base
            tac = getattr(sim, "_tactics", None)
            t_revs = int(getattr(getattr(tac, "reversals", None), "total_reversals", 0) or 0)
            rev_in_it = any(
                it.kind == "grapple" and getattr(it, "proto_is_reversal", False) and getattr(it, "winner", None) is p1
                for it in ints
            )
            if revs >= 1 or t_revs >= 1 or rev_in_it:
                self._advance(sim)
        elif cur.id == "evade_dodge":
            ev_until = float(getattr(p1, "evade_invuln_until", 0.0))
            if ev_until > self._evade_prev + 0.01:
                self._advance(sim)
        elif cur.id == "crawling_cover":
            # After 2.5 s, stage a downed opponent right beside P1 so crawling/cover is easy to practice
            if not self._cover_staged and self.drill_t >= 2.5 and not ints:
                self._cover_staged = True
                foe.x = p1.x + 76.0
                foe.y = p1.y
                foe.damage = 62.0
                foe.start_state("down")
                foe.down_duration = 8.0
                p1.start_state("down")
                p1.down_duration = 6.0
            if any(it.kind == "pin" and getattr(it, "actor", None) is p1 for it in ints):
                self._advance(sim)
        elif cur.id == "pin_kickout":
            # Stage a live pin on P1 so P1 immediately practices the sweeping green-zone needle!
            if not self._pin_staged and self.drill_t >= 0.8 and not ints:
                self._pin_staged = True
                p1.damage = 42.0
                p1.start_state("down")
                p1.down_duration = 8.0
                foe.x = p1.x + 36.0
                foe.y = p1.y
                try:
                    from match_manager import Interaction
                    it_pin = Interaction("pin", sim.match.paired_anims, sim.match.grapple_mode, rng=sim.match.rng)
                    it_pin.actor = foe
                    it_pin.victim = p1
                    it_pin.anchor_x, it_pin.anchor_y = p1.x, p1.y
                    it_pin.setup_timed_escape(p1, is_sub=False)
                    sim.match.interactions.append(it_pin)
                except Exception:
                    pass
            ko = int(getattr(tel, "pin_kickouts", 0) or 0) - self._kickout_base
            if ko >= 1:
                self._advance(sim, reason="CLEAN KICK-OUT!")

    def draw(self, surf, t: float) -> None:
        import pygame
        from render3d import studio_ui as UI

        u = UI.scale(surf)
        W, H = surf.get_size()
        pw, ph = int(560 * u), int(112 * u)
        rect = pygame.Rect((W - pw) // 2, int(74 * u), pw, ph)
        edge = UI.GREEN if self.finished else UI.GOLD
        UI.panel(surf, rect, alpha=224, radius=int(8 * u), edge=edge, top_rule=edge)

        hdr = "WRESTLING DOJO  •  COMPLETE!" if self.finished else f"WRESTLING DOJO  •  DRILL {self.idx + 1} / {len(DRILLS)}"
        UI.text(surf, rect.left + int(16 * u), rect.top + int(12 * u), hdr, int(12 * u), edge, "ExtraBold")
        UI.text(surf, rect.right - int(16 * u), rect.top + int(12 * u),
                "ESC: EXIT" if self.finished else "TAB: SKIP  •  ESC: EXIT",
                int(10 * u), UI.MUTED, "Bold", anchor="topright", shadow=False)

        cur = self.current
        if self.finished or cur is None:
            UI.text(surf, rect.centerx, rect.top + int(44 * u), "DOJO GRADUATE! ALL 6 DRILLS CLEARED",
                    int(18 * u), UI.GREEN, "ExtraBold", anchor="center")
            UI.text(surf, rect.centerx, rect.top + int(68 * u), "PRESS ESC OR PAUSE TO RETURN TO THE TITLE MENU",
                    int(12 * u), UI.WHITE, "Bold", anchor="center", shadow=False)
        else:
            UI.text(surf, rect.left + int(16 * u), rect.top + int(34 * u), cur.title, int(16 * u), UI.WHITE, "ExtraBold")
            UI.text(surf, rect.right - int(16 * u), rect.top + int(36 * u), cur.hint, int(11 * u), UI.GOLD,
                    "ExtraBold", anchor="topright", shadow=False)
            UI.text(surf, rect.left + int(16 * u), rect.top + int(58 * u), cur.prompt, int(12 * u), UI.INK,
                    "SemiBold", shadow=False)

        # Compact 6-pill progress strip across bottom of the Dojo card
        gap = int(6 * u)
        pill_w = (rect.w - int(32 * u) - gap * (len(DRILLS) - 1)) // len(DRILLS)
        py = rect.bottom - int(26 * u)
        for i, d in enumerate(DRILLS):
            pr = pygame.Rect(rect.left + int(16 * u) + i * (pill_w + gap), py, pill_w, int(18 * u))
            done = d.id in self.completed
            active = (not self.finished and i == self.idx)
            bg = (28, 128, 72) if done else ((196, 146, 26) if active else (32, 36, 48))
            pygame.draw.rect(surf, bg, pr, border_radius=int(4 * u))
            lbl = f"{'OK' if done else i + 1}"
            UI.text(surf, pr.centerx, pr.centery, lbl, int(10 * u),
                    (12, 14, 18) if (done or active) else UI.MUTED, "ExtraBold", anchor="center", shadow=False)
