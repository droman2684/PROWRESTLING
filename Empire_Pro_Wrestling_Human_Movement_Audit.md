# Empire Pro Wrestling — Human Movement & Animation Audit

**Purpose:** Identify and correct the systemic causes of unnatural human movement in an existing 3D wrestling game without unnecessarily rewriting gameplay, replacing models, or breaking existing moves.

**Audience:** An autonomous coding agent (Gemini, Codex, or equivalent) working in the existing repository.

**Operating assumption:** The engine, rig format, animation sources, physics implementation, and current architecture are not yet verified. Discover them before making engine-specific decisions. All numerical thresholds below are provisional engineering targets, not medical or anatomical absolutes; calibrate them to the actual model, units, style, and reference footage.

## 1. Assignment and operating rules

Act as a senior gameplay animation engineer, technical animator, and QA engineer. Perform an evidence-led audit of the full path from input or AI intent to the final rendered skeletal pose. The primary reported symptoms are arms flailing, abnormal walking steps, and neck/head instability. Also identify foot sliding, joint twisting, poor balance, abrupt transitions, and inconsistent contact during wrestling moves.

- Preserve gameplay rules, controls, move lists, damage, collision behavior, UI, and existing assets unless a change is demonstrably necessary and documented.
- Do not assume the problem is bad animation clips; investigate rigging, retargeting, transform spaces, update order, controller conflicts, root motion, IK, physics and rendering.
- Start with a read-only audit. Do not change production behavior until baseline evidence and a ranked diagnosis are recorded. Diagnostic tooling may be added in an isolated branch.
- Work in small, reversible changes. Inspect repository status first; preserve uncommitted user changes. Never reset, overwrite or delete unrelated work. Use commits or patches only if repository policy permits.
- Use existing local build and test workflows. Do not download assets, add paid services, alter licensing, or introduce major dependencies without approval. If a needed capability is unavailable, document a fallback.
- Do not disguise problems by globally freezing bones, disabling all reactions, increasing damping indiscriminately, slowing gameplay, or hiding unstable poses behind camera cuts.
- Do not claim visual quality based solely on numerical tests. Capture comparable visual evidence; mark any review that cannot be performed as pending.
- If running unattended, proceed through safe reversible tasks; stop before destructive changes, broad architectural replacement, or decisions requiring user approval. Do not block the entire audit because one subsystem cannot be tested.

## 2. Deliverables and workspace

Create a documentation directory consistent with repository conventions (suggested `docs/animation_audit/`). Store large captures outside source control if appropriate. Produce:

| Deliverable | Required contents |
|---|---|
| `00_inventory.md` | Engine/version, rig and asset inventory, build commands, relevant paths, current architecture |
| `01_baseline.md` | Reproduction steps, environment, test cases, clips/screenshots, metrics and observed defects |
| `02_pose_pipeline.md` | Actual frame/update flow, transform spaces, bone writers, ownership conflicts |
| `03_findings.md` | Evidence-ranked defects, root causes versus hypotheses, proposed remedies and risks |
| `04_remediation_plan.md` | Ordered changes, dependencies, acceptance gates, rollback plan |
| `05_validation.md` | Before/after metrics and visual evidence, regression test results, known limitations |
| `06_handoff.md` | Changes made, remaining issues, commands to reproduce, next work |
| `metrics/` | Structured per-frame data and summaries, with units and schema |
| `captures/` | Named baseline and comparison videos or frame sequences, where possible |

Do not fabricate results or declare a test passed if it was not run. Use statuses `PASS`, `FAIL`, `NOT RUN`, `BLOCKED`, and `NEEDS VISUAL REVIEW`.

## 3. Phase A — Repository and asset inventory

