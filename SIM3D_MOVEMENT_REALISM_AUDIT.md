# SIM3D Movement, Physics, Biomechanics, and Wrestling Realism Audit

Status: investigation baseline, 2026-12-02. Scope: Empire Pro Wrestling's 3D exhibition/SIM3D path. This is a partial audit, not a completed state-by-state certification. No project source was changed by the audit.

## Executive summary

1. Paired choreography and authoritative simulation roots are not consistently advanced together. The simulation can assign a final landing position at the end of a throw, creating a large one-tick authoritative relocation. This is a collision and handoff risk; the measurement alone does not prove a visible pop.
2. Movement is tuned for very fast response: ordinary walking stops in three ticks in the sample, and a free-turn path can apply the turn limiter twice per tick.
3. Strike timing and visual limb aiming have separate representations. A shared clock does not prove that the skinned limb contacts the target when gameplay registers a hit.
4. Mass influences grapple outcomes, but spacing correction splits displacement equally, and paired pose scaling primarily considers height rather than the actual load.
5. Distance-driven gait, foot locking, paired IK, staged recovery, and rope visuals already exist. Their behavior across state transitions and match modes needs end-to-end measurement before broad rewrites.

## Architecture

`exhibition3d` fixed-step accumulator -> `MatchSimulation.step_fixed_tick`, wrapped by `prototype.install()` -> movement, collision, interaction manager, and AI -> `render3d.sim_bridge` -> procedural poses, live rig, IK and skinning. Simulation scale is 2.75 px/in (`src/sim_style.py:24`). Exhibition normally advances the simulation at 1.15x before presentation slow motion (`src/exhibition3d.py:1819`). The measurements below use simulation seconds.

## Quantitative baseline

Method: Hogan vs Bret, `prototype.install()`, `play3d.make_match(..., cpu_only=True)`, fixed 60 Hz, seeds 11, 22 and 33, capped at 360 simulated seconds. Wrestler state counts sample both bodies. A separate straight-walk foot-lock probe used the Hogan live rig and footwork evaluator at 76.91 in/s for 300 samples; it was not a rendered-match capture.

| Metric | Observation | Interpretation / initial engineering target | Code |
|---|---|---|---|
| Straight walk | First six ticks: 35.89, 55.03, 65.24, 70.69, 73.59, 75.14 in/s; settled at 76.91 in/s | Brisk athletic pace; consider a slower stalking gait while preserving deliberate fast movement. | `src/main.py:1918`, `src/sim_style.py:32` |
| Stop | 76.91 -> 27.69 -> 9.97 -> 0 in/s in three ticks | Try 0.12–0.25 s for an ordinary stop, with a distinct fast combat plant. | `src/combat_rules.py:24`, `src/main.py:1928` |
| Free turn | 16 degrees/tick for five ticks in one reorientation sample | Configured 480 degrees/s corresponds to 8 degrees at 60 Hz if applied once. Inspect both turn calls. | `src/main.py:1866`, `src/main.py:1907`, `src/sim_style.py:34` |
| Gait cycles | Loaded walk 49.67 in/cycle; run 94.46 in/cycle | Phase should remain displacement-driven; constants do not themselves prove actual foot travel. | `src/render3d/poses.py:405`, `src/render3d/footwork.py:128` |
| Steady walk foot lock | 352 locked-foot samples; mean ankle-to-target error 0.15 in; maximum 1.63 in; maximum within-lock drift 1.63 in | Promising steady-state result; initial goal median <0.5 in and p95 <1 in, with IK saturation recorded. This is not transition coverage. | `src/render3d/footwork.py:185`, `src/render3d/rig_solver.py:495` |
| Largest sim-root jump | 71.42 in in one tick, throw victim -> down, observed in each seed | Investigate sim and render roots together. Reconciliation can be intentional but must not silently break contact, targeting, or visible continuity. | `src/sim_grapple.py:508` |
| Other transition maxima | Throw attacker -> idle 17.01 in; walk -> top rope 28.36 in; pin attacker -> hit 30.61 in; get-up -> idle 14.0 in | Maxima, not averages and not proof of visible popping. Identify the correction source and render-space effect. | `src/render3d/sim_bridge.py:2332`, `src/prototype.py:660`, `src/match_manager.py:3390` |
| Facing transition maxima | Walk -> grapple 108.8 degrees; rope brace -> rebound 179.8 degrees; throw victim -> down 180 degrees | Separate intentional state orientation from visible body rotation; use explicit pivot/roll where needed. | `src/main.py:2337`, `src/sim_grapple.py:548` |
| Five paired grapples | Hogan/Bret, 16 normalized samples per move and both bodies; unsigned knee angles 90.0–160.8 degrees across body slam, vertical suplex, DDT, piledriver, powerbomb | Sparse unsigned angles do not establish absence of hyperextension. | `src/render3d/grapple_library.py:859` |
| Pelvis-to-foot-midpoint proxy | Max horizontal offsets 34.5–37.2 in by move | Not a CoM or balance failure: samples include airborne/horizontal victims. Compute mass-weighted CoM against active support only. | `src/render3d/grapple_library.py:859` |
| Bout durations | Seed 11: 324.17 s, finished; seed 22: 360 s, unfinished; seed 33: 271.32 s, finished | Finished-bout mean 297.74 s; one right-censored bout. Three bouts cannot establish a population mean. | `src/play3d.py:95`, `src/main.py:4421` |

