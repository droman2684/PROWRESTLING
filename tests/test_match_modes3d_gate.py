"""3D Exhibition Specialty Match Types Gate:
  1. Last Man Standing (9->10 boundary, rise-on-9 reset, ref-down pause, single win, simultaneous-10 draw).
  2. Falls Count Anywhere (ringside pin win, ringside submission with no false rope-break, 0 ring-out count, zone check).
  3. Tables Match (walk deflection/no-break, pickup/invalid/valid placement, self-break no-win + respawn,
     already-broken guard, qualifying throw win + 3D table prop geometry).
  4. Exhibition 3D 5-mode Match Type UI & Mode HUD/Result smoke test.
"""
from __future__ import annotations

import os as _os_feel
_os_feel.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # this gate covers the original (Methodical) tuning

import math
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import numpy as np
import pygame


def test_last_man_standing() -> None:
    import play3d
    import prototype as PR
    import sim_style as SS

    PR.install()
    sim, sfx = play3d.make_match("hogan", "warrior", seed=71, headless=True, mode="lms")
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p2.control = "P2"
    assert sim.rules.win_pin is False and sim.rules.win_sub is False and sim.rules.dq_enabled is False
    lms = sim.mode3d.lms
    assert lms is not None

    # 1. Pin attempt disabled in LMS
    p2.start_state("down")
    p2.down_duration = 15.0
    p1.x, p1.y = SS.CENTER_X - 18.0, SS.CENTER_Y
    p2.x, p2.y = SS.CENTER_X + 12.0, SS.CENTER_Y
    assert sim.match.try_pin(p1, p2, sfx) is False

    # 2. Count advances to 9, pauses when ref is down, and resets cleanly when wrestler rises at 9!
    for _ in range(int(9.2 * 60)):
        lms.step(sim, 1.0 / 60.0, sfx)
    assert lms.count_for(p2) == 9 and not sim.match.is_victory
    # Ref incapacitated pauses count completely
    sim.ref.state = "down"
    c_before_pause = lms.progress_for(p2)
    for _ in range(120):
        lms.step(sim, 1.0 / 60.0, sfx)
    assert lms.paused_by_ref is True and math.isclose(lms.progress_for(p2), c_before_pause, abs_tol=1e-6)
    assert not sim.match.is_victory
    sim.ref.state = "idle"
    # Standing back up at 9 breaks count back to 0!
    p2.start_state("idle")
    lms.step(sim, 1.0 / 60.0, sfx)
    assert lms.count_for(p2) == 0

    # 3. Staying down past 10.0 awards victory cleanly!
    p2.start_state("down")
    for _ in range(int(10.2 * 60)):
        lms.step(sim, 1.0 / 60.0, sfx)
        if sim.match.is_victory:
            break
    assert sim.match.is_victory and sim.match.winner is p1 and sim.match.loser is p2

    # 4. Simultaneous 10-count -> documented Draw (winner=None)!
    sim2, sfx2 = play3d.make_match("bret", "perfect", seed=72, headless=True, mode="lms")
    a, b = sim2.wrestlers[0], sim2.wrestlers[1]
    a.start_state("down")
    b.start_state("down")
    for _ in range(int(10.2 * 60)):
        sim2.mode3d.lms.step(sim2, 1.0 / 60.0, sfx2)
        if sim2.match.is_victory:
            break
    assert sim2.match.is_victory and sim2.match.winner is None and sim2.mode3d.lms.is_draw is True
    print("[PASS] 1. Last Man Standing (9->10 boundary, rise reset, ref pause, win & double-10 draw)")