1. Identify the engine and version from project files, package manifests, build configuration and runtime logs. Identify language, target platforms and animation/physics libraries.
2. Locate entry points, player and AI controllers, character scene/prefab, skeleton, animation player/state machine, procedural pose code, IK solvers, physics/ragdoll controllers, hit reactions, grapple logic and camera/render code.
3. Inventory animation sources: imported clips, motion capture, hand-keyed animations, runtime-generated poses, additive layers, blend trees and paired moves. Record names, lengths, frame rates, loop settings, root-motion channels and retargeting settings.
4. Inventory each representative wrestler rig: hierarchy, rest pose, bind pose, bone names, local axes, scale, mesh skinning, root and pelvis conventions, twist bones, neck/head chain, hand/foot/toe bones and collider mappings.
5. Identify whether different models share a skeleton or use retargeting. Compare body proportions and any per-character overrides.
6. Run the existing build/tests before changes. Record failures that predate the audit, engine settings, frame-rate cap, physics timestep, input scheme and current revision.

**Gate A:** A new engineer can locate each major subsystem and launch the baseline. If a build fails, document the failure and continue static inspection rather than inventing runtime results.

## 4. Phase B — Reproduce and capture the defects

Use a fixed camera, consistent lighting, flat ring surface, identical model and deterministic input sequences where supported. Disable unrelated random AI behavior for diagnostic runs. Capture front, side, rear and three-quarter views; use normal speed, quarter speed and frame stepping. Record both skeleton and skinned mesh, since a stable skeleton with a distorted mesh points to skinning or bind-pose issues.

Run at least the following scenarios with player and AI control where applicable:

| ID | Scenario | What to inspect |
|---|---|---|
| B01 | Idle for 10 seconds | Unintended drift, arm/head jitter, breathing |
| B02 | Wrestling stance for 10 seconds | Guard stability, knees, balance |
| B03 | Walk forward 5–10 m or equivalent ring distance | Steps, foot locks, stride, pelvis |
| B04 | Walk backward and strafe both directions | Foot crossing, wrong blend, torso control |
| B05 | Start/stop repeatedly | Sliding, popping, momentum |
| B06 | Turn 45/90/180 degrees in both directions | Pivot foot, head tracking, rotation |
| B07 | Walk to run to walk | Phase continuity, speed mismatch |
| B08 | Single left/right punch from idle and guard | Anticipation, torso chain, arm control |
| B09 | Repeated punches and interrupted punch | Layer conflicts, recovery, joint speeds |
| B10 | Left/right kick | Support foot, pelvis, knee, recovery |
| B11 | Receive light/heavy hit | Head control, reaction, return to stance |
| B12 | Enter, hold, exit grapple | Hand contacts, paired alignment, foot support |
| B13 | Representative throw and knockdown | Sync, impact, physical transition |
| B14 | Get up from front/back fall | Support limbs, floor penetration |
| B15 | Move against ropes/corner/opponent | Collision versus animation displacement |
| B16 | Rapid direction and action changes | Transition discontinuity, stale targets |
| B17 | Repeat B03/B06/B08/B13 at 30/60/120 FPS if supported | Frame-rate dependence |
| B18 | Repeat on small/large wrestlers | Retargeting and reach differences |

For each scenario record reproduction command or input script, character, camera, clip/state, build revision, timestamps, observed symptom, severity and repeatability. Repeat each reproducible baseline at least three times where practical. Use engine-native capture or local video tools if available. Do not invent missing footage.

**Gate B:** Each reported symptom has a reproducible case or explicit explanation of why reproduction is blocked.

## 5. Phase C — Trace the complete pose pipeline

Draw the actual pipeline, not an assumed ideal pipeline. Trace code and instrument runtime execution from input through movement, animation evaluation, retargeting, IK, constraints, physics and final rendering. The following is a conceptual starting point; engine scheduling may require a different implementation.

```text
Input / AI intent
  -> gameplay action state and movement request
  -> locomotion and action state machine
  -> clip sampling / procedural base pose
  -> retargeting and masked/additive blending
  -> root-motion / collision reconciliation
  -> contact IK and anatomical correction
  -> physics blending / reaction ownership
  -> final pose and skinning
```

### C1. Bone writer matrix

For every significant bone or chain, record all readers and writers, file/function, update callback, execution order, coordinate space, weight and applicable states. Include animation engine implicit writers, procedural scripts, look-at controls, IK, ragdoll and network interpolation if present.

