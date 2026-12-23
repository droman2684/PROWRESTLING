"""WRC7.3 gate: Rumble and multi-man tactics (CPU-vs-CPU, seeded).

Royal Rumble (20 entrants, 5 in the ring at once), six matches; Fatal 4-Way, three matches. Every
half second, with three or more men in and no pin on:

  eliminations    a Rumble goes all the way: 19 eliminations, decided
  pairing off     three or more free, standing men on the same opponent: <= 8 % of samples
  ropes awareness in the Rumble a hurt man (damage >= 55) is near the ropes well under half as
                  often as a fresh one
  finishes        every Fatal 4-Way is decided
"""
from __future__ import annotations

import os
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

FAILS: list[str] = []
FREE = ("idle", "walk", "run", "punch", "kick", "block")


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def play(mode: str, seed: int) -> Counter:
    import play3d
    from combat_tactics import ensure_tactics
    sim, sfx = play3d.make_match("hogan", "bret", 300 + seed, headless=True, mode=mode, cpu_only=True,
                                 rumble_size=20, rumble_max_active=5, rumble_interval="30s OFFICIAL")
    for w in sim.wrestlers:
        w.control = "CPU"
    tac = ensure_tactics(sim)
    ring = sim.ring
    c: Counter = Counter()
    t = 0
    while t < 60 * 60 * 12 and not sim.match.is_victory:
        sim.step_fixed_tick(sim.clock.tick + 1, (0, 0, False), (0, 0, False), sfx)
        sim.clock.tick += 1
        tac.step(sim, 1 / 60, (0, 0), False, sfx)
        t += 1
        if t % 30:
            continue
        act = [w for w in sim.wrestlers if w.role == "active" and not getattr(w, "eliminated", False)]
        if len(act) < 3 or sim.match.active_pin_or_sub() is not None:
            continue
        tg = Counter(id(w.target) for w in act
                     if w.target is not None and w.target in act and not sim.match.is_busy(w)
                     and str(w.state) in FREE and str(w.target.state) != "down")
        c["samples"] += 1
        c["ganged"] += bool(tg) and max(tg.values()) >= 3
        for w in act:
            if w.outside_ring:
                continue
            x_lo, x_hi = ring.bounds_at_y(w.y)
            near = w.x <= x_lo + 40 or w.x >= x_hi - 40 or w.y <= ring.min_y + 40 or w.y >= ring.max_y - 40
            hurt = w.damage >= 55
            c["hurt"] += hurt
            c["hurt_rope"] += hurt and near
            c["fresh"] += not hurt
            c["fresh_rope"] += (not hurt) and near
    rm = getattr(sim, "rumble", None)
    c["elims"] = int(getattr(rm, "eliminations_total", 0) or 0) if rm is not None else 0
    c["decided"] = int(bool(sim.match.is_victory))
    c["minutes"] = round(t / 3600.0)
    return c


def _worker() -> None:
    import match_harness
    match_harness.setup()


def main() -> int:
    import match_harness
    match_harness.setup()
    with ProcessPoolExecutor(6, initializer=_worker) as ex:      # six matches swung 36-55 % (WRC32.7); 24 give 43-45 %
        rum = list(ex.map(play, ["rumble"] * 24, range(24)))
    f4 = [play("fatal4", s) for s in range(3)]
    for name, rs in (("rumble", rum), ("fatal4", f4)):
        for i, c in enumerate(rs):
            print(f"    {name} {i}: decided {bool(c['decided'])}, elims {c['elims']}, three-on-one "
                  f"{c['ganged'] / max(1, c['samples']):.2f}, hurt on ropes {c['hurt_rope'] / max(1, c['hurt']):.2f}, "
                  f"fresh on ropes {c['fresh_rope'] / max(1, c['fresh']):.2f}")
    check(all(c["decided"] and c["elims"] >= 19 for c in rum), "every Rumble goes the distance (19 eliminations, decided)")
    allc = rum + f4
    gang = sum(c["ganged"] for c in allc) / max(1, sum(c["samples"] for c in allc))
    check(gang <= 0.08, f"pairing off: three or more on one man in {gang * 100:.1f} % of samples (<= 8 %)")
    hr = sum(c["hurt_rope"] for c in rum) / max(1, sum(c["hurt"] for c in rum))
    fr = sum(c["fresh_rope"] for c in rum) / max(1, sum(c["fresh"] for c in rum))
    check(hr < 0.5 * fr, f"ropes awareness: hurt men on the ropes {hr * 100:.0f} % vs fresh {fr * 100:.0f} % (< half)")
    check(all(c["decided"] for c in f4), "every Fatal 4-Way decided")
    print(f"\nWRC7.3 MULTI-MAN TACTICS GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
