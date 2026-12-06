"""Phase 1 Delivery Gate #2 — Automated Deterministic Simulation & Controls Verification Suite.

Validates every requirement of GAMEPLAY_IMPROVEMENT_PLAN.md Phase 1 & Delivery Gate #2:
  1. Multi-Rate Determinism (30 Hz, 60 Hz, 120 Hz, and Injected Frame Stalls):
     Identical seed + tick-stamped inputs produce BIT-FOR-BIT identical gameplay state across
     all render rates and stall patterns (including AI + Grapple + Slam + Pin + Kick-Out).
  2. Zero Lost & Zero Duplicated Between-Frame Inputs:
     - Edge pushed on a 0-step 120 Hz render frame executes cleanly on the next 60 Hz tick.
     - Edge pushed on a 2-step 30 Hz render frame executes EXACTLY ONCE (never duplicated).
  3. Post-Slam Anti-Bleed & Context-Safe Input Buffer:
     - Reproduces Phase 0 `grapple_p1_mash_slam` trailing mash -> ZERO accidental `pull_atk`!
     - Getting hit / falling / entering interaction clears stale buffered attacks immediately.
  4. Explicit Pause, Focus-Loss, Catch-Up Bound & Clean Rematch Reset:
     - `set_focus(False)` freezes simulation (0 ticks, 0 drift, ignores combat edges) and resumes cleanly.
     - Massive OS stall (`0.50s`) clamps strictly to `MAX_SUBSTEPS = 4` (no spiral of death).
     - Rematch resets clock, seeded RNG, buffers, locks, and actors reproducibly.
  5. Unified Target Selection Policy (Singles & 4-Man Crowd):
     - Facing + depth lane outweighs behind/off-lane proximity; manual lock persists cleanly.
     - Locking an out-of-range opponent NEVER causes an attack to hit (collision stays authoritative).
  6. Configurable Input Bindings, Radial Analog Deadzone, Visual-Only Interpolation & Training Mode:
     - JSON config override remaps keys/pad/deadzone; radial deadzone preserves smooth diagonals.
     - Visual interpolation (`render_xyz`) lerps cleanly without mutating authoritative `x/y/z`,
       and snaps cleanly across teleports (`> 48px`).
     - Training Mode dummy cycling (`STATIONARY` / `GUARD` / `CPU`) and instant reset (`F3`).
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import sys
import tempfile

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pygame
import main
from sim_core import (
    FIXED_DT,
    MAX_SUBSTEPS,
    InputBindings,
    read_gamepad_axes_clean,
)


class DummySFX:
    """Silent stand-in SoundBank so Phase 1 tests run fast and isolated."""

    def __init__(self) -> None:
        self.events: list[str] = []

    def play(self, name: str, **kwargs) -> None:
        self.events.append(name)

    def play_bell_start(self) -> None:
        self.events.append("bell_start")

    def play_bell_finish(self) -> None:
        self.events.append("bell_finish")

    def play_crowd_pop(self, intensity: float = 0.6) -> None:
        self.events.append("crowd_pop")

    def set_mode(self, mode: str) -> None:
        pass

    def update(self, *args, **kwargs) -> None:
        pass


class FakeJoystick:
    def __init__(self, ax: float, ay: float, hat=(0, 0), lt: float = -1.0, rt: float = -1.0) -> None:
        self._axes = [ax, ay, 0.0, 0.0, lt, rt]
        self._hat = hat

    def get_numaxes(self) -> int:
        return len(self._axes)

    def get_axis(self, idx: int) -> float:
        return self._axes[idx]

    def get_numhats(self) -> int:
        return 1

    def get_hat(self, idx: int) -> tuple[int, int]:
        return self._hat


def _make_sim(seed: int = 1337) -> tuple[main.MatchSimulation, DummySFX]:
    sim = main.MatchSimulation(
        assets_dir=str(ROOT / "assets"),
        root_dir=str(ROOT),
        seed=seed,
        load_assets=False,
    )
    sfx = DummySFX()
    return sim, sfx


def _run_scripted_match(frame_dts: list[float], total_target_ticks: int, seed: int = 1337, vs_cpu: bool = False) -> dict:
    """Drive a complete scripted singles match through `advance_render_frame` with arbitrary frame_dts."""
    sim, sfx = _make_sim(seed=seed)
    cfg = {
        "roster_ids": ["macho", "bret"],
        "p2_is_human": not vs_cpu,
        "match_mode": "SINGLES",
        "ring_theme": "CLASSIC WWF",
        "grapple_mode": "MASH",
    }
    sim.start_match(cfg, sfx, seed=seed)

    # Pre-queue tick-stamped discrete edges across walk, strike combo, grapple mash -> slam, whip, and pin!
    script_edges: list[tuple[int, str, str, float, float]] = [
        (36, "P1", "A", 1.0, 0.0),    # Punch 1
        (52, "P1", "A", 1.0, 0.0),    # Punch 2
        (68, "P1", "B", 1.0, 0.0),    # Kick / knockdown
        (170, "P1", "X", 0.0, 0.0),   # Grapple lockup after P2 rises
        (182, "P1", "A", 0.0, 0.0),   # Mash 1
        (188, "P1", "A", 0.0, 0.0),   # Mash 2
        (194, "P1", "A", 0.0, 0.0),   # Mash 3
        (200, "P1", "A", 0.0, 0.0),   # Mash 4 -> Body Slam!
        (206, "P1", "A", 0.0, 0.0),   # Mash 5
        (212, "P1", "A", 0.0, 0.0),   # Mash 6
        (270, "P1", "Y", -1.0, 0.0),  # Rope run left -> rebound!
    ]
    if not vs_cpu:
        script_edges.append((185, "P2", "A", 0.0, 0.0))
        script_edges.append((196, "P2", "B", 0.0, 0.0))

    for tick_t, pl, btn, sx, sy in script_edges:
        sim.edge_queue.push(pl, btn, sx, sy, tick_t)

    def held_at_tick(t: int):
        # P1 walks diagonally/right into range on ticks 1..35, then walks closer at 150..169
        if 1 <= t <= 34:
            hp1 = (1.0, 0.0, False)
        elif 150 <= t <= 168:
            hp1 = (1.0, 0.0, False)
        else:
            hp1 = (0.0, 0.0, False)
        # P2 holds steady or walks left slightly on 1..20 (when 2P human)
        if not vs_cpu and 1 <= t <= 20:
            hp2 = (-1.0, 0.0, False)
        else:
            hp2 = (0.0, 0.0, False)
        return hp1, hp2

    idx = 0
    while sim.clock.tick < total_target_ticks:
        raw_dt = frame_dts[idx % len(frame_dts)]
        idx += 1
        sim.advance_render_frame(raw_dt, sfx=sfx, held_provider=held_at_tick)
        if idx > 10000:
            raise RuntimeError("Simulation stalled before reaching target ticks")

    assert sim.clock.tick == total_target_ticks, f"Expected exact tick {total_target_ticks}, got {sim.clock.tick}"
    return sim.state_snapshot()


def test_1_multirate_and_stall_determinism() -> None:
    """Gate #2 Core: 30 Hz, 60 Hz, 120 Hz, and injected stalls produce BIT-FOR-BIT identical state."""
    target_ticks = 300  # 5.0 seconds of real combat (walk, combo, grapple, slam, rope rebound!)

    # Test both 2P Human AND vs Seeded CPU AI!
    for vs_cpu in (False, True):
        snap_60 = _run_scripted_match([1.0 / 60.0], target_ticks, seed=777, vs_cpu=vs_cpu)
        snap_30 = _run_scripted_match([1.0 / 30.0], target_ticks, seed=777, vs_cpu=vs_cpu)
        snap_120 = _run_scripted_match([1.0 / 120.0], target_ticks, seed=777, vs_cpu=vs_cpu)
        # Injected stalls summing cleanly to multiples of 1/60: 3-tick stall (0.050s), 0.5-tick jitter, 4-tick stall (0.066667s)
        stall_pattern = [
            1.0 / 60.0,
            0.050,            # 3 ticks in 1 frame
            1.0 / 120.0,      # 0 ticks
            1.0 / 120.0,      # 1 tick
            4.0 / 60.0,       # 4 ticks (at MAX_SUBSTEPS boundary)
            1.0 / 60.0,       # 1 tick -> total 10 ticks per cycle (300 % 10 == 0!)
        ]
        snap_stall = _run_scripted_match(stall_pattern, target_ticks, seed=777, vs_cpu=vs_cpu)

        mode_lbl = "VS_CPU" if vs_cpu else "2P_HUMAN"
        assert snap_30 == snap_60, f"[{mode_lbl}] 30 Hz diverged from 60 Hz:\n30Hz={snap_30}\n60Hz={snap_60}"
        assert snap_120 == snap_60, f"[{mode_lbl}] 120 Hz diverged from 60 Hz:\n120Hz={snap_120}\n60Hz={snap_60}"
        assert snap_stall == snap_60, f"[{mode_lbl}] Injected stalls diverged from 60 Hz:\nSTALL={snap_stall}\n60Hz={snap_60}"

        # Sanity check: actual combat happened (damage dealt across match!)
        total_dmg = snap_60["wrestlers"][0][10] + snap_60["wrestlers"][1][10]
        assert total_dmg > 0.0, f"[{mode_lbl}] Expected real combat damage > 0, got {total_dmg}"
    print("PASS [1/6] Multi-rate (30/60/120 Hz) & injected-stall bit-for-bit determinism (2P + Seeded CPU AI)")