| Chain | State | Base owner | Permitted overlays | Final writer | Evidence |
|---|---|---|---|---|---|
| Head/neck | Idle | Discover | Discover | Discover | file:line / trace |
| Arms | Punch | Discover | Discover | Discover | file:line / trace |
| Legs/pelvis | Walk | Discover | Discover | Discover | file:line / trace |
| Full body | Fall | Discover | Discover | Discover | file:line / trace |

Audit for: competing absolute rotations, additive transforms applied twice, stale overrides after state exit, look-at applied to both parent and child, physics and animation controlling the same chain, interpolation performed twice, and modifications occurring after final skinning evaluation.

### C2. Transform and timing audit

- Verify local versus parent/global/world-space transforms, rest-pose-relative rotations, multiplication order, quaternion normalization, shortest-path interpolation and consistent handedness/axis conventions.
- Find degrees/radians mistakes, Euler discontinuities, accumulated rotations, negative or nonuniform scale, NaN/Inf values and inconsistent bone indexing.
- Verify that animation sampling, physics ticks, rendering and IK use appropriate time sources. Detect frame-dependent increments and incorrect delta-time use.
- Log root and pelvis movement separately; detect motion applied by both clip and character controller.
- Check that animation state changes reset or intentionally preserve blend weights, IK targets, timers and physics ownership.

### C3. Isolation experiments

Use a debug-only configuration to evaluate the base clip alone, then add one layer at a time. Keep movement and collision inputs constant where feasible. Capture poses before and after each stage. Toggle procedural arm swing, guard overlay, head tracking, IK, root correction, physics reactions and ragdoll independently. If disabling a layer removes a symptom, inspect its inputs and implementation before concluding that the layer itself should be removed.

**Gate C:** Every major chain has a documented owner and each reported defect has a supported cause or explicit ranked hypotheses with a next diagnostic experiment.

## 6. Phase D — Rig, skinning and retargeting

- Compare skeleton rest transforms with imported animation reference poses (T-pose/A-pose differences). Confirm hierarchy and bone mapping, including left/right symmetry and twist bones.
- Verify each local joint axis by rotating one joint at a time in a debug scene. Elbows/knees should bend along their intended axes; shoulders/hips need multi-axis movement.
- Inspect normalized skin weights and vertices around neck, shoulders, elbows, wrists, hips and knees. Check bind/inverse-bind transforms, disconnected vertices, and excessive influence from unrelated bones.
- Validate scale and units from asset import to physics world. Check animation retargeting translation policies; ordinarily avoid transferring arbitrary limb-bone translation across differently sized characters unless intentionally authored.
- Compare raw source motion, retargeted skeleton and final skinned mesh. Determine whether artifacts arise before or after retargeting.
- Evaluate each representative model. Avoid fixing one wrestler by hardcoding offsets that break another.

**Gate D:** Rest pose is stable, bone axes are verified, no unexplained bone stretching occurs, and model-specific retargeting deviations are documented.

## 7. Phase E — Diagnostic laboratory and metrics

Build or extend a developer-only animation inspector, preferably using existing engine debug facilities. Keep it off in release builds. Minimum capabilities:

- Select wrestler, animation/state, camera and reproducible scenario; pause, scrub, frame step, loop and slow motion.
- Show skeleton, local joint axes, root/pelvis, contact targets, support foot, collision capsules, IK pole vectors and approximate center of mass (label as estimate unless calculated from validated segment masses).
- Display current state, clip time, blend weights, active writers, IK residuals, physics ownership and per-frame warnings.
- Toggle layers independently and capture before/after poses. Use a stable test ring and optional grid.
- Export CSV or JSONL telemetry, with metadata and stable scenario IDs. Avoid logging every frame in production.

Suggested telemetry schema (adapt to engine):

```text
run_id, revision, character_id, scenario_id, frame, time_s, dt_s,
state, clip_id, clip_phase, layer_id, layer_weight, bone_id,
local_qx, local_qy, local_qz, local_qw,
world_x, world_y, world_z, angular_speed_deg_s,
root_x, root_y, root_z, pelvis_x, pelvis_y, pelvis_z,
contact_state, target_x, target_y, target_z, ik_error_m,
physics_owner, warning_code
```