Mean stored horizontal velocity magnitudes by bout were 40.39, 40.63, 46.74 in/s; medians 39.33, 42.91, 67.44 in/s; p95 84.27 in/s in all three. These include non-locomotion states and are velocity fields, not independently measured displacement speed. Walk represented roughly 30–31% and grapple 13–19% of wrestler-ticks.

Research context: [normal walking speed meta-analysis](https://pubmed.ncbi.nlm.nih.gov/21820535/) and [walking/running speed, cadence, and stride study](https://pubmed.ncbi.nlm.nih.gov/17065748/). Targets here are initial design goals, not universal wrestling norms.

## Subsystem findings and corrections

### Locomotion and footwork

- `src/main.py:1855`, `:1907`, `:1918`, `:1928`: Free-facing may turn twice; movement accelerates rapidly and ordinary braking snaps. Apply the rate limit once, and separate acceleration, braking, angular speed, and combat plants by gait. Use upper-body anticipation and foot pivots to preserve responsiveness.
- `src/render3d/footwork.py:88`, `:128`, `:185`: Gait phase is displacement-driven and feet lock, but velocity estimates above 600 in/s are treated as teleports. Tag intentional relocations explicitly and measure planted ankle/toe drift and IK reach across starts, stops, turns, lateral travel, strikes, and releases.
- `src/prototype.py:171`, `:694`, `:1448`: Standing separation uses a 40-in gap and equal displacement, ignores exact coincident centers, and can move roots after the main tick without velocity. Use bounded, inverse-effective-mass correction, deterministic coincident-center handling, and boundary-aware tests.

### Striking and running attacks

- `src/collision_shapes.py:264`, `:285`; `src/render3d/sim_bridge.py:1447`: Gameplay collision and visual aiming use separate representations. The visual clock uses simulation state time, but contact geometry is not proven. Record first accepted hit tick, move ID, simulated hitbox, skinned hand/foot, target surface, and render-facing delta.
- `src/main.py:1484`, `:2031`; `src/render3d/strike_library.py:189`: Running attacks and knockbacks include assigned velocities; the strike library also has authored timing and hit-stop. Preserve these phase definitions while making carry and reaction responsive to approach speed and effective mass. Evaluate running_lariat, running_spear, running_big_boot, and running_dropkick separately.
- Build kinetic-chain layering from support foot through hip, torso, shoulder, and limb; distinguish hits, blocks, misses, follow-through, and punishable recovery. Live limb-to-target error was not measured in this audit.

### Grappling, lifts, and paired choreography

- `src/render3d/sim_bridge.py:2332`, `:2350`; `src/sim_grapple.py:508`, `:521`: The live pair can use grapple_library while final sim reconciliation uses choreo keys. Trace the active source and derive the final authoritative transform from it; move the interaction root continuously or explicitly let the interaction own collision and targeting until release.
- `src/render3d/sim_bridge.py:2302`; `src/sim_grapple.py:106`; `src/render3d/grapple_library.py:859`, `:879`: Lock-up uses socket IK and outcomes consider mass, but pose evaluation is height-oriented and does not take actual mass. Pass a bounded normalized load ratio into lift anticipation, hold, counterbalance, and recovery.
- `src/render3d/grapple_library.py:928`: Mat bounce is an authored damped sine plus a mesh-height clamp. Preserve art direction while calibrating move-specific impact timing, grounding, and absorption. Do not assume the clamp establishes physically correct motion.

### Selling, bumping, stun, and recovery

- `src/render3d/recovery.py:50`, `:63`; `src/sim_style.py:41`; `src/render3d/footwork.py:145`: Staged get-up, ground selling, wear-based duration, and hurt walk exist. Trace hand/knee/foot support through fall -> down -> get-up -> idle and investigate spacing corrections at release. Use damage-zone selling and match context.
- `src/main.py:1830`, `:2061`, `:2179`: Several state-specific vertical accelerations correspond to approximately 335–429 in/s² at the declared scale. Record initial velocity, apex, landing velocity, and contact timing per dive/dropkick; use z(t)=z0+v0*t-0.5*g*t² as a baseline before applying bounded authored assists.

### Ring, ropes, turnbuckles, and collision

- `src/render3d/ropes.py:17`; `src/render3d/sim_bridge.py:857`; `src/main.py:2337`: Rope visuals have a spring-like system; sim rebound follows separate state and vector logic. Share contact/release events and compression phase first, then consider a coupled spring. Animate a shoulder/back plant and pivot.
- `src/prototype.py:660`; `src/env_collision.py:170`: Investigate top-rope and other anchor snaps with synchronized render/sim traces. Measure mesh clearance, tag-apron reach, hot-tag transitions, cage, and rumble behavior; these were not quantified in the audit.

### AI pacing and match psychology

- `src/sim_ai.py:24`, `:44`, `:52`; `src/ai_brain.py:185`: The AI already has three-act pacing, remembered circling direction, ground planning, and weight-aware selection. Fixed rhythms and thresholds might still look periodic or jittery, but this requires traces and visual review.
- Expand seeded, cross-roster match telemetry: direction reversals, repeated moves, action intervals, selling, pin attempts by damage, rope spots, and censored finish times. Compare captured bouts with selected classic heavyweight and athletic wrestling references before tuning probabilities.

## Prioritized roadmap

### P0 — high return, low-to-medium risk

1. Instrument sim and render roots, move/interaction ID, state, facing, and correction source. Investigate throw, pin, get-up, and top-rope discontinuities. Do not assume every authoritative reconciliation is a visible pop.
2. Apply free-turn limiting once per tick. Trial the existing 480 degrees/s as the single-call limit; classify intentionally authored facing resets separately.
3. Trial frame-rate-independent braking `v *= exp(-dt/tau)` with tau 0.06–0.10 s, tuning idle snap and responsiveness together. Keep an explicit quick combat plant.
4. Share rope contact and release timing between simulation and presentation and add a readable brace/pivot.
5. Capture actual live strike contact error before changing gameplay reach.

### P1 — biomechanics and choreography

1. Unify paired-move endpoint ownership and interaction motion.
2. Extend actual skinned-foot measurements to transitions, and add predictive catch-up steps with IK saturation monitoring.
3. Trial bounded load-aware lift timing, e.g. `clamp(1 + 0.2*(load_ratio-1), 0.85, 1.25)`, then tune per move and preserve balance.
4. Improve kinetic-chain sequencing, contact-aware reactions, damage-zone selling, and grounded staged recovery.
5. Establish a larger seeded telemetry and visual-review suite.

### P2 — advanced architecture

1. Shared authoritative interaction/root motion for visual pose, collision, and camera.
2. Contact-driven hand/foot IK, support polygons, mass-weighted CoM estimates, and anatomical reach constraints.
3. Deterministic coupled body/rope spring-damper contact `F=-k*x-c*v`, with bounded energy and a shared release event.

## Regression guardrails

The following gates were not run during the audit. Inspect their actual coverage and run the relevant gates before and after implementation.

| Change | Existing gates | New assertions |
|---|---|---|
| Braking, turning, gait | `tests/test_combat_handoff_phase3_gate.py`, `tests/test_striking_mechanics_gate.py`, `tests/test_non_grapple_env_gate.py` | Turn budget, stopping distance, supported frame-rate consistency, skinned ankle/toe drift, IK saturation across transitions. |
| Strikes and running carry | `tests/test_striking_mechanics_gate.py`, `tests/test_combat_handoff_phase3_gate.py`, `tests/test_non_grapple_env_gate.py` | First hit vs live limb/target, whiff separation, active window, carry continuity and bounded impulse for each named running attack. |
| Paired roots and lifts | `tests/test_grappling_mechanics_gate.py`, `tests/test_combat_handoff_phase3_gate.py`, `tests/test_non_grapple_env_gate.py` | Endpoint parity, classified root discontinuities, impact tick, grip error, mat clearance and mass/height pairings. |
| Ropes and boundaries | `tests/test_non_grapple_env_gate.py`, `tests/test_match_modes3d_gate.py`, `tests/test_federation_rumble3d_gate.py`, `tests/test_title_ladder3d_gate.py` | One contact/release event, bounded energy, no duplicate impacts, cage/ladder/elimination/boundary behavior. |
| Recovery, pin, submission | `tests/test_grappling_mechanics_gate.py`, `tests/test_combat_handoff_phase3_gate.py`, `tests/test_match_modes3d_gate.py` | Support continuity, clearance, pin/kickout sync, no spacing-induced release spike. |
| Tag/apron | `tests/test_tag_team3d_gate.py`, `tests/test_match_modes3d_gate.py` | Reachable tag contact, apron clearance, root continuity, legal-wrestler state. |
| Shared rig / entrances | `tests/test_entrances3d_gate.py` and relevant combat gates | Entrance foot/root continuity, rig loading and match handoff. |

## Outstanding evidence

A complete audit still needs reproducible live hit alignment, sprint/running-attack profiles, all requested transitions and joint extrema, support-aware CoM, tag/rumble scenarios, rope and mesh clearance, and visual comparison against chosen televised matches. Proposed thresholds are engineering starting points, not measured universal standards.
