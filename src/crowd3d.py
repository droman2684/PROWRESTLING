"""A crowd that reacts (S3 + S4), for live 3D matches.

It watches the match each frame (no hooks into the rules) and does two things:

S4  MOOD. `excitement()` (0-1) feeds the crowd bed's level: a baseline raised by the match's
    rivalry heat (arena atmosphere), plus the match itself - it builds through a long exchange
    (holds, lock-ups, strikes trading back and forth), spikes on near-falls, comebacks and a man
    on the top rope, and sags when it gets dull (a rest hold dragging on, both men standing off).

S3  SOUNDS for moments that were silent:
      near-fall    a kick-out after the two: the crowd gasps, then "oh no!" from the announcer
      top rope     a man climbs: "top rope!" from the announcer, and the crowd rises
      holds        struggle grunts while a chain-wrestling hold is on
      chants       a hot crowd claps along: clap-clap, clap-clap-clap (generated, no voices)
      restless     a dull stretch: a low ripple of boos

Every cue goes through the game's sound bank, so the volume / mute keys and the 3D sound
whitelist apply.
"""
from __future__ import annotations

import math
import random

NEAR_FALL_COUNT = 2            # a kick-out after the referee's two is a near-fall
SPIKE_DECAY = 0.12             # excitement spikes fade at this rate per second (a near-fall: ~3 s)
EXCHANGE_BUILD = 0.05          # per second of continuous action, up to ...
EXCHANGE_MAX = 0.25
DULL_AFTER = 7.0               # seconds of nothing (or one rest hold) before the crowd sags ...
DULL_SAG = 0.18                # ... by this much
CHANT_AT = 0.72                # excitement held this high for ...
CHANT_HOLD = 4.0               # ... this long starts a clap chant ...
CHANT_GAP = 14.0               # ... at most this often
HOLD_GRUNT_EVERY = 1.4
RESTLESS_GAP = 12.0
# WRC10.3: the crowd builds over a match: each near-fall and comeback leaves it a little hotter
DRAMA_NEAR_FALL = 0.09
DRAMA_COMEBACK = 0.06
DRAMA_FINISHER = 0.05
DRAMA_MAX = 0.30
DRAMA_DECAY = 0.003            # per second
COUNT_SWELL = (0.0, 0.16, 0.30)   # held up on the referee's one, two
FINISHER_SPIKE = 0.45

_ACTION_STATES = {"punch", "kick", "throw_atk", "throw_vic", "grapple", "run", "rope_run", "dive",
                  "top_rope", "stomp", "leg_drop", "elbow_drop", "fist_drop", "knee_drop", "hit", "fall"}


def _clap_sound(sfx):
    """A short generated hand-clap (filtered noise burst), registered once as the 'crowd_clap' cue."""
    if "crowd_clap" in getattr(sfx, "sounds", {}):
        return True
    try:
        import numpy as np
        import pygame
        from audio_dsp import SAMPLE_RATE
        n = int(SAMPLE_RATE * 0.11)
        rng = np.random.default_rng(7)
        # many hands: a few offset noise bursts, sharp attack, fast decay
        sig = np.zeros(n)
        for k in range(14):
            off = int(rng.integers(0, int(SAMPLE_RATE * 0.025)))
            m = n - off
            env = np.exp(-np.arange(m) / (SAMPLE_RATE * 0.012))
            burst = rng.standard_normal(m) * env
            burst = np.convolve(burst, np.ones(3) / 3.0, mode="same")       # take the fizz off
            sig[off:] += burst * (0.6 + 0.4 * rng.random())
        sig /= max(1e-6, np.abs(sig).max())
        pcm = (sig * 0.55 * 32767).astype(np.int16)
        ch = pygame.mixer.get_init()[2] if pygame.mixer.get_init() else 2
        arr = np.ascontiguousarray(np.repeat(pcm[:, None], ch, axis=1) if ch > 1 else pcm)
        sfx.sounds["crowd_clap"] = pygame.sndarray.make_sound(arr)
        overrides = getattr(sfx, "pack_overrides", None)
        if isinstance(overrides, dict):
            overrides.pop("crowd_clap", None)
        return True
    except Exception:
        return False


