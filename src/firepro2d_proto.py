"""Pure 2D Fire Pro-Style Wrestling Prototype (Hogan vs. Vader).

Uses HD 2D arcade sprites baked directly from the game's existing live 3D legends
(`build/sprites2d_proto/<id>/`) with classic Fire Pro Wrestling gameplay:
  - Auto collar-and-elbow lock-up with timed 3-tier grapple escalation (Light A / Med B / Heavy X)
  - Early heavy moves get REVERSED (classic Fire Pro pacing)
  - Crisp 2D strikes, rope running, Irish whips, hit-stop, screen shake, and 3-count pins
  - Full Keyboard + Gamepad support + existing WrestleFest SFX bank

Run:
    python src/firepro2d_proto.py
"""
from __future__ import annotations

import json
import math
import random
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import pygame
from sfx import SoundBank

SPRITE_ROOT = ROOT / "build" / "sprites2d_proto"
WIN_W, WIN_H = 1280, 720

# Classic Fire Pro elevated 2D ring bounds (mat playfield)
RING_L, RING_R = 230.0, 1050.0
RING_T, RING_B = 235.0, 565.0
RING_CX, RING_CY = (RING_L + RING_R) * 0.5, (RING_T + RING_B) * 0.5

# Fire Pro 3-tier grapple move tables
MOVES = {
    "hogan": {
        "light":  [("ARM DRAG", 7.0), ("HIP TOSS", 8.0), ("HEADLOCK TAKEOVER", 7.5)],
        "medium": [("BODY SLAM", 13.0), ("VERTICAL SUPLEX", 14.0), ("BACKBREAKER", 13.5)],
        "heavy":  [("ATOMIC LEG DROP!!", 24.0), ("SCOOP POWERSLAM!", 19.0)],
    },
    "vader": {
        "light":  [("CLUBBING FOREARM", 8.0), ("SHOULDER THROW", 8.5), ("HEADBUTT", 8.0)],
        "medium": [("BELLY-TO-BELLY", 14.5), ("CHOKESLAM", 15.0), ("SHORT-ARM LARIAT", 14.0)],
        "heavy":  [("VADER BOMB!!", 25.0), ("RELEASE POWERBOMB!!", 22.0)],
    },
}


class SpriteBank2D:
    """Loads pre-rendered Fire Pro 2D PNG sprite sheets and caches left-flipped mirrors."""

    def __init__(self, legend_id: str) -> None:
        self.legend_id = legend_id
        d = SPRITE_ROOT / legend_id
        meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        self.clips_r: Dict[str, List[Tuple[pygame.Surface, float, float]]] = {}
        self.clips_l: Dict[str, List[Tuple[pygame.Surface, float, float]]] = {}
        for clip_name, frames in meta["clips"].items():
            fr_r, fr_l = [], []
            for f in frames:
                surf = pygame.image.load(str(d / f["file"])).convert_alpha()
                ax, ay = float(f["ax"]), float(f["ay"])
                w = surf.get_width()
                fr_r.append((surf, ax, ay))
                fr_l.append((pygame.transform.flip(surf, True, False), float(w) - ax, ay))
            self.clips_r[clip_name] = fr_r
            self.clips_l[clip_name] = fr_l

    def get_frame(self, clip: str, phase: float, facing: int) -> Tuple[pygame.Surface, float, float]:
        bank = self.clips_r if facing >= 0 else self.clips_l
        frames = bank.get(clip) or bank["idle"]
        idx = int(max(0.0, min(0.9999, phase)) * len(frames))
        return frames[idx]


@dataclass
class Fighter2D:
    legend_id: str
    name: str
    control: str  # "P1" or "CPU"
    sprites: SpriteBank2D
    x: float
    y: float
    facing: int = 1  # +1 right, -1 left
    vx: float = 0.0
    vy: float = 0.0
    z: float = 0.0
    vz: float = 0.0
    hp: float = 100.0
    spirit: float = 40.0
    state: str = "idle"
    state_t: float = 0.0
    state_dur: float = 0.5
    anim_t: float = 0.0
    run_dir: int = 1
    hit_applied: bool = False
    whipped: bool = False
    lockup_cd: float = 0.0
    ai_cd: float = 0.45
    flash_t: float = 0.0

    @property
    def damage(self) -> float:
        return max(0.0, 100.0 - self.hp)

    def set_state(self, st: str, dur: float = 0.5) -> None:
        self.state = st
        self.state_t = 0.0
        self.state_dur = max(0.05, dur)
        self.hit_applied = False

    def clip_and_phase(self) -> Tuple[str, float]:
        st = self.state
        if st == "idle":
            return "idle", (self.anim_t * 1.6) % 1.0
        if st == "walk":
            return "walk", (self.anim_t * 2.4) % 1.0
        if st == "run":
            return "run", (self.anim_t * 3.8) % 1.0
        if st in ("punch", "kick", "lariat", "slam", "hit", "getup", "taunt"):
            return st, min(0.999, self.state_t / self.state_dur)
        if st == "grapple_tie":
            return "grapple_tie", (self.state_t * 2.4) % 1.0
        if st in ("grapple_atk", "grapple_vic"):
            u = min(0.999, self.state_t / self.state_dur)
            return ("grapple_lift" if u < 0.52 else "slam") if st == "grapple_atk" else ("hit" if u < 0.7 else "down"), u
        if st == "down":
            return "down", min(0.999, self.state_t / 0.4)
        if st == "pin_atk":
            return "pin", (self.state_t * 1.5) % 1.0
        if st == "pin_vic":
            return "down", 0.85
        return "idle", 0.0


