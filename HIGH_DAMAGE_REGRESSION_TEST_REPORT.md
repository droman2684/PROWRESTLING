# High-Damage Grapple Regression, Acceptance & Performance Test Report

## 1. Executive Summary

The complete **3-Tier Standing Grapple System** (Low + Medium + High Opponent Damage) passed **all `5/5` High-Damage acceptance checks**, **all `19/19` repository-wide verification gate suites** (`tests/run_all_gates.py`, exit code `0`), and **all 60 Hz frame-pacing and first-execution latency benchmarks** with >6× headroom inside the `16.667 ms` 60 Hz budget.

## 2. Dedicated High-Damage Gate Results (`tests/test_high_damage_grapple_gate.py`)

| Gate Check | Measured Verification | Result |
|---|---|---|
| `[HIGH-GRAPPLE 1/5]` | Master 3-tier boundaries (`0 / 32.99 / 33.0 / 65.99 / 66.0 / 100.0`), directional-input invariance, custom `DamageTierConfig(30, 70)`, and damage progression (`PB > PD > BS`, `SB > VS`, `NB > DDT`) | **PASS** |
| `[HIGH-GRAPPLE 2/5]` | Defender-only tiering (95% atk vs 5% def -> Low; 0% atk vs 70% def -> High), immutable `MoveSelectionSnapshot` mid-Powerbomb damage drop immunity, and CPU resolver parity | **PASS** |
| `[HIGH-GRAPPLE 3/5]` | Exact 60 Hz timelines & physical separation: Powerbomb (`78t`, imp `48`, peak `z=91`, standing recoil, NO sit-out, NO auto-pin), Spinebuster (`66t`, imp `39`, peak `z=36`, lateral arc `dy=10`, NO auto-pin), Swinging Neckbreaker (`60t`, imp `32`, peak `z=14`), 3-Tier Shared Irish Whip bit-for-bit identical | **PASS** |
| `[HIGH-GRAPPLE 4/5]` | Hit-stop synchronization, pause/resume bit-exact continuity, mid-air interruption clean recovery (zero stuck grapple or float), rope/corner clamping, and per-tick perf budget | **PASS** |
| `[HIGH-GRAPPLE 5/5]` | `306/306` Pre-High + `282/282` Pre-Medium + `192/192` Original PNG SHA-256 unchanged, `CACHE_VERSION == 26`, `24 × 42` High poses loaded, and all `6` size/facing pairings × `3` damage tiers executed cleanly | **PASS** |

## 3. Complete 19/19 Master Verification Suite Results (`tests/run_all_gates.py`)

