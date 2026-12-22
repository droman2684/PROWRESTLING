"""WRC31 gate: strikes reach a man who is up, and the CPU on NORMAL counters rarely.

  strikes   a man nearly up can be hit, one still on the mat can't; the CPU doesn't swing at a rising man;
            a punch from just out of reach steps in and lands
  counters  no two CPU counters of any kind (strike, throw, hold, move) within the level's rest; on NORMAL a
            casual player has at most 15 % of his attacks turned round (it was 35 %)
"""
from __future__ import annotations

import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace as NS

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["FPSPW_FEEL"] = "CLASSIC"
ROOT = Path(__file__).resolve().parents[1]
for p in ("src", "tools"):
    sys.path.insert(0, str(ROOT / p))
BAD = []


def check(ok, what) -> None:
    print(f"  {'PASS' if ok else 'FAIL'} {what}")
    if not ok:
        BAD.append(what)


def match(seed: int):
    """One casual NORMAL match: (player's attacks, times of the CPU's counters)."""
    import difficulty_bench as DB
    DB._setup()
    import chain_wrestling as CW
    import combat_tactics as CT
    import play3d
    import prototype as PR
    import sim_grapple as SG
    keep, times, att = {}, [], [0]
    mk, strike, lift, rev, execute = play3d.make_match, CT._strike_counter, PR.try_lift_reversal, CW.reverse, SG.execute

    def note(w):
        if w.control == "CPU":
            times.append(float(w.proto_clock))

    def f_strike(sim, w, *a):
        note(w)
        return strike(sim, w, *a)

    def f_lift(it, w, *a):
        out = lift(it, w, *a)
        if out:
            note(w)
        return out

    def f_rev(it, *a):
        note(it.proto_hold["victim"])
        return rev(it, *a)

    def f_execute(it, w, lo, *a):
        out = execute(it, w, lo, *a)
        att[0] += w.control != "CPU"
        if getattr(it, "sim_result", "") == "reversed":
            note(lo)
        return out

    def make(*a, **k):
        keep["s"] = mk(*a, **k)
        return keep["s"]
    play3d.make_match, CT._strike_counter, PR.try_lift_reversal, CW.reverse, SG.execute = make, f_strike, f_lift, f_rev, f_execute
    try:
        a, b = DB.MATCHUPS[seed % len(DB.MATCHUPS)]
        DB.play_match("NORMAL", 4000 + seed, a, b, DB.CASUAL)
    finally:
        play3d.make_match, CT._strike_counter, PR.try_lift_reversal, CW.reverse, SG.execute = mk, strike, lift, rev, execute
    return att[0] + int(getattr(keep["s"][0].wrestlers[0], "proto_strike_n", 0)), times


def strikes() -> None:
    import difficulty_bench as DB
    DB._setup()
    import main
    import play3d
    import prototype as PR
    up = NS(free_facing=True, state="getup", state_time=0.9, getup_dur=1.2, wakeup_guard=0.0, is_standing=lambda: False)
    low = NS(**{**vars(up), "state_time": 0.3})
    check(main.can_be_struck(up) and not main.can_be_struck(low), "a man nearly up can be hit, one still rising can't")
    me = NS(state="idle", x=0.0, y=0.0, ai_attack_cooldown=0.9, target=NS(**vars(low), x=80.0, y=0.0))
    dec = PR.let_him_up(me, NS(btn="A", move_x=1.0, move_y=0.0))
    check(dec.btn == "" and dec.move_x < 0.0, "the CPU gives a rising man room")
    for btn, gap in (("A", 130.0), ("B", 138.0)):
        sim, sfx = play3d.make_match("hogan", "bret", 5, headless=True, mode="singles")
        a, b = sim.wrestlers[:2]
        b.control = "P2"
        step = hurt = 0.0
        for t in range(90):
            if t in (0, 20, 34):                         # (he turns to face him first)
                b.x, b.y = a.x + gap, a.y
            if t == 34:
                x0 = a.x
                sim.push_edge("P1", btn, 1.0, 0.0)
            sim.step_fixed_tick(sim.clock.tick + 1, (0, 0, False), (0, 0, False), sfx)
            sim.clock.tick += 1
            if t >= 34 and hurt <= 0.0:
                step, hurt = a.x - x0, float(b.damage)
        check(hurt > 0.0 and 0.0 < step < 60.0, f"{btn} from {gap:.0f} px steps in {step:.0f} px and lands ({hurt:.1f})")


def main_() -> int:
    import difficulty3d as D
    strikes()
    with ProcessPoolExecutor(4) as ex:
        res = list(ex.map(match, range(8)))
    n, c = sum(r[0] for r in res), sum(len(r[1]) for r in res)
    check(n >= 150, f"{n} attacks by the player seen")
    check(c / max(1, n) <= 0.15, f"NORMAL: the CPU turns round {100 * c / max(1, n):.0f} % of them (<= 15)")
    gaps = [b - a for _n, t in res for a, b in zip(t, t[1:])]
    rest = D.tuning("NORMAL")["ctr_rest"]
    check(not gaps or min(gaps) >= rest - 0.6, f"never two within {rest:.0f} s (closest {min(gaps, default=99):.1f})")
    print(f"\nWRC31 GATE: {'ALL CHECKS PASSED' if not BAD else f'{len(BAD)} FAILURE(S)'}")
    return 1 if BAD else 0


if __name__ == "__main__":
    sys.exit(main_())