Collect data after each meaningful stage where available. For joint angular speed use normalized quaternions and shortest angular difference `2*acos(clamp(abs(dot(q_prev,q_now)),0,1))/dt` (radians/sec, convert to degrees/sec). For planted-foot drift measure horizontal distance from its world-space lock position during the intended contact interval; do not classify the swing phase as sliding. Distinguish sole/heel/toe reference points from ankle bone positions. Compare floor penetration against actual contact geometry. Evaluate root trajectory against actual collision-resolved movement, not simply requested speed.

Use known contact annotations if available; inferred contacts should be labeled and validated visually. Compute median, p95, maximum and event counts, not just averages. Preserve raw logs for outliers.

**Gate E:** At least one baseline scenario can be replayed with reliable per-frame pose and contact evidence. If visual tooling is unavailable, provide logging and exact manual review steps instead.

## 8. Phase F — Diagnose and correct the three primary symptoms

### F1. Flailing arms

Inspect idle, walking, guard, punches, hit reactions and transitions. Determine whether the defect exists in the raw clip, retargeted pose, blended pose or final pose.

| Observed behavior | Investigate first | Candidate correction |
|---|---|---|
| Arms swing wildly during walking | Procedural swing amplitude, speed units, competing guard layer | Use authored locomotion, state-specific masks and bounded additive motion |
| Arm suddenly flips | Euler wrapping, quaternion interpolation, IK pole instability | Correct interpolation and stable elbow pole targets |
| Punch resembles independent arm rotation | Missing pelvis/spine/clavicle sequence | Author or retarget coordinated full-body motion |
| Arms move after strike ends | Stale overlays or IK targets | Explicit state exit cleanup and recovery blend |
| Elbow bends backward | Joint axes, rig mapping, solver constraints | Correct axes and anatomical constraints |
| Shoulders distort while bones look correct | Skin weights, bind transforms | Correct model import or skinning |

Perform each intervention independently and rerun B01, B03, B08 and B09. Use motion references for shoulder rhythm, elbow flexion and guard recovery. Do not impose ordinary walking arm swing on a wrestler maintaining a guard.

### F2. Unnatural steps and foot sliding

1. Identify whether clips contain root motion, in-place locomotion or procedural steps. Establish exactly one authoritative displacement path, with collision reconciliation.
2. Compare intended travel speed to clip stride and cadence. For a full gait cycle, speed equals cycle displacement divided by cycle duration. For in-place clips, estimate implied travel speed from foot trajectories and contact timing. Avoid double counting stride length.
3. Inspect contact, loading, midstance, push-off and swing. Use heel/toe contacts appropriate to the gait; a wrestling shuffle may not resemble a casual heel-to-toe walk.
4. Confirm pelvis shifts toward the support leg and the swing foot clears the floor. Ensure joint reach is feasible for each body type.
5. Build contact-aware foot IK only after base gait and speed are sound. Lock a world-space contact anchor at planting, solve knee/ankle orientation with a stable pole vector, and blend smoothly in/out at contact changes. Allow heel/toe roll, controlled unlocking during pivots and collision-induced steps. Limit pelvis correction to reachable and visually plausible ranges.
6. Match blend-tree speeds and gait phases; use start/stop, turn-in-place, backward and lateral clips when appropriate. Do not simply play the same forward gait sideways.
7. Test obstacles, ring edges, ropes, collisions, rapid reversals and multiple frame rates. Never let foot IK pull a wrestler through a collision barrier.

### F3. Neck and head instability

