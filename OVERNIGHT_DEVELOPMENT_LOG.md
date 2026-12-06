# Overnight Autonomous Development Log — 3D Wrestling Striking Overhaul

**Project:** Front Page Sports: Pro Wrestling (`D:\FrontPageSportsProWrestling`)  
**Branch:** `3d-overhaul` (Baseline HEAD `1bf7079`)  
**Mode:** Full autonomous end-to-end execution (Research → Audit → Architecture → Implementation → Visual Iteration → Full Library → Combat Sync → Test Lab → Automated Verification → Documentation).

---

## Phase 1 — Research & Reference Analysis
- Researched human striking biomechanics (ground-up kinetic chain, hip-before-shoulder X-factor separation, knee flexion, rear heel pivot, kicking counterbalance, support-foot locking, elbow/knee anatomical limits).
- Studied arcade/sim wrestling strike timing, anticipation, hit-stop, and presentation across *WWE 2K*, *WWF No Mercy*, *WWF WrestleMania 2000*, *WWE SmackDown! Here Comes the Pain*, *WWE Day of Reckoning*, *AEW Fight Forever*, *Fire Pro Wrestling World*, and *WWF WrestleFest*.
- Authored [`STRIKING_RESEARCH.md`](file:///D:/FrontPageSportsProWrestling/STRIKING_RESEARCH.md) with sources and engine-specific biomechanical design constraints.

## Phase 2 — Project Audit & Rollback Checkpoint
- Audited rendering, simulation, and rigging pipeline:
  - Python 3.13 + `pygame-ce 2.5.8` + `moderngl 5.13.0` + `numpy`.
  - Live 3D characters (`build/live/<legend>.npz`: `hogan`, `bret`, `owen`, `warrior`, `perfect`, `dibiase`) using 24-bone Mixamo skeletons driven by `src/render3d/live_rig.py`, `footwork.py`, `strikes.py`, `sim_bridge.py`, and `src/prototype.py`.
- Created non-destructive rollback checkpoint in [`scratch/baseline_checkpoint/`](file:///D:/FrontPageSportsProWrestling/scratch/baseline_checkpoint/) (`pre_overnight.patch`, 123,439 bytes + 8 copied core source files).
- Verified baseline 3D regression gates (`16/16` `test_render3d_*.py` passing before edits).

## Phase 3 — Baseline Visual Capture & Root-Cause Diagnosis
- Built [`scratch/capture_baseline.py`](file:///D:/FrontPageSportsProWrestling/scratch/capture_baseline.py) and captured 6 legacy strikes (`jab`, `cross`, `hook_step2`, `front_kick`, `roundhouse`, `uppercut`) in [`screenshots/striking_baseline/`](file:///D:/FrontPageSportsProWrestling/screenshots/striking_baseline/).
- Visually inspected rendered contact sheets and analyzed [`baseline_metrics.json`](file:///D:/FrontPageSportsProWrestling/screenshots/striking_baseline/baseline_metrics.json):
  - **152.2°–156.4° single-frame forearm flips** and **0.1° elbow collapse** (`hook_step2`, `roundhouse`).
  - **9.28–11.85 in support-foot sliding** (`jab`, `cross`).
  - **3.05 in vertical floating** and backward arm-wing flailing (`front_kick`).
  - **14.1–58.0 in hitbox desynchronization** (`front_kick` active hitbox fired at `u=0.22` while the boot was 58.04 in away from the opponent).

## Phase 4 — Skeletal IK, Grounding & Blending Foundation
- Upgraded [`src/render3d/live_rig.py`](file:///D:/FrontPageSportsProWrestling/src/render3d/live_rig.py):
  - Precomputed dense boot vertex subsets (`_foot_sub["L"/"R"]`) for support-foot-aware grounding in `skin_mats()`.
  - Upgraded `_chain_ik()` with `(wrist_xyz, elbow_pole_xyz)` pole hints, `[34°..166°]` elbow bounds, singularity-safe pole orthogonalization, and ribcage-cylinder torso clearance (`0.095 * height`).
  - Upgraded `_leg_ik()` with `[32°..170°]` knee bounds.
  - Added `model_hands()` and `last_hands` tracking.
- Upgraded [`src/render3d/footwork.py`](file:///D:/FrontPageSportsProWrestling/src/render3d/footwork.py):
  - Added `fade_hands()` and world-space wrist memory inside `remember_feet()` for seamless hand crossfading across state transitions.

## Phase 5 — Foundational Six-Strike Library & Visual Iterations (v1 → v2)
- Created [`src/render3d/strike_library.py`](file:///D:/FrontPageSportsProWrestling/src/render3d/strike_library.py) with `StrikeDef`, `StrikeKeyframe`, bounded easing curves (`ease_curve`), `evaluate_strike()`, and `evaluate_hit_reaction()` (9 matched reaction profiles).
- **Iteration v1** ([`screenshots/striking_v1/`](file:///D:/FrontPageSportsProWrestling/screenshots/striking_v1/)): Visually inspected all 6 foundational strikes (`jab`, `straight_punch`, `right_hook`, `front_kick`, `low_kick`, `forearm_smash`). Caught 5 defects:
  1. Low guard hand height (chest instead of chin).
  2. Close-range head crowding at 36 in spacing.
  3. 86°/frame arm velocity spike from 4th-power snap curve.
  4. Slightly low front-kick solar-plexus target.
  5. Outstretched defender hands on `body_fold`.
- **Iteration v2** ([`screenshots/striking_v2/`](file:///D:/FrontPageSportsProWrestling/screenshots/striking_v2/)): Fixed all 5 defects and verified visually across heavyweight (`hogan`, 79 in) and cruiserweight (`owen`, 70 in) vs `bret` (72 in). Achieved `0.00 in` support XY slide, `0.38–1.30 in` Z drift, `24°–32°` hip–shoulder X-factor, and crisp silhouette readability.

## Phase 6 — Full 18-Move Expansion & Visual Outlier Polish (v3)
- Expanded [`src/render3d/strike_library.py`](file:///D:/FrontPageSportsProWrestling/src/render3d/strike_library.py) to all 18 required moves (`left_hook`, `uppercut`, `backhand_chop`, `open_hand_slap`, `overhead_club`, `body_punch`, `side_kick`, `roundhouse_kick`, `big_boot`, `superkick`, `knee_lift`, `standing_stomp`).
- Rendered all 18 contact sheets via [`scratch/inspect_all18.py`](file:///D:/FrontPageSportsProWrestling/scratch/inspect_all18.py) and visually inspected every expanded move.
- Built [`scratch/diag_jumps.py`](file:///D:/FrontPageSportsProWrestling/scratch/diag_jumps.py) using orthonormal `bone_mats()` to investigate single-frame foot/shin spikes (`103°–147°`) on `side_kick`, `roundhouse_kick`, and `superkick`.
  - **Root cause**: Tight chamber radii (`0.356 * Lg` on `superkick`) passed right along the 32° knee clamp sphere while `kick_toe` flipped sign vertically.
  - **Fix**: Widened chamber radii to athletic `~0.46–0.56 * Lg`, smoothed `kick_toe` orientation, kept `roundhouse_kick` re-chamber along its outside arc, and boosted `big_boot`/`superkick` forward drive.
  - **Result**: `superkick` execution peak dropped **`147.0° → 39.3°`**, `big_boot` dropped to **`41.0°`** (contact distance `10.96 → 8.99 in`), `side_kick` dropped **`103.8° → 58.0°`**, and `roundhouse_kick` dropped **`111.7° → 63.1°`**.

## Phase 7 — Synchronized Combat State Machine, Hit Detection & Game Integration
- Created [`src/render3d/strike_combat.py`](file:///D:/FrontPageSportsProWrestling/src/render3d/strike_combat.py):
  - 13-state validated combat graph (`COMBAT_STATES`, `VALID_TRANSITIONS`), 0.16s input buffering, swept 3D limb-to-cylinder `Hurtbox3D` hit detection, facing/range/posture validation, duplicate-hit prevention, and hit/block/miss outcomes.
- **Bugs Caught & Fixed During Integration & Testing**:
  1. **`StrikeStateMachine.strike_u` timing drift**: Dividing `strike_elapsed` by `whiff_duration_s` before contact slowed startup and shifted contact frames. Fixed to divide by `active_strike.duration_s`, allowing `u > 1.0` cleanly during whiff overrun.
  2. **`jab` skipping `follow_through` state**: On short 20-frame jabs, `u_raw > act_hi` and `u_raw >= fol_u` both evaluated true on frame 12. Fixed with `elif` and `fol_u = max(..., act_hi + 1.5 / tf)` so every strike traverses all required lifecycle states cleanly.
  3. **Missing local `math` import in `prototype.py` `trigger_kick()`**: Added local `import math as _m`.
- Integrated into [`src/render3d/strikes.py`](file:///D:/FrontPageSportsProWrestling/src/render3d/strikes.py), [`src/render3d/sim_bridge.py`](file:///D:/FrontPageSportsProWrestling/src/render3d/sim_bridge.py), and [`src/prototype.py`](file:///D:/FrontPageSportsProWrestling/src/prototype.py) (shared `STRIKE_LIBRARY` source of truth for visuals, active windows, durations, hitboxes, open-hand fist morphs, and matched opponent hit reactions).

## Phase 8 — Visual Testing Environment & Before/After Comparisons
- Built [`src/striking_lab.py`](file:///D:/FrontPageSportsProWrestling/src/striking_lab.py) and [`launch_striking_lab.bat`](file:///D:/FrontPageSportsProWrestling/launch_striking_lab.bat) with full interactive controls, debug overlays (skeleton, RGB joint axes, active hitbox, opponent hurtbox, root & foot markers), opponent modes, and headless capture.
- Captured and visually inspected contact-frame overlays in [`screenshots/striking_lab/`](file:///D:/FrontPageSportsProWrestling/screenshots/striking_lab/) — **6/6 foundational strikes registered exact `HIT` outcomes** on contact frame with hitboxes centered on target anatomy.
- Built [`scratch/make_comparisons.py`](file:///D:/FrontPageSportsProWrestling/scratch/make_comparisons.py) and generated 6 Before-vs-After comparison sheets in [`screenshots/striking_comparisons/`](file:///D:/FrontPageSportsProWrestling/screenshots/striking_comparisons/).

## Phase 9 — Automated Verification, Regression Suite & Final Deliverables
- Created [`tests/test_striking_mechanics_gate.py`](file:///D:/FrontPageSportsProWrestling/tests/test_striking_mechanics_gate.py) and registered it in [`tests/run_all_gates.py`](file:///D:/FrontPageSportsProWrestling/tests/run_all_gates.py): **7/7 gates passed**, including a **420-strike continuous combat stress test** (245 hits, 70 blocks, 105 whiffs, 0 corruptions), 30/60/120 Hz FPS-independence check, 3-build × 18-move + 9-reaction anatomical check, and live `MatchSimulation` integration test.
- Full 23-gate regression validation & live match smoke test recorded in [`TEST_RESULTS.md`](file:///D:/FrontPageSportsProWrestling/TEST_RESULTS.md).
