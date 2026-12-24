"""Automated gate for Live 3D Ring Entrances (30 s per wrestler, crowd noise, poses, skip, HUD)."""
from __future__ import annotations

import os as _os_feel
_os_feel.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # this gate covers the original (Methodical) tuning

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import numpy as np
import pygame

import play3d
import prototype as PR
import roster
from render3d import arena, crowd, hud3d, ring_spec as RS
from render3d.entrance3d import (
    ENTRANCE_DURATION_S,
    ENTRANCE_PROFILES,
    HANDOFF_DURATION_S,
    EntranceDirector,
)


def _step_for(ed: EntranceDirector, seconds: float, dt: float = 1.0 / 60.0, sfx=None) -> None:
    steps = int(round(seconds / dt))
    for _ in range(steps):
        ed.update(dt, sfx=sfx)
        if ed.done:
            break


def test_entrance_timing_order_and_waypoints() -> None:
    """Two wrestlers each take 30 s + 0.65 s handoff; CPU/challenger enters first, P1/champ second."""
    sim, _sfx = play3d.make_match("hogan", "dibiase", 42, headless=True, mode="singles")
    theme_calls = []
    ed = EntranceDirector(
        sim,
        is_title_match=True,
        champ_id="hogan",
        theme_hook=lambda lid: theme_calls.append(lid),
    )
    assert not ed.done
    assert len(ed.slots) == 2
    assert ed.slots[0].legend_id == "dibiase", "Challenger (CPU) should enter first"
    assert ed.slots[1].legend_id == "hogan" and ed.slots[1].is_champion, "Champion (P1) should enter second"

    assert ENTRANCE_DURATION_S == 30.0
    # Waypoints on Wrestler 1 (DiBiase): curtain, stage, ramp, crowd, steps, ropes, two poses, his corner
    slot = ed.slots[0]
    order = [p["name"] for p in slot.timeline]
    assert order == ["hidden", "curtain", "stage", "ramp", "play", "ramp2", "wait", "steps", "ropes", "in_ring",
                     "ring_pose", "ring_pose2", "to_corner", "corner"], order
    assert abs(slot.timeline[-1]["t1"] - ENTRANCE_DURATION_S) < 1e-6
    prev_x, last = -500.0, None
    for i in range(int(ENTRANCE_DURATION_S * 60)):
        ts = i / 60.0
        foot, _face, mode, _pt = ed._eval_actor_motion(slot, ts)
        assert all(np.isfinite(c) for c in foot), f"Non-finite foot at t={ts}s: {foot}"
        if last is not None:
            assert np.hypot(foot[0] - last[0], foot[1] - last[1]) < 2.6, f"he jumps at t={ts:.2f}s: {last} -> {foot}"
            assert abs(foot[2] - last[2]) < 1.6, f"his height jumps at t={ts:.2f}s: {last} -> {foot}"
        if ts < ed.piece_time("to_corner"):
            assert foot[0] >= prev_x - 1e-6, f"he goes backwards at t={ts:.2f}s"
            prev_x = foot[0]
        last = foot
    assert np.allclose(last, slot.corner_foot, atol=0.5), (last, slot.corner_foot)

    # Run halfway through Wrestler 1 -> only Wrestler 1's theme hook has fired
    _step_for(ed, 5.0)
    assert theme_calls == ["dibiase"], f"Expected theme_hook for dibiase only mid-1st entrance, got {theme_calls}"

    # Finish Wrestler 1's full entrance -> Wrestler 2 (Hogan) takes over
    _step_for(ed, ENTRANCE_DURATION_S - 5.0 + 0.05)
    assert ed.slots[0].entered is True
    assert ed.active_idx == 1 and ed.active_slot.legend_id == "hogan"
    assert not ed.done
    assert theme_calls == ["dibiase", "hogan"], f"Expected theme_hook for both once Hogan starts, got {theme_calls}"

    # Verify both wrestlers are visible during Wrestler 2's entrance (Wrestler 1 in corner, Wrestler 2 walking)
    _step_for(ed, 1.5)                      # he is through the curtain
    items = ed.build_live_items()
    # the referee waits in the ring during the entrances too
    assert len(items) == 3, f"Expected 2 wrestlers + the referee during 2nd entrance, got {len(items)}"
    assert {it["legend"] for it in items} == {"dibiase", "hogan", "referee"}
    assert len(ed.build_live_items(include_referee=False)) == 2

    # Finish Wrestler 2 + 0.65s handoff
    _step_for(ed, ENTRANCE_DURATION_S + HANDOFF_DURATION_S + 0.15)
    assert ed.done is True
    assert ed.bell_rung is True
    assert theme_calls == ["dibiase", "hogan"], f"Expected both theme hooks, got {theme_calls}"
    expected_total = 2.0 * ENTRANCE_DURATION_S + HANDOFF_DURATION_S
    assert abs(ed.total_t - expected_total) < 0.25, f"Total duration {ed.total_t:.2f}s vs {expected_total:.2f}s"

    # Alignment-matched crowd audio log: heel gets crowd_boo, face gets crowd_pop, ends with bell
    cues = [c for _, c in ed.audio_log]
    assert cues.count("crowd_boo") == 2, f"Heel DiBiase should get 2 boo beats, got {cues}"
    assert cues.count("crowd_pop") == 2, f"Face Hogan should get 2 pop beats, got {cues}"
    assert cues[-1] == "bell", f"Final entrance audio cue must be opening bell, got {cues}"
    print("[PASS] test_entrance_timing_order_and_waypoints")


