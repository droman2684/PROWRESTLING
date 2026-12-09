"""WRC5.2 gate: authored reversal counters for strikes, grapples and finishers.

  1. Coverage: every grapple move, signature and finisher the 3D game throws has an authored counter
     that is a real paired move (or, for a finisher onto a downed man, the roll-away).
  2. Strikes: a counter in the strike window catches the strike and throws the attacker with the
     counter for that strike (punch -> arm drag / hip toss / snapmare, kick -> leg sweep ...).
  3. Grapples: a guard press early in a throw turns it into the authored counter.
  4. Finishers: the Tombstone is reversed into a Tombstone; a leg drop onto a downed man is rolled away
     from and the attacker crashes.
  5. The counter window is shown: the HUD prompt draws while it is open.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pygame  # noqa: E402

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def _settle(sim, sfx, n=240):
    for _ in range(n):
        sim.step_fixed_tick(sim.clock.tick + 1, (0, 0, False), (0, 0, False), sfx)
        sim.clock.tick += 1


def _match(p1="bret", p2="undertaker", seed=31):
    import play3d
    sim, sfx = play3d.make_match(p1, p2, seed, headless=True, mode="singles", ai_difficulty="NORMAL", cpu_only=False)
    _settle(sim, sfx)
    a, b = sim.wrestlers
    b.control = "P2"
    from sim_style import CENTER_X, CENTER_Y
    a.x, a.y, b.x, b.y = CENTER_X - 45.0, CENTER_Y, CENTER_X + 45.0, CENTER_Y
    a.start_state("idle"); b.start_state("idle")
    a.set_facing_angle(0.0)
    import math
    b.set_facing_angle(math.pi)
    return sim, sfx, a, b


def _throw(sim, sfx, atk, vic, move):
    from match_manager import Interaction
    m = sim.match
    it = Interaction("grapple", m.paired_anims, m.grapple_mode, rng=m.rng)
    it.p1, it.p2, it.winner, it.loser = atk, vic, atk, vic
    it.anchor_x, it.anchor_y = (atk.x + vic.x) * 0.5, (atk.y + vic.y) * 0.5
    m.interactions.append(it)
    it.start_throw(move, sfx, m, whip_dir=0.0, callouts=None, allow_reverse=True, input_btn="X")
    return it


def main() -> int:
    pygame.init()
    import prototype as PR
    import roster
    from grapple_moves_v2 import PAIRED_MOVE_SPECS
    sys.path.insert(0, str(ROOT / "tools"))
    import match_harness
    match_harness.setup()

    print("[1/5] Every throw has an authored counter")
    moves = set()
    for d in PR.LEGEND_GRAPPLE_OVERRIDES.values():
        moves.update(v for v in d.values() if isinstance(v, str))
    for phases in PR.GRAPPLE_TABLE.values():
        for v in (phases.values() if isinstance(phases, dict) else phases):
            moves.add(v[0] if isinstance(v, tuple) else v)
    live = set(roster.three_d_ids())
    fins = {str(r.get("finisher", "")).upper() for r in roster.FULL_ROSTER if r.get("id") in live}
    sigs = set(getattr(PR, "SIGNATURE_MOVES", {}).values())
    want = {m.upper() for m in moves | fins | sigs}
    missing = sorted(m for m in want if m not in PR.PAIRED_REVERSAL_MAP and m not in PR.ROLL_AWAY_FINISHERS)
    bad = sorted(f"{k}->{v}" for k, v in PR.PAIRED_REVERSAL_MAP.items() if v not in PAIRED_MOVE_SPECS)
    check(not missing, f"{len(want)} throws, signatures and finishers all have a counter (missing {missing})")
    check(not bad, f"every counter is a paired move ({bad})")
    sbad = sorted(v for vs in PR.STRIKE_COUNTERS.values() for v in vs if v not in PAIRED_MOVE_SPECS)
    check(not sbad, f"every strike counter is a paired move ({sbad})")

    print("[2/5] Strike counters")
    for strike in ("punch", "kick"):
        sim, sfx, a, b = _match()
        b.start_state(strike)
        mv = PR.start_strike_counter(sim, a, b, sfx)
        it = sim.match.interaction_for(a)
        check(mv in PR.STRIKE_COUNTERS[strike] and it is not None and it.winner is a and it.move_name == mv,
              f"{strike} caught and thrown with {mv!r}")
        _settle(sim, sfx, 150)
        check(b.damage > 0.0, f"the {mv} lands ({b.damage:.1f} damage)")
    sim, sfx, a, b = _match()
    _throw(sim, sfx, b, a, "BODY SLAM")
    check(PR.start_strike_counter(sim, a, b, sfx) == "", "no counter while either man is tied up")

    print("[3/5] Grapple counters")
    sim, sfx, a, b = _match()
    it = _throw(sim, sfx, b, a, "VERTICAL SUPLEX")
    it.timer = 0.10
    ok = PR.try_lift_reversal(it, a, sfx, sim.match)
    check(ok and it.winner is a and it.move_name == "HIP TOSS", f"vertical suplex reversed into {it.move_name}")

    print("[4/5] Finisher counters")
    sim, sfx, a, b = _match("hogan", "undertaker")
    a.diff_fin_window = 0.30
    it = _throw(sim, sfx, b, a, "TOMBSTONE PILEDRIVER")
    it.timer = 0.10
    ok = PR.try_lift_reversal(it, a, sfx, sim.match)
    check(ok and it.winner is a and it.move_name == "TOMBSTONE PILEDRIVER", "Tombstone reversed into a Tombstone")
    sim, sfx, a, b = _match("hogan", "undertaker")
    b.diff_fin_window = 0.30
    b.start_state("down")
    it = _throw(sim, sfx, a, b, "ATOMIC LEG DROP")
    it.timer = 0.10
    d0 = a.damage
    ok = PR.try_lift_reversal(it, b, sfx, sim.match)
    check(ok and it.done and str(a.state) == "down" and a.damage > d0, "leg drop rolled away from: Hogan crashes")

    print("[5/5] The window is shown")
    from combat_tactics import ensure_tactics, draw_tactical_hud
    sim, sfx, a, b = _match()
    a.control = "P1"
    tac = ensure_tactics(sim)
    b.start_state("punch")
    b.state_time = 0.02
    tac.step(sim, 1 / 60.0, (0.0, 0.0), False, sfx)
    surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
    draw_tactical_hud(surf, sim, 1.0)
    check(tac.counter_timer > 0.0 and surf.get_bounding_rect().width > 0, "counter window opens and its prompt draws")

    print(f"\nWRC5 COUNTERS GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