1. Examine neck/head local and world rotations, parent spine motion, look-at targets, skeletal mapping and physics joints. Record whether the instability is local neck motion or inherited torso movement.
2. Disable individual layers in diagnostic mode. Test target discontinuity, target coinciding with head position, incorrect aim axis, parent-space mismatch, duplicate look-at and ragdoll drive conflict.
3. Use a stable head target and a rest-relative swing/twist envelope calibrated to the rig. Distribute intentional rotation across neck and upper spine; avoid applying the full aim rotation to each bone independently.
4. Use bounded, time-based interpolation and deliberate recovery after impacts. During normal idle and locomotion the head should remain controlled, not mechanically frozen. During falls or selling, allow context-appropriate movement without unbounded oscillation.
5. If physics participates, inspect angular drive stiffness/damping, inertia, connected-body collision, joint anchors and ownership transitions. Tune with the actual fixed timestep; do not set arbitrary high stiffness without stability testing.
6. Rerun idle, walking, turning, punch reception and knockdown tests; compare head orientation and angular velocity traces against references and baseline.

**Gate F:** Each correction has an isolated before/after reproduction, evidence of improvement, and no new regression in the affected movement states. If several causes coexist, fix foundational issues before tuning symptoms.

## 9. Phase G — Establish a reusable human movement framework

Do not build a new framework if the existing engine architecture already provides the needed primitives. Extend it where feasible. Separate these responsibilities explicitly:

| Component | Responsibility |
|---|---|
| Action controller | Select legal moves and gameplay timing |
| Locomotion controller | Desired velocity, facing, acceleration, gait selection |
| Base pose evaluator | Full-body animation sampling, synchronized clip phases |
| Overlay manager | Explicit body masks, additive reference poses, priority and blend lifecycle |
| Contact solver | Feet, hands, grip targets, pelvis compensation |
| Constraint layer | Rig-relative joint limits and stable joint axes |
| Reaction controller | Context-dependent hit reactions and recovery |
| Physics bridge | Defined transitions between animation, partial physics and ragdoll |
| Diagnostics | Read-only inspection, metrics, deterministic replay and debug toggles |

### G1. Anatomical constraints

Define joint limits per rig in local/rest-relative space, preferably using swing/twist or hinge-aware representations rather than naive per-axis Euler clamps. Use soft approaches to limits where appropriate. Ensure constraints and IK do not create contradictory targets. Record exceptions for stylized wrestling moves. Never use a universal angle table as a substitute for rig validation.

- Elbow/knee: establish dominant flexion axis, prevent unsupported backward bend and excess twist; accommodate model-specific joint construction.
- Shoulder/hip: support multi-axis rotation and natural clavicle/pelvis contribution, avoiding singularities.
- Wrist/ankle: allow realistic controlled movement while maintaining hand/foot contact and correct alignment.
- Spine/neck: distribute rotation across the chain; preserve controlled head motion.
- Bone translation/scale: prohibit unintended changes to fixed limb lengths; permit authored root/pelvis motion and approved rig-specific channels.

### G2. Locomotion and action ownership

Document an ownership table for every state, including idle, guard, walk, run, turn, strike, grapple, hit reaction, airborne, fall and get-up. Define entry/exit behavior, interrupt rules, transition duration and contact state. Use full-body animation for actions that require whole-body weight transfer. Upper-body overlays should only be allowed where compatible with lower-body motion. Prevent state exits from leaving residual masks or IK influence.

Use phase-matched transitions for cyclic locomotion; avoid blending opposite contact phases blindly. Use frame-rate-independent smoothing (for example, exponential alpha `1 - exp(-dt/tau)` with positive time constant) or equivalent engine primitives. Do not apply smoothing to time-critical gameplay events without measuring impact.

### G3. Motion references and asset strategy

Prioritize six reference movements: neutral idle, wrestling guard, forward walk, 180-degree turn, punch, punch reception. Compare against licensed or user-owned footage from multiple angles; inspect pose silhouettes, contacts and timing frame-by-frame. If available, evaluate existing high-quality motion-capture clips and retarget them before investing in procedural replacements. Any new assets must be licensed for the project's intended use. Preserve source and attribution metadata. Existing wrestling-specific animations should be retained where sound.

**Gate G:** The six foundation movements pass the quantitative checks and visual review before the framework is rolled out to the full move library. If visual review requires the user, mark the gate pending rather than falsely approving it.

## 10. Phase H — Wrestling-specific movement validation

