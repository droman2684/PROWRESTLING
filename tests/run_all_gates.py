"""Run all 49 verification gate scripts sequentially and fail-fast on any non-zero exit."""

from __future__ import annotations

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS_DIR = os.path.join(ROOT, "tests")

SUITES = (
    "test_wrestlefest_audio_fidelity_gate.py",
    "test_opening_scene_gate.py",
    "test_front_grapple_v2_gate.py",
    "test_medium_damage_grapple_gate.py",
    "test_high_damage_grapple_gate.py",
    "test_critical_damage_finisher_gate.py",
    "test_rc1_rc2_gate.py",
    "test_rc3_rc4_gate.py",
    "test_rc5_rc6_gate.py",
    "test_m1_navigation_and_saves_gate.py",
    "test_m2_hud_readability_gate.py",
    "test_m3_m4_ppv_entrances_results_gate.py",
    "test_m5_full_playtest_matrix.py",
    "test_full_16frame_expansion_gate.py",
    "test_aerial_ground16_expansion_gate.py",
    "test_grapple16_expansion_gate.py",
    "test_phase1_simulation_gate.py",
    "test_phase2_contact_gate.py",
    "test_phase3_singles_gate.py",
    "test_phase4_animation_gate.py",
    "test_phase5_modes_ai_gate.py",
    "test_royal_rumble_moves_gate.py",
    "test_career_mode_gate.py",
    "test_sprint1_unlocks_gate.py",
    "test_sprint2_personality_ai_gate.py",
    "test_sprint3_season_animation_gate.py",
    "test_pack01_basics_gate.py",
    "test_pack02_running_gate.py",
    "test_pack03_grapples_gate.py",
    "test_pack04_rear_gate.py",
    "test_pack05_ground_gate.py",
    "test_pack06_aerial_gate.py",
    "test_pack07_heel_tag_gate.py",
    "test_pack08_finishers_gate.py",
    "test_opponent_facing_lock_gate.py",
    "test_3d_depth_phases12_gate.py",
    "test_weapon_parity_gate.py",
    "test_booking_mode_gate.py",
    "test_universe2_foundation_gate.py",
    "test_universe2_steps4_7_gate.py",
    "test_classic_feel_gate.py",
    "test_render3d_phase1_gate.py",
    "test_render3d_phase2_gate.py",
    "test_render3d_phase3_gate.py",
    "test_render3d_phase45_gate.py",
    "test_render3d_phase67_gate.py",
    "test_render3d_phase8_gate.py",
    "test_render3d_phase9_gate.py",
    "test_render3d_phase10_gate.py",
    "test_active_roster_gate.py",
    "test_render3d_rc1_rc2_gate.py",
    "test_render3d_rc3_rc4_gate.py",
    "test_render3d_rc5_rc6_gate.py",
    "test_render3d_rc7_gate.py",
    "test_render3d_rc8_rc9_gate.py",
    "test_render3d_rc10_gate.py",
    "test_render3d_rc11_gate.py",
    "test_render3d_rc12_gate.py",
    "test_striking_mechanics_gate.py",
    "test_grappling_mechanics_gate.py",
)


# The game plays with the active roster (assets/roster_active.json, 10 legends for now). The legacy
# content gates verify every *stored* legend's sprites, moves and data, so they run against the
# full stored roster; the 3D gates and the active-roster gate run as the game does.
ACTIVE_ROSTER_GATES = ("test_render3d_", "test_classic_feel_gate", "test_active_roster_gate", "test_striking_mechanics_gate", "test_grappling_mechanics_gate")


def gate_env(script: str) -> dict:
    env = dict(os.environ)
    env.setdefault("SDL_AUDIODRIVER", "dummy")      # always test on mute
    if not script.startswith(ACTIVE_ROSTER_GATES):
        env["FPSPW_FULL_ROSTER"] = "1"
    else:
        env.pop("FPSPW_FULL_ROSTER", None)
    return env


def main() -> None:
    passed = 0
    for script in SUITES:
        path = os.path.join(TESTS_DIR, script)
        print(f"\n================ RUNNING {script} ================", flush=True)
        res = subprocess.run([sys.executable, path], cwd=ROOT, env=gate_env(script))
        if res.returncode != 0:
            print(f"\nFAILED: {script} exited with code {res.returncode}", flush=True)
            sys.exit(res.returncode)
        passed += 1
    print(f"\n================ ALL {passed}/{len(SUITES)} TEST SUITES PASSED! ================", flush=True)


if __name__ == "__main__":
    main()