def _register_voice(sfx, cue: str, asset: str, gain: float = 0.8) -> None:
    """Map a pack recording the game never cued (e.g. the announcer's "oh no!") to a cue name."""
    ov = getattr(sfx, "pack_overrides", None)
    if isinstance(ov, dict) and cue not in ov and asset in getattr(sfx, "sounds", {}):
        ov[cue] = {"asset": asset, "bus": "voice", "gain": gain, "priority": 11, "cooldown_ticks": 90,
                   "group": "voice_ann"}


class CrowdMood:
    def __init__(self, sfx=None) -> None:
        self.spike = 0.0
        self.exchange = 0.0
        self.dull_t = 0.0
        self.hot_t = 0.0
        self.last_chant = -99.0
        self.last_restless = -99.0
        self.clock = 0.0
        self._pins = {}            # pin interaction -> highest count seen
        self._pin_announced = {}   # pin interaction -> highest count crowd counted along to
        self._climbing = set()
        self._comebacks = set()
        self._grunt_t = 0.0
        self._chant_q = []         # (time, cue, volume)
        self.drama = 0.0           # WRC10.3: what the match has built so far
        self.swell = 0.0           # the count in progress
        self._fin_seen = None      # telemetry finishers_hit last looked at
        self.ready = False
        if sfx is not None:
            self.attach(sfx)

    def attach(self, sfx) -> None:
        if getattr(sfx, "enabled", False):
            _clap_sound(sfx)
            _register_voice(sfx, "announcer_oh_no", "wf_ann_oh_no")
        self.ready = True

    # --- S4 -------------------------------------------------------------------------------------
    def excitement(self, base: float) -> float:
        return max(0.0, min(1.0, base + self.spike + self.exchange + self.drama + self.swell
                            - (DULL_SAG if self.dull_t >= DULL_AFTER else 0.0)))

    def heat_baseline(self, sim) -> float:
        atm = getattr(getattr(sim, "match", None), "atmosphere", None)
        return 0.15 * float(getattr(atm, "crowd_heat", 0.0)) / 100.0

    def update(self, sim, sfx, dt: float, base: float) -> float:
        """Advance one frame; returns the crowd excitement to feed the bed (and the arena)."""
        if sim is None or sfx is None:
            return base
        if not self.ready:
            self.attach(sfx)
        self.clock += dt
        now = self.clock
        m = sim.match
        ws = [w for w in sim.wrestlers if getattr(w, "role", "active") == "active"][:2]
        self.spike = max(0.0, self.spike - SPIKE_DECAY * dt)
        self.drama = max(0.0, self.drama - DRAMA_DECAY * dt)
        if getattr(m, "is_victory", False):
            self.swell = 0.0
            return self.excitement(base)

        # finishers: the building comes unglued
        fin = int(getattr(getattr(m, "telemetry", None), "finishers_hit", 0) or 0)
        if self._fin_seen is None:
            self._fin_seen = fin
        elif fin > self._fin_seen:
            self._fin_seen = fin
            self.spike = min(0.6, self.spike + FINISHER_SPIKE)
            self.drama = min(DRAMA_MAX, self.drama + DRAMA_FINISHER)
            self._play(sfx, "crowd_pop_big", 1.0)
            self._later(0.5, "crowd_ooh", 0.7)

        # near-falls & live 1-2-3 crowd count-alongs!
        live = set()
        for it in m.interactions:
            if it.kind == "pin":
                live.add(it)
                if not it.done:
                    cnt = int(getattr(it, "pin_count", 0))
                    self._pins[it] = max(self._pins.get(it, 0), cnt)
                    prev_a = self._pin_announced.get(it, 0)
                    if cnt > prev_a and cnt in (1, 2, 3):
                        self._pin_announced[it] = cnt
                        self._play(sfx, "crowd_pop_light" if cnt == 1 else ("crowd_pop_med" if cnt == 2 else "crowd_pop_big"),
                                   0.45 if cnt == 1 else (0.72 if cnt == 2 else 0.95))
        live_count = max((int(getattr(it, "pin_count", 0)) for it in live if not it.done), default=0)
        target = COUNT_SWELL[min(len(COUNT_SWELL) - 1, live_count)]
        self.swell = target if target > self.swell else max(target, self.swell - 0.5 * dt)
        for it in list(self._pin_announced):
            if it not in live or it.done:
                self._pin_announced.pop(it, None)
        for it, count in list(self._pins.items()):
            if it.done or it not in live:
                del self._pins[it]
                if count >= NEAR_FALL_COUNT and not getattr(m, "is_victory", False):
                    self.spike = min(0.55, self.spike + 0.40)
                    self.drama = min(DRAMA_MAX, self.drama + DRAMA_NEAR_FALL)
                    self._play(sfx, "crowd_ooh", min(1.0, 0.8 + self.drama))
                    self._later(0.35, "announcer_oh_no", 1.0)
                    self._later(0.55, "crowd_pop_big", 0.8)

        # top rope
        for w in ws:
            key = id(w)
            if str(getattr(w, "state", "")) == "top_rope":
                if key not in self._climbing:
                    self._climbing.add(key)
                    self.spike = min(0.55, self.spike + 0.22)
                    self._play(sfx, "announcer_top_rope", 1.0)
                    self._play(sfx, "crowd_ooh", 0.6)
            else:
                self._climbing.discard(key)

        # comebacks (combat_tactics' Fighting Spirit)
        tac = getattr(sim, "_tactics", None)
        timers = getattr(tac, "comeback_timer", {}) if tac is not None else {}
        for wid, tm in dict(timers).items():
            if tm <= 0.0:
                self._comebacks.discard(wid)
            if tm > 0.0 and wid not in self._comebacks:
                self._comebacks.add(wid)
                self.spike = min(0.55, self.spike + 0.35)
                self.drama = min(DRAMA_MAX, self.drama + DRAMA_COMEBACK)
                self._play(sfx, "crowd_pop_big", 0.9)

        # holds: grunts; the exchange builds; a long hold with nothing happening is a rest hold
        hold = next((it.proto_hold for it in m.interactions
                     if not it.done and getattr(it, "proto_hold", None) is not None), None)
        busy = hold is not None or any(str(getattr(w, "state", "")) in _ACTION_STATES for w in ws) \
            or any((not it.done) and it.kind in ("grapple", "pin", "submission") for it in m.interactions)
        if hold is not None:
            self._grunt_t += dt
            if self._grunt_t >= HOLD_GRUNT_EVERY:
                self._grunt_t = 0.0
                self._play(sfx, "impact_grunt", 0.7, x=getattr(hold.get("victim"), "x", None))
        if busy and not (hold is not None and float(hold.get("t", 0.0)) > 3.5):
            self.exchange = min(EXCHANGE_MAX, self.exchange + EXCHANGE_BUILD * dt)
            self.dull_t = 0.0
        else:
            self.exchange = max(0.0, self.exchange - 0.08 * dt)
            self.dull_t += dt
            if self.dull_t >= DULL_AFTER and now - self.last_restless >= RESTLESS_GAP:
                self.last_restless = now
                self._play(sfx, "crowd_boo", 0.35)

        # chants when it's hot
        ex = self.excitement(base)
        self.hot_t = self.hot_t + dt if ex >= CHANT_AT else 0.0
        if self.hot_t >= CHANT_HOLD and now - self.last_chant >= CHANT_GAP and not self._pins:
            self.last_chant = now
            for k, at in enumerate((0.0, 0.42, 1.10, 1.52, 1.94, 2.80, 3.22, 3.90, 4.32, 4.74)):
                self._later(at, "crowd_clap", 0.55 + 0.1 * random.random())

        # due cues
        due = [c for c in self._chant_q if c[0] <= now]
        self._chant_q = [c for c in self._chant_q if c[0] > now]
        for _, cue, vol in due:
            self._play(sfx, cue, vol)
        return ex

    # --- helpers --------------------------------------------------------------------------------
    def _later(self, delay: float, cue: str, vol: float) -> None:
        self._chant_q.append((self.clock + delay, cue, vol))

    @staticmethod
    def _play(sfx, cue: str, vol: float, x=None) -> None:
        try:
            sfx.play(cue, x=x, volume=vol)
        except Exception:
            pass
