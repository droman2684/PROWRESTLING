"""3D Overhaul Phases 4+5 Gate: timing lock-up, move success model, positional grappling, 20-count.

Phase 4 (SIM3D grapple mode "SIM"):
  1. resolve_lockup rules: in-window beats early, closer to the sweet spot wins, early-only -> shove,
     nobody -> stalemate, equal timing settled by stats (never by processing order).
  2. Success model: weak moves land; a strong move on a fresh opponent mostly fails, on a beaten one
     mostly lands.
  3. In a SIM3D match the tie-up has no mash/meter phase: a well-timed human press wins and the move
     fires; an early press is shoved off; no press is a stalemate.
  4. Strong move vs fresh opponent is reversed/blocked most of the time; vs a beaten one it lands.
  5. Direction picks the variant inside a tier; rear grabs skip the contest.
  6. CPU vs CPU tie-ups resolve both ways; Classic matches still use the mash contest.
Phase 5:
  7. Ground position geometry (head / feet / side, prone flips it).
  8. Position-specific moves: head A pull-up, feet X Boston crab, side X pin, seated-behind X camel clutch.
  9. A long knockdown ends sitting up before the get-up.
 10. Ring-out is a 20 count in SIM3D (no result at 10, count-out at 20) and the overlay draws it.
"""
from __future__ import annotations

import math
import os
import random
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import main  # noqa: E402
import sim_grapple as SG  # noqa: E402
import sim_positions as SP  # noqa: E402
from test_phase1_simulation_gate import DummySFX  # noqa: E402

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


class _W:
    def __init__(self, **kw):
        self.power_mult = 1.0
        self.speed_mult = 1.0
        self.stamina = 100.0
        self.damage = 0.0
        self.mass = 1.0
        self.state = "idle"
        self.momentum = 0.0
        self.__dict__.update(kw)


def new_match(style="sim3d", seed=3, p2_human=True, roster=("macho", "bret")):
    sim = main.MatchSimulation(assets_dir=str(ROOT / "assets"), root_dir=str(ROOT), seed=seed, load_assets=False)
    sfx = DummySFX()
    sim.start_match({"roster_ids": list(roster), "p2_is_human": p2_human, "match_mode": "SINGLES",
                     "sim_style": style}, sfx, seed=seed)
    return sim, sfx


def step(sim, sfx, n=1):
    for _ in range(n):
        sim.clock.tick += 1
        sim.step_fixed_tick(sim.clock.tick, (0.0, 0.0, False), (0.0, 0.0, False), sfx)


def place_lockup(sim, sfx):
    p1, p2 = sim.wrestlers[:2]
    p1.x, p1.y, p2.x, p2.y = 600.0, 360.0, 662.0, 360.0
    p1.set_facing_angle(0.0)
    p2.set_facing_angle(math.pi)
    p1.start_state("idle")
    p2.start_state("idle")
    p1.wakeup_guard = p2.wakeup_guard = 0.0
    assert sim.match.try_grapple(p1, p2, sfx)
    it = sim.match.interaction_for(p1)
    for _ in range(40):
        if it.phase == "tie":
            break
        step(sim, sfx)
    return it


def run_tie(sim, sfx, it, press_at=None, btn="A", sx=0.0, who=None):
    """Advance the tie-up; optionally press `btn` for `who` (default P1) at tie time `press_at`."""
    who = who or sim.wrestlers[0]
    pressed = False
    for _ in range(90):
        if it.done or it.phase != "tie":
            break
        if press_at is not None and not pressed and it.sim_tie_t + 1 / 60 >= press_at:
            sim.push_edge(who.slot if who.slot in ("P1", "P2") else "P1", btn, sx, 0.0, tick=sim.clock.tick + 1)
            pressed = True
        step(sim, sfx)
    return it