### Strikes

Audit anticipation, weight shift, coordinated pelvis/spine/shoulder motion, extension, contact, follow-through and recovery. Kicks require a deliberate support leg and pelvis movement. Compare animation events to active hitbox windows; retain existing gameplay timing unless an explicit adjustment is approved. Ensure missed strikes recover naturally and do not snap to idle. Impact visuals must not cause duplicate damage events.

### Grapples and throws

Use synchronized paired animation states with a shared interaction frame and explicit attacker/defender roles when the move requires sustained contact. Align characters at entry via bounded motion, not abrupt teleportation. Establish grip anchors, reach feasibility, phase synchronization and separation rules. Hand IK should reinforce authored grips without stretching limbs or fighting the opponent's collision constraints. Record who owns shared position/orientation and how interruption, ropes, corners and different character sizes are handled. Verify synchronized release, landing and recovery.

### Hits, falls and recovery

Prefer authored reactions or constrained partial physics for ordinary hits. Reserve full ragdoll for intended states. At transition, initialize physics bodies from the current pose and appropriate velocities; avoid jumps caused by mismatched transforms. When recovering, choose a compatible get-up animation and blend from the actual pose; reconcile root placement and collision. Test repeated impacts, wall/rope proximity and interruption. Verify that physics cannot inadvertently retain ownership after recovery.

### Full move library

Once foundation gates pass, inventory every move and classify it by locomotion, strike, paired grapple, throw, reaction, ground move or special move. Run representative moves first, then batch smoke tests across the library. Maintain a list of exceptions and reasons; never force all animations into a generic locomotion constraint profile.

## 11. Phase I — Quantitative acceptance criteria and regression tests

These starting targets assume meter-scale characters and are adjustable after baseline measurement. Document any revised threshold and rationale. Numerical passes do not establish naturalness by themselves.

| Metric | Suggested initial target | Scope / exceptions |
|---|---|---|
| Invalid transforms | Zero NaN/Inf, zero degenerate rotations | All states |
| Unauthorized bone writes | Zero observed | All instrumented states |
| Unintended limb length change | <= 0.5% relative to rig reference | Exclude intentionally scaled rig channels |
| Planted foot horizontal drift | p95 <= 2 cm; max <= 5 cm | Stable contact; exclude intentional pivot/slide |
| Sole penetration | p95 <= 1 cm; max <= 3 cm | Flat ring during standing/walking; use actual sole geometry |
| Root speed vs intended resolved gait speed | Mean error <= 5% in steady travel | Exclude acceleration/collision transients |
| Idle head/arm jitter | No unexplained frame-to-frame spikes; improve baseline p95 angular speed | Preserve intentional breathing and guard movement |
| Joint limit violations | Zero outside configured tolerance | Approved move-specific exceptions documented |
| Grapple grip error | p95 <= 3 cm, where feasible | During annotated grip phase; use correct anchors |
| Paired phase synchronization | <= one simulation tick at required sync events | Validate actual configured timestep |
| Frame-rate consistency | No significant pose/trajectory differences at equivalent simulation time | 30/60/120 FPS where supported; define tolerance per test |
| Gameplay regressions | No new failures; unchanged event counts and expected action timing | Unless explicitly approved |
| Runtime cost | Measure p50/p95 pose update and frame cost vs baseline | Set budget after profiling target hardware |

For motion spikes, derive action-specific thresholds using baseline/reference footage and angular speed/acceleration plots. A fast strike is not inherently a defect. For balance, visualize the estimated center of mass relative to the support region; allow dynamic movement where the center of mass is outside the static support polygon. Do not enforce static balance on running, jumps or falls.

### Automated test matrix

- Unit tests: angle conversion, quaternion shortest-path interpolation, local/world transform conversion, joint bounds, contact-lock lifecycle, blend weight bounds, state cleanup, invalid input handling.
- Integration tests: bone ownership conflicts, root motion applied once, foot locks under movement, repeated strikes, grapple sync, physics entry/exit and get-up.
- Deterministic replay: reuse fixed seeds, input timings, rig, surface and camera; compare outputs at matching simulation time.
- Regression tests: input responsiveness, collision, hitboxes, damage, stamina, AI decisions, moves, recovery, ropes and camera behavior as applicable to the existing game.
- Performance: profile baseline and revised pipeline under a normal two-wrestler match and the highest supported wrestler count. Track CPU animation/physics cost, allocations and frame-time spikes.