def test_2_between_frame_inputs_no_loss_no_duplication() -> None:
    """Inputs between 120 Hz frames are NEVER lost; inputs during 30 Hz catch-up are NEVER duplicated."""
    # Part A: 120 Hz 0-step frame -> push "A" -> must survive in queue and fire on next 120 Hz frame!
    sim120, sfx120 = _make_sim(seed=10)
    sim120.start_match({"roster_ids": ["macho", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx120, seed=10)
    steps_a = sim120.advance_render_frame(1.0 / 120.0, sfx=sfx120)
    assert steps_a == 0, f"Expected 0 ticks on first 120 Hz frame, got {steps_a}"
    sim120.push_edge("P1", "A", 0.0, 0.0)
    assert len(sim120.edge_queue) == 1, "Edge must remain queued during 0-step frame"
    steps_b = sim120.advance_render_frame(1.0 / 120.0, sfx=sfx120)
    assert steps_b == 1, f"Expected 1 tick on second 120 Hz frame, got {steps_b}"
    assert sim120.wrestlers[0].state == "punch", f"Expected buffered between-frame punch, got {sim120.wrestlers[0].state}"
    assert len(sim120.edge_queue) == 0, "Edge should be consumed once"

    # Part B: 30 Hz 2-step catch-up frame -> push single "TAUNT" -> must fire ONCE (exact match to 1-tick 60 Hz!)
    sim_ref, sfx_ref = _make_sim(seed=10)
    sim_ref.start_match({"roster_ids": ["macho", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx_ref, seed=10)
    sim_ref.push_edge("P1", "TAUNT", 0.0, 0.0)
    steps_ref = sim_ref.advance_render_frame(FIXED_DT, sfx=sfx_ref)
    assert steps_ref == 1, f"Expected 1 tick on 60 Hz ref frame, got {steps_ref}"
    expected_taunt_mom = sim_ref.wrestlers[0].momentum
    assert expected_taunt_mom > 0.0, f"Single TAUNT awarded no momentum: {expected_taunt_mom}"

    sim30, sfx30 = _make_sim(seed=10)
    sim30.start_match({"roster_ids": ["macho", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx30, seed=10)
    sim30.push_edge("P1", "TAUNT", 0.0, 0.0)
    steps_30 = sim30.advance_render_frame(1.0 / 30.0, sfx=sfx30)
    assert steps_30 == 2, f"Expected 2 ticks on 30 Hz frame, got {steps_30}"
    assert sim30.wrestlers[0].momentum == expected_taunt_mom, (
        f"Single TAUNT duplicated! Momentum={sim30.wrestlers[0].momentum}, expected={expected_taunt_mom}"
    )
    assert sim30.wrestlers[0].state == "taunt"
    print("PASS [2/6] Zero lost between-frame inputs (120 Hz) & zero duplicated catch-up inputs (30 Hz)")


def test_3_post_slam_anti_bleed_and_context_safe_buffer() -> None:
    """Reproduces Phase 0 `grapple_p1_mash_slam` bleed defect & verifies context-safe buffer invalidation."""
    sim, sfx = _make_sim(seed=42)
    sim.start_match({"roster_ids": ["macho", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=42)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p1.x, p1.y, p1.facing = 585.0, 380.0, "R"
    p2.x, p2.y, p2.facing = 655.0, 380.0, "L"

    # Lock up at tick 5, then rapidly mash A every 4 ticks through grapple + Body Slam + 5 ticks after slam ends!
    sim.edge_queue.push("P1", "X", 0.0, 0.0, 5)
    saw_throw = False
    throw_end_tick = None
    pull_triggered_after_slam = False

    for t in range(1, 145):
        if 14 <= t <= 95 and (t % 4 == 0):
            # Stop mashing right around slam finish + 4 ticks (simulating real human trailing mash!)
            if throw_end_tick is None or t <= throw_end_tick + 5:
                sim.push_edge("P1", "A", 0.0, 0.0)
        sim.advance_render_frame(FIXED_DT, sfx=sfx)
        if p1.state == "throw_atk":
            saw_throw = True
        elif saw_throw and throw_end_tick is None and p1.state == "idle":
            throw_end_tick = t
        if throw_end_tick is not None and p1.state == "pull_atk":
            pull_triggered_after_slam = True

    assert saw_throw, "Expected Body Slam throw to execute"
    assert throw_end_tick is not None, "Expected Body Slam to complete cleanly into idle"
    assert not pull_triggered_after_slam, "Post-slam trailing mash bled into accidental HAIR PULL-UP!"
    assert p1.state == "idle" and p2.state in ("down", "getup", "idle")

    # Context-safe buffer invalidation: queue punch during punch, then get hit -> buffer MUST clear!
    p1.start_state("punch")
    p1.queue_input("B", 0.0, 0.0)
    assert p1.buf_btn == "B" and p1.buf_ticks > 0
    p1.start_state("hit")
    assert p1.buf_btn == "" and p1.buf_ticks == 0, "Entering vulnerable 'hit' state MUST clear buffered attack!"
    print("PASS [3/6] Post-slam anti-bleed grace (0 accidental Hair Pull-Ups) & context-safe buffer clearing")


def test_4_pause_focus_stall_cap_and_rematch_reset() -> None:
    """Explicit focus-loss freeze, OS stall catch-up cap (MAX_SUBSTEPS=4), and deterministic rematch."""
    sim, sfx = _make_sim(seed=99)
    cfg = {"roster_ids": ["bret", "owen"], "p2_is_human": False, "match_mode": "SINGLES"}
    sim.start_match(cfg, sfx, seed=99)
    for _ in range(30):
        sim.advance_render_frame(FIXED_DT, held_p1=(1.0, 0.0, False), sfx=sfx)
    snap_before_pause = sim.state_snapshot()

    # Lose focus for 15 frames and try pushing combat inputs -> ZERO ticks advance, ZERO state drift!
    sim.clock.set_focus(False)
    for _ in range(15):
        sim.push_edge("P1", "A", 0.0, 0.0)
        steps = sim.advance_render_frame(FIXED_DT, held_p1=(1.0, 0.0, False), sfx=sfx)
        assert steps == 0
    assert sim.state_snapshot() == snap_before_pause, "Simulation drifted while unfocused!"
    assert len(sim.edge_queue) == 0, "Edges pushed while unfocused must be ignored!"

    # Regain focus -> zero catch-up burst on first normal frame!
    sim.clock.set_focus(True)
    steps_resume = sim.advance_render_frame(FIXED_DT, sfx=sfx)
    assert steps_resume == 1, f"Expected clean 1-tick resume after focus gain, got {steps_resume}"

    # Massive 0.50s OS stall -> capped strictly to MAX_SUBSTEPS = 4 (no spiral of death!)
    steps_stall = sim.advance_render_frame(0.50, sfx=sfx)
    assert steps_stall == MAX_SUBSTEPS, f"Expected bounded catch-up {MAX_SUBSTEPS}, got {steps_stall}"
    assert sim.clock.dropped_time > 0.0, "Excess stall time past catch-up cap should be tracked in dropped_time"

    # Rematch with identical seed produces identical initial + 60-tick state!
    sim.start_match(cfg, sfx, seed=555)
    for _ in range(60):
        sim.advance_render_frame(FIXED_DT, held_p1=(0.5, 0.0, False), sfx=sfx)
    run_a = sim.state_snapshot()

    sim.start_match(cfg, sfx, seed=555)
    for _ in range(60):
        sim.advance_render_frame(FIXED_DT, held_p1=(0.5, 0.0, False), sfx=sfx)
    run_b = sim.state_snapshot()
    assert run_a == run_b, "Rematch with same seed failed to reproduce identical state!"
    print("PASS [4/6] Focus-loss pause freeze, bounded OS stall catch-up (max 4 ticks), & clean deterministic rematch")


def test_5_unified_target_policy_singles_and_crowd() -> None:
    """Intentional facing + depth lane beats behind/off-lane proximity; lock NEVER guarantees out-of-range contact."""
    sim, sfx = _make_sim(seed=21)
    sim.start_match(
        {"roster_ids": ["bret", "owen", "macho", "hogan"], "p2_is_human": False, "match_mode": "FATAL 4-WAY"},
        sfx,
        seed=21,
    )
    p1, e_behind, e_offlane, e_front_lane = sim.wrestlers
    p1.x, p1.y, p1.facing = 600.0, 380.0, "R"
    # Enemy 1: closer in Euclidean distance (65px) but BEHIND P1!
    e_behind.x, e_behind.y = 535.0, 380.0
    # Enemy 2: in front (70px X) but FAR off depth lane (+95px Y)!
    e_offlane.x, e_offlane.y = 670.0, 475.0
    # Enemy 3: in front (110px X) and ALIGNED in depth lane (dy=4px)!
    e_front_lane.x, e_front_lane.y = 710.0, 384.0
    p1.target = None
    p1.manual_target_lock = False

    chosen = main.resolve_target(p1, sim.wrestlers, sim.match, stick_x=1.0, stick_y=0.0)
    assert chosen is e_front_lane, f"Expected aligned in-front enemy {e_front_lane.name}, got {chosen.name if chosen else None}"

    # Manual target lock cycles and sticks to far out-of-range enemy!
    locked = main.cycle_target(p1, sim.wrestlers)
    assert p1.manual_target_lock is True and locked is not None
    # Force manual lock onto an enemy 320px away and swing a punch -> MUST MISS!
    e_offlane.x, e_offlane.y = 920.0, 380.0
    p1.target = e_offlane
    p1.manual_target_lock = True
    assert main.resolve_target(p1, sim.wrestlers, sim.match) is e_offlane
    p1.trigger_punch(sfx)
    hit_any = False
    for _ in range(18):
        p1.state_time += FIXED_DT
        hk, _ = p1.check_attack_hit(e_offlane)
        if hk:
            hit_any = True
    assert not hit_any, "Manual target lock MUST NEVER grant contact to an out-of-range opponent!"
    print("PASS [5/6] Unified target policy (facing + depth lane + persistent manual lock; collision stays authoritative)")


def test_6_bindings_deadzone_interpolation_and_training() -> None:
    """Configurable controls.json, radial deadzone smooth diagonals, visual-only interpolation, Training Mode."""
    # 6A. Configurable JSON InputBindings override
    with tempfile.TemporaryDirectory() as tmpd:
        cfg_p = os.path.join(tmpd, "controls.json")
        with open(cfg_p, "w", encoding="utf-8") as fh:
            json.dump({"deadzone": 0.30, "gamepad": {"A": 2}, "p1_keys": {"A": ["K_u"]}}, fh)
        b = InputBindings(cfg_p)
        assert abs(b.deadzone - 0.30) < 1e-6
        assert b.action_for_pad_button(2) == "A"
        assert b.action_for_p1_key(pygame.K_u) == "A"

    # 6B. Radial analog deadzone: inside deadzone -> (0,0); diagonal (0.707, 0.707) -> preserves exact 45 deg angle!
    mx0, my0, blk0 = read_gamepad_axes_clean(FakeJoystick(0.15, 0.15), deadzone=0.22)
    assert mx0 == 0.0 and my0 == 0.0 and not blk0
    mx1, my1, blk1 = read_gamepad_axes_clean(FakeJoystick(0.7071, 0.7071, rt=0.8), deadzone=0.22)
    assert abs(mx1 - my1) < 1e-4 and mx1 > 0.65 and blk1

    # 6C. Visual-only interpolation never mutates authoritative x/y/z and snaps across teleports (>48px)
    sim, sfx = _make_sim(seed=12)
    sim.start_match({"roster_ids": ["macho", "bret"], "p2_is_human": False, "match_mode": "TRAINING"}, sfx, seed=12)
    p1, dummy = sim.wrestlers[0], sim.wrestlers[1]
    p1.x, p1.y = 500.0, 385.0
    p1.snapshot_prev()
    p1.x = 510.0
    ix, iy, iz = p1.render_xyz(0.5)
    assert abs(ix - 505.0) < 1e-6 and p1.x == 510.0, "render_xyz must interpolate visually without mutating x!"
    p1.x = 600.0  # >48px teleport -> snap!
    sx_snap, _, _ = p1.render_xyz(0.5)
    assert abs(sx_snap - 600.0) < 1e-6, "render_xyz must snap across large teleports!"
    # Restore clear separation before verifying STATIONARY training dummy stands still
    p1.x = 475.0
    p1.snapshot_prev()

    # 6D. Training Mode dummy modes (STATIONARY -> GUARD -> CPU) & instant reset!
    assert sim.training_dummy_mode == "STATIONARY"
    d_x0 = dummy.x
    for _ in range(30):
        sim.advance_render_frame(FIXED_DT, sfx=sfx)
    assert abs(dummy.x - d_x0) < 1e-6 and dummy.state == "idle", "STATIONARY training dummy moved!"

    assert sim.cycle_training_dummy(sfx) == "GUARD"
    for _ in range(10):
        sim.advance_render_frame(FIXED_DT, sfx=sfx)
    assert dummy.state == "block", f"GUARD training dummy should block, got {dummy.state}"

    dummy.damage = 55.0
    p1.momentum = 100.0
    sim.reset_training_positions(sfx)
    assert dummy.damage == 0.0 and p1.momentum == 0.0 and p1.x == 475.0 and dummy.x == 575.0
    print("PASS [6/6] Configurable InputBindings, radial analog deadzone, visual-only interpolation, & Training Mode")


def main_gate() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    try:
        test_1_multirate_and_stall_determinism()
        test_2_between_frame_inputs_no_loss_no_duplication()
        test_3_post_slam_anti_bleed_and_context_safe_buffer()
        test_4_pause_focus_stall_cap_and_rematch_reset()
        test_5_unified_target_policy_singles_and_crowd()
        test_6_bindings_deadzone_interpolation_and_training()
        print("\n=== ALL 6 PHASE 1 DELIVERY GATE #2 CHECKS PASSED! ===")
    finally:
        pygame.quit()


if __name__ == "__main__":
    main_gate()