@dataclass
class Callout:
    text: str
    x: float
    y: float
    color: Tuple[int, int, int]
    t: float = 0.0
    dur: float = 1.25


class FirePro2DMatch:
    def __init__(self, headless: bool = False) -> None:
        self.rng = random.Random(42)
        class _QuietSFX:
            def play(self, *a, **k): pass
        self.sfx = _QuietSFX() if headless else SoundBank()
        self.p1 = Fighter2D("hogan", "HULK HOGAN", "P1", SpriteBank2D("hogan"), RING_CX - 135.0, RING_CY, facing=1)
        self.p2 = Fighter2D("vader", "BIG VAN VADER", "CPU", SpriteBank2D("vader"), RING_CX + 135.0, RING_CY, facing=-1)
        self.elapsed = 0.0
        self.hitstop = 0.0
        self.shake_t = 0.0
        self.shake_mag = 0.0
        self.rope_bounce = {"left": 0.0, "right": 0.0}
        self.callouts: List[Callout] = []
        self.flashes: List[Tuple[int, int, float]] = []

        # Fire Pro timed lock-up state
        self.lockup_active = False
        self.lockup_t = 0.0
        self.lockup_input_p1: Optional[Tuple[str, float]] = None
        self.lockup_input_p2: Optional[Tuple[str, float]] = None
        self.lockup_peak = 0.30  # ideal Fire Pro beat!

        # Pin state
        self.pin_active = False
        self.pin_actor: Optional[Fighter2D] = None
        self.pin_victim: Optional[Fighter2D] = None
        self.pin_t = 0.0
        self.pin_count = 0
        self.winner: Optional[Fighter2D] = None

        self.sfx.play("bell")
        self._say("FIGHT!!  FIRE PRO 2D", RING_CX, RING_T - 20, (255, 224, 92), 1.4)

    def _say(self, txt: str, x: float, y: float, col=(255, 255, 255), dur: float = 1.15) -> None:
        self.callouts.append(Callout(txt, x, y, col, 0.0, dur))

    def _shake(self, dur: float, mag: float) -> None:
        self.shake_t = max(self.shake_t, dur)
        self.shake_mag = max(self.shake_mag, mag)

    def _start_lockup(self) -> None:
        self.lockup_active = True
        self.lockup_t = 0.0
        self.lockup_input_p1 = None
        self.lockup_input_p2 = None
        mx = (self.p1.x + self.p2.x) * 0.5
        my = (self.p1.y + self.p2.y) * 0.5
        self.p1.x, self.p1.y, self.p1.facing = mx - 28.0, my, 1
        self.p2.x, self.p2.y, self.p2.facing = mx + 28.0, my, -1
        self.p1.set_state("grapple_tie", 1.2)
        self.p2.set_state("grapple_tie", 1.2)
        self.sfx.play("lockup", x=mx)

    def _resolve_lockup(self) -> None:
        self.lockup_active = False
        p1_in = self.lockup_input_p1
        p2_in = self.lockup_input_p2

        # Score timing closeness to the Fire Pro clash beat (0.30s)
        def _score(inp, f: Fighter2D) -> float:
            if inp is None:
                return -99.0
            _btn, t_press = inp
            err = abs(t_press - self.lockup_peak)
            return max(0.0, 1.0 - err / 0.28) + (f.spirit / 250.0)

        s1 = _score(p1_in, self.p1)
        s2 = _score(p2_in, self.p2)
        if s1 >= s2 and p1_in is not None:
            atk, vic, btn = self.p1, self.p2, p1_in[0]
        elif p2_in is not None:
            atk, vic, btn = self.p2, self.p1, p2_in[0]
        else:
            # Break cleanly if neither pressed
            self.p1.set_state("idle")
            self.p2.set_state("idle")
            self.p1.x -= 26.0
            self.p2.x += 26.0
            self.p1.lockup_cd = self.p2.lockup_cd = 0.55
            return

        # Irish Whip on Y
        if btn == "Y":
            vic.whipped = True
            vic.run_dir = 1 if atk.x < vic.x else -1
            vic.facing = vic.run_dir
            vic.set_state("run", 2.2)
            atk.set_state("idle")
            atk.lockup_cd = vic.lockup_cd = 0.65
            self.sfx.play("whiff", x=atk.x)
            self._say("IRISH WHIP!", (atk.x + vic.x) * 0.5, atk.y - 135, (120, 205, 255))
            return

        # Classic Fire Pro 3-tier reversal check!
        tier = "light" if btn == "A" else ("medium" if btn == "B" else "heavy")
        min_dmg = 0.0 if tier == "light" else (22.0 if tier == "medium" else 50.0)
        rev_prob = 0.08 if vic.damage >= min_dmg else (0.58 if tier == "medium" else 0.78)
        if self.rng.random() < rev_prob:
            # REVERSED! Defender turns the tables with a crisp counter slam!
            atk, vic = vic, atk
            tier = "light"
            self._say("REVERSED!!", atk.x, atk.y - 155, (255, 96, 86), 1.35)
            self.sfx.play("parry", x=atk.x)

        move_name, dmg = self.rng.choice(MOVES[atk.legend_id][tier])
        dur = 0.56 if tier == "light" else (0.72 if tier == "medium" else 0.92)
        atk.set_state("grapple_atk", dur)
        vic.set_state("grapple_vic", dur)
        atk._pending_move = (move_name, dmg, tier, vic)
        atk.lockup_cd = vic.lockup_cd = 0.80

    def trigger_button(self, f: Fighter2D, opp: Fighter2D, btn: str) -> None:
        if self.winner is not None:
            return
        if self.pin_active:
            if f is self.pin_victim and btn in ("A", "B", "X"):
                # Kick-out mash bonus
                self.pin_t -= 0.085 * (1.0 - f.damage / 135.0)
            return
        if self.lockup_active:
            if f is self.p1 and self.lockup_input_p1 is None:
                self.lockup_input_p1 = (btn, self.lockup_t)
            elif f is self.p2 and self.lockup_input_p2 is None:
                self.lockup_input_p2 = (btn, self.lockup_t)
            return

        dist = math.hypot(opp.x - f.x, (opp.y - f.y) * 1.45)
        if f.state == "run" and btn in ("A", "B"):
            f.set_state("lariat" if btn == "A" else "kick", 0.44)
            f.vx = f.facing * 260.0
            self.sfx.play("whiff", x=f.x)
            return

        if f.state not in ("idle", "walk"):
            return

        if opp.state == "down" and dist < 110.0:
            if btn == "X":
                # Start Pinfall!
                self.pin_active = True
                self.pin_actor = f
                self.pin_victim = opp
                self.pin_t = 0.0
                self.pin_count = 0
                f.x, f.y = opp.x - f.facing * 14.0, opp.y + 4.0
                f.set_state("pin_atk", 5.0)
                opp.set_state("pin_vic", 5.0)
                self._say("COVER!!", opp.x, opp.y - 125, (255, 224, 92))
                return
            if btn in ("A", "B"):
                f.facing = 1 if opp.x >= f.x else -1
                f.set_state("kick", 0.36)
                self.sfx.play("whiff", x=f.x)
                return

        if btn == "A":
            f.facing = 1 if opp.x >= f.x else -1
            f.set_state("punch", 0.30)
            self.sfx.play("whiff", x=f.x)
        elif btn == "B":
            f.facing = 1 if opp.x >= f.x else -1
            f.set_state("kick", 0.42)
            self.sfx.play("whiff", x=f.x)
        elif btn == "X":
            if dist < 105.0 and opp.state in ("idle", "walk", "hit"):
                self._start_lockup()
            else:
                f.facing = 1 if opp.x >= f.x else -1
                f.set_state("punch", 0.32)
        elif btn == "Y":
            f.run_dir = f.facing
            f.whipped = False
            f.set_state("run", 1.8)
        elif btn == "T":
            f.set_state("taunt", 0.72)
            f.spirit = min(100.0, f.spirit + 16.0)
            self.sfx.play("crowd_pop", x=f.x)
            self._say("SPIRIT UP!", f.x, f.y - 145, (255, 224, 92), 0.9)

    def _update_cpu(self, dt: float) -> Tuple[float, float]:
        ai, opp = self.p2, self.p1
        if self.winner is not None:
            return 0.0, 0.0
        if self.lockup_active:
            if self.lockup_input_p2 is None and self.lockup_t >= self.rng.uniform(0.22, 0.39):
                # Classic Fire Pro AI escalation!
                if opp.damage < 25.0:
                    b = "A" if self.rng.random() < 0.78 else "B"
                elif opp.damage < 55.0:
                    b = "B" if self.rng.random() < 0.65 else ("Y" if self.rng.random() < 0.35 else "A")
                else:
                    b = "X" if self.rng.random() < 0.62 else "B"
                self.trigger_button(ai, opp, b)
            return 0.0, 0.0
        if self.pin_active:
            if ai is self.pin_victim and self.rng.random() < (0.28 * (1.0 - ai.damage / 115.0)):
                self.trigger_button(ai, opp, "A")
            return 0.0, 0.0

        ai.ai_cd -= dt
        dx, dy = opp.x - ai.x, opp.y - ai.y
        dist = math.hypot(dx, dy * 1.4)
        if ai.state == "run" and dist < 115.0:
            self.trigger_button(ai, opp, "A")
            return 0.0, 0.0
        if ai.state not in ("idle", "walk"):
            return 0.0, 0.0
        if opp.state == "down" and dist < 105.0 and ai.ai_cd <= 0.0:
            ai.ai_cd = 0.65
            self.trigger_button(ai, opp, "X" if opp.damage >= 62.0 else "B")
            return 0.0, 0.0
        if dist < 96.0 and ai.ai_cd <= 0.0:
            ai.ai_cd = self.rng.uniform(0.55, 1.05)
            r = self.rng.random()
            if r < 0.42:
                self.trigger_button(ai, opp, "X")
            elif r < 0.72:
                self.trigger_button(ai, opp, "A")
            else:
                self.trigger_button(ai, opp, "B")
            return 0.0, 0.0
        # Walk steadily toward opponent
        mx = 1.0 if dx > 28.0 else (-1.0 if dx < -28.0 else 0.0)
        my = 1.0 if dy > 16.0 else (-1.0 if dy < -16.0 else 0.0)
        return mx, my

    def step(self, dt: float, p1_move: Tuple[float, float]) -> None:
        self.elapsed += dt
        if self.shake_t > 0.0:
            self.shake_t = max(0.0, self.shake_t - dt)
        for side in ("left", "right"):
            self.rope_bounce[side] = max(0.0, self.rope_bounce[side] - dt * 3.8)
        for c in list(self.callouts):
            c.t += dt
            c.y -= 28.0 * dt
            if c.t >= c.dur:
                self.callouts.remove(c)
        if self.rng.random() < 0.14:
            self.flashes.append((self.rng.randint(40, WIN_W - 40), self.rng.randint(35, 195), 0.14))
        self.flashes = [(x, y, t - dt) for (x, y, t) in self.flashes if t - dt > 0.0]

        if self.hitstop > 0.0:
            self.hitstop = max(0.0, self.hitstop - dt)
            return

        cpu_move = self._update_cpu(dt)

        # Update timed lock-up
        if self.lockup_active:
            self.lockup_t += dt
            self.p1.state_t += dt
            self.p2.state_t += dt
            if self.lockup_t >= 0.52 or (self.lockup_input_p1 is not None and self.lockup_input_p2 is not None and self.lockup_t >= 0.24):
                self._resolve_lockup()
            return

        # Update pinfall
        if self.pin_active and self.pin_actor and self.pin_victim:
            self.pin_t += dt
            self.pin_actor.state_t += dt
            self.pin_victim.state_t += dt
            new_cnt = int(self.pin_t / 1.05)
            if new_cnt > self.pin_count and new_cnt <= 3:
                self.pin_count = new_cnt
                self.sfx.play("ref_count", x=self.pin_victim.x)
                self._say(f"{new_cnt}!!", self.pin_victim.x, self.pin_victim.y - 140, (255, 224, 92), 0.95)
                if new_cnt == 3:
                    self.winner = self.pin_actor
                    self.pin_active = False
                    self.pin_actor.set_state("taunt", 4.0)
                    self.sfx.play("bell")
                    self.sfx.play("crowd_pop")
                    self._say(f"{self.winner.name} WINS!!", RING_CX, RING_T + 20, (255, 224, 92), 4.0)
                    return
            # Kick-out check if victim pushed timer back or still fresh
            if self.pin_t < -0.15 or (self.pin_count >= 1 and self.pin_victim.damage < 45.0 and self.pin_t > 1.35):
                self.pin_active = False
                self.pin_victim.set_state("getup", 0.55)
                self.pin_actor.set_state("idle")
                self.pin_actor.x -= self.pin_actor.facing * 42.0
                self.sfx.play("kickout", x=self.pin_victim.x)
                self._say("KICK OUT!!", self.pin_victim.x, self.pin_victim.y - 135, (110, 235, 145), 1.1)
            return

        # Step both fighters
        for f, opp, mv in ((self.p1, self.p2, p1_move), (self.p2, self.p1, cpu_move)):
            f.anim_t += dt
            f.state_t += dt
            f.lockup_cd = max(0.0, f.lockup_cd - dt)
            f.flash_t = max(0.0, f.flash_t - dt)
            if f.z > 0.0 or f.vz != 0.0:
                f.z += f.vz * dt
                f.vz -= 980.0 * dt
                if f.z <= 0.0:
                    f.z = f.vz = 0.0

            if f.state in ("idle", "walk"):
                mx, my = mv
                if abs(mx) > 0.1 or abs(my) > 0.1:
                    f.state = "walk"
                    f.x += mx * 215.0 * dt
                    f.y += my * 135.0 * dt
                    if mx > 0.1:
                        f.facing = 1
                    elif mx < -0.1:
                        f.facing = -1
                else:
                    f.state = "idle"
                    f.facing = 1 if opp.x >= f.x else -1

                # Classic Fire Pro auto-lockup on chest-to-chest collision!
                if (
                    self.winner is None
                    and f.lockup_cd <= 0.0 and opp.lockup_cd <= 0.0
                    and opp.state in ("idle", "walk")
                    and abs(f.x - opp.x) < 56.0 and abs(f.y - opp.y) < 28.0
                ):
                    self._start_lockup()
                    return

            elif f.state == "run":
                spd = 430.0
                f.x += f.run_dir * spd * dt
                f.facing = f.run_dir
                if f.x <= RING_L + 22.0:
                    f.x = RING_L + 22.0
                    f.run_dir = 1
                    f.facing = 1
                    self.rope_bounce["left"] = 1.0
                    self.sfx.play("rope", x=RING_L)
                    if f.whipped:
                        f.whipped = False
                elif f.x >= RING_R - 22.0:
                    f.x = RING_R - 22.0
                    f.run_dir = -1
                    f.facing = -1
                    self.rope_bounce["right"] = 1.0
                    self.sfx.play("rope", x=RING_R)
                    if f.whipped:
                        f.whipped = False
                if f.state_t >= f.state_dur:
                    f.set_state("idle")

            elif f.state in ("punch", "kick", "lariat"):
                f.x += f.vx * dt
                f.vx *= max(0.0, 1.0 - 7.0 * dt)
                if not f.hit_applied and f.state_t >= f.state_dur * 0.42:
                    f.hit_applied = True
                    reach = 118.0 if f.state != "punch" else 96.0
                    if abs(opp.x - f.x) <= reach and abs(opp.y - f.y) <= 44.0 and (opp.x - f.x) * f.facing >= -18.0:
                        dmg = 5.0 if f.state == "punch" else (9.5 if f.state == "kick" else 13.0)
                        opp.hp = max(0.0, opp.hp - dmg)
                        f.spirit = min(100.0, f.spirit + 6.0)
                        opp.flash_t = 0.14
                        if f.state in ("kick", "lariat") and (opp.damage >= 35.0 or f.state == "lariat"):
                            opp.set_state("down", 1.55 + opp.damage * 0.015)
                            opp.vx = f.facing * 240.0
                            opp.vz = 220.0
                            self.sfx.play("slam" if f.state == "lariat" else "kick", x=opp.x)
                            self.hitstop = 0.075
                            self._shake(0.18, 8.0)
                            self._say("LARIAT!!" if f.state == "lariat" else "BIG BOOT!!", opp.x, opp.y - 140, (255, 224, 92))
                        else:
                            opp.set_state("hit", 0.30)
                            opp.vx = f.facing * 120.0
                            self.sfx.play("punch_2" if f.state == "punch" else "kick", x=opp.x)
                            self.hitstop = 0.045
                            self._shake(0.09, 4.0)
                if f.state_t >= f.state_dur:
                    f.vx = 0.0
                    f.set_state("idle")

            elif f.state == "grapple_atk":
                pend = getattr(f, "_pending_move", None)
                if pend is not None and not f.hit_applied and f.state_t >= f.state_dur * 0.65:
                    f.hit_applied = True
                    m_name, dmg, tier, vic = pend
                    vic.hp = max(0.0, vic.hp - dmg)
                    f.spirit = min(100.0, f.spirit + (14.0 if tier == "heavy" else 8.0))
                    vic.flash_t = 0.22
                    vic.set_state("down", (1.6 if tier == "light" else 2.4) + vic.damage * 0.02)
                    vic.x = max(RING_L + 34.0, min(RING_R - 34.0, f.x + f.facing * 52.0))
                    self.sfx.play("slam_heavy" if tier == "heavy" else "slam", x=vic.x)
                    if tier == "heavy":
                        self.sfx.play("crowd_pop")
                    self.hitstop = 0.095 if tier == "heavy" else 0.06
                    self._shake(0.24 if tier == "heavy" else 0.14, 11.0 if tier == "heavy" else 6.0)
                    col = (255, 214, 72) if tier == "heavy" else (255, 255, 255)
                    self._say(m_name, vic.x, vic.y - 150, col, 1.45)
                if f.state_t >= f.state_dur:
                    f._pending_move = None
                    f.set_state("idle")

            elif f.state == "hit":
                f.x += f.vx * dt
                f.vx *= max(0.0, 1.0 - 8.0 * dt)
                if f.state_t >= f.state_dur:
                    f.vx = 0.0
                    f.set_state("idle")

            elif f.state == "down":
                f.x += f.vx * dt
                f.vx *= max(0.0, 1.0 - 6.0 * dt)
                if f.state_t >= f.state_dur and self.winner is None:
                    f.vx = 0.0
                    f.set_state("getup", 0.52)

            elif f.state in ("getup", "taunt"):
                if f.state_t >= f.state_dur and self.winner is None:
                    f.set_state("idle")

            f.x = max(RING_L + 22.0, min(RING_R - 22.0, f.x))
            f.y = max(RING_T + 14.0, min(RING_B - 14.0, f.y))

    def draw(self, surf: pygame.Surface, font_sm, font_md, font_lg) -> None:
        ox = int(self.rng.uniform(-self.shake_mag, self.shake_mag)) if self.shake_t > 0.0 else 0
        oy = int(self.rng.uniform(-self.shake_mag, self.shake_mag)) if self.shake_t > 0.0 else 0

        # 1. Dark arena & crowd tiers
        surf.fill((12, 16, 28))
        pygame.draw.rect(surf, (18, 24, 42), (0, 0, WIN_W, 210))
        for row_y in range(60, 200, 26):
            pygame.draw.line(surf, (28, 36, 62), (0, row_y), (WIN_W, row_y), 2)
        for fx, fy, _ft in self.flashes:
            pygame.draw.circle(surf, (255, 250, 225), (fx, fy), 5)
            pygame.draw.circle(surf, (255, 255, 255), (fx, fy), 2)

        # 2. Classic Fire Pro 2D elevated ring apron + mat
        mat = pygame.Rect(int(RING_L) + ox, int(RING_T) + oy, int(RING_R - RING_L), int(RING_B - RING_T))
        apron = pygame.Rect(mat.left - 18, mat.bottom, mat.w + 36, 54)
        pygame.draw.rect(surf, (26, 48, 108), apron, border_radius=4)
        pygame.draw.rect(surf, (212, 174, 62), (apron.left, apron.top, apron.w, 6))
        pygame.draw.rect(surf, (12, 18, 36), apron, 3, border_radius=4)
        ap_lbl = font_sm.render("EMPIRE SPORTS PRO WRESTLING  •  FIRE PRO 2D PROTOTYPE", True, (226, 232, 246))
        surf.blit(ap_lbl, ap_lbl.get_rect(center=apron.center))

        # Canvas mat
        pygame.draw.rect(surf, (214, 222, 234), mat)
        pygame.draw.rect(surf, (182, 194, 214), mat, 6)
        pygame.draw.ellipse(surf, (194, 204, 220), (mat.centerx - 95, mat.centery - 46, 190, 92), 4)
        # Subtle canvas plank lines
        for sy in range(mat.top + 48, mat.bottom, 54):
            pygame.draw.line(surf, (202, 210, 224), (mat.left + 8, sy), (mat.right - 8, sy), 1)

        # Back ropes & corner posts
        post_col = (44, 52, 74)
        for px, py in ((mat.left, mat.top), (mat.right, mat.top)):
            pygame.draw.rect(surf, post_col, (px - 7, py - 92, 14, 96), border_radius=3)
            pygame.draw.rect(surf, (210, 48, 48) if px == mat.left else (46, 106, 214), (px - 10, py - 74, 20, 42), border_radius=4)
        for rz, col in ((26, (210, 46, 52)), (52, (238, 242, 248)), (78, (46, 104, 214))):
            pygame.draw.line(surf, col, (mat.left, mat.top - rz), (mat.right, mat.top - rz), 4)
            # Side ropes with bounce bow
            bl = int(math.sin(self.rope_bounce["left"] * math.pi) * -22.0)
            br = int(math.sin(self.rope_bounce["right"] * math.pi) * 22.0)
            pygame.draw.lines(surf, col, False, [(mat.left, mat.top - rz), (mat.left + bl, mat.centery - rz), (mat.left, mat.bottom - rz)], 4)
            pygame.draw.lines(surf, col, False, [(mat.right, mat.top - rz), (mat.right + br, mat.centery - rz), (mat.right, mat.bottom - rz)], 4)

        # 3. Depth-sorted 2D fighters + crisp drop shadows
        for f in sorted((self.p1, self.p2), key=lambda w: w.y):
            fx, fy = int(f.x) + ox, int(f.y) + oy
            # Grounded shadow
            sh = pygame.Surface((96, 30), pygame.SRCALPHA)
            pygame.draw.ellipse(sh, (10, 14, 26, 118), (0, 0, 96, 30))
            surf.blit(sh, (fx - 48, fy - 14))
            clip, ph = f.clip_and_phase()
            img, ax, ay = f.sprites.get_frame(clip, ph, f.facing)
            if f.flash_t > 0.0:
                img = img.copy()
                img.fill((255, 240, 220, 0), special_flags=pygame.BLEND_RGBA_ADD)
            surf.blit(img, (int(fx - ax), int(fy - ay - f.z * 0.55)))

        # 4. Front corner posts & translucent foreground ropes
        for px, py in ((mat.left, mat.bottom), (mat.right, mat.bottom)):
            pygame.draw.rect(surf, post_col, (px - 7, py - 92, 14, 96), border_radius=3)
            pygame.draw.rect(surf, (210, 48, 48) if px == mat.left else (46, 106, 214), (px - 10, py - 74, 20, 42), border_radius=4)
        for rz, col in ((26, (210, 46, 52)), (52, (238, 242, 248)), (78, (46, 104, 214))):
            rsurf = pygame.Surface((mat.w, 6), pygame.SRCALPHA)
            pygame.draw.line(rsurf, (*col, 165), (0, 3), (mat.w, 3), 4)
            surf.blit(rsurf, (mat.left, mat.bottom - rz - 3))

        # 5. Fire Pro Lock-up timing pulse indicator
        if self.lockup_active:
            mx = int((self.p1.x + self.p2.x) * 0.5) + ox
            my = int((self.p1.y + self.p2.y) * 0.5 - 115) + oy
            in_beat = abs(self.lockup_t - self.lockup_peak) <= 0.11
            r_col = (255, 224, 76) if in_beat else (120, 185, 255)
            rad = max(10, int(44 - abs(self.lockup_t - self.lockup_peak) * 95))
            pygame.draw.circle(surf, r_col, (mx, my), rad, 4)
            lbl = font_sm.render("NOW! [A] LIGHT  [B] MED  [X] HEAVY  [Y] WHIP" if in_beat else "LOCK-UP... TIME YOUR MOVE!", True, r_col)
            surf.blit(lbl, lbl.get_rect(center=(mx, my - 38)))

        # 6. Floating callouts
        for c in self.callouts:
            sh_t = font_md.render(c.text, True, (10, 12, 20))
            fg_t = font_md.render(c.text, True, c.color)
            surf.blit(sh_t, sh_t.get_rect(center=(int(c.x) + 2, int(c.y) + 2)))
            surf.blit(fg_t, fg_t.get_rect(center=(int(c.x), int(c.y))))

        # 7. Crisp Fire Pro Broadcast HUD
        for idx, (f, x0, col) in enumerate(((self.p1, 28, (54, 138, 245)), (self.p2, WIN_W - 388, (226, 62, 62)))):
            panel = pygame.Rect(x0, 18, 360, 74)
            pygame.draw.rect(surf, (14, 20, 38), panel, border_radius=8)
            pygame.draw.rect(surf, col, panel, 2, border_radius=8)
            nm = font_md.render(f"{f.name}  ({'P1' if idx == 0 else 'CPU'})", True, (245, 248, 255))
            surf.blit(nm, (panel.left + 12, panel.top + 8))
            # HP Bar
            hp_r = pygame.Rect(panel.left + 12, panel.top + 38, 336, 14)
            pygame.draw.rect(surf, (32, 38, 56), hp_r, border_radius=4)
            hp_w = int(hp_r.w * max(0.0, min(1.0, f.hp / 100.0)))
            hp_col = (72, 212, 112) if f.hp > 50 else ((242, 194, 56) if f.hp > 25 else (232, 64, 64))
            if hp_w > 0:
                pygame.draw.rect(surf, hp_col, (hp_r.left, hp_r.top, hp_w, hp_r.h), border_radius=4)
            # Spirit Bar
            sp_r = pygame.Rect(panel.left + 12, panel.top + 56, 336, 8)
            pygame.draw.rect(surf, (24, 30, 48), sp_r, border_radius=3)
            pygame.draw.rect(surf, (255, 210, 68), (sp_r.left, sp_r.top, int(sp_r.w * f.spirit / 100.0), sp_r.h), border_radius=3)

        # Match clock
        mins, secs = int(self.elapsed) // 60, int(self.elapsed) % 60
        clk = font_lg.render(f"{mins:02d}:{secs:02d}", True, (255, 224, 92))
        surf.blit(clk, clk.get_rect(midtop=(WIN_W // 2, 24)))

        # Bottom controls bar
        bar = pygame.Rect(0, WIN_H - 34, WIN_W, 34)
        pygame.draw.rect(surf, (10, 14, 26), bar)
        hint = font_sm.render(
            "MOVE: WASD / Arrows / Stick   |   [J/Z/A] Light   [K/X/B] Heavy   [L/C/X] Grapple / Pin   [I/V/Y] Run / Whip   [T] Taunt   [R] Rematch   [ESC] Quit",
            True, (186, 198, 222),
        )
        surf.blit(hint, hint.get_rect(center=bar.center))


def run(screenshot_path: Optional[str] = None) -> None:
    pygame.init()
    if screenshot_path:
        screen = pygame.display.set_mode((WIN_W, WIN_H), pygame.HIDDEN)
    else:
        screen = pygame.display.set_mode((WIN_W, WIN_H))
        pygame.display.set_caption("Empire Sports Pro Wrestling — Pure 2D Fire Pro Prototype (Hogan vs. Vader)")
    pygame.joystick.init()
    joys = [pygame.joystick.Joystick(i) for i in range(pygame.joystick.get_count())]

    font_sm = pygame.font.SysFont("segoeui", 14, bold=True)
    font_md = pygame.font.SysFont("segoeui", 20, bold=True)
    font_lg = pygame.font.SysFont("segoeui", 32, bold=True)
    clock = pygame.time.Clock()
    match = FirePro2DMatch(headless=bool(screenshot_path))

    if screenshot_path:
        # Simulate a snappy action exchange & capture a mid-action frame
        for t in range(45):
            match.step(1.0 / 60.0, (1.0, 0.0))
        match.trigger_button(match.p1, match.p2, "B")
        for t in range(12):
            match.step(1.0 / 60.0, (0.0, 0.0))
        match.draw(screen, font_sm, font_md, font_lg)
        pygame.image.save(screen, screenshot_path)
        print(f"[SAVED] Fire Pro 2D prototype screenshot -> {screenshot_path}")
        pygame.quit()
        return

    running = True
    while running:
        dt = min(0.05, clock.tick(60) / 1000.0)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE:
                    running = False
                elif ev.key == pygame.K_r:
                    match = FirePro2DMatch(headless=False)
                elif ev.key in (pygame.K_j, pygame.K_z):
                    match.trigger_button(match.p1, match.p2, "A")
                elif ev.key in (pygame.K_k, pygame.K_x):
                    match.trigger_button(match.p1, match.p2, "B")
                elif ev.key in (pygame.K_l, pygame.K_c, pygame.K_SPACE):
                    match.trigger_button(match.p1, match.p2, "X")
                elif ev.key in (pygame.K_i, pygame.K_v):
                    match.trigger_button(match.p1, match.p2, "Y")
                elif ev.key == pygame.K_t:
                    match.trigger_button(match.p1, match.p2, "T")
            elif ev.type == pygame.JOYBUTTONDOWN:
                bmap = {0: "A", 1: "B", 2: "X", 3: "Y", 4: "T", 5: "T"}
                if ev.button in bmap:
                    match.trigger_button(match.p1, match.p2, bmap[ev.button])

        keys = pygame.key.get_pressed()
        mx = (1.0 if (keys[pygame.K_d] or keys[pygame.K_RIGHT]) else 0.0) - (1.0 if (keys[pygame.K_a] or keys[pygame.K_LEFT]) else 0.0)
        my = (1.0 if (keys[pygame.K_s] or keys[pygame.K_DOWN]) else 0.0) - (1.0 if (keys[pygame.K_w] or keys[pygame.K_UP]) else 0.0)
        if joys and abs(mx) < 0.1 and abs(my) < 0.1:
            ax0, ax1 = joys[0].get_axis(0), joys[0].get_axis(1)
            if abs(ax0) > 0.25:
                mx = ax0
            if abs(ax1) > 0.25:
                my = ax1

        match.step(dt, (mx, my))
        match.draw(screen, font_sm, font_md, font_lg)
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    ss = sys.argv[2] if len(sys.argv) >= 3 and sys.argv[1] == "--screenshot" else None
    run(screenshot_path=ss)
