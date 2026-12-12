"""Difficulty gate (D1-D5): the CPU has the player's tools, the lock-up is a fair capped mash, the
CPU plays smarter, the levels are tuned against an expert bot.

  1. Knobs: in a human match each level hands the CPU its share of the player's tools; CPU-vs-CPU
     matches get none of them (simulated cards play exactly as before).
  2. Finisher button: at HARD a CPU with a full meter and the man in reach uses it; at EASY the
     urge is still a plain lock-up.
  3. Taunt: HARD lets a CPU taunt over a downed man through (rate-limited); EASY drops it.
  4. Throw reversal: a CPU set to reverse turns the human's throw into its own counter.
  5. Strike counter: a CPU set to counter catches the human's punch and throws him (WRC5.2).
  6. Lock-up (D2): between fresh men, EASY is the player's; HARD is close to even; every lock-up
     is over by the bell.
  7. Finishers: reversible only on HARD / LEGEND, inside a tighter window on LEGEND (both ways).
  8. Smarter CPU (D3): the player's counter window narrows by level and a guard tap with nothing
     to read locks it out; a CPU whose strikes keep being countered goes to the lock-up.
  9. Bench (D4/D5): the expert bot wins most on EASY and least on LEGEND. The plan's targets
     (90 / 65 / 40 / 20 % +- 15) are checked over 24 matches a level with FPSPW_DIFFICULTY_TARGETS=1.
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["FPSPW_FEEL"] = "CLASSIC"

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

import difficulty_bench as DB  # noqa: E402

DB._setup()

import difficulty3d as D3  # noqa: E402
import play3d  # noqa: E402
import prototype  # noqa: E402
from combat_tactics import ensure_tactics  # noqa: E402

FAILS: list[str] = []
ENFORCE_TARGETS = os.environ.get("FPSPW_DIFFICULTY_TARGETS") == "1"


def check(ok: bool, what: str) -> None:
    print(("  ok    " if ok else "  FAIL  ") + what)
    if not ok:
        FAILS.append(what)


def _step(sim, sfx, n: int = 1, guard: bool = False) -> None:
    tac = ensure_tactics(sim)
    for _ in range(n):
        sim.step_fixed_tick(sim.clock.tick + 1, (0.0, 0.0, guard), (0.0, 0.0, False), sfx)
        sim.clock.tick += 1
        tac.step(sim, 1.0 / 60.0, (0.0, 0.0), guard, sfx)


def _match(level: str, seed: int = 5):
    sim, sfx = play3d.make_match("hogan", "bret", seed, headless=True, ai_difficulty=level)
    _step(sim, sfx, 30)
    p1, cpu = sim.wrestlers[:2]
    return sim, sfx, p1, cpu


def test_knobs() -> None:
    print("1. knobs")
    for lv in D3.LEVELS:
        sim, sfx, p1, cpu = _match(lv)
        t = D3.TUNING[lv]
        got = (cpu.diff_fin_button, cpu.diff_taunt, cpu.diff_throw_rev, cpu.diff_fin_rev, cpu.diff_counter, cpu.diff_comeback)
        want = (t["cpu_fin_button"], t["cpu_taunt"], t["cpu_throw_rev"], t["cpu_fin_rev"], t["cpu_counter"], t["cpu_comeback"])
        check(got == want and p1.diff_counter == 0.0, f"{lv}: CPU tools {got}, player none")
    order = [D3.TUNING[lv]["cpu_counter"] for lv in D3.LEVELS]
    check(order == sorted(order) and order[0] == 0.0, f"counter odds rise with level {order}")
    check(D3.TUNING["NORMAL"]["cpu_fin_rev"] == 0.0 and D3.TUNING["HARD"]["cpu_fin_rev"] > 0.0,
          "finisher reversals only from HARD up")
    sim, sfx = play3d.make_match("hogan", "bret", 3, headless=True, ai_difficulty="LEGEND", cpu_only=True)
    check(all(getattr(w, "diff_counter", 0.0) == 0.0 and getattr(w, "diff_fin_button", 0.0) == 0.0
              for w in sim.wrestlers), "CPU vs CPU: no difficulty tools")


def _fin_ready(level: str):
    sim, sfx, p1, cpu = _match(level, 8)
    cpu.momentum = 100.0
    cpu.x, cpu.y = p1.x + 90.0, p1.y
    cpu.start_state("idle")
    p1.start_state("idle")
    return sim, sfx, p1, cpu


def test_finisher_button() -> None:
    print("2. finisher button")
    sim, sfx, p1, cpu = _fin_ready("HARD")
    kind, _ = prototype.filter_action(sim, cpu, "FIN")
    check(kind == "fin_finisher", f"HARD: full meter, man in reach -> {kind}")
    sim, sfx, p1, cpu = _fin_ready("EASY")
    kind, btn = prototype.filter_action(sim, cpu, "FIN")
    check(kind != "fin_finisher" and btn in ("X", "A", "B"), f"EASY: the urge stays a lock-up ({kind}, {btn})")
    sim, sfx, p1, cpu = _fin_ready("NORMAL")
    first = prototype.cpu_wants_fin_button(sim, cpu)
    check(all(prototype.cpu_wants_fin_button(sim, cpu) == first for _ in range(20)),
          "NORMAL: rolled once per full meter (the same answer until the meter refills)")


def test_taunt() -> None:
    print("3. taunt")
    for lv, want in (("HARD", True), ("EASY", False)):
        sim, sfx, p1, cpu = _match(lv)
        p1.start_state("down")
        cpu.target = p1
        cpu.momentum = 10.0
        cpu.proto_clock = 50.0
        ok = prototype.cpu_taunt_ok(cpu)
        check(ok == want, f"{lv}: CPU taunt over a downed man {'passes' if ok else 'dropped'}")
        if lv == "HARD":
            check(not prototype.cpu_taunt_ok(cpu), "HARD: a second taunt inside 6 s is dropped")


def test_throw_reversal() -> None:
    print("4. throw reversal")
    import math as _m
    reversed_n = 0
    for seed in range(1, 7):
        sim, sfx, p1, cpu = _match("LEGEND", seed)
        cpu.diff_throw_rev = 1.0
        cpu.diff_mash = 0.45            # isolate throw reversal from LEGEND lock-up push
        cpu.diff_leverage = 0.0
        for t in range(600):
            d = _m.hypot(cpu.x - p1.x, cpu.y - p1.y)
            mx, my = ((cpu.x - p1.x) / d, (cpu.y - p1.y) / d) if d > 95 else (0.0, 0.0)
            if str(p1.state) in ("idle", "walk") and d < 120 and t % 12 == 0:
                sim.push_edge("P1", "X", mx, my)
            if str(p1.state) == "grapple" and t % 5 == 0:
                sim.push_edge("P1", "A", 0.0, 0.0)
            it = next((i for i in sim.match.interactions if not i.done and i.kind == "grapple"
                       and getattr(i, "proto_is_reversal", False)), None)
            if it is not None:
                reversed_n += it.winner is cpu
                break
            sim.step_fixed_tick(sim.clock.tick + 1, (mx, my, False), (0.0, 0.0, False), sfx)
            sim.clock.tick += 1
    check(reversed_n >= 4, f"the CPU reverses the human's throw into its own counter ({reversed_n}/6)")


def test_strike_counter() -> None:
    print("5. strike counter")
    hits = 0
    for seed in range(1, 7):
        sim, sfx, p1, cpu = _match("HARD", seed)
        cpu.diff_counter = 1.0
        cpu.ai_attack_cooldown = 99.0
        cpu.x, cpu.y = p1.x + 80.0, p1.y
        cpu.start_state("idle")
        p1.start_state("idle")
        p1.set_facing_angle(0.0)
        sim.push_edge("P1", "A", 1.0, 0.0)
        caught = False
        for _ in range(45):
            _step(sim, sfx, 1)
            caught = caught or any(getattr(i, "proto_is_reversal", False) and i.winner is cpu and i.loser is p1
                                   for i in sim.match.interactions)
        hits += caught
    # WRC5.2: a read strike is caught and turned into an authored counter throw (prototype.STRIKE_COUNTERS)
    check(hits >= 5, f"the CPU catches the human's punch and throws him (WRC5.2 counter) ({hits}/6)")


def _lockup(level: str, seed: int):
    """One lock-up between fresh men, the player mashing at 12 / s: 'bot', 'cpu' or 'break'."""
    sim, sfx, p1, cpu = _match(level, seed)
    cpu.ai_attack_cooldown = 99.0
    for t in range(700):
        g = next((i for i in sim.match.interactions if not i.done and i.kind == "grapple"), None)
        d = math.hypot(cpu.x - p1.x, cpu.y - p1.y)
        ux, uy = (cpu.x - p1.x) / d, (cpu.y - p1.y) / d
        mx, my = (ux, uy) if (d > 95 and g is None) else (0.0, 0.0)
        if g is None and str(p1.state) in ("idle", "walk") and d < 115 and t % 12 == 0:
            sim.push_edge("P1", "X", ux, uy)
        if g is not None and g.phase == "tie" and t % 5 == 0:
            sim.push_edge("P1", "X", ux, uy)
        tie = g if (g is not None and g.phase == "tie") else None
        sim.step_fixed_tick(sim.clock.tick + 1, (mx, my, False), (0.0, 0.0, False), sfx)
        sim.clock.tick += 1
        if tie is not None and (tie.done or tie.phase != "tie"):
            if tie.sim_result == "stalemate":
                return "break", tie.sim_tie_t
            return ("bot" if tie.winner is p1 else "cpu"), tie.sim_tie_t
    return None, 0.0


def test_lockup() -> None:
    print("6. lock-up (capped mash)")
    import chain_wrestling as CW
    keep, CW.ENABLED = CW.ENABLED, False            # the plain lock-up (holds have their own gate)
    out = {}
    for lv in ("EASY", "HARD"):
        res = [_lockup(lv, sd) for sd in range(20)]
        bot = sum(r == "bot" for r, _ in res)
        cpu = sum(r == "cpu" for r, _ in res)
        out[lv] = bot / max(1, bot + cpu)
        check(all(r is not None and t <= prototype.MASH_TIMEOUT + 0.05 for r, t in res),
              f"{lv}: every lock-up is over by the bell ({max(t for _, t in res):.2f} s)")
    check(out["EASY"] >= 0.9, f"EASY: the player wins the lock-ups ({out['EASY'] * 100:.0f} %)")
    check(0.30 <= out["HARD"] <= 0.70, f"HARD: lock-ups are close to even ({out['HARD'] * 100:.0f} % to the player)")
    # Anti-aliasing check: a real human mashing fast (7.0 Hz) on NORMAL must win reliably (no half-rate drop!)
    norm_wins = norm_losses = 0
    for sd in range(12):
        sim, sfx, p1, cpu = _match("NORMAL", sd + 40)
        cpu.ai_attack_cooldown = 99.0
        next_p = 0.0
        t_in = 0.0
        for t in range(700):
            g = next((i for i in sim.match.interactions if not i.done and i.kind == "grapple"), None)
            d = math.hypot(cpu.x - p1.x, cpu.y - p1.y)
            ux, uy = (cpu.x - p1.x) / d, (cpu.y - p1.y) / d
            mx, my = (ux, uy) if (d > 95 and g is None) else (0.0, 0.0)
            if g is None and str(p1.state) in ("idle", "walk") and d < 115 and t % 12 == 0:
                sim.push_edge("P1", "X", ux, uy)
            if g is not None and g.phase == "tie":
                t_in += 1.0 / 60.0
                if t_in >= next_p:
                    sim.push_edge("P1", "A", 0.0, 0.0)
                    next_p += 1.0 / 7.0
            tie = g if (g is not None and g.phase == "tie") else None
            sim.step_fixed_tick(sim.clock.tick + 1, (mx, my, False), (0.0, 0.0, False), sfx)
            sim.clock.tick += 1
            if tie is not None and (tie.done or tie.phase != "tie"):
                if tie.sim_result != "stalemate":
                    if tie.winner is p1:
                        norm_wins += 1
                    else:
                        norm_losses += 1
                break
    norm_rate = norm_wins / max(1, norm_wins + norm_losses)
    check(norm_rate >= 0.75, f"NORMAL: 7.0 Hz human masher wins reliably without aliasing ({norm_rate * 100:.0f} %)")
    CW.ENABLED = keep
    check(prototype.MASH_HUMAN_MAX_HZ <= 6.5, f"a press counts at most {prototype.MASH_HUMAN_MAX_HZ:g} times a second")


def _fin_throw(level: str, defender_is_cpu: bool, at: float):
    # Hogan attacks either way (his leg drop is a throw; Bret's Sharpshooter is a hold)
    sim, sfx = play3d.make_match(*(("hogan", "bret") if defender_is_cpu else ("bret", "hogan")), 4,
                                 headless=True, ai_difficulty=level)
    _step(sim, sfx, 30)
    p1, cpu = sim.wrestlers[:2]
    atk, vic = (p1, cpu) if defender_is_cpu else (cpu, p1)
    atk.diff_fin_button = 1.0                         # EASY / NORMAL CPUs may not use the button
    atk.momentum = 100.0
    vic.x, vic.y = atk.x + 80.0, atk.y
    for w in (atk, vic):
        w.start_state("idle")
    if not prototype.FIN_BUTTON:
        return None
    sim.handle_action(atk, "FIN", 1.0, 0.0, sfx) if hasattr(sim, "handle_action") else None
    it = next((i for i in sim.match.interactions if not i.done and i.kind == "grapple" and i.winner is atk), None)
    if it is None or it.phase != "throw":
        return None
    it.proto_rev_tried = False
    it.__dict__["proto_cpu_rev"] = (False, 9.0)     # the CPU's own roll stays out of it
    it.timer = at
    return prototype.try_lift_reversal(it, vic, sfx)


def test_finisher_reversal() -> None:
    print("7. finisher reversals")
    for lv, want in (("EASY", False), ("NORMAL", False), ("HARD", True), ("LEGEND", True)):
        got = _fin_throw(lv, defender_is_cpu=False, at=0.10)
        check(got is want, f"{lv}: the player {'can' if want else 'cannot'} reverse the CPU's finisher ({got})")
    check(_fin_throw("LEGEND", False, 0.18) is False and _fin_throw("HARD", False, 0.18) is True,
          "LEGEND's window is tighter than HARD's (0.18 s in: HARD yes, LEGEND no)")
    check(_fin_throw("HARD", True, 0.10) is True, "HARD: the CPU's finisher window is the same for the player's finisher")


def test_smarter_cpu() -> None:
    print("8. smarter CPU")
    wins = [D3.TUNING[lv]["counter_window"] for lv in D3.LEVELS]
    check(all(a > b for a, b in zip(wins, wins[1:])), f"the player's counter window narrows {wins}")
    sim, sfx, p1, cpu = _match("HARD")
    check(p1.diff_ctr_window == D3.TUNING["HARD"]["counter_window"] and p1.diff_guard_whiff > 0.0,
          "HARD: the player gets the narrow window and the whiff lock-out")
    tac = ensure_tactics(sim)
    cpu.x, cpu.y = p1.x + 80.0, p1.y
    tac.prev_guard = False
    tac.counter_cooldown = 0.0
    tac.counter_timer = 0.0
    tac.step(sim, 1.0 / 60.0, (0.0, 0.0), True, sfx)         # a guard tap with nothing coming
    check(tac.counter_cooldown >= p1.diff_guard_whiff - 1e-6, f"a whiffed guard tap locks the counter out ({tac.counter_cooldown:.2f} s)")
    import random
    from ai_brain import AIDecision
    cpu.proto_clock = 30.0
    cpu.proto_countered_at = [25.0, 27.0, 29.0]
    r = random.Random(3)
    swapped = sum(prototype.cpu_adapt(cpu, AIDecision(btn="A"), r).btn == "X" for _ in range(200))
    cpu.proto_countered_at = []
    plain = sum(prototype.cpu_adapt(cpu, AIDecision(btn="A"), r).btn == "X" for _ in range(200))
    check(swapped > 100 and plain == 0, f"countered 3 times, the CPU goes to the lock-up ({swapped}/200; uncountered {plain})")


def test_custom() -> None:
    print("10. CUSTOM level (D4): three dials blend between the levels")
    import tempfile
    keep = D3._settings_path
    tmp = Path(tempfile.mkdtemp()) / "game_settings.json"
    D3._settings_path = lambda: tmp
    try:
        check(D3.cycle("LEGEND") == D3.CUSTOM and D3.cycle(D3.CUSTOM) == "EASY", "CUSTOM sits after LEGEND in the cycle")
        at = lambda sk, ag, asst: D3.custom_tuning({"skill": sk, "aggression": ag, "assist": asst})
        for lv, (sk, ag, asst) in {"EASY": (0, 0, 100), "LEGEND": (100, 100, 0)}.items():
            t = at(sk, ag, asst)
            bad = [k for k in D3.SKILL_KNOBS + D3.AGGRESSION_KNOBS + D3.ASSIST_KNOBS
                   if abs(float(t[k]) - float(D3.TUNING[lv][k])) > 1e-6]
            check(not bad, f"dials at the {lv} end reproduce {lv} ({bad})")
        lo, hi = at(50, 50, 50), at(50, 50, 10)
        check(hi["human_zone"] < lo["human_zone"] and hi["act_gap"] == lo["act_gap"],
              "less assist narrows the player's windows, CPU skill unchanged")
        check(at(90, 50, 50)["cpu_counter"] > at(20, 50, 50)["cpu_counter"], "more skill: more CPU counters")
        check(at(50, 90, 50)["cpu_aggr"] > at(50, 10, 50)["cpu_aggr"], "more aggression: bigger moves")
        D3.save(D3.CUSTOM)
        D3.save_dials({"skill": 100, "aggression": 50, "assist": 0})
        check(D3.saved() == D3.CUSTOM and D3.normalize(D3.CUSTOM) == "LEGEND", "saved; base AI follows the skill dial")
        sim, _ = play3d.make_match("hogan", "bret", 7, headless=True, ai_difficulty=D3.CUSTOM)
        cpu = sim.wrestlers[1]
        check(D3.label(sim) == D3.CUSTOM and sim.ai_difficulty == "LEGEND", f"a match runs CUSTOM ({sim.ai_difficulty})")
        check(abs(cpu.diff_mash - D3.TUNING["LEGEND"]["mash"]) < 1e-6 and cpu.diff_gap == D3.TUNING["LEGEND"]["act_gap"],
              "the CPU gets the dialled knobs")
        D3.adjust_dial("skill", -1)          # one press left
        check(D3.load_dials()["skill"] == 90, "a dial steps by 10")
    finally:
        D3._settings_path = keep


def test_bench() -> None:
    print("9. expert-bot bench (win rates vs the plan's targets)")
    n = 24 if ENFORCE_TARGETS else 8
    res = DB.bench(D3.LEVELS if ENFORCE_TARGETS else ("EASY", "LEGEND"), n=n, verbose=True, seed0=500)
    e, l = res["EASY"], res["LEGEND"]
    check(e["win_rate"] >= 0.75, f"EASY: the bot wins most ({e['win_rate'] * 100:.0f} %)")
    check(l["win_rate"] <= 0.50, f"LEGEND: the bot loses most ({l['win_rate'] * 100:.0f} %)")
    check(l["per_match"]["bot_dmg"] > e["per_match"]["bot_dmg"],
          f"the CPU hurts the bot more at LEGEND ({l['per_match']['bot_dmg']} vs {e['per_match']['bot_dmg']} damage)")
    for lv, o in res.items():
        tgt = DB.TARGETS[lv]
        msg = f"{lv}: bot wins {o['win_rate'] * 100:.0f} % (target {tgt * 100:.0f} % +- 15)"
        if ENFORCE_TARGETS:
            check(abs(o["win_rate"] - tgt) <= 0.15, msg)
        else:
            print("  info  " + msg)


if __name__ == "__main__":
    print("Difficulty gate (D1-D5)")
    for fn in (test_knobs, test_finisher_button, test_taunt, test_throw_reversal, test_strike_counter,
               test_lockup, test_finisher_reversal, test_smarter_cpu, test_custom, test_bench):
        fn()
    if FAILS:
        print(f"\n{len(FAILS)} FAILED")
        sys.exit(1)
    print("\nALL DIFFICULTY GATES PASSED")
