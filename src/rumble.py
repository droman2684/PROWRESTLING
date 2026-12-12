"""WRC11.3: pad rumble on impacts, reversals and finishers.

Watches the match (no hooks into the rules): damage landing on the active wrestlers, the match
telemetry's reversal / kick-out / finisher counters. Strength follows Settings > PAD RUMBLE
(accessibility.rumble_mult). Works with any object that has pygame's Joystick.rumble(low, high, ms).
"""
from __future__ import annotations

IMPACT_MIN = 3.0          # damage in one frame that counts as a hit worth feeling
IMPACT_FULL = 18.0        # ... and that shakes at full strength
EVENTS = {                # telemetry counter -> (low motor, high motor, ms)
    "finishers_hit": (1.0, 0.85, 520),
    "grapple_reversals": (0.30, 0.65, 150),
    "pin_kickouts": (0.55, 0.45, 220),
}


class Rumbler:
    def __init__(self, pad=None):
        self.pad = pad
        self._dmg = {}
        self._tel = {}
        self.sent = []            # (low, high, ms) for tests

    def pulse(self, low: float, high: float, ms: int) -> bool:
        try:
            import accessibility
            k = accessibility.rumble_mult()
        except Exception:
            k = 1.0
        if k <= 0.0 or self.pad is None or not hasattr(self.pad, "rumble"):
            return False
        lo, hi = max(0.0, min(1.0, low * k)), max(0.0, min(1.0, high * k))
        try:
            self.pad.rumble(lo, hi, int(ms))
        except Exception:
            return False
        self.sent.append((lo, hi, int(ms)))
        return True

    def update(self, sim) -> None:
        if sim is None or self.pad is None:
            return
        m = getattr(sim, "match", None)
        tel = getattr(m, "telemetry", None)
        for key, (lo, hi, ms) in EVENTS.items():
            v = int(getattr(tel, key, 0) or 0)
            prev = self._tel.get(key)
            self._tel[key] = v
            if prev is not None and v > prev:
                self.pulse(lo, hi, ms)
        hit = 0.0
        for w in getattr(sim, "wrestlers", ()):
            if getattr(w, "role", "active") != "active":
                continue
            d = float(getattr(w, "damage", 0.0))
            prev = self._dmg.get(id(w))
            self._dmg[id(w)] = d
            if prev is not None and d - prev >= IMPACT_MIN:
                hit = max(hit, d - prev)
        if hit:
            f = min(1.0, hit / IMPACT_FULL)
            self.pulse(0.25 + 0.6 * f, 0.15 + 0.5 * f, int(90 + 160 * f))