| # | Test Suite | Coverage | Result |
|---:|---|---|---|
| 1 | `test_wrestlefest_audio_fidelity_gate.py` | 52/52 SHA-256 WAVs, routing, cooldowns, 0-clip mix (`peak=0.584`) | **PASS (5/5)** |
| 2 | `test_opening_scene_gate.py` | Arcade intro sequence & visual showcase | **PASS (6/6)** |
| 3 | `test_front_grapple_v2_gate.py` | Tier-1 Low Damage (Body Slam, Backbreaker, DDT, Irish Whip), 192/192 SHA-256 | **PASS (5/5)** |
| 4 | `test_medium_damage_grapple_gate.py` | Tier-2 Medium Damage (Vertical Suplex, Piledriver, Headbutt, Shared Whip), 282/282 SHA-256 | **PASS (5/5)** |
| 5 | `test_high_damage_grapple_gate.py` | Tier-3 High Damage (Powerbomb, Spinebuster, Swinging Neckbreaker, Shared Whip), 306/306 SHA-256 | **PASS (5/5)** |
| 6 | `test_m1_navigation_and_saves_gate.py` | Keyboard/controller UI parity, pause safety, career saves, settings | **PASS (5/5)** |
| 7 | `test_m2_hud_readability_gate.py` | HUD readability, F5–F11 toggles, combat invariance | **PASS (3/3)** |
| 8 | `test_m3_m4_ppv_entrances_results_gate.py` | PPV match cards, entrances, post-match results (`2W p99=6.61ms`, `6W p99=8.38ms`) | **PASS (4/4)** |
| 9 | `test_m5_full_playtest_matrix.py` | 12/12 modes + G06 Singles scenario + 184 audio stems | **PASS (4/4)** |
| 10 | `test_full_16frame_expansion_gate.py` | 168 16-frame packs across 24 legends, bright-green gear, gold belt, finishers | **PASS (6/6)** |
| 11 | `test_aerial_ground16_expansion_gate.py` | 24 legends aerial/ground/prop poses | **PASS (6/6)** |
| 12 | `test_grapple16_expansion_gate.py` | 24 legends lockup/tug/headlock/knee/waistlock poses | **PASS (6/6)** |
| 13 | `test_phase1_simulation_gate.py` | 30/60/120 Hz determinism, input buffering, target policy | **PASS (6/6)** |
| 14 | `test_phase2_contact_gate.py` | Swept 3D CCD, mutual trades, Jacobi pushbox, pin breakup | **PASS (6/6)** |
| 15 | `test_phase3_singles_gate.py` | 8-match Singles soak (0 softlocks, 0 NaNs), MASH & TIMING contests | **PASS (6/6)** |
| 16 | `test_phase4_animation_gate.py` | All 33 moves in `MOVE_DEFS` entry/exit continuity + 18 finishers | **PASS (6/6)** |
| 17 | `test_phase5_modes_ai_gate.py` | Tag Team, 24-Legend Royal Rumble soak, Cage, Ladder, Fair AI, 2/4/6W crowded-FX perf | **PASS (6/6)** |
| 18 | `test_royal_rumble_moves_gate.py` | 16 standard RR catalog moves + 24 finishers | **PASS (5/5)** |
| 19 | `test_career_mode_gate.py` | IC & World Heavyweight 6-rung ladders across all 24 legends | **PASS (6/6)** |

## 4. Measured Performance & First-Execution Latency (`tools/benchmark_grapple_perf.py`)

Measured across active High-Damage grapple execution (Powerbomb, Spinebuster, Swinging Neckbreaker; 201 sampled 60 Hz sim + 640×360 render frames per configuration; recorded in `research/high_damage_grapple_v2/perf_benchmark.json`):

| Scenario | Cached Load (All 24 Wrestlers) | 1st-Exec Latency (PB / SB / NB) | Sim `p50` / `p99` | Render `p50` / `p99` | Total Frame `p50` / `p95` / `p99` / `max` | 60 Hz Budget (`16.667 ms`) |
|---|---:|---|---|---|---|---|
| **2W Singles (High Grapple Active)** | `5,427.6 ms` *(startup disk cache)* | `1.922 / 1.669 / 1.651 ms` | `0.108 / 0.238 ms` | `1.450 / 2.437 ms` | **`1.568 / 2.301 / 2.610 / 2.658 ms`** | **PASS (6.4× headroom)** |
| **6W Royal Rumble (High Grapple Active)** | *(shared cache)* | `1.542 / 1.515 / 1.527 ms` | `0.102 / 0.209 ms` | `1.425 / 1.877 ms` | **`1.532 / 1.797 / 1.972 / 2.184 ms`** | **PASS (8.4× headroom)** |
| **6W Crowded-FX Stress (`phase5_modes_ai_gate`)** | *(full match FX)* | — | `0.470 / 0.720 ms` (`p95`) | `5.080 / 7.710 ms` (`p95`) | **`5.590 / 8.400 / 9.510 / 12.040 ms`** | **PASS (0 dropped ticks)** |

- **Zero Runtime Synthesis Stutter:** Because all `24 × 42` Medium and `24 × 42` High sprites are pre-quantized into isolated sidecar disk caches (`mg_v2/` & `hg_v2/`), first execution of Powerbomb, Spinebuster, and Swinging Neckbreaker completes in **`1.5–1.9 ms`** — indistinguishable from normal frames.
