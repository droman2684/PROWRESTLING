"""Chain wrestling gate (C1-C4): holds, hold-to-hold transitions, counters of counters, the CPU too.

  1. A close lock-up settled at the bell becomes a hold, picked by the button (A = side headlock).
  2. The holder: Y changes to the follow-up hold; A finishes with the hold's move when in control,
     and the man in the hold slips it when the holder has lost control.
  3. The man in the hold: GUARD on the beat reverses into his own hold; off the beat it locks
     reversals out; mashing to the bottom of the bar fights out.
  4. Chains end: each reversal narrows the window, and the third goes to the man with more momentum.
  5. Throw reversals can be reversed once more, in a shorter window (C3), and no further.
  6. The CPU holds and reverses too: a CPU holder finishes or changes hold on its own; a CPU in a
     hold reverses on the beat at its level's odds (more on LEGEND than EASY).
  7. Full matches on HARD with the expert bot still finish, and holds happen in them.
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

import chain_wrestling as CW  # noqa: E402
import play3d  # noqa: E402
import prototype  # noqa: E402

FAILS: list[str] = []


def check(ok: bool, what: str) -> None:
    print(("  ok    " if ok else "  FAIL  ") + what)
    if not ok:
        FAILS.append(what)


def _tick(sim, sfx, guard: bool = False, mx: float = 0.0, my: float = 0.0) -> None:
    sim.step_fixed_tick(sim.clock.tick + 1, (mx, my, guard), (0.0, 0.0, False), sfx)
    sim.clock.tick += 1


def _tie(level: str = "HARD", seed: int = 3, p1: str = "hogan", p2: str = "bret"):
    """A real lock-up between the human (P1) and the CPU, frozen at its start."""
    sim, sfx = play3d.make_match(p1, p2, seed, headless=True, ai_difficulty=level)
    me, cpu = sim.wrestlers[:2]
    for _ in range(30):
        _tick(sim, sfx)
    cpu.ai_attack_cooldown = 99.0
    for t in range(600):
        g = next((i for i in sim.match.interactions if not i.done and i.kind == "grapple"), None)
        if g is not None and g.phase == "tie":
            _tick(sim, sfx)                         # one tick so the tie's context is set
            return sim, sfx, me, cpu, g
        d = math.hypot(cpu.x - me.x, cpu.y - me.y)
        ux, uy = (cpu.x - me.x) / d, (cpu.y - me.y) / d
        if str(me.state) in ("idle", "walk") and d < 115 and t % 12 == 0:
            sim.push_edge("P1", "X", ux, uy)
        _tick(sim, sfx, mx=ux if d > 95 else 0.0, my=uy if d > 95 else 0.0)
    raise RuntimeError("no lock-up")


def _hold(level="HARD", seed=3, holder_is_me=True, name="SIDE HEADLOCK"):
    sim, sfx, me, cpu, g = _tie(level, seed)
    h, v = (me, cpu) if holder_is_me else (cpu, me)
    CW.start_hold(g, h, v, name, sfx, sim.match)
    return sim, sfx, me, cpu, g


def _to_window(sim, sfx, g) -> None:
    for _ in range(200):
        if g.proto_hold is None or CW.window_open(g.proto_hold):
            return
        _tick(sim, sfx)


def test_entry() -> None:
    print("1. a close lock-up becomes a hold")
    sim, sfx, me, cpu, g = _tie("HARD", 5)
    g.proto_mash = 0.40                              # the player edges it ...
    g.proto_last[id(me)] = "A"                       # ... pressing A
    g.sim_tie_t = prototype.MASH_TIMEOUT             # and the bell goes
    prototype.mash_update(g, 1.0 / 60.0, sfx, sim.match, None, __import__("sim_grapple"))
    h = getattr(g, "proto_hold", None)
    check(h is not None and h["name"] == "SIDE HEADLOCK" and h["holder"] is me,
          f"A at the bell -> {None if h is None else h['name']} by {None if h is None else h['holder'].name}")
    check(g.phase == "tie" and not g.done, "the hold runs inside the lock-up (the game sees a long tie-up)")


def test_holder() -> None:
    print("2. the holder")
    sim, sfx, me, cpu, g = _hold()
    cpu.ai_attack_cooldown = 99.0
    sim.push_edge("P1", "Y", 0.0, 0.0)
    _tick(sim, sfx)
    check(g.proto_hold is not None and g.proto_hold["name"] == CW.HOLDS["SIDE HEADLOCK"]["next"],
          f"Y changes hold: {g.proto_hold and g.proto_hold['name']}")
    g.proto_hold["ctrl"] = 0.2
    sim.push_edge("P1", "A", 0.0, 0.0)
    _tick(sim, sfx)
    check(g.proto_hold is not None and g.proto_hold["ctrl"] > 0.2, "A mashes for control (the hold stays on)")
    g.proto_hold["ctrl"] = 0.5
    sim.push_edge("P1", "B", 0.0, 0.0)
    _tick(sim, sfx)
    want = CW.HOLDS["FRONT FACELOCK"]["exits"]["B"]
    check(g.proto_hold is None and g.phase == "throw" and g.winner is me and g.move_name == want,
          f"B in control finishes with {g.move_name} (want {want})")
    sim, sfx, me, cpu, g = _hold()
    g.proto_hold["ctrl"] = -0.4
    sim.push_edge("P1", "B", 0.0, 0.0)
    _tick(sim, sfx)
    check(g.phase == "throw" and g.winner is cpu, f"out of control, he slips it: {g.winner.name} - {g.move_name}")


def test_victim() -> None:
    print("3. the man in the hold")
    sim, sfx, me, cpu, g = _hold(holder_is_me=False)
    cpu.diff_hold_counter = 0.0
    g.proto_hold["cpu_act_at"] = 99.0
    _to_window(sim, sfx, g)
    _tick(sim, sfx, guard=True)
    h = g.proto_hold
    check(h is not None and h["holder"] is me and h["chain"] == 1 and h["name"] == CW.HOLDS["SIDE HEADLOCK"]["counter"],
          f"GUARD on the beat reverses: {h and h['holder'].name} - {h and h['name']} (chain {h and h['chain']})")
    sim, sfx, me, cpu, g = _hold(holder_is_me=False)
    g.proto_hold["cpu_act_at"] = 99.0
    h0 = g.proto_hold
    while not (h0["t"] >= CW.BEAT * 0.5 and CW.BEAT - CW.window_len(h0) - 0.25 <= h0["t"] % CW.BEAT < CW.BEAT - CW.window_len(h0) - 0.15):
        _tick(sim, sfx)                              # just before the beat ...
    _tick(sim, sfx, guard=True)                      # ... a guard off the beat
    _tick(sim, sfx)
    _to_window(sim, sfx, g)
    _tick(sim, sfx, guard=True)
    check(g.proto_hold is not None and g.proto_hold["holder"] is cpu,
          "a guard off the beat locks the reversal out (the next beat's press is ignored)")
    sim, sfx, me, cpu, g = _hold("EASY", holder_is_me=False, seed=7)
    g.proto_hold["cpu_act_at"] = 99.0
    cpu.diff_hold_counter = 0.0
    out = None
    keep, CW.HOLD_MAX = CW.HOLD_MAX, 99.0              # let it run until the bar decides it
    try:
        for t in range(600):
            if t % 5 == 0:
                sim.push_edge("P1", "A", 0.0, 0.0)
            _tick(sim, sfx)
            if g.proto_hold is None:
                out = g.sim_result
                break
    finally:
        CW.HOLD_MAX = keep
    check(out == "stalemate", f"mashing to the bottom of the bar fights out ({out})")


def test_chain_end() -> None:
    print("4. chains end")
    sim, sfx, me, cpu, g = _hold(holder_is_me=False)
    cpu.diff_hold_counter = 0.0
    w0 = CW.window_len(g.proto_hold)
    g.proto_hold["chain"] = 1
    w1 = CW.window_len(g.proto_hold)
    check(w1 < w0, f"each reversal narrows the beat ({w0:.3f} -> {w1:.3f} s)")
    g.proto_hold["chain"] = CW.CHAIN_MAX - 1
    g.proto_hold["cpu_act_at"] = 99.0
    me.momentum, cpu.momentum = 80.0, 20.0
    _to_window(sim, sfx, g)
    _tick(sim, sfx, guard=True)
    check(g.proto_hold is None and g.phase == "throw" and g.winner is me,
          f"the third reversal goes to the man with more momentum ({g.winner.name}: {g.move_name})")


def test_reversal_depth() -> None:
    print("5. reversing a reversal")
    sim, sfx, me, cpu, g = _tie("HARD", 9)
    g.proto_hold = None
    g.winner, g.loser = me, cpu
    g.start_throw("BODY SLAM", sfx, sim.match, whip_dir=0.0, callouts=None, allow_reverse=False, input_btn="A")
    g.timer = 0.10
    g.__dict__["proto_cpu_rev"] = (False, 9.0)
    ok1 = prototype.try_lift_reversal(g, cpu, sfx)
    g.timer = 0.10
    ok2 = prototype.try_lift_reversal(g, me, sfx)
    g.timer = 0.10
    ok3 = prototype.try_lift_reversal(g, cpu, sfx)
    check(ok1 and ok2 and not ok3, f"reversed, reversed back, then no further ({ok1}, {ok2}, {ok3})")
    check(prototype.LIFT_REVERSAL_WINDOW_S * prototype.REVERSAL_DEPTH_SHRINK < prototype.LIFT_REVERSAL_WINDOW_S,
          "the re-reversal window is shorter")


def test_cpu() -> None:
    print("6. the CPU holds and reverses too")
    sim, sfx, me, cpu, g = _hold(holder_is_me=False)
    cpu.diff_hold_counter = 0.0
    acted = None
    for _ in range(int(60 * (CW.HOLD_MAX + 1))):
        _tick(sim, sfx)
        if g.proto_hold is None or g.proto_hold["name"] != "SIDE HEADLOCK":
            acted = "throw" if g.proto_hold is None else "transition"
            break
    check(acted in ("throw", "transition"), f"a CPU holder finishes or changes hold on its own ({acted})")
    rates = {}
    for lv in ("EASY", "LEGEND"):
        rev = tries = 0
        for sd in range(12):
            sim, sfx, me, cpu, g = _hold(lv, sd, holder_is_me=True)
            g.proto_hold["cpu_act_at"] = 99.0
            for _ in range(int(60 * 2.2)):
                h = g.proto_hold
                if h is None:
                    break
                h["ctrl"] = 0.3                      # keep the bar steady: only the beat matters here
                _tick(sim, sfx)
                if g.proto_hold is not None and g.proto_hold["holder"] is cpu:
                    rev += 1
                    break
            tries += 1
        rates[lv] = rev / tries
    check(rates["LEGEND"] > rates["EASY"], f"a CPU in a hold reverses more on LEGEND ({rates})")


def test_matches() -> None:
    print("7. full matches with holds (HARD)")
    holds = finished = 0
    import collections
    names = collections.Counter()
    for i in range(6):
        a, b = DB.MATCHUPS[i]
        cap = {}
        orig = play3d.make_match

        def mm(*args, **kw):
            sim, sfx = orig(*args, **kw)
            cap["sim"] = sim
            return sim, sfx
        play3d.make_match = mm
        try:
            r = DB.play_match("HARD", 900 + i, a, b, max_seconds=1200.0)   # WRC30: even fights run past 7 min
        finally:
            play3d.make_match = orig
        finished += r.bot_won is not None
        for e in cap["sim"].match.sim_log:
            if e.get("kind") == "hold":
                holds += 1
                names[e["hold"]] += 1
    check(finished == 6, f"every match finishes ({finished}/6)")
    check(holds >= 3, f"holds happen ({holds} in 6 matches: {dict(names)})")


if __name__ == "__main__":
    print("Chain wrestling gate (C1-C4)")
    for fn in (test_entry, test_holder, test_victim, test_chain_end, test_reversal_depth, test_cpu, test_matches):
        fn()
    if FAILS:
        print(f"\n{len(FAILS)} FAILED")
        sys.exit(1)
    print("\nALL CHAIN WRESTLING GATES PASSED")
