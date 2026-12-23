"""Classic feel gate: the 3D game's default CLASSIC feel profile: a busy match at human speeds.

WRC23 moved it off the 2D game's arcade timings (0.25 s jabs, 0.42 s knockdowns, 0.5 s get-ups): the
bands below come from Fire Pro Wrestling D and WWF Attitude (docs/DREAMCAST_BEST_PRACTICES.md).

  1. feel_profile.apply("CLASSIC") swaps the tuning in; apply("METHODICAL") restores the original
     values exactly.
  2. CLASSIC strike lengths, walk speed, clock, get-up and throw speed are in the WRC23 bands.
  3. Seeded CPU matches under CLASSIC finish, and their measured pace (strike, get-up and throw
     lengths, share of the match spent walking) stays inside the WRC23 bands.
  4. A scripted human player: the mashed lock-up resolves at the 2D game's speed and throws the move,
     the finisher and taunt buttons work, and the kick-out needle escapes a pin.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["FPSPW_FEEL"] = "CLASSIC"

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pygame  # noqa: E402

pygame.init()

import feel_profile as FP  # noqa: E402
import sim_style as SS  # noqa: E402
import sim_grapple as SG  # noqa: E402
import sim_ai  # noqa: E402
import prototype  # noqa: E402
import play3d  # noqa: E402
from render3d import strike_library as SL  # noqa: E402

FAILS: list[str] = []


def check(ok: bool, what: str) -> None:
    print(("  ok    " if ok else "  FAIL  ") + what)
    if not ok:
        FAILS.append(what)


def test_profile_swap() -> None:
    print("1. profile swap")
    FP.apply(FP.METHODICAL)
    orig = (SS.SIM3D_WALK_SPEED, SS.SIM3D_TIME_SCALE, SS.SIM3D_DOWN_MULT, SG.THROW_TIME_SCALE, SL.TIME_SCALE,
            dict(sim_ai.ACT_GAP), prototype.SUPLEX_SLOW, SS.SIM3D_HITSTUN_MULT)
    check(orig[:5] == (150.0, 1.15, 1.70, 0.55, 1.15) and orig[7] == 1.35, f"METHODICAL has its own tuning {orig[:5]}")
    jab_m = SL.STRIKE_LIBRARY["jab"].duration_s
    FP.apply(FP.CLASSIC)
    check(FP.active() == FP.CLASSIC and SS.SIM3D_TIME_SCALE == 1.0 and 0.6 <= SG.THROW_TIME_SCALE <= 0.75 and SG.THROW_FULL_SHARE < 1.0,
          "CLASSIC: real-time clock, throws at three quarters of full weight")
    check(prototype.SUPLEX_SLOW == (), "CLASSIC: no slow motion on the suplex")
    check(SL.STRIKE_LIBRARY["jab"].duration_s < jab_m * 0.9, "CLASSIC: strikes shortened")
    FP.apply(FP.METHODICAL)
    back = (SS.SIM3D_WALK_SPEED, SS.SIM3D_TIME_SCALE, SS.SIM3D_DOWN_MULT, SG.THROW_TIME_SCALE, SL.TIME_SCALE,
            dict(sim_ai.ACT_GAP), prototype.SUPLEX_SLOW, SS.SIM3D_HITSTUN_MULT)
    check(back == orig, "METHODICAL restored exactly after CLASSIC")
    check(FP.normalize("nonsense") == FP.CLASSIC and FP.DEFAULT == FP.CLASSIC, "CLASSIC is the default profile")


def test_classic_values() -> None:
    print("2. CLASSIC values")
    FP.apply(FP.CLASSIC)
    lib = SL.STRIKE_LIBRARY
    jab, straight, hook, kick = (lib[k].duration_s for k in ("jab", "straight_punch", "right_hook", "front_kick"))
    check(0.28 <= jab <= 0.36, f"jab {jab:.3f} s")
    check(0.37 <= straight <= 0.46, f"straight {straight:.3f} s")
    check(0.45 <= hook <= 0.56, f"hook {hook:.3f} s")
    check(0.52 <= kick <= 0.64, f"front kick {kick:.3f} s")
    check(lib["jab"].contact_u * jab <= 0.15, f"jab connects by {lib['jab'].contact_u * jab * 60:.1f} frames")
    check(155.0 <= SS.SIM3D_WALK_SPEED <= 190.0, f"walk {SS.SIM3D_WALK_SPEED:.0f} px/s (WRC32: 1.4-1.75 m/s)")

    class W:
        damage, stamina = 0.0, 100.0
    fresh = SS.sim_getup_duration(W())
    W.damage, W.stamina = 100.0, 0.0
    spent = SS.sim_getup_duration(W())
    check(1.0 <= fresh <= 1.35 and 1.8 <= spent <= 2.4, f"get-up {fresh:.2f} s fresh, {spent:.2f} s spent")


def _run(seed: int, max_ticks: int = 30000):
    sim, sfx = play3d.make_match("hogan", "bret", seed, headless=True, cpu_only=True)
    for w in sim.wrestlers:
        if w.control == "P1":
            w.control = "CPU"
    runs = {}                                  # state -> [ticks per visit]
    cur = [None, None]
    n = [0, 0]
    total = 0
    for _ in range(max_ticks):
        sim.step_fixed_tick(sim.clock.tick + 1, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        sim.clock.tick += 1
        total += 1
        for i, w in enumerate(sim.wrestlers[:2]):
            s = str(w.state)
            if s != cur[i]:
                if cur[i] is not None:
                    runs.setdefault(cur[i], []).append(n[i])
                cur[i], n[i] = s, 0
            n[i] += 1
        if sim.match.is_victory:
            break
    return sim, runs, total


def test_matches() -> None:
    print("3. seeded CPU matches under CLASSIC")
    prototype.install()
    from render3d import sim_bridge as SB
    from render3d.live_rig import LIVE_DIR
    SB.LIVE_LEGENDS = {q.stem for q in LIVE_DIR.glob("*.npz")}
    prototype.allow_legends(SB.LIVE_LEGENDS)
    for seed in (11, 22, 33):
        sim, runs, total = _run(seed)
        mean = lambda s: (sum(runs[s]) / len(runs[s]) / 60.0) if runs.get(s) else 0.0   # noqa: E731
        walk = sum(runs.get("walk", ())) / (2.0 * total)
        check(sim.match.is_victory and 60.0 <= total / 60.0 <= 480.0, f"seed {seed}: finished in {total / 60.0:.0f} s")
        # which strikes a match uses sets this mean (WRC32: more clubs and hooks); their lengths are checked in part 1
        check(0.0 < mean("punch") <= 0.60, f"seed {seed}: punch {mean('punch'):.2f} s")
        check(0.0 < mean("kick") <= 0.65, f"seed {seed}: kick {mean('kick'):.2f} s, running kicks included")
        check(1.0 <= mean("getup") <= 1.7, f"seed {seed}: get-up {mean('getup'):.2f} s (was 0.57)")
        check(1.0 <= mean("down") <= 2.4, f"seed {seed}: down {mean('down'):.2f} s (was 0.4-0.7)")
        check(1.0 <= mean("throw_atk") <= 1.9, f"seed {seed}: throw {mean('throw_atk'):.2f} s (WRC32: the set-up blows are shorter)")
        check(walk <= 0.26, f"seed {seed}: walking {walk * 100:.0f} % of the match (was 31-33 %)")


def _step(sim, sfx, held=(0.0, 0.0, False)) -> None:
    sim.step_fixed_tick(sim.clock.tick + 1, held, (0.0, 0.0, False), sfx)
    sim.clock.tick += 1


def _human_match(seed: int, level: str | None = None):
    kw = {"ai_difficulty": level} if level else {}
    sim, sfx = play3d.make_match("hogan", "bret", seed, headless=True, **kw)
    for _ in range(30):
        _step(sim, sfx)
    p1, p2 = sim.wrestlers[:2]
    p2.ai_attack_cooldown = 99.0
    return sim, sfx, p1, p2


def test_mechanics() -> None:
    print("4. the 2D game's mechanics for a human player")
    import math
    FP.apply(FP.CLASSIC)
    # the 2D feel of a lock-up against a soft CPU (EASY: its push is half the player's credited 6 / s)
    times, landed = [], 0
    for seed in range(1, 9):
        sim, sfx, p1, p2 = _human_match(seed, "EASY")
        t_grab = None
        for t in range(900):
            d = math.hypot(p2.x - p1.x, p2.y - p1.y)
            mx, my = ((p2.x - p1.x) / d, (p2.y - p1.y) / d) if d > 95 else (0.0, 0.0)
            if str(p1.state) in ("idle", "walk") and d < 115 and t % 12 == 0:
                sim.push_edge("P1", "X", mx, my)
            if str(p1.state) == "grapple":
                t_grab = t if t_grab is None else t_grab
                if t % 6 == 0:
                    sim.push_edge("P1", "A", 0.0, 0.0)          # mashing at 10 presses a second
            _step(sim, sfx, (mx, my, False))
            if t_grab is not None and str(p1.state) != "grapple":
                times.append((t - t_grab) / 60.0)
                landed += str(p1.state) == "throw_atk"
                break
    check(len(times) == 8 and max(times) <= 1.2, f"mashed lock-up resolves in {max(times or [9]):.2f} s (2D 0.5-1.2; was ~2.3)")
    check(landed >= 7, f"winning the lock-up throws the move ({landed}/8)")
    # D2: against an even CPU, a lock-up still never drags - the bell settles it
    import prototype as PR
    import chain_wrestling as CW
    keep_cw, CW.ENABLED = CW.ENABLED, False          # the plain lock-up (holds have their own gate)
    longest = 0.0
    for seed in range(1, 7):
        sim, sfx, p1, p2 = _human_match(seed, "HARD")
        t_grab = None
        for t in range(900):
            d = math.hypot(p2.x - p1.x, p2.y - p1.y)
            mx, my = ((p2.x - p1.x) / d, (p2.y - p1.y) / d) if d > 95 else (0.0, 0.0)
            if str(p1.state) in ("idle", "walk") and d < 115 and t % 12 == 0:
                sim.push_edge("P1", "X", mx, my)
            g = next((i for i in sim.match.interactions if not i.done and i.kind == "grapple"), None)
            if g is not None and g.phase == "tie":
                t_grab = t if t_grab is None else t_grab
                if t % 5 == 0:
                    sim.push_edge("P1", "A", 0.0, 0.0)
            elif t_grab is not None:
                longest = max(longest, (t - t_grab) / 60.0)
                break
            _step(sim, sfx, (mx, my, False))
    CW.ENABLED = keep_cw
    check(0.0 < longest <= PR.MASH_TIMEOUT + 0.15, f"HARD: an even lock-up ends by the bell ({longest:.2f} s)")

    sim, sfx, p1, p2 = _human_match(5)
    p1.momentum = 100.0
    p2.x, p2.y = p1.x + 90.0, p1.y
    sim.push_edge("P1", "FIN", 0.0, 0.0)
    for _ in range(20):
        _step(sim, sfx)
    fin = [i for i in sim.match.interactions if not i.done and i.kind in ("grapple", "submission")]
    check(bool(fin) and p1.momentum == 0.0 and str(p1.state) in ("throw_atk", "sub_atk"),
          f"finisher button with a full meter: {p1.finisher_name} ({p1.state})")

    sim, sfx, p1, p2 = _human_match(6)
    sim.push_edge("P1", "TAUNT", 0.0, 0.0)
    for _ in range(12):
        _step(sim, sfx)
    check(p1.momentum >= 10.0, f"taunt button builds the SPECIAL meter (+{p1.momentum:.0f})")

    sim, sfx, p1, p2 = _human_match(7)
    p1.start_state("down")
    p2.x, p2.y = p1.x + 40.0, p1.y
    pinned = sim.match.try_pin(p2, p1, sfx)
    out = None
    for t in range(400):
        it = next((i for i in sim.match.interactions if not i.done and i.kind == "pin"), None)
        if it is None:
            out = t
            break
        if t > 20 and it.pin_lockout <= 0.0 and it.pin_zone_lo <= it.pin_cursor <= it.pin_zone_hi:
            sim.push_edge("P1", "A", 0.0, 0.0)
        _step(sim, sfx)
    check(pinned and out is not None and not sim.match.is_victory, "kick-out needle: a press in the green zone kicks out")

    os.environ["FPSPW_FEEL"] = FP.METHODICAL          # make_match applies the saved profile
    sim, sfx, p1, p2 = _human_match(5)
    p1.momentum = 100.0
    p2.x, p2.y = p1.x + 90.0, p1.y
    sim.push_edge("P1", "FIN", 0.0, 0.0)
    for _ in range(20):
        _step(sim, sfx)
    check(p1.momentum == 100.0 and str(p1.state) not in ("throw_atk", "sub_atk"), "METHODICAL: no finisher button (unchanged)")
    os.environ["FPSPW_FEEL"] = FP.CLASSIC


def _downed(seed: int = 5):
    sim, sfx, p1, p2 = _human_match(seed)
    for _ in range(20):
        _step(sim, sfx)
    p2.x, p2.y = p1.x + 95.0, p1.y
    p2.damage = 30.0
    p2.start_state("down")
    p2.down_duration = 4.0
    p2.down_prone = False
    for _ in range(3):
        _step(sim, sfx)
    return sim, sfx, p1, p2


def _seen(sim, sfx, p1, p2, ticks: int = 60):
    states, kinds = set(), set()
    for _ in range(ticks):
        _step(sim, sfx)
        states.add(str(p1.state))
        kinds.update((it.kind, str(getattr(it, "move_name", ""))) for it in sim.match.interactions if not it.done)
    return states, kinds


def test_ground_moves() -> None:
    print("5. the 2D game's buttons over a downed man")
    sim, sfx, p1, p2 = _downed()
    sim.handle_action(p1, "A", 0.0, 0.0, sfx)
    states, kinds = _seen(sim, sfx, p1, p2)
    check("pull_atk" in states and "grapple" in states and any(k == "grapple" for k, _ in kinds),
          "A pulls him up straight into a lock-up")
    for btn, sx, sy, want in (("B", 0.0, 0.0, "stomp"), ("B", 1.0, 0.0, "knee_drop"), ("B", 0.0, 1.0, "elbow_drop"),
                              ("Y", 0.0, 0.0, "elbow_drop"), ("Y", 0.0, -1.0, "fist_drop"), ("Y", 1.0, 0.0, "leg_drop")):
        sim, sfx, p1, p2 = _downed()
        d0 = p2.damage
        sim.handle_action(p1, btn, sx, sy, sfx)
        states, _ = _seen(sim, sfx, p1, p2, 70)
        check(want in states and p2.damage > d0, f"{btn} stick ({sx:+.0f},{sy:+.0f}) -> {want}, and it hurts ({p2.damage - d0:.1f})")
    sim, sfx, p1, p2 = _downed()
    sim.handle_action(p1, "X", 0.0, -1.0, sfx)
    states, kinds = _seen(sim, sfx, p1, p2, 20)
    check("sub_atk" in states and any(k == "submission" for k, _ in kinds) and p1.momentum < 100.0,
          f"X + up: a wear-down hold ({sorted(m for k, m in kinds if k == 'submission')})")
    sim, sfx, p1, p2 = _downed()
    sim.handle_action(p1, "X", 0.0, 0.0, sfx)
    states, kinds = _seen(sim, sfx, p1, p2, 20)
    check("pin_atk" in states, "X alone still pins")
    os.environ["FPSPW_FEEL"] = FP.METHODICAL
    sim, sfx, p1, p2 = _downed()
    sim.handle_action(p1, "A", 0.0, 0.0, sfx)
    states, kinds = _seen(sim, sfx, p1, p2, 30)
    check("stomp" in states and "pull_atk" not in states, "METHODICAL: A over a downed man is still the stomp")
    sim, sfx, p1, p2 = _downed()
    sim.handle_action(p1, "X", 0.0, -1.0, sfx)
    states, kinds = _seen(sim, sfx, p1, p2, 20)
    check("pin_atk" in states, "METHODICAL: X + up is still the pin")
    os.environ["FPSPW_FEEL"] = FP.CLASSIC


def test_difficulty() -> None:
    print("6. difficulty levels")
    import difficulty3d as D3
    import sim_grapple as SGR
    from play3d import make_match
    sim, sfx, p1, p2 = _human_match(5)
    base = (p1.sim_dmg_scale, p2.sim_dmg_scale)
    check(sim.ai_difficulty == "NORMAL" and p2.diff_gap == D3.TUNING["NORMAL"]["act_gap"]
          and p1.diff_gap == 1.0, "NORMAL is the default, and only the CPU is scaled")
    seen = {}
    for lvl in D3.LEVELS:
        D3.apply(sim, lvl)
        seen[lvl] = (p1.sim_dmg_scale / base[0], p2.sim_dmg_scale / base[1], p2.diff_gap,
                     SGR.success_chance("strong", p1, p2), D3.zone_scale(p2, p1), D3.zone_scale(p1, p2), D3.mash_mult(lvl))
    order = [seen[l] for l in D3.LEVELS]
    rising = lambda i: all(a[i] < b[i] for a, b in zip(order, order[1:]))
    falling = lambda i: all(a[i] > b[i] for a, b in zip(order, order[1:]))
    check(rising(0) and falling(1), "harder: the player takes more damage and deals less")
    check(falling(2) and rising(6), "harder: the CPU acts sooner and mashes faster")
    check(falling(3), f"harder: the player's moves are blocked more ({[round(o[3], 2) for o in order]})")
    check(falling(4) and rising(5), "harder: the player's kick-out window shrinks, the CPU's grows")
    D3.apply(sim, "NORMAL")
    check((p1.sim_dmg_scale, p2.sim_dmg_scale) == base, "back to NORMAL restores the damage scales exactly")
    cs, _ = make_match("hogan", "bret", seed=5, headless=True, cpu_only=True, ai_difficulty="LEGEND")
    for w in cs.wrestlers:
        w.control = "CPU"
    D3.apply(cs, "LEGEND")
    check(all(w.sim_dmg_scale == w.diff_base_dmg_scale and w.diff_gap == 1.0 for w in cs.wrestlers)
          and cs.ai_difficulty == "LEGEND", "CPU vs CPU: no damage or pace scaling at any level")


def test_signature_finishers() -> None:
    print("7. signature finishers")
    import roster
    from moves import MOVE_DEFS
    prototype.register_signature_finishers()
    missing = [r["id"] for r in roster.FULL_ROSTER if r.get("finisher_type") != "submission"
               and MOVE_DEFS.get(r["finisher"], {}).get("tier") is None]
    check(not missing, f"every impact finisher has a move definition ({missing})")
    check(roster.ROSTER_BY_ID["danroman"]["name"] == "DAN ROMAN", "Dan Roman is in the roster")
    sim, sfx, p1, p2 = _human_match(5)
    sim2, sfx2 = play3d.make_match("danroman", "razor", 5, headless=True)
    a, b = sim2.wrestlers[:2]
    for _ in range(30):
        _step(sim2, sfx2)
    b.ai_attack_cooldown = 99.0
    a.momentum = 100.0
    b.x, b.y, b.damage = a.x + 90.0, a.y, 70.0
    sim2.push_edge("P1", "FIN", 0.0, 0.0)
    seen = set()
    for _ in range(240):
        _step(sim2, sfx2)
        seen.update(str(it.move_name) for it in sim2.match.interactions if it.kind == "grapple" and it.phase == "throw")
    check("ROMAN POWERBOMB" in seen and b.damage > 74.0, f"Dan Roman's finisher plays and hurts ({seen}, {b.damage:.1f})")


if __name__ == "__main__":
    test_profile_swap()
    test_classic_values()
    test_matches()
    test_mechanics()
    test_ground_moves()
    test_difficulty()
    test_signature_finishers()
    FP.apply(FP.METHODICAL)
    print()
    if FAILS:
        print(f"CLASSIC FEEL GATE: {len(FAILS)} FAILED")
        for f in FAILS:
            print("   -", f)
        sys.exit(1)
    print("CLASSIC FEEL GATE: ALL PASSED")