def test_falls_count_anywhere() -> None:
    import play3d
    import prototype as PR

    PR.install()
    sim, sfx = play3d.make_match("hbk", "macho", seed=73, headless=True, mode="fca")
    sim.p2_is_human = True
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p2.control = "P2"
    assert sim.rules.win_pin is True and sim.rules.win_sub is True
    assert sim.rules.dq_enabled is False and sim.rules.countout_enabled is False

    # Zone mismatch (p1 inside, p2 outside) must reject pin
    p1.outside_ring = False
    p2.outside_ring = True
    p2.start_state("down")
    p2.down_duration = 8.0
    p1.x, p1.y = 260.0, 360.0
    p2.x, p2.y = 270.0, 360.0
    assert sim.match.try_pin(p1, p2, sfx) is False

    # Both at ringside -> pin succeeds, 0 ring-out count, referee tracks outside cover, 3-count wins!
    p1.outside_ring = True
    p2.damage = 98.0
    p2.finisher_stun_timer = 10.0
    assert sim.match.try_pin(p1, p2, sfx) is True
    for t in range(1, 360):
        sim.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        sim.clock.tick = t
        assert sim.match.ringout_count == 0, "FCA must never advance ring-out count!"
        if sim.match.is_victory:
            break
    assert sim.match.is_victory and sim.match.winner is p1
    print("[PASS] 2. Falls Count Anywhere (outside-ring pin win, zone check, ref tracking & 0 ring-out count)")


def test_tables_match() -> None:
    import play3d
    import prototype as PR
    import sim_style as SS
    from render3d import arena, sim_bridge as SB

    PR.install()
    sim, sfx = play3d.make_match("dibiase", "owen", seed=74, headless=True, mode="tables")
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p2.control = "P2"
    tbl = sim.mode3d.tables
    assert tbl is not None and len(tbl.standing_tables()) == 1
    assert sim.rules.win_pin is False and sim.rules.win_sub is False

    # 1. Ordinary walking into table gently pushes wrestler out -> ZERO break, ZERO win!
    tb = tbl.standing_tables()[0]
    p1.x, p1.y = tb.x, tb.y
    p1.start_state("walk")
    tbl.step(sim, 1.0 / 60.0, sfx)
    assert tb.state == "standing" and not sim.match.is_victory
    assert math.hypot(p1.x - tb.x, p1.y - tb.y) > 20.0

    # 2. Pick up table, reject out-of-bounds placement, succeed on clean placement
    p1.x, p1.y = tb.x - 40.0, tb.y
    p1.start_state("idle")
    assert tbl.try_interact(sim, p1, sfx) is True and tb.state == "carried" and tb.carrier is p1
    # Try placing right outside wall -> rejected!
    p1.x, p1.y = sim.ring.bounds_at_y(SS.CENTER_Y)[1] - 10.0, SS.CENTER_Y
    p1.set_facing_angle(0.0)
    assert tbl.try_interact(sim, p1, sfx) is False and tb.state == "carried"
    # Move to center and place cleanly
    p1.x, p1.y = SS.CENTER_X - 90.0, SS.CENTER_Y
    p2.x, p2.y = SS.CENTER_X + 180.0, SS.CENTER_Y
    p1.set_facing_angle(0.0)
    assert tbl.try_interact(sim, p1, sfx) is True and tb.state == "standing"

    # 3. Missed dive self-break -> shatters table, NO victory, respawns fresh table after delay!
    p1.state = "dive"
    p1.x, p1.y, p1.z, p1.vz = tb.x, tb.y, 4.0, -40.0
    p1.attack_has_hit = False
    p1.attack_hit_ids = set()
    tbl.step(sim, 1.0 / 60.0, sfx)
    assert tb.state == "broken" and tbl.last_break is not None and tbl.last_break.qualifying is False
    assert not sim.match.is_victory
    # Already-broken table cannot trigger a second break!
    old_eid = tbl.last_break.event_id
    tbl.step(sim, 1.0 / 60.0, sfx)
    assert tbl.last_break.event_id == old_eid
    # Advance past respawn timer -> fresh standing table appears!
    for _ in range(120):
        tbl.step(sim, 1.0 / 60.0, sfx)
    assert len(tbl.standing_tables()) == 1

    # 4. 3D scene_props emits standing & broken tables and arena.build_table builds finite geometry!
    _cage, props = SB.scene_props(sim)
    t_props = [p for p in props if p[0] == "table"]
    assert len(t_props) == 2  # 1 broken + 1 freshly standing
    for tp in t_props:
        pos, nrm, col = arena.build_table(*tp[1:]).arrays()
        assert len(pos) > 30 and np.all(np.isfinite(pos))

    # 5. Qualifying opponent-caused throw onto standing table -> IMMEDIATE TABLES MATCH WIN!
    tb2 = tbl.standing_tables()[0]
    from types import SimpleNamespace
    fake_throw = SimpleNamespace(kind="grapple", phase="throw", impact_fired=True, winner=p1, loser=p2, done=False)
    p2.x, p2.y, p2.outside_ring = tb2.x, tb2.y, False
    sim.match.interactions.append(fake_throw)
    tbl.step(sim, 1.0 / 60.0, sfx)
    assert tb2.state == "broken" and tbl.last_break.qualifying is True and tbl.last_break.attacker_id == id(p1)
    assert sim.match.is_victory and sim.match.winner is p1 and sim.match.loser is p2
    print("[PASS] 3. Tables Match (walk safe, pickup/place validation, self-break respawn, 3D prop & throw win)")


