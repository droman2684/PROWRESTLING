"""WRC22: the arcade app's game modes in 3D.

  1. Title Ladder: every other wrestler on the roster, the arcade's cage rotation, champion Hogan last
  2. Royal Rumble select: 1-4 players pick in turn, no duplicates, controllers seated
  3. Royal Rumble match: up to four players in the ring, each driving only his own wrestler
"""
from __future__ import annotations

import os
import random
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ["SDL_AUDIODRIVER"] = "dummy"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import roster
import title_ladder3d as TL

STILL = (0.0, 0.0, False)


def check(ok, msg):
    assert ok, msg
    print(f"  [ok] {msg}")


def test_ladder():
    print("[1/3] Title Ladder")
    ids = roster.three_d_ids()
    for pid in ids:
        rungs = TL.build_rungs(pid, ids)
        assert sorted(r["opp_id"] for r in rungs) == sorted(i for i in ids if i != pid), pid
        assert rungs[-1]["opp_id"] == ("macho" if pid == "hogan" else "hogan") and rungs[-1]["is_title"]
        assert not any(r["is_title"] for r in rungs[:-1])
        cages = [r["index"] for r in rungs if r["mode"] == "cage"]
        want = sorted({k for k in range(len(rungs) - 1) if k % 10 in (2, 7)} | {len(rungs) - 2})
        assert cages == want, (pid, cages, want)
        rank = {"EASY": 0, "NORMAL": 1, "HARD": 2}
        assert [rank[r["diff"]] for r in rungs] == sorted(rank[r["diff"]] for r in rungs)
    check(True, f"{len(ids)} challengers each face the other {len(ids) - 1} once, cages on the arcade's rotation, Hogan last")
    caw = TL.build_rungs("bret", ids + ["my_caw"])
    check(any(r["opp_id"] == "my_caw" for r in caw) and caw[-1]["opp_id"] == "hogan", "created wrestlers join the climb")
    old = TL.TitleLadderRun.from_dict({"player_id": "hbk", "rungs": TL.build_rungs("hbk", ids)[-7:], "current_idx": 3})
    check(old.total_rungs == 7 and old.current_bout() is old.rungs[3], "a run saved before WRC22 keeps its own rungs")


def test_select():
    print("[2/3] Royal Rumble select")
    from multiplayer3d import seat_pads
    from ui3d.rumble_select import RumbleSelect
    check(seat_pads(4, 4) == [0, 1, 2, 3] and seat_pads(4, 2) == [None, None, 0, 1] and seat_pads(2, 1) == [None, 0],
          "controllers are seated, and 4 players need only 2 of them")
    s, n = RumbleSelect(), 36
    s.press("players_3", n, 1)
    s.cursor = 5
    assert s.press("ok", n, 1) is None and s.picks[0] == 5
    check(s.cursor != 5, "a wrestler another player took is skipped")
    s.press("left", n, 1)
    s.press("ok", n, 1)
    check(s.press("ok", n, 1) == "start" and len(set(s.picks)) == 3, "three picks, no duplicates, then the ring")
    s.set_players(4)
    check(s.press("start", n, 0) is None and "P3 & P4" in s.note, f"no controllers for P3 and P4: '{s.note}'")
    check(s.press("start", n, 2) == "start" and len(set(s.picks)) == 4, "START fills open slots with random wrestlers")
    s.set_players(2)
    s.press("ok", n, 0)
    check(s.press("back", n, 0) is None and s.picking == 0 and s.press("back", n, 0) == "back", "back undoes a pick, then leaves")


def _match(humans, seed=5):
    import play3d
    return play3d.make_match(humans[0], humans[-1], seed, headless=True, mode="rumble", rumble_size=10,
                             rumble_humans=humans)


def _tick(sim, sfx, p1=STILL, p2=STILL, **extra):
    sim.held_extra = extra
    sim.step_fixed_tick(sim.clock.tick + 1, p1, p2, sfx)
    sim.clock.tick += 1