def test_audio_filter_isolation() -> None:
    """prototype.sound_allowed permits crowd/bell ONLY when ENTRANCE_AUDIO_ACTIVE is True."""
    PR.ENTRANCE_AUDIO_ACTIVE = False
    assert PR.sound_allowed("punch_1") is True
    assert PR.sound_allowed("crowd_pop_big") is False
    assert PR.sound_allowed("crowd_boo") is False
    assert PR.sound_allowed("bell") is False

    PR.ENTRANCE_AUDIO_ACTIVE = True
    try:
        assert PR.sound_allowed("crowd_pop_big") is True
        assert PR.sound_allowed("crowd_boo") is True
        assert PR.sound_allowed("bell") is True
        assert PR.sound_allowed("bell_hi") is True
        assert PR.sound_allowed("bgm_match") is False
    finally:
        PR.ENTRANCE_AUDIO_ACTIVE = False
    print("[PASS] test_audio_filter_isolation")


def test_skip_current_and_skip_all() -> None:
    """skip_current advances 1->2->handoff; skip_all finishes cleanly and rings bell once."""
    sim, _sfx = play3d.make_match("bret", "owen", 77, headless=True, mode="singles")
    ed = EntranceDirector(sim)
    ed.update(0.5)
    assert ed.active_idx == 0

    ed.skip_current()
    assert ed.slots[0].entered is True
    assert ed.active_idx == 1 and ed.phase == "entrance"

    ed.skip_current()
    assert ed.slots[1].entered is True
    assert ed.phase == "handoff" and not ed.done

    ed.skip_current()
    assert ed.done is True and ed.bell_rung is True
    assert [c for _, c in ed.audio_log].count("bell") == 1

    # Fresh instance: skip_all immediately jumps to done + single bell
    ed2 = EntranceDirector(sim)
    ed2.update(0.2)
    ed2.skip_all()
    assert ed2.done is True and ed2.bell_rung is True
    assert all(s.entered for s in ed2.slots)
    assert [c for _, c in ed2.audio_log].count("bell") == 1
    print("[PASS] test_skip_current_and_skip_all")


def test_all_eight_legends_rig_and_arena_geometry() -> None:
    """All 8 live 3D legends evaluate finite skin matrices at every entrance beat + aisle geometry valid."""
    ids = roster.three_d_ids()
    assert len(ids) >= 8, f"Expected >= 8 live 3D legends, found {ids}"
    for lid in ids:
        assert lid in ENTRANCE_PROFILES, f"Missing EntranceProfile for {lid}"

    # Verify crowd aisle gap along -x has zero seats inside the walkway
    seats = crowd.instances()
    for row in seats:
        sx, sy = float(row[0]), float(row[1])
        if sx < -RS.BARRICADE_DIST and abs(sy) < 47.0:
            raise AssertionError(f"Crowd seat intrudes into entrance aisle at ({sx:.1f}, {sy:.1f})")

    # Verify entrance ramp/steps/arch geometry builds non-empty finite triangles
    pos, nrm, col = arena.build_entrance_set().arrays()
    assert len(pos) > 100 and np.all(np.isfinite(pos)) and np.all(np.isfinite(nrm))

    # Pair up all 8 legends and sample every beat
    beats = (0.5, 2.0, 4.0, 7.0, 9.5, 12.0, 14.5, 17.5, 20.0, 22.5, 25.5, 28.0, 29.8)
    for i in range(0, len(ids), 2):
        p1, p2 = ids[i], ids[(i + 1) % len(ids)]
        sim, _sfx = play3d.make_match(p1, p2, 100 + i, headless=True, mode="singles")
        ed = EntranceDirector(sim)
        for slot_i in (0, 1):
            ed.active_idx = slot_i
            ed.phase = "entrance"
            for bt in beats:
                ed.t = bt
                items = ed.build_live_items()
                assert len(items) >= (0 if bt < 1.2 else 1)      # behind the curtain he is not drawn
                for it in items:
                    assert np.all(np.isfinite(it["skin"])), f"NaN skin matrix for {it['legend']} at t={bt}"
            ed.slots[slot_i].entered = True
    print("[PASS] test_all_eight_legends_rig_and_arena_geometry")


