"""Run all 25 verification gate scripts sequentially and fail-fast on any non-zero exit."""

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
    "test_render3d_phase1_gate.py",
    "test_render3d_phase2_gate.py",
)


def main() -> None:
    passed = 0
    for script in SUITES:
        path = os.path.join(TESTS_DIR, script)
        print(f"\n================ RUNNING {script} ================", flush=True)
        res = subprocess.run([sys.executable, path], cwd=ROOT)
        if res.returncode != 0:
            print(f"\nFAILED: {script} exited with code {res.returncode}", flush=True)
            sys.exit(res.returncode)
        passed += 1
    print(f"\n================ ALL {passed}/{len(SUITES)} TEST SUITES PASSED! ================", flush=True)


if __name__ == "__main__":
    main()