def test_match():
    print("[3/3] Royal Rumble match")
    import pygame
    import prototype
    from render3d import hud3d
    pygame.init()
    pygame.display.set_mode((64, 64))
    prototype.install()
    prototype.allow_legends(roster.three_d_ids())
    four = ["hogan", "bret", "undertaker", "macho"]
    for k in range(1, 5):
        sim, _ = _match(four[:k])
        got = {w.roster_id: w.control for w in sim.wrestlers if w.control != "CPU"}
        assert got == {h: f"P{i + 1}" for i, h in enumerate(four[:k])}, got
        assert len(sim.wrestlers) == max(2, k) and len({(w.x, w.y) for w in sim.wrestlers}) == len(sim.wrestlers)
        assert sim.rumble.size == 10 and len(sim.rumble.queue) == 10 - len(sim.wrestlers)
        assert sim.rematch_cfg()["rumble_humans"] == four[:k]
    check(True, "1-4 players all start in the ring, each on his own controls")

    # held sticks move only their own wrestler
    for who in ("P1", "P2", "P3", "P4"):
        sim, sfx = _match(four)
        for _ in range(90):                                    # past the bell
            _tick(sim, sfx, P3=STILL, P4=STILL)
        at = {w.control: (w.x, w.y) for w in sim.wrestlers}
        held = {p: ((0.0, 1.0, False) if p == who else STILL) for p in ("P1", "P2", "P3", "P4")}
        for _ in range(12):
            _tick(sim, sfx, held["P1"], held["P2"], P3=held["P3"], P4=held["P4"])
        moved = {w.control: w.y - at[w.control][1] for w in sim.wrestlers}
        assert moved[who] > 8.0 and all(abs(v) < 6.0 for p, v in moved.items() if p != who), (who, moved)
    check(True, "each stick walks only its own wrestler")

    for who in ("P1", "P2", "P3", "P4"):
        sim, sfx = _match(four)
        for _ in range(90):
            _tick(sim, sfx, P3=STILL, P4=STILL)
        sim.push_edge(who, "A", 0.0, 0.0)
        swung = set()
        for _ in range(10):
            _tick(sim, sfx, P3=STILL, P4=STILL)
            swung |= {w.control for w in sim.wrestlers if str(w.state) == "punch"}
        assert swung == {who}, (who, swung)
    check(True, "each button press reaches only its own wrestler")

    for who, near in (("P1", "P3"), ("P2", "P4"), ("P3", "P1"), ("P4", "P2")):
        sim, sfx = _match(four)
        for _ in range(90):
            _tick(sim, sfx, P3=STILL, P4=STILL)
        by = {w.control: w for w in sim.wrestlers}
        me, foe = by[who], by[near]
        me.x, me.y, foe.x, foe.y = 600.0, 385.0, 690.0, 385.0
        me.face_toward(foe.x, foe.y)
        foe.face_toward(me.x, me.y)
        sim.push_edge(who, "X", 0.0, 0.0)
        tied = False
        for _ in range(40):
            _tick(sim, sfx, P3=STILL, P4=STILL)
            it = sim.match.interaction_for(me)
            tied = tied or (it is not None and it.involves(foe))
        assert tied, (who, near, me.state)
    check(True, "every player can lock up with the man in front of him")

    # eliminations: the match goes on for the others; the takeover menu waits for the last player
    sim, sfx = _match(four)
    by = {w.control: w for w in sim.wrestlers}
    _tick(sim, sfx)
    cpu = sim.spawn_rumble_entrant(*sim.rumble.pop_next_entrant(1.0))
    sim.wrestlers.append(cpu)

    def toss(w, by_w):
        sim.rumble.execute_elimination(w, by_w, "left", sim.wrestlers, sim.ring, sfx, sim.crowd_fx, sim.callouts,
                                       sim.match_elapsed, match=sim.match)
    for p in ("P1", "P3", "P4"):
        toss(by[p], cpu)
        assert not sim.rumble.p1_eliminated_menu, p
    check(sim.edge_actor("P1", cpu, cpu) is None and sim.edge_actor("P2", None, None) is by["P2"],
          "an eliminated player's buttons do nothing; the others play on with no menu")
    surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
    hud3d.draw(surf, sim, 1.0)
    toss(by["P2"], cpu)
    check(sim.rumble.p1_eliminated_menu, "the takeover menu opens when the last player is out")
    hud3d.draw(surf, sim, 1.0)
    sim.handle_rumble_elim_menu(0, sfx)
    check([w.control for w in sim.wrestlers if w.role == "active" and w.control != "CPU"] == ["P2"],
          "and hands the next wrestler to that player")

    # a Rumble with four idle-ish players runs to a winner
    sim, sfx = _match(four, seed=9)
    rng = random.Random(1)
    for i in range(60 * 60 * 12):
        if sim.match.is_victory:
            break
        if sim.rumble.p1_eliminated_menu:
            sim.handle_rumble_elim_menu(1, sfx)
        if i % 9 == 0:
            for p in ("P1", "P2", "P3", "P4"):
                sim.push_edge(p, rng.choice("AABX"), rng.uniform(-1, 1), rng.uniform(-1, 1))
        st = [(rng.uniform(-1, 1), rng.uniform(-1, 1), False) for _ in range(4)] if i % 30 == 0 else st
        _tick(sim, sfx, st[0], st[1], P3=st[2], P4=st[3])
    check(sim.match.is_victory, f"a 4-player Rumble finishes: {sim.match.winner.name} at {sim.match_elapsed:.0f}s")
    pygame.quit()


if __name__ == "__main__":
    test_ladder()
    test_select()
    test_match()
    print("WRC22 GATE PASSED")
