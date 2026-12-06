# Full Combat Expansion Plan — Remaining Striking Polish + Biomechanical 3D Grappling Overhaul

**Status:** Approved for full autonomous execution (end-to-end through testing & documentation).  
**Rollback Safety:** Preserves all original models (`build/live/*.npz`), textures, Classic 2D mode, and [`scratch/baseline_checkpoint/`](file:///D:/FrontPageSportsProWrestling/scratch/baseline_checkpoint/).

---

## Workstream A — Remaining Striking Polish (All Items from `NEXT_STEPS.md`)

### A1. Directional Player Move-Selection Bindings (`prototype.py` / `strikes.py`)
- Compute player stick alignment relative to the opponent vector inside `prototype.py`'s `handle_action()` (`neutral`, `toward`, `away`, `side`).
- Route directional + button combos cleanly into `trigger_punch()` / `trigger_kick()` while keeping automatic combo/context progression intact when stick is neutral or CPU-controlled:
  - Neutral `A`: `jab` → `straight_punch` → legend heavy (`right_hook` / `forearm_smash` / `overhead_club`)
  - `Toward + A`: `forearm_smash` (or `backhand_chop` on chop specialists)
  - `Away + A`: `body_punch` (step 0/1) / `uppercut` (step 2)
  - Neutral `B`: `low_kick` / `front_kick`
  - `Toward + B`: `big_boot` (powerhouses) / `side_kick` (technicians)
  - `Away + B`: `superkick` / `roundhouse_kick`
  - Close-Range `B` (`< 28 in`): `knee_lift`; Grounded `A`/`B`: `standing_stomp`.

### A2. Southpaw / Stance-Mirroring Support (`strike_library.py`)
- Add `mirror_x: bool = False` to `evaluate_strike()` (and `evaluate_hit_reaction()`):
  - Mirrors lateral COM (`-com_dx`), yaw (`-pelvis_yaw`, `-chest_yaw`), roll (`-torso_roll`), foot pivots (`-support_pivot`, `-rear_pivot`), lead step (`-lead_step_x`), swaps `L ↔ R` hands/poles/arcs/protraction, and swaps `L ↔ R` kicking/support legs + mirrors lateral kick vectors.
  - Verify mathematical symmetry in automated tests (mirrored `jab` drives right hand with left rear anchor and identical joint angle bounds).

### A3. Guard-Break, Counter-Hit & AI Spacing Tuning (`strike_combat.py` / `prototype.py`)
- Wire `knockdown_on_counter` in `StrikeStateMachine` & `evaluate_strike_contact()` when a heavy counter-flagged strike (`uppercut`, `overhead_club`, `roundhouse_kick`, `big_boot`, `superkick`) interrupts an opponent during `strike_anticipation` or `strike_execution`.
- Add guard-stamina drain & **guard break (`stagger`)** when blocking consecutive heavy strikes at low stamina.
- Refine CPU spacing & guard logic in `prototype.py` so AI triggers strikes cleanly within `effective_range_in`.

### A4. Running & Irish-Whip Counter Strikes (`strike_library.py` / `strikes.py` / `sim_bridge.py` / `prototype.py`)
- Expand `STRIKE_LIBRARY` from **18 → 22 moves** with 4 momentum-carrying running strikes:
  1. `running_lariat` (Heavy — high-momentum right-arm clothesline sweeping across upper chest/neck with full torso follow-through)
  2. `running_big_boot` (Heavy — charging sole-first face stopper with athletic lean counterbalance)
  3. `flying_forearm` (Standard — leaping forearm smash driving forward with airborne extension and grounded landing recovery)
  4. `dropkick` (Heavy — athletic double-foot airborne thrust kick with horizontal torso extension and controlled mat-roll landing)
- Integrate running strikes into `prototype.py` (`attack_momentum=True`) and `sim_bridge.py` so live 3D running attacks use the same synchronized biomechanical pipeline.

### A5. Custom Impact Audio & 3D Contact Micro-VFX (`audio_dsp.py`, `sfx.py`, `impact_vfx.py`, `play3d.py`)
- **Audio (`audio_dsp.py` + `sfx.py` + `prototype.py`)**:
  - Synthesize 3 new crisp procedural multi-variant cues (preserving all existing stems & WrestleFest audio gate):
    - `slap_0/1/2` (high-frequency sharp open-hand flesh crack)
    - `club_0/1/2` (dense low-mid thudding double axe-handle club)
    - `body_hit_0/1/2` (hollow solar-plexus thump + air expulsion)
  - Add `"slap"`, `"club"`, `"body_hit"` to `VARIANT_GROUPS`, `SEMANTIC_EVENT_TO_CUE`, and `prototype.IMPACT_SOUNDS`, and dispatch `StrikeDef.sfx_event` cleanly on strike contact!
- **3D Contact Micro-VFX (`src/render3d/impact_vfx.py`)**:
  - Lightweight, zero-overhead screen-projected 3D particle system anchored at exact world `contact_point`:
    - Crisp radial impact starburst / flash ring on clean strike contact (amber-white for standard, gold-red for heavy/counter).
    - Directional sweat-spray droplets ejected along impact velocity vector on head/chest hits (`hit_stop_frames >= 3`).
    - Mat-dust shockwave ring on slams, stomps, and knockdowns (`MAT_H` plane).
  - Rendered cleanly in `play3d.py` overlay pass and `striking_lab.py` / `grappling_lab.py`.

---

## Workstream B — Biomechanical 3D Paired Grappling Overhaul

### B1. Baseline Grappling Capture & Quantitative Audit (`scratch/capture_grapple_baseline.py`)
- Capture current live 3D `choreo.actors()` rendering on `hogan` vs `bret` (plus mismatched `owen` 70" vs `hogan` 79") for 6 core grapples (`BODY SLAM`, `VERTICAL SUPLEX`, `DDT`, `POWERBOMB`, `PILEDRIVER`, `BACKBREAKER`) into `screenshots/grappling_baseline/`.
- Measure exact baseline defects: hand-to-target grip error (in inches), attacker foot slide/float, victim mat-penetration/hover error at impact (`p = 1.0`), elbow/knee angle violations, and single-frame bone rotation jumps.

### B2. Reusable Biomechanical Paired Grappling Architecture (`src/render3d/grapple_library.py`)
- Create a clean, data-driven paired-move solver mirroring `strike_library.py`:
  - **`GrappleDef`**: `move_id`, `display_name`, `move_patterns`, `category` (`slam` | `suplex` | `driver` | `throw` | `breaker` | `submission`), `tier` (`weak` | `medium` | `strong` | `finisher`), `duration_s`, `impact_p`, `damage`, `stamina_cost`, `sfx_impact`, `camera_shake_in`, `hit_stop_frames`, `vfx_kind`, `phases`.
  - **12 Full Biomechanical Paired Grapple Throws**:
    1. `body_slam` (Fire Pro scoop → quarter-turn carry → flat-back slam)
    2. `vertical_suplex` (Delayed front-facelock hoist → inverted apex hold → synchronized backward fall)
    3. `ddt` (Front-facelock wrench → backward drop + victim retrograde spike)
    4. `powerbomb` (Bent waistlock → upright shoulder stack → violent sit/forward slam)
    5. `piledriver` (Inverted hoist → poised hold → seated thigh-pocket spike → topple)
    6. `german_suplex` (Rear waistlock → deep squat → bridging overhead release)
    7. `backbreaker` (Horizontal cradle scoop → drop to one knee across lumbar spine → mat roll)
    8. `hip_toss` (Side hip entry → rotational fulcrum flip → flat-back bump)
    9. `snapmare` (Headlock over shoulder → kneeling forward roll to seated stun)
    10. `arm_drag` (Wrist/shoulder pivot → crisp whip flip)
    11. `spinebuster` (Explosive double-leg scoop → 90° pivot → kneeling flat-back slam)
    12. `chokeslam` (One-hand throat hoist → high suspension flail → thunderous downward slam)
  - **4 Live 3D Submission Holds** (`sharpshooter`, `sleeper_hold`, `boston_crab`, `figure_four`) + **Upgraded Collar-and-Elbow Lock-Up** (`evaluate_lockup`) with proper anatomical elbow poles!
  - **Core Paired Solver Innovations**:
    1. **Real Dual-Rig Scale Compensation**: Uses true `atk_rig.height` and `vic_rig.height` so `owen` (70") vs `hogan` (79") stays mathematically locked without floating hands or clipping torsos.
    2. **Continuous Surface-Socket Hand IK with Smooth Grip Blending**: Computes attacker left/right world hand targets on the *posed victim's actual surface joints* (`collar`, `facelock`, `waist`, `cradle`, `thigh_hook`, `throat`, `wrist`, `ankles`), smoothly crossfading grip weights (`0 → 1`) across transitions (zero 1-frame hand teleports!) AND supplying explicit anatomical elbow pole vectors to `LiveRig._chain_ik()`.
    3. **Planted Attacker Foot IK & Weight-Bearing Base**: Pins attacker feet on the mat during grounded scoops, lifts, carries, and holds (`0.00 in` unintended foot slide), stepping deliberately during quarter-turn carries (`body_slam`, `spinebuster`).
    4. **Mesh-Aware Floor Anti-Penetration & Mat-Bounce Physics**: Clamps victim lowest bone/surface flush onto `MAT_H` at impact (`p = 1.0`), adding realistic flat-back mat bounce (`p ∈ [1.0, 1.25]`), secondary limb flop, and breathing sell.

### B3. Live SIM3D Integration (`sim_bridge.py`, `prototype.py`, `play3d.py`)
- Route live paired throws in `sim_bridge.rig_pair_sprites()` through `grapple_library.evaluate_grapple_pair()` passing real `hands` and `feet` IK overrides directly into `_live_item()`!
- Upgrade `_live_lockup()` with explicit anatomical elbow pole vectors and upgrade `_live_submission()` to support all 4 holds (`Sharpshooter`, `Sleeper`, `Boston Crab`, `Figure-Four`).
- Trigger synchronized mat-dust shockwave VFX + impact audio (`slam` / `slam_heavy` / `slam_finisher`) at exact `p = 1.0` impact.

### B4. Dedicated Interactive 3D Grappling Lab (`src/grappling_lab.py` & `launch_grappling_lab.bat`)
- Companion visual inspection tool to `striking_lab.py`:
  - Cycles all 12 grapple throws + 4 submissions + collar-and-elbow lock-up (`17` paired animations).
  - Playback speed (`0.10x`–`1.50x`), pause, single-frame step, auto-repeat, 4 camera angles (`Front`, `Side`, `Rear`, `3/4 Broadcast`), debug overlays (dual skeletons, grip-socket lines & distance telemetry, mat-contact ring, COM marker), mismatched build tester (`hogan` vs `bret`, `owen` vs `hogan`, `bret` vs `warrior`), contact micro-VFX preview, and headless `--capture` contact-sheet mode.

### B5. Frame-by-Frame Visual Inspection & Iterative Polish
- Render contact sheets for all 12 grapple throws + 4 submissions + lock-up (`screenshots/grappling_final/`), visually inspect every move with `read_file`, catch any hand-clipping / torso-overlap / mat-floating defects, iterate until clean, and assemble Before-vs-After comparison sheets (`screenshots/grappling_comparisons/`).

---

## Workstream C — Automated Verification, Full Regression & Documentation

1. **Expand `tests/test_striking_mechanics_gate.py`**: Add tests for all 22 strikes (including 4 running strikes), `mirror_x` southpaw symmetry, directional bindings, counter-hit knockdown, guard-break stagger, new audio cues (`slap`, `club`, `body_hit`), and `impact_vfx`.
2. **Create `tests/test_grappling_mechanics_gate.py`** (and register in `tests/run_all_gates.py`):
   - Completeness & timing for all 12 grapples + 4 submissions + lock-up.
   - Multi-build height-mismatch test (`owen` 70" vs `hogan` 79", `hogan` 79" vs `bret` 72"): finite skin matrices, anatomical elbow/knee limits, hand-to-grip socket proximity, grounded attacker foot stability, and victim mat-flush impact (`|z_err| <= 2.5 in`).
   - 120-grapple continuous stress test (lock-ups, throws, reversals, submissions, mat landings).
   - Live SIM3D `MatchSimulation` paired-grapple integration test.
3. **Run Full Regression Suite**: Verify **all 24+ gates** (including `test_wrestlefest_audio_fidelity_gate.py`, all 16 `test_render3d_*` gates, core phase gates, striking gate, and grappling gate) pass with ZERO regressions.
4. **Documentation Deliverables**:
   - [`GRAPPLING_RESEARCH.md`](file:///D:/FrontPageSportsProWrestling/GRAPPLING_RESEARCH.md) (Created)
   - [`COMBAT_EXPANSION_PLAN.md`](file:///D:/FrontPageSportsProWrestling/COMBAT_EXPANSION_PLAN.md) (This document)
   - `GRAPPLING_ARCHITECTURE.md`
   - `GRAPPLE_LIBRARY.md`
   - `GRAPPLING_QUALITY_REPORT.md`
   - Updated `TEST_RESULTS.md`, `MOVE_LIBRARY.md`, `KNOWN_ISSUES.md`, and `NEXT_STEPS.md`.
