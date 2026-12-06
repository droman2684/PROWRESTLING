"""Verification gate for Pro-Boxing-style opponent-facing lock-on & backward walking."""

from __future__ import annotations

import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import pygame

pygame.init()
pygame.display.set_mode((1, 1))

from anim_manifest import ACTION_MANIFESTS, eval_action_frame_index
from combat_rules import BACKPEDAL_SPEED_MULT, FACING_LOCK_HYSTERESIS_X, WALK_SPEED_X
import main
from sfx import SoundBank
from sim_core import FIXED_DT


def _make_sim(seed: int = 77):
    sfx = SoundBank()
    sim = main.MatchSimulation(os.path.join(ROOT, "assets"), root_dir=ROOT, seed=seed)
    return sim, sfx


def test_1_singles_face_and_backpedal() -> None:
    sim, sfx = _make_sim(seed=11)
    sim.start_match({"roster_ids": ["bret", "hogan"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=11)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p1.x, p1.y, p1.facing = 520.0, 380.0, "R"
    p2.x, p2.y, p2.facing = 740.0, 380.0, "L"
    p1.anim_dist = 0.0
    p2.anim_dist = 0.0

    # Both hold AWAY from each other -> both move backwards while staying face-to-face!
    for t in range(1, 26):
        sim.step_fixed_tick(t, (-1.0, 0.0, False), (1.0, 0.0, False), sfx)

    assert p1.x < 460.0, f"P1 should walk left away from P2, x={p1.x}"
    assert p2.x > 800.0, f"P2 should walk right away from P1, x={p2.x}"
    assert p1.facing == "R", f"P1 must keep facing P2 while backpedaling! facing={p1.facing}"
    assert p2.facing == "L", f"P2 must keep facing P1 while backpedaling! facing={p2.facing}"
    assert p1.walking_backward is True, "P1 should flag walking_backward=True"
    assert p2.walking_backward is True, "P2 should flag walking_backward=True"
    for lbl, w in (("P1", p1), ("P2", p2)):
        if "walk_back" in w.anims:
            assert w.anim_dist > 20.0, f"{lbl} native walk_back anim_dist should advance forward, got {w.anim_dist}"
        else:
            assert w.anim_dist < -20.0, f"{lbl} fallback anim_dist should decrement for reverse walk cycle, got {w.anim_dist}"

    # Verify fallback reverse-stride explicitly even after bret/hogan receive native angles16 sheets
    saved_wb = p1.anims.pop("walk_back", None)
    try:
        p1.anim_dist = 0.0
        for t in range(26, 36):
            sim.step_fixed_tick(t, (-1.0, 0.0, False), (0.0, 0.0, False), sfx)
        assert p1.anim_dist < -10.0, f"Fallback reverse-stride should decrement anim_dist, got {p1.anim_dist}"
    finally:
        if saved_wb is not None:
            p1.anims["walk_back"] = saved_wb

    # Verify backpedal speed is slower than forward walk speed
    back_speed = abs(p1.vx)
    expected_back = WALK_SPEED_X * p1.speed_mult * BACKPEDAL_SPEED_MULT
    assert abs(back_speed - expected_back) < 12.0, f"Backpedal speed {back_speed:.1f} vs expected {expected_back:.1f}"
    print("PASS [1/5] Singles always-face lock-on & reverse-stride backpedaling")


def test_2_side_switch_and_hysteresis() -> None:
    sim, sfx = _make_sim(seed=12)
    sim.start_match({"roster_ids": ["bret", "hogan"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=12)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]

    # Within horizontal hysteresis deadzone (|dx| <= 10px), facing must NOT jitter/flip!
    p1.x, p1.y, p1.facing = 640.0, 320.0, "R"
    p2.x, p2.y, p2.facing = 635.0, 420.0, "L"  # dx = -5 (within hysteresis)
    p1.update(FIXED_DT, 0.0, 0.0, False, p2, sim.ring, sfx)
    assert p1.facing == "R", f"Should preserve facing inside hysteresis band, got {p1.facing}"

    # Once clearly past opponent (|dx| > hysteresis), both switch sides cleanly!
    p1.x = 640.0 + FACING_LOCK_HYSTERESIS_X + 18.0
    p2.x = 635.0
    p1.update(FIXED_DT, 0.0, 0.0, False, p2, sim.ring, sfx)
    p2.update(FIXED_DT, 0.0, 0.0, False, p1, sim.ring, sfx)
    assert p1.facing == "L", f"P1 should switch to face L after passing P2, got {p1.facing}"
    assert p2.facing == "R", f"P2 should switch to face R after P1 crosses, got {p2.facing}"
    print("PASS [2/5] Side-switch when circling past + zero-jitter hysteresis deadzone")


def test_3_reverse_stride_frame_uniformity() -> None:
    walk_m = ACTION_MANIFESTS["walk"]
    n_frames = 8
    step = walk_m.stride_px / float(n_frames)
    # Crossing from +2*step down through 0 to -3*step must descend monotonically modulo 8!
    samples = [eval_action_frame_index(walk_m, 0.0, n_frames, anim_dist=d * step + 0.5) for d in (2, 1, 0, -1, -2, -3)]
    assert samples == [2, 1, 0, 7, 6, 5], f"Expected smooth descending reverse walk frames, got {samples}"
    print("PASS [3/5] Reverse walk-cycle stride index uniformity across zero")


def test_4_multiman_backpedal_stays_locked_and_target_cycles() -> None:
    sim, sfx = _make_sim(seed=13)
    sim.start_match(
        {"roster_ids": ["bret", "owen", "macho", "hogan"], "p2_is_human": False, "match_mode": "FATAL 4-WAY"},
        sfx,
        seed=13,
    )
    p1, e_left, e_right, e_far = sim.wrestlers
    p1.x, p1.y, p1.facing = 620.0, 380.0, "R"
    e_left.x, e_left.y = 480.0, 380.0
    e_right.x, e_right.y = 730.0, 382.0
    e_far.x, e_far.y = 950.0, 310.0

    # Acquire target on the right first
    p1.target = e_right
    p1.manual_target_lock = False

    # Backpedal left away from e_right: must NOT flip target to e_left behind P1!
    for _ in range(10):
        tgt = main.resolve_target(p1, sim.wrestlers, sim.match, stick_x=-1.0, stick_y=0.0)
        p1.update(FIXED_DT, -1.0, 0.0, False, tgt, sim.ring, sfx)
    assert p1.target is e_right, f"Backpedaling broke lock onto {p1.target.name if p1.target else None}"
    assert p1.facing == "R" and p1.walking_backward is True

    # Pressing TARGET cycles manual lock and turns P1 immediately to face the newly locked foe!
    sim.handle_action(p1, "TARGET", 0.0, 0.0, sfx)
    assert p1.manual_target_lock is True
    assert p1.target is not None and p1.target is not e_right
    expected_fac = "R" if p1.target.x > p1.x else "L"
    assert p1.facing == expected_fac, f"TARGET cycle should snap facing to {expected_fac}, got {p1.facing}"
    print("PASS [4/5] Multi-man sticky opponent lock while backpedaling + instant TARGET cycle turn")


def test_5_rope_run_still_turns_to_run_direction() -> None:
    sim, sfx = _make_sim(seed=14)
    sim.start_match({"roster_ids": ["bret", "hogan"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=14)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p1.x, p1.y, p1.facing = 580.0, 380.0, "R"
    p2.x, p2.y, p2.facing = 720.0, 380.0, "L"

    # Trigger rope run LEFT while opponent is on the RIGHT -> MUST turn L and sprint to left ropes!
    p1.trigger_rope_or_corner(-1.0, sim.ring, sfx)
    assert p1.state == "rope_run" and p1.facing == "L"
    p1.update(FIXED_DT, -1.0, 0.0, False, p2, sim.ring, sfx)
    assert p1.facing == "L" and p1.vx < -300.0
    print("PASS [5/5] Rope run still turns and sprints toward run direction")


if __name__ == "__main__":
    test_1_singles_face_and_backpedal()
    test_2_side_switch_and_hysteresis()
    test_3_reverse_stride_frame_uniformity()
    test_4_multiman_backpedal_stays_locked_and_target_cycles()
    test_5_rope_run_still_turns_to_run_direction()
    print("\nALL 5 OPPONENT-FACING & BACKPEDAL GATE CHECKS PASSED!")