def main_gate() -> int:
    rng = random.Random(1)
    print("[1/10] Lock-up rules")
    a, b = _W(), _W()
    P = SG.Press
    check(SG.resolve_lockup(a, b, P(SG.SWEET, "A"), P(0.05, "A"), rng) == ("win", a), "in-window beats an early press")
    check(SG.resolve_lockup(a, b, P(SG.SWEET + 0.05, "A"), P(SG.SWEET + 0.01, "A"), rng) == ("win", b),
          "closer to the sweet spot wins")
    check(SG.resolve_lockup(a, b, P(0.05, "A"), None, rng) == ("shove", b), "early press alone -> shoved off")
    check(SG.resolve_lockup(a, b, None, None, rng)[0] == "stalemate", "no press -> stalemate")
    strong, weak = _W(power_mult=1.3), _W(power_mult=0.9)
    r1 = SG.resolve_lockup(strong, weak, P(SG.SWEET, "A"), P(SG.SWEET, "A"), rng)
    r2 = SG.resolve_lockup(weak, strong, P(SG.SWEET, "A"), P(SG.SWEET, "A"), rng)
    check(r1 == ("win", strong) and r2 == ("win", strong), "equal timing settled by stats, not order")

    print("[2/10] Success model")
    fresh, beaten = _W(), _W(damage=85.0, stamina=30.0)
    check(SG.success_chance("weak", a, fresh) > 0.9, "weak moves land")
    check(SG.success_chance("strong", a, fresh) < 0.15, f"strong vs fresh mostly fails ({SG.success_chance('strong', a, fresh):.2f})")
    check(SG.success_chance("strong", a, beaten) > 0.8, f"strong vs beaten mostly lands ({SG.success_chance('strong', a, beaten):.2f})")
    check(SG.success_chance("medium", a, _W(damage=20)) < SG.success_chance("medium", a, _W(damage=50)),
          "success rises with the opponent's wear")

    print("[3/10] SIM tie-up in a match")
    sim, sfx = new_match()
    check(sim.match.grapple_mode == "SIM", "SIM3D matches use the SIM grapple mode")
    it = place_lockup(sim, sfx)
    check(it.phase == "tie", "approach goes straight into the hidden tie-up (no mash/meter phase)")
    run_tie(sim, sfx, it, press_at=SG.SWEET, btn="A")
    check(getattr(it, "sim_result", "") == "landed" and it.winner is sim.wrestlers[0],
          f"well-timed P1 press wins and the move fires ({getattr(it, 'sim_result', '')}, {it.move_name})")
    sim, sfx = new_match()
    it = run_tie(sim, sfx, place_lockup(sim, sfx), press_at=0.04, btn="A")
    check(getattr(it, "sim_result", "") == "shove" and sim.wrestlers[0].state == "hit", "early press is shoved off")
    sim, sfx = new_match()
    it = run_tie(sim, sfx, place_lockup(sim, sfx))
    check(getattr(it, "sim_result", "") == "stalemate", "nobody commits -> stalemate break")

    print("[4/10] Strong moves need a worn opponent")

    def strong_rate(damage, n=30):
        landed = 0
        for k in range(n):
            s, f = new_match(seed=100 + k)
            s.wrestlers[1].damage = damage
            itx = run_tie(s, f, place_lockup(s, f), press_at=SG.SWEET, btn="X")
            landed += getattr(itx, "sim_result", "") == "landed"
        return landed / n
    fresh_rate, worn_rate = strong_rate(0.0), strong_rate(85.0)
    check(fresh_rate < 0.30, f"strong move vs fresh opponent lands rarely ({fresh_rate:.0%})")
    check(worn_rate > 0.70, f"strong move vs beaten opponent lands ({worn_rate:.0%})")

    print("[5/10] Variants and rear grabs")
    sim, sfx = new_match()
    it = place_lockup(sim, sfx)
    p1, p2 = sim.wrestlers[:2]
    moves = {SG.pick_move(it, p1, p2, "B", sx, sim.match)[0] for sx in (0.0, 1.0, -1.0)}
    check(len(moves) >= 2, f"stick direction picks different moves inside a tier {sorted(moves)}")
    sim, sfx = new_match()
    p1, p2 = sim.wrestlers[:2]
    p1.x, p1.y, p2.x, p2.y = 600.0, 360.0, 650.0, 360.0
    p1.set_facing_angle(0.0)
    p2.set_facing_angle(0.0)                                # both facing +x: P1 is behind P2
    assert sim.match.try_grapple(p1, p2, sfx)
    it = sim.match.interaction_for(p1)
    check(it.grapple_stance == "rear", "grabbing from behind is a rear waistlock")
    for _ in range(30):
        if it.phase == "tie":
            break
        step(sim, sfx)
    sim.push_edge("P1", "A", 0.0, 0.0, tick=sim.clock.tick + 1)
    step(sim, sfx, 2)
    check(getattr(it, "sim_result", "") == "landed" and it.sim_tie_t < 0.2,
          "rear grab: the attacker's press fires immediately, no contest")

    print("[6/10] CPU tie-ups and Classic")
    wins = {}
    for k in range(16):
        s, f = new_match(seed=300 + k, p2_human=False)
        s.wrestlers[0].control = "CPU"
        itx = run_tie(s, f, place_lockup(s, f))
        key = getattr(itx, "sim_result", "")
        if key in ("landed", "reversed", "blocked"):
            wins[s.wrestlers.index(itx.sim_last[0])] = wins.get(s.wrestlers.index(itx.sim_last[0]), 0) + 1
    check(len(wins) == 2, f"CPU vs CPU tie-ups are won by both sides {wins}")
    simc, sfxc = new_match(style="classic")
    p1, p2 = simc.wrestlers[:2]
    p1.x, p2.x, p1.y, p2.y = 600.0, 662.0, 385.0, 385.0
    assert simc.match.try_grapple(p1, p2, sfxc)
    itc = simc.match.interaction_for(p1)
    for _ in range(30):
        step(simc, sfxc)
    check(simc.match.grapple_mode != "SIM" and itc.phase in ("mash", "choose", "throw"),
          f"Classic keeps its contest ({itc.phase})")

    print("[7/10] Ground positions")
    sim, sfx = new_match()
    p1, p2 = sim.wrestlers[:2]
    p2.x, p2.y = 640.0, 360.0
    p2.set_facing_angle(0.0)                 # face up, knocked back: head toward -x
    p2.down_prone = False
    p1.x, p1.y = 590.0, 360.0
    check(SP.ground_position(p1, p2) == "head", "behind a face-up wrestler's facing = head")
    p1.x = 690.0
    check(SP.ground_position(p1, p2) == "feet", "in front = feet")
    p1.x, p1.y = 640.0, 410.0
    check(SP.ground_position(p1, p2) == "side", "beside = side")
    p2.down_prone = True
    p1.x, p1.y = 690.0, 360.0
    check(SP.ground_position(p1, p2) == "head", "face down flips head and feet")

    print("[8/10] Position moves")

    def downed_setup(at: str, seated: bool = False):
        s, f = new_match()
        a1, a2 = s.wrestlers[:2]
        a2.x, a2.y = 640.0, 360.0
        a2.start_state("down")
        a2.down_duration = 6.0
        a2.set_facing_angle(0.0)
        a2.down_prone = False
        a2.sim_seated = seated
        off = {"head": (-50.0, 0.0), "feet": (50.0, 0.0), "side": (0.0, 46.0), "behind": (-46.0, 0.0)}[at]
        a1.x, a1.y = 640.0 + off[0], 360.0 + off[1]
        a1.face_toward(a2.x, a2.y)
        a1.start_state("idle")
        return s, f, a1, a2
    s, f, a1, a2 = downed_setup("head")
    s.handle_action(a1, "A", 0.0, 0.0, f)
    it = s.match.interaction_for(a1)
    check(it is not None and it.kind == "pullup", "head + A pulls the opponent up")
    s, f, a1, a2 = downed_setup("feet")
    s.handle_action(a1, "X", 0.0, 0.0, f)
    it = s.match.interaction_for(a1)
    check(it is not None and it.kind == "submission" and it.move_name == "BOSTON CRAB", "feet + X = Boston crab")
    s, f, a1, a2 = downed_setup("side")
    s.handle_action(a1, "X", 0.0, 0.0, f)
    it = s.match.interaction_for(a1)
    check(it is not None and it.kind == "pin", "side + X = cover")
    s, f, a1, a2 = downed_setup("behind", seated=True)
    s.handle_action(a1, "X", 0.0, 0.0, f)
    it = s.match.interaction_for(a1)
    check(it is not None and it.kind == "submission" and it.move_name == "CAMEL CLUTCH",
          "behind a seated opponent + X = camel clutch")

    print("[9/10] Seated phase")
    sim, sfx = new_match()
    p2 = sim.wrestlers[1]
    p2.start_state("down")
    p2.down_duration = 3.0
    import mat_work
    turns, mat_work.turns_over = mat_work.turns_over, lambda w: False     # WRC47: the other half roll onto their front
    seen_seated_before_getup = False
    for _ in range(240):
        step(sim, sfx)
        if p2.state == "down" and p2.sim_seated:
            seen_seated_before_getup = True
        if p2.state == "getup":
            break
    check(seen_seated_before_getup and p2.state in ("getup", "idle"), "knockdown ends sitting up, then the get-up")

    mat_work.turns_over = turns
    print("[10/10] 20-count ring-out")
    sim, sfx = new_match()
    p1, p2 = sim.wrestlers[:2]
    p2.outside_ring = True
    p2.ring_zone = "ringside"
    p2.x, p2.y = sim.ring.clamp_ringside(640.0, 360.0 + 440.0)
    step(sim, sfx, int(60 * 10.5))
    check(sim.match.ringout_count >= 10 and not sim.match.is_victory, f"no result at 10 ({sim.match.ringout_count})")
    import pygame
    pygame.init()
    from render3d import sim_bridge as SB
    surf = pygame.Surface((640, 360), pygame.SRCALPHA)
    check(SB.draw_count_overlay(surf, sim) and surf.get_bounding_rect().width > 20, "big count number drawn")
    step(sim, sfx, int(60 * 10.0))
    check(sim.match.is_victory and sim.match.ringout_limit == 20, f"count-out at 20 (count {sim.match.ringout_count})")

    print()
    if FAILS:
        print(f"PHASE 4+5 3D GATE: {len(FAILS)} FAILURE(S)")
        return 1
    print("PHASE 4+5 3D GATE: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main_gate())