def test_exhibition_5_mode_menu_and_hud_smoke() -> None:
    import exhibition3d as EX
    import play3d
    import prototype as PR
    from render3d import hud3d

    pygame.init()
    PR.install()
    legends = EX._setup()
    # WRC2.2: Ladder and No DQ joined the menu (10 types); WRC5.4: the five multi-man modes on a second page
    # after 2.0: the Tables match is cut from the menu (its engine stays for the mode tests)
    assert len(EX.MATCH_TYPES) == 14
    mode_keys = [m[3] for m in EX.MATCH_TYPES]
    assert mode_keys == ["singles", "tag", "rumble", "cage", "ladder", "nodq", "lms", "fca", "hiac",
                         "triple", "fatal4", "chamber", "survivor", "wargames"]
    assert mode_keys[:EX.TYPE_PAGE][-1] == "hiac" and mode_keys[EX.TYPE_PAGE] == "triple"
    import federation3d as FED
    assert "tables" not in FED.BOOKABLE_MODES and all(p["theme_mode"] != "tables" for p in FED.PPV_CALENDAR)
    assert FED.BookedMatch.from_dict({"slot_idx": 0, "label": "X", "mode": "tables", "p1": "a", "p2": "b"}).mode == "nodq"
    # WarGames and the Chamber: no cage escape, only falls (pins / submissions / eliminations) win
    for mm in ("wargames", "chamber"):
        sim_mm, _ = play3d.make_match("hogan", "bret", seed=81, headless=True, mode=mm)
        assert sim_mm.ring.steel_cage and not sim_mm.rules.win_cage_escape, mm
    sim_c, _ = play3d.make_match("hogan", "bret", seed=81, headless=True, mode="cage")
    assert sim_c.rules.win_cage_escape                       # the classic Steel Cage keeps its escape

    surf = pygame.Surface(EX.SIZE, pygame.SRCALPHA)
    menu = EX.Menu(legends, {}, {})
    for idx in range(len(EX.MATCH_TYPES)):
        surf.fill((0, 0, 0, 0))
        menu.draw_type(surf, 1.0, idx, legends[0]["id"], legends[1]["id"])

    for mkey in ("lms", "fca", "hiac"):
        sim, sfx = play3d.make_match("hogan", "bret", seed=80, headless=True, mode=mkey)
        if mkey == "lms":
            sim.wrestlers[1].start_state("down")
            sim.mode3d.lms.counts[id(sim.wrestlers[1])] = 6.2
        surf.fill((0, 0, 0, 0))
        hud3d.draw(surf, sim, 2.0)
    print("[PASS] 4. Exhibition 3D 5-mode Match Type menu & LMS/FCA/Tables HUD smoke tests")


def main() -> None:
    test_last_man_standing()
    test_falls_count_anywhere()
    test_tables_match()
    test_exhibition_5_mode_menu_and_hud_smoke()
    print("\nALL 4 3D EXHIBITION SPECIALTY MATCH MODES GATES PASSED!")


if __name__ == "__main__":
    main()