def test_hud_entrance_chyron_smoke() -> None:
    """hud3d.draw_entrance renders regular and champion lower-third chyrons without error."""
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    pygame.init()
    surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
    sim, _sfx = play3d.make_match("hogan", "warrior", 11, headless=True, mode="cage")
    ed = EntranceDirector(sim, is_title_match=True, champ_id="hogan")
    ed.t = ed.piece_time("stage") + 2.0
    hud3d.draw_entrance(surf, ed, 2.5, ladder_banner=("WRESTLEMANIA MAIN EVENT", "WWF CHAMPIONSHIP", True))
    # Switch to champion slot
    ed.slots[0].entered = True
    ed.active_idx = 1
    ed.t = ed.piece_time("stage") + 2.0
    surf.fill((0, 0, 0, 0))
    hud3d.draw_entrance(surf, ed, 14.0, ladder_banner=("WRESTLEMANIA MAIN EVENT", "WWF CHAMPIONSHIP", True))
    # Verify non-transparent pixels drawn in lower-third chyron region
    arr = pygame.surfarray.pixels_alpha(surf)
    assert int(arr[40:520, 580:700].max()) > 180, "Lower-third chyron did not draw visible pixels"
    del arr
    print("[PASS] test_hud_entrance_chyron_smoke")


def test_rope_detection_and_zero_penetration() -> None:
    """Entrances step through the ropes cleanly; live-match E ring exit/enter parts ropes cleanly."""
    from render3d import poses as P, rope_clearance as RC, rope_contact, sim_bridge as SB
    from render3d.live_rig import get_live_rig
    from render3d.ropes import Ropes

    # 1. Negative control: walking upright straight across x = -120 IS caught by detector
    ropes_ctl = Ropes()
    upright_j = P.walk(0.25)
    wj_bad = RC._world_joints_from_figure(upright_j, (-120.0, 0.0, float(RS.MAT_H)), 0.0, scale=1.0)
    bad_hits = RC.detect_rope_penetrations(wj_bad, ropes_ctl)
    assert len(bad_hits) >= 2, f"Detector failed to catch upright walk-through! hits={bad_hits}"

    # 2. Two entrances through the ropes (Warrior's run, Undertaker's slow walk) and one into a cage, at 60 Hz:
    # the legs as drawn step over the middle rope. A shin or thigh may brush it for a moment, not pass through
    from render3d import footwork as FW
    frames_checked = 0
    for foe, mode in (("warrior", "singles"), ("undertaker", "singles"), ("undertaker", "cage")):
        sim, _sfx = play3d.make_match("hogan", foe, 55, headless=True, mode=mode)
        ed = EntranceDirector(sim)
        slot, ropes, dt, touching, dip = ed.slots[0], Ropes(), 1.0 / 60.0, 0, False
        while ed.active_idx == 0:
            ed.update(dt, ropes=ropes)
            ropes.update(dt)
            dip = dip or ed.cut_alpha > 0.5
            if ed.active_idx or ed.t < ed.piece_time("ring_pose") - 7.5:
                continue
            items = ed.build_live_items(ropes=ropes, include_referee=False)
            rope_contact.collide(ropes, items)                     # as the renderer does (WRC45)
            for it in items:
                frames_checked += 1
                rig = get_live_rig(it["legend"])
                M = np.eye(4)
                M[:3, :3], M[:3, 3] = FW._rot(it["facing"]), it["foot"]
                wj = dict(RC._world_joints_from_figure(it["joints"], it["foot"], it["facing"], scale=rig.height / 72.0))
                for k, n in (("hipL", "LeftUpLeg"), ("hipR", "RightUpLeg"), ("knL", "LeftLeg"), ("knR", "RightLeg"),
                             ("anL", "LeftFoot"), ("anR", "RightFoot"), ("neck", "Neck"), ("head", "Head")):
                    wj[k] = rig.bone_world(n, it["skin"], M)
                touching += bool(RC.detect_rope_penetrations(wj, ropes, body_radius=2.6))
        assert touching <= 14, f"{foe} ({mode}) is in the ropes for {touching} frames"
        assert dip == (mode == "cage"), "only a cage entrance cuts from ringside into the ring"
        assert (ropes.energy() > 0.1 or touching > 0) == (mode != "cage")
    assert frames_checked > 1000

    # 3. Live-match E ring exit/enter parts the 2nd & 3rd ropes via feed_ropes
    sim2, sfx2 = play3d.make_match("bret", "hogan", 91, headless=True, mode="fca")
    ropes2 = Ropes()
    p1 = sim2.wrestlers[0]
    p1.x = 340.0
    res = p1.toggle_ring_exit_enter(sim2.ring, sfx2)
    assert res != ""
    assert p1.__dict__.get("rope_cross") is not None
    energy = 0.0
    for tick in range(120):
        sim2.step_fixed_tick(sim2.clock.tick + 1, (0, 0, False), (0, 0, False), sfx2)
        sim2.clock.tick += 1
        SB.feed_ropes(ropes2, sim2)
        ropes2.update(1 / 60)
        energy = max(energy, ropes2.energy())
    assert energy > 1.0, "Live-match E ring exit did not part 3D ropes!"
    print(f"[PASS] test_rope_detection_and_zero_penetration ({frames_checked} frames)")


if __name__ == "__main__":
    test_entrance_timing_order_and_waypoints()
    test_audio_filter_isolation()
    test_skip_current_and_skip_all()
    test_all_eight_legends_rig_and_arena_geometry()
    test_hud_entrance_chyron_smoke()
    test_rope_detection_and_zero_penetration()
    print("ALL ENTRANCES 3D GATES PASSED (6/6)")
