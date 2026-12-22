"""WRC5.5 gate: the rules, one played scenario each, in headless 3D matches.

  DQ              a weapon shot with the ref watching: a warning, then a DQ; none in No DQ
  count-out       a man left outside loses by count-out in a singles match; never in No DQ
  rope breaks     a pin or a hold on a man by the ropes is broken, and doesn't end the match
  tags            the legal man tags his partner in at his corner; no tag away from it
  eliminations    a Survivor Series pin eliminates one man and the match goes on; a Rumble
                  man thrown over the top is out
  falls anywhere  a pin on the floor counts in Falls Count Anywhere, not in a singles match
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


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def _step(sim, sfx, n):
    for _ in range(int(n)):
        if getattr(sim.match, "is_victory", False):
            return
        sim.step_fixed_tick(sim.clock.tick + 1, (0, 0, False), (0, 0, False), sfx)
        sim.clock.tick += 1


def _match(mode, p1="bret", p2="hbk"):
    import play3d
    sim, sfx = play3d.make_match(p1, p2, 51, headless=True, mode=mode, cpu_only=False,
                                 rumble_size=10, rumble_max_active=4)
    _step(sim, sfx, 200)
    for _ in range(300):                     # WRC23: let a throw under way finish (they take longer now)
        if not sim.match.interactions:
            break
        _step(sim, sfx, 1)
    for w in sim.wrestlers:
        w.control = "P2"                     # nobody moves unless the scenario moves them
    return sim, sfx


def _reason(sim) -> str:
    return str(getattr(sim.match.telemetry, "finish_reason", "") or "")


def _floor(sim, w, side=1.0):
    from sim_style import CENTER_X, CENTER_Y, APRON_HALF
    w.outside_ring = True
    w.ring_zone = "floor"
    w.x, w.y = CENTER_X, CENTER_Y + side * (APRON_HALF + 70.0)


def _pin_until_done(sim, sfx, actor, victim, ticks=60 * 6, covers=1):
    """Cover a beaten man. A CPU at 100 damage still kicks out about 1 time in 8, so a scenario
    about whether a fall counts may cover him again (covers > 1)."""
    ok, it = False, None
    spots = [(w, w.x, w.y, w.outside_ring) for w in (actor, victim)]
    for _ in range(covers):
        for w, x, y, out in spots:       # a kick-out knocks them apart: set the cover up again
            w.x, w.y, w.outside_ring = x, y, out
        victim.start_state("down")
        victim.down_duration = 30.0
        victim.damage = 100.0
        actor.start_state("idle")
        victim.dropkick_bump = False      # (at one seed he was down off his own dropkick: no cover)
        ok = sim.match.try_pin(actor, victim, sfx)
        it = sim.match.active_pin_or_sub()
        _step(sim, sfx, ticks)
        if not ok or sim.match.is_victory or getattr(victim, "role", "") == "eliminated":
            break
    return ok, it


def main() -> int:
    import match_harness
    match_harness.setup()
    import prototype as PR
    from sim_style import CENTER_X, CENTER_Y

    print("[1/6] DQ")
    for mode, want_dq in (("singles", True), ("nodq", False)):
        sim, sfx = _match(mode)
        a, b = sim.wrestlers[:2]
        _floor(sim, a)
        a.start_state("idle")
        sim.handle_action(a, "X", 0, 0, sfx)
        _step(sim, sfx, 10)
        _floor(sim, b)
        b.x = a.x + 50.0
        b.start_state("idle")
        for _ in range(2):
            a.start_state("idle")
            sim.handle_action(a, "A", 1, 0, sfx)
            _step(sim, sfx, 12)
        got = _reason(sim) == "dq"
        check(got == want_dq, f"{mode}: two chair shots {'DQ' if want_dq else 'no DQ'} ({_reason(sim) or 'match on'})")

    print("[2/6] Count-out")
    for mode, want in (("singles", True), ("nodq", False)):
        sim, sfx = _match(mode)
        a, b = sim.wrestlers[:2]
        _floor(sim, b)
        b.start_state("down")
        b.down_duration = 60.0
        a.x, a.y = CENTER_X, CENTER_Y
        _step(sim, sfx, 60 * 40)
        got = _reason(sim) == "countout"
        check(got == want, f"{mode}: a man left outside {'is counted out' if want else 'is never counted out'} "
                           f"({_reason(sim) or 'match on'})")

    print("[3/6] Rope breaks")
    sim, sfx = _match("singles")
    a, b = sim.wrestlers[:2]
    ring = sim.ring
    lo, hi = ring.bounds_at_y(CENTER_Y)
    b.x, b.y = hi - 12.0, CENTER_Y
    a.x, a.y = b.x - 30.0, CENTER_Y
    ok, it = _pin_until_done(sim, sfx, a, b)
    check(ok and not sim.match.is_victory and it is not None and it.done,
          "a pin on a man by the ropes is broken and the match goes on")
    sim, sfx = _match("singles")
    a, b = sim.wrestlers[:2]
    b.x, b.y = hi - 12.0, CENTER_Y
    b.start_state("down")
    b.down_duration = 30.0
    b.damage = 100.0
    a.x, a.y = b.x - 30.0, CENTER_Y
    a.start_state("idle")                    # (WRC15.1: at some seeds he was still getting up)
    ok = PR.ground_hold(sim, a, b, sfx)
    _step(sim, sfx, 60 * 8)
    check(ok and not sim.match.is_victory, "a hold on a man by the ropes is broken")

    print("[4/6] Tags")
    import main as M
    sim, sfx = _match("tag", "hawk", "ax")
    legal = next(w for w in sim.wrestlers if getattr(w, "is_legal", False) and w.team_id == 0)
    partner = next(w for w in sim.wrestlers if w.team_id == 0 and w is not legal)
    legal.tag_cooldown = 0.0
    legal.x, legal.y = CENTER_X, CENTER_Y
    legal.start_state("idle")
    away = M.near_own_tag_corner(legal)
    check(not away, "away from his corner, no tag")
    cx, cy = M.TAG_CORNER_IN[legal.team_id]          # the 3D ring's corner (set when the 3D layout loads)
    legal.x, legal.y = cx + (20.0 if legal.team_id == 0 else -20.0), cy + 20.0
    tagged = M.near_own_tag_corner(legal) and M.execute_tag(legal, partner, "AUTO", sim.match, sfx, sim.crowd_fx, sim.callouts)
    check(bool(tagged) and partner.is_legal and not legal.is_legal, "at his corner, the tag swaps the legal man")

    print("[5/6] Eliminations")
    sim, sfx = _match("survivor", "hawk", "ax")
    mm = sim.mode3d.multiman
    act = mm.active_fighters(sim)
    a, b = act[0], next(w for w in act[1:] if w.team_id != act[0].team_id)
    a.x, a.y, b.x, b.y = CENTER_X - 20.0, CENTER_Y, CENTER_X + 20.0, CENTER_Y
    n0 = len([w for w in sim.wrestlers if getattr(w, "role", "active") != "eliminated"])
    ok, _it = _pin_until_done(sim, sfx, a, b, covers=4)
    n1 = len([w for w in sim.wrestlers if getattr(w, "role", "active") != "eliminated"])
    check(ok and n1 == n0 - 1 and not sim.match.is_victory,
          f"Survivor Series: a pin eliminates one man and the match goes on ({n0} -> {n1})")
    sim, sfx = _match("rumble", "hawk", "ax")
    rm = sim.rumble
    act = [w for w in sim.wrestlers if getattr(w, "role", "") == "active" and not w.outside_ring]
    a, b = act[0], act[1]
    lo, hi = sim.ring.bounds_at_y(CENTER_Y)
    b.x, b.y = hi - 14.0, CENTER_Y
    a.x, a.y = b.x - 34.0, CENTER_Y
    b.damage = 100.0
    b.start_state("idle")
    started = rm.try_start_rope_elim(a, b, sim.ring, sfx, match=sim.match)
    for _ in range(60 * 6):
        if sim.match.is_busy(a):
            sim.handle_action(a, "A", 0, 0, sfx)
        _step(sim, sfx, 1)
    gone = getattr(b, "role", "") not in ("active",) or b.outside_ring
    check(started and gone, f"Royal Rumble: thrown over the top is out (role {getattr(b, 'role', '?')})")

    print("[6/6] Falls count anywhere")
    for mode, want in (("fca", True), ("singles", False)):
        sim, sfx = _match(mode)
        a, b = sim.wrestlers[:2]
        _floor(sim, a)
        _floor(sim, b)
        a.x, b.x = CENTER_X - 20.0, CENTER_X + 20.0
        ok, _it = _pin_until_done(sim, sfx, a, b, covers=4)
        won = sim.match.is_victory and _reason(sim) == "pinfall"
        check(won == want, f"{mode}: a pin on the floor {'counts' if want else 'is not allowed'} "
                           f"(cover {ok}, {_reason(sim) or 'match on'})")

    print(f"\nWRC5 RULES GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