### Visual acceptance rubric

Score each captured scenario from 1 to 5 in each applicable category: foot contact, weight transfer, anatomical plausibility, head/neck control, arm control, transitions, attack/reaction readability and responsiveness. Define 1 = obviously broken, 3 = functional but visibly artificial, 5 = convincing at normal speed. Target at least 4 in applicable categories on the six foundation motions, with no obvious joint flips or disruptive sliding. Record reviewer and notes; if the agent cannot actually inspect video, mark review pending and supply capture paths. A user reviewer may reject a numerical pass for unnatural motion.

## 12. Remediation priorities and change gates

| Priority | Work | Exit gate |
|---|---|---|
| P0 | Build/reproduce, inventory, capture baseline | A–B complete or blockers recorded |
| P0 | Pose ownership, transform and timing corrections | C supported by evidence |
| P0 | Rig/import/retargeting defects | D verified |
| P1 | Diagnostic tooling | E reproducible |
| P1 | Neck stability and arm ownership | F before/after comparisons |
| P1 | Idle, guard, gait, foot planting and turns | Foundation locomotion checks pass |
| P1 | Strike and reaction refinement | Punch/reception checks pass |
| P2 | Paired grapples, throws and ground movement | H tests pass |
| P2 | Physics tuning, performance and library rollout | I regression and performance checks |

For each patch: write a one-sentence hypothesis, identify minimal files, capture baseline, implement, run targeted tests, compare telemetry and video, run nearby regressions and record outcome. Roll back only your own unsuccessful patch if it introduces regressions. Re-rank remaining work based on findings rather than proceeding mechanically.

## 13. Finding template

```markdown
### ANIM-001 — Short defect description
- Severity: Critical / High / Medium / Low
- Status: Confirmed / Hypothesis / Fixed / Blocked
- Scenario and reproduction:
- Affected rigs/states:
- First pipeline stage where defect appears:
- Evidence: file:line, logs, capture time/frame, metrics
- Root cause or ranked hypotheses:
- Proposed minimal correction:
- Gameplay/asset risks:
- Acceptance criteria:
- Before/after results:
- Remaining limitations:
```

Severity: Critical = crash, invalid pose, major control failure; High = recurring obvious visual defect in common actions; Medium = noticeable defect in specific transitions or moves; Low = polish opportunity.

## 14. Final handoff and definition of done

Provide an executive summary with the verified top causes of flailing, abnormal stepping and neck instability; separate confirmed findings from hypotheses. Include an architecture diagram, bone ownership matrix, ranked backlog, changed files, test commands/results, before/after capture locations, metric deltas and performance results. List any pending visual checks or inaccessible assets/tools. Specify whether the audit is complete, whether remediation is complete, and whether the game is ready for user review; these are distinct statuses.

The audit is complete when the existing system has been inventoried, primary symptoms have been investigated with reproducible evidence (or explicit blockers), ownership and transform flow are documented, and fixes are prioritized with testable gates. Remediation is complete only when agreed fixes are implemented, regression tests are run, and visual acceptance is recorded. Do not report an overall success merely because the build compiles.

## 15. Start here — execution directive for Gemini/Codex

Read this entire guide. Inspect the current repository and its instructions before doing anything else. Create the audit deliverables and establish a baseline. Run Phases A–E before changing production animation behavior. Then investigate Phase F in evidence-ranked order. Implement safe, localized remedies only when supported by findings and validate each against the relevant baseline. Do not rewrite the game or replace the animation system wholesale. Continue to Phases G–I as far as evidence, permissions and available tools allow. Leave a clear handoff with all incomplete tasks and their reasons. Prioritize convincing human movement and gameplay preservation over the number of changes made.
