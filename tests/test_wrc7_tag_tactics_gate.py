"""WRC7.2 gate: tag tactics in CPU-vs-CPU tag matches.

Six seeded tag matches (Hogan & Undertaker vs Bret & Vader), all four men on the CPU:

  double-teams   the legal man grabs a worked-over opponent backed into his own corner while the
                 partner is on the apron (DOUBLE CLOTHESLINE / HART ATTACK): >= 2 in six matches
  saves on pins  the apron partner runs in on pins: on 25-90 % of pins (not never, not every one)
  tags           >= 6 tags in all, >= 2 of them hot tags
  finishes       every match is decided inside 8 game minutes
"""
from __future__ import annotations

import os
import sys
from collections import Counter
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def play(seed: int) -> Counter:
    import play3d
    from combat_tactics import ensure_tactics
    sim, sfx = play3d.make_match("hogan", "bret", 200 + seed, headless=True, mode="tag", cpu_only=True)
    for w in sim.wrestlers:
        w.control = "CPU"
    c: Counter = Counter()
    orig = sfx.play

    def counted(name, *a, **k):
        c[name] += 1
        return orig(name, *a, **k)
    sfx.play = counted
    tac = ensure_tactics(sim)
    prev_pin = None
    seen = set()
    t = 0
    while t < 60 * 60 * 8 and not sim.match.is_victory:
        sim.step_fixed_tick(sim.clock.tick + 1, (0, 0, False), (0, 0, False), sfx)
        sim.clock.tick += 1
        tac.step(sim, 1 / 60, (0, 0), False, sfx)
        t += 1
        pin = sim.match.active_pin_or_sub()
        if pin is not None and pin is not prev_pin and getattr(pin, "kind", "") == "pin":
            c["pins"] += 1
        prev_pin = pin
        for it in sim.match.interactions:
            if getattr(it, "partner", None) is not None and id(it) not in seen:
                seen.add(id(it))
                c["double_team"] += 1
    c["decided"] += bool(sim.match.is_victory)
    return c


def main() -> int:
    import match_harness
    match_harness.setup()
    tot: Counter = Counter()
    for seed in range(6):
        c = play(seed)
        print(f"    seed {seed}: pins {c['pins']}, saves {c['partner_save']}, tags {c['tag_slap']} + hot {c['hot_tag']}, "
              f"double-teams {c['double_team']}, decided {bool(c['decided'])}")
        tot.update(c)
    pins = max(1, tot["pins"])
    check(tot["double_team"] >= 2, f"double-teams at the own corner: {tot['double_team']} (>= 2)")
    check(0.25 <= tot["partner_save"] / pins <= 0.90, f"partner saves on {tot['partner_save']} of {tot['pins']} pins (25-90 %)")
    check(tot["tag_slap"] + tot["hot_tag"] >= 6 and tot["hot_tag"] >= 2,
          f"tags: {tot['tag_slap']} + {tot['hot_tag']} hot (>= 6, >= 2 hot)")
    check(tot["decided"] == 6, f"every match decided inside 8 game minutes ({tot['decided']}/6)")
    print(f"\nWRC7.2 TAG TACTICS GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
