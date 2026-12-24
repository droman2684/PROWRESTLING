"""WRC39 gate: no slow motion on finishers, and comebacks that turn a match (match_flow, combat_tactics).

  speed      a finisher lands at full speed, and its banner starts no replay
  rules      a beating brings a comeback once the man is free, and not before; answering back uses it up; it is
             not repeated before COMEBACK_REST_S; light blows do not daze him, a big move ends it
  matches    24 seeded CPU singles: comebacks happen, the man making one gives more than he takes, control
             changes hands more often than the 8.6 times a match it did before, one-sided stretches are shorter
"""
from __future__ import annotations

import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]
STILL = (0.0, 0.0, False)
FAILS: list[str] = []


def check(ok: bool, msg: str) -> None:
    print(("  PASS " if ok else "  FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


def _match(i: int, seed: int = 3000):
    import match_harness as H
    H.setup()
    import play3d
    from combat_tactics import ensure_tactics
    a, b = H.MATCHUPS[i % len(H.MATCHUPS)]
    sim, sfx = play3d.make_match(a, b, seed + i, headless=True, mode="singles", ai_difficulty="NORMAL", cpu_only=True)
    for w in sim.wrestlers:
        w.control = "CPU"
    return sim, sfx, ensure_tactics(sim)


def play(i: int) -> dict:
    import match_flow as MF
    sim, sfx, tac = _match(i)
    W = sim.wrestlers[:2]
    dmg, run, worst, ctrl, swings, surges, was = [0.0, 0.0], [0.0, 0.0], 0.0, None, 0, 0, [False, False]
    gives = takes = 0.0
    t = 0
    while t < 60 * 60 * 12 and not sim.match.is_victory:
        sim.step_fixed_tick(sim.clock.tick + 1, STILL, STILL, sfx)
        sim.clock.tick += 1
        tac.step(sim, 1 / 60, (0, 0), False, sfx)
        t += 1
        up = [MF.surging(w) for w in W]
        for k in (0, 1):
            surges += up[k] and not was[k]
            x = float(W[k].damage) - dmg[k]
            dmg[k] = float(W[k].damage)
            if x > 0.2:
                run[k] += x
                run[1 - k] = max(0.0, run[1 - k] - x)
                worst = max(worst, run[k])
                if run[k] >= 8.0 and ctrl != 1 - k:
                    swings += ctrl is not None
                    ctrl = 1 - k
                gives += x * (was[1 - k] and not was[k])
                takes += x * (was[k] and not was[1 - k])
        was = up
    return dict(decided=bool(sim.match.is_victory), minutes=t / 3600, swings=swings, worst=worst, surges=surges, gives=gives, takes=takes)


def rules() -> None:
    import match_flow as MF
    import sim_grapple as SG
    from render3d.replay3d import InstantReplay3D
    sim, sfx, tac = _match(0)
    a, b = sim.wrestlers[:2]

    class It:
        done, kind, phase, winner, move_name, timer = False, "grapple", "throw", a, a.finisher_name, 1.0
    keep = sim.match.interactions
    sim.match.interactions = [It()]
    check(all(SG.presentation_time_scale(sim) == 1.0 for It.timer in (0.2, 0.6, 1.0, 1.4)), "speed: a finisher runs at full speed")
    sim.match.interactions = keep
    rep = InstantReplay3D(enabled=True)
    rep.buf.extend([None] * 60)
    sim.match.flash_banner(f"{a.name} HITS THE {a.finisher_name} FINISHER!!", 1.5)
    check(not rep.maybe_trigger_from_sim(sim, 1 / 60), "speed: a finisher starts no slow-motion replay")

    for w in (a, b):
        w.proto_clock = 100.0
        w.start_state("idle")
    MF.took(a, b, MF.BEATEN - 1.0)
    check(not MF.comeback_due(a), "rules: not before he has taken a beating")
    MF.took(b, a, 6.0)
    MF.took(a, b, 4.0)
    check(not MF.comeback_due(a), "rules: answering back uses it up")
    MF.took(a, b, 8.0)
    check(not MF.comeback_due(a), "rules: nor while he is fresh")
    a.damage = MF.BEATEN_FROM + 5.0
    tac.prev_dmg[id(a)] = a.damage
    check(MF.comeback_due(a) and not MF.comeback_due(b), "rules: a beating brings it on")
    a.start_state("down")
    tac.step(sim, 1 / 60, (0, 0), False, sfx)
    check(not MF.surging(a), "rules: not while he is down")
    a.start_state("idle")
    tac.step(sim, 1 / 60, (0, 0), False, sfx)
    check(MF.surging(a) and tac.comeback_timer[id(a)] > 0.0, "rules: he fires up once he is free")
    a.start_state("dizzy")
    tac.step(sim, 1 / 60, (0, 0), False, sfx)
    check(a.state == "idle", "rules: a light blow does not daze him")
    MF.spend(b, a)
    tac.step(sim, 1 / 60, (0, 0), False, sfx)
    check(not MF.surging(a) and tac.comeback_timer[id(a)] == 0.0, "rules: a big move ends it")
    MF.took(a, b, 60.0)
    check(not MF.comeback_due(a), "rules: no second one straight away")
    a.proto_clock += MF.COMEBACK_REST_S + 1.0
    check(MF.comeback_due(a), "rules: he can have another later")


def ropes_and_tags() -> None:
    """WRC39.4: a CPU does not run the ropes for ever past a man standing still; an all-CPU tag stays all-CPU."""
    import main as M
    import play3d
    from combat_tactics import ensure_tactics
    sim, sfx = play3d.make_match("undertaker", "bret", 7, headless=True, mode="singles")
    a, b = sim.wrestlers[:2]
    tac = ensure_tactics(sim)
    a.x, a.y, b.x, b.y = 404.0, 89.0, 409.0, 260.0
    b.start_state("rope_rebound")
    b.rope_vec, b.rope_dir, b.rope_speed_mult = (0.967, -0.256), 1.0, 0.84
    on_ropes = 0
    while on_ropes < 1200 and b.state in ("rope_run", "rope_brace", "rope_rebound"):
        a.x, a.y = 404.0, 89.0
        sim.step_fixed_tick(sim.clock.tick + 1, (0, 0, False), (0, 0, False), sfx)
        sim.clock.tick += 1
        tac.step(sim, 1 / 60, (0, 0), False, sfx)
        on_ropes += 1
    check(on_ropes < 300, f"ropes: a CPU stops running them past a man standing still ({on_ropes / 60:.1f} s)")
    sim, sfx = play3d.make_match("hogan", "bret", 7, headless=True, mode="tag", cpu_only=True)
    for w in sim.wrestlers:
        w.control = "CPU"
    out = sim.wrestlers[0]
    ok = M.execute_tag(out, M.get_partner(out, sim.wrestlers), sim.tag_control_mode, sim.match, sfx, sim.crowd_fx, sim.callouts)
    check(ok and all(w.control == "CPU" for w in sim.wrestlers), "tags: an all-CPU match stays all-CPU after one")


def main() -> int:
    rules()
    ropes_and_tags()
    with ProcessPoolExecutor(min(6, os.cpu_count() or 2)) as ex:
        R = list(ex.map(play, range(24)))
    m = {k: sum(r[k] for r in R) / len(R) for k in R[0]}
    check(m["decided"] == 1.0, "matches: every match is decided")
    check(1.5 <= m["surges"] <= 7.0, f"matches: {m['surges']:.1f} comebacks a match (1.5 to 7)")
    check(m["gives"] > 1.4 * m["takes"], f"matches: the man coming back gives {m['gives']:.1f} damage and takes {m['takes']:.1f} (> 1.4x)")
    check(m["swings"] >= 10.0, f"matches: control changes hands {m['swings']:.1f} times (>= 10; it was 8.6)")
    check(m["worst"] <= 46.0, f"matches: the longest one-sided stretch is {m['worst']:.0f} damage (<= 46; it was 52)")
    check(m["minutes"] <= 5.5, f"matches: {m['minutes']:.1f} minutes on average (<= 5.5; it was 4.1)")
    print(f"WRC39 GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
