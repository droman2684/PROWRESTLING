"""WRC5.3 gate: top-rope, corner and ground moves differ by archetype, three or more of each.

  1. The table: every archetype has 3 distinct top-rope, corner and ground moves, and no two archetypes
     share the same set.
  2. Played: for one wrestler of each archetype, A / X / B off the top pick that archetype's dives and
     they land; the corner inputs start its three corner moves and they hurt; B and B + stick over a
     downed man are its ground attacks, and its wear-down hold goes on.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

FAILS: list[str] = []
REPS = {"powerhouse": "hogan", "technician": "bret", "showstopper": "hbk", "brawler": "razor", "dirty_heel": "flair"}


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def _step(sim, sfx, n):
    for _ in range(n):
        sim.step_fixed_tick(sim.clock.tick + 1, (0, 0, False), (0, 0, False), sfx)
        sim.clock.tick += 1


def _match(p1, p2="bret"):
    import play3d
    sim, sfx = play3d.make_match(p1, p2 if p2 != p1 else "hogan", 41, headless=True, mode="singles", cpu_only=False)
    _step(sim, sfx, 200)
    for w in sim.wrestlers:
        w.control = "P2"
    return sim, sfx, sim.wrestlers[0], sim.wrestlers[1]


def main() -> int:
    import match_harness
    match_harness.setup()
    import prototype as PR
    from sim_style import CENTER_X, CENTER_Y, APRON_HALF

    print("[1/2] The archetype table")
    sets = {}
    for arch, t in PR.ARCHETYPE_MOVES.items():
        top = {v[0] for v in t["top"].values()}
        check(len(top) >= 3 and len(set(t["corner"])) >= 3 and len(set(t["ground"])) >= 3,
              f"{arch}: 3+ top-rope {sorted(top)}, corner {t['corner']}, ground {t['ground']}")
        check(all(m in PR.CORNER_STYLES for m in t["corner"]), f"{arch}: every corner move has an animation style")
        check(all(m in PR.GROUND_FNS for m in t["ground"][:2]), f"{arch}: ground attacks are real ground moves")
        sets[arch] = (frozenset(top), frozenset(t["corner"]), frozenset(t["ground"]))
    check(len(set(sets.values())) == len(sets), "no two archetypes share the same moves")

    print("[2/2] Played, one wrestler of each archetype")
    for arch, lid in REPS.items():
        t = PR.ARCHETYPE_MOVES[arch]
        # top rope: each button's dive lands on its target
        for btn in ("A", "X", "B"):
            sim, sfx, a, b = _match(lid)
            name, dv = PR.top_rope_move(a, btn)
            b.x, b.y = CENTER_X + 60.0, CENTER_Y
            b.start_state("dizzy" if btn == "B" else "down")     # dazed: a standing man may block a slow dive
            b.down_duration = 5.0
            b.dizzy_timer = 5.0
            a.x, a.y, a.z = CENTER_X - 40.0, CENTER_Y, 70.0
            a.start_state("top_rope")
            d0 = b.damage
            sim.handle_action(a, btn, 0.0, 0.0, sfx)
            dv_seen = str(getattr(a, "dive_variant", ""))
            _step(sim, sfx, 90)
            heavy = name == "2ND ROPE SPLASH"
            check((heavy or name == t["top"][btn][0]) and dv_seen == ("" if heavy else t["top"][btn][1])
                  and b.damage > d0, f"{lid} ({arch}) {btn} off the top: {name} lands (+{b.damage - d0:.1f})")
        # corner: running A, X, and the third (running B or X + stick)
        third_charges = PR.CORNER_STYLES[t["corner"][2]][0] == "charge"
        for i, (kind, sy) in enumerate((("splash", 0.0), ("grapple", 0.0),
                                        ("splash_b", 0.0) if third_charges else ("grapple", 1.0))):
            sim, sfx, a, b = _match(lid)
            cx, cy = CENTER_X + APRON_HALF - 40.0, CENTER_Y + APRON_HALF - 40.0
            b.x, b.y = cx, cy
            b.start_state("corner_stun")
            a.x, a.y = cx - 30.0, cy - 30.0
            d0 = b.damage
            ok = PR.corner_move(sim.match, a, b, sfx, kind, None, stick_y=sy)
            it = sim.match.interaction_for(a)
            mv = getattr(it, "move_name", None)
            _step(sim, sfx, 100)
            check(ok and mv == t["corner"][i] and b.damage > d0, f"{lid} corner {kind}{'+stick' if sy else ''}: {mv} (+{b.damage - d0:.1f})")
        # ground: the two attacks and the hold
        for name in t["ground"][:2]:
            sim, sfx, a, b = _match(lid)
            b.x, b.y = CENTER_X + 30.0, CENTER_Y
            b.start_state("down")
            b.down_duration = 5.0
            a.x, a.y = CENTER_X, CENTER_Y
            d0 = b.damage
            r = PR._ground_fn(a, name)(b, sfx)
            _step(sim, sfx, 70)
            check(r is not False and b.damage > d0, f"{lid} ground {name} (+{b.damage - d0:.1f})")
        sim, sfx, a, b = _match(lid)
        b.x, b.y = CENTER_X + 40.0, CENTER_Y
        b.start_state("down")
        b.down_duration = 5.0
        a.x, a.y = CENTER_X, CENTER_Y
        ok = PR.ground_hold(sim, a, b, sfx)
        it = sim.match.interaction_for(a)
        check(ok and it is not None and str(getattr(it, "move_name", "")) == t["ground"][2],
              f"{lid} wear-down hold: {getattr(it, 'move_name', None)}")

    print(f"\nWRC5 ARCHETYPE MOVES GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
